# Recording Before-and-After Evidence and Rollback Criteria

Database performance optimization can be evaluated reliably only when the operations team records the pre-change state, the post-change state, and the corresponding test conditions. A query running faster in a single trial does not prove the system has improved: load may have dropped, the cache may have warmed up, test data may have differed, or a background task may have finished. Therefore, every adjustment must be paired with a measurement plan, comparable evidence, and pre-defined rollback criteria.

This content belongs to the **Measurement Methods** chapter of the DATABASE_PERFORMANCE module. The module teaches performance optimization grounded in measuring load, execution plans, statistics, and data access mechanisms; accordingly, before/after evidence must reflect response times, throughput, resources, queries, and transaction correctness. The goal is to help teams make data-driven decisions, control risk, and know clearly when to halt or roll back a change.

## 1. Why Must You Record Before-and-After Evidence?

A performance change can affect multiple parts of the system. Creating an index can reduce pages read for one query while increasing write cost and storage usage. Rewriting SQL can speed up execution for one parameter group while slowing down another. Shortening a transaction can reduce lock hold times, yet shifting transaction boundaries improperly can break business atomicity.

Recording before-and-after evidence helps answer critical questions:

- How did the system originally behave under the defined workload and load level?
- What change was made, at what timestamp, and on which application version or configuration?
- By how much did target metrics improve, and are the results repeatable?
- Did secondary metrics such as CPU, memory, I/O, storage size, write latency, lock waits, or error rate degrade?
- Do data outputs and business behavior remain accurate?
- Which conditions require halting rollout or rolling back, and can the team execute that within the allowed timeframe?

Without initial evidence, true improvement cannot be separated from natural variance. Without post-change evidence, effectiveness cannot be proven and side effects cannot be caught. Without rollback criteria, a team may keep rolling out a change while metrics are actively deteriorating.

## 2. Building a Pre-Change Baseline

A baseline is the set of metrics describing the system state prior to applying an adjustment. A baseline must be tied to a specific workload, time interval, application version, and configuration. Never use a single standalone number—such as one query's average duration—to represent overall performance.

### Defining Measurement Scope

Before collecting data, clearly describe:

- Database, instance, or cluster being observed.
- Relevant service, endpoint, transaction, or query fingerprint.
- Measurement environment: test, staging, canary, or production.
- Time range and time zone used in logs, dashboards, and reports.
- Data volume, data distribution, and cache state if known.
- Load level, concurrent sessions, request rate, and read/write ratio.
- Application version, schema, indexes, and database configuration.

The clearer the scope, the easier it is to repeat the measurement. For example, writing "the order query is slow" is insufficient for reproduction; record the fingerprint, database, calling endpoint, time range, execution count, and safely categorized parameter types.

### Choosing Metrics That Reflect Objectives

Which metrics to track depends on the change and service goals. A core metric set may include:

| Group | Common Metrics | Meaning |
| --- | --- | --- |
| User experience | p50, p95, p99, timeouts, error rate | User wait time and stability |
| Volume | QPS/TPS, request count, transaction count, query call count | Workload generated during measurement |
| Query | Total time, per-call time, rows read/returned, logical reads | Query cost and amount of work |
| Plan | Plan ID, operator types, estimated/actual row counts if available | Detects plan changes or bad estimates |
| Resources | CPU, memory, cache hits, IOPS, read/write latency | Identifies resources under pressure |
| Concurrency | Active sessions, lock waits, deadlocks, transaction hold time | Detects contention |
| Storage | Table/index size, temporary data, generated logs | Tracks storage and operational costs |

Not every optimization task requires every metric. When changing an index, monitor read queries, write speed, index size, and I/O. When shortening transactions, measure lock hold times, deadlocks, transaction latency, and business correctness. When tuning a connection pool, monitor pool wait time, active connections, database load, and timeout rate.

### Collecting Long Enough and Representatively

The measurement window must cover the relevant workload. For systems with hourly or daily cycles, measuring over too short a window can miss peak loads or scheduled tasks. Determine duration based on business cycles, required sample counts, and load reproducibility.

Latency percentiles require enough samples to be meaningful. With only a few requests, p99 can nearly equal the maximum value and remain unstable. Record sample counts alongside percentiles—never report p95 or p99 alone. If a source provides only total time and execution count, you can compute the average, but exact percentiles cannot be derived from those two numbers.

## 3. Recording Test Conditions

