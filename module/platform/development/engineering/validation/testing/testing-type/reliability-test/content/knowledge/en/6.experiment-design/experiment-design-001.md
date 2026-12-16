# Formulating Hypotheses on Behavior Before, During, and After an Incident

A valuable reliability test needs to answer a verifiable question: when a fault condition occurs, which functions will the system maintain, how will it degrade, how will it detect and respond, and how long will it take to recover to a steady state? Simply stating "the system must tolerate faults" gives the team no criteria for choosing how to inject faults, identifying which signals to observe, or concluding whether the test passed or failed.

Experiment design starts with a clear hypothesis about behavior **before, during, and after an incident**. The hypothesis is grounded in architecture, SLIs/SLOs, dependencies, redundancy mechanisms, RTO/RPO, and business requirements. The team then defines the initial steady state, test conditions, impact scope, observed signals, stop conditions, recovery procedures, and required evidence.

This lesson belongs to the **Experiment Design** chapter of the **reliability testing** module. It focuses on writing falsifiable or confirmable hypotheses, organizing safe experiments, and analyzing system behavior across the full incident lifecycle.

## 1. What Is a Reliability Testing Hypothesis?

A hypothesis is a statement predicting observable system behavior when a specific condition occurs. A good hypothesis clearly states:

- **Trigger condition:** what fault or change will be introduced, such as a dependency timeout, a stopped replica, or increased network latency.
- **Scope:** which service, endpoint, tenant, traffic percentage, node, or zone is affected.
- **Expected behavior:** how the system continues serving, fails over, bounds retries, degrades gracefully, or rejects requests safely.
- **Metrics and evidence:** which SLIs, metrics, logs, traces, orchestration events, and data checks are used for evaluation.
- **Acceptance criteria:** the quantitative thresholds or business conditions that must be satisfied.
- **Falsification and stop conditions:** what signs show the hypothesis is wrong or require stopping the experiment to protect the environment.

For example, the statement "the circuit breaker works well" is not a sufficiently clear hypothesis. Instead, you can write:

> When the inventory service times out for 3 minutes on 10% of test traffic, the order service opens the circuit breaker within the configured threshold, keeps order completion rates within the degraded-mode target, creates no duplicate orders, and restores the ordering flow after the dependency recovers.

This hypothesis can be tested using circuit breaker trip time, error rate, latency, retry count, newly created order count, and post-recovery state. If any condition is not met, the team has data to determine which assumption needs revision.

A hypothesis does not need to assert a guaranteed outcome upfront. It needs to describe a prediction specific enough that the results can confirm it, reject it, or show that evidence is insufficient.

## 2. Analyzing Behavior Across Three Phases

A reliability experiment should examine three consecutive phases. Observing only the fault injection period can miss issues accumulating before the incident or faults persisting after the fault condition is removed.

### 2.1. Before the Incident: Steady State and Baseline Conditions

Before injecting a fault, the system must be in a sufficiently stable state to serve as a baseline. The team needs to verify:

- Critical services and dependencies are healthy.
- Representative business journeys work properly, not just process-level health checks.
- Success rate, latency, throughput, and saturation are within the baseline range.
- Queue depth, consumer lag, connection pools, and resources are not growing abnormally.
- Test data is reconcilable; business invariants are satisfied.
- Monitoring, alerts, logs, traces, and timestamps are functioning.
- Load, versions, configuration, and topology are recorded.
- Stop conditions, operators, and recovery procedures are ready.

**Steady state** is the operating state used as a reference baseline. It does not necessarily mean every metric is flat; real load can fluctuate. What matters is that signals remain within the defined normal band and show no degradation trend that would confound the test results.

The baseline should include both technical and business signals. For example, an API may have low CPU and good latency while successful order creation is low due to logic or data errors. Therefore, measurements must combine the user perspective with internal metrics.

### 2.2. During the Incident: Response and Containment of Propagation

When the fault condition is injected, the team observes how the system detects, responds, and protects other components.

Questions to ask include:

- How long does it take monitoring to detect abnormal signals?
- Are alerts fired at the right thresholds and routed to the right people?
- Do timeouts, retries, backoff, jitter, and circuit breakers operate as designed?
- Does the load balancer or scheduler shift traffic away from the faulty component?
- Do remaining replicas have enough capacity when absorbing additional load?
- Does backpressure or load shedding protect critical functions?
- Do users see clear status messages and can they retry safely?
- Are there duplicate writes, data loss, out-of-order updates, or partial updates?
- Does the fault propagate to other services or failure domains?

Timestamps should be recorded for key milestones: impact start, detected, alert fired, acknowledged, first effective action, mitigated, and service restored. Recording these milestones allows calculating detection, response, mitigation, and recovery times later.

