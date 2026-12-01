# Analyzing a Network Failure Scenario Instead of Labeling an Entire Product CP/AP

## 1. Problem Statement: A Database Can Simultaneously Reject Writes and Serve Stale Reads

Suppose a ticketing app has three nodes storing a record:

```json
{
  "seatId": "SHOW-2026-11-14-A12",
  "state": "AVAILABLE",
  "version": 7
}
```

A caller from the Northern region wants to **hold seat A12**, while another user in the Southern region also wants to hold the same seat. Right then, network connectivity between nodes breaks.

An operator asks: "Is this NoSQL system **CP or AP**?" That question sounds reasonable, yet fails to tell you what to do. More useful questions are:

- Which nodes can still reach which other nodes?
- Did any node actually crash, or did it only lose connectivity?
- Which requests are hitting each side of the network?
- How strictly must the **hold seat** operation enforce zero double-booking?
- May the **view seat list** operation return stale state?
- Will a write ACKed on one side survive failover or rejoin?
- If one side times out, may the user retry the request?
- Do search indexes or caches share the same consistency commitment as the source?

A real system can **reject seat-hold writes** when ownership cannot be verified, while **continuing to serve catalogs, images, reference prices, or lag-labeled seat lists**. Tradeoffs must be analyzed **by operation, data, and failure scenario**, never via a blanket CP/AP label slapped onto the whole product.

This lesson walks through a concrete network partition scenario, then extends the analysis to MongoDB, Cassandra, Redis, DynamoDB, search/read models, and NoSQL architectural choices.

## 2. What Does CAP Actually State?

CAP is usually cited via three letters:

- **C — Consistency:** in standard CAP phrasing, formalized as **atomic consistency / linearizability** of operations on shared objects. Not the "C" in ACID, not all isolation levels, and not an automatic guarantee that every field is business-valid.
- **A — Availability:** every request sent to a **non-failing** node must eventually receive a response fulfilling the operation contract. Not merely the server returning any HTTP code; returning `503` or rejecting writes for missing quorum means that write operation **is unavailable** in the tradeoff sense.
- **P — Partition tolerance:** the system must account for messages between nodes being lost or arbitrarily delayed while nodes themselves remain running.

Impossibility intuition:

> When the network splits into groups of nodes unable to exchange information, a distributed system cannot simultaneously guarantee **every involved operation is linearizable** and **every request at all non-failing nodes is served successfully** across all partition histories.

### Be Careful with the Three Letters

**C does not mean "the database never returns stale data" in all situations regardless of API.** CAP evaluates a specific consistency model; across different read paths, a database can offer different contracts.

**A does not mean 99.99% uptime or p95 latency under 100 ms.** Those are operational SLOs. Availability in the theoretical statement is a liveness/progress condition during partitions, without imposing deadlines or uptime percentages.

**P is not a feature you can disable to pick C and A in real networks.** Whenever multiple nodes talk over a network, partitions, packet loss, and delays can occur. The question is how the system behaves **when a partition actually strikes**.

### Never Apply "Pick Two Out of Three" Mechanically

When the network is healthy, many systems deliver both strong consistency and high availability across many operations. Tension surfaces when **nodes that must coordinate cannot communicate**. Then the system can:

- Wait or reject on the side lacking proof to protect consistency.
- Accept local reads/writes to keep running while allowing divergent results across sides.
- Pick **different policies for different operations**.

Hence, instead of saying "Database X is CP," say **"in this partition, operation W on the side lacking quorum is rejected to preserve linearizability; local read R can still return a stale copy under a weaker contract."**

## 3. Terminology of a Network Failure Analysis

| Term | Practical Meaning |
|---|---|
| **Node** | A process/machine storing or processing data |
| **Replica** | A copy of data potentially residing on another node |
| **Leader / primary** | Component coordinating certain writes or log ordering |
| **Quorum / majority** | Minimum participating members required by protocol |
| **Network partition** | Node groups unable to pass messages to each other |
| **Client route** | Which node/region is serving the client |
| **Commit** | Operation officially accepted per protocol |
| **ACK** | Response the client receives; know what the ACK commits to |
| **Stale read** | Read returning state older than authoritative state |
| **Failover** | Shifting roles to another node when one becomes unusable |
| **Split-brain** | Multiple sides acting as authoritative writers in conflict |
| **Reconciliation** | Detecting/resolving divergence once the network heals |
| **RPO / RTO** | Data-loss / recovery-time targets, distinct from CAP |

**Lost connectivity differs from a dead node.** From A's perspective, getting no reply from B could mean B crashed, packets dropped, or B is running very slowly. In asynchronous networks, no simple deadline proves with certainty that the peer crashed.

**Clocks do not instantly solve it either.** A larger timestamp does not guarantee a write committed more validly; clock skew, retries, concurrent writes, and leader authority still matter.

## 4. Running Scenario: Three Nodes Split into Group 1 and Group 2

Consider a key `seat:A12` replicated across three nodes:

```text
Before network fault:

                +----------+
                | Node A   | Leader
                | v7       |
                +----+-----+
                   /   \
                  /     \
             +----v--+  +--v----+
             |Node B |  |Node C |
             | v7    |  | v7    |
             +-------+  +-------+

After network fault:

       Group 1                Group 2
   +------------+     X   +------------+
   | Node A     |   <===> | Node B     |
   | (1 node)   |  network| Node C     |
   +------------+ partition+------------+
```

Assumptions:

1. A starts as leader; B and C are followers.
2. All three hold committed state `version=7`, `seat=A12 AVAILABLE`.
3. Communication between A and B/C is blocked bidirectionally; **B can still talk to C**.
4. Client `U1` still sends requests to A; client `U2` still sends requests to B/C.
5. Nodes have **not crashed** and can keep serving some APIs.
6. The system uses a protocol requiring a **2/3 majority** to commit writes in a single order.

This is an **illustrative leader-and-majority model**, not an exact specification of every NoSQL database's algorithm.

### Event Timeline

| Milestone | Event |
|---|---|
| T0 | All three nodes hold v7, seat AVAILABLE |
| T1 | Network splits `{A} | {B,C}` |
| T2 | U1 sends "hold seat A12" to A |
| T3 | U2 sends "hold seat A12" to B/C group |
| T4 | B/C can coordinate two nodes per protocol |
| T5 | Connectivity between both groups restores |
| T6 | System resyncs state and clients query results |

**Crucial:** define U1/U2's request strictly as a **conditional seat hold**, not an unconditional `SET`. The business invariant is:

