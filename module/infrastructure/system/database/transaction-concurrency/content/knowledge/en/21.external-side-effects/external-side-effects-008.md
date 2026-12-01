# Scope of Local Transactions When Reading Through Replicas

A read replica offloads queries from the primary server. An application can route reports, searches, or heavy read queries to a replica while the primary continues accepting writes. However, a transaction running on a replica controls only the reads and snapshots provided by that replica itself. It does not automatically extend its ACID scope to the primary, lock data on the primary, or guarantee that the replica has applied all recent commits.

This is essential to understand when an application writes to the primary and reads through replicas. A read-only transaction can be internally consistent according to the replica database's isolation level while still seeing older data than the primary due to replication lag. If multiple statements are routed to different replicas, the application can even observe time moving backward or causal inconsistencies.

To use replicas properly, clearly define transaction scope, when data is received versus replayed, the consistency level required by the business, and read routing rules. For flows needing read-your-writes or causal consistency, you may need to read from the primary, pin the read session to the same replica, or wait for the replica to catch up to a specific replication position.

## 1. How Do Primary and Read Replicas Work?

In a primary-replica architecture, the primary is where data changes are accepted. Changes are streamed to one or more replicas via the DBMS's replication mechanism.

```text
                   Application
                       |
             +---------+---------+
             |                   |
         Write data          Read data
             |                   |
             v                   v
        +----------+       +-------------+
        | Primary  | ----> | Read replica|
        +----------+       +-------------+
             |              ^
             |              |
             +---- log -----+
                replication
```

The primary records changes in a log or corresponding replication store. The replica receives the data and then applies/replays those changes to its local copy. Depending on the product, transmission and application can happen almost immediately or with noticeable delay.

Common terms:

- **Replication lag:** the gap between the committed state on the primary and the state applied on the replica.
- **Received position:** the log position the replica has received.
- **Applied/replayed position:** the log position the replica has applied to query-visible data.
- **Read replica:** a copy typically configured to serve read queries; many systems forbid direct business writes on replicas.
- **Primary commit:** the point when a write transaction's commit is confirmed on the primary per DBMS semantics and replication configuration.

The fact that a replica has received a log does not necessarily mean read queries can see that change yet. In many systems, the replica must replay/apply the log before changes become visible to queries. Therefore, distinguish log transport lag from log apply lag.

## 2. What Is the Scope of a Local Transaction on a Replica?

A transaction opened on a replica creates a read and isolation scope on that specific database instance. Example:

```sql
BEGIN READ ONLY;

SELECT balance
FROM account
WHERE account_id = 42;

SELECT status
FROM orders
WHERE customer_id = 900;

COMMIT;
```

This transaction ensures the read statements obey the isolation level configured on the replica. Yet its scope remains the data the replica has already received and applied, plus the snapshot the engine exposes to the transaction.

A local transaction on a replica **does not automatically**:

- Read commits that occurred on the primary but have not yet been replayed by the replica.
- Lock rows or block transactions on the primary from modifying the same data.
- Form an atomic transaction spanning both the primary and the replica.
- Force other replicas to see the exact same snapshot.
- Guarantee the next statement on another replica sees at least the data read on the current replica.
- Provide read-your-writes after a write on the primary if the replica has not caught up.

Thus, a local transaction only protects consistency within the scope it controls. If the business needs to coordinate a primary write with a subsequent replica read, the application needs a separate routing or synchronization protocol.

### 2.1. A Local Transaction Is Not a Distributed Transaction

A read transaction on a replica is not a distributed transaction between the primary and the replica. There is no coordinator committing/rolling back across multiple database instances. If an application executes:

1. `UPDATE` on the primary and commit.
2. Open a read transaction on a replica.
3. Read a row related to the change just written.

the first and last steps do not belong to the same ACID transaction. The replica may not have applied step 1's change yet when step 3 runs.

If a workflow genuinely requires an atomic commit across multiple independent databases, use a distributed transaction design or another coordination model. Reading from a replica does not create that guarantee by itself.

## 3. Replication Lag Causes Transactions to Read Stale Data

