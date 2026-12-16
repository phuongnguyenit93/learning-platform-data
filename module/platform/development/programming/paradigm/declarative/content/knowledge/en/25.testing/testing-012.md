# Evaluating Performance with Data Representative of Real Skew and Scale

A declarative program can run instantaneously over dozens of rows yet slow down by hundreds of times in production. The culprit is rarely SQL, Java Stream, or DSL syntax; rather, it is data and workload shape: skewed value distributions, hot keys holding disproportionate records, unexpected cardinalities, correlated fields, working sets spilling out of cache, or concurrent requests contending for resources.

Performance evaluation is meaningful only when test data reflects the characteristics driving real costs. Simply scaling row counts uniformly is not enough. A huge dataset whose distribution bears no resemblance to production can still mislead optimizers into picking wrong join orders, overlook hot keys, misestimate group counts, or underestimate memory pressure.

This lesson explains how to construct representative datasets and workloads, model skew and scale, benchmark declarative programs, interpret results, and avoid misleading conclusions drawn from overly simplistic test data.

## 1. Why Representative Data Determines Benchmark Outcomes

Query or pipeline performance depends on many factors:

- Record count and total payload size.
- Distinct value count (cardinality) per field.
- Concentration of records around specific values (skew).
- Correlations across fields.
- Rates of nulls, duplicates, and invalid records.
- Distributions of string lengths, payload sizes, and nested item counts.
- Physical ordering, locality, and index/cache effectiveness.
- Arrival rates, bursts, concurrency, and read/write ratios.

Consider a query joining two tables on customer_id:

~~~sql
SELECT c.segment, COUNT(*)
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.segment;
~~~

If test data is uniformly distributed, every customer holds roughly the same order count. Production, however, often has a tiny group of customers generating most orders. Two datasets with identical row counts can yield wildly different:

- Hash bucket sizes.
- Oversized partitions.
- Data skew in distributed joins or aggregations.
- Memory pressure and disk spills.
- Tail partition completion times.

A good benchmark answers two separate questions:

1. What scale can the engine sustain under defined conditions?
2. How well does the engine handle realistic data shapes?

## 2. Correctness Fixtures vs. Performance Datasets

Correctness fixtures are small, readable, and targeted at specific rules. Performance datasets must be large enough with realistic distributions to expose CPU, memory, I/O, network, and scheduling costs.

| Property | Correctness Fixture | Performance Dataset |
|---|---|---|
| Goal | Verify semantics | Measure cost and scalability |
| Size | Minimal, compact | Multiple tiers from medium to production-like |
| Distribution | Chosen to isolate behaviors | Models real-world distributions |
| Duplicates/nulls | Handcrafted per case | Matches observed rates and correlations |
| Expected output | Usually exact enumeration | May use oracles, invariants, or checksums |
| Reproducibility | Fixed inputs | Fixed seeds, generator versions, workloads |
| Runtime | Short | Long enough for warm-up and steady state |

Do not use one massive dataset to replace unit tests. Conversely, do not use a few hundred rows to claim an optimizer scales to hundreds of millions of rows.

Performance datasets still need correctness checks. If a benchmark looks fast because the engine dropped rows or deduplicated wrong records, throughput numbers are worthless.

## 3. Define the Workload Before Generating Data

Never start by filling a giant table and hunting for queries to run afterward. Identify operations and usage patterns first:

- Full scans or keyed lookups?
- Low-selectivity or high-selectivity filters?
- One-to-many, many-to-many, or near one-to-one joins?
- Low-cardinality or high-cardinality group-bys?
- Full sorts or top-k?
- Continuous streams or scheduled batches?
- Rule engines evaluating isolated facts or densely interacting facts?
- Constraint solvers solving small models or high-variable/high-constraint graphs?
- Desired-state controllers reconciling one resource or thousands per cycle?

A workload mix specifies operation proportions. Example:

| Operation Group | Illustrative Request Share |
|---|---:|
| Lookup by ID | 45% |
| Filter by time and status | 25% |
| Join and aggregate | 20% |
| Heavy reporting/sorting | 5% |
| Reconcile/update | 5% |

