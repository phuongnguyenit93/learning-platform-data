# Designing Tests for Migrations and Legacy Data

Data migration moves information from a legacy structure, system, or version into a new model. A migration may rename fields, change data types, restructure relationships, alter state representations, adjust default rules, or split records. Consequently, migration testing must verify two things simultaneously: target data conforms to the new model, and the business meaning of source data is preserved according to agreed transformation rules.

A migration completing without errors is not guaranteed to be correct. Records can be skipped, relationships can point to the wrong target, values can be truncated or rounded, legacy statuses can be mis-mapped, and data valid in the old model may violate the new model. Conversely, pre-existing bad data may need to be preserved, quarantined, or transformed under explicit policy rather than silently dropped.

This lesson explains how to design tests for migrations and legacy data. The focus is on defining the transformation contract, building representative datasets, verifying mappings and integrity, reconciling before and after migration, evaluating rerunnability and recovery, controlling cutover, and capturing evidence traceable to requirements and risks.

## 1. Data Migration and Testing Objectives

Data migration transfers data from an old source into a target structure or system. Sources may include:

- An earlier version of the same application.
- A database with a legacy schema.
- A system being replaced.
- Export files from a partner system.
- Data warehouses or intermediary services.
- Multiple sources consolidated into a new model.

Migrations can range from schema changes within a single database to moving data across systems, formats, and storage layers. Complexity depends on volume, data quality, relationship count, permitted downtime, and how applications access data during transition.

### 1.1. Primary Testing Objectives

A migration test suite must answer:

1. Which source data falls within the migration scope?
2. Which target field does each source field map to?
3. Which values are preserved as-is, normalized, recalculated, or excluded?
4. How are missing, null, malformed, or duplicate data handled?
5. Are relationships between records preserved?
6. Do record counts and business metrics reconcile before and after?
7. Can the migration rerun safely after an interruption?
8. Can the system recover or resume if a step fails?
9. Are old and new applications compatible during transition?
10. Is there proof of why each record was migrated, excluded, or quarantined?

### 1.2. Common Failure Categories

| Failure Category | Example | Consequence |
|---|---|---|
| Data loss | Skipping records on a source page | Missing profiles or transactions |
| Wrong mapping | Mis-mapping status codes | Broken business workflows |
| Precision loss | Converting decimal to float | Wrong monetary values, balances, or rates |
| Data truncation | String longer than target column limit | Lost information |
| Time errors | Converting UTC to local time twice | Shifted dates or timestamps |
| Broken relationships | Foreign key pointing to wrong record | Inconsistent linked data |
| Bad defaults | Assigning one default to all missing fields | Altered business meaning |
| Duplicate data | Re-running job creates new records | Duplicated profiles or transactions |
| Dropped bad records | Records dropped without explanation | Unauditable or unrecoverable losses |
| Premature cutover | New app reads before data is ready | Users see missing or stale data |

Migration testing is not merely testing a transformation script. It tests the end-to-end pipeline from source, rules, jobs, and target data through how the application reads and writes migrated records.

## 2. Defining Scope and the Migration Contract

Before creating test data, determine precisely what the migration changes. Never infer rules purely from column names or schema definitions.

A migration contract should specify:

- Data sources and source versions.
- Target schema version.
- List of tables, collections, topics, or files in scope.
- Field-by-field mappings.
- Transformation and normalization rules.
- Handling of missing, null, invalid, and duplicate data.
- ID generation and referential key preservation rules.
- Relationship-dependent migration ordering.
- Handling of unmigratable records.
- Completion criteria and reconciliation methods.
- Rerun, rollback, or recovery plans.
- Handling of new data arriving during migration.

### 2.1. Building Source-to-Target Mapping Tables

Example legacy learner system:

| Source Field | Target Field | Rule |
|---|---|---|
| `learner_code` | `student_id` | Preserve after uniqueness check |
| `name` | `full_name` | Normalize whitespace per rules |
| `dob_text` | `birth_date` | Parse legacy date format |
| `state_code` | `status` | Map via status lookup table |
| `created_time` | `created_at` | Convert to UTC |
| `phone_no` | `phone_number` | Normalize country code if sufficient data |
| `legacy_note` | `note` | Preserve or store in historical note field |

Mapping tables must also account for non-1:1 fields: one source field split into many target fields, multiple source fields merged into one, or target fields derived from multiple sources.

### 2.2. Classifying Transformation Rules

Rules can be grouped as:

- **Copy:** copy values unchanged.
- **Rename:** rename fields while preserving meaning.
- **Type conversion:** convert data types.
- **Normalization:** standardize representation.
- **Derivation:** compute values from one or more source fields.
- **Lookup mapping:** translate legacy codes into new codes.
- **Aggregation:** combine multiple records into one.
- **Split:** divide one record into multiple records.
- **Filtering:** exclude from scope under confirmed rules.
- **Defaulting:** assign policy-approved values when source is missing.
- **Quarantine:** move unprocessable records to isolation for review.

Each category carries its own oracle and risk. Copy compares source and target values; aggregation reconciles sums; split checks counts and links; quarantine checks error reasons and traceability back to source records.

### 2.3. Defining Out-of-Scope Rules

Also state what must not change. Examples:

