# Framing the CAP Problem in a Partition-Prone Distributed System

When learning NoSQL, we often hear: **"A distributed system can only pick two out of three: Consistency, Availability, and Partition tolerance."** That phrase is easy to remember, but not precise enough to design a real-world system. It can mislead learners into thinking that "P" is a feature you can toggle on or off, or that a database always carries a fixed **CA/CP/AP** label regardless of configuration and query type.

The real question is: **when data replicas cannot communicate with each other yet still receive requests from users, how should they respond?** If one side has already acknowledged a successful write, is the other side—unaware of that change—allowed to return stale data? If it cannot be certain what the latest data is, must the isolated side wait, or is it permitted to continue processing locally?

This is the right way to **frame the CAP problem**: identify the data object, the operation contract, the surviving nodes, the broken network links, and the concrete read/write history; then explain **where and for whom** the tradeoff occurs.

This lesson illustrates CAP through a reservation system and timelines with concrete read/write values, then expands to **quorum, leader, read replicas, NoSQL systems, timeouts, data convergence, business-level choices, and partition fault testing**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Model a cluster with replication and a network partition.
2. Accurately define **C, A, P** under CAP; distinguish the C in CAP from ACID, and A from uptime SLA.
3. Construct a history containing an acknowledged write and a subsequent read to check linearizability.
4. Explain why, when a partition occurs, it is not possible to always guarantee both linearizability and strong availability for every involved request.
5. Understand how leaders/quorums create asymmetric behavior between the majority side and the minority side.
6. Know the limits of the formula `R + W > N`, LWW, and CRDTs when protecting business invariants.
7. Analyze operations such as seat reservation, inventory, payment, shopping cart, and reporting according to the appropriate consistency level.
8. Avoid classifying all of MongoDB, Cassandra, DynamoDB, or Redis under a single CAP label.
9. Design a fault-injection lab, collect timestamps, versions, and request IDs, and verify outcomes after the network recovers.

## 2. Running Example: Two Regions, One Last Seat

Suppose a ticketing platform stores:

~~~json
{
  "eventId": "concert-42",
  "seatId": "seat-007",
  "status": "FREE",
  "reservationId": null,
  "version": 10
}
~~~

Data is replicated across two regions:

~~~text
         Region A                            Region B
    +----------------+                 +----------------+
    | Replica A      |                 | Replica B      |
    | seat-007: FREE | <-------------> | seat-007: FREE |
    | version: 10    |   Replication   | version: 10    |
    +----------------+                 +----------------+
            ^                                  ^
            |                                  |
        Client An                          Client Binh
~~~

Business invariant:

> A seat must never have two **successfully confirmed** reservations for two independent requests.

At 10:00, the network link between A and B breaks. Both A and B continue running normally and still receive requests from clients in their respective regions:

~~~text
        Region A                            Region B
    +----------------+                  +----------------+
    | A still alive  |      X X X       | B still alive  |
    | seat = FREE    |   Disconnected   | seat = FREE    |
    +----------------+                  +----------------+
            ^                                   ^
            |                                   |
      reserve(A-101)                       reserve(B-202)
~~~

During the network outage, two customers simultaneously request to reserve `seat-007`. Each replica only knows its local pre-partition record is `FREE` and has not received the other side's update.

If **both A and B return `RESERVED`**, two customers have been promised the same seat. If one side must wait for sufficient information before confirming, that side may be unable to complete the request while the network is partitioned.

This is the core conflict. To reason rigorously, we need to define each letter of CAP.

## 3. C — Consistency in the CAP Theorem

In the CAP model, **Consistency** is usually formulated as **atomic consistency / linearizability** of operations on a single data object.

Intuition:

- A completed operation can be thought of as taking effect at **a single logical point** between its invocation and its response.
- If operation A completes **before** operation B begins, the linear order must place A before B.
- For **overlapping** operations, multiple valid orders may exist; there must be at least one order that satisfies the sequential specification and real-time constraints.

### 3.1. Register Example

Initially a register holds `x = 0`:

~~~text
10:00:00.010  Client A calls write(1)
10:00:00.020  write(1) returns SUCCESS
10:00:00.030  Client B calls read()
10:00:00.040  read() returns result
~~~

If there are no other writers, a **linearizable read** that starts after the acknowledged write must return **1**. Returning 0 violates the specification of a linearizable register.

This **does not mean** every replica must hold identical bytes at every millisecond. A secondary replica might not have received the change yet, but a system that promises linearizable reads must **route/wait/verify** so it never exposes a stale value that violates the contract.

### 3.2. Do Not Confuse It with the C in ACID

| Concept | Core Question |
| --- | --- |
| **CAP Consistency** | Can the operations be explained by a single linear order that respects real-time ordering? |
| **ACID Consistency** | Does the transaction preserve integrity constraints and data invariants? |
| **Serializability** | Are the transactions equivalent to some serial execution schedule? |
| **Strict serializability** | Are transactions both serializable and respectful of real-time ordering? |
| **Eventual consistency** | Can replicas temporarily diverge and converge once no new changes arrive, under the system's assumptions? |

Do not use "valid schema" to infer CAP consistency. Likewise, do not extrapolate "a single document is updated atomically" into "the entire multi-document workflow has strict serializability."

## 4. A — Availability in the CAP Theorem

