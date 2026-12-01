# Measuring Maximum Throughput Within Latency and Error Rate Targets

## Learning Objectives

After this lesson, you will be able to:

- Define service capacity by completed throughput while still meeting latency and error rate bounds.
- Distinguish offered load, completed throughput, goodput, and sustainable load limits.
- Design a representative read/write workload, choose a load-generation model, and step load up under control.
- Read p50, p95, and p99 latency, error rates, queues, and saturation indicators.
- Identify the saturation knee where adding load no longer raises goodput and instead sharply increases latency or errors.
- Combine application metrics, connection pools, execution plans, and database resources to pinpoint limits.
- Produce a capacity report complete with conditions, scope, confidence, and operational recommendations.

## 1. Maximum Throughput Must Be Tied to Quality Targets

A system can process huge numbers of requests per second if requests are allowed to wait indefinitely or return errors. That figure does not describe the service capacity users actually receive. When measuring capacity, determine the highest throughput at which the system simultaneously satisfies both latency and error rate targets.

In the DATABASE_PERFORMANCE module, this measurement must reflect the real path from application to database: connection pools, SQL, execution plans, transactions, log flushes, I/O, lock contention, and network. A database may achieve high throughput in a simple INSERT test yet fail to hit the same rate under a real workload involving JOINs, UPDATEs, index maintenance, and multi-step transactions.

We define **maximum throughput within targets** as the highest load level the system sustains over a sufficiently long measurement window with acceptable goodput, latency within bounds, and error rates below configured limits.

This is a conditional operating point, not an absolute hardware maximum. Results are always tied to the workload, dataset, configuration, concurrency, duration, and SLOs used.

## 2. Distinguishing Offered Load, Throughput, and Goodput

Three concepts must be kept distinct:

- **Offered load:** the rate at which clients or load generators send requests to the system, typically measured in requests/s or transactions/s.
- **Completed throughput:** the rate at which requests finish, including both successes and failures if the counter tracks all terminated outcomes.
- **Goodput:** the rate of valid, successfully completed business transactions as defined by the test.

For example, a load generator sends 2,000 transactions per second. The system completes 1,700 transactions, of which 1,600 succeed and 100 fail. Offered load is 2,000/s, completed throughput is 1,700/s, and goodput is 1,600/s.

Do not report 2,000 transactions/s as database capacity if 300 requests sit queued or timed out. Nor should a single succeeded SQL statement count as a successful business transaction if the transaction ultimately rolls back or data fails validation checks.

### Defining the Unit of Work

Before measuring, define what one throughput unit represents:

- HTTP request, if measuring the full API.
- Logical transaction, if one business operation runs multiple SQL statements.
- Committed database transaction.
- A single statement or batch, if isolating the database engine specifically.
- Rows/s or bytes/s, if measuring data ingestion or batch processing.

Do not mix units. One logical transaction may execute 5 statements; comparing transactions/s with statements/s produces invalid conclusions.

## 3. Defining SLOs Before Running Benchmarks

An SLO (Service Level Objective) is a quantitative service-quality target over a measurement window. For capacity testing, you typically need at least:

- Minimum required goodput.
- p95 and p99 latency thresholds.
- Maximum allowed error rate.
- Duration for sustaining load at the target level.
- Resource and data correctness conditions.

Illustrative example:

| Criterion | Test Target |
| --- | ---: |
| Goodput | At least 1,500 successful transactions/s |
| p95 end-to-end latency | At most 150 ms |
| p99 end-to-end latency | At most 300 ms |
| System error rate | At most 0.5% |
| Sustained duration | 15 continuous minutes after warm-up |
| Data correctness | No lost, duplicated, or corrupted business results |

These are sample thresholds only. Real thresholds must come from product requirements, service agreements, and user expectations. Never pick thresholds after inspecting results just to make a benchmark look successful.

### Classifying Errors Properly

Not every unsuccessful outcome is an infrastructure failure. For example, a withdrawal rejected for insufficient balance may be a valid business outcome. Conversely, connection timeouts, deadlocks exceeding retry budgets, database unavailability, or unhandled serialization errors are system errors under an appropriate definition.

Define clearly:

