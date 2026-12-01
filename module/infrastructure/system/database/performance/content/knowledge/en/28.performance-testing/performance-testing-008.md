# Comparing Changes Using Identical Datasets and Measurement Conditions

When optimizing a database, a change may make a query faster during an initial test run yet slower under higher load, larger datasets, or a different cache state. If before-and-after benchmarks use two different datasets, machine configurations, concurrency levels, or cache states, you cannot tell whether improvements came from the evaluated change or from altered test conditions. To draw reliable conclusions, keep all relevant factors identical, vary only the factor under test, and repeat measurements often enough to distinguish real effects from natural variance.

In the **Performance Testing** chapter, this lesson covers how to compare changes using identical datasets and measurement conditions. The content aligns with the **DATABASE_PERFORMANCE** module goal: building database performance optimization skills grounded in load measurement, execution plans, statistics, and data access mechanisms. You will learn how to establish baselines, standardize data and workloads, control configuration and cache states, organize run ordering, measure latency/throughput/resources, evaluate variance, and make decisions backed by reproducible results.

A sound benchmark must answer: what was changed, which conditions were held constant, which measurements prove the benefit, whether results repeat reliably, and whether any query or metric regressed.

## Learning Objectives

After this lesson, you will be able to:

- Explain why before/after comparisons require identical datasets and measurement conditions.
- Distinguish experimental variables, control variables, and confounding factors.
- Create reusable data snapshots and ensure representative data distributions.
- Standardize schemas, indexes, statistics, DBMS versions, configurations, and environments.
- Design workloads with consistent query mixes, parameters, concurrency, and durations.
- Distinguish cold cache, warm cache, and steady-state conditions.
- Choose run ordering, warm-up, and repetition counts to reduce drift effects.
- Measure percentile latency, throughput, CPU, memory, I/O, waits, and plans.
- Evaluate variance, confidence, and practical significance of improvements.
- Write benchmark reports containing sufficient detail for others to reproduce.
- Define acceptance criteria, rollback plans, and post-deployment monitoring.

## 1. Why Must Measurement Conditions Stay Identical?

### 1.1. Uncontrolled Comparisons Lead to False Conclusions

Suppose a new index is added. The "before" run executes on a database with a cold cache; the "after" run executes immediately afterward when data already sits in the buffer cache. The latency drop may come from a warm cache rather than the new index.

Another example: version A runs with 10 concurrent clients, while version B runs with 5 clients. If B exhibits lower latency, you cannot conclude the SQL change improved performance because input load differed.

Common confounding factors:

- Data differing in row counts, sizes, distributions, or skew.
- Statistics updated for one run yet stale in the other.
- Differences in indexes, partitions, or schemas.
- Different DBMS versions, parameters, or execution plan caches.
- Different CPU, RAM, storage, network, or machine quotas.
- Differences in hot/cold caches, background checkpoints, backups, or vacuuming.
- Different query parameters and query proportions.
- Different concurrency, connection pools, and test durations.
- Other users or jobs competing for resources during one run.
- Different client load generators or network paths.

When multiple factors shift at once, results cannot isolate which factor drove the difference.

### 1.2. Principle of Deliberately Varying One Factor

When evaluating a change, explicitly identify:

- **Experimental variable:** the factor being changed, such as a new index, SQL rewrite, DOP setting, or batch size.
- **Control variables:** factors that must remain equivalent, such as dataset, query mix, concurrency, DBMS version, and cache condition.
- **Outcome variables:** metrics used to evaluate results, such as p95 latency, transactions/s, CPU time, or logical reads.
- **Confounding factors:** unintended factors that may affect measurements, such as a concurrent checkpoint or storage noisy neighbor.

Changing one factor at a time makes attribution clear. In some cases, multi-factor matrices or factorial designs are needed to detect interactions; when doing so, document the experimental design explicitly and avoid bundling changes without an analysis plan.

### 1.3. Identical Conditions Do Not Mean Everything Must Be Absolutely Identical

When benchmarking a hardware change, hardware resources are the experimental variable and therefore cannot stay constant. In that case, keep dataset, DBMS version, schema, workload, and other factors identical while documenting exactly which hardware changed.

