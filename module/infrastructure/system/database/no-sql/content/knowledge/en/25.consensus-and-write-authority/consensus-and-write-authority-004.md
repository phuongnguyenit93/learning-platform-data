# Overview of Raft/Paxos and What You Need to Understand When Using a DBMS

## 1. Why Do NoSQL Users Need to Know Raft and Paxos?

A ticketing system has three machines storing seat reservation state:

~~~text
Node A: seat S101 unbooked
Node B: seat S101 unbooked
Node C: seat S101 unbooked
~~~

Two users click to book the seat at the same time. At that exact moment, the network between the nodes partitions:

~~~text
Client X -> Node A: reserve seat S101 for X
Client Y -> Node C: reserve seat S101 for Y

A <----> B       X       C
~~~

If both sides independently confirm success, the system can sell one seat to two people. The system needs a way for **multiple nodes to reach consensus on a valid decision**, even when nodes are slow, crash, or deliver messages late.

Two major families of algorithms are **Raft** and **Paxos**. They solve the consensus problem in distributed systems, yet they are not magic wands that turn every NoSQL operation into a strong transaction.

In backend engineering or database operations, you usually do not write Raft/Paxos yourself. However, you need to understand the concepts well enough to answer:

- Why might a leader temporarily reject writes when a cluster loses quorum?
- Why do three replicas not mean all three nodes can independently confirm a write?
- When a client hits a timeout, is it certain the operation did not commit?
- Why can a node holding stale data not arbitrarily become leader after an election?
- What does a majority ACK protect, and what does it NOT protect?
- When can reads from a follower be stale?
- Why does Cassandra have LWT/Paxos while regular write operations have different semantics?
- Why do you need to understand **write authority**, **leadership versions**, and **fencing**, even when the database already manages replication?

This lesson belongs to the **Consensus and Write Authority** chapter of the **Distributed NoSQL Databases** module. The goal is to build a **user and operator mental model** rather than implementing the full protocol from scratch.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **consensus**, **replication**, **quorum**, **leader election**, **transactions**, and **distributed locks**.
2. Understand safety/liveness and why majorities intersect.
3. Trace a command's lifecycle in Raft: election, log append, commit, and apply.
4. Grasp Paxos intuition: prepare/promise, accept/accepted, chosen, and why previously accepted values must be preserved.
5. Compare Raft, Paxos, Multi-Paxos, and LWT at the application level.
6. Understand limitations under partitions, crashes, failovers, clock skew, and stale leaders.
7. Choose read/write paths, timeouts/retries, idempotency, and consistency per business requirements.
8. Observe leader changes, commit latency, quorum health, apply lag, and test failure scenarios.

## 2. What Problem Is Consensus Actually Solving?

### 2.1. One Decision, Multiple Copies

Suppose three nodes jointly manage a **command log**:

~~~text
Index 1: SET account=A
Index 2: RESERVE seat=S101 user=X
Index 3: CANCEL reservation=R11
~~~

If the nodes apply **the same chosen sequence of commands in the same order**, they can maintain the same logical state, provided that:

- Initial states match.
- Commands are applied deterministically.
- Each command is applied according to the rules.
- Committed entries are never replaced with conflicting entries.

This concept leads to the **replicated state machine**: the system maintains an agreed log, and each replica applies committed entries to its own state machine.

### 2.2. Consensus Is More Than Sending Data

If A sends an UPDATE to B and C asynchronously, the nodes may hold:

~~~text
A: version 12
B: version 11
C: version 10
~~~

Replication only answers **how data is copied**. Consensus adds mechanisms allowing authoritative nodes to **choose a single value/decision** under safety constraints, regardless of missing nodes or delayed messages.

Not every replication mechanism has to use Raft/Paxos. Many NoSQL systems use async leader–follower replication, quorum reads/writes, anti-entropy, or other models.

### 2.3. Consensus Does Not Replace Application Transactions

Agreeing on a single command:

~~~text
RESERVE seat S101 for X
~~~

does not automatically protect a transaction spanning multiple systems:

~~~text
Database reservation
Payment gateway
Email provider
Search index
~~~

Payment might commit while email fails, or the client might time out after the database already committed. You need proper transaction boundaries, outboxes, idempotency, and reconciliation.

## 3. Safety and Liveness: Two Dimensions to Evaluate Separately

### 3.1. Safety

**Safety** defines what must never happen.

Examples:

- Two conflicting leaders must never both commit different values for the same decided log position.
- A committed entry must never be replaced by a conflicting entry after a new leader is elected.
- Two people must never both be confirmed for the same seat if a business invariant requires unique ownership.

Simply put: **never produce a wrong result**, even when failures occur.

### 3.2. Liveness

**Liveness** is the ability to keep making progress when required conditions are met.

Examples:

- When a majority of voting nodes can communicate and the system is sufficiently stable, a leader can be elected.
- New commands can be committed under conditions allowed by the protocol.

Liveness does not promise **a fixed latency bound**. Unstable networks, repeated leader changes, or overload can still cause request timeouts.

### 3.3. A System Can Be Safe Yet Unable to Write

~~~text
Quorum not reached.
Nodes reject all writes requiring consensus.
~~~

In this situation the system preserves safety at the cost of write availability. Never disable quorum checks just to make HTTP success charts look greener.

### 3.4. A System Returning Fast Yet Wrong Success Is More Dangerous?

If both sides of a partition grant seat S101 independently, the service appears available, yet safety is broken. Even if data eventually converges to one owner later, the other customer may already have been confirmed and charged.

### 3.5. Protocol Safety Differs from Business Safety

Raft can keep replicas consistent on a log, yet if the business command is:

~~~text
SET stock = -5
~~~

and the state machine allows it, every replica will agree on **a business-invalid value**. Business rules must still be validated in the appropriate operation or transaction.

## 4. Concepts That Must Not Be Conflated

| Concept | Role | What it does NOT guarantee |
|---|---|---|
| Replication | Copies data across multiple nodes | A single decision order, linearizability |
| Quorum | Enough votes/ACKs per protocol | Every transaction is serializable |
| Consensus | Agrees on the same decision under safety rules | Every application API is strong |
| Leader election | Selects a node with temporary coordination authority | That the leader remains valid forever |
| Distributed log | Indexed/ordered sequence of commands | Every external consumer processes once |
| Linearizability | Operations appear atomic in real-time order | Multi-key transactions are serializable |
| Serializability | Transactions equate to some serial execution order | Real-time ordering automatically |
| Conditional write | Writes only if condition holds within operation scope | Global uniqueness across datastores |
| Distributed lock | Coordinates execution rights | Stops old workers from writing if resource lacks fencing |
| Idempotency | Retries add no extra logical effect | Cluster ability to commit during a partition |

Never infer guarantees from a technology's name. Examine the exact **target object, operation, consistency level, replica scope, and read path**.

## 5. Quorums and Why Majorities Intersect

### 5.1. Three Voting Nodes

With a three-voter group:

~~~text
Nodes: A, B, C
Majority: 2 of 3
~~~

Majority sets:

~~~text
{A,B}
{A,C}
{B,C}
~~~

Any two sets share at least one common member.

### 5.2. Five Voting Nodes

With five members:

\[
\text{majority}=\left\lfloor\frac{5}{2}\right\rfloor+1=3.
\]

If the network splits into a group of 3 and a group of 2, **the group of 3 can reach a majority** if communication and other protocol conditions hold. The group of 2 lacks enough votes to elect a valid leader in a standard majority configuration.

### 5.3. Why Does Intersection Matter?

Suppose a decision is accepted by majority X. Another decision for the same slot must also go through some majority Y. Because X and Y share at least one common node, the protocol has a mechanism to use what that node saved/observed to **prevent two conflicting outcomes from both being chosen**.

However, **intersection alone is not enough**. Rules governing terms, logs, ballots, accepted values, and durability complete the safety argument.

### 5.4. Majority Differs from Data Replica Count

A system may have:

- Voting members coordinating metadata.
- Learners/observers that do not vote.
- Data replicas serving reads.
- Shards with independent replication groups.

Never compute a majority across an entire 50-machine cluster if a decision belongs only to **the voting configuration of a 3-member replication group**.

### 5.5. Does Adding a Voter Always Increase Availability?

Not necessarily:

~~~text
3 voters -> majority 2, tolerates 1 voter failure.
4 voters -> majority 3, still tolerates 1 voter failure.
5 voters -> majority 3, tolerates 2 voter failures.
~~~

Adding members increases network/coordination overhead, and odd counts often balance fault tolerance better. Evaluate failure domains and actual configuration.

### 5.6. Quorum Ratios Cannot Be Applied Arbitrarily

With Raft or classic Paxos, intersecting majorities are a standard foundation. Extended algorithms/quorum configurations have their own rules. With Cassandra's regular read/write quorums, the formula `R+W>N` alone is insufficient to claim linearizability across all topologies.

## 6. Replicated State Machine: From Log to API Result

A typical Raft architecture:

~~~mermaid
flowchart TD
    C["Client command"] --> L["Leader"]
    L --> F1["Follower A"]
    L --> F2["Follower B"]
    L --> F3["Follower C"]
    F1 --> Q["Quorum confirmation"]
    F2 --> Q
    F3 --> Q
    Q --> M["Advance commit index"]
    M --> S["Apply committed log entries"]
    S --> R["State machine / response"]
~~~

Simplified diagram: the leader also participates in the quorum, and each follower maintains its own commit/apply state. Implementations return responses based on the operation's commit and apply rules.

### 6.1. Log Entries

An entry can be represented as:

~~~text
Log index = 42
Term = 7
Command = RESERVE(S101, user=X)
~~~

**Index** is the position in the log. **Term** distinguishes leadership epochs. The two concepts serve different functions.

### 6.2. Commit Differs from Apply

**Committed:** Entry is confirmed per consensus rules; from then on it belongs to the chosen log and cannot be overwritten with conflicting content.