\[
\text{AtMostOneConfirmedReservation}(\text{seat A12})
\]

Meaning at any business instant, there must never be two validly confirmed reservations for the same seat.

## 5. Branch 1: Prioritizing Consistency When Lacking Quorum

Under a sound leader/quorum protocol, A lacks 2/3 members to commit new writes.

```text
U1 ---> Node A (isolated)
          |
          +--> cannot reach B/C
          |
          +--> lacks majority to commit
          |
          v
        timeout / rejected / retry-later

U2 ---> Nodes B/C (2 nodes)
          |
          +--> elect/recognize valid leader after needed interval
          |
          +--> commit seat hold with majority
          |
          v
        Success ACK
```

If B/C lawfully elect a leader and preserve committed logs, U2 can be confirmed. A **must not emit a "seat reserved" ACK carrying the same commit meaning**, or two sides would claim the same seat.

### Is the Minority Side "Dead"?

Not necessarily. A can still:

- Answer process health checks.
- Serve static content or local data per policy.
- Return "temporarily unable to confirm reservation."
- Serve best-effort or stale cached reads **if the API explicitly discloses the weaker contract**.

Yet the **exclusive seat-hold** operation is no longer available at A.

### A Stale Read Can Also Violate Linearizability

Suppose B/C committed `seat=HELD(v8)` and ACKed U2. **After that ACK**, a controller starts a read at A:

```text
U2 -> B/C: reserve seat -> ACK COMMITTED(v8)

Controller observes U2 ACK
Controller -> A: GET seat
A -> Controller: AVAILABLE(v7)
```

Because the read started after the write completed and no write reverted the seat to AVAILABLE, this read is **non-linearizable** if GET promises strong reads on the same object. A must wait for fresh proof, reject/time out, or redefine the API as a **local stale read** outside the strong contract.

**Key distinction:** a node returning HTTP 200 with stale data does not mean it successfully served a promised **strong read**.

### Why Might B/C Not Succeed Immediately?

It may take time to detect the old leader is unreachable, elect a new leader, sync logs, and verify leader leases. During that window, timeouts can occur on both sides.

CAP is a theoretical constraint; it **never promises "the majority group is always instantaneously available."** Concrete behavior depends on protocols, topology, concurrent faults, and implementation.

## 6. Branch 2: Prioritizing Request Acceptance on Both Groups

Consider another model: both A and B/C **accept local writes** while disconnected.

```text
             PARTITION

  U1 -> A: reserve A12        U2 -> B/C: reserve A12
          |                               |
          v                               v
     local state                    local state
       HELD_BY_U1                     HELD_BY_U2
          |                               |
          v                               v
        ACK U1                         ACK U2
```

In one business reality, **both sides confirmed holding the exact same seat for two different people**. When the network heals, the system must pick one value or reconcile.

No trick can turn two "the seat is yours" ACKs into a linearizable history upholding **at most one holder per seat**, if both clients received identical exclusive success confirmations.

### Does "Last-Write-Wins" Solve It?

A system might pick the value with the newest timestamp:

```text
Node A:   HELD_BY_U1 @ t=1001
Node B/C: HELD_BY_U2 @ t=1002

LWW Merge:
    HELD_BY_U2 wins
```

After convergence, only U2 remains in storage. Yet U1 **already received a success ACK** and then lost the seat; that is **retroactively changing business meaning after ACK**, not proof the initial ACKs were linearizable.

LWW also suffers from clock skew, simultaneous timestamps, and silently dropped updates. A convergence rule that works for low-stakes preferences like "preferred UI theme" does not automatically fit exclusive reservations or money.

### Do CRDTs Solve CAP?

CRDT structures support **deterministic merges** for fitting data types and operations:

- Distributed counters with defined semantics.
- Add/remove sets following specific CRDT rules.
- Metadata or user preferences tolerating concurrent updates.

However, CRDTs cannot let **two people claim one exclusive resource** while keeping the "at most one confirmed holder" invariant. For quotas/inventory, **escrow/bounded counter** protocols can pre-allocate slices of budget to each group; that reframes the problem via upfront rights distribution rather than repealing CAP.

## 7. Intuitive Proof: Neither Side Can Distinguish Which World It Is In

Consider a register `x=0` across two disconnected groups.

During a partition:

1. Client A sends `WRITE(x=1)` to the left group.
2. The left group returns **success** to uphold availability.
3. After A receives the ACK, Client B in the right group sends `READ(x)`.
4. The right group received zero messages from the left group.

The right group cannot distinguish:

- **World 1:** A never wrote anything; `x` is still 0.
- **World 2:** A wrote and got an ACK; `x` must be 1 if reads promise linearizability.

If the right group must return a valid read immediately without communicating, it must decide from identical local state in both worlds. Returning `0` fails World 2; returning `1` fails World 1.

```text
LEFT GROUP                     RIGHT GROUP

W(x=1) -> ACK               No messages received
       |                            |
       +--- network partition ------+
                                    |
                                R(x) -> ?
```

That is the heart of the CAP tradeoff. It depends neither on database brand, programming language, nor "having multiple replicas."

### Contrast with Concurrent Operations

To build a clean counterexample to linearizability, **WRITE must finish before READ starts**—for example, a test controller outside the replica network waits for the write ACK before issuing the read. If two operations overlap in time, linearizability allows more valid orderings.

## 8. Analyze Both Read and Write Paths, Not Just One Label

Suppose an application exposes these APIs:

| API | Business Meaning | When Node Lacks Quorum | Required Guarantee |
|---|---|---|---|
| `POST /seats/A12/reserve` | Confirm one holder for seat | Reject / wait / forward safely | Zero duplicate confirmations |
| `GET /seats/A12/authoritative` | Current state for decisions | Wait or return unavailable if unverified | Linearizable / authoritative per design |
| `GET /events/catalog` | Event descriptions | May serve TTL-bounded cache | Bounded eventual |
| `GET /seats/availability-preview` | Hints of selectable seats | May return lagged data with notice | Not a hold commitment |
| `GET /user/reservations` | Show user's own transactions | May need read-your-writes / session token | Never omit newly confirmed holds |
| `GET /analytics/sold-seats` | Summary dashboard | May lag with explicit watermark | Eventual + reconciliation |

**One product can have different policies per API**, and that is sound engineering. Never force `GET catalog` to share the same consistency/availability profile as `POST reserve`.

### Never Confuse Error Handling with Successful Service

