# Comparing Alternatives Under Representative Load and Identical Measurement Conditions

When choosing between two database implementation approaches—such as `SELECT ... FOR UPDATE` vs. conditional updates, small batches vs. large batches, or two indexing designs—impressions from a quick ad-hoc run are insufficient to declare a winner. A valid comparison must hold the workload, dataset, environment, and measurement methodology constant, changing only the factor under evaluation. Simultaneously, both alternatives must deliver equivalent business outcomes. If one alternative skips checks or weakens transaction guarantees, a higher TPS number does not make it better.

Representative load ensures results reflect how the system is actually used. Consistent measurement conditions separate the impact of a change from noise caused by caches, background load, configuration drift, or the load generator itself. Finally, measure throughput, latency, success rate, retries, and correctness together to pick the option that meets operational goals.

## 1. Start with a Specific Comparison Question

Before running a benchmark, write down the decision to be made and the hypothesis for each option. Avoid vague questions like "which way is faster?" A good question specifies workload, conditions, and success metrics.

Example:

> For an order-creation workload of 70% reads and 30% writes at 100 concurrent clients, with a production-like hot-product distribution, does updating inventory via a single `UPDATE ... WHERE available >= quantity` achieve lower p99 latency than locking the row first and then updating, while preserving the exact same no-oversell invariant?

A hypothesis should state both expected benefits and potential costs:

- Option A reduces round trips but may increase locked rows inside a large statement.
- Option B adds a new index that may shrink scanned rows yet increases insert/update cost.
- Option C uses smaller batches that shorten transactions yet increase commit frequency.
- Option D uses `SKIP LOCKED` that boosts job-distribution throughput yet sacrifices strict FIFO ordering.

Record the primary metric, guardrail metrics, and acceptance criteria upfront. This prevents cherry-picking metrics favorable to a preferred option after seeing the numbers.

## 2. Ensure Both Alternatives Perform Equivalent Work

Performance comparisons are fair only when alternatives share equivalent business semantics. If one option performs less work, omits validations, or commits at a different boundary, raw numbers are not directly comparable.

Example with inventory deduction:

### Option A: Lock Row Then Check

```sql
BEGIN;

SELECT available_quantity
FROM inventory
WHERE product_id = :product_id
FOR UPDATE;

-- Application verifies sufficient quantity remains.

UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id;

COMMIT;
```

### Option B: Conditional Atomic Update

```sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id
  AND available_quantity >= :quantity;
```

Option B saves a round trip, yet is equivalent only if the application properly checks affected row counts, writes required audit or reservation records, and upholds the exact same business rules. If A also checks product status or purchase eligibility while B skips those checks, the benchmark is comparing two different features.

Before measuring, verify:

- Identical input conditions and identical output outcomes.
- Identical invariants protected.
- Identical required isolation and durability levels.
- Identical transaction boundaries and dependent writes.
- Identical retry, timeout, and idempotency policies.
- Identical handling of business errors and concurrency errors.

If an option intentionally alters semantics, treat it as a different architectural choice. Report those differences explicitly and assess business risk separately rather than simply placing two TPS figures side by side.

## 3. Building a Representative Workload

A representative workload describes how the real system reads, writes, and contends for resources. Repeating a single `UPDATE` on one row helps measure hot-row limits, yet does not represent a service running diverse transaction mixes.

Collect or estimate these traits from the target system:

- Share of read-only, write-only, and mixed read-write transactions.
- Mix of individual business operation types.
- SQL statements and rows read/written per transaction.
- Dataset size, row counts per table, and index counts.
- Accessed key distribution: uniform, skewed, or hot keys.
- Degree of overlap across concurrent transactions.
- Batch sizes, payload sizes, and foreign-key/trigger relationships.
- Isolation level, transaction duration, and real retry frequency.
- Expected business error rates, such as out-of-stock or invalid-state rejections.

Example mixed workload:

| Transaction Type | Share | Contention Characteristics |
|---|---:|---|
| View product | 35% | Mostly reads; may hit popular products concurrently. |
| Read order | 20% | Reads one order and its line items. |
| Create order | 20% | Writes order, order lines, and reservation; may contend on inventory. |
| Reserve/release stock | 15% | Updates inventory rows; includes hot keys. |
| Cancel order | 10% | Updates multiple related rows and writes audit records. |

These shares are examples only. Use aggregated production telemetry with sensitive data stripped where available. If telemetry does not yet exist, interview system owners, trace business flows, and document benchmark assumptions explicitly.

