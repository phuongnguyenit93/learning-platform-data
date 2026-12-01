# Distinguishing Data Replication from Consensus Protocols

## 1. The Problem: Three Replicas, Yet Two Users Confirmed for the Same Seat

Suppose a ticketing application stores seat `SEAT-100` across three NoSQL nodes:

```text
                Ticketing Application
                         |
                         v
                    NoSQL Cluster
                   /     |      \
                  v      v       v
                 A       B       C
               FREE    FREE    FREE
```

At the moment a network partition occurs:

```text
Network Side 1                  Network Side 2
+-----------------+            +-----------------+
| Node A          |     X      | Node B, Node C  |
| Client X        |            | Client Y        |
+-----------------+            +-----------------+
```

If side A and side B/C can both independently decide the seat is available and return `CONFIRMED` to customers X and Y, the system has violated the invariant that **a seat may only be confirmed for one customer**.

After the network recovers, the replicas may converge to `owner=X` or `owner=Y` via conflict resolution. However, that convergence **cannot undo the two confirmation messages sent or the two payments collected**.

This scenario illustrates two distinct layers of problems:

- **Data replication:** creating and maintaining multiple copies, propagating mutations across replicas, and handling synchronization lag.
- **Consensus protocol:** enabling participants to agree on a single value, a decision order, or a leader with authority, even when some nodes fail.

This lesson belongs to the **Consensus and Write Authority** chapter. Its goal is to clarify when having multiple replicas is enough, when an authority guaranteeing a single decision is needed, and why even with Raft/Paxos you must still inspect transaction boundaries, read paths, and external side effects.

## 2. What Is Data Replication?

**Replication** is the technique of storing and maintaining multiple copies of a dataset across different machines or regions.

Primary–secondary example:

```text
Client -> Primary A
              |
              +-- replication --> Secondary B
              |
              +-- replication --> Secondary C
```

Typical goals:

1. Fault tolerance when a node or disk fails.
2. Serving reads from appropriate replicas.
3. Reducing latency in regions close to users.
4. Supporting rolling maintenance or upgrades per node.
5. Improving resilience when data spans multiple failure domains.
6. Distributing data to read models or analytical systems.

However, replication **does not automatically answer**:

- If two nodes receive conflicting writes, which one wins?
- Which writes are safely committed across a failover?
- By what rule is a new leader chosen?
- Will a successful write appear immediately when reading from any replica?
- Can an invariant be preserved across two sides of a partition?
- Can every replica accept writes, or only a single authority?

Answering those requires examining **replication topology, write/read acknowledgments, consistency levels, leader election, transactions, and/or consensus**.

## 3. What Is Consensus?

**Consensus** is a class of protocols allowing processes in a distributed system to agree on a single decision, value, or sequence of decisions under a supported failure model.

A crucial use case is the **replicated state machine**:

```text
                     Commands
                        |
                        v
                 Consensus log
                index 1, 2, 3...
                        |
          +-------------+-------------+
          |             |             |
          v             v             v
        Node A        Node B        Node C
       apply 1..3    apply 1..3    apply 1..3
```

If the same sequence of commands is decided and each state machine applies commands deterministically, nodes can reconstruct the same logical state.

Consensus is used for or underpins:

- Selecting a leader authorized to coordinate writes.
- Agreeing on committed log entries.
- Deciding a claim or configuration.
- Managing cluster metadata.
- Performing safe membership changes.
- Coordinating distributed leases/locks.
- Building strongly consistent key-value/transaction primitives.

**Consensus can use replication to persist its log durably. However, replication does not automatically become consensus merely because multiple copies exist.**

## 4. Quick Comparison Table

| Aspect | Data Replication | Consensus Protocol |
|---|---|---|
| Direct goal | Maintain/propagate data across replicas | Agree on a value, log, or decision authority |
| Can it be asynchronous? | Yes | Network may be asynchronous; liveness needs appropriate assumptions |
| Can a replica lag temporarily? | Yes | Yes; committed log and applied state can be at different positions |
| Does it require a leader? | Not mandatory | Algorithm-dependent; Raft uses a leader |
| Does it use quorums? | May use read/write quorums | Uses voting/acceptor quorums per protocol |
| Is quorum intersection alone enough? | Not enough to infer linearizability | Also requires vote/term/log/commit rules |
| Can it accept conflicts and resolve later? | Yes in some models | Decisions in a slot must obey agreement |
| Network partition | Depending on policy, multiple sides may accept writes | Side lacking a quorum typically cannot commit new decisions |
| Protects business uniqueness? | Not automatically | Can do so if the invariant sits under protected authority |
| Creates multi-partition transactions automatically? | No | No; requires an appropriate transaction boundary |
| Protects external payments/emails automatically? | No | No |
| Replaces backups? | No | No |

A product may use **consensus for metadata** while using **asynchronous replication for user data**. Another product may use consensus within each partition while replicating read models separately. Therefore, never apply a single label to an entire system.

## 5. Three Important Replication Models

### 5.1. Single-Leader Replication

One primary/leader receives writes, and followers receive the log or mutations:

```text
                       write
                         |
                         v
                    Leader A
                     /    \
                    v      v
                   B        C
                follower follower
```

Questions to verify:

- When does the leader ACK?
- Do followers receive updates synchronously or asynchronously?
- Can reads from followers be stale?
- If the primary dies, which writes can be rolled back?
- Does leader election use consensus?

**A single leader does not automatically mean every write goes through Raft.**

### 5.2. Multi-Leader Replication

Two or more regions accept writes and synchronize with one another:

```text
Region A: accepts writes <-- replication --> Region B: accepts writes
```

If both write key K during a disconnect:

```text
A: K = owner-X
B: K = owner-Y
```

the system may detect the conflict and apply last-writer-wins, merge, CRDTs, or application-level conflict resolution. This strategy fits **certain** data types, yet does not automatically satisfy strict uniqueness when both regions have already ACKed.

### 5.3. Leaderless Replication

A coordinator sends mutations to multiple replicas, potentially using configurable read/write consistency levels:

```text
                     Coordinator
                     /    |    \
                    v     v     v
                    A     B     C
```

