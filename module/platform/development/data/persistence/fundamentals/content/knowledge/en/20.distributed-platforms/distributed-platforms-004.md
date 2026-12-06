# Synchronous and Asynchronous Replication

An e-commerce system uses a PostgreSQL primary for writes and a standby for redundancy. A customer places an order, the API returns **"Success"**, and then the primary crashes. If the standby has not yet received the last change when it is promoted to become the new primary, the order may vanish from the active system. Conversely, forcing every transaction to wait for standby confirmation before returning can significantly change latency and write availability when a standby runs into trouble.

That is the central trade-off between **synchronous replication** and **asynchronous replication**: **when the system is allowed to acknowledge a write**, what state the replica has reached at that moment, and what happens when nodes or network links fail.

This lesson belongs to the **Distributed Foundations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners are designing persistence for Java applications—from schemas, queries, and indexes to transactions, isolation, concurrency control, durability, connection failures, backups, and performance tuning. Examples anchor on **PostgreSQL physical streaming replication, JDBC, and Spring**. The word "synchronous" in other database documentation may denote a different acknowledgment condition; always inspect the actual mechanism rather than assuming from mode names alone.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the relationships among **primary/leader, standby/replica, WAL, commit acknowledgment**, and recoverability.
- Accurately describe **asynchronous write** and **synchronous write** flows, including replica **receive/write, flush, and replay/apply** stages.
- Distinguish **primary commit durability**, **standby durability**, **standby read visibility**, and **post-failover durability**.
- Analyze the impact of replication lag on **read-your-writes**, **RPO**, and **RTO**.
- Understand PostgreSQL options: **synchronous_standby_names**, **synchronous_commit**, replication slots, and LSN metrics.
- Design Java read/write paths aligned with business requirements, featuring timeouts, fallbacks, idempotency, and observability.
- Identify risks such as promoting the wrong replica, split-brain, WAL bloat, replicating accidental deletes, and confusing replication with backups.

## 2. What Is Data Replication and What Goals Does It Serve?

**Replication** maintains one or more copies of data or change streams across different nodes. Common goals:

1. **Availability:** having a standby ready to take over when the primary cannot serve.
2. **Read offloading:** queries that tolerate lag can read from replicas.
3. **Fault isolation:** placing copies on separate machines, availability zones, or geographic regions.
4. **Maintainability:** upgrading, switching over, or testing certain scenarios without forcing long downtime for all applications.
5. **Recovery:** supporting certain recovery or replica-rebuilding strategies, though not replacing independent backups.

Basic primary–standby architecture:

~~~text
               +-----------------------+
Java writers ->| PRIMARY / LEADER      |
               | INSERT/UPDATE/DELETE  |
               | WAL, COMMIT           |
               +-----------+-----------+
                           |
                  Replication stream
                           |
              +------------+-------------+
              |                          |
              v                          v
      +---------------+          +---------------+
      | STANDBY A     |          | STANDBY B     |
      | receive/write |          | receive/write |
      | WAL & replay  |          | WAL & replay  |
      +---------------+          +---------------+
              |                          |
       reads per contract        failover candidate
~~~

**Primary–standby does not mean all copies are writable.** In standard PostgreSQL physical streaming replication, applications write to the primary; hot standbys can serve certain read queries if configured to allow them. Multi-primary architectures are a different problem requiring dedicated conflict resolution and write ordering.

## 3. Two Different Questions: "Committed" vs. "Has the Replica Caught Up?"

Suppose transaction T1 transitions an order status from **PENDING** to **PAID**.

~~~text
Time -->

Primary: UPDATE --> COMMIT --> returns 200 OK
                     |
Standby:       receive WAL ----> flush WAL ----> replay WAL
~~~

These milestones do not necessarily happen simultaneously:

- **COMMIT on primary:** the transaction has met local confirmation conditions and any configured replication conditions.
- **Standby receive/write:** the standby has received part of the WAL and may have written it to the OS buffer.
- **Standby flush:** the WAL has been synced to the standby's storage per system guarantees.
- **Standby replay/apply:** WAL changes are applied to a state observable by new read queries on the standby.

A replica that **has received WAL but not replayed it** can still return old state on reads. Conversely, a commit durable on the primary does not guarantee a durable copy elsewhere. These four events must be kept distinct in design and diagnostics.

## 4. Asynchronous Replication: Committing Without Waiting for Standbys

In **asynchronous** replication, the write path is typically acknowledged on the primary under local guarantees **without waiting for a standby to confirm it received/flushed/replayed that transaction**.

~~~text
Client               Primary                    Standby
  |                     |                          |
  |--- UPDATE --------->|                          |
  |--- COMMIT --------->|                          |
  |                     | WAL local flush          |
  |<-- success ---------|                          |
  |                     |--- send WAL ------------>|
  |                     |                          | write/flush
  |                     |                          | replay
~~~

The diagram assumes the primary uses proper local commit durability, such as PostgreSQL with **fsync** and standard local sync settings. Asynchronous replication **does not mean the primary intentionally skips local WAL**.

### Advantages

- `COMMIT` response time does not directly depend on round-trips to standbys in other regions.
- A temporarily disconnected standby does not stall new transactions on the primary waiting for that standby.
- Suitable for read replicas, read offloading, and many systems that can tolerate a data-loss window during primary replacement in severe incidents.

