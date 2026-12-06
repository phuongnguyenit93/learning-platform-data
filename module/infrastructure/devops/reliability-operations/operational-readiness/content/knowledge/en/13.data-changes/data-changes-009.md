# Verifying Migration Results Before Closing the Observation Window

A migration can complete every step and report success while the migrated data remains wrong. A subset of records may have been skipped, foreign key relationships may no longer hold, values may have been mapped incorrectly, new writes may still target the legacy schema, or backfills may have missed late-arriving updates. Closing the observation window as soon as a job reports finished allows such bugs to surface later during rare user journeys or when reports, reconciliations, and batch jobs run.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, operational readiness covers ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. Verifying migration outcomes before ending the observation window proves that data converted accurately, applications use the new data stably, and residual risks are resolved or explicitly accepted.

This lesson explains how to define migration completion criteria, validate technical and business integrity, reconcile source with target, track backfill/CDC/dual-write streams, verify post-cutover behavior, size the observation window, and make an evidence-based exit decision. The objective is an auditable decision: keep observing, expand cutover, fix errors, roll back, or close the observation window.

## 1. Why a Successful Job Status Is Not Enough

Migrations typically span multiple stages: preparing schemas, transferring data, backfilling, syncing in-flight changes, switching read/write paths, and cleaning up legacy structures. A migration tool can confirm statements executed without confirming business correctness of the data.

Examples:

- The job reports 1 million migrated records, while the source holds 1,002,000 eligible records.
- Source and target row counts match, yet two missing records were offset by two duplicates.
- A currency column migrated with the right data type, yet values shifted scale (e.g., VND vs. thousands of VND).
- Backfill finished at time T1, yet updates between T1 and cutover were never fully applied.
- Parent records migrated while references to target objects or child rows are still missing.
- The new app reads the new schema while an old worker keeps writing to the legacy schema.
- Data migrated cleanly, yet post-cutover queries run much slower and breach SLOs.
- Dashboards look clean because they watch only the main API, while end-of-day reports or reconciliation jobs fail.

Therefore, separate:

- **Migration execution:** transformation steps ran as planned.
- **Data validation:** target data satisfies structural, referential, and business rules.
- **Application validation:** read/write workflows work properly against new data.
- **Operational validation:** performance, alerting, background tasks, backups, and operations remain stable.
- **Migration exit:** exit conditions are met, owners sign off, and enhanced observation closes.

Close the observation window only when evidence exists across every verification layer suited to the migration scope.

## 2. Defining Scope and Success Criteria Before Migration

Outcomes cannot be judged objectively if criteria are invented only after inspecting target data. Prior to running the migration, record scope, transformation rules, baselines, and acceptance thresholds.

### Defining Data Scope

Specify:

- Source system, target system, databases/schemas/tables, or object collections.
- In-scope tenants, regions, partitions, record types, and time ranges.
- Exclusion filters, record statuses, and handling for deleted records.
- Relationships across tables, events, files, metadata, and reference data.
- Source/target schema versions and compatible application versions.
- Baseline capture timestamp and handling for data mutating during migration.
- Data owner, application owner, and result approver.

Define scope with repeatable predicates. If the source mutates continuously, record snapshots, watermarks, log positions, or rules bounding the migration dataset.

### Writing Measurable Success Criteria

Criteria should span multiple layers:

| Category | Example Criteria |
|---|---|
| Scope | All in-scope partitions, tenants, and tables are processed |
| Completeness | Zero eligible records missing at target |
| Uniqueness | Zero duplicates by business key |
| Integrity | Relationships, constraints, and references are valid |
| Transformation rules | Mapped values match approved rules |
| Change sync | CDC/replication lag hits target threshold with zero gaps |
| Application | Critical read/write journeys pass business checks |
| Performance | Latency, throughput, error rates, and saturation meet SLOs |
| Background jobs | Schedulers, workers, reports, and reconciliations complete cleanly |
| Recoverability | Backups, restores, and rollback/forward-fix paths remain viable |
| Operations | Dashboards, alerts, runbooks, owners, and escalations are ready |

