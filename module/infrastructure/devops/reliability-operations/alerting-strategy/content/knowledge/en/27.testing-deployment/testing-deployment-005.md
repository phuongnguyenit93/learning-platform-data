# Controlled Fault Injection Drills in Authorized Environments

A system may run stably under normal conditions yet fail when a dependency slows down, a network drops packets, a node restarts, or a notification provider stops responding. Functional testing and load testing do not always surface these situations. Controlled fault injection proactively introduces a bounded fault to verify that the system, alerts, and on-call team respond as designed.

Drills only have value when there is authorization to execute, a clear objective, bounded impact, observable signals, and stop conditions. A fault operation without a recovery plan can turn a test into a real outage. Therefore, every experiment must run in an authorized environment with a defined target and time window; production experiments may proceed only under a dedicated approval process with minimal blast radius and direct accountability.

After this lesson, you will be able to:

- Define objectives, hypotheses, and steady state before injecting faults.
- Distinguish functional testing, fault injection, chaos engineering, and incident drills.
- Select environments, workloads, and dependencies appropriate to the risk level.
- Design limits for blast radius, duration, impact percentage, and kill switches.
- Rehearse network, dependency, process, resource, and notification faults in a controlled manner.
- Monitor SLIs, alerts, logs, traces, and failover behavior during exercises.
- Halt experiments when safety conditions no longer hold and restore the system.
- Evaluate results, record evidence, and turn findings into improvements.

## 1. What Is Controlled Fault Injection?

Fault injection is the intentional introduction of a failure condition into a component to observe system behavior. For instance, in staging you might inject latency into connections to a simulated dependency, stop a test replica, or make a test receiver return temporary errors.

Controlled fault injection adds operational guardrails:

- Target scope is defined in advance.
- Environment and execution authorization are verified.
- Maximum impact is bounded.
- Baselines and success criteria are established.
- Observers and stop authority are present.
- Recovery procedures are tested or verified.
- Logs and evidence are captured for post-experiment review.

Chaos engineering is a more systematic discipline: continuously verifying assumptions about fault tolerance under realistic conditions, rather than running a single isolated test. Fault injection is a technique commonly used in chaos engineering; a single drill does not automatically constitute a complete chaos engineering program.

### Distinguishing Activities

| Activity | Objective | Example |
|---|---|---|
| Functional test | Verify correct behavior for valid inputs and expected errors. | API returns 503 when simulated dependency refuses connection. |
| Load/stress test | Verify performance and load limits. | Increase request rate in a test environment to measure throughput. |
| Fault injection | Introduce a specific fault to observe reactions. | Add latency to a test dependency. |
| Resilience test | Check that the system maintains or recovers service when faults occur. | Verify retries, timeouts, and fallbacks. |
| Game day | Rehearse technical and human coordination using an incident scenario. | On-call team receives alerts, triages, and executes runbooks in staging. |
| Chaos engineering | Formulate hypotheses and continuously verify fault tolerance within safe limits. | Scheduled controlled experiments with observation and learning. |

## 2. Start with a Hypothesis, Not a Fault Action

A good experiment answers a testable question. For example:

> When the payment dependency in staging experiences increased latency for 90 seconds, checkout must keep its error ratio below the defined threshold, time out requests on schedule, fire an actionable alert, and avoid a retry storm.

This hypothesis specifies:

- Which dependency will be impacted.
- Which environment and workload are authorized to participate.
- Fault type and duration.
- Expected application behavior.
- SLIs and alerts used to verify.
- Conditions under which the experiment fails or must stop.

A vague hypothesis like "see if the system tolerates faults" is hard to evaluate because it omits normal state, scope, and pass/fail criteria.

### Hypothesis Template

~~~text
Hypothesis:
When a test dependency is unresponsive for up to 60 seconds,
staging checkout still returns controlled errors, does not hang requests indefinitely,
does not amplify retries beyond limits, and routes an alert to the checkout team.

Scope:
- Environment: staging
- Service: checkout-canary
- Dependency: payment-simulator
- Workload share: maximum 5%
- Fault duration: maximum 60 seconds

Steady state:
- Request success ratio >= 99%
- p95 latency < 500 ms
- Queue age < 30 seconds
- No critical alerts currently firing

