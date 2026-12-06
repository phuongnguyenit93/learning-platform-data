# Using Caches or Read Replicas Instead of Backups

A Java application uses PostgreSQL as its primary data source, Redis to accelerate reads, and two read replicas to distribute read load. When asked "does the system have a data recovery plan?", the development team replies: **"We have Redis and two database replicas, so we don't need backups."** This is a **critical persistence design pitfall**. Replicas can help serve reads fast or survive certain server failures, yet generally **cannot recover yesterday's state when today brings an accidental delete, malicious encryption/alteration, or a business bug that already propagated across every copy**.

In the **Design Pitfalls** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this lesson examines the boundaries between **caches**, **read-serving replicas**, **independent backups**, and **point-in-time recovery**. Learners must identify flawed designs, prove why they fail during incidents, understand implications for Java/JDBC, and establish a backup-and-recovery plan verifiable with real data and metrics.

**Core thesis:** caches optimize **fast reads**, replicas primarily increase **availability or read capacity**, whereas backups provide **independently retained recovery points across time**. They complement each other, yet cannot be treated as equivalent simply because each holds some copy of the data.

## 1. Distinguishing the Three Mechanisms by Purpose and Lifecycle

| Component | Data Held Inside | Primary Role | What Happens During an Incident? |
| --- | --- | --- | --- |
| **Cache** (Redis, Caffeine, HTTP/CDN cache) | Precomputed values or partial copies of hot data | Lower latency, reduce DB reads | May vanish anytime via TTL, eviction, flush, or restart |
| **Read replica** | Copy synced from primary, possibly with replication lag | Distribute read load, optionally aid failover depending on setup | Bad edits/deletes replicate too; replicas can lag or fail |
| **Logical/physical backup** | Stored snapshot with metadata, format, and restore workflow | Restore data when source is lost or corrupted | Can recover a historical state properly saved and retained |
| **WAL/log archive for PITR** | Change-log stream replayed over a base backup | Recover to a specific point in time when tools support | Can restore right before an accidental delete if log chain is intact |

An architecture may combine all of these mechanisms:

```text
              Java API / worker
                  |
        +---------+-----------+
        |                     |
        v                     v
  Redis read cache       PostgreSQL Primary
  TTL / eviction               |
  derived data                 +----> Read replica A
                               |
                               +----> Read replica B
                               |
                               +----> Continuous WAL archive
                               |                 |
                               +----> Base backup|
                                         \       /
                                          v     v
                                  Independent backup vault
                                (restricted permissions, versioned)
                                              |
                                              v
                                   Restore lab / PITR when needed
```

**Test by question:** if an account authorized to delete data on the primary executed a SQL-valid yet business-wrong `DELETE`, **which copy still lets you recover the state prior to that statement?** A replica continuously applying new changes usually cannot; a historical backup with intact WAL and retention can.

### "Having Many Copies" Does Not Equal "Having Many Points in Time"

Replication creates extra copies of **evolving current state**. Backups retain one or more **historical recovery points in the past**. Those are two orthogonal axes:

```text
Current-copy axis:     Primary ──> Replica A ──> Replica B
                       advancing together toward newer state

Backup-history axis:   B0 -------- B1 -------- B2 -------- B3
                       retained points for later restoration
```

Node count cannot substitute for historical backup count. A cluster with five replicas that all received the same `DROP TABLE` may have zero copies preserving the old table.

## 2. Why Caches Are Not Recovery Sources

Typical caches operate via **cache-aside**:

1. Java reads Redis by key `order:42`.
2. On hit (*cache hit*), returns cached result; on miss (*cache miss*), reads the data source and populates the cache with a short TTL.
3. When the DB mutates, the application attempts invalidation or waits for TTL expiry.

```text
GET /orders/42
    |
    v
  Cache ---- hit ----> returns potentially stale value
    |
   miss
    |
    v
 PostgreSQL ----> populate cache ----> returns data
```

A cache does not completely represent the database because:

- **Incomplete:** only recently accessed keys exist; cold rows, historical records, and indexes/constraints are absent.
- **Ephemeral:** TTLs, LRU/LFU eviction, and memory pressure can drop entries to free RAM.
- **Intentionally clearable:** `FLUSHDB`, restarts, or cache cluster replacements wipe data while the app continues working by design.
- **Stale or inconsistent:** caches update asynchronously; one key might reflect version 7 while the DB sits at version 8, or two related keys might reflect different transactions.
- **Missing DB recovery metadata:** schemas, foreign keys, sequences, roles, transaction logs, encryption keys, and commit histories are absent.
- **No point-in-time retention promise:** if a cache is built to expire entries, you cannot ask "give me data as of 10:20 yesterday."

