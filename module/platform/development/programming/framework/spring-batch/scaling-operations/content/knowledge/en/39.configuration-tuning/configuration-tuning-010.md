# Avoiding Single-Benchmark Optimization in Spring Batch

A Spring Batch operations team increases worker threads from 8 to 32, runs a single test on 1 million synthetic records, and watches runtime drop from 13 to 7 minutes. The team ships the 32-thread config to production. The next day, live data has many duplicate keys, SQL updates contend on locks, and the downstream API returns HTTP 429s. The job finishes slower, rollbacks spike, and the Hikari pool runs out of connections. The initial benchmark did **not measure wrongly**, yet it **was not representative of the decision being made**.

**"Avoiding single-benchmark optimization"** does not mean stop benchmarking, nor conclude all measurements are subjective. It means **never using a single run, a favorable dataset, one load level, or an uncontrolled environment to declare a configuration faster and safer**. Tuning Spring Batch must rest on a **repeatable series of experiments** covering performance, correctness, restartability, and resource limits under real production conditions.

This lesson belongs to the **Configuration Tuning** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, which scales Spring Batch for large workloads using multi-threaded steps, parallel steps, partitioning, and distributed architectures. Throughout this lesson, the goal stays **committed throughput, SLAs, thread safety, retry/restart correctness, and real resource constraints**, never just a pretty elapsed-time number.

Examples use **Spring Batch 5.2.x**, **Java 17+**, **Spring Framework 6.x**, **Micrometer**, and **PostgreSQL** where applicable. Chunk sizes, thread counts, pools, durations, and table numbers are **illustrative data**, not real measurements or Spring Batch defaults. On your own system, collect real benchmarks using the same verification workflow.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why **a single fast run** is insufficient to pick `chunkSize`, `gridSize`, `TaskExecutor`, JDBC pools, or worker pod counts.
2. Design an evidence-backed **baseline → hypothesis → experiment → analysis → decision → rollback** loop.
3. Build a workload matrix varying size, skew, item size, error rates, CPU/I/O, data hot spots, and downstream quotas.
4. Distinguish **warmup**, cold/warm caches, JIT/GC, DB buffer caches, index stats, and contention across runs.
5. Collect **committed unique items/s**, end-to-end wall-clock, p95/p99 chunk duration, retries, rollbacks, queues, CPU, memory, JDBC, and metadata latency.
6. Understand variance, medians, confidence intervals, paired experiments, effect sizes, and why non-independent runs cannot be treated as independent samples.
7. Use speedup, parallel efficiency, Amdahl's law, and Little's law as **hypothesis-checking models**, not proof that adding threads raises throughput.
8. Keep datasets, snapshots, partition plans, job parameters, and output comparisons **reproducible** across baseline and candidate.
9. Design experiments changing **one deliberate variable** while controlling strongly interacting parameters.
10. Compare local multi-threaded steps, local/remote partitioning, and remote chunking without ignoring transaction/restart semantics.
11. Disqualify benchmarks that look "fast" by skipping errors, disabling checkpoints, omitting writes, or losing data.
12. Build tuning workflows, canaries, rollbacks, and CI performance regression checks with clear criteria.

## 2. Benchmarks are observations; choosing a config is a decision

A single benchmark only tells you: **under that exact data, environment, time, configuration, and measurement method, the system produced that measurement**. It **does not prove** the result will repeat during peak hours or after a worker crashes.

Example:

| Run | Data | Workers | Result | What can you conclude? |
| --- | --- | ---: | --- | --- |
| A | 1M events, unique keys, warm DB cache | 8 | 13 minutes | Baseline under condition A |
| B | Same data, same environment, single run | 32 | 7 minutes | Candidate had one faster run |
| C | Production: updates hitting hot account rows | 32 | 24 minutes | Different workload hits a different bottleneck |
| D | Production: API quota 60 req/s | 32 | 429s + retries surge | Worker count can exceed quota |
| E | Worker crash mid-chunk | 32 | 1,000 items replayed | Must verify idempotency/restart |

Results above are **illustrative**, not a measured study. One good run B does not refute C/D/E; it only shows B fit one specific condition.

### 2.1. Seven questions to answer before saying "faster"

1. **Which workload?** Record count, payload sizes, skew, hot keys, joins, data distribution, error rates?
2. **What was measured?** Elapsed runtime, items read, written, committed, or end-to-end published?
3. **Which environment?** CPU, RAM, JVM, DB version, network, disk, quotas, noisy neighbors?
4. **How many repetitions?** Warmup, randomized order, drift controls?
5. **What did the candidate change?** One parameter, or chunk, threads, pools, indexes, and hardware together?
6. **How was correctness verified?** Were checkpoints, output keysets/hashes, retries, and external effects reconciled?
7. **Is it production-ready?** p95/p99 SLAs, headroom, operational risk, rollback plan?

Without answers to these, a "46% optimization" may just be **the artifact of an uncontrolled experiment**.

## 3. Difference between performance testing and tuning measurements

Measurement goals complement each other but are not identical.

| Measurement type | Question | Example |
| --- | --- | --- |
| **Microbenchmark** | How much does one function/algorithm cost? | Parse 1 JSON record, hash keys |
| **Component benchmark** | How fast is the isolated reader, processor, or writer? | JDBC batch insert 10k rows |
| **Integrated job benchmark** | How long does Spring Batch take end-to-end to process/commit output? | `JobInstance` with 32 partitions |
| **Load test** | Does the system sustain target load steadily? | 600 committed items/s for 1 hour |
| **Stress test** | What bottlenecks and failure modes emerge as load rises? | 64 workers, DB lock contention |
| **Soak test** | After hours, are there leaks, GC degradation, or connection leaks? | 12-hour batch, queue backlogs |
| **Fault/restart test** | Does crashing mid-commit/ACK drop or duplicate work? | Kill worker right after commit |
| **Capacity test** | What worker/DB/API/CPU limits still satisfy SLAs? | 6 pods × 8 workers |

**Never substitute a JSON parser microbenchmark for a full Spring Batch job benchmark.** A 30% speedup in the processor may yield only 1–2% end-to-end if most time sits in the database or HTTP calls.

### 3.1. Distinguish "latency" from "throughput"

- **Job elapsed time**: time from start to terminal state of `JobExecution`.
- **End-to-end latency**: may also include queue wait, snapshot prep, validation, and publication.
- **Throughput**: output work completed per unit time.
- **Concurrency**: concurrent chunks/partitions/requests running at once—not throughput.
- **Tail latency**: p95/p99 per chunk/request; often determines the slowest partition and SLA compliance.
- **Resource utilization**: CPU usage, Hikari active/pending, memory, IOPS—not "items completed."

A job can raise **read throughput** while lowering **committed business throughput** due to retries and rollbacks. Tuning solely from `readCount` or requests sent picks the wrong configuration.

## 4. Define SLOs and invariants before benchmarking

An experiment may pick the fastest config only if **output quality passes** and **resource budgets stay intact**.

Example business contract:

~~~text
Workload:           12 million payment events/day
Allowed job window: 90 minutes from snapshot READY
Expected output:    accurate unique event IDs, source version, amount
SLA:                >=99% daily executions finish within 90 minutes
External API:       max 60 requests/s and 20 in-flight for batch
DB pool budget:     max 80 configured connections for batch cluster
Business correctness:
  missing keys      = 0
  extra keys        = 0
  mismatched hash   = 0
  duplicate effects = 0
  restart/crash     = replay-safe and recoverable
~~~

Figures are purely illustrative. **90 minutes** must be defined precisely: chunk processing alone, or including scheduler queue, retries, validation/publication? Without definition, two benchmarks can claim "SLA met" against two different clocks.

### 4.1. Acceptance gates with hard conditions

A candidate **fails** when:

- Job `COMPLETED` yet output rows are missing.
- `skipCount` climbs by swallowing mandatory data errors.
- Worker restarts replay external payment charges.
- Snapshots or partition manifests mutate between runs.
- DB connections exceed the cluster budget, or HTTP calls breach quotas.
- p99 latency/rollbacks make jobs miss SLAs on tail runs.
- After 4 hours a job hangs in `STARTED` without bounded recovery.

**Correctness is never a "point" traded away for speed** in financial or critical batch systems; business requirements set hard gates.

## 5. Designing a representative workload matrix

Production workloads rarely consist of one uniform item type. Even at fixed total record counts, distributions govern locks, memory, reader skew, and downstream latency.

### 5.1. Dimensions to vary