When comparing an SQL change on the same host, keep configuration and topology unchanged. When using the exact same machine is impossible, use equivalent environments, measure each environment's baseline capacity, and acknowledge residual variance.

The goal is to control variables outside the test question—not to construct an artificial environment completely unlike production.

## 2. Defining the Benchmark Question and Hypothesis

### 2.1. Write a Specific Question

Broad questions like "Is the new version faster?" make measurement hard to design. Convert them into testable questions:

- Does the new composite index cut logical reads and p95 latency for tenant/status order lookup queries?
- Does a batch size of 100 raise inserts/s without pushing p99 commit latency or lock waits past thresholds?
- Does replacing iterative JOINs with a set-based query reduce round trips and API p95?
- Does increasing memory grants eliminate hash spills without starving concurrent queries waiting for memory?
- Does an instance with more RAM reduce physical reads and total cost per transaction?

### 2.2. Document Hypothesis and Criteria Before Running

Example:

~~~text
Hypothesis:
Index (tenant_id, status, created_at) will reduce pages read
for queries filtering by tenant, status, and a time range.

Primary metrics:
- p95 latency of the target query fingerprint.
- Logical reads per execution.

Guardrail metrics:
- Insert/update throughput.
- Log bytes and storage write latency.
- Index storage size.
- p99 latency of the mixed OLTP workload.

Acceptance criteria:
- Primary metrics improve beyond the agreed minimum threshold.
- Guardrail metrics stay within SLA limits.
- Results repeat consistently across representative runs.
~~~

Never define criteria after seeing results, as it becomes tempting to cherry-pick favorable metrics while ignoring negative side effects.

### 2.3. Separating Primary Metrics from Guardrail Metrics

A change can optimize one query while hurting overall workload performance. For instance, a new index speeds up reads while increasing INSERT overhead and storage consumption.

Primary metrics measure the direct goal; guardrail metrics catch regressions or trade-offs. For index changes, measure both reads and writes. For raising DOP, measure query duration alongside total CPU and p95 of other concurrent queries.

### 2.4. Defining the Scope of Conclusions

Benchmark results apply strictly to:
- The tested dataset and distributions.
- The query mix and parameters used.
- The concurrency levels and durations executed.
- The recorded DBMS version, configuration, and topology.
- The cache state and background system activity.

Never extrapolate a single-query microbenchmark result into a blanket promise for all of production.

## 3. Preparing an Identical Dataset

### 3.1. Use Snapshots or Consistent Copies

Take a snapshot or clone from a single initial data state. Provision environments A and B from that snapshot for comparison. When physical cloning is unavailable, use a reproducible restore/reload procedure and verify matching row counts and checksums.

Record:
- Snapshot timestamp.
- Schema version.
- Row counts per table and partition.
- Data and index sizes.
- Distributions of key values.
- NULL, duplicate, and skew rates.
- Data generation method and random seed if applicable.
- Cleanup/reset steps between runs.

If A runs first and mutates data, B must never run against data unintentionally altered by A.

### 3.2. Dataset Size Must Be Representative

A dataset that is too small fits entirely in RAM, failing to reflect production. One that is too large may exceed test environment capacity and trigger bottlenecks absent in the target system.

Size data according to:
- Total row counts and table/index sizes.
- Hot working set and access ratios.
- Distributions across tenants, statuses, time, or keys.
- Insert/update/delete ratios.
- Shares of frequent and rare values.
- Duplicate rates and inter-table relationships.
- Ratio of recent data to historical data.

### 3.3. Preserve Distributions, Not Just Row Counts

Two tables with one million rows each can perform vastly differently if their distributions differ. For instance, one tenant holds 50% of data in set A yet only 2% in set B. Tenant predicates have different selectivity, leading the optimizer to choose different plans.

Compare histograms or key distribution stats such as:
- NDV and NULL ratios.
- Top values / MCVs.
- Distribution across time ranges.
- Data shares by tenant or category.
- Correlations among predicate columns.
- Hot-key ratios.

If the workload depends on specific parameters, freeze and record the exact parameter list used for both A and B.

### 3.4. Read Data and Write Data

For read benchmarks, a fixed snapshot ensures every run reads identical data. For write benchmarks, define initial state and reset procedures:

- Start every run from the same clean snapshot.
- Use disjoint key ranges with equivalent distributions.
- Rebuild the database after each round if write workloads cannot be cleanly reverted.
- Use transaction rollbacks only when rollback mechanics do not distort the characteristics being measured.
- Verify row counts and business invariants after every round.

Never run two write versions sequentially against the same database where the second version inherits data mutated by the first.

### 3.5. Verifying Data Correctness

Before benchmarking, verify:
- Row counts and partition counts.
- Primary/foreign keys and constraints.
- Sums or checksums across relevant datasets.
- Distributions of key columns.
- Absence of leftover test data or open transactions.
- Schema and indexes match the test version.

If a change alters query outputs, resolve correctness before comparing speed.

## 4. Standardizing Schema, Indexes, and Statistics

### 4.1. Schemas Must Be Equivalent

Both environments need identical:
- Table definitions and data types.
- Constraints, triggers, and generated columns.
- Partitioning strategies.
- Collations and encodings where they affect comparisons.
- Isolation levels and transaction semantics.
- Required stored procedures, functions, and extensions.

If schema is the experimental variable, document the exact difference and keep everything else identical.

### 4.2. Indexes Must Be Fully Documented

Indexes impact both execution plans and write costs. Record:
- Index names, key column ordering, and included columns.
- Unique, partial/filtered, or expression indexes.
- Index sizes and page counts.
- Fill factors or storage parameters if any.
- Partitioned/local/global index properties.
- Valid/usable states.
- Creation and rebuild timestamps.

When testing a new index, A lacks that index and B has it per the hypothesis. Never let B accidentally carry extra indexes or leave A with stale indexes.

### 4.3. Statistics and Plan Cache

Statistics must be in a controlled state. Choose one approach:

- Gather equivalent statistics on both environments after loading data.
- Clone the exact same statistics snapshot if isolating another variable.
- Deliberately vary statistics only when statistics freshness itself is the experimental variable.

Record last analyzed/updated timestamps, sampling settings, histograms, and key metadata. Never let A run with fresh statistics while B runs with stale ones unintentionally.

Plan caches matter too. Decide whether to benchmark cold plans or warm plans. Flushing the plan cache on one candidate and not the other invalidates the comparison. Only clear caches in controlled test environments and record every flush.

### 4.4. Comparing Execution Plans

Capture actual plans or relevant plan details for both versions:
- Access paths.
- Join orders and join algorithms.
- Estimated rows and actual rows.
- Loops and rows per loop.
- Sort/hash operators.
- Memory grants and spills.
- Parallel workers / DOP.
- Logical/physical reads.
- Waits or operator timings if available.

A different plan is not automatically wrong. Determine whether the plan difference is the intended effect of the change or an artifact of mismatched test conditions.

## 5. Standardizing the Execution Environment

### 5.1. Hardware and Resource Quotas

Record:
- CPU model, cores, sockets, NUMA layout, and CPU quotas.
- RAM, memory limits, and swap policies.
- Storage type, volumes, IOPS/throughput limits, and latency.
- Network topology, RTT, and bandwidth.
- VM/container resource caps.
- Cloud instance class and burst credits if applicable.
- OS, filesystem, and kernel versions.

If A and B run on separate hosts, verify actual capacity on each host. Two identically labeled instances do not always perform identically due to noisy neighbors, quotas, or underlying platform differences.

### 5.2. DBMS Version and Configuration

Record DBMS product/version/build, compatibility level, extensions/plugins, and relevant settings:
- Memory/buffer settings.
- Parallelism / DOP.
- Connection limits.
- Durability, fsync, and log flush settings.
- Checkpoint and background maintenance parameters.
- Isolation levels.
- Optimizer settings.
- Query cache / plan cache if applicable.
- Compression, encryption, and replication modes.

Do not relax durability or isolation just to make benchmarks faster unless that is an approved experimental variable. Comparisons are only meaningful when semantics match.

### 5.3. Background Activity

Background tasks can introduce variance:
- Checkpoints and log archiving.
- Autovacuum, purge, or statistics updates.
- Backups, snapshots, and replication.
- Index maintenance.
- ETL or batch jobs.
- Monitoring agents and antivirus/endpoint scans.
- Other workloads sharing storage or network.

