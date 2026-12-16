# Isolating Expected Faults from Test Tooling Failures

## Lesson Objectives

In reliability testing (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), fault injection intentionally creates an abnormal condition to verify whether a system detects, isolates, and recovers properly. However, test results are meaningful only when the team knows with certainty that the fault condition was applied to the right component, within the right scope, and for the right duration. If the load generator stops sending traffic, the orchestrator loses connectivity, the injector daemon stops, or the observability pipeline breaks, the resulting symptoms can mimic a target system incident.

This lesson explains how to distinguish expected faults injected into the system from failures originating in test tooling or the test environment. The focus is on verifying the fault command path, monitoring load generator and injector health, using independent observation signals, determining state upon disconnect, and capturing enough evidence to conclude a run is valid. These principles ensure fault injection assessments never confuse tooling bugs with product defects.

After this lesson, you will be able to:

- Distinguish target failures from failures of the injector, load generator, orchestrator, and observability system.
- Describe the test architecture and associated failure domains.
- Verify that a fault was applied, sustained, and removed within the intended scope.
- Design heartbeats, timeouts, TTLs, leases, and independent stop mechanisms.
- Recognize when a result is pass, fail, invalid, or inconclusive due to insufficient evidence.
- Handle tooling disconnects without assuming the fault vanished on its own.
- Record timelines, metrics, logs, traces, and recovery evidence to support conclusions.

## 1. Why separate system failures from test failures?

Fault injection creates an intentional cause—such as slowing calls to a dependency, rejecting a percentage of connections, stopping a worker, or making a test node unreachable. The team observes how the system reacts: are errors detected, do critical functions keep operating, does data stay consistent, and does the service recover within SLO/RTO/RPO bounds?

Yet a test run also depends on multiple supporting components:

- **Load generator:** generates traffic and test data.
- **Fault injector:** applies fault conditions to the target component.
- **Orchestrator/controller:** coordinates run schedules, configurations, state, and stop commands.
- **Agent or daemon:** executes commands on the host, container, network, or test platform.
- **Observability pipeline:** collects metrics, logs, traces, and events.
- **Control channel:** control and status-confirmation path for tooling.
- **Test environment:** servers, networks, permissions, and resources where the test runs.

If any of these components fail, recorded data may no longer reflect the target system's true state.

For example, the team plans to slow down the payment gateway to test timeouts and retries. If the load generator hangs at the same time, requests sent to the Order API plummet. Dashboards might show error rates dropping and latency returning to normal, yet that does not prove the system handled payment errors well. It may simply mean insufficient requests entered the system.

Another example: the injector adds a network delay rule and then disconnects from the controller. Losing the control connection does not mean the rule was removed. The fault can persist on the target host until an independent cleanup runs or a TTL expires.

Therefore, every conclusion must answer three questions:

1. Did the expected fault condition actually occur on the target component?
2. Did load generation, control, and observability tools work reliably enough to make the test interpretable?
3. After the test ended, was the fault removed and did the target system return to an acceptable state?

## 2. Distinguishing failure domains

Classify fault sources before designing scenarios. Each source exhibits distinct symptoms and requires distinct verification.

| Failure domain | Examples | Common symptoms | Verification method |
|---|---|---|---|
| Target system | API timeout, slow database, crashed worker | SLIs degrade, errors in service traces, target resources shift | Independent probes, target logs/metrics, business state |
| Expected fault condition | Intentional network delay, packet loss, rejects, process stop | Injector confirms apply; target signals match hypothesis | Cross-check fault ID, scope, timestamps, and target signals |
| Fault injector | Dead agent, revoked permissions, unapplied rule, failed cleanup | Missing ACKs, lost heartbeats, injection counters static, unknown state | Check injector via independent channel and verify directly on target |
| Load generator | Load worker stopped, load host saturated, test data exhausted | Offered load drops, client-side errors spike, generator CPU high | Track offered rate, completed rate, and per-generator health |
| Orchestrator/controller | Job canceled, scheduler hung, controller disconnected | Missing orchestration events, job status frozen | Inspect controller and independent job logs |
| Observability pipeline | Collector failed, dropped logs, delayed metrics | Data gaps, sample counts drop, ingest lag rises | Collector health metrics and secondary observation source |
| Test environment | Shared network congested, host out of disk, config changes | Unrelated components degrade simultaneously | Monitor infrastructure and audit environment changes |

