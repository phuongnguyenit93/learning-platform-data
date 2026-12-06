# Hard Delete, Soft Delete, and Cold-Archived Data

## 1. Three Distinct Concepts in the Data Lifecycle

When a record is no longer needed for daily operations, the system must decide **where the record is still kept**, **who can still see it**, and **when it is completely removed**. Three operations often grouped together are hard delete (*physical deletion*), soft delete (*logical deletion*), and cold archive (*cold storage archival*). They address different needs.

- **Hard delete:** removes the row or resource from the source data store via an actual delete operation, such as `DELETE FROM ...`. Afterward, normal queries no longer see the record in that table. Deleting the row does not automatically erase every copy in caches, logs, backups, or other systems right away.
- **Soft delete:** keeps the record in the data store while marking it as deleted from the business perspective, typically via `deleted_at` or a status flag. Active queries must exclude this record; restoration may be feasible.
- **Cold archive:** moves infrequently accessed data to a storage tier optimized for long-term retention and cost, accepting that retrieval may be slower or incur retrieval fees. The data still exists and must remain findable, verifiable, and restorable when needed.

This lesson belongs to the **Data Lifecycle** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. The goal is choosing data models, schemas, queries, indexes, and Java persistence boundaries suited to each policy, while protecting consistency under transactions, connection failures, or concurrent requests. Security, schema evolution, backups, and performance also change depending on how data is deleted or archived.

### Quick Comparison Table

| Criterion | Hard Delete | Soft Delete | Cold Archive |
| --- | --- | --- | --- |
| Still in hot table? | No, after successful deletion | Yes, but marked/hidden | May remain temporarily during transfer; typically pruned after verifying archive |
| Primary purpose | Remove data no longer retained | Hide from business flows while keeping undo capability | Retain rarely used data, reducing load on hot tier |
| Active queries | Deleted rows not visible | Must filter out deleted rows | Typically not queried directly from active tables |
| Recovery | Requires backups or recovery mechanism | Can clear deletion marker if policy allows | Read/load from cold store and reconstruct data |
| Access time | Not applicable to deleted rows | Similar to hot data if still in the same DB | Can be slower from seconds to hours, depending on tier |
| Storage cost | Reduces logical data in source; physical space reclaimed per DB | Still pays storage and index costs | Typically lowers storage cost; may incur retrieval/conversion fees |
| Key risks | Losing needed data, broken relations, out-of-sync backups | Queries missing filter, sensitive data lingering long-term | Incomplete/corrupt archive, unreadable later, pruning source too early |
| Means deleted everywhere? | No | No | No |

**Two axes to separate:** whether a record **is considered active** is a business decision; **which storage tier** a record resides in is a storage decision. A soft-deleted record may still be moved to cold storage if policy requires preserving history. A cold-archived record may still have to be permanently purged when its retention period expires.

## 2. Running Scenario: Customer Support Tickets

Consider a Java system managing support tickets. A ticket is created, handled by staff, closed, and may be deleted by the user from their personal list. Some long-closed tickets are retained for lookup, though rarely reopened.

Example rules:

1. Tickets that are `OPEN` or `IN_PROGRESS` appear in working queues.
2. Users may **soft-delete** tickets per permissions; the ticket no longer appears in active lists.
3. Tickets that are `CLOSED` and meet retention eligibility can be **moved to cold storage** along with contents, attachments, and verification metadata.
4. Only after the cold archive copy is verified readable does the system **hard-delete the source data** per policy.
5. Once retention expires, an authorized process executes **deletion across remaining stores**, including corresponding cold copies per policy.

Thresholds such as "how many days after closing to archive" or "how many years to retain" are parameters of product, security, and compliance policies. Never pick a universal default for every organization.

Business state `CLOSED`, deletion marker `deleted_at`, and tiering state must remain semantically independent:

```text
Processing state:    OPEN ──> IN_PROGRESS ──> CLOSED

Business visibility: ACTIVE ──soft delete──> HIDDEN
                            <──restore──

Storage location:    HOT ──freeze──> ARCHIVING
                                  │
                         write + verify archive
                                  ▼
                       COLD_VERIFIED ──prune source──> COLD_ONLY
                                                            │
                                              expired / approved purge
                                                            ▼
                                                         PURGED
```

