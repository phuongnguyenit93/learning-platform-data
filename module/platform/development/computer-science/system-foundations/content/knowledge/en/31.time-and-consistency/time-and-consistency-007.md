# CAP: Network Partitions and the Trade-off Between Availability and Linearizability

A distributed service often replicates data across multiple machines for fault tolerance, load scaling, and serving users across locations. When machines cannot communicate due to a network partition, each replica group may observe only part of the state. If one side keeps accepting writes while the other receives no updates, the system must decide whether to continue answering all requests or wait for sufficient information to keep data consistent.

The **CAP** theorem describes this boundary. In a distributed system where network partitions can occur, when a partition actually happens, the system cannot simultaneously guarantee **linearizable consistency (linearizability)** and **availability as defined by CAP** for all requests. A design can prioritize consistency by rejecting or delaying certain requests on the side lacking a quorum, or prioritize availability by continuing to serve requests and accepting temporary divergence across replicas.

CAP is not a rule that every system must always pick two of three properties at every moment. The trade-off arises when nodes become separated and cannot exchange the information needed to coordinate.

## Learning Objectives

After this lesson, learners can:

- Define consistency, availability, and partition tolerance in the context of CAP.
- Explain why consistency in CAP is typically understood as atomic consistency / linearizability.
- Distinguish CAP availability from ordinary uptime or SLAs.
- Use a two-replica example to show why a partition creates a conflict between consistency and availability.
- Distinguish CP and AP behavior during a partition.
- Explain the roles of quorums, leaders, and consensus in consistency-first systems.
- Understand the intersection condition for read and write quorums along with the limits of simple quorum arithmetic.
- Analyze examples involving banking, inventory, social feeds, and distributed counters.
- Identify common misconceptions about CAP.
- Design partition experiments and choose consistency models based on business invariants.

## 1. Why Does CAP Matter?

A system stores data across three replicas A, B, and C. Under normal network conditions, replicas exchange updates and coordinate to answer reads and writes. If the link between A and the B/C group breaks, the system splits into two network regions unable to exchange data during the partition.

```mermaid
flowchart LR
    subgraph L[Left partition]
        A[Replica A]
        C1[Client X]
        C1 --> A
    end
    subgraph R[Right partition]
        B[Replica B]
        C[Replica C]
        C2[Client Y]
        C2 --> B
        B <--> C
    end
    A <-.->|Broken link| B
```

Meanwhile, each side may continue running normally in terms of CPU and memory. The problem is that the sides cannot exchange the messages required to know each other's state. A write on the left side may not have reached the right side; the right side cannot know for certain whether a new write completed on the left.

CAP frames the design question: when communication between replicas breaks down, should the service wait to preserve a consistent order or keep responding using local data?

## 2. The Three Components of CAP

### 2.1. Consistency — Linearizability

In the standard formal statement of CAP, **C** stands for *atomic consistency*, usually interpreted as **linearizability**.

An operation history is linearizable if each operation can be viewed as taking effect instantaneously at a point between when the client invokes it and when it receives a response, and that order respects real time: if operation A completes before operation B begins, A must precede B in the linear order.

For example, a client writes `balance = 80` and receives success. After that write completes, another client begins reading the balance. If the read succeeds, it must observe the latest value in linear order rather than returning the stale balance `100` as if the write had not happened.

**C in CAP is not synonymous with every notion of consistency in distributed systems.** It does not merely mean "replicas eventually match," nor is it consistency in the sense of ACID data constraints. Eventual consistency is weaker than linearizability.

### 2.2. Availability — Availability Under CAP

Availability in CAP means: every request sent to a non-failing node receives a response in finite time; the node must not block indefinitely waiting on another node. When evaluating an API, rejecting an operation due to lack of quorum (e.g., "unavailable, try again") counts as failing to serve that request, meaning the system sacrificed availability for that request.

This definition is stricter than everyday statements like "the website is up" or "the server has high uptime." An API returning HTTP 503 for writes on the minority side without quorum may still have running servers, yet those requests do not satisfy CAP availability.

Conversely, a replica returning stale data is still responding; the system may satisfy availability while violating linearizability.

### 2.3. Partition Tolerance — Surviving Network Partitions

