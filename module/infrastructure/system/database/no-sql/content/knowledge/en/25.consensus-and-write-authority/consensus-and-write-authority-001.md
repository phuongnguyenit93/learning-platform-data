# The Problem of Agreeing on State Under Failures or Partitions

A NoSQL system has three replicas of the same data group. Under normal conditions, a client writes `Order O-100 = CONFIRMED`, the replicas receive the update, and they return consistent results. Then the network splits into two sides: one machine can no longer communicate with the other two. Processes on both sides are still running; some clients continue sending requests to the isolated side. **Who has the authority to accept the next write command? When the network reconnects, which replica represents the true history?**

This is **the problem of agreeing on state under failures or partitions** in the *Consensus and Write Authority* chapter. The problem is not merely "replicating data fast enough"; it involves multiple nodes having to **agree on a single decision**, even though they may encounter crashes, network delays, dropped messages, timeouts, failovers, or membership changes.

If two nodes both claim to be the authoritative write source, the following can happen:

~~~text
Node A receives: Order O-100 -> CONFIRMED.
Node B receives: Order O-100 -> CANCELED.

Clients on both sides receive SUCCESS.

Network recovers:
    Two histories coexist.
    Picking one copy by timestamp may negate
    what was already promised to the client on the other side.
~~~

For data such as catalogs, comments, or telemetry, we may tolerate some temporarily divergent states and reconcile them later. For **lock ownership, balances, inventory, quotas, configuration versions, or transaction command ordering**, two sources making decisions concurrently can break business invariants.

**Distributed consensus** protocols address this need for agreement within a defined scope and failure model. They help a group of replicas agree on decisions or command ordering, rather than each node deciding arbitrarily based on local state. However, consensus does not guarantee every request succeeds during a network partition, does not replace business transactions, and does not automatically ensure an external payment executes only once.

> **Lesson scope:** Focuses on consensus and write authority mechanisms applied to distributed NoSQL systems. Models such as Raft, Paxos, consensus KV, leader–follower, leaderless, and multi-region are used to explain principles. A specific product name does not by itself define the scope of atomicity/isolation/durability or the election mechanism of every version. In production design, you must verify configuration, APIs, topology, and failure models against official documentation.

## 1. Agreeing on State: What Are We Agreeing On?

There are several kinds of "agreement":

| Goal | Example | What does it require? |
|---|---|---|
| **Agreeing on a key's value** | Config `featureEnabled=true` | No responses contradicting the read/write contract |
| **Agreeing on write authority** | Who is the leader of partition P? | Only one valid authority may commit strong writes |
| **Agreeing on command order** | `Reserve`, then `Cancel` | Replicas apply the same logical order |
| **Agreeing on commit decision** | Multi-participant transaction | No participant commits when another considers it aborted |
| **Agreeing on membership** | Removing a failed node, adding a new node | Old/new quorums transition safely |
| **Data convergence** | Replicas receive updates asynchronously | Eventually reach a consistent state per merge rules |

The last two rows are not synonymous. **Eventual convergence** can make replicas identical later on, but does not necessarily protect a prior decision already confirmed to a client. **Consensus** emphasizes the consistency of decisions/history within a failure model; when coordination is impossible, some requests must wait or fail.

### 1.1. Example of Control-Plane Configuration

A scheduling service has `activeLeaderForRoom = booking-node-A`. If the network splits and the other side switches independently to `booking-node-B`, two workers could confirm two bookings for the same room/time slot.

Having both simply read a "current leader" cache and agree with themselves is not enough. Write authority must be bound to a protocol or authoritative source that neither side can independently bypass.

### 1.2. A Correct Data Replica Does Not Necessarily Have Write Authority

A follower may already contain the entire committed log, yet it is not allowed to commit a new command on its own without leader/quorum authority. **Data freshness**, **role**, and **write authority** are distinct properties.

### 1.3. A Node with Leader Authority Does Not Guarantee Every Command Is Durable

Leader authority allows coordinating write commands according to the protocol; when a command is acknowledged depends on **commit condition, replication, and durability**. A new command sitting only in the leader's buffer does not mean it has been accepted by the entire group.

## 2. Why Are Distributed Failures Harder Than Single-Machine Failures?

In a single-machine program, if a thread stops responding, the application can inspect local state. In a distributed network, when node B does not answer, node A usually **cannot know the exact cause**:

- B has crashed.
- B is alive, but the A–B network is partitioned.
- B is paused due to GC or an I/O stall.
- Packets to B were dropped or severely delayed.
- The response from B was lost even though B already finished processing.
- DNS, a proxy, a connection pool, or a load balancer is failing.

### 2.1. A Timeout Is Suspicion, Not Proof of Death

~~~text
T0: A sends a heartbeat to B.
T1: No response within 2 seconds.
T2: A marks B "suspected down".
T3: B is still running, just partitioned.
~~~

If A and B rely on local timeouts to declare themselves leader, both could hold write authority simultaneously. Therefore, a **failure detector** only triggers elections or recovery; it does not replace the safety conditions of the protocol.

### 2.2. Partial Failure

A multi-node system can experience **partial failure**: nodes A/B continue serving while node C fails; the network from A to B works while B to C is flaky. This differs from a total outage where the entire machine stops.

### 2.3. A Network Partition Does Not Require Any Node to Die

~~~mermaid
flowchart LR
    subgraph LEFT["Network Side 1"]
      A["Replica A"]
      B["Replica B"]
    end
    subgraph RIGHT["Network Side 2"]
      C["Replica C"]
    end
    A <--> B
    A -. "lost communication" .- C
    B -. "lost communication" .- C
~~~

Node C can still reply to clients near it, yet it cannot know for sure whether A/B have accepted new writes. The question "can writes continue?" must be answered according to **write authority and the consistency contract**, not merely whether a process is still alive.

### 2.4. System Clocks Are Not Absolutely Reliable

Clock skew, NTP steps, long pauses, or measuring time on two different machines can render a homegrown lease unsafe. Time-based lease protocols require explicit assumptions about clocks and fencing enforcement.

## 3. Two Foundational Goals: Safety and Liveness

**Safety:** Prohibited bad states never occur. For example, two commands recorded as committed never produce two conflicting histories for the same replicated state machine.

**Liveness:** The system can make progress and complete decisions when the necessary conditions eventually hold. For example, once a quorum can exchange messages stably for long enough, the cluster can elect a new leader and commit new commands.

| Property | Question | Example |
|---|---|---|
| Safety | Can something wrong happen? | Can two leaders commit two conflicting values? |
| Liveness | Can the system keep making progress? | After one node fails, is there still a quorum to write? |
| Availability | Where/when can requests complete? | Can a minority serve a strong write? |
| Durability | Do acknowledged decisions survive failures? | Does a committed write survive an election? |

### 3.1. Prioritizing Safety Can Reduce Availability

In a consensus group of three voting replicas, if only one node can reach itself, that node normally **lacks a quorum to commit strong writes**. Rejecting writes at that moment preserves safety; it is not necessarily a bug.

### 3.2. Prioritizing Availability May Require Weaker Guarantees

A system might still return stale local data or accept a **PENDING intent** during a partition. However, it must not return `RESERVED` as if the write were committed if the authoritative source has not confirmed it.

### 3.3. Infinite Retries Cannot Solve It

If no quorum exists, sending `COMMIT` every 10 ms does not create extra valid votes. A retry storm also increases load and prolongs recovery. Backoff, timeout budgets, and accurate public status reporting are required.

## 4. How Does CAP Put the Problem in Context?

In the classic formulation of CAP:

- **C (Consistency)** relates to single-copy/linearizable behavior of the operations under consideration.
- **A (Availability)** requires every non-failing node to return a valid response for requests in the model.
- **P (Partition tolerance)** considers the network's ability to split or indefinitely delay/drop messages.