Not every product needs every state above. The diagram separates actions rather than forcing every record through all steps.

## 3. Schema Design for Hot Data

The PostgreSQL example below captures business fields and the deletion marker. `storage_state` coordinates tier migration; records are pruned from the table once the cold archive is verified.

```sql
CREATE TABLE tickets (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_id      BIGINT NOT NULL,
    subject       VARCHAR(240) NOT NULL,
    body          TEXT NOT NULL,
    status        VARCHAR(20) NOT NULL DEFAULT 'OPEN',
    version       BIGINT NOT NULL DEFAULT 0,
    storage_state VARCHAR(16) NOT NULL DEFAULT 'HOT',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at     TIMESTAMPTZ,
    deleted_at    TIMESTAMPTZ,

    CONSTRAINT ck_ticket_status
        CHECK (status IN ('OPEN', 'IN_PROGRESS', 'CLOSED')),
    CONSTRAINT ck_ticket_storage
        CHECK (storage_state IN ('HOT', 'ARCHIVING')),
    CONSTRAINT ck_ticket_version CHECK (version >= 0)
);

CREATE INDEX idx_tickets_owner_active
    ON tickets (owner_id, updated_at DESC, id DESC)
    WHERE deleted_at IS NULL AND storage_state = 'HOT';
```

In this example, the hot table only has two storage states: `HOT` and `ARCHIVING`. Once the source row is pruned, it no longer sits in `tickets`; `COLD_ONLY` is represented by an *archive manifest*, rather than leaving an empty stub row in the source table.

The partial index above fits queries listing active tickets per owner. It is a PostgreSQL option; other DBs have different syntax or optimization strategies. Create indexes only when real query measurements show benefits outweighing write and index maintenance costs.

**Important invariant:** soft deletion does not change `status`. A `CLOSED` ticket may not be soft-deleted; an `OPEN` ticket that is soft-deleted still retains business status `OPEN` in stored data. If you want to forbid certain combinations, the service must enforce corresponding transition rules.

## 4. Soft Delete: Hiding, Restoring, and Access Boundaries

### 4.1. Conditional Deletion Marking

Instead of deleting the row, the application sets the deletion timestamp and increments the version:

```sql
UPDATE tickets
SET deleted_at = CURRENT_TIMESTAMP,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :id
  AND owner_id = :owner_id
  AND version = :expected_version
  AND deleted_at IS NULL
  AND storage_state = 'HOT'
RETURNING id, version, deleted_at;
```

Names `:id` and `:expected_version` above are illustrative parameter placeholders; in plain JDBC, use `?` in `PreparedStatement` or a library supporting named parameters.

The `owner_id` condition guards access scope directly in the write statement in this simple example. Production systems also check permissions and appropriate tenant/object scopes. `version` prevents a stale request from deleting a freshly edited record. `storage_state = 'HOT'` prevents deletion while the row is frozen for archival.

### 4.2. Every Read Path Must Be Consistent

```sql
SELECT id, owner_id, subject, status, version, updated_at
FROM tickets
WHERE owner_id = :owner_id
  AND deleted_at IS NULL
  AND storage_state = 'HOT'
ORDER BY updated_at DESC, id DESC
LIMIT 25;
```

Places where soft-delete filters are easily forgotten:

- Record detail by ID, lists, search, and autocomplete APIs.
- Statistical reports: "still active" tickets and "ever created" tickets have different definitions.
- `JOIN` queries: child rows still exist and can leak details of hidden tickets if joins or authorization are sloppy.
- Exports, caches, search indexes, and events forwarded to other services.
- Business `UPDATE` statements: block modifying soft-deleted rows unless using dedicated restore/edit permissions.

The repository layer should expose explicit methods such as `findVisibleById` and `findDeletedByIdForAdmin` instead of one generic method that arbitrarily bypasses filters. With ORM default filters, carefully inspect native queries, reports, batch jobs, and code paths that bypass filters.

### 4.3. Restoring a Soft Delete

