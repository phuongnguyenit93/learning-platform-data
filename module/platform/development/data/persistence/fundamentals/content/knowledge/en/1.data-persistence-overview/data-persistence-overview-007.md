# Distinguishing Durable Storage from Caches, Replicas, and Backups

In the **DATA_PERSISTENCE_FUNDAMENTALS** module, learners examine the entire data storage lifecycle of a Java application: choosing data models, designing schemas, queries and indexes, protecting transactions, handling isolation and concurrent updates, responding to connection errors, evolving schemas, security, backups, and improving performance. Before selecting technologies, four roles commonly seen in architectures must be distinguished: **durable storage, caches, live replicas, and backups**.

All four can hold values that look identical, yet they solve different problems. Confusing their roles can cause lost orders when a cache expires, stale reads from a replica, or an inability to recover after an accidental delete replicates across every server.

After this lesson, you will be able to:

- Explain “durable data” under a defined failure scope, and why a successful write does not automatically mean safety from every disaster.
- Place source-of-truth storage, caches, replicas, and backups appropriately based on purpose, write authority, lag tolerance, and recoverability.
- Analyze scenarios involving crashes, machine loss, accidental deletion, data corruption, network faults, and failover.
- Design read/write paths in Java, define RPO/RTO targets, and verify recoverability.

## 1. What Does Durable Storage Actually Guarantee?

**Durability** indicates that a change acknowledged as complete by the system can survive anticipated classes of failures. It is the **D** in ACID for database transactions. For instance, when a database confirms `COMMIT` on an order status update, the application expects the record to remain after the database process restarts.

However, always ask **“durable against which failures?”**:

| Failure | What mechanism is needed to preserve or recover data? |
| --- | --- |
| Java process killed abruptly | Store critical state in storage independent of process memory |
| Database process crash | Write-ahead log (WAL) or equivalent journal, plus database recovery procedures |
| Server power loss | Write to storage hardware per durability guarantees; DB and hardware settings must align |
| Complete disk or server destruction | Redundant copies on separate hardware or locations; may combine replication and backups |
| Entire deployment zone loses connectivity | Multi-zone architecture, failover mechanics, and rules choosing the authoritative copy |
| Accidental deletion or buggy software writes | Backups with recovery history, point-in-time recovery, or versioning/audit mechanisms |
| Ransomware altering or encrypting systems | Isolated backups, restricted write/delete permissions, immutable copies, and tested recovery procedures |

**A successfully committed transaction does not guarantee survival against all physical failures or destructive actions.** Real guarantees depend on the database engine, log-to-disk flush settings, storage hardware, replica count, failover procedures, and backup strategy.

### 1.1. Writing to Memory, Writing to Disk, and Committing

In a transactional database, writes typically follow this path:

1. The Java application sends SQL statements inside a transaction.
2. The database checks constraints and prepares changes.
3. The database records recovery information in a WAL/journal according to its configuration.
4. The database acknowledges `COMMIT` once configured commit conditions are met; main data pages may be written to data files later.
5. If the process crashes, recovery replays logs to reconstruct committed transaction state.

Not every DBMS executes identical steps. For example, relaxing disk-sync requirements can improve write speed at the risk of losing transactions committed right before a crash. Calling `write()` on a file successfully or holding an object in a JVM `HashMap` **is not equivalent** to a durable commit. Data already on disk is also not automatically safe against hardware failure or accidental deletion.

At the same time, **durable** does not mean **always available**: a server may retain data intact while temporarily unable to serve queries. Nor does it mean **business-consistent**: a transaction can be durably saved yet contain wrong values due to a calculation bug.

## 2. Four Storage Roles Seen from the Application

