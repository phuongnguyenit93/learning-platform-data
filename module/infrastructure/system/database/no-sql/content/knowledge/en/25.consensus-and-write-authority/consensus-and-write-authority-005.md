# Consensus Quorums and Conditions for Progress

A NoSQL cluster with five voting nodes is serving orders. After a network incident, three nodes in region A can still communicate with each other, while two nodes in region B can only reach one another. Both groups are alive and both continue receiving user requests. **Which group holds the authority to confirm a new write?** If the old leader sits in the two-node group, can it keep claiming to be leader? When the network recovers, how do we know the two groups have not both confirmed conflicting values?

At the core of these questions lie **consensus quorums** and the conditions under which a system can **make progress** without breaking previously reached decisions. This is not merely dividing N by two and adding one: you must know **who the voting members are, which quorums must intersect, what authority the leader holds, which entries are truly committed, which network partitions remain connected, and which conditions force progress to pause**.

Within the **Consensus and Write Authority** chapter of **Distributed NoSQL Databases**, this lesson progresses from majority quorums to mechanisms common in Raft/Paxos, distinguishes consensus quorums from replica-style read/write quorums, explains **safety versus liveness**, partition failure models, leader election, log commits, fencing, and membership changes. It also clarifies how to choose multi-region topologies, predict availability impacts, handle unknown commits in Java, measure p99, and test network failures.

> **Core idea:** A quorum is not simply "the number of responding nodes." In a consensus protocol, it is an **eligible subset of members** used across election or commit phases under rules ensuring **conflicting decisions cannot both be confirmed**. The system can make progress only when there is a **valid quorum, connectivity, sufficient timing/stability conditions, and processing capacity** for the exact phase in flight.

> **Scope:** Examples use Raft and Paxos conceptually. Not every NoSQL database uses the same protocol, voter types, or ACK semantics. Later references to MongoDB, Cassandra, DynamoDB, Redis, and HBase help prevent conflating mechanisms; always verify against the official documentation for your exact product, version, and deployment configuration.

## 1. What Does Consensus Agree On?

**Consensus** enables members of a distributed system to agree on one or more **decisions** despite network delays, node crashes, or out-of-order messages.

Typical uses:
- Selecting a valid leader/term.
- Agreeing on the order of entries in a replicated log.
- Deciding which member configuration is in effect.
- Confirming a proposal has been accepted/committed.
- Backing a replicated state machine.

Example of a replicated log:

~~~~text
Index       101              102                 103
        +-----------+  +----------------+  +-----------------+
Entry   | Create A  |  | Reserve B: -1  |  | Mark B confirmed|
        +-----------+  +----------------+  +-----------------+
Term         7                 7                    7
~~~~

Nodes must not merely agree that "some entry exists at index 102"—they must preserve a history that **never permits two conflicting values to both be treated as committed at the same position**, within the protocol's guarantees.

### 1.1. Safety and Liveness

Two distinct classes of requirements:

| Property | Question | Example |
| --- | --- | --- |
| **Safety** | Can something bad happen? | Can two leaders both commit conflicting entries at index 102? |
| **Liveness/progress** | Can the system keep completing decisions? | Can a new request commit when three of five voters remain? |

**Safety** must hold even when the system cannot make progress: when a quorum is missing, the right behavior can be **waiting or rejecting writes**, not granting self-authorized commits to make availability look prettier.

**Liveness** requires additional assumptions, such as a quorum being able to communicate stably for long enough, a valid leader existing, fair scheduling, and storage operating within protocol bounds.

### 1.2. Consensus Does Not Mean All Data Looks Identical Immediately

A log entry being majority-committed does not mean:
- Every replica has received the entry.
- Every replica has applied it to its state machine.
- Every index, secondary index, or search projection is query-visible.
- Every client across every region knows the commit outcome.
- Email, payment providers, and external services have also committed.

**Consensus decides a history or state within protocol boundaries**, while data visibility, durability, transactions, and external side effects require their own contracts.

## 2. Majority Quorum: The First Formula

In a configuration with **N voting members**, each holding one vote, a strict majority is:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

A majority has **strictly more than N/2 votes**.

| Voters N | Majority Q | Voters that can be lost while retaining a majority, assuming remaining ones connect |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |
| 7 | 4 | 3 |
| 9 | 5 | 4 |

Under a stable majority model where remaining nodes can communicate with each other, the maximum member failures tolerated while still forming a quorum is:

\[
f=\left\lfloor\frac{N-1}{2}\right\rfloor
\]

This is **not an uptime probability** or a guarantee that every request succeeds: you must still account for placement, routing, leader election, disks, networking, overload, and the commit protocol.

### 2.1. Why Must It Be a Strict Majority?

With N=5:
- The first quorum has at least 3 voters.
- The second quorum has at least 3 voters.
- Two subsets of size 3 from a set of 5 **cannot be disjoint**.

The inequality:

\[
|Q_1|+|Q_2|>N
\]

guarantees an intersection of at least one member when two quorums are drawn from **the same stable membership set**.

For two size-3 majorities out of N=5:

\[
|Q_1\cap Q_2|\ge3+3-5=1
\]

A member in the intersection provides an information link, **provided the protocol requires nodes to persist and use that information properly**. Set intersection alone does not prove the whole system is safe.

### 2.2. Counting Responses Differs from Counting Valid Votes

A cluster has:
- 5 voters.
- 2 non-voting read replicas.
- 1 analytics consumer.
- 1 witness participating only in certain decisions.

Saying "6 nodes returned ACK" is insufficient if only **2 valid voters** responded for an operation needing a 3-vote majority.

Ask:
- Who belongs to the active **voting configuration**?
- Which **phase** (election or log replication) do the responses belong to?
- Which members are still in the current term/epoch?
- Are any members read-only, learners, or witnesses?
- Does the ACK mean **received, appended, durable, accepted, or committed**?

## 3. Why Must Quorums Intersect?

Suppose a system has 5 voters: A, B, C, D, E.

~~~~text
Quorum X = {A, B, C}
Quorum Y = {C, D, E}

Intersection: {C}
~~~~

If a new proposal or leader gathers information from quorum Y, C can carry forward information about an earlier decision from X **according to protocol rules**.

One way to think about it:

~~~~text
Decision 1 is confirmed by a quorum.
Decision 2 may conflict with Decision 1.

To prevent conflicts, the protocol must force new decision rounds
to encounter or inherit required information from prior decisions.
~~~~

**Quorum intersection is an essential structural condition for safety**, yet a sound algorithm also needs:
- Ballots/terms/epochs to distinguish rounds.
- Rules for accepting/rejecting proposals.
- Rules preserving already-chosen values.
- Durability of promised/accepted state under the fault model.
- Handling stale leaders and delayed messages.
- Safe membership management.

### 3.1. What If Two Groups Do Not Intersect?

Suppose N=4, yet two-node quorums are permitted:

~~~~text
Group 1 = {A, B}
Group 2 = {C, D}
~~~~

Each group could accept a different value without **encountering any shared node**. If a majority-based protocol allowed 2/4 to commit, it would break safety.

That is why a majority for N=4 is **3**, not 2.

### 3.2. Majorities of Different Configurations Do Not Automatically Intersect

Old configuration:

~~~~text
Old = {A, B, C}
~~~~

New configuration:

~~~~text
New = {D, E, F}
~~~~

An Old majority can be `{A,B}`; a New majority can be `{D,E}`. The two sets **do not intersect**.

That is why changing voting membership requires a **reconfiguration protocol**, not editing config files node by node and assuming both clusters are valid.

## 4. Three-Node Clusters and When Progress Continues Under Failures

With N=3, Q=2.

~~~~text
        Node A
        /    \
     Node B--Node C
~~~~

### 4.1. One Node Crashes

A and B remain connected; C dies:
- A+B reaches **2/3**.
- A valid leader can be elected if protocol and log history permit.
- New writes can commit if leader, logs, storage, and other steps operate properly.
- Some operations may time out during election or replay.

Saying "there is a majority" is an **important necessary condition**, not proof every request completed.

### 4.2. 2–1 Partition

~~~~text
A <----> B       X       C
   Group 2                 Group 1
~~~~

In a majority consensus group:
- Group A+B **can** elect/maintain a leader and commit per protocol.
- C alone **cannot** confirm new writes requiring a 2/3 majority.
- If C was the old leader, it may not notice immediately that it lost connectivity, yet **it must not be able to commit new entries when conditions fail**.
- Clients calling C may receive timeouts, redirects, or rejections.
- C may still serve stale data under a weak read mode if the application explicitly permits it; **never call that a linearizable read**.

### 4.3. Only One Node Left

A single node in a 3-voter configuration lacks a quorum.
- Never lower Q from 2 to 1 during a partition to keep writing under the same safety contract.
- It can recover when another voter returns or via an authorized, protocol-supported reconfiguration.
- Unsanctioned "force bootstrap" or "force new cluster" actions can fork or lose committed history.

**Loss of majority must be recognized as a progress limit**, not a timeout parameter to raise endlessly.

## 5. Five-Node Clusters: Two Failures Tolerated, But Not Every Network Split

N=5, Q=3.

### 5.1. Two Nodes Crash

~~~~text
Alive: A, B, C
Down:  D, E
~~~~

A+B+C forms a majority if connected. The system can keep deciding, though headroom is lower and nearly zero additional failure tolerance remains.

