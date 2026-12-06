# Scope Limits and Stop Conditions for Self-Healing Actions

> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chapter:** Tools and Automation

Self-healing allows a system to detect specific abnormal states automatically and execute predefined recovery actions, such as replacing a failing replica, shifting traffic away from an unhealthy instance, or adjusting worker counts within safe bounds. Automation can shorten reaction times and reduce on-call toil, yet a self-healing action lacking clear limits can amplify an incident: restarting everything simultaneously, causing retry storms, exhausting remaining capacity, or modifying data outside expected boundaries.

Therefore, every self-healing action must have **an allowed scope, start preconditions, impact limits, success criteria, and stop conditions**. The system must know when it is permitted to act autonomously, how far it may go, when it must stop, and when to hand decision-making back to humans. The goal is controlled recovery that keeps users safe and protects the remaining healthy parts of the system.

This lesson belongs to service incident management capabilities: detection, impact classification, Incident Command organization, investigation, mitigation, recovery verification, emergency communications, postmortems, runbook improvement, and drills. Self-healing automation must be designed as part of the response mechanism, with clear observability, auditing, and intervention authority.

## 1. Learning Outcomes

After completing this lesson, learners can:

1. Explain the benefits and risks of self-healing actions in service environments.
2. Define target scopes, blast radius, and resources prohibited from modification.
3. Design preconditions, invariants, attempt limits, rate caps, and execution durations.
4. Define stop conditions based on success, failure, side effects, and telemetry quality.
5. Apply circuit breakers, cooldowns, deduplication, idempotency, and concurrency limits to prevent error amplification.
6. Distinguish permitted autonomous actions from actions requiring approval or Incident Commander coordination.
7. Log events, metrics, decisions, and outcomes for auditing and continuous improvement.
8. Test actions under normal conditions, partial failures, missing telemetry, and limit-breach scenarios.

## 2. What Is a Self-Healing Action?

A self-healing action is an automated operation triggered when the system detects a defined condition and performs a change intended to restore or maintain service health. Examples:

- Replacing a pod that fails readiness/liveness policies.
- Shifting traffic away from an instance failing health checks.
- Scaling up workers within approved capacity limits.
- Opening a circuit breaker to stop requests from hitting a failing dependency.
- Pausing consumers or throttling processing rates when downstream is unresponsive.
- Rolling back a rollout when a canary gate detects an SLI breach.
- Failing over to a standby replica or region following a rehearsed procedure.

Not every automation is self-healing. Tasks that send notifications, create tickets, or gather snapshots mainly assist human operators. Tasks that mutate production state must be treated as impactful actions with matching guardrails.

### Classification by Impact Level

| Level | Examples | Suggested controls |
|---|---|---|
| **Read-only / observe** | Collect metrics, open traces, capture state | Read permissions, time limits, and data protection |
| **Low-impact reversible** | Mark instance unhealthy, drain new traffic from one instance | Allowlist, health verification, and rollback |
| **Bounded state change** | Restart one replica, scale workers within bounds | Target limits, concurrency, retries, and cooldowns |
| **High-impact change** | Broad rollback, regional failover, service-wide routing shift | Approval, canary, incident coordination, and reversal plan |
| **Data-affecting / hard to reverse** | Replay transactions, repair data, purge queues, alter schemas | Dedicated process, authorized approvals, multi-layer controls; never automate casually |

Impact depends on architecture and workload. Restarting a stateless worker may carry low risk; restarting a stateful process or one mid-transaction can cause severe consequences.

## 3. Guardrail Design Principles

### 3.1. Limit Blast Radius Before Optimizing Speed

Specify precisely which service, cluster, namespace, region, tenant, or instance group the automation may touch. Start with the smallest scope sufficient to address the symptom. Expand scope only when outcomes and safety conditions permit.

Never use broad wildcards or unverified selectors for impactful actions. One wrong label can cause automation to touch unintended systems.

### 3.2. Fail Safe When Data Is Insufficient