Unrelated tasks can be paused in dedicated benchmark environments. If they are part of normal production workloads, run an additional scenario with them active to measure realistic impact.

### 5.4. Clients and Load Generators

The load generator itself can become a bottleneck. Record:
- Load generator CPU and memory.
- Virtual users / clients.
- Driver versions and connection pools.
- Network path to the DBMS.
- Client-side processing/serialization time.
- Thread pools and file/socket limits.
- Request distribution and think time.

If the load generator hits 100% CPU or network saturation, the DBMS is not being tested at real capacity.

## 6. Standardizing Workloads and Parameters

### 6.1. Query Mix

Build a representative workload instead of running one SQL query. For instance, a retail system might have:
- 50% point lookups.
- 25% list/range queries.
- 15% insert/update transactions.
- 10% summary reports.

These ratios are illustrative only; derive them from production traces, query statistics, or business requirements. Document weights and request generation so A and B receive identical workloads.

### 6.2. Query Fingerprints and Parameter Sets

The same SQL statement can have vastly different costs for common versus rare parameters. Build a fixed, representative parameter set covering:
- Large tenants and small tenants.
- Common statuses and rare statuses.
- Short time ranges and long time ranges.
- Keys with many child rows and few child rows.
- Valid NULLs or boundary values.

Never pick only parameters favoring the new candidate. Record seeds or parameter lists for reuse.

### 6.3. Identical Transaction Boundaries

If A commits row by row while B batches 100 rows, batching itself is the experimental variable. If comparing two SELECT rewrites, transaction boundaries must stay identical.

Specify:
- Statements per transaction.
- Commit/rollback counts.
- Isolation levels.
- Retry policies.
- Autocommit behavior.
- Connection reuse.
- Operation ordering.

### 6.4. Identical Concurrency and Arrival Patterns

Identical client counts do not guarantee equal load if submission rates differ. Specify:
- Closed-loop: clients send the next request after the previous completes.
- Open-loop: requests fire at a target rate independent of completion speed.
- Client/virtual user counts.
- Arrival rate or think time.
- Ramp-up and ramp-down.
- Steady-state hold duration.

Closed-loop tests can hide rising latency because slowed clients throttle themselves. Open-loop better models fixed arrival rates, though queues and overload must be controlled. Pick the model matching production behavior and use the exact same model for A and B.

### 6.5. Equal Duration or Equal Work

Two common patterns:
- **Fixed duration:** run for an equal time window and measure completed work.
- **Fixed workload:** process an equal number of requests/transactions and measure elapsed time.

Fixed duration works well for comparing throughput at steady load; fixed workload works well for comparing total time and resources for identical work. State your choice explicitly and avoid cutting one candidate short before reaching comparable states.

## 7. Caches, Warm-Up, and Steady State

### 7.1. Cold Cache and Warm Cache Are Distinct Scenarios

Cold cache simulates initial access when data is not yet in buffer cache or OS cache. Warm cache simulates repeated workloads once the working set is loaded. Both scenarios answer different questions.

Never compare A on a cold cache against B on a warm cache. If both matter, run two independent test suites and document conditions for each.

### 7.2. Warm-Up Before Recording

Before measuring steady state:
1. Start the DBMS and load generator.
2. Initialize connection pools per configuration.
3. Run a warm-up workload matching the measurement workload.
4. Wait for caches, plan caches, and background activity to stabilize against chosen criteria.
5. Begin recording metrics once warm-up ends.

Warm-up does not mean waiting until latency hits its absolute minimum. Define stability criteria—for example, throughput, cache hits, and CPU showing no strong upward or downward trend over an observation window.

### 7.3. Controlling Plan Caches

Plan caches make initial parse/compile times differ from subsequent runs. When benchmarking production steady state, warm the plan cache on both A and B. When evaluating compile latency, test cold compile separately without mixing it into steady-state execution metrics.

For parameter-sensitive plans, execute parameters in identical order or use balanced ordering. Parameter order can influence which plan gets compiled and cached first.

### 7.4. Do Not Clear OS Caches Arbitrarily

Flushing OS caches or DB buffer caches impacts the entire host and does not accurately mirror production. Perform cache flushes only in dedicated test environments with explicit authorization and procedures. If reproducible cold caches cannot be achieved, document the limitation rather than claiming cold-cache results.