### 5.2. 3–2 Partition

~~~~text
A--B--C      X      D--E
3 voters             2 voters
~~~~

- The side with 3 can make progress.
- The side with 2 cannot commit under a majority protocol.
- This is not "the whole cluster is available" in the sense that clients on every side can perform strong writes.
- Clients must be routed to the authoritative side if reachable network paths exist.

### 5.3. 2–2–1 Partition

~~~~text
{A,B}       {C,D}       {E}
~~~~

No group has 3 voters **able to exchange messages with each other**. Even though all five nodes are running, no single group meets progress conditions.

**Alive node count ≠ nodes able to form a quorum.**

### 5.4. Why Does Adding Nodes Not Always Help?

From N=3 to N=4:
- Majority rises 2 → 3.
- Tolerated voter failures while retaining a majority stays at 1.
- An extra voter must be managed and respond in certain phases without increasing voter fault tolerance.

From N=3 to N=5:
- Majority 2 → 3.
- Can lose 2 voters under matching conditions.
- In exchange, replication/coordination cost, placement, membership, and recovery overhead can grow.

**Choose voter counts based on your failure model and topology**, not "more is always faster." Many systems prefer odd voter counts to optimize vote efficiency for a target fault tolerance, though real deployments also involve witnesses/learners/region placement and other constraints.

## 6. Consensus Quorums Differ from Replica Read/Write Quorums

Some NoSQL databases let you configure:
- Replication factor N.
- Read consistency R.
- Write consistency W.

A familiar condition:

\[
R+W>N
\]

in a stable replica-set model indicates **read and write quorums intersect**.

This is useful reasoning, yet **it does not turn every read/write operation into a consensus protocol**.

| Aspect | Consensus quorum | Replica read/write quorum |
| --- | --- | --- |
| Primary goal | Agree on decisions, leadership, or log/values | Determine how many replicas must respond to read/write |
| Typical metadata | Term, ballot, accepted value, commit index | Replica version, timestamp, digest, or equivalent policy |
| Safety | Algorithm preserves chosen decisions | Depends on full read/write protocol and conflict semantics |
| Progress | Depends on reachable quorum, leader/proposer, and timing | Depends on consistency level, replica availability, and coordinator |
| Quorum intersection | Essential to algorithm's quorum design | Can help observe recent writes under suitable assumptions |
| Concurrent writes | Decided by consensus ordering/acceptance rules | May require resolvers, LWT, or other policies |
| Membership | Reconfiguration must preserve intersection | Changing replica sets also needs safe semantics |

### 6.1. Quorum Intersection Alone Is Not Linearizability

Suppose a write is ACKed by A and B, and a read queries B and C. They intersect at B, yet consider the read algorithm:
- Does it use B's version metadata?
- Does it choose a committed or sufficiently recent value?
- Does it synchronize concurrent writes?
- Does it accept sloppy quorums across alternate nodes?
- Is there leader metadata/lease/term enforcement?
- Does it enforce real-time read-after-write ordering?

Knowing "B replied to both" does not prove the read is linearizable. You need the **protocol's complete contract**.

### 6.2. Cassandra QUORUM Is Not Automatically Raft

A regular write at consistency level `QUORUM` in Cassandra does not mean every write passes through a cluster-wide Raft replicated log.

Cassandra has regular replication/consistency levels and separate mechanisms for conditional updates/LWT. Regular levels and CAS/serial consistency protocols must be analyzed **separately**—never use the word "quorum" to infer multi-partition serializable transactions.

### 6.3. Majority ACK in Different Databases Does Not Mean Identical Durability

Differences include:
- Did the replica merely receive the message or write to its WAL?
- Was `fsync`/journaling performed before ACK?
- Is a new leader guaranteed to contain the committed entry?
- Has a write in the primary region reached the DR region?
- Does the quorum count only voters, data-bearing members, or witnesses too?

**Quorum is a structural condition; durability is part of an operation's concrete contract.**

## 7. Raft: Quorums for Elections and Commits

**Raft** is a replicated state machine algorithm well suited for illustration. A Raft group has:
- **Leader:** coordinates writes and replication.
- **Followers:** receive logs/heartbeats and vote in elections.
- **Candidates:** request votes when electing a leader.
- **Terms:** monotonically increasing election epochs.
- **Log entries and commit index:** describe the agreed history.

### 7.1. Elections Require More Than Counting Live Nodes

A candidate in a 5-voter configuration needs a valid majority, typically 3/5.

However:
- Each voter enforces rules to vote properly per term.
- The candidate's log must satisfy Raft's "up-to-date" rule.
- An outdated candidate cannot be elected simply because enough nodes are reachable.
- Network splits/timing can cause split votes and repeated elections.

~~~~mermaid
sequenceDiagram
    participant C as Candidate
    participant V1 as Voter 1
    participant V2 as Voter 2
    participant V3 as Voter 3
    C->>V1: RequestVote(term, lastLogInfo)
    C->>V2: RequestVote(term, lastLogInfo)
    C->>V3: RequestVote(term, lastLogInfo)
    V1-->>C: Granted if valid
    V2-->>C: Granted if valid
    Note over C: Majority including own vote?
    C-->>C: Become leader if quorum reached
~~~~

Vote counting must follow **the active configuration and protocol rules**, not arbitrary HTTP 200 responses.

### 7.2. Committing Log Entries by Majority

Example within the current term:

~~~~text
Leader A: log[105] = Reserve(OP-101)
Follower B: log[105] = Reserve(OP-101)
Follower C: not received yet
Follower D: not received yet
Follower E: not received yet

A+B = 2/5: insufficient majority.

When C writes the entry per rules:
A+B+C = 3/5: majority replication condition met.
~~~~

Raft also enforces a critical rule on how the leader **uses current-term entries to infer commits** of earlier-term entries. It is inaccurate to say **"any entry from any term appearing on 3/5 nodes is immediately marked committed by the leader"** while ignoring this rule.

### 7.3. Commit and Apply Are Two Distinct Milestones

~~~~text
log received/appended
    -> committed by protocol
    -> applied to state machine
    -> client result observed
~~~~

A follower may have received an entry without applying it yet. A leader may commit an entry and lose the response. Caches or search indexes outside the Raft group may lag far behind.

**Never infer that three nodes receiving identical bytes means every read API observes the same state.**

### 7.4. Old Leader Losing Quorum

Suppose A is leader in term 8, isolated with only one other voter. B, C, and D form a majority on the other side and can elect a term-9 leader.

A may:
- Keep believing it is leader for a while.
- Accept requests into memory/queues before noticing quorum loss.
- Be unable to commit new writes requiring a majority per protocol.
- Eventually receive the newer term or time out and relinquish leadership.

Applications must never treat **"old leader returned an internal ACK or appended locally"** as a successful commit when the API's commit condition was not satisfied.

## 8. Paxos: Proposals/Ballots and Intersecting Quorums

**Paxos** also uses intersecting acceptor quorums to protect decisions.

In a conceptual summary:
1. A proposer chooses a new ballot/proposal number.
2. Phase 1 gathers promises and previously accepted information from a quorum.
3. The proposer may have to adopt a prior value per Paxos rules.
4. Phase 2 sends accept requests and requires an acceptor quorum to accept.
5. The value becomes **chosen** under protocol conditions.

### 8.1. Why Does Intersection Across Phases Matter?

Once a value has been accepted/chosen by a quorum, a later-ballot proposal must never pick a conflicting replacement value. Quorum intersection lets the new proposal encounter the necessary history, and value-selection rules preserve safety.

Still, **a proposer sending messages without reaching a quorum cannot declare a value chosen**.

### 8.2. Liveness in Paxos Also Needs Stability

Two proposers continuously competing, raising ballots, and preempting each other can prevent requests from completing even when enough acceptors are healthy.

A **stable leader/proposer** mechanism or suitable backoff/coordination enables progress. This illustrates:

> **Having a reachable quorum is necessary, yet not always sufficient to guarantee progress under every adversarial scheduling sequence.**

### 8.3. Raft and Paxos Differ in Many Details

Both use quorums/intersection and term/ballot generations, yet:
- Leader election differs.
- Commit/read/reconfiguration rules have variants.
- Systems implement Multi-Paxos, Raft, or specialized protocols.
- The word "quorum" may appear in phases with different shapes.

Read **the exact implemented protocol** before turning textbook rules into rigid operational assumptions.

## 9. What Does "Progress Can Continue" Mean?

An operation makes **progress** when it can complete under the system's promised conditions rather than waiting forever on something unreachable.

Three levels can be separated:

1. **Reachability:** Can enough configured voters exchange the required messages?
2. **Protocol progress:** Is there a valid leader/proposer, stable term/ballot, and protocol conditions to decide?
3. **Application progress:** Even if the database can commit, do the application, capacity, transaction resources, auth, and required downstream dependencies allow returning a business result?

Checking "3 of 5 nodes respond to ping" evaluates only one slice of the first level.

### 9.1. Typical Necessary Conditions for a Majority-Committed Write

- The active voting configuration is known.
- At least Q voters are operational and **connected along the required paths**.
- A valid leader can be elected or verified if the protocol requires one.
- The quorum completes log/ballot RPCs in the valid term.
- Storage/WAL on required members satisfies the durability contract.
- No incomplete reconfiguration blocks quorum rules.
- Requests pass auth/business guards without unbounded overload.
- A relatively stable network window lasts long enough for election/replication to complete.