Expected outcome:
- Requests time out per policy.
- Circuit breaker opens when criteria are met.
- Alert is generated and reaches the test receiver.
- No impact on out-of-scope workloads.

Stop conditions:
- Overall staging error ratio exceeds approved threshold.
- p95 latency exceeds critical threshold.
- Signs of impact on production or shared dependencies.
- Coordinator requests termination.
~~~

The numbers above are illustrative. Choose thresholds according to the SLOs, baseline, and fault tolerance of the specific environment.

## 3. Verify Authorization and Environment Before Testing

An environment named staging or test does not automatically prove it is safe. Staging may share a database, identity provider, message broker, network, or notification channel with production. Inspect actual dependencies before injecting faults.

### Environment Classification

| Environment | Suitability | Conditions |
|---|---|---|
| Isolated local/sandbox | Suitable for initial experimentation. | No connection to shared resources or real data. |
| Dedicated test environment | Suitable for repeatable fault injection. | Has quotas, ownership, test data, and reset procedure. |
| Shared staging | Usable if approved. | Identify co-tenant teams and shared dependencies; announce experiment window. |
| Pre-production near production | Higher risk. | Requires change approval, load limits, and access controls. |
| Production | Only under a separately approved program. | Requires direct owner, minimal blast radius, kill switch, rollback, stakeholder notification, and stop criteria. |

Never perform fault injection on systems, accounts, networks, or dependencies you do not own or lack explicit authorization to test. If ownership or scope cannot be determined, stop at the planning phase and request approval.

### Checking Shared Dependencies

Before testing, determine:

- Whether databases, caches, brokers, or identity providers are shared with production.
- Whether DNS, network gateways, service meshes, or load balancers serve out-of-scope workloads.
- Whether alert receivers route to production pagers or chat channels.
- Whether storage, secret stores, and control planes could be impacted by the action.
- Whether test accounts hold permissions beyond the intended namespace or project.

If a dependency is shared, create a mock/simulator dependency or confine fault injection to a client/test proxy instead of impairing the real dependency.

## 4. Defining Blast Radius and Impact Limits

Blast radius is the scope of systems or users that could be impacted. A safe experiment bounds blast radius before starting, rather than waiting until failure spreads to try containing it.

Bounding dimensions:

- Specific environment, project, account, or namespace.
- Specific service, workload, pod, or instance.
- Region, zone, or network segment.
- Percentage of traffic or number of replicas.
- Request type or test tenant.
- Duration and start/end window.
- Allowed resource consumption.
- Dependencies authorized to be affected.

### Stepwise Expansion Principle

1. Test on a single instance or synthetic workload.
2. Verify telemetry and recovery behavior.
3. Expand to a small canary group if approved.
4. Expand scope only while steady state remains within limits.
5. Stop expanding upon any abnormal signal.

Do not vary multiple parameters simultaneously. Increasing traffic share, latency, and packet loss at the same time makes it hard to identify which factor caused a bad outcome.

### Configurable Limits

| Limit | Example |
|---|---|
| Target allowlist | Only workloads carrying a registered `experiment_id` label. |
| Namespace/account | Only a `chaos-lab` namespace or dedicated test project. |
| Max affected replicas | At most one replica in a small canary group. |
| Max duration | Fault automatically expires after the set time limit. |
| Max traffic | At most a small percentage of test traffic. |
| Dependency scope | Only simulator endpoints or test proxies. |
| Schedule | Only during an approved drill window. |
| Concurrent experiments | One experiment at a time per failure domain. |

Limits must be enforced by tooling or policies, not merely written in documentation.

## 5. Preflight and Readiness Conditions

Before injecting a fault, confirm the system is in a testable state:

- Accountable owner and person with stop authority are present.
- Ticket/change record and test scope are approved.
- Environment, target, and dependencies are verified.
- Baseline metrics have been stable for a sufficient window.
- No other incidents or maintenance affect the same failure domain.
- Dashboards, logs, traces, and test alert receivers are functioning.
- Kill switch exists and operators know how to trigger it.
- Cleanup/rollback procedures exist and recovery paths are verified.
- Test data and accounts contain no unnecessary sensitive data.
- Experiment window and stakeholder notifications are agreed upon.