These are illustrative figures. Real proportions should come from aggregated production logs/traces or target load requirements.

### Workload Shape Matters as Much as Data Shape

Two benchmarks using identical databases and datasets can diverge if:

- One repeats a single query while the other runs varied queries.
- One uses a single client while the other drives high concurrency.
- One uses constant parameters while the other varies parameter distributions.
- One hits a small hot slice repeatedly while the other scans the whole dataset.
- One runs steadily while the other spikes with bursts and queues.

Always specify query mixes, parameter distributions, arrival rates, concurrency, and run durations.

## 4. Data Scale: From Smoke Tests to Production-Like Tiers

Build multiple scale tiers instead of a single dataset:

| Tier | Goal | Characteristics |
|---|---|---|
| Smoke | Verify harness and pipeline | Very small, fast execution |
| Development | Compare logic and spot obvious flaws | Small to medium |
| Scale test | Identify cost inflection points | Multiple size steps |
| Production-like | Mirror normal production load | Realistic distributions, cardinalities, concurrency |
| Stress/limit | Find breaking points and failure modes | Controlled overload beyond expected peak |

### Stepwise Scaling

For example, test 100k, 1M, 10M, and 100M records where infrastructure permits. Plot the cost curve:

- Does runtime scale linearly or superlinearly?
- Does memory scale with record count or group count?
- Do queries start spilling beyond a threshold?
- Does a specific operator become a bottleneck?
- Does concurrency saturate throughput?

Never extrapolate performance from a single dataset size. An algorithm with tiny overhead on small sets can collapse once working sets exceed RAM.

### Scale-Up vs. Scale-Out

Scale-up adds CPU, RAM, or faster storage on one node. Scale-out adds worker nodes. Benchmarks must separate the two because network transfers, shuffles, serialization, and coordination overhead emerge clearly only when distributed.

For distributed engines, scaling across 1, 2, 4, and 8 workers reveals:

- Does throughput scale nearly linearly?
- Is the coordinator a bottleneck?
- Are partitions balanced?
- How do shuffle bytes grow?
- Are there hot partitions or stragglers?

## 5. Cardinality and Selectivity

Cardinality is the number of distinct values in a column or groups created by an operation. Selectivity is the fraction of records retained by a filter.

Example:

- status has 4 distinct values.
- country_code has 200 distinct values.
- customer_id has 5 million distinct values.
- A filter status='PAID' keeping 30% of rows has selectivity 0.30.

Cardinality and selectivity impact:

- Hash table sizes.
- Aggregate group counts.
- Index effectiveness.
- Join output sizes.
- Distinct/sort memory budgets.
- Optimizer cardinality estimates.

### Designing Datasets by Cardinality

Do not pick row counts alone. Specify per-column cardinality:

| Field | Target Cardinality | Significance |
|---|---:|---|
| status | 4 | Low cardinality |
| region | 30 | Geographic grouping |
| product_id | 100,000 | Medium/high |
| customer_id | 5,000,000 | High |
| event_id | Near row count | Nearly unique |

Cardinality can vary over time or across tenants. One large tenant can dominate customer_id and event volume.

### Multi-Level Selectivity

For the same query, test parameters yielding:

- Highly selective: 0.01% of records.
- Moderately selective: 1–10%.
- Broadly selective: 50%.
- Nearly all rows: 95–100%.

Optimizers may pick index scans at high selectivity (few matching rows) and sequential scans when most rows match. Benchmarking only one selectivity misses plan flips across parameters.

## 6. Skew and Heavy Hitters

Skew occurs when data distributes unevenly. A heavy hitter is a value or small group appearing with disproportionately high frequency.

Example order distribution by customer:

| Customer Tier | Share of Customers | Share of Orders |
|---|---:|---:|
| Regular customers | 95% | 45% |
| Active customers | 4% | 30% |
| Heavy hitters | 1% | 25% |

A tiny fraction of customers drives a huge share of orders. Uniform generators completely miss hot keys.