Suppose account 42 initially has a balance of 100. T1 writes on the primary, raising the balance to 120, and commits. While the log has not yet been replayed on the replica, T2 reads via the replica:

```text
Time ----------------------------------------------------------------->

Primary:
  T1 UPDATE balance = 120
  T1 COMMIT

Replication:
  T1's log sent --------------------------> replica replays

Replica:
  T2 SELECT balance = 100
                                          T3 SELECT balance = 120
```

T2 is not necessarily reading incorrectly with respect to its local transaction. T2 accurately reads the state the replica provides at that instant. The issue is simply that the replica has not caught up to the primary.

This is often acceptable for eventually consistent data such as analytics metrics, dashboards, or certain listing pages. However, it can cause business errors if the application reads right after writing to confirm an order, verify a new balance, check updated permissions, or decide whether to permit a subsequent action.

## 4. Receiving Logs and Replaying Logs Are Two Distinct Milestones

A replica may have already received replication data without having finished applying it. Only once the engine has replayed/applied up to the necessary position can queries observe the corresponding change.

```text
Primary commit position:       LSN/GTID = P
Replica received position:     LSN/GTID = R
Replica applied position:      LSN/GTID = A

If A has not reached the position of commit P,
queries on the replica may not yet see that change.
```

The exact names and meanings of these positions differ across DBMSs. Some systems expose separate receive, redo/apply, or replay positions. When implementing read-after-write, wait on the milestone reflecting applied data, not merely log arrival.

Replication lag is also not just a single time number. It can be measured in elapsed time, un-replayed log bytes, unapplied transactions, or log position distance. A low lag reading at check time does not guarantee the replica will stay caught up for the very next query.

## 5. Transaction Snapshots and Replication Replay

There are two independent reasons a transaction reads stale data:

1. The replica has not yet applied the commit from the primary.
2. The transaction acquired an older snapshot and keeps reading against that snapshot, even after the replica replays newer data following the transaction's start.

Conceptual example:

```text
T1 on replica: BEGIN; takes snapshot S1; reads balance = 100
Primary:       UPDATE balance = 120; COMMIT
Replica:       replays change balance = 120
T1 on replica: SELECT again in the same snapshot S1
               may still see balance = 100
T1 ends
New T2 on replica: BEGIN; reads balance = 120
```

Exact behavior depends on the DBMS and isolation level. Under snapshot isolation or MVCC Repeatable Read, a transaction may hold a stable snapshot. Under Read Committed, each statement usually gets a fresh snapshot, yet still sees only changes the replica applied before that statement acquired its snapshot.

Therefore, if you need to see a newer commit, waiting for replication lag to drop is not enough while an old read transaction remains open. You may have to close the old transaction and start a new transaction after the replica has replayed up to the required position.

## 6. Local Isolation Levels Do Not Create Cluster-Wide Freshness

An isolation level governs how a transaction's reads and writes interact with other transactions inside the same database instance. It does not turn a replica into an instantaneous synchronous copy of the primary.

| Isolation/read mode | Guarantee on replica | What it does not automatically guarantee |
|---|---|---|
| Read Committed | Each statement reads under a fresh replica snapshot/visibility rule | Does not guarantee the replica applied all recent primary commits |
| Repeatable Read / Snapshot | Reads inside the transaction can use a stable snapshot | Does not auto-refresh the snapshot when the replica replays more logs |
| Serializable | Local transaction schedule is protected per the DBMS's Serializable semantics | Does not create a serializable transaction across primary and replica |
| Read-only transaction | Prevents or restricts writes in the transaction per the DBMS | Does not guarantee read data is the latest on the primary |

A Serializable transaction on a replica can still execute entirely against a state older than the primary. Serializable protects relationships among transactions controlled by that engine; it is not synonymous with linearizability or global latest-read across the cluster.

## 7. Read-Your-Writes: Reading Back Data Just Written

Read-your-writes requires that after a client writes successfully, it sees that change in its subsequent reads. This is a common user interface expectation:

1. A user updates their shipping address.
2. The API writes the new address to the primary and returns success.
3. The detail page reloads from a read replica.
4. The replica has not yet replayed the change, so the page shows the old address.

The user may think the update was lost even though the primary committed.

Common ways to preserve read-your-writes:

- After writing, route related reads to the primary for a time window or until the replica catches up.
- Attach a replication position/token to the write result and read only from a replica that has replayed at least to that position.
- Use sticky routing so a user's session continues reading from a node able to satisfy the required consistency; sticky routing alone is insufficient if that node still lags.
- Return newly written data directly from `RETURNING` or the confirmed object, if the workflow does not need to re-read everything from the database.

### 7.1. Reading from the Primary After Writing

This is simple and semantically strong: any read needing confirmation of a recently committed change is sent to the primary. Since the primary is where the commit was confirmed, no replication wait is needed.

The downside is increased load on the primary, potentially forfeiting read replica offloading benefits. You can selectively route read-after-write flows or freshness-critical data to the primary while keeping reporting queries on replicas.

### 7.2. Waiting for the Replica to Replay to the Commit Position

Another approach is capturing the commit position on the primary and waiting for the replica to apply at least up to that position before reading. Implementation depends on the DBMS:

- PostgreSQL can use LSNs and replay-position inspection functions.
- MySQL can use GTIDs and functions waiting for a transaction GTID to execute on the replica.
- Other platforms may provide commit tokens, log sequences, or equivalent sync APIs.

Read only after the wait condition confirms the position is **replayed/applied**. On timeout, the application must fall back to the primary or return an unavailable status, depending on the API contract.

## 8. PostgreSQL Example: Tracking Replay Position

PostgreSQL physical streaming replication uses WAL and LSNs (Log Sequence Numbers). After a write transaction commits on the primary, the application or routing layer can obtain a relevant WAL position and check how far the replica has replayed.

On the primary, after the write transaction commits, you can obtain the current WAL position:

```sql
SELECT pg_current_wal_lsn();
```

On the standby, inspect the replayed WAL position:

```sql
SELECT pg_last_wal_replay_lsn();
```

Two LSNs can be compared using PostgreSQL's LSN comparison:

```sql
SELECT pg_last_wal_replay_lsn() >= '0/16B6A20'::pg_lsn AS replayed;
```

The value `'0/16B6A20'` is just an example. In production, the position to wait for must be a token tied to the commit that needs to be read, obtained and propagated via an appropriate protocol; do not grab an arbitrary LSN and assume it is the exact commit position of the request.

A high-level flow:

```text
1. Write transaction on primary.
2. COMMIT succeeds.
3. Capture/receive corresponding commit position.
4. Select a replica.
5. Poll or wait until replay position >= commit position.
6. Start a new read transaction on that replica.
7. On timeout, fall back to primary or return appropriate result.
```

Do not open a snapshot transaction on the replica before waiting for replay and hold that transaction across the wait. When starting the read transaction, ensure the snapshot is created after the replica has caught up to the required position.

### 8.1. Synchronous Replication and `remote_apply`

In PostgreSQL, synchronous replication supports multiple acknowledgment levels. In some modes, the primary waits for the standby to receive or write WAL, without guaranteeing the standby has replayed it and made it visible to queries. `synchronous_commit = remote_apply` makes the primary wait for synchronous standbys to apply the transaction before confirming commit per configuration semantics.

This narrows the read-after-write lag window for participating synchronous standbys, at the cost of latency and dependency on synchronous standby availability. It does not mean every replica in the cluster has applied the change; only standbys counted by the relevant configuration participate in that guarantee.

## 9. MySQL Example: Waiting for GTID Execution

MySQL replication can use GTIDs (Global Transaction Identifiers) to identify executed transactions. On a replica, you can wait for a specific GTID to execute using `WAIT_FOR_EXECUTED_GTID_SET`:

```sql
SELECT WAIT_FOR_EXECUTED_GTID_SET('source_uuid:transaction_number', 5);
```

The GTID string in the example is a placeholder; the application must obtain the actual GTID of the transaction to wait for through mechanisms supported by the deployment platform. Return values and timeout behavior must be handled according to your MySQL version's documentation.

