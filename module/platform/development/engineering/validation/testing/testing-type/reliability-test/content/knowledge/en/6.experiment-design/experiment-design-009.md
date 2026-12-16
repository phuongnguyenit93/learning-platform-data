# Defining Stop Conditions, Fault Cleanup, and Returning the Environment to Initial State

## Objectives

A reliability testing experiment does not end when the fault generation tool reports completion. Fault injection can leave behind altered configurations, stopped instances, lingering network rules, backlogged messages, unreconciled test data, or occupied resources. If the environment is not restored in a controlled manner, the next run may produce wrong results; worse, test faults can continue affecting real users or other teams.

Therefore, before starting an experiment, the team must define three things:

- **Stop conditions:** when the experiment finishes normally, when it must abort early, and which signals mandate an emergency stop.
- **Fault cleanup:** how to remove faults, restore configuration, and verify affected components have returned to a safe state.
- **Environment restoration:** how to return data, infrastructure, queues, connections, access permissions, and operational state to the defined baseline.

This lesson belongs to the **Experiment Design** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It connects these steps to SLIs/SLOs, fault injection, failover, soak testing, and RTO/RPO recovery verification. The goal is ensuring an experiment can stop safely, conclude with evidence, and leave zero uncontrolled side effects.

## 1. Distinguishing Completion, Early Abort, and Emergency Stop

Not every termination carries the same meaning. Plans must distinguish at least three states.

| Status | Meaning | Example |
|---|---|---|
| Normal completion (`completed`) | Planned duration or sample count reached with sufficient data to evaluate | Ran full 60 minutes, collected full metrics, and completed recovery steps |
| Early abort (`aborted`) | Experiment actively terminated because test conditions became invalid or safety thresholds were hit | Misconfigured load generator, missing telemetry, error rate exceeded allowed limit |
| Emergency stop (`emergency stop`) | Immediate halting of ongoing impact required to protect users, data, or infrastructure | Fault escaped scope, real data at risk of destruction, production system affected |

An early abort is not necessarily a technical failure. If stop conditions were defined upfront and triggered accurately, aborting the experiment demonstrates the protection mechanism working as intended. However, test data may be insufficient to evaluate the original hypothesis.

Avoid using a generic status like "stopped" for everything. Reports must state the reason, timestamp, triggering person or mechanism, collected data, and post-stop environment state.

## 2. Defining Stop Conditions Before Execution

Stop conditions must be agreed upon before enabling load or injecting faults. Never wait until the system suffers severe impact to decide which limits are unacceptable.

Each condition should specify:

1. **Signal:** which metric, log, alert, data state, or event is monitored.
2. **Threshold:** trigger value or rule.
3. **Duration:** how long the threshold must be breached, or whether immediate stop is required.
4. **Scope:** whether it applies to one component, one tenant, one zone, or the entire experiment.
5. **Action:** stop load generation, remove faults, cancel jobs, isolate components, or trigger recovery procedures.
6. **Responsible person/mechanism:** who holds stop authority and which signals trigger automatic stops.
7. **Evidence:** how stop reason and timestamp are recorded.

### Common Stop Condition Categories

| Category | Example Signal | Action |
|---|---|---|
| User impact | Error rate or latency exceeds safe limit | Halt faults or test load; prioritize service recovery |
| Impact scope | Fault affects unintended tenant, zone, or out-of-scope component | Stop immediately and remove fault |
| Data | Data loss, duplicate writes, or discrepancies beyond limits detected | Halt test writes, preserve evidence, and start reconciliation |
| Infrastructure | CPU, memory, disk, connections, or network approach dangerous limits | Reduce or stop load; release resources per plan |
| Test safety | Kill switch unresponsive; observer loses contact | Halt experiment and return faults to safe state |
| Measurement quality | Load generator, metric pipeline, or clock fails | Stop or mark run invalid |
| Duration | Test duration expires or allowed window ends | Conclude per procedure and clean up |

