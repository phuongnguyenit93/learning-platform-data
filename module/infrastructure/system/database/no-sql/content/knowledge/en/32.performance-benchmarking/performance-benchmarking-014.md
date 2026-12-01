# Before/After Comparison With Documented Configurations and Conditions

## 1. The Problem: What Does "Faster After Optimization" Mean?

A Java engineering team running a NoSQL system reports:

> "After adding a new index, p99 dropped from 120 ms to 45 ms and throughput jumped 30%."

That is an eye-catching result, yet not enough to prove the index caused it. Between the two measurements, other factors could have shifted:

- The dataset shrank due to TTL cleanup.
- Caches were already warm during the second run.
- The driver was upgraded or its connection pool size changed.
- The load generator ran on a different host closer to the database cluster.
- Actual traffic dropped during off-peak hours.
- Index build had finished, whereas compaction was still active during the first measurement.
- Several requests timed out in the second run and were excluded from the p99 calculation.
- The query changed its projection, consistency level, or returned record count.
- The cluster added a replica or shard that never made it into the report.

Therefore, a **before/after comparison** is not simply taking two measurements; it is a designed experiment recording **the variable changed, conditions held fixed, sampling rules, success criteria, and the confidence bounds of the conclusion**.

Within the **Performance and Benchmarking** chapter of **NoSQL Database**, this lesson explains how to structure reproducible, verifiable comparisons across query tuning, Java drivers, caching, partitioning, replication, transactions, and integrated systems.

**Principle:** Do not ask merely "how much faster did it get?" Ask: "faster on which operations and conditions, measured at what boundary, did correctness or cost change, and did the improvement truly come from the tested change?"

## 2. From Engineering Change to Measurable Hypothesis

Suppose the system exposes:

```text
GET /customers/U42/orders?status=PAID&limit=50
```

The team plans to add a compound index in MongoDB.

A strong hypothesis:

> Across 12 million orders, indexing `customerId + status + createdAt` will reduce **driver-level query p99 latency** by at least 25% at 2,000 offered req/s without raising error rates, altering returned results, or degrading write throughput by more than 5%.

This hypothesis defines:

1. **Subject:** which query.
2. **Treatment:** adding the exact index.
3. **Baseline:** current configuration without that index.
4. **Dataset:** volume and distribution.
5. **Load:** arrival model and rate.
6. **Primary metric:** p99 query latency.
7. **Minimum worthwhile effect:** at least 25%.
8. **Guardrails:** errors, correctness, write throughput.
9. **Windows:** duration, warm-up, and repetition count must be specified alongside it.

A weak statement:

> "Adding an index makes NoSQL faster."

It lacks the specificity needed to decide whether to ship or roll back.

## 3. Defining Baseline, Candidate, and Treatment

- **Baseline (A):** the existing system before change, including configuration, data, and measurement setup.
- **Candidate/treatment (B):** the system after applying solely the change under evaluation.
- **Controlled variables:** factors kept equivalent between A and B.
- **Confounders:** extraneous factors that also shifted and may bias outcomes.
- **Outcome/response variables:** latency, throughput, errors, cost, correctness, etc.
- **Guardrail metrics:** metrics that must not regress past set limits.

### 3.1. One Variable Changed, Many Metrics Observed

For instance, adding an **index** is the treatment, while read latency, write latency, index size, ingestion lag, and compaction are outcomes. Multiple metrics changing does not mean "multiple treatments."

### 3.2. Changing Multiple Things at Once

If at the same time:

```text
A -> B:
  + compound index
  + raise pool 100 -> 400
  + enable Redis cache
  + weaken write concern
```

and p99 drops, you cannot attribute the gain solely to the **compound index**. You tested a **release bundle**, not an isolated single change.

### 3.3. Ask the Right Question First

Two different questions exist:

- *"Is release package B better than release A?"* Comparing the whole bundle is valid.
- *"How much did the new index alone improve performance?"* You must hold the other changes constant or run multi-branch experiments.

State the exact question at the top of the report.

## 4. A Comparison Rests on Three Pillars of Evidence

```text
                  Change Hypothesis
                          |
             +------------+-------------+
             |            |             |
             v            v             v
        Equivalence   Performance   Correctness
        A/B setup     latency/QPS   invariants/data
             |            |             |
             +------------+-------------+
                          |
                          v
                 Scoped Conclusion
```

A trustworthy optimization decision requires:

1. **Equivalence evidence:** workloads, datasets, hardware, and material conditions are comparable.
2. **Performance evidence:** multiple metrics, multiple load levels, variance, and uncertainty bounds.
3. **Correctness evidence:** returned payloads, consistency, durability, and operation semantics did not change unintentionally.

If B runs faster by skipping validation or serving stale data outside contract, B is **not an equivalent optimization**.

## 5. Define Identical Operations in A and B

A comparison starts by locking the **operation contract**.

Example:

```yaml
operation:
  name: GetOrderById
  request: "read order O100 from authoritative database"
  result: "one order; 14 requested fields"
  payloadP50Bytes: 2048
  readConsistency: "primary read; exact config recorded"
  onNotFound: "valid absence, counted separately"
  start: "before synchronous Java driver call"
  end: "after result decode or exception"
  timeoutMs: 250
  retries: "disabled for controlled baseline comparison"
```

This is an experimental specification, not executable YAML configuration.

### 5.1. Did a `GET` Change Its Returned Payload?

If A returns the full document while B projects only `id, status`, the difference may come from **projection**, not the index or driver.

### 5.2. Did a Query Change Semantics?

`WHERE status='PAID'` differs from `WHERE status IN ('PAID','CAPTURED')`. Two runs are not the same workload if result sets differ.

### 5.3. A Batch Does Not Equal a Single Item

An RPC writing 100 items cannot be compared to an RPC writing 1 item using `requests/s` alone; also report successful `items/s`.

### 5.4. A Workflow Does Not Equal a Single DB Command

An end-to-end checkout spanning Order, Inventory, and Payment cannot be placed side-by-side with a single DynamoDB `UpdateItem` latency and both called "checkout latency."

## 6. Measurement Boundaries Must Stay Consistent

Diagram:

```text
Client
   |
   v
Gateway
   |
   v
Java API  --> Redis Cache
   |
   v
Repository / SDK
   |
   v
NoSQL Coordinator
   |
   v
Storage/Replica
```

Possible measurement boundaries:

| Boundary | Start → End | Meaning |
|---|---|---|
| HTTP end-to-end | Client send → response receipt | What the caller experiences |
| Java handler | Enter controller/handler → response complete | Application-side processing |
| Repository method | Enter DAO → return/throw | Mapping + driver + DB |
| Driver call | Pre-command → result/error | Pool/network/server/retries |
| Server execution | Server receipt → execution finish | Database internal service time |
| Transaction | Begin → commit ACK/abort | Full transaction scope |
| CDC freshness | Source commit → sink query visible | End-to-end propagation |
| Business workflow | Create intent → confirmed/final state | Cross-service journey |

**A's driver p99 = 18 ms and B's HTTP p99 = 45 ms are not directly comparable**, even for the same underlying read.

### 6.1. Measure Multiple Boundaries in Parallel

To explain *why* performance shifted, track end-to-end, driver, server, pool waits, caching, and JVM together. Just keep the **primary metric** fixed and treat supporting layers as diagnostic evidence.

### 6.2. Never Add Component p99s

Percentiles are non-linear. Gateway p99 + driver p99 does not automatically equal HTTP p99.

### 6.3. Keep Units Consistent

Standardize ms, µs, req/s, ops/s, bytes/s; clearly distinguish MB (\(10^6\)) from MiB (\(2^{20}\)).

## 7. Capture Before/After Snapshots of Database Configuration

Writing "MongoDB 3 nodes" or "Cassandra 6 nodes" is not enough. Capture every factor affecting performance:

- Database engine, version, and edition.
- Node count, vCPUs, RAM, and instance type.
- Disk type, capacity, IOPS/throughput caps, and burst behavior.
- Replication factor, quorum/write concern, and read consistency.
- Shard/partition count and partitioning policy.
- Index definitions and index build state.
- Compression settings, cache sizes, and memory/heap limits.
- Compaction and flush policies where relevant.
- Rate limits, provisioned vs. on-demand capacity.
- Transaction and serial consistency settings.
- Concurrent backups, repairs, CDC, and monitoring loads.
- Topology across AZs/regions and network RTTs.
- Ongoing maintenance, rollouts, or migrations.
- Node health and replication lag.

### 7.1. Record Exact Versions

"Newer version" is vague. Capture semantic versions/builds, feature flags, and compatibility versions. Even a patch release can alter query planners or connection handling.

### 7.2. Is New Topology the Treatment?

If B scales from 3 to 6 nodes, that is a **scale-out experiment**, not "pure query tuning." Compare both cost and performance per resource unit.

### 7.3. Managed Services

Record region, plan/tier, autoscaling settings, capacity caps, provisioned throughput, and service quotas. An autoscaling event triggering inside B breaks baseline equivalence.

## 8. Capture Java, Driver, and Application Configuration

A minor Java change can reshape NoSQL measurements dramatically.