Even when Redis enables **RDB snapshots**, **AOF**, or replication, those are **Redis's own persistence/replication settings**; they do not turn cache entries into an independent, complete, verified backup of PostgreSQL. If Redis serves as the primary database for another system, design backups and recovery **for Redis as a real database**, rather than assuming every cache is a primary DB.

### Example: "Recovering" From Cache After Accidental Deletion

Suppose `orders` has 10 million rows. Redis currently holds 25,000 keys recently accessed by users. A buggy migration deletes 200,000 older orders from PostgreSQL.

A few hundred of those orders might sit in Redis, yet:

1. There is no way to prove those 25,000 keys cover the 200,000 deleted orders.
2. Some values are stale; amounts, statuses, or versions might not match final pre-incident state.
3. Relations to `order_items` and `payments` may be absent from the cache.
4. Cache entries may have been refreshed with **already-deleted** empty results or invalidated during the incident.

Pulling from cache and `INSERT`ing back into the DB is not a trustworthy recovery procedure. If you ever mine a cache as **supplementary forensic evidence** during emergency salvage, reconcile with full audits; never promise complete, accurate restoration solely from cache.

## 3. Why Read Replicas Do Not Replace Backups

In typical primary–replica setups, the primary writes transactions while replicas receive and apply logs/changes. Replication may be **asynchronous** (replicas lag behind primary), or configured for synchronous acknowledgment with product- and setting-specific behavior.

A read replica is fundamentally built to **stay caught up with the source**, not freeze state before logic bugs.

```text
10:00 Primary:  100,000 orders
10:01 Primary:  Accidental DELETE of 80,000 orders; COMMIT
10:01 Replica:  Receives and replays DELETE
10:02 Primary:  20,000 orders
10:02 Replica:  20,000 orders

Replica syncs very well -> logic errors replicate very well too.
```

Incidents replicas can help with vs. cannot solve on their own:

| Incident | Can a Replica Help? | Why Not Enough Alone |
| --- | --- | --- |
| Primary hardware failure | Can promote replica and redirect connections | Requires failover/fencing, RPO checks, pool and endpoint updates |
| Primary lacks read capacity | Offloads part of read workload | Still lags, may miss newest writes; does not scale single-leader writes |
| Committed bad `DELETE`/`UPDATE` | Generally no | Bad change applies on replicas too; needs historical backup/PITR |
| Bad schema migration | Generally no | DDL replicates or replicas hit the same app failure |
| Ransomware or compromised DBA role | Not guaranteed | Shared privilege, network, or control planes can wipe every node |
| Primary lost before logs reach replica | May retain older data to serve | Primary-ACKed transactions may be missing on async replicas |
| Need to roll back before 11:43 error | Not its primary function | Replicas follow the mutation stream; needs historical snapshot + log archive |

**Exception to distinguish:** some setups use a **delayed replica** with intentional replay lag, or take backups **off a standby**. Those can add recovery options, yet still require retention, consistency boundaries, independent permissions, timely bug detection, and **restore drills**. A delayed replica offers a finite "rescue window"; if an incident goes unnoticed past that window, the bad data replays anyway. A backup created from a replica **using proper backup tooling** can be a valid backup; the live online replica itself is still not a historical backup.

### Replication Lag Is Not an Archival Policy

If a replica lags by 20 seconds, you might briefly read pre-delete data. Yet **20 seconds of lag is not a reliable snapshot**: replay catches up as soon as CPU/network recovers, and individual replica queries observe shifting timestamps. Never treat accidental lag as an "undo accidental delete" strategy.

## 4. Three Failure Classes That Expose Flawed Designs

### 4.1. Logic Bugs Replicated Perfectly

An application bug commits `wallet.balance = 0` across too many users. Redis caches the new value; replicas replay the WAL. Not a single node went down, yet valid business data is gone.

**Test point:** select the latest backup prior to the bug, restore into an isolated environment, and reconcile legitimate transactions occurring after that point. Never assume replaying to the present is safe: WAL contains the bad command too, so PITR must **target a point just before the corrupting operation** where appropriate.

### 4.2. Shared Failure-Domain Incidents

