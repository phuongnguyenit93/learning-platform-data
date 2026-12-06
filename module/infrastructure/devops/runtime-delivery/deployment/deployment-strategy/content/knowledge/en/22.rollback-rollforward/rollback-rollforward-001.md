# Distinguishing Version Rollback from Rolling Forward on a New Version

> **Lesson scope:** Rollback and Roll-forward in the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module. This lesson guides the choice between returning to a previously stable release and deploying a subsequent fix on top of the current version. Decisions are framed in the context of Recreate, Rolling Update, Blue-Green, Canary, and Kubernetes/cloud deployments, taking into account schema, written data, side effects, feature flags, traffic routing, and recovery time.

## 1. What problems do rollback and roll-forward solve?

After a release introduces failures, operations teams need to restore service quickly and protect business data. There are two main approaches:

- **Rollback:** returning the system to a previously known-good version or configuration. Typically this means shifting traffic back to an older artifact, restoring an image digest, turning off new behavior, or restoring a verified release.
- **Roll-forward:** keeping the current foundation and deploying a subsequent change to fix the issue. That change can be a hotfix, patch, new configuration, additional migration, or a new build that resolves the root cause.

Example of checkout v2 failing when creating orders:

~~~text
Previous release:
  checkout v1  ---> Database schema S1
       |
       v
  Operating stably

New release:
  checkout v2  ---> Database schema S2
       |
       v
  Order creation error / timeout

Option A — Rollback:
  Route traffic back to checkout v1
  Keep schema S2 if v1 is still compatible

Option B — Roll-forward:
  Fix the bug in v2 code
  Build checkout v2.0.1
  Test and deploy the fix through release gates
~~~

Rollback is usually suitable when the older version can still run against the current data state and dependencies. Roll-forward is suitable when going back to the older version is unsafe, incompatible, or fails to resolve state that has already changed.

These two approaches are not mutually exclusive during an incident. An operations team can turn off a feature flag to reduce impact immediately, route traffic back to stable, and then deploy a forward fix. It is also possible to roll back the application while still forward-fixing the data. What matters is identifying each layer being restored: traffic, artifact, config, schema, business records, or external side effects.

## 2. Distinguishing what can be rolled back

The word "rollback" is often used loosely for many different actions. They should be separated clearly:

| Target | Example action | Can it be reverted easily? |
| --- | --- | --- |
| Traffic | Shift routes from Green to Blue or Canary to Stable | Usually fast if the old backend is still healthy |
| Application artifact | Run the previous image digest again | Conditional; depends on schema/data/runtime |
| Configuration | Restore a config revision | Conditional; may change behavior immediately |
| Feature flag | Turn off a treatment or enable a kill switch | Usually fast, but propagation needs verification |
| Database schema | Run a down migration or restore | High risk; may lose data or break other consumers |
| Business data | Restore records, fix values, or compensate | Requires business analysis and audit |
| External side effect | Refund, cancel shipment, send corrective notice | Cannot be "undone" as-is; requires compensating actions |
| Queue/event | Replay, reprocess, or switch consumers | Requires idempotency and side-effect checks |

Reverting an image does not automatically reverse committed transactions. Switching a Service selector back to Blue does not recall already-sent emails. Running Kubernetes `rollout undo` does not automatically reverse a database migration. Turning a feature flag OFF does not delete data already written by that treatment.

Therefore, an incident runbook must specify which action is code rollback, traffic rollback, config rollback, data repair, or compensation. Never use a single command and assume the entire system has returned to its previous state.

## 3. When to roll back vs. when to roll forward?

The decision depends on severity, reversibility, data compatibility, recovery time, and the risk of the fix.