```sql
UPDATE tickets
SET deleted_at = NULL,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :id
  AND owner_id = :owner_id
  AND version = :expected_version
  AND deleted_at IS NOT NULL
  AND storage_state = 'HOT';
```

Specify who has permission to restore and the time window allowed for restoration. If another record claimed the same business key while the record was soft-deleted, restoring can violate unique constraints. Never assume restoration always succeeds.

### 4.4. When Should Soft Delete Be Used?

Soft deletion fits "trash bin" features, time-limited undo, business auditability, or approval workflows before real deletion. Downsides are that storage does not shrink, many queries must check the deletion marker, personal data remains present, and enforcing invisibility across all services takes discipline.

**Soft deletion does not satisfy a permanent data-erasure requirement** when the requirement obliges the system to stop storing the data after a deadline. Pair it with policy-driven retention/deletion workflows, including across related copies.

## 5. Hard Delete: Removing from Source Table and What Remains

The simplest SQL:

```sql
DELETE FROM tickets WHERE id = :id;
```

Yet this command is usually too broad in real systems: it can delete in-progress tickets, bypass permissions, and ignore version conflicts. For a policy permitting deletion only after marking, make conditions explicit:

```sql
DELETE FROM tickets
WHERE id = :id
  AND deleted_at IS NOT NULL
  AND version = :expected_version
RETURNING id;
```

A `0 rows` result can mean nonexistent, ineligible, or concurrently modified; the service must classify this per API contract and access rights. For post-archive source pruning, conditions differ: prune only once the archive is **verified**, and updating the manifest state alongside deleting the row must share one DB transaction.

### 5.1. Foreign Keys, Child Data, and Cascading Effects

Suppose a ticket has multiple comments or file references:

```sql
CREATE TABLE ticket_comments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id BIGINT NOT NULL REFERENCES tickets(id),
    content TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

With the default foreign key above, the DB blocks deleting a ticket that is still referenced. Options:

- Delete child records in a controlled order first, then delete the parent, within the same DB transaction.
- Choose `ON DELETE CASCADE` when ownership semantics genuinely require child data to vanish with the parent.
- Block deletion if related data must still be retained.
- Archive both the ticket and child data before pruning source rows; the manifest must verify the archive package contains all components.

`ON DELETE CASCADE` does not automatically delete objects outside the DB, such as files in object storage or records in search engines. It can also delete far more rows than expected, so evaluate relationship graphs and affected row counts carefully.

### 5.2. Deleting a Row Does Not Immediately Reclaim Disk Bytes

In PostgreSQL, row updates/deletes operate under MVCC. Deleted rows may linger as dead tuples until cleanup such as `VACUUM` makes space reusable; in most cases space is reused inside the table before the OS sees the file shrink. `VACUUM FULL` has distinct locking/cost characteristics and should not be run casually on live systems. Other DBMSs have their own space-reclamation mechanisms.

Furthermore, WAL/redo logs, replicas, snapshots, backups, application logs, caches, and downstream systems can keep traces of data on independent schedules. **Deleting the source row differs from deleting data across the whole ecosystem**. If the goal is erasing data for security or privacy requirements, maintain an inventory of where data lives and a handling procedure for each location.

### 5.3. When Should Hard Delete Be Used?

- When retention expires and there is no valid reason to keep storing the data.
- When data was created in error or duplicated, provided consequences in related tables are handled.
- When data has been successfully moved to cold storage and policy permits pruning the hot copy.
- When executing a data-removal workflow, including replica systems per policy.

Hard deletion is difficult to undo; require dedicated privileges, batch limits, affected-row checks, and recovery mechanisms when applied broadly.

## 6. Cold Archive: Moving Location Without Changing Data Meaning

**Cold data** is data that must be kept yet is accessed rarely, such as tickets closed months ago, historical vouchers, or events kept for reconciliation. A cold store may be:

- A dedicated database or cluster for historical data.
- Historical tables or partitions separated from daily transactional workloads.
- Object storage holding compressed bundles, JSON, Parquet, or agreed formats; depending on storage tier, objects may require a restore step before downloading.
- Specialized archive storage with immutability, time-based retention, or audit workflows.

"Cold" describes access characteristics and storage economics, **not necessarily a specific technology or file format**. A historical table in the same DB might not reduce load on the source system. Conversely, JSON files in object storage can be cheap yet hard to search or restore without metadata and reader tooling.

### 6.1. What Does a Sufficient Cold Archive Entry Need?

An archive package should explicitly include or reference:

1. **Stable identifier:** `ticket_id`, source system, tenant/owner, version at snapshot time.
2. **Complete content:** required business fields, relations/comments/attachments within the defined scope.
3. **Schema/format version:** structure version, charset, timestamps/time zones, and decoding instructions.
4. **Integrity:** checksum of the exact stored bytes, size, record counts, and read-back verification proof.
5. **Retrieval metadata:** managed archive key/URI, storage timestamp, retention deadline, state, lookup index.
6. **Security:** encryption in transit/at rest, key management, restricted read permissions, access logs, separation of restore and delete rights.
7. **Recovery procedure:** how to download, verify checksums, decrypt, convert schemas, and decide whether to restore into the DB or merely export for viewing.

Never just save a file path in the database and consider the archive done. Paths can be wrong, files truncated, or decryption keys unavailable. Completion status should require **reading back and verifying**.

### 6.2. Archive Catalog (*Manifest*)

The manifest must survive after the source row is deleted, so this example omits a foreign key from `ticket_archive_manifest.ticket_id` to `tickets.id`.

```sql
CREATE TABLE ticket_archive_manifest (
    ticket_id       BIGINT PRIMARY KEY,
    archive_key     TEXT NOT NULL UNIQUE,
    source_version  BIGINT NOT NULL,
    state           VARCHAR(16) NOT NULL DEFAULT 'REQUESTED',
    checksum_sha256 CHAR(64),
    object_bytes    BIGINT,
    requested_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    verified_at     TIMESTAMPTZ,
    retention_until TIMESTAMPTZ NOT NULL,

    CONSTRAINT ck_archive_state
        CHECK (state IN ('REQUESTED', 'VERIFIED', 'PRUNED')),
    CONSTRAINT ck_archive_source_version
        CHECK (source_version >= 0),
    CONSTRAINT ck_archive_object_bytes
        CHECK (object_bytes IS NULL OR object_bytes > 0)
);
```

Manifest state meanings:

- `REQUESTED`: archive job recorded; source record must be frozen before taking a consistent snapshot.
- `VERIFIED`: cold object written and read-verified; manifest records checksum/format/required proof. Source record may remain to guard pruning.
- `PRUNED`: source record deleted in a matching DB transaction; manifest continues pointing to the valid cold archive.

A `PRUNED` record **does not mean permanently deleted**; it only means the hot copy was pruned. When archive retention expires and deletion is allowed, run a separate workflow tracking deletion of the cold object, metadata, caches, and related copies.

## 7. Safe Hot-to-Cold Migration Flow

A DBMS cannot natively wrap an external object-storage write inside an ACID transaction. Therefore, design a **retryable, reconcilable multi-step workflow** where deletion steps are blocked until sufficient proof exists.

```mermaid
flowchart TD
    A[Eligible CLOSED ticket] --> B[Freeze source + create REQUESTED manifest]
    B --> C[Read consistent snapshot]
    C --> D[Write archive package with deterministic key]
    D --> E[Read back and verify checksum, schema, components]
    E --> F{Complete and matching version?}
    F -- No --> R[Record error; keep source; retry or investigate]
    R --> C
    F -- Yes --> G[Update manifest to VERIFIED]
    G --> H[DB transaction: lock + delete source + manifest PRUNED]
    H --> I[Look up via manifest and cold store]
```

### Step 1 — Select Data and Freeze

Select only tickets meeting approved policy (e.g., closed, no pending workflows, not under investigation hold). To prevent snapshot mutations during export, transition `storage_state` to `ARCHIVING` with a version-conditional update. All business write paths must reject edits to `ARCHIVING` tickets, or use an equivalent consistent snapshot mechanism.

```sql
BEGIN;

UPDATE tickets
SET storage_state = 'ARCHIVING',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :ticket_id
  AND status = 'CLOSED'
  AND storage_state = 'HOT'
  AND deleted_at IS NULL
  AND version = :expected_version