If required telemetry is stale, disconnected, or cannot resolve the target, automation should stop or move to a safe state by design. Never assume missing means healthy or treat stale data as current state.

### 3.3. Every Action Execution Must Be Bounded

Each run must cap target count, concurrency, retry attempts, total duration, and maximum delta. Never let a controller loop infinitely or keep expanding scope simply because the trigger condition persists.

### 3.4. Provide a Stop Path and Intervention Authority

There must be ways to halt automation, disable rules, or switch to manual mode. On-call responders and the Incident Commander must know what automation is running, what it affects, and how to stop it per policy.

### 3.5. Separate Detection from Action Decisions

An alert can trigger data collection, yet not every alert qualifies for a production change. Between trigger and action, verify preconditions, policies, and scope.

### 3.6. Never Let Automation Self-Escalate Permissions

Actions must run strictly within granted permissions. Never fetch broader credentials, cross namespace/region allowlists, or bypass approvals just because an incident is active.

## 4. Defining Action Scope

Before enabling automation, explicitly document targets and boundaries.

| Scope dimension | Question to answer | Example limit |
|---|---|---|
| **Service** | Which service may be affected? | Only `checkout-api` |
| **Environment** | Does it apply to production, staging, or development? | Only registered production clusters |
| **Cluster / namespace** | Where is automation allowed to mutate? | Namespace `commerce`, allowlisted clusters |
| **Region / zone** | May multiple regions be altered at once? | One region at a time |
| **Instance / replica** | At most how many targets per run? | One replica within one pool |
| **Tenant / customer segment** | Which customer groups may be affected? | Only test tenants or canary cohorts |
| **Traffic share** | At most how much traffic may shift? | A bounded share per rollout policy |
| **Time window** | When is automation allowed to run? | While policy remains active |
| **Action class** | Which types of operations are permitted? | Bounded restarts; no data edits |
| **Owner / approver** | Who owns and who approves? | Service owner and duty approver per policy |

### Blast Radius and Progressive Expansion

A safe strategy typically starts with one target or a small slice of traffic, observes the result, and only then considers the next step. For example:

1. Act on one replica confirmed unhealthy.
2. Wait for readiness and request metrics to stabilize.
3. Verify remaining capacity and pool error rate.
4. Proceed to the next target only if all guardrails remain satisfied.
5. Stop and escalate if errors spread or capacity drops below threshold.

Never assume "one at a time" is always safe. If one replica is the sole node serving a partition, even a single-target action can cause an outage. Understand topology, redundancy, and workload before setting limits.

## 5. Preconditions: Mandatory Checks Before Execution

A precondition is a requirement that must hold true before an action is allowed to start. If any critical condition fails or cannot be verified, automation must not proceed on its own.

### Precondition Categories

**Identity and scope**

- Target is on the allowlist and in the right environment.
- Service/namespace/region are clearly resolved.
- Action is currently permitted under active policy.
- No maintenance lock or change freeze blocks modifications.

**Signal quality**

- Trigger is confirmed via sufficiently fresh data sources.
- Symptom has persisted long enough or is backed by multiple independent signals per policy.
- Not a monitoring pipeline glitch or single isolated sample.
- Queries and labels return complete data for the target.

**Health and capacity**

- System retains sufficient healthy replicas/capacity after the planned action.
- Essential dependencies are in an acceptable state.
- No conflicting rollout, migration, or operation is running.
- Error budget or protection policy limits are not breached.

**Permissions and approvals**

- Service account holds only least-privilege permissions.
- Valid approval exists if the action requires human sign-off.
- Accountable owner and escalation path are resolvable.
- Automation is not disabled and the kill switch is not engaged.

### Example Preconditions

Before automatically replacing a replica, the system may require:

- Replica belongs to the targeted managed deployment.
- Replica failed consecutive health checks per policy.
- Pool retains enough healthy replicas to serve load.
- No other migration or rollout holds a change lock.
- Action has not run on the same target within the cooldown window.
- Telemetry and control plane are operating normally.

Concrete numbers must be set by service owners based on capacity, SLOs, failure modes, and drills; never copy generic thresholds from examples.