| Criterion | Authoritative durable storage | Cache | Replica | Backup |
| --- | --- | --- | --- | --- |
| Primary purpose | Record and preserve business state | Speed up access, reduce source load | Scale read capacity or support availability/failover | Recover after loss, corruption, or erroneous edits |
| Incoming data | Validated transactions/commands | Copied from source or recomputed | Synchronized changes from active writer | Snapshots/versions captured at recovery points |
| Authority to decide truth | Yes, within its ownership scope | Usually no | Usually no while a follower; may be promoted on failover | Not used for live online transaction processing |
| Freshness | Reflects acknowledged committed state | May be stale due to TTL or invalidation failures | May lag under asynchronous replication | Intentionally holds historical state |
| Losing this component alone | Risk losing business state unless redundancy/recovery exists | Usually rebuildable from source | Can be rebuilt as long as source remains intact | Loses ability to restore points held only in that backup |
| Typical implementation | Transactional database, designed durable log | App memory, Redis, CDN | Database read replica/follower | Full/incremental backups, consistent snapshots, WAL archives |

These are **architectural roles**, not rigid product labels. Redis can be configured for persistence and even serve as a primary store in an appropriate design. A replica can write durably to disk. A snapshot can be used to create a backup. What matters is **how the system uses the component, who may write to it, and whether a recovery workflow exists**.

### 2.1. “Copy” Has More Than One Meaning

In technical discussions, calling everything a “copy” creates confusion:

- **Replica:** a copy *actively participating in the live system*, receiving changes from the source to serve reads or enable failover when the primary fails.
- **Backup copy:** a copy stored *for recovery*, usually carrying timestamps, version history, retention periods, and isolation from operational errors on the primary.
- **Read model/materialized view:** transformed data tailored for display, search, or reporting; rebuildable from the source or event logs.
- **Archive:** old data retained for long-term storage, lower cost, or auditing; does not implicitly satisfy rapid operational system recovery.

Separating these terms prevents flawed assumptions like “we have three replicas so we don't need backups”, or “we back up nightly so read queries will be faster”.

## 3. Example Architecture for a Java Ordering System

Suppose an e-commerce platform handles thousands of product views and many orders daily. The system might combine:

- **Transactional database:** stores authoritative orders, totals, and payment status with transactions and constraints.
- **Cache:** holds product page details and select order summaries to reduce read latency.
- **Read replica:** serves analytics or history queries tolerant of replication lag.
- **Backup:** stores recovery points in an isolated location, combined with transaction logs for point-in-time recovery.

~~~mermaid
flowchart TB
    A["Java API / application"] -->|"Writes, reads needing latest data"| P[("Primary database")]
    A -->|"Fast reads"| C[("Cache")]
    C -. "Cache miss / expired" .-> P
    P -->|"Replicate changes"| R[("Read replica")]
    A -->|"Lag-tolerant reports"| R
    P -->|"Consistent backup + WAL"| B[("Isolated backup store")]
    B -. "Restore on incident" .-> X[("Recovery environment")]
~~~

This diagram illustrates roles: in practice, on a cache miss, Java code actively queries the database and populates the cache; the cache does not necessarily talk directly to the database. A replica may be promoted during failover, yet strict mechanisms must govern write authority to prevent **split-brain** (two nodes both believing they are primary).

**Write-path rule:** orders are written to the authoritative database and acknowledged only after the application's chosen commit conditions complete. Caches and replicas receive data to assist reads or availability; backups preserve recoverable historical states. They never replace the transactional write path merely because they contain similar data.

## 4. Cache: Optimizing Speed, Accepting Rebuildability and Staleness

Caches typically hold expensive query results or computations. A cache can lose entries due to restarts, eviction, TTL expiration, or memory pressure, yet the system must still be able to retrieve critical data from durable storage.

### 4.1. Three Common Strategies

| Strategy | How it works | Advantages | Risks to handle |
| --- | --- | --- | --- |
| **Cache-aside** | App checks cache; on miss, reads source and writes cache | Simple, avoids caching rarely used items | Stale data, refresh race conditions, cache stampedes |
| **Write-through** | Write path updates source and cache per system policy | Keeps cache closer to recent writes | Partial failures, write latency, defining completion semantics |
| **Write-behind/write-back** | Write to cache first, flush to durable store asynchronously | Lowers immediate write latency in certain workloads | Risk losing unflushed updates if cache crashes; fits only when risk is acceptable with extra durable queuing |