| Dimension | Easy case | Hard case | Impact |
| --- | --- | --- | --- |
| Item count | 100k | 20M+ | Metadata overhead vs. volume |
| Item size | 200 B | 2 MB | Heap/GC, serialization |
| Key distribution | Near-uniform | Hot keys taking 50% of writes | DB row-lock contention |
| Partition distribution | Balanced | One partition holds 70% of records | Straggler critical path |
| Processor cost | 0.1 ms/item | 20 ms/item | CPU saturation |
| Reader/writer | In-memory fixture | PostgreSQL/network storage | I/O, connection pools |
| HTTP ratio | 0% | 30% of items call API | In-flight/rate quotas |
| Error rate | 0% | 3% transient failures | Retry amplification |
| Retries/outages | None | API 429/503 for 10 minutes | Backpressure and SLA |
| Source state | Frozen | Mutable input | Restart correctness |
| Environment concurrency | Job runs solo | Daily + backfill + online traffic | Shared resource contention |
| Cache | Warm | Cold after deploy/failover | Startup/scan costs |
| Output pattern | Append distinct rows | `UPSERT` hitting shared hot rows | SQL locks/IOPS |
| Worker lifetime | Clean run | Killed mid-commit/reply | Restart and replay |
| Deadline | Loose | Tight with thin recovery buffer | Tuning resilience |

**You do not need the full Cartesian product** of all 14 dimensions (too costly). Select representative profiles, realistic worst cases, and high-risk interactions.

### 5.2. Five minimum profiles

1. **P1 – I/O streaming:** Many medium records, steady JDBC/file reads, light processor CPU.
2. **P2 – CPU-heavy:** Heavy per-record computation, fairly even data distribution.
3. **P3 – Write contention:** Heavy `UPSERT`s hitting a few hot business keys with frequent row locks.
4. **P4 – Downstream latency:** 10–30% items call HTTP with 429s, high p99, and retries.
5. **P5 – Skew + restart:** Uneven partition sizes, worker kill followed by restart.

For scaling, **P3/P4/P5** usually dictate what runs safely in operations far more than P1. Weight profiles by real business traffic frequency rather than ease of benchmarking.

### 5.3. Record an explicit "workload fingerprint"

~~~yaml
# Example manifest of a benchmark scenario, NOT a file to create.
scenarioId: batch-hotkeys-v1
snapshotId: immutable-snapshot-2026-11-20-v3
sourceCount: 12000000
sourceChecksum: sha256:verified-from-fixture
recordSizeP50Bytes: 850
recordSizeP99Bytes: 18000
hotKeyShare: 0.35
httpCallRatio: 0.10
injectedTransientFailureRate: 0.02
partitionManifestId: fixed-64-shards-v1
pipelineVersion: normalize-v3
repeatableRandomSeed: 429701
~~~

This is an example experiment record, **not** a file to add to the module. In practice, compute stats from the actual fixture; a fixed random seed cannot substitute for an immutable snapshot if an external source mutates.

## 6. Reproducibility: what must stay fixed between baseline and candidate

To compare configs A and B fairly, hold constant:

- Source snapshot/version/checksum, record counts, and key distributions.
- Business logic code, SQL schemas/indexes/stats, and workload generators.
- `JobInstance` *logical workload*: use distinct identifying test run IDs to isolate metadata while keeping snapshot/output semantics identical.
- Partition names/ranges/manifests so you do not accidentally change the problem.
- Deployment footprint: pods, node types, CPU/memory limits, DB, and network topology.
- Concurrent online traffic or load generators, and time windows where possible.
- Sampling windows, measurement boundaries, and throughput calculations.
- Retry/skip policies and quality-gate criteria.
- GC/JVM flags, JDBC drivers, broker settings, and Spring Batch version.
- Cache warmup policy; if testing cold starts, enforce matching cold starts.

### 6.1. Never tweak four knobs at once and credit one

If A uses `chunk=100`, `threads=4`, `pool=10` and B uses `chunk=1000`, `threads=32`, `pool=50`, you only know **bundle B differs from bundle A**. You cannot tell what helped or caused regressions. Use **one-variable-first** experiments, followed by targeted interaction runs.

Sometimes scaling threads **requires** scaling resource allocations to avoid artificial bottlenecks; when that happens, label it explicitly as a **package change** and run an isolation matrix: threads-only, pool-only, threads+pool. Never claim isolated causality without measuring it.

### 6.2. Give every run an isolated output namespace

If the same snapshot runs 10 times, writing every run to one unique output table makes subsequent runs look artificially fast via `ON CONFLICT DO NOTHING` because **they stop doing real writes**.

Choose one approach:

- Reset the database/test schema cleanly before each run, including indexes/caches per policy.
- Use a distinct `outputRevision`/`runNamespace` as part of the key, ensuring identical SQL paths and I/O profiles.
- Clone the snapshot/database at the exact starting state.
- For accumulated databases, define a separate "steady-state upsert" profile rather than mixing it with "first insert."

**Always verify business outputs before/after every run.** A benchmark that runs fast because the writer skips all records is invalid.

## 7. Sources of noise that make the second benchmark "magically faster"

### 7.1. Cold cache vs. warm cache

- OS page cache warms after the first scan.
- PostgreSQL shared buffers retain data/index pages.
- Prepared statements, query plans, and JDBC connections warm up.
- Connection pool startup and TLS handshakes only happen once.
- JVM JIT compilation, class loading, and internal caches stabilize.
- Object storage metadata, DNS/TLS, and remote API caches drift over time.

If **A always runs before B**, B rides on A's warm caches. Running B before A or using randomized/ABBA ordering exposes order effects.

### 7.2. JVM JIT, GC, and heap

Long Java batch jobs shift performance after warmup, JIT compilation, or heap growth. Do not blindly discard 30 seconds of warmup if production SLAs **include cold startup**; report all of:

- **Cold-start elapsed** from real process/job start.
- **Steady-state throughput** after defined warmup.
- **Startup cost** separately.
- **GC pauses, allocation rates, heap/RSS** throughout the run.

A candidate 10% faster in steady state that takes 12 extra minutes to start up can perform worse on a 15-minute daily batch job.

### 7.3. Database state and planner

Autovacuum, table statistics, index bloat, checkpoints, WAL writes, lock waits, and table fill levels alter query plans. Comparing A on a small clean table against B after inserting 30 million rows is unfair.

Check `EXPLAIN (ANALYZE, BUFFERS)`, table/index sizes, autovacuum, and lock metrics when needed. **Never** run `ANALYZE`/`VACUUM FULL` in production just to "clean a benchmark"; use proper test environments and standard DB procedures.

### 7.4. Shared host/container contention

A Kubernetes worker pod showing 40% CPU usage may still be quota-throttled, or a shared database may compete with backups or online traffic. Record CPU requests/limits, container restarts, co-located neighbors, DB connections, I/O wait, and network saturation. Never discard every slow run as an "outlier" if production regularly faces that load.

## 8. Repeated experiments: never pick the single fastest run

Single measurements suffer from noise and bias. Even 5 runs only help if the environment is comparable and free of run-order or confounding drift.

### 8.1. Paired baseline–candidate designs

Instead of `AAAAA BBBBB`, which risks B benefiting from warm caches or drift, consider:

~~~text
Warmup/pilot: A, B (excluded from primary conclusions if policy separates warmup)

Comparison rounds:
  round 1: A -> B
  round 2: B -> A
  round 3: A -> B
  round 4: B -> A

For each run:
  same snapshot distribution and output-work contract
  independent output namespace / reset state
  exact environment fingerprint
  correctness validation and metrics
~~~

Running two versions simultaneously for "time fairness" causes them to **contend on the same DB/API**, creating a different experiment. When testing shared load, model shared traffic explicitly. When measuring candidates independently, avoid unrecorded resource contention.

### 8.2. How many repetitions are enough?

No single `n=5` or `n=30` fits every workload. Choose based on **pilot variance**, minimum practical improvement, and benchmark cost:

- If one run takes 3 minutes, 10–20 runs may be feasible.
- If one run takes 8 hours, you may need multi-day runs or representative sharded runs and accept wider uncertainty.
- If noise is high, tighten experimental controls before simply raising `n`.
- If samples are scarce, **state the uncertainty explicitly** instead of claiming proven improvement.

Never treat 100,000 item latencies inside **one job run** as 100,000 **independent** repetitions to conclude "config B beats A across executions"—they share the same DB outage, JVM GC, or node CPU contention.

## 9. Shift metrics from raw "time" to "truly committed work"

For a snapshot of `N` unique items and total job runtime `T` seconds, a simple rate is:

\[
R_{\mathrm{committed}}=\frac{N_{\mathrm{correct\ unique\ outputs}}}{T}.
\]

If 12 million items need output, only 11.4 million are accurate while 600,000 were skipped in a 1,000-second run, **never report** throughput as `12,000 successful items/s`.

Record all of:

- `R_readAttempt`: read attempts/s, including retries/restarts.
- `R_processedAttempt`: processor attempts/s.
- `R_committed`: unique business outcomes committed/s.
- `R_published`: validated/published outputs/s if required by contract.
- `R_effective`: accurate outputs/s per quality oracle.

### 9.1. Example: "fast because errors were skipped"

