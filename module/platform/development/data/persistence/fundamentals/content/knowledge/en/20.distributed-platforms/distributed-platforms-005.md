# Replica Lag and Its Impact on the Read Path

A Java API has just confirmed an order with a successful transaction on the PostgreSQL primary. Immediately afterward, the UI calls the API to fetch the order status, yet the result is `PENDING` instead of `CONFIRMED`. The user thinks the transaction was rolled back, whereas the source database still stores `CONFIRMED`. What happened?

A common cause is that **the read path was routed to a read replica lagging behind the primary**. The copy may not yet have received, durably written, or applied the just-committed transaction. Thus, the primary confirming a commit and a `SELECT` on a replica observing that commit **are two distinct events**.

This lesson belongs to the **Distributed Foundations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners combine knowledge of Java persistence, transactions, isolation, connections, durability, failures, and query optimization to design read paths with appropriate consistency guarantees while using replicas for their proper purpose.

> **Core message:** replicas offload work and can increase read serving capacity, but they do not automatically make every query see the latest data. Every read path must have a contract specifying **required freshness**, **appropriate read source**, and **how to handle a lagging replica**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish primary, replica, asynchronous replication, and synchronous replication.
- Explain log receive, write/flush, and replay lag, as well as when a transaction becomes visible to `SELECT` results.
- Analyze stale reads, read-your-writes, monotonic reads, and impacts on post-write reads.
- Define consistency requirements per use case rather than sending every `SELECT` to a replica.
- Understand the meaning and limits of PostgreSQL metrics such as `pg_stat_replication`, replay LSN, and transaction replay timestamps.
- Design primary/replica routing in Java/Spring without mistaking the `readOnly` annotation for a database selection directive.
- Propose ways to guarantee read-after-write: reading primary, session affinity, watermarks/LSNs, and timeout fallbacks.
- Identify failover risks, missing data on promoted replicas, stale transaction snapshots, and replica query conflicts.
- Test replication lag scenarios, observe metrics, define SLOs, and establish appropriate operational policies.

## 2. Primary and Read Replicas Have Different Responsibilities

In a replicated database system:

- **Primary (leader/writer):** where the application is permitted to perform authoritative writes during an operational epoch. Transactions on the primary generate logs to synchronize with other nodes.
- **Replica (standby/follower):** receives changes from the primary via the DBMS mechanism. Replicas can serve `SELECT`s, support failover, or maintain copies in different geographic locations.
- **Replication lag:** the gap between the progress/data point the primary has reached and the corresponding progress on a replica; always specify which lag is being measured.

~~~mermaid
flowchart LR
    A["Java Order Service"] -->|INSERT / UPDATE / COMMIT| P[("PostgreSQL primary")]
    P -->|WAL streaming| R1[("Replica A")]
    P -->|WAL streaming| R2[("Replica B")]
    B["GET order"] --> LB{"Read routing"}
    LB -->|Stale allowed| R1
    LB -->|Latest required| P
~~~

A node being a replica **does not mean** it always lags by one fixed interval. Sometimes lag is near zero; other times it spikes due to write bursts, network latency, resource contention, or a standby query holding a snapshot too long.

### 2.1. Why Do Systems Use Read Replicas?

| Purpose | Expected benefit | Limits to evaluate |
|---|---|---|
| Reduce read load on primary | Offload many `SELECT`s from the write-handling node | `SELECT`s on replicas can be stale |
| Read closer to users in other regions | Reduce part of network latency | Cross-region replication often has latency and distinct failover paths |
| Isolate reporting workloads | Reduce impact of long queries on primary | Long-running queries can conflict with replay or increase bloat depending on configuration |
| Recoverability when primary fails | A replica can be promoted | Not every replica holds every commit acknowledged on the primary |
| Run backups or suitable maintenance tasks | Offload specialized tasks | Verify DBMS limits and operational policies |

Read replicas are not always faster than the primary: if the replica is weaker, network-distant, or running queries poorly matched to data/indexes, `SELECT` latency can be higher. They also do not provide historical backups against accidental deletion: delete commands replicate to copies too.

### 2.2. How Replicas Differ from Application Caches

| Property | Read replica | Application cache |
|---|---|---|
| Data | Typically a DB copy synced via logs or replication protocols | Result sets, objects, or projections by cache key |
| Progress | Log receive/write/flush/replay, or other DBMS mechanisms | TTL, refresh, invalidation, and entry versioning |
| Queries | SQL supporting filters, JOINs, aggregations per replica capability | Key GETs or cache data structures |
| Writes | Read-only standbys normally do not accept business write transactions | Some caches permit SET/DEL per application policy |
| Stale risk | Replica has not replayed commit | Entry not refreshed/invalidated, or cache loader writes back old data |
| Freshness proof | LSN/watermark, replication progress, read source | Version/generation and freshness enforcement protocol |

An API might read from a cache **backed by a read replica**, creating two asynchronous layers. When stale data appears, identify which layer is stale rather than blaming the database for everything.

## 3. Timeline: From COMMIT on Primary to SELECT on Replica

Suppose Order `O7` starts with status `PENDING`.

~~~mermaid
sequenceDiagram
    participant W as Java writer
    participant P as Primary
    participant R as Read replica
    participant U as Java reader
    W->>P: UPDATE O7 = CONFIRMED
    W->>P: COMMIT
    P-->>W: COMMIT OK
    Note over P,R: WAL in transit / awaiting replay
    U->>R: SELECT status O7
    R-->>U: PENDING
    P-->>R: WAL containing COMMIT
    R->>R: Replay transaction
    U->>R: New SELECT status O7
    R-->>U: CONFIRMED
~~~

After the source database confirms the transaction, a read on a standby can return the prior state because the commit record has not yet been replayed. This is a **stale read due to replica lag**, not evidence that `COMMIT` on the primary failed.

### 3.1. A Transaction Does Not Appear Partially as a Committed Transaction

On a PostgreSQL physical standby using hot standby queries, changes replay with transactional semantics. A normal query should not observe "half of a committed transaction" merely because WAL records arrive in chunks. The replica may **not yet see the new commit**, yet query snapshots obey PostgreSQL consistency rules.

This matters: replica lag typically exposes **a consistent older snapshot version**, not a half-written record. However, data from **two services or two different replicas** can reflect different logical points in time; an API aggregating multiple sources can still yield business-level inconsistencies.

### 3.2. Three Distinct WAL Milestones

In PostgreSQL streaming replication, distinguish:

1. **Received/written:** the standby has received WAL and written it at its layer.
2. **Flushed:** the standby has flushed WAL to storage per OS/device contract.
3. **Replayed/applied:** the standby has applied WAL so committed transactions can appear in snapshots of new queries.

**Having received WAL does not mean queries can read the changes.** **Having flushed WAL does not necessarily mean replay is complete either.** The read path depends on replay progress together with the `SELECT` statement's actual snapshot.