| Group | Settings to Record |
|---|---|
| Runtime | Java version, JVM flags, GC algorithm, heap, container CPU/memory limits |
| Driver | Library version, sync/async/reactive API, timeouts |
| Connections | Pool min/max, idle TTL, wait queue settings |
| Retries | Max attempts, backoff, jitter, retryable error classes |
| Serialization | BSON/JSON/Protobuf, POJO mapper and version |
| Threads | Worker pools, event-loops, virtual threads if used |
| Spring | Spring Boot/Data versions, cache/repository annotations |
| Query execution | Batch size, page size, projection, consistency |
| Telemetry | Metrics/logging/tracing sampling rates |
| Security | TLS, auth mechanisms, wire compression |
| JVM warm-up | JIT state, class loading, hot code paths |

### 8.1. Native Driver vs. Mapper

If A uses raw MongoDB `Document` while B switches to `Spring Data MongoRepository`, repository latency includes mapping and abstraction overhead. Separate **driver-level** effects from **application-level** effects.

### 8.2. Pool Sizing

Pool 50 vs. 200 changes wait-queue behavior. If your goal is evaluating an index, hold pool settings constant or declare the pool change as a second variable.

### 8.3. Tracing Overhead

Enabling 100% tracing on one variant and 0% on the other introduces a confounder. Keep sampling identical or measure instrumentation overhead separately.

### 8.4. JIT and GC

Running B after the JVM has warmed up while A suffers cold starts favors B for reasons unrelated to the database. Control warm-up and monitor JVM GC pauses deliberately.

## 9. Datasets: Beyond Raw Record Counts

Two datasets with 10 million documents still perform differently if:

- Document size distributions differ.
- Field cardinality and selectivity differ.
- Null/missing field ratios differ.
- Keys and tenants distribute differently.
- Compressibility differs.
- Update/delete/tombstone densities differ.
- Index sizes differ.
- Working set fit in RAM/page cache differs.
- TTL expired records before B ran.
- Partition/archive ages differ.

### 9.1. Document the Dataset

```yaml
dataset:
  totalDocuments: 12000000
  p50DocumentBytes: 1800
  p95DocumentBytes: 12500
  maxDocumentBytes: 450000
  tenants: 12000
  hotKeyDistribution: "Zipfian, parameter recorded"
  recentWritesPercent: 15
  deletedOrExpiredPercent: 8
  indexes: ["_id", "customerId_createdAt"]
  seed: 20261114
```

### 9.2. Starting from the Same Snapshot Helps, Yet Isn't Always Enough

Cloning A and B from the same snapshot minimizes initial skew. Once workloads start running, compaction, index fragmentation, and caches can diverge. Record snapshot time, restore method, and warm-up duration.

### 9.3. When Datasets Cannot Be Cloned

Production A/B tests may rely on data slicing or tenant cohorts with statistical adjustments. State clearly that such results carry more observational caveats than tightly controlled experiments.

### 9.4. Sensitive Data

Never copy PII or payment credentials into benchmark environments without authorization and controls. Generate synthetic data matching realistic statistical distributions instead.

## 10. Key Distribution and Hot Partitions

A uniform-key test can produce glowing p99 numbers; in production, one tenant generating 60% of traffic can turn one partition hot.

Common distributions:

- Uniform.
- Zipfian.
- 80/20 hotset.
- Sequential inserts.
- Latest/newest records.
- Tenant-weighted.
- Day/night diurnal cycles.
- Geographic locality.
- Bursts/event spikes.

### 10.1. Fixed Seeds?

Sharing random seeds and keyspaces keeps A and B comparable on the same request sequence. Still, one single seed can get lucky—run across multiple predefined seeds.

### 10.2. Same Logical Key Distribution, Different Physical Placement

Changing partition keys or sharding rules keeps logical keys identical while shifting physical hotspots—precisely the effect you want to observe.

### 10.3. "More Nodes" Won't Save One Hot Key

If all writes serialize on a single logical key or partition leader, adding nodes will not scale throughput proportionally.

### 10.4. Break Out Metrics by Tenant and Partition

Track p99 and throttling per tenant and key class, not just cluster-wide averages.

## 11. Workload Mix: Reads, Writes, Scans, and Transactions

Illustrative mix:

| Operation | Request Share | Definition |
|---|---:|---|
| GetOrderById | 50% | Point read, 2 KiB, existing key |
| ListOrdersByCustomer | 20% | Index query, page size 50 |
| UpdateOrderStatus | 15% | Conditional update, expected version |
| CreateOrder | 10% | Insert + unique operation ID |
| ArchiveOldOrders | 5% | Paginated batch/scan |

A 100%-`GET` benchmark overvalues a new index while hiding its write amplification.

### 11.1. Keep Denominators Identical

If mix ratios measure **requests**, do not silently switch to **items** or **bytes** between runs.

### 11.2. Mixed vs. Isolated Workloads

Isolated read/write runs pinpoint raw ceilings; mixed workloads capture real resource contention. Run and report both when helpful.

### 11.3. Time-of-Day Drift

Measuring A at peak hour and B late at night breaks equivalence. Use reproducible load generators or properly adjusted paired canary observations.

## 12. Offered Load, Achieved Throughput, and Goodput

Keep definitions consistent:

\[
\text{Offered RPS}=\frac{N_{\text{scheduled arrivals}}}{\Delta t}
\]

\[
\text{Completed RPS}=\frac{N_{\text{completed requests}}}{\Delta t}
\]

\[
\text{Goodput}=\frac{N_{\text{successful, correct operations}}}{\Delta t}
\]

Illustrative 60-second example:

```text
Scheduled:       300,000 requests -> 5,000 offered req/s
Completed:       282,000 requests -> 4,700 completed req/s
Correct success: 279,000 requests -> 4,650 good ops/s
Failures:          3,000
Pending at cutoff:18,000
```

**Never call 5,000 req/s the database's throughput when it only completed 4,700/s.**

### 12.1. Classify All Outcomes

Successes, legitimate not-founds, CAS conflicts, timeouts, throttles, HTTP 5xx, validation errors, cancellations, and unknown write outcomes must each be categorized cleanly per operation contract.

### 12.2. Count Retries Accurately

One logical request can trigger three physical DB attempts. Track logical end-to-end latency separately from physical attempt rate.

### 12.3. Never "Improve" Latency by Dropping Errors

If B returns errors faster than A, success-only p99 can drop while successful completions fall. Guardrails must catch that immediately.

## 13. Open-Loop vs. Closed-Loop Changes the Comparison

**Open-loop:** requests arrive on a schedule largely independent of prior completion times.

**Closed-loop:** each worker waits for a response before sending the next request.

```text
Open-loop:
  issue at scheduled times -> queue may grow

Closed-loop:
  request -> response -> next request
```

### 13.1. Why Choose Up Front?

When systems slow down, closed-loop reduces send rates automatically, introducing **coordinated omission** and making tails look cleaner than real independent arrivals.

### 13.2. Never Switch Models Between A and B

A running open-loop at 3,000 RPS and B running closed-loop with 200 workers are not directly comparable even if observed goodputs look close.

### 13.3. Match Offered Load

To compare p99 at a target traffic level, test A and B at the **exact same scheduled arrival rate**; if B stalls, record pending queues and errors—never lower load for B until it passes and declare "lower p99."

### 13.4. Match Concurrency Sweeps Explicitly

A separate experiment might fix 100/200/400 workers to map concurrency curves. Label it clearly as a closed-loop concurrency sweep, not a fixed-arrival test.

## 14. Warm-Up, Cold-Start, and Cache State

Clean tests typically follow:

```text
Prepare -> Warmup -> Ramp -> Steady-state measurement -> Drain
```

At the same time, **cold-start** may deserve its own measurement:

- Cold Java JVM/JIT.
- Empty connection pools.
- Empty Redis caches.
- Cold OS page cache.
- Cold DB buffer cache.
- Unwarmed new index structures.
- Node freshly restarted after failover.

### 14.1. Never Run A Cold and B Warm

Running A first warms OS page caches that B inherits right after. A single `A -> B` sequence rarely isolates carry-over effects.

### 14.2. Reducing Carry-Over Bias

- Warm both A and B under the exact same policy.
- Randomize run order.
- Use `A-B-B-A` / `B-A-A-B` paired sequences when configs can toggle cleanly.
- Separate cold-start benchmarks from steady-state benchmarks.
- Flush caches only when the test protocol calls for it.
- Track cache hit ratio and page-cache usage continuously over time.

### 14.3. Cache Hit Ratio Is a Key Variable

A at 40% cache hit vs. B at 95% explains most of a latency drop. If adding caching is the treatment, that is the intended effect; if testing an index, that is a confounder.

### 14.4. Respect TTL Horizons

A 10-minute test when TTL is 30 minutes misses expiration waves and cache refresh storms completely.

## 15. Compaction, TTL, GC, and Steady State

Many NoSQL engines (especially LSM-based) perform heavy background work:

- Memtable flushes.
- SSTable compaction.
- Tombstone cleanup.
- Index maintenance.
- Anti-entropy repair.
- Replication catch-up.
- Backups/snapshots.
- TTL expiration sweeps.
- Storage reclamation.

### 15.1. Avoid Overly Short Benchmarks

Running B right after seeding before compaction kicks in yields higher short-term throughput than long-term steady state.

### 15.2. Verify Steady State

Run long enough to monitor CPU/disk, pending compactions, backlogs, heap/GC, and p99. Never claim sustained capacity while backlogs grow endlessly.

### 15.3. Snapshot and Maintenance State

If A ran during a backup while B ran without one, the difference may have nothing to do with the code change.

### 15.4. Log Maintenance Periods Rather Than Discarding Bad Runs Silently

Define exclusion or stratification rules (maintenance vs. clean) *before* seeing results—never throw out an inconvenient run post-hoc just because it looked slow.

