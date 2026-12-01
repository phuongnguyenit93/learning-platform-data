# Leader Role, Term/Epoch, and the Election Process

In a **distributed NoSQL database**, multiple nodes hold replicas of the data, yet not every node has the authority to decide writes for the same dataset at all times. In many architectures, a **leader** coordinates change ordering, sends log entries to followers, and determines when success can be acknowledged per protocol. When the leader loses connectivity or fails, the system must **elect** a new coordinator while preserving already-committed changes.

Consider a seemingly simple scenario: A is leader, and B and C are followers. A gets separated from B and C. B and C elect B as the new leader. Meanwhile, A has not heard about the change and still considers itself leader. If clients or external systems trust both A and B as having write authority, data can conflict or side effects can execute twice.

This lesson belongs to the **Consensus and Write Authority** chapter of **Distributed NoSQL Databases**. It moves from leader concepts, majorities, and terms/epochs to **the election process**, log-freshness requirements, commits, network partitions, split-brain, fencing tokens, MongoDB replica sets, Paxos/LWT, leader reads, timeouts, and idempotency.

> Leader authority is not established merely by an `isLeader=true` flag on a node. It must be established by a protocol with voting rights, logical generations, and rules that preserve committed history.

## 1. What Is a Leader?

In a leader-based **replicated state machine**, one node coordinates state changes for a replica group.

~~~mermaid
flowchart LR
    Client["Application"] --> L["Leader A"]
    L --> B["Follower B"]
    L --> C["Follower C"]
    B -. "Replication ACK" .-> L
    C -. "Replication ACK" .-> L
~~~

In Raft-style protocols, a leader can:

1. Receive commands from clients.
2. Append commands to an ordered log.
3. Replicate entries to followers.
4. Track acknowledgments.
5. Advance the commit index per protocol.
6. Instruct followers to apply committed entries.
7. Send heartbeats and monitor replication health.
8. Reject or redirect requests when authority is lost.

The leader is not necessarily the only node serving reads. Some systems allow follower reads with varying consistency guarantees. Nor does every NoSQL database use a fixed leader model for every write.

## 2. Scope of a Leader

Leadership may be scoped to:

- A replica set.
- A data shard.
- A partition or key range.
- A metadata consensus group.
- A worker group processing a queue.
- A resource requiring exclusive write authority.

Example:

~~~text
Shard 1 -> leader A1, followers B1/C1
Shard 2 -> leader B2, followers A2/C2
Shard 3 -> leader C3, followers A3/B3
~~~

Three leaders coexisting is completely normal because **they own three independent scopes**. Dangerous split-brain occurs when two sides both behave as if write authority for a single scope can commit conflicting histories.

When analyzing incident logs, always record together:

~~~text
groupId
leaderId
termOrEpoch
memberConfiguration
commitPosition
~~~

A `leaderId` value alone is insufficient to describe authority.

## 3. Leader vs. Primary, Coordinator, and Owner

| Role | Meaning | Always a consensus leader? |
|---|---|---|
| Leader | Coordinates log/decisions in a consensus group | Depends on protocol |
| Primary | Main write-accepting node in primary–secondary systems | Not synonymous with Raft details |
| Coordinator | Node receiving a request and contacting replicas | May not hold long-lived leadership |
| Partition owner | Component responsible for a partition | May use leases/epochs or another protocol |
| Cluster manager | Coordinates metadata/topology | Not automatically leader for every shard |
| Transaction coordinator | Coordinates transactions | Not automatically a data leader |
| Lock holder | Worker currently holding a lock | Does not automatically hold majority write authority |

MongoDB uses the term **primary** in a replica set; Cassandra uses a **coordinator** for regular reads/writes without a single cluster-wide primary. Therefore, one election diagram cannot be copied verbatim onto every NoSQL database.

## 4. Why Must a New Leader Be Elected?

A node can:

- Crash or halt its process.
- Lose network connectivity to a majority of members.
- Pause due to GC or a disk stall.
- Enter maintenance and deliberately step down.
- Lose eligibility after a membership change.
- Be replaced under a priority/placement policy.
- Be unable to maintain a quorum to commit.

Without the ability to replace the coordinator, the cluster would stop accepting writes even with enough healthy nodes remaining. Elections enable progress when quorum conditions allow.

However, **fast election** does not mean **safe election**. A node with an overly stale log may be ineligible to be leader even if it responds first.

## 5. Safety, Liveness, and Availability

**Safety:** committed entries must never be replaced by a history violating consensus guarantees. Two sides must not commit conflicting decisions for the same authoritative state machine if the protocol and fault model are respected.

**Liveness:** if enough nodes are operational and the network is sufficiently stable, the system can eventually elect a leader and resume committing.

**Availability:** whether a given request is served within its deadline.

Under a network partition, a group without a quorum may have to reject writes to preserve safety. That reduces availability for that group, yet it is not necessarily a bug.

Separate these statements:

~~~text
Node is alive   != node has leadership
Node is leader  != node has reachable quorum
Write received  != write committed
Read local      != linearizable read
~~~

## 6. What Is a Term?

A **term** in Raft is a logical integer that increases across election rounds within **one consensus group**.

Example:

~~~text
Term 12: leader A
Term 13: leader C
Term 14: leader B
~~~

A term is not a timestamp; term 13 does not mean the election happened at 1:00 PM.

Terms help:

- Identify messages from older generations.
- Detect stale candidates or leaders.
- Tag log entries with their generation.
- Signal nodes when to update state and step down.
- Support failover analysis and election history tracking.