~~~text
Primary WAL          Standby receive/write       Standby flush       Standby replay
LSN: 0/5000         LSN: 0/4F00                LSN: 0/4E00        LSN: 0/4C00
     |                      |                          |                    |
     +-- transfer gap ------+----- flush gap ----------+---- apply gap -----+
~~~

The LSN numbers illustrate progress ordering only, not time measurements. An LSN represents a **log position**, so the difference between two LSNs measures relative WAL bytes rather than directly measuring "how many seconds behind the replica is."

## 4. Read Consistency Models to Distinguish

### 4.1. Eventual Consistency

If replication remains active and the system suffers no permanent failure, replicas can eventually catch up to the primary. The application accepts that data may be stale for an unbounded or contractually bounded duration.

Reasonable for: discovery listings, lag-tolerant reports, search, or recommendations. Should not be the default for payment confirmation, sensitive authorization checks, or inventory deductions.

### 4.2. Read-Your-Writes

Once an actor writes and receives commit confirmation, **subsequent reads by that same actor** must see at least the effect of that write.

~~~text
POST /orders/O7/confirm -> 200 OK
GET  /orders/O7          -> PENDING (violates read-your-writes expectation)
~~~

Real UX flows typically expect that after clicking "Confirm," status will not revert to `PENDING`. If `GET` routes to a replica with no freshness guarantee, the application does not provide read-your-writes.

Simple fix: route `GET`s immediately following writes to the **primary**, or return the authoritative committed representation directly and maintain proper routing on subsequent reads.

### 4.3. Monotonic Reads

Once an actor has read state `CONFIRMED`, a subsequent read should not revert to `PENDING` **unless the domain has a valid backward transition**.

Example:

~~~text
GET via Replica A -> CONFIRMED (replayed v12)
GET via Replica B -> PENDING   (only replayed v11)
~~~

Load balancing between two replicas at different progress points causes **reading backward in time**. Session affinity, minimum watermarks, or primary routing can reduce this effect. Simply being "sticky to one replica" is insufficient if that replica is reset/rewound or fails over losing progress; understand topology and operational conditions.

### 4.4. Causal Consistency and Dependency Ordering

One service creates an order, emits an event, and another service creates an invoice. An API aggregating order and invoice might read copies at different milestones: the invoice appears while querying the order on a lagging replica still returns "not found."

Clarify **causal dependencies** between steps and the aggregate API's contract; never assume local transactions on separate services produce a shared global snapshot.

### 4.5. Linearizable or Latest-Read Contract

If business rules require that "every `SELECT` starting after a write is acknowledged sees that write" under a strong consistency protocol, relying on asynchronous read replicas **is not enough**. Reading from the primary also requires considering isolation levels, open transaction snapshots, leader/failover fencing, and specific system guarantees.

Suggested mapping:

| Contract | Example | Starting read path |
|---|---|---|
| Tolerates seconds/minutes of staleness | News feeds, non-realtime dashboards | Replica with lag SLO |
| Read-your-writes | Order status right after POST/PUT | Primary or replica past commit watermark |
| No backward state reads | Transaction history for the same user | Routing bound to session minimum progress |
| Decisions must use current state | Reserve inventory, check balance before writing | Transaction/conditional `UPDATE` on authoritative source |
| Multi-query report at one point in time | Closing numbers as of a timestamp | Read-only transaction at appropriate isolation on a single DB/supported snapshot |
| Cross-system consistent read | Order + payment + inventory | Not provided by one local transaction; needs orchestration and clear consistency contract |

## 5. Causes of Replica Lag

Lag does not come from network speed alone. Useful diagnostic checklist:

| Cause group | Symptom | Example |
|---|---|---|
| Write spikes on primary | WAL generated faster than standby processes | Large batch `INSERT`/`UPDATE` |
| WAL network transit | Slow receiver progress, reconnects, packet drops | Cross-region RTT/packet loss |
| Standby I/O | Receives WAL but flushes/replays slowly | Saturated storage |
| Standby CPU or resources | Replay cannot keep pace | Under-provisioned replica node |
| Long queries on hot standby | Replay waits or cancels queries per policy | Reports holding old snapshots |
| Maintenance/checkpoints | Increased I/O load and latency | Checkpoints, `VACUUM`, or auxiliary workloads |
| Replication slot/stream error | New WAL fails to transmit | Network partition, misconfigured slot |
| Topology incident | Replica stopped following current primary | Failover, timeline divergence |
| Long transactions or heavy log changes | Large replay workload | Heavy DDL/DML operations |
| Other resource contention | User queries compete for CPU/I/O with replay | Analytics running directly on standby |

Not every cause is fixed by adding hardware. A reporting query holding resources too long may need timeouts or moving to a dedicated data warehouse; an application picking a replica for post-write reads needs **routing/contract fixes**, not just lower average lag.

## 6. How Is the Read Path Affected?

### 6.1. Showing Stale Status Right After an Action

A user cancels an order, the API returns success, yet the detail page still shows the old status. If the frontend automatically retries the cancel action believing it failed, duplicate business effects can occur.

**Fix:** command responses return committed state, post-write `GET`s use a source satisfying read-your-writes, and repeated requests are idempotent.

### 6.2. Record Just Created Not Found

~~~text
POST /orders -> 201 Created, id=O7
GET  /orders/O7 on replica -> 404 Not Found
~~~

Do not conclude `O7` does not exist solely from a 404 on a replica. Keep reads on the primary for a short window or return a "syncing" state per contract. Caching a 404 from a replica for too long prolongs the error.

### 6.3. Reading an Old Version and Sending Competing Updates

A form loads order version 8 from a replica while the primary is already at version 9. The user edits and submits `expectedVersion=8`. If persistence uses optimistic locking, the primary `UPDATE` affects zero rows and the application returns a conflict.

This is a safe mechanism **catching stale reads**, though it hurts user experience. Never remove version checks to "fix" the error: that invites lost updates. Choose an appropriate read source and provide clear refresh prompts.

### 6.4. Wrong Business Decisions Made from Replica Reads

If the application reads inventory on a replica showing `available=10` while the primary holds `1`, and confirms selling 10 units without checking on the primary, it breaks the invariant. Same for balance checks, quotas, limits, or revoked permissions.

For critical invariants, enforce checks and writes inside **the same transaction on the authoritative source** or via atomic conditional `UPDATE`:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :quantity
RETURNING available;
~~~

If `UPDATE` returns 0 rows, the requested quantity was not reserved. An earlier replica read should only serve display/advisory hints per contract, never final decisions.

### 6.5. APIs Aggregating Multiple Tables or Services

A report might query total orders on replica A and revenue on replica B: the two results come from different progress points. Even on the same replica, under `READ COMMITTED` with separate `SELECT`s, each query can start a new snapshot.

If a point-in-time report is needed, use **the same snapshot inside a transaction** with suitable isolation on one data source; across multiple databases, design logical snapshots or dedicated aggregation pipelines. "Both hit a read replica" does not mean "same snapshot."