Thresholds should rest on baselines, SLOs, operational limits, and acceptable impact levels. For example, a test might abort if error ratio exceeds 5% across two consecutive 1-minute windows; yet if real data corruption is detected, do not wait for two windows. These values are examples only and must be approved for your specific environment.

### Distinguishing Warning Thresholds from Stop Thresholds

- **Warning threshold:** signals closer observation is needed or prepares to reduce intensity.
- **Throttle threshold:** triggers reducing concurrency, request rate, or fault intensity.
- **Stop threshold:** requires halting experimental impact generation.
- **Emergency threshold:** requires immediate protective action, even before full evidence is collected.

Using the same value for every threshold causes teams to stop too late or react too sensitively. Place warning levels ahead of stop levels, apply hysteresis where appropriate, and define exceptions requiring immediate halting.

## 3. Building Reliable Kill Switches and Stop Mechanisms

A kill switch is a mechanism enabling rapid termination of an experiment or fault type. It must be designed, tested, and monitored as a critical component of the experiment.

An effective kill switch must:

- Be easy to locate and trigger by authorized operators.
- Carry proper permissions without depending on the faulted component whenever avoidable.
- Halt generation of new impact, e.g., stop issuing new requests or applying faults to new instances.
- Remove or disable active faults.
- Log who triggered it, timestamp, and reason.
- Provide post-execution state confirmation.
- Include a manual fallback path if automated controls stop responding.

Do not implement a kill switch solely as an endpoint inside the very service being slowed or stopped. If that service becomes unresponsive, the stop mechanism may fail too. For infrastructure experiments, maintain an independent control path and ensure monitors have authority to stop from the appropriate control plane.

### Layered Stopping

Stop actions can be separated into layers:

1. Stop issuing new workload.
2. Stop expanding fault scope.
3. Halt or cancel unstarted test tasks.
4. Remove active faults.
5. Shift traffic or components to a safe serving mode.
6. Reconcile in-flight transactions.
7. Verify SLIs and environment state have stabilized.

Exact order depends on the fault type. For example, with a network rule blocking the database, remove the rule before asking the application to verify connections. In a load test, stop the generator first, then let in-flight requests finish or time out per deadlines.

### Testing the Kill Switch Before the Experiment

Never assume a kill switch works merely because documentation exists. Before running high-impact experiments, verify in a safe environment that:

- Operators can trigger it.
- The system halts new impact generation.
- Faults are removed or shifted to safe states.
- Actions are logged.
- Monitors can confirm post-stop state.
- Fallback paths work if the primary mechanism stops responding.

If a kill switch has not been verified, restrict experiments to scopes recoverable via confirmed methods or hold off on fault injection.

## 4. Defining Stop Scope and Bounding Impact

A fault can target an instance, a partition, a tenant, a zone, or the entire system. Stop conditions must state explicitly which scope may be impacted and which must remain protected.

For example, an experiment targets 1 of 5 application instances. If telemetry shows the remaining 4 instances are also degraded or the fault spills into a shared database, stop conditions must activate.

Specify:

- List of resources permitted to be affected.
- Labels or identifiers distinguishing test resources.
- Maximum number of instances, workers, or partitions affected concurrently.
- Tenants, accounts, and data authorized for use.
- Zones, subnets, and endpoints permitted to change.
- Shared resources strictly off-limits.
- Checks confirming faults stay within bounds.

In shared environments, use dedicated namespaces, tenants, or resource groups when architecture permits. Identify target resources explicitly beforehand; avoid broad patterns or queries that might accidentally match unintended resources.

### Blast Radius

Blast radius is the maximum scope of impact from an incident or experiment. Estimate upfront:

- Number of users or tenants potentially affected.
- Number of requests/tasks potentially disrupted.
- Data potentially altered.
- Dependent components potentially receiving extra load.
- Other regions or systems potentially impacted indirectly.
- Maximum time required to remove impact.

Blast radius controls may cap concurrency, traffic ratio, fault duration, instance counts, partition counts, and test data volume. A fault affecting just 1% of traffic can still cause major damage if that 1% consists of critical financial transactions; weigh both scale and business criticality.

