# Consensus, Leader Election, and Update Ordering

Suppose a learning platform has three servers storing course enrollment state. Learners A and B simultaneously request the **last seat**. One server loses connectivity, one server restarts, and the third server is still receiving requests. How does the system determine **who gets enrolled**, prevent two servers from both granting the seat, and ensure a newly restarted server does not lose confirmed changes?

In a program running on a single machine, we can use locks, transactions, and a single instruction sequence. In a **distributed system**, machines have separate memory, communicate over a network that may delay or drop packets, and have no global physical clock guaranteeing that every machine observes events in the same order. When the current server disappears, the remaining machines must also determine who has authority to coordinate the **next stream of updates**.

**Distributed consensus** enables a group of nodes to reach a consistent decision on a value or a sequence of decisions within a defined fault model. Algorithms such as **Raft** and the **Paxos** family use **quorums, terms/ballots, voting, and logs** to build a *replicated state machine*: multiple replicas can apply **the same sequence of commands in the same order**.

This lesson belongs to the **Distributed Systems** chapter in the **COMPUTER_SCIENCE_FUNDAMENTALS** module. The module aims to build a computer science foundation from computational thinking, information representation, logic, algorithms, data structures, and complexity, while connecting to operating systems, networking, databases, and practical engineering problems. The lesson uses diagrams, event timelines, quorum calculations, illustrative Python, and learning-platform scenarios. **The Python examples are pedagogical models, not a Raft/Paxos library safe for production deployment.**

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why **data replication** does not automatically guarantee that replicas hold the same content and the same update order.
2. Distinguish **consensus, leader election, leader lease, replication, commit, apply, and client acknowledgement**.
3. State clearly the model of nodes, messages, network partitions, crash–recovery failures, and the limits of the **crash-fault** assumption.
4. Analyze **safety, liveness**, log prefix consistency, and why a majority of nodes matters.
5. Compute the majority quorum for N nodes and the number of node failures tolerated in a `2f+1` configuration.
6. Describe Raft conceptually through **follower, candidate, leader, term, election timer, and voting**.
7. Explain the **log up-to-date** condition, **AppendEntries**, `prevLogIndex`/`prevLogTerm` checks, and **commitIndex**.
8. Distinguish an entry that is **received**, **durably persisted**, **committed**, **applied**, and **acknowledged to the client**.
9. Understand why old leaders, split networks, delayed messages, and restarts require **terms/fencing**.
10. Compare **total order**, **causal order**, Lamport clocks, linearizability, serializability, and read consistency guarantees.
11. Identify the **FLP** impossibility limit, consistency/availability trade-offs under partitions, and the difference between consensus and cross-shard transactions.
12. Understand approaches to **reconfiguration, snapshots, compaction, idempotency, backpressure, and fault-injection testing**.

## 2. Replicated Data Is Not Enough for a Single Outcome

Suppose three machines A, B, and C all store:

```text
course_id = 42
capacity = 30
enrolled = 29
```

Two requests arrive at two different nodes:

```text
Client X --> A: "Enroll 1 seat"
Client Y --> B: "Enroll 1 seat"

A reads enrolled=29 -> writes 30, returns success.
B reads enrolled=29 -> writes 30, returns success.
C has not received one of the two updates yet.
```

If each node decides independently from its own copy, both X and Y can receive confirmation for **the same seat**. Later copying `enrolled=30` values to C does not automatically recover **who actually had the right to enroll**.

### 2.1. Agreeing on Commands, Not Only Final Values

A replicated state machine design does not merely ask “what is the current value of `enrolled`?”; it asks:

1. Was `Enroll(X)` or `Enroll(Y)` accepted first?
2. Which command was **committed** in a shared order?
3. When applied in that order, must the second command receive `FULL`?
4. Can every replica **replay** the same order to obtain the exact same result?

A consensus algorithm providing **command ordering** is a critical component. However, preserving “never exceed capacity” also requires **a correct command-application function and clear business invariants**.

### 2.2. Consensus Differs from File Synchronization

`rsync`, file backups, asynchronous event shipping, or periodic table copies can move data between machines, but **they do not automatically choose a single order between two competing operations**.

Consensus aims to decide a value or log according to a protocol. Replication mechanisms transmit state, durability mechanisms preserve data across restarts, and the application must ensure **every command is interpreted accurately**.

## 3. System Model: Nodes, Network, and Faults

Before stating “what an algorithm guarantees,” we must define the **fault model**.

### 3.1. Nodes

A *node* typically consists of a process and state in memory/on disk. A node can:

- Be active and send/receive messages.
- Be slow or partially stalled.
- **Crash**: stop operating.
- **Restart**: come back up from durably persisted data.
- Lose connectivity with some or all other nodes.

In the **crash-fault** model, nodes are assumed not to intentionally send forged messages that violate the protocol. This is **not** the Byzantine model, where nodes may send contradictory or malicious information.

### 3.2. Network

Messages can:

- Be delayed for a long time or arrive out of order.
- Be dropped and require retransmission.
- Be duplicated due to retries.
- Arrive after the sender has already lost the leader role.
- Travel from A→B without being able to travel from B→A for some interval.

**No response** does not prove the other party has crashed: it can also result from packet loss, a network partition, overload, or an overly short timeout.

### 3.3. Clocks and Timeouts

Physical clocks across machines can drift apart; network latency does not always have a known upper bound. Raft uses an **election timeout** to detect *suspicion* that the leader is no longer reachable and trigger an election, not to prove that the leader has crashed.

Clock synchronization is **not a requirement for electing at most one leader under term/quorum safety arguments** in basic Raft. However, variants using **leases** may require additional timing assumptions.

### 3.4. Disk Failures and Loss of Persistent State

If a node crashes while retaining the required durable data, it can recover. If the disk is completely lost or partially corrupted mid-write, a **repair/replacement** procedure is needed. Protocol safety assumes that fields required to be persisted (such as `currentTerm`, `votedFor`, and the log) are preserved accurately across restarts according to the protocol.

### 3.5. A Scope Table

| Issue | Handled by standard crash-fault Raft? | Conditions / Limits |
| --- | --- | --- |
| A node crashes and restarts | Yes, within the crash–recovery scope | Persistent state is durable and recovered properly |
| Some messages are delayed or lost | Yes for safety; progress depends on the network | Retries, timers, and eventual sufficient connectivity |
| Network partition | Safety is preserved; one partition may lose write capability | Quorum is required to commit |
| A node intentionally sends two fabricated divergent logs | Not under standard crash-fault Raft | Requires a different Byzantine protocol/policy |
| All replicas lose durable storage | Does not guarantee recovery of physically lost data | Backups/DR and storage durability |
| Bug in the command-handler function | Not automatically fixed | Correct, deterministic state machine and testing |
| Client resends request after a timeout | Does not automatically prevent duplicate effects | Request ID/dedup/idempotency |

## 4. Two Property Families: Safety and Liveness

Consensus analysis must distinguish:

- **Safety:** “nothing bad ever happens,” for example **two committed decisions never conflict at the same log position**.
- **Liveness:** “something good eventually happens,” for example a valid proposal is eventually decided when communication and resource conditions allow.

### 4.1. Safety Must Not Depend on a Fast Network

A correct consensus algorithm must avoid committing two conflicting histories even when:

- The network is slower than expected.
- There are competing elections.
- Old messages arrive late.
- An old leader does not know it has lost authority.

Many protocols prefer to **reject or wait** when evidence is insufficient, rather than commit an unsafe decision.

### 4.2. Liveness Requires Progress Assumptions

In a fully asynchronous network with potential crashes, one cannot expect a deterministic consensus algorithm to always decide under **every** adversarial schedule (related to the FLP theorem discussed later). Real protocols use timeouts, randomness, and assumptions that the network stays stable long enough during certain intervals to make progress.

### 4.3. Safety Does Not Mean Data Is Always Accessible

A 5-node group in which only 2 nodes can communicate cannot form a quorum to keep writing, even though those two nodes are still running fine and hold old data. **Refusing further writes** without a quorum is behavior that protects safety, not evidence that the algorithm has lost correctness.

## 5. Single-Value Consensus and Command-Sequence Consensus

**Single-decree consensus**: nodes propose a value and work toward a single decision.

**Replicated log / multi-decree consensus**: uses multiple ordered decisions to form a sequence:

```text
Log index   1            2            3             4
Command     Create(42)   Enroll(X)    Enroll(Y)     Cancel(X)
```

Each entry has a **log position**; state is computed by applying **committed** entries in exact order.

### 5.1. State Machine Replication

```mermaid
flowchart LR
    CL["Client requests"] --> L["Leader: propose log"]
    L --> R1["Replica A"]
    L --> R2["Replica B"]
    L --> R3["Replica C"]
    R1 --> S1["State machine A"]
    R2 --> S2["State machine B"]
    R3 --> S3["State machine C"]
```

The diagram emphasizes that **the committed log is the input**; not every replica that receives a command may apply it immediately before commit. Each state machine must apply **the same deterministic logic** to the same command sequence and the same initial state.

### 5.2. Determinism Is a Crucial Requirement

If a command is `AwardPoints(student, +5)`, all nodes can apply it identically. If a command is `AwardPoints(student, random())` or `AssignSeat(now(), random())` where random/time is evaluated independently **at each replica**, replicas can diverge in state even with identical logs.

One solution is to place **already-determined values** inside the agreed-upon command, such as `AssignSeat(student, seat_id=27)`. Inputs that affect the outcome must be decided together, rather than having each replica read its own clock or call external services independently.

### 5.3. Do Not Trigger Side Effects During Replay

A committed command may be re-applied from the log or a snapshot during recovery. If applying the command directly **sends an email** or **charges money via an external service**, those effects can be duplicated. The state machine should manage **state and side-effect intent** using an appropriate idempotency/outbox mechanism.

## 6. Quorum: Why Does a “Majority” Guarantee Intersection?

Suppose a group has N **voters** with equal weight. A **majority quorum** has size:

\[
q=\left\lfloor\frac{N}{2}\right\rfloor+1.
\]

Examples:

| Number of voters N | Quorum q | Maximum unavailable voters N−q while keeping quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |
| 7 | 4 | 3 |
| 9 | 5 | 4 |

With an odd configuration `N=2f+1`, a majority is `f+1`; the system can tolerate at most **f unavailable voters**, provided the remaining nodes **can communicate and persist durably as required**.

### 6.1. Proof of Intersection

For two quorum sets `Q_1` and `Q_2` over the same N voters:

\[
|Q_1|>|V|/2,\qquad |Q_2|>|V|/2.
\]

If they did not intersect, their combined size would be at least `|Q_1|+|Q_2|>N`, contradicting that both subsets lie within N voters. Therefore:

\[
Q_1\cap Q_2\ne\varnothing.
\]

Intersection provides the foundation for ensuring **a later decision knows about an earlier decision** via metadata, votes, and log rules. **Quorum intersection alone is not enough**: the protocol must use information from the overlap correctly to guarantee safety.

### 6.2. Why Doesn't 4 Voters Tolerate More Faults Than 3 Voters?

With 3 voters you need 2; losing 1 leaves 2. With 4 voters you need 3; losing 1 leaves 3. Losing 2 leaves the 4-voter group with only 2, which is **not enough for a quorum**.

**Adding a voter to reach an even count does not automatically increase failure tolerance over the immediately preceding odd count**, while increasing network, storage, and management overhead.

### 6.3. A Quorum Is Not Just “Any Number of Responses”

A quorum used to **elect a leader** or a quorum used to **replicate entries** may carry requirements on **term, log freshness, durable record persistence, and valid membership**. Counting three HTTP 200 responses from three machines does not mean you have Raft commit proof.

## 7. Network Partitions and the Majority Group

With five nodes `A,B,C,D,E`, the network splits:

```text
Partition 1: A -- B -- C       (3/5)

Partition 2: D -- E            (2/5)
```

The three-node group **can** form a quorum to elect a leader and commit entries under the protocol rules. The two-node group lacks a quorum and therefore **must not commit new log entries** under the fixed five-voter configuration.

### 7.1. Minority Nodes Do Not Necessarily Know They Are in the Minority

D and E may still assume A/B/C are dead, start elections, or receive client requests. However, without enough votes, they cannot complete an election or commit under the protocol.

### 7.2. When the Network Heals

