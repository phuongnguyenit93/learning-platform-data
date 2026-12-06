# Improving Rollback, Isolation, and Safe Degradation Capabilities

When a production change causes errors, the response team needs ways to reduce impact quickly without making the situation worse. A rollback can revert a binary to a previous version, yet fail to undo a database migration; isolating a dependency can protect the rest of the system, yet stop some user journeys; graceful degradation can preserve critical functions, yet must ensure data is not written incorrectly or lost. These capabilities must be designed, tested, and operated before an incident occurs, rather than being decided for the first time during a service disruption.

This lesson belongs to the **Prevention and Improvements** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It guides how to improve rollback, fault isolation, and safe graceful degradation capabilities to reduce blast radius, preserve critical journeys, and shorten recovery time. Topics include rollback readiness and decision criteria; canary/blue-green/feature flags; schema and data compatibility; isolation, circuit breakers, bulkheads, and traffic shifting; graceful degradation/load shedding; guardrails and approvals; runbooks, testing, game days, and evaluation metrics.

> **Principle:** Rollback, isolation, and degradation are distinct impact-reduction strategies. Choose a strategy based on the failure mode, reversibility, data state, dependencies, and user priority. Every operation needs a scope, owner, preconditions, stop conditions, validation, and a next-step plan. Never roll back blindly when a change has already created irreversible side effects.

The thresholds, commands, configurations, and priority levels in this lesson are training examples. They do not replace your organization's architecture decisions, change policies, SLOs, data recovery policies, or production runbooks. Any production change requires permissions, review, and approval according to the corresponding policy.

## 1. Objective: Reduce Blast Radius and Preserve Essential Functions

A resilient system does more than simply restart a service. It must be able to answer:

- How quickly can a recent change be stopped or reversed?
- If rollback is unsafe, can a specific feature be turned off or traffic shifted?
- Can a failing dependency be isolated to prevent timeout/retry propagation?
- Under overload, which functions are preserved and which can be temporarily paused?
- How do we ensure degradation does not cause lost, duplicate, or corrupted data?
- Who is authorized to execute, confirm, and stop the operation?
- After applying mitigation, what must be verified before reopening?

The objective is not to keep every feature running at all costs. The objective is to protect data integrity, safety, security, and critical journeys while deliberately limiting impact.

## 2. Distinguishing Rollback, Isolation, and Graceful Degradation

| Strategy | Objective | Example |
|---|---|---|
| **Rollback** | Return to a previous version/configuration/state when reversal is safe | Rolling back an application release |
| **Isolation** | Prevent errors or abnormal load from spreading to other components | Circuit breaker, tenant quarantine |
| **Graceful degradation** | Maintain essential value when some features/dependencies are unavailable | Disabling recommendations while preserving core checkout |
| **Failover** | Shift workload to another instance/region/provider | Routing traffic to a standby region |
| **Load shedding** | Proactively reject lower-priority work to protect critical paths | Dropping analytics events when queues are overloaded |

Multiple strategies can be combined. For example: isolate a timing-out payment provider, keep order lookup in read-only mode, load-shed analytics tasks, and roll back an adapter release if safety conditions are met.

## 3. Designing Rollback Before Deployment

### 3.1. A Rollback Plan Is Part of the Change Plan

Every change capable of affecting production must describe:

- The component/version/configuration being changed;
- Expected impact and blast radius;
- Conditions to initiate rollback;
- Who has authority to decide and execute;
- Preconditions and dependencies;
- Ordered rollback steps;
- Data or side effects that do not reverse automatically;
- Post-rollback validation;
- Stop conditions and escalation;
- Fallback plan if rollback fails;
- Estimated duration and success criteria.

Do not accept "we can revert the commit" as a complete rollback plan if the change also touches databases, queues, external APIs, caches, or stateful workloads.

### 3.2. Identifying the Change Type

| Change Type | Rollback Question |
|---|---|
| Application binary | Is the old version still API/schema-compatible? |
| Configuration | Is there a previous snapshot/version and a way to restore it? |
| Feature flag | Is turning off the flag safe for state already created? |
| Database schema | Is the migration reversible; can old code read the new schema? |
| Data transformation | Is there a snapshot, journal, or compensating action? |
| Infrastructure | Can resource/network/identity state be restored? |
| Routing/traffic | Do the target pool/region have sufficient capacity and health? |
| External provider | Could already-sent requests be duplicated or have side effects? |

