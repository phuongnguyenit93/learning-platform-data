# Rehearsing Version Rollbacks with Data Changes

A release can deploy cleanly from a technical standpoint yet fail when processing real data. For instance, a new version might alter table structures, change order status types, backfill millions of records, or change how messages are written to a queue. When a defect surfaces, reverting the binary to the previous version does not automatically restore operability: older code may fail to read the new schema, transformed data may no longer fit the old model, and transactions committed after migration could be lost if restoring the database from a snapshot.

Within **DevOps Reliability Operations – Operational Readiness**, rehearsing version rollbacks with data changes must validate applications, schemas, data, traffic, queues, dependencies, and decision-making authority together. Teams must prove beforehand that they can halt rollouts, assess data state, choose the right rollback or roll-forward option, preserve valid transactions, and restore service within approved targets. A strong rehearsal clarifies the point of no return, stop conditions, fallback options, and required evidence.

## Why Application Rollbacks Can Corrupt Data

Rolling back code usually means reverting artifacts or configurations to a prior release. Rolling back data is harder because migrations may have altered structure, values, relationships, or semantics.

For example, version 1 stores order status as numeric codes. Version 2 switches to string states, introduces new states absent from the old model, and starts writing those values. Simply redeploying version 1 risks:

- Old code failing on unrecognized new values.
- Old queries or indexes no longer fitting the schema.
- New constraints rejecting writes from old code.
- Backfilled data failing to convert cleanly backward.
- In-flight transactions writing simultaneously to two structures.
- Old consumers reading incompatible message schemas.
- External operations already dispatched that cannot be undone via database changes.

Therefore, never assume "redeploying the old image completes rollback." Determine exactly which schema and data states previous application versions remain compatible with.

### Distinguishing Rollback and Recovery Options

| Option | Purpose | When suitable | Main limitations |
|---|---|---|---|
| Application rollback | Revert code/config to prior release | Schema and data stay compatible with old code | Does not automatically undo data migrations |
| Feature disable | Turn off new behavior via feature flag or routing | Fault is isolated behind a feature toggle | Code and schema changes may persist |
| Reverse migration | Convert schema/data back to prior model | Complete, tested reverse mapping exists | May lose data if transformations are lossy |
| Roll-forward | Fix fault via new release/migration | New values already written or migration is hard to reverse | Requires careful timing and compatibility |
| Point-in-time recovery (PITR) | Restore database to an earlier timestamp | Reverting past fault with acceptable data impact | Transactions after point may be lost without replay/reconciliation |
| Restore to isolated environment | Build a separate restored copy to inspect/extract | Need to preserve current DB for investigation or extraction | Requires cutover and reconciliation plan |
| Compensation | Issue offsetting transactions for committed side effects | External side effects cannot be deleted/rolled back | Not all side effects have exact inverses |

Options can be combined—for example, toggling off a feature flag, rolling back the application, then rolling forward a data-repair migration. Choices must reflect real data state and preservation rules.

## Mapping Compatibility Between Application Versions and Data

Before rehearsing, build a matrix showing which code versions work with which schema/data contracts.

| Application | Old schema | Expanded schema | Contracted new schema |
|---|---|---|---|
| v1 | Supported | Only while migration keeps backward compatibility | Do not assume compatible |
| v2 | Only if reading old schema is supported | Supported during transition | Supported once contract completes |
| v3 | Design-dependent | Supported per contract | Supported |

Never mark "compatible" without checking read paths, write paths, constraints, defaults, enum/value ranges, and message schemas. Include background workers, scheduled jobs, analytics consumers, admin tools, and any other service touching the database.

### Expand-Contract Migrations

A common risk-reduction pattern splits migrations into compatible phases:

1. **Expand:** add new structures without breaking old code—such as nullable columns or new tables.
2. **Deploy compatible code:** new code reads/writes both old and new structures during transition.
3. **Backfill:** convert historical data in batches with checkpoints, rate limits, and resume support.
4. **Verify:** compare counts, values, checksums, or business invariants between both structures.
5. **Switch reads/writes:** shift traffic to the new structure once coverage meets criteria.
6. **Observe:** watch errors, drift, and consumers still touching legacy structures.
7. **Contract:** drop legacy columns/APIs only after the rollback window closes and zero legacy consumers remain.

The expand phase preserves the ability to run old code for a period. Contracting usually marks the point where direct rollback shrinks or disappears. Never combine expand and contract into one unstoppable migration if safe rollback is needed.

### Backward-Compatible vs. Forward-Compatible

- **Backward-compatible change:** new code works with old data/schemas.
- **Forward-compatible change:** old code continues working with new data/schemas within defined bounds.

Application rollbacks usually rely on forward compatibility of the new schema with old code. If old code cannot parse new values or fields, preserve compatibility via adapters, views, dual-writes, or feature flags; otherwise app rollback is unsafe.

## Classifying Data Changes by Reversibility

Not all migrations carry equal risk. Classify them before designing rollback steps.

| Change type | Examples | Reversibility | What to verify |
|---|---|---|---|
| Additive | Adding nullable columns, tables, or indexes | Usually high | Old code ignores new fields; migration avoids prolonged table locks |
| Derived/backfill | Populating new values from legacy data | Mapping-dependent | Can regenerate from source and verify completeness |
| Rename | Renaming columns or topics | Low if direct | Use compatibility layers or expand-contract |
| Type conversion | Integer to enum/string, timezone shifts | Potentially lossy | Complete mapping, invalid values, precision |
| Destructive | Dropping columns/tables, deleting old fields | Low | Backups, retention, rollback window expired |
| Semantic change | Altering balance math, states, or ownership | Often very low | Business invariants, audit trails, reconciliation |
| External side effects | Payments, emails, webhooks, shipments | Not directly reversible | Idempotency, compensation, reconciliation |

For irreversible migrations, prefer preserving source data or audit history for recalculation. Once source data is purged without a valid copy, reverting code cannot restore it.

### Defining the Point of No Return

Release records must specify:

- Which migrations can run backward.
- Which migrations are roll-forward only.
- When old code loses compatibility.
- When legacy structures are dropped.
- When new data stops fitting the legacy model.
- When external side effects fire.
- Who holds authority to cross the rollback boundary.

A rollback boundary may be an event rather than a clock time—such as removing legacy consumers and dropping the old column. Beyond that boundary, responses switch to roll-forward or recovery with reconciliation.

## Preparing Data and Environments for Rehearsal

Rehearsals must mirror production closely enough to test migrations and rollbacks while controlling data exposure and blast radius. Never use real customer data in test environments without proper justification, authorization, and safeguards.

### Preparing Datasets

Datasets should represent:

- Production-like record counts and sizes.
- Common and rare value distributions.
- Null, legacy, malformed, or inconsistent rows.
- Foreign key relationships and linked records.
- Concurrent records written during migration.
- Simultaneous transactions and retries.
- Fields carrying financial, state, or audit significance.
- Records under retention or legal holds if relevant.

Anonymize or synthesize data per policy. Preserve distributions and edge cases needed for testing without copying unnecessary sensitive information.

### Preparing Environments

- Database, replica, queue, and application topology close to production.
- Matching engine versions, extensions, collations, timezones, and configs.
- Capacity sufficient for backfills and restores.
- Monitoring for locks, replication lag, query latency, disk, and connections.
- Pipelines/release artifacts with exact digests.
- Controllable feature flags and routing.
- Verified backups/restores or PITR.
- Designated incident/bridge channels, operators, and approvers.

If the environment cannot replicate a production property, record limitations and supplemental evidence. Never treat staging as absolute proof when datasets, topology, or traffic diverge substantially.

### Capturing Baselines and Verifying Recovery Points

Before migrating, record:

- Schema versions and migration history.
- Row counts, key ranges, and core invariants.
- Per-partition checksums/aggregates where useful.
- SLIs, query latencies, replication lag, and queue backlogs.
- Backup IDs, recovery points, and completion times.
- Latest restore test and integrity results.
- Artifact digests and configuration revisions.

Successful backup jobs do not prove restore capability. Before relying on snapshots for rollback, verify restores into an isolated environment work, data reads cleanly, and the app passes integrity checks.

## Practice Scenario: Changing the Order State Model

Suppose `orders-api` v1 stores order state in a numeric `status_code` column. Version v2 transitions to string `order_state`, adds `AWAITING_PAYMENT` and `PAYMENT_REVIEW`, and adjusts state-transition rules. A migration backfills existing rows into the new column.

The rehearsal aims to prove the team can halt v2 and restore service if post-cutover bugs emerge in state-transition rules, without losing orders or transactions created during the trial.

### Initial State

| Component | v1 |
|---|---|
| Application | orders-api v1 |
| Schema | orders.status_code |
| State values | 0, 1, 2, 3 |
| Write path | Writes status_code |
| Read path | Reads status_code |
| Consumers | Workers and reporting read status_code |

### Compatible Migration Design

| Phase | Schema | Application | Objective |
|---|---|---|---|
| T0 | status_code only | v1 | Baseline |
| T1 - Expand | Add nullable order_state | v1 | Old code keeps running |
| T2 | Both columns present | v2 compatible | Dual-write per defined rules |
| T3 - Backfill | Populate order_state for legacy rows | v2 | Batch data conversion |
| T4 - Verify | Valid mapping across both columns | v2 | Check coverage and invariants |
| T5 - Read switch | v2 reads order_state while keeping required compatibility | v2 | Observe new behavior |
| T6 - Contract | Drop status_code post-rollback window | v2/v3 | Execute only once zero legacy consumers remain |

Once v2 writes `AWAITING_PAYMENT` or `PAYMENT_REVIEW` which v1 cannot express, rolling back the app to v1 is unsafe without mapping or compatibility layers. During rehearsal, deliberately generate records with these new values to test this exact condition.

### Hypotheses to Verify

1. Expand migration causes zero disruption to v1.
2. Backfill resumes cleanly after interruption without corrupting data.
3. Both columns maintain invariants during dual-write.
4. If v2 fails pre-contract, app rollback to v1 or feature toggle works per runbook.
5. Once new unmappable states exist, the system preserves data and rolls forward/compensates safely.
6. Queues and background workers avoid duplicating or dropping orders.
7. Operations receives alerts and executes rollback decisions per authority.

## Designing the Rollback Plan Before Rehearsal

Rollback plans must state triggers, execution order, impacted data, decision authorities, and post-rollback verification.

### Trigger Conditions

Examples:

- API error rates breach approved thresholds in observation windows.
- Business transactions fail or order states corrupt.
- Unmappable record ratios exceed thresholds.
- Dual data structures diverge on invariants.
- Replication lag or lock durations breach limits.
- Queue backlogs climb steadily or consumers fail.
- Duplicate/lost transactions appear.
- Security/data integrity issues arise.
- Canary misses SLOs after observation.

Thresholds must reflect SLOs, baselines, and service business tolerance. Never copy illustrative numbers into blanket policies.

### Decision Sequence

1. Halt rollout expansion and close feature flags if safe.
2. Hold or shift traffic back to stable versions per routing plan.
3. Pause workers/consumers risking writes under broken schemas if needed.
4. Determine which migration checkpoint completed and what data changed.
5. Choose application rollback, reverse migration, roll-forward, restore/PITR, or compensation.
6. Approve decision via incident/change authority.
7. Execute steps in controlled order.
8. Verify data integrity and business flows.
9. Reopen traffic/workers incrementally.
10. Monitor post-rollback and archive evidence.

Never halt database writers or queue consumers abruptly. Before pausing, inspect in-flight messages, open transactions, and resume/replay mechanisms.

### Selecting Options by Migration State