### Disadvantages

- Creates a **data-loss window** if the primary cannot recover and the system fails over to a replica missing acknowledged transactions.
- Queries on standbys can return stale data: **replication lag**.
- With multiple standbys, progress can vary among them; alternating reads can cause "reading backward in time."
- When a standby lags for long periods, retaining WAL for it can pressure disk capacity on the primary, depending on slot/archiving design.

**Note:** asynchronous does not mean data is *certainly* lost every time the primary crashes. If the standby already flushed/replayed the needed transactions, it can still hold all changes. The issue is that **there is no guarantee from the primary that the standby reached that point when `COMMIT` returned success**.

## 5. Synchronous Replication: Committing Based on Replica Feedback

In **synchronous** replication, the primary waits for a configured condition from one or more standbys before returning the `COMMIT` result.

~~~text
Client               Primary                      Standby
  |                     |                            |
  |--- UPDATE --------->| local WAL                  |
  |--- COMMIT --------->|--- send WAL -------------->|
  |                     |                            | write/flush or replay
  |                     |<-- ACK required level -----|
  |<-- COMMIT OK -------|                            |
~~~

The key question is **"synchronous to what level?"** A DBMS may allow waiting for:

- Standby to **write WAL to the OS cache**.
- Standby to **durably flush WAL**.
- Standby to **apply/replay** so appropriate read queries on the standby can observe the result.

These levels carry different costs and meanings. Synchronous does not automatically mean every standby has applied the data, nor that all copies across all regions match at the exact instant the client receives a response.

### Advantages

- Can reduce the loss window for **acknowledged** transactions in certain primary-failure scenarios when failing over to the standby that acknowledged them.
- Provides a clearer foundation for strict RPO policies when infrastructure, standby selection, and failover are designed appropriately.
- At the apply/replay wait level, can support reading changes from the standby immediately after commit under defined conditions.

### Disadvantages

- `COMMIT` latency incurs network transfer, WAL processing, and standby response overhead.
- When required standbys are unavailable, transactions may **hang waiting for confirmation**, impacting write availability.
- Network issues or cross-region latency can prolong transaction and resource lock durations.
- If operations allow downgrading sync requirements to keep serving writes, durability guarantees and loss windows must be re-evaluated.

**Synchronous replication does not automatically guarantee zero data loss.** A failover selecting an insufficiently up-to-date standby, simultaneous loss of a fault domain, or storage not performing true flushes can still defeat the goal.

## 6. Quick Comparison of Both Strategies

| Aspect | Asynchronous | Synchronous |
|---|---|---|
| Condition to return COMMIT | Does not wait for standby acknowledgment of that change | Waits for enough standbys to reach the configured acknowledgment level |
| Write latency | Not directly tied to standby latency | Can increase with network, WAL write/flush/replay time |
| When standby is slow/disconnected | Primary typically continues writing if resources allow | Commits may wait if not enough synchronous standbys remain |
| Risk on failover to under-replicated standby | Can lose acknowledged writes from primary | Reduced according to waited durability level and standby selection |
| Reading from standby right after commit | Does not see just-finished writes by default | Can only rely on **apply**-level waiting or specific fences |
| Typical fit | Read offloading, non-zero RPO systems, high-latency WAN | Critical writes, very low RPO within analyzed failure scopes |
| Operational cost | Must measure lag and handle freshness | Must manage sync standby set, timeouts, and exact failover |

The word **"fit"** in the table is not advice to enable synchronous mode for every critical workflow. Decisions depend on scale, failure probability, recovery capability, transaction types, SLOs, geography, and cost.

## 7. PostgreSQL: Physical Streaming Replication and WAL

PostgreSQL writes recovery records to the **Write-Ahead Log (WAL)**. With physical streaming replication, a standby receives the WAL stream from the primary, stores it, and replays it to construct the matching physical state.

~~~text
PostgreSQL primary
  SQL transaction
        |
      WAL records
        |
  WAL sender (walsender) ----------------+
                                        |
                                        v
                                 Standby WAL receiver
                                        |
                                 receive / write / flush WAL
                                        |
                                 Startup/replay process
                                        |
                                 data pages on standby
~~~

In this model:

- The primary is where application updates arrive.
- The standby requires replication connection settings, proper privileges, and an initial state bootstrap (usually from an appropriate base backup).
- The WAL stream is ordered by LSN, yet **sent**, **written**, **flushed**, and **replayed** are distinct progress milestones.
- A hot standby can serve `SELECT` when properly configured; `SELECT` is also affected by snapshots, recovery conflicts, and replay progress.
- Local crash recovery, physical replication, and PITR all use WAL in different ways; their goals are not identical.

This is a conceptual model; operating a production cluster also requires managing PostgreSQL versions, backups, connection security, firewalls, replication roles, slots, archives, monitoring, and role-transition procedures.

## 8. PostgreSQL `synchronous_commit`: What Exactly Is It Waiting For?

PostgreSQL has the **synchronous_commit** parameter. Its replication-related meaning depends on both **synchronous_standby_names** and eligible standby availability.