## 16. Isolating Changes and Managing Confounders

Suppose the treatment is `MongoDB add compound index`:

```text
CONTROLLED:
  MongoDB version, node count, instance size
  Dataset, keys, query, projection
  Java version, driver, pool
  Load generator, offered load
  Read concern, read preference
  Warmup and measurement duration

TREATMENT:
  index {customerId:1,status:1,createdAt:-1}

OBSERVED:
  latency, goodput, write cost, index size
  query plan, scanned keys/docs, CPU/disk
```

### 16.1. Document Unavoidable Deviations

Record honestly:

```text
Known deviation:
  B ran on different availability zone
  median network RTT increased 2ms
```

Never delete this line to make tables look tidier.

### 16.2. "One Variable Only" Is a Goal, Not Always Possible

In production, migrations sometimes require simultaneous schema backfills, index builds, and app changes. When isolation is impossible, explicitly report the effect as **the rollout bundle's combined impact**.

### 16.3. Temporal Correlation Is Not Proof of Causation

"After the change" establishes sequence, not cause. Use control groups, canaries, or repeated reversals (`A-B-A`) to strengthen causal confidence.

## 17. Ordering Runs: `A/B`, `A/B/A`, and `ABBA`

A simple sequence:

```text
Run 1: A
Run 2: B
```

remains vulnerable to time drift.

Stronger patterns when feasible:

```text
A -> B -> A
```

or:

```text
A -> B -> B -> A
B -> A -> A -> B
```

### 17.1. Why Alternate Order?

If hosts warm up gradually or noisy neighbors fluctuate over hours, alternating A and B cancels systematic time-order bias.

### 17.2. When Changes Are Not Easily Reversible

Repartitioning keys rewrites massive datasets. Clone two clusters from the exact same snapshot and run controlled comparisons, or execute multiple matched pairs from equivalent seeded baselines.

### 17.3. Never Run A and B Concurrently on Contended Shared Infrastructure

Two benchmarks sharing disk, network, or DB clusters interfere with each other. Concurrent runs test multi-tenancy contention, not isolated before/after performance.

### 17.4. Lock Run Sequences Before Starting

Never keep re-running B until you luck into a pretty run and publish only that cherry-picked attempt.

## 18. Repeated Runs and Variance

A single p99 measurement fails to capture experimental uncertainty.

Illustrative 5 paired runs at identical load:

| Run | A p99 (ms) | B p99 (ms) | B/A ratio |
|---|---:|---:|---:|
| 1 | 95 | 68 | 0.716 |
| 2 | 100 | 73 | 0.730 |
| 3 | 92 | 70 | 0.761 |
| 4 | 98 | 69 | 0.704 |
| 5 | 96 | 71 | 0.740 |

Numbers are illustrative.

### 18.1. Why Pair Runs?

When each pair `(A_i, B_i)` shares seeds, dataset conditions, and contiguous time blocks, **within-pair differences** cancel out some day-to-day or cluster drift noise.

### 18.2. Do Not Treat Requests Within One Run as Independent Trials

One million requests inside a single run are not one million independent experiments: requests share GC pauses, shard hotspots, network bursts, and compaction waves.

### 18.3. Report Per-Run Distributions

Report median, min/max, or spread of p99 **across runs**, alongside pooled histograms only when underlying populations match validly.

### 18.4. Choose Repetitions Based on Variance

No magic run count fits every workload. Small effect sizes paired with high variance demand more runs or tighter environment control before deciding.

## 19. Latency Statistics: Beyond a Single Mean

A solid report separates:

- p50: typical experience.
- p90/p95: slower tier.
- p99/p99.9: tail behavior.
- Mean: average resource residency / Little's Law.
- Histogram: full shape.
- Timeout rate: operations failing the deadline.

### 19.1. Never Average Interval p99s into a Total p99

Never average minute-by-minute p99s. Compute percentiles over the full pooled sample population or via properly mergeable quantile sketches.

### 19.2. Tail Percentiles Need Ample Samples

Computing p99.9 over 1,000 samples hinges on a single tail observation. Gather enough samples and duration so one outlier doesn't dictate decisions.

### 19.3. Never Hide Timeouts

If B boasts `p99(success) = 30 ms` while 20% of requests time out, that is not a win for an SLO requiring "99% of requests succeed within 100 ms."

### 19.4. Keep Histogram Policies Matched

If A uses 3-significant-digit HdrHistogram while B uses coarse `0–100`/`100–1000 ms` buckets, fine p99 differences aren't comparable. Standardize recording libraries, bucket configs, and aggregation rules.

## 20. Absolute and Relative Improvement Metrics

Suppose:

```text
A p99 = 120 ms
B p99 = 75 ms
```

**Absolute change:**

\[
\Delta L=L_B-L_A=75-120=-45\ \text{ms}
\]

**Percentage reduction (baseline A as denominator):**

\[
\text{Latency reduction \%}
=\frac{L_A-L_B}{L_A}\times 100
=\frac{120-75}{120}\times100=37.5\%
\]

Suppose:

```text
A goodput = 3,800 ops/s
B goodput = 4,560 ops/s
```

**Goodput increase:**

\[
\frac{4{,}560-3{,}800}{3{,}800}\times100=20\%
\]

### 20.1. Percentage Points Differ from Percent

Error rate dropping from 2% to 1% is a **1 percentage-point reduction** and a **50% relative reduction**.

### 20.2. Always Label Direction Clearly

Lower latency is better; higher goodput is better; lower error is better; lower cost is better. Never publish an ambiguous "+20% improvement" column without units and direction.

### 20.3. Avoid Dividing by Near-Zero Baselines

If A's timeout rate is 0%, describing B's 0.1% timeout rate as an "infinite percent increase" is unhelpful. Report absolute differences, raw counts, and confidence bounds.

## 21. Statistical Significance vs. Engineering Significance

An observed gap can be:

- **Statistically significant** yet too tiny to matter practically.
- **Practically huge** yet inconclusive due to high variance.
- Inflated by a single incident-tainted run.
- An artifact of picking favorable metrics after peeking at results.

### 21.1. Pre-Register Acceptance Thresholds

Example:

```text
Ship B if:
  p99 GetOrderById improves >= 20% at 3,000 offered RPS
  successful goodput is non-inferior by 5%
  error rate increase <= 0.1 percentage point
  write p99 regression <= 10%
  no correctness regression
```

This is an illustrative policy; align real gates with SLOs and business risk.

### 21.2. p-Values Alone Are Insufficient

A tiny p-value reveals neither effect magnitude nor business relevance. Report effect sizes, confidence intervals, run counts, and exact conditions.

### 21.3. Guard Against p-Hacking

Never keep tweaking metrics or collecting extra runs until a result looks favorable and then report only the winning slice. Pre-register primary metrics and guardrails; label post-hoc discoveries clearly as exploratory.

## 22. Confidence Intervals and Per-Run Bootstrapping

Across multiple paired runs, you can estimate uncertainty on the **per-run effect** (such as p99 difference or log ratio) by bootstrapping at the paired-run/block level.

Conceptual steps:

```text
Pairs: (A1,B1), (A2,B2), ... (An,Bn)
Effect per pair: d_i = B_i - A_i

Repeat many times:
  resample whole paired runs with replacement
  compute aggregate paired effect

Use percentiles of resampled effects
to describe estimated uncertainty.
```

### 22.1. Why Not Bootstrap Individual Requests Ignoring Correlation?

Requests within one run correlate through shared caches, GC pauses, compaction, and queues. Naive request-level resampling underestimates uncertainty and produces overly narrow intervals.

### 22.2. CI of Individual p99s Differs from CI of the Difference

"Two individual p99 confidence intervals overlap" does not automatically imply zero real difference. Estimate the paired difference directly when runs are paired.

### 22.3. Confidence Intervals Do Not Guarantee the Future

CIs reflect the sampling model under measured test conditions; they make no promises once datasets, hardware, or traffic mixes shift.

### 22.4. When Sample Runs Are Scarce

Invest in collecting more runs or tightening environment controls instead of pretending two noisy runs yield precise intervals.

## 23. Standardizing Load-Test Conditions

Every comparison report must document:

```text
Load model: open-loop / closed-loop
Target offered RPS: 500, 1000, 2000, 3000 ...
Actual scheduled and issued arrivals
Warmup: 5 minutes
Ramp: 2 minutes
Measure: 15 minutes
Drain: until outstanding outcomes resolved
Retries: disabled or fixed policy
Key distribution: specified
Thread count/connections: specified
```

### 23.1. Fixed-Arrival Comparison

At identical 2,000 offered req/s, compare p99, errors, and goodput between A and B. If one variant saturates, report queues/timeouts honestly rather than hiding them.

### 23.2. Capacity Comparison

Sweep multiple offered rates for each candidate to find **maximum SLO-compliant capacity**, such as "p99 < 100 ms and error rate < 0.1% sustained for 20 minutes."

### 23.3. Never Compare Two Unbounded "Max Throughputs"

10k/s at 3 s p99 is completely different from 8k/s at 50 ms p99. Usable SLO-compliant capacity may clearly favor the second configuration.

## 24. Throughput–Latency–Error Curves

Illustrative data:

| Offered req/s | A goodput | A p99 | B goodput | B p99 |
|---:|---:|---:|---:|---:|
| 500 | 500 | 12 ms | 500 | 11 ms |
| 1,000 | 999 | 20 ms | 999 | 15 ms |
| 2,000 | 1,990 | 58 ms | 1,996 | 30 ms |
| 3,000 | 2,850 | 170 ms | 2,980 | 75 ms |
| 4,000 | 3,000 | 760 ms | 3,720 | 190 ms |

At light load, B shows small gains; near saturation, B helps much more yet still hits an upper bound.

### 24.1. Knee Point

Where additional offered load drives latency up steeply while goodput barely budges signals saturation approaching.

### 24.2. SLO Capacity

With a 100 ms p99 target, the table suggests B sustains 3,000 offered req/s while A fails before then—subject to error budgets and sustained soak validation.

### 24.3. Do Not Interpolate Into Overly Exact Promises

Sparse load steps do not prove exact capacity of "3,451 RPS." Add intermediate measurements near the decision threshold if precision matters.

## 25. Results Must Pair Performance with Errors, Timeouts, and Correctness

A before/after table should include:

| Metric | A | B | Assessment |
|---|---:|---:|---|
| Offered RPS | 2,000 | 2,000 | Equal |
| Goodput | 1,985/s | 1,994/s | Slight increase |
| p50 latency | 18 ms | 14 ms | Improved |
| p95 latency | 70 ms | 45 ms | Improved |
| p99 latency | 132 ms | 81 ms | Improved |
| Timeout rate | 0.50% | 0.20% | Improved |
| Business conflicts | 0.25% | 0.25% | Unchanged |
| Incorrect/stale beyond contract | 0 | 0 | No regression |
| Server CPU p95 | 68% | 74% | Higher |
| Storage per million records | 5.0 GiB | 6.1 GiB | Larger |
| Write p99 | 48 ms | 56 ms | Regression |

Numbers are illustrative. **Read optimizations** often trade off write latency and storage footprint; evaluate the whole contract.

## 26. Case Study: Before/After NoSQL Indexing

Problem: MongoDB collection holds 12 million orders. Query:

```javascript
db.orders.find({
  customerId: "U42",
  status: "PAID"
}).sort({ createdAt: -1 }).limit(50);
```

Baseline has only index:

```javascript
{ customerId: 1 }
```

Candidate adds a compound index:

```javascript
db.orders.createIndex({
  customerId: 1,
  status: 1,
  createdAt: -1
});
```

### 26.1. Hypothesis

The compound index reduces scanned index keys/documents and eliminates blocking sort work for this exact query shape.

### 26.2. Variables to Hold Constant

- Same MongoDB version, servers, and hardware.
- Same 12 million documents and key distribution.
- Same filter, sort, projection, and limit.
- Same client-side measurement boundary.
- Same read concern and read preference.
- Same concurrency and offered load.
- Same cache warm-up policy.

### 26.3. Supporting Observations

- `explain` plan and winning index.
- Total keys examined and documents examined.
- Sort stage / memory usage.
- Index size.
- Read p50/p95/p99.
- Insert/update p99.
- Disk/CPU during index build and steady state.

### 26.4. Index Build Must Finish Before Steady-State Comparison

Measuring B while foreground/background index building is still running on primary or replicas muddies steady-state numbers. Meanwhile, **index build duration** is a crucial rollout metric on its own.

### 26.5. Same Query Plan Does Not Guarantee Identical Speed

Data skew, cache warmth, and write contention can still alter runtime. Conversely, always capture `explain` output to confirm the new index actually drove the latency drop.

## 27. Case Study: Changing Partition Keys in Cassandra

Old table:

```text
orders_by_tenant
partition key = tenantId
```

One huge tenant accumulates tens of millions of orders and massive traffic. Candidate adds time bucketing:

```text
partition key = (tenantId, yyyyMM)
clustering key = (createdAt, orderId)
```

### 27.1. This Is a Data-Model Change, Not Just Code

- Existing data must be backfilled/repartitioned.
- Cross-month queries must query multiple partitions.
- Pagination tokens change.
- Some queries speed up while others pay fan-out costs.
- Retention, TTL drops, and compaction behavior change.

### 27.2. Verify Invariants Before and After

Identical order sets returned over any time window; zero missing or duplicated rows from migration.

### 27.3. Workload Matrix

Measure:

1. Latest-month query.
2. Cross-12-month query.
3. Insert new order.
4. Update order status.
5. Hot-tenant reads.
6. Small-tenant reads.
7. Sustained compaction/repair load.

### 27.4. Key Metrics

Per-tenant p99, partition size distribution, tombstones scanned, coordinator fan-out, goodput, CPU/disk, and read consistency.

### 27.5. Avoid Semantic Mismatches

If B queries only the current month while A scans full history, they are no longer equivalent operations. State filter criteria explicitly.

## 28. Case Study: DynamoDB Scan to Query/GSI

Baseline uses `Scan` filtering on `customerId`. Candidate adds a GSI and calls `Query`.

```text
A: Scan Orders + FilterExpression(customerId)
B: Query CustomerOrdersGSI with partition key customerId
```

### 28.1. Expected Gain

B reads far less data per query, reducing consumed capacity and latency.

### 28.2. Compare Under Matching Read Contracts

A DynamoDB GSI supports eventual consistency rather than strongly consistent base-table reads. If the API requires strong/authoritative reads, swapping strong `Scan` for eventual GSI `Query` changes the semantic contract.

### 28.3. GSI Backfill

Adding a GSI incurs backfill consumption, index storage, and ongoing write replication costs. Measure steady state only after backfill completes, and report migration cost separately.

### 28.4. Cost and Operational Metrics

- Consumed read capacity.
- Index write capacity.
- Throttling events.
- GSI storage size.
- p99 Query latency.
- Items scanned vs. returned.
- Staleness/freshness lag if relevant to SLAs.

### 28.5. Look Beyond p50

B may cut average latency yet worsen throttling on hot partitions if the new GSI key causes write/read skew.

## 29. Case Study: Before/After Adding a Redis Cache

A reads MongoDB directly. B adds cache-aside with Redis.

```text
A: HTTP -> MongoDB
B: HTTP -> Redis (hit) / MongoDB (miss)
```

### 29.1. This Alters the Read Architecture

If the primary metric is **HTTP `GetProduct` latency** and slight staleness is acceptable, an API-level A/B comparison makes sense.

If the goal is benchmarking **MongoDB engine latency**, mixing B's Redis cache hits into DB latency numbers is invalid.

### 29.2. Break Out Three Request Paths

- Cache hits.
- Cache misses and origin refills.
- Cache errors/stale bypasses.

### 29.3. Do Not Benchmark Only Warm Cache

Test cold-start, TTL expiration bursts, Redis restarts, invalidation lag, and MongoDB fallback under miss storms.

### 29.4. Correctness Guardrail

If B serves a stale price at checkout, lower p99 still fails business correctness. Separate browsing caches from authoritative purchase checks.

### 29.5. Impact on Writes and Overall Cost

Adding Redis introduces invalidation events, cache writes, stampede risks, and consistency complexity. Total infrastructure cost may not drop if cache memory footprints are huge.

## 30. Case Study: Changing Consistency or Durability Levels

A writes to MongoDB with one write concern while B uses another; or A reads Cassandra at `ONE` while B uses `LOCAL_QUORUM`.

### 30.1. Changing Guarantees Creates a Trade-Off Experiment

Never say "B is faster than A on the same operation" without stating **the consistency contract changed**.

### 30.2. Measure the Full Trade-Off

- Latency and throughput.
- Read staleness window.
- Failure behavior.
- Durability across node loss.
- Availability when replicas lag.
- Conflict / LWT contention rates.

### 30.3. Correctness Belongs in the SLO

If business logic forbids overselling inventory, faster weak-consistency reads never replace atomic conditional writes at the source of truth.

### 30.4. When Trade-Offs Are Appropriate

Public catalog browsing may accept eventual consistency cleanly; financial commits demand strict guarantees. Tune consistency per use case rather than picking one global level purely to win overall p99.

## 31. Case Study: Scaling Shards or Replicas

A runs 3 nodes; B runs 6 nodes.

### 31.1. Frame the Question Properly

This is a **scale-out capacity experiment**:

- How much does SLO-compliant throughput rise?
- Does latency drop—or increase from cross-shard fan-out?
- Is load distributed evenly?
- How much does cost grow?
- How long do rebalancing and migration take?
- What is failure capacity when losing one node?

### 31.2. Never Count Nodes Without Hardware Specs

3 × 16-vCPU nodes differ from 6 × 4-vCPU nodes; aggregate cores, RAM, and network differ too.

### 31.3. Data Rebalancing

Right after scale-out, B may still be streaming chunks/ranges; separate rollout measurements from post-rebalance steady state.

### 31.4. Hot Keys Can Block Scale-Out

If a single leader/partition bottlenecks traffic, doubling shards won't scale it. Check per-shard utilization.

### 31.5. Cost Efficiency

B running 20% faster at 2x cost rarely makes sense if A already met SLO cleanly.

## 32. Case Study: Changing Batch Size

A writes one item per request; B batches 50 items per request.

### 32.1. Track Both Denominators

```text
RPC/s
Successful items/s
Items per batch
p99 batch completion time
p99 per-item acknowledgment latency
```

### 32.2. Define Per-Item p99 Honestly

If 50 items wait in a buffer until the batch fills, per-item end-to-end latency must include **batch accumulation wait time**, not merely the final network RPC.

### 32.3. Partial Failures

An HTTP 200 batch response can still report 10 failed items needing retries. Measure goodput in valid items, not whole batches assumed healthy.

