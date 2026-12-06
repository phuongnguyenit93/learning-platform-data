# Ordering Migrations Relative to Application Traffic Shifting

> **Lesson Scope:** Database Migrations in the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module. This lesson teaches how to coordinate schema changes, data transformations, and application traffic shifting across Rolling Update, Canary, and Blue-Green strategies. The focus is keeping old and new versions operating safely during transition, verifying data before switching read/write flows, and removing old schemas only after rollback conditions expire.

## 1. Why Does the Order of Migrations and Traffic Shifting Matter?

A release often changes both the application and data structures. New applications may require columns, tables, indexes, or event formats that do not yet exist, while the old application still serves requests and reads/writes using the prior schema.

If traffic shifts to the new application before the schema is ready, requests can fail due to missing columns or constraints. If destructive migrations run too early, the old version can break and lose rollback capability. If data backfill is incomplete when the new application begins reading new fields, users may receive null values or unsynchronized data.

Example checkout migrating product price storage from column `price` to the pair `amount` and `currency`:

~~~text
Before release:
  App v1 ──read/write──> orders.price

Expand phase:
  App v1 ──read/write──> orders.price
  Schema: price + amount + currency

Compatibility phase:
  App v1 and v2 operate concurrently
  App v2 fallback-reads price, writes per transition rules
  Backfill price -> amount/currency

Transition phase:
  Traffic shifts gradually to App v2
  App v2 reads amount/currency
  Data verified

Contract phase:
  No App v1 or old consumers remain
  Rollback window closed
  Consider dropping orders.price
~~~

Migrations must sit at the right point in the release sequence. General principles:

- **Expand the schema before routing traffic to code requiring the new schema.**
- Retain the old schema while older versions may still run or be rolled back to.
- Backfill and verify data before switching the primary read source.
- Shift traffic incrementally with health checks and business guardrails.
- Contract/drop old structures only when no dependent consumers remain and the rollback window has passed.

This is the **Expand – Migrate – Contract** model. Migration and traffic shifting are coupled processes with distinct gates; a successful deploy command must not be treated as proof that data is ready.

## 2. Classifying Database Change Types

Before choosing an order, classify migrations by their impact.

| Change type | Examples | Risk to older versions |
| --- | --- | --- |
| Additive | Add nullable column, new table, new index | Usually low if existing queries are unaffected |
| Backfill | Populate new columns from old columns | Can raise DB load or create inconsistent data |
| Constraint | Add unique, foreign key, NOT NULL | Can break old writes if data/logic do not comply |
| Read/write switch | Switch application to new columns or tables | Can cause errors if backfill is incomplete |
| Rename/drop | Rename or drop old columns/tables | High; old code may fail to run |
| Type/semantic change | Change units, encoding, statuses, or field meaning | Can parse successfully yet miscompute business logic |
| Index/partition change | Add indexes, alter partitions or sharding | Can cause locks, I/O load, or performance shifts |
| Data transformation | Convert formats, normalize, or merge records | Can be hard to reverse if raw data is not kept |

Not every additive migration is completely risk-free. A new column with a default can trigger a table rewrite on certain DBMSs or versions; index builds can spike I/O; DDL can wait on locks and impact traffic. Always check engine, version, table size, and execution specifics.

## 3. The Expand – Migrate – Contract Pattern

### 3.1. Expand — Widen First

Add new structures so existing code continues operating. In this phase:

- Keep old columns/tables/endpoints intact.
- Add new columns as nullable or with safe defaults.
- Add indexes using low-impact methods suited to the database engine.
- Do not change the meaning of old fields.
- Keep code depending on new data turned off.
- Confirm the migration completed across all relevant databases/regions.

The goal is bringing the schema to a state where both app v1 and app v2 can run.

### 3.2. Migrate — Transition Data and Behavior

Once the new schema exists:

- Deploy applications compatible with both old and new schemas.
- Backfill historical data in batches.
- If needed, dual-write with transactions or reconciliation.
- Check counts, nulls, duplicates, constraints, and business invariants.
- Switch the read path to new fields once criteria pass.
- Switch the write path to a single canonical source with reconciliation capability.
- Use traffic shifting/feature flags to expand new behavior gradually.

Do not switch the read path solely because the migration job finished. Verify that data is actually backfilled, no lag or errors remain, and consumers understand the new format.

### 3.3. Contract — Remove Old Structures Last

Perform only when:

- All regions, services, workers, reports, ETLs, and admin tools have stopped using the old schema.
- Traffic has moved completely to compatible code.
- No pending jobs or messages need old fields.
- The rollback window has closed or rollback plans no longer depend on the old schema.
- Data is reconciled and backup/restore plans are confirmed.
- Application and data owners approve.

Contract may include dropping columns, dropping tables, removing decoders, disabling dual-writes, or deleting compatibility code. This is usually the highest-risk step and should ship separately once traffic shifts stabilize.

## 4. Ordering Migrations Relative to Traffic Shifting

Reference sequence for schema changes:

~~~text
1. Inventory
   List all apps, workers, queries, reports, and consumers using the schema

2. Expand
   Add new schema, retain old structures

3. Verify schema
   Check migration state, locks, replication, and capacity

4. Deploy compatible code
   New code understands old and new schemas; new features stay OFF

5. Backfill / dual-write
   Migrate data with checkpoints, idempotency, and reconciliation

6. Validate data
   Reconcile counts, nulls, duplicates, and business invariants

7. Shift traffic
   Canary / Rolling / Blue-Green incrementally

8. Observe
   Monitor SLIs, DB, data, queues, and business outcomes

9. End rollback window
   Confirm no rollback path requires the old schema

10. Contract
    Drop old structures after approval
~~~

### 4.1. When Must Migrations Run Before Deployment?

Migrations must run before new code is allowed to access those structures. For example, v2 queries `orders.currency`; the column must exist before any request routes to v2.

If a migration merely adds a column unused by any running code, it can run well ahead of time to observe locks, replication, and performance. This decouples DDL risk from traffic-shift risk.

### 4.2. When Can Code Deploy Before Backfill Completes?

Compatible code can deploy before backfill finishes if:

- The code reads both old and new data.
- Clear fallbacks exist when the new column lacks values.
- The code does not write data incomprehensible to v1.
- Feature flags keep new branches off or scoped to cohorts.
- Metrics track unmigrated record counts.
- The new read path stays disabled until backfill gates pass.

This separates "deploying binaries" from "enabling behavior." Artifact v2 can run in production without activating the new logic/schema yet.

### 4.3. When Must Traffic NOT Be Shifted?

Do not shift traffic to the new version if:

- Expand migration has not finished on databases the new instances hit.
- Schema replication to read replicas/regions has not reached required watermarks.
- Backfill has not met conditions required by the new code.
- Consumers or workers do not yet understand the new format.
- Dual-write mismatches exceed thresholds.
- New constraints could reject valid writes from old code.
- No rollback plan compatible with current state exists.

If only one region has the new schema while traffic can fail over to an unmigrated region, the release is not multi-region failover ready.

## 5. Establishing a Compatibility Window for Old and New Versions

During Rolling Update, Canary, or Blue-Green, two versions may run concurrently. The schema must support all versions able to handle requests or background jobs during this period.

Example:

| Component | Status | Required schema |
| --- | --- | --- |
| Live App v1 | Serving traffic | Reads/writes old schema |
| Canary App v2 | Receiving partial requests | Reads old and new schemas |
| Worker v1 | Draining old queue | Reads old format |
| Worker v2 | May receive new events | Reads both old and new events |
| Reports/ETL | Scheduled runs | Unaffected by new columns |
| Rollback v1 | May need restart | Schema still holds structures v1 requires |

The compatibility window is not just the time two Deployments overlap. It also covers:

- In-flight requests and long-lived connections.
- Queue backlogs, retries, and dead-letters.
- Batch jobs, crons, and periodic reports.
- Event retention/replay.
- Read replica lag.
- Active sessions/caches/tokens.
- Time needed to restore the old version on rollback.

Set an expiration date and owner for the compatibility window. Otherwise, old schemas and dual-writes can linger indefinitely.

## 6. Tailoring Order to Each Deployment Strategy

### 6.1. Rolling Update

Rolling Update swaps Pods incrementally, so v1 and v2 commonly access one database simultaneously during rollout.

Appropriate sequence:

1. Run Expand migration.
2. Confirm schema readiness.
3. Deploy v2 compatible with old/new schemas.
4. Keep new read/write behavior in safe mode if needed.
5. Roll Pods gradually, checking readiness and business metrics.
6. Backfill/validate per plan.
7. Enable new read/write paths.
8. Wait for all v1 Pods, old workers, and old jobs to drain.
9. Contract only after the rollback window closes.