**Quorum reachable ≠ guaranteed commit completion.** Unstable quorums or stalled disks can still cause timeouts.

### 9.2. A System Does Not Need to "Know for Certain" a Partition Occurred

In an asynchronous network, timeouts cannot distinguish reliably among:
- Dead node.
- Alive but partitioned node.
- Node paused by GC.
- Very slow node.
- Delayed message.

Protocols use timeouts to raise **suspicion** and trigger elections or recovery; safety must ensure false suspicions never allow two conflicting decisions to commit.

### 9.3. FLP and the Impossibility of Unconditional Progress Guarantees

The classic FLP result shows that in the standard model, **no deterministic consensus algorithm can guarantee termination in a fully asynchronous system when even a single process crash is possible**, while preserving corresponding correctness properties.

This **does not make Raft/Paxos useless**. They make progress under more realistic assumptions:
- The network eventually stabilizes long enough (**eventual/partial synchrony**).
- Enough voters remain operational.
- A leader/proposer can stabilize.
- Required timing and scheduling conditions hold.

Operational lesson: **you cannot promise every strong write will always finish under arbitrary delays or partitions**. Systems need timeouts, `UNKNOWN` states, health/readiness signals, and clear temporary-unavailability responses.

## 10. Quorum Availability Depends on Topology, Not Just N

Same 5 voters, two placements:

**Topology A:**

~~~~text
Region VN: A, B, C
Region EU: D
Region US: E
~~~~

**Topology B:**

~~~~text
Region VN: A, B
Region EU: C, D
Region US: E
~~~~

In Topology A, losing VN completely leaves D+E=2/5, **not enough for a majority**.

In Topology B:
- Lose VN → C,D,E=3/5, quorum can survive.
- Lose EU → A,B,E=3/5, quorum can survive.
- Lose US → A,B,C,D=4/5, quorum can survive.

Still, **which regions remain connected to which** and **leader/write traffic paths** determine whether progress actually continues.

### 10.1. Does Spanning Regions Raise Majority Latency?

If a leader in VN needs an ACK from a voter in EU or US to commit, write latency can incur:
- Inter-region RTT.
- Disk log latency on the remote voter.
- Bandwidth limits and packet loss.
- Replica backlogs.
- Pipelining and batching behavior.

A local-zone majority can be faster, yet carries a narrow failure domain. There is no single optimal topology; design around **RPO/RTO, region-loss tolerance, p99 targets, and network cost**.

### 10.2. Three-Region Problem with 3 Voters

~~~~text
VN: A
EU: B
US: C
Q=2
~~~~

If one region goes down:
- The other two regions can form a majority if connected.
- Strong writes still require cross-region round trips even when all three regions are healthy.
- Leader failovers also incur cross-region network timing.

If connectivity breaks between every pair of regions (three isolated islands), **no group has 2 voters**, even while every node is alive.

### 10.3. Witnesses and Arbiters Do Not Hold Full Data for Recovery

A **witness/arbiter** may participate in certain votes yet **does not retain the same data as a data-bearing replica**, depending on the product.

Example:
- Two data nodes A, B and one witness W.
- If A is lost, B+W may provide enough votes for certain decisions.
- Yet W lacks the full data log needed to replace A.

Therefore separate:
- **Election quorum:** who can vote?
- **Data durability quorum:** which data nodes durably persisted the entry?
- **Recovery eligibility:** which nodes have up-to-date logs/state to take over?
- **Read availability:** which nodes can actually serve queries?

Never say "3 votes means three full data copies."

## 11. The Minority Side Cannot Commit, So What Can It Do?

When a group lacks quorum:
- It may still accept TCP connections.
- It may still hold in-memory caches.
- It may serve certain eventual/local reads if the API allows.
- It may accept intents into a **local queue** under a different contract.
- It may return errors/redirects when strong writes cannot execute.
- It may wait/retry until quorum recovers.

### 11.1. Accepting an Intent Differs from Confirming a Commit

Two API responses:

~~~~json
{
  "operationId": "OP-101",
  "status": "QUEUED",
  "durability": "local-queue-only"
}
~~~~

and:

~~~~json
{
  "operationId": "OP-101",
  "status": "COMMITTED",
  "orderId": "O-901"
}
~~~~

are **two different contracts**. A minority node may durably persist an intent locally, yet it **must never pretend** the write committed in the consensus group without quorum.

If two regions accept local intents concurrently, handle:
- Deduplication on replay.
- Business conflict resolution.
- Never returning `CONFIRMED` for reservations/payments before the true authority decides.
- Local-queue RPO and region-loss handling.

### 11.2. Stale Reads Must Be Declared Honestly by Mode

A follower without quorum might return version 41 while the majority already committed version 42.

If the endpoint promises eventual reads, returning 41 conforms to contract.

If the endpoint promises linearizable reads, returning 41 after 42 completed **violates the contract**. The endpoint needs a valid read protocol (leader/quorum/read barrier) or must wait, route, or fail.

### 11.3. Increasing Retries Does Not Create a Quorum

If a minority is partitioned for 10 minutes:
- Retrying every 10 ms will not conjure a third voter.
- Aggressive retries only spike queues, CPU, and connection pressure.
- Clients need deadlines, bounded backoff+jitter, circuit breakers, and clear error responses.

**Losing quorum is a topology/protocol condition**, not a transient performance glitch solvable by adding threads.

## 12. Leader Ownership and Fencing Tokens

An old leader can keep executing code after its term is no longer valid. Inside a correct consensus store, it cannot commit new entries against the protocol, yet **external resources** (file systems, payment processors, caches, or other databases) may not know the term changed.

### 12.1. Old Leader vs. New Leader Example

~~~~text
T0 Leader A term=7 processes job.
T1 A pauses due to GC.
T2 Quorum elects B term=8.
T3 B sends write to external storage.
T4 A wakes up and also sends write to external storage.
~~~~

If external storage accepts both writes unfenced, it can:
- Overwrite newer data with stale data.
- Trigger duplicate side effects.
- Break invariants outside the consensus group.

### 12.2. Epoch-Based Fencing

A resource can track `lastAcceptedEpoch`:

~~~~text
write(resource, epoch, payload):
    IF epoch >= lastAcceptedEpoch
        apply according to operation's own guard
        lastAcceptedEpoch := max(lastAcceptedEpoch, epoch)
    ELSE
        reject stale writer
~~~~

This is a **conceptual model**. In real systems, checking and updating the epoch must be protected atomically at the authoritative resource. Merely sending an integer in an API call without server-side enforcement does nothing.

### 12.3. Terms Do Not Replace Business operationId

- **Term/epoch/fencing:** blocks old writers using expired authority.
- **OperationId/idempotency key:** prevents the same business intent from executing twice on retry.
- **Version/CAS:** prevents overwriting changed state.
- **Transaction:** protects multiple changes within supported scope.

A system may need **all four**. If OP-101 already committed, a new leader must not generate OP-102 just because the term incremented.

### 12.4. Leases and Clocks

Leader leases can optimize read/write paths in certain protocols, provided assumptions hold on:
- Clock drift.
- Lease validity and renewal.
- Pauses/GC.
- External resource fencing.
- Failover and overlapping leases.

A Redis TTL lock or a local `isLeader=true` flag alone does not prove safe write authority across partitions. For critical business invariants, enforce authority at the point of side effect.

## 13. Voting Membership Changes: Progress Conditions Can Shift

When adding or removing voters, never just edit N in a dashboard.

Example:
- Old config = `{A,B,C}`.
- New config = `{B,C,D,E,F}`.

If some nodes believe Old is active while others believe New is active, decision groups might fail to intersect under naive rules. Consensus protocols use **configuration change** mechanisms to preserve safety.

### 13.1. Joint Consensus and Staged Reconfiguration

An approach like Raft's joint consensus uses an intermediate phase where decisions require quorums from both **old and new configurations**, preventing two separate groups from making conflicting decisions.

~~~~text
Old configuration
       |
       v
Joint transitional configuration
       |
       v
New configuration
~~~~

Exact mechanisms depend on implementation (some systems switch one voter at a time with strict rules). What matters is **never allowing two independent configurations to confirm concurrent decisions**.

### 13.2. Progress During Transition Can Be Harder

If a transitional phase requires both an old quorum **and** a new quorum:
- Losing a node in the old configuration can block the old quorum.
- A new node that has not caught up may not be ready to vote.
- Placement/network shifts may prevent both quorums from being reachable together.

Membership changes therefore require:
- Healthy enough voters before starting.
- A learner/catch-up phase if supported by the protocol.
- Serialized/controlled sequential changes.
- Monitoring membership state and commit index.
- Never editing configurations independently during a partition.

### 13.3. Learners / Non-Voters

A new replica can be added as a **learner**:
- Receives/replicates logs to catch up.
- Does not count toward voting quorums yet.
- Is promoted only after meeting eligibility conditions.

This avoids raising the quorum threshold before the new node can contribute. Exact features and promotion steps depend on the product.

### 13.4. Reconfiguration Is Not a "Skip Majority" Button

When only a minority of a configuration remains, never declare them a fresh independent configuration solely to resume writes.

Emergency recovery procedures may require controlled intervention and carry explicit tradeoffs around losing ACKed history; follow vendor documentation and audited runbooks. **Never hand-edit production membership metadata by guesswork.**