### 3.1. Modeling Data Distribution

Key distribution heavily impacts contention. Under uniform distribution, workers mostly touch different rows. Under skewed distribution, certain products, accounts, or tenants receive vastly more traffic.

Example:

```text
Uniform distribution:
P1  P2  P3  P4  P5  P6  P7  P8
 |   |   |   |   |   |   |   |
W1  W2  W3  W4  W5  W6  W7  W8

Hot-key distribution:
P1 (hot)  P2  P3  P4  P5
  ^^^^
  W1 W2 W3 W4 W5 W6 frequently access P1 together
```

If production has a cluster of hot resources, the benchmark must reproduce that skew. Conversely, if you want to isolate contention-free performance, add a uniform-distribution scenario and label it separately.

### 3.2. Dataset Size Must Be Representative

An overly tiny dataset can fit entirely in cache and hide real I/O or index traversal costs. An oversized dataset that is not properly warmed may measure cold initialization instead of steady state. Record:

- Row count per major table.
- Table and index sizes.
- Share of data resident in buffer/cache if observable.
- Row distribution per tenant or business group.
- Data growth rate during the run.

Both options must start from identical logical data states. If the workload mutates data, reset to the same seed or restore an independent snapshot/clone before each run.

## 4. Controlling Measurement Conditions

When comparing A and B, everything outside the variable under test must be held constant or documented explicitly.

| Category | Conditions to Pin or Record |
|---|---|
| Database | DBMS and version, extensions, schemas, constraints, triggers, and non-tested indexes. |
| Transaction | Isolation level, autocommit, commit boundaries, durability, and retry policy. |
| Server | CPU, RAM, storage, filesystem, network, DB settings, and resource limits. |
| Client | JVM/runtime, driver, connection pool, worker count, timeouts, and load-generator host. |
| Data | Same seed, size, key distribution, initial state, and cache warmth. |
| Workload | Same operation mix, payloads, arrival rate, run duration, and phase sequence. |
| Measurement | Same latency boundaries, histograms, and counting rules for success, retries, and dropped requests. |
| Background | Backups, vacuum/purge, checkpoints, replication, other batches, and background user traffic. |

You do not always need to disable every background activity. If production continuously runs autovacuum, replication, or periodic batches, an operational benchmark should reflect that. What matters is that both options experience equivalent conditions and the report states which background activities were present.

### 4.1. Do Not Change Multiple Factors Simultaneously

If A uses a new index, a smaller batch size, and a different isolation level than B, you cannot tell which change produced the difference. Vary one factor at a time, or use a pre-defined experimental factor matrix.

Example index comparison:

- A: current indexes.
- B: add exactly one candidate index.
- Hold queries, data, workload, configuration, and concurrency constant.
- Measure both read speedups and extra write overhead caused by the added index.

To test interactions between an index and batch size, run the full matrix of combinations rather than inferring from two runs that changed both together.

## 5. Identical Load Model and Offered Load

Both alternatives must face the same load model. Closed-loop and open-loop tests behave differently, so never compare one option running 100 workers waiting for responses against another receiving a fixed 500 requests/second without aligning boundaries.

### Closed-Loop

Each worker sends one transaction and waits for the result before sending the next. This fits when modeling a fixed count of concurrent users or application workers.

When the server slows down, sending rate drops automatically. Consequently, closed-loop tests can hide queues and fail to reflect a continuous arrival stream.

### Open-Loop

The load generator emits requests at a target rate independent of response times. This tests ability to sustain offered load and exposes backlog, timeouts, and dropped requests.

In open-loop runs, record scheduled, actually sent, completed, failed, dropped, and remaining in-flight requests. If the generator lacks resources to emit target load, the measurement is invalid.

### Avoiding Coordinated Omission

In closed-loop runs, slowed workers emit fewer new requests, leaving slow periods underrepresented in latency samples. This is coordinated omission. In open-loop runs, log intended scheduled send timestamps alongside actual send timestamps to surface hidden delays. If your tool supports coordinated-omission correction, document how it is configured.

## 6. Fixing Concurrency and Connection Pools

When comparing two implementations under equal load, keep worker count, max connections, and pool policies identical. If one option uses a 20-connection pool and the other uses 100, results reflect pool sizing as much as database code.

Test across multiple concurrency levels rather than a single point:

| Level | Example Workers | Purpose |
|---|---:|---|
| Low | 5–10 | Observe baseline overhead under low contention. |
| Medium | 25–50 | Represent typical daily load. |
| High | 100–150 | Locate where throughput begins saturating. |
| Peak | 200+ | Observe behavior near or beyond capacity, if relevant to test. |

These levels are illustrative; pick values matching target clients and load. At each level, run A and B with identical worker/pool settings. To assess scalability, plot results against both concurrency and offered load.

## 7. Preparing State Before Each Run

Benchmarks skew easily if one option runs on a cold cache and the next runs on a warm cache, or if an earlier run altered data distribution.

A standard preparation workflow:

1. Create a database clone or snapshot from the same baseline data state.
2. Apply the exact schema and indexes for the variant under test.
3. Verify row counts, constraints, and optimizer statistics.
4. Initialize caches per chosen scenario: warm-cache or cold-cache.
5. Run the identical warm-up workload.
6. Confirm steady state is reached before opening the measurement window.
7. After the run, save results and reset to the snapshot/seed before testing the next variant.

Do not attempt unsupported cache-clearing hacks on production. If cold-cache testing is needed, run it in a controlled test environment. If steady-state production behavior is the goal, warm-cache runs are usually more realistic; state which mode was used.

## 8. Warm-Up, Ramp-Up, and Measurement Duration

A single run should separate distinct phases:

```text
Initialize
   |
   v
Warm-up: load code, connections, prepared statements, and caches
   |
   v
Ramp-up: gradually increase concurrency/offered load
   |
   v
Steady-state: hold load and collect primary metrics
   |
   v
Cool-down: stop load generation, let in-flight finish
   |
   v
Verify data, errors, backlog, and resource usage
```

Exclude warm-up from steady-state metrics if measuring stable performance. Ramp-up avoids unrepresentative cold-start shock. Steady-state duration must be long enough to collect ample samples and span relevant database cycles such as checkpoints, vacuum/purge, or log flushes.

Both options must run for the same duration or stopping criteria. If A runs for 30 seconds and B runs for 10 minutes, you cannot directly compare p99 and throughput without accounting for sample size and steady state.

## 9. Run Ordering and Repetitions

Always running A before B can introduce bias from CPU thermals, caches, background load, or time-dependent system drift. Alternate or randomize run order:

```text
Run 1: A -> B
Run 2: B -> A
Run 3: B -> A
Run 4: A -> B
Run 5: A -> B
Run 6: B -> A
```

Each run must start from an equivalent data state. If run order alters cache warmth, apply the same warm-up or reset caches according to a deterministic script.

Repeat enough times to observe run-to-run variance. Three runs may work for an initial check, whereas architectural benchmarks usually need more runs and longer measurement windows. Never cherry-pick the single best run; report the median, spread, or distribution across runs.

## 10. Measuring the Same Set of Metrics

A comparison table should include at least:

| Metric | Interpretation | Why It Matters |
|---|---|---|
| Successful TPS | Successfully committed logical transactions or attempts per second, explicitly defined. | Measures completion capacity. |
| Offered load | Requests scheduled/sent per second. | Verifies whether target load was actually delivered. |
| p50/p95/p99 latency | Distribution of completion times. | Shows typical experience and slow tail. |
| Success rate | Share of logical requests completing properly. | Protects outcome quality. |
| Retry rate | Share of requests/attempts requiring retries. | Reflects contention and transient failure cost. |
| Deadlock/serialization count | Concurrency errors by type. | Explains why retries and throughput change. |
| Lock wait | Duration/count of lock waits. | Pinpoints contention. |
| Pool wait | Connection wait duration. | Separates pool congestion from DB congestion. |
| CPU, I/O, log flush | Resource consumption. | Reveals bottlenecks and hidden costs. |
| Backlog/in-flight | Queued or active work. | Identifies unstable/unbounded buildup. |

Do not report latency solely for successful requests unless timeouts and dropped requests are tracked alongside them. State the denominator of success rate explicitly and explain how requests still open at window end are handled.

## 11. Consistent Latency Definitions and Percentile Calculations

Use identical start/end timestamps across all variants. For pooled transactions, measure separately:

- End-to-end request latency.
- Pool acquisition latency.
- Transaction attempt latency from transaction begin until commit/rollback confirmation.
- Commit latency.
- Backoff/retry time.

Use a monotonic clock like `System.nanoTime()` for JVM durations. Never subtract wall-clock timestamps that can jump due to clock adjustments.

