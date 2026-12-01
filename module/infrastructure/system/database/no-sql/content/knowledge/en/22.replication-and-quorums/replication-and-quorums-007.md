# The Intersection Condition R+W>N and Limits of Linearizability Inference

## 1. Opening Scenario: Two Quorums Intersect Yet Reads Can Still Go Wrong

A NoSQL system has three replicas A, B, and C. A write is acknowledged when **two replicas** respond; a read also queries **two replicas**:

~~~text
N = 3 replicas
W = 2 replicas acknowledging writes
R = 2 replicas participating in reads

R + W = 4 > 3
~~~

The arithmetic tells us **every 2-replica read set must intersect every 2-replica write set** if both are chosen from **the same fixed set A/B/C**.

Yet which conclusions actually follow?

- True: those two sets share at least one replica.
- Unproven: every read always returns the newest copy in real time.
- Unproven: two concurrent writes are ordered correctly.
- Unproven: a write that just reached RAM survives a power outage.
- Unproven: multi-key transactions are always atomic.
- Unproven: reads via caches or secondary indexes carry the same guarantee.
- Unproven: membership remains a fixed replica set across failovers and reconfigurations.

That is the focus of this lesson in the **Replication and Quorums** chapter of NoSQL Databases: separating **the set-intersection problem** from **the correctness problem of distributed read/write protocols**.

### 1.1. What You Should Learn After This Lesson

1. Understand the exact definitions of \(N\), \(R\), and \(W\).
2. Prove the \(R+W>N\) condition via set theory.
3. Compute the lower bound on shared replicas between a read quorum and a write quorum.
4. Distinguish read–write, write–write, and read–read intersections.
5. Understand why quorum intersection **is not automatically linearizability**.
6. Analyze counterexamples with incomplete writes, consecutive reads, write conflicts, and clock skew.
7. Understand additional ingredients: versions/tags, commit rules, read selection, write-back, leaders/epochs, and consensus.
8. Identify when the formula is misapplied due to sloppy quorums, hinted handoff, or membership changes.
9. Read the semantics of Cassandra, MongoDB, DynamoDB, Redis, and leader-consensus systems accurately.
10. Design tests, state guarantees precisely, and choose consistency models for NoSQL workloads.

---

## 2. Defining N, R, and W Before Doing Any Math

In a simple quorum replication model:

- **N** is the number of replicas in the **replica set responsible for the same object/partition** under consideration.
- **W** is the minimum number of replicas required to acknowledge before a write satisfies the write quorum condition.
- **R** is the minimum number of replicas queried/participating before a read completes under the read quorum condition.

Example partition with three replicas:

~~~text
Home replica set of key user:42:
  A, B, C

N = 3
Write ACK needs 2 replicas -> W = 2
Read queries 2 replicas    -> R = 2
~~~

**N is not necessarily the total node count in the entire cluster.** In a 100-node cluster where each partition is replicated across 3 nodes, the quorum model for that partition considers **N=3**, not 100.

### 2.1. Different Keys Can Have Different Replica Sets

~~~text
Key user:42   -> replicas A, B, C
Key user:99   -> replicas C, D, E
Key order:17  -> replicas F, G, H
~~~

You cannot add W of `user:42` to R of `order:17` to prove a shared replica. They are **two different universes**.

### 2.2. W Means "ACKed," Not Automatically "fsynced"

Across different engines, an ACK may occur after:

- Buffering the write in memory.
- Appending to a commit log.
- Syncing a journal to storage.
- Applying the write inside the replica.
- Committing under a leader/quorum protocol.

The \(R+W>N\) math uses only **replica counts**; it does not define **the internal conditions of an ACK**.

### 2.3. R Means "Replicas Participating in the Read Decision"

If a coordinator sends requests to two replicas yet returns **whichever arrives first**, it did not execute a quorum read combining both responses per protocol. Distinguish between:

- Fan-out: how many nodes are contacted.
- Waiting: how many responses are awaited.
- Processing: how those responses are reconciled.
- Failures: whether timed-out/errored responses count.

Counting outbound requests alone proves nothing about a valid read mechanism.

### 2.4. Assumptions of the Set-Theory Model

To apply the inequality directly, we provisionally assume:

1. Replicas are drawn from **the same fixed set** \(U\).
2. \(|U|=N\).
3. The write-acknowledging set \(Q_W\) has at least W elements in \(U\).
4. The read-participating set \(Q_R\) has at least R elements in \(U\).
5. Each replica is counted once, even if multiple connections/processes exist.
6. The replica set does not silently change between the write and read being compared.
7. Responses carry proper protocol semantics, not arbitrary messages.

Drop these assumptions and the intersection conclusion may no longer hold as expected.

---

## 3. Proving the R+W>N Condition

Let:

- \(U\): the set of N replicas.
- \(Q_W\subseteq U\): the set of replicas that acknowledged the write.
- \(Q_R\subseteq U\): the set of replicas used by the read.

By inclusion-exclusion:

\[
|Q_R\cup Q_W|
=|Q_R|+|Q_W|-|Q_R\cap Q_W|.
\]

Since \(Q_R\cup Q_W\subseteq U\):

\[
|Q_R\cup Q_W|\le N.
\]

Therefore:

\[
|Q_R\cap Q_W|
\ge |Q_R|+|Q_W|-N.
\]

If each set meets at least its required size:

\[
|Q_R\cap Q_W|\ge R+W-N.
\]

Thus when:

\[
\boxed{R+W>N}
\]

we obtain:

\[
\boxed{|Q_R\cap Q_W|\ge1.}
\]

**Exact meaning:** the read-participating replica set and write-acknowledging replica set share **at least one replica in common** within the stated model.

### 3.1. Example N=3, R=2, W=2

~~~text
U = {A, B, C}

One write quorum:
  QW = {A, B}

Possible read quorums:
  QR1 = {A, B} -> intersection {A, B}
  QR2 = {A, C} -> intersection {A}
  QR3 = {B, C} -> intersection {B}
~~~

No 2-node subset of A/B/C is disjoint from `{A,B}`.

Lower bound:

\[
R+W-N=2+2-3=1.
\]

### 3.2. Example N=5, R=3, W=3

~~~text
U  = {A, B, C, D, E}
QW = {A, B, C}
QR = {C, D, E}

Intersection = {C}
~~~

Since \(3+3>5\), at least one node intersects.

### 3.3. Why R+W=N Is Insufficient

Given \(N=4\), \(W=2\), \(R=2\):

~~~text
U  = {A, B, C, D}
QW = {A, B}
QR = {C, D}
~~~

The two sets are **disjoint**.

Hence the condition must be **strict inequality**:

\[
R+W>N,
\]

not \(R+W\ge N\).

### 3.4. When R+W<N

When the sum is smaller than N, the two sets can be completely disjoint even more easily.

Example \(N=5,W=2,R=2\):

~~~text
QW = {A, B}
QR = {C, D}
~~~

The read quorum contains zero replicas that ACKed the write.

### 3.5. Necessary for Overlap, Not Sufficient for Consistency

The result above belongs strictly to **set theory**. It says nothing about whether the shared replica:

- Stored which version.
- Retained the write after a crash.
- Is allowed to return an uncommitted write.
- Was overwritten by another write.
- Returns values to the coordinator vs. merely ACKing receipt.
- Shares the same membership epoch as the rest.

**Intersection is an opportunity to exchange information; a correct protocol must use that information properly.**

---

## 4. Table of Common Quorum Configurations

| N | W | R | R+W>N? | Minimum Intersection | Write–Write Guaranteed to Intersect? |
|---:|---:|---:|---|---:|---|
| 3 | 2 | 2 | Yes | 1 | Yes, since \(2W=4>3\) |
| 3 | 3 | 1 | Yes | 1 | Yes |
| 3 | 1 | 3 | Yes | 1 | No |
| 4 | 2 | 2 | No | 0 | No |
| 4 | 2 | 3 | Yes | 1 | No |
| 5 | 3 | 3 | Yes | 1 | Yes |
| 5 | 4 | 2 | Yes | 1 | Yes |
| 5 | 2 | 4 | Yes | 1 | No |
| 5 | 5 | 1 | Yes | 1 | Yes |
| 5 | 1 | 5 | Yes | 1 | No |