Nodes receive newer term and log information, and protocol reconciliation brings logs back into a valid state. **Uncommitted** entries on an old leader may be replaced to match the decided log. **Never promise a client beforehand that an uncommitted entry has durable effect.**

### 7.3. Can the Minority Serve Reads?

It can return **stale** data if the application permits stale reads, but it cannot arbitrarily claim a **linearizable read** merely because a replica still holds data. The API contract must clarify latest reads, session reads, or eventual/stale reads.

### 7.4. Quorum and Availability

When a partition occurs, a design that prioritizes strong consistency may **reject writes** in the minority partition. This is a concrete example of the trade-off between safety/consistency and availability across partitions.

## 8. Leader Election Is Not the Whole Consensus Problem

**Leader election** selects one node to propose and coordinate commands. However, merely calling a node “leader” does not solve:

- How to prevent two leaders from **simultaneously committing** different commands.
- How to ensure a new leader **does not lose already committed entries**.
- How to handle an old leader sending delayed messages.
- How to durably persist votes and logs across restarts.
- How to let clients read the correct state.

### 8.1. “One Leader per Term” Differs from “One Node Believing It Is Leader”

In Raft, a node can believe it is still the term-5 leader due to network loss while a majority has already elected a term-6 leader. **At the same wall-clock instant, two nodes may believe they hold the leader role for different terms**, yet term/quorum/log rules prevent them from both committing conflicting decisions.

### 8.2. An Old Leader Must Be Fenced

Raft can reject RPCs carrying an **old term** within the cluster. However, if an old leader still holds authority to call **systems outside the protocol** (for example sending commands directly to storage or devices), it needs a **fencing token** or authority verification at that external system itself. A software leader timeout alone is insufficient to guard side effects outside the log.

### 8.3. A Leader Elected via Heartbeats Is Not the Sole Source of Truth

A leader can fail mid-flight; decision authority must rest on **confirmed quorums and persistence rules**. Do not treat a “leader alive” flag or a cached leader record as proof that all prior updates have committed.

## 9. Raft: Roles and Terms

Raft is a consensus algorithm designed for a **replicated log** in the crash-fault model, commonly taught through three roles:

- **Follower:** follows the leader, handles RPCs, and does not proactively originate new commands.
- **Candidate:** starts an election when suspecting the leader is gone, requesting votes.
- **Leader:** accepts proposals, replicates the log, and coordinates commit/apply.

Each node maintains a **currentTerm**, incremented across election rounds. A term is a **logical generation number**, not a timestamp, and does not rely on synchronized clocks between two nodes.

### 9.1. Persistent State and Volatile State

A classification based on basic Raft:

| Category | State | Purpose |
| --- | --- | --- |
| Persistent on all nodes | `currentTerm` | Remembers the latest term seen |
| Persistent on all nodes | `votedFor` | Restricts vote casting within a term |
| Persistent on all nodes | `log[]` | Holds entries by index and term |
| Volatile on all nodes | `commitIndex` | Highest index known to be committed |
| Volatile on all nodes | `lastApplied` | Highest index applied to the state machine |
| Volatile on leader | `nextIndex[follower]` | Next log position to send to a follower |
| Volatile on leader | `matchIndex[follower]` | Highest index the leader knows is replicated matching on follower |

**Note:** real implementations may persist additional metadata or snapshots, and an applied state machine needs corresponding snapshot/recovery mechanisms. This table describes the **core framework**, not a complete schema for a production-safe implementation.

### 9.2. Entries Have an Index, a Term, and a Command

```text
Index:      1        2        3        4
Term:       1        1        2        2
Command:   C1       C2       C3       C4
```

The **log index** is the position in the sequence; the **entry's term** records the leader's term when the entry was appended. These two concepts are **not the same** as physical wall-clock time or client-generated request IDs.

### 9.3. A Follower Sees a Newer Term

When receiving a message with a term higher than `currentTerm`, a node updates its persistent term, steps down from leader/candidate if it holds either role, and processes the message according to protocol rules. Messages with an **older term** are rejected under the rules; delayed RPCs from an old leader must not override the conditions of a newer generation.

## 10. The Leader Election Cycle in Raft

A typical election:

```mermaid
sequenceDiagram
    participant A as Node A (candidate)
    participant B as Node B (follower)
    participant C as Node C (follower)
    Note over A: Election timeout
    Note over A: Increment currentTerm, vote for self
    A->>B: RequestVote(term=5, lastLogIndex, lastLogTerm)
    A->>C: RequestVote(term=5, lastLogIndex, lastLogTerm)
    B-->>A: voteGranted=true
    Note over A: 2/3 votes including self-vote
    Note over A: Become leader for term 5
    A->>B: AppendEntries(term=5, heartbeat)
    A->>C: AppendEntries(term=5, heartbeat)
```

### 10.1. Followers Wait for Heartbeats

The leader periodically sends empty or populated `AppendEntries`. A follower may **reset its election timer on valid protocol-specified events**, such as receiving `AppendEntries` from a valid leader or granting a vote. It must not unconditionally extend the timer on **spoofed messages, stale-term messages, or arbitrary RPCs**.

### 10.2. A Candidate Casts a Self-Vote

When its election timeout expires, a follower transitions to candidate, increments `currentTerm`, **votes for itself**, persists `currentTerm`/`votedFor`, and sends `RequestVote` to the other voters.

### 10.3. Reaching a Majority

With three voters, a candidate needs **2 votes**, which can include its own vote. If it gathers enough votes in the **same term** without being disqualified by higher-term information, it becomes the leader for that term.

### 10.4. Split Votes

With multiple simultaneous candidates, votes can split evenly so **no leader is elected yet**. After a **randomized** timeout, nodes can try an election in a new term. Randomization reduces the chance that candidates repeatedly start simultaneously, though it does not prove a fixed-deadline progress guarantee under arbitrary adversarial network schedules.

### 10.5. Why Cannot Two Leaders Be Validly Elected in One Term?

Raft restricts each voter to **casting at most one vote for at most one candidate in a given term** and persists `votedFor` durably across restarts. Two different candidates each obtaining a majority in the same term would require two intersecting quorums; any node in the intersection would have had to vote twice, violating the rule.

**This argument depends** on durability and protocol-compliant voting behavior; if a node resets its vote state after a crash or behaves maliciously, the model's conclusion no longer applies.

## 11. Votes Alone Are Not Enough: Candidates Must Have an Up-to-Date Log

A recently restarted node may be missing many committed entries. If elections relied solely on heartbeats and vote counts, that node could become leader and lose correct history. Raft uses an **election restriction**.

### 11.1. The “Up-to-Date” Rule

Upon receiving `RequestVote`, a voter compares the candidate's **last entry's term** and **last entry's index** against its own log:

1. A candidate with a **higher** `lastLogTerm` → its log is considered more up-to-date by this criterion.
2. If the terms are equal, the candidate must have `lastLogIndex` **at least as large as** the voter's.
3. If the term is smaller → it fails the up-to-date condition.

This is a **lexicographical pair comparison**:

\[
(\text{lastLogTerm},\text{lastLogIndex}).
\]

### 11.2. Example

| Node | lastLogTerm | lastLogIndex |
| --- | ---: | ---: |
| A | 4 | 8 |
| B | 3 | 20 |
| C | 4 | 9 |

A's log is considered **more up-to-date than B's** because its last term is higher, even though its index is smaller. C is considered more up-to-date than A because their last terms are equal and C's index is larger.

This rule does not mean **A contains every entry B has ever seen**. It is one piece of the safety argument alongside **Log Matching, Leader Completeness, and quorums**.

### 11.3. Conditions for Granting a Vote

In addition to term and log up-to-dateness, a voter grants its vote only if it **has not already voted for another candidate in that term** (or is re-confirming a vote for the same candidate), and other applicable protocol conditions are satisfied.

`votedFor` must be persisted **before replying that the vote is granted** to meet durability requirements. If a node replies before persisting, a crash–restart could allow the same node to vote again in the same term.

### 11.4. Leader Completeness

A key property of Raft is **Leader Completeness**: if a log entry is committed in a given term, that entry will be present in the logs of leaders elected in **all higher terms**, under Raft's rules and assumptions.

This property cannot be proved simply by saying “the new leader has the longest index.” Rather, **majority overlap + vote restriction + log consistency rules** are the essential components.

## 12. The Leader Replicates the Log via AppendEntries

When receiving an update command, the leader appends a proposed entry at the **next position** in its log and sends it via `AppendEntries`.

Conceptual fields of the RPC:

```text
AppendEntries:
    term             = leader's current term
    leaderId         = leader's id
    prevLogIndex     = index of entry immediately preceding new ones
    prevLogTerm      = term at prevLogIndex
    entries[]        = new entries (may be empty for heartbeat)
    leaderCommit     = leader's known commitIndex
```

### 12.1. Why Are prevLogIndex and prevLogTerm Required?

The follower checks whether its log prefix matches the leader's at the position immediately before the new slice. If the follower **does not have an entry at that index or the term does not match**, it rejects the append so the leader can adjust the position and retry.

As a result, a new entry is never placed onto a prefix that **has not been verified to match**.

### 12.2. Log Matching Property

If two logs contain an entry with the **same index and the same term**, under correct Raft rules all preceding entries share the same content and indices. This property rests on the leader assigning sequential next indices and followers accepting appends only upon a **prefix match**.

### 12.3. Example of Divergent Tails Between Leader and Follower

```text
Leader L, term 5:
Index:  1   2   3   4   5
Term:   1   1   2   5   5
Cmd:    A   B   C   D   E

Follower F (stale uncommitted tail):
Index:  1   2   3   4   5
Term:   1   1   2   3   3
Cmd:    A   B   C   X   Y

Both logs share a common prefix through index 3, but conflict starting at index 4.
```

The leader detects that appending failed the prefix match, steps `nextIndex` back to align the follower at the matching point, and the follower **deletes conflicting entries that are not part of a safely committed prefix** per the rules and appends `D,E` from the leader.

This does not mean a follower may **arbitrarily delete a committed entry**. Safety is preserved when the leader, quorum, and election restriction follow the protocol.

### 12.4. Not Every Follower Must Have the Latest Data Immediately

With five voters, the leader can replicate an entry to a majority and commit it while some followers lag behind. When a follower recovers, the leader continues syncing its log. Therefore, **all replicas being identical at every instant** is not a required property of a running Raft cluster.

### 12.5. nextIndex and matchIndex

The leader tracks:

- `nextIndex[F]`: starting log index to try sending to follower F.
- `matchIndex[F]`: highest log index the leader knows is replicated and matching on F.

These are **coordination state**, not automatically the cluster's `commitIndex`. Receiving an append confirmation from a single follower is not enough to declare an entry committed.

## 13. Commit: When Is an Entry Decided?

A **successful append** to one node's log is not equivalent to a **commit** of the replicated state machine.

A Raft leader uses replication progress across a quorum together with term rules to advance `commitIndex`.

### 13.1. Three-Voter Example

```text
Group: A (leader), B, C

Client sends SetScore(42, 90) --> A

A stores log entry #8 term 5
A sends AppendEntries to B and C
B stores entry #8 term 5 -> ACK
C is disconnected

Leader A knows entry #8 is on A and B = 2/3.
Under current-term commit conditions, A can commit #8.
Then A returns the corresponding result to the client once apply conditions are met.
```

In this example, the entry belongs to the leader's **current term**, has been durably replicated according to protocol on a majority, and the leader has verified the required conditions.

### 13.2. Raft's Term Rule When Committing by Majority Count

A Raft leader must **not** take an arbitrary entry from an **older term**, observe that it exists on a majority, and conclude it is committed solely by counting replicas. In Raft, a leader only **advances `commitIndex` by majority counting for entries from its current term** (with logic `log[N].term == currentTerm`).

When a current-term entry is committed, **all preceding entries** in the leader's log also become committed via the prefix property.

### 13.3. Why Does This Restriction Exist?

Uncommitted entries from older terms can reside on a majority under a subtle schedule where **future elections have not yet locked in that decision** from a simple count alone. The current-term entry restriction resolves a dangerous corner case in Raft's safety proof.

This is a detail easily missed in DIY Raft implementations: **majority replication of an old-term entry alone is not sufficient** to commit it under standard rules.

### 13.4. Followers Learn commitIndex

The leader sends `leaderCommit` in `AppendEntries`. A follower can update:

\[
\text{commitIndex} =
\min(\text{leaderCommit},\text{lastLogIndex})
\]

when the RPC conditions are valid and the new value advances. It then applies unapplied entries up to `commitIndex`.

### 13.5. Four Milestones Must Not Be Conflated

| Milestone | Meaning | Safe to reply “committed”? |
| --- | --- | --- |
| **Received** | Node receives the request/command | No |
| **Appended/persisted locally** | One node has the entry in its durable log | No, lacks quorum |
| **Replicated on quorum and committed** | Entry is decided under protocol rules | Grounded to report commit per contract |
| **Applied** | State machine has executed the committed entry | Can return specific business outcome |
| **Client ACK delivered** | Response reached the client | Client now knows the outcome; responses can still be lost |

## 14. Applying the Log in Order and Deterministic State Machines

In Raft, each replica maintains `commitIndex` and `lastApplied`. It applies only **committed entries** in ascending index order:

```text
while lastApplied < commitIndex:
    lastApplied += 1
    apply(log[lastApplied].command)
```

This is pseudocode for the **ordering rule**, not an implementation with durability and crash recovery.

### 14.1. The Apply Function Must Produce the Same Result

Learning-platform state example:

```text
Index 10: CreateCourse(course=42, capacity=1)
Index 11: Enroll(course=42, student=X)
Index 12: Enroll(course=42, student=Y)
```

If the apply function is deterministic:

- Index 10 creates the course with 1 seat available.
- Index 11 accepts X, leaving 0 seats.
- Index 12 returns `FULL` for Y.

All replicas that have applied up to index 12 produce **the exact same state and logical outcomes**, even if entries arrived at each machine at different times.

### 14.2. Never Apply Uncommitted Entries

Suppose an old leader sends `Enroll(Y)` at index 12 to a follower before obtaining quorum/commit. If the follower **prematurely applies** it to its state machine and sends an email right away, and a new leader later overwrites that entry, **the side effect cannot simply be undone**.

We must distinguish **temporarily appended to the log** from **decided and ready to apply**.

### 14.3. An Entry Can Commit a Business Failure Outcome

Consensus agrees on **command order**; it does not promise **every command succeeds in business logic**. The command `Enroll(Y)` can still be committed and applied, producing `FULL` according to the state machine design.

## 15. A Complete Timeline: From Request to Result

```mermaid
sequenceDiagram
    participant CL as Client
    participant L as Leader A
    participant B as Follower B
    participant C as Follower C
    CL->>L: Enroll(X), request_id=R1
    Note over L: Append entry #12, term 5 and persist
    L->>B: AppendEntries(#12, term 5)
    L->>C: AppendEntries(#12, term 5)
    B-->>L: ACK entry persisted
    Note over L: A+B reach 2/3 quorum; entry in current term
    Note over L: Commit #12, apply deterministically
    L-->>CL: Success(X), commit index #12
    L->>B: AppendEntries(leaderCommit=12)
    L->>C: AppendEntries(leaderCommit=12)
```

The diagram illustrates a favorable schedule; messages to C may be delayed or lost, and the exact order of sending `leaderCommit` updates versus the client ACK depends on the implementation. Key takeaways:

1. Receiving a request is not committing it.
2. Only a protocol-compliant quorum decides an entry.
3. Applying after commit produces the outcome.
4. The client may **fail to receive the ACK** even after the entry has committed.

### 15.1. Client-Side Timeouts

If A commits R1 but the response is dropped, the client does not know whether it succeeded. Retrying the same request **must be recognized as the same logical operation** to avoid repeating side effects—see the idempotency section.

### 15.2. Redirects and Stale Leader Hints

Clients may hit a follower or an old leader. Services typically return **not leader / redirect / hint** for leader-bound operations, though hints can be stale. Clients should implement a **bounded retry policy with refreshed discovery**, rather than writing directly to any node claiming to be leader.

## 16. A Leader Loses Connectivity Mid-Flight

Suppose leader A is in term 5:

```text
1. A appends entry #20 term 5, sends it only to B.
2. A loses contact with the majority.
3. The remaining nodes elect C in term 6 under vote/log rules.
4. A is still running and believes it is still leader in term 5.
5. C replicates new entries in term 6 and commits them via quorum.
6. A delayed message from A to B carrying term 5 arrives later.
```

B and other followers aware of term 6 will **reject term-5 RPCs**, and A must step down once it learns of the higher term. A **no longer has authority to commit new entries** without a quorum in term 5.

### 16.1. Has Entry #20 Been Committed or Not?

One cannot answer from “A appended it” or “B once received it” alone. One must know whether the entry was committed under **term rules and majority** before A lost authority. In a three-node group A/B/C, if entry #20 was a current-term entry durably persisted on A and B and A verified commit conditions, it may have committed; if persisted only on A, it certainly lacked a quorum.

### 16.2. The New Leader Preserves Committed Entries

Election restrictions and log consistency ensure a new leader retains committed entries. **Uncommitted** entries may be replaced during reconciliation; applications must never treat “seen in one replica's log” as durable confirmation.

### 16.3. Stale-Leader Writes to External Systems

If A, in addition to calling Raft RPCs, sends `ReleaseSeat(X)` to a service **outside the replicated state machine** that does not verify terms or tokens, it can cause a delayed side effect after C has already become leader.

Solutions may require **monotonic fencing tokens** issued by an authoritative system and **atomically checked by the destination** to reject stale tokens, or moving side effects behind a committed log/outbox mechanism.

## 17. Term, Epoch, Generation, and Fencing Tokens

Distributed systems use **logical generation numbers** to distinguish old and new coordination authority.

### 17.1. Raft Terms

Terms advance across elections. A voter never grants two votes to two different candidates in the same term, and any node learning of a higher term updates its state.

### 17.2. Fencing Tokens

For resources outside Raft, a token **monotonically increasing on each authority grant** can be attached to requests:

```text
Old worker: token=41 -> WriteObject
New worker: token=42 -> WriteObject

Storage has recorded latest generation = 42:
   rejects WriteObject(token=41)
```

The write target must **compare and update the highest token atomically**. Merely logging a token in a message while storage ignores it does not establish fencing.

### 17.3. Terms Do Not Automatically Replace Tokens at Every Backend

Not every external API understands Raft terms. If a backend accepts plain file writes or un-versioned HTTP requests without fencing, a correct Raft election **does not directly stop** an old leader from calling that API.

### 17.4. Leases Require Timing Assumptions

A **lease** granting authority for a finite duration can reduce coordination for certain operations; however, correctness depends on how leases are issued and revoked, clock drift or timing bounds, network delays, and potential process pauses.

Do not equate “the leader's lease has not expired by its local clock” with “unconditional write authority.” When guarding against stale holders, **quorums/fencing and resource-side checks** generally matter more than relying purely on timeouts.

## 18. Preserving the Log: Prefixes and Update Ordering

A replicated log system strives to ensure replicas commit **the same order**:

```text
Committed log:
  1: CreateCourse
  2: Enroll(X)
  3: Enroll(Y)

Replica A applied: [1,2,3]
Replica B applied: [1,2]
Replica C applied: [1,2,3]
```

Under protocol-compliant operation, B may **lag behind**, but it must never apply a **different command at index 2** as committed.

### 18.1. Prefix Consistency

With the same committed prefix, nodes apply entries in a deterministic order. This does not mean all nodes are **always** at the exact same `lastApplied` in real time.

### 18.2. Log Order Differs from Network Arrival Order

Two clients X and Y send concurrently:

```text
Client X send Enroll(X) at 10:00:00.010
Client Y send Enroll(Y) at 10:00:00.011
```

There is no general requirement that command X **must** precede Y in the log merely because timestamps from two different clients say so. The leader may receive Y first due to the network. One must define the **actual ordering contract** (such as linearizability for non-overlapping operations) rather than treating two machines' wall clocks as a global total order.

### 18.3. Same Index and Term Must Refer to the Same Entry

A replica must never independently create an entry with the **same index and same term but a different command** when all nodes obey Raft's leader-append-only rule. This is one of the conditions supporting the Log Matching Property.

### 18.4. Uncommitted Logs May Diverge

In flaky networks, followers can hold **different uncommitted tails**. Raft reconciles tails once a new leader is elected. Never use a single follower's raw log as a source for emitting “approved” business events without proof of commit.

## 19. Why Does Leader Election Need a Randomized Election Timeout?

If every follower used an election timeout of exactly 100 ms and simultaneously missed heartbeats, they could **all become candidates at once**, each voting for itself and requesting votes from the others. If none reaches a majority, the election must retry.

Raft typically uses a **randomized election timeout** to lower the probability of nodes starting elections at the same time.

### 19.1. Election Timeout Is Not Exact Fault Detection Time

A follower's timeout may expire due to:

- Leader crash.
- Network dropping heartbeats.
- Leader experiencing a GC pause.
- Slow disk I/O or CPU throttling on the process.
- A timeout configured too small relative to actual latency.

Therefore, an election timeout is **failure suspicion**, not proof of a crash.

### 19.2. Timer Too Short

This can cause:

- Continuous elections.
- Rapid term growth.
- Healthy leaders being replaced.
- Increased write latency due to time lost stabilizing a leader.

### 19.3. Timer Too Long

When the leader actually dies, the group waits longer before re-electing, increasing **failover latency**. Timers must be tuned to network latency, load, jitter, durability cost, and infrastructure traits—never copy one default number as universal for every cluster.

### 19.4. Pre-Vote

Some Raft implementations support **pre-vote** so an isolated or restarting node does not increment its term and disrupt a cluster that already has a healthy leader just because it missed heartbeats. Pre-vote is an **implementation extension**, not required by every basic description of Raft.

## 20. Heartbeats Alone Do Not Prove a Read Is Up-to-Date

A heartbeat is conceptually an empty `AppendEntries` used to maintain leader–follower authority and propagate `leaderCommit`. However, **a node that has just received a heartbeat** does not automatically meet the requirements to serve a **linearizable read**:

- It might be a follower that has not applied up to `commitIndex` yet.
- An old leader might still believe it holds authority.
- A read request might be processed before receiving news of a higher term.

### 20.1. Leader Reads with Quorum/ReadIndex

One approach in real Raft systems is for the leader to use **ReadIndex/quorum confirmation** to confirm its current leadership, and then ensure its state machine has applied through the required index before returning the result.

In the original Raft design for read-only queries, the leader also needs to **have committed at least one entry from its current term** before using certain linearizable read procedures; merely “being in a new term” is not automatically enough.

### 20.2. Follower Reads

Follower reads without an additional protocol can be **stale**. A system may support follower reads with a **read index**, **lease**, or bounded-staleness contract, but it must state the conditions explicitly; do not slap “replicated” onto reads to claim linearizability.

### 20.3. Freshness and Latency

| Read Type | Cost Profile | Guarantees to Specify |
| --- | --- | --- |
| Leader read from local memory only | Cheap, but can be stale if leadership was lost | Not linearizable without verification |
| ReadIndex / quorum check | Needs coordination, may wait on majority | Can serve linearizable reads under protocol conditions |
| Follower local read | Usually minimal coordination | Can be stale |
| Lease-based read | Can save round trips under safe conditions | Depends on lease/timing assumptions |
| Bounded-staleness read | Permits bounded staleness per contract | Must measure and enforce the actual bound |

## 21. Log Commit and Durability: RAM Is Not a Permanent Promise

Quorum replication assumes replicas acknowledge entries according to the **durability requirements** of the protocol and implementation.

### 21.1. Crash After ACK Before fsync

```text
Leader A receives ACK from follower B:
  "appended" in RAM, not yet persisted durably.

A commits based on that imagined majority.
A and B both crash, losing RAM.

After restart, the entry may vanish.
```

If a system aims to guarantee that **committed entries survive crashes** within its fault model, it must enforce persistence and corresponding **ACK semantics**. Never treat a socket reply meaning “bytes received” as proof that a log entry was durably stored.

### 21.2. Persist Term and votedFor Before Replying

If a voter replies `voteGranted=true` and crashes before writing `votedFor`, upon restart it could vote for a different candidate **in the same term**, breaking the “at most one vote per voter per term” argument.

### 21.3. WAL, Checksums, and Recovery

An implementation may use a **write-ahead log, checksums, fsync, and torn-write-detectable record formats**, along with state machine snapshots. Details depend on the storage engine; never assume a successful `write()` syscall means durable after power loss.

