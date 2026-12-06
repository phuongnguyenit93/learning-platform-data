# Data Retention Policies and the Lifecycle of Related Data

## 1. Why Data Should Not Be Kept Indefinitely

In a Java application, successfully creating a record does not mean it should live forever. Orders, login histories, account profiles, analytics data, backups, events in a message broker, and file attachments all have different **usage purposes, useful lifetimes, preservation obligations, and deletion requirements**.

Keeping all data indefinitely inflates storage and index costs, makes queries and backups heavier, widens the blast radius of data breaches, and makes fulfilling valid deletion requests harder. Conversely, deleting too early can destroy transaction reconciliation, incident investigation, service recovery, or compliance recordkeeping.

A **data retention policy** specifies for **each data category**:

- Why the data is collected and must be retained.
- Which event starts the retention clock.
- How long data stays active, archived long-term, and queued for deletion.
- Who can access it and who approves policy changes.
- When data must be cold-archived, hidden from business workflows, anonymized, or deleted.
- When deletion must be paused, such as under a valid preservation requirement (*legal hold*).
- How the same rules apply across databases, caches, files, indexes, replicas, queues, logs, and backups.
- How execution of the policy and safe post-incident recovery are proven.

The goal is not merely saving storage. Data retention sits at the intersection of **business correctness, storage durability, security, privacy, recoverability, and performance**. This lesson places retention within the overall data lifecycle and shows how to implement it in Java with relational databases.

> **Note on examples:** Intervals like 7 days, 30 days, 180 days, or 1 year appearing in this lesson are **illustrative technical assumptions**. Actual retention periods must be determined by purpose, contracts, applicable regulations, data classification, and specialist review; there is no universal default number for every system.

## 2. Distinguishing Related Concepts

| Concept | Meaning | Common Confusion |
|---|---|---|
| **Retention** | Rules for keeping data for a duration or until a defined event | Does not mean "leave in active tables forever" |
| **Lifecycle** | Full journey of creation, usage, updates, closure, archival, deletion, and handling derived data | Retention is only one part of the lifecycle |
| **Archiving** | Moving rarely used data to a storage tier with matching access, cost, and performance | Moving to another store is not deletion |
| **Deletion / Purge** | Removing data from storage and processing scopes defined by policy | Deleting a row in primary does not erase backups |
| **Soft delete** | Marking a record hidden or retired, e.g., `deleted_at` | Payload still exists; insufficient to claim full erasure |
| **Anonymization** | Transforming data so individuals can no longer be identified under applicable criteria and context | Simply dropping names or hashing emails may still be re-identifiable |
| **Pseudonymization** | Replacing direct identifiers with codes that can still be linked back via additional data | Typically still requires protection as personal data |
| **Legal hold** | Suspending deletion of relevant data while a preservation obligation remains active | Does not mean all unrelated data should be kept forever |
| **TTL** (time to live) | Target timestamp or duration for an object to expire | Cache/DB TTL alone does not create a system-wide deletion workflow |
| **Backup retention** | How long backups/snapshots are kept | Differs from retention periods of individual business records |

**Retention does not require keeping all data in fast-access storage.** A record may finish active use yet still need archive retention for reconciliation. Conversely, active data not yet expired may still face access restrictions or processing halts if its usage purpose changes.

## 3. Viewing the Data Lifecycle as a State Machine

A simple model consists of:

1. **Collection/Creation:** Define purpose, owner, sensitivity classification, schema, and storage location.
2. **Active:** Read/written in business workflows; enforce correctness, access controls, and traceability.
3. **Closed:** Event triggering the retention clock, such as order completion or account closure.
4. **Archived:** Data no longer accessed frequently, still retained per policy.
5. **Eligible for purge:** Period expired, no valid retention purpose/exception remains, pre-deletion checks passed.
6. **Purged/anonymized per policy:** Execution outcome at the primary source and dependent systems.
7. **Post-deletion reconciliation:** Verify caches, replicas, indexes, files, events, and backup expiration schedules; retain only minimal permitted proof.

