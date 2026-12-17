# Retention Policies, Archiving, and Data Purging

## Learning Objectives

After this lesson, learners can:

1. Explain the data lifecycle from creation, active use, retention, and long-term archiving through deletion or secure destruction.
2. Distinguish retention, archiving, backup, and purging.
3. Identify the start trigger for retention periods, data owners, usage purposes, and handling rules for each data group.
4. Design workflows to move old data to archives, verify readability, and control access permissions.
5. Perform controlled data purging using partitioning, batched deletion, or mechanisms suited to the DBMS.
6. Recognize the impact of foreign keys, copies, replicas, WAL, CDC, backups, and legal hold requirements on deletion.
7. Verify that data has been archived or removed according to policy with operational evidence.

This lesson belongs to the **Data Lifecycle** chapter of the DATABASE_FUNDAMENTALS module. Databases should not keep all data forever by default. Data should be retained long enough to serve business, operational, auditing, and applicable obligations; afterward, it should be moved to an appropriate storage tier or removed in a controlled manner.

SQL examples focus on PostgreSQL. Durations in illustrative tables are solely for explaining policy design; actual retention periods must be determined by the organization based on purpose, contracts, legal requirements, and risk assessments.

## 1. What Is the Data Lifecycle?

A record may be created when a user registers, a transaction occurs, a support ticket is submitted, or a device emits an event. Initially, data is accessed frequently. Over time, access frequency drops; data may still need to be kept for lookup, reporting, investigation, or retention obligations. Eventually, when no valid purpose remains, data should be deleted or destroyed according to procedure.

General lifecycle:

```mermaid
flowchart TD
    A["Creation and collection"] --> B["Active data"]
    B --> C{"Frequent access still needed?"}
    C -->|"Yes"| B
    C -->|"No, but retention purpose remains"| D["Archive / long-term storage"]
    D --> E{"Obligations or legal hold remain?"}
    E -->|"Yes"| F["Retain within approved scope"]
    F --> E
    E -->|"No, expired"| G["Purge / secure destruction"]
    B --> H{"Retention purpose ended?"}
    H -->|"Yes"| G
    H -->|"Not yet"| B
```

The lifecycle should be designed as a conditional workflow, not merely a periodically scheduled DELETE statement.

### 1.1. Four Concepts to Distinguish

| Concept | Meaning | Goal |
|---|---|---|
| **Retention** | Defines how long data is kept and from which starting milestone. | Keep necessary data without retaining indefinitely. |
| **Archive** | Moves infrequently accessed data to a suitable storage tier, potentially cheaper or optimized for long-term storage. | Maintain lookup or recovery capability when needed. |
| **Backup** | Creates copies to recover from loss, error, or incidents. | Restore systems and data. |
| **Purge** | Removes data from systems and copies per policy. | End retention when no purpose or obligation remains. |

Archiving is not synonymous with backing up. Archiving is part of long-term data management strategy; backing up is a recovery mechanism. An old backup does not automatically serve as a searchable archive, and an archive does not replace operational backups.

## 2. Why Are Retention Policies Needed?

Keeping data too long introduces multiple costs and risks:

- **Cost:** increases database size, backups, storage, data transfer, and maintenance duration.
- **Performance:** larger tables can increase query, index, vacuum, replication, and backup overhead.
- **Security:** sensitive data existing longer provides a larger target if an account or system is compromised.
- **Privacy:** keeping data longer than needed may exceed the original collection purpose.
- **Operations:** stale, duplicate, or poorly sourced data complicates quality control and recovery.
- **Auditing:** without clear rules, the organization struggles to explain why data was kept or deleted.

Conversely, deleting too early can destroy transaction history, audit evidence, incident investigation capability, or data needed for legitimate operations. Good policies balance both sides.

## 3. Designing a Retention Policy

Policies should be defined by **data category and usage purpose**, not just table names. One table may contain multiple types of data with different lifetimes; one type of data may also be replicated across multiple systems.

