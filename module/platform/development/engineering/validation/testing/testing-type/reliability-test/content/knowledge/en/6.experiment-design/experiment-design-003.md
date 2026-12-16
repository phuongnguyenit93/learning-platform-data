# Designing Fault-Free Control Runs

*Chapter: Experiment Design*

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, reliability testing evaluates the ability to maintain service quality when load changes, dependencies degrade, components fail, and data requires recovery. To know whether a protection mechanism such as timeouts, retries, circuit breakers, or failover actually improves fault tolerance, the team needs a reliable reference point. That reference is typically established through a **fault-free control run**.

A control run is a test execution in which the system runs the same business flows and expected load profile under defined normal operating conditions, without actively injecting the fault under study. Its results provide the baseline for runs with fault injection. Without a well-designed control run, it is difficult to distinguish degradation caused by a fault from inherent variability in load, environment, data, or observability systems.

This lesson explains how to define objectives, maintain fair comparison conditions, prepare data and load, collect metrics, repeat runs, and draw conclusions from evidence.

## 1. Role of Control Runs in Reliability Testing

### 1.1. What Is a Control Run?

A reliability experiment typically includes at least two types of runs:

- **Control run:** executes business flows under normal conditions without actively injecting the target fault under investigation.
- **Treatment run:** executes the same business flows and load profile while injecting the planned fault according to the scenario.

For example, the team wants to evaluate whether a circuit breaker limits impact when database latency increases. The control run generates representative load with a healthy database. The treatment run uses the same application configuration and load, then injects latency into the database. Comparing the two outcomes identifies both the fault's impact and the behavior of the protection mechanism.

A control run does not guarantee the system is completely free of any errors. It simply means the team does not actively inject the target fault. Background errors, infrastructure fluctuations, or unexpected events can still occur; they must be recorded to judge whether the run remains valid as a control.

### 1.2. Why Is a Comparison Reference Needed?

A control run helps answer:

- Without fault injection, are the system's SLIs and resources stable?
- What are typical latency, error rate, and throughput levels?
- Does the generated load match the planned profile, and does the load generator have enough capacity?
- Are there pre-existing background errors or alerts prior to fault injection?
- When a fault is injected, which metrics shift relative to normal levels?
- After removing the fault, does the system return to the control run's behavioral band?

A standalone measurement from a treatment run is rarely enough to draw conclusions. For instance, p95 rising to 500 ms could result from the database fault, or from increased actual load, cold caches, or CPU contention on the host. A control run establishes the normal variance range and exposes confounding factors.

### 1.3. Relationship Between Baseline and Control Run

A **baseline** is the reference dataset describing normal system behavior. A **control run** is a specifically designed execution aimed at collecting or updating the baseline under controlled conditions.

A baseline may be formed from multiple repeated control runs, selected operational data, or both. Do not treat a single run as an absolute standard if the system varies across time, zones, or business operation types.

| Concept | Meaning | Example |
|---|---|---|
| Control run | A single run without injecting the target fault | 60-minute run at 100 requests/second with healthy dependencies |
| Baseline | Normal behavioral band characterized from control data | p95, error rate, throughput, and CPU across multiple runs |
| Treatment run | A run injecting a fault per hypothesis | Same load, but added latency injected into the database |
| Comparison | Analysis of differences between treatment and control | How much p95, timeouts, and pool wait increased |

## 2. Defining Questions and Hypotheses Before Execution

A control run must serve a specific test question. Before preparing the environment, write down what you want to learn and which results will be used to conclude.

Example hypothesis:

> When running at 100 requests/second with a fixed business operation mix and no injected faults, the service maintains p95 under 250 ms, error rate below 0.1%, zero lost or duplicate transactions, and non-growing queues.

From this hypothesis, the team can identify:

- Business flows under test.
- Load level and observation duration.
- SLIs and acceptance thresholds.
- Resource and dependency metrics to monitor.
- Data verification rules.
- Conditions that invalidate the run.
- Method for comparison with the treatment run.

### 2.1. Defining Measurable Objectives

Avoid vague goals such as "the service runs normally." Translate them into metrics with explicit denominators, units, and measurement windows.