```mermaid
flowchart TD
    C["Collection / creation"] --> A["ACTIVE: in use"]
    A --> F["CLOSED: purpose or transaction ended"]
    F --> K{"Frequent access still needed?"}
    K -->|Yes| R["Keep in active store"]
    K -->|No| H["ARCHIVED: appropriate storage"]
    R --> T{"Retention period expired?"}
    H --> T
    T -->|No| R
    T -->|Yes| L{"Legal hold or other retention obligation?"}
    L -->|Yes| HOLD["Retain under control + periodic review"]
    HOLD --> L
    L -->|No| P["Purge / anonymize per policy"]
    P --> D["Clean dependent systems + reconcile"]
    D --> X["Confirm completion within committed scope"]
```

The diagram captures **business rules** and does not force every system to store those exact values in one column. For example, order payment status (`PAID`, `REFUNDED`) and data lifecycle state (`ACTIVE`, `ARCHIVED`) are **two independent concepts**. Avoid overloading one `status` column to express both business workflow and retention state.

When a record is held under a valid obligation, its retention clock may expire while purging remains blocked until the hold is lifted. Upon lifting, the system must **re-evaluate deletion eligibility** rather than arbitrarily extending retention by another random period.

## 4. Policies Must Be Defined per Data Category

Suppose an e-commerce system manages these categories:

| Data Category | Primary Purpose | Clock Trigger Event | Illustrative Strategy | Exceptions to Consider |
|---|---|---|---|---|
| Abandoned shopping cart | Support resuming shopping | Last activity timestamp | Delete after 30 days of inactivity | In-flight checkout or converted order |
| Completed order | Fulfillment, support, reconciliation | Transaction completion date per business definition | Reduce access after 90 days; retain per policy then delete/minimize identifiers | Disputes, refunds, accounting obligations |
| Application access logs | Error detection and operational monitoring | Log creation time | Short-term retention; aggregate metrics before deletion | Security investigations or evidence preservation |
| Login tokens | Session authentication | Expiration or revocation time | Delete promptly when unused; short TTL | Active session controls |
| Exported report files | Provide file download | File creation or link expiration | Auto-expire; delete files and download grants | Reports retained per contract |
| DB backups | Disaster recovery | Snapshot/backup creation time | Retain per recovery window and rotation schedule | Investigations, incidents, or special restores |

These illustrative policies **are not legal rules**. The table simply shows that each data category needs its own decision; never apply log retention periods to invoices or vice versa.

A policy table in governance documentation typically needs at minimum:

- **Category name and source systems:** Database/table, bucket, topic, search index.
- **Data owner / steward:** Point of contact for business decisions and data scope control.
- **Purpose and retention basis:** Why it is kept and what conditions end the need to retain it.
- **Trigger milestone, duration, and calculation rule:** Creation date, account closure date, transaction completion date, contract end date, etc.
- **Action on expiration:** Delete, verified anonymization, or migrate tier for another interval.
- **Exceptions, access control, and approvals:** Legal holds, disputes, security, change authority.
- **Dependent system scope:** Caches, replicas, outboxes, partners, logs, archives, backups.
- **Measurement/control mechanisms:** Job cadence, backlog thresholds, audits, restore tests.

## 5. Calculating Retention Deadlines: The Start Trigger Matters More Than the Day Count

### 5.1. Choosing the Right Trigger Event

If a policy states "retain for 180 days," ask **180 days starting from when?**

Consider an order created on Jan 01 and completed on Jan 20:

- Measured from `created_at`: earlier expiration.
- Measured from `completed_at`: later expiration.
- Measured from dispute closure date: later still.
- For data serving an active ongoing contract: the clock **may not have started yet**.

Store anchor events such as `closed_at`, policy version, and computed expiration (`retention_until`). Do not rely solely on `updated_at`: adding metadata or running a technical backfill could inadvertently extend retention without basis.

### 5.2. An Explicit Formula

For a category with a fixed duration after a trigger event:

```text
retention_until = retention_trigger_at + retention_period
eligible_for_purge =
    now >= retention_until
    AND lifecycle_state allows deletion
    AND no active hold
    AND no other valid obligation to retain
```

