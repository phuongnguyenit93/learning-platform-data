# Split-Brain and the Risk of Multiple Actors Believing They Can Write

## 1. Two Leaders Appear: Who Actually Holds Write Authority?

An order service stores data across three nodes A, B, and C. Initially A is the leader, and B and C are followers. A accepts writes and propagates copies or logs to the other members per the system's protocol.

The network link between A and the B,C group breaks. A keeps running and may continue receiving requests from some clients. B and C are also alive and may meet the conditions to elect a new leader. At that point:

- A may still **believe** it holds the leader role.
- B may be **recognized** as the new leader under the consensus protocol.
- Some clients keep sending requests to A due to cached connections or stale DNS.
- Other clients switch to B.
- If the write path lacks consistency enforcement, both A and B can produce conflicting updates.

A situation where multiple parts of a system **simultaneously believe they hold exclusive control or write authority** is commonly called **split-brain**. The danger is not merely two `isLeader=true` variables in memory—it is **two decision sources mutating the same resource in ways that break business invariants**.

Consider inventory with exactly one unit left:

```text
T0  Inventory SKU-42 available = 1.
T1  A is leader; B,C are followers.
T2  Network splits A | B,C.
T3  B,C elect B as new leader.
T4  Client X sends reserve(1) to A.
T5  Client Y sends reserve(1) to B.
T6  A returns CONFIRMED to X.
T7  B returns CONFIRMED to Y.
T8  Network recovers: two orders promised, yet only one item.
```

If both confirmations actually succeeded without separate quotas or predefined reconciliation/compensation, the system violated:

\[
confirmedReservations \le 1
\]

**This is a correctness failure**, not just a routing hiccup or slow replication.

This lesson belongs to **Distributed NoSQL Databases — Consensus and Write Authority**, explaining how split-brain arises, symptoms to watch for, limits of heartbeats and TTLs, the role of quorums/terms/epochs, fencing at side-effect targets, and handling across different NoSQL families.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **perceived leader**, **authorized writer**, **committed writer**, and **stale writer**.
2. Diagram how a network partition produces two groups believing they hold authority.
3. Explain why "two leaders" does not always mean the consensus protocol lost safety.
4. Describe quorum intersection, leader terms/epochs, and commit conditions.
5. Distinguish consensus-based single-writer, asynchronous primary–replica, and active–active multi-writer.
6. Identify split-brain consequences: lost updates, duplicate side effects, overselling, divergent history, rollbacks, and complex recovery.
7. Understand lease expiration and stale owners after GC pauses or network partitions.
8. Design fencing tokens and conditional writes enforced **at the target resource**.
9. Separate database write protection from protecting side effects at payment gateways, object storage, message brokers, or caches.
10. Design monitoring, distributed fault injection tests, recovery runbooks, and hands-on exercises.

## 2. Split-Brain Has More Than One Operational Meaning

In practice, the term *split-brain* is used across several layers:

| Layer | What do both sides believe? | Risk |
|---|---|---|
| **Cluster membership** | Each group thinks it is the valid cluster | Conflicting configs, topology, or placement |
| **Leader election** | Two processes both consider themselves leader | Duplicate coordination/decision making |
| **Data ownership** | Two writers think they can update the same key | Divergent writes, lost updates |
| **Replication** | Both sides accept writes out of sync | Conflicts during reconciliation |
| **Job scheduler** | Two workers think they exclusively own a job | Duplicate tasks/side effects |
| **External resource** | Old and new leaders both send commands externally | File overwrites, double charges, duplicate events |
| **Disaster recovery** | Old primary region and DR region both take traffic | Two competing sources of truth |

The key is **defining the invariant boundary**: two actors claiming a role might merely waste work, or they might corrupt a ledger.

### 2.1. Perceived Leader

A process holds a variable:

```text
isLeader = true
```

It may rely on health checks, caches, a recent heartbeat, or an earlier lease acquisition.

This variable is **local state**. In a distributed system, it may already be stale after a pause, partition, or failover.

### 2.2. Authorized Leader / Writer

An **authority** under a protocol defines who currently holds rights, in which generation, and under what conditions. For example:

```text
resource = order-scheduler
currentEpoch = 42
owner = scheduler-B
```

Ownership must rest on state with appropriate consistency, not be inferred from a local timestamp or hostname.

### 2.3. Committed Writer

A leader can receive a request yet **fail to commit** due to missing quorum or unmet transaction conditions. Only requests that pass the protocol's commit conditions count as successful under that guarantee.

Therefore:

> **Two nodes thinking they are leader does not automatically mean both nodes can commit conflicting histories in a properly implemented consensus system.**

The flaw may lie purely in *client or process perception*, while the consensus write path still rejects the unauthorized side.

### 2.4. Stale Writer

An actor that once held authority, later lost it, and still sends delayed write commands. This is a major source of risk **even when internal database coordination works correctly**.

## 3. A Complete Split-Brain Timeline

Suppose A, B, and C share a data group, and B and C remain connected while A is isolated.

```mermaid
sequenceDiagram
    participant XA as Client region A
    participant A as Node A / old leader
    participant Q as Group B,C / majority
    participant XB as Client region B

    Note over A,Q: T0: A is recognized leader
    Note over A,Q: T1: Network partition A | B,C
    Note over A: A may still think it is leader
    Q->>Q: Elect new leader B by quorum
    XA->>A: WRITE order X
    XB->>Q: WRITE order Y
    Note over A: A lacks quorum for strong commit
    Note over Q: B can commit if protocol allows
    A-->>XA: Should reject/timeout if lacking authority
    Q-->>XB: ACK per commit contract
    Note over A,Q: Network recovers, history synchronizes
```

In a sound consensus protocol, A **must not confirm a strong commit** once it has lost required conditions. A may still execute code, yet it cannot legally produce a committed log conflicting with B under the same contract.

### 3.1. When Do Invalid Writes Actually Happen?

Errors appear when:

- A returns business success before reaching a commit quorum.
- A replica allows unconstrained local writes and the application mistakes them for global writes.
- Force-promotion creates two primaries in two groups without a shared protocol.
- Another storage system is unaware of the new leader and still accepts A's writes.
- A script writes via a bypass path skipping epoch checks.
- Two independent deployments share an external resource while coordinating only within their own scope.
- An active–active system intentionally accepts both writes even though business rules require exclusivity.
- A counter/term rolls back after a restore, issuing the same generation to two holders.

### 3.2. Network Recovery Does Not Undo Sent Promises

If A and B already sent "Booking Confirmed" emails or the gateway captured funds, replica convergence does not cancel those side effects.

Recovering consistent data is one step; **repairing business consequences** may require refunds, cancellations, audits, and customer notifications.

## 4. Why Can a Node Not Know for Sure That the Other Died?

In a distributed system, A sends an RPC to B and gets no reply. This may happen because:

1. B crashed.
2. B is alive, yet the A→B network failed.
3. B received the request, yet the B→A response was lost.
4. B hit a stop-the-world GC pause.
5. B is overloaded and queueing slowly.
6. Routing, TLS, or DNS failed.
7. B's disk I/O is too slow to finish.
8. Both are alive yet cannot see each other over the same network path.
9. The configured timeout is too low for actual latency.

A heartbeat timeout **does not prove a node is dead**. It only indicates the node failed to respond within the failure detector's observation window.

### 4.1. False Suspicion

If A misses B's heartbeat, A may suspect B died and declare itself leader. B misses A's heartbeat and does the same. If both proceed **independently without a quorum or epoch protocol**, split-brain occurs.

### 4.2. Failure Detectors Serve Liveness, Not Safety

Timeouts are valuable so clusters quickly notice trouble and attempt recovery. Yet preserving a single recognized leader requires **election and commit rules backed by sufficiently consistent shared state**.

### 4.3. A GC Pause Looks Like a Partition Externally

A process paused for 45 seconds stops answering heartbeats. Another group may elect a new leader. When the old process resumes, it still holds variables and uncancelled tasks. You must assume it **can keep sending commands** unless protected.

## 5. Safety and Liveness: Two Goals That Must Be Separated

**Safety:** never produce two committed outcomes violating the protocol's invariant.

Example: never allow two primaries to commit conflicting logs for the same consensus group.

**Liveness:** under specified conditions, the system can keep processing and making progress.

Example: after A crashes, B/C can elect a new leader.

### 5.1. Tradeoff During a Partition

When the network splits A | B,C, a majority-quorum group typically:

- Lets B,C continue **if** they have a valid leader and meet protocol rules.
- Prevents minority A from committing under a strong contract.
- Rejects or times out requests on A even though A is running.

This sacrifices request completion on one side to preserve safety. Liveness mechanisms like election timeouts must never break commit rules.

### 5.2. "Zero Split-Brain" Does Not Mean Everything Is Available

A cluster can stay safe by having every group reject writes whenever authority cannot be established. Yet it lacks availability in that state.

Policies must match business requirements—not solely the goal "two leaders never happen."

## 6. Majority Quorums: Why Can Two Sides Not Both Be a Majority?

With \(N=3\) voting members, a majority is:

\[
Q=\left\lfloor \frac{N}{2}\right\rfloor+1=2
\]

Possible majority sets:

```text
{A,B}
{A,C}
{B,C}
```