## 7. Observing Replication Lag in PostgreSQL

An engineer should not conclude "the replica always lags 1 second" from one chart. First know what the metric measures: from primary generating WAL to standby **receiving**, **flushing**, or **replaying**; in WAL bytes or time; and whether transactions are actively flowing or the system is idle.

### 7.1. On Primary: Inspecting Each Standby's Progress

PostgreSQL provides `pg_stat_replication` for WAL sender connections:

~~~sql
SELECT
    application_name,
    client_addr,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    write_lag,
    flush_lag,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
~~~

General interpretation:

| Field | How to read it | What not to infer |
|---|---|---|
| `sent_lsn` | WAL position primary has sent to standby | Standby has received or replayed all of it |
| `write_lsn` | Standby-reported WAL write position | WAL is durably flushed or applied |
| `flush_lsn` | Standby-reported WAL flush position | Queries already see all commits up to that position |
| `replay_lsn` | Standby-reported WAL replay position | Open `SELECT` transactions automatically update their snapshots |
| `write_lag` | Measured time related to standby writing WAL | Exact stale age of every `SELECT` |
| `flush_lag` | Measured time related to standby flushing WAL | Recovery time for the whole cluster |
| `replay_lag` | Measured time related to standby replaying WAL | Absolute live delay when the system is idle |
| `sync_state` | Standby sync role in current topology | Every replica is waited on at commit |

Time-lag columns in `pg_stat_replication` describe recent durations for WAL to reach those milestones while the primary processes commits; they are not standalone gauges telling you "how many seconds missing primary changes will take to reach the replica" in every state. They can be `NULL` and should not be used as absolute freshness timestamps.

To view WAL gap in bytes:

~~~sql
SELECT
    application_name,
    state,
    sync_state,
    pg_size_pretty(
        GREATEST(
            0,
            pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)
        )::bigint
    ) AS replay_gap_approx
FROM pg_stat_replication
WHERE replay_lsn IS NOT NULL;
~~~

This is an **approximate log position gap**, not lag in seconds or un-updated table data volume. LSN advances with generated WAL volume; one large transaction creates many bytes while an idle system generates very few. Reading this value is also a point-in-time snapshot that can change right after the `SELECT`.

### 7.2. On Standby: Receiving WAL and Replaying WAL

On a node in recovery, you can query:

~~~sql
SELECT
    pg_is_in_recovery() AS is_standby,
    pg_last_wal_receive_lsn() AS last_received_lsn,
    pg_last_wal_replay_lsn() AS last_replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replayed_commit_time;
~~~

And inspect local progress gap:

~~~sql
SELECT
    pg_wal_lsn_diff(
        pg_last_wal_receive_lsn(),
        pg_last_wal_replay_lsn()
    ) AS received_not_yet_replayed_bytes;
~~~

If the receiver keeps up over the network while replay is slow, the gap between receive and replay grows. If the replication connection breaks, receive stalls while the primary continues generating WAL; observe both the primary and WAL receiver state.

**Do not misinterpret the timestamp:** `pg_last_xact_replay_timestamp()` reports the commit/abort timestamp of the last replayed transaction per PostgreSQL semantics. If no new transactions arrive for an hour, `clock_timestamp()` minus that timestamp equals one hour even if the replica is completely caught up with the primary. `NULL` can also appear if no transaction has been replayed yet. Clock skew across hosts and idle workloads make this timestamp delta unreliable as a universal lag metric.

### 7.3. Distinguishing "Zero Lag" from "Reading What You Need"

Even when `replay_lag` charts look tiny, a `GET` starting in the exact window right before a commit replays can still return old data. And if a `REPEATABLE READ` transaction opened its snapshot before replay, that snapshot continues hiding the change even after replay advances to new WAL.

Thus replication metrics are **operational signals**, not per-request consistency proofs. Use cases requiring read-your-writes must rely on a read source or progress marker tied to the **specific commit**, not an average lag threshold.

### 7.4. Permissions and Monitoring Cost

Some views and session details require elevated privileges. Grant only necessary monitoring permissions and never let public APIs freely query replication topology, infrastructure addresses, or sensitive settings. Run monitoring queries periodically and offload appropriately; do not run full `pg_stat_replication` checks on every user request.

## 8. Replication Lag and Transaction Snapshots: Two Distinct Causes of Staleness

Suppose the standby already replayed version 9 of an order, yet a long-running read transaction began when only version 8 existed.

~~~text
T1 on standby: BEGIN ISOLATION LEVEL REPEATABLE READ
T1: SELECT order -> version 8

Standby receives and replays COMMIT version 9

T1: SELECT order again -> still sees version 8 in old snapshot
T1: COMMIT

T2 on standby: BEGIN; SELECT -> version 9
~~~

In PostgreSQL, `REPEATABLE READ` holds a stable snapshot across the transaction. Therefore:

1. **Completed replay** is a necessary condition for a committed transaction to appear on the standby.
2. **Executing `SELECT` in a suitably fresh snapshot** is also required to observe that change.
3. You cannot simply "wait for the replica to catch up" inside a transaction holding an old snapshot and expect the next `SELECT` to automatically see the new version.

Under `READ COMMITTED`, new statements generally take new snapshots; however, if the `SELECT` began before replay or runs on a connection to another node, stale reads still happen. Account for database routing, snapshot timing, and isolation policy together.

### 8.1. Read-Only Transactions Do Not Mean Latest-Read

A transaction marked read-only simply declares no writes are expected per contract/framework/DB. It does not promise the latest data. If opened on a standby lagging by 10 seconds, every `SELECT` inside sees data as of that standby's progress.

Likewise, Spring's `readOnly` annotation does not create a snapshot seeing every primary commit.

### 8.2. Long-Running Queries Can Impact Replay

On a PostgreSQL hot standby, WAL replay can conflict with active queries because it needs to reclaim row versions or acquire metadata locks. Depending on settings like `max_standby_streaming_delay`, the standby may **wait** to preserve queries or **cancel queries** so replay can proceed.

Increasing wait limits helps long reports finish at the cost of staler replica data. Enabling `hot_standby_feedback` reduces some cleanup conflicts yet forces the primary to retain older row versions longer, raising bloat risk. This is a trade-off among freshness, query throughput, and primary resources; measure it on real workloads.

## 9. Choosing a Read Path by Business Contract

Four common starting strategies:

### 9.1. Read Primary for Flows Needing Immediate Post-Write Accuracy

A request changing order status and then rendering the detail page can read from the primary for the post-write `GET`. This is simple, clarifies ownership, and avoids building complex replay synchronization protocols.

Drawback: adds read load and connections on the primary. If every `SELECT` is forced onto the primary, read replicas lose value. Apply this selectively to high-freshness flows.

### 9.2. Read Replicas for Stale-Tolerant Queries