RETURNING id, version;

-- If not exactly one row updated: ROLLBACK and classify reason.
-- Use the new version from RETURNING as source_version in manifest.

INSERT INTO ticket_archive_manifest (
    ticket_id, archive_key, source_version, retention_until
) VALUES (
    :ticket_id, :deterministic_archive_key,
    :new_source_version, :retention_until
);

COMMIT;
```

Here both DB statements must run in **one transaction on the same connection**. Choosing a deterministic `archive_key` per ticket and archive attempt lets a worker check results after timeouts. If a job retries, do not blindly insert a new manifest; read the existing manifest, inspect the source, and resume from a valid state.

**Implementation precondition:** all write paths to tickets and child data included in the archive package must honor the freeze rule or be captured via a consistent snapshot. Freezing only the `tickets` row while allowing new comments in child tables yields an inconsistent archive package. If business rules demand continued writes, design a snapshot plus incremental change-sync mechanism.

### Step 2 — Full Export and Verification

After obtaining a consistent snapshot, the worker:

1. Reads the record and child rows within retention scope.
2. Serializes in a versioned format; includes fields, timestamps, relations, and required attachments.
3. Writes to cold storage using the deterministic key; ensures duplicate writes cannot create uncontrolled duplicate copies.
4. Reads back the stored package, recomputes the SHA-256 checksum, and checks counts, format, and decryptability/openability.
5. Writes checksum, size, and `state = 'VERIFIED'` to the manifest after verification succeeds.

If export fails, **keep the source data**. If cold storage succeeded yet the response was lost, the worker checks the object by deterministic key and checksum before re-uploading. Never assume "saved" merely because the upload call threw no exception.

### Step 3 — Prune Source in a DB Transaction

Pruning must confirm the manifest is `VERIFIED`, the source remains frozen, and versions match. Illustrative logic inside one transaction:

```sql
BEGIN;

-- Lock manifest so workers do not race on state transitions.
SELECT state, source_version
FROM ticket_archive_manifest
WHERE ticket_id = :ticket_id
FOR UPDATE;

-- Application must confirm state = 'VERIFIED'
-- and source is frozen at the exact source_version.
DELETE FROM tickets
WHERE id = :ticket_id
  AND storage_state = 'ARCHIVING'
  AND version = :source_version;

-- Proceed only if DELETE affected exactly one row.
UPDATE ticket_archive_manifest
SET state = 'PRUNED'
WHERE ticket_id = :ticket_id
  AND state = 'VERIFIED';

-- COMMIT only if UPDATE affected exactly one row;
-- if any check fails, ROLLBACK.
COMMIT;
```

This example omits child tables. If comments or attachments reference the ticket, handle them in the same workflow before deleting—either via ordered deletion inside the transaction or carefully evaluated cascades. **Never delete before verifying the archive holds all required child objects.**

Statement order inside the transaction can be adjusted for foreign keys and implementation details, but **it must commit atomically** so the manifest never claims the source was pruned while the row still exists, or vice versa.

### Step 4 — Lookup and Restoration

Ticket lookup can check the hot table first. If absent and the user has history-read permission, look up the manifest by ID, distinguish `REQUESTED`/`VERIFIED`/`PRUNED`, and then retrieve from cold storage.

Do not always promise synchronous responses. Cold tiers may require creating a restore job, returning a request ID, and notifying when data is ready. For APIs, you can design `POST /archive-restores` to initiate the job and `GET /archive-restores/{id}` to poll status. When importing data back into the DB, handle ID/business-key conflicts, schema conversion, and access controls; consider read-only publication instead of restoring as an active ticket.

## 8. Java: Persistence Boundaries and Orchestration

Java code should separate business behavior from SQL and cold-storage details:

```text
HTTP/API or scheduled job
          |
TicketService / ArchiveCoordinator
          |
          +--> TicketRepository       --> Hot DB
          +--> ArchiveManifestStore   --> Metadata DB
          +--> ArchiveObjectStore     --> Cold store
          +--> Audit / metrics        --> Logs and observability
