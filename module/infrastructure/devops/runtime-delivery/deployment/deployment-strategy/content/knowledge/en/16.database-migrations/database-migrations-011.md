# Verifying Data Before Contracting Schema and Completing Migration

## 1. Why Verify Before Contracting the Schema?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn how to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; and practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud. When evolving databases during deployments, teams commonly use Expand → Migrate → Contract to keep old and new versions running together.

In the Expand phase, teams add new structures while retaining old structures. In the Migrate phase, applications gradually switch to reading/writing new structures and historical data is backfilled. Only after verifying complete data, confirming apps no longer depend on old structures, and ending the rollback window do teams execute Contract to drop old columns/tables, old constraints, or compatibility write paths.

Contract is usually harder to reverse than earlier steps. Dropping an old column while an old worker still reads it breaks scheduled jobs. If backfill missed records, new data can be wrong even while overall dashboards stay green. If CDC has not caught up or comparisons sample two different timestamps, teams may mistakenly conclude source and target match.

Therefore, before contracting the schema, collect evidence answering three questions:

1. **Is the data accurate and complete?** Were records, relationships, statuses, and business invariants migrated properly?
2. **Do zero components still need the old schema?** Have all apps, workers, reports, clients, jobs, integrations, and operational tools moved to the new contract?
3. **Can we recover if discrepancies surface?** Are backups, change logs, forward-fix procedures, or data rollbacks verified?

After this lesson, you will be able to plan source/target data verification, pick appropriate checks, validate backfills and CDC, enforce gates before Contract, retain evidence, and decide when it is safe to close a migration.

## 2. Where Verification Sits in Expand → Migrate → Contract

```mermaid
flowchart TD
    A[Current schema and app] --> B[EXPAND: add compatible new structures]
    B --> C[Deploy reader supporting both old and new]
    C --> D[MIGRATE: backfill / dual-write / CDC]
    D --> E[Gradually switch readers and writers]
    E --> F[Verify data and consumers]
    F --> G{All Contract gates passed?}
    G -->|No| H[Keep old schema, investigate and fix drift]
    H --> D
    G -->|Yes| I[CONTRACT: stop legacy compatibility and shrink schema]
    I --> J[Post-Contract verification]
    J --> K[Close migration and archive evidence]
```

Expand and Migrate steps often span multiple releases. Contract is a distinct change with its own approval gate. Never merge deleting old structures into the initial deployment of new code if rollback capability is still needed.

| Phase | Data state | What to verify |
| --- | --- | --- |
| Before Expand | Old schema only | Baselines, backups, owners, invariants, and recovery paths |
| After Expand | Both old and new schemas exist | Old app still runs; new schema does not break current readers/writers |
| During Migrate | Data may exist in old, new, or both forms | Backfill, dual-write/CDC, lag, drift, and resumability |
| Before Contract | New data is canonical | Data completeness, zero old readers/writers, rollback window closed |
| After Contract | New schema only | Apps and jobs run cleanly; zero queries or dependencies on dropped structures |

## 3. Identifying Canonical Source of Truth and Migration Scope

Before comparing data, know precisely which data is moving and which system holds write authority.

Document clearly:

- Source and target databases/schemas/tables.
- Primary keys, foreign keys, partition keys, and tenant scope.
- Columns copied, renamed, recomputed, normalized, or dropped.
- Tables that may mutate during backfill.
- Current writers: APIs, workers, batches, CDC consumers, admin tools, or integrations.
- Current readers: services, reports, analytics, exports, search indexes, and scheduled tasks.
- Source of truth per phase and when write authority transfers.
- RPO/RTO targets, rollback window, and approvers.

Never assume the source table remains canonical once the app begins writing to the target table. During dual-writes, records may exist on only one side or differ between sides. Establish rules defining the canonical source by record type and timestamp.

### 3.1. Inventorying Objects to Verify

| Object | Examples | Required verification |
| --- | --- | --- |
| Transaction tables | `orders`, `payments`, `refunds` | Counts, keys, statuses, totals, and relationships |
| Child tables | `order_items`, `order_events` | Zero orphans, row counts per parent, business aggregates |
| Reference tables | `products`, `shipping_methods` | Unique keys, reference codes, valid values |
| Large payloads | JSON, binary, large objects | Sizes, chunked checksums or hashes |
| Sequences/identities | Auto-increment IDs | Next values do not collide with used keys |
| Indexes/constraints | Unique, FK, check | Existence, validated status, practical query benefit |
| Triggers/procedures/views | In-database logic | Converted, tested, zero dependencies on old schema |
| Operational metadata | Roles, grants, owners, partitions | Proper permissions, retained policies and needed partitions |