### 32.4. Memory and Backpressure

Large batches reduce RPC counts while inflating heap allocations, tail latency, and retry amplification.

### 32.5. Ordering Semantics

When operations on the same key depend on order, batching or parallelizing can alter semantics. Verify correctness before claiming throughput gains.

## 33. Case Study: Transactions vs. Independent Writes

A runs two separate writes:

```text
Update inventory
Insert order
```

B wraps both inside a native transaction when supported by the database.

### 33.1. Scopes Differ

B enforces stronger atomicity. Higher latency reflects coordination cost to deliver that guarantee.

### 33.2. Hold the Business Contract Constant

If baseline A allows partial commits, you cannot recommend A merely for speed when business logic demands all-or-nothing atomicity.

### 33.3. Metrics to Track

- Committed transactions/s.
- Transaction abort/conflict rate.
- p99 commit latency.
- Items/partitions touched per transaction.
- Retry attempts.
- Lock/coordination time.
- Business invariant violations.

### 33.4. Do Not Treat `@Transactional` as Cross-Service Atomicity

A Spring DB transaction does not automatically cover an external HTTP Payment Service. When benchmarking full checkout, track Saga/idempotency steps and end-to-end completion separately.

## 34. Comparing Before/After CDC or Search Projections

A syncs search every 5 minutes in batches. B uses Change Streams / Kafka Connect for near-real-time updates.

### 34.1. Key Metrics Beyond QPS

- Source commit → CDC capture lag.
- Broker publish lag.
- Sink apply lag.
- Search query-visible freshness.
- Dropped or duplicated events.
- Index rebuild time.
- Source database overhead.
- Sink ingestion throughput.

### 34.2. How to Measure Visibility Lag

Emit 10,000 updates tagged with monotonic source versions; record source commit time and poll/observe when search returns each version to plot **end-to-end visibility lag**.

### 34.3. Clock Skew

Subtracting wall-clock timestamps emitted on different hosts introduces clock skew. Use trace correlation, same-host client-observed timestamps, or controlled clock-sync verification.

### 34.4. Propagating Deletes

B looks fast only if deletes propagate reliably too—dropped `DELETE` events break read-model consistency.

### 34.5. Recovery Testing

Test connector outages longer than log retention plus full resnapshots/reconciliation—not solely happy-path steady state.

## 35. Better Comparisons Through Per-Operation Breakdowns

An aggregate dashboard showing:

```text
All requests:
  A p99=100ms
  B p99=70ms
```

can conceal critical regressions:

| Operation | Traffic Share | A p99 | B p99 |
|---|---:|---:|---:|
| Read profile | 70% | 25 ms | 18 ms |
| Search product | 20% | 90 ms | 60 ms |
| Reserve inventory | 9% | 130 ms | 190 ms |
| Capture payment | 1% | 300 ms | 550 ms |

Overall p99 drops thanks to abundant fast reads while **critical revenue paths** degrade badly.

### 35.1. Never Pool Heterogeneous Populations Unlabeled

Stratify by operation, cache hit/miss, tenant tier, region, and request size first—and show aggregates only alongside the breakdown.

### 35.2. Simpson's Paradox

If A ran 80% heavy writes while B ran 10% heavy writes, overall latency drops even if every individual operation class got slower. Hold operation mixes fixed or weight results consistently.

### 35.3. Fixed Reference Weighting

You can normalize per-class measurements against a fixed reference workload mix while still reporting observed production shares separately.

## 36. Production A/B Testing With Live Traffic

When staging cannot mimic all production conditions, an **A/B test** splits traffic between control and candidate.

```text
                  Load Balancer / Router
                      /             \
                     v               v
                 Version A        Version B
                    |                |
                 NoSQL A?         NoSQL B?
```

### 36.1. Randomization Unit

Randomize by request, user, tenant, or key? If users rely on sticky sessions or read-your-writes across sequential calls, per-request randomization causes cross-over contamination.

### 36.2. Shared Database Confounding

If app instances A and B share one NoSQL cluster and you add a new index, both A and B benefit—**control is no longer isolated**. Isolating index treatments requires separate clusters, controlled query hints, or dedicated designs.

### 36.3. Cross-Talk Over Shared Resources

Sharing CPU or DB quotas lets A and B interfere with each other. Monitor shared contention signals.

### 36.4. Cohort Imbalance and Drift

Cohorts must match on geography, tenant size, payload size, time of day, and operation mix; run sample-ratio-mismatch (SRM) checks.

### 36.5. Safety and Correctness

Use dark/shadow traffic for safe read-only checks; never duplicate payment or inventory writes solely for A/B comparison.

## 37. Canary Rollouts and Before/After Time Series

A **canary** shifts a small fraction of traffic to B, ramping up only if guardrails stay green:

```text
1% -> 5% -> 25% -> 50% -> 100%
```

### 37.1. When Canaries Work Well

- Driver/config/app changes can toggle per instance.
- Rollback is fast.
- Metrics and alerts tag versions cleanly.
- Data schemas remain mutually compatible across A and B.

### 37.2. Global Schema/Index Changes

Building an index on a shared cluster impacts all traffic; app-level canaries cannot isolate database-wide index effects. Track database-wide telemetry and separate rollout phases.

### 37.3. Interrupted Time Series

When only one production cluster exists and toggling back to A is hard, compare before/after time series while controlling for seasonality, traffic volume, concurrent deploys, and incidents—recognizing causal certainty is weaker than randomized controls.

### 37.4. Pre-Defined Rollback Criteria

Set exact rollback triggers on p99, error rates, CPU, index build load, replica lag, and correctness checks up front—don't wait for 100% rollout to evaluate.

## 38. Comparing Deployments Across Multi-Phase Rollouts

Long migrations pass through distinct stages:

```text
Baseline A
  |
  v
Backfill phase
  |
  v
Dual-read/dual-write migration phase
  |
  v
Candidate B steady state
```

### 38.1. Do Not Hide Migration Costs Inside or Outside Steady State Silent

Report B's steady-state query gains alongside **separate metrics for backfill duration, peak resource usage, and any downtime**, since production must survive all phases.

### 38.2. Dual-Write Overhead

Writing both old and new schemas raises write latency during migration. Keep migration SLOs explicit rather than waving them off as "temporary."

### 38.3. Data Parity

Before cutover, reconcile record counts, checksums/sample queries, event ordering, delete/TTL propagation, permissions, and index completeness.

### 38.4. Reversibility

Changing partition keys or upgrading storage formats can make rollback hard. Test compatible backup/recovery paths beforehand.

## 39. Capturing Configs in a Machine-Readable Manifest

Illustrative experiment manifest:

```yaml
experiment:
  id: orders-query-index-2026-11
  objective: "Reduce p99 without write regression"
  owner: "data-platform"
  hypothesis: "Composite index reduces scanned documents"
  treatment:
    kind: "index"
    before: "customerId_1"
    after: "customerId_1_status_1_createdAt_-1"

environment:
  database:
    engine: "MongoDB"
    version: "record exact server build"
    topology: "3-node replica set"
    instanceType: "record exact CPU/RAM"
    disks: "record IOPS, throughput, size"
    readConcern: "record exact setting"
    writeConcern: "record exact setting"
    indexes: "snapshot DDL and build status"
  application:
    javaVersion: "record exact build"
    springVersion: "record if relevant"
    driverVersion: "record exact"
    poolMax: 100
    retries: "disabled for test"
    timeoutMs: 250
  client:
    location: "same region, separate host"
    hardware: "record CPU/RAM/NIC"
    loadTool: "record version and config"

dataset:
  sourceSnapshotId: "snapshot-001"
  records: 12000000
  seed: 20261114
  keyDistribution: "Zipfian"
  documentSize: "record p50/p95/p99"

workload:
  operation: "find customer paid orders, limit 50"
  offeredRatesRps: [500, 1000, 2000, 3000]
  model: "open-loop"
  warmupSeconds: 300
  measureSeconds: 1200
  repetitions: 5
  randomizedRunOrder: true

outcomes:
  primary: "p99 driver query latency"
  secondary: ["p50", "p95", "goodput", "cost"]
  guardrails: ["errors", "write p99", "correctness"]
  timeoutPolicy: "include all scheduled outcomes in SLI"

artifacts:
  configHash: "record actual hash"
  deploymentRevision: "record git commit"
  queryPlan: "store explain output"
  metricsLocation: "store link/path"
  notes: "record deviations and incidents"
```

This is a **documentation template**, not a native schema for a specific load tool.

### 39.1. Archive Both Before and After Manifests

Save separate manifests for A and B (or a joint manifest with explicit diffs) so later edits to "current" configs never destroy reproducibility.

### 39.2. Record Exact Hashes

Hashes of configs, container images, migration scripts, dataset generators, and test scripts pin the exact code executed—far better than writing "main branch that day."

### 39.3. Secrets Handling

Never place credentials in manifests. Reference secret versions or safe identifiers per security policy.

## 40. Documenting Configuration Changes as a Diff

Clear notation:

```diff
# Index change
- { customerId: 1 }
+ { customerId: 1, status: 1, createdAt: -1 }

# Unchanged
  readPreference: primary
  writeConcern: majority
  driverPoolMax: 100
  readTimeoutMs: 250
  queryLimit: 50
```

### 40.1. Configuration Drift

If post-run audits reveal A used pool = 50 while B used pool = 100, log it as a **deviation**. Either rerun with matched pools or reframe the conclusion as the combined index+pool bundle.