The final column checks whether **two write quorums** of size W intersect, via:

\[
2W>N.
\]

The condition \(R+W>N\) **differs** from \(2W>N\).

### 4.1. Majority–Majority Configuration

A familiar choice:

\[
W=R=\left\lfloor\frac N2\right\rfloor+1.
\]

For N=3:

\[
W=R=2.
\]

For N=5:

\[
W=R=3.
\]

When all quorums are majorities in the same membership, any two majority quorums intersect.

### 4.2. Light Reads, Heavy Writes

With \(N=5,W=5,R=1\):

\[
R+W=6>5.
\]

After a write is genuinely confirmed by all five replicas, a read from any replica in the same set has a chance to observe that version. Yet write availability is low: if just one replica fails to respond per policy, writes fail to reach W.

Correctness still demands handling concurrent writes, incomplete writes, and version selection.

### 4.3. Light Writes, Heavy Reads

With \(N=5,W=1,R=5\), every read quorum intersects every write quorum. Yet two write quorums **may be disjoint**:

~~~text
Write X ACKed at A.
Write Y ACKed at B.
Read queries A, B, C, D, E.
~~~

The read may see two conflicting versions; arithmetic alone does not say which version must win in real time.

### 4.4. Do Not Optimize by a Single Formula

A config satisfying \(R+W>N\) can carry very high cost:

- \(W=N\) requires every replica on writes.
- \(R=N\) requires every replica on reads.
- Majority requires enough connected replicas/quorums even during partitions.

Consider read/write ratios, tail latency, network, topology, and actual workload. **Not every system should set R=W=majority.**

---

## 5. Three Intersections to Distinguish

A quorum design may need to analyze **read–write**, **write–write**, and **read–read** intersections.

### 5.1. Read–Write Intersection

\[
R+W>N.
\]

Provides at least one common replica between a read set and a write set of the same object/membership.

This is the condition most often cited to explain why a read after a write **can** learn about a newly confirmed write.

### 5.2. Write–Write Intersection

\[
W+W>N\quad\Leftrightarrow\quad 2W>N.
\]

Guarantees any two write quorums of size W overlap.

Useful when protocols need a shared replica to link write ordering or prevent two independent conflicting commits. Yet **write–write intersection alone still does not order writes**; protocols/tags/leaders/consensus are still required.

### 5.3. Read–Read Intersection

\[
R+R>N\quad\Leftrightarrow\quad 2R>N.
\]

If satisfied, any two read quorums share a node.

However, read–read intersection **does not automatically ensure monotonic reads**: the shared node might answer differently, data might roll back, coordinators might ignore newer versions, or reads might observe incomplete writes.

In many register protocols, read–read intersection is not strictly required in this exact form because **reads include a write-back phase** or other ordering stabilization.

### 5.4. Why Not Look at Just One Inequality?

Consider \(N=5,W=2,R=4\):

\[
R+W=6>5,
\]

so read–write intersects.

Yet:

\[
2W=4\le5,
\]

so two write quorums can be disjoint:

~~~text
W1 ACKed at {A, B}
W2 ACKed at {C, D}
~~~

To claim linearizability, you cannot rely solely on a read touching one node from each write. You need a mechanism deciding **one unique value order consistent with completed operations**.

---

## 6. What Is Linearizability in Read/Write Operations?

A read/write object is **linearizable** if every operation appears to execute atomically at a single point between its **invocation** and **response**, such that:

1. The history resembles a valid sequential execution of the object.
2. If operation A **completes before** operation B starts, A precedes B in that sequential order.
3. Overlapping operations may be ordered in any valid way matching the history and spec.
4. Incomplete operations may need to be accounted for when checking histories, rather than blindly ignoring all their effects.

### 6.1. Example Where the New Write Must Be Seen

Key `x` initially equals 0:

~~~text
Client A: W(x=1) -------- ACK
Client B:                    R(x) -> 0
~~~

Assume B's read **starts after** A's ACK, no other writes exist, it is the same object, and the contract promises linearizability.

Returning 0 **violates linearizability**.

### 6.2. Example Where Read Overlaps Write

~~~text
Client A: W(x=1) -------------- ACK
Client B:      R(x) -> 0
~~~

B's read can be linearized **before** the write because the two operations overlap in time. Returning 0 is not necessarily a violation.

Similarly, a read might observe 1 before the write ACKs if the protocol admits a valid ordering. Yet observing an in-flight write imposes constraints on **subsequent reads**, analyzed next.

### 6.3. Single-Key Linearizability Is Not Multi-Key Transactions

Suppose:

~~~text
A: atomic decrement inventory:sku42
B: insert reservation:res9001
~~~

Each command may be linearizable on a single key, yet **two sequential commands are not atomic like a transaction**. The process can crash between them.

To decrement inventory and create a reservation atomically, you need a spanning transaction or proper coordination/idempotency/reconciliation protocols.

### 6.4. Linearizability Differs from Serializability

- **Linearizability** imposes real-time ordering on operations within the considered object/scope.
- **Serializability** states a transaction history equals some serial schedule, without necessarily preserving real-time ordering between non-overlapping transactions.
- **Strict serializability** combines transaction serializability with real-time ordering.

Always state **the object and transaction scope**. Never write "strongly consistent" without specifying which model.

---

## 7. Counterexample 1: R+W>N Yet Two Consecutive Reads Regress

This is the most important scenario for understanding the limits of set intersection.

Suppose:

~~~text
N = 3
W = 2
R = 2
A, B, C all hold x=v1.
~~~

A client begins writing `x=v2`, yet the write **has reached only A** and has not achieved W=2.

Meanwhile, two reads execute sequentially:

~~~mermaid
sequenceDiagram
    participant Writer as Writer
    participant A as Replica A
    participant B as Replica B
    participant C as Replica C
    participant Reader as Reader

    Writer->>A: Write x=v2
    Note over Writer,A: Write has not reached W=2, no ACK yet
    Reader->>A: Read x
    Reader->>B: Read x
    A-->>Reader: v2
    B-->>Reader: v1
    Note over Reader: Read 1 returns v2
    Reader->>B: Read x
    Reader->>C: Read x
    B-->>Reader: v1
    C-->>Reader: v1
    Note over Reader: Read 2 returns v1
~~~

We have:

~~~text
Write x=v2 sits only on A, not yet ACKed.

Read 1:
  QR1 = {A, B}
  returns v2

Read 2 starts AFTER Read 1 finishes:
  QR2 = {B, C}
  returns v1
~~~

### 7.1. Why Does This Still Satisfy R+W>N?

Both reads query 2/3 replicas. The config still has \(R+W=4>3\).

However, **write v2 has not formed a completed write quorum**. The read–write intersection condition **only speaks about a write quorum that actually completed**. It does not regulate whether a read may expose a brand-new write present on a single replica.

### 7.2. Why Does This Violate Linearizability?

Read 1 returned **v2**. Since v2 came from an in-flight write, any linearizable history may choose to **include that in-flight write** before Read 1.

Then Read 2 — starting after Read 1 completed — cannot revert to **v1** without another valid write setting the value back to v1.

Conversely, if we exclude write v2 from the history, Read 1 has no basis to return v2.

Hence no valid linearization exists for this history: **regressing consecutive reads exposed an unstabilized write**.

### 7.3. What Is Missing?

A linearizable register protocol needs rules such as:

- Forbidding reads from exposing data that has not met commit conditions; **or**
- Whenever a read observes version v2, **stabilizing/propagating** v2 to a proper quorum before returning the result; **or**
- Using a leader/consensus protocol with commit/read rules ensuring all completed reads share a consistent order.

Simply "querying R nodes, picking the highest version, and returning immediately" is not enough.

### 7.4. Asynchronous Read Repair Does Not Necessarily Fix It

If Read 1 returns v2 and **only afterward** schedules background repair, Read 2 can execute before repair finishes and still return v1.

In protocols relying on write-back to preserve linearizability, the write-back phase must **complete under protocol quorum rules before the read finishes**, not merely launch a background task.

---

## 8. Counterexample 2: Two Write Quorums Do Not Intersect

Consider:

\[
N=5,\quad W=2,\quad R=4.
\]

We have:

\[
R+W=6>5
\]

yet:

\[
2W=4\le5.
\]

Two writes can easily ACK on disjoint sets:

~~~text
U = {A, B, C, D, E}

Write X = "blue":
  QW_X = {A, B}
  -> ACK

After X's ACK:
Write Y = "green":
  QW_Y = {C, D}
  -> ACK
~~~

A 4-node read quorum intersects both write quorums, yet it may receive:

~~~text
A -> blue
B -> blue
C -> green
D -> green
~~~

### 8.1. Intersection Does Not Say Which Value Is Newer

To respect the real-time order of the two **non-overlapping** writes here, a read after Y must return Y's state, absent newer writes.

Yet if the coordinator only counts responses, it cannot tell whether X or Y should be final. It needs:

- Properly ordered versions/tags.
- A mechanism assigning tags that reflect valid ordering.
- Commit/write-ordering protocols.
- Conflict resolution with matching guarantees.

### 8.2. Physical Clocks Can Make Matters Worse

Suppose:

~~~text
Write X finishes at real time 10:00:00.
Node creating X has a fast clock, timestamp=10:05:00.

Write Y starts after X, at real time 10:00:01.
Node creating Y has a slow clock, timestamp=09:59:00.
~~~

Picking **the largest physical timestamp** selects X, even though Y happened after X in real time.

Timestamp-based last-write-wins is not automatically linearizable. The system must clarify timestamp semantics and ordering protocols; you cannot infer "newest version" from timestamps generated arbitrarily by unsynchronized clocks.

### 8.3. Write–Write Intersection Is Still Not Enough

Even with \(W=3,N=5\) forcing write quorums to intersect, **the shared node does not automatically create the right order**. Two coordinators still need rules to bump versions, accept ordered writes, and handle overlap and crashes.

Thus \(2W>N\) is a useful intersection property in many designs, not a theorem sufficient for linearizability.

---

## 9. Counterexample 3: Read Picks a Stale Result Despite Intersection

Suppose write `x=v2` ACKed on `{A,B}` in an N=3 cluster.

~~~text
A: v2
B: v2
C: v1
~~~

Read quorum `{B,C}` intersects write quorum `{A,B}` at B.

Yet the coordinator might:

1. Send reads to B and C.
2. Wait for two responses.
3. Return C's response because it arrived first or had a higher skewed clock timestamp.
4. Return v1.

**Receiving two responses does not mean the coordinator merged them correctly.**

To conclude a read "sees" the write, the protocol must specify:

- What replicas return (value, version, tag, commit status).
- Which candidate the coordinator picks.
- How versions are ordered.
- Which operations count as committed/visible.
- Whether read repair/write-back or barriers are required.
- How concurrent writes are resolved.

Without these rules, a shared replica is merely **a potential information channel**, not a guarantee that the API uses the information properly.

---

## 10. Counterexample 4: Lost Update Even When Individual Reads and Writes Are Strong

Suppose 1 ticket remains. Two clients read and write separately:

~~~text
Client A: R(available) -> 1
Client B: R(available) -> 1

Client A: W(available=0)
Client B: W(available=0)

Client A: creates Reservation A
Client B: creates Reservation B
~~~

Each single-key read/write may execute with strong consistency, yet **the `read -> if -> write` sequence is not atomic**.

Both clients can create reservations, overselling capacity even though the final counter sits at 0.

### 10.1. Linearizability of Small Ops Does Not Make a Workflow Atomic

The history is still linearizable:

~~~text
Read A -> 1
Read B -> 1
Write A -> 0
Write B -> 0
~~~

There is no violation of **per-read/write linearizability**. The bug is the unprotected business invariant of **a logical allocation step** lacking CAS/transactions.

### 10.2. The Right Solution

Execute a conditional update:

~~~text
RESERVE(q):
  atomically:
    if available >= q:
      available -= q
      success
    else:
      out_of_capacity
~~~

If the counter and Reservation live in two separate items, you need a transaction or coordinated state protocol. Quorums only govern replica participation; they **do not replace atomic business conditions**.

---

## 11. What Does a Linearizable Register Protocol Need?

There are multiple ways to build a linearizable read/write register, such as leader-based consensus or quorum protocols with tags and stabilization phases. Typical components include:

1. **Object identity and scope:** same key/partition.
2. **Valid membership/quorums:** knowing which replicas participate.
3. **Sufficiently ordered version/tag** to compare candidates.
4. **Write-ordering rules:** earlier completed writes are reflected properly.
5. **Read selection:** reads follow protocol quorum rules rather than picking the first reply.
6. **Handling in-flight writes:** preventing a read from exposing state that a later read regresses past.
7. **Commit/visibility rules:** when a write becomes eligible to return to reads.
8. **Crash/recovery/epoch handling:** new leaders never forget committed writes.
9. **Timeout/liveness policy:** when requests wait or fail.
10. **Data durability assumptions:** which failure models ACKed writes survive.

Not every protocol uses identical steps, yet **there must be an end-to-end argument** explaining why every served history satisfies linearizability.

### 11.1. Versions Must Carry Order, Not Arbitrary Strings

A tag often takes the form:

~~~text
(sequenceNumber, writerId)
~~~

with lexicographic comparison, so two writers cannot accidentally emit identical incomparable tags.

However, **monotonically increasing tags alone are insufficient** if writers fail to observe prior tags or commit protocols fail to enforce real-time order.

### 11.2. Commit Index and Applied Index Differ

In leader/consensus systems, an entry may be:

- Received by the leader.
- Stored by some replicas.
- Committed per protocol.
- Applied to the state machine.
- Visible on a read path.

Not every log entry sitting in memory is **committed state**. Reads must know at which point data becomes eligible to return.

### 11.3. Reads Picking Only "Highest Value" May Still Fall Short

The counterexample where Read 1 saw partial v2 and Read 2 saw v1 shows that picking the highest tag among responses and **returning immediately** fails to rule out non-linearizable histories.

Some protocols require **write-back** to stabilize the observed state before returning.

---

## 12. ABD Protocol Example: Intersection Plus Multiple Phases

A classic algorithm family for atomic registers in crash-prone message-passing systems is **ABD (Attiya–Bar-Noy–Dolev)** and its multi-writer variants.

This example shows why **quorum intersection must pair with a protocol**, not as a guide to hand-rolling a production storage engine.

### 12.1. General Assumptions

- A set of N storage replicas with fixed membership in the model.
- Replicas may fail under the algorithm's crash model.
- Enough replicas remain alive for quorums to operate.
- Messages may be delayed or reordered, while protocols and channels meet required assumptions.
- Writes/reads use tags/values and specific quorum rules.
- For multi-writer setups, tags must resolve contention.

Exact details and correctness proofs depend on the specific ABD variant used.

### 12.2. Writing with Multi-Writer Tags

A write may:

1. **Query phase:** ask a read quorum for the highest known tag.
2. Choose a strictly higher tag, paired with writer ID for total tag ordering.
3. **Write phase:** send `(tag,value)` to a write quorum.
4. Finish the write only once a valid quorum responds.

~~~text
Write(v2):
  read tags from quorum
  newTag = greater than observed tags
  write (newTag, v2) to quorum
  await sufficient ACKs
~~~

Read/write quorum conditions and concurrency rules ensure completed writes obey proper ordering.

### 12.3. Reading with Write-Back

A read may:

1. Query a quorum to collect `(tag,value)` pairs.
2. Select the entry with the largest tag per protocol.
3. **Write-back** the chosen entry to a write quorum.
4. Return the value to the client only after write-back completes.

~~~text
Read():
  entries = query quorum
  candidate = maxTag(entries)
  writeBack(candidate) to quorum
  await sufficient ACKs
  return candidate.value
~~~

### 12.4. Why Does Write-Back Matter?

Revisit the counterexample from Section 7:

~~~text
Write v2 is incomplete, reaching only replica A.
Read 1 observes v2 on A/B.
~~~

If Read 1 returns v2 **only after writing v2 back to a proper quorum**, subsequent reads have quorums intersecting the set holding v2 and follow tag/protocol rules. Thus they cannot simply revert to v1.

This turns **an intersection opportunity** into **provable observation order**.

### 12.5. Adding Read Repair Alone Does Not Make ABD

A DB with asynchronous read repair or anti-entropy does not automatically provide all phases, tag semantics, and commit conditions of ABD.

