# Adding New Columns, Backfilling Data, and Switching Read/Write Paths

## 1. Why Deploy in Multiple Phases?

A schema change often starts from a seemingly simple request: add a new column, populate it with historical data, and update the application to read and write the new structure. In production, however, the database is actively used by multiple application versions, workers, batch jobs, and reports. Old instances may continue writing while new instances are already running; data may be updated concurrently with backfill; and an application rollback does not automatically restore schema or data.

For example, the <code>orders</code> table currently has a <code>status_text</code> column storing statuses as free text. The team wants to add <code>status_code</code> using a standardized code set for easier querying and integration. Adding the new column with NOT NULL immediately can cause old instances unaware of the column to fail writes. Backfilling the entire table in a single long transaction can cause locks, log spikes, and replication lag. Switching the application to read only the new column before legacy data is fully migrated can expose empty statuses to users.

The solution is to split the change into compatible steps: **expand the schema, prepare the write path, backfill data, verify, switch read/write paths, and finally contract the old structure**. Each step has its own completion criteria and stop conditions.

This lesson belongs to the **Safe Deployments** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module teaches how to manage schema and data changes using Liquibase with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on adding new columns, migrating historical data, and changing read/write paths while keeping applications operational during the transition.

After this lesson, readers will be able to:

1. Design an expand–migrate–contract workflow for a live data change.
2. Add nullable columns using Liquibase in a way compatible with older application versions.
3. Organize controlled dual-write, dual-read, and feature flags.
4. Backfill in batches that are repeatable and resumable after interruption.
5. Verify data, switch reads to the new column, and enforce constraints once writers are ready.
6. Plan rollbacks, forward fixes, and production monitoring for each phase.

## 2. End-to-End Example: Migrating status_text to status_code

Suppose the current table is:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status_text VARCHAR(40) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
~~~

The application currently stores these values:

| Old value in status_text | Standard value in status_code |
|---|---|
| <code>new</code> or <code>NEW</code> | <code>NEW</code> |
| <code>paid</code> or <code>PAID</code> | <code>PAID</code> |
| <code>cancelled</code> or <code>CANCELLED</code> | <code>CANCELLED</code> |

The table may contain other legacy values such as <code>pending_review</code>, empty strings, or NULLs from historical imports across multiple sources. Never automatically map every unknown value to <code>NEW</code>; profile the data and confirm business mappings before backfilling.

Final target state:

- <code>status_code</code> is the primary source of truth.
- New values belong to the agreed code set.
- Queries, APIs, workers, and reports use the new column.
- Applications no longer read or write <code>status_text</code>.
- Once the rollback window closes and all legacy dependencies are gone, the legacy column can be dropped in a separate release.

## 3. The Expand–Migrate–Contract Model

The workflow consists of three major phases, typically split across multiple releases:

~~~text
Schema S1 + App V1
  status_text is primary source
          |
          v
EXPAND
  Add nullable status_code
  Keep status_text and old behavior
          |
          v
MIGRATE
  Deploy compatible code
  Dual-write / fallback reads
  Batched backfill of historical data
  Reconcile and verify
          |
          v
SWITCH
  Shadow-read / compare results
  Switch read path to status_code
  Maintain compatible writes during rollback window
          |
          v
CONTRACT
  Stop using status_text
  Drain all old consumers/instances
  Drop legacy column in a later release
~~~

**Expand** creates new structures while old versions continue operating. **Migrate** moves applications and data to the new structures while preserving compatibility. **Contract** removes old structures once zero dependencies are proven.

Do not bundle all three phases into a single changeset or single release if the application requires rolling deployments or rollback capability. Time between phases may span hours, days, or multiple releases depending on data volume and consumer lifecycles.

## 4. Planning Compatibility Before Writing the Changelog

Before adding the column, identify which application versions will coexist and which fields each reads/writes.

| Version | Reads | Writes | Compatible with Expanded Schema? |
|---|---|---|---|
| V1 old | status_text | status_text | Yes if new column is nullable with no constraint forcing V1 to populate it |
| V2 transition | status_text or fallback | status_text and status_code in same transaction | Yes |
| V3 switch-read | status_code, controlled fallback | Both columns during rollback window | Yes |
| V4 post-contract | status_code | status_code | Compatible only after planned schema contract |

This matrix is an example; build a real matrix covering APIs, workers, batches, reports, ETL, and external clients.

### 4.1. Read Compatibility and Write Compatibility Are Separate Conditions