**Applied:** The local state machine has executed the command, updating readable state.

A follower may have persisted an entry without knowing it is committed yet, or know the commit index while its state machine lags in applying it.

### 6.3. Do Not Treat Follower Reads as Leader Reads by Default

A follower may:

- Be missing recent entries.
- Have appended them without applying them yet.
- Lag in receiving the commit index.

Therefore, reading from a follower is not automatically linearizable. A system may offer follower reads with **read-index, leases, wait-for-apply**, or another protocol; always check the engine's exact contract.

## 7. What Is Raft and Why Is It Easy to Visualize?

**Raft** is a consensus algorithm designed to structure the problem into relatively understandable components:

1. **Leader election**: choosing a leader via terms and votes.
2. **Log replication**: the leader proposes a sequence of entries to followers.
3. **Safety**: ensuring committed entries cannot be overwritten by conflicting histories, including proper leader selection rules.
4. **Membership changes**: changing the voting set safely via a reconfiguration protocol.

Raft commonly appears in metadata coordinators, distributed key-value stores, and control-plane components. Not every NoSQL database uses Raft for all data.

### 7.1. Three Core Roles

~~~text
Follower  -> receives heartbeats/logs from leader, responds to RPCs.
Candidate -> requests votes in a term to become leader.
Leader    -> accepts proposals and coordinates log replication.
~~~

Within a single term, the protocol ensures at most one valid leader can be elected under majority rules. Even if a network partition leaves an old node **believing it is still leader**, it cannot commit new entries without a valid quorum.

### 7.2. Term

A term is an **increasing epoch number** distinguishing leadership rounds:

~~~text
Term 5: A is leader.
Term 6: B is elected.
Term 7: C is elected.
~~~

If a node observes a message carrying a higher term than its current term, it must update its state and yield authority per Raft rules.

**Terms are not physical timestamps**; they are logical epochs.

### 7.3. Randomized Election Timeouts

Followers wait for heartbeats. If an election timeout elapses, a follower can become a candidate, increment its term, and send `RequestVote`.

Randomized timeouts reduce the chance of multiple candidates starting simultaneously. They do not guarantee split votes or election storms never happen.

### 7.4. Heartbeats

The leader sends empty `AppendEntries` or equivalent messages to signal liveness and maintain leadership per protocol.

A heartbeat timeout does not prove a node is dead; the network could be slow, overloaded, or partitioned.

## 8. Raft Leader Election: A Typical Election

Suppose three voters A, B, and C start as:

~~~text
Term = 8
Leader = A
Followers = B, C
~~~

A loses connectivity. B stops receiving heartbeats and its election timeout expires:

~~~text
t1  B transitions to candidate.
t2  B increments term from 8 to 9.
t3  B votes for itself.
t4  B sends RequestVote(term=9, lastLogIndex, lastLogTerm) to A and C.
t5  C checks conditions and votes for B.
t6  B has 2/3 votes -> becomes leader of term 9.
t7  B sends AppendEntries/heartbeats to followers.
~~~

### 8.1. Each Voter Casts at Most One Vote Per Term

A voter must not arbitrarily vote for two candidates in the same term. Vote choices and terms must be persisted as required by the protocol so crashes/restarts never cause conflicting votes.

If two candidates compete in term 9, a split vote can occur, requiring a subsequent term's election round.

### 8.2. Not Every Candidate Can Win

`RequestVote` carries information about the candidate's last log entry:

~~~text
candidateLastLogTerm
candidateLastLogIndex
~~~

A voter grants its vote only if the candidate's log is **at least as up-to-date as the voter's log** under Raft's comparison order:

1. Compare `lastLogTerm` first.
2. If terms are equal, compare `lastLogIndex`.

This is a critical safeguard against electing a leader missing committed entries.

### 8.3. Fresh vs. Stale Log Example

~~~text
Node A lastLog = (term=7, index=20)
Node B lastLog = (term=8, index=18)
~~~

B's log is considered fresher under election rules because `lastLogTerm=8` exceeds 7, even though `index=18` is lower than 20.

**Never compare entry counts alone.** From an operator's perspective, a replica holding more records/log entries does not necessarily hold a more valid history for leadership.

### 8.4. How Many Votes Does a Candidate Need?

With 5 voters, a 3/5 majority is required. If a candidate has 2 votes while one node is dead and two others are unreachable, it cannot declare itself a valid leader merely because it is alive.

### 8.5. Former Leader Sees a New Term

A recovers and receives an RPC carrying `term=9`. If A still thinks it is leader in `term=8`, per protocol it must update its term and step down to follower.

If the system triggers external side effects, target resources also need protection against **old workers that have not halted** using epochs/fencing or appropriate authority checks.

## 9. Raft Log Replication: Leader Proposes and Followers Verify

Suppose B is leader in term 9. A client sends:

~~~text
RESERVE seat=S101 for user=X
~~~

B appends an entry:

~~~text
index=21
term=9
command=RESERVE(S101,X)
~~~

Then B uses `AppendEntries` to synchronize logs with followers.

### 9.1. PrevLogIndex and PrevLogTerm

`AppendEntries` carries linkage metadata for the preceding log entry, typically:

~~~text
term
leaderId
prevLogIndex
prevLogTerm
entries
leaderCommit
~~~

The follower checks whether its local log at `prevLogIndex` has the same term. If not, it rejects appending at that position; the leader searches backward for the matching point to sync logs.

### 9.2. Log Matching

A key property of Raft: if two logs contain an entry with the same index and term, then the prefix of entries before that position matches per protocol rules.

This ensures convergence toward a single shared history rather than patching entries together based purely on arrival time.

### 9.3. Uncommitted Entries Can Be Replaced

Example:

~~~text
Old leader A appends index 21, term 8, command=RESERVE(X)
but has not committed due to missing quorum.

New leader B has another valid log, term 9.
~~~

During synchronization, an **uncommitted entry** on a follower can be discarded or overwritten by the valid leader's log. Never tell a client an entry is durably safe merely because it exists on one replica.

### 9.4. Committed Entries Must Be Preserved

Raft combines majority replication, leader election rules, and commit conditions to ensure a committed entry cannot be overwritten by a conflicting entry at the same index in any valid history.

This is the true meaning of **write authority depending on quorum**, rather than a local `isLeader` boolean.

## 10. Commit Conditions in Raft

### 10.1. Three-Voter Scenario

~~~text
Leader B term=9, entry index=21.

B: entry 21 persisted
C: entry 21 persisted, ACK
A: offline
~~~

Two out of three members hold the entry, and if Raft's commit conditions are met, the leader can advance `commitIndex`.

### 10.2. Crucial Rule Regarding the Current Term

In standard Raft, a leader does not mark an entry from an **older term** committed merely by counting replicas holding it. The leader commits entries from its **current term** once stored on a majority; preceding entries in the log are then committed indirectly as a consequence.

Example:

~~~text
Leader term=9.

Index 20 term=8 (old entry)
Index 21 term=9 (new entry)
~~~

When index 21 commits properly, earlier entries in the log prefix are also considered committed.

This detail matters because certain failure/election histories can leave an old-term entry on a majority without making it safe to declare committed on its own.

### 10.3. CommitIndex and LastApplied

A node may report:

~~~text
commitIndex = 21
lastApplied = 19
~~~

This means the node knows entry 21 is committed, while its local state machine has only applied through index 19.

If a read path queries the state machine without ensuring it has applied up to the required point, it can return stale data even though the committed log has advanced.

### 10.4. Commands Applied Deterministically

A state machine must not draw random values, read local clocks uncontrolled, or invoke external APIs with differing side effects across replicas while applying the same log entry.

If timestamps, IDs, or non-deterministic inputs are needed, the application protocol must record the **chosen value** in the command log or resolve it outside the state machine appropriately.

### 10.5. Client ACKs

An implementation may respond after committing and applying per the operation's semantics, or represent asynchronous commits differently.

**Do not infer from the word "Raft" that every API ACKs at the exact same milestone.** Inspect the database's contract: durable, committed, applied, visible, external side effect, or merely accepted.

## 11. Raft When the Leader Loses Connectivity Without Knowing It Lost Authority

Suppose:

~~~text
Term 10: A is leader.
Network partition:
   A | B,C
~~~

A can still serve clients near A, while B and C elect B as leader in term 11.

### 11.1. A May Still Think It Is Leader

Due to the network fault, A has not received term-11 RPCs. A's in-process state still reads leader in term 10. Yet A lacks a majority to commit new entries under Raft.

This differs from guaranteeing "never will two nodes believe themselves to be leader." There can be **two local beliefs**, yet only one side holds authority to commit under a valid quorum.

### 11.2. The Write Path Must Prevent False Commits

A might append uncommitted entries to its local log while lacking quorum, depending on implementation and request policy. It must not report them as committed consensus decisions.

When the network reconnects, A sees term 11, steps down, and syncs its log; uncommitted entries may be overwritten.

### 11.3. The Read Path Must Not Trust `isLeader` Alone

If A serves a linearizable GET by reading its local state machine without verifying that leadership is still valid, it can return stale data after B has already committed newer mutations.

Linearizable read solutions typically use protocols like **ReadIndex/quorum confirmation** or **leader leases** with explicit clock and timeout safety assumptions.

### 11.4. Leader Leases Require Understanding Clocks

A time-based leader lease does not mean clocks across all machines stay perfectly synchronized. Implementations must guard against clock drift, pauses, suspends, election timeouts, and protocol safety bounds.

Never add a naive `leaseExpiresAt > now` check using the application clock and call it linearizable.

## 12. Raft Read Paths: Why Strong Writes Do Not Imply Every Read Is Strong

### 12.1. Reading Directly from the Leader

Even when routed to the leader, you still need a way to confirm the leader has not been superseded by a newer term or execute under a linearizable read protocol. Calling a node with a local leader role alone is insufficient during partitions.

