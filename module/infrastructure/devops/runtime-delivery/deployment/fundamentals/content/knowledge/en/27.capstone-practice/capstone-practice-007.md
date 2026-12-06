# Comparing Recreate, Rolling, Blue-Green, and Canary on the Same Scenario

A rollout strategy determines how a new version replaces the running version, how traffic shifts, how much capacity must be prepared, and how quickly recovery occurs when errors are detected. Recreate, rolling, blue-green, and canary can all deploy the exact same artifact, yet create very different intermediate states and risks. No single strategy fits every service; selection must rest on downtime tolerances, capacity, data compatibility, observability, and recovery speed.

This lab uses the same Orders API scenario to compare all four strategies. The goal is to build an evidence-backed decision: identify constraints, describe rollout sequences, predict failure modes, select guardrails, and explain why one strategy fits better under specific conditions.

## 1. Shared Scenario

An e-commerce system runs Orders API version 4.2.1 in production. The team is preparing to release version 4.3.0, which adds a delivery status field, optimizes order-list queries, and changes how events are emitted to the message broker.

Operational profile:

| Attribute | Assumed Value |
|---|---|
| Service | orders-api |
| Current version | 4.2.1 |
| New version | 4.3.0 |
| Runtime | 6 replicas across 3 nodes, distributed over 2 availability zones |
| Traffic | Roughly 1,200 requests/second at peak |
| Availability target | Service must continue accepting orders during operating hours |
| Illustrative SLO | 99.9% request success over the agreed measurement window |
| Latency guardrail | p95 does not exceed the service's defined limit |
| Database | Single shared datastore for both old and new versions |
| Event broker | Existing consumers still read the old event schema |
| Release artifact | Image 4.3.0 built, scanned, and tested; identified by immutable digest |
| Rollback target | Artifact 4.2.1 and pre-release production configuration remain available |

Numbers are exercise parameters, not universal recommended thresholds. In real deployments, replace them with measured traffic profiles, SLOs, capacity, and business criteria.

### Technical Changes in 4.3.0

- API response adds a delivery status field.
- Database adds a new column to store normalized status.
- New events add fields and alter part of the semantics.
- The new version can read both old and new data during transition.
- Old consumers do not yet understand new event fields, though they can ignore unknown optional fields.

To roll out safely, the team applies expand–migrate–contract: add compatible structures first, deploy code able to read old and new schemas, backfill data in batches, migrate consumers according to plan, and contract old structures in a later release. Do not drop old fields in the same 4.3.0 release.

## 2. How Do the Four Strategies Work?

### Recreate

Recreate stops or removes old-version instances before creating new-version instances. During the transition, the service may have zero instances serving traffic. This keeps version state simple because two versions rarely serve simultaneously, but carries downtime risk.

Typical sequence:

1. Verify artifact, configuration, and dependencies.
2. Stop receiving new traffic and drain in-flight requests.
3. Stop 4.2.1 instances.
4. Create 4.3.0 instances.
5. Wait for startup and readiness.
6. Run smoke tests.
7. Reopen traffic if checks pass.

If 4.3.0 fails to start, the team must recreate 4.2.1 and wait for readiness. Downtime includes stopping the old version, initializing the new version, and rollback time if needed.

### Rolling Update

Rolling update replaces old instances with new instances in batches. Throughout most of the process, the system maintains replicas serving traffic. However, old and new versions coexist for a period, so APIs, schemas, events, and shared state must be compatible.

Typical sequence:

1. Verify sufficient capacity and rollout configuration.
2. Create one or a batch of 4.3.0 instances.
3. Wait for readiness and verify health.
4. Only after the new batch meets criteria, scale down a subset of 4.2.1 instances.
5. Repeat until all replicas run 4.3.0.
6. Run smoke tests and check post-rollout metrics.

Parameters such as max surge, max unavailable, batch size, and progress deadline govern temporary capacity and replacement speed. If a new batch fails, the controller may pause or roll back depending on platform support, though rollback must still account for schema and data changes.

### Blue-Green

Blue-green maintains two environments or resource groups: blue serves the current version, while green is prepared with the new version. After green is verified, routing switches traffic from blue to green. Blue can be retained for the rollback window.

Typical sequence:

1. Keep blue 4.2.1 serving traffic.
2. Provision green with 4.3.0 and its corresponding configuration.
3. Verify readiness, smoke tests, dependencies, and capacity on green.
4. Shift partial or full traffic to green per routing plan.
5. Monitor health and business metrics.
6. If passing, confirm green as active; keep blue for the defined retention window.
7. If failing, switch traffic back to blue provided data and schema remain compatible.