Each group maintains its own term logic; term 9 of Shard X cannot be directly compared for authority against term 9 of Shard Y.

## 7. What Does Epoch Mean?

**Epoch** is a more general name for a **logical generation** of ownership, leadership, or configuration.

Systems may use:

- Leader epoch.
- Election epoch.
- Configuration epoch.
- Generation/owner epoch.
- Fencing token.
- Ballot number.

These concepts share the intuition that **a newer generation supersedes older generations**, though issuance and comparison rules vary by protocol. Never claim that every "epoch" in every database carries the exact semantics of Raft's `currentTerm`.

To protect write authority, an epoch must:

1. Be issued by an authoritative source.
2. Advance in an order that cannot be arbitrarily reversed.
3. Be bound to the right resource/group.
4. Be verified when performing the operation.
5. Survive crashes/restarts per protocol.

## 8. Term Differs from Log Index and Commit Index

In Raft, key state includes:

| Field | Role |
|---|---|
| `currentTerm` | Latest term the node knows |
| `votedFor` | Candidate the node voted for in that term |
| `log[index].term` | Term of the leader that created that log entry |
| `commitIndex` | Highest entry index committed per protocol |
| `lastApplied` | Highest entry index applied to the state machine |
| `leaderId` | Leader the node currently trusts based on local state |

Log example:

~~~text
Index  :  41  42  43  44  45
Term   :   8   8   9   9  10
Command:   A   B   C   D   E
~~~

A term-10 leader can still hold entries created in terms 8 and 9. **Incrementing the term does not reset indices to 0 and does not erase committed logs.**

## 9. What Must Be Persisted Durably?

In Raft, state such as `currentTerm`, `votedFor`, and log entries must be persisted according to protocol rules before certain responses are sent.

Why?

Suppose node C votes for B in term 20 and then crashes. If upon restart C forgets that vote and votes for D in the same term 20, the "at most one vote per term" rule is broken.

Never implement real elections using only in-memory variables without corresponding persistence. Restoring from snapshots/backups must also not cause a node to forget generations in a way that enables invalid re-voting.

## 10. Raft Roles

Core model:

- **Follower:** follows the leader, receives appends/heartbeats, and evaluates vote requests.
- **Candidate:** starts an election upon timeout under protocol conditions.
- **Leader:** wins a majority and coordinates replication during the term.

~~~mermaid
stateDiagram-v2
    [*] --> Follower
    Follower --> Candidate: election timeout
    Candidate --> Leader: majority votes
    Candidate --> Candidate: timeout / new term
    Candidate --> Follower: receives higher-term authority
    Leader --> Follower: sees higher term or steps down
~~~

An offline process is not a fourth core Raft role. It is an operational state outside the election state machine.

## 11. What Are Heartbeats For?

A leader sends replication/`AppendEntries` messages that may carry no new entries, commonly called **heartbeats**.

~~~text
Leader A -> Follower B: heartbeat(term=12)
Leader A -> Follower C: heartbeat(term=12)
~~~

Heartbeats inform followers that the leader is still reachable and normally reset election timeouts when valid.

However:

- Heartbeats do not prove all writes are committed.
- HTTP health checks do not replace protocol heartbeats.
- A node can pass health checks while lacking a quorum.
- GC pauses, disk stalls, and network jitter can delay heartbeats.
- An old heartbeat carrying a lower term holds no authority once a node knows a higher term.

## 12. Election Timeouts and Split Votes

If two followers time out nearly simultaneously, both can become candidates:

~~~text
B votes for B
C votes for C
Nobody reaches majority yet
~~~

Raft uses **randomized election timeouts** to reduce the likelihood of candidates starting together and repeatedly splitting votes.

Timeouts that are too low easily cause election storms on jittery networks; timeouts that are too high slow down failover. There is no universal millisecond value optimal for every cluster. Measure real latencies, GC pauses, storage stalls, and your fault model.

Randomized timeouts primarily improve **liveness**; they do not replace safety rules.

## 13. Electing a New Leader in a Three-Voter Group

Suppose A is leader in term 7; B and C stop receiving valid heartbeats from A.

~~~mermaid
sequenceDiagram
    participant A as Leader A
    participant B as Follower B
    participant C as Follower C
    Note over B,C: A loses communication
    B->>B: Timeout, currentTerm=8
    B->>B: Vote for B
    B->>C: RequestVote(term 8, log metadata)
    C-->>B: Vote if eligible
    B->>B: Majority 2/3
    B->>C: AppendEntries / heartbeat term 8
    Note over A: A may not know the new term yet
~~~

If C grants a valid vote and B's log is sufficiently up-to-date, B can become leader for term 8. A may still think it is leader for term 7 because messages are severed, yet **A alone lacks a 2-of-3 majority to commit new writes under Raft**.

## 14. How Many Votes Does a Majority Need?

With N voters in a fixed membership:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Voters N | Majority Q | Voters that can be unresponsive by count |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |
| 7 | 4 | 3 |

This is a quorum calculation within a fixed group, not a promise of availability across arbitrary network partitions, topologies, or timeouts.

Any two majorities of the same membership always intersect. If each node casts at most one vote per term, two different candidates cannot both win valid majorities in **the same term** under election rules.

## 15. Why Do Votes Require Log-Freshness Checks?

If elections simply picked the node with the lowest IP or fastest response, a node missing committed changes could be chosen.

`RequestVote` in Raft typically carries:

~~~text
candidateId
candidateTerm
lastLogIndex
lastLogTerm
~~~

A voter checks:

1. Is the candidate's term valid?
2. Who has the voter already voted for in this term?
3. Is the candidate's log at least as up-to-date per Raft's rule?

Raft compares `lastLogTerm` first, and only checks `lastLogIndex` if the terms are equal.

Example:

~~~text
Candidate X: lastLogTerm=8, lastLogIndex=30
Voter Y:     lastLogTerm=7, lastLogIndex=45
~~~

Under Raft's comparison, X's log is considered more up-to-date than Y's because its last term is higher, even though its index is lower. Actually granting the vote still depends on the other rules.

Never use wall-clock timestamps `updatedAt` from different machines as a substitute for log freshness.

## 16. Rejecting Stale Terms

A follower with `currentTerm=15` receives `AppendEntries` from a node claiming to be leader with `term=14`.

~~~text
request.term = 14
follower.currentTerm = 15
=> reject stale request per protocol
~~~

If a node receives a term higher than its local term, it updates state and transitions roles per the rules. A lower-term leader detecting a newer term must step down and stop acting as a valid leader.

**Terms only work when every relevant write path performs protocol checks and transitions.**

## 17. Leader Completeness: Committed Entries Must Be Preserved

A key property of Raft: entries committed in prior terms must be present in the logs of leaders elected in subsequent terms under history-preservation rules.

Combined intuition:

- Majority commits.
- Election majorities always intersect under fixed membership.
- Voters only vote for sufficiently up-to-date logs.
- Log-matching and commit rules prevent committed history from being overwritten contrary to protocol.

Do not confuse this property with "every entry ever sent to a follower persists forever." **Uncommitted entries from an old leader can be replaced during log reconciliation.**

## 18. Received, Replicated, Committed, and Applied Are Four Milestones

A command can pass through:

~~~text
Client sends write
    ↓
Leader receives command
    ↓
Leader appends local log
    ↓
Followers append log entry
    ↓
Commit rule satisfied
    ↓
State machine applies command
    ↓
Client receives outcome
~~~

| Milestone | What does it mean? | Is it final durable success? |
|---|---|---|
| Received | Leader received the request | Not yet |
| Appended local | Entry is in the leader's log | Not yet |
| Replicated | One or more followers received entry | Not enough |
| Committed | Entry satisfies the protocol commit rule | Guaranteed within the fault model |
| Applied | State machine executed command | Client may still not have received the response |
| Response delivered | Client knows the outcome | Can be lost on the network |

Quorum acknowledgment relates to committing, yet cannot be implemented by naive counting while ignoring terms and log consistency.

## 19. Important Detail of the Raft Commit Rule

In standard Raft, a leader can directly advance the commit index to position N when the entry at N **belongs to the current term** and is stored on a majority under the corresponding rules.

Entries from older terms are committed **indirectly** when a later current-term entry is committed.

Example:

~~~text
Leader currentTerm=10
index 51: entryTerm=9
index 52: entryTerm=10
~~~

When index 52 commits validly, preceding entries in the same log are also committed in order.

This detail is why you cannot build "Raft" simply with:

~~~text
if acknowledgments >= majority:
    committed = true
~~~

without considering terms, log matching, and protocol state.

## 20. AppendEntries and Log Matching

`AppendEntries` messages in Raft typically include these logical fields:

~~~text
term
leaderId
prevLogIndex
prevLogTerm
entries[]
leaderCommit
~~~

The follower compares the preceding entry against its local log. If it does not match, the follower rejects so the leader adjusts the sync point.

~~~text
Leader   : [A][B][C][D]
Follower : [A][B][X]
                   ^ different
~~~

The goal is for nodes to share a valid log prefix and never apply conflicting committed histories.

Never use an arbitrary replication job to truncate already-committed logs.

## 21. 3–2 Partition in a Five-Voter Group

Membership `{A,B,C,D,E}`, majority=3.

~~~text
Partition X: {A,B}
Partition Y: {C,D,E}
~~~

Suppose A was leader in term 20 before the failure.

- X has only two voters; it lacks a majority to commit new writes under Raft.
- Y can elect a leader in term 21 if log/vote conditions hold.
- A does not yet know term 21 and may still believe it is leader in term 20.
- When the network heals, A must detect the higher term and step down.
- Uncommitted entries on A's side may be reconciled; committed entries must be preserved.

~~~mermaid
flowchart LR
    G["Group 5 voters"] --> X["A, B: minority"]
    G --> Y["C, D, E: majority"]
    X --> NO["Cannot commit"]
    Y --> YES["Can elect and commit"]
~~~

**A living node does not equate to a node with authority.** During a split, a node can pass health checks while unable to reach a quorum.

## 22. How Is Split-Brain Understood?

There are two distinct phenomena:

**Perceived split-brain:** two nodes both believe they are leader due to delayed information.

**Unsafe split-brain:** two sides both commit conflicting histories within the scope of the same authoritative state machine.

A safe consensus protocol aims to prevent the second scenario within its fault model. It cannot ensure every node learns of a new leader instantaneously over an asynchronous network.

If an external service trusts A saying "I am the leader" without verifying an epoch, perceived split-brain can still cause **unauthorized side effects** on external systems. That is why fencing or idempotency is needed outside the log.

## 23. Fencing Tokens Against Stale Owners

Suppose the system issues a monotonically increasing token/generation:

~~~text
A owns resource R, epoch=41
A pauses for 40 seconds
A's lease expires
B receives new authority, epoch=42
B writes with epoch=42
A wakes up, tries to write with epoch=41
~~~

If target storage tracks the highest accepted generation, it can reject A's stale command.

A conceptual model:

~~~text
write(resource, epoch, command):
    atomically at target:
        reject if epoch is older than accepted ownership
        validate business preconditions
        record updated epoch/ownership
        apply command
~~~

However, simply accepting `epoch >= maxEpoch` is still insufficient for every case: duplicate commands within the same epoch, incomplete handoffs, and authorization must be handled separately.

**Fencing works only when the side-effect target genuinely enforces the token authoritatively and atomically per contract.**

## 24. Is a Raft Term Automatically a Fencing Token for Other Systems?

A term marks a leader generation inside **one Raft group**. When passing it to an external resource, ensure:

- The resource belongs to the right group.
- Identical term numbers from different groups are never confused.
- Tokens cannot be forged by clients.
- The resource stores and checks the authority generation.
- Check and write execute atomically where needed.
- Commands within the same term are handled via version/operation ID.
- After restores, terms/generations never reset dangerously.

Not every payment API or object store supports fencing. If the external system does not, design idempotency, command serialization, transactional outboxes, compensation, or reconciliation instead.

## 25. Leases Alone Do Not Stop Stale Workers from Running

A lease grants time-bounded authority by policy. It can optimize reads/ownership in suitable systems, yet if a worker pauses longer than the lease duration, **old worker code can resume execution afterward**.

~~~text
t0 A acquires a 30-second lease
t1 A hits a 40-second stop-the-world GC
t2 Lease expires, B acquires authority
t3 A wakes up and sends stale request
~~~

Redis `SET NX PX`, TTLs, or key expiration do not automatically cancel in-flight or resumed side effects. Evaluate fencing, epoch checks, business invariants, and idempotency at the target system.

## 26. You Cannot Elect a Leader by Heartbeat Timeout Alone

A naive algorithm:

~~~text
if noHeartbeatFor(500ms):
    self.isLeader = true
~~~

can cause multiple nodes to claim the leader role during network delays or GC pauses.

A proper election requires:

- Voter membership.
- Terms/epochs.
- Vote records/persistence.
- Majorities.
- Log freshness.
- Role transitions.
- Commit rules.
- Reconfiguration protocols.

"Not hearing from node A" **does not prove A is dead**. It only means the current node has not received a message in time.

## 27. Pre-Vote and Election Optimizations

Some variants/implementations include **pre-vote**: a node probes whether it could win votes before actually incrementing its term. This reduces term churn when an isolated node reconnects.

Other engine-dependent optimizations:

- Randomized election timeouts.
- Check-quorum.
- Controlled leadership transfer.
- Priority/electability rules.
- Election throttling/backoff.
- Product-specific witnesses/arbiters.

Do not assume pre-vote is mandatory in every original Raft specification, nor assume election priority always overrides log freshness and quorum rules.

## 28. Winning an Election Does Not Mean Ready for Every Request

A newly elected leader may need to:

- Establish the valid commit point.
- Sync/reconcile logs.
- Append a current-term entry per protocol if required.
- Wait for the state machine to apply committed state.
- Verify quorum/read barriers.
- Update routing metadata.
- Initialize partition owners and auxiliary resources.
- Begin accepting client traffic.

Distinguish these signals:

~~~text
processAlive = true
role = leader
hasQuorum = ?
commitIndex = ?
lastApplied = ?
canAcceptWrites = ?
canServeLinearizableReads = ?
~~~

Checking only HTTP liveness or a `role` variable is insufficient to decide whether a sensitive API is ready.

## 29. How Are Client Writes Sent to a Follower Handled?

Depending on the database:

- Follower returns `NOT_LEADER`, possibly with a leader hint.
- Router automatically forwards requests to the primary.
- Follower proxies to the leader.
- Follower serves reads only according to its consistency mode.
- In leaderless protocols, a coordinator can accept writes without being a data leader.

Clients should handle discovery/redirects using the official driver, bounded retries with backoff, timeouts, and operation IDs. Never cache leader hints indefinitely or retry unconditionally on every network error.

## 30. Client Timeout After the Leader Already Committed

~~~text
t0 Client sends CreateOrder(K) to leader A
t1 A validly commits command
t2 Success response is lost
t3 A crashes, B is elected
t4 Client times out and retries CreateOrder(K)
~~~

The client does not know the outcome of t1, even though B inherits the committed log.

Without idempotency on retries, the application could create two Orders from a single intent.

Design requirements:

- Stable idempotency/operation key.
- Persist the key → result mapping in state with suitable guarantees.
- Verify duplicate-key requests carry matching payloads.
- Return the committed outcome on retry.
- Reconcile when the outcome is unknown.
- Never assume "timeout means not written".

**Consensus ensures the decision in the log; idempotency protects business intent from duplicate submissions.**

## 31. Weak Write Concerns and Rollback Risk

In some primary–secondary systems, writes can be acknowledged before enough replicas have received them for strong durability.

Intuitive example:

~~~text
A is primary
A receives W11 and ACKs per local policy
B, C have not received W11
A crashes
B/C elect a new primary
W11 may not be in the new history
~~~

Not every ACK carries the same guarantee across failovers.

Separate:

- Write received.
- Write written to local journal/WAL.
- Write replicated.
- Write majority-committed per engine.
- Write visible under a specific read concern.
- Response delivered to client.

In engines that roll back writes that were not majority-committed, a client may receive an ACK under a weak policy only for the data to vanish after a primary election. Configure acknowledgments/durability according to business requirements rather than assuming every success survives every failure.

## 32. MongoDB Replica Sets: Primary and Elections

