# The Meaning of Consistency, Availability, and Partition Tolerance in the CAP Theorem

In a distributed NoSQL system, data can reside across multiple machines and be replicated to increase scalability or fault tolerance. A foundational question is: **when the network is partitioned, can a system both allow every side to continue serving requests and guarantee that all read/write operations behave as if against a single copy of the data?**

**The CAP theorem** answers that question within a specific distributed system model. The three letters stand for:

- **C — Consistency:** in the standard, rigorous formulation of CAP, **linearizability** (or *atomic consistency*) of operations on a data object: read/write behavior must be equivalent to a valid sequential order that respects real-time ordering.
- **A — Availability:** every request sent to a **non-failing** node within the considered scope must eventually receive **a valid response**, without hanging or being permanently rejected solely because it cannot contact the other side.
- **P — Partition tolerance:** the model permits **lost, arbitrarily delayed, or disrupted messages between groups of nodes**; the system must be evaluated even when such network partitions occur.

What is commonly summarized as "pick two out of three" is more accurately understood as:

> **If a network partition can occur, a replicated read/write system cannot simultaneously guarantee both linearizability and unconditional availability for all sides of the partition.**

CAP does **not** state that every NoSQL DBMS is permanently fixed in one of three categories, does **not** state there are only two performance priorities, and does **not** use the letter C to refer to ACID business constraints.

This lesson explains each property through **read/write operation histories**, demonstrates the intuition behind why the tradeoff arises, examines CP/AP choices in a concrete example, and applies them to replication, quorums, payments, inventory, shopping carts, and API design.

## 1. Context: One Data Key, Two Replicas

Suppose a system stores a key `stock:SKU-7`, initially set to 10, across two nodes:

~~~text
                      Initial State

       Node A                                 Node B
  stock:SKU-7 = 10                       stock:SKU-7 = 10
          │                                     │
          └────────── network link ─────────────┘
~~~

Everything is simple when A and B exchange messages normally. A client can write to A, and a replication mechanism propagates the change to B.

Now suppose the network splits:

~~~text
       Node A               X X X             Node B
  stock:SKU-7 = 10       Disconnected    stock:SKU-7 = 10
        ▲                                         ▲
        │                                         │
     Client 1                                  Client 2
~~~

Client 1 sends:

~~~text
write(stock:SKU-7, 9)
~~~

Client 2 sends:

~~~text
read(stock:SKU-7)
~~~

If A acknowledges the write as successful but cannot notify B, what should B do?

1. **Return 10 immediately:** allows Client 2 to keep reading, but it may be a stale value.
2. **Wait or reject the read until the latest value is known:** protects freshness of reads, but Client 2 is no longer served unconditionally.
3. **Guess 9:** invalid; B has no way to know whether A wrote 9, 8, or nothing at all.

This is the fundamental conflict of CAP. To understand it completely, we first need to clarify that "consistency," "availability," and "partition" are properties **with formal definitions**, not just three slogans.

## 2. CAP Is About Distributed Systems, Not a Single Table

A distributed system may consist of:

~~~text
                         Client / API
                             │
                   Routing / Coordinator
                      ┌──────┴──────┐
                      ▼             ▼
                    Node A        Node B
                   Replica 1     Replica 2
                      │             │
                      └──────┬──────┘
                             ▼
                      Replication / repair
~~~

Three concepts must be kept separate:

| Concept | Meaning |
| --- | --- |
| **Replication** | Multiple logical copies of the data |
| **Data partitioning/sharding** | Splitting data into key ranges assigned to different nodes |
| **Network partition** | Groups of nodes cannot exchange messages normally |

**Data partitioning** and **network partitioning** are not the same thing. A DBMS can split data into 100 shards and operate normally. CAP is concerned with cases where **connectivity between components that must coordinate fails**, preventing one group from confirming state with another.

### What About a Sharded System Without Replication?

If each key exists on only one node, a client on the side of the network unable to reach that key's owner node **cannot read the key**. Availability is still an issue, yet the conflict of reading stale values across multiple replicas is clearest in a model where **multiple replicas serve the same logical data**.

CAP applies to service guarantees in an environment where messages can be lost; it does not require every system to use the same replication layout.

## 3. Reading CAP Through an Operation History

A **history** records the invocation and response events observed by clients:

~~~text
inv_A(write(x,1))
ret_A(OK)
inv_B(read(x))
ret_B(0)
~~~

Assume `x` starts at 0 and there are no other writes. The critical point is:

~~~text
A's write returned OK
             before
B's read began
~~~

We call this the **real-time order** between two non-overlapping operations.

### Two Histories with a Stale Read Result but Different Meanings

**History H1 — read overlapping with write:**

~~~text
Time ───────────────────────────────────────────>

A: [──────── write x=1 ───────────] OK
B:       [──── read x ────] 0
~~~

If B reads while A is still writing, we can place the linearization point of the read **before** the write. Reading 0 **can** be linearizable.

**History H2 — read after the write has completed:**

~~~text
Time ───────────────────────────────────────────>

A: [── write x=1 ──] OK
B:                         [── read x ──] 0
~~~

You cannot order B before A while still respecting real-time order. For a register with only those operations, H2 **violates linearizability**.

This matters because CAP is not simply asking "do all nodes hold the exact same bytes in the same millisecond?" It is about **what histories clients are permitted to observe when operations complete and overlap**.

## 4. C in CAP: Consistency Means Linearizability

In the classic CAP formulation, **Consistency (C)** is usually formalized as **atomic consistency**, equivalent to **linearizability of operations on the object in question**.

A history is linearizable if each operation can be thought of as taking effect **atomically at a single point** between its invocation and response, such that:

1. Results match the **sequential specification** of the object.
2. If operation P completes before Q starts, P must precede Q in that order.
3. Overlapping operations may be ordered in any valid sequence permitted by the results.

### Specification of a Simple Register

~~~text
register x, initial value = 0

write(x, v):
  current value becomes v
  return OK

read(x):
  return current value
~~~

Valid sequential history:

~~~text
write(x,1) → OK
read(x)    → 1
write(x,2) → OK
read(x)    → 2
~~~

In a linearizable model, once `write(x,1)` completes and no subsequent write reverts x, a `read(x)` starting afterward **must not return 0**.

### C Does Not Mean "Every Node Is Always Identical in RAM"

A system may have lagging replicas **internally** and still serve linearizable reads by:

- Routing reads to the leader or authoritative source.
- Coordinating via quorum/version confirmation protocols.
- Waiting for a replica to catch up before returning the value.
- Rejecting or failing to complete requests when state cannot be confirmed.

Consistency is a constraint on **observable behavior**, not a requirement that every physical copy synchronize within the same CPU cycle.

### Single-Key Linearizability Does Not Create Multi-Key Transactions

Suppose you transfer 100 currency units:

~~~text
write(wallet:A, oldA - 100)
write(wallet:B, oldB + 100)
~~~

Both individual writes may be linearizable, yet a reader in between can still see A debited while B is not yet credited. If the business requires an **atomic transfer**, you need transactions or an appropriate ledger/protocol design.

**The boundary of C must be stated explicitly:** one key, one document, one object, one transaction, or an aggregated API?

## 5. C in CAP Differs from C in ACID

This is the most common confusion:

| Term | Question to Answer |
| --- | --- |
| **CAP Consistency** | Which read/write orders can clients observe? Is it linearizable? |
| **ACID Consistency** | Do committed transactions preserve defined constraints/invariants? |
| **Transaction isolation** | To what degree do concurrent transactions see and affect one another? |
| **Replica convergence** | To what state do replicas converge, and when? |