### 12.2. ReadIndex

A common technique has the leader confirm via quorum that it still holds authority, record an appropriate **read index**, and wait for its state machine to apply up to that point before returning the read result.

ReadIndex is a concept in supporting Raft implementations; details and optimizations vary by system.

### 12.3. Follower Reads

Followers can serve:

- **Stale reads** under eventual policies.
- **Bounded-staleness** within defined version/delay bounds.
- **Linearizable reads** if participating in an appropriate protocol and waiting for state application.

None of these three guarantees can be inferred from the word "follower" alone.

### 12.4. Session Consistency

If a user updates a profile with PUT and then GETs from a follower, they may see the old version even though the PUT committed.

Applications needing read-your-writes should use read paths with minimum commit revisions/session tokens or strong-read APIs provided by the database.

### 12.5. Single-Key Linearizable Reads Do Not Create Multi-System Snapshots

Two strong-read API calls:

~~~text
GET Order
GET Payment
~~~

sent to two independent systems do not automatically form an atomic snapshot across both. Use proper transactional/snapshot design if business logic requires both parts consistent at one instant.

## 13. Raft Log Compaction and Snapshots

### 13.1. Why Can Logs Not Grow Forever?

A cluster running for years can accumulate billions of entries. Keeping and replaying every entry from scratch on restart would take far too long.

### 13.2. State Machine Snapshots

A snapshot represents applied state up to a specific point:

~~~text
Snapshot:
  lastIncludedIndex = 10,000
  lastIncludedTerm = 92
  state = ...
~~~

Logs prior to the snapshot point can then be compacted per protocol.

### 13.3. Follower Falling Too Far Behind

If a follower only has logs up to index 1,000 while the leader has compacted everything before 10,000, the follower cannot simply request the discarded entries.

A mechanism like **InstallSnapshot** brings the follower up to the snapshot state before resuming tail log replication.

### 13.4. Snapshots Must Match Metadata

You cannot apply an arbitrary application snapshot lacking the log position/term metadata needed to rejoin history safely.

### 13.5. Operational Skills

When a node recovers after prolonged downtime:

- Do not just check that the process is Running.
- Inspect snapshot transfers, catch-up lag, and voter/learner status.
- Watch network/disk I/O during snapshot downloads.
- Never route strong reads to an uncaught-up node unless the protocol guarantees safety.

## 14. Changing Voting Group Membership Is Not Just Editing a List

### 14.1. Membership Decides Who Votes

A group has:

~~~text
Old voters: A, B, C
~~~

Replacing C with D:

~~~text
New voters: A, B, D
~~~

If nodes update configurations asynchronously, two groups could calculate different quorums and both believe they hold authority.

### 14.2. Joint Consensus

Raft describes **joint consensus**: transitioning through an intermediate configuration where quorums must satisfy both the old and new configurations per protocol before switching completely.

~~~text
Old configuration
       |
       v
Joint old + new
       |
       v
New configuration
~~~

Some implementations use other membership-change methods or restrict changes to one member at a time. Never impose a specific Raft administrative command onto every product blindly.

### 14.3. Never Remove Multiple Voters Simultaneously

If a 5-voter cluster requires a majority of 3 and an operator shuts down 3 voters during node replacement, the remaining 2 cannot form a quorum. Rolling replacement procedures and health checks are essential.

### 14.4. Learners/Non-Voting Members

A learner can follow the log to catch up without voting yet. This role helps add new nodes safely before updating voting membership, depending on implementation.

### 14.5. Scaling from 3 to 5 Is Not a Universal Fix

Adding voters tolerates more node failures in the right topology, yet also increases:

- Message/replication overhead.
- Cross-Region networking cost.
- Capacity strain during snapshots/catch-up.
- Membership complexity.

With sharded consensus, each replication group has its own quorum; adding total cluster nodes does not give every group extra votes.

## 15. Raft: A Complete Timeline

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Leader A
    participant B as Follower B
    participant D as Follower C
    C->>A: Propose RESERVE(S101,X)
    A->>A: Append index=42, term=7
    A->>B: AppendEntries(index=42)
    A->>D: AppendEntries(index=42)
    B-->>A: ACK persisted
    Note over A,B: Majority A+B
    A->>A: Commit index=42
    A->>A: Apply command
    A-->>C: Result according to API contract
    A->>B: LeaderCommit=42
    A->>D: LeaderCommit=42
~~~

This diagram omits details of concurrency, failures, WALs, and optimizations. It shows the core flow: **the leader proposes, a quorum persists, the entry commits, the state machine applies it, and the client observes the outcome per contract**.

### 15.1. What If the Leader Dies Before Reaching Majority?

The entry is not committed. A new leader will synchronize its valid log, and that entry may either survive or disappear.

### 15.2. What If the Leader Dies After Commit Before the Client Sees the Response?

The operation may already be committed. The client cannot infer "timeout = failure".

### 15.3. What If the Client Retries?

Retries with the same `operationId` must be deduplicated or designed idempotently. Log consensus does not automatically merge two identical proposals into a single business action.

### 15.4. What If Follower C Lags?

A+B can commit under quorum in a 3-voter cluster while C catches up later. Reading C before it applies the entry can be stale if the system allows such reads.

### 15.5. What If the Network Splits Into A on One Side and B+C on the Other?

Side A cannot keep committing new entries without a majority. B+C can elect a valid leader per protocol. Writes hitting A must be rejected, wait, or fail after a deadline—never pretend local writes committed.

## 16. Paxos: Intuition for Choosing One Value Safely

**Paxos** is a family of consensus algorithms. The basic version, often called **Single-Decree Paxos**, focuses on multiple participants agreeing on **a single value**.

Suppose the system needs to choose an owner for a reservation:

~~~text
Key: SEAT#S101
Candidate values:
  owner=X
  owner=Y
~~~

The goal of consensus is never to choose two conflicting owners for the same decision, even with competing proposers and out-of-order messages.

### 16.1. Three Logical Roles

- **Proposer:** proposes a value.
- **Acceptor:** records promises and accepted values by ballot.
- **Learner:** learns the chosen result.

Roles can run together inside one process/node. Do not assume "proposer is the application" and "acceptor is a separate replica" in every implementation.

### 16.2. Ballot/Proposal Numbers

Paxos uses a distinct ordering of ballots:

~~~text
Ballot 11
Ballot 12
Ballot 13
~~~

A higher ballot lets a proposer try to make progress after an earlier proposer stalls or crashes, yet it must never arbitrarily alter a value **already chosen**.

In practice, ballots may combine an epoch/counter/node identity so two proposers never generate colliding numbers.

### 16.3. When Is a Value Chosen?

In classic majority Paxos, a value is **chosen** once accepted by a majority of acceptors under the protocol rules.

A single acceptor saying "accepted X" does not prove X was chosen.

### 16.4. Basic Paxos Needs No Fixed Leader

Single-Decree Paxos allows multiple proposers to compete. However, production systems commonly use a leader/primary or other optimizations to avoid livelock and scale across many log entries.

Do not state "Paxos has no leader whereas Raft does" as an absolute distinction across the entire Paxos family and Raft.

## 17. Paxos Phase 1: Prepare and Promise

Suppose there are three acceptors A, B, and C.

Proposer P wants to choose:

~~~text
Value = RESERVE(S101,X)
Ballot = 12
~~~

### 17.1. Prepare

P sends:

~~~text
PREPARE(ballot=12) to A, B, C
~~~

### 17.2. Promise

If an acceptor has not promised a higher ballot, it can reply with a promise:

~~~text
PROMISE(
    promisedBallot=12,
    previouslyAcceptedBallot=...,
    previouslyAcceptedValue=...
)
~~~

The acceptor promises not to accept proposals with ballots lower than the promised ballot, per protocol.

### 17.3. Why Must Responses Carry Previously Accepted Values?

Suppose another proposer previously got several acceptors to accept value Y. A new proposer with a higher ballot cannot simply say "I have the newest number, so I choose X."

It must inspect the accepted history reported by the majority. In classic Paxos, if prior accepted proposals exist, the proposer picks the value associated with the **highest accepted ballot** among valid phase-1 responses.

This rule protects an already-chosen value from being overwritten by a newer proposal.

### 17.4. No Prior Accepted Value

If the phase-1 majority reports no prior accepted values, the proposer can propose its own new value per protocol.

### 17.5. A Majority Promise Does Not Mean a Value Is Chosen

Phase 1 only prepares a ballot. It is not yet a final decision for the business operation.

## 18. Paxos Phase 2: Accept and Accepted

After P collects enough promises and determines the allowed value to propose:

~~~text
ACCEPT(ballot=12, value=RESERVE(S101,X))
~~~

is sent to acceptors.

### 18.1. Acceptor Handling

An acceptor can accept if the proposal does not violate a promise made to a higher ballot. It records the accepted state per durability requirements.

~~~text
ACCEPTED(ballot=12, value=RESERVE(S101,X))
~~~

### 18.2. Majority Accepted

If A and B accept a valid proposal in a 3-acceptor group:

~~~text
A: accepted X at ballot 12
B: accepted X at ballot 12
C: no response yet
~~~

value X is chosen under classic majority Paxos.

### 18.3. An Acceptor Crashes Afterward

If A dies after a majority accepted, future proposals must still obey rules so no conflicting value is chosen. The safety argument relies on quorum intersection and preserving accepted state/ballots across crashes/recovery.

### 18.4. Proposer Is Preempted

If an acceptor already promised ballot 13, a ballot-12 proposal can be rejected:

~~~text
NACK / REJECT (higher promised ballot)
~~~

The proposer must retry with a suitable ballot or yield to another proposer. It cannot force acceptors to accept an old ballot just because a client timed out.

### 18.5. Promises Can Temporarily Stall Progress

Multiple proposers continually raising ballots can preempt one another. Paxos preserves safety, while liveness typically relies on leader election, backoff, or proposer stabilization mechanisms.

