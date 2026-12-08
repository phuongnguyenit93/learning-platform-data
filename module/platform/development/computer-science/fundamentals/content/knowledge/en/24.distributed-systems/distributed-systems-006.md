# Network Partitions and Understanding the CAP Trade-off Correctly at an Introductory Level

An online learning platform deploys its services across two data centers so learners can still access the platform when one location experiences an outage. Normally, data is replicated between the two locations so the application returns results quickly and conveniently. But one day, the connection between the two data centers breaks: each side can still serve some learners, yet can no longer reliably exchange information with the other side.

Suppose a learner completes lesson L10 in data center A, while an instructor updates the viewing permissions for L10 in data center B. If both data centers respond with success immediately while unable to contact each other, the application may **no longer guarantee that all operations are observed as a single shared copy of data**. If the system wants to uphold a strong read–write rule for that data, it may need to **reject or delay certain operations** until sufficient coordination information is available.

That is the situation the **CAP theorem** helps explain. Yet CAP is often misstated as "a database must pick any two of three: Consistency, Availability, Partition tolerance." That phrasing easily leads beginners to think they can arbitrarily opt out of network partition tolerance, or that a consistent system is always slow while an available system always returns wrong data. Reality is far more subtle.

This lesson, **"Network Partitions and Understanding the CAP Trade-off Correctly at an Introductory Level,"** part of the **Distributed Systems** chapter in the **COMPUTER_SCIENCE_FUNDAMENTALS** module, explains the three properties in their technical context, analyzes operation-history scenarios, quorums, leaders, and replicas, and connects them to learning progress, certificate issuance, authorization, APIs, networking, operating systems, and durable data. The goal is **to know how to ask the right questions when a distributed network splits**, rather than using CAP as a product marketing label.

## 1. Distributed systems start with multiple machines and messages

### 1.1. One machine vs. multiple machines

On a single machine, threads can share RAM and use synchronization primitives such as a mutex to protect a variable. In a distributed system, processes on different machines typically communicate by sending **messages over a network**, and each machine has:
- Its own memory and processes.
- Its own clock, operating system, and scheduler.
- Its own independent ability to crash or restart.
- Its own network queues, connections, and timeouts.
- A portion of the data or a replica of the data.

You cannot assume that separate machines instantaneously read the same RAM variable or that a local mutex is enough to coordinate all updates.

### 1.2. Why replicate data?

A service may deploy data across multiple replicas because:
- It wants to reduce response time for users across multiple geographic regions.
- It wants the system to keep operating when one machine fails.
- It wants to distribute read load.
- It wants protection against certain hardware failures.
- It wants to perform maintenance with minimal disruption.

However, each new replica raises another question: **when one replica receives a new record, when do other replicas learn about it, and in what order?** This is a problem of communication, consistency, and recovery, not merely copying bytes.

### 1.3. A simple architecture

~~~text
                Users
                /   \
               /     \
              v       v
        Data Center A  Data Center B
          Replica A      Replica B
               \          /
                \        /
            State synchronization
~~~

Normally, A and B can send messages and agree on state according to a protocol. When the link between A and B breaks, both sides may still receive user requests, yet cannot immediately know what the other side is doing.

**The fact that a machine is still running and a service can still serve requests does not mean the overall system can satisfy every data guarantee.**

### 1.4. Important failure types

- **Crash failure:** A machine or process stops operating.
- **Message loss:** A message is dropped.
- **Message delay:** A message arrives later than expected.
- **Network partition:** Two groups of nodes cannot reliably exchange messages for a period of time.
- **Clock skew:** Clocks on different machines are not completely synchronized.
- **Byzantine behavior:** An actor may send false information or behave arbitrarily, requiring a different fault model.

CAP focuses on communication being partitioned in a distributed model, **not** a theorem for handling every kind of attack or every performance problem.

## 2. What is a network partition really?

### 2.1. Defined by communication ability

A **network partition** occurs when a subset of nodes in the system cannot exchange messages with nodes in another group under the system's required assumptions, while some nodes remain active and continue receiving requests.

~~~text
Before partition:

     Node A <-----------> Node B
        \                   /
         \                 /
          +---- Node C ----+

During partition:

     Group 1                Group 2
    Node A <---> Node C      Node B
           X X X X X X X X
        Unable to communicate
~~~

The broken path can occur between data centers, availability zones, or network clusters, or due to firewalls, routing, congestion, or control-plane mechanisms preventing messages from arriving. Not all nodes necessarily stop running.

### 2.2. A network partition is different from a crash

If Node B stops operating completely, it cannot respond to requests. If B is still running but isolated from A and C, B **can** receive requests from clients on its own side and attempt to process them.

From Node A's perspective, when no response arrives from B, A may find it hard to distinguish whether:
- B has crashed.
- The network is dropping packets.
- B is very slow.
- Messages are being delayed.
- B is isolated in only one direction.

This is why **a timeout is a signal of suspicion**, not definitive proof that the other node is dead.

### 2.3. Partitions can be asymmetric

The path A→B may work while B→A fails, or one type of traffic may pass through while another is blocked. In reality, topologies can be more complex than "sliced in two by a straight line."

Therefore, protocols must consider **the ability to exchange messages successfully according to their rules**, not merely a one-way successful ping.

### 2.4. A slow network can look like a split network

Suppose server A sets a 500 ms timeout. A message from B takes 2 seconds to arrive. A may conclude that B did not respond within its deadline. Yet B has not necessarily crashed or lost connectivity permanently.

In a distributed system, **you cannot deduce "permanently lost" solely from not having received a response yet** without bounded-delay assumptions or stronger failure mechanisms.

### 2.5. Why can't you simply "avoid P"?

An application running across multiple networked machines always faces the possibility that a communication path fails. Designers can:
- Add redundant network links.
- Place machines within the same zone.
- Use multiple providers.
- Choose a better topology.
- Monitor and recover quickly.

Those measures **reduce the probability or duration of partitions**, but they do not turn the network into a medium that never loses messages. When a partition truly occurs, the system still must decide **which operations to serve and with what guarantees**.

## 3. What is CAP, and what does the theorem actually say?

### 3.1. The three letters in CAP

- **C — Consistency:** In the context of the CAP theorem, this typically refers to strong consistency like **linearizability** for a distributed object, which can be pictured as a single copy with an operation order respecting real time.
- **A — Availability:** By the theoretical definition, **every request sent to a non-failing node must eventually receive a response**, even during a partition—not merely "99.9% API uptime" as availability is used in operations.
- **P — Partition tolerance:** The system continues operating under a model in which **messages between some groups of nodes may be lost or arbitrarily delayed**, and its behavior must be analyzed under that condition.

You must read both the definitions and the assumptions of the model. In particular, **CAP-C is not the C in ACID**; they relate when designing databases, but they are not the same definition.

### 3.2. A correct introductory statement

A useful statement is:

> When the network is partitioned, a system with data replicated across sides cannot simultaneously always return a successful response to every request on non-failing nodes and maintain a linearizable read–write history for the same object if those operations require coordination that cannot occur across the broken link.

This statement must be understood in terms of **the model and operations under consideration**, not as a ban forbidding all servers from responding with anything at all.

### 3.3. Why "pick two of three" is misleading

The popular phrasing:

~~~text
Pick C + A, or C + P, or A + P
~~~

causes three common misunderstandings:

1. **P is not an optional feature** for real distributed systems: partitions can happen whether you want them or not.
2. **The core trade-off appears during a partition** for operations that require communication across the broken boundary. When the network is healthy, many systems can provide both strongly consistent reads/writes and successful responses under normal load and failure conditions.
3. **C and A are not absolute on/off switches** for a product: different APIs, keys, operation types, consistency levels, and client locations can exhibit different behavior.

A more effective question to ask is:

**"When replicas cannot exchange messages, which operations must preserve a single global data order, and which operations are allowed to return results from local state?"**

### 3.4. CAP does not say whether the network is fast or slow

CAP is a result about **which properties can be guaranteed under communication failures**, not an estimation formula for:
- Bandwidth in Mbps.
- P95 API latency.
- Database throughput.
- Cloud cost.
- Optimal replica count.

Performance characteristics can be affected by consistency mechanisms, but to know actual speed you must measure and analyze **quorums, round-trips, disk I/O, serialization, indexes, and workload**.

### 3.5. CAP is not the entirety of distributed systems theory

Real systems must also account for:
- Durability and backups.
- Consistency levels more specific than linearizability/eventual.
- Multi-object atomic transactions.
- Isolation.
- Failure recovery.
- Network latency outside partition scenarios.
- Security and authorization.
- Operational cost and scalability.
- Per-request SLO targets.

CAP is **a focused reasoning tool**, not a complete database selection checklist.

## 4. Consistency in CAP: reading and writing as if there were one copy

### 4.1. Shared objects and operation histories

Let us start with a simple key:

~~~text
Key: lesson:L10:visibility
Initial value: public
~~~

Two replicas A and B both hold a logical copy of this key. The application has these operations:
- WRITE(key, newValue).
- READ(key), returning a written value according to the contract.

To analyze consistency, we examine **when each request starts, when it returns a response, the value observed, and overlaps between operations**. You cannot just look at the state at the end of the day.

### 4.2. Linearizability: atomicity in real-time order

An operation history is called **linearizable** if every completed operation can be imagined as taking effect instantaneously at **some single point between its invocation and its response**, such that:

1. The operations obey the **sequential specification** of the object.
2. If operation X **completes before** operation Y **begins**, X must precede Y in the logical order.
3. Overlapping operations may be ordered in any way consistent with the results and specification.

This is **a property of the observed history**, not a requirement that there literally be one physical copy or that every node writes to RAM at the same instant.

### 4.3. Example of a linearizable history

~~~text
Time ------------------------------------------------>

Client A: WRITE(x = 7) ------- OK
Client B:                          READ(x) ---> 7
~~~

WRITE returned OK **before** READ started; if READ on the same object returns 7 and there are no other writes, the history is consistent with linearizability.

The next example can also be valid:

~~~text
Client A: WRITE(x = 7) ----------- OK
Client B:           READ(x) ------------> 0
~~~

Because READ starts while WRITE is still in progress, the two operations **overlap**; READ returning the old value can fit a sequential order that places READ before the linearization point of WRITE. You cannot conclude a violation merely by looking at start timestamps without considering execution intervals.

### 4.4. Example of a violation after a completed WRITE

~~~text
Initially x=0

Client A -> Replica A: WRITE(x=7) ---> OK

                       Some time later

Client B -> Replica B: READ(x)  -----> 0
~~~

If there were no other writes, a successful WRITE completed before READ started, yet READ observed 0. Under a single-key register model with an interface promising linearizability, this history is **invalid**.

An eventual consistency system might still treat READ 0 as **valid under its weaker contract**. The issue lies in the **promised guarantee**, not that reading stale data is a bug in every system.

### 4.5. Linearizability does not mean every read sees the "exact wall-clock latest"

Two clients do not share perfectly synchronized clocks. The definition relies on the actual ordering of **invocation and response events** (real-time precedence), not requiring server timestamps to match.

A read overlapping a write may observe either the old or the new value depending on a valid ordering. You should not equate linearizability with "all replicas update bytes at the same physical instant."

### 4.6. Single-object reads differ from multi-object transactions

CAP is typically introduced using a replicated **read/write register**. A database may provide linearizable operations for a single key without **automatically implying atomic transactions across multiple keys**.

For example:
- Key A is remaining seats.
- Key B is a learner's enrollment.

Updating both as a transaction requires appropriate atomicity/isolation scope. **Strong consistency per key does not automatically create atomic multi-key transactions.**

### 4.7. Linearizability differs from serializability

- **Serializability:** Transactions produce results equivalent to some valid sequential order, though the basic definition does not require respecting real-time order between non-overlapping transactions.
- **Strict serializability:** Combines serializability with real-time ordering; stronger than basic serializability.

These two properties belong to transaction analysis. **Linearizability** is usually stated for operations on objects; when discussing transactions, one must specify the history and abstraction being applied.

Do not equate **CAP-C** with the entire **Consistency letter in ACID**, which concerns preserving defined validity invariants across state-transforming transactions.

## 5. Availability in CAP: not just uptime

### 5.1. Definition in the theoretical model

In the CAP formulation, availability is typically understood as:

> Every request sent to a **non-failing** node must eventually receive a valid response for the operation, even under the partition conditions of the model.

If a replica is alive and receives a request, yet waits forever because it must hear from an isolated replica, it **does not satisfy** this availability property. Returning an "unavailable" error to every request should not be treated as achieving both operation availability and consistency for free: one must distinguish normal operation responses from refusals/unavailable errors.