### 7.5. Background Cycles

Checkpoints, autovacuum, purges, backups, and log rotations occur periodically. A 2-minute run may skip a contention-inducing cycle; a 30-minute run may span multiple cycles.

Pick durations long enough to capture relevant background cycles, or run a dedicated maintenance-included scenario. Keep schedules and conditions identical for A and B.

## 8. Reproducible A/B Benchmarking Workflow

### Step 1: Define Objectives and Criteria

Document hypothesis, primary metrics, guardrail metrics, acceptance thresholds, and stop conditions prior to execution.

### Step 2: Capture Baseline

Record:
- Dataset snapshot/version.
- Schema and index definitions.
- Statistics metadata.
- DBMS/OS/configuration settings.
- Topology and resource limits.
- Workload scripts, query mix, and parameters.
- Cache/plan state.
- Timestamps, operator, and tool versions.

### Step 3: Prepare A and B

A is baseline; B is candidate. Provision both from the same snapshot or equivalent reset workflow. Apply only the evaluated change to B. Verify data and schema before starting.

### Step 4: Verify Correctness

Run verification queries and business invariant checks. For SQL changes, compare result sets; for write changes, compare row counts, totals, uniqueness, and constraints. Never benchmark a candidate producing incorrect results.

### Step 5: Warm-Up Under Identical Rules

Run identical warm-up workloads and cache conditions. If cold-cache testing is required, run separately using identical reset steps.

### Step 6: Run a Pilot

Run a short trial to catch script bugs, load generator bottlenecks, parameter mismatches, or resource limits. Do not treat an under-length pilot as main results.

### Step 7: Execute Repeated Measurement Rounds

Repeat multiple rounds. Where possible, alternate A/B order to balance drift effects, for example:

~~~text
Round 1: A -> B
Round 2: B -> A
Round 3: A -> B
Round 4: B -> A
~~~

If both environments run concurrently, verify they do not compete for shared storage, CPU, network, or cloud quotas. If run sequentially, watch for drift in CPU thermals, caches, and background tasks.

### Step 8: Collect Synchronized Metrics

Gather application, DBMS, OS, and storage metrics across the exact same window. Synchronize clocks or use monotonic timestamps to align traces. Record start/end times, warm-up intervals, test durations, and completed request counts.

### Step 9: Analyze Results and Variance

Compute medians, percentiles, throughput, and variance per round. Investigate outliers and root causes; never discard bad runs simply because they look unattractive. Exclude points only under pre-defined exclusion rules backed by evidence of out-of-scope incidents.

### Step 10: Check Regressions and Decide

Inspect other queries, write costs, memory, storage, logs, error rates, and correctness. Accept the change only when primary metrics hit targets and guardrail metrics stay within agreed bounds.

## 9. Metrics to Compare

### 9.1. Latency

Measure p50, p90, p95, p99, and max where appropriate. Means hide tail latency. For APIs or OLTP, p95/p99 are critical because a small slow tail drives user pain and timeouts.

Define clearly where latency begins and ends:
- End-to-end API.
- Pool acquisition.
- DB statement.
- Commit acknowledgment.
- Time to first row.
- Fetch complete.

Never compare DB execution p95 against end-to-end API p95.

### 9.2. Throughput

Measure:
- Queries/s.
- Transactions/s.
- Commits/s.
- Rows/s or bytes/s where appropriate.
- Successful requests/s.
- Error/timeout/retry rates.

Throughput is meaningful only when comparing identical units of work and accounting for failed or retried requests. A candidate with high error rates cannot claim higher throughput just by counting attempts.

### 9.3. CPU and Memory

Monitor:
- CPU utilization and CPU time.
- Runnable queues / context switching.
- Memory working set and buffer cache.
- Memory grants / usage.
- Cache evictions.
- Spills and temporary memory.
- GC or client memory when benchmarking via applications.

A query that finishes faster while multiplying CPU usage severalfold can reduce overall system capacity under high concurrency.

### 9.4. I/O and Logging

Monitor:
- Logical reads / buffer gets.
- Physical reads and bytes read.
- Data writes and bytes written.
- IOPS, throughput, and latency per volume.
- Queue depth.
- WAL/redo/log bytes.
- Log flush counts and latency.
- Checkpoint activity and temp I/O.