Inventory example:

~~~text
available = -3
~~~

If a writer writes `-3` using a linearizable operation, the system may **satisfy CAP C for the key** while breaking the **business invariant** `available >= 0`. Linearizability does not inherently know that stock cannot be negative.

Conversely, the authoritative source may always preserve the inventory invariant while a read replica returns stale state after a write ACK. In that case, **the invariant at the source** holds, yet **the replica read path** is not linearizable.

**Do not write "ACID means CP" or "eventual consistency means no ACID C."** That conflates two concepts from different layers.

## 6. A in CAP: Availability Is a Progress Guarantee

**Availability (A)** in CAP is neither "99.99% uptime" nor "p95 under 100 ms."

At the theoretical level, availability requires that **every request received by a non-failing node must eventually receive a valid response** for the operation, even when the network partitions under the model being considered.

Meaning of the terms:

- **Every request:** not only easy requests or those hitting the side with more replicas.
- **Non-failing node:** a crashed machine is not required to answer; a network partition does not turn a running node into a crashed one.
- **Eventually:** a liveness property; the core CAP formulation imposes no millisecond deadline.
- **Valid response:** satisfies the operation's semantics in the model, not just returning any arbitrary message.

### Why Returning HTTP 503 Does Not Prove CAP Availability

Suppose:

~~~text
GET /stock/SKU-7
  → HTTP 503 Service Unavailable
~~~

A clear error response is **operationally useful**: the caller does not hang forever and can retry. However, it is not equivalent to **returning a valid read value** from a register in the CAP formulation.

If returning `503` counted as "available," a system could reject every request in every partition and still claim A—rendering the theorem meaningless.

**Modeling note:** if an application defines a domain error as a valid business outcome (such as "insufficient stock"), distinguish genuine business errors from the system **failing to serve due to lack of network coordination**. CAP evaluates operations against the chosen service specification, not arbitrary HTTP status codes.

### Availability Is Not the Same as Partial Cluster Uptime

A service might process most traffic on the majority side during a partition while the minority side cannot read/write certain keys. Under CAP's strong definition of A, the service **does not guarantee availability for every request to every non-failing node** in that scenario, even though practical user uptime remains high.

## 7. Distinguishing CAP Availability from Operational SLOs

In practice, teams talk about:

~~~text
Availability SLO: 99.95% successful requests over 30 days
Latency SLO:      p95 < 150 ms
Error budget:     allowed error margin over the measurement window
~~~

These are **measurable operational targets**. CAP A is an **algorithmic property within a fault model**.

| Question | CAP availability | SLO/uptime |
| --- | --- | --- |
| Requires every request to a live node to return a valid result? | By theorem definition: yes | Usually a percentage over a window |
| Enforces a 100 ms limit? | Not specified | May have a separate latency SLO |
| Is returning 503 when minority is disconnected enough for A? | No, if the operation must return valid data | May count as an error against SLI, depending on definition |
| Can a system achieve 99.95% uptime without satisfying CAP A? | Yes | Yes |
| Can an algorithm satisfy CAP A yet respond very slowly? | In terms of liveness, yes | May violate latency SLO |

Avoid saying "a CP system only gets 50% uptime" or "an AP system always has 100% uptime." **CAP provides no operational percentage** and does not guarantee software or hardware never fails.

## 8. P in CAP: What Is Partition Tolerance?

A **network partition** occurs when functioning components **cannot reliably exchange messages with one another**.

~~~text
            Before Fault                   During Fault

    Node A <-------> Node B         Node A  X  Node B
               OK                          No communication
~~~

Reality is messier:

- One direction works while the reverse direction fails.
- Some messages drop while others are severely delayed.
- Nodes within the same region communicate, while cross-region links fail.
- DNS, routing, firewalls, or switches drop specific paths.
- A node is alive, but congestion or a GC pause makes peers believe it is unresponsive.

**Partition tolerance (P)** in modern CAP usage generally means **you cannot assume the network is always well-connected**: these partitioning faults are part of the model you must handle.

### P Is Not a Feature You Can Turn Off to Avoid Failures

In a multi-node environment, a design can try to lower the probability of network partitions, but **you cannot eliminate communication loss by setting a "P=false" flag**.

If a system only upholds strong guarantees and availability **when the network is unpartitioned**, that is an operating environment assumption—not a defeat of the CAP theorem.

### Partition Tolerance Differs from Data Sharding

~~~text
Data partition:
  keys A–M on shard 1, keys N–Z on shard 2
  → storage layout choice

Network partition:
  shard 1 cannot contact shard 2
  → communication failure
~~~

Having multiple shards does not mean you have a network partition. Experiencing a network partition does not mean records are automatically re-sharded along the original shard boundaries.

## 9. P Means "Keeps Working"—Working How?

Be careful with phrasing. A system that *tolerates partitions* can:

1. **Preserve consistency:** only one qualified side serves strong operations; other sides wait or reject.
2. **Preserve availability:** multiple sides keep returning responses, potentially diverging temporarily and resolving conflicts later.
3. **Choose per operation:** catalog reads use an eventual path, while quota updates require coordination.

All three are strategies for **handling partitions**. P does **not** mean "every side always reads and writes successfully"—that is the A guarantee that a CP design may have to sacrifice.

A better phrasing is:

> **P is the fault condition that must be accounted for; when it occurs, the system must choose which guarantee takes precedence for each operation.**

In many production systems, the outcome also depends on read/write concern, client routing, quorum, leader election, key type, and business rules.

## 10. A More Precise Statement of the CAP Theorem

At the intuitive level of the Gilbert–Lynch result, consider a distributed read/write data service in a network model where **messages can be lost arbitrarily**:

> No algorithm can simultaneously guarantee both **linearizability** and **availability** for all operations across all possible execution histories in that model.

We can write:

~~~text
Condition:
  Network partitions can occur

Two goals:
  C = linearizable reads/writes
  A = every request at non-failing node eventually completes validly

Conclusion:
  Cannot guarantee both C and A for all histories
  under all allowed network partitions.
~~~

### What Does the Theorem NOT Say?

It does **not** say:

- Every application inevitably loses data during network faults.
- A distributed system can pick literally two features, no more and no less.
- Under normal operation you must trade consistency for availability on every operation.
- An AP system cannot support CAS or transactions in any scope.
- A CP system never responds to any request during a partition.
- A "CA" system is immune to network failures.
- P can be turned off in practice to get both C and A unconditionally.

The theorem is a **worst-case guarantee boundary** of a communication model, not a rigid marketing matrix for products.

## 11. Impossibility Argument via Two Indistinguishable Scenarios

Here is an intuitive way to see why CAP holds without complex consensus math.

Suppose:

~~~text
Key x initially = 0
Replica A: x=0
Replica B: x=0

The network between A and B is completely split.
Both nodes remain running and receive requests from their own clients.
~~~

### Scenario S0 — No Write at A

~~~text
Network partition: A  X  B

Client B:
  read(x) → ?
~~~

If availability is required, B **must eventually return a valid result**. Since no write occurred, a valid register must return `0`.

### Scenario S1 — A Wrote, B Cannot Know

~~~text
Network partition: A  X  B

Client A:
  write(x,1) → OK

After A's write completes:

Client B:
  read(x) → ?
~~~

If availability is required at A, A must complete the write even without reaching B. Because the network is split, **B receives no message distinguishing S1 from S0**.

From B's perspective before answering:

~~~text
S0: local x=0; zero messages received from A
S1: local x=0; zero messages received from A
~~~

B has the exact same local information state in both scenarios. Any algorithm forced to return a valid result in S0 must be able to return 0. Yet in S1, because A's write finished before B's read began, **linearizability requires B's read to return 1**.

If B returns 0 in S1, it violates C. If B waits until it learns what A wrote, in a persistent partition B could wait forever, violating A. If B tries to guess 1, it is wrong in S0; no guessing strategy can be right for all possible written values.

**The conflict stems from missing information**, not merely network speed or CPU performance.

### Conclusion of the Argument

Under the same partition fault:

- To let A keep accepting writes and B keep serving reads without coordination: **you must allow some non-linearizable histories**.
- To preserve system-wide linearizability: **at least some operations must wait or reject when coordination is impossible**.

That is the CAP tradeoff.

## 12. CP: Prioritizing Consistency When a Partition Occurs

The term **CP** typically describes a design that prioritizes **linearizable behavior** and accepts reduced availability for certain requests while the network is partitioned.

~~~text
                       Network partition

       Majority group                        Minority group
     Replica A + Replica C             X          Replica B
             │                                     │
   Valid quorum / leader                       No quorum
             │                                     │
        Can serve                             Wait or report
        appropriate                          unable to serve
        operations                           strong operations
~~~

A CP system typically uses **quorums, leader election, consensus, or other coordination** so only groups with sufficient information and authority commit changes requiring strong consistency.

### What Is Protected

If a client receives a write success under the protocol and a subsequent read is also accepted within the strong-guarantee path, the read result must conform to a linearizable history of operations.

### What Must Be Sacrificed

A request hitting a side unable to confirm authoritative state:

- May have to wait.
- May time out.
- May be explicitly rejected.
- May be rerouted to the authorized group, **if network paths allow**.

Not every client can continue performing every operation in every partition. This **does not mean the entire cluster stops completely**.

### Business Example

A service claiming a unique `username`, or issuing seat A12 to at most one owner, may choose:

~~~text
If authoritative owner/commit cannot be determined:
  do not grant new ownership
  return unconfirmed status / ask to retry
~~~

Refusing new grants during a partition can be far better than issuing the same seat to two people and resolving disputes afterward.

## 13. AP: Prioritizing Availability When a Partition Occurs

**AP** typically refers to a system that continues serving requests across partitioned sides, accepting a **weaker model than linearizability**, then synchronizing/merging once the network recovers.

~~~text
                      Network partition

     Node A                                   Node B
   cart = [P1]              X               cart = [P1]
      │                                           │
Client A adds P2                             Client B adds P3
      │                                           │
      ▼                                           ▼
cart = [P1,P2]                              cart = [P1,P3]
      │                                           │
      └───────────── when network heals ──────────┘
                           │
                           ▼
                 Merge by data semantics
                 can produce [P1,P2,P3]
~~~

If both sides serve operations on the same shopping cart while disconnected, states can temporarily diverge. In a shopping cart context, **merging edits** may be preferable to blocking users from adding items.

### AP Does Not Mean "Anything Goes on Reads"

Even when allowing stale reads or multi-replica writes, the system still needs a specification:

- Can `add(item)` duplicate on retry?
- If one side removes P1 while the other adds P1, what is the merged result?
- If both sides update quantity, do you add, overwrite, or pick one version?
- Are conflicts resolved via LWW, version vectors, application merge, or CRDTs?
- After reconnecting, does the system make progress toward convergence?

**Availability does not automatically bring eventual consistency or correct conflict resolution.** A usable AP system requires designing those rules explicitly.

### Some Data Does Not Suit Free Merging

- Balance deductions with a non-negative constraint.
- Unique seat allocation.
- Inventory holds that cannot exceed stock.
- One-time payment capture.

If both sides allocate from the same limited pool, **discovering the quota breach during merge** may be far too late to undo external consequences.

## 14. CP and AP in a Scenario Matrix

Suppose a key `x` was written on side A during a partition:

| Question | CP Approach | AP Approach |
| --- | --- | --- |
| Side B cannot reach A | May reject/wait on operations needing strong guarantees | May serve local reads/writes under a weaker model |
| B reads right after A's write ACK | Does not return a value violating linearizability on strong read paths | May return a stale copy if the model allows |
| B writes the same key | May be blocked if B lacks authority/quorum | May be accepted and create a conflict |
| When network heals | Syncs from the group that held commit authority | Needs to reconcile versions/conflicts |
| Primary risk | Some users cannot complete operations | Stale reads, conflicting updates, cross-replica invariants |
| Typical data candidates | Quotas, unique claims, ownership | Feeds, likes/unlikes, carts, mergeable data |

**This table illustrates conceptual choices.** Real products often provide both strong and eventual paths for different operations.

## 15. Why "Pick Two Out of Three" Misleads

The popular slogan:

~~~text
CAP = choose any two of C, A, P
~~~

helps recall the three names, but easily leads to three wrong conclusions.

### Fallacy 1 — You Can Simply Choose CA and Drop P

In a multi-node system, **networks can still split**. A system promising both C and A **assuming no network partitions** can be a reasonable design within narrow bounds, yet it **does not solve partition failures**.

If a "CA" design keeps running during a partition:

- Either it relaxes C on some read/write paths.
- Or it rejects/waits on some requests, relaxing A.

There is no "disable P" switch that makes networks stop failing.

### Fallacy 2 — An AP System Never Has C

A system prioritizing availability during certain partitions can still offer:

- Single-node atomic updates.
- Compare-and-set within a coordinated scope.
- Strong reads when unpartitioned.
- Local transactions.

CAP addresses **worst-case simultaneous guarantees across all operations/sides**; it does not forbid individual operations from having stronger guarantees under specific conditions.

### Fallacy 3 — A CP System Has Zero Availability

A CP design can still serve **the majority of requests** from the majority group. It fails CAP's unconditional availability when the minority is isolated, which does not mean all users lose access to the service.

**A clearer statement:** when a network partition occurs and both properties cannot be upheld simultaneously, the system chooses **whether to preserve linearizability or to keep returning valid responses on all sides** for the affected operations.

## 16. Without Partitions, CAP Does Not Decide Every Tradeoff

Even when the network is healthy, a system must still choose:

- Read from leader or follower?
- Wait for quorum or serve from cache?
- Replicate synchronously before ACK or asynchronously after?
- Accept 20 ms more latency to reduce staleness?
- Build indexes/read models asynchronously to reduce write load?

The CAP theorem primarily addresses **limits during partitions**. It does not fully describe all latency, consistency, and replication decisions **during normal operation**.

### PACELC Expands the Perspective

A common architectural heuristic is **PACELC**:

~~~text
If Partition (P):
  trade off Availability (A) vs Consistency (C)
Else (E):
  trade off Latency (L) vs Consistency (C)
~~~

The idea: even without a network partition, waiting for multiple replicas to ensure fresher data can cost more latency than reading from a replica close to the client.

PACELC is useful for framing questions, though **it does not mean every system fits permanently into a single fixed box**. Latency also depends on topology, caching, hardware, load, and implementation details.

## 17. A Three-Replica Example: Quorum and Majority Group

Suppose there are three nodes:

~~~text
N = 3 replicas

          A -------- B
           \        /
            \      /
               C
~~~

The system uses a protocol requiring a **2/3 quorum** to confirm a strong change.

When C is isolated:

~~~text
        A <------> B        X        C
        2/3 group                   1/3 group
        has quorum                 no quorum