Product catalogs or near-real-time reports can read replicas when the contract defines acceptable lag and alerts trigger above thresholds.

If a replica falls too far behind, you can:

- Switch reads back to the primary if capacity allows and data must stay relatively fresh.
- Return results with a timestamp/as-of marker if users accept it.
- Pause reporting features or return `503` rather than publishing misleading numbers.
- Fail over reads to another replica that is sufficiently fresh, if available.

No default fits every product. Choose based on business impact and load capacity.

### 9.3. Session Stickiness After Write

After an actor writes successfully, store a "read primary" flag for a time window in session/request context. For example, for a few seconds after `POST`, `GET`s for that actor route to the primary.

The benefit is simplicity and better UX. Yet it is a **time-based heuristic**, not a strict guarantee: if replication lag exceeds the stickiness window, switching back to replicas can still serve stale data. If the user switches devices/instances without shared tokens, the flag disappears.

If read-your-writes is a hard requirement, use stronger progress binding or keep reading primary.

### 9.4. Watermarks/Versions and Waiting for Replicas to Catch Up

In some systems, the client receives a **token describing the commit progress to observe**, and asks the read service to serve only from a replica that reached that token. If it has not caught up within a deadline, fall back to primary or return a controlled error.

Two token categories:

- **Business version** of an entity, e.g., `order version=12`. Reading `version=11` from a replica is stale; the application can route to primary. Useful when scoped to one object with properly monotonic versions.
- **WAL/replication position** (such as PostgreSQL LSN) for a confirmed commit. Useful when reads span multiple rows/tables tied to a commit in the same cluster; requires managing timelines, failovers, and snapshot timing.

Watermark strategies require more careful implementation, yet protect freshness against a concrete milestone rather than hoping replicas only lag a few seconds.

## 10. Java: Separating Primary Write Services and Read Services

In Spring, declare two separate `DataSource`s: one pointing to the primary, one to the replica. The application layer selects between them based on the use-case contract.

Example configuring two `JdbcTemplate` beans distinguished by qualifier:

~~~java
@Service
public class OrderReadService {
    private final JdbcTemplate primaryJdbc;
    private final JdbcTemplate replicaJdbc;

    public OrderReadService(
            @Qualifier("primaryJdbcTemplate") JdbcTemplate primaryJdbc,
            @Qualifier("replicaJdbcTemplate") JdbcTemplate replicaJdbc) {
        this.primaryJdbc = primaryJdbc;
        this.replicaJdbc = replicaJdbc;
    }

    public OrderView readFresh(long tenantId, UUID orderId) {
        return queryOne(primaryJdbc, tenantId, orderId);
    }

    public OrderView readEventually(long tenantId, UUID orderId) {
        return queryOne(replicaJdbc, tenantId, orderId);
    }

    private OrderView queryOne(
            JdbcTemplate jdbc,
            long tenantId,
            UUID orderId) {
        return jdbc.queryForObject(
            """
            SELECT id, status, version
            FROM orders
            WHERE tenant_id = ? AND id = ?
            """,
            (rs, n) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getString("status"),
                rs.getLong("version")
            ),
            tenantId, orderId
        );
    }
}

public record OrderView(UUID id, String status, long version) {}
~~~

`readFresh` and `readEventually` make caller intent explicit. This illustrative snippet omits `EmptyResultDataAccessException`, replica unavailability, and retry policies; production code must map "not found" accurately per read source, avoiding returning 404 from a stale replica for a newly created record.

**Note:** two `JdbcTemplate`s can use separate connection pools and database endpoints; coexisting in one Java service **does not** place them in one transaction.

### 10.1. Write Path Inside a Primary Transaction

~~~java
@Service
public class ConfirmOrderService {
    private final JdbcTemplate primaryJdbc;

    public ConfirmOrderService(
            @Qualifier("primaryJdbcTemplate") JdbcTemplate primaryJdbc) {
        this.primaryJdbc = primaryJdbc;
    }

    @Transactional(transactionManager = "primaryTransactionManager")
    public OrderView confirm(long tenantId, UUID orderId) {
        int changed = primaryJdbc.update(
            """
            UPDATE orders
            SET status = 'CONFIRMED', version = version + 1
            WHERE tenant_id = ?
              AND id = ?
              AND status = 'PENDING'
            """,
            tenantId, orderId
        );

        if (changed != 1) {
            throw new IllegalStateException(
                "Order not found or cannot be confirmed"
            );
        }

        return primaryJdbc.queryForObject(
            """
            SELECT id, status, version FROM orders
            WHERE tenant_id = ? AND id = ?
            """,
            (rs, n) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getString("status"),
                rs.getLong("version")
            ),
            tenantId, orderId
        );
    }
}
~~~

This example uses a single primary `DataSource` in a transaction. When invoked through a Spring proxy creating a new transaction, the proxy commits before normal return to the caller; however, if the method **joins an outer transaction**, it has not yet committed upon return. If commit fails or the ACK is lost, the caller may get an exception even though the body ran; provide matching idempotency/reconciliation.

If a primary `UPDATE` relies on current state, account for concurrency and invariants. When prefilling a form from a read replica, carry `expectedVersion` and use optimistic locking on write to avoid overwriting updates that happened on the primary.

### 10.2. Do Not Infer Routing from `@Transactional(readOnly=true)`

~~~java
@Transactional(readOnly = true)
public OrderView find(UUID id) {
    // readOnly is a transaction hint/setting, it does not auto-select a replica.
    ...
}
~~~

The `readOnly` annotation **does not know** which JDBC URL is a replica. If using `AbstractRoutingDataSource`, resolve the routing key before connection acquisition, handle proxies/propagation properly, and match the transaction manager.

Moreover, inside an already-open primary transaction, a nested `readOnly=true` method must not silently switch to a replica mid-transaction where the application expects one snapshot. Explicitly design and test `DataSource` selection **at transaction boundaries**, rather than hiding node switching inside individual DAO calls.

### 10.3. Context Routing and Async Workloads

If using a `ThreadLocal` to record "read primary after write," clear it at request end in a `finally` block or equivalent. Thread pools reuse threads; failing to clear leaks routing policies across requests, and `@Async` tasks run on different threads that **do not inherit the context automatically**.

Explicit tokens in requests/sessions are often easier to manage in multi-instance systems, though tokens must be tamper-protected if they alter privileges or consume privileged resources.

## 11. Read-After-Write with PostgreSQL Watermarks: Timing It Right

PostgreSQL provides LSNs to compare WAL progress. An illustrative flow so a `GET` request only uses a standby that has caught up to a milestone:

1. Execute the write transaction on the primary and **receive the `COMMIT` confirmation**.
2. After commit finishes, query the WAL position on the **current primary itself**, e.g., `SELECT pg_current_wal_lsn()` on a new connection or after the transaction ends. This position is at or after the `COMMIT` record of the completed write. Never capture an LSN before `COMMIT` and assume it is the commit position.
3. The client/read path carries the position as a token bound to the current primary's valid epoch/timeline, with token integrity controls.
4. On the chosen standby, verify whether `pg_last_wal_replay_lsn()` has reached **at least** the required position.
5. Once reached, open a **new snapshot/transaction** on that verified standby and run the `SELECT`.
6. If not reached before the deadline, fall back to primary or return a retryable status per contract; never wait indefinitely.
7. If leadership failed over or the timeline changed, **do not compare an LSN from an old timeline as a global token**. Verify topology and use appropriate coordination.

Example check on the standby:

~~~sql
SELECT
    pg_last_wal_replay_lsn() AS replay_position,
    pg_last_wal_replay_lsn() >= CAST(:requiredLsn AS pg_lsn)
        AS reached_required_position;
~~~

The `:requiredLsn` parameter syntax merely depicts a bind placeholder from a Java/SQL library. `requiredLsn` must come from a trusted source and be validated as a proper `pg_lsn` type.

**Important limitation:** a post-commit position may include WAL from other transactions occurring between commit and the LSN query, requiring the standby to replay slightly further than strictly necessary. That is conservative, yet does not prove commits in other databases. If a request spans multiple systems, one PostgreSQL LSN is not enough.

### 11.1. Pseudocode with Deadline and Fallback

~~~java
public OrderView readAtLeastVersion(
        long tenantId,
        UUID orderId,
        long minVersion) {

    // Each replica query attempt must use a fresh scope/snapshot.
    for (int attempt = 0; attempt < 3; attempt++) {
        try {
            OrderView view = replicaReader.find(tenantId, orderId);
            if (view != null && view.version() >= minVersion) {
                return view;
            }
        } catch (ReplicaUnavailableException ex) {
            // Metric + may fall back immediately, per policy.
            break;
        }

        // Small backoff and total deadline, no unbounded blocking.
    }

    return primaryReader.findRequired(tenantId, orderId);
}
~~~

This is application pseudocode, not a complete Java implementation; `ReplicaUnavailableException` and readers must be defined per application. For a single aggregate, versions are comparable when every writer increments versions consistently.

If reading **two different orders or aggregated data**, the version of order `O7` does not prove the replica holds changes from other transactions. In that case, use a proper progress protocol or read the primary.

### 11.2. LSN Threshold Is Insufficient with an Old Snapshot

Suppose the standby already replayed up to `requiredLsn`, yet `GET` executes inside a `REPEATABLE READ` transaction whose snapshot was taken **before** replay reached that point. `SELECT` can still miss the commit. Thus you need both **"replica reached milestone"** and **"read with a fresh enough snapshot"** on that same replica.

This is a subtle bug in architectures reusing long transactions or connections with unreset state.

## 12. Does Synchronous Replication Eliminate All Stale Reads?

Do not infer "synchronous replication enabled = every read replica always has the latest data." Clarify **which standbys are waited on** and **which milestone is waited for** at `COMMIT` time.

In PostgreSQL, common `synchronous_commit` modes have these general meanings:

| Mode | Local and/or standby wait milestone | Read-path implication |
|---|---|---|
| `off` | May ACK before commit WAL flushes locally | Do not treat ACK as strong local durability |
| `local` | Waits for commit WAL flush on primary | Replicas can still lag |
| `on` | Waits for local flush and, when sync standbys are configured, waits for WAL flush on selected standbys | Waited-on standby has flushed, not necessarily **replayed** for `SELECT` visibility |
| `remote_write` | With sync standbys, waits for standby to write WAL to OS | Neither remote durable flush nor read visibility guaranteed |
| `remote_apply` | With matching sync standbys configured, waits for standby to apply transaction | Helps the waited-on standby see the commit in new snapshots, though other replicas may not have applied yet |

Standby-related modes provide remote guarantees only when **synchronous replication is truly configured**, nodes participate in the right roles, and wait conditions are met. A parameter value alone does not prove a standby is available at every instant.

### 12.1. Syncing with One Replica Does Not Sync All Replicas

Suppose the primary has three replicas A, B, and C, while commit policy only requires one eligible standby to confirm. When the primary ACKs:

- Replica A has reached the required point.
- Replicas B and C may still lag.
- Load balancers can route `GET` to B.

**Result:** `GET` still sees stale data even though the transaction completed under synchronous commit policy. To guarantee fresh replica reads, routing must target **the exact node that reached the milestone** or verify progress.

### 12.2. `remote_apply` Is Not a System-Wide Snapshot

Even when standby A applied the commit before ACK, a `SELECT` transaction on A holding an older snapshot can keep seeing old values per its isolation level. Caches, replica B, or another service's database can also still be stale.

Synchronous replication is primarily a **durability/availability and replication-ACK milestone** choice; read requirements still demand exact routing and snapshots.

### 12.3. Latency and Availability Trade-offs

When the primary waits for remote flush/apply, commit latency depends on network, storage, and replay. If required standbys suffer outages, commits may stall, lowering write availability per policy. This is not merely a read optimization decision—it impacts RPO, RTO, and system availability.

## 13. Failover: Promoting a Replica Can Change the Answer

A failure scenario:

~~~text
T1 COMMIT order=CONFIRMED on primary P
P returns ACK success
Standby S is lagging, has not replayed T1
P fails permanently
S is promoted to new primary
GET order on S -> may still see PENDING
~~~

With asynchronous replication, if the promoted replica lacks the transaction, a commit previously acknowledged by the primary may **not exist on the new primary**. This is failover data loss, distinct from a replica temporarily trailing before catching up.

### 13.1. Distinguishing Temporary Lag from Post-Failover Data Loss

| Symptom | Replica still connected to old primary | Replica promoted to new primary |
|---|---|---|
| Missing a commit | May catch up if WAL exists and link heals | If WAL source is gone, commit may never appear |
| Reading `PENDING` after primary returned `CONFIRMED` | Usually a stale read | May reflect data lost during failover |
| Remediation | Wait for replay or read old primary | Check RPO, log recovery, reconcile against new authoritative source |
| Watermark from old primary | Comparable against standbys on valid shared timeline | Do not reuse across timelines/leader epochs |

Never put blind "if missing on replica, recreate it" logic into the application. Post-failover, reconcile by business key and cluster durability contracts.

### 13.2. Fencing and Preventing Two Primaries from Writing

In a topology promoting a standby, the system must prevent the old primary from continuing to accept writes as an independent leader if it recovers. This is the **split-brain** and fencing concern in failover orchestration.

Applications must use endpoints/drivers/pools configured to switch to the current primary and dispose of stale connections. Existing connections to the old node may fail or see data that is no longer authoritative. Never just flip DNS and assume all connection pools immediately use the new leader.

### 13.3. RPO and RTO