Any two sets share at least one common member.

With \(N=5\) and majority \(Q=3\), any two three-member subsets of the same fixed membership must also intersect.

### 6.1. Simple Proof of Intersection

Two disjoint sets, each with at least \(Q\) members, would require at least \(2Q\) distinct members. Since:

\[
2Q>N
\]

within an \(N\)-member set, two majority sets cannot be completely disjoint.

Quorum intersection is a core ingredient for consensus, yet **it alone does not prove all conditions of linearizability**.

### 6.2. Counting Nodes Alone Is Not Enough

Protocols like Raft/Paxos also need:

- Terms/ballots.
- Voting rules.
- Valid leader identification.
- Log matching or history-consistency mechanisms.
- Persistence of promised state.
- Commit rules.
- Membership changes preserving valid intersection.
- Crash and restore recovery.
- Read consistency rules.

A homegrown "quorum" counting two HTTP 200s while ignoring terms/log versions cannot prevent split-brain.

### 6.3. Even or Odd?

In many majority layouts, three voting members tolerate losing one member, while four members also typically tolerate losing only one member to retain a quorum of three. That makes odd numbers more efficient for fault-tolerance ratios.

However, real designs depend on placement, witnesses, data nodes vs. voters, and protocol. Never add voters just to raise node counts without analyzing quorums and failure domains.

## 7. Quorum Does Not Mean Both Sides Must Halt

When A | B,C:

```text
A:   1 / 3 votes
B,C: 2 / 3 votes
```

If B,C hold quorum, a valid leader in B/C can commit. Minority A cannot commit to the same consensus group under the contract.

If clients can reach only A, they see errors even while the rest of the system operates. If routers have a path to B/C, rerouting restores service.

### 7.1. Availability Is a Property of the Request Path

A service may have quorum in B,C, yet if a proxy near A cannot reach B,C, users near A still see `503` or timeouts.

### 7.2. An Old Leader Might Serve Stale Reads

If the API allows local eventual/serializable reads, A can return stale data per contract. However, it must not return stale values **as a linearizable read** after B/C have committed newer writes when strong reads are promised.

### 7.3. Quorums and Cross-Cluster Data

Two **separate clusters**, each holding its own majority, writing to one shared external resource do not share a common quorum to protect invariants outside either cluster. Each cluster being internally sound does not make writes to the shared external resource exclusive.

## 8. Terms, Epochs, and Generations: Ordering Leadership

A **term/epoch** is a generation number managed by an authority. Each leader election or ownership grant receives an increasing generation.

Example:

```text
Term 17 -> Leader A
A is isolated
Term 18 -> Leader B
A resumes, carrying term 17
```

A member learning of term 18 per protocol rejects leadership/append requests from older terms that violate rules. However, **another external database does not automatically know about term 18** without a guard.

### 8.1. Why Should Epochs Increase Monotonically?

If after a failover the authority accidentally reverts to term 16 or reuses 17, clients and target resources cannot reliably tell old generations from new ones.

State issuing generations requires proper durability and consistency. Restoring from an old snapshot must follow a recovery protocol rather than restarting counters.

### 8.2. Epochs Require a Comparison Scope

Term 18 on shard A does not compare meaningfully with term 200 on shard B. You can use:

```text
(resourceId, epoch)
```

or a tuple including cluster/incarnation ID:

```text
(clusterGeneration, resourceGeneration)
```

Depending on design, **compare only within the same namespace and authority**. A larger number coming from an unauthorized cluster must not be treated as a valid token.

### 8.3. Epochs Are Not Authentication

If an external user can call an API:

```text
write(resource, epoch=999999)
```

and the server accepts simply because the number is higher, that is an authorization vulnerability or lock-poisoning flaw. Epochs must be bound to genuine issuance and authenticated callers.

## 9. Raft: Two Nodes Claiming Leadership Cannot Both Commit Two Histories

Raft is a leader-oriented consensus protocol. A node may briefly believe it holds leadership after becoming isolated. Yet in a sound implementation with persistence, voting, terms, and commit rules:

- The minority leader cannot commit new log entries requiring a majority.
- The majority can elect a leader in a higher term.
- The old node discovers the higher term upon reconnecting and transitions roles.
- Committed entries obey Raft's safety properties.

### 9.1. Conceptual Timeline

```text
T0  A leader term 9, has quorum.
T1  A split from B,C.
T2  B,C elect B term 10.
T3  B appends/commits entry X by majority.
T4  A still holds state isLeader(term 9).
T5  A receives write Y yet cannot majority-commit.
T6  A reconnects, sees term 10 and steps down.
```

If A returned **business success** for Y at T5 without a commit guarantee, that is a bug in ACK/application semantics—not Raft's commit rule requiring Y to be accepted.

### 9.2. A Higher Term Alone Is Insufficient If the Log Is Wrong

Leader election rules and log safety require checking log freshness/entries. Simply incrementing a term and picking an arbitrary node can lose committed entries.

### 9.3. Membership Changes Need a Protocol

Changing voting members from `{A,B,C}` to `{A,D,E}` cannot be applied arbitrarily on two independent sides. Algorithms use joint consensus or reconfiguration rules preserving intersection; never add/remove members via scripts bypassing the consensus engine's contract.

### 9.4. Consensus Only Protects Its Own State

Raft keeps the cluster's log safe, yet does not automatically cover:

- Charge requests to a payment gateway.
- Object puts to external storage.
- Emails already sent.
- Updates to a Redis key outside the group.
- A worker writing SQL/NoSQL outside the consensus state transaction.

This is where stale leaders require **fencing at the destination**.

## 10. Leases Do Not Make Old Processes Vanish

A lease is time-bounded authority, typically requiring keepalives.

```text
A acquires lease token 41, TTL 15s.
A runs job.
A hits 30s GC pause.
A's lease expires.
B is granted lease token 42.
B updates result.
A resumes, sends stale write.
```

The lock service behaved properly, yet A can still emit writes.

### 10.1. Timeouts and Clocks

Never treat:

```text
localNow < expiresAt
```

as absolute proof A still holds authority when clocks can skew, processes can pause, networks can delay, or authority already transferred. Local monotonic clocks help clients stop early, yet never replace target-side guards.

### 10.2. Failed Renewals

A worker that misses a renewal ACK does not know whether renewal succeeded. The conservative policy is pausing new side effects, re-verifying authority per contract, and still relying on target guards for in-flight writes.

### 10.3. Late Releases

A might call release after A's lease expired and B already acquired it. An unconditional `DELETE lockKey` from A would delete B's lock. Release must verify owner/generation **in the same atomic operation**.

### 10.4. Late Session Callbacks

Not receiving a session-lost event does not prove the session is still valid. A could be paused and not yet have processed the callback after the authority revoked ownership.

## 11. Fencing Tokens: Carrying Authority Generations to the Write Target

A **fencing token** is a monotonically increasing generation for recognized ownership grants.

```text
A is granted token 41.
A loses lease.
B is granted token 42.
```

Storage persists a generation watermark and performs an atomic compare-and-write:

```text
B sends write(valueB, token=42):
  if 42 >= highestSeenFence:
     highestSeenFence = 42
     value = valueB
     ACK

A sends write(valueA, token=41):
  if 41 < highestSeenFence(42):
     REJECT STALE_FENCE
```

Thus a command from A arriving **after the target recognized token 42** cannot overwrite B's output.

### 11.1. Properties of a Token

1. Increases with each new grant.
2. Never reused within the same resource scope.
3. Never rolls back across authority failover/restore.
4. Issued by an authority with appropriate consistency.
5. Never use random UUIDs instead of **ordering**.
6. Passed with every protected mutation.
7. Checked **atomically at the target**.
8. Does not replace authentication/authorization.
9. Safe against overflow and encoding issues (e.g., 64-bit integer).
10. Has a recovery protocol if generation state is ever suspected wrong.

### 11.2. Owner UUID Differs from Fencing Token

```json
{
  "resourceId": "daily-report",
  "ownerId": "5cfa412c-93db-41fa-84ee-4e74f10c8210",
  "fence": 42,
  "leaseState": "ACTIVE"
}
```

`ownerId` ensures the right holder releases or renews. `fence` determines which generation is newer. Two different UUIDs carry no generation order under lexicographical comparison.

### 11.3. A Target That Ignores the Token Makes the Token Meaningless

If an application simply sends:

```text
PUT /reports/daily.json
X-Fencing-Token: 42
```

while object storage ignores the header and overwrites unconditionally, A with token 41 can arrive later and overwrite. You need conditional mutations/ETags or a guarding proxy that enforces it.

## 12. Crucial Limitation: Highest-Seen Fence Differs from Current Authority

There is a gap you must understand clearly.

```text
T0 Target highestSeenFence = 41.
T1 A's lease expires.
T2 Authority grants B token=42.
T3 Target has not seen token 42 yet.
T4 A sends write with token=41.
T5 B only now sends write with token=42.
```

At T4, if the target only checks `token >= highestSeenFence`, 41 can still be accepted.

Therefore, **highest-seen fencing** guarantees:

> Once the target has recognized generation 42, the target rejects writes with generation 41 arriving afterward.

It **does not automatically guarantee**:

> At the exact instant the authority grants generation 42, every resource immediately rejects every generation-41 write.

### 12.1. Registering the Fence at the Target

B can call:

```text
registerFence(resource, 42)
```

and begin business writes only after the target confirms. Then stale writes arriving after registration are blocked. Still, a window can exist between granting at the authority and registering at the target.

### 12.2. Want Immediate Write Prohibition Upon Ownership Transfer?

Stronger designs are required, such as:

- Owner/generation state and mutations living inside **the same authoritative consistency domain**.
- Transactions/conditional writes checking the current authorized generation at commit time.
- A proxy service enforcing mutations and atomic guards.
- Ownership handoff protocols with an explicit linearization point obeyed by writers.

An RPC asking a lock service "do I still hold authority?" followed by a separate write RPC **still has a TOCTOU window**, since authority can change between the two calls.

### 12.3. Fencing Does Not Stop Out-of-Order Writes Within the Same Generation

B with token 42 issues updates `revision 10→11` and `11→12`. If the network reorders them, both carry token 42. You also need CAS revisions, per-operation sequences, or monotonic checkpoints—not tokens alone.

### 12.4. Design With currentAuthorizedFence

If the DB stores `currentEpoch=42` and writes match only when `workerEpoch==currentEpoch` in the same atomic mutation, A with token 41 is blocked. To protect from the exact moment of handoff, updating `currentEpoch` and commit rights must share the same defined consistency boundary.

## 13. Split-Brain and Data Loss from Asynchronous Primary Replication

Not every primary–replica system uses consensus on every write.

Scenario:

```text
A primary receives write X and ACKs at weak level.
X has not replicated to B yet.
A is isolated/crashes.
B is promoted to primary.
B does not have X.
A client reads B and does not see X.
```

This is a **rollback/lost acknowledged write** risk under the deployment's durability/write-concern settings. If A keeps accepting writes while B has been promoted, two diverging histories and data-layer split-brain occur.

### 13.1. What Does ACK Mean?

An ACKed request may mean only:

- Reached the process.
- Written to memory/cache.
- Persisted to local log.
- Replicated to some replicas.
- Accepted by majority/quorum.
- Transaction committed.
- Placed in a durable queue.

Never lump these levels into one generic "success" when analyzing split-brain.

### 13.2. Reducing Risk

- Choose suitable write concern/durability.
- Use proper election/quorum protocols.
- Prevent old primaries from continuing strong business writes.
- Fence external side effects.
- Maintain an idempotency/operation ledger.
- Avoid force-promoting by discarding unreconciled data.
- Audit restore/failover semantics and unknown ACK cases.

## 14. Active–Active Multi-Writer: Two Writers Can Be Intentional, Not an Election Bug

Some distributed systems intentionally allow multiple regions to accept writes simultaneously. This is **multi-writer replication**.

Example:

```text
Region A: updates profile.displayName = "Mai"
Region B: updates profile.displayName = "Lan"
```

When the network heals, conflicts can arise. Having two writers here **is not necessarily misconfigured split-brain**, because the application deliberately accepts concurrent writes under a defined contract.

### 14.1. Yet Invariants Still Need Protection

If two regions both confirm selling the last ticket, later conflict resolution cannot make both promises true.

### 14.2. Handling Approaches

- Last-write-wins with lost-update risk.
- Version vectors / causal metadata.
- CRDTs suited for commutative operations.
- Ownership per tenant/key/region.
- Escrow/pre-allocated quotas.
- Conditional mutations at one authoritative source.
- Business conflict resolution, reconciliation, and compensation.

### 14.3. Do Not Call Every Conflict Split-Brain

When multi-writer intentionally allows concurrent updates with documented merge rules, conflicts are normal model behavior. When a resource is designed single-writer yet two actors claim ownership, that is split-brain in the classic sense.

## 15. Classifying Consequences by Business Invariant

| Resource | If two writers both confirm | Consequence |
|---|---|---|
| Last ticket | Two `CONFIRMED` orders | Oversell / double booking |
| Wallet | Two debits from same stale balance | Incorrect / negative balance |
| Scheduler leader | Two dispatches for same job | Duplicate processing |
| Inventory counter | Two updates from stale snapshot | Lost update |
| Object `latest.json` | Old writer overwrites newer output | Stale report |
| Permission policy | Old owner grants after revocation | Security vulnerability |
| Schema migration | Two competing migrations | Data corruption |
| Email notification | Sent twice | Hard to recall |
| Payment gateway | Charged twice | Financial dispute |
| Cache rebuild | Old version replaces new | Stale UI |
| Telemetry append | Two batches with same ID | Duplicate records |
| CRDT counter | Concurrent increments across regions | Mergeable if protocol fits |
| Independent comments | Two comments with distinct IDs | Both can be kept |

Choose safeguards based on **reversibility/compensability** and strict invariant requirements—not RPS alone.

## 16. Scheduler Split-Brain: Consensus Works, Yet Jobs Still Go Wrong

A scheduler uses a lock service to elect a leader:

```text
A holds lease epoch 9.
A starts running job.
A hits GC pause.
A's lease expires.
B is granted epoch 10.
B runs job, stores result.
A resumes and stores stale result.
```

The lock service transferred authority properly, yet the job/result store might still accept A.

### 16.1. Required Flow

```mermaid
flowchart TD
    L["Lock authority grants epoch"] --> W["Worker computes"]
    W --> R["Target resource API"]
    R --> C{"Allowed epoch and matching revision?"}
    C -->|Yes| K["Commit mutation atomically"]
    C -->|No| X["STALE_FENCE / VERSION_CONFLICT"]
```

### 16.2. Cooperative Stopping Is Still Needed

Once A discovers it lost its lease, it should stop starting new tasks, cancel cancellable work, and stop renewing. Yet cooperative stopping never replaces target-side guards.

### 16.3. Message Brokers Can Deliver Old Events Late

A with epoch 9 emits an event before losing its lease, and the broker delivers it after B with epoch 10 updated state. Consumers must know when to discard stale-epoch events or use appropriately scoped source versions/idempotency.

Checking leadership only at the publisher is insufficient if real side effects happen at consumers.

## 17. MongoDB: Elections, Primary, and Write Concern

MongoDB replica sets use elections and primary/secondary roles. When a primary is isolated, eligible members can elect a new primary per protocol. An old primary may lose write capability or step down depending on topology events.

### 17.1. Do Not Equate Primary Preference with Commit Authority

Clients may still hold cached connections/metadata pointing to old primary A, yet servers and drivers must handle state-change errors and retry according to recognized topology.

### 17.2. Majority Write Concern

Example:

```javascript
db.orders.insertOne(
  {
    _id: "O42",
    sku: "SKU-42",
    status: "PENDING"
  },
  {
    writeConcern: { w: "majority", wtimeout: 3000 }
  }
);
```

Understand:

- Majority ACKs per deployment contract strengthen durability across certain failovers.
- Without majority, writes may time out or fail to ACK.
- `wtimeout` does not prove the write did not occur: commit outcome may be unknown, requiring lookup/idempotency.
- Weaker write concerns can ACK early and face rollback across failovers under the failure model.

Never return "order confirmed" merely because one node received the write if business logic requires more.

### 17.3. Conditional Updates on the Target Record

Suppose a reliably managed leader epoch is registered in the document:

```javascript
db.jobs.insertOne({
  _id: "JOB-42",
  currentEpoch: NumberLong("10"),
  revision: NumberLong("7"),
  status: "RUNNING",
  checkpoint: NumberLong("300")
});
```

Worker B in epoch 10 writes a checkpoint only if revision still matches:

```javascript
const result = db.jobs.updateOne(
  {
    _id: "JOB-42",
    currentEpoch: NumberLong("10"),
    revision: NumberLong("7")
  },
  {
    $set: {
      checkpoint: NumberLong("350")
    },
    $inc: { revision: NumberLong("1") }
  }
);

if (result.matchedCount !== 1) {
  // Re-check: stale epoch, revision conflict,
  // missing job, or invalid state.
}
```

If A sends epoch 9, the filter fails to match. Because check and update happen in **the same document mutation**, there is no separate read-then-write window.

### 17.4. Registering a New Epoch

An authorized service can advance the epoch:

```javascript
db.jobs.updateOne(
  {
    _id: "JOB-42",
    currentEpoch: { $lt: NumberLong("11") }
  },
  {
    $set: {
      currentEpoch: NumberLong("11")
    }
  }
);
```

Restrict authorization for this operation and use generations genuinely issued by the authority. If the target has not yet received epoch 11, epoch 10 can still match; the **registration gap** must be accounted for when stating guarantees.

### 17.5. Guard and Payload in Different Documents

If the guard lives in document A and the payload in document B, two separate writes are not automatically atomic. When invariants span both, use a multi-document transaction if appropriate or place the conditional commit point on the same aggregate.

### 17.6. Do Not "Fix" Failovers by Arbitrarily Forcing a Primary

Forcing reconfiguration or recovering a primary from an insufficiently up-to-date replica can cause data loss or unwanted topologies. Follow vendor documentation and runbooks—never turn emergency procedures into routine steps.

## 18. Redis Sentinel and Redis Cluster: Do Not Equate Failover with Consensus Commit