## 19. Illustrating a Complete Paxos Round

~~~mermaid
sequenceDiagram
    participant P as Proposer P
    participant A as Acceptor A
    participant B as Acceptor B
    participant C as Acceptor C
    P->>A: Prepare ballot=12
    P->>B: Prepare ballot=12
    P->>C: Prepare ballot=12
    A-->>P: Promise + accepted history
    B-->>P: Promise + accepted history
    Note over P: Majority promises A+B
    P->>A: Accept ballot=12, value=X
    P->>B: Accept ballot=12, value=X
    P->>C: Accept ballot=12, value=X
    A-->>P: Accepted X
    B-->>P: Accepted X
    Note over P: X chosen by majority
~~~

This diagram illustrates a single successful round; it does not cover retries, concurrent ballots, learner notifications, storage crashes, or Paxos variants.

### 19.1. What If Only A Accepted?

X is not yet chosen. A new proposer can continue the protocol and must inspect accepted state reported by a majority. It must not assume A already won.

### 19.2. What If A+B Accepted X and P Dies?

X is already chosen, even though proposer P never informed the application. A new proposer can learn/complete the decision per protocol and cannot choose a conflicting Y.

### 19.3. What If P Times Out Before Hearing a Majority?

The client sees an unknown outcome. You cannot assume the decision was not chosen because replies may have been lost after acceptors persisted them.

### 19.4. What If Another Proposer Has Ballot 13?

It must run phase 1 per protocol and inspect reported accepted values. If X was already chosen, a conflicting value cannot be chosen by a correct Paxos implementation.

## 20. Why Is Paxos Not Simply YES/NO Voting?

A naive voting scheme:

~~~text
P asks A and B: "accept X?"
A, B: YES.
~~~

If another proposer then asks B and C about Y and both unconditionally say YES, the system can choose both X and Y.

Paxos adds:

- Ordered ballot numbers.
- Promises to reject proposals lower than the promised ballot.
- Persisting accepted ballot/value pairs.
- Phase-1 inspection of prior accepted history before re-proposing.
- Intersecting majorities.

As a result, quorum intersection is not just set geometry—it carries **information and safety rules** that protect prior decisions.

### 20.1. Accepted Differs from Chosen

One acceptor accepting Y does not mean Y is chosen. A new proposer must still inspect accepted state to continue safely rather than grabbing a local newest value.

### 20.2. Chosen Differs from Learned

A value may already be chosen while a learner/client has not yet been notified. This creates the **"write committed but response lost"** scenario, crucial for idempotency and timeout handling.

### 20.3. Choosing a Value Does Not Automatically Execute Side Effects

If an application chooses "send email" as the value and every acceptor sends an email upon applying, the recipient could receive multiple emails. Side effects must run through an executor with an idempotency/outbox contract, not arbitrarily from every replica.

## 21. Multi-Paxos: From Choosing One Value to a Sequence of Commands

Single-Decree Paxos resolves one decision. Databases need millions of decisions:

~~~text
Slot 1: INSERT user U101
Slot 2: UPDATE user U101
Slot 3: DELETE user U102
...
~~~

**Multi-Paxos** organizes multiple consensus instances/log slots and commonly uses a **stable leader** to avoid repeating phase 1 during steady state.

### 21.1. Why Is a Stable Leader Helpful?

If every entry had to contend on ballots and run prepare from scratch, overhead would be huge. With a stable leader holding an authoritative ballot per protocol, the system can propose many log entries along a streamlined path.

### 21.2. Multi-Paxos Is More Than Running Independent Paxos Instances

You also have to solve:

- Ordering of log slots.
- Leader changes.
- Gaps in slots.
- Reconfiguration.
- Commit/application progress.
- Snapshots/compaction.
- Retries and duplicate proposals.

Hence a production replicated log contains far more detail than the two-phase diagram of Single-Decree Paxos.

### 21.3. Never Say Paxos Is Always Twice as Slow as Raft

Round-trip counts depend on stable leaders, batching, pipelining, topology, protocol optimizations, and implementation. Comparing performance solely from Prepare/Accept vs. AppendEntries diagrams is inadequate.

### 21.4. There Are Many Paxos Variants

Names you may encounter in documentation:

- Multi-Paxos.
- Fast Paxos.
- EPaxos.
- Flexible Paxos.
- Protocols/variants optimized for storage or transactions.

There is no single "Paxos" that describes the exact semantics and performance of every database.

## 22. Raft and Paxos Share Goals Yet Differ in Presentation Model

| Aspect | Raft | Paxos / Multi-Paxos |
|---|---|---|
| Goal | Safe replicated log / state machine | Value agreement; extended to replicated logs |
| Session concept | Term | Ballot / proposal number |
| Typical components | Leader, follower, candidate | Proposer, acceptor, learner; stable leader in many implementations |
| Leader election | Central and explicit in Raft protocol | Optional in Single-Decree; commonly added in Multi-Paxos |
| History convergence | `AppendEntries` with log matching | Accepted value/ballot with slot recovery |
| Choice outcome | Committed entries per Raft rules | Chosen value once majority accepts per classic Paxos |
| Safety foundation | Majority intersection + election/log/commit constraints | Majority intersection + promise/accepted-value rules |
| After client timeout | May be committed despite lost ACK | May be chosen despite learner/client not knowing |
| DBA focus areas | Leader, term, quorum, commit/apply, snapshots | Ballot, promise, accept/chosen, contention, LWT |

Key takeaway: **no node holds decision authority merely because it is alive or received a command first**. Safety arises from intersecting voting groups and every member obeying rules about chosen state.

## 23. Consensus and CAP: Why Must One Side Stop Accepting Writes?

With three voters A, B, and C:

~~~text
Partition 1: A
Partition 2: B + C
~~~

### 23.1. Minority Side

A holds only one of three votes and cannot commit new entries under classic Raft/Paxos quorums.

If A still confirms writes without a quorum, that is no longer a decision protected by the consensus protocol under discussion.

### 23.2. Majority Side

B+C can proceed to elect a leader or continue proposals if other conditions hold. Still, sufficient communication and appropriate timeouts are required; merely having two nodes does not make every request succeed instantaneously.

### 23.3. During Leader Election

During an election, an application may receive:

~~~text
Not leader
No leader
Unavailable
Timeout
Redirect
~~~

Clients/drivers must understand retryable errors and refresh leader routing per the system's contract.

### 23.4. CAP Is Not "Pick Two of Three All the Time"

When the network is unpartitioned, a system can provide both strong writes and high availability. During a partition, consensus write paths on the non-quorum side become temporarily unavailable to preserve safety.

### 23.5. Consensus Does Not Guarantee a Leader Always Exists

Flapping networks, insufficient voting members, disk errors, or misbehaving clocks/timers can stall elections for a period. Consensus prioritizes avoiding conflicting decisions over always returning success under every condition.

## 24. FLP and Timeouts: Enough Understanding to Operate Safely

### 24.1. Intuition

In a fully asynchronous distributed model with unbounded message delays and a single possible node crash, no deterministic consensus algorithm can guarantee termination in every execution.

This classic result is known as **FLP impossibility**.

### 24.2. This Does Not Mean Consensus Is Unusable

Real systems rely on:

- Timeouts.
- Randomized elections.
- Assumptions that the network **eventually stabilizes long enough**.
- Practical failure detectors.
- Protocol optimizations.

Raft/Paxos make steady progress on real networks whenever quorums are reachable and stability conditions hold. FLP explains why unconditional termination cannot be promised under arbitrary network delays and faults.

### 24.3. Timeout Is Not Proof a Node Is Dead

A leader missing heartbeats may be:

- Truly dead.
- Partitioned.
- In a GC pause.
- Overloaded.
- Experiencing a disk stall.

Never automatically remove a data node or hand write authority to another node just because a request timed out.

### 24.4. Randomization Reduces Split Votes

Raft randomizes election timeouts so candidates are less likely to collide. Yet if latency spikes too high, heartbeats keep dropping, or timeouts are misconfigured, election storms still occur.

### 24.5. Clock Skew

Logical terms/ballots do not depend on physical clocks to order epochs. However, leader leases, certificate validity, retry deadlines, and time-based read optimizations can be sensitive to clock skew/pauses.

## 25. Write Authority and Fencing: Stopping Old Leaders or Workers from Acting Externally

### 25.1. A Consensus Leader Only Coordinates Its Own Scope

Suppose a system has leader A coordinating a log. A previously held authority to process uploads:

~~~text
Epoch 41: Worker A holds authority to process job J101.
Epoch 42: Worker B receives authority after failover.
~~~

If A experiences a network pause, misses epoch 42, and keeps writing to object storage or calling a payment provider, database cluster leadership **does not automatically block side effects at external resources**.

### 25.2. Fencing Tokens

One technique binds ownership to a **monotonically increasing epoch number**:

~~~text
Worker A: token=41.
Worker B: token=42.
~~~

The target resource checks:

~~~text
if request.token < lastAcceptedToken:
    reject STALE_OWNER
else:
    process according to resource contract
~~~

With real resources, the token check and side effect must be coordinated atomically enough to prevent check-then-write races.

### 25.3. TTL Locks Are Insufficient

A worker may hold a Redis lock with a 30-second TTL:

~~~text
t0  Worker A acquires lock.
t1  A pauses for 40 seconds.
t2  Lock expires.
t3  B acquires lock and starts writing.
t4  A wakes up, still performs side effect.
~~~

If the resource does not check epochs/fencing, both A and B can act. Never infer "the lock expired, so A definitely stopped running."

### 25.4. When Using a Managed or Packaged DBMS

Clarify:

- Which **replicated data group** does the database manage leader/epoch for?
- Does the application maintain external leases/worker ownership?
- Which side effects sit outside database transactions?
- Does the target resource support conditional writes, version checks, or fencing tokens?
- Is `operationId` preserved to deduplicate retries?