In MySQL semisynchronous replication, the primary may receive confirmation that a replica received and wrote the relay log, yet that does not necessarily mean the transaction has been applied to tables and become visible to reads. If read-after-write on a replica is required, wait for the appropriate executed/applied state.

## 10. Monotonic Reads and Reading Across Multiple Replicas

Read-your-writes requires a client to see its own changes. Another requirement is **monotonic reads**: once a client has seen a version of data, subsequent reads must never revert to an older version.

Suppose there are two replicas:

```text
Primary:       balance = 120
Replica A:     balance = 120  [replayed]
Replica B:     balance = 100  [lagging]

Request 1 -> Replica A -> reads 120
Request 2 -> Replica B -> reads 100
```

The user sees the balance drop from 120 back to 100 even though no transaction reduced the balance. This is a stale/backward read caused by a load balancer routing requests across replicas with differing replay progress.

Sticky routing to the same replica reduces backward reads from node switching, yet does not guarantee read-your-writes if that replica lags behind the primary. If a replica fails over or the client shifts to another node, a token/position mechanism is needed to preserve consistency.

### 10.1. Causal Consistency

Causal consistency requires a subsequent read to observe changes causally related to an earlier operation. For example, after a user creates an order and opens that order's detail page, the detail page must see the newly created order.

A common pattern is passing a causal token or commit position from the write operation to the read operation. The router selects a replica that has applied at least that position. If no replica qualifies, the router can read from the primary or wait up to a bounded limit.

Causal consistency is stronger than simply pinning a session to one replica. It binds the read requirement to a concrete data milestone produced by the preceding operation.

## 11. Reading Multiple Tables in the Same Transaction on a Replica

A read-only transaction may need data from multiple tables to produce a coherent business view. Example:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT *
FROM orders
WHERE order_id = 500;

SELECT *
FROM order_items
WHERE order_id = 500;

SELECT *
FROM payments
WHERE order_id = 500;

COMMIT;
```

If the replica database supports snapshot isolation for transactions, the statements observe a locally consistent snapshot. This prevents reading the order header in one state and then reading items in a different state because the replica kept replaying logs between statements.

Still, that snapshot can be older than the primary. Consistency across the three tables on the replica does not mean the replica has applied the primary's latest commit.

Under Read Committed, each statement can observe a newer replay point than the prior statement. This can cause two statements in the same transaction to see different states if the replica applies logs while the transaction is running, depending on the DBMS and isolation semantics. If you need a stable local snapshot across multiple statements, choose an appropriate isolation level and verify engine support.

## 12. Long Transactions on Replicas and Replay Conflicts

A long-running read query on a replica can interfere with replaying changes needed to keep the replica up to date. Some DBMSs must choose between letting the read query continue and applying changes from the primary.

In PostgreSQL hot standby, replaying certain cleanup or structural changes can conflict with a snapshot held by a standby query. Depending on settings like `max_standby_streaming_delay` and `hot_standby_feedback`, PostgreSQL may pause replay, cancel the standby query, or send feedback so the primary retains certain tuple versions longer.

Trade-offs:

- Give read queries more time: reports can finish, but standby lag increases.
- Prioritize replay: the standby stays closer to the primary, but long read queries may be cancelled.
- Enable feedback: reduces query cancellation conflicts, but the primary may retain old tuples longer and increase bloat.

This is a concrete example of a local transaction on a replica impacting replication progress. It does not take write locks on the primary in the usual way, yet the standby query's snapshot alters how the system handles cleanup/replay.

Do not hold read transactions open longer than necessary. For heavy reports, consider batching, using a dedicated snapshot/reporting replica, or shaping workloads to prevent prolonged replication lag growth.

## 13. Read Replicas Are Usually Read-Only

Many read replicas are configured to reject business write operations. For instance, PostgreSQL hot standbys allow only read queries in standby mode; MySQL replicas commonly enable `read_only` or `super_read_only`; SQL Server readable secondaries in an Availability Group serve read workloads per configuration.

Applications should not assume they can run normal read/write transactions on a read replica. If a flow needs to write, route that operation to the primary or designated writer node.

Some multi-primary or distributed database architectures allow writes on multiple nodes, but those are a different model from traditional read replicas. Understand the specific conflict resolution and transaction semantics of such systems.

### 13.1. What Good Are Read-Only Transactions?

Declaring a transaction read-only helps the DBMS validate read-only intent, apply optimizations, or reject invalid write operations. PostgreSQL example:

```sql
BEGIN READ ONLY;

