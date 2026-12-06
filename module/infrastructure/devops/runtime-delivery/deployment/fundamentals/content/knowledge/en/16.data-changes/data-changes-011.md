# Conditions for Rolling Back an Application Version After Data Has Changed

Once a new application version has received traffic and written data, reverting to the old version is no longer as simple as swapping images or shifting traffic. New data may use schemas, value formats, or business rules that old code does not understand. A migration may have dropped columns, transformed values, or emitted events that old consumers cannot process. Consequently, an application rollback is safe only when the target version remains compatible with current data state or a verified data recovery process exists.

**Application version recovery** returns workloads to an earlier version or a chosen bug-fix release. **Data recovery** restores data to a usable state aligned with recovery objectives. These two activities are related yet distinct. You can roll back code without rolling back the database; conversely, you may need to repair data or roll forward instead of reverting the database to an old snapshot.

## 1. Why Do Data Changes Complicate Rollbacks?

Before deployment, the old version and current schema are normally compatible. After the new version runs, one or more changes may occur:

- New code populates additional columns or tables unknown to old code.
- New code stops updating legacy fields, leaving old versions reading stale values.
- Migrations transform or delete data in ways that cannot be reversed losslessly.
- Producers emit new messages, events, or enum values into shared queues.
- Caches, search indexes, or file exports get written in new formats.
- Background tasks already executed side effects like sending emails, generating invoices, or processing payments.
- Both versions write data concurrently during rolling updates under differing rules.

In these cases, bringing back the old binary can cause read errors, overwrite new information, or trigger duplicate side effects. A rollback succeeds only when code, data, dependencies, and business behavior all reach an acceptable state.

## 2. Distinguishing Code Rollback, Schema Rollback, and Data Rollback

These three concepts are often conflated despite having different scopes:

| Activity | What Changes? | Example | Risks to Evaluate |
|---|---|---|---|
| Code rollback | Application artifact or version | Redeploy `orders-api:2.4.1` | Can old code read current data and work with dependencies? |
| Schema rollback | Database structure or contract | Drop new column, restore old column name | Will post-migration data be lost? Do consumers still use the new schema? |
| Data rollback | Record values or storage state | Restore snapshot or run down migration | Will valid updates created after the backup timestamp be lost? |

In many releases, the safe choice is rolling back code while preserving the expanded schema. If the new schema remains compatible with old code, reversing the migration is unnecessary. Conversely, if a migration broke compatibility, rolling back code may be infeasible until data is recovered or old code is adapted.

## 3. Core Conditions for a Safe Application Rollback

Before reverting to an old version, verify these conditions:

1. **Compatible schema:** the old version can run against the current schema; required columns, tables, indexes, and constraints still exist.
2. **Compatible data:** new values do not violate old code assumptions on types, value domains, nullability, units, or statuses.
3. **Compatible write paths:** data written by the new version remains understandable by the old version and will not be erroneously overwritten.
4. **Compatible dependencies:** message formats, cache serialization, external APIs, file formats, and protocols remain suitable.
5. **In-flight tasks handled safely:** requests, transactions, jobs, and messages are drained, checkpointed, or handled idempotently.
6. **Side effects assessed:** already-triggered transactions or notifications have reconciliation/compensation paths if needed.
7. **Artifacts and configs available:** old versions, config revisions, and matching secret references remain deployable.
8. **Clear scope and authority:** know which instances/tenants updated, who authorizes rollback, and what criteria trigger action.

If a critical condition is missing, never assume rollback is safe solely because the old artifact sits in the registry. Assess roll-forward, repair migrations, or dedicated data recovery.

## 4. Compatibility Matrix Across Versions and Data

Before rolling out, build a matrix for coexisting versions. Evaluate both reads and writes—not just startup readiness.

| Application | Old Schema | Expanded Schema | Migrated Data |
|---|---|---|---|
| Old version | Verified working | Safe only if new schema preserves old structures and compatible semantics | Safe only if new data still satisfies old code assumptions |
| New compatible version | Can read legacy data via fallback | Expected transition state | Reads/writes new structure per tested rules |
| New post-contract version | No longer supported | May no longer support old structures | Supports new schema only |

This matrix defines the rollback window. Once a contract migration removes old structures or new data cannot be represented in the old form, the old version ceases to be a direct rollback target. Contract timing must be separated from the initial code release and executed only after revert needs end.

## 5. Expand-and-Contract Preserves the Way Back