When the network partitions, it is impossible to both allow **all sides to independently complete conflicting operations** and maintain a single linearizable history. The system must restrict the availability of strong operations or relax consistency/introduce reconciliation.

### 4.1. CAP Is Not "Pick Two Boxes and Be Done"

A cluster can behave as follows:

~~~text
Majority side:
    strong write -> accepted and committed
    strong read  -> available

Minority side:
    strong write -> unavailable
    stale read   -> may be available if API supports it
~~~

The **same system** can offer different modes per API and failure state. Do not slap an immutable CP/AP label onto every operation.

### 4.2. CAP Consistency Differs from ACID Consistency

ACID C is an invariant/constraint at the transaction layer. CAP C concerns the ordering and visibility of distributed operations. A key–value store with linearizable single-key operations still does not automatically provide atomic transactions across Account A and Account B.

### 4.3. Tradeoffs Still Exist Without a Partition

Consensus requires network round trips, a replicated log, fsync, and elections. Even when the network is healthy, strong guarantees carry latency/throughput costs. PACELC is a complementary way of thinking: during a partition, consider availability–consistency; during normal operation, there is still a consistency–latency tradeoff.

## 5. Intuition on Asynchronous Limits: FLP

In a **fully asynchronous** network model, there is no guaranteed upper bound on message delay or process execution speed. The FLP result states that a **deterministic** consensus protocol cannot guarantee termination in every execution schedule if even a single crash is possible, under the assumptions of the problem.

### 5.1. FLP Does Not Mean Consensus Is Impossible in Practice

It points out the limit of **unconditional termination guarantees** in that model. Practical systems use:

- **Partial synchrony** assumptions: after some point in time, delays become sufficiently stable.
- Timeouts and failure detectors to trigger elections.
- Randomization or other mechanisms that aid progress.
- Quorums and protocols that preserve safety even when elections are unstable.

A system may go through repeated elections on a flaky network while still **never committing two conflicting histories**.

### 5.2. Timeouts Affect Liveness More Than Safety

Timeouts that are too short can cause leader flapping; timeouts that are too long slow down failover. However, changing timeouts must never break the voting, log freshness, term, or fencing rules designed to preserve safety.

### 5.3. You Cannot "Detect with Certainty That B Is Dead" Using Heartbeats Alone

In an asynchronous network, A cannot distinguish between B being dead and B's response being severely delayed. Suspicion is used to **start an election**, not to unilaterally grant commit authority.

## 6. Replicated State Machine: Agreeing on History Rather Than Just Values

A powerful model is the **replicated state machine (RSM)**:

1. Nodes start from compatible initial state.
2. The group agrees on an order of log commands.
3. Each node applies the **same commands in the same order**.
4. If the state transition function is deterministic, the logical state of nodes stays consistent when applying the same log prefix.

~~~mermaid
flowchart LR
    CLIENT["Client commands"] --> CONS["Consensus / ordered log"]
    CONS --> A["Replica A: Apply 1,2,3"]
    CONS --> B["Replica B: Apply 1,2,3"]
    CONS --> C["Replica C: Apply 1,2,3"]
~~~

Example:

~~~text
Committed log:
  index 21: CreateOrder(O-100)
  index 22: ConfirmOrder(O-100)
  index 23: CancelOrder(O-101)

Replica A applies 21,22,23.
Replica B applies 21,22,23.
Replica C currently applies through 22, then catches up.
~~~

### 6.1. Consensus on Command Order

Sometimes two mutations commute, but many commands do not:

~~~text
SetBalance(100)
Withdraw(80)
~~~

differs from:

~~~text
Withdraw(80)
SetBalance(100)
~~~

Merely agreeing that "eventually the balance will match" after reconciliation is insufficient if each client was promised an outcome under a different order.

### 6.2. State Machines Must Be Deterministic Where Decisions Matter

Wrong:

~~~text
Apply CreateOrder:
    total = remotePricingApi.getCurrentPrice()
    id = randomUUID()
    timestamp = localClock.now()
~~~

Each replica could receive a different price, UUID, and timestamp when replaying the same command.

Better:

~~~text
Command carries:
    stable orderId
    validated pricing terms or version
    agreed amount
    deterministic transition parameters
~~~

Logic that depends on external services or random values must be **resolved and recorded as a decision per the protocol** before or outside the state machine, not generated non-deterministically during apply.

### 6.3. Determinism Does Not Replace Business Validation

Three replicas can consistently apply an invalid inventory deduction together and all end up with negative stock. Consensus protects **history agreement**, not domain rules automatically. Check-and-update must be designed atomically/serializably according to domain invariants.

### 6.4. Not Every NoSQL Database Uses RSM for All Data

Some systems use consensus for metadata/leader election while using a different replication protocol for data. You must distinguish the **consensus control plane** from **data replication/transaction guarantees**.

## 7. Quorum: Why Does a Majority Make Decisions Intersect?

In a stable group of \(N\) voting members, a majority is:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Example:

| Voting members | Majority | Max missing voters while still having a majority? |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Any two majority sets of the same membership must intersect:

~~~text
N = 5
Q1 = {A, B, C}
Q2 = {C, D, E}
Q1 ∩ Q2 = {C}
~~~

When combined with proper vote/log rules, this intersection ensures a committed decision cannot be ignored by another majority.

### 7.1. Intersection Alone Is Not Enough

If C knows about a new committed entry but is willing to vote for a candidate whose log is missing that entry, quorum overlap alone does not protect history. The protocol needs election/log eligibility, durable votes/terms, and commit rules.

### 7.2. A Quorum Is Not Necessarily a Majority of All Physical Nodes

Distinguish between:

- Voting members vs. data-bearing members.
- One consensus group vs. the entire cluster.
- One region vs. the global topology.
- Quorum for elections vs. quorum for data writes.
- Majority quorums vs. flexible quorums with different conditions.

Do not apply the N=5 formula to an entire 5,000-node system if each shard actually has only 3 voters.

### 7.3. Witness/Arbiter

A vote-only member can assist elections without storing full application data. **Voting majority** does not automatically equal **the number of durable data copies** needed to rescue acknowledged writes if data nodes are lost.

### 7.4. Two Sides of a Partition Cannot Both Have a Majority of the Same Group

With N=3, side A/B has 2 votes and side C has 1. There cannot be two disjoint voting majorities simultaneously under a fixed membership. If a system lets both sides independently commit strong writes despite that rule, it is using a different model or has broken the quorum invariant.

## 8. Electing a Leader Is Not Simply Picking the Healthiest Node

In a leader-based replication group:

~~~text
Term 7:
    Leader A
    Followers B, C

A becomes unreachable.

Term 8:
    B and C can communicate.
    A is isolated.
    Eligible candidate receives a valid majority vote.
~~~

Electing a new leader must guarantee **authority** and **continuity of committed history**.

### 8.1. Write Authority Is Tied to Term/Epoch

A term or epoch represents a generation of leadership. Nodes reject invalid messages from an older term once they know about a newer term, per protocol. For an old leader to keep committing, it must satisfy current quorum/term conditions, not merely because it was leader earlier.

### 8.2. Do Not Elect a Leader Missing Committed History

A low-latency candidate whose log is too stale is ineligible if electing it would lose committed entries. Protocols like Raft check **last log term and last log index** to determine log up-to-dateness.

### 8.3. Election and Data Readiness Are Two Distinct Milestones

A node may have just been elected leader yet still need to apply committed log entries before serving strong-mode reads. `leaderElected=true` is not equivalent to `allStrongReadsReady=true`.

### 8.4. Uncommitted Entries May Be Replaced

An old leader may hold log entries that never met the commit rule. A new leader may overwrite/truncate the uncommitted tail per protocol. Hence a **local append** ACK does not carry the same meaning as a **committed** ACK.

## 9. Three-Replica Example When One Node Is Isolated

Initially:

~~~text
Replication group: A, B, C
Leader: A
Committed index: 40
Client writes to A.
~~~