If `POST reserve` returns `503 Retry-After` properly when lacking quorum, the user gets a helpful HTTP response, yet **the reserve operation itself is unavailable** under CAP analysis.

At the SLO level, distinguish:

- **Transport availability:** requests reach the server and get a response.
- **Functional availability:** the feature actually completes successfully.
- **Consistency correctness:** successful responses uphold invariants.

Never collapse those three metrics into one.

## 9. Complete Matrix for a 1 | 2 Partition

Suppose A is the minority, B/C is the majority, and version v7 committed before the partition.

| Operation | Node A (1 node) with Strong Quorum Policy | Nodes B/C (2 nodes) | If Both Sides Accept Local Writes |
|---|---|---|---|
| Current linearizable read | Must wait/reject if unable to prove latest state | Serves once leader/read protocol ready | Cannot uphold strong reads on both simultaneously |
| Snapshot v7 read | May return if API allows stale reads | Serves within valid state bounds | Serves locally |
| Exclusive seat hold | Never ACK commit without authority/quorum | Can commit after leader/quorum election | Risk of duplicate confirmations |
| Arbitrary LWW write | Never commits under quorum policy | Can commit | Both can ACK; requires merging later |
| Cached catalog read | Can serve | Can serve | Can serve |
| Sensitive permission change | Must keep authority; may reject | Commits if protocol permits | Risk of data leak if serving stale ACLs |
| When network heals | Catch up logs/new role | Restore replication | Resolve conflicts; may need compensation |

This table proves no single "CP/AP" cell captures all operations. It is useful precisely because it maps **which requests reject, which succeed, which results may be stale, and what recovery work follows**.

## 10. ACKs, Commits, and Write Concerns: "Received" Differs from "Validly Confirmed"

A write call crosses multiple milestones:

```text
Client sends WRITE
       |
       v
Server receives request
       |
       v
Write locally to memory / log
       |
       v
Wait for replicas / majority (if policy requires)
       |
       v
Commit per protocol
       |
       v
ACK client
```

Exact internal ordering depends on the engine, yet analytically you must know **at which milestone the ACK fires**.

A leader ACK **before reaching quorum** can be rolled back if the leader is replaced. Conversely, a majority commit ACK from a protocol preserving committed history yields very different failover durability guarantees within contract.

### Timeout Is Not Proof of "Not Written"

```text
T0 Client sends reserve(A12, requestId=R1)
T1 Leader commits successfully
T2 Network drops ACK
T3 Client times out
```

The client **does not know** whether the reservation committed. Retrying with a new request ID risks **two side effects** or confusing error states depending on design.

Safe direction:

- Use stable `requestId` / `idempotencyKey`.
- Use conditional writes/transactions to check state.
- Expose `GET /reservations/by-request/R1` to verify outcomes where possible.
- Never mint a new reservation right just because the first request timed out.
- If the source lacks quorum to verify, return `UNKNOWN` / `PENDING_RETRY` instead of guessing definite success or failure.

CAP covers **responsiveness and consistency under partitions**; idempotency covers **business side effects when replies drop**. You need both.

## 11. Failover: A Live Old Node Can Become a Source of Stale Truth

In this sequence:

```text
T0 A is leader, v7 committed
T1 A is isolated
T2 B/C elect B as valid leader
T3 B commits v8 with C
T4 A stays alive holding v7
T5 A reconnects
```

If A still believes it has write authority, **split-brain** threatens. A proper leader election / epoch / term and quorum protocol must prevent two independent leaders from committing conflicting histories under the same guarantee.

### A's Data After Reconnection

Steps may include:

- Updating leader term/epoch.
- Stopping writes under the stale term.
- Catching up logs/replication from the authoritative leader.
- Rolling back or discarding **uncommitted local state**, if the engine protocol requires/allows it.
- Restoring read/write serving once preconditions hold.

Never pick "the node with the newest wall-clock timestamp" as authority. In consensus protocols, **commit index, term, and valid leadership** override application timestamps.

### Reconciliation When Independent Writes Were Allowed

If the system intentionally accepted writes on both sides, reconnecting demands **merge / conflict resolution**.

Example:

```text
Group A:  seat A12 = HELD_BY_U1
Group BC: seat A12 = HELD_BY_U2
```

A business decision must follow: who keeps the seat, who gets notified, are refunds/compensation issued, and are both confirmations audited? An automated merge cannot erase the fact that someone was promised exclusive ownership falsely.

## 12. Network Partitions Differ from Node Crashes or Overload

Three scenarios look identical from a client yet mean different things:

### Node A Truly Crashed

A stops receiving requests. B/C can fail over. Under CAP's availability definition, requests sent to a **crashed node** are not the same scenario as serving from a live yet isolated node.

### Node A Is Alive Yet Cannot See B/C

A receives requests without being able to sync state. That is the classic CAP scenario: **split network, both sides running**.

### A and B/C Communicate Slowly

Caused by queues, GC pauses, network delay, or overload. Depending on the system, deadlines trigger client timeouts without a permanent partition. CAP provides no formula for optimal timeouts; look at **latency SLOs, retries, and failure detectors**.

In tests, document clearly what you are simulating:

- 100% packet drop in which direction?
- Bounded or unbounded delay?
- Random or total packet loss?
- Is the node process still running?
- Can clients reach both sides?
- Is the link between B and C still healthy?

Never call every request timeout a "CAP partition" without checking the cause.

## 13. Network Partitions Can Be Asymmetric

Reality is not always two neat symmetric halves:

```text
A -> B: packets arrive
B -> A: packets drop
A <-> C: delayed
B <-> C: healthy
```

Protocols may require **bidirectional communication** to confirm, elect leaders, or exchange heartbeats. A node may see incoming messages while its ACKs drop, making diagnosis trickier.

### Never Draw Conclusions from Successful Pings

Successful ICMP pings do not prove:

- TCP connections to database ports work.
- TLS handshakes and authentication succeed.
- Replica RPCs flow in both directions.
- Messages arrive fast enough for deadlines.
- The cluster currently has a valid leader/quorum.

Observe **the actual RPC paths serving replication and clients**, not only host health checks.

## 14. Quorums Are a Mechanism, Not an Automatic Consistency Stamp

With N=3, majority is 2. If an operation requires two nodes to confirm under a strong protocol, a single-node group cannot commit independently.

Yet **seeing a quorum formula is insufficient** to infer linearizability.

Still check:

1. Do **writes** attach valid ordering/terms/versions and commit indexes?
2. Do **reads** identify the latest committed state rather than querying two arbitrary replicas?
3. Can replicas return **stale-timestamp values**?
4. How are concurrent writes serialized?
5. Can failovers roll back writes ACKed under weak modes?
6. Across multiple datacenters/regions, are quorums local or global?
7. Do operations across multiple partitions require transactions?

### What Does \(R+W>N\) Say?

In a simplified quorum replication model:

\[
R+W>N
\]

ensures read and write node sets **intersect** when both draw from the same N replicas and assumptions hold.

Yet by itself it does not answer:

- Does the overlapping node know which write is latest?
- Are concurrent writes resolved by timestamps/merges or a leader log?
- Do reads wait for or repair replicas?
- Are enough nodes still alive?
- Does the protocol block non-linearizable histories?

In Cassandra, for example, consistency level `QUORUM` is one piece of a read/write policy—not proof that all tables and cross-partition transactions are strictly serializable.

## 15. MongoDB Replica Set Example: Inspect Each Write/Read Concern

A MongoDB replica set has a primary and secondaries. When a network split separates the old primary from the majority, who can keep accepting writes depends on elections, primary state, and write concern.

### Majority Writes

Example in `mongosh`:

```javascript
db.orders.insertOne(
  {
    _id: "ORD-1001",
    tenantId: "T01",
    status: "SUBMITTED"
  },
  {
    writeConcern: {
      w: "majority",
      wtimeout: 5000
    }
  }
);
```

If the primary cannot reach a majority, the write concern is unmet and the client receives a timeout/error. That does not mean the network request never reached the DB, nor that zero local state changed.

### `w:1` Writes

A write ACKed by the primary under `w:1` may not replicate fully before a failover. If the old primary is excluded from the new winning history upon reconnecting, un-replicated changes can roll back.

**Never infer "failover can never lose writes" from "primary ACKed"** without checking write concern and journaling.

### Primary Reads, Secondary Reads, and Concerns

Read paths differ:

- Reading from primary with matching read concern.
- Reading from a lagging secondary via read preference.
- Reading at `majority`.
- Reading at `linearizable` when deployment/API supports it and preconditions are met.

**`readConcern:"majority"` does not automatically equal `linearizable`.** A secondary read can reflect majority-committed data at some point without being the real-time latest state.

In CAP analysis, state **which reads/writes fall under the strong contract**; allowed stale local reads must not be cited as proof those operations are linearizable.

### Never Label the Whole Product

A MongoDB-backed app may use majority writes for orders, async Elasticsearch queries for search, and Redis caches for metadata. Those three read/write paths carry different semantics even though "the main database is MongoDB."

## 16. Cassandra Example: Same Cluster, Different CLs Mean Different Tradeoffs

Cassandra offers replication factors and consistency levels such as `ONE`, `LOCAL_QUORUM`, `QUORUM`, and `ALL`, alongside separate mechanisms for lightweight transactions.

Suppose RF=3 in one datacenter, split as:

```text
Partition side A:  1 replica
Partition side BC: 2 replicas
```

### CL=ONE

A request can succeed if the coordinator reaches one eligible replica. This boosts availability for local ops during partitions, yet copies can diverge—requiring replication, repair, and concurrent-write resolution semantics afterward.

### CL=QUORUM

Generally requires replies from a majority of involved replicas. Side A with 1 replica cannot satisfy QUORUM; side B/C with 2 replicas can, assuming other cluster conditions hold.

However, **never write "Cassandra QUORUM = linearizability"** as a blanket theorem: clocks, timestamp conflict resolution, concurrent writes, topology, and operation types still matter.

### LWT / Conditional Writes

To enforce "hold only while state is AVAILABLE," evaluate **lightweight transactions** using `IF` conditions and appropriate serial consistency within Cassandra's supported scope.

Conceptual CQL example:

```sql
UPDATE seats
SET reserved_by = 'U1', state = 'HELD'
WHERE event_id = 'SHOW-2026-11-14'
  AND seat_id = 'A12'
IF state = 'AVAILABLE';
```

The table schema must include the right keys; this syntax illustrates CAS rather than a complete schema. LWTs incur coordination overhead and version-specific partition/transaction limits. Never treat every Cassandra write as an LWT just because `IF` exists.

### Limits of "Local Availability"

`CL=ONE` does not mean every request succeeds: the coordinator might not reach any replica owning that partition, nodes might be overloaded, or data preconditions might fail. Design **replica placement and client routing**, not just a single CL flag.

## 17. Redis Example: Primary, Async Replicas, and Failover

Redis delivers fast key-value operations on a primary, while replication can be asynchronous. Consider:

```text
Primary A receives SET seat:A12 HELD_BY_U1 -> ACK
Replication to B has not finished yet
Link A-B breaks
Replica B is promoted during failover
```

Reading from B may miss A's write depending on events and config. If A ACKed yet the write vanished after failover, the issue spans **consistency, durability, and failover semantics**.

### `WAIT` Does Not "Turn On CP" for All of Redis

Redis offers a command to wait for replicas to acknowledge prior writes on the client connection:

```redis
WAIT 1 1000
```

Applications must check how many replicas actually acknowledged. This does not turn Redis into a globally linearizable consensus database, nor does replication ACK mean every replica fsynced durably.

### Read Path Dictates Conclusions

- `GET` from primary after a `SET` on the same path differs from `GET` on a lagging replica.
- A multi-shard cluster does not automatically provide global cross-key transactions.
- A client using Redis as a cache can observe stale values even when the MongoDB source is already consistent.

Never ask "is Redis AP or CP?" without specifying **key scope, single primary, replica mode, ACKs, failover, and read route**.

## 18. DynamoDB and Multi-Region Managed Services

DynamoDB is a managed service, so users do not directly manage internal replication nodes like in self-hosted clusters.

When evaluating consistency and availability, separate:

- `GetItem`/`Query`/`Scan` on the **base table** with API-supported consistency options.
- **Local Secondary Indexes (LSIs)**.
- **Global Secondary Indexes (GSIs)**, which carry distinct read semantics.
- **Global Tables** and cross-region replication/consistency modes for your exact version/feature set.
- **Conditional writes and transaction APIs** for business invariants.

### A Scenario to Analyze

An app writes in Region A, then fails over users to Region B during a network fault.

```text
Client -> Region A: write order v8 -> ACK

Disconnect / reroute to Region B

Client -> Region B: read order -> v7 ?
```

You cannot label it simply "DynamoDB strong" or "DynamoDB eventual." You need **the Global Tables mode, replication semantics, read region/path, write ACK, and read option**. A strong property on one base table in one scope does not automatically extend across all regions or GSIs.