## 5. Planning Cleanup for Each Fault Type

Cleanup is not a generic one-size-fits-all operation. Each fault type needs specific removal, verification, and state-remediation steps.

| Fault Type | Removal Action | Post-Removal Verification |
|---|---|---|
| Added latency or packet loss | Disable rule or proxy injection | Latency, retransmissions, and error ratio return to normal bands |
| Blocked connectivity | Delete blocking rule; restore routes or policies | New and existing connections work as designed |
| Stopped instance/worker | Restart or replace instance per procedure | Health, capacity, consumers, and pending tasks |
| Increased load | Stop load generator and cancel scheduled load | New requests stop arriving; in-flight requests finish safely |
| Slowed database/replica | Remove fault at test layer | Replication lag, query latency, and connection pools checked |
| Disconnected broker/consumer | Restore connection or consumer | Queue drain, redelivery, dead-letter queues, and duplicate effects |
| Error responses returned | Disable mock or fault rule | Normal responses; valid data processed |
| Configuration changes | Restore saved configuration version | Config diff shows no unexpected changes remaining |

For every fault, save pre-fault state and exact restoration steps. Never rely on operator memory to know which rules were added or which values must be restored.

### Cleanup in Reverse Dependency Order

When an experiment introduces layered impacts, cleanup often reverses setup order to avoid leaving dangling dependencies.

Example:

1. Stop the load generator to stop adding new work.
2. Stop expanding faults or impacting additional instances.
3. Remove network or dependency faults.
4. Restore instances/workers and connectivity.
5. Allow backlogs to drain within safe limits.
6. Reconcile data and transaction states.
7. Restore environment configuration and verify baseline.

This order is illustrative only. If a fault hits the control plane or storage, design dedicated steps ensuring cleanup does not depend on the failing component. Every plan needs a clear sequence plus pre- and post-conditions per step.

## 6. Making Cleanup Repeatable and Safe

Cleanup can be interrupted mid-way: tools lose connectivity, operator sessions close, controllers crash, or the environment hits another error. Therefore, design cleanup steps so they can be re-executed safely without introducing new side effects.

### Idempotent Cleanup

An idempotent cleanup operation can run repeatedly and still produce the same final state. Examples:

- Delete a fault rule if present; if already absent, confirm no rule remains.
- Reset a configuration to its saved baseline value rather than applying relative increments/decrements repeatedly.
- Ensure the desired worker count is running rather than spawning more indefinitely.
- Mark test tasks reconciled using unique identifiers.
- Confirm a resource is released before re-attempting release.

Avoid ambiguous relative reversals like "add one replica" when you do not know whether the previous step already added one. Save pre-experiment desired state and restore that exact state.

### Saving Experiment State and Logs

Before injecting faults, save:

- Experiment ID and owner.
- Start timestamp and expiration deadline.
- Authorized target resources.
- Baseline configuration or configuration version.
- Fault ID, fault type, and parameters.
- Status of each setup step.
- Cleanup plan and execution status.
- Created test data and reconciliation method.

Each action should record confirmation results. If a step fails, experiment status must clearly reflect cleanup pending, failed, or requiring manual intervention. Never mark completion simply because the controller process exited.

### Leases and TTLs for Temporary Faults

For certain faults, leases or TTLs can auto-expire faults after a deadline. This reduces the risk of persistent faults if the controller loses connectivity.

However, TTLs do not replace cleanup:

- The system may need extra time to recover after expiration.
- Auto-expiring rules may not restore altered data or configurations.
- Clocks, control planes, or agents may malfunction.
- Stopped resources may not restart automatically.
- Generated tasks or messages may remain backlogged.

When using TTLs, verify the fault truly expired and the environment recovered. Also configure alerts if leases near expiration or fail renewal.

## 7. Cleaning Up Data, Queues, and Transaction States

Returning an environment to baseline goes beyond restoring infrastructure. Fault injection can alter business and data states.