Data can temporarily diverge and later converge via reconciliation, read repair, or anti-entropy repair. Regular Dynamo/Cassandra-style operations belong to this approach.

**A read/write quorum in a replica store does not mean each mutation is decided via Raft/Paxos.**

## 6. Eventual Convergence Differs from Correct Business Decisions

An example:

```text
T0: East = FREE; West = FREE
T1: Connection lost
T2: East -> owner=X, ACK "Booked"
T3: West -> owner=Y, ACK "Booked"
T4: Network recovers
T5: Conflict resolver picks owner=Y
T6: East = West = owner=Y
```

At T6 the replicas have **converged**, yet the business invariant broke back at T2/T3. Consequences can include:

- Two emails or e-tickets issued.
- Two payments collected.
- Two workers picking the same item from inventory.
- One user losing ownership after already receiving confirmation.

For public catalogs, analytics, caches, or mergeable counters, eventual consistency can be acceptable. For unique resources, balances, quotas, or access rights, you must design **authority and ACK timing** around the business decision.

## 7. Safety, Agreement, Validity, and Liveness

Conceptually, consensus requires these properties:

**Agreement:** no two correct processes decide different values for the same consensus instance/slot.

**Validity:** the decision must conform to valid proposed values and the algorithm's rules.

**Termination/Liveness:** when conditions are sufficiently favorable, processes eventually reach a decision.

In practice, separate:

- **Safety:** never choosing two conflicting committed histories.
- **Liveness:** being able to keep electing leaders, processing requests, and committing.

When the network partitions, preserving safety may require the side lacking a quorum **not to commit**. Liveness depends on reachable members, election timing, and network assumptions.

### 7.1. No Unconditional Progress Guarantee

In a fully asynchronous distributed network where a single node may crash, no deterministic consensus algorithm can guarantee termination across every execution schedule. Practical systems use timeouts, stable leadership, and the assumption that the network eventually stabilizes enough.

### 7.2. Failure Model Is Not Byzantine by Default

Classic Raft and Paxos target **crashes, delays, and message loss/partitions**, not malicious members sending fabricated messages. Byzantine threats require different algorithms and threat models.

## 8. Majority Quorums in Consensus

With N voting members:

\[
Q=\left\lfloor \frac{N}{2}\right\rfloor+1
\]

| N voters | Majority | Max node crashes if remaining nodes can communicate |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Any two sets containing **more than half** of the voters must intersect.

Example with N=5:

```text
Quorum 1: {A, B, C}
Quorum 2: {C, D, E}
                  ^
               shared C
```

However, intersection is only useful when members obey **voting/promise/log rules** and persist metadata per the protocol.

### 8.1. 2–1 Network Partition

With three voters:

```text
Side A: A, B   ---X---   Side B: C

A/B has majority=2
C has only 1 vote, insufficient
```

Absent other failures, A/B can continue deciding per protocol. C might still serve certain stale reads depending on read mode, but it must not independently commit a conflicting history.

### 8.2. 2–2 Network Partition

With four voters, majority=3. In a 2–2 split, **neither side has a majority**.

### 8.3. Voters Differ from Learners

Not every node visible in a cluster holds voting power. Learners/read replicas may store data without participating in voting quorums. When calculating fault tolerance, inspect the actual configuration.

## 9. Read/Write Quorums Are Not Voting Quorums

A replicated store may use:

\[
R + W > RF
\]

With RF=3, R=2, and W=2, the two replica sets intersect in the simple model:

```text
Write ACK: {A, B}
Read from: {B, C}
Intersection: B
```

That enables the read path to encounter the newer write if reconciliation behaves accordingly. Yet **replica intersection alone does not prove every history is linearizable**.

Why?

1. Two writes can occur concurrently.
2. Timestamp reconciliation can violate real-time ordering.
3. Reads may receive responses from stale replicas.
4. A request may time out with an unknown commit status.
5. Topology/replication strategies and DCs change replica sets.
6. There is no voted log index/term per business command.

In consensus, quorums are also bound to:

- Terms/ballots or proposal numbers;
- Promise/voting constraints;
- Leader election rules;
- Log matching;
- Commit rules;
- Persistence and membership guarantees.

**Never call a regular QUORUM write "Paxos" just because both mention a "majority".**

## 10. Raft: Replicated State Machine Consensus

**Raft** organizes a group of nodes around a leader, followers, terms, and a replicated log.

Components:

- **Leader:** receives command proposals from clients.
- **Follower:** receives heartbeats/log entries from the leader.
- **Candidate:** requests votes during an election.
- **Term:** an ordered election generation.
- **Log index:** position of an entry.
- **Commit index:** log position safely decided.
- **Last applied:** log position executed by the state machine.

Diagram:

```text
Client
  |
  | Reserve(SEAT-100, U42)
  v
Leader A (term 7)
  |
  | AppendEntries(index=42, term=7)
  +-------------------------> Follower B
  +-------------------------> Follower C
  |
  <------ sufficient quorum ACKs
  |
  v
Leader determines entry committed per Raft
  |
  v
Apply state machine and return business result
```

This diagram omits edge conditions for entries from earlier terms, persistence, and concurrent request handling.

### 10.1. Replicated Differs from Committed

An entry existing on the leader and one follower does not prove it is committed without knowing the term/configuration and corresponding commit rule.

### 10.2. Committed Differs from Applied

```text
Log committed through index 100
Follower C applied through index 97
```

C still needs to apply entries 98–100. Reading directly from C may return stale data unless an appropriate read protocol or wait condition is used.

### 10.3. Applied Differs from External Visibility

Search indexes, caches, or external analytics systems still have their own sync pipelines. A Raft log commit does not update them instantaneously.

## 11. Leader Election in Raft

When a follower misses heartbeats for long enough, it can increment its term, become a candidate, and request votes.

A voter checks:

- Is the candidate's term valid?
- Who did I already vote for in that term?
- Is the candidate's log at least as up-to-date under the last log term/index rule?

These rules help prevent a candidate missing committed history from becoming a valid leader.

### 11.1. Isolated Old Leader