The expand-and-contract pattern preserves compatibility across multiple releases:

1. **Expand:** add new columns/tables without dropping old structures.
2. **Deploy compatibility version:** release code understanding both old and new data formats.
3. **Backfill:** convert legacy data in batches with checkpoints and concurrent-update protection.
4. **Switch:** gradually shift read and write paths to the new structure.
5. **Observe:** verify data, consumers, metrics, and the rollback window.
6. **Contract:** remove old structures in a separate release when no consumers or versions need them.

```mermaid
flowchart TD
    A[Old schema and old app] --> B[Expand new schema]
    B --> C[Deploy compatible code]
    C --> D[Backfill and reconcile]
    D --> E[Switch reads/writes to new]
    E --> F[Monitor rollback window]
    F --> G{Rollback to old app still needed?}
    G -->|Yes| H[Keep old schema and compatible writes]
    H --> F
    G -->|No| I[Contract old schema]
```

Crucially, preserve both old structures and old data maintenance throughout the rollback window. Retaining the old column while failing to update it still breaks rollbacks: old code starts up yet reads stale legacy data.

## 6. Verifying Write Paths Before Permitting Rollback

Write paths often determine whether an old version can resume operating. If new code writes only `first_name` and `last_name` while old code reads only `full_name`, redeploying old code displays stale names or blanks.

During the rollback window, you may need to:

- Keep maintaining legacy fields in formats old code understands.
- Designate a single source of truth per field to avoid mutual overwrites.
- Use transactions when updated fields reside within the same database and transaction boundary.
- Use version columns or optimistic locking to detect concurrent updates.
- Attach idempotency keys to requests or jobs that might retry.
- Track fallback counts, dual-write failures, and out-of-sync record counts.
- Run reconciliation to detect discrepancies before switching versions.

Dual-write does not guarantee consistency automatically. If a write succeeds on the new source yet fails on the old source, know how to detect and repair it. Across databases and message brokers, transactional outbox or CDC ties events to committed changes.

## 7. Which Migrations Are Reversible?

Not every migration has a safe reverse migration. Migrations fall into groups:

- **Additive migrations:** adding nullable columns, tables, or indexes compatibly. Usually safe to leave in place during code rollback.
- **Metadata/constraint migrations:** adding or modifying constraints, indexes, defaults. Reversibility depends on existing data and writer impact.
- **Transform migrations:** converting values, splitting/merging fields, or changing encodings. Can lose information if transformations are not one-to-one.
- **Destructive migrations:** dropping columns, tables, records, or partitions. Cannot be restored accurately without copies or sufficient logs.
- **Semantic migrations:** altering status meanings, units, or business rules. May lack an equivalent inverse mapping.

For example, converting amounts from dollars to cents can reverse by multiplication/division if original data had no rounding loss. Converting floats to integers by truncating decimals loses information permanently and cannot be reversed accurately by a down migration alone.

Before running any migration, document its category, re-runnability, reversibility, and how long source data must be kept. For destructive migrations, schedule them separately after the rollback window or prepare concrete restore/roll-forward workflows.

## 8. Backups, Point-in-Time Recovery, and Restore Limits

Backups or snapshots assist data recovery, yet restoring to an earlier timestamp discards valid updates written afterward. With point-in-time recovery (PITR), teams can recover to a specific timestamp, yet must still reconcile transactions occurring after that mark.

Before high-risk data rollouts, verify:

- Backups cover the exact databases, tables, volumes, or objects needing recovery.
- Backup timestamps and retention satisfy RPO requirements.
- Actual restore duration satisfies RTO.
- Snapshots or backups are transactionally consistent and readable/restorable.
- Permissions, encryption keys, and backup access workflows remain available.
- Restores have been tested in an isolated environment with business invariant checks.
- Procedures exist for handling data created after the backup timestamp.

Never overwrite production with a restore as a knee-jerk reaction when a new release bugs out. First scope the affected data, determine whether the bug sits in code or data, and evaluate whether a roll-forward can fix it. Full restores risk losing valid user transactions and creating drift against external systems.

## 9. Distinguishing Rollback, Roll-Forward, and Compensation

Once data has changed, three recovery options are common:

| Path | Approach | When Appropriate |
|---|---|---|
| Code rollback | Redeploy previous app version while keeping current data | Old version is compatible with current schema, data, and dependencies |
| Roll-forward | Keep new schema/data and deploy a subsequent fix | Data cannot safely reverse or new schema is already in use |
| Compensation | Execute business actions offsetting prior side effects | Payments, notifications, transactions, or external changes already fired |

