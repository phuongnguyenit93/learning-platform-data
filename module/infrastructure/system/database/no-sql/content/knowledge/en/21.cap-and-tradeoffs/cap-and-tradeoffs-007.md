# Impact of Network Latency When the System Is Not Partitioned

## 1. Opening Problem: Connectivity Works, So Why Are Writes Slow?

An application stores order state in a NoSQL database with three replicas:

- Replica A sits near the API server.
- Replica B sits in the same deployment zone/region as A.
- Replica C sits in a geographically distant region.

No machine is isolated: every node can ping the others, TCP connections remain healthy, and messages eventually arrive. Yet `CreateOrder` requests sometimes take hundreds of milliseconds to be acknowledged.

Suppose the **illustrative** latencies are:

```text
Client -> API -> replica A:     a few ms
Replica A <-> replica B:        approx. 4 ms RTT
Replica A <-> replica C:        approx. 120 ms RTT
```

If a write only needs acknowledgment from a nearby replica, it can finish relatively fast. If the contract requires acknowledgment from a replica in a distant region, write latency may incur one or more round trips across a wide-area network (*WAN*).

There is no network partition, yet confirmation times still differ markedly.

**Core question:** When nodes can still communicate, how do consistency settings and replica placement affect latency, throughput, and user experience?

The answer points to a part often overlooked when learning CAP: **CAP does not fully describe performance tradeoffs during unpartitioned operation.**

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **network partition** from a **slow network**, jitter, and replication lag.
2. Understand that CAP addresses partitioned conditions, while **PACELC** adds the **latency–consistency** tradeoff under normal operation.
3. Trace a read/write path and estimate the required RTT round trips.
4. Analyze the impact of synchronous/asynchronous replication, leader locality, read/write quorums, and distributed transactions.
5. Explain why unpartitioned systems still experience stale reads, timeouts, and high tail latency.
6. Compare practical options in MongoDB, Cassandra, DynamoDB, and Redis without conflating their APIs.
7. Separate **engine consistency guarantees**, **latency SLOs**, and **topology assumptions**.
8. Design measurements, tests, and optimizations without unknowingly sacrificing business invariants.

## 3. Revisiting CAP in Its Proper Scope

The CAP theorem is usually presented via three concepts:

- **Consistency (C):** in CAP usage, typically targeting a strong consistency model such as linearizability of operations on a data object.
- **Availability (A):** every request sent to a non-failing node receives a valid response under the model's definition—not simply "99.9% uptime."
- **Partition tolerance (P):** the system faces scenarios where messages between subsets of nodes cannot get through for some period, even though nodes inside each group remain running.

When a partition prevents groups from coordinating, the system struggles to simultaneously guarantee linearizable semantics and availability for every request on all sides under the corresponding CAP model.

That does **not** mean choosing a database permanently selects two out of three letters across all operations.

### 3.1. Avoid the Overly Simplistic "2 Out of 3" Reading

A common claim:

> "This database is CP so it's always slow; that one is AP so it's always fast."

This statement is inaccurate.

- CAP focuses on guarantees **when a partition occurs**.
- Latency depends on network paths, protocols, contention, load, hardware, and configuration.
- One system can offer multiple read/write consistency levels per operation.
- A deployment that "prioritizes consistency during partitions" can still serve reads/writes very fast when replicas are nearby.
- A system accepting eventual consistency can still be slow due to full scans, hot partitions, disk bottlenecks, or congested networks.

**CAP is not a speed-ranking formula for databases.**

### 3.2. When Unpartitioned, How Does CAP Help?

When the network is not partitioned and system assumptions hold, nodes can still coordinate. The practical questions are no longer only "can we achieve consistency?", but also:

- How many network round trips must wait before ACKing?
- Must distant replicas sit on the synchronous critical path?
- Should a read query the leader, a quorum, or a nearby replica?
- Can slightly stale data be returned temporarily?
- When one replica slows down, how long must responses wait for it?

To analyze these choices, **PACELC** is a helpful complementary framework.

## 4. PACELC: The "Else" Side of the Tradeoff

PACELC is commonly summarized as:

```text
If Partition (P):
    trade off Availability (A) vs Consistency (C)

Else (E), when there is no partition:
    trade off Latency (L) vs Consistency (C)
```

Notation:

- **PA/PC:** how the system treats availability vs. consistency during partitions.
- **EL/EC:** whether the design leans toward latency or consistency during normal operation.

For example, one design prioritizes returning reads from a nearby replica to minimize latency, accepting bounded stale reads. Another forces reads to coordinate with a leader or quorum for stronger guarantees, potentially adding communication steps.

### 4.1. PACELC Is an Analytical Framework, Not a Substitute for Parameters

PACELC helps ask the right questions, yet it does not mean:

- An "EC" system is slow on every operation.
- An "EL" system always returns stale results.
- Every product has a single immutable mode.
- Every consistency form pays the exact same cost.
- More ACKing nodes automatically mean stronger formal guarantees.

One product may let you pick local/majority/quorum/strong reads per operation; replica placement and protocols can cause latency to vary widely.

### 4.2. Example: Two APIs Making Two Different Tradeoffs

An application has:

```text
GET /orders/O1001
GET /recommendations
```

`GetOrder` right after payment may require confirmed state from an authoritative source.

`GetRecommendations` can tolerate recommendations lagging by a few seconds and read from a local cache.

Using two different consistency contracts does not mean the app is poorly designed. **It is choosing per business requirement.**

## 5. What Components Make Up Network Latency?

When saying "the network is slow," distinguish:

| Component | Meaning | Example |
| --- | --- | --- |
| **RTT** | Time to send a request and receive a reply | One round trip of coordinator querying a replica |
| **One-way delay** | Single-direction message transit time | Replication message from leader to follower |
| **Jitter** | Variance in latency | Normally 5 ms, occasionally 80 ms |
| **Queueing delay** | Waiting at sockets, proxies, thread pools, NICs, or servers | Overloaded node building queues |
| **Serialization cost** | Encoding/decoding payloads | BSON/JSON, compression |
| **TLS/network overhead** | Encryption, connection handshake, and transmission | New connections or heavy payloads |
| **Packet loss/retransmission** | Dropped packets resent, not necessarily a sustained partition | One request's RTT spikes |
| **Cross-region path** | Transit across distance and WANs | Hanoi ↔ Singapore, illustrative only |

**End-to-end latency is not just ping RTT.** An RPC can pass through load balancers, service meshes, database coordinators, internal queues, fsync, and replicas before returning.

### 5.1. Distinguish Network Partitions from Slow Networks

```text
No partition:
    messages can still arrive, though potentially very slowly

Partition:
    some groups of nodes cannot exchange messages
    within the failure interval under consideration
```

In an asynchronous distributed system, before a deadline expires, a node **cannot tell with certainty** whether a peer crashed, is partitioned, or is simply responding slowly.

Thus, a physically connected yet very slow network can trigger **timeouts, suspected node failures, failovers, or temporary quorum loss**. Operational symptoms can resemble a partition even without a prolonged link cut.