```text
T0: A leader term 7
T1: A loses connection to B/C
T2: B/C elect B leader term 8
T3: B keeps committing with majority
T4: A still thinks it is leader term 7
```

A may still execute code, yet it lacks a majority to commit new entries under Raft. Upon seeing a higher term, it must step down.

### 11.2. Why Clock Timestamps Cannot Replace Terms

Clocks can skew or jump. Timestamp order does not encode voting and log-matching rules. The system needs terms/epochs tied to authority and persisted metadata.

### 11.3. An Old Leader Can Still Damage External Systems

A leader that lost quorum does not automatically lose the ability to send HTTP requests or write to MongoDB/S3. Blocking stale owners at external resources requires fencing/idempotency at the actual write destination.

## 12. Raft Log Matching and Commit Rules

### 12.1. Log Matching

Followers check the previous index/term when receiving `AppendEntries`. If they do not match, conflicting suffixes are adjusted per protocol to converge onto a valid history.

### 12.2. Uncommitted Entries Can Be Replaced

An uncommitted log suffix on an old leader can be overwritten when a new valid leader syncs history. Therefore, never return business success simply because **the leader appended to local disk**.

### 12.3. Raft Has Term-Based Commit Conditions

Do not oversimplify this to "if an entry is on a majority of disks, it is definitely committed" for every term. Raft uses a quorum rule where the leader commits entries from the **current term**; older entries can be committed indirectly once a current-term entry satisfies the condition.

Applications should trust the **implementation's commit response**, not count log files themselves.

### 12.4. Deterministic State Machine

If the log decides `INCREMENT counter by 1`, all replicas applying the same command produce the same logical result. If each node draws a random number or reads its local clock to compute different states, divergence can occur. Non-deterministic factors must be captured in the command/result per protocol.

## 13. Paxos and Multi-Paxos

**Paxos** is a family of consensus algorithms. In Classic Paxos there are three conceptual roles:

- **Proposer:** proposes a value.
- **Acceptor:** follows ballot/promise rules and accepts proposals.
- **Learner:** learns the chosen value.

A simplified round:

```text
Proposer -> Prepare(ballot)
Acceptors -> Promise + prior accepted metadata
Proposer -> Choose value per safety rule
Proposer -> Accept(ballot, value)
Quorum acceptors -> Accepted
Value -> Chosen
```

The "choose value per safety rule" step is critical: you cannot arbitrarily pick a new value if a prior accepted value must be preserved.

### 13.1. Two Competing Proposers

```text
X: propose owner=X, ballot=10
Y: propose owner=Y, ballot=11
```

Promises and proposal numbers prevent choosing two conflicting values for the same instance under the protocol.

### 13.2. Multi-Paxos

One Paxos instance decides one slot; Multi-Paxos organizes multiple slots/log positions, typically leveraging a stable leader to reduce coordination overhead across many decisions.

### 13.3. Comparing Raft and Paxos

| Property | Raft | Paxos / Multi-Paxos |
|---|---|---|
| Common framing | Replicated log | Choosing a value or sequence of values |
| Generation number | Term | Ballot/proposal number |
| Components | Leader, followers, candidates | Proposer, acceptors, learners |
| Key steps | Election, AppendEntries, commit | Prepare/Promise/Accept/Chosen |
| Quorum | Typically majority | Quorums per variant |
| Applications | etcd and many replicated logs | Classic Cassandra LWT, other Paxos-based systems |

Do not assume every system mentioning "quorum" is a Paxos implementation.

## 14. Cassandra: Regular Writes vs. LWT

Cassandra clearly illustrates two layers of mechanisms.

### 14.1. Regular Writes

```sql
UPDATE orders_by_id
SET status = 'PAID'
WHERE order_id = 'O100';
```

The coordinator sends the mutation to replicas and waits for ACKs per the consistency level, such as `ONE`, `QUORUM`, `LOCAL_QUORUM`, or `ALL`.

This **does not automatically make an application's read-then-write pair atomic**.

### 14.2. Race Condition When Reserving a Seat

```text
Client X: READ seat.owner = null
Client Y: READ seat.owner = null
Client X: WRITE owner=X with QUORUM
Client Y: WRITE owner=Y with QUORUM
```

If the application reports success based on the stale read snapshot, two conflicting business confirmations can occur even though writes replicated at the configured CL.

### 14.3. LWT

With an appropriate schema, the first claim uses a conditional insert:

```sql
INSERT INTO seat_reservations (
    seat_id, owner_id, state
)
VALUES ('SEAT-100', 'U42', 'RESERVED')
IF NOT EXISTS;
```

In Cassandra using Paxos-based LWT, the conditional mutation is decided under the appropriate serial consistency. The result includes an `[applied]` column indicating whether it actually took effect.

```text
[applied] | owner_id
----------+---------
false     | U10
```

If `[applied]=false`, the claim failed. Never rely solely on a successful transport response.

### 14.4. SERIAL/LOCAL_SERIAL

Serial consistency levels govern LWT phases/semantics, separate from regular read/write CLs. DC scope/topology and product version matter significantly.

### 14.5. LWT Does Not Create Multi-System Transactions

An LWT protects a condition within its supported scope, yet it does not atomically commit inventory deduction, order creation, and payment charging across three separate systems.

## 15. Hinted Handoff and Repair Are Not Consensus

Cassandra includes mechanisms to help replicas converge:

- **Hinted handoff:** forwards mutations stored as hints when a replica is temporarily unavailable.
- **Read repair:** fixes certain discrepancies on the read path based on version/semantics.
- **Anti-entropy repair:** proactively compares/synchronizes data within the repair scope.

These answer "which replica is missing mutations?" rather than "when two business requests compete for the same seat, which one is allowed to receive CONFIRMED?".

Repair can make every replica record owner Y, but it cannot erase the fact that the system already charged customer X if the workflow lacks business reconciliation.

## 16. MongoDB: Primary, Oplog, Write Concern, and Election

A MongoDB replica set has a primary receiving writes and secondaries replicating the oplog/data:

```text
Client -> Primary A
             |
             +----> Secondary B
             +----> Secondary C
```

