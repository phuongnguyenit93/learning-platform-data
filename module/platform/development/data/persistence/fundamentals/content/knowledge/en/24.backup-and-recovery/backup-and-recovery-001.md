# Distinguishing Backups from Serving Replicas

## 1. Why can't we recover deleted orders even with three copies of the data?

An online store stores orders in PostgreSQL. To keep the application responsive and tolerate server failures, the operations team configures one **primary** that accepts writes and two **read replicas** that serve queries. When the primary fails, one replica can be promoted to take over. It seems the data is already protected by "three copies."

However, at 10:00, a buggy deployment accidentally runs:

```sql
-- Illustrative dangerous command, DO NOT execute in production:
DELETE FROM orders WHERE created_at < CURRENT_DATE;
```

The command commits validly on the primary. Both replicas also receive and apply the change. By 10:05, all three nodes **no longer have the deleted orders**. Promoting another replica cannot bring the orders back because the replicas replicated that exact deletion.

If the system has an **independently retained backup** from before 10:00 and sufficient transaction logs to recover to the desired point in time, the team can rebuild the data in an isolated environment, verify it, and restore following the procedure. If there are only serving replicas, the ability to recover to a past state is usually very limited.

That is the core distinction of the lesson **"Distinguishing Backups from Serving Replicas"**, in the **Backup and Recovery** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module:

> **Replicas primarily help maintain availability and distribute load with a data state advancing toward the present. Backups primarily help return to a preserved and verified data state when the current state is no longer trustworthy.**

The two mechanisms complement each other; neither replaces the other on its own. When designing the persistence boundary for Java, you need to understand where transactions are committed, where clients read data, how much lag a replica has, what gets backed up, and how to recover after hardware failures, application bugs, or attacks.

## 2. Definitions: backup, replica, and easily confused terms

### Backup

A **backup** is a set of data and metadata retained to **restore** a past state or a defined scope of data. It can be a logical dump, a physical copy of the database, a chain of incremental snapshots, or a base backup combined with the required WAL/transaction logs.

A useful backup needs:

- **Scope:** which databases, schemas, tables, object sets, configurations, and out-of-DB data are included.
- **Consistency point:** can be restored to a transactionally valid state, not just a randomly copied set of files.
- **Point in time:** knowing which snapshot the data belongs to and up to what point it can be restored.
- **Independent survivability:** remains accessible even if the serving cluster is destroyed or an operational account is compromised.
- **Verified restorability:** having the tools, versions, access permissions, decryption keys, and runbook to use the backup.

A dump that has been created but never tested with `restore` only proves that **exporting the data appeared to finish**, not that the system can operate from that data.

### Serving replica

A **replica** is a copy of data synchronized, regularly or near real-time, with the primary data source to:

1. **Serve reads**, offloading the primary or placing data closer to users.
2. **Increase availability**, by being promotable when the primary is no longer usable.
3. **Distribute data**, for example for reporting applications or a downstream system.

A replica may only receive data without serving queries yet; a **read replica** is a replica configured/allowed to serve reads. Not every replica can accept writes or be automatically promoted. Specific properties depend on the architecture and DBMS.

### Are snapshots, clones, and standbys backups?

| Term | Common meaning | Self-sufficient as a backup? |
| --- | --- | --- |
| **Storage snapshot** | Point-in-time block/volume image | **Not necessarily**; must evaluate crash/transaction consistency, WAL, volume scope, and restorability |
| **Database clone** | A copy for testing, analytics, or running another application | **Not necessarily**; may share storage/permissions/synchronized deletes or lack a history retention policy |
| **Hot standby/read replica** | A node that continues receiving WAL/logs and may accept queries | **Does not replace** independent historical backups |
| **Delayed replica** | A replica that intentionally applies changes with a delay | Can buy extra time to detect mistaken operations, but **does not guarantee** keeping the desired point in time or protecting against simultaneous loss |
| **Logical dump** | Logical data and structure exported at a snapshot | **Can be a type of backup** if stored/verified/restored with the right scope |
| **Base backup + WAL archive** | Physical base copy plus continuous logs | **Can support PITR** when the required chain is complete and restorable |

Do not name a directory `backup` and infer durability from it. You must look at the **creation, retention, protection, and restore-testing mechanisms**.

## 3. Direct comparison table: backup vs. serving replica

| Criterion | Backup | Serving replica |
| --- | --- | --- |
| Primary goal | Restore data upon loss/corruption/mistake; retain history for a defined period | Increase availability, scale reads, sometimes reduce data loss window on failover |
| Data over time | Retains snapshots or intentional recovery points | Usually continuously advances toward the latest state of the source |
| Mistaken committed delete | Can revert to a point before the error, if backups and logs remain | Mistaken deletes are usually replicated to replicas |
| Complete primary loss | Restorable, though rebuilding takes time | Can promote quickly if a suitable replica is available and failover is safe |
| Direct API access | Usually **does not** serve application queries | Can serve SELECTs, subject to conditions and lag |
| Consistency with primary | Backup belongs to a past point in time | May be caught up, lagging, or in a different state after failover |
| Transactions/ACK | Backups are not an ACK mechanism for in-flight writes | Sync/async policy may participate in the ACK condition |
| RPO/RTO | Depends on backup schedule, retained logs, restore speed | Depends on replication lag, ACKed data, and promotion time |
| Ransomware resilience | Possible if independent, immutable, and permission-separated | Usually no, because corrupted/deleted data can propagate quickly |
| Verification method | Test restore, verify consistency, and run the application | Test promotion, failover/fencing, read/write, and reconcile commits |