### 3.1. Questions to Answer

For each data category, determine:

1. Why was the data collected?
2. Who is the business owner and who is responsible for operations?
3. What milestone starts the retention clock: creation date, transaction completion date, account closure date, or contract end date?
4. How long is the retention period and on what basis was it approved?
5. During that time, does the data need fast access or only on-demand retrieval?
6. When expired, is the data archived, deleted, or anonymized?
7. Are legal obligations, disputes, or legal holds currently active?
8. Which copies also hold the data: replicas, caches, search indexes, data warehouses, exports, logs, and backups?
9. How is completion verified and what evidence is recorded?

### 3.2. Sample Policy Table

| Data Category | Retention Start Milestone | Post-Expiration Action | Owner |
|---|---|---|---|
| Expired login sessions | Expiration or revocation time | Delete after a short operational buffer | Application team |
| Routine application logs | Log recording time | Delete or aggregate after approved period | Operations team |
| Old business events | Event date or period close date | Move to archive, then purge on schedule | Product/data owner |
| Transaction records | Completion date or applicable regulatory milestone | Keep per approved schedule; archive if rarely accessed | Finance/business |
| Test data | End of testing date | Delete or aggregate/anonymize | Project team |
| Backups | Backup creation date | Expire and remove per backup lifecycle | DBA/infra team |

The rows above illustrate policy structure only and do not prescribe legal retention periods. For example, operational logs and transaction records typically have different purposes, owners, and retention bases; do not apply one blanket duration to both.

### 3.3. Choosing the Right Starting Milestone

"Keep for 2 years" is unclear without specifying 2 years from what date.

For example:

- Sessions: measured from expires_at.
- Orders: measured from completion date or complaint-handling cutoff per policy.
- Customer profiles: measured from when the service relationship ends if that is the approved milestone.
- Logs: measured from recording time.
- Dispute records: measured from case closure milestone and related timeframes.

Do not use created_at as the baseline for all data types if business rules require measuring from another event. The starting milestone must be stored or deterministically derivable, explainable, and testable.

### 3.4. Example of an Operational Rule

Suppose an organization approves a policy for technical events:

- Detailed events are accessible online for 90 days from occurred_at.
- After 90 days, events are exported to an encrypted archive with a manifest and checksum verification.
- Detailed rows in the database are purged once the archive is verified successful.
- The archive is retained for an additional duration approved by the data owner.
- When archive retention expires and no legal hold applies, archived data is deleted per storage policy.

This example illustrates workflow steps; it is not a recommendation to keep logs for 90 days for every organization.

## 4. Classifying Data Before Archiving or Deletion

Not all data shares the same sensitivity and long-term value. Data can be classified by:

- **Purpose:** operational, transactional, analytical, support, security, auditing.
- **Sensitivity level:** public, internal, confidential, personal data, or specially controlled data.
- **Access frequency:** frequent, periodic, rare, or on-demand only.
- **Reproducibility:** whether it can be recomputed from other sources.
- **Required integrity:** whether provenance, ordering, signatures, or change history must remain intact.

For instance, a cache table can be rebuilt and usually needs no long-term archive. Completed transaction records may need full historical retention. Logs containing tokens or personal content should be minimized at collection time rather than waiting for the purge step.

### 4.1. Anonymization and Pseudonymization Are Not Identical

- **Anonymization:** transforming data so individuals are no longer reasonably identifiable within the usage context and reasonably linkable auxiliary data sources.
- **Pseudonymization:** replacing direct identifiers with another code, yet still allowing re-linkage if a mapping table or additional information remains.

Pseudonymized data can still be personal data and still requires protection. Removing names or emails from a table does not guarantee anonymization if remaining attributes can identify an individual.

Anonymization can be an option for long-term analytical data when direct identifiers are no longer needed. However, methods must be assessed for re-identification risk before substituting for deletion.

## 5. Archiving: Long-Term Readable Storage

