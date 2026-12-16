# Varying One Factor Before Testing Complex Interactions

## Lesson Objectives

In reliability testing, a system can be affected simultaneously by network latency, high load, dependency errors, resource limits, and retry policies. Changing all factors in a single run makes it hard for the team to determine which factor caused the observed outcome. The right approach is to start with controlled experiments: change one primary factor, hold remaining conditions steady, measure the response, and repeat to confirm.

Once the individual impact of each factor is understood, the team can design combined experiments to test interactions among them. This lesson guides you through designing both stages for fault injection and reliability testing.

After this lesson, you will be able to:

- Identify experimental factors, variation levels, response variables, and conditions to hold constant.
- Design one-factor-at-a-time (OFAT) tests to isolate individual effects.
- Establish baselines, controls, repetition counts, and run ordering to minimize false conclusions.
- Recognize the limitations of OFAT and why factorial experiments are needed to measure interactions.
- Build a test matrix progressing from single faults to controlled fault combinations.
- Evaluate outcomes using SLIs/SLOs, latency, throughput, saturation, data correctness, and recovery evidence.

## 1. Why Vary One Factor at a Time First?

An experiment must answer: which change produced the observed difference? If you simultaneously increase dependency latency, reduce worker count, and raise request rate, and the system times out, you cannot tell whether the primary cause was the slow dependency, insufficient workers, or overload. Factors can also amplify each other, making results even harder to interpret.

Varying one factor at a time helps:

- Establish the baseline and isolated impact of each fault type.
- Estimate degradation onset thresholds, such as the latency level where p99 breaches SLO.
- Verify a specific protection mechanism such as timeouts, circuit breakers, or bulkheads.
- Detect issues in the measurement process itself before constructing complex scenarios.
- Create reference data for comparison when combining multiple factors.

For example, the team wants to test Order Service when Inventory Service is slow and the network has packet loss. Injecting both faults simultaneously from the start makes it unclear whether timeouts increase due to latency, packet loss, or their combined amplification. Measuring latency alone and packet loss alone first prepares the team to test the combined case.

## 2. Identifying Factors and Measured Variables

Before execution, describe the experiment using explicit variables. Avoid vague terms like "high load," "bad network," or "slow service" without measurement units.

### 2.1. Independent Factors

An independent factor is a parameter the team actively varies to examine its effect. Examples in reliability testing include:

- Added dependency latency: 0, 100, 300, or 800 ms.
- Request failure rate: 0%, 1%, 5%, or 10%.
- Packet loss: 0%, 0.1%, or 1%.
- Input load: 100, 200, or 400 requests/second.
- Worker count: 8, 4, or 2.
- Fault duration: 30 seconds, 2 minutes, or 10 minutes.
- Active replica count: 4, 3, or 2.

A factor can have multiple *levels*. During the single-effect discovery phase, vary the levels of only one primary factor per comparison; hold other factors at chosen fixed levels.

### 2.2. Response Variables

Response variables are the outcomes measured to evaluate the system. Do not rely on a single metric when risks span multiple dimensions.

| Group | Example Response Variables | Question |
|---|---|---|
| Availability | Valid request success ratio, unavailable duration | Can the function still serve traffic? |
| Latency | p50, p95, p99, and end-to-end duration | How long must users wait? |
| Throughput | Completed operations per second | At what rate does the system finish work? |
| Saturation | Worker/connection pools, CPU, memory, queue depth | Are resources approaching limits? |
| Dependency | Timeouts, retry rate, circuit breaker state | Is the fault isolated or spilling over to callers? |
| Data correctness | Missing/duplicate records, idempotency errors, invalid states | Are transactions still accurate? |
| Recovery | Recovery time, backlog drain, RTO/RPO | Does the system stabilize and recover data properly? |

### 2.3. Control Variables and Nuisance Factors

Control variables are conditions held fixed across runs so comparisons stay meaningful. Examples:

- Application version, configuration, schema, and test data.
- Request types and request mix proportions in the workload.
- Request rate, concurrency, and background load duration.
- Data size, warm/cold cache state, and initial connection state.
- Environment resource allocations, replica count, and deployment placement.
- Measurement windows, sampling methods, and telemetry sources.