## 6. Invariants: Conditions That Must Always Hold

Preconditions are checked prior to running; invariants are properties that must remain true throughout execution. If an invariant is violated, automation must stop or transition to a safe state.

Examples:

- Never drop healthy replicas below the approved minimum.
- Never shift all traffic out of a region if the destination region lacks capacity.
- Never execute two concurrent changes on the same failure domain.
- Never lose in-flight data or break transaction ordering.
- Never restart all consumers in the same partition group simultaneously.
- Never exceed dependency concurrency or rate limits.
- Never alter resources outside the allowlist.
- Never delete or overwrite evidence needed for incident investigation.

### Invariants Must Be Measurable

A phrase like "do not degrade the service" is too vague. Translate it into measurable conditions, such as:

- Healthy replica count stays greater than or equal to the defined minimum.
- Queue oldest-message age does not exceed the protective threshold.
- Error rate stays below the stop threshold during the evaluation window.
- Shifted traffic percentage does not exceed the rollout limit.
- No signs of rising duplicate transactions or failed commits.

Each invariant needs a data source, freshness requirement, evaluation window, and behavior when unmeasurable.

## 7. Stop Conditions: When Must It Stop?

A stop condition halts automation from taking further actions. It must be defined before enabling automation—not invented mid-incident.

### 7.1. Stopping Because the Goal Was Achieved

- Symptoms improved per defined criteria.
- Health checks and SLIs stayed stable over the required observation window.
- Required actions completed.
- Target reached desired state.

Upon success, stop automation and enter monitoring/verification. Never keep restarting or scaling simply because an old trigger has not cleared yet.

### 7.2. Stopping Due to Ineffectiveness

- Action failed to improve target metrics after max attempts.
- The same target repeatedly reverts to an error state.
- Outcomes are inconsistent or unverifiable.
- Dependency remains down despite local service recovery.
- Repeated actions produce no actual state change.

When this occurs, switch to investigation or page the owner. Never raise retry counts indefinitely.

### 7.3. Stopping Due to Side Effects

- Pool error rate or latency worsens after the action.
- Healthy capacity drops below threshold.
- Queue backlog or oldest-message age spikes.
- Dependency becomes overloaded or rate-limited.
- Signs of duplicate processing, data loss, or inconsistent transaction state appear.
- Another failure domain begins degrading.

### 7.4. Stopping Due to Loss of Control

- Telemetry, control plane, or target verification permissions become unavailable.
- Target drops off the allowlist or configuration drifted.
- Lock/concurrency lease is lost.
- Conflicting rollout, migration, or operator action is detected.
- Incident Commander or authorized person orders a halt.
- Kill switch is activated.
- Maximum action duration expires or policy ceases to be valid.

### 7.5. Stopping Does Not Mean Abandoning the Service

After halting automation, the system must record the reason, maintain a safe state, and notify the owner/on-call responder. Runbooks must specify the manual next steps or escalation path. Never automatically pivot to a higher-impact action without authorization.

## 8. Bounding Attempts, Rate, and Concurrency

Automation can amplify incidents when multiple controllers react to the same symptom.

Limits to consider:

- **Max attempts:** maximum tries for the same target within an incident or window.
- **Cooldown:** minimum quiet period between consecutive actions.
- **Rate limit:** maximum actions per unit of time.
- **Concurrency limit:** maximum actions running simultaneously.
- **Global budget:** total maximum changes for a service or failure domain.
- **Deadline / TTL:** maximum allowed runtime for an action.
- **Backoff:** increasing wait intervals between retries, where retries make sense.

Limits must work together. For example, a limit of one action per minute can still cause rapid churn if dozens of independent controllers operate concurrently. Enforce limits per target, per service, and per failure domain.

### Preventing Retry Storms

- Use exponential backoff with jitter where appropriate.
- Deduplicate triggers sharing the same cause.
- Attach idempotency keys or operation IDs to avoid repeat execution.
- Never retry errors that cannot be fixed by retrying.
- Separate control-plane action retries from business request retries.
- Put circuit breakers in front of unresponsive dependencies.
- Cap total duration and retry counts.