Key point: in Rolling Update, never assume all requests hit v2 immediately after applying the Deployment. v1 and v2 Pods can serve concurrently. The schema must support both.

If a migration breaks v1, Rolling Update can fail as soon as the first Pod changes. Do not tweak `maxSurge`/`maxUnavailable` to work around schema incompatibility.

### 6.2. Canary

Canary routes a percentage of requests to v2 while v1 handles the remainder. Therefore:

- Schema expansion must finish before v2 Canary accesses new fields.
- v1 must continue running against the expanded schema.
- Backfill must cover sufficient data for the Canary cohort.
- Metrics must split by version/cohort and database operations.
- If rolling back Canary to v1, keep the new schema intact.
- Do not contract while any traffic or consumer still uses the old schema.

Small Canary traffic does not mean small data risk. A single request can create data read by every other region/service. Verify compatibility of v2-written data across all v1 consumers.

### 6.3. Blue-Green

Blue and Green often coexist and may connect to a shared database. Sequence:

1. Expand the schema while Blue serves traffic.
2. Confirm Blue keeps working on the new schema.
3. Deploy Green with compatible code.
4. Test Green via preview/internal routes.
5. Backfill and validate data needed by Green.
6. Switch traffic to Green.
7. Keep Blue throughout the rollback retention window.
8. Contract only after Blue is retired from rollback and no old consumers remain.

If Green writes formats Blue cannot read, flipping routes back to Blue can fail even when Blue Pods are Ready. Never enable incompatible write formats before confirming rollback compatibility or owner acceptance of forward-fix-only recovery.

### 6.4. Recreate

Recreate stops the old version before creating the new one, yet that does not make breaking migrations safe. If a migration fails after v1 stops, the service suffers downtime while still unable to start v2.

Sequence:

- Backup/restore checkpoint and test the migration.
- Expand schema before stopping v1 when possible.
- Verify v2 code runs against the new schema.
- If downtime is needed for migration, announce bounded maintenance.
- Run contract/drop only after deciding v1 rollback is no longer needed.

Recreate shortens the overlap of two serving app versions, yet does not remove the need for data compatibility and rollback readiness.

## 7. Expand–Migrate–Contract Example with PostgreSQL

Suppose `orders` stores totals in `total_amount` (in VND). The new version splits this into `amount_minor` and `currency`.

### 7.1. Expand Schema

~~~sql
ALTER TABLE orders
  ADD COLUMN amount_minor BIGINT,
  ADD COLUMN currency CHAR(3);
~~~

Keep `total_amount` so v1 keeps reading/writing. New columns initially allow NULL so old code is not forced to populate them immediately.

For large tables, evaluate DDL locks and runtime on your exact PostgreSQL version. Adding columns can require metadata locks; never run heavy migrations without checking lock timeouts, transaction duration, and replication impact.

### 7.2. Add Indexes Appropriately

PostgreSQL supports concurrent index creation:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_currency
  ON orders (currency);
~~~

`CREATE INDEX CONCURRENTLY` has specific constraints and cannot run inside a standard transaction block. Migration tools must support proper execution. Concurrent indexing still consumes I/O and can leave an invalid index if interrupted; inspect status before retrying.

Do not add indexes just because a new column appeared. Check query plans and actual needs.

### 7.3. Deploy Compatible Code

Application v2 can read:

- `amount_minor` and `currency` when both are validly populated.
- Fallback to `total_amount` during transition.

On writes, select one canonical source of truth. If temporarily dual-writing both old and new columns, do so inside the same database transaction and emit mismatch metrics.

Illustrative logic:

~~~text
read:
  if amount_minor and currency are valid:
      use new representation
  else:
      convert total_amount using explicit currency rule

write:
  validate amount/currency
  persist canonical value
  maintain legacy field only while old readers exist
~~~

Never guess currency from numeric values if old data lacks complete info. Define mappings from authoritative data sources or owner-approved business rules.

### 7.4. Batched Backfill

Conceptual SQL for key-range batching:

~~~sql
UPDATE orders
SET amount_minor = total_amount,
    currency = 'VND'
WHERE id > :last_id
  AND id <= :batch_end
  AND amount_minor IS NULL;
~~~

This example only applies when `total_amount` is already in minor units and all scoped records use VND. Otherwise, apply currency conversion rules, decimal scaling, and historical mappings.