| Condition | Rollback is usually suitable | Roll-forward is usually suitable |
| --- | --- | --- |
| Old artifact | Still available and known stable | No longer compatible or has other defects |
| Current schema | Old version reads/writes safely | Schema changed in a way old code cannot understand |
| Written data | No new format/state breaking the old version | New data requires repair logic or a subsequent migration |
| Cause | Clearly tied to the new release and old version is unaffected | Fix requires new logic/config/data changes |
| Time | Can switch back to stable quickly | Rollback is slow or causes additional downtime |
| Security | Old version does not contain the relevant vulnerability | Old version has a vulnerability and cannot be restored |
| Dependency | Old version is compatible with current dependencies | Dependency was upgraded and no longer supports the old version |
| Side effect | New side effects can be stopped and old version continues safely | Requires repair/compensation or logic to handle the new state |
| Blast radius | Can be reduced quickly via routing/flag | Rollback would affect more services/regions |

### 3.1. Roll back when reversibility conditions are proven

For example:

- v2 increases 5xx errors immediately after deployment.
- The database schema remains compatible with v1.
- v2 has not yet written data in a new format.
- The v1 image digest still exists.
- Dependencies still serve the contract that v1 needs.
- Shifting traffic back to v1 can complete within RTO.

In this case, rollback is usually the fast, low-risk recovery path.

### 3.2. Roll forward when state has moved ahead

For example:

- v2 has written data that v1 cannot read.
- A contract migration has already dropped old fields.
- A dependency has switched to a protocol that does not support v1.
- The old version contains a security vulnerability that must be avoided.
- The bug lies in a data transformation or business state; reverting code will not fix corrupted data.
- A small fix can be tested and released more safely than restoring the entire system.

Roll-forward does not mean leaving traffic open to the broken version. You can keep traffic low, turn off a feature flag, route to a compatible stable pool, or enable maintenance mode while preparing the fix.

### 3.3. Combining both

A common workflow is:

1. Turn off a feature flag or stop traffic to the failing path.
2. If the old artifact is compatible, roll back traffic/application to reduce impact.
3. Keep the expanded schema and committed data intact.
4. Investigate and fix the code or data with a forward fix.
5. Deploy the fix via Canary/Blue-Green.
6. Only contract or clean up after the release stabilizes.

This separates containment from the permanent fix. There is no need to force every action to be exclusively rollback or roll-forward.

## 4. Recovery decision tree

You can follow this sequence when a release is found to cause an incident:

~~~text
             New release causes an incident
                       |
                       v
             Safety/data/security risk?
                 /              \
               Yes               No
               |                  |
               v                  v
       Disable flag / stop     Identify scope,
       traffic immediately     version, and cause
               |                  |
               +--------+---------+
                        |
                        v
          Can the old artifact still run with
          current schema, data, and dependencies?
                  /             \
                Yes              No
                |                 |
                v                 v
       Controlled rollback     Keep traffic safe,
       of traffic/artifact     prepare roll-forward
                |                 |
                v                 v
       Verify SLIs and data    Build/test forward fix
                |                 |
                +--------+--------+
                         |
                         v
              Reconcile side effects/data
                         |
                         v
                 Record decision and audit
~~~

A decision tree does not replace the incident commander or organizational policy. Security incidents, data corruption, or payment errors may require dedicated containment procedures that prioritize stopping harmful behavior immediately.

## 5. Compatibility checks before rolling back an artifact

Before starting an older version, verify at least the following layers:

### 5.1. Database schema

- Can the old version query the current schema?
- Do the old columns/tables/indexes still exist?
- Do new constraints reject valid writes from old code?
- Are data types, nullability, enums, and defaults still compatible?
- Which migrations have already run and which have not?
- Is there any DDL in progress or incomplete replication?

If Expand–Migrate–Contract was used, the expanded schema is usually designed so both v1 and v2 can run against it. Keeping the expanded schema and rolling back the app is usually safer than rushing a down migration.

### 5.2. Business data

- Has the new version written records using a new state/format?
- Does the old version understand the new state?
- Are there new enum values, new currency units, or new semantics?
- Is a backfill partially completed?
- Is there a dual-write mismatch?
- Are there committed transactions whose responses were lost?

If v2 has created new state, an adapter, compatibility view, or data repair may be needed before v1 receives traffic.

### 5.3. Events and queues

- Has the v2 producer published events with a new schema?
- Can the v1 consumer read the new events?
- Does the queue hold unprocessed new messages?
- What events could a DLQ or replay re-emit?
- Did the idempotency key format change?
- Can a v1 worker process state created by a v2 worker?