Blue-green requires capacity to run two environments during transition. Switching routing can be fast, yet does not automatically revert data. If 4.3.0 wrote data that 4.2.1 cannot read, flipping traffic back to blue may fail even though blue is still running.

### Canary

Canary exposes the new version to a small traffic share or cohort first, then expands gradually as guardrails pass. The goal is detecting issues under real production workloads with bounded blast radius.

Typical sequence:

1. Deploy 4.3.0 to a canary pool.
2. Verify readiness and run direct smoke tests against canary.
3. Shift a small traffic percentage or cohort to canary.
4. Compare error rate, latency, saturation, and business metrics between canary and stable.
5. Pause if data is insufficient or guardrails show negative signals.
6. Increase traffic incrementally when conditions pass.
7. Complete rollout once canary is fully scaled and verified.

Canary limits initial blast radius but requires version-aware routing, version-segmented telemetry, and enough requests for evaluation. If sample sizes are too small or canary workloads differ from stable, results may be unreliable.

## 3. Side-by-Side Comparison on the Same Scenario

| Criterion | Recreate | Rolling | Blue-Green | Canary |
|---|---|---|---|---|
| Replacement method | Stop old, then create new | Replace in batches | Prepare green, then switch traffic | Gradually open traffic to new version |
| Downtime | Potential noticeable downtime | Near zero if capacity and readiness suffice | Very low if routing switches quickly | Usually none while stable serves |
| Temporary capacity | Lower during replacement, but loses serving capacity | May require max surge | Often needs nearly two full environments | Needs extra capacity for canary |
| Coexisting versions | Usually minimal or none | Yes | Yes | Yes |
| Initial blast radius | Can affect entire service | Per batch | Bounded by traffic switch step, depending on routing | Small if cohort/weight is bounded |
| Routing complexity | Low to medium | Typically managed by orchestrator | Requires blue/green switching | Requires traffic splitting and version observation |
| Data compatibility demand | Must fit current data state and rollback | High during mixed-version window | High if returning to blue after green writes | High while stable and canary both write |
| Recovery capability | Must re-initialize old version, may take time | Can pause or reverse by batch | Switch traffic back to blue if data compatible | Stop canary and return traffic to stable |
| Observability | Must verify service after swap | Per batch and version | Per blue/green and switch timestamp | Must compare stable/canary fairly |
| Best fit when | Downtime acceptable, simple service | Frequent releases, must keep serving capacity | Fast switch needed with dual capacity | High-risk changes wanting real-traffic validation |

Never evaluate a strategy purely by traffic-switch duration. Factor in preparation, testing, observation, recovery, and data verification time.

## 4. Applying Recreate to Orders API

With recreate, the team stops all 6 replicas of 4.2.1 before creating 6 replicas of 4.3.0. This minimizes the window where two versions serve together, yet creates an outage window with no ready instances unless an alternate serving mechanism exists.

### Execution Plan

1. Confirm change window and announce downtime impact.
2. Verify the database was expanded so 4.2.1 still reads/writes safely.
3. Verify event consumers are compatible with events emitted during transition.
4. Drain requests, pause workers if needed, and finish in-flight messages.
5. Stop 4.2.1 and start 4.3.0.
6. Wait for readiness and run order create/read smoke tests in a test tenant.
7. Reopen traffic and monitor error rate, latency, and event lag.

### Risks and Recovery

- Users cannot place orders during the downtime window.
- If 4.3.0 fails to start, 4.2.1 must be recreated and wait for readiness.
- If migrations altered data incompatibly, the old version may fail to run.
- If the new event schema breaks old consumers, queues may back up or reject messages.

Recreate fits when announced downtime is acceptable, startup is fast, and recovery is straightforward. For an Orders API requiring continuous availability, this is typically a weak option without an alternate serving path.

## 5. Applying Rolling Update to Orders API

With rolling updates, the team replaces the 6 replicas incrementally. For example, max surge allows up to 2 extra replicas and max unavailable allows at most 1 replica temporarily unready. Actual settings must reflect node capacity, quotas, and load tolerance.

### Execution Plan

1. Verify sufficient resources to create new replicas while old ones run.
2. Deploy the first batch of 4.3.0.
3. Wait for startup/readiness and run smoke tests against the new batch.
4. Check error rate, latency, and event compatibility.
5. If the batch passes, scale down one old replica and proceed to the next batch.
6. Repeat until all replicas run 4.3.0.
7. Observe for an additional window after rollout finishes.