Options can combine. For example, roll back code to the old version while retaining the expanded schema; then run a compensation job for mischarged transactions. Or keep new code and deploy a roll-forward fix if old code cannot read new data.

Compensation does not erase history as if nothing happened. It creates a new action restoring acceptable business state, such as issuing refunds or corrective notices. Preserve audit trails linking compensating actions to original transactions.

## 10. Criteria for Deciding Between Rollback and Roll-Forward

Decisions should rest on data state and actual recoverability—not merely whether the new release has bugs.

**Prefer code rollback when:**

- The old version runs cleanly against current schema and data.
- New data does not violate old code assumptions.
- New writers kept maintaining legacy fields or messages during the rollback window.
- No destructive migrations or uncompensated side effects occurred.
- Old artifacts, configs, and dependencies remain available.

**Consider roll-forward or dedicated data recovery when:**

- The old schema was dropped or altered incompatibly.
- New data contains states old code cannot interpret.
- Migrations lost information or altered business semantics.
- New events/messages were published that old consumers cannot process.
- Restoring snapshots would lose more valid updates than the bug's scope.
- External side effects already fired and require compensation.

When data state is unclear, first pause rollout expansion, preserve logs/audits, identify active writers, and measure impact scope. Never execute reverse migrations or bulk restores without knowing their effects.

## 11. Sequence for Rolling Back Code After New Data Was Written

Once confirming the old version is compatible, follow a sequence such as:

1. **Stop the rollout:** stop launching new instances or shifting more traffic to the faulty version.
2. **Capture state:** log artifact/config revisions, schema versions, timestamps, and updated instance scope.
3. **Inspect data:** check how far migrations, backfills, dual-writes, and new messages progressed.
4. **Pause unsafe writers:** pause jobs or features generating incompatible data if needed.
5. **Drain new workloads:** stop sending new requests/messages to retiring instances and drain in-flight work cleanly.
6. **Deploy the old version:** use verified artifacts, compatible configs, and matching secret references.
7. **Keep transition schemas:** do not drop new structures or run reverse migrations unless necessary.
8. **Verify runtime:** readiness, error rates, latency, dependencies, and capacity pass.
9. **Verify business/data:** run safe read/write checks; reconcile high-risk records or events.
10. **Monitor and document:** record decisions, outcomes, open items, and criteria for the next release.

If rollback requires modifying data, execute that under a dedicated plan with backups, checkpoints, and verification criteria. Do not couple code rollback with database restore unless both actions must happen together.

## 12. Handling Messages, Caches, and Background Tasks in Rollbacks

Databases are not the only state stores. While the new version ran, data may reside in queues, caches, search indexes, files, or job schedulers.

- **Queues/messages:** check which new event versions were emitted, remaining old backlog, whether old consumers can parse them, and whether adapters or replays are needed.
- **Background jobs:** pause schedules producing new-format data if jobs are incompatible; preserve execution IDs/checkpoints to avoid duplicate runs on restart.
- **Caches:** can the old version read new serialization formats? If not, use separate namespaces or clear regenerable caches—never accidentally wipe durable data.
- **Search indexes:** keep the old index if alias switchback is needed; verify new data is synced or reindexable.
- **Object/file formats:** determine whether old code reads new files; otherwise, keep compatible readers or batch-convert files.
- **Sessions:** can sessions created by the new version be read by the old version? Support both formats or plan expiration/re-authentication.

For messages already consumed, rolling back code does not put messages back on queues. Replays require idempotency and tracking of already-triggered side effects to prevent duplicate processing.

## 13. External Side Effects Are Not Undone by Changing Versions

A new version may have sent emails, SMS, webhooks, payments, refunds, invoices, or partner updates. Those effects have left the application boundary.

Before rolling back, inventory:

- Which requests or transactions completed before stopping?
- Do operation IDs or idempotency keys identify executed actions?
- Do external systems expose status-query APIs or cancel/compensation endpoints?
- Are callbacks or webhooks currently in flight?
- Could retries by the old version trigger duplicate actions?
- Who approves and reconciles compensation?

For example, if the new version charged a customer successfully yet a timeout caused the client to retry, rolling back code neither refunds the charge nor stops duplicate attempts. Reconcile with the payment provider by idempotency key, verify actual transaction status, and compensate only if needed.