An incident can span multiple failure domains at once—for example, an injector disconnects right when the target system becomes overloaded. In such cases, do not conclude from a single alert; build a timeline and gather independent evidence for each state.

### 2.1 Distinguishing target failures from tooling failures

A target system failure typically appears in signals from the impacted component itself and its dependencies. Tooling failures typically appear in the load source, injector, controller, or observability pipeline. Still, the boundary is not absolute: tooling can overload the target system, or the observability pipeline may share resources with the product.

Check all of these concurrently:

- **Offered load:** requests the load generator intended to send.
- **Sent load:** requests that actually left the generator.
- **Received load:** requests recorded by the target system.
- **Completed load:** requests that reached a terminal result.
- **Injection count:** fault actions applied and confirmed.
- **Target effect:** signals at the target component showing the fault had impact.
- **Observation health:** ability to capture and persist evidence throughout the run.

If offered load stays steady while sent load drops, the issue likely lies in the generator or the network between generator and target. If sent load stays steady while received load drops, check transport paths, gateways, and the target system. If received load stays steady while completed load drops, the service may be slow or failing. These metrics localize issues rather than guessing from a single chart.

## 3. Test architecture and control paths

An auditable design separates the control plane from the data plane under test. The data plane is where faults apply and business traffic flows. The control plane is used to start, verify, renew, stop, and remove faults.

Overall flow:

The **orchestrator/controller** coordinates the **load generator** and **fault injector**. The load generator sends business traffic to the **target system**; the injector applies fault conditions to the target. The target emits metrics, logs, and traces to the observability collector. The controller, generator, and injector also emit their own health status. An independent verification channel checks the target and fault state if the primary control path fails.

In this architecture, the controller coordinates operations but must not be the sole authority on actual state. If the controller disconnects, the team still needs an independent way to verify whether the fault persists on the target, whether load generation continues, and whether the service is serving properly.

### 3.1 Separating control plane and data plane

- **Control plane:** start/stop commands, fault config, job status, heartbeats, and operation acknowledgements.
- **Data plane:** business traffic, actual generated errors, processing outcomes, and data state.

A fault-start command sent by the controller proves only that a request was issued. You also need confirmation that the agent received it, the injector applied it, and target-side signals show the fault is effective.

Similarly, sending a fault-stop command does not prove the fault condition disappeared. Verify state directly on the target and run business probes after cleanup.

### 3.2 Avoid sharing a dependency for self-verification

If a fault disrupts the very network used to control the injector, the controller cannot learn the fault state. If the observability system relies on the same cluster under test, the team can lose metrics precisely when they matter most.

Design a secondary verification path suited to the environment, such as:

- Checking agent state from a separate management channel.
- Inspecting fault rules directly on the target host using scoped permissions.
- Probing from an independent network segment.
- Capturing local logs or an event journal to sync once connectivity returns.
- Monitoring load generator and collector health metrics outside the target system.

Not every environment requires a complete duplicate monitoring stack. Yet for experiments capable of breaking control or observability connectivity, define fallback evidence and recovery procedures upfront.

## 4. Describing faults with state and evidence

Every fault should carry a distinct identifier and a record detailed enough for verification. Never write merely "chaos enabled" or "network faulted."

A minimal fault record includes:

| Field | Meaning |
|---|---|
| Fault ID | Unique ID linking commands, events, logs, and reports |
| Target | Affected component, instance, zone, or dependency |
| Fault type | Delay, packet loss, reject, process stop, or chosen fault mode |
| Scope | Percentage of requests, set of instances, route, or zone impacted |
| Start condition | Trigger condition and expected start time |
| Duration / TTL | Maximum time the fault is permitted to persist |
| Expected signal | Expected metrics, logs, traces, or state at the target |
| Stop condition | Manual or automated abort criteria |
| Cleanup method | How to remove the fault and verify removal |
| Owner | Responsible person or team and contact channel |