| Objective | Example Metric | Definition Details to Record |
|---|---|---|
| Availability | Valid request success ratio | Which requests belong to the denominator; which errors are counted |
| Latency | p50, p95, p99 | Start and end measurement boundaries; segmentation by flow |
| Capacity | Requests/second, messages/second | Sent, received, and completed counts |
| Resources | CPU, memory, I/O, connection pool | Units, sampling method, limits, and host/instance |
| Queues | Queue depth, oldest message age | Which partition/queue, sampling point, and initial state |
| Correctness | Missing, duplicate, or invalid-state transactions | Reconciliation keys, invariants, and source of truth |
| Stability | Resource and error trends over time | Comparison windows and required duration coverage |

If production SLO is 99.9% over 30 days, a short control run does not prove the monthly SLO. It only provides evidence that the system meets criteria under the tested conditions and window. Clearly document generalization limits.

### 2.2. Choosing Observation Units and Denominators

Runs are comparable only when event definitions are consistent. For example, error rate should be computed over pre-defined valid requests; never alter the denominator between control and treatment. If a request is rejected due to invalid input data, establish a clear rule on whether it is included or excluded.

For asynchronous systems, distinguish:

- Messages published.
- Messages acknowledged by the broker.
- Messages received by consumers.
- Messages processed successfully.
- Business side effects persisted durably.

Measuring only published message counts can miss consumer backlogs or processing errors. Control runs should capture all milestones needed to determine true throughput and end-to-end latency.

## 3. Maintaining Fair Comparison Conditions

The value of a control run depends on how closely it matches the treatment run. The goal is to hold conditions unrelated to the hypothesis as constant as possible so observed differences can be attributed to the experimental variable.

### 3.1. Conditions to Hold Fixed

| Condition Group | Details to Record and Keep Equivalent |
|---|---|
| Application | Commit, build, runtime, feature flags, schema version |
| Configuration | Timeouts, retries, pool sizes, circuit breakers, autoscaling |
| Infrastructure | Host type, CPU/memory limits, replica count, storage, deployment zone |
| Dependencies | Versions, topology, quotas, connection limits, and timeout policies |
| Data | Snapshot, volume, distribution, cardinality, cache state |
| Load | Arrival rate, concurrency, request mix, payload, bursts, and background jobs |
| Observability | Metrics, logs, traces, sampling, labels, and collection intervals |
| Timing | Warm-up, ramp-up, steady-state, total duration, and analysis windows |

If the treatment run needs to change a protection configuration, explicitly record that as an independent variable of the experiment. Keep all remaining configurations unchanged. If multiple variables change together, results cannot easily isolate which change produced the difference.

### 3.2. Distinguishing Independent, Dependent, and Control Variables

- **Independent variable:** the condition actively varied by the team, e.g., presence or absence of fault injection.
- **Dependent variable:** the measured outcome, e.g., p95, error rate, queue age, duplicate transaction count.
- **Control variables:** conditions kept equivalent, e.g., build, request mix, data, replica count, and run duration.

Example experiment evaluating database latency impact:

| Variable Type | Value |
|---|---|
| Independent | Normal database latency or 200 ms injected latency |
| Dependent | API p95, timeout rate, pool wait, completed throughput |
| Control | Build, data, 100 requests/second, request mix, replica count, duration |
| Safety conditions | Test environment, stop thresholds, toggleable injector |

In this design, the control run injects no extra latency; the treatment run injects latency. If you simultaneously alter the request mix or scale up replicas, the team cannot attribute differences solely to latency.

### 3.3. Keeping Topology and Resources Stable

Verify workload placement, replica counts, autoscaling, and resource limits before every run. If the control run executes on an idle host while the treatment run executes on a host experiencing CPU contention, results are no longer fairly comparable.

If autoscaling is part of the test question, keep the same autoscaling policy in both runs and record scaling behavior. If the goal is to measure capacity at a fixed replica count, you may disable autoscaling in the test environment as planned. Do not change policies between two runs without treating it as a separate experimental variable.

### 3.4. Controlling Data and Cache State

Small or unrepresentative datasets can make a control run look better than reality. Record:

- Record counts, storage volume, and data distribution.
- Cardinality, hot/cold data ratio, and duplication rate.
- Indexes, partitions, schemas, and migration states.
- Whether caches are warm or cold and how that state is created.
- Whether queues or topics have an initial backlog.
- Snapshot or seed used to recreate data.