Archiving moves infrequently accessed data to a storage tier better suited for long-term retention. The goal is not merely reducing database size, but retaining the ability to understand, verify, and use data months or years later.

### 5.1. Storage Tiers

| Tier | Characteristics | Use Case |
|---|---|---|
| Online / hot | Low latency, frequent queries, relatively high cost. | Data actively serving applications. |
| Warm | Accessible, tolerates higher latency. | Periodic reports, infrequent lookups. |
| Cold archive | Lower storage cost, slower retrieval or requires restore procedure. | Long-term history, rarely read records. |

Not every system needs all three tiers. Choose based on access frequency, acceptable recovery time, cost, and integrity requirements.

### 5.2. Archives Must Preserve Context

A standalone data file may be useless if readers do not know its structure and meaning. Each archive package should include metadata or a manifest containing:

- Dataset name, table, or data scope.
- Covered time range and filter predicates.
- Export timestamp, timezone, and date/time formats.
- Schema version, data types, and column descriptions.
- Record count and total size.
- File format, encoding, compression, and reading instructions.
- Checksum for integrity verification.
- Data classification, archive retention period, and owner.
- Reference to the recovery procedure or tooling.

For long-term formats, prefer widely supported formats with clear schemas that do not depend on obsolete applications. CSV is portable but needs a manifest to preserve data types, encoding, NULL conventions, and timezones. Parquet or similar columnar formats suit many analytical workloads, yet still require maintaining schema and reader tools.

### 5.3. Protecting Archives

- Encrypt in transit and at rest.
- Authorize access by identity, purpose, and dataset scope.
- Separate archive read permissions from archive delete permissions.
- Maintain audit logs of access and administrative actions.
- Use versioning or object lock when tampering/unauthorized deletion must be prevented during approved retention.
- Verify checksums after writing and periodically.
- Perform real restore tests; do not rely solely on upload-success notifications.
- Manage encryption keys and key retention periods compatibly with archive lifetimes.

If an archive must be kept longer than the lifetime of a decryption key, plan for key preservation or rotation. Losing keys can leave data intact yet unreadable.

## 6. Safe Archiving Process

Do not delete source data immediately upon starting an export. A reliable process may include:

1. **Identify dataset:** use approved policy timestamps and predicates.
2. **Capture consistent scope:** establish a snapshot or watermark to know exactly which rows belong to the archive batch.
3. **Export data:** write files or datasets in the archive store.
4. **Generate manifest:** record schema, time range, row count, size, and checksums.
5. **Verify:** test reading, compare row counts and checksums, and inspect representative records.
6. **Mark archive status:** record the verified batch, timestamp, location, and owner.
7. **Purge source:** delete source data only after archive verification and legal hold checks pass.
8. **Monitor:** record counts archived/purged, errors, duration, and next scheduled run.

If export fails or verification does not pass, keep source data and reprocess the batch. The workflow should be safely re-runnable without creating duplicate archives or deleting the wrong rows.

### 6.1. Example Exporting a Data Range in PostgreSQL

Suppose an events table:

```sql
CREATE TABLE su_kien (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    occurred_at TIMESTAMPTZ NOT NULL,
    loai_su_kien TEXT NOT NULL,
    payload JSONB NOT NULL,
    PRIMARY KEY (id, occurred_at)
);
```

A query selecting a closed monthly range:

```sql
SELECT
    id,
    occurred_at,
    loai_su_kien,
    payload
FROM su_kien
WHERE occurred_at >= TIMESTAMPTZ '2025-01-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2025-02-01 00:00:00+00'
ORDER BY occurred_at, id;
```

With psql, you can export query results to a client-side file using the COPY meta-command:

```text
\copy (SELECT id, occurred_at, loai_su_kien, payload FROM su_kien WHERE occurred_at >= TIMESTAMPTZ '2025-01-01 00:00:00+00' AND occurred_at < TIMESTAMPTZ '2025-02-01 00:00:00+00' ORDER BY occurred_at, id) TO 'su_kien_2025_01.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
```