~~~

In a sound design:

- A/B can keep committing changes permitted by the protocol.
- C must not unilaterally commit a value conflicting with the majority if the system maintains a shared linearizable history.
- Clients reaching only C may have to wait or receive an unavailable error.

### Why Does Majority Help Prevent Two Groups from Committing?

With 3 replicas, any two sets of 2 replicas **always intersect in at least one node**. Two completely disjoint quorums cannot exist simultaneously within the same three-node membership.

However, **set intersection alone does not prove linearizability**. The protocol must also manage:

- Leaders/terms/epochs and write authority.
- Ordering of concurrent writes.
- Committed logs/versions.
- Whether the read path actually verifies committed state.
- Membership changes and crash recovery.

Do not conclude "N=3, W=2, R=2 so it is automatically CP" from arithmetic alone.

## 18. Understanding R + W > N Properly

In replicated key-value systems, people often cite:

\[
R+W>N
\]

where:

- `N`: number of replicas for a key under the active configuration.
- `W`: number of replicas required to ACK a write.
- `R`: number of replicas queried/responding during a read.

Example `N=3, W=2, R=2`:

~~~text
Write x=1 is acknowledged by A and B.

Replica A = 1
Replica B = 1
Replica C = 0

A read from B,C sees:
  B → 1
  C → 0
~~~

The read and write sets overlap at B. If the protocol picks the right version, it **can** return the newer value.

### Why Is This Not Yet a Proof of CAP C?

You must not overlook:

1. Concurrent writes may race and reach replicas in different orders.
2. Version selection may rely on timestamps affected by clock skew.
3. Temporary replicas / sloppy quorums can alter the overlap set.
4. A partially successful write may leave a version visible to reads.
5. Reconfiguration / membership changes can change the assumed N.
6. A read must know which version is **committed**, not merely the newest bytes on one node.

To guarantee linearizability, you need **a protocol proven correct under the fault model**, not just quorum addition.

## 19. Split-Brain and the Risk of Two Leaders

Suppose a cluster previously had leader A:

~~~text
        Leader A
          │
       Follower B
          │
       Follower C
~~~

After a network split:

~~~text
Group 1: A  X  Group 2: B,C
~~~

If A still believes it is the leader while B/C elect a new leader, **split-brain** can happen if both sides are allowed to commit conflicting updates without proper fencing or quorums.

### Fencing Tokens / Terms / Epochs

One defense is assigning each leadership term an **increasing generation**:

~~~text
Leader A: term=7
Leader B: term=8
~~~

Operations from older terms must be rejected by the authoritative source/resource once a newer term holds authority, as defined by the protocol.

**Important:** keeping an `isLeader=true` variable in A's RAM is not enough. When A loses connectivity, it may not realize its authority has expired. You need coordination/fencing mechanisms ensuring an old leader cannot cause invalid side effects.

### Do Leases Solve Everything?

Time-based leases can help, but you must account for:

- Clock drift and monotonic time.
- Long process pauses.
- Lease duration and wait windows.
- Whether resources outside the DB validate fencing tokens.

Never assume "a 5-second lease timeout" is absolute proof of safety in arbitrary asynchronous environments.

## 20. Per-Side Availability vs. System-Wide Availability

During a partition, a CP cluster might exhibit:

~~~text
Majority: 98% of user requests → continue working
Minority: 2% of requests       → rejected/waiting
~~~

Those percentages are **hypothetical examples**. The service can still achieve a high practical uptime SLO because most clients route to the majority. Yet if CAP A demands **every request to a non-failing node completes validly regardless of partition**, this design does not meet that bar.

Conversely, an AP cluster may accept writes on both sides, creating downstream compensation work and altering some user outcomes when states merge.

**Real-world tradeoffs** go beyond "was a response returned?" and include:

- Share of customers impacted by the partition.
- Failover/rerouting capability.
- Time to detect the fault.
- Data staleness bounds.
- Business impact of conflicting updates.
- Cost of post-recovery reconciliation.

CAP does not replace SRE engineering or failure UX design; it defines a **boundary that routine optimization cannot cross**.

## 21. CP Can Reject Writes Yet Still Serve Some Reads

Not every operation on a node must make the same choice.

For example, a node on the minority side:

~~~text
GET /catalog                 → may return stale cached data
GET /inventory/authoritative → cannot serve strong read
POST /reserve-stock          → rejected without quorum commit
GET /help-page               → still serves static content
~~~

This can be a **sound product design**, though you should not advertise the entire API as linearizable:

- `GET /catalog` is defined under an eventual/stale contract.
- `POST /reserve-stock` requires a strong commit path.
- `GET /inventory/authoritative` can error if quorum is missing.

**CAP is a tradeoff per operation guarantee**, not a rule forcing the whole application to "shut down all endpoints" during a partition.

### The Final Guarantee Lives at the User-Facing API

If the primary database enforces strong consistency, yet the API returns stale data from a cache after confirming a reservation, then **the API** may violate the read-your-writes or linearizability users expect.

You must trace the full path:

~~~text
Client → API → Cache → Read model → Database → Replica
~~~

Do not stick a CP/AP label solely on the database component at the end of the chain.

## 22. AP Does Not Mean Eventual Consistency Is Automatically Correct

A system allowing both sides to write the same key can end up with:

~~~text
Side A: quantity = 2
Side B: quantity = 4
~~~

Upon reconnection, you need a **conflict resolution rule**:

- LWW by timestamp/sequence.
- Multi-value registers surfacing conflicts to the application.
- Merging by operation semantics.
- An appropriate CRDT for convergence.
- A compensation workflow driven by business rules.

### Example Where LWW Drops Intent

Initially counter is 10:

~~~text
Partition A: increment +1 → writes value 11
Partition B: increment +1 → writes value 11
~~~

An LWW merge keeps 11, yet **two independent increments** should produce 12 if the business requires preserving both effects.

Thus AP systems may need to store **operations** instead of only **computed values**, or use an appropriate mergeable structure.

### CRDTs Are Not Free and Do Not Automatically Protect Every Invariant

A CRDT counter can converge independent increments, yet the condition:

~~~text
available >= 0
~~~

when multiple sides decrement a limit can still be violated if each side **is unaware of decrements on the other side**.

You need pre-allocated quota via escrow/budgets, coordination at decision time, or adjusted business rules. Never treat "use a CRDT" as a universal answer for inventory allocation or payments.

## 23. The Inventory Story: Why Making All Data AP Is Dangerous

Only 1 item remains in stock:

~~~text
Global stock = 1

Partition occurs:

Node A sees stock=1       X       Node B sees stock=1
Client A buys 1                   Client B buys 1
Node A accepts                    Node B accepts
~~~

After the network reconnects, the system discovers **2 items were sold when only 1 existed**.

If the business cannot tolerate overselling, at least one side must:

- Refuse allocation decisions when unable to coordinate, **or**
- Spend only from a quota **exclusively pre-allocated** to each side, **or**
- Use another protocol guaranteeing two sides never consume the same ownership right.

### Escrow / Pre-Allocation

For example, before a partition:

~~~text
Total stock = 10

Node A granted right to sell at most 4
Node B granted right to sell at most 6
~~~

When partitioned, A and B can sell within **disjoint local quotas** without exceeding the total of 10. However:

- Transferring quota from A to B requires coordination.
- If A exhausts its quota while B still has some, A may have to reject orders even though global stock remains.
- Quota allocation and reclamation protocols must protect the invariant.