Caches and replicas live in the same cluster/cloud account, under the same IAM admin and network. A leaked credential or mistaken infrastructure command can delete the database, caches, and replica volumes together.

**Test point:** are backups stored in a **separate failure domain and administrative privilege boundary**, with retention/immutability protection, recoverable encryption keys, and runtime app roles blocked from deleting backups?

Do not count regions alone: an object store in a second region inside the same account with shared delete permissions can still sit in the same administrative blast radius. Privilege separation and tamper/delete protection are core parts of recovery.

### 4.3. Copies Have Data Yet Cannot Restore the Application

A replica holds tables matching primary, yet spinning up a fresh DB lacks extensions, roles, connection secrets, schema migration versions, encryption keys, or linked object storage.

**Test point:** do not stop at `SELECT count(*)`. Restore schemas/permissions, boot the Java service with real configs, execute a safe read/write use case, and validate key business invariants.

## 5. Properties a Genuine Backup Must Satisfy

A backup strategy is judged not by file count, but by **recoverability of the right data within the required time**.

| Property | Evaluation Question | Evidence Required |
| --- | --- | --- |
| **Independence** | Does deleting/corrupting the source delete/corrupt the backup? | Isolated failure domain, permissions, and storage vault |
| **Consistency** | Can restoration bring the DB to a valid transactional state? | Consistent logical snapshot or physical + WAL protocol |
| **Historical** | Can we recover to before a logic error? | Sufficient retention, base backups, and WAL/logs |
| **Complete scope** | Does it include all schemas, data, metadata, and dependencies? | DB manifest, global objects, extensions, roles, secrets/keys, external storage |
| **Integrity** | Were files corrupted/truncated/tampered in transit or at rest? | Checksums, manifests, tool verification, read/restore tests |
| **Security** | Who can read, decrypt, delete, or alter backups? | Encryption, least-privilege IAM, audits, immutability/retention policies |
| **Emergency usability** | Can on-call access backups and keys without relying on the broken system? | Runbooks, audited break-glass access, drills |
| **Tested** | Has restoration succeeded within real RTO? | Restore drills, invariant and API checks, measured duration |

A copy on the primary's own disk is an **extra copy in the same failure domain**, not disk-loss protection. Object-storage backups with versioning where runtime roles still hold permanent-delete rights also fail threat modeling.

### The 3-2-1 Rule Is a Guideline, Not Proof

A common operational rule of thumb recommends **3 copies of data on 2 media types, with at least 1 off-site**. Adding immutable/offline copies and restore drills strengthens it. However, no magic ratio automatically meets every RPO/RTO or compliance mandate; what matters is that copies **do not fail together from one fault and can genuinely restore accurate data**.

## 6. PostgreSQL: Logical Backups, Physical Backups, WAL, and PITR

In PostgreSQL, primary mechanisms for **preserving recoverable state**—distinct from keeping a replica online—include:

### 6.1. Consistent Logical Backups via `pg_dump`

```bash
# Illustrative only for approved environments.
# Supply credentials securely; never put passwords on the command line.
pg_dump \
  --host=db-primary.internal.example \
  --username=backup_reader \
  --dbname=orders_db \
  --format=custom \
  --file=/secure/backups/orders_001.dump
```

`pg_dump` takes a consistent snapshot of one PostgreSQL database and exports schema/data while writes continue. A custom dump file is a **point-in-time logical backup**, not carrying ongoing WAL for PITR. If you have multiple databases, global roles, tablespaces, or off-DB dependencies, plan separate backups; one dump file never proves the entire system is backed up.

### 6.2. Physical Base Backups With Matching WAL

```bash
# Physical backup to a fresh target directory on backup storage.
# Verify permissions, disk capacity, and consistency conditions.
pg_basebackup \
  --host=db-primary.internal.example \
  --username=backup_operator \
  --pgdata=/secure/backups/base_001 \
  --format=plain \
  --wal-method=stream \
  --progress

# Verify manifest and files per tool version capabilities.
pg_verifybackup /secure/backups/base_001
```

`pg_basebackup` coordinates data files and required WAL to form a recoverable base backup. To support **subsequent PITR**, continuously archive the **WAL stream**, retaining enough history from base backup through recovery targets. One physical backup **does not automatically include endless future WAL**.

`pg_verifybackup` validates files against the manifest, yet **never replaces test restores**: a DB can start while the app still fails due to missing schemas/roles/extensions/secrets or off-DB dependencies.

