# Explicitly Specifying Versions, Configurations, and Assumptions in Comparison Reports

## 1. Why can a "NoSQL A is faster than NoSQL B" table be meaningless?

A Java team needs to pick a database for an ordering service. An internal report states:

> Database A achieved 60,000 requests/second and p99 = 18 ms; Database B achieved 35,000 requests/second and p99 = 31 ms. Recommend choosing A.

At first glance, A seems to win. Yet a reviewer asks:

- Which exact versions of A and B? Which Java driver? Was one side running a release candidate?
- Did A run on three 32-vCPU machines while B ran on three 8-vCPU machines?
- Did A write with weaker acknowledgment while B had to confirm multiple replicas before responding?
- Did the dataset fit in A's RAM while overflowing B's RAM?
- Was B building indexes or compacting data during the measurement?
- Did you run real business query shapes, or only key-based GET lookups?
- Is that number the median across five runs, or the single cherry-picked best run?
- Does "60,000 requests/second" count successful requests, or also timed-out, throttled, and retried requests?
- Which configurations and assumptions went undocumented?

Without answers to those questions, the comparison lacks sufficient evidence for an architectural decision. **A benchmark number divorced from context cannot be interpreted as an intrinsic property of a product.**

This lesson belongs to the **Evaluation and Selection** chapter of the **Database No SQL** module. It covers how to write verifiable, reproducible comparison reports by explicitly stating **versions**, **configurations**, **workloads**, **measurement methodology**, **assumptions**, **limitations**, and **confidence in conclusions**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why benchmark numbers must be tied to exact versions and configurations active at run time.
2. Build an inventory of the database engine, managed service, driver, JDK, OS, client SDK, schema, indexes, and dependencies affecting results.
3. Document topology, consistency, durability, replication, partitioning, storage, caching, read/write limits, and pricing assumptions.
4. Specify datasets and workloads thoroughly enough for others to reproduce or spot differences.
5. Distinguish observed measurements, declared settings, and unverified assumptions.
6. Report latency distributions, throughput, errors, resource utilization, cost, and uncertainty transparently.
7. Compare MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and Elasticsearch/OpenSearch without equating different guarantees.
8. Write scoped conclusions and decision records while avoiding product hype drawn from narrow results.
9. Use YAML/JSON manifests, result table schemas, and Java examples to preserve experiment provenance.
10. Design handoff checklists, exercises, and reproducibility criteria for NoSQL selection decisions.

## 2. Benchmark results are conditional statements

An accurate phrasing is:

> Given dataset D, workload W, configuration C, version V, environment E, and methodology M, System A achieved p99 = X ms at throughput Y requests/second, with error rate Z over window T.

Conceptually:

\[
\mathrm{Result}=f(V,C,E,D,W,M,T,\mathrm{OperationalState}).
\]

Every term in this expression can alter the outcome. It is not an exact performance prediction formula—it is a **checklist of conditions that must be published alongside results**.

### 2.1. There is no single "fastest NoSQL" for every application

Small key-value lookups, multi-field aggregation queries, graph traversals, full-text search, and wide partition scans have fundamentally different access patterns. One data point cannot generalize across all workloads.

### 2.2. Comparing products or comparing solutions?

A managed DynamoDB table using on-demand capacity and a self-managed Cassandra cluster differ not only in database engine, but also in operations, placement, cost model, and failure model. Reports must clarify whether they are comparing **ability to deliver an SLO** or engine behavior under controlled conditions.

### 2.3. Assumptions are not mistakes

Every test carries assumptions: 30% annual data growth, 90% GETs, single Region, 99.9% target uptime. The mistake is **hiding** assumptions or presenting them as measured facts.

### 2.4. Reproducibility does not require identical numbers to the millisecond

Cloud experiments have noise. Someone reproducing the exact procedure may observe a slightly shifted distribution; what matters is providing enough information to inspect, quantify deviations, and confirm conclusions within acceptable margins.

## 3. Distinguish four layers of required documentation

| Layer | Contents | Question Answered |
|---|---|---|
| Version | Engine, service features, driver, runtime, measurement tools | Which exact software did we run? |
| Configuration | Topology, consistency, indexes, replication, cache, limits | How was everything configured? |
| Assumptions | Scale, growth, availability, cost, data residency | What does the conclusion rely on that could not be measured directly? |
| Evidence | Raw results, scripts, metrics, experiment ID, timestamps | What evidence supports the conclusion? |

### 3.1. Versions identify behavior

Major and minor releases can alter the query planner, indexing, consistency APIs, concurrency control, compaction, serialization, or failover behavior.

### 3.2. Configuration is part of the "tested product"

MongoDB with `writeConcern=majority` differs from MongoDB with weaker acknowledgment; Redis AOF `appendfsync everysec` differs from Redis without persistence; DynamoDB base-table `Query` differs from `Scan` or eventual GSI reads.

### 3.3. Assumptions define the inference boundary

If cost modeling assumes 1 TB of data, 95% cache hit ratio, one Region, and an 80/20 workload, a "cheaper" conclusion holds only under those assumptions and tested sensitivity bounds.

### 3.4. Evidence enables peer review and reproduction

Attach or reference benchmark tools, query manifests, synthetic data profiles, multi-run results, and metric sources. Never treat an unlabelled dashboard screenshot lacking test names and timestamps as sole evidence.

## 4. Chain from assumptions to decision

~~~mermaid
flowchart TD
    A["Business goals / SLO / constraints"] --> B["Workload and data model"]
    B --> C["Versioned configurations"]
    C --> D["Reproducible experiment"]
    D --> E["Raw observations and telemetry"]
    E --> F["Analysis / uncertainty / fairness"]
    F --> G["Conditional comparison"]
    G --> H["Decision and rollback criteria"]
    I["Assumptions register"] --> B
    I --> F
    J["Change log / versions"] --> C
    K["Limitations and untested cases"] --> G
~~~

### 4.1. Decisions start from the business problem

The goal is selecting a model that satisfies access patterns and SLOs at acceptable cost and risk—not holding a contest for maximum QPS on the easiest query.

### 4.2. Generated data is part of the experiment design

A generator producing uniformly random keys behaves completely differently from a workload where 1% hot keys draw 70% of traffic. Save the seed and distribution; otherwise nobody can reproduce hot-partition behavior.

### 4.3. Conclusions must stay within scope

"In a point-read workload on a 200 GB single-Region dataset, A achieved lower p99" is defensible; "A is always faster than B" is not.

## 5. Minimum version inventory

When running Java clients, typically record:

| Component | Example Details to Record | Why |
|---|---|---|
| Database engine | Product, exact version/build, storage engine | Query/compaction/durability behavior |
| Managed service | Provider, region, tier, engine-compatible version, feature mode | Managed layer adds its own behavior |
| Cluster/operator | Kubernetes operator/chart version, deployment method | Topology, resource limits, and upgrades |
| Java runtime | JDK vendor, version, GC, heap flags | Connection handling, GC, and throughput |
| Database driver | Artifact coordinates and exact version | Retries, pooling, protocol, serialization |
| SDK/core libraries | AWS SDK, Jackson, Netty, reactive runtime | HTTP, retries, event loop |
| Load generator | YCSB/k6/Gatling/custom version, Git commit | Request scheduling and metric collection |
| OS/kernel | OS image, kernel version | I/O and network scheduling |
| Container image | Immutable digest, not just `latest` tag | Prevents image mutation |
| Query/schema | Migration version, index definitions, data model revision | Query plans and selectivity |
| Automation scripts | Git commit/tag, config hash | Reproduces test procedure |
| Observability | Collector/agent version, metric definitions | Sampling and aggregation differences |

### 5.1. Do not write only "MongoDB 7"

Include the exact patch/build and storage engine where applicable; patch releases can fix bugs or change behaviors that impact benchmarks.

### 5.2. The `latest` tag is not a stable identifier

An image tag can be overwritten. For containers, record the immutable image digest; for code artifacts, record dependency lockfiles and build commits.

### 5.3. Rolling upgrades create mixed-version states

If a cluster has both vX and vY nodes during a benchmark, document the ratio, compatibility mode, feature flags, and rolling-upgrade timing; generally avoid comparing results captured during unintended transitional states.

### 5.4. Managed services hide some internal versions

When a provider does not expose internal builds or node placement, record everything visible via API/console and mark unobserved internals as **unknown/provider-managed**—never invent a version string.

## 6. Documenting NoSQL configuration across layers

### 6.1. Logical model

Collections/tables, partition keys, clustering/sort keys, document structures, secondary indexes, TTL, materialized views, GSIs, and schema/index versions.

### 6.2. Consistency and durability

Read/write consistency levels, quorum/majority, acknowledgment settings, journal/WAL/AOF/persistence, transactions, conditional writes, and staleness policies.

### 6.3. Replication and placement

Replication factor, zone count, Region, leader/replica layout, automatic failover, cross-region replication, and hot-partition placement.

### 6.4. Capacity

Node count/size, vCPU/RAM, storage size/IOPS/throughput, provisioned RCUs/WCUs or on-demand, autoscaling limits, reserved capacity, and disk headroom.

### 6.5. Network/client

Load generator Region relative to DB, TLS, compression, connection pools, max in-flight requests, timeouts, retry policies, and client consistency settings.

### 6.6. Operational background

Compaction, backups/snapshots, index builds, resharding/rebalancing, repair, checkpointing, TTL cleanup, cold caches, autoscaling, and failover drills.

### 6.7. Security

Encryption at rest/in transit, authentication mode, IAM/ACL, audit logs, and network policies whenever they affect overhead or capability. Never put secrets into reports.

## 7. Compare consistency and durability on equivalent contracts

A single read or write call does not provide the same guarantee across engines.