### 5.2. Operational availability is a different concept

An SLO might state "99.95% of requests in a month return HTTP 2xx or 3xx within 300 ms." This is **operational availability**, which has a time window, scope, and measurement method.

CAP-A does not by itself specify:
- 99.95% uptime.
- P99 under 300 ms.
- Monthly error budgets.
- Zero request timeouts in production.

Do not swap the two concepts interchangeably in architectural discussions.

### 5.3. Does an error response count?

In real systems, returning HTTP 503 or a "no quorum" error can be a way to **keep data safe**, acknowledging that the request cannot be served under the strong contract at that moment. That is **not** the same outcome as completing a write successfully.

If a user asks "can I read this lesson?", a server replying "temporarily unable to verify permissions" is a valid HTTP response at the protocol layer, yet **not a successful completion of the lesson-read request**. You must specify which kinds of outcomes an availability metric counts.

### 5.4. Rejecting writes while still serving reads can be a sound policy

A system can allow:
- Reading public metadata from cached replicas.
- Disallowing access-permission updates when quorum is lost.
- Reading payment state from a leader with quorum.
- Buffering telemetry writes temporarily if policy allows.
- Refusing certificate issuance until uniqueness can be verified.

Therefore, you do not have to choose between "shut down the entire database" and "let the entire database return stale data." **The trade-off can be made per endpoint, data type, and operation.**

### 5.5. Assumptions that must be stated explicitly

If no node is reachable from the client, the service cannot return a response regardless of how good replication is. Availability in CAP is defined within **a model where nodes are active and requests reach those nodes**.

In operations, DNS failures, load balancers, offline clients, firewalls, credentials, CPU exhaustion, and countless other causes also make an application unreachable. CAP **does not cover every form of unavailability**.

## 6. Intuitive proof of the CAP trade-off using two replicas

### 6.1. Setup

Suppose two replicas A and B both serve the same key x:

~~~text
Initially:
    A.x = 0
    B.x = 0

Link A <----X----> B is broken.
~~~

At this moment, one client can still connect to A, and another client can still connect to B. The replicas cannot send messages across the break to learn each other's state.

### 6.2. A client writes at A

~~~text
Client 1 --> A: WRITE(x=1)

A chooses to return OK before receiving confirmation from B
=> A.x can be 1
=> B.x remains 0 while communication is down
~~~

If the system requires **the write to succeed on both sides**, A cannot know whether B has seen the value 1 while the link is broken. A can wait or reject, thereby trading off availability for WRITE at A.

### 6.3. A client reads at B

~~~text
After A has returned WRITE OK

Client 2 --> B: READ(x)

B knows only its local state x=0
~~~

B has two design choices:

- **Return x=0 immediately:** The read succeeds using local data, yet violates linearizability if READ started after WRITE(x=1) already completed.
- **Wait for coordination or reject the read:** Preserves the guarantee of not returning stale data under the strong contract, yet the read request at B has no available successful result during the partition.

B cannot distinguish two worlds from its local state alone:
1. A never received a WRITE.
2. A received and acknowledged WRITE(x=1), but the message could not reach B.

This is the **indistinguishability argument**: if two different histories look identical to B, B cannot return the same value and simultaneously satisfy both old and new requirements in every history.

### 6.4. What if A does not return WRITE OK?

If A chooses to wait for B's confirmation before reporting success, the system can **preserve strong consistency**, yet the client at A will be delayed or receive an error while the network remains unrecovered. This is **prioritizing C while P occurs**, accepting reduced operation availability.

### 6.5. Why can't you wait "just a little bit to find out"?

There is no guarantee of when the network will recover under an unbounded partition model. Waiting 1 second, 10 seconds, or 1 hour does not turn an undeliverable message into a confirmed one.

A timeout only defines **how long to wait before giving up**, not proof that the other side had no new writes. If you skip confirmation and report OK, you have chosen a different consistency contract.

### 6.6. A decision diagram

~~~text
                    Partition occurs
                           |
                           v
               Does the request require
               globally consistent state?
                  /               \
                Yes                No / stale allowed
                 |                       |
                 v                       v
      Quorum / enough coordination?   Can serve locally
          /              \            under weaker contract
        Yes               No
         |                 |
         v                 v
    Process and       Wait / reject
     return OK       some operations
~~~

This diagram is **a way of thinking**, not an algorithm ready to implement for every system. Operations that only read immutable data or only touch local information can have different guarantees, and a quorum alone does not automatically make every design linearizable.

### 6.7. Do not look only at the final value

After the network reconnects, both replicas may converge to x=1. Yet if during the partition B returned x=0 after A reported WRITE OK, **the history already violated linearizability**. Eventual convergence does not erase past observed histories.

Conversely, a system may reject writes during a partition and succeed after recovery; temporary interruption does not prove that data was lost or corrupted.

## 7. CP: prioritizing strong consistency when a partition happens

### 7.1. CP is shorthand, not an absolute label

In common classification, **CP** refers to a system that strives to preserve strong consistency during a partition, accepting that **some requests cannot be served successfully** when nodes cannot coordinate sufficiently.

Examples:
- Disallowing new writes on an isolated replica without quorum.
- Blocking or rejecting certain reads that require the latest state.
- Allowing only the side with a valid leader/quorum to continue processing.
- After connectivity recovers, syncing lagging nodes before serving operations that demand strong consistency.

This does not mean every request on every node is always rejected. **The side with quorum may continue serving**, while the isolated side lacking the required conditions must wait or return errors.

### 7.2. Three-replica cluster example

~~~text
Initially:
    A <----> B <----> C
    A, B, C share the same committed log/state.

Partition:
    [ A <----> B ]   X   [ C ]

Group A-B: 2 of 3 nodes
Node C:    1 of 3 nodes
~~~

Under a protocol requiring a majority quorum of **2 out of 3** to commit writes, group A-B can have enough nodes to make progress. Node C cannot commit writes that require a majority on its own.

If a client can only reach C, a WRITE requiring linearizability may have to return "no quorum/temporarily unavailable." That is **trading off availability on the minority side**, not losing all data.

### 7.3. Why a single leader alone is not enough

A system may designate A as leader, yet when A is isolated by a partition, the remaining nodes must decide **whether they may elect a new leader** and when the old leader loses authority to commit.

Without terms, quorums, or a mechanism partitioning write authority, **split brain** can occur: two nodes both believe they are leader and both confirm writes that cannot be consistently ordered.

A safe leader requires proper **election, log ordering, commit, and recovery protocols**, not merely an `isLeader` boolean variable in RAM.

### 7.4. Reads on the quorum side must also follow protocol

A consensus system having a majority does not automatically mean any follower in the majority may serve a local GET as a linearizable read. A follower may lag behind or not yet have applied the corresponding log entry.

A **linearizable read path** may require:
- Reading through a leader whose leadership has been verified.
- An appropriate quorum/read-index verification step.
- A leader lease under strict timing assumptions and a proven contract.
- Waiting for the state machine to apply committed log entries.

Implementations vary across systems. **A write quorum does not automatically make every local read strongly consistent.**

### 7.5. When to prioritize CP

Operations that may need strong guarantees:
- Not enrolling beyond remaining seat capacity.
- Not issuing two certificates with the same identifier when forbidden by the domain.
- Not allowing an account whose permissions were revoked to keep accessing sensitive data due to a stale replica.
- Updating financial transaction state.
- Transferring ownership of an exclusive resource.

Even so, "CP" does not automatically guarantee these invariants: you also need **transactions, uniqueness constraints, and authorization** at the proper scope.

### 7.6. CP does not solve every problem

A system maintaining linearizability for key x can still:
- Lose data due to missing backups or weak durability settings.
- Return HTTP errors from overload even without a network partition.
- Have broken multi-key transactions.
- Leak data through an API with faulty authorization.
- Suffer very high P99 latency.
- Encounter application-level deadlocks.

CAP-C is an important property, **not a blanket guarantee for all aspects of safety**.

## 8. AP: prioritizing continued service under partitions

### 8.1. AP usually means accepting weaker consistency

In common classification, **AP** refers to active nodes continuing to serve requests while unable to coordinate across a partition, in exchange for not always providing a linearizable read–write history for replicated data.

~~~text
A and B are partitioned:

A receives WRITE(status="done") -> OK at A
B receives READ(status)         -> may observe "pending"

After network recovery:
A and B exchange changes, reconcile, or converge
~~~

If the application specifies eventual consistency, B observing "pending" for a time **can be allowed behavior**. However, you must define how convergence works, how conflicting writes are handled, and the sync conditions or deadlines; AP does not mean "any result is fine."

### 8.2. Availability depends on the operation type

If an API only needs to read a local replica, it can keep returning data right away. But if an API requires **issuing a certificate only when all global conditions hold simultaneously**, returning success without checking those conditions can violate business rules.

A system can **offer a local-write API** with weak guarantees for logging, while disabling an API requiring strong uniqueness. You do not have to force the whole application into a single strategy.

### 8.3. Examples suited to delayed synchronization

Some workloads tolerate bounded staleness:
- Approximate view counts.
- Recommended lesson lists.
- Interaction statistics not used to grant permissions.
- Online/presence status displayed to other users.
- Telemetry that can be uploaded when connectivity returns.

These choices must explicitly state the **acceptable staleness** and what happens when local data is not yet updated. If an interface reports "durably and globally saved" when it only accepted data into local RAM, that is a contract violation, not a disciplined AP choice.

### 8.4. Both sides writing: conflicts must be handled

Suppose two replicas concurrently receive profile updates:

~~~text
A: displayName = "An"
B: displayName = "Anh"

Network recovers -> Two different values
~~~

Several policies exist:
- Choose one version according to a deterministic order.
- Keep both versions and ask the user to choose.
- Merge changes on non-conflicting fields.
- Use CRDTs for suitable data types.
- Route business conflicts to an authoritative source.

**There is no universal merge algorithm that preserves every business rule.** A merge rule for a display name cannot simply be reused for an account balance.

### 8.5. Eventual consistency does not automatically mean "every write succeeds"

If a client writes to a local replica, that node may run out of disk space, crash, or reject unauthorized access. AP does not make storage infinite or eliminate application errors. CAP availability assumes non-failing nodes and valid responses, **not guaranteeing that every operation succeeds regardless of hardware failures or invalid inputs**.

If durability across single-node loss is required, a local write ACKed by a single replica may not suffice. You must separate **acceptance, replication, acknowledgment, and durability**.

### 8.6. When to prioritize AP

It may make sense if:
- The highest priority is continuing to accept local activity under faulty networks.
- The application can explain and handle conflicts.
- Operations are commutative/monotonic or have a clear merge model.
- Stale data does not leak permissions, spend money, or oversell limited resources.
- Mechanisms exist after failure to sync, audit, and repair discrepancies.

If there is no way to reconcile data, "choosing AP" may simply **push the difficulty onto the recovery phase**.

## 9. What does "CA" mean in CAP debates?

### 9.1. Why CA/CP/AP is not an arbitrary menu

If a system has **a single copy**, there is no partition between multiple replicas of the same object, so it can offer certain strong consistency guarantees and serve requests while that node is alive. Yet when that single node fails, availability drops, and the system has not solved multi-replica behavior under network loss.

If a multi-node system assumes **connectivity never fails**, it can also be designed for consistency and availability under specific conditions. Once that assumption no longer holds, the system must **define behavior under partitions**.

Thus "CA" in classification tables usually means **not treating partitions as a scenario to tolerate**, not a magical database type immune to broken links.

### 9.2. Is "no need to tolerate partitions" a valid choice?

You can choose a single-node deployment to avoid replica divergence risks. But you cannot use that decision to claim a multi-region service **will never be partitioned**. Whenever a network connects coordinating processes, partitions remain a risk.

An architecture may **fail stop** when detecting lost communication instead of trying to operate in every situation. That is a **failure-response policy**, not a denial of physical reality.

### 9.3. Do not call a product CA just because tests saw no partitions

A test with 100% of packets arriving on time does not observe the CAP trade-off. To understand behavior under partitions, you must test:
- Nodes not receiving messages.
- Nodes split into separate groups.
- Reads and writes directed to each side.
- Network recovery with conflicting writes.
- In-flight requests during state transitions.

**Success on the happy path provides no evidence that a system preserves both C and A during a partition.**

## 10. Comparison table of partition behaviors