A *nuisance factor* is variability outside the test objective that can still alter results, such as background tasks, concurrent backups, noisy neighbors, autoscaling, cache expirations, or external teams' traffic.

Not every factor can be fixed completely. Document nuisance factors, keep conditions identical across runs wherever possible, and consider repetition or *blocking* to reduce their influence.

## 3. Establishing Baselines and Controls

A baseline is the measurement under reference conditions without the fault under study. A control is the run or group of runs using standard conditions for comparison against modified groups.

### 3.1. Baselines Must Be Representative and Stable

Before introducing faults:

1. Confirm the environment matches the target version and configuration.
2. Load test data and prepare cache state as planned.
3. Execute a workload representative of the business journey.
4. Wait for the system to stabilize through the planned warm-up interval.
5. Collect availability, latency, throughput, resources, and queues.
6. Verify test transactions succeed accurately and data reconciles.

Never use a baseline with heavily fluctuating load or latency as a reference point. If the baseline is unstable, identify the cause or mark the run invalid before proceeding.

### 3.2. Recording Control Conditions

The control must match the treatment run in environment, workload, duration, data, and measurement; the main difference is the fault factor under study. If workloads differ materially between two runs, outcome differences may stem from load rather than the fault.

### 3.3. Defining Measurement Intervals

Clearly separate phases:

- **Warm-up:** the system reaches steady operating state.
- **Baseline window:** pre-fault reference measurement.
- **Fault window:** test factor is introduced and impact is measured.
- **Recovery window:** fault is removed, recovery and backlog drain are monitored.

Record timestamps for each milestone. Do not average all four phases into a single figure, as doing so hides degradation onset and recovery duration.

## 4. Designing One-Factor-at-a-Time (OFAT) Experiments

OFAT (*One Factor At a Time*) is an approach where the team varies one factor while holding all other factors fixed. It is a straightforward way to explore individual effects and identify appropriate test levels before studying interactions.

### 4.1. OFAT Workflow

1. Write a hypothesis and identify the function to protect.
2. Select one primary factor along with measurement units and test levels.
3. Define response variables, control conditions, and baseline.
4. Execute a fault-free control run.
5. Vary the selected factor at a low level while keeping other factors fixed.
6. Collect metrics across the fault and recovery windows.
7. Restore the environment to the reference state and verify no carryover remains from the previous run.
8. Repeat the test and increase levels while remaining within safety limits.
9. Compare against the baseline, noting the degradation onset threshold and uncertainty.

### 4.2. Example: Varying Only Dependency Latency

Suppose Order Service calls Inventory Service synchronously. The team wants to know how Inventory latency affects Order Service.

| Run | Added Latency | Request Rate | Packet Loss | Workers | Purpose |
|---|---:|---:|---:|---:|---|
| C0 | 0 ms | 200 req/s | 0% | 8 | Baseline/control |
| L1 | 100 ms | 200 req/s | 0% | 8 | Mild impact |
| L2 | 300 ms | 200 req/s | 0% | 8 | Moderate impact |
| L3 | 800 ms | 200 req/s | 0% | 8 | High impact within limits |

Here, only added latency changes; request rate, packet loss, and worker count remain unchanged. The team tracks p95/p99, timeout rate, retry rate, throughput, pool utilization, and duplicate operations.

If p99 exceeds SLO at L2, stop escalating levels and investigate. There is no need to continue to L3 just to fill out the table once a stop threshold is hit. After each run, remove the fault, wait for stabilization, and reconcile transactions before starting the next level.

### 4.3. Example: Testing Packet Loss Separately

After finishing the latency series, create a separate series to explore packet loss. Set added latency back to 0 ms and keep load, workers, versions, and workload identical to baseline. Vary only packet loss across pre-defined levels.

Monitor retries, TCP reconnects, timeouts, p95/p99, and request success. Do not simultaneously raise latency in this series, since the goal is to isolate packet loss impact.

## 5. Repetition, Run Order, and Result Reliability

A single run can be skewed by random variation. Repetition determines whether an outcome is consistent or merely an anomaly.

### 5.1. Number of Repetitions