### Skew Impacts Joins

Suppose you join on customer_id. If one customer owns 10 million orders, that key's partition dwarfs others. Hash partitioning by key cannot split a single key across partitions while keeping simple join semantics.

Consequences:

- One worker receives far more data.
- One task becomes a straggler.
- Hash tables bloat.
- One worker spills to disk long before peers.
- Total runtime is dictated by the slowest partition.

### Skew Impacts Aggregations

Aggregating on a hot key funnels most records into one group. Partial aggregation shrinks shuffle traffic, yet group state must still combine accurately.

### Modeling Skew

- Give select keys much higher frequencies.
- Use Zipf distributions for rank popularity.
- Use Pareto or log-normal distributions for long-tailed sizes/volumes.
- Let one tenant or region generate most traffic.
- Let one dominant status outweigh others.

Do not force a mathematical distribution onto every domain. When real histograms exist, use them. Otherwise pick deliberate skew profiles and label them clearly as stress profiles.

## 7. Uniform, Normal, Log-Normal, and Zipf Distributions

Distributions shape datasets differently:

| Distribution | Characteristics | Models Well |
|---|---|---|
| Uniform | Equal probability across values | Balanced baseline |
| Normal | Clustered around a mean | Measurements/deviations around a center when fitting |
| Log-normal | Many small values, a few huge ones | Right-tailed payloads, durations, volumes |
| Zipf | Top ranks appear far more often | Hot keys, popularity, product hits |
| Pareto | Small fraction accounts for most volume | Heavy-tail workloads |

Normal distributions rarely fit every field. IDs rarely follow normal curves; statuses are categorical; sizes skew right; request counts follow Zipf or bursty processes.

### Zipf for Hot Keys

In Zipf, selection probability falls with rank:

~~~text
P(rank = k) proportional to 1 / k^s
~~~

Larger \(s\) concentrates hits more tightly on top keys. Record \(s\), key count, and seed for reproducibility.

### Long Tails

If every payload is 100 bytes, benchmarks ignore real workloads where occasional payloads span megabytes. Log-normal distributions or empirical histograms generate large payloads that reveal allocation, serialization, and network bottlenecks.

## 8. Cross-Field Correlations

A common synthetic-data mistake is generating each column independently. Real data carries correlations:

- Customers in a region use matching currencies.
- Product categories correlate with prices and return rates.
- Order status correlates with creation time and payment timestamps.
- Large tenants hold more users and events.
- Large payloads cluster around specific event types.

If status, timestamp, and amount are sampled independently, queries combining all three see wildly unrealistic selectivities.

### Correlation Example

~~~text
customer.region = "NORTH"
    -> currency = "VND"
    -> product mix = mostly domestic
    -> average order value = lower range
~~~

Generators should construct base entities first and derive dependent fields using conditional rules or conditional distributions. Never sample every column independently.

### Correlations Affect Optimizers

Optimizers often estimate multi-predicate selectivity by multiplying independent probabilities. Strongly correlated columns break that independence assumption badly.

For example, `status='CANCELLED'` may cluster in specific regions. Assuming independence causes severe cardinality underestimates or overestimates. Benchmarks need correlated cases to test plan quality and cardinality estimation.

## 9. Join Fanout and Relationship Distributions

Join cost depends on cardinality and fanout:

- One-to-one: at most one match per key on each side.
- One-to-many: one left key matches multiple right rows.
- Many-to-many: both sides hold multiple rows per key.

For example, a customer has 3 un-deduplicated historical profile rows and 20 order rows. A direct join expands that single key into 60 output rows. Benchmarks limited to one-to-one keys miss fanout explosions completely.

### Metrics to Measure Before Benchmarking

- Distinct join keys on each side.
- Fraction of unmatched keys.
- Distribution of match counts per key.
- Maximum and percentile fanouts.
- Duplicate business key counts.
- Null join key ratios.

### Example Query to Benchmark

~~~sql
SELECT c.region, SUM(o.total)
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
WHERE o.created_at >= :start_time
GROUP BY c.region;
~~~

