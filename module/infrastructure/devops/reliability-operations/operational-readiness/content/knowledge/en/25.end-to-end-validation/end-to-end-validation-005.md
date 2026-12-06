# Scoped Fault Simulation and Safe Stop Conditions

A service can pass functional, load, and deployment tests and still fail when a dependency slows down, a node loses connectivity, or an infrastructure zone becomes unavailable. Architecture documents often describe retry, failover, circuit breaker, and autoscaling mechanisms; however, reading configuration alone does not prove those mechanisms work under realistic conditions. Controlled fault simulation lets teams verify how systems and operators react when a reliability assumption breaks.

Within **DevOps Reliability Operations – Operational Readiness**, fault simulation must be designed as an experiment with an explicit hypothesis, scope, impact bounds, observability, and stop conditions. The team must know precisely which fault will be injected, on which resources, for how long, which metrics prove the system stays safe, and who has authority to abort immediately. Results must confirm or refute a fault-tolerance hypothesis while generating action items whenever gaps appear.

## Distinguishing Fault Simulation, Fault Injection, and Chaos Engineering

These terms are related but not identical:

- **Fault simulation:** creating an intentional failure scenario to observe how the system handles it. The scenario may be simulated via tabletop exercises, test harnesses, or engineering environments.
- **Fault injection:** actively introducing a specific fault into a component or path—such as adding network latency, stopping a pod, or making a dependency return errors.
- **Chaos engineering:** a systematic empirical discipline for testing assumptions about distributed system behavior under turbulent or faulty conditions. It begins from steady state, forms a hypothesis, runs controlled experiments, and uses results to improve resilience.
- **Resilience testing:** activities verifying the ability to maintain functionality, tolerate faults, recover, and operate when components degrade or fail.

Fault injection is a technique usable within chaos engineering. Running a single fault simulation does not automatically constitute a chaos engineering program without hypotheses, risk controls, measurement, and organizational learning.

### Simulation Layers

| Layer | Simulation Approach | What Can Be Tested |
|---|---|---|
| Tabletop | Present hypothetical scenarios to participants without touching systems | Decisions, roles, escalation, and communication |
| Application/test harness | Use mocks, proxies, or test doubles to induce faults | Retries, timeouts, circuit breakers, and response handling |
| Component/environment | Stop processes, pods, or nodes in isolated environments | Restarts, rescheduling, health checks, and recovery |
| Network/dependency | Add bounded latency, packet loss, timeouts, or DNS failures | Timeout budgets, retry storms, failover, and dependency isolation |
| Data/storage | Slow down I/O or simulate read/write errors on test data | Queueing, backpressure, consistency, and recovery |
| Platform/region | Simulate losing a zone or partial capacity | Redundancy, traffic shifting, and DR decisions |
| Operational process | Simulate unacknowledged pages, missing permissions, or tool outages | On-call, runbooks, escalation, and continuity |

Not every layer belongs in production. Start at the lowest-impact layer sufficient to test the hypothesis. Increase realism only once the team understands the scope, has guardrails, and has proven stop/recovery capabilities.

## Starting with a Testable Hypothesis

An experiment must answer a specific question. Avoid vague goals like "test if the system is resilient." Hypotheses should describe steady state, the injected fault, expected behavior, and success criteria.

Example:

> When one orders-api pod is terminated under normal traffic, Kubernetes schedules a replacement pod within the target time; request success rate and p95 latency remain within guardrails; no orders are lost or duplicated.

This hypothesis can be verified via pod states, recovery time, API SLIs, and business transactions. If a pod is recreated yet requests fail for an extended time or orders duplicate, the experiment fails.

### Defining Steady State

Steady state is the normal condition the team wants the system to maintain before, during, and after the experiment. Do not rely solely on CPU or process state; prioritize indicators reflecting user and business experience.

Example steady state for an API:

- Request success rate within SLO thresholds.
- p95/p99 latency within defined bounds.
- No degradation in business transaction completion rates.
- Stable queue backlogs and oldest message age.
- Database replication lag and connection pools within limits.
- No spikes in duplicates, timeouts, or retries.
- Error budget burn rate below alert thresholds.

Establish a baseline and observation window before injecting faults. If the system is already unstable beforehand, results will be hard to interpret and impact may worsen. Never start solely because a dashboard shows green; verify sufficient metrics, zero active incidents, and healthy dependencies.

### Writing Hypotheses and Success Criteria

A hypothesis should contain:

1. **Context:** service, environment, dependencies, and load state.
2. **Steady state:** metrics or business outcomes to preserve.
3. **Injected fault:** what fault is created and where.
4. **Expected behavior:** which mechanisms must respond.
5. **Success criteria:** thresholds, durations, and evidence.
6. **Failure criteria:** what disproves the hypothesis.
7. **Safety condition:** what forces an immediate stop.

Additional examples:

| Component | Hypothesis |
|---|---|
| Cache | When a cache node stops responding, the API keeps serving requests within latency limits via fallback; the database does not overload |
| Payment provider | When the provider times out, the client executes bounded retries, opens the circuit breaker, and creates no duplicate payments |
| Message broker | When a broker replica disconnects, producers/consumers continue per defined semantics and backlogs recover within target times |
| DNS | When one resolver becomes unavailable, workloads switch to the backup resolver without widespread errors |
| Node pool | When one node leaves the pool, workloads reschedule while capacity and queue age remain within bounds |
| On-call | When primary fails to ACK, secondary and escalation routes receive pages within committed times |

## Designing Scope and Bounding Blast Radius

Blast radius is the maximum extent of impact if an experiment behaves unexpectedly. Scope must be bounded by concrete targets, not vague descriptions like "a few instances."

Before executing, define:

- Involved services, components, and dependencies.
- Exact environment, account/project, cluster, namespace, region, and zone.
- Exact resource IDs, workload labels, or selectors.
- Potentially affected tenants, user cohorts, or traffic percentages.
- In-scope request types, data, and transactions.
- Maximum concurrent affected instances.
- Injection duration and automatic expiration timestamp.
- Components excluded from the experiment.
- Traffic paths and shared dependencies.

### Bounding Across Dimensions

| Dimension | Control Mechanism | Example |
|---|---|---|
| Environment | Allow only approved environments | Staging before production |
| Resources | Specific ID/label selectors; avoid wildcards | One canary pod in namespace orders |
| Quantity | Limit concurrent instances or nodes | At most one node per zone |
| Traffic | Limit cohort or request percentage | 1–5% internal traffic |
| Duration | TTL and automatic timeout | Inject at most 2 minutes |
| Fault type | Single fault type in initial experiments | Network latency only, not combined with packet loss |
| Data | Test data or non-destructive operations only | Never delete volumes holding production data |
| Permissions | Dedicated principal, tight scope, short-lived | Experiment runner acts on one namespace only |

Percentages and durations in examples are not safe defaults for every system. Appropriate levels depend on traffic, redundancy, dependencies, SLOs, and recovery capability. Even impacting one pod can cause an outage if that pod holds unique state or handles all traffic.

### Expanding Scope Gradually

A prudent progression:

1. Test failure logic using mocks or test harnesses.
2. Run in a sandbox/lab.
3. Run in staging with equivalent topology and dependencies.
4. Run as a canary on a single production resource or small cohort if approved.
5. Expand conditionally after each tier meets criteria.

Do not expand scope simply because the first experiment caused no errors. The experiment may have failed to trigger the target failure mode, or metrics may lack sensitivity. Before each expansion, re-check hypotheses, baselines, dependencies, and production state.

## Categorizing Simulatable Faults

Choose fault types based on real risks and assumptions needing verification.

### Process and Workload Failures

