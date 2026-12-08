# Distinguishing Replica Consistency from Transaction Isolation

A distributed database may store the same data across multiple replicas to improve fault tolerance and scale reads. At the same time, multiple transactions can run concurrently and read or update overlapping data. These two mechanisms raise two distinct questions:

- **Replica consistency:** in what order do replicas observe and apply writes? Will an acknowledged write appear when a client reads from another replica?
- **Transaction isolation:** to what degree are concurrent transactions allowed to observe one another's effects? Can a transaction see uncommitted data, read twice and get different results, or produce a state violating business rules?

These two guarantees are related yet independent. A system can replicate data very consistently and still permit anomalies caused by weak transaction isolation. Conversely, a single primary can execute transactions at Serializable isolation while a client reading from a lagging replica still sees stale data. To evaluate database behavior accurately, you must examine both the inter-replica consistency model and the transaction isolation level.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects replication, time, concurrency, MVCC, and data reliability. We will distinguish replica consistency models, SQL isolation levels, common anomalies, linearizability, and serializability, then apply them to read/write routing, distributed transactions, and system testing.

## 1. Two Guarantee Layers, Two Questions

Imagine a database with primary P and two replicas R1 and R2:

~~~text
                  +----> Replica R1
Client -> Primary P
                  +----> Replica R2

Transaction concurrency: multiple clients concurrently reading/writing on P
Replication: changes from P propagate to R1 and R2
~~~

When two clients concurrently update a balance on P, transaction isolation determines how they can see and overwrite each other's changes.

Once a transaction commits on P, replication consistency determines when R1 and R2 receive the changes, the order they apply them, and whether a client reading from R2 sees the newly acknowledged write.

Example:

1. Transaction T1 updates balance from 100 to 80 and commits on P.
2. P acknowledges the commit to the client.
3. R2 has not yet received the new log.
4. A client sends a read query to R2 and receives 100.

This may simply be replica lag; it does not prove transaction isolation on P is broken. If T1 and T2 on P can interleave reads/writes in a way that breaks an invariant, that is a separate isolation question.

## 2. The Word "Consistency" Has Multiple Meanings

The term **consistency** appears in several different contexts:

| Phrase | Meaning |
|---|---|
| ACID consistency | A transaction moves the database from one invariant-satisfying state to another invariant-satisfying state, provided application logic and constraints are properly defined |
| Replica consistency | Replicas maintain relationships and observation orders over data according to a defined model |
| Strong consistency | Umbrella term usually indicating a strong read/write guarantee; specify linearizability, sequential consistency, or exact semantics |
| Eventual consistency | If writes stop and communication continues, replicas will eventually converge |
| Transaction isolation | Rules governing how concurrent transactions observe and affect one another |

ACID consistency does not mean replica consistency. ACID consistency is about data invariants before and after a transaction; replica consistency is about relationships among copies. Transaction isolation is another ACID property, controlling concurrent interaction.

When documentation claims a database has "strong consistency," ask: strong in what sense, for which read/write operations, across which replicas, and under what failure conditions?

## 3. Replication: How Is Data Copied?

Replication maintains multiple copies of data or logs to increase availability, read throughput, and recoverability.

### Primary-Replica (Leader-Follower)

One primary receives writes and ships changes to replicas:

1. Clients send transactions to the primary.
2. The primary executes the transaction and produces log records.
3. Logs are sent to replicas.
4. Replicas receive, persist, or apply logs per policy.
5. Replicas serve reads per routing and consistency policies.

This model simplifies write ordering because one primary establishes order for the data scope it manages. It does not automatically ensure every replica read is up to date; that depends on replication mode and read policy.

### Multi-Leader

Multiple nodes can accept writes. Mechanisms are needed to partition data, establish order, or resolve conflicts. If two leaders update the same object during a partition, the system can create diverging versions.

### Leaderless / Quorum Replication

Clients can read/write across multiple replicas. The system uses quorums, versioning, or reconciliation to determine outcomes. Quorums can improve the chance of reading recent writes, though R/W settings, membership, versioning, and conflict resolution must be evaluated together.