### 40.2. Flags and Implicit Defaults

Driver defaults shift across versions. Record the **effective resolved configuration**, not just explicitly overridden properties.

### 40.3. Query Plans

Save `explain` plans and query hints to prove the database optimizer actually picked the expected index.

## 41. Java: Timing the Exact Operation Boundary

Java 17 snippet illustrating timing an operation:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.LongAdder;

public final class OperationMetrics {
    private final LongAdder success = new LongAdder();
    private final LongAdder failures = new LongAdder();
    private final LongAdder totalNanos = new LongAdder();

    public <T> T around(
            String operationName,
            Callable<T> work
    ) throws Exception {
        long start = System.nanoTime();
        boolean ok = false;

        try {
            T result = work.call();
            ok = true;
            return result;
        } finally {
            long elapsed = System.nanoTime() - start;
            totalNanos.add(elapsed);
            if (ok) success.increment();
            else failures.increment();

            // Production: record into a histogram per low-cardinality
            // operationName and outcome; do not log every call.
        }
    }

    public long successes() { return success.sum(); }
    public long failures() { return failures.sum(); }
}
```

### 41.1. Why `System.nanoTime()`?

To measure elapsed duration safely inside one JVM unaffected by NTP wall-clock jumps. Never compare raw `nanoTime()` across separate hosts.

### 41.2. Do Not Measure Only Successful Calls

The `finally` block records durations on exceptions too. Production instrumentation should further distinguish timeouts, conflicts, not-founds, and invalid results.

### 41.3. Never Benchmark Using Per-Request `println`

Console I/O and stdout synchronization warp both p99 and throughput.

### 41.4. Use Histograms

`LongAdder` totals/counts give averages, not p99. Use HdrHistogram, Micrometer, or dedicated telemetry histograms.

## 42. Java: Micrometer for Measuring p99 and Outcomes

In Spring Boot, declare a `Timer`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;

public final class MeasuredOrderRepository {
    private final MeterRegistry registry;
    private final OrderStore store;

    public MeasuredOrderRepository(
            MeterRegistry registry,
            OrderStore store
    ) {
        this.registry = registry;
        this.store = store;
    }

    public Order getOrder(String orderId) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            Order result = store.getOrder(orderId);
            if (result == null) {
                outcome = "not_found";
            }
            return result;
        } catch (RuntimeException error) {
            outcome = "error";
            throw error;
        } finally {
            sample.stop(
                    Timer.builder("nosql.operation.duration")
                            .tag("operation", "getOrderById")
                            .tag("outcome", outcome)
                            .publishPercentileHistogram()
                            .register(registry)
            );
        }
    }

    public interface OrderStore {
        Order getOrder(String id);
    }
    public record Order(String id, String status) {}
}
```

### 42.1. Consistent Instrumentation Across A and B

Both A and B must share identical Timer definitions, tags, and histogram configs. If B adds instrumentation, measure or disclose its overhead.

### 42.2. Never Use Dynamic IDs as Tags

Unbounded `orderId` or `tenantId` tags explode metric cardinality and overload monitoring backends.

### 42.3. Endpoint Latency Still Differs from Driver Latency

A repository `Timer` excludes HTTP gateway, queue, and JSON rendering delays. Pair it with distributed trace spans and end-to-end ingress SLIs.

## 43. Java: Running the Same Deterministic Key Sequence Across Runs

Simple helper feeding the same seed-driven workload to A and B:

```java
import java.util.List;
import java.util.Random;
import java.util.function.Function;

public final class ReadWorkload {
    private final List<String> orderIds;
    private final long seed;

    public ReadWorkload(
            List<String> orderIds,
            long seed
    ) {
        this.orderIds = List.copyOf(orderIds);
        this.seed = seed;
    }

    public void runOnce(
            Function<String, ?> operation,
            int count
    ) {
        Random rng = new Random(seed);
        for (int i = 0; i < count; i++) {
            String id = orderIds.get(
                    rng.nextInt(orderIds.size())
            );
            operation.apply(id);
        }
    }
}
```

This merely **replays identical key choices from a seed**—it is not yet a trustworthy load generator.

### 43.1. What It Keeps Equivalent

Given the same ordered key list, seed, and iteration count, both runs issue the exact same key sequence in one JVM.

### 43.2. What It Misses

- Realistic Zipfian skew.
- Concurrent execution.
- Open-loop arrival schedules.
- Latency histograms.
- Error accounting.
- Fixed-duration measurement windows.
- Transaction correctness checks.
- Generator saturation monitoring.

### 43.3. Never Confuse Loop Completion Rate with Open-Loop Throughput

If A finishes 10,000 sequential calls in 1 second while B finishes in 2 seconds, that is closed-loop throughput. Fixed-arrival comparisons require an independent schedule driver.

## 44. Java: Separating Cache, Query, and API Request p99

Consider a cached service:

```java
public Order getOrder(String id) {
    Order cached = redisCache.get(id);
    if (cached != null) return cached;
    return mongoStore.getById(id);
}
```

Timing `getOrder` measures the **API/service operation**. Timing `mongoStore.getById` measures **origin read latency** exclusively on cache misses.

### 44.1. How Regressions Hide

If B raises cache hits from 70% to 95%, overall API p99 may drop while origin MongoDB miss p99 actually climbs due to colder long-tail keys.

### 44.2. Breakdown Report

```text
HTTP:
  offered, goodput, p50/p95/p99

Cache:
  hits, misses, hit p99, miss p99

NoSQL:
  driver p99, server p99, read bytes, retry

Correctness:
  staleness, wrong result, consistency violations
```

### 44.3. Never Mix Populations

Do not claim "MongoDB p99 improved" when most calls served Redis hits; compare origin DB metrics solely over origin calls.

## 45. Operational Telemetry Explains *Why* Numbers Changed

When B lowers p99, verify **why** by collecting:

- Per-node and per-shard CPU.
- Memory and OS page-cache hits.
- Disk latency, IOPS, and throughput.
- Network RTT, bandwidth, and packet loss.
- Connection pool wait times and active connections.
- Request queuing and admission waits.
- JVM GC pauses and allocation rates.
- Index hits and keys/documents scanned.
- Partition skew and hot keys.
- Replication lag and quorum latencies.
- Compaction and flush backlogs.
- Cache hit/miss rates and evictions.
- Retries, throttles, and OCC conflicts.
- CDC and search visibility freshness.
- Latency tails by region, tenant, and operation.

### 45.1. Diagnostic Telemetry Never Replaces User Outcomes

Lower server CPU means nothing if HTTP p99 climbed. Fewer scanned index keys may not improve goodput if network RTT or locks dominate.

### 45.2. Verify Healthy Baselines

If A suffered a background incident while B ran clean, isolate the incident or rerun—never exploit an anomalous incident to make B look better.

## 46. Compare Operating Cost, Not Latency Alone

Consider two architectures:

```text
A:
  3 nodes x $/hour
  p99 75 ms
  goodput 3,000/s

B:
  6 nodes x $/hour
  p99 45 ms
  goodput 3,700/s
```

B is faster, yet is the added spend justified?

### 46.1. Cost per Million Correct Operations

\[
C_{1M}
=
\frac{\text{Total cost during window}}
{\text{Successful correct operations}/10^6}
\]

Include compute, storage, data transfer, provisioned capacity, caches, replication, and CDC pipelines where in scope.

### 46.2. Storage Trade-Offs

Adding a compound index increases disk footprint and write amplification. B may win read p99 while raising total monthly cost.

### 46.3. Network and Egress Overhead

Cross-region replication, verbose logging, and index builds drive transfer and storage bills—often acting as hard guardrails at scale.

### 46.4. SLO-Compliant Cost

In practice, teams optimize for **minimum cost meeting SLOs with N+1 failover headroom**, not lowest possible p99 at any price.

## 47. Structure of a Strong Benchmark Report

A complete report includes:

1. **Decision summary:** Ship / Do not ship / Need more data, with explicit scope.
2. **Hypothesis and primary metric:** pre-registered.
3. **Changes:** diff of configs, code, and indexes.
4. **Environment:** hardware, topology, DB/driver versions.
5. **Dataset:** size, distributions, snapshot IDs.
6. **Workload:** operation definitions, mix, arrival model.
7. **Method:** warm-up, duration, repetitions, run order.
8. **Results:** p50/p95/p99, goodput, errors, correctness, cost.
9. **Variability:** per-run table / CIs, outliers, deviations.
10. **Mechanism:** query plans, CPU, index stats, queues, hot partitions.
11. **Guardrails:** regressions and failure-mode tests.
12. **Rollout and rollback plan:** production acceptance gates.

### 47.1. Scoped Conclusion Example

> "B reduced query X p99 by 32% on a 12M-record dataset at 2,000 offered RPS with warm caches, primary reads, and identical driver configs. No evidence covers multi-partition scans or node-failover behavior."

This far outclasses an unscoped "B is 32% faster."

### 47.2. Link Raw Artifacts

Archive logs, raw histograms, `explain` plans, configs, seeds, git commits, timestamps, and plots—not merely dashboard screenshots.

## 48. Sample Decision Matrix