## 14. Election Quorums and Commit Quorums Must Be Evaluated Together

An easily misunderstood case:

~~~~text
Node A is both the old leader and holds entry X.
Nodes B, C form a new majority.
~~~~

Why cannot B/C elect a leader missing committed entries and overwrite X?

In Raft, the **log up-to-date** election rule and log-replication/commit rules work together to protect committed entries. In Paxos, promise/accepted-ballot metadata and value-selection rules preserve chosen decisions.

**Electing across 2/3 nodes is not safe if the election protocol ignores log history.**

### 14.1. Majority Elections Cannot Be Verified by Ping

A tool showing:

~~~~text
A: responding
B: responding
C: responding
~~~~

only reports reachability. It does not tell you:
- Which node has the latest term.
- Which node has a sufficiently up-to-date log.
- Who voted in this term.
- Which writes committed.
- Which storage is durable.
- Whether any candidate was validly elected.

Health checks serve routing/alerting; **they do not replace protocol evidence**.

### 14.2. ReadIndex or Read Barriers

In some Raft implementations, a **leader linearizable read** must prove the leader still holds authority at that time, for instance via **ReadIndex/quorum confirmation** or a proven lease protocol.

You cannot simply read memory on a node that used to be leader and assume it is a strong read. After a partition, an old leader may have lost authority without knowing it.

## 15. When a Quorum Is Alive Yet Still Fails to Make Progress

### 15.1. Elections Repeatedly Splitting Votes

Three of five voters can communicate, yet multiple candidates time out together and split votes:
- A mathematical quorum exists.
- Leadership stays unstable.
- Requests time out.

Randomized election timeouts, backoff, and heartbeat tuning help, yet unconditional termination cannot be guaranteed in an asynchronous network with unbounded delays.

### 15.2. Slow Logs/Disks

A majority may respond to pings, yet:
- WAL append/fsync stalls.
- Disks fill up.
- Replicas fail to complete RPCs.
- Checkpoints/recovery take too long.

If the commit policy requires durable ACKs, **a reachable voter that cannot persist durably** does not advance write progress.

### 15.3. Leader Lacks an Up-to-Date Log

A candidate may reach a majority yet get rejected due to an outdated log. A stable, eligible candidate is required to win.

### 15.4. Stuck Membership Changes

Mid-reconfiguration, old and new quorums might not both be achievable. Looking only at the new N is misleading.

### 15.5. Quorum Can Commit Logs, Yet the Application Cannot Complete

For example, the Order DB has quorum, yet:
- Inventory authority on another shard lacks quorum.
- The payment provider is unreachable.
- The uniqueness service is down.
- The transaction coordinator is unavailable.

The database consensus group makes progress while **the business workflow must stay `PENDING`/`UNKNOWN` or reject**.

### 15.6. Overloaded Leader

A leader experiences:
- Hot-key contention.
- Client retry storms.
- Log replication backlogs.
- GC pauses.
- A slow cross-region quorum member.

Quorum still exists, yet effective throughput drops sharply. Distinguish **unable to satisfy commit conditions** from **conditions satisfied, yet capacity/latency misses SLOs**.

## 16. Safety During Partitions and CAP

The CAP theorem is often used to frame the boundary: in executions with partitions, a system cannot simultaneously maintain **linearizable consistency** and **availability in the sense that every request to a non-failing node receives a valid response** for the target object.

A majority consensus group typically **prioritizes safety** for decisions:
- The majority side can continue.
- The non-majority side must block or refuse consensus-dependent confirmations.
- Some requests may wait indefinitely if the partition never heals.

This does not mean "the system is always unavailable." On a healthy network, the cluster serves normally; during a 3–2 partition of N=5, the group of 3 can still commit.

### 16.1. Distinguish CAP Availability from Operational SLOs

| Goal | Example | What is measured |
| --- | --- | --- |
| **CAP A** | Every operation on a healthy node gets a valid response in the model | Theoretical property |
| **Operational availability** | 99.95% of requests succeed within deadline | Success rate, error budget |
| **Consensus progress** | Can a quorum group commit log entries? | Election/commit throughput |
| **Business availability** | Do customers actually complete orders? | Confirmed bookings, checkout completion |
| **Data safety** | No two bookings hold the same slot | Invariant violations |
| **Durability** | Which node/region failures do ACKed writes survive? | Recovery drills, RPO |

An endpoint can return HTTP `202`/`PENDING` very quickly and count as an API response, yet **it has not promised the booking committed**. Never cite that as proof you avoided CAP tradeoffs.

### 16.2. "Letting the Minority Write Temporarily" Changes the Contract

An application can accept local offline intents and sync after recovery. That works well for:
- Drafts.
- Deduplicated/replayable telemetry.
- Mergeable shopping carts.
- Tasks not requiring immediate global invariants.

However, for:
- The last item in stock.
- A unique booking slot.
- Wallet balances.
- Immediate access revocation.

accepting a local intent **is not enough to return `CONFIRMED`**; you need an authoritative decision, escrow rights, or another business mechanism.

## 17. Quorum and Write Durability: Failure Domains Decide

Suppose a quorum of three voters A, B, and C sits in **one availability zone**, while D and E sit in other zones.

A write gets 3/5 ACKs, then A, B, and C all lose power simultaneously:
- Depending on the protocol and where data persisted, recovery risk differs from losing just one voter.
- Quorum safety covers decisions and history under the protocol's fault model, whereas **deployment placement and common-mode failures** require separate analysis.
- If the surviving nodes lack logs or cannot form a quorum, availability and recovery suffer.

**Never infer "majority ACK = RPO 0 against every disaster."** Verify:
- Which replicas durably persisted the log?
- Which hosts/zones/regions hold them?
- Are there non-data-bearing witnesses?
- Where are backups/PITR stored?
- Can a single shared failure take down a whole quorum or its logs simultaneously?

### 17.1. Quorums and Backups Address Different Risks

Replication/consensus preserves history across certain node failures; backups recover from:
- Accidental operator deletions.
- Buggy mass overwrites.
- Logical data corruption.
- Ransomware or deletes replicated across all copies.
- Point-in-time recovery needs.

Three or five voters never replace **backup/restore drills**.

### 17.2. RTO Cannot Be Inferred from Voter Count

With N=5 and two nodes lost, quorum remains, yet:
- Leader election takes time.
- Snapshot/log replay can be slow.
- Client DNS/routing may lag.
- Caches are cold.
- Recovering quorum voters are still catching up.

**RTO** is the time until the service meets its full contract again, not merely "3/5 nodes are online."

## 18. When Should You Increase Quorum Size or Voter Count?

Increasing voter counts can:
- Raise tolerated voter failures.
- Spread failure domains.
- Increase data/metadata replication.
- Raise election/membership complexity.
- Change decision-quorum RTT.
- Increase recovery capacity demands.

Key factors:
- Fault model: node, zone, or region loss?
- Topology: where are voters placed?
- Write latency p99 target?
- Data durability and read consistency?
- Network egress/cost?
- Election/failover stability?
- How many independent shards/consensus groups exist?
- Does a hot tenant or key need a different local authority?

### 18.1. Do Not Pick N=5 Just Because "It Sounds Safer"

If all five voters sit in the same rack:
- A single rack failure can still take down the group.
- N=5 provides no better failure-domain isolation than three well-distributed voters.

To survive a region failure, **placement and voter counts in the remaining regions** matter far more than N alone.

### 18.2. Higher Replication Factor Does Not Automatically Raise Write Throughput

In a consensus group, writes typically flow through one leader or coordination point. Adding voters:
- Can improve fault tolerance.
- Does not split **one hot key's** load across independent authorities.
- Can increase replication work and network traffic.
- Can slow the majority path under poor placement.

To scale write throughput, you may need **sharding into multiple consensus groups**, better partition keys, or a revised invariant model—not blindly increasing the replication factor.

## 19. Multiple Shards: Each Consensus Group Progresses Independently

Suppose:
- 64 shards.
- Each shard has its own replication/consensus group.
- Shard 12 lacks quorum; the other 63 have quorum.

What happens:
- Point writes to shard 12 block or fail.
- Writes to other shards continue working.
- A transaction touching both shard 12 and shard 30 is impacted.
- Analytics scans across all shards suffer tail latency from shard 12.
- A cluster-wide metadata/control-plane outage can still impact all 64 shards if shared.

Therefore track **quorum availability per shard/group**, not a single "cluster UP" status.

### 19.1. Multi-Shard Transactions Need Progress Across Multiple Groups

A transaction:

~~~~text
Reserve SKU-A -> Shard 12
Reserve SKU-B -> Shard 30
Insert Order  -> Shard 48
~~~~

Even when Shard 30 and Shard 48 have quorum, if Shard 12 lacks quorum:
- A shared invariant cannot be confirmed if the transaction requires all three.
- A transaction coordinator or commit protocol must handle retries/timeouts.
- Some systems support distributed transactions; others guarantee atomicity only per item/partition.

**Per-shard quorums do not automatically turn separate writes into an all-or-nothing transaction.**

### 19.2. Deadlocks/Timeouts Do Not Mean Transaction Rollback

If a coordinator times out after sending commit to some participants:
- The outcome may be `UNKNOWN`.
- Check the transaction identity or operation ledger.
- Never start a fresh business transaction without a deduplication guard.