### Classifying Post-Experiment Data

- **Valid test data:** may be kept if allowed by plan and clearly tagged.
- **Temporary test data:** must be deleted per cleanup policy.
- **Unknown-outcome transactions:** must query authoritative sources and reconcile before retrying or deleting.
- **Intentionally induced error data:** must be isolated, archived as evidence, and excluded from normal business flows.
- **Unintentionally affected real data:** must preserve evidence, trigger incident handling, and never be deleted silently to tidy reports.

Never delete ambiguous records solely to return row counts to pre-test values. Doing so can conceal data loss or committed transactions.

### Queues and Messages

After a fault, check:

- Queue depth and backlog age.
- Unacknowledged messages or messages in visibility timeout.
- Retry counts and dead-letter queues.
- Duplicate or out-of-order messages.
- Consumer groups and offsets.
- Events marked processed without corresponding business side effects.

Backlogs must drain at a safe pace. Ramping concurrency too aggressively to clear backlogs can overload the system a second time. Set limits and watch error ratio, latency, and resources throughout drain.

### Unknown-Outcome Transactions

A common case: the server committed, yet the response dropped. The caller does not know whether the transaction succeeded. Cleanup must:

1. Look up by idempotency key or transaction ID.
2. Compare records at the authoritative source.
3. Determine whether the transaction committed, did not commit, or remains indeterminate.
4. Apply approved compensation or reconciliation procedures if needed.
5. Record the outcome before permitting test re-runs.

Never resubmit a write operation as a brand-new transaction simply because the client missed a response.

## 8. Returning the Environment to Baseline and Verifying Recovery

Baseline is the reference state recorded before the experiment. Restoring the environment means returning required attributes to defined target states—not necessarily forcing every metric to reproduce exact prior values.

For instance, request counts and CPU shift over time; they cannot be forced back to fixed numbers. Instead, confirm configurations, capacity, connections, data, and SLIs reside within normal bands corresponding to post-test workload.

### Layers to Verify

| Layer | Verification Question | Evidence |
|---|---|---|
| Fault control | Are all fault rules removed or expired? | Fault inventory, agent states, rule diff |
| Compute | Are instances/workers at expected counts and healthy states? | Orchestrator state, health checks, capacity |
| Network | Have routes, policies, proxies, and latency injections returned to baseline? | Network policy diff, probes, telemetry |
| Database | Are primary/replica roles, connection pools, and replication lag normal? | Roles, lag, query metrics, transaction checks |
| Cache | Are caches refreshed or marked properly? | Hit ratio, version, freshness |
| Queue | Are consumers active and backlogs/dead-letter queues handled? | Queue metrics, consumer status, task reconciliation |
| Data | Zero losses, duplicates, or discrepancies beyond limits? | Reconciliation, invariant checks, audit records |
| Observability | Are metric/log/trace pipelines working and alerts restored? | Telemetry completeness, alert test |
| Security/configuration | Have secrets, credentials, permissions, and configs been restored? | Config diff, access audit |
| Business flow | Can critical journeys complete end to end? | End-to-end test transaction |

Do not rely solely on one summary dashboard. Each layer needs adequate evidence to verify its own condition.

### Post-Cleanup Smoke Test

After removing faults and restoring infrastructure, run a small, controlled verification suite:

- One valid read request.
- One uniquely identifiable, reconcilable test write.
- One background task from enqueue to terminal state.
- One minimal business journey.
- One critical dependency check.
- One data and access permission check.

Smoke tests must be part of the cleanup plan and use recognizable test data. Never launch a massive new load test solely to prove the environment is clean.

### Cleanup Completion Criteria

Cleanup can be marked complete when:

- Faults are removed or expired with zero lingering effect.
- Resources are restored to desired states.
- Test data and unknown-outcome transactions are resolved per rules.
- Queues and workers operate normally with backlogs within limits.
- Key SLIs return to acceptable bands under verification load.
- Smoke tests pass.
- No pending cleanup tasks or unowned errors remain.
- Evidence and final state are saved in the report.

