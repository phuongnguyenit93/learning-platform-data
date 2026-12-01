# Synchronizing Imported Data Using Staging Tables and Upserts

When ingesting data from CSV files, APIs, partner systems, or other databases, writing rows straight into operational tables can break an entire batch over one malformed row, let stale data overwrite newer records, create duplicates on retries, or accidentally delete data when a snapshot has not finished loading.

A resilient pipeline uses **staging tables** to receive, normalize, and validate incoming data before publishing it to target tables. After validation, the system performs an **upsert** to insert new records or update existing ones by business key.

This lesson belongs to the **Database SQL** module, **Hands-on Project** chapter, topic **“Synchronizing Imported Data Using Staging Tables and Upserts”**. PostgreSQL serves as the primary example; later sections compare MySQL, SQL Server, Oracle, and SQLite.

## 1. Sync Pipeline and the Role of Staging

Typical pipeline:

1. Create a batch/import job with an idempotency key.
2. Bulk load raw input into raw staging.
3. Parse, normalize, and move rows into typed staging.
4. Validate data types, required fields, business rules, and access rights.
5. Reject or quarantine invalid rows; resolve duplicates within the batch.
6. Upsert by business key and source version.
7. Apply delete semantics matching incremental vs. full-snapshot mode.
8. Reconcile counts and checksums.
9. Update checkpoints and batch status inside an appropriate transaction.

| Area | Purpose |
|---|---|
| Raw staging | Retain raw source data for investigation and replay |
| Typed staging | Parsed data carrying validation status |
| Reject/quarantine | Store failed rows alongside error reasons |
| Target | Published business data |
| Batch metadata | Track status, row counts, mode, and checksums |

Staging isolates failures, supports retries, and shortens lock duration on target tables. Still, staging does not automatically make imports safe: you still need unique constraints, version policies, validation, and transactions. Raw data may contain sensitive information, requiring strict read permissions and retention controls.

## 2. Batch Metadata and Statuses

Every file or data delivery needs a stable batch ID and source batch key. A unique key prevents client retries from spawning duplicate batches for the same import.

PostgreSQL example:

```sql
CREATE TABLE import_batches (
    batch_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_name TEXT NOT NULL,
    source_batch_key TEXT NOT NULL,
    import_mode TEXT NOT NULL
        CHECK (import_mode IN ('INCREMENTAL', 'FULL_SNAPSHOT')),
    status TEXT NOT NULL,
    expected_rows BIGINT,
    received_rows BIGINT NOT NULL DEFAULT 0,
    accepted_rows BIGINT NOT NULL DEFAULT 0,
    rejected_rows BIGINT NOT NULL DEFAULT 0,
    inserted_rows BIGINT NOT NULL DEFAULT 0,
    updated_rows BIGINT NOT NULL DEFAULT 0,
    stale_rows BIGINT NOT NULL DEFAULT 0,
    checksum TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMPTZ,
    error_message TEXT,
    UNIQUE (source_name, source_batch_key)
);
```

Do not use a bare filename as an idempotency key if the same filename can be reused. Combine source identifier, file version, manifest ID, or checksum. Receiving the same batch key with a different checksum is a contract conflict—never silently treat it as a valid retry.

Suggested state machine:

```text
RECEIVING -> LOADED -> VALIDATING -> VALIDATED -> APPLYING -> APPLIED
                      |                         |
                      +------> REJECTED          +------> RETRYABLE / FAILED
```

Transitions should occur only when prerequisite steps succeed. If a worker crashes during `APPLYING`, you need a lease/heartbeat or a mechanism to determine whether the transaction already committed.

## 3. Designing Raw and Typed Staging

Raw staging typically stores external fields as text so a single malformed value does not abort bulk loading into typed columns:

```sql
CREATE TABLE raw_product_rows (
    batch_id BIGINT NOT NULL REFERENCES import_batches(batch_id),
    source_row_no BIGINT NOT NULL,
    raw_source_key TEXT,
    raw_sku TEXT,
    raw_product_name TEXT,
    raw_unit_price TEXT,
    raw_source_version TEXT,
    raw_operation TEXT,
    raw_payload TEXT,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (batch_id, source_row_no)
);
```