- Business IDs must remain intact.
- Transaction history must remain retrievable.
- Record ownership must not change.
- Event timestamps must not shift.
- Notifications must not re-fire merely because migration updated records.
- New payments or transactions must not be created.

These invariants detect unintended side effects outside migration goals.

## 3. Designing Test Data from Legacy Data

Test datasets must represent realistic data classes, including both clean records and tricky edge cases. A handful of tidy records rarely exposes migration bugs.

### 3.1. Data Classes to Include

| Data Class | Example | Objective |
|---|---|---|
| Standard records | Complete fields, valid formats | Verify normal conversion flow |
| Missing fields | Missing phone number | Verify absent handling and defaults |
| Null records | Null birth date or note | Verify nullability |
| Empty records | Empty strings, empty lists | Distinguish empty from absent |
| Boundary values | Max-length strings, limit-adjacent numbers | Verify type and column limits |
| Valid legacy values | Deprecated status codes | Verify historical compatibility |
| Invalid values | Unparseable dates | Verify rejection or quarantine |
| Duplicate records | Duplicate keys or content | Verify deduplication |
| Complex relationships | Many children, missing parent | Verify referential integrity |
| Large volumes | Many records or large arrays | Verify batching and performance |
| Multilingual data | Unicode, Vietnamese diacritics | Verify encoding and collation |
| Temporal data | UTC, offsets, daylight saving time | Verify timezones and timestamps |

### 3.2. Building Small Fixtures with Computable Expected Results

Start with a small dataset where testers can calculate target outcomes by hand. Example:

**Source Table `Learner`**

| learner_code | name | state_code | dob_text |
|---|---|---|---|
| L-001 | Nguyen An | A | 2005-03-10 |
| L-002 | Tran Binh | I | 2004-11-02 |
| L-003 | Le Chi | X | null |

Assumed rules:

- `A` maps to `active`.
- `I` maps to `inactive`.
- `X` maps to `archived`.
- Birth date uses ISO date format.
- Names trim leading and trailing whitespace.

Expected target result:

| student_id | full_name | status | birth_date |
|---|---|---|---|
| L-001 | Nguyen An | active | 2005-03-10 |
| L-002 | Tran Binh | inactive | 2004-11-02 |
| L-003 | Le Chi | archived | null |

This small set serves as an oracle for verifying mappings. Once rules are verified, expand to larger volumes to test batching, performance, and reconciliation.

### 3.3. Boundary and Anomalous Data

Do not generate purely random data. Deliberately choose:

- Strings at exact length limits and exceeding limits.
- Negative numbers, zero, minimum, and maximum values.
- Month start/end dates, leap years, and invalid dates.
- Legacy status codes absent from active UI lists.
- Whitespace, tabs, newlines, and combining Unicode characters.
- Numbers with locale-specific thousands separators or decimal marks.
- Duplicate keys differing only in casing.
- References pointing to missing parent records.
- Data created before and after cutover timestamps.

Anomalous data should stem from real source traits or genuine risks. Avoid stuffing irrelevant payloads solely to inflate fixture size.

### 3.4. Data Protection and Reproducibility

Use synthetic or anonymized data. Never place passwords, tokens, sensitive personal information, or unauthorized production copies into test suites.

Each fixture should include:

- Fixture ID.
- Source schema version.
- Description of data classes.
- Rules verified.
- Expected result or oracle calculation method.
- Setup and teardown procedures.
- Checksum or file version if change tracking is needed.

## 4. Verifying Field Mappings and Transformations

Mappings sit at the center of many migration defects. Every field needs tests proving target values accurately reflect source values and rules.

### 4.1. Copy and Rename

For renamed fields, tests must verify:

- Source values remain intact.
- No unintended truncation or normalization.
- Source records match the exact corresponding target records.
- Old fields are not confused with identically named fields in other tables.

Do not compare only total record counts. Two tables can match in count while data is misjoined across keys.

### 4.2. Type Conversion

For example, legacy `age` is a string while target is an integer.

| Source Value | Expected |
|---|---|
| `"18"` | Converted to `18` |
| `"0"` | Converted to `0` if domain allows |
| `"-1"` | Rejected or handled per age rule |
| `"18.5"` | Rejected or converted per specification |
| Empty string | Apply rule for empty strings |
| `null` | Preserve `null` or apply policy |
| `"eighteen"` | Quarantine or report data error |

Never guess parsing semantics when multiple interpretations exist. For instance, `"1,234"` could mean one thousand two hundred thirty-four or a decimal in another locale. Source formatting rules must be explicit.

### 4.3. Lookup Mapping for Status Codes

Legacy status codes typically map to new enums. Test every code present in historical data, including retired codes.

| Old Code | Target Status | Rule |
|---|---|---|
| A | active | Direct mapping |
| I | inactive | Direct mapping |
| P | pending | Direct mapping |
| X | archived | Preserve historical meaning |
| U | unknown | Quarantine or use business-defined state |

Do not map unknown codes to `active` or a high-impact default. Unknown values require an approved, traceable policy.

### 4.4. String Normalization

If migration trims, normalizes Unicode, or changes casing, test:

- Leading and trailing whitespace.
- Consecutive internal spaces.
- Vietnamese diacritics in precomposed vs. decomposed Unicode forms.
- Special characters.
- Empty strings resulting from trimming.
- Case-insensitive comparison rules.
- Whether two distinct business values collide after normalization.