If monitoring or communication channels are broken beforehand, do not inject faults. You cannot evaluate safety if impact cannot be observed or accountable personnel cannot be reached.

### Baseline to Record

Collect at minimum:

- Request rate, error ratio, and p50/p95/p99 latency.
- Saturation: CPU, memory, thread pool, connection pool, and queues.
- Dependency success, timeouts, retries, and circuit breaker states.
- SLO burn rate or error budget consumption, if applicable.
- Alerts currently firing, pending, or silenced.
- Replica health and rollout status.
- Health of the telemetry and notification pipelines.

Baseline serves as the reference before, during, and after the experiment. If the baseline is already abnormal, results will be difficult to interpret.

## 6. Choosing Fault Types Matching the Hypothesis

Select faults simulating the exact failure mode under test. Prefer faults that can be scoped to test targets and self-recover.

| Fault Category | Example in Authorized Environment | Behavior to Observe |
|---|---|---|
| Dependency unavailable | Test simulator refuses connections. | Timeouts, fallbacks, error handling, and alerts. |
| Latency | Add bounded delay on a test call path. | p95/p99, timeout budgets, and queue buildup. |
| Packet loss | Simulate packet drops on a test network namespace. | Retries, connection resets, and tail latency. |
| Process failure | Stop a test process/replica. | Restarts, readiness, rescheduling, and remaining capacity. |
| Resource pressure | Limit CPU/memory in a test container. | Throttling, OOM behavior, and saturation alerts. |
| Storage pressure | Use a small-quota test volume with synthetic data. | Disk alerts, write errors, and cleanup workflows. |
| DNS/service discovery | Modify records in a test zone. | Caching, TTL, resolver, and retry behavior. |
| Notification failure | Test receiver returns timeouts or HTTP 5xx. | Queues, retries, delivery errors, and escalation. |
| Credential/config fault | Use expired synthetic credentials in integration tests. | Authentication failures and secret rotation alerts. |

Never simulate faults by deleting real data, disrupting shared infrastructure, or interfering with out-of-scope accounts. For operations risking data loss, use fixtures or dedicated simulators.

## 7. Controlled Network Experiments

Network faults are commonly used to verify timeouts, retries, circuit breakers, and recovery. Distinguish fault types:

- **Latency:** requests arrive at the destination slower than normal.
- **Jitter:** delay fluctuates heavily across requests.
- **Packet loss:** a percentage of packets are dropped.
- **Connection reset:** open connections are terminated.
- **DNS failure:** name resolution fails or returns invalid test records.
- **Partial partition:** only a specific source-target pair in the test environment cannot communicate.

### Example Test Plan

~~~text
Target: checkout-canary -> payment-simulator
Fault: bounded latency increase
Duration: 60 seconds
Traffic: synthetic requests only
Expected:
- Request timeouts stay within deadline.
- Retries are bounded with backoff.
- Circuit breaker transitions per policy.
- Warning alert appears if SLIs breach threshold.
- No impact on endpoints outside the simulator.
Stop:
- Synthetic error ratio exceeds approved threshold.
- Queue grows continuously or other dependencies are impacted.
- Telemetry or kill switch stops functioning.
~~~

This experiment should be implemented via a proxy or fault simulator along the test workload path. Do not modify shared network routes/firewalls without separate authorization and scope approval.

### Checking Timeout Budgets

When a request calls multiple dependencies sequentially, individual step timeouts must not sum to exceed the overall deadline. Observe:

- Client timeout.
- Server timeout.
- Proxy/load balancer timeout.
- Retry count and backoff.
- Queue wait time.
- Remaining processing budget after each retry.

A retry storm can push a merely slow dependency into full overload. Tests should confirm retries are bounded, include jitter, and stop once the deadline expires.

## 8. Process and Dependency Failure Experiments

### Process/Replica Failure

The goal is to confirm the service stays operational when a test replica stops or loses readiness:

- Select a canary workload in an authorized namespace.
- Verify remaining replicas have sufficient capacity.
- Monitor readiness, restart counts, and request distribution.
- Observe detection time and recovery time.
- Verify alerts distinguish a single failing replica from a total service outage.