A network partition occurs when some nodes cannot exchange messages with other nodes long enough that the system must handle them as separate network regions. Causes include:

- Cut cables, switch/router failures, or network misconfiguration.
- Dropped, filtered, or severely delayed packets.
- Firewalls or network policies blocking one-way traffic.
- Link failures between availability zones or data centers.
- Nodes remaining alive while unreachable by the rest of the cluster.

A partition differs from a node crash. A crashed node does not respond because the node itself stopped; in a partition, a node may still accept requests from local clients while unable to reach other replicas.

In CAP's formulation, partition tolerance means the system must still handle situations where messages between groups of nodes are lost or cannot cross the partition. In real distributed systems, networks cannot be assumed permanently reliable, so P is practically an environmental requirement to design for. The key question is how the system reacts when a partition occurs.

## 3. Intuition Behind the Theorem: Two Replicas and One Write

Consider a key `x` replicated across two nodes A and B. Initially both hold `x = 0`.

1. The network between A and B partitions.
2. Client W sends `write(x = 1)` to A.
3. A replies success to W.
4. After W receives success, client R sends `read(x)` to B.

Under linearizability, the write completed before the read began, so the read must return `1` or a newer value in a valid order. Yet B has not received the write message from A and only knows the old value `0`.

```mermaid
sequenceDiagram
    participant W as Write client
    participant A as Replica A
    participant B as Replica B
    participant R as Read client
    Note over A,B: Network partition
    W->>A: write(x = 1)
    A-->>W: success
    R->>B: read(x)
    alt B responds immediately with local data
        B-->>R: x = 0 (violates linearizability)
    else B waits for info from A or rejects
        B--xR: No valid response within timeout
    end
```

B has two basic choices:

- Return `0` immediately to keep serving: the request gets answered, but linearizable consistency is violated.
- Wait for A, wait for quorum, or reject the request because it cannot verify the newest value: consistency is preserved, but availability is lost for the request on B's side.

B cannot tell with certainty whether a write just completed on A when messages cannot cross the partition. If B always guesses `1`, there exist other histories where A never wrote and guessing `1` would be wrong. This is the core intuition of CAP.

## 4. CP and AP During a Partition

The labels CP and AP summarize design priorities when a partition occurs.

### CP — Prioritizing Consistency and Partition Tolerance

A CP system preserves linearizability by allowing coordination-dependent operations to commit only when required conditions hold, typically a quorum or valid leader. The side unable to reach a quorum waits, times out, or returns an error.

For example, in a three-replica cluster requiring a majority of two replicas:

- If the network splits into a 2-node group and a 1-node group, the 2-node group can continue committing; the isolated node lacks a quorum and cannot commit new writes on its own.
- If a client can reach only the isolated node, requests may fail to be served even though that node is running.
- Once connectivity recovers, the isolated node synchronizes the committed history.

CP does not mean "the entire system always stops working during a partition." The side with a quorum can keep serving. The side lacking enough information to guarantee ordering sacrifices availability.

### AP — Prioritizing Availability and Partition Tolerance

An AP system continues responding to requests on surviving sides even when unable to coordinate with all replicas. This allows both sides to accept differing updates and temporarily hold divergent states.

Example:

- Replica A accepts `displayName = "An"`.
- Replica B concurrently accepts `displayName = "Bình"`.
- When the network heals, the system needs a merge rule: pick one value per policy, preserve version history, or require business-level resolution.

AP often pairs with eventual consistency or a consistency model weaker than linearizability. However, simply labeling a system AP does not guarantee convergence; the system still needs proper replication, versioning, and conflict resolution.

### Comparing CP and AP

| Aspect during partition | CP | AP |
|---|---|---|
| Priority | Linearizability / strong consistency | Responding to requests on surviving replicas |
| Side without quorum | May wait, time out, or reject operations | May continue reading/writing locally |
| Replica state | Prevents committing uncoordinated conflicting histories | Can temporarily diverge |
| After network recovery | Synchronizes committed state | Requires merge/conflict resolution and convergence |
| Primary risk | Requests disrupted on the non-quorum side | Stale reads, write conflicts, or merge overhead |