## 20. Write Authority and a Single Authoritative Source

Some systems assign a **single writer authority** per aggregate/shard to simplify ordering:
- One leader receives writes.
- Followers acknowledge logs/commits.
- Clients must route to the valid leader.

Strengths:
- Clear decision path.
- Straightforward sequential log within group scope.
- Contending clients on an aggregate meet the same authority.

Limitations:
- The leader concentrates write traffic.
- Failovers require elections.
- Remote clients incur RTT.
- External side effects need fencing.
- A hot aggregate is not solved by adding followers.

### 20.1. "Has Leadership" Differs from "Has Commit Authority"

A node can:
- Have been elected leader previously.
- Temporarily lose majority.
- Not yet have heard about a newer leader.
- Still hold a local leader flag.

**New commit authority must be proven per protocol in a valid term**, not by a local state variable in the application.

### 20.2. Application Ownership Outside the Consensus Group

If a worker owns a shard job via a lease:
- Expiring leases require ownership epochs.
- Writes to target storage must verify epochs/fencing where needed.
- Worker handoffs must not duplicate business effects.
- Each job needs an operation ID or effect guard.

Consensus in the control plane selects the owner, while **the data plane must enforce that decision**.

## 21. Read Consistency in Consensus-Backed NoSQL

Having a consensus quorum for logs does not automatically make every read linearizable.

Read paths vary:

| Read path | Condition | Risk or tradeoff |
| --- | --- | --- |
| Leader read with proper read barrier/quorum validation | Verifies leader authority/commit visibility | Incurs coordination latency |
| Protocol-verified leader lease read | Valid lease and clock assumptions | Must audit clock/drift/fencing |
| Follower eventual read | Returns local applied state | Can be stale |
| Follower read requiring `minCommitIndex` | Waits/routes to sufficiently applied replica | Can raise p99 or become unavailable |
| Cache | TTL/invalidation | Does not automatically inherit source linearizability |
| Search/read model | CDC/index refresh | Query-visible lag |
| Transaction snapshot | Snapshot/isolation rules | Not identical to global latest point-in-time read |

### 21.1. Read-Your-Writes

A client writes `x=10` successfully on the leader, then reads an unapplied follower:

~~~~text
Write x=10 -> consensus committed, ACK
Follower read -> x=9
~~~~

This is valid if the API **allows eventual follower reads**. If it promises read-your-writes, you must:
- Route to a sufficiently up-to-date source/replica.
- Pass a supported session/version/commit-index token.
- Wait for the follower to catch up.
- Or fail explicitly instead of silently returning `x=9`.

### 21.2. A Quorum Read Is Not Simply GETting Any Two Replicas

A linearizable read on Raft cannot be implemented naively as "GET two of three nodes and pick the value with the highest timestamp" without a protocol protecting ordering, leadership, and commit state.

**Quorum intersection is one ingredient in a safety proof, not a complete read algorithm.**

## 22. Timeout After Quorum Commit: Client May Not Know the Outcome

A common scenario:

~~~~mermaid
sequenceDiagram
    participant C as Java client
    participant L as Leader
    participant F1 as Follower 1
    participant F2 as Follower 2
    C->>L: Reserve(OP-101)
    L->>F1: Append entry
    L->>F2: Append entry
    F1-->>L: ACK
    Note over L: Quorum commit reached
    L--xC: Response lost
    Note over C: Timeout, outcome UNKNOWN
~~~~

When a client times out, possibilities include:
1. Request never arrived.
2. Leader rejected it before commit.
3. Request is still processing and may commit later.
4. Request already committed; ACK was lost.

**There is no universal "rollback" inference from a `SocketTimeoutException`.**

### 22.1. Retrying With the Same operationId

A business operation:

~~~~json
{
  "operationId": "OP-101",
  "tenantId": "T-42",
  "sku": "BOOK-42",
  "quantity": 1,
  "requestFingerprint": "hash-of-canonical-request"
}
~~~~

When retrying with the same `operationId`:
- If already committed, return **the recorded result**.
- If never started, execute under a unique/conditional guard.
- If in-flight, block/coordinate so two effects never run.
- If the same key arrives with a different payload, return conflict.

This requires a **ledger or command deduplication record** persisted within the same atomicity/transaction boundary as the side effect.

### 22.2. Writing the Ledger Separately After the Write Is Wrong

Flow:

~~~~text
1. Decrement stock.
2. Insert processedOperationId.
~~~~

Crashing after 1 before 2 lets a retry decrement again. Reversing the order can record the ledger while leaving stock unchanged.

To stay correct:
- Persist side effect + ledger atomically when the engine supports it.
- Or use a state machine/reservation workflow with explicit compensation/reconciliation.
- Never rely on caches or eventual indexes to prove an operation never occurred.

### 22.3. Quorum Commit Does Not Solve Exactly-Once at Payment Providers

A database replicated log can ensure a command applies once under protocol rules, yet calling an external payment provider outside the group can:
- Time out after the provider already captured funds.
- Be retried by a worker.
- Produce independent side effects.

You need **provider idempotency keys, an operation ledger, an outbox, and reconciliation**. DB quorums do not cover external side effects.

## 23. Java 21: Illustrative Quorum and Reachability Calculation

Pure Java example computing majority and reachable voters. This **is not a Raft implementation**, does not prove valid leadership, and must never replace a real consensus protocol.

~~~~java
import java.util.Objects;
import java.util.Set;

public record VotingConfiguration(Set<String> voters) {
    public VotingConfiguration {
        Objects.requireNonNull(voters, "voters");
        voters = Set.copyOf(voters);
        if (voters.isEmpty()) {
            throw new IllegalArgumentException(
                    "voting configuration must not be empty");
        }
    }

    public int majority() {
        return voters.size() / 2 + 1;
    }

    public boolean hasReachableMajority(
            Set<String> reachableVoterIds
    ) {
        Objects.requireNonNull(reachableVoterIds);
        long count = reachableVoterIds.stream()
                .filter(voters::contains)
                .count();
        return count >= majority();
    }
}
~~~~

Example usage:

~~~~java
VotingConfiguration config = new VotingConfiguration(
        Set.of("A", "B", "C", "D", "E")
);

boolean groupABC = config.hasReachableMajority(
        Set.of("A", "B", "C")
); // true: 3/5

boolean groupDE = config.hasReachableMajority(
        Set.of("D", "E")
); // false: 2/5

int quorum = config.majority(); // 3
~~~~

**Important limitations:**
- Reachability is a transient observation that can change between check and commit.
- Nodes answering pings do not necessarily accept the current term/ballot/log.
- Membership may be mid-reconfiguration.
- A node's disk may be full, preventing durable voter writes.
- A replying node may not be a valid voter.
- This does not verify commit index, leader completeness, or fencing.
- This does not ensure API-level write authorization.

The code merely avoids majority arithmetic bugs and counting non-voters; **never use this boolean to authorize writes bypassing the consensus engine**.

### 23.1. COMMITTED, REJECTED, and UNKNOWN States at the Service Layer

~~~~java
public enum CommitOutcome {
    COMMITTED,
    REJECTED,
    UNKNOWN
}

public record CommitResult(
        String operationId,
        CommitOutcome outcome,
        String resourceId,
        String message
) {}
~~~~

Business repository:

~~~~java
public interface ReservationRepository {
    CommitResult reserveIdempotently(
            String tenantId,
            String sku,
            long quantity,
            String operationId
    );

    CommitResult getOperationStatus(
            String tenantId,
            String operationId
    );
}
~~~~

When lacking quorum, an API can return:
- **REJECTED** if the server has terminal proof the request was not accepted and cannot commit.
- **UNKNOWN** if the request could have reached the backend and the outcome is unclear.
- **PENDING** if the application has a separate contract for accepting local intents.
- **COMMITTED** only when documented confirmation conditions are met.

### 23.2. Safer Ordering Pseudocode

~~~~text
POST /reserve {operationId, sku, quantity}

if quantity <= 0:
    return invalid_request

try:
    result = authoritativeStore.reserveAtomically(
        operationId,
        sku,
        quantity
    )

    if committed:
        return CONFIRMED(result.reservationId)

    if known business failure:
        return REJECTED(result.reason)

catch NoQuorumBeforeOperationAccepted:
    return TEMPORARILY_UNAVAILABLE

catch UnknownWriteOutcome:
    return UNKNOWN(operationId)

# UNKNOWN handler:
#   retry/query with same operationId under durable idempotency guard
#   do not create a new booking identity
~~~~

This pseudocode does not claim any SDK uses these exact exception names. In practice, you must **classify errors from the specific API/driver**, since a generic network timeout typically maps to `UNKNOWN`.

## 24. Computing Quorum Availability Under Simple Probabilistic Assumptions

To see how node counts relate to quorum survival, assume:
- Each voter operates independently with probability `p`.
- The network always connects surviving voters.
- No common-mode failures, routing/election stalls, or disk issues occur.
- We measure only live voter counts, not full SLOs.

With N=3, Q=2, probability of at least two live voters:

\[
P_{\ge2}=\binom32p^2(1-p)+p^3
\]

If `p=0.99`:

\[
P_{\ge2}=3(0{,}99)^2(0{,}01)+(0{,}99)^3
=0{,}999702
\]

That is roughly **99.9702%** in the idealized model.