To enforce exclusive seat holds across regions, consider **home regions/owners per seat**, routing requests to the authoritative decision source, or using matching transactions/coordination. If accepting multi-writer eventual mode, define conflict rules and never issue irreversible seat ACKs without authority.

### Read-Model Data

An un-updated GSI does not mean the base table lost the write. That concerns **index visibility**, measured separately from base-table durability and consistency.

## 19. Search, Caches, and Dashboards Must Not Pull the Whole Product Under One Label

One system can combine:

```text
                                 +------------------+
POST reserve ----> Order service | Authoritative DB |
                                 +---------+--------+
                                           |
                                  Event/CDC/Outbox
                                           |
                        +------------------+----------------+
                        |                  |                |
                        v                  v                v
                   Search index         Redis cache     Analytics
                        |                  |                |
                        v                  v                v
                    Search API          GET summary      Dashboard
```

During a network partition between source and read models:

- The source can still commit reservations per policy.
- Search misses events and shows stale state.
- Cache misses invalidations and returns v7.
- Dashboards lack fresh data.

This is a **sync lag / read-model convergence** problem. If business allows eventual search UI, keep search running with warnings while **never trusting it to confirm seat availability**.

### Turning Previews into Decisions Violates Boundaries

```text
GET /seats/availability-preview -> AVAILABLE (may be stale)
POST /seats/A12/reserve        -> must check authoritative source
```

The first API aids UX; the second enforces the invariant.

Separating **hints** from **commitments** keeps many features alive during partitions without breaking exclusivity promises.

## 20. PACELC: Tradeoffs Exist When the Network Is Unpartitioned

CAP targets partition tension. Under normal networking, systems still choose between latency/coordination cost and consistency guarantees.

A common discussion framework is **PACELC**:

```text
If Partition (P):  trade off Availability (A) vs. Consistency (C)
Else (E):          trade off Latency (L) vs. Consistency (C)
```

Meaning:

- When the network splits, requests on uncoordinated sides choose between weaker semantics or waiting/rejecting to preserve strong promises.
- When the network is healthy, you still choose between faster-yet-staler local reads or read barriers/quorums/leader reads with coordination costs.

**Never treat PACELC as an immutable brand classification table.** It is an architectural analysis framework; each API, topology, and workload can pick a different tradeoff point.

### Example

Product recommendations read a nearby replica for low p95, tolerating 2-second staleness per SLO. Ticketing writes route to the authoritative decision region, paying extra RTT for correctness. Both choices coexist inside one application.

There is no universal constant saying "higher consistency is N times slower"; measure against your specific workload.

## 21. CAP Availability Differs from Practical SLOs

Operationally, teams measure:

\[
\mathrm{AvailabilitySLO} =
\frac{\text{valid requests served successfully}}
{\text{total valid requests}}
\]

yet you must define **success** per API. If `POST reserve` returns HTTP 202 "received, not yet confirmed," that **does not equal seat held**. It is an asynchronous intake API requiring a lookup path for the final result.

### Latency vs. "Eventually Responds"

Standard CAP availability imposes no 100 ms or 1-second bound. An operation waiting 30 seconds misses commercial SLOs even if formal liveness models differ. In product specs, add deadlines:

```text
reserveSeat:
  consistency: never confirm two holders
  requestDeadline: 3s (product example)
  onNoQuorum: 503/PENDING must never count as committed
  retry: same requestId
```

Numbers above are **product contract examples**, not defaults of any database.

## 22. How to Technically Document a Network Failure Scenario

A solid report captures:

```yaml
scenario: isolated_former_leader
service: seat-reservation
dataUnit: seatId
topology:
  replicas: 3
  oldLeader: A
  connectedGroups:
    - [A]
    - [B, C]
initialState:
  seatId: A12
  version: 7
  status: AVAILABLE
failure:
  type: bidirectional_message_loss
  link: A_vs_BC
clients:
  - id: U1
    route: A
    operation: reserve
  - id: U2
    route: BC
    operation: reserve
requiredInvariant:
  - no_double_confirmed_reservation
observationFields:
  - requestId
  - invokeTime
  - completeTime
  - ackResult
  - servingNode
  - returnedVersion
  - leaderTerm
  - commitIndex
  - quorumStatus
  - retryStatus
```

This is a **hypothetical experiment-logging schema**, not a specific product's config file. Fields like `leaderTerm` and `commitIndex` may not appear in app APIs; gather equivalents from engine telemetry where exposed.

### Crucial Details to Add

1. **Database/SDK versions and real topology.**
2. **Read/write concern or consistency level per operation.**
3. **Which replicas received writes, and where/when ACKs fired.**
4. **At which layer the partition was injected and for how long.**
5. **Whether clients auto-retry or fail over routes.**
6. **Whether background jobs or third-party writes ran.**
7. **What happened after connectivity returned.**

Without these details, "the system kept running during the partition" is too vague to judge C or A.

## 23. Safe Experiment: Creating a Partition in a Lab Environment

**Test only in isolated environments with synthetic data and a recovery plan.** Never cut production links or disrupt live user traffic.

A test plan:

### Step 1 — Initialize Verifiable State

```text
seatId = "LAB-A12"
status = AVAILABLE
version = 7
runId = "partition-test-001"
```

Read from the source to confirm all replicas/read paths hold v7, or at minimum record each node's starting state.

### Step 2 — Record Baseline

Before injecting faults:

- One client reserves successfully.
- Another client cannot reserve the same seat.
- Log request IDs, versions, ACKs, latency, and routes.
- Verify read-after-write along the exact read path under test.

If baseline fails, never blame subsequent errors on the partition.

### Step 3 — Inject Exact Fault

Block RPCs between A and B/C while keeping B↔C healthy, keeping U1 routed to A and U2 routed to B/C.

```text
FAULT ON:
  drop messages A <-> B
  drop messages A <-> C
  allow B <-> C
  allow clients U1->A, U2->BC
```

This is **fault-injection pseudocode**, not copy-paste firewall syntax. Use your lab's supported fault-injection tooling and verify the fault took effect; one-way drops behave differently from bidirectional drops.

### Step 4 — Execute Each Operation

1. U1 reserves A12 at A.
2. U2 reserves A12 at B/C.
3. Read state from A, B, and C after confirming one write ACKed.
4. Exercise read-only catalog endpoints.
5. Simulate timeouts before ACK, retrying with the same request ID.
6. Observe leader elections and quorum status.