### 5.2. No Partition Does Not Imply an Upper Bound on Latency

Assuming "every message is eventually delivered" differs from assuming "every message arrives within 10 ms."

In a network without tight latency bounds, coordinated operations can take unexpectedly long. Never infer:

> "Without partitions, all strong reads/writes must respond within 100 ms."

Consistency guarantees and latency commitments require **two different sets of assumptions**.

## 6. Cost Model of a Write Operation

Suppose an API sends a write to a coordinator, which then requests replica acknowledgments.

A simple model:

\[
T_{\text{write}} \approx
T_{\text{client-to-coordinator}}+
T_{\text{coordination}}+
T_{\text{storage}}+
T_{\text{reply}}
\]

Depending on the protocol, `T_coordination` may comprise one or multiple rounds of replica communication.

This is an **approximation**: some phases can run in parallel, and storage writes can overlap with replication.

### 6.1. When Replicas Reply in Parallel

Suppose the coordinator sends requests concurrently to `n` replicas and needs `k` qualifying responses. If individual response latencies are:

```text
L_A = 4 ms
L_B = 6 ms
L_C = 140 ms
```

then under a simple parallel-wait model:

- Waiting for **one** reply: roughly 4 ms.
- Waiting for **two** replies: roughly 6 ms.
- Waiting for **three** replies: roughly 140 ms.

Mathematically, wait time depends on the **k-th order statistic** of response times, not the sum of all latencies when sent in parallel.

However, this **does not describe every engine's protocol**. Some engines involve leader log replication, commit indexes, multi-phase consensus, durability syncs, or extra coordination; required ACK count is only part of the cost.

### 6.2. When Steps Are Sequential

In a workflow that must execute:

```text
API -> leader
leader -> quorum
quorum ACK -> leader
leader -> application
```

when each stage depends on the previous one, costs add up along the **critical path**.

Consensus/transaction commands may require extra prepare/commit phases, increasing network round trips. In return, they provide atomicity/ordering properties that simple async writes do not.

### 6.3. Illustrative Local vs. Remote Example

Assumed numbers solely for intuition:

```text
Nearby client-to-leader RTT:         5 ms
Leader-to-local-replica RTT:         4 ms
Leader-to-remote-replica RTT:      120 ms
Processing and log write:            3 ms
```

If ACK conditions are met by the leader and a local replica so the remote replica stays off the critical path, latency can be dramatically lower than waiting for the remote ACK.

Never turn illustrative numbers into production p99 promises. Measure real RTTs, real topologies, and engine phases.

## 7. Synchronous Replication: Waiting Before ACK

**Synchronous replication** under a concrete contract requires part of replication/commit to finish before the client receives confirmation.

Model:

```mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant R as Replica
    C->>L: Write v2
    L->>R: Replicate v2
    R-->>L: ACK per protocol
    L-->>C: Write success
```

Potential benefits:

- Stronger protection of ACKed writes across certain failover scenarios.
- Enables stronger consistency guarantees when protocols and quorums align.
- Clearly separates confirmed operations from pending ones.

In exchange:

- Clients must wait for required ACKs.
- A slow replica can inflate latency or cause timeouts.
- When quorum cannot be met, the system may have to reject or stall operations per policy.
- Cross-region synchronization incurs WAN RTT.

### 7.1. Do Not Equate "Synchronous" with "Every Replica Fsynced"

A system may call replication synchronous because it waits for replica ACKs, yet what an ACK means varies by product:

- Message received?
- Appended to log?
- Flushed durably to disk?
- Committed per quorum protocol?

Inspect the exact semantics of **write acknowledgment** and **durability policies**. Receiving a replica ACK does not automatically equal having an independent backup.

### 7.2. When Synchronous Replication Makes Sense

Use cases willing to trade latency for stronger guarantees:

- Confirmed orders.
- Transfers or ledgers enforcing strict invariants.
- Unique identifier allocation.
- Critical permission changes.
- Limited-inventory reservations.

Still, correctness also needs **conditional writes, transactions, and uniqueness**; merely waiting for replica ACKs does not stop lost updates.

## 8. Asynchronous Replication: Faster Write Path, Potentially Stale Reads

In asynchronous replication, an operation can be acknowledged at the source before other replicas catch up.

```mermaid
sequenceDiagram
    participant C as Client
    participant L as Primary
    participant R as Replica
    C->>L: Write v2
    L-->>C: ACK write
    L->>R: Replicate v2 later
    Note over R: May still hold v1 briefly
    R-->>L: Applied v2
```

Benefits:

- Reduces waiting on the write critical path.
- Reduces direct sensitivity to WAN latency on every write.
- Works well for caches, analytics, search, telemetry, or lag-tolerant data.

Tradeoffs:

- Replicas can serve stale versions.
- After failover, some ACKed writes risk loss or rollback depending on policy and protocol.
- Requires monitoring lag and running repair/reconciliation.
- Reads requiring latest data must hit the source, carry session tokens, or wait.

**Asynchronous replication does not mean all writes are "non-durable."** The source may persist writes durably locally; the issue is that remote replicas might not yet hold them at ACK time.

### 8.1. Eventual Consistency Promises No Hard Latency Bound

In an eventual system, replication might normally finish in tens of milliseconds and then suddenly stretch to seconds under load spikes. "Usually very fast" differs from "all reads are stale by at most 50 ms."

Any **bounded-staleness guarantee** claimed by a product requires strict preconditions. A metric like p99 lag < 2 s is a **statistical SLO**, not an absolute bound.

## 9. Read Preference: Nearby Can Be Fast, Yet Stale

An API can have multiple read paths:

```text
Client
  -> local replica (4 ms RTT)
  -> remote leader (120 ms RTT)
```

If the local replica lags, a local `GET` may return v7 while the leader holds v8.

Options:

| Read Mode | Potential Benefit | Risk / Condition |
| --- | --- | --- |
| Local eventual replica | Low latency, high locality | May be stale |
| Leader/primary | Usually reflects latest leader state | Cross-region RTT, failover, read concern |
| Read quorum | Combines multiple replicas per protocol | Waits for multiple replies, reconciliation |
| Session minimum version | Prevents version regression in scope | Requires tokens, routing, or waiting |
| Cache | Very fast on hits | Invalidation, refill, and TTL can serve stale |
| Search/read model | Fits specialized queries | Ingestion and index refresh lag |

**Reading from a leader is not linearizable in every config**, and **majority reads do not automatically carry full linearizability**. Check the exact product/operation contract.

### 9.1. Read-Your-Writes

After a client writes version 42:

```text
PATCH /settings -> success, revision=42
GET /settings   -> revision=41   (stale)
```

If UX promises read-your-writes, the second response breaks the contract. You can:

- Read from the authoritative source at an appropriate read level.
- Pass a session token / minimum revision.
- Wait for the replica within a deadline.
- Bypass stale caches.
- Return a not-ready state rather than silently returning stale data labeled "latest."

### 9.2. Monotonic Reads

A client sees revision 42, then on the next call the load balancer picks a lagging replica returning revision 41. That violates **monotonic reads** within the session if the contract promises it.