Nor do all leader-based consensus systems use write-back on reads. Those systems use different protocols for linearizable reads.

**Takeaway:** the intersection formula is one piece of a proof, not the whole proof.

---

## 13. Leader-Based Consensus: Linearizability Does Not Come Only from R+W>N

Systems using Raft or similar leader-based consensus coordinate a single log order through a leader. Writers send requests to the leader, which replicates log entries and declares commit only when protocol rules are met.

### 13.1. Majority Commit

Assume N=3:

~~~text
Leader A
Follower B
Follower C

Write X:
  A appends X
  B replicates X
  Majority {A,B} confirms
  Leader advances commit index per protocol
  Reply ACK
~~~

In Raft, commit criteria also involve **current term, leader election, and log matching** rules; never write "whenever two copies have an entry it is definitely committed" while ignoring the protocol.

### 13.2. Leader Reads Must Also Verify Valid Leadership

An isolated old leader may still hold values in memory. If it serves reads as if still leader while a new leader has already committed newer state elsewhere, linearizability breaks.

Ways consensus systems handle strong reads include:

- **ReadIndex / quorum confirmation** verifying the leader's right to serve reads at an appropriate point.
- **Leader leases** under suitable bounded clock/timing assumptions.
- A log barrier entry per protocol.
- Requiring the state machine to apply up to the needed commit index.

Never just say "read from primary" and ignore **stale leaders after partitions**.

### 13.3. R=1 on the Leader Does Not Disprove Linearizability

A leader-consensus system can serve a linearizable read from **one protocol-verified leader**, without querying R replicas in a Dynamo-style quorum read.

Here `R=1` in the API **does not make it weak**. Proof of linearizability comes from **leader election, quorum commits, ReadIndex/leases, and log ordering**, rather than forcing \(R+W>N\) onto client-visible RPC counts.

### 13.4. R+W>N Is Not a Universal Necessary Condition

This is a critical conclusion:

> **R+W>N is a useful intersection condition in one family of quorum designs, yet is neither necessary nor sufficient to claim linearizability for every distributed system.**

A system may verify reads differently from quorum reads. Conversely, a system satisfying the inequality may still lack the required protocol.

---

## 14. Sloppy Quorums and Hinted Handoff: Intersection May Break

In some Dynamo-style designs, when home replicas are unavailable, coordinators write temporarily to **fallback nodes** outside the original replica set. This is typically called **sloppy quorum**, paired with **hinted handoff** to return data to home replicas later.

### 14.1. Counterexample

A key's home replica set:

~~~text
U = {A, B, C}
N = 3
W = 2
R = 2
~~~

While B/C are unavailable, a write is acknowledged by:

~~~text
QW = {A, D}
~~~

where **D is a fallback node outside U**.

Later, a read queries:

~~~text
QR = {B, C}
~~~

We have:

~~~text
QW ∩ QR = {}
~~~

Even though the configured parameters remain:

\[
R+W=2+2=4>3.
\]

### 14.2. Why Does This Not Contradict the Set-Theory Theorem?

The theorem in Section 3 requires **both QW and QR to be subsets of the same N-element set U**.

Here D **is not in U**. The assumption was broken, so the conclusion cannot be applied.

This is another reason never to glance at "quorum R/W" settings and assume the system linearizes every request.

### 14.3. Hinted Handoff Is Not Instantaneous

Fallback nodes store data or hints and forward them when home replicas return. This incurs latency and operational limits; reads hitting home replicas before hints finish may miss the new write.

### 14.4. Which Set Defines "Quorum"?

For every product, ask:

- Is it a quorum of the **home replica set** or of **any available nodes**?
- Do fallback nodes count toward ACKs?
- Do reads query fallback nodes holding hints?
- When topology shifts, which epoch do read/write quorums belong to?
- How far does each ACK guarantee value/log durability?

---

## 15. Membership Changes: Quorums from Different Sets Can Be Disjoint

Even without sloppy quorums, clusters reconfigure when adding/removing nodes, replacing replicas, or moving partition owners.

Suppose old membership:

~~~text
U_old = {A, B, C}
Old write quorum = {A, B}
~~~

New membership:

~~~text
U_new = {C, D, E}
New read quorum = {D, E}
~~~

Each set has size 2 in an N=3 group, yet:

~~~text
{A, B} ∩ {D, E} = {}
~~~

If a system switches membership without a protective protocol, a write ACKed under the old config may be absent in the new quorum.

### 15.1. How Protocols Solve This

Safe consensus/replication systems may:

- Track **terms/epochs/configuration versions**.
- Use **joint consensus** or safe membership-transition rules.
- Transfer data/commit points before activating new configs.
- Prevent old leaders from acknowledging conflicting writes.
- Verify new followers have caught up on required entries.

Not every system uses identical mechanics; the core principle is **proving intersection across configuration transitions**, not only within each configuration.

### 15.2. Reads and Writes Must Share Logical Object and Generation

A replica once responsible for key X can be reassigned to another keyspace/shard. Counting that node in old and new quorums does not prove it holds X's history.

The version of **placement/routing metadata** is an essential part of assessing consistency during rebalancing.

### 15.3. Concurrent Reconfiguration and Failover

When failover and membership changes happen together, identifying the commit point gets harder. Never conclude "majority N=3" from a simple dashboard if two requests span different configuration epochs.

---

## 16. Clock Skew and Write Conflicts

Some systems resolve multiple versions via timestamp-based **last-write-wins (LWW)**. This can be sensible for certain workloads, yet is no proof of linearizability.

### 16.1. Unsynchronized Clocks

Two nodes:

~~~text
Node A clock = +2 minutes
Node B clock = -1 minute
~~~

Write X happens before Write Y in real time. If X receives a larger timestamp than Y due to clock skew, a `max(timestamp)` selector keeps X and drops Y.

### 16.2. Coarse Clock Resolution

Two writes can receive identical timestamps. If tie-breaking relies purely on node ID rather than real-time order, outcomes may diverge from "last write wins."

### 16.3. Logical Clocks and Hybrid Logical Clocks

Lamport clocks, vector clocks, or hybrid logical clocks can represent ordering or causality better than raw physical timestamps. However:

- Lamport timestamps preserve only one direction of happens-before per protocol.
- Vector clocks represent concurrent writes that are **incomparable**.
- Hybrid logical clocks carry specific assumptions and semantics.
- A totally ordered tag **is insufficient** if tag assignment/selection fails to preserve completed operations in real-time order.

Do not swap one `Date.now()` line for "logicalVersion" and claim linearizability.

---

## 17. How Do Tombstones, TTLs, and Read Repair Affect This?

Quorum reads can also encounter deleted data, TTLs, or unrepaired replicas.

### 17.1. Versioned Deletes

~~~text
Replica A: tombstone version 12
Replica B: value version 10
Replica C: value version 10
~~~

If read quorum `{A,B}` returns value v10 by ignoring tombstone v12, a deleted record can "resurrect" in results.

**Delete markers are states that must participate in ordering/conflict resolution.**

### 17.2. Tombstone Garbage Collection

If tombstones are physically purged before an old replica catches up, version/anti-entropy systems can resurrect old records or lose delete history under engine conditions.

DBMSs define concrete retention, repair, and tombstone GC policies. Never use \(R+W>N\) to claim TTLs/deletes are observed indefinitely without repair.

### 17.3. Read Repair Does Not Equal Linearizable Reads

Read repair helps synchronize stale copies:

~~~text
Read A/B sees v12 and v10
Coordinator selects v12
Sends repair v12 to B
~~~

If the read returns **before repair satisfies quorum conditions**, a later read on another set can still see v10 in relevant scenarios.

Some engines run synchronous read repair on specific read paths; some run it in the background; some lack equivalent behavior for certain queries. **Know exact semantics.**

### 17.4. Hinted Handoff and Anti-Entropy

Hints and repair help replicas gradually converge or recover from outages, yet:

- Do not define a linearization point.
- Do not guarantee every post-write read sees the update immediately.
- Can be bounded by retention, load, and consistency modes.
- Do not replace transactions or CAS.

---

## 18. Cassandra: QUORUM Enables Intersection Without Promising Linearizability

Cassandra supports multiple **consistency levels** whose semantics depend on replication factor, topology, and request type.