- Business rejection: valid business denial, counted separately.
- Validation error: invalid input data, often excluded from database capacity if rejected before reaching the database.
- Transient database error: deadlocks, serialization failures, or other temporary faults.
- Timeout: request exceeds deadline or client stops waiting.
- Infrastructure error: connection failures, network resets, storage or node failures.
- Unknown/incorrect result: wrong response or corrupted data; treat as a critical error.

Error rates must have an explicit denominator. System errors may be divided by issued requests or terminated requests; document the formula and keep it unchanged across comparisons.

## 4. Measuring Latency by Percentiles

Average latency masks tail latency. A system where most requests are fast while a small subset waits several seconds still causes user-facing timeouts.

Common percentiles:

- **p50:** median, describing a typical request.
- **p90:** 90% of requests complete in this duration or less.
- **p95:** useful for gauging most requests while still revealing the slow tail.
- **p99:** sensitive to tail latency and queueing.
- **p99.9:** valuable for high-volume systems with strict requirements.

Measure end-to-end latency from request dispatch to receiving the final result. For database diagnostics, you can also measure stages like connection acquisition, execution, fetch, commit, and mapping, but never substitute a single stage for user-experienced latency.

### Why Does p99 Climb Before Throughput Drops?

As CPU, I/O, or connection pools approach limits, queues begin building. New requests are still accepted, yet they wait longer. During this phase, completed throughput may not visibly drop while p95/p99 already climb sharply.

That is why you should not locate capacity simply by raising load until throughput stops rising. The goal is to find the highest sustainable rate before latency or error rates breach SLOs.

### Aggregating Histograms Correctly

When running multiple load generator or application instances, never average individual p99 values to compute a system-wide p99. Merge histograms/buckets or use a metrics backend that computes quantiles from properly aggregated distributions.

Percentiles also need sufficient samples. With very few requests, p99 is noisy and may reflect just a handful of samples. Record request counts per window alongside percentiles to assess statistical confidence.

## 5. Maximum Throughput Within SLOs

Suppose a benchmark runs across multiple offered load levels. At each level, record goodput, p95, p99, and error rate over a stable window.

| Offered Load | Goodput | p95 | p99 | Error Rate | Meets SLO? |
| ---: | ---: | ---: | ---: | ---: | --- |
| 800/s | 798/s | 45 ms | 80 ms | 0.05% | Yes |
| 1,000/s | 997/s | 55 ms | 105 ms | 0.08% | Yes |
| 1,200/s | 1,195/s | 72 ms | 145 ms | 0.10% | Yes |
| 1,400/s | 1,390/s | 115 ms | 260 ms | 0.20% | Yes |
| 1,500/s | 1,470/s | 170 ms | 390 ms | 0.80% | No |
| 1,700/s | 1,510/s | 310 ms | 900 ms | 3.20% | No |

Suppose the SLO specifies p95 ≤ 150 ms, p99 ≤ 300 ms, and error rate ≤ 0.5%. The 1,400 offered requests/s tier is the highest in the table still meeting all thresholds, yielding goodput around 1,390/s.

Do not cite 1,510/s from the last tier as capacity because latency and error rate already breached limits. Nor should you claim 1,400/s is an absolute physical ceiling; it is the highest rate proven to meet SLOs across the tested points.

### Capacity and Headroom

Production should generally not run continuously right at measured capacity. Headroom is needed for bursts, query-mix shifts, backups, failovers, node degradation, and data growth.

If confirmed capacity is 1,400 good transactions/s and operational policy permits 70% utilization, initial planning load is roughly 980/s. Headroom margins should reflect traffic volatility and recovery requirements rather than a universal constant.

## 6. Identifying the Saturation Knee

The saturation knee is the region where increasing offered load yields minimal or zero goodput gains while latency, queues, or error rates climb steeply.

```text
Goodput
   ^                         ________
   |                     ___/
   |                 ___/
   |             ___/
   |         ___/
   |     ___/
   |____/________________________________> Offered load
        healthy scaling      saturation knee

Latency / Error
   ^                              /
   |                           __/
   |                       ___/
   |                  ____/
   |____________ ____/__________________> Offered load
```

This diagram is illustrative. The knee is not necessarily sharp; it may be a load band where marginal gains diminish and tail latency begins deteriorating.

Below the knee, raising load usually scales goodput nearly proportionally. Beyond the knee, requests queue up, wait times climb, retries multiply, and the system can spiral into load amplification.