SELECT count(*)
FROM orders
WHERE created_at >= current_date;

COMMIT;
```

`READ ONLY` is not a promise of the freshest data. It only restricts the kinds of operations permitted inside the transaction per DBMS rules.

## 14. Routing Reads Based on Consistency Requirements

Not every query requires the same level of freshness. You can classify read paths:

| Operation type | Typical consistency needed | Suggested routing |
|---|---|---|
| Reading right after create/update | Read-your-writes | Primary or a replica replayed up to commit token |
| Viewing balance, quota, or transaction-deciding state | Latest data per business requirement | Primary or an explicit consistency-token mechanism |
| Aggregate dashboards tolerating a few seconds delay | Bounded eventual consistency | Read replica with lag monitoring |
| Large historical reports | Consistent snapshot at a point in time | Reporting replica/warehouse with appropriate transaction snapshot |
| Causally linked sequence of reads | Causal/monotonic reads | Sticky session combined with commit token or wait-for-replay |
| Non-critical reads tolerating staleness | Eventual consistency | Any healthy replica within acceptable lag threshold |

A router can apply a policy like:

```text
if request.requires_read_your_writes:
    if replica_can_replay(commit_token) within deadline:
        route_to_that_replica
    else:
        route_to_primary
else if request.accepts_staleness and replica_lag < threshold:
    route_to_healthy_replica
else:
    route_to_primary_or_consistent_read_path