This is an illustrative export step, not a complete archive pipeline. In production, generate a manifest, compute checksums via storage tools, verify readability, and record watermarks/snapshots. If data is still backfilled into older periods, implement a period-closing lock or reconciliation step before purging.

## 7. How Do Backups Differ from Archives?

Backups serve to restore a system to a consistent point in time or state after an incident. Archives serve long-term historical retention and selective retrieval.

| Criterion | Backup | Archive |
|---|---|---|
| Goal | Recover after failure or data loss. | Retain infrequently accessed data long-term. |
| Scope | Usually entire database, cluster, volume, or scheduled dataset. | Usually selected dataset, table, partition, or records. |
| Access method | Restore into a recovery environment before reading. | Readable directly or via archive tools. |
| Cycle | Driven by RPO/RTO and backup policy. | Driven by retention policy of each data group. |
| Deletion | When backup retention expires or via backup lifecycle management. | When archive retention expires or no retention basis remains. |

A backup may still contain data already purged from the primary database. That does not automatically mean the purge failed; backups have their own lifecycle and must be controlled so data does not persist indefinitely. While a backup remains valid, restrict access and use it only for approved recovery purposes; do not treat backups as a routine business lookup source. Upon expiration, backups and related copies must be removed on schedule.

### 7.1. Backup Restores Can Resurface Old Data

Suppose:

1. A customer requests data deletion.
2. The primary database executes the purge.
3. One week later, the system is restored from a backup created before the purge.

Without post-restore handling, old data can reappear. Therefore, the system needs one of the appropriate mechanisms:

- Re-apply active deletion requests after restore.
- Maintain a minimal deletion ledger/tombstone store protected independently of the restored backup.
- Re-sync deletion state from an authoritative source system.
- Include a retention verification step before reopening service after restore.

The deletion ledger itself contains potentially sensitive metadata; store only the minimum needed to prevent non-compliant data resurrection and apply a retention period to the ledger itself.

## 8. Purge: Controlled Data Deletion

Purging is the end-of-retention stage. Before deleting, verify:

- Has retention expired according to the right starting milestone?
- Has archiving been verified if policy requires it?
- Are there active legal holds, disputes, investigations, or other obligations blocking deletion?
- Are there foreign key relationships or dependent data to handle?
- Are there copies in replicas, caches, search indexes, warehouses, exports, logs, or backups?
- Is there a recovery plan if an error occurs during purge?

### 8.1. Soft Delete vs. Hard Delete

| Deletion Method | Mechanism | Limitations |
|---|---|---|
| **Soft delete** | Sets deleted_at, is_deleted, or equivalent status. | Data remains in the database and may still appear in backups/indexes/logs. |
| **Hard delete** | Deletes rows from tables or drops partitions/datasets. | Must handle dependencies, copies, and storage lifecycle. |
| **Anonymize** | Transforms so individuals are no longer identifiable under assessed standards. | Hard to guarantee; data may be re-identified when combined with other sources. |

Soft delete is useful for business recovery or deletion approval workflows, but should not be called complete deletion if policy requires removing data.

Soft delete example:

```sql
UPDATE khach_hang
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = 1001
  AND deleted_at IS NULL;
```

Later, a separate purge process deletes the row once the grace period expires, no legal hold remains, and all conditions are satisfied.

### 8.2. Batched Deletion for Large Tables

Deleting millions of rows in a single large transaction can generate heavy WAL, hold locks long, increase replication lag, and stress vacuum. For non-partitioned tables, split into small batches and commit each separately.

PostgreSQL example selecting up to 1,000 rows per iteration:

```sql
WITH batch AS (
    SELECT ctid
    FROM su_kien
    WHERE occurred_at < TIMESTAMPTZ '2024-01-01 00:00:00+00'
    ORDER BY occurred_at
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
DELETE FROM su_kien AS s
USING batch
WHERE s.ctid = batch.ctid
RETURNING s.id, s.occurred_at;
```