| Migration state | Options typically considered | Prerequisites |
|---|---|---|
| Migration not started | Application rollback | Old schema untouched |
| Expanded, not backfilled | Roll back app or retain expanded schema | Old code compatible with expanded schema |
| Partially backfilled | Pause/resume or reverse converted subset | Reliable checkpoints and mappings |
| Backfilled, no writes in new format | Roll back app if schema compatible | Verify mappings and consumer compatibility |
| New values already written | Compatibility mapping or roll-forward | Never drop new states |
| Contracted/dropped old structures | Roll-forward or restore/rebuild with reconciliation | Never assume reverse migration works |
| External side effects fired | Compensation and reconciliation | Idempotency and audit references |

This table guides decisions without replacing migration-specific analysis. Even "backfill complete" carries vastly different risks depending on whether new writes landed.

## Rehearsing Rollback Scenarios

Do not rehearse only the happy path. Inject faults at distinct checkpoints to verify runbooks match real data states.

### Drill A: Failure Immediately After Expand

1. Add the new column without backfilling.
2. Deploy compatible v2.
3. Trigger a smoke test failure.
4. Halt rollout and roll back the application.
5. Confirm v1 reads/writes normally against the expanded schema.
6. Confirm migration left zero unintended side effects.

Expected outcome: v1 works, the new column stays safely in place, and no reverse migration is needed.

### Drill B: Failure Mid-Backfill

1. Run checkpointed batch backfill.
2. Stop the worker between batches or simulate a crash.
3. Verify checkpoints and processed record counts.
4. Restart the job idempotently.
5. Compare row counts, null counts, mappings, and business invariants.
6. Check query latencies, locks, and replication lag.

Expected outcome: job resumes without skipping or double-converting rows; if halted permanently, data stays understandable and manageable.

### Drill C: Failure After v2 Writes New States

1. Enable feature for a test cohort.
2. Create orders entering `AWAITING_PAYMENT` and `PAYMENT_REVIEW`.
3. Inject a defect causing v2 to mishandle a business transition.
4. Halt rollout and assess running v1.
5. Check whether mapping new states back to old states preserves meaning.
6. If exact mapping fails, refuse forcing data into legacy codes; apply compatibility/roll-forward or compensation.
7. Verify transactions and audit trails.

Expected outcome: team recognizes app rollback does not equal data rollback and chooses a path preserving business state.

### Drill D: Restore/PITR

1. Capture a backup/recovery point pre-change.
2. Run migration and generate test transactions after the recovery point.
3. Restore to a separate instance at the chosen timestamp.
4. Diff before/after datasets to identify transactions lost under direct cutover.
5. Run controlled reconciliation or replay in the rehearsal environment.
6. Measure restore duration and verify integrity.

Expected outcome: team understands real RPO, restore duration, and reconciliation effort. Never replace the live production DB with a restored instance just to finish a drill.

## Data Integrity and Reconciliation Post-Rollback

Rollback succeeds only when data and business state reach an acceptable condition. Checking service health while ignoring data integrity leaves silent critical faults behind.

### Invariants to Verify

- Order counts and related record counts.
- No missing or duplicated primary/business keys.
- Valid foreign keys and aggregate relationships.
- Order statuses within permitted value sets.
- Balanced monetary totals, taxes, balances, and ledgers.
- Event ordering and versions never regress improperly.
- Zero lost messages or excess processing beyond delivery semantics.
- Consistent outbox/inbox and idempotency keys.
- Audit trails explaining all state changes.
- Read models/search indexes/caches rebuildable or synced.

Tailor checks to domains: financial systems reconcile totals and ledgers; content systems check revisions and links; event systems check offsets, sequences, and deduplication.

### Reconciliation

Reconciliation compares data sources and business effects to surface discrepancies:

- Compare counts and aggregates by partition/time window.
- Diff key sets across legacy and new structures.
- Validate status mappings.
- Reconcile event stores with read models.
- Reconcile internal transactions with payment/shipping providers.
- Identify records needing replay, repair, or manual review.