Typed staging holds parsed rows:

```sql
CREATE TABLE staging_products (
    batch_id BIGINT NOT NULL REFERENCES import_batches(batch_id),
    source_row_no BIGINT NOT NULL,
    source_name TEXT NOT NULL,
    source_key TEXT,
    sku TEXT,
    product_name TEXT,
    unit_price NUMERIC(12, 2),
    source_version BIGINT,
    source_updated_at TIMESTAMPTZ,
    operation TEXT NOT NULL DEFAULT 'UPSERT'
        CHECK (operation IN ('UPSERT', 'DELETE')),
    validation_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (validation_status IN ('PENDING', 'VALID', 'REJECTED')),
    error_code TEXT,
    error_message TEXT,
    row_hash TEXT,
    PRIMARY KEY (batch_id, source_row_no)
);
```

Retain `batch_id` and `source_row_no` to trace errors back to exact source rows. Only `VALID` rows are promoted to target. Never blindly cast raw text to `NUMERIC`/`TIMESTAMP`: parse field by field, log row-level errors, and load only valid values. Recording parser/schema versions helps when replaying after fixing parsing logic.

## 4. Business Keys and Target Constraints

A business key determines whether two rows represent the same entity. For example:
- Unique SKU within a catalog.
- Pair `(source_name, source_key)` when multiple sources maintain their own external keys.
- Pair `(tenant_id, external_customer_id)` when data is tenant-partitioned.

Target example:

```sql
CREATE TABLE catalog_products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_name TEXT NOT NULL,
    source_key TEXT NOT NULL,
    sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    source_version BIGINT NOT NULL,
    source_updated_at TIMESTAMPTZ,
    row_hash TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_seen_batch_id BIGINT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source_name, source_key)
);
```

A unique constraint is the foundation for upserts. A non-unique index will not stop two concurrent transactions from inserting the same key. Never pick mutable fields like name, description, or address as a business key.

If multiple sources update the same entity, define the authoritative master source, field-level ownership, source priority, and external-to-internal ID mapping. Never let “last import wins” become an accidental implicit policy.

## 5. Validation, Rejects, and Duplicates

Validation operates in layers:

| Layer | Example | Handling |
|---|---|---|
| Structural | Bad header, delimiter, or encoding | Fail batch |
| Data type | Unparseable price | Reject row |
| Required fields | Missing source key or SKU | Reject row |
| Domain | Negative price | Reject row |
| Referential | Nonexistent category | Reject or map |
| Authorization | Source not permitted to update tenant | Reject/fail batch |
| Quality threshold | Rejection rate exceeds threshold | Reject batch |

PostgreSQL example:

```sql
UPDATE staging_products
SET validation_status = 'REJECTED',
    error_code = 'REQUIRED_FIELD',
    error_message = 'source_key and sku are required'
WHERE batch_id = 42
  AND validation_status = 'PENDING'
  AND (
      NULLIF(TRIM(source_key), '') IS NULL
      OR NULLIF(TRIM(sku), '') IS NULL
  );
```

In production, bind the batch ID via the driver; never concatenate input values into SQL. Oracle SQL treats empty strings as NULL, whereas several other DBMSs distinguish them. Normalize consistently according to the source contract.

One batch can contain multiple rows for the same business key. Common policies: reject all duplicates, pick the highest version, or use an event sequence if the source guarantees ordering. Never rely on physical query execution order.

```sql
WITH ranked AS (
    SELECT s.*,
           ROW_NUMBER() OVER (
               PARTITION BY source_name, source_key
               ORDER BY source_version DESC,
                        source_updated_at DESC NULLS LAST,
                        source_row_no DESC
           ) AS rn
    FROM staging_products AS s
    WHERE batch_id = 42
      AND validation_status = 'VALID'
)
SELECT *
FROM ranked
WHERE rn = 1;
```