| Scenario | Prioritizing C (CP model) | Prioritizing A (AP model) |
| --- | --- | --- |
| Minority side cannot reach majority | May reject or wait on writes needing quorum | May accept local writes under a weak contract |
| Reading data updated on the other side | May wait or reject if freshness cannot be verified | May return an older version |
| Both sides modify the same key | Tries to prevent two independent writes from both strongly committing | Requires a conflict/merge policy afterward |
| When network recovers | Syncs lagging nodes to committed log/state | Exchanges updates and reconciles |
| Data highly sensitive to stale reads | Better suited if read and permission paths are properly controlled | Risky if uncontrolled local stale data is used |
| Telemetry / approximate recommendations | May not need strong guarantees | Can fit well if staleness is acceptable |
| Other operational faults like disk full | Can still fail | Can still fail |
| Automatically enforces business invariants | No | No |
| Guarantees backup/restore | Not from the CP label | Not from the AP label |

This table is a **decision model**, not a product ranking. A single database may support multiple consistency levels by configuration or per operation. Within one service, different kinds of data may require different policies.

### 10.1. Better questions than "should we choose CP or AP?"

Write down:
- "While two regions cannot communicate, may learners **save personal notes** to a local replica?"
- "While quorum is lost, may the system **issue new certificates**?"
- "If profile copies A and B are both edited, can the software **merge** them or must a user decide?"
- "May a **read-permissions** request receive a stale replica?"
- "Does a write ACK mean data is in **RAM, disk, a quorum, or an authoritative durable store**?"

Answering these questions yields a far more concrete design than picking a two-letter label.

## 11. Quorums: why more replicas do not always mean more writable sides

### 11.1. A quorum is the required number of acknowledgments

A **quorum** is a sufficient set of members for an operation to proceed under a protocol. For example, in a cluster of N=5 replicas, a majority quorum protocol requires:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
=\left\lfloor\frac{5}{2}\right\rfloor+1=3.
\]

A side with only two nodes will **lack a majority**. A side with three nodes can make progress if the protocol's remaining conditions are satisfied.

### 11.2. The intersection property

With N=5, any two subsets of **at least three members** drawn from the same set of five nodes must share at least one common member.

Reason: if two three-node sets were disjoint, six distinct nodes would be required in total, contradicting N=5.

In general, for two subsets R and W chosen from the same N replicas:

\[
R+W>N
\]

is a **sufficient condition for the two sets to overlap** if the sets are indeed drawn from the same N members under the simple model.

The intersection property is a **crucial building block** when designing quorums, yet **does not by itself guarantee linearizability**.

### 11.3. The 3–2 split example

~~~text
N=5:
  A, B, C, D, E

Partition:
  Group 1: [A, B, C]  = 3
  Group 2: [D, E]     = 2

Majority quorum = 3
~~~

If the protocol requires a majority to commit:
- Group ABC has enough nodes numerically.
- Group DE cannot commit a majority-required write on its own.

However, if ABC lacks a valid leader, nodes have not elected a leader yet, or storage is slow, it still may not succeed immediately. **Having enough nodes does not guarantee instant progress.**

### 11.4. The 2–2 split example

With N=4 and majority quorum Q=3:

~~~text
Partition:
  Group 1: [A, B]
  Group 2: [C, D]

Each group has 2 < 3.
~~~

Neither group has a majority, so a protocol requiring a majority will not commit new writes using only those groups. This is why odd node counts are commonly used for consensus clusters: for the same node-failure tolerance, an even number of voters may not increase write availability as beginners expect.

Still, choosing 3 versus 5 voters depends on quorum latency, failure domains, and cost; **more nodes do not automatically make a system more available**.

### 11.5. R, W, and N in quorum read–write mechanisms

One family of replica designs uses:
- N: desired number of replicas.
- W: replicas required to acknowledge a write.
- R: replicas required to participate in a read.

There is an intuitive rule:

\[
R+W>N.
\]

It ensures that read quorums and write quorums overlap in a model with **fixed quorums over the same set of replicas**. With N=3, R=2, W=2, a read across two replicas and a write acknowledged by two replicas will share at least one replica.

Yet **you must not conclude from this inequality alone that every system using R=2, W=2 is linearizable**. You must examine:
- Ordering of concurrent writes.
- When a write is considered committed.
- Whether reads perform reconciliation/read repair.
- Whether replicas can return uncommitted versions.
- Whether quorums are truly over the same node set or use sloppy quorums.
- Membership changes, failures, and hinted handoff.
- Whether there is a sufficiently strong leader/consensus or read protocol.

### 11.6. A quorum is not "voting on the most common value"

If two replicas hold x=10 and a third holds x=8, a read quorum does not mean "two votes for 10 win" is always right. One replica might hold the newest value not yet propagated, or versions might have different causal histories.

A quorum is **part of a protocol**, not a naive majority poll over returned values.

### 11.7. Quorums and latency

If three acknowledgments out of five nodes are required, response time can depend on the **third-fastest acknowledging member** in the group being awaited, along with network RTT, disk durability, and scheduling. If one replica is very slow, the protocol may use other nodes to form the quorum, depending on architecture.

Increasing W can broaden acknowledgment coverage, yet impacts latency or availability under faults. That is an operational trade-off to measure, **not a CAP formula for throughput**.

### 11.8. Quorum membership must follow rules

When adding or removing replicas, two sides may have **different views of the member list**. If each side computes a majority over an uncoordinated old or new set, the intersection property can break.

Consensus protocols handle reconfiguration with special membership rules, such as **joint consensus** in some designs. Do not independently change N from 3 to 5 on individual nodes and assume quorums stay valid.

## 12. Leaders, Raft, and replicated state machines at an introductory level

### 12.1. The idea of a replicated log

One way to build a strongly consistent service is to have nodes agree on **the order of commands** in a log and apply them to the same deterministic state machine.

~~~text
Committed command log:
  1. CreateLesson(L10)
  2. SetVisibility(L10, private)
  3. RecordCompletion(U42, L10)

Replica A applies 1 -> 2 -> 3
Replica B applies 1 -> 2 -> 3
Replica C applies 1 -> 2 -> 3
~~~

If commands share the same order and update logic is sufficiently deterministic, replicas can produce the same logical state under the model.

### 12.2. What problem does Raft solve?

**Raft** is a leader-based consensus algorithm enabling replicas to agree on a log under specific assumptions about crash and network faults.

Key ideas:
- **Leader election** via terms.
- **Log replication** from leader to followers.
- **Committing** entries under the protocol's quorum and safety conditions.
- **Safety** of committed log entries across leader changes.
- **Recovery** when a node returns and receives missing log entries.

Raft is not a mechanism that automatically makes every business API correct; the application still must **build its state machine and read/write paths** properly on top of the log.

### 12.3. How is a write processed?

~~~text
Client sends WRITE(x=7)
          |
          v
        Leader
          |
          | proposes log entry
          v
 Followers receive entry
          |
          | enough acknowledgments per commit rules
          v
    Entry is committed
          |
          v
State machine applies change
          |
          v
   Client receives success
~~~

This is a conceptual diagram and cannot serve as an exact Raft implementation. Raft's commit conditions involve terms and log matching, not merely counting any three isolated ACKs. A leader must also track application status before replying if the response depends on the command's effect.

### 12.4. Safety and liveness of consensus

**Safety:** Two valid leaders must never produce conflicting committed decisions in the history for the same log position under the protocol.

**Liveness:** The system eventually makes progress if enough nodes remain operational and messages are delivered under suitable timing conditions and scheduler behavior.

In a purely **asynchronous network with no delay bounds**, you cannot unconditionally guarantee when leader election or commit completes. In practice, Raft uses randomized timeouts and relies on periods of sufficient network stability to make progress.

### 12.5. Losing a leader can create a service gap

When a leader crashes or becomes isolated:
1. Followers detect missing heartbeats past a timeout.
2. A candidate starts an election.
3. If a majority and log conditions are met, a leader can be elected.
4. Clients switch to the new leader or retry via the appropriate mechanism.

This process creates **a period of reduced availability or increased latency**, even though the cluster eventually continues. CAP does not say how many milliseconds a leader transition takes; that is a design and measurement target.

### 12.6. An old leader may still be alive

An old leader on the minority side may still:
- Have its process running.
- Receive requests from local clients.
- Not yet know that the majority side elected a new leader.

A safe protocol prevents the old leader from **committing conflicting writes without a majority**. Yet if it received a request and then timed out, the client must treat **the write status as uncertain**, rather than blindly retrying an operation with side effects without idempotency.

### 12.7. Consensus does not mean every DB must use Raft

There are many protocols and models:
- Paxos/Multi-Paxos and other consensus variants.
- Raft.
- Primary–backup with its own failure model and limitations.
- Asynchronous replication.
- Leaderless quorum replication.
- CRDTs/gossip.
- Log replication tailored to specific database designs.

Choose based on consistency/durability levels, latency, partition behavior, and operational requirements. **You do not necessarily need consensus for every cache or approximate counter.**

## 13. Split brain and fencing: two sides believing they hold authority

### 13.1. What is split brain?

**Split brain** occurs when multiple parts of a system believe they simultaneously hold control or write authority over a resource that ought to be managed exclusively, leading to competing decisions.

For example:
~~~text
A thinks it is primary
B also thinks it is primary

A confirms update x=1
B confirms update x=2
~~~

Without a unified commit order or suitable reconciliation protocol, the history can violate invariants.

### 13.2. Why heartbeat timeouts are not enough

Node A receives no heartbeat from B for 5 seconds. A **has no proof** that B has completely stopped; the A↔B network link may simply be cut. If A grants itself primary authority while B retains its old authority, two primaries may coexist.

The fix is not merely increasing the heartbeat timeout. Longer timeouts reduce some false suspicions yet slow down failover; the fundamental issue is **coordinating authority**.

### 13.3. Leases and time limits

A **lease** grants permission to use a resource for a time interval under a protocol. A system may use leases to avoid consulting a coordinator before every operation, but this requires assumptions about:
- Clocks and clock skew.
- Lease renewal.
- Processing time.
- Network delay bounds.
- Client behavior after lease expiration.

If a process stalls due to a long GC pause or OS scheduling delay, its lease may expire and be granted to another node while the old process **does not yet know**. When the old process resumes, it may still attempt to write to the resource.

### 13.4. Fencing tokens

An important solution is a **fencing token**: each grant of authority includes a token that increases according to an authoritative order; the target system rejects any operation carrying a token lower than a token already accepted.

~~~text
A receives lease token 41
A stalls for a long pause

A's lease expires
B receives lease token 42
B sends write with token 42 -> succeeds

A wakes up
A sends write with token 41
Storage checks: 41 < 42 -> rejected
~~~

Requirement: **the storage or target resource must enforce token checking safely**. Issuing tokens that the resource does not verify will not prevent stale operations.

### 13.5. Fencing differs from a distributed mutex

A distributed lock can announce "A currently holds the lock." Yet if A cannot be forcefully stopped from acting after the lock expires, that lock **does not prevent a stale actor from mutating external resources**.

Fencing lets the target resource detect stale writers. You still need transactions/idempotency rules and domain-level authorization state handling.

### 13.6. Example in a learning platform

A worker is granted authority to run grading job J7. Worker A stalls for a long pause, the job lease expires, and Worker B receives J7 and writes the new grade. A wakes up and attempts to write the old result.

If the database writes results conditioned on **job version/generation** and rejects stale generations, A cannot overwrite B. If both A and B blindly execute `UPDATE submission SET grade=...` without conditions, the stale result can win.

**CAP does not automatically solve duplicate workers after failover.** You need **fencing/versioned writes** and a grading-result policy.

### 13.7. When should you think about split brain?

- Active/passive database failover.
- Leader election and primary handoff.
- Distributed locks for exclusive operations.
- Shared storage mounts writable from two machines.
- Lease-based schedulers/worker pools.
- Transactions requiring a single exclusive executor.

A service emitting approximate telemetry may tolerate duplicates better, whereas a service updating money, permissions, or certificates cannot ignore this issue.

## 14. Consistency levels: between linearizability and eventual consistency

### 14.1. There are more than two choices

In practice, data systems offer multiple contracts. Important terms include:

| Level / contract | Intuition | What must not be assumed |
| --- | --- | --- |
| Linearizability | Operations on an object appear atomic in real-time order | Automatic multi-object transactions |
| Sequential consistency | Operations fit a single global order preserving each client's program order | Preserving real-time order across clients |
| Causal consistency | Causally related operations are observed in matching order | Concurrent operations appear in the same order everywhere |
| Read-your-writes | A session's reads reflect its own writes under the contract | All other clients see them immediately |
| Monotonic reads | A session never moves backward to an older version than already seen | Every latest write is visible |
| Eventual consistency | Once writes stop and sync conditions hold, replicas eventually converge | A built-in convergence deadline |
| Bounded staleness | Staleness is bounded by a specific rule | Always linearizable |