Each criterion needs a measurement method, threshold, evidence source, verifier, and action if unmet. Avoid vague criteria like "data looks right" or "system seems stable."

### Distinguishing Zero Tolerance from Acceptable Drift

Some data allows zero discrepancy—such as payment ledgers, balances, access permissions, or primary identities. Derived data may tolerate temporary lag or minor drift if formally approved.

For every exception, document:

- Data category and discrepancy count/value.
- Known root cause or active investigation hypothesis.
- Impact on users, reports, and business obligations.
- Remediation or reconciliation plan.
- Risk acceptor and resolution deadline.

Never loosen thresholds post-migration simply to make results look passing. Data owners and service owners must agree on thresholds before using them as exit criteria.

## 3. Establishing Baselines and Reconciliation Methods

Baselines provide pre-migration reference data and metrics, enabling teams to distinguish migration bugs from normal business mutations while the system stays live.

### Data Baseline

Capture under identical scope and timestamp:

- Record counts by table, tenant, partition, and status.
- Sums or totals for key business fields.
- Distributions by category, status, creation date, and interval.
- Counts of unique keys, duplicates, and invalid records.
- Counts of records lacking valid parent/child links.
- Counts of objects/files and reference metadata.
- Checkpoints, sequences, log positions, or watermarks.
- Deleted, hidden, or out-of-scope records.

For financial data, record counts are never enough. Reconcile monetary totals by currency, status, account, or period, and verify ledger balance rules.

### Operational Baseline

Capture pre-migration health:

- Request rate, throughput, and p50/p95/p99 latency.
- Error rates by endpoint and error category.
- CPU, memory, disk I/O, connection pools, and network.
- Query latency, lock waits, replication lag, and cache hit ratio.
- Queue depth, oldest message age, retries, and dead-letter counts.
- Success rates of scheduled jobs, reports, and reconciliations.
- Current SLI/SLO status and error budget consumption.

Operational baselines surface cases where a migration raises load, shifts query plans, or breaks infrequently used functions.

### Choosing Reconciliation Methods

Combine methods as needed:

- **Count comparison:** compare counts across scope and groupings.
- **Aggregate comparison:** compare monetary sums, quantities, min/max, or business stats.
- **Key reconciliation:** diff source and target key sets for missing/extra rows.
- **Field-level validation:** compare mapped values against conversion rules.
- **Checksums/hashes:** detect content differences across canonicalized datasets.
- **Referential integrity:** validate links across datasets.
- **Sampling:** stratified sampling across category, tenant, status, and time.
- **Business scenario testing:** execute user journeys against migrated data.

Sampling helps catch bugs yet cannot prove the entire dataset is clean. Critical data requires exhaustive checks or reconciliation proving full-scope coverage.

## 4. Verifying Completeness and Uniqueness

### Grouped Count Comparisons

Comparing only grand totals hides offsetting errors across groups. Missing 100 orders in one tenant and duplicating 100 in another still yields matching grand totals.

Group by meaningful dimensions:

- Tenant/customer/account.
- Region or partition.
- Creation date, month, or accounting period.
- Business status.
- Transaction type or asset type.
- Origin or schema version.

Illustrative SQL example:

~~~sql
SELECT tenant_id, status, COUNT(*) AS row_count
FROM source_orders
GROUP BY tenant_id, status;
~~~

Run matching queries against the target at the same snapshot or watermark. When data mutates live, exclude or track records created/updated past the baseline marker separately.

### Finding Missing and Extra Records

Comparing business key sets identifies records present in source but missing in target, or extra in target outside migration scope.

~~~sql
SELECT s.order_id
FROM source_orders s
LEFT JOIN target_orders t ON t.order_id = s.order_id
WHERE t.order_id IS NULL;
~~~