### 21.4. Fault Domains

Three replicas on the same physical disk, the same host, or the same power source can **all die from a single common failure**. A 2/3 node quorum does not survive losing an entire rack or availability zone unless placement satisfies the required failure boundaries.

### 21.5. Durability Does Not Replace Backups

Consensus helps a group of replicas make consistent decisions within a fault model. If an operator accidentally deletes data and that delete command is committed, it will be replicated to every node. **Backups, point-in-time recovery, audits, and access controls** remain essential.

## 22. Update Ordering: Arrival Order, Log Order, and Causal Order

In distributed systems, we must distinguish several notions of “before–after.”

### 22.1. Arrival Order at Each Node

Suppose client X sends command `A`, and client Y sends `B`:

```text
Node 1 receives: A then B
Node 2 receives: B then A
```

The network does not guarantee every node sees independent messages in the same order. Never apply each replica's local arrival order if identical state is required.

### 22.2. Total Order Chosen by the Log

Once the log is committed:

```text
Index 11: B
Index 12: A
```

Every replica applying the same prefix must execute `B` before `A`, even if one replica **heard about A first**.

### 22.3. Causal Order

If operation B is created **after a client observed the result of A**, we have the causal relation **A happens-before B**. If A and B are independent, they can be causally **concurrent**.

Consensus on a replicated log selects a **total order for entries**, including choosing an order among many operations that have no causal relationship. That specific total order **must not be inferred from each client's wall-clock timestamp**.

### 22.4. Protecting Observed Order per Contract

If an application promises **linearizable operations**, an operation B that starts after A has completed for the client cannot appear before A in the linear history of that object/consistency point. However, two **overlapping** operations in time may be linearized in either valid order.

## 23. Lamport Clocks: Representing Partial Event Order

A **Lamport logical clock** assigns logical numbers to events:

1. Before a local event, increment the clock.
2. When sending a message, attach the clock value.
3. When receiving a message with clock `t`, update `clock=max(clock,t)+1`.

If `a → b` under the happens-before relation, we have:

\[
L(a)<L(b).
\]

**The converse does not hold:** `L(a)<L(b)` does not prove `a→b`.

### 23.1. Example

```text
Node A: event a, L=3 ----message(L=3)---> Node B
Node B: receives message when local clock=8
Node B: L=max(8,3)+1=9
```

Receiving the message creates a causal edge from `a` to the receive event at B, so the clock advances in the right direction.

### 23.2. Total Ordering with Clock and Node ID

One can form a deterministic tie-broken order by comparing pairs `(LamportClock, nodeID)`, yet **this alone does not achieve consensus** when messages are delayed or nodes fail and nodes decide independently. A sorting total order differs from a **durably agreed and committed order**.

### 23.3. Vector Clocks

Vector clocks can help determine causality and concurrency in some systems with a tracked node set. They incur metadata cost and complexity when membership changes; **they do not replace replicated log consensus**.

## 24. Linearizability, Serializability, and Sequential Consistency

Three concepts are frequently confused even though they answer different questions.

### 24.1. Linearizability

For operations on an object or service, **linearizability** requires each operation to appear as if it executed atomically at a single point between its invocation and its completion, while respecting the real-time order of non-overlapping operations.

Example:

```text
Client A: Write(x=5) --- ACK
                              Client B: Read(x) -> ?
```

If A's write completed before B started reading, a linearizable service cannot return an **old value** assuming no other intervening write occurred.

### 24.2. Serializability

**Serializability** of database transactions requires the outcome to be equivalent to some serial execution order of the transactions, yet in its standard definition **it does not require that order to always respect real-time** between non-overlapping transactions. **Strict serializability** combines serializability with real-time constraints.

### 24.3. Sequential Consistency

**Sequential consistency** yields a schedule in which operations can be viewed as executing in a single sequential order preserving **each client/process's program order**. It does **not** require preserving every real-time order across different clients.

### 24.4. Comparison Table

| Model | Core Condition | Caveat |
| --- | --- | --- |
| **Total order log** | Committed entries share the same order | Does not itself verify read paths or real-time ordering |
| **Sequential consistency** | One global order preserving program order | May disregard real-time order across clients |
| **Linearizability** | Each operation has a linearization point and respects real-time | Requires protocol-compliant read/write paths |
| **Serializability** | Transactions are equivalent to some serial schedule | Not automatically strict serializability |
| **Strict serializability** | Serializability + real-time constraints | Requires sufficiently strong protocols/execution |
| **Eventual consistency** | Under stable conditions with no new updates, replicas eventually converge per contract | Does not promise reading the latest value immediately |

### 24.5. Having Consensus Does Not Make Every API Linearizable

A service using Raft for writes while serving reads from followers **without freshness checks** can return stale state. Hence one must evaluate **the entire path—writes, commit, apply, and reads**—not just the backend consensus algorithm.

## 25. Consensus Does Not Automatically Guarantee Business-Level Exactly-Once

Suppose a client sends:

```text
Request ID: 9f2a
Command: AwardPoints(student=X, +10)
```

The leader commits the command at index 21, but **the response is lost**. The client retries against a new leader. If the new leader sees it only as a brand-new command and appends index 22, the learner may be awarded **20 points**.

### 25.1. Consensus on Two Entries Can Still Be Completely Correct

Log:

```text
Index 21: AwardPoints(X,+10)
Index 22: AwardPoints(X,+10)
```

If every replica applies both identically, **consensus is still completely right**: two commands were decided in one order. The bug here is **failing to define that “these two requests are actually the same logical operation.”**

### 25.2. Deduplication by Request ID in the State Machine

One design:

```text
State:
  scores: map[student -> points]
  processed: map[requestID -> result]

Apply AwardPoints(requestID, student, delta):
  if requestID in processed:
      return processed[requestID]
  score[student] += delta
  processed[requestID] = new_score
  return new_score
```

**`processed` must be part of the replicated state/snapshot** so every replica replaying the same commands produces the same outcome and does not lose dedup state across leader failovers.

### 25.3. Lifecycle of the Deduplication Table

You cannot retain every request ID forever without a policy. When pruning old IDs, you must define a **retry window / session sequence number, retention period for results, and safeguards so a client cannot retry an expired request outside the window as an unrecognized operation**.

### 25.4. “Exactly Once” Needs a Scope

In systems with retries, network timeouts, and external side effects, you must specify **exactly once for what**: a committed entry, a state machine transition, an email, or a payment transfer. Raft **does not automatically** provide exactly-once delivery or exactly-once external side effects.

## 26. The FLP Theorem: Progress Limits in Asynchronous Systems

The **Fischer–Lynch–Paterson (FLP)** theorem states that in a model with **deterministic consensus, a completely asynchronous network, and even a single node that can crash**: no algorithm guarantees **both safety and guaranteed termination in every valid execution schedule** under those assumptions.

### 26.1. What FLP Does Not Say

FLP does **not** say all consensus algorithms are useless, nor that “consistent distributed systems cannot exist,” nor does it forbid progress under typical network conditions.

It says one cannot have an **unconditional decision guarantee for every adversarial asynchronous schedule** in that model.

### 26.2. What Do Real Protocols Do?

Real algorithms and systems use:

- Timeouts and practical failure detectors.
- Randomized elections and backoff.
- Assumptions of **partial synchrony / eventual stability** to make progress once the network stabilizes sufficiently.
- Quorums to preserve safety when some nodes are unavailable.

Raft may **temporarily stop committing** during repeated elections or quorum loss, yet still protects safety within its model even without progress.

### 26.3. Do Not Treat a Timeout as Absolute Proof

If a node responds slowly, one cannot perfectly distinguish “it crashed” from “the network is extremely slow” merely by waiting a finite time in a purely asynchronous network. That is why quorums and terms are needed instead of electing a leader after **a single missed heartbeat**.

## 27. CAP: Trade-Offs Under Network Partitions

**CAP** addresses the relationship between consistency and availability choices in a partitioned distributed system model, with strict formal definitions for each property.

### 27.1. C and A in CAP Are Not Everyday Informal Meanings

- **Consistency (C):** typically understood as **linearizability** of registers/operations in the standard CAP formulation, not “the database has CHECK constraints” or “all replicas eventually match.”
- **Availability (A):** every request reaching a non-failing node under the model's conditions must **receive a response** per the specification, not simply “99.9% dashboard uptime.”
- **Partition tolerance (P):** the system endures scenarios where messages between network segments are dropped or arbitrarily delayed during a partition.

### 27.2. Reading a Concrete Scenario

A five-voter group splits 3–2. If both sides allowed conflicting writes to **commit independently** so both always return success, the system could violate linearizability once reconnected.

A quorum-based service enforcing strong consistency typically lets the three-voter side continue while quorum holds, and has the two-voter side **reject or stall new writes**. It chooses decision safety over availability for every request in every partition.

### 27.3. CAP Is Not a Mechanical “Pick Two of Three” Switch

Real systems also involve trade-offs in latency, replica lag, lock scope, failover time, read/write workloads, and graceful degradation modes. **Do not use “CP/AP” labels as a substitute for specifying API behavior during a partition.**

### 27.4. What About When There Is No Partition?

CAP alone does not explain everyday high-latency behavior. Analyzing normal operation requires modeling **replication lag, queues, synchronous quorums, network RTT, consensus batching, and data load**.

## 28. Raft and Paxos: Same Goal, Different Organization

**Paxos** is a family of consensus algorithms allowing a group of acceptors to decide a value without choosing two conflicting values, using proposal numbers and intersecting quorums. **Multi-Paxos** extends this to multiple log slots, often leveraging a stable leader to avoid contention on every round.

**Raft** organizes leader election, log replication, and safety rules into a replicated log algorithm with terms, follower/candidate/leader roles, `AppendEntries`, and vote restrictions.

### 28.1. Paxos Very Briefly at an Intuitive Level

In classic single-decree Paxos:

1. A proposer sends `Prepare(n)` with proposal number n.
2. Acceptors reply promising not to accept lower-numbered proposals, along with the highest-numbered accepted proposal if any.
3. The proposer must propose a value matching the highest-numbered accepted proposal reported by the quorum; if none exists, it may choose a new value.
4. The proposer sends `Accept(n,value)`.
5. Once a quorum accepts that matching proposal/value, the value is **chosen** per protocol.

This is only a conceptual summary: persistence, retries, quorum membership, learners, and liveness details must all be handled thoroughly in real implementations.

### 28.2. Why Not Simply “Elect a Leader with Paxos”?

Paxos establishes a decision (or a sequence of decisions via variants), while electing and stabilizing a leader is a technique to improve liveness and throughput in Multi-Paxos. One can have leader election without safe consensus, and consensus without treating any single node as permanent leader.

### 28.3. Comparison

| Perspective | Raft | Paxos / Multi-Paxos |
| --- | --- | --- |
| Pedagogical abstraction | Replicated log with terms/leaders | Consensus on proposals, extended across slots |
| Normal-case coordination | Single leader for the log | Multi-Paxos commonly uses a stable leader |
| Safety mechanisms | Vote restriction, Log Matching, Leader Completeness, quorums | Promises, proposal numbers, accepted values, quorums |
| Reconfiguration | Safe membership change mechanisms | Requires config/slot membership mechanisms per variant |
| Implementation evolution | Many variants in real systems | Many variants and application-specific optimizations |
| Takeaway | Not unconditionally “better” | Not “only for theory” |

**Raft's rules cannot be mechanically swapped into Paxos's rules**; for example, proposal number/value selection in Paxos and term/log matching in Raft are designed to satisfy their own distinct safety proofs.

## 29. The Byzantine Model and Why “Majority” Changes

Standard Raft handles **crash faults**: nodes can die or slow down, but do not intentionally violate the protocol. A Byzantine node can sign conflicting messages, lie about its log, forge ACKs, or send different information to two peers.

### 29.1. One Number Does Not Apply to Every Fault Model

In a classic Byzantine agreement model with partial synchrony and appropriate authentication, a common configuration requires **N≥3f+1** replicas to tolerate f Byzantine faults, using **quorum/commit certificates** per protocol. This is **not a universal formula for every BFT protocol** under all assumptions.

For instance, BFT typically uses quorums larger than a crash-fault majority so that intersections contain enough **non-Byzantine** nodes for the safety proof.

### 29.2. TLS Does Not Turn Crash-Fault Raft into BFT