`source_row_no` is purely a technical tie-breaker. If two payloads share the same version yet differ in content, reject/quarantine the conflict rather than silently picking one. Never deduplicate solely via `MAX(version)`, because multiple rows tied at the same version would all qualify.

## 6. Upserts and Version Policies

A standard policy:

| Condition | Action |
|---|---|
| Target lacks the key | `INSERT` |
| Incoming version > target | `UPDATE` source-owned columns |
| Incoming version < target | Ignore stale row |
| Equal version, identical hash | Replay / no-op |
| Equal version, different hash | Conflict requiring investigation |

PostgreSQL:

```sql
INSERT INTO catalog_products (
    source_name, source_key, sku, product_name,
    unit_price, source_version, row_hash
)
VALUES ('supplier-a', 'P-100', 'SKU-100', 'Keyboard', 55.00, 12, 'hash-12')
ON CONFLICT (source_name, source_key)
DO UPDATE SET
    sku = EXCLUDED.sku,
    product_name = EXCLUDED.product_name,
    unit_price = EXCLUDED.unit_price,
    source_version = EXCLUDED.source_version,
    row_hash = EXCLUDED.row_hash,
    updated_at = CURRENT_TIMESTAMP
WHERE EXCLUDED.source_version > catalog_products.source_version;
```

`EXCLUDED` represents the proposed insert row. The version predicate prevents older batches from overwriting newer records. If the source lacks a version number, consider CDC sequences, LSN/binlog offsets, event numbers, ETags, or revision tokens. Bare timestamps can collide, suffer clock skew, or arrive out of order.

Update only columns owned by that source. Never allow a supplier import to overwrite `internal_note`, `created_by`, or `reviewed_at` managed by your application. NULL semantics must also be clear: NULL may mean clearing a field or omitting it. Use field-presence flags or patch formats when distinguishing the two; avoid `COALESCE` if an incoming NULL is meant to clear an existing value.

Row hashes are helpful when canonicalization is consistent across field ordering, decimals, timestamps, encoding, and NULL vs. empty string. Hashes do not replace unique keys or validation.

## 7. Incremental Sync vs. Full Snapshot

**Incremental sync** delivers only changes since the prior sync. An absent key does not mean deletion. Deletions require explicit tombstones/events carrying keys and versions.

**Full snapshot** delivers the complete dataset within a defined scope at a point in time. Absent keys may be deactivated only after:
- The source confirms the snapshot is complete.
- Expected row counts and checksums match.
- All raw rows have been loaded.
- Validation passes policy thresholds.
- Source/tenant scope is exact.
- No row rejections prevent identifying keys.

| Characteristic | Incremental | Full Snapshot |
|---|---|---|
| Contents | Changes only | Full scope |
| Absent key | Does not imply deletion | Can imply deletion once complete |
| Deletes | Tombstone / event | Set comparison / generation |
| Retries | By event / version | By snapshot key |

Example deactivation scoped strictly to the right source:

```sql
UPDATE catalog_products AS target
SET is_active = FALSE,
    updated_at = CURRENT_TIMESTAMP
WHERE target.source_name = 'supplier-a'
  AND target.is_active = TRUE
  AND target.last_seen_batch_id IS DISTINCT FROM 42;
```

Run this only after the full snapshot is complete and validated. If any snapshot row was rejected for missing `source_key`, you cannot know which keys were truly absent; the safe default is to skip deactivation. Soft deletes are usually easier to audit and roll back than hard deletes. `NOT IN` can produce surprising results if a subquery contains NULL; `NOT EXISTS` is generally clearer, though scope limits are still required.

## 8. Watermarks, Checkpoints, and Idempotency

Watermarks record progress: timestamps, event sequences, CDC log positions, LSN/binlog offsets, or snapshot generations. Do not rely solely on `MAX(updated_at)` if timestamps can tie or events arrive late. Use CDC sequences or cursors with deterministic tie-breakers per source contract. Overlap windows reduce missed-event risks but require idempotent upserts to absorb replays.

Update the checkpoint only after the target apply succeeds. If checkpoint and target live in the same database, update them in the same transaction. Across separate databases, use an outbox or replayable protocol.