| Choice | What to Record | Comparison Impact |
|---|---|---|
| Majority/quorum write | Acknowledgment setting and required replica count | Can raise latency; increases durability |
| Eventual read | May return older versions within a window | Trades freshness for latency |
| Strong read where supported | Read mode and exact API | Can raise cost/latency |
| Single-item atomic write | Scope of atomicity | Distinct from multi-item transactions |
| Multi-item transaction | Isolation, failure/size limits | Extra coordination overhead |
| Async geo replication | Lag, conflict resolution | Not equivalent to synchronous cross-region |
| WAL/AOF/journaling | fsync policy, ACK semantics | Write durability on crash |

### 7.1. One side may be faster because it does less work

If A ACKs upon receipt by one node while B ACKs only after durable quorum writes, A may look faster without delivering a superior durability-and-latency trade-off.

### 7.2. Do not force two engines to share identical config knobs

Not every product offers an identical `QUORUM` switch. Compare **observable business guarantees** and explicitly document non-equivalent differences.

### 7.3. Verify claims with fault behavior

Do not merely write "majority enabled." If the decision depends on RPO/availability, test crash/failover behavior appropriately in an authorized environment and document observed outcomes and limits.

### 7.4. Never treat read preference as a minor detail

Reading from primaries versus secondaries can change both p99 and staleness. In a report, this is a **first-class configuration parameter**.

## 8. Topology and compute resources

Saying "3 nodes" is incomplete:

~~~yaml
environment:
  provider: ExampleCloud
  region: example-region-1
  availabilityZones: 3
  dbNodes: 3
  instanceClass: example-8vcpu-32gib
  vcpuPerNode: 8
  memoryGiBPerNode: 32
  volume:
    type: example-ssd
    capacityGiBPerNode: 800
    provisionedIops: 6000
    throughputMiBps: 250
  workloadClient:
    instanceClass: example-4vcpu-16gib
    placement: same-region-different-subnet
  networking:
    tls: true
    compression: false
~~~

Values above are **purely illustrative**, not specs for any real machine or cloud instance. In real reports, replace them with measured/verified values.

### 8.1. vCPU/RAM alone is not enough

Storage IOPS, throughput, disk tier, network limits, CPU oversubscription, noisy neighbors, and autoscaling often dictate tail latency.

### 8.2. Load generator clients can bottleneck too

If the load generator hits 100% CPU, it cannot deliver the intended offered load and makes the DB appear out of capacity; monitor client metrics as well.

### 8.3. Placement can grant an unfair advantage

If A sits in the same AZ as the load generator while B sits across Regions, network RTT differs sharply. If production uses cross-Region access, that difference is realistic; otherwise, standardize placement.

### 8.4. Know the scaling unit

When comparing 3 nodes of A against a managed table B that hides node counts, normalize via throughput/availability/cost SLOs instead of inventing unsupported "equivalent node" counts.

## 9. Data models and indexes are part of the test

NoSQL engines are typically optimized around access patterns, so schemas and keys heavily influence benchmarks.

### 9.1. Partition/shard key

Plain `tenantId` may create a hot tenant; `tenantId#bucket` spreads load but adds fan-out on range queries. Record key design and cardinality.

### 9.2. Secondary indexes

If one candidate has an index matching filter/sort while the other scans, you cannot claim an engine lost without explaining the query plan and data model.

### 9.3. Denormalization

A stores a document with embedded items; B stores header plus item rows. B may pay higher write amplification while serving another aggregation better. Explicitly state which operations are included and excluded.

### 9.4. Caching

Comparing a cached Redis GET against a cold MongoDB query does not measure two databases doing the same job. If caching is part of the solution architecture, fully specify cache hit ratio, TTL, miss path, invalidation, and cost.

### 9.5. Query plan evidence

Where the engine supports it, save `explain`/profiler/index statistics for key access patterns rather than just stating "indexed."

## 10. Datasets must be described in sufficient detail

A report should document:

| Property | Example | Why Needed |
|---|---|---|
| Record count | 30 million orders | Scale |
| Raw/logical size | 200 GB | Payload volume |
| Physical storage | 450 GB including indexes/replicas per methodology | Footprint |
| Key distribution | Zipfian, hot 1% keys | Hotspots |
| Value size | p50=1 KiB, p99=32 KiB | Network/serialization |
| Nested fields | items p50=3, p99=30 | Document hydration |
| Tenant skew | Top 10 tenants = 60% requests | Hot tenants |
| Time distribution | 90% historical data, 10% recent | Index and cache locality |
| Missing/nullable fields | 8% legacy documents | Mapping/index paths |
| TTL/expiration | Sessions expire after 24h | Churn/background cleanup |
| Updates/deletes | 20% mutation workload | Tombstone/compaction cost |
| Compression | Enabled, codec | Physical I/O |
| Generator | Version/seed | Reproducibility |

### 10.1. "1 million records" does not tell the whole story

One million 100-byte keys differ completely from one million 100-KiB documents. Total bytes and size distributions govern cache residency, disk I/O, serialization, and network traffic.

### 10.2. Skew drives partition hotspots

Uniformly random keys spread load far more evenly than an application with a celebrity user or one giant tenant.

### 10.3. Synthetic data must be disclosed

When using synthetic data, document the generator, seed, schema, sampling assumptions, and known differences from real data; never claim full production fidelity solely from matching row counts.

### 10.4. Privacy and production data

When testing with real data, require authorization, masking/encryption, and retention controls. Never expose PII or credentials in manifests or public benchmark artifacts.

## 11. Specify workloads by operations and access patterns

Hypothetical workload configuration:

~~~yaml
workload:
  description: Orders API representative mix
  durationSeconds: 900
  offeredRatePerSecond: 25000
  concurrency: 256
  operations:
    - name: getOrderById
      share: 0.55
      resultLimit: 1
    - name: listOrdersByTenantAndTime
      share: 0.20
      limit: 20
      order: createdAtDescendingThenOrderId
    - name: createOrder
      share: 0.15
      result: acknowledgedWrite
    - name: updateOrderStatus
      share: 0.08
      condition: expectedVersion
    - name: deleteExpiredOrder
      share: 0.02
  keyDistribution: zipfian
  randomSeed: 5742026
~~~

Operation weights should reflect observed telemetry or stated business assumptions—never pick shares just to flatter a candidate.

### 11.1. Logical operation vs. physical request

One `getOrderById` might execute a single MongoDB `find` or multiple DynamoDB `Query`/`GetItem` calls to hydrate the response. Report logical business operations separately from physical database calls so read amplification is transparent.

### 11.2. Operation percentages alone are insufficient

Also document key distribution, concurrency, payload sizes, pagination, query filters, fan-out, update contention, and tenant counts.

### 11.3. Read-heavy differs from write-heavy

An engine tuned for point GETs may degrade when writes trigger heavy index maintenance or compaction. Record read/write mix and operational state during measurement.

### 11.4. Transactions and conditional writes

`createOrder` and `updateStatus` require atomicity/version checks per contract. Do not swap in blind upserts merely to boost QPS if the business logic requires optimistic concurrency.

### 11.5. Query semantics

`listOrders` must enforce identical filters, bounds, sorting, pagination, and consistency. Returning the right 20 records in the wrong order still violates the API contract.

## 12. Offered load differs from achieved throughput

Two distinct concepts:

- **Offered load:** requests per second the load generator attempts to issue.
- **Achieved throughput:** logical operations completing successfully per second within the measurement window.

~~~text
Offered:           30,000 operations/s
Success completed: 24,000 operations/s
Failed/timeout:     4,000 operations/s
In flight:          2,000 operations at snapshot instant
~~~

These illustrative numbers cannot be added directly because in-flight is an instantaneous count, not a rate.

### 12.1. Attempts differ from business throughput

If 10,000 commands retry into 12,000 physical attempts, business throughput is still measured in completed logical commands.

### 12.2. Document retry policies

Max attempts, backoff, jitter, timeouts, SDK/framework retries, retryable error types, and per-operation deadlines.

### 12.3. Timeouts are outcomes too

Do not strip timeouts out of p99 and boast low latency while hiding error rates. Publish the latency measurement scope and error rate separately.

### 12.4. Open-loop vs. closed-loop

Closed-loop virtual users issue a new request only after the previous response returns; when the DB slows down, offered rate drops. Open-loop issues arrivals on a schedule, requiring bounded queues/backlogs. Record which mode was used.

### 12.5. Coordinated omission

If a load generator stalls issuing new work while the server hangs, latency histograms only reflect actually issued requests and undercount delayed ones. Document the generator mode, latency correction method, and metric caveats.

## 13. Report latency as distributions

| System | p50 | p95 | p99 | p99.9 | Success/sec | Error rate |
|---|---:|---:|---:|---:|---:|---:|
| A config X | 8 ms | 25 ms | 80 ms | 210 ms | 21,000 | 0.12% |
| B config Y | 10 ms | 22 ms | 65 ms | 190 ms | 20,500 | 0.09% |

**Hypothetical numbers** illustrating report format only, not real product benchmarks.

### 13.1. Means can hide the tail

A 10 ms mean with frequent 500 ms outliers may hurt users worse than a 12 ms mean with a tight p99.

### 13.2. Record sample sizes and histogram methods

p99.9 over a few hundred samples is unreliable. Specify sample counts, sampling method, HDR Histogram usage, or quantile implementation.

### 13.3. Where is latency measured?

Client-observed latency includes serialization, network, pool waits, and server execution; server execution time measures a different layer. Never mix measurements across layers silently.

### 13.4. Saturation makes p99 nonlinear

A DB may hold a clean p99 at 10k QPS and shoot upward at 20k. Plot throughput–latency curves across multiple load levels.

### 13.5. Per-operation percentiles