There is no fixed repetition count suited to every experiment. Choose counts based on variance, execution cost, risk level, and required precision. For initial tests, running a few repetitions helps catch large differences; if results sit close to SLO thresholds or fluctuate heavily, add more runs or apply suitable analytical methods.

Record each run's results individually. Do not save only averages; inspect distributions, ranges, and anomalous runs. For latency, percentiles like p95/p99 are typically more informative than means.

### 5.2. Run Order and Order Effects

Always running low levels first and high levels last can expose results to time-varying effects from system temperature, caches, garbage collection, autoscaling, or drifting background load. You can:

- Run controls at the beginning and end of the series to check for baseline drift.
- Randomize level order when safe and unlikely to cause carryover across runs.
- Group tests into comparable time blocks if the environment fluctuates by hour.
- Ensure recovery state and clean data before the next run.

Do not randomize mechanically if high fault levels can corrupt data or affect subsequent runs. In such cases, use isolated environments or verified reset procedures.

### 5.3. Inter-Run Recovery

Removing a fault does not guarantee the system has returned to baseline. Before the next run, verify:

- Queues and backlogs have returned to reference thresholds.
- Connection pools, workers, and circuit breakers are in expected states.
- Replicas are synchronized with no abnormal replication lag.
- Test data is reconciled with no lingering incomplete transactions.
- Caches are restored to a state consistent with the test plan.
- SLIs/SLOs and workloads have returned to the baseline band.

If initial state cannot be restored, record carryover and do not compare results directly as though conditions were identical.

## 6. Limits of OFAT and the Risk of Missing Interactions

OFAT clarifies isolated effects, but it cannot detect all interactions between factors. A factor that causes little effect on its own can become severe when combined with another factor.

For example:

- Adding 200 ms latency does not breach SLO under low load.
- Raising load from 100 to 300 requests/second also causes no errors when the dependency is healthy.
- Yet combining 200 ms latency with 300 requests/second may fill the worker pool and spike p99 sharply.

Running only OFAT might lead the team to conclude both factors are safe. In reality, their interaction creates the risk.

OFAT also has another limitation: when multiple factors act simultaneously with non-linear behavior, varying one factor at a single reference point fails to map the entire operating space. Therefore, use OFAT as an exploratory and basic mechanism-verification stage, not as proof that all combinations are safe.

## 7. Moving from Single Factors to Interaction Testing

After measuring individual factors and selecting meaningful levels, the team can design combined experiments. A common approach is a factorial design, where combinations of levels across multiple factors are intentionally executed.

### 7.1. Example 2 × 2 Design

Suppose there are two factors:

- **A – Added latency:** low (0 ms) or high (300 ms).
- **B – Request rate:** low (100 req/s) or high (300 req/s).

A 2 × 2 design has four combinations:

| Run | Latency (A) | Request Rate (B) | Meaning |
|---|---:|---:|---|
| T1 | 0 ms | 100 req/s | Both low – baseline |
| T2 | 300 ms | 100 req/s | High latency only |
| T3 | 0 ms | 300 req/s | High load only |
| T4 | 300 ms | 300 req/s | Both latency and load high |

Levels must be chosen based on single-factor exploration results and safety limits. In practice, more levels, repetitions, and additional control factors may be needed.

### 7.2. Detecting Interactions

Suppose the response variable is p99 latency. The effect of added latency at low load is the difference T2 − T1. The effect of added latency at high load is T4 − T3.

If the two differences diverge substantially, latency and load likely interact. The simple interaction term can be expressed as:

\[
I_{AB} = (Y_{T4}-Y_{T3})-(Y_{T2}-Y_{T1})
\]

Where `Y` is the response value, such as p99 latency, timeout rate, or throughput. If `I_AB` differs markedly from zero relative to measurement variance, the impact of A depends on the level of B. For metrics where lower values are better, such as latency, interpret sign and magnitude strictly per the metric's definition.

Do not conclude an interaction exists from a single run or a difference smaller than natural variation. Repeat runs, examine distributions, and use analytical methods appropriate to the data.

### 7.3. When to Use Factorial or Other Designs?