During this phase, the team compares observed signals against acceptance criteria and stop conditions. If the system crosses safety thresholds, data is at risk of corruption, or test traffic begins affecting out-of-scope tenants, the experiment must stop according to the defined procedure.

### 2.3. After the Incident: Recovery and Verification

Removing fault injection does not mean the experiment is finished. After the fault condition ends, the system may still have backlogs, retries, replica lag, stale connections, unreconciled data, or temporary configuration changes.

You need to verify:

- Dependencies have returned to normal and connections are safely re-established.
- Circuit breakers transition states properly; retries do not trigger a secondary overload wave.
- Queues and backlogs drain within limits; consumer lag returns to target.
- Data is not lost, duplicated, or corrupted; pending transactions are reconciled.
- Replicas and data copies converge according to consistency rules.
- Business journeys meet SLIs/SLOs and remain stable throughout the validation window.
- Failback or topology restoration does not cause split-brain or unintended concurrent writes.
- Actual RTO/RPO is calculated from timestamps and recovery data.
- All temporary changes made during the experiment have been reverted or clearly documented.

**Recovery validation** must be based on business behavior and data evidence. A green health check only indicates that a component passed that specific check; it does not prove users can complete their journeys or that data is consistent.

## 3. Structure of a Testable Hypothesis

You can use the following template to write a hypothesis:

> When **[fault condition]** occurs under **[scope and load]**, the system **[expected behavior]**, keeping **[SLI or invariant]** within **[threshold]**, and after the fault is removed will **[recovery condition]** within **[time target]**.

A hypothesis should include the following components:

| Component | Question | Example |
|---|---|---|
| Trigger | What condition are we creating or simulating? | Inventory API times out for 3 minutes |
| Scope | Where does the impact apply? | 10% of traffic for a test tenant |
| Load | What load condition is used? | Load representative of peak hours |
| Expected behavior | How is the system predicted to react? | Circuit breaker opens; requests are handled in degraded mode |
| SLI/invariant | What must be preserved? | No duplicate orders created; completion rate stays within target |
| Guardrail | What must not be breached? | No impact on other tenants; no unconfirmed transactions accepted |
| Recovery | When the fault is removed, what must happen? | Backlog drains, orders reconcile, latency returns to baseline |
| Time target | How quickly must it recover? | Within the approved RTO |
| Evidence | What data is used to draw conclusions? | Metrics, traces, logs, transaction audit, and timeline |

Distinguish **expected behavior** from **acceptance criteria**. Expected behavior describes what the team predicts; acceptance criteria define the measurable conditions used to decide pass or fail. For instance, the prediction "bounded retries" must be translated into a criterion such as "no more than N retries per request within window T," based on system configuration and requirements.

## 4. Deriving Hypotheses from Requirements and Failure Modes

Hypotheses should originate from service requirements and realistic failure modes—do not pick faults at random simply because a tool can inject them.

A useful workflow:

1. Select a critical user journey.
2. Identify the relevant SLIs/SLOs, RTO/RPO, and data invariants.
3. Map the dependencies and failure domains of the journey.
4. Select failure modes that could violate requirements.
5. Write predictions for behavior before, during, and after the fault.
6. Define measurement signals and acceptance thresholds.
7. Define stop conditions and recovery procedures.
8. Check whether the hypothesis can be confirmed or rejected using the collected data.

Example for a payment service:

- **Requirement:** never record a successful payment when the provider has not confirmed it.
- **Failure mode:** the payment provider times out after receiving the request but before the client receives the response.
- **Risk:** client retries may create duplicate charges or put orders into an invalid state.
- **Hypothesis:** the same idempotency key creates at most one charge; orders without a confirmed result remain in a pending/unknown state; when the provider recovers, the system reconciles and moves orders to the correct state.
- **Evidence:** payment transaction IDs, idempotency keys, request/response logs, callbacks, order states, and reconciliation results.

This hypothesis tests both the fault window and post-dependency recovery. If you only verify that the API returns a timeout, the team does not know whether the transaction was already processed by the provider.

## 5. Selecting Signals and Acceptance Criteria

An experiment must measure the exact properties addressed by the hypothesis. Do not collect large volumes of metrics without knowing which ones determine the conclusion.

### 5.1. User-Facing Signals

- Journey completion rate.
- Valid request success rate.
- p50, p95, and p99 latency by endpoint or journey.
- Client-observable timeout and error rates.
- Number of pending, rejected, or retried transactions.
- Correctness of business outcomes.

### 5.2. Internal System Signals