## 4. Synchronous vs. Asynchronous Replication

A critical distinction is when the primary acknowledges commit relative to when replicas receive or durably store the log.

| Mode | General behavior | Trade-off |
|---|---|---|
| Asynchronous replication | Primary can acknowledge commit before replicas receive the log | Lower latency, but replicas can lag and failover may lose recent writes |
| Synchronous replication | Commit waits for one or more replicas to acknowledge per config | Reduces risk of losing acknowledged data, at the cost of higher latency and connectivity dependence |

Even the word "synchronous" needs clarification of what ACK means:

- Replica received bytes into RAM.
- Replica wrote log to the OS page cache.
- Replica flushed log to durable storage.
- Replica applied log to data pages.

Systems may require replicas only to flush logs, not apply them to data pages, before confirming durability. Hence replication lag can be measured across stages: received, flushed, replayed/applied.

Synchronous replication does not automatically provide high transaction isolation. It primarily changes commit conditions and replica log durability.

## 5. Consistency Models Across Replicas

Each model defines what clients are permitted to observe when reading/writing across replicas.

### Linearizability

A read/write operation is treated as occurring at a single instant between its start and completion. If a write completes before a read begins, the read must see that write or a newer one in linear order.

Linearizability preserves real-time order of completed operations. It is typically the target for systems requiring a unified latest view per object.

### Sequential Consistency

Results are equivalent to some sequential order of operations, preserving each process's operation order. Yet the global order need not respect real-time relationships across different clients.

Thus, linearizability is stronger than sequential consistency due to the real-time order requirement.

### Causal Consistency

Causally related operations must be observed in causal order at all replicas. Unrelated concurrent operations may be observed in different orders across replicas.

For example, if a user publishes a post and someone comments on it, a replica should not show the comment before showing the original post. Two independent posts may appear in different orders.

### Eventual Consistency

If new writes stop and replicas keep communicating, they will converge to the same state per the system's merge rules. While converging, clients can read differing values from different replicas.

Eventual consistency does not specify exact lag bounds and does not automatically ensure updates merge cleanly per business rules. Conflict resolution and durability must be understood separately.

### Bounded Staleness

The system allows replicas to lag while bounding staleness by time, version count, or log position. For example, a read returns data stale by at most a configured interval, provided the system actually enforces and guarantees that bound.

## 6. Session Guarantees

Some systems offer per-client-session guarantees, weaker than global linearizability yet practical for application experience:

- **Read-your-writes:** after a client writes successfully, subsequent reads in the same session see that write.
- **Monotonic reads:** a session does not regress to an older version after observing a newer one.
- **Monotonic writes:** writes within a session are applied in session order.
- **Writes-follow-reads:** a subsequent write does not precede operations the session read and depended upon.

These can be implemented via session affinity, version tokens, causal metadata, or routing to the primary. They do not automatically ensure every client immediately sees the exact same state.

## 7. Replica Lag and Read-After-Write

Replica lag is the gap between log or data state on the primary and a replica. It can be measured by:

- Time delay.
- Bytes of unreceived log.
- Unflushed LSN/offset.
- Unreplayed/unapplied LSN/offset.
- Number of unapplied transactions.

Example:

~~~text
Primary:  LSN 500 --------------------> LSN 560
Replica:  LSN 500 ------> LSN 530
                         |
                         +-- missing 30 log units
~~~

A client who updates their profile on the primary and then reads from a replica may see the old profile. This is a read-after-write inconsistency if the application expects users to immediately see their own changes.

Common mitigations:

1. Route reads to the primary for a window after a write.
2. Return a session token / LSN with the write response; replicas serve reads only after replaying at least that position.
3. Use session affinity so a session reads from a sufficiently fresh replica.
4. Render pending state or client-cached data until the replica catches up.

Do not sleep for a fixed delay and assume the replica caught up. Check replication position or use the database's consistency-token API.