This **shifts the strong constraint to the rights-allocation phase** rather than refuting CAP: when moving quota between partitioned sides, the tradeoff reappears.

## 24. Shopping Carts and Wishlists: Why Some Data Can Be AP

A user adds items to their cart from two devices:

~~~text
Device A: add(P2)
Device B: add(P3)
~~~

If the user experience tolerates later convergence, an AP design can store operations and merge them.

Still, you must clearly define:

1. **Add vs. Set:** adding P2 is not overwriting the entire cart with a new list.
2. **Remove semantics:** removing P2 before vs. after adding P2—which wins?
3. **Quantities:** if both sides increment quantity, do both increments add up?
4. **Idempotency:** will retried messages count twice?
5. **User session:** right after adding, does the device expect read-your-writes?
6. **Checkout:** must verify real prices and stock at the authoritative source in the final step.

Therefore, sensible AP choices typically pair **business-aware merge models** with a **strong validation gate** at final commit.

## 25. One Workflow Can Use Multiple Models Simultaneously

Order placement example:

~~~text
1. Product search
   → Eventual search index, may be slightly stale

2. Add to cart
   → Mergeable/idempotent operations

3. View displayed stock
   → Estimate, may be stale and clearly labeled

4. Place order
   → Conditional reservation at authoritative source

5. Capture payment
   → Payment idempotency and side-effect-safe workflow

6. View sales report
   → Read model/aggregation with acceptable lag
~~~

If step 4 cannot reach quorum during a partition, the app can keep the cart intact and report "unable to confirm order right now" rather than claiming a successful sale.

### Classifying by Cost of Being Wrong

| Feature | Consequence of Stale Data | Common Priority |
| --- | --- | --- |
| Product listing | Images/descriptions update slightly late | Fast reads, bounded staleness acceptable |
| Like counts | Briefly off by a small margin | Eventual, semantically convergent |
| Multi-device cart | Item briefly missing | Session guarantees + merge |
| Unique seat hold | Two people receive confirmation | Coordination / conditional strong decision |
| Voucher quota claim | Exceeds allowed cap | Atomic quota allocation |
| Payment | Double charge or unrecorded capture | Transactions/idempotency, reconciliation |
| Dashboard | Non-real-time numbers | Read model + watermark / as-of time |

These are **design suggestions**, not rules forcing every app to pick the same options. The final contract comes from your invariants and promised user experience.

## 26. During a Partition, What Does a Client Timeout Mean?

Suppose:

~~~text
Client → write x=1 to node A
          |
          v
Node A commits successfully
          |
          X ACK lost on the network

Client receives timeout
~~~

The client cannot conclude on its own:

- "the write definitely failed," or
- "the write definitely committed."

This is an **unknown outcome**. It occurs even in strongly consistent systems.

### Bad Retries Can Cause Duplicate Effects

~~~text
POST /charge paymentId=P1
  → timeout after commit

Client retries with paymentId=P2
  → risk of charging twice
~~~

CAP does not solve idempotency. You need:

- **Stable request IDs** for the same intent.
- Uniqueness/conditional claims or appropriate transactions.
- An API to query committed status.
- Bounded retries distinguishing transient errors from business failures.

When a CP side cannot confirm an outcome, returning an "unknown/unconfirmed" error can be safer than assuming success or failure.

## 27. CAP Differs from Durability and Replication Safety

A system can be linearizable yet lose data if its sole storage machine suffers physical failure with no backup; a system with multiple durable replicas can still serve stale reads.

Distinguish:

| Property | What Does It Protect? |
| --- | --- |
| Linearizability | Observable read/write ordering |
| CAP Availability | Requests to live nodes eventually receive valid results |
| Partition tolerance | Model still accounts for split networks |
| Durability | Committed writes survive faults within committed scope |
| Replication | Copies exist for recovery/serving |
| Backup | Recovery from accidental deletion, corruption, or major disasters |
| Idempotency | Re-sending the same intent produces no extra side effects |

Never state "AP means low durability" or "CP never loses data" as a blanket rule. Examine write acknowledgments, disk persistence, replication topology, quorums, backups, and recovery.

### Stale Reads Do Not Equal Lost Writes

A follower temporarily returning `x=0` while the leader already committed `x=1` may be a **freshness/linearizability issue on the read path**, not necessarily a lost write of `x=1`.

Conversely, a leader acknowledging a write that was not durably persisted can lose data upon crashing—that is a **durability** issue, not the definition of C/A/P.

## 28. CAP and Transaction Consistency

A single service might have:

~~~text
Single-key read/write: linearizable
Multi-key transaction: snapshot isolation
Search index: eventual
Cache: TTL-based
~~~

There is no contradiction here. Those paths have **separate objects, scopes, and histories**.

### Serializable Does Not Mean Linearizable

- **Serializable transactions:** transactions are equivalent to some valid serial order.
- **Linearizable operations:** additionally enforce real-time order between non-overlapping operations.
- **Strict serializability:** combines serializability with real-time ordering at the transaction level.

If a service requires multi-record transfers with guaranteed real-time ordering, you must specify the corresponding transaction model. **You cannot simply write "CAP: C=true"** and assume full isolation/atomicity/durability for the entire workflow.

### Read-Your-Writes Is Not Automatic Either

An eventual system may support a **session token** so a client always sees its own writes or newer afterward. That is an added session guarantee; it does not automatically make all clients and read routes linearizable.

## 29. NoSQL Product Examples: Do Not Apply Rigid Labels

Systems offer differing mechanisms:

### MongoDB Replica Set

Allows configuring read preference, read concern, write concern, and transaction options per need. Under one setup, clients read from primary; under another, clients read from secondaries and observe replication lag.

**Never say "MongoDB is always CP" or "always AP" for every query** without stating:

- Read route.
- Write acknowledgment.
- Replica set membership and failover.
- Read concern, sessions, and transaction scope.

### Apache Cassandra

Operations specify per-replica consistency levels and conditional updates/LWT within supported scope. Different acknowledgment levels trade off serving capability when replicas are unreachable against write visibility.

`ONE`, `QUORUM`, or `ALL` are not direct CAP labels. Examine the consistency level definitions, conflict handling, replication factor, topology, and operation types.

### Amazon DynamoDB

Distinguish strong vs. eventual reads on supported APIs, base table reads vs. global secondary indexes, and cross-region replication semantics. A transaction or conditional write on the base table **does not automatically make an asynchronously synced GSI strongly consistent**.

### Redis and Replicas

A Redis primary processes many operations sequentially on a single instance, while read replicas can lag; failover, persistence, `WAIT`, and cluster mode carry their own guarantees. Never infer cross-failover consistency solely from `GET`/`SET` speed.

### Dedicated Consensus Systems

A key/value service using consensus for strongly ordered operations may reject requests in a partition lacking quorum. That is a classic CP choice for those operations.

**Rule:** evaluate **operation + consistency options + topology + fault model**, rather than classifying strictly by DBMS brand name.

## 30. Java Simulation of CP and AP Choices During a Split

The following Java code is solely to illustrate **observable behavior**. It does not implement consensus, is not a real database, has no network sockets, and proves nothing about any production product.

We create two replicas of a simple register. After a partition, Node A writes 1 and B has not received the change.

### 30.1. Demonstration Code

Create `CapChoiceDemo.java`:

~~~java
public final class CapChoiceDemo {

    static final class Replica {
        final String name;
        private int localValue;

        Replica(String name, int initialValue) {
            this.name = name;
            this.localValue = initialValue;
        }