In the CAP model, **Availability** is defined strongly: **every request sent to a non-failing node must eventually receive a valid response according to the specification**.

There are three important notes:

1. **An isolated node that is still alive** is still a non-failing node. If it receives a request and has to wait indefinitely because it cannot reach other nodes, strong availability is not preserved for that request.
2. "Eventually" is a **liveness** condition. It does not automatically impose a p95 under 150 ms or a sub-second timeout.
3. A response such as `HTTP 503` or `UNAVAILABLE` **does not turn a rejected operation into a successfully served operation**.

### 4.1. CAP Availability Is Not Uptime SLA

A system can achieve 99.95% monthly uptime yet reject writes in an isolated region. It still violates the CAP availability guarantee **under the failure scenario and operation type being analyzed**, if strong availability is required at that surviving node.

Conversely, a system that eventually returns a result after 30 seconds may satisfy the theoretical liveness condition, yet still violate a 150 ms latency SLO.

We should separate them:

~~~yaml
formalModel:
  availability: "eventual valid response at non-failing nodes"
operationalSLO:
  p95LatencyMs: 150
  requestTimeoutMs: 800
  monthlySuccessRate: "99.95%"
  maximumStalenessSeconds: 3
~~~

These numbers are **examples**, not part of the theorem.

### 4.2. Valid Business Response vs. Partition Rejection

If the seat has genuinely been reserved, an `ALREADY_RESERVED` response can be completely valid.

However, if a replica does not know whether the seat has been reserved in another region, it cannot arbitrarily reply "sold out" to every request and claim to remain available. **The response must conform to the operation specification**, not just be any arbitrary HTTP response.

## 5. P — Partition Tolerance

A **network partition** is a situation in which some subsets of nodes cannot exchange required messages for a period of time. Nodes within each group may still be running and serving clients close to them.

Real-world forms include:

- Bidirectional communication loss between two regions.
- Unidirectional communication loss.
- Packet drops or prolonged delays indistinguishable from a network cut.
- Firewall, routing, load balancer, or DNS issues splitting connectivity.
- A client can reach node A, while node A cannot talk to the required replicas.

### 5.1. P Is Not a Toggle Switch

If you deploy over a network that can fail, you cannot **choose "CA" to eliminate the possibility of partitions**. You can reduce their probability, limit their blast radius, and design appropriate responses, but you cannot control every network failure.

### 5.2. Crashed Node vs. Isolated Node

| Phenomenon | Node still processes locally? | Other nodes reachable? |
| --- | --- | --- |
| Complete crash | No | No |
| Isolated from part of the cluster | Possibly | Not with the other side |
| Overload / GC pause | May be very slow | May be delayed |
| Replica lag | Can serve reads | Connected, but state is stale |
| Split-brain | Both sides may claim write authority | Cannot verify authority |

What CAP focuses on is **nodes that are still alive yet unable to exchange information to uphold a shared contract**.

## 6. Fixing the "Pick Two Out of Three" Phrasing

A more accurate and useful phrasing is:

> **When a partition affects nodes that must coordinate for the same operation, you cannot always guarantee both linearizable consistency and valid completion for every request sent to surviving nodes.**

When the network is healthy, a system can be both **consistent and available**. During a partition:

- A group with a quorum may continue strong reads/writes.
- The minority group may have to reject or wait on strong operations.
- Some endpoints may return stale reads if the contract allows it.
- Objects that do not require coordination with the severed side can keep operating.
- An API may accept a **PENDING intent** rather than promising an immediate CONFIRMED outcome.

Therefore, **CP/AP describes a policy under a specific failure scenario**, not an absolute label attached to a database logo.

## 7. History H1 — A Confirms a Write, B Reads After Disconnection

Suppose both A and B hold register `x`, initially:

~~~text
A.x = 0
B.x = 0
~~~

At 10:00, the A↔B link is severed, while each node continues receiving local requests.

### 7.1. Timeline with Concrete Timestamps and Data

| Assumed UTC Time | Location | Event | State |
| --- | --- | --- | --- |
| 10:00:00.000 | Network | A↔B severed | `A.x=0`, `B.x=0` |
| 10:00:00.010 | Client 1 → A | Invoke `write(1)` | — |
| 10:00:00.020 | A | Locally store `x=1` | `A.x=1`, `B.x=0` |
| 10:00:00.030 | A → Client 1 | Return `SUCCESS` | Write acknowledged |
| 10:00:00.040 | Client 2 → B | Invoke `read()` | B still has `x=0` |
| 10:00:00.050 | B | Must respond | ? |

Under the register specification, **the write completed before the read began**. With no other writers, a linearizable read must observe `1`.

Yet B has received no message from A and does not know A modified `x`.

### 7.2. If B Returns 0

~~~text
write(1) -> SUCCESS
read()   -> 0
~~~

The system served the local read, but **the history is not linearizable** for that register: a write succeeded earlier, and a read that started afterward saw the old value.

### 7.3. If B Waits or Rejects the Strong Read

~~~text
write(1) -> SUCCESS
read()   -> WAIT / TIMEOUT / UNAVAILABLE
~~~

The system avoids returning data that violates strong consistency, but B is alive and **cannot complete the read per specification** while the partition persists. It traded off CAP availability for that request.

### 7.4. Why B Cannot Guess Correctly

Consider two possible worlds:

| World | What did A do? | What has B observed since the partition? | Correct read value |
| --- | --- | --- | --- |
| W0 | No new writes | No messages from A | 0 |
| W1 | `write(1)` succeeded | No messages from A | 1 |

To B, **its local information in W0 and W1 is identical**. If B always returns 0, it is wrong in W1. If it always returns 1, it is wrong in W0. No algorithm relying solely on B's local information can guarantee returning the right answer in **every partition history** while always completing the operation.

That is the intuition behind the **indistinguishability** argument.

### 7.5. What Must Not Be Inferred

- Not every operation on every node must stop. A may still retain authority to serve.
- If the design forbids A from acknowledging writes with only one replica, history H1 might **not occur**: the tradeoff manifests earlier as the write being blocked.
- An eventual `read()` on B might be allowed to return 0; in that case, **the contract is not a linearizable read**.
- You must specify the key, routing, and read/write consistency levels—not just stare at a diagram of two servers.

## 8. History H2 — Both Sides Accept Writes

An Order initially has:

~~~json
{
  "orderId": "O900",
  "status": "CREATED",
  "version": 7
}
~~~

During a partition:

| Time | Region A | Region B |
| --- | --- | --- |
| 10:01:00 | Client A calls `set(CANCELLED)` | — |
| 10:01:01 | A saves and returns SUCCESS | — |
| 10:01:02 | — | Client B calls `set(CONFIRMED)` |
| 10:01:03 | — | B saves and returns SUCCESS |
| 10:01:04 | Read A → `CANCELLED` | Read B → `CONFIRMED` |
| 10:03:00 | Network heals | Needs reconciliation |

Allowing writes on both sides can increase local availability, but it leaves two **confirmed** states that have not been synchronized.

### 8.1. Last-Write-Wins Does Not Preserve Every Intent

Suppose after healing, the system picks `CONFIRMED` because its timestamp is considered newer:

~~~text
A already reported CANCELLED successfully.
B already reported CONFIRMED successfully.
Final converged state: CONFIRMED.
~~~

The two replicas agree on one value, yet **an already confirmed cancellation intent** may be lost. If the customer already received a cancellation email or a refund was initiated, LWW cannot simply erase those side effects.

### 8.2. Returning to the Seat Problem

~~~text
Region A: reserve(seat-007,A101) -> RESERVED
Region B: reserve(seat-007,B202) -> RESERVED
~~~

When the network heals, picking A101 as the "winner" does not undo the promise already sent to B202. To protect **one seat having at most one confirmed booking**, you need a single authority, a transaction/conditional write, or pre-allocated usage rights—not just post-hoc reconciliation.

### 8.3. Changing the API to PENDING Changes the Contract

During a partition, the API can return:

~~~json
{
  "requestId": "B202",
  "status": "PENDING_CONFIRMATION"
}
~~~

That is a commitment **to accept the intent for later processing**, not an assertion that the seat belongs to the customer. An endpoint that accepts PENDING requests can be more available, but it **does not prove** that `reserveConfirmed` is simultaneously linearizable and available.

## 9. Three-Node Example and Majority Quorum

Suppose there are three replicas `A`, `B`, `C` and the protocol requires a **majority of two nodes** to confirm a write.

~~~text
N = 3
Majority = 2

Network partition:
  Group 1: A <--> B
  Group 2: C
  No connection between groups.
~~~

~~~mermaid
flowchart LR
    X["Group 1 Client"] --> A["Node A"]
    A <--> B["Node B"]
    Y["Group 2 Client"] --> C["Node C"]
    B -.- P["Disconnected"]
    P -.- C
~~~

### 9.1. The Majority Group Can Continue

A and B have **2/3 nodes**, which forms a majority. If the replication/consensus protocol and request mode genuinely enforce quorum-based write authority, the A/B group can continue serving appropriate strong writes/reads.

### 9.2. Node C Is Alive but Lacks Quorum

C may pass health checks, receive client requests, and hold older data, yet **it lacks authority to confirm writes requiring a majority**. To prevent split-brain or exposing conflicting states, C must wait or reject those strong operations.

This does not mean **the entire cluster is down**: the majority group is still operational. Some systems even allow C to serve local/stale reads under a different contract.

### 9.3. Why Is a Two-Node Cluster Sensitive to a 1–1 Partition?

If `N=2` and majority is strictly greater than `N/2`, you need **both** nodes. A 1–1 partition leaves neither side with a majority. A three-voter cluster can split 2–1, though depending on the system a witness/arbiter may only vote without storing data. Never assume every read/write is guaranteed just because the voter count is odd.

## 10. Quorums R, W, and the Formula R + W > N

A simple read/write quorum model uses:

- `N`: number of replicas for a data item.
- `R`: number of replicas participating in a read.
- `W`: number of replicas participating in a write/ack.

A common condition is:

\[
R + W > N
\]

With a **fixed** replica set, any subset of `R` nodes and any subset of `W` nodes must **overlap in at least one node**.

Example:

~~~text
N = 3
R = 2
W = 2

R + W = 4 > 3
~~~

### 10.1. Quorum Overlap Alone Does Not Guarantee Linearizability

You must also know:

- Which writes have committed and been acknowledged?
- Does the read pick the **latest valid version**, or use a proper read barrier / quorum read?
- How are concurrent writes ordered and conflict-resolved?
- Do quorums always come from the same owner set, or is **sloppy quorum** used?
- Are there leader terms, membership changes, failovers, or hinted handoff?
- Can LWW timestamps and durability cause an already acknowledged write to be rolled back?