| Pre-Defined Criterion | A | B | Finding |
|---|---:|---:|---|
| p99 GetOrders @2k RPS | 120 ms | 76 ms | B down 36.7% |
| Successful goodput | 1,982/s | 1,993/s | B slightly higher |
| Error rate | 0.30% | 0.20% | B down 0.10 percentage points |
| Write p99 | 55 ms | 61 ms | B regressed 10.9% |
| Index disk usage | 8.0 GiB | 10.2 GiB | Increased 27.5% |
| Correctness mismatches | 0 | 0 | None observed |
| Cold-cache p99 | 240 ms | 235 ms | Negligible gap |
| Failover p99 | Not measured | Not measured | Evidence missing |

**Sample decision:** Hold full rollout if the write p99 guardrail was capped at 10% (which B breached) or if failover p99 validation is mandatory. Refine the design or schedule controlled canary/further measurements.

### 48.1. Never Omit Unflattering Rows

Include every regression row rather than deleting write p99 or storage cost to simplify a "ship" narrative.

### 48.2. "Zero Observed Errors" Does Not Prove "Zero Possible Errors"

Sample size, test duration, and injected faults determine how meaningful zero observed errors really is.

## 49. Common Flawed Conclusions

**"B ran after A and scored lower latency, so the change worked."** Cache state, data drift, traffic, or background maintenance may explain it.

**"B hit 10k ops/s vs. A's 8k ops/s, so B is 25% better."** Ignores errors, timeouts, scope, and SLOs.

**"p99 improved, though 30% of requests timed out."** Overall user experience worsened badly.

**"A tested 1 KiB docs and B tested 100 KiB docs with similar p99."** Unmatched workloads cannot prove equivalence.

**"A read with quorum, B read eventual, and B won."** The consistency guarantee changed.

**"Both held 10M documents so datasets matched."** Distributions, sizes, caches, and tombstones can still diverge.

**"Adding an index has zero impact on writes."** Index maintenance and disk footprint always carry costs.

**"B's fastest single run represents true performance."** Selection bias.

**"Averaging daily p99s gives monthly p99."** Percentiles do not average linearly.

**"Same thread count means same offered RPS."** False under closed-loop whenever latency shifts.

**"Zero errors in staging guarantees production safety."** Staging may lack real failures, replays, or topology scale.

**"A 5% app canary isolates database changes."** False if canary and control hit the same modified cluster index.

**"Cloned clusters behave identically."** Caches, autoscaling, noisy neighbors, and physical placement still differ.

**"GSI Query beat Scan, so GSI is always superior."** GSI reads alter consistency, storage, and write costs.

**"Adding nodes sped up queries, proving the index worked."** Two interventions were mixed together.

**"Lower CPU proves faster user responses."** Always verify end-to-end latency and goodput directly.

**"A 60-second benchmark is enough for Cassandra."** Misses compaction, tombstones, and repair cycles.

**"Dropping the index restores A exactly."** Caches, file layouts, and fragmentation remain altered.

**"Each retry counts as another completed business op."** Inflates goodput when multiple attempts serve one intent.

**"Identical p99 means identical systems."** Errors, cost, correctness, and p99.9 tails can differ wildly.

**"A tight CI proves causal impact."** Causal inference still depends on experiment controls and confounders.

**"A summary table of numbers is enough for benchmarking."** Config diffs, raw traces, workload specs, and protocols are mandatory.

## 50. Failure Testing the Candidate Change

Beyond healthy steady-state A/B runs, evaluate both candidates under:

- Cold cache starts.
- Database node losses.
- Replica failovers / leader elections.
- Cross-region packet loss.
- Connection pool exhaustion.
- Hot partition overloads.
- Compaction peaks.
- Backups, snapshots, and index rebuilds.
- High-contention CAS/transactions.
- Broker/CDC lag spikes.
- Post-commit write timeouts.
- Retry storms.
- Search refresh lag.
- Disks nearing capacity.
- Rolling upgrades and shard rebalances.

### 50.1. Keep Fault Injection Equivalent

Dropping a primary for 30 seconds in A while disconnecting an unused replica in B invalidates failover comparisons.

### 50.2. Recovery Metrics

- Unavailability window.
- Time to recover normal p99.
- Backlog drain duration.
- Stale read count.
- Unknown write outcomes.
- Data mismatches / lost updates.
- Retry amplification.

### 50.3. Never Inject Destructive Chaos Into Unauthorized Production

Use isolated staging environments or strictly approved production fault drills with tight blast-radius controls.

## 51. End-to-End Case Study: Index Change in a Java Stack

A team wants to optimize:

```text
GET /orders?customer=U42&status=PAID
```

Architecture:

```text
API Gateway
     |
     v
Spring Boot Order Service
     |
     v
MongoDB Driver
     |
     v
MongoDB Replica Set
```

### 51.1. Before the Change

- Only a single-field `customerId` index exists.
- Query filters on `status` and sorts by `createdAt`.
- HTTP p99 = 210 ms at 2k offered RPS.
- Database examines huge document counts.
- Write p99 = 40 ms.

### 51.2. Candidate Change

Add `{customerId: 1, status: 1, createdAt: -1}`; keep endpoint, driver, pool, read preference, projection, and dataset unchanged.

### 51.3. Measurement Plan

- Clone A and B from matching snapshots.
- Apply identical warm-up policy.
- Run 5 paired comparisons in randomized order.
- Sweep offered RPS across 500 / 1k / 2k / 3k.
- Capture HTTP p99, driver p99, `explain` stats, write p99, CPU/disk, and errors.
- Test cold-cache and index-build impact separately.

### 51.4. Hypothetical Outcome

B drops HTTP p99 to 145 ms while write p99 climbs 12% from index maintenance. Against a 5% write regression guardrail, this fails full approval and calls for trade-off review or optimization—not declaring victory from read p99 alone.

### 51.5. Rollout Strategy

App canaries cannot isolate a shared cluster index; roll out the monitored index build carefully, then test query shapes/hints incrementally if supported, verifying stable plans across nodes.

### 51.6. Archive Report

Store the full config diff, raw artifacts, decision gate outcomes, and rollback steps so regressions appearing a week later from compaction or data growth can be diagnosed reliably.

## 52. End-to-End Case Study: Optimizing DynamoDB Writes

A service writes inventory reservations to DynamoDB.

### 52.1. Baseline

Executes `GetItem` followed by conditional `UpdateItem`.

### 52.2. Candidate

Removes the prior read and uses `UpdateItem` with a `ConditionExpression` enforcing stock availability directly at the store.

### 52.3. Hypothesis

Eliminates one network round trip and cuts write latency while preserving the non-oversell atomic invariant.

### 52.4. Controlled Variables

- Identical table and key distribution.
- Identical capacity mode and region.
- Identical business condition semantics.
- Identical order quantities and version checks.
- Identical concurrency and retry rules.
- Equal total successful reservations validated.

### 52.5. Guardrails

- Zero oversells when 100 concurrent clients claim the final item.
- Conflict rates counted and bounded clearly.
- Consumed WCUs and throttling events.
- Conditional failure latencies.
- Unknown outcomes and idempotency handling.
- Cost per operation.

### 52.6. Watch Semantic Equivalence

If A enforces a subtle cross-field rule that B omitted, B isn't equivalent even if faster. Confirm invariants first.

## 53. End-to-End Case Study: Upgrading a Java Driver

A uses MongoDB Java Driver X; B upgrades to version Y and adjusts connection pool settings.

### 53.1. Two Separate Changes

Upgrading the driver and tuning the pool are two treatments. Evaluate cleanly:

- A(X, old pool) vs. B(Y, old pool): driver effect.
- B(Y, old pool) vs. C(Y, new pool): pool effect.
- A vs. C: full release bundle impact.

### 53.2. Newer Drivers Are Not Guaranteed Faster

New versions can change server selection, retry defaults, codec mappings, or wire protocol behavior. Validate both performance and correctness against your real server version.

### 53.3. Match Java Execution Conditions

Keep queries, POJO codecs, payload sizes, JIT warm-up, GC settings, and connection reuse identical.

### 53.4. Pool Effects

Bigger pools cut client wait times while increasing concurrency hitting the database—potentially overloading servers at peak. Sweep load levels while tracking both client queues and server CPU/latency.

### 53.5. Conclusion

Verify whether the new configuration meets SLOs and compatibility cleanly rather than assuming a higher version number earns free speed.

## 54. Practice Exercises

### Exercise 1 — Defining the Treatment

A team simultaneously adds an index, turns on Redis caching, and adds cluster nodes.

**Question:** Can they report "the index reduced p99 by 30%"?

**Hint:** Not without isolating changes; they measured the combined rollout bundle.

### Exercise 2 — Measurement Boundary

A measures driver call latency; B measures HTTP end-to-end latency.

**Question:** Can the two p99 values be compared directly?

**Hint:** No; boundaries differ.

### Exercise 3 — Relative Change

A p99 = 120 ms, B p99 = 75 ms.

**Question:** What are the absolute latency reduction (ms) and percentage reduction?

**Hint:** 45 ms, 37.5%.

### Exercise 4 — Goodput

A goodput = 3,800/s, B = 4,560/s.

**Question:** What is the percentage increase?

**Hint:** 20%.

### Exercise 5 — Percentage Points

A error rate = 2%, B = 1%.

**Question:** How many percentage points did it drop?

**Hint:** 1 percentage point.

### Exercise 6 — Warm Cache Carry-Over

A runs first with a cold cache; B runs second with a warmed cache.

**Question:** What bias occurs?

**Hint:** Carry-over / warm-up confounding.

### Exercise 7 — `ABBA` Ordering

A feature flag toggles cleanly without mutating stored data.

**Question:** Why is `A-B-B-A` helpful?

**Hint:** Cancels temporal drift and warm-up bias.