**Example:** a good synchronous replica can protect ACKed commits when one node dies, yet still replicate a completely valid committed `DELETE` statement with a wrong predicate. An independent backup can rescue the history before the `DELETE`, though restoring the entire database from backup may take hours and requires handling valid transactions that occurred afterward.

## 4. Visualizing an architecture with both lines of defense

```mermaid
flowchart LR
    C["Java API"] --> P["Primary / leader"]
    C -. "SELECT if stale data is acceptable" .-> R1["Read replica A"]
    P -->|"WAL / continuous changes"| R1
    P -->|"WAL / continuous changes"| R2["Replica B"]
    P -->|"Scheduled physical / logical backup"| B["Independent backup repository"]
    P -->|"WAL archive if configured"| W["WAL archive repository"]
    B --> T["Isolated restore environment"]
    W --> T
    T --> V["Data and application verification"]
```

The **primary → replica** path serves data state that **is being kept up to date**. The **primary → backup/log repository** path serves **recoverability**. The backup repository typically needs separate security policies, retention periods, geographic locations, and access accounts to avoid sharing failures with the serving system.

Do not interpret the diagram as meaning all backups must be taken directly from the primary. Some platforms allow creating consistent backups from a standby, storage snapshots, or a managed service. However, you must verify the capture mechanism, read permissions, required accompanying WAL, replica lag, and consistency level according to the specific product's documentation.

## 5. Failure scenarios that expose the difference

### Scenario A — primary loses power, replica has sufficient data

```text
09:00  Primary P is writing and serving orders
09:01  Replica R has the logs of all ACKed transactions
09:02  P fails completely
09:03  Coordinator fences old P from writing and promotes R
09:04  Java client reconnects and continues processing
```

This is a situation where **replicas are highly valuable**: restoring service availability can be faster than rebuilding the database from a backup. However, the 09:03–09:04 timestamps are only illustrative; actual RTO depends on failure detection, election/promotion, router, pools, and safety checks.

The condition "R has the logs of all ACKed transactions" **is not automatically true** if replication is asynchronous. If it does not, the latest transactions relative to the ACKs the client received may be lost. You must define the architecture's RPO.

### Scenario B — accidental deletion and the replica catches up

```mermaid
sequenceDiagram
    participant A as Admin / buggy app
    participant P as Primary
    participant R as Read replica
    participant B as Historical backup repository
    A->>P: Wrong-scope DELETE, COMMIT
    P-->>A: Success
    P->>R: Replicate DELETE change
    R->>R: Apply DELETE
    Note over P,R: Both serving copies lose the data
    B-->>A: Still has snapshot / recovery point before DELETE
```

Promoting R **does not undo the DELETE**, because R holds the same wrong data. If backups and WAL archives are complete, the system can rebuild the state before the mistaken operation and then choose a business-appropriate recovery method.

### Scenario C — an application bug writes wrong values for hours

A release calculates prices incorrectly from 13:00 to 16:00. Replicas apply all the wrong prices, so recovering from a replica does not restore correct logic. A backup at 12:00 can provide a clean state, but restoring the entire system to 12:00 will lose **valid transactions after 12:00** unless there is a plan to preserve/reconcile them.

The right strategy may be to restore into a separate environment, extract the correct data, develop a controlled repair script, reconcile by operation ID, and restore **selectively**. Do not assume that having a backup means you should replace all of production with old data.

### Scenario D — malware or a privileged account deletes data

If the same credential has permission to delete the primary, replicas, and all backup files, a security incident can destroy both lines of defense. **Separating permissions, keeping immutable copies, encrypting, protecting keys, and placing copies outside the failure domain** are what enable backups to defend against intentional incidents.

### Scenario E — the system is readable, but data is no longer trustworthy

Replicas still answer `SELECT` very quickly and health checks stay green, yet every copy contains wrong state due to a buggy migration. **Availability** does not equal **correctness**. A good backup plan provides history to inspect and remediate mistakes; failover testing alone will not uncover this problem.

## 6. Backups need transactional consistency, not just copying all files

A running database may be writing both data pages and the write-ahead log (WAL) simultaneously. If you directly copy changing data files with a regular copy tool without using a proper backup protocol, the copy may be an **inconsistent set of files** that cannot start up or recovers with missing transactions.

A **consistent backup** must satisfy the DBMS's recovery model:

- For a **logical backup**, the export tool uses an appropriate transactional snapshot to obtain a consistent logical image within the supported scope.
- For a **physical backup**, the relevant files must be captured via a consistent procedure while retaining the WAL/logs required for recovery from the captured state.
- For a **storage snapshot**, you must evaluate snapshot atomicity across volumes, its relationship with WAL, the filesystem, quiesce mechanisms, and the recovery procedure.