TLS/mTLS authenticates transport channels and node identity, yet a compromised legitimate node can still **send forged messages under its valid issued identity**. Authentication is **not** Byzantine behavior control.

### 29.3. Choose the Fault Model Based on Reality

An internal service cluster operated by one organization may accept a crash-fault model with strong trust boundaries and auditing; a multi-organization network lacking mutual trust may need a different model. **Do not pick N=3f+1 just to “be safer” without running an actual BFT protocol.**

## 30. Membership Changes: Safely Changing Voters Is Not Just Editing a List

Suppose a group initially has voters `{A,B,C}` and wants to transition to `{C,D,E}`.

The old quorum size is 2; the new quorum size is 2. An old quorum `{A,B}` and a new quorum `{D,E}` **do not intersect**.

If both configurations were used to decide entries **concurrently without a transition protocol**, two groups could elect conflicting leaders or commit conflicting entries.

### 30.1. Joint Consensus in Raft

One Raft approach is **joint consensus**, transitioning through a joint configuration in which committing during the transition requires **quorums of both the old and new configurations** per protocol rules, before finalizing the new configuration.

```text
C_old = {A,B,C}
          |
          v
C_joint = quorum condition of C_old AND C_new
          |
          v
C_new = {C,D,E}
```

Intersection across phases prevents two disjoint configurations from simultaneously committing conflicting histories.

### 30.2. One-at-a-Time Variants

Some Raft implementations use a **single-voter-at-a-time** strategy under specific conditions and constraints. One cannot assume **any** arbitrary way of adding or removing a node is safe without following the engine's membership protocol.

### 30.3. Learners and Non-Voting Replicas

Many implementations provide **learners** that replicate the log without voting rights. A common workflow is:

1. Add a learner.
2. Let it catch up on the log.
3. Promote it to voter through a safe configuration procedure.
4. Remove the old voter once conditions are met.

**Learners must not count toward voter quorums** until a configuration change takes effect per protocol.

### 30.4. Adding a Node Does Not Immediately Increase Availability

Growing from 3 voters to 4 increases the quorum from 2 to 3; voter fault tolerance remains 1. Membership sizing must consider quorum math, failure domains, and transition risks.

### 30.5. Avoid Concurrent Configuration Changes

Two administrators modifying membership simultaneously without serializing config changes can break safety or leave the cluster hard to recover. **Configuration changes must also pass through a well-defined consensus procedure**, never by editing local config files on each node and hoping they converge.

## 31. Snapshots and Log Compaction

If a cluster processes millions of commands, storing and replaying **the entire log from day one** makes restarts, recovery, and disk usage grow without bound. A replicated state machine needs **snapshots** or a sound checkpoint/compaction mechanism.

### 31.1. What Is a Snapshot?

A snapshot can capture state machine state after applying every entry through a **lastIncludedIndex**:

```text
Snapshot:
  lastIncludedIndex = 10000
  lastIncludedTerm  = 37
  state             = state after entries 1..10000
  dedup_map         = request IDs/results not yet safe to forget
  config            = required membership info per protocol

Retained log:
  10001, 10002, ...
```

If the snapshot is created and persisted properly, a node can recover by **loading the snapshot and replaying the log after index 10000**.

### 31.2. A Snapshot Must Be Consistent with Its Index

If a snapshot claims “state through index 10000” while actually containing effects of entry 10001 or missing entry 9999, replay will produce divergent state. The snapshot must be a **consistent point-in-time image of the state machine and metadata** at that exact index.

### 31.3. Severely Lagging Followers Receive InstallSnapshot

When the leader has compacted old entries that a follower needs to catch up, the leader can send the snapshot via **InstallSnapshot** instead of retaining deleted log prefixes forever.

Once the follower installs the snapshot safely, the leader resumes replicating the log suffix per protocol.

### 31.4. Components That Must Not Be Omitted from Snapshots

If the state machine deduplicates by request ID, the snapshot must include that dedup state or a safe way to reconstruct it. If `processed_requests` is omitted while the committed balance is kept, an old request could grant points or charge money a second time after recovery.

### 31.5. Compaction Is Not Deleting Audit History

Snapshots serve **recovery of the replicated state machine**. Applications may still need a longer-lived **audit log or historical ledger** for dispute resolution or compliance. Compacting the consensus log **does not authorize deleting business audit trails**.

## 32. Crash Recovery: Persistent State and Write Ordering

Suppose node B crashes after receiving some entries:

```text
Before crash:
  currentTerm=7
  votedFor=C
  log persisted through index=120
  commitIndex in-memory=118
  applied state snapshot through index=110

After restart:
  Reload currentTerm, votedFor, and durable log
  Load state machine snapshot through index 110
  Re-sync leaderCommit / authoritative state
  Apply only committed entries not yet applied
```

### 32.1. Do Not Automatically Apply Every Log Entry After Restart

Indices 119–120 might be **uncommitted**; reloading and blindly applying everything on disk will corrupt state if a new leader replaces that tail. Recovery must determine the **committed/applicable boundary** per protocol.

### 32.2. Atomic Snapshot + Log Management

Writing snapshots, updating metadata markers, and trimming log prefixes/suffixes must avoid crashes leaving an **unrecoverable state or missing required entries**. Storage engines may use WALs, manifests, atomic rename/fsync, or transactional storage layouts.

### 32.3. Replacing a Failed Node Entirely

If a node loses all persistent state, bringing a clean node into the cluster normally requires **membership replacement and state sync** in a way that avoids two nodes sharing an identity or reusing stale votes/logs. Never simply copy a live node's data directory to another node and run two copies with the same ID.

### 32.4. Two Sources of Backup

Replication protects against certain **node failures**, whereas backups are needed to **recover from accidental deletions, state machine bugs, or cluster-wide incidents**. **RPO/RTO** are business recovery objectives and cannot be derived solely from q=majority.

## 33. One Consensus Log Does Not Span All Shards

Large systems commonly partition data:

```text
Shard course_id 1..1000       -> Raft group G1
Shard course_id 1001..2000    -> Raft group G2
Shard users                   -> Raft group G3
```

Each group has its **own leader, quorum, term, and log**. A committed entry at index 20 of G1 has no automatic global ordering relative to index 20 of G2.

### 33.1. Single-Group Ordering

Raft guarantees replicated log order within **a single consensus group**. If business logic only updates one course in G1, preserving invariants can be encapsulated inside G1's state machine or transactions.

### 33.2. Cross-Shard Operations

When moving a seat from a course in G1 to a course in G2, the two groups may commit independently:

```text
G1: ReleaseSeat(X) -> committed
G2: ReserveSeat(Y) -> timeout / unknown status
```

There is no **single unified log** to automatically guarantee atomicity across two shards. Depending on requirements, you need a distributed transaction protocol, sagas/compensation, or a data model that avoids cross-shard updates.

### 33.3. Two-Phase Commit Differs from Raft Consensus

**Two-phase commit (2PC)** is a commit coordination protocol across multiple participants: prepare, then decide commit/abort. It is **blocking** under certain failure models if the coordinator crashes while participants are prepared, unless additional recovery mechanisms or assumptions are present.

**Raft** solves **agreement/replication of decisions within one group**; it does not automatically turn 2PC into a multi-group transaction. A system may pair a **replicated coordinator** with 2PC to improve decision survivability, but must still define the end-to-end protocol.

### 33.4. Multi-Raft

A system can run many **Raft groups** across the same set of machines for different shards. This does not automatically create a total order across all system-wide data; it provides multiple **per-group local orderings** that must be coordinated for cross-group business logic.

## 34. Consensus Throughput and Latency

Quorums ensure safety but introduce costs:

- Sending messages to followers.
- Persisting logs on nodes.
- Waiting for quorum ACKs and applying state.
- Re-electing leaders when necessary.
- Transferring logs/snapshots to lagging followers.

### 34.1. Quorums Can Be Governed by Slow Followers

In a 3-node group, the leader needs 2/3, so it can commit with one fast follower and ignore a slow one. In a 5-node group, the leader needs 3/5; if only one follower responds quickly, that is not enough for a quorum even if two others will respond eventually.

**Note:** the leader must **count itself only if its own persistent state meets the requirement**, and cannot count a slow peer simply because it sent a request.

### 34.2. Round-Trip Latency

With a stable leader, replicating and gathering quorum ACKs typically adds at least one **network round trip to the needed followers** onto the write path, alongside storage fsync and processing time.

There is no single millisecond figure for all clusters: latency depends on geographic distance, disk speed, batching, kernel/runtime behavior, congestion, and commit/ACK policy.

### 34.3. Batching

The leader can group multiple commands into a single replication batch to amortize network sends and fsyncs and raise throughput, though individual requests may **wait for the batch**, increasing tail latency or buffer size.

### 34.4. Pipelining

Some implementations allow multiple *in-flight* `AppendEntries` RPCs to followers to utilize bandwidth/RTT. Correctness requires preserving **ordering, `matchIndex`/`nextIndex`, backpressure, and recovery** when responses arrive out of order.

### 34.5. Leader Hotspot

If all writes for a group funnel through its leader, the leader can become a CPU, network, or storage hotspot. Sharding or optimizing state machine and log processing can help, though adding groups also increases **metadata, elections, compaction, and cross-shard complexity**.

### 34.6. Tail Latency and Elections

A cluster with 10 ms median write latency can still see 2-second p99 spikes from GC pauses, leader elections, disk stalls, or packet loss. Measure **p50/p95/p99, commit latency, leader changes, and timeout rates**, not just throughput.

## 35. Securing Consensus Messages

Crash-fault consensus assumes nodes follow the protocol; real systems must still **block spoofed nodes, message tampering, and unauthorized access** at the deployment layer.

### 35.1. Identity and Channels

Clusters typically need:

- Node identity authentication, such as mTLS with an internal CA.
- Restricting connection and proposal permissions to valid membership.
- Protecting private keys, credentials, and rotation.
- Auditing membership changes, snapshot restores, and forced recoveries.
- Authenticating client requests and authorizing commands before commit.

### 35.2. mTLS Is Not BFT

A compromised node holding a valid private key can still craft malicious messages. TLS authenticates **transport channels and identity**; it does not turn crash-fault Raft into a Byzantine-tolerant algorithm.

### 35.3. Replays and Messages from Old Terms

Stale messages must be handled according to **term, log index, identity, membership, session, and state machine rules**, not merely accepted because they arrived over TLS. RPCs may be legitimately retransmitted on timeout; servers must handle duplicates per protocol.

### 35.4. Privileged Administrative Operations

Operations such as **forcing a leader, forcing a quorum reset, or replacing a data directory** can violate safety if they bypass consensus procedures. Never treat them as routine day-to-day operations equivalent to restarting a process.

## 36. Python: Computing Majorities and Checking Quorum Intersection

The snippet below **performs set and arithmetic calculations only**; it sends no network messages and executes no consensus.

```python
from itertools import combinations
from typing import Iterable


def majority_size(voters: int) -> int:
    if voters < 1:
        raise ValueError("Need at least one voter")
    return voters // 2 + 1


def tolerable_unavailable_voters(voters: int) -> int:
    return voters - majority_size(voters)


def majorities(voters: Iterable[str]) -> list[frozenset[str]]:
    ids = tuple(voters)
    if len(set(ids)) != len(ids):
        raise ValueError("Voter IDs must be distinct")
    q = majority_size(len(ids))
    result: list[frozenset[str]] = []
    for size in range(q, len(ids) + 1):
        for chosen in combinations(ids, size):
            result.append(frozenset(chosen))
    return result


assert majority_size(3) == 2
assert majority_size(5) == 3
assert tolerable_unavailable_voters(4) == 1

quorums = majorities(("A", "B", "C", "D", "E"))
assert all(left & right for left in quorums for right in quorums)
```

### 36.1. Quorum Intersection Is Only One Piece of Safety

The final assertion verifies that **every pair of majorities shares at least one node**. However, this program has no logs, terms, persistence, networking, or election restrictions. It **does not prove a real system can commit upon receiving any majority of ACKs**.

### 36.2. Complexity

`majority_size` is O(1). `majorities` enumerates **a huge number of subsets**, growing exponentially with N. Use it only for illustrating **small groups**, never to generate all quorums for thousands of nodes in production code.

### 36.3. Checking Partitions