The network splits into `{A}` and `{B,C}`. A is not dead and can still hear clients.

~~~mermaid
sequenceDiagram
    participant U1 as Client near A
    participant A as Old leader A
    participant B as Replica B
    participant C as Replica C
    participant U2 as Client near B
    Note over A,C: Partition: A cannot contact B/C
    U1->>A: Write W41
    A->>A: May locally append
    Note over A: No majority, cannot commit strong write
    B->>C: Start election in newer term
    C-->>B: Valid vote
    Note over B,C: B becomes leader if protocol allows
    U2->>B: Write W42
    B->>C: Replicate W42
    C-->>B: ACK
    B-->>U2: Commit success
~~~

### 9.1. What Is A Allowed to Do?

A may hold an uncommitted log entry in memory/on disk, but **must not report success for a strong committed write** if it cannot reach quorum. Depending on the API, it may return a timeout, an unavailable error, or an ambiguous status; it must not claim success simply because `append` finished.

### 9.2. What Happens When the Network Recovers?

A learns of the new term/leadership, syncs with the authoritative history, and handles its uncommitted entries per protocol. An uncommitted entry on A may be discarded. If a client received a timeout, the request must be reconciled by `commandId`.

### 9.3. You Cannot Assume A Is Dead and Ignore A Forever

If the failure was only a temporary partition, A will come back. The system must **fence the old authority** and synchronize logs; never allow A to reappear and continue returning ACKs as the old leader.

### 9.4. What If B/C Also Lose Connectivity?

Neither side has a stable quorum. The system may be unable to commit strong writes, preserving safety at the expense of liveness/availability. Retrying continuously does not change network reality.

## 10. Replicated Log Safety: Committed, Appended, and Applied

An entry can pass through these stages:

~~~text
received by leader
  -> appended to local log
  -> replicated to some followers
  -> committed under consensus rule
  -> applied to local state machine
  -> visible to an eligible read
~~~

Do not conflate these milestones:

| Milestone | Concept | What it does NOT guarantee |
|---|---|---|
| Received | Node received request | Write is durably stored |
| Appended | Entry exists in log | Entry is committed |
| Replicated | Follower received entry | Commit rule has been met |
| Committed | Consensus rule reached | Every follower has applied it |
| Applied | State machine transitioned state | External cache/index is updated |
| Client ACK | Client received response | Certainty depends on settings/API |

### 10.1. Uncommitted Writes Can Disappear

If a node ACKs a local append before quorum, a client might see `SUCCESS` while the entry never enters the history chosen by a new leader. Read the **write acknowledgment contract** rather than inferring from HTTP 200.

### 10.2. Committed Entries Must Not Be Lost After a Valid Election

In a safe consensus protocol within its stated failure model, a committed entry must be present in all subsequent valid leaders, even if a follower is temporarily lagging or slow to apply.

### 10.3. Durability of Votes and Logs Is a Necessary Condition

If nodes vote or ACK logs without persisting required metadata and then all lose power simultaneously, protocol assumptions can be violated. Do not assume majority network responses alone survive all forms of power loss.

### 10.4. Leader Completeness Does Not Depend on Log Index Alone

Two candidates can both have lastIndex=100 yet different lastTerms. Eligibility rules may prefer the newer term rather than simply the node with more records. Follow the actual protocol; never invent a homegrown "max(index) wins" rule.

## 11. Raft: An Intuitive Model for Log Consensus

**Raft** is a consensus protocol organized around a leader, terms, log replication, and elections.

A conceptual log record:

~~~text
LogEntry:
    index
    term
    command
~~~

The protocol consists of:

1. A leader is elected per term via valid majority votes.
2. The leader accepts and appends commands.
3. The leader replicates the log to followers.
4. Based on the commit rule, the leader advances the committed prefix.
5. Replicas apply committed entries in the same order.
6. Followers catch up when lagging or recovering.

### 11.1. Vote Once Per Term According to Rules

A voter must not arbitrarily grant authority to two different candidates in the same term. Persisting votes/terms per protocol prevents double-voting after a crash/restart.

### 11.2. Log Matching

If two logs contain an entry with the same index and term under protocol assumptions, all preceding entries must match. Mechanisms that reconcile conflicting suffixes bring followers back to a valid committed history.

### 11.3. Leader Completeness

A committed entry must appear in the leaders of all subsequent terms. Quorum overlap is only one component; election rules and commit rules together form the safety guarantee.

### 11.4. Committing Entries from Previous Terms Has Nuance

In Raft, you do not simply take any entry from an old term seen on a majority and immediately advance the commit index. The commit rule considers entries from the current term and related conditions to safely infer the committed prefix.

### 11.5. Strong Reads Require the Right Protocol

Reading the current leader's state does not guarantee linearizability if the leader has already lost authority without knowing it. Some implementations use read-index/quorum confirmation or leader leases with their own safety assumptions. Never turn a local read into a strong read merely by checking a stale `isLeader=true` flag.

## 12. Paxos: Consensus Does Not Have to Look Like Raft

**Paxos** solves the problem of participants agreeing on a value/decision under specified assumptions. A common intuition:

- **Proposers** propose values with a proposal/ballot number.
- **Acceptors** participate in promise/accept phases according to rules.
- **Learners** learn the chosen value.
- Appropriate quorums intersect so two conflicting values cannot be chosen for the same instance.

### 12.1. Single-Decree vs. Multiple Commands

One instance chooses a single value. Building a multi-entry replicated log requires a multi-instance/multi-decree mechanism (such as Multi-Paxos) along with corresponding ordering/leadership rules.

### 12.2. Ballot/Term Is Not a Data Timestamp

Proposal numbers must follow protocol ordering, not simply each machine's wall-clock timestamp. The highest clock timestamp alone does not prove a candidate holds the right history.

### 12.3. Raft and Paxos Solve the Same Class of Problems

Both aim at **safely choosing a history/decision when nodes can fail**. Neither replaces a business transaction when data spans beyond the consensus group, nor automatically makes external effects exactly once.

### 12.4. Do Not Assume Implementations Are Equivalent

Variants of Raft/Paxos or product-internal consensus engines differ in commit, durability, and membership rules. Do not take an explanation from Raft and apply it verbatim to every product that mentions "Paxos".

## 13. Fencing: Preventing Zombie Leaders and Zombie Workers

Even after B is elected the new leader, A may still be running and sending commands to other systems. This is a **zombie leader**.

One safeguard is a monotonically increasing **fencing token**:

~~~text
Owner A receives epoch = 21.
Owner B becomes new owner, epoch = 22.

Downstream resource:
    reject write with epoch < 22.
~~~

### 13.1. Lease Timeouts Alone Are Insufficient

~~~text
A obtains lease for 10 seconds.
A pauses for 30 seconds.
Lease expires and B obtains authority.
A resumes, believing old operation can continue.
~~~

If storage/downstream does not verify the fencing token, A can still execute a late operation after B starts. The authoritative resource must **enforce** the token or equivalent term/epoch rule at the write boundary.

### 13.2. Fencing Tokens Must Reach Where Side Effects Occur

Workers writing to object storage or delivering messages might not pass through a database router. If a single owner is required, downstream operations must also check the epoch or use appropriate idempotent/conditional protocols.

### 13.3. Never Generate Two Parallel Epochs

An epoch counter maintained in two independent databases could issue `22` on both sides of a partition. Epochs must come from a **source capable of coordinating and preserving order**.

### 13.4. Fencing Is Not Authorization

An epoch token proves the freshness of owner authority; it does not prove a user has access to another tenant. Authentication, authorization, and tenant-scope checks are still required.

## 14. Reconfiguration: Membership Changes Must Not Break Past Decisions

Clusters do not run forever with a fixed set of nodes. Operators add, remove, replace nodes, move across regions, or change replication factors.

### 14.1. Risk When Moving From N=3 to a Different N=3