A **crash-consistent** snapshot can recover similarly to after a power loss if the DBMS and WAL/storage behave properly. It differs from an **application-consistent** snapshot coordinated with the application/DB to guarantee broader conditions. The two terms should not be used interchangeably without stating the conditions.

### A backup point in time is not necessarily a single global point across all systems

A single `pg_dump` of one PostgreSQL database normally uses a consistent snapshot for that database's data. However, multiple independent databases, an object store holding attachments, and a message queue **do not automatically share a single system-wide transaction** just because backup commands are launched close together.

If an order references an invoice file stored in object storage, the backup plan must define which files belong in the recovery scope, update ordering, and how to reconstruct cross-system consistency after restore.

## 7. Backup types and what they allow you to restore

| Type / technique | What is stored | Strengths | Limitations |
| --- | --- | --- | --- |
| **Full backup** | All data in the selected scope at one point in time | Straightforward recovery base | Can be large, expensive in I/O and time, and does not capture every moment between backups |
| **Incremental backup** | Changes since a prior backup point as defined by the product | Reduces stored/transferred data volume | Restore requires the dependent chain and completeness verification |
| **Differential backup** | Changes since the full backup as defined by the product | Can reduce the number of links needed for restore | Size grows with distance from the full backup |
| **Logical backup** | Schema, data, and certain database objects in logical form | Portable/selective restore, human-inspectable structure | Not a physical base backup for WAL PITR; may omit roles and cluster globals |
| **Physical/base backup** | Physical data and engine-compatible metadata | Restores a cluster on compatible platforms/versions | Depends on engine, version, and required WAL |
| **Continuous log archiving** | Continuous WAL/transaction logs | Together with a base backup, can support PITR | Requires an unbroken log chain and proper restore procedure |
| **Storage snapshot** | Block/volume state at a point in time | Can capture quickly at the storage layer | Must prove consistency and reattach/recovery capability |

The terms **full/incremental/differential** describe a general model; PostgreSQL and individual managed services have different feature sets, formats, and recovery rules depending on version. Never infer from the name alone that a file can be restored independently.

What matters most is a **tested recovery chain**: which copy is needed first, which is needed next, where the associated logs reside, and whether the copies are compatible with one another.

## 8. RPO and RTO: backups and replicas typically optimize different goals

**RPO (Recovery Point Objective)** is the maximum amount of data the business accepts losing upon recovery, usually expressed as a time window or transaction count. **RTO (Recovery Time Objective)** is the maximum time the business accepts for the service to become operational again.

Illustrative examples:

| Approach | Target RPO to evaluate | What can dominate RTO |
| --- | --- | --- |
| Daily logical backup, no intermediate recovery logs | May lose changes since the most recent backup | Creating DB, importing data, building indexes/constraints, verifying app |
| Base backup + continuous WAL archive | Can target a point close to the incident or before a logic error | Restoring base, replaying WAL, verifying, and switching traffic |
| Asynchronous replica | May lose commits that had not reached the promoted replica | Failure detection, replica selection, promotion, and reconnect |
| Synchronous replica with properly designed failover | Can aim for zero loss of ACKed commits within the defined failure domain | Waiting for quorum/standby, election/fencing, router cutover |
| Combining replicas + backup/PITR | Two paths handling different failure classes | Choosing fast failover or clean restore depending on the incident |

**Target RPO differs from measured RPO.** Hourly backups do not automatically guarantee losing at most 60 minutes in every incident: jobs can fail, the latest backup can be corrupt, the repository can lose access, or log archiving can stop. Likewise, synchronous replication does not automatically guarantee RPO=0 if the wrong replica is promoted or an incident destroys the entire failure domain.

### Example recovery timeline with PITR

```text
08:00  Base backup B0 completes using a proper procedure
09:00  Subsequent WAL segments are archived completely
09:55  Order O100 is committed
10:00  Mistaken DELETE is committed
10:03  Missing data detected; replicas have applied DELETE

Recovery goal: state before the 10:00 DELETE.
Usable sources: B0 + valid WAL up to the recovery target.
```

If the physical backup and WAL are complete for replaying up to the target point, the system can perform **point-in-time recovery (PITR)** to an appropriate time/state before the bad command. However, all valid changes **after** the recovery target will not automatically appear in the restored database. You must reconcile and possibly replay/transfer part of the valid transactions after that point.

The PITR target must be chosen carefully: a timestamp near a transaction is not always the sole identifier, especially with multiple systems, clock skew, or long-running transactions. Use timelines, markers, transaction logs, and appropriate business evidence.

## 9. PostgreSQL: logical backup with `pg_dump`

`pg_dump` exports the contents of **one** PostgreSQL database in logical form. The `custom` format (`-Fc`) supports `pg_restore` object selection and restore ordering control. It is a useful choice when migrating schemas/data, keeping periodic logical exports, or selectively restoring objects under appropriate conditions.

Example run **in a test environment or approved procedure**, using a user with backup permissions and a secure destination:

```bash
pg_dump \
  --host=db.example.internal \
  --username=backup_reader \
  --dbname=orders_db \
  --format=custom \
  --file=/secure/backups/orders_db_2026-11-22.dump
```