Backfills should:

- Run in small, checkpointed batches.
- Enforce rate limits to avoid raising production latency.
- Be safe to retry.
- Not overwrite newer data updated by the app.
- Log success/failure counts.
- Reconcile counts, nulls, and grouped value sums.
- Monitor replication lag and locks.

### 7.5. Validate Before Switching the Read Path

Verify:

- Records needing migration vs already migrated.
- Remaining NULLs in new columns.
- Valid currencies and accurate conversions.
- Value totals by day/tenant/region.
- Records modified concurrently during backfill.
- Acceptable performance of new read queries.
- Replicas received the new data.
- No consumers/reports impacted.

Do not rely solely on 100% backfill percentage; verify correctness against business invariants.

### 7.6. Switch Read/Write Paths

Once validation passes:

1. Enable the new read path for Canary or a small cohort.
2. Compare outputs against the old read path briefly if safe.
3. Expand traffic.
4. Transition all writers to the new format per plan.
5. Continue monitoring mismatches and fallback rates.
6. Stop dual-writes only when all old consumers stop reading the old column.

### 7.7. Contract

After the rollback window closes and no code/consumers depend on `total_amount`, schedule a separate migration to drop the old column. This is a distinct release requiring review and approval.

~~~sql
ALTER TABLE orders
  DROP COLUMN total_amount;
~~~

Do not run this in the same release that first enables the new read path. If issues surface after dropping, reverting to v1 may be impossible without restores or forward migrations.

## 8. Managing Migration Jobs and Execution Order

### 8.1. Migrations Are Release Steps with Owners

Each migration needs:

- Unique migration ID/version.
- Owner and purpose.
- Target database/cluster/region.
- Preconditions and postconditions.
- Lock strategy and timeouts.
- Time/resource estimates.
- Retry plan and partial-migration recovery.
- Backup/restore or forward recovery plan.
- Post-run verification evidence.

Never let every app replica run migrations at startup without reliable serialization/locking. Multiple Pods starting together can contend for locks or execute migrations simultaneously.

### 8.2. Dedicated Migration Jobs

On Kubernetes, run migrations via a Job or pipeline task before rolling out apps requiring the new schema:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: checkout-schema-expand
  namespace: production
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 900
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/checkout-migrations:2026.11
          command:
            - /app/migrate
            - up
            - --target
            - expand-2026-11
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: checkout-db
                  key: url
~~~

Illustrative example. Replace secrets, images, commands, and deadlines per your real environment. Never put real credentials in manifests. The migration tool must have a ledger/locking and handle Job restarts after partial DDL commits.

### 8.3. Checking the Job Before Shifting Traffic

~~~bash
kubectl -n production get job checkout-schema-expand
kubectl -n production wait \
  --for=condition=complete job/checkout-schema-expand \
  --timeout=900s
kubectl -n production logs job/checkout-schema-expand
kubectl -n production get pods -l job-name=checkout-schema-expand
~~~

If the Job times out or fails, do not proceed with rolling out the app depending on the new schema. Inspect the migration ledger, database state, and logs to see whether the migration never ran, ran partially, or finished while the client missed the response.

Only after the Expand migration is confirmed complete should you deploy the compatible artifact:

~~~bash
kubectl -n production apply -f checkout-v2-compatible.yaml
kubectl -n production rollout status deployment/checkout --timeout=300s
kubectl -n production get pods -l app=checkout -L version
~~~

With Rolling Update, Deployment replaces Pods per its configured strategy once new Pods pass conditions. With Canary or Blue-Green, applying only creates/updates the candidate; traffic shifting still relies on Gateway, service mesh, or Service selectors per separate runbooks. Shift traffic only after the candidate is Ready and schema/data gates pass.

Do not delete failed Jobs/Pods before preserving necessary evidence. Retry only after confirming idempotency or following recovery procedures.

### 8.4. Avoid Destructive Migrations in Startup Hooks

If every v2 Pod runs `DROP COLUMN` at startup, Rolling Update can trigger concurrent runs and immediately break remaining v1 Pods. Destructive DDL must be an independent release step gated on zero remaining old consumers.

## 9. Backfill and Dual-Write While Traffic Runs

### 9.1. Backfills Can Contend with New Requests

While batch migration updates old records, users continue modifying them. For instance, backfill reads `total_amount=100`, a new request updates price to `120`, and then backfill overwrites `amount_minor=100`. The two columns diverge.