For index changes, compare both read savings and write amplification. For commit/batch changes, inspect log bytes and commit latency.

### 9.5. Waits and Concurrency

Track lock waits, latch/mutex waits, memory grant waits, worker waits, I/O waits, log flush waits, and network waits depending on DBMS.

Analyze wait times alongside active sessions and throughput. Total wait time may climb simply because session counts increased; normalize per transaction or per query execution when appropriate.

### 9.6. Plans and Correctness

Save actual execution plans, estimated/actual rows, join orders, index accesses, DOP, memory grants, spills, and returned row counts. Verify accurate outputs, transaction atomicity, constraints, and isolation semantics.

Different plans are not automatically regressions. Judge by runtime and resource usage across the full workload.

## 10. Variance and Confidence Analysis

### 10.1. Multiple Repetitions

A single run can be skewed by background tasks, network jitter, or cache state. Repeat across multiple rounds to confirm stability.

Repetition counts depend on variance and test cost. If observed differences are smaller than natural noise, add more runs or tighten environmental controls before concluding.

### 10.2. Medians and Percentiles

Medians are less sensitive to outliers than means. Percentiles capture tail latency. Store distributions or histograms rather than a single average.

Compute throughput across steady measurement windows. Exclude warm-up from steady-state throughput when measuring steady state.

### 10.3. Confidence Intervals and Bootstrapping

With sufficient independent samples or runs, estimate confidence intervals for differences in medians/means or percentiles. Bootstrapping resamples observed data to estimate uncertainty, provided resampling respects the right unit of independence.

Requests within a single load run are often correlated; treating millions of consecutive requests as millions of independent samples yields overly narrow confidence intervals. Analyze per run/block or use statistical methods suited to dependent data.

### 10.4. Relative Improvement

For latency, percentage reduction is computed as:

~~~text
Improvement (%) = (Latency_before - Latency_after)
                  / Latency_before * 100
~~~

For throughput:

~~~text
Gain (%) = (Throughput_after - Throughput_before)
           / Throughput_before * 100
~~~

For example, p95 latency dropping from 200 ms to 160 ms is a 20% reduction. Still verify that p99, error rates, CPU, and throughput stay within bounds.

Never report percentages alone. Include absolute values, sample counts, durations, and variance.

### 10.5. Statistical Significance vs. Practical Significance

A tiny difference may be statistically significant yet too small to justify deployment. Conversely, a large apparent improvement across too few samples may be unreliable.

Evaluate all of:
- Absolute and relative magnitude of change.
- Confidence intervals or run-to-run variance.
- SLA and business impact.
- Operational and maintenance cost.
- Trade-offs on other queries and write workloads.

### 10.6. Outliers

Never delete outliers solely because latency is high. Investigate root causes such as checkpoints, failovers, GC pauses, network retransmissions, backups, or noisy neighbors. If outliers stem from normal production operations, include them in the appropriate workload scenario.

If an out-of-scope test incident occurs, log timestamp, evidence, and exclusion rules prior to analysis.

## 11. Example: Comparing a New Index on Identical Data

Consider a query searching orders by tenant, status, and time range:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND created_at >= :from_time
ORDER BY created_at DESC
LIMIT 100;
~~~

Hypothesis: a composite index reduces pages read and avoids large sorts. Compare:

- **A:** current schema and indexes.
- **B:** identical schema and data, adding the composite index.
- Identical DBMS version, CPU/RAM/storage, connection pools, and durability.
- Identical data snapshot and equivalent statistics.
- Identical query parameters covering large/small tenants, common/rare statuses, and short/long time windows.
- Identical concurrency and request arrival patterns.
- Identical cache conditions and warm-up.
- Identical duration, run counts, and metric collection.

Illustrative result table:

| Metric | A: baseline | B: candidate | Assessment |
|---|---:|---:|---|
| p50 latency | 42 ms | 30 ms | Decreased |
| p95 latency | 110 ms | 68 ms | Decreased |
| p99 latency | 240 ms | 150 ms | Decreased |
| Logical reads/query | 820 | 145 | Decreased |
| CPU/query | 3.8 ms | 2.9 ms | Decreased |
| Insert throughput | 12,000/s | 10,900/s | Decreased |
| Index storage | 0 | 1.8 GB | Increased |