Avoid normalizing identifiers if doing so merges distinct values. Specify clearly which fields are normalized and how collisions are resolved.

### 4.5. Mapping Multiple Sources into One Field

A target field may derive from several source fields, e.g., `full_name` combined from `given_name` and `family_name`.

Tests should cover:

- Both fields populated.
- One field null.
- One field empty.
- Both null.
- Whitespace or separators.
- Unicode.
- Target length limits.
- Malformed formatting in one source field.

Expected results must specify concatenation, trimming, delimiters, and missing-part handling. Never let outcomes implicitly depend on column order or locale.

## 5. Data Preservation and Integrity

Migrations must ensure critical data is not lost, duplicated, or altered in meaning.

### 5.1. Record Count Verification

Comparing source and target counts works only when 1:1 preservation is expected.

With filtering, merging, splitting, or quarantining, reconcile per bucket:

\[
N_{source} = N_{migrated} + N_{quarantined} + N_{excluded}
\]

This formula applies only when buckets are mutually exclusive and each source record lands in exactly one final bucket. For one-to-many relationships, reconcile by source keys and mapping rules rather than simple totals.

### 5.2. Uniqueness Verification

Business keys requiring uniqueness per contract:

- `student_id`.
- `transaction_id`.
- `external_reference`.
- `email` if required unique by business rules.
- Composite keys such as `tenant_id + legacy_code`.

Tests must verify migration does not create duplicates due to:

- Duplicate source records.
- Case differences.
- Whitespace or normalization.
- Job reruns.
- Multiple batches processing the same record.
- Retries after timeouts.

If the source already holds duplicates, establish explicit handling: keep one record, merge, quarantine, or raise an error. Never silently delete duplicates without business justification.

### 5.3. Referential Integrity

For parent-child relational data, verify:

- Every target foreign key points to the exact parent record.
- No orphan child records exist outside policy.
- Parent records migrate first, or deferred validation is used.
- Many-to-many relationships are preserved accurately.
- Deleting or quarantining a parent has explicit handling for its children.
- Newly generated IDs map consistently across all related tables.

For example, if a learner has multiple course enrollments, tests check not only enrollment counts but also that every enrollment points to the right `student_id` post-ID mapping.

### 5.4. Business Invariants

Properties that must hold post-migration:

- Total balances equal source total balances in scope.
- Paid transaction count remains unchanged.
- Each order has exactly one owner.
- No negative seat counts.
- Invoice line totals match invoice headers per rounding rules.
- Final states do not regress if forbidden by workflow.
- History and audit trails remain linked.

Invariants must derive from requirements and financial/business rules. Do not apply a generic formula if the system includes fees, discounts, adjustments, or rounding.

## 6. Pre- and Post-Migration Reconciliation

Reconciliation compares source and target data to expose missing, extra, or diverging values. It is one of the strongest sources of migration evidence.

### 6.1. Count-Based Reconciliation

Compare:

- Total source records.
- Successfully migrated records.
- Quarantined records.
- Excluded records per policy.
- Unprocessed error records.
- Created target records.

Pin down the measurement snapshot point. If the source keeps accepting writes during migration, counts can shift between measurements. Use consistent snapshots or watermarks.

### 6.2. Aggregate Business Reconciliation

For transactions, compare:

- Total transactions by status.
- Total amounts by currency.
- Total balances by account.
- Total invoices by billing period.
- Transaction counts by day or tenant.

Do not check only system-wide totals. A global sum can balance even if funds shifted between two accounts. Group by sufficiently granular business keys while balancing performance and privacy.

### 6.3. Key and Checksum Reconciliation

Compare individual records by stable keys and meaningful field subsets.

Checksums or hashes can catch subtle changes, keeping in mind:

- Canonicalize field order before hashing.
- Standardize encoding.
- Decide whether dynamic fields like `updated_at` are excluded.
- Clarify whether `null` and absent differ.
- Never replace semantic verification with hashes alone.
- Avoid putting sensitive data into hash reports if small domains allow preimage guessing.

Compare hashes by partition or batch to isolate mismatches, then drill down to individual records.

### 6.4. ID-Set Reconciliation

When IDs are preserved, compare source and target key sets:

- Which IDs exist in both.
- Which IDs are missing at target.
- Which IDs exist only at target.
- Which IDs appear multiple times.
- Which IDs changed or mapped erroneously.

If target IDs are newly generated, maintain a unique, traceable source-to-target mapping table. Never try to infer new IDs by matching non-unique content.

### 6.5. Reconciliation Example

Suppose the source has 10,000 profiles:

- 9,970 migrated successfully.
- 20 quarantined due to unparseable birth dates.
- 10 excluded under expired-data policy.

Results must prove:

\[
10{,}000 = 9{,}970 + 20 + 10
\]

Beyond totals, produce the list of the 20 quarantined IDs and specific reasons. Reporting merely "20 errors" without tracing back to exact records cannot prove completeness or enable remediation.

## 7. Handling Missing, Null, and Historical Bad Data

Legacy data may violate current schemas. Migrations need distinct policies per bad-data class.

