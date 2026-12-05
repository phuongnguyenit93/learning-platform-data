# Deletion Policies, TTL, and Data Remaining in Backups

When a user requests account deletion, the application may call `CassandraRepository.deleteById(...)` and afterward no longer read the profile. This **does not mean** every copy of personal data has vanished from disk, replicas, snapshots, backups, analytics exports, or search systems. Apache Cassandra is an LSM-tree-based distributed database: deletes are usually recorded via *tombstones*, while physical data reclamation and backup lifecycles follow separate mechanisms.

In the **Security** chapter of **Spring Data Cassandra**, three distinct goals must be separated:

1. **Stop serving data through the application and active queries.**
2. **Eliminate data from live serving storage copies**, accounting for replicas, tombstones, repairs, and compaction.
3. **Expire retention in backups and secondary systems**, or ensure recovery procedures do not reintroduce previously deleted data.

Spring Data Cassandra supports entity mapping, repositories, `CassandraTemplate`, and CQL for reads/writes/deletes. However, security and retention policies must be designed at the system level—you cannot rely solely on a `delete` method or a TTL setting.

## 1. Data Lifecycle Model After Writes and Deletes

Suppose an application stores an account's data in three places: a profile table, a sessions table, and an activity table denormalized for monthly lookups. Cassandra distributes each partition across multiple replicas per the keyspace's replication strategy.

```mermaid
flowchart TD
    A[Application writes data] --> B[(Cassandra replicas)]
    B --> C[Memtable / SSTable / commit log]
    B --> D[Snapshots, backups, exports]
    E[DELETE or TTL expiration] --> F[Tombstone / expired data]
    F --> G[Queries no longer return live data]
    F --> H[Conditional repair and compaction]
    H --> I[Live storage gradually reclaimed]
    D --> J[Retention policy and backup destruction]
    J --> K[End of backup lifecycle]
    D --> L[Restore from older backup]
    L --> M[Must replay deletion requests]
```

| Concept | What Actually Happens | Security Consequence |
| --- | --- | --- |
| Keyed `DELETE` | Cassandra records a timestamped deletion marker to reconcile with data versions | Reads may no longer return the row, yet old bytes can remain on disk |
| `USING TTL` / `default_time_to_live` | Values are written with an expiration timestamp; once expired, they cease to be live data | TTL is an expiration policy, not an instant secure-erase command |
| Tombstone | Deletion/expiration metadata retained so stale replicas do not resurrect data | Compaction and repair govern when old data can be reclaimed |
| Compaction | Merges SSTables and may reclaim eligible data/tombstones | Does not clean up independent snapshots or backup files |
| Snapshot / backup | Preserves SSTable files or exported copies from a point in time | May retain data written before `DELETE` or TTL expiry |
| Restore | Reloads data from a past point in time | Can resurrect deleted data unless newer deletion requests are reconciled |

**Phrase to remember:** "No longer readable" is a verifiable state of the access path; "erased everywhere" requires controlling storage lifecycles, replicas, copies, and restores.

## 2. Understanding TTL Correctly: Bounding Data Lifetime

TTL (*Time To Live*) fits data with a clear expiration window, such as login sessions, one-time verification codes, temporary records, or events permitted to live for a fixed period.

### 2.1. TTL in CQL Applies to Written Data

Suppose a table stores access sessions by identifier key:

```sql
CREATE TABLE session_by_id (
    tenant_id text,
    session_id uuid,
    user_id uuid,
    token_digest text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, session_id))
);
```

Set a seven-day lifetime on data inserted in a write statement:

```sql
INSERT INTO session_by_id (
    tenant_id, session_id, user_id, token_digest, created_at
) VALUES (?, ?, ?, ?, ?)
USING TTL 604800;
```

TTL in Cassandra attaches to **written cell values**, not an arbitrary standalone timer running for an entire Java entity. Once a value's TTL expires, reads treat it as expired; physical bytes and tombstones still depend on compaction and storage policies.

You can inspect remaining TTL seconds on an existing column:

```sql
SELECT TTL(token_digest)
FROM session_by_id
WHERE tenant_id = ? AND session_id = ?;
```