Aggregate p99 can be dominated by fast point GETs; report GET, list/filter, update, delete, and transaction percentiles separately.

## 14. Compare throughput–latency curves, not one flattering point

~~~text
Stage 1:  5k offered ops/s
Stage 2: 10k offered ops/s
Stage 3: 15k offered ops/s
Stage 4: 20k offered ops/s
Stage 5: 25k offered ops/s
~~~

At each stage, record achieved throughput, p99, error rate, CPU, I/O, queue depth, memory, and autoscaling events.

### 14.1. SLO-constrained capacity

A practical metric: maximum throughput while p99 stays under 100 ms and error rate stays under 0.1%. Thresholds shown are examples and must come from business needs.

### 14.2. QPS with high errors is not useful

If System A "processes" 40k attempts/s with 20% timeouts while B completes 30k/s with 0.01% errors, raw attempt counts do not prove A is better.

### 14.3. Stop conditions

Record max duration, spend caps, error thresholds, and saturation criteria. A run stopped due to quota/cost caps does not prove the engine hit its ceiling.

### 14.4. Multiple operating regimes

Report low utilization, expected peak, and near-saturation rather than a single average throughput.

## 15. Warmup and cold cache are separate tests

### 15.1. Cold start

After a restart, OS page caches, DB buffer pools, JVM JIT compilation, and connection pools may all be cold.

### 15.2. Warm steady state

Once caches and JIT warm up, latency drops. Both cold and warm behavior matter depending on production and DR goals.

### 15.3. Warmup procedure

~~~text
Import data and build indexes
Wait for replication/catch-up
Warmup: 15 minutes, excluded from measurement
Measured steady state: 15 minutes
Reset policy before next run
~~~

Durations are illustrative, not a universal standard.

### 15.4. Randomize run order

Always running A before B (or vice versa) can introduce cache or host background state bias. Record dataset/cache reset steps and run order.

### 15.5. Do not infer cold workloads from in-memory results

If most of the dataset fits in RAM, the benchmark mostly tests in-memory lookups and fails to represent datasets several times larger than memory.

## 16. Background tasks affect measurements

Relevant tasks:

- Compaction or SSTable merges.
- TTL cleanup/tombstone processing.
- Index builds/refreshes.
- Repair/anti-entropy.
- Checkpoints/snapshots/backups.
- Resharding/rebalancing and replica catch-up.
- JVM GC and runtime compilation.
- Autoscaling or throughput limit changes.

### 16.1. Do not always disable background jobs

If production continuously runs compaction and backups, disabling all background work makes tests unrepresentative. You can separate clean baselines from realistic operational runs.

### 16.2. Event timeline

Overlay timestamps of index builds, compactions, and failovers onto metric charts to explain spikes.

### 16.3. Test failover separately

Steady-state benchmarks do not verify RPO/RTO. If reliability is a selection criterion, run dedicated failure scenarios and document exact conditions.

## 17. Statistics: multiple runs instead of a single best score

Suppose p99 across five independent runs is:

~~~text
Run 1: 70 ms
Run 2: 78 ms
Run 3: 72 ms
Run 4: 101 ms
Run 5: 75 ms
~~~

Reporting only 70 ms because it was the fastest run misleads readers. Store every run's timestamp, seed, load, and system state, then summarize distribution and dispersion appropriately.

### 17.1. Warmup is not measurement

Exclude warmup samples from steady-state histograms when reporting steady state; when testing cold starts, keep them and name the scenario explicitly.

### 17.2. Confidence intervals

Use bootstrapping or appropriate statistical methods to estimate uncertainty in A/B differences. When requests are autocorrelated in time or hit shared hot keys, per-request bootstrapping overstates confidence; consider run-level or block-level resampling.

### 17.3. Percentiles do not average linearly

Never average per-node or per-minute p99s into an overall p99 when sample counts differ. Merge histograms or raw samples properly per your quantile semantics.

### 17.4. Business significance vs. p-value

A 1 ms difference might be statistically significant yet never justify migration risk. Conversely, one tenant-isolation failure can disqualify a candidate despite high throughput.

### 17.5. Sample size and rare failures

A 3-minute run with zero errors does not prove "zero errors forever." Disclose duration, sample count, and detection limits for rare events.

## 18. Cost models require sources and pricing dates

Monthly operating cost may include:

~~~text
Compute / provisioned capacity
+ storage and replica/index footprint
+ read/write request charges
+ network transfer / cross-region egress
+ backups/PITR and retention
+ observability, support
+ operations/on-call assumptions
+ migration and recovery costs (when in scope)
~~~

### 18.1. Measured vs. estimated

Measured quantities include read units, bytes transferred, disk occupancy, CPU, and storage footprint. Estimated quantities include unit prices, discounts, growth forecasts, and staffing costs. Tag each line item's source.

### 18.2. Pricing depends on Region, tier, and timestamp

Record the pricing snapshot date, currency, Region, pricing tier, reserved capacity terms, taxes/discounts, and exclusions. Never present undated unit prices as firm conclusions.

### 18.3. On-demand vs. provisioned

Capacity mode alters latency/throttling as well as billing. State exact mode and autoscaling settings rather than quoting a generic product price.

### 18.4. Physical storage amplification

Indexes, replicas, tombstones, compaction headroom, and backups make physical storage larger than the logical dataset. Explain how footprint is measured and which components are included.

### 18.5. Operational labor does not default to zero

Self-managed engines may lower instance bills while demanding upgrades, backups, on-call paging, and security patching. If unquantifiable in dollars, document as an explicit unknown or qualitative factor.

## 19. Reliability, operations, and security are separate axes

Do not collapse everything into p99/QPS.

### 19.1. Availability

Distinguish node/AZ/Region outages, failover time, brownouts, eventual reads, and per-function SLOs. Replica count alone does not prove uptime.

### 19.2. Backup and restore

Document snapshot/PITR capabilities, retention, independence/immutability, RPO/RTO targets, and measured restore drills; enabling backups does not prove restore works.

### 19.3. Security

IAM/ACL, encryption, auditing, tenant isolation, data residency, key management, and compliance. Highlight mandatory non-negotiable controls.

### 19.4. Developer experience

Schema evolution, query flexibility, Java driver/SDK maturity, migration tooling, tracing, and local integration testing.

### 19.5. Lock-in and portability

Managed APIs, export/import formats, backup portability, migration costs, operator skills, and strategic constraints can outweigh a 1 ms p50 gap.

## 20. Configuration can change mid-run

A 30-minute benchmark may cross an autoscaling event, index rebuild, connection pool growth, or shard rebalance. Recording only "initial config" is not enough.

### 20.1. Start and end snapshots

Capture topology, capacity, indexes, feature flags, and limits at both start and end, plus a timeline of any mid-run changes.

### 20.2. Runtime state

Log GC activity, CPU throttling, compaction backlogs, cache hit rates, active connections, replication lag, disk usage, and queue depths with timestamps.

### 20.3. Dynamic configuration

Capacity, pool, and query timeout limits can update at runtime. Whenever they change, log events and separate pre-change and post-change phases.

### 20.4. Do not discard unfavorable runs arbitrarily

If autoscaling spiked p99, that may reflect real behavior of the selected mode. Discard runs only against pre-declared invalidity criteria, stating the exact reason.

## 21. Reproducible test protocol

1. Define access patterns, business SLOs, and correctness invariants.
2. Freeze software versions and config snapshots.
3. Provision topology and hardware per plan.
4. Seed data using a recorded generator version, seed, and distribution.
5. Verify data, indexes, and replica readiness.
6. Execute the declared cold/warm procedure.
7. Run consistent load stages, durations, and concurrency.
8. Capture raw observations, errors, retries, and client/server telemetry.
9. Repeat runs, alternating order to reduce bias.
10. Run isolated fault/recovery experiments when in scope.
11. Analyze throughput, latency, errors, cost, and uncertainty.
12. Write conclusions with assumptions, unknowns, and alternatives.

### 21.1. Pre-defined invalid-run policy

For example: a run is invalid if generator CPU saturates beyond a declared threshold. Never invent exclusion rules after seeing which candidate trailed.

### 21.2. Archive raw artifacts

Scripts, config manifests, seeds, histograms, results, sanitized logs/metrics, event timelines, and report commits.

### 21.3. UTC timestamps

Record start/end times in UTC plus timezone/location context if needed. "Tested yesterday" has no long-term audit value.

### 21.4. Observations vs. recommendations

Metrics describe what happened under specific conditions; recommendations add constraints, risk judgments, and business context.

## 22. Provenance trail: Experiment ID and immutable artifacts

Give every experiment a stable ID:

~~~text
experimentId: nosql-orders-2026-11-14-run05
candidate: db-a
gitCommit: 1a2b3c4-placeholder
runStartUtc: 2026-11-14T07:00:00Z
reportRevision: 2
~~~

### 22.1. Artifact manifest

Each report points to versioned configs, workload code, sanitized dataset generators, raw metric files, and summary outputs. Include integrity digests when reports inform audits or decisions.

### 22.2. Do not point solely to live dashboards

Dashboards can age out or have queries edited. Export raw aggregated stats, histogram snapshots, and source query definitions into artifact storage per retention policy.

### 22.3. Pin dependencies

Record Maven/Gradle locks/versions, JDK vendor/build, Docker image digests, driver/SDK versions, YCSB plugin commits, and IaC commits.

### 22.4. Reproducible without leaking secrets

Manifests should reference secret policies/roles—never embed access keys, database passwords, customer payloads, or credentials in URIs.

### 22.5. Provenance

Record who or which CI job executed the run, under which IaC config version, and when. Strong provenance separates fresh verified runs from recycled old numbers.

## 23. YAML manifest for a NoSQL run

Below is a suggested **experiment metadata structure**, not a fixed schema for any specific benchmark framework:

~~~yaml
schemaVersion: 1
experiment:
  id: nosql-orders-experiment-01
  purpose: evaluate GET/write SLO under mixed workload
  createdAtUtc: 2026-11-14T07:00:00Z
  ownerRole: platform-engineering
candidate:
  name: example-document-db
  engineVersion: 0.0-example
  edition: example
  deploymentMode: self-managed
  buildDigest: sha256-placeholder
javaClient:
  jdk: vendor-jdk-xx-example
  driverArtifact: org.example:db-driver
  driverVersion: 0.0-example
  loadGeneratorCommit: 1a2b3c4-placeholder
environment:
  provider: ExampleCloud
  region: example-region-1
  zones: 3
  nodeCount: 3
  vcpuPerNode: 8
  memoryGiBPerNode: 32
  storage:
    type: ssd-example
    iops: 6000
    capacityGiB: 800
databaseConfig:
  replicationFactor: 3
  writeAcknowledgement: majority-example
  readConsistency: example-policy
  shardingKey: tenantId/orderId
  indexesRevision: indexes-v4
  cachePolicy: warm-steady-state
  tls: enabled
dataset:
  generatorCommit: d3c0de-placeholder
  seed: 5742026
  recordCount: 30000000
  logicalSizeGiB: 200
  keyDistribution: zipfian
workload:
  definitionRef: workload-orders-v3.yml
  durationSeconds: 900
  warmupSeconds: 900
  offeredRatePerSecond: 25000
  concurrency: 256
method:
  mode: open-loop
  iterations: 5
  errorInThroughput: exclude-failures
  latencyScope: end-to-end-client
artifacts:
  resultsRef: results-run05.json
  metricsRef: metrics-run05.json
  logsRef: sanitized-logs-run05.txt
limitations:
  - Single region only
  - No cross-region failover tested
assumptionsRef: assumptions-v2.yml
~~~

### 23.1. Intentional placeholders

`ExampleCloud`, `0.0-example`, and SHA placeholders above are not real product specs. In official reports, record unknown fields as `unknown` instead of leaving placeholders behind.

### 23.2. Schema version

Version manifests so tools can parse multiple generations of fields. Whenever adding fields or changing metric definitions, bump `schemaVersion` and document migrations.

### 23.3. Configuration snapshots are point-in-time records

Never mutate an old run's manifest when tuning for a new run. Create a new immutable run ID and group them under an experiment group.

### 23.4. Do not confuse declared with observed

Having `nodeCount=3` in IaC does not prove all three nodes were healthy during the run. Pair manifests with observed topology/capacity telemetry and drift checks.

## 24. Assumptions register: every assumption needs a source and risk note

| ID | Assumption | Basis | Confidence | Impact if Wrong |
|---|---|---|---|---|
| A-01 | 80% reads, 20% writes | 30-day logs | Medium | I/O, indexes, and cost |
| A-02 | 30% annual data growth | Business forecast | Low | Storage, hot partitions |
| A-03 | Single Region suffices | Current requirement | Medium | DR architecture |
| A-04 | Cache hit > 90% | Staging simulation | Low | Backend QPS |
| A-05 | 99% queries hit one index | 7-day logs | Medium | Full scan cost |

Rows above are examples only, not descriptions of any real system.

### 24.1. ID and owner

Every assumption needs an ID, owner, review date, source, confidence level, and verification plan. When conclusions shift, you immediately see which assumptions need revisiting.

### 24.2. Different evidence qualities

Production telemetry, business forecasts, vendor docs, and expert opinion carry different reliability; never present all of them as equally measured facts.

### 24.3. Confidence is not a made-up percentage

Without quantitative modeling, label confidence as high/medium/low with criteria, or unverified. Never invent "95% confidence" by intuition.

### 24.4. Assumptions expire

Last year's growth forecast may be obsolete once the business model changes. Record when each assumption must be reviewed.

## 25. Facts, assumptions, hypotheses, and unknowns

~~~text
OBSERVED: A p99 was 73 ms at 20k successful ops/s in run #5.
CONFIGURED: Write concern was set to policy X.
VERIFIED: Observed server property matched configuration X.
ASSUMED: Next-year request mix remains 80/20.
HYPOTHESIS: Hot-tenant bucketing may reduce contention.
UNKNOWN: Provider internal node placement at run time.
NOT_TESTED: Cross-region failover and long-range scans.
~~~

### 25.1. Declared does not equal observed

IaC declaring three nodes does not verify all three stayed healthy throughout the measurement window. Collect observed topology and note any drift.

### 25.2. Unknowns still matter

Managed services may conceal internal builds or shard placement. Record what cannot be observed instead of guessing.

### 25.3. A hypothesis is not yet a finding

"Compaction caused the p99 spike" requires correlating telemetry or controlled experiments. Until verified, label it a hypothesis.

### 25.4. Correlation is not always causation

CPU rising alongside latency does not prove CPU was the bottleneck if disk queues and lock contention shifted simultaneously. Acknowledge inference limits.

## 26. Sensitivity analysis: does the choice change if assumptions shift?

| Scenario | GET share | Dataset | Situation |
|---|---:|---:|---|
| Base | 80% | 1 TB | Current forecast |
| Read peak | 95% | 1 TB | Cache/RCU sensitive |
| Write peak | 50% | 1 TB | Index/compaction pressure |
| Growth | 80% | 4 TB | RAM misses and disk I/O |
| Hot tenant | 80% | 1 TB | 1% keys draw 70% requests |

These are illustrative scenarios.

### 26.1. Robust recommendations

If A beats B across multiple scenarios while meeting constraints, confidence rises. If rankings flip when cache hit drops to 70%, the report must call out that breakpoint.

### 26.2. Prioritize high-leverage assumptions

Verify assumptions most likely to flip the decision (Region pricing, growth, hot tenants, write ratio) more rigorously.

### 26.3. You cannot test every combination

Use sensitivity sweeps, factorial subsets, or uncertainty-aware models. Clearly tag estimated vs. measured numbers—never blend them silently.

### 26.4. Future cost comes in ranges

When volume, discounts, or Region pricing are uncertain, give best/base/worst cases or ranges rather than false-precision single numbers.

## 27. MongoDB: configurations to document

### 27.1. Version

Exact MongoDB server build, edition/deployment, storage engine, and Java driver version. For managed tiers, record published engine version, tier, and Region.

### 27.2. Topology

Replica set members, shard count, config servers, `mongos` routing, AZ placement, chunk distribution, hashed/ranged shard key, and balancer state if relevant.

### 27.3. Read/write contract

`readPreference`, `readConcern`, `writeConcern`, journaling, retryable writes, transaction mode. Never equate secondary eventual reads with primary strong reads.

### 27.4. Indexes

Document compound/partial/TTL/multikey/text indexes, query `explain` plans, selectivity, and index sizes. Having an index does not guarantee the planner picks it.

### 27.5. Operational state

WiredTiger cache usage, replica lag, index builds, checkpoints, compression, storage I/O, active transactions, and client pools.

### 27.6. Framing a scoped claim

"MongoDB configuration A, majority write acknowledgment, indexed point lookup, 200 GB dataset, three AZs, warm state achieved throughput X and p99 Y in window Z" holds only when X/Y are measured and the manifest is attached.

## 28. DynamoDB: document tables, indexes, and capacity modes

DynamoDB is managed, so internal node counts are generally unobservable.

### 28.1. Data model

Table PK/SK, GSI/LSI definitions, `Query` vs. `Scan`, item-size distribution, conditional writes, transactions, TTL, and streams/global tables if used.

### 28.2. Capacity

On-demand vs. provisioned RCU/WCU, autoscaling limits/targets, consumed capacity, throttling, burst behavior, and quotas.

### 28.3. Consistency

Strong vs. eventual reads on `GetItem`/`Query` where supported; eventual GSI reads; cross-Region global table propagation. Document per operation.

### 28.4. Cost

Request units, storage, GSIs, backups/PITR, streams, data transfer, capacity mode, Region, and pricing date.

### 28.5. SDK retries

AWS SDK for Java version, HTTP client, retry mode, max attempts, timeouts, and connection pools; count physical attempts including SDK automatic retries.

### 28.6. Unknown internal version

When the provider does not expose internal builds, mark managed internal version `unknown` rather than guessing.

## 29. Cassandra/ScyllaDB: tokens, compaction, and consistency levels

### 29.1. Versions/topology

Exact engine version, Java driver, nodes/DC/AZs, RF, token distribution, vnodes/tablets where applicable, and repair/bootstrap state.

### 29.2. Schema

Partition key, clustering order, table options, compaction strategy, compression, TTL, secondary indexes/materialized views, and partition-size distribution.

### 29.3. Consistency

Read/write CL, serial consistency/LWT if used, counter semantics, and acknowledgment policy.

### 29.4. Background activity

Compaction backlog, tombstones, SSTable count, pending repairs, memtable flushes, and GC/cache state. Fresh tombstone-free datasets do not represent aged production tables.

### 29.5. Hot partitions

Uniform keys can hide wide partitions or hot tenants; document key cardinality and p50/p99 partition sizes.

### 29.6. Do not mechanically equate RF with managed replicas

Cassandra `RF=3` is not automatically identical to hidden replicas in a managed service. Compare observable business guarantees and verify failure behavior against the contract.

## 30. Redis: durability and eviction alter measurements

### 30.1. Version/deployment

Exact Redis version/edition, client library (`Jedis`/`Lettuce`/`Redisson`) version, standalone/sentinel/cluster mode, or Redis-compatible managed service details.

### 30.2. Persistence

RDB schedule, AOF mode/`fsync` policy, rewrites, and replication. `GET`/`SET` QPS without persistence differs greatly when business requirements mandate AOF durability.