Passwords must not be written inline in commands, scripts, URLs, or logs. Use appropriate authentication and secret management mechanisms, least-privilege read access, TLS, and restricted backup file permissions.

Inspecting archive structure:

```bash
pg_restore --list /secure/backups/orders_db_2026-11-22.dump
```

Listing archive contents **does not replace a successful restore**. To practice, first provision a separate, empty database with proper permissions in an isolated environment, then run:

```bash
pg_restore \
  --dbname=orders_restore_test \
  --verbose \
  /secure/backups/orders_db_2026-11-22.dump
```

In environments with different owner/ACL permissions, options such as `--no-owner` and `--no-acl` may be needed according to the authorization plan; **do not ignore restore errors or carelessly grant superuser**. The example assumes the `orders_restore_test` database has already been created and the PostgreSQL version is compatible.

### What does a logical backup include and what does it miss?

- `pg_dump` normally exports schema, data, and many database objects belonging to that database according to tool capabilities/options.
- It is **not** a backup of the entire PostgreSQL cluster: roles, tablespaces, and shared objects require a separate procedure, such as exporting cluster globals with `pg_dumpall --globals-only` when appropriate.
- Extensions, runtime environment, configuration variables, secrets, connection privileges, external jobs, and object storage files may need to be restored or configured separately.
- A logical dump **cannot be used as a physical base backup to replay WAL and perform PITR in the manner of physical recovery**. To recover to an arbitrary point in time based on WAL, an appropriate physical backup/log chain is required.
- Restoring a large database can take substantial time to load data, build indexes, and validate constraints. Measure on near-realistic sizes.

`pg_dump` is a very useful tool, but choosing logical vs. physical backup depends on **RPO/RTO, scale, restore scope, and PITR requirements**.

## 10. PostgreSQL: physical base backup and WAL archiving

For PostgreSQL, a physical recovery approach typically relies on:

1. A valid **base backup** of the cluster/data directory.
2. Sufficient **WAL** to recover from the base backup point to the recovery target.
3. **Restore configuration** and read access to the required files.
4. **Encryption keys, tool versions, extensions/tablespaces**, and other operational components needed to start up.

Illustrative example creating a base backup with `pg_basebackup`:

```bash
pg_basebackup \
  --host=primary.example.internal \
  --username=replication_backup \
  --pgdata=/secure/backups/base_2026_11_22 \
  --format=plain \
  --wal-method=stream \
  --progress
```

The paths and account parameters are examples. Do not write into the data directory of a running PostgreSQL instance, do not use `pg_basebackup` as an "overwrite production copy" command, and do not use an account without appropriate replication/backup privileges.

`--wal-method=stream` tells the tool to collect the WAL needed for the base backup process according to its mechanism. This **does not automatically configure a continuous WAL archive** to recover to an arbitrary point many hours after the backup completes.

### WAL archiving and PITR

To recover to a point after the base backup, you must design continuous WAL archiving, ensuring the required WAL chain has no gaps and retention is adequate. In PostgreSQL, related concepts include:

- `archive_mode`: enables the WAL archive storage mechanism as configured.
- `archive_command` or an appropriate archive library: transfers needed WAL segments to a safe location.
- `restore_command`: in the recovery environment, fetches archived WAL when needed.
- `recovery_target_time` or another recovery target: bounds the replay point according to the plan.
- `recovery.signal` (in modern PostgreSQL): one of the signals that triggers archive recovery in the dedicated recovery environment.

These are **design components**, not a complete configuration file ready to apply to every version. If the archive command fails, the base backup may still exist, but **PITR to the desired point is no longer guaranteed**. WAL archiving must have monitoring, alerting, and periodic restore testing.

A mistaken delete will also be in the WAL. Recovering to before the bad operation requires **stopping replay at the right target**, not "replaying all WAL up to the present" and hoping the delete disappears.

### Why not copy `PGDATA` directly while the database is running?

`PGDATA` contains many files updated over time. Sequentially copying live files can capture data pages at different points in time, missing WAL or metadata needed for recovery. Use a **base backup protocol or a DBMS-supported consistent snapshot**. A raw copy made outside such a procedure is not evidence of recoverability.

## 11. PostgreSQL replica: receiving and applying WAL to serve queries

A physical PostgreSQL read replica (*hot standby*) can continuously receive WAL from the primary, write it, and replay it to serve `SELECT` queries. Milestones to distinguish:

| Standby milestone | Interpretation | What is not yet proven |
| --- | --- | --- |
| Receive WAL | Change data has arrived at the standby | Persistently flushed or applied |
| Write WAL | Written to I/O/OS buffers per DB mechanism | Completely durable across OS/device failure |
| Flush WAL | WAL has reached durability per storage interface | Applied so queries can see the records |
| Replay/apply WAL | Standby query state reflects WAL up to that point | Every other replica has also caught up |
| Promoted | Standby becomes the new writable node per procedure | Old ACKed commits were all preserved if failover selection was wrong |

Observing on the primary:

```sql
SELECT application_name,
       state,
       sync_state,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn
FROM pg_stat_replication;
```

Observing on the standby:

```sql
SELECT pg_is_in_recovery(),
       pg_last_wal_receive_lsn(),
       pg_last_wal_replay_lsn(),
       pg_last_xact_replay_timestamp();
```

These metrics help diagnose lag and replication health; they do not turn a standby into a backup. `pg_last_xact_replay_timestamp()` can show an old timestamp when the primary has few writes, so **do not mechanically interpret it** as "the replica is lagging by that exact duration" without comparing WAL positions and source activity.

When the primary is completely lost, a standby can only preserve ACKed commits if the replication/ACK configuration, storage durability, and **node selection/promotion procedure** genuinely uphold that guarantee. An **asynchronous** replica may lack recent transactions; synchronous replicas also need failover mechanisms that avoid promoting the wrong node or causing split-brain.

## 12. Why is a delayed replica still not a complete backup plan?

Some systems intentionally delay a follower from applying operations by a fixed window, such as 30 minutes, to create an opportunity to stop before a mistaken delete reaches the read copy. This can buy reaction time in certain incidents, yet still carries risks:

- **Detection takes longer than the configured delay:** the bad command still gets applied eventually.
- **Loss of the entire cluster, region, or storage device:** the delayed replica can be lost together with the primary.
- **Security compromise:** the same credentials/automation can delete or reconfigure the delayed replica.
- **Prolonged logic bugs:** erroneous changes spread over many hours are not solved by a fixed lag.
- **No multi-point history:** a replica typically holds **one advancing state**, not an arbitrary set of selectable recovery points.
- **When stopping apply to rescue data, recovery remains complex:** you must halt replay of bad logs, pick a cutoff, verify integrity, and route data/traffic properly.

A delayed replica can serve as **an additional layer of defense** when paired with appropriate runbooks and monitoring; it does not replace independent historical backups, retention policies, and restore drills.

## 13. Four common misconceptions that break recovery plans

### 13.1. "A replica is a backup because it always has the same data"

Because a replica **closely tracks** the primary, it also replicates accidental deletes, logic bugs, and certain application-level corruptions. When you need a version **before an error**, continuous synchronization works against you.

### 13.2. "We have backups so we don't need replicas"

Backups allow restoration but do not necessarily serve traffic immediately. Rebuilding a large database, replaying logs, checking consistency, provisioning endpoints, and shifting application traffic can exceed the product's allowed RTO. Replicas support **high availability** for failures within their fault tolerance scope.

### 13.3. "We use synchronous replicas so we can skip backups"

Strong synchronous replication can reduce loss of ACKed commits across certain infrastructure failures, but it **cannot recover history that was validly overwritten or deleted**. Nor does it automatically protect against abused administrative privileges or cluster-wide incidents.

### 13.4. "The latest backup is definitely restorable"

A successful backup job is not enough. Files may be corrupt, missing WAL, missing extensions/roles, missing decryption keys, the recovery procedure may be untested, or related data may live in another system. **Restorability is measured by an actual restore and verification**, not the number of files in a bucket.

## 14. Java persistence: routing reads and writes meaningfully

In Java, the persistence layer may have one `DataSource` for the primary and one `DataSource` for a read replica. However, **calling `Connection.setReadOnly(true)` does not automatically route a connection from the primary to a replica**; routing depends on DataSource configuration, driver, proxy, or application router.

A sound design distinguishes:

- **Write path:** sends INSERT/UPDATE/DELETE to the authoritative primary/leader within a transaction and returns confirmation only after commit per contract.
- **Eventual read path:** screens that tolerate stale data can read from a replica to offload traffic.
- **Read-your-writes path:** immediately after a user writes, read from the primary or use a commit watermark/session token to ensure the replica has caught up.
- **Recovery path:** backup/restore is a separate operational workflow; APIs do not query backup files directly like a read replica.