V1 can read the expanded schema because it ignores unknown columns. However, if the migration sets <code>status_code NOT NULL</code>, V1 will still fail writes because it does not supply a value for the new column.

Similarly, V3 can read <code>status_code</code>, but that does not mean every row already has a value there. If backfill is incomplete, V3 must have fallback logic or wait before enabling the new read path.

### 4.2. Inventory All Writers and Readers

Do not inspect only the web API. Look for:

- Services and instances writing to the table.
- Queue workers or scheduled jobs.
- Batch imports/ETL and operational scripts.
- Stored procedures, triggers, and direct SQL.
- Reports, BI, data warehouses, and CDC consumers.
- Older application versions that might be rolled back to or scaled back up.

An end-of-month job might still write the old column after the team has upgraded all web instances. Contract is only safe once all writers/readers have been audited across an appropriate business cycle.

## 5. Profiling Data Before Adding the Column

Before defining mappings, inspect actual data:

~~~sql
SELECT status_text, COUNT(*) AS row_count
FROM orders
GROUP BY status_text
ORDER BY status_text;
~~~

Check NULLs and empty strings:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN status_text IS NULL THEN 1 ELSE 0 END) AS null_rows,
    SUM(CASE WHEN TRIM(status_text) = '' THEN 1 ELSE 0 END) AS blank_rows
FROM orders;
~~~

<code>TRIM</code> functions, string handling, and aggregate expressions may vary by DBMS; adjust syntax accordingly.

Create a mapping table approved by the business owner:

| Legacy Value Group | Handling | Condition |
|---|---|---|
| new, NEW | NEW | Case normalization allowed |
| paid, PAID | PAID | Case normalization allowed |
| cancelled, CANCELLED | CANCELLED | Case normalization allowed |
| pending_review | PENDING_REVIEW or another mapping | Requires business meaning confirmation |
| NULL/empty string | Keep NULL, derive from another source, or handle manually | Never auto-assign a default status |
| Unknown values | Send to investigation list | Never silently ignore |

Only start backfill once mapping rules are approved and out-of-domain data handling is defined. If a value group cannot yet be mapped, keep it in an error report or dedicated exception handling table.

## 6. Expand: Adding the New Column as Nullable

Initially, the new column should generally be nullable without NOT NULL. This allows V1 instances to keep writing the old column while the new application rolls out.

Liquibase YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 101-add-orders-status-code
      author: orders-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: orders
        - not:
            - columnExists:
                tableName: orders
                columnName: status_code
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: status_code
                  type: varchar(24)
      rollback:
        - dropColumn:
            tableName: orders
            columnName: status_code
~~~

This example assumes the connection's default schema is already correct. If the table resides in a specific schema, specify <code>schemaName</code> in tableExists, columnExists, and addColumn. Type <code>varchar(24)</code> is illustrative; choose length based on the standard code domain.

### 6.1. Why Not Set NOT NULL Yet?

During a rolling deployment, V1 can still create new records populating only <code>status_text</code>. If <code>status_code</code> requires a value from the start, V1 requests will fail. Nullability creates a compatibility window to roll out new code and migrate data.

### 6.2. Caution with DEFAULT When Adding Columns

Adding a column with a default does not carry identical cost across all DBMSs/versions. Some engines/versions optimize constant defaults; others may rewrite the table or hold significant locks. If the default value is semantically inaccurate, it also makes historical data appear migrated when it has not actually been mapped.

Do not set a default of <code>'NEW'</code> just to make the NULL count zero. A default is only appropriate when every new and existing row genuinely shares that default meaning. Usually, add the column nullable first, migrate data, and decide on a default for new records in a separate step.

### 6.3. Pre- and Post-Changeset Checks

Preconditions halt execution if the table does not exist or the column already exists in an unexpected state. However, preconditions do not replace verifying the target datasource/schema and cannot prevent concurrent changes from processes outside Liquibase.

After the changeset, verify:

- The column exists in the expected schema.
- Type and length are accurate.
- Nullability matches the expected state.
- V1 instances can still INSERT/UPDATE as before.
- Changelog history recorded the changeset in the target database.

## 7. Preparing the Transition Application

Once the schema is expanded, deploy an application version that understands both old and new structures.

### 7.1. Dual-Write in the Same Transaction

During transition, V2 can write both columns. If both columns reside in the same database and same transaction, either both updates commit or both roll back with that transaction.

Illustrative Java/Spring example:

~~~java
@Transactional
public void changeOrderStatus(long orderId, LegacyStatus status) {
    String legacyValue = status.toLegacyText();
    String newCode = status.toCode();

    Order order = orderRepository.findByIdForUpdate(orderId)
        .orElseThrow();

    order.setStatusText(legacyValue);
    order.setStatusCode(newCode);
    orderRepository.save(order);
}
~~~

This is illustrative pseudocode; repository locking, entity mappings, and exception handling must fit the project. The key is that both values are derived from the same business state and written inside the same database transaction.

Never perform two independent writes in two separate transactions and assume they stay synchronized. If one succeeds and the other fails, data diverges. If the two targets reside in different systems, use coordination patterns such as outbox, retries, and reconciliation rather than relying on a local transaction.

### 7.2. Dual-Write Must Account for Still-Running V1 Instances

V2 writing both columns does not cause V1 to write the new column. During rolling deployment, V1 can still update <code>status_text</code> after a row has been backfilled, making <code>status_code</code> stale.

There are three strategies:

1. **Wait for V1 to drain before backfill:** roll out compatible V2, confirm all web instances, workers, and jobs writing the old column are upgraded or stopped, and only then backfill. This is usually simplest if the transition window permits.
2. **Database-level bridge:** use triggers or a DBMS sync mechanism to update the new column whenever an old writer modifies the old column. Control recursion, write order, error handling, and privileges; triggers must be tested like application logic.
3. **Backfill while V1 runs with reconciliation:** use CDC/change tracking or repeated scans to catch changes occurring after a batch; switch the read path only after proving zero old writers remain and zero drift exists.

Never choose a "backfill once while V1 keeps writing" strategy and assume data will stay consistent.

### 7.3. ORM Compatibility

With JPA/Hibernate, the new entity can declare the new column nullable initially:

~~~java
@Column(name = "status_code", length = 24)
private String statusCode;
~~~

Do not enable NOT NULL validation at the ORM layer before all rows and all writers satisfy the condition. ORM startup schema validation must also match the intermediate state. Having a new entity with a statusCode field alone does not guarantee native SQL queries, batch jobs, or older services have been updated.

## 8. Designing the Transitional Read Path

During backfill, the application can read the new column if populated, or fall back to converting the old column via the approved mapping.

Example logic:

~~~java
String effectiveStatus(Order order) {
    if (order.getStatusCode() != null) {
        return order.getStatusCode();
    }
    return statusMapper.fromLegacy(order.getStatusText());
}
~~~

This is illustrative logic. The mapping function must explicitly handle unknown/NULL values; never silently return a default status that could corrupt business logic.

### 8.1. Reading New with Fallback

A read path can:

1. Prefer <code>status_code</code> when a valid value is present.
2. If NULL, convert from <code>status_text</code> using the mapping.
3. Emit a metric counting fallback invocations.
4. Record unmappable legacy values for investigation.

Fallback lets the new application serve un-backfilled data, but it should not become a permanent fixture. If the fallback rate does not drop to zero, do not contract yet.

### 8.2. Shadow-Read for Comparison

Before fully switching the read path, you can read both sources on a slice of traffic or verification flow:

- Result from old logic.
- Result from new column.
- Result mapped from legacy data.

Compare and emit controlled metrics/logs; avoid logging sensitive data or full payloads. It is not necessary to execute two heavy queries on every request; sampling or offline reconciliation can be used.

Only enable the new read path once the discrepancy rate is within approved thresholds and all edge cases are explained.

## 9. Batched Data Backfill

Do not migrate millions of rows with a single UPDATE statement inside a changeset if it creates an overly long transaction. Large backfills should use a dedicated job or process capable of bounding batch size, committing, and resuming after failures.

### 9.1. Required Properties

- **Idempotent:** re-running does not overwrite valid new data.
- **Checkpointed:** knows the last committed batch.
- **Small batches:** bounds row count or duration per transaction.
- **Throttled:** slows down or pauses when database load is high.
- **Reconciled:** tracks how many rows remain unmigrated and why.
- **Retryable:** handles transient errors without duplicating or corrupting data.
- **Explicit mapping:** unknown values are routed to an exception list, never guessed.

### 9.2. PostgreSQL ID-Range Batch Example

Illustrative SQL for a worker running multiple transactions, each processing an ID slice:

~~~sql
WITH batch AS (
    SELECT id
    FROM orders
    WHERE id > :last_id
      AND id <= :range_end
      AND status_code IS NULL
    ORDER BY id
    LIMIT :batch_size
)
UPDATE orders AS o
SET status_code = CASE UPPER(TRIM(o.status_text))
    WHEN 'NEW' THEN 'NEW'
    WHEN 'PAID' THEN 'PAID'
    WHEN 'CANCELLED' THEN 'CANCELLED'
    ELSE NULL
END
FROM batch
WHERE o.id = batch.id
  AND o.status_code IS NULL
RETURNING o.id;
~~~

Placeholders <code>:last_id</code>, <code>:range_end</code>, and <code>:batch_size</code> are bound parameters supplied by the job; this is not directly runnable verbatim in every SQL console. The SQL uses PostgreSQL syntax for CTEs and UPDATE FROM.

The job must:

1. Select a stable ID range.
2. Execute the batch within a transaction.
3. Commit the updates.
4. Record the corresponding checkpoint only after commit.
5. Continue until the end of the range.
6. Finally re-scan all remaining NULL rows, including IDs outside checkpoints due to errors or newly arrived data.

The condition <code>status_code IS NULL</code> avoids overwriting newer values written by dual-write applications. However, it does not solve V1 updating status_text after a row was backfilled. That is why V1 draining, triggers, or reconciliation as described in Section 7.2 are required.

If mapping encounters out-of-list values, the statement leaves NULL and a separate query must handle them; never mark a batch as business-complete while unmapped rows remain.

### 9.3. Do Not Use Checkpoints as Proof of Data Completion

A checkpoint only indicates how far the job progressed as designed. It does not prove every prior row migrated accurately, especially with row-level errors, concurrent writers, or data imported behind the checkpoint.

After iterating through all IDs, still query the whole table:

~~~sql
SELECT COUNT(*) AS remaining_null
FROM orders
WHERE status_code IS NULL;
~~~

And summarize unmapped legacy values:

~~~sql
SELECT status_text, COUNT(*) AS row_count
FROM orders
WHERE status_code IS NULL
GROUP BY status_text
ORDER BY status_text;
~~~

These are illustrative queries; large tables may require indexes, sampling, or optimized reconciliation approaches. Evaluate full-table scan cost before running during peak hours.

### 9.4. Batch Size and Throttling

Batch sizes of 500, 1,000, or 10,000 rows are not universally right for every database. Choose based on:

- Row size and number of indexes to update.
- Current write TPS.
- WAL/redo/binlog and replication capacity.
- Lock waits, deadlocks, and transaction duration.
- Connection pool and CPU/I/O load.
- SLOs of APIs and other jobs.

Start small on representative data, measure duration and impact, then tune. The job should be able to pause when p95/p99 latency, replication lag, or lock waits cross defined thresholds.

## 10. Handling Unmappable Data

A technically complete backfill may still be incomplete from a business perspective. For instance, <code>status_text = 'PENDING_REVIEW'</code> may not exist in the initial mapping. Options include:

- Adding a new code after confirmation from the business owner.
- Mapping to a defined equivalent status.
- Leaving the record in a pending state and routing it to an exception queue.
- Restoring data from an authoritative source if legacy data was corrupted.

Never use <code>ELSE 'NEW'</code> just to bring the NULL count to zero. That hides invalid data and can corrupt workflows.

If exceptions must be persisted, record ID, original value, reason, and handling status in a system with proper access controls. Do not create ad hoc helper tables in production out of convenience without a proper changeset and table owner.

## 11. Reconciling Before Switching the Read Path

Before switching reads to the new column, check at minimum:

### 11.1. Zero Remaining NULLs

~~~sql
SELECT COUNT(*) AS null_status_code
FROM orders
WHERE status_code IS NULL;
~~~

A zero result at one point in time is necessary but not sufficient. Ensure active writers cannot reintroduce NULLs.

### 11.2. Zero Out-of-Domain Values

~~~sql
SELECT status_code, COUNT(*) AS row_count
FROM orders
WHERE status_code NOT IN ('NEW', 'PAID', 'CANCELLED')
GROUP BY status_code;
~~~

If the column is nullable, SQL NOT IN does not return NULL rows; check NULLs separately. If the standard code set expands, update the list according to the actual data contract.

### 11.3. Reconciling Old and New Columns

~~~sql
SELECT COUNT(*) AS mismatch_count
FROM orders
WHERE status_code IS DISTINCT FROM
    CASE UPPER(TRIM(status_text))
        WHEN 'NEW' THEN 'NEW'
        WHEN 'PAID' THEN 'PAID'
        WHEN 'CANCELLED' THEN 'CANCELLED'
        ELSE NULL
    END;