Safeguards:

- Conditional updates only when the target field is still NULL.
- Use versions/`updated_at` to detect modified records.
- Batch by primary key or watermark.
- Briefly freeze writes on narrow scopes if business rules allow.
- Use CDC/outbox to apply changes arriving during backfill.
- Run reconciliation post-backfill.

### 9.2. Dual-Write Requires a Single Source of Truth

Dual-write is common during transitions, yet easily causes inconsistency without transactions or recovery.

Principles:

- If both fields share one database transaction, write in the same transaction.
- If writing across two systems, use outbox/CDC or workflows with retries and reconciliation.
- Define which field is canonical in each phase.
- Emit metrics whenever representations diverge.
- Never allow two versions to write two independent stores without conflict rules.
- Define when dual-write ends and who approves.

### 9.3. Shadow Reads for Comparison

You can read both old and new in compare-only mode while returning responses exclusively from the primary source. Ensure:

- Both queries do not cause excessive load.
- Same snapshot or known data drift boundaries.
- Shadow outputs trigger no side effects.
- Diffs compare business semantics, not just byte-for-byte equality.
- Mismatch thresholds and stop procedures exist.

Shadow reading is a verification tool, not a substitute for data validation.

## 10. Syncing Schemas and Data Across Multiple Regions

With per-region or replicated databases, migration order must match replication topology.

### 10.1. Schema Propagation

Before shifting traffic to Region B:

- Expand schema is applied to the database B accesses.
- Replication/DDL propagation completed per platform mechanisms.
- B's read replicas received needed columns/indexes and data.
- App B does not run code requiring missing schemas.
- Migration version recorded per cluster/database.

Never assume applying a migration in Region A automatically updates schemas everywhere. This depends on database topology and how the platform replicates DDL.

### 10.2. Data Replication Lag

Backfills on the primary can induce replication lag. If Canary reads from a replica, it may see unmigrated data even though the primary finished. You should:

- Monitor replication lag/watermarks.
- Determine whether the read path can temporarily route to the primary.
- Never shift traffic to regions behind the data watermark.
- Set timeouts for waiting on replica catch-up.
- Hold/fall back when lag exceeds thresholds.

### 10.3. Migration Ownership

With shared databases, use a single migration owner or pipeline to avoid multiple regions running DDL concurrently. With independent regional databases, track per-region migration status and follow a clear rollout sequence.

Record migration versions on all target databases. Never rely on one cluster's state to declare the whole system ready.

## 11. Application Rollback After Schema Expansion

A key benefit of Expand–Migrate–Contract is rolling back applications without immediately rolling back schemas.

Example:

- Schema S2 added new columns.
- App v2 reads/writes S2.
- Canary detects errors.
- Traffic shifts back to app v1.
- Schema S2 remains in place and app v1 keeps using old columns.

This is usually far lower risk than attempting immediate reverse DDL.

### 11.1. Conditions for App Rollback

Before reverting to v1, verify:

- v1 can read the current schema.
- v2 has not written data v1 cannot understand.
- New events/messages have compatible v1 consumers.
- Caches/sessions/tokens do not use formats breaking v1.
- No breaking/destructive migrations have run.
- Traffic routing and connection draining can execute cleanly.

### 11.2. When App Rollback Is Not Enough

If v2 wrote bad data or triggered side effects:

- Disable the failing feature/producer to stop further damage.
- Keep the expanded schema.
- Roll back the app if old code is compatible.
- Reconcile affected records/events/transactions.
- Run reviewed data repairs or compensations.
- Do not automatically run down migrations.

### 11.3. Why Avoid Reflexive Migration Rollbacks?

Down migrations can:

- Drop newly written, unbacked-up data.
- Fail to restore information lost in merges or lossy transforms.
- Break code running in other regions.
- Leave consumers unable to read emitted events or records.
- Hold long locks and worsen the incident.

Prefer retaining the expanded schema, rolling back the app, or forward-fixing. Run reverse migrations only if designed, tested, and compatible with current data state.

## 12. Gates Before Traffic Shifting and Before Contract

### 12.1. Pre-Traffic-Shift Gates

