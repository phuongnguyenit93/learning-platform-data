# Distinguishing Application Rollback from Reversing Data Changes

When a release causes failures, operations teams often want to revert to the previous application version. That action restores running code and configuration, yet it does not automatically return modified data to its previous state. A new version may have populated added columns, changed formats, transitioned business states, emitted events, processed payments, or deleted records. Rolling back only the application may leave the old version unable to read new data or cause it to introduce further drift.

Therefore, release plans must clearly distinguish **application rollback** from **data rollback/data compensation**. Application rollback swaps the running software version. Reversing data changes attempts to restore or offset the affected data state. While the two may need coordination, they have different preconditions, risks, and verification steps.

In an Operational Readiness Review (ORR), the team must demonstrate a failure-handling plan for every change: whether code can roll back compatibly with data; which data was written or transformed; which operations are reversible; which require forward fixes, compensation, or restore; and who holds decision authority. The plan must protect business integrity and avoid double writes, lost transactions, or irrevocable external impacts.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, this lesson connects data change management with deployment, recovery, ownership, runbooks, and readiness decisions. The goal is to prevent teams from mistaking reverting an application binary for restoring prior data state.

## 1. Two Rollback Types Solve Two Different Problems

### Application Rollback

Application rollback moves a service from its current application version back to a previously running version. Actions may include:

- Redeploying a known-good container image or package.
- Shifting traffic from the new version back to the old version.
- Restoring runtime configuration or feature flags.
- Aborting a partial canary or blue/green rollout.
- Restarting workloads using the prior artifact.

Application rollback restores software behavior when new code, dependencies, or configs fail. It does not automatically undo database migrations, committed writes, emitted messages, sent emails, payment charges, or actions on external systems.

### Data Rollback

Data rollback returns altered data to a prior or defined safe state. Methods depend on the change type:

- Aborting an uncommitted transaction.
- Running a down migration if genuinely reversible without losing subsequent writes.
- Restoring a dataset from a snapshot or point-in-time recovery.
- Applying controlled reverse transformations using preserved old values or reliable mappings.
- Creating compensating transactions to offset completed business operations.
- Flagging or voiding bad records per business rules.

Data rollback can affect records created afterward, user updates, and downstream systems that already consumed events. Not every change can be safely reversed.

### Direct Comparison

| Aspect | Application Rollback | Data Rollback / Compensation |
|---|---|---|
| Target of change | Code, images, packages, configs, or traffic | Records, schemas, events, business states, or derived data |
| Objective | Restore prior software behavior | Restore or offset data state |
| Speed | Usually fast if old artifacts are ready | Can be prolonged due to analysis, reconciliation, and checks |
| Side effects | Possible backward-compatibility issues with newer data | Risk to valid transactions created after the change |
| Reversibility | Usually possible by redeploying old artifacts | Depends on data type and retained audit trail |
| Evidence | Versions, image digests, deploy records, health, SLIs | Backup points, transaction logs, data diffs, audits, reconciliation |
| Primary risk | Old code failing on new schemas or formats | Losing valid data, duplicating effects, breaking business history |
| Decision owner | Service/release owner per process | Data owner and business owner with incident commander |

## 2. Why Rolling Back Code Does Not Automatically Reverse Data

Applications and data follow separate lifecycles. Code can swap back to an earlier artifact while data has already been modified by users and other systems.

Examples:

- A new version adds `delivery_status` and begins populating new values. The old version ignores that column yet may continue running if the schema remains compatible.
- A migration changes `amount` from integer to decimal. Old code assuming integers can misread or fail.
- A job transitioned 50,000 orders to a new status. Rolling back the worker does not move those orders back.
- A payment event was dispatched to a provider. Redeploying the prior version does not refund captured charges.
- A consumer updated search indexes or caches. Rolling back the API does not restore those derived copies.
- Users created and edited records while the new version was active. Restoring the whole database to pre-deploy wipes out those valid changes.

Thus, before rolling back, determine whether the old version can safely read current data and which data needs separate remediation.

## 3. Classifying Changes Before Building a Rollback Plan

Not all changes share the same reversibility. Classify both schema changes and data-content mutations.

