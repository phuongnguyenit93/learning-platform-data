# Deterministic Faults, Probabilistic Faults, and Preserving Reproducibility

Fault injection is the practice of actively introducing a controlled fault into a system to test service response, detection, fault isolation, failover, and recovery. An experiment is valuable only when the team knows precisely which fault was introduced, what scope was affected, under what conditions it occurred, and how results were measured. Two common ways to generate faults are **deterministic faults** and **probabilistic faults**. Deterministic faults help reproduce a specific scenario; probabilistic faults help explore system behavior across multiple runs and variable conditions closer to real operations.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLI/SLO, long-running testing, fault injection, failover, and post-incident recovery. The goal is to choose the right injection model, document full parameters, control randomness, and capture evidence so a run can be reproduced, compared, and investigated when failures are discovered.

## 1. Fault injection and related concepts

In reliability engineering, three concepts must be distinguished:

- **Fault (latent defect or root cause):** a cause that can lead to incorrect behavior, such as packet loss, misconfiguration, a stopped process, or a slow dependency response.
- **Error (incorrect internal state):** system state deviating from the correct state, such as inconsistent in-memory data or a mislabeled transaction.
- **Failure (observable loss of function):** the service fails to perform its committed function, such as timing out a request, returning wrong results, or failing to complete a transaction.

Fault injection actively introduces or simulates a fault to see whether it propagates into errors and failures, how the system detects and contains impact, and how it returns to a correct state. A fault can be injected without causing a failure if fallback/redundancy mechanisms work. Conversely, a failure can arise from multiple interacting faults or from a latent bug not directly injected.

For example, the team makes a dependency respond more slowly than normal. If timeouts, circuit breakers, and fallbacks work properly, users can still complete core functions. The objective is not merely to confirm the dependency slowed down, but to verify whether the system maintains SLIs/SLOs and data correctness under that condition.

## 2. Deterministic faults

A deterministic fault is triggered according to a predefined condition, time, target, and intensity. Given equivalent environment and initial state, the same test configuration injects the fault at the same point according to the specified rules.

Examples:

- Stop a designated application instance 5 minutes after baseline completes.
- Make a dependency return a fixed 800 ms delay for 60 seconds.
- Refuse connections to a test endpoint within a defined time window.
- Pause a consumer to test queue backlog and drain capability.
- Transition a database node to an unavailable state following a predefined script.

### 2.1. When to use deterministic faults?

Deterministic faults are suitable when verifying a specific hypothesis or reproducing a previously observed bug. For example: "If the primary database loses connectivity, the replica is promoted and the order-creation flow recovers within RTO; no acknowledged transactions are lost."

Advantages:

- Easy to know when, where, and at what intensity the fault was injected.
- Easy to compare before/after a configuration change or release.
- Convenient for debugging because test conditions can be repeated.
- Suitable for verifying kill switches, timeouts, circuit breakers, failover, and runbooks.

Limitations:

- Can miss rare fault combinations or unexpected event orderings.
- A fixed injection schedule may not reflect operational variance in load and timing.
- Passing a single scenario does not prove the system tolerates all similar faults at all intensities.

### 2.2. Specifying a deterministic fault

A sufficiently clear definition requires:

| Component | Details to lock down | Example |
|---|---|---|
| Target | Affected component, instance, dependency, or flow | `payment-adapter-test-2` |
| Fault type | Type of fault | Added latency |
| Trigger | Start condition | After baseline stabilizes and marker `RUN-42` is recorded |
| Start time | Start timestamp or trigger event | 300 seconds after load starts |
| Duration | Fault duration | 60 seconds |
| Intensity | Magnitude of impact | Add 800 ms to each in-scope response |
| Scope | Which requests, tenants, instances, or zones are affected | Only synthetic test tenant traffic |
| Recovery | Termination and restoration method | Auto-remove fault after 60 seconds, verify latency returns to baseline |

Do not describe a scenario vaguely as "slow down the network." Specify how much latency is added, whether there is jitter, the percentage of requests affected, scope, and duration. For process-termination faults, state which process, stop condition, restart method, and post-restart state verification.

## 3. Probabilistic faults