- CPU, memory, disk I/O, network throughput, and packet loss.
- Thread pools, connection pools, file descriptors, and process counts.
- Queue depth, consumer lag, retry count, and dead-letter queue count.
- Circuit breaker state, timeouts, rate limits, and load shedding.
- Replica health, replication lag, quorum, and failover events.
- Metrics from dependencies and external services.

### 5.3. Data and Recovery Evidence

- Transaction IDs, idempotency keys, and audit logs.
- Record counts before and after the experiment.
- Business invariants and reconciliation results.
- Checkpoints, log sequence numbers, or message offsets where applicable.
- Timestamps for incident onset, detection, failover, recovery, and first successful transaction.
- RTO/RPO measurement results.

Acceptance criteria should be specific. For example:

- Order journey completion rate is not lower than the approved test threshold.
- p95 does not exceed the degraded-mode target.
- Retries stay within limits and do not cause a retry storm.
- No duplicate transactions exist for the same idempotency key.
- No payments are confirmed without provider confirmation.
- After removing the fault, backlog returns to target levels and data is reconciled.
- Critical journeys recover within RTO; data loss does not exceed RPO.

Thresholds must come from agreed SLOs, business requirements, or test plans. Do not treat illustrative examples in documentation as default production commitments.

## 6. Distinguishing Hypotheses, Assumptions, and Stop Conditions

These three statement types serve distinct roles:

- **Hypothesis:** what the team predicts and wants to verify.
- **Assumption:** what is taken as true for designing the experiment, e.g., test traffic is isolated or the dependency simulator accurately reflects system timeouts.
- **Stop condition (abort/stop condition):** a mandatory condition to halt the experiment to protect users, data, or the environment.

Example:

| Type | Statement |
|---|---|
| Hypothesis | Stopping one replica does not push the order completion rate past the defined error threshold |
| Assumption | Three replicas are distributed across three separate hosts |
| Acceptance criterion | The two remaining replicas continue serving; latency and error rate stay within target |
| Stop condition | Remaining replicas approach unsafe saturation or duplicate order writes are detected |

Stop conditions must be defined before starting. Waiting until the system becomes unstable to decide when to stop can widen the impact beyond what was planned.

Common guardrails include:

- Error rate exceeds a safe threshold for a specified duration.
- Payment or core data-write journeys produce incorrect results.
- Remaining replicas lack capacity or show signs of cascading failure.
- Test traffic escapes the allowed tenant, namespace, or zone.
- Out-of-scope production dependencies are affected.
- Fault injection cannot be reverted according to procedure.
- Operators lose observability or communication.

## 7. Designing Control Groups and Controlling Confounders

When possible, keep a non-injected flow or group as a **control**. Comparing the **treatment** group with the control helps separate fault-injection impact from natural variations such as load increases, concurrent deployments, or external dependency fluctuations.

For example, 10% of a test tenant's traffic goes through a dependency simulator with added latency, while the remaining traffic uses the normal dependency. If the treatment group shows increased latency while the control stays stable, the hypothesis about dependency impact gains stronger evidence.

However, a control group is not always feasible:

- Host-level or zone-level faults may affect all workloads in the same failure domain.
- A data experiment may be unsafe if sharing a database.
- Treatment and control traffic may not be equivalent across endpoints, tenants, or request sizes.
- Groups may share caches, connection pools, or queues, causing impact to spill over to the control.

If no control is available, you can use a pre-experiment baseline, an equivalent staging environment, or repeated runs under identical conditions. Comparison limitations must be clearly documented.

To reduce confounding factors:

- Avoid changing multiple components at once if the goal is to isolate the impact of a single fault.
- Record deployments, autoscaling events, batch jobs, backups, traffic spikes, and operational actions during the test window.
- Keep configuration, load, and data consistent across runs when comparison is required.
- Repeat the experiment enough times to assess stability, if the environment permits.
- Document discrepancies between runs rather than ignoring them.

## 8. Execution Sequence for a Reliability Experiment

An experiment can be organized into the following steps:

### Step 1: Preparation

- Select the user journey and failure mode.
- Write the before–during–after hypothesis.
- Lock in SLIs/SLOs, invariants, RTO/RPO, and acceptance criteria.
- Identify the environment, tenant, traffic, dependencies, and operators.
- Prepare fault injection, dashboards, logs, traces, and rollback/removal mechanisms.
- Verify stop conditions and the recovery runbook.

### Step 2: Verify Baseline

- Execute the normal business journey.
- Record metrics and data state.
- Confirm the system is stable within the observation window.
- Confirm no other events are confounding the experiment.
- Save versions, configuration, and timestamps.

### Step 3: Controlled Fault Injection