### 30.3. Memory

`maxmemory`, eviction policy, fragmentation, TTL/expiration distribution, memory headroom, and key-size distribution. Redis with ample RAM differs sharply from Redis continuously evicting keys.

### 30.4. Client behavior

Pipelining, batching, multiplexing, serialization, compression, pool size, and in-flight limits. Pipelined `GET` does not follow the same latency profile as sequential `GET`.

### 30.5. Workload type

`GET`/`SET`/`INCR`/streams/Lua/transactions/`SCAN`/sorted sets carry distinct costs; never use a `PING` benchmark as evidence for stream consumer-group throughput.

### 30.6. Data authority

When Redis is purely a cache, lost keys can be rebuilt; authoritative counters or sessions need dedicated backup, failover, and recovery tests.

## 31. Elasticsearch/OpenSearch: distinct search semantics

### 31.1. Versions

Exact distribution/version, plugins, analyzers, index mappings, lifecycle policies, and Java REST client version.

### 31.2. Topology

Primary/replica shard counts, shard sizes, data tiers, refresh interval, merge policy, caches, and node roles.

### 31.3. Query class

Term/filter/range/full-text/vector queries, aggregations, sorting, `size`, `search_after`/PIT, relevance settings, and total-hit tracking settings.

### 31.4. Freshness

Measure source-to-index lag, refresh delay, and write visibility. A 20 ms search over 30-second-stale data may fail an `OrderStatus` contract.

### 31.5. Query correctness

If analyzers/tokenizers differ, exact result equality may not be the right oracle. Use relevance metrics or ground truth rather than measuring p99 alone.

### 31.6. Indexing load

Read-only searches over a static index differ from production indexing and searching concurrently. Record ingestion rate, merges, and search p99 together.

## 32. Do not compare apples with oranges

MongoDB document queries, Cassandra partition queries, DynamoDB key lookups, Redis cache `GET`s, and OpenSearch full-text search do not solve identical problems out of the box.

### 32.1. Logical business operation

"Return top 20 products by filter and relevance" may require adding a search index alongside DynamoDB. Compare complete solutions, not just each engine's fastest primitive API.

### 32.2. Sidecar pipelines carry cost

If a solution relies on CDC→search projections, include write amplification, lag, replay handling, storage, and operations.

### 32.3. Two result tables

Engine-level microbenchmarks explain primitives; end-to-end business workloads support architecture decisions. They answer different questions.

### 32.4. Unsupported capabilities are information too

If a candidate cannot satisfy a query contract within constraints, mark `NOT_SUPPORTED`/`REQUIRES_REDESIGN` instead of fabricating a QPS of 0.

## 33. Example of an unfair comparison

~~~text
System A: 3 nodes, 16 vCPU each, all keys in RAM, async ACK.
System B: 3 nodes, 8 vCPU each, disk bound, quorum ACK.
A workload: 100% GET.
B workload: 70% GET / 30% writes.
A run: after warmup.
B run: during index build.
A result: 50k QPS.
B result: 20k QPS.
~~~

### 33.1. Accurate numbers, invalid inference

Both measurements can be genuine under their respective setups while completely failing to isolate engine, hardware, workload, durability, or background interference.

### 33.2. Two comparison modes

- **Controlled comparison:** standardize meaningful factors and flag unstandardizable differences.
- **Solution comparison:** configure each solution to satisfy the same business SLO, then compare cost, reliability, and operations—without forcing identical node counts across different managed models.

### 33.3. No universal winner

A may win point-read latency while B wins durability or managed operations. Report multiple dimensions instead of forcing an arbitrary overall ranking.

## 34. Fairness: equivalent criteria, not necessarily identical internals

### 34.1. Functional equivalence

Queries return equivalent fields, filters, sorts, pagination, tenant scoping, and freshness/consistency per the business contract.

### 34.2. Operational equivalence

In solution comparisons, all candidates must account for HA, backups, encryption, auditing, recovery, and availability targets.

### 34.3. Resource equivalence

You can compare at fixed cost budget, fixed instance class, or fixed target SLO; each answers a different question.

### 34.4. Tuning effort

If A receives a week of expert tuning while B runs on defaults, results are biased. Record the tuning window, allowed modifications, and owners.

### 34.5. Freeze the evaluation plan before reading numbers

If the workload changes after inspecting one candidate's metrics, increment the protocol revision and re-test all relevant candidates.

### 34.6. Vendor benchmarks

Vendor benchmarks often showcase product strengths. Use them for reference only, then verify against your own workload and constraints.

## 35. Report multi-dimensional results instead of single-line rankings

| Dimension | Candidate A | Candidate B | Evidence |
|---|---|---|---|
| Point GET p99 at target load | 65 ms | 73 ms | Histogram/run IDs |
| Range query p99 | 210 ms | 150 ms | Query contract Q2 |
| Write error rate | 0.02% | 0.03% | Outcome counters |
| Data freshness | Within 2s | Within 1s | Watermark experiment |
| Estimated monthly cost | 10,000 units | 9,000 units | Dated price model |
| Recovery | Drill executed | Not tested | Restore evidence |
| Operations | Self-managed | Managed | Staffing assumptions |

**All figures are hypothetical examples**, representing no real products.

### 35.1. Measurements, estimates, and qualitative assessments

p99 is an observation; future cost is an estimate; "easier to operate" may be a qualitative assessment. Tag evidence levels separately so readers never confuse them.

### 35.2. Hard constraints are not bonus/penalty points

Data residency, encryption, RPO/RTO, or tenant isolation are mandatory pass/fail gates. High throughput never offsets violating a disqualifying constraint.

### 35.3. Weighted scoring must be approved upfront

Composite scores can aid decisions if stakeholders agree on weights beforehand and formulas stay transparent. Never adjust weights after seeing which product scored highest.

### 35.4. `UNKNOWN` is not zero

Having never tested recovery neither proves lack of support nor proves compliance. Mark `NOT_TESTED` with associated risk and follow-up action.

## 36. Report uncertainty, not just averages

~~~text
A p99 across five runs: 65, 67, 70, 66, 68 ms
B p99 across five runs: 70, 73, 71, 75, 74 ms
~~~

Reports should include median p99 across runs, min/max or spread, per-run sample counts, and dispersion. If reporting confidence intervals, explain the method and assumptions.

### 36.1. Correlated requests

One million requests hitting the same hot key are not equivalent to one million independent random samples. Avoid falsely narrow confidence intervals built on broken independence assumptions.

### 36.2. Compare at aligned target load

Never place A's p99 at 50k QPS next to B's p99 at 10k QPS as equivalent experiments without explicit caveats.

### 36.3. Do not claim statistical significance without testing it

Without an appropriate statistical test, write "observed difference" and "run variation" rather than claiming "statistically significant."

### 36.4. Business significance

A being 3% faster while doubling operational overhead is rarely attractive if both systems already pass the SLO.

## 37. Limitations must be listed specifically

- Dataset larger than RAM was not tested.
- Cross-region latency was not measured.
- AZ/Region failover was not tested.
- B received less index tuning than A.
- Synthetic data lacked legacy schema fields.
- Batch writes/high-cardinality aggregates were not tested.
- Production audit logging was not enabled.
- Price model excludes support and egress.
- Insufficient runs to stabilize p99.9.
- Extreme hot-tenant skew was not exercised.

### 37.1. Limitations guide safe use of a report

A scoped report remains highly valuable when readers know exactly what is proven and where risk stays open.

### 37.2. Never claim "100% stability"

"Zero errors observed across five 15-minute runs of workload Q1" is accurate; claiming the system never fails is not.

### 37.3. Missing evidence on a decision driver

If the architecture hinges on hot-tenant performance yet tests skipped hot tenants, that gap may block selection rather than sitting as a footnote.

## 38. Reusable comparison report structure

A concise yet thorough report covers:

1. **Decision question:** what problem is the selection solving?
2. **Business constraints:** access patterns, SLOs, durability, RPO/RTO, data residency.
3. **Candidates and versions:** engines, managed tiers, drivers, JDK, toolchain.
4. **Environment/topology:** CPU/RAM/disk/network/Region/zones/placement.
5. **Database configuration:** indexes, schemas, consistency, replication, capacity, caching.
6. **Dataset:** records, bytes, skew, field distributions, seed/generator.
7. **Workload protocol:** operation mix, offered load, clients, duration, warmup.
8. **Observed results:** multiple runs, latency percentiles, successes/errors, resource telemetry.
9. **Cost/reliability/security:** measured vs. estimated with clear provenance.
10. **Assumptions and unknowns:** sources, confidence, review dates.
11. **Limits/sensitivity:** untested scenarios and rank-reversal breakpoints.
12. **Conclusion/decision record:** recommendation, conditions, owners, next validation.

### 38.1. Executive summaries do not stand alone

Summaries should link directly to underlying evidence and conditions—never turn a scoped test into a blanket slogan.

### 38.2. Reading order

Put the business question and hard constraints ahead of benchmark tables so readers immediately see what is non-negotiable.

### 38.3. Technical appendices

Lengthy configurations, histogram exports, and manifests can live in appendices or an artifact store, provided the report cites clear paths/versions with intact access permissions.

## 39. Example conditional executive summary

> Under a workload of 55% point GETs, 20% tenant-time listings, 23% writes/updates, and 2% deletes on a 200 GiB synthetic dataset, Candidate A met target p99 and error-rate SLOs at target load while Candidate B had lower estimated cost. However, measurements omitted multi-Region failover and production tenant skew. We recommend running the two missing experiments before making the final choice.

### 39.1. Avoid absolutes

Replace "A has the best performance" with "A achieved lower p99 under workload W at load Y for the two documented configurations."

### 39.2. Do not confuse meeting an SLO threshold with being the best product