A client-side timeout does not mean the action failed on the target. Before retrying, check operation status or idempotency keys to avoid duplicate execution.

## 9. Circuit Breakers, Cooldowns, and Kill Switches

These three mechanisms solve different problems.

| Mechanism | Purpose | When activated |
|---|---|---|
| **Circuit breaker** | Stop invoking a failing action or dependency | Error rate or timeouts exceed policy criteria |
| **Cooldown** | Prevent actions repeating too quickly after a run | After an action finishes or target state just changed |
| **Kill switch** | Immediately disable automated action execution | Operator/IC spots risk or misbehaving automation |

Circuit breakers require clear states: closed (allowing), open (blocking), and half-open (controlled probing). Transition intervals and probe counts should reflect actual failure modes, not arbitrary numbers.

A kill switch must:

- Be activatable by authorized personnel.
- Be checked along every action execution path.
- Emit audit logs and notifications.
- Not depend solely on the failing automation itself.
- Verify that all queued or in-flight actions have halted.
- Have a documented re-enable procedure with review and clear criteria.

Cooldowns do not replace stop conditions; circuit breakers do not replace blast-radius checks; kill switches do not replace manual operational plans.

## 10. Distinguishing Fully Automatic vs. Human-in-the-Loop

Not every action should run automatically.

| Operating mode | Description | Suited for |
|---|---|---|
| **Automatic** | System verifies preconditions and runs within limits | Repetitive, low-risk, reversible, and rehearsed actions |
| **Human approval** | Automation proposes action and waits for authorized confirmation | Significant changes or ones needing operational context |
| **Human initiated** | Responder picks runbook action; automation executes with guardrails | Situations needing human judgment with standardized execution |
| **Manual only** | Specialists execute via dedicated procedures | Data-affecting, hard-to-reverse, or high-risk operations |

Approval requires context: target, scope, rationale, expected impact, stop conditions, rollback, and approval expiry. A bare approve button without context turns human-in-the-loop into rubber-stamping.

If the approver does not respond or approval expires, automation must remain paused or escalate per policy. Never treat silence as consent.

## 11. Safe Execution Sequence

A self-healing action can follow this sequence:

1. Receive trigger and attach incident/event ID.
2. Deduplicate so multiple triggers do not start the same action.
3. Verify fresh telemetry, target, and environment.
4. Check preconditions, allowlist, invariants, and maintenance locks.
5. Calculate blast radius and cap target count.
6. Request approval if the action requires human confirmation.
7. Record operation ID, owner, and pre-change state.
8. Execute one bounded step.
9. Observe outcomes and side effects over the defined window.
10. Stop upon success, stop condition, or budget exhaustion.
11. Record outcomes, notify, and hand off if needed.

~~~mermaid
flowchart TD
    A["Trigger / alert"] --> B["Deduplicate and verify telemetry"]
    B --> C{"Valid target and preconditions?"}
    C -- "No" --> X["Do not execute; log reason and notify"]
    C -- "Yes" --> D["Check blast radius, invariants, and budget"]
    D --> E{"Human approval required?"}
    E -- "Yes" --> F{"Valid approval exists?"}
    F -- "No" --> X
    F -- "Yes" --> G["Execute bounded action"]
    E -- "No" --> G
    G --> H["Observe SLI, health, and side effects"]
    H --> I{"Stop condition or goal met?"}
    I -- "Success" --> J["Stop; verify and record result"]
    I -- "Risk / ineffective" --> K["Stop; trip circuit breaker and escalate"]
    I -- "Within limits" --> L{"Action budget remaining?"}
    L -- "Yes" --> G
    L -- "No" --> K
~~~

This sequence must run inside a proper control plane or automation framework. Never rely on a standalone script lacking locking, auditing, retry budgets, and a kill switch for high-impact actions.

## 12. Example: Self-Healing a Kubernetes Replica

Suppose a service has multiple replicas and one pod fails health checks. Automation may replace that replica if policy allows.