These levels do not form a single strict linear chain across all models; exact definitions depend on **operation types, objects, sessions, and system conditions**.

### 14.2. Read-your-writes

Learner U42 completes lesson L10 on replica A. Immediately afterward, U42 opens the progress page via replica B.

If B has not yet received the update, the page may show L10 as incomplete. That is a confusing user experience even though eventual consistency allows it.

A **read-your-writes** contract can be achieved by:
- Reading from the leader or source just written according to protocol.
- Session stickiness within feasible limits.
- Attaching a version/watermark to responses and only reading replicas that have caught up.
- Returning the post-write state immediately and reconciling with the source.

If you choose to wait for the version on B, and B cannot reach the newest side, read requests may **be delayed**; session guarantees also carry costs under partitions.

### 14.3. Monotonic reads

Suppose a client observed progress version 12, and the next request is routed to a replica holding only version 10.

If version 10 is shown, the learner feels **progress went backward**. Monotonic reads require not returning an older version relative to the valid version relationship already seen in the same session, unless the contract permits intentional resets/rollbacks.

One approach uses version tokens, routing to sufficiently up-to-date replicas, or reporting temporary unavailability. Distinguish monotonically increasing versions from wall-clock timestamps: **timestamps do not always accurately reflect causal order**.

### 14.4. Causal consistency

Suppose an instructor:
1. Creates lesson L10.
2. After creation succeeds, posts an announcement "lesson L10 is live."

The announcement **causally depends** on the lesson existing. A replica that sees the announcement before seeing the lesson creates a nonsensical experience.

Causal consistency aims to preserve the order of events linked by **happens-before**. Concurrent writes on separate branches may lack causal order and require separate handling.

### 14.5. Program order differs from real-time order across clients

If a single client issues WRITE x=1 and then WRITE x=2, sequential consistency requires a global order respecting that client's sequence. Yet it does not necessarily require a write from client A that finished before client B's request to appear earlier in real time as linearizability does.

**The difference lies in real-time ordering across clients**, not merely a single client seeing its own operations.

### 14.6. Bounded staleness

An API might promise:
- Read replicas lag by at most X versions or Y seconds under a suitable model.
- When the bound cannot be satisfied, requests wait or fail.

During an unbounded partition, **you cannot promise both to serve every request on every node and to maintain a finite staleness bound for data continually changing on the other side**. If synchronization fails, the system must sacrifice freshness or availability for those requests.

### 14.7. Consistency must be specified at the operation level

A design specification might state:

~~~text
GET public course catalog:
    May lag updates up to the published SLO.

GET my progress immediately after PUT:
    Requires read-your-writes within the session.

POST issue certificate:
    Requires uniqueness check and authoritative transaction.

GET current access permissions:
    Must not read revoked permissions from an overly stale replica.

POST telemetry:
    Accepts eventual ingestion and later deduplication.
~~~

This phrasing is far more useful than "our database is CP" because it captures **concrete business requirements**.

## 15. Concurrent writes and conflicts in availability-first models

### 15.1. Concurrent writes are not two ordinary sequential writes

Suppose A and B are partitioned and both edit a field:

~~~text
Initial state:
  title = "Graph"

At A:
  title = "Basic Graphs"

At B:
  title = "Graph Theory"
~~~

When the network returns, there is no shared confirmed order between the two operations if the design allowed both to write locally. You cannot simply "keep the last one" without a **definition of last** and accepting the risk of lost updates.

### 15.2. Last-write-wins (LWW)

A common reconciliation policy picks the value with the higher timestamp or deterministic ordering token.

For example:
~~~text
A: "Basic Graphs", timestamp 10:00:01
B: "Graph Theory", timestamp 10:00:03
=> Pick B by timestamp.
~~~

Problems:
- Clocks on two machines can drift.
- An update carrying valuable edits can be silently lost.
- Writing slightly later does not necessarily confer overwrite authority.
- Timestamp comparison needs proper tie-breakers and version handling.

LWW can be an **acceptable policy for overwritable data**, not a universally correct merge algorithm for money, permissions, or inventory counts.

### 15.3. Updates on independent fields

If A updates `displayName` while B updates `avatarUrl`, the application can merge field by field if the model supports it:

~~~text
Initial state:
  name = "An"
  avatar = "old.png"

A: name = "Anh"
B: avatar = "new.png"

Valid merge under contract:
  name = "Anh"
  avatar = "new.png"
~~~

However, if A and B modify **the same field**, or two fields share a coupled invariant, field-level merging may not suffice.

### 15.4. Detecting conflicts is not the same as resolving conflicts

A version vector or causal metadata mechanism can help distinguish:
- Version V2 descends from V1.
- V3 and V4 are **concurrent** versions with no determined causal order.

Detecting concurrent versions avoids silent overwrites, yet **does not automatically know which lesson title to keep**. You may have to keep siblings, ask an editor to decide, or apply a business rule.

### 15.5. Vector clocks at an introductory level

With two replicas A and B, metadata can be modeled as a pair of counters:

~~~text
Initially: [0,0]

A writes independently:
  VA=[1,0]

B writes independently:
  VB=[0,1]
~~~

Neither vector is component-wise greater than the other, so they represent **concurrent updates** in this model.

If A later learns of B's update and writes again, the vector can reflect:
~~~text
VA_new=[2,1]
~~~
and comparing against [0,1] shows `A_new` comes causally after B in the model.

Vector clocks describe one class of causal tracking mechanisms; real implementations incur metadata overhead, membership changes, and variant complexities. Do not roll your own by concatenating two numbers without handling retries, identities, and membership.

### 15.6. Commutative updates

If two sides independently add **two events with distinct IDs** to an append-only set, they can be merged via set union:

\[
S_{\text{merged}}=S_A\cup S_B.
\]

Set union is commutative:

\[
A\cup B=B\cup A,
\]

associative:

\[
(A\cup B)\cup C=A\cup(B\cup C),
\]

and idempotent:

\[
A\cup A=A.
\]

These properties help convergence under message redelivery, reordering, or duplication. Yet a "lesson completion" must carry a **unique ID** if you want to avoid double counting on retries.

### 15.7. Merging does not guarantee every invariant

Suppose a class has 1 seat remaining. A and B are partitioned; both see one seat left and record a new enrollment.

After merging, there are **two enrollments** for one seat. The event set may merge cleanly without losing events, yet **the no-overselling capacity invariant** was violated.

Hence an operation can merge cleanly at the data-structure level while still **violating a global constraint**. If you want writes accepted on both sides, you need explicit distributed allocation—such as pre-allocated quota escrow—or accept compensating actions.

## 16. CRDTs: coordinating results without a shared write order

### 16.1. What class of problems do CRDTs solve?

**Conflict-free Replicated Data Types (CRDTs)** are data structures designed so replicas can update independently and later converge under specific transmission/merge assumptions, using mathematical properties to handle delayed, reordered, or duplicate messages.

CRDTs do not turn every transaction into a safe local operation, nor do they eliminate the need for **authorization, durability, or business invariants**.

### 16.2. G-Counter: grow-only counter

A **grow-only counter** maintains a vector where each replica increments only its own slot:

~~~text
Replica A: [3,0]
Replica B: [0,2]

Merge by component-wise max:
  [max(3,0), max(0,2)] = [3,2]

Total value: 3+2=5
~~~

If A receives the same message repeatedly, `max` prevents the total from inflating due to duplicates. Such a structure supports:
- Local updates.
- Merging via `max`.
- Convergence if updates are propagated and eventually received by all replicas.

However, a G-Counter cannot be decremented in the ordinary sense, and replica slots/identities must be managed properly.

### 16.3. PN-Counter: increment and decrement

One extension uses two G-Counters:
- P counts increments.
- N counts decrements.

Value:

\[
value=\sum_i P_i-\sum_i N_i.
\]

Each vector can be merged via component-wise `max`. Yet if the domain requires **non-negative values at all times** and both sides decrement, a naive PN-Counter can violate that invariant after merging. You need quota/escrow designs or stronger coordination.

### 16.4. Set CRDTs and concurrent add/remove

A grow-only set can merge via union. For sets supporting both add and remove, you must define clearly:
- Add-wins or remove-wins when add and remove are concurrent.
- Event/add-tag identifiers.
- Tombstones and garbage collection.
- Conditions ensuring replicas have observed updates before safely pruning metadata.

You cannot simply store an ordinary set on each replica and always take unions if the domain requires **deletions**; a deleted element could be resurrected by an older replica.

### 16.5. Which problems suit CRDTs?

They can be useful for:
- Certain kinds of distributed event counters.
- Multi-device bookmark or tag lists with explicit merge rules.
- Collaborative editing backed by specialized structures.
- Presence data or offline sync state under clear contracts.
- Append-only metadata or commutative operations.

They are not automatically suitable for:
- "Only one person gets the last seat."
- "Total debits must not exceed balance."
- "Only one certificate with a unique ID is issued."
- "Disallow private access immediately after revocation."
- "All operations need a single real-time order."

This is the difference between **state convergence** and **enforcing global invariants during a partition**.

### 16.6. Not every addition is safe under retries

If a client sends "increment by 1" twice due to a timeout, an ordinary counter can increment twice. CRDTs only prevent duplicating **the same identified replica-level update**, not inferring whether two requests share the same business intent.

If the requirement is "each completed lesson is counted once," store a **unique event ID or unique key on `(studentId, lessonId)`** and sum valid events. You must prevent business-level duplicates, not merely merge counter values.

### 16.7. Convergence is an operational process

Even with CRDTs:
- Replicas can stay offline for long periods.
- Messages can be dropped.
- Devices can lose local state.
- You need anti-entropy, gossip, or retry mechanisms.
- You need retention and compaction.
- You need authorization and update-integrity checks.

**Being mergeable by design does not mean replicas sync themselves while the network remains down.**

## 17. CAP differs from ACID, isolation, durability, and transactions

### 17.1. The C in CAP is not the C in ACID

**ACID** is commonly described as:
- **Atomicity:** A transaction modifies data as an indivisible unit.
- **Consistency:** A transaction moves the DB from one valid state to another under defined constraints.
- **Isolation:** Concurrent transactions interact according to a chosen isolation level.
- **Durability:** Committed results persist under the stated failure model/durability contract.

**CAP-C**, as introduced here, is **linearizability** for operations on a distributed object. The letters match, yet **the models and questions differ**.

### 17.2. ACID-consistent yet not linearizable across all replicas

Suppose a database uses transactions preserving `completedCount >= 0`. After commit, a read replica lags by several seconds.

Records on both replicas may all be **valid under constraints**, yet a client reading a stale replica after a completed write **fails linearizability**. Do not claim "the DB guarantees ACID so every read from every replica must be the newest."

### 17.3. Linearizable keys do not replace two-key transactions

A system provides separate linearizable GET/PUT for:
- `seatsRemaining:C7`
- `enrollment:U42:C7`

Yet two consecutive operations:
~~~text
PUT seatsRemaining = 0
PUT enrollment:U42:C7 = enrolled
~~~
can crash halfway through. Each individual PUT may be linearizable, yet **the overall transaction** is not atomic.

You need transactions, conditional mutations, or suitable state-machine/compensation models. CAP **does not certify multi-object atomicity**.

### 17.4. Serializability and write skew

A system may allow two transactions to read shared state and write to **two different objects**, causing write skew under an isolation level that does not prevent it.

For example, at least one instructor must always stay on duty:
- T1 sees B on duty and sets A off.
- T2 sees A on duty and sets B off.
- Both commit, leaving no one on duty.

If this invariant is required, you need appropriate transaction/constraint enforcement, such as **serializable isolation** or shared coordinating state. Do not pick a "CP" database and ignore transaction isolation.

### 17.5. Durability differs from replica visibility

A write may be durably written to the leader's disk before followers apply it. Conversely, a system might return a new value from RAM cache before flushing under its durability policy.

You need to know:
- Does a write ACK mean committed under the protocol?
- How many replicas received it?
- Is fsync/WAL used?
- Does a single data center power loss lose data?
- Which replica does a read hit and under what consistency level?
- After failover, can acknowledged results be lost under the contract?

**Read the durability contract and consistency contract separately** rather than inferring them from CP/AP labels.

### 17.6. Backups remain mandatory

A majority-consensus cluster does not protect against an authorized accidental deletion: a `DELETE` command can achieve consensus and replicate to every node. You need:
- Independent backups.
- Retention and point-in-time recovery where needed.
- Regular restore drills.
- Restricted delete permissions.
- Recovery and data verification procedures.