Represent fault lifecycle states explicitly:

**Planned → Requested → Applied → Verified → Active → StopRequested → Removed → RecoveryVerified**

Where:

- **Planned:** target and scope defined.
- **Requested:** controller dispatched the command.
- **Applied:** agent confirmed the fault condition was set.
- **Verified:** target-side signals confirmed the fault is effective.
- **Active:** observation window is underway.
- **StopRequested:** termination requested.
- **Removed:** fault condition cleared on target.
- **RecoveryVerified:** probes, SLIs, and data confirm system recovery.

If ACKs or heartbeats drop at any stage, transition state to **Unknown**. `Unknown` means the team does not know whether the fault remains active. Never auto-transition `Unknown` to `Removed` just because the controller lost sight of the agent.

## 5. Verifying the fault was applied

Before evaluating system response, prove the fault reached the right target.

A verification workflow should span three layers:

1. **Command dispatched:** controller logs fault ID, target, config, timestamp, and send outcome.
2. **Injector executed:** agent acknowledges receipt and reports applied status; agent logs or events record the action.
3. **Target impacted:** independent metrics, logs, traces, or probes at the target system show symptoms matching the hypothesis.

For example, when injecting latency on calls to a dependency, evidence can include:

- Injector confirms latency applied to the exact target and scope.
- Request volume traversing the impacted path matches the configured percentage.
- Caller traces show dependency spans lengthening.
- Dependency and caller metrics shift as expected.
- Out-of-scope call paths remain unaffected.

If the injector reports success while traces show no change, the fault may have bypassed tested requests, the selector may have missed, or the system used a different connection path. That run lacks sufficient evidence to judge resilience.

If the target degrades while the injector has no ACK, do not assume the fault applied. An independent incident, environment change, or coincident bug may be responsible. Classify the result as undetermined until evidence separates the causes.

### 5.1 Using control probes

A control probe is a test request immune to the fault or routed over an independent path. It helps compare impacted paths against control paths.

For example, if only one dependency or one instance group receives the fault, compare:

- Requests traversing the impacted target.
- Requests traversing an equivalent unimpacted target.
- Internal health checks of the dependency.
- Probes from an independent network segment.

Control probes must be designed not to skew load or system behavior noticeably. State explicitly whether probes are excluded from business SLIs to avoid distorting metrics.

### 5.2 Synchronized timestamps and correlation IDs

Every evidence source should include synchronized timestamps and correlation identifiers:

- `run_id`: run identifier;
- `fault_id`: fault identifier;
- `target_id`: impacted component identifier;
- `request_id` or `trace_id`: request identifier;
- `event_time`: when the event occurred;
- `observed_time`: when the observability system received the event.

Distinguishing occurrence time from collection time is critical. Collectors may ingest logs late after connectivity recovers; sorting solely by ingest time can invert timelines.

## 6. Verifying load generator health and load quality

Fault injection requires steady enough load so system response stays interpretable. An overloaded load generator may throttle itself, making the target system look as if it recovered.

Monitor on each generator:

- Offered rate, sent rate, and completed rate.
- Active virtual users or workers.
- CPU, memory, network throughput, and file descriptors.
- Scheduling delays, internal queues, and client-side errors.
- Retries initiated by the generator itself.
- Client-measured latency distribution.
- Actual sample counts per measurement window.

Separate test-client errors from application errors. For example, the generator may time out before the application responds; counting only client timeouts leaves unclear whether requests reached the server or how far processing progressed.

With multiple load generators, compare per-host metrics. One dead generator can drop total traffic while others look healthy. Define minimum thresholds for offered load and healthy generator ratio to validate measurement windows.

## 7. Verifying the observability pipeline

You cannot conclude a system is error-free just because dashboards show zero errors. Metrics, logs, or trace pipelines may be dropping data.

Monitor observability health:

- Collector heartbeats and scrape status.
- Ingest rate, queue depth, and ingest lag.
- Dropped or rejected samples.
- Exporter/agent status per host.
- Log write errors, disk-full conditions, or storage limits.
- Trace sampling rates and drop reasons.
- Delay between `event_time` and `observed_time`.

Include an observability canary signal: a synthetic metric, log, or trace emitted periodically and verified in storage. If the canary disappears, the team knows the observability pipeline is impaired and must not read gaps as "zero errors."

When the primary pipeline loses data, use prepared fallback sources such as local logs, event journals, generator statistics, or independent probes. Document missing data explicitly and never interpolate it into confident conclusions.

## 8. Handling injector or controller disconnects

This scenario requires a clear procedure before running. Losing control connectivity does not mean the fault ended. An agent may have applied rules on the target before losing contact; those rules keep running even though the controller receives no heartbeats.

### 8.1 Possible disconnect states

| State on disconnect | Meaning | Verification action |
|---|---|---|
| Command never reached agent | Fault may not have applied | Check ACKs, job status, and target |
| Agent received command, not yet applied | Outcome uncertain | Inspect event logs and target state directly |
| Fault applied, agent disconnected | Fault likely still active | Inspect via independent channel and run cleanup if active |
| Agent running, heartbeats lost | May be control-channel issue only | Check agent health and fault signs on target |
| Cleanup ran, ACK lost | Uncertain whether fault cleared | Verify target config and run recovery probes |
| Controller died, agent still running | Auto-stop schedule may not be sent | Rely on TTL/lease and pre-designed independent cleanup |

### 8.2 Handling principles

1. Mark run status `UNKNOWN` or `INTERRUPTED`; record disconnect timestamp.
2. Halt new fault creation and avoid blindly resending commands that could cause duplicate effects.
3. Check health of load generators, injectors, controller, and observability pipeline through independent channels.
4. Inspect fault state on the target: config, rules, processes, routes, or dependency states.
5. If the fault remains active or state is unsafe, execute cleanup per the approved runbook.
6. Post-cleanup, verify via business probes, metrics, and data state.
7. Resume or re-run only once environment state is clear and the disconnect cause is resolved.
8. Flag the interrupted data window; do not fold it into SLO results as a complete measurement.

If target state cannot be verified, leave the run indeterminate and escalate to an operator with appropriate access. Never guess the fault cleared or send extra probes "just to see" while prior state remains unknown.

## 9. Designing safety mechanisms for sustained faults

A time-bounded fault can still overstay its window if the controller or injector disconnects. Therefore, time limits must be enforced close to where the fault applies, backed by independent stop paths.

### 9.1 TTLs and leases

**TTL (time to live)** sets the maximum duration a fault may exist. When TTL expires, the executing component automatically clears the fault condition or restores the target to a defined safe configuration.

**A lease** is time-bounded execution authority requiring periodic renewal. If the agent receives no valid renewal, the lease expires and the agent runs cleanup. This handles cases where the controller disappears while the agent keeps running.

Store and enforce TTLs/leases on the execution side, not solely in the controller UI. If only the controller tracks expiration, controller failure eliminates the ability to issue stop commands.

### 9.2 Kill switch and independent cleanup

Prepare a stop mechanism reachable via a control path separate from the faulted path. The kill switch must:

- Identify the exact run ID and fault ID.
- Stop generating new faults.
- Clear active fault conditions.
- Record cleanup outcomes.
- Emit events for reconciliation.
- Allow post-removal verification on the target.

Cleanup should be idempotent: calling it repeatedly produces no extra side effects and never worsens state. Still, verify cleanup outcomes; a "command received" response alone does not prove configuration returned to normal.

### 9.3 Scope and time limits

Before starting, define:

- Specific targets and allowed selectors.
- Maximum ratio or count of components under fault.
- Maximum fault duration and renewal limits.
- SLI, resource, or data thresholds forcing abort.
- Accountable owner and contact channels.
- Cleanup path and verification probes.
- Criteria required to expand scope.

For tests capable of breaking administrative connectivity, test TTLs, leases, and cleanup in a suitable environment before targeting primary systems. Never rely on a UI Stop button if that button traverses the same network path being faulted.

