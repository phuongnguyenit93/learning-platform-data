# Choosing Roll-Forward When Rollback Is Unsafe or Infeasible

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, rollback is often the first option considered when a release causes errors: routing traffic back to the previously stable version or restoring an older artifact. However, rollback is safe only when the old version remains compatible with current system state. After data migrations, message format changes, newly written records, or external side effects, reverting to an old binary can lose data, misread state, or make the failure worse.

When system state has advanced to a point where the old version can no longer process it safely, the team must choose **roll-forward**: keep the system in its current state, fix the bug via configuration, feature flags, a hotfix, or a newer version, and roll it out along a controlled path. Roll-forward does not mean abandoning rollback principles; it is a decision grounded in data, application, and dependency compatibility and recoverability.

This lesson equips learners to recognize when rollback is no longer safe or feasible, select containment measures before fixing, design forward-moving fixes, handle irreversible migrations and side effects, and verify results through health checks, telemetry, and guardrails on Kubernetes or cloud.

## 1. Distinguishing rollback and roll-forward

**Rollback** returns a component to a previous version or state. Example: shifting traffic from `v2` back to `v1`, restoring an old image, or switching Blue-Green routes back to Blue.

**Roll-forward** fixes the current state using a newer change. Example: releasing `v2.0.1` to fix a bug in `v2`, running an additional migration to repair data, changing configuration, or disabling faulty behavior via a feature flag.

| Criterion | Rollback | Roll-forward |
|---|---|---|
| Direction of change | Revert to prior artifact/state | Move forward via new config, code, or migration |
| Primary condition | Old version can read/write current state and side effects are manageable | Bug can be fixed without breaking existing data/state |
| Timing | Can be fast if only shifting traffic/images when compatible | Requires building, testing, and releasing a new change; impact time can be reduced via containment |
| Data risk | May lose or misread new data if schema/semantics changed | Preserves current state but requires proper migration/repair |
| Example | Route traffic back to `v1` while schema stays compatible | Release `v2.0.1` fixing parser for newly written values |

There is no rule stating "rollback is always safer." The right choice depends on actual post-release state, not merely whether the old image still exists.

## 2. Conditions determining whether rollback is still safe

Before changing versions or routes, evaluate at least five compatibility layers:

1. **Application compatibility:** Can the old binary read the configs, state, sessions, and protocols currently in use?
2. **Database compatibility:** Do the current schema and data fall within values the old code understands?
3. **Message/event compatibility:** Can old consumers understand new messages, new event versions, or current offset/partition states?
4. **External side effects:** Can payments, emails, shipments, webhooks, or partner operations that already occurred be undone or compensated?
5. **Operational recoverability:** Do backups, replication, keys, secrets, routes, and capacity allow recovery within RTO/RPO?

If any layer is incompatible, rollback can worsen the incident. Document concrete evidence instead of relying on assumptions like "just swap the image tag back."

### 2.1. Signal matrix

| Post-release signal | Rollback risk | Initial direction |
|---|---|---|
| Schema only added nullable fields, old code ignores new fields | Usually low if readers/writers were tested | Rollback may be feasible; verify data and migrations |
| Columns dropped/renamed or incompatible type changes applied | Old code may fail queries or deserialization | Prefer forward migration or compatibility layer |
| New version wrote enum/status values old code does not recognize | Old code may reject or misinterpret records | Keep compatible binary or roll forward reader/fix |
| Data converted via a lossy transformation | Original values cannot be restored by swapping binaries | Roll forward or controlled data recovery from trusted source |
| New events/messages published that old consumers cannot parse | Old consumers may poison messages or misprocess | Upgrade consumers, transform messages, or ship schema-compatible fix |
| Payments/shipments/emails already executed | App rollback cannot delete side effects | Reconcile and compensate per business rules; roll forward |
| Old signing key already revoked/deleted | Old version may fail to verify still-valid tokens | Restore verifier/key via secure process or roll forward |
| Backups are stale or restore exceeds RTO | Restore may lose transactions or prolong outage | Avoid blind restore; prefer fixing forward |
| Two databases accepted independent writes | Authoritative source of truth is unclear | Halt writes cleanly, compare, and resolve conflicts before deciding |

Table entries are investigation signals, not automatic commands. For example, adding a nullable column is compatible only when the old application truly ignores it and no new constraints, triggers, or queries alter semantics.