CP and AP summarize trade-offs, not permanent labels applied uniformly to every operation of a product. One system can use linearizable writes for balances while allowing stale cached reads on less critical screens.

## 5. Why CAP Should Not Be Read Mechanically as "Pick Two of Three"

The slogan "Consistency, Availability, Partition tolerance — pick two" is easily misunderstood. A more accurate interpretation is:

- When the network is not partitioned, a system can provide strong consistency and availability simultaneously.
- When a partition occurs, it cannot guarantee both linearizability and availability for all requests on non-failing nodes.
- Partition tolerance describes how a system handles unreachable message links between network regions; it is not an optional feature flag you can switch off in a real distributed system.

A single-node system with no networked replicas avoids inter-replica partitions, yet that is hardly a useful basis for saying a distributed system "chooses CA" in an environment where networks can split.

### Availability Does Not Mean Every Feature Stays Up

A service may continue answering health checks, serving static content, or allowing cached reads while rejecting quorum-dependent writes. Thus, you must specify which operation and which data object availability refers to.

For instance, `GET /profile` might read from a local cache while `POST /transfer` requires a linearizable commit. An entire API cannot be labeled CP or AP without specifying per-operation semantics.

## 6. Quorums: Coordinating with a Subset of Replicas

Many replicated systems use a **quorum**: an operation is considered complete only after receiving acknowledgments from enough replicas per the protocol.

Suppose there are N replicas, a read quorum of size R, and a write quorum of size W. If:

\[
R + W > N
\]

then every read quorum and write quorum overlap in at least one replica, assuming fixed membership and quorums chosen from the same N replicas.

Example with N = 3, R = 2, W = 2:

- Writes require acknowledgments from at least two replicas.
- Reads query at least two replicas.
- Any two subsets of size 2 from a set of 3 must overlap in at least one replica.

```mermaid
flowchart LR
    subgraph W[Write quorum: W = 2]
        A[Replica A]
        B[Replica B]
    end
    subgraph R[Read quorum: R = 2]
        B2[Replica B]
        C[Replica C]
    end
    B -.->|Overlapping replica| B2
```

Overlap gives a read a chance to encounter evidence of an acknowledged write. Yet the formula `R + W > N` **does not by itself prove linearizability**. The system still needs version/ordering rules, concurrent write handling, selection of the newest value, and commit protocol guarantees. Some systems use a leader or consensus to establish a single commit order.

### Write Quorums and Overlap Between Writes

For any two write quorums to always overlap within N replicas, the simple condition is:

\[
2W > N
\]

This is a *majority quorum*. If N = 3 then W = 2; if N = 5 then W = 3.

Overlap is a helpful building block for preventing two independent write histories from both being treated as valid, yet a protocol is still required to determine order and handle stale replicas. Do not substitute quorum arithmetic for a full system consistency specification. Some systems use *sloppy quorums* that temporarily write to fallback nodes when target replicas are unreachable; in those cases, arithmetic over the nominal N replicas cannot be applied mechanically without understanding how the system defines quorums and hinted handoff.

## 7. Quorums in a Specific Partition

Suppose a cluster has three replicas A, B, C and write quorum is 2.

### 2 + 1 Partition

```mermaid
flowchart LR
    subgraph Majority[Quorum group]
        A[Replica A]
        B[Replica B]
        A <--> B
    end
    subgraph Minority[Non-quorum group]
        C[Replica C]
    end
    A <-.->|Partition| C
    B <-.->|Partition| C
```

Group A/B can reach a quorum and continue committing. C cannot commit quorum-dependent writes because it cannot confirm with another replica. If C unilaterally accepted writes as committed, it could create a conflicting history with the majority group.

### 1 + 1 + 1 Partition

No group has two replicas. A majority-quorum system may have to halt commit-requiring operations on all three sides until connectivity recovers or membership is safely reconfigured.

### 2 + 2 Partition in a Four-Node Cluster

If a quorum requires three out of four nodes, both sides have only two nodes and neither can commit. This is CP behavior: preserving history safety by disallowing commits on any side lacking quorum.

## 8. Consensus and the Role of the Leader

Consensus algorithms such as **Raft** or **Paxos** help multiple nodes agree on an operation history or commit order, even when some nodes crash or the network partitions within model assumptions.