**`R + W > N` is a set-intersection property in a simplified model**; by itself it does not prove every NoSQL implementation is linearizable.

### 10.2. Example Table

| N | R | W | R+W>N? | Basic Consequence |
| ---: | ---: | ---: | --- | --- |
| 3 | 2 | 2 | Yes | Quorums overlap; requires multiple replicas for both reads and writes |
| 3 | 1 | 3 | Yes | Reads contact few replicas; writes require all |
| 3 | 1 | 1 | No | Reads and writes may touch disjoint replicas |
| 5 | 3 | 3 | Yes | Majority for both |
| 5 | 2 | 2 | No | Two quorums can be completely disjoint |

During a partition, if one side cannot reach `W` replicas, writes requiring `W` cannot be served. That is an inherent tradeoff, not a strange database bug.

## 11. Leader, Elections, and Split-Brain

Some systems elect a **leader** for each data range:

~~~text
               Client
                 |
               Leader A
               /      \
          Replica B   Replica C
~~~

A partition creates:

~~~text
{ A }  |  { B, C }
~~~

If A still believes it is the leader and accepts writes while B/C elect a new leader that also accepts writes, **split-brain** can occur: two sides independently claim write authority over the same state machine.

### 11.1. Terms/Epochs and Quorums

Strong protocols typically manage:

- Elections with `term`/`epoch` numbers.
- Majority requirements to confirm commit authority.
- Revoking old writers once a newer term exists.
- Fencing tokens to block actions from stale workers/leaders on external resources.

A node being alive or able to reply to `PING` **does not mean** it still holds commit authority.

### 11.2. Fencing Tokens

Suppose worker A held token 41, and after failover worker B holds token 42. The target resource tracks the highest seen token and enforces:

~~~text
reject write if fencingToken < maxSeenToken
~~~

When A comes back and sends a write with token 41, it is rejected. The critical requirement: **the target resource itself must validate the token**; merely logging the token in the application is not enough.

### 11.3. Leases and Clocks

Leases can bound how long a leader is allowed to write, but they depend on assumptions about clock drift, lease duration, and message delays. You cannot assume that "A's local clock says its lease hasn't expired" guarantees A still holds authority under arbitrary partitions.

## 12. Timeouts and Unknown Outcomes

A request with no response can happen because:

- The node crashed.
- The network is cut in one or both directions.
- Messages arrived late or queued too long.
- The node is overloaded or in a GC pause.
- The database committed, but **the response was lost**.

Example:

~~~text
10:10:00.000  Client sends reserve(requestId=R42)
10:10:00.450  Database commits successfully
10:10:00.460  Response is lost
10:10:00.800  Client sees TIMEOUT
~~~

**TIMEOUT does not prove the write did not happen.** If a client retries a non-idempotent inventory decrement, the same intent may be applied twice.

### 12.1. Distinguishing Operation from Attempt

~~~text
logicalRequestId = R42
attempt-1 -> UNKNOWN_OUTCOME
attempt-2 -> retry same intent
~~~

A sound design needs a stable intent ID, deduplication/transaction state, and a reconciliation path. Protecting concurrent writes with CAS or conditional updates **does not automatically solve duplicate retries**.

### 12.2. Availability and Timeouts

CAP describes theoretical guarantees when a request is sent to a non-failing node. Production SLAs have their own deadlines: an API may return `503` after 800 ms so users are not kept waiting too long. That is a **reasonable product decision**, not something that makes an uncompleted request available in the formal sense.

## 13. Post-Partition Convergence Does Not Automatically Protect Business Logic

An eventual system can exhibit:

~~~text
During partition:
  Replica A: status=CANCELLED
  Replica B: status=CONFIRMED

After healing:
  Replica A: status=CONFIRMED
  Replica B: status=CONFIRMED
~~~

The replicas have **converged**, yet a cancellation already confirmed by A may be lost. If external systems already triggered a refund or email, the fallout must be handled.

### 13.1. LWW

Last-write-wins is simple and can converge quickly, but **it drops one version**. Clock skew makes timestamp ordering even less reliable at capturing true intent or causality.

### 13.2. Per-Attribute Merge

Merging two edits can help when fields are independent. However, an address composed of street/city/postalCode is a single business unit; mixing fields from two different edits can produce an invalid result even without a technical conflict.

### 13.3. Event Logs, Idempotency, and Compensation

For bookings or payments, you need **operation ID, event ID, amount, confirmation state, and source of authority**. Having identical final records across replicas does not replace reconciling side effects already emitted externally.

## 14. Escrow/Quota: Changing the Model to Reduce Coordination

Suppose 100 items remain in stock and two regions serve orders. If both A and B store the same `stock=100` and decrement independently, overselling can occur.

One approach is **pre-allocating selling rights**:

~~~text
Global available stock = 100
Allocated quota A      = 60
Allocated quota B      = 40
~~~

During a partition:

- A can confirm up to 60 units from its allocated quota.
- B can confirm up to 40 units.
- If A exhausts its 60 while B still has 20, A **cannot unilaterally take B's 20** without a safe transfer protocol.

This reduces coordination needed for each local operation. It **does not eliminate CAP**; it changes how the invariant is represented using allocated rights.