The application or operational job loops this statement in batches, commits each batch, and stops when no matching rows remain. ctid is used solely within the same statement to locate physical rows; never store ctid as a persistent identifier.

Before running in production:

- Replace the date filter with the approved retention cutoff.
- Check estimated row counts and related foreign keys.
- Tune batch size based on load, WAL, and replication lag.
- Record metrics for rows deleted, duration, and errors.
- Apply rate limits or execution windows if primary workload is impacted.

SKIP LOCKED avoids waiting on rows locked by other transactions, though it can skip them in the current pass. The job must re-run to process remaining rows.

### 8.3. Partition-Based Deletion

For very large time-series event tables with time-based retention, monthly or quarterly partitioning makes purging more efficient than row-by-row deletion. When a partition expires and is no longer needed in the online tier, the entire partition can be detached or dropped after archiving and policy checks.

Monthly partition structure example:

```sql
CREATE TABLE su_kien_theo_thang (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL,
    PRIMARY KEY (id, occurred_at)
) PARTITION BY RANGE (occurred_at);

CREATE TABLE su_kien_2025_01
PARTITION OF su_kien_theo_thang
FOR VALUES FROM ('2025-01-01 00:00:00+00')
             TO ('2025-02-01 00:00:00+00');
```

After successfully archiving the January 2025 partition, verifying no legal hold exists, and confirming retention expiration:

```sql
DROP TABLE su_kien_2025_01;
```

In PostgreSQL, dropping a partition table removes the partition from the parent table and deletes its data. This is a DDL operation that must be scheduled and evaluated for locks and query impact. Do not run it before archiving and purge approval.

If the partition must be kept in another store or requires a custom transition workflow, consider ALTER TABLE ... DETACH PARTITION, then export/move and drop the detached object. Availability of DETACH ... CONCURRENTLY depends on the PostgreSQL version and has specific preconditions; check the documentation for the deployed version.

### 8.4. DELETE, TRUNCATE, and DROP Differ

| Command | Scope | Notes |
|---|---|---|
| DELETE | Deletes rows matching WHERE, or entire table without WHERE. | Can generate many dead tuples; requires vacuum. |
| TRUNCATE | Removes all rows of a table. | No WHERE clause, strong lock, can affect referencing tables; CASCADE requires extreme caution. |
| DROP TABLE | Removes both table structure and data. | Suitable for partitions or unneeded tables; affects dependencies. |

Do not use TRUNCATE in place of a conditional retention purge. Do not add CASCADE just to force a command past dependency errors; verify the exact related data that will be removed.

## 9. Deleting in PostgreSQL Does Not Mean Bytes Disappear Immediately from Disk

PostgreSQL uses MVCC. When a row is DELETEd, the row version is marked as deleted for new transactions; physical space typically becomes reusable only after no running transaction needs the old version and vacuum processes it.

This means:

- DELETE does not necessarily shrink table files immediately.
- VACUUM cleans up unneeded tuples and allows space reuse.
- Regular VACUUM usually does not return all trailing free space to the operating system.
- VACUUM FULL rewrites the table to reclaim physical space, but needs strong locks and can cause downtime; do not run it reflexively after every purge.

Example:

```sql
VACUUM (ANALYZE) su_kien;
```

This command helps reclaim reusable space and updates planner statistics. Autovacuum normally handles background maintenance; monitor and tune it for workload rather than disabling it arbitrarily.

### 9.1. WAL, Replicas, and CDC

Even after a row is deleted from the primary table:

- WAL may still contain change information during WAL retention or WAL archiving.
- Replicas may not have applied the change yet if replication lags.
- Logical replication or CDC consumers may hold events in queues or target stores.
- Search indexes, caches, and data warehouses may still hold copies.