Redis runs in multiple topologies, such as primary–replica with Sentinel or Redis Cluster. Replication and failover characteristics must be evaluated for your exact version and configuration.

### 18.1. Asynchronous Replication

Scenario:

```text
A primary receives SET key=v2, returns ACK.
A crashes before replica B receives v2.
B is promoted.
GET key on B sees v1.
```

This is the risk of data ACKed at the chosen level before replicating. If A recovers and stale clients still talk to A, divergent state can appear depending on timing and topology.

### 18.2. Sentinel and Primary Discovery

Sentinel provides monitoring and automatic failover using its own voting/quorum mechanism. However, never infer:

- Every write ACKed on the old primary exists on the new primary.
- Partitioned regions can never experience divergence.
- A Redis lock with TTL automatically protects writes to another DB.
- A successful leader election creates cross-system transactions.

### 18.3. Redis Cluster

Redis Cluster uses hash slots and rules around failover, availability, cluster size, and configuration. A minority/network partition can stop accepting writes under corresponding modes, yet not every deployment matches the guarantees of a linearizable consensus database.

Clients must handle routing changes, `MOVED`/`ASK`, retries, and replication failure models. Never assume a command sent whose ACK was lost did not execute.

### 18.4. Redis SET NX PX Locks

```redis
SET lock:job42 owner-b07 NX PX 15000
```

This acquires a key-based lease. The owner ID lets the right holder release it; **it is not a monotonically ordered fencing token**.

Lua compare-and-delete script:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner ID
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

A late release from A will not delete B's lock. However, this script protects only **the lock key inside Redis**—it does not stop A after lease expiration from writing to MongoDB or object storage.

### 18.5. INCR Counters Also Have Limits

A Redis `INCR` is atomic on an instance, yet if replication/failover allows issued counter values to roll back, tokens can be reused. For strict fencing, the authority must guarantee sequence continuity across the failure model. Never decouple sequence generation from grant protocols or let owners pick generations themselves.

## 19. etcd: Consensus/Leases Do Not Automatically Kill Stale External Writers

etcd uses consensus to manage KV pairs, revisions, leases, and concurrency primitives. It can serve as a solid authority for many coordination tasks when used with the right APIs, consistency modes, and protocols.

### 19.1. Authority With Leader/Quorum

A minority member generally cannot commit mutations requiring a quorum. The majority can elect a new leader and proceed.

### 19.2. Revoked/Expired Leases

When A loses its session/lease, attached keys can be deleted per semantics. B can acquire. A may still be running when it wakes from a pause.

### 19.3. Using Revisions as Generations Must Follow Protocol

In some lock patterns, the contender key's creation revision serves as an ordering/fencing token. Still:

- Never assume a lease ID is a monotonically increasing fencing number.
- Never use a revision from a key unrelated to the grant.
- Protect against reuse across disaster recovery/restores.
- External target DBs must enforce the token inside mutations.

### 19.4. Linearizable Check Followed by External PUT Still Races

```text
if etcd says worker A owns lock:
    externalDb.put(...)
```

Between check and put, the lease can expire. To protect effects, targets need atomic generation guards or an authority–write protocol sharing a linearization point.

## 20. ZooKeeper: Session Expiration and Ephemeral Sequential Locks

ZooKeeper uses sessions and ephemeral znodes; a lock recipe can create ephemeral sequential nodes:

```text
/locks/job42/lock-0000000101
/locks/job42/lock-0000000102
```

The client owning the eligible node per recipe holds the lock. When A's session expires, its ephemeral node disappears and B can take over.

### 20.1. Risk of Stale Processes

A hits a GC pause longer than the session timeout. Later A resumes and writes to an external store. ZooKeeper cannot stop A's CPU from executing.

### 20.2. Sequences and Fencing

Sequential node numbers can support fencing if acquisition protocol, scope, and continuity across namespace/cluster restores are handled properly. Target-side enforcement is still required; node order inside ZooKeeper alone cannot protect an external object store.

### 20.3. Watchers Are Not Proof of Authority

Not receiving a session-lost watcher event does not mean A still holds authority. Delayed event processing, disconnects, or overload can leave local state stale.

## 21. Cassandra: Leaderless Replication Is Not Primary Split-Brain

Apache Cassandra typically has no single primary/leader per partition in the MongoDB sense. Coordinators accept requests and contact replicas according to consistency levels.

In certain failure scenarios, multiple sides can perform writes allowed by the chosen consistency level; replicas later reconcile via timestamps/repair protocols.

### 21.1. Why Not Label It "Two Cassandra Leaders"?

When an architecture intentionally has no unique leader per key, accurate descriptions are **concurrent writes, replica divergence, or consistency conflicts**, not necessarily leader-election split-brain.

### 21.2. CL=ONE and CL=QUORUM

With replication factor 3 in one data center:

- `ONE` lets reads/writes complete with one eligible replica per contract.
- `QUORUM` requires the corresponding quorum.
- In a 1|2 partition, the single-replica side cannot satisfy `QUORUM`, yet weaker-CL writes may still succeed.

Never treat `CL=ONE` as a **serializable business transaction**.

### 21.3. LWW and Timestamps Do Not Protect Every Invariant

Concurrent writes can be resolved by timestamp depending on schema/engine semantics. LWW can drop a valid update.

Creating an order under uniqueness or decrementing inventory requires appropriate primitives, such as lightweight transactions within supported scope or an authority/escrow model. Merely raising consistency levels does not turn multi-row workflows into atomic transactions.

### 21.4. Tombstones and Recovery

If a replica stays offline long enough to miss deletions, watch repair and tombstone retention to prevent deleted data from resurrecting. This is a data-sync risk tied to long partitions, not simply "an old node returning as leader."

## 22. DynamoDB and Global Tables: Multi-Region Has Its Own Contract

DynamoDB provides conditional writes, transactions, and replication options. Distinguish **a single authoritative region/table** from **multi-region global tables** under actual mode settings.

### 22.1. Conditional Writes on an Item

Suppose a guard record:

```json
{
  "PK": "JOB#42",
  "SK": "STATE",
  "currentEpoch": 12,
  "revision": 6,
  "status": "RUNNING"
}
```

Worker with epoch 12 updates only when generation and revision match:

```json
{
  "TableName": "Jobs",
  "Key": {
    "PK": {"S": "JOB#42"},
    "SK": {"S": "STATE"}
  },
  "UpdateExpression": "SET #st = :next, revision = revision + :one",
  "ConditionExpression": "currentEpoch = :epoch AND revision = :rev",
  "ExpressionAttributeNames": {
    "#st": "status"
  },
  "ExpressionAttributeValues": {
    ":next": {"S": "COMPLETE"},
    ":epoch": {"N": "12"},
    ":rev": {"N": "6"},
    ":one": {"N": "1"}
  }
}
```

The condition evaluates under item-mutation semantics at the operation site, blocking stale epochs **provided the new epoch was properly registered**.

### 22.2. Do Two Regions Share the Same Local Guard?

In a global-table mode where regions accept writes independently and resolve conflicts via asynchronous replication, a conditional write succeeding in region A **does not prove** its condition prevented a concurrent write in region B.

For example, both A and B reading `available=1` on separate replicas and decrementing locally can yield two confirmations. Verify global table consistency modes, single-writer ownership, or escrow/quotas.

### 22.3. Modes and Features Evolve by Service

Do not assume all DynamoDB global tables share one single consistency model. Multi-region modes/capabilities evolve over time. Always verify documentation for your exact mode and transaction scope.

### 22.4. GSIs Are Not Guards

A GSI query can be eventual. To enforce authority/uniqueness, use the authoritative key and conditional writes/transactions—never treat "not found in GSI" as proof an item was not created.

## 23. Object Storage: You Cannot Fence With an Ignored Header

Two workers write the same key:

```text
B epoch=12 -> PUT reports/latest.json = versionB
A epoch=11 -> PUT reports/latest.json = versionA (arriving late)
```

If the API is just an unconditional PUT, A can overwrite B. Putting `epoch` in the request body or logs does nothing by itself.

### 23.1. Immutable Artifacts + Authoritative Pointer

One approach:

```text
reports/job42/epoch-11/result.json
reports/job42/epoch-12/result.json
```

Each worker writes only to an artifact keyed by its generation. A conditional document/item holds:

```json
{
  "jobId": "42",
  "currentEpoch": 12,
  "currentResultObject": "reports/job42/epoch-12/result.json",
  "revision": 8
}
```

B commits the pointer via CAS/epoch. Late A can still create its stale artifact, yet cannot revert the pointer back to generation 11.

### 23.2. Handling Orphan Artifacts

- Artifact write succeeded, pointer commit failed.
- Old generation finished very late.
- Retries uploaded the same object multiple times.
- Misconfigured TTL/delete lifecycle rules.
- Backups still retain older copies.

Use operation-state cleanup, retention policies, and reconciliation. Never scan for "file with newest timestamp" and treat it as the official output.

### 23.3. Conditional Object Writes

If object storage supports `ETag`/`If-Match`/`If-None-Match` or appropriate versioning, you can use those as guard primitives. Verify the exact API semantics and atomicity rather than assuming every provider shares one contract.

## 24. Payments and Emails: Database Fencing Does Not Protect External Side Effects