Changing distributions of customer_id, created_at, and region alters intermediate cardinalities even while total row counts stay constant.

## 10. Locality, Ordering, and Cache Behavior

Two files holding identical records in different physical orders can yield vastly different runtimes:

- Data clustered by join key.
- Time-ordered append logs.
- Indexes with high locality.
- Random keys causing random I/O.
- Small working sets fitting inside cache.
- Working sets many times larger than cache.

Benchmarks must distinguish:

### Warm Cache vs. Cold Cache

Warm-cache benchmarks measure steady operation when data and metadata sit in memory. Cold-cache benchmarks measure reads from storage or initial cache population.

Never label a run "cold-cache" if you merely restarted the client without clearing relevant caches. Specify which caches were reset: application caches, OS page caches, database buffer pools, JVM JIT caches, or connector caches.

### Clustered vs. Randomized Data

Generate two datasets with identical distributions yet different physical orders:

- Clustered by key/time.
- Randomized/shuffled.

Compare them to quantify locality benefits and access-path sensitivity. If production ingests data chronologically, fully shuffled datasets misrepresent compression ratios and range scans.

## 11. Temporal Distributions and Bursts

Real workloads rarely arrive at flat rates:

- Peak business hours.
- Concurrent scheduled batch jobs.
- Retry or reconnect storms.
- Seasonal spikes.
- One tenant suddenly surging.
- Late or out-of-order events.

Steady fixed-rate benchmarks give good baselines, yet add burst profiles:

~~~text
steady: 500 requests/second
burst:  2,000 requests/second for 30 seconds
idle:   100 requests/second
~~~

These numbers are illustrative. Set rates from SLOs and observed traffic.

### Temporal Data Shape

For time-series events and queries, include:

- Timestamps distributed across windows.
- Hot windows packed with dense events.
- Late/out-of-order events.
- Quiet intervals with zero events.
- Duplicate event IDs from retries.
- Per-tenant/per-partition bursts.

This exercises windowing, watermarks, incremental computation, and state stores thoroughly.

## 12. Controlled Synthetic Data Generation

Synthetic data is ideal when real data cannot be shared or larger scales are needed. Generators must be domain-faithful and reproducible.

### Schema- and Relation-Aware Generators

A generator should declare:

- Entity and record counts.
- Per-field cardinalities.
- Per-field distributions.
- Cross-table relationships.
- Null and duplicate rates.
- Invalid-record rates when testing validation.
- Time spans and physical ordering.
- Seed and generator version.

### Generating Keys and Referential Integrity

Generate customers first, then orders referencing valid `customer_id` values. Inject a controlled fraction of orphan records if testing validation or left joins.

### SQL Profiling Example

Before benchmarking, profile the generated data:

~~~sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT customer_id) AS customer_cardinality,
    COUNT(*) FILTER (WHERE customer_id IS NULL) AS null_customer_rows
FROM orders;
~~~