Retention policies must cover dependent systems. If a consumer is disconnected for a long time, data purged at the source might persist in event stores or analytical targets until synchronization occurs.

You cannot conclude "completely deleted" solely from a DELETE result on a single table.

## 10. Legal Holds and Retention Exceptions

A legal hold is a directive suspending deletion of a specific scope of data due to a dispute, investigation, audit, or designated obligation. It can alter normal purge schedules, yet must not become an excuse to keep all data indefinitely.

A hold process should record:

- Authorized approver or department.
- Basis and scope of retained data.
- Start timestamp, responsible owner, and affected systems.
- Which purge jobs must pause for that exact scope.
- Hold review schedule and release conditions.
- Evidence when the hold is lifted and normal retention resumes.

For example, a hold for customer A should not automatically block purging all other customers' data. Restrict holds by entity, dataset, time window, and approved basis.

### 10.1. Data Model for Holds

A hold management table can store metadata:

```sql
CREATE TABLE data_legal_hold (
    hold_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    data_scope TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    review_at TIMESTAMPTZ NOT NULL,
    released_at TIMESTAMPTZ,
    CHECK (review_at >= started_at),
    CHECK (released_at IS NULL OR released_at >= started_at)
);
```

This is only a metadata structure example and does not depict full authorization and approval workflows. data_scope must be structured or reference concrete data objects; do not use free-form strings that purge jobs cannot safely parse.

Purge jobs must check for active holds on the target scope before deleting. Checks must sit inside a consistent workflow, be audited, and handle race conditions if a hold can be placed concurrently with a purge job.

## 11. Secondary Data and Copies Must Be Covered by Policy

A record can exist outside the main table:

| Location | Example | Control Required |
|---|---|---|
| Related tables | Order line items, addresses, notes. | Define cascade, independent retention, or anonymization rules. |
| Cache | Redis, application cache. | TTL, invalidation, and identifier-based purge. |
| Search index | Profile search index. | Send delete/update commands and verify consumer processing. |
| Data warehouse/lake | Analytical copies, snapshots. | Deletion sync schedule, partitioning, and access control. |
| Exports/files | CSVs, spreadsheets, downloadable reports. | Storage location, permissions, expiration, and destruction workflow. |
| Logs/traces | Request payloads, emails, tokens. | Minimize data at write time; separate retention. |
| Backups/WAL | Copies and recovery logs. | Expiry, access control, restore replay, and crypto lifecycle. |

If sensitive data is unnecessary for logs, it is best not to write it in the first place. If already written, logs must have separate policies, masking/redaction mechanisms, and restricted access.

### 11.1. Foreign Keys and Cascades

Before deleting parent rows, check relationships:

- ON DELETE CASCADE: deleting parent can delete related child rows.
- ON DELETE RESTRICT or NO ACTION: can block deletion if referencing rows exist.
- ON DELETE SET NULL: keeps child rows while clearing the reference.

Do not pick cascade merely for purge convenience. A child row may have a different retention period from the parent or need keeping for audit purposes. Decide based on business meaning and each data category's policy.

## 12. Automating Retention Jobs

A retention job should be an observable, safely re-runnable, and safely stoppable operational workflow.

### 12.1. Recommended Steps

1. Compute cutoff from the approved policy with an explicit timezone.
2. Select eligible data scope and exclude legal holds.
3. Estimate affected row or partition counts.
4. Record the plan and require approval if scope is large or sensitive.
5. Archive and verify if required by policy.
6. Purge by batch or partition.
7. Handle copies, replicas, CDC, caches, and target systems.
8. Write result audits and metrics.
9. Reconcile remaining data, errors, and skipped batches.

### 12.2. Designing Idempotent Jobs

A job is idempotent when re-running it produces no wrong results or unintended extra deletions beyond the expected scope.

A sound design should:

- Use a fixed cutoff per run and persist that cutoff.
- Store batch IDs or watermarks to track progress.
- Mark archiving complete only after verification.
- Purge only rows belonging to verified batches and not under hold.
- Record expected counts, actual counts, and errors.
- Be resumable after mid-run interruption.