### 25.5. Fencing Differs from Optimistic Concurrency

**Fencing** prevents a stale owner from using expired authority.

**Optimistic concurrency** checks data version before updating.

They can be combined. An operation may require both a valid owner epoch and an expected document version.

## 26. Client Timeouts: UNKNOWN Matters More Than FAILED

### 26.1. Two Situations With Identical Symptoms

Client sends:

~~~text
PUT /reservations/R101
~~~

After 2 seconds, it receives a timeout.

**Case A:**

~~~text
Leader fails to reach quorum.
Entry is not committed.
Client times out.
~~~

**Case B:**

~~~text
Leader reaches quorum, commits, and applies.
Response is lost on the network.
Client times out.
~~~

In both cases the client only knows **it received no result**. It must not conclude no side effect occurred.

### 26.2. Three-State Outcomes

A reliable write API should distinguish:

~~~text
SUCCESS:      confirmed committed per contract.
REJECTED:     confirmed disallowed/not executed.
UNKNOWN:      client cannot yet know the final outcome.
~~~

In some APIs, `UNKNOWN` surfaces as a timeout, a retryable error, or an operation status of `PENDING`.

### 26.3. Idempotency Keys

The client generates a stable `operationId`:

~~~json
{
  "operationId": "RESERVE-REQ-101",
  "seatId": "S101",
  "userId": "U17"
}
~~~

Server handles it as:

~~~text
If operationId already completed:
    return prior result.

If operationId does not exist:
    execute conditional mutation per contract.

If operationId is in progress:
    return PENDING/UNKNOWN or coordinate properly.
~~~

**Crucial:** Dedup state and the business mutation must share an appropriate transactional/atomic relationship. If writing the dedup marker succeeds while the reservation fails—or vice versa—an explicit recovery workflow is needed.

### 26.4. Retries Must Not Mint Arbitrary New Commands

If a client times out and generates a new `operationId`, two proposals can both commit:

~~~text
REQ-101: charge $10.
REQ-102: charge $10.
~~~

Consensus guarantees entry order, **not recognizing that two entries represent the same payment intent**.

### 26.5. Read-After-Timeout

The client may query:

~~~http
GET /operations/RESERVE-REQ-101
~~~

The status read path must offer sufficient consistency so it does not falsely return `NOT_FOUND` when the operation committed but a read replica lags.

### 26.6. Retry Policy

A retry plan must define:

- Total deadline.
- Bounded retry attempts.
- Backoff with jitter.
- Retryable error list per SDK/engine.
- Idempotency for side effects.
- Reconciliation once the deadline expires.

Never infinitely retry a business conflict such as an already-claimed username.

## 27. Know the Read Concern, Write Concern, and ACK Levels of Your System

A database may expose multiple stages:

~~~text
ACCEPTED_BY_COORDINATOR
WRITTEN_TO_LOCAL_LOG
REPLICATED_TO_QUORUM
COMMITTED
APPLIED
VISIBLE_ON_REPLICA
ACKNOWLEDGED_TO_CLIENT
~~~

These exact names do not appear in every engine, and precise ordering/semantics depend on implementation.

### 27.1. Fastest Write Is Not Always Most Durable

If an ACK returns immediately from one node, a failover before replication can lose the change under the chosen policy.

Waiting for a majority can strengthen durability/consistency for faults covered by the protocol, while latency and availability during quorum loss change accordingly.

### 27.2. Majority ACK Does Not Mean All Replicas Applied

In a 5-voter cluster, a majority of 3 suffices for certain operations. The remaining two replicas may lag depending on the system's read model.

### 27.3. Follower Reads Can Be Stale

A `PUT` committed on a majority does not make a `GET` from an arbitrary follower immediately observe the new data.

If an API needs RYW, use a contract-backed read path, session token/revision, or wait for the follower to catch up via a supported mechanism.

### 27.4. Strong Reads Do Not Mean Multi-Shard Transactions

An operation may be linearizable on **a single key or replication group** without providing atomicity across multiple keys on multiple shards.

This is especially important in NoSQL, where replication groups often split by partition/tablet.

### 27.5. Identify the Source of Truth

If cache/search read models update asynchronously via outbox:

~~~text
Consensus-backed source commit
         |
         v
CDC / Outbox
         |
         v
Search index / Cache
~~~

The source may already be strongly committed while search/cache remain eventual. Never use a stale projection to decide invariants that must be protected at the source.

## 28. Cassandra/ScyllaDB: Paxos in Lightweight Transactions

### 28.1. Regular Writes and LWT Are Two Distinct Paths

Cassandra/ScyllaDB provide replication/quorums for regular operations; **not every regular INSERT/UPDATE runs Paxos**.

Lightweight transactions (LWT) use a Paxos-based protocol to support **conditional statements**, for example:

~~~sql
INSERT INTO username_claims (
    tenant_id,
    username_canonical,
    owner_id
) VALUES (
    'T17',
    'alice',
    101
) IF NOT EXISTS;
~~~

At most one valid request should win the claim for the same primary key within the guarantees of LWT and the configured topology.

### 28.2. Why Is Read-Then-Write Insufficient?

Flawed design:

~~~text
Client A: SELECT username=alice -> not found.
Client B: SELECT username=alice -> not found.
Client A: INSERT claim owner=A.
Client B: INSERT claim owner=B.
~~~

Two reads observing absence do not form an atomic decision point. Conditional mutation resolves the race within operation scope.

### 28.3. IF version = expected

An optimistic update example:

~~~sql
UPDATE account_settings
SET theme = 'dark', version = 8
WHERE tenant_id = 'T17'
  AND user_id = 101
IF version = 7;
~~~

This statement illustrates an expected-version check. Schema, partition keys, and supported CQL features must match your deployment environment.

If two clients both start from `version=7`, only one mutation can succeed under conditional semantics; the other must re-read the version and decide how to merge/retry.

### 28.4. SERIAL and LOCAL_SERIAL

Cassandra provides **serial consistency levels** governing the Paxos phase of conditional statements within supported scopes.

What matters is not memorizing flag names blindly, but understanding:

- Does the decision span datacenters or a specific topology?
- Which consistency level do regular requests use?
- How do conditional reads/writes scope to a primary key/partition?
- Can an operation time out yet still have applied?
- What happens when a client retries the same condition?

### 28.5. LWT Is Not a Global Serializable Transaction

An `IF NOT EXISTS` on partition P1 does not form an atomic transaction with an `INSERT` on partition P2 or an HTTP call to a payment provider.

If username claims and profiles sit in two partitions, explicit workflow/transaction design is needed; never claim "since Paxos was used, both commit or roll back together."

### 28.6. Throughput and Latency Cost

LWT typically requires more coordination than regular writes. Using LWT for every view counter or telemetry event introduces unnecessary overhead.

Reserve LWT for operations truly needing atomic conditional decisions, such as uniqueness claims or compare-and-set.

### 28.7. Partition Scope Matters More Than an Arbitrary Business Key

If two records share the same email yet route to **two different partition keys**, two local `IF NOT EXISTS` statements on separate partitions can both succeed. Unique business-key design must map claims for the same identity to **one authoritative key**.

## 29. Etcd and Consul: Raft in the Control Plane

### 29.1. Etcd

Etcd uses Raft for a distributed key-value store supporting coordination/metadata workloads. Through its APIs, users work with revisions, compare-and-swap, and etcd transactions within supported limits.

A pattern:

~~~text
Read routing owner for tenant T17.
Compare expected revision/owner.
Update owner to shard B atomically if unchanged.
~~~

However, updating the owner in etcd **does not automatically migrate data onto shard B**, nor does it automatically stop an old worker running in an external system.

### 29.2. Consul

Consul uses Raft in its server/control-plane components to manage authoritative state. Clients must distinguish consistent read modes from API paths that may return stale data.

Do not use "Consul uses Raft" to infer that all traffic, DNS caching, or every health-check response is linearizable.

### 29.3. Metadata Consensus Differs from Consensus for Entire Payloads

Example:

~~~text
Raft consensus:
  tenant T17 -> owner shard C, epoch 42.

Large data:
  billions of tenant records stored on shard C.
~~~

The Raft metadata group may manage only shard assignments and fencing epochs, while business data uses a different replication and transaction model.

### 29.4. What Operators Should Measure

- Leader availability/elections.
- Quorum health.
- Read/write p99.
- Applied revision/lag.
- Disk fsync latency.
- Snapshot size/catch-up.
- Revision watch backlog.

If the metadata service becomes unavailable, routers may fail to learn new owners even while data shards stay healthy.

### 29.5. Do Not Use Etcd as a Giant Event Store Just Because It Uses Raft

A consensus-backed metadata store excels at small, strongly consistent decisions; it is not designed by default for bulk analytics, billions of event logs, or large payloads.

Choose stores by access pattern, scale, and semantics—not consensus algorithm names.

## 30. MongoDB: Elections, Majority, and Read Paths

A MongoDB replica set uses primary/secondary roles and an election mechanism; its replication/election protocol should not be mechanically equated to textbook Raft or Paxos implementations.

### 30.1. Majority Write Concern

A write with majority write concern is acknowledged per the majority semantics defined by MongoDB in that configuration. This relates to protecting commits/durability against certain rollback classes.

### 30.2. What If Majority Cannot Be Reached?

When the primary cannot satisfy the requested write concern, the request may block, time out, or fail. Applications must handle this rather than retrying writes unconditionally forever.

### 30.3. Secondary Reads

If read preference targets secondaries:

~~~text
Primary:   profile version 12
Secondary: profile version 11
~~~

Secondaries can lag. Majority write concern **does not mean every secondary read immediately sees version 12**.

### 30.4. Read Concern and Causal Sessions