```

The service layer decides **whether a record is eligible for deletion or archival**, **which permissions apply**, and **what the next state is**. The repository handles DB access, parameterized queries, and result mapping. The archive store handles writing/reading/deleting cold packages, checksums, and infrastructure errors. A transaction manager coordinates changes within the same DB; object-store calls cannot be treated as part of a standard JDBC transaction.

### Example: Soft Delete Method in JDBC

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TicketRepository {
    private final DataSource dataSource;

    public TicketRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean softDelete(long ticketId, long ownerId, long expectedVersion)
            throws SQLException {
        String sql = """
            UPDATE tickets
            SET deleted_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP,
                version = version + 1
            WHERE id = ?
              AND owner_id = ?
              AND version = ?
              AND deleted_at IS NULL
              AND storage_state = 'HOT'
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, ticketId);
            statement.setLong(2, ownerId);
            statement.setLong(3, expectedVersion);
            return statement.executeUpdate() == 1;
        }
    }
}
```

Java text blocks in the example require a Java version supporting them (Java 15+). `false` means zero (not one) rows updated; the service must classify "not found," "unauthorized," "already deleted," "archiving," or "version changed" per policy, rather than treating it as a DB error.

### Pseudocode Example: Orchestrating Archive Across Multiple Systems

```text
archive(ticketId):
    job = db.freezeSourceAndCreateManifest(ticketId)   // 1 DB transaction
    snapshot = db.readConsistentFrozenSnapshot(job)    // includes child data
    archiveObject = coldStore.putOrVerify(job.archiveKey, snapshot)
    coldStore.readBackAndVerify(archiveObject)
    db.markVerified(job, archiveObject.checksum)
    db.pruneSourceAndMarkPruned(job)                    // 1 DB transaction

onFailure(job):
    recordFailure(job)
    keepSourceData()
    retryWithSameJobAndArchiveKeyIfSafe()
```

`freezeSourceAndCreateManifest` must handle an already-existing job rather than always inserting a duplicate; `pruneSourceAndMarkPruned` must guard version, state, and affected row count. Never wrap the entire file-upload step inside a long-lived DB transaction, because long transactions hold connections/locks and heighten contention risk.

## 9. Transactions, Concurrency, and Idempotency

### 9.1. Two Requests Deleting the Same Row Concurrently

Suppose A and B both read version `7`. A soft-deletes successfully, bumping version to `8`. B runs the conditional update `version = 7` and affects `0 rows`. Checking the version directly in SQL prevents B from overwriting A's operation.

For HTTP `DELETE`, some APIs return `204` even on repeated delete calls, while others distinguish nonexistent or conflict. **Idempotency is about effect on system state**, not requiring every call to return the exact same HTTP code. Document the contract clearly so clients know when to retry.

### 9.2. Concurrent Soft Delete and Archival

If a worker tries to freeze a record for archival while a user tries to soft-delete it, both updates check `version` and `storage_state`. Whichever succeeds first leaves the other seeing unmet conditions so it can re-evaluate against the new state. Once frozen for archive, delete APIs must not unconditionally modify the hot row.

If a **permanent erasure** request arrives during an archive job, the policy flow must prioritize blocking restoration or halting archival under proper authority. Never assume archiving automatically satisfies privacy erasure.

### 9.3. Retrying After Network Failures

| Failure Point | Unknown State | Recovery Approach |
| --- | --- | --- |
| Before creating manifest | DB may not have job yet | Look up state by `ticket_id` and job key |
| After upload, before writing `VERIFIED` | Object may already exist | Check object by deterministic key and checksum; finish verification |
| After `VERIFIED`, before prune | Hot row may still exist | Check manifest and source; retry conditional prune |
| Network error right at prune commit | Commit may have succeeded | Re-read `PRUNED` manifest and source row presence |
| Deleting expired cold copy | Object and manifest may diverge | Record stateful delete job, verify outcome, then finalize metadata |

On deadlocks or serialization failures, roll back and retry the **entire DB transaction** if business rules allow, bounded by time and attempt limits. Never blindly retry deletions or exports without a job ID/idempotency key.

## 10. Security, Privacy, Retention, and Backups