- Start with the smallest scope capable of testing the hypothesis.
- Inject only the planned fault; do not introduce unplanned faults.
- Record the start timestamp and confirm the fault has actually taken effect.
- Monitor guardrails continuously.
- Do not expand the scope while results are unclear or safety signals fail.

### Step 4: Observe During the Incident

- Compare metrics against the steady state.
- Record detection, alert, and response timestamps.
- Check timeouts, retries, circuit breakers, failover, and degraded mode.
- Check the impact on dependencies and related services.
- Inspect data, in-flight requests, and queues.

### Step 5: Remove Fault and Recover

- Remove fault injection in the planned sequence.
- Verify dependencies return to normal.
- Monitor retries and backlogs.
- Reconcile data, replicas, and transactions.
- Verify the user journey recovers stably.
- Measure RTO/RPO if required by the scenario.

### Step 6: Conclude and Archive Evidence

- Classify the hypothesis: confirmed, rejected, or inconclusive.
- State the actual conditions executed and any deviations from the plan.
- Save metrics, logs, traces, timelines, configurations, and reconciliation results.
- Record findings, risk levels, and follow-up improvement actions.
- Revert temporary changes and confirm the environment is safe.

## 9. Complete Example: Dependency Timeout Before, During, and After an Incident

Suppose the order service calls the inventory service to confirm stock. The team wants to verify that when the inventory service is slow, the system does not hold resources indefinitely and does not create invalid orders.

**Hypothesis**

When the inventory service times out for 3 minutes on 10% of the test tenant's traffic, the order service bounds timeouts and retries, opens the circuit breaker as configured, maintains user behavior within degraded-mode targets, and creates no duplicate orders. After the dependency recovers, pending requests are processed or return reconcilable statuses; the ordering journey returns to baseline within the defined RTO.

**Before the Incident**

- Three order service replicas are healthy.
- Inventory simulator responds normally.
- Representative load and baseline SLIs are recorded.
- Order counts, transaction IDs, and inventory states are reconcilable.
- Dashboards show latency, timeouts, retries, circuit breaker state, and resource usage.
- The test tenant is isolated.

**During the Incident**

- Inject timeout into the inventory simulator.
- Record when the fault takes effect.
- Monitor request success, p95, retry count, circuit breaker state, thread pools, and connection pools.
- Verify users receive appropriate status responses and do not receive success confirmations when inventory is unconfirmed.
- Stop the experiment if errors breach guardrails or duplicate orders occur.

**After the Incident**

- Remove the timeout.
- Verify the circuit breaker recovers and retries return to normal limits.
- Process pending requests according to policy.
- Reconcile orders, reservations, and inventory.
- Verify the ordering journey remains stable during the validation window.
- Record the elapsed time from impact start to service restored and compare against RTO.

**Possible Conclusions**

- **Confirmed:** all criteria are met, data is accurate, and recovery completes within target.
- **Rejected:** retries exhaust the thread pool or an order is confirmed while inventory status is unknown.
- **Inconclusive:** the fault simulator fails to generate timeouts as expected or traces are missing to determine how far requests progressed.

## 10. Experiment Specification Template

The following YAML template illustrates how to document the hypothesis and all three phases. Values are illustrative only and must be replaced with thresholds approved for your environment.

~~~yaml
experiment_id: REL-EXP-ORDER-001
title: Inventory dependency timeout
objective: Verify order flow behavior before, during, and after dependency failure

hypothesis:
  trigger: Inventory service times out for 3 minutes
  scope: 10 percent of traffic from an isolated test tenant
  expected_during:
    - Order requests use bounded timeout and retry
    - Circuit breaker follows the configured policy
    - Unconfirmed inventory is not reported as confirmed
    - No duplicate order is created
  expected_after:
    - Pending requests are reconciled safely
    - Queue and resource usage return to baseline
    - Critical order journey is stable within the approved recovery target

before:
  steady_state_window: 10m
  checks:
    - All order replicas are healthy
    - Inventory simulator responds normally
    - Baseline SLI and resource metrics are recorded
    - Test data and transaction IDs are reconcilable

during:
  injection:
    target: inventory-simulator
    fault: timeout
    duration: 3m
    traffic_scope: test-tenant
  observations:
    - order_success_rate
    - order_latency_p95
    - inventory_timeout_rate
    - retry_count
    - circuit_breaker_state
    - thread_pool_usage
    - connection_pool_usage
    - duplicate_order_count

after:
  recovery:
    - Remove injected timeout
    - Verify dependency health
    - Reconcile pending requests and inventory reservations
    - Verify order journey and data invariants
  acceptance:
    - SLI remains within the approved degraded-mode target
    - No duplicate order or invalid inventory confirmation
    - Service returns to stable baseline within the approved RTO