## 3. Scenarios where rollback can become unsafe

### 3.1. Database migrations altered schema or semantics

Old binaries may depend on pre-migration column names, data types, constraints, indexes, or stored procedures. If the new version dropped old columns, changed data types, or wrote under new semantics, rolling back the binary does not restore the database.

Example:

- `v1` reads `orders.total_amount` in major currency units.
- `v2` switches to `amount_minor_units` and starts writing values in minor units.
- Once `v2` has written records, `v1` still reads the old `total_amount` or misinterprets units.

Swapping the image back to `v1` can cause monetary amounts to be misread. Keep a compatible application running, create a forward migration to sync/normalize data, or deploy an adapter that reads the new format accurately.

### 3.2. Data underwent irreversible transformations

A migration might merge two fields, round numbers, normalize text, or discard old details. If the transformation is lossy, a reverse migration cannot reliably reconstruct the original values.

Before running potentially lossy migrations:

- Identify which fields lose data or change meaning.
- Take snapshots/backups and verify restore capability.
- Retain mappings or source data needed for recovery.
- Test both the migration and reverse/forward recovery on representative data copies.
- Define explicitly the point of no return for reverting to the old schema.

When data has changed without a reliable recovery source, rolling forward with a corrective migration is usually safer than running speculative reverse migrations.

### 3.3. External side effects already happened

Code rollback cannot recall a captured payment, a sent email, a dispatched shipment, or a partner-processed webhook. If the old version reruns and submits the same request again, duplicate side effects can occur.

Use operation IDs/idempotency keys, partner status lookups, and compensation workflows. Compensation is a compensating business action, not always an exact reversal. For instance, issuing a refund is not identical to deleting a captured payment transaction.

### 3.4. Message queues and events advanced to a new schema

New producers may have published messages carrying new fields, enums, or event types. Rolled-back consumers may fail deserialization, route messages to dead-letter queues, or misinterpret state. Also consider committed offsets and processed events; reverting consumer code does not put committed events back into the queue.

If producers emitted new messages, you may need to keep compatible consumers, run a schema-translation adapter, or release a consumer fix. Never reset offsets across the board just to "rerun from scratch" without evaluating side effects and idempotency.

### 3.5. Keys, tokens, sessions, and protocols changed

If the new version issues tokens using a new key, alters cookie/session formats, or changes protocols, the old version may fail to read active sessions. If the old key was revoked or deleted, binary rollback will not restore token verification either.

Prioritize restoring read/verification capability through key management procedures, maintain key overlap while tokens remain valid, and ship a compatible fix. Never weaken signature verification or authorization just to make old code accept new payloads.

## 4. Roll-forward does not mean ramping traffic immediately

Once rollback is deemed unsafe, the first action is still limiting blast radius. Roll-forward is the direction for fixing state; before a fix is ready, you may need to:

- Halt rollout and hold current traffic percentages.
- Disable feature flags or kill switches if faulty behavior can be isolated from code that must remain.
- Reduce Canary weight or restrict by region/cohort if routing back to the old version is unsafe.
- Pause specific faulty request types or jobs while preserving written data.
- Switch certain flows to read-only or degraded mode per runbook.
- Block producers from emitting incompatible new messages, if doing so does not cause business loss.
- Preserve logs, traces, artifact digests, migration versions, offsets, and snapshots for investigation.

Containment depends on dependencies. If `v1` cannot read schemas written by `v2`, shifting traffic back to `v1` can cause failures; keeping `v2` tightly scoped while disabling the faulty feature may be safer. Never switch routes merely because rollback is a button available in the pipeline.

## 5. Decision workflow: rollback vs. roll-forward

Follow this sequence:

1. **Confirm the incident:** identify version, artifact digest, start time, region, route, and affected metrics.
2. **Limit blast radius:** halt promotion, hold traffic, cut exposure, or disable safely isolatable features.
3. **Freeze state mutations:** pause migrations/producers/jobs that could push data further during investigation, provided pausing introduces no new risk.
4. **Check rollback compatibility:** schema, data, messages, sessions/tokens, keys, external side effects, backups, and reverse replication.
5. **Evaluate RTO/RPO:** compare recovery duration and potential data loss of restore/rollback against fixing forward.
6. **Choose direction:** roll back when all compatibility and recovery conditions are proven; roll forward when reverting risks losing data or introducing new errors.
7. **Approve and execute:** use explicit runbooks, accountable owners, checkpoints, and traffic caps.
8. **Verify:** check health, error rates, latency, data, queues, side effects, and business metrics.
9. **Close:** document decision, root cause, repaired data, residual risks, and preventive actions.