### 24.1. Why Is This Calculation Not a Real Uptime SLO?

Production systems encounter:
- Shared power/network zones.
- Network partitions with all three nodes alive.
- Leader election durations.
- Disk stalls/compaction.
- Routing failures.
- Correlated software bugs.
- Cross-shard dependencies.
- Non-data-bearing quorum witnesses.

Independent probability formulas **never replace fault models and chaos testing**.

### 24.2. With N=5

Probability of keeping a majority under independent node failures only:

\[
P_{\ge3}=
\sum_{k=3}^{5}\binom5k p^k(1-p)^{5-k}
\]

Yet if all 5 voters reside in one region, region-outage probability dominates real availability. Adding nodes inside the same failure domain **does not fix common-mode risk**.

## 25. Estimating Quorum Write Latency

Suppose a leader sees:
- Local log append/fsync: 4 ms.
- Follower F1 responds in 6 ms.
- Follower F2 responds in 45 ms.
- Follower F3 responds in 80 ms.
- Follower F4 responds in 120 ms.

With N=5, Q=3, counting the leader as one voter satisfied locally and needing **two followers**:
- The fastest followers are F1 and F2.
- In a simple parallel model, quorum arrives when the second follower responds: around 45 ms, plus processing/commit/response overhead.

**You do not always wait 120 ms for the slowest follower.**

### 25.1. Quorum Latency Is an Order Statistic

Quorum completion typically depends on the **k-th fastest required member** after local/leader work—not necessarily the mean latency of all followers.

If F1 fails, the leader needs F2+F3 → around 80 ms in this example. If F1 and F2 both fail, it needs F3+F4 → around 120 ms if both still respond.

This is an approximation; real protocols also involve extra round trips, log commit rules, batching, disk syncs, and quorum reconfiguration.

### 25.2. Quorum Exists Yet p99 Misses SLO

A 5-node cluster has 3 voters left:
- Protocol safety and progress hold.
- If the third voter sits in a remote region 200 ms away, write p99 can exceed a 100 ms SLO.
- If request queues back up, client timeouts can occur even while logs eventually commit.

Measure **availability within deadline and latency by quorum topology**, not simply "quorum present = GREEN."

## 26. Progress Conditions Across Failure States

| State | Majority present? | Can commit strong writes? | What to inspect |
| --- | --- | --- | --- |
| 3/3 voters healthy | Yes | Possible | Leader/term/log/disk |
| 2/3 voters reachable | Yes | Possible | Election/failover |
| 1/3 voter isolated | No | Not under majority contract | Weak reads/intents only if allowed |
| 5 nodes split 3–2 | Group of 3 has it | Group of 3 can | Minority never confirms |
| 5 nodes split 2–2–1 | Neither group has it | Not under majority | Wait/heal/recovery |
| 5 nodes, 3 pingable but disk full | Mathematically 3 | Uncertain | Durable ACK cannot complete |
| 5 nodes, 3 connected but election split | Reachable | Possibly not yet | Leader stabilization |
| Joint reconfiguration missing old quorum | Transition blocked | Can stall | Old/new quorum rules |
| Leader lost quorum yet answers clients | No commit quorum | Must not confirm | Fencing/redirects |
| One shard lacks quorum, others healthy | Per shard | Some shards can | Transaction fan-out |
| Data source healthy, payment down | DB yes | Business workflow incomplete | External dependency |
| Quorum ACKed, client ACK lost | Committed yet client UNKNOWN | Possible | Idempotency/reconciliation |

### 26.1. Losing Quorum Does Not Always Mean Data Loss

When too few voters remain:
- New commits may halt.
- Previously committed log entries can still reside durably on corresponding nodes.
- Weak reads or backups may still work.
- Once nodes return, the cluster can restore quorum and resume.

**Do not confuse an availability outage with data loss.** Verify durability and log state before concluding data was lost.

### 26.2. Having Quorum Does Not Always Mean "Zero Data Loss"

If writes used a weak policy or placement concentrated voters in one failure domain with shared risks, a disaster outside the fault model can still destroy copies previously thought safe.

**Commit conditions and failure-survival guarantees must be defined strictly per protocol/storage contract.**

## 27. Choosing a Multi-Region Topology

Scenario:
- Three regions: VN, EU, US.
- Orders must never confirm duplicates and must survive a single-node failure for ACKed writes.
- Users need acceptable checkout p99.
- Region loss is a major business risk.

Comparing options:

| Illustrative topology | Advantages | Limitations to evaluate |
| --- | --- | --- |
| 3 voters in VN, async DR to EU/US | Fast local quorum | Losing VN can lose quorum / remote RPO |
| 1 voter per region, N=3 | Can retain 2/3 on single region loss | Cross-region RTT on commit path |
| 5 voters placed 2-2-1 | Can retain 3/5 on any single region loss if other two connect | Quorum latency/egress/elections |
| 3 voters in VN + 2 remote witnesses | Election topology can help depending on engine | Witnesses do not guarantee data durability |
| Single authority in VN + escrow rights elsewhere | Some local operations stay fast within quota | Authority transfer/recovery complexity |
| Active-write per region with reconciliation | Accepts local writes | Does not protect hard uniqueness/quotas; needs conflict policy |

No option is best without specifying:
- RPO for node/zone/region loss.
- RTO during leader failover.
- Write p99 from each region.
- Which data may be stale.
- Which invariants must be strong.
- Data residency rules.
- Network/cross-region replication costs.

### 27.1. Avoid a Single Global Consensus Group for Every Event If Unneeded

If hundreds of thousands of tenants emit independent events:
- Partition into multiple consensus groups or per-owner shards.
- Only operations sharing an invariant need the same arbiter.
- Read models/analytics can remain eventual.
- Evaluate any global metadata/ID service separately for hotspots and blast radius.

Funneling every system event through one consensus group creates unnecessary leader hotspots and cross-region RTTs.

## 28. Observing Progress Conditions in Production

Minimum dashboards should separate:

| Group | Metric | Interpretation |
| --- | --- | --- |
| Membership | Config version, voting member count, learners | Which set defines quorum? |
| Reachability | Per-peer connection/RTT/packet loss | Who can talk to whom? |
| Leader | Leader term, election rate, leader changes | Is leadership stable? |
| Voting | Granted/rejected votes, split elections | Can a valid leader be elected? |
| Commit | Commit index lag, uncommitted entry age | Are log entries advancing? |
| Apply | Applied index vs. commit index | Is the state machine keeping up? |
| Durable log | WAL append/fsync latency, disk errors | Do replica ACKs meet durability? |
| Quorum health | Available voting majority per group | Which shards lack quorum? |
| Client | Strong write success/timeouts/UNKNOWN | What outcomes do users see? |
| Read | Linearizable read barrier latency, stale read rate | Do read paths meet their mode? |
| Replication | Per-replica received/applied lag | Which replicas lag behind? |
| Topology | Per-zone/per-region voter placement | Is there common-mode risk? |
| Reconfiguration | Joint phase age, new learner catch-up | Is a membership change stuck? |
| Recovery | Election duration, log replay, RTO | How far along is failover recovery? |
| Business | Oversells/duplicate orders/negative balances | Is application safety holding? |

### 28.1. Measuring Only "Healthy Nodes" Is Insufficient

A metric showing `healthyNodes=3` does not prove:
- All three are voters in the same group.
- All three lie in one connected component.
- A leader has been elected.
- Logs are sufficiently up-to-date.
- Disks are durable.
- Strong read paths are valid.

Build dashboards **per consensus group/shard**, showing leader terms, commit progress, and request outcomes.

### 28.2. Heartbeats Alone Do Not Prove Liveness

Heartbeats may show a node responds while:
- It fails to persist logs.
- It is stuck in an old term.
- Its replica apply backlog is huge.
- Its quorum membership differs.
- The client API path to the leader is broken even while node-to-node links are up.

Use safe synthetic write/read probes to measure **commit-to-ACK** and **ACK-to-read-visible**, not just pings.

### 28.3. Avoid Unbounded Metric Cardinality

With millions of keys/shards/tenants, putting every ID into metric labels overloads monitoring. Use:
- Per-group aggregates or cell-level metrics.
- Top-N hot groups.
- Sampled traces/logs carrying `operationId`.
- On-demand per-tenant/per-shard drilldowns.
- Retention policies protecting sensitive data.

## 29. Testing Consensus: Safety and Liveness Need Two Sets of Criteria

A test checking only for HTTP 200 **does not prove** consensus safety. A test checking only for zero duplicates **does not prove** progress continues while a majority remains.

### 29.1. Testing Safety

Record histories containing:
- `operationId`.
- Values, log indices, and terms when exposed.
- Invocation and response timestamps.
- Read/write mode paths.
- Committed/rejected/timeout/unknown outcomes.
- Client/session identity.
- Final state after recovery.

Invariants:
- No two distinct entries are considered committed at the same index in a valid log history.
- Committed entries are never overwritten by conflicting entries under a valid new leader per contract.
- No two bookings hold the same slot.
- No double debit for the same `operationId`.
- Strong reads never return state violating promised linearizable history.

### 29.2. Testing Liveness/Progress

In scenarios with enough voters and a network that stabilizes after a point:
- Can a leader be elected?
- Does `commitIndex` keep advancing?
- Do requests complete within target deadlines?
- How long do elections/recovery take?
- Do backlogs/replays stabilize?
- Does one hot shard stall unrelated shards?