- **RPO:** acceptable data loss during incident recovery. Asynchronous replication can have non-zero RPO depending on scenarios and policies.
- **RTO:** acceptable service recovery duration after failure. Stricter sync requirements and confirmation mechanisms can affect latency, failover, and availability.
- **Replica lag:** an RPO risk indicator, though **not identical to formal RPO**. Account for failure domains, WAL durability, promotion selection criteria, log archiving, and disaster scenarios.

A read-after-write SLO cannot be designed in isolation from topology and committed failover bounds.

## 14. Fallbacks When Replicas Are Too Slow or Unavailable

Reading primary whenever fresh data is needed is not just a simple `if`. If all requests fall back to the primary simultaneously, they can overload it and slow down the write path too.

### 14.1. Policies by Use Case

| Use case | When replica lag exceeds threshold | When primary is also overloaded |
|---|---|---|
| Stale-tolerant catalog page | Serve stale with update timestamp, or switch to a healthier replica | Continue bounded stale reads or return appropriate error |
| `GET` order right after `POST` | Fall back to primary or wait briefly by watermark | Return syncing state/`503` per contract; never fabricate wrong data |
| Inventory check before confirming | Run conditional `UPDATE` on authoritative DB | Reject sales confirmation when invariant cannot be protected |
| Reporting dashboard | Show data as-of timestamp, defer/skip parts per policy | Throttle queries, offload to report jobs, or return error |
| Revoked permission check | Never trust stale replicas/caches | Fail closed or use an authorization mechanism with dedicated guarantees |
| Status reconciliation after `COMMIT` timeout | Read authoritative/current leader, not a stale replica | Keep `UNKNOWN` state and re-check; never retry with a new ID |

### 14.2. Preventing Fallback Storms

Practical designs combine:

- Per-request deadlines and maximum replay wait bounds.
- Concurrency limits, retry budgets, and jittered backoff.
- Dedicated circuit breakers for failing replicas.
- Rate limits/bulkheads protecting the primary.
- Prioritization: critical transactions preempt heavy reporting queries.
- Stale caches/responses only where permitted by use case.
- Queues or async workflows for requests not requiring immediate replies.

If the primary has 100 available connections and 500 requests fall back simultaneously, ensuring fresh reads can trigger a resource crisis. Bound and throttle routing against real capacity.

### 14.3. Do Not "Fix" Staleness by Retrying SELECT Forever

An unbounded `GET` loop on a replica ties up threads, connections, and DB load, especially when the replica is disconnected or replay stopped. Define explicitly:

1. How long to wait?
2. Which version or LSN to wait for?
3. Which replica to read?
4. When the deadline expires, fall back to primary or return `UNKNOWN`?
5. Is an older version ever permitted in any circumstance?

If these questions go unanswered, retrying `SELECT` merely hides a consistency design flaw.

## 15. Logging, Tracing, and Read-Path SLOs

Metrics must separate **read-path quality** from **replication progress**.

| Metric | Meaning | Purpose |
|---|---|---|
| Replica receive/flush/replay LSN | WAL progress by milestone | Spot network, flush, or replay bottlenecks |
| WAL gap in bytes | Relative distance between positions | Detect large backlogs; do not treat as seconds of lag |
| Replication streaming state | Connected to the right primary? | Diagnose disconnects/reconnects |
| Read latency p50/p95/p99 per endpoint | Latency from user perspective | Avoid routing to replicas slower than primary |
| Read-your-writes violations | Post-write `GET` misses committed version | Directly measure contract failures |
| Stale version mismatch | Version read from replica is below required marker | Measure per-object freshness |
| Time to catch up | From commit to replica reaching watermark | Measure what the application actually waits for |
| Primary fallback rate | How many reads leave replicas | Watch for fallback storms and overhead |
| Standby query cancellations | Queries canceled due to recovery conflicts | Balance replay and reporting |
| Oldest transaction/query age | Queries holding old snapshots | Find queries blocking replay |
| Failover duration and observed RPO | Recovery performance in scenarios | Verify availability/durability contracts |

### 15.1. Tracing a Read-After-Write

A useful trace:

~~~text
requestId = R1
orderId   = O7
writePrimary = db-p
writeCommitResult = CONFIRMED
expectedVersion = 12

followupRead:
    endpoint = db-r2
    observedVersion = 11
    routingPolicy = REPLICA_OK
    fallback = PRIMARY
    returnedVersion = 12
~~~

Never log card numbers, passwords, connection tokens, or full sensitive payloads. Metadata like endpoint alias, version, `requestId`, source role, and stale decision usually suffices for diagnosis.

### 15.2. SLOs Must Describe User-Perceived Behavior

An SLO like "average `replay_lag` under 2 seconds" does not guarantee `GET` right after `POST` is fresh. A concrete requirement:

- 100% of reads checking an actor's own transaction status right after write satisfy read-your-writes per published routing protocol.
- Most catalog reads have data age below the accepted freshness threshold.
- Reports display an as-of timestamp and alert when stale beyond threshold.
- All inventory-reservation flows decide inside authoritative transactions, never solely from replicas.

Evaluate freshness targets alongside latency/availability targets, since stronger consistency can slow commits or reduce availability when replicas fail.

## 16. Testing Replication Lag Under Controlled Conditions

Unit tests mocking repositories cannot prove read-your-writes. Build real topologies or integration environments matching the DBMS in use.

### 16.1. Scenario 1: Commit on Primary, Standby Not Replayed Yet

On staging with a PostgreSQL streaming standby, temporarily **pause WAL replay on the standby** using authorized admin tools, then:

1. Verify the standby is in recovery mode.
2. Pause replay in the test environment, never production.
3. `COMMIT` an update to Order `O7` version 12 on primary.
4. Query with a new connection on the standby and verify it still returns the prior version.
5. Record replay LSN and timestamp.
6. Resume standby replay and wait until the chosen marker is reached.
7. Query with a fresh snapshot and verify version 12 appears.
8. Verify settings and normal workloads are restored.

PostgreSQL commands supporting pause/resume in permitted environments:

~~~sql
-- Run ONLY on test standbys per approved runbook:
SELECT pg_wal_replay_pause();
-- ... test query ...
SELECT pg_wal_replay_resume();
~~~

Some managed databases restrict these functions. If disallowed, simulate slow replication via network fault injection or a dedicated test topology, verifying that the injected fault genuinely creates lag.

**Never do this on production:** pausing replay stales reads, builds WAL backlog, and threatens RPO/availability.

### 16.2. Scenario 2: Reading Backward Across Two Replicas

~~~text
Replica A replayed version 12
Replica B replayed version 11

GET O7 via A -> version 12
GET O7 via B -> version 11
~~~

Verify middleware:

- Does not violate monotonic reads if required by the use case.
- Given `minVersion=12`, `GET` on B waits, picks another node, falls back to primary, or returns a controlled response.
- DNS/pool endpoint switches do not drop session consistency markers.
- Does not mistakenly use a replica on an old leader's timeline after failover.

### 16.3. Scenario 3: Snapshot Opened Too Early