In a typical leader-based model:

1. One node acts as leader within a term/epoch.
2. Clients send writes to the leader.
3. The leader appends entries to its log and replicates them to followers.
4. Once a quorum acknowledges per the protocol, the entry is committed.
5. Nodes apply committed entries in log order.

If a partition splits the cluster, only the side capable of maintaining a quorum and a valid leader can keep committing. Minority nodes may still receive network packets, yet must not treat writes as committed on their own.

### Leader Failover Can Temporarily Reduce Availability

When a leader loses connectivity, nodes must detect the fault and elect a new leader. During election, some requests may time out or retry. Once a new leader is elected, the system resumes from the committed history.

A timeout does not prove the other node is dead; it only indicates no response arrived within the deadline. In asynchronous networks, a slow node and a crashed node can look identical. Consensus protocols use terms, log matching, quorums, and fencing to stop an old leader from continuing to write as if it still held authority.

### Linearizable Reads Also Need Verification

Merely reading from a leader does not automatically ensure linearizability at all times. A leader may need to verify it still holds leadership and knows the latest commit index, such as via read-index or a quorum check; lease-based reads require safe timing assumptions. Reading directly from a lagging follower can often return stale data.

## 9. Business Examples: Choosing Consistency or Availability

### Bank Balances and Transfers

Suppose an account holds 100 units. Client A transfers 80 to another account; simultaneously client B tries to transfer 50 from the same account.

If both sides of a partition accept writes based on the old balance of 100, the system could accept 130 total and produce a negative balance when merged. If the invariant "never spend beyond balance" is mandatory, the operation needs strong commit ordering and atomic balance checks.

A CP design typically requires a quorum/leader for transactions. The non-quorum side rejects or waits, even though some users cannot transact during the partition.

### E-Commerce Inventory

Only one unit of a product remains. Two warehouses or network regions simultaneously receive orders for the last unit. If both accept to preserve availability, the system can oversell inventory.

If overselling is forbidden, reservations need strong coordination or pre-allocated stock ownership (e.g., bounded escrow/stock allocation). If the business permits pending orders awaiting confirmation, the system can accept tentative requests and resolve conflicts later, provided the UI/API clearly reflects "pending" rather than claiming the order is confirmed.

### Social Feeds and Likes

A social feed can tolerate users reading slightly stale updates or likes appearing a few seconds late. The system can prioritize availability and merge updates after a partition. Important causal relationships—such as a comment not appearing before the post it replies to—should still be preserved.

### Distributed Counters

View counts or likes can be incremented locally on multiple replicas and merged using a suitable data type such as a CRDT counter. This is an AP/eventual choice for additive data. Simple addition does not work for every business domain: account balances, limited stock, and remaining seats require different invariants.

| Feature | Key invariant | Common design direction |
|---|---|---|
| Money transfer | No conflicting write history or overspending | Consensus/quorum, linearizable transactions |
| Booking the last item | No confirmed overselling | Coordinated reservation or escrow; if tentative, expose pending status clearly |
| Social feed | Preserve key causal order, tolerate delayed updates | Replication, causal/eventual consistency |
| View counter | Merge increments without losing counts | CRDT or properly associative/commutative merge |

## 10. AP Requires Conflict Resolution and Convergence

If replicas continue accepting writes during a partition, they may hold different values when the network heals. The system must define how to merge them.

Common approaches:

- **Last-write-wins (LWW):** pick a version using timestamps or priority rules. Easy to implement, though updates can be lost and clock skew causes surprising outcomes.
- **Version vectors / vector clocks:** detect before–after vs. concurrent updates; the application or storage layer decides how to merge incomparable versions.
- **CRDTs:** use data structures and merge functions designed to converge once all updates arrive.
- **Application-level conflict resolution:** apply business rules, retain both versions, or ask the user to choose.

Eventual convergence is achievable only if updates are reliably retransmitted and merge rules are consistent. If a system drops updates to a replica or two sides apply non-commutative rules, data may never converge.

AP does not mean data stays permanently wrong. It permits temporary divergence to keep serving; the system needs synchronization and conflict resolution afterward.

## 11. CAP Does Not Define Every Consistency Model