### 10.1. Permissions and Data Scope

- **Soft delete:** users may only delete records within their permitted scope; viewing trash and restoring may have different permissions than deleting.
- **Hard delete:** restrict to authorized tasks/identities, considering business approval if needed; emit audit entries without unnecessary sensitive payload data.
- **Cold store:** encrypt data in transit and at rest, restrict read access, manage long-term encryption keys, log accesses, and test decryptability over time.
- **Multi-tenancy:** every hot query, manifest, and restore flow must bind tenant/owner context safely. Looking up a global `ticket_id` without permission checks is an authorization bug.
- **Sensitive data:** never place credentials or secrets in storage paths, error logs, or object names; avoid leaving unmanaged copies in temporary directories.

### 10.2. Retention and True Erasure Requests

Model retention policies explicitly: what is kept, why, who approves, expiration deadline, and exception holds (when allowed). When the deadline arrives:

1. Verify no policy hold still retains the data.
2. Record an identified deletion task to avoid wrong deletions and enable post-failure reconciliation.
3. Delete cold objects and scoped copies/versions according to provider capabilities and policy.
4. Update catalog state after verifying the action, recording minimal required proof without re-storing sensitive data.
5. Account for caches, search indexes, replicas, and backup retention policies. Some backups have independent expiration schedules and limited selective-deletion support.

**Retention ≠ archive ≠ backup.** Retention defines how long and under what rules data is kept; archiving optimizes storage for rarely accessed data; backups serve disaster recovery. Pruning hot rows after archival does not replace backups. Having backups also does not guarantee archived packages remain readable.

### 10.3. RPO, RTO, and Recoverability

Once tickets are pruned from the hot DB, backups of the hot DB may retain only the manifest. To restore history, you need **both the manifest and the archive objects**, encryption keys, format metadata, and a synchronized restore procedure. Define:

- **RPO:** maximum acceptable data loss upon recovery.
- **RTO:** maximum acceptable recovery duration.
- **Restore testability:** fetch a sample archive, read and verify checksums, apply schema conversions, and deliver accurate data to authorized users.
- **Failure independence:** store copies and encryption keys with fault tolerance at appropriate layers.

If a system can reach archive objects yet lost the manifest, users may no longer know which object to read; if it has the manifest yet lost decryption keys, the archive may likewise become unusable.

## 11. Performance, Capacity, and Tier-Migration Cost

Soft deletion can bloat hot tables and grow indexes. Queries frequently filter `deleted_at IS NULL`, so partial indexes or partitioning can help if supported by the DB and justified by measurements. Pruning data with one massive `DELETE` can hold locks long, spike log/replication lag, and shift query plans. On large tables, prune in small batches with checkpoints, rate limits, and progress tracking; for time-partitioned data, partition management operations are sometimes more efficient than row-by-row deletion, though locks, constraints, and recoverability still require assessment.

Cold migration also has costs beyond storage fees:

| Category | What to Measure |
| --- | --- |
| Hot capacity | Table/index size, active row count vs. soft-deleted row count |
| Archive throughput | Records and bytes exported per hour, bundle size, compression ratio |
| Cold retrieval | Restore request duration, read fees, access frequency, high-percentile latency |
| Data drift | Manifests stuck in `REQUESTED`, `VERIFIED` unpruned, missing objects |
| DB impact | Transaction duration, lock waits, pool saturation, WAL/redo, replication lag |
| Reliability | Verification failures, retries, dead-letter jobs, sample restore success |
| Security | Access grants, unusual access, encryption key age, data-expiration evidence |