```mermaid
flowchart TD
    A[Detect release causing failure] --> B[Stop promotion / limit blast radius]
    B --> C[Check schema, data, messages, keys, side effects]
    C --> D{Can old version safely read/write current state?}
    D -->|Yes, verified| E{Does restore/rollback meet RTO/RPO?}
    E -->|Yes| F[Roll back per runbook]
    E -->|No| G[Choose roll-forward / recovery]
    D -->|No or unknown| G
    G --> H[Containment: flags, traffic cap, pause jobs]
    H --> I[Hotfix / config fix / forward migration / compensation]
    I --> J[Canary the fix and check guardrails]
    F --> K[Verify data and business workflows]
    J --> K
    K --> L{Stable and data valid?}
    L -->|Yes| M[Continue expansion and close incident]
    L -->|No| N[Maintain caps, investigate, and iterate]
```

If rollback compatibility cannot be verified during the incident, treat rollback as unsafe. Never assume "no errors seen yet" means data is compatible.

## 6. Quick decision table

| Question | If Yes | If No or Unknown |
|---|---|---|
| Can the old binary read new schemas and data values? | Continue evaluating rollback | Prefer roll-forward/adapter |
| Does reverse migration preserve data? | May consider planned DB rollback | Do not run reverse migrations blindly |
| Are new messages/sessions/tokens understood and verified by the old version? | Continue evaluating | Keep compatible consumer/reader and roll forward |
| Can occurred side effects be safely compensated? | Execute business compensation | Reconcile and handle moving forward |
| Do backups/recovery meet RTO/RPO without losing needed writes? | Can choose restore per runbook | Prefer in-place repair or selective recovery |
| Can fault scope be isolated via feature flags/traffic? | Use containment to reduce impact | Evaluate stopping service or broader safe mode |

Choose rollback only when all required conditions are verified. A single "unknown" across schema, data, or side effects is reason to hold off reverting until evidence is obtained.

## 7. Roll-forward tactics

### 7.1. Configuration fix

If the root cause is misconfiguration and new config applies without changing schemas/protocols, fixing configuration can be the fastest path. Version configs, review diffs, bound scope, and retain a way to revert the config change if the fix causes other issues.

Never edit production configuration outside management systems without recording changes. Untracked configuration drifts across instances/regions and makes incidents hard to reproduce.

### 7.2. Feature flag or kill switch

If the bug sits behind a flagged behavior, toggling the flag off can cut impact while keeping the new binary compatible with already-written data. Before disabling, confirm the flag truly gates the buggy code path and turning it off will not break reading new data.

Feature flags do not replace authorization and do not reverse already-occurred side effects. If the flag only stops creating new transactions, existing transactions still require reconciliation.

### 7.3. Hotfix or patch release

Build a newer version such as `v2.0.1` addressing the direct root cause while preserving compatibility with current schemas and data. Hotfixes should be small, backed by regression tests reproducing the failure, and rolled out to a small canary scope before expanding.

Avoid bundling unrelated refactors into an incident hotfix if they widen test scope and obscure impact.

### 7.4. Forward database migration

When a new schema is already active or an old migration cannot be reversed, create a subsequent migration to bring data into a valid state. Migrations must be idempotent or checkpointed, batch-bounded, log modified row counts, and include verification steps.

If data was transformed erroneously, identify the authoritative source before repairing. Replaying from event logs, snapshots, or point-in-time backups may be required; never infer original data from lossy values.

### 7.5. Compensation and reconciliation

For external side effects, use business-appropriate compensation flows: refunds, shipment cancellations, corrective notifications, or ledger adjustments. Then run reconciliation to align internal state with partners.

Compensation itself can fail or require manual handling. Maintain operation IDs, per-step statuses, idempotent retries, and dead-letter/manual review queues for cases that cannot auto-recover.

## 8. Roll-forward with databases and migrations

### 8.1. Prefer Expand-Migrate-Contract

A compatible migration lets old and new application versions coexist:

1. **Expand:** add new columns/tables/fields that old code can ignore; retain old structures.
2. **Deploy compatible readers:** ship new code reading both old and new formats, without writing the new format if old consumers are not ready.
3. **Migrate:** backfill data in checkpointed batches, reconcile counts/checksums, and monitor lag.
4. **Switch writers:** switch writers once all required readers handle the new format.
5. **Observe:** maintain compatibility through the rollback window and monitor errors/consistency.
6. **Contract:** remove old structures only after the rollback window closes and no binaries/consumers still need them.

If you already passed Contract and dropped old columns, rolling back to the old binary may no longer be viable. Ship a forward fix or adapter instead of recreating empty columns and pretending data is restored.

### 8.2. Keep writer authority clear

During migrations, designate which database or service is the authoritative writer. If two sources accepted writes independently, before repairing:

- Pause or throttle writes per runbook if possible.
- Collect watermarks, transaction IDs, event offsets, and versions.
- Reconcile conflicting records using business rules.
- Identify client-confirmed data that must not be lost.
- Document conflicts and resolution decisions.

Never use timestamp-based last-write-wins for financial data or business state when clocks can drift or updates are non-commutative.

## 9. Choosing a deployment strategy for the fix

Roll-forward still requires selecting a rollout strategy aligned with downtime, resources, and blast radius.

| Strategy | How the fix is applied | When suitable | Points to watch |
|---|---|---|---|
| Recreate | Stop current version, then start fix | Downtime window allowed or parallel run impossible | Avoid dropping requests; check data state before restarting |
| Rolling Update | Replace Pods/instances in batches | Mixed-version and schema compatibility supported | Health/readiness must be solid; old version must not mishandle new data |
| Blue-Green | Prepare new environment, then switch traffic | Resources exist for two environments and route cutover is clean | Green must work with current data state; keeping Blue does not guarantee safe failback |
| Canary | Send partial traffic to fix, then ramp gradually | Per-version metrics and traffic controls exist | Ensure sufficient samples, freshness, labels, and guardrails before promoting |

When rollback is unsafe due to new data, Blue-Green does not magically solve it: Blue may still fail to understand data written by Green. Likewise, Rolling Update requires backward/forward compatibility; Canary shrinks blast radius but does not eliminate side effects.

## 10. Testing and guardrails for forward fixes

Before releasing a forward fix:

- Write tests reproducing the bug against production-matching schema/versions.
- Test both old and new readers if mixed-version instances remain.
- Test migrations/repairs on representative data copies and measure runtime.
- Verify idempotency when jobs or compensations retry.
- Check old and new messages/events, consumer lag, and dead-letter queues.
- Verify backups, snapshots, and restore readiness before running risky data operations.
- Define hard guardrails: data corruption, payment errors, authorization failures, 5xx, latency, and saturation.
- Prepare feature flags, traffic caps, and stop/go runbooks.

During the fix's Canary phase, compare against baseline across the same region/route/time window. Ensure telemetry is fresh, version-labeled, and sufficiently sampled; never delay containment/rollback upon hard safety failures.

## 11. Practical example: rollback unsafe after schema moved ahead

Suppose `checkout-api:v2` is deployed at 20% traffic. A migration added `payment_state_v2`; the new version has already written `AUTH_PENDING` and `CAPTURE_RECONCILED` states. `v1` understands only `PENDING`, `PAID`, and `FAILED`. After release, a bug causes some requests to return 500.

**Step 1 — Containment.** Stop ramping Canary, holding exposure at its current level or reducing it based on risk assessment. Disable the feature flag for the 500-inducing branch if doing so preserves the ability to handle the new states. Record image digests, migration version, record counts by state, and error traces.

**Step 2 — Evaluate rollback.** Check whether `v1` reads `payment_state_v2`. Because `v1` does not recognize `AUTH_PENDING` and `CAPTURE_RECONCILED`, shifting all traffic back to `v1` could misinterpret transactions or stall workflows. Do not roll back the binary merely because `v1` was previously stable.

**Step 3 — Choose roll-forward.** Keep a version capable of reading the new schema and build hotfix `v2.0.1` fixing the 500 branch. If needed, add state-machine handling for the new states; do not overwrite recorded states with old values if doing so loses payment details.

**Step 4 — Test.** Use staging data covering all three states to verify `v2.0.1` reads and processes them accurately, test retries/idempotency, and reconcile against the payment provider. Test both new requests and pending transactions.