Replication mitigates certain node failures; **it does not replace backups**.

### 17.7. Multi-service workflows are even harder

A "learner enrolls in a course" request may involve:
1. Reserving a seat in the database.
2. Confirming payment through an external provider.
3. Creating the enrollment.
4. Sending an email.

You cannot assume one database transaction spans both the payment provider and email delivery. You may need **sagas, outbox patterns, idempotency, and intermediate states** to uphold the business workflow.

CAP helps ask how a system reacts when unreachable; it **does not itself provide a distributed transaction protocol**.

## 18. Timeouts, retries, and uncertain operation outcomes

### 18.1. A timeout does not prove the server did not write

A client sends a request:

~~~text
Client ------ WRITE -----> Server
        (server commits successfully)

Client <--- RESPONSE ----- Server
       X response lost

Client times out
~~~

From the client's perspective, it does not know whether:
- The request never reached the server.
- The request arrived but was not processed.
- The request committed and the response was lost.
- The request committed and the server crashed before responding.
- The request is still executing and may commit after the timeout.

This is an **ambiguous outcome**. A timeout is an observation about **not receiving a response on time**, not a business conclusion of failure.

### 18.2. Blind retries can duplicate side effects

If a certificate-issuance API receives a request, commits, and loses the response, a client retry can issue a second certificate unless deduplication prevents it.

A practical rule:
- Pure GETs without side effects are usually safer to retry, though permissions, caching, and unintended side effects still matter.
- Key-based state-setting PUTs can often be designed to be idempotent.
- POSTs creating resources or charging payments typically need an **idempotency key**.
- Some operations may only be retried when protocol safety conditions are known.

You cannot rely solely on the HTTP method name to guarantee an operation has no side effects.

### 18.3. Idempotency keys

Suppose a learner submits work with request ID R123:

~~~text
POST /submissions
Idempotency-Key: R123

Body:
  studentId = U42
  lessonId = L10
  contentDigest = ...
~~~

The server can:
1. Record R123 under a unique constraint at the source of truth.
2. Bind R123 to the request parameters/hash.
3. Execute the controlled business state transition once.
4. Store the queryable response/result.
5. If R123 is retried, return the prior result or current status.

**Checking for the key before writing is not enough** if two concurrent requests can pass the check simultaneously. You need atomic inserts, unique constraints, transactions, or equivalent coordination.

### 18.4. "Exactly once" requires defining scope

A message broker may claim exactly-once processing within a bounded scope. That does not automatically guarantee:
- Emails are never sent twice.
- Payment providers are never called twice.
- Two independent DBs both commit exactly once.
- External consumers never observe duplicates.

To enforce "each learner receives at most one certificate," you need **an invariant at the authoritative data source** such as unique `(studentId, courseId, certificateType)` and an idempotent workflow—not just an "exactly-once" queue label.

### 18.5. Retries can create retry storms

During a partition or slow backend, many clients timing out and retrying immediately can amplify load and delay recovery.

Consider:
- **Exponential backoff**.
- Randomized **retry jitter** to avoid synchronized waves.
- Retry caps and retry budgets.
- Overall request deadlines.
- Circuit breakers and in-flight limits.
- Idempotency and monitoring.
- Distinguishing transient faults from permission or validation errors that should not be retried.

**Retry jitter** randomizes retry wait intervals; it differs from **network jitter**, which is variation in packet delay.

### 18.6. Deadlines and consistency choices

An application may require "reading accurate state within at most 500 ms." If a replica cannot verify fresh state within 500 ms, safe options include:
- Returning a temporary error with retry guidance.
- Consulting a reachable authoritative source per protocol.
- Serving a stale value only if **the endpoint contract allows it** and the caller knows.

Never silently downgrade from strong consistency to stale reads on an authorization endpoint just because a deadline is near without assessing security consequences.

### 18.7. Recovery periods can also be turbulent

When links reconnect, replicas may:
- Change leaders.
- Catch up missing logs.
- Reconcile versions.
- Clean up expired sessions.
- Replay held events.
- Work through retry backlogs.

Clients can experience **a spike in latency or error rates** after network recovery even though links are up again. You need metrics for catch-up and retry pacing, not just pings between machines.

## 19. PACELC: thinking even when there is no partition

### 19.1. Limits of the CAP question

CAP helps analyze **P: network partitions**. Yet the network operates normally most of the time, and the system still must decide:
- Wait for enough replicas to confirm before returning WRITE.
- Or return early from one replica and sync other replicas later?

This choice affects **latency** and consistency even when no visible partition is occurring.

### 19.2. PACELC intuition

**PACELC** is an analytical framework commonly expressed as:

~~~text
If Partition:
    trade-off Availability vs Consistency.
Else:
    trade-off Latency vs Consistency.
~~~

In shorthand:
- **P → A/C** during a partition.
- **Else → L/C** when not partitioned.

PACELC is a **complementary thinking framework**, not a calculus that reduces every product to two letters without examining configuration and workload.

### 19.3. Cross-region write example

Suppose a user in Vietnam submits work to region A, while region B is far away. If the API ACKs only after B confirms synchronously, completion time may incur an inter-region round-trip.

If A ACKs immediately after writing locally and replicates asynchronously to B, responses can be faster, yet:
- B may read stale data.
- If A fails before data reaches B, failover/durability policies may produce different outcomes.
- Recovery logic and explicit ACK contracts are needed.

**Even without a partition**, the write path faces a latency–consistency/durability trade-off under the specific protocol.

### 19.4. Physical RTT and architecture

Data traveling from Ho Chi Minh City to a distant region incurs **propagation delay** and network hops. Adding CPU cannot erase signal propagation time. Requiring quorums across distant geographic regions can cause latency to be bounded by the network path.

However, a strongly consistent write does not necessarily have to wait for **every replica in all regions**; quorum design, placement, and leadership matter greatly. Examine the concrete topology instead of claiming "strong consistency is always slow."

### 19.5. Reading from a replica near the user

A nearby replica can make GET fast, yet if it lags behind, an endpoint needing read-your-writes or linearizable reads may have to:
- Forward to the leader.
- Wait for the replica to catch up.
- Verify versions.
- Reject if it cannot meet the deadline.

A CDN cache for public lessons may be allowed to be minutes stale; a GET for current private permissions usually cannot share that policy. **Choose the model per data type.**

### 19.6. P99 matters more than the mean for many operations

A system averaging 20 ms with a 2-second P99 can make the UI feel like it "randomly freezes." Quorums waiting on slow replicas, leader changes, and retries all shape the latency distribution.

When designing SLOs, measure:
- P50/P95/P99 per endpoint.
- Availability/error rate per region.
- Replica lag.
- Quorum wait time.
- Election/failover duration.
- Timeout and retry rates.
- Stale read rate where measurable.
- Operations rejected during partitions.

CAP does not give you these numbers directly; you need **operational telemetry**.

### 19.7. Do not rank products using PACELC alone

One database may support eventual reads, quorum reads, and leader reads—occupying multiple points on the latency/consistency plane depending on the operation.

Another service combines caching with an authoritative store: GET can be fast/stale on a catalog page while enforcing strong reads for permissions. Thus **application architecture is a set of per-endpoint decisions**, not a single database category.

## 20. Running scenario: a two-region learning platform

### 20.1. System model

Suppose a learning platform serves users in two regions. Lesson and progress services run across replicas, backed by durable storage for enrollments and certificates.

~~~text
           Region 1 Learners             Region 2 Learners
                  |                             |
                  v                             v
             Gateway A                      Gateway B
                  |                             |
                  v                             v
             Service A                      Service B
                  |                             |
                  v                             v
             Replica A  <---- Network ----> Replica B
                  \                             /
                   \          quorum           /
                    +-- Coordination group ----+
~~~

This diagram is conceptual; having two gateways does not mean the database may have only two voting replicas. You can place an additional independent/majority node to preserve quorum across failure domains, while accounting for real latency and reliability.

### 20.2. Classifying data by consequences of staleness or loss

| Data type | Is stale read dangerous? | Is duplicate write dangerous? | Suggested policy |
| --- | --- | --- | --- |
| Public lesson title | Usually UX only, lag may be acceptable | Usually mergeable or overwritable | Cache/replica with freshness SLO |
| View count | Approximate values may suffice | Minor statistical skew | Event IDs, aggregation/convergence |
| Personal offline notes | May need to preserve multiple versions | Conflicts possible | Local-first + clear merge |
| Lesson completion progress | UI should reflect recent user writes | Must not double-count a lesson | Idempotent completion + read-your-writes |
| Private lesson permissions | Stale data may leak private content | Can grant wrong access | Authoritative permission check |
| Remaining enrollment seats | Stale reads risk overselling | Can exceed seat capacity | Transaction / atomic constraint |
| Unique certificate | Wrong state causes disputes | Must not issue duplicates | Unique constraint + workflow |
| Interaction logs | Delayed reads acceptable | Duplicates handleable | Event ID, delayed ingestion |

**Do not choose one cluster-wide mode** simply because the database offers it; decide based on the impact of returning stale data or ACKing local writes.

### 20.3. Reading public lessons when regions disconnect

If lesson L10 is published and unchanged during the outage, Gateway B can serve a valid cached copy under its **freshness contract**.

Yet you must ask:
- Could L10 have been switched to private in A?
- Does the body contain personal data?
- How long is the cache valid?
- How does B learn about the latest permission changes?

A public cache lacking permission-change invalidation can become a **security vulnerability**, even if it responds very fast during a partition.

### 20.4. Privacy under partitions

Suppose lesson L10 is changed to private in A and A confirms the update. B does not know because the A↔B link is split.

If B keeps serving the lesson from its stale public cache, the system may expose content after access was revoked. For a requirement of **immediate revocation effect**, B must verify sufficiently fresh state or **temporarily deny** rather than arbitrarily returning stale data.

"Deny until verified" behavior can reduce availability for some requests while protecting data. This security decision **is not merely a database consistency problem**; it also involves authorization, cache/CDN invalidation, and lifecycle management.

### 20.5. Learning progress: choosing just-enough guarantees

Learner U42 clicks "Complete L10" while connected to region A. Goals include:
1. Never lose an event reported as completed under the durable contract.
2. Never count L10 twice if the client retries.
3. U42 opening the progress page afterward should see L10 completed.
4. School-wide reports may lag within an acceptable SLO.

A design might:
- Write a unique record per `(studentId, lessonId)`.
- ACK only after the appropriate durability/commit level.
- Return the progress version.
- Have session GETs use read-your-writes/version checks.
- Update aggregate dashboards asynchronously with idempotency.

**You do not need linearizable reads on every analytics table** if lag is permitted; yet you must keep completion events accurate at the source.

### 20.6. Offline-first and separating local acceptance from global commit

A mobile learning app may allow taking notes while offline:

~~~text
Device offline:
  Add note N1
  Local database stores temporarily
  UI shows "Saved on device, not yet synced"

When connectivity returns:
  Send N1 with unique operation ID
  Server checks permissions/schema
  Sync or reconcile if conflicted
  UI shows "Synced"
~~~

Distinguish:
- **Accepted locally:** Device saved the operation in local storage.
- **Committed centrally:** Authoritative server confirmed under the contract.
- **Replicated:** Replicas received it at a specified level.
- **Visible elsewhere:** Another device can now read the change.

If the UI merely says "Saved" and the user interprets that as a cloud commit, misunderstandings and data loss occur if the device breaks before syncing.

### 20.7. Issuing certificates

Suppose a learner qualifies for certificate C7 and both regions receive requests. If each region generates a different certificate ID and ACKs, after merging two certificates may exist even though the business allows only one.

For the invariant "at most one certificate per `(student, course, version)`," you need a **uniqueness/transactional control point** under the authoritative protocol. When global confirmation is impossible, you can:
- Record a local "pending" request while **not reporting successful issuance**.
- Wait until the authoritative system regains quorum.
- Return a temporary error and retry with an idempotency key.
- Issue after the coordinator recovers.

A pending response is not an issued certificate. State the status clearly to the client.

### 20.8. Seat capacity and escrow techniques

A class has 10 seats left, yet both regions want to keep enrolling during a partition. One design **pre-allocates quotas**:
- Region A holds authority to grant up to 6 seats.
- Region B holds authority to grant up to 4 seats.
- Each region only grants within its authorized local quota.

If quota splitting and transfer are safe, total enrollments never exceed 10 while each region can still process some requests while isolated. Yet if A exhausts its 6 seats while B still has 4, A cannot unilaterally take quota from B while disconnected.