guardrails:
  stop_conditions:
    - Critical error rate exceeds the approved threshold
    - Duplicate order or data inconsistency is detected
    - Traffic escapes the isolated test tenant
    - Remaining replicas approach unsafe saturation

evidence:
  - Metrics and dashboard snapshots
  - Logs and distributed traces
  - Fault injection timestamps
  - Order and inventory reconciliation
  - Experiment configuration and run identifier

result:
  hypothesis_status: pending
  findings: []
  follow_up_actions: []
~~~

The template separates `before`, `during`, and `after` so readers know what to prepare, observe, and verify. The `result` field is populated only after the experiment finishes; never mark a hypothesis confirmed simply because fault injection executed successfully.

## 11. Concluding: Confirmed, Rejected, or Inconclusive

An experiment does not have only pass/fail outcomes. There are three useful conclusions:

| Conclusion | When to Use | Next Action |
|---|---|---|
| Confirmed | Test conditions were created properly, signals were sufficient, and all critical criteria were met | Archive evidence, document validated scope, and maintain periodic testing |
| Rejected | Experiment was valid, but observed behavior differed from the hypothesis or violated criteria | Analyze root cause, update design/runbook, and re-run after fixes |
| Inconclusive | Fault was not injected properly, data was missing, confounders were major, or test conditions were unrepresentative | Fix measurement or experiment design; do not conclude the system is safe |

If one criterion passes while another fails, record results per criterion. For example, if failover succeeds but post-failover data has discrepancies, the availability hypothesis may be partially confirmed while the integrity hypothesis is rejected. Do not collapse all outcomes into a single pass label.

Conclusions must also state limitations: environment, version, topology, load, traffic ratio, fault type, duration, repetition count, and simulated dependencies. A staging test does not prove all of production can withstand every type of incident.

## 12. Common Mistakes When Formulating Hypotheses

- **Overly broad hypotheses:** "The system will be stable" without metrics or pass criteria.
- **Describing only in-fault behavior:** ignoring initial state, detection, and post-fault recovery.
- **Not defining steady state:** an already-degraded baseline renders comparisons meaningless.
- **Confusing fault injection with actual impact:** a tool reporting successful injection does not prove user requests hit that fault path.
- **No guardrails:** the experiment may spill out of scope or cause unacceptable impact.
- **Measuring too many metrics without SLIs:** the team has infrastructure data but does not know whether user journeys succeeded.
- **Skipping data checks:** a timed-out request may have been processed server-side; retries may create duplicate transactions.
- **Ending immediately upon fault removal:** backlogs, retries, replica lag, and pending data may still remain.
- **Not controlling confounders:** concurrent deployments or batch jobs can skew conclusions.
- **Setting thresholds after viewing results:** criteria must be agreed upon beforehand to avoid tailoring them to desired outcomes.
- **Overgeneralizing beyond scope:** a single experiment does not prove every dependency or failure domain is safe.

## 13. Pre- and Post-Experiment Checklist

- [ ] Selected user journey and failure mode relevant to requirements.
- [ ] Hypothesis describes trigger, scope, expected behavior, and recovery conditions.
- [ ] Defined SLIs/SLOs, invariants, RTO/RPO, and acceptance criteria.
- [ ] Verified steady state and recorded baseline.
- [ ] Recorded versions, configurations, load, topology, and test data.
- [ ] Fault injection has a clear scope and can be removed.
- [ ] Control or comparison method is defined where applicable.
- [ ] Stop conditions and personnel authorized to stop are identified.
- [ ] Monitoring, alerts, logs, traces, and timestamps are functioning.
- [ ] Observed detection, response, retries, failover, and propagation during the fault.
- [ ] Checked backlog, consistency, transactions, and business journeys after the fault.
- [ ] Measured RTO/RPO when the scenario requires recovery.
- [ ] Conclusion records confirmed/rejected/inconclusive with evidence and limitations.
- [ ] Temporary changes are reverted and the environment returned to a safe state.

## 14. Key Takeaways

A good reliability hypothesis predicts observable behavior before, during, and after a fault condition. Before the incident, the team verifies steady state and baseline. During the incident, the team observes detection, response, propagation containment, business behavior, and data. After the incident, the team verifies dependencies, backlogs, consistency, user journeys, and RTO/RPO.

Hypotheses must be paired with acceptance criteria, guardrails, stop conditions, and evidence. Results only confirm or reject behavior within the tested scope; all limitations and unverified assumptions must be clearly recorded to guide subsequent experiments.