```python
voters = {"A", "B", "C", "D", "E"}
part1 = {"A", "B", "C"}
part2 = {"D", "E"}

assert len(part1) >= majority_size(len(voters))
assert len(part2) < majority_size(len(voters))
assert part1.isdisjoint(part2)
```

This result tells us **partition 1 has enough voters in count**, not that it already has a leader, holds the latest log, or has healthy storage on every node.

## 37. Python: Deterministic State Machine and Deduplication Model

This example simulates **applying previously decided entries**. It does **not** perform elections, quorums, commits, or networking.

```python
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Enroll:
    request_id: str
    course_id: int
    student_id: int


@dataclass
class CourseState:
    capacity: dict[int, int] = field(default_factory=dict)
    students: dict[int, set[int]] = field(default_factory=dict)
    processed: dict[str, tuple[Enroll, str]] = field(default_factory=dict)

    def apply(self, command: Enroll) -> str:
        previous = self.processed.get(command.request_id)
        if previous is not None:
            old_command, old_result = previous
            if old_command != command:
                return "REQUEST_ID_CONFLICT"
            return old_result

        roster = self.students.setdefault(command.course_id, set())
        if command.course_id not in self.capacity:
            result = "NOT_FOUND"
        elif command.student_id in roster:
            result = "ALREADY_ENROLLED"
        elif len(roster) >= self.capacity[command.course_id]:
            result = "FULL"
        else:
            roster.add(command.student_id)
            result = "SUCCESS"

        self.processed[command.request_id] = (command, result)
        return result


commands = [
    Enroll("r1", 42, 100),
    Enroll("r2", 42, 200),
    Enroll("r1", 42, 100),  # Retry same command
]

def replay(commands: list[Enroll]) -> tuple[CourseState, list[str]]:
    state = CourseState(capacity={42: 1})
    results = [state.apply(command) for command in commands]
    return state, results


state_a, answers_a = replay(commands)
state_b, answers_b = replay(commands)

assert answers_a == ["SUCCESS", "FULL", "SUCCESS"]
assert answers_b == answers_a
assert state_a.students == state_b.students == {42: {100}}
```

### 37.1. Why Does a Retry Return SUCCESS Again?

`r1` was decided and applied earlier. Upon seeing the exact same request ID and payload, the state machine returns the **recorded outcome** instead of incrementing enrollment again.

### 37.2. Why Must a Duplicate Request ID with a Different Payload Error?

Two different operations reusing one ID must not be treated as the same command. Returning `REQUEST_ID_CONFLICT` prevents returning an old request's outcome for a different request.

### 37.3. Command Order Still Decides Who Wins

If `r1` and `r2` are swapped in the log, student 200 would be accepted first. Consensus **chooses the order**, and the state machine **enforces remaining seat invariants**. Without a shared execution order, replicas could produce different winners.

### 37.4. Caveats About the Model

This function assumes the log is already committed, snapshots capture `capacity/students/processed`, and all replicas run the same data and code. It does not handle crashes, terms, storage, or `CreateCourse` commands; **do not use it as a real Raft implementation**.

## 38. Python: Up-to-Date Vote Rule (Simulation)

A small comparison helper to reinforce the election restriction:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class LogTail:
    last_term: int
    last_index: int


def candidate_is_up_to_date(
    candidate: LogTail,
    local: LogTail,
) -> bool:
    return (
        candidate.last_term,
        candidate.last_index,
    ) >= (
        local.last_term,
        local.last_index,
    )


assert candidate_is_up_to_date(
    LogTail(4, 8), LogTail(3, 20)
)
assert not candidate_is_up_to_date(
    LogTail(3, 20), LogTail(4, 8)
)
assert candidate_is_up_to_date(
    LogTail(4, 9), LogTail(4, 8)
)
```

**This checks only one condition** of `RequestVote`. It does **not** check RPC terms, `votedFor`, persistence, membership, timers, or networking; this function cannot be used to elect a real leader.

## 39. Case Study: Consensus for Progress and Course Enrollment

The learning platform consists of:

```text
Student clients
       |
       v
API gateway --request routing--> Replicated course service
                                     |
                          Raft group 3 voters
                          A (leader), B, C
                                     |
                          Course state machine
                          capacity, roster, request IDs
                                     |
                          Audit/outbox --> event consumers
```

Business goals:

1. Each course has a maximum learner count of `capacity`.
2. Each learner can enroll **once** under this data model.
3. Once `SUCCESS` is returned, the request's outcome has been committed per protocol.
4. Retrying after a timeout does not create a duplicate enrollment.
5. A single node crash must not lose confirmed outcomes within the defined fault model.

### 39.1. Normal Flow

```text
Cluster = {A,B,C}, A leader term 8, quorum=2.
Capacity(course=42)=1.