### Repository example with two DataSources

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderReadRepository {
    private final DataSource primary;
    private final DataSource readReplica;

    public OrderReadRepository(DataSource primary, DataSource readReplica) {
        this.primary = primary;
        this.readReplica = readReplica;
    }

    public String findStatus(UUID authenticatedTenantId, UUID orderId,
                             boolean requireFreshRead) throws SQLException {
        if (authenticatedTenantId == null || orderId == null) {
            throw new IllegalArgumentException("Invalid order lookup");
        }
        // Read path requiring freshness after write: choose the authoritative source.
        DataSource source = requireFreshRead ? primary : readReplica;
        try (Connection connection = source.getConnection()) {
            connection.setReadOnly(true); // JDBC hint, NOT a router.
            try (PreparedStatement statement = connection.prepareStatement(
                    """
                    SELECT status FROM orders
                    WHERE tenant_id = ? AND id = ?
                    """)) {
                statement.setObject(1, authenticatedTenantId);
                statement.setObject(2, orderId);
                try (ResultSet rows = statement.executeQuery()) {
                    return rows.next() ? rows.getString("status") : null;
                }
            }
        }
    }
}
```

This is an example of **read routing**, not replication management code. It assumes `primary` and `readReplica` are properly configured and secured; error handling, not-found behavior, fallback, transactions, and metrics must be added per application.

Specifically:

- Do not accept `requireFreshRead` directly from the client and trust it as a security boundary; the application decides based on use-case semantics.
- A `SELECT` from a replica not finding an order **does not prove** the prior write transaction failed; it may simply be lagging.
- After failover, the router/connection pool must evict stale connections and connect to the correct new primary; the application does not become safe just by having two URLs.
- When a consistent read transaction across multiple SQL statements is needed, **read from the same appropriate node/snapshot**. Switching between primary and replica mid-transaction can produce an inconsistent view of data.

### What if an error occurs during `commit()`?

Suppose Java sends `COMMIT` to the primary, the server commits, and the network drops before the ACK reaches the caller. At that moment a failover occurs. **From the caller's perspective, the operation outcome may be unknown**; do not generate a new operation ID and blindly retry the write.

A safer design uses a **stable operation ID + unique constraint** in the authoritative database, looking up or retrying idempotently with the same payload. However, if the system uses an asynchronous replica and **loses an ACKed commit across failover**, the idempotency record can also be lost; an idempotency key cannot substitute for durability policy and reconciliation with external side effects.

## 15. Application recoverability extends far beyond the database

A successful PostgreSQL restore alone is not enough for the Java application to run properly again:

| Component | Needs to be in the recovery plan? | Why |
| --- | --- | --- |
| Database data and schema | Yes | Restores records, constraints, indexes, and structure |
| Associated WAL/archives | Yes if using PITR | Recovers to a recovery target after the base backup |
| Roles, permissions, DB config | Yes | Application may fail to connect or have wrong permissions after restore |
| Extensions, versions, collation, encoding | Needs verification | Differences can cause errors or alter comparison/sorting behavior |
| File/object storage | Yes if business data lives outside DB | Orders may reference non-existent invoice/attachment files |
| Encryption keys and secrets | Must be preserved securely | Without keys, decryption/startup may be impossible |
| Queue/outbox/event offsets | Needs design | After restore, may emit duplicates, skip, or replay wrong events |
| Search indexes, caches, projections | Usually rebuildable, but needs a plan | Derived data may not match the newly restored DB |
| Job schedulers, cron, app config | Yes | Prevents old workers from mutating the newly restored database |
| DNS/proxy, routing, TLS | Yes | Service has right data, but clients cannot connect |

For example: the database is restored to 09:59, but a consumer already sent an order confirmation email at 10:01. If the 10:01 order no longer exists in the new DB, the system needs **reconciliation**; `pg_restore` cannot "roll back" a sent email.

To prevent duplicate side effects after recovery, design clear outbox, inbox/idempotency, and business keys. A backup restores **DB state**, not atomically the entire external world.

## 16. Backups must be protected from the same failure domain as production

A sound backup strategy separates **failure domains**:

1. **Location:** never keep the only copy on the same volume/host as the running database.
2. **Accounts:** do not grant every service account permission to delete or alter backup copies.
3. **Retention:** retain recovery points aligned with error-detection time, legal obligations, and storage cost.
4. **Immutability:** consider object lock/WORM or appropriate immutable retention mechanisms to reduce the risk of malicious deletion/modification.
5. **Encryption:** protect data in transit and at rest; manage decryption keys separately from backups while ensuring they remain recoverable in an incident.
6. **Multiple failure domains:** consider offsite or cross-region copies depending on the risk of losing an entire region.
7. **Auditing:** track who creates, accesses, restores, alters retention, and deletes backups.

The **3-2-1** rule is often used as a starting point: keep multiple copies of data, on more than one storage type/location, with at least one copy separated from the primary site. However, this is **not a mathematical proof of safety**; the quality of permission separation, immutability, encryption keys, and restore testing matters more than merely counting copies.

A backup encrypted with a lost key is unusable. Likewise, an "offline" backup that has never been test-restored into a real environment may fail when needed most.

## 17. Recovery testing: backups are judged by restores

A good test should be conducted in an **isolated environment**, without overwriting the production database. It can be organized into stages:

### Step 1 — Select a clear recovery point and scope

Choose the backup snapshot/base backup, WAL/log range, recovery target point, and DBMS/version to restore. Inspect files/manifests, backup history, catalog, and encryption. Do not mistakenly pick the newest copy if the goal is **before a logic error**.

### Step 2 — Provision a separate environment

Isolate networks, credentials, endpoints, storage, and database names. Block jobs that send real emails/payments, external consumers, and webhooks triggered from the restore environment. Prevent old applications from accidentally connecting and writing to the newly restored data.

### Step 3 — Perform a full restore using the chosen method

- Logical backup: create target database and run `pg_restore` or the corresponding tool.
- Physical backup: assemble a valid data directory and replay required WAL according to the runbook.
- PITR: set the recovery target, confirm the system stops at the right point, and create a new timeline per DBMS mechanisms.

**Do not restore directly onto the serving cluster** before evaluating how to preserve valid transactions that occurred after the recovery point.

### Step 4 — Verify both technical and business aspects

| Check | Example | Significance |
| --- | --- | --- |
| DB starts and recovery completes cleanly | Connecting to restored DB, recovery/timeline status | Files/logs were sufficient for engine recovery |
| Schema and permissions | Tables, views, indexes, constraints, extensions, roles | Application can run with proper authorization |
| Data invariants | `available >= 0`, FKs, non-negative totals | Data satisfies structural constraints |
| Marker records | Operation IDs ACKed before target are present | Verifies the recovery point |
| Post-target records | Mistaken delete is not applied | Proves replay stopped at the right time |
| External DB references | Invoice/object storage files exist | Avoids records pointing to missing data |
| Java application | Smoke tests logging in, reading, and test writing on restored DB | Service is recoverable, not just the database |
| Recovery duration | From detection until tests pass | Compares actual RTO against target |

Equal `SELECT COUNT(*)` values should not be considered sufficient. Two record sets can have the same row count while differing in contents; reconcile business keys, hashes/aggregates, critical sample records, and system-specific invariants.

### Step 5 — Rehearse traffic cutover

Verify proxy/DNS, pools, write permissions, the new leader/replica, and fallback according to the runbook. Conduct drills with clear safety boundaries; there is no need to actually shift production traffic without approval. Record errors, manual steps, human dependencies, and timings.

## 18. Runbook: should you failover or restore during an incident?

```mermaid
flowchart TD
    A["Data or database incident"] --> B{"Is the data state still trustworthy?"}
    B -->|"Yes, only primary is unavailable"| C["Consider failover to a valid replica"]
    C --> D["Fencing + promote + reconnect"]
    D --> E["Reconcile ACKed writes"]
    B -->|"No, data was wrongly written/deleted"| F["Identify clean data point"]
    F --> G["Restore backup / PITR in isolated environment"]
    G --> H["Verify + reconcile subsequent valid data"]
    H --> I["Controlled cutover/data-repair plan"]
    E --> J["Application serves traffic and is monitored"]
    I --> J