### 18.1. Example RF=3, CL=QUORUM

~~~text
RF = 3
Write CL = QUORUM -> requires quorum responses
Read CL  = QUORUM -> requires quorum responses
~~~

By count, \(R=W=2\) and \(R+W>RF\), when considering the same home replicas.

This explains why quorum reads/writes increase the likelihood of observing recent writes in normal conflict-free scenarios.

**Do not conclude "all Cassandra QUORUM operations are linearizable."**

### 18.2. What Is Still Missing?

Relevant Cassandra characteristics include:

- Timestamp-based reconciliation and conflict semantics.
- Concurrent writes.
- Path- and version-dependent read repair/repair behavior.
- Tombstones/TTLs.
- Datacenter-scoped levels like `LOCAL_QUORUM`.
- Ambiguous timeout outcomes.
- Specific commit-log persistence modes.
- Multi-partition operations are not automatically serializable transactions.
- Conditional updates use a different mechanism from regular writes.

### 18.3. Lightweight Transactions (LWT)

When you must check a condition and commit **only one winner**, Cassandra offers LWT/Paxos for conditional operations within supported scope.

Example:

~~~sql
CREATE TABLE inventory_by_sku (
  sku text PRIMARY KEY,
  available int,
  version bigint
);
~~~

Suppose you read `available=1`, `version=7`, and try:

~~~sql
UPDATE inventory_by_sku
SET available = 0,
    version = 8
WHERE sku = 'sku-42'
IF version = 7;
~~~

If two clients attempt version 7 concurrently, only operations satisfying the condition under the LWT protocol apply. Clients must inspect **`[applied]`**, not merely whether sending the CQL succeeded.

### 18.4. SERIAL and LOCAL_SERIAL

Cassandra offers **serial consistency** levels for LWT, scoped across replicas/datacenters per configuration. They are not drop-in substitutes for regular read/write consistency levels.

When using LWT, consult your specific Cassandra/driver docs on serial CL, regular CL, Paxos contention, and read/commit conditions.

### 18.5. CL=QUORUM Does Not Replace LWT

Wrong:

~~~text
Read available=1 at QUORUM.
Both clients see 1.
Both write available=0 at QUORUM.
Both create reservations.
~~~

Quorum reads/writes **do not turn Java check-then-act sequences into atomic CAS**. You need an atomic conditional operation or an invariant-protecting transaction/workflow.

### 18.6. LOCAL_QUORUM Is Not a Global Quorum

Across multiple datacenters, `LOCAL_QUORUM` computes quorum inside one DC per topology. Two operations in separate DCs may lack the overlap assumed by a single system-wide fixed set U.

Specify **local vs. global**, per-DC RF, and how data reconciles.

---

## 19. MongoDB: Majority Write and Linearizable Read Are Separate Settings

MongoDB provides:

- Single-document atomicity for eligible operations.
- Multi-document transactions within supported scope.
- Write concerns like `w:1` or `"majority"`.
- Journaling via `j` per product semantics.
- Read concerns like `local`, `majority`, and `linearizable` with distinct preconditions.
- Causal sessions when configured properly.

### 19.1. Majority Write Concern

~~~javascript
db.orders.insertOne(
  { _id: "order-9001", state: "CREATED" },
  {
    writeConcern: {
      w: "majority",
      j: true,
      wtimeout: 5000
    }
  }
);
~~~

Requests write acknowledgment under MongoDB majority/journaling semantics. Yet from this **never infer every `find()` on any secondary is linearizable**.

### 19.2. Read Concern Majority

Reading with `readConcern: "majority"` accesses data majority-committed per MongoDB semantics, yet **does not necessarily return the newest write in real time**.

Distinguish majority-committed snapshots from **linearizable reads**.

### 19.3. Read Concern Linearizable

For supported read operations, `linearizable` read concern requests linearizability-like semantics for **a single document** under specific primary/replica set/majority-write preconditions.

Illustrative example:

~~~javascript
db.runCommand({
  find: "orders",
  filter: { _id: "order-9001" },
  limit: 1,
  singleBatch: true,
  readConcern: { level: "linearizable" },
  maxTimeMS: 2000
});
~~~

Verify server/driver version, supported operations, read preference, timeouts, and matching write concern. If the cluster cannot satisfy it during a partition, the read waits or errors instead of returning stale data.

**A single-document linearizable read does not extend to cross-collection aggregations, search indexes, or payment workflows.**

### 19.4. Causal Sessions

If an application needs read-your-writes and monotonic reads within a session, MongoDB offers causal consistency given proper sessions, majority read concern, majority write concern, and operation sequencing.

**Causal/session guarantees do not equal cluster-wide linearizability.**

---

## 20. DynamoDB: Strong Reads and Conditional Writes Without Direct R/W Knobs

DynamoDB is a managed NoSQL service. Applications do not tune \(R\) and \(W\) per call directly like an academic Dynamo quorum model.

### 20.1. Strongly Consistent GetItem

~~~javascript
import { GetCommand } from "@aws-sdk/lib-dynamodb";

const result = await documentClient.send(new GetCommand({
  TableName: "Orders",
  Key: { orderId: "order-9001" },
  ConsistentRead: true
}));
~~~

For base tables and supported paths, DynamoDB lets you request strongly consistent reads per service contract within appropriate scope.

Do not try to reverse-engineer internal R/W counts from `ConsistentRead: true`, since replication protocols are service-managed.

### 20.2. Eventual GSIs

Global Secondary Indexes support only eventually consistent reads. A base-table write may be ACKed while an immediate GSI query does not see the record yet.

This does not contradict strong base-table reads; **different read paths carry different guarantee scopes**.

### 20.3. Conditional Updates

~~~javascript
import { UpdateCommand } from "@aws-sdk/lib-dynamodb";

await documentClient.send(new UpdateCommand({
  TableName: "Inventory",
  Key: { resourceId: "sku-42" },
  UpdateExpression:
    "SET available = available - :q, held = held + :q",
  ConditionExpression:
    "attribute_exists(resourceId) AND available >= :q",
  ExpressionAttributeValues: {
    ":q": 1
  }
}));
~~~

Conditions and updates on **one item** cleanly protect counters from going negative under DynamoDB semantics.

If a Reservation must also be created in another item, use `TransactWriteItems` within supported limits or another protocol.

### 20.4. Global Tables and Regions

A strong read in Region A does not automatically ensure a read in Region B immediately sees new writes across all global replication modes. Inspect the exact global table version, multi-region mode, and active conflict semantics.

### 20.5. Practical Conclusion

For DynamoDB, ask: **which API paths offer strong reads, transactions, or conditional writes?** rather than forcing \(R+W>N\) onto parameters the application does not control directly.

---

## 21. Redis: Atomic Commands, Replicas, and WAIT

Redis executes commands on a primary under single-threaded/sequential server execution; Lua scripts bundle check/update logic within one node.

### 21.1. Single-Node Atomicity

A Lua script can check stock and decrement it together. Yet it is not automatically a multi-node transaction in Redis Cluster, nor does it guarantee surviving primary crashes.

### 21.2. Redis Replication

Replicas follow the primary asynchronously. A read from a lagging replica can observe stale state even after the primary ACKed.

### 21.3. WAIT Does Not Equal a Linearizable Quorum Protocol

~~~text
SET order:9001 "CREATED"
WAIT 1 1000
~~~

`WAIT` awaits replica acknowledgments that the write was received per Redis semantics. It **does not automatically** mean replicas fsynced AOF, does not make all replica reads linearizable, and does not create a commit protocol equivalent to a consensus-backed register.

### 21.4. Separate Durability

RDB/AOF and `appendfsync` partially determine local recoverability. An atomic command on the primary can still be lost after failover if not protected under the required failure model.

### 21.5. Conclusion

**Atomic operations, replication ACKs, fsync, and linearizable reads are four separate properties.** Never infer one from another merely because Redis is fast.

---

## 22. Quorums and Durability: ACKs from Two Replicas May Still Lose Data on Power Loss

Suppose \(N=3,W=2\). Replicas A and B ACK a write. Still, check **at which step the ACK occurred**:

~~~text
Replica A:
  append commit log to OS buffer
  ACK

Replica B:
  update in-memory state
  ACK

Replica C:
  has not received write
~~~