Suppose A and B both run a payment workflow. The Orders DB already holds fence 12, so A with epoch 11 cannot modify the order. Yet A can still call the payment gateway:

```text
POST /charge(order42, amount=100)
```

If the gateway does not check epochs, the charge can go through even though the Orders DB rejected the update.

### 24.1. Provider-Side Idempotency

Use an idempotency key stable per **logical payment intent**, not per worker:

```text
Idempotency-Key: charge-order42-v1
```

When A/B/retries execute the same logical charge, the gateway can return the same outcome per provider contract. Key retention windows, scope, body-equality rules, and semantics must be verified.

### 24.2. Authoritative Payment Intent

A flow:

1. Transaction/conditional claim creates a unique payment intent.
2. Authorized worker processes the intent.
3. Call gateway with the intent's idempotency key.
4. Record result or unknown outcome.
5. Reconcile with the gateway before retrying side effects.
6. Transition state via conditional mutation.
7. If needed, run compensation/refunds per business workflow.

### 24.3. Emails Cannot Be "Unsent"

Even if the DB rolls back an email job created by an old leader, a sent email cannot be recalled. Use a durable outbox/unique notification ID and dispatcher deduplication; if the provider lacks idempotency, accept and mitigate duplicate risk via UX and operations.

## 25. Outboxes and Event Processing When Two Leaders Publish

A workflow writes to a database and publishes an event to a broker:

```text
db.update(order)
broker.publish(OrderConfirmed)
```

If a worker crashes between steps or an old leader publishes late, state and events diverge.

### 25.1. Transactional Outbox

Within the same transaction/commit domain where supported:

- Write business state.
- Write an outbox record with an event ID.
- A publisher reads the outbox and publishes asynchronously.

Consumers handle events idempotently since delivery can be at-least-once.

### 25.2. Epochs at Consumers

If events carry `writerEpoch`, consumers can use epochs for fencing only when:

- The epoch belongs to the right resource scope.
- There is authoritative state or a valid high-water mark.
- Condition checks and side effects are protected.
- Highest-seen registration limits are acceptable if targets only see arrived epochs.

### 25.3. Broker Order Differs from Commit Order

A with epoch 11 may send a message before B with epoch 12 commits, yet the broker delivers A's message afterward. Client timestamps and arrival order cannot determine which message is newer.

Use operation IDs, source entity revisions/epochs, and a business state machine.

## 26. Java 17: Simulating a Target-Side Epoch Guard

The code below simulates a resource **inside a single JVM**. It illustrates atomic generation and version checking, **not a distributed lock implementation**. In production, enforce this in a database or service with appropriate consistency.

```java
import java.util.Objects;

public final class EpochGuardedJob {
    private long currentEpoch = 0L;
    private long revision = 0L;
    private String result = "";

    // Service authorized to register new epoch.
    public synchronized void registerEpoch(long epoch) {
        if (epoch <= currentEpoch) {
            throw new IllegalStateException("EPOCH_NOT_ADVANCING");
        }
        currentEpoch = epoch;
    }

    public synchronized long commit(
            long workerEpoch,
            long expectedRevision,
            String newResult
    ) {
        Objects.requireNonNull(newResult);

        if (workerEpoch != currentEpoch) {
            throw new IllegalStateException("STALE_EPOCH");
        }

        if (expectedRevision != revision) {
            throw new IllegalStateException("VERSION_CONFLICT");
        }

        result = newResult;
        revision++;
        return revision;
    }

    public synchronized Snapshot snapshot() {
        return new Snapshot(currentEpoch, revision, result);
    }

    public record Snapshot(
        long epoch, long revision, String result
    ) {}

    public static void main(String[] args) {
        var job = new EpochGuardedJob();

        // Old leader A.
        job.registerEpoch(11);
        Snapshot oldSnapshot = job.snapshot();

        // Worker A pauses; B receives new authority.
        job.registerEpoch(12);
        job.commit(12, job.snapshot().revision(), "B's output");

        // A resumes and tries to write with old generation.
        try {
            job.commit(
                11,
                oldSnapshot.revision(),
                "A's stale output"
            );
            throw new AssertionError("Stale write accepted");
        } catch (IllegalStateException expected) {
            System.out.println(expected.getMessage());
            // STALE_EPOCH
        }

        System.out.println(job.snapshot().result());
        // B's output
    }
}
```

### 26.1. What This Code Proves

- After `registerEpoch(12)`, token 11 is rejected.
- Revisions are independent of generations, so even a worker in the same epoch cannot overwrite based on a stale snapshot.
- Epoch checking and writing are atomic **within the simulated process**.

### 26.2. What This Code Does Not Prove

- There is no real epoch-issuing authority.
- `synchronized` does not protect across multiple JVMs/nodes.
- There is no durable persistence or crash recovery.
- There are no network partitions, read quorums, or leader term protocols.
- External payment/email/file side effects are unprotected.
- Before the new epoch is registered at the target, the old epoch would still be accepted under current state.
- Any caller could invoke `registerEpoch` unless the application enforces authorization.

This example explains **the atomic check point**, not a complete production design.

## 27. A Safer Ownership Transfer Protocol

Consider a resource where the application requires: **once new ownership starts, every subsequent mutation must belong to the new owner**.

A design can rely on authoritative resource state:

```json
{
  "resourceId": "JOB-42",
  "ownerId": "worker-B",
  "epoch": 12,
  "leaseDeadline": "... authority-defined ...",
  "revision": 18,
  "status": "RUNNING"
}
```

### 27.1. Acquire/Reassign

A transaction/conditional mutation must:

1. Verify the previous owner's authority expired or was relinquished per contract.
2. Issue a fresh, non-reused epoch.
3. Persist the current owner/epoch.
4. Commit at a source with suitable consistency.
5. Return the epoch to the new owner.

### 27.2. Business Writes

Each mutation succeeds only if:

```text
request.ownerId == stored.ownerId
AND request.epoch == stored.epoch
AND expectedRevision == stored.revision
AND businessPredicateIsValid
```

Condition and mutation must be atomic. Across multiple items/invariants, use an appropriately scoped transaction/algorithm.

### 27.3. Renew

Renewals need conditional updates matching **exact owner and epoch**. A late renewal from A must never extend A's lease after B has acquired.

### 27.4. Release

Releases also require owner/epoch equality. An unconditional `DELETE` can wipe out the new generation's authority.

### 27.5. Expiration Time

If lease state resides in a database, expiration predicates must use a well-defined clock model—never let clients declare expiration using uncontrolled local clocks. Some models rely strictly on server time or a dedicated lease authority with defined semantics.

## 28. Wait, Reject, or Tentatively Accept During Split-Brain?

Every API must clarify:

| Policy | Behavior when authority cannot be verified | Tradeoff |
|---|---|---|
| **Bounded wait** | Wait for quorum/leader within deadline | Latency, backlogs |
| **Reject** | Return error if write authority is insufficient | Lower availability, invariant preserved |
| **Tentative accept** | Persist durable command/pending for reconciliation | Smoother UX, not yet business success |
| **Local write with merge** | Accept updates across regions | Only valid for operations with valid merge semantics |

### 28.1. Orders Requiring Exclusivity

If stock/reservation authority cannot be verified, never return `CONFIRMED`. You may return:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/json

{
  "error": "WRITE_AUTHORITY_UNAVAILABLE",
  "operationId": "RSV-42",
  "retryable": true
}
```

Only assert an operation did not commit when the service has evidence of that. If the request was already in-flight and lost its ACK, status lookup may be required.

### 28.2. Command Accepted Yet Unconfirmed

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/RSV-42
Content-Type: application/json

{
  "operationId": "RSV-42",
  "status": "PENDING_CONFIRMATION",
  "reservationGuaranteed": false
}
```

Return `202` only after accepting the request under a **defined contract**, such as persisting the command durably in a queue. Never label it "booking succeeded" while the authority can still reject it.

### 28.3. Accepting on Both Sides Does Not Make Invariants Valid

Two people adding independent comments can both be accepted and merged. Two people claiming the last ticket cannot both be confirmed unless proper allocation or compensation is agreed upon.

## 29. Idempotency Helps Retries, Fencing Helps Ownership

Fencing and idempotency address **two orthogonal axes**:

- **Fencing:** an older owner generation cannot overwrite a newer generation.
- **Idempotency:** the same logical operation cannot produce duplicate side effects on retry.

Example write:

```json
{
  "resourceId": "JOB-42",
  "ownerEpoch": 12,
  "expectedRevision": 18,
  "operationId": "COMPLETE-JOB-42",
  "resultRef": "object://jobs/42/epoch-12"
}
```

### 29.1. Lost ACK After Commit

B sends a write and the DB commits successfully, yet the response is lost. B retries with the same `operationId`.

If the target only checks epochs, the same epoch 12 would be allowed to write again. If the action increments a counter or sends an email, it would repeat.

Use an operation ledger or idempotent mutation:

```text
IF operationId has committed:
    return recorded result
ELSE IF epoch and revision valid:
    apply change
    persist operationId + result
COMMIT atomically
```

### 29.2. Do Not Mint a New Operation ID on Retry

On timeout, the client does not know if the operation committed. Generating a new ID makes it look like a second operation. Keep a stable logical ID and reconcile via an authoritative record.