Specific MongoDB read concerns and session semantics provide certain visibility guarantees. If you need read-your-writes or snapshots, configure APIs, topology, and transaction boundaries accordingly rather than guessing from the word "majority".

### 30.5. Failover

During a primary election:

- Some writes may time out.
- In-flight requests have unknown outcomes.
- Clients/drivers must route to the new primary.
- Lagging replicas may not yet serve sufficiently fresh reads.

Applications need idempotency and retry policies suited to the MongoDB driver, never assuming every MongoDB update is safe to blind-retry.

## 31. DynamoDB: Atomic APIs Without Guessing Internal Algorithms

DynamoDB offers **conditional writes**, **transactions**, and read consistency options within service-supported scopes. Users do not need—and should not assign—a specific Raft/Paxos implementation to each API when the provider does not document it.

### 31.1. Conditional PutItem

A claim item:

~~~text
PK = USERNAME#T17#alice
ownerId = U101
~~~

`PutItem` with condition:

~~~text
attribute_not_exists(PK)
~~~

protects create-if-absent for this key within the consistency/Region scope provided by the API.

### 31.2. TransactWriteItems

If you need to create a claim and user record together in a supported transaction:

~~~text
ConditionCheck/Put username claim
Put user profile
~~~

you can use the transactional API within DynamoDB's limits and semantics.

### 31.3. Eventual GSIs

A Query against a Global Secondary Index may not see a new write immediately after the base table ACKs.

Never query a GSI to decide "username does not exist" and then perform an unconditional `Put` for the profile.

### 31.4. Global Tables

Global Tables modes carry different consistency/replication semantics. In eventual multi-Region modes, a conditional write succeeding in Region A **does not automatically guarantee** global uniqueness if Region B concurrently accepts a conflicting write for the same item.

If invariants require a single global owner, use a supported consistency mode/architecture for that scope or an authoritative decision point.

### 31.5. Key Takeaway

For DynamoDB, **the API contract** matters far more than guessing internal consensus algorithms. Ask which operations are strongly consistent, which items a transaction spans, how far GSIs can lag, and how multi-Region handles concurrent writes.

## 32. ZooKeeper and Consensus-Adjacent Protocols

ZooKeeper provides a coordination service with its own semantics; it uses **Zab** (ZooKeeper Atomic Broadcast), not a textbook implementation of Raft or Paxos.

### 32.1. Why Is It Still Related?

Zab and other replicated log protocols address similar needs:

- Maintaining an authoritative update order.
- Preserving consistency across multiple servers.
- Recovering after leader changes.
- Handling partitions and quorums.

### 32.2. Do Not Treat All APIs of a Coordination Service Identically

Just because a coordination service protects write order does not mean every read from any node is linearizable in every mode.

Examine sessions, watches, sync operations, and per-API consistency guarantees.

### 32.3. Coordination-Based Distributed Locks

Locks granted by a coordination service can help designate a primary worker, yet external side effects still require fencing/versioning or proper ownership enforcement.

### 32.4. Account for Session Expiry

A client disconnected long enough can lose its ownership session/lease even while its process keeps running. Upon reconnecting, it must not keep acting as though old authority still holds.

## 33. A Single NoSQL System Can Use Multiple Protocols Across Layers

A real-world architecture:

~~~mermaid
flowchart TD
    A["Application"]
    A --> B["Metadata / routing control plane"]
    A --> C["Operational data shards"]
    C --> D["Index / cache / search projections"]
    B --> E["Consensus / leader ownership"]
    C --> F["Replication and transactions per shard"]
    D --> G["Async CDC and eventual updates"]
~~~

Different layers can carry different guarantees:

| Layer | What needs agreement? | Example property |
|---|---|---|
| Metadata | Shard/leader owner, membership | Consensus/epoch |
| Business transaction | Who owns seat/username | Conditional write/transaction |
| Data replica | How mutations are stored/read | Quorum/async replication |
| Search index | Document reflects source event | Eventual projection |
| Cache | Is key sufficiently fresh? | TTL/invalidation/version |
| Analytics | Aggregation across shards | Watermark/reconciliation |

**No single label like "database uses Raft" suffices to deduce the guarantees of an entire architecture.**

## 34. Sharding: Each Replication Group Makes Its Own Decisions

### 34.1. A Cluster Can Hold Many Consensus Groups

Suppose data is split across three shards:

~~~text
Shard A voters: A1 A2 A3
Shard B voters: B1 B2 B3
Shard C voters: C1 C2 C3
~~~

Each group has its own leader and commit progress. A write to shard A can succeed even while shard B is electing a leader, depending on dependencies and topology.

### 34.2. Which Quorum Applies?

Never compute:

~~~text
Total 9 voters -> majority 5.
~~~

and assume an operation on shard A needs 5 votes out of 9 nodes. In this model, group A's majority is 2 of 3; the other groups operate independently.

### 34.3. Cross-Shard Transactions

If a transaction updates:

~~~text
Account A on Shard A
Account B on Shard B
~~~

each group committing independently does not form an atomic transaction across both shards.

You need an appropriate **distributed transaction protocol** (such as variants of two-phase commit paired with consensus-backed participants/coordinators) or a different data/workflow design preserving invariants.

### 34.4. Two-Phase Commit Differs from Paxos Phase 1/2

This is a very common confusion:

- **Two-phase commit (2PC):** protocol coordinating commit/abort of a distributed transaction.
- **Paxos Prepare/Accept:** phases of a consensus algorithm choosing a value.

Both contain "two phase" in their descriptions, yet they solve different problems and do not replace each other.

Naive 2PC risks blocking if the coordinator fails; consensus-backed transaction coordinators/participants mitigate some risks while still requiring full transaction design.

### 34.5. A Hot Shard Is Not Rescued by Other Shards' Majorities

If shard A holds a hot key, idle voters `B1..C3` cannot share atomic writes for that hot key. You must redesign the data model/partitioning or optimize the access path rather than just adding total voters.

## 35. Leader Election Does Not Solve Every Performance Problem

### 35.1. Election Storms

Network latency spikes, GC pauses, disk stalls, or overly sensitive election timeouts can cause nodes to constantly churn terms/leaders.

Symptoms:

~~~text
term rises rapidly
frequent leader changes
write timeouts increase
commit latency p99 increases
~~~

### 35.2. Hot Leaders

A leader can overload from heavy writes, hot keys, snapshots/compaction, slow followers, network egress, or state-machine CPU.

Moving leadership to a healthy node can relieve pressure temporarily, yet if workload exceeds a single replication group's capacity, the hotspot follows the leader.

### 35.3. Batching/Pipelining

Many implementations use batching/pipelining to amortize consensus round-trip costs.

Tradeoffs: batching boosts throughput; large batches add wait time for single requests; bursts increase queueing and p99.

Never assume "every Paxos operation always takes two RTTs while Raft always takes one RTT," since production paths vary.

### 35.4. Snapshot Pressure

A recovering follower must download a large snapshot. Saturated network/disk I/O can increase latency for the leader and concurrent writes.

Monitor snapshot transfers, compaction, WAL/fsync, and replication lag—not just leader counts.

### 35.5. Rising Terms/Ballots Do Not Imply Data Loss

A leader election can complete safely without losing committed entries. Still, it can cause transient unavailability or unknown outcomes for in-flight requests.

Investigate **commit/read guarantees** and which writes were ACKed per contract rather than equating term changes to data-loss events.

## 36. Observability Metrics When Operating a Consensus-Backed Database

| Area | Metric | What to know |
|---|---|---|
| Quorum | Voting members alive/reachable | Are there enough members to commit/elect? |
| Election | Leader changes, term changes | Are there election storms or lost leadership? |
| Commit | Commit latency p50/p95/p99 | Are quorum ACKs and proposals slowing down? |
| Apply | Commit index vs. last applied | Is the state machine keeping up? |
| Replication | Follower match index/lag | Which replicas are missing entries? |
| Storage | WAL/fsync latency, disk saturation | Is I/O blocking consensus ACKs? |
| Network | RTT, dropped RPCs, retransmits | Is there a partition or high latency? |
| Reads | Linearizable read latency/errors | Is leader verification/read-index slowing down? |
| Requests | Timeouts, not-leader errors, retry counts | How are clients impacted? |
| Reconfiguration | Voting config, learner catch-up | Is a membership transition stuck? |
| Snapshots | Snapshot bytes/transfer duration | Are recovering nodes catching up? |
| Business | Duplicate side effects, unknown outcomes | Are retries breaking business logic? |

These names are **conceptual metric groups**. Specific engines expose their own metric names, endpoints, and telemetry.

### 36.1. Consensus Health Is More Than Node Counts

In a 5-voter cluster with 4 live nodes partitioned into 2+2 and one unreachable node, there may be no majority group able to serve.

Monitor **connectivity and quorum reachability**, not merely process counts.

### 36.2. Applied Lag Differs from Replication Lag

A follower may have received log index 1,000 while its state machine has only applied through 900. State-machine reads can return stale data even when network replication looks caught up.

### 36.3. Commit Latency Differs from End-to-End Latency

Clients also spend time in gateways, authentication, queues, serialization, and networking. If commit latency is 20 ms while request p99 is 3 seconds, trace outside consensus.

### 36.4. Error Budgets and Operation Categories

Eventual catalog reads and payment reservations can have different SLOs. Never use one "cluster available" chart to conclude every business operation is available.

### 36.5. Cross-Region Latency

If voting majorities span multiple Regions, consensus commits require cross-Region RTTs. Measure tail latency during peak hours, not just average ping.

## 37. A Runbook for Lost Leader or Lost Quorum

### 37.1. Step 1 — Identify Scope

~~~text
Are reads still working?
Which writes are affected?
One shard group or entire cluster?
One Region or multiple Regions?
Is there a leader?
Are enough voting members reachable?
~~~

### 37.2. Step 2 — Classify the Failure