| Run | Elapsed | Read attempts | Valid unique output | Missing | Worth choosing? |
| --- | ---: | ---: | ---: | ---: | --- |
| A | 900 s | 12.1M | 12.0M | 0 | Possibly |
| B | 720 s | 12.0M | 11.4M | 600k | **No** |
| C | 840 s | 12.3M | 12.0M | 0 | Evaluate variance/SLOs/resources |

B looks "20% faster" on elapsed time yet breaks invariants. C beat A once without proving repeatability or tail safety; run multiple trials.

### 9.2. Measuring throughput across checkpoints/restarts

A benchmark injecting a crash at 60% progress must measure **end-to-end recovery time**, covering failure detection, worker replacement, rerun, and reconciliation. Never time only "`JobExecution` #2" while ignoring the 60% processed pre-crash.

Report two figures:

- `T_clean`: full job on a clean run.
- `T_restart_total`: first launch through final validated output post-fault, including downtime/recovery per policy.

**Recovery correctness is a hard gate** even when `T_restart_total` exceeds a clean run.


## 10. Reading statistics properly: mean, median, p95/p99, and uncertainty

The hypothetical table below shows elapsed times (in seconds) for two configurations on the same workload; numbers illustrate reasoning rather than real Spring Batch benchmarks:

| Round | A: 8 workers | B: 16 workers | B faster than A? |
| --- | ---: | ---: | --- |
| 1 | 901 | 840 | Yes |
| 2 | 865 | 859 | Slightly |
| 3 | 915 | 882 | Yes |
| 4 | 878 | 930 | No |
| 5 | 889 | 852 | Yes |
| 6 | 904 | 861 | Yes |

Picking only round 1 might boast `(901-840)/901 ≈ 6.8%`. Yet in round 4, B lost to A. Decisions must examine the **distribution of effects and uncertainty**, never cherry-pick the fastest round.

### 10.1. Mean or median?

- **Mean elapsed** helps when total aggregate run cost matters, though it is sensitive to outliers.
- **Median elapsed** resists isolated spikes, yet **does not represent p99** when SLAs cover nearly every run.
- **Per-chunk p95/p99** describes chunk tails, **distinct from** **whole-`JobExecution` p95/p99** across multiple runs.
- **Max partition time** can dictate partitioned job makespan even when median partition time is tiny.
- **Confidence intervals** for A/B differences describe sampling/design uncertainty, not guaranteed bounds for every future production run.

Never pool 10,000 chunk durations from one Job into "10,000 independent `JobExecution` observations." Chunk latencies within one run share GC pauses, DB locks, and network blips—match the unit of inference to the question.

### 10.2. Paired analysis reduces noise

When each A/B round runs under matched load/environment conditions, compute paired differences:

\[
d_i=T_{A,i}-T_{B,i}.
\]

`d_i > 0` means B beat A in that pair. Compute median `d_i`, mean, and confidence intervals of paired differences to judge whether the effect is meaningful and consistent.

If A and B were **not genuinely paired** (e.g., run on different days or hardware), never analyze `d_i` as a paired experiment. Use an appropriate design or re-run cleanly.

### 10.3. Bootstrap confidence intervals to communicate uncertainty

For well-designed **run/round-level** paired effects, you can bootstrap paired differences:

1. Collect `n` reasonably independent A/B pairs at the round level.
2. Resample **pairs** with replacement—never resample chunks as independent runs.
3. Compute the statistic of interest per bootstrap sample (median `d` or mean `d`).
4. Take the 2.5% and 97.5% quantiles for an approximate bootstrap percentile interval.
5. Interpret cautiously based on assumptions and sample count; small `n` or strong serial correlation reduces reliability.

If samples exhibit **time-ordering and autocorrelation** (e.g., gradually warming DBs), naive i.i.d. bootstrapping becomes overconfident. Improve experimental ordering, use block/session-level bootstrapping, or run proper time-series analysis rather than treating artificially narrow intervals as proof.

### 10.4. Statistics never replace business judgment

Even if B beats A by a **statistically significant 2%**, that gain may not justify a 50% CPU cost jump or added restart risk. Conversely, a 15% average gain with huge uncertainty is not ready for cluster-wide rollout.

Define **minimum practical improvement** upfront, e.g.:

~~~text
Accept candidate only if:
  correctness/restart invariants all PASS
  p95 end-to-end job duration <= 75 minutes
  95% interval of paired improvement > +5% (when feasible)
  configured resource budgets not exceeded
  throughput/cost acceptable
  tail latency and failure rates not regressed materially
~~~

This is merely an **example decision policy**, not a mandatory statistical standard. With scarce data, mark results "inconclusive" and run another pilot rather than forcing PASS off one lucky test.

## 11. Speedup, efficiency, and Amdahl's limits

Given baseline throughput `R_1` on one worker and candidate throughput `R_C` on C workers:

\[
S(C)=\frac{R_C}{R_1}
\]

is **throughput speedup** under the same work/quality contract. Parallel efficiency:

\[
E(C)=\frac{S(C)}{C}.
\]

Example:

| Active workers C | Committed items/s | Speedup vs. C=1 | Efficiency |
| --- | ---: | ---: | --- |
| 1 | 120 | 1.00× | 100% |
| 2 | 229 | 1.91× | ~95% |
| 4 | 413 | 3.44× | ~86% |
| 8 | 670 | 5.58× | ~70% |
| 16 | 720 | 6.00× | 37.5% |
| 32 | 665 | 5.54× | ~17% |

This **hypothetical** table shows committed throughput **dropping** from 16 to 32 workers due to contention/coordination despite double the threads.

### 11.1. Amdahl's law is an idealized ceiling

If `s` is the non-parallelizable fraction of work across `C` processors/workers with fixed total work and zero overhead:

\[
S_{\mathrm{ideal}}(C)\le
\frac{1}{s+(1-s)/C}.
\]

If `s=0.10` and `C=16`:

\[
S_{\mathrm{ideal}}\le
\frac{1}{0.10+0.90/16}\approx6.40.
\]

This is a **modeled upper bound**, not a guarantee the job reaches 6.40×. Spring Batch also pays metadata DB, thread scheduling, writer locks, network, skew, retries, CPU/heap, and broker overhead, pushing actual speedup lower.

### 11.2. Real serialization bottlenecks

- A stateful cursor `ItemReader` that is not thread-safe, requiring coarse locking.
- `JobRepository` metadata updates contending on shared tables/row versions.
- Writers updating identical hot account/aggregate rows.
- An external API permitting only 20 in-flight requests.
- Sequential job validation/publication running after all partitions finish.
- One severely skewed partition dominating the critical path.
- Single-manager dispatch/replies bottlenecking remote topologies.

When a serial resource bottlenecks, **adding threads only grows queue waits, not throughput**.

### 11.3. Distinguish weak scaling from strong scaling

- **Strong scaling:** total work N stays fixed while adding workers; measure completion time.
- **Weak scaling:** work per worker stays roughly constant while N grows with workers; measure time/throughput at higher scale.

Benchmarking 1M records on 2 workers against 8M on 16 workers is **weak scaling**—you cannot claim a fixed 1M dataset will run 8x faster. State the scaling model and units explicitly.

## 12. Little's law, queuing, and signs of misplaced optimization

In a stable system, the average relationship is:

\[
L=\lambda W
\]

where `L` is requests/items inside the system, `\lambda` is throughput (per second), and `W` is residence time (seconds). Define boundaries explicitly: `HTTP in-flight`, `JDBC connections held`, or the full pipeline including queues.

### 12.1. API rate-limiter example

If a downstream API averages `W=0.4s` per call and permits only `C_{\mathrm{http}}=12` in-flight calls, the ideal ceiling is:

\[
R_{\mathrm{http}}\lesssim\frac{12}{0.4}=30\ \mathrm{requests/s}.
\]

If every item makes one API call and the job targets 500 items/s, **scaling workers from 8 to 64 cannot bypass that quota**. Cut API calls per item, use bulk APIs, cache validly, request approved quota increases, or adjust the SLA.

**Note:** `30 requests/s` is an upper approximation assuming steady latency, one slot held full-duration, and zero timeouts/retries. Explicit rate limiters may cap lower.

### 12.2. Queue growth when intake exceeds downstream capacity

If upstream admits `R_{\mathrm{in}}=300` items/s while downstream completes only `R_{\mathrm{out}}=120` items/s, after 10 minutes:

\[
\Delta Q\approx(300-120)\times600
=108,000\ \text{items}.
\]

If `Q` sits in an in-heap executor queue, benchmarks initially boast high read throughput before hitting OOM/timeouts minutes later. Even with a durable broker/manifest queue, retention, queue age, and deadlines still apply. **Never call higher ingest rate a scaling success if backlogs fail to drain.**

### 12.3. Coordinated omission