If any layer cannot be verified, status must remain cleanup incomplete or environment not verified. Never declare baseline restored merely because the fault tool shows no active faults.

## 9. Stop Conditions by Experiment Type

### Load and Stress Tests

Stop conditions may include:

- Error ratio exceeds safe limit.
- p99 latency exceeds threshold for a defined duration.
- CPU, memory, disk, or connection pools approach dangerous limits.
- Load generator fails to produce the planned workload.
- Test load impacts out-of-scope systems.
- Monitors or telemetry lose visibility.

Cleanup typically includes stopping the generator, letting in-flight requests finish per deadlines, inspecting queues and resources, and verifying SLIs return to baseline.

### Soak/Endurance Tests

Stop if you detect:

- Memory, file descriptors, or connections climbing toward safe limits.
- Backlog or queue age growing uncontrollably.
- Error ratio or tail latency breaching stop thresholds.
- Disk nearing capacity or log growth exceeding budget.
- Periodic jobs causing unexpected impact.
- Telemetry gaps long enough to render results unreliable.

Cleanup must handle running tasks, logs or temporary files per policy, check for resource leaks, and confirm periodic jobs were not left broken.

### Fault Injection and Chaos Experiments

Stop conditions must cover:

- Fault exceeds permitted scope.
- System loses ability to serve critical functions beyond limits.
- Real data or business invariants are impacted.
- Kill switch fails to respond.
- Fault state becomes unobservable.
- Fault persists past deadline.
- Another dependency suffers impact outside the hypothesis.

Cleanup must prioritize removing faults, halting new impact, restoring dependencies, and reconciling data before resuming further measurements.

### Failover and Disaster Recovery Drills

Stop or escalate to recovery procedures if:

- Write authority cannot be determined across nodes.
- Signs of split-brain appear.
- Missing or inconsistent data exceeds RPO.
- Standby zone lacks capacity or required access permissions.
- RTO risks being breached and recovery runbooks must engage.
- Failback threatens additional data loss or downtime.

Cleanup does not always mean "fail back to the original primary." If failover produced a valid new state, follow approved runbooks to synchronize and decide failback. Never auto-promote or demote merely to restore original topology.

## 10. Designing a Cleanup Runbook

A runbook must be clear enough for someone else to execute under pressure. Each step needs inputs, actions, expected outcomes, and failure fallbacks.

### Runbook Template

| Step | Action | Expected Result | If It Fails |
|---|---|---|---|
| 1 | Mark experiment aborted/completed and record timestamp | Experiment state locked | Log manually and notify owner |
| 2 | Stop workload generator | Zero new test requests | Use independent stop path |
| 3 | Stop fault expansion | No additional resources affected | Isolate controller or revoke fault permissions |
| 4 | Remove fault by Fault ID | Fault no longer active | Execute verified manual removal procedure |
| 5 | Restore instances, network, and dependencies | Desired state satisfied | Hold in maintenance mode and page owner |
| 6 | Drain queues and resolve in-flight tasks | Tasks reach terminal state or retry safely | Quarantine unknown-outcome tasks |
| 7 | Reconcile data | Zero unexplained discrepancies | Escalate to incident/data repair procedure |
| 8 | Run smoke test | Minimal journey succeeds | Do not mark environment restored |
| 9 | Verify telemetry and alerts | Observability normal | Log observability gap |
| 10 | Confirm baseline and close experiment | Cleanup verified with owner sign-off | Keep incomplete status and create follow-up task |

Avoid bundling all steps into a single opaque command where it is hard to see which step succeeded. Automation is fine provided every step logs actions, outcomes, and supports safe resumption after interruption.

### Cleanup State Model

A simple state machine can be used:

~~~text
PLANNED
   |
   v
RUNNING
   |
   +----> COMPLETED
   |
   +----> ABORTED
             |
             v
        CLEANUP_PENDING
             |
             v
        CLEANUP_RUNNING
             |
       +-----+------+
       |            |
       v            v
   VERIFIED     NEEDS_ACTION
       |
       v
     CLOSED