Idempotency has multiple layers:
- Batch: unique `(source_name, source_batch_key)`.
- Row: unique business key on target.
- Version: accept only newer versions.
- Event: unique event ID/sequence.
- Side effects: outbox and deduplicating consumers.

If a worker crashes after committing the upsert yet before returning a response, retrying the same batch should read the existing result or replay idempotently. Update target, checkpoint, and batch status in a single transaction when in the same database. If external messages or API calls are needed, write to an outbox table inside the transaction and dispatch after commit.

## 9. Bulk Loading

| DBMS | Mechanism | Notes |
|---|---|---|
| PostgreSQL | `COPY FROM STDIN` | Drivers can stream data directly |
| MySQL | `LOAD DATA LOCAL INFILE` | Enable `LOCAL INFILE` only intentionally |
| SQL Server | `BULK INSERT`, `bcp`, `SqlBulkCopy` | File must be accessible to the service |
| Oracle | SQL*Loader, external tables | Well-suited for large loads |
| SQLite | Prepared batch inserts | Wrap inserts in a transaction |

PostgreSQL:

```sql
COPY raw_product_rows (
    batch_id, source_row_no, raw_source_key, raw_sku, raw_unit_price
)
FROM STDIN WITH (FORMAT CSV, HEADER TRUE);
```

MySQL:

```sql
LOAD DATA LOCAL INFILE 'products.csv'
INTO TABLE raw_product_rows
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES;
```

SQL Server:

```sql
BULK INSERT dbo.raw_product_rows
FROM 'D:\imports\products.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '0x0a');
```

Never concatenate user-supplied file paths into SQL. Validate files, cap sizes, and verify access permissions before loading. Oracle offers SQL*Loader and external tables; SQLite typically uses prepared batch inserts wrapped in a single transaction.

## 10. Upsert Differences Across DBMSs

| DBMS | Mechanism | Notes |
|---|---|---|
| PostgreSQL | `ON CONFLICT DO UPDATE` | Specify conflict target; use `EXCLUDED` |
| MySQL | `ON DUPLICATE KEY UPDATE` | Triggers on any matching unique key |
| SQL Server | `MERGE` or `UPDATE + INSERT` | Manage concurrency and unique constraints |
| Oracle | `MERGE INTO ... USING` | Source must be deduplicated |
| SQLite | `ON CONFLICT DO UPDATE` | Supported since SQLite 3.24 |

MySQL 8.0.19+ supports row aliases; `VALUES(column)` inside `ON DUPLICATE KEY UPDATE` is deprecated since 8.0.20. SQL Server `MERGE` requires testing for your version, triggers, and concurrency; `UPDATE`-then-`INSERT` inside a transaction also requires appropriate locking and unique constraints. Oracle `MERGE` must not match multiple source rows to the same target row. SQLite permits only one writer at a time.

## 11. Transactions, Chunking, and Publishing

One large transaction gives atomic batch commit/rollback, yet can hold locks too long and generate huge transaction logs. Chunked applies shrink transaction size, though readers may see partially updated data. Track chunk checkpoints, apply idempotently, and never mark the batch complete until every chunk succeeds.

When an entire snapshot must publish atomically, load into a new generation, validate/reconcile, and flip `active_generation_id` in a brief transaction. Readers query only the active generation; keep the prior generation temporarily for rollback before cleanup.

Only one worker should own a batch at a time. PostgreSQL can use `SELECT FOR UPDATE` or `FOR UPDATE SKIP LOCKED` to claim jobs. If `APPLYING` is committed before applying, use leases/heartbeats and recovery procedures. Two concurrent batches can still touch the same key; unique constraints prevent duplicates while source versions determine which update wins. Retry the full transaction on deadlocks or serialization failures.

## 12. Reconciliation and Testing

Track `received_rows`, `parsed_rows`, `accepted_rows`, `rejected_rows`, `unique_keys`, `inserted_rows`, `updated_rows`, `stale_rows`, `unchanged_rows`, `deactivated_rows`, and `error_rows` separately. Do not expect `received = inserted + updated`, because rejects, duplicates, stale rows, and no-ops occur. Define clearly whether each counter tracks rows, keys, or events.