| Change Category | Examples | Handling When Errors Occur |
|---|---|---|
| Non-mutating code changes | UI updates or pure calculation logic | Artifact rollback is usually safe |
| Compatible schema additions | Adding nullable columns or optional new tables | Roll back code while keeping expanded schema temporarily |
| Breaking schema changes | Dropping/renaming columns, incompatible type changes | Requires proven reverse migration or forward fix |
| Data backfills | Populating values for legacy records | Retain if valid; reversing requires prior values |
| Data transformations | Normalizing, unit conversions, re-encoding, merging records | Requires saved mappings/old values or an inverse transform |
| Business state transitions | Canceling orders, closing accounts, recording payments | Usually needs business workflow or compensation |
| Data deletions | Deleting records, files, or partitions | Needs backups, tombstones, audits, or rebuild source |
| External side effects | Sending emails, payment API calls, emitting events | Cannot be undone via code rollback; needs compensation or notice |
| Derived data | Caches, search indexes, materialized views | Usually rebuildable if authoritative source is intact |

Classify by real consequences, not SQL syntax alone. An `UPDATE` tweaking a display label is minor; an `UPDATE` changing account balances is a critical financial mutation.

## 4. Compatibility Between Application Versions and Data Schemas

A safe release strategy accounts for all application and schema versions that may coexist during rollout or rollback.

### Compatibility Matrix

| Application | Old Schema | Compatible Expanded Schema | Contracted / Breaking Schema |
|---|---|---|---|
| Old version | Typically compatible | Compatible only if new fields are optional | Fails due to missing columns, altered types, or constraints |
| New version | Compatible only if code supports old schema | Standard target for the transition phase | Compatible once fully rolled out |

Never assume old and new code share a schema cleanly just because a deployment rollback succeeded. Verify how far migrations ran, whether new writes use new formats, and whether old code reads/writes safely.

### Expand-and-Contract

Expand-and-contract evolves schemas while allowing old and new versions to operate concurrently during transition.

1. **Expand:** add new columns/tables/indexes compatibly without dropping legacy structures.
2. **Deploy compatible code:** new apps read/write compatibly across both old and new structures.
3. **Migrate/backfill:** transform data incrementally with progress tracking and resumability.
4. **Switch:** move primary reads or writes to the new structure once data qualifies.
5. **Observe:** verify no legacy consumers or accesses remain.
6. **Contract:** remove old columns/tables only in a separate change after confirmation.

Diagram:

~~~mermaid
flowchart TD
    A["Old schema"] --> B["Expand: add new structures"]
    B --> C["Deploy code compatible with old and new"]
    C --> D["Backfill and verify data"]
    D --> E["Switch reads/writes to new structure"]
    E --> F["Monitor legacy consumers and rollback window"]
    F --> G["Contract: drop legacy structures after approval"]
~~~

If errors surface before contraction, teams can usually roll back application code while retaining the expanded schema. Once legacy structures are dropped, reverting to old code may no longer be safe.

### Example: Renaming a Column

Instead of immediately renaming `customer_name` to `display_name`:

- Add `display_name`.
- New app reads the new value if present, falling back to the legacy column.
- During transition, write both columns synchronously or via controlled synchronization.
- Backfill `display_name` from `customer_name`.
- Verify all records and consumers.
- Move all code to the new column.
- After the rollback window closes and zero legacy consumers remain, drop `customer_name`.

If the new app writes only the new column while the old version still reads the old column, rolling back code can surface blank data. Verify both write and read paths throughout transition.

## 5. Up/Down Migrations and Limits of Reverse Migrations

Up migrations advance schemas or data forward. Down migrations attempt to revert structures or states back. Having a down script does not prove a change is safely reversible.

### Often Reversible Migrations

- Adding an index that can be dropped if nothing else depends on it.
- Adding a new table holding no data worth keeping can sometimes be dropped.
- Adding a nullable column can be dropped if no critical data or consumers rely on it.
- Adding a feature flag that can be disabled without editing data.

Even these require inspecting locks, runtime, dependencies, and accumulated writes.

### Difficult or Irreversible Migrations

- Dropping populated columns or tables.
- Merging multiple records into one without saving mappings.
- Lossy normalization discarding original values.
- Hashing or encrypting data with keys no longer available.
- Precision loss from numeric type changes or rounding.
- Unit or currency conversions that discard original rates and rules.
- Writing side effects to external systems.
- Business state transitions already acknowledged externally.

### Migration Rules

- Read migrations thoroughly before deployment, including impact on existing data.
- Estimate duration, locks, temporary space, and request impact.
- Determine rerunnability and how partial execution is detected.
- Preserve old values or mappings if exact restoration might be needed.
- Never treat down migrations as default rollbacks if they drop newer data.
- Isolate breaking changes into separate releases with observation periods.
- Test migrations on production-sized data copies.
- Specify stop criteria and handling for mid-run failures.