**Step 5 — Canary the fix.** Roll out `v2.0.1` to a small cohort, tracking 5xx, payment reconciliation, duplicate charges, p95/p99, and queue lag. Ramp traffic stepwise once guardrails pass.

**Step 6 — Finalize.** Expand the fix, reconcile affected transactions, and document the decision not to roll back along with compatibility evidence. Consider deprecating old state support only after the rollback window ends and all consumers are updated.

If transactions appear captured without being recorded internally, never blindly submit another capture. Query the provider by idempotency/operation ID, then update internal state or execute compensation per payment procedures.

## 12. Runbook when choosing roll-forward

A runbook can use the following structure:

| Phase | Actions | Completion evidence |
|---|---|---|
| Detect | Identify version, artifact, scope, and failure | Incident timeline, dashboards, traces |
| Contain | Halt promotion, cap traffic, disable faulty behavior if safe | Traffic weights, flag state, health signals |
| Preserve | Save logs, event offsets, migration versions, snapshots, reconciliation data | Snapshot IDs, watermarks, artifact digests |
| Decide | Assess rollback compatibility and RTO/RPO | Decision with rationale and evidence |
| Fix forward | Config fix, hotfix, migration, adapter, or compensation | Change ID, test reports, migration results |
| Validate | Canary and verify data/business metrics | Guardrails, reconciliation, error/latency |
| Expand | Expand by region/batch/cohort | Per-step checkpoints |
| Close | Monitor stability, close incident, record action items | Post-incident record |

The incident commander must clarify who can halt rollouts, who approves migrations/repairs, who tracks business impact, and who authorizes expansion. Irreversible data changes require data owner participation in the decision.

## 13. Mistakes to avoid

- **Rolling back binaries without checking schema:** the old image boots, yet queries or deserialization of new data fail.
- **Immediately restoring the database:** risks wiping valid transactions committed after the snapshot.
- **Running automated reverse migrations:** lossy transforms and past side effects cannot be inverted accurately.
- **Disabling gates or health checks to push through:** removes protective signals during an active incident.
- **Turning off a feature flag without reconciling data:** prevents new errors but leaves past side effects unresolved.
- **Retrying external calls without idempotency:** creates duplicate charges, orders, or emails.
- **Promoting a fix from a single dashboard:** telemetry may lag, lack labels, or under-sample.
- **Assuming Blue-Green can always switch back:** the older environment may be incompatible with newly written data.
- **Leaving temporary exceptions or traffic caps indefinitely:** temporary containment needs an owner, TTL, and exit criteria.

## 14. Roll-forward decision checklist

### Evaluating rollback

- [ ] Running versions/artifacts and impact scope identified.
- [ ] Schemas, data types, enums/statuses, and actual records written by the new version inspected.
- [ ] Messages/events, sessions/tokens, signing keys, and consumer compatibility checked.
- [ ] Occurred external side effects and compensation feasibility inventoried.
- [ ] Backups, reverse replication, RTO/RPO, and write-loss risks verified.
- [ ] No unverified assumptions remain about the old version's read/write capability.

### Containment and forward fixing

- [ ] Promotion halted and blast radius bounded.
- [ ] Feature flags/kill switches used only when compatible with current data state.
- [ ] Logs, traces, event offsets, snapshots, and artifact digests preserved.
- [ ] Hotfix/config/migration backed by reproduction and regression tests.
- [ ] Migrations/repairs have checkpoints, idempotency, backups, and verification.
- [ ] Side effects reconciled or compensated per business rules.

### Release and verification

- [ ] Recreate/Rolling Update/Blue-Green/Canary selected based on compatibility and blast radius.
- [ ] Fix tested against current data/schemas and mixed versions if needed.
- [ ] Canary enforces freshness, label completeness, sample adequacy, and hard guardrails.
- [ ] Error rate, latency, health, queues, data, and business metrics verified.
- [ ] Go/No-Go checkpoints, owners, runbooks, and stop conditions defined.
- [ ] Rationale for choosing roll-forward, outcomes, and preventive actions recorded.

Roll-forward is the appropriate path when the old version cannot safely handle data state or side effects formed after release. Limit impact first, preserve evidence, verify recoverability, and fix via tested, guardrail-protected forward changes. Roll back only when the old version is proven compatible with current state and reverting meets data, recovery-time, and business requirements.