| Scenario | Expected Outcome |
|---|---|
| New batch, all rows valid | Accurate upsert, `APPLIED` |
| Retry of same batch | Zero duplicates, zero repeated side effects |
| Duplicate key in batch | Rejected or winner chosen per policy |
| Stale incoming version | Ignored, newer target preserved |
| Same version, different hash | Conflict / rejected |
| Incremental missing key | Not deactivated |
| Complete full snapshot missing key | Scoped deactivation applied |
| Partial full snapshot | Deletion/deactivation skipped |
| Crash inside transaction | Target and status rolled back |
| Crash after commit before response | Retry reads `APPLIED` outcome |
| Two workers claim same batch | Only one worker acquires ownership |

Test with concurrent connections and out-of-scope rows to catch race conditions or under-scoped `UPDATE`/`DELETE` statements.

## 13. Securing Staging and Common Mistakes

- Import accounts should write only to staging and read needed lookups; apply accounts should write only permitted target columns.
- Never trust self-reported `tenant_id`/owner fields inside payloads.
- Bind all parameter values; never concatenate table names, file paths, or SQL fragments from inputs.
- Enforce limits on file size, row count, field length, and processing duration.
- Mask sensitive data in logs; enforce retention and audit policies.
- Never bulk load directly into typed target tables.
- Never mark `APPLIED` before committing.
- Never delete absent keys during incremental syncs.
- Never deactivate from partial snapshots or snapshots with key rejections.
- Never overwrite columns owned by the application or another source.
- Never retry non-idempotent side effects.
- Never rely on locally generated IDs as cross-system keys.
- Never reconcile by row count alone; verify keys and checksums.
- Never test only on SQLite when production runs a server DBMS.
- Never purge staging too early and destroy investigation/replay evidence.

## 14. Practice Exercises with Answers

1. **Why use staging?** Decouples ingestion from publishing; retains raw input for validation, rejection, deduplication, retries, and reconciliation.
2. **When is persistent staging needed?** When imports span multiple workers/connections or require post-incident investigation.
3. **Why does raw staging usually use TEXT?** Malformed values do not abort bulk loads into typed columns.
4. **What is a business key?** A stable business identifier for an entity, such as `(source_name, source_key)`.
5. **What constraint does an upsert require?** A unique/primary key or unique index on the business key.
6. **Two rows with the same key in one batch?** Reject the key or pick the newest version under guaranteed source ordering.
7. **Why does `source_version` matter?** Prevents stale batches/events from overwriting newer state.
8. **Same version, different hash?** Conflict/reject or resolve according to an approved policy.
9. **PostgreSQL upsert?** `INSERT ... ON CONFLICT DO UPDATE`.
10. **MySQL upsert?** `INSERT ... ON DUPLICATE KEY UPDATE`.
11. **SQL Server upsert?** `MERGE`, or `UPDATE` then `INSERT` inside a properly locked transaction.
12. **Oracle upsert?** `MERGE INTO ... USING`.
13. **Since when has SQLite supported UPSERT?** SQLite 3.24.0.
14. **Should an incremental batch delete missing keys?** No; absence does not imply deletion.
15. **When may a full snapshot deactivate missing keys?** Only once complete, properly scoped, matching counts/checksums, and passing validation.
16. **What is a tombstone?** An event or record indicating a key was deleted, usually carrying a version.
17. **Why retain tombstones?** Prevents late-arriving stale events from resurrecting deleted records.
18. **Why is `MAX(updated_at)` insufficient?** Timestamps can collide or events can arrive out of order.
19. **When should checkpoints be updated?** After the target apply succeeds, ideally inside the same transaction.
20. **Retry after commit before response?** Use the same idempotency key and return the recorded outcome of the prior batch.
21. **Why commit `APPLIED` in the target transaction?** Prevents batch status from diverging from committed target data.
22. **What is `last_seen_batch_id` used for?** Marks keys observed in a full snapshot.
23. **Should supplier imports update `internal_note`?** No, if the supplier does not own that field.
24. **Does NULL always mean delete?** No; distinguish absent fields from explicit NULLs.
25. **Why canonicalize row hashes?** Prevents logically identical data from hashing differently due to formatting differences.
26. **Why avoid `NOT IN` with NULLs?** Three-valued logic can break anti-joins; prefer `NOT EXISTS`.
27. **When should batches be chunked?** When a single transaction grows too large in logs, locks, or duration; requires checkpoints and idempotency.
28. **What to do on a partial snapshot?** Halt publishing and do not deactivate absent keys.
29. **Why test multiple connections?** Exposes race conditions, deadlocks, and duplicate job claims.
30. **Safe CSV pipeline?** Create batch, bulk load raw, verify manifest, parse/validate, deduplicate, transactional upsert, conditional snapshot deletes, reconcile, update status/checkpoint, and retain rejects per retention policy.