Do not recompute cutoffs with independent CURRENT_TIMESTAMP calls across steps if the same boundary is required. Persist the approved cutoff per batch for accurate tracing and reruns.

### 12.3. Audit Log of the Retention Job

Record operational metadata:

| Field | Meaning |
|---|---|
| job_run_id | Run identifier. |
| policy_id | Applied policy. |
| cutoff_at | Evaluated data cutoff timestamp. |
| started_at, finished_at | Execution timestamps. |
| archived_count | Number of rows or objects archived. |
| purged_count | Number of rows or objects purged. |
| skipped_hold_count | Number of objects skipped due to legal holds. |
| failed_count | Number of failed objects/batches. |
| result | Success, partial, or failed. |

Audit logs are also data and need their own retention. Do not write raw payloads, passwords, or unnecessary personal data into logs just to prove a purge ran.

## 13. Verifying and Proving Deletion

Do not rely solely on a "job succeeded" message. Perform independent verification appropriate to requirements.

Example check for remaining old rows:

```sql
SELECT
    date_trunc('month', occurred_at) AS thang,
    COUNT(*) AS so_hang
FROM su_kien
WHERE occurred_at < TIMESTAMPTZ '2025-01-01 00:00:00+00'
GROUP BY 1
ORDER BY 1;
```

If policy mandates purging data before the cutoff, reconcile remaining rows against valid exceptions such as legal holds or unverified archive batches. Not every remaining row is an error; distinguish legitimately retained rows from missed rows.

For archives:

- Reconcile row counts and time ranges between source and archive.
- Verify checksums and readability.
- Perform scheduled sample or full-batch restore tests.
- Verify access permissions and audit logs.

For purges:

- Verify source rows are gone from the online scope.
- Verify dependent systems received the deletion state.
- Monitor replica lag, CDC backlog, and cache invalidation.
- Verify backups expire on schedule while maintaining a workflow preventing deleted data from returning on restore.

Do not include sensitive data contents in verification reports. Batch IDs, counts, ranges, checksums, and check statuses are usually sufficient.

## 14. End-to-End Practice Exercise

Suppose a system has a technical events table and an illustrative policy: detailed data before a cutoff is already archived and verified; no legal hold applies; only data within closed periods is purged.

### Step 1 — Estimate Scope

```sql
SELECT
    COUNT(*) AS so_hang_du_kien,
    MIN(occurred_at) AS thoi_diem_dau,
    MAX(occurred_at) AS thoi_diem_cuoi
FROM su_kien
WHERE occurred_at < TIMESTAMPTZ '2025-01-01 00:00:00+00';
```

### Step 2 — Check Holds

In a real system, hold checks must rely on structured data scopes. The SQL pseudocode below illustrates the idea; the data_scope condition must be replaced with an actual key/scope model:

```sql
-- Pseudocode: do not run verbatim if data_scope is a free-form string.
SELECT hold_id
FROM data_legal_hold
WHERE released_at IS NULL;
```

The purge job must treat every unreleased hold as active. review_at triggers a review, not automatic expiration; a hold can be past its review date yet still unreleased. An approved release status is required.

### Step 3 — Archive and Verify

Export the exact scope by cutoff, build a manifest, check row counts and checksums. Record the batch status as VERIFIED in operational metadata.

### Step 4 — Batched Purge

Run batched deletes with the recorded cutoff, commit each batch, and exclude objects under hold. Monitor WAL, duration, locks, and replication lag.

### Step 5 — Reconcile

Recount remaining rows, compare against valid exceptions, verify archive readability, and record results. Close the run only when all parts succeed or remaining errors have been escalated.

## 15. Common Pitfalls

**Pitfall 1 — "Any old data can just be deleted."**  
No. Purpose, starting milestone, approved retention period, and legal holds must be checked before purging.