Never overwrite mismatched records automatically without knowing which source holds authority. Generate exception reports, classify, and resolve via owners.

### Handling Messages and Side Effects

If consumers processed messages mid-migration:

- Identify acked, in-flight, retrying, or DLQ messages.
- Use idempotency keys or deduplication to prevent repeats.
- Replay controllably by offset/partition or event ID.
- Inspect outbound external side effects.
- Apply compensation where business policy allows.
- Log correlation IDs and audit trails.

Never replay entire queues before verifying consumer idempotency. One replay can fire duplicate payments, emails, or shipments.

## Backups, PITR, and Restore Limits

Restores are vital recovery tools yet risk dropping writes newer than the recovery point. Before choosing PITR, assess:

- Exact recovery point vs. fault start time.
- Approved RPO.
- Valid transactions committed after the recovery point.
- Whether other services share the database.
- How replication and downstream consumers resynchronize.
- Whether restoring to an isolated instance allows extracting newer data.
- Whether cutover fits inside RTO.
- Availability of encryption keys, credentials, and access.

### Restoring to an Isolated Environment First

A safer sequence in many cases:

1. Preserve the current database for investigation and data retention.
2. Restore backup/PITR to an isolated instance.
3. Run integrity checks and application validation.
4. Extract transactions created after the recovery point.
5. Reconcile or replay valid records per plan.
6. Review impact and cutover plan.
7. Cut over only with authority approval and stop conditions.

Never overwrite a production database before evaluating live write traffic, shared dependencies, and post-recovery-point transactions.

## Stop Conditions and Blast-Radius Protection

Rehearsals require crisp guardrails:

- Use only approved environments, datasets, and targets.
- Never touch live customer production data without explicit approval.
- Cap cohorts, traffic, batch sizes, and durations.
- Run no concurrent migrations or changes on the same failure domain.
- Assign operators, observers, incident contacts, and abort authority.
- Verify backups/recovery points beforehand if required by the drill.
- Maintain kill switches for rollouts, workers, and fault injection.
- Monitor SLIs, locks, replication lag, queues, disk, and data invariants.
- Halt on data loss/duplicates, broken mappings, or guardrail breaches.
- Halt if telemetry drops or migration state becomes indeterminate.

If a drill triggers a live incident, abort immediately, switch to incident response, and protect users/data. Never push forward just to gather extra drill data.

## End-to-End Rehearsal Workflow

~~~mermaid
flowchart TD
    A[Select migration and rollback boundary] --> B[Define hypotheses and success criteria]
    B --> C[Prepare dataset, backups, and baseline]
    C --> D[Review scope, owners, approvals, and guardrails]
    D --> E[Expand schema]
    E --> F[Deploy compatible application]
    F --> G[Run batched, checkpointed backfill]
    G --> H[Verify mapping and invariants]
    H --> I[Switch reads/writes or open cohort]
    I --> J{Fault or stop trigger?}
    J -- No --> K[Observe and complete rehearsal]
    J -- Yes --> L[Freeze rollout and determine migration state]
    L --> M{Rollback boundary crossed?}
    M -- No --> N[App rollback / proven reverse migration]
    M -- Yes --> O[Roll-forward / compatibility / restore and reconcile]
    N --> P[Validate data and business flows]
    O --> P
    P --> Q{Integrity and SLIs pass?}
    Q -- No --> R[Keep traffic bounded; incident and recovery]
    Q -- Yes --> S[Controlled resume and save evidence]
    R --> T[Review and action items]
    S --> T
~~~

### Before the Rehearsal

1. Pick a representative migration with genuine data risk.
2. Write hypotheses and define the rollback boundary.
3. List every application, worker, job, and consumer touching the data.
4. Build a code/schema/message compatibility matrix.
5. Define app rollback, reverse migration, roll-forward, and restore paths.
6. Prepare representative datasets and baselines/invariants.
7. Validate backups/PITR with an appropriate restore test.
8. Confirm owners, operators, observers, approvers, and abort authority.
9. Define guardrails, stop conditions, and communications.
10. Verify feature flags, routing, and kill switches.