If a treatment run starts with a warm cache while the control run starts with a cold cache, latency can differ substantially even without a fault. Choose one of two approaches: normalize to the same state before each run, or design a separate experiment to measure cache state impact. Never mix two conditions and interpret them as a single comparison.

## 4. Designing the Load Profile for a Control Run

A control run must apply representative load with a well-defined shape so it is repeatable. Do not specify just a single requests/second figure while ignoring concurrency, request mix, payloads, and background jobs.

### 4.1. Describing the Workload

At minimum, a load profile should specify:

- Request or message arrival rate over time.
- Client count or concurrency level.
- Proportions of read/write business flows.
- Payload sizes and data distribution.
- Think time or pauses if required by the client model.
- Concurrent background tasks.
- Warm-up, ramp-up, steady-state, and recovery durations.
- Actual load sent by the generator and received by the service.

Example profile:

| Phase | Target Rate | Duration | Purpose |
|---|---:|---:|---|
| Warm-up | 20 requests/second | 10 minutes | Populate caches and establish connections |
| Low baseline | 50 requests/second | 15 minutes | Observe normal load behavior |
| Ramp-up | Increase 50 to 100 | 10 minutes | Test load ramp behavior |
| Steady-state | 100 requests/second | 60 minutes | Collect primary control metrics |
| Ramp-down | 20 requests/second | 10 minutes | Observe queues and resources returning to baseline |

This is an illustrative example. Replace values with telemetry data, forecasts, or capacity requirements for your service. If the experiment targets only a steady-state window, mark the other phases as preparation or recovery and exclude them from the analysis window.

### 4.2. Choosing a Load Generation Model

An **open workload** issues requests at a scheduled arrival rate, relatively independent of response times. This model is useful for keeping incoming traffic constant even when the service slows down.

A **closed workload** uses a fixed number of clients or virtual users; a client typically sends the next request only after the previous request finishes. When the service slows down, the issued request rate drops automatically.

Control and treatment runs must use the same load model. If using a closed workload, record client count, think time, and actual achieved rate; never report only the target rate. If using an open workload, monitor the load generator to confirm it does not bottleneck and actually sends all scheduled requests.

### 4.3. Verifying the Load Generator Does Not Become a Bottleneck

The load generator is itself part of the experiment. Monitor CPU, memory, network, socket counts, and pending requests on the generator. Compare scheduled, sent, service-received, and completed request counts.

If the generator only sends 70 requests/second despite a 100 target, the control run does not prove the system handles 100 requests/second. Document discrepancies and fix generator capacity before using the results.

## 5. Preparing Environment and Initial State

Before starting a control run, establish a reproducible environment record. Not every test environment needs to mirror production identically, but differences must be documented to understand conclusion boundaries.

### 5.1. Pre-Run Preflight

- Confirm build and configuration match the plan.
- Check health and readiness of services, hosts, and dependencies.
- Confirm sufficient capacity for the load profile.
- Check quotas, connection limits, and resource limits.
- Verify input data and snapshots.
- Reset queues to the defined initial state.
- Standardize cache state.
- Verify dashboards, logs, traces, and time synchronization.
- Test the load generator and network connectivity.
- Confirm stop conditions and authorized personnel.

Preflight checks must be saved as evidence. If a dependency already has errors or telemetry is missing before starting, do not treat the resulting run as a valid control run.

### 5.2. Recording Pre-Load Baseline

Before generating load, capture the background state:

- CPU, memory, disk I/O, and network.
- Process, replica, and connection counts.
- Queue depth and oldest message age.
- Dependency latency and error rates.
- Cache hit/miss ratios and replication status.
- Business probe error rates and latencies.
- Any open alerts or infrastructure events.

Background state helps catch pre-existing issues before starting and separates warm-up fluctuations from steady-state behavior.

### 5.3. Cleaning and Recreating State

If each run must start from identical data, use verified snapshots or reset procedures. Document which data is newly generated, which is retained, and how prior run outputs are handled.

Never delete shared data or out-of-scope data. Use only authorized accounts and datasets. If full reset is impossible, measure and record the initial state to assess the impact of differences.

## 6. Control Run Execution Procedure