Numbers above only illustrate presentation format, not real benchmarks or default targets. The candidate speeds up read queries while slowing INSERTs and consuming storage. The decision depends on read/write ratio, SLAs, storage budgets, and aggregate throughput.

After running, save actual plans for A and B. If B uses the new index yet p95 fails to improve, check selectivity, key column ordering, sorting, parameter distributions, and caching. If logical reads drop while latency stays flat, bottlenecks may reside in network, locks, other CPU work, or client processing.

## 12. Example: Comparing Batch Size Changes

Suppose a system ingests `order_items`. Compare batch sizes 1, 50, 100, and 500.

Hold constant:
- Identical input row counts and key ordering.
- Identical schema, indexes, constraints, and triggers.
- Identical transaction semantics if comparing batching mechanisms.
- Identical concurrency, connection pool, and storage.
- Identical log durability and replication settings.
- Identical database reset procedure between runs.

Measure:
- Rows/s and transactions/s.
- p50/p95/p99 transaction latency.
- Commit latency.
- Log bytes/row.
- Lock waits and deadlocks.
- Memory/packet sizes.
- Rollback durations and error rates.

Large batches cut round trips and commits while raising lock durations, log bursts, and rollback costs. Pick batch size based on total workload and SLAs rather than peak raw import speed alone.

## 13. Comparisons by Type of Change

| Change Type | Conditions to Hold Constant | Primary Metrics | Guardrail Metrics |
|---|---|---|---|
| SQL rewrite | Data, parameters, plan/cache policy, concurrency | Latency, reads, CPU | Correctness, locks, memory |
| Add/drop index | Snapshot, query mix, statistics, DBMS config | Read latency/reads | Write throughput, logs, storage |
| Statistics update | Data, schema, workload, cache policy | Estimate accuracy, plans, latency | Recompiles, maintenance I/O |
| Increase DOP | CPU quota, workload, query mix, concurrency | Query duration, throughput | CPU, workers, memory, temp I/O |
| Increase memory | Workload, concurrency, DBMS config | Cache reads, spills, latency | OS memory, grant waits, swap |
| Change storage | Data, DBMS, workload, durability | I/O latency/throughput | Cost, flush semantics, capacity |
| Connection pool change | Arrival rate, DB capacity, network | Pool waits, API latency | DB sessions, CPU, lock waits |
| Batch size change | Input rows, transaction semantics, durability | Rows/s, round trips | Commit p99, logs, rollbacks |

This table aids measurement preparation; every change still requires a clear hypothesis and test design.

## 14. Reproducible Benchmark Report

A minimal report should include:

### 14.1. Test Metadata

- Test ID and date/time.
- Operator.
- Objective and hypothesis.
- Application, DBMS, and driver versions.
- A/B configurations and the changed variable.

### 14.2. Data and Environment

- Snapshot/dataset identifier.
- Row counts, sizes, and distributions.
- Schema/index/statistics state.
- CPU, RAM, storage, network, and quotas.
- DBMS settings, durability, and isolation.
- Background tasks and cache conditions.

### 14.3. Workload

- Query fingerprints and query mix shares.
- Parameter set / seed.
- Concurrency and arrival patterns.
- Connection pool and transaction boundaries.
- Warm-up, duration, and repetition counts.
- Write-data reset procedure.

### 14.4. Results

- p50/p95/p99 latency.
- Throughput and successful request rates.
- CPU, memory, I/O, logs, and waits.
- Actual plans and estimated/actual rows.
- Errors, timeouts, retries, and correctness.
- Per-round values, medians, and variance.

### 14.5. Conclusions and Limitations

- Whether primary metrics passed or failed.
- Whether guardrail metrics regressed.
- Whether results repeated reliably.
- Evidence-backed root-cause explanation.
- Workload scope eligible for extrapolation.
- Conditions not yet tested.
- Decision to deploy, iterate further, or roll back.

Store scripts, configuration snapshots, and raw results in your team's test management repository for reproducibility. Never place sensitive data or credentials in benchmark artifacts.

## 15. Stop, Acceptance, and Rollback Criteria

### 15.1. Test Stop Criteria