Sticky sessions help locality, though they are neither a complete nor solitary answer: replicas can fail over, caches can serve stale values, and session scope must be defined.

## 10. Replica Locality and Geographic Placement

Replica placement is a major latency driver even when the network is healthy.

### 10.1. Three Replicas in One Region

```text
AZ-1: Replica A
AZ-2: Replica B
AZ-3: Replica C

Relatively short network distances
```

If quorum can be satisfied inside one region, ACK paths are much shorter than quorums forced to wait on distant regions.

However, co-locating in one region does not protect against losing the entire region; define failure domains and RPO/RTO accordingly.

### 10.2. Three Replicas Across Three Distant Regions

```text
Region 1: Replica A
Region 2: Replica B
Region 3: Replica C
```

Multi-region waits increase WAN round trips. Faster local reads/writes trade off against lag or cross-region conflicts depending on protocol.

### 10.3. A Leader Far from Most Users

If every operation must reach a leader in Region X, clients in Region Y pay extra latency **even when replication is not slow**.

You can choose leader locality per workload, though changing leaders affects:

- Other client regions.
- Frequency of failovers/reconfigurations.
- Conflict likelihood and session continuity.
- Multi-region transactions.
- Data residency rules and access controls.

Never optimize network distance while ignoring *data residency* rules and disaster recovery.

### 10.4. Multi-Leader Has No Magic

Allowing writes near users in multiple regions lowers local write latency, yet concurrent edits must undergo **conflict resolution** upon convergence:

```text
Region A: profile.nickname = "An"
Region B: profile.nickname = "Anna"
```

Policies like last-write-wins may discard one side's valid intent. For balances or inventory, you may need a strong arbiter, quota reservations, or restricted writer ownership.

"Fast local writes" are not free; correctness cost often shifts into conflict resolution.

## 11. Quorums: Both Response Count and Location Matter

A simple replicated store model uses:

- `N`: number of replicas for a key.
- `W`: replicas required to ACK a write.
- `R`: replicas participating in a read.

In an intersecting-quorum model:

\[
R+W>N
\]

ensures any read set and write set drawn from the same `N` replicas share at least one member.

### 11.1. Quorum Latency Depends on More Than R and W

Suppose `N=3`, with illustrative replica latencies:

```text
A: 4 ms
B: 5 ms
C: 110 ms
```

If queried in parallel and two valid ACKs suffice, A and B complete without waiting for C. If B suddenly slows down, the quorum must wait for C, causing a sharp latency jump.

**Quorum p99 can degrade even when p50 looks great**, because it takes only one slow replica in the eligible pool to shift the tail.

### 11.2. Quorums Do Not Automatically Imply Linearizability

Intersection is a useful condition in a simplified model, yet **insufficient** to prove linearizability. Also check:

- Replication protocol and concurrent write handling.
- Versioning/timestamps and reconciliation.
- Membership changes during failover.
- Sloppy quorums, hinted handoff, or substitute replicas if supported.
- Read repair and lagging replicas.
- Caches/indexes outside the quorum set.
- Durability/ACK semantics.
- Whether the operation uses transactions or CAS.

Specifically, **normal quorum reads/writes** and **consensus/LWT/transactions** are not the same concept.

### 11.3. LOCAL_QUORUM vs. Cross-Region Quorums

In multi-datacenter setups, `LOCAL_QUORUM` restricts required ACKs to the local datacenter. This keeps WAN latency off the critical path, **yet does not force distant datacenters to see new updates immediately**.

This works well when the business contract separates **stronger local coordination** from **eventual cross-region propagation**. Never interpret `LOCAL_QUORUM` as a "global quorum."

## 12. Tail Latency: A Bigger Problem Than Averages

A service fires 20 parallel RPCs to shards to aggregate results. Most shards reply in 10 ms, yet a few occasionally take 300 ms.

If it must wait for **all** 20 shards, end-to-end latency equals **the slowest shard**.

### 12.1. Intuitive Formula

For `k` parallel RPCs where all are required, completion time is:

\[
T_{\text{fanout}}=\max(T_1,T_2,\ldots,T_k)
\]

If each RPC independently finishes by time `t` with probability `p`, the probability all `k` finish by `t` is:

\[
P(T_{\text{fanout}}\leq t)=p^k
\]

Illustrative example: if each RPC finishes within 50 ms 99% of the time, 20 independent RPCs all finish within 50 ms with probability:

\[
0.99^{20}\approx 81.8\%
\]

Good per-shard p99 does not guarantee good fan-out p99. In reality, RPCs are often **correlated** via shared networks, disks, or coordinators.

### 12.2. Coordinators and Stragglers

Common causes of long tail latency:

- A replica running compaction or checkpointing.
- GC pauses.
- Noisy-neighbor CPU/I/O contention.
- Nodes holding hot partitions.
- Transient network queue spikes.
- Packet retransmissions.
- TLS handshakes or connection pool exhaustion.
- One shard holding far more data than peers.

When read/write policies require specific nodes or ACK counts, stragglers hurt noticeably even with **zero partitions**.

### 12.3. Trading Consistency and Tail Latency

An eventual read from a nearby replica may return faster at the risk of staleness. A read requiring coordination/quorum may wait on more replies. However, a well-optimized strong read within one region can still be very fast.

Never claim "strong reads are always slower than eventual reads" as a universal law; compare identical topologies, request shapes, caches, and failure policies.

## 13. Little's Law: Higher Latency Can Overload the System

For a stable system, Little's Law states:

\[
L=\lambda W
\]

where:

- `L`: average number of items/requests in the system.
- `λ`: average throughput of completed work (requests/sec).
- `W`: average time each item spends in the system (sec).

Illustrative example at 1,000 requests/sec:

- If average latency is 0.02 s, average in-flight requests ≈ **20**.
- If average latency rises to 0.2 s, in-flight requests jump to **200** at the same steady-state throughput.

Consequences include:

- More threads, futures, and sockets held concurrently.
- Saturated connection pools.
- Larger memory buffers.
- Deeper queues.
- More timeouts and retries.
- Retry-driven load amplification creating a vicious cycle.

**Adding one WAN RTT does not just add time to a single request; it increases concurrency and can trigger system-wide queueing delays.**

### 13.1. Optimizing Throughput Does Not Automatically Optimize Latency

Batching and pipelining boost throughput by amortizing network overhead across operations, yet:

- Waiting to fill a batch increases latency for early items.
- Large batches consume memory buffers.
- Partial batch failures complicate retries.
- Multi-item transactions require dedicated semantics protection.

Measure **p50/p95/p99 latency**, throughput, and resource utilization together.

## 14. Timeouts: Turning Slow Networks into Application Errors

Suppose:

```text
Database write finishes in: 180 ms
HTTP client timeout:        100 ms
```

The client observes an error, even though the database committed at 180 ms (or committed earlier with a delayed ACK).

This is an **unknown outcome**. If a `POST /orders` request automatically retries without an idempotency key, the user can end up with duplicate orders.

### 14.1. Timeout Layers Must Align