## 10. Classifying result validity

Not every run should be reduced to a simple pass or fail. Separate system outcome from test validity.

| Result status | Condition | How to report |
|---|---|---|
| Valid — Pass | Fault verified, load and observability valid, system met criteria | System handled fault properly under tested conditions |
| Valid — Fail | Fault verified, test valid, system breached criteria | Detail failed SLIs/SLOs or recovery behaviors |
| Invalid — Injection not verified | Failed to prove fault reached target | Do not claim system resilience |
| Invalid — Tool failure | Generator, injector, or controller error skewed load/scope | State failure domain and affected window |
| Inconclusive — Evidence gap | Fault likely occurred, insufficient data to judge impact | Add observability or re-run |
| Interrupted — Safety stop | Test stopped by safety thresholds | Record stop reason, target state, and cleanup outcome |

Example: injector confirms fault applied, target traces confirm latency rose within scope, load generator maintained load, and observability canary stayed green. If the journey breached SLO, that is `Valid — Fail`.

Conversely, if the injector lost heartbeats while the load generator dropped offered rate, you cannot conclude the target survived the fault. That is `Invalid — Tool failure` or `Inconclusive` depending on remaining evidence.

If the fault was verified yet part of the trace pipeline dropped, independent metrics and logs may still support partial conclusions. Reports must clarify which evidence remains trustworthy rather than labeling the entire run purely valid or void.

## 11. Example: testing payment service timeouts

Suppose the team wants to verify the Order API behaves properly when the payment service responds slowly. The goal is to test timeouts, retries, indeterminate transaction states, and the ability to resume journeys after dependency recovery.

### 11.1 Design

- Select an isolated test environment and mock/sandbox payment gateway.
- Record run ID, fault ID, target dependency, faulted request percentage, and max duration.
- Establish baseline for order completion rate, p95/p99, timeouts, retries, and unreconciled transactions.
- Verify the load generator has ample capacity and exposes offered/sent/completed counters.
- Pre-test injector, TTL, lease, kill switch, and cleanup.
- Ensure metrics, logs, traces, and control probes do not depend entirely on the slowed network path.

### 11.2 Execution and observation

1. Start load per agreed profile and verify generator health.
2. Dispatch latency injection command with a specific fault ID.
3. Confirm injector received command, applied to exact target, and emitted events.
4. Check Order API traces showing payment spans lengthened; cross-check timeout/retry metrics.
5. Monitor offered, sent, received, and completed load to catch generator self-throttling.
6. Observe journey SLIs, order states, unknown transactions, and reconciliation data.
7. Stop the fault on schedule or upon stop condition; confirm cleanup via independent channel.
8. Run control probes and post-fault test transactions; verify queues, retries, and data returned to acceptable states.

### 11.3 If the injector disconnects mid-run

Suppose the controller stops receiving heartbeats right after the fault was confirmed. The team marks state `UNKNOWN`, halts scope expansion, and inspects the target over an independent management channel. If latency remains active, the team executes cleanup via the prepared mechanism or awaits TTL/lease per safety policy, then verifies with probes.

If fault removal cannot be confirmed, do not start the next run on the same target. The report documents the unmonitored control gap, target-side evidence, cleanup results, and metric windows unusable for conclusions.

### 11.4 Expected outcomes

- Fault applied to exact target, scope, and duration.
- Generator offered load stayed within tolerance.
- Order API handled timeouts/retries per policy without double-charging.
- Journeys reached deterministic states or appropriate notifications.
- Cleanup verified; dependency and target recovered.
- Indeterminate transactions reconciled; no lost or duplicated data.
- Records contain sufficient events and signals to separate system faults from tooling faults.

## 12. Evidence records and timeline

A fault injection report must tell readers what was intentionally changed, which tools executed it, how the target reacted, and whether the run was valid.

Save at minimum:

| Evidence group | Contents |
|---|---|
| Run metadata | Run ID, timestamps, environment, versions, config, and owner |
| Fault metadata | Fault ID, target, fault type, scope, TTL/lease, and states |
| Injector | Sent/received commands, ACKs, heartbeats, apply/stop/cleanup events |
| Load generator | Offered/sent/received/completed rates, generator host health, client errors |
| Target | Metrics, logs, traces, health probes, service state, and data |
| Observability | Collector health, ingest lag, dropped samples, canary, and data gaps |
| Safety | Kill switch, stop conditions, cleanup actions, and verifier |
| Recovery | Post-fault probes, SLI recovery, backlogs, data reconciliation, and RTO/RPO if applicable |
| Conclusion | Validity, pass/fail/inconclusive, limitations, and next actions |

Example condensed timeline:

| Time | Event | Evidence |
|---|---|---|
| T0 | Baseline starts | SLIs, load counters, resource metrics |
| T1 | Controller sends fault | Run ID, fault ID, target, configuration |
| T2 | Injector confirms apply | Agent event and target state |
| T3 | Target exhibits fault | Traces, timeouts, latency, and error metrics |
| T4 | Injector heartbeat lost | Control channel event, state becomes `UNKNOWN` |
| T5 | Out-of-band check | Independent probe and fault state on target |
| T6 | Cleanup | Fault removal event and verification outcome |
| T7 | Recovery verified | Business probes, SLIs, data, and backlogs |
| T8 | Evaluation closed | Validity verdict and data limitations |

Clocks must be synchronized across controller, agent, generator, target, and collector. If full sync is impossible, save both source timestamp and receipt timestamp to estimate event propagation delay.

## 13. Common mistakes

- **Treating command dispatch as fault applied:** commands may not reach targets or selectors may miss. Require injector ACKs and target-side signals.
- **Treating lost heartbeats as fault ended:** agents may have applied rules and left them active. Verify target via an independent channel.
- **Looking only at application error rates:** generators may stop sending, artificially lowering errors. Track offered, sent, received, and completed load.
- **Relying on a single observability pipeline:** collector failures create silent gaps resembling zero errors. Monitor pipeline health and canaries.
- **Sharing one network path for fault and cleanup:** the fault itself can block removal commands. Prepare an independent control path or TTL/lease.
- **Omitting fault scope records:** impossible to know which requests, instances, or zones were hit. Save target selectors, ratios, and timestamps.
- **Retrying commands without IDs:** repeated commands can apply faults multiple times or alter state unexpectedly. Use run ID/fault ID and idempotent operations.
- **Folding interrupted data windows into SLOs:** skews results. Flag invalid windows and report separately.
- **Skipping post-cleanup checks:** stop commands may be acknowledged while rules linger. Run probes and inspect target state.
- **Calling an under-evidenced run a pass:** unverified faults or tooling failures must be classified invalid or inconclusive.

## 14. Completion checklist

Before concluding a fault injection run, confirm:

- [ ] Failure domains of target, injector, generator, controller, and observability are separated.
- [ ] Run ID, fault ID, target, scope, duration, and stop conditions are clear.
- [ ] Command dispatch, injector ACK, and target impact are verified separately.
- [ ] Offered, sent, received, and completed load are tracked.
- [ ] Generator, injector, controller, and collector each have dedicated health signals.
- [ ] An independent control probe or verification source is available.
- [ ] TTL/lease, kill switch, and independent cleanup are prepared.
- [ ] Disconnects transition state to `UNKNOWN` with a reconciliation procedure.
- [ ] Fault removal is verified before assessing recovery or running next tests.
- [ ] Metrics, logs, traces, and events carry timestamps and correlation IDs.
- [ ] Data gaps or tooling skews are flagged clearly.
- [ ] Outcomes are classified as valid pass, valid fail, invalid, inconclusive, or interrupted.
- [ ] Report details evidence, limitations, and next actions.

## Conclusion

A fault injection test is valid only when the team proves the fault applied properly and test tooling delivered trustworthy data. Separating failure domains across the target system, injector, load generator, controller, and observability prevents false conclusions from overlapping symptoms. With clear fault states, independent control probes, TTLs/leases, safe cleanup, and recovery evidence, teams can distinguish genuinely resilient systems from runs compromised by tooling failures or missing data.