~~~

COMPLETED or ABORTED only describes the experiment execution outcome. CLOSED should be used only once cleanup is verified. If cleanup needs manual intervention, NEEDS_ACTION must carry an owner, due date, and impact level.

## 11. Linking to SLIs/SLOs, RTO, and RPO

**SLI (Service Level Indicator)** measures service quality. **SLO (Service Level Objective)** is the target set for that indicator within a defined scope and window.

Stop conditions may be based on:

- Success/error ratio of requests, tasks, or journeys.
- p95/p99 latency.
- Throughput and queue age.
- Saturation of CPU, memory, disk, and connections.
- Replication lag or invariant violations.
- Detection, failover, and recovery times.

Test stop thresholds may be stricter than operational SLOs when an experiment has a small blast radius yet must protect the environment. Conversely, never loosen stop thresholds past safe limits just to gather extra data.

**RTO (Recovery Time Objective)** is the target duration to restore defined functionality after an incident. **RPO (Recovery Point Objective)** is the maximum acceptable data loss, often expressed as a data time window.

Cleanup and recovery are related but distinct:

- RTO normally measures until defined business functionality works again.
- Cleanup measures whether test-induced faults and states have been removed and the environment verified.
- A system may meet RTO while test backlogs or temporary resources still need cleaning.
- An environment may be cleaned configuration-wise while data still awaits reconciliation.

Therefore, record service-recovered and cleanup-verified timestamps separately. If business RTO includes backlog drain or reconciliation, embed those steps in the RTO definition upfront.

For RPO, verify acknowledged transactions before the fault and after recovery. Never delete test records or reset databases before reconciliation completes. If discrepancies occur, preserve evidence and resolve per defined data procedures.

## 12. Practical Example: Database Slowdown Fault Injection

Suppose a team tests order creation by adding latency to database connections in staging. The goal is verifying timeouts and backpressure, then returning the environment to normal state.

### Preparation

- Choose a dedicated namespace and test dataset.
- Save network/fault controller configs before modifying anything.
- Identify permitted endpoints, instances, and databases.
- Record baselines for success ratio, p95/p99, connection pools, CPU, and queue age.
- Define stop conditions, fault duration, and kill switch.
- Assign a monitoring owner and a cleanup owner.
- Confirm smoke tests and data reconciliation are executable.

### Example Stop Conditions

- Error ratio exceeds 3% across two 1-minute windows.
- p99 latency exceeds 3 seconds in one measurement window.
- Connection pool wait exceeds the configured limit.
- Queue age exceeds business deadline.
- Fault impacts resources outside the test namespace.
- Unknown-outcome transactions or corrupt data appear.
- Kill switch fails to respond.

Thresholds are illustrative only. Real thresholds must come from SLOs, baselines, and operational approvals.

### Execution and Cleanup

1. Start workload and wait for steady state.
2. Enable latency across the defined scope.
3. Log fault marker and track SLIs, saturation, and queues.
4. If a stop condition triggers, stop new workload and remove the fault.
5. Otherwise, end the fault per planned duration.
6. Confirm the injection rule is deleted and no longer applies to new connections.
7. Verify connection pools recreate or release properly.
8. Reconcile order IDs and transaction IDs created during the fault window.
9. Monitor queue drain and task completion.
10. Run smoke tests and confirm SLIs return to baseline bands.

### Completion Criteria

The experiment can be marked completed if sufficient data was gathered and execution finished as planned. Cleanup is marked verified only once fault rules are gone, connections work, tasks cleared, data reconciled, and a test order journey completed. If the fault is removed while one transaction stays ambiguous, cleanup must remain pending or needs action.

## 13. Evidence to Archive for Stop Conditions and Cleanup

An auditable report must retain:

- Experiment ID, owner, and start/end timestamps.
- Approved plan, scope, and stop conditions.
- Pre-experiment baseline and configuration.
- Fault ID, parameters, enable/disable timestamps, and resource scope.
- Stop events, breached thresholds, and triggering person or mechanism.
- Timeline of workload stop, fault removal, recovery, and verification.
- Before/during/after metrics: success ratio, latency, throughput, saturation, queues, and replication lag.
- Relevant logs, traces, and transaction identifiers.
- Step-by-step cleanup results and final state.
- Data, task, and message reconciliation outcomes.
- Any incomplete cleanup items, owners, and due dates.

Archive evidence per project retention and data protection rules. Never put secrets, tokens, or personal data into reports. For test data, prefer synthetic IDs or controlled references.

### Distinguishing Experiment Evidence from Cleanup Evidence

Experiment evidence shows what behavior the fault triggered. Cleanup evidence shows that impacts were removed and the resulting state is safe. Both link via Experiment ID yet carry separate completion criteria.

## 14. Common Mistakes

**Defining only duration without stop thresholds.** A 30-minute run can cause dangerous impact within 2 minutes. Always set safe thresholds and kill switches.

**Treating stopping the fault controller as complete cleanup.** Rules may still persist on resources, connections, or configs elsewhere. Verify actual post-stop state.

**Failing to record pre-change baselines.** Leaves you unsure what values to restore and unable to measure post-test drift.

**Cleaning up with relative reversals.** Incrementing or decrementing values without knowing current state skews configuration. Restore saved desired state instead.

**Deleting ambiguous data.** Can hide committed transactions or data loss. Look up and reconcile before deleting.

**Marking cleanup complete while queues still hold backlog.** Remaining tasks can continue generating load or side effects post-test. Monitor until backlogs and task ages fall within limits.

**Never testing the kill switch.** An untested stop mechanism can fail at the exact moment it is needed. Verify in a safe environment before major experiments.

**Failing to separate service recovered from environment restored.** Services may resume serving while test configs, temporary resources, or test data linger. Record both states separately.

**Leaving pending cleanup without an owner.** Unfinished cleanup gets forgotten. Every item needs an owner, deadline, and impact assessment.

## 15. Pre-, During-, and Post-Experiment Checklist

### Before Execution

- [ ] Objectives, hypothesis, scope, and owner defined.
- [ ] Baseline configuration, data, and SLIs recorded.
- [ ] Completed, aborted, and emergency stop conditions distinguished.
- [ ] Warning, throttle, stop, and emergency thresholds defined.
- [ ] Kill switch and fallback stop path tested.
- [ ] Blast radius and permitted resource list clear.
- [ ] Cleanup plan includes step order, expected outcomes, and failure handling.
- [ ] Test data, transactions, and queues can be identified and reconciled.
- [ ] Monitoring owner, cleanup owner, and stop-authorized personnel assigned.

### During Execution

- [ ] Workload and fault remain within approved scope.
- [ ] SLIs, latency, throughput, saturation, and data monitored.
- [ ] Stop conditions evaluated continuously.
- [ ] Fault markers and all stop actions timestamped.
- [ ] Upon hitting stop thresholds, new workload halted and fault removed per runbook.
- [ ] Fault never expanded when telemetry or kill switches are unreliable.

### After Execution

- [ ] Fault rules and temporary changes removed or confirmed expired.
- [ ] Instances, workers, network, databases, caches, and queues returned to desired state.
- [ ] Unknown-outcome tasks, messages, and transactions resolved.
- [ ] Data reconciled before deletion or reset.
- [ ] Backlogs drained safely with zero overdue tasks past limits.
- [ ] Smoke tests and business journey checks completed.
- [ ] SLIs and telemetry confirmed back in acceptable states.
- [ ] Cleanup marked verified or needs action with an explicit owner.
- [ ] Report archives timeline, evidence, deviations, and residual risks.

Defining stop conditions, cleanup, and environment restoration at the design stage ensures reliability tests execute and conclude under control. When faults are removed via repeatable procedures, data is reconciled, and baseline states are verified through metrics and business checks, experiment outcomes become more reliable and the environment stays ready for subsequent tests.