Do not stop multiple replicas simultaneously without corresponding limits and approval. For quorum- or leader-based workloads, understand membership requirements before stopping a node.

### Dependency Failure

Use simulators or test instances to emulate:

- HTTP 5xx.
- Connection refused.
- Timeouts.
- Invalid responses.
- Slow responses.
- Rate limits.

Verify the application returns appropriate errors without leaking stack traces or sensitive data, avoids infinite retries, and raises alerts reflecting user impact.

### Notification Failure

Alerting strategies must also test the reporting path itself. A test receiver can:

- Return HTTP 500 for an initial set of attempts.
- Respond slowly within a defined bound.
- Receive duplicate webhooks to verify idempotency.
- Reject expired synthetic credentials.

Verify Prometheus/Alertmanager records errors, queues do not grow unboundedly, retries work, and backup channels activate per policy. Use only test receivers to avoid triggering production pages.

## 9. Verifying Alerts and SLOs During Drills

An experiment must do more than prove a fault occurred. It must prove the system observed the fault and produced actionable alerts.

Monitor:

- Primary service SLIs: success ratio, latency, or transaction completion.
- Error budget burn rate.
- Alert rule states: inactive, pending, firing.
- Evaluation errors and evaluation delays.
- Alertmanager routing, grouping, inhibition, and silences.
- Notification success/failure and receiver latency.
- Acknowledgements and escalations on the test paging platform.
- Logs/traces tagged with the experiment ID.

### Correlating Data with an Experiment ID

Attach a stable ID to logs, traces, or event metadata to query experiment data. Use metric labels only when experiment counts are bounded and cardinality is controlled. Do not place random IDs into high-frequency metric labels if they continuously create new series.

Example metadata:

~~~yaml
experiment:
  id: game-day-checkout-2026-12-01
  owner: team-checkout
  environment: staging
  target: checkout-canary
  fault: payment-simulator-latency
  started_at: "2026-12-01T10:00:00Z"
~~~

This is illustrative metadata; do not record secrets, tokens, or personal data in experiment records.

### Success Criteria

Criteria should be measurable:

- Fault applied to the right target for the intended duration.
- SLIs stay within acceptable bounds or recover within target time.
- Alert appears on schedule with accurate labels and runbook links.
- Notification reaches the test receiver and receives an acknowledgement.
- Zero impact outside the blast radius.
- System returns to baseline after fault removal.

If the system recovers yet no alert fires, the experiment still uncovered a gap. If the alert fires yet never reaches the receiver, fix the alerting pipeline before considering the goal met.

## 10. Stop Conditions and Kill Switches

A stop condition mandates halting the fault immediately. A kill switch is the mechanism executing rapid termination or restoration.

### Common Stop Conditions

- Any sign of impact on production or out-of-scope resources.
- Overall test environment SLIs breach critical approved thresholds.
- Error budget burn exceeds experiment limits.
- Shared dependencies are affected.
- Queues, retries, or resource consumption grow uncontrollably.
- Replication lag or quorum shows signs of instability.
- Alerting/telemetry can no longer observe the impact.
- Kill switch or rollback fails to operate.
- Coordinator, service owner, or stop-authorized person requests a halt.

Specific thresholds must be documented in the plan beforehand. Do not wait for group consensus once a stop condition triggers.

### Kill Switch Design

An effective kill switch:

- Has restricted access yet always has an accountable operator.
- Stops the fault faster than the configured maximum duration.
- Does not depend entirely on the component undergoing fault testing.
- Can be tested before starting.
- Logs who triggered it and when.
- Restores the target to normal state and verifies recovery.

Even if a fault expires automatically, a manual stop mechanism is still required. TTLs do not replace a kill switch because schedulers or control planes can fail.

## 11. Workflow for Running an Experiment

### Step 1 — Plan

Record objective, hypothesis, owner, approver, environment, target, fault, duration, traffic scope, steady state, success criteria, and stop conditions.

### Step 2 — Approve and Notify

Obtain approval per environment policy. Notify teams sharing dependencies, on-call responders, and relevant stakeholders. Confirm the test window and communication channel for the duration of the drill.

### Step 3 — Preflight

Verify target allowlist, dependencies, dashboards, telemetry, test receiver, kill switch, and rollback. Record baseline.