One request may span:

```text
Client HTTP deadline
  -> API gateway deadline
      -> Service deadline
          -> Database driver timeout
              -> Server-side operation timeout
```

If the gateway times out before the driver while the service keeps running, the source may mutate after the user already saw an error. If both the driver and API retry independently, execution attempts multiply.

Deadlines must budget **end-to-end latency**, rather than blindly setting timeouts equal to p50 RTT.

### 14.2. Slow Networks and Failure Detectors

If heartbeats to a replica exceed thresholds, the node may be suspected dead, triggering:

- Re-elections.
- Rerouting.
- Temporary quorum loss.
- Duplicate leader suspicion or retries.
- Workload shifting to other replicas.

Exact behavior depends on protocol. Even without a true partition, high jitter can degrade observed availability **through timeouts and failure detectors**.

Never tweak heartbeat or election timeouts arbitrarily just to mask latency without understanding the fault model and split-brain risks.

## 15. Retry Storms and Self-Amplifying Load

Example:

```text
1. WAN RTT rises from 30 ms to 150 ms.
2. Many requests exceed the 100 ms timeout.
3. Clients retry each failed request.
4. Database receives extra load.
5. Queues grow -> latency climbs higher.
6. Even more timeouts and retries trigger.
```

The network never split, yet the system enters a **retry storm**.

### 15.1. Mitigations

- **End-to-end deadlines** propagated downstream.
- **Exponential backoff + jitter** for transient errors.
- **Retry budgets** capping retry ratios.
- **Admission control** and bounded queues.
- **Circuit breakers** when dependencies overload, with explicit fallback semantics.
- **Idempotency** for replayable writes.
- **Rate limits** by tenant, workload, and operation type.
- **Track pending request age**, not just throughput.

In particular, never infinitely retry a write with no way to verify its outcome. Unchecked retries can cause greater business harm than the original timeout.

## 16. Hedged Requests and Speculative Reads: Faster, Yet Must Preserve Semantics

One technique for trimming tail latency sends a second read to another replica if the first is slow:

```text
Read replica A
  -> after threshold, send backup read to replica B
  -> take whichever valid response arrives first
```

This is a **hedged request / speculative execution**. It reduces tail latency when replica slowdowns are reasonably independent.

Risks include:

- Increased aggregate request load on the database.
- The faster replica may be **more stale**.
- "Take the first response" must never weaken read concern/CL or minimum revision.
- Applying blindly to writes can cause duplicate side effects.
- Timing out one attempt does not prove the first request was canceled.

**Optimizations must honor the consistency contract.** A database driver's built-in speculative execution enforces conditions differently from ad-hoc app code firing two GETs and taking either reply.

## 17. MongoDB: Slow Networks and Write/Read Concerns

MongoDB exposes settings that must be kept distinct:

- **Write concern:** under what conditions writes are acknowledged.
- **Read concern:** read visibility and commit semantics.
- **Read preference:** which node serves reads.
- **Sessions:** causal consistency and operation metadata within supported scope.
- **Transactions:** atomicity and isolation within published bounds.

### 17.1. Majority Write Concern Can Affect Latency

`mongosh` example:

```javascript
db.runCommand({
  insert: "orders",
  documents: [
    {
      orderId: "O1001",
      status: "PENDING",
      version: 1
    }
  ],
  writeConcern: {
    w: "majority",
    j: true,
    wtimeout: 5000
  }
});
```

Conceptual meaning:

- `w:"majority"` requires majority acknowledgment.
- `j:true` requires journal acknowledgment per supported semantics.
- `wtimeout` caps how long to wait for the write concern; timing out does not mean rollback.

If required members sit far away or a needed node stalls, write latency increases. **Actual impact** depends on deployment, topology, journal policy, and version.

Never infer from `w:"majority"` that every secondary immediately sees writes or that ACKs are backed up outside the cluster.

### 17.2. Read Preference Optimizes Locality Yet Risks Staleness

Example:

```javascript
// Illustrative mongosh syntax for node selection.
db.getMongo().setReadPref("secondaryPreferred");
```

Reading from secondaries offloads the primary and improves geographic locality, yet exposes replication lag. If switching reads from primary to secondary for latency, verify whether **read-your-writes, monotonic reads, and failovers** still satisfy your API contract.

### 17.3. Majority Read Concern Differs from Linearizable

`majority` read concern returns data committed by a majority within MongoDB's published semantics, yet **it is not automatically a linearizable read**. MongoDB provides `linearizable` read concern for specific supported operations under proper conditions.

When requiring "GetOrder after CreateOrder sees confirmed state," verify read/write concerns, sessions, and exact read paths—rather than picking the word `majority` and claiming all reads are linearizable.

### 17.4. Causal Sessions and Read-Your-Writes

With causally consistent sessions and matching concerns, clients maintain causal order across sequential operations. However, a separate request without that session context, or an Elasticsearch screen, **does not inherit** those guarantees.

If consistency is needed across multi-request APIs, consider application-level revisions/ETags and minimum revisions backed by actual source capabilities.

### 17.5. Transactions and WAN RTT

Multi-document / cross-shard transactions involve extra steps and coordinated commits, lengthening the network critical path. Never conflate transaction commit cost with single-document update latency in benchmarks.

## 18. Cassandra: Consistency Levels Govern Coordination Scope

Cassandra lets operations configure consistency levels (CL). Common examples:

| CL | Intuition | Latency Impact |
| --- | --- | --- |
| `ONE` | One replica responds | Fast reply, though staleness/guarantees depend on read/write |
| `LOCAL_ONE` | One replica in local datacenter | Good locality |
| `QUORUM` | Quorum of eligible replicas | Must wait for sufficient responses |
| `LOCAL_QUORUM` | Quorum inside local datacenter | Keeps distant DC ACKs off some paths |
| `ALL` | All involved replicas | Sensitive to slow nodes and less available on failures |
| `SERIAL` / `LOCAL_SERIAL` | Coordination for LWTs within supported scope | Different coordination cost from regular writes |

### 18.1. Java Driver 4

Example selecting read consistency:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement query = SimpleStatement.builder(
        "SELECT value FROM settings_by_key " +
        "WHERE tenant_id = ? AND setting_key = ?")
    .addPositionalValues("T01", "homepage")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();
```

Assumes the table's partition key supports this query. When specifying CL, state **keyspace RF**, datacenter, driver routing, and both write and read CLs. A `LOCAL_QUORUM` read does not make earlier writes `LOCAL_QUORUM`.

### 18.2. LWTs Increase Coordination

Cassandra Lightweight Transactions add coordination steps for conditions like:

```sql
UPDATE settings_by_key
SET value = 'dark', version = 8
WHERE tenant_id = 'T01'
  AND setting_key = 'homepage'