Factorial designs are well-suited when estimating main effects and interactions across a small number of factors. When there are too many factors, combination counts grow rapidly. Fractional factorial designs or other experimental design methods can screen factors, provided you understand that some effects may be aliased/confounded.

Design selection depends on the research question, factor count, test levels, cost, risk, and ability to restore the environment. Do not use complex designs for every test; expand only when there is a specific interaction hypothesis or OFAT results indicate risk.

## 8. Integrated Example: Testing Latency, Load, and Worker Count

Suppose Order Service calls Inventory Service and has a fixed worker pool. The team suspects three factors govern order completion capability:

- Inventory Service latency.
- Request rate to Order Service.
- Concurrent worker count.

### 8.1. Phase One: Isolated Exploration

Hold two factors at reference levels and vary the remaining one:

| Series | Varied Factor | Fixed Conditions | Target Finding |
|---|---|---|---|
| A | Dependency latency | 150 req/s load, 8 workers | Latency threshold where p99 or timeouts exceed target |
| B | Request rate | 0 ms added latency, 8 workers | Throughput saturation point and queue growth onset |
| C | Worker count | 0 ms added latency, 150 req/s load | Minimum workers before throughput degrades |

This phase identifies meaningful test level bands. If 800 ms latency already breaches SLO at reference load, there is no need to include that level in every subsequent combination.

### 8.2. Phase Two: Interaction Testing

After exploration, the team chooses two reasonable levels for latency and request rate to run a 2 × 2 factorial test. Worker count can be added as a third factor if the hypothesis predicts worker limits amplify interactions. With three two-level factors, a full design has 8 combinations.

Each combination requires identical workload mix, measurement duration, versions, data, and telemetry collection. If any combination risks breaching stop thresholds, bound or skip it according to pre-established safety rules.

### 8.3. Interpretation and Decisions

Results should answer:

- Which factor exhibits the clearest individual impact?
- Does any pair of factors push p99, error rate, or queues beyond expected additive levels?
- Which protection mechanisms successfully contain impact?
- Do independent flows keep operating while the dependency is slow?
- After removing the fault, do backlogs and data return to valid states?

If significant interactions exist, add test scenarios or adjust timeouts, retries, pools, and backpressure, then re-run controlled experiments.

## 9. Defining Acceptance Criteria and Stop Conditions

Acceptance criteria must be defined before viewing results to avoid shifting evaluation rules toward desired outcomes.

Example criteria may include:

- Availability SLI does not drop below target during the fault window.
- p95/p99 does not exceed defined thresholds.
- Completed throughput does not drop beyond acceptable limits.
- Queue depth and backlog age stay within limits.
- Retry rate stays within the retry budget.
- Circuit breakers, bulkheads, and backpressure operate as configured.
- No operations are lost or processed redundantly outside policy.
- Functions recover within RTO and recovered data meets RPO.

Stop conditions must cover error rates, latency, queue depth, resources, fault scope, and data anomaly signs. Stop immediately upon exceeding approved safety limits or losing telemetry needed to control the test.

## 10. Collecting and Analyzing Results

### 10.1. Recording Data Per Run

Each run should save:

- Experiment ID, Run ID, application version, and configuration.
- Varied factor, level, units, and start/end timestamps.
- Control factors and baseline state.
- Workload mix, request rate, concurrency, and test data.
- Time-series metrics, logs, traces, and correlation/operation IDs.
- Reconciliation results, stop conditions, and recovery timestamps.

Do not save only a final dashboard screenshot. Time-series data identifies when the fault took effect, when degradation began, and when recovery completed.

### 10.2. Comparing Against Baseline

For each response variable, compare every run against its corresponding baseline. Use absolute differences, percentage changes, or time distributions. Clearly state units and the good/bad direction of each metric.

For example, p99 increasing from 250 ms to 600 ms is a +350 ms increase, or 140%. Completed throughput dropping from 200 to 170 operations/second is a 15% drop. Never use these figures in isolation to conclude if workloads or environmental states differed between runs.

### 10.3. Analyzing Variability

If runs produce divergent results, inspect confounders such as autoscaling, caches, background jobs, network jitter, and data. Report medians, interquartile ranges, or confidence intervals when data and analytical methods support them.