### 7.1. Distinguishing Absent, Null, and Empty in Source

Legacy systems may store:

- Columns absent in older versions.
- Columns present as `NULL`.
- Empty strings.
- Whitespace-only strings.
- Sentinel values like `N/A`, `UNKNOWN`, or `-1`.
- Defaults assigned years earlier.

These can carry different meanings. Never blindly coerce all of them to `null` or empty strings.

### 7.2. Transformation Policies

An anomalous data case may be:

- Transformed via approved recovery rules.
- Given a justified default.
- Retained in a legacy field.
- Quarantined for manual resolution.
- Excluded from migration per policy.
- Treated as a migration failure if critical integrity is compromised.

Tests must verify both outcomes and audit traces. When a record is quarantined, retain source ID, reason, timestamp, rule version, and ability to retry once fixed.

### 7.3. Never Silently Fabricate Data

A migration may standardize data, yet every mutation requires an approved rule. For example, replacing invalid birth dates with today's date creates severe data corruption.

When reliable values cannot be recovered, quarantining and reporting errors is safer than guessing. Tests must ensure the migration does not invent data merely to force a batch through.

## 8. Testing Dates, Times, Timezones, and Locales

Temporal data often corrupts during migrations because sources mix local times, UTC, offsets, or timezone-less strings.

### 8.1. Determining Source Time Semantics

Clarify:

- Does the source store UTC or local time?
- Are offsets stored in the data?
- Are timezones inferred from accounts or organizations?
- Are timestamps precise to seconds, milliseconds, or microseconds?
- Are business dates timezone-dependent?
- By what rule are timezone-less values interpreted?

Never assume every offset-less timestamp is UTC.

### 8.2. Temporal Test Cases

- Ordinary timestamps.
- Near-midnight timestamps.
- First and last days of months.
- Leap years.
- Positive and negative offset timestamps.
- Timezone-less data.
- Local times falling within DST transitions where applicable.
- Timestamps outside target type range.
- Malformed date strings.
- Source precision exceeding target precision.

### 8.3. Calendar Dates vs. Absolute Instants

Birth dates or invoice dates may be calendar dates, not timestamps. Converting a calendar date into a UTC timestamp and reading it in another timezone can shift the day.

Distinguish:

- **Date:** calendar day without time-of-day or timezone.
- **Local datetime:** local date and time needing a timezone to resolve an instant.
- **Instant/timestamp:** absolute point in time.
- **Time zone:** regional rules including historical offsets.

Tests must verify that target types and conversions preserve meaning, not just produce similar-looking strings.

### 8.4. Locales and Decimals

Strings like `1,234.56` and `1.234,56` mean different things across locales. Specify source locale and parsing rules.

For money:

- Do not drop decimal digits outside rules.
- Do not change currency units.
- Do not use floating point when decimal precision is required.
- Do not convert exchange rates unless explicitly part of the migration.
- Preserve currency codes alongside amounts.
- Reconcile totals per currency.

## 9. Migration Ordering and Dependency Relationships

Multi-table migrations generally require ordered execution. For instance, parent tables must migrate before child tables when foreign keys are enforced immediately.

### 9.1. Identifying the Dependency Graph

Steps can be modeled as:

~~~text
Organizations
     |
     v
Users
     |
     v
Students
     |
     +------> Enrollments <------ Courses
                    |
                    v
                 Payments
~~~

This illustrates dependencies. Real systems may migrate multiple parent tables first or use ID mapping tables to break circular references.

### 9.2. Testing Pre- and Post-Migration Relationships

- Parent records exist before child creation if constraints require.
- Every foreign key points to the right target ID.
- Many-to-many links are neither dropped nor duplicated.
- Circular references resolve via the chosen strategy.
- Quarantined parents have consistent handling for dependent records.
- Retrying a step does not duplicate relationships.

### 9.3. Batch Ordering and Order Independence

When batches run in parallel, completion order can differ from source order. Tests must verify the final outcome is order-independent unless the contract mandates ordering.

If a child record is processed before its parent's mapping is ready, the system must retry or hold it per design. Never drop order-dependency failures or leave orphan records.

## 10. Batching, Pagination, and High Volumes

Migrations often split data into batches to bound memory, transaction duration, and system load. Batching introduces boundary risks.

### 10.1. Testing Batch Boundaries

For batch size N, test:

- N - 1 records.
- Exactly N records.
- N + 1 records.
- Multiple full batches.
- Partial final batch.
- Empty source.
- Records sitting right on page boundaries.
- Duplicate records spanning two pages.
- Shifting source order when using offset pagination.

In particular, offset pagination can skip or duplicate records if source data mutates during migration. Cursors or consistent snapshots may be necessary depending on the system.

### 10.2. Testing Failed Batches

A batch may:

- Succeed completely.
- Fail completely.
- Partially succeed.
- Time out after writing some records.
- Retry because the worker missed an acknowledgement.
- Run twice concurrently.

Clarify transaction boundaries and commit policies. If a batch partially succeeds, the system must know exactly which records committed and which require retries.

### 10.3. Performance and Resources

Measure:

- Per-batch duration.
- Total migration duration.
- Throughput.
- CPU and memory.
- I/O and lock contention.
- Retry rate.
- Log and quarantine growth.
- Impact on live workloads.