### During the Rehearsal

1. Record migration version, artifact digests, and start timestamp.
2. Run expand migration and verify old code continues operating.
3. Deploy compatible version via canary.
4. Run batched backfill, save checkpoints, and watch impact.
5. Generate test transactions mid-migration to verify concurrency.
6. Inject faults at chosen checkpoints.
7. Halt rollout, capture migration state, and scope altered data.
8. Select recovery path per rollback boundary and authority.
9. Execute rollback/recovery per runbook.
10. Verify data integrity, queues, side effects, SLIs, and business flows.

### After the Rehearsal

1. Confirm final state and clean up test environments.
2. Compare baselines, post-migration data, and reconciliation results.
3. Record actual RTO/RPO where restores ran.
4. Document points of no return and pre-production prerequisites.
5. Update migration guides, rollback runbooks, and compatibility matrices.
6. File actions with owners, deadlines, and verification evidence.
7. Review outcomes with service owners, DBAs/data owners, SRE, and operations.

## Rollback Rehearsal Record Template

~~~yaml
rollback_rehearsal:
  id: RBR-ORDERS-2026-012
  service_id: svc-orders-prod
  release_id: orders-api-2.8.0
  change_id: CHG-2026-118
  environment: staging
  scenario: order_state_schema_migration
  hypothesis: >
    If v2 fails after new order states are written but before the
    legacy column is contracted, the team can stop rollout and
    restore service without losing or duplicating valid orders.
  versions:
    application_before: orders-api-1.9.4
    application_candidate: orders-api-2.8.0
    schema_before: 41
    schema_after_expand: 42
  migration:
    strategy: expand_contract
    checkpoint: backfill_complete
    rollback_boundary: legacy_column_drop
    reverse_migration_tested: false
  data_safety:
    baseline_record_count: 1200000
    expected_new_state_values:
      - AWAITING_PAYMENT
      - PAYMENT_REVIEW
    invariants:
      - no_duplicate_order_id
      - valid_state_mapping
      - ledger_totals_match
      - queue_events_reconciled
  fault:
    injected_at: after_new_state_write
    description: v2 business transition returns invalid state
  guardrails:
    max_error_rate: approved_service_threshold
    max_replication_lag_seconds: approved_platform_threshold
    abort_on:
      - data_integrity_failure
      - duplicate_or_lost_order
      - unknown_migration_state
      - observer_or_telemetry_unavailable
  decision:
    selected_strategy: compatibility_then_roll_forward
    authority: production-change-authority
    decision_record: DEC-ORDERS-ROLLBACK-012
  result:
    status: planned
    application_restored: null
    data_integrity: pending
    reconciliation: pending
  evidence:
    - EVD-ORDERS-MIGRATION-BASELINE
    - EVD-ORDERS-ROLLBACK-TIMELINE
    - EVD-ORDERS-DATA-RECONCILIATION
  owners:
    service_owner: orders-service-owner
    database_owner: orders-database-owner
    operator: sre-oncall
    observer: reliability-engineer
    abort_authority: incident-commander
~~~

This structure is illustrative, not a tool-specific schema. Thresholds must come from approved SLO/platform policies. Update results only after the rehearsal runs; never interpret `planned` as passed.

## Criteria for Evaluating Rehearsal Results

| Group | Pass when | Fail or inconclusive when |
|---|---|---|
| Application | Version reverts to chosen state and health checks pass | Old code incompatible or rollout cannot stop |
| Schema | Compatibility/reverse/forward path matches plan | Constraints, queries, or consumers fail |
| Data | Invariants and reconciliation pass | Data lost, duplicated, or semantically corrupted |
| Queue/events | Messages preserved, replayed, or processed per semantics | Duplicate side effects or lost events |
| Recovery | RTO/RPO within targets and integrity passes | Slow restore or unsuitable recovery point |
| Monitoring | Alerts detect, route, and acknowledge properly | Missing detection or state cannot be determined |
| Operations | On-call executes runbooks and escalations cleanly | Relies on specific individuals outside support model |
| Governance | Decisions, approvals, timelines, and owners complete | Decision authority or accountability unclear |