        void localWrite(int newValue) {
            localValue = newValue;
        }

        int localRead() {
            return localValue;
        }

        void copyFrom(Replica source) {
            localValue = source.localValue;
        }
    }

    public static void main(String[] args) {
        Replica nodeA = new Replica("A", 0);
        Replica nodeB = new Replica("B", 0);

        boolean networkPartitioned = true;

        // Simulate prioritizing availability at A:
        // A accepts write x=1 even without contacting B.
        nodeA.localWrite(1);
        System.out.println("A write(x=1) -> OK");

        // A read at B after ACK still returns the old local value.
        int eventualRead = nodeB.localRead();
        System.out.println(
                "AP-style B read(x) -> " + eventualRead);

        // Simulate prioritizing consistency:
        // If unable to prove the latest state,
        // B must not return its local value as a strong read.
        if (networkPartitioned) {
            System.out.println(
                    "CP-style B strongRead(x) -> UNAVAILABLE");
        } else {
            System.out.println(
                    "CP-style B strongRead(x) -> "
                    + nodeB.localRead());
        }

        // Network heals; simulate B catching up.
        networkPartitioned = false;
        nodeB.copyFrom(nodeA);

        System.out.println(
                "After replication B read(x) -> "
                + nodeB.localRead());
    }
}
~~~

Compile and run:

~~~bash
javac CapChoiceDemo.java
java CapChoiceDemo
~~~

Illustrative output:

~~~text
A write(x=1) -> OK
AP-style B read(x) -> 0
CP-style B strongRead(x) -> UNAVAILABLE
After replication B read(x) -> 1
~~~

### 30.2. What the Example Shows

- If A ACKed the write and B reads `0` **afterward**, the read path returning 0 is not linearizable in this simple history.
- If B lacks the update, the **strong read** path must wait or reject, losing availability for that request.
- Once replication finishes, B reads 1; this is a form of convergence.

### 30.3. What the Example Does NOT Prove

The code simply **hardcodes simulated behaviors**; it implements neither split-brain prevention nor valid leader election. In a real CP service, A might **not be permitted to accept the write** if A itself lacks quorum. This simulation intentionally assumes A had commit authority to highlight the read constraint on B's side.

Do not use this code for benchmarking, testing asynchronous networks, or drawing conclusions about a specific DBMS.

## 31. Two-Partition Simulation and Consistency Decisions

Consider a five-node cluster:

~~~text
N = 5

           Network partition

Group A (3 nodes)             Group B (2 nodes)
 A1, A2, A3          X          B1, B2
~~~

A protocol needing a `3/5` majority can continue making decisions from Group A, provided other necessary conditions hold; Group B lacks a majority.

Now consider:

~~~text
Client X in Group A: reserve(ticket=T42)
Client Y in Group B: reserve(ticket=T42)
~~~

If both confirm success across two disconnected groups, the system allows **double booking**. A design preserving single ownership will not let both groups commit freely.

### Is "B Not Serving" a Failure or Correct Design?

For a unique ticket request:

~~~text
B returns "unable to confirm, please retry"
~~~

can be **safety-correct behavior**, even though it represents reduced availability under the CAP definition.

For reading a help guide:

~~~text
B returns cached content
~~~

can be a reasonable experience because that operation does not need a strong read on the same ticket resource.

Two features can **make different commitments** during the same outage.

## 32. Counterexample: "In Stock" on a Replica Is Not Permission to Sell

Suppose:

~~~text
T0: available = 1 on both replicas
T1: A reserves the last item, returns OK to Client A
T2: B has not received the update, reads available = 1
T3: Client B's UI displays "1 item left"
~~~

This may be **acceptable** if the listing screen only uses eventual reads.

However:

~~~text
T4: Client B clicks "Place Order"
T5: API immediately confirms success based on B's stale read
~~~

If the source of truth is already out of stock, this is an **invariant protection failure**.

### Better Design

~~~text
GET /products/SKU-7
  → may return estimatedAvailable=1 from cache

POST /reservations
  → conditional atomic reservation at the authoritative source
  → succeeds only if quota/stock genuinely remains
~~~

The decision gate requires a **conditional write or transaction with appropriate guarantees**. Displaying stale data in the UI is not necessarily a bug if freshness expectations are clear and it is never used as final allocation authority.

## 33. An Application Cannot "Pick AP" and Ignore Convergence Fallout

Example of both sides editing a profile:

~~~text
Initial:
  city = "Da Nang"

Partition:
  A writes city = "Ha Noi"
  B writes city = "Hue"
~~~

Once the network recovers, what is the result?

Possibilities:

1. Pick a version by timestamp.
2. Pick a version/epoch by system order.
3. Store both values for the user to resolve.
4. Apply a business rule such as "last user-confirmed edit" using trusted metadata.

**No automatic solution is right for all data.** A rule that works for `city` can fail for group membership lists, access permissions, or counters.

### Reconciliation Requires Testing

When designing AP behavior, test:

- Concurrent updates to the same key on both sides.
- Retrying an operation multiple times.
- Out-of-order message arrival.
- A long-offline node rejoining.
- Tombstones/deletes vs. older updates.
- Conflicts across different schema versions.
- Replicas missing parts of history.

Testing only single-side writes makes a system look "stable" while missing the hardest part of choosing availability.

## 34. Availability of Reads and Writes Can Differ

A service may sometimes have:

~~~text
Read availability:  higher
Write availability: lower
~~~

because stale reads are allowed from cache while writes require quorum. Another system might accept local writes while requiring reads to reflect a minimum version via a session token.

So when describing CAP:

- Do not simply say "service is available."
- Specify **which read operation**, **which write operation**, **under which network fault**.
- Are stale reads returned?
- Are writes accepted that will require later reconciliation?
- What happens to requests reaching the minority?

### Operation Classification Template

| Operation | Tolerates Stale Data? | Accepts Isolated Writes? | Risk on Conflict |
| --- | --- | --- | --- |
| Read news | Yes | Not applicable | Low |
| Edit description | Product-dependent | Possible, with merge | Content loss if LWW misfires |
| Like/unlike | Possibly | Possible, if data type/semantics fit | Miscounting / duplicates |
| Hold inventory | Must not decide from stale data | Very limited; needs quota/fencing | Overselling |
| Claim username | Must not create two owners | Needs unique claim | Duplicate identity |
| Dashboard summary | Yes, within allowed lag | Written via events/read model | Temporarily incomplete numbers |

An application having mixed operation types does not render CAP "meaningless"; it requires **analyzing CAP at the exact right granularity**.

## 35. Network Partitions Differ from Node Crashes and Slow Nodes

### Node Crash

~~~text
Node B completely shuts down
~~~

Under CAP A, a failed node **is not required** to respond. However, from the client's perspective it can be hard to distinguish whether B actually crashed or is alive behind an unreachable network.

### Network Partition

~~~text
Node A running     X     Node B running
~~~

Both nodes are alive, yet cannot coordinate. This is where the C/A boundary becomes explicit.

### Slow Nodes / Delayed Messages

~~~text
Node B is running but takes 30 seconds to reply
~~~

In an asynchronous model, a slow node and a disconnected node can be **indistinguishable within a finite window**. A timeout is an operational decision, not absolute proof that a node is dead.

This explains why leader election, failover, and fencing are subtle: an old leader can be temporarily isolated and return later, after the cluster already elected a new leader.

### Do Not Infer CAP from One Failed Ping

A failed ping only shows one probe path did not reply in time; to determine whether the system has a correctness-affecting partition, inspect topology, protocol messages, and affected operations.