### Step 1: Register Run ID and Configuration

Create a unique run identifier. Record build, configuration, topology, snapshot, load profile, measurement windows, and operators. Include the Run ID in logs, traces, or metric labels where supported.

### Step 2: Complete Preflight

Verify environment, dependencies, data, caches, queues, telemetry, and load generators. If a mandatory condition fails, postpone the run and record the reason.

### Step 3: Record Background State

Collect metrics before load starts. Save snapshots or data queries tagged by Run ID and timestamp for later reference.

### Step 4: Warm-Up

Apply the planned warm-up load. This phase brings caches, connection pools, JIT, or autoscaling to expected states. Mark the warm-up window clearly and exclude it from steady-state analysis when measuring stable performance.

### Step 5: Execute Control Load

Run the planned workload without injecting the target fault. Keep request mix, payloads, concurrency, and background tasks unchanged. Do not modify configuration mid-run unless aborting the run and documenting why.

### Step 6: Observe Steady State

Collect SLIs, resources, dependencies, and business data within the selected window. Record unexpected events, infrastructure changes, or triggered alerts.

### Step 7: Ramp Down and Observe Recovery

Reduce load as planned; watch queues, connection pools, and resources return to background levels. Verify no backlogs or unfinished tasks remain behind.

### Step 8: Close the Run and Archive Evidence

Record end timestamp, total requests sent/received/completed, errors, reconciliation results, and artifacts. Compute metrics strictly per agreed definitions.

~~~mermaid
flowchart TD
    A["Lock hypothesis and SLIs/SLOs"] --> B["Standardize environment, data, config"]
    B --> C["Preflight and background baseline"]
    C --> D["Warm-up"]
    D --> E["Run workload without fault injection"]
    E --> F["Measure steady-state and verify data"]
    F --> G["Ramp down and verify state"]
    G --> H["Archive evidence and assess validity"]
    H --> I["Use as control for treatment runs"]
~~~

## 7. Collecting and Analyzing Control Metrics

### 7.1. Metric Groups to Archive

| Group | Metrics | Usage |
|---|---|---|
| SLI | Availability, error rate, p50/p95/p99 | Characterize service quality during control |
| Throughput | Requests/s, messages/s, completed transactions/s | Confirm actual load and processing capacity |
| Resources | CPU, memory, GC, I/O, network | Identify saturation or cumulative trends |
| Pools | Connections, threads, workers, file descriptors | Determine utilization and wait times |
| Queues | Depth, oldest age, arrival/processing rates | Determine whether backlog is stable |
| Dependencies | Latency, timeouts, quotas, error rates | Confirm dependencies are healthy during control |
| Data | Missing, duplicate, invariant violations, reconciliation | Confirm business outcome correctness |
| Generator | CPU, memory, network, sent/completed counts | Rule out the generator as a bottleneck |

Collect the identical set of metrics in control and treatment. If treatment lacks traces or metrics present in control, comparisons become biased. If sampling rates or dashboards change between runs, document them because observed figures may shift.

### 7.2. Using Percentiles and Time Windows

Averages can hide slow request cohorts. Save p50, p95, and p99 alongside histograms or distribution data where possible. Use the exact same percentile calculation method and analysis windows across all runs.

Never compare a full 60-minute control p95 against a 5-minute peak treatment p95. Analyze across equivalent windows while keeping warm-up, ramp-up, steady-state, and recovery phases separate.

### 7.3. Comparing by Absolute and Relative Differences

You can compute the absolute difference:

\[
\Delta X = X_{\text{treatment}} - X_{\text{control}}
\]

And the relative difference when the control value is non-zero:

\[
\Delta X_{\%} =
\frac{X_{\text{treatment}} - X_{\text{control}}}
{X_{\text{control}}}
\times 100\%
\]

For example, if control p95 is 200 ms and treatment p95 is 320 ms:

- Absolute difference: 120 ms.
- Relative difference: 60%.

For error rates, throughput, or failed transaction counts, report both absolute counts and denominators. If control has 0 errors, do not divide by zero to produce an infinite percentage increase; report the treatment error count, request count, and observation interval.

### 7.4. Example Comparison Table

Suppose control and treatment use the same build, data, and 100 requests/second load profile. Treatment injects added latency into the database.