## 14. Example: Rolling Back an API After New Columns Received Data

Suppose version `3.1` adds `first_name` and `last_name`, while version `3.0` reads only `full_name`. During the rollback window, version `3.1` keeps updating `full_name` on every customer write.

When bugs appear in `3.1`, the team can:

1. Halt the rollout and disable relevant feature flags if doing so stops generating new data formats.
2. Verify `full_name` stayed updated with zero records populating only the two new columns.
3. Check whether workers, reports, or jobs write directly to the new fields.
4. Redeploy artifact `3.0` with compatible configs.
5. Verify `3.0` reads records created while `3.1` was active.
6. Run business checks and reconcile record counts, missing names, or mismatches.
7. Retain the two new columns and expand migration; never drop them during rollback.
8. Investigate the bug and prepare the next fix release.

Here, code rollback is safe because the old structure was maintained. If `3.1` had already stopped writing `full_name`, the team would need to restore compatible representation before bringing `3.0` back. If new data could not map back losslessly, roll-forward would be safer.

## 15. Example: Why Restoring a Database Can Lose Valid Data

Suppose a snapshot ran at 10:00. The new version ran from 10:05 to 10:30, creating 500 valid orders alongside a shipping fee miscalculation affecting one subset of orders. Restoring the entire database to 10:00 wipes out all valid post-snapshot orders—not just the miscalculated rows.

Options to evaluate:

- Pinpoint the exact subset of miscalculated orders and fix them via a conditional migration.
- Use audit logs or event logs to reconstruct valid post-snapshot changes if a restore is unavoidable.
- Run PITR into an isolated database, compare states, and selectively merge rows per business rules.
- Compensate affected external transactions.
- If selective recovery cannot proceed safely, coordinate with data owners on controlled recovery and log RPO loss.

Never restore a production snapshot just to make old code run if a narrower code or data fix exists. Restores carry broad blast radius and demand rehearsal, approval authority, and reconciliation plans.

## 16. Pre-Rollback Checklist

**Application and Data Compatibility**

- [ ] Target artifact/config revision to revert to is identified.
- [ ] Old version can read current schema and data.
- [ ] New write paths maintained data needed by the old version during the rollback window.
- [ ] No unhandled destructive migrations exist.
- [ ] API, event, cache, file, and session formats are compatible.

**State and Impact**

- [ ] Rollout is halted and updated instances/tenants are scoped accurately.
- [ ] Active writers, consumers, backlogs, jobs, and in-flight transactions are inventoried.
- [ ] External side effects and their actual statuses are identified.
- [ ] Appropriate idempotency, checkpoints, or compensation paths exist.

**Data Recovery**

- [ ] Determined whether code rollback requires schema/data rollback.
- [ ] Backups/PITR are verified and restore-tested if needed.
- [ ] Valid data created after backup timestamps is assessed.
- [ ] Roll-forward plan exists if data cannot be safely reversed.

**Post-Rollback Verification**

- [ ] Readiness, error rates, latency, and capacity pass.
- [ ] Safe business read/write checks pass.
- [ ] High-risk data, queues, and background tasks are reconciled.
- [ ] Decisions, approvers, evidence, and open items are recorded.

## 17. Common Mistakes

- **Equating code rollback with database rollback:** swapping images does not return data to its prior state.
- **Assuming old artifacts always work:** schemas or message formats may have already changed.
- **Keeping old columns while stopping updates to them:** old code reads the column yet sees stale data.
- **Running down migrations reflexively on rollback:** can delete new data or lose valid updates.
- **Restoring full snapshots without accounting for new transactions:** valid post-snapshot data disappears.
- **Ignoring queues and background jobs:** old consumers hit new messages or jobs replay side effects.
- **Skipping external side-effect inventories:** sent transactions, emails, or webhooks do not vanish on version change.
- **Overlooking low-frequency consumers:** batch jobs or partners may run hours or days later.
- **Failing to define a rollback window:** schemas contract while reverting is still possible.
- **Lacking roll-forward criteria:** teams struggle to roll back when current data works only with the new version.

Rolling back after data has changed must be decided on actual compatibility and recovery scope. Keep transition schemas long enough, verify both read and write paths, inventory messages and side effects, and choose code rollback, roll-forward, compensation, or restore based on evidence. When these conditions are prepared before rollout, teams can restore service without accidentally losing valid data or introducing further business drift.