`TTL(column)` returns remaining seconds when the column has a TTL and is still live. `null` should not be interpreted as "physically erased": it can also indicate a value without a TTL or a cell no longer present in the read view.

### 2.2. Table-Level Default TTL

For a table dedicated solely to ephemeral data, you can choose:

```sql
ALTER TABLE session_by_id
WITH default_time_to_live = 604800;
```

This sets the default TTL for **subsequent applicable writes** according to Cassandra's rules; do not assume it rewrites TTLs on all legacy rows. Explicit TTLs on write statements can override default TTL behavior depending on version and configuration. Test re-writes, partial-column updates, and pre-existing data migrations.

| Option | Fits When | Avoid When |
| --- | --- | --- |
| Per-write `USING TTL n` | Different data items have different retention limits in the same table | Another write path forgets to supply TTL |
| `default_time_to_live` | All rows in the table share the exact same retention policy | Mixing short-lived and long-lived data in one table |
| On-demand `DELETE` | Access must be revoked or data deleted before TTL expires | Waiting for TTL to expire after receiving a deletion request |
| Policy-driven cleanup job | Deleting across multiple tables/partitions or reconciling state | Full-cluster scans and unbounded bulk deletes |

TTL does not replace data classification. If customer profiles are kept for 5 years while verification codes may only be kept for a few minutes, design separate storage paths and retention policies rather than applying one TTL across every table for convenience.

### 2.3. Easily Overlooked Details

- **Re-writing refreshes the TTL of written columns.** If an application updates a session on every request, the lifetime of rewritten columns can extend; ensure this matches whether session policy requires "absolute expiration" or "inactivity timeout."
- **Expiring TTLs create tombstone pressure.** High volumes of TTL-expired rows, varying TTLs inside one partition, and queries scanning across expired rows increase latency.
- **TTL does not guarantee removal from backups.** Snapshots taken before TTL expiry still hold the raw bytes; restore tooling may honor expiration metadata, yet that does not erase the backup files themselves.
- **Clocks and Cassandra versions matter.** TTL relies on timestamps; synchronize node clocks, keep TTLs within supported limits for your Cassandra version, and test restore behavior.
- **Columns without TTL do not vanish alongside another column.** For full user-data deletion requests, inspect every column, table, and write path—never infer the whole row vanished just because `token_digest` expired.

## 3. DELETE, Tombstones, Repairs, and Zombie Data Risk

To invalidate a session before TTL expiry, CQL requires the full partition key:

```sql
DELETE FROM session_by_id
WHERE tenant_id = ? AND session_id = ?;
```

This statement writes a deletion marker. It does **not** overwrite existing SSTable bytes at execution time, nor propagate deletes to backups outside Cassandra's live replication mechanism.

### 3.1. Why Must Cassandra Retain Tombstones?

When a replica is temporarily unreachable during a delete, it may still hold the old record. After it returns, synchronization needs to know the old data was deleted so it does not treat the stale version as valid data.

```mermaid
sequenceDiagram
    participant A as Application
    participant R1 as Replica 1
    participant R2 as Replica 2
    participant R3 as Replica 3 (temporarily disconnected)
    A->>R1: Keyed DELETE
    R1->>R1: Write tombstone
    R1->>R2: Replicate deletion marker
    Note over R3: Still holds old data
    R3-->>R2: Rejoins after outage
    R2->>R3: Sync/repair propagates deletion state
    Note over R1,R3: Purge tombstones only when safety conditions hold
```

The diagram illustrates the concept; exact coordinator selection, contacted replicas, and propagation depend on topology, consistency level, hints, and Cassandra's repair mechanisms.

If tombstones are purged too early while a replica still holds stale data, the old record can **reappear** (*zombie data*). Therefore, `gc_grace_seconds` and repair schedules must be designed together based on how long replicas can stay disconnected and your Cassandra version's anti-resurrection rules.

### 3.2. gc_grace_seconds Is Not a "Deletion Deadline"

`gc_grace_seconds` protects tombstones before they become eligible for purge; it does **not** mean:

- Data is guaranteed to be physically erased the moment the timer finishes.
- Data immediately disappears from all replicas or snapshots.
- You can drop it to `0` to meet fast-deletion goals without considering repairs.