### Risks and Recovery

During rollout, 4.2.1 and 4.3.0 handle requests concurrently and may write to the database or emit events together. Therefore:

- Schema must be compatible with both versions.
- New events must be safely ignored by old consumers or maintain compatible schemas.
- Semantic changes must not cause two versions to interpret the same state differently.
- Migrations must be idempotent and managed separately, never re-running endlessly on replica restarts.
- When a batch fails, pause rollout before replacing remaining replicas.

Rolling updates can be practical for routine releases if the service supports mixed-version operation. However, the controller only checks readiness and configured progress; the team must still monitor business metrics and data compatibility.

## 6. Applying Blue-Green to Orders API

The team keeps blue 4.2.1 serving and provisions green 4.3.0 with enough capacity for expected post-switch traffic. Green is configured to use the database and broker under compatible contracts.

### Execution Plan

1. Verify green has sufficient replicas, network policies, secrets, and resource quotas.
2. Start green without user traffic.
3. Run smoke tests and integration checks against green.
4. If possible, route internal or synthetic traffic to green.
5. Switch production traffic per the approved routing plan.
6. Monitor metrics and keep blue during the rollback window.
7. Once stable and past the rollback window, decommission blue per procedure.

### Risks and Recovery

- Requires enough capacity to run blue and green simultaneously.
- Green configuration may diverge from production if secrets, endpoints, or policies are missing.
- Active sessions or open connections may be disrupted during the switch.
- Blue still exists, yet cannot safely roll back if green wrote data blue cannot read.
- Event consumers and background workers may duplicate work if both stacks run unfenced workers.

Blue-green works well when rapid cutover is needed, capacity supports two stacks, and routing is clean. Worker side effects must be controlled so blue and green do not execute exclusive tasks simultaneously.

## 7. Applying Canary to Orders API

The team creates a 4.3.0 canary pool while stable 4.2.1 continues serving most traffic. Canary can start with an internal cohort or small percentage, expanding as evidence accumulates.

### Execution Plan

1. Create canary pool and verify release ID/digest.
2. Run smoke tests directly against the canary endpoint.
3. Route the target request group to canary while keeping stable as control.
4. Monitor metrics segmented by version and route.
5. Inspect traces/logs if latency or error rate shifts.
6. Increase percentage only when sample sizes suffice and key guardrails pass.
7. Stop canary if data errors, security issues, or threshold regressions occur.

### Risks and Recovery

- Canary receives too few requests, missing rare failures.
- Differing traffic mixes between stable and canary skew comparisons.
- Coexisting versions write data and emit events, requiring compatibility.
- Routing may misdirect requests or sticky sessions may skew actual traffic splits.
- If canary wrote data, shifting traffic back to stable does not undo those writes.

Canary is appropriate when change risk is high, telemetry is strong, and cohort/traffic splitting is controllable. It is effective for catching real-workload issues, though it demands stronger observability and data design than a single smoke test.

## 8. Checking Schema and Event Compatibility Before Any Strategy

In this scenario, the database is shared and the event broker receives messages from both versions. Thus, rolling, blue-green, and canary all entail a mixed-version phase. Recreate reduces application mixed-version overlap, yet does not remove compatibility requirements for existing data or consumers.

A suitable expand–migrate–contract sequence:

1. **Expand:** add new columns or optional event schemas without removing old fields.
2. **Deploy compatible code:** new version reads old and new data; old version does not fail on new optional fields.
3. **Migrate/backfill:** migrate data in batches with checkpoints and reconciliation.
4. **Switch reads/writes:** gradually move applications and consumers to the new fields/contracts.
5. **Observe:** verify no old consumers or legacy field accesses remain.
6. **Contract later:** remove old fields or contracts in a separate release once dependencies and rollback windows close.

Before picking a strategy, answer:

- Can the old version read data after migration?
- Does the new version work when some records are not yet backfilled?
- Do old consumers ignore new fields?
- Can old and new events be emitted concurrently during transition?
- Do retries create duplicate events or transactions?
- Can data be reconciled and recovered if mappings fail?

If answers are unclear, do not rely on a deployment controller's rollback capability to compensate for an unsafe migration.

## 9. Capacity and Traffic Across Strategies

Each strategy creates a distinct resource demand profile:

| Strategy | Capacity to Prepare | What to Verify |
|---|---|---|
| Recreate | May not need both versions concurrently, yet needs capacity to restart all replicas | Downtime, startup duration, and fast recovery |
| Rolling | Capacity for surge and headroom while some replicas are unavailable | Node quotas, scheduling, max surge/unavailable, and load tolerance with fewer replicas |
| Blue-Green | Capacity for nearly two full stacks during parallel operation | Cost, quotas, database connections, and worker duplication |
| Canary | Extra capacity for canary alongside stable | Canary pool handles cohort while stable retains capacity for remaining traffic |