### Exercise 8 — Irreversible Migration

Changing a partition key requires rewriting the entire dataset.

**Question:** Can you alternate `ABBA` quickly?

**Hint:** No; clone snapshots carefully and report migration cost separately.

### Exercise 9 — Retries

A disables retries while B enables three attempts.

**Question:** Do they execute the same physical workload?

**Hint:** No; separate logical arrivals from physical attempt counts.

### Exercise 10 — Success-Only p99

B has `p99(success) = 20 ms`, yet 25% of requests time out.

**Question:** Does that prove B is better?

**Hint:** No; evaluate full SLIs including errors and goodput.

### Exercise 11 — Dataset Differences

Both runs hold 10M documents, yet B has far fewer tombstones.

**Question:** Are dataset conditions identical?

**Hint:** Not completely.

### Exercise 12 — GSI Consistency

B replaces DynamoDB `Scan` with a GSI `Query`.

**Question:** Could read consistency semantics change?

**Hint:** Yes, GSI reads are eventually consistent; verify API requirements.

### Exercise 13 — Query Plan Proof

A new index exists yet the query planner ignores it.

**Question:** What evidence must be captured?

**Hint:** `explain` plan, keys examined, and query latency.

### Exercise 14 — Cassandra Partition Key

B lowers hot-partition p99 while slowing down cross-month queries.

**Question:** How should results be reported?

**Hint:** Per-operation matrix and realistic workload mix, not a single aggregate p99.

### Exercise 15 — Batching

A sends 200 RPC/s × 1 item; B sends 100 RPC/s × 100 items.

**Question:** Does A have higher throughput because its RPC/s is higher?

**Hint:** No; compare successful items/s and per-item acknowledgment latency.

### Exercise 16 — Partial Batch Success

A bulk API returns HTTP 200 while 10 of 100 items failed.

**Question:** How many items count toward goodput?

**Hint:** 90 successful items, with retries tracked separately.

### Exercise 17 — Transactions

B uses an atomic multi-record transaction while A uses two uncoordinated writes.

**Question:** Do they share identical correctness guarantees?

**Hint:** No.

### Exercise 18 — Read Consistency

A uses Cassandra `ONE`; B uses `LOCAL_QUORUM`.

**Question:** Should you simply pick the lower latency?

**Hint:** Not if business contracts require quorum guarantees.

### Exercise 19 — Combining p99s

Three runs record p99 values of 20, 30, and 40 ms.

**Question:** Does their average (30 ms) equal the pooled p99?

**Hint:** No.

### Exercise 20 — Experimental Uncertainty

One run shows A p99 = 100 ms, B p99 = 90 ms, while day-to-day noise swings ±30 ms.

**Question:** Can you conclude B is genuinely faster?

**Hint:** Not yet; run paired repeated trials and quantify uncertainty.

### Exercise 21 — Statistical vs. Practical Significance

B improves p99 by a statistically significant 1 ms against an already-met 200 ms SLO.

**Question:** Must you ship B automatically?

**Hint:** Weigh business value, cost, engineering risk, and pre-set thresholds.

### Exercise 22 — Cache Layering

Overall API p99 drops while MongoDB origin miss p99 climbs.

**Question:** Where did optimization actually occur?

**Hint:** API layer via cache hits; do not claim the DB engine itself got faster.

### Exercise 23 — Scale-Out Efficiency

B doubles cluster nodes and gains 25% throughput.

**Question:** Which additional metrics are needed?

**Hint:** Cost/operation, SLO-compliant capacity, hotspots, and rebalance cost.

### Exercise 24 — User-Visible Freshness

B speeds up CDC event capture yet Search visibility lag stays unchanged.

**Question:** Did user-facing freshness improve?

**Hint:** No; the bottleneck may sit in the broker, sink, or search refresh interval.

### Exercise 25 — Canary Isolation

A 5% app canary B and 95% control A share one modified MongoDB index.

**Question:** Is the control truly isolated from the index effect?

**Hint:** No; a shared index alters both cohorts.

### Exercise 26 — Seasonal Drift

A ran on a quiet weekday while B ran during a flash sale.

**Question:** What should be done?

**Hint:** Compare matched workloads/time blocks or use controlled randomized designs.

### Exercise 27 — Cold-Start Regressions

B shines with warm caches yet suffers badly right after cache restarts.

**Question:** What should the conclusion state?

**Hint:** Cover both steady-state gains and degraded/cold-start guardrails.

### Exercise 28 — Cost per Million Ops

A costs \$20 per million successful ops; B costs \$32 with better p99.

**Question:** Should B automatically ship?

**Hint:** Weigh SLO headroom and business value against added cost, not p99 alone.

### Exercise 29 — Honoring Rollback Guardrails

A new index raises write p99 by 20% against a strict 10% guardrail.

**Question:** What is the sound decision?

**Hint:** Hold full rollout, roll back or adjust the design, and re-measure.

### Exercise 30 — End-to-End Experimental Design

A Java / Spring Data MongoDB service migrates from a single-field index to a compound index alongside Redis caching and CDC into Elasticsearch.

**Task:** Draft the A/B manifest, workload, measurement boundaries, primary outcomes, guardrails, randomized trial schedule, query-plan checks, cold-cache/compaction/failover tests, and rollback triggers.

**Hint:** Keep driver/cache/traffic matched to isolate the index; measure HTTP and driver separately; track write overhead, search visibility lag, errors, and correctness; archive query plans, config diffs, snapshot metadata, and raw histograms.

## 55. Pre-Conclusion A/B Checklist

- [ ] Stated a clear hypothesis and business goal.
- [ ] Defined A, B, and the exact treatment cleanly.
- [ ] Locked operation contract, result schema, and start/end boundaries.
- [ ] Pre-registered primary metrics and guardrails.
- [ ] Separated offered load from achieved goodput.
- [ ] Separated HTTP, driver, server, and CDC freshness timings.
- [ ] Recorded engine/version/edition/hardware/topology details.
- [ ] Recorded replica/shard/partition counts and consistency modes.
- [ ] Recorded effective driver, JVM, GC, pool, and retry settings.
- [ ] Recorded dataset snapshot, sizes, distributions, and tombstones.
- [ ] Kept keys, payloads, queries, projections, limits, and sorts identical.
- [ ] Preserved equivalent consistency/durability contracts or documented trade-offs.
- [ ] Captured index definitions, build states, and `explain` plans.
- [ ] Documented cache hit ratios and warm/cold test policies.
- [ ] Recorded generator tools, versions, hardware, and network placement.
- [ ] Selected open-loop vs. closed-loop and coordinated-omission policies cleanly.
- [ ] Swept offered RPS to identify SLO-compliant capacity.
- [ ] Defined warm-up, ramp, steady measurement, and drain windows.
- [ ] Executed repeated trials with randomized or paired ordering where feasible.
- [ ] Avoided cherry-picking the fastest single run.
- [ ] Logged all deviations, noisy neighbors, and incidents.
- [ ] Reported p50/p95/p99, full histograms, and sampling details.
- [ ] Included errors, timeouts, throttling, conflicts, and in-flight pending items.
- [ ] Refused to pass success-only p99 off as full availability compliance.
- [ ] Verified correctness, stale read limits, and transaction invariants.
- [ ] Evaluated infrastructure cost, index size, write amplification, and storage.
- [ ] Collected CPU, GC, disk, network, pool, and compaction diagnostics.
- [ ] Tested cold-cache, hot-partition, and failover/recovery scenarios.
- [ ] Separated one-time migration/backfill costs from steady state.
- [ ] Broken down metrics per operation, per tenant, and per region.
- [ ] Avoided equating chronological order with proof of causation.
- [ ] Reported run-level variability, confidence bounds, and effect sizes.
- [ ] Made ship/no-ship/more-data decisions strictly against thresholds.
- [ ] Prepared canary, rollback, and post-rollout monitoring plans.
- [ ] Archived configs, seeds, revisions, query plans, and raw metrics.
- [ ] Scoped final claims strictly to tested workloads and conditions.

## 56. Summary

A **before/after comparison** in NoSQL is only trustworthy when **identical operations under identical data, consistency, and durability contracts** are measured at **consistent boundaries** with every material condition recorded.

- **Define A and B explicitly:** specify the treatment, baseline, controlled variables, and any unavoidable deviations.
- **Record full environment context:** database/driver/JVM versions, topology, instance specs, indexes, query plans, datasets, caches, workloads, traffic profiles, retries, and warm-up state.
- **Measure across multiple dimensions:** p50/p95/p99, goodput, errors, timeouts, correctness invariants, CPU/disk/network, cost, and read-model freshness.
- **Reduce experimental bias:** use paired repeated trials, randomized run ordering, `A-B-A` reversals when feasible, consistent histogram populations, and run-level uncertainty.
- **Inspect trade-offs honestly:** indexes accelerate reads yet burden writes and storage; caches speed responses yet risk staleness; weaker consistency cuts latency while altering contracts; scaling out adds cost and rebalancing work.
- **Decide against SLOs:** promote candidates when gains clear pre-set margins and guardrails hold, backed by canary gates, rollback triggers, and reproducible artifacts.

**Core principle:** *"Faster" is never an absolute property of a database or a release. It is always a scoped conclusion: faster for which operations, at what load, on what dataset and configuration, with what confidence, and while preserving what correctness guarantees?* Without recording those conditions, before/after charts are merely two disconnected numbers placed side by side—never proof of performance optimization.