This illustrates that **certain invariants can be preserved while maintaining local progress if resource authority is pre-partitioned**—not by refuting CAP. We restricted in advance which operations can succeed on each side.

### 20.9. Decision table for four APIs

| API | Normal operation | Cross-region link lost | Clear response |
| --- | --- | --- | --- |
| GET public lesson cached under valid version | Serve near user | Can serve under freshness/permission policy | May show cache status |
| POST offline notes | Commit to source when online | Write locally if app supports it | "Not yet synced" |
| POST issue certificate | Check uniqueness, commit | Wait/reject if coordination insufficient | "Pending" or "Temporarily unable to issue" |
| GET private lesson permissions | Authoritative/versioned check | Do not serve stale if it risks leaks | "Unable to verify permissions" |

**Business policy must come first; only then choose databases and primitives.**

## 21. Observing and testing partition faults

### 21.1. You cannot test CAP with one successful page load

A test where A and B communicate cleanly cannot prove the system behaves properly during a partition. You must intentionally inject faults in an **authorized environment**, using test data and rollback plans.

Tests can include:
- Blocking the A↔B link.
- Blocking one direction only.
- Increasing delay or packet loss.
- Restarting the leader.
- Throttling disk read/write.
- Sending concurrent requests on both sides.
- Restoring connectivity while requests are still in flight.
- Sending duplicate or out-of-order events.

Do not run fault injection in production without **authorization, scope, and a safety plan**.

### 21.2. Identified operation histories

One way to test consistency is recording a history:

~~~text
operationId
clientId
key
operationType
invocationTime
responseTime
inputValue
outputValue
errorOrTimeout
region
replicaId (if applicable)
~~~

This data helps reconstruct the **real-time order** of operations and check whether they can be explained by a linearizable ordering.

If timestamps come from unsynchronized machines, use a history/timing methodology that accounts for clock uncertainty; do not naively sort all events by raw wall-clock timestamps and treat that as proof.

### 21.3. A small test for stale-read bugs

~~~text
Initially x=0

1. Client A WRITE x=7 on side 1, receives OK.
2. Record that WRITE has completed.
3. Client B starts READ x on side 2.
4. During the partition, observe the response.

Results:
  READ returns 0 -> violates register linearizability if WRITE truly committed.
  READ waits/errors -> may match a consistency-preserving design reducing service.
  READ returns 7 -> does not violate this history; test additional cases.
~~~

A single history test **does not prove a system is always linearizable**. You need many interleavings, concurrent writes, failovers, retries, and full history analysis.

### 21.4. Measuring availability with explicit definitions

A report should state:
- Which requests are considered.
- Which nodes are treated as non-failing.
- Whether clients have connectivity to those nodes.
- Which statuses count as success responses.
- Whether application timeouts exist.
- How long the network is partitioned.
- Which endpoints require strong consistency.

For example:
~~~text
PUT certificate:
  120 requests to minority group
  0 succeeded
  120 reported temporarily unavailable within deadline

GET public catalog:
  120 requests to the same group
  118 succeeded from permitted cache
  2 failed due to cache miss without an authoritative source
~~~

Two endpoints have different availability **during the same partition**. Aggregating them into "DB 50% available" without definitions can render the metric meaningless.

### 21.5. Metrics to monitor

| Metric | Helps answer |
| --- | --- |
| `quorum_size` / `healthy_voters` | Are enough members healthy to commit? |
| `leader_changes` | Is leadership flapping continuously? |
| `election_duration` | How long does failover take? |
| `write_commit_latency` | How long do writes wait for confirmation? |
| `read_consistency_mode` | Under which contract are reads served? |
| `replica_apply_lag` | How many versions/seconds behind are replicas? |
| `replication_queue_depth` | How large is the sync backlog? |
| `stale_read_observations` | Are stale reads violating contracts observed? |
| `conflicting_versions` | How many writes require reconciliation? |
| `reconciliation_errors` | Are merge/projection errors occurring? |
| `timeout`/`retry_rate` | Are clients creating retry storms? |
| `business_invariant_violations` | Are there duplicate certificates, oversold seats, or wrong permissions? |
| `RPO`/`RTO` exercises | Do recovery and data meet targets? |

Not every product exports identical metrics; map them to your actual protocol and system components.

### 21.6. Checks after a partition ends

When the network reconnects:
1. Which replicas are allowed to serve strong reads/writes?
2. Were any committed log entries lost?
3. Do minority replicas catch up?
4. Are there concurrent versions needing merge?
5. Are there duplicate or out-of-order events?
6. Have caches and search projections caught up to the latest versions?
7. Were any writes ACKed to clients yet missing under the contract?
8. Were private permissions served stale during the outage window?

**The end of a partition does not mean all derived state is immediately converged and safe.**

### 21.7. Do not check only safety

A CP system can **never return wrong values** yet hang forever because no leader is elected or locks stay held indefinitely. An AP system can **always return responses** yet accumulate unresolved conflicts and fail to converge.

Tests should inspect:
- **Safety:** Nothing forbidden happens.
- **Liveness:** Under recovery conditions, operations eventually make progress.
- **Durability:** Confirmed writes survive the failure model.
- **Operability:** Conditions can be detected, alerted on, and repaired.

A high requests/s number does not prove all four.

## 22. Security, authorization limits, and bugs under stale data

### 22.1. A stale read may be a mild annoyance or a security incident

A course recommendation page missing a new title may be a minor UX issue. Yet a replica that has not seen a **revocation of access to private materials** may return unauthorized content.

Hence consistency policies must depend on **sensitivity and the consequences of stale data**, not merely desired latency.

### 22.2. Fail open and fail closed

When a security condition cannot be verified:
- **Fail closed:** Deny sensitive operations until verification succeeds.
- **Fail open:** Allow continuation based on current state.

Fail open can raise availability yet increases data-leak or unauthorized-access risk. Fail closed can cause disruption. Distinguish login paths, public content reads, sensitive data reads, and emergency tasks according to organizational policy.

There is no rule that "every failure must fail closed" for all endpoints, yet **never silently use stale permissions when doing so compromises safety**.

### 22.3. Quorums do not replace authentication and authorization

A write confirmed by a majority of replicas can still be an **unauthorized** write if the API lacks authorization. Consensus only agrees on decision order; it does not decide whether a decision is lawful under user permissions.

You need:
- Caller authentication.
- Permission checks against sufficiently fresh data.
- Input validation and tenant isolation.
- Auditing for sensitive operations.
- Secret scoping and protection.
- Permission-revocation mechanisms with clear semantics.

### 22.4. Caches and CDNs are data replicas operationally

A system with a strongly consistent database that serves responses through an un-invalidated long-lived cache can still return stale data to users. **End-to-end API consistency** depends on all of:
- Database reads.
- Application in-memory caches.
- CDNs.
- Browser caches.
- Search indexes/read models.
- Synchronization queues.

You must not test only the database and declare **the entire request path** linearizable.

### 22.5. Synchronizing permissions while offline

An offline app may store draft notes locally, yet must not grant access to documents removed on the server if the contract mandates immediate revocation.

In an offline model, specify:
- Which data may be cached on the device.
- Encryption, logout, and local wipe mechanisms.
- When access revalidation is required.
- Whether old content remains viewable during prolonged offline periods.
- Upon reconnection, how permission-rejected operations are handled.

These are **product and security decisions** intertwined with consistency choices.

### 22.6. Avoid leaking sensitive data in partition logs

Operation history logs are valuable for checking linearizability, yet may contain:
- Authentication tokens.
- Learner names.
- Submission contents.
- Sensitive before/after update values.
- Internal network addresses.

Use request IDs, hashes, or necessary metadata; restrict log access and set proper retention. **Observability is not a license for unbounded personal data collection.**

## 23. Theoretical boundaries worth understanding accurately

### 23.1. Safety and liveness in distributed systems

Distributed systems research typically distinguishes:

- **Safety:** "Nothing bad happens." For example, two committed writes never break log order, or two certificates with the same key are never issued when the domain forbids it.
- **Liveness:** "Something good eventually happens" under specific assumptions. For example, if the network stays stable long enough and a quorum exists, a request eventually commits.

A protocol can preserve safety when the network disconnects by **halting operations that lack sufficient information**. Consequently, liveness/availability of those operations is affected. This intuition closely mirrors the CAP trade-off.

### 23.2. Unknown state differs from failed state

A system may **not yet know** whether a command sent to another node committed. That is missing information caused by the network.

Distinguish:
- **No outcome:** Timeout/unknown.
- **Operation rejected:** Invalid input, insufficient permissions, or lacking quorum per contract.
- **Operation confirmed:** Committed successfully under the defined durability/consistency level.
- **Stale value read:** A valid response that is not the latest, which may be permitted or a violation.

If an API turns every timeout into "operation failed and had no effect," clients may retry unsafely.

### 23.3. CAP and FLP are different

**FLP impossibility** is a classic result on the limits of deterministic consensus in a fully asynchronous model when one process may crash, under specific assumptions. It shows you cannot guarantee **consensus termination in every valid execution** of that model.

CAP concerns the **impossibility of simultaneously preserving linearizable consistency and operation availability during a network partition** under the CAP model. Both results relate through information and communication limits, yet **are not the same theorem and do not state the same thing**.

### 23.4. Practical consensus still works

Do not misinterpret FLP as "Raft/Paxos cannot work." Practical protocols typically:
- Protect safety under broad conditions.
- Make progress when the network is stable enough under suitable timing assumptions.
- Use randomized timeouts, randomized elections, or failure detectors.
- Accept temporary pauses in service during incidents.

A theorem about **not guaranteeing termination under every adversarial asynchronous schedule** does not refute systems running very well in everyday environments.

### 23.5. Do not assume perfect failure detection

A timeout-based failure detector can **falsely suspect** a slow node of having crashed. To avoid split brain, protocols must tolerate false suspicions while maintaining safety.

Simply increasing timeouts reduces false suspicions yet slows failover. You must tune the trade-off to actual workloads and network faults, rather than picking a number of seconds and assuming all partitions are solved.

### 23.6. Replica consistency vs. end-to-end correctness

Suppose the DB guarantees linearizable updates for `progressCount`, yet two API workers emit completion requests for lesson L10 with two different event IDs due to a retry.

The DB may record two increments in valid order and remain **linearizable**. Yet if business rules say "each lesson counts once," the result is **business-incorrect**.

You need unique completion IDs/constraints and idempotency. **Storage-layer consistency does not automatically guarantee application-level semantic correctness.**

### 23.7. Asynchronous models have no built-in latency deadline

A theoretical definition requiring only that a request **eventually completes** does not imply P99 under 200 ms. A response after one hour still counts as "eventually" in some liveness models, yet is unacceptable in application operations.

Therefore always combine:
- **Safety/consistency models**.
- **Service time bounds**.
- **Retry/cancellation policies**.
- **SLO targets and business correctness**.

### 23.8. CAP says nothing about partition probability

If a provider says the probability of losing a cross-region link is tiny, that **does not refute CAP**. The theorem answers how the system behaves **when a partition actually happens** in the model; how often it happens per year is a separate reliability engineering question.

A system may accept a tiny probability of transient disruption, yet must not equate "rare" with "impossible."

### 23.9. Immutable data can avoid certain conflicts

If an object is created once, never edited or deleted, and replicas already hold a copy before the network splits, local reads on each replica can be safe and fast under the contract.

Yet if the object was not replicated before the partition, or access permissions still change, you cannot conclude from "immutable content" that **the entire system has no consistency concerns**. You must specify valid operations and what data exists on each side.

### 23.10. Separating operation classes is a design technique

One system may:
- Write notes locally into a temporary queue with status `pending`.
- Read public content from a TTL cache.
- Reject certificate issuance when quorum is missing.
- Bound local seats via pre-allocated quotas.
- Return progress with read-your-writes.

Because operations **have different contracts**, there is no contradiction when they behave differently during the same partition. **Document contracts per operation** rather than debating CP/AP labels for an entire product.

## 24. Design checklist when partitions are possible

**Step 1 — Identify data and sources of truth.** Which keys/records are replicated? Is there an authoritative source? May caches, search indexes, and read models be stale?

**Step 2 — List operations.** GET by ID, field updates, increments, enrollments, certificate issuance, permission revocation, event emission, job processing.

**Step 3 — Write down invariants.** For example, at most one certificate per learner/course/version; never exceed seat capacity; never serve private data after permission revocation per contract.

**Step 4 — Specify consistency requirements.** Which paths need linearizability/transactions; which accept eventual, causal, or read-your-writes.