For order or payment records, **do not respond that an order is durably saved simply because it reached a cache**. If an application uses write-behind, it must implement durable queues/logs, retries, write ordering, and deduplication aligned with business commitments.

### 4.2. Cache-Aside Read Example in Java

This minimal example assumes `OrderRepository` reads from the authoritative source while `OrderCache` holds temporary summaries. The API returns `Optional.empty()` if missing; `Duration` specifies the application-defined cache expiration.

~~~java
import java.sql.SQLException;
import java.time.Duration;
import java.util.Optional;

record OrderView(String id, String status, long version) {}

interface OrderRepository {
    Optional<OrderView> findById(String orderId) throws SQLException;
}

interface OrderCache {
    Optional<OrderView> get(String orderId);
    void put(String orderId, OrderView order, Duration ttl);
    void evict(String orderId);
}

public final class OrderQueryService {
    private final OrderRepository repository;
    private final OrderCache cache;

    public OrderQueryService(OrderRepository repository, OrderCache cache) {
        this.repository = repository;
        this.cache = cache;
    }

    public Optional<OrderView> findById(String orderId) throws SQLException {
        Optional<OrderView> cached = cache.get(orderId);
        if (cached.isPresent()) {
            return cached;
        }

        Optional<OrderView> current = repository.findById(orderId);
        current.ifPresent(order ->
            cache.put(orderId, order, Duration.ofSeconds(30))
        );
        return current;
    }
}
~~~

This illustrates **read roles**, not production-ready code: production code needs acceptable staleness controls, timeouts, cache error handling, sensitive data rules, race-condition handling, and monitoring. If the cache is unreachable, the app can bypass it and query the database if operational policies permit. When business logic needs just-committed state, read from a path offering suitable freshness instead of blindly trusting the cache.

### 4.3. Cache Invalidation Can Still Fail

Suppose the application performs:

1. Commit the new order status to the database.
2. Call `cache.evict(orderId)`.
3. Return the result to the user.

If step 1 succeeds yet step 2 fails, the cache keeps holding stale status. Setting a TTL bounds how long stale values linger, yet **TTL does not guarantee immediate post-write freshness**. For stricter requirements, use an outbox or reliable change stream to emit invalidations, check record `version`, or read directly from the primary on sensitive paths.

Even when eviction succeeds, a concurrent cache-miss read can fetch an older value and write it back into the cache *after* eviction. When high freshness is mandatory, design explicit versioning, serialization, or consistency guarantees. Cache-aside does not inherently provide strong consistency.

## 5. Replica: Scaling Reads and Supporting Availability

**Replication** copies changes across storage nodes so the system can distribute load and maintain options when a node fails. A Java application might use one `DataSource` for writes and another `DataSource` for read queries tolerant of slightly older data. Still, define **replication lag** bounds and rules for primary failure.

### 5.1. Synchronous vs. Asynchronous

- **Asynchronous:** the primary can report commit before replicas receive all changes. This yields lower write latency in many setups, yet replicas can lag and risk missing the latest commits if the primary is permanently lost.
- **Synchronous:** commit waits for acknowledgment from one or more members per configured policy. This narrows the data-loss window, at the cost of higher latency and reduced availability if required members stop responding. **Replica acknowledgment does not always mean durable flush to disk on every device**; verify exact system semantics.

For instance, a customer completes payment and returns to the order page. If that page queries an asynchronous replica lagging by two seconds, the user may still see “awaiting payment”. When **read-your-writes** is required, read from the primary right after writes, use replication position/LSN tokens to wait for catch-up, or use consistency mechanisms provided by the platform.

### 5.2. Failover Does Not Turn a Replica into a Backup

When the primary fails, the system may select an eligible replica for promotion. The procedure must identify the most up-to-date node, fence the old primary from accepting writes, update application connection routing, and verify data after cutover. If the replica had not received every commit, promotion can lose updates the old primary had acknowledged.

Replicas also **receive technically valid mistakes**. If an administrator accidentally runs `DELETE FROM orders` and commits, that deletion can replicate to every follower. Replicas therefore provide no independent timeline to roll back before the deletion.