A probabilistic fault is triggered according to a defined probability or distribution. Each run can produce a different sequence of events, even under the same overall configuration. This approach is useful for testing the system across many fault combinations and orderings, especially for rare faults or variable loads.

Examples:

- 1% of in-scope requests suffer random timeouts.
- Each message send has a 0.5% probability of delayed delivery or requiring retry.
- Each minute has a 0.02 probability of a brief disconnect.
- Dependency latency is drawn from a uniform distribution between 100–500 ms.
- During a long run, the probability of stopping an instance in each 10-minute window is set per the test model.

A probabilistic configuration must specify the unit of application, probability or distribution, intensity bounds, active duration, and sampling rules. Writing simply "random packet loss" or "random latency" is insufficient to reproduce or explain results.

### 3.1. Per-request Bernoulli faults

If each request has an independent probability `p` of receiving a fault, a Bernoulli model can be used to select affected requests. Across `N` requests, the expected number of faulted requests is:

\[
E[F] = Np
\]

The probability that zero requests receive a fault is:

\[
P(F=0) = (1-p)^N
\]

Therefore, the probability that at least one request receives a fault is:

\[
P(F\geq 1) = 1-(1-p)^N
\]

For example, if `p = 0.01` across 100 independent requests, the expected number of faults is 1; yet the probability of observing zero faults is still roughly 36.6%. Thus, a short run may not trigger any fault even when the configured probability is non-zero. Increasing request volume raises the probability of observing at least one fault.

The Bernoulli model is appropriate only if independence is a reasonable assumption. In reality, packet loss or dependency outages often happen in bursts, affecting multiple consecutive requests together. When simulating burst faults, use a correlated model or outage windows rather than treating every request as an independent trial.

### 3.2. Time-based probabilistic faults

Some faults are described by event frequency over time, such as the number of brief interruptions per hour. Assuming events arrive as a Poisson process with average rate \(\lambda\) events per unit time, the probability of at least one event within interval \(t\) is:

\[
P(F\geq 1\text{ in }t) = 1-e^{-\lambda t}
\]

For instance, a test model has an average rate of 2 interruptions per hour. Over 30 minutes, the probability of at least one event is \(1-e^{-1}\), approximately 63.2%. This is an illustrative statistical model, not a natural forecast if real data exhibits bursts, periodicity, or common causes.

### 3.3. Choosing distributions for fault intensity

For continuous variables such as latency or outage duration, select a distribution matching the objective. Examples:

- **Uniform:** all values within an interval have equal probability; useful for uniformly covering a chosen test range.
- **Normal:** values cluster around a mean; requires clamping or handling negative values if the quantity cannot be negative.
- **Log-normal:** fits certain positive, heavy-right-tailed quantities such as processing times or latencies with occasional very large outliers.
- **Exponential:** can model inter-arrival times between events in processes with a constant occurrence rate.

Do not pick a distribution merely because a tool supports it. Base the choice on operational data, the fault mechanism being simulated, or the experimental hypothesis. Without real data, explicitly label the distribution as an assumption and use it for sensitivity exploration rather than claiming it accurately represents production.

## 4. Comparing deterministic and probabilistic faults

| Criterion | Deterministic fault | Probabilistic fault |
|---|---|---|
| Trigger mechanism | Fixed trigger, timing, and parameters | Controlled probability, distribution, or random schedule |
| Event sequence | Repeatable under equivalent conditions | Can differ across runs |
| Best-fit objective | Verifying a specific behavior or reproducing a specific bug | Exploring combinations and behavior under variance |
| Debuggability | Usually easy to isolate root cause | Requires saving seed and injection decisions to explain |
| Result analysis | Direct comparison against expected criteria | Requires multiple runs or distribution analysis |
| Interpretation risk | Overgeneralizing from a single scenario | Mistaking a run that triggered zero faults for proof of resilience |

The two approaches are not mutually exclusive. A test program often uses deterministic faults first to verify mechanisms, then uses probabilistic faults to explore broader event schedules. When a probabilistic test uncovers a failure, the team should convert the failing event sequence into a deterministic replay to investigate and validate the fix.