Store histograms or sufficiently granular latency samples to compute p50, p95, and p99. Never average per-minute p99s to derive an hourly p99. When aggregating across multiple instances, use mergeable histograms or storage backends supporting proper percentile merging.

When comparing two options, compute percentiles over the same transaction types and filtering rules. If A drops failed requests from its histogram while B records all requests, the comparison is unfair.

## 12. Classifying Successes, Failures, and Retries

A transaction attempt can end in commit, rollback, deadlock, serialization failure, timeout, cancellation, or business error. Keep categories separate:

| Outcome | Suggested Classification |
|---|---|
| Commit with invariants preserved | Technical and business success. |
| Valid rejection, e.g., out of stock | Expected business outcome; not an infrastructure failure. |
| Deadlock or serialization failure followed by successful retry | Logical request succeeded, carrying retry cost. |
| Retries exhausted and request failed | Final failure. |
| Lock timeout or NOWAIT | Busy/temporary conflict per policy; report separately. |
| Connection loss during commit | Outcome unknown until reconciled. |
| Constraint error from invalid data | Data/business error; do not retry blindly. |

Track both logical request success rate and attempt success rate. An option with 99.9% eventual request success yet averaging 1.8 attempts/request still consumes far more resources and steals capacity from other workloads.

## 13. Verifying Correctness After Every Run

Performance benchmarks must never skip correctness checks. After load stops, verify final data and business invariants.

Inventory example:

```sql
-- No product may have negative stock.
SELECT product_id, available_quantity
FROM inventory
WHERE available_quantity < 0;

-- Every confirmed order must have a corresponding reservation.
SELECT o.order_id
FROM orders o
LEFT JOIN reservation r ON r.order_id = o.order_id
WHERE o.status = 'CONFIRMED'
  AND r.order_id IS NULL;
```

Tailor queries to your schema. Beyond invariants, reconcile:

- Counts of created, completed, canceled, and pending requests.
- Total rows inserted, updated, and deleted.
- Reconciled monetary totals, quantities, or counters.
- Emitted events/outbox records and external side effects.
- Zero duplicate records from retries.
- Zero unexpectedly stuck transactions or jobs.

If one alternative runs faster by skipping work or corrupting data, it fails the benchmark. Correctness checks are mandatory guardrails, not optional secondary metrics.

## 14. Measure Overall Cost, Not Only SQL Statement Time

A change can speed up one query while raising write or operational costs:

- Adding an index speeds reads yet slows inserts/updates/deletes and uses extra storage.
- Large batches reduce commits yet raise transaction age, log volume, and rollback cost.
- Small batches trim lock hold time yet increase commit overhead and round trips.
- Explicit locking clarifies order yet makes more requests wait.
- Atomic updates cut round trips yet can intensify hot-row contention.
- Caches reduce database reads yet demand invalidation and can alter freshness semantics.

Therefore, measure the full workload mix. If an index speeds reads by 20% while slowing writes by 30%, net outcome depends on read/write ratio. Read-only benchmarks cannot justify index decisions for write-heavy systems.

## 15. Analyzing Results by Example

Suppose two alternatives run under identical workload and conditions:

| Metric | Option A | Option B |
|---|---:|---:|
| Successful TPS | 720 | 760 |
| p50 transaction latency | 18 ms | 17 ms |
| p95 transaction latency | 85 ms | 105 ms |
| p99 transaction latency | 310 ms | 620 ms |
| Logical success rate | 99.95% | 99.70% |
| Retry rate | 0.8% | 3.9% |
| Deadlock/serialization errors | 35 | 170 |
| CPU utilization | 68% | 82% |

These numbers are illustrative. Option B achieves roughly 5.6% higher TPS, yet its p99 doubles, success rate drops, and retries plus concurrency errors surge. If the SLO requires p99 under 400 ms and at least 99.9% success rate, A passes while B fails. Picking B solely for higher TPS sacrifices service quality.

In another scenario, B might have lower TPS alongside much better p99 and significantly lower CPU. If the goal is cutting infrastructure cost while meeting SLAs, B could win. Conclusions depend on the objectives stated before testing.

## 16. Evaluating Improvement Magnitude and Variance

For a metric like throughput, percentage change is:

\[
Improvement(\%) = \frac{B - A}{A} \times 100\%
\]

If A achieves 720 TPS and B achieves 760 TPS:

\[
\frac{760 - 720}{720} \times 100\% \approx 5.56\%
\]