### 29.3. Operation Ledger Must Share an Appropriate Consistency Boundary

Reading a ledger on an eventual replica and not finding a record does not prove the operation failed to commit. If the ledger sits outside the transaction, a safe workflow is needed when one side commits and the other fails.

## 30. Divergent Histories: Data May Not Auto-Merge After a Partition

Suppose an inventory store uses two writable copies during a partition:

```text
History A:
  v10 available=1
  v11 reserve order X -> available=0

History B:
  v10 available=1
  v11 reserve order Y -> available=0
```

Both histories claim "v11 is latest." When the network heals, you cannot simply compare revision 11 and pick randomly.

### 30.1. Last-Write-Wins Loses a Promise

If B wins by timestamp, order X already confirmed on A does not vanish in the real world. You must handle X: cancel, refund, apologize, re-source shipment, etc.

### 30.2. Merging Only Works If Operations Allow It

Two increments on a CRDT counter converge to a net increase of 2. Yet two decisions "grant the sole remaining seat" cannot simply merge into two successes.

### 30.3. Log Reconciliation Needs to Know ACK Levels

A write acknowledged under a weak write concern may roll back per contract. In postmortems, distinguish:

- Received but not durable.
- Locally persisted.
- Replicated.
- Quorum committed.
- Business confirmed.
- External side effect executed.

Never use one blanket term `ACK` for the entire pipeline.

## 31. Split-Brain Recovery: Prioritize Safety Before Reconciliation

When split-brain affecting critical writes is suspected, do not immediately reconnect both histories and let both keep writing.

Reference procedure:

1. **Isolate:** identify which resources, shards, clusters, or regions have multiple owners.
2. **Stop unsafe writes:** shed traffic or fail closed wherever authority cannot be verified.
3. **Determine authority:** rely on quorums/terms/generations and trustworthy commit evidence—not log timestamps alone.
4. **Fence stale owners:** update guards at targets or revoke access at enforceable layers.
5. **Gather evidence:** logs, operation IDs, terms, write ACKs, and external side effects.
6. **Classify histories:** committed, pending, rollback candidates, conflicts.
7. **Reconcile DB state:** per engine protocol or business workflow.
8. **Reconcile outside DB:** payments, queues, files, emails, search, caches.
9. **Verify business invariants:** oversells, duplicate charges, orphan records, revoked permissions.
10. **Restore traffic gradually:** monitor retries, lag, conflicts, and latency.
11. **Audit/postmortem:** document root causes and guarantee boundaries.
12. **Retest failure scenarios:** update tests and runbooks to prevent recurrence.

### 31.1. Do Not Pick the "Winning Leader" by Hostname

A node named `primary-a` is not necessarily the active primary. Check terms/epochs/commit logs and the membership source of truth.

### 31.2. Never Promote a Standby Cluster Before Fencing the Old Primary

In disaster recovery, **STONITH** (*Shoot The Other Node In The Head*) or an equivalent fencing mechanism may be required: isolate the old primary's write capability before treating the standby as source of truth.

STONITH is a common HA term for forcibly halting or isolating a node (e.g., via power, storage, or network fencing)—not a literal mandate to "power off a VM" in every cloud architecture. The goal is **ensuring the old node can no longer affect shared resources**.

### 31.3. Exercise Caution With Admin Overrides

Force-unlock, force-reconfigure, or deleting quorum metadata can destroy safety guarantees. When replica states are unknown, manual intervention requires an explicit runbook and accountable sign-off.

## 32. Sample Runbook for a Leadership Conflict Incident

### P0 — Symptoms

- Monitoring detects two nodes reporting leader for the same resource/term context.
- Clients observe differing state across regions.
- An old writer continues producing successful mutations.
- The database reports rollbacks or inconsistent membership.
- Business invariants begin breaking.

### P1 — Impact Scope

Collect:

```text
resourceId
clusterId / shardId
nodeId / zone / region
leaderEpoch / term
leaseId / ownerId
write concern / consistency level
operationId / requestId
commit index / applied version
ack timestamp (source)
external side effect reference
```

Never rely solely on client clocks or application logs self-reporting `leader=true`.

### P2 — Return the System to a Single Write Path

Using supported mechanisms:

- Restore/route to the valid authority/quorum.
- Cut write routing to the unauthorized side.
- Revoke credentials or fence old owners as needed.
- Never manually promote both sides simultaneously.
- Keep non-write APIs in read-only/degraded mode.

### P3 — Reconcile

Find operations ACKed during the partition window; cross-check authoritative state and external providers. Inspect transaction boundaries, idempotency, duplicate messages, and pending queues.

### P4 — Recover

Rejoin replicas per vendor docs, re-replicate/repair, verify lag, consistency, and business state, and reopen traffic incrementally.

### P5 — Prevent

Add quorum checks, fencing, bounded waits, no-blind-retries, stale-owner detection, topology monitoring, and chaos tests.

## 33. Metrics for Monitoring Split-Brain

| Metric/log field | Question to answer |
|---|---|
| `leader_count_by_resource` | Are multiple processes claiming leadership? |
| `current_term_or_epoch` | Which generation currently holds authority? |
| `election_attempts` | Is there an election storm? |
| `quorum_unavailable_duration` | Which side lacked quorum and for how long? |
| `lease_expiry_during_work` | Do workers keep running after expiration? |
| `old_epoch_write_attempts` | Are stale writes reaching targets? |
| `stale_fence_rejections` | Are guards blocking older generations? |
| `accepted_writes_below_current_epoch` | Is any guard being bypassed? |
| `write_ack_without_commit` | Is business success returned before commit? |
| `replication_lag` | How far behind are replicas? |
| `rollback_events` | Were writes lost across failovers? |
| `unknown_commit_outcomes` | Are clients timing out with unclear outcomes? |
| `duplicate_operation_hits` | Are multiple workers retrying/duplicating work? |
| `external_side_effect_duplicates` | Are charges/emails/publishes repeating? |
| `membership_changes` | When did voter/replica configs change? |
| `cluster_restore_generation` | Is there epoch-rollback risk? |
| `divergent_version_conflicts` | How many resources have conflicting histories? |
| `reconciliation_backlog` | How many operations await reconciliation? |
| `business_invariant_violations` | Any oversells, quota breaches, or ledger errors? |

### 33.1. Two Self-Reported Leaders Are Not Proof of Two Commits

The `leader_count` metric can spike due to observer lag or a node not yet learning of a newer term. Next inspect **authorization/commit history** for each resource and external side effects.

### 33.2. Stale Fence Rejections Can Be a Good Sign

If targets reject old epochs, guards are working. Rising frequency still warrants investigation: GC pauses, renewal failures, networking, overly short TTLs, or backlogs.

### 33.3. Critical Alerts

- A target accepts a write with an epoch lower than the registered watermark.
- Two operations violating an invariant both receive strong ACKs under the same contract.
- The authority issues duplicate generations after failover.
- An old owner's release deletes the new owner's lock.
- A payment is charged twice for one intent.
- A replica is promoted without verifying the old primary's ownership state.

## 34. Chaos and Fault-Injection Testing

A system tested only on healthy networks will not expose critical split-brain bugs.

### Test 1 — Partition Leader from Quorum

1. A is leader in `{A,B,C}`.
2. Sever network `A↔B,C`.
3. Let B,C elect a new leader.
4. Send concurrent writes to A and B.

**Expected:** the non-quorum side never returns strong commit ACKs; committed history contains no conflicting updates per protocol.

### Test 2 — Stale Leader Still Reaches External DB

1. A holds lease epoch 11.
2. A loses connection to the lock authority while still reaching MongoDB.
3. B acquires epoch 12 and target registers the new epoch.
4. A resumes and sends an epoch-11 update.

**Expected:** target returns `STALE_FENCE`; B is not overwritten.

### Test 3 — Grant-to-Register Gap

1. B is granted epoch 12.
2. Target still has `highestSeen` 11.
3. A sends an epoch-11 write before B registers.

**Expected:** if the target only uses highest-seen, A's write **may succeed**. This test verifies the true guarantee boundary rather than hiding that gap.

### Test 4 — GC Pause Exceeding Lease

1. A acquires a 10-second TTL lease.
2. Pause A's JVM for 30 seconds.
3. B acquires a new lease and commits.
4. Resume A.

**Expected:** A stops proactively upon detecting lost authority; any lingering in-flight writes are blocked by target guards.

### Test 5 — Lost ACK After Commit

1. B commits an operation with a stable ID.
2. Drop the response.
3. Client retries with the same operation ID.

**Expected:** one logical side effect and accurate status lookup; no duplicate order/payment.

### Test 6 — Late Release

1. A's lease expires.
2. B acquires a new lease.
3. A calls release.

**Expected:** compare-and-delete/conditional release does not delete B's authority.

### Test 7 — Membership Reconfiguration

1. Change voting group members while one node is partitioned.
2. Inject delays/retries into config changes.
3. Submit writes.

**Expected:** two ad-hoc config quorums never commit conflicting histories; use the engine reconfiguration protocol rather than editing metadata piecemeal.

### Test 8 — Restoring an Old Snapshot

1. Authority already issued epoch 100.
2. Restore from a backup holding counter 90.
3. Attempt to issue a new lease.