| Gate | PASS evidence | If unmet |
| --- | --- | --- |
| Schema expand | Correct migration version on target databases | Do not deploy dependent code |
| Lock/DDL | No running migrations or abnormal locks | HOLD and investigate |
| App compatibility | v1 and v2 run on current schema | Do not open traffic |
| Backfill | Meets required coverage and invariants | Keep old read path |
| Replication | Replicas/regions at watermark | Do not route to lagging regions |
| Consumers | Workers/reports/ETLs understand new format | Do not emit new data yet |
| Feature flags | New branch under controlled state | Do not enable |
| Observability | Per-version DB/app/data metrics ready | Restore telemetry |
| Rollback | v1 reads state or approved forward recovery exists | Do not increase traffic |
| Approval | Release and data owners approve | Hold current state |

### 12.2. Pre-Contract Gates

- No requests hit old versions.
- No Pods, workers, crons, reports, or ETLs use the old schema.
- Queue backlogs/replay windows hold no items requiring old decoders/columns.
- Backfill and reconciliation complete.
- No fallbacks or dual-writes depend on old fields.
- Rollback window closed.
- Backup/restore and retention confirmed.
- Contract migration has a dedicated owner and approval.

Contract is not an automatic cleanup right at 100% traffic. It is a separate change impacting multiple consumers.

## 13. Runbook for Coordinating Migrations and Traffic Shifting

### Before Release

1. Inventory all apps, workers, reports, ETLs, and regions using the schema.
2. Classify migrations: expand, backfill, constraint, read/write switch, or contract.
3. Create a compatibility matrix for old/new versions.
4. Define migration owner, locks, timeouts, retries, and recovery.
5. Test DDL on equivalent data/size.
6. Define backups, RPO/RTO, and data validation.
7. Prepare dashboards for migration progress, DB load, lag, and app versions.

### During Release

1. Run Expand migration via controlled pipeline/Job.
2. Verify migration ledger and schema across all target DBs.
3. Deploy compatible code with new behavior OFF.
4. Run batched backfill and monitor load.
5. Reconcile data, replicas, and consumers.
6. Shift traffic incrementally via Canary/Rolling/Blue-Green.
7. Monitor SLIs, DB errors, mismatches, queues, and business metrics.
8. Expand only as gates pass.

### When Errors Appear

- Halt traffic shifting and never run Contract.
- Disable feature flags or new producers if possible.
- Keep the expanded schema to protect old code.
- Determine how far the migration progressed.
- Check locks, transactions, migration ledger, and written data.
- Roll back application if compatible.
- Use forward fixes or data repairs if state changed.
- Roll back schema only with a verified plan.

### After Release

- Confirm all traffic/workers use the target version.
- Monitor fallbacks, dual-write mismatches, and legacy queries.
- Retain old schema throughout the rollback window.
- Archive migration records, data validations, image digests, and decisions.
- Contract only after all old consumers retire and owners approve.

## 14. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Shifting traffic before expanding schema | New app queries nonexistent columns/tables | Expand and verify before traffic shift |
| Dropping columns right when v2 hits 100% | Breaks v1 rollback and old workers | Keep compatibility window and separate Contract |
| Running breaking migrations alongside deploy | Hard to separate DDL vs app errors; messy rollback | Split expand/contract into separate release steps |
| Checking schema on primary only | Target regions/replicas lack schema or data | Verify every DB/region and watermark |
| Backfilling without checkpoints | Job retries overload DB or overwrite newer data | Batch, checkpoint, idempotency, and reconciliation |
| Dual-writing without canonical source | Two columns/tables drift | Transactions/outbox and mismatch metrics |
| Letting app run DDL on startup | Multiple Pods contend for locks or double-migrate | Serialized migration Job/pipeline |
| Treating Job Complete as valid data | Schema changed but backfill/logic may be wrong | Validate against business invariants |
| Reflexively rolling back schema | Data loss or breaking other regions | Keep expanded schema, roll back app first |
| Ignoring old consumer compatibility | Queues/replays or reports fail after traffic shift | Inventory workers, ETLs, and retention |
| Ignoring data risk due to small Canary | One request writes shared global data | Check side effects and data compatibility |
| No owner for Contract | Old columns/flags linger forever or drop early | Assign owner, deadline, and approvals |

## 15. Lab: Migration First, Traffic Second

### Objectives

- Create new schema structures while app v1 still serves.
- Deploy compatible app v2 before shifting traffic.
- Backfill and verify data.
- Run Canary or Blue-Green on the expanded schema.
- Simulate app rollback while preserving the schema.
- Contract only after the rollback window in the lab.