### Preconditions

- Pod belongs to an allowlisted deployment and namespace.
- Pod failed consecutive health checks per policy.
- Deployment retains sufficient healthy replicas and capacity.
- No conflicting rollout or migration is active.
- Control plane and telemetry are healthy.
- Action for this target has not run within cooldown.

### Limits

- Only one pod per failure domain at a time.
- Never touch stateful pods or pods processing non-idempotent work.
- Never drop healthy replicas below minimum.
- Never exceed max attempts.
- Maintain operation ID and audit record.

### Stop Conditions

- Replacement pod does not become Ready within allowed time.
- Service error rate rises or capacity drops below threshold.
- Multiple pods turn unhealthy together.
- Cluster API stops responding or target state is unknown.
- Operator/IC issues a stop command.

If stopped, record the state and hand off to on-call to inspect nodes, images, resource pressure, or dependencies. Never keep deleting/recreating pods to "try until it works."

## 13. Example: Automated Traffic Shifting Out of a Region

This action carries a larger blast radius because it affects many users and depends on destination region capacity.

Before executing, verify:

- Source region has real symptoms confirmed by independent data sources.
- Destination region is healthy with sufficient capacity and matching dependencies.
- DNS, routing, sessions, data replication, and consistency satisfy failover criteria.
- Traffic shifts can occur incrementally.
- Percentage and concurrency limits exist.
- Approvers sign off if required by policy.

After each shift step, verify error rates, latency, saturation, business success, and data state. Stop if the destination region degrades, aggregate error rates rise, replication lag breaches thresholds, or consistency risks appear.

Never fail back automatically the moment the source region reports healthy. Failback can oscillate traffic and trigger secondary incidents. Execute failback only under stability criteria, data checks, and rehearsed approval procedures.

## 14. Example: Auto-Scaling Workers When Backlog Grows

Scaling workers can drain a backlog, yet if downstream is overloaded, adding consumers can make things worse.

### Start Conditions

- Backlog and oldest-message age exceed defined thresholds.
- Consumers are healthy and successfully processing messages.
- Downstream dependencies have spare capacity.
- Scaling stays within resource quotas.
- No conflicting maintenance or scaling action is active.

### Guardrails

- Min/max replicas.
- Max scale step.
- Cooldown between steps.
- Concurrent consumer limits per partition.
- Dependency rate limits.
- Consumer error and retry rates.
- Queue age and duplicate processing signals.

### Stop Conditions

- Downstream latency/errors exceed thresholds.
- Retry or dead-letter rates spike.
- Backlog fails to shrink after max steps.
- Node capacity or quota is exhausted.
- Signs of duplicate processing or ordering loss appear.

If the backlog keeps growing at max workers, investigate throughput, locks, downstream bottlenecks, or poison messages. Never keep raising replica caps to mask a bottleneck.

## 15. Sample Policy for a Self-Healing Action

The YAML below illustrates policy structure, not a production-ready config. Metric names, thresholds, targets, permissions, and actions must be verified and tested by the service owner.

~~~yaml
automation_id: self-heal-checkout-replica
service: checkout-api
environment: production
owner: checkout-sre
action:
  type: replace_unhealthy_replica
  target_allowlist:
    cluster:
      - commerce-prod-a
    namespace:
      - checkout
  max_targets_per_run: 1
  max_concurrent_actions: 1
  max_attempts_per_target: 1
  cooldown: "policy-defined"
  execution_ttl: "policy-defined"
preconditions:
  - "target_is_allowlisted"
  - "telemetry_is_fresh"
  - "health_failure_confirmed"
  - "healthy_capacity_above_minimum"
  - "no_conflicting_rollout_or_migration"
invariants:
  - "healthy_replica_count >= service_minimum"
  - "error_rate_below_stop_threshold"
  - "no_data_integrity_signal"
stop_conditions:
  - "replacement_not_ready_before_deadline"
  - "service_error_rate_increases"
  - "healthy_capacity_below_minimum"
  - "telemetry_or_control_plane_unavailable"
  - "operator_or_incident_commander_stop"