### 14.1. The Quota Invariant

\[
\sum_{i=1}^{n}\text{quota}_i \leq \text{available inventory}
\]

Transferring quota, reclaiming it from dead regions, and granting additional quota still require authority and protection against **double allocation**. You cannot copy 100 to both A and B and call it escrow.

### 14.2. The New Tradeoff

A may temporarily appear "out of stock" even though B still has quota. The business accepts reduced allocation flexibility in exchange for safer local serving during a partition.

## 15. CRDTs and Convergence

Certain data structures can be designed to merge without losing additive operations. An example is a two-replica **G-Counter**.

Initially, logical count = 10, represented as a vector:

~~~text
Initial = [10, 0]
~~~

During a partition:

~~~text
A increment 2 times -> [12, 0]
B increment 3 times -> [10, 3]
~~~

When healed:

~~~text
merge per-component max:
[max(12,10), max(0,3)] = [12,3]

value = 12 + 3 = 15
~~~

This structure preserves increments under its assumed model. With a single scalar using LWW, some increments could be lost.

### 15.1. Do Not Equate Convergence with Non-Negative Stock

A PN-counter can merge increments and decrements, but that **does not automatically prevent** two sides from decrementing beyond remaining inventory during a partition. Protecting bounded resources requires **escrow/rights**, a single authority / conditional write, or an appropriate coordination protocol.

### 15.2. Not Every Domain Object Has a Correct Automatic Merge

Order state machines, refund commands, and address edits often require business-specific conflict handling; choosing a technical merge algorithm alone does not capture **user intent**.

## 16. When the Network Heals, What Must the System Do?

Network healing does not mean data is instantaneously consistent:

~~~text
1. Detect restored connectivity.
2. Exchange missing logs/versions.
3. Determine committed operations and term/authority.
4. Repair or merge replicas.
5. Reconcile UNKNOWN/PENDING requests.
6. Update caches/search/read models.
7. Execute compensation for invalid business commitments.
8. Verify final state and acknowledged data.
~~~

Metrics to monitor:

| Metric | Purpose |
| --- | --- |
| Replication lag | How far behind (time/versions) a replica is |
| Conflict count | How many keys/operations diverged |
| Repair throughput | Catch-up speed once the network recovers |
| Rollback count | Whether weakly acknowledged writes were lost after failover |
| Unknown requests | Intents that need re-verification |
| Compensation pending | Business actions not yet compensated |
| Recovery duration | How long until SLOs are restored |
| Invariant violation | Whether overselling, double booking, or data leaks occurred |

**Convergence of final state does not prove that responses sent during the partition were all correct**. You also need the operation history.

## 17. CAP and PACELC

Even when the network **is not partitioned**, systems must balance latency and consistency. A common framework for expressing this is **PACELC**:

> If there is a **P**artition, trade off **A**vailability vs. **C**onsistency; **E**lse (no partition), trade off **L**atency vs. **C**onsistency.

Hypothetical example:

~~~text
Round trip to local replica:    5 ms
Round trip to another region:  90 ms
~~~

Reading from a replica close to the client can be fast but stale. Reading through a leader/quorum may require extra coordination, offering stronger guarantees depending on the algorithm and configuration.

You cannot compute a database's exact p95 latency from two RTT numbers alone: batching, queuing, message round trips, caching, I/O, and involved shards all matter.

### 17.1. Which SLOs Should You Measure?

- Read/write p50, p95, p99.
- Timeout/error rate.
- Data staleness age.
- Replication/conflict backlog.
- Recovery time and data loss.
- Correctness/invariant violations.

CAP is a **model boundary**, not a substitute for benchmarks and product SLOs.

## 18. Evaluating Specific NoSQL Systems

Avoid slapping a fixed label on an entire vendor without examining **the operation, read/write modes, indexes, regions, and topology**.

### 18.1. MongoDB Replica Set

A replica set has a primary and secondaries. When analyzing a partition, ask:

- Who is the primary, and how do elections/quorums work?
- At what level does `writeConcern` acknowledge writes? Can writes acknowledged under a weak concern be rolled back after failover?
- What are `readConcern` and read preference?
- Can reads hit secondaries and see older versions?
- Are sessions/causal context used for read-after-write?

**Do not conclude** that "MongoDB is always CP for all reads/writes" or "all reads from secondaries are linearizable."

### 18.2. Cassandra and ScyllaDB

Wide-column stores offer per-operation consistency levels on read/write paths:

- Levels requiring fewer replicas can serve more requests when some replicas are unreachable.
- Quorums can time out when insufficient replicas are reachable.
- LWT/CAS uses its own coordination mechanism to protect conditional updates.
- Hinted handoff, repair, datacenter topology, and concurrent write handling all affect outcomes.

`R+W>N` is only an overlap condition under a specific model; making claims about linearizability requires understanding the actual **protocol and mutation type**.

### 18.3. DynamoDB

DynamoDB provides:

- Read consistency modes per API and index type.
- Conditional writes and `TransactWriteItems` within their supported scope.
- GSIs, which generally have different read/replication semantics than strongly consistent reads on the base table.
- Global tables across multiple regions with their own update and conflict-handling mechanisms.

Always ask **which region, which table/index, which mode, and which confirmation condition** before drawing conclusions.

### 18.4. Redis