**Expected:** never reissue epoch 91 in a way targets accept as newer; follow a recovery/epoch-advancement protocol.

### Test 9 — External Payments

1. A sends a payment request and times out.
2. B takes over the same order.
3. B retries the charge.

**Expected:** payment-intent idempotency and provider reconciliation prevent double-charging.

### Test 10 — Active–Active Conflict

1. A and B in two regions write the same field.
2. Inject a 2-minute WAN partition.
3. Heal and sync.

**Expected:** conflict resolution obeys contract; audit discarded writes; never report guaranteed success to both sides if business rules forbid it.

### Test 11 — Stale Authorization

1. Revoke permissions at the authority.
2. Old replica/worker still caches policy.
3. Send sensitive access request.

**Expected:** policy fails closed or enforces revocation protocol; stale data never grants unauthorized access.

### Test 12 — Late-Arriving Event

1. A epoch 11 emits an event.
2. B epoch 12 commits newer event/state.
3. Broker delivers A after B.

**Expected:** consumer checks epoch, source version, or operation ID and never regresses state.

### Test 13 — Asymmetric Network Partition

Block `A→B` while allowing `B→A`, or block a single port. **Expected:** failure detectors never grant authority without quorum; side effects stay protected.

### Test 14 — Post-Heal Reconciliation

Have both sides create conflicting tentative writes. After healing:

- One official history exists per protocol.
- Guaranteed-ACK operations within the failure model are preserved.
- Pending/rejected/compensated states are explicitly reflected.
- Zero orphan artifacts or duplicate billing.

### Test 15 — Read from Old Leader

B majority-commits version 105. Then a client issues a strong GET via old leader A still holding version 104.

**Expected:** A never returns stale data as a linearizable success.

## 35. Verify Correctness Rather Than Measuring Availability Alone

A test achieving 10,000 requests/s looks great if each partition happily returns HTTP 200. Yet if both sides confirm the last ticket, the system failed.

### 35.1. Operation History

Record histories:

```json
{
  "operationId": "R-42",
  "resourceId": "SKU-42",
  "writerId": "worker-B",
  "epoch": 12,
  "invokedAt": "...",
  "completedAt": "...",
  "response": "CONFIRMED",
  "observedVersion": 31
}
```

Clocks across hosts can skew; checking linearizability from client histories requires sound timing and ordering methodology. Never compare wall-clock logs across nodes to infer global order.

### 35.2. Business Invariants

Check:

\[
confirmedReservations \le availableInitial
\]

\[
balance \ge 0
\]

according to business definitions and transaction types. For ledgers, reconcile debit/credit sums and uniqueness by operation IDs—not merely aggregate caches.

### 35.3. Separate Accepted from Committed

A `202 PENDING` response must not count as business-confirmed. A timeout does not automatically mean aborted. A response from a node lacking quorum cannot be equated to a majority ACK.

### 35.4. Assert Safety Only Against Promised Guarantees

If a system intentionally permits eventual writes followed by LWW, tests should evaluate convergence/conflict contracts rather than checking linearizability the system never promised. Conversely, if the product promises zero overselling, eventual conflict resolution cannot excuse confirming two orders.

## 36. End-to-End Scenario: Daily Report Export Job

A scheduler runs `BUILD_DAILY_REPORT` daily. Source data lives in NoSQL, output goes to object storage, the pointer lives in a metadata DB, and notification emails are sent upon completion.

### 36.1. Weak Design

```text
A acquires Redis lock.
A computes report.
A PUTs reports/latest.json.
A sends email.
A releases.
```

If A hits a GC pause, the Redis lock expires, and B takes over:

- B also PUTs `reports/latest.json`.
- A resumes and PUTs the old version.
- Both A and B send emails.
- A's unconditional release can delete B's lock.

### 36.2. Layered Design

1. Authority grants epoch 101 to A.
2. Worker A writes the report to an immutable key `reports/epoch-101.json`.
3. A commits the pointer only if the authoritative guard matches epoch 101 and expected revision.
4. Inside the DB transaction, A records an outbox notification ID.
5. Dispatcher sends the email idempotently by notification ID.
6. If A's lease expires, authority grants epoch 102 to B.
7. B registers/syncs authority with the target per protocol.
8. B creates `reports/epoch-102.json` and commits the pointer with a guard.
9. A resumes: it cannot alter the active pointer once the target registered epoch 102.
10. Unselected epoch-101 objects are cleaned up per retention rules.
11. Notification ledger prevents sending twice for the same logical report; if the provider lacks idempotency, handle duplicate risk operationally.

### 36.3. Remaining Limits to Document

- Epochs issued in Redis with async failover may lack continuity if hard fencing is required.
- Highest-seen only blocks epoch 101 after the target recognizes 102.
- Email providers do not guarantee absolute idempotency.
- A DB transaction does not automatically roll back an uploaded object.
- Retries must preserve operation IDs and output keys.
- Reading the source snapshot and checkpoint requires its own consistency contract.

A strong system **explicitly states which limits remain**, rather than sprinkling buzzwords like "lock", "quorum", and "idempotency" over diagrams.

## 37. Common Anti-Patterns

| Anti-pattern | Risk | Mitigation |
|---|---|---|
| Relying only on local `isLeader` | State can be stale | Authority/quorum + target guards |
| Treating heartbeat timeout as "node dead" | False suspicion | Proper election/lease protocols |
| Letting each partition elect a primary without shared quorum | Two owners recognized | Quorum intersection / consistent membership |
| Returning success before commit contract | Lost/rolled-back confirmed writes | ACK per promised durability/consistency |
| Force-promoting standby while old region remains writable | DR split-brain | Fence/cut off old writer first |
| Using UUIDs for fencing order | No ordering | Monotonic generations |
| Using client timestamps as epochs | Clock skew/rollbacks | Revisions/terms from authority |
| Using counters that roll back on failover | Generation reuse | Durable/consistent issuance |
| Logging epochs without enforcing them | Old writer still writes | Atomic target-side conditions |
| Querying lock service then blind-PUTting | TOCTOU race | Guard at mutation boundary |
| Highest-seen while promising instant revocation | Grant-to-register gap | Stronger ownership handoff protocol |
| Checking epoch without checking revision | Reordered writes in same epoch | CAS revision / operation sequence |
| Releasing locks without owner check | A deletes B's lock | Atomic compare-and-delete |
| Using stale cache for write authorization | Unauthorized writes | Authoritative guard / fail closed |
| Raising RF and claiming split-brain solved | Replication ≠ commit protocol | Election/quorum semantics |
| Confusing Cassandra coordinator with unique primary | Wrong model design | Consistency levels / LWT |
| Confusing active–active conflict with leader-election bug | Misdiagnosis | Define multi-writer contract |
| Using LWW for all data | Lost business updates | Domain-specific conflict resolution |
| Splitting quotas into arbitrary eventual counters | Oversells / negative balances | Conditional guards / escrow |
| Fencing Orders DB without protecting payments | Duplicate charges | Payment intent / idempotency / reconcile |
| Publishing events before DB commit | Ghost/duplicate events | Transactional outbox |
| Retrying timeouts with new IDs | Duplicate business actions | Stable operation IDs |
| Reading stale GSI to verify non-existence | False missing | Authoritative key lookup |
| Never testing GC pauses / partitions | Missed stale workers | Fault injection |
| Watching only two leaders on dashboards | Unknown committed history | Term/quorum/commit evidence |
| Restoring old backup resetting `epoch=0` | Stale epoch looks new | Recovery with generation continuity |
| Reconnecting replicas and resuming writes immediately | Unreconciled divergence | Quarantine / verify / runbook |
| Not auditing external side effects | Unknown who charged/emailed | External reconciliation ledger |

## 38. Practice Exercises

### Exercise 1 — Do Two Leaders Mean Two Commits?

A is leader in term 7; A is isolated from B and C. B and C elect B in term 8. A still holds `isLeader=true`.

**Task:** explain why this variable alone does not prove two histories committed, and state what must hold for A to be rejected.

**Hint:** a proper quorum-based protocol forbids minority A from committing new entries requiring a majority.

### Exercise 2 — Quorum Intersection

With \(N=5\), what is the majority? Can two completely disjoint majority sets exist? State the roles of terms/ballots and membership protocols beyond counting.

**Hint:** majority 3; any two 3-element sets intersect on at least one member.

### Exercise 3 — GC Pause

A acquires lease epoch 41 with TTL=15 seconds. A pauses for 40 seconds. B epoch 42 commits. A resumes and PUTs to a shared object.

**Task:** design a guard or immutable pointer so A cannot overwrite B's result.

**Hint:** target-side conditional mutation and unique per-epoch output keys.

### Exercise 4 — Highest-Seen Gap

Authority already granted B epoch 42, yet target still holds `highestSeen` 41. A with epoch 41 sends a write before B registers.

**Question:** if the target only checks `token>=highestSeen`, can A be accepted? What is needed if prohibition must take effect immediately at grant time?

**Hint:** yes; synchronize authority and mutations inside the same consistency domain or equivalent protocol.

### Exercise 5 — MongoDB

Document `JOB-42` has `currentEpoch=12` and `revision=8`. A sends epoch 11; B sends epoch 12 with expected revision 8.