Never optimize by gut feeling of "fewer rows." Compare query and write loads before and after pruning; evaluate object-storage costs, retrieval fees, bandwidth, metadata storage, operations, and recovery drills.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Soft-deleting yet missing filters in reports or APIs | Exposes hidden data, skews metrics | Standardize repositories; audit all read paths and permissions |
| Merging business status and storage state in one `status = 'DELETED'` column | Ambiguous transitions, hard to restore | Separate `status`, `deleted_at`, and `storage_state` by meaning |
| Running raw `DELETE` on related data | FK violations or unintended cascading deletes | Map child tables, use transactions, define explicit constraints |
| Assuming hard delete removes data everywhere | Copies persist elsewhere | Track caches, replicas, backups, objects, and retention limits |
| Pruning hot data immediately when upload returns OK | Incomplete or undecryptable archive | Read back, verify checksum and child data before pruning |
| Missing manifest or versioned format | Cannot look up or parse older archives | Store catalog, schema version, and test restores |
| Archiving concurrently with business updates | Inconsistent snapshot | Versioned freeze or consistent snapshot design |
| Connection drop followed by blind create/delete retry | Duplicate archives or wrong deletions | Stable job ID/key, state reconciliation, bounded retries |
| Ignoring access controls on cold storage | Historical data leaks | RBAC/tenant isolation, encryption, and access auditing |
| Changing schemas without checking old archives | Cannot read historical packages | Schema versions, reader migrations, backward-compatibility tests |

## 13. Lab: From Active Ticket to Cold Storage

Run this on a test DB and a simulated object store or directory (managed as a separate store). Even with a simulated store, implement checksums and read-back verification to grasp the purpose of verification. Never use real customer data.

### Requirements

1. Create the `tickets` table and sample rows: open tickets, closed tickets, and soft-deleted closed tickets.
2. Write a list query showing only `deleted_at IS NULL` and `storage_state = 'HOT'` rows with a limit and stable ordering.
3. Implement `softDelete` in JDBC with `PreparedStatement`, checking ownership and `expectedVersion`; test two concurrent deletes with the same version.
4. Implement soft-delete restoration, verifying behavior when the record has moved to `ARCHIVING`.
5. Create the manifest and archive job for an eligible ticket; freeze source, snapshot data, write file with schema version, and compute SHA-256.
6. Simulate failure after upload but before `VERIFIED`; rerun the job and prove no uncontrolled duplicate archive is created.
7. Read back the file, verify checksum, set `VERIFIED`, then run the transaction pruning the source and setting `PRUNED`.
8. Look up the archive via the manifest and perform a restore to read history; do not assume restoring as an active ticket is always valid.
9. Simulate a missing comment or checksum mismatch; verify the job refuses to prune and source data remains intact.
10. Measure DB size, lookup latency, and restore time before/after; document expiration policy and how data is purged across copies.

### Acceptance Criteria

- No hidden ticket appears in active queries or gets modified via normal update paths.
- Concurrent requests never lose a committed change; version conditions block stale writers.
- Hot data is never pruned unless the manifest verified the archive and all components are present.
- If the job fails at any step, state can be inspected and safely resumed or recovered without assuming remote calls failed.
- `PRUNED` tickets remain discoverable and readable from cold storage with accurate content and access checks.
- Policy-compliant expiration/deletion verification exists, along with backup plans and restore drills for both metadata and objects.

### Self-Assessment Questions

1. Why does `deleted_at IS NOT NULL` not mean data has been erased from disk?
2. Is a ticket with `status = 'CLOSED'` and `deleted_at = NULL` soft-deleted?
3. If a ticket is deleted from the hot table while a copy remains in cold storage, has the system performed permanent data deletion?
4. If an upload finishes yet times out before returning a response, how do you resume without creating duplicate archives?
5. Why do archives require schema versions, checksums, manifests, and read-back verification?
6. Why can you not open a JDBC transaction and assume an object-storage write will roll back with it?
7. When two workers attempt to archive the same ticket, what conditions prevent both from freezing or pruning it concurrently?
8. What data can a deletion triggering `ON DELETE CASCADE` affect?
9. Once records move to cold storage, is backing up the hot table enough to restore full history?
10. What is the difference between **removing from a list**, **deleting from the hot DB**, **deleting from cold storage**, and **deleting from replicas/copies**?

Mastery of data lifecycle design shows in choosing the right **operation**, protecting **invariants**, verifying **where data actually lives**, and recovering cleanly from errors. Soft deletion enables undo; hard deletion removes rows from the source; cold archival holds rarely accessed data on another tier. Combining them safely requires authorization rules, retention deadlines, accurate queries, clear DB transactions, and reconcilable workflows across non-DB systems.