approval:
  mode: "automatic_within_policy"
  escalation_on_policy_violation: true
observability:
  record_operation_id: true
  emit_audit_event: true
  record_before_after_metrics: true
  notify_on_stop: true
recovery:
  on_stop: "halt_and_escalate"
  manual_runbook: "approved-runbook-reference"
~~~

Never copy illustrative values directly. Real policies require schema validation, owners, versions, reviews, and environment-appropriate testing.

## 16. Audit Trails and Automation Observability

Every impactful action must leave sufficient traces for operators to understand what automation did and why.

### Information to Record

- Automation ID, version, and policy revision.
- Trigger/event ID and data source.
- Start/end times, event time, and execution time.
- Exact targets and expected/actual blast radius.
- Checked preconditions and invariants.
- Approval, approver, and expiry.
- Operation ID, attempt count, and per-step states.
- Before/after metrics and health check results.
- Which stop condition fired.
- Stop rationale, next action, and notified contacts.

Never write secrets, tokens, or sensitive payloads into audit logs. Use access-controlled identities and references.

### Metrics for Automation

Track:

- Triggered, executed, succeeded, failed, and stopped action counts.
- Rate of actions halted by preconditions or stop conditions.
- Retry counts and deduplicated actions.
- Latency from trigger to action and action to outcome.
- Budget breaches or human escalation counts.
- Rate of actions causing side effects.
- Self-healing success rate confirmed by SLIs.
- Times automation was disabled or kill switch activated.

Do not optimize solely for high autonomous execution counts. An automation that runs frequently while causing secondary incidents or hiding root bugs is unsafe.

## 17. Testing Guardrails Before Enabling in Production

### Testing Tiers

1. **Unit tests:** validate precondition logic, scope selectors, retry budgets, and stop conditions.
2. **Simulation:** replay synthetic data to inspect target selection and stop behavior.
3. **Staging tests:** verify permissions, APIs, telemetry, and live behavior in non-user-facing environments.
4. **Failure injection / game days:** simulate partial failures, slow dependencies, missing telemetry, control-plane outages, and repeated actions.
5. **Canary enablement:** enable on a narrow scope with human monitoring and rollback criteria.
6. **Post-enable review:** audit logs, metrics, false triggers, stop behaviors, and real impact.

### Scenarios to Test

| Scenario | Expected behavior |
|---|---|
| Normal trigger and valid target | Execute bounded action |
| Target outside allowlist | Reject and log reason |
| Stale or missing telemetry | Do not run; report observability gap |
| Concurrent triggers | Deduplicate and enforce concurrency limits |
| Action fails to improve symptom | Stop upon exhausting attempt budget |
| Dependency degrades mid-run | Stop per invariant and escalate |
| Operator activates kill switch | Halt new actions and safely stop in-flight ones |
| Approval expired | Do not execute |
| Control plane disconnects | Enter safe state; never assume action succeeded |
| Target changes between pre-check and execution | Revalidate before mutating |

### Testing Stop Paths Is as Critical as Testing Success Paths

An automation is ready only when proven to stop on time. Verify stop conditions cannot be bypassed by exceptions, timeouts, retries, or secondary execution paths. Test the kill switch independently of trigger logic.

## 18. Integrating with Incident Command and Runbooks

Automation never replaces the Incident Commander. The IC needs visibility into:

- Which automations are active and which policy versions apply.
- Which triggers fired and which targets were touched.
- Whether actions are running, completed, or stopped.
- Which stop conditions and invariants were reached.
- Whether approvals, technical owners, or escalations are needed.
- How to turn off automation and continue manually.

Runbooks need an "Automation behavior" section listing automation name, scope, triggers, limits, stop conditions, dashboard/audit links, kill switch procedure, and manual fallback. If automation cannot run due to precondition failure, the runbook must explain how to verify and escalate.