**Step 5 — State the failure model.** How many nodes can crash? Asymmetric partitions? Multi-zone nodes? Can an entire region fail or only inter-region links?

**Step 6 — Map partition topologies.** With 3, 5, or 7 voters, which groups retain a majority? Which side can clients still reach?

**Step 7 — Define commit rules.** Are writes ACKed after RAM, WAL, disk, quorum, or external workflow completion? Can an ACKed write be lost on failover?

**Step 8 — Define read paths.** Do local replica reads tolerate staleness? Is a leader or read index needed? Are versions/watermarks checked?

**Step 9 — Preserve safety during leader transitions.** Elections, terms, logs, membership, and fencing must stop old writers from committing conflicting updates.

**Step 10 — Design timeouts and retries.** Client timeouts must map to an unknown state; retries need idempotency, backoff, jitter, and deadlines.

**Step 11 — Handle conflicts.** If writes are allowed on both sides, how is data merged? LWW, siblings, event IDs, CRDTs, or manual resolution?

**Step 12 — Protect authorization.** Never rely on stale caches for sensitive actions if that could allow revoked access; define fail-closed/fail-open policies per endpoint.

**Step 13 — Set liveness/SLO targets.** Under what conditions can commits proceed? Which APIs fail during a partition? Once the network stabilizes, how quickly must recovery finish?

**Step 14 — Design recovery.** Log sync, version reconciliation, event replay, cache invalidation, checkpoints, and read-model repair.

**Step 15 — Test failures.** Block links, delay packets, restart leaders, generate concurrent writes, restore connectivity, and verify histories and invariants.

**Step 16 — Monitor.** Quorums, leader changes, replica lag, retries, uncommitted writes, conflict counts, stale reads, failover duration, and business errors.

**Step 17 — Separate durability from replication.** Independent backups, RPO/RTO, restore rehearsals, and sensitive-data cleanup must be designed separately.

**Step 18 — Publish client contracts.** Statuses such as "accepted locally," "pending," "committed," and "replicated" must have concrete meanings; never return vague success when unconfirmed.

### 24.1. Sample endpoint contract

~~~text
API: POST /students/U42/completions/L10

Business invariant:
  A single unique completion per (studentId, lessonId).

Write semantics:
  Request carries operationId/idempotency key.
  Unique constraint enforced at source of truth.
  Report completed only after commit under chosen durability level.

Consistency:
  Session status GET must satisfy read-your-writes.
  Aggregate dashboards may lag up to policy limits.

During partition:
  If lacking commit authority -> return pending or unavailable;
  never create a second completion on an isolated replica.

On retry:
  Duplicate operationId -> return stored status/result.
  If outcome unknown -> query status by operationId.

Recovery:
  Reconcile event projections/versions; check for duplicates.

Security:
  Verify caller is authorized to record completion for U42.
~~~

This is a **descriptive template**, not a concrete implemented REST API.

### 24.2. An operation decision flow

~~~text
New operation arrives
        |
        v
Can the operation affect a global invariant?
        |
     Yes|                        No
        v                         |
Can authority/quota be pre-split? v
    /         \              Can it be stored locally
  Yes          No            and merged safely?
  |             |                /       \
  v             v              Yes        No
Use safe     Need strong        |          |
quotas       write coordination v          v
  |             |           Local write  Define
  v             v           + merge      conflict
Test quota   No quorum      + clear      policy
transfer     -> reject/       status
                pending
~~~

This diagram emphasizes **data rules** before infrastructure choices. Pre-splitting quotas works only when allocation and transfer are enforced safely under the failure model, not merely by configuring a variable on two servers.

## 25. Misconceptions to avoid

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "CAP says pick any two of three" | P cannot be removed from networks by technology choice | During a partition, analyze C vs. A per operation |
| "P means the network always works" | P means tolerating partitioned communication | Model communication failures |
| "CP means the whole cluster stops" | The group with quorum can keep running | Distinguish majority and minority sides |
| "AP means all data is wrong" | Local reads can be accurate or data immutable | Check the consistency contract |
| "CA is a database immune to partitions" | That assumes no partition faults or a single node | Do not deny network failures |
| "CAP-C is ACID Consistency" | Different scope and definitions | CAP-C is typically linearizability |
| "Linearizability implies multi-key transactions" | It may apply only to single objects | Inspect atomicity and isolation separately |
| "Linearizable means all replicas always have identical RAM" | It is a property of operation histories | Reads/writes must use strong protocols |
| "While WRITE runs, READ must see the new value" | Overlapping operations may validly see old values | Consider real-time completion |
| "Eventual means data is fresh within 1 second" | No default deadline exists | Set a separate freshness SLO |
| "If replicas converge, past history was linearizable" | Violations during partitions are not erased | Check the entire history |
| "R+W>N automatically guarantees linearizability" | Depends on read/write protocols, versions, true quorums | Inspect commit and read protocols |
| "Majority means picking the most frequent value" | Quorums govern membership and history, not value polls | Use proper logs, versions, and consensus |
| "Four nodes tolerate 2–2 splits better than three" | Neither side reaches majority 3/4 | Check quorum topology |
| "Old leader is dead because heartbeats stopped" | Network may be split or process paused | Use terms, quorums, and fencing |
| "A single isLeader=true flag is enough" | Both sides may believe they are leader | Use election and commit protocols |
| "With majority, every local read is linearizable" | Followers can lag; even leaders need safe read paths | Use read index / leader verification |
| "Timeout proves the write did not commit" | Response may be lost after commit | Treat as unknown outcome + idempotency |
| "Retrying POST is always safe" | Can duplicate side effects | Use unique keys and idempotent workflows |
| "Using an exactly-once queue stops duplicate emails" | Guarantees are scope-bounded | Enforce business deduplication |
| "LWW always picks the most accurate version" | Clock skew and semantic conflicts | Choose policy per domain |
| "Vector clocks merge content automatically" | They only track causality | Define conflict policies |
| "CRDTs preserve every invariant" | Convergence does not prevent overselling quotas | Analyze global invariants |
| "Local replica write means cluster-wide durability" | ACK/durability depends on replica count and disk | Publish write concern |
| "Replication equals backup" | Accidental deletes propagate | Maintain separate backups/PITR |
| "Quorums wait for all replicas" | A quorum is a sufficient subset | Check N and commit conditions |
| "Strong consistency is always infinitely slow" | Can be fast normally, depending on topology | Measure actual latency |
| "AP is always faster than CP for every request" | Merges, retries, and conflicts have costs too | Benchmark by workload |
| "CAP measures throughput" | It bounds guarantees under faults | Use load tests and metrics |
| "PACELC replaces CAP" | It is a complementary framework | P:A/C, Else:L/C |
| "Network partition and node crash are identical" | Isolated nodes still receive requests | Analyze topology and clients |
| "Failed ping means dead node" | ICMP may be filtered, delayed, or misrouted | Probe with protocol-appropriate checks |
| "Public caches are always safe forever" | Permissions may be revoked | Enforce invalidation / permission checks |
| "Quorums enforce user authorization" | Consensus knows nothing of domain permissions | Implement separate authorization |
| "Choosing AP accepts all conflicting writes" | Needs merge policies and invariant boundaries | Document business rules |
| "More replicas always increase availability" | Majority rules, topology, and failure domains matter | Simulate partitions |
| "Network recovery means data has converged" | Logs, merges, and caches may have backlogs | Monitor lag and reconciliation |
| "Normal tests prove partition tolerance" | Unpartitioned tests never exercise split histories | Run authorized fault injection |
| "One passing test proves global linearizability" | Only observes one small history | Test many histories and models |
| "A 99.9% SLO equals CAP-A" | Different time windows and request definitions | Separate operational from theoretical availability |
| "CAP replaces product design" | It does not choose permissions, UX, or RPO/RTO | Define contracts per endpoint |

### 25.1. A rule to avoid empty slogans

Whenever you hear "this database is AP" or "this system guarantees CP," ask:

**"Which version, which configuration, which operation, which read/write concern, which failure model, which replicas, where are the clients, and what does the API return on failure?"**

If those cannot be answered, the label is **insufficient for choosing an architecture or making user guarantees**.

## 26. Practice exercises and guided solutions

### Exercise 1 — Defining a partition

Three servers A, B, and C are all running. A can communicate with B but not with C; B also cannot send messages to C. Some clients can still reach C. Is this a network partition?

**Answer:** Yes, under the inter-group communication model. Group {A,B} cannot exchange messages with group {C} during the observation window, even though C has not crashed and still responds to some clients. This is the key distinction between a **network partition** and a **total machine shutdown**.

### Exercise 2 — Does a timeout prove a crash?

A sends heartbeats to B, gets no reply for two seconds, concludes B is dead, and lets both groups write independently. Is this reasoning safe?

**Answer:** No. B may be slow, paused, losing messages, or disconnected from A while still running. A timeout is **suspicion**, not proof of a crash. Preserving strong write ordering requires proper **leader/quorum/term protocols or authority arbitration**.

### Exercise 3 — "Pick two of three"

An engineer says: "We will choose Consistency and Availability and drop Partition tolerance so the link between our two data centers never breaks." What is wrong?

**Answer:** Technology choices do not eliminate physical partitions. You can invest to reduce fault probability and duration, yet when a link actually splits you still must define **which operations to serve or reject**. "CA" in popular diagrams usually denotes a model that **does not consider partitions**, not magic that prevents them.

### Exercise 4 — What is CAP-C?

In CAP, does "C" mean every record always satisfies database CHECK constraints or every transaction is ACID?

**Answer:** No. CAP-C in this introductory model refers to **linearizability** of operations on distributed objects: outcomes can be explained as a sequential order respecting real-time precedence. ACID Consistency and transaction isolation are concepts with **different scopes**.

### Exercise 5 — Read after completed write

Initially x=0. Client A calls WRITE(x=7) on replica A and receives OK. After that response completes, client B calls READ(x) on replica B and receives 0. No other writes occurred. Is this history linearizable?

**Answer:** No, if WRITE was acknowledged under a **linearizable register interface**. Because READ started after WRITE finished, it must observe 7 in this model. Under an eventual consistency contract, READ 0 may be allowed; check the **API promise** rather than labeling every model buggy.

### Exercise 6 — Two overlapping operations

A starts WRITE(x=7); before it finishes, B starts READ(x) and receives 0. Afterward A receives OK. Does this necessarily violate linearizability?

**Answer:** Not necessarily. READ and WRITE **overlap**, so a valid sequential order can place READ before the linearization point of WRITE. You must inspect all other operations and results across the full history.

### Exercise 7 — Availability vs. HTTP responses

During a partition, a live replica receives 100 WRITE requests and responds 503 "no quorum" to all of them. Should we claim it completed 100 WRITEs successfully and achieved CAP availability simply because it returned HTTP responses?

**Answer:** No. Returning 503 can be a **safe and transparent choice** when lacking quorum, yet it is not a successful WRITE under the application contract. Distinguish **HTTP-layer responsiveness** from **availability of the requested operation** in the CAP model.

### Exercise 8 — 3-node majority quorum

A 3-voter cluster {A,B,C} splits into {A,B} and {C}. What is the majority quorum? Which side has enough members to possibly commit under a majority protocol?

**Answer:**

\[
Q=\lfloor3/2\rfloor+1=2.
\]

Group {A,B} has **2**, so it can meet the count; {C} has only 1 and cannot. Still, {A,B} needs a valid leader, log state, and the **specific protocol's commit conditions**—counting nodes alone does not guarantee every request succeeds.

### Exercise 9 — 5-node majority quorum

N=5, and the network splits into groups of three and two. What is the minimum number of nodes for a majority? Which group can potentially process majority writes?

**Answer:**

\[
Q=\lfloor5/2\rfloor+1=3.
\]

The **3-node** group can achieve a majority; the 2-node group cannot on its own. That is why during a partition, one side can continue serving while the other rejects coordinated writes.

### Exercise 10 — 4-node cluster split 2–2

An N=4 cluster with majority quorum Q=3 splits 2–2. Can either side independently commit writes needing 3 confirmations?

**Answer:** No. Each side has 2 nodes, **fewer than 3**. Adding a fourth node does not let a 2–2 split make progress on majority writes. Analyze topology, voting configurations, and failure domains, not just total machine count.

### Exercise 11 — R + W > N

A replicated store has N=3, R=2, W=2. Given \(R+W=4>3\), state clearly which set property is guaranteed and what is not yet proven.

**Answer:** In a fixed model over the same set of N=3 nodes, any read quorum of size 2 and write quorum of size 2 **must intersect in at least one node**. Yet that **does not prove linearizability**, because versions, concurrent writes, log commits, sloppy quorums, membership changes, and read-repair/read paths also matter.