If A and B lose power simultaneously before durable storage sync, acknowledged writes can be lost under the failure model.

### 22.1. Durability Is Not Proven by Addition

The condition \(R+W>N\) does not specify:

- Whether logs were fsynced.
- Whether replicas sit in independent failure domains.
- Whether storage has power-loss protection.
- Whether nodes ACK before journal flushes.
- Whether writes committed under an epoch/leader.
- Whether backups/PITR cover the data.

### 22.2. Synced Journal Does Not Replace Replicas

A write fsynced only on A can still be lost if A's drive fails completely while B/C lack recoverable copies.

### 22.3. Quorums Do Not Replace Backups

An accidental DELETE can replicate very durably. Recovering state prior to an erroneous operation requires snapshots/backups/PITR or historical records.

### 22.4. Linearizability Must Account for Crash/Recovery Contracts

If a completed write was promised preserved, yet failover erases it and subsequent reads return older state, the history violates the published guarantee.

Know the exact **failure model** the protocol proves correctness under: crash-stop, crash-recovery, Byzantine, node/zone loss, or network partitions. Never stretch a crash-stop proof to cover arbitrary data corruption.

---

## 23. When Partitions Happen: Quorums and Availability

Suppose N=3, R=W=2, and the cluster splits:

~~~text
Partition 1: {A, B}
Partition 2: {C}
~~~

### 23.1. Majority Side

Side `{A,B}` can reach quorum 2 if both run and the protocol permits; it can keep serving quorum operations.

### 23.2. Minority Side

Side `{C}` cannot reach quorum 2, so strong writes must not be ACKed as if quorum existed. Reads requiring two responses also cannot complete on C if it can only reach itself.

### 23.3. Stale Reads May Be Allowed

A product may allow C to serve stale reads under a weaker consistency mode if the API contract permits.

That **does not prove linearizable reads**, yet can be useful for insensitive feeds or catalogs.

### 23.4. When R=1, W=3

`N=3,W=3,R=1` satisfies R+W>N. In a 2–1 partition, reads on living nodes may succeed per protocol, while **new writes need all 3 nodes** and fail.

Quorum configurations impact **read availability** and **write availability** differently.

### 23.5. CAP Is Not "Pick Two of Three" for Every Request

The CAP theorem focuses on the trade-off between linearizability and availability during network partitions. One system can enforce C for payments (failing when quorum is absent) while serving eventual feed reads.

Always specify **operation, scope, and failure mode**, rather than stamping an immutable CP/AP label onto an entire product.

---

## 24. Multi-Datacenter: LOCAL_QUORUM Does Not Automatically Intersect Globally

A cluster spans two datacenters:

~~~text
DC1: A1, A2, A3
DC2: B1, B2, B3
~~~

If a write ACKs via quorum in DC1:

~~~text
QW = {A1, A2}
~~~

and a read in DC2 uses local quorum:

~~~text
QR = {B1, B2}
~~~

then:

~~~text
QW ∩ QR = {}
~~~

Per-DC arithmetic looks like majority in each DC, yet you cannot apply \(R+W>N\) with N=3 to claim overlap between two groups in **two disjoint replica universes**.

### 24.1. Ask "Quorum of What?"

- One partition in DC1?
- One partition in DC2?
- Quorum across all replicas spanning multiple DCs?
- Majority voting nodes in a consensus group?
- Home replicas vs. fallback/sloppy nodes?
- Which configuration epoch do the replicas belong to?

### 24.2. Cross-Region Read-Your-Writes

If Region A ACKs a local write before Region B receives it, B can return stale data. Cross-region read-your-writes requires:

- Routing to the source holding the write.
- Waiting for B to reach a watermark.
- A sufficiently strong global consistency mode/protocol per product.
- Or failing/waiting instead of falsely serving stale results as latest.

### 24.3. Latency Trade-Offs

Synchronous cross-region writes add RTT and sensitivity to network partitions. A system may pick local quorum for feeds while requiring a home region or strong coordination for reservations or payments.

**Policy scope must appear in the contract, not merely a consistency level name.**

---

## 25. Read-Your-Writes and Monotonic Reads Do Not Come Automatically from Intersection

Suppose N=3, R=W=2, yet reads hit a cache.

~~~text
Database:
  x=v12 quorum-ACKed

Cache:
  x=v10

Client:
  GET x -> cache v10
~~~

Even though database read/write quorums overlap mathematically, **the API path never ran a read quorum** and served from cache instead.

This is a **read-path scope mistake**, not a failure of the mathematical theorem.

### 25.1. Session Watermarks

A session that observed version 12 must avoid regressing to version 10.

Options include:

- DBMS-provided version/session tokens.
- Reading from an eligible source.
- Waiting for read models to reach the required watermark.
- Falling back if caches/indexes lag.
- Returning an error if unmet within the deadline.

### 25.2. Session Consistency Differs from Cluster-Wide Linearizability

Read-your-writes only requires the same session to observe its own completed writes. Other clients may observe older data if the contract allows.

Monotonic reads only require a session **never regress** relative to previously observed points, without guaranteeing the newest cluster-wide version immediately.

### 25.3. Database Quorums Do Not Extend Across Search Indexes

A write quorum in the source DB does not mean secondary indexes, CDC, search, or Redis caches have received the write. Application-level RYW requires tracking and managing those read-model pipelines too.

---

## 26. Distinct Requirements Across Design Approaches

| Approach | Source of Linearizability / Consistency | Typical Scope | What Must Be Checked |
|---|---|---|---|
| Dynamo-style quorum | Intersecting quorums + version/reconciliation protocol | Key/partition per engine | Sloppy quorums, concurrent writes, read repair |
| ABD-style register | Query quorum, ordered tags, write-back quorum | Single register; multi-writer variants | Full phases and failure assumptions |
| Leader-based consensus | Leader election, ordered log, majority commit, read barrier | State machine/consensus group | Terms, commit index, stale leaders, ReadIndex/leases |
| Conditional single-item write | CAS/condition on item | Single item/document | Atomic match-and-update, durability |
| Serializable transaction | Transaction protocol/isolation | Items in transaction | Commits, write conflicts, snapshot/serialization |
| Session token | Causal/session watermark | Session and token scope | Token propagation, replica lag, failover |
| Eventual read model | Async replication/CDC | Caches/search/indexes | Freshness, rebuilds, fallbacks |

Never force every design into one `R+W>N` formula. Different engines have **different correctness proofs**, often without exposing R/W to applications at all.

---

## 27. Computing Latency and Availability When Choosing R and W

If replicas are queried in parallel, completion time can depend on **the R-th or W-th reply** (plus other protocol steps), rather than a single fixed RPC.

### 27.1. Varying W

- Larger W forces writes to wait for more replies.
- Too large W hurts availability when replicas fail.
- Smaller W cuts normal-case latency, while safety/guarantees depend on protocol and durability semantics.

### 27.2. Varying R

- Larger R raises read cost and sensitivity to slow replicas.
- Smaller R reduces wait time, yet may break intersection with the chosen W.
- If reads add write-back/ReadIndex steps, counting R RPCs alone underestimates latency.

### 27.3. Simple Probabilistic Availability Model

If each replica is independently available with probability \(p\), the probability of **at least q nodes** out of N being available is:

\[
P(\text{quorum available})
=
\sum_{k=q}^{N}
{N\choose k}p^k(1-p)^{N-k}.
\]

This model **assumes independence**. In reality, rack, zone, network, and storage failures correlate, altering real numbers substantially.

With N=3, quorum 2:

\[
P(\ge 2)
=3p^2(1-p)+p^3.
\]

If \(p=0.99\):

\[
P(\ge2)
=3(0.99)^2(0.01)+(0.99)^3
=0.999702.
\]

This merely illustrates requiring two nodes; **it is not a DBMS SLA** and ignores coordinators, client networks, latency deadlines, and correlated failures.

### 27.4. Adding Replicas Does Not Automatically Improve Performance

More replicas can spread reads, yet increase replication, repair, storage, and membership overhead. If every read/write demands a majority over a growing set, latency and cost rise.

### 27.5. Measure Tail Latency

Under real workloads, measure:

- Read p50/p95/p99.
- Write p50/p95/p99.
- Quorum timeouts and unavailable errors.
- Replica lag, commit lag, and fsync latency.
- CAS/LWT contention.
- Read repair/write-back latency.
- Reconfiguration and failover times.
- Cross-region RTT.