Do not roll back consumers to v1 if v2 messages remain in the queue and the old consumer cannot understand those payloads.

### 5.4. Cache, sessions, and tokens

- Did cache serialization change?
- Can sessions created by v2 be read by v1?
- Are new token claims or signing keys accepted by the old validator?
- Are there new cache keys or local Pod state?
- Are TTLs of old/new state still active?

If incompatible, you may need to keep a v2 reader, perform planned cache eviction, or use a bridge version before shifting traffic.

### 5.5. External dependencies

- Has an API provider removed the old endpoint?
- Have TLS/certificates/keys been rotated?
- Have message brokers/topics/consumer groups changed?
- Is the feature flag/config schema compatible?
- Have third-party providers already received requests/side effects under the new logic?

Do not evaluate rollback solely from the application image. Evaluate every contract that the old artifact depends on.

## 6. Rolling back code does not mean rolling back data

This is the most important principle in production recovery.

Suppose checkout v2 created 100 orders under a new schema, and then a fee calculation bug is discovered. Rolling back the image to v1 can stop the bug from recurring, but:

- The 100 created orders still exist.
- Incorrect fees have been written to the ledger.
- The payment provider may already have captured funds.
- `OrderCreated` events have already been published.
- Confirmation emails may already have been sent.
- Downstream inventory may already have reserved stock.

Those side effects must be reconciled separately.

| State | Appropriate action |
| --- | --- |
| Only failed requests, nothing committed | App/traffic rollback may suffice |
| Record committed but event not yet emitted | Check outbox and state; avoid publishing bad events |
| Event emitted and processed by consumers | Reconcile consumer state; compensation may be needed |
| Payment already captured | Look up provider reference; refund/void per business rules if needed |
| Shipment already created | Cancel shipment or handle return per workflow |
| Email/webhook already sent | Cannot be recalled; may send a corrective notification |
| Incorrect data transformation | Data repair with audit, backup, and idempotency |

Never run `DELETE` or a down migration to "put data back the way it was" without understanding dependent side effects. A transaction may already have been consumed by another system.

## 7. Controlled roll-forward

Roll-forward means deploying a new change to fix a bug, not continuing to ship fast while skipping tests.

### 7.1. Small hotfixes

A hotfix may address:

- Null handling or validation.
- Incorrect feature flag condition.
- Timeout/retry configuration.
- Enum mapping.
- Query or index usage.
- Race conditions.
- Parsing or API contract bugs.

Before deploying, define the scope of the change and check compatibility with data already written by the buggy version.

### 7.2. Forward migrations

If schema/data needs fixing, create a new migration with its own version:

- Inspect the current schema state.
- Write an idempotent migration or use a ledger/checkpoint.
- Backfill in batches.
- Reconcile counts and business invariants.
- Do not overwrite newer data.
- Have a resume/retry plan.
- Only enable dependent code after migration gates pass.

Do not edit the history of migrations that have already run in production to pretend an old migration never existed. Create a subsequent migration to fix the current state.

### 7.3. Roll-forward when rollback is impossible

If the old code is incompatible, keep traffic on an existing stable path if one exists; otherwise reduce traffic or enable maintenance mode. Prepare the forward fix with:

- Reproduction from logs/traces.
- Unit/integration/contract tests for the root cause.
- Migration/data repair if needed.
- Canary on a small slice of traffic.
- Guardrails and a rollback/forward recovery plan.
- Immutable image digest and release record.

### 7.4. Avoiding hotfixes with no exit path

A hotfix can resolve the immediate incident while introducing a temporary branch of logic. Document clearly:

- Reason for the hotfix.
- Owner.
- Blast radius / scope of impact.
- Removal criteria.
- Tests to add.
- Cleanup deadline.
- Whether it needs backporting or forward-merging to other release branches.

## 8. The role of feature flags and kill switches

A feature flag can be the fastest containment method when the bug is isolated to new behavior and the old code path still works.

Example:

- v2 is deployed with the `pricingV2` flag ON.
- The pricing bug only occurs when the flag is ON.
- Turning the flag OFF routes requests back to the old logic without changing images.
- The team then fixes the code and deploys v2.0.1.

However, you must verify:

- Flag propagation to every instance/region.
- Default behavior when the flag provider is unreachable.
- Whether caches and local evaluation retain stale values.
- Whether in-flight requests complete with the old or new logic.
- Whether data already created by the treatment is compatible.
- Whether workers/background jobs use the same flag.

Turning a flag OFF does not undo side effects that already occurred. If the treatment emitted events or captured payments, separate reconciliation is required.

### 8.1. A flag is runtime configuration, not an artifact rollback

| Action | What changes | Scope |
| --- | --- | --- |
| Turn flag OFF | Stops one behavior | Can target cohort/region/request |
| Artifact rollback | Runs old code | All instances or selected pool |
| Roll-forward | Deploys fixed code | New release |
| Data repair | Fixes written records | Specific data scope |
| Compensation | Creates compensating business action | Payment/refund/shipment/event |

Do not use flags as a permanent substitute for fixing buggy code. Temporary flags need an owner, expiry, and cleanup plan; operational kill switches may be kept if they serve a clear operational purpose.

## 9. Recovery strategies across Recreate, Rolling Update, Blue-Green, and Canary

### 9.1. Recreate

Recreate stops the old version before starting the new one. When a failure occurs:

- If the old artifact and current schema are compatible, redeploy the old artifact.
- Plan for downtime while stopping the faulty version and restarting the stable one.
- Check migration and data state before reverting.
- If the old version is incompatible, keep maintenance/traffic blocked and roll forward.

Recreate may incur downtime for both the release and the rollback. Health checks and startup time must fit within RTO.

### 9.2. Rolling Update

Rolling Update replaces Pods gradually. If v2 fails:

- Stop the rollout immediately.
- If v1 Pods are still healthy, keep traffic on the stable Pods.
- Use `rollout undo` or apply the previous manifest/image digest.
- Verify the old ReplicaSet, readiness, and EndpointSlices.
- Do not remove the expanded schema if v1 still needs it.
- Monitor in-flight requests and connection draining.

A rollback is itself a new rollout: v2 Pods must gradually be replaced by v1 Pods. Meanwhile, mixed-version traffic can still occur. Compatibility between v1/v2 and data is required.

### 9.3. Blue-Green

Blue-Green can switch traffic back to Blue quickly if Blue is still running and compatible:

1. Keep Blue ready during the rollback window.
2. Switch routes to Green according to gates.
3. When Green fails, switch routes back to Blue.
4. Verify LB/service mesh propagation and connection draining.
5. Check whether data written by Green can be safely read by Blue.
6. Keep Green for investigation if needed; do not delete evidence.

Fast traffic switching does not mean data rollback. If Green wrote a new format, Blue may fail to read it; verify before failing back.

### 9.4. Canary

Canary limits blast radius by sending only a fraction of traffic to the candidate:

- Hold the current traffic weight or pause rollout when metrics look abnormal.
- Abort Canary and route back to stable when guardrails fail.
- Turn off a flag if the bug is only in the treatment.
- Check side effects already created by the Canary cohort.
- Reconcile queues/events and transactions before replaying.
- Only ramp traffic again after a forward fix passes gates.

Canary reduces initial impact scope, but a Canary request can still write to a shared database or emit system-wide events.

### 9.5. Comparing recovery approaches

| Strategy | Traffic rollback | Artifact rollback | Primary risk |
| --- | --- | --- | --- |
| Recreate | No parallel old pool; requires restart | Redeploy old artifact | Downtime and schema compatibility |
| Rolling Update | Keep/shift traffic to old Pods if still present | Roll back to old ReplicaSet/image | Mixed-version during rollback |
| Blue-Green | Switch route back to Blue quickly | Keep Blue, discard/do not promote Green | Data written by Green may be incompatible |
| Canary | Set weight to stable / 0% candidate | Abort candidate or deploy old artifact | Side effects already occurred in the small cohort |

## 10. Kubernetes: rolling back a Deployment and verifying

### 10.1. Checking rollout history