## 6. Distinguishing Data Rollback, Forward Fix, and Compensating Transactions

These three approaches are often lumped together as "undo," yet mean very different things.

### Data Rollback

Returns data to an earlier state or inverts a transformation. Suitable when:

- Exact scope of mutation is known.
- Prior values or sufficient logs exist to reconstruct state.
- Valid updates created afterward will not be overwritten.
- Post-reversal integrity can be proven.

### Forward Fix

Introduces a new change to correct current state while preserving necessary history. Usually safer when new data is already in use or the migration cannot reverse cleanly.

For example, if a job assigns wrong `region_code` values to a subset of customers, rather than restoring the whole database, run a targeted forward migration fixing only the verified subset.

### Compensating Transaction

A compensating transaction records a new business operation offsetting an earlier one. It does not erase history and does not necessarily restore byte-for-byte prior state.

Examples:

- Issuing a refund for a captured payment instead of deleting the payment row.
- Posting an adjusting ledger entry instead of editing ledger rows directly.
- Emitting an order-canceled event instead of deleting an order-created event already consumed downstream.
- Sending a correction notice rather than pretending a prior email was never sent.

Compensations must obey business rules, link to the original transaction, enforce idempotency, and retain audit trails. Not every external side effect supports clean compensation.

### Selection Guide

| Scenario | Typically Appropriate Strategy | Rationale |
|---|---|---|
| Code bug, data untouched | Application rollback | Restores behavior using prior artifact |
| Schema expanded and still compatible | Application rollback, keep schema | Avoids rushing risky schema reversal |
| Bad backfill, old values intact, no newer edits | Controlled data correction/rollback | Restores exact affected scope |
| Data already consumed by downstream business flows | Forward fix or compensation | Prevents overwriting valid progress |
| Payment transaction already settled | Compensating transaction / reconciliation | Preserves audit history via provider flows |
| Widespread deletion or corruption | PITR/restore to staging then reconcile | Must recover from trusted backup source |
| Stale search index or cache | Rebuild from authoritative source | Derived copies can regenerate cleanly |

## 7. Identifying the Authoritative Source Before Repair or Recovery

Before executing a data rollback, identify the authoritative source for each dataset. Systems often span a primary database, read replicas, event logs, caches, search indexes, and exports. Copies do not always share identical state or trustworthiness.

Document:

- Affected entities or datasets.
- Source of truth and data owner.
- Derived copies and how they synchronize.
- Writers/consumers capable of modifying data during remediation.
- Timestamps, sequences, or watermarks bounding scope.
- Rules for handling records created after the target recovery point.
- Audit sources or logs proving prior values.

Never restore a cache or search index as if it were the business source of truth. If derived stores are corrupt, rebuild them from the verified authoritative source.

## 8. Analyzing Scope and Blast Radius of Data Mutations

Before reversing or repairing data, pinpoint:

- How many records, tenants, customers, or transactions were impacted?
- When did the faulty change start and end?
- Which release, job, migration, or operator executed the change?
- Was valid new data written afterward?
- Which downstream systems received events or replicas?
- Which external actions already completed?
- Are there legal, audit, or retention mandates requiring history preservation?

### Constructing the Target Dataset

Avoid broad predicates such as updating all paid orders unless you prove every paid order was corrupted by the bad change.

Define targets via verifiable criteria, such as:

- `migration_run_id` or `batch_id`.
- `updated_at` within a bounded window.
- Version markers or source system flags.
- ID lists captured in audit records.
- Comparison checksums or snapshots.
- Exact before/after business states.

Before running writes, produce a dry-run report showing counts and sample records. Data owners must confirm the target set.

## 9. Preserving Audit Trails Before Modifying Data

An operation can reverse accurately only if enough pre-change state or a trusted recovery source exists.

Depending on change type, record:

- Primary keys of modified records.
- Before and after values for altered fields.
- Version/ETag or row version.
- Timestamp and acting principal.
- Change request, migration ID, or batch ID.
- Reason for change and predicate applied.
- Emitted events or side effects.
- Checksums, record counts, or snapshot metadata.

Never dump sensitive data into unprotected logs. Audit tables need appropriate access control and retention. For high-volume changes, log deltas or change logs rather than duplicating full tables.

### Example: Storing Old Values