- Network partition.
- Node crash.
- Full disk / slow fsync.
- GC pause / CPU saturation.
- Misconfigured timeouts.
- Failed membership change.
- Snapshot/catch-up backlog.
- Application retry storm.

### 37.3. Step 3 — Never Force Both Sides to Accept Writes

If a minority group lacks quorum, do not disable consensus checks or manually "promote" every old node to leader just to return HTTP 200.

Safe options are routing to the authoritative group, waiting for recovery, or failing/pausing sensitive operations explicitly.

### 37.4. Step 4 — Inspect Leader Term and Configuration

Using the engine's official tools, inspect the current leader/term, voting membership, node catch-up, quorum connectivity, and operation status.

Never hand-edit quorum log/metadata files without an official runbook.

### 37.5. Step 5 — Protect Client Requests

Dampen retry storms with bounded retries, exponential backoff with jitter, per-request deadlines, idempotency keys, and `UNKNOWN`/`PENDING` states when responses are indeterminate.

### 37.6. Step 6 — Recover

Bring recovering nodes back through proper procedure:

~~~text
Member joins / reconnects.
Snapshot or log catch-up.
Verify applied state.
Restore serving/routing.
Confirm quorum stable.
~~~

### 37.7. Step 7 — Reconcile

Reconcile timed-out client mutations, external side effects that occurred, duplicate bookings/charges, lagging search/cache projections, and `operationId`s lacking terminal state.

### 37.8. Step 8 — Incident Summary

Record milestones:

~~~text
Leader lost.
Quorum lost/recovered.
Election started/completed.
First successful write.
All critical user journeys recovered.
~~~

Measure **RTO**, latency, and user SLI impact—not just when a process restarted.

## 38. A Decision Table for Operation Timeouts

Suppose the application executes:

~~~text
POST /reservations
operationId=RESERVE-101
~~~

| Client-observed outcome | Could it have committed? | Action |
|---|---|---|
| Success with clear commit contract | Yes | Return/record result |
| Business condition failed | Failed per condition | Do not infinitely retry the same condition |
| Not leader / redirect | May not be processed; timing-dependent | Refresh route, retry safely |
| Quorum unavailable | Usually unconfirmed; still check unknown outcome | Query operationId / wait per contract |
| Timeout after send | Yes | Query status, retry idempotently |
| Connection reset after send | Yes | Do not assume operation did not run |
| Follower stale read `NOT_FOUND` | Item may exist at source | Use a sufficiently fresh read path |

### 38.1. Do Not Rely on Retry Counts Alone

If a user just submitted a payment, blindly retrying 10 times can be worse than letting the user check status.

### 38.2. Retrying Conditional Requests

Suppose a conditional write succeeded on the first attempt. A retry might return condition-failed because the precondition no longer holds. Applications must check **operationId / current owner** to distinguish "I already won earlier" from "someone else won".

### 38.3. Idempotency Is Not Only for External APIs

Event-processing workers can also retry after crashes. If a consumer executes a Raft-backed increment and crashes before checkpointing, replaying the event will increment again unless deduplicated.

## 39. Choosing Consistency Based on Business Invariants

| Business need | Worth considering | Why |
|---|---|---|
| Approximate view counts | Eventual + aggregation | Delay/reconciliation acceptable |
| Catalog browsing | Bounded eventual cache | Prioritizes latency and availability |
| Edit profile then read back | Read-your-writes / session read | Avoid reading stale own updates |
| Claim username | Conditional create / unique ownership | Prevent two owners winning |
| Book last seat | Atomic reservation / transaction | Prevent double-selling |
| Money transfer | Ledger / transaction with invariants | Never update two balances independently |
| Assign shard owner | Consensus / epoch / fencing | Single effective owner |
| Coordinate cron jobs | Lease + fencing / idempotency | Old workers may wake back up |
| Search index updates | CDC/outbox + version-aware projection | Visibility lag acceptable |
| Account deletion | Revocation gate + deletion workflow | Stop serving revoked data |

**Needing consensus at key decision points** does not mean every screen and analytics query must take the strong read path.

## 40. Ten Questions to Ask Before Choosing a NoSQL Database

1. **Decision scope:** Does strong consistency cover a single item, partition, shard group, or multi-item transaction?
2. **Leader/quorum:** Which leader or quorum does an operation require? Who are voters vs. learners/read replicas?
3. **ACK:** When a write returns success, is the entry durable, committed, or applied?
4. **Read path:** Can follower reads be stale? Are session tokens, revisions, ReadIndex, or strong read APIs available?
5. **Conflicts:** If multiple Regions accept concurrent writes, is there conflict resolution or shared serialization?
6. **Timeouts:** Can clients query `operationId` afterward? Which errors does the SDK auto-retry?
7. **Failover:** How long can elections take? How are in-flight requests reported?
8. **Membership:** What config-change workflow must node/Region replacements follow? Are snapshots/catch-up supported?
9. **Cross-shard:** Transactions across which keys/shards are genuinely supported?
10. **Business effects:** How are uniqueness, stock, payments, and external side effects protected from duplicates?

These are questions **about the DBMS contract**. You do not need to read every paper to build applications safely, yet you cannot skip these questions just because a vendor advertises "strongly consistent".

## 41. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
|---|---|---|
| Raft/Paxos is just replication | They also pick a safe decision | Distinguish replication from consensus |
| With three replicas, each can commit alone | Majority/protocol governs authority | Check quorums and ownership |
| One live node means the cluster can write | It may be a minority partition | Check voting configuration |
| 2/3 votes means all reads are strong immediately | Followers may not have applied yet | Separate commit, apply, and read paths |
| Raft never has two nodes thinking they are leader | Old leader may not know new term | Only majority commits hold authority |
| Term is a timestamp | Term is a logical epoch | Never rely on wall clocks |
| Elect leader by most entries | Raft compares `lastLogTerm` then index | Follow the log up-to-date rule |
| An entry on two nodes is always committed | Raft also has current-term commit rules | Check commit restrictions |
| Appended entries always survive failover | Uncommitted entries can be overwritten | Never ACK before contract point |
| Timeout means write definitely did not happen | Response may be lost after commit | `UNKNOWN` + idempotency |
| Identical client retries are always safe | Two proposals can cause two side effects | `operationId` / conditional dedup |
| Raft makes emails send exactly once | Consensus logs do not cover email providers | Outbox / idempotency |
| Paxos is just majority YES/NO | Has promise and accepted-history rules | Learn the two phases and ballots |
| Acceptor accepted means chosen | Requires an acceptor majority | Distinguish accepted / chosen / learned |
| Higher ballot can pick any value | Must inherit appropriate accepted values | Preserve safety |
| Paxos never has a leader | Multi-Paxos often uses a stable leader | Distinguish Paxos variants |
| Raft is always faster than Paxos due to fewer phases | Optimizations, batching, and topology vary | Measure real implementations |
| Paxos Phase 1/2 is 2PC | Two protocols solve different problems | Consensus vs. distributed transactions |
| Cassandra runs Paxos on every write | LWT is a dedicated conditional path | Regular writes differ from LWT |
| LWT across two partitions is a global transaction | Guarantee scope is bounded | Design claims/transactions properly |
| All MongoDB secondary reads are strong | Secondaries can lag | Read concern / preference / sessions |
| DynamoDB strong reads make GSIs strong too | GSIs support eventual reads | Read the authoritative source |
| Consensus in metadata makes data shards strong | Layers use different protocols | Inspect each operation |
| Distributed lock TTL stops old workers | Workers can pause and resume | Fencing at the target resource |
| Fencing only needs an epoch check before write | Check-then-write can race | Atomic check-and-act |
| Local leader reads are always linearizable | Old leader may be partitioned | Protocol-verified ReadIndex / lease |
| Good RTO means zero data loss | RTO differs from RPO | Inspect write durability |
| More voters always improves availability | Majorities and fault domains shift | Size quorums intentionally |
| A 9-node cluster needs 5 votes for every key | Shards have separate groups | Determine quorum per group |
| Consensus guarantees business invariants | State machines can agree on invalid commands | Validate invariants explicitly |

## 42. Exercise 1 — Majorities and Network Partitions

A cluster has 5 voters: A, B, C, D, E.

The network partitions:

~~~text
Group 1: A, B, C
Group 2: D, E
~~~

Tasks:

1. What is the majority of 5?
2. Which group can elect a new leader?
3. If D+E are still running, can they commit a command requiring consensus on their own?
4. If D is the old leader and has not heard about the new election, can it still believe it is leader?
5. What prevents D from committing conflicting entries under Raft?

## 43. Exercise 2 — Leader Election with Uneven Logs

Three nodes:

~~~text
Node A lastLog=(term 7, index 50)
Node B lastLog=(term 8, index 43)
Node C lastLog=(term 8, index 42)
~~~

1. Under Raft's up-to-date comparison, is B's log fresher than A's?
2. Why is having more entries not the sole criterion?
3. If B requests votes in a new term, can C accept based on log criteria?
4. Beyond log up-to-dateness, what other voting conditions must be checked?
5. When A returns, how does it synchronize with the leader?

## 44. Exercise 3 — Commit Index and Applied Index

A follower reports:

~~~text
lastLogIndex=120
commitIndex=118
lastApplied=114
~~~

Explain:

1. Up to which index has the follower persisted entries?
2. Which entries does it know are committed?
3. Up to which index has it applied to its state machine?
4. Can a GET from this follower be stale for data involving entries 115..118?
5. What must a read path requiring minimum revision 118 do?

## 45. Exercise 4 — Leader Crash Before and After Commit

Two timelines:

~~~text
Timeline A:
  Leader appends entry 42.
  Only one node persists.
  Leader crashes.

Timeline B:
  Leader appends entry 43.
  Majority persists.
  Leader commits per rules.
  Response to client is lost.
  Leader crashes.
~~~