Do not look solely at average CPU. Check memory peaks, connection pools, database capacity, queue consumers, network throughput, and quota limits. Blue-green can nearly double database connections; canary may add new workers raising concurrency; rolling may temporarily lower ready replica counts.

## 10. Common Guardrails and Stop Criteria

Regardless of strategy, define guardrails upfront:

- New instances must reach readiness within the deadline.
- Critical smoke tests must pass on the exact release and target.
- Error rate, timeouts, and latency stay within thresholds.
- Database connections, lock waits, and replication lag do not spike abnormally.
- Queue lag and event failure rates stay within limits.
- Zero signs of data corruption, duplicate transactions, or authorization violations.
- Actual traffic reaches intended versions per rollout plan.
- Sufficient stable capacity remains to serve if rollout halts.

Stop conditions should distinguish warnings, pauses, and hard stops. A brief latency alert may warrant further observation; data errors or cross-tenant leaks require immediate halting. Never continue a rollout merely because the deployment controller reports progress if business metrics are degrading.

## 11. Comparing Rollback Capabilities

Rollback must account for application, routing, configuration, schema, and side effects:

| Strategy | How to Revert | Critical Limitations |
|---|---|---|
| Recreate | Stop 4.3.0, recreate 4.2.1 | Adds re-initialization downtime; requires compatible schema |
| Rolling | Gradually replace 4.3.0 replicas with 4.2.1 or revert to prior revision | Mixed-version state persists during rollback; batch and data control required |
| Blue-Green | Switch routing back to blue 4.2.1 | Safe only if blue can read green-written data and worker side effects are controlled |
| Canary | Stop canary, shift traffic back to stable 4.2.1 | Data written by canary remains; must be verified and handled separately |

Code rollback does not equal database rollback. If the new version wrote data under new semantics, verify the old version can read and process it. Otherwise, a roll-forward or data-repair migration may be needed instead of reverting to the old artifact.

## 12. Strategy Decision for This Scenario

Given Orders API requires continuous order intake, shares a database, and has event consumers on multiple versions, recreate poses clear downtime risk. If the team has sufficient capacity, strong telemetry, and version-based routing, canary is well-suited to validate risky changes on a traffic slice first. Rolling can follow once compatibility is proven and batch replacement is desired. Blue-green suits fast cutovers when dual-stack capacity exists and worker side effects are controlled.

A combined deployment approach could be:

1. Expand schema and verify version 4.2.1 still works.
2. Deploy 4.3.0 to a canary pool with minimal traffic/cohort.
3. Run smoke tests and compare stable/canary by route, version, and business outcomes.
4. Backfill data in batches while monitoring checkpoints and replication/DB health.
5. Expand canary across approved steps.
6. Once guardrails stabilize, use rolling to replace remaining replicas or blue-green if rapid switching is needed.
7. Retain 4.2.1 artifacts and config during the rollback window.
8. Contract old schemas/events in a separate release only after verifying all consumers migrated.

This decision relies on the scenario's assumptions. If the team lacks traffic segmentation and version-level telemetry, canary can create false confidence; improve observability first or use batch-gated rolling updates. If capacity cannot run two stacks, blue-green may not be feasible.

## 13. Execution Workflow and Checkpoints

Before rollout:

- Lock release ID, artifact digest, and environment-specific configuration.
- Verify schema expansion and event contract compatibility.
- Check capacity, quotas, networking, secrets, and dependencies.
- Prepare dashboards segmented by version, route, region, and business outcomes.
- Define batch/traffic steps, timeouts, guardrails, and observation windows.
- Prepare rollback artifact, routing/config revisions, and data runbooks.
- Identify release owner, approver, operator, and database/broker contacts.

During rollout:

- Verify target and release identity of each instance.
- Wait for readiness before sending traffic.
- Run smoke tests against the exact version.
- Monitor metrics, logs, traces, database, and queues.
- Pause or stop when guardrails fail.
- Record traffic percentages, completed batches, and decisions at every step.

After rollout:

- Verify all replicas/targets run the exact digest.
- Run smoke tests through main production routes.
- Reconcile data and events.
- Monitor an additional post-release window.
- Record release outcomes, issues, and any recovery decisions.
- Retire old artifacts/configs or contract schemas only after dependencies clear.