### Exercise 12 — Local read from a follower

A write commits on the leader with a majority. Follower C has not yet applied that entry. A client reads C's local state directly and receives the old version. Does the leader having a quorum make that READ automatically linearizable?

**Answer:** No. Followers can still lag. To provide **linearizable reads**, a system needs a safe read path—such as leader routing, read-index, or quorum verification—and guarantees that state has been applied per protocol. Never equate **quorum writes** with **all follower reads**.

### Exercise 13 — Split brain

A was leader, then lost connectivity. B and C elect a new leader. A keeps running and accepts WRITEs locally without consulting a majority. What is the consequence?

**Answer:** There is a risk of **split brain**, where two sides confirm competing updates without a shared commit order. Safe protocols prevent A from committing without a majority using terms, elections, and log rules. Simply flipping `isLeader` on B/C does not protect you if A keeps writing freely.

### Exercise 14 — Fencing tokens

A held lease token 41, then lost authority. B receives token 42 and writes to storage. When A wakes up, A sends a WRITE with token 41. What should storage do in a proper fencing design?

**Answer:** Storage **rejects token 41** once it knows/records the newer token 42 under safely issued token rules. The requirement is that **the target genuinely validates tokens** and blocks stale writers. An expired lease alone does not halt old running code.

### Exercise 15 — Eventual consistency

A client updates a title at A and receives OK under a local-write eventual contract. B continues reading the old title while the link is broken. Is this allowed? When are extra mechanisms needed?

**Answer:** It can be allowed under an eventual/availability-first contract, provided clients understand what the ACK guarantees and the system has a convergence policy. If **read-your-writes, privacy enforcement, or latest-value guarantees before API return** are required, add stronger reads, versions, or temporary rejections.

### Exercise 16 — LWW and clock skew

During a partition, A writes `title="Alpha"` at clock 10:00:05; B writes `title="Beta"` at clock 10:00:07. Clocks can drift by several seconds. Is picking Beta by LWW timestamp guaranteed to be the best business outcome?

**Answer:** No. Wall-clock timestamps can reverse real order, and even when ordered chronologically, a later write is not guaranteed to deserve precedence. LWW is **a conflict-resolution policy** that can lose an update. For editorial content, you may need versions/siblings or user choice.

### Exercise 17 — Two concurrent version vectors

A key has version vector `[3,0]` at A and `[0,2]` at B. Under component-wise ordering, can you say A definitely knew B's update or B definitely knew A's update?

**Answer:** No. The two vectors are **incomparable component-wise**: `[3,0]` is larger in A's slot and smaller in B's slot. In the two-replica model, they represent two **causally concurrent** update branches. Metadata helps detect the conflict, not choose which content is right.

### Exercise 18 — G-Counter

A has G-Counter `[4,0]`, B has `[0,3]`. Merge using component-wise max. What are the resulting vector and total value? What if the same message from B arrives again?

**Answer:**

\[
merge([4,0],[0,3])=[4,3].
\]

The total value is \(4+3=7\). Merging again still yields `[4,3]` because **max is idempotent**, avoiding double-counting the same replica state. Yet if a client submits **two separate business increment requests due to a retry**, the counter cannot tell they shared one intent.

### Exercise 19 — PN-Counter and remaining seats

A class has one last seat. A and B are partitioned, and each decrements a PN-Counter by one to enroll a student. After merging, the value becomes negative. Does a plain PN-Counter preserve the non-negative invariant?

**Answer:** No. A PN-Counter provides **convergence of increments and decrements**, not non-negative balance enforcement when both sides decrement concurrently. You need pre-allocated seat quotas, transactions/coordination, or rejection/compensation policies.

### Exercise 20 — Reconciling add-only events

A creates event `Complete(U42,L10,id=E1)` and B creates `Complete(U42,L11,id=E2)`. Merging event sets via union, what is the final set? If E1 is resent, is it duplicated?

**Answer:** The final set is **{E1,E2}**. Union by event ID ensures a repeated E1 is not added a second time. However, if a client creates **two different IDs for the same completion `U42:L10`**, you also need a business uniqueness rule on `(studentId, lessonId)`.

### Exercise 21 — Read-your-writes

U42 writes progress version 12 at A. The next request hits B, which only has version 10. If the API promises read-your-writes, what should B do?

**Suggested solution:** B should not return version 10 as a completed read under that promise. It can **wait to catch up, route to a sufficiently fresh source, use session tokens/versions**, or return temporarily unavailable if it cannot meet the deadline. If eventual consistency suffices, stale reads may be allowed if documented differently.

### Exercise 22 — Monotonic reads

Within the same session, a client read version 12; the next request sees version 10. What violation is this? Must every other client also immediately see version 12?

**Answer:** This violates **monotonic reads** for that session under its promised definition. Other clients do not necessarily have to see 12 immediately if the system only provides session consistency. Distinguish **per-session guarantees** from global linearizability.

### Exercise 23 — CAP and ACID

A database uses transactions keeping all rows satisfying `CHECK balance >= 0`, yet a remote read replica can lag by 2 seconds. Can we claim the database is completely linearizable on every read path merely because it has ACID?

**Answer:** No. ACID consistency of invariants and transaction isolation/durability contracts do not make remote replica reads automatically observe new writes. Check **read-path consistency levels**, replication protocols, and write acknowledgment points.

### Exercise 24 — Timeout after commit

A client sends a POST to issue a certificate; the server commits successfully, yet the response is lost. The client times out and immediately sends a new POST with a different ID. What is the risk and how should it be fixed?

**Answer:** Two certificates or duplicate external effects may be created. You need a **stable idempotency key per business intent**, a uniqueness constraint at the authoritative source, queryable request status, and bounded retries. Timeouts must be treated as **unknown outcomes**, never assuming the server did nothing.

### Exercise 25 — PACELC

Two regions have healthy networking. Writes ACK only after the remote-region replica confirms, making responses slower. Does this scenario require a partition for a latency–consistency trade-off to appear?

**Answer:** No. Even **without a partition**, choosing synchronous multi-replica confirmation over local write plus async replication creates a trade-off among latency, consistency, and durability under the protocol. PACELC reminds us to consider both **P → A/C** and **Else → L/C**.

### Exercise 26 — Private data

Replica B holds a public cached copy of lesson L10. A commits changing L10 to private, then gets partitioned from B. If permission revocation must take effect immediately, may B keep serving content from its stale cache?

**Answer:** No, if doing so violates authorization policy. B needs a **sufficiently fresh permission verification path** or must refuse service when unable to verify. Cache availability must not override sensitive data protection when required by contract.

### Exercise 27 — Operational metrics

An API SLO achieved 99.9% successful requests this month. Can we conclude from this that the API guarantees CAP-A under any network partition?

**Answer:** No. 99.9% is **operational availability** over a specific window and counting rule, whereas CAP-A is a theoretical property for requests to non-failing nodes in the partition model. A system may be highly reliable day-to-day yet reject writes when quorum is lost.

### Exercise 28 — Testing partitions

A team runs load tests only under healthy networking, observes 100,000 GET/s, and claims the database survives all partitions without stale reads. What evidence is missing?

**Suggested solution:** Authorized fault injection is needed:
- Split replicas into groups and test reads/writes on each side.
- Record operation histories with invocation and response times.
- Check ACKed writes, failed outcomes, and unknown outcomes.
- Inspect quorums, leader elections, and follower lag.
- Reconnect links and verify log convergence and conflicts.
- Verify business invariants and access controls were not violated.

Healthy-network throughput **does not measure CAP behavior**.

### Exercise 29 — Serving locally while preserving an invariant

A class has 10 seats across two regions. To continue enrolling during disconnects without exceeding 10 seats, the team pre-allocates A=6 and B=4. Does this design violate CAP?

**Answer:** No. The system **pre-partitioned resource authority**. Each region can issue only seats within its local quota, so no cross-link coordination is needed for already-held quotas. Once A exhausts its quota, it cannot take B's quota across the partition. **The set of servable operations was restricted beforehand**; the design does not guarantee every request succeeds on every side.

### Exercise 30 — End-to-end design for a learning platform

A platform operates in two regions with these data types:
- Public and private lessons.
- Notes editable offline.
- Lesson progress that must not double-count.
- A class capped at 100 seats.
- Unique certificates.
- Statistics dashboards allowed to lag by one minute.

When the two regions split, propose **API statuses, consistency requirements, deduplication mechanisms, and recovery paths**. Do not name a specific commercial product.

**Reference solution:**

**1. Public lessons:** May serve from cache once content/version and permission policies allow staleness. Yet if lessons can become private during outages and immediate revocation is required, permission checks must use a sufficiently fresh source or fail closed.

**2. Offline notes:** Allow local writes with an **operation ID** and display a "not yet synced" status. When connectivity returns, sync and merge under published rules; same-paragraph conflicts may require resolution.

**3. Progress:** Write a unique completion record per `(studentId, lessonId)` or event ID with business deduplication. Without sufficient commit authority, return `pending`/unavailable—never "globally synced." Once committed, session GETs need read-your-writes/version checks.

**4. Class seats:** To enforce the 100-seat cap, use authoritative transactions/counters or pre-split **escrow quotas** if local enrollment during partitions is required. Reject or queue once a side exhausts its quota.

**5. Certificates:** Enforce a uniqueness constraint on `(student, course, certificate version)` with an idempotent workflow. Without quorum for valid issuance, return an incomplete/pending status instead of issuing certificates independently on both sides.

**6. Dashboards:** Use an eventual read model lagging within published bounds; monitor replica lag, event deduplication, and freshness.

**7. Recovery:** Sync logs/versions, reconcile local writes and event projections, handle duplicate/out-of-order events, audit unknown-outcome operations, and verify no oversold seats or duplicate certificates. Reopen strong endpoints only after safe serving conditions hold.

**8. Testing:** Run concurrent requests on both sides during partitions; measure read/write histories, timeouts, leader failovers, replica catch-up, stale-data security, and invariants. Report safety, availability, and UX separately.

**Conclusion:** A sound architecture does not say "all CP" or "all AP"; it defines **clear contracts per endpoint** and reports success only when required conditions have been satisfied.

## 27. Summary

**CAP is not "pick any two of C, A, P as you please."** For systems with distributed replicas and networks that can split, the core question is: **if sides cannot exchange messages, do we continue serving every operation or preserve a strongly consistent history?**

Three key concepts to remember:

- **Partition tolerance:** The model must account for lost or delayed messages and groups of nodes unable to communicate.
- **CAP Consistency:** In the theorem's standard model, linearizability requires every operation to appear atomic while respecting real-time order for non-overlapping operations.
- **CAP Availability:** Requests to non-failing nodes must eventually receive a valid operation response under the model—not merely a fast HTTP 503 or a monthly uptime SLO.

When a partition occurs, **prioritizing C** may force minority sides lacking quorum to reject or wait on certain operations. **Prioritizing A** may allow local reads and writes and accept unsynchronized results, yet requires conflict-resolution protocols and the understanding that **subsequent convergence never erases past stale observations**.

Quorums, leaders, Raft, and fencing help establish specific guarantees, yet **counting a majority or having a leader is not enough by itself to prove every read/write is linearizable**. In availability-first systems, LWW, version vectors, CRDTs, and event deduplication help handle certain conflicts, yet **do not automatically protect global invariants** such as preventing oversold seats, duplicate certificates, or leaks after permission revocation.

To understand any system accurately, distinguish:
1. **CAP-C** from **ACID Consistency**, and single-object consistency from multi-object transactions.
2. **Theoretical availability** from uptime/SLOs and practical service deadlines.
3. **Timeouts** from proof that an operation failed to commit.
4. **Replication** from durability and backups.
5. **Data convergence** from enforcing business invariants at every instant.
6. **Local acceptance** from cloud commits, and read models from sources of truth.
7. **Absence of partitions** from absence of latency–consistency trade-offs; PACELC helps frame questions in both states.

An engineer should always ask: **"Which data is replicated?", "Which protocol confirms writes?", "Where do reads go and how fresh must they be?", "If the network splits, which group has quorum?", "Do unservable requests wait, fail, or go pending?", "Can client retries repeat side effects?", "If both sides write concurrently, how do we merge?", "Which invariants must never break?", "When the network returns, who repairs diverged data?"**

This mindset bridges computer science fundamentals with networking, operating systems, consensus algorithms, databases, and real-world service design. Rather than stamping CP/AP onto an entire product, **design correctness and progress per operation**, test partition scenarios, and state clearly what users can trust when things go wrong.