### 6.3. PITR to Avoid Replaying Logic Bugs

```text
10:00  Valid base backup (B0)
10:01  WAL archive streams continuously
10:10  Valid transaction #A commits
10:20  Valid transaction #B commits
10:21  Accidental DELETE commits
10:25  Incident detected
          |
          v
   Restore B0 in isolated environment
   + replay WAL to JUST BEFORE bad DELETE
          |
          v
   Inspect data and decide reconciliation
   for valid transactions committed AFTER target
```

Targeting before the bad statement **excludes** legitimate commits that occurred after the target. Thus recovery does not end at replay: list request/operation IDs confirmed between the target and incident time, reconcile against external systems, and replay/compensate per business rules.

**Distinguish timestamps from commit boundaries:** timestamp targets face clock skew and concurrent commits within the same instant; for precision, use transaction ID/LSN identification procedures or supported engine targets. Never guess a target and immediately open production traffic.

### 6.4. Backups From Replicas Can Be Valid With Proper Tooling

Backups can be taken off a standby using PostgreSQL-supported mechanisms for the specific version/setup, provided required WAL, permissions, lag bounds, and consistency are met. In that case, **the independently stored artifact produced by the backup job** is the backup; the **live read-serving standby** still never turns into an immutable recovery point. Test restores against your exact topology.

## 7. Java Example: Cache Strictly as Read Optimization

This Java 17+ sketch shows clean persistence boundaries: **PostgreSQL is the source of truth**, while the cache holds TTL-bounded read views. On cache miss, the service reads DB to repopulate; losing the cache never loses business records.

Assume table:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL
           CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Illustrative JDBC read code:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Duration;
import java.util.Optional;

public final class OrderReadService {
    public record OrderView(long orderId, String status, long version) {}

    public interface Cache {
        Optional<OrderView> get(long orderId);
        void put(long orderId, OrderView value, Duration ttl);
        void evict(long orderId);
    }

    private final DataSource primary;
    private final Cache cache;

    public OrderReadService(DataSource primary, Cache cache) {
        this.primary = primary;
        this.cache = cache;
    }

    // Suitable only for use cases tolerating slightly stale reads.
    public Optional<OrderView> findForDisplay(long orderId)
            throws SQLException {
        Optional<OrderView> cached = cache.get(orderId);
        if (cached.isPresent()) return cached;

        Optional<OrderView> fromDb = findFromPrimary(orderId);
        fromDb.ifPresent(row ->
                cache.put(orderId, row, Duration.ofSeconds(30)));
        return fromDb;
    }

    // Bypass cache when latest authoritative state from primary is needed.
    public Optional<OrderView> findFromPrimary(long orderId)
            throws SQLException {
        String sql = """
            SELECT order_id, status, version
            FROM orders WHERE order_id = ?
            """;
        try (Connection c = primary.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            ps.setQueryTimeout(5);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) return Optional.empty();
                return Optional.of(new OrderView(
                        rs.getLong("order_id"),
                        rs.getString("status"),
                        rs.getLong("version")));
            }
        }
    }
}
```

**Reading the example's contract properly:**

- This is a **read cache**; cached values may be stale within TTL/invalidation windows. Never use `findForDisplay()` to authorize payments, reservations, or invariant updates.
- If PostgreSQL fails or data is deleted, the cache **is not** a source to rebuild tables or transaction history. `findFromPrimary()` must let DB errors surface for proper handling rather than silently falling back to stale cache as authoritative truth.
- `Cache` represents Redis/Caffeine; add timeouts, fallback policies, metrics, and fail-open/fail-closed behavior per use case. If cache fails, read endpoints may bypass it to hit DB, with load shedding to stop **cache stampedes** from crushing the DB.
- `try-with-resources` returns connections to the pool. `setQueryTimeout()` does not replace pool-acquire or network timeouts.
- Upon DB updates, design **post-commit** invalidation or version-aware caching, paired with TTL/CDC/outbox to recover missed invalidations. Never hold DB transactions open waiting on Redis.

Crucially, even a cache kept 100% accurate under normal operation **is still not a backup** if it lacks historical versions, retention, restore mechanics, and an independent failure domain.

## 8. When Primary Fails, Should You "Write to Cache and Sync Later"?

This is a dangerous variant of confusing caches with sources of truth. An ordering API built for PostgreSQL switches during a DB outage to:

```text
DB unavailable
  -> write order to Redis cache
  -> return "ORDER_CONFIRMED" to customer
  -> hope to flush to DB later