Redis provides atomic commands on keys within its server model, but:

- Primary–replica replication can be asynchronous.
- Reads from replicas can be stale.
- Failover and persistence affect durability of acknowledged writes.
- Redis Cluster routes by hash slots and has specific serving policies during cluster splits.
- `WAIT` waits for replica acknowledgements; **it does not turn arbitrary workflows into consensus transactions**.

Do not call Redis permanently "CA" or "AP" outside a concrete context.

### 18.5. Search and Read Models

~~~text
Authoritative DB -> CDC / events -> Search index
~~~

A search query may keep working while the source is temporarily unavailable, returning stale data. That is suitable for search/recommendations governed by a freshness SLO; you should not use unverified search state to decide **permission revocation, payments, or reserving the last seat**.

### 18.6. Questions to Ask Instead of Vendor Labels

| Question | What Must Be Specified |
| --- | --- |
| Write authority | Leader, quorum, region owner, or multiple writers |
| Read path | Primary, secondary, quorum, cache, or GSI |
| Consistency mode | Strong, causal, or eventual per API |
| Ack semantics | What commit/durability level is guaranteed |
| Partition behavior | Do majority/minority sides continue serving? |
| Conflict handling | CAS, LWW, versions, CRDT, merge |
| Recovery | Replay, repair, rollback, compensation |

## 19. Simulating a Partition in Python

This is an **educational simulation**, not a consensus algorithm, safe replication, or a real database.

~~~python
from dataclasses import dataclass


@dataclass
class Replica:
    name: str
    value: int = 0


a = Replica("A")
b = Replica("B")
link_up = True


def replicate(source: Replica, target: Replica):
    if not link_up:
        return False
    target.value = source.value
    return True


def local_write(node: Replica, value: int):
    node.value = value
    return "SUCCESS"


def local_read(node: Replica):
    return node.value


assert a.value == b.value == 0

# A and B continue serving local clients, but cannot communicate.
link_up = False

print("A write:", local_write(a, 1))
# B reads AFTER A's write already reported SUCCESS.
print("B read:", local_read(b))
print("A:", a.value, "B:", b.value)

# Heal and copy one way solely to illustrate convergence.
link_up = True
replicate(a, b)
print("After heal:", a.value, b.value)
~~~

Illustrative output:

~~~text
A write: SUCCESS
B read: 0
A: 1 B: 0
After heal: 1 1
~~~

The result `B read: 0` violates a linearizable read contract on the same register if A's write was acknowledged before the read. Replicas becoming identical after healing **does not retroactively fix the stale response already returned**.

This script has no real network, quorum, failover, concurrent threads, durability, or idempotency. It only demonstrates **B's lack of local information**.

## 20. Testing Partitions in a Lab Environment

Only inject network faults on an **isolated test cluster with synthetic data**. Never arbitrarily block production traffic.

### 20.1. Sample Experiment Configuration

~~~yaml
experimentId: cap-lab-01
databaseAndVersion: "specify product/version"
topology: "three nodes, replication factor three"
data:
  key: "cap-lab/register-1"
  initialValue: 0
fault:
  kind: "bidirectional partition"
  groups: ["A,B", "C"]
operations:
  - "write(1)"
  - "read()"
capture:
  - "operationId, requestId, attemptId"
  - "invokeAt and responseAt"
  - "read/write consistency"
  - "node, leader, term, version"
  - "ack, conflict, timeout"
  - "authoritative post-heal verification"
~~~

This is only a **template of information to record**, not the syntax of a specific fault-injection tool.

### 20.2. Procedure

1. Lock down the contract: linearizable or eventual read; single key or multi-key transaction?
2. Initialize data and versions; verify a healthy-network baseline.
3. Introduce a reversible partition between the test groups.
4. Send writes/reads to both sides according to a predefined timeline.
5. Capture **responses, errors, timeouts, consistency modes, and versions**, not just health status.
6. Record outcome `UNKNOWN` if the client times out without proof that the write failed to commit.
7. Restore the network; observe replication, merges, rollbacks, and repair.
8. Re-read from the authoritative source using the appropriate consistency level.
9. Evaluate the operation history and business invariants.
10. Repeat with unidirectional partitions, failovers, and different concurrency levels if supported.

### 20.3. Observation Log Table

| Time | Client/Node | Operation | Result | Notes |
| --- | --- | --- | --- | --- |
| t0 | All | Initialize `x=0` | OK | version 10 |
| t1 | Network | Partition `{A,B}|{C}` | Fault active | Record network path |
| t2 | Client A | `write(1)` | Actual ACK/timeout | Record mode |
| t3 | Client C | `read()` | Actual 0/1/error | Record mode |
| t4 | Network | Heal | Restore | Monitor catch-up |
| t5 | Source | Read verify | Value/version | Authoritative source |

Do not mark a test as "pass" merely because processes return to `healthy`. **Data correctness and response validity** are what must be verified.

## 21. Constructing a Linearizability History from Data

Example:

~~~text
W:
  invoke  = 10:00:00.010
  response= 10:00:00.030
  write(1) -> SUCCESS

R:
  invoke  = 10:00:00.040
  response= 10:00:00.050
  read() -> 0
~~~

Because `response(W)` is **before** `invoke(R)`, every valid linear order must place W before R. With a register initially at 0 and no other writers, R must return 1. This is a **non-linearizable history** under the stated assumptions.