## 36. When Choosing a Model, Document Which Failures Are Acceptable

A useful specification:

~~~yaml
feature: "Reserve single seat"
data:
  key: "seatId"
  authority: "Reservation source"
requiredInvariant:
  - "At most one confirmed owner per seat"
operation:
  name: "reserve(seatId, requestId)"
  requires: "Conditional single-owner commit"
networkPartitionPolicy:
  majoritySide: "May continue if protocol permits"
  minoritySide: "Must not confirm ownership without authority"
response:
  success: "Only after the defined commit condition"
  unavailable: "Explicit retryable status; not a confirmed reservation"
retry:
  idempotencyKey: "requestId"
  unknownOutcome: "Look up committed requestId before replay"
reads:
  authoritative: "Must follow required consistency"
  informational: "May use stale cached view with label"
testing:
  - "Partition majority/minority"
  - "Concurrent reserves on both sides"
  - "Old leader returns after healing"
  - "Timeout after commit"
  - "Duplicate requestId"
~~~

This is a **documentation template**, not configuration syntax for a specific DBMS. The term "majority" is meaningful only when the system uses a matching protocol and membership.

### Why Is Such a Contract Better Than Saying "CP"?

"CP" only expresses a **broad priority**. The template above specifies:

- Which ownership right must never be double-allocated.
- At which milestone success is returned.
- How the side without quorum must behave.
- How clients handle unknown outcomes.
- Which paths permit stale reads.

With that clarity, the engineering team can write concrete tests and incident runbooks.

## 37. Testing CAP by Recording Histories

To evaluate a consistency/availability claim, run a **controlled workload with fault injection** while recording client invocations and responses.

Example history:

~~~text
operationId | client | op        | start | end | result
----------- | ------ | --------- | ----- | --- | ------
W1          | A      | write x=1 | 10    | 20  | OK
R1          | B      | read x    | 30    | 40  | 0
~~~

If `x` started at 0 and there were no other valid writes, this history is **non-linearizable** because W1 completed before R1 started.

### Fields to Record

- Request ID and client/session ID.
- Key/transaction operated on.
- Request start and end times from the client's perspective.
- Read result, version, or error.
- Node/route/replica that served the request.
- Fault-injection and healing timestamps.
- Write acknowledgment level / consistency option.
- Retries and idempotency keys.

### Distinguishing Testing from Proof

A counterexample history **can prove a guarantee was violated under the tested conditions**. Conversely, thousands of clean runs **are not a mathematical proof** that no violating history exists.

In real testing, timestamps across hosts can skew; you need a reliable history-collection method to establish real-time constraints. Distributed history-checking frameworks help, but still require proper fault models and workloads.

## 38. Verification Matrix When the Network Splits

| Scenario | Key Question | Risk Signal |
| --- | --- | --- |
| Leader loses majority link | Does the old leader keep ACKing writes? | Split-brain, conflicting commits |
| Minority receives GET | Does GET promise strong consistency or return stale? | Read contract violation |
| Minority receives PUT | Does it actually have commit authority? | Both sides accept writes |
| Client loses ACK | Can outcome be looked up by requestId? | Duplicate side effects |
| Partition heals | Which version wins, and how are states merged? | Lost changes or broken invariants |
| High replica lag | Does the API reroute/wait when fresh data is needed? | Read-your-writes failure |
| Membership change | Do old and new quorums coordinate safely? | Disjoint/incompatible quorums |
| Old node returns | Is there fencing/epoch to reject stale leaders? | Overwriting newer commits |
| Client fails over across replicas | Can a session read backward in time? | Monotonic reads broken |
| Disk crash after ACK | Are replicas/backups and durability sufficient? | Loss of acknowledged writes |

These scenarios test not only CAP; they test the **consequences of consistency/availability choices** on the system and business.

## 39. Common CAP Misinterpretations

| Incorrect or Incomplete Claim | Accurate Understanding |
| --- | --- |
| "CAP means pick two of three and turn off the third." | Under partitions, C and A cannot both be guaranteed for all sides; P is the fault condition to design for. |
| "C in CAP is the same as C in ACID." | CAP C concerns linearizability; ACID C concerns invariants. |
| "Availability = 99.99% server uptime." | CAP A is liveness for every request to non-failing nodes in the model, not an SLO percentage. |
| "Returning 503 is still a response, so it's always available." | Service-unavailable errors are not valid read/write outcomes in CAP's register definition. |
| "P means data partitioning/sharding." | P refers to network partitions, not splitting keys for storage. |
| "If we don't pick P, network partitions won't happen." | You cannot configure away communication faults in multi-node systems. |
| "AP means data is always wrong." | AP permits some non-linearizable histories; systems can still uphold many guarantees and converge. |
| "AP means data merges properly by itself." | Semantic conflict resolution and explicit repair mechanisms are required. |
| "CP always shuts down the whole cluster." | Groups with a valid quorum/leader can still serve many operations. |
| "Quorum R+W>N proves linearizability." | You need a protocol handling versions, concurrency, membership, and faults. |
| "With consensus, any follower serves strong reads." | The read path must execute the right strong protocol; stale followers are not automatically linearizable. |
| "A network partition is the same as a node crash." | Both nodes may stay running; the failure is inability to communicate. |
| "A read returning stale data while a write is in progress violates C." | If operations overlap, the old read can still be linearizable. |
| "CAP determines p95 latency on healthy networks." | CAP does not capture normal-case tradeoffs; PACELC frames those questions. |
| "AP means eventual consistency within a 1-second deadline." | Eventual consistency requires convergence conditions; it carries no automatic deadline. |
| "Single-key linearizability suffices for money transfers." | Multi-key atomicity/isolation is a separate dimension. |
| "CP means data is durable forever." | Durability, replication, backups, and failure scope must be analyzed separately. |
| "A DBMS belongs to exactly one CP/AP category." | Guarantees vary by API, consistency option, scope, routing, and topology. |

## 40. Practice Exercises

### Exercise 1 — Name the Three Properties Accurately

Describe **Consistency, Availability, and Partition tolerance** in one sentence each, without using "data is always right," "servers never go down," or "having multiple shards" as definitions.

**Hint:** C is linearizable history respecting real-time order; A is every request to a live node eventually receiving a valid response; P is an environment allowing nodes to fail to exchange messages.

### Exercise 2 — Classify a Post-Write History

Key `x` starts at 0:

~~~text
A: write x=1 → OK
B: read x → 0
~~~

B starts reading after A already received OK. No other writes occur. Is the history linearizable? If B's read started **before** A's ACK and overlapped the write, how does the conclusion change?

**Hint:** the first case violates it; in the overlapping case, the read can be ordered before the write.

### Exercise 3 — Write the Impossibility Argument

Two partitioned nodes A/B hold `x=0`. In scenario S0, A performs no write; in S1, A writes `x=1` and receives ACK. B receives no messages from A in either scenario. Why can B not always return the right read in both S0 and S1 if it must complete?

**Hint:** B's two local observation states are indistinguishable, yet linearizability demands two different outputs.

### Exercise 4 — Does 503 Mean A?

When a minority lacks quorum, the API immediately returns HTTP 503. Can you call the API "available under CAP" just because the response arrives quickly? Contrast with an availability SLO.

**Hint:** 503 is not a valid read/write result as required by a register; operational uptime/latency are different concepts.

### Exercise 5 — Does "CA" Solve Partitions?