MongoDB provides write concerns, read concerns, read preferences, sessions, elections, and multi-document transactions. Do not lump all of these together as "every write is a Raft entry".

### 16.1. w:1

The primary can ACK a write with `w:1` before a majority of replicas receive it. If the primary fails before the write replicates sufficiently, an acknowledged write can be rolled back after failover per product semantics.

```text
T0: Primary A receives K=v2
T1: A ACKs w:1
T2: A dies
T3: B/C do not have v2 yet
T4: New primary may keep K=v1
```

### 16.2. w:"majority"

`w:"majority"` provides different acknowledgment guarantees than `w:1`, supporting rollback/durability guarantees under MongoDB's contract. Journaling, topology, and version must still be considered.

### 16.3. Read Concern Does Not Replace Write Concern

`readConcern:"majority"` is not automatically equivalent to `readConcern:"linearizable"`. Read preference controls where reads execute; a secondary may lag.

### 16.4. Transactions

MongoDB multi-document transactions have their own scope and isolation. Having primary elections and majority writes **does not automatically combine two separate `updateOne()` calls into one transaction**.

## 17. Redis: Asynchronous Replication and Sentinel

Redis primary–replica in many configurations replicates data asynchronously:

```text
Client -> Redis Primary A
              |
              +----> Replica B
              +----> Replica C
```

Example:

```text
T0: SET K=v2 at A
T1: A ACKs
T2: A dies before replica receives v2
T3: Replica B is promoted, still K=v1
```

Thus replication ACKs and failover data safety must be distinguished.

### 17.1. Sentinel Quorum Is Not Data Consensus

Redis Sentinel manages monitoring/failover and has quorum/majority concepts. That **does not mean every `SET` command is decided by a Raft quorum before ACK**.

### 17.2. WAIT Does Not Create Raft

`WAIT` can wait for a number of replicas to acknowledge receipt of writes per Redis semantics, yet replica receipt does not automatically equal a consensus commit across every failover scenario and durability assumption.

### 17.3. Distributed Locks via Redis

`SET lock:K token NX PX 30000` can create an application-level lease. However, an old worker can resume after the TTL expires. Protecting MongoDB or an external API requires an appropriate owner/fencing/idempotency protocol on the target resource.

## 18. etcd: An Example of Consensus-Backed Authority

etcd is commonly used as a distributed key-value coordination store, using Raft among its voting members.

An application claim might use a compare-and-swap transaction:

```text
IF version("/claims/SEAT-100") == 0:
    PUT "/claims/SEAT-100" = "U42"
ELSE:
    return ALREADY_TAKEN
```

This is pseudocode, not literal CLI syntax.

### 18.1. When Quorum Is Lost

A three-voter group with only one reachable voter cannot commit writes requiring a majority. The application must wait, return unavailable, or accept an **unconfirmed** request onto an appropriate durable path.

### 18.2. Read Options

etcd offers read modes with different semantics, including linearizable reads and serializable reads that may be stale. Do not assume every follower read is fresh just because the backend uses Raft.

### 18.3. Leases

etcd leases can coordinate owner/leader identity. Yet a paused owner whose lease expired can still hit an external sink, so destination-side fencing/authorization is needed if business invariants require it.

## 19. ZooKeeper and Write Authority

ZooKeeper uses atomic broadcast/replication with session semantics to provide coordination primitives. For example, a lock recipe using ephemeral sequential nodes:

```text
/locks/report/lock-000101 -> Worker A
/locks/report/lock-000102 -> Worker B
/locks/report/lock-000103 -> Worker C
```

Under the recipe, the worker with the lowest sequence holds the lock while others watch their predecessor.

If A loses its ZooKeeper session, its ephemeral node may be removed and B takes over, yet A **has not necessarily stopped executing**. The sink must reject A's stale generation when safety requires it.

Do not call ZooKeeper "Raft" if the product uses another mechanism such as Zab. What matters is the **coordination contract**, not an arbitrary algorithm name.

## 20. Kafka: Data Replication and Metadata Consensus Differ

Kafka has replicated data partition logs; leader/ISR and producer acknowledgments govern message durability.

In KRaft-based deployments, a consensus quorum is used for **cluster/controller metadata**. Do not conclude that "every data record in every topic partition goes through the same Raft consensus log" simply because you see the term KRaft.

### 20.1. acks and min.insync.replicas

Settings such as `acks` and `min.insync.replicas` affect when a producer receives an ACK, depending on leader/ISR and failures. Check the exact contract before claiming durability levels.

### 20.2. Log Order Has Scope

Each data partition has its own order. Never assume a single global total order across all partitions.

### 20.3. Delivery Differs from Exactly-Once External Effects

A consumer that successfully sends an email and crashes before committing its offset can cause the message to be reprocessed. Idempotency is needed even when metadata/data replication works properly.

## 21. Managed NoSQL: Use the API Contract, Do Not Guess Internal Algorithms

Cloud NoSQL services often provide:

- Conditional updates/CAS on items.
- Transactions within supported boundaries.
- Strong, session, or eventual read consistency.
- Multi-region replication and conflict resolution.

There is no need to claim a service uses Raft/Paxos internally if the provider does not document it.

### 21.1. DynamoDB

`ConditionExpression` enables conditional item writes, and `TransactWriteItems` provides multi-item transactions within limits. Global tables have different semantics depending on features/configuration; a conditional write in one region is not by default a global consensus commit in every mode.

### 21.2. Cosmos DB for NoSQL

Offers strong, bounded-staleness, session, consistent-prefix, and eventual consistency models, plus transactional batches within supported scopes, typically bound to a logical partition. Session consistency is not automatically a strong transaction across all regions/partitions.

### 21.3. Firestore

Provides transactions and preconditions, with concurrency behavior governed by SDK/backend/configuration. Choose primitives based on invariant requirements rather than guessing internal leader/election mechanics.

**Rule:** promise only guarantees verified for the exact API, region, edition, and version in use.

## 22. Consensus Does Not Make Every Read Linearizable

A Raft log has committed up to index 100, while follower C has only applied up to 96:

```text
Leader A:      applied 100
Follower B:    applied 100
Follower C:    applied 96
```