Record **invoke/complete** histories for every operation, not only final counts.

### Step 5 — Restore Connectivity

```text
FAULT OFF
allow A <-> B
allow A <-> C
```

Wait for protocol catch-up per policy, then verify:

- At most one holder committed officially.
- Any uncommitted local writes resolved per contract.
- Clients with strong commit ACKs did not lose ownership silently.
- All replicas eventually converged per published mechanism.
- Projections/caches updated or rebuilt as needed.
- Zero double charges from retries.

### Step 6 — Report Separately for Reads and Writes

Never write "test passed CP." Write:

> Under an A|BC partition with majority=2, reserve commands sent to A were rejected or timed out; commands to B/C committed after election stabilized; local reads at A returned v7 in stale mode, while strong reads never returned v7 after v8 committed.

This statement **describes scenario and policy**, and must reflect actual observed test results.

## 24. Collecting Histories to Verify Linearizability

Minimal record:

```json
{
  "operationId": "op-101",
  "clientId": "U1",
  "kind": "RESERVE",
  "seatId": "LAB-A12",
  "requestId": "R1",
  "invokedAt": "2026-11-14T09:00:00.100Z",
  "completedAt": "2026-11-14T09:00:00.450Z",
  "result": "COMMITTED",
  "holder": "U1",
  "version": 8,
  "route": "A"
}
```

Reads must also log `kind=READ`, `result`, version, and start/end timestamps.

### Verification Principles

For a register:

- If write A **finishes before** read B starts and no valid competing write alters the value, B must not return the old value under linearizability.
- If two operations overlap, multiple valid linearization points may exist.
- If a write times out, handle **pending operations** carefully: never assume uncommitted.

For conditional reserves:

- Two independent operations cannot both return `COMMITTED` on the same seat when the invariant is one holder and no valid release/expiry intervened.
- `REJECTED_ALREADY_HELD` is valid if a prior hold linearizes before it.
- If `RELEASE` or TTL expiry exists, include those operations in the history; otherwise counterexamples may be false positives.

### Never Rely Solely on Timestamps from Skewed Clocks

To guarantee non-overlap between clients, a **controller** can wait for write A's response before dispatching read B. That causal ordering beats comparing wall-clock timestamps across machines with unknown clock skew.

A linearizability checker searches for a sequential order respecting real-time bounds and object semantics. Passing **one history** does not prove all histories are bug-free.

## 25. Simulated Java Test Harness

The snippet below illustrates testing **at most one holder per seat**, decoupling backend adapters from history collection. This is a **test harness skeleton**, not production code for a NoSQL driver.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

interface SeatStore {
    // Returns COMMITTED, CONFLICT, UNAVAILABLE, or UNKNOWN.
    // Never returns COMMITTED without confirmed business commit.
    String reserve(
        String seatId, String holderId, String requestId
    ) throws Exception;
}

record Attempt(
    String clientId,
    String seatId,
    String result,
    long startedAtNanos,
    long finishedAtNanos
) {}