~~~sql
CREATE TABLE data_change_audit (
    change_id       VARCHAR(80) NOT NULL,
    entity_id       BIGINT NOT NULL,
    field_name      VARCHAR(80) NOT NULL,
    old_value       TEXT,
    new_value       TEXT,
    changed_at      TIMESTAMP NOT NULL,
    changed_by      VARCHAR(120) NOT NULL,
    PRIMARY KEY (change_id, entity_id, field_name)
);
~~~

This is a conceptual example. Real tables must address data types, encryption, read access, retention, and storage volume. Not every field belongs as plaintext in an audit table.

## 10. Transactions, Atomicity, and Partial Mutations

If a mutation lives inside a database transaction, rolling back before commit cancels all changes in that transaction. Once committed, database `ROLLBACK` is no longer available; a new operation must repair or offset it.

For large batched changes:

- Some batches may commit while others have not started.
- Jobs may crash mid-flight.
- Retries may reprocess already-committed batches.
- Triggers or events may have fired for a subset of rows.
- Users may modify rows while the migration keeps running.

Design explicit checkpoints and progress states:

~~~text
Batch 1: committed, verified
Batch 2: committed, verification pending
Batch 3: started, outcome unknown
Batch 4: not started
~~~

Before retrying or reversing, confirm the state of indeterminate batches. Otherwise, repeated execution risks double writes or corrupting valid rows.

### Idempotency

An idempotent operation can repeat without producing unintended effects beyond the first run. For migrations and compensations, use change IDs, idempotency keys, unique constraints, or status tables to track processed work.

Idempotency does not mean every SQL `UPDATE` is safe to re-run. Incrementing a balance by 100 every run is not idempotent. Setting a status to a fixed value may be field-idempotent yet still overwrite newer legitimate updates.

## 11. External Side Effects Outside Transaction Boundaries

A database transaction cannot roll back side effects already executed in external systems.

Examples:

- Payment provider captured funds.
- Emails or SMS messages sent.
- Messages delivered by brokers to consumers.
- Search indexes updated.
- Files uploaded to object storage.
- Webhooks delivered to partners.
- Physical devices or external workflows acted on commands.

For these side effects, design:

- Outbox/inbox patterns coupling local transactions with events.
- Idempotency keys preventing duplicate execution.
- Correlation IDs and event IDs for traceability.
- Explicit lifecycle states: `pending`, `sent`, `acknowledged`, `failed`, `compensated`.
- Compensation or reconciliation procedures.
- Dead-letter queues and bounded replay procedures.

Never erase original events from history to pretend they never happened. Cancellations, refunds, or adjustments must append new events to preserve the audit trail.

## 12. Why Full Database Restores Can Be Dangerous

Point-in-time recovery (PITR) reconstructs a database as of an earlier timestamp. While essential after mass deletion or corruption, restoring the entire live database wipes out all valid transactions recorded after that timestamp.

Example:

1. At 10:00, a bad migration updates 5,000 orders to the wrong status.
2. From 10:00 to 10:30, customers continue placing orders and paying.
3. The team restores the entire production database to 09:59.
4. Valid orders and payments after 09:59 vanish from the database, while payment providers still hold the settled charges.

The system loses order records while customer funds remain captured. Therefore, run PITR into a separate isolated instance first, extract and reconcile the exact records needed, and merge carefully.

### Restore and Reconcile Procedure

1. Select a recovery timestamp prior to corruption.
2. Restore into an isolated environment—never overwrite production immediately.
3. Diff before/after states to isolate records needing restoration.
4. Identify valid transactions recorded after the recovery cutoff.
5. Merge or replay valid post-cutoff changes under strict control.
6. Reconcile against event logs, payment providers, and related systems.
7. Verify constraints, uniqueness, balances, and business states.
8. Switch production to verified data only after owner approval.

Never overwrite all of production with an older backup simply because it feels faster.

## 13. Designing Rollback Plans by Change Type

### Code Changes Without Schema Changes

Plans focus on artifacts, traffic, and configuration:

- Record known-good image digests or package versions.
- Define rollback triggers by error rate, latency, or user journeys.
- Keep configuration compatible with the old version.
- Verify no data was written in a new format.
- Run smoke/synthetic tests after reverting.

### Compatible Schema Changes

- Retain expanded schemas throughout the rollback window.
- Confirm old code continues reading and writing cleanly.
- Never bundle contract migrations in the same release.
- On code rollback, leave new structures intact and monitor consumers.
- Drop legacy structures in a separate release once dependencies end.

### Backfills or Data Transformations