---

## 28. Java: Writing a Mathematical Check Utility Without Inferring Product Guarantees

A Java utility can compute the intersection lower bound:

~~~java
public final class QuorumMath {

    private QuorumMath() {}

    public static int minIntersection(int n, int r, int w) {
        if (n <= 0 || r <= 0 || w <= 0 || r > n || w > n) {
            throw new IllegalArgumentException(
                "Require 1 <= r,w <= n"
            );
        }

        return Math.max(0, r + w - n);
    }

    public static boolean readWriteIntersect(int n, int r, int w) {
        return minIntersection(n, r, w) > 0;
    }

    public static boolean writeWriteIntersect(int n, int w) {
        return 2L * w > n;
    }
}
~~~

Example:

~~~java
System.out.println(QuorumMath.minIntersection(3, 2, 2));
// 1

System.out.println(QuorumMath.readWriteIntersect(5, 4, 2));
// true

System.out.println(QuorumMath.writeWriteIntersect(5, 2));
// false
~~~

**Note:** this utility **only checks set-theory intersection for valid N/R/W**. It never contacts a database, never verifies commit protocols, and **cannot conclude `linearizable=true`**.

### 28.1. Never Write a Linearizability Check with One `if`

Wrong:

~~~java
boolean isLinearizable(int n, int r, int w) {
    return r + w > n;
}
~~~

Properly named:

~~~java
boolean readWriteQuorumsMustIntersect(
    int n, int r, int w
) {
    return r + w > n;
}
~~~

A real linearizability check inspects **invocation/response histories and operation specifications**, not one arithmetic check.

### 28.2. Scope of the Calculation

If a Cassandra cluster uses different RFs per DC or a Dynamo-style system enables sloppy quorums, the helper is meaningful only once the caller confirms **N refers to the exact same replica set**.

Do not use it to grade engines that do not expose R/W as a direct contract.

---

## 29. Testing Linearizability: Record Full Operation Histories

When testing a register/key, record completely:

- Client/session ID.
- Operation ID.
- Type: `read` or `write`.
- Key/scope.
- Invocation and response timestamps.
- Value, version/tag, commit status.
- Timeouts or errors.
- Replica/coordinator/region used.
- Membership epoch and ACK conditions.
- When fault injection occurred.

### 29.1. History Requiring Investigation

~~~text
Initial x=0

Client A:
  invoke W(x=1) at 00:00:00.000
  return ACK    at 00:00:00.050

Client B:
  invoke R(x)   at 00:00:00.100
  return x=0    at 00:00:00.130
~~~

If the read starts after ACK, targets the same key under a linearizability contract, and no other write occurred, this history is invalid.

### 29.2. Overlapping History That Can Be Valid

~~~text
Client A:
  invoke W(x=1) at 00:00:00.000
  return ACK    at 00:00:00.100

Client B:
  invoke R(x)   at 00:00:00.050
  return x=0    at 00:00:00.070
~~~

The read can linearize before the write because they overlap. Never flag every old read during an in-flight write as a bug.

### 29.3. Testing Incomplete Writes

An especially revealing test:

1. Start writing v2.
2. Let one replica receive v2 while delaying remaining replicas in the test environment.
3. Run Read 1 against the set with v2 and a stale replica.
4. Run Read 2 after Read 1, against another set.
5. Check whether any history returns v2 and then v1.
6. Analyze commit/visibility/write-back protocols.

This reproduces the counterexample analyzed in Section 7.

### 29.4. Testing Membership and Sloppy Quorums

In staging:

- Shift replica ownership between a write and a read.
- Trigger failures and fallback/hinted handoff if supported.
- Record each operation's home replica set.
- Verify **actual** intersection, not just configured W/R numbers.
- Reconcile ACKed outcomes.

Never run destructive fault injection in production without an approved drill process.

### 29.5. Multi-Client History Testing Needs Reliable Timestamps

Wall-clock logs across unsynchronized machines can invert real-time ordering. Use a test coordinator recording invocations/responses or proper synchronization, and never deduce ordering from client timestamps with clock skew.

Distributed history checkers can verify linearizability from recorded operation sets, provided scope/specs and timed-out/incomplete operations are modeled accurately.

---

## 30. Common Misconceptions

| Misconception | Explanation |
|---|---|
| "R+W>N proves linearizability." | Only proves intersection within a fixed replica set model. |
| "R+W=N is enough too." | Two sets can be completely disjoint; strict inequality is required for guaranteed overlap. |
| "N is the total servers in the cluster." | N is usually the replica count of one partition/key in scope. |
| "W=2 means two disks fsynced." | ACK semantics depend on DBMS/config. |
| "Sending reads to R nodes is a read quorum." | Must await and interpret responses per protocol. |
| "Intersection guarantees reads return the newest copy." | Coordinators may pick older copies or ignore shared-node evidence. |
| "Picking max version is enough." | Tags need proper ordering and reads must handle incomplete writes. |
| "Background read repair creates linearizability." | If a read returns before repair finishes, the next read can regress. |
| "Two majorities create transactions." | Quorums do not make multi-item/side-effect steps atomic. |
| "W+W>N is enough for linearizability." | Write-ordering/commit/read protocols are still needed. |
| "Read–read intersection gives monotonic reads." | Version/visibility rules and proper ordering are still required. |
| "Sloppy quorums still intersect because R+W>N." | Fallback nodes can sit outside the home replica set N. |
| "Majorities from two memberships always intersect." | Reconfiguration needs protocols bridging epochs. |
| "Cassandra CL=QUORUM is CAS." | Conditional LWT is a distinct mechanism. |
| "Cassandra LOCAL_QUORUM across two DCs always intersects." | Two local quorums can live in disjoint replica sets. |
| "MongoDB majority reads are always linearizable." | Majority snapshots differ from linearizable read concern. |
| "DynamoDB ConsistentRead is a tunable R quorum." | API is a managed service contract, not exposed R/W knobs. |
| "Redis WAIT makes all reads linearizable." | WAIT governs replication ACKs, not consensus/read barriers. |
| "Reading primary is always safe." | Must protect against stale leaders after partitions/epoch changes. |
| "ACKed means impossible to lose." | Durability/failure models are independent of arithmetic intersection. |
| "R+W>N prevents overselling." | Requires atomic conditional operations or transactions. |
| "LWW timestamps match real-time order." | Clock skew and concurrent writes break this. |
| "Quorums always increase availability." | Large quorums fail operations when replicas drop. |
| "Three replicas protect against losing a region." | Must inspect failure domains, topology, and backup/DR. |
| "R+W>N is necessary for all linearizable DBs." | Leader consensus uses different read paths without exposing R/W in that form. |

---

## 31. Exercise 1: Calculating Intersection and Finding Counterexample Configs

For each row, compute:

\[
I_{\min}=\max(0,R+W-N).
\]

Then check \(2W>N\).

| N | W | R | \(I_{\min}\) | R/W Guaranteed to Intersect? | W/W Guaranteed to Intersect? |
|---:|---:|---:|---|---|---|
| 3 | 2 | 2 | ? | ? | ? |
| 5 | 2 | 4 | ? | ? | ? |
| 5 | 3 | 3 | ? | ? | ? |
| 4 | 2 | 2 | ? | ? | ? |
| 7 | 4 | 4 | ? | ? | ? |
| 7 | 3 | 5 | ? | ? | ? |
| 3 | 1 | 3 | ? | ? | ? |

### Answer Key Outline

1. N3/W2/R2: \(I_{\min}=1\), R/W yes, W/W yes.
2. N5/W2/R4: \(I_{\min}=1\), R/W yes, W/W no.
3. N5/W3/R3: \(I_{\min}=1\), R/W yes, W/W yes.
4. N4/W2/R2: \(I_{\min}=0\), R/W no, W/W no.
5. N7/W4/R4: \(I_{\min}=1\), R/W yes, W/W yes.
6. N7/W3/R5: \(I_{\min}=1\), R/W yes, W/W no.
7. N3/W1/R3: \(I_{\min}=1\), R/W yes, W/W no.

**Do not write "linearizable" into the table**: these columns only compute set intersections.