Reading directly from C without freshness guarantees can return stale state.

### 22.1. Old Leaders and Stale Reads

An isolated leader may not know a new leader has been elected. Linearizable reads require a read protocol that confirms authority/freshness, such as ReadIndex or leader leases under proper assumptions.

### 22.2. Search/Cache Sit Outside

A consensus-committed source write does not immediately update Elasticsearch, Redis caches, or analytical projections. Each read model has its own freshness, ordering, and reconciliation contract.

### 22.3. Single-Key Linearizability Differs from Multi-Key Serializability

A conditional update on key K does not turn two mutations on K1 and K2 into an atomic transaction.

## 23. Replicated, Committed, Applied, Visible, and Durable

| Milestone | Meaning |
|---|---|
| Accepted | A node accepted the request |
| Locally written | Mutation/log exists in one place |
| Replicated | Some replicas received the mutation/log |
| Committed | Protocol decided the entry under its safety contract |
| Applied | State machine executed the entry |
| Visible | Read path sees the result |
| Durable | Write survives the failures covered by the guarantee |

An entry can be **committed while a follower has not yet applied it**. A primary can **ACK locally before a write is majority-durable**. An order can be **committed at the source yet absent from search**.

When an API returns `200 OK`, determine precisely which milestone was reached and which business action is truly complete.

## 24. Consensus on One Partition Is Not a Multi-Partition Transaction

Money transfer example:

```text
Account A = 100 (consensus group G1)
Account B = 100 (consensus group G2)
```

Client executes:

```text
G1: debit A by 30 -> committed
G2: credit B by 30 -> timeout
```

Each group maintains a valid committed history, yet the sum A+B may not have been updated atomically.

Solutions depending on use case:

- Group the invariant into one aggregate with shared authority.
- Use multi-partition transactions if the system supports the required scope.
- Use an appropriate transaction coordinator.
- Use ledgers/reservations/sagas with recovery and reconciliation.
- Use idempotency keys to avoid repeating half a workflow.

### 24.1. 2PC Is Not Raft/Paxos

Two-phase commit uses prepare/commit to coordinate atomic commit across participants; consensus solves agreeing on a decision/sequence of decisions under a failure model. Systems may combine them, yet they are not the same algorithm.

### 24.2. Snapshot Isolation Does Not Block Every Invariant

Even with snapshot transactions, **write skew** can occur if two transactions write to two different records based on the same predicate. Serializable isolation, aggregate authority, or appropriate constraints are needed.

## 25. Leaders/Leases and Fencing Tokens

Suppose worker A holds authority to process a report:

```text
T0: A acquires lease generation=41
T1: A pauses for 60 seconds
T2: A's lease expires
T3: B acquires lease generation=42
T4: B writes report to sink
T5: A wakes up and writes old report
```

The consensus/coordination service knows **B is the current owner**, yet it cannot force a paused A to halt on its own.

### 25.1. Resource-Side Fencing

The sink stores `lastAcceptedGeneration=42`:

```text
Write token=41 -> REJECT stale
Write token=42 -> ACCEPT per business rules
```

This check must be **atomic with the write operation at the sink**.

### 25.2. Owner Token Differs from Generation

- Owner UUID: identifies an attempt for releasing/renewing the right holder.
- Fencing generation: monotonically increasing number to block stale owners.
- Business version: version of the domain entity.
- Idempotency key: identifies the same business intent across retries.

A random UUID alone does not indicate which owner is newer.

### 25.3. Generations Must Be Issued Safely

If the generation counter can roll back after a failover, you cannot assume it always increases. An authority with a safe generation-ordering contract is required.

## 26. Java: Interface Illustrating the Authority/Sink Boundary

```java
import java.time.Instant;
import java.util.Optional;

public interface WriteAuthority {

    record Grant(
            String resourceId,
            String ownerId,
            long generation,
            Instant expiresAt
    ) {}

    Optional<Grant> tryAcquire(
            String resourceId,
            String ownerId
    );

    boolean renew(Grant grant);

    boolean release(Grant grant);
}
```

An illustrative caller:

```java
import java.util.Optional;
import java.util.UUID;

public final class ReportPublisher {
    private final WriteAuthority authority;
    private final ReportSink sink;

    public ReportPublisher(
            WriteAuthority authority,
            ReportSink sink
    ) {
        this.authority = authority;
        this.sink = sink;
    }

    public void publish(String reportId, String body) {
        String owner = UUID.randomUUID().toString();
        Optional<WriteAuthority.Grant> attempt =
                authority.tryAcquire(reportId, owner);

        if (attempt.isEmpty()) {
            return;
        }

        WriteAuthority.Grant grant = attempt.get();

        try {
            sink.writeIfNewer(
                    reportId,
                    body,
                    grant.generation()
            );
        } finally {
            authority.release(grant);
        }
    }

    public interface ReportSink {
        boolean writeIfNewer(
                String reportId,
                String body,
                long generation
        );
    }
}
```

**Limitations:**

- This is pseudocode-level architecture, not a Raft implementation.
- No heartbeat/renew loop for long-running work.
- No cancellation when the lease is lost.
- No idempotency/unknown-commit handling.
- `writeIfNewer` must be enforced by the sink with an atomic check.
- `release` must release only the matching owner/generation.

The goal is to show that authority granted at a coordinator does not by itself protect writes to a separate storage sink.

## 27. Consensus Does Not Automatically Make External Effects Exactly-Once

```text
T0: Consensus log commits Job J100
T1: Worker A calls provider, payment succeeds
T2: Worker A crashes before writing DONE
T3: Worker B picks up Job J100
T4: Worker B may call provider a second time
```

Consensus did nothing wrong; the job still has a consistent log history. However, the payment provider sits outside that transaction/log.

Mitigations:

- Stable idempotency keys at the payment provider.
- Durable workflow state.
- Outbox/inbox patterns for event delivery.
- Bounded retries.
- Query/reconciliation when results are unknown.
- Policy-driven compensation if business rules allow.

**A database using Raft does not automatically turn every email, payment, or shipment API call into exactly-once execution.**