Open a `REPEATABLE READ` transaction on the standby and run `SELECT` before the new commit replays. Wait for WAL to catch up, then run `SELECT` again inside the **same transaction**; compare against `SELECT` in a **new transaction**.

Use this test to prove that replay reaching a watermark does not alter an already-open snapshot—a common pitfall in designs wrapping multiple operations in one read-only transaction.

### 16.4. Scenario 4: Failover and Acknowledged Data

In managed fault injection, commit on primary, delay the replica, and simulate primary loss. If the system promotes a replica missing that commit, verify clearly:

- Which data appears on the new leader.
- Whether actual RPO met or breached targets.
- How the application discovers the new leader.
- Whether stale connections are evicted from pools.
- How idempotency and reconciliation handle requests acknowledged previously yet absent on the new replica.

Never induce real data loss in production merely to test recovery.

### 16.5. Testing Matrix

| Case | What to assert |
|---|---|
| Replica catches up to primary | `GET` on replica sees record post-replay |
| `GET` right after `POST` under high lag | Read-your-writes contract is upheld |
| Two replicas at different progress | No backward reads when monotonic reads are promised |
| Read-only transaction holding old snapshot | Replay progress is not confused with auto-updating snapshots |
| Replica unavailable | Fallback obeys deadline with no storm |
| Replica query canceled due to recovery conflict | Error classified properly, no infinite retries |
| Commit timeout | Authoritative reconciliation, no duplicate business requests |
| Failover timeline change | No blind LSN comparisons across leader epochs |
| Cache sitting in front of replica | Staleness can be attributed to cache vs. replica |
| Permission/inventory checks | Final decisions never rely on stale data |

**Note on pause-replay tests:** if the primary waits for that exact standby under `remote_apply`, `COMMIT` may block until the standby resumes replay. To reproduce "primary ACKed, standby not yet applied," choose a test config where the primary commits before replay—such as an async standby or a policy not waiting for remote apply. Do not mistake a blocked test for an application bug when replication config itself forces `COMMIT` to wait.

## 17. Case Study: Order Placement, Reading, and Cancellation Journey

### 17.1. Context

An e-commerce system has:

- PostgreSQL primary storing `orders`, `order_items`, and `outbox`.
- Two PostgreSQL read replicas serving most `GET`s.
- Redis cache for product summaries.
- Java Order Service using Spring `JdbcTemplate` with separate primary/replica pools.
- `POST /orders` confirming creation after a local transaction.
- `GET /orders/{id}` potentially called right as `POST` returns.

Requirements:

1. After `POST` returns 201, that same user must read the newly created order.
2. Older order lists can lag slightly to offload traffic.
3. When canceling an order, never use stale state to bypass optimistic versioning or wrongly confirm refunds.
4. When replicas fail, the primary must retain enough capacity for writes.
5. During failover, RPO must be known and indeterminate outcomes reconciled.

### 17.2. Write Path Design

~~~text
POST /orders (requestKey=R)
    |
    v
Application Service
    |
    +-- BEGIN transaction on primary
    +-- INSERT requestKey R (UNIQUE per tenant)
    +-- INSERT orders, order_items
    +-- INSERT outbox event
    +-- COMMIT per durability policy
    |
    v
HTTP 201 + orderId + authoritative status/version
~~~

Never use a replica to check if `requestKey R` exists in an idempotent order-creation flow: a lagging replica may miss an already-committed attempt, leading the service to create unintended side effects if it generates a new key or skips primary unique constraints.

If `COMMIT` hits a network error leaving the outcome unknown, the client keeps the same `requestKey R`. The API reconciles on the authoritative leader using `UNIQUE`/transactions to guard replays. Never treat a not-found on a lagging replica as proof the order was never created.

### 17.3. Read Path Design

~~~mermaid
flowchart TD
    A["GET /orders/O7"] --> B{"How fresh must the read be?"}
    B -->|Post-write / latest needed| P["Read primary"]
    B -->|Eventual allowed| R["Pick healthy replica"]
    B -->|Has minVersion token| V{"Replica reached required version?"}
    V -->|Yes| Q["SELECT with fresh snapshot on that replica"]
    V -->|No| W["Wait briefly with deadline"]
    W --> V
    W -->|Deadline expired| P
    R --> S["Return data with as-of when appropriate"]
    P --> T["Return authoritative result"]
    Q --> U["Return result >= required version"]
~~~

An implementation needs an explicit stop condition on the wait loop; it is not infinite polling. "Healthy" must be defined by availability, load, and replication progress when required by the use case.

### 17.4. Cancellation Path

~~~text
Client GET order v11 from replica
Client sends cancel(orderId, expectedVersion=11)
Primary already has order v12 from another operation
UPDATE ... WHERE version=11 -> 0 rows
Application returns CONFLICT or exact business status
~~~

Never drop version checks for a "faster experience." When `GET` is allowed to serve stale data, the UI must expect write conflicts and prompt users to refresh. If order cancellation is critical, the primary transaction decides whether cancellation is permitted.

### 17.5. Playbook When Replica Lag Spikes

1. Lag crosses warning threshold: mark the replica degraded in read routing.
2. Eventually consistent reads can fail over to another replica or return labeled stale data, per contract.
3. `minVersion` reads wait briefly within a tight deadline, then perform bounded primary fallback.
4. Writes continue hitting the primary with idempotent transactions.
5. On-call inspects WAL receive/flush/replay, long queries, I/O, network, and topology.
6. If recovery fails, execute failover runbook and reconcile RPO/RTO.

This spans **both application and infrastructure**. Tweaking one SQL query cannot fix a data-freshness policy, and adding replicas cannot fix a read-your-writes protocol.

## 18. Misconceptions and Anti-Patterns

| Claim | Why it is wrong | Proper design |
|---|---|---|
| "COMMIT OK means every replica sees the data." | Primary ACK and each standby's replay are separate milestones | Read primary or verify progress |
| "Once a replica receives WAL, SELECT sees the commit." | Flush/replay and query snapshot still matter | Monitor replay LSN, open a fresh snapshot |
| "20 ms average lag guarantees read-your-writes." | Individual requests still hit stale windows | Route by commit/version token |
| "`@Transactional(readOnly=true)` auto-routes SQL to replicas." | It is a transaction hint, not endpoint config | Explicit routing and testing |
| "Read replicas are always faster than the primary." | Replicas may be smaller, distant, or replay-overloaded | Per-endpoint benchmarking, isolate workloads |
| "Reading inventory on a replica before deducting is enough." | Data may be stale; invariants can break | Atomic `UPDATE` on authoritative DB |
| "Just sleep 1 second after INSERT." | Lag has no fixed upper bound | Watermarks/deadlines or primary reads |
| "When replay LSN catches up, open transactions must see new data." | `REPEATABLE READ` holds old snapshots | Open a new transaction after replay |
| "One sync standby means every standby is in sync." | Sync standbys are a policy-selected subset | Route to the exact standby reaching the milestone |
| "Standby doesn't see the order, so primary rolled back." | Replica may lag or failover lost a commit | Reconcile against authoritative source |
| "Wall clock minus `pg_last_xact_replay_timestamp` is exact lag." | Idle systems still grow that difference | Combine WAL progress and workload context |
| "Adding replicas always increases read capacity." | Queries and replay contend for CPU/I/O; extra pools add cost | Capacity planning and real measurement |
| "Synchronous replication replaces backups." | Accidental `DELETE`s replicate synchronously too | Historical backups and restore drills |
| "LSNs remain directly comparable across any failover." | Timelines and leader epochs can change | Reset/validate tokens by topology |