**Pass** applies only when mandatory criteria pass with sufficient evidence. **Fail** applies when experiments prove the plan falls short. **Inconclusive** applies when telemetry is missing, datasets are unrepresentative, or faults fail to trigger properly. Never convert inconclusive to pass just to check off lists.

## Acting on Outcomes: What When Rollback Is Infeasible?

Some data changes cannot reverse cleanly. Runbooks must predefine alternatives:

- Toggle features off or restrict cohorts to stop generating new-format data.
- Retain expanded schemas and deploy compatibility releases.
- Roll forward via bugfix migrations with checkpoints and validation.
- Use mapping/adapters so old code temporarily reads new data.
- Rebuild derived data from source event/audit streams where available.
- Restore to an isolated instance, then reconcile retained transactions.
- Run business compensation for side effects per policy.
- Switch to degraded mode if protecting data outweighs immediate feature recovery.

Never coerce new states into legacy codes if mapping loses meaning. `PAYMENT_REVIEW` is not equivalent to `PENDING`; collapsing them corrupts payment decisions and audits. Where lossless mapping is impossible, keep the new state and patch code forward.

## Evidence Required for Operational Readiness Reviews

Reviewers should confirm:

- Migration plans classify additive, backfill, type conversion, semantic, and destructive changes.
- Compatibility matrices cover applications, schemas, messages, and consumers.
- Rollback boundaries/points of no return are identified and explained.
- Expand-contract plans preserve old-code compatibility across the rollback window.
- Backfills include checkpoints, idempotency, throttling, and resume capability.
- Rehearsal datasets reflect production volumes, edge cases, and concurrent writes.
- Baselines, invariants, backups/recovery points, and restore evidence are archived.
- App rollback, reverse migration, roll-forward, restore/PITR, and compensation plans exist.
- Rollback rehearsals ran at representative checkpoints, including after writing new values.
- Data reconciliation and business-level validations produced results.
- Queues, events, outbox/inbox, and external side effects have preservation plans.
- Stop conditions, guardrails, kill switches, and authority are clear.
- Actual RTO/RPO measured and compared against targets.
- Runbooks specify sequence, migration state, owners, and resume criteria.
- Evidence includes source, timestamps, versions, scope, and verifiers.
- Open risks/actions have owners, due dates, expiry, and verification.
- Operations/on-call can execute or coordinate drills under the support model.

If old-code compatibility with new data is unknown, post-recovery-point transactions lack preservation plans, or post-rollback integrity cannot be verified, production migration readiness is unproven. The ORR must document blockers, impact scope, and required pre-go-live verification.

## Maintaining Rollback Readiness Post-Go-Live

The service owner holds accountability for business impact and readiness decisions; application owners maintain cross-release compatibility; database/data owners manage migrations, invariants, and recovery; SRE/operations maintain runbooks, monitoring, and incident coordination; platform/backup owners assure recovery mechanisms; release/change authority approves rollouts and rollbacks; Incident Commanders coordinate whenever drills or incidents exceed scope.

Whenever schemas, data models, event contracts, background workers, or consumers change, update compatibility matrices and rollback boundaries. Re-rehearse when migration strategies shift, old columns drop, data scales up, or backup/restore topologies change. Retain the latest rehearsal evidence, track open actions, and never assume old rehearsals cover new releases.

Rehearsing version rollbacks with data changes teaches teams which states stay reversible, which data requires preservation, and when to roll forward or restore with reconciliation. When compatibility, rollback boundaries, data invariants, recovery paths, and decision rights are proven before production, organizations can handle release failures while safeguarding data correctness and service operability.