## 5. Reproducibility, repeatability, and stability

These related terms need clear differentiation:

- **Repeatability:** the same team, using the same setup and nearly identical conditions, can repeat the test and obtain similar results.
- **Reproducibility:** another person or environment can use the saved description, configuration, and data to recreate the experiment and verify the results.
- **System reliability:** the system's ability to perform its required function under stated conditions for a specified period of time; this is the property under test.

A test can be repeatable without being reproducible if only the test author knows an undocumented manual configuration. A probabilistic fault may not yield the exact same sequence every run, yet remains reproducible at the distribution level if the same model, seed, and event-generation process are used. State clearly whether the goal is exact single-run replay or reproducing statistical properties across multiple runs.

## 6. Random seeds and limitations of seeding

A pseudorandom number generator (PRNG) produces a sequence of numbers from an initial state called a **seed**. With the same algorithm, version, and seed, the number sequence can be regenerated. This is a common way to make probabilistic tests repeatable.

Conceptual configuration example:

```yaml
fault_profile:
  mode: probabilistic
  algorithm: seeded-prng
  seed: 481516
  target: payment-dependency-test
  fault:
    type: request-timeout
    probability: 0.01
  duration: 15m
  scope: test-tenant-only
```

This is an illustrative structure, not syntax for a specific tool. Reports should record the PRNG algorithm and library version if they affect the generated sequence.

### 6.1. Same seed does not guarantee identical system behavior

In concurrent or distributed systems, the same seed does not always guarantee the exact same requests are impacted. The order of PRNG calls can shift due to:

- Different thread or coroutine execution order.
- Requests arriving on different schedules due to network or load generator timing.
- A code branch making an extra random call, shifting subsequent draws.
- Changes in worker or partition counts.
- Upgraded PRNG or library versions.
- Changes in scheduler timing, clocks, or message ordering.

Therefore, a seed is part of reproducibility evidence, not complete evidence on its own. For faults requiring exact debugging, also save a **fault decision log**: which request/operation ID was selected, fault type, parameters, start/end timestamps, and application outcome. This log can be used to replay the exact injection decisions without relying on PRNG call ordering.

### 6.2. Distinguishing seeds from input data

A seed controls the random number stream, but it does not recreate the entire environment. To reproduce a run, also save dataset version, workload profile, operation ordering, configuration, software versions, topology, and initial state. If a run uses different data or cache state, the same seed can yield different outcomes.

Do not publish seeds or tokens that could grant access to real environments if tooling combines seeds with secret data. Test seeds should never contain or encode credentials.

## 7. Records required to reproduce a fault injection run

A thorough experiment record must let another engineer answer: what was tested, what state the system was in, how the fault was applied, where results were measured, and how to re-run it.

| Information group | Fields to capture |
|---|---|
| Run identification | Run ID, operator, start/end times, objective, and hypothesis |
| Software | Commit/build, image digest, runtime, dependency versions, and test harness |
| Environment | Topology, region/zone, resources, network, quotas, and background service state |
| Configuration | Timeouts, retries, pools, circuit breakers, autoscaling, replication, and feature flags |
| Workload | Profile, arrival rate, concurrency, duration, data seed, and cohort IDs |
| Data | Dataset version, manifest, counts, checksums, initial state, and snapshot |
| Fault | Type, target, trigger, probability/distribution, intensity, scope, duration, and cleanup method |
| Randomness | Seed, PRNG algorithm, version, fault decision log, and event ordering if available |
| Observations | SLIs/SLOs, metrics, logs, traces, probes, clocks, and correlation IDs |
| Results | Observed failures, timing, impact, RTO/RPO, data discrepancies, and limitations |

For probabilistic tests, save both the distribution configuration and the actual generated events. Recording only `p=0.01` does not reveal which requests timed out in a specific run.

## 8. Establishing a baseline before fault injection

A baseline is the measurement taken while the system operates under defined normal conditions. It provides the reference point to determine the impact of fault injection.

Before injecting a fault:

1. Initialize the environment, versions, configuration, and data per the manifest.
2. Verify health checks, dependencies, and critical business flows are functioning.
3. Run the background workload for the defined warm-up period.
4. Record throughput, success rate, p50/p95/p99 latency, CPU, memory, pools, queues, replica lag, and business metrics.
5. Verify submitted, accepted, completed, failed, and pending operations reconcile properly.
6. Capture an initial state snapshot, store the run ID, and verify stop/cleanup conditions.

Do not start fault injection if the baseline is already degraded or has unexplained backlog. If the baseline is unstable, post-injection results will be difficult to attribute. Resolve or document limitations before proceeding.

### 8.1. Confirming initial state

Initial state must cover both application and data:

- Required instances and dependencies are in a ready state.
- Replicas, quorum, write permissions, and replication lag are within acceptable bounds.
- Queue depth, oldest message age, and consumer lag are recorded.
- No unplanned migrations, backups, deployments, or batch jobs are running.
- Test data passed invariant checks; transaction markers and oracles are stored.
- Probes, dashboards, logs, and traces are active; clocks are synchronized.

For some tests, a non-empty state is intentional—such as needing a background backlog to test drain behavior. In those cases, record the exact initial values and ensure they are recreated in comparative runs.

## 9. Designing experiments combining both fault types

An effective sequence uses deterministic faults to verify baseline mechanics, then probabilistic faults to explore variance and interactions.

### Step 1: State hypothesis and criteria

Example: "When the payment dependency increases in latency, the service must time out within bounds, not retry indefinitely, create no duplicate payments, and still meet SLOs for features independent of payment."

Specify SLIs/SLOs, functional scope, pass/fail criteria, and data invariants to check.

### Step 2: Measure baseline

Run the workload with fixed data and environment. Verify metrics and request reconciliation. Save a snapshot for comparison.

### Step 3: Inject deterministic fault

Introduce a fault with fixed target, trigger, intensity, and duration—for example, adding 800 ms latency to the dependency for 60 seconds. Observe timeouts, retries, circuit breakers, user latency, error rates, and data.

### Step 4: Recover and verify

Remove the fault, verify the dependency and service return to normal state, queues drain, transactions reconcile, and no duplicate side effects remain. Record recovery time and any deviations.

### Step 5: Run probabilistic faults

Once core mechanics are understood, use controlled probabilities or distributions to produce varied fault schedules. Choose seeds, run counts, and durations based on exploration goals. Save the seed and fault decision log for each run.

### Step 6: Reproduce anomalous cases

If a run uncovers a failure, extract the fault decision sequence, workload, operation IDs, and data state. Construct a deterministic replay with those exact critical events to reproduce the bug and verify the fix.

## 10. Example: fault injection for an order service

Suppose an order service calls a payment dependency, a database, and a message broker. The team wants to test timeouts, retries, idempotency, and the ability to keep lookup features working while payments degrade.

### 10.1. Baseline

The team prepares a dataset containing orders in `PENDING_PAYMENT`, `PAID`, and reconciling states. Every logical operation has an operation ID and an idempotency key; an independent oracle stores expected outcomes. Run the normal workload and record:

- Correct completion rate and p95/p99 latency of order creation.
- Success rate of lookup functionality independent of payment.
- Attempts per operation and retry rate.
- Connection pools, queue depth, consumer lag, and database latency.
- Order counts, payment references, and ledger entries after reconciliation.

Start only when the baseline is stable and no unresolved operations remain from prior runs.

### 10.2. Deterministic fault

Add 800 ms to every payment dependency response for 60 seconds, solely for test tenant traffic. The fault starts after the run marker is recorded. The goal is to check timeouts and circuit breakers.

Outcomes to observe:

- Do order-creation requests time out according to configuration?
- Do retries use backoff and stay bounded?
- Does the lookup flow continue meeting its SLO?
- Does one idempotency key create multiple payment references?
- Once the dependency recovers, are pending operations processed properly and do queues drain?

### 10.3. Probabilistic fault

In a separate run, configure a 1% probability that payment calls time out, with a saved seed. Repeat across multiple seeds to observe failures at different points in the operation sequence. If a bug appears only when a timeout occurs after the provider recorded the transaction but before the client received the response, preserve the event log and operation ID to replay that exact boundary.