**A test making no progress during a 2–2–1 split on N=5 can be the right behavior**, not a safety failure.

### 29.3. Network Test Matrix

| Scenario | How to induce in test environment | Expected outcome |
| --- | --- | --- |
| 3/3 healthy | No fault | Strong writes commit and read accurately |
| 2–1 partition, N=3 | Block peer traffic between 2-group and 1-node | Majority progresses; minority cannot commit |
| 3–2 partition, N=5 | Separate two live groups | Only the majority group commits |
| 2–2–1 partition, N=5 | Split into three groups | No group achieves majority commits |
| Old leader in minority | Partition around leader | Never confirms new writes against quorum |
| Repeated elections | Inject delay/jitter/packet loss | Safety holds; measure stabilization time |
| Stale-log candidate | Have lagging replica run for election | Never elected against up-to-date rule |
| Lost commit ACK | Drop response after majority commit | Client sees UNKNOWN; retry with same ID causes no double effect |
| Follower durability lag | Slow fsync on one voter | Measure write p99 and ACK conditions |
| Read from old leader | Partition and attempt strong read | Never returns stale under linearizable label |
| Voter down then learner joins | Recovery/catch-up | Membership and committed history intact |
| Reconfiguration mid-fault | Network fault during joint transition | Never lets two configs commit conflicts |
| Snapshot restore | Restart from older state | Replay preserves committed history |
| Cross-region quorum | Lose one region | Verify reachability/placement behavior |
| External stale writer | GC-pause old leader then call external storage | Fencing rejects it |
| Cross-shard transaction | One shard lacks quorum | No business partial commit outside contract |

### 29.4. Never Mark Timeouts as Failed Writes in History Checkers

If a request times out, it may:
- Have never happened.
- Have already happened.
- Still be in-flight when the client stopped waiting.

In linearizability checks, incomplete/unknown operations must be modeled properly by the history checker—never mark them as rolled back just to get a green test report.

### 29.5. Never Break Production Quorums Arbitrarily

Fault injection (network filters, process kills, disk faults) must run only in authorized environments with safety plans. Simulate both **client-to-node and node-to-node paths**, not just disconnecting a test runner from an API endpoint.

## 30. Benchmarking Throughput and Latency Across Quorum Placements

A hypothetical experiment spec:

~~~~yaml
experiment: consensus-quorum-progress
topology:
  votingMembers: 5
  placements:
    - all_local
    - two_two_one_across_regions
  replicationGroups: 32
workload:
  writesPerSecond: 10000
  readsPerSecond: 30000
  keyDistribution: zipfian
  operations:
    - point_read
    - conditional_reserve
    - idempotent_order_create
    - linearizable_read
    - follower_eventual_read
faults:
  - healthy
  - one_voter_crash
  - three_two_network_partition
  - two_two_one_partition
  - leader_gc_pause
  - slow_log_fsync
  - lost_commit_ack
  - membership_change
  - region_failure
measure:
  - leader_term_and_elections
  - quorum_reachability_by_group
  - commit_index_progress
  - write_ack_p50_p95_p99
  - client_unknown_outcome_rate
  - read_barrier_p99
  - follower_apply_lag
  - operation_id_duplicates
  - invariant_violations
  - recovery_duration
~~~~

This is an **illustrative spec**, not a runnable config for any specific NoSQL product.

### 30.1. Report Results Per Request Type

| Hypothetical state | Quorum | Strong write p99 | Follower read | Reasonable conclusion |
| --- | --- | --- | --- | --- |
| 5/5 connected | Yes | 45 ms | May be stale per mode | Healthy baseline |
| 3/5 connected | Yes | 95 ms | May be stale | Progress continues, worse p99 |
| 2/5 isolated | No | Timeout/reject | May return old local version if allowed | Safety preserved, availability reduced |
| 2–2–1 | No group has it | No commits | Read per contract | Never force minority commits |
| Leader failover | Majority present | Temporary spike | Routing-dependent | Needs election/replay |
| Lost ACK after commit | Committed | Client sees timeout | Strong read can verify | Needs idempotency |
| Slow voter on quorum path | Possible | Sharp spike | May still serve | Durability/network bottleneck |

**These p99 numbers are hypothetical**, not empirical measurements. Always report separately:
- Offered vs. achieved QPS.
- Success rate vs. timeout rate.
- Percentiles including failed/timed-out requests per SLO methodology.
- Commit index and leadership stability.
- Safety/correctness invariants.
- p99 by region and group.

### 30.2. A Quorum May Exist Yet Miss Business Deadlines

If the service deadline is 150 ms while consensus write p99 = 300 ms:
- The database may still commit requests after clients have timed out.
- `UNKNOWN` rates climb.
- Retries add load.
- User checkout completion drops.

Never explain this away as "the cluster had quorum." **Meeting progress conditions ≠ meeting per-operation latency SLOs.**

## 31. Runbook When a Database Reports "No Quorum" or Election Churn

### Step 1 — Identify Affected Consensus Groups

- Which group/shard?
- Who is in the active voting configuration?
- Are there learners/witnesses?
- Out of how many valid voters is majority Q computed?
- Is a configuration transition in progress?

### Step 2 — Check Real Reachability

- Are nodes alive or crashed?
- Which voters can connect to which?
- Any network partition, packet loss, or asymmetric link?
- Which leader/authority are clients routing to?
- Does a connected component hold at least Q voters?

### Step 3 — Inspect Term/Log and Durability

- What is the leader term / current leader?
- Are elections failing repeatedly?
- Do candidates have up-to-date logs?
- Are `commitIndex` and `appliedIndex` advancing?
- Are WAL/fsync/disk/errors stalled?
- Are uncommitted entries or snapshots replaying?

### Step 4 — Protect Business Safety

- Never force minority commits.
- Never report orders `CONFIRMED` without proof.
- Preserve `operationId` across retries.
- Treat post-send write timeouts as `UNKNOWN` until verified.
- Block stale leaders/workers via fencing at external storage.
- Never use eventual search/caches as the authority to sell inventory or debit funds.

### Step 5 — Recover Per Engine Runbook

- Fix the network/disk/placement problem causing missing quorum.
- Restore voters or nodes per configuration.
- Wait for safe log catch-up and leader election.
- Never hand-edit membership metadata outside official procedures.
- If emergency recovery outside the fault model is required, explicitly weigh the risk of losing ACKed writes and correctness before proceeding.
- Throttle retry storms and background repair traffic.

### Step 6 — Verify

- Quorum and leadership are stable.
- `commitIndex` advances on required groups.
- Strong writes/reads honor the contract.
- `UNKNOWN` operations are reconciled.
- Zero duplicate orders/slots.
- Replica/apply backlogs drop.
- p99, error budgets, and RTO meet targets.
- Write a postmortem covering placement, capacity, monitoring, and fault tests.

## 32. Common Confusions

1. **"Quorum means half the nodes."** Majority is strictly more than half, \(Q=\lfloor N/2\rfloor+1\).
2. **"With N=4, 2 nodes are enough to write."** Not for majority: 3/4 are required.
3. **"With N=5 and 3 live nodes, writes definitely succeed."** The three must communicate and meet election/log/durability conditions.
4. **"A node answering ping is a valid voter."** Not if it is a learner/non-voter or has mismatched term/config.
5. **"Two large quorums from different configurations always intersect."** Not without a reconfiguration protocol.
6. **"Intersection alone makes consensus."** You also need ballot/term, acceptance, commit, and persistence rules.
7. **"R+W>N means every query is linearizable."** Insufficient without the full read/write protocol.
8. **"Cassandra QUORUM is the same protocol as Raft majority commit."** Not by default.
9. **"Replication factor 3 means three voting nodes."** Topology and roles can differ.
10. **"Witnesses increase data copies."** Witnesses may not store full data.
11. **"Losing quorum means data loss."** It may only halt new commits.
12. **"Having quorum means RPO=0 against every disaster."** Durability and failure domains are separate.
13. **"A minority holding the old leader can still commit."** Not when protocol conditions fail.
14. **"Leader flag is true so write authority is valid."** It may be stale; fencing/terms are needed.
15. **"With a majority, a leader is elected immediately."** Network timing, split votes, and log up-to-dateness can delay it.
16. **"Heartbeats prove logs are durable."** They only signal reachability, not WAL fsync.
17. **"An entry received by a follower is committed."** Received/appended differs from committed.
18. **"Once committed, every follower query sees it immediately."** Apply lag and read modes differ.
19. **"Reads from a former leader node are always linearizable."** Leadership verification / read barriers are required.
20. **"Timeout means rollback."** Commit may have completed with a lost ACK.
21. **"Retrying +1 with a new ID is safe thanks to consensus."** Increments are not idempotent.
22. **"DB quorums cover the payment provider too."** External side effects lie outside DB scope.
23. **"Adding followers always raises write throughput."** It can raise replication overhead/RTT.
24. **"Adding an odd or even node raises fault tolerance by one."** N=3 and N=4 both tolerate 1 voter failure under majority.
25. **"A 2–2–1 split definitely has quorum because all five nodes are alive."** Not unless 3 can communicate together.
26. **"Quorum availability = HTTP availability."** Deadlines, routing, and app dependencies differ.
27. **"To get AP, just lower Q to 1 during a partition."** That can break safety and history.
28. **"Membership change is just editing a config file."** Safe reconfiguration protocols are required.
29. **"Leader lease TTL alone stops stale writers."** Clock assumptions, epochs, and fencing are needed.
30. **"Three-way replication means backups are unnecessary."** Replicas propagate logical errors too.
31. **"Every shard shares the same quorum health."** Shard 12 can be down while shard 13 is healthy.
32. **"Testing one node crash is enough."** You must test partitions, lost ACKs, stale leaders, and asymmetric links.
33. **"Making no progress during a partition is an algorithm bug."** It can be the right safety behavior.
34. **"A 200 read in the minority proves it is strong."** It can be a stale local read.
35. **"Quorum latency equals the slowest node's RTT."** It usually depends on the required quorum subset, not necessarily every node.
36. **"To always make progress, drop some safety checks."** That invites conflicting commits and broken invariants.