~~~text
Old members: {A, B, C}
New members: {D, E, F}
~~~

If the two groups operate under two configurations without a transition protocol, the old majority `{A,B}` and the new majority `{D,E}` **do not intersect**. Both could believe they hold decision authority.

### 14.2. Safe Configuration Changes

Consensus protocols typically provide committed configuration rules, joint consensus, or an equivalent transition mechanism so decisions in the new config never ignore history committed under the old config.

Never manually edit config files on multiple nodes to "rescue quorum" while bypassing the official procedure.

### 14.3. Adding a Voter That Has Not Caught Up

A new node must synchronize and meet appropriate eligibility criteria before counting as a member that protects committed history. Simply adding its address to the config does not give it the required data.

### 14.4. Witnesses/Arbiters Require Understanding Data Durability

A voting witness can cast votes without storing the full application log. When designing fault tolerance, account for **how many data-bearing copies are actually durable**, not just vote counts.

### 14.5. Recovery Must Preserve the Committed Prefix

A follower restored from an old snapshot must catch up on committed decisions or receive an appropriate state snapshot; it must never become an authoritative write source while still missing history.

## 15. Consensus and Transactions: Two Non-Synonymous Problems

A consensus group can provide durable ordering for commands on a single shard. Yet a transaction may need to commit atomically across **two independent shard groups**.

~~~text
Shard X: Order O-100.
Shard Y: Inventory SKU-A.

X consensus commits CreateOrder.
Y consensus commits DecrementStock.
~~~

Two separate commits **do not automatically create all-or-nothing atomicity**. If X succeeds while Y fails, checkout can end up in an incomplete state.

### 15.1. Atomicity Differs from Agreement

- **Consensus:** a group agrees on a decision/order within its scope.
- **Transaction atomic commit:** a set of operations is decided to commit or abort together under a contract.
- **Isolation:** the level at which concurrent transactions observe/commit changes.
- **Durability:** the failure model across which an acknowledged decision survives.

A system with consensus in the replication layer that only supports single-document atomic writes still does not automatically provide multi-document ACID.

### 15.2. Two-Phase Commit (2PC) Differs from Consensus

A transaction coordinator may ask participants:

~~~text
PREPARE:
    Participants persist prepared state / lock relevant resources.

DECISION:
    Coordinator chooses COMMIT or ABORT.

FINALIZE:
    Participants apply the decision.
~~~

2PC solves atomic commit within its model, but **if the coordinator loses connectivity after prepare**, participants can be left waiting for a decision. Using consensus to replicate durable transaction decisions/metadata can improve coordinator resilience; 2PC itself does not replace all consensus requirements.

### 15.3. Consensus Does Not Eliminate Write Skew

Two snapshot-isolated transactions on two different records can both commit and violate a shared invariant even if each shard's replication uses consensus properly. Serializable isolation, guard records, or proper invariant ownership design are needed.

### 15.4. A Saga Is Not a Global Transaction

When Order, Inventory, and Payment belong to separate services, a saga may be needed:

~~~text
Reserve inventory -> Confirm order -> Capture payment
                 -> compensate on failure
~~~

Sagas rely on workflow state, idempotency, compensation, and reconciliation. They do not turn already-committed steps into a single global atomic transaction.

## 16. Write Authority Across Multiple Shards: No Single System-Wide Leader

A database can contain thousands of consensus groups:

~~~text
Shard P1: Leader A, followers B,C.
Shard P2: Leader D, followers E,F.
Shard P3: Leader B, followers C,D.
~~~

### 16.1. Leader Per Partition

A node can be the leader of P1 while being a follower of P3. Saying "node B is the leader" lacks sufficient context; you must specify **partition, epoch, and membership**.

### 16.2. One Partition Losing Quorum Does Not Cost Every Partition Quorum

If P1 still has A/B while P2 loses D/E, strong writes on P1 may continue while P2 becomes unavailable. From the application's viewpoint, some customers/keys see errors while other tenants keep working.

### 16.3. Routing Must Know the Current Authority

Clients/SDKs may cache the leader per partition. When the leader changes, the server returns a redirect/not-leader/term-mismatch error per protocol; the client refreshes its route and retries according to outcome rules. Never treat an unexpiring/unfenced leader cache as the source of truth.

### 16.4. Changing a Shard Key Can Change Consensus Scope

Moving an entity from partition P1 to P2 changes its write authority and transaction scope. Migration must guarantee a single owner at a time, data catch-up, and route epochs—not merely copying the record and flipping DNS.

## 17. Leaderless Replication: Convergence Is Different from Total-Order Consensus

Not every NoSQL database has a single leader per key. **Leaderless/Dynamo-style** systems can accept writes via a coordinator, send them to multiple replicas, and reconcile data afterward.

~~~mermaid
flowchart LR
    CL["Client"] --> CO["Coordinator"]
    CO --> R1["Replica A"]
    CO --> R2["Replica B"]
    CO --> R3["Replica C"]
    R1 -. "repair/anti-entropy" .- R2
    R2 -. "repair/anti-entropy" .- R3
~~~

### 17.1. N, R, W

In a fixed replica-set model:

- N: replication factor.
- R: number of replica responses serving a read.
- W: number of ACKs required for a write to reach the configured consistency level.

\[
R+W>N
\]

guarantees that **the read and write sets intersect**, assuming the same membership and properly chosen quorums.

### 17.2. Quorum Intersection Alone Does Not Guarantee Linearizability

You still must consider concurrent writes, conflict resolution, timestamps, sloppy quorums/hinted handoff, durability, topology changes, and read repair. A node in the intersection may not suffice to determine which value is right in real-time order.

### 17.3. Last-Write-Wins Can Lose a Business Decision

If A writes `Order=CONFIRMED` and B writes `Order=CANCELED`, picking the higher timestamp can overturn a response previously returned as successful. Final state convergence does not prove an invariant held at every point in time.

### 17.4. CRDTs Are a Different Strategy

Some CRDTs are designed to merge independent updates via convergence rules without consensus on every operation. This fits counters or growing sets under specific semantics, but it does not mean every invariant can be solved that way:

~~~text
Counter increments can be merged.
But "do not exceed remaining stock" requires
additional authority/escrow/coordination.
~~~

A CRDT counter incremented from two regions might eventually display a total of 16 when stock was only 10; mathematically valid merging does not make two already-promised reservations valid.

### 17.5. Leaderless Systems May Still Use Consensus for Certain Operations

A wide-column system can use leaderless replication for normal writes and Paxos-like lightweight transactions (LWT) for conditional operations within its supported scope. Do not label a product "consensus-free" for every API just because its common write path is leaderless.

## 18. Multi-Region: Preserving Availability and Invariants via Authority Partitioning

Suppose total inventory for SKU-A is 10, and regions A and B are partitioned.

~~~text
Region A sees stock=10.
Region B sees stock=10.

Each region independently accepts reserve 8.
=> total confirmed reservations = 16.
~~~

If the invariant requires **no overselling**, both sides cannot decide independently against the same unpartitioned total copy.

### 18.1. Single-Writer Authority

Designate region A as the authority for SKU-A. When B cannot reach A, B can return `PENDING` or unavailable for reservations. This chooses invariant consistency at the cost of write availability in B during a partition.

### 18.2. Pre-Allocated Escrow/Quota

Authority can be partitioned:

~~~text
Region A gets 6 units.
Region B gets 4 units.
Total allocated authority = 10.
~~~

Each region only allocates within its owned quota; during a partition, it cannot take another region's quota without a safe authority transfer. This raises availability **for operations within local quota**, at the cost of unused quota stranded in another region.

### 18.3. Authority Allocation Must Never Double-Allocate

Transferring 2 units from B to A requires an idempotent protocol and a single durable decision source; if both A and B believe they own the same 2 units, the invariant breaks again.

### 18.4. Never Infer Guarantees from the Label "Multi-Region"