The team must not conclude the system is safe just because one seed produced zero duplicate payments. Check how many faults actually fired, how many operations traversed the risky window, and results across multiple runs.

### 10.4. Reproducing the failure

Suppose one seed produces a case where payment was confirmed by the provider, yet the order service timed out before saving state. The team saves attempt IDs, idempotency keys, timestamps, provider references, message order, and the fault decision log. They then reconstruct the event sequence using a deterministic fault to confirm the bug and validate the deduplication fix.

## 11. Analyzing probabilistic test results

A single run is insufficient to characterize a probabilistic test. Report the number of runs, request count or exposure time, actual triggered faults, observed failures, and variance across runs.

For example, if the configured fault probability is 1% per request across only 50 requests, seeing zero faults is not strong evidence that the system is bug-free. Under an independent Bernoulli model, the probability of zero faults in 50 requests is:

\[
(1-0.01)^{50} \approx 60.5\%
\]

Thus, more than half of 50-request runs can trigger zero faults. To evaluate system response, ensure sufficient exposure or use deterministic tests first to verify mechanisms.

### 11.1. Reporting configured probability vs. actual counts

Always report both configured probability and actual counts. Example:

| Metric | Illustrative result |
|---|---:|
| Logical operations | 20,000 |
| Configured timeout probability | 1% per attempt |
| Actual attempts | 20,450 |
| Triggered faults | 207 |
| Affected logical operations | 203 |
| Unresolved operations past deadline | 0 |
| Duplicate side effects | 0 |

These figures illustrate reporting format only. Triggered faults can fluctuate around the expected value due to randomness. Distinguish affected attempts from affected logical operations because one operation may retry multiple times.

### 11.2. Multiple runs and confidence in conclusions

Running multiple seeds explores different sequences, though run counts must balance risk and cost. Log every run, including runs that triggered zero faults. Reporting only failing runs introduces selection bias.

When reporting failure rates, state trial counts and failures—such as 3 failures out of 10,000 fault-exposed operations. Binomial confidence intervals can express uncertainty; never report a percentage without its denominator. For rare events, small samples yield wide confidence intervals.

If the test involves correlated burst faults, do not apply independent binomial formulas for interpretation. Record the burst model or outage windows and analyze at the corresponding event unit.

## 12. Guardrails and scope control

Fault injection needs clear boundaries so experiments do not exceed authorized scope. Before running, define:

- Permitted environment, tenant, instance, or request group.
- Service owner and person responsible for stopping the test.
- Stop thresholds on error rate, latency, data integrity, or out-of-scope impact.
- Kill switch mechanism to immediately remove the fault.
- Maximum fault duration and auto-expiration behavior if the controller loses connectivity.
- Cleanup, data restoration, and post-test state verification procedures.
- Requirements for production testing if applicable, including approvals and blast-radius controls.

Never let the fault controller become an unstoppable dependency. Expiration mechanisms should fail safe if the control agent disconnects. Avoid faulting a scope wider than the target, and do not run faults concurrently with unplanned deployments, migrations, or maintenance.

## 13. Reproducibility and evidence checklist

Before marking an experiment reproducible, verify these information groups:

### Configuration and environment

- Build/commit, image, dependency, and test harness versions saved.
- Topology, replicas, region/zone, resources, and key configurations recorded.
- Dataset version, manifest, seed, and initial state restorable.
- Workload profile, arrival rate, concurrency, and duration fixed or clearly recorded.

### Fault profile

- Fault type, target, trigger, scope, intensity, and duration documented.
- For probabilistic faults: probability/distribution, sampling unit, seed, and PRNG algorithm saved.
- Fault decision log records actual triggered events.
- Timestamps, event order, and associated operation/attempt IDs captured.

### Observations and results

- Baseline verified prior to injection.
- SLIs/SLOs, metrics, logs, traces, and probes correlated via run/correlation IDs.
- Triggered fault count, affected operations, and final states reconciled.
- RTO/RPO, queue drain, lost/duplicated data, and side effects checked if in scope.
- Stop conditions, cleanup, and post-test state recorded.

## 14. Common mistakes