Two measurements are comparable only when key conditions are equivalent or differences have been recorded and explained. This is the step most often skipped when reports merely state "before: 800 ms, after: 300 ms."

### Variables to Control

| Condition | How to Record or Control |
| --- | --- |
| Data | Table sizes, row counts, value distributions, hot-record ratio, and fresh data |
| Workload | Query set, read/write ratio, frequency, result size, and operation order |
| Concurrency | Client count, worker count, request rate, and connection limits |
| Cache | Warm/cold cache, startup timestamp, or cache refresh events if any |
| Software | Application, driver, ORM, DBMS versions, and patches |
| Configuration | Memory, connection pool, timeouts, database parameters, and storage settings |
| Infrastructure | CPU, memory, storage type, network placement, and background loads |
| Measurement | Tool, version, sampling, sampling interval, and metric calculation method |

It is not always possible to hold every variable strictly identical. If data grows between two measurements, record the growth and use representative workloads or datasets for comparison. If exact conditions cannot be reproduced, explicitly state the limitations and avoid overstating conclusions.

### Controlling Cache State and Run Order

Caching can drastically alter results. The first run may need to read data from storage; subsequent runs may fetch data from memory buffers. Measuring only the first run before a change and the fifth run after a change yields an unfair comparison.

Choose one of two suitable approaches:

- **Warm-cache measurement:** run a fixed warm-up procedure, then sample under identical conditions. Suitable when real workloads normally access data already resident in cache.
- **Cold-cache measurement:** use a test environment and controlled cache clearing or initialization procedures if supported by the DBMS. Do not arbitrarily flush caches in production, as it can trigger I/O spikes and degrade service.

If the goal is evaluating both states, separate results into two distinct metric sets. Repeat multiple rounds and consider alternating run order to mitigate temporal load drift. Explicitly record warm-up steps, stabilization wait time, and repetition counts.

### Keeping Workload and Load Levels Equivalent

Use the exact same query set or load script, the same read/write ratio, and the same parameter distribution. A test running only common queries may fail to reflect rare parameters that trigger large row scans. Include representative parameter groups while keeping sensitive data out of test scripts.

Request rates must suffice to reproduce target load without exceeding environment safety limits. Record client counts, request rates, ramp-up time, steady-state hold duration, and ramp-down time. If the load generator cannot sustain the target rate because the client itself saturates, throughput metrics no longer represent database capacity.

## 4. Planning Evidence for Each Change

Before making an adjustment, write down the hypothesis and how to prove it. A good measurement plan links the change to metrics expected to improve and metrics at risk of degrading.

Example:

| Component | Content |
| --- | --- |
| Problem | Order lookup query reads many rows and p95 climbs as the table grows |
| Hypothesis | An index aligned with filter predicates and sort order will reduce read volume |
| Change | Create a composite index in the test environment |
| Primary metrics | Query p95, logical reads, total fingerprint time |
| Guardrail metrics | Write operation p95, CPU, I/O, index size, error rate |
| Comparison conditions | Identical data, workload, concurrency level, cache state |
| Pass criteria | Primary metrics improve to target and guardrail metrics stay within limits |
| Halt/rollback criteria | Latency or errors exceed thresholds, writes degrade markedly, wrong data, or resource instability |

A hypothesis should be falsifiable. If you predict an index will cut logical reads yet reads stay unchanged, the query might not be using the index or the bottleneck lies elsewhere. If p95 drops while write I/O exceeds thresholds, the change may be unsuitable for the overall workload.

### Capturing Pre-Change Evidence

Before making a change, save:

1. Dashboard snapshots or raw metric data over the measurement window.
2. Fingerprint statistics and execution counts.
3. Execution plans, Plan IDs, and estimated/actual row counts if supported by tools.
4. Relevant schema, index, and configuration state.
5. Load scripts, test data, and categorized parameters.
6. Application version, migration, or commit to be deployed.
7. Measurement start/end timestamps and the person or system executing the change.

Store evidence in a location with appropriate access controls, clear naming, and timestamps. Never include passwords, tokens, or sensitive parameter values in screenshots, logs, or reports.

## 5. Measuring Post-Change and Cross-Checking Results

After making the change, re-run the exact defined measurement script. Keep warm-up duration, repetition counts, steady-load duration, client counts, and metric aggregation identical. Record the new version, configuration, and timestamps so others can reproduce it.

### Comparing Identical Metrics and Scope