## 8. Read/Write Quorums and Limits of the R + W Formula

In an N-replica system, some designs configure:

- W: replicas required to acknowledge a write.
- R: replicas queried on a read.

The arithmetic condition `R + W > N` makes read and write quorum sets intersect under a fixed replica configuration. `W > N/2` also ensures any two write quorums intersect.

However, intersection alone does not guarantee linearizability. You still need:

- A rule to identify the newest version.
- Concurrent write and conflict handling.
- Handling for failed replicas or membership changes.
- Read repair or anti-entropy.
- Commit and durability rules.
- An algorithm enforcing write order when strong consistency is needed.

Quorums are a protocol building block, not a simple arithmetic substitute for protocol correctness.

## 9. What Is Transaction Isolation?

A transaction is a group of read/write operations processed by a database as one logical unit. When multiple transactions execute concurrently, the database must govern how they see each other's changes.

**Transaction isolation** defines the degree of separation among concurrent transactions. The goal is to prevent execution schedules that produce invalid or unpredictable states while allowing concurrency for throughput.

For example, two transactions both read an inventory count of 1:

- T1 checks stock > 0 and creates an order.
- T2 also checks stock > 0 and creates an order.
- Both decrement inventory.

Without proper conflict control, both can sell the last unit. This is a concurrency/isolation issue, even if everything runs on a single primary with no replication involved.

## 10. Common Anomalies

### Dirty Read

Transaction T2 reads data written by T1 before T1 commits. If T1 rolls back, T2 has read a value that never became committed state.

~~~text
T1: UPDATE balance = 50
T2: SELECT balance -> 50
T1: ROLLBACK
~~~

T2 saw uncommitted data.

### Non-Repeatable Read

T1 reads the same row twice, and between the two reads T2 updates and commits that row. T1 observes two different values.

### Phantom Read

T1 queries a set of rows matching a predicate. T2 inserts or deletes rows matching that predicate and commits. When T1 reruns the query, the result set changes.

### Lost Update

Two transactions read the same value, compute independently, and write back. The later write overwrites the earlier transaction's update.

### Write Skew

Two transactions read the same snapshot and update different rows, yet combining both changes violates a shared invariant.

For example, doctors A and B are both on call, and a rule requires at least one doctor on call. T1 reads both on call and takes A off call; T2 reads the same snapshot and takes B off call. Because they update different rows, both can commit under snapshot isolation, leaving nobody on call.

### Read Skew

A transaction reads related values at inconsistent points in time—for example, reading account A before a transfer and account B after the transfer, causing the temporary sum to mismatch.

Exact anomalies depend on the database, isolation level, and implementation. Identically named isolation levels can differ across database engines.

## 11. Common Isolation Levels in SQL

SQL defines standard isolation levels, though databases implement them using locking, MVCC, or a hybrid.

| Level | General guarantee | Anomalies that may still occur |
|---|---|---|
| Read Uncommitted | Can read uncommitted data | Dirty reads and other anomalies |
| Read Committed | Each statement reads committed data as of read time | Non-repeatable reads, phantoms, and lost updates depending on implementation |
| Repeatable Read | Read rows remain consistent within the transaction per DB semantics | Phantoms or write skew may remain depending on DB |
| Snapshot Isolation | Transaction reads from a consistent snapshot; many implementations detect write-write conflicts on the same row | Write skew and certain serialization anomalies can still occur |
| Serializable | Outcome equivalent to a serial order of transactions | Database may abort/retry transactions to preserve equivalence |

This table is a high-level summary and does not replace specific documentation for PostgreSQL, MySQL/InnoDB, SQL Server, Oracle, or other engines.

### Read Committed

Each statement generally sees data committed before the statement started or per statement snapshot. Two SELECTs in the same transaction can see different versions if another transaction commits in between.

### Repeatable Read

Aims to ensure rereading the same data within a transaction sees a stable version per the DBMS's semantics. Phantom and write-skew behavior varies by engine.

### Serializable