public final class PartitionScenarioDemo {
    public static List<Attempt> raceForSeat(
        SeatStore sideA, SeatStore sideBC
    ) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);

        try {
            Future<Attempt> a = pool.submit(() -> {
                start.await();
                long begin = System.nanoTime();
                String result;
                try {
                    result = sideA.reserve("LAB-A12", "U1", "R1");
                } catch (Exception error) {
                    result = "UNKNOWN";
                }
                return new Attempt(
                    "U1", "LAB-A12", result,
                    begin, System.nanoTime()
                );
            });

            Future<Attempt> b = pool.submit(() -> {
                start.await();
                long begin = System.nanoTime();
                String result;
                try {
                    result = sideBC.reserve("LAB-A12", "U2", "R2");
                } catch (Exception error) {
                    result = "UNKNOWN";
                }
                return new Attempt(
                    "U2", "LAB-A12", result,
                    begin, System.nanoTime()
                );
            });

            start.countDown();
            List<Attempt> attempts = new ArrayList<>();
            attempts.add(a.get());
            attempts.add(b.get());
            return attempts;
        } finally {
            pool.shutdown();
        }
    }
}
```

### Interpreting the Example Properly

- `SeatStore` is an illustrative interface; implementations must route one client to A and the other to B/C using **identical conditional reserve business logic**.
- No network-cutting commands live in the code. Fault injection runs externally in the lab environment.
- `UNKNOWN` requires querying status by `requestId`; **never treat it as definite failure**.
- `System.nanoTime()` measures elapsed time within one JVM, not wall-clock time across separate hosts.
- Racing two requests is useful, yet **proving a linearizability violation** requires logging complete commit, release/expiry, read, and non-overlap histories.
- If both return `COMMITTED` when the invariant forbids it, audit adapter correctness, ACK policies, and hidden mutations—do not simply shout "CAP was broken."

Production-like tests also require independent logging, timeouts, retry policies, repeated runs, network diagnostics, and fault checks.

## 26. Designing Business Invariants: Not Every Seat Needs One Global Lock

Some teams try to "solve CAP" by putting **one global lock around all seats**. That crushes throughput and creates needless bottlenecks.

### Use Ownership per Business Unit

If each seat belongs to a specific showtime, you can:

- Assign a **home shard/owner** to each `(showId, seatId)`.
- Use conditional writes/transactions at that owner so at most one reservation commits.
- Route requests to that owner or its majority.
- When the owner is unreachable, **refuse seat holds** while keeping catalogs/caches readable.

The invariant scope is **one seat/aggregate**—the entire product does not need one giant consensus group.

### Escrow for Divisible Resources

For divisible quantities, e.g., 100 vouchers:

```text
Total 100
Side A pre-allocated quota 30
Side BC pre-allocated quota 70
```

During partitions, each side issues vouchers **within its durably, exclusively allocated quota** without cross-side communication per claim. That is pre-allocated rights (escrow), not two sides dipping into one shared unpartitioned pool.

For **one unique seat**, you cannot split ownership into two valid halves. Match the model to **the operations and invariants**.

## 27. Reconciling C/A with Read-Your-Writes and UX

Client A submits an order and gets an ACK, then opens order history in another region:

```text
POST /orders -> COMMITTED v8 at source
GET /orders  -> read model v7
```

If history queries an eventual read model, that matches design—yet confuses users.

Mitigations:

- Return `orderId` and `version` in the ACK.
- Read from the authoritative source right after writes, or pass session tokens/watermarks to wait for catch-up.
- Display "syncing..." instead of "order does not exist."
- Poll briefly with a bounded fallback to source.
- Block financial or reservation decisions based on lagging projections.

### Never Treat "Eventual" as License for Unbounded Wrong Displays

Applications still need **convergence SLOs** and backlog monitoring:

```text
projectionLagSeconds
outboxOldestPendingAge
replicaAppliedVersion
reconciliationMismatchCount
timeoutRate
```

There is no automatic bound implied by the word eventual; lag can spike from broken connectors, prolonged partitions, or dropped events.

## 28. What to Observe to Diagnose a Scenario Accurately

| Telemetry Group | Signals | Question |
|---|---|---|
| **Topology** | Leader/primary, term/epoch, replica membership | Which side holds authority? |
| **Network** | Partition direction, packet loss, RPC timeouts, RTT | Who can reach whom? |
| **Quorum** | Responding members, commit index, CL success/failure | Did writes satisfy commit conditions? |
| **Client** | Invoke/complete, ACK type, `requestId`, retries | What was promised to users? |
| **Read path** | Serving node, region, primary/replica/cache | Which source did the read observe? |
| **Version** | Aggregate version, log position, authoritative timestamp | Seeing stale or newly committed copy? |
| **Failover** | Elections, rollbacks, rejoins, replica lag | Were any ACKed states lost/reverted? |
| **Consistency** | Histories and counterexamples | Is it linearizable? |
| **Availability** | Successful ops / valid requests per API | Which features stayed up? |
| **Durability** | Journals, fsync, rollbacks, restore checks | Do ACKed writes survive crashes? |
| **Recovery** | Reconciliation, conflicts, compensation | What needs repair post-reconnect? |

Never log raw tokens, sensitive payment data, or PII in test logs. Use synthetic IDs and proper access controls. A metric called `requests_successful` does not define **business correctness**.

## 29. Once the Partition Ends, What Still Needs Checking?

After connectivity returns, verify **both the source system and projections**:

1. **Leader/authority:** only the protocol-authorized group writes; no stale leader emits conflicting ACKs.
2. **Committed history:** strongly confirmed writes remain intact per contract.
3. **Tentative writes:** uncommitted local writes are discarded or reconciled per rules.
4. **Read behavior:** strong reads never return stale state after valid commits.
5. **Replica convergence:** followers catch up to matching versions/log positions.
6. **Client retries:** `requestId` produces zero duplicate reservations or charges.
7. **Search/caches:** read models sync without version regressions.
8. **Audits and compensation:** if weak ACKs caused conflicts, run customer remediation.
9. **SLOs:** measure failover time, error rates, recovery lag, and data loss.

**Recovery is not merely "all three nodes are green."** Business invariants and promises already sent to clients determine whether the system truly recovered cleanly.

## 30. Scenario-Based Decision Process

A repeatable workflow for new systems:

### Step 1 — State Business Invariants

For example: at most one confirmed holder per seat, zero double charges, or comments may appear slightly late.

### Step 2 — Choose Data Units

One item, one document, one partition, a multi-record transaction, or a cross-system workflow? Never extrapolate single-key guarantees to multi-key flows.

### Step 3 — Diagram Topology and Request Paths

Primary, replicas, datacenters/AZs/regions, client routes, search, caches, brokers. Identify failure domains and read/write authorities.

### Step 4 — Specify the Concrete Partition

Group A one node, Group B two nodes? Bidirectional or unidirectional cut? Where are clients? Which requests overlap?

### Step 5 — Lock Down API Contracts

For instance, `reserve` requires strong decisions; `preview` allows TTL-bounded staleness; `history` requires read-your-writes.

### Step 6 — Define System Responses

Return committed, conflict, unavailable, pending, or stale? What does each mean? Does ACK rely on majority or local state?

### Step 7 — Design Retries and Reconciliation

Idempotency, `expectedVersion`, lease fencing, conflict policies, compensation, and authoritative sources.

### Step 8 — Test and Measure

Histories with invoke/complete, fault injection, traces, client routes, and metrics; verify against exact version docs.

### Step 9 — Verify Post-Reconnect

Quorum/leader, ACKed data, reconciliation, caches/indexes, and business checks.

### Step 10 — Write Scoped Conclusions

Never write "we proved this system is CP." Write explicitly **which config, partition, operations, and observed outcomes** were verified.

## 31. Common Misconceptions

| Misconception | Why It Is Wrong | Sound Analysis |
|---|---|---|
| "Every database picks 2 of 3" | CAP tradeoffs focus on network splits | Describe partition and operation |
| "CP means the whole system goes offline when 1 node drops" | Majority can keep serving | Check which group holds quorum |
| "AP means every ACKed write is always preserved" | Merges, rollbacks, or compensation may occur | Check ACKs, replication, conflicts |
| "A means returning HTTP 503 counts" | The operation did not complete validly | Separate transport from functional availability |
| "C is ACID consistency" | CAP C is typically linearizability | State the formal model |
| "One dead node equals a 1\|2 partition" | Dead nodes take no requests; partitions keep both sides alive | Record the exact fault model |
| "Majority means every API is linearizable" | Reads, concurrent writes, and topology still matter | Check protocol and read paths |
| "Cassandra QUORUM is globally serializable" | CL/quorums do not build system-wide transactions | Check LWTs, partitions, transactions |
| "Redis primary ACK always survives failover" | Async replication has a write-loss window | Check persistence and failover |
| "Lagging GSI means the source is inconsistent" | Indexes are separate read paths | Separate source from projections |
| "Stale cache proves the database is eventual" | Caches have independent TTLs/invalidations | Trace end-to-end |
| "Last-write-wins protects exclusive seat holds" | May have confirmed two users already | Use authoritative CAS or escrow |
| "CRDTs enforce every business invariant" | Merges are bounded by operation algebra | Analyze invariants and escrow |
| "Testing partitions only needs ping" | RPCs can fail one-way, lag, or hit ACL blocks | Inject faults on real RPC paths |
| "Timeout means the write didn't commit" | ACK may drop after commit | Use idempotency and verification |
| "Healing network automatically fixes business data" | Conflicts or duplicate orders may remain | Reconcile and audit |
| "Reading CP/AP docs is enough" | Each option and API has distinct semantics | Test per version and topology |
| "Zero errors in 100 runs = CAP proof" | Tests never cover all possible histories | Scope conclusions to tested runs |

## 32. Practice Exercises

### Exercise 1 — Analyzing a 1|2 Partition

Three nodes A, B, C; A is leader, B/C are followers. Network splits A from B/C. Writes require a 2/3 majority. Client U1 sends writes to A; U2 sends writes to B/C. List all valid responses if the system enforces a single strong commit order.

### Exercise 2 — Detecting Stale Strong Reads

Group B/C commits `x=8` and ACKs. Afterward a read starts at A and returns `x=7`. If this read promises linearizability, is it a violation? If the API promises only "local cached read," how does the conclusion change?

### Exercise 3 — Violating Exclusivity with Local Writes

Two partitioned groups both confirm holding seat A12 for two different users. Upon healing, last-write-wins keeps one holder. Can those earlier two ACKs be called linearizable? What must be done for the user who lost the seat?

### Exercise 4 — What Does Availability Mean?

A reserve API returns HTTP 503 when lacking quorum while `/health` still returns HTTP 200. In what sense is the system still available? Why can you not cite `healthCheckUp=true` to claim reserve satisfies CAP availability?

### Exercise 5 — Ambiguous ACKs

U1 sends reserve with `requestId=R1`. The database commits, yet the response drops. U1 times out and retries with `R2`. What bug can occur? Design a safe retry flow and outcome-verification endpoint.

### Exercise 6 — Quorums Are Not Magic

RF=3, read consistency QUORUM, write consistency QUORUM. Explain the meaning of \(R+W>N\) and give at least three reasons this inequality alone does not prove global linearizability/serializability.

### Exercise 7 — Cassandra Two Modes

In a 1|2 partition, compare behaviors under `CL=ONE` vs. `CL=QUORUM`. If a seat-reservation API must prevent duplicate confirmations, is `ONE` enough? When are LWTs / conditional writes needed?

### Exercise 8 — MongoDB Majority and Rollback

Primary A ACKs a write at `w:1` and disconnects before replicating; B/C elect a new leader. What can happen to A's data when it rejoins? If clients require majority writes and strong reads, which configs must be inspected?

### Exercise 9 — Redis and Replicas

Redis primary ACKs `SET`; a replica hasn't received it yet and gets promoted on failover. What can happen to `GET` on the new primary? Why does `WAIT` alone not prove every write was durably fsynced across multiple nodes?

### Exercise 10 — Source vs. Search

Order source holds v8 while search index shows v7 due to a partition between CDC and search. Should this be treated as proof the source violated CAP C? Design an API showing "syncing" status and confirming orders from the source.

### Exercise 11 — PACELC and SLOs

An app reads nearby replicas for fast catalog browsing while sending seat holds to the authoritative region. Analyze tradeoffs during partitions and normal networks. List SLOs you must measure that CAP does not specify.

### Exercise 12 — Designing Fault Injection

Design a lab scenario:

- Three replicas A/B/C.
- 30-second partition A|BC.
- Two clients reaching each side.
- Log invoke/complete histories, results, routes, and versions.
- Heal network and reconcile.

List the steps, telemetry fields to save, and safeguards preventing production impact.

### Exercise 13 — Reconciliation

A multi-writer system ACKed both `seat=HELD_BY_U1` and `seat=HELD_BY_U2`. Post-merge keeps U2. Propose policies for compensation, auditing, notifications, refunds, and process fixes to prevent double confirmations.

### Exercise 14 — When to Use Escrow?

Compare holding **one unique seat** against issuing **100 quota-allocatable vouchers**. Which problem can pre-allocate regional rights to keep operating during partitions? Which conditions must hold so total issued never exceeds 100?

### Exercise 15 — Writing a Scoped Report

Write a 5–7 sentence conclusion for:

```text
Topology: 3 replicas, majority=2
Fault: A isolated from B/C
Operation 1: reserve(A12) on A -> UNAVAILABLE
Operation 2: reserve(A12) on B/C -> COMMITTED
Operation 3: catalog read on A -> cached 10s-old data
Recovery: replicas converge after rejoin
```

Do not use "the whole product is CP" or "the whole product is AP"; state clearly how the system protected invariants and where staleness was tolerated.

## 33. Checklist for Architecture Design and Incident Reviews

1. **Have business invariants been identified?** Exclusive hold, bounded count, or mergeable data?
2. **Has the guarantee unit been chosen?** Key, document, partition, transaction, or workflow?
3. **Are topology and request paths mapped?** Nodes, replicas, leaders, AZs/regions, and client routes?
4. **Is the fault described accurately?** Unidirectional/bidirectional, packet loss, delay, surviving nodes?
5. **Are read/write modes and ACKs explicit?** Majority, local, journal, conditional writes?
6. **Are APIs separated?** Reserve, strong read, preview, cache, analytics?
7. **Are non-quorum responses specified?** Unavailable, timeout, pending, or labeled stale?
8. **Are timeouts and duplicate retries guarded?** Stable request IDs and idempotency?
9. **Are histories tested?** Invoke/complete, concurrent operations, non-overlap, versions?
10. **Are failovers and old leaders tested?** No conflicting ACKs after re-election?
11. **Is post-partition reconciliation defined?** Conflicts, tombstones, outboxes, caches, and indexes?
12. **Are consistency, durability, and availability SLOs kept distinct?**
13. **Are latency and availability measured per operation?**
14. **Are exact version/API/topology docs cited?**
15. **Are conclusions strictly scoped to what was tested?**

## 34. Summary

To understand CAP in NoSQL, **a concrete network partition diagram and request history** beat every table labeling products "CP database" or "AP database."

With three nodes A/B/C split `A | BC`:

- An **exclusive seat-hold** requiring reliable commit authority may be rejected at A when quorum is missing, while group B/C continues once election/commit conditions are met.
- A **local read** at A may still return stale data if the contract allows it, yet must never masquerade as a strong read after a newer write committed at B/C.
- If both sides **confirm independent writes** during a partition, intake availability may rise at the cost of conflict resolution; final convergence does not undo invalid business promises already emitted.
- **Read paths, write concerns, consistency levels, sessions, failovers, and topologies** govern each operation's behavior—never a brand label.
- **CAP does not replace** analyzing durability, transaction isolation, PACELC, latency SLOs, idempotency, or recovery.

Instead of asking "is this database CP or AP?", ask:

> "In this specific partition, **which client calls which operation against which node group**, what **ACK** may the operation return, how **stale** may reads be, and **which business invariants must still hold** after the network reconnects?"

Answering those questions—and verifying them with **histories, fault injection, and exact API documentation**—gives you a solid foundation for building NoSQL systems that are both **business-correct** and **sufficiently available** under real network faults.