| Value | General meaning for standard transaction commits |
|---|---|
| **off** | May return success before commit WAL is flushed locally; a crash can lose some recently acknowledged commits |
| **local** | Waits for commit WAL to flush locally; **does not wait for synchronous standbys** |
| **remote_write** | When synchronous standbys are configured, waits for standby confirmation that WAL was written to the OS, **not necessarily durably flushed on standby** |
| **on** | Waits for local WAL flush; when synchronous standbys are configured, also waits for standby WAL **flush** per sync rules |
| **remote_apply** | When synchronous standbys are configured, waits for confirmation that WAL was **replayed/applied** on eligible standbys, in addition to prior conditions |

When the primary configuration specifies no required synchronous standbys, standby-related modes do not create a "wait for replica" mechanism by name alone. **synchronous_standby_names** is what establishes standby confirmation requirements.

### 8.1. Which Standby Does `synchronous_standby_names` Select?

Illustrative primary configuration example:

~~~conf
# Illustrative example, not a complete production config.
wal_level = replica
max_wal_senders = 10

# Prefer standby_a; may select standby_b when appropriate.
synchronous_standby_names = 'FIRST 1 (standby_a, standby_b)'
synchronous_commit = on
~~~

Meaning: the primary picks **one synchronous standby** by priority order in the list, and at level **on** waits for WAL flush on the chosen standby before reporting commit success.

Names like **standby_a/standby_b** are the **application_name** declared by standbys in their replication connection, not DNS names inferred from hostnames. Quorum syntax is also supported, for example:

~~~conf
# Require confirmation from any two standbys in the list.
synchronous_standby_names = 'ANY 2 (standby_a, standby_b, standby_c)'
~~~

**FIRST** and **ANY** address different confirmation rules: prioritizing specific standbys in order versus waiting for a count quorum. Selecting two standbys does not automatically turn the system into a consensus database or automatically resolve all split-brain branches.

### 8.2. What Happens If Required Standbys Disappear?

If the primary stays up while too few synchronous standbys remain, transactions can **wait indefinitely from the application's perspective unless timeouts/cancellations or configuration changes intervene**.

You must design:

1. Application/transaction timeouts and how errors are surfaced to callers.
2. Operational procedures when sync standbys are unavailable: repair cluster, swap standbys, adjust quorum, or accept controlled durability degradation.
3. Mechanisms to handle a timed-out `COMMIT` that **may have completed** on the server; do not blindly retry non-idempotent operations.
4. Metrics tracking commit latency, standby sync states, and wait events.

Lowering sync requirements to keep accepting writes alters RPO. This must be a **policy decision**, not an unlogged automatic reaction.

## 9. Receive, Write, Flush, Replay, and Reading Data

Suppose transaction T1 has its commit WAL record at hypothetical LSN **F**. The milestones are:

~~~text
Primary flush_lsn >= F
        |
        v
Standby received / written_lsn >= F
        |
        v
Standby flush_lsn >= F
        |
        v
Standby replay_lsn >= F
        |
        v
A new query with an appropriate snapshot can see T1 on standby
~~~

Values in the diagram denote **progress positions**, not steps happening at uniform intervals. The DBMS may batch multiple WAL records and process them together.

In PostgreSQL:

- **remote_write** does not guarantee durable WAL on the standby if the standby OS crashes before flushing.
- **on** with an active synchronous standby requires standby flush, yet **does not wait for replay by default**; right after commit, a standby query can still read the old version.
- **remote_apply** waits for the selected standby to replay up to the commit; a new query on that standby can generally observe the change, though an already-opened read snapshot can still look stale.
- If a cache or query projection exists outside PostgreSQL, standby replay does not prove the cache was invalidated.

Thus **synchronous replication** and **read-your-writes across all read paths** are related yet distinct requirements.

## 10. Read-After-Write: How Replication Lag Affects Java Applications

Suppose an address-update API works like this:

~~~text
PUT /profiles/501
   -> write primary
   -> COMMIT
   -> return 200 OK

GET /profiles/501
   -> routing chooses standby
   -> standby has not replayed change yet
   -> returns old address
~~~

This is a **read-your-writes (RYW)** violation if the API promised "reading immediately after saving sees the update." Asynchronous replication permits this; synchronous replication at the **flush** level does not eliminate the pre-replay window either.

Three common solutions:

1. **Read primary after write** using a new request or transaction with a fresh snapshot. Usually the easiest to verify.
2. **Read replica with version/watermark:** return data only if the replica has reached the request's minimum freshness mark.
3. **Wait up to a deadline, then fall back to primary** if the replica has not caught up; never block an HTTP request forever.

A time window like "read from primary for 3 seconds after writing" can be pragmatic, yet **does not prove the replica caught up** once 3 seconds elapse. For strict guarantees, use a version/LSN fence or a primary-only read policy for sensitive actions.

## 11. PostgreSQL: Checking WAL Position with LSN

**LSN (Log Sequence Number)** denotes a position in the WAL stream. It lets you compare progress across components sharing **the same compatible WAL history**.

After a write transaction **successfully commits**, the application can obtain a conservative WAL position on the primary:

~~~sql
-- Run on primary AFTER successful COMMIT:
SELECT pg_current_wal_flush_lsn();
~~~

Because the position is queried **after COMMIT**, it covers at least the WAL needed for the just-acknowledged transaction under proper local flush settings; it may also include WAL from other transactions. Thus it acts as a **conservative fence**, not an individual transaction ID.

On a physical standby:

~~~sql
SELECT pg_is_in_recovery();
SELECT pg_last_wal_receive_lsn();
SELECT pg_last_wal_replay_lsn();
~~~