```

If Redis is actually configured as a cache, entries can be evicted, lost on restart, or never durably flushed; the API **confirmed a transaction with zero commit evidence at the business source**. Making Redis a temporary primary write store is a **brand-new architecture** demanding its own durability, idempotency, ordering, conflict resolution, quotas, and backups; never slap `catch(SQLException) { cache.put(...); }` onto a service and call it safe.

More appropriate options:

1. **Fail closed** on commands needing durable commits: return retryable errors instead of false confirmations.
2. **Durable queue** explicitly designed as command intake for specific use cases, with clear acknowledgment and recovery boundaries, verified semantics, permissions, retention, and reconciliation.
3. **Degraded read-only mode** for staleness-tolerant endpoints: serve cached reads with clear freshness labels while rejecting state-changing commands.
4. **Failover to a new primary** when HA is deployed with fencing, defined RPO, and unknown-commit reconciliation.

Never equate "website still loads" with "business writes are safely persisted".

## 9. RPO/RTO: Replica Counts and Cache Hit Ratios Cannot Answer Them

| Metric | Question to Answer | Cannot Be Inferred From |
| --- | --- | --- |
| **RPO** (*Recovery Point Objective*) | At most how much acknowledged committed data may be lost under the assumed failure? | Replica count, cache hit rate, or backup file count |
| **RTO** (*Recovery Time Objective*) | How long until **essential business services** operate properly again? | Mere DB TCP up or Redis ping OK |
| **Backup retention** | Which historical points exist and for how long? | Short replication lag or cache TTL |
| **Restore confidence** | Can we decrypt, boot DB, replay WAL, verify schemas/roles, and run the API? | Backup job reporting "success", files existing, or online replicas |

Hypothetical examples:

- Replicas speed up failing away from a dead primary, yet can still drop recent commits under asynchronous replication.
- Nightly backups at 00:00 without WAL archiving fail a 5-minute RPO when failure hits at 23:50.
- PITR backups taking 8 hours to restore miss a 30-minute RTO even if data is accurate.
- Caches are fast, yet if primary and backups are gone, caches only serve a handful of old pages until TTLs expire; they **cannot** rebuild a complete database.

RPO/RTO targets must be **set per use case and failure class**, then proven through drills rather than applying one blanket number everywhere.

## 10. Reconciliation and Recovery Do Not Stop at One Database

Applications also send broker events, write payments to external services, or store files in object storage. Restoring PostgreSQL to T0 while brokers/ledgers remain at T1 puts components at **different points in time**:

```text
Source DB A (order + outbox) --- restored to T0
             |
             v
           Broker             --- already delivered event E before T1
             |
             v