A MongoDB replica set has a **primary** and **secondaries**. The primary typically receives writes for the replica set; secondaries apply the replication log per engine mechanisms and may serve reads depending on read preference.

When the primary fails, eligible members elect a new primary using the replica-set election protocol.

Concepts to understand:

- Voting members.
- Electable members.
- Priority.
- Oplog freshness.
- Majority elections.
- Election terms/metadata.
- Member state transitions.
- Majority write concern.
- Read concern and read preference.
- Retryable writes/session behavior.

Do not claim MongoDB implements textbook Raft. Analogous concepts like majority/term/log are helpful for intuition, yet MongoDB protocol details must be verified for your exact version and topology.

## 33. Voting Members Differ from Data-Bearing Members

Example configuration:

~~~text
A: data-bearing voter
B: data-bearing voter
C: arbiter voter
~~~

An arbiter can participate in votes yet **does not hold a copy of data like a secondary**.

This means:

- Voting member count does not automatically equal data copy count.
- Election availability and write durability must be analyzed separately.
- Availability-zone placement of data-bearing members is critical.
- Never treat an arbiter as a backup or read replica.
- Majority write concern/journaling semantics must be verified in engine docs.

Seeing "three members" on a dashboard and claiming "three full data replicas" can be false.

## 34. MongoDB: How to Observe State

In a MongoDB environment with appropriate permissions, read operations such as:

~~~javascript
rs.status();
rs.conf();
db.hello();
~~~

can help inspect primary/member states, configuration, term/election metadata, and replica health per version.

Notes:

- Output fields can change across versions.
- Results reflect the queried node and point in time.
- A node believing it is primary may no longer be able to reach a majority.
- Secondaries may still lag after a new primary is elected.
- Never run `rs.stepDown()` or `rs.reconfig()` casually in production to test elections.

Record an event timeline with timestamps, node IDs, election terms, state transitions, quorum availability, and write/read errors.

## 35. MongoDB: Majority Read Is Not Latest Linearizable Read

Key concepts:

- **Write concern majority:** write is acknowledged under replica-set majority semantics.
- **Read preference:** chooses primary or secondary by policy.
- **Read concern majority:** relates to observable majority-committed state.
- **Read concern linearizable:** carries stricter scope/conditions for supported operations.
- **Causal sessions:** help preserve dependencies such as read-your-writes when paired with matching read/write concerns/sessions.

A secondary can return stale versions right after a majority write on the primary, depending on lag and the read contract. A stepped-down primary could return stale reads if an application reads along the wrong path during a failure.

For stronger API guarantees, understand driver topology discovery, session context, and specific read concern conditions. Never assume "reading from a node reporting primary" automatically means a linearizable read.

## 36. Bounded Comparison Between Raft and MongoDB

| Aspect | Raft (model) | MongoDB replica set |
|---|---|---|
| Primary write node | Leader | Primary |
| Election generation | Term | Engine-specific term/election metadata |
| Quorum | Voter majority | Configured replica-set election |
| Log | Ordered replicated log | Oplog/replication protocol |
| Commit | Raft commit rule | Write concern/majority commit semantics |
| Follower/secondary reads | Depends on read protocol | Read preference/read concern |
| Member roles | Raft voter/nonvoter per variant | Data-bearing, voter, arbiter |
| Reconfiguration | Consensus protocol | Replica-set config change |
| Failover | Leader election | Primary election/driver rediscovery |

This table is a **conceptual comparison**, not a one-to-one mapping of APIs, algorithms, or guarantees.

## 37. Cassandra Has No Cluster-Wide Primary for Regular Writes

Apache Cassandra is commonly described as leaderless for regular reads and writes. A coordinator receives a request and communicates with replicas per the consistency level; the coordinator does not become the sole leader for all data simply by receiving the request.

Example:

~~~text
Client -> Coordinator -> Replica A/B/C
Read/Write CL determines valid acknowledgment count
~~~

Cassandra also supports Lightweight Transactions using Paxos-style coordination for conditional operations such as `IF NOT EXISTS`, yet that does not turn all of Cassandra into a cluster with a fixed leader.

Distinguish:

- Per-request coordinator.
- Replica owners/token placement.
- Paxos ballots/proposals in conditional writes.
- Membership and token ring.

**Do not force Raft elections as the mandatory template for every NoSQL system.**

## 38. Paxos Ballots Differ from Raft Terms, Yet Share Similar Intuition

In Paxos variants, proposal/ballot numbers help acceptors distinguish proposal rounds. Acceptors record promises and accepted values per protocol; a new proposer must respect values that might already have been chosen.

Intuition:

~~~text
Proposer proposes a higher ballot
Acceptors promise per protocol
Proposer inspects prior accepted values
Quorum of acceptors participates in choosing a valid value
~~~

Do not confuse:

- Ballots are not real-time clocks.
- Proposers are not automatically fixed leaders.
- Multi-Paxos may use a stable leader as an optimization.
- Never skip verifying prior accepted values.
- Quorum overlap is one piece of the proof, not the entire protocol.

This mechanism shows that **consensus can use logical generations without necessarily sharing Raft's exact election state machine**.

## 39. DynamoDB Is a Managed Service—Do Not Guess Internal Leaders

DynamoDB documents its write/read APIs, conditional writes, transactions, and consistency modes within supported scopes.

Users cannot inspect or choose an internal `currentTerm`/`leaderId` for a physical partition the way they would when operating a self-managed Raft cluster.

Do not guess:

- Internal N or W values in DynamoDB.
- Storage partition election timeouts.
- Term/epoch formatting.
- That strong reads in one region are automatically strong across every Global Tables region.
- That GSIs share the exact same consistency as the base table.