The database ensures concurrent transactions produce results equivalent to some serial execution schedule. Mechanisms may use locks, conflict detection, or dependency tracking. Transactions may abort, requiring applications to retry the entire transaction upon serialization failures.

## 12. MVCC and Snapshots

**Multi-Version Concurrency Control (MVCC)** retains multiple versions of a row so readers can read an appropriate snapshot while writers create new versions.

Example:

~~~text
Row account_1:
  Version v1: balance = 100, visible to older snapshot
  Version v2: balance = 80, committed later

Transaction Tread started before v2 commit -> may read v1
Transaction Tnew started after v2 commit  -> may read v2
~~~

MVCC reduces reader-writer blocking across many workloads. However, MVCC does not automatically make all transactions Serializable. Snapshot isolation can allow write skew; Serializable typically requires extra dependency checks or another mechanism.

**Snapshot Isolation (SI)** generally assigns a transaction a consistent snapshot at its start (or an engine-defined snapshot point). Transactions read concurrently from their own snapshots; when two transactions write the same row, many implementations detect the conflict and abort one. Yet if they write different rows while relying on a shared invariant, both can commit and cause write skew. SI is therefore stronger than Read Committed for many repeated-read cases, yet not equivalent to Serializable.

MVCC inside a single database also differs from replication: multiple versions serving transaction snapshots are a concurrency control mechanism; multiple replicas holding copies of data are a data distribution mechanism.

## 13. Serializability and Linearizability Are Not the Same

Both terms concern ordering, yet they protect different things:

| Property | Unit ordered | Key requirement |
|---|---|---|
| Serializability | Transactions | Outcome equivalent to some serial order of transactions |
| Linearizability | Read/write operations on an object | Each operation takes effect between invocation/response and respects real-time order |
| Strict serializability | Transactions | Serializability plus preserving real-time order across transactions |

A single-node database can offer Serializable transactions without having replicas. A linearizable replication system still needs transaction semantics; linearizability of individual operations does not automatically make a multi-step transaction Serializable unless the transaction is governed by an appropriate protocol.

Strong replica consistency and strong transaction isolation may both be required, yet neither substitutes for the other.

## 14. Two Orthogonal Axes: Replica Consistency and Transaction Isolation

Database behavior can be viewed along two axes:

| | Weak isolation | Strong isolation |
|---|---|---|
| Weak replica consistency | Transactions can hit anomalies and replicas can return stale/divergent data | Single-node transactions may be Serializable, yet reads from lagging replicas can still be stale |
| Strong replica consistency | Replicas coordinate read/write ordering well, yet concurrent transactions can still trigger anomalies per isolation level | Both replica ordering and transaction interactions are strongly controlled |

Concrete examples:

- **Strong replicas, weak isolation:** primary and replicas follow an identical commit order, yet the database runs Read Committed and two transactions can hit lost updates if the app uses unprotected read-modify-write.
- **Strong isolation, weak replicas:** transactions on the primary run Serializable, yet the app reads from an async replica and sees stale state relative to a just-completed commit.
- **Both strong:** transactions run under Serializable / strict serializable semantics and distributed reads/writes obey linearizable or declared strong guarantees.
- **Both weak:** clients can observe both stale replica data and transaction concurrency anomalies.

You cannot infer one axis from the other.

## 15. Example 1: A Lagging Replica Is Not a Dirty Read

Suppose:

1. T1 updates customer name from Lan to Linh.
2. T1 commits on the primary.
3. Replica R1 has not yet replayed the new log.
4. A client reads from R1 and receives Lan.

This is a stale read caused by replication lag. The value Lan was a previously committed version; it is not uncommitted data.

A dirty read is when a client observes an uncommitted change that may later roll back. The two phenomena have different causes:

| Phenomenon | Origin | Example |
|---|---|---|
| Stale read | Replica has not received/applied the newer version | R1 returns Lan after primary already committed Linh |
| Dirty read | Isolation permits seeing uncommitted data | T2 sees Linh before T1 commits; T1 then rolls back |