`FILTER` syntax varies across dialects; use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` where unsupported.

Inspect top keys:

~~~sql
SELECT customer_id, COUNT(*) AS frequency
FROM orders
GROUP BY customer_id
ORDER BY frequency DESC
FETCH FIRST 20 ROWS ONLY;
~~~

Measure percentiles or histograms using database-appropriate tools. Never record averages alone; check p50, p95, p99, and max records per key.

### Generators Must Validate Themselves

After generating data, run profiling checks to confirm:

- Exact row counts.
- Cardinalities within target error margins.
- Skew matching target profiles.
- Preserved correlations.
- Valid referential integrity.
- Exact null/duplicate ratios.
- Total byte size near target.

Never trust a generator merely because its code mentions `zipf` or `lognormal`. Measure the actual output.

## 13. Using Production Data Safely

Production data offers the truest picture of distributions and correlations, yet can carry PII, trade secrets, or sensitive fields.

Safe practices:

- Extract aggregate statistics rather than raw row-level records.
- Mask or tokenize identifiers.
- Generalize timestamps or addresses where needed.
- Strip payloads and columns irrelevant to the workload.
- Preserve distributions and joins without keeping identifying values.
- Synthesize records parameterized by observed histograms and correlations.

Evaluate anonymization against re-identification risks. Simply hashing an email fails to anonymize data when input spaces are small or reversible.

### Properties to Preserve During Anonymization

If benchmarks join on `customer_id`, replace IDs with stable tokens so matching records still join. Replacing each row with an independent random ID destroys join cardinality and fanout.

For range queries, preserve ordering or temporal spacing while shifting reference epochs intentionally. Document every transformation and which statistical properties it alters.

## 14. Workloads for SQL and Query Optimizers

SQL benchmarks should span diverse query shapes:

| Query Shape | What It Exposes |
|---|---|
| Point lookup | Index lookups and caches |
| Range scan | Ordering, partition pruning, and I/O |
| Low-selectivity filter | Full scan strategies |
| High-selectivity filter | Indexes, bitmaps, and filter pushdown |
| One-to-many join | Fanout costs |
| Many-to-many join | Intermediate row explosion |
| Low-cardinality group by | Few large groups |
| High-cardinality group by | Many groups and hash memory |
| Sort/top-k | Memory, spills, and limit optimizations |
| Multi-predicate query | Correlation and estimator accuracy |

### Reading Execution Plans

~~~sql
EXPLAIN ANALYZE
SELECT customer_id, SUM(total)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Compare:

- Estimated rows vs. actual rows.
- Estimated cost vs. elapsed time.
- Scan types and partition pruning.
- Join orders and join algorithms.
- Sort/hash spills.
- Rows filtered out.
- Bytes read and buffer hits/misses where available.

Large gaps between estimated and actual cardinalities signal outdated statistics or broken independence assumptions.

### Parameter-Sensitive Plans

Queries for rare statuses suit index scans, whereas common statuses suit sequential scans. Benchmarks must vary parameters according to realistic distributions instead of testing a single hardcoded constant.

## 15. Workloads for Java Streams and Pipelines

Java Stream benchmarks depend on:

- Collection size.
- Object size and memory layout.
- Primitive vs. boxed values.
- Filter pass rates.
- Mapper computational cost.
- Stateful operations like `sorted` or `distinct`.
- Sequential vs. parallel execution.
- Allocation rates and garbage collection.

### Profiles to Include

- Small datasets fitting inside CPU caches.
- Large datasets exceeding LLC/heap working sets.
- Low and high filter selectivity.
- Low and high duplicate rates.
- Lightweight objects vs. heavy payloads.
- Pre-sorted vs. shuffled inputs.
- Pure stateless pipelines vs. stateful pipelines.

### JMH Benchmarks

JMH controls warm-up, measurement iterations, and JVM forks:

~~~java
@State(Scope.Thread)
public class StreamBenchmark {
    @Param({"1000", "1000000"})
    int size;

    List<Integer> values;

    @Setup
    public void setup() {
        values = IntStream.range(0, size)
            .boxed()
            .toList();
    }

    @Benchmark
    public long sequentialFilterMap() {
        return values.stream()
            .filter(value -> (value & 7) == 0)
            .mapToLong(value -> value * 3L)
            .sum();
    }
}
~~~

This baseline illustrates uniform range data. To model skew, build skewed datasets in `@Setup` with a fixed seed. Never generate test data inside `@Benchmark` methods if you intend to measure the pipeline alone.

### Avoiding Flawed Benchmarks

- Never run just one iteration.
- Never skip JIT warm-up.
- Never discard computed return values.
- Never let dead-code elimination erase work.
- Never compare sequential vs. parallel solely on tiny collections.
- Never allocate test data inside measured regions unless part of the workload.
- Never report averages alone; inspect distributions and allocation rates.

## 16. Workloads for Logic Engines and Constraint Solvers

For rule engines and constraint solvers, row count is far from the whole story. Runtime depends heavily on graph topology, variable counts, constraint counts, tightness, and coupling.

### Logic/Rule Engines

Profile across:

- Fact counts.
- Rule counts.
- Predicates per rule.
- Joins across fact patterns.
- Rule match rates.
- Duplicate fact counts.
- Hot entities referenced by many rules.
- Fact update frequencies.

Datasets with many independent facts can solve easily compared to tiny datasets laced with dense cross-fact joins.

### Constraint Solvers

Profile across:

- Variable counts and domain sizes.
- Constraint counts.
- Constraint density.
- SAT/UNSAT ratios.
- Instance hardness.
- Symmetry and solution counts.
- Constraint tightness.
- Timeouts and memory caps.

Never benchmark solvers by constraint count alone. Two models sharing identical variable/constraint counts can differ in difficulty by orders of magnitude.

### Instance Suites

Partition benchmarks into:

- Easy satisfiable instances.
- Hard satisfiable instances.
- Locally contradictory unsatisfiable instances.
- Unsatisfiable instances requiring deep inference.
- Many-solution instances.
- Instances hitting timeouts/UNKNOWN under budgets.

Record model generators, seeds, solver versions, settings, and SAT/UNSAT/UNKNOWN outcomes. Never count UNKNOWN as solved or as UNSAT.

## 17. Workloads for Desired-State Controllers

Desired-state engines should benchmark across resource counts and drift levels:

- Zero drift: most reconciles are no-ops.
- Minor drift: small fraction of resources need updates.
- Major drift: widespread configuration divergence.
- Resource churn: continuous creates and deletes.
- Duplicate events: repeated delivery of identical notifications.
- High API latency or transient errors.
- Dominant tenants/namespaces holding outsized resource counts.

### Metrics to Capture

- Reconcile cycles/second.
- Single-reconcile latency.
- API calls per resource.
- No-op/create/update/delete ratios.
- Queue depth and work backlog.
- Retry and error rates.
- Time to converge after a change.
- API throttling and rate-limit waits.

When desired and observed states match, controller overhead should stay minimal. Updating one resource must not recompute or mutate unrelated resources unless required by semantics.

## 18. Measuring Throughput, Latency, and Resources

No single number captures performance.

| Metric | Question |
|---|---|
| Throughput | How many requests/records complete per second? |
| p50 latency | How fast is the typical case? |
| p95/p99 latency | How slow are tail requests? |
| CPU utilization | Is execution compute-bound? |
| Peak/steady memory | Does the working set stay within budgets? |
| Allocation/GC | Is the runtime churning excessive objects? |
| I/O throughput | Is storage the bottleneck? |
| Network bytes/latency | Are shuffles or remote calls expensive? |
| Queue depth | Is backlog accumulating? |
| Error/timeout rate | Does load degrade reliability? |

### Throughput and Latency Interact

As concurrency climbs, throughput rises until saturation. Beyond saturation, queues and latency skyrocket while throughput plateaus or drops.

Always record offered load, achieved throughput, concurrency, and latency together. If clients back off automatically when servers slow down, benchmarks can mask overload.

### Tail Latency

Averages conceal slow partitions or stalled requests. In distributed queries, overall completion often waits on the slowest worker. Measure p95/p99 and per-stage/per-partition timings wherever tools expose them.

## 19. Reproducible Benchmark Protocols

A benchmark protocol must record:

- Dataset version and generator version.
- Row counts, cardinalities, skew profiles, and byte sizes.
- Workload mix and parameter distributions.
- Hardware/VM/container limits.
- Runtime, database, JVM, and engine versions.
- Index, partition, and optimizer statistics states.
- Cache conditions.
- Warm-up duration.
- Measurement duration and iteration counts.
- Concurrency and arrival rates.
- Seeds and configuration flags.

### Warm-Up and Steady State

JIT compilation, connection pools, plan caches, and storage caches make initial iterations slower. Specify explicitly whether you measure cold starts or steady state.

### Repetition and Reporting Distributions

Run enough iterations to observe variance. Report medians, p95/p99, or appropriate confidence intervals; record iteration counts and any outlier handling rules. Never delete outliers merely because they look bad.

### Open-Loop vs. Closed-Loop Load

- **Closed-loop:** clients send the next request only after the previous completes. Useful for measuring throughput at fixed concurrency, yet when servers slow down, request rates drop automatically, hiding queuing and tail latency at target offered loads.
- **Open-loop:** requests issue on a schedule or arrival rate independent of prior completion times. This reveals real behavior under fixed offered load even as servers overload.

For open-loop tests, log intended send times alongside actual send/completion times to prevent coordinated omission—where blocked clients skip issuing requests and hide latency spikes users would experience. Ensure load generators themselves have ample headroom; saturated benchmark clients invalidate server metrics.

### A/B Comparisons

When comparing optimizer versions A and B:

- Use identical datasets and workloads.
- Keep hardware and configurations equivalent.
- Alternate or interleave A/B runs to mitigate temporal drift.
- Verify result equivalence.
- Capture plan diffs and resource diffs.

## 20. Analyzing Scaling and Bottlenecks

Plot or tabulate runtime and throughput against dataset size and concurrency.

### Diagnostic Signatures

- High CPU, low I/O: compute-bound or serialization-bound.
- High I/O, low CPU: storage-bound.
- High network: shuffles, remote reads, or partition exchanges.
- Rapid memory growth: hash states, high cardinality, or materialization.
- High GC: allocation pressure or object churn.
- One slow worker: data skew or broken locality.
- Growing queues: offered load exceeds capacity.
- Sudden plan flips: stale statistics or parameter sensitivity.

### Amdahl's Law and Parallel Limits

Adding workers never accelerates everything. Sequential stages—planning, coordinators, single hot keys, or commits—cap maximum speedup. Scale-out benchmarks should track per-worker utilization and non-parallelizable work.

### Look Beyond Total Runtime

Slow queries can bottleneck in scans, joins, sorts, networking, or sinks. Inspect `EXPLAIN ANALYZE`, stage metrics, and per-partition stats before tuning optimizer rules.

## 21. Sampling While Preserving Representativeness

Sampling shrinks production data, yet naive uniform random sampling drops heavy hitters, rare categories, and critical rare joins.

### Random Sampling

Suits estimating global distributions when rare subgroups are unimportant.

### Stratified Sampling

Partition by tenant, region, status, or size buckets and sample within each stratum. Preserves meaningful small groups.

### Heavy-Hitter Preservation

Retain all or a large fraction of top keys, then sample remaining keys. Dropping top keys makes join and aggregation benchmarks artificially easy.

### Referential Sampling

When sampling foreign-key-linked tables, pull related records together so joins keep realistic cardinalities. Sampling tables independently breaks match rates.

### Document the Sampling Method

Benchmark datasets must document:

- Sampling frame.
- Sampling ratio.
- Stratification keys.
- Heavy-hitter policy.
- Referential preservation strategy.
- Distributions altered by sampling.

Never label a sample representative without verifying post-sampling statistics.

## 22. Comparing Synthetic vs. Real-Derived Data

| Criterion | Synthetic | Production-Derived / Anonymized |
|---|---|---|
| Flexible sizing | Highly flexible | Bounded by source |
| Privacy | Easier to control without real records | Requires anonymization and risk review |
| Distributions | Accurate only with well-built generators | Usually closer to reality |
| Correlations | Must be modeled explicitly | Often preserved from source |
| Rare events | Can be injected deliberately | May be missing in small samples |
| Reproducibility | Clear seeds/versions | Needs snapshots and transform versions |

In practice, teams often combine both: calibrate synthetic generators using aggregate production statistics, then generate datasets across multiple scale tiers.

## 23. Common Mistakes

**Scaling row counts uniformly.** Misses hot keys, skew, and fanout. Add controlled skew profiles.

**Generating columns independently.** Breaks correlations and distorts selectivity estimates. Use conditional generators.

**Benchmarking only a single parameter.** Misses parameter-sensitive plan flips. Sample parameters from realistic distributions.

**Reporting only average latency.** Hides tail spikes and stragglers. Track p95/p99 and per-stage metrics.

**Running every test on cache-resident working sets.** Hides storage bottlenecks. Define explicit warm and cold profiles.

**Including data-generation time inside query timings.** Mixes setup cost with execution cost. Separate setup from measurement.

**Comparing two versions on different datasets.** Invalidates comparisons. Lock datasets, versions, and seeds.

**Skipping correctness checks.** Fast queries that drop records are wrong. Assert outputs or invariants.

**Sampling linked tables independently.** Ruins join fanout and match rates. Sample relationally.

**Using uncontrolled sensitive data.** Benchmarks need no identities. Use aggregate statistics and anonymized/synthetic data.

**Drawing conclusions from single runs.** Distorted by caches, background noise, and JIT. Repeat runs and record environments.

## 24. Process for Building Representative Benchmarks

1. Clarify the decision supported: comparing optimizers, picking engines, capacity planning, or finding limits.
2. Gather workload mixes and representative queries/operations.
3. Profile row counts, cardinalities, selectivities, skew, fanout, nulls, and payload sizes.
4. Capture temporal patterns, locality, cache state, and concurrency.
5. Choose synthetic, anonymized production data, or a hybrid.
6. Build multiple scale tiers and workload profiles.
7. Verify dataset statistics after generation or sampling.
8. Run correctness checks prior to benchmarking.
9. Run warm-up/cold-start phases per protocol.
10. Measure throughput, latency distributions, and resource usage.
11. Analyze execution plans, skew, and bottlenecks.
12. Repeat under identical conditions and archive artifacts/configs.
13. Document result limits and unmodeled workloads clearly.

## 25. Example Benchmark Plan for a Declarative Query

Suppose a reporting system aggregates revenue by region and time.

### Dataset Profiles

| Profile | Rows | Customer Cardinality | Skew | Goal |
|---|---:|---:|---|---|
| Small | 100k | 20k | Low | Smoke and plan sanity |
| Medium | 10M | 1M | Moderate | Scaling trends |
| Production-like | 100M | 5M | Top 1% generates 25% of orders | Realistic query behavior |
| Stress | 300M | 10M | Top 0.1% generates 40% of orders | Memory/skew limits |

These numbers are illustrative profiles, not universal standards. Substitute scales and statistics from your target system.

### Workload

- 40% customer lookups.
- 30% time-range queries.
- 20% group-by region/status.
- 10% multi-table reporting joins.
- Parameters drawn from realistic distributions.
- Concurrency levels 1, 8, 32, and higher per capacity targets.

### Metrics

- p50/p95/p99 latency.
- Completed queries/second.
- Peak CPU and memory.
- Rows scanned and rows returned.
- Hash/sort spills.
- Network shuffle volume.
- Estimated vs. actual cardinality.
- Error/timeout rates.

### Acceptance Criteria

Define SLO thresholds upfront: maximum p95 latency, minimum throughput, memory budgets, error rates, and result accuracy. Never set thresholds retroactively just to validate observed numbers.

## 26. Self-Check Questions

1. Why is uniform row scaling insufficient for a representative performance dataset?
2. How does cardinality differ from selectivity?
3. How do hot keys affect hash joins and aggregations?
4. Why must synthetic generators preserve cross-field correlations?
5. Which data types suit Uniform, Zipf, and log-normal distributions?
6. How can join fanout inflate intermediate results?
7. Distinguish warm-cache and cold-cache benchmarks.
8. Why does sampling two tables independently break representativeness?
9. Which metadata must be recorded to make benchmarks reproducible?
10. Why do p95/p99 and per-partition metrics matter?
11. What must constraint-solver workloads describe beyond variable and constraint counts?
12. How do you benchmark a desired-state controller when most reconciles are no-ops?

Reliable performance evaluation requires data reflecting both scale and structure. Characterize cardinality, skew, correlation, fanout, locality, and temporal patterns; pair them with realistic workload mixes and concurrency; and measure latency distributions, throughput, and resource usage across scale tiers. The closer test datasets mirror real behavior, the more actionable your conclusions—yet limitations of sampling, generators, and environments must still be documented explicitly so readers understand exactly what the benchmark proves.