- Save needed mappings or old values.
- Batch with checkpoints and dry-runs.
- Identify records updated by users post-backfill.
- When reversing, update only records still at expected versions.
- When newer updates exist, apply forward fixes or business rules.

### Business Mutations or External Side Effects

- Never assume history can be erased.
- Define matching compensations and eligibility rules.
- Link compensations to original transactions/events.
- Enforce idempotency and pre-check state before acting.
- Reconcile with external partners or systems.

### Data Deletions or Destructive Changes

- Check retention, backups, PITR, and key availability.
- Test-restore on a copy.
- Identify newer data added after the backup.
- Prepare a merge/reconcile workflow.
- Require explicit approval for potential data-loss operations.

## 14. Deciding Between Rollback and Roll-Forward

When faults occur, do not reflexively roll back everything. Assess code, schema, data, and side effects together.

| Question | If Yes | Direction to Consider |
|---|---|---|
| Is the old version compatible with current schema and data? | Yes | Application rollback may be safe |
| Has the new version written data in a new format? | Yes | Verify old version read/write handling first |
| Did the schema change break compatibility? | Yes | Forward fix or tested reverse migration |
| Have users or consumers already acted on the data? | Yes | Avoid overwriting restores; consider compensation |
| Do old values/audit logs and an exact target set exist? | Yes | Controlled data correction/rollback may apply |
| Have external side effects already completed? | Yes | Reconciliation or compensating transactions needed |
| Can a smaller forward patch fix the bug? | Yes | Roll-forward may reduce data risk |
| Is there widespread corruption with a trusted backup? | Yes | Consider staged PITR/restore and reconciliation |
| Are partial batches in an unknown state? | Yes | Stop retries and determine outcomes first |

### When to Roll Back the Application

- Fault lies mainly in code or configuration.
- Prior artifact is proven.
- Current schema and data remain compatible with old code.
- No irreversible side effects exist, or separate handling exists.
- Rollback will not discard valid writes created while the new version ran.

### When to Roll Forward

- New schema is actively in use and old code is incompatible.
- Data was transformed irreversibly.
- A targeted fix restores behavior without touching existing data.
- Rollback would drop newer data or trigger duplicate side effects.
- Business history must be preserved via adjusting transactions.

### When Data Restore or Compensation Is Needed

- Data suffered widespread deletion, overwrite, or corruption.
- A valid recovery source and point exist.
- Valid post-recovery-point transactions can be isolated.
- Data and business owners sign off on reconciliation.
- Compensations are well-defined and safe to execute.

## 15. Decision Workflow When a Release Fails

A structured response flow includes:

1. **Contain the change:** halt rollout, pause migrations, or stop offending jobs.
2. **Scope impact:** identify affected versions, schemas, tables, tenants, batches, events, and time windows.
3. **Preserve evidence:** capture logs, audits, transaction IDs, old values, backup points, and deploy records.
4. **Assess compatibility:** can old code safely read and write current data?
5. **Classify impacts:** code-only, schema, data mutations, or external side effects?
6. **Choose strategy:** application rollback, forward fix, data correction, compensation, or restore/reconcile.
7. **Plan execution:** scope, order, approvers, dry-run, stop criteria, and follow-up steps.
8. **Execute under control:** bound batches, transactions, rate, and permissions.
9. **Verify:** check data, SLIs, business journeys, and dependent systems.
10. **Restore traffic:** incrementally while watching errors and backlogs.
11. **Reconcile and close:** confirm external side effects, update risk registers, and conduct post-incident review.

Never initiate data rollback before knowing how far the original job ran. If jobs remain active, stop or fence writers first so data stops shifting during repair.

## 16. Example: Rolling Back an Order API After a Status Migration

Suppose a new Order API adds `READY_FOR_PICKUP`, and a backfill migrates certain in-transit orders into it. Post-rollout, a mapping bug moves ineligible orders into the new status too. The team wants to revert Order API.

Before deciding, verify:

- Does the old version recognize `READY_FOR_PICKUP`?
- Did the new version legitimately assign that status to valid orders?
- Which orders were changed by the migration versus subsequent user/worker actions?
- Which notifications or events were already sent to warehouse systems?
- Can affected records be isolated via migration ID, audit logs, or timestamps?

### Unsafe Approach

Run a query flipping every `READY_FOR_PICKUP` order back to `IN_TRANSIT` and roll back the API. This corrupts legitimately ready orders and orders updated normally after the migration.

### Controlled Approach