Client X -> A: Enroll(req=RX, student=X, course=42)
A appends log index 70 term 8.
A and B persist index 70; C lags.
A commits index 70 (current term, 2/3 majority).
State machine applies RX: SUCCESS; roster={X}.
A returns SUCCESS to X.
```

**All content above is a hypothetical scenario.** It is not a benchmark or output measured on a live cluster.

### 39.2. Y Sends a Request While C Has Not Caught Up

```text
Client Y -> A: Enroll(req=RY, student=Y, course=42)
A appends index 71 term 8, replicates to B.
Entry 71 commits, applies after index 70 -> FULL.
A returns FULL to Y.
```

There is no need to wait for C once quorum is satisfied. When C recovers, it receives entries in order and applies `RX` before `RY`, arriving at the same roster.

### 39.3. A Crashes After Commit, Before ACK

```text
RX is committed at index 70 on A+B.
A crashes before sending SUCCESS.
Client X does not know the outcome.
B/C elect a new leader once quorum forms, if log conditions are met.
Client X retries with the same request_id=RX.
```

The new leader must preserve the committed entry under Leader Completeness. **A state machine that deduplicates `RX`** can return `SUCCESS` again without taking a second seat.

If the application fails to store `request_id`/outcome inside replicated state, the consensus log stays right while business logic may **process the request twice**.

### 39.4. A Loses Quorum Without Crashing

```text
A is isolated.
B and C remain connected, holding 2/3 quorum.
B/C elect a new leader when vote/log conditions allow.
A still receives requests but cannot form a new quorum.
```

A may return **not leader / unavailable / timeout** for new requests, or continue believing it is the old leader until learning of a higher term; it **must not commit** new entries without a protocol quorum.

### 39.5. Avoiding “Email Sent While Transaction Is Still Pending”

The application must not send a confirmation email as soon as the leader **merely appends an uncommitted entry**. One design:

1. The replicated state machine commits and applies the enrollment.
2. Record the **notification intent** in replicated state or an appropriate outbox.
3. A relay processes notifications after the durable decision.
4. Consumers guard against duplicate sends as far as possible via idempotency/reconciliation.

Sending an email is an external side effect; do not assume Raft rolls back an email if an entry later fails to commit.

### 39.6. Extending the “Course Full” Rules

If the system also supports:

- Unenrollment / cancellation.
- Waitlist registration.
- Learner priority rules.
- Changing course capacity.
- Transferring seats between courses.

then the state machine needs additional commands and invariants. For instance, `Cancel(X)` must decrement seats **once**, while a subsequent `Enroll(X)` after cancellation cannot automatically be treated as the “same request” if it carries a new ID and business rules allow re-enrollment.

### 39.7. Do Not Confuse Consensus with Admission Fairness

A leader may choose an order for two overlapping requests that **does not match wall-clock timestamps on client machines**. If the business promises special fairness rules (such as a verified booking queue order), those rules must be **encoded into consensus-agreed data and logic**, rather than relying on which TCP connection arrived first.

## 40. Diagnosing a Raft Cluster That Lost Write Capability

Suppose the API starts returning `503 Service Unavailable` for writes while several nodes remain up. A general runbook:

### 40.1. Step 1 — Determine Scope

- Which cluster/group is impacted?
- Multiple Raft groups or just one shard?
- How many **actual voters** exist, and what is the quorum under the **active membership**?
- Are clients hitting the leader, followers, or a proxy?
- Are reads failing too, or only linearizable writes?

### 40.2. Step 2 — Observe Elections

- Current leader ID and term on each node (note measurement timestamps).
- Rate of term increments and leader changes.
- Election timeouts, failed votes, and split votes.
- Are any followers experiencing CPU/GC pauses or flaky networking?
- Did any leader receive a **higher-term** message and step down?

Do not treat a single snapshot saying “A is leader” as proof that the entire cluster **simultaneously** recognizes A in one consistent term.

### 40.3. Step 3 — Verify Quorum

For N=5, q=3. If only two voters can reliably exchange durable RPCs, the cluster **cannot commit new log entries**. Check network connectivity, membership, identities, and storage health on each voter.

**Never “quick-fix” by editing local files to lower quorum** outside the system's official recovery procedures, as that can create a new history conflicting with the committed log.

### 40.4. Step 4 — Compare Indices

Inspect according to the engine's documentation:

- `lastLogIndex` and `lastLogTerm`.
- `commitIndex` and `lastApplied`.
- `matchIndex` / `nextIndex` from leader to followers if available.
- Follower lag, fsync latency, and storage errors.
- Snapshot transfer and compaction progress.

A follower with a high `lastLogIndex` from uncommitted entries is **not necessarily more up-to-date under the election restriction** than a follower with a higher `lastLogTerm`.

### 40.5. Step 5 — Preserve Data

Before replacing nodes or restoring snapshots:

1. Identify which entries are **committed**.
2. Verify storage and snapshot durability.
3. Back up or capture node state per system procedures.
4. Never wipe or overwrite multiple voters' data simultaneously.
5. Introduce replacement nodes using the supported membership protocol.

### 40.6. Step 6 — Post-Recovery Verification

Once quorum is restored and a leader stabilizes:

- New writes **commit and return accurate outcomes**.
- No acknowledged entries are lost.
- Followers steadily catch up on `commitIndex`/apply.
- No election storms or excessive fsync/timeout errors occur.
- Client retries do not cause duplicate effects.
- Snapshots, backups, and quota/capacity monitoring remain operational.

## 41. Fault Injection and Consensus Safety Testing

Never intentionally break a production cluster. Testing should run in an **isolated environment**, simulator, or formal verification model with non-sensitive data.

### 41.1. Schedules to Test

| Scenario | Correct Behavior to Observe |
| --- | --- |
| Leader crashes before append | Must never ACK commit for a nonexistent entry |
| Leader crashes after local append, before quorum | Undecided entry may be discarded; must never falsely ACK |
| Leader crashes after quorum commit, before client ACK | Retry does not repeat business side effects |
| Follower receives old-term `AppendEntries` | Rejected per term rules |
| Two candidates in the same term | Two majority leaders cannot both be validly elected |
| Delayed `RequestVote` message arrives late | Does not violate `currentTerm`/`votedFor` rules |
| Follower has a long log with an older last term | Votes based on `lastLogTerm` before `lastLogIndex` |
| Follower log has a conflicting suffix | Reconciles without losing the committed prefix |
| Cluster splits 3–2 (N=5) | Only the quorum side can commit new entries |
| Minority attempts to serve a linearizable read | Must follow a valid read protocol or reject / serve labeled stale read |
| Node restarts after voting | Cannot vote for two leaders in the same term by forgetting vote |
| Node recovers from snapshot | Restores state/dedup at exact index and replays suffix |
| Membership change during partition | Two disjoint configs cannot both commit |
| Disk fsync fails | Never reports a false durable ACK |
| Duplicate client request | Dedup/outcome stays stable per request ID |
| External backend receives stale-leader action | Rejected via fencing token/authority check if required |

### 41.2. What to Assert

Do not measure only “a leader appears after X seconds”:

- **Election Safety:** at most one leader is validly elected in a given term.
- **Log Matching:** same index and term imply matching prefixes.
- **Leader Completeness:** committed entries exist in all future leaders.
- **State Machine Safety:** no two replicas apply different commands at the same committed index.
- **Application invariants:** e.g., never exceed capacity, never double-award points.
- **Progress when conditions hold:** eventual election/commit after the network stabilizes with quorum, under stated assumptions.

### 41.3. Property-Based Testing and Model Checking

A small state machine can be modeled with **message reordering/drops/duplicates, crashes/restarts, and timers**. For production systems, formal specification and model checking techniques (such as TLA+-style specs) can help uncover rare schedules hard to reproduce with ordinary tests.

**Running 100 successful requests once does not prove an algorithm safe under all network schedules.** Likewise, a simulation test over a finite set of schedules is not a complete formal proof of the whole system.

### 41.4. Chaos Testing Does Not Replace Data Recoverability

When killing processes or partitioning networks in staging, inspect **durability, commit status, and client outcomes**; do not merely glance at a dashboard saying “service turned green again.” Testing must never delete data directories randomly without a recovery plan.

## 42. Common Misconceptions

| Misconception | Problem | Accurate Understanding |
| --- | --- | --- |
| Replicating to three copies always keeps them consistent | Lacks shared ordering and commit | Requires consensus protocol and correct state machine |
| Leader election automatically equals consensus | Leader may be stale or lack quorum | Requires terms, vote restrictions, replication, and commit |
| Missing heartbeats means the leader is dead | Could be slow network or partition | Failure suspicion, not proof |
| All nodes see the same messages in order | Networks reorder and drop packets | Committed log determines shared order |
| An entry in the log means it is committed | Might only be appended locally | Requires quorum + term rules |
| Any majority of ACKs suffices to commit | Term, config, log match, durability matter | Follow the exact protocol |
| Newly elected leader has the longest log index | Last term takes precedence | Compare `(lastTerm,lastIndex)` |
| Term is a real-time clock | Term is a logical generation | Never compare terms with wall-clock time |
| An old leader immediately knows it lost authority | It may remain isolated | Prevent commits via quorum/terms; fence external effects |
| Two nodes believing they are leader proves broken safety | They may be in different terms, one lacking quorum | Distinguish local belief from commit authority |
| Three nodes tolerate two failures | Quorum is 2/3 | Tolerates at most one unavailable voter |
| Four nodes tolerate two failures | Quorum is 3/4 | Tolerates at most one voter failure |
| Having quorum guarantees immediate progress | Elections may repeat or stall | Liveness needs stability/timing assumptions |
| Old-term entries on a majority can always commit directly | Raft has current-term commit rule | Commit a current-term entry to pull prior prefix |
| Follower received `leaderCommit`, so it has applied everything | Apply can lag | Track `lastApplied` |
| Faster machine deserves to become leader | Votes depend on term, log freshness, majority | Performance is not the sole election rule |
| Snapshots can omit the dedup map | Retries duplicate effects after recovery | Snapshot all required state |
| Disabling mTLS verification does not hurt safety | Spoofed nodes can inject RPCs | Identity and trust boundaries matter |
| mTLS turns Raft into BFT | Validly authenticated nodes can still behave Byzantine | Fault model must match reality |
| Single-shard consensus guarantees multi-shard transactions | Each group has its own log | Needs a cross-shard protocol |
| 2PC and Raft are the same thing | Transaction commit differs from replicated log decision | Can compose, not identical |
| Leader local reads are always linearizable | Leader may be stale | Use ReadIndex/quorum or valid lease |
| Follower reads are always fresh | Follower can lag | Specify read consistency |
| Log order must match client timestamps | Clocks skew; requests overlap | State real-time/causal contracts |
| Lamport timestamps alone achieve consensus | Provide logical clock/partial order only | Need agreement and commit |
| Serializability is always linearizability | Differs on real-time constraints | Distinguish transactions vs single operations |
| Raft guarantees no duplicate emails | Side effect outside state machine | Use outbox/idempotency |
| Client timeout means command did not commit | Response may drop after commit | Use request IDs and status queries |
| CAP means “pick any two freely” | C/A/P have specific meanings under partitions | Describe concrete behavior by scenario |
| FLP says consensus is impossible in practice | Limits guaranteed termination in async crash model | Safety and eventual progress with assumptions |
| Replicas on one host = three fault domains | Shared host failure kills all | Spread across independent failure domains |
| All nodes replicating commands equals sufficient backups | Accidental deletes replicate too | Maintain independent backup/PITR/audits |

## 43. Worked Practice Exercises

### Exercise 1 — Replication Is Not Consensus

**Prompt:** Three nodes keep three copies of a counter. A and B concurrently increment based on local values and replicate their copies to C. Why can one increment be lost?

**Solution:** A and B can both read 10 and both write 11; replication merely propagates the value 11 without **agreeing on the order of the two increment commands**. You need a state machine with an ordered log and additive command application.

### Exercise 2 — Defining Consensus

**Prompt:** Why isn't consensus simply picking the machine with the lowest IP address as leader?

**Solution:** A static ID rule does not guarantee **at most one machine has commit authority**, does not protect already committed entries, and fails under network partitions. You need terms, quorums, election/log safety, and durability.

### Exercise 3 — Safety vs. Liveness

**Prompt:** A cluster lacks a quorum and rejects new writes. Has it violated safety?

**Solution:** **No.** It may lose write **liveness/availability**, yet it preserves safety by refusing to decide entries without sufficient proof.

### Exercise 4 — 3-Voter Quorum

**Prompt:** With N=3 voters, how many votes are needed to elect a leader?

**Solution:** `q=⌊3/2⌋+1=2`. A candidate can count **its own vote** once it has voted per protocol.

### Exercise 5 — 5-Voter Quorum

**Prompt:** With N=5 voters, what is q, and how many voters can be unavailable while still reaching a majority?

**Solution:** `q=3`, and up to `5−3=2` voters can be unavailable, provided the remaining three voters can communicate and operate correctly.

### Exercise 6 — Quorums of 4 vs. 5

**Prompt:** Why doesn't a 4-voter group tolerate more voter failures than a 3-voter group?

**Solution:** N=4 requires 3/4, tolerating only 1 failure; N=3 requires 2/3, also tolerating 1 failure. A 5-voter group needs 3/5, which raises tolerance to 2.

### Exercise 7 — Quorum Intersection

**Prompt:** Prove there cannot be two disjoint subsets of size 3 inside a set of 5 voters.

**Solution:** Two disjoint sets of size 3 would total 6 distinct elements, exceeding 5; contradiction. Hence **any two majority quorums must intersect**.

### Exercise 8 — Is Intersection Alone Consensus?

**Prompt:** Two quorums intersect. Does that alone guarantee two conflicting logs cannot commit?

**Solution:** **No.** The protocol must also enforce **voting, term, log consistency, durability, and commit rules** so nodes in the intersection propagate safe state.

### Exercise 9 — 3–2 Partition

**Prompt:** A 5-voter cluster splits into 3 and 2. Which side can commit new commands under fixed membership?

**Solution:** Only the **3-voter** side can form a majority under the rules; the 2-voter side cannot commit. The 3-voter side must still satisfy election, log, and storage conditions.

### Exercise 10 — Stale Follower Read

**Prompt:** Follower C has not applied entry 10, while the leader has committed and applied entry 10. C returns the result as of entry 9 to a client. Can this be called a linearizable read?

**Solution:** Not by default. If the client reads after the write completed, returning an older version can **violate linearizability**. You need an appropriate ReadIndex/quorum/lease protocol or an explicit stale-read contract.

### Exercise 11 — Two Leaders Elected in One Term?

**Prompt:** With 5 voters, can two different candidates each collect 3 valid votes in the same term if each voter casts at most one vote?

**Solution:** **No.** Two 3-vote quorums intersect, so a voter in the intersection would have to vote for two candidates in the same term, violating the persistent voting rule.

### Exercise 12 — Two Leaders Believing They Are Right

**Prompt:** A believes it is leader in term 7 while isolated; B is elected leader in term 8. Does the existence of both beliefs alone prove a split-brain commit?

**Solution:** **No.** Local beliefs can lag; A lacks a quorum to commit new entries, while B holds the active term and quorum. One must inspect **committed decisions**, not just role labels.

### Exercise 13 — Up-to-Date Log Condition

**Prompt:** A has last tail (term=4,index=8), and B has (term=3,index=20). Under Raft, which log is more up-to-date?

**Solution:** **A**, because `lastLogTerm` is compared first and 4>3. Indices are only compared when last terms match.

### Exercise 14 — Index Tie-Breaker

**Prompt:** Two tails are (term=5,index=100) and (term=5,index=103). Which tail is more up-to-date under `RequestVote`?

**Solution:** The tail at index **103**, since the terms are equal and its index is higher.

### Exercise 15 — Voting After Crash

**Prompt:** A voter sends a vote for A in term 9 without persisting `votedFor`, crashes/restarts, and then votes for B in term 9. What is the risk?

**Solution:** The node cast **two votes in the same term**, breaking the election safety argument. `currentTerm`/`votedFor` must be persisted properly before replying.

### Exercise 16 — AppendEntries Prefix

**Prompt:** The leader sends entry index 8 with `prevLogIndex=7, prevLogTerm=4`; the follower has index 7 with term=3. Can it append right away?

**Solution:** **No.** The follower rejects because the prefix does not match; the leader adjusts `nextIndex` and retries to align properly.

### Exercise 17 — Overwriting Uncommitted Logs

**Prompt:** A follower holds an uncommitted entry X at index 20 from an old term. The new leader has entry Y at the same index in a newer term. Can X be deleted?

**Solution:** Yes, under reconciliation rules if X is **uncommitted** and the new leader's log is valid. **Never delete a committed prefix.**

### Exercise 18 — Append vs. Commit Milestones

**Prompt:** The leader writes an entry to its own disk, with no follower ACKs yet in a 3-voter cluster. Does it have a majority?

**Solution:** **No**; that is only 1/3. Never report committed from a local append alone.

### Exercise 19 — Current-Term Majority

**Prompt:** A current-term entry is durably stored on the leader and one follower in a 3-voter cluster, with matching prefix and protocol conditions met. Can it commit?

**Solution:** Yes, because 2/3 forms a quorum and the entry belongs to the leader's **current term**. The leader must hold valid replication proof and satisfy all protocol rules.

### Exercise 20 — Old-Term Entries

**Prompt:** A term-7 leader sees a term-5 entry on a majority. May it advance `commitIndex` **solely by counting replicas** in standard Raft?

**Solution:** **No.** Standard Raft advances `commitIndex` via majority counting only for **entries from the current term**; when a term-7 entry commits, preceding old-term entries in the prefix commit as well.

### Exercise 21 — commitIndex vs. lastApplied

**Prompt:** `commitIndex=50`, `lastApplied=47`. Can the replica immediately return the state machine outcome at index 50?

**Solution:** No, if the outcome requires applying through 50; it must still apply **48, 49, and 50 in exact order**. Commit and apply are distinct milestones.

### Exercise 22 — Receiving a Heartbeat

**Prompt:** A follower just received a current-term heartbeat. Does it necessarily hold and have applied every committed entry?

**Solution:** **No.** The follower may still be lagging or catching up on apply; one must check `leaderCommit`, the local log, and `lastApplied`.

### Exercise 23 — Non-Deterministic Commands

**Prompt:** A log entry is `AssignSeat(student, random())`, and each replica evaluates `random()` independently. What can happen?

**Solution:** Replicas can assign different seats despite identical logs. Either place the **decided seat ID** in the command or use a well-specified deterministic PRNG seeded identically.

### Exercise 24 — Quorums and Real-Time Order

**Prompt:** Client A receives an ACK for write X, and then client B starts a linearizable read. May the read return the old state prior to X, assuming no subsequent overwrite?

**Solution:** **No.** Linearizability must respect the real-time order of non-overlapping operations; the read must observe X or a valid newer state.

### Exercise 25 — Concurrent Operations

**Prompt:** Two clients send commands X and Y nearly simultaneously, with neither having received an ACK when the other began. Must the log order X before Y by local client timestamps?

**Solution:** No. They **overlap**, so the system may pick either valid order per protocol/logic, independent of client wall clocks.

### Exercise 26 — Lamport Clocks

**Prompt:** Node B has Lamport clock 10 and receives a message carrying clock 7. After the receive event, what is the new clock?

**Solution:** `max(10,7)+1=11`.

### Exercise 27 — Lamport Ordering

**Prompt:** If `L(a)=3` and `L(b)=9`, does that prove `a` caused `b`?

**Solution:** **No.** `a→b` implies `L(a)<L(b)`, but the converse does not hold; `a` and `b` may be concurrent.

### Exercise 28 — Linearizable vs. Serializable

**Prompt:** A database provides serializable transactions. Can we conclude every read/write on an API in front of the database is linearizable?

**Solution:** No. Serializability does not automatically enforce **real-time ordering** and does not cover caches, replicas, or external side effects. Use strict serializability / a linearizable API design if that is the contract.

### Exercise 29 — Timeouts and Duplicates

**Prompt:** `AwardPoints(X,+10)` commits, but the client times out and retries the same logical action with a new request ID. Does Raft prevent adding 20?

**Solution:** No. Two valid entries can both commit. You need a **stable request ID and replicated dedup state**, or equivalent business idempotency.

### Exercise 30 — Dedup After Snapshot

**Prompt:** A snapshot stores `scores` but omits `processed_request_ids`. After restore, a client retries an old command. What is the risk?

**Solution:** The replica can execute the command **again** because it forgot it was processed. Dedup state must live inside snapshots or be safely reconstructed.

### Exercise 31 — External Fencing

**Prompt:** An old term-5 leader still writes to an external object store outside Raft; the new term-6 leader writes to the same object. The store does not check terms. Does Raft block the old write?

**Solution:** No. You need a **fencing token** checked at the resource, or to route side effects through a committed log/outbox workflow.

### Exercise 32 — Fencing Tokens

**Prompt:** Storage has already accepted generation 22; a request carrying generation 21 arrives later. Under a monotonic fencing policy, how should storage respond?

**Solution:** **Reject** token 21 and forbid it from overwriting state managed by the newer holder. Token checks must be atomic/reliable at storage.

### Exercise 33 — Raft and Paxos

**Prompt:** In single-decree Paxos, a proposer sees that acceptors in a quorum have already accepted a highest-numbered proposal. May it ignore that value and pick a different one?

**Solution:** Under classic Paxos, it must propose the **value of the highest-numbered accepted proposal** among valid responses, preserving uniqueness of the chosen value.

### Exercise 34 — BFT

**Prompt:** Can a 5-voter Raft cluster using mTLS tolerate a node intentionally sending forged ACKs or fake logs while retaining all crash-fault Raft guarantees?

**Solution:** **There is no such guarantee** in standard Raft. mTLS authenticates identity but does not stop a compromised valid node from lying; a Byzantine fault model and BFT protocol are required.

### Exercise 35 — Membership Changes

**Prompt:** Old `{A,B,C}`, new `{C,D,E}`. Do the two majorities `{A,B}` and `{D,E}` intersect? What is the risk?

**Solution:** **Disjoint.** If both configurations can commit independently during transition, conflicting decisions can occur. Joint consensus or a safe reconfiguration protocol is required.

### Exercise 36 — Learners

**Prompt:** A new learner is added to a 3-voter group. Can this learner count as the second vote in a 2/3 majority before promotion?

**Solution:** No. Learners replicate logs but **do not vote**; they count only after a valid membership change promotes them to voter.

### Exercise 37 — Snapshots

**Prompt:** A snapshot is at index 100, and the log holds entries 101–105. During recovery, should the node replay from index 1?

**Solution:** After loading a consistent snapshot through 100, replay **the committed log after 100** per protocol. Re-applying 1–100 is wrong when the snapshot already includes their effects unless special idempotent handling exists.

### Exercise 38 — Sharding

**Prompt:** A database uses Raft group G1 for account A and G2 for account B. G1 commits a debit, while G2 has not committed the credit. Can these two changes be called a single atomic transaction?

**Solution:** No. Each group has its own log; an appropriate **cross-shard transaction/saga/coordination** protocol is needed.

### Exercise 39 — FLP

**Prompt:** Does FLP say “consensus cannot be operated in practice”?

**Solution:** **No.** It bounds **guaranteed termination on all schedules** in a deterministic, asynchronous crash model. Real protocols rely on progress conditions, timeouts, and randomness.

### Exercise 40 — CAP

**Prompt:** In a 3–2 partition of a 5-voter cluster, the 2-voter side rejects writes to avoid split-brain. What trade-off does this illustrate?

**Solution:** Preserving consistency/safety by **refusing successful writes** on the side without a quorum. The system does not provide availability across all partition sides as defined in the model, even though those two nodes are alive.

### Exercise 41 — Local Leader Reads

**Prompt:** Node A used to be leader but is now isolated; it still serves local state for new reads. If the client requires linearizability, what is missing?

**Solution:** Confirmation that **A still holds authority and has applied enough state**, such as ReadIndex/quorum confirmation or a lease backed by valid assumptions.

### Exercise 42 — Crash Event Testing

**Prompt:** A test only asserts “after killing the leader, another leader appears.” Is that enough to verify consensus safety?

**Solution:** No. You must assert **committed logs never diverge, no ACKed writes are lost, no two differing commands apply at the same index**, and retries do not violate invariants.

## 44. Design, Implementation, and Operations Checklist

Before declaring a distributed service relies on consensus correctly and reliably, check the following questions.

### 44.1. Data Model and Consistency Goals

1. Which **invariants** must hold, such as never enrolling past capacity or never double-awarding points?
2. Which commands must be decided within **the same log / consensus group**?
3. Are commands **deterministic** across all replicas from the same initial state?
4. Have sources of nondeterminism (clocks, random values, HTTP, external DBs) been resolved into agreed inputs?
5. Does the API promise **linearizable, sequential, bounded-staleness, or eventual reads**?
6. When a client times out after commit, how does the application resolve outcome via **request ID/idempotency**?
7. Is dedup state properly **replicated, snapshotted, and recovered**?
8. Must any external side effects go through **outbox/fencing/reconciliation**?

### 44.2. Quorums and Fault Model

9. How many **actual voters** exist, and what is the quorum under **current membership**?
10. Does the maximum tolerated unavailable node count match `q=⌊N/2⌋+1`?
11. Are nodes placed across **independent failure domains** matching service goals?
12. Does the model address **crashes/partitions**, or must it defend against **Byzantine behavior**?
13. Is a partitioned minority blocked from committing **new entries**?
14. Is there any path returning a write ACK **before majority commit**?
15. Does monitoring distinguish **network partitions, slow nodes, disk stalls, and CPU throttling**?

### 44.3. Election and Log Safety

16. Are `currentTerm` and `votedFor` persisted **before replying to RPCs** per protocol?
17. Are candidates checked by **`lastLogTerm` then `lastLogIndex`**, rather than index alone?
18. Could a voter cast **two votes for two different candidates in the same term** after a restart?
19. Upon receiving a higher term, do leaders/candidates **step down** properly?
20. Do followers check `prevLogIndex` and `prevLogTerm` before appending?
21. Are conflicting log tails repaired without losing the **committed prefix**?
22. Does the leader enforce the **current-term commit restriction**?
23. Are `commitIndex` and `lastApplied` kept distinct and applied in index order?
24. Is an old leader calling external resources **fenced**?
25. Are election timeouts, heartbeats, and pre-vote (if used) tuned to real workloads?

### 44.4. Durability and Recovery

26. Does a follower ACK guarantee **durability** matching the fault model, or merely RAM receipt?
27. Are log records, terms, and votes protected against **torn writes/corruption/crashes** by an appropriate storage engine?
28. Does a snapshot contain **state, `lastIncludedIndex`/term, dedup state, and relevant config** at a consistent boundary?
29. After recovery, does the node avoid **applying uncommitted entries**?
30. If a follower lags behind compacted logs, does **InstallSnapshot** work properly?
31. When replacing a node that lost all data, does the procedure prevent **duplicate node IDs / membership mix-ups**?
32. Are **backups/PITR/audits** maintained independently of consensus replication?

### 44.5. API and Integration

33. Do clients discover/retry leaders without triggering **retry storms**?
34. Without a quorum, does the API return **unavailable/timeout** appropriately rather than false ACKs?
35. Do ReadIndex or consistent read paths wait for the **state machine to apply up to the required index**?
36. Do **overlapping** requests have clear product ordering rules?
37. When sharded across multiple Raft groups, do cross-shard updates have appropriate **transactions/sagas**?
38. Do external DB side effects use outbox/idempotency where needed?
39. Do replica reads and stale caches expose clear **freshness** contracts to clients?

### 44.6. Performance and Security

40. Do metrics track **leader changes, term changes, quorum RTT, append latency, and fsync latency**?
41. Are **`commitIndex`–`lastApplied` lag**, follower `matchIndex` lag, and snapshot transfers observed?
42. Are queues, in-flight commands, and batch sizes bounded to prevent OOM?
43. Are **throughput, p95/p99 write/read latency, and election latency** measured under load and faults?
44. Do consensus RPCs enforce node identity authentication, membership authorization, and transport protection?
45. Are config changes and forced recoveries gated by admin privileges, auditing, and safe runbooks?
46. Have **network drops/reorders/duplicates, crashes/restarts, delayed messages, and split votes** been tested?
47. Have **business invariants** been verified rather than only “a leader appeared”?
48. Have guarantees **outside the scope** of the fault model been explicitly documented?

### Concept Summary Table

| Term | Brief Meaning |
| --- | --- |
| **Consensus** | Reaching a consistent decision on a value or command sequence within a fault model |
| **Replicated state machine** | Replicas apply the same committed commands in the same order deterministically |
| **Safety** | Never committing conflicting decisions violating invariants |
| **Liveness** | Eventually making progress when connectivity and resource assumptions hold |
| **Quorum** | A set of voters sufficient to decide or elect under the protocol |
| **Majority** | `⌊N/2⌋+1` among equal-weight voters |
| **Term** | Logical generation of election/leadership in Raft |
| **Leader** | Node that proposes and coordinates the replicated log |
| **RequestVote** | RPC requesting votes with term and log metadata |
| **AppendEntries** | RPC replicating logs / sending heartbeats and `leaderCommit` |
| **Log Matching** | Same index and term imply identical prefix under protocol rules |
| **Leader Completeness** | Leaders in later terms retain all previously committed entries |
| **commitIndex** | Highest log index a node knows is committed |
| **lastApplied** | Highest log index applied to the state machine |
| **Snapshot** | Consistent state image through a committed log index |
| **Fencing** | Preventing an old holder/leader from causing side effects in a newer generation |
| **Linearizability** | Each operation appears atomic in an order respecting real-time |
| **Serializable** | Transactions are equivalent to some serial schedule in the model |
| **Lamport clock** | Logical order compatible with happens-before, not proving converse causality |
| **Raft** | Replicated-log consensus organized by leader/term/votes |
| **Paxos** | Consensus family using proposal numbers, acceptors, and quorums |
| **FLP** | Bound on guaranteed termination of consensus in the asynchronous crash model |
| **CAP** | Consistency/availability trade-offs in a partitioned system model |
| **Joint consensus** | Safe membership transition via intersecting old and new quorums |
| **Multi-Raft** | Multiple consensus groups, typically one per shard |

## 45. Conclusion

**Consensus is the mechanism for deciding a shared history across multiple nodes despite faulty networks and machines.** For a replicated state machine, the goal is not for every replica to hold identical data instantaneously, but to guarantee that **committed entries never conflict, every replica applies them in the same order, and confirmed decisions are not lost across leader changes within the fault model**. A **majority quorum** creates intersection among decision-making sets, yet it must be combined with **terms, durable voting, log matching, leader completeness, and commit rules** to achieve safety.

In **Raft**, followers suspect a lost leader upon election timeout; candidates increment terms and request votes; a validly elected leader replicates logs via `AppendEntries`; **current-term entries commit under strict quorum rules** and replicas apply the committed prefix. During partitions, a minority group may lose the ability to write. That is a deliberate choice to preserve correctness, not a demand that every request must always succeed. Limits such as **FLP**, trade-offs like **CAP**, and differences among **Raft, Paxos, and BFT** remind us that every guarantee is tied to a specific network and fault model.

**Having an ordered log alone does not make an application correct.** Read paths need defined consistency levels; external side effects need **fencing/outboxes**; retries after timeouts need **idempotency**; snapshots must capture complete state; cross-shard operations may need **distributed transactions**. Likewise, durability requires proper persistence before ACKs, membership must change through safe protocols, and backups remain essential even when every replica agrees on an accidental delete.

For a learning platform, consensus ensures every replica agrees on **who claimed the last seat, which submission was accepted, and which update took effect first**. Good design always starts from **business invariants, fault scope, commit boundaries, and API consistency levels**, then selects protocols and operational practices that satisfy them. **A reliable distributed system does not merely know how to elect a leader; it knows when a decision is allowed, which decisions are durable, and when it must refuse so as never to emit two conflicting truths.**