```

This is illustrative pseudocode. A real policy must factor in replica health, geographic region, deadlines, failover, primary cost, and how commit tokens are obtained.

## 15. A Transaction Must Never Switch Replicas Mid-Flight

If a transaction opens on replica A and the router sends the next statement to replica B, transaction semantics break down. Connections, transaction state, locks, and snapshots belong to a specific database session.

Example of what not to do:

```text
Statement 1 -> Replica A -> BEGIN / read order header
Statement 2 -> Replica B -> read order items
Statement 3 -> Replica A -> read payment
```

This is not a unified local transaction. Each connection/node has its own transaction state; the application can stitch together pieces of data from different replication states.

Once a transaction begins, the router must pin the entire connection/transaction to the same database node until commit/rollback. If switching nodes is required due to failover, the old transaction must generally be treated as failed and retried per appropriate rules, not resumed halfway on a new node.

Even when all statements hit the same replica, under Read Committed the snapshot can still advance between statements per DBMS semantics. If the business needs one consistent snapshot across multiple statements, use the corresponding isolation level.

## 16. Failover and Open Read Transactions

If the replica serving a transaction is promoted to primary or removed from the cluster, the current connection may drop. A local read transaction does not automatically resume on a new node because its snapshot and session state belonged to the old node.

The application needs to:

- Handle connection errors and determine whether the transaction completed.
- For read-only transactions, typically open a new transaction on a newly routed node and rerun the query.
- For write operations, require idempotency or verify commit outcomes if ambiguous.
- Never assume the new node has the exact same replay position or snapshot as the old node.
- After failover, re-verify cluster topology and writer/reader roles before routing further traffic.

A promotion can turn a node into the new primary while remaining replicas are still synchronizing to the new topology. The router must update node roles and read-after-write policies according to the new cluster state.

## 17. Common Misconceptions

- **A transaction on a replica sees every primary commit.** The replica may not have received or replayed the logs yet.
- **Receiving WAL/binlog means queries can read it immediately.** Receiving and applying/replaying are distinct milestones.
- **Serializable on a replica means cluster-wide serializability.** It only protects transactions within the scope of that engine and the data that node controls.
- **Refreshing or re-querying always shows new data.** The transaction's snapshot may still be old.
- **Sticky routing automatically guarantees read-your-writes.** The same replica can still lag behind the primary; waiting on a commit position is needed if guaranteed freshness is required.
- **Synchronous replication always means replicas serve commits immediately.** Semantics depend on acknowledgment mode; some modes wait only for log receipt/write, not apply.
- **A transaction can span multiple replicas like a single connection.** Transaction state and snapshots belong to one node/session; never switch nodes mid-transaction.
- **Read-only means the latest data.** Read-only only restricts writes; it says nothing about freshness.
- **Reading from replicas is always free and never affects the primary.** Long queries can stall replay or cause cleanup conflicts depending on the DBMS.

## 18. Procedure for Investigating Stale Data on Replica Reads

When users report they just updated data but subsequent reads still show the old value, check in order:

1. **Which node received the write?** Confirm the write transaction actually committed on the primary.
2. **Which node served the read?** Log the actual endpoint/replica chosen by the router.
3. **How far has the replica received logs?** Check receive position or equivalent replication status.
4. **How far has the replica applied/replayed?** Compare against the commit position of the transaction to be read.
5. **When did the read transaction start?** An older snapshot may still see old data even if the replica caught up afterward.
6. **Did statements switch replicas?** Check connection pinning and load balancer behavior.
7. **What is the isolation level?** Determine whether snapshots are per-statement or per-transaction.
8. **Is there an application or ORM cache?** Distinguish replica staleness from identity-map/cache staleness.
9. **Are there long queries or replay conflicts?** Check standby query cancellations, lag, and feedback/delay settings.
10. **What are the business requirements?** Determine whether eventual consistency is acceptable or read-your-writes/causal reads are mandatory.

Log database role/node, replication tokens, transaction start times, and routing decisions in enough detail to diagnose issues. Avoid logging sensitive data or credentials.

## 19. Designing APIs to Express Consistency Needs

An API can clearly distinguish reads that tolerate staleness from reads that need confirmation of a recent commit.

For example, a post-write response can return a consistency token:

```json
{
  "accountId": 42,
  "balance": 120,
  "consistencyToken": "<commit-position-or-opaque-token>"
}
```

The client sends the token on subsequent reads:

```http
GET /accounts/42
Consistency-Token: <commit-position-or-opaque-token>
```

The router can wait for a replica to satisfy the token or route to the primary. Tokens should be generated/interpreted by a trusted database or service layer; do not let clients supply arbitrary replication positions.

A simpler option is having the write response return the fresh representation directly from the primary. The client can render the newly confirmed result without immediately re-querying a replica. Subsequent reads still require an appropriate consistency policy.

## 20. Key Takeaways

- A local transaction on a read replica controls only the snapshot and isolation on that node; it does not create an ACID transaction across primary and replica.
- A replica can trail the primary due to replication lag; distinguish received logs from replayed/applied logs.
- Local isolation levels do not guarantee cluster-wide freshness. Serializable on a replica is not global serializability.
- An existing snapshot can keep showing old data even if the replica replays more commits while the transaction remains open.
- Read-your-writes requires routing to the primary, waiting for a replica to reach a commit position, or using a consistency token.
- Monotonic reads and causal consistency can break when requests bounce across replicas with differing lag.
- Keep an entire transaction on the same connection/node; never route individual statements of one transaction to different replicas.
- Synchronous replication has multiple acknowledgment levels; only certain modes wait for apply/replay before confirming commit.
- Long read transactions can delay replay or be cancelled depending on the DBMS; monitor lag and standby conflicts.
- When investigating stale reads, inspect writer/reader nodes, commit position, replay position, transaction snapshot, router, and caches.

A read replica boosts read query capacity, yet every transaction running on it can only guarantee what that node and its isolation level control. Explicitly classify which queries accept eventual consistency and which require read-your-writes or causal consistency, then route or wait for replay accordingly. Doing so lets your application leverage replicas without mistaking local consistency for the latest cluster-wide state.