When two engines both satisfy the latency SLO, cost, support, recovery, and developer effort should decide.

### 39.3. State recommendation status explicitly

Provisional, recommended with conditions, rejected due to hard constraint, or insufficient evidence. An honest report need not crown a winner prematurely.

## 40. Decision record: capture *why*, not just *what*

~~~yaml
decision:
  id: ADR-DB-042
  status: proposed
  date: 2026-11-14
  question: choose NoSQL storage for Orders read/write workload
  options:
    - Candidate A, configuration A-3
    - Candidate B, configuration B-2
  recommendation: Candidate A, conditional
  reasons:
    - Meets target point-read latency at tested peak load
    - Query contract coverage is higher for current application
  constraints:
    - Tenant isolation verified
    - Backup RPO/RTO must be validated separately
  assumptions:
    - A-01
    - A-02
  outstandingEvidence:
    - Hot-tenant load test
    - Cross-region recovery drill
  rollbackCriteria:
    - New model violates data correctness invariant
  benchmarkRefs:
    - experiment-orders-group-01
  owners:
    - platform-tech-lead
    - product-owner
~~~

This is an illustrative template. "Recommendation: Candidate A" does not imply final approval; `status: proposed` indicates an unapproved draft.

### 40.1. ADRs are living versioned records

When constraints or engine versions change, create a new revision or superseding ADR per governance—never overwrite historical evidence silently.

### 40.2. Document rejected alternatives

If a candidate cannot meet range queries within budget, state why explicitly rather than omitting it from the write-up.

### 40.3. Record decision-reversal triggers

For instance, if actual cache hit ratio falls below 70% or traffic quadruples, re-run key scenarios and revisit the choice.

## 41. Java: safely capturing runtime metadata

A Java 17+ utility can collect non-sensitive JDK metadata:

~~~java
import java.time.Instant;
import java.util.Map;
import java.util.TreeMap;

public final class BenchmarkRuntimeSnapshot {
    public static Map<String, String> capture(String runId) {
        Map<String, String> info = new TreeMap<>();
        info.put("runId", runId);
        info.put("recordedAtUtc", Instant.now().toString());
        info.put("javaVersion", System.getProperty("java.version"));
        info.put("javaVendor", System.getProperty("java.vendor"));
        info.put("runtimeVersion", System.getProperty("java.runtime.version"));
        info.put("vmName", System.getProperty("java.vm.name"));
        info.put("osName", System.getProperty("os.name"));
        info.put("osArch", System.getProperty("os.arch"));
        info.put("availableProcessors",
                 String.valueOf(Runtime.getRuntime().availableProcessors()));
        return Map.copyOf(info);
    }
}
~~~

### 41.1. Never dump all system properties

System properties and environment variables often hold API tokens, proxy passwords, DB URIs with credentials, or secrets. Use an **allowlist** of approved fields.

### 41.2. `System.getProperty` only shows the runtime view

`availableProcessors` shows the JVM/container effective view, not total host CPU quotas or topology. Collect node/container resource metrics from the infrastructure layer too.

### 41.3. Separate driver metadata

JDK properties do not reliably list exact MongoDB/AWS SDK/Cassandra driver versions. Extract them from dependency lockfiles, build manifests, or library metadata and attach to artifacts.

### 41.4. Runtime flags

Heap and GC JVM flags influence benchmarks; record allowlisted/sanitized flags without printing full command lines that might contain secrets.

## 42. Java: generating a fingerprint for allowlisted configuration

A benchmark harness can canonicalize **non-sensitive** configuration fields and hash them to detect configuration drift between runs.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Map;
import java.util.TreeMap;