~~~

<code>IS DISTINCT FROM</code> is PostgreSQL syntax for NULL-safe comparison; other DBMSs may require equivalent expressions. The query must use the exact approved mapping. If legacy data is no longer updated or semantics have diverged, adjust reconciliation rather than performing a blind comparison.

### 11.4. Checking Writers After Backfill

Over a suitable observation window:

- Fallback-to-old-column metrics must drop to 0.
- Zero new records appear with status_code NULL.
- Zero new mismatches arise between the two columns.
- Status-writing APIs and workers emit no errors.
- Data produced by all running application versions is valid.

If V1 writers remain, reconciliation may pass and then immediately drift again. Switch the read path only once write sources are under control.

## 12. Switch: Shifting Reads to the New Column

After backfill and verification, switch the read path via a separate application change or feature flag:

1. Read <code>status_code</code> as the primary source.
2. Keep temporary fallback for edge-case data if policy permits.
3. Monitor fallback rate, mismatches, business errors, and latency.
4. Maintain dual-write throughout the defined rollback window.
5. Disable fallback only after proving no unmigrated data remains.

### 12.1. Switching via Feature Flag

A feature flag can control the read source:

~~~java
public OrderStatus readStatus(Order order, boolean useNewColumn) {
    if (useNewColumn && order.getStatusCode() != null) {
        return OrderStatus.fromCode(order.getStatusCode());
    }
    return OrderStatus.fromLegacy(order.getStatusText());
}
~~~

Illustrative example; handle unknown values and log exceptions per policy. Feature flags allow canary or user-group rollouts, but do not replace data verification. If enabling the flag for partial traffic, write flows must still guarantee consistency.

### 12.2. Do Not Let Two Sources of Truth Exist Indefinitely

Dual-write is a transitional mechanism, not a permanent target state. Keeping two columns forever introduces problems:

- Risk of the two values drifting apart.
- Every business change must update two fields.
- Queries and indexes become more complex.
- Developers lose clarity on which column is authoritative.

Explicitly define when to stop writing the old column, when to stop reading the old column, and when to drop the legacy column. Those three timestamps may differ.

## 13. When to Apply NOT NULL, CHECK, and Indexes?

Do not enforce final constraints immediately when adding the column. The typical sequence is:

1. New column is nullable.
2. New application begins dual-writing.
3. Backfill legacy data.
4. Reconcile NULLs and out-of-domain values.
5. Confirm zero old writers can produce invalid values.
6. Add CHECK/NOT NULL or equivalent constraints.
7. Create indexes matching query needs and appropriate online techniques.

Liquibase precondition example before enforcing:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 102-enforce-orders-status-code
      author: orders-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: orders
        - columnExists:
            tableName: orders
            columnName: status_code
        - sqlCheck:
            expectedResult: "0"
            sql: SELECT COUNT(*) FROM orders WHERE status_code IS NULL
      changes:
        - addNotNullConstraint:
            tableName: orders
            columnName: status_code
            columnDataType: varchar(24)
      rollback:
        - dropNotNullConstraint:
            tableName: orders
            columnName: status_code
            columnDataType: varchar(24)
~~~

This is a conceptual example; schemaName may need to be added. A precondition counting NULLs can be expensive on large tables and has a race condition if writers still insert NULLs after the check. This check does not replace stopping old writers or ensuring all writers follow the contract.

### 13.1. CHECK Constraints for Code Sets

If business logic defines a fixed code set, a CHECK constraint lets the database protect the data domain. Check whether the DBMS supports phased validation, how NULLs are handled, and the locking impact of adding the constraint on large tables.

Before applying CHECK:

- Enumerate all existing distinct values.
- Remediate out-of-domain values.
- Ensure new code writes only valid codes.
- Verify batch imports and direct SQL also comply.

### 13.2. Indexing After Data Stabilizes

If queries filter by <code>status_code</code>, an index may be needed. However, never add an index merely because a new column exists. Review query plans and workloads; consider composite indexes by tenant/time if that reflects real access patterns.

On PostgreSQL, concurrent index builds have special requirements and cannot run inside a transaction block; MySQL offers online DDL options depending on version/engine. Isolate DBMS-specific index changesets and test on representative data. Never assume a portable change type has identical locking behavior across engines.

## 14. Contract: Removing the Old Column