Do not extrapolate production migration times linearly from tiny datasets. Use representative synthetic volumes and environments close to target configuration.

## 11. Idempotency and Rerunnability

Migrations can be interrupted by network failures, timeouts, worker restarts, or infrastructure faults. Good design defines what happens when re-running all or part of a migration.

An idempotent migration means re-running the same step on the same data creates no unintended extra effects and the final state still matches the contract.

### 11.1. Scenarios to Test

- Initial migration run.
- Full rerun after completion.
- Re-running an already completed batch.
- Retrying a timed-out batch.
- Restarting after writing data but before updating the checkpoint.
- Two workers claiming the same partition.
- Re-running after fixing and releasing quarantined records.

### 11.2. Verifying No Duplication

After the second run, verify:

- Target record counts do not grow unexpectedly.
- No new business IDs generated for the same source record.
- Relationships are not duplicated.
- Events or notifications are not re-emitted outside policy.
- Balances or totals are not credited twice.
- Checkpoints accurately reflect processed portions.

If migration uses upserts, verify conflict keys and which fields may update. Faulty upserts can overwrite newer target edits with older source data.

### 11.3. Idempotency Does Not Mean Zero State Changes

Re-running a migration may update checkpoints, audit metadata, or job status. Those updates are valid when specified. The goal is avoiding repeated business effects or data corruption.

## 12. Error Handling, Retries, and Quarantine

Not every record can migrate cleanly. Systems need distinct policies for retryable faults vs. unrecoverable data errors.

### 12.1. Error Classification

| Error Type | Example | Common Handling |
|---|---|---|
| Transient error | Connection drop, rate limit | Bounded retry with backoff |
| Data error | Invalid date, unknown enum | Quarantine or fix per rules |
| Configuration error | Missing mapping table | Halt job and fix configuration |
| Integrity error | Missing parent record | Retry once dependency ready or quarantine |
| Resource error | Out of disk/memory, timeout | Safe stop, recover, and resume |
| Logic error | Wrong mapping or unexpected exception | Halt, investigate, and patch migration |

### 12.2. Quarantine

Quarantine stores records that cannot migrate under current rules for later investigation or remediation. Each quarantined entry should retain:

- Source ID.
- Copy of source data per retention policy.
- Error code.
- Violated field or rule description.
- Migration version.
- Detection timestamp.
- Batch or partition.
- Resolution status.
- Link to retry attempts.

Tests must verify quarantine never loses original data and never miscounts failed records as successfully migrated.

### 12.3. Controlled Retries

Retries suit transient faults only. Invalid data retried with the exact same payload will fail repeatedly.

Tests should check:

- Maximum retry count.
- Backoff intervals.
- Permanent errors not retried if prohibited by policy.
- No duplicates created on retry.
- Job resumes from checkpoint.
- Final error recorded and traceable.

## 13. Rollback, Recovery, and Reversibility

Rolling back a migration can be harder than rolling back code because data has been transformed or the new application has already written new data. Define the strategy before testing.

Common approaches:

- Restore backup or snapshot.
- Run a reverse migration if transformations are reversible.
- Retain source data during the transition window.
- Use mapping tables to restore IDs.
- Apply a forward-fix instead of rollback.
- Restore a single partition or tenant independently.

### 13.1. How Reversible Is a Migration?

Not every transformation is reversible. Examples:

- Splitting `full_name` into `first_name` and `last_name` may not restore exact originals if source data lacks consistent split rules.
- Rounding decimals drops fractional precision.
- Merging records erases original record boundaries.
- String normalization loses original formatting.
- Dropping legacy fields makes values unrecoverable.

If rollback cannot reconstruct exact values, take backups or archive original values in controlled storage.

### 13.2. Rollback Tests

- Snapshots are taken and restorable.
- Restore recovers the exact data version.
- Relationships and constraints remain valid post-restore.
- Application can read restored data.
- Data created after the snapshot is handled per policy.
- Rollback creates no duplicates or dropped transactions.
- Recovery point and scope can be determined precisely.

### 13.3. RPO and RTO

For migrations affecting critical systems, verify:

- **RPO:** maximum acceptable data loss.
- **RTO:** target time to restore service.

These thresholds must come from operational requirements and risk tolerances. Tests should simulate relevant incidents to verify plans meet targets rather than inventing arbitrary numbers.

## 14. Expand-Contract and Transition Compatibility

Major schema changes typically roll out in phases so old and new applications can operate concurrently during transition.

A common pattern is expand-contract:

1. **Expand:** add new structures while retaining old structures.
2. Deploy application capable of reading or writing compatibly.
3. Backfill legacy data into new structures.
4. Verify and switch read paths to the new structures.
5. Stop writing old structures once no consumers remain.
6. **Contract:** remove old structures after confirming safety.

### 14.1. Testing the Expand Phase

- New schema additions leave old applications working.
- Legacy columns or tables remain intact during transition.
- Migration does not break existing queries.
- New defaults and constraints do not break legacy data.
- Consumers unaware of new fields continue functioning per policy.

### 14.2. Testing Dual-Read or Dual-Write

When the application reads or writes both structures, verify:

- Both data sources stay synchronized properly.
- Write failure on one side is handled and recovered.
- Write ordering does not lose updates.
- Retries do not duplicate effects.
- Read preference across phases is enforced.
- Drift between both sides is detectable and repairable.

Dual-writes can leave one side succeeding while the other fails. Tests must simulate single-side failures and verify designed retries, outboxes, reconciliations, or compensating policies.

### 14.3. Testing Contract and Cutover

Before switching read or write traffic:

- Backfill is complete within required scope.
- Reconciliation shows zero unresolved discrepancies.
- New consumers can read target data.
- Legacy writers are controlled.
- Newly arriving data is not missed.
- Monitoring and rollback plans are ready.

Never cut over solely because a job reported success. Gate cutover on data-driven completion criteria and application behavior checks.

## 15. Cutover and In-Flight Data During Migration

The source may continue receiving writes while migration runs. Without a sync strategy, newly created or updated records may miss the target.

Common strategies:

- Freeze writes during a maintenance window.
- Snapshot source then replay post-snapshot changes.
- Change Data Capture (CDC).
- Dual-write during transition.
- Migrate by partition or tenant.
- Sync deltas prior to cutover.

### 15.1. Testing Snapshots and Watermarks

If migration takes a snapshot at time T, define how post-T changes are handled:

- New inserts.
- Updates to existing records.
- Deletes.
- Relationship changes.
- Status transitions.
- Late or out-of-order events.

Watermarks or log sequences must have clear semantics so changes are neither skipped nor replayed erroneously.

### 15.2. Testing Cutover

A cutover test suite should include:

1. Lock in snapshot or watermark criteria.
2. Run full migration.
3. Replay subsequent changes.
4. Reconcile data.
5. Stop or lock legacy writers per plan.
6. Switch readers to the new system.
7. Execute test business operations on the new system.
8. Verify new data continues writing cleanly.
9. Check logs, metrics, and alerts.
10. Verify rollback or forward-fix readiness per plan.

### 15.3. Avoid Ambiguous Dual Sources of Truth

If both old and new systems accept writes without ownership rules, data can diverge. Tests must verify which system is the source of truth at each phase and how conflicts resolve.

## 16. Testing Security and Access Control Post-Migration

Migrations can alter IDs, owners, tenants, or permission structures. Migrating accurate values under the wrong owner is still a critical bug.

Verify:

- Owner IDs map properly.
- Tenant or organization boundaries remain intact.
- Roles and permissions are never escalated.
- Quarantined records are not exposed to ordinary users.
- Deleted or expired data follows retention rules.
- Audit trails remain accessible.
- New IDs never leak cross-tenant data.
- New application read/write permissions align with target data.

### 16.1. Testing Cross-Tenant Access

Seed data for at least two tenants. Post-migration:

- Tenant A reads only A's records.
- Tenant B reads only B's records.
- Records lacking valid tenants are quarantined or handled per rules.
- Child relationships never cross-link into another tenant.
- Search, exports, and reports all honor scope.

Do not test only detail-view APIs. List, search, statistics, and export endpoints can easily omit tenant filters.

### 16.2. Protecting Sensitive Data

When migrations transfer personal or confidential data:

- Encryption at rest and in transit is preserved.
- Plaintext sensitive data is never logged.
- Access to staging and quarantine is restricted.
- Intermediate files and backups obey retention rules.
- Test data is anonymized.
- Post-cutover permissions are no broader than intended.

## 17. Multi-Level Migration Testing

Not every issue shows up at a single test level. Divide coverage across levels:

| Test Level | Scope | Example |
|---|---|---|
| Unit | Mapping or transform functions | Status code `"A"` becomes `"active"` |
| Component | Single migration step | Migrating one table or collection |
| Integration | Multiple tables and dependencies | Migrating learners and enrollments |
| Contract | Schema and consumer/provider APIs | New response preserves required and nullable fields |
| Reconciliation | Full or partitioned datasets | Comparing counts, totals, and IDs |
| Performance | Volume and throughput | Running multiple batches at large scale |
| Recovery | Retry, restart, rollback | Restarting after timeout |
| Cutover rehearsal | Real transition runbook in staging | Snapshot, delta, reader switch |

### 17.1. Unit Tests for Transforms

Transformation functions should have isolated tests on small, deterministic inputs:

- Valid values.
- Boundary values.
- Null and absent.
- Wrong types.
- Legacy enums.
- Rounding.
- Unicode.
- Parse errors.

Unit tests pinpoint mapping bugs rapidly and lower the cost of integration migration runs.

### 17.2. Integration Tests for Relationships

Run against representative source and target schemas to check:

- Primary and foreign keys.
- Transactions.
- Unique constraints.
- Triggers or generated columns if any.
- Batch commits.
- Quarantine.
- ID mappings.
- Post-migration data state.

### 17.3. End-to-End and Rehearsal

A realistic rehearsal exercises coordinated steps: backups, snapshots, migration, delta sync, reconciliation, cutover, and monitoring. Environments need representative scale, configs, and data characteristics.

## 18. Practical Example: Migrating Course Enrollment Data

Suppose the legacy version has tables:

- `OLD_LEARNER`: learner info.
- `OLD_COURSE`: course info.
- `OLD_ENROLLMENT`: course enrollments.
- `OLD_PAYMENT`: payments.

The new version changes:

- `learner_code` becomes `student_id`.
- `course_code` becomes `course_id`.
- `enrollment_status` converts from numeric code to enum.
- `payment_amount` uses exact decimal.
- `created_time` normalizes to UTC.
- One enrollment can have multiple payment records.
- Invalid records move to quarantine.

### 18.1. Mapping Rules

| Source | Target | Rule |
|---|---|---|
| `OLD_LEARNER.learner_code` | `learner.student_id` | Preserve business key |
| `OLD_COURSE.course_code` | `course.course_id` | Preserve business key |
| `OLD_ENROLLMENT.status` | `enrollment.status` | Enum lookup |
| `OLD_ENROLLMENT.created_time` | `enrollment.created_at` | Convert to UTC from source timezone |
| `OLD_PAYMENT.amount` | `payment.amount` | Decimal, preserve precision |
| `OLD_PAYMENT.enrollment_code` | `payment.enrollment_id` | Via ID mapping table |

### 18.2. Test Dataset

Prepare:

- A learner with complete data.
- A learner missing phone.
- A closed course.
- An active enrollment.
- A cancelled enrollment.
- An enrollment with multiple payments.
- A payment with multi-decimal amount supported by source format.
- A record with an unrecognized status code.
- A payment referencing a non-existent enrollment.
- Two records sharing a duplicate business key.

### 18.3. Representative Test Cases

| Test ID | Objective | Expected |
|---|---|---|
| TC-MIG-ENR-01 | Learner mapping | `student_id` preserves `learner_code` |
| TC-MIG-ENR-02 | Active status mapping | Legacy code maps to exact enum |
| TC-MIG-ENR-03 | Cancelled status mapping | Does not become active |
| TC-MIG-ENR-04 | Timestamp conversion | Absolute instant preserved |
| TC-MIG-ENR-05 | Monetary precision preservation | Decimal value not rounded outside rules |
| TC-MIG-ENR-06 | Enrollment with multiple payments | All payments point to exact enrollment |
| TC-MIG-ENR-07 | Unknown status code | Quarantined or handled per approved mapping |
| TC-MIG-ENR-08 | Payment missing enrollment | No invalid foreign key created |
| TC-MIG-ENR-09 | Duplicate business key | Handled per duplicate policy |
| TC-MIG-ENR-10 | Batch rerun | Does not duplicate enrollments or payments |

### 18.4. Detailed Test Cases

**TC-MIG-ENR-05 — Preserving Monetary Precision**

- **Requirement ID:** REQ-MIG-PAYMENT-ACCURACY-01.
- **Objective:** Verify migration preserves payment amounts per decimal rules.
- **Preconditions:** Source record has valid amount; currency and scale are defined; target schema supports required precision.
- **Source input:** A payment whose amount uses decimal places supported by the source.
- **Transformation:** Convert amount to the new system's decimal type.
- **Expected result:** Target value equals source value under approved conversion rules.
- **Assertions:** Compare decimals matching scale and rounding policy; currency code preserved; payment sums reconcile.
- **Evidence:** Source ID, target ID, before/after values, scale rules, and reconciliation output.
- **Defects detectable:** Float conversion, digit truncation, or incorrect rounding.

**TC-MIG-ENR-10 — Batch Rerun Creates No Duplicates**

- **Requirement ID:** REQ-MIG-IDEMPOTENCY-01.
- **Objective:** Verify the same batch can be retried without creating extra business records.
- **Preconditions:** Batch has migrated enrollments and payments; source-to-target key mappings stored; no out-of-batch source changes.
- **Execution steps:** Run batch once, record counts and ID mappings; rerun exact batch; read back target data.
- **Expected result:** Every source record still maps to the exact same target record; counts and relationships do not grow unexpectedly.
- **Assertions:** No duplicate business keys, no duplicate payments, no double-counted sums, and no duplicate side effects outside policy.
- **Evidence:** Batch ID, checkpoint, mapping table, before/after counts, and retry logs.

## 19. Verifying Completeness and Trustworthiness of Results

A migration requires measurable completion criteria. "Job completed" is only an operational signal, insufficient to prove data correctness.

Define completion criteria such as:

- All in-scope partitions processed.
- Every source record holds a terminal state: migrated, quarantined, or excluded.
- No batch remains in an indeterminate state.
- Counts and business sums fall within reconciliation tolerances.
- Zero duplicates outside policy.
- Foreign keys and invariants pass.
- Quarantined items are reported with assigned owners.
- Post-snapshot deltas applied.
- New consumers can read data.
- Monitoring reports no critical errors post-cutover.

### 19.1. Unprocessed Records Must Remain Visible

A proper migration report states more than success counts. It reports:

- Total source records.
- Migrated count.
- Quarantined count.
- Excluded count.
- Transient failures pending retry.
- Unclassified records.
- Reconciliation discrepancies.
- Mapping version and execution timestamp.

Never fold unprocessed records into success or excluded counts to make reports look cleaner.

### 19.2. Discrepancy Thresholds

If rounding conversions or imperfect source data exist, the contract may allow discrepancies within a threshold. Thresholds must be pre-defined, business-justified, and scoped to exact data groups.

For identifiers, balances, or transactions, the threshold may have to be zero. For aggregated metrics or approximations, tolerances may exist. Never apply one blanket tolerance to all fields.