### 21.1. Overlapping Operations Can Reorder

~~~text
W1 write(1): invoke=0,  response=30
W2 write(2): invoke=10, response=20
R  read():   invoke=40, response=50, result=1
~~~

W1 and W2 overlap; we can order W2 then W1, and then R observes 1. You cannot infer effect order solely from **the start or end order** of overlapping operations.

### 21.2. Clock Skew

If A is 200 ms fast and B is 150 ms slow, sorting logs across both nodes by wall-clock time can invert send/receive message causality. When analyzing:

- Use monotonic clocks for durations within a single process.
- Use correlation IDs, message IDs, terms, and source versions to reconstruct causal order.
- Record clock uncertainty when comparing timestamps across nodes.
- Never compare `System.nanoTime()` from two separate JVMs as a global clock.

### 21.3. Pending Operations

A timed-out write may have committed. If the outcome is unknown, the history must record `UNKNOWN`. A serious checker must handle incomplete operations rather than silently ignoring every write that lacks a response.

## 22. Choosing Policies by Business Requirement

| Problem | Risk if Both Sides Write | Design Direction |
| --- | --- | --- |
| Unique seat | Double booking | Single authority / conditional transaction or PENDING |
| Limited inventory | Oversell | Atomic conditional decrement or escrow |
| Payment capture | Double charge | Ledger, idempotency, authoritative transaction source |
| Offline shopping cart | Two devices edit independently | Merge, versions, conflict rules |
| Like/view count | Counter may temporarily drift | Aggregation/CRDT when semantics fit |
| Search catalog | Stale data | Freshness SLO; authoritative source for critical decisions |
| Dashboard | Delayed statistics | Eventual read model, reconciliation |
| Access revocation | Stale replica keeps allowing access | Strong consistency/authority for sensitive auth checks |

### 22.1. One Application Can Have Multiple Contracts

~~~text
Reservation writes: conditional / authoritative.
Catalogue reads: cached / eventual.
Cart offline writes: mergeable by domain rules.
Payment events: idempotent authoritative ledger.
Analytics: delayed materialized summary.
~~~

Those are **multiple workloads with different requirements**, not a trick where one database is "both CP and AP" for the same partitioned operation.

## 23. Common Misconceptions

| Misconception | Why It Is Wrong | Accurate Understanding |
| --- | --- | --- |
| "Pick C + A, drop P." | Networks can still break | Design policies for partition scenarios |
| "You must always sacrifice one letter." | Without partitions you can have both C and A | The tradeoff surfaces under network faults |
| "Availability = 99.99% uptime." | Different from the formal definition | Measure SLOs separately |
| "A fast HTTP 503 means available." | The operation was not executed | Evaluate valid responses per spec |
| "C means all replicas are always identical." | That is not linearizability | Analyze read/write API semantics |
| "C in CAP = C in ACID." | Two different meanings | Distinguish linearizability from invariants |
| "P means having three replicas." | P is a network partition | Examine links and topology |
| "An alive node can always write." | It may lack quorum | Verify authority |
| "R+W>N automatically guarantees linearizability." | Only guarantees overlap under assumptions | Inspect protocol, versions, membership |
| "Every database has a fixed CP/AP label." | Changes by config/API | Analyze per operation |
| "LWW keeps every acknowledged write." | Can silently drop an intent | Business-aware conflict resolution |
| "CRDT counters prevent overselling." | Convergence does not enforce finite stock | Use escrow/conditional writes |
| "A timeout definitely means no commit." | The response may have been lost | Handle unknown outcomes, idempotency |
| "Once healed, everything is right." | Repair/compensation may remain | Reconcile history and invariants |
| "Reading final state is enough." | May miss earlier invalid promises | Log invocations and responses |
| "Test partitions in production." | Risks downtime and data loss | Use an isolated lab |

## 24. Practice Exercises

### Exercise 1 — Verify a Read/Write History

Initially A/B have `x=0`. After a partition, A returns SUCCESS for `write(1)`. B receives `read()` afterward and returns 0.

1. Under a linearizable read contract, is this history valid?
2. If B waits to avoid returning stale data, what is traded off?
3. Why can B not know whether A wrote in every history?
4. If B only promises eventual reads, how does the conclusion change?

### Exercise 2 — Distinguish CAP from SLA

Explain why 99.95% uptime is not the A in CAP, why a fast `503` does not prove availability per specification, and why p95 latency must still be measured independently.

### Exercise 3 — Three-Node Quorum

A partition splits `{A,B}` and `{C}`, requiring a majority of two nodes.

1. Which side achieves majority?
2. What might a client sending a strong write to C observe?
3. Under what contract could C return local stale reads?
4. How must C catch up after healing?

### Exercise 4 — Five-Node Quorum

Given `N=5`, examine `(R,W)=(3,3)`, `(1,5)`, `(2,2)`.

1. Which pairs satisfy `R+W>N`?
2. What does this condition guarantee, and what does it not guarantee?
3. Under a 3–2 partition, which operations can be affected?

### Exercise 5 — Two Regions Reserving One Seat

Two independent requests both receive `RESERVED` for the same seat during a partition.

1. Which invariant was violated?
2. Does LWW after healing undo the promise made to the losing customer?
3. Design a `PENDING_CONFIRMATION` flow or single seat authority.
4. What request IDs and event logs are needed for compensation?