CAP focuses on the clash between linearizability and availability during a partition. It does not capture all weaker models or application-level guarantees.

### Eventual Consistency

Replicas may return differing values during replication lag, yet eventually converge once updates stop and merging finishes. This does not satisfy CAP's C if a read following a completed write returns an old value in a history requiring linearizability.

### Causal Consistency

Causally related operations must be observed in order. Concurrent updates may be observed in different orders. Causal consistency fits feeds, comments, or collaboration, yet does not provide linearizability for all operations by itself.

### Session Guarantees

Read-your-writes and monotonic reads prevent a single client from reading backward in version history within a session. They improve user experience without imposing a global order across all clients.

### Sequential Consistency

Sequential consistency requires all processes to see a common sequential order preserving each process's program order, without necessarily respecting real-time order. C in CAP is usually stronger linearizability.

## 12. CAP and PACELC

CAP focuses on network partition events. Under normal network conditions, systems still balance consistency against latency and throughput.

A commonly cited extension is **PACELC**:

- If there is a **P**artition, the system trades off **A**vailability vs. **C**onsistency.
- **E**lse (when there is no partition), the system trades off **L**atency vs. **C**onsistency.

PACELC highlights that synchronous coordination over a network increases latency even without partitions. It is a supplementary discussion framework, not a replacement for the CAP theorem or the sole classification for every architecture.

For example, reading from a nearby follower offers low latency at the risk of staleness; reading from a leader/quorum is fresher at the cost of extra network round trips. A system can choose different policies per data type or API.

## 13. Common Misconceptions

**"CAP says a system can only pick two properties at all times."** The sharp trade-off occurs when a partition arises. When the network is healthy, systems can provide both strong consistency and availability.

**"C in CAP means every replica always holds identical bytes."** C is linearizable consistency of operation histories, not requiring physical copies to update within the same nanosecond.

**"Availability means the server responds to ping."** CAP availability concerns valid responses for each request to non-failing nodes; passing health checks does not prove every API is available.

**"CP means the entire system shuts down on a partition."** The quorum side can keep operating; the non-quorum side must reject or wait on coordination-dependent operations.

**"AP means zero consistency."** AP can still provide causal consistency, session guarantees, or eventual convergence; it simply cannot guarantee linearizability for all requests during partitions.

**"Quorum R + W > N automatically guarantees linearizability."** Overlap is a useful structural condition, yet you also need version ordering, commit protocols, and concurrent write handling.

**"A database is always strictly CP or AP."** A product can offer multiple read/write modes; evaluate per API, transaction mode, configuration, and partition scenario.

**"A partition just means a server crashed."** A partition is a communication break between nodes; nodes can still be running and serving local requests.

**"A timeout proves a node is dead."** A timeout only indicates no reply arrived in time; the node might be slow or isolated.

## 14. Design Selection Process for a Feature

1. **Identify business invariants:** e.g., non-negative balance, no overselling, comments require a parent post.
2. **Identify operations needing linearizability:** which writes need global ordering? Which reads must see the latest write?
3. **Define partition scope:** which nodes, zones, or data centers can lose connectivity? Which replicas can clients reach?
4. **Choose behavior when lacking quorum:** wait, time out, return error, or accept local writes?
5. **Select replication protocol:** leader/consensus, quorum, multi-leader, or CRDTs as appropriate.
6. **Design conflict resolution:** versioning, merging, LWW, CRDTs, or business workflows.
7. **Define API semantics:** distinguish "request received," "written locally," "quorum committed," and "converged."
8. **Design retries/idempotency:** a timed-out client cannot know if a write committed; use request IDs/idempotency keys to avoid duplicate execution.
9. **Set timeouts and observability:** measure quorum loss, replication lag, conflict rate, leader elections, and stale reads.
10. **Test partitions:** verify the intended side keeps serving and the intended side rejects/waits per design.

## 15. Thought Exercise: Testing a 3-Node Partition

Suppose three replicas A, B, C each store key `inventory = 1`. The cluster uses quorum 2 for commits.

### Scenario 1: Normal Network

1. A client sends a request to reserve the last unit.
2. The leader records the reservation and gets acknowledgments from at least two nodes.
3. The API returns "confirmed" only after the transaction commits per protocol.
4. Subsequent linearizable reads must observe the committed reservation.