## 6. Backup: Protecting the Ability to Return to a Known State

A **backup** is data and recovery metadata stored according to retention, scope, and access policies. A copy becomes a useful backup solution only when it can **restore a consistent system** within conditions and timeframes acceptable to the business.

Common forms:

| Type | Contents | Notes |
| --- | --- | --- |
| **Full backup** | All data in backup scope at a consistent point | Large footprint; typically the base for restoration |
| **Incremental backup** | Changes since a prior backup checkpoint (usually the most recent in the chain) | Restoration depends on the intact chain of backups |
| **Differential backup** | Changes since the base full backup | Simplifies restore compared to long incremental chains, at higher storage cost |
| **Storage snapshot** | Point-in-time capture of storage volume state | Requires database-level consistency; snapshots inside the same failure domain lack isolation |
| **WAL/binlog archiving** | Ordered change logs enabling replay after a base backup | Must preserve complete log sequence, config, timestamps, and verify restores |

**Point-in-time recovery (PITR)** restores to a specific moment—for example, right before an accidental delete. It typically requires a consistent base backup **plus** an unbroken log sequence up to the target point. Exact tooling and mechanics differ across PostgreSQL, MySQL, SQL Server, and other engines.

Never just copy open database data files and assume the copy is usable. Missing files, out-of-order copies, or inconsistent snapshots can render the dataset unrecoverable. Use DBMS-supported backup tools along with proper configuration and encryption key protection.

### 6.1. RPO and RTO: Two Requirements to Design from the Start

**RPO (Recovery Point Objective)** is the maximum acceptable data loss if recovery is required after an incident. **RTO (Recovery Time Objective)** is the target duration to restore service.

Suppose a system takes a daily full backup at 02:00 without archiving WAL segments. If the primary database and all replicas are lost at 17:00, the latest recovery point may be 02:00: the system risks losing roughly **15 hours** of updates. That violates a 15-minute RPO even though every backup job reported “success”. Increasing backup frequency or continuously archiving WAL lowers potential loss **only if those artifacts reliably reach safe storage and can be restored**.

If at 17:00 the system can recover up to 16:55, data loss in that case is 5 minutes. Yet if downloading backups, replaying WAL, verifying integrity, and switching traffic takes 4 hours, actual RTO remains around 4 hours. Both metrics must be measured separately.

### 6.2. What Makes a Backup Trustworthy?

1. **History:** retain multiple recovery points to roll back prior to logic bugs or corruption.
2. **Isolation:** store backups outside the primary failure domain, restrict delete privileges for operators, and use immutable/WORM storage during retention where appropriate.
3. **Protection:** encryption, least-privilege access, and strict controls over sensitive data and decryption keys.
4. **Consistency:** snapshots, base backups, and log sequences must combine into a valid, verifiable database state.
5. **Verification:** periodically restore into an isolated environment, validate data and core functionality, and record measured RPO/RTO.
6. **Runbook:** document owners, schema versions, app configs, DNS/connection changes, and steps to bring the service back online.

**Never treat “backup job succeeded” as sufficient proof.** A backup missing its decryption key, missing WAL segments, sitting on the same disk, or never restore-tested can fail when truly needed.

## 7. Choosing Mechanisms by Failure Scenario

| Scenario | Cache | Replica | Backup | Primary decision |
| --- | --- | --- | --- | --- |
| Cache TTL expires or cache restarts | Loses transient copies | Typically unrelated | No restore needed | Read from source of truth and repopulate cache |
| Java API crashes after transaction commits | Rebuilds read data from source | Can serve reads | Usually not needed | Determine whether transaction committed before retrying |
| Primary goes down while replica has full data | Cannot rescue primary state | Can fail over | Separate fallback option | Elect and promote authoritative node; avoid split-brain |
| Primary lost while replica lags | Does not protect recent updates | May miss latest commits | May recover more depending on logs/backups | Assess commit policy, data loss, and reconcile |
| Accidental `DELETE` replicates to replica | May briefly retain stale data, untrustworthy | Usually also deleted | Can roll back prior to deletion | PITR, reconciliation, and handling writes after restore point |
| Database destroyed by ransomware | May also be affected | May also be affected | Useful if isolated and protected from modification/deletion | Restore from clean copy and remediate root breach |
| Reporting read model corrupted | Can clear and rebuild | Doesn't fix transformation bugs | Source data/logs enable reconstruction | Fix transformation logic and rebuild read model |