**Pitfall 2 — "Archives and backups are the same thing."**  
No. Backups serve recovery; archives serve retention and historical retrieval.

**Pitfall 3 — "Soft delete means the data is deleted."**  
No. Rows remain in the database and can still exist in backups, caches, or search indexes.

**Pitfall 4 — "A successful export means the source can be deleted."**  
No. Verify row counts, scope, checksums, and readability before purging.

**Pitfall 5 — "Once DELETE finishes, bytes are gone from disk."**  
No. PostgreSQL uses MVCC; vacuum handles dead tuples and space is typically reused before physical reclamation to the OS is possible.

**Pitfall 6 — "Deleting in the primary database is enough."**  
No. Check replicas, CDC, caches, search indexes, warehouses, exports, logs, and backups.

**Pitfall 7 — "Restoring a backup preserves the latest deletion state."**  
No. Older backups can resurrect records purged afterward; replay deletion ledgers or sync deletion states before reopening service.

**Pitfall 8 — "A legal hold can halt all retention indefinitely."**  
No. Holds must have a defined scope, approver, review schedule, and release procedure.

**Pitfall 9 — "Hiding names and emails makes data anonymous."**  
No. Other attributes or linked data sources may still identify an individual.

**Pitfall 10 — "TRUNCATE is suitable for deleting old data by date."**  
No. TRUNCATE has no WHERE clause; partitioning or conditional DELETE is more appropriate.

## 16. Self-Check Questions

**Question 1.** What elements should a retention policy define besides the number of retention days?

*Suggested answer:* Data group, purpose, starting milestone, owner, post-expiration action, legal holds, copies, and verification method.

**Question 2.** How do backups and archives differ in objective?

*Suggested answer:* Backups aim to recover after incidents; archives aim to retain historical data and support selective retrieval.

**Question 3.** Why must archives be verified before deleting source data?

*Suggested answer:* To prevent data loss if an export missed rows, covered the wrong scope, corrupted the file, or cannot be read back.

**Question 4.** Does soft delete satisfy complete purge requirements?

*Suggested answer:* Not automatically. Soft delete only marks state; data still exists and copies may remain untouched.

**Question 5.** Why doesn't DELETE in PostgreSQL immediately shrink table files?

*Suggested answer:* MVCC retains old row versions until no transaction needs them; vacuum cleans up dead tuples and generally allows space reuse.

**Question 6.** When is partitioning suitable for retention purges?

*Suggested answer:* When data is split along time intervals or stable ranges, such as monthly events, and an entire partition expires.

**Question 7.** Why must deletions be re-handled after a backup restore?

*Suggested answer:* A backup created before a purge can contain deleted data; without replaying deletion state, that data may reappear.

**Question 8.** What information should a legal hold include to avoid retaining overly broad data?

*Suggested answer:* Scope, basis, approver, start time, responsible owner, review schedule, and release conditions.

**Question 9.** Is pseudonymization synonymous with anonymization?

*Suggested answer:* No. Pseudonymized data can still be re-linked with additional info; anonymized data must appropriately reduce individual identifiability.

**Question 10.** What properties should a retention job have to operate safely?

*Suggested answer:* Idempotent, fixed cutoff, hold exclusion, archive verification, batched execution, auditing, metrics, resumability, and reconciliation.

## Summary

A retention policy determines **for what purpose, for how long, and from which milestone** data must be kept. Archiving moves infrequently accessed data to a long-term storage tier while preserving schema, metadata, integrity, decryption keys, and readability. Purging ends retention and requires checking legal holds, dependent relationships, and all related copies.

In PostgreSQL, large tables can be purged by batch or partition; understand MVCC, vacuum, WAL, and replication so logical deletion is not confused with bytes instantaneously vanishing everywhere. Backups have their own lifecycle and can restore old data, so restore workflows must reapply active deletion states. A reliable retention job must be approved, re-runnable, audited, and independently verified.