~~~bash
kubectl -n production rollout history deployment/checkout
kubectl -n production get deployment checkout -o wide
kubectl -n production get replicasets -l app=checkout
kubectl -n production get pods -l app=checkout -L version
~~~

Inspect revisions, image digests, replica counts, and Ready status. Never assume an older revision is safe solely from its revision number; cross-check against release records and verified artifacts.

### 10.2. Rolling back to a previous revision

~~~bash
kubectl -n production rollout undo deployment/checkout
kubectl -n production rollout status deployment/checkout --timeout=300s
kubectl -n production get pods -l app=checkout -L version
~~~

If you need to select a specific revision:

~~~bash
kubectl -n production rollout undo deployment/checkout --to-revision=12
~~~

The revision number is an example. Always inspect rollout history before choosing. `rollout undo` reverts the Pod template to the previous revision; it does not automatically restore databases, ConfigMaps, Secrets, external services, or side effects.

### 10.3. Using known manifests/image digests

With GitOps, revert desired state to a reviewed stable commit/revision. If mutable image tags are used, a rollback might pull a different image from the original artifact. Prefer immutable image digests and store manifests by release ID.

Do not patch the live cluster directly only for the GitOps controller to immediately reconcile back to the broken desired state. A rollback must update the desired-state source or pause sync via a managed procedure.

### 10.4. Post-rollback verification

- Deployment is running the exact expected image digest.
- ReplicaSet is stable and Pods are Ready.
- Service/Ingress/Gateway routes to the intended backend.
- Error rate, latency, and saturation have recovered.
- Database queries/constraints do not produce new errors.
- Queue lag, DLQ, and worker versions align.
- Business metrics and transaction data are reconciled.
- No traffic reaches the faulty candidate other than draining connections.

`rollout status` only confirms rollout progress according to the controller; it does not prove the business workflow has recovered.

## 11. Roll-forward on Kubernetes and GitOps

### 11.1. Building a new artifact

Every forward fix needs an artifact with its own version/digest, such as `checkout v2.0.1`. Do not overwrite the `v2.0.0` image using the old tag, as that makes it difficult to reproduce the exact release state.

### 11.2. Testing before opening traffic

- Unit test reproducing the bug.
- Integration test against the current database/schema.
- Contract tests with both old and new services/consumers.
- Regression tests for business flows.
- Security scan if changes touch dependencies/auth.
- Smoke tests and synthetic transactions.
- Rollback/forward recovery plan.

### 11.3. Deploying through gates

~~~bash
kubectl -n production set image deployment/checkout checkout=registry.example.com/checkout:v2.0.1
kubectl -n production rollout status deployment/checkout --timeout=300s
kubectl -n production get pods -l app=checkout -L version
~~~

This is an example for lab or imperative workflows. In GitOps environments, update the manifest in the repository and let the controller sync via an approved pipeline. Do not run direct imperative commands if policy requires all changes to go through Git.

### 11.4. Forward migrations

If the forward fix requires schema/data changes:

1. Check the current migration state.
2. Create a new migration; do not edit already-applied history.
3. Expand the schema first if needed.
4. Run backfill/repair in batches with checkpoints.
5. Validate business invariants.
6. Deploy compatible code.
7. Open traffic in stages.
8. Only contract after the rollback window closes.

## 12. Handling databases and data repair during recovery

### 12.1. Prefer keeping schemas compatible

If v2 added a new column and v1 still runs on that schema, rolling back the app does not require running a down migration. Keeping the expanded schema reduces risk and allows a forward fix to continue using the new data.

### 12.2. Audited data repair

Data repair requires:

- List of records and affected scope.
- Authoritative data source.
- Transformation rules and rationale.
- Preview/dry-run and expected counts.
- Checkpoints and idempotency keys.
- Transaction/batch size.
- Audit log of operator and timestamp.
- Postconditions and reconciliation.
- Recovery procedure if repair fails partway through.

Never perform mass updates/deletes assuming every record created during the faulty release is wrong. You must identify which records are actually affected.

### 12.3. Compensation for side effects

Some actions cannot be reversed by editing the database:

- Captured payments require refund/void per provider and business rules.
- Dispatched shipments require cancellation/return flows.
- Sent emails cannot be recalled; a corrective notice may be sent.
- Dispatched webhooks require correction events or consumer reconciliation.
- Redeemed vouchers may require ledger adjustments.

Compensation is a new business action with idempotency, approval, and audit. Do not call it an "undo" when an external system has already recorded the original action.

### 12.4. Restoring from backup

Restore is an option for severe data corruption, but it typically has broad impact and significant RTO/RPO trade-offs. Consider:

- Backup consistency and snapshot timestamp.
- Whether point-in-time recovery is available.
- How valid transactions created after the snapshot will be handled.
- Replication topology and regions.
- External side effects outside the database.
- Post-restore reconciliation procedures.

Restoring a database does not automatically restore payment providers, emails, consumed queues, or other services. A system-wide incident plan is required.

## 13. Decisions based on RTO, RPO, and blast radius

- **RTO (Recovery Time Objective):** maximum acceptable time to restore service.
- **RPO (Recovery Point Objective):** maximum acceptable amount/time window of data loss.
- **Blast radius:** scope of affected users, transactions, regions, or services.

Artifact rollback may be fast, but it does not reduce RPO if bad data has already been written. Database restore may achieve correctness, but exceed RTO. Roll-forward can preserve current data, but requires build/test/deploy time.

| Scenario | RTO/RPO considerations | Common recovery path |
| --- | --- | --- |
| v2 returns 5xx, no new data written | Short RTO, low RPO risk | Traffic/artifact rollback |
| v2 wrote some bad records | Need to preserve transaction history | Containment + rollback/flag + data repair |
| Migration dropped column, v1 won't run | RTO critical, schema not easily reversible | Roll-forward/forward migration |
| Security vulnerability in v1 | Cannot return to vulnerable version | Roll-forward or another safe release |
| Canary fails in only one region | Limit blast radius by region | Abort region/route to stable, verify failover |
| Widespread database corruption | RPO and consistency are decisive | Restore/PITR + reconciliation |
| Third-party payment timeout | Transaction outcome unknown | Query provider/reconcile before retry |

Define RTO/RPO per incident class and test through drills. Do not merely write targets in documentation; measure actual elapsed time from detection to containment, recovery, and verification.

## 14. Incident runbook: rollback or roll-forward

### 14.1. Immediate containment

- Confirm alerts and blast radius.
- Stop further traffic ramps or rollouts.
- Turn off kill switch/feature flag if new behavior is the fault source.
- Pause workers/producers if ongoing side effects continue.
- Preserve logs, traces, event IDs, and release metadata.
- Assign an incident commander and technical owner.

### 14.2. Assessing rollback feasibility

- Is the previous stable artifact available with the exact digest?
- Are the current schema and data compatible?
- Can queues/events/caches/sessions/tokens still be read?
- Do dependencies still support the old contract?
- Does the old version carry security risks or known bugs?
- Can traffic switching meet RTO?
- Is there data/side effect requiring reconciliation?

### 14.3. Choosing the recovery direction

- If compatible and fast: roll back traffic/artifact.
- If only new behavior is broken: disable the flag and keep the artifact if safe.
- If old code is incompatible: keep traffic safe and roll forward.
- If data is already corrupted: contain first, then perform separate data repair/compensation.
- If external side-effect outcome is unknown: mark UNKNOWN and reconcile before retrying.
- If a security issue: do not revert to the vulnerable artifact.

### 14.4. Verifying recovery

- SLIs/SLOs return within thresholds.
- New business transactions succeed.
- No duplicate or missing operations remain.
- Queue lag and DLQ are within thresholds.
- Database integrity and replication are healthy.
- Traffic reaches the intended version/region.
- Client sessions/reconnects work properly.
- No remaining producers or feature flags continue causing errors.

### 14.5. Recording the decision

The incident record should include:

- Release ID, image digest, and config revision.
- Timestamps for detection, containment, rollback/roll-forward, and recovery.
- Metric/trace/log evidence.
- Schema migration and data state.
- Decision to roll back or forward, rationale, and approver.
- Occurred side effects and reconciliation.
- Actual RTO/RPO.
- Follow-ups, owners, and deadlines.