## 16. Example 2: Strong Replicas Do Not Prevent Write Skew

Suppose a database uses synchronous replication so every replica receives the exact same commit history in consistent order. Yet the transaction engine uses Snapshot Isolation.

Two transactions concurrently read the on-call schedule table:

~~~text
Initial state: Doctor A on_call = true
               Doctor B on_call = true
Invariant: at least one doctor must remain on call

T1 snapshot: A=true, B=true
T2 snapshot: A=true, B=true

T1 writes A=false
T2 writes B=false

T1 commits
T2 commits (different rows; no write-write conflict)
~~~

Replicas accurately replicate both commits. Post-replication data matches across all replicas, yet the business invariant is broken. This is write skew due to isolation, not replication divergence.

To prevent the anomaly, use Serializable isolation, lock a row representing the invariant, or design database constraints/transactions appropriately.

## 17. Example 3: Serializable Transaction Yet Reading from a Stale Replica

Suppose the primary runs a Serializable transaction:

1. T1 transfers 20 units from A to B and commits.
2. Primary holds A=80, B=70.
3. Replica R2 has not replayed the transaction and still holds A=100, B=50.
4. A client reads both balances from R2 and sees total 150, though individual balances do not reflect the new transfer.

The transaction on the primary may be completely Serializable. The client still sees stale state due to read routing to a lagging replica. If the client reads A from the primary and B from the replica, it could even combine two different points in time and observe a combination matching no consistent snapshot.

To read a consistent data set, use consistent snapshot/transaction semantics on a source with suitable guarantees, or a replica capable of serving at a defined consistency point.

## 18. Read Routing: Primary, Replicas, and Sessions

Read routing determines where clients read from:

- **Read from primary:** generally sees commits acknowledged by the primary per primary semantics, at the cost of higher read load on the primary.
- **Read from any replica:** scales throughput, but can return stale data when replicas lag.
- **Read from replica with consistency token:** replica serves only once it reaches the required log/session mark.
- **Session stickiness:** pins a read/write session to the same node or ensures the selected node is sufficiently fresh.

Applications can pick policies per query type:

| Query | Suggested policy |
|---|---|
| Show profile immediately after user edits it | Primary or read-your-writes token |
| Aggregate report tolerating a few seconds delay | Replica with bounded staleness |
| Balance check before transfer | Transaction with proper isolation and consistent read source |
| Social feed able to converge gradually | Causal/session consistency may suffice depending on UX |
| Critical invariant check | Strong source and transaction semantics; avoid arbitrary lagging replica reads |

Policies must be specified clearly in API/service contracts rather than chosen ad hoc per endpoint.

## 19. Reading Multiple Rows Needs a Consistent Snapshot

Even if each individual read is linearizable, a sequence of separate reads does not automatically form a shared snapshot if writes occur in between.

Example:

1. Client reads A=100.
2. A transaction transfers 20 from A to B and commits.
3. Client reads B=70.

The client mixes old A and new B, getting a sum of 170 when the true total is always 150. This is read skew from reading across different snapshots.

A read-only transaction with a stable snapshot solves this at the isolation layer. Still, if the snapshot is taken on a replica not caught up to the desired point, the data can still be stale relative to the primary. Hence both snapshot isolation and appropriate replica freshness are needed.

## 20. Transaction Isolation Across Multiple Replicas or Shards

In a sharded database, one transaction can read/write multiple shards. Isolation must coordinate conflicts across shards, while replication copies each shard's log.

Mechanisms may include:

- Distributed locking.
- Two-phase commit (2PC) to agree on commit/abort across participants.
- Distributed timestamps or snapshot timestamps.
- Serializable validation across shards.
- Consensus to agree on each shard's log/leader.

**Atomic commit does not equal transaction isolation.** 2PC ensures participants either all commit or all abort, yet 2PC alone does not prevent all concurrency anomalies across transactions. Isolation requires an appropriate concurrency control protocol.

Similarly, consensus within each shard keeps that shard's replicas agreed on its log, yet does not automatically provide a globally consistent snapshot for transactions spanning multiple shards.