1. Pause rollout and stop any running backfill job.
2. Keep the expanded schema so old versions keep running.
3. Generate a dry-run report by migration ID and before/after states.
4. Reconcile each order against warehouse history and emitted events.
5. Update only orders proven to be touched by the buggy migration with no subsequent business progress.
6. For events already delivered to warehouse systems, emit adjusting events or invoke business workflows rather than deleting past events.
7. Roll back Order API to the prior artifact once schema compatibility is verified.
8. Verify orders, warehouse states, notifications, and dashboards.
9. Monitor remaining orders in the new state and schedule a forward fix.

If the old version cannot parse the new status, deploy a compatibility hotfix or constrain the new version to legacy states while fixing data. Decisions must rest on actual behavior and business risk.

## 17. Example: Application Rollback After Payment Capture

A Payment API release has a bug handling provider responses. The provider captured funds, yet the API timed out before updating the database. The team rolls back Payment API.

Rolling back code neither refunds charges nor identifies which transactions settled. If the old version auto-retries, customers may be double-charged.

Safe procedure:

- Halt automatic retries for transactions in unknown states.
- Preserve transaction IDs, idempotency keys, provider references, and timestamps.
- Query or reconcile states directly with the payment provider.
- Classify transactions into captured, uncaptured, declined, or unknown.
- For captured transactions missing local records, update internal state via audited forward correction.
- For charges needing reversal, issue compensating refunds per provider workflows.
- Ensure post-recovery retries reuse identical idempotency keys or anti-duplication guards.
- Re-enable payment flows only after verifying state and reconciliation capability.

Never delete transaction rows to clean up data. Transaction history is vital evidence for audits and dispute resolution.

## 18. Executing Safe Data Corrections

When repairing data, follow a pre- and post-verified process:

### A. Define Target

- Data owner confirms the correct business rule.
- Define exact ID sets and filter predicates.
- Record expected counts and data samples.
- Identify records modified after the original operation.

### B. Dry-Run

- Run read-only queries to count affected rows.
- Export ID lists or checksums to a protected location.
- Compare current values against expected values.
- Confirm zero impact outside intended scope.

### C. Prepare Execution

- Select batch size and execution window.
- Define transaction boundaries, locks, and timeouts.
- Confirm backups/snapshots or audit logs.
- Ensure job resumability and idempotency.
- Set stop conditions if actual counts diverge from expected.

### D. Execute and Verify

- Log change ID, actor, timestamp, and per-batch outcomes.
- Check affected row counts.
- Re-read data and verify invariants.
- Reconcile with dependent systems.
- Monitor latency, locks, replication lag, and error rates.

### E. Close Change

- Document outcomes and discrepancies.
- Archive evidence and owner sign-off.
- Update runbooks or migrations.
- Revoke temporary privileges.
- Monitor post-change over an adequate stabilization window.

## 19. Concurrency Control to Prevent Overwriting Valid Edits

During investigation, users and workers keep updating data. Reversing based on a stale snapshot can overwrite newer valid edits.

Safeguards:

- Pause writers or restrict affected features if needed.
- Use optimistic concurrency with row versions/ETags.
- Update only when current values still match expected pre-fix conditions.
- Keep transactions and lock scopes small.
- Batch with checkpoints.
- Isolate by tenant or partition where feasible.
- Track processed IDs to avoid duplicate runs.

For example, when reverting `status`, update only if the current value matches what the buggy migration wrote and `row_version` has not changed since inspection. If a user or worker already updated the record, route it to a manual resolution queue instead of overwriting.

## 20. Feature Flags and Rollouts to Reduce Data Rollback Need

Feature flags let teams disable new behavior without redeploying code. Yet toggling a flag off does not reverse data already written.

Good design requires:

- Separating code-path toggles from migration execution.
- Giving flags owners, default states, and expiration dates.
- Allowing flags to turn off without crashing on newly written data.
- Maintaining read/write compatibility across the rollback window.
- Canarying by percentage and tenant to bound blast radius.
- Measuring dedicated metrics for the new feature.
- Planning cleanup or handling for data created by the feature.

Never use feature flags to paper over breaking migrations. Once schemas are contracted or data irreversibly transformed, flipping a flag off will not make legacy code safe.

## 21. Managing Messages, Events, and Consumers During Rollback

Releases can alter event schemas or consumer logic. Rolling back a producer without handling published messages can break old consumers; rolling back a consumer can alter replay behavior.

Verify:

- Do event schemas maintain backward/forward compatibility?
- Which messages were already published under the new schema?
- How far have consumer groups committed offsets?
- Are messages currently in flight or retrying?
- Are events replayable and consumers idempotent?
- Are DLQs and handling for incompatible messages in place?
- Have events triggered external side effects?

For event schemas, prefer adding optional fields and keeping consumers compatible across transitions. Never drop or redefine fields while legacy consumers remain.

When replaying, rely on event IDs/idempotency keys and rate limits. Replay is not undo; it re-executes processing and can duplicate effects if consumers are unsafe.

## 22. Backups, PITR, and Data Recovery Evidence

Data rollback requires reliable recovery sources:

- Pre-change snapshots.
- Point-in-time recovery logs.
- Transaction logs or CDC streams.
- Audit/change history tables.
- Event logs capable of reconstructing state.
- Old values or mappings saved during migration.

For each source, verify:

- Does it cover the exact dataset and timestamp?
- Is it accessible and decryptable?
- Are required key versions and restore privileges intact?
- Does restore time fit within RTO?
- Did valid data arrive after the recovery point?
- Has merge/reconcile been tested?

Backups are only part of the plan. Without a way to reconcile post-backup mutations, restores risk dropping valid data.

## 23. Access Control and Approvals for Data Changes

Production data changes carry broad, hard-to-reverse impact. Enforce role separation:

| Role | Responsibility |
|---|---|
| Requester | States reason, scope, and desired outcome |
| Data owner | Confirms business rules and target datasets |
| Application/service owner | Assesses code/schema compatibility and user journeys |
| DBA/data platform | Reviews queries, transactions, locks, backups, and performance |
| Approver | Grants approval per risk level and policy |
| Operator | Executes per runbook and records outcomes |
| Reviewer | Verifies results, audits, and reconciliations |
| Incident commander | Coordinates when the change is part of incident response |

Requesters should not self-approve and execute high-risk changes where policy mandates separation of duties. Production privileges must be time- and scope-bounded; revoke temporary grants immediately upon completion.

## 24. Runbook for Application Rollback vs. Data Recovery

Runbooks should separate steps clearly so responders never confuse the two operations.

### A. Application

- Identify the known-good artifact/version.
- Confirm current schema and data compatibility.
- Halt rollout and shift traffic back to the prior version.
- Restore config/feature flags if needed.
- Run smoke tests and synthetic journeys.
- Monitor SLIs/SLOs, logs, and errors by version.

### B. Data

- Identify change ID, migration ID, batches, and data owner.
- Stop faulty writers/jobs and preserve state.
- Identify authoritative source, target records, and old values.
- Choose data correction, compensation, or restore/reconcile.
- Run dry-run, obtain approval, and confirm counts.
- Execute with bounds, idempotency, and checkpoints.
- Verify invariants, audits, events, and side effects.

### C. Closure

- Confirm application and data compatibility.
- Reconcile external systems.
- Revoke temporary privileges and tear down temporary bridges.
- Archive decisions, evidence, and outcomes.
- Update incident records and follow-up actions.

Runbooks must include stop triggers. If affected counts exceed limits, live data mismatches dry-runs, transaction outcomes are unclear, or the authoritative source is unreachable, operators must halt and escalate instead of expanding scope unilaterally.

## 25. Observing After Rollback or Data Correction

After reverting code or repairing data, verify both system health and business outcomes:

| Layer | Signals | What to Confirm |
|---|---|---|
| Deployment | Version, image digest, rollout status | Correct artifact and replica count |
| Application | Error rates, latency, crashes/restarts | Old code or patch runs stably |
| Database | Query errors, locks, replication lag, row counts | Schema and data are consistent |
| Data quality | Invariants, duplicates, missing rows, invalid states | Zero remaining drift in target scope |
| Events/queues | Consumer lag, DLQ, duplicate events, retries | Messages process cleanly without duplicate effects |
| External systems | Payment/provider refs, webhook status | Side effects reconciled |
| Business journeys | Order creation, payment, fulfillment, key flows | Users complete business flows cleanly |
| Audit | Change ID, actor, before/after, approvals | Every action is traceable |

Never declare success merely from green health endpoints or finished deployments. Verify business outcomes and downstream consumers.

## 26. Evidence Needed in ORR

Change and recovery packages should include:

| Artifact | What Must Be Proven |
|---|---|
| Release/rollback plan | Artifacts, versions, triggers, owners, rollback windows, and tests |
| Schema compatibility matrix | Code versions against old/new schemas and expand-contract stages |
| Migration plan | Up/down scripts, locks, durations, batching, checkpoints, rerunnability |
| Data change inventory | Tables/fields/entities, record counts, owners, authoritative sources |
| Before/after evidence | Old values, new values, audits, snapshots, or mappings |
| Side-effect inventory | Events, payments, notifications, webhooks, and affected consumers |
| Compensation plan | Eligibility conditions, idempotency, links to original transactions, reconciliation |
| Restore/reconcile plan | Backup points, PITR, keys, merge scope, handling newer records |
| Access/approval records | Requesters, data owners, approvers, operators, temporary grants |
| Dry-run evidence | Counts, sample records, scope, pre-write confirmations |
| Validation evidence | Invariants, checksums, row counts, SLIs, business journeys |
| Runbook | Stopping jobs, code rollback, data correction, compensation, escalation |
| Risk register | Irreversible steps, impacts, owners, and risk acceptances |

Every piece of evidence must list environment, timestamp, version, operator, and data source. Never put sensitive data or secrets in documents; use protected IDs/references only.

## 27. Readiness Checklist

| Question | Acceptable Condition |
|---|---|
| Are application rollback and data rollback separated? | Distinct plans and triggers exist for each |
| Is the old version compatible with current data? | Code/schema matrix and read/write tests exist |
| Does the migration break compatibility? | Expand-contract or separate transition plan exists |
| Do we know exactly which data changed? | Change ID, batches, scope, and owner exist |
| Are old values or recovery sources saved? | Appropriate audits, backups, logs, or mappings exist |
| Did valid writes arrive after the change? | Mechanism exists to isolate and preserve them during repair/restore |
| Are side effects inventoried? | Events, payments, notifications, and consumers are listed |
| Are compensations safe to retry? | Idempotency, original-transaction links, and audits exist |
| Could restores wipe post-backup data? | Isolated PITR and reconciliation plan exist |
| Do data corrections have dry-runs and approvals? | Counts, samples, data owner sign-off, and stop criteria exist |
| Are production privileges controlled? | Least privilege, separation of duties, and expirations apply |
| Is post-change verification planned? | Invariants, business journeys, SLIs, and reconciliations exist |
| Do runbooks state when to stop? | Escalation paths and bans on automatic expansion exist |

## 28. Common Pitfalls

**Assuming rolling back the container image reverts the database.** Images swap running code only. Migrations and committed data need separate plans.

**Running down migrations without checking new writes.** Reverse migrations can drop or overwrite valid data written after the up migration.

**Restoring the entire database to pre-deploy.** Wipes valid transactions occurring after the restore timestamp. Restore into staging and reconcile.

**Reverting every record unconditionally.** Some records received valid business updates afterward. Repair only evidence-verified subsets.

**Deleting events or transactions to hide faults.** History must stay intact. Emit adjusting events or compensating transactions.

**Retrying compensations without idempotency.** Can refund, notify, or post ledger entries repeatedly. Enforce deduplication keys and status tracking.

**Rolling back old code after schema contraction.** Old binaries fail immediately. Respect rollback windows and separate contraction releases.

**Checking only deployment health.** Services look green while data, payments, or order states stay broken. Verify business journeys and reconciliations.

**Omitting old values or mappings.** Teams lack pre-change state when repairs become necessary. Capture trails before mutating.

**Letting operators widen data-fix scope ad hoc.** Mutating outside dry-run scope expands blast radius. Stop and re-approve.

## 29. Completion Criteria for Separating Application Rollback and Data Reversal

Assessment is complete when:

- Release plans distinguish application rollback, data rollback, forward fixes, compensation, and restores.
- Compatibility matrices cover old/new app versions against corresponding schemas.
- Migrations classify reversibility, impact, duration, and stop criteria.
- Data changes carry owners, authoritative sources, scopes, change IDs, and before/after trails.
- Valid post-change writes are identified and preserved.
- External side effects have idempotency, reconciliation, or compensating transactions.
- PITR/restores specify merge and reconciliation rather than blind overwrites.
- Data corrections enforce dry-runs, bounded batches, transaction/concurrency controls, and approvals.
- Runbooks detail triggers, ordering, permissions, stop conditions, escalation, and verification.
- Post-rollback or correction checks verify data, events, dependencies, SLIs, and business journeys.
- Irreversible risks carry mitigations and authorized risk acceptance.

Only when a team can prove which app version is running, how data mutated, what can reverse, what needs compensation or recovery, and how valid transactions stay intact is a rollback plan reliable enough to support production ORR decisions.