### 3.3. Rollback Readiness

A rollback is only ready when the old artifact remains usable, the old configuration is saved, schemas are compatible, access and approvals are clear, the procedure has been tested, and telemetry exists to confirm the result. If any condition is missing, document it as a limitation and prepare an alternative mitigation.

## 4. When Is Rollback a Safe Choice?

Rollback is typically appropriate when:

- There is a plausible link between the change and the symptom;
- The previous version/configuration is still available and compatible;
- Rollback does not lose new state or data;
- Traffic can return without creating split-brain;
- Downstream/upstream dependencies accept the old version;
- There is a way to verify after the operation;
- An authorized person has approved it under change/incident policy.

Rollback should not be chosen solely because an incident occurred immediately after a deployment. Temporal correlation is a clue, not proof of causality.

### 4.1. When Not to Roll Back Immediately

- A migration has broken compatibility with the old binary;
- Transactions have already created side effects at a payment/external provider;
- There is a data transformation without a reverse mapping;
- The old version contains a security vulnerability or another severe defect;
- The target pool lacks sufficient capacity;
- Some traffic has already progressed into new state that cannot be synced backward;
- The root cause lies in another dependency or configuration;
- Rollback increases blast radius or corrupts data.

In these cases, consider feature flags, traffic isolation, a forward fix, compensating transactions, read-only mode, or controlled degradation.

## 5. Canary and Progressive Delivery

### 5.1. Canary Reduces Blast Radius

Deploy the new version to a small slice of traffic or a subset of instances/tenants first. Compare the canary against the baseline on error rate, latency, saturation, business outcomes, data integrity, and security signals.

A canary needs a defined cohort/traffic scope; baseline and comparison windows; guardrail metrics; automatic pause when thresholds are breached; an owner who can stop the rollout; a promote/rollback procedure; and checks for data side effects.

### 5.2. Do Not Rely Only on CPU or HTTP 200

A canary can return HTTP 200 while still creating duplicate payments, wrong prices, dropped events, or increased business rejections. Guardrails must reflect user journeys and domain invariants, not just health endpoints.

### 5.3. Progressive Rollout

Expand in small steps with observation windows between stages. If metrics are missing or telemetry is stale, do not auto-promote. Canary percentages and observation windows must match risk, traffic volume, and defect detectability.

## 6. Blue-Green and Traffic Shifting

Blue-green maintains two environments/version groups to shift traffic between them. Before switching or switching back, confirm:

- Green/blue has received the exact intended artifact/configuration;
- Database/schema is compatible with both versions;
- Session/cache/queue state can be shared safely;
- Background workers will not process the same message and cause duplicates;
- Connection draining and in-flight requests are handled;
- Target capacity can handle the traffic;
- Health checks and business validations pass;
- Routing/DNS/load balancers have a rollback procedure.

Traffic switching does not automatically reverse side effects created while the new version was active. Inspect data state and external transactions separately.

## 7. Feature Flags and Kill Switches

### 7.1. Feature Flags Disable Scoped Functionality

A feature flag can turn off a faulty feature without rolling back the entire application. Good design requires an owner and purpose; a safe default state; scoping by service/region/tenant/cohort; permissions and audit; an expiry/review date; metrics to evaluate effectiveness; defined behavior when the flag service is unavailable; and a plan to remove the flag after a permanent fix.

### 7.2. Kill Switches Must Be Safe

A kill switch must define the disabled functionality, replacement behavior, and impact on data, users, and downstream systems. A kill switch with unclear side effects can turn a latency incident into a data-integrity incident.

### 7.3. Flag Debt

Temporary flags must be tracked like mitigations: owner, ticket, expiry, and removal plan. Do not leave flags around indefinitely or accumulate overlapping flags without knowing which combinations are active.

## 8. Database Migrations and Data Compatibility

This is the area where rolling back an application becomes most dangerous.

### 8.1. Expand-and-Contract

One way to reduce risk is to split migrations into phases:

1. **Expand:** add new schema/fields in a way that old code continues to work;
2. **Dual compatibility:** new code reads/writes compatibly during the transition;
3. **Backfill:** migrate data in a controlled manner with progress tracking and reconciliation;
4. **Switch:** shift read/write paths after validation passes;
5. **Contract:** drop old fields/schema only after no old consumers remain and the rollback window has passed.

Do not bundle a destructive schema change into the same deployment as an application change if you need to preserve rollback capability.

### 8.2. Backward and Forward Compatibility

| Application | Schema | Question |
|---|---|---|
| Old app | Old schema | Does the baseline work? |
| New app | Expanded schema | Does the upgrade path work? |
| Old app | Expanded schema | Can a rolled-back app still read/operate safely? |
| New app | Old schema | Is deploying before migration safe? |
| Old app | Contracted schema | Will a late rollback break? |

Contract migrations should only run once all consumers have moved and policy allows. If backward compatibility cannot be preserved, the rollback plan must rely on restore, forward fix, or other compensation.

### 8.3. Data Rollback and Compensation

Database transactions can roll back before commit, but distributed workflows and external side effects usually cannot be undone simply. Use journals, snapshots, idempotency keys, reconciliation, and compensating transactions. Compensation is a new business action to repair consequences, not erasing history as if nothing happened.

## 9. Isolating Faults to Prevent Propagation

### 9.1. Isolation Boundaries

Isolation can be applied across multiple layers: request/operation; thread/worker pool; queue/consumer group; service/dependency; tenant/customer; region/zone; network/security boundary; and data partition.

Choose the smallest boundary sufficient to stop propagation while keeping unrelated functionality working.

### 9.2. Bulkheads

Bulkheads partition pools/queues/resources by dependency or workload class. If one dependency exhausts connections/workers, other dependencies still retain capacity. Set separate limits and monitoring per pool; splitting pools does not help if all pools still share the same downstream bottleneck.

### 9.3. Circuit Breakers

A circuit breaker stops calling a dependency when failures/latency cross a threshold, then probes recovery in a controlled manner in the half-open state.

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure threshold reached
    Open --> HalfOpen: Cooldown elapsed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