### Exercise 6 — Inventory Escrow

Stock=100, quota A=60, B=40.

1. During a partition, how many units can A sell at most if no prior sales occurred?
2. A sells all 60 while B has 20 left: why cannot A unilaterally take those 20?
3. What condition must a quota transfer protect?
4. Why is copying `stock=100` to both A and B not escrow?

### Exercise 7 — CRDT Counter

Initial vector `[10,0]`. A increments twice, B increments three times.

1. What are the two vectors during the partition?
2. What does component-wise max merge produce?
3. What can an LWW scalar lose?
4. Why is a convergent counter insufficient for non-negative stock?

### Exercise 8 — Timeout After Commit

A database commits a reservation, the response is lost, and the client times out and retries.

- Why can you not conclude the first attempt never executed?
- How does a logical request ID differ from an attempt ID?
- What must an idempotency ledger record?
- What bug can a crash between updating stock and writing the dedup record cause?

### Exercise 9 — History with Clock Skew

A is 200 ms ahead of true UTC, and B is 150 ms behind. A sends a message at 10:00:00.100 true time, and B receives it at 10:00:00.150 true time.

1. What timestamp does each node log?
2. How can sorting by timestamps invert the order?
3. How do message IDs / source versions help?
4. Can monotonic clocks in two separate JVMs be compared directly?

### Exercise 10 — Choosing Consistency per API

Propose a partition policy for:

~~~text
POST /tickets/reserve-confirmed
POST /cart/items (offline)
GET  /products/search
POST /payments/capture
GET  /analytics/daily-summary
~~~

For each API, specify the source of authority, acceptable staleness, PENDING/UNAVAILABLE behavior, idempotency, and reconciliation.

### Exercise 11 — Critiquing Vendor Labels

Someone claims: "MongoDB is always CP, DynamoDB is always AP, Redis is always CA." Write critique questions covering read/write concern, leader/quorum, table/index, region, consistency mode, failover, acks, stale reads, and conflict resolution.

### Exercise 12 — Designing a Fault-Injection Test

Design a three-replica lab with a 2–1 partition: initialize data/versions, lock down the contract, safely inject network faults, send operations to both sides, collect responses and timestamps, heal, reconcile against the authoritative source, and evaluate the history.

## 25. Architecture Decision Workflow

~~~mermaid
flowchart TD
    A["Distributed operation"] --> B["Identify invariants and authority"]
    B --> C["Define consistency/freshness contract"]
    C --> D["Analyze specific partition"]
    D --> E{"Linearizability required?"}
    E -->|Yes| F["Leader/quorum/conditional write"]
    F --> G{"Sufficient authority?"}
    G -->|Yes| H["Serve per promised contract"]
    G -->|No| I["WAIT / UNAVAILABLE / PENDING"]
    E -->|No| J["Local operation per policy"]
    J --> K["Version + conflict merge + reconciliation"]
    H --> L["Fault injection and telemetry"]
    I --> L
    K --> L
    L --> M["Verify history, invariants, SLO"]
~~~

Decision checklist:

1. **Which operation?** Get, write, CAS, transaction, or asynchronous intent intake?
2. **What is the invariant?** No double-booking, no overselling, no double-spending?
3. **Where is authority?** Leader, quorum, region owner, or ledger?
4. **What partition is assumed?** Unidirectional, bidirectional, majority/minority, cross-AZ/region?
5. **What consistency level does the operation need?** Strong, causal, bounded staleness, or eventual?
6. **What does the side without quorum do?** Wait, time out, reject, or mark pending?
7. **If local writes are accepted, what are the conflict rules?**
8. **How are timeouts handled to prevent duplicate application?**
9. **How does recovery/reconciliation proceed after healing?**
10. **How are latency, availability, freshness, and invariant SLOs measured?**

## Conclusion

**CAP does not say every database must statically choose two features out of three.** It describes a boundary when **nodes that must coordinate over the same data can lose connectivity**: a system cannot always provide real-time linearizable read/write results while simultaneously guaranteeing that every operation sent to a surviving node completes validly across all network partition histories.

Key principles to remember:

- **C** in CAP relates to linearizability, not C in ACID.
- **A** in CAP is operation liveness at non-failing nodes, distinct from uptime SLA.
- **P** is the reality that networks can partition, not a checkbox you can turn off.
- **When the network is healthy**, a system can be both consistent and available; **during a partition**, operations requiring coordination expose the tradeoff.
- **Leaders/quorums** can preserve consistency by denying write confirmation to sides lacking authority; in return, those sides lose the ability to serve strong operations.
- **Multi-side local writes** can improve availability but introduce divergence, stale reads, and risk dropping intents during merges.
- **Convergence does not automatically protect business invariants**: LWW/CRDTs do not replace every guard for seats, inventory, and payments.
- **Changing the model can reduce coordination** through quotas/escrow, key ownership, PENDING intake, or read models with freshness SLOs.
- **Never apply absolute CP/AP labels to vendors**; evaluate the operation, topology, consistency mode, and ack semantics.
- **Verify with concrete operation histories**, not just pings/health checks or post-heal final states.

The most important question when framing a CAP problem is: **"If replicas cannot exchange information, which requests are still allowed to confirm success, which requests must wait, and which data or business commitments must never be broken?"**