## 32. Exercise 2: Reading After an Incomplete Write

State:

~~~text
N=3, W=2, R=2.
Initially x=v1 on A, B, C.
Write v2 reaches only A, not yet ACKed.

Read 1 queries A+B -> v2.
Read 2 (after Read 1) queries B+C -> v1.
~~~

Answer:

1. Does \(R+W>N\) still hold as configured?
2. Has write v2 formed a completed write quorum?
3. Why does returning v2 then v1 violate linearizability?
4. If Read 1 merely picks max version and returns immediately, what step is missing?
5. How can a write-back read protocol handle this?
6. If background read repair runs only after ACK, can Read 2 execute before repair finishes?
7. If write v2 aborts, what history-ordering issue did Read 1 returning v2 create?

**Hint:** observing an unstabilized write can obligate subsequent reads to preserve that state. Intersecting a write quorum **that never completed** solves nothing.

## 33. Exercise 3: Two Non-Intersecting Writes

Given:

~~~text
N=5, W=2, R=4
QW1={A,B}
QW2={C,D}
```

Assume W1 ACKed before W2 started.

1. Do the two write quorums intersect?
2. Does a 4-node read quorum intersect each write quorum?
3. If A/B store X and C/D store Y, what does the coordinator rely on to choose right?
4. If X's timestamp exceeds Y's due to clock skew, can LWW pick wrong?
5. Does adding \(2W>N\) automatically create linearizability?
6. Propose a suitable version/commit/leader protocol to order writes.

## 34. Exercise 4: Sloppy Quorum

Home replica set:

~~~text
U={A,B,C}
N=3, W=2, R=2

Write ACK from {A,D}, D is fallback.
Read from {B,C}.
~~~

Answer:

1. Why is \(2+2>3\) while the two sets are disjoint?
2. Which assumption of the proof in Section 3 is violated?
3. Does hinted handoff make reads see the new write immediately?
4. If the client requires RYW, what routing/watermarks/fallbacks are needed?
5. If D fails before handoff, how must durability be evaluated?

## 35. Exercise 5: Choices for a Last-Ticket Booking System

A seat reservation system:

~~~text
seat-42 = FREE
3 replicas in one region
2 datacenters/regions for frontend
1 Redis cache for listing page
Payment service external to DB
~~~

Requirement: **a seat can be CONFIRMED at most once**.

Design:

1. What is the authoritative data/key?
2. How must the reserve operation be atomic/conditional?
3. What consensus/transaction scope is needed?
4. If a minority side loses quorum, what does the API return?
5. Can Redis cache say "tickets available" when the source is sold out?
6. If payment arrives late after hold expiry, how is it handled?
7. After a post-commit timeout, which ID must retries carry?
8. If an entire region is lost, what RPO/RTO and backup conditions apply?
9. When two clients contest the last seat, how do you test the history?
10. Why does setting \(R=W=2,N=3\) **alone** fail to prove the business invariant?

**Solution outline:** conditional grant at the authoritative source, keeping reservation and state transitions in proper transactions/protocols; idempotent timeouts/retries; read models may be eventual without allocation authority; lack of quorum never fakes success.

## 36. Exercise 6: Critiquing an Architecture Claim

A development team states:

> "We use Cassandra QUORUM, so R+W>N. Therefore all writes are linearizable, reads are never stale, counters cannot go negative, failover loses zero data, and the whole system keeps running when a datacenter fails."

Identify at least ten omitted assumptions or guarantees:

- RF and replica universe per partition/DC.
- QUORUM vs. LOCAL_QUORUM.
- Home replicas vs. fallback/sloppy behavior if enabled.
- Version/timestamp/conflict-resolution mechanics.
- Read repair or write-back completion semantics.
- How incomplete writes are observed.
- Conditional updates/CAS vs. read-modify-write.
- Transaction scope across counters and reservations.
- Commit-log sync/durability ACKs.
- Failure-domain/datacenter placement.
- Reads via caches/indexes vs. direct source.
- Failover/repair/membership behavior.
- Timeouts and unknown commit outcomes.
- Multi-region propagation.
- RPO/RTO/backups for DC loss.
- Distinct availability definitions for reads vs. writes.

Rewrite this into **scoped guarantees**, for example:

> "For partition X with RF=3 in DC Y, read/write CL=QUORUM requires the corresponding response counts. Intersection supports reasoning about reaching responding copies, yet business invariants require conditional operations, and failover/durability/linearizability require verifying the specific protocol."

---

## 37. Sample Consistency Contract for an Operation

Before shipping a quorum policy to production, write a short spec:

~~~yaml
operation: "ReadOrder(orderId)"
object_scope: "One Order in authoritative partition"
replication:
  factor: 3
  home_replicas: "Fixed set within region"
  dynamic_membership: "Requires explicit reconfiguration protocol"
read_policy:
  requested_responses: 2
  selection: "Defined by the actual DBMS protocol"
write_policy:
  acknowledged_responses: 2
  durability_condition: "Specify actual journal/commit semantics"
claimed_property:
  - "Read/write quorum sets intersect within same replica universe"
not_claimed:
  - "Linearizability without proof of read/write protocol"
  - "Atomic transaction across unrelated partitions"
  - "Immediate visibility in cache/search"
  - "Zero data loss for arbitrary region failure"
failure_behavior:
  minority_partition: "Reject or wait as required by consistency policy"
  timeout: "Outcome may be unknown; retry idempotently"
verification:
  - "Record invocation/response history"
  - "Test incomplete writes and overlapping reads"
  - "Test failover/reconfiguration in staging"
~~~

**This is a design document template, not a directly executable config file for Cassandra, MongoDB, DynamoDB, or Redis.**

### 37.1. Checklist When Stating Linearizability

| Question | What Must Be Known |
|---|---|
| **Which object?** | One key, one partition, one transaction, or multiple services? |
| **What real-time order?** | Invocation–response intervals, concurrent operations |
| **Which replicas?** | Home set, RF, membership epoch |
| **Do quorums intersect?** | R+W>N, W+W if needed, or another protocol |
| **Are tags/versions trustworthy?** | Total order/causal order and generation method |
| **How do reads process replies?** | Max tag, commit visibility, read barriers, write-back |
| **How do concurrent writes resolve?** | Leader/CAS/conflict resolution |
| **What about in-flight writes?** | Can reads see them? What happens to subsequent reads? |
| **Leader changes?** | Elections/terms/commit index/reconfiguration |
| **How durable are ACKs?** | Memory/log/fsync/replication/failure model |
| **Which read path?** | Primary, replica, cache, index, region |
| **During partitions?** | Wait, fail, or serve stale per contract |
| **How tested?** | Read/write histories, fault injection, consistency checkers |

---

## 38. Summary

The inequality:

\[
\boxed{R+W>N}
\]

has a clear mathematical meaning: within **the same fixed set of N replicas**, every read quorum of at least R elements must intersect every write quorum of at least W elements.

It is a **useful structural condition** for replicated storage protocols. However:

1. **Intersection does not specify which version the shared replica holds** or whether the write is durable.
2. **Read coordinators must use quorum evidence properly**; waiting for enough responses yet picking the wrong version still returns stale data.
3. **Incomplete writes are a critical counterexample**: a read seeing partial v2 followed by a read seeing v1 can violate linearizability despite R+W>N.
4. **Two writes need an ordering/commit mechanism**; \(2W>N\) makes write quorums overlap yet is still not a complete proof.
5. **Read write-back, tag protocols, or leader consensus** can turn quorum intersection into a linearizable guarantee under specific preconditions.
6. **Sloppy quorums, hinted handoff, local quorums, and dynamic membership** can break the "same fixed set of N replicas" assumption.
7. **Quorums do not replace CAS, transactions, journals, backups, or session consistency**. Each property solves a different problem.
8. **Linearizability must be verified via invocation/response histories** and DBMS protocols, never deduced from a single addition.
9. **R+W>N is neither universally necessary nor universally sufficient** for all linearizable DBs; many use leader/consensus protocols with different read paths.
10. **The scope of every guarantee must be stated explicitly**: key/partition, region, read/write path, failure model, commit semantics, timeouts, and availability.

**Key takeaway: "R+W>N proves a shared replica exists — linearizability requires a sound protocol proving operations observe a valid real-time history."**