- **Calling a fault deterministic without locking target and timing:** impossible to know where or when the fault applied.
- **Writing only "random" without probability/distribution:** impossible to explain exposure or recreate the test.
- **Assuming the same seed always yields the same event sequence:** concurrency, PRNG call order, and library versions can shift sequences.
- **Saving only the seed without a fault decision log:** hard to replay the exact failing requests and ordering.
- **Using low probability in a short run and declaring pass:** the test may have triggered zero faults.
- **Confusing fault probability with failure rate:** a fault may trigger while the system handles it properly; measure failures separately.
- **Failing to distinguish request attempts from logical operations:** retries distort affected operation counts and duplicate side effects.
- **Skipping baseline establishment:** unclear whether degradation predated injection or resulted from it.
- **Changing environment between runs without logging:** results are no longer comparable.
- **Not stopping or cleaning up faults properly:** post-test state can contaminate subsequent runs.
- **Overgeneralizing from one scenario:** passing one deterministic fault does not prove all similar faults are safe.

## 15. Procedure for executing a reproducible fault injection test

1. **Select question and scope:** define the business flow, SLIs/SLOs, dependencies, and failure type to explore.
2. **Choose fault model:** use deterministic to verify specific behavior or probabilistic to explore variance; document rationale.
3. **Lock profile:** target, trigger, intensity, duration, probability/distribution, seed, scope, and cleanup.
4. **Prepare initial state:** versions, configs, workload, dataset, dependencies, queues, and replicas in defined states.
5. **Measure baseline:** verify health, SLIs, latency, throughput, data, and request reconciliation.
6. **Activate fault:** record timestamps, fault decisions, operation IDs, and actual scope.
7. **Observe response:** measure detection, isolation, fallback, retry, failover, error rate, backlog, and correctness.
8. **Remove fault and recover:** verify fault ended, dependencies normalized, queues drained, and data consistent.
9. **Reproduce if failures found:** use saved decision log or event sequence to build a deterministic replay.
10. **Report:** document results, run counts, exposure, seeds, limitations, and next actions.

Overall flow:

```mermaid
flowchart TD
    A[Select hypothesis and SLI/SLO] --> B[Choose deterministic or probabilistic]
    B --> C[Lock fault profile and seed]
    C --> D[Initialize environment, data, and workload]
    D --> E[Measure baseline and verify state]
    E --> F[Inject controlled fault]
    F --> G[Capture decision log and observe response]
    G --> H[Cleanup, recover, and reconcile]
    H --> I{Failure to reproduce?}
    I -->|Yes| J[Deterministically replay fault sequence]
    I -->|No| K[Report results and limitations]
    J --> K
```

## 16. Completion criteria and reporting

An auditable fault injection report must include:

- Hypothesis, business flow, and SLIs/SLOs under protection.
- Fault type and rationale for deterministic vs. probabilistic.
- Target, trigger, scope, intensity, duration, and cleanup method.
- For probabilistic faults: probability/distribution, sampling unit, seed, PRNG version, and actual fault count.
- Baseline, initial state, versions, configuration, workload, and dataset.
- Run ID, timestamps, operation/attempt IDs, fault decision log, and related telemetry.
- Counts of requests/operations sent, accepted, completed, failed, pending, and unresolved.
- Impact on SLIs/SLOs, data, retries, failover, RTO/RPO, and recovery duration.
- Run counts, fault exposures, observed failures, and statistical limitations.
- Cleanup verification, final state, and reproduction steps for any bugs found.

Conclusions must clearly distinguish "fault was triggered," "failure was observed," and "service continued meeting targets." If fault probability was 1% and the run triggered zero faults, that result cannot be used to claim fault tolerance was tested. If a fault triggered without causing a failure, document evidence showing which protection mechanism succeeded.

Deterministic and probabilistic faults complement each other. Deterministic faults verify clear scenarios and create a replay path for debugging; probabilistic faults explore variance and unpredictable event combinations. By thoroughly saving environment details, initial state, workload, seeds, injection decisions, and telemetry, teams can reproduce anomalies, compare fixes, and draw well-founded conclusions about system reliability.