IF version = 7;
```

LWTs require checking `[applied]` and configuring both ordinary CL and serial consistency appropriately. In exchange for higher latency, they provide CAS guards that blind application writes lack.

### 18.3. Never Equate QUORUM with Universal Linearizability

Normal Cassandra reads/writes at QUORUM—with timestamp conflict resolution and topology nuances—should never be described as "all CRUD has serializable transactions."

Distinguish **replica overlap** from **multi-record invariant transactions**.

### 18.4. Slow Network Without a Partition

A replica returning slow ACKs forces the coordinator to wait for other eligible replicas or time out if quorum misses the deadline. **Not every timeout means lost data or a real partition**; it may simply be a straggler, queue buildup, and CL deadline.

## 19. DynamoDB: Strong/Eventual Reads and Access-Path Costs

DynamoDB supports eventual and strongly consistent reads on specific access paths:

- **Base table:** GetItem/Query/Scan support strongly consistent reads per API.
- **Local Secondary Index (LSI):** supports strongly consistent reads within supported scope.
- **Global Secondary Index (GSI):** updates asynchronously; supports only eventually consistent reads.

### 19.1. Java AWS SDK v2: Strongly Consistent GetItem

```java
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;

public void loadOrder(DynamoDbClient client, String orderId) {
    GetItemRequest request = GetItemRequest.builder()
        .tableName("Orders")
        .key(Map.of(
            "PK", AttributeValue.builder()
                .s("ORDER#" + orderId).build()
        ))
        .consistentRead(true)
        .build();

    var response = client.getItem(request);
    if (response.hasItem()) {
        processOrder(response.item());
    }
}
```

Assumes the table has partition key `PK` and an app-defined `processOrder` method. If the table defines a sort key, include the full primary key.

`consistentRead(true)` **does not make GSIs strongly consistent**, does not create a global multi-page scan snapshot, and does not push new writes into external caches/search indexes.

### 19.2. Strong Reads and Latency

Choosing strong reads can alter serving/coordination requirements and resource usage compared to eventual reads. Do not assume a fixed latency penalty; AWS's managed internals differ from self-hosted quorums.

When deciding:

- Follow the API contract for each read type.
- Measure with real partition keys, item sizes, and loads.
- Monitor throttling, hot partitions, and p99.
- Ensure API paths do not accidentally hit eventual GSIs or caches.

### 19.3. Conditional Writes Matter More Than Prior Strong Reads

Two actors using `ConsistentRead=true` can both read `stock=5` and then fire two unconditional `PutItem` calls, causing a lost update.

An appropriate conditional write:

```text
UPDATE available = available - :qty
IF available >= :qty
```

must be checked atomically by the engine on that item. Strong reads observe state; **they do not lock the interval between read and write**.

### 19.4. Global Tables and Multi-Region

DynamoDB offers multiple multi-region capabilities depending on service mode and version. Never describe all global tables as sharing one consistency model.

Verify:

- Global table version and multi-region mode used.
- Where writes are accepted.
- Replication and conflict policies.
- Same-region vs. cross-region reads.
- Failover, availability, and API limits.
- Published guarantees for that exact configuration.

Never assume **`consistentRead=true` ⇒ globally linearizable reads in all modes**.

## 20. Redis: Very Fast Nearby, Yet Replicas and Persistence Still Matter

Redis typically serves in-memory operations. For a key on one server:

```redis
SET user:U01:theme dark
GET user:U01:theme
```

A `GET` to the same healthy primary right after a successful `SET` observes the written value per command semantics. However:

- Reads from replicas can be stale.
- Replication ACKs do not equal fsync.
- Failover write retention depends on policy and topology.
- Upper-layer caches above Redis can still return stale data.
- Multi-key/cluster operations have their own scopes.

### 20.1. WAIT and Replica Acknowledgments

Redis `WAIT` waits for a number of replicas to acknowledge writes from the current connection per command semantics. Never state:

> `WAIT 2 1000` proves two replicas durably persisted every write across power loss.

Check AOF/RDB persistence, fsync policies, Redis version, and failover behavior. Those concerns differ from client → primary RTT and replica read freshness.

### 20.2. Redis Cluster and Locality

Keys map to hash slots; clients route to slot-owning nodes or follow redirects. If the app sits far from the cluster, even single commands incur WAN latency.

Local in-process caches cut latency while adding invalidation and source-of-truth consistency contracts.

## 21. Search, Caches, and Projections: Latency Outside the Database

A data source with strong write/read contracts can still power an eventual endpoint:

```text
Primary DB write
    -> outbox/CDC
    -> indexing consumer
    -> Elasticsearch/OpenSearch index
    -> refresh
    -> Search API