## 15. Testing rollback and roll-forward before production

An unrehearsed recovery plan is just an assumption.

### 15.1. Rollback drill

- Deploy candidate to staging.
- Generate representative traffic and state.
- Switch routes back to stable.
- Run the old artifact against the current schema.
- Check APIs, workers, queues, sessions, and data.
- Measure recovery time.
- Verify rollback does not lose valid data.

### 15.2. Roll-forward drill

- Introduce a reproducible bug.
- Prepare a hotfix and migration if needed.
- Run tests and security checks.
- Deploy the candidate fix using Canary/Blue-Green.
- Verify metrics and business invariants.
- Measure time from code fix to recovery.
- Verify how to proceed if the forward fix also fails.

### 15.3. Fault injection

In test environments, simulate:

- Pod crash mid-request.
- Database connection reset after commit.
- Migration job failing mid-way.
- Queue redelivery after a side effect already happened.
- Region failover to an older version.
- Slow feature flag propagation.
- Third-party timeout with an UNKNOWN outcome.

The goal is to verify runbooks and data safeguards, not just rollout commands.

## 16. Common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating image rollback as full system recovery | Data/events/side effects remain in new state | Separate artifact, traffic, schema, data, and external side effects |
| Running down migration immediately after rollback | Data loss or breaking other services | Keep expanded schema; contract separately |
| Rolling back to old artifact without checking schema | Old code fails to query/parse | Compatibility matrix and rollback drills |
| Leaving traffic flowing while preparing a hotfix | Blast radius grows | Pause/contain first |
| Rolling forward without testing | Causes a second incident | Reproduce, test, and roll out through gates |
| Using mutable image tags | Cannot reproduce the old artifact | Pin image digests and release manifests |
| GitOps reconciling back over the fix | Direct rollback gets overwritten | Update desired state through proper workflow |
| Disabling flag without checking propagation | Some instances keep running treatment | Verify config revision and runtime metrics |
| Replaying queue without preserving idempotency keys | Duplicate side effects | Preserve operation IDs and reconcile |
| Restoring DB while forgetting external systems | Cross-system state drift | Reconcile payments, queues, notifications, and partners |
| Ignoring RTO/RPO | Picking a recovery path that misses targets | Rehearse and measure real elapsed times |
| Not saving decision records | Hard to audit and repeat mistakes | Incident timeline, owner, and evidence |

## 17. Lab exercise: choosing rollback or roll-forward for checkout

### Objectives

- Identify whether an issue stems from artifact, config, schema, or data.
- Evaluate whether v1 can run on the current schema.
- Perform traffic/artifact rollback on Kubernetes.
- Create a forward fix and deploy via Canary.
- Reconcile side effects that already occurred.
- Document the decision with RTO/RPO and evidence.

### Lab prerequisites

- Kubernetes cluster or sandbox namespace.
- Checkout v1, v2, and v2.0.1.
- Sandbox PostgreSQL with schema S1/S2.
- Feature flag `checkout.newPricing`.
- Gateway/Service routing capable of shifting traffic.
- Simulated `OrderCreated` queue and worker consumer.
- Dashboards for error rate, latency, DB mismatch, and business metrics.
- No real payments or real customer data.

### Lab A — Incident suitable for rollback

1. Deploy checkout v1 and record its image digest.
2. Expand schema S1 to S2 while keeping old columns.
3. Deploy checkout v2 and shift a portion of traffic.
4. Simulate 5xx errors in v2 before writing new data.
5. Stop the traffic ramp.
6. Verify v1 is compatible with S2.
7. Roll back traffic/artifact to v1.
8. Check error rate, latency, DB, and business flow.
9. Record recovery time and release record.

### Lab B — Incident requiring roll-forward