| Metric | Fault-Free Control | Fault-Injected Treatment | Difference |
|---|---:|---:|---:|
| Completed requests/second | 99.8 | 92.0 | -7.8 |
| API p95 | 210 ms | 480 ms | +270 ms |
| API p99 | 350 ms | 1,100 ms | +750 ms |
| Error/timeout rate | 0.02% | 1.4% | +1.38 percentage points |
| Connection pool wait p95 | 4 ms | 85 ms | +81 ms |
| Queue oldest age | 0.8 seconds | 18 seconds | +17.2 seconds |
| Duplicate transactions | 0 | 0 | Unchanged |

These numbers are illustrative, not target thresholds. The results show the fault increased latency and errors, lowered throughput, and caused greater queue buildup. If the treatment includes a circuit breaker, the team should also compare breaker behavior, fallback rate, and availability of independent flows.

## 8. Checking Stability and Repeatability

A single control run can be affected by random noise. Repeat runs under equivalent conditions to understand the normal range of variation.

### 8.1. Repeating Runs

Repetition count depends on variance, run cost, and event rarity. For a stable workload, start with a few control runs to gauge run-to-run variation. If metrics vary widely, investigate the cause before concluding that a treatment causes differences.

Record each Run ID separately. Never merge data across runs if configurations, data, hosts, or observation times differ without a proper normalization method.

### 8.2. Run Order and Drift

If control is always executed first and treatment second, the system may drift over time due to caches, background jobs, host thermal behavior, quotas, or other teams' activities. In controllable environments, consider alternating order across pairs or interleaving control and treatment. Each run must still restore the same initial state.

If order cannot be changed, record timing factors and use a control run as close in time to the treatment run as possible. Avoid relying on outdated baselines after significant changes in versions, topology, or data.

### 8.3. Distinguishing Normal Variation from Meaningful Change

Examine distributions and trends across control runs. For instance, p95 may naturally oscillate between 190 and 220 ms under equivalent load and environment. A treatment at 215 ms likely falls within normal variation; a treatment at 480 ms warrants investigation.

Do not rely on a single aggregate number. Inspect time series, sample sizes, traffic levels, per-flow errors, and infrastructure events. If statistical conclusions are required, choose methods suited to the distribution and sample size; do not infer statistical significance from a single pair of numbers.

### 8.4. When Must a Baseline Be Re-Created?

Run new control runs whenever major changes occur, such as:

- Build or runtime changes.
- Timeout, retry, pool, or autoscaling configuration changes.
- Topology, replica count, or host type changes.
- Schema, data, or request distribution changes.
- Dependency or quota changes.
- Load generator or telemetry pipeline changes.

Baselines need versioning and timestamps. Never use an old baseline as a fixed standard for a changed system.

## 9. Verifying Data in a Control Run

A control run is an opportunity to establish normal business correctness before introducing faults. Verify data rather than measuring latency alone.

### 9.1. Selecting Business Invariants

Examples:

- An order-creation request produces one final outcome per idempotency key.
- A payment ID has no duplicate payment records.
- Inventory counts are non-negative if disallowed by business rules.
- Line-item totals match order totals per rounding rules.
- Acknowledged messages are processed according to defined semantics.
- Read-after-write or read-back data satisfies the consistency contract.

Document rules and repeatable reconciliation queries or tools. If a control run already produces duplicates or missing records, it cannot serve as a "fault-free" benchmark for treatment.

### 9.2. Test Data and Reproducibility

Use unique IDs per run or per transaction. Record seeds if data is randomly generated. If using fixed datasets, record snapshots and versions. Provide a cleanup or state recreation mechanism that does not affect out-of-scope data.

For asynchronous systems, wait until in-scope tasks finish or clearly record any remaining pending items. Never equate published message counts with completed business operations.

### 9.3. Checking Unexpected Events

If background errors occur during a control run, determine:

- Do the errors belong to the measured flow?
- Do they breach SLI/SLO thresholds or affect business outcomes?
- Is the cause tied to shared environments or background jobs?
- Is there enough data to distinguish background errors from workload-induced errors?
- Is the run still valid as a control or should it be marked inconclusive?