You do not need to drive the system to a crash to find the knee. Stop increasing load once SLOs are consistently breached or dangerous signs appear, such as OOMs, nearly full logs, unrecoverable replication lag, or steadily growing storage queues.

## 7. Choosing a Load-Generation Model

The load model governs how requests are issued and directly affects measurements.

### Closed-Loop Load

In a closed loop, each virtual user sends the next request only after the prior request finishes, optionally pausing for think time.

Advantages:

- Easy to simulate a fixed concurrent user count.
- Reflects applications where users wait for results before taking the next step.
- Easy to control concurrency.

Limitations:

- When the system slows down, request emission rate drops automatically.
- Offered load is no longer independent of latency.
- Can mask the point where the system fails to sustain a fixed arrival rate.

### Open-Loop Load

In an open loop, the generator dispatches requests at a target arrival rate regardless of prior response times.

Advantages:

- Measures whether the system sustains a fixed arrival rate.
- Exposes queue buildup and rising latency when the server falls behind.
- Suits workloads with externally driven arrival rates.

Limitations:

- Requires managing queues inside the load generator.
- If the generator lacks capacity, actual offered load falls below target.
- When the server slows down, pending requests can grow huge; requires deadlines and load-shedding policies.

### Selecting a Model by Objective

Measuring API capacity by concurrent user count may call for a closed loop. Measuring capacity to absorb a fixed arrival rate usually calls for an open loop. Both can be run to examine different perspectives, as long as the model is documented clearly.

## 8. Avoiding Coordinated Omission

Coordinated omission occurs when a load generator records latency only for requests it actually sent, while pausing or slowing submissions during server slowdowns. Intervals when requests should have arrived but were never emitted go unmeasured, making results look better than reality.

For example, the system pauses for 2 seconds. A closed-loop generator with only 10 virtual users waits during that time and emits no new requests. Histograms fail to reflect the requests that would have arrived during those 2 seconds.

To mitigate it:

- Use an arrival-rate/open-loop model when testing against a fixed arrival cadence.
- Choose load generators with proper latency tracking and correction support where appropriate.
- Record offered rate, dropped/queued requests, and completed rate.
- Enforce queue caps and deadlines instead of silently dropping requests.
- Compare scheduled dispatch timestamps against actual send timestamps.

Do not blindly toggle correction on. Understand how the tool computes latency and avoid double-counting wait time already captured.

## 9. Building a Representative Database Workload

A benchmark is only valid if the workload resembles the system being forecasted. A primary-key read-only workload does not represent an application with JOINs, sorts, updates, and commits.

Collect or model:

- Proportions of SELECT, INSERT, UPDATE, DELETE, and UPSERT.
- Common query fingerprints and weights of each group.
- Row sizes, index counts, foreign keys, triggers, and constraints.
- Parameter distributions: hot keys, rare keys, large tenants, and skewed data.
- Rows returned, rows examined, and payload sizes.
- Statements per transaction and commit frequency.
- Cache hit/miss ratios and hot/cold data shares.
- Concurrency levels, connection pools, and think time.
- Background tasks such as vacuum, purge, checkpoints, backups, and replication.

### Transaction Mix

Example e-commerce workload:

| Business Group | Sample Weight | Characteristics |
| --- | ---: | --- |
| Read product detail | 35% | Keyed SELECT, a few JOINs |
| Search listings | 25% | Filtering, sorting, pagination |
| Read order | 15% | JOIN customer/order/items |
| Update cart | 10% | UPDATE/UPSERT, short transaction |
| Create order & deduct stock | 10% | Multiple statements, locks, and commit |
| Write event/audit | 5% | INSERT and log generation |

Weights are illustrative. Real workloads should derive from telemetry scrubbed of sensitive data and aggregated by query fingerprint.

### Preserving Business Semantics

Do not simplify transactions to the point of skipping constraints or commits required in production. For example, order creation must check inventory, insert order header, insert line items, and update inventory within the same transaction or designed workflow.

If a benchmark only runs INSERTs into an unindexed table with auto-commit disabled, it cannot predict capacity for an indexed multi-statement order-creation flow with frequent commits.

## 10. Test Data and Cache State

Data scale and distribution impact execution plans, index sizes, cache residency, and I/O.

The benchmark must clearly establish:

- Is the dataset smaller or larger than RAM?
- Have tables and indexes reached expected production scale?
- Are keys accessed uniformly or with skew?
- Is data already cache-warmed or starting cold?
- Are updates/deletes sufficient to generate realistic vacuum/purge work?
- Are statistics updated like production?

### Cold Cache vs. Warm Cache

Warm caches fit workloads frequently hitting hot subsets. Cold caches fit batch jobs or rarely accessed historical queries. Measure both separately if both matter.

Do not assume restarting the database is the only way to create a cold cache; restarts carry unintended side effects and may not mirror production state accurately. Use controlled test environments, datasets, and procedures.

### Dataset Must Be Large Enough

If indexes fit in RAM during benchmarks yet far exceed production buffer pools, read results will be overly optimistic. If only a few hot keys exist, lock contention and cache locality will also diverge from reality.

## 11. Stepping Load Up and Holding Stable Windows

A standard procedure:

1. **Baseline:** run low load to verify correctness and measurement overhead.
2. **Warm-up:** bring JVM, pools, database caches, and plan caches to target state.
3. **Ramp-up:** raise offered load or concurrency in small steps.
4. **Stabilization:** wait for queues and metrics to settle after each step.
5. **Measurement:** hold load long enough to collect representative samples and metrics.
6. **Ramp-down:** reduce load under control and observe backlog drainage.
7. **Validation:** inspect data, errors, rollbacks, replication, and resources post-test.

Do not use a fixed warm-up duration for every system. Confirm readiness via metrics: caches, throughput, latency, and queues must be relatively steady.

### Measurement Window Duration

A few-second window is usually too short for workloads involving checkpoints, GC, autoscaling, storage burst credits, or background maintenance. Choose window duration based on:

- Sample counts needed for stable percentiles.
- Checkpoint, log flush, and background task cycles.
- Time for caches/storage to reach steady state.
- Traffic and batch cycles in real environments.
- Time needed to detect cumulative errors or memory leaks.

For each load step, store metrics across granular sub-windows to spot declining throughput or creeping p99 over time. Never save only a single end-of-run average.

## 12. Concurrency and Little's Law

Concurrency is the number of work items actively executing or waiting in the system. Increasing concurrency can better utilize CPU/I/O up to saturation; beyond that, it primarily inflates queues and wait times.

Little's Law:

\[ L = \lambda \times W \]

Where:

- (L): average number of requests inside the system.
- (lambda): average completion throughput (requests/s).
- (W): average time spent in the system (seconds).

For example, if a system completes 1,000 transactions/s and average time in the system is 0.05 seconds, roughly 50 transactions are active or waiting on average.

Little's Law describes average relationships in steady state; it does not replace percentile latency tracking or queue analysis. When a system becomes unstable and queues grow continuously, steady-state assumptions no longer hold.

### Choosing Concurrency

Test multiple concurrency levels to determine:

- Up to what point does throughput scale?
- Where do p95/p99 start climbing?
- Does the connection pool show pending requests?
- Which limit hits first: CPU, I/O, or locks?
- Does higher concurrency raise goodput or only queued requests?

Do not equate maximum connection count with target concurrency. Idle connections, active queries, and lock-holding transactions are distinct states.

## 13. Measuring Across Load Generator, Application, and Database

The load generator can be the bottleneck. If it runs out of CPU, network, or sockets, offered load falls short of target and benchmarks underestimate server capacity.

### Load Generator

Collect:

- Offered rate and actual dispatch rate.
- Queued, dropped, or unsent requests.
- CPU, memory, network, and file descriptors.
- Worker/virtual user counts and event-loop saturation.
- Clock synchronization and measurement timestamps.

### Application

Collect:

- Request throughput, goodput, p50/p95/p99, and error rate.
- Connection acquisition, active/idle/pending pool counts.
- Execution, fetch, commit, and transaction durations.
- JVM CPU, heap, allocations, GC pauses, and thread-pool queues.
- Retry counts, timeouts, and queries per request.

### Database

Collect:

- CPU, memory, I/O, storage latency, and queues.
- Active sessions, connections, locks, deadlocks, and wait events.
- Query fingerprints, execution times, rows examined/returned.
- Logical/physical reads, buffer hit ratios, and temp spills.
- WAL/redo/log generation, flush latency, and checkpoints.
- Replication lag, background maintenance, and transaction age.