### Scenario 2: 2 + 1 Partition

1. A/B can communicate; C is isolated.
2. A client calls the A/B side: the cluster can commit via quorum.
3. A client calls C directly: C must not unilaterally confirm a new reservation.
4. After recovery, C syncs the committed log/state.

### Scenario 3: AP-Prioritized System

1. A and C are partitioned yet both still accept requests.
2. A accepts reservation X, C accepts reservation Y for the same last unit.
3. Both sides reply per their published semantics.
4. When the network heals, the system detects the conflict and applies merge/business rules.
5. If both reservations cannot be honored, one order may transition to pending or be canceled; the API must communicate that clearly.

### Analysis Questions

- Which scenario preserves the invariant "only one reservation is confirmed" during a partition?
- Which scenario keeps accepting requests on both sides?
- If a client times out after sending a write, how do we distinguish a request that never reached the server from a write that committed with a lost response?
- When the network heals, what states must the system inspect and reconcile?

## 16. Testing and Observing Real Systems

CAP experiments can use staging clusters and fault injection to split the network into node groups. Never test partitions by arbitrarily blocking traffic in production.

### What to Measure

- Request success, timeout, and error rates per network partition side.
- Number of confirmed writes and actual quorum size.
- Leader election duration and commit recovery time.
- Replication lag and count of unconverged versions.
- Stale read, conflict, and merge rates.
- Recovery duration after network reconnection.
- Retry rate and percentage of duplicates handled idempotently.

### Assertions to Include

- For linearizable APIs, no read observes state older than a write that completed before the read started.
- Without quorum, CP nodes never return "commit succeeded" for an uncommitted write.
- For AP APIs, responses during a partition match published semantics; conflicts are detected and eventually converge per rules.
- After recovery, no writes acknowledged under the durability contract are lost.
- Retrying with the same idempotency key does not execute two separate business operations.

## Self-Check Questions

1. How are C, A, and P defined in CAP?
2. Why is C in CAP typically understood as linearizability rather than eventual consistency?
3. How does CAP availability differ from server uptime?
4. In the two-replica example, why cannot node B both reply immediately and guarantee linearizability after A acknowledged a write?
5. How do CP and AP differ when a partition occurs?
6. With N = 3, quorum 2, and a 2 + 1 partition, which side can continue committing?
7. What does `R + W > N` guarantee, and what does it fail to guarantee on its own?
8. Why can leader-based consensus make requests temporarily unavailable when the leader is lost?
9. Why does an AP system require conflict resolution?
10. What perspective does PACELC add beyond CAP?

### Answer Hints

- C is linearizable/atomic consistency; A is every request to a non-failing node receiving a valid response; P is tolerance of network partitions.
- Eventual consistency only requires later convergence; linearizability preserves real-time order of completed operations.
- Uptime measures service/host status; CAP availability examines per-request responses under network faults.
- B does not know the write on A occurred; returning stale data violates consistency, while waiting/rejecting sacrifices availability for that request.
- CP rejects/waits on the non-quorum side to preserve consistency; AP keeps responding and can diverge.
- The two-node group has a quorum; the isolated node cannot commit with quorum 2.
- `R + W > N` ensures overlap between read and write quorums under fixed membership; it does not create a linear commit order by itself.
- Nodes must elect a new leader and verify logs/quorums before resuming safe commits.
- Sides may accept concurrent updates and thus require merging to converge.
- PACELC adds the latency vs. consistency trade-off when no partition exists.

## Key Takeaways

CAP states that when a network partition actually occurs, a distributed system cannot simultaneously guarantee linearizability and responses for every request to non-failing nodes. CP prioritizes consistency by requiring quorums/leaders and rejecting or waiting on sides without quorum; AP prioritizes availability by continuing to serve, tolerating temporary divergence, and resolving conflicts later. Quorums ensure overlap among replica subsets, yet only work alongside commit protocols, version ordering, and proper concurrent-write handling. Identify business invariants before selecting a model: balances and inventory may require strong coordination, while feeds or counters can tolerate later convergence. CAP is a tool for analyzing behavior during partitions, not a simplistic label for an entire database product.