- Stop a process or container.
- Kill a pod to check rescheduling.
- Cause readiness probes to fail for a bounded window.
- Trigger controlled restarts or crashes on test workloads.
- Make workers stop pulling new jobs while finishing active ones.

Check restart policies, replica redundancy, graceful shutdown, readiness, queue redelivery, and duplicate handling. Never force-kill stateful processes without understanding corruption risks.

### Network Faults

- Increase latency between two components.
- Introduce packet loss or bandwidth caps.
- Temporarily refuse connections to a dependency.
- Simulate slow DNS lookups or unresponsive resolvers.
- Inject connection resets or timeouts.

Check timeout budgets, retry policies, connection pools, circuit breakers, fallbacks, and protection against retry storms. Network faults can hit multiple services if applied at shared nodes or subnets; pinpoint the injection point accurately.

### Dependency Failures

- Mock a provider returning HTTP 5xx or timing out.
- Make caches unavailable.
- Simulate slow brokers or rejected publishes.
- Make a database replica refuse connections.
- Simulate external APIs returning invalid responses.

Check bulkheads, fallbacks, queue buffering, idempotency, dead-letter handling, and recovery once dependencies return. Never create real external transactions without sandboxes or proper approvals.

### Resource Pressure

- Cap CPU or memory in test containers.
- Slow down disk I/O or raise storage latency.
- Cap connections or file descriptors in test environments.
- Induce controlled queue backlogs.
- Reduce a node pool's capacity within limits.

Check autoscaling, backpressure, admission control, load shedding, and capacity headroom. Never intentionally fill disks or memory on shared hosts without reliable caps and abort controls.

### Platform and Availability Zone Faults

- Take a node or replica offline.
- Simulate a zone receiving no traffic.
- Test shifting traffic to backup zones.
- Simulate slow control-plane APIs in a lab.
- Check services when observability or deployment tools are temporarily unavailable.

Region/zone experiments carry large blast radii and typically require change approvals, business coordination, an incident commander, and a dedicated recovery plan. Never use production as the first proving ground for an unrehearsed scenario.

### Human and Operational Failures

Not every fault needs injection into technical systems. You can simulate:

- Primary on-call failing to ACK.
- On-call lacking required permissions.
- Inaccessible dashboards or runbook links.
- Delayed deployment approvals or unavailable approvers.
- Vendor support unresponsive within expected windows.
- Outage of primary communication channels.
- Incomplete shift handoffs.

These exercises test ownership, escalation, continuity, and decision-making when tools or people are unavailable.

## Guardrails and Safe Stop Conditions

Guardrails are limits an experiment must respect. Stop conditions are triggers forcing immediate cessation of injection or initiation of recovery. Both must be defined upfront with metrics, data sources, thresholds, and authorized triggers.

### Guardrails Should Include

- Error rates, latency, and business completion.
- SLO burn rate and error budget.
- Queue backlogs, oldest message age, and retry rates.
- Database connections, replication lag, and storage health.
- CPU, memory, disk, network, and capacity headroom.
- Healthy replica/node counts and quorum.
- Affected tenant counts or traffic percentages.
- Maximum injection duration.
- Error or retry count caps.
- Absence of concurrent production changes in the same failure domain.

### Example Stop Conditions

| Condition | Action |
|---|---|
| Error rate exceeds approved threshold in observation window | Stop injection and restore traffic/workloads |
| p95/p99 latency breaches SLO or guardrail threshold | Halt experiment, inspect dependencies |
| Business transactions fail or show signs of duplication/loss | Stop immediately, preserve evidence, and page service owner |
| Queue age or replication lag exceeds limits | Stop generating load/faults, assess data safety |
| Healthy replicas drop below redundancy floor | Stop fault injection |
| Out-of-cohort tenant affected | Abort and handle as an incident |
| Metrics unavailable or communication lost with observer | Stop experiment due to loss of control |
| Injection exceeds TTL or cleanup fails to confirm | Trigger kill switch and escalate |
| Unrelated production incident occurs | Cancel or halt exercise per policy |