Contract is a breaking step and should only run after:

- All old application instances have drained.
- Zero workers, batches, reports, ETL pipelines, or integrations read/write the old column.
- The new read path is stable and fallback is no longer invoked.
- Dual-write has stopped as planned.
- Backup/retention and legacy audit requirements are addressed.
- The rollback window for versions depending on the old column has ended.

Changeset dropping the old column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 201-drop-legacy-order-status
      author: orders-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - columnExists:
            tableName: orders
            columnName: status_text
      changes:
        - dropColumn:
            tableName: orders
            columnName: status_text
~~~

This example illustrates DDL only; a precondition checking column existence does not prove no application still uses that column. Before executing, enforce non-database gates such as dependency inventory, version confirmation, telemetry, and release approval.

### 14.1. Never Combine Contract with the Initial Expand Release

If you drop the old column in the same release that adds the new column, the team loses the ability to roll back the old application. Re-adding the column via rollback DDL will not restore lost values. Place contract in a later release after an observation window confirms all legacy dependencies are gone.

### 14.2. Dropping a Column Can Be Expensive or Destructive

DROP COLUMN behavior, lock duration, and storage reclamation depend on DBMS/version. Some engines mark metadata first, deferring storage reclamation or requiring separate operations. Never assume dropping a column is always instantaneous and impact-free for queries.

## 15. Phase-by-Phase Rollback

A safe design must answer: if we halt at any step, which application versions can still run and what data is preserved?

| State | Usually Appropriate Handling | What to Verify |
|---|---|---|
| Expand only, no app writing new column yet | Keep new column and fix app; drop column only if certain unused | Zero objects/dependencies using the column |
| V2 dual-write running | Usually roll back app to compatible version, keep expanded schema | V1 accurately reads/writes data created during V2 |
| Backfill in progress | Pause job, keep checkpoint, investigate exceptions, then resume | Committed batches, mapping, and concurrent data |
| Backfilled, read not switched yet | Continue reading old column while retaining new data | Both columns consistent; old writers stopped or bridged |
| Read switched, still dual-writing | Toggle feature flag off if old app compatible | New column holds no values old app cannot interpret |
| Enforced NOT NULL/CHECK | May need to roll back constraint before reverting to old app | No new writers rely on constraint; no data loss |
| Stopped writing old column, not dropped yet | Can re-enable dual-write if code and data permit | Old column has enough data to recover |
| Dropped old column | Cannot restore old data via ADD COLUMN alone | Backup, audit, or forward fix with reconstruction data |

### 15.1. Application Rollback Does Not Automatically Roll Back the Database

If V3 reads <code>status_code</code> and errors occur, you can roll back to V2 if V2 is compatible with the current schema and new data. Running Liquibase rollback to drop the new column is not always necessary. Keeping the expanded structure is typically lower risk.

### 15.2. DDL Rollback Does Not Undo Backfill

Dropping <code>status_code</code> deletes migrated values. If <code>status_text</code> is still dual-written, falling back to the old column works; however, once writes to the old column stop or data is normalized with new semantics, rollback is no longer simple.

For lossy transformations, preserve original sources, audit logs, or backups before migrating. When exact reversal is impossible, a forward fix or controlled restore is usually safer than running speculative rollback SQL.

## 16. Preconditions, Checksums, and Changeset History

### 16.1. Preconditions Guard Deployment Conditions

Preconditions verify table/column existence, matching DBMS, or data conditions prior to enforcement. Choose <code>HALT</code> when a condition fails and requires investigation. Never use <code>MARK_RAN</code> to mask that a column or constraint was not actually created.

An <code>sqlCheck</code> verifying zero NULLs only reflects the moment of evaluation. If writers can still insert NULLs, violations can occur immediately afterward. Coordinate application rollouts and constraints to close the race window.

### 16.2. Never Modify Already-Deployed Changesets

Once a changeset is applied, do not edit its contents to change mappings or backfill logic. Liquibase stores checksums in DATABASECHANGELOG; modifying historical changesets triggers checksum mismatches and leaves environments inconsistent.

If a mapping bug is discovered:

1. Stop or restrict writers that could continue producing incorrect data.
2. Identify migrated data and scope of impact.
3. Create a new changeset/job to repair data per the confirmed mapping.
4. Reconcile and archive evidence.
5. Proceed to switch/contract only after criteria pass.

### 16.3. Distinguish Liquibase History from Backfill Progress