In practice:

- Calculating durations in **calendar days** vs. **hours** can differ across daylight saving transitions; standardize time zones and rounding rules.
- Store timestamps as instants (e.g., PostgreSQL `TIMESTAMPTZ`, Java `Instant`), converting to display time zones separately.
- If the trigger milestone is corrected, define rules to recalculate expiration and log provenance.
- When multiple obligations apply simultaneously, do not mechanically pick the shortest period. Determine when all active retention grounds have ended.
- When a policy upgrades from version 1 to version 2, plan how it applies to existing records; never silently delete records early merely from deploying new configuration.

### 5.3. Storing the Decision Alongside the Record

Rather than guessing from creation dates on every job run, you can persist:

```text
record_id         : record identifier
data_category     : data category
lifecycle_state   : ACTIVE | CLOSED | ARCHIVED
closed_at         : retention trigger timestamp
retention_until   : projected deletion eligibility timestamp
policy_version    : rule version applied
legal_hold        : whether deletion is blocked
```

This exact layout is not mandatory. In large systems, policy rules may live in a dedicated service; either way, you must be able to explain **why a record has that expiration timestamp**.

## 6. Persistence Design in PostgreSQL and Java

The example below illustrates a closed business record using PostgreSQL and Java JDBC. The `180 days` interval is illustrative; real systems must configure intervals per record category and approved policy.

### 6.1. Illustrative Schema

```sql
CREATE TABLE retained_records (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    category TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (lifecycle_state IN ('ACTIVE', 'CLOSED', 'ARCHIVED')),
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_at TIMESTAMPTZ,
    archived_at TIMESTAMPTZ,
    retention_until TIMESTAMPTZ,
    policy_version TEXT,
    legal_hold BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (
        lifecycle_state = 'ACTIVE'
        OR closed_at IS NOT NULL
    ),
    CHECK (
        lifecycle_state <> 'ARCHIVED'
        OR archived_at IS NOT NULL
    )
);

CREATE INDEX ix_retained_records_purge
    ON retained_records (retention_until, id)
    WHERE lifecycle_state IN ('CLOSED', 'ARCHIVED')
      AND legal_hold = FALSE
      AND retention_until IS NOT NULL;

CREATE TABLE erasure_outbox (
    event_id BIGSERIAL PRIMARY KEY,
    record_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ
);
```

The schema intentionally separates:

- `lifecycle_state`: whether data is still in active workflows.
- `retention_until`: expiration computed from policy, not from last read time.
- `legal_hold`: deletion block modifiable independently.
- `policy_version`: traces which policy created the deadline.
- `erasure_outbox`: emits notifications to purge derived data after the source transaction succeeds.

**In production**, do not let arbitrary processes set `legal_hold = FALSE`. Placing or lifting a hold must go through authorized actions with reasons, approvals, and minimal audit trails having their own retention policy. The boolean here only demonstrates row-level locking coordination.

### 6.2. Closing a Record and Setting Retention Deadline

```sql
UPDATE retained_records
SET lifecycle_state = 'CLOSED',
    closed_at = now(),
    retention_until = now() + INTERVAL '180 days',
    policy_version = 'closed-record-v1',
    updated_at = now()
WHERE id = :record_id
  AND tenant_id = :tenant_id
  AND lifecycle_state = 'ACTIVE'
RETURNING id, closed_at, retention_until;
```

The `WHERE` conditions ensure only an active record for the matching tenant transitions. If zero rows update, the application must inspect whether it is already closed or missing—never reset the retention clock from scratch.

When moving from `CLOSED` to `ARCHIVED`, preserve existing `closed_at` and `retention_until` unless valid grounds require recalculation. A retried archive job must not push back deletion by resetting `closed_at = now()`.

### 6.3. Batch Purge Job Guarded by Retention and Legal Hold

In PostgreSQL, you can select up to 100 eligible rows, lock them safely for concurrent workers, and emit deletion events in the **same transaction**:

```sql
WITH candidates AS (
    SELECT id
    FROM retained_records
    WHERE lifecycle_state IN ('CLOSED', 'ARCHIVED')
      AND retention_until IS NOT NULL
      AND retention_until <= now()
      AND legal_hold = FALSE
    ORDER BY retention_until, id
    LIMIT 100
    FOR UPDATE SKIP LOCKED
),
deleted AS (
    DELETE FROM retained_records AS r
    USING candidates AS c
    WHERE r.id = c.id
    RETURNING r.id, r.tenant_id
),
events AS (
    INSERT INTO erasure_outbox (record_id, tenant_id, event_type)
    SELECT id, tenant_id, 'RECORD_ERASED'
    FROM deleted
    RETURNING event_id
)
SELECT count(*) AS deleted_count FROM events;
```

One transaction wraps the entire statement. If writing to the outbox fails, source deletion does not commit either. `FOR UPDATE SKIP LOCKED` helps multiple workers avoid colliding on locked rows; it **does not** guarantee strict global ordering and does not replace backlog monitoring.

Critical concurrency-safety points:

- Tasks setting or clearing `legal_hold` must modify the **same row** inside a controlled transaction. If a hold commits before the purge job locks the row, the job skips it; if the job deleted and committed first, a later hold cannot resurrect the data.
- Therefore, define a **pre-deletion cutoff**, hold-propagation latency, and coordination with governance teams. If holds can originate outside the database or sit in unprocessed queues, checking a boolean column alone is insufficient.
- If other tables have foreign keys referencing the data, `DELETE` can fail. Design deletion semantics explicitly: controlled cascades, deleting children in the transaction, or retaining minimal policy-allowed metadata. Never slap `ON DELETE CASCADE` on every table just to silence errors.
- For large deletion volumes, batch work, rate-limit, handle timeouts/deadlocks, and monitor deleted counts. Huge single deletions cause lock contention, WAL spikes, and query slowdowns.
- Do not copy `payload` into the outbox or logs just to announce deletion. If `record_id` can still identify a user, the outbox record itself needs retention and access control.

### 6.4. Java Job Execution with Explicit Transaction

```java
import javax.sql.DataSource;
import java.sql.*;

public final class RetentionPurgeJob {
    private final DataSource dataSource;

    public RetentionPurgeJob(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long purgeOneBatch() throws SQLException {
        String sql = """
            WITH candidates AS (
                SELECT id
                FROM retained_records
                WHERE lifecycle_state IN ('CLOSED', 'ARCHIVED')
                  AND retention_until IS NOT NULL
                  AND retention_until <= now()
                  AND legal_hold = FALSE
                ORDER BY retention_until, id
                LIMIT 100
                FOR UPDATE SKIP LOCKED
            ),
            deleted AS (
                DELETE FROM retained_records AS r
                USING candidates AS c
                WHERE r.id = c.id
                RETURNING r.id, r.tenant_id
            ),
            events AS (
                INSERT INTO erasure_outbox
                    (record_id, tenant_id, event_type)
                SELECT id, tenant_id, 'RECORD_ERASED'
                FROM deleted
                RETURNING event_id
            )
            SELECT count(*) FROM events
            """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                long deletedCount;
                try (PreparedStatement statement =
                         connection.prepareStatement(sql);
                     ResultSet result = statement.executeQuery()) {
                    result.next();
                    deletedCount = result.getLong(1);
                }

                connection.commit();
                return deletedCount;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

This is a **batch worker**; it omits scheduling, coordination tables, observability, rate limiting, and DB privileges. Schedulers should continue polling batches only while resources and policy permit. If `commit()` fails due to a dropped connection, the batch outcome may be unknown; subsequent runs will skip already-deleted rows, while committed outbox events must still be published idempotently.

**Putting deletion in a transaction does not mean all dependent data is erased.** The outbox is only a safely replayable signal. Downstream workers must delete caches, files, and indexes by ID with retries, and the system must monitor backlog age.

### 6.5. When to Use Partitions Instead of Row-by-Row Deletion?

When data is massive, immutable, and cleanly time-bucketed, time partitioning helps drop expired chunks cheaply. However, you can drop or detach a partition only when **every record in that partition** is eligible for deletion without legal holds, differing retention rules, or dependencies that must stay.

A "January" partition may contain a single record under legal hold; dropping the whole partition violates policy. In that case, isolate held records or delete selectively. Partition layouts must be designed around data and policy from the start rather than overriding per-category evaluation.

## 7. Archiving: Retaining Longer Without Keeping Everything Hot

When data is rarely accessed yet still required, archiving reduces load on transactional systems. An archive design must clarify:

- **Goal:** Shrink transactional tables, restrict access, cut costs, or support audits?
- **Integrity:** How do you ensure the archive holds complete records, accurate schema versions, and verified checksums or counts?
- **Handover boundary:** Delete source records only after the archive is written, verified, and compliant with policy.
- **Readability:** Data format, schema versions, encryption keys, metadata, and expected restore duration.
- **Access control:** Who may restore data, and are approvals and audit logs required?
- **Final expiration:** Archives have **the same or an explicitly approved separate retention rule**; moving data does not reset the clock.

Illustrative workflow:

```mermaid
sequenceDiagram
    participant S as Retention scheduler
    participant D as Primary database
    participant A as Archive storage
    participant V as Verification
    participant P as Purge worker

    S->>D: Select CLOSED records eligible for archival
    D-->>S: Payload + metadata + policy_version
    S->>A: Write encrypted, identified archive package
    A-->>S: Storage confirmation
    S->>V: Verify checksum/metadata + readability
    V-->>S: Verified
    S->>D: Mark archived / store pointer
    Note over D,A: DB and object-storage writes do not automatically share a transaction
    P->>D: Delete hot payload per confirmed workflow
    Note over P,A: Archive remains subject to its own retention and deletion rights