```

There are at least two lag sources:

1. Source commit → consumer/index update.
2. Index write acknowledgment → document becoming searchable after refresh.

Thus failing to see an order on the search page right after placing it does not prove the source write failed.

### 21.1. Cache Invalidation

```text
DB:    profile version 42
Cache: profile version 41
```

A cache with a 30-second TTL does not guarantee staleness is bounded by 30 seconds if:

- The cache refills from a lagging replica.
- The cache uses stale-while-revalidate.
- Invalidation events stall.
- Multiple cache/CDN tiers carry stacked TTLs.

For endpoints requiring read-your-writes, bypass cache, pass version tokens, or guard cached values with minimum revisions.

### 21.2. Never Use Derived Indexes as Sole Decision Authority

Checking username availability against an eventual GSI/search index before claiming it hits race conditions even without partitions.

Uniqueness, stock, and permissions require conditional writes/transactions at **the authoritative source** per invariant.

## 22. Distributed Transactions and Multiple Network Round Trips

A transaction updating two records on different shards:

```text
Shard A: Debit account X
Shard B: Credit account Y
```

If atomic commit is required, the engine must coordinate multiple shards and persist transaction logs/commit records.

### 22.1. Why Is It Slow Even Without a Partition?

Each phase may need:

- Coordinator/leader lookup.
- RPCs to participating shards.
- Lock/validation or version checks.
- Prepare/commit messages.
- Log flushes.
- Reply to caller.

Sequential dependencies cause WAN RTTs to multiply transaction latency. Adding shards increases throughput capacity while potentially raising fan-out and coordination waits.

### 22.2. Be Careful When Replacing Transactions with Eventual Workflows

To reduce initial latency, steps may move to async sagas/outboxes:

```text
Reserve inventory -> ACK
Queue payment processing
Later: Confirm or compensate
```

This changes **business semantics**:

- Users see a PENDING state.
- Services temporarily diverge before converging.
- Requires idempotent retries and compensation.
- Never report COMPLETED before critical steps finish.

Lower initial request latency does not mean the full workflow finishes faster or safer.

## 23. Unpartitioned Scenarios That Still Break Expectations

### 23.1. Scenario A: Multi-Region App Reading Nearby

```text
User in region B
Leader in region A
Local replica near user in B
```

- Reads in B are fast yet stale if the replica lags.
- Reads to Leader A pay WAN RTT yet satisfy fresher contracts.
- If the API requires read-your-writes, use sessions/versions or route appropriately.

**The solution is not "always hit the leader"**; it is deciding which endpoints tolerate staleness.

### 23.2. Scenario B: Misplaced Quorum Across Regions

```text
3 replicas
2 in a distant region
1 near the API
write needs 2 ACKs
```

If write quorums must always include at least one remote replica, WAN latency becomes an everyday tax even on a healthy cluster.

Consider replica placement, local quorums, regional ownership, or scoped commitments. **Never quietly lower consistency** on critical logic just to trim p99.

### 23.3. Scenario C: Weak Write Concern, Failover to Stale Replica

A write ACKs early on primary before reaching replicas. Primary dies, and a lagging replica is promoted. Data may roll back or be lost under product failure semantics.

At write time, **there was no partition**. Yet weak acknowledgment combined with later failure still creates data risk. Separate **normal-case latency** from **durability across failures**.

### 23.4. Scenario D: Worker Retries Create Two Orders

Network RTT spikes, client times out at 100 ms, and DB commits at 140 ms. Client resends `CreateOrder` with a fresh ID.

Two orders are created. The fix is **idempotency keys or conditional creation**, not merely bumping timeouts blindly.

### 23.5. Scenario E: Near-Realtime Dashboard Lagging at Search

Source commits fast, yet consumers lag and search refresh stalls. Dashboards show huge delays even though source database replication is completely healthy.

Measure **end-to-end visibility lag** rather than watching only database network RTT.

## 24. Choosing Consistency Levels by Access Pattern

| Use Case | Recommended Direction | What Must Be Stated |
| --- | --- | --- |
| View just-created order | Read-your-writes / min revision or authoritative read | Read path, session, timeout |
| Search all orders | Eventual search/read model with lag SLO | When new records appear in search |
| Reserve last stock unit | Atomic conditional write/transaction | Invariants, idempotency |
| View counts | Async updates/aggregations often okay | Acceptable drift and delay |
| Product recommendations | Local cache/replica | TTL, invalidation, fallback |
| Access authorization | Authoritative or revocation-safe check path | Never honor revoked access |
| Financial reporting | Consistent snapshot/watermark or scoped ledger | Multi-record snapshot boundary |
| Delivery status | Eventual with revisions/ordering | Delay and out-of-order events |
| Chat message history | Appropriate ordering/causal scope | Per-conversation ordering |
| Claim unique username | Unique/conditional insert at source | Guard concurrent creation |

A sound app uses **multiple contracts**, documented clearly so product teams know why one screen updates instantly while another lags by seconds.

## 25. Latency Estimation Model for Design

Suppose a write has these **illustrative** timings:

```text
Client -> API / coordinator:               6 ms
Validation/serialization:                  2 ms
Local storage + log:                       4 ms
Local-site quorum ACK:                    10 ms
Reply to client:                           6 ms
```

If sequential on the critical path, estimate:

\[
T_{\text{local}} \approx 6+2+4+10+6=28\text{ ms}
\]

If policy requires waiting for an ACK costing 120 ms WAN instead of 10 ms:

\[
T_{\text{WAN}} \approx 6+2+4+120+6=138\text{ ms}
\]

This is **not an SLA formula**: phases can overlap, engines may run extra rounds, and tail latency shifts under load.

### 25.1. Where Do Numbers Come From?

- Per-request distributed tracing.
- Driver metrics: round trips, pool wait, retries.
- Database coordinator: read/write ACK latency.
- Replica lag and commit-apply delay.
- Actual path network RTT and packet loss.
- Record size distributions, serialization, and disk flushes.
- p50/p95/p99 per operation and region.

### 25.2. Concurrency Consequences

At steady 500 requests/sec:

- At 28 ms average latency, average in-flight ≈ **14**.
- At 138 ms average latency, average in-flight ≈ **69**.

By `L=λW`, waiting requests nearly quintuple. Ensure thread pools, connection pools, and queues stay bounded; higher RTT can overload a system even when business-logic CPU stays flat.

## 26. Designing Timeouts and Retries Around Real Latency

### 26.1. Use Deadlines Instead of Every Layer Waiting Max Timeout

Example:

```text
Total HTTP deadline: 700 ms
  API validation:          50 ms budget
  DB operation:           400 ms budget
  Response/serialization: 100 ms budget
  Buffer:                 150 ms
```

Numbers are illustrative. The point is preventing stacked timeouts from silently exceeding the client's budget.

### 26.2. Guard Write Retries

`ReserveStock` writes need an operation ID so retries never deduct twice:

```http
POST /reservations
Idempotency-Key: RES-T01-R100
Content-Type: application/json