If results sit near SLO thresholds, do not simply round numbers and declare a pass. Assess variance and confidence, then decide whether additional runs are required.

## 11. Linking to SLIs/SLOs, RTO, and RPO

Both single-factor and interaction experiments must tie back to service objectives:

- **Availability SLI:** ratio of valid business requests succeeding or duration of functional availability.
- **Latency SLI:** p95/p99 across baseline, fault, and recovery phases.
- **Throughput:** completed operations, not merely accepted requests.
- **Saturation:** utilization of workers, connections, CPU, memory, and queues.
- **Correctness/consistency:** missing/duplicate record counts, invalid states, or convergence time.
- **RTO:** elapsed time from incident onset until end-to-end function recovers stably.
- **RPO:** data lag of the recovered data point relative to the reference milestone.

One factor may leave availability intact yet push latency over SLO. A combination may keep request success high via retries while reducing throughput, growing queues, and causing duplicate processing. Therefore, evaluate multiple SLIs and verify data after recovery.

## 12. Experiment Plan Template

```yaml
experiment: order_dependency_reliability
objective: identify_latency_effect_before_interaction_test
scope:
  environment: isolated-test
  service: order-api
  dependency: inventory-service
baseline:
  request_rate: 200rps
  concurrency: 100
  worker_count: 8
  added_latency: 0ms
  packet_loss: 0%
factor:
  name: added_dependency_latency
  levels: [0ms, 100ms, 300ms, 800ms]
controlled_variables:
  - request_rate
  - concurrency
  - worker_count
  - workload_mix
  - application_version
responses:
  - availability
  - latency_p95
  - latency_p99
  - completed_throughput
  - retry_rate
  - queue_depth
  - duplicate_operations
replication:
  runs_per_level: 3
  recovery_between_runs: true
stop_conditions:
  max_error_rate: defined-by-test-owner
  max_queue_depth: defined-by-test-owner
  stop_on_data_integrity_error: true
recovery:
  verify_end_to_end: true
  reconcile_operations: true
  measure_rto_rpo: true
```

This is an illustrative plan-structure template. Syntax and thresholds must be adapted to your test harness, SLOs, representative load, and environment safety limits. `runs_per_level` is an illustrative repetition count, not a fixed rule.

## 13. Common Mistakes

- **Changing multiple factors on the first run:** impossible to know which factor caused the outcome.
- **No baseline:** lacks a reference benchmark to measure impact.
- **Failing to keep workload steady:** load discrepancies are mistaken for fault impact.
- **Running only once:** conclusions may rest on random noise.
- **Skipping recovery between runs:** backlogs or caches from a prior run affect the next run.
- **Always running low levels before high levels:** vulnerable to order effects and drifting background load.
- **Assuming OFAT catches all interactions:** misses cases where two factors only cause failures when combined.
- **Combining too many factors too early:** results become difficult to explain and root-cause.
- **Comparing only averages:** misses tail latency, distributions, and anomalous runs.
- **Changing acceptance criteria after viewing results:** destroys experimental objectivity.
- **Checking only while the fault is active:** ignores backlogs, data state, and recovery duration.

## 14. Completion Checklist

- [ ] Specific hypothesis and experimental question written.
- [ ] Independent factor, levels, and measurement units defined.
- [ ] Response variables covering availability, latency, throughput, and correctness selected.
- [ ] Stable baseline and control conditions established.
- [ ] Control variables and nuisance factors documented.
- [ ] Only one primary factor varied during the initial exploratory phase.
- [ ] Tests repeated and checked for order/carryover effects.
- [ ] Recovery, data reconciliation, and baseline verification completed before the next run.
- [ ] OFAT limitations and interaction hypotheses to test stated clearly.
- [ ] Factorial or appropriate design selected when interaction measurement is needed.
- [ ] Acceptance criteria, stop conditions, and evidence archiving methods defined.
- [ ] Results checked against SLIs/SLOs, RTO/RPO, and data correctness.

Varying one factor at a time clarifies isolated effects and establishes trustworthy baselines for experiments. Once individual factors are explored, purposeful combined designs reveal how they interact. This staged approach makes fault-injection outcomes easier to explain, reproduce, and turn into concrete improvements in system reliability.