```

Database and object-storage writes usually **do not share an ACID transaction**. If the app crashes mid-flow, idempotency and job state must enable safe resumption; never delete source data merely upon receiving a network ACK from the archive without verifying content/retrievability per policy.

Archiving is not backup: backups restore the system to a point in time; archives retain and retrieve data under long-term or infrequent-access policies. They have different retention periods, integrity checks, and access controls.

## 8. Deleting a Record Is Not Just Deleting One Row

A personal record may be replicated across many systems:

```mermaid
flowchart TD
    API["Java service / request"] --> DB[("Primary DB")]
    DB --> REP[("Replica")]
    DB --> CDC["CDC / message broker"]
    DB --> BAK[("Snapshot / backup")]
    API --> CACHE["Cache / session"]
    CDC --> IDX[("Search index")]
    CDC --> ANA[("Analytics / warehouse")]
    API --> FILES[("Object storage / attachments")]
    API --> LOG["App log / tracing / audit"]
    IDX --> CLIENT["Read model / UI"]
```

**Derived data also has a lifecycle.** When the primary deletes a record:

- Replicas must receive the delete or apply independent policy if decoupled.
- Caches, sessions, and CDNs may still hold copies until TTL expiration or invalidation.
- Search indexes, warehouses, and read models may not have processed the delete event yet.
- Attachments, thumbnails, and exports must link back to the source ID so cleanup can find them.
- CDC streams, dead-letter queues, and brokers may retain event payloads or identifying keys.
- Logs/traces may hold sensitive data if full requests/responses were logged; "deleting an order" does not scrub logs.
- Backups/snapshots may retain older versions until backup expiration, even after primary deletion.

Therefore, maintain a **data lineage/inventory map**: which fields go where, who owns each destination, what retention each copy carries, and how delete events propagate.

### 8.1. Differences Between Soft Delete and Hard Delete

```sql
-- Soft delete: only marks as retired
UPDATE user_profiles
SET deleted_at = now()
WHERE id = :user_id AND deleted_at IS NULL;