```

The runbook should distinguish **infrastructure incidents** from **data-correctness incidents**:

1. Identify symptoms: primary unresponsive, disk failure, accidental deletion, or wrong business payloads.
2. Preserve evidence: logs, necessary WAL, ACKed operation IDs, application events, and replica status.
3. Avoid actions that destroy recovery options: do not hastily delete logs, blindly promote, or let workers run against unverified data.
4. Choose the strategy: **failover** to continue with valid data; **restore/PITR** when a clean historical state is needed.
5. If restoring to before the present, plan how to preserve/reconcile valid transactions after the recovery target to avoid further data loss.
6. Test in an isolated environment, verifying data, permissions, dependencies, and application behavior.
7. Shift traffic under authorized decision; update connection pools, routers, and workers.
8. Measure observed RPO/RTO, record impact, and re-drill any discovered weaknesses.

For failover, **fencing** prevents the old primary from continuing to accept writes once another node is promoted. For restore, **environment isolation** prevents consumers or jobs from accidentally writing to the dataset being rescued. Both measures guard against different risks and are equally critical.

## 19. Metrics to monitor regularly

| Metric | Applies to | Question to answer |
| --- | --- | --- |
| Backup job success/failure and timestamp of latest valid copy | Backup | Is there a sufficiently fresh recovery copy? |
| Size, manifest/checksum, and repository accessibility | Backup | Are files complete, readable, and untampered? |
| WAL archive lag, continuous WAL chain | Backup/PITR | Can we replay up to the target point? |
| Backup retention, expiry, and immutability | Backup | Is history retained long enough and protected from accidental deletion? |
| Restore test success rate | Recovery | Can backups actually rebuild the DB/application? |
| Restore duration and application readiness | Recovery | Does measured RTO meet the target? |
| Replica receive/write/flush/replay lag | Replica | How far behind are read replicas and promotion candidates? |
| Failover duration, fencing, and old-primary writes | Replica/HA | Can roles switch quickly without split-brain? |
| Count of ACKed operation IDs lost after incident | Durability/RPO | Were client commitments violated? |
| Data requiring reconciliation after restore | Business | Are valid transactions or external side effects out of sync? |

A cluster with **near-zero replication lag** does not prove it can restore data from three days ago. A system with **90-day backup retention** does not prove it can recover within a 15-minute RTO. The two metric groups measure different properties.

## 20. Common mistakes

1. **"We have three replicas so we don't need backups."** Valid logic bugs, accidental deletes, or malware can affect every replica.
2. **"If daily backups are green, restore will definitely work."** You must test restoring, verify data, and start the application.
3. **"A read replica returning stale data is a database bug."** Async replicas can lag by design; publish freshness contracts.
4. **"Synchronous replicas mean we have multiple historical recovery points."** Synchronous replication protects current state, not past snapshots.
5. **"Volume snapshots are always consistent backups."** You must account for WAL, multi-volume scope, consistency, and restore mechanics.
6. **"`pg_dump` + some WAL is enough for PITR."** PostgreSQL WAL PITR requires a physical backup and log chain, not WAL applied directly onto a logical dump.
7. **"Having a base backup means having WAL for every point in time."** Continuous WAL archiving and retention/chain integrity must be configured and verified.
8. **"RPO=0 because replicas track the primary closely."** ACK, flush, lag, failover selection, and failure domains all matter.
9. **"Restore to before the delete and all subsequent data comes back automatically."** Valid transactions after the target must be reconciled/replayed.
10. **"Setting `setReadOnly(true)` in JDBC automatically routes SELECTs to a read replica."** That depends on routing/DataSource, not the JDBC flag.
11. **"Keeping a copy on the same host as the DB is complete redundancy."** A single host/volume failure can destroy both source and backup.
12. **"Having backup files without decryption keys is fine."** Encrypted data without keys usually cannot be recovered.
13. **"Caches/search indexes naturally match after a restore."** Derived data and event offsets may require rebuild/reconciliation.
14. **"Run `pg_restore` over production to test quickly."** Can corrupt live data, permissions, and new transactions; always use an isolated environment.
15. **"Replication is backup, backup is replication."** The two mechanisms serve different goals and complement each other.

## 21. Self-check exercises

**Q1.** A primary and two read replicas have all applied a mistaken `DELETE`. Can we simply promote one of the remaining replicas to recover the deleted rows? Why?

**Q2.** The primary crashes suddenly; a replica has received and flushed all ACKed commits. During failover, which mechanism typically restores service faster: promoting the replica or rebuilding a new database from a logical dump?

**Q3.** Nightly logical backups run at 00:00; the application writes continuously with no intermediate recovery logs. An incident occurs at 18:00. Which writes are at risk of not being recoverable if only the latest dump remains?

**Q4.** There is a PostgreSQL base backup at 08:00, but `archive_command` has been failing since 09:00. An accidental deletion occurs at 13:00. Can we confidently assert PITR to 12:59?

**Q5.** A `pg_dump` of one database completed. Are cluster-wide roles, object storage containing invoices, and application configurations guaranteed to be backed up in that same snapshot?

**Q6.** A Java application writes an order successfully, then reads immediately from an asynchronous replica and gets 404. Does this prove the transaction never committed?

**Q7.** A delayed replica is configured to apply logs 15 minutes behind. The team discovers an accidental deletion after 2 hours. Why does it not replace historical backups?

**Q8.** Backup files still exist, but the decryption secret/key has been lost. What is the practical risk?

**Q9.** After PITR to 11:59 to exclude a bad command at 12:00, valid payments at 12:10 were confirmed by the partner but are absent from the new DB. What must be done?

**Q10.** A backup job consistently reports success, yet nobody has ever run a restore test. Can an RTO of 30 minutes be declared proven?

**Q11.** A storage snapshot captures PostgreSQL's data volume while omitting the volume containing WAL. Why might that copy fail to restore?

**Q12.** A system uses only synchronous replicas within a single region, and backups reside in the same infrastructure/administrative account. Which failure domains remain unseparated?

**Q13.** One reporting query can tolerate data a few seconds stale, while a newly created order screen must display immediately. How should the two read paths be routed?

**Q14.** After recovery, the order row count matches pre-incident levels, yet total amounts and several operation IDs differ. Can the restore be declared accurate based solely on `COUNT(*)`?

**Answer hints:**

1. **No.** Replicas already received the delete and lack the same data. You need backup/PITR or a reliable historical recovery option.
2. **Promoting the replica** is usually faster because data is already loaded, though fencing and proper replica selection must be ensured.
3. Writes after the latest dump risk being lost if restoring solely from that dump; verify the actual scope and snapshot.
4. **No.** PITR requires continuous WAL up to the recovery target; missing logs can make the target unreachable.
5. **No.** `pg_dump` focuses on one database; globals/roles, external files, and configurations require separate backup plans.
6. **No.** The replica may not have replayed the change yet; use the primary or wait for a watermark/session consistency when read-your-writes is required.
7. When detected after the delay window, the delete may already have been applied; replicas also do not retain multiple independent historical points.
8. It may be **impossible to decrypt and recover** the data even though the files are intact.
9. Reconcile and restore/transfer valid transactions after the PITR point while avoiding duplicate payment execution.
10. **No.** RTO must be measured through a full restore drill covering data, permissions, application, and routing.
11. Physical data may be inconsistent and lack recovery WAL; a DBMS-supported snapshot or base backup is required.
12. Region-wide loss, shared-account failure/compromise, accidental deletion of backups, key loss, or shared operational errors can still affect everything.
13. Reports can use a replica if the SLA allows staleness; post-write screens should read from the authoritative primary or a replica that has reached an appropriate commit token.
14. **No.** Check IDs, contents, invariants, and business reconciliation; identical row counts do not guarantee identical data.

## Conclusion

**Serving replicas** and **backups** are both ways to keep multiple representations of data, yet they have **completely different goals and temporal properties**. Replicas improve availability, scale reads, and can shorten failover; they typically replicate valid committed mistakes as well. Backups preserve past states and provide a restore/PITR path, but cannot replace an always-ready replica serving traffic.

In **DATA_PERSISTENCE_FUNDAMENTALS**, a trustworthy persistence architecture needs **both replication/failover policies and backup/restore** aligned with RPO/RTO. Control backup consistency points, retain sufficient WAL, separate failure domains and access permissions, monitor replication lag, rehearse restores in isolated environments, and reconcile data alongside external side effects. Only when you can **restore accurate data** and **serve the application properly again** after a tested failure have these two lines of defense truly done their job.