Never delete errors from data simply to make a baseline look clean. If pre-published event exclusion rules exist, apply them consistently and store both raw and filtered datasets.

## 10. Criteria for Accepting or Rejecting a Control Run

Not every run without fault injection is a valid control. The team needs quality evaluation criteria for runs.

| Status | Example Condition | Handling |
|---|---|---|
| Valid control | Environment, build, load, and data are correct; telemetry is complete; no material confounders | Include in baseline and comparisons |
| Valid with caveat | Minor recorded fluctuations that do not invalidate measurement objectives | Retain results with documented limitations |
| Invalid | Load generator bottlenecked, misconfigured, dependency already failing, wrong input data, or critical telemetry lost | Exclude from primary control; fix and re-run |
| Inconclusive | Unexpected event occurred with insufficient evidence to assess impact | Retain artifacts, investigate, and decide on re-run |

### 10.1. Conditions That Invalidate a Run

- Build or configuration does not match the plan.
- Actual load deviates substantially from the planned profile.
- Load generator suffers saturation or disconnects.
- A dependency experiences an incident or unplanned change.
- Initial cache, queue, or data state differs from requirements.
- Abnormal background tasks alter load.
- Telemetry is missing during the primary measurement window.
- Clock skew prevents timeline correlation.
- Operators alter configuration mid-run without documentation.

### 10.2. Safe Stop Conditions

Control runs also need safety guardrails. Stop or abort a run if:

- Traffic exceeds allowed scope.
- Error rate or latency breaches defined stop thresholds.
- Resources approach dangerous limits.
- Risk arises to shared systems or real users.
- Test data shows signs of corruption or scope escape.
- Telemetry loss prevents safe monitoring.
- Load generators or orchestration tools become uncontrollable.

Record the stop reason, timestamp, and final state. An aborted run still provides useful evidence, but should not be counted as a complete control if the measurement window was not met.

## 11. Control Runs in Fault-Injection Experiment Design

### 11.1. Paired Control/Treatment Comparisons

An easily interpretable design pairs runs:

| Property | Control | Treatment |
|---|---|---|
| Build and config | Same version | Same version |
| Data and initial state | Same snapshot or seed | Same snapshot or seed |
| Workload | Same request mix and rate | Same request mix and rate |
| Dependencies | No fault injected | Selected fault injected |
| Duration | Same measurement window | Same measurement window or note differences |
| Objective | Measure normal behavior | Measure impact and protection mechanisms |

If the treatment tests a new protection mechanism, change only that configuration as designed and document it. Three groups may be needed: fault-free control with current config, fault-injected treatment with current config, and fault-injected treatment with the new protection config. This design separates the fault's effect from the protection mechanism's benefit.

### 11.2. Example: Evaluating a Circuit Breaker

Suppose the team wants to know whether a circuit breaker limits impact when an external pricing API becomes slow.

- **Control A:** pricing API operates normally, circuit breaker enabled per expected config, load at 80 requests/second.
- **Treatment B:** identical conditions, except latency is injected into the pricing API.
- **Treatment C (if needed):** identical fault and load, but changing circuit breaker configuration per the hypothesis under evaluation.

Measure p95/p99, timeout rate, dependency call count, fallback request count, throughput of independent flows, queues, and business outcomes. If the circuit breaker reduces calls to the dependency but increases incorrect fallback rates, you cannot conclude it improved overall reliability.

### 11.3. Checking Recovery After Fault Removal

After treatment, remove the fault and continue observing. A post-fault control window can verify whether the system returns to the baseline band. Record timestamps for injector stop, dependency recovery, circuit breaker closure, backlog drain, and SLI return to thresholds.

Do not assume the recovery state immediately mirrors the initial control run. Retry queues, caches, connection pools, or pending data may keep the system different from baseline for a period.

## 12. Control Run Specification Template

The following template records a control run. Replace placeholders with your service's actual values:

~~~yaml
experiment:
  id: "<experiment-id>"
  service: "<service-name>"
  question: "<question to verify>"
  hypothesis: "<measurable hypothesis>"
  run_id: "<unique-run-id>"
  run_type: "control"
  fault_injection: "none"

application:
  build: "<commit-or-version>"
  runtime: "<runtime-version>"
  config_version: "<config-reference>"
  feature_flags: "<flag-state>"
  schema_version: "<schema-version>"