A comparison table should present before values, after values, deltas, sample counts, and measurement conditions:

| Metric | Before | After | Interpretation |
| --- | ---: | ---: | --- |
| Target query p95 | 420 ms | 180 ms | 57% reduction in illustrative scenario |
| Average rows read | 8,000 | 900 | Reduced volume of data read |
| QPS at test load | 500 | 500 | Equivalent incoming load level |
| Write operation p95 | 35 ms | 42 ms | Increased write cost requires review |
| Average CPU | 62% | 66% | Slight rise, verify against limits |
| Error rate | 0.1% | 0.1% | Unchanged in measurement sample |

The figures above are illustrative examples only, not real outcomes or universal thresholds. A good report also includes sample counts, measurement window, concurrency level, cache state, and metric sources. If p95 drops while incoming QPS also drops, you cannot yet conclude the change improved performance.

Relative change for a metric can be calculated as:

\[
\text{Percentage change (\%)} =
\frac{\text{After value} - \text{Before value}}
{\text{Before value}} \times 100
\]

For metrics where lower is better, a negative value indicates a reduction. For metrics where higher is better—such as throughput under a fixed load condition—interpretation differs. Always state the desired direction of each metric and avoid presenting percentages without baseline values.

### Reviewing Both Performance and Correctness

Better performance means nothing if business outputs are wrong. After every change, confirm:

- Returned record counts and contents match query conditions.
- Result ordering and pagination rules remain preserved.
- `INSERT`, `UPDATE`, `DELETE`, and data constraints continue functioning properly.
- Transactions preserve atomicity and consistency per business requirements.
- No missing records, duplicates, partial updates, or cross-table desynchronization appear.
- Other read/write flows sharing tables or indexes do not degrade beyond limits.

For schema or data changes, run integrity checks and cross-check counts or checksums appropriately. A faster benchmark query never replaces functional testing and data validation.

### Evaluating Result Stability

A single good run can be luck. Repeat measurements, observe variance, and compare equivalent time windows. When sufficient data exists, use distributions or confidence intervals rather than comparing a single average alone. If background load or infrastructure shifted during measurement, flag affected samples and re-run once conditions stabilize.

When possible, use a control group or canary to compare old and new versions under the same time window and workload. In production, gradually ramping traffic shares helps catch issues before full rollout. Ensure the control group and canary group receive equivalent workloads; if request distributions differ, direct comparisons can mislead.

## 6. Setting Rollback Criteria Before Deployment

A **rollback** is the action of returning a system to a safe operating state prior to a change, or switching to a prepared fallback state to restore service. Rollback criteria must be defined before deployment, be measurable, and be assigned to clear decision owners.

Do not wait until an incident occurs to debate rollback thresholds. While the system is degrading, deciding who makes the call, which commands to run, and which evidence to preserve wastes precious time.

### Classifying Rollback Criteria

Criteria can be grouped into categories:

- **Performance:** p95/p99 exceeds agreed thresholds across multiple consecutive measurement windows; throughput drops at identical load; query time or wait times climb markedly.
- **Reliability:** error rate, timeouts, deadlocks, or retries exceed limits.
- **Resources:** CPU, memory, I/O, log volume, or queues exceed safe operating thresholds.
- **Correctness:** wrong query results, constraint violations, data loss, duplicate data, or inconsistent transaction states.
- **Cross-impact:** other critical endpoints or workloads degrade due to the new change.
- **Operability:** deployment duration exceeds limits, migrations fail to complete, or required metrics become unobservable.

Thresholds must be grounded in SLAs/SLOs, baselines, and system headroom. There is no universal p95, CPU, or I/O threshold applicable to every database. Specify measurement window, minimum sample count, breach duration, and severity level.

### Example Stop Criteria

A deployment plan might set illustrative criteria such as:

| Condition | Action |
| --- | --- |
| Endpoint p95 increases >30% over baseline for 3 consecutive 5-minute windows at equivalent load | Halt canary expansion and investigate |
| Error rate exceeds SLO or data errors appear | Stop immediately and trigger incident response |
| Write operation p95 exceeds guardrail limit for the defined sustained duration | Evaluate rolling back index or configuration change |
| CPU/I/O stays above safe threshold while queues keep growing | Halt rollout, shed load, or roll back per runbook |
| Inconsistent data outcomes | Stop deployment, preserve evidence, and execute data recovery procedure |