Multi-region replication may be synchronous or asynchronous, single-writer or multi-writer, with differing conflict resolution. A write ACK in one region does not automatically mean it is globally committed across all regions.

### 18.5. Real-Time Ordering Across Regions

Even if two regions converge, the real-time command order observed by clients may not be respected if the protocol is only eventual. For global linearizability requirements, inspect the contract around authority, quorum, and real-time ordering.

## 19. Membership, Region Failure, and Quorum Placement

Suppose there are 5 voters:

~~~text
Region A: A1, A2, A3
Region B: B1, B2
Majority: 3/5
~~~

If Region A goes down completely, B has only 2 votes: not enough for a majority. This is a **topology consequence**; the cluster may be unable to commit strong writes even though B still has two healthy machines.

### 19.1. Place Members Across Failure Domains

Consider AZs, racks, regions, and network routes—not just replica counts. Multiple voters sharing a single power source create correlated failures.

### 19.2. Witnesses Do Not Replace Data Copies

A witness placement can help elections, but if the witness lacks application data, it cannot serve as a durable copy of Orders after data nodes are lost.

### 19.3. Async DR Differs from a Cross-Region Consensus Group

A primary cluster replicating asynchronously to a DR cluster does not share quorum commit/election with it. When the primary is lost, DR may lack recently acknowledged writes. A separate RPO contract, reconciliation, and failback plan are required.

### 19.4. RPO and RTO

- **RPO:** acceptable data loss following a specified failure class.
- **RTO:** target time until the service resumes operating correctly.

Quorum consensus within a failure model can provide a stronger RPO than local-only ACKs, though it may lower availability or increase latency when quorum is lost. RTO covers detection, election, catch-up, routing, apply readiness, and client recovery.

## 20. Unknown Commit Outcome: The Client Does Not Know the Final Decision

Suppose:

~~~text
T0: Client sends ConfirmOrder(commandId=C-100).
T1: Leader accepts it.
T2: Quorum commits C-100.
T3: Leader crashes before sending ACK to client.
T4: Client sees timeout.
T5: New leader continues serving.
~~~

The client cannot infer:

~~~text
timeout -> transaction definitely rolled back
~~~

The decision may already be durable in the committed log even though the response was lost.

### 20.1. Stable commandId

~~~json
{
  "commandId": "confirm-order-100",
  "orderId": "O-100",
  "expectedVersion": 7,
  "operation": "CONFIRM"
}
~~~

Retries of the same intent must keep the same `commandId` and an immutable payload. The authoritative source must store or look up the command's outcome via an appropriate idempotency mechanism.

### 20.2. Reconcile Using a Sufficiently Strong Read

An eventual read from a secondary/index that does not see `commandId` **is not proof** the command failed to commit. You must check a source with the authority and consistency matching the decision being verified.

### 20.3. Outcome Classification

| Situation | Known committed? | Handling |
|---|---|---|
| Committed ACK succeeded | Yes | Return final result |
| Confirmed abort/conflict | Known not committed | May retry full unit of work per policy |
| Business rule failed | Not committed as requested | Return business rejection |
| Response lost around commit | Unknown | Resolve by commandId/protocol |
| No quorum to query | Unclear | Return PENDING/UNKNOWN, reconcile when authority recovers |

### 20.4. Consensus Does Not Create Exactly-Once External Effects

A Payment worker may read the same committed event twice after a crash/restart. Even though the event is written exactly once to the replicated log, the HTTP call to the gateway can happen repeatedly. You still need `paymentId`, gateway idempotency, and reconciliation.

## 21. Java Example: Write Authority Contract with Fencing

The following code is a **design interface**, not a consensus implementation. It illustrates how an application must make ownership authority, ACK timing, and reconciliation explicit.

~~~java
public record Command(
    String commandId,
    String tenantId,
    String entityId,
    String action,
    long expectedVersion
) {}

public record AuthorityLease(
    String partitionId,
    long epoch,
    String ownerId
) {}

public record CommitReceipt(
    String commandId,
    String partitionId,
    long committedVersion,
    long authorityEpoch
) {}

public sealed interface CommandOutcome
    permits CommandOutcome.Committed,
            CommandOutcome.Rejected,
            CommandOutcome.Pending {

    record Committed(CommitReceipt receipt)
        implements CommandOutcome {}

    record Rejected(String reason)
        implements CommandOutcome {}

    record Pending(String commandId)
        implements CommandOutcome {}
}

public interface AuthoritativeCommandStore {
    CommandOutcome apply(
        Command command,
        AuthorityLease authority
    );

    // Must consult an authoritative, sufficiently consistent source.
    CommandOutcome resolveByCommandId(String commandId);
}
~~~

### 21.1. Fencing Must Be Checked at the Commit Boundary

~~~java
public final class CommandService {
    private final AuthoritativeCommandStore store;

    public CommandService(AuthoritativeCommandStore store) {
        this.store = store;
    }

    public CommandOutcome execute(
        Command command, AuthorityLease currentAuthority
    ) {
        CommandOutcome outcome =
            store.apply(command, currentAuthority);

        if (outcome instanceof CommandOutcome.Pending) {
            return store.resolveByCommandId(command.commandId());
        }
        return outcome;
    }
}
~~~

**Important warning:** Passing `AuthorityLease` into a method **does not create fencing by itself**. The `store.apply` implementation must reject stale epochs at the authoritative write source using a protocol or primitive genuinely supported by the database. If `resolveByCommandId` cannot immediately determine the outcome, it can keep returning `Pending`; the workflow must handle it durably later.

### 21.2. Do Not Put Authority in Arbitrary Global Variables

If an `AtomicLong currentEpoch` exists only in a service's memory, two partitioned processes can each hold their own value and claim write authority. Epochs must be bound to a decision or authority source with a safe contract.

### 21.3. Never Generate a Different ID on Retry

An `INCREMENT` command might have committed while the client timed out. Switching to a different `commandId` on retry can apply it twice. Use stable IDs and store outcomes to return for the same command.

### 21.4. Business Logic Still Needs Conditions

`expectedVersion` guards state transitions under optimistic concurrency if the implementation checks it atomically. Consensus does not stop business code from trying to `CONFIRM` an already `CANCELED` Order unless the invariant is encoded and enforced inside the apply transaction.

## 22. Java Example: Pure Functional Replicated State Machine

State machine logic should have explicit inputs and state:

~~~java
import java.util.Map;
import java.util.HashMap;

public record OrderState(String status, long version) {}

public record OrderCommand(
    String commandId,
    String orderId,
    String expectedStatus,
    String newStatus
) {}

public final class OrderStateMachine {
    private final Map<String, OrderState> orders = new HashMap<>();
    private final Map<String, String> outcomes = new HashMap<>();

    // Called by one ordered state-machine apply loop.
    public String apply(OrderCommand c) {
        String previous = outcomes.get(c.commandId());
        if (previous != null) {
            return previous;
        }

        OrderState current = orders.getOrDefault(
            c.orderId(), new OrderState("PENDING", 0)
        );

        String outcome;
        if (!current.status().equals(c.expectedStatus())) {
            outcome = "REJECTED_STATE_CHANGED";
        } else {
            orders.put(
                c.orderId(),
                new OrderState(c.newStatus(), current.version() + 1)
            );
            outcome = "COMMITTED";
        }
        outcomes.put(c.commandId(), outcome);
        return outcome;
    }

    public OrderState get(String orderId) {
        return orders.get(orderId);
    }
}
~~~

This is only an **in-memory state machine** to illustrate deterministic apply and command deduplication. The class itself does not provide thread safety, a durable log, consensus, authentication, snapshot/recovery, or transactions. In a real system, `apply` is invoked sequentially by an ordered log executor, and both state and deduplication metadata must be persisted/restored alongside a durable history.

### 22.1. Why Store Outcomes?