public final class ConfigFingerprint {
    public static String sha256(Map<String, String> safeConfig) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            TreeMap<String, String> ordered = new TreeMap<>(safeConfig);
            for (Map.Entry<String, String> entry : ordered.entrySet()) {
                byte[] key = entry.getKey().getBytes(StandardCharsets.UTF_8);
                byte[] value = entry.getValue().getBytes(StandardCharsets.UTF_8);
                digest.update(intToBytes(key.length));
                digest.update(key);
                digest.update(intToBytes(value.length));
                digest.update(value);
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    private static byte[] intToBytes(int n) {
        return new byte[] {
                (byte) (n >>> 24), (byte) (n >>> 16),
                (byte) (n >>> 8), (byte) n
        };
    }
}
~~~

### 42.1. Pass an explicit `safeConfig`

For example, include only `engineVersion`, `readConcern`, `writeConcern`, `shardCount`, `region`, `queryContractVersion`, and `driverVersion`. Never pass all environment variables or raw URIs/credentials.

### 42.2. Fingerprints do not replace manifests

Differing digests prove configs changed, not *what* changed. Keep the allowlisted config readable inside the artifact manifest.

### 42.3. A config hash is not a cryptographic signature

A plain SHA-256 checksum does not prove authorship or prevent tampering with both file and hash. When tamper-evident auditing is required, use artifact signing, IAM controls, and proper provenance chains.

### 42.4. Pay attention to canonicalization

Enforce deterministic ordering, explicit encoding, and length-prefixed keys/values to prevent ambiguity. Never hash raw JSON with unstable field order and chase phantom config diffs.

## 43. Record database configs from authoritative sources

Where available, capture three values per setting:

~~~text
DECLARED: value in IaC / application config
OBSERVED: value returned by database/management APIs
EFFECTIVE: value applied to the specific operation
~~~

### 43.1. "Effective" can override defaults

Clients may override timeouts, read preference, or consistency per request; database defaults alone may not reflect the benchmarked operations.

### 43.2. Never read secrets just to prove configuration

Config extractors should fetch policy/mode names and references—never raw access tokens, passwords, or KMS keys. Use a least-privilege metadata-read role.

### 43.3. Attach source and timestamp

Record the sanitized API/query provenance and `capturedAtUtc`. A console screenshot from another day does not prove the setting active during measurement.

### 43.4. Drift detection

Compare IaC manifests against observed server configuration on critical fields. If they diverge, log drift and decide whether the run is invalid or represents a new observed scenario.

## 44. Benchmark reports need versioning too

Evaluation spans multiple iterations:

~~~text
Experiment group: orders-db-eval-2026
Run group v1: baseline query mix
Run group v2: corrected tenant skew
Report rev 1: preliminary
Report rev 2: cost model updated
Decision ADR rev 1: conditional
~~~

### 44.1. Workload changes require version bumps

Report rev 2 must never shift the mix from 80/20 to 60/40 while silently keeping rev 1 p99 tables as if nothing changed.

### 44.2. Metric formula changes also need revisions

If rev 1 measured QPS in physical SDK calls while rev 2 counts logical operations, never place both side by side without explicit notes.

### 44.3. Single source of truth for reports

Maintain a central manifest/experiment catalog linking every run ID to exact versions, configs, and results. Avoid detached Excel or Markdown tables stripped of provenance.

### 44.4. Errata and corrections

If you discover a latency histogram was distorted by coordinated omission, issue an explicit correction/retraction instead of silently editing old conclusions.

## 45. Confounding variables to eliminate or analyze

| Confounder | Possible Impact | Mitigation |
|---|---|---|
| Cloud noisy neighbor | CPU/network contention | Repeat runs, monitor steal/throttle |
| Incomplete indexing | Abnormally slow queries | Log index state, match scenario |
| Delayed autoscale | Tail latency spikes | Log autoscale events |
| Cold client pool | Connection setup overhead | Warmup or isolate cold scenario |
| Unequal cache hit rate | One side reads RAM more | Report cache hit/miss |
| Bottlenecked load generator | Fails to hit offered load | Monitor client CPU/network |
| Differing retry policies | Inflates calls and hides errors | Report logical/physical attempts |
| Replica lag | Reads serve stale data | Report freshness/consistency |
| Compaction or repair | I/O latency spikes | Log background tasks |
| Cross-AZ networking | Higher RTT | Standardize placement/latency budget |
| TLS disabled on one side | Asymmetric crypto overhead | Match security modes |
| Different dataset sizes | Caching and selectivity differ | Hold data profiles equivalent |

### 45.1. Confounders do not vanish in long runs

A long run may cross multiple autoscaling or compaction waves; keep event timelines instead of assuming noise averages out cleanly.

### 45.2. When noise is production reality

If production routinely experiences index refreshes or repairs, do not exclude them from every experiment. Maintain separate clean baselines and realistic operational runs.

### 45.3. Keep evidence when disqualifying a run

If invalidating a run due to load-generator CPU saturation, log the run ID, pre-defined rule, and telemetry evidence—never delete artifacts.

## 46. Report failure tests and durability assumptions

Evaluations extend beyond steady-state speed. When fault tolerance drives selection, add controlled scenarios:

~~~text
F1: kill one database node during 80% GET / 20% write load
F2: disconnect one AZ temporarily
F3: introduce 100ms inter-region latency
F4: restart client and replay ambiguous write outcomes
F5: restore from backup into isolated environment
~~~

### 46.1. Capture pre-fault baseline

Node health, replication lag, cluster topology, quorum state, and in-flight writes at the instant of fault injection.

### 46.2. Record a UTC timeline

Fault injection start, first errors, failover/recovery, catch-up, cutover, and full recovery in UTC.

### 46.3. Never claim "zero data loss" without an oracle

Track acknowledged logical writes and reconcile after recovery per consistency/transaction semantics—do not rely on healthy API exit codes alone.

### 46.4. Measure RPO/RTO by business operation

A restarted database whose indexes or APIs cannot yet serve valid requests is not business-recovered.

### 46.5. Test scope and safety

Inject faults only in approved environments with clear stop conditions and owners. Never run destructive experiments in production outside approved procedures.

## 47. Cost per successful business operation

Suppose two configurations serve the same 100 million successful operations per month:

\[
\mathrm{CostPerMillionSuccessfulOps}
=\frac{\mathrm{MonthlyCost}}{\mathrm{SuccessfulOps}/10^6}.
\]

### 47.1. Choosing the denominator

Do not divide by total attempted SDK requests when one logical operation requires 5 calls or triggers retries. Use successful business operations to measure delivered value.

### 47.2. Tie cost to workload

Cost per million operations has no generic meaning across varying payload sizes, query complexity, or Regions. Always attach workload/version and rate assumptions.

### 47.3. Fixed cost components

A reserved cluster has fixed baseline cost even at low QPS; cost per operation drops with utilization. Compare at both expected load and peak.

### 47.4. Never trade correctness for cost

A cheaper option that misses freshness, durability, or tenant isolation targets is ineligible; cost never buys out hard constraints.

## 48. Do not confuse list price with the real invoice

### 48.1. Price snapshot

Record the pricing page/calculator URL, Region, lookup date, and currency. Today's report must not be assumed permanently valid as cloud pricing evolves.

### 48.2. Discounts

Reserved/savings-plan/enterprise discounts vary by organization. When unknown, report public list pricing alongside estimated discount bands rather than inventing a single discounted quote.

### 48.3. Egress

Cross-AZ/cross-Region transfer and client egress can swing comparisons; state clearly whether they are included.

### 48.4. Backup/PITR

30-day retention, snapshots, and restore drills add storage and transfer charges. Never price only "active data."

### 48.5. Human operations

On-call rotation, security patching, upgrades, and incident recovery carry high uncertainty yet are never free.

## 49. Evidence-backed conclusion table template

| Claim | Observation | Evidence ref | Assumption | Limitation |
|---|---|---|---|---|
| A meets target p99 | p99 at target load | run-group-A | Workload W1 representative | Holiday peak untested |
| B costs less in base scenario | Cost estimate model v2 | pricing-snapshot-P | Dataset grows 30%/year | Discounts unknown |
| A adds ops overhead | Self-managed duties listed | ops-assessment-O | Team staffing unchanged | Person-hours unmeasured |
| B meets query Q3 contract | Integration test outcomes | contract-Q3 | Index mode retained | Very large tenants untested |

### 49.1. Claim-level traceability

Every consequential claim must trace back to specific results, artifacts, or analyses—not just a summary slide.

### 49.2. Assumption references

Cross-reference A-01/A-02 from the assumptions register so impact analysis is straightforward when forecasts shift.

### 49.3. Without evidence, do not phrase as fact

If long-term storage was not tested, state "expected based on docs/modeling," never "observed in testing."

## 50. Pre-release checklist for comparison reports

### 50.1. Identification

- [ ] Experiment ID, report revision, UTC run timestamps, and owner recorded.
- [ ] Exact engine/managed API versions, Java runtime, SDK/driver, and load generator pinned.
- [ ] Config/IaC revisions and immutable image digests recorded.

### 50.2. Environment/config

- [ ] Node class/capacity/Region/zones/network placement documented.
- [ ] Replication, consistency, durability, indexes, partitioning, TTL, and cache settings described.
- [ ] Client retries/timeouts/pools and load generator limits documented.
- [ ] Observed configs/drift and background activity captured.

### 50.3. Dataset/workload

- [ ] Schema/query contracts, records/bytes/distributions/seeds documented.
- [ ] GET/write mix, payload sizes, hot keys, tenants, and page limits reflect targets.
- [ ] Cold/warm state, open/closed loop, offered-load stages, and durations documented.

### 50.4. Measurement

- [ ] Success/error/timeout/retry counts reported per logical operation.
- [ ] p50/p95/p99/p99.9 latencies (where sample size permits), achieved throughput, and saturation reported.
- [ ] Client/server CPU, I/O, cache, memory, capacity throttles, and telemetry sources attached.
- [ ] Multiple runs, sample sizes, and appropriate uncertainty summaries reported.

### 50.5. Conclusions

- [ ] Equivalent functional/operational contracts compared, or non-equivalences flagged explicitly.
- [ ] Statements classified as measured/configured/assumed/unknown/not tested.
- [ ] Price snapshot, sensitivity assumptions, and limitations documented.
- [ ] Evidence links, hard constraints, decision owners, and next steps stated.
- [ ] Zero credentials/PII inside artifacts or logs.

This checklist is for **engineers authoring benchmark reports**, not an evaluation rubric for this lesson itself.

## 51. Exercise 1 — Reviewing an under-specified benchmark claim

A slide reads: "NoSQL A is 2.5× faster than NoSQL B, so choose A."

1. List at least 12 questions that must be answered before accepting the claim.
2. Group those questions by version, configuration, dataset, workload, measurement, and assumptions.
3. What constitutes comparing the same logical business operation?
4. If one side uses weaker ACKs, can you claim "A is faster under the same durability contract"?
5. Rewrite the claim into a scoped, non-overreaching statement.
6. What evidence must accompany the selection recommendation?

## 52. Exercise 2 — Building a Java/NoSQL version inventory

A team uses Java 21, MongoDB Java driver, Cassandra Java driver, AWS SDK, and YCSB, yet the report merely writes "recent Java, stable databases."

1. Create an inventory table listing each component and exact version/commit.
2. Explain how driver retry/pooling versions affect QPS.
3. Show how to pin container image digests and dependency versions.
4. During a cluster rolling upgrade, what extra information must be logged?
5. If a cloud provider hides internal engine builds, how should you report it?
6. Change a driver minor version and design an A/B run plan avoiding confounders.

## 53. Exercise 3 — Non-equivalent consistency configurations

Candidate A uses single-replica write acknowledgment; B uses majority/quorum durability.

1. Which settings must be recorded before comparing latency?
2. Why does higher QPS alone fail to prove engine A is superior?
3. Define a business durability target independent of engine config names.
4. How could you design a comparison under an equivalent durability objective?
5. If exact normalization is impossible, what caveat must be stated?
6. Propose a fault test checking outcomes after a node failure.

## 54. Exercise 4 — Dataset fits in one candidate's cache

Dataset size is 100 GB; Candidate A has 128 GiB RAM/node while B has 32 GiB RAM/node. The report states only "10 million records."

1. Why is record count insufficient?
2. How should physical/index size, cache hit ratio, and hot-key distributions be recorded?
3. Propose distinct cold and warm scenarios.
4. How does dataset growth to 2 TB alter inferences?
5. When comparing under an equal cost budget, how should both setups be sized?
6. Write an unbiased limitation statement.

## 55. Exercise 5 — Tenant-skewed workloads

80% of requests target 2% of tenants, including one tenant with a very wide partition.

1. Why do uniform random benchmarks mislead here?
2. Design a Zipfian or empirically matched generator.
3. Document per-tenant size distributions and hot-key concentration.
4. Choose metrics capturing p99 per tenant tier/hot bucket.
5. Propose a sensitivity test where the hot tenant grows traffic 4×.
6. If one system uses bucketing and the other fan-out, how do you compare business query cost fairly?

## 56. Exercise 6 — Load generator bottlenecking the test

A 4-vCPU load generator hits 100% CPU at 15,000 requests/second while database CPU sits at 20%.

1. Can you conclude the database caps out at 15k QPS?
2. Which client/generator telemetry must be logged?
3. How do you pre-define an invalid-run rule?
4. When scaling out the load generator, what must remain constant?
5. How do open-loop and closed-loop generators behave differently when the server slows?
6. Explain coordinated omission and how to detect it.

## 57. Exercise 7 — Low p99 hiding high timeouts

Candidate A reports p99 = 40 ms on successful requests while 5% time out at a 2-second deadline; B reports p99 = 90 ms with 0.01% timeouts.

1. Looking at p99 alone, which wins, and why is that insufficient?
2. Should error/timeout rates be reported separately or folded into latency?
3. Define achieved successful throughput vs. offered load.
4. Against an SLO of p99 < 100 ms and error rate < 0.1%, which passes?
5. If the SDK retries timeouts three times, how do logical and physical latencies diverge?
6. Draft a properly scoped conclusion.

## 58. Exercise 8 — Multiple runs and confidence intervals

Five p99 runs:

~~~text
A: 65, 68, 64, 70, 66 ms
B: 72, 69, 73, 71, 74 ms
~~~

1. Compute median/min/max p99 across runs for each side.
2. Why not cite only A's 64 ms run?
3. Can you average per-minute p99s into an overall p99?
4. If one million requests hit the same hot key, how do independence assumptions break down?
5. Outline a run/block-level bootstrap approach for correlated data.
6. Does this latency gap alone justify migration, or does it require cost/risk evaluation?

## 59. Exercise 9 — MongoDB versions and index plans

Two MongoDB clusters share the same engine name, yet one has a compound index and reads primary while the other has only a single-field index and reads secondary.

1. Which fields must appear in the manifest?
2. How do `explain`/query plans and selectivity clarify interpretation?
3. How do read preference and read concern impact freshness/latency?
4. With 10-second replica lag, can the faster read be treated as functionally equivalent?
5. Specify identical query contracts and aligned indexes for comparison.
6. How should topology and balancing/compaction state be captured?

## 60. Exercise 10 — DynamoDB capacity modes and pricing

One candidate uses DynamoDB on-demand, another provisioned capacity with autoscaling. QPS exhibits hourly spikes.

1. Record all capacity modes/limits plus consumed/throttled units.
2. Why not extrapolate peak cost from low-traffic pricing?
3. How does eventual GSI read semantics skew fairness against strong `GetItem`?
4. How do SDK retry policies alter physical requests and billing?
5. Design a cost sensitivity check at 3× traffic.
6. With internal server builds hidden, how do you still keep results reproducible?

## 61. Exercise 11 — Cassandra/ScyllaDB with compaction backlog

Candidate A is a Cassandra cluster running a 30-day table loaded with tombstones; Candidate B is a freshly seeded ScyllaDB cluster with clean data. Both run identical QPS.

1. Why are their data states non-equivalent?
2. Record engine versions, CL, RF, partitioner, compaction strategy, and SSTable counts.
3. Propose both a clean baseline and a production-like aged run.
4. How do you evaluate wide partitions and hot tenants?
5. Capture repair/compaction timelines to explain tail latency.
6. When two engines differ in features, how should guarantee differences be documented?

## 62. Exercise 12 — Redis without persistence vs. AOF

A team benchmarks Redis A without persistence against Redis B running AOF with business-mandated `fsync`.

1. Which exact persistence settings must be logged?
2. Is comparing raw write latency fair with respect to durability?
3. How would failover/restart tests empirically verify data loss?
4. When client pipelining boosts throughput, how does latency interpretation shift?
5. If dataset approaches `maxmemory` and eviction triggers, which metrics must be reported?
6. Draft an executive summary noting limitations of both setups.

## 63. Exercise 13 — Search index with a different analyzer

OpenSearch index B enables new synonyms while Elasticsearch index A uses an older tokenizer. Top-K results differ while B shows lower p99.

1. Is comparing raw p99 without result quality valid?
2. Log mappings, analyzers, plugins, refresh intervals, shard counts, and index versions.
3. When should `recall@K`, `precision@K`, `NDCG`, or ground-truth labels be used?
4. If B has not finished indexing source events, how must freshness be reported?
5. How does concurrent indexing + search differ from read-only search testing?
6. If a candidate needs a separate CDC pipeline, which costs must be included?

## 64. Exercise 14 — Under-specified manifest

A file contains only:

~~~yaml
database: nosql
nodes: 3
threads: 100
qps: 50000
latency: 12
~~~

1. List missing version and environment fields.
2. What unit, percentile, and measurement boundary does `latency: 12` represent?
3. Does `qps: 50000` measure raw attempts or successful logical operations?
4. What CPU, RAM, disk, and placement specs are missing from `nodes: 3`?
5. How should dataset, workload, seed, and consistency settings be added?
6. Rewrite the manifest with `schemaVersion` and `artifactRefs`.
7. How do you prevent secrets from leaking into manifests?

## 65. Exercise 15 — Configuration changes mid-run

During a 30-minute run, an autoscaler scales from 2 to 6 nodes at minute 12, and an index build completes at minute 20.

1. Can you report "2-node configuration reached 50k QPS"?
2. What event timeline and observed node-count series must be logged?
3. Which analysis phases should the run be split into?
4. Does an autoscale latency spike reflect realistic mode behavior or invalidation?
5. If IaC declared 2 nodes yet 3 were observed at start, which count is reported?
6. Propose a pre-test rule governing configuration drift.

## 66. Exercise 16 — Cost under shifting assumptions

A report assumes 80/20 GET/write, 1 TB dataset, 95% cache hit, single Region. Business now forecasts 45% writes and 4 TB dataset in 18 months.

1. Which assumptions changed?
2. What additional index, backup, egress, and capacity items must enter the cost model?
3. Which sensitivity scenarios expose rank reversals?
4. If one candidate is self-managed, how do you model on-call/upgrade labor?
5. Why must cost per million successful operations be bound to workload?
6. Write a conditional recommendation and a follow-up test plan.

## 67. Exercise 17 — High confidence claimed from a single run

A benchmark executes one 3-minute run of 100,000 requests with zero observed errors, and the team claims "99.9999% reliability."

1. Why is that inference mathematically and operationally invalid?
2. How do error budget/SLO and statistical confidence differ?
3. What additional runs, durations, and failure drills are needed?
4. If requests correlate along hot keys, how does effective sample size change?
5. Rephrase zero observed errors accurately without overclaiming.
6. Separate steady-state error rate from durability under node failover.

## 68. Exercise 18 — Tracing every claim to evidence

A report recommends B for being "cheaper, more stable, and more query-flexible," supported by just one QPS table.

1. Convert those three assertions into testable claims.
2. Which metrics, tests, and artifacts does each claim require?
3. Separate measured costs from estimated future pricing.
4. Define "more stable" via SLOs, variance, error rates, or failover metrics.
5. What query corpus, contracts, and coverage back up "query flexibility"?
6. Build a claim–evidence–assumption–limitation matrix.
7. What status applies to claims lacking evidence?

## 69. Exercise 19 — Reviewing another team's report

You receive a detailed report lacking config digests, driver versions, or raw histograms.

1. Draft 10 questions a reviewer must send back.
2. With only dashboard screenshots, what can and cannot be verified?
3. How do you request immutable artifacts without exposing credentials?
4. When a managed provider's internal version is `unknown`, how can end-to-end behavior still be verified?
5. Propose the next report revision and gap list.
6. When is a report adequate for a prototype yet insufficient for production cutover?
7. If the author selected the best of ten runs, what selection bias is introduced?

## 70. Exercise 20 — Designing a complete NoSQL selection report

A multi-tenant SaaS evaluates a document DB, wide-column DB, and managed key-value DB for a Java application:

~~~text
GetOrderById:            55%
ListOrdersByTenantTime:  20%
CreateOrder:             15%
UpdateOrderStatus:        8%
DeleteExpiredOrder:       2%

Peak logical load:   25,000 operations/s
Data now:            200 GiB
Business need:       No cross-tenant leakage
Required RPO/RTO:    To be supplied by owners
~~~

Design the experimental report:

1. Write the decision goal, business queries, and correctness contracts.
2. Set hard constraints for tenant isolation, durability, RPO/RTO, and data residency.
3. Build an exact version inventory across engine, JDK, drivers, OS, images, and benchmark tools.
4. Create topology/config tables per candidate, covering consistency and indexes.
5. Generate synthetic data with a stable seed, tenant skew, and value-size distributions.
6. Specify offered-load stages, cold/warm scenarios, and fault/recovery runs.
7. Define latency, throughput, error, and cost metrics alongside denominators.
8. Repeat runs, pick statistical/uncertainty summaries, and log confounders.
9. Build an assumptions register with owner, source, confidence, and review date.
10. Run sensitivity sweeps for workload mix, data growth, and hot-tenant traffic.
11. Link every key claim to an evidence reference and limitation.
12. Present a multi-dimensional matrix instead of crowning a raw-QPS winner.
13. Author a conditional ADR with follow-up experiments, sign-offs, and rollback criteria.
14. Audit the artifact bundle to guarantee zero secrets/PII leakage.
15. Explain how to reproduce results six months later after engine/SDK upgrades.

## 71. Summary: comparison reports are conditional evidence, not slogans

When selecting a NoSQL database, throughput and latency numbers only hold meaning when you know **which data model, which software versions, which configurations, which workload, and which measurement methodology** produced them.

Core principles:

1. **Record exact versions.** Engine builds, managed-service modes, Java/JDK, drivers/SDKs, tool versions, and commit/image digests can all alter behavior.
2. **Record effective configuration.** Replication, consistency, durability, indexes, sharding, TTL, caches, connection pools, retries, and capacity modes are never minor details.
3. **Document topology.** CPU/RAM/storage/IOPS, Region/AZ placement, networking, and load generators belong inside the experiment definition.
4. **Datasets and workloads define benchmark meaning.** Row/byte counts, skew, hot tenants, document sizes, query mix, and concurrency must match application access patterns.
5. **Separate physical attempts from successful logical operations.** SDK retries and timeouts turn one command into multiple calls, distorting QPS and cost.
6. **Report latency distributions and failures together.** p50/p95/p99, offered load, achieved throughput, errors/timeouts, resource saturation, and measurement scope belong side by side.
7. **Keep warm/cold states explicit.** JIT, caches, index builds, compaction, background jobs, and autoscaling shift tail latency.
8. **Repeat runs and state uncertainty.** One best run never represents typical or peak behavior; sample size and correlation govern confidence.
9. **Do not force identical internals across engines.** Compare equivalent business capabilities and guarantees, flagging any non-equivalence explicitly.
10. **Evaluate multiple axes.** Cost, reliability, backups/RPO/RTO, security, operations, lock-in, and engineering effort often decide winners even when QPS is close.
11. **Make assumptions explicit.** Every assumption carries a source, confidence level, owner, and sensitivity analysis.
12. **Separate observed, configured, estimated, hypothesized, unknown, and not tested.** Never disguise untested assumptions as facts.
13. **Retain manifests, raw artifacts, and evidence lineage.** Every key claim traces back to run IDs, configs, scripts, and metrics.
14. **Version reports properly.** Update revisions and publish transparent errata whenever workloads, metric formulas, or analysis scripts change.
15. **State limitations and next experiments explicitly.** A conditional conclusion is far more useful than an unsupported absolute claim.
16. **Put correctness and hard constraints ahead of winners.** A fast system violating tenant isolation, durability, or RTO never wins on low p99 alone.
17. **Tie cost comparisons to workloads and pricing timestamps.** List prices, on-demand/provisioned modes, backups, egress, growth, and on-call assumptions must stay transparent.
18. **Avoid tuning and sampling biases.** Lock evaluation protocols upfront, alternate run order, and never cherry-pick the best run.
19. **Capture rationale in ADRs.** Recommendations carry owners, conditions, unknowns, rejected alternatives, and rollback/review triggers.
20. **Reproducibility means verifying claims independently.** Runs need not match to the millisecond, yet documentation must allow others to verify bounds and explain variance.

Whenever reviewing any NoSQL comparison table, ask:

> **"Which versions, configurations, and assumptions produced these numbers; do they match our real system constraints; and if an assumption shifts, does the conclusion still stand?"**