For latency, lower is typically better; report percentage reduction:

\[
Latency\ Reduction(\%) = \frac{A - B}{A} \times 100\%
\]

Do not report only a single percentage. Keep per-run results, medians, and variance ranges. If A fluctuates between 700–770 TPS and B fluctuates between 710–780 TPS, a small median gap may lie entirely within measurement noise. Run more iterations or tighten environmental controls before concluding.

Across multiple independent runs, bootstrapping can estimate confidence intervals for medians or percentiles. For throughput sampled across consecutive time windows, beware autocorrelation; consecutive seconds are not independent samples. When applying statistical tests, select methods suited to the distribution and experimental design, and report sample sizes alongside confidence intervals.

## 17. Choosing Experimental Design: One Variable vs. Multi-Factor Matrix

### One Variable at a Time

Fits when isolating the direct impact of a single change:

| Run | Lock strategy | Batch size | Index |
|---|---|---:|---|
| Baseline | A | 100 | I1 |
| Variant | B | 100 | I1 |

Only lock strategy changes; everything else stays fixed.

### Multi-Factor Matrix

To understand interactions across factors, define the matrix upfront:

| Variant | Lock strategy | Batch size | Index |
|---|---|---:|---|
| V1 | A | 50 | I1 |
| V2 | A | 200 | I1 |
| V3 | B | 50 | I1 |
| V4 | B | 200 | I1 |
| V5 | A | 50 | I2 |
| V6 | B | 50 | I2 |

Large matrices require more time and runs. Fractional factorial or other experimental designs can be used with statistical guidance, provided altered factors and potentially confounded interactions are documented explicitly.

## 18. Locating Bottlenecks and Explaining Root Causes

Benchmark numbers show what happened; system metrics explain why. Align timelines of:

- CPU, runnable queue, and memory pressure.
- Storage latency, IOPS, log flushes, and checkpoints.
- Lock waits, deadlocks, serialization failures, and blockers.
- Active connections, pool waits, and in-flight requests.
- Query plans, rows scanned, rows returned, and index usage.
- WAL/redo/undo, vacuum/purge, and replication lag.
- JVM GC, thread pools, and load-generator CPU/network.

Examples:

- Flat TPS, low CPU, high lock waits: likely contention on a hot row or resource.
- Flat TPS, CPU near 100%, low lock waits: likely CPU or query plan bottleneck.
- Rising latency, low DB CPU, high pool waits: likely undersized pool or long connection holds.
- Rising commit latency alongside log flush/storage latency: likely durability/log I/O bottleneck.
- High load-generator CPU and offered load below target: test failed to drive enough load to evaluate the database.

Never diagnose root cause from a single chart. Verify using query plans, wait events, lock graphs, and application traces.

## 19. Comparing Across Multiple DBMSs or Environments

When comparing PostgreSQL, MySQL InnoDB, SQL Server, or Oracle, keep semantics and workloads equivalent while documenting configuration differences explicitly:

- DBMS and driver versions.
- Isolation levels and default behaviors.
- Durability, synchronous commit/redo, and replication settings.
- Data types, indexes, constraints, triggers, and execution plans.
- Connection pools and transaction management.
- Memory, parallelism, checkpoint, and storage settings.

Do not force every DBMS through identical lock syntax and assume identical lock footprints. Implement semantically equivalent logic per engine, verify correctness first, and then measure. If one engine uses row locks while another uses key-range locks for the same query, document that difference in the report.

If hardware differs, results are not a direct engine-to-engine comparison. You may normalize by cost or resources if methodology and limits are clearly stated, though matched or verified-equivalent hardware is strongly preferred.

## 20. Benchmark Plan Template

Before running, save a concise plan:

```text
Goal:
  Compare options A and B for the reserve-inventory operation.

Hypothesis:
  Option B cuts round trips but may raise contention on hot products.

Correctness contract:
  No negative inventory; each order has at most one active reservation.

Workload:
  35% read product, 20% read order, 20% create order,
  15% reserve/release inventory, 10% cancel order.

Data:
  10 million inventory/order rows; production-like hot-key skew.

Environment:
  DB version, CPU/RAM/storage, schema, indexes, driver, JVM,
  pool size, isolation level, and durability explicitly recorded.

Load:
  Closed-loop 25/50/100 workers and open-loop 300/500 req/s.

Measurement:
  5-min warm-up, 2-min ramp-up, 10-min steady-state,
  cool-down, and correctness checks.

Primary metric:
  Successful logical transactions per second.

Guardrails:
  p95/p99, success rate, retry/deadlock, invariants,
  CPU, lock waits, and pool waits.

Repetitions:
  6 independent runs, alternating A/B order, identical data seed.

Decision rule:
  Accept only options meeting correctness and SLOs;
  among compliant options, pick the best overall trade-off.
```