## 14. Practice Exercises

Use the Orders API scenario from Section 1. Answer the following questions and state assumptions where necessary.

### Exercise 1: Strategy Selection

The system requires continuous service, has capacity for up to two full stacks, supports fast traffic switching, and the team wants to keep the old version for recovery. Select the primary strategy and explain conditions required for safe rollback.

### Exercise 2: Capacity Constraints

The cluster lacks resources to run two full stacks simultaneously, yet can spare one extra replica during replacement. Which strategy fits better? What parameters must be set to prevent excessive capacity loss?

### Exercise 3: Mixed-Version

Old event consumers do not understand new semantics even though they ignore unknown optional fields. Determine whether rolling/canary is safe and how the event contract or rollout order must change.

### Exercise 4: Canary Metrics

Canary receives 3% of traffic, p95 is stable, yet only a few dozen order-creation requests occurred. Can you conclude the release is safe to jump to 50%? List additional data to collect.

### Exercise 5: Rollback After Migration

Backfill updated 40% of records to a new state, yet 4.2.1 cannot parse some new values. Describe why shifting traffic back to stable may be unsafe and propose recovery options.

### Exercise 6: Halting Rollout

During a rolling update, the first batch passes readiness yet `POST /orders` error rate spikes sharply. State immediate actions, evidence to inspect, and conditions to resume.

## 15. Suggested Answers and Reasoning

**Exercise 1:** Blue-green fits the stated constraints because green can be provisioned independently, pre-verified, and switched rapidly; blue stays ready as a fallback. However, rollback is safe only if databases/schemas and green-emitted events remain compatible with 4.2.1, and workers do not duplicate side effects. Check capacity, connection pools, and routing before switching.

**Exercise 2:** Rolling fits better since headroom allows one extra replica. Set max surge within capacity, bound max unavailable to levels the service tolerates, check readiness per batch, and do not terminate old replicas before the new batch passes gates. Calculate actual peak-hour capacity, not just desired replica counts.

**Exercise 3:** It cannot be deemed safe solely because consumers ignore unknown fields. If field or event semantics change, old consumers may misinterpret business state. Keep contracts compatible, emit versioned events or dual-publish during transition; deploy consumers supporting the new schema before producers change semantics. Start mixed-version rollout only after contract tests.

**Exercise 4:** Insufficient evidence. You need minimum sample sizes, observation durations covering traffic patterns, segmentation by route and transaction type, active smoke tests, trace/log checks, and business outcomes. Keep 3% or make a small policy-approved increment once samples suffice; never jump to 50% based on p95 from a few dozen requests.

**Exercise 5:** 4.2.1 may misread or reject backfilled records even if routing reverts cleanly. Pause rollout/backfill, identify exact converted values, inspect mappings, and check reversibility. If data can be safely reverted, run a checkpointed correction migration; otherwise, favor rolling forward a version compatible with the current schema or restoring per tested plans. Never bulk-edit data without reconciliation.

**Exercise 6:** Pause rollout immediately and keep stable replicas serving. Do not replace the next batch. Segment errors by version, route, and status; inspect traces/logs for `POST /orders`, database writes, event publishing, schemas, and dependencies. Resume only after root cause is found and fixed, smoke tests pass, business metrics return within thresholds, and the authorized owner approves. If data is incompatible with the old version, do not mechanically roll back code.

## 16. Rollout Strategy Selection Checklist

Before choosing a strategy, confirm:

- Maximum acceptable downtime and whether a change window exists.
- Capacity calculated for recreate, rolling surge, blue-green, or canary.
- API, schema, event, and shared-state compatibility across coexisting versions.
- Whether routing supports shifting traffic or cohorts by version.
- Ability to verify requests genuinely reach the right backend/version.
- Smoke tests and telemetry sufficient to evaluate each batch or traffic step.
- Guardrails, sample sizes, and observation windows defined.
- Old artifacts and configurations retained for the rollback window.
- Whether rollback is safe given written data and executed migrations.
- Control over workers, queues, scheduled jobs, and side effects during coexistence.
- Owners, approvers, operators, and runbooks in place for pause/stop/rollback/roll-forward.
- Completion criteria and post-release reconciliation defined.

Recreate is simple yet risks downtime; rolling replaces by batch and requires mixed-version compatibility; blue-green needs two stacks and clean routing switches; canary bounds initial blast radius yet requires reliable telemetry and samples. Comparing all four on one scenario reveals practical trade-offs. A good decision aligns with the service's proven downtime tolerance, capacity, data compatibility, traffic control, and recoverability.