## 19. Self-Check Exercises

### Exercise A — Newly Created Order Returns 404 on GET

A client `POST /orders` receives 201 and `orderId O7`. Immediately afterward, `GET` via a replica returns 404.

**Question:** Can you conclude the order was not written? What API changes prevent users from hitting this error?

**Hint:** No. The replica may not have replayed the `INSERT` yet. Use the primary for post-write `GET`s, return committed state directly from `POST`, or require the replica to reach the watermark/version before returning 404. Avoid long negative-caching of 404s from replicas.

### Exercise B — Two Replicas Return Backward Results

First `GET` hits Replica A and sees order v12. Next `GET` hits Replica B and sees order v11.

**Question:** Which consistency property was violated? How do you fix it?

**Hint:** Monotonic reads were violated for the actor's continuous read session. Carry a `minVersion` token to pick only replicas at v12 or higher, or read primary. Session affinity is an option, provided failover and session state are handled.

### Exercise C — WAL Received but GET Still Stale

A standby's `pg_last_wal_receive_lsn()` passed the commit mark, while `pg_last_wal_replay_lsn()` remains below it.

**Question:** Can the standby serve results satisfying read-your-writes yet?

**Hint:** Not yet. Receiving WAL does not prove it is applied; replay must pass the mark and `SELECT` must run in a fresh snapshot. If the deadline expires, fall back to primary.

### Exercise D — REPEATABLE READ Transaction Holds Snapshot

A read-only transaction on a standby reads order v6. Later the standby replays up to v7, yet the next `SELECT` in the same transaction still returns v6.

**Question:** Did replay fail?

**Hint:** Not necessarily. `REPEATABLE READ` snapshots remain fixed. Verify using a new transaction after replay reaches the milestone.

### Exercise E — "Synchronous" Promise Isn't Enough

The primary waits for Replica A to flush WAL, while `GET` is load-balanced to Replica B which has not applied yet.

**Question:** Does synchronous commit configuration guarantee `GET` sees the new write?

**Hint:** No. A flushing does not mean applied, and B is not necessarily a waited-on standby. Target the exact milestone and replica, or read primary.

### Exercise F — Measuring Lag When Idle

The primary receives no new transactions for an hour. The replica caught up on all WAL. `pg_last_xact_replay_timestamp()` still shows one hour ago.

**Question:** Can you say the replica is one hour behind?

**Hint:** No. That timestamp reflects the last replayed transaction; idle systems generate no new transactions to advance it. Inspect LSNs and replication progress instead.

### Exercise G — Confirming Sales Based on a Replica

A replica reports `available=8` while the primary holds 1. Two concurrent requests each try to buy 1 unit.

**Question:** Is checking the replica sufficient to confirm both orders?

**Hint:** No. The write path must protect invariants with a conditional inventory-decrement `UPDATE` on the authoritative source inside an appropriate transaction. Replicas are only advisory when staleness is acceptable.

### Exercise H — Failover Loses Acknowledged Commits

Primary P ACKed transaction T while standby S lacked WAL for T. P dies permanently and S is promoted.

**Question:** Why does reading the new primary miss T? Which operational factors need evaluation?

**Hint:** Under async replication, S may lack commits ACKed by P; this is post-failover data loss. Inspect RPO, standby selection, WAL archiving, replication policy, fencing, and reconciliation.

### Exercise I — Read-Only Annotation

A service declares `@Transactional(readOnly=true)`, yet connections actually come from `primaryJdbcTemplate`.

**Question:** Does it automatically switch to a replica? What should be tested?

**Hint:** No. The annotation does not change JDBC endpoints. Configure explicit routing/`DataSource`/transaction managers and test connection acquisition timing, propagation, and transaction scopes.

### Exercise J — Fallback Storm

A replica disconnects. All `GET`s immediately fall back to the primary, exhausting primary connections and timing out writes.

**Question:** Does increasing `maximumPoolSize` fix the root cause?

**Hint:** Not necessarily. Apply bulkheads, fallback caps, prioritization, stale caches for tolerant use cases, circuit breakers, and cluster-wide capacity planning.

## 20. Checklist for Deploying Replica Read Paths to Production

- [ ] Identify primary and replicas in current topology; know how leadership shifts on failover.
- [ ] Know whether replication is async or sync and **which milestone** is waited on at ACK.
- [ ] Never equate received/flushed WAL with replay and `SELECT` visibility.
- [ ] Classify use cases into eventual-consistency-tolerant vs. read-your-writes-required.
- [ ] Identify reads that must hit the authoritative source to uphold invariants.
- [ ] Establish clear routing policies: explicit `DataSource`s, transaction managers, and per-request choices.
- [ ] Never assume `@Transactional(readOnly=true)` picks replicas or guarantees latest snapshots.
- [ ] For read-after-write, implement primary routing, version tokens, or topology-aware WAL watermarks.
- [ ] When waiting on watermarks, enforce deadlines, fallbacks, replica pinning, and fresh snapshots.
- [ ] Never blindly compare LSN tokens across failovers/timelines.
- [ ] Account for monotonic reads when load-balancing across replicas at different progress points.
- [ ] Never use a single replica "not found" to conclude a business action did not commit.
- [ ] Define retry/idempotency for lost write ACKs or uncertain commit outcomes.
- [ ] Monitor WAL receive/flush/replay, query latency, replication state, and route fallbacks.
- [ ] Never interpret `pg_last_xact_replay_timestamp` as absolute time lag when idle.
- [ ] Establish policies for replica query conflicts, long-running snapshots, and replay backlogs.
- [ ] Bound primary fallbacks with concurrency limits to protect the write path.
- [ ] Ensure failover runbooks cover fencing, connection pool resets, RPO/RTO, and reconciliation.
- [ ] Test read-after-write, monotonic reads, stale 404s, stale snapshots, and replica outages.
- [ ] Test workloads and latency in production-like environments, not unit tests alone.

**Remember:** a replica can greatly aid read scaling, yet it reflects **its own data progress**. Replica lag is not just a number of seconds on a dashboard: it determines whether a `SELECT` observes a commit the API just confirmed. Reliable Java persistence separates authoritative write ownership, per-use-case read contracts, replay progress, snapshots, failover, and bounded fallback mechanisms.