{"sku":"P100","quantity":2}
```

Saving the idempotency key and applying the business update need a consistent protocol; persisting a `PROCESSED` flag before decrementing stock risks skipping the business action on a mid-flight crash.

### 26.3. Returning PENDING Instead of Promising Immediate Completion

If a workflow must wait across regions, the product can design:

```text
POST -> 202 Accepted, operationId
GET /operations/{id} -> PENDING / COMPLETED / FAILED
```

That **changes the contract** from synchronous completion to accepted processing—it does not make network physics vanish. You must still manage pending states, retries, timeouts, and eventual convergence.

### 26.4. Never Silently Fall Back from Strong to Stale

If an endpoint promises the latest source state and the strong read times out, silently hitting an eventual replica and returning `200 OK` without disclosure breaks the contract.

If business permits degraded reads, disclose potential staleness in the response. For money, inventory, or permissions, prefer **failing closed** per policy over pretending stale data is authoritative.

## 27. Testing in "Connected Yet Slow Network" Conditions

Partition tests typically sever links completely. This lesson calls for testing **slow networks where messages still arrive**.

### 27.1. Fault Dimensions

- Raise RTT steadily from 5 ms to 50/100/200 ms.
- Increase jitter to create long latency tails.
- Inject mild packet loss and retransmissions.
- Throttle bandwidth.
- Build coordinator queues.
- Slow one replica relative to peers.
- Ramp concurrent application requests.
- Set client/gateway timeouts shorter than DB completion.
- Grow replica lag while primary ACKs remain fast.

### 27.2. Read-After-Write Test

```text
1. Write record K with new revision V.
2. Wait for ACK per concrete write policy.
3. Immediately issue read through published endpoint.
4. Log returned revision and serving node/index/cache.
5. Repeat while varying RTT/jitter.
6. Count reads returning revision < V.
```

If the API promises read-your-writes, verify **minimum session revision**, not merely a business value that could coincidentally repeat an old state.

### 27.3. Quorum Latency Test

Hold payload, RF, CL, and topology fixed; inject controlled delay on one replica. Measure p50/p95/p99 write ACK latency, timeouts, and replica selection.

Changing replica count, payloads, and workloads simultaneously obscures what drove latency changes.

### 27.4. Fan-Out Test

Run multi-shard queries. Measure:

- Per-shard RPCs.
- Max shard latency.
- Shard count.
- Total request latency.
- Cache misses, GC, and queueing.

Watch **end-to-end API p99**, not only single-node p99.

### 27.5. Unknown-Outcome Test

Delay or drop **responses** after the source may have committed, then observe retries:

- Are duplicate operations created?
- Are idempotency keys enforced?
- Is there an outcome-lookup path?
- Does the app report FAILED even though source state changed?

Run experiments only in **isolated, authorized, recoverable environments**; never break production networks or corrupt live data to test theory.

## 28. Monitoring Network and Consistency Together

| Metric | Meaning |
| --- | --- |
| `client_to_db_rtt_p95/p99` | Client–database path latency |
| `replica_rpc_latency` | Slowness at individual replicas |
| `write_ack_latency_p95/p99` | Cost of satisfying write policy |
| `read_latency_by_consistency_level` | Compare read levels under same workload |
| `replica_apply_lag` | How far behind source a replica lags |
| `quorum_timeout_count` | Quorums missed before deadline |
| `read_your_writes_violation` | Reads returning below required revision |
| `monotonic_read_violation` | Subsequent session reads stepping backward |
| `in_flight_requests` | Latency pressure on concurrency |
| `connection_pool_wait` | Time waiting for DB connections |
| `retry_rate` | Extra load generated by retries |
| `unknown_commit_outcome` | Timed-out requests with uncertain commit |
| `coordinator_queue_depth` | Bottleneck at coordinator nodes |
| `search_visibility_lag` | Source-to-search-refresh delay |
| `cache_stale_hit_rate` | Cache serving stale versions |
| `reconciliation_mismatch` | Long-lived drift across projections |

### 28.1. Measure by Region and Read Path

A cluster-wide average can conceal:

```text
Region A -> leader: p99 = 30 ms
Region B -> leader: p99 = 210 ms
Region C -> leader: p99 = 90 ms
```

Showing only an average hides severe degradation for Region B users while dashboards look green.

Slice by operation, consistency level, tenant, region, partition key, and cache/index path.

### 28.2. Lag SLOs Are Not Hard Bounds

Example:

> 99.9% of source changes appear in search within 2 seconds.

This is a measurement target, not proof that **every** change appears within 2 seconds.

Track **oldest unprocessed change**, unconverged item counts, and replay errors; measuring only completed items hides stuck events.

## 29. Proper Benchmarking: Compare Apples to Apples

A misleading benchmark table:

```text
Database A: Write CL=ONE, 1 region, 1 KB payload
Database B: Write majority, 3 regions, 20 KB payload
```

If A shows lower latency, you cannot conclude Engine A is "better"—the two runs differed in policy, placement, and payload size.

### 29.1. Hold Variables Constant

When comparing, align:

- Same operations and business invariants.
- Same payload sizes, indexes, and data distributions.
- Same test duration and warmup.
- Same read/write concerns (or explicitly document differences).
- Same concurrency and client regions.
- Same failure model and background compaction state.
- Same warm/cold cache conditions.
- Report p50/p95/p99, timeout/error rates, and throughput together.

When comparing two different policies, call it a **tradeoff comparison**, not a raw engine speed test.

### 29.2. Benchmark After Sustained Runs

An LSM-based database may ingest fast at first and then slow down as compaction backlog builds. A cache looks fast while the dataset fits in RAM and degrades once evictions start. Network latency plus storage pressure can drive non-linear tail spikes.

Run tests long enough to reach steady state and capture background work.

### 29.3. Include Error Rates

A run with p99=50 ms and 20% timed-out requests is not automatically better than p99=90 ms with high success if the business requires every order to succeed accurately.

Report **successful-request latency, error rates, deadline misses, and unknown outcomes** together.

## 30. Sample Contract for a Consistency-Sensitive Endpoint

Do not write:

> "The system prioritizes consistency so all operations will be slow but accurate."

Write explicitly:

> For `POST /orders`, the app issues a conditional write/transaction to the authoritative source and returns `COMPLETED` only after satisfying write policy X. `GET /orders/{id}` reads from path Y capable of meeting minimum revision within session S. When quorum or the read path misses deadline D, the API returns an error/pending status per contract without falling back to stale replicas. Search and analytics update asynchronously under separate SLOs. These guarantees apply under topology T, version V, and failure model F.

### 30.1. Design Table to Fill In

| Item | Required Answer |
| --- | --- |
| Product/version | Database, driver, service mode |
| Topology | Nodes, replicas, AZs, regions |
| Operation | GetItem, Query, Update, transaction |
| Invariant | What must never break |
| Write policy | Quorum/concern, WAL/journal/sync |
| Read policy | Concern/CL, node/replica, session |
| Consistency scope | Key, document, partition, transaction, region |
| ACK meaning | Received/sent/logged/committed per docs |
| RTT/latency budget | RTT, coordination phases, p99 |
| Failover/partition policy | What happens without quorum |
| Staleness bound/SLO | Distinguish hard bounds from statistical targets |
| Cache/search exceptions | Paths excluded from strong guarantees |
| Retry/idempotency | Unknown outcomes and duplicate requests |
| Evidence | Real config, version docs, tests, metrics |

### 30.2. Scope Claims About Latency

The statement:

> "Latency increased 120 ms because of quorum."

may hold only for the current topology and one specific ACK phase. Better:

> "In current staging benchmarks, write config X requires an ACK from an out-of-region replica. When inter-region RPC latency increases, p95 write ACK latency increases accordingly. Numbers apply strictly to the measured workload and topology."

Never turn one observation into a universal law for all NoSQL systems.

## 31. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Without partitions there are no tradeoffs." | Latency/coordination costs and consistency choices still apply |
| "CAP explains all speed differences." | CAP does not model normal latency; PACELC adds that lens |
| "If the network isn't cut, timeouts can't happen." | Messages slower than deadlines still time out |
| "Eventual means reads are stale by at most 1 second." | Needs a formal bound or is merely an SLO |
| "Strong reads are always slow." | Depends on topology, protocol, and workload |
| "A quorum of 2 is equally fast in any topology." | Replica location and latency dictate ACK critical path |
| "R+W>N automatically proves linearizability." | Omits protocols, version ordering, and assumptions |
| "Synchronous replication means every replica fsyncs." | ACK semantics and durability must be verified |
| "Async replication means the primary isn't durable." | Local durability and remote lag are separate axes |
| "Reading the leader is always newest under all conditions." | Check read concern, failovers, and cache layers |
| "DynamoDB strong reads work on GSIs." | GSIs only support eventual reads |
| "MongoDB majority reads are always linearizable." | Majority and linearizable have distinct semantics |
| "Cassandra LOCAL_QUORUM forces every region to update." | Coordinates only within the local DC |
| "Redis WAIT guarantees backups / zero data loss." | Replica ACKs differ from persistent storage/backups |
| "Retrying after a timeout is always safe." | The write may have committed; use idempotency |
| "Cache TTL=30 s means staleness can't exceed 30 s." | Laggy refills, stacked cache layers, invalidation delays |
| "Good per-shard p99 guarantees good fan-out p99." | Waiting on max across shards worsens tail latency |
| "Slow networks only slow individual requests." | Concurrency, queues, retries, and pool pressure climb |
| "Lowering write concern is a free optimization." | Alters durability and failover guarantees |
| "Lower benchmark latency means a better database." | Compare equal workloads, scopes, and error rates |

## 32. Practice Exercises

### Exercise 1 — CAP or PACELC?

An unpartitioned cluster runs strong writes waiting on a distant replica, while local async writes ACK faster.

**Question:** Is this primarily CAP or the Else branch of PACELC?

**Hint:** **Else: latency–consistency**. Both paths still communicate yet incur different coordination costs.

### Exercise 2 — Is a Slow Network a Partition?

Replicas receive every message, yet RTT jumps from 10 ms to 500 ms while the DB timeout is 200 ms.

**Question:** Did a network partition necessarily occur? Why does the app still see errors?

**Hint:** Not necessarily a sustained partition; deadlines shorter than response times trigger timeouts, and failure detectors may suspect nodes.

### Exercise 3 — Quorums and Location

Three replicas reply in 4 ms, 7 ms, and 130 ms. The coordinator queries in parallel and needs two ACKs.

**Question:** In a simple parallel-wait model, what is the minimum wait time? What if the 7 ms replica degrades to 180 ms?

**Hint:** Roughly **7 ms**; when B slows to 180 ms, A+C takes roughly **130 ms**, excluding other phases.

### Exercise 4 — R+W>N

N=3, W=2, R=2.

**Question:** Why do quorums intersect? Can you conclude all multi-key transactions are linearizable?

**Hint:** Any two subsets of two out of three intersect, yet protocols, transactions, and concurrent writes require separate verification.

### Exercise 5 — Multi-Region Synchronization

A write requires a remote ACK across a 120 ms WAN RTT. The team wants to drop to local ACK.

**Question:** What risks beyond latency must be evaluated?

**Hint:** Replica lag, failover rollback/data loss per policy, durability, read-your-writes, RPO/RTO, and business invariants.

### Exercise 6 — Read Preference

A client writes version 9 and immediately reads version 8 from a local replica.

**Question:** Which guarantee is broken if the API promised "after Save, you always see your change immediately"?

**Hint:** Read-your-writes within the promised scope. Use authoritative reads, minimum revisions/sessions, or wait—never pretend version 8 is latest.

### Exercise 7 — Monotonic Reads

First read returns version 10; next read hits a different replica via load balancer and returns version 9.

**Question:** What kind of violation is this?

**Hint:** Monotonic reads violation if the session contract forbids version regression.

### Exercise 8 — Little's Law

An API processes 600 requests/sec. Average latency climbs from 50 ms to 200 ms at steady throughput.

**Question:** How does average in-flight concurrency change?

**Hint:** From `600 × 0.05 = 30` to `600 × 0.2 = 120` requests.

### Exercise 9 — Fan-Out

A query waits on 20 independent shards, each responding under 50 ms with 99% probability.

**Question:** Roughly what is the probability all 20 respond under 50 ms?

**Hint:** `0.99^20 ≈ 81.8%` under independence.

### Exercise 10 — Timeout After Commit

Client times out at 100 ms while DB commits at 140 ms. Client retries `CreateOrder` with a new ID.

**Question:** What is the risk and how do you fix it?

**Hint:** Duplicate orders. Use idempotency keys / conditional creates and an outcome-lookup mechanism.

### Exercise 11 — DynamoDB GSI

`PutItem` to base table succeeds; immediate GSI Query misses the item.

**Question:** Can you conclude the write failed? Does `ConsistentRead=true` work on the GSI?

**Hint:** No. GSIs are eventual and do not support strong reads. Read the base table via an appropriate API path to verify.

### Exercise 12 — Cassandra LOCAL_QUORUM

Write in datacenter A with `LOCAL_QUORUM`. Client in datacenter B reads immediately afterward.

**Question:** Can you assume B is already synchronized?

**Hint:** No. Local quorum covers only the local DC; inspect cross-DC replication and read policies.

### Exercise 13 — MongoDB Majority and Search

MongoDB majority write succeeds, yet search index still returns old state.

**Question:** Did majority write fail?

**Hint:** Not necessarily. Search has its own CDC/indexing/refresh lag.

### Exercise 14 — Hedged Reads

A driver sends reads to two replicas and picks the earliest response, which came from a lagging replica.

**Question:** Does that optimization preserve a strong-read contract?

**Hint:** Not if it blindly returns stale data. Hedging must still satisfy read consistency and minimum revisions.

### Exercise 15 — Bounded Staleness

Monitoring shows 99.9% of updates reach search within 2 seconds.

**Question:** Can you claim "no record is ever stale longer than 2 seconds"?

**Hint:** No. That is a statistical SLO; measure stuck or unobserved updates too.

### Exercise 16 — Optimistic Writes After Strong Reads

A and B both perform strong reads seeing `stock=5` and then blindly `SET stock=1`.

**Question:** Did the strong read protect the invariant?

**Hint:** No. You need an atomic conditional update or transaction protecting read-modify-write.

### Exercise 17 — Choosing Latency Budgets

An endpoint has a 500 ms deadline, yet calls three services sequentially with 400 ms timeouts each.

**Question:** What is wrong with that timeout setup?

**Hint:** Downstream calls can exceed the total deadline and keep working after the client timed out; propagate deadlines and control retries/cancellation.

### Exercise 18 — Writing Endpoint Contracts

Design `CreateOrder`, `GetOrder`, and `SearchOrders` in a multi-region system.

**Question:** How do you differentiate their guarantees?

**Hint:** `CreateOrder` uses source ACKs/conditional writes; `GetOrder` uses read-your-writes or minimum revisions; `SearchOrders` can be eventual with a lag SLO and never used as sole commit authority.

## 33. Decision Process Summary

When designing a NoSQL system, follow this order:

1. **Identify invariants and user visibility expectations.**
2. **Trace real read and write paths**, including caches, indexes, and replicas.
3. **Measure RTT, jitter, tail latency, and geographic placement** of nodes.
4. **Define write/read policies and ACK semantics**, without relying on CP/AP labels.
5. **Estimate coordination phases and critical paths** under unpartitioned conditions.
6. **Evaluate stale-read, failover, and durability risks** when reducing latency.
7. **Design deadlines, idempotency, retry budgets, and backpressure.**
8. **Benchmark identical workloads/configs**, including p99, error rates, and fan-out.
9. **Test controlled slow networks**, not only hard partitions.
10. **Write scoped consistency contracts**, complete with SLOs, failure models, and exceptions.

## 34. Conclusion

**No network partition does not mean instantaneous networks, zero timeouts, or fully synced replicas.** Geographic distance, RTT, jitter, queueing, slow replicas, and multi-step coordination can add substantial latency even while the whole cluster stays connected.

CAP helps analyze guarantee boundaries during partitions; **PACELC adds the latency–consistency lens when unpartitioned**. Waiting for stronger confirmations, wider quorums, distant leaders, or multi-shard transactions lengthens the critical path, whereas nearby reads/writes and async propagation cut latency while altering freshness guarantees and failover durability.

There is no universal "speed priority" switch. **Evaluate data models, topology, write/read concerns, sessions, business rules, retries, and failure models together.** A sound design not only responds fast on healthy networks, it also **explicitly discloses traded-off guarantees, tracks tail latency, handles unknown outcomes, and preserves critical invariants** even when the network is merely slow rather than split.