If a load generator only sends the next request after the prior one completes, it **automatically throttles itself** when the system slows down. Measured latency looks far lower than users see under a fixed arrival rate—**coordinated omission**. In batch jobs, the equivalent error is timing only successful chunks while ignoring time workers spent waiting on queues/permits or periods when admission paused.

Distinguish:

- **Open-loop arrival/load:** work arrives on schedule unthrottled by responses (until admission/capacity policies reject).
- **Closed-loop load:** workers pull the next unit only after finishing the prior unit.
- **End-to-end backlog age:** time from work ready/queued until validated output.
- **Service time:** time spent actively processing once resources are granted.

Pick the model matching production arrivals; never massage metrics to hide wait time.

## 13. Why must Spring Batch benchmark at the right transaction boundary?

`chunkSize` directly affects:

- Chunk commit counts and `JobRepository` checkpoint updates.
- JDBC round-trips and batch writer efficiency.
- Heap memory retaining chunk items/objects/buffers.
- Lock hold duration and rollback scope when chunks fail.
- Retry behavior, commit intervals, and reader state persistence.
- Graceful stop latency and crash recovery time.

`chunk=2000` can beat `chunk=200` on a spotless run by cutting metadata/commit overhead, yet lose badly at a 1% chunk failure rate because every rollback/retry replays far more work.

### 13.1. Simplified cost model

Assume:

- `N` items.
- `K` items/chunk.
- `t_item` average processing cost per item.
- `h_commit` overhead per chunk commit.

In sequential, error-free execution:

\[
T(K)\approx N\,t_{\mathrm{item}}
+\left\lceil N/K\right\rceil h_{\mathrm{commit}}.
\]

This explains why larger `K` amortizes commit overhead. It **ignores** memory, DB lock waits, batch latency, failures/retries, writer sizing effects, and parallelism; never use it to optimize `K` toward infinity.

### 13.2. Chunk-size benchmarking with a failure profile

| Chunk K | Committed throughput clean (hypothetical) | p99 TX latency | 1% injected failure | Conclusion |
| --- | ---: | ---: | --- | --- |
| 50 | 480 items/s | 90 ms | Low retry cost | Possibly metadata-bound |
| 200 | 690 items/s | 280 ms | Tolerable | Candidate |
| 500 | 740 items/s | 900 ms | Costlier rollbacks | Needs SLO check |
| 2000 | 770 items/s | 4.2 s | Terrible retry tail | Reject despite clean speed |
| 5000 | 720 items/s | 12 s | Expensive locks/memory | Regression |

Never crown 770 items/s the "winner" if the job must honor graceful stop ≤5s, metadata/correctness rules, or p99 DB transaction latency limits. Pick on the **Pareto frontier** across throughput, tails, resources, recovery, and operations.

### 13.3. Never optimize by weakening checkpoint safety

Disabling `saveState` or swapping to a non-checkpointing reader speeds up clean runs slightly, yet crash restarts either re-read from scratch or skip data. If a job requires restartability, a checkpoint-free benchmark **is not comparable** to a checkpointed baseline.

If business rules explicitly allow "at most once" without restarts or full versioned reprocessing, document that contract clearly. Never silently strip checkpoints just to improve elapsed times.

## 14. Distinguishing threads, partitions, gridSize, and datasource pools

| Parameter | Controls | NOT synonymous with |
| --- | --- | --- |
| `taskExecutor.corePoolSize` | Core threads per executor semantics | Logical partition count |
| `taskExecutor.maxPoolSize` | Upper thread creation limit | Guaranteed throughput |
| `taskExecutor.queueCapacity` | In-memory pending tasks | Durable work queue |
| `Partitioner.partition(gridSize)` | Partitioning input/hint | Fixed thread or pod count |
| Partition manager `gridSize` | Dispatch split hint | Database connection cap |
| `chunk(K)` | Target items per transaction | Concurrent chunk count |
| Hikari `maximumPoolSize` | JDBC connection ceiling for **one pool** | DB cluster limit or DB TX throughput |
| Broker consumer concurrency | Active consumers | Unacked message prefetch |
| Kubernetes replicas | JVM instance count | Auto-scaling cluster quota |

A benchmark changing only `maxPoolSize` while leaving `queueCapacity=10000` may fail to grow active threads because `ThreadPoolExecutor` queues tasks after core threads fill. **Measure actual active workers**, never infer from config.

### 14.1. Cluster-wide pool size sum

With 6 worker pods at Hikari max 20 each, manager pool 6, and online services 25:

\[
C_{\mathrm{configured,total}}
=6\times20+6+25=151.
\]

If the DB only allocates `120 connections` across these components, config already oversubscribes before rollbacks or rolling-deploy surges. A test with two active pods passes, while **full rollout pod counts** exhaust DB connections. Benchmarks must log actual/configured pool budgets and cluster-wide concurrency.

### 14.2. Example bounded executor in Spring

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean("partitionExecutor")
public ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("batch-partition-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    executor.setWaitForTasksToCompleteOnShutdown(true);
    return executor;
}
~~~

This is a `@Configuration` bean method; Spring manages lifecycle/initialization. Example caps at **4 max active threads** with a 16-task queue. Under overload, tasks may be rejected, so Spring Batch/job logic must handle recovery properly. Never turn an in-memory executor queue into an undurable job database.

### 14.3. Illustrative Spring Batch 5.2 partition manager

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;

@Bean("partitionManagerStep")
public Step partitionManagerStep(
        JobRepository repository,
        Partitioner immutablePartitioner,
        @Qualifier("workerStep") Step worker,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    return new StepBuilder("partitionManagerStep", repository)
            .partitioner("workerStep", immutablePartitioner)
            .step(worker)
            .gridSize(16)
            .taskExecutor(executor)
            .build();
}
~~~

`immutablePartitioner` and `workerStep` are application-supplied beans. `gridSize(16)` is a hint while the executor caps active threads at 4. If the partitioner produces 16 shards, only 4 shards run concurrently. Across restarts, partition names/ranges and source snapshots must remain **unchanged**.

### 14.4. Multi-threaded step: benchmarks must verify thread safety

Adding `.taskExecutor(executor)` to a chunk-oriented worker step runs chunks in parallel without making stateful `ItemReader`s thread-safe. A `@StepScope` reader can be shared across **multiple chunk threads inside the same `StepExecution`**; it is not `@ThreadScope`. A multi-threaded benchmark may look faster simply because a non-thread-safe reader drops or duplicates items. Validate outputs via unique business keysets/versions/hashes, not timing alone.

### 14.5. Do not use deprecated throttleLimit as a new tuning knob

In Spring Batch 5.2, `throttleLimit` for multi-threaded steps has been **deprecated since 5.0**. When bounded chunk concurrency is needed, inspect executor configuration and `RepeatOperations`/`StepBuilder.stepOperations(...)` per Spring Batch docs. Benchmark queue/rejection/stop/restart semantics rather than tweaking a deprecated knob and claiming gains.


## 15. Benchmark harness: measuring runs and verifying outputs

Reliable benchmarks record **scenario, identifying `JobParameters`, code/config revision, elapsed time, output version, resource metrics, and quality gates**. Persist a structured record per run rather than printing `duration=420s`.

### 15.1. Java 17: timing a synchronous JobExecution

~~~java
import java.util.UUID;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.jdbc.core.JdbcTemplate;

record BenchmarkResult(
        String candidate, String revision,
        double elapsedSeconds, long outputCount) {}

final class BatchBenchmarkRunner {

    private final JobLauncher launcher;
    private final Job job;
    private final JdbcTemplate businessJdbc;

    BatchBenchmarkRunner(
            JobLauncher launcher, Job job,
            JdbcTemplate businessJdbc) {
        this.launcher = launcher;
        this.job = job;
        this.businessJdbc = businessJdbc;
    }

    BenchmarkResult measure(
            String candidate, String snapshotId) throws Exception {

        // Each CLEAN benchmark run gets isolated output,
        // avoiding ON CONFLICT DO NOTHING no-ops on later runs.
        String revision = "bench-" + UUID.randomUUID();

        JobParameters params = new JobParametersBuilder()
                .addString("snapshotId", snapshotId, true)
                .addString("outputRevision", revision, true)
                .addString("candidate", candidate, true)
                .toJobParameters();

        long startNanos = System.nanoTime();
        JobExecution execution = launcher.run(job, params);
        long elapsedNanos = System.nanoTime() - startNanos;

        // Valid only when JobLauncher is configured synchronously.
        if (execution.getStatus() != BatchStatus.COMPLETED) {
            throw new IllegalStateException(
                    "Job not COMPLETED (or launcher is async): "
                    + execution.getStatus());
        }

        Long rowCount = businessJdbc.queryForObject(
                """
                SELECT COUNT(*) FROM normalized_event
                WHERE output_revision = ?
                """,
                Long.class, revision);

        return new BenchmarkResult(
                candidate, revision,
                elapsedNanos / 1_000_000_000.0,
                rowCount == null ? 0L : rowCount);
    }
}
~~~