File reclamation also depends on compaction, overlapping SSTables, repair status, and version-specific optimizations. Administrators should never blindly set `gc_grace_seconds = 0` just to cut tombstones or free disk space; doing so weakens protection against stale data resurrecting.

### 3.3. Consistency of Reads After Deletion

If a delete is acknowledged at a consistency level such as `LOCAL_QUORUM`, that indicates the required replicas in that datacenter acknowledged per the chosen consistency rule. It **does not mean** every replica across all datacenters received the tombstone or every physical file was cleaned.

To confirm the API stops serving data, read with matching consistency and access paths, and prevent deleted users from writing data back via in-flight requests or lagging workers. A new write with a newer timestamp than the tombstone can become live data again; thus account-deletion workflows must coordinate with authentication, event consumers, and data-recreation sources.

## 4. Spring Data Cassandra: Where Deletes and TTLs Are Executed

`CassandraRepository` and `CassandraTemplate` structure access via entity mapping. However, a repository does not automatically know how many copies an account has across different tables or whether it sits in backups. Business boundaries require a deletion orchestrator across storage adapters.

Adapter example using DataStax/Apache Cassandra Java Driver 4.x via `CqlSession`, matching the Section 2 schema partition key:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.util.UUID;

final class CassandraSessionStore {
    private static final int TTL_SECONDS = 7 * 24 * 60 * 60;
    private final CqlSession session;
    private final PreparedStatement insert;
    private final PreparedStatement delete;

    CassandraSessionStore(CqlSession session) {
        this.session = session;
        this.insert = session.prepare("""
                INSERT INTO session_by_id
                    (tenant_id, session_id, user_id, token_digest, created_at)
                VALUES (?, ?, ?, ?, ?) USING TTL ?
                """);
        this.delete = session.prepare("""
                DELETE FROM session_by_id
                WHERE tenant_id = ? AND session_id = ?
                """);
    }