DATABASECHANGELOG records executed changesets, not individual batches of an external data job. If backfill is a separate job, maintain auditable checkpoints and status independently. Never mark an enforce changeset complete simply because the add-column changeset ran or the job started.

## 17. Monitoring During Transition

Track database, application, and data progress simultaneously:

| Category | Metrics |
|---|---|
| Backfill | Total rows, migrated rows, remaining NULLs, exceptions, batch throughput |
| Data quality | Old/new mismatches, out-of-domain values, fallback rate |
| Database | Lock waits, deadlocks, CPU, I/O, WAL/redo/binlog, replication lag |
| Application | p95/p99 latency, error rate, timeouts, connection pool |
| Rollout | Instance count by version, workers running old code, feature flag state |
| Liquibase | Running changeset, history, checksums, DATABASECHANGELOGLOCK |

### 17.1. Predefined Pause Thresholds

Examples of conditions requiring a pause:

- APIs breach SLO or write errors rise noticeably.
- Replication lag exceeds operational limits.
- Lock waits/deadlocks spike during batch execution.
- Mismatch count increases instead of decreasing.
- Backfill repeatedly encounters unmappable values.
- Old instances continue writing the legacy column after the team believed they had drained.

Specific thresholds are set by the service owner and DBA based on the system. When pausing, save the checkpoint after the last commit and verify active transactions and data state before resuming.

### 17.2. Logs and Sensitive Data

Log progress by batch, row counts, and checkpoint IDs; avoid logging full personal data or sensitive payloads. If exception rows must be logged, use channels with appropriate access controls, retention, and auditing.

## 18. Organizing Deployment with Spring Boot and CI/CD

A typical release workflow:

~~~text
Build artifact + changelog
          |
          v
Validate / status / SQL preview
          |
          v
Review mapping + compatibility matrix
          |
          v
Migration job: EXPAND
          |
          v
Deploy transition app (dual-write, fallback)
          |
          v
Drain old writers or enable tested bridge
          |
          v
Backfill batches + reconcile
          |
          v
Verify data and metrics
          |
          v
Switch read path via feature flag
          |
          v
Observe + maintain rollback window
          |
          v
Later release: CONTRACT
~~~

### 18.1. Who Runs Liquibase?

For minor migrations, Spring Boot startup auto-run may be suitable. For long-running DDL, backfills, or gated approvals, run Liquibase via a dedicated job so application rollouts do not wait for every replica to initialize migrations.

Do not enable both startup auto-run and a migration job concurrently without clear coordination. Both share the history lock yet still cause startup delays and unpredictable timing. If a job is the sole executor, set <code>spring.liquibase.enabled=false</code> on the runtime application for the relevant profile while ensuring the dedicated job remains configured to execute the changelog.

### 18.2. Pinning Artifacts and Parameters

Preview and update must use identical:

- Changelog root and included files.
- Commit/image digest.
- Liquibase/JDBC driver versions.
- DBMS, schema, and datasource.
- Contexts, labels, and changelog parameters.
- Approved mapping version.

Never review SQL from one commit and run the migration from a different artifact. Never store secrets in changelogs or pipeline logs.

### 18.3. Multi-Environment

Progress sequentially through local/test databases, staging with representative data, and production via controlled rollout. Never test only on empty databases; backfill, NULL, lock, and mapping issues often surface only when legacy data is sufficiently diverse.

Production can use batches/canaries: one tenant group or partition first, expanding as metrics stabilize. Each target requires its own checkpoint and verification results.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Adding new column as NOT NULL immediately | Old instances omit value and fail writes | Expand with nullable column first |
| Adding default to eliminate NULLs | Historical rows get synthetic values | Define semantics, backfill via mapping |
| Full-table backfill in one transaction | Long locks, huge logs, hard rollback | Small batches, commits, checkpoints, throttling |
| Backfilling while V1 writes old column | New column goes stale after batch passes | Drain writers, triggers/CDC, or reconciliation |
| V2 dual-writing in two separate transactions | Columns diverge when one write fails | Same transaction or verified sync mechanism |
| Switching read path before backfill completes | Users see NULLs or wrong statuses | Fallback/shadow-read and data quality gate |
| Assigning default to unknown legacy codes | Corrupts business semantics | Exception workflow and approved mapping |
| Counting NULLs only once | Writers can insert NULLs right after check | Control writers and enforce before switch |
| Contracting in the same expand release | Cannot roll back to old app | Defer contract to a later release |
| Dropping old column before checking batches/reports | Scheduled flows fail | Inventory all readers/writers |
| Relying solely on DATABASECHANGELOG to judge backfill | History does not track per-batch progress | Independent checkpoints and reconciliation |
| Editing already-run changesets to fix mapping | Checksum mismatch across environments | Create new repair changeset/job |
| Running migrations concurrently across all replicas | Lock contention at startup and slow rollout | Consider a dedicated migration job |
| Ignoring replication lag and API latency | Backfill degrades live service | Metrics and pause thresholds |
| Rolling back by dropping new column after app wrote data | Migrated data is lost | Keep expanded schema or backup/forward fix |