When a duplicate `commandId` is logged or resent by a gateway, the state machine can return the prior outcome instead of transitioning state a second time. However, storing outcomes in memory is lost on restart; persistent snapshots/log replay or an equivalent durable store is required.

### 22.2. Business Outcomes Depend on Log Order

If `Confirm` precedes `Cancel`, the result differs from `Cancel` preceding `Confirm` under transition rules. Replicas apply **the same order** to arrive at the same state.

### 22.3. Non-Determinism Must Be Controlled

Do not call `System.currentTimeMillis()` or `UUID.randomUUID()` independently on each replica during apply if the value affects state. If a timestamp/id is needed, put an already-decided value into the command along with an appropriate validation policy.

### 22.4. Do Not Confuse Replay with External Effects

Replaying logs after a restart must not automatically resend emails or re-charge cards from inside `apply`. Outbox/event workers need their own idempotency and checkpoints.

## 23. Failures That Prevent Agreement or Stall Progress

| Failure | Risk | Approach |
|---|---|---|
| Node crash | Missing votes / missing replicas | Remaining quorum, log recovery |
| Network partition | Two sides see different views | Fencing, only quorum authority commits |
| Message delay | Flapping elections | Timeouts, retries, partial synchrony |
| Lost ACK | Client does not know commit status | Stable commandId and reconciliation |
| Stale leader | Zombie writer | Term/epoch enforcement |
| Stale read | Follower has not applied yet | Read consistency/routing |
| Log corruption | State may not recover | Checksums, backups, durable storage |
| Wrong membership | Quorums no longer intersect | Safe reconfiguration |
| Clock skew | Wrong leases/timestamps | Never rely on wall-clock alone as authority |
| Region outage | Insufficient voters / lost async data | Placement, RPO/RTO, DR |
| Duplicate SDK retries | Double business effects | Idempotency and bounded retries |
| Hot consensus group | Contention, high p99 | Partitioning/ownership/quota |

### 23.1. Crash-Stop Differs from Byzantine

Most consensus protocols used in commercial NoSQL databases assume nodes can crash or networks can fail, **not against nodes deliberately sending false data under a Byzantine fault model**. If the threat model requires Byzantine tolerance, different protocols and quorum assumptions are needed.

### 23.2. Disk Failure Differs from Process Kill

Killing a process does not prove logs survive power loss. Testing durability requires an appropriate storage failure model and an authorized environment.

### 23.3. One Stale Read Does Not Prove Broken Consensus

If a read API permits reading from a lagging follower/stale local copy, returning an old value can conform to the contract. Compare committed state against actual read consistency before concluding two conflicting committed histories exist.

## 24. NoSQL Examples Must Be Read Per API Path

| System/family | Relevant mechanisms | What NOT to infer |
|---|---|---|
| **etcd and Raft-style KV** | Consensus log, elections, quorums, strong/weak read paths | Every local read is linearizable |
| **MongoDB replica set** | Primary election, replication, write/read concerns, rollback | A primary ACK always survives every election |
| **Cassandra/ScyllaDB** | Leaderless replication for many writes, LWT/Paxos-like for conditional ops | Normal write `QUORUM` is a globally serializable transaction |
| **DynamoDB** | Managed replication, conditional/transaction APIs, global table modes | A regional ACK is automatically a global consensus commit |
| **Redis primary–replica** | Async replication, promotion, persistence, and helper commands | `WAIT` turns replication into a consensus commit |
| **Cosmos DB for NoSQL** | Account/region consistency, write region mode, transaction scope | A strong read level extends atomicity across all partitions |
| **Couchbase** | Active/replica, durability levels, transactions, failover | Every timeout guarantees an abort outcome |

### 24.1. Consensus Can Live in the Control Plane

A database may use consensus to agree on **metadata or topology**, while the data path replicates via another mechanism. Thus "the product uses Raft" is not enough to claim **every application write** is quorum-committed via Raft.

### 24.2. MongoDB

Primary election and write concern are two separate questions. A write acknowledged at the local/primary level can have a different failure window than write concern majority under the contract. Read concern/read preference further determines whether a reader sees new state immediately. To evaluate acknowledged writes across failovers, examine the exact topology, journaling, election, and rollback semantics.

### 24.3. Cassandra/ScyllaDB

Normal writes in the leaderless model can use various consistency levels; a conditional `IF` update uses LWT/serial consistency within its own scope. Do not describe every CQL operation as a cluster-wide consensus log.

### 24.4. DynamoDB and Global Modes

Transactional/conditional writes provide guarantees within their supported API scope; cross-region replication and conflict resolution depend on deployment mode. Do not treat a regional strong read or ACK as proof that a multi-region inventory invariant is protected.

### 24.5. Redis

An atomic command or script on the primary does not mean a follower has received or fsynced it. When a follower is promoted after a primary crash, locally acknowledged writes may not have been replicated yet. Persistence and replication ACKs must be read separately; fencing/idempotency do not replace proper durability choices.

### 24.6. Cosmos DB/Couchbase

Consistency levels, transactions, durability, and failover are provided per specific resource, mode, and SDK. Never let the word "consensus" make you ignore logical partition limits, multi-region conflict policies, or ambiguous commit outcomes.

## 25. Testing: Proving Two Sides Do Not Commit Conflicting Histories

A useful test must record the history of requests and results rather than only inspecting the cluster after recovery.

~~~text
Before partition:
    agree current epoch, committed version/index.

Inject partition:
    majority side and minority side cannot communicate.

During partition:
    submit conflicting commands on both sides.
    capture every ACK, timeout and error.

After heal:
    recover authoritative committed history.
    compare ACKed commands and safety invariant.
~~~

### 25.1. Expected Behavior for a Strong Consensus Group

In a group with proper majority rules, two separated sides must not **concurrently** commit conflicting decisions for the same log index/authority. The minority side may reject or block.

### 25.2. Do Not Treat PENDING as Committed

If the minority saves a request into a separate durable queue, a `202 PENDING` response only confirms **intent acceptance**. Never report `CONFIRMED` before the global authority commits.

### 25.3. Record Unknown Outcomes Too

A client timeout may have committed before the response was lost. Do not put it in the "definitely failed" bucket; reconcile by `commandId` and committed state.

### 25.4. Fencing the Old Leader

After an election, try sending writes to the still-running old leader/worker. Verify the authoritative source rejects stale terms/epochs, even when clients reuse old connection pools.

### 25.5. Testing a Lagging Candidate

Create a follower missing uncommitted or committed logs and trigger an election in a test environment. Verify candidate eligibility/catch-up per protocol; never assume the lowest-ping node wins.

### 25.6. Testing Clock Skew

If a product uses leases, test long network delays/pauses/clock offsets within the permitted fault model. Verify leases and downstream fencing, not merely client-side timeouts.

### 25.7. Testing Reconfiguration

Change membership via the official procedure under a write workload, then inject crashes/partitions. Verify committed history does not split as quorums transition across generations.

### 25.8. Never Run Arbitrary Chaos Tests in Production

Breaking networks, killing leaders, filling disks, or simulating power loss must happen in authorized environments with synthetic data, guardrails, and rollback. Document the fault model clearly so you do not over-generalize from test results.

## 26. Java/JUnit: Authority and ACK Test Harness

An integration-test adapter:

~~~java
public interface ConsensusContractTestAdapter {
    void resetNamespace(String namespace);

    WriteOutcome write(
        String namespace,
        String commandId,
        String key,
        String value
    );

    void isolateFormerLeaderFromMajority();
    void recoverAndStabilize();

    // Must read from an authoritative, contract-appropriate path.
    String authoritativeRead(String namespace, String key);
}

public enum WriteOutcome {
    ACK_COMMITTED,
    KNOWN_REJECTED,
    UNKNOWN
}
~~~

JUnit 5 skeleton:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import java.util.LinkedHashMap;
import org.junit.jupiter.api.Test;

class ConsensusWriteSafetyTest {
    private final ConsensusContractTestAdapter db =
        TestEnvironment.consensusAdapter();