Query in reverse from target to source to spot extra rows. On large tables, reconcile by partition, key range, hash bucket, or checkpointed reconciliation tools to avoid heavy load.

### Checking Duplicates

Define uniqueness by business keys, not merely technical primary keys. Two rows may carry distinct primary keys while sharing an external reference or operation ID.

~~~sql
SELECT external_reference, COUNT(*) AS occurrences
FROM target_payments
GROUP BY external_reference
HAVING COUNT(*) > 1;
~~~

Scope duplicate checks by tenant/domain when identical values are valid across separate scopes. Verify unique constraints are active on the target and were not left disabled after loading.

## 5. Verifying Transformation Rules and Business Integrity

Counts and checksums cannot catch logical mapping errors. Verify approved conversion rules, especially when changing types, units, timezones, status codes, or relational shapes.

### Mapping Verification

For every critical field, document:

- Source name and data type.
- Target name and data type.
- Conversion, normalization, or default rule.
- Handling for nulls, invalid values, and out-of-domain inputs.
- Rounding, precision, timezone, encoding, and locale.
- Input/output examples signed off by the data owner.
- Backward-compatibility rules if old apps still read data.

Common bugs include:

- Converting decimal to floating point, shifting monetary precision.
- Truncating precision or string length.
- Interpreting timestamps in the wrong timezone.
- Incomplete legacy-to-new status mappings.
- Replacing nulls with defaults so missing data masquerades as valid.
- Case or Unicode normalization altering lookup keys.
- Wrong unit or currency scaling.

### Referential Integrity Verification

Verify:

- Foreign keys or logical parent-child relationships.
- References from database rows to objects/files.
- Consistency across orders, payments, refunds, inventory, and ledgers.
- Consistency across users, roles, permissions, and tenants.
- Consistency across event IDs, outbox, inbox, and processing statuses.
- Constraints, indexes, sequences, and default values.

Never assume enabling a constraint suffices. Validate existing data and verify constraints are active rather than left unvalidated.

### Business Reconciliation

Data owners must validate business invariants, e.g.:

- Total debits and credits balance per ledger rules.
- Opening balance, activity, and closing balance reconcile.
- Order totals by status match authoritative reports.
- One payment operation does not link to multiple unintended captures.
- Every invoice maps to the right order and customer.
- No privilege escalation occurred beyond policy.
- Deleted or hidden records obey retention rules.

Reconciliation should be reviewed by domain experts—not solely by the migration script author.

## 6. Using Checksums and Hashes Properly

Checksums/hashes spot divergence between source and target, yet remain valid only when both datasets are canonicalized identically and hashed with the same algorithm.

### Partitioned Hashing Workflow

1. Fix record scope and watermark.
2. Sort deterministically by a stable key.
3. Canonicalize data types, nulls, encoding, timezones, and numeric formatting.
4. Build canonical representations per row or group.
5. Compute hashes per batch/partition.
6. Compare source and target hashes.
7. When mismatched, subdivide partitions to isolate differing rows.

A single table-wide hash tells you something differs without pinpointing where. Partitioned hashes or Merkle trees localize mismatches efficiently.

### Limitations to Understand

- Hashes verify only included fields; omitted fields remain unchecked.
- Inconsistent ordering or canonicalization makes identical datasets produce different hashes.
- Matching hashes do not prove business rules are right if both source and transform share a bad assumption.
- Hashes do not verify relationships outside the hashed dataset.
- On live mutating data, hashing at two timestamps creates false mismatches.

Combine hashes with counts, aggregates, field-level checks, and business invariants.

## 7. Tracking Backfill, CDC, and Dual-Write

Online migrations run while live traffic continues. Updates occurring during backfill must sync so the target does not drift behind.

### Backfill

Backfill moves historical data in batches or partitions. Monitor:

- Processed scope and latest checkpoint.
- Counts succeeded, skipped, and failed.
- Retries and attempt counts.
- Processing rate, ETA, and impact on primary workloads.
- Invalid rows or rows requiring manual remediation.
- Idempotency on batch re-runs.

Completed batches require durable checkpoints and crash-recovery rules. Never mark a batch done before its writes commit.

### Change Data Capture (CDC)

CDC syncs mutations occurring during or after snapshot/backfill. Monitor:

- Source log position or offset.
- Consumer lag and age of oldest unapplied change.
- Events read, applied, retried, skipped, and errored.
- Schema versions and event ordering.
- Duplicates, out-of-order events, and transaction boundaries.
- Log gaps or discontinuous checkpoints.

Zero CDC lag at one instant is insufficient if legacy writers still run or events remain queued. Define source write cutoffs, final watermarks, and confirm every change up to the watermark applied cleanly.

### Dual-Write

Dual-write updates both systems in the same flow, aiding gradual transition at the risk of partial failures where one write succeeds and the other fails.

When dual-writing:

- State which system is the source of truth in each phase.
- Propagate operation/correlation IDs to reconcile sides.
- Track write success/failure independently per target.
- Use retries, outboxes, or reconciliation to fix divergence.
- Never flip source of truth before proving both stores match.
- Define conflict resolution and update ordering rules.

### Cutover Readiness Conditions

Before shifting full traffic, verify:

- Backfill finished the entire scope.
- CDC caught up to the planned cutoff watermark.
- Zero unresolved critical errors or dead-letter items remain.
- Legacy writers stopped or use a verified sync mechanism.
- Reconciliation and business invariants pass.
- New app reads/writes target cleanly via canary.

## 8. Verifying Application Behavior After Cutover

Even when data is exact at cutover, the application may write faulty new records or misinterpret query semantics. Verify read, write, update, and background paths.

### Business Journey Testing

Test critical journeys end-to-end:

- Create, read, update, and delete per policy.
- Search, filtering, pagination, and sorting.
- Multi-step transactions and linked updates.
- Authorization across users, tenants, and roles.
- Async tasks, event consumers, and scheduled jobs.
- Reports, exports, and reconciliations.
- External service integrations.
- Recovery, replay, and error-handling flows.

Do not test solely with one account or clean records. Cover edge cases: nulls, legacy data, timezones, giant tenants, historical records, and rare states.

### Version Compatibility Verification

During expand-and-contract, old and new app versions may coexist. Confirm:

- Expanded schema remains compatible with old versions during rollout if required.
- Old consumers can read data written under the new schema.
- Added, renamed, or removed fields follow proper defaults/compatibility.
- Event contracts and schema registries do not break old consumers.
- Application rollback does not lose data written by the new version.

Never drop legacy columns, indexes, or structures before confirming zero dependent consumers remain and contraction criteria pass.

## 9. Monitoring Performance and Stability Post-Migration

A migration can preserve data accuracy while degrading performance—due to missing indexes, shifted query plans, skewed data distributions, or rising lock contention post-cutover.

### Metrics to Monitor

- Request throughput and p50/p95/p99 latency.
- Error rates by endpoint, operation, and tenant.
- Database query latency, slow queries, lock waits, and deadlocks.
- CPU, memory, I/O, storage, connection pools, and replication lag.
- Cache hit rates, evictions, and hot keys.
- Queue depths, consumer lag, retries, and dead-letter counts.
- Failure rates of jobs, reports, batches, and reconciliations.
- Business journey completion rates.
- SLIs/SLOs and error budget burn rate.

Compare against pre-migration baselines and approved targets. Separate normal load cycles from migration-induced degradation.

### Segmented Monitoring

A bug may hit only one tenant, partition, region, data type, or client version. Aggregate dashboards can hide localized failures.

Segment by:

- Application and schema version.
- Region/zone/cluster.
- Policy-approved tenant or customer tiers.
- Business type and data status.
- Old vs. new read/write paths during transition.
- Partition, shard, or data range.