Choose designs based on **documented service guarantees**, not an imagined internal replication model.

## 40. Metadata Leaders Differ from Data-Shard Leaders

Some distributed NoSQL/search systems have a cluster manager/master managing metadata while each shard has its own primary/replicas.

When the cluster manager fails, metadata coordination can affect the cluster; when a shard primary fails, only certain write paths may be disrupted. These two leadership scopes differ.

Therefore:

- A "master" node does not automatically accept all data writes.
- A shard can elect a new primary without the cluster manager changing.
- Metadata elections/quorums and data replication can work differently.
- Routing tables must update after failovers.
- Search reads may have distinct stale/refresh semantics.

Record the right type of leader in incident reports to avoid misdiagnosis.

## 41. External Side Effects Are Not Automatically Part of a Raft Log

An Inventory leader receives an order command and calls a payment gateway. When leadership changes, external side effects can be duplicated or arrive late:

~~~text
A epoch 50 prepares to charge
A pauses
B epoch 51 takes authority and charges
A wakes up, also charges
~~~

If the gateway does not understand fencing epochs, Inventory elections alone are not enough.

Designs may require:

- Stable payment operation IDs.
- Gateway-supported idempotency keys.
- Durable state transitions before side effects.
- Transactional outboxes for messages.
- Reconciliation and pending/unknown states.
- Domain-appropriate sagas/compensation.
- Target-side fencing where supported and needed.

**A command logged once does not automatically mean an external API is called once.**

## 42. Partition Owner Epochs

When a partition changes owners due to rebalancing:

~~~text
Partition P
  epoch 15 -> owner A
  epoch 16 -> owner B
~~~

Critical requirements:

1. New epochs are issued by an authoritative source.
2. The new owner holds proper state/checkpoints before accepting writes.
3. Requests from older epochs cannot apply unauthorized side effects.
4. In-flight commands have explicit states and retry semantics.
5. Each epoch is bound to the exact partition ID.
6. Restoring from backups never dangerously reuses old epochs.
7. Target stores verify owner/generation on commit.

Otherwise, an old leader can keep sending syntactically valid commands after losing authority.

## 43. Snapshots and Log Compaction

When a replicated log grows long, the system can take a snapshot and compact entries prior to the checkpoint:

~~~text
snapshot.lastIncludedIndex = 100
snapshot.lastIncludedTerm = 7
remainingLog begins after index 100
~~~

New or severely lagging followers may need to install a snapshot instead of replaying every entry from the beginning.

Principles:

- Snapshots carry matching index/term metadata.
- Committed logs must never be overwritten contrary to safety.
- Persisted vote/term state must be restored per protocol.
- Membership metadata may reside in snapshots/logs depending on implementation.
- Compaction does not automatically reset terms.

Never use an old snapshot to overwrite newer authoritative state on a running cluster.

## 44. Membership Reconfiguration

Old membership:

~~~text
{A,B,C}
~~~

New membership:

~~~text
{B,C,D}
~~~

Proving majority overlap in **a single fixed set** does not guarantee intersection during periods when multiple configurations coexist.

Safe protocols define structured configuration transitions, such as joint consensus in classic Raft descriptions or other proven methods.

Verify:

- When the new entry/config commits.
- Who holds voting rights in each phase.
- Whether new nodes have received sufficient logs.
- Whether the old leader must step down.
- Whether a majority remains available in every phase.
- Whether bootstrapping and replica placement are complete.

**Reconfiguration is an authority change**, not merely editing a list of IPs.

## 45. Election Storms and Leadership Flapping

When network jitter, GC pauses, or disk stalls persist, a cluster may continuously time out and re-elect:

~~~text
term 100 -> candidate A
term 101 -> candidate B
term 102 -> leader C
term 103 -> election again
...
~~~

Symptoms:

- Rapidly increasing terms/epochs.
- Frequent leader changes.
- Spikes in write timeouts/`NotLeader` errors.
- Rising replication lag and commit/apply lag.
- Client retries amplifying load.
- Degrading p95/p99 latency.
- Heavy CPU/network usage spent on elections.

Causes can include timeouts set too low, follower overload, clock/timer issues, packet loss, or missing quorums.

Never "fix" this by disabling quorum validation. Investigate root causes, topology, and engine-supported configuration.

## 46. Leader Bottlenecks and Multi-Leader Per Shard

A single leader handling heavy writes can become a bottleneck in:

- Log append/fsync.
- Replication network bandwidth.
- Ordering and serialization.
- Transaction coordination.
- Apply throughput.
- Client ingress.
- Memory/queue pressure.

Multiple consensus groups/shards with different leaders can spread load:

~~~text
Shard 1 leader on Node A
Shard 2 leader on Node B
Shard 3 leader on Node C
~~~

Adding followers to one group does not automatically increase leader write throughput; it may even raise replication overhead. Benchmark according to workload and topology.

## 47. Linearizable Reads from a Leader Are Not Simple RAM Reads

A node that thinks it is leader may have lost quorum without yet learning about a newer term.

If it reads local state and returns GET successfully as linearizable, a client may receive stale data relative to a write committed on the new majority side.

To serve linearizable reads, the protocol needs authority verification and a read barrier: such as confirming quorum connectivity/read-index, or a leader lease proven safe under the fault model paired with applying up to the commit index.

Do not assume:

~~~text
isLeader == true
=> read is always latest
~~~

Some reads intentionally allow staleness, while others must be strong. API contracts must define read levels and failure behavior clearly.