```

Avoid retry storms when the breaker opens. Configure timeout, concurrency limit, cooldown, probe volume, and fallback behavior per dependency. A circuit breaker does not replace retry policy or idempotency.

### 9.4. Timeouts and Cancellation

Every downstream call needs a timeout aligned with the request budget. Propagate cancellation so work that is no longer valuable stops consuming resources. Timeouts that are too long hold onto workers/connections; timeouts that are too short cause false failures and retries. Choose based on latency distribution, SLOs, and dependency contracts.

## 10. Tenant, Region, and Dependency Isolation

### 10.1. Tenant Quarantine

If one tenant or workload causes overload, that tenant can be throttled or isolated rather than degrading the entire service. Ensure isolation does not violate fairness, contracts, or security boundaries; record reason, scope, owner, duration, and recovery criteria.

### 10.2. Regional Isolation

When one region fails, traffic can be drained or the region isolated. Before failover, evaluate data replication lag, write ownership, split-brain risk, target region capacity, routing convergence, and external dependencies. Do not route write traffic to two regions simultaneously if the consistency model does not allow it.

### 10.3. Dependency Isolation

When a provider or downstream is slow or failing: reduce concurrency and retries; open circuit breakers; queue/buffer if semantics allow; switch to a tested fallback; disable non-essential features; isolate worker pools; preserve critical requests and shed lower-priority requests.

Never queue unboundedly; backlogs require age limits, capacity bounds, expiry, and replay policies.

## 11. Graceful Degradation: Preserving Core Value

### 11.1. Function Tiering

Classify functions by business value and safety requirements:

| Tier | Example | Behavior When Degraded |
|---|---|---|
| **Critical core** | Login, order confirmation, safe payment recording | Preserve if correctness can be guaranteed |
| **Important** | Viewing order status, primary search | Can be throttled or use labeled stale data |
| **Optional** | Recommendations, personalization | Can be temporarily disabled |
| **Background** | Analytics, enrichment, non-urgent notifications | Can be delayed/queued/dropped per policy |
| **Unsafe under uncertainty** | Payment retry when outcome is unclear | Stop automatic retries, route to reconciliation |

Do not use one generic priority table for every product. Business, security, and data owners must define which functions may degrade and which conditions are prohibited.

### 11.2. Fallback Behavior

Fallback patterns include: read-only mode; cached/stale responses with timestamps and bounds; feature disabled; queued for later processing; static/default responses; alternate provider/region; controlled manual workflows; and explicit fail-fast with safe user messaging.

Fallbacks must clarify freshness, completeness, and side effects. Never return stale data as if it were the latest authoritative state.

### 11.3. Data Integrity Before Availability

If payment/order state cannot be determined, rejecting writes or requiring reconciliation may be safer than continuing to process and creating duplicates. Make business invariants the guardrails for degradation.

## 12. Load Shedding and Admission Control

### 12.1. Proactively Rejecting Low-Priority Load

When the system approaches overload, admission control can reject certain workloads early to protect the critical path. Define priority classes; tenant/service quotas; queue depth/age limits; concurrency budgets; retry-after/backoff behavior; fairness and starvation prevention; and metrics and owners.

### 12.2. Shed at the Right Layer

Requests can be shed before consuming database connections, noncritical background jobs can be paused, or batch sizes reduced. Shedding too late still wastes resources; shedding too broadly drops essential functionality.

### 12.3. Do Not Amplify Load

Client retries on 429/503 responses can create additional load. Return appropriate retry guidance, use exponential backoff/jitter, and require idempotency keys for writes. Avoid synchronized system-wide retries when a dependency recovers.

## 13. Dependency Failure Modes and Degradation Matrix

Each critical dependency should have a matrix:

| Failure Mode | Impact | Degradation/Fallback | Prohibited Actions |
|---|---|---|---|
| Timeout | Workers/connections held | Deadline, cancellation, breaker | Infinite retries |
| 5xx | Request failure | Bounded retry if idempotent | Uncontrolled retries with side effects |
| 429/rate limit | Over quota | Backoff, reduce concurrency | Increasing concurrency |
| Stale data | Outdated results | Display freshness or read-only | Writing stale state as current |
| Unavailable | Dependency lost | Feature fallback/queue/manual | Pretending success |
| Partial response | Incomplete results | Validate completeness | Committing half-baked data |
| Data inconsistency | State divergence | Stop writes/reconcile | Blindly overwriting authoritative records |
| Security signal | Exposure/unauthorized access | Restrict/isolate, preserve evidence | Bypassing controls to keep availability |

### 13.1. Fallbacks Must Be Tested Like Primary Paths

Untested fallbacks often fail when needed most: expired caches, full queues, alternate providers with different schemas, or read-only modes that still allow writes through another endpoint. Test both entering and exiting degraded mode.

## 14. Decision Matrix: Choosing Rollback, Isolation, or Degradation

| Condition | Direction to Evaluate First |
|---|---|
| Recent change is faulty, rollback is compatible and reversible | Rollback / canary rollback |
| Only one feature is faulty, state remains safe | Scoped feature flag disable |
| One dependency causes spreading timeouts | Circuit breaker / bulkhead / isolation |
| Overload with lower-priority workloads present | Admission control / load shedding |
| Dependency unavailable but data can be safely queued | Bounded queue / deferred processing |
| Transaction outcome unknown | Stop retries/writes, reconcile |
| Region failing and failover has consistency/capacity | Controlled traffic shift / failover |
| Irreversible schema/data change | Forward fix / compensation / restore plan |
| Security/data exposure | Restrict/isolate per security response policy |

The decision matrix only guides which option to evaluate first; the IC and technical owner still review evidence, risk, authority, and side effects before acting.

## 15. Guardrails for Emergency Operations

Every production rollback, isolation, or degradation should have an incident/change reference; actor and approver per policy; exact target/scope; preconditions and health checks; expected outcome; stop conditions; monitoring and validation; rollback/compensation path; audit events; and a communication/handoff owner.

### 15.1. Dual Control for High-Risk Actions

Actions such as shifting write traffic between regions, restoring databases, repairing ledgers, purging queues, disabling security controls, or altering tenant access may require two-person confirmation or a specialized approver. Follow active change and security policies.

### 15.2. Kill Switches Are Not Exemptions from Governance

Kill switches require roles, audit trails, scope, rate limits, and expiry. If an emergency break-glass action is needed, record the rationale and conduct a post-action review.

## 16. Safe Rollback Runbook

A runbook may follow this sequence:

1. Confirm the incident, service, environment, region, and related change/version.
2. Verify symptoms and evidence linking them to the change.
3. Check schema/data compatibility and external side effects.
4. Confirm the target version/configuration is available and healthy.
5. Identify what state in-flight traffic, workers, and sessions are currently using.
6. Obtain approval and notify relevant responders/owners.
7. Execute the rollback in small steps.
8. Verify health, critical journeys, data integrity, and dependencies.
9. Observe through the policy-defined stability window.
10. If results worsen, stop, roll back the rollback operation, or switch to an approved fallback.
11. Record timeline, actor, artifact, result, and residual risks.

Never run destructive commands from a runbook if the environment, target, or preconditions are unverified.

## 17. Isolation and Degradation Runbook

### 17.1. Isolation Checklist

- Identify the failure domain and blast radius;
- Choose the smallest appropriate boundary;
- Check dependent services/traffic;
- Define which requests/jobs are preserved or rejected;
- Set timeout, concurrency, queue, and expiry parameters;
- Ensure the critical path does not share a bottleneck;
- Verify fallback and data semantics;
- Record owner, approval, rollback, and alerts;
- Monitor side effects and conditions to reopen.

### 17.2. Degraded Mode Checklist

- Which features are disabled or throttled?
- Which features remain active and verified?
- Is data stale or incomplete?
- Must any write paths be locked?
- How are users and support guided?
- How will queues/backlogs be drained?
- Who decides to restore full mode?
- What are the exit criteria and monitoring window?

## 18. Example Degradation Policy Configuration

Illustrative YAML:

```yaml
service: checkout-api
policy_version: degraded-mode-v1