## 15. Pre-Publish Batch Checklist

- [ ] Stable, unique batch ID and source batch key.
- [ ] Import mode explicitly set to incremental or full snapshot.
- [ ] Source and tenant scope authenticated/authorized.
- [ ] Raw rows retain `source_row_no` and traceable payloads.
- [ ] Expected counts and checksums reconciled.
- [ ] Data types, required fields, domains, and references validated.
- [ ] Duplicate keys handled per policy.
- [ ] Source version / event cursor valid.
- [ ] Same-version payload hash conflicts detected.
- [ ] Unique constraint present on target for upsert.
- [ ] Only source-owned columns updated.
- [ ] NULL vs. absent field semantics clear.
- [ ] Delete/tombstone behavior matches import mode.
- [ ] Full snapshot deactivates only when complete and validated.
- [ ] Apply, checkpoint, and batch status use proper transactions.
- [ ] Retrying the same batch creates no duplicate data or side effects.
- [ ] Reconciliation passes.
- [ ] Audit/outbox, retention, and least-privilege permissions configured.
- [ ] Concurrency, deadlocks, and retries tested on production DBMS.

## 16. Conclusion

Synchronizing imported data with staging tables and upserts is a controlled pipeline, not just an `INSERT` with an `UPDATE` branch. Staging preserves source input so validation runs before publishing. Business keys paired with unique constraints identify entities. Source versions stop stale data from overwriting newer state. Batch IDs and idempotency keys make retries safe. Incremental syncs and full snapshots demand distinct deletion semantics. Transactions, checkpoints, and reconciliation ensure the system reports completion only after data is accurately applied.

A solid pipeline is re-runnable, explains why every row was accepted or rejected, blocks stale overwrites, and never publishes an incomplete snapshot.

## References

- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): upsert, conflict targets, and `RETURNING`.
- [PostgreSQL — COPY](https://www.postgresql.org/docs/current/sql-copy.html): bulk loading.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): locking and concurrency.
- [MySQL — INSERT ... ON DUPLICATE KEY UPDATE](https://dev.mysql.com/doc/refman/8.4/en/insert-on-duplicate.html): upsert.
- [MySQL — LOAD DATA](https://dev.mysql.com/doc/refman/8.4/en/load-data.html): loading data from files.
- [Microsoft Learn — MERGE](https://learn.microsoft.com/en-us/sql/t-sql/statements/merge-transact-sql): synchronizing target and source.
- [Microsoft Learn — BULK INSERT](https://learn.microsoft.com/en-us/sql/t-sql/statements/bulk-insert-transact-sql): bulk import.
- [Oracle — MERGE](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/MERGE.html): conditional insert/update.
- [Oracle — SQL*Loader](https://docs.oracle.com/en/database/oracle/oracle-database/19/sutil/oracle-sql-loader.html): bulk loading.
- [SQLite — UPSERT](https://www.sqlite.org/lang_upsert.html): `ON CONFLICT DO UPDATE`.
- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html): transactions and locking.
- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): parameterized queries and safe dynamic SQL.