## 21. Replication and Durability

Durability answers: once a commit is acknowledged, will the data survive failures per the system contract?

Replication can aid durability by storing logs across multiple nodes, yet you must clarify:

- How many replicas must commit wait for?
- Do replicas ACK upon receive or upon flush?
- Can the primary acknowledge when quorum is lost?
- Which replica is chosen on failover?
- Can acknowledged writes be lost under any failure mode?

Transaction isolation does not guarantee durability. Even a Serializable transaction can be lost after a crash if the commit was not persisted per durability commitments.

Nor does replica consistency guarantee backups. If an accidental delete replicates to all nodes, all replicas stay consistent with one another while the data is gone. Backups and point-in-time recovery solve a different problem.

## 22. Failure Scenarios and What to Distinguish

| Scenario | Primary issue | Questions to check |
|---|---|---|
| Primary commits, replica has not received log | Replication lag | Are stale reads allowed? |
| Transaction reads uncommitted data | Isolation | Does the isolation level permit dirty reads? |
| Two transactions update different rows, breaking shared invariant | Isolation | Is there write skew or a serialization anomaly? |
| Client reads from different replicas and sees version regress | Session/replica consistency | Are monotonic reads / read-your-writes enforced? |
| Two leaders write independently during partition | Replication/conflict control | Are quorums, fencing, or conflict resolution in place? |
| Multi-shard transaction partially commits | Atomic commit/durability | Is a distributed commit protocol used? |
| Acknowledged commit lost after crash | Durability | What is the ACK/flush/replication contract? |
| Two SELECTs in one transaction see different snapshots | Isolation | What are the isolation level and MVCC snapshot semantics? |

Accurate classification leads to the right fix. Raising isolation does not fix routing to an overly stale replica; tightening replication does not fix write skew inside the transaction engine.

## 23. Designing APIs with Explicit Consistency Requirements

Instead of vague labels like "strong consistency," APIs can specify concrete requirements:

- Read-your-writes for a session that just updated data.
- Monotonic reads so clients never see regressed data.
- Bounded staleness up to a time or log-position limit.
- Linearizable reads for operations requiring the newest state.
- Snapshot reads for multiple queries needing a shared point-in-time view.
- Serializable transactions for updates with cross-row invariants.

For example, a profile-update API can return a consistency token:

~~~json
{
  "profile_id": "u-42",
  "commit_position": "partition-3:LSN-92810"
}
~~~

The client passes the token on the next read. The service can wait for a replica to reach that position or route to the primary. This token is illustrative; actual format and semantics depend on the database.

## 24. Choosing Isolation Levels by Invariant

Do not pick Serializable for everything just because it is strongest, nor Read Committed just for throughput. Identify invariants first:

- An order may decrement inventory only if sufficient stock exists.
- The sum transferred between two accounts must be conserved.
- At least one person must always remain on call.
- An identifier must be issued only once.
- A reservation must never exceed capacity.

Then identify which rows, predicates, or aggregates concurrent transactions can conflict on. Use unique constraints, check constraints, row locks, optimistic versioning, or Serializable as appropriate.

Some invariants are best enforced directly via database constraints, which are clearer and more reliable than unlocked read-check-write application code.

## 25. Testing Transaction Isolation

Testing isolation requires running concurrent transactions with controlled interleavings.

Lost update example:

~~~text
Initial value = 10

T1: read value -> 10
T2: read value -> 10
T1: write value = 11
T2: write value = 12
T1: commit
T2: commit

Expected under a correct protected increment:
value = 12 if increments are serialized (10 + 1 + 1)
~~~

If the final result is 11 or 12 depending on write order with one increment lost, the app needs atomic updates, locking, or stronger isolation. A single test run is insufficient; repeat across many interleavings and assert invariants.

## 26. Testing Replica Consistency

Replica consistency testing focuses on operation histories across nodes:

1. Write a value along with a request ID and start/end times.
2. Wait for the commit response.
3. Read immediately from the primary and each replica.
4. Record versions/LSNs and results.
5. Test concurrent reads during replication lag or network partitions.
6. Verify read-your-writes, monotonic reads, and staleness bounds per contract.
7. Trigger failover and verify acknowledged writes survive per the durability contract.

For linearizability, verify operation histories and real-time ordering, not just final snapshots. For eventual consistency, verify convergence after writes stop and networks recover, along with conflict resolution.

## 27. Observability: Measuring the Two Layers Separately

Separate dashboards and alerts for replication versus transaction isolation.

### Replica / Replication Metrics

- Replication lag by time, bytes, and log position.
- Received, flushed, and replayed LSN/offset.
- Healthy replica count, quorum state, and leader term.
- Read routing split between primary and replicas.
- Stale reads or consistency-token wait time.
- Conflicts, reconciliation, and anti-entropy activity.
- Failovers and potential data loss per RPO.

### Transaction / Concurrency Metrics

- Transaction duration and concurrent transaction count.
- Lock wait time and deadlock count.
- Serialization failures and retry counts.
- Conflict/abort rates.
- Long-running transactions and snapshot age.
- Query latency broken down by isolation level.
- Constraint violations and application invariant failures.

A system with zero replication lag can still suffer deadlocks or write skew. A system with zero serialization failures can still serve stale reads from replicas. Both metric groups must be monitored together without conflating them into a single metric.

## 28. Diagnostic Workflow When Clients See Incorrect Data

When users report stale or inconsistent data, collect:

1. Which endpoint did the request read from or write to?
2. Which transactions committed, and at what isolation level?
3. Did the read hit the primary or a replica?
4. What log position had the replica received, flushed, and replayed?
5. Did the client require read-your-writes or snapshot semantics?
6. Were concurrent transactions updating the same rows or shared invariants?
7. Were there retries, timeouts, or uncertain commit outcomes?
8. Did a failover, partition, or conflict resolution occur around that time?

Then classify:

- Stale but previously committed value: check replica lag and session guarantees.
- Uncommitted value: check dirty-read behavior and transaction isolation.
- Lost update: check lost-update protection, locking, and write conflicts.
- Result set changed inside the same transaction: check snapshots and isolation level.
- Two diverging data branches: check multi-leader setup, partitions, and conflict resolution.

Do not conclude a database is corrupted from one stale read; nor ignore a business invariant violation simply because replicas eventually converged.

## 29. Example Guarantee Choices for Applications

| Use case | Replica consistency | Transaction isolation |
|---|---|---|
| Profile page just updated | Read-your-writes or read primary | Read Committed often suffices for single-row updates |
| Analytics report delayed by minutes | Eventual / bounded staleness acceptable | Snapshot read so the report sees a stable point in time |
| Transferring funds between accounts | Route reads/writes to consistent source; clear commit durability | Serializable or transactions/locking preserving invariants |
| Booking the last available seat | Strong read/write or reservation protocol with clear ownership | Serializable / constraints / atomic conditional update |
| Multi-region social feed | Causal/session consistency may fit | Per-write isolation plus merge rules |
| Telemetry counters | Eventual consistency or CRDTs if mergeable | Atomic updates / sharded counters; global Serializable unnecessary |

These are design suggestions, not universal defaults for every database. Always verify actual engine semantics and business rules.

## 30. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Synchronous replicas mean Serializable transactions | Synchronous replication does not prevent write skew or lost updates |
| Serializable means reading any replica returns the newest data | Serializable governs transaction schedules; replica freshness is a separate guarantee |
| Eventual consistency means data can be lost | Eventual convergence and durability are two distinct properties |
| Replica lag is a dirty read | Replica lag typically returns an older committed version; dirty reads expose uncommitted data |
| Quorums always guarantee linearizability | Still depends on protocol, versioning, membership, and read/write rules |
| 2PC guarantees transaction isolation | 2PC ensures atomic commit; isolation requires separate concurrency control |
| MVCC automatically provides Serializable | Snapshot isolation can still allow write skew |
| Linearizability and serializability are identical | One governs real-time operation order; the other governs transaction equivalence |
| "Strong consistency" is clear enough on its own | Must specify model, scope, and failure assumptions |
| Backups and replication are equivalent | Accidental deletes replicate too; backups serve independent recovery |