### Step 4 — Start with a Small Blast Radius

Apply the fault to one target or small canary group. Confirm the fault took effect and stays within scope.

### Step 5 — Observe

Monitor SLIs, logs, traces, alerts, notification pipeline, and resources. Do not change additional variables before understanding current results.

### Step 6 — Expand or Stop

Expand only if steady state holds and controls operate properly. If any stop condition triggers, stop immediately.

### Step 7 — Recover

Remove the fault, verify original configuration, and check workloads and dependencies. Wait for metrics to stabilize and confirm no dangerous queue/retry backlogs remain.

### Step 8 — Review

Compare against baseline, record timeline, determine whether the hypothesis held, list findings, and create improvement actions. Close the experiment once the owner confirms the environment is back to normal.

~~~mermaid
flowchart TD
    A["Plan and hypothesis"] --> B["Approval and scope"]
    B --> C["Preflight and baseline"]
    C --> D{"Controls healthy?"}
    D -->|No| X["Do not start"]
    D -->|Yes| E["Inject limited fault"]
    E --> F["Observe SLI and alerts"]
    F --> G{"Stop condition?"}
    G -->|Yes| H["Kill switch and recover"]
    G -->|No| I{"Success criteria met?"}
    I -->|No| H
    I -->|Yes| J["Remove fault and verify recovery"]
    H --> J
    J --> K["Review evidence and actions"]
~~~

## 12. Drill Plan Template

~~~text
Experiment ID:
Title:
Owner:
Approver:
Observer / incident lead:

Environment:
Target allowlist:
Shared dependencies:
Excluded resources:

Hypothesis:
Fault type:
Fault parameters:
Maximum duration:
Maximum affected replicas / traffic:
Start and end window:

Baseline:
SLI and alert signals:
Success criteria:
Stop conditions:
Kill switch:
Recovery procedure:
Communication channel:

Evidence links:
Result:
Follow-up actions:
~~~

This template should be stored in the organization's approved change/experiment record system. Do not create ad-hoc side metadata files outside process management just to substitute for official records.

## 13. Game Day Example: Slow Dependency in Staging

**Objective:** verify staging checkout handles a slow payment dependency without causing a retry storm.

**Scope:**

- Workload `checkout-canary`.
- Synthetic traffic only.
- Dependency is `payment-simulator` dedicated to staging.
- No production credentials or endpoints.
- One fault at a time.

**Hypothesis:** if `payment-simulator` slows down for up to 60 seconds, checkout times out within deadline, the circuit breaker activates, SLIs and alerts reflect degradation, and notifications reach the test receiver.

**Before the test:**

- Record request success, p95 latency, retry rate, and queue age.
- Verify alert routing to the test receiver.
- Check the kill switch and confirm the observer.
- Confirm `payment-simulator` is not shared by other services.

**During the test:**

- Start latency fault according to the approved profile.
- Monitor timeouts, retries, circuit breaker, and queues.
- Confirm alerts enter pending/firing on schedule.
- Confirm the test receiver receives notifications.
- Stop if out-of-scope traffic appears or telemetry drops.

**After the test:**

- Remove the fault.
- Confirm latency and success ratio return to baseline.
- Confirm queues drain and retries drop.
- Confirm alert resolves and notification updates.
- Record detection, delivery, and recovery timings.

### Result Evaluation

| Observation | Expected Result | If Not Met |
|---|---|---|
| Request deadline | Requests terminate on time. | Inspect timeout propagation and call chains. |
| Retries | Bounded with backoff and jitter. | Review retry policy and deadline budget. |
| Circuit breaker | Opens at defined threshold, recovers cleanly. | Inspect failure window and half-open behavior. |
| Alert | Correct severity, labels, runbook, and timing. | Check SLIs, rule evaluation, and `for` duration. |
| Notification | Reaches test receiver with delivery record. | Check routes, Alertmanager, and provider. |
| Recovery | SLIs return to baseline after fault removal. | Inspect backlogs, connection pools, and dependencies. |

## 14. Data Safety and Security

Fault drills can generate logs, traces, and notifications containing sensitive data. Use synthetic or sanitized data, test accounts, and dedicated secrets for test environments.