## 28. A Timeout Does Not Mean an Operation Failed to Commit

```text
Client -> Leader: Reserve(SEAT-100, U42)
Leader -> quorum: commits successfully
Leader -> Client: response is lost
Client: timeout
```

The client does not know whether the request committed. Retrying as a brand-new business command can cause duplicate side effects.

Use an operation ID:

```json
{
  "operationId": "RESERVE-REQ-1001",
  "seatId": "SEAT-100",
  "userId": "U42"
}
```

Within the same atomic authority:

```text
IF operationId already has a result:
    RETURN recorded result
ELSE:
    check business preconditions
    write state + operationId in the same transaction
```

If the system returns `UNKNOWN`, the API must provide a lookup/reconciliation path. Never blindly convert a timeout into `FAILED` and allow the user to start a fresh payment unconditionally.

## 29. Safe Membership Changes

Suppose:

```text
Old voters: {A, B, C}
New voters: {D, E, F}
```

If old and new groups both consider themselves authoritative without an agreed transition, the two majorities can **fail to intersect**.

Raft uses **joint consensus** to transition between configurations under quorum rules. Other products have their own membership change procedures.

### 29.1. Learners

A new node can receive snapshots/logs as a learner before promotion to voter, preventing an out-of-date node from disrupting the voting set.

### 29.2. Do Not Just Increase Node Counts

Adding voters increases network, disk, heartbeat, and membership overhead. Under majority rules, N=3 and N=4 both tolerate only one node crash in the simple model. Choose sizes based on failure domains/SLOs, not "more is always better".

## 30. Snapshots, Log Compaction, and Backups

A consensus log can be compacted via state machine snapshots:

```text
Log entries 1..100000
          |
          v
Snapshot state at index 100000
          |
          +--> log 100001, 100002, ...
```

Snapshots must carry appropriate index/term metadata so new or recovering nodes continue from the right history.

However, a consensus group's snapshot **is not a complete product backup**. It may omit payment state, external files, read models, or other partitions.

Replication can propagate an accidental DELETE to every copy; consensus can commit that mistaken command with perfect accuracy. Separate backups/PITR, auditing, and recovery procedures are still essential.

## 31. Multi-Region: Placement and Availability

Three voters, two in East and one in West:

```text
East: E1, E2
West: W1
```

If West is lost, East still holds a majority. If East is lost completely, West has only one voter and cannot commit under majority rules.

Placing voters across regions protects against regional failure domains, yet can raise WAN latency for quorum commits.

### 31.1. Active–Active Eventual Differs from Global Consensus

Two regions independently ACKing local writes and resolving conflicts later do not by default provide a global total order before ACK.

### 31.2. Pre-Allocated Consumption Rights

For example, total inventory 100, region A quota 60, and region B quota 40:

```text
Total = 100
A allocation = 60
B allocation = 40
```

When inter-region links break, each region can only consume its granted quota. This adapts the **write authority model** to improve availability while preserving the invariant, provided quota grants and transfers are safe.

### 31.3. Never Infer from the Name "Multi-Region"

A managed NoSQL service can offer eventual, session, or strong consistency across different configurations. Check the exact API and region topology.

## 32. CAP, Consistency, and Graceful Degradation

When the network partitions, a group lacking a consensus quorum may have to reject writes to preserve safety.

Yet a website does not need to shut down completely:

| Feature | When authority is unreachable |
|---|---|
| Public catalog | May read bounded-stale cache/replicas |
| Recommendations | Fall back to popular items |
| Final seat booking | Do not confirm new ownership |
| Inventory reserve | Do not commit based on stale values |
| Payment | PENDING/UNKNOWN and reconciliation |
| ACL/admin | Fail closed if permissions cannot be verified |
| Analytics | Display watermark/labeled delayed data |

If returning `202 Accepted`, the request intent must be stored durably per contract; never confirm acceptance when the request only sits in RAM.

## 33. Latency and Consensus Overhead

A quorum commit typically involves extra steps:

```text
Client -> Leader
Leader -> Followers
Followers -> Leader ACK
Leader -> Client result
```

Costs can include:

- Network RTT and WAN jitter;
- Disk/log persistence;
- Heartbeats/elections;
- Leader contention;
- Quorum availability;
- Retries when terms change;
- Tail latency from slow followers.

You do not need a single global consensus group for every recommendation read. You can:

- Use strong authority for inventory;
- Session consistency for profiles;
- Eventual replication for catalogs;
- Asynchronous projections for analytics;
- Consensus for metadata, leases, and business claims requiring a single decision.

**Quorum=2 in two different systems does not mean identical latency and durability**, because protocols, disks, batching, and read paths differ.

## 34. Case Study: Booking the Last Seat

### Flawed design: accept conflicts and pick a winner later

```text
East: reserve X -> CONFIRMED
West: reserve Y -> CONFIRMED
Reconnect -> last-writer-wins picks Y
```

Data eventually becomes consistent, yet X received a false confirmation.

### Design with atomic conditional authority

```text
IF Seat(SEAT-100).owner does not exist:
    owner := userId
    result := CLAIMED
ELSE:
    result := TAKEN
```

Condition and mutation must form **one atomic operation** at the appropriate authority.

### Design with a consensus log

```text
Command 1: Reserve(SEAT-100, X)
Command 2: Reserve(SEAT-100, Y)
             |
             v
Log consensus decides order
             |
             v
Deterministic state machine:
   first valid claim -> CLAIMED
   subsequent claim -> TAKEN
```

Return success after a valid commit/result, not merely when the leader receives the request.

### Do You Need to Write Raft Yourself?

Usually no, if your database provides conditional writes or transactions with scope covering the invariant. Implementing consensus yourself is difficult distributed-systems work requiring verification of safety, elections, membership, persistence, and recovery.

## 35. Case Study: ACKed Write Lost After Failover

### Replication mode with early ACK

```text
Primary A writes K=v2
A ACKs locally
A fails before followers receive it
Follower B is promoted
B still has K=v1
```

Depending on the contract, an acknowledged write can be rolled back.

### Consensus committed log