    @Test
    void committedAcknowledgmentsSurviveSupportedFailover() {
        String ns = "consensus-test-348";
        db.resetNamespace(ns);
        Map<String, String> committed = new LinkedHashMap<>();

        for (int i = 0; i < 100; i++) {
            String key = "order-" + i;
            String value = "confirmed";
            String commandId = "command-" + i;

            WriteOutcome outcome =
                db.write(ns, commandId, key, value);

            if (outcome == WriteOutcome.ACK_COMMITTED) {
                committed.put(key, value);
            }
            // UNKNOWN must be reconciled separately by commandId.
        }

        db.isolateFormerLeaderFromMajority();
        db.recoverAndStabilize();

        for (var e : committed.entrySet()) {
            assertEquals(
                e.getValue(),
                db.authoritativeRead(ns, e.getKey())
            );
        }
    }
}
~~~

**Note:** `TestEnvironment` is a hypothetical fixture; this skeleton will not run without an adapter and test environment. `ACK_COMMITTED` must map to a genuine database commitment (never assign it to local acceptance). Tests must ensure faults stay within the documented failure model and `authoritativeRead` is strong enough to compare committed data.

### 26.1. Testing Deterministic State Machines

With `OrderStateMachine` above, replay the same command sequence multiple times from the same snapshot and verify identical resulting state/outcomes. If random IDs or timestamps are generated during apply, tests will expose divergence.

### 26.2. Testing Concurrent Clients

Create two clients on opposite sides of a partition writing the same key with the same `expectedVersion`. Collect `ACK_COMMITTED`, `REJECTED`, and `UNKNOWN` outcomes; reconcile committed order and invariants. Never draw conclusions merely because both methods returned responses.

### 26.3. Testing Post-Failover Visibility

A follower that has not applied up to the committed index may return stale reads in weak mode. Strong read tests must require the protocol to satisfy freshness before returning. Distinguish visibility lag from acknowledged data loss.

## 27. Observing Consensus Systems in Production

| Metric | Question |
|---|---|
| Current leader per group | Who holds write authority for this partition? |
| Term/epoch changes | Are elections flapping? |
| Voting quorum health | Are there enough votes to commit? |
| Replication lag | Which followers are falling behind? |
| Commit index / applied index | Have committed entries been applied yet? |
| Durable log sync latency | How long do ACKs wait on storage? |
| Not-leader/stale-term errors | Which routers or workers are using stale authority? |
| Election/failover duration | What is the actual RTO until APIs are usable? |
| Strong read unavailability | How do minority/quorum failures affect reads? |
| Unknown commit backlog | Are there unreconciled commands? |
| Duplicate commands prevented | Is idempotency working? |
| Membership changes | Are there unsafe configuration transitions? |
| Region replication lag | Is DR RPO exceeding thresholds? |
| Business invariant violations | Are there oversells/duplicate charges/lost Orders? |

### 27.1. Per-Consensus-Group Metrics

In a cluster with thousands of groups, only a subset of groups may fail. Do not monitor just a single `clusterUp=true`; detect partitions/shards lacking a leader, missing quorum, or showing abnormal follower lag.

### 27.2. Do Not Turn IDs Into Unbounded Label Cardinality

Per-commandId metric labels can overwhelm monitoring systems. Use traces/logs for specific commands, and histograms/aggregates for groups and top-K hotspots. Protect tenant/customer information in logs.

### 27.3. Current Quorum Does Not Prove Tolerance for Another Failure

If a group has exactly 2/3 healthy voters, it can still commit, yet losing one more node loses quorum. Alert on shrinking **redundancy headroom**, not only after the system stops serving.

### 27.4. Separate RTO and RPO

After a failover, electing a leader quickly does not guarantee application requests are usable yet; catch-up, apply, index/routing updates, and idempotency reconciliation remain. RPO must be measured against acknowledged writes per mode, not simply bytes recovered.

## 28. Leader/Quorum Incident Runbook

A conceptual runbook:

1. **Identify scope:** affected consensus groups/partitions, tenants/regions, and APIs.
2. **Find current authority:** term/epoch, member set, leader state, and quorum health.
3. **Distinguish crash from partition:** do not infer permanent node death from a heartbeat timeout.
4. **Prevent split brain:** verify fencing, stale routes, old leaders, and background workers.
5. **Preserve evidence:** log indices/terms, committed/applied positions, write ACK modes, and client outcomes.
6. **Never force a leader arbitrarily:** use official recovery tools only with full awareness of data-loss tradeoffs.
7. **Restore quorum:** address network/storage/nodes following supported procedures.
8. **Verify committed history:** do not mistake an uncommitted suffix or stale follower for committed history.
9. **Reconcile unknown commands:** look up by `commandId`, return prior outcomes or `PENDING`.
10. **Reopen strong operations:** only once ownership and readiness satisfy the contract.
11. **Catch up replicas:** reduce log/apply lag and monitor redundancy.
12. **Check downstream:** outbox, CDC, search, payment workflows, and business invariants.
13. **Report RTO/RPO:** state the fault model and scope explicitly; never claim "zero data loss" from total record counts alone.
14. **Analyze root cause:** routing, election storms, quorum layout, storage latency, timeout policy.

### 28.1. Do Not Delete Logs to "Fix Replication Quickly"

Committed logs and transaction metadata serve a safety role. Manually deleting files because they look "old" can destroy durable decisions. Use vendor-documented repair/recovery tools.

### 28.2. Never Force Quorum by Editing Vote Configs Per Node

Improper reconfiguration can create two membership groups that each believe they hold a majority. If a majority has been permanently lost, recovery may require special procedures and accepted data tradeoffs; this must be reviewed, approved, backed up, and clearly documented.

### 28.3. Return Honest Business Status

If you cannot verify that stock was reserved, return `PENDING`/`UNAVAILABLE` per the API contract—never report `RESERVED` just because the request was saved into a queue on one node.

## 29. Common Misconceptions

### "If a node does not respond, the node is dead"

False. It may be a network partition, process pause, I/O stall, or dropped message.

### "Having three replicas solves consensus"

No. You need vote/log/commit protocols, durability, and recovery.

### "Intersecting quorums alone prevent every problem"

Not enough. Election eligibility, terms, log completeness, and safe reconfiguration are also essential.

### "Electing a new leader means data is safe"

Not enough. You must check committed history, catch-up, read readiness, and acknowledged writes.

### "If the old leader can still reach clients, it still has write authority"

No. It may have lost quorum/authority from a newer term and must be fenced.

### "Once a lease expires, the old process definitely stops writing"

No. A paused worker can resume with an expired lease if downstream does not check the epoch.

### "Local append ACK means committed"

No. An entry might not have achieved quorum commit and could be dropped after an election.

### "Quorum committed means every follower has applied it"

No. Commit index and applied index are two distinct milestones.

### "A stale read proves a write was lost"

No. You might be reading a lagging follower, cache, or index.

### "A timeout means the command did not commit"

No. The ACK could have been lost after a successful commit.

### "Consensus creates an exactly-once HTTP payment"

No. External effects require separate idempotency and reconciliation.

### "Raft/Paxos automatically provides transactions across all shards"

No. Consensus within each group does not automatically create global atomicity.

### "Leaderless QUORUM is always linearizable if R+W>N"

No. Concurrent writes, conflict resolution, sloppy quorums, clock skew, and membership still matter.

### "CRDTs can merge every invariant"

No. Counter convergence does not stop overselling when two regions allocate from the same unpartitioned quota.

### "A strong read is a multi-record serializable transaction"

No. Read freshness and transaction isolation are two separate questions.

### "Changing membership is just editing a list of IPs"

No. Quorums must transition safely and new members' logs must meet eligibility rules.

### "If a system uses Raft, every application write uses Raft"

No. Consensus may cover only metadata or a subset of operations.

### "Increasing timeouts will cure split brain"