During an active coordinated incident, modifying policies or widening blast radius must go through change/approval processes. Never tweak guardrails directly mid-incident without an accountable owner and recorded decision.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| One trigger restarts every replica | Lost capacity and secondary outage | Bound targets, concurrency, and progressive steps |
| No max attempts | Retry loops or restart loops | Attempt budgets, cooldowns, and circuit breakers |
| Treating missing telemetry as healthy | Acting on unknown state | Fail safe and check alternate sources |
| Not checking dependencies | Piling load onto degraded dependencies | Preconditions and dependency stop thresholds |
| No kill switch | Hard to halt runaway automation | Independent, tested kill switch |
| Retrying timeouts without checking operation status | Duplicate execution | Idempotency keys and operation lookups |
| Not logging actual targets | Unknown blast radius post-incident | Audit targets and before/after states |
| Unbounded scaling on backlog growth | Exhausted quotas, overloaded downstream | Max replicas, rate limits, and dependency guardrails |
| Immediate auto-failback on source healthy | Traffic oscillation, data inconsistency | Stability windows and approvals |
| No manual fallback | Responders stuck when automation stops | Runbooks and escalation paths |
| Testing only happy paths | Stop conditions may fail silently | Failure injection and testing every stop path |
| Automating hard-to-reverse data edits | Amplified impact and lost recovery | Dedicated processes, human approvals, layered controls |

## 20. Self-Check Exercises

**Question 1.** A pod keeps failing health checks. Can automation restart all pods in the deployment simultaneously?

**Hint:** Not without proving capacity and topology allow it. Bound target/concurrency, verify minimum healthy replicas, use progressive action, and enforce stop conditions.

**Question 2.** Automation stops receiving fresh metrics while an old trigger remains firing. Should it keep acting on the last known value?

**Hint:** No. Stale data does not reflect current state. Stop actions, log an observability gap, and switch to another verification source or human on-call.

**Question 3.** Scaling workers reduces backlog yet increases downstream errors. Does continuing to scale make sense?

**Hint:** Not if dependency invariants or stop thresholds are breached. Stop scaling, protect downstream, inspect throughput, and coordinate with the owner.

**Question 4.** An action times out on the client, yet the server might have succeeded. Should it retry immediately?

**Hint:** First check operation status or the idempotency key. A timeout does not prove the action did not happen; blind retries can duplicate mutations.

**Question 5.** An automation ran reliably for months. Do we need to retest the kill switch and stop conditions after changing metrics or policies?

**Hint:** Yes. Changes to metrics, selectors, dependencies, permissions, or policies can invalidate guardrails. Run regression tests and reviews before releasing the new version.

## 21. Self-Healing Design and Operations Checklist

- [ ] Recovery objective and failure modes are clearly documented.
- [ ] Service, environment, targets, and allowlists are defined.
- [ ] Maximum blast radius is bounded and justified by capacity.
- [ ] Preconditions validate triggers, telemetry, permissions, and conflicting states.
- [ ] Invariants are measurable and backed by data sources.
- [ ] Stop conditions cover success, ineffectiveness, side effects, and loss of control.
- [ ] Max attempts, cooldowns, rate limits, concurrency, and execution TTLs exist.
- [ ] Appropriate deduplication and idempotency are implemented.
- [ ] Circuit breakers and kill switches are implemented and tested.
- [ ] Human approvals are required for corresponding risk levels.
- [ ] Automation permissions follow least privilege.
- [ ] Audit trails capture policy, targets, operations, results, and stop reasons.
- [ ] Dashboards monitor actions and their impact on SLIs.
- [ ] Stale telemetry, dependency failures, duplicate triggers, and control-plane loss are tested.
- [ ] Runbooks include manual fallbacks and escalation paths.
- [ ] Incident Commanders know how to monitor and halt automation.
- [ ] Policies have owners, versions, review dates, and change procedures.

**The output of a safe self-healing action** is not merely that a system can act on its own during a failure. It must know what it is allowed to do, its maximum impact boundary, which invariants must always hold, when to stop, and who takes over afterward. Well-designed guardrails let automation cut recovery times without turning a local glitch into a widespread outage.