priority_classes:
  - name: payment_integrity
    priority: critical
    behavior: preserve_with_strict_validation
  - name: order_status_read
    priority: important
    behavior: read_only_if_dependency_unavailable
  - name: recommendations
    priority: optional
    behavior: disable_feature
  - name: analytics_events
    priority: background
    behavior: bounded_queue_then_shed

dependency_controls:
  payment_provider:
    timeout_policy: bounded
    circuit_breaker: enabled
    retry: idempotent_only
    fallback: reconciliation_required
  recommendation_service:
    circuit_breaker: enabled
    fallback: disabled

guardrails:
  queue_max_age: policy-defined
  queue_max_size: policy-defined
  stale_data_must_be_labeled: true
  payment_unknown_outcome_blocks_retry: true
  every_temporary_control_requires_owner: true
  require_expiry_or_review: true
```

Real configurations require schema validation, safe defaults, owners, versioning, environment scoping, approvals, and testing. Placeholders such as `policy-defined` in the example must be replaced with approved thresholds before use.

## 19. Example Rollback Decision Record

Illustrative YAML:

```yaml
incident_id: INC-EXAMPLE-042
change_ref: deploy-checkout-2026-12-01
decision:
  action: rollback_application
  state: approved
  decided_at: "2026-12-01T10:32:00Z"
  decision_owner: incident-commander
  technical_validator: service-lead
  rationale:
    - "Error increase began during canary rollout"
    - "Previous application version remains schema-compatible"
  preconditions:
    - "Database migration is additive"
    - "Old workers drained"
    - "Target artifact verified"
  scope:
    environment: production
    region: ap-southeast
    rollout: canary-cohort
  stop_conditions:
    - "Data integrity check fails"
    - "Error rate increases after rollback"
  validation:
    - "Synthetic checkout passes"
    - "Payment reconciliation remains consistent"
    - "SLI stable for policy-defined window"
  residual_risks:
    - "New schema fields remain unused until contract migration"