environment:
  topology: "<host, replica, zone, region>"
  resource_limits: "<cpu, memory, storage>"
  dependency_versions: "<database, cache, broker, external API>"
  autoscaling_policy: "<policy and limits>"

data:
  snapshot_or_seed: "<snapshot-id-or-seed>"
  record_volume: "<record count and size>"
  distribution: "<data profile>"
  cache_state: "warm | cold | controlled"
  initial_queue_state: "<depth and oldest age>"

workload:
  model: "open | closed"
  arrival_rate: "<requests per second>"
  concurrency: "<number>"
  request_mix: "<business flow ratios>"
  payload_profile: "<payload size and distribution>"
  background_jobs: "<jobs enabled and schedule>"

observation:
  warmup: "<duration>"
  ramp_up: "<steps and duration>"
  steady_state: "<duration>"
  recovery_window: "<duration>"
  sampling_interval: "<interval>"
  sli_definitions: "<numerator, denominator, thresholds>"

acceptance:
  load_deviation_limit: "<allowed deviation>"
  telemetry_completeness: "<required coverage>"
  data_invariants: ["<invariant>"]
  stop_conditions: ["<condition>"]

results:
  sent_requests: "<count>"
  received_requests: "<count>"
  completed_requests: "<count>"
  error_rate: "<value>"
  latency_p95_p99: "<values>"
  throughput: "<value>"
  resource_summary: "<summary>"
  reconciliation: "<pass/fail and evidence>"
  run_validity: "valid | valid_with_caveat | invalid | inconclusive"
~~~

When using the template for a treatment run, create a separate record with the same control fields and add **fault_injection** specifying fault type, intensity, timing, duration, and scope. Never edit a control record to turn it into a treatment record; each run needs its own ID and artifacts.

## 13. Common Mistakes

- **Running only a short control:** misses periodic jobs or resource trends. Choose duration based on cycles and risks to observe.
- **Using target load instead of actual load:** the generator may fail to send enough requests. Record sent, received, and completed counts.
- **Not normalizing caches and data:** initial differences skew latency and throughput. Use identical snapshots or normalization procedures.
- **Changing multiple variables at once:** prevents knowing which variable caused the change. Identify the independent variable and hold control variables fixed.
- **Comparing non-equivalent windows:** measuring treatment at peak while measuring control in steady state. Use matching windows and segmentation.
- **Ignoring the load generator:** mistaking generator limits for service limits. Monitor generator resources and actual request counts.
- **Removing background errors from data:** makes the baseline look artificially good. Record raw errors and apply pre-defined exclusion rules.
- **Reusing old baselines after major changes:** the environment is no longer equivalent. Create a new baseline when build, topology, or workload changes materially.
- **Not repeating runs:** a single result can be skewed by noise. Assess variance across multiple runs.
- **Skipping data verification:** latency metrics may look fine while business logic drops or duplicates records. Always reconcile invariants.

## 14. Checklist for Confirming a Valid Control Run

- [ ] Experiment question and hypothesis are written before execution.
- [ ] Control run injects no target fault and all background events are logged.
- [ ] Build, configuration, topology, and dependencies match the plan.
- [ ] Data, caches, queues, and initial state are standardized.
- [ ] Load profile specifies rate, concurrency, request mix, and payloads.
- [ ] Load generator has sufficient capacity and actual request counts are verified.
- [ ] Warm-up, steady-state, and recovery windows are separated.
- [ ] SLIs, denominators, percentiles, and measurement windows are consistent.
- [ ] Metrics, logs, traces, and timestamps are complete in the analysis window.
- [ ] Transactions and data invariants are reconciled.
- [ ] Stop conditions and safety limits are defined.
- [ ] Run ID, configuration, snapshot, and artifacts are archived.
- [ ] Control variables are equivalent to those of the treatment run.
- [ ] The run is classified as valid, valid with caveat, invalid, or inconclusive.

A control run is the benchmark for understanding normal service behavior under well-described conditions. By keeping build, configuration, data, workload, and measurement consistent; verifying the load generator; reconciling business outcomes; and repeating runs enough times to understand variance, the team gains a trustworthy baseline to evaluate fault injection impact and protection mechanism effectiveness.