Thresholds must be approved by service owners and reliability leads based on SLOs and baselines. Never copy illustrative numbers from articles directly as operational thresholds.

### Observation Windows and Recovery Time

Every experiment needs:

- Pre-injection baseline window.
- Injection duration.
- Observation window while the fault is active.
- Post-stop recovery window.
- Maximum time allowed to confirm steady state returns.

Do not declare success the moment a fault turns off. Systems may need time to drain queues, finish retries, sync data, or rebuild redundancy. Verify post-recovery state as well.

## Kill Switches, Cleanup, and Recoverability

Experiments must have explicit stop mechanisms that work even if automation fails. Do not rely on a single script if that script could lose connectivity or be disrupted by the very fault being tested.

### Kill Switches

A kill switch may be:

- An abort button in the experiment controller.
- Commands disabling experiments or revoking fault rules.
- Automatic TTLs expiring injections.
- Feature flags or policies blocking the experiment runner.
- Independent manual procedures executable by authorized operators.

Kill switches must be tested before running impactful experiments. Facilitators and observers must know how to activate them; permissions must exist and be verified prior to starting.

### Cleanup

After injection stops, verify:

- Fault rules, network policies, or chaos resources are removed.
- Pods/nodes/processes returned to desired states.
- Traffic routes, feature flags, and dependency configs are restored.
- Queue backlogs, retries, and replication lag returned within bounds.
- Experiment runner no longer holds temporary permissions or sessions.
- No lingering temp resources, jobs, or scheduled actions can re-trigger faults.
- Alert silences/maintenance windows are removed on time.
- System reaches steady state within the recovery window.

Cleanup must be idempotent and safely re-runnable. If cleanup fails, do not close the experiment; transition to the appropriate incident or recovery runbook.

### Distinguishing Abort and Rollback

Abort halts the experiment and stops creating further faults. Rollback reverts changes or configurations to prior states where possible. The two differ: stopping network delay does not automatically revert a deployment that happened during testing. Experiment plans must address both.

Do not assume all faults are reversible. If a simulation causes side effects such as sent messages, committed transactions, or rotated credentials, a compensation/reconciliation plan is required.

## Observing the System Throughout the Experiment

Experiments without reliable telemetry prove nothing. Before injecting, confirm dashboards, logs, traces, and alerts work; observers have access; clocks are synchronized; and metric resolution fits the fault duration.

### Combining Three Telemetry Types

- **Metrics:** show impact magnitude and trends, such as request rate, error rate, latency, saturation, queue age, and replica health.
- **Logs:** provide details on errors, retries, timeouts, restarts, failovers, and cleanup.
- **Traces:** show which dependencies requests traverse, where time is spent, and how errors propagate.

Include business signals where needed: completed orders, payment successes, persisted records, duplicate transaction counts, or workflow processing times.

### Observing from Outside the Service

Do not rely solely on internal metrics of the component under test. A pod may report Ready while users cannot complete transactions. Use synthetic transactions or canary requests from a client perspective, combined with business outcomes and dependency telemetry.

### Recording Timestamps and Timelines

Capture milestones:

- Experiment approved and started.
- Baseline captured.
- Fault injection started.
- Metric/alert thresholds reached.
- Abort/stop requested.
- Fault removed and cleanup completed.
- Service steady state restored.
- Experiment closed.

Timelines allow measuring time to detect, react, recover, and analyze events. Synchronize clocks across experiment controllers, monitoring, and incident tools to avoid skew.

## Approvals and Pre-Execution Readiness

Production-impacting experiments must be treated as risky changes. Approval levels depend on scope and fault type.

Before starting, confirm:

- Hypothesis, steady state, and success criteria are documented.
- Target selectors and blast radius underwent independent review.
- Service owner, experiment owner, and approver signed off.
- Incident commander or operations lead knows execution timing if impact may be significant.
- No conflicting incidents or maintenance in the same failure domain.
- Dashboards, alerts, logs, and observers are ready.
- Guardrails, stop conditions, and kill switches have been tested.
- Cleanup/rollback/recovery procedures are executable.
- Experiment runner permissions are scoped to exact resources and time-bound.
- Business owners and support are notified when needed.
- Backup communication channels and an abort authority are available.
- A containment plan exists if faults spread out of scope.

### Permissions and Separation of Duties

Experiment runners should use dedicated principals authorized only to inject approved fault types on selected resources. Never grant cluster-admin or cloud-wide admin roles when an experiment touches only one namespace or service.

For high-risk experiments, separate roles:

- Experiment owner designs hypotheses and owns outcomes.
- Approver reviews scope and risks.
- Operator executes or monitors tooling.
- Observer watches metrics and logs the timeline.
- Abort authority holds power to stop without waiting on the experiment author.

One person may wear multiple hats in small drills, but abort authority must always be clear and unblocked by lengthy approval chains.

## Selecting Tools and Injection Points

Tools must fit the environment and fault type. Use test harnesses, proxies, service meshes, orchestrators, or dedicated chaos platforms. Some ecosystems offer tools like Chaos Mesh, LitmusChaos, or AWS Fault Injection Service; tool selection must evaluate target scoping, auditing, TTLs, cleanup, RBAC, and observability integration.

Evaluate tools on:

- Can it precisely scope namespaces, workloads, tags, or resource IDs?
- Does it support Time-To-Live (TTL) and automatic cleanup?
- Is there an independent kill switch and clear experiment status?
- Does it keep audit trails for creators, approvers, and operators?
- Can permissions be restricted by fault type and resource?
- Does it offer dry-runs or target previews before injection?
- Does it support scheduling, concurrency limits, and duplicate-run prevention?
- Does it integrate with metrics/alerts for conditional aborts?
- If the tool's control plane fails, can faults persist indefinitely?

The injection point must sit at the exact boundary the hypothesis tests. To test timeouts between an API and a payment provider, injecting at a proxy or dependency test endpoint may be more accurate than breaking an entire node hosting unrelated workloads.

Do not run multiple fault types simultaneously in an initial experiment before individual impacts are known. Once individual failure modes are understood, combined scenarios can test interactions, backed by fresh hypotheses and guardrails.

## Experiment Execution Workflow

A sample workflow:

~~~mermaid
flowchart TD
    A[Define hypothesis and success criteria] --> B[Select targets, scope, and blast radius]
    B --> C[Review risk, approvals, and permissions]
    C --> D[Verify baseline, telemetry, and kill switch]
    D --> E{Ready?}
    E -- No --> X[Postpone and fix preconditions]
    E -- Yes --> F[Start fault injection]
    F --> G[Observe steady state and guardrails]
    G --> H{Stop condition?}
    H -- Yes --> I[Abort, cleanup, and recovery]
    H -- No --> J[Duration/criteria met?]
    J -- No --> G
    J -- Yes --> K[Stop injection and cleanup]
    K --> L[Verify steady state recovery]
    I --> M[Evaluate and store evidence]
    L --> M
    M --> N[Action items and runbook updates]
~~~

### Before the Experiment

1. Write hypothesis, steady state, and success/failure criteria.
2. Lock down targets via specific resource IDs or selectors.
3. Calculate blast radius and identify potentially affected dependencies.
4. Confirm change/experiment approvals and abort authority.
5. Check baselines, dashboards, alerts, logs, and synthetic checks.
6. Test kill switches and cleanup in an appropriate environment.
7. Verify permissions, TTLs, schedule, and communication channels.
8. Record experiment ID and start time.

### During the Experiment

1. Capture baseline and confirm steady state holds.
2. Start a single fault matching the exact target and duration.
3. Observer watches metrics, business signals, and alerts.
4. Compare observations against guardrails in every window.
5. Stop immediately if a stop condition triggers or observer loses control.
6. Never widen scope while troubleshooting an unexpected outcome.
7. Record timeline, decisions, and actions.