```text
Leader A proposes K=v2
Entry meets commit condition via quorum
Client receives commit ACK
A fails
New leader preserves committed history
```

Within the supported failure model and a correct implementation, committed history is protected from replacement by a conflicting history.

### Questions You Must Still Ask

- Did storage/journaling persist per contract?
- Were fault-tolerance assumptions exceeded?
- Do follower reads require catch-up?
- Are search/caches lagging?
- Did the external payment side effect actually succeed?

## 36. Common Misconceptions

**"Having three replicas means consensus is used."** False; replication may be asynchronous or resolve conflicts later.

**"Having a leader means every write uses Raft."** False; many products use other election/replication mechanisms.

**"Seeing the word QUORUM means Paxos."** False; voting/acceptance protocols involve more rules than counting ACKs.

**"R+W>RF proves all concurrent operations are linearizable."** Not automatically.

**"An entry appearing on a follower is committed."** No; it must satisfy the commit rule.

**"Consensus is always available as long as one node is alive."** No; lacking a majority can halt commits.

**"The largest timestamp becomes the new leader."** No; clocks do not replace terms/ballots/log matching.

**"Raft makes all follower reads linearizable."** No; followers may not have applied entries yet.

**"Consensus creates atomic transactions across all partitions."** No; you need a transaction coordinator/scope.

**"Consensus prevents duplicate external emails/payments."** No; idempotency is required.

**"Timeout means not committed."** No; the response may be lost after commit.

**"Redis Sentinel quorum turns every SET into a Raft commit."** No.

**"MongoDB w:majority guarantees every secondary read is always up-to-date."** No.

**"Cassandra regular QUORUM guarantees atomic check-then-write."** No; use LWT/conditional operations.

**"Repair fixes two conflicting business confirmations already sent."** No.

**"Global multi-region replication is always globally strong."** Not by default.

**"Adding voters always improves fault tolerance."** Not if majority/placement leaves fault tolerance unchanged.

**"With replication, backups are unnecessary."** No; replicated deletes/corruption still cause data loss.

## 37. Monitoring: Knowing Where the System Is Stuck

| Area | Suggested metric | Question |
|---|---|---|
| Quorum | Reachable voting members | Is there still a majority? |
| Leader | Term, election count/duration | Is leadership stable? |
| Log | Proposed, replicated, commit index | Are entries stuck before commit? |
| Apply | Applied index lag | Are followers reading stale because apply lags? |
| Replication | Backlog bytes, replica lag | Have data copies caught up? |
| Storage | WAL/fsync errors | Is there a durability risk? |
| Network | RTT, packet loss, partitions | Is the quorum split or slow? |
| API | Timeouts, conflicts, unknowns | What outcomes are clients seeing? |
| Fencing | Rejected stale-owner writes | Is the sink blocking old leaders? |
| Membership | Voter/learner changes | Were configs changed safely? |
| Business | Double bookings, double charges | Are invariants violated? |
| Projection | Read model version lag | Are search/caches stale? |

A dashboard showing replica lag at 0 **does not prove business correctness**.

## 38. Testing Replication Differs from Testing Consensus

### 38.1. Testing Replication

1. Write K=v2.
2. Disconnect one replica.
3. Observe lag.
4. Restore the replica.
5. Check handoff/repair/backfill.
6. Verify converged state per contract.

### 38.2. Testing Consensus

1. Have multiple clients propose conflicting commands.
2. Disconnect the leader from the majority.
3. Elect a new leader on the side with quorum.
4. Verify no two conflicting committed histories exist.
5. Restore the old leader.
6. Confirm committed entries were not replaced.
7. Test membership changes.
8. Measure progress when quorum recovers.

### 38.3. Testing Stale Writers

A holds generation 41 and pauses; B receives generation 42 and writes to the sink; A resumes with 41. The sink must reject the stale generation per contract.

### 38.4. Testing Unknown Commits

Server commits the request while blocking the response. Client times out and retries with the same operation ID; the business effect must not be duplicated.

### 38.5. Testing External Side Effects

Worker charges the provider successfully and crashes before writing DONE. Another worker retries; provider/ledger must avoid double charging per the idempotency contract.

### 38.6. Guardrails for Chaos Tests

Never arbitrarily partition networks, restore old snapshots, or kill majorities in production. Use staging/test environments, synthetic data, rollback plans, and tools that record operation histories.

## 39. Practice Exercises

### Exercise 1 — Replication or Consensus?

A replicates changes to B asynchronously without voting, terms, or log commits.

**Question:** What is this?

**Hint:** Replication; not enough to be called consensus.

### Exercise 2 — Duplicate Seat Confirmation

East and West both return CONFIRMED, then LWW picks East.

**Question:** Why is the final outcome with one owner still wrong?

**Hint:** Two conflicting business confirmations already occurred before convergence.

### Exercise 3 — Quorum N=3

How many votes does a majority need? Do any two quorums intersect?

**Hint:** 2; every subset of 2 out of 3 intersects.

### Exercise 4 — Quorum N=5

How many node crashes can the group tolerate if remaining nodes can communicate?

**Hint:** 2; the remaining 3 form a majority.

### Exercise 5 — 2–2 Partition

Four voters split 2–2.

**Question:** Which side can commit under majority rules?

**Hint:** Neither side.

### Exercise 6 — Uncommitted Entry

Leader appends log entry 42 locally and loses its majority.

**Question:** Can it return success immediately?

**Hint:** No; it must satisfy the commit rule.

### Exercise 7 — Stale Follower

Log is committed through 100, while a follower has only applied through 97.

**Question:** Can reading the follower return stale data?

**Hint:** Yes, unless waiting for the position or using an appropriate read protocol.

### Exercise 8 — Old Leader

A loses its lease, B acquires a new lease; A wakes up and still writes.

**Question:** What safeguard is needed?

**Hint:** Fencing token at the sink.

### Exercise 9 — Cassandra Regular QUORUM

Two clients both read `owner=null` and then perform regular writes with different owners at QUORUM.

**Question:** Does QUORUM alone guarantee only one claim wins?

**Hint:** No; conditional mutations/LWT are needed.

### Exercise 10 — Cassandra LWT