Bound metric cardinality and protect sensitive data in labels; never place uncontrolled sensitive identifiers in metric labels.

### Alerts During the Observation Window

Alert on:

- Reconciliation mismatches or duplicates exceeding limits.
- Rising backfill/CDC lag or stalled checkpoints.
- Read/write errors on the new schema.
- Elevated 4xx/5xx, timeouts, or latency post-cutover.
- Slow queries, locks, or connection pool saturation.
- Queue backlogs and failed scheduled jobs.
- Periodic report or reconciliation failures.
- Backup failures or missing post-migration recovery points.

Every alert needs an owner and runbook. Alerts help only when responders know how to assess impact, halt expansion, and recover.

## 10. Sizing and Closing the Observation Window

The observation window is the post-cutover period where teams actively verify data, applications, and operations before closing the migration change or standing down heightened support.

Do not pick an observation duration purely from an arbitrary calendar date. Make it long enough to cover cycles likely to surface bugs, such as:

- One or more peak and off-peak load cycles.
- Hourly, daily, or business-cycle scheduled jobs.
- End-of-day reports, reconciliations, or settlements.
- Late-arriving data streams and event replays.
- Cache/TTL or legacy session expirations.
- Infrequent workflows such as refunds, adjustments, or exception handling.

### Exit Criteria

Before starting observation, define exit conditions:

1. Full data scope processed with final checkpoint recorded.
2. Counts, key reconciliation, aggregates, and business invariants meet thresholds.
3. Zero unexplained critical mismatches remain, or approved remediation owners exist.
4. CDC/replication lag and backfill backlog sit stably within limits.
5. Critical read/write flows and background jobs operate cleanly.
6. SLIs/SLOs, latency, error rates, and saturation stay healthy across the window.
7. Zero unresolved migration-related critical alerts or incidents remain.
8. Post-cutover backups/restore points and recovery paths are verified.
9. Dashboards, alerts, runbooks, ownership, and escalations are handed over.
10. Data owner, application owner, and service owner sign off per responsibility.

### Decisions When Criteria Are Unmet

- **Keep observing:** when business cycles are incomplete or signals need longer stability proof.
- **Halt cutover expansion:** when mismatches or bugs could spread if more traffic shifts.
- **Fix and re-verify:** when root cause is known, blast radius is contained, and a fix exists.
- **Roll back:** when data/service risk exceeds limits and a return path remains viable.
- **Forward-fix:** when rollback is unsafe or new writes depend on the new schema; execute a controlled fix.
- **Close with exception:** only when residual risks are documented with owners, deadlines, and authorized risk acceptance.

Never close observation simply because the calendar ran out while exit criteria fail. Equally, avoid dragging observation indefinitely without decisions; assign every gap an owner and review date.

## 11. Rollback, Forward-Fix, and Protecting Post-Cutover Data

Rollback feasibility depends on migration type and whether new writes already hit the target schema.

### Before Significant New Writes

If the target has not accepted unrecoverable writes or changes still reverse-sync safely, traffic can revert to the source per plan. Verify:

- Source remains intact with zero missed changes.
- Writers are stopped or synced to the final watermark.
- Legacy schema remains compatible.
- Actions on the target caused no unrecoverable external side effects.
- Cutback routing and configuration were tested.

### After Target Accepts Writes

Application rollback is not data rollback. If new data exists solely in the target schema, switching back to the source loses updates. You must:

- Identify writes created since cutover.
- Reverse-sync via verified mechanisms if available.
- Reconcile data before switching writers.
- Or keep target as source of truth and apply a forward-fix.
- Maintain backup/PITR recovery paths if corruption occurred.

### Expand-and-Contract

Expand-and-contract reduces compatibility risk:

1. Expand: add schemas/columns/indexes while legacy versions keep running.
2. Deploy: release apps supporting the new schema.
3. Backfill: migrate historical data and sync mutations.
4. Switch: move reads/writes to the new structure.
5. Observe: verify data and behavior.
6. Contract: drop legacy structures only after confirming zero consumers and meeting exit criteria.

Contraction is harder to reverse. Separate it from the main cutover whenever possible and require separate evidence.

## 12. Reconciliation Reporting and Migration Records

A solid report lets reviewers understand scope, outcomes, discrepancies, and decisions without re-running the migration.

### Report Contents

- Migration ID, change record, service, and versions.
- Source, target, schema versions, and scope.
- Baselines, snapshots/watermarks, and cutover timestamps.
- Mapping rules and approved exceptions.
- Counts, aggregates, missing/extra/duplicates, and integrity checks.
- CDC/backfill checkpoints, lag, and remaining errors.
- Application test and business invariant outcomes.
- Pre/post SLIs/SLOs, latency, error rates, and saturation.
- Alerts, incidents, and actions during the observation window.
- RPO/RTO, backup points, and recovery status.
- Per-item exit criteria marked `PASS`/`FAIL`/`EXCEPTION`.
- Verifiers, approvers, and sign-off timestamps.

### Migration Verification Record Template

~~~yaml
migration:
  id: "<change-or-migration-id>"
  service: "<service-name>"
  source_version: "<source-schema-or-release>"
  target_version: "<target-schema-or-release>"
  cutover_at: "<timestamp>"
scope:
  datasets:
    - "<table-or-collection>"
  tenants_or_partitions: "<scope-reference>"
  watermark: "<snapshot-or-log-position>"
validation:
  row_counts: "<result-reference>"
  missing_extra_keys: "<result-reference>"
  duplicate_check: "<result-reference>"
  aggregates: "<result-reference>"
  business_invariants: "<result-reference>"
  checksum: "<result-reference-or-not-applicable>"
  cdc_lag: "<measured-value>"
observation:
  started_at: "<timestamp>"
  ended_at: "<timestamp-or-pending>"
  slo_status: "<pass-fail-reference>"
  incidents: "<incident-reference-or-none>"
exit:
  criteria_status: "<pass-fail-exception>"
  open_gaps:
    - owner: "<team>"
      action: "<remediation>"
      due_date: "<date>"
  data_owner_approval: "<reference>"
  service_owner_approval: "<reference>"
~~~

Replace placeholders with real results and references. Never include secrets, personal data, or sensitive payloads in reports; use IDs and access-controlled links.

## 13. Sign-Off Roles and Responsibilities

Closing a migration is a joint decision. The script operator should not single-handedly sign off all dimensions if they do not own the data or business functions.

| Role | Responsibility |
|---|---|
| Migration lead | Coordinates plan, checkpoints, cutover, issues, and reporting |
| Data owner | Verifies scope, mappings, integrity, and business invariants |
| DBA/data platform | Verifies schemas, constraints, logs, replication, and DB performance |
| Application owner | Verifies read/write journeys, version compatibility, and background tasks |
| Service owner | Evaluates SLIs/SLOs, user impact, and readiness decisions |
| Operations/on-call | Monitors dashboards/alerts, executes runbooks, and logs incidents |
| Security | Verifies permissions, audits, sensitive data protection, and access control |
| Change authority | Approves cutover, rollback/forward-fix, and observation closure |

For any exception, name the risk-accepting authority by role alongside scope and deadline. Never treat silence or lack of response as approval to close a migration.

## 14. Example: Verifying an Order Migration Post-Cutover

Suppose an order service migrates from a legacy database to a new database. Backfill finishes, CDC syncs mutations, and read traffic switches to the target. On day one, the order creation API looks normal, yet end-of-day reports show lower order revenue totals than baseline for certain tenants.

The team responds:

1. Freeze the current cutover state and do not drop the source schema.
2. Group reconciliation by tenant, creation date, and order status.
3. Compare source and target order ID sets at the finalized watermark.
4. Discover orders with valid currency codes whose `amount` values were scaled wrongly by decimal conversion rules.
5. Determine affected order counts and time windows; inspect linked payment ledgers and invoices.
6. Data owner approves the fix rule; migration lead builds an idempotent patch with auditing.
7. Test on a data copy, reconciling monetary totals and invariants.
8. Apply the patch in batches and re-verify the entire affected scope.
9. Observe another full reporting cycle and verify SLIs/SLOs alongside background jobs.
10. Close observation only when all exit criteria pass and owners sign off.

Had the team checked only total order counts, the migration would have been marked successful despite wrong monetary values. Business reconciliation by currency, tenant, and reporting cycle caught the bug before closing observation.

## 15. Using Outcomes in Operational Readiness Review

ORR must confirm the migration not only finished technically, but left an operable and recoverable production state.

### Data Questions

- Are scope, watermarks, and baselines reproducible?
- Were counts, missing/extra keys, duplicates, and aggregates checked by group?
- Are mappings, precision, timezones, nulls, and business statuses verified?
- Do referential integrity, ledgers, and business invariants pass?
- Have CDC/backfill caught up with zero remaining gaps?

### Application and Operations Questions

- Have critical read/write flows and background jobs run on the target data?
- Were old and new app versions compatible during rollout?
- Are SLIs/SLOs, latency, error rates, and saturation stable relative to baseline?
- Are alerts, dashboards, runbooks, and ownership ready?
- Do backups/restores and rollback/forward-fix paths remain viable?

### Exit Decision Questions

- Did the observation window span necessary business cycles?
- Do all exit criteria `PASS`, or carry approved exceptions?
- Do remaining mismatches, incidents, and gaps have owners and deadlines?
- Have data owner, application owner, and service owner signed off?
- Is there a gated plan to contract legacy structures and clean up migration resources once eligible?

If critical drift remains, CDC is not finalized, periodic jobs have not run, or recovery evidence is missing, extend observation or adjust the plan instead of closing by calendar alone.

## 16. Pre-Exit Checklist

Before closing a migration change:

- [ ] Scope, source, target, schema versions, and watermarks are documented.
- [ ] Pre-migration data and operational baselines are comparable.
- [ ] Counts are compared by tenant, partition, status, and time window.
- [ ] Missing, extra, and duplicate keys are checked.
- [ ] Mappings, precision, timezones, nulls, and defaults are verified.
- [ ] Referential integrity and business invariants pass approved criteria.
- [ ] Checksums/hashes are scoped properly with consistent canonicalization.
- [ ] Backfill checkpoints and CDC lag meet cutoff criteria.
- [ ] Dual-write mismatches and legacy writers are resolved.
- [ ] Read/write paths, jobs, reports, and reconciliations work properly.
- [ ] SLIs/SLOs, latency, error rates, and saturation remain stable throughout observation.
- [ ] Zero unresolved critical incidents or alerts remain.
- [ ] Backups/restore points and rollback/forward-fix plans are verified.
- [ ] Migration report lists `PASS`/`FAIL`/`EXCEPTION` and evidence per criterion.
- [ ] Data owner, application owner, and service owner signed off.
- [ ] Legacy structures will be contracted/removed only after conditions are met under a separate change.

## Conclusion

Closing a migration is an evidence-based decision spanning data, application behavior, and operability. Job statuses and row counts are only partial signals; teams must reconcile missing/extra/duplicate keys, mappings, data relationships, business invariants, change synchronization, read/write behavior, and post-cutover SLIs/SLOs.

The observation window must cover cycles capable of surfacing bugs and rely on pre-agreed exit criteria. Once critical criteria pass, residual deviations carry explicit approvals, and backups/recovery and runbooks are ready, owners can sign off and close the migration cleanly. If evidence falls short, keep observing, remediate, or trigger rollback/forward-fix per actual data state.