Not every incident demands a full system restore. Pick the **smallest action that restores correctness**: cache misses usually require re-reading; primary outage may need failover; accidental deletion needs a historical restore point; logic bugs may require fixing code and recomputing derived data.

## 8. Write and Read Paths in Java: Placing Guarantees Properly

Suppose a user completes payment and Order must record the new state. The write path should:

1. Accept the command with a transaction/request ID to prevent duplicate processing.
2. Check business rules and current state at the authoritative source.
3. Within one transaction, update the record, record necessary audit data, and insert outbox entries if publishing events.
4. Commit under the chosen durability policy; report success only per corresponding business rules.
5. Post-commit, invalidate or update caches, replicate to followers, and maintain backups via separate mechanisms.

Illustrative SQL showing two changes committed atomically in the same database; assumes `orders` and `outbox_events` exist and `order_id` and `event_id` are unique keys:

~~~sql
BEGIN;

UPDATE orders
SET payment_status = 'PAID',
    version = version + 1
WHERE order_id = :order_id
  AND payment_status = 'PENDING';

-- Insert event only when exactly one order row transitioned state.
INSERT INTO outbox_events(event_id, aggregate_id, event_type, payload)
VALUES (:event_id, :order_id, 'OrderPaid', :event_payload);

COMMIT;
~~~

In actual code, the application must verify `UPDATE` affected **1** row before running `INSERT`, and roll back otherwise; `:` parameters above are illustrative notation, whereas JDBC `PreparedStatement` typically uses `?`. The outbox prevents scenarios where “database committed yet sending the event to cache, message broker, or another service failed” permanently loses sync intent. A separate relay reads committed outbox events and retries delivery; consumers must tolerate duplicate events.

### 8.1. Example Transaction Skeleton with JDBC

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderPaymentWriter {
    private final DataSource dataSource;

    public OrderPaymentWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean markPaid(String orderId, String eventId, String payload)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int updated;
                try (PreparedStatement statement = connection.prepareStatement(
                        "UPDATE orders SET payment_status = 'PAID', "
                      + "version = version + 1 "
                      + "WHERE order_id = ? AND payment_status = 'PENDING'")) {
                    statement.setString(1, orderId);
                    updated = statement.executeUpdate();
                }

                if (updated != 1) {
                    connection.rollback();
                    return false;
                }

                try (PreparedStatement statement = connection.prepareStatement(
                        "INSERT INTO outbox_events "
                      + "(event_id, aggregate_id, event_type, payload) "
                      + "VALUES (?, ?, 'OrderPaid', ?)")) {
                    statement.setString(1, eventId);
                    statement.setString(2, orderId);
                    statement.setString(3, payload);
                    statement.executeUpdate();
                }

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException error) {
                connection.rollback();
                throw error;
            }
        }
    }
}
~~~

This illustrates atomicity between business record and outbox: an `INSERT` error rolls back the transaction, preventing an order state change without its outbound event. Production code must also verify payment authenticity, manage event IDs, handle duplicate requests, handle commits where the client lost the response, and ensure callers react appropriately to current state. A connection error right at `COMMIT` can leave the client **unsure** whether the transaction completed; never assume rollback or blindly retry a repeatable side effect.

On the read path, choose according to required consistency:

| Query type | Recommended read path | Reason |
| --- | --- | --- |
| Opening a rarely changing product description page | Cache with TTL/invalidation | Optimizes response time; minor lag acceptable |
| Checking status right after payment | Write source or read path guaranteeing read-your-writes | Avoids displaying stale status from replica/cache |
| Hourly sales report | Replica or read model built from source data | Offloads transactional DB; lag acceptable |
| Decision to deduct stock | Conditional write in transaction at inventory owner | Never decide based on stale snapshots or caches |
| Recovering accidentally deleted orders | Backup/PITR and audit logs | Requires pre-deletion historical state, not current reads |