## 48. ReadIndex and Commit/Apply Barriers

A Raft-style approach for linearizable reads can:

1. Ensure the leader has valid state in the current term.
2. Confirm authority via the quorum protocol.
3. Record a valid read index/barrier.
4. Wait until the state machine applies up to that point.
5. Read local state.

Some systems optimize with leader leases when clock/timer assumptions are strong enough. Never apply a rule like "if heartbeat was within 500 ms, it is definitely latest" as a universal formula.

## 49. Observing Elections in Production

Key metrics:

| Area | Metric |
|---|---|
| Leadership | Current term/epoch, leader ID, leader change count |
| Election | Election attempts, election duration, failed elections |
| Heartbeat | Heartbeat latency, timeouts, follower reachability |
| Log | Last log index/term, commit index, last applied |
| Replication | Follower lag, snapshot installs, replication backlog |
| Quorum | Majority availability, no-quorum intervals |
| Write | Commit latency, unknown outcomes, retry count |
| Read | Linearizable-read failures, stale/session-read violations |
| External | Fencing rejects, duplicate side-effect attempts |
| Client | `NotLeader`, primary stepdowns, timeouts, p99 |
| Operations | Membership changes, priority changes, storage stalls |

A sudden term spike is only a signal. Correlate it with logs, quorums, networking, and API errors to determine root cause.

## 50. Controlled Fault Injection

| Scenario | What to verify |
|---|---|
| Kill leader while majority remains | New leader elected, commits continue |
| Kill before entry commits | Uncommitted entries handled properly |
| Lost response after commit | Client retries do not create duplicate effects |
| 2–1 partition of 3-voter group | Group of two can elect/commit; group of one cannot |
| 3–2 partition of 5-voter group | Group of three progresses if log is up-to-date |
| Old leader reconnects | Steps down and reconciles logs validly |
| Candidate with stale log | Voters reject when required |
| Two candidates time out together | Split votes and retries preserve safety |
| Follower sees higher term | Transitions roles properly |
| Long GC pause | No two conflicting committed histories |
| Disk stall on voter | Tail latency and election behavior |
| Membership reconfiguration | Quorum overlap preserved |
| Snapshot restore | Term, vote, and log state not reset dangerously |
| Read on old leader | Strong reads do not succeed with stale data |
| Old worker sends side effect | Fencing/idempotency protects target |

Never run forced election/chaos commands in production without authorized procedures, impact review, and rollback plans.

## 51. Sample Timeline with N=5

Group `{A,B,C,D,E}`, majority=3:

~~~text
t0 Term 17, A leader, commitIndex=100
t1 A appends index=101, term=17
t2 A replicates to B,C; per rule, can commit 101
t3 A loses connectivity to C,D,E
t4 C,D,E can elect D term=18 if log is up-to-date
t5 A still believes it is leader 17, only reaches B
t6 A lacks majority 3 to commit new entries
t7 Network recovers, A detects term=18 and steps down
t8 Log reconciles; committed entry at 101 is preserved
~~~

Questions:

- Does D have a sufficiently up-to-date log to win election?
- Does D have committed entry 101 per Leader Completeness?
- What does A return for writes at t5?
- How does a client timing out at t2 check the outcome?
- Does the API block strong reads from A after t4?

This example illustrates protocol reasoning; it is not a prediction of exact MongoDB timing intervals.

## 52. Exercise A — Majority

There are 7 voters. How many votes are needed to elect a leader? How many voters can be missing by count?

**Solution guide:** `floor(7/2)+1=4`. Three voters can be missing if the remaining four are reachable and eligible.

## 53. Exercise B — Two Candidates in the Same Term

Group N=5; candidates A and B are both in term 10. Each voter casts at most one vote per term.

**Question:** Can both win three valid votes?

**Solution guide:** No. Any two majorities of three out of five always intersect; the shared voter cannot cast two conflicting votes in the same term.

## 54. Exercise C — Candidate Log Freshness

Candidate X: lastLogTerm=8, lastLogIndex=30; voter Y: lastLogTerm=7, lastLogIndex=45.

**Question:** Is X's log fresher under Raft's comparison?

**Solution guide:** Yes, because last term 8 is greater than 7. Granting a vote still depends on other conditions.

## 55. Exercise D — Stale AppendEntries

A follower in term 15 receives `AppendEntries` with term 14.

**Question:** Should that operation be accepted?

**Solution guide:** Reject the stale-term request per Raft; never append unconditionally.

## 56. Exercise E — Minority Partition

N=3; A is leader in term 7; B and C elect B in term 8 while A is isolated.

**Question:** Can A commit new writes on its own?

**Solution guide:** No, because it lacks a 2-of-3 quorum under Raft.

## 57. Exercise F — Uncommitted Entry

A appends entry X without reaching quorum; B is elected in a later term.

**Question:** Must X be preserved in every subsequent log?

**Solution guide:** No. Uncommitted entries can be replaced. Committed entries must be preserved per protocol safety.

## 58. Exercise G — Lease and GC Pause

A holds a 30-second lease and pauses for 40 seconds. B receives a higher ownership epoch. A wakes up and calls an external API.

**Question:** Does the TTL automatically block the stale call?

**Solution guide:** No. Destination-side fencing/permission checks or proper idempotency/coordination are needed.

## 59. Exercise H — Retry After Commit

`CreateOrder` committed, yet the response was lost. The client retries without an idempotency key.

**Question:** Is that safe?

**Solution guide:** No. The client needs a stable operation ID to look up the result rather than executing the intent anew.