- Do not use real customer data without explicit approval and appropriate safeguards.
- Do not place secrets in experiment metadata, command history, logs, or alert annotations.
- Do not share credentials in chat or tickets.
- Restrict fault tool permissions by namespace, project, or target allowlist.
- Audit who created, approved, and stopped the experiment.
- Set TTLs on test permissions or resources whenever possible.
- Clean up test data per procedure after confirming it is no longer needed for investigation.
- Protect dashboards, traces, and evidence links with proper access controls.

## 15. Evaluating Results and Turning Findings into Improvements

An experiment is not strictly pass or fail. Distinguish:

- **Hypothesis confirmed:** expected behavior was observed.
- **Hypothesis rejected:** system behaved differently from the hypothesis.
- **Inconclusive:** telemetry or scope was insufficient to conclude.
- **Aborted:** a stop condition triggered or safety controls no longer held.

Useful metrics:

- Time to detect fault.
- Time to alert.
- Time to notify receiver.
- Time to acknowledge.
- Time to recover.
- SLI degradation and error budget consumed.
- Retry amplification and queue backlog.
- Number of targets impacted outside blast radius.
- Percentage of experiments with complete telemetry and evidence.

After the experiment:

1. Summarize what happened along a timeline.
2. Compare the hypothesis against evidence.
3. Identify missing alerts, wrong severities, or misrouted notifications.
4. Note missing runbook steps or unclear instructions.
5. Create action items with owners and deadlines.
6. Re-run the experiment after improvements to verify.

Do not judge individuals based on how fast or slow they reacted during a game day. The goal is to uncover weaknesses in systems, processes, and information supporting on-call responders.

## 16. Common Pitfalls

- Starting fault injection before writing a hypothesis and success criteria.
- Assuming staging is always isolated while it still uses production dependencies.
- Failing to verify target authorization and ownership.
- Impacting too many replicas or multiple failure modes at once.
- Omitting maximum duration or a kill switch.
- Running without an active observer throughout the experiment.
- Starting while monitoring or notification pipelines are already unhealthy.
- Using production alerts for test receivers.
- Checking only that the fault occurred without verifying recovery.
- Failing to check queues, retries, and backlogs after fault removal.
- Failing to record evidence and timestamps, making results non-reproducible.
- Treating an aborted experiment as personal failure rather than a safety guardrail working.
- Failing to convert findings into action items with owners.

## 17. Pre-, During-, and Post-Drill Checklist

### Before Testing

- [ ] Clear hypothesis and testable question exist.
- [ ] Owner, approver, observer, and stop-authorized person are assigned.
- [ ] Environment and targets are verified within authorized scope.
- [ ] Shared dependencies and excluded resources are identified.
- [ ] Blast radius, duration, and impact limits are set.
- [ ] Baseline SLIs, metrics, logs, and traces are recorded.
- [ ] Alerts and test receivers are operational.
- [ ] Kill switch and recovery procedures are tested.
- [ ] Schedule, notifications, and communication channel are in place.

### During Testing

- [ ] Fault affects only targets on the allowlist.
- [ ] Only one variable is changed at a time.
- [ ] SLIs, error budget, resources, and dependencies are monitored.
- [ ] Alert state and notification delivery are tracked.
- [ ] Scope is not expanded when abnormal signals appear.
- [ ] Experiment stops immediately if any stop condition appears.

### After Testing

- [ ] Fault is removed or has expired.
- [ ] Configurations and workloads return to expected states.
- [ ] SLIs and dependencies recover.
- [ ] Queues/retries/backlogs are no longer rising abnormally.
- [ ] Alert resolves and test receiver receives the update.
- [ ] Evidence and timeline are saved.
- [ ] Conclusions, action owners, and deadlines are documented.
- [ ] Environment is confirmed safe for reuse by its owner.

## Conclusion

Controlled fault injection validates fault tolerance and alert reliability under near-realistic conditions. Start from a hypothesis and steady state; confirm authorization, environment, and dependencies; bound blast radius, duration, and impact share; monitor SLIs alongside the full notification path; and always have stop conditions, a kill switch, and a recovery procedure. Consider an experiment complete only after the fault is removed, the system recovers, and evidence is reviewed. Every test must remain within authorized scope with clear accountability.