```

This is a mock record. Approvals, decision authority, and validation criteria must follow real policy. If a precondition fails, do not execute the operation merely because the sample record specifies rollback.

## 20. Testing Rollback, Isolation, and Degraded Mode

### 20.1. Test Levels

- **Unit/contract:** feature flags, fallback responses, retry/idempotency, state compatibility;
- **Integration:** old/new app against different schema versions, queue replay, provider timeouts;
- **Pre-production:** canary rollback, traffic shifting, circuit breakers, read-only mode;
- **Game day:** dependency outages, region isolation, load shedding, manual fallbacks;
- **Production verification:** controlled scope, approved window, rollback owner, and stop criteria.

### 20.2. Failure Injection

Test scenarios such as: failed deployment; migration complete but app rolled back; feature flag service unavailable; provider timeout/429; full queue; stale cache; circuit breaker half-open; alternate region lacking capacity; duplicate messages; uncertain payments; and unavailable rollback artifacts.

The goal is to verify both failure paths and recovery paths, not merely confirm that technical commands execute.

### 20.3. Testing Permissions and People

Verify that on-call engineers know when to use the runbook, who approves, who holds permissions, who validates data integrity, and who decides to exit degraded mode. Procedures must not depend on a single individual.

## 21. Metrics for Measuring Rollback and Resilience Readiness

| Metric | Meaning | Interpretation Caveat |
|---|---|---|
| **Rollback readiness coverage** | Share of changes with plan/owner/artifact/validation | Do not just count rollback links |
| **Rollback execution time** | From decision to operation completion | Separate validation/stability windows |
| **Rollback success rate** | Share of rollbacks meeting defined criteria | Do not hide cases requiring forward fixes |
| **Time to isolate** | From detection to failure-domain containment | Segment by dependency/tenant/region |
| **Blast-radius reduction** | Impact reduction after isolation | Requires consistent scope definition |
| **Degraded-mode availability** | Preservation of critical journeys during degraded mode | Check correctness alongside availability |
| **Data integrity after mitigation** | Data divergence/loss/duplication after controls | Do not substitute uptime |
| **Circuit breaker effectiveness** | Rate of preventing cascading failures and probe recovery | Watch for breaker flapping |
| **Temporary control age** | How long temporary controls remain active | Track owners and expiry |
| **Recovery validation coverage** | Share of operations with functional/data validation | Distinguish command success from outcome |
| **Game-day findings closure** | Share of gaps remediated and verified | Measure actual risk reduction |

Do not set a goal of a high rollback rate; the goal is safe changes, early detection, and verified recovery options.

## 22. Eight Practice Scenarios

### Scenario A — Binary Rollback After Schema Change

**Observation:** The new app ran a migration adding fields and changing write paths; the old version cannot read some new records.

**Action:** Halt app rollback until compatibility is verified. Consider a forward fix, compatibility adapter, or restore/compensation per data recovery policy.

### Scenario B — One Dependency Exhausts the Worker Pool

**Observation:** Provider timeouts hold workers, causing requests to other dependencies to fail too.

**Action:** Isolate pools, set timeouts/circuit breakers/concurrency limits, preserve critical workloads, and monitor side effects.

### Scenario C — Recommendations Fail While Checkout Is Healthy

**Observation:** Recommendation service timeouts slow down the checkout page.

**Action:** Disable the optional feature via a scoped flag, preserve the core journey, monitor latency, and verify flag scope.

### Scenario D — Analytics Queue Is Full

**Observation:** Analytics backlog grows and consumes storage/consumer capacity.

**Action:** Apply bounded queues/load shedding per retention and business policy; protect order/payment queues and record dropped/deferred events.

### Scenario E — Unknown Payment Outcome

**Observation:** Provider times out after a capture request is sent; client retries may create duplicates.

**Action:** Stop blind retries, use idempotency/reconciliation, keep the transaction in an uncertain state, and guide support per approved procedures.

### Scenario F — Failover Region Has Replication Lag

**Observation:** The standby region is healthy, but data is not sufficiently synchronized.

**Action:** Evaluate RPO/consistency and write ownership; do not shift write traffic if split-brain or data loss would exceed policy. Consider read-only/degraded mode.

### Scenario G — Circuit Breaker Opens and Fails to Recover

**Observation:** The breaker repeatedly cycles half-open then open; the dependency remains unstable.

**Action:** Check probe load, cooldown, dependency health, and retry behavior; never force the breaker closed just to turn a dashboard green.

### Scenario H — Unowned Temporary Feature Flag

**Observation:** A feature was turned off after a prior incident with no expiry or removal task.

**Action:** Assign an owner, purpose, risk, review date, and permanent fix; verify behavior before re-enabling.

## 23. Drills and Postmortems

### 23.1. Six Tabletop Exercises

**Exercise A — Schema-incompatible rollback.** The team decides among rollback, forward fix, or compensation based on data state.

**Exercise B — Cascading dependency timeouts.** The team defines bulkheads/circuit breakers and how to protect the critical path.

**Exercise C — Business journey degraded mode.** The team classifies critical/optional functions and writes user/support guidance.

**Exercise D — Load shedding.** The team selects workloads to preserve, bounds queues, and measures starvation/fairness.

**Exercise E — Region failover.** The team checks replication lag, write ownership, capacity, and split-brain guardrails.

**Exercise F — Expiring mitigations.** The team reviews temporary controls, permanent fixes, rollback preconditions, and risk acceptance.

### 23.2. Postmortem Questions

- Was a rollback plan prepared and tested before the change?
- Was schema/data compatibility tested across old and new versions?
- Could the feature be disabled independently without rolling back the whole service?
- Did isolation boundaries contain the intended blast radius?
- Did circuit breakers/timeouts/retries prevent cascading failures?
- Did degraded mode preserve critical journeys and data invariants?
- Did queues/load shedding have bounded capacity and a replay policy?
- Did failover check consistency, capacity, and split-brain?
- Did every temporary control have an owner, expiry, guardrails, and removal plan?
- Did runbooks include stop conditions, validation, and escalation?
- Was there a game day for both failure and recovery paths?
- Did metrics measure data integrity and risk reduction alongside availability?

Improvement actions require owners, deadlines, and acceptance criteria: rollback matrices, compatibility tests, feature flag inventories, dependency isolation, degraded-mode contracts, queue/load-shedding policies, runbook automation, and game days. Focus on system design and operating conditions, not blaming individuals.

## 24. Implementation Checklist

- [ ] Every production change has a rollback, forward-fix, or compensation strategy.
- [ ] Previous artifacts/configs remain available and verified.
- [ ] Rollback criteria, approvers, owners, preconditions, and stop conditions are clear.
- [ ] Schema migrations support compatibility or have a dedicated recovery strategy.
- [ ] External side effects have idempotency, reconciliation, or compensation.
- [ ] Canary/progressive rollouts have guardrail metrics and appropriate auto-pause.
- [ ] Blue-green/traffic shifts verify capacity, connection draining, and state validation.
- [ ] Feature flags have owners, scopes, audits, expiries, and removal plans.
- [ ] Isolation boundaries are designed by dependency, tenant, region, and workload.
- [ ] Bulkheads have dedicated resource budgets and monitoring.
- [ ] Circuit breakers have timeouts, cooldowns, half-open probes, and bounded retries.
- [ ] Graceful degradation defines critical, important, and optional functions.
- [ ] Fallbacks explicitly state freshness, completeness, and data semantics.
- [ ] Admission control/load shedding defines priorities, fairness, and queue limits.
- [ ] Data integrity is verified before and after mitigation.
- [ ] High-risk actions have approvals/dual control per policy.
- [ ] Runbooks include prechecks, steps, validation, rollback, and escalation.
- [ ] Receiving/on-call teams have access and know degraded-mode behavior.
- [ ] Temporary controls have owners, expiries/reviews, and removal triggers.
- [ ] Contract/integration tests, failure injection, and game days are conducted.
- [ ] Metrics measure rollback readiness, isolation, degradation, and data correctness.
- [ ] Findings from drills and postmortems have owners and are verified.

**Takeaway:** Rollback, isolation, and safe degradation capabilities must be designed before an incident, bounded, and rehearsed. Rollback is only appropriate when previous versions and states remain compatible; isolation must block propagation while protecting the critical path; graceful degradation must preserve data invariants and clearly communicate reduced functionality. Every control needs an owner, approval, telemetry, stop conditions, validation, and a clear exit path from temporary states.