## 20. Common Pitfalls

**Checking only whether the job succeeded:** A zero-error job does not prove data is right. Reconcile counts, keys, values, and invariants.

**Comparing only total record counts:** Matching totals can still mask simultaneous lost and duplicate records. Compare by keys and business groupings.

**Ignoring rare historical data:** Old status codes or formats may still exist. Sample across multiple eras and versions.

**Equating null with empty strings:** Both states can carry distinct meanings. Define source and target rules.

**Inventing defaults for missing data:** Unjustified defaults fabricate corrupted data. Use approved rules or quarantine.

**Ignoring monetary precision:** Values can get rounded or shifted in units. Use decimal types and reconcile per currency.

**Ignoring timezones:** Timestamps can shift hours or change calendar days. Clarify source timezones and test boundaries.

**Overlooking foreign key relationships:** Target tables can have exact row counts while linking wrong targets. Verify ID mappings and referential integrity.

**Skipping retry and rerun tests:** Restarted jobs can duplicate records or double-apply effects. Test idempotency.

**Dropping quarantine audit trails:** Failed records can disappear from workflows. Save IDs, reasons, and reprocessing hooks.

**Rolling back without accounting for new data:** Restoring snapshots can lose post-snapshot edits. Plan delta replay or reconciliation.

**Cutting over before reconciling:** New apps may read missing or wrong data. Gate cutover on evidence.

**Testing only tiny datasets:** A migration passing on a few rows can fail on batch boundaries, timeouts, or large scale. Add scale and recovery tests.

**Discarding ID maps:** New IDs cannot trace back to sources, blocking investigation and reconciliation. Persist unique, protected mappings.

**Skipping post-migration access checks:** Data may bind to wrong tenants or owners. Test access across multiple accounts and scopes.

## 21. Migration Test Design Process

Apply the following process:

1. **Define scope:** list sources, targets, versions, and in-scope data.
2. **Read mapping contract:** document rules per field and relationship.
3. **Define invariants:** pick business properties that must be preserved.
4. **Classify source data:** standard, missing, null, empty, boundary, duplicate, and historical errors.
5. **Create fixtures:** build small datasets with clear expected results.
6. **Verify transforms:** write tests for copy, conversion, lookup, normalization, and derivation.
7. **Verify relationships:** check primary keys, foreign keys, tenants, and many-to-many links.
8. **Design reconciliation:** specify counts, aggregates, ID sets, and checksums to compare.
9. **Test batching:** cover boundaries, pagination, parallelism, and partial failures.
10. **Test retries:** verify idempotency, checkpoints, and resume.
11. **Test recovery:** rehearse backups, rollbacks, or forward-fixes.
12. **Test cutover:** verify snapshots, deltas, writers, readers, and sources of truth.
13. **Test security:** verify owners, tenants, permissions, and sensitive data protection.
14. **Run rehearsals:** use representative data and configurations mirroring real runbooks.
15. **Preserve evidence:** link outcomes to mappings, requirements, migration versions, and risks.

### 21.1. Migration Test Case Template

| Field | Content |
|---|---|
| Test ID | Test identifier |
| Requirement / Mapping ID | Source rule |
| Migration version | Job or script version |
| Source dataset | Fixture or snapshot |
| Source key | Source record key |
| Transformation | Transformation rule |
| Target key | Target record key |
| Preconditions | State and dependencies |
| Expected result | Value or invariant |
| Reconciliation | Count, aggregate, or ID mapping |
| Failure policy | Retry, quarantine, or halt |
| Recovery | Resume or rollback method |
| Evidence | Logs, mappings, outputs, and reports |

## 22. Migration Acceptance Checklist

- Are source and target scopes defined?
- Does every source field have a mapping or explicit exclusion decision?
- Are all historical status codes handled completely?
- Are absent, null, empty, and sentinel values distinguished?
- Do type conversions and precisions have expected results?
- Are Unicode, locales, and timezones tested?
- Are primary keys, foreign keys, and unique constraints valid?
- Are duplicates and orphan records checked?
- Do counts and aggregates reconcile?
- Does every source record reach a terminal state?
- Does quarantine capture reasons and source IDs?
- Are batch boundaries, pagination, and concurrency tested?
- Are retries and reruns idempotent?
- Do checkpoints and resume work after interruptions?
- Have backups, rollbacks, or forward-fixes been rehearsed?
- Do snapshots and deltas avoid missing updates?
- Are old and new applications compatible during transition?
- Are owner and tenant permissions preserved accurately?
- Do logs and reports protect sensitive data?
- Is cutover gated on reconciliation and evidence?
- Are discovered migration defects captured as regression tests?

## Conclusion

Migration test design must verify both data values and business meaning post-transformation. Testers should start from the mapping contract, classify source data, build fixtures with clear expected results, verify type conversions and relationships, and reconcile counts, keys, aggregates, and invariants. Batching, retries, quarantine, rollback, delta sync, and cutover must all be tested explicitly because they can drop or duplicate records even when single-record mappings are flawless. When every record has a tracked outcome, evidence, and link to source rules, teams can evaluate migrations by completeness, integrity, and recoverability rather than merely seeing a job finish successfully.