`INSERT ... IF NOT EXISTS` returns `[applied]=false`.

**Question:** Did the claim succeed?

**Hint:** No.

### Exercise 11 — MongoDB w:1

Primary ACKs `w:1` and dies before replication.

**Question:** What can happen?

**Hint:** The write may be rolled back depending on failover.

### Exercise 12 — Redis Sentinel

A team claims every SET uses Raft consensus because Sentinel uses a quorum.

**Question:** Where is the flaw?

**Hint:** Failover quorum differs from data mutation consensus.

### Exercise 13 — etcd CAS

Two processes both want to create a claim key that does not exist yet.

**Question:** Why is compare-and-put safer than GET followed by PUT?

**Hint:** Check and write execute as a single atomic decision operation at the authority.

### Exercise 14 — Transfer Between Two Groups

Debit in G1 commits; credit in G2 times out.

**Question:** If both groups use Raft, is the transfer atomic?

**Hint:** Not yet; a transaction/workflow is needed.

### Exercise 15 — Lost ACK

Server committed, yet client timed out.

**Question:** What is a safe retry approach?

**Hint:** Operation ID/idempotency and looking up the committed result.

### Exercise 16 — Exactly-Once Payment

Worker charges successfully and crashes; a new worker retries.

**Question:** Does consensus prevent duplicate charges?

**Hint:** No; provider idempotency/reconciliation is required.

### Exercise 17 — Multi-Region Uniqueness

Two regions both ACK the same username before replication.

**Question:** Can global uniqueness be promised?

**Hint:** No, not without appropriate authority/coordination.

### Exercise 18 — Membership Change

Switching voters A/B/C to D/E/F by editing configs separately.

**Question:** What is the risk?

**Hint:** Two disjoint majorities; a membership protocol is needed.

### Exercise 19 — Backup

An accidental DELETE was consensus-committed on every replica.

**Question:** Does Raft restore the data on its own?

**Hint:** No; backups/PITR are needed.

### Exercise 20 — Lost Majority

A 3-voter group has only 1 reachable node left.

**Question:** Can it commit new log entries?

**Hint:** Not under standard majority rules.

### Exercise 21 — Stale Read in Search

Source committed `Order=PAID`, search has not refreshed yet.

**Question:** Does this prove source consensus failed?

**Hint:** No; the projection has its own sync pipeline.

### Exercise 22 — Causal Ordering

A comment must appear after the post it replies to.

**Question:** Is a single global Raft log mandatory?

**Hint:** No; consider causal/session guarantees with the right scope.

### Exercise 23 — Regional Quota

Total inventory=100, A quota=60, B=40. A exhausts its quota during a network partition while B has 20 left.

**Question:** Can A sell more on its own?

**Hint:** No, not without a safe quota transfer.

### Exercise 24 — Read Visibility

An entry is committed, yet a follower has not applied it.

**Question:** What is the difference between committed and visible?

**Hint:** A safe decision does not immediately mean every read path can see it.

### Exercise 25 — End-to-End Design

A product includes catalog, inventory, payment, analytics, and admin permissions.

**Requirement:** Identify where eventual consistency works, where authority/transactions are needed, where idempotency is needed, and where to fail closed.

**Hint:** Catalog/analytics can be stale within SLOs; inventory needs atomic reservations; payment needs idempotency/ledgers; permissions need an authoritative revocation policy.

## 40. Pre-Production Checklist

- [ ] Documented invariants and the scope requiring protection.
- [ ] Distinguished replication from consensus.
- [ ] Understood what primary/leader/follower/coordinator actually do.
- [ ] Know whether ACKs mean local write, replica receipt, or commit.
- [ ] Know which replicas can be stale.
- [ ] Did not treat read/write quorums as Raft/Paxos automatically.
- [ ] Understood terms/ballots, voting, log matching, and commit rules when using consensus.
- [ ] Know quorum size, voters, and failure-domain placement.
- [ ] Defined safe behavior when majority is lost.
- [ ] Distinguished replicated, committed, applied, visible, and durable.
- [ ] Selected an appropriate read protocol when linearizability is required.
- [ ] Verified transaction scope covers the invariant.
- [ ] Added fencing at external sinks if stale leaders pose a risk.
- [ ] Added operation IDs/idempotency for unknown commits.
- [ ] Added idempotency/reconciliation for payments/emails.
- [ ] Never used repair/replication to excuse conflicting ACKed business decisions.
- [ ] Established safe membership change procedures.
- [ ] Set up backups/PITR independent of replication.
- [ ] Added metrics for election/quorum/replication/apply lag.
- [ ] Tested partitions, failovers, old leaders, and lost ACKs.
- [ ] Tested external side effects and retries.
- [ ] Cross-checked guarantees against the exact product version and configuration.

## 41. Summary

**Data replication** helps a NoSQL system store copies in multiple places for fault tolerance, lower latency, or read scaling. Replicas can lag, temporarily diverge, or require conflict resolution.

**Consensus protocols** such as Raft and Paxos variants help members agree on a decision or an ordered history within a designed scope and failure model. Consensus typically uses log replication, yet **replication does not automatically mean consensus**. When quorum is missing, the system may have to stop committing to preserve safety.

Key distinctions when building on NoSQL:

1. **Replica-store read/write quorums** differ from **consensus voting/acceptor quorums**.
2. **Replicated** differs from **committed, applied, visible, and durable**.
3. **Leader election** differs from write authority at external sinks; stale leaders may need fencing.
4. **Consensus per key/partition/log** does not automatically create multi-partition transactions.
5. **Eventual data convergence** does not retroactively fix conflicting business confirmations already issued.
6. **Correct log consensus** does not automatically make payments/emails exactly-once.

Do not implement Raft yourself for every feature if your database already provides conditional writes or transactions that satisfy your invariants. Choose based on **the actual API contract, data boundaries, write authority, failover behavior, read paths, and side effects**.

**Core principle:** *Replication answers "where is data copied?"; consensus answers "what may participants agree on, in what order, and when is a decision safe?".* Any boundary beyond that guarantee must be protected by appropriate transactions, fencing, idempotency, or recovery workflows.