### After the Experiment

1. Remove fault and verify cleanup.
2. Monitor system until steady state returns.
3. Verify data integrity, queues, retries, replication, and business transactions.
4. Revoke temporary permissions/sessions and remove maintenance silences.
5. Compare pre-, during-, and post-experiment metrics.
6. Record whether the hypothesis was confirmed, refuted, or inconclusive.
7. Create action items with owners and deadlines.
8. Update runbooks, alerts, or architecture as needed.

## Example: Simulating Termination of an orders-api Pod

An orders service runs multiple replicas in Kubernetes. The team wants to verify that when one pod dies abruptly, workloads reschedule and users continue completing transactions.

### Hypothesis

When one pod in the canary replica set terminates, the deployment controller creates a replacement pod; request success rate stays within SLO, p95 latency stays under the guardrail, and no orders are lost or duplicated.

### Scope

- Only one canary pod in the orders namespace of an approved environment.
- No impact on databases, message brokers, or payment providers.
- Do not run if healthy replicas sit below the redundancy floor.
- Bounded fault duration with automatic cleanup.
- Predefined traffic and tenant cohort.

### Guardrails

- Request success rate does not drop below approved thresholds.
- p95 latency stays within threshold over the observation window.
- Zero duplicate or lost business transactions.
- Healthy replicas do not drop below minimum.
- Queue age and retry rates stay within limits.

### Execution and Verification

Before injecting, confirm the pod belongs to the right workload and is not the sole stateful pod. Check deployment replica counts, readiness, PDBs, node health, queues, and dashboards. Inject the fault on one target; track pod termination, replacement scheduling, readiness, and synthetic order flows.

If the replacement pod fails to become Ready within timeout or business metrics degrade, abort the experiment and page service on-call. Once complete, verify replica counts, endpoint routing, request success, queues, and order data. Save the timeline with the experiment ID.

### Possible Outcomes

- **Pass:** replacement pod becomes ready within target, SLIs and business flows remain stable.
- **Fail:** replacement is slow, request errors exceed thresholds, or transactions are inaccurate.
- **Inconclusive:** missing telemetry, unstable baseline, or fault missed the target.

Inconclusive must never be recorded as Pass. Fix instrumentation or experiment design and re-run.

## Example: Simulating Payment Provider Timeouts

Orders service calls a payment provider through a client configured with timeouts, retries, and circuit breakers. The team wants to prove a slow provider neither exhausts connection pools nor creates duplicate payments.

Design:

- Use a provider sandbox or test proxy capable of inducing timeouts.
- Apply only to tagged test/canary requests.
- Never send live transactions to the production provider without approval and safeguards.
- Cap request rates and injection duration.
- Verify idempotency keys, retry budgets, circuit breakers, and fallbacks.

Success criteria:

- Timeouts stay within the overall request budget.
- Retries are bounded and jittered per policy.
- Circuit breaker opens when triggered, then transitions half-open/closed as expected.
- Connection pools and worker capacity do not exhaust.
- Zero duplicate payments.
- Orders transition to pending/reconciliation states per rules.
- Upon provider recovery, backlogs drain and transaction states reconcile.

Stop conditions:

- Test transactions cause unexpected side effects.
- Duplicate payments or unclear data states are detected.
- Error rates increase in out-of-scope cohorts.
- Retry rates or queue age exceed limits.
- Proxy cannot remove the fault or target cannot be confirmed.

This experiment tests both technical resilience and business correctness. An API returning 503 as expected is insufficient to pass if orders are persisted in the wrong state.

## Handling Experiments That Trigger Real Incidents

Experiments can cause unintended impact. When they do, prioritize incident containment and user protection; "testing in progress" is never an excuse to delay response.

### Response Procedure