## 60. Exercise I — MongoDB Arbiter

A replica set has two data-bearing members and one arbiter, all voting.

**Question:** Are there three identical copies of data?

**Solution guide:** No. An arbiter does not store data copies like a secondary, so election voters and data durability must be evaluated separately.

## 61. Exercise J — Cassandra Coordinator

Someone says Cassandra has a coordinator, so it has a cluster-wide leader.

**Question:** Is that statement accurate?

**Solution guide:** No. Coordinators serve per-request operations at configured consistency levels rather than acting as a fixed leader for all data. LWT uses separate Paxos-style coordination.

## 62. Exercise K — Leader Local Read

A is partitioned, still holds `isLeader=true` in RAM, and serves local reads.

**Question:** Can those reads be called linearizable?

**Solution guide:** Not automatically. A protocol verifying authority/read barriers is required.

## 63. Exercise L — Epoch Reset After Restore

An external system has already accepted epoch 100. A service restores an old backup and issues epoch 3.

**Question:** What can go wrong?

**Solution guide:** The new epoch is no longer higher than the already-known generation; fencing may reject valid operations or break if comparisons/resets are mishandled. Monotonic generations must be preserved across recovery.

## 64. Exercise M — Reconfiguration

Old membership `{A,B,C}`, new `{B,C,D}`.

**Question:** Why not simply edit each node's config file manually?

**Solution guide:** Quorum overlap must be protected while multiple configurations coexist; use a safe reconfiguration protocol.

## 65. Exercise N — Elections Do Not Automatically Prevent Overselling

A valid leader exists; two clients both read inventory showing one item left and then issue unconditional decrement writes.

**Question:** Does leader election automatically prevent double-selling?

**Solution guide:** No. Domain preconditions in atomic conditional commands/transactions at the source plus idempotency for retries are required.

## 66. Checklist for Designing Leader Election and Write Authority

1. **Scope:** leader of which cluster, shard, partition, or group?
2. **Voters:** who votes and who stores data?
3. **Quorum:** majority computed over which membership?
4. **Term/epoch:** how is it issued, persisted, and monotonically advanced?
5. **Votes:** one vote per term and log-freshness checks?
6. **Messages:** where are stale terms rejected?
7. **Log:** are entry, index, term, and matching rules clear?
8. **Commit:** when is a write considered committed?
9. **Apply:** what do commit index and last applied mean?
10. **Failover:** when a leader fails, how do clients route and retry?
11. **Old leader:** can it send side effects after losing authority?
12. **Fencing:** does the target check generations atomically?
13. **Lease:** which timer/clock assumptions are relied upon?
14. **Reads:** what are the contracts for follower, snapshot, and linearizable paths?
15. **Unknown outcomes:** are idempotency and reconciliation in place?
16. **Membership changes:** is there a safe procedure?
17. **Snapshot/restore:** are terms, votes, logs, and generations preserved?
18. **Multi-region:** where do authority and quorums reside?
19. **Security:** are election messages authenticated?
20. **Observability:** are terms, leader changes, quorums, lag, and retries measured?
21. **Testing:** have partitions, crashes, pauses, and post-commit timeouts been tested?
22. **Operations:** is there a runbook for election storms without disabling safety?

An illustrative architecture contract:

~~~yaml
system: InventoryNoSQL
leadership:
  scope: perPartitionConsensusGroup
  voters: 5
  electionRule: majority
  epochSource: persistedConsensusState
  staleMessagePolicy: rejectLowerTerm
  membershipChanges: consensusManaged
writes:
  authoritativePath: currentLeader
  commitRule: verifiedByProtocol
  conditionalInvariant: required
  idempotencyKey: required
reads:
  strongPath: protocolVerifiedLeaderRead
  followerPath: explicitlyWeakerContract
failure:
  unavailableWithoutQuorum: true
  boundedRetry: true
  reconcileUnknownOutcome: required
externalEffects:
  outbox: whenApplicable
  fencingAtTarget: whenSupportedAndRequired
monitoring:
  - currentTerm
  - leaderChangeRate
  - electionAttempts
  - quorumUnavailable
  - commitApplyLag
  - staleOwnerRejects
  - unknownWriteOutcomes
validation:
  - minorityCannotCommit
  - oldLeaderStepsDown
  - committedHistoryPreserved
  - retryDoesNotDuplicateEffects
~~~

This YAML is only a **design documentation template**, not a configuration that MongoDB, Cassandra, or a Raft implementation applies automatically. Guarantees must be realized through real APIs, protocols, and deployments.

## 67. Conclusion

In a leader-based NoSQL system, the **leader** coordinates writes for its data scope; **terms/epochs** mark generations of authority; **elections** use voters/quorums and log-freshness rules to select the next coordinator.

Safety comes from the **protocol as a whole**, not from a majority count or a leader flag alone:

- Term/vote state is persisted.
- Stale messages are rejected.
- Log matching and commit rules preserve history.
- An old leader cannot commit without a quorum.
- Reads verify authority when strong consistency is required.
- External side effects are fenced or idempotent.
- Membership changes and recovery never dangerously reset generations.
- Clients handle timeouts and unknown outcomes properly.

> **An old leader may not yet know it has lost authority. Terms/epochs mark new generations; quorum and log protocols keep committed history safe; fencing and idempotency protect actions that reach beyond the consensus group.**

Understanding these concepts explains why a cluster temporarily rejects writes when losing quorum, why safety cannot be measured by election speed alone, and why failover tests must prove **data and business correctness**, not merely that a new leader appeared.