Inventory must include objects outside core tables. A migration might copy all rows yet miss views, triggers, sequences, extensions, permissions, or jobs calling old stored procedures.

## 4. Building a Baseline Before Backfill

A baseline snapshots initial state for tracking progress and outcomes. Collect it before altering data.

Record:

- Total record counts and counts by partition/tenant/status.
- Min/max keys or created/updated timestamps.
- Null, duplicate, orphan, and out-of-range counts.
- Business aggregates such as total amounts by currency, order counts by status, payments/refunds counts.
- Applied schema and migration versions.
- Watermark/log position if using CDC.
- Snapshot timestamp, isolation level, and handling of concurrent mutations during measurement.
- System load while running baseline queries.

Baselines need explicit timestamps and methodology. When data mutates continuously, two counts taken at different times cannot prove missing or extra records directly. Use consistent snapshots or watermarks to compare identical change sets.

### 4.1. Defining Business Invariants

An invariant is a condition that must always hold regardless of schema or storage layout. For example:

- Sum of line items plus fees and taxes equals order total per rounding rules.
- Captured payments cannot simultaneously hold an unpaid status.
- Every `order_item.order_id` must reference an existing order.
- Each external transaction has a unique idempotency key within its defined scope.
- Post-migration ledger balances must reconcile per currency.
- An order cannot have two active records for the same business key.

Checking invariants matters more than comparing row counts alone. Two databases with identical row counts can contain different records or wrong totals.

## 5. Verifying Data Completeness

### 5.1. Comparing Record Counts

Per-table counts are the first step, not sole proof.

```sql
SELECT COUNT(*) AS source_count FROM source_db.public.orders;
SELECT COUNT(*) AS target_count FROM target_db.public.orders;
```

These commands are illustrative; cross-database syntax varies by DBMS. Across two separate databases, query each side from the same snapshot or watermark and compare.

Break counts down by:

- Partition or key range.
- Tenant/customer.
- Business status.
- Created/updated time range.
- Record type or origin.

If total counts match while one partition misses rows and another has extras, global counts mask the discrepancy.

### 5.2. Checking Missing and Extra Keys

If source and target can be queried together or via reconciliation tools, use anti-joins or key-set diffs. Conceptual SQL:

```sql
-- Orders present in source but missing from target.
SELECT s.id
FROM source_orders s
LEFT JOIN target_orders t ON t.id = s.id
WHERE t.id IS NULL;

-- Orders present in target but missing from source.
SELECT t.id
FROM target_orders t
LEFT JOIN source_orders s ON s.id = t.id
WHERE s.id IS NULL;
```

For large tables, run in chunks/partitions to bound load and support checkpoint resume. Store mismatched key counts and lists with appropriate access controls; avoid exporting sensitive payloads needlessly.

### 5.3. Checking Relationships and Orphan Records

Example finding order items lacking a parent order:

```sql
SELECT COUNT(*) AS orphan_items
FROM target_order_items i
LEFT JOIN target_orders o ON o.id = i.order_id
WHERE o.id IS NULL;
```

Check the reverse direction when models enforce mandatory children: orders must have at least one item, payments must link to valid orders, refunds must reference existing payments. Not every relationship is a physical FK; invariant queries may be needed.

## 6. Verifying Content and Correctness

Matching counts do not prove matching content. Compare critical fields and performed transformations.

### 6.1. Comparing by Key and Field

Select representative fields:

- IDs and foreign keys.
- Business statuses.
- Amounts, currencies, taxes, fees, and rates.
- Timestamps and timezones.
- Renamed or retyped fields.
- Newly backfilled or computed fields.
- JSON/metadata fields affecting behavior.

Compare by primary key, not row order, since query ordering is unguaranteed without `ORDER BY`. Canonicalize representations before hashing or diffing: decimal precision, timezone, null/default handling, encoding, and JSON key order must align.

### 6.2. Chunked Hashes/Checksums

For large tables, compute stable hashes over key ranges or partitions to detect drift without exporting full datasets. Reference workflow:

1. Pick chunks by key range or partition.
2. Select column subset and canonicalization rules.
3. Hash individual rows or row groups in deterministic key order.
4. Compare source/target hashes at the same snapshot or watermark.
5. If hashes differ, bisect chunks to isolate mismatched records.
6. Record algorithm, code version, scope, and run timestamp.

Hashes are trustworthy only when both sides apply identical canonicalization and cover the exact same dataset. Never hash raw JSON directly if key ordering or numeric formatting can vary without changing semantics. Matching hashes also do not replace business invariant and relationship checks.

### 6.3. Checking Business Aggregates

Example checking totals by currency and status:

```sql
SELECT currency, status, COUNT(*) AS order_count,
       SUM(total_amount) AS total_amount
FROM target_orders
GROUP BY currency, status
ORDER BY currency, status;
```

Compare against source results over the exact same record set. Never sum different currencies into a single total. Verify precision and rounding rules; `SUM` can mask offsetting errors, so slice by groups and critical records.

### 6.4. Checking Nulls, Defaults, and Value Domains

Examples:

```sql
SELECT COUNT(*) AS missing_delivery_window
FROM target_orders
WHERE delivery_window IS NULL;

SELECT status, COUNT(*)
FROM target_orders
GROUP BY status
ORDER BY status;
```

Nulls are not necessarily errors if a field is optional. Compare against migration rules: which fields are mandatory, which records are exempt, which defaults apply, and how many rows remain un-backfilled.

## 7. Verifying Data Type and Semantic Conversions

Migrations often alter data representations. Conversions must be checked at both value and business levels.

| Change | Risk | Verification |
| --- | --- | --- |
| Integer to decimal | Precision loss or overflow | Compare raw values, scale, rounding, and bounds |
| Local time to UTC | Hour offset, DST, or timezone misinterpretation | Compare instants, source timezone, and DST edge cases |
| String to enum | Unmappable legacy values | Count out-of-mapping values, check fallbacks |
| Text to JSON | Invalid JSON or dropped fields | Parse, schema-validate, check nulls and encoding |
| Currency unit change | Major/minor unit or currency mix-up | Compare by currency and conversion rules |
| Splitting one column into many | Lost info or ambiguous mapping | Verify two-way mapping and exception records |
| Merging multiple tables | Key collisions or lost provenance | Check cardinality, provenance, and duplicates |

Do not merely check that conversions throw no exceptions. For instance, `2026-11-30 09:00` without a timezone can be parsed as UTC or local time depending on code. Define source and target timezones before comparing.

For decimals, never pass money through floating-point types when financial precision matters. Use decimal/numeric types and verify rounding rules at every step.

## 8. Verifying Backfill and Dual-Write

### 8.1. Backfills Must Be Resumable and Safe to Rerun

Backfills on large tables should use batches, checkpoints, rate limits, and progress metrics. Any batch must be safe to rerun without creating duplicates or overwriting newer data.

Backfill design must define:

- Start/end key range and completed checkpoints.
- Predicates updating only unmigrated or older-version records.
- Handling for rows deleted or modified mid-run.
- Retries, timeouts, deadlocks, and failed batches.
- Counts of rows read, written, skipped, failed, and retried.
- Max rate to avoid overloading production.
- Post-batch verification method.

If the application writes concurrently, backfill must never overwrite newer values. Use versions, `updated_at`, sequences, or compare-and-set predicates to update only if the record has not changed since reading. Exact predicates depend on the DBMS and data model.

### 8.2. Dual-Writes Require Reconciliation

If the application writes both old and new structures, an operation can succeed in one place and fail in the other. Within one database, a transaction can keep that scope atomic; across two databases or external systems, no default atomicity exists.

Verify dual-writes by:

1. Logging a transaction ID/correlation ID per operation.
2. Comparing both sides by business key.
3. Counting single-sided writes, duplicates, and out-of-order writes.
4. Confirming retries are idempotent and do not duplicate side effects.
5. Running batched reconciliation and storing exception lists.
6. Disabling dual-writes only after new readers/writers are canonical and explicitly approved.

Do not stop dual-writes simply because one query reports 0 mismatches. Observe across a sufficient window covering retries, background jobs, and low-frequency write flows.

## 9. Verifying CDC and Replication Watermarks

With Change Data Capture (CDC) or replication, the initial snapshot only covers data up to one point. Post-snapshot changes must be fully applied before cutover or declaring sync complete.

Key concepts to track:

- **Snapshot position:** log position or watermark of the consistent snapshot.
- **Source high watermark:** latest committed change position on source.
- **Target applied watermark:** position successfully applied on target.
- **Replication lag:** delay measured in time or log offset, depending on the system.
- **Apply errors:** records/events failing to apply due to schema, constraints, conflicts, or network errors.

Before cutover, confirm the target applied through the required watermark, zero unresolved errors remain, and every required table/partition sits inside CDC scope. A low lag metric is meaningless if a critical table was excluded from capture or apply errors are retrying infinitely.

### 9.1. Checking CDC Scope

Verify:

- Which tables and columns are captured; are row/column filters active?
- Are DDL/schema changes captured and applied?
- Are deletes, truncates, large objects, sequences, and partitions handled?
- Do multi-table transactions preserve needed ordering/atomicity?
- Are any messages skipped, dead-lettered, or failing transforms?
- Are watermarks compared against identical frames of reference and snapshots?

### 9.2. Example Cutover Conditions with CDC

A runbook may require:

- Source writers quiesced or a final cutoff mark established.
- Target applied watermark meets or exceeds final source watermark.
- Zero unresolved apply errors.
- Counts/checksums/invariants pass across critical partitions.
- Sequences/identities and write permissions verified.
- Data owner signs off on evidence.

Do not apply one universal lag threshold to all systems. Financial data may require catching up completely to the final watermark. Analytics data might tolerate different lag, provided RPO and intended usage are documented.

## 10. Checking Constraints, Indexes, Sequences, and Metadata

Before Contract, verify not only rows but also structural safeguards.

### 10.1. Constraints

- Primary keys and unique constraints have no duplicates.
- Foreign keys have no orphan records and are validated.
- Check constraints reflect the new valid domain.
- NOT NULL enabled only when zero valid rows remain null.
- Defaults have accurate semantics for inserts from old and new code.

Example finding duplicates by business key:

```sql
SELECT external_order_id, COUNT(*) AS duplicate_count
FROM target_orders
GROUP BY external_order_id
HAVING COUNT(*) > 1;
```

### 10.2. Indexes and Query Plans

Do new indexes exist and get used by expected queries? Check index validity, size, write amplification, query plans, and latency. An index may exist yet be invalid or ignored by the planner. Dropping old indexes should rely on query telemetry and a sufficiently long observation period.

### 10.3. Sequences/Identities

If the target uses sequences or identities, the next value must exceed every used ID and match the ID allocation mechanism. If a sequence was copied from an old snapshot, the first post-cutover insert can collide on primary key.

Conceptual PostgreSQL checks (verify actual sequence name):

```sql
SELECT MAX(id) FROM target_orders;
SELECT last_value, is_called FROM target_orders_id_seq;
```

Do not adjust sequences with a generic command without verifying permissions, sequence caching, concurrent writers, and how the DBMS handles `is_called`. Sequence alignment should be an explicit step in the cutover runbook.

### 10.4. Metadata and Permissions

Check owners, roles, grants, row-level security, policies, triggers, functions, views, extensions, partitions, encryption, and backups. Avoid copying overly broad permissions. Confirm the new app's service account has proper privileges and no longer relies on old credentials.

## 11. Verifying While Data Continues Changing

This is a frequent source of false conclusions. If source and target still accept writes, running `COUNT(*)` at two different times can yield differing numbers even when replication works perfectly.

Three common approaches exist:

1. **Consistent snapshot:** run comparisons on consistent snapshots of both sides at the same logical point.
2. **Watermark-based comparison:** pin a log/sequence position and compare all changes up to that mark.
3. **Quiesce writes:** pause or queue writes, drain open transactions, wait for replication catch-up, then compare final state.

Choose based on downtime requirements, database capabilities, and RPO. If writes cannot stop, identify post-snapshot changes to avoid comparing two shifting datasets.

### 11.1. Avoid Unreliable Timestamps as Watermarks

`updated_at` can suffer low resolution, clock skew, updates leaving timestamps unchanged, or transactions committing after a record with an earlier timestamp. When using timestamps, understand their semantics and ensure no changes slip past. Log sequence numbers, GTIDs, transaction sequences, or CDC offsets are usually better when supported.

### 11.2. Accounting for In-Flight Transactions

Before finalizing cutover, identify long transactions, batch jobs, active workers, and received-but-uncommitted messages. Drain or handle them procedurally so no writes complete on source after target is declared synced.

## 12. Decision Gates Before Running Contract