-- Hard delete: removes row from table's logical model
DELETE FROM user_profiles
WHERE id = :user_id;
```

Soft deletion helps undo mistakes or hold a grace period. Yet payloads persist in the database, indexes, backups, and replicas; privacy obligations remain in force. Hard deletion removes the row from the table's logical dataset, yet typically **does not mean instantaneous secure erasure on every storage block**: MVCC, WAL, snapshots, and backups have separate lifecycles.

When stronger erasure guarantees are required, define infrastructure scope, backup expiration policies, encryption, key management, and execution proof. *Cryptographic erasure* (destroying relevant encryption keys) works only when keys are isolated to the erasure scope and no plaintext copies or recoverable keys remain unexpectedly.

### 8.2. Anonymization Is Not Just Swapping an ID

Example:

```text
Before: customer_email = "a@example.com", order_total = 120, city = "X"
After:  customer_email = SHA256(email),    order_total = 120, city = "X"
```

The result above is **unlikely to be truly anonymous**: emails can be guessed from common wordlists, remaining attributes can link against other sources, and a mapping table might exist. If replacing an ID leaves the data linkable to a person, it usually remains pseudonymized data needing continued protection.

If statistical use remains valid, design aggregated datasets at the required granularity, evaluate re-identification risk, and avoid keeping raw data indefinitely just "in case we need it later."

## 9. Backups, Restores, and the Risk of Resurrecting Deleted Data

Durability and erasure create a real tension: backups exist to **recover data**, yet older backups can hold records already deleted from live systems.

### 9.1. Two Separate Lifetimes to Manage

**Business data lifetime:** when records are no longer retained across active systems and related replicas/archives.

**Backup lifetime:** how long specific backups are kept before rotation or destruction, based on snapshot schedules and recovery policies.

You cannot promise that a successful `DELETE` on primary means every backup immediately erased that record. Document technical limits and compliance behavior clearly, restrict backup access, and ensure backups expire on schedule.

### 9.2. Restores Must Avoid "Resurrecting" Deleted Data

Suppose Day D1 takes a backup; Day D2 processes a user's deletion request; Day D3 restores from D1's backup. Bringing the restored backup straight online can re-expose deleted data.

A safe procedure requires:

1. Restoring the backup into an isolated environment with restricted access.
2. Identifying deletion events or hold decisions that occurred **after the backup timestamp**.
3. Re-applying verifiable deletion events and current retention rules; reconciling uncertain events.
4. Serving the verified restored dataset only according to the recovery plan.
5. Recording actual data loss (RPO) and recovery time (RTO).

Replay/tombstone mechanisms or deletion ledgers help recovery, yet that ledger itself must be **data-minimized, access-controlled, and retained under its own schedule**. Never retain full deleted payloads inside a "deletion log" indefinitely.

## 10. Legal Holds and Controlled Exceptions

Some data reaching its deletion deadline relates to disputes, audits, investigations, or active preservation duties. In those cases, apply a **targeted purge pause**.

An appropriate workflow includes:

1. **Intake:** Verify authorized requester, record scope, purpose, effective timestamp, and legal/policy basis.
2. **Apply hold before deletion:** Record hold state where the purge job checks; avoid lag between approval systems and the database.
3. **Restrict access:** Held data still needs security and purpose-limited processing.
4. **Periodic review:** Check whether holds remain necessary to avoid accidental indefinite retention.
5. **Release hold:** Log authorized release; re-evaluate retention and safely queue expired data for processing.

Example:

```sql
UPDATE retained_records
SET legal_hold = TRUE,
    updated_at = now()
WHERE id = :record_id
  AND tenant_id = :tenant_id;