## 33. Scenario Exercise: Three-Region NoSQL Orders

A booking platform using Java 21 and NoSQL assumes:
- Five **voting members** A, B, C, D, E.
- Majority quorum = 3.
- Placement: A, B in VN; C, D in EU; E in US.
- Each data shard has a consensus group managed by an appropriate mechanism.
- Checkout must never double-book a slot, and retries with the same `operationId` must not create two reservations.
- Search and dashboards may use eventual read models.
- Checkout p99 SLA is under 250 ms.
- Clients retry on timeout, and gateways also have retry policies.
- Region loss, network splits, and membership changes can occur.

### Part A — Computing Quorums and Failure Tolerance

1. Compute majority for N=3, 4, 5, and 7.
2. Compute maximum tolerated voter failures in the simple model.
3. If N=5 splits into `{A,B,C}` and `{D,E}`, which group can commit?
4. If it splits into `{A,B}`, `{C,D}`, and `{E}`, does any group have quorum?
5. Why is all five nodes being **alive** insufficient to conclude progress?

**Hint:** N=5 needs 3 voters; the group of 3 can progress if protocol/progress conditions hold; 2–2–1 cannot.

### Part B — Old Leader Stuck in Minority

A is leader in term 14. The network splits into A+B and C+D+E. The group of three elects C in term 15.

1. Can A keep accepting TCP requests?
2. Can A commit new log entries when it only sees B?
3. What does C need beyond "having three nodes" to be validly elected?
4. If A sent a side effect to external payments while paused, what fencing/`operationId` is needed?
5. What status should clients in VN receive after timing out?

### Part C — Quorum Intersection

Given:
- Q1=`{A,B,C}`
- Q2=`{C,D,E}`

1. Find the intersection `Q1∩Q2`.
2. Why is intersection necessary?
3. If Q3=`{A,B}` and Q4=`{D,E}`, why cannot both commit independently in N=5?
4. If a new config drops A, B, C and keeps only D, E, F, do old/new majorities automatically intersect?
5. Explain the role of reconfiguration/joint consensus.

### Part D — Read After Write

The leader in EU majority-commits Order O-901. A client reads a follower in VN that has not yet applied the entry.

- When is returning the old version valid?
- When does returning the old version violate the contract?
- How do ReadIndex/leader validation or session `minVersion` help?
- Does search not showing the order prove the write did not commit?

### Part E — Lost ACK

Operation OP-101 already majority-committed, yet the API client lost the response and retried.

- Why can retrying reserve as OP-102 deduct stock twice?
- How should the ledger and uniqueness guard be designed?
- Why is an eventual GET not seeing OP-101 insufficient to conclude rollback?
- If the request is still in-flight, does a strong GET saying "not found yet" prove the operation will not commit later?
- How should `COMMITTED`/`REJECTED`/`UNKNOWN` states be handled?

### Part F — Voter Placement

Compare:
1. N=5 placed 3 VN, 1 EU, 1 US.
2. N=5 placed 2 VN, 2 EU, 1 US.

If the entire VN region fails, which layout retains at least 3 voters in the remaining regions? Explain why **having enough voters remaining** is still insufficient if EU–US cannot communicate.

### Part G — Transitional Configuration

The cluster wants to replace A with F:
- What is F's role as a learner?
- When can it be promoted?
- Why should you not swap multiple voters at once outside the protocol?
- If old and new quorums cannot both form during transition, what should the system do?
- Why must you never force majority down to 1 just to keep writing?

### Part H — Latency Estimation

With leader local append 4 ms and follower ACK times of 6, 45, 80, and 120 ms:
- With N=5, the leader is satisfied locally and needs two followers.
- Roughly when does the second follower ACK arrive?
- If the fastest follower fails, how does the threshold shift?
- Can you promise p99 under 50 ms if remote quorum RTT spikes abnormally?
- Why is average RTT insufficient to predict p99?

### Part I — Product Comparison

Build a table covering:
- MongoDB majority write concern and read preference.
- Cassandra normal `QUORUM` and LWT.
- Redis `WAIT` and replica ACK semantics.
- DynamoDB strongly consistent item reads / conditional writes.
- HBase WAL/replication.

For each product, answer: **"From this API's quorum, can you infer a cluster-wide Raft-style majority consensus commit?"** Explain why you cannot generalize across protocols.

### Part J — Fault Injection

Design a test plan covering:
1. 5/5 healthy.
2. 3–2 partition.
3. 2–2–1 partition.
4. Old leader in minority.
5. Candidate with stale log requesting votes.
6. One voter with very slow disk fsync.
7. Commit succeeds but client ACK is lost.
8. Network heals after 30 seconds.
9. Changing voting membership while a follower lags.
10. Cross-shard transaction where one shard lacks quorum.
11. Stale leader writing to external storage.
12. Search index lagging by 15 seconds.

Each test must include:
- Fault model.
- Quorum/term/commit state.
- Expected safety invariant.
- Expected progress or intentional unavailability.
- p99/error/UNKNOWN/recovery metrics.
- Clear pass/fail criteria, never using HTTP 200 as the sole metric.

### Solution Guide

A sound design calculates majorities over the **active voting configuration**, preserves quorum intersection across elections/commits and reconfigurations, declares **committed** only when the protocol truly meets its rule, blocks stale leaders via terms/fencing, and uses `operationId` to resolve `UNKNOWN` timeouts. Placement must protect real failure domains, and latency must be measured across real quorums and request paths. Search/cache paths may be eventual, while booking/payment paths require strong atomic/conditional authority. A system can **halt progress when lacking quorum** while preserving safety; the right response is diagnosing the outage and restoring quorum safely rather than arbitrarily shrinking the majority.

## 34. Consensus and Write Authority Design Checklist

Before finalizing a consensus design for NoSQL, answer:

1. **Which object/log/metadata does the consensus group protect?**
2. **How many voting members exist in the current configuration?**
3. **Is the quorum formula majority or a protocol-specific quorum family?**
4. **Which members are learners, witnesses, observers, or data-bearing replicas?**
5. **Do critical quorums intersect within the same configuration?**
6. **How does reconfiguration preserve old/new quorum intersection?**
7. **How does leader election verify terms and log up-to-dateness?**
8. **When the old leader is isolated, what prevents it from committing?**
9. **When side effects leave the group, is there a fencing token?**
10. **Does ACK mean appended, durable, accepted, committed, or applied?**
11. **Can live voters actually reach each other across a quorum?**
12. **If a node/zone/region fails, which group still holds quorum?**
13. **Is there any common-mode failure across a majority of voters?**
14. **When quorum is lost, what errors does the API return and which contracts remain available?**
15. **How do strong reads verify leadership/commit state?**
16. **Are follower/secondary reads allowed to be stale?**
17. **If a client loses an ACK, are `operationId` and reconciliation in place?**
18. **How many shards/consensus groups does a business transaction touch?**
19. **Is there rollback/compensation if external payments fail?**
20. **Do leader election and commit p99 meet peak-hour deadlines?**
21. **Are voter fsync, log apply, and replication backlogs monitored?**
22. **Does adding a new voter follow a learner/catch-up plan?**
23. **Do backups/restores protect against logical errors outside replication?**
24. **Has fault injection tested 3–2, 2–2–1, and old-leader isolation?**
25. **Is there a history checker validating write/read histories and invariants?**
26. **Do you distinguish missing quorum, overloaded quorum, and `UNKNOWN` commits?**
27. **Do you know which fault model acknowledged writes survive across failover?**
28. **Is there a routing strategy to send clients to the quorum side without breaking write authority?**
29. **Is monitoring per shard/group rather than merely "node healthy"?**
30. **Is there an emergency recovery runbook avoiding forced minority writes?**

**Conclusion:** **Consensus quorums are not protocol-independent counts of healthy nodes.** Majorities and quorum intersection provide the structural basis for protecting decided outcomes, yet safety also depends on **terms/ballots, log rules, durability, elections, and configuration transitions**. Progress can continue when **enough valid voters can communicate, an eligible leader/proposer exists, and protocol plus storage advance under required network stability assumptions**; if even one condition fails, the system may have to wait or reject strong writes to avoid corrupting history. When building distributed NoSQL systems, separate **consensus quorums** from **replica read/write quorums**, scope **write authority by epoch**, plan **voter placement by failure domains**, and handle **timeouts/`UNKNOWN` with idempotency**. Evaluate with **quorum reachability, commit index, election stability, read correctness, p99, and business invariants**—never merely by counting pingable nodes.