You can check whether the standby has replayed past position F:

~~~sql
-- ? represents a bind parameter supplied by the application.
SELECT COALESCE(
    pg_last_wal_replay_lsn() >= CAST(? AS pg_lsn),
    FALSE
);
~~~

Only when **replay_lsn >= F** and a new `SELECT` executes with a fresh snapshot does the standby read path have a basis to observe commits up to F. If a connection holds an older snapshot from a `REPEATABLE READ` transaction, advancing the LSN does not update that snapshot.

Limitations:

- LSNs from **two clusters without a shared compatible history/timeline** cannot be arbitrarily compared. After failover, validate source and token generation.
- Confirming a standby replayed WAL **does not mean caches, Elasticsearch indexes, or other projections are updated**.
- LSNs can fence reads for a transaction known to have succeeded, **not resolve cases where the application does not know whether the commit occurred**.
- Standbys using **logical replication** or other DBMSs may need corresponding offsets/versions; physical replay LSN cannot be applied verbatim.

## 12. Spring/JDBC: Choosing Read Sources by Consistency Policy

A pragmatic Java design expresses **freshness requirements** in the API/application service rather than assuming every `SELECT` can go to a replica.

Example assuming table **customer_profiles(tenant_id, customer_id, display_name, version)**, where `version` increments on every meaningful update:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ProfileReadRepository {
    private final DataSource primary;
    private final DataSource replica;

    public ProfileReadRepository(DataSource primary, DataSource replica) {
        this.primary = primary;
        this.replica = replica;
    }

    public record Profile(long id, String name, long version) {}

    public Profile readEventually(long tenantId, long customerId)
            throws SQLException {
        return read(replica, tenantId, customerId);
    }

    public Profile readAtLeastVersion(
            long tenantId, long customerId, long minimumVersion
    ) throws SQLException {
        Profile candidate = read(replica, tenantId, customerId);
        if (candidate != null && candidate.version() >= minimumVersion) {
            return candidate;
        }

        // Replica not fresh enough or missing record: read primary.
        Profile source = read(primary, tenantId, customerId);
        if (source == null || source.version() < minimumVersion) {
            throw new IllegalStateException(
                    "Primary does not satisfy required version");
        }
        return source;
    }

    private static Profile read(
            DataSource source, long tenantId, long customerId
    ) throws SQLException {
        String sql = """
            SELECT display_name, version
            FROM customer_profiles
            WHERE tenant_id = ? AND customer_id = ?
            """;
        try (Connection connection = source.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setLong(1, tenantId);
            statement.setLong(2, customerId);
            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return null;
                }
                return new Profile(
                        customerId, rs.getString(1), rs.getLong(2));
            }
        }
    }
}
~~~

This example intentionally focuses on **DataSource routing** and a **version gate**, not a complete security model. Before calling it, the service must resolve `tenantId` from an authenticated identity, verify profile access permissions, and handle **null/missing** results per API contract.

Points to remember:

- **readEventually** may observe stale data.
- **readAtLeastVersion** never returns a version below what was requested; it falls back to primary with a fresh `SELECT`.
- This mechanism only guarantees minimum freshness **for a single record with a monotonically increasing version**. It does not create a consistent multi-table snapshot or handle hard deletes without tombstones.
- If the primary just failed over, a new source, version reset, or stale cache could invalidate comparisons; use **epoch/generation**, routing policies, and reconciliation.
- If the replica is unreachable, the snippet throws **SQLException** rather than falling back; production code can add bounded fallback branches, metrics, and circuit breakers.

### 12.1. Spring `@Transactional(readOnly=true)` Does Not Guarantee Freshness

In Spring, a method:

~~~java
@Transactional(readOnly = true)
public Profile load(long tenantId, long customerId) {
    return repository.readEventually(tenantId, customerId);
}
~~~

only describes transaction attributes per Spring mechanics; **readOnly does not imply reading from a replica by default**, much less guarantee that the replica replayed the latest version. Routing must be explicitly configured, and a transaction with an already-bound connection cannot switch `DataSource` mid-flight. With JPA, an existing persistence context can also return stale managed entities.

Place transaction boundaries in the application service and decide whether RYW is needed before selecting the read path.

## 13. Post-Failover Durability and Defining RPO

**RPO (Recovery Point Objective)** is the maximum data loss the business targets accepting after an incident; **RTO (Recovery Time Objective)** is the target time to restore service.

Compare two scenarios:

~~~text
ASYNC
  T1 COMMIT OK on primary
  standby only replayed before T1
  primary lost completely
  failover selects standby
  --> T1 may not exist on the new primary

SYNC flush to eligible standby
  T1 COMMIT OK
  chosen standby flushed T1's WAL
  primary lost
  failover picks the exact standby holding that WAL
  --> basis exists to recover T1 when replay completes properly
~~~

In the second example, the phrase **"basis exists"** is crucial: simultaneous loss of primary and standby, storage corruption, promoting the wrong node, or behaviors breaking sync assumptions can change the outcome.

### 13.1. RPO = 0 Is Tied to a Failure Model

Never write "sync is enabled so RPO = 0 in all cases." Define:

- RPO = 0 against **which failure**: losing one server, one availability zone, one region, or human error?
- Which transactions count as **acknowledged**, and at what wait level?
- During failover, does the new primary **hold the exact acknowledged WAL**?
- Are there operational conditions that downgrade sync mode to continue accepting writes?
- Do hardware, backups, and storage across zones share a common failure domain?

RPO and RTO must be verified via recovery drills, not assumed from a single configuration flag.

### 13.2. Replica Lag Does Not Directly Equal Absolute Data Loss

A standby lagging by a few seconds may trail by a large or small WAL volume depending on write rate. If no new transactions arrive, a metric measuring "time since last replay" can climb even when the standby is caught up. To assess the data-loss window, inspect **WAL positions, flush/replay status, and acknowledged commits**, not just a lag clock.

## 14. Failover, Fencing, and Split-Brain Risk

**Failover** is the process of transferring serving ownership from the old primary to another node during an incident. Replication only supplies copies; safe role transitions also require **write-authority coordination**.

Dangerous diagram:

~~~text
    Network partitioned

Primary A (old)          Standby B promoted
  still accepts writes     also accepts writes
         \                 /
          \               /
           two independent writers
                |
           SPLIT-BRAIN
~~~

If both A and B believe they are primary, transactions can diverge onto two WAL histories. Simply having synchronous replication enabled prior to the incident does not eliminate this scenario.

Key operational requirements:

1. **Fencing:** block the old primary from continuing to accept writes once the new primary is recognized (e.g., via failover orchestration, connection termination, infrastructure controls, or proper access restrictions).
2. **Proper leader election/quorum and leases:** only one node holds write authority per the system model.
3. **Picking a sufficiently fresh standby:** prioritize WAL position/committed state, not merely the machine replying fastest to ping.
4. **Consistent routing switchover:** applications/pools/proxies must learn the new primary and stop sending writes to the old node.
5. **Controlled rejoin:** the old primary cannot arbitrarily rejoin the cluster with diverged data; it may require rebuilding/re-syncing or DBMS-supported recovery.

In PostgreSQL, using a dedicated HA orchestration component is typically necessary for safe automated failover. Exact steps depend on topology; never write an ad-hoc "ping failed so promote" script for production.

## 15. Replication Does Not Equal Backup

If a developer mistakenly executes:

~~~sql
DELETE FROM orders WHERE created_at < DATE '2026-01-01';
~~~

the SQL-valid change will replicate to standbys. **Both synchronous and asynchronous replication can replicate human errors.**

| Capability | Replication | Backup/PITR |
|---|---|---|
| Keeping a near-current node ready for role transition | Primary purpose | Not necessarily |
| Offloading reads | Possible with suitable standbys | No |
| Recovering after a replicated accidental delete | Usually does not solve automatically | Requires backup/PITR or business recovery workflow |
| Recovering after total cluster loss | Only if an off-domain copy remains | Independent off-domain backups are a critical defense |
| Retaining historical selectable points in time | Not guaranteed automatically | Base backups + matching WAL archives can support PITR |

In PostgreSQL, **WAL archiving**, **base backups**, restore drills, and off-domain retention policies must be managed independently of healthy live standbys.

## 16. Physical Replication and Logical Replication Are Not the Same

In the PostgreSQL ecosystem:

- **Physical streaming replication** transmits and replays physical WAL records to maintain a matching copy of the cluster. It suits specific standby/failover models.
- **Logical replication** streams logical table/publication changes to subscribers, supporting selective datasets and integration architectures. It has its own slot mechanics, apply ordering, schema/DDL rules, and constraints.

Never assume:

1. A logical subscriber contains all physical data and WAL state needed to **promote like a physical standby**.
2. Setting **synchronous_commit=remote_apply** on the primary turns an arbitrary logical subscriber into a synchronous replica behaving identically to a physical standby in every configuration.
3. Physical replay LSN on a standby can be used verbatim as a watermark for Kafka, a search index, or another database.
4. Schema-changing DDL is automatically propagated by logical replication just like row data.

When changing schemas, upgrading, or integrating multiple systems, verify the specific replication mechanics before promising consistency.

## 17. Handling Timeouts and Uncertain COMMIT Outcomes in Java

Consider Java sending `COMMIT`:

~~~text
Case A:
  Client sends COMMIT -> primary has not finished -> connection fails

Case B:
  Client sends COMMIT -> primary/standby meet ack condition
  -> primary committed -> response to client lost
~~~

The same client-side **SQLException/timeout** can represent either A or B. This holds for both synchronous and asynchronous modes. **Replication mode does not tell the application whether a commit failed when the response is lost.**

For non-idempotent actions like order creation or balance deduction:

1. The client maintains a stable **request_id** across all attempts.
2. The database enforces **UNIQUE (tenant_id, request_id)** or a matching business key.
3. Affected data and the request receipt record commit **within a single transaction**.
4. After a timeout, the service reconciles status by request ID against an **authoritative and sufficiently fresh source**, never blindly resending with a new ID.
5. If indeterminate due to failover/replica lag, return an appropriate state such as **UNKNOWN/PENDING** or re-check in a controlled manner; do not report a definitive rollback.