1. Which entry definitely cannot be concluded committed from the given facts?
2. Should the client in Timeline B treat the result as FAILED or UNKNOWN?
3. If the client retries the same operation, what idempotency is required?
4. Why can an uncommitted entry be replaced after an election?
5. Why is majority replication of an old-term entry not sufficient by itself for committing in Raft?

## 46. Exercise 5 — Paxos Phase 1/2

Three acceptors A, B, C. Proposer P picks ballot=15.

~~~text
Prepare(15) -> A, B, C.
A: promise(15), accepted ballot=10,value=X.
B: promise(15), accepted ballot=12,value=X.
C: no response.
~~~

1. Does P have enough promises?
2. Can P arbitrarily propose Y at ballot 15?
3. Why must it look at the highest accepted proposal?
4. If A+B subsequently accept ballot=15, value=X, what state is X in?
5. If a new proposer uses ballot=16, what must it respect?

## 47. Exercise 6 — Accepted and Chosen

~~~text
A accepted Y at ballot 8.
B has not accepted Y.
C has not accepted Y.
~~~

1. Has Y been chosen?
2. What states might a new proposer observe when running prepare?
3. If A+B+C later all accept X under a valid ballot, explain what the protocol preserved.
4. If Y had previously been accepted by a majority, could a new proposer make conflicting X win?
5. Distinguish chosen from learned when the client has not yet received a response.

## 48. Exercise 7 — Cassandra LWT

Two users want to register the same username **alice** in tenant T17.

~~~sql
INSERT INTO username_claims (
    tenant_id, username_canonical, owner_id
) VALUES (
    'T17', 'alice', 101
) IF NOT EXISTS;
~~~

1. Why does SELECT followed by INSERT usually suffer from a race?
2. What does LWT use Paxos to protect?
3. If two requests target **the same primary key**, what should the conditional outcome be?
4. If the application creates two claims with **two different primary keys**, does LWT automatically enforce tenant-wide uniqueness?
5. Distinguish LWT from a multi-partition distributed transaction.
6. Does an LWT timeout mean the condition definitely did not apply?

## 49. Exercise 8 — Raft Leader Leases and Fencing

~~~text
Worker A holds epoch 41 authority.
A pauses for 40 seconds.
Lease expires after 30 seconds.
Worker B receives epoch 42 authority.
A wakes up and tries to write job result.
~~~

1. Why is a TTL lock not enough?
2. How should the target resource verify the token/epoch?
3. If the epoch check and write are not atomic, what race remains?
4. If the job calls a payment provider lacking fencing support, where does idempotency help?
5. What distinguishes consensus leadership from worker ownership outside the database?

## 50. Exercise 9 — User Reads from a Follower

Client:

~~~text
PUT profile version 12 -> ACK.
GET profile via follower -> version 11.
~~~

1. Does this automatically prove consensus is broken?
2. How does commit differ from apply?
3. What guarantees can a follower read path promise?
4. If the API needs read-your-writes, how should you choose session tokens, leader reads, or minimum revisions?
5. What is ReadIndex conceptually?

## 51. Exercise 10 — Cross-Shard Transactions

A transfer:

~~~text
Debit Account A on Shard 1.
Credit Account B on Shard 2.
~~~

Each shard has its own Raft group.

1. If each shard commits independently, do the two steps form one transaction automatically?
2. Why is Paxos Phase 1/2 not synonymous with 2PC transactions?
3. If debit succeeds and credit times out, what is the risk?
4. What distributed transaction/ledger workflow could be used?
5. How would you design idempotency and reconciliation for `transferId`?

## 52. Exercise 11 — DynamoDB and Global Tables

An application uses conditional `PutItem` to claim a username in Region A. Region B receives the same username in an eventual Global Tables setup.

1. What scope does local conditional `PutItem` protect?
2. Why can you not assume it creates global uniqueness in all eventual multi-Region configurations?
3. If both Regions accept claims, what consequences can conflict resolution cause?
4. Propose a suitable global authority or consistency contract.
5. Why is querying a GSI by email followed by INSERT not a safe solution?

## 53. Exercise 12 — Leader Election Time and User Latency

Over 5 minutes:

~~~text
Leader changes: 120.
Write p99:       8 seconds.
Quorum errors:   rising.
Network RTT:     rose from 4 ms to 600 ms.
CPU:             normal.
~~~

1. Could an election storm be occurring?
2. Why does normal CPU not rule out network issues?
3. Which metrics should you check to confirm?
4. Should you lower the election timeout to 1 ms? Why or why not?
5. How should client retries and unknown outcomes be collected?

## 54. Exercise 13 — Membership Changes

A 3-voter cluster A, B, C is about to replace C with D.

1. Why is editing a config file on each node at different times risky?
2. What intuition does joint consensus solve?
3. How can a learner help when adding D?
4. What checks are needed before removing C?
5. If C fails mid-transition before D catches up, can the system still keep quorum? Which configuration must be checked?

## 55. Exercise 14 — Client Timeout Incident

A request:

~~~text
POST /payments
operationId=PAY-801
amountMinor=50000
~~~

The client times out after 2 seconds. The database committed, yet the response was lost.

1. Why is retrying with a new `operationId` dangerous?
2. Design a status query endpoint by `operationId`.
3. Describe how deduplication and payment mutation are coordinated atomically or via a reconcilable workflow.
4. If the API returns `UNKNOWN`, how should the UI communicate it without pretending `FAILED`?
5. If an eventual projection does not yet show `PAY-801`, may you assume the payment never happened?

## 56. Exercise 15 — Comparing Raft and Paxos

Fill in a verbal comparison table:

1. What Paxos concept corresponds to Raft's term?
2. How do leader/follower/candidate roles differ from proposer/acceptor/learner?
3. At a descriptive level, how do log-entry/value selection conditions differ?
4. Why do classic Paxos and Multi-Paxos not share the exact same scope?
5. How do both use majority intersection to protect safety?
6. Why can performance not be compared simply by counting phase names?

## 57. Exercise 16 — Analyzing a DBMS Contract

Suppose you plan to use a NoSQL service for:

- High-read/write profiles.
- Unique usernames.
- Last-seat reservations.
- Eventual search index.
- Analytics dashboard.

Build a table stating:

1. Which consistency level each operation needs.
2. Where atomic transactions/conditional writes are supported.
3. How client timeouts are handled.
4. Which operations need read-your-writes.
5. Which GSI/secondary/search read paths are eventual.
6. Which external side effects need idempotency/outboxes.
7. Which user journeys can be affected by quorum/leader failovers.

## 58. Exercise 17 — Writing a Quorum-Loss Runbook

A 5-voting-node cluster splits 2+2+1, and no side can reach a majority.

Tasks:

1. Determine the majority quorum.
2. Why can all consensus-requiring writes still be rejected even with 5 live processes?
3. Draft a checklist for reading leader/term, network RTT, membership, and storage.
4. Propose ways to curb retry storms.
5. Handle requests currently in unknown outcome states.
6. State conditions for restoring quorum before reopening transactions.
7. Explain why a minority leader must not be forced to commit.

## 59. Exercise 18 — Guarantee Scope Separation Table

A system consists of:

~~~text
Raft metadata store -> shard ownership.
Operational NoSQL   -> user/order records.
CDC                 -> search index.
Redis cache         -> read acceleration.
Payment provider    -> external side effect.
~~~

For each layer:

1. Where do source data and authoritative state live?
2. Which layers use consensus?
3. Which read paths can be stale?
4. Do old workers require fencing?
5. At which boundaries must retries be idempotent?
6. During recovery, which metrics prove data and projections have converged?

## 60. Summary: Understanding Raft/Paxos Well Enough to Operate NoSQL

**Raft and Paxos solve the problem of multiple nodes agreeing on authoritative decisions under distributed failures.** They underpin many storage and coordination systems, yet an algorithm name alone does not describe the full guarantees of a NoSQL database.

Key takeaways:

1. **Consensus differs from replication.** Replication moves data; consensus protects selecting a decision/command sequence under safety conditions.
2. **Majorities intersect, yet intersection alone is not enough.** Raft needs term/election/log/commit rules; Paxos needs promise/accepted-value/ballot rules.
3. **Raft uses a leader and a log.** Understand follower/candidate/leader, `RequestVote`, `AppendEntries`, `commitIndex`, and `lastApplied`.
4. **Paxos uses ballots and two phases.** Prepare/Promise discovers promises and history; Accept/Accepted chooses a value by quorum. Multi-Paxos extends to logs and typically uses a stable leader.
5. **When quorum is lost, some operations must stop.** That is safety-preserving behavior during a network partition, not a reason to disable quorum checks.
6. **Committed differs from applied and visible.** A follower might not yet observe a newly committed mutation. Pick read paths according to RYW, linearizability, or eventual needs.
7. **Timeouts create unknown outcomes.** A mutation may have committed despite a lost response; retries need `operationId`/idempotency and reconciliation.
8. **Old leaders can keep running.** Consensus protects decisions inside the group, while external side effects need fencing, versioning, or ownership enforcement.
9. **Consensus operates per scope.** A shard's quorum differs from cluster-wide node counts; cross-shard transactions are not automatically atomic just because each shard runs Raft.
10. **Do not guess internal protocols of managed services.** For Cassandra LWT, MongoDB, DynamoDB, etcd, Consul, or ZooKeeper, rely on the documented API contract and scope.
11. **Observe operations across multiple layers.** Leader changes, quorum reachability, commit/apply lag, read latency, client retries, replication, and business invariants all matter.
12. **You do not have to write consensus yourself to use NoSQL properly.** Know when conditional writes/transactions/strong reads are needed and when eventual projections suffice.

The ultimate question when adopting a distributed NoSQL system is not merely **"Does it run Raft or Paxos?"**, but rather:

> **"For this operation, which group of nodes holds decision authority, when is the result considered committed, which read path guarantees observing that decision, and when network faults or timeouts occur, how does the application prevent false confirmations or duplicate execution?"**