Consumer DB B / payment ledger --- stays at T1
```

Essential steps:

- Reconcile **operation IDs, request IDs, event IDs**, and versions—not merely `COUNT(*)`.
- If restored outbox rows revert to `PENDING`, publishers may re-emit already-sent events; consumers need **idempotency markers** and transactional deduplication.
- If consumer inbox markers were also restored to before processing, external side effects like emails/charges may already have occurred despite missing markers; rely on provider idempotency and audited adjustment procedures.
- Never restore a lab copy and let workers fire real emails, charges, or messages to **production**. Isolate external dependencies before restoring.
- When restoring before a logic error drops valid post-target transactions, never scrape cache/replicas to blindly insert rows; follow an audited replay/compensation process grounded in durable evidence.

A transaction-consistent backup of **one database** does not automatically yield a cross-service consistent snapshot. Recovery runbooks must specify system boundaries and restart sequences.

## 11. Drills Distinguishing Caches, Replicas, and Backups

### Scenario A: Wiping the Entire Cache

1. In an **isolated test environment**, seed PostgreSQL and warm the cache for several keys.
2. Clear or restart the test cache per authorized procedure.
3. Hit read endpoints; verify cache misses query DB and repopulate cache.
4. Confirm DB state before/after is unchanged; measure cold-cache DB load and stampede limits.

**Expected:** the app may run slower, yet all business data remains intact. If losing Redis loses orders, the architecture treated critical data as cache or failed to identify another source of truth.

### Scenario B: Primary Fails While Replica Survives

1. Write test markers/operation IDs to the test primary; record **commit ACKs** externally.
2. Observe replication lag and read endpoint routing.
3. Fault the test primary; execute fenced failover to an eligible replica.
4. Open fresh Java connections and compare surviving markers against ACKed ones, measuring loss against RPO.
5. Verify read-your-writes, failed-tx handling, and new writes on the promoted leader.

**Expected:** the replica helps restore service, yet may lack recent async commits; this tests HA/durability, **not returning to before a bad `DELETE`**.

### Scenario C: Replicated Logic Error

1. Seed `orders`/`order_items` test data and record a valid backup point.
2. Commit more valid transactions, then run an accidental delete **strictly on test data**.
3. Observe the deletion reflected on primary and read replicas; cache may be stale or refreshed.
4. Restore a **separate lab DB** from backup and WAL, targeting just before the bad statement where supported.
5. Verify constraints/invariants and list valid post-target operation IDs needing reconciliation.

**Expected:** caches/replicas provide no rescue; proper backups plus PITR/reconciliation prove recoverability.

### Scenario D: Backup File Exists Yet App Fails to Run

1. Restore the backup into an isolated network with no production external access.
2. Check roles, extensions, encryption keys, JDBC secrets, migration versions, sequences, indexes, and permissions.
3. Run Java smoke tests reading data and writing to a **lab-only probe table**.
4. Measure RTO until critical APIs actually work; catalog blockers and update runbooks.

**Expected:** backups are more than checksum-valid files; they must boot the application with valid data and privileges.

## 12. Sample Recovery Runbook

| Phase | Actions | Exit Criteria |
| --- | --- | --- |
| **1. Detect** | Identify server failure, logic bug, credential leak, or lost backup; record timestamps and versions | Incident class and coordinator identified |
| **2. Contain** | Pause writers/workers as needed; revoke leaked credentials, stop ongoing bad deletes | Prevent further data damage |
| **3. Select source** | Verify backup + WAL, independence, retention, decryption keys, usability | Verified manifest and clear recovery target |
| **4. Isolated restore** | Stand up fresh DB, replay logs to target; keep external side effects disabled | DB restored transaction-consistently |
| **5. Verify data** | Schemas/roles/constraints, totals, order IDs, receipts/outbox, off-DB state | Invariants verified, divergences classified |
| **6. Verify app** | Java `DataSource`, pools, TLS, migrations, lab read/write tests | Critical APIs and transactions pass |
| **7. Reconcile** | Match operation/event IDs against providers and brokers; plan replays/compensations | Zero double-charges, no unauthorized drops |
| **8. Reopen & monitor** | Shift traffic, resume workers carefully; watch errors, RPO/RTO, outbox lag | Service healthy within thresholds |
| **9. Postmortem** | Document data saved/lost, recovery duration, root cause, action items | Evidence logged, owners assigned, next drill scheduled |

Never interrupt backup/WAL archiving channels haphazardly mid-incident; preserving recovery logs and pinpointing the exact target come first. Destructive actions or production promotions must follow approved permissions and runbooks.

## 13. Warning Signs a System Confuses Caches/Replicas With Backups

| Warning Sign | Why Dangerous | Question to Ask |
| --- | --- | --- |
| "Redis has AOF enabled, so no DB backup needed" | Redis holds only workload/eviction-shaped cache without source DB schemas/transactions | Can we restore the *entire* DB to yesterday? |
| "Three replicas are enough" | Committed mistakes replicate to every node | Is there an independent historical point prior to logic bugs? |
| "Slow replicas will rescue accidental `DELETE`s" | Lag provides no retention or stable target | What if detected 4 hours later? |
| "Backup files live on the primary's disk" | Shared hardware, ransomware, and deletion blast radius | If the machine or admin account is lost, do files survive? |
| "Nightly backups meet our 5-minute RPO" | Impossible without WAL/PITR or higher backup frequency | What is the actual newest recoverable commit point? |
| "Backup job says success" | Good files do not guarantee usable restores | When was the last full end-to-end restore drill? |
| "Health check returns 200 so recovery is done" | Permissions, data, or invariants may be missing | Do critical read/write APIs and reconciliation pass? |
| "We can repopulate the DB from cache" | Cache lacks keys, history, and may be stale | Can you prove completeness, consistent timestamp, and audit trail? |

## 14. Practice Exercises

### Exercise 1: Replicas Applying a Logic Error

Primary holds 1 million orders. An overly broad `DELETE FROM orders` commits and replicates fully. The system has three replicas and a cache with 10,000 recent orders. Can those recover all 1 million orders?

**Answer:** No. Replicas applied the delete; cache is incomplete, TTL-bounded, and lacks constraints and history. You need independent backups, plus PITR to just before the bad command, followed by reconciling valid transactions outside the target.

### Exercise 2: "Redis Has Persistence"

A Redis cache enables AOF and has a replica. The team proposes dropping PostgreSQL backups because "Redis persists to disk too." What refutes this?

**Answer:** Redis AOF/replication protects only data **Redis actually holds** per configuration; it does not guarantee PostgreSQL's full tables, relations, constraints, historical commits, and metadata. When Redis is a derived cache, it must never replace source backups.

### Exercise 3: Read-Only When Source Fails

The primary DB is unreachable, while cache still holds `order.status='PENDING'` from 10 minutes ago. A user clicks pay, and the API returns `PAID` after updating only the cache. Where is the design bug?

**Answer:** The command never committed at the authoritative business source. Writing to cache provides neither durability nor payment atomicity, risking false confirmations or duplicates. Choose fail-closed, a well-defined durable queue if business allows, or failover to a valid leader with idempotency and reconciliation.

### Exercise 4: Point-in-Time Backup Insufficient to Recover

A `pg_dump` file is valid, yet restoring into a new environment breaks the Java app due to missing DB roles, extensions, and decryption keys. Can the backup strategy be declared compliant?

**Answer:** Not yet. Restore must recover required dependencies and privileges, checking schemas, secrets/TLS, and real use cases; end-to-end restore drills prove operational recoverability.

### Exercise 5: RPO From Nightly Backups

A DB runs logical backups daily at 00:00 with no WAL archiving for PITR. At 23:55 data is accidentally deleted, while the RPO target is 10 minutes. Is RPO met?

**Answer:** No. The latest backup can miss nearly an entire day's transactions. Implement WAL/PITR or equivalent mechanisms meeting RPO, retention, and recovery tests; replica count does not stop propagated logic deletions.

### Exercise 6: Delayed Replicas

A team keeps a delayed replica lagging 2 hours and calls it a "backup". An accidental deletion is discovered 5 hours after occurring. What likely happened?

**Answer:** The delayed replica already replayed the bad command; a 2-hour window fails for detection after 5 hours. Even if data lingered, freezing/recovery workflows are needed; maintain independent historical backups, retention, and PITR per requirements.

### Exercise 7: Recovering Two Systems at Different Timestamps

Orders DB restores to T0, while Payment Service holds data up to T1. Several payment operations happened outside Orders DB. Can Redis records alone reconcile both sides?

**Answer:** No. Reconcile by operation/payment IDs against providers and ledgers, then replay/compensate with full audit trails. Caches do not carry consistent business snapshots and may lack records.

### Design-Pitfall Avoidance Checklist

- Has the **source of truth** for each data class been identified and separated from caches/read replicas?
- Can caches suffer TTL expiry, eviction, stale reads, or full wipes without losing authoritative business records?
- Are read replicas treated as HA/read capacity rather than unretained historical restore points without restore plans?
- Are backups stored **independently**, with versioning/retention, isolated delete privileges, encryption, and verified key access?
- For PostgreSQL, are logical/physical backups created consistently, with complete WAL archiving for required PITR?
- Have RPO/RTO for hardware failure, accidental deletes, ransomware, and failovers been documented and measured separately?
- Does Java enforce read-cache/transaction boundaries, never confirming commands via cache writes or protecting invariants with stale data?
- Do regular lab restore drills test schemas, roles, constraints, indexes, connectivity, secrets, read/write APIs, and off-DB data?
- Post-restore, do outboxes, inboxes, brokers, ledgers, and external effects have ID-based reconciliation workflows?
- Are backup freshness, WAL archive health, restore drill durations, key accessibility, and backup failures actively monitored?

**Conclusion:** **Caches and read replicas are not backups** because they exist to serve current state and throughput rather than preserve independent historical recovery points. A single logic bug, accidental deletion, or shared-privilege breach can corrupt every live serving copy. Reliable persistence requires **consistent backups, proper retention, WAL/PITR where needed, independent protection, regular restore drills, and business reconciliation**. Only when you prove you can rebuild the database and Java service with accurate data inside target RPO/RTO can you claim the system is genuinely recoverable.