1. Deploy v2 with new logic that writes several records in format S2.
2. Simulate a bug causing v1 to fail reading the new state.
3. Confirm rolling back to v1 is unsafe.
4. Disable feature flag or cap traffic for containment.
5. Create v2.0.1 fixing the parser/logic while staying compatible with S2 data.
6. Run tests and migration/repair if needed.
7. Deploy v2.0.1 via Canary.
8. Verify data invariants and business outcomes.
9. Ramp traffic after gates pass.

### Lab C — Side effects have already occurred

1. Let v2 publish `OrderCreated` and have the worker process it.
2. Simulate a failure after sandbox notification/payment execution.
3. Identify event ID, operation key, and external reference.
4. Do not replay the message with a new key.
5. Reconcile provider/worker state.
6. Run simulated compensation if needed.
7. Save audit record and verify zero duplicates.

### Lab D — Choosing direction via matrix

For each scenario, record the decision, conditions, and evidence:

| Scenario | Question | Decision to evaluate |
| --- | --- | --- |
| 5xx spikes, schema compatible | Can the old version run? | Rollback |
| New feature causes wrong pricing | Can the flag be safely disabled? | Flag OFF, then forward fix |
| Old column already dropped | Can the old version query? | Controlled roll-forward/restore |
| Payment timeout | Has the provider captured funds? | UNKNOWN and reconcile |
| v1 has critical CVE | Can we revert to it? | Roll forward to a safe artifact |
| Canary fails in Region A | Does Region B have compatible version/schema? | Route by region after compatibility check |

### Lab log

| Milestone | Artifact | Schema | Traffic | Data/side effect | Decision |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 | S1 | v1 100% | Normal | Stable |
| Expand | v1 | S2 | v1 100% | Old + new columns | Continue |
| Canary | v2 | S2 | v1/v2 | No new state yet | Observe |
| Incident A | v2 failing | S2 | v2 errors rising | No new state written | Rollback |
| Incident B | v2 failing | S2 | v2 wrote new state | v2 state exists | Containment + forward fix |
| Recovery | v1 or v2.0.1 | S2 | Stable/canary | Reconciliation complete | Verify |
| Contract | v2.0.1 | S3 if needed | v2.0.1 100% | Rollback window ended | Approval |

States are illustrative only. In the lab, record image digests, migration IDs, feature flag revisions, event/operation IDs, timestamps, and before/after metrics.

## 18. Self-check questions

1. How do artifact rollback and data rollback differ?
2. Why should an expanded schema usually be kept after rolling back the application?
3. When is roll-forward safer than rollback?
4. If a feature flag is turned OFF, which side effects still need reconciliation?
5. Why is Kubernetes `rollout undo` insufficient to declare the system recovered?
6. If v2 has already published new events to a queue, why shouldn't the consumer be rolled back to v1 immediately?
7. When is compensation needed instead of data rollback?
8. Why shouldn't already-applied migration history be edited in production?
9. Blue-Green can switch traffic quickly, yet what rollback failure can it still encounter?
10. How do RTO and RPO influence the rollback/roll-forward decision?
11. When GitOps manages a cluster, what must a rollback update?
12. Which conditions must be met before declaring an incident recovered?

**Reference answers:** (1) Artifact is code; data and side effects have their own lifecycles; (2) Keeps the ability to run old code and avoids data-losing down migrations; (3) When schema/data/dependencies are no longer compatible with the old artifact or the old version has a vulnerability; (4) Payments, events, emails, shipments, records, and jobs already executed; (5) The command only swaps the Pod template and does not verify DB, queues, routing, or business logic; (6) Newer messages still in the queue may fail to parse/process; (7) When external actions have already been recorded by another system; (8) Because ledgers/audits and actual state have moved forward, requiring a new migration; (9) Blue may fail to read data written by Green; (10) They bound acceptable recovery time and data loss; (11) Desired state/manifests or a stable commit; (12) SLIs, business invariants, data reconciliation, queues, routing, and side effects are all verified.

---

**Operational principle:** Rollback means returning to a previously known-stable application state when the old artifact remains compatible with current schema, data, and dependencies. Roll-forward means deploying a subsequent change when state has moved ahead or the old version is no longer safe. In both cases, contain first, check side effects and data separately, verify recovery using SLIs and business invariants, and record the decision along with its evidence.