1. Abort the experiment using the kill switch.
2. Stop all related injections or rollouts.
3. Remove faults and verify cleanup; if cleanup fails, switch to the recovery runbook.
4. Notify service on-call/incident commander and open an incident record.
5. Assess actual impact, scope, data, and dependencies.
6. Apply mitigations/rollbacks as directed by the incident commander.
7. Preserve timelines, logs, experiment configs, and audit evidence.
8. Verify steady state and data integrity before closing the incident.
9. Cancel follow-on experiments in the same failure domain until reviewed.

### Distinguishing Experiment Abort from Incident Resolution

Abort merely halts the experiment. An incident is resolved only once the service and business operations are verified recovered per criteria. If the fault produced stray messages, transactions, or data corruption, complete reconciliation and data checks before closing.

Post-incident, do not immediately re-run the same experiment just to prove it can pass. Review root causes, update scope/guardrails, and obtain fresh approvals first.

## Recording Outcomes and Learning

Experiment records should store:

- Experiment ID, service, environment, and owner.
- Hypothesis, steady state, and success criteria.
- Fault type, target selector, resource IDs, and blast radius.
- Approvals, operator, observer, and abort authority.
- Timestamps for baseline, injection, abort/stop, cleanup, and recovery.
- Pre/during/post metrics, alerts, and business signals.
- Actions and decisions along the timeline.
- Outcome: pass/fail/inconclusive.
- Incident link if applicable.
- Findings, action owners, due dates, and verification methods.
- Updated runbook/architecture/alert versions.

Never record secrets, tokens, or customer data in experiment records. Store only links to access-controlled systems.

### Classifying Findings

- **Resilience gap:** system fails to tolerate faults as hypothesized.
- **Detection gap:** faults occur, but metrics/alerts fail to detect or alert too late.
- **Recovery gap:** recovery mechanisms are slow or broken.
- **Operational gap:** on-call lacks steps, permissions, or proper escalation.
- **Scope/control gap:** selectors are too broad, TTLs fail, or cleanup is incomplete.
- **Data correctness gap:** transactions, ordering, consistency, or idempotency are violated.
- **Evidence gap:** insufficient telemetry or timestamps to conclude.

Every finding needs severity, impact, owner, deadline, action, and verification method. If a critical finding undermines a core resilience hypothesis, revisit production readiness and go-live gates.

## Experiment Record Template

Records can be managed in YAML or an experiment tool:

~~~yaml
experiment:
  id: EXP-ORDERS-2026-014
  service: orders-api
  environment: staging
  owner: orders-reliability
  hypothesis: >
    One canary pod termination is recovered within the target
    while API and order-completion SLI remain within guardrails.
  steady_state:
    request_success_rate_min: 0.999
    p95_latency_max_ms: 500
    order_duplicate_count_max: 0
  fault:
    type: pod_termination
    target:
      namespace: orders
      workload: orders-api
      cohort: canary
      max_targets: 1
    duration_seconds: 60
  safety:
    max_duration_seconds: 120
    require_healthy_replicas_min: 3
    abort_on:
      - request_success_rate_below_guardrail
      - p95_latency_above_guardrail
      - order_data_integrity_failure
      - observer_or_telemetry_unavailable
    kill_switch: experiment-controller-abort
    cleanup_required: true
  approvals:
    service_owner: approved
    change_record: CHG-2026-014
  roles:
    operator: sre-oncall
    observer: reliability-engineer
    abort_authority: incident-commander
  result:
    status: planned
    evidence_location: experiments/EXP-ORDERS-2026-014
~~~

This structure is illustrative, not a drop-in schema for every chaos tool. Metric names, selectors, TTLs, and statuses must match your actual tooling. The example targets staging; promoting to production requires re-evaluating and re-approving scope, guardrails, communication, and recovery plans.

## Testing the Experiment Itself Before Running

Experiment controllers or scripts can also contain bugs. Before use, verify:

- Selector previews match exact targets and counts.
- Dry-runs mutate no resources.
- TTLs automatically terminate injections.
- Abort/kill switches work.
- Cleanup removes all fault resources.
- Permissions do not exceed approved scope.
- Audit logs record actor and timestamp.
- Controller retries do not spawn duplicate faults.
- Losing connectivity to the controller does not leave faults active forever.
- Staging configs cannot accidentally target production.

With automation, enforce environment allowlists, resource labels, and policy validation. Reject broad selectors like cluster-wide or unbounded wildcards. If target counts differ from expectations, refuse execution rather than auto-adjusting scope.

## Common Pitfalls

- **Missing hypotheses:** injecting faults without knowing what must be proven.
- **Undefined steady states:** unable to distinguish new failures from pre-existing degradation.
- **Overly broad scope:** a single experiment hits unintended services or tenants.
- **Injecting multiple faults simultaneously:** obscures root causes when systems degrade.
- **Missing stop conditions:** experiments continue despite deteriorating SLIs or data correctness.
- **Untested kill switches:** operators have no way to intervene when needed.
- **Relying solely on automatic cleanup:** controller bugs leave faults dangling.
- **Watching only infrastructure metrics:** overlooks business transactions and data.
- **No dedicated observer:** operators execute and miss abort signals simultaneously.
- **Running production before staging:** uses live users to discover experiment design flaws.
- **Confusing abort with recovery:** faults stop, yet services/data remain unsafe.
- **Concluding Pass from incomplete data:** fails to distinguish inconclusive from success.
- **Not updating runbooks:** findings recur in later drills.
- **Unverified target selectors:** targets wrong environments or workloads.

## Evidence Required in Operational Readiness Review

Reviewers should verify:

- Experiments have clear objectives, hypotheses, steady states, and success criteria.
- Fault types and injection points fit the failure modes under test.
- Targets, environments, resource IDs, cohorts/tenants, and exclusions are defined.
- Blast radius, target counts, traffic, and durations are bounded.
- Baselines, dashboards, alerts, logs, traces, and business signals are ready.
- Guardrails and stop conditions specify metrics, thresholds, windows, and actions.
- Kill switches, TTLs, cleanup, and recovery paths are tested.
- Experiment runners have least-privilege, time-bound permissions.
- Owners, approvers, operators, observers, and abort authorities are assigned.
- Change approvals, communication, and incident processes match impact levels.
- Experiment controllers support selector previews, dry-runs, auditing, and concurrency locks.
- Results include timelines, pre/during/post metrics, and pass/fail/inconclusive status.
- Data integrity, queues, retries, replication, and business transactions are verified.
- Findings have owners, deadlines, and post-fix verification methods.
- Processes exist to escalate out-of-bounds impacts into incidents.
- Production experiments have justification, small scope, safety gates, and supporting staging evidence.

If independent stopping is impossible, targets cannot be pinpointed, or user/data impacts cannot be observed, the experiment is not ready to run. ORR must record gaps, affected services, and conditions required before accepting operability.

## Sustaining a Post-Go-Live Fault Simulation Program

Service owners own service hypotheses and SLIs; SRE/reliability engineers design and evaluate experiments; platform owners govern tooling, permissions, and failure domains; operations/on-call practice runbooks and escalations; security/IAM reviews experiment runner permissions; business owners confirm impact bounds and transaction limits; incident commanders hold abort authority when drills trigger real incidents.

Start with small, repeatable, controlled experiments and expand based on evidence. Re-run whenever architecture, dependencies, retry policies, autoscaling, deployment topology, or ownership change. After each experiment, verify action items, update runbooks and alerts, and only then schedule recurring runs. Never leave old scheduled experiments running once targets or architectures have changed.

Scoped fault simulation with safe stop conditions validates resilience assumptions with real evidence. When hypotheses are sharp, targets small, blast radius bounded, telemetry thorough, kill switches functional, and findings converted into owned improvements, organizations have a sound basis for assessing resilience in Operational Readiness Reviews.