Thresholds like 30%, 3 windows, and 5 minutes merely illustrate how to express a measurable condition. Teams must select numbers fitting their system and real operational agreements. Conditions involving data corruption must be treated as critical immediately without waiting through multiple measurement windows.

## 7. Designing Rollback Procedures by Change Type

Rolling back is not always running a reverse command. Some changes revert quickly, whereas structural or data changes may be impossible to undo with a single action.

| Change Type | Preparation Needed | Verification Points |
| --- | --- | --- |
| Database configuration | Save old value, scope, and restore command | Effective time, restart requirement, connection impact |
| SQL or application | Keep prior release artifact, feature flag, or traffic routing back to old version | Schema compatibility and in-flight request state |
| Index creation | Prepare index drop steps aligned with DBMS capabilities and maintenance windows | Impact during drop, locks, space, and execution duration |
| Schema change | Tested forward and backward migrations, or compatible recovery plan | New data may be incompatible with old schema |
| Data migration | Snapshot/backup, reconciliation, migration logs, and recovery procedure | May require backup restore or compensating data scripts |
| Pool or concurrency change | Save old settings and safe bounds for restoration | Open connection state and current load |

Before running migrations, determine compatibility between old application versions and the new schema. Some deployment strategies use an expand/contract pattern: add compatible structures first, deploy application updates, migrate data, and remove old structures only after safety is confirmed. For transformed or deleted data, a schema rollback alone cannot recreate the original data.

### Testing Rollback Readiness Before You Need It

In a test environment, conduct a rehearsal:

1. Record initial state and verify backups or restore points are usable.
2. Apply the change strictly following the runbook.
3. Trigger a simulated stop condition to halt rollout.
4. Execute the rollback procedure.
5. Inspect schema, data, connections, application behavior, and active transactions.
6. Re-measure key metrics to confirm the system returned to a safe state.
7. Record execution duration, any failing steps, and update the runbook.

An untested rollback plan can fail due to missing permissions, version-incompatible commands, prolonged locks, unusable backups, or old application code unable to read new data.

## 8. Rollout Sequence and Checkpoints

For risky changes, roll out in stages:

1. **Preparation:** finalize baseline, measurement plan, pass criteria, stop thresholds, and rollback runbook.
2. **Testing:** validate in an environment with representative data and workload; verify correctness and rollback readiness.
3. **Canary:** apply to a small scope or a controllable slice of traffic.
4. **Observation:** compare canary metrics against baseline or control group over defined windows.
5. **Expansion:** increase traffic share only when performance, reliability, and correctness criteria all pass.
6. **Completion:** archive final evidence, new configuration, results, and deployment decision.

Each stage needs clear stop gates. Without sufficient metrics to evaluate, never treat the absence of visible errors as proof of success. Gather additional observations or hold rollout scope steady until a sound decision can be made.

### General Decision Flow Diagram

~~~mermaid
flowchart TD
    A[Capture baseline and measurement conditions] --> B[Apply change in limited scope]
    B --> C[Collect metrics and verify data]
    C --> D{All criteria met?}
    D -->|Yes| E[Roll out in stages]
    D -->|No| F[Halt rollout]
    F --> G{Rollback condition met?}
    G -->|Yes| H[Execute rollback runbook]
    G -->|No| I[Trigger prepared recovery plan]
    H --> J[Verify state and record evidence]
    I --> J
    E --> K[Run final measurement and archive report]
~~~

This diagram illustrates the general decision flow. In practice, a data error or safety risk may require stopping immediately without waiting for the performance measurement window to finish.

## 9. Before/After Evidence Record Template

Each change should have a concise record sufficient for others to understand and repeat the measurement. You can use the following structure:

~~~text
Change ID:
Business objective:
Performance issue:
Relevant fingerprint / endpoint:
Optimization hypothesis:

Environment and database:
Application / schema version:
Planned change:
Measurement timestamp and timezone:
Workload / concurrency level:
Data size and distribution:
Cache state:
Metric source / tool:

BASELINE
- Sample count:
- p50 / p95 / p99:
- QPS / TPS:
- Total query time:
- CPU / memory / I/O:
- Lock wait / timeouts / errors:
- Execution plan / Plan ID:

AFTER
- Sample count:
- p50 / p95 / p99:
- QPS / TPS:
- Total query time:
- CPU / memory / I/O:
- Lock wait / timeouts / errors:
- Execution plan / Plan ID:
- Correctness verification:

PASS CRITERIA:
STOP / ROLLBACK CRITERIA:
ROLLBACK RUNBOOK:
Rollback drill result:
Decision:
Approver / Reviewer:
Links to dashboards / logs / reports:
~~~

Records can be stored in change management systems or operational documentation repositories. Retain raw data according to retention and access-control policies. When sharing screenshots or logs, strip credentials and sensitive data.

## 10. Practical Example: Evaluating an Index Change

An order-history lookup API exhibits rising p95 latency during peak hours. Statistics show the query fingerprint filtering by customer and status reads many rows. The engineering team hypothesizes that a suitable composite index can reduce the number of rows read.

### Pre-Change

In the test environment, the team records:

- Current application and schema versions.
- Row count of the orders table and status distribution.
- The exact same query set across customer segments with few, average, and many orders.
- Identical client counts and request rates.
- Cache warmed using the same procedure before measuring.
- p50/p95/p99, QPS, logical reads, CPU, I/O, and write latency.
- Current execution plan alongside estimated and actual row counts where available.

Simulated results show query p95 at 420 ms and average logical reads of 8,000 pages or the tool's corresponding read unit. The team also saves write operation p95 to track incremental overhead after adding the index.

### Experiment and Post-Change Measurement

The team creates the index in the test environment, updates or waits for statistics per DBMS mechanics, and inspects the new plan. The same workload is re-run with identical warm-up duration, client count, and measurement duration.

Illustrative results show p95 dropping to 180 ms and reads decreasing, while write operation p95 rises from 35 ms to 42 ms and storage consumption grows. The team additionally checks error rates, CPU, I/O, plans, and data results. If guardrail metrics remain within agreed bounds, the change can advance to canary.

### Rollback Criteria

Before canary rollout, the team prepares:

- Stop thresholds for API p95, write operation p95, and error rate.
- Dashboards tracking both the target query and write operations on the orders table.
- Plans to halt rollout and revert the application to the previous version if applicable.
- An index-drop runbook tailored to the DBMS, including lock and duration assessments.
- Pre-change schema, index, and metric evidence for reference.

If write p95 breaches guardrail thresholds or errors spike during canary, the team halts expansion and evaluates rolling back. If wrong data results are detected, trigger data remediation procedures and preserve evidence; never merely drop the index and consider the incident closed.

This example shows a change passes only when target metrics improve, guardrail metrics stay within limits, and correctness remains intact.

## 11. Common Mistakes

- **Not saving a baseline:** after the change, there is no baseline data for comparison.
- **Comparing two different workloads:** request volume, parameters, data, or concurrency are non-equivalent.
- **Ignoring cache state:** the post-change run benefits from a warm cache and gets mistaken for optimization.
- **Measuring only the target query:** misses impacts on writes, other transactions, and shared services.
- **Looking only at the mean:** p95/p99 or error rates may worsen even when the average drops.
- **Skipping data validation:** fast queries that return wrong results or broken transaction states.
- **Not defining stop thresholds:** the team debates severity while an incident is unfolding.
- **Untested rollback:** a recovery plan exists on paper yet fails to execute within the required time.
- **Assuming every change reverses easily:** data migrations or destructive operations may require backup restores or compensating jobs.
- **Not saving versions and timestamps:** impossible to correlate metrics with specific changes.

To avoid these pitfalls, treat measurement, evidence capture, and rollback preparation as integral parts of the same change workflow. Never treat them as optional afterthoughts once tuning is done.

## 12. Principles to Remember

- Establish a baseline before changing anything and clearly record workload, data, versions, configuration, cache state, and measurement window.
- Compare before/after across identical metrics, scope, and equivalent conditions; document sample counts and measurement limitations.
- Simultaneously monitor latency, throughput, errors, CPU, memory, I/O, lock waits, and relevant guardrail metrics.
- Verify correctness of data, transactions, and application behavior after adjustments.
- Define pass criteria, stop criteria, and rollback criteria prior to deployment.
- Prepare runbooks tailored to each change type; verify schema and data recovery capabilities separately.
- Deploy in stages, use canaries or control groups when appropriate, and expand only with sufficient evidence.
- Archive change records, metrics, execution plans, and decisions for auditability.

Recording before-and-after evidence turns performance optimization into a repeatable and verifiable engineering process. When measurement conditions are controlled, side effects are monitored, and rollback plans are ready, teams can improve database performance with higher confidence and respond swiftly when outcomes fall short of expectations.