    void save(String tenantId, UUID sessionId, UUID userId,
              String tokenDigest, Instant createdAt) {
        session.execute(insert.bind(
                        tenantId, sessionId, userId, tokenDigest,
                        createdAt, TTL_SECONDS)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM));
    }

    void revoke(String tenantId, UUID sessionId) {
        session.execute(delete.bind(tenantId, sessionId)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM));
    }
}
```

The example uses `LOCAL_QUORUM` for a single datacenter as an illustrative policy; in real deployments, consistency levels must fit replication factor, topology, and latency budgets. Not every system should pick the same level. Sensitive items like access tokens should not be stored in plaintext; `token_digest` here is a derived digest, not the raw token.

With an entity properly mapped via `@PrimaryKey`, calling `repository.deleteById(key)` also issues a keyed delete to the database. Still:

- `deleteById` is **not** secure erasure and does not prove all SSTables/backups lost the data.
- Deleting from one table **does not cascade** to denormalized tables, external search indexes, or caches.
- `DELETE WHERE ...` statements must match designed key conditions; never rely on client-side filtering or scans to locate personal data.
- Callers must be authenticated and authorized for `tenantId`/`userId`; keyspace/table CQL grants **do not replace** application-level per-tenant access control.

When using `CassandraTemplate` to apply write-time TTLs or conditional deletes, choose options/query APIs compatible with your Spring Data version. Never assume Java annotations on entities automatically handle retention, repair, and snapshot requirements.

## 5. Designing Tables to Locate and Delete Every Business Copy

Cassandra favors **query-driven tables**: the same entity may be written multiple times to serve different lookups. This turns "delete a user" into a **multi-step workflow**, not a single `DELETE`.

For example, user data may be stored in:

| Storage Location | Common Key / Query | Action on User Deletion |
| --- | --- | --- |
| `profile_by_user` | `(tenant_id, user_id)` | Delete profile by primary key |
| `session_by_id` | `(tenant_id, session_id)` | Revoke active sessions; requires tracking session IDs |
| `activity_by_user_month` | `(tenant_id, user_id, month_bucket)` | Delete each partition/bucket within policy scope |
| Cache / API gateway | Sessions, profiles, or materialized data | Invalidate caches and tokens/sessions |
| Search / analytics / CDC consumers | User ID, exports, or specialized replicas | Send deletion requests and verify completion status |
| Snapshots, backups, archives | Creation timestamp, SSTable copies, exported datasets | Enforce retention and safe restore policies |

A query-driven activity table:

```sql
CREATE TABLE activity_by_user_month (
    tenant_id text,
    user_id uuid,
    month_bucket text,
    occurred_at timestamp,
    event_id uuid,
    action_type text,
    metadata text,
    PRIMARY KEY (
        (tenant_id, user_id, month_bucket), occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

When deleting **all events in one month for a user**, delete by the full partition key:

```sql
DELETE FROM activity_by_user_month
WHERE tenant_id = ?
  AND user_id = ?
  AND month_bucket = ?;
```

To delete earlier months, the workflow must determine which buckets exist or are tracked in an index/catalog. Cassandra does not support arbitrary SQL-style `DELETE WHERE user_id = ?` across all partitions without a matching access pattern.

**Design for deletability from the start:** catalog data locations by subject, keys/buckets, and origins; define update/delete paths for every denormalized table. Keep access to that catalog strictly minimal with its own lifecycle so it does not turn into an unmanaged new store of personal data.

If policy only requires keeping events for 30 days, per-record TTLs and time buckets reduce scheduled deletion work. Yet an early deletion request must still be handled explicitly; you cannot tell a user to "wait 30 days" if the system commits to an earlier deletion SLA.

## 6. Snapshots and Backups: Why DELETE Does Not Retroactively Change Old Copies

Cassandra persists data in SSTables. Cassandra snapshots typically preserve point-in-time SSTables using hard links on nodes; subsequent compactions or row deletes **do not erase older snapshots**. Backup tools may also copy SSTables to object storage or external vaults.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Service
    participant C as Cassandra live cluster
    participant B as Backup storage
    U->>A: Deletion request
    A->>C: DELETE across tables/partitions
    C-->>A: Operation acknowledged
    Note over C: Old records may linger in SSTables
    Note over B: Older snapshot taken before DELETE
    A-->>U: Deletion status per system commitment
    Note over B: Backup reaches retention expiry / verified purge
```

Distinguish all copy sources:

- **Manual or scheduled snapshots:** may reside in per-node snapshot directories and be copied to central storage.
- **Incremental backups:** copies of newly flushed SSTables created when incremental backups are enabled; file lifecycles are independent of normal read queries.
- **Infrastructure backups/disk images:** VMs, volumes, object storage, or archives; retention periods may differ from Cassandra snapshots.
- **Commit logs, hints, and CDC:** intermediate components/files with their own configs and lifecycles; never assume they vanish the moment a row stops appearing in reads.
- **Exports, reports, search, and analytics:** may hold personal values copied out of Cassandra; include them in the same data map.

Common read-only operational command to list known snapshots on a node (syntax may vary by version):

```text
nodetool listsnapshots
```

This command **does not list backups in object storage, volume snapshots, or application-generated exports**. Maintain an organization-wide inventory: backup sources, bucket names, replicas, owners, encryption keys, creation dates, retention expirations, and purge procedures.

### Risk from Copies Taken Before a Deletion Request

Suppose snapshot `B0` was taken on Nov 1, a deletion request occurred on Nov 10, and on Nov 20 operations restores `B0` to recover from an incident. If the restore brings old data back into serving environments **without replaying deletion requests** issued after Nov 1, deleted users' data will reappear.

Even when values carried a TTL that has expired by restore time, raw bytes can still reside inside backups. Never treat "reads after restore don't return the row" as proof that backup files were securely destroyed.

## 7. Separate Retention Policies for Live Data and Backups

Policies must answer **which data, kept how long, accessible by whom, deleted how, and proven by what**. Example decision matrix:

| Data Group | Live Cassandra | Backups and Copies | Exception Rules |
| --- | --- | --- | --- |
| Short-lived login sessions | TTL, early revoke on logout/account lock | Short retention, control tokens or digests in backups | Restores must not reactivate revoked sessions |
| User profiles | Delete on valid request across all related tables | Backups expire per policy, restrict access, replay deletes on restore | Certain records may need legal-hold retention |
| Operational logs | Time-bounded, minimize or strip PII | Retention aligned with observability/security purpose | Keep only minimum fields needed for audits |
| Reporting / analytics copies | Delete or anonymize downstream | Lifecycle aligned with receiving system | Truly anonymized data requires independent verification |

This is merely a **classification example**, not legal retention periods applicable to every industry or jurisdiction. Retention periods must be determined from purpose, contracts, applicable regulations, and internal policy.

Separate at least three milestones in operational documentation:

1. **Access-revocation milestone:** when users and normal APIs stop being able to access the data.
2. **Live-deletion completion milestone:** when relevant tables/replicas/consumers are processed with evidence matching published guarantees.
3. **Final backup milestone:** when all covered copies have reached retention expiry / been purged or rendered undecryptable per verified design.

Do not use a single `DELETED` status if it can be misread as meaning all backups were destroyed. Statuses should describe exact scope, such as `ACCESS_REVOKED`, `LIVE_DELETE_VERIFIED`, `BACKUP_RETENTION_PENDING`, and `BACKUP_CLEARED`, with timestamps and evidence.

## 8. Designing Reconcilable, Retryable Deletion Workflows

Because Cassandra lacks cross-table/cross-partition transactions, a delete can succeed on table A and time out on table B. A controlled deletion workflow must be **idempotent**, track intermediate states, and resume safely after failures.

```mermaid
flowchart TD
    A[Receive deletion request] --> B[Authorize and check valid exceptions]
    B --> D[Persist durable deletion request with requestId]
    D --> C[Block sessions and new write paths]
    C --> E[Delete profile, sessions, buckets, and secondary data]
    E --> F[Reconcile success/failure per target]
    F -->|Some targets failed| G[Bounded retry, alert, dead-letter queue]
    G --> E
    F -->|All criteria met| H[Mark live deletion verified]
    H --> I[Track backup retention]
    I --> J[Expire or purge backups per policy]
```

### Safe Orchestration

- **Stable request IDs:** resubmitting the same request resumes the existing workflow rather than spawning competing operations.
- **Persist deletion intent durably:** record the request before external side effects so crashes can resume; then block access immediately and track elapsed time between intake, persistence, and revocation.
- **Prevent data re-creation:** revoke sessions/permissions, halt sync consumers or apply a "subject deleted" marker to stop stale queues, caches, or backfills from writing data back.
- **Manifest-driven deletion:** maintain a versioned, owned manifest listing tables, keyspaces, buckets, and downstream targets.
- **Record per-target outcomes:** succeeded, transiently failed, unverified, or approved exception; never write raw sensitive PII into logs.
- **Treat timeouts as unknown state:** if a `DELETE` response is lost, re-check read state and perform bounded retries; never assume the command was definitely not applied.
- **Independent verification:** re-query primary read paths, verify consumers, and check relevant repair/backup metrics; never treat an HTTP 200 on a single DELETE as proof the entire system is done.

When deletion proof is required, the ledger should store **non-content-disclosing identifiers**, request IDs, timestamps, scope, status, and verification hashes. The ledger itself has its own retention and security policy—never re-collect deleted personal data solely to populate audit records.

### No Cross-Copy Transactions

Suppose a profile in `profile_by_user` is deleted while events in `activity_by_user_month` are not yet finished cleaning up. The system must explicitly mark this as **partial**, block normal access, and continue processing. `@Transactional` in Spring code does not make multiple Cassandra operations across different partitions roll back atomically like an RDBMS transaction.

## 9. Restoring from Backup Without Restoring Deleted Data

Backups enable disaster recovery, while deletion policies enforce retention limits. These two goals conflict if restore procedures skip reconciling deletion requests executed **after the backup timestamp**.

A protected restore workflow:

1. **Select backup and recovery point**; understand what data it may contain, including records deleted after the snapshot time.
2. **Restore into an isolated environment**, never immediately opening applications or user traffic.
3. **Load an independent, trusted erasure ledger** containing deletions issued after the recovery point; ensure the ledger is not lost alongside an old backup.
4. **Replay deletions and update downstream state** on the restored dataset by corresponding keys/buckets.
5. **Reconcile schemas, TTL policies, denormalized tables, and active deletion requests** before opening the environment to traffic.
6. **Monitor after reopening** to catch queues, CDC, backfills, or caches attempting to reintroduce stale data.

Think of the recovery flow as:

```text
backup(B0) -> isolated_restore
erasure_ledger_after(B0.timestamp) -> replay_deletions
verify_queries + verify_downstream + verify_access_policy
only_then -> enable_application_traffic
```

A prerequisite is that the erasure ledger has **independent durability, access control, and backup policies** so requests newer than B0 survive. If the ledger itself is rolled back to B0 without an external reconciliation source, deletions after B0 will be missed.

For sensitive datasets, periodically test the full restore using a controlled dataset containing a user deleted after the backup was taken. Confirm the system still blocks and hides that user post-restore before signing off on recovery readiness.

## 10. Encryption, Keys, and Rendering Backups Inaccessible

TTLs and tombstones manage record state inside Cassandra; **encryption** protects data at rest and in transit. These two control layers are distinct and complementary.

| Control | Purpose | Limitation |
| --- | --- | --- |
| TLS between apps and Cassandra, and between components per config | Protects data in transit | Does not erase stored copies |
| Disk/volume or backup encryption at rest | Reduces harm from leaked disks/files | Anyone holding the key can still decrypt old data |
| RBAC / least privilege for backups and ops accounts | Restricts who can read, restore, export, and destroy copies | Does not replace retention or restore verification |
| Retention expiry and documented backup destruction | Limits how long historical data exists | Must cover backup/object-storage replicas and offline copies |
| Scoped-key encryption with verified key destruction | Can render old ciphertexts undecryptable | Effective only if every key copy, backup key, and cache is strictly scoped |

**Crypto-shredding** (making data undecryptable by destroying keys) is occasionally useful for immutable backups. However, destroying a **key shared across many users** renders everyone else's data unrecoverable too. If keys linger in caches, KMS replicas, exports, admin hosts, or key backups, claiming complete destruction may be inaccurate. Design appropriate key boundaries from the start and verify the process with controlled restore/decryption tests.

Never put Cassandra secrets, backup storage passwords, or KMS tokens inside `application.yml` committed to source control. Applications and migration/backup jobs should fetch credentials from a secret manager with rotation and role-based separation.

## 11. Operating and Observing Deletion Policies

A dashboard tracking only CQL latency will not tell you whether a deleted user still exists in backups. Combine deletion-workflow metrics with copy governance:

| Suggested Metric / Status | Operational Question |
| --- | --- |
| New deletion requests and backlog age | Are any requests breaching processing SLAs? |
| Successful/failed delete steps per table and downstream | Which layer is blocking completion? |
| Time from request intake to access revocation | How long can the user still be served data? |
| Time until live-deletion verification | Are any write/read paths or replicas still pending? |
| Repair status, down nodes, tombstone warnings | Is there risk of zombie data or severely degraded reads? |
| Snapshot/backup inventory and retention expiry dates | Are any copies overdue for destruction? |
| Latest restore + erasure-ledger replay test | Does recovery reintroduce deleted data? |
| Retry counts, timeouts, and deletion queue depth | Is the deletion workflow overloading Cassandra? |

Custom metric names should be clearly marked as **application metrics**—do not assume Cassandra or Spring Boot exports these dashboards out of the box.

### Critical Operational Alerts

- A replica staying down longer than the repair/tombstone safety window requires action—do not wait until zombie data appears.
- Snapshots or backup objects surviving past retention require alerts and an owner; deleting backup objects must account for object versioning, cross-region replication, and immutable retention locks.
- A migration changing `default_time_to_live` can alter lifecycles for future writes; monitor drift between schemas, write code, and retention policies.
- Spiking tombstone creation rates can slow queries. Never resolve this by recklessly purging tombstones early; review schemas, TTLs, compaction, and repair schedules.
- Bulk deletion jobs need concurrency limits, partition-key batching/bucketing, deadlines, and backpressure so primary traffic is not disrupted.

## 12. Testing from API to Backups and Recovery

### 12.1. Unit Tests for Policy Rules

You do not need Cassandra to test: which data classes get which TTLs, valid deletion-request validation, regulatory retention exceptions, required per-table commands, workflow state machines, or retry logic.

Example business tests: receiving two requests with the same `deletionRequestId` triggers only one workflow; once an account is revoked, new event writes are rejected. Enforce these at services/ports rather than relying on the database to guess.

### 12.2. Integration Tests with Real Cassandra

Use Testcontainers or a test cluster matching production schemas to verify:

1. Write a session with `USING TTL`, verify it reads before expiry; use bounded test waiting rather than assuming millisecond precision.
2. Execute `DELETE` with the full key; primary queries stop returning data at the configured consistency level.
3. Seed data across multiple denormalized tables; run the deletion workflow and verify every protected query path.
4. When one step times out, the workflow does not falsely mark completion; controlled retries preserve the request ID.
5. Verify fields with differing TTLs and post-write updates behave per expected policy.

Single-node Cassandra **does not prove** tombstone safety during replica outages or multi-replica repair behavior; those require multi-node test scenarios with suitable topologies.

### 12.3. Backup and Restore Tests

Essential test:

```text
T0: create user A with profile and events
T1: create backup B1
T2: receive and complete deletion request for user A on live cluster
T3: restore B1 into an isolated environment
T4: replay deletions after T1 from the trusted erasure ledger
T5: verify all critical read paths no longer return user A
T6: pass the restore test only when verified clean
```

Separate functional live-deletion tests from **verifying backup end-of-life**. Verifying backup destruction requires evidence from the backup store, object versioning, cross-region copies, and encryption keys; Cassandra reads after `DELETE` cannot prove this.

## 13. Dangerous Misconceptions and Corrections

| Misconception | Accurate Understanding |
| --- | --- |
| "`repository.deleteById` wiped every byte clean." | It issues a logical delete in Cassandra; SSTables, replicas, and backups have separate lifecycles. |
| "TTL expiry satisfies all personal-data deletion requests." | TTL expires written cells; early deletion requests, other tables, and backups must be handled separately. |
| "Setting `gc_grace_seconds = 0` deletes faster and safely." | Risks resurrecting stale data if replicas/repairs are not guaranteed. |
| "`LOCAL_QUORUM` means data vanished from every replica." | It is a datacenter read/write quorum level, not proof of physical or backup erasure. |
| "If queries return nothing, snapshots are clean too." | Snapshots can retain SSTables captured before deletion. |
| "Backups are encrypted so retention limits aren't needed." | Anyone holding keys can still decrypt; encryption and retention are separate requirements. |
| "Restoring an old backup restores the right state." | It can resurrect data deleted after the backup timestamp; you must replay the erasure ledger. |
| "Deleting one entity deletes all user data." | Cassandra never cascades automatically to denormalized tables, caches, or external systems. |

## 14. Checklist for Implementing Deletion Policies in Spring Data Cassandra

1. Maintain a data inventory by subject, purpose, table/partition, secondary systems, and backup copies.
2. Define separate policies for live data, TTLs, backup retention, approved exceptions, and copy access controls.
3. CQL `DELETE` or `repository.deleteById` uses exact keys; APIs check tenant/user permissions before deleting.
4. TTLs are applied consistently across all relevant write paths, with tests verifying whether updates extend retention.
5. Repair plans, replica monitoring, and tombstone handling are in place; never lower `gc_grace_seconds` solely to speed up cleanup.
6. For multi-table/multi-partition deletions, workflows track request IDs, per-target status, bounded retries, and consumer write-back prevention.
7. Maintain inventories of snapshots, incremental backups, exports, CDC, object versioning, and retention expirations.
8. Backups are protected by least-privilege RBAC, encryption, and key management, with verified destruction procedures.
9. Restores start in isolated environments and replay post-backup deletion requests before accepting traffic.
10. Test suites include policy unit tests, real Cassandra integration tests, multi-replica tests where needed, and restore drills with deletion replay.
11. Track backlogs, logical-deletion verification milestones, backup compliance, and zombie-data incidents; report completion status honestly.

**Principle to remember:** `TTL` governs the lifetime of written data; `DELETE` records logical deletion in Cassandra; `repair/compaction` determines convergence and storage reclamation in live replicas; and `snapshot/backup/restore` have independent lifecycles. A trustworthy deletion policy must cover all four layers and state clearly which milestone has been achieved, rather than treating a successful repository call as proof that data has been erased from every copy.