Contract must never trigger merely because a dashboard reads "migration complete." Require a checklist with owners and evidence for every condition.

| Gate | Passing condition | Evidence |
| --- | --- | --- |
| Data completeness | Zero missing/duplicate records outside approved exceptions | Partition counts, anti-joins, chunk reports |
| Data correctness | Fields, mappings, statuses, and business invariants accurate | Checksums, diffs, aggregates, business reconciliation |
| Referential integrity | Zero orphans or constraint violations | FK/unique/check validation reports |
| Backfill | All batches complete; retries/errors resolved | Checkpoints, batch metrics, exception lists |
| CDC/replication | Reached final watermark, zero apply errors | Source/target watermarks and CDC dashboards |
| Reader migration | Zero apps/jobs reading old schema | Code inventory, query telemetry, release matrix |
| Writer migration | Zero writers on old schema or dual-writes cleanly closed | Runtime configs, audit logs, writer inventory |
| Rollback window | Ended or formally approved for closure | Release owner approval and runbook status |
| Recovery | Backup/restore or forward-fix tested | Restore rehearsal, RPO/RTO evidence |
| Operations | Alerts, dashboards, permissions, new runbooks active | Monitoring review and owner sign-off |

Any unmet or unproven gate must keep the old schema intact. If exceptions are accepted, document scope, impact, owner, expiration date, and approver.

## 13. Confirming Zero Old Readers/Writers Remain

This is the easiest condition to overlook. Searching only the main API repository is not enough.

Check all sources:

- Separate Deployments, StatefulSets, DaemonSets, and workers.
- In-cluster CronJobs and external scheduled jobs.
- Serverless functions, ETLs, reports, BI, exports/imports, and data pipelines.
- Mobile/desktop clients, SDKs, and partner integrations.
- Admin tools, operational scripts, notebooks, and migration utilities.
- Queue consumers, DLQ replays, event archives, and historical replay jobs.
- Read replicas, views, stored procedures, and triggers.

Combine static search with runtime telemetry. Static search misses dynamic SQL; single-day metrics miss weekly jobs. Observation windows must span the longest operational cycle or be backed by inventory/owner sign-off.

### 13.1. Using Query Telemetry Carefully

If the database exposes query statistics or auditing, search for queries referencing old columns/tables. However, query text may be normalized, sampled, or truncated; dynamic SQL and stored procedures can hide column names. Verify collection mechanics and retention before trusting results.

### 13.2. Deprecation Window

Set clear support windows for old clients/consumers. If mobile clients can stay offline for 30 days, do not delete APIs/schemas they need after one week simply because server rollout finished. If a queue has 14-day retention and DLQ replay lasts 30 days, old consumers/schemas must remain supported or messages converted before Contract.

## 14. Cutover and Final Data Lock-In

Once pre-Contract gates pass, still follow a controlled cutover procedure if source/target or writer authority shifts.

Reference sequence:

1. Announce cutover window, owner, and stop conditions.
2. Stop accepting new writes on source or buffer requests per design.
3. Drain in-flight requests, transactions, workers, and batches.
4. Record final source watermark/position.
5. Wait for CDC/replication to apply up to the final watermark.
6. Run final checks across partitions, keys, invariants, and constraints.
7. Verify target sequences/identities, write permissions, and app endpoints.
8. Fence the old source so it can no longer write after authority transfers.
9. Enable target writers and shift traffic per plan.
10. Monitor errors, latency, data, and queues post-cutover.

Never enable target writers before fencing the old source if the system requires a single authoritative writer. If both sides accept writes simultaneously, clear conflict resolution and reconciliation designs are required; never pick winners by timestamp alone.

## 15. Recovery Plan When Verification Fails

If drift appears before Contract, you can usually keep the old schema and repair backfill/CDC. Classify the cause:

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Missing records on target | Unrun batch, CDC filter, apply error | Scope range, rerun idempotently, check watermark |
| Duplicate records | Non-idempotent retry, wrong key mapping | Halt write step, pick canonical record, deduplicate per business rules |
| Wrong fields, matching count | Mapping, timezone, unit, or rounding bug | Fix transform, re-backfill affected scope, compare invariants |
| FK orphans | Wrong copy order or filtered parent | Migrate parents first, reconcile, validate constraints |
| Rising CDC lag | Source/target load, slow apply, errors | Throttle backfill, fix errors, scale capacity carefully |
| Duplicate sequence IDs | Target sequence out of sync | Pause inserts if needed, align sequence safely, verify keys |
| Old reader still active | Incomplete inventory or scheduled job | Delay Contract, upgrade consumer, extend observation window |