## 31. Anomaly Classification Exercise

For each scenario, identify whether the primary issue is replica consistency, transaction isolation, durability, or multiple layers:

1. T1 commits on primary; client reads from replica and sees old value.
2. T2 reads a value T1 has not committed; T1 later rolls back.
3. Two transactions read the same inventory and both sell the last item.
4. An acknowledged commit is lost after both primary and replica fail.
5. Client reads version 12, then switches to a replica returning version 10.
6. Two transactions share a snapshot, update different rows, and break a sum invariant.

Hints:

- (1) Replica lag / session consistency.
- (2) Dirty read / isolation.
- (3) Isolation and business invariants.
- (4) Durability / replication ACK contract.
- (5) Monotonic reads / session consistency.
- (6) Write skew / isolation.

## 32. Design Exercise

A reservation service has a primary and two replicas. Users can browse available slots from replicas, while booking writes go to the primary. Two users concurrently book the last slot.

Answer:

1. Which replica consistency fits the availability list screen?
2. Is a list delayed by a few seconds acceptable?
3. What isolation/constraints does the booking operation need to prevent double booking?
4. After booking succeeds, how do we ensure the user sees their booked slot on reload?
5. If the primary fails over right after commit, what durability contract must be checked?

A sound design can allow the browse list to be boundedly stale, while booking must be atomically validated on the authoritative write source. After success, the service can return a consistency token or route the next read to the primary or a caught-up replica.

## 33. Database Evaluation Checklist

### Replica Consistency

- [ ] Is the model primary-replica, multi-leader, or quorum/leaderless?
- [ ] Does commit ACK occur when logs are received, flushed, or applied?
- [ ] Is replica lag measured by received/flushed/replayed positions?
- [ ] Can read routing return stale reads?
- [ ] Are read-your-writes and monotonic reads supported?
- [ ] Is bounded staleness or a consistency token available?
- [ ] Are quorum and conflict resolution rules clearly documented?
- [ ] Does failover preserve acknowledged writes per the durability contract?

### Transaction Isolation

- [ ] What is the database's default isolation level?
- [ ] Can dirty reads, non-repeatable reads, phantoms, lost updates, or write skew occur?
- [ ] Which business invariants must be protected?
- [ ] Are appropriate constraints, atomic updates, row locks, or Serializable used?
- [ ] Does the app handle serialization failures/deadlocks with bounded retries?
- [ ] Are multiple queries needing the same snapshot wrapped in one transaction?
- [ ] Do long transactions hold snapshots/locks too long?

### End-to-End

- [ ] Does the API clearly publish consistency and isolation semantics?
- [ ] Are there tests for concurrent transaction schedules and replica histories?
- [ ] Do dashboards separate replication lag from lock/serialization metrics?
- [ ] Are backups/PITR tested independently of replication?

## 34. Connecting Time, Replication, and Concurrency

Replica consistency defines how copies observe write order and data freshness. Transaction isolation defines how concurrent transactions view and modify data. Linearizability, sequential consistency, causal consistency, and eventual consistency describe behavior across replicas; Read Committed, Repeatable Read, Snapshot Isolation, and Serializable describe interactions among transactions.

Both layers must align along the read/write path. A Serializable transaction can execute properly on the primary while clients still read stale data from a lagging replica. Replicas can converge cleanly while still replicating a write-skew outcome that broke an invariant. Atomic commit, durability, backups, and conflict resolution remain separate design concerns.

When evaluating a database, ask two distinct questions: **which version and in what order do replicas guarantee clients see; and which execution schedules are concurrent transactions allowed to observe and produce?** Only when both answers are explicitly defined per API and business flow can a system balance correctness, latency, throughput, and fault tolerance.