## 9. Designing Recovery Alongside Performance and Security

Optimizing persistence should not look only at query latency or write throughput. Caches reduce read load; indexes accelerate durable queries; replicas parallelize reads; backups consume I/O and need scheduling. Every decision impacts consistency, cost, bandwidth, monitoring, and recoverability.

When selecting a solution, document:

| Question | Example requirement |
| --- | --- |
| Which data must never be lost? | Confirmed orders and payment outcomes |
| Maximum staleness per screen? | Search lists tolerate brief lag; post-payment screen needs immediate freshness |
| Maximum data loss after disaster? | RPO defined per business tolerance |
| How long can service be down? | RTO including restore, validation, and traffic cutover |
| Who can write and who can delete? | Least-privilege app accounts; backup privileges separated |
| Can we restore to an arbitrary point in time? | Requires consistent base backup and unbroken log chain |
| How do we know replication/backups work? | Monitor lag, last backup timestamp, job errors, and most recent restore drill |

Two pitfalls during schema evolution and recovery: older backups may reflect older schema versions that newer application binaries cannot read directly. Recovery plans must cover database version, compatible migrations, and matching application code. Furthermore, restoring a database without its accompanying outbox/events or decryption keys can leave the broader system non-functional even though tables reappear.

## 10. Case Exercise

A Java application has a primary database, Redis as cache, one asynchronous read replica, and daily full backups at 01:00. At 14:20, an administrator accidentally deletes all orders and commits; the delete quickly replicates to the replica. The cache still displays some older orders.

Determine:

1. Should the orders still visible in Redis be treated as authoritative data? Why or why not?
2. Can the replica return the system to the state before the deletion?
3. With only the 01:00 full backup, is there risk of losing orders created after that hour?
4. If complete WAL/binlog archives exist, can the system recover to 14:19:59?
5. After restoring, what must be verified before reopening write traffic?

**Analysis hints:**

- Redis may hold stale entries, miss newer records, or have expired entries; it cannot establish complete, accurate business state.
- The replica likely applied the delete already, so having an extra live node gives no pre-error rollback point.
- The 01:00 full backup lacks subsequent commits; without archived logs, losing data between 01:00 and 14:20 is a real risk.
- PITR can restore to a point before the mistake **if** base backups and logs are complete, applicable up to that point, and supported by recovery procedures. Time-based targets must account for timezones and transaction ordering; sometimes targeting a transaction ID or LSN is safer than a wall-clock second.
- Post-restore, verify integrity and row counts, related payment transactions, outbox/events, schema compatibility, permissions, and how to handle writes that arrived after the restore point. Test in an isolated environment before serving production traffic.

## 11. Implementation Checklist

Before putting a Java data storage system into production:

- [ ] Know the authoritative source for each data category and where writes are allowed.
- [ ] Understand the exact durability policy under which the database acknowledges `COMMIT`.
- [ ] Use caching for acceleration with TTL/invalidation, plus handling for cache misses and cache outages.
- [ ] Know whether replicas are synchronous or asynchronous, monitor lag, and handle read-after-write flows.
- [ ] Have a failover design, rules preventing dual primaries, and detection for un-replicated transactions.
- [ ] Keep backups isolated, versioned, secured, retained per policy, and backed by logs needed for PITR.
- [ ] Define RPO/RTO and measure them through actual restore drills.
- [ ] Rehearse accidental deletes, primary node loss, commit-time connection errors, and schema recovery.
- [ ] Monitor replication lag, cache hit/miss ratios, backup timestamps, and restore drill outcomes.
- [ ] Ensure performance optimizations do not silently weaken integrity or recovery guarantees.

**Key takeaway:** *Durable storage* preserves confirmed state across defined failure scopes; *caches* speed up access; *replicas* scale reads or assist failover; *backups* enable returning to a recoverable historical state. Reliable systems typically coordinate all four, with distinct responsibilities, consistency expectations, and verification practices for each role.