## 20. Practice Exercises

### Exercise A — Adding a Column While Keeping the Old App Running

1. Create an orders table with status_text.
2. Write a changeset adding nullable status_code.
3. Run Liquibase update and verify the new column.
4. Run the old application version to INSERT/UPDATE status_text.
5. Confirm the new column does not alter legacy behavior.

Goal: prove the expand phase does not break compatibility.

### Exercise B — Dual-Write and Backfill

1. Update the application to write both columns in the same transaction.
2. Seed dataset containing standard values, NULLs, and unknown legacy codes.
3. Run batched backfill, persisting checkpoints after commit.
4. Interrupt the job mid-run and restart it.
5. Verify already-migrated values are not overwritten and exceptions are counted.
6. Simulate an old writer updating status_text to observe why drain/bridge/reconciliation is necessary.

Goal: understand idempotency and races with concurrent writers.

### Exercise C — Switching the Read Path

1. Add fallback reading status_code then status_text.
2. Enable shadow-read on a slice of traffic.
3. Compare outputs and measure fallback/mismatch rates.
4. Once gated checks pass, switch primary reads to the new column.
5. Keep dual-write active during the rollback window.

Goal: decouple read-path switching from stopping writes to the old column.

### Exercise D — Enforce and Contract

1. Verify zero NULLs or out-of-domain values remain.
2. Confirm all writers comply.
3. Add CHECK/NOT NULL in a separate changeset.
4. Deploy the version using only status_code.
5. Verify zero legacy dependencies remain.
6. In a later release, drop status_text and review the rollback/backup plan.

Goal: understand contract as a breaking step requiring separate approval.

## 21. Pre-Production Cutover Checklist

- [ ] Standard source of truth and mappings for all legacy values are defined.
- [ ] NULLs, empty strings, unknown values, and data distribution have been profiled.
- [ ] All writers/readers are inventoried, including batches, ETL, reports, and consumers.
- [ ] New column expanded compatibly; type/length verified.
- [ ] Changeset has appropriate preconditions and rollback data limits are understood.
- [ ] V1 and V2 tested against intermediate schema.
- [ ] Dual-write uses same transaction or verified synchronization mechanism.
- [ ] Plan exists to drain old writers or run bridge/CDC/reconciliation.
- [ ] Backfill supports batching, checkpointing, retries, idempotency, and throttling.
- [ ] Post-checkpoint full re-scan and exception handling are included.
- [ ] Reconciliation covers NULLs, mappings, mismatches, and concurrent writes.
- [ ] New read path has fallback/shadow-read and metrics.
- [ ] Feature flag can halt or revert per compatibility matrix.
- [ ] NOT NULL/CHECK/indexes applied only after writers and data are ready.
- [ ] Contract separated from expand release with zero-dependency verification.
- [ ] Application rollback, DDL rollback, and data recovery are clearly distinguished.
- [ ] CI/CD pins artifacts, parameters, datasource, and archives phase evidence.
- [ ] Pause thresholds, operational owner, and forward-fix/restore plan are ready.

## 22. Conclusion

Adding a new column and switching read/write paths is a process of evolving the data contract between the database and all active application versions. The safe rollout path is **expand with a compatible column → prepare dual-write/fallback app → control old writers → batched backfill → reconcile → switch read path → enforce → contract in a later release**.

Liquibase manages structural changes and changeset history; backfill jobs may need independent checkpointing, retry, and throttling mechanisms. Preconditions guard execution conditions but do not replace controlling concurrent writers. Checksums protect changelog integrity but do not prove data was migrated accurately. When incidents occur, preserving the expanded schema and rolling back the application is usually safer than dropping columns; if data transformations were lossy, use controlled forward fixes or restores. Combining changelogs, changesets, preconditions, checksums, data verification, and Spring Boot/CI/CD pipelines makes the transition observable, pausable, and resumable phase by phase.