Abort the test if:
- Error rates exceed safe thresholds.
- The database or load generator shows instability.
- Disk/temp/logs approach capacity.
- p99 breaches limits impacting shared environments.
- Deadlocks, data corruption, or wrong results appear.
- Test load spills over onto unauthorized systems.

Specific thresholds must match the environment and SLAs.

### 15.2. Acceptance Criteria

Accept a candidate when:
- Primary metrics improve meaningfully.
- Results repeat reliably across rounds.
- Guardrail metrics stay within bounds.
- Correctness and transaction semantics hold.
- No severe regressions occur in other query mixes.
- Resource and operational costs remain reasonable.

### 15.3. Rollback

Prepare a path back to baseline:
- Save pre-change DDL and configuration.
- Maintain valid snapshots or backups.
- Define exact steps to drop/revert indexes or configs.
- Understand rollback impacts on locks, downtime, and replication.
- Verify data integrity after rollback.
- Establish metric-driven rollback triggers.

For schema or data changes that cannot be trivially reversed, design backward-compatible migrations and dedicated recovery plans.

## 16. Common Mistakes

**Running each version only once.** A single measurement can be skewed by caches, checkpoints, or network jitter.

**Using different datasets.** Identical row counts with differing skew, working sets, or data relationships produce different plans and latencies.

**Not controlling statistics.** The optimizer may switch plans due to statistics freshness rather than the evaluated change.

**Benchmarking only a single query.** An index or DOP setting helping one query can slow mixed workloads.

**Comparing cold cache against warm cache.** Differences cannot be attributed to the change.

**Reporting only mean latency.** Tail latency and error rates can degrade even when means improve.

**Looking solely at throughput.** Throughput can rise from retries or ignored errors; count successful work and verify correctness.

**Changing multiple factors simultaneously.** Makes it impossible to tell which change drove gains or regressions.

**Arbitrarily deleting outliers.** May erase the exact production incidents you need to catch.

**Running with a saturated load generator.** Results measure the generator instead of the DBMS.

**Failing to archive scripts and conditions.** Prevents reproducing or explaining benchmarks later.

**Accepting a change solely because the execution plan looks nicer.** Plans explain execution strategy; runtime and workload metrics decide true effectiveness.

## 17. Checklist for Comparing Changes with Identical Data and Conditions

- [ ] Written down test question, hypothesis, and experimental variable?
- [ ] Defined primary metrics, guardrail metrics, and acceptance criteria before running?
- [ ] Do A and B use the same snapshot or equivalent data reset procedure?
- [ ] Verified row counts, data sizes, skew, NULLs, and parameter distributions?
- [ ] Do schemas, constraints, indexes, and partitions match the test design?
- [ ] Are statistics and plan caches controlled?
- [ ] Are DBMS version, configuration, durability, and isolation equivalent?
- [ ] Are host CPU/RAM/storage/network/quotas recorded?
- [ ] Are background tasks and competing workloads controlled or logged?
- [ ] Are query mix, parameters, transaction boundaries, and concurrency identical?
- [ ] Does the load generator have adequate capacity?
- [ ] Do cold/warm cache states and warm-up follow identical rules?
- [ ] Are duration, repetition counts, and A/B run order set in advance?
- [ ] Measured p50/p95/p99, throughput, errors, and successful work?
- [ ] Captured CPU, memory, I/O, logs, waits, and actual plans?
- [ ] Evaluated variance, outliers, and appropriate confidence intervals?
- [ ] Verified correctness and checked regressions on other workloads?
- [ ] Archived scripts, configs, raw results, and rollback plans?

## Conclusion

Performance change comparisons are trustworthy only when A and B perform identical work on equivalent data and conditions. Control snapshots, data distributions, schemas, indexes, statistics, DBMS configurations, hardware, caches, query mixes, parameters, concurrency, and durations. When one factor is the experimental variable, document it clearly and hold everything else as steady as possible.

Define hypotheses and criteria before execution, warm up consistently, repeat measurements in balanced order, and collect percentile latencies, throughput, resources, waits, and actual plans. Evaluate primary metrics alongside guardrail metrics, correctness, and variance. Reports must archive data, scripts, configurations, and conclusion boundaries so others can reproduce them. This ensures optimization decisions rest on real evidence about the tested change rather than random environmental noise.