Minimal JDBC transaction example:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderWriter {
    private final DataSource primary;

    public OrderWriter(DataSource primary) {
        this.primary = primary;
    }

    public void create(long tenantId, String requestId, long productId)
            throws SQLException {
        try (Connection connection = primary.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement st = connection.prepareStatement(
                        """
                        INSERT INTO orders(tenant_id, request_id, product_id)
                        VALUES (?, ?, ?)
                        """)) {
                    st.setLong(1, tenantId);
                    st.setString(2, requestId);
                    st.setLong(3, productId);
                    st.executeUpdate();
                }
                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

Assumes **orders** exists with a suitable unique constraint on **(tenant_id, request_id)**. The snippet only demonstrates transactions and connecting to the **primary**; duplicate-request reconciliation, payload validation, returning previous results, and API-level idempotency management must still be built. A unique violation does not automatically mean the prior attempt succeeded with the same payload; read back and verify.

If the primary changes due to failover, **DataSource, DNS/proxy, pools, and connection policies** must refresh compatibly. Old connections to a demoted node may fail or reject writes.

## 18. Observing Replication and WAL on PostgreSQL

On the primary, inspect connected standby progress:

~~~sql
SELECT application_name,
       client_addr,
       state,
       sync_state,
       sync_priority,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn,
       write_lag,
       flush_lag,
       replay_lag
FROM pg_stat_replication;
~~~

Key columns:

| Field | General meaning |
|---|---|
| **state** | Replication connection status |
| **sync_state** | Synchronous participation status: e.g., `sync`, `quorum`, `potential`, `async` depending on configuration |
| **sent_lsn** | How far the primary has sent WAL |
| **write_lsn** | How far the standby reports writing WAL |
| **flush_lsn** | How far the standby reports flushing WAL |
| **replay_lsn** | How far the standby reports replaying WAL |
| **write_lag / flush_lag / replay_lag** | Lag statistics tied to acknowledgment milestones; not an exact prediction clock for every transaction |

On the primary, check WAL byte difference relative to reported replay position:

~~~sql
SELECT application_name,
       pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)
           AS replay_bytes_behind
FROM pg_stat_replication;
~~~

The calculated value is **a byte distance in the WAL stream**, not directly seconds or transactions lost upon failover. WAL contains many record types beyond row changes of a single table. When a standby disconnects, it may disappear from **pg_stat_replication**; do not treat "no rows" as "caught up."

On a physical standby:

~~~sql
SELECT pg_is_in_recovery() AS standby_mode,
       pg_last_wal_receive_lsn() AS receive_lsn,
       pg_last_wal_replay_lsn() AS replay_lsn,
       pg_last_xact_replay_timestamp() AS last_commit_replay_time;
~~~

Note that **pg_last_xact_replay_timestamp()** stays static when no new transactions occur; an increasing delta from current wall-clock time **does not prove the replica is lagging**.

### 18.1. Application-Layer Metrics

Also measure:

- **Commit latency p50/p95/p99**, transaction timeouts, and wait reasons.
- **Primary read fallback** count when replicas are insufficiently fresh.
- **LSN lag**, available standby count, sync/quorum state.
- **Read-your-writes violation** rate, stale cache hits, fence-blocked requests.
- **Failover duration**, routing/connection errors, and indeterminate commit outcomes.
- **WAL generation rate**, WAL retained by slots/archives, and I/O pressure.

Never log raw replication passwords, connection tokens, or sensitive payloads merely to diagnose lag.

## 19. Replication Slots, WAL Retention, and Disk Exhaustion Risk

A standby can disconnect while the primary keeps generating WAL. If needed WAL segments are removed or recycled before the standby catches up, the standby may be unable to resume streaming from its old position.

In PostgreSQL, a **replication slot** retains WAL and related resources for a consumer. It reduces the risk of losing needed WAL, yet can cause WAL to **accumulate heavily** if a consumer stops processing.

Diagnostic example:

~~~sql
SELECT slot_name,
       slot_type,
       active,
       restart_lsn,
       confirmed_flush_lsn
FROM pg_replication_slots;
~~~

**confirmed_flush_lsn** pertains specifically to certain logical slots and can be NULL on physical slots; do not assume every column applies identically to both types.

Operational points:

- **max_slot_wal_keep_size** can bound WAL retained per slot under specific conditions, though if needed WAL is gone, the consumer may require reinitialization.
- **wal_keep_size** is not a hard cap on the entire WAL directory and does not replace archive/slot management.
- **Archive failures**, **checkpoints**, replication slots, and write load all affect WAL storage usage.
- Never manually delete files inside **pg_wal** to free space. Investigate the root cause and use supported administrative procedures.

The existence of a slot does not guarantee the standby has replayed new transactions; it primarily helps preserve WAL needed to catch up.

## 20. Performance and Availability Trade-offs on Unstable Networks

Suppose the primary is in region A and a synchronous standby is in region B. Each commit may wait for cross-region transit and the standby's flush/replay status. Latency increases due to:

1. Network distance and round-trip time.
2. Standby lacking CPU, I/O, or replaying/recovering slowly.
3. Slow WAL flushes or storage synchronization.
4. High counts of tiny committed transactions, or batching poorly aligned with current load.
5. Sync standby shifts when a node loses connectivity.

Commonly considered strategies:

- **Synchronous standby in a nearby fault domain** to lower commit latency, paired with **asynchronous standby in a distant region** for geographic redundancy. However, if both the primary and sync standby fail in a regional incident, cross-region RPO targets may not hold.
- **Multi-standby quorum** to raise confirmation resilience when one node fails, trading off synced node count and topology.
- **Truly sensitive transactions** can use stronger sync settings where the DBMS supports per-transaction policies, ensuring the setting applies at the right transaction boundary and understanding altered commit rules.
- **Reduce transaction counts, batch valid use cases**, shorten transactions, and avoid external work while holding a transaction open.
- **Set timeouts/backpressure** and pre-approved degradation policies; prevent applications from retrying commits endlessly and overwhelming the cluster.

Write latency and durability are not the only trade-off axis. Reading from standbys can save primary load, yet **freshness, cache invalidation, snapshots, and retries** still need separate contracts.

## 21. Security and Governance of Replication Clusters

Replication streams data that can contain sensitive content. Key principles:

- **Replication connections:** enforce authentication, least-privilege accounts, network allowlists, and TLS as required; verify server identity rather than using unauthenticated encryption.
- **Secret management:** never commit passwords in config examples, logs, or repositories. Use secret managers and credential rotation.
- **Least privilege:** application accounts rarely need permissions to alter replication settings, promote standbys, or manage slots.
- **Data on standbys:** encrypt storage/backups, restrict access, and sanitize decommissioned replicas.
- **Failover governance:** control who has authority to promote and how old primaries are fenced; protect admin endpoints against split-brain from misoperation.
- **Auditing:** record role switches, `synchronous_standby_names` edits, or sync-level downgrades because these affect data commitments.

If the application uses read replicas to serve tenants, every read path must still enforce authorization checks and tenant boundaries; data copies are not an access-control mechanism.

## 22. Testing Before Claiming SLA Compliance

Do not stop at checking "the standby is running." Include scenarios for:

1. **Normal async:** write on primary, measure standby receive/flush/replay timing. Verify replicas can observe data later.
2. **Async primary loss:** at various WAL points, test failover in staging; reconcile API-acknowledged transactions.
3. **Sync flush:** verify the primary confirms `COMMIT` only when synchronous standby conditions are truly met, not mistaken for local-only.
4. **Sync `remote_apply`:** verify fresh `SELECT` on the selected standby sees the committed change post-ACK; test impact of old snapshots.
5. **Required standby loss:** measure `COMMIT` wait times, timeouts, API responses, and standby/quorum operational procedures.
6. **Network partition:** verify fencing prevents two primaries from accepting writes concurrently.
7. **Failover routing:** after promotion, pools/drivers/routers do not retain write connections to the wrong node; in-flight requests handle errors properly.
8. **Lost commit response:** client retries with the same request ID without creating duplicate business effects.
9. **Read-after-write:** `GET` with `minVersion`/fence does not serve stale data from standby/cache; primary fallback works.
10. **WAL retention:** when a standby stalls or stops, detect slot WAL retention and verify disk alerts.
11. **Backup recovery:** practice restore/PITR after replicated accidental deletes; do not test failover alone.
12. **Security:** replication authentication, admin permissions, and logs do not leak secrets.

Every test must track **acknowledged transactions** and compare against data on the new primary, rather than checking only HTTP statuses or a single row's presence. Record topology, config, acknowledgment timestamps, and LSNs for reproducibility.

## 23. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Async means data on the primary is not durable." | Primary still enforces local WAL/commit durability; the risk is a lagging standby during failover |
| "Sync means every replica has data ready for SELECT." | Distinguish `remote_write`, `flush`, and `remote_apply`; only a subset of standbys may be waited on |
| "`synchronous_commit=on` always waits for standbys." | Requires `synchronous_standby_names` and an eligible standby; otherwise `on` waits for local WAL flush |
| "`remote_write` equals durable flush on standby." | Writes may sit only in the standby OS cache and be lost on OS crash |
| "Once a standby receives WAL, data is readable." | WAL must be replayed; open read transactions may also hold old snapshots |
| "One sync standby guarantees RPO=0 in all failures." | Depends on failure model, promoting the right node, fencing, and storage hardware |
| "Sync never hurts availability." | Without enough required standbys, commits can stall or time out |
| "A replica with WAL is a backup." | Accidental deletes/writes replicate too; backups and PITR remain essential |
| "LSNs from any two clusters are comparable." | Only compare within a compatible WAL history/timeline |
| "No rows in `pg_stat_replication` means the standby caught up." | The standby may be disconnected and absent from the view |
| "Replication slots are free with no downsides." | Slots retain WAL and can fill disks if consumers stall |
| "Commit timeout guarantees transaction rollback." | Server may have committed while the response dropped; use idempotency/reconciliation |
| "Failover is just promoting any surviving machine." | Must pick a sufficiently caught-up copy, fence the old primary, and update routing |
| "Reading a replica after 1 second guarantees RYW." | Lag is not bounded by a fixed delay; use fences or primary fallback |

## 24. Self-Check Exercises

### Exercise 1. Identify Async

T1 `COMMIT` on the primary returns success as soon as WAL flushes locally. A standby in another region receives WAL 200 ms later. Is this synchronous or asynchronous? What if the primary fails permanently right before the standby receives the WAL?

**Hint:** It is **asynchronous** relative to the standby because the primary did not wait for standby acknowledgment. If failing over to the standby without T1's commit and the primary cannot recover, T1 may not exist on the new primary.

### Exercise 2. Flush Differs from Replay

The primary uses PostgreSQL `synchronous_commit=on` with a synchronous standby. `COMMIT` is acknowledged, yet a fresh query on the standby briefly sees the old value. Is this contradictory?

**Hint:** No. Level **on** with a sync standby waits for standby **WAL flush**, not **replay** by default. Use **remote_apply**, a fence, or a primary read to guarantee immediate visibility.

### Exercise 3. Choosing FIRST vs. ANY

One config uses `FIRST 1` with two standbys; another uses `ANY 2` with three standbys. What confirmation rules do they enforce?

**Hint:** `FIRST 1` prioritizes selecting one eligible standby in list order. `ANY 2` requires **any two** standbys from the list to confirm. Both still pair with `synchronous_commit` to specify waiting for write/flush/apply.

### Exercise 4. No Sync Standbys

A PostgreSQL primary sets `synchronous_commit=on`, while `synchronous_standby_names` is empty. Must transactions wait for replica WAL flush?

**Hint:** No. In this setup **on** waits for local WAL flush without requiring standby acknowledgment.

### Exercise 5. RPO and Availability

A system must not lose acknowledged transactions when one server fails, yet must keep accepting writes when one standby undergoes maintenance. What design decisions are needed?

**Hint:** Define the failure model and eligible quorum/standby set, ensure failover picks the right node, establish standby replacement policies, timeouts/backpressure, and decide whether sync-level downgrade is acceptable. Flipping one flag cannot guarantee both RPO and availability.

### Exercise 6. Replica Received but Not Replayed

A standby has `receive_lsn` above fence F, while `replay_lsn` is below F. Does a `GET` from this standby satisfy read-your-writes up to F?

**Hint:** Not yet. Wait for the standby to replay past F and use an appropriate read snapshot, or fall back to primary.

### Exercise 7. Old Primary Returns

After standby B is promoted, old primary A unexpectedly regains network connectivity and keeps accepting writes. What is the consequence?

**Hint:** Split-brain risk and diverged data. Fence A, ensure only one leader accepts writes, adjust routing, and reintroduce A via a safe re-synchronization process.

### Exercise 8. WAL Filling Disk

An async standby stays disconnected for three days; the primary uses a replication slot retaining WAL. The `pg_wal` directory grows huge. Should WAL segments be deleted manually?

**Hint:** No. Inspect slots, WAL retention, archiving, disk space, and standby recovery strategy; manual deletion can break replication/recovery.

### Exercise 9. Does Sync Replace Backup?

A `DELETE` missing a `WHERE` clause committed and replicated to all standbys. Can you switch to a standby to recover the data?

**Hint:** Usually no, because the delete replicated too. You need backups/PITR or separate business recovery procedures.

### Exercise 10. Uncertain Commit Outcome

A Java client sends `COMMIT` and receives an `SQLException` due to network drop. Should the first retry use a new ID or keep the old ID?

**Hint:** **Keep the old request ID**, reconcile status on an authoritative source, and enforce unique constraints/idempotency. A lost response does not prove rollback.

## 25. Replication Design Checklist for the Persistence Layer

Before deploying primary/replica in a Java system:

1. **Goal:** is replication for HA, read scaling, RPO, or a combination? Which use cases need RYW?
2. **Failure model:** must it survive losing one node, one AZ, or an entire region? Are there off-domain backups?
3. **Commit contract:** async or sync; does sync wait for write, flush, or apply; how many standbys suffice?
4. **Primary durability:** do local `fsync`/`synchronous_commit` and storage hardware provide proper guarantees?
5. **Topology:** who accepts writes, who can promote, priority vs. quorum rules?
6. **Failover:** are fencing, fresh-standby selection, safe rejoin, and routing updates in place?
7. **Read policy:** which queries read replicas; how is stale data detected; are version/LSN fences and primary fallback present?
8. **Transactions:** do business steps commit to one source; how are ambiguous commit outcomes reconciled?
9. **Idempotency:** can retries after connection/failover errors create duplicate orders, points, or payments?
10. **WAL retention:** are slots, archives, checkpoints, and disk usage alerted before filling up?
11. **Metrics:** are send/write/flush/replay LSNs, sync state, commit latency, and failover duration observed?
12. **Security:** are replication accounts, TLS, secrets, admin rights, and standby data protected?
13. **Backups:** are base backups/WAL archives and restore/PITR drills run independently of replicas?
14. **Testing:** have primary loss, standby loss, network partitions, lag, and commit response loss been drilled?

## 26. Summary

**Asynchronous replication** prioritizes confirming writes on the primary without waiting for standbys, trading off a lag window on replicas and the risk of losing acknowledged commits when failing over to a copy missing WAL. **Synchronous replication** makes commits wait for sufficient standby feedback at the selected acknowledgment level, reducing data-loss risk within the designed failure scope while potentially increasing latency and lowering write availability if enough standbys disappear.

For PostgreSQL, keep **local commit, remote_write, remote flush, and remote_apply** distinct; track progress via **LSNs** and do not confuse a standby receiving WAL with replaying it. When building Java persistence, define read-your-writes contracts, route fresh reads to the primary or use fences/fallbacks, and maintain idempotency for uncertain commit outcomes. Ultimately, replication must work alongside **fencing, failover, backup/PITR, security, metrics, and failure testing**. Having copies is a useful prerequisite; **having a verified consistency and recovery strategy** is the real operational goal.