**Task:** write a MongoDB `updateOne` filter protecting B, explain A's outcome, and explain what happens if B retries revision 8 after it already incremented to 9.

**Hint:** filter on `_id + currentEpoch + revision`; an operation ID is needed for ambiguous retry outcomes.

### Exercise 6 — Late Redis Release

A holds `lock:job42`, pauses, and the lease expires. B acquires the key anew. A calls `DEL lock:job42`.

**Task:** analyze the bug and write an appropriate Lua compare-and-delete script.

**Hint:** compare owner value inside the same atomic script.

### Exercise 7 — Active–Active Inventory

Two regions both hold `available=1` and both confirm reservations.

**Task:** can LWW solve overselling? Propose single-writer or escrow quotas.

**Hint:** state conflict resolution cannot undo two promises already sent.

### Exercise 8 — Payment Side Effects

Both A and B process order42's payment intent during failover. Orders DB uses epoch guards.

**Task:** explain why double-charging can still occur and design payment idempotency/reconciliation.

**Hint:** Orders DB guards do not automatically govern the gateway.

### Exercise 9 — Cassandra

A developer says "Cassandra has split-brain because two leaders accept writes."

**Task:** correct the description for leaderless replication and explain consistency levels/LWT.

**Hint:** multiple coordinators do not mean multiple elected primaries.

### Exercise 10 — etcd/ZooKeeper

A lease/session expires while the old worker has not received the callback yet. A new worker takes over.

**Task:** identify where fencing is needed and why session expiration does not halt the process.

**Hint:** external targets must enforce generations; callbacks are delayed local state.

### Exercise 11 — Disaster Recovery

The primary region loses connectivity to the control plane while still receiving client requests. Operations promotes the standby region.

**Task:** propose an execution order to prevent DR split-brain and list which logs must be preserved.

**Hint:** verify/isolate the old writer first, establish new authority, inspect replication/commit evidence, and notify clients.

### Exercise 12 — Reconciliation

A and B have two divergent histories updating a user profile, a payment, and an inventory item.

**Task:** classify what can auto-merge, what needs a ledger/idempotency, and what requires compensation.

**Hint:** profiles can use UX conflict resolution; payments/inventory need business authority.

### Exercise 13 — Chaos Test

Design a test: partition `A | B,C`, 1,000 concurrent writes/s, GC-pause A for 30 seconds, then reconnect.

**Task:** define mandatory postconditions, metrics, and failure signals.

**Hint:** no conflicting committed writes, no stale-epoch acceptance, no duplicate side effects, explicit unknown outcomes.

### Exercise 14 — Membership Change

A 3-voter cluster replaces one node amid packet loss.

**Task:** explain why editing configs independently on two groups is dangerous and which reconfiguration protocol is required.

**Hint:** quorum intersection must hold across membership transitions, not just inside static snapshots.

### Exercise 15 — Pending API Design

A service lacks authoritative write permission due to a partition yet accepts checkout requests into a queue.

**Task:** what HTTP status and state should it return; when can it transition to `CONFIRMED`; how should clients retry?

**Hint:** `202 PENDING` if the queue persists per durability contract, stable idempotency keys, and a status endpoint.

### Exercise 16 — Evaluating "No More Split-Brain"

A team claims zero split-brain because `leader_count=1`, yet stale-epoch writes are accepted by targets.

**Question:** why is the dashboard insufficient? Which components must you audit?

**Hint:** metrics reflect observed signals, whereas target commit histories and side effects reveal actual consequences.

## 39. Anti-Split-Brain Design Checklist

### Leadership and Commits

- [ ] Defined which resources/shards require single-writer authority?
- [ ] Clear authority/quorum for write rights?
- [ ] Election/term/ballot follow the chosen engine's protocol?
- [ ] Membership changes preserve quorum intersection?
- [ ] Never self-authorize solely on heartbeat timeouts?
- [ ] Never ACK success before satisfying the commit contract?
- [ ] Recovery/epoch continuity after failover/restore?
- [ ] Distinguished perceived leader from committed writer?

### Leases and Fencing

- [ ] Lease/session TTL and renewal semantics clearly defined?
- [ ] Owner ID separated from generation token?
- [ ] Release/renew use atomic owner checks?
- [ ] Tokens increase and never reuse across new grants?
- [ ] Targets check generation atomically with mutations?
- [ ] Understand highest-seen vs. current-authorized guards?
- [ ] CAS revisions for writes within the same generation?
- [ ] Unauthorized clients blocked from registering higher epochs?
- [ ] Work stops cooperatively when leases can no longer be verified?

### Data and Side Effects

- [ ] Business writes use proper consistency/transaction scope?
- [ ] Idempotency ledger for unknown commits/retries?
- [ ] Outbox for events published after DB commits?
- [ ] Payment provider idempotency/intent/reconciliation?
- [ ] Immutable keys/conditional pointers for object/file writes where needed?
- [ ] Stale caches/indexes/projections never used as security guards?
- [ ] Multi-region active–active conflict semantics documented?
- [ ] LWW never used for non-compensable invariants?
- [ ] Tombstones and deletions paired with repair to avoid resurrection?

### Operations

- [ ] Metrics for leader terms, quorums, epochs, and stale writes?
- [ ] Auditing for operation IDs, ACK/commit outcomes, and external effects?
- [ ] Distinguish `503` not-committed from timeout unknown outcomes?
- [ ] Runbooks for forced failover and fencing old primaries?
- [ ] Tested GC pauses, network partitions, and partial reachability?
- [ ] Tested restores from older snapshots?
- [ ] Business invariants verified after reconciliation?
- [ ] Rollback/compensation plans for false promises?
- [ ] Write authority verified after topology changes?
- [ ] Real guarantees documented per API?

## 40. Official References

When implementing on a specific system, verify **the exact version, topology, failure model, and consistency contract**. General consensus literature does not capture every behavior of a specific NoSQL product.

- [Raft: In Search of an Understandable Consensus Algorithm](https://raft.github.io/raft.pdf) — leader election, terms, log matching, and committed-entry safety.
- [Raft Website](https://raft.github.io/) — algorithm overview and research resources.
- [etcd API Guarantees](https://etcd.io/docs/v3.5/learning/api_guarantees/) — consistency and transaction guarantees.
- [etcd Concurrency API](https://etcd.io/docs/v3.5/dev-guide/api_concurrency_reference_v3/) — lock/election primitives and sessions.
- [Apache ZooKeeper Recipes](https://zookeeper.apache.org/doc/current/recipes.html) — distributed locks, ephemeral sequential nodes.
- [ZooKeeper Programmer's Guide](https://zookeeper.apache.org/doc/current/zookeeperProgrammers.html) — session expiration and watcher behavior.
- [MongoDB Replication](https://www.mongodb.com/docs/manual/replication/) — replica sets, elections, rollbacks.
- [MongoDB Write Concern](https://www.mongodb.com/docs/manual/reference/write-concern/) — acknowledgment and durability semantics.
- [MongoDB Atomicity](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/) — conditional single-document writes.
- [Redis Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — replication and failover.
- [Redis Distributed Locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/) — lease/lock acquisition and assumptions.
- [Redis Cluster Specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — hash slots, failover, and cluster behavior.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — replication, consistency levels, and LWT.
- [Amazon DynamoDB Conditional Expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html) — conditional writes.
- [Amazon DynamoDB Global Tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html) — multi-region replication and consistency modes.
- [Jepsen Analyses](https://jepsen.io/analyses) — analysis of distributed test results under failure models.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — replication, partitioning, consistency, and consensus.

These references are a starting point for selecting mechanisms, not a substitute for chaos tests and verification against real targets. Numbers for TTLs, epochs, requests, and cluster sizes in this lesson are illustrative examples, not vendor guarantees.

## 41. Conclusion

**Split-brain is dangerous whenever multiple actors believe they hold exclusive authority and can trigger incompatible writes or side effects.** Network partitions, false failure detections, GC pauses, asynchronous failovers, flawed restores, and multi-region misconfigurations are common paths leading there.

A properly implemented quorum consensus system prevents two groups from committing conflicting histories **within the same consensus domain**, even while an old leader remains alive and thinks it holds authority. Yet that safety does not automatically extend to writes hitting external systems, payment gateways, object storage, or consumers processing late-arriving events.

Resilient designs require:

1. Defining invariants and authoritative writers per resource.
2. Using election/quorum/term and membership protocols with clear safety properties.
3. Never treating heartbeat timeouts or local `isLeader` as proof of write authority.
4. Using leases for takeover liveness, while guarding against stale owners via fencing.
5. Enforcing epochs/terms and revisions via atomic conditional mutations at targets.
6. Understanding the boundary between **highest-seen tokens** and **currently authorized generations**.
7. Pairing idempotency, outboxes, transactions, or workflows for external effects.
8. Testing partitions, failovers, pauses, restores, lost ACKs, and reconciliation.
9. Reconciling business consequences rather than hoping eventual convergence fixes promises.

The question to answer is not merely **"Could the cluster have two nodes claiming leadership?"**, but rather **"When two actors both believe they can write, which protocol decides commits, where is authority enforced at the target resource, and could late-arriving side effects break promises made to users?"**