This is a **benchmark harness snippet**, not a complete production test. It assumes `normalized_event` carries `output_revision` and the writer writes each run to that revision. If `JobLauncher` is asynchronous, `launcher.run(...)` returns `STARTING`/`STARTED`; poll via `JobExplorer` up to a **finite deadline** until terminal status before stopping the clock and querying outputs. Never treat async `run(...)` return time as job elapsed time.

`outputCount` is only a baseline sanity check: add **missing/extra/mismatched key/hash/version** oracles. Any candidate with missing outputs or business errors is invalid even if `JobStatus` is `COMPLETED`.

### 15.2. Separate benchmark identity from restart identity

The `UUID` above creates isolated `JobInstance`s/outputs **for repeated clean-run benchmarks**. When testing restarts, **never generate new revisions/identifying params**: keep the exact `JobInstance` and create a new `JobExecution` via `JobOperator.restart(executionId)` after `FAILED`/`STOPPED` and recovery checks. In production, bind identities to business dates, snapshots, and logic versions rather than generating random `run.id` values to bypass `COMPLETED` status.

### 15.3. Measurement boundaries

~~~text
T_queue_wait = READY -> Job launch
T_job        = Job launch -> terminal JobExecution
T_validation = Job terminal -> output reconciliation
T_publish    = validation -> published revision
T_end_to_end = sum all phases
~~~

`System.nanoTime()` measures elapsed time within one JVM; if workers or managers crash, an external controller must hold the outer clock. Never subtract timestamps across two unsynchronized pods. Report **cold startup** and **steady-state** separately when both matter to SLAs.

### 15.4. Sample structured report

~~~json
{
  "scenario": "hotkeys-v1",
  "candidate": "C16-K250-pool12",
  "snapshotId": "immutable-v42",
  "runId": "round-07-B",
  "cacheProfile": "warm-cache",
  "inputCount": 12000000,
  "validUniqueOutput": 12000000,
  "elapsedSeconds": 720,
  "committedItemsPerSecond": 16666.7,
  "p99ChunkLatencyMs": 650,
  "hikariAcquireP99Ms": 18,
  "rollbackCount": 0,
  "missingKeyCount": 0,
  "mismatchCount": 0,
  "status": "COMPLETED",
  "note": "synthetic illustrative data"
}
~~~

These are **hypothetical figures**, not real measurements. `committedItemsPerSecond` is rounded from `12,000,000/720`; real reports should include verified checksums, JVM flags, DB schema/index stats, git commits, and environment fingerprints.

## 16. Measuring every layer: Job, Step, executor, JDBC, network

| Layer | Required metrics | Where to look when degraded |
| --- | --- | --- |
| Job | End-to-end elapsed, committed unique items/s, status | SLAs/restarts |
| Step | Read/write/commit/rollback/filter/skip counts | Retries/skips/correctness |
| Partition | Duration per shard, max/p95, skew ratio | Critical path/stragglers |
| Executor | Active/queued/rejected tasks | Threads, queues/backpressure |
| Hikari | Active/idle/pending, acquire/hold p99 | Pool starvation |
| Business DB | Query p99, row lock waits, WAL/IOPS, deadlocks | SQL/hot keys |
| `JobRepository` | Metadata update latency, optimistic conflicts | Chunk/partition overhead |
| HTTP | Requests/s, inflight, p95/p99, 429/503 | Quotas/latency/retries |
| Broker | Ready/unacked, redeliveries, reply lag | Remote dispatch/recovery |
| JVM/K8s | CPU throttling, heap/RSS, GC pauses, OOMKills | Resource saturation |
| Correctness | Missing/extra/mismatched keys, duplicate external effects | Invalid benchmark |

Exact metric names depend on Spring Batch 5.2, Micrometer, Hikari, brokers, and custom instrumentation. This table lists **what must be measured**, not an assurance every metric exists out of the box.

### 16.1. Example Micrometer Timer for an isolated phase

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

final class PhaseMetrics {
    private final MeterRegistry registry;

    PhaseMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    <T> T timed(String scenario, CheckedAction<T> action)
            throws Exception {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return action.execute();
        } catch (Exception ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(Timer.builder("batch.phase.duration")
                    .tag("scenario", scenario)
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }

    interface CheckedAction<T> {
        T execute() throws Exception;
    }
}
~~~

This measures duration of the wrapped call, which **is not automatically chunk transaction duration**. Avoid high-cardinality tags like `JobExecutionId`, business keys, or unbounded partition IDs; keep IDs in logs and traces.

### 16.2. Distinguish JDBC acquire, hold, SQL, and TX durations

- **Acquire latency**: time waiting on Hikari to borrow a JDBC connection.
- **Hold duration**: borrow to return of connection.
- **SQL execution/lock waits**: slow queries due to CPU/IO/locks.
- **Chunk transaction duration**: begin → commit/rollback.

If acquire p99 is high while SQL is fast, threads are waiting on the pool. If SQL lock waits are high while acquire is fast, growing the pool just puts more transactions in contention on hot rows. If workers hold connections while waiting on HTTP, fix transaction boundaries before growing the pool.

## 17. A controlled tuning matrix

Practical sequence:

1. Measure **baseline production config** across P1–P5 over repeated runs.
2. Identify bottleneck/hypothesis: chunk overhead, SQL locks, CPU, skew, or API quota?
3. Sweep `K=100,250,500,1000` with fixed C/pool to understand chunk impact.
4. Sweep `C=2,4,8,16` at a sensible K within resource budgets.
5. Measure Hikari occupancy/hold times; never blindly push pools toward `max_connections`.
6. Test selected `C×K` interactions to expose memory/lock amplification.
7. Inject 429/503s, DB timeouts, skew, and worker crashes on top candidates.
8. Compare repeated paired runs and uncertainty; if inconclusive, measure further.

### 17.1. Illustrative matrix

| Run | Workers C | Chunk K | Hikari max/pod | Partitions P | Question |
| --- | ---: | ---: | ---: | ---: | --- |
| A | 4 | 100 | 8 | 16 | Baseline |
| B | 4 | 250 | 8 | 16 | Chunk commit overhead |
| C | 4 | 500 | 8 | 16 | Memory/rollbacks |
| D | 8 | 250 | 8 | 16 | Does C exceed pool? |
| E | 8 | 250 | 12 | 16 | Pool interaction |
| F | 16 | 250 | 12 | 16 | DB contention |
| G | 16 | 500 | 12 | 16 | Long TX × C |
| H | 16 | 500 | 12 | 64 | Skew/partition overhead |
| I | 16 | 500 | 12 | 64 | Worker kill/restart |
| J | 8 | 250 | 12 | 64 | HTTP quota/retries |

At C=16 and pool=12, a one-connection-per-worker workload bottlenecks; a workload keeping HTTP outside transactions may still fit thanks to low connection occupancy. **Measure occupancy rather than eyeballing pool numbers.**

### 17.2. Interaction experiments

One-factor-at-a-time clarifies isolated knobs but misses interactions. After piloting, test a factorial subset:

~~~text
C in {4, 8, 16}
K in {100, 500}
6 combinations, each with repeated runs
~~~

Never call the winner across 6 combinations a "global optimum." State only that it is **best within the measured space**.

### 17.3. Keep input invariant when changing P

Whether P=16 or P=64, total source snapshot/keyset/logic must remain identical to compare sharding efficiency. Changing P often changes the **partition plan**, so launch a **fresh** benchmark `JobInstance` with an isolated output namespace; **never change ranges/names mid-restart of the same `JobInstance`**.

### 17.4. Never tune to a single seed

If seed P1 generates uniform keys, a candidate shines while failing on P3's hot-key lock contention. Run both A and B on **identical seed/profile sets** and aggregate per profile. Never let a higher overall average mask a severe regression on a mandatory workload.


## 18. Trace bottlenecks with data before raising concurrency

### 18.1. Condensed diagnostic tree

~~~mermaid
flowchart TD
    A["Low committed throughput"] --> B{"Output correctness PASS?"}
    B -->|No| FIX["Stop tuning: fix missing/duplicates/skips"]
    B -->|Yes| C{"Worker CPU near quota?"}
    C -->|Yes| CPU["CPU profile / JIT / GC / algorithm"]
    C -->|No| D{"Hikari pending or DB lock waits?"}
    D -->|Yes| SQL["SQL plans / TX duration / hot keys / pool"]
    D -->|No| E{"API 429/p99 or broker lag?"}
    E -->|Yes| NET["Rate/inflight limits / retries / backpressure"]
    E -->|No| F{"Metadata latency or skew?"}
    F -->|Yes| PART["JobRepository / P / K / critical path"]
    F -->|No| TRACE["Trace reader/processor/writer and caches"]
~~~

Multiple bottlenecks can coexist; this tree guides investigation rather than proving a single cause. Fixing one bottleneck often uncovers the next.

### 18.2. DB-bound does not automatically mean connection-starved

~~~text
Active workers        16/16
Hikari active/pending 12/4
DB CPU                22%
Row-lock wait p99     2.4 s
Committed throughput  320 items/s
~~~

Raising the pool 12→24 lets even more writers contend on hot rows and can **reduce** throughput. First inspect SQL query plans, indexes, lock ordering, transaction hold times, hot keys, and sharding by low-contention keys.

### 18.3. CPU-bound does not automatically need more threads

A 4-vCPU pod running a CPU-heavy `ItemProcessor` is already CPU-throttled. Raising threads from 8 to 32 only inflates context switching and GC. Optimize algorithms, allocate appropriate CPU, or spread work across pods within aggregate DB/API budgets. Compare **items/s per allocated vCPU**, not raw speed alone.

### 18.4. Skew and metadata-bound behavior

If 63 partitions finish in 4 minutes while one runs for 35 minutes, the critical path is that heavy shard—not a thread shortage. Improve splitting by **bytes/cost**, while **never changing partition names/ranges across restarts of the same `JobInstance`**.

Conversely, 4,096 tiny partitions can incur `JobRepository`/`ExecutionContext`, dispatch/serialization, and reader setup costs exceeding useful work. Measure per-partition setup time and metadata latency before raising `gridSize`.

## 19. Architecture comparisons must normalize for resources and restarts

| Architecture | Potential benefit | What to benchmark beyond clean throughput |
| --- | --- | --- |
| Single-threaded chunk | Simple, low overhead | Scaling ceiling, elapsed time |
| Multi-threaded Step | Concurrent chunks | Reader/writer thread safety, restarts |
| Parallel Steps | Independent flows in parallel | Shared pools, dependencies |
| Local partitioning | Worker `StepExecution`s per shard | Skew, manager/metadata overhead |
| Remote partitioning | Multi-JVM scaling | Broker, startup, lost replies, fencing |
| Remote chunking | Manager reads, workers process/write | Manager bottleneck, ACKs/replies, replays |

Comparing a 4-vCPU single-JVM baseline against an 8-pod × 4-vCPU remote setup does not prove remote is more efficient just from an 8x speedup: CPU allocation grew 8x. Report throughput **per allocated vCPU**, memory/JDBC connections, broker/network bytes, cost per million records, and recovery time.

### 19.1. Include startup time, not just worker processing

Remote workers taking 10 seconds to process plus 45 seconds to spin up pods/JVMs, initialize brokers, and aggregate replies lose to a 30-second local job. For short daily batches, **cold-start overhead** dominates SLAs. Measure from Job ready until validated/published output.

### 19.2. Restart semantics differ

- Multi-threaded Step: shared reader state/checkpoints, out-of-order chunks.
- Local partitioning: fixed partition keys/ranges, restarting failed workers.
- Remote partitioning: process hard kills, lost ACKs/replies, and stale workers.
- Remote chunking: manager reader checkpoints, worker writer commits, message correlation.
- Parallel steps: dependencies and step-level partial completions.

Compare only candidates **meeting identical output and recovery contracts**. A candidate that wins by dropping checkpoints is solving a different problem.

## 20. Benchmark fault tolerance, not just clean runs

| Failure scenario | Injection point | What to measure | Invariant |
| --- | --- | --- | --- |
| Processor/writer error | Mid-chunk before commit | Rollback/retry duration | Zero partial writes |
| Worker hard kill | After business commit before reply | Recovery time/redelivery | Zero duplicate effects |
| Metadata DB outage | `JobRepository` updates | Checkpoint/restart lag | No false success |
| DB deadlock | Hot-row writes | Lock waits/retry amplification | Atomic writer |
| HTTP 429/503 | Fake downstream server | Rate/backoff/queue age | No skipping required data |
| Lost broker ACK/reply | Transport | Requeue/retry | Idempotent output |
| Memory OOMKill | Large chunks/prefetch | Restart, heap/RSS | Zero lost durable work |
| Partition skew | One heavy shard | Max partition duration | Complete keyset |
| Daily + backfill | Shared pools | Daily SLA regression | Both jobs accurate |
| Rolling update | Old/new pods active | Global quotas | Zero dual worker owners |
| Mutable input | Source mutates post-fail | Manifest detection | Fail closed |

### 20.1. Total recovery time must be defined

~~~text
T_detect   = worker crash -> incident observed
T_drain    = time to resolve in-flight / ACK / leases
T_repair   = reconcile ambiguous business state
T_restart  = replacement process/worker ready
T_resume   = remaining processing -> COMPLETED
T_validate = final output reconciliation

T_recovery = sum of phases
~~~

Timing only `T_resume` on a fresh worker hides failure detection, lease timeouts, and state repair. Under tight SLAs, reserve headroom for the tail of the entire chain.

### 20.2. Baseline SQL oracle after crash/restart

~~~sql
-- Records from immutable input missing in output.
SELECT event_id
FROM frozen_source_event
WHERE snapshot_id = :snapshotId

EXCEPT

SELECT event_id
FROM normalized_output
WHERE output_revision = :revision;
~~~

This query must return zero rows. Add the reverse `EXCEPT` for extra keys, plus joins verifying versions, hashes, and amounts. Never compare `COUNT(*)` alone: missing and extra rows can cancel out.

If the business writer and `JobRepository` use **two non-atomic local datasources**, test both failure windows:

- Business commits while checkpoint stays stale ⇒ replay and duplicate risk.
- Checkpoint advances while business did not commit ⇒ missing-data risk.

An idempotent writer blocks duplicate replays yet **cannot recreate items skipped by a reader**; reconciliation and repair plans remain mandatory.

### 20.3. Unfair "optimizations"

A candidate can look faster by disabling `ItemStream.saveState`, removing idempotency checks, swallowing business errors via skips, skipping ACK/reply verification, or publishing asynchronously without awaiting completion. Whenever correctness or restart contracts break, **disqualify the candidate**—never call it an optimization of the same task.

## 21. Choose configs on the Pareto frontier, not raw lowest runtime

Hypothetical **illustrative** table across repeated candidate runs passing quality gates:

| Candidate | Median committed items/s | Job p95 | DB lock p99 | Worker recovery | Data correctness |
| --- | ---: | ---: | ---: | ---: | --- |
| A: C4 K100 | 460 | 82 min | 80 ms | 4 min | PASS |
| B: C8 K250 | 690 | 66 min | 140 ms | 5 min | PASS |
| C: C16 K500 | 760 | 61 min | 900 ms | 18 min | PASS |
| D: C32 K1000 | 790 | 88 min | 4 s | 34 min | PASS |
| E: C32 K2000 | 810 | 55 min | 5.1 s | — | **FAIL: missing keys** |

If contracts demand **p95 job ≤75 min**, A and D fail. E is disqualified immediately for data loss despite having the highest median throughput. C beats B on throughput yet suffers far worse recovery and lock waits. Choosing B vs. C depends on recovery SLAs, resource headroom, and variance across repeated runs.

### 21.1. Decision order

1. **Hard correctness gates:** missing=extra=mismatch=0, idempotent external effects, restart PASS.
2. **SLA/contract gates:** job p95/p99, recovery duration, API/DB quotas, deadlines.
3. **Operational risk:** contention, pool saturation, metadata lag, retries, rollout safety.
4. **Efficiency:** committed throughput, cost per valid item, CPU/DB/broker footprint.
5. **Uncertainty:** does the effect hold across profiles and repeated runs?
6. **Rollback:** does reverting config preserve `JobInstance`/partition state cleanly?

Never use a weighted score to "trade" lost data for speed. Scoring applies **only after** hard gates pass.

### 21.2. Conclude "inconclusive" when evidence falls short

If A vs. B sits within noise, the candidate only ran P1 without P3/P4, or worker restarts went untested, the honest verdict is **insufficient data**. Collect more representative scenarios/profiles or run a guarded canary rather than picking from one pretty run.


## 22. Prevent benchmark overfitting with validation workloads and safe rollouts

A candidate can tune wonderfully onto the exact benchmarks picked by developers while performing poorly on unseen workloads. Just like machine learning, **evaluate on data outside the tuning set**.

### 22.1. Separate tuning set and validation set

Example:

- **Tuning set:** three representative snapshots covering uniform, CPU-heavy, and hot-key distributions.
- **Validation set:** separate snapshots/seeds featuring severe skew, late-arriving data, and API timeouts.
- **Production canary:** live traffic under guardrails, observed independently of tuning.

Never tweak parameters after peeking at the validation set and still claim that set as "unbiased validation." Once you retune against it, the validation set becomes part of tuning, requiring a fresh holdout or production canary.

### 22.2. When direct shadow-writing is unsafe

One way to verify candidates is a **shadow run** reading the same source snapshot into an isolated output revision and comparing keysets/hashes/amounts—**never publishing** test revisions.

However, if workers call payment APIs, send emails, or cause non-idempotent side effects, **never shadow-run two versions executing real side effects**. Use sandbox/fake downstreams, proven dry-run policies, or canaries on disjoint input partitions with stable operation keys.

### 22.3. Phased canary rollout

Suggested flow:

1. **Preflight:** baseline report, candidate config diff, rollback values, owner, and SLOs.
2. **Staging:** tuning/validation/fault/restart tests PASS.
3. **Canary 1:** small valid input subset, isolated output version, capped concurrency/rate.
4. **Canary 2:** raise workload share within budget while keeping daily/online headroom.
5. **Peak observation:** observe during representative load windows, not just quiet overnight hours.
6. **Scale-up:** step up workers/pods gradually, tracking metrics/limits across rolling surges.
7. **Final decision:** promote fully or roll back on any hard-gate breach.

Scale canary percentages based on business risk and load—there is no universal "10% is always safe." For **partitioned** batches, ensure canary and baseline never write unversioned shared business keys simultaneously.

### 22.4. Canary rollback does not mean reversing committed data

Lowering `workers`/`chunkSize` for **new `JobInstance`s** is straightforward. Yet mid-run on an active Step, changing partition manifests or reader checkpoints across restarts can corrupt data. Classify config rollbacks into:

- **Runtime-reversible tuning:** executor concurrency, queue caps, admission rates within tested bounds.
- **Restart-sensitive settings:** chunk checkpoint assumptions, partition names/ranges, reader/writer state layouts.
- **Business schema/logic:** output versions, SQL semantics, API operation keys.
- **Infrastructure:** DB pools, broker consumers, pod replicas, rollout overlap.

If a change touches checkpoint formats or partition plans, prepare a tested **migration/reprocess revision**—never casually "roll back the binary" and resume the same `JobInstance`.

## 23. Record final results as an auditable decision

Never write just "B was 15% faster, picked B." A concise **performance decision record** should capture:

~~~text
Decision ID:         batch-tuning-2026-11-26-07
Current config:      C=8, K=250, P=32, DB pool=12/pod
Candidate config:    C=12, K=250, P=32, DB pool=12/pod
Reason/hypothesis:   Workers IO-bound, Hikari occupancy has headroom
Scenarios:           P1..P5, same immutable snapshots
Repetitions:         10 paired rounds (ordered/randomized)
Primary measure:     committed unique items/s
Secondary measures:  job p95, chunk p99, lock waits, CPU/RSS,
                     connection pending, retry/rollback, cost
Correctness:         missing=0, extra=0, mismatch=0
Restart:             process kill + replay safety PASS
Observed effect:     +X% median, 95% interval [L,U] (measured)
Risk/tradeoff:       resource use and failure tail documented
SLA decision:        PASS / FAIL / INCONCLUSIVE
Rollout:             staged canary with guardrails
Rollback:            restore former worker cap; do not mutate plan
Owner/approval:      ...
~~~

**`X`, `L`, and `U` are placeholders for real measured numbers**; never invent confidence intervals just because the template includes them. When data is insufficient, record `INCONCLUSIVE` with reasons.

### 23.1. Lock decision criteria before viewing results

Finalize upfront:

- Mandatory workload profiles.
- Primary metric and unit of measurement.
- Minimum practical improvement.
- Hard correctness/restart gates.
- p95/p99 or worst-case SLOs.
- Pool/API/CPU/memory/resource budgets.
- Warmup and cache policies.
- Round count, run ordering, and invalid-run handling rules.
- Rollback and canary stop triggers.

Switching the primary metric from throughput to median after seeing results because the candidate happened to win introduces **selection bias**. Exploratory findings are fine if labeled "exploratory" and confirmed on fresh runs.

### 23.2. Never discard outliers solely for being slow

A slow run triggered by PostgreSQL autovacuum or a long GC pause may reflect **real production behavior**. Exclude a run from primary analysis only under a **pre-declared exclusion rule**, e.g., failed fixture migration or an out-of-scope node power loss. Report invalid/outlier rates openly rather than silently deleting bad runs.

## 24. Controlled performance tuning runbook

### 24.1. Before benchmarking

1. Identify job name, dataset snapshot, volume, business SLAs, and quality gates.
2. Lock **baseline config** alongside code commit, DB schema, JVM, and worker/pod specs.
3. Build workload profiles: I/O, CPU, hot-key, skew, downstream latency, restart.
4. Pick primary metrics: **committed unique items/s** and end-to-end elapsed time.
5. Define secondary/tail metrics and resource budgets.
6. Create immutable source/partition manifests and data fingerprints.
7. Prepare output namespaces or reset steps so every run executes real writes.
8. Decide warm/cold cache policy, startup timing, and run ordering.
9. Lock repetition counts and decision thresholds before inspecting metrics.
10. Set up dashboards and controlled fault injection.

### 24.2. During benchmarking

11. Run pilot/warmup passes and measure initial variance.
12. Execute A/B in randomized/interleaved order where applicable.
13. Verify job status **and business correctness after every run**.
14. Record read/write/commit/rollback counts, memory/CPU, Hikari, DB locks, HTTP/broker stats.
15. Record actual active workers/pods, not merely declared configs.
16. Watch for drift: caches, DB size, background jobs, index stats, network.
17. If any run fails the business oracle, mark **invalid/fail** and never use its throughput as positive evidence.
18. Never alter multiple parameters between rounds without a versioned candidate ID.
19. Keep input distributions/logic fixed; never let prior outputs turn runs into no-ops.
20. During fault injection, record markers, observed recovery, and final reconciliation.

### 24.3. Analysis and decision

21. Compute median/mean, per-run variance, paired effects, and uncertainty properly.
22. Separate **chunk** p95/p99 from **`JobExecution`** p95/p99 and recovery tails.
23. Compare per workload profile; surface regressions hidden by overall means.
24. Analyze critical-path partitions, resource saturation, and retry amplification.
25. Disqualify candidates breaching correctness, restart, or resource budgets.
26. Evaluate Pareto trade-offs across throughput, tails, recovery, and cost.
27. Assign `PASS`/`FAIL`/`INCONCLUSIVE` per preset policy.
28. Run the untouched validation set.
29. Draft canary plans, rollback plans, and assign incident owners.
30. Archive the decision record with snapshot checksums and exact configs.

### 24.4. Post-deployment

31. Monitor production across multiple business cycles, including peaks and cold starts.
32. Watch rollback triggers: p99/lock waits, 429/503s, output mismatches, daily SLAs.
33. On anomalies, throttle admission/concurrency controllably rather than enlarging every pool.
34. Before restarting `FAILED`/`STOPPED` jobs, preserve `JobInstance` identifying params and partition manifests.
35. Reconcile outputs before publishing instead of trusting `BatchStatus.COMPLETED` alone.
36. Update benchmark suites for new production profiles while retaining historical baselines to catch regressions.

## 25. Common misconceptions

| Claim | Correction |
| --- | --- |
| "One 20% faster run is enough to adopt." | Requires repetition, uncertainty bounds, and representative workloads. |
| "Second run was faster, so code B is better." | Warmed caches/JIT/DB buffers may explain it. |
| "Only measure median; p99 doesn't matter." | Tails often govern SLAs and recovery windows. |
| "p99 of 10,000 chunks equals p99 of 10,000 jobs." | Wrong sample unit; chunks inside one job are correlated. |
| "High items/s read means strong throughput." | Must measure committed and validated business effects. |
| "Job `COMPLETED` guarantees accurate output." | Missing/extra/hash/external effects require an oracle. |
| "Larger chunks are always faster." | Memory, locks, rollbacks, and stop latency climb. |
| "More threads always raise throughput." | Amdahl's law, DB contention, API quotas, metadata bottlenecks. |
| "`gridSize` equals worker thread count." | Partition hint differs from executor/pod concurrency. |
| "Hikari max 32/pod means DB uses only 32 connections." | Sum across all pods, pools, and co-located services. |
| "Growing the pool always cures SQL lock waits." | Often intensifies contention instead. |
| "Low CPU usage means room to add threads." | Workers may be blocked on JDBC/API/brokers. |
| "Remote ran 8× faster, so it's 8× more efficient." | May consume 8× CPU/pods; measure cost/throughput. |
| "Only warm-cache benchmarks matter." | Short batch jobs hit cold starts frequently. |
| "No need to time startup if workers run fast." | E2E SLAs cover startup, dispatch, and publication. |
| "Benchmarking 1M rows accurately predicts 100M rows." | DB sizes, skew, memory, indexes, and metadata shift. |
| "Raising P fixes partition skew on restart." | Never alter partition plans for an existing `JobInstance`. |
| "Skip transient errors to measure raw throughput." | Violates the business contract. |
| "`ON CONFLICT DO NOTHING` makes tests produce fast output." | Output may be stale from prior runs; isolate namespaces. |
| "Simultaneous A/B runs are always fairer." | Candidates can contend on shared DB/API, creating confounders. |
| "10 runs in the same minute are independent." | Cache/time autocorrelation creates fake precision. |
| "Slow outliers are noise—delete them." | May be real production tails; require pre-agreed rules. |
| "A tight confidence interval proves every SLA passes." | Effect intervals differ from job-level tail distributions. |
| "JUnit exception tests prove crash safety." | Hard kills, lost replies, and unknown commits differ from Java exceptions. |
| "Idempotent upserts fix checkpoint-skipped items." | Only guards replays; missing items require reconciliation. |
| "One benchmark config wins every workload." | Optimal settings depend on data, traffic, and resource profiles. |
| "Pick the fastest config and figure out SLAs later." | Lock SLAs and hard gates before experimenting. |
| "Rolling back config automatically rolls back data." | Checkpoints, schemas, and partition plans may be incompatible. |

## 26. Checklist before accepting a configuration change

- [ ] Backed by a hypothesis and bottleneck evidence, not intuition.
- [ ] Primary metric is committed useful work per unit time per contract.
- [ ] End-to-end elapsed includes startup, queuing, and validation/publication when required by SLAs.
- [ ] Workload matrix covers production patterns and failure conditions.
- [ ] Source snapshots, source versions, and partition manifests are immutable.
- [ ] Data distributions, skew, payload sizes, and hot-key ratios are documented.
- [ ] A/B runs share identical code/business logic and output semantics.
- [ ] Each run uses an independent output namespace or properly reset database.
- [ ] Warm/cold cache, JVM JIT/GC, and DB state policies are explicit.
- [ ] Benchmarks use repeated runs and paired/randomized order where suitable.
- [ ] Variance/uncertainty reported at the **run/round** level, avoiding item-level pseudo-replication.
- [ ] Never cherry-picked the fastest run or dropped slow outliers post-hoc.
- [ ] Concurrent online traffic/shared resource conditions controlled or recorded.
- [ ] Chunk, job, and critical-path partition p95/p99 measured in proper units.
- [ ] Hikari active/pending/acquire/hold times, DB lock waits, and `JobRepository` latency measured.
- [ ] CPU/GC/memory and broker/API inflight/rate/429/503 metrics collected.
- [ ] Verified actual applied C/K/P/grid/pool/pods matched intended config, not just config files.
- [ ] Aggregate pool sizes stay within cluster DB budgets including rolling surges.
- [ ] Retry/skip/rollback counts not hidden behind average throughput.
- [ ] Java readers/writers, partitioners, and `StepExecution` restart semantics tested.
- [ ] Fault-injected worker hard kills, lost replies, and metadata outages where appropriate.
- [ ] Business oracle (missing/extra/mismatch) and external idempotency PASSED.
- [ ] Checkpoints and consistency guards never disabled to win benchmarks.
- [ ] Unseen profiles outside the tuning set validated.
- [ ] Production canary has guardrails, an owner, and rollback criteria.
- [ ] Rollback does not drift partition contexts or identifying `JobParameters`.
- [ ] Performance decision record and reproducible evidence archived.
- [ ] When evidence is lacking, verdict is **`INCONCLUSIVE`**, never blind rollout.

## 27. Self-check questions

1. Why is a single benchmark run insufficient to justify raising thread counts in Spring Batch?
2. What causes a second run to be naturally faster even with identical code?
3. How does committed unique items/s differ from `readCount` and read attempts/s?
4. When `skipCount` rises, why does `JobExecution` `COMPLETED` not guarantee business contract compliance?
5. Are median chunk latency and p95 `JobExecution` duration in the same observation unit?
6. Why must you not bootstrap item latencies from one job as independent jobs?
7. What must a paired experiment guarantee?
8. When should you run cold-cache benchmarks instead of warm steady-state only?
9. Why can a candidate that excels on uniform keys fail on hot-key workloads?
10. How are speedup and parallel efficiency computed from throughput?
11. If the serial portion of a job is 10%, what is Amdahl's speedup limit at 16 workers?
12. If an API permits 12 in-flight calls with 0.4s mean latency, what is the ideal requests/s ceiling?
13. If upstream arrives at 300 items/s while downstream completes 120 items/s, how much backlog grows in 10 minutes?
14. How do `gridSize`, `chunkSize`, `ThreadPoolTaskExecutor.maxPoolSize`, and Hikari max pool differ?
15. Why do high Hikari pending waits and high DB lock waits not automatically prove the pool should grow?
16. Why can raising `chunkSize` cut clean elapsed time while worsening recovery tails?
17. If a benchmark disables checkpoints, why is comparing it against a restartable baseline unfair?
18. Why can `ON CONFLICT DO NOTHING` make subsequent benchmark runs artificially fast?
19. When varying partition count P, what must stay invariant for valid comparison?
20. Why must you never alter a `FAILED` `JobInstance`'s partition plan to benchmark new tuning?
21. Why can a 32-vCPU remote architecture not be compared solely by elapsed time against a 4-vCPU local run?
22. What differs when testing restarts in a multi-threaded step vs. remote chunking?
23. When business commits while metadata checkpoints lag, what error occurs on restart?
24. If a checkpoint advances while business writes failed to commit, does an idempotent writer restore missing records automatically?
25. When a worker suffers a hard kill after committing and before ACKing, what must tests assert?
26. Why does `JobExecution` p99 require far more independent job runs than chunk p99?
27. Under what conditions is a statistically significant 2% improvement not worth deploying?
28. Which hard gates must pass before placing candidates into a Pareto comparison?
29. When is concluding `INCONCLUSIVE` wiser than picking a new candidate?
30. Before rolling back a canary, why inspect checkpoint formats and partition manifests instead of just restoring env vars?

**Answer hints:** (1) Noise, workload skew, caches, resources, repeatability. (2) JIT, DB/OS buffer caches, pools, network warmup. (3) Committed accurate business keys rather than attempts. (4) Required records may be skipped. (5) No; one measures chunks, the other measures jobs. (6) Pseudo-replication and correlated failures. (7) Matched environment and workload conditions per pair. (8) When real SLAs include startup/cold paths. (9) Hot-row lock contention. (10) `S=R_C/R_1, E=S/C`. (11) Roughly 6.40×. (12) 30 requests/s ideally. (13) 108,000 items. (14) Partition hint, commit size, thread cap, JDBC connection cap. (15) SQL locks may be the root cause. (16) Memory, lock duration, and retry replay cost. (17) Different consistency contract. (18) Subsequent runs skip new row inserts via conflicts. (19) Snapshot, total keyset, payloads, resource context. (20) Old checkpoints/ranges become incompatible. (21) Different resource cost. (22) Reader/checkpoint vs. broker reply ownership. (23) Replay/duplicate risk. (24) No; reconciliation and repair are needed. (25) Accurate output, idempotency/reply/metadata consistency. (26) Job distributions differ from chunks; independent sample units differ. (27) Cost/complexity/tail risk outweigh gains. (28) Data correctness, SLAs, quotas, restarts. (29) Insufficient samples, high uncertainty, or untested profiles. (30) To avoid resuming on incompatible persisted state.

## References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, partitioning, remote processing, `gridSize`, and deprecated `throttleLimit`.
- [Spring Batch 5.2 — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): commit intervals and transactions.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `ItemStream`, `ExecutionContext`, restarts.
- [Spring Batch 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest` and Job/Step testing.
- [Spring Batch 5.2 — JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html): metadata persistence and transaction isolation.
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html): built-in observability, Micrometer, and observation context.
- [Spring Framework 6.2 — ThreadPoolTaskExecutor Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): core/max threads, queue capacity, rejections.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer`, samples, and histogram/percentile reporting.
- [HikariCP — Configuration Knobs](https://github.com/brettwooldridge/HikariCP): `maximumPoolSize`, acquire timeouts, and pool sizing.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): why larger pool sizes are not always better.
- [PostgreSQL — EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html): query plans and `BUFFERS`.
- [PostgreSQL — Runtime Configuration / Resource Consumption](https://www.postgresql.org/docs/current/runtime-config-resource.html): DB memory and resource budgets.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory requests/limits and throttling.
- [Gil Tene — Coordinated Omission](https://www.youtube.com/watch?v=lJ8ydIuPFeU): measuring latency without masking overload via self-throttling load generators; selectively applicable to batch workloads.

**Core takeaway:** **A single benchmark is one observation under one condition; it is not proof of the best production configuration.** Use **immutable snapshots, workload matrices, repeated paired runs, explicit business output contracts, and multi-layer metrics** to understand speedup, variance, p95/p99, and bottlenecks. In Spring Batch, every choice of `chunkSize`, `TaskExecutor`, `gridSize`, Hikari pool, and local/remote scaling must clear **hard gates for output correctness, transactions/restarts, quotas, and SLAs**, even under worker crashes or downstream overload. Select configurations via auditable trade-offs with canary and rollback paths—never from a single flattering elapsed time.