Align timestamps and aggregation windows to correlate events across tiers. If p99 rises alongside pool pending counts while database CPU stays low, the culprit may be pool sizing or transactions holding connections too long. If log flush latency climbs alongside commit p99, investigate the log write path.

## 14. Inspecting Execution Plans During Capacity Tests

Capacity tests do not just measure total query time. You must confirm the query mix uses expected access paths.

Inspect:

- Estimated rows versus actual rows.
- Scans/seeks and rows read before filtering.
- Join order and join algorithms.
- Sort/hash memory, spills, and temp I/O.
- Logical reads, physical reads, and buffer activity.
- Index usage and index maintenance overhead.
- Plan regressions across runs or after statistics updates.

PostgreSQL example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, total_amount
FROM orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
ORDER BY created_at DESC
LIMIT 50;
```

`EXPLAIN ANALYZE` executes the statement; use it carefully with write statements and in appropriate environments. In PostgreSQL, `pg_stat_statements` aggregates query fingerprints; `pg_stat_activity`, `pg_locks`, and wait events reveal concurrency state.

In MySQL, use Performance Schema statement digests, `EXPLAIN ANALYZE` where supported, and InnoDB status to examine queries, locks, buffer pools, and redo. In SQL Server, use Query Store, actual execution plans, `SET STATISTICS IO, TIME ON`, and wait statistics.

Plans during benchmarks must reflect representative parameters and statistics. A query running fast for one parameter value does not guarantee every parameter distribution gets the same plan.

## 15. Classifying Bottlenecks by Symptoms

| Symptom | Candidate Causes to Check | Confirming Metrics |
| --- | --- | --- |
| CPU near saturation, flat throughput | CPU-bound queries, expressions, joins, parallelism | CPU time, run queue, top query fingerprints |
| Low CPU yet rising latency | I/O waits, lock waits, network, or pool waits | wait events, storage latency, lock waits, pool pending |
| Sharp rise in logical reads | Broad scans, poorly matched indexes, bad cardinality | execution plans, rows examined, buffer reads |
| Commit p99 climbs | Log flush, storage, or replication acknowledgments | WAL/redo flush latency, log I/O, replica lag |
| Deadlocks/retries rise | Lock ordering, long transactions, hotspots | deadlock graphs, lock waits, retry counts |
| Temp spills rise | Insufficient memory grants/`work_mem` or huge sorts/hashes | spill metrics, temp bytes, memory pressure |
| Pool pending climbs | Undersized pool, connection leaks, or overloaded DB | active/idle/pending, usage duration, DB sessions |
| Throughput degrades over time | Cache exhaustion, checkpoints, depleted storage burst, backlogs | time-series I/O, checkpoints, dirty pages, queues |
| Single hot shard/node | Skew or hot keys | per-node CPU, I/O, requests, data size |

Never infer root cause from a single metric. Low CPU may mean all workers are blocked on locks; low overall storage utilization does not rule out high latency on one volume or an IOPS cap.

## 16. Connection Pools and Concurrency Limits

An undersized pool queues requests ahead of the database. An oversized pool floods the database with more sessions than it can efficiently schedule, inflating CPU context switching, memory, lock, and I/O contention.

During benchmarks, record:

- Maximum pool size and application instance count.
- Active, idle, and pending connections.
- Acquisition latency and timeouts.
- Connection usage duration.
- Total database sessions.
- Concurrent transactions and transaction hold times.

Sum potential connections across every application, worker, scheduler, admin tool, and integrated service—never look at a single instance's pool in isolation.

Benchmarks can sweep multiple pool sizes, changing one factor at a time under fixed offered load. If enlarging the pool fails to raise goodput while pushing p99 and DB CPU up, you have exceeded useful concurrency.

## 17. Retries and Error Amplification

Retries help recover from transient faults like deadlocks or serialization failures. Under heavy load, however, retries multiply actual operations hitting the database.

For example, 1,000 requests/s averaging 1.2 attempts each generates roughly 1,200 transaction executions/s. Counting only original requests understates database load.

Capture:

- Original requests and attempt counts.
- Retries broken down by error type.
- Committed transactions.
- Rolled-back transactions and terminal failures.
- Total elapsed time including backoff.
- Idempotency and duplicate side effects.

Do not disable retries to make numbers look cleaner if production retries. Conversely, never allow unbounded retries. Benchmarks must use bounded retry policies, backoff, jitter, and idempotency matching production design.

## 18. Capacity Tests, Stress Tests, and Soak Tests

These three test types serve different purposes:

| Test Type | Objective | Execution Method |
| --- | --- | --- |
| Capacity/load test | Determine load meeting SLOs | Step load up and measure goodput/latency/errors |
| Stress test | Understand behavior past capacity | Push load past thresholds safely; observe degradation and recovery |
| Soak/endurance test | Uncover cumulative issues over time | Sustain representative load long-term; watch memory, logs, queues, and bloat |

Capacity tests do not require crashing the system. Stress tests need strict stop thresholds and isolated environments. Soak tests expose connection leaks, memory leaks, long transactions, log growth, and background backlogs invisible to short runs.

## 19. Controlling Variables for Reproducibility

When comparing two configurations, hold steady:

- Database, driver, JVM, and application versions.
- Schema, indexes, constraints, and dataset.
- Query mix, parameters, and key distributions.
- Isolation levels, durability, and replication modes.
- CPU/RAM quotas, storage tiers, IOPS, and network.
- Load model, concurrency, ramp-up, and measurement windows.
- Cache state, statistics, and background jobs.

Change only one major factor group per comparison if isolating causality. Changing CPU, memory, pools, indexes, and query mix together makes attribution impossible.

Repeat runs enough times to gauge variance. If results fluctuate widely, investigate background jobs, caching, noisy neighbors, thermal throttling, GC, or storage bursts before publishing a capacity figure.

## 20. Procedure for Measuring Maximum Throughput Within SLOs

1. **Lock SLOs.** Define goodput, p95/p99, error rates, duration, and correctness.
2. **Select unit of work.** Specify requests, logical transactions, or committed database transactions.
3. **Model workload.** Use representative query mix, transactions, dataset, and parameter distributions.
4. **Choose load model.** Pick open-loop or closed-loop for the question at hand; document how offered load is measured.
5. **Validate generator.** Verify clients are neither bottlenecked nor silently dropping requests.
6. **Run baseline and warm-up.** Confirm correctness, plans, and cache state.
7. **Step load up.** Give each tier sufficient stabilization and measurement windows.
8. **Collect synchronized metrics.** Goodput, latency histograms, errors, pools, query plans, DB waits, CPU, memory, I/O, and replication.
9. **Identify the knee and SLO limit.** Select the highest tier proven to meet every threshold across stable windows.
10. **Repeat and verify variance.** Re-run under identical conditions to rule out flukes.
11. **Test failure/recovery if needed.** Measure behavior under slow shards, replica lag, node restarts, or degraded storage in test environments.
12. **Apply headroom.** Convert measured capacity into safe operational limits.
13. **Archive report.** Record configuration, workload, durations, results, limits, and applicability conditions.

## 21. Example Ramp-Up Plan

Suppose the goal is to benchmark an order-write API with SLOs p95 ≤ 200 ms, p99 ≤ 400 ms, and system error rate ≤ 0.3%. A test schedule could be:

| Phase | Offered Load | Post-Stabilization Window |
| --- | ---: | ---: |
| Baseline | 200/s | 5 minutes |
| Step 1 | 400/s | 5 minutes |
| Step 2 | 600/s | 5 minutes |
| Step 3 | 800/s | 10 minutes |
| Step 4 | 1,000/s | 10 minutes |
| Step 5 | 1,200/s | 10 minutes |
| Step 6 | 1,400/s | 10 minutes |

This is an example only. If p99 breaches thresholds at 1,200/s across consecutive windows, there is no need to push to 1,400/s merely to complete the table. Hold lower load to investigate or transition to a dedicated stress test with safe stop guards.

At every step, verify actual dispatch rate reaches offered rate. If the generator only emits 900/s when targeting 1,000/s, you cannot claim the database handled 1,000/s.

## 22. Example Capacity Report

A report might record:

| Field | Sample Value |
| --- | --- |
| Workload | 60% read, 25% search, 15% write transactions |
| Dataset | 80 million rows, indexes and key distribution close to production |
| Load model | Open-loop, stepped arrival rate |
| Durability | Durable commits, replication matching test configuration |
| SLO | p95 ≤ 150 ms, p99 ≤ 300 ms, errors ≤ 0.5% |
| Highest tier meeting SLO | 1,400 offered transactions/s |
| Goodput at that tier | 1,390 successful transactions/s |
| p95/p99 | 115 ms / 260 ms |
| Error rate | 0.20% |
| Saturation signal | Log I/O latency and connection queues begin climbing on next step |
| Operational headroom | 70% of measured capacity, subject to traffic-profile confirmation |

This figure applies strictly to the documented workload, configuration, and environment. Any change to dataset, indexes, replication, storage tier, or query mix requires re-testing.

## 23. Stop Conditions and Testing Safety

Before running, define stop triggers:

- p95/p99 breach thresholds across a specified number of consecutive windows.
- Error rates or timeouts exceed limits.
- Database connection pools or sessions reach dangerous levels.
- Storage latency, IOPS queues, or log capacity exceed thresholds.
- Unrecoverable growth in replication lag.
- OOMs, restarts, deadlock storms, or data corruption.
- Loss of control over load generators or the test environment.

Never run capacity/stress tests on production without an approved plan, time window, load cap, and kill switch. Use anonymized or synthetic data, and ensure benchmarks never trigger real business side effects like sending payments or emails.

## 24. Common Mistakes

- **Reporting offered load as throughput.** Sent requests do not equate to successful completions.
- **Chasing peak throughput while ignoring latency.** Users suffer unacceptable slowdowns despite high goodput.
- **Relying solely on average latency.** p95/p99 tail latency breaches SLOs well before averages shift.
- **Leaving error rate undefined.** Business rejections and system failures get mixed together.
- **Using closed-loop tests for arrival-rate capacity without noticing load throttling.** Can hide coordinated omission.
- **Underpowered load generators.** Actual offered rate lags behind target while reports cite configured targets.
- **Overly simplistic workloads.** Single primary-key SELECTs do not represent real transaction mixes.
- **Undersized datasets.** Cache and index residency yield overly optimistic results.
- **Measuring for only a few seconds.** Misses checkpoints, cache exhaustion, GC, and growing backlogs.
- **Scaling concurrency without bounds.** Queues and retries rise while goodput stagnates.
- **Averaging p99 across instances.** Produces invalid aggregated quantiles.
- **Skipping query plans and wait events.** Fails to pinpoint what drove saturation.
- **Ignoring retries.** One request can spawn multiple transaction attempts.
- **Publishing capacity without conditions.** Numbers lose validity as soon as workload or config changes.

## 25. Pre-Publication Throughput Checklist

- [ ] Throughput unit and goodput definition are unambiguous.
- [ ] p95/p99 latency and error rate SLOs locked prior to testing.
- [ ] Business rejections separated from system errors.
- [ ] Workload, query mix, and transaction semantics are representative.
- [ ] Dataset, indexes, statistics, and cache state documented.
- [ ] Open-loop/closed-loop load model chosen deliberately.
- [ ] Offered rate, actual dispatch, completed throughput, and dropped requests tracked separately.
- [ ] Coordinated omission and load generator capacity verified.
- [ ] Warm-up, ramp-up, and adequately long measurement windows executed.
- [ ] Latency histograms merged properly across all instances.
- [ ] Pool, application, database, storage, and replication metrics captured.
- [ ] Execution plans and wait events inspected at high load.
- [ ] Retries, timeouts, rollbacks, and correctness factored into outcomes.
- [ ] Saturation knee, stop conditions, and headroom defined.
- [ ] Repeated runs executed and configurations archived for reproducibility.
- [ ] Report explicitly states capacity scope and applicability boundaries.

## Conclusion

Operationally meaningful maximum throughput is the highest goodput that still satisfies latency, error rate, and data correctness targets over a stable load window. Separate offered load from completed transactions, track p95/p99 instead of averages alone, pick open-loop or closed-loop to match the question, and guard against coordinated omission. Workload, dataset, query plans, concurrency, connection pools, durability, and replication must closely mirror the target environment. Step load up, locate the saturation knee via goodput, latency, errors, and queues, and verify root causes through application and database metrics. Measured capacity must always pair with headroom, configuration details, and applicability conditions; never commit to system capacity using an isolated benchmark number divorced from SLOs.