Never patch data directly with broad `UPDATE` statements without key lists, business rules, backups, and rerun plans. Author scoped, idempotent remediation scripts, peer-review them, and log affected row counts.

### 15.1. If Drift Appears Only After Contract

Once old columns/tables are dropped, rollback may require backup restores, log replays, or forward fixes. Before acting:

- Identify which data was lost or misinterpreted.
- Pinpoint start time and affected transaction counts.
- Preserve logs, backups, and evidence so investigative data is not overwritten.
- Choose full restore vs scoped repair; weigh RPO/RTO and side effects.
- Reconcile with external systems like payment providers, ledgers, queues, and object storage.

Never mechanically restore an old snapshot if it wipes out valid post-snapshot transactions. For transactional data, forward fixes or reconciliation may be safer than full-database rollback.

## 16. Example Verification Before Dropping an Old Column

Suppose table `orders` has `legacy_delivery_slot` and new column `delivery_window`. The app backfilled data and switched readers to the new column. Before dropping the old column, the team can execute:

### 16.1. Check Records Missing New Values

```sql
SELECT COUNT(*) AS missing_new_value
FROM orders
WHERE legacy_delivery_slot IS NOT NULL
  AND delivery_window IS NULL;
```

Interpret results per mapping rules. Valid records may legitimately lack `delivery_window`; specify exceptions explicitly rather than demanding zero nulls blindly.

### 16.2. Check Bidirectional Mapping

```sql
SELECT COUNT(*) AS mismatched_rows
FROM orders
WHERE normalize_delivery_window(legacy_delivery_slot)
      IS DISTINCT FROM delivery_window;
```

`normalize_delivery_window` is illustrative. Use the reviewed conversion rules; if mapping is not one-to-one, compare invariants rather than raw string equality.

### 16.3. Check Query Usage

Cross-check code search, query telemetry, reports, jobs, and integrations to confirm zero references to `legacy_delivery_slot`. Observation windows must span the longest schedule among related jobs.

### 16.4. Execute Separate Contract

Only after checks pass, the rollback window closes, and owners approve, schedule the migration dropping the old column. Afterward, run smoke tests, check query plans and app errors, and confirm zero `column does not exist` errors.

## 17. Evidence and Contract Decision Record

Every schema contraction decision needs a record so reviewers and future operators understand the rationale.

| Field | Content to store |
| --- | --- |
| Migration ID | Migration name, release, and commit/build |
| Scope | Database, schema, table, columns/constraints contracted |
| Source of truth | Confirmed canonical system and final watermark |
| Data validation | Counts, anti-joins, checksums, invariants, exceptions |
| Backfill/CDC | Completed batches, final watermark, unresolved errors |
| Compatibility | Checked old readers/writers/clients/jobs |
| Rollback | Closed window, RPO/RTO, recovery plan |
| Approvals | Data owner, service owner, DBA/on-call, approver |
| Execution | Timestamp, actor, migration result, logs |
| Post-check | Smoke tests, query errors, latency, data invariants |

Illustrative record example:

```yaml
migration_id: orders-delivery-window-contract
release: orders-api-v42
scope:
  database: orders-prod
  table: orders
  remove:
    - legacy_delivery_slot
validation:
  source_watermark: "LSN:0/7A120000"
  target_applied_watermark: "LSN:0/7A120000"
  missing_rows: 0
  mismatched_rows: 0
  orphan_rows: 0
  unresolved_cdc_errors: 0
compatibility:
  old_readers_remaining: 0
  old_writers_remaining: 0
  rollback_window_closed: true
decision: approved-for-contract
approvals:
  data_owner: orders-data-owner
  service_owner: orders-service-team
```

Values are illustrative; watermarks, owner names, and criteria must come from the real environment. Never put credentials, PII, or sensitive payloads in records. If exceptions exist, specify scope and justification instead of merely logging `PASS`.

## 18. Lab: Verifying Before Deleting Old Schema

An e-commerce platform migrates data from `customer_name` to `buyer_name` in table `orders`. App N+1 reads `buyer_name`, while for the first 14 days it dual-writes both columns so N can roll back. Backfill reports complete. Some old workers run weekly and a financial report runs on the first of each month. The database uses CDC to an analytics system.

The dashboard currently shows:

| Indicator | Result |
| --- | --- |
| Source and target total rows | Equal |
| Rows with null `buyer_name` | 12 |
| Anti-join on `order_id` | 0 missing, 0 extra |
| Chunk checksums | 99.98% chunks match |
| CDC lag | 3 seconds |
| CDC apply errors | 2 unresolved errors |
| `customer_name` query telemetry | None in 48 hours |
| Old workers | Scheduled weekly |
| Financial report | Runs on the 1st of the month |

Answer:

1. Are conditions met to drop `customer_name`? Why are equal row totals insufficient?
2. How should the 12 null `buyer_name` rows be classified?
3. What do 0 anti-join diffs and 99.98% checksums tell us; how should mismatched chunks be handled?
4. How do the two CDC apply errors affect the Contract decision?
5. Is 48 hours of zero old-column telemetry enough to prove no readers remain?
6. How must weekly workers and the 1st-of-month report be verified?
7. Restate data, compatibility, rollback, and approval gates before Contract.
8. If after Contract the report is discovered to still need `customer_name`, which recovery options should be considered?

### Reference Guidance

Do not drop `customer_name` yet. Equal counts only prove total row quantity, not matching values. The 12 null rows must be classified by rule: were old values legitimately null, can mapping yield null, or did backfill miss them? Mismatched checksum chunks must be bisected and compared by key and field to find canonicalization bugs or genuine data drift; never ignore 0.02% merely because the rate looks small.

The two CDC apply errors must be investigated and resolved or covered by an approved impact assessment. A 3-second CDC lag does not prove zero apply errors. Forty-eight hours of telemetry fails to cover weekly workers and the monthly report. Inventory owners, inspect code/configs, and wait through appropriate execution cycles; proactively test the report against the new schema as well.

Before Contract, require all valid rows mapped, mismatched chunks explained, CDC error-free, workers/reports migrated or past support windows, rollback window closed, and data/service owners approved. If a legacy report is found dependent post-Contract, evaluate restore/forward-fix and restoring needed logic; never simply recreate an empty column since historical values may no longer exist to populate it.

## 19. Pre-Contract Schema Contraction Checklist

### Data

- [ ] Canonical source, snapshot/watermark, and table/partition scope defined.
- [ ] Counts reconciled by partition/tenant/status.
- [ ] Anti-joins show zero missing/extra records outside approved exceptions.
- [ ] Chunked checksums/diffs match or all discrepancies are explained.
- [ ] Nulls/defaults, duplicates, orphans, and value domains checked.
- [ ] Business invariants and financial aggregates pass.
- [ ] Data type, timezone, precision, and semantic mappings verified.

### Backfill and Sync

- [ ] All batches complete; retries/errors and checkpoints recorded.
- [ ] Backfill is safe to rerun and does not overwrite newer data.
- [ ] Dual-write mismatches reconciled.
- [ ] CDC/replication caught up to final watermark; zero unresolved apply errors.
- [ ] Sequences/identities, indexes, constraints, triggers, views, and permissions verified.

### Compatibility and Rollback

- [ ] Zero old readers/writers, workers, CronJobs, reports, or integrations depend on old structures.
- [ ] Old client windows, queue retention, and batch schedules accounted for.
- [ ] Version N is no longer a rollback target or is proven to run on the new state.
- [ ] Backup/restore or forward-fix/reconciliation rehearsed.
- [ ] RPO/RTO, owners, and approvers confirmed.

### Contract and Post-Check

- [ ] Contract decision record and evidence exist for every gate.
- [ ] Contract migration runs separately with explicit timing and owner.
- [ ] Post-Contract smoke tests and query/schema error checks executed.
- [ ] Dashboards, alerts, and docs updated; no references to old structures remain.
- [ ] Post-migration monitoring and late-drift remediation plan in place.

## 20. Operational Principles to Remember

Schema contraction is the final step of a migration, not something triggered automatically when backfill reports done. Before removing old structures, prove data completeness and accuracy across multiple checks: scoped counts, anti-joins, checksums, constraints, and business invariants. When data continues mutating, use consistent snapshots or watermarks to avoid comparing different timestamps.

Next, verify zero old readers/writers remain, including scheduled workers, reports, offline clients, and replayable messages. Close the rollback window intentionally, ready recovery plans, and record evidence with approvers. Run Contract only once every gate passes; afterward, keep monitoring to catch lingering legacy dependencies or late-surfacing discrepancies.