```

The SQL statement is a tiny part of the workflow. You must have **authentication, authorization, time-bounded audit reason logging, synchronization, and race-resolution rules** before considering a legal hold effective.

Do not interpret releasing a hold as permission to immediately delete everything without checking business preconditions and other retention bases. Maintain independent evaluation per data category.

## 11. When to Use TTL, Schedulers, and Triggers?

| Mechanism | Strengths | Limitations to Control |
|---|---|---|
| **Built-in cache/DB TTL** | Concise; ideal for temporary data with clear lifespans | Deletion may be asynchronous; hard to guarantee cross-system erasure |
| **Scheduled jobs in Java** | Controls policy logic, holds, batching, auditing, retries | Needs ops setup, duplicate-run locking, backlog and resource monitoring |
| **DB jobs/partition retention** | High volume near data; can be fast | Easy to over-delete on bad predicates; complex exceptions hard to express |
| **Event-driven workflows** | Reacts promptly on account closure/contract end | Events arrive late, duplicated, or lost; still needs reconciliation scans |
| **Manual approval flows** | Suited for sensitive exceptions and legal holds | Unsuitable as primary high-volume deletion path |

Usually it is best to **combine** them:

- Business state-change events to set `retention_until` promptly.
- Scheduled jobs scanning due records in bounded batches while respecting legal holds.
- Outbox/CDC to instruct dependent systems to purge or anonymize.
- Reconciliation jobs to spot overdue records, stuck events, or post-incident drift.
- Audits and compliance summary reports for data owners.

TTL can serve as an enforcement tool for part of a policy; **TTL does not replace policy**.

## 12. Performance, Availability, and Schema Evolution

Retention directly affects databases and Java workloads:

**Indexes and queries:** Accumulating expired records bloats indexes, hurts cache hit ratios, and burdens vacuuming. Periodic pruning or partitioning improves speed and operational cost.

**Job load:** Massive purges spike WAL, locks, and I/O, degrading API latency. Small batches, off-peak scheduling, throttling, and expiration-targeted indexes reduce impact. Never run unbounded purges during peak traffic just because records are "due."

**Availability:** If archival or the broker is temporarily down, jobs should pause dependent deletion steps and retry safely. Pauses must be monitored so they do not silently turn into indefinite retention.

**Correctness and concurrency:** Active business updates and purge jobs must coordinate. Never decide to purge based on an old `SELECT` followed by an unconditional delete; re-check conditions inside the write transaction.

**Schema evolution:** Archives and backups may hold older schemas. When types, enums, relations, or table splits change, maintain a plan to read/restore/delete older archives even when current Java models no longer carry those fields.

**Security:** Purge accounts should have least privilege; jobs do not need plaintext payload read access if only IDs and timestamps are needed. Encryption, secret management, restricted backup access, and separation of hold-approval vs. purge duties reduce operational mistake risks.

## 13. Measurement and Alerting

Never conclude a policy is working just because a scheduler reported "job succeeded." Track outcome-oriented metrics:

| Metric | Meaning | Signal to Investigate |
|---|---|---|
| **Overdue records** | Past-due records not yet purged, excluding valid holds | Continuously rising or exceeding approved threshold |
| **Age of oldest overdue** | Oldest unprocessed expired record | Deletion SLA breached |
| **Purge success / failure / retry** | Rows completed, failed, retried | Constraint errors, deadlocks, or logic bugs |
| **Hold coverage** | Count and duration of holds, last review timestamp | Holds lingering long without review |
| **Downstream erasure lag** | Time from source deletion to cache/index/file removal | Stuck events, slow workers, unresponsive targets |
| **Archive verification failure** | Read-back mismatch on checksum, counts, or schema | Risk of pruning source without safe archive |
| **Backup expiration drift** | Backups exceeding approved lifetime | Snapshot store not rotating |
| **Restoration reconciliation** | Restore count and post-restore deletion replays | Risk of data "resurrection" |

Observability data should favor **counts, technical event codes, and statuses**, avoiding sensitive user details in metrics, logs, or alerts. For example, `purge_overdue_count{category="session"}` suffices for alerting; never put user emails in metric labels.

A critical alert is **data remaining past the deletion completion deadline**, even when schedulers keep running cleanly.

## 14. Common Design Mistakes

### 14.1. Setting One Global TTL for Every Table

Orders, security logs, carts, and backups lack shared retention bases. A single TTL can erase reconciliation records too early while holding sensitive data too long. Classify and assign distinct start triggers.

### 14.2. Soft-Deleting and Assuming All Erasure Obligations Are Met

`deleted_at` only changes visibility in selected queries. Payloads remain reachable via direct SQL, backups, exports, or code missing `deleted_at` filters. Implement final purging and guard access paths.

### 14.3. Using `updated_at` to Count Retention Age

Heartbeat updates, address syncs, or metadata writes can push retention out forever. Define dedicated business trigger events and explicit recalculation policies.

### 14.4. Archiving and Immediately Deleting Source Data

If an archive is incomplete, decryption keys fail, or schemas mismatch without checks, pruning the source loses data. Delete only after verification and keep recovery steps for mid-flow failures.

### 14.5. Ignoring Caches, Logs, Search Indexes, and Backups

The primary table may be clean while copies remain elsewhere. Designs must map every place data flows and assign deletion ownership.

### 14.6. Letting Legal Holds Flow Through Queues Unsynchronized with Purges

A hold may be approved yet not reflected at the source flag. The purge job sees "no hold" and deletes the record. Define hold effective points, guard races between the two actions, and pause purges if hold state is untrusted.

### 14.7. Restoring from Old Backups and Serving Traffic Immediately

Deleted records can reappear. Restoration is part of the data lifecycle and must replay deletion events or reconcile before serving restored data.

## 15. Practice Scenarios

### Exercise A — Policy Design

A Java application stores three data groups:

- Unpurchased shopping carts.
- Completed orders.
- API access logs.

Fill in the columns: **purpose, owner, trigger, illustrative duration, archive, purge, hold, potential copy locations, and reconciliation method**. Explain why all three groups must not share one TTL.

### Exercise B — Race Between Legal Hold and Purge

A record has `retention_until` in the past. Concurrently:

- Worker A prepares to delete the record.
- An authorized staff member submits a legal hold request.

Describe transactions, row locks, and "effective hold" rules to avoid deleting a record the system already confirmed it would retain. Point out limitations of using only `legal_hold BOOLEAN` when approvals come from another service.

### Exercise C — Restore Re-Exposing Deleted Data

Monday creates a backup. Tuesday deletes a record upon a valid request. Wednesday restores Monday's backup due to an incident.

Propose how to detect and re-remove the deleted record before serving traffic. What **kind of evidence** must the reconciliation store keep, who can access it, and how do you keep that evidence from becoming a new sensitive data store?

### Exercise D — Measuring Retention Quality

Suppose an hourly scheduler reports success, yet overdue records grow from 1,000 to 200,000 over one week. Pick at least three metrics to pinpoint the root cause: policy predicates, legal holds, locks, deadlocks, missing indexes, insufficient capacity, downstream errors, or unrecorded trigger events.

### Implementation Hints

For each exercise, follow the sequence: **identify data category → retention basis and trigger → lifecycle state → purge blockers → transactional execution → dependent systems → outcome verification**. When diagnosing a failure, examine both **correctness** of keep/delete decisions and **performance/availability** of the execution pipeline.

## 16. Pre-Production Policy Checklist

1. Do you have a data-category inventory, data owners, purposes, and source/destination systems?
2. Are approved durations accurate per category and obligation? Who can modify them?
3. Are clock triggers precisely defined and tested for reopenings, refunds, and disputes?
4. Do you store `policy_version` or equivalent to explain `retention_until` timestamps?
5. Do archives include checksums, access controls, readability, schema evolution, and separate deletion schedules?
6. Can legal holds take effect prior to purge, with approval proof, periodic review, and safe release?
7. Do purge jobs use atomic delete predicates, batching, proper locking, timeouts, retries, and conflict handling?
8. Do dependent systems—caches, indexes, files, brokers, warehouses—have concrete deletion/reconciliation paths?
9. Do backups have independent expiration policies, access restrictions, and safeguards against resurrecting deleted data?
10. Are overdue counts, backlogs, downstream lag, alerts, and on-call owners in place?
11. Have you tested failures between archival and pruning, unknown commits, duplicate jobs, restores, and replication lag?
12. Are logs/audits proving deletion prevented from lingering too long or retaining unnecessary sensitive data?

**Closing Principle:** A data retention policy is an **operational and business rule spanning the entire data lifecycle**, from collection through archival, deletion, and recovery. Solid Java persistence implementation must make explicit **why data is kept, how long it stays, when it may be deleted, which exceptions halt deletion, and how completion is verified within the committed scope**.