No. Higher timeouts may reduce election flapping, but they do not replace fencing and quorum safety.

### "Every node failure is crash-stop"

No. Storage corruption, bugs, nodes sending bad data, or compromised nodes belong to different threat models, sometimes requiring separate Byzantine assumptions.

### "Once the network recovers, all divergence heals into the right state"

No. Convergence might pick one version and drop already-acknowledged obligations; protocol guarantees and business reconciliation are needed.

## 30. Consensus and Write Authority Design Checklist

| Question | Decision to document |
|---|---|
| Which state/invariants need agreement? | Leader/lease, key, log, transaction decision |
| What is the consensus scope? | Key, partition, shard, metadata group |
| Failure model? | Node crash, disk loss, network partition, region outage |
| Voting/data members? | N, quorum, witness, failure domains |
| Election rules? | Term/epoch, vote durability, log eligibility |
| Commit rules? | Replication, durability, ACK semantics |
| Read behavior? | Linearizable/session/stale read path |
| Fencing? | Old leader/worker blocked at write source |
| Deterministic state machine? | Command inputs and replay assumptions |
| Membership changes? | Protocol-compliant reconfiguration |
| No-quorum behavior? | Reject, wait, PENDING, local stale read |
| Unknown commits? | Stable commandId, authoritative reconciliation |
| Cross-shard invariants? | Transaction coordinator, guard, saga |
| Multi-region? | Single/multi-writer, replication, RPO/RTO |
| Test evidence? | Partition/election/replay/ACK-loss/history |
| Observability? | Term, quorum, commit/apply lag, retries |

### 30.1. Technical Contract Template

~~~yaml
workload: inventory-reservation
invariant: "never confirm more reservations than authorized stock"
consensusScope: "<partition or authority group>"
authority:
  leaderSelection: "<documented election/ownership protocol>"
  fencing: "<term/epoch enforcement point>"
replication:
  votingMembers: "<configured count>"
  dataBearingMembers: "<configured count>"
  failureDomains: "<AZ/region layout>"
  commitRule: "<documented condition>"
  ackDurability: "<documented mode>"
read:
  authoritativeMode: "<supported consistency/API>"
  staleReadAllowedForDisplay: true
partitionBehavior:
  majoritySide: "<expected>"
  minoritySide: "<expected>"
recovery:
  commandId: "stable across retries"
  ambiguousCommit: "reconcile before new business effect"
  membershipChange: "<official procedure>"
evidence:
  productVersion: "<exact version>"
  tests: "<run IDs>"
  documentation: "<official versioned references>"
~~~

Never replace placeholders with guesses. The contract must be grounded in actual version, configuration, and topology.

## 31. Practice Exercises

### Exercise 1 — Timeout Does Not Prove Crash

A has not received a heartbeat from B for 3 seconds. List four possibilities where B is unresponsive yet still running. Explain why A cannot declare itself to have cluster-wide commit authority based solely on a timeout.

### Exercise 2 — Safety and Liveness

Cluster A/B/C splits into `{A}` and `{B,C}`. Under majority consensus, which side can commit strong writes? What happens on A? Distinguish safety conditions from liveness conditions.

### Exercise 3 — Quorum Intersection

With N=5, list two quorums of three voters each and prove they intersect. Why is election log eligibility still required?

### Exercise 4 — Zombie Old Leader

A is isolated, B becomes leader in term 9, and A continues sending term-8 writes. Design epoch/fencing at storage and state why checking a lease inside process A alone is insufficient.

### Exercise 5 — Append vs. Commit

Leader A appends entry index 42 and sends a local ACK; B/C have not received it. A dies permanently. Can write 42 be lost? Contrast this with the case where entry 42 was quorum-committed under a qualifying protocol.

### Exercise 6 — Reads After Failover

The new leader has committed log index 42 but applied index 41. A follower reading an Order still sees the old state. How do you distinguish a stale read from committed data loss?

### Exercise 7 — Raft Term/Index

Two candidates share lastIndex=100 but have different lastTerms. Why not choose by largest index or fastest CPU? Describe the leader completeness property.

### Exercise 8 — Paxos

Explain the proposer/acceptor/learner roles and why intersecting quorums combined with ballot/proposal rules prevent choosing two different values for one instance. Distinguish a single instance from a multi-entry replicated log.

### Exercise 9 — FLP

Summarize the asynchronous, deterministic, and single-crash assumptions in FLP. Why does that limit not mean production Raft/Paxos systems cannot make progress on real networks?

### Exercise 10 — 2PC and Consensus

Both the Order shard and Inventory shard use their own consensus. Why do two separate commits still not create an atomic checkout? Sketch a transaction coordinator decision and the case where the coordinator crashes after PREPARE.

### Exercise 11 — Leaderless QUORUM

Given N=3, R=2, W=2. Explain the overlap and list situations that prevent inferring linearizability directly from the formula, including concurrent writes, sloppy quorums, and timestamp skew.

### Exercise 12 — Region Quota

Total stock is 10, two regions lose connectivity, and each wants to reserve 8. Propose single-writer or escrow quotas; describe availability tradeoffs and how to prevent double-allocation.

### Exercise 13 — Unknown Commit

A client sends ConfirmOrder and loses the response right after a majority commit. Design a `GET /commands/{commandId}` API or equivalent source lookup distinguishing COMMITTED, REJECTED, and PENDING.

### Exercise 14 — Deterministic Apply

A state machine calls a random UUID generator and a pricing API while applying logs. Describe how three replicas can diverge; design a command carrying inputs so replays produce identical results.

### Exercise 15 — Membership Change

Transitioning config `{A,B,C}` to `{D,E,F}`. Why must two disjoint majorities never hold write authority concurrently? Propose a transition/consensus reconfiguration step per protocol.

### Exercise 16 — Fault-Injection History

Design a test in an isolated environment: partition the old leader, elect a new leader, submit two conflicting commands on opposite sides, record committed ACKs, heal the network, reconcile logs, and test fencing.

### Exercise 17 — NoSQL Product Deep-Dive

Choose one of MongoDB, Cassandra/ScyllaDB, DynamoDB, Redis, Cosmos DB, or Couchbase. Look up in the exact version's documentation: data-path replication, write ACK/durability, read consistency, failover behavior, and transaction scope. Explain why you cannot infer everything from the word "quorum".

### Exercise 18 — Per-Partition Authority

A cluster has 1,000 shards, each with its own voting group. One AZ loses network connectivity and 80 shards lose quorum. Propose per-shard dashboards/alerts, API behavior, routing recovery, and ways to avoid unduly impacting the remaining 920 shards.

### Exercise 19 — External Side Effects

An Order event is committed in the replicated log, but a consumer calls the payment gateway and crashes before acknowledging the job. Design `paymentId` and outbox/consumer idempotency to avoid double-charging.

### Exercise 20 — Technical Claim Review

A document states: "The system has three replicas, a two-second timeout proves a node is dead, any live node can become leader, `R+W>N` guarantees writes are never lost, and every transaction callback runs exactly once." Point out the flaws regarding failure detection, quorums, log eligibility, durability, leaderless conflicts, commit outcomes, and retries.

---

**Conclusion:** Under failures or partitions, the central problem is not just replicating enough copies of data, but **getting nodes to agree on who holds decision authority and which history is considered committed**. Distributed consensus protects safety through quorums, log ordering, terms/epochs, eligible leader election, fencing, and safe membership transitions; liveness depends on real network conditions and quorums. An unresponsive node **is not necessarily dead**, an appended log entry **is not necessarily committed**, and a client timeout **does not mean the transaction aborted**. Moreover, consensus on one shard does not automatically create cross-service transactions, nor does it guarantee exactly-once external effects. Robust NoSQL design must explicitly specify **write authority scope, ACK/durability, read consistency, failure model, idempotency, and recovery procedures**, and test those failure schedules rather than testing only the happy path.