A design doc states: "We choose CA and therefore drop P." Rewrite that statement for a two-region deployment that can lose connectivity.

**Hint:** demanding both strong reads and unconditional completion for every request during a partition is impossible; failure behavior must be defined.

### Exercise 6 — Five-Replica Quorum

With 5 nodes, a majority of 3 is needed to commit. The network splits 3–2. Which group can continue majority decisions? Does that mean all requests system-wide remain available?

**Hint:** the group of 3 has quorum if other protocol conditions hold; the group of 2 does not, so unconditional A is not preserved.

### Exercise 7 — Both Sides Reserve the Last Item

Stock has 1 item left; both sides of a partition see 1 and confirm selling 1. Identify the broken invariant and propose two ways to prevent both sides from granting the same ownership.

**Hint:** CP conditional commit; or exclusively pre-allocated quotas prior to partitioning.

### Exercise 8 — AP Shopping Cart

During a partition, Device A adds P2 and Device B adds P3. On reconnection, how should the app merge? If A removes P2 while B also adds P2, what semantic question arises?

**Hint:** store operation IDs, add/remove rules, and retries; avoid whole-object last-write-wins that drops changes.

### Exercise 9 — CAP C vs. ACID C

A database executes `write(available,-3)` in linearizable order. Does it satisfy CAP C on the key? Does it preserve ACID Consistency for the inventory invariant?

**Hint:** it can be linearizable under register semantics while breaking business rules; CAP C does not validate stock limits.

### Exercise 10 — Single-Key vs. Multi-Key

A system promises per-key linearizable writes. Transfer 100 from A to B using two independent writes. Can a reader observe A debited while B is not yet credited?

**Hint:** yes; you need a transaction/aggregate protecting atomicity of the full transfer.

### Exercise 11 — Read Preference and Sessions

After a user successfully creates an order on the primary, a detail read from a follower does not find the order. Identify the condition making the history violate linearizability, and propose how to achieve read-your-writes.

**Hint:** if the read begins after the write ACK and the read path promises linearizability; route to an appropriate source or use a version/session token.

### Exercise 12 — R + W > N

For `N=3, R=2, W=2`, verify the intersection condition. List at least three other conditions/edge cases that must be addressed before claiming all operations are linearizable.

**Hint:** concurrent writes, version ordering, partial writes, membership changes, sloppy quorums, clock skew.

### Exercise 13 — PACELC

An unpartitioned service still chooses to read from a follower near the user for lower latency, accepting slightly stale data. Why does CAP alone fail to fully capture this tradeoff?

**Hint:** PACELC evaluates latency vs. consistency even when no partition exists.

### Exercise 14 — Timeout After Commit

A client sends a payment request; the database commits, but the ACK is lost. The client retries with a new requestId. What bug can occur? Does CAP automatically protect against it?

**Hint:** duplicate side effect; needs a stable idempotency key and unknown-outcome lookup.

### Exercise 15 — Slow Node Case

Node A responds after 20 seconds while the failure detector times out at 5 seconds. Can you be certain A crashed? Why is fencing needed when electing a new leader?

**Hint:** network faults, slowdowns, and GC pauses can be indistinguishable; the old leader can return and issue stale writes.

### Exercise 16 — Mixed API Analysis

Design four endpoints:

~~~text
GET /catalog
PUT /cart/items
POST /reservations
GET /analytics/sales
~~~

For each endpoint, specify the required read/write model, partition behavior, and business risks from stale reads/writes or conflicts.

**Hint:** all four endpoints do not have to choose the same CP/AP policy.

### Exercise 17 — Finding a Counterexample via History

Given two histories with `x=0`:

~~~text
H1:
  W1 [start=10, end=50] x=1 OK
  R1 [start=20, end=30] → 0

H2:
  W1 [start=10, end=20] x=1 OK
  R1 [start=30, end=40] → 0
~~~

Which history creates a counterexample to linearizability assuming no other operations? Sketch a valid sequential order for the remaining history.

**Hint:** H1 overlaps, so R1 can be ordered before W1; H2 has no such explanation.

### Exercise 18 — Writing a Test Contract

Take a "claim voucher capped at 100 redemptions" feature and fill in:

~~~yaml
operation: "claimVoucher"
invariant: "..."
readRoute: "..."
commitCondition: "..."
onNetworkPartition: "..."
minorityBehavior: "..."
retryIdempotency: "..."
failureTests:
  - "..."
~~~

**Hint:** the core requirement is never exceeding the quota; do not authorize voucher claims solely from an eventual cache read.

## 41. Checklist for Applying CAP to NoSQL Design

Before slapping on a CP/AP label, the engineering team should answer:

1. **What logical data is replicated?** Keys, documents, partitions, transactions?
2. **What is the authoritative source?** Leader, quorum, consensus log, or registry?
3. **Which reads/writes require linearizability?** Do any operations only need eventual/session consistency?
4. **When replicas lose connectivity, which side is allowed to ACK a write?** Under what conditions?
5. **What does the side lacking quorum return?** Wait, explicit error, reroute, or stale data under a different contract?
6. **Can a client read stale versions of data it just wrote?** If not, how is the session watermark tracked?
7. **Can two sides write the same key concurrently?** If yes, what is the merge/conflict rule?
8. **Which business constraints cannot be repaired by merging?** Stock, unique claims, money, ownership?
9. **How are post-commit timeouts handled?** Are there requestIds and idempotency?
10. **When the network heals, how are stale replicas and old leaders handled?** Fencing, repair, replay, version ordering?
11. **Are informational reads separated from commit decisions?** Are caches/read models ever used as allocation authority?
12. **Are latency/uptime SLOs measured separately from CAP?** Are specific failure scenarios documented?
13. **Do you have fault injection and history capture?** Do tests cover network faults, failovers, crashes, and duplicate requests?

Until those questions are answered, stamping "CP," "AP," or "CA" is not reliable architecture documentation.

## 42. Summary

The three properties in CAP carry concrete meanings:

1. **Consistency (C)** guarantees **linearizable** read/write behavior within the scoped boundary: each operation can be placed into a valid sequential order respecting real-time precedence of completed operations. It is not synonymous with ACID business invariants.
2. **Availability (A)** guarantees **every request to a non-failing node eventually receives a valid response** under the model. It is not uptime %, p95 latency, or returning a fast "service unavailable" error.
3. **Partition tolerance (P)** reflects the reality that **network splits can prevent live nodes from coordinating**. In real distributed systems, this is a fault condition you must design for, not an optional feature you can uncheck to dodge the theorem.
4. **CAP bounds simultaneous guarantees during partitions.** If side A accepts a write and side B cannot learn about it, B cannot both guarantee returning the latest value and always complete every read. Keeping C sometimes requires waiting or rejecting; keeping A requires permitting some histories with stale or conflicting data.
5. **CP/AP are directional priorities, not permanent stickers on products.** One application can use strong conditional writes for allocations, eventual reads for catalogs, and controlled merges for shopping carts.
6. **CAP does not replace other requirements.** Durability, isolation, idempotency, conflict resolution, session guarantees, performance, and backups must all be designed and tested independently.
7. **Define your model by allowed and forbidden histories.** A consistency claim is meaningful only when tied to operations, read/write paths, ACK milestones, fault models, and business invariants.

**Practical rule:** instead of asking simply **"Is this NoSQL database CP or AP?"**, ask **"When two groups of nodes cannot exchange messages, which operations are still ACKed, which must wait, and which read/write histories are users permitted to observe?"** That answer leads to consistency and availability choices you can prove, test, and operate.