### Lab Prerequisites

- Test Kubernetes cluster or dedicated namespace.
- PostgreSQL sandbox.
- Checkout v1/v2 applications.
- Migration tool with a migration ledger.
- Deployments v1 and v2, readiness probes, and Service/Gateway.
- Dashboards tracking DB connections, locks, replication lag, app versions, and business metrics.
- Never run destructive migrations on production.

### Practice A — Expand Before Deploy

1. Deploy checkout v1 and generate sample data.
2. Record baseline queries, latency, and record counts.
3. Run Expand migration adding the new column while keeping the old column.
4. Verify migration ledger, schema, and that app v1 still works.
5. Inspect database locks and replication.
6. Deploy checkout v2 with the new-format read flag OFF.
7. Confirm v2 serves requests using legacy-compatible logic.

### Practice B — Backfill and Validate

1. Run backfill in small batches.
2. Save checkpoints after each batch.
3. Generate concurrent updates during backfill.
4. Verify update conditions do not overwrite newer values.
5. Reconcile nulls, counts, duplicates, and business invariants.
6. Check read replicas received the data.
7. Mark the data gate PASS only once all checks succeed.

### Practice C — Traffic Shift

1. Shift 5% traffic to v2.
2. Monitor error rates, latency, DB queries, and data mismatches by version.
3. If passing, step up to 20%, 50%, then 100% per gates.
4. Simulate an error in v2 and halt traffic expansion.
5. Route back to v1; confirm v1 runs on the expanded schema.
6. Verify data written by v2 remains readable by v1.
7. Record rollback time and records needing reconciliation.

### Practice D — Separate Contract

1. Confirm no apps/workers/reports still use the old column.
2. Confirm queue/replay and rollback windows ended per lab policy.
3. Save backups and migration records.
4. Review the drop-column migration.
5. Run Contract in the lab.
6. Verify app v2, query plans, and business data.
7. Document that post-Contract rollback to v1 requires restore/forward recovery.

### Lab Log

| Milestone | Schema | App traffic | Backfill | Gate | Decision |
| --- | --- | --- | --- | --- | --- |
| Baseline | S1 | v1 100% | Not run | Baseline pass | GO |
| Expand | S2 (old + new) | v1 100% | Not run | v1 compatible | GO |
| Compatible deploy | S2 | v1 + v2 flag OFF | Running | App compatibility | HOLD/GO |
| Validate | S2 | v1 + v2 flag OFF | Passed | Data/replica pass | GO |
| Canary | S2 | v1 95%, v2 5% | Complete | SLI/business pass | Promote |
| Full traffic | S2 | v2 100% | Reconciled | Rollback window | Observe |
| Contract | S3 | v2 100% | Complete | Owner approval | Complete |

Percentages and states in the table are examples. During practice, record release IDs, migration IDs, image digests, timestamps, and evidence for each gate.

## 16. Knowledge Self-Check

1. Why must Expand migrations generally run before shifting traffic to new code?
2. Under what conditions can binary v2 deploy before backfill finishes?
3. During Rolling Update, why must the schema support both v1 and v2?
4. Why can a 5% Canary still create global data risk?
5. When should the read path switch to the new column?
6. Why do backfills need checkpoints and idempotency?
7. What inconsistencies can dual-writes create and how should they be controlled?
8. Why should `DROP COLUMN` not run in the first release enabling the new read path?
9. When rolling back the app to v1, is rolling back the schema strictly necessary?
10. What conditions must pass before running a Contract migration?

**Reference answers:** (1) new code needs the schema to exist before requests arrive; (2) when v2 understands both old/new data, has fallbacks, and has not enabled read paths requiring complete backfill; (3) both versions can receive traffic concurrently and old workers remain active; (4) new records may be read by other services/regions; (5) after backfill, validation, replication, and business invariants pass; (6) for safe retries without skipping or overwriting newer updates; (7) one write succeeds while the other fails, requiring transactions/outbox and reconciliation; (8) v1 rollback or old consumers may still need the column; (9) no, keep the expanded schema if v1 is compatible; (10) no old consumers remain, rollback window closed, data/queues reconciled, backups ready, and owner approval granted.

---

**Operational principle:** expand the schema before shifting traffic to new code; keep old versions functional throughout the compatibility window; backfill and verify data before switching read/write paths; and contract only when no old consumers remain, no schema rollback need exists, and owners have approved.