These numbers illustrate how to structure a plan, not universal settings for every system.

## 21. Results Table Template

Record individual runs rather than storing only aggregated summaries:

| Run | Variant | Workers | Offered req/s | Successful TPS | p50 | p95 | p99 | Success | Retry | CPU |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | A | 100 | 500 | 720 | 18 ms | 85 ms | 310 ms | 99.95% | 0.8% | 68% |
| 2 | B | 100 | 500 | 760 | 17 ms | 105 ms | 620 ms | 99.70% | 3.9% | 82% |

In a real report, include timestamp, build/commit ID, database version, seed ID, run duration, and notes on background events per run. This condensed table highlights the core columns.

## 22. Mistakes That Make Comparisons Unfair

1. **Different workloads:** A sees fewer writes or fewer hot keys than B.
2. **Different semantics:** one option skips constraints, validations, or auditing.
3. **Different starting data:** row counts, distributions, or cache states differ.
4. **Different pool settings:** differing connection counts or timeouts alter concurrency.
5. **Measuring only one load level:** misses saturation points and tail latency behavior.
6. **Always running A before B:** introduces cache and background-drift bias.
7. **Missing or uneven warm-up:** one option absorbs extra startup overhead.
8. **Overly short measurement windows:** lacks p99 samples and misses database cycles.
9. **Counting only successful requests:** ignores dropped requests and timeouts.
10. **Ignoring retries:** final TPS hides attempt counts and wasted resources.
11. **Saturated load generator:** offered load never reaches the target.
12. **Skipping correctness checks:** the faster option silently corrupts data.
13. **Picking only the best run:** hides variance and uncertainty.
14. **Changing multiple variables at once:** prevents attributing causality.
15. **Failing to archive settings:** results cannot be reproduced or explained.

## 23. Decision Rules

Never choose an alternative from a single metric. Follow a structured rule:

1. Disqualify options that violate invariants or deviate from required business behavior.
2. Disqualify options breaching mandatory SLOs for p95/p99, success rate, or errors.
3. Compare successful TPS and latency at equal offered load.
4. Examine retries, lock waits, deadlocks, and resource usage to uncover hidden costs.
5. Weigh operational costs such as index storage, log volume, CPU, connections, and deployment complexity.
6. Account for run-to-run variance and confidence intervals.
7. Select the option with the best trade-off for product goals and document the rationale.

For example, if A hits 720 TPS with 310 ms p99 and B hits 760 TPS with 620 ms p99 against a 400 ms p99 SLO, B fails despite higher TPS. If both meet SLOs, weigh CPU, retries, and long-term load sustainability.

## 24. Pre-Conclusion Checklist

- [ ] Benchmark question and hypothesis written before running tests.
- [ ] Both alternatives enforce identical semantics and invariants.
- [ ] Workload mix, dataset, hot-key distribution, and payload sizes are representative.
- [ ] DBMS, schema, isolation, durability, pool, and hardware held equivalent.
- [ ] Only the evaluated variable changes, or a defined factor matrix is used.
- [ ] Identical load model, offered load, concurrency, and measurement duration.
- [ ] Warm-up, ramp-up, steady-state, and cool-down phases included.
- [ ] Run order alternated/randomized with sufficient repetitions.
- [ ] Measured successful TPS, p50/p95/p99, success rate, retries, and concurrency errors.
- [ ] Recorded dropped requests, in-flight work, pool waits, lock waits, and resources.
- [ ] Verified load generator is not the bottleneck.
- [ ] Verified invariants, data integrity, and side effects after each run.
- [ ] Reported median/spread or confidence intervals rather than best run only.
- [ ] Archived settings, versions, seeds, build IDs, and raw data for reproducibility.
- [ ] Decision grounded in SLOs and total cost, not peak TPS alone.

Comparing options under representative load and identical measurement conditions turns engineering choices into evidence-backed decisions. Hold semantics, data, load model, and environment constant; vary one thing cleanly; measure throughput, latency, success, retries, and resources; then verify invariants. An alternative is truly better only when it improves target metrics while preserving business correctness and SLOs under production-like conditions.
