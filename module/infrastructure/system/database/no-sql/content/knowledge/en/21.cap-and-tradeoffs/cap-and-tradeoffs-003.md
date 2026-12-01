# Network Partition Scenarios and Choosing to Wait, Reject, or Accept Requests

## 1. When the Network Splits in Two, What Must the Application Decide?

A distributed NoSQL system typically has multiple nodes storing replicas or partitions of data. Under normal conditions, nodes communicate to serve queries, maintain replicas, confirm transactions, and elect leaders. However, when network links between nodes are disrupted, the same API may have to decide whether to:

- **Wait:** wait for sufficient replicas/quorum/leader or for the network to recover before confirming.
- **Reject:** return a controlled error instead of executing an operation whose correctness cannot be protected.
- **Accept:** take the request immediately on the connected part of the system, possibly returning stale data or storing a tentative change for later reconciliation.

No single choice fits all data. Incrementing a "like" count differs from selling the last ticket; an offline note differs from debiting money; a search result that updates slightly late differs from granting administrator privileges.

In this lesson, a **network partition** is a situation in which some components cannot exchange information in a timely manner with others, even though they can still continue running and receiving user requests. The business question is: **when shared state cannot be confirmed, what is the API allowed to promise the caller?**

This lesson belongs to the **Database No SQL** topic, chapter **CAP and Tradeoffs**. The focus is not merely memorizing the three letters C, A, and P, but **designing concrete request behavior during a network partition**: how long to wait, how to reject, when to accept tentatively, and how to recover state once the network reconnects.

### Learning Objectives

After this lesson, you will be able to:

1. Describe a network partition and distinguish it from node crashes, high latency, and client-to-service disconnections.
2. Accurately state the CAP tradeoff within the consistency and availability scope addressed by the theorem.
3. Explain why "pick 2 out of 3" is a misleading phrasing.
4. Analyze the three policies—**wait**, **reject**, and **accept**—in the same scenario.
5. Define the differences between **accepted**, **pending**, **committed**, **visible**, and **durable**.
6. Choose policies based on business invariants rather than a database's "CP" or "AP" label.
7. Understand quorums, leaders, session consistency, tentative writes, conflict resolution, and reconciliation.
8. Design clear APIs, retries, idempotency, timeouts, and states during partitions.
9. Analyze the relevant capabilities in MongoDB, Cassandra, DynamoDB, Redis, and etcd.
10. Build a network partition test suite measuring both availability and correctness.

## 2. Baseline Scenario: Three Replicas Split into Two Groups

Suppose a resource's data is stored across three replicas:

```text
Before failure:

         +-----+
         |  A  |
         +-----+
          /   \
         /     \
      +-----+--+-----+
      |  B  |  |  C  |
      +-----+  +-----+

Nodes can communicate with one another.
```

Then connectivity between A and B/C breaks:

```mermaid
flowchart LR
    CA["Region A Client"] --> A["Replica A"]
    CB["Region B Client"] --> B["Replica B"]
    B <--> C["Replica C"]
    A -.- X["Cannot reach B/C"]
    X -.- B
```

This illustrates a **1-node vs. 2-node** partition:

- A is alive and still receives requests from clients that can reach A.
- B and C are alive and can still communicate with each other.
- A cannot immediately determine whether B/C crashed or only lost network connectivity.
- B/C also may not be able to distinguish whether A crashed, is lagging, or is isolated.
- The two groups may hold **copies of the data from different points in time**.

For simplicity, assume these three replicas make up the entire replica set for the same key/aggregate. In real systems, data may be sharded across multiple quorum groups and proxy tiers, causing the same partition event to affect different keys differently.

### 2.1. Why Is This Model Difficult?

Initially:

```json
{
  "sku": "BK-01",
  "available": 1,
  "version": 10
}
```

A client in Region A wants to order one item. A client in Region B also wants to order the same item.

If both groups **confirm the order successfully** without coordination or pre-allocated selling rights, the system can sell two units when only one actually exists. If one group **rejects**, at least one customer sees an error. If the system **waits**, latency spikes and may exceed the request deadline.

**The tradeoff happens in the API response itself and the validity of the resulting state**, not merely in whether the database accepts TCP connections.

### 2.2. A Live Replica Does Not Mean Requests Can Succeed

A single node still has CPU, RAM, disk, and an HTTP listener, yet if the write policy requires a majority of three replicas, the isolated node may not qualify to commit. A node being "healthy" from the OS perspective does not mean a business operation satisfies the agreed contract.

## 3. What Does CAP State Precisely?

CAP describes the tradeoff among specifically defined properties in a partitioned network environment.

### 3.1. Consistency in CAP

In the formulation commonly applied to storage systems, **C** relates to *single-copy consistency*, usually understood under the **linearizability** model: completed operations can be ordered as if there were a single copy of the data, while respecting the real-time order of non-overlapping operations.

Example:

```text
T1: Client 1 writes x=7 and receives a successful ACK.
T2: Client 2 starts reading x after T1 completes.
```

If linearizable reads/writes are required for that key, T2 must not return an older value prior to x=7, assuming no newer valid write changed the value.

Linearizability does not mean a multi-record ACID transaction, nor does it mean the entire application shares a single snapshot across all services.

### 3.2. Availability in CAP

**A** at the CAP model level is the property that every request sent to a non-failing node receives a valid response—not simply returning any arbitrary error and counting the operation as successful. Formal definitions of time and system bounds depend on the model being analyzed.

Key points:

- An API returning `503 Service Unavailable` may behave **correctly from a business standpoint** when choosing fail-closed, yet that response cannot be used to claim the operation remains available in the CAP sense.
- A load balancer always returning HTTP 200 with a "maintenance" page does not make the data available.
- A node that merely enqueues a command and promises to process it later **does not complete the write** under the original contract.
- Availability in CAP is **not** an SLA metric like "99.99% uptime" and does not directly specify a latency bound.

### 3.3. Partition Tolerance

**P** concerns a system's ability to keep operating under communication disruptions between components. A network partition does not mean only "a completely severed cable"; extreme latency or dropped/delayed packets can prevent nodes from exchanging information within the required time.

In any system over a network that is not unconditionally reliable, partitions are part of the failure model to account for—not an option you toggle like a feature flag.

### 3.4. "Pick Two Out of Three" Is an Imprecise Phrasing

Saying "choose CA, CP, or AP" misleads learners into thinking P can be excluded through configuration. In a real distributed system, **when a partition actually happens**, a protocol preserving strong single-copy consistency must be able to **leave some requests incomplete**, whereas a protocol allowing all sides to keep completing requests may have to accept divergent states.

This does NOT mean:

- A CP database is always unavailable on every node at all times.
- An AP database has zero consistency guarantees.
- A system must pick the same policy for every collection and every operation.
- A system configured as "CP" has no latency, timeout, or failover issues.
- A stale read and an invariant-breaking write carry the same level of risk.

**CAP is a tool for explaining the limits of a set of guarantees during partitions, not a database ranking table.**

## 4. Why Does a Timeout Not Prove a Node Crashed?

In an asynchronous system, when A sends an RPC to B and receives no reply, several possibilities exist:

1. B crashed.
2. B is alive, but the A→B network link is broken.
3. The request reached B, but the B→A response was lost.
4. B is in a GC pause or overloaded.
5. The request sat in a network queue for too long.
6. B committed, but the acknowledgment to A was lost.
7. B lacks quorum or is in the middle of a leader election.

A only observes **no timely response**; it cannot automatically tell the cause.

### 4.1. A Timeout Is a Policy Decision, Not Absolute Truth

Example:

```text
Client deadline:       2 seconds
RPC timeout:           700 ms
Replica retry budget:  2 attempts
```

If insufficient time remains to collect ACKs, the server must decide whether to return an error, keep the request waiting, or fall back to a reduced-guarantee path.

Do not treat a 700 ms timeout as proof that the operation **was not committed**. The packet may have arrived and been applied while only the ACK was lost.

### 4.2. Network Partitions Can Be Asymmetric

A can send to B while B cannot reply to A, or only one direction fails. Some clients may still reach the leader while others cannot. Thus you must measure **reachability from a specific vantage point**, rather than simply declaring "the whole cluster is down" when one subnet is isolated.

## 5. Three Policies: Wait, Reject, or Accept

Returning to the A | B,C partition, where the majority of three nodes is two.

| Policy | Behavior at Isolated A | Benefit | Risk / Cost |
|---|---|---|---|
| **Wait** | Wait for quorum/leader connectivity to recover | Can uphold strong contract if committing only when qualified | Latency, queuing, timeouts, budget exhaustion |
| **Reject** | Return unable to commit on side A | Avoids confirming unverified conditions | Reduced availability for clients reaching only A |
| **Accept** | Serve read/write locally at A per protocol, possibly tentatively | Keeps serving local requests | Stale data, conflicts, merges, potential invariant loss |

"Accept" must be stated precisely: **accepted into a queue**, **tentatively accepted**, **applied locally**, or **committed under contract** are distinct states.

### 5.1. Decision Flow

```mermaid
flowchart TD
    A["Request during partition"] --> B{"Invariant requires linearizable/serializable commit?"}
    B -->|Yes| C{"Valid quorum/authority reachable?"}
    C -->|Yes| D["Execute conditional write/transaction and ACK per contract"]
    C -->|No| E{"Remaining time within deadline?"}
    E -->|Yes| F["Bounded wait; controlled retry/reroute"]
    E -->|No| G["Reject or return UNKNOWN if commit uncertain"]
    B -->|No| H{"Tentative/offline operation allowed?"}
    H -->|Yes| I["Durably queue/accept pending; reconcile later"]
    H -->|No| G
    F --> C
```

This diagram is a design guide. In practice, **a request may have committed before timing out**, so missing ACKs require reconciliation by operation ID rather than assuming rejection means never executed.

## 6. Option 1 — Wait to Preserve Consistency Conditions

Suppose inventory must not be oversold beyond available stock. An isolated node cannot prove no one else sold the last unit, so the application may **wait for quorum to return**.

### 6.1. Timeline

```text
t=0ms   Client sends order to node A.
t=30ms  A needs majority but cannot reach B/C.
t=200ms A waits/retries connection.
t=800ms Still no quorum.
t=1000ms Deadline nearly exhausted.
t=1200ms A returns temporary error or unknown status as appropriate.
```

If the partition heals within budget, the request can complete. Otherwise, it waits too long or times out.

### 6.2. Bounded Waiting

Never hold HTTP sockets and locks indefinitely just for the goal of "never rejecting." Design:

- End-to-end deadline per operation.
- Per-attempt RPC timeouts when contacting replicas.
- Retry budget and backoff with jitter.
- Circuit breakers or admission control when quorum is genuinely unavailable.
- Cancellation if the client disconnects and the operation can still abort cleanly.
- Status tracking on client timeout, especially when commit may have occurred.
- Queue limits to prevent unbounded memory growth.

Waiting is a **latency policy** that lets the server defer a decision. Once the deadline expires without committing, there must be a **clear contract**: fail-closed or durably persisted pending state.

### 6.3. Waiting Does Not Create Consistency if the Implementation Allows Uncoordinated Writes

If the server simply waits 500 ms and then fires a blind PUT to one replica, that does not make the write linearizable. What matters is the **commit protocol**: leader/quorum/transaction/conditional updates matching the required guarantees.

### 6.4. Waiting Can Make Things Worse

During a partition, thousands of waiting requests can hold onto:

- Thread and connection pools.
- Session and transaction memory.
- Locks and snapshots.
- Internal queues.
- Retry traffic.

When the network recovers, thousands of simultaneous retries can trigger a "thundering herd." You need jitter, bounded concurrency, and backpressure.

### 6.5. When Should You Wait?

- Recovery is likely within the request deadline.
- The operation is critical and users tolerate higher latency.
- Concurrency is bounded via admission control.
- The service can still verify commit status before returning.
- The invariant forbids confirming without quorum, while UX prefers retrying briefly within a sensible budget.

Waiting past the deadline without reporting status is poor availability engineering.

## 7. Option 2 — Reject to Protect Invariants

If A cannot prove commit authority, it can return an explicit error:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/json

{
  "error": "QUORUM_UNAVAILABLE",
  "operationId": "RESERVE-R42",
  "retryable": true,
  "message": "Unable to confirm order at this time"
}
```

This example applies only when the server knows **the operation has not committed** and rejects before initiating side effects. If the request was already sent into a transaction and the ACK was lost, do not assert with certainty that it did not commit.

### 7.1. Why Can Rejecting Be the Right Choice?

For the last ticket, confirming two "successful" orders and canceling one later may violate contracts or harm users. Returning a temporary error while upholding the invariant can be far better.

Similarly:

- Money transfers.
- Granting admin privileges.
- Redeeming a single-use coupon.
- Reserving an exclusive calendar slot.
- Updating ledger state.
- Issuing capped tokens/quotas.

### 7.2. Not Every Rejection Is a 503

| Situation | Typical HTTP Status Considered | Meaning |
|---|---|---|
| No quorum before execution | `503 Service Unavailable` | Temporarily unable to serve per contract |
| Gateway timeout after forwarding | `504 Gateway Timeout` | Does not prove operation failed to commit |
| Verified business conflict | `409 Conflict` | Business condition or version mismatch |
| Server overload / rate limit | `429 Too Many Requests` | Not synonymous with a network partition |
| Client timeout | Not necessarily any response | Client must reconcile via operation ID |
| Command durably accepted for later processing | `202 Accepted` | Business outcome not yet confirmed |
| Write committed | `200/201` per API | Commitment completed per contract |

Never return `200 OK` with `"status":"PENDING"` and describe it as "order successfully placed" if the business transaction has not actually committed. If you choose a success response for *command intake*, endpoint naming and documentation must reflect that.

### 7.3. Fail Closed and Degraded Reads

An application can reject **critical writes** while still permitting low-risk reads labeled as potentially stale.

For instance, a product page keeps showing cached images and descriptions while refusing to confirm the last unit of inventory in an isolated region. That is **per-operation degraded mode**, not a single CAP label for the entire site.

## 8. Option 3 — Accept Requests Despite Divergence

For data that can converge, a partition side may keep accepting local writes:

```text
Partition A: add comment C1.
Partition B,C: add comment C2.
When network heals: sync C1, C2.
```

If the application assigns unique identifiers and valid merge rules, both independent comments can coexist after reconciliation.

### 8.1. Acceptance Has Multiple Levels

| State | What Happened? | What Can Be Promised? |
|---|---|---|
| `RECEIVED` | Request reached the process | Not guaranteed to survive a crash |
| `QUEUED_DURABLY` | Command persisted to queue/log at chosen durability | Can be processed later; not yet a business commit |
| `APPLIED_LOCALLY` | Mutation updated local replica | May need reconciliation with other replicas |
| `PENDING_RECONCILIATION` | Tentative outcome awaiting conflict verification | Must not be labeled confirmed under strong rules |
| `COMMITTED` | Formal commit condition satisfied | Safe to ACK per contract |
| `REJECTED_AFTER_REVIEW` | Tentative request rejected during reconciliation | Must notify/compensate |
| `CONFLICTED` | Needs intervention or resolution policy | Do not mask conflicts with arbitrary outcomes |

The word "accepted" in HTTP `202` does not automatically guarantee durability or completion. The server must state how durably it was stored, how retries work, and whether it can still be rejected after reconciliation.

### 8.2. Offline-First API Example

```http
POST /v1/notes/commands
Idempotency-Key: cmd-881
Content-Type: application/json

{
  "noteId": "N42",
  "operation": "appendText",
  "text": "Offline note"
}
```

Response once the command is **durably stored in a local queue**:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/cmd-881
Content-Type: application/json

{
  "operationId": "cmd-881",
  "status": "PENDING_SYNC",
  "committed": false,
  "mayConflict": true
}
```

After connectivity recovers:

```http
GET /v1/operations/cmd-881
```

```json
{
  "operationId": "cmd-881",
  "status": "APPLIED",
  "committed": true,
  "resultVersion": 19
}
```

This example assumes a **durable sync pipeline** and a queryable operation-status record. If the queue lives only in process memory, you need a weaker response/contract.

### 8.3. Accepting in an Isolated Region Is Not Automatically CAP AP

An API can return `202 PENDING` without executing the write under its original semantics; that **changes the contract** to "accept command for later processing" rather than necessarily completing the CAP operation.

Likewise, a node returning stale cached data may improve UX without satisfying a linearizable read contract. When designing, state explicitly **which operations are complete** and which remain pending.

### 8.4. Who Resolves Conflicts?

A system may use:

- Automatic merge with well-defined semantics.
- CRDTs suited to the allowed operations.
- Last-write-wins, if losing an update is acceptable.
- A business state machine picking an outcome.
- Manual review queues.
- Compensation/refunds when irreversible effects occurred.
- An authority confirming the final version.

**"Eventual consistency" does not specify how merges work.** It describes conditional convergence; choosing the final value depends on protocol and business rules.

## 9. Quorum: Why Can a 2-Node Side Still Commit?

With three replicas and a majority quorum:

\[
N = 3,\qquad Q = \lfloor N/2\rfloor +1 =2
\]

If A is isolated, group B,C has two nodes and can continue majority-requiring operations, **provided leader/term and corresponding protocol conditions hold**. A has only one node and lacks a majority.

```text
Partition A:        1/3 replicas -> cannot commit majority.
Partition B + C:    2/3 replicas -> can commit majority.
```

### 9.1. Quorum Intersection

Any two majority subsets of the same three-replica set always share at least one node:

```text
{A,B} and {B,C} intersect at B
{A,C} and {B,C} intersect at C
```

Intersection helps a consensus protocol build ordering/log/commit guarantees alongside election terms, log matching, persistence, and appropriate read/write rules.

**Quorum intersection is an essential building block, not the entire proof of linearizability.**

### 9.2. The R + W > N Quorum Read/Write Formula

In a simple quorum read/write model, if:

- \(N\): number of replicas;
- \(R\): number of replicas participating in a read;
- \(W\): number of replicas required to confirm a write;

then the condition:

\[
R + W > N
\]

ensures read and write sets overlap (given a stable replica set and proper quorum selection).

Example:

\[
N=3,\ R=2,\ W=2 \Rightarrow R+W=4>3
\]

However, **this condition alone does not prove linearizability**. You must also account for version ordering, concurrent writes, conflict resolution, sloppy quorums, hinted handoff, failed reads, repair, membership changes, and product guarantees.

### 9.3. What Happens When Increasing W?

| Conceptual Config | Write Availability When Replica Lost | Discussion |
|---|---|---|
| `W=1` | Can write with fewer replicas | Easier to continue, but risk of staleness/conflicts/lost ACKs depending on protocol |
| `W=2, N=3` | Needs two replicas | A single isolated node usually cannot satisfy |
| `W=3, N=3` | Needs all three | Losing one node can block writes |
| Majority consensus | Needs quorum by membership/term | Not merely counting arbitrary ACKs |

In real systems, consistency level names, replica selection, and failure domain calculations vary. Do not force this table onto every NoSQL product as if all of them expose independent \(R,W,N\) parameters.

### 9.4. Larger Quorums Do Not Unconditionally Make App Logic Correct

A "read stock=1 then INSERT order" flow across two concurrent requests can still oversell without a conditional decrement or transaction, even when each read queries a strong quorum.

**Replica consistency** and **business atomicity/isolation** are distinct guarantees.

## 10. Leader, Minority, and Failover

In a system with an elected leader/primary:

- A valid leader may still need to contact a quorum to commit.
- When the leader is isolated from the majority, it must stop accepting committed writes.
- The majority can elect a new leader after an election timeout.
- Clients still able to reach the old leader must see writes rejected or timed out.
- Reads from followers can be stale unless using a sufficiently strong read protocol.

### 10.1. Example: Leader A Loses Majority

```text
T0  A is leader; B,C are followers.
T1  A is isolated from B,C.
T2  A might briefly still believe it is leader.
T3  B,C elect a new leader per protocol.
T4  B or C accepts new writes.
T5  A reconnects and must recognize the newer term/epoch.
```

A sound consensus protocol must never allow two leaders in different terms to commit conflicting logs under the same strong commit guarantee. Yet **side effects in systems outside consensus** still require guards or fencing if an old leader can send delayed requests.

### 10.2. Never Treat DNS/Routing as Proof of Leadership

A load balancer might route clients to A after A already lost its majority. An API must not rely on "requests are reaching my server" to confirm writes. Commit authority must be verified through the leader/quorum protocol.

### 10.3. Rerouting Can Rescue Availability

A client in Region A cannot reach B/C, yet another proxy still has a path to the majority; traffic can be rerouted over that working path to keep serving.

Therefore you cannot say "partition = nobody can use the service." **Topology and request entry points** determine which customers are affected.

## 11. Business-Driven Decision Matrix

| Operation | Key Invariant / UX | Partition: Options Typically Evaluated |
|---|---|---|
| View product description | Reads can be stale within bounded time | Accept labeled cached/local read |
| View reference stock count | Can be stale, but not used to decide orders | Accept stale read with warning |
| Confirm buying last ticket | No double-booking | Bounded wait, then reject if safe commit impossible |
| Transfer money | No double debit, accurate ledger | Explicit reject/pending; never fake success without commit |
| Increment like count | Can converge / reconcile | Accept operation and merge appropriately |
| Add independent comment | Do not lose valid content | Accept locally, sync and deduplicate |
| Edit same paragraph | Content conflict | Accept pending with version/merge/UX resolution |
| Update shopping cart | Do not lose user edits | CRDT or item-level semantic merge |
| Claim single-use coupon | Strong uniqueness | Conditional claim at authority; wait/reject |
| Record telemetry | Do not drop points; lag acceptable | Append to durable local queue, sync later |
| Grant admin access | Never mis-grant or miss revocation | Fail closed; require authoritative policy |
| Read historical report | Staleness acceptable | Serve timestamped snapshot |
| Update global inventory | Do not exceed global quota | Quorum/conditional write, or regional escrow quota |
| View post feed | Feed may temporarily miss new posts | Local/stale read with refresh |
| Delete personal data | Must execute and not resurrect from old replicas | Tombstone/ledger and lifecycle-aware reconciliation |

This table suggests **questions to ask**, not automated rules. Legal requirements, domain constraints, product agreements, and real risks may lead to different choices.

## 12. Case Study: The Last Ticket

Suppose one ticket remains for an event:

```json
{
  "eventId": "EV-42",
  "availableSeats": 1,
  "version": 17
}
```

A partition separates Region A from the B,C majority. Customers in A and B order simultaneously.

### 12.1. Allowing Independent Commits on Both Sides

A sees 1 left, and B,C see 1 left. If both groups confirm success:

```text
Order A: CONFIRMED
Order B: CONFIRMED
Seats actually available: 1
```

No automatic merge makes both confirmations valid. Keeping one order and canceling the other is a **consequential compensation process**, not something a CRDT can magically fix for every business contract.

### 12.2. Waiting/Rejecting on the Minority Side

A lacks quorum and does not confirm. A can:

- Wait within a short deadline.
- Reroute if a path to the majority exists.
- Return `503` when known uncommitted.
- Let the customer create a **reservation intent** in state `PENDING` without claiming the seat is held.

B,C hold quorum and can use a conditional decrement to allocate the ticket, provided the DB protocol upholds the needed guarantees.

### 12.3. Using Quota/Escrow When Multiple Regions Must Keep Serving

If there are 100 tickets, you can allocate:

```text
Region A: up to 35 tickets
Region B: up to 40 tickets
Region C: up to 25 tickets
Total allocation = 100
```

During a partition, each region issues tickets **only within its granted quota**. This turns a global invariant into bounded regional ownership; it requires a reliable protocol when reallocating/transferring quota to avoid spending the same allocation twice.

If only one ticket remains and it was not allocated to Region A, Region A cannot confirm that ticket on its own while promising zero overselling.

## 13. Case Study: Comments and Likes

Suppose two users add comments in separate network partitions:

```text
A: INSERT comment C101
B: INSERT comment C102
```

If each comment has a stable ID and operations replay idempotently, both records can coexist after sync.

### 13.1. Not Every "Social Write" Merges Automatically

A command `likes = 100` from A and `likes = 101` from B can overwrite each other, losing an increment. If exact post-convergence like totals are required, you need **commutative operations** or an appropriate CRDT/counter.

### 13.2. Additional Requirements

- Every action carries an operation ID for deduplication.
- Comment display ordering follows contract (client timestamps are not necessarily commit order).
- Comment deletion requires tombstones/versions so offline replicas do not resurrect it.
- Access control and moderation apply during sync.
- Enforcing one-like-per-user requires natural keys or clear set semantics.

**Tolerating delayed convergence for like counts does not mean tolerating duplicate likes, unauthorized actions, or double charging.**

## 14. CRDTs and Convergent Operations

**Conflict-Free Replicated Data Types (CRDTs)** are a family of data structures/operations whose merge rules guarantee replicas converge under defined conditions. They help when you want writes to proceed during partitions without constant coordination.

### 14.1. Counter

Instead of two nodes writing a single total `likes=101`, you can use a counter with per-replica/actor components merged by appropriate rules.

An illustrative G-counter:

```json
{
  "A": 4,
  "B": 7,
  "C": 2
}
```

Total value:

\[
value = 4+7+2 = 13
\]

If A offline increments component A from 4 to 5 and B increments component B from 7 to 8, both changes converge via a **per-component max merge**, yielding a sum of 15.

This illustrates a state-based G-counter where components only increase. Never apply this merge directly to **globally bounded inventory**, since two regions incrementing sales concurrently can exceed capacity.

### 14.2. PN-Counter

A PN-counter represents increments and decrements using two grow-only components, yet convergence alone does not preserve a non-negative balance invariant across regions. If two regions deduct from a shared balance, the merged result can go negative.

### 14.3. Set with Add/Remove

A naive grow-only set runs into trouble if:

```text
A: remove user U
B: add user U
```

When the network recovers, you must define add-wins, remove-wins, observed-remove, or other semantics. OR-Sets and similar CRDTs specify exact rules for concurrent add/remove, yet **they do not enforce security policies on their own**.

If a user's access was revoked, letting an offline replica re-add them may be unacceptable. You need authoritative authorization and tombstone/revocation protocols.

### 14.4. Do Not Treat CRDTs as a Cure-All for Every Invariant

CRDTs help operations merge cleanly without breaking business contracts upon convergence. However, invariants such as **unique usernames**, **no overselling**, **no double charges**, and **at least one on-call doctor** require coordination, pre-allocated rights, or redesigned models.

Distinguish **state convergence** from **validity of all intermediate states and confirmed side effects**.

## 15. Last-Write-Wins: Simple, Yet Can Lose Data

A common strategy picks the "newest" value by timestamp/version and discards the rest.

Suppose:

```text
A: set shippingAddress = "Ha Noi"
B: set shippingAddress = "Da Nang"
```

If both updates occur in different partitions, last-write-wins (LWW) picks one value during reconciliation, **causing the other update to vanish**.

### 15.1. Clocks Are Not a Perfect Total Order

Wall-clock timestamps across two regions suffer from:

- Clock skew.
- Timestamp resolution limits.
- Ties between two updates at the same timestamp.
- NTP adjustments.
- Delayed event arrival.
- Real operation causality not being inferable from timestamps alone.

Hybrid logical clocks (HLCs) or version vectors can aid causal ordering within a specific protocol, yet they still do not decide the business question "which address is right?"

### 15.2. When Is LWW Acceptable?

If a document only tracks "latest UI state" and dropping a concurrent edit is fine, LWW can work once product accepts the tradeoff.

For ledgers, inventory, permission removals, payment logs, or collaborative user-authored content, silently dropping an update by timestamp can be dangerous.

### 15.3. Never Hide Conflicts Behind Fake Outcomes

If both sides already promised "confirmed," a merge picking side B does not make side A's promise true. You must run compensations and notify affected users, or prevent issuing conflicting promises in the first place.

## 16. Reads During Partitions: Staleness Is a Contract

Reads also have three options:

- **Wait:** wait until data is verified at the desired consistency level.
- **Reject:** refuse to return data if freshness/correctness cannot be proven.
- **Accept:** return a potentially stale local copy with confidence metadata.

### 16.1. Linearizable Read

If a client received an ACK for writing x=7 before another client started reading, a linearizable read must observe that value or a newer valid one.

An isolated replica might not know about recent writes and thus cannot certify its local data as latest. It may have to **wait or refuse to succeed** per contract.

### 16.2. Read-Your-Writes

A user updates their profile in Region A, then reads in Region B. If Replica B has not received the update, the user may see their old name.

Options to consider:

- Session stickiness to a replica that already saw the write.
- Session/version tokens allowing readers to wait until a minimum version arrives.
- Reading from the authoritative/leader path.
- Optimistic UI updates marked as pending.

This is a **session consistency** guarantee, not global linearizability.

### 16.3. Monotonic Reads

A user reads version 20, then a subsequent query hits a lagging replica and returns version 18. A session token can prevent "reading backward in time" if the server enforces a minimum version or rejects until caught up.

### 16.4. Labeled Stale Reads

An API can return:

```json
{
  "items": [
    { "id": "P1", "title": "Sample Product" }
  ],
  "consistency": "STALE_POSSIBLE",
  "lastKnownUpdateAt": "2026-11-14T10:10:00Z",
  "refreshAvailable": false
}
```

**Never use a local wall-clock timestamp as exact proof of staleness** unless the system tracks reliable watermarks/commit timestamps. Metadata must reflect only facts the system truly knows.

### 16.5. Permissions and Security Should Not Rely on Stale Replicas

If a user's admin role is revoked on the majority side while an isolated replica continues granting access to sensitive data, serving stale policy state can leak data.

Eventual reads appropriate for **low-sensitivity content** cannot be blindly applied to **authorization decisions**. Security-sensitive checks should fail closed or verify against an authoritative source.

## 17. Writes During Partitions: Pending States and Commits

A write flow can be broken down as:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PENDING_DURABLE: persist command
    RECEIVED --> REJECTED: ineligible to accept
    PENDING_DURABLE --> VALIDATING: quorum/authority restored
    VALIDATING --> COMMITTED: checks pass and committed
    VALIDATING --> CONFLICTED: conflict / invariant failed
    CONFLICTED --> COMPENSATED: allowed side effects rolled back
    CONFLICTED --> MANUAL_REVIEW: cannot auto-merge
    COMMITTED --> [*]
    REJECTED --> [*]
    COMPENSATED --> [*]
```

### 17.1. Received != Committed

If an API persists a request to a durable local queue without quorum, it can return `202 Accepted` with `PENDING`. Never return `ORDER_CONFIRMED` if it could still be rejected once inventory is checked.

### 17.2. Keep Request IDs Stable

A client retrying after timeout can create duplicates. Use:

```json
{
  "requestId": "R42",
  "resourceId": "EV-42",
  "action": "RESERVE_SEAT",
  "quantity": 1
}
```

The ledger/queue must track both request ID and payload fingerprint. If a retry reuses the same ID with a different payload, return a conflict rather than creating a new intent.

### 17.3. Unknown Commit Is Not Rejected

Suppose:

```text
Client -> service -> DB transaction.
DB commits successfully.
ACK lost before reaching service.
Service times out.
```

The service does not know whether the transaction committed. If it tells the client "definitely rejected" and the client retries with a new ID, duplicates occur. Instead:

- Use an operation ID.
- Query status over a sufficiently consistent read path.
- Continue idempotent retries per protocol.
- Return an explicit unknown/pending status if unverified.
- Never promise "not charged" without proof.

## 18. PACELC: Tradeoffs Exist Even Without Partitions

CAP highlights partitions. Yet most of the time the network is healthy, and the system still chooses between:

- Strong consistency, typically adding coordination/round trips.
- Lower latency via nearby replicas, caches, or local reads with bounded staleness.

A common mental model is **PACELC**:

- **P:** during a Partition, trade off Availability vs. Consistency per chosen guarantees.
- **E:** Else (no partition), trade off Latency vs. Consistency.

### 18.1. Multi-Region Example

A user in Vietnam queries data whose leader/authority lives in a distant region:

- Reading from a nearby replica gives low latency but stale data.
- Reading from the authoritative/consensus path incurs a distant round trip.
- During a WAN partition, the strong read path may fail to complete.

PACELC reminds us that even with zero failures, latency vs. consistency remains a product decision.

### 18.2. Do Not Use PACELC to Permanently Label Every API

One database can let each read specify a different consistency level. One application can use strong consistency for wallets, eventual for feeds, and cached reads for catalogs. Thus a single product has multiple **read/write paths with distinct guarantees**.

## 19. Different NoSQL Systems React Differently

You cannot deduce all behaviors across all versions/deployments from a single "CP" or "AP" sticker. Examine replication type, APIs, consistency levels, indexes, multi-region setups, and specific network conditions.

### 19.1. MongoDB Replica Set

A MongoDB replica set has a primary and secondaries; elections/quorums determine the primary per protocol. Key parameters include:

- `writeConcern`: write ACK requirement, such as configured majority.
- `readConcern`: read guarantees per mode.
- `readPreference`: routing reads to primary or secondaries.
- Transactions: have specific scopes, isolation semantics, and limits.
- Retryable writes and sessions: help handle certain transient errors, though apps still need business idempotency.

Example majority write:

```javascript
db.orders.insertOne(
  {
    _id: "O-42",
    tenantId: "t17",
    status: "PENDING"
  },
  {
    writeConcern: { w: "majority", wtimeout: 2000 }
  }
);
```

This illustrative command requests majority acknowledgment. When the primary cannot reach enough members, the write may miss the majority ACK within the deadline, or the primary may step down. On an ambiguous timeout, **never assume the record definitely does not exist**.

Choosing a weaker write concern may ACK earlier per contract, yet durability/rollback risks on failover differ. Read the docs for your deployment, especially election rules, majority journaling, and read semantics.

**Note:** `readConcern: "majority"` does not automatically mean every read is real-time linearizable. MongoDB provides distinct read concern modes with specific contracts; check exact linearizable read requirements and supported limits rather than guessing from the word "majority."

### 19.2. Apache Cassandra

Cassandra exposes per-operation consistency levels such as `ONE`, `QUORUM`, and `LOCAL_QUORUM`, depending on API and topology.

With RF=3 in a single datacenter:

```text
CL=ONE:
  can ACK from one qualifying replica per semantics.
CL=QUORUM:
  requires a quorum of qualifying replicas.
```

In a 1|2 partition, a `CL=QUORUM` request on the 1-replica side generally cannot reach quorum; a `CL=ONE` request may succeed if a suitable replica is reachable, though it risks observing state divergent from the other side.

In particular, understand:

- RF, topology, and per-datacenter consistency levels.
- Replica selection, coordinators, and failure detectors.
- Hinted handoff and read repair.
- Tombstones/repairs and data resurrection risks if misoperated.
- Last-write-wins and timestamp conflict semantics.
- Lightweight transactions (LWT/Paxos) with different contracts and costs than regular writes.
- Multi-row invariants that cannot be solved merely by switching `ONE` to `QUORUM`.

Never say "Cassandra is always AP and lacks strong consistency": consistency is configured per operation, though that alone does not equate to general linearizable multi-row transactions.

### 19.3. DynamoDB

DynamoDB is a managed service; it does not expose arbitrary replication topology like the A|B,C illustration. Distinguish:

- Eventually consistent reads vs. strongly consistent reads on supported APIs.
- Queries against GSIs, which have eventual consistency.
- Conditional writes and transaction APIs within their supported contracts.
- Global tables / multi-region replication and conflict semantics depending on mode/version.
- Internal failure/routing management by the service; clients see timeouts, transient errors, or contract results.

Example conditional inventory decrement in an authoritative region:

```json
{
  "TableName": "Inventory",
  "Key": {
    "sku": { "S": "BK-01" }
  },
  "UpdateExpression": "SET available = available - :q",
  "ConditionExpression": "attribute_exists(sku) AND available >= :q",
  "ExpressionAttributeValues": {
    ":q": { "N": "1" }
  }
}
```

When enforced per contract, the condition protects the single-item invariant within scope. That is **different** from clients in multiple regions accepting uncoordinated writes while disconnected from the authoritative source.

Do not assume enabling global tables automatically guarantees serializable global writes across all regions/modes. Inspect the exact global tables mode and conflict resolution mechanism used.

### 19.4. Redis

Redis in many deployments uses asynchronous primary–replica replication and configured failover. A write ACKed by the primary might not yet reach replicas before the primary fails; data loss can occur after failover under that failure model.

Redis provides `WAIT` and other features that improve certain replica acknowledgment behaviors, yet **they do not turn asynchronous replication into consensus transactions in every situation**.

For caches/catalogs, tolerating stale reads or losing a recent write may be acceptable. For inventory or ledgers requiring strict invariants, verify whether Redis provides the needed durability/failover/conditional update contracts, or keep authoritative decisions in a different store.

### 19.5. etcd

etcd is consensus-based and typically requires a quorum for operations providing corresponding linearizability guarantees. In a 1|2 partition, the minority cannot commit new quorum updates on its own. The majority can continue if leadership, elections, and network paths permit.

etcd also offers read paths with different consistency semantics depending on API/options; do not assume all reads behave identically.

etcd excels at coordination, configuration, leases, and leader election, yet you cannot rely on a lease alone as proof that an old worker stopped producing side effects on another database. External writes need appropriate fencing/guards.

### 19.6. Summary by Operation Path

| System | Key Knobs | What to Verify |
|---|---|---|
| MongoDB | Write concern, read concern, primary/secondary, transactions | Majority ACK, rollbacks, elections, linearizable reads |
| Cassandra | Consistency level, RF, LWT, repair | Topology-aware quorums, staleness/conflicts, predicate invariants |
| DynamoDB | Strong/eventual reads, conditional/transaction writes, global tables | GSI lag, multi-region mode, API error semantics |
| Redis | Async replication, persistence, primary failover, Lua/transactions | ACK vs. durability, replica lag, split-brain risks |
| etcd | Consensus quorum, linearizable operations, leases | Leader election, minority availability, stale worker fencing |

Never substitute a product label for analyzing actual access patterns and versions.

## 20. Routing and Multi-Region Topologies

An application may choose a topology:

- **Single authoritative region:** critical decisions write in one region; others read projections or forward requests.
- **Active–passive:** one primary region, with a standby taking over per protocol.
- **Active–active:** multiple regions accept writes, requiring conflict resolution or data ownership partitioning.
- **Ownership per key/tenant:** one region is authoritative for one set of keys, another region for another.
- **Escrow allocation:** each region receives pre-allocated finite quota to write independently during WAN splits.

### 20.1. Availability Is a Path Property

Suppose users can only reach Region A while the authoritative write path lives in B,C:

- If A only proxies to B/C and the network partitions, users cannot commit.
- If users can reach an endpoint in the majority directly, they can still be served.
- If A holds an escrow quota for that operation, A can commit within its quota.
- If A only queues commands offline, users get a pending state rather than immediate business success.

Saying "the cluster has a majority so the whole world can still write" is insufficient.

### 20.2. Failover Does Not Automatically Prevent Side-Effect Split-Brain

If Leader A loses quorum yet retains network access to an external payment gateway, it can still send payment requests even after Leader B takes over. You need idempotency, fencing, and workflow guards where side effects happen. Losing authority inside the consensus group does not tell the payment gateway to cancel in-flight calls.

## 21. Designing APIs Around Wait / Reject / Accept Decisions

A clear API separates **resource endpoints** from **operation status** when outcomes cannot be confirmed immediately.

### 21.1. Request with an Idempotency Key

```http
POST /v1/orders/reservations
Idempotency-Key: reserve-20261114-42
Content-Type: application/json

{
  "sku": "BK-01",
  "quantity": 1
}
```

### 21.2. Successful Commit

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "RSV-42",
  "status": "CONFIRMED",
  "committed": true
}
```

Return `CONFIRMED` only if the authoritative source applied the inventory/reservation condition per contract.

### 21.3. Unable to Commit, Not Attempted, or Known Aborted

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: application/json

{
  "error": "CONSISTENCY_PATH_UNAVAILABLE",
  "operationId": "reserve-20261114-42",
  "committed": false,
  "retryable": true
}
```

Set `committed:false` only when the system has proof the operation did not commit. If already sent and the ACK was lost, that field would be misleading; use an unknown status and lookup endpoint instead.

### 21.4. Accepted into a Queue

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/reserve-20261114-42
Content-Type: application/json

{
  "operationId": "reserve-20261114-42",
  "status": "PENDING_CONFIRMATION",
  "committed": false,
  "reservationGuaranteed": false
}
```

If a pending ticket request can still be rejected for out-of-stock during reconciliation, the UI must explicitly say **"Request received, seat not yet reserved"** rather than "Booking successful."

### 21.5. Timeout After Commit May Have Occurred

```json
{
  "operationId": "reserve-20261114-42",
  "status": "COMMIT_OUTCOME_UNKNOWN",
  "checkStatusAt": "/v1/operations/reserve-20261114-42"
}
```

This is a conceptual payload; actual HTTP status codes depend on gateway and API contracts. There is no guarantee the server can even deliver a response after a client timeout, so clients must also support querying by operation ID once connectivity returns.

### 21.6. Status Update Channels

You can use:

- Polling `GET /operations/:id`.
- Server-Sent Events / WebSockets once reconnected.
- Idempotent webhooks for server-to-server integrations.
- Push notifications when pending transitions to confirmed/rejected.

Notification channels can deliver duplicates or arrive late; consumers should reconcile status using operation IDs and source versions.

## 22. Policy Pattern in the Service Layer

A decision layer must separate business conditions from commit capability.

```java
enum PartitionPolicy {
    REQUIRE_CONFIRMED_COMMIT,
    ALLOW_DURABLE_PENDING,
    ALLOW_STALE_READ
}

enum QuorumState {
    REACHABLE,
    UNAVAILABLE,
    UNKNOWN
}

record Decision(
    String action,
    String explanation
) {}

final class RequestPolicy {
    static Decision choose(
            PartitionPolicy policy,
            QuorumState quorum,
            boolean durableQueueAvailable) {

        if (quorum == QuorumState.REACHABLE
                && policy != PartitionPolicy.ALLOW_STALE_READ) {
            return new Decision(
                "TRY_AUTHORITATIVE_COMMIT",
                "Must still enforce conditions/transactions on write"
            );
        }

        return switch (policy) {
            case REQUIRE_CONFIRMED_COMMIT ->
                new Decision(
                    "WAIT_BOUNDED_THEN_REJECT_OR_LOOKUP",
                    "Never report business success before commit"
                );
            case ALLOW_DURABLE_PENDING ->
                durableQueueAvailable
                    ? new Decision(
                        "ENQUEUE_DURABLY_AND_RETURN_PENDING",
                        "Requires operation ID, idempotency, and reconciliation"
                    )
                    : new Decision(
                        "REJECT",
                        "No sufficiently durable pending storage available"
                    );
            case ALLOW_STALE_READ ->
                new Decision(
                    "READ_WITH_STALENESS_CONTRACT",
                    "Check authorization and label data freshness"
                );
        };
    }
}
```

This is an **illustrative policy model**, not a database client library, and it does not determine quorum from an untrusted variable alone. In production:

- `REACHABLE` does not guarantee the transaction will commit.
- `UNKNOWN` after an in-flight write must not be treated as "uncommitted."
- Stale reads must be explicitly permitted per domain and authorization policy.
- Queues must verify durability before returning accepted.
- APIs still need deadlines, backpressure, retry bounds, and status lookup.

## 23. Safe Retries During Partitions

### 23.1. Exponential Backoff and Jitter

If all 10,000 clients retry every exact second, recovery can trigger a massive traffic spike. A typical policy:

```text
attempt 1: after a short random delay
attempt 2: increased backoff with jitter
attempt 3: increased backoff, staying within deadline
...
stop: when retry budget is exhausted or operation resolves
```

Never retry indefinitely inside a single HTTP request. Enforce attempt limits, total time budgets, and rate limits.

### 23.2. Error Classification

| Error | Should You Retry? |
|---|---|
| Quorum unavailable, write not attempted | May retry after backoff |
| Timeout with unknown commit outcome | Lookup / idempotent retry per protocol; do not generate a new request ID |
| Conditional write failed due to out-of-stock | Do not retry like a network error |
| Version conflict | Re-read and revalidate business intent |
| Unauthorized | Do not auto-retry to bypass permissions |
| Queue already accepted operation ID | Do not resend new logical operation; poll status |
| Replica only returns stale data | Route to desired consistency path or notify caller |
| Validation failure | Fix request; never retry identical payload forever |

### 23.3. Retry Budgets Must Respect End-to-End Deadlines

With a 3-second client deadline, you cannot run three 3-second RPCs and still promise a 3-second response. Deadlines must propagate and shrink across hops.

### 23.4. Never Silently Downgrade Consistency on Retry

An order request requiring a conditional committed write must not fall back from majority/transaction to a local write merely because of a timeout. **That changes the contract and breaks invariants**—any fallback must be an explicit product policy, not a silent default.

## 24. Accepting Offline Requests: Durable Queues and Logs

An offline mobile app may let users create drafts, comments, or telemetry. Data is stored locally and synced later.

```mermaid
flowchart LR
    U["Offline user"] --> L["Local durable operation log"]
    L --> S["Sync when connected"]
    S --> V["Validate and deduplicate"]
    V --> C{"Can commit?"}
    C -->|Yes| A["APPLIED + version"]
    C -->|Conflict| R["CONFLICTED / user resolution"]
    C -->|Forbidden| X["REJECTED"]
```

### 24.1. Queues Need Metadata

Example:

```json
{
  "operationId": "op-881",
  "tenantId": "t17",
  "entityId": "N42",
  "type": "APPEND_NOTE",
  "baseVersion": 17,
  "clientCreatedAt": "2026-11-14T08:00:00Z",
  "attempts": 0,
  "status": "PENDING",
  "payload": {
    "text": "Note"
  }
}
```

Note: `clientCreatedAt` is for UX reference only, never an authoritative system-wide commit timestamp.

### 24.2. State Transitions Must Not Skip Steps Incorrectly

```text
PENDING -> SYNCING -> APPLIED
                   -> CONFLICTED
                   -> REJECTED
```

If the client does not yet know the outcome, do not mark `APPLIED` merely because the request was sent. If the server returns `202`, continue polling/resuming.

### 24.3. Handling Deletes

An offline client may hold an older copy of a deleted record. When syncing, it must not recreate data contrary to an effective delete. You need:

- Tombstones/versions or a deletion ledger.
- Clear win/loss rules between concurrent deletes and updates.
- Retention long enough to cover supported offline windows.
- Re-checking current permissions upon sync.
- PII deletion rules, not just content merges.

### 24.4. Losing the Queue Means Losing Requests

`202 Accepted` should reflect what was durably written. If the queue lives only in the memory of an isolated worker, a worker crash loses pending operations. State the queue's durability scope explicitly rather than assuming all enqueues are durable.

## 25. Reconciliation After Network Recovery

When a partition ends, the system must converge state and handle prior side effects.

### 25.1. Typical Steps Required

1. Detect that replicas and links are communicating again.
2. Determine proper membership/leader/epoch.
3. Sync logs/state per database protocol.
4. Classify writes as ACKed, pending, conflicted, or rolled back per contract.
5. Deduplicate operation IDs.
6. Apply defined merge rules or route conflicts for manual resolution.
7. Update projections, search indexes, caches, and analytics.
8. Audit business invariants.
9. Notify clients of final outcomes.
10. Verify tombstones, TTLs, retention, and backups so deleted data does not resurrect.

### 25.2. Conflict Resolution Is Not "Pick the Latest Timestamp"

For a collaborative note, text may merge per protocol. For an address, you may ask the user. For inventory, you need an authoritative reservation ledger or compensation.

You need **domain-specific rules**, not one timestamp heuristic for every collection.

### 25.3. Do Not Let Tombstones Expire Too Early

If replica A stays offline longer than tombstone retention, when A reconnects with an old record, the system may lack information to distinguish an old record from a fresh insert. Depending on the database and repair model, deleted data risks "resurrecting."

Especially in systems using tombstones and anti-entropy repair, retention and recovery procedures must account for outage duration. Never pick arbitrary TTLs without considering repair windows and data deletion policies.

### 25.4. After Failover, Which ACKs Could Have Been Lost?

A primary may have ACKed under a weak durability setting before replicating prior to failover; writes can be rolled back per contract. Reconciliation must therefore inspect **which ACK level was promised** before assuming every client success persists permanently.

### 25.5. Reconciliation Must Also Be Idempotent

A retried repair worker must never deduct inventory, charge a payment, or publish a billing event a second time. Use operation ledgers, conditional transitions, and auditing.

## 26. RPO, RTO, and CAP Are Not the Same Problem

- **RPO (Recovery Point Objective):** amount of data/time loss a system can tolerate during recovery.
- **RTO (Recovery Time Objective):** target time to restore functionality.
- **CAP:** limits on consistency and availability under network partitions within a defined model.

A system accepting local writes during partitions may offer higher availability for certain operations, yet if writes live only on an isolated node that loses its disk, practical RPO can be poor. Conversely, waiting for a majority can lower the risk of losing ACKed writes, while increasing minority latency/unavailability.

Measure all of:

- Risk of losing acknowledged writes.
- Error and timeout rates.
- Recovery duration.
- Backlog of pending operations.
- Time to re-achieve convergence.
- Volume of compensation/repair work needed.

You cannot infer RPO/RTO from a CP/AP label alone.

## 27. Monitoring During Network Partitions

| Metric | Meaning |
|---|---|
| `quorum_unavailable_duration` | Time spent without quorum |
| `leader_election_count` | Number of leader re-elections |
| `replica_lag_seconds` | Replica replication lag |
| `read_staleness_version_gap` | Version difference when measurable |
| `write_majority_timeout_rate` | Rate of writes failing majority ACK within deadline |
| `request_rejected_consistency` | Requests rejected to protect correctness |
| `request_wait_latency_p99` | Tail latency on waiting paths |
| `pending_operations_count` | Number of unapplied commands |
| `oldest_pending_age` | Age of oldest pending command |
| `conflicts_detected` | Conflicts surfaced during reconciliation |
| `compensation_required` | Side effects needing compensation |
| `idempotency_duplicate_hits` | Retries matching existing operations |
| `unknown_commit_outcomes` | Writes with uncertain commit status |
| `repair_backlog` | Remaining synchronization work |
| `tombstone_retention_risk` | Nodes offline approaching safety window |
| `cross_region_route_errors` | Connectivity failures reaching majority/authority |
| `availability_by_operation` | Per-API success rate under its contract |

A system with a high HTTP 200 rate that confirms invalid orders is not succeeding. Track both **availability** and **invariant violations**.

### 27.1. Layered Dashboards

- Network: packet loss, RTT, inter-zone/inter-region reachability.
- Coordination: quorum, leader, epochs.
- Storage: replication lag, failed consistency requirements, commit outcomes.
- API: p50/p95/p99, 503/504, 202 pending rates.
- Business: oversells, duplicate charges, pending reservations, merge conflicts.
- Recovery: repair progress, backup integrity, reconciliation age.

## 28. Chaos Testing: Reproducing Partitions Safely

Do not wait for a production outage to discover what an API chooses. Run controlled experiments on staging/synthetic data or carefully risk-managed production environments.

### 28.1. Test Matrix

| Scenario | What to Observe |
|---|---|
| A isolated from B,C | Does minority reject/timeout properly? Does majority make progress? |
| Leader isolated from majority | Is a new leader elected? Does old leader keep emitting side effects? |
| Severe WAN latency | Timeouts, queuing, and retry budgets |
| Lost response after commit | Unknown outcomes and idempotent retries |
| One replica serves stale reads | Does the API disclose consistency properly? |
| Both partitions write same entity | Domain-specific merge/conflict resolution |
| Client offline 24 hours then syncs | Versions, tombstones, authorization |
| Failover after weak ACK | Did rollbacks occur? Did the API contract match? |
| Recovery followed by mass client retries | Thundering herd, backpressure |
| Pending queue dies before sync | Did durability promises hold? |
| Replica rejoins past tombstone retention | No resurrection of deleted records |
| Stale worker holds lease after partition | Does target fencing block it? |

### 28.2. Concrete Test: Oversell

Initial state:

```text
event=EV42
available=1
replicas A,B,C
partition A | B,C
```

Run concurrently:

```text
Client near A: reserve(1, operationId=R-A)
Client near B: reserve(1, operationId=R-B)
```

Invariant:

\[
confirmedReservations \leq 1
\]

Expectations under a strong contract:

- At most one request is confirmed.
- The side without quorum never reports `CONFIRMED`.
- Retries after timeouts never grant two reservations for the same operation ID.
- After reconciliation, there are never two confirmed orders.
- Rejected pending requests report clear final status.

### 28.3. Comment Merge Test

Both partitions create comments with distinct IDs. After healing:

- All contract-accepted comments exist unless validly moderated/deleted.
- No duplicate comments on retries.
- Appropriate version/ordering metadata.
- Client timestamps are not blindly treated as authoritative commit order.
- Policy-deleted comments do not resurrect.

### 28.4. Distinguish Infrastructure Failures from Business Failures

If a write is rejected with `OUT_OF_STOCK` after quorum recovers, that is a business conflict, not a consistency outage. If rejected with `QUORUM_UNAVAILABLE`, that is a transient fault safe to retry. Both cases need distinct metrics and UX.

### 28.5. Never Measure Correctness by Request Latency Alone

A test asserting only "every request returns under 100 ms" can completely miss two replica groups accepting conflicting writes. Verify final state, operation logs, sent ACKs, invariants, and histories against the chosen consistency model.

## 29. Common Mistakes

| Mistake | Why It Is Wrong | Better Approach |
|---|---|---|
| "CAP = pick 2 of 3 anytime" | Partition is a failure model, not a toggle | Analyze decisions when partitions actually occur |
| "CP means the entire database always rejects" | Majority and many read paths keep working | Analyze topology and per-operation paths |
| "AP means zero consistency" | Can still offer session, causal, or merge semantics | State the exact consistency model |
| "HTTP 503 counts as CAP availability because a response returned" | The operation did not validly complete | Separate API errors from formal availability |
| "HTTP 202 means the order succeeded" | Only acknowledges command/pending intake | Separate accepted from confirmed |
| "Timeout means the transaction didn't commit" | The ACK may have been lost | Use operation IDs and status lookups |
| "Quorum R+W>N automatically proves linearizability" | Concurrent writes, topology, repair, and protocols matter | Rely on DB contracts and verification tests |
| "Strong read followed by separate write prevents overselling" | TOCTOU race condition | Use conditional writes/transactions |
| "Switching Cassandra ONE to QUORUM gives serializable transactions" | Replica consistency is not multi-record ACID | Use LWT/transactions/guards at right scope |
| "DynamoDB GSIs have strong reads like base tables" | GSIs use eventual semantics per service | Choose appropriate access paths |
| "MongoDB majority read is always real-time latest" | Read concerns have distinct contracts | Check linearizable/read concern semantics |
| "Redis ACKs never roll back on failover" | Replication/persistence have failure modes | Measure durability and pick suitable stores |
| "In-memory queue is durable pending" | Process crash loses commands | Persist queues before ACKing |
| "LWW solves every conflict" | Drops valid concurrent updates | Use domain-specific merges/resolutions |
| "CRDT counters keep inventory non-negative" | Two regions deducting can exceed total | Use escrow/quotas or single authority |
| "Long-offline replicas sync cleanly on their own" | Tombstones can expire, causing resurrection | Design repair, retention, and ledgers |
| "If majority is alive, all users can write" | Clients may not reach the majority | Engineer rerouting and reachability |
| "Waiting forever is better than returning an error" | Queue blowup, blown deadlines, poor UX | Use bounded waits and backpressure |
| "Just retry everything" | Non-idempotent retries create duplicates | Use idempotency keys and operation ledgers |
| "Active-active regions automatically preserve all invariants" | Conflicts can break business rules | Use authority, escrow, or partitioned ownership |
| "Network partition equals node crash" | Nodes stay alive and keep emitting side effects | Test stale workers and partial reachability |
| "Monitoring HTTP 200 is enough" | Misses corrupt state and stuck pending work | Monitor invariants and reconciliation |

## 30. Practice Exercises

### Exercise 1 — Three-Node Partition

Replica A is isolated from B,C with a 2/3 majority. One client can reach only A; another reaches B.

**Tasks:**

1. Which group can form a majority?
2. Why does A still accepting HTTP requests not mean it can commit majority writes?
3. Propose behavior for a money transfer command.
4. Propose behavior for browsing a non-sensitive catalog.

**Hint:** B,C form the majority; A should wait/reject money commits, yet may serve stale catalog reads per contract.

### Exercise 2 — Committed ACK Lost

A server commits an order, but the response is lost. The client times out and retries.

**Task:** explain why a new `orderId` must not be generated to deduct inventory again. Design an operation ID and status endpoint.

**Hint:** unknown outcome is not abort. Retain the idempotency key and query outcome from an authoritative source.

### Exercise 3 — Wait or Reject?

A reservation API has a 2-second p99 SLA. Quorum recovery can take 30 seconds.

**Task:** to preserve strong consistency, what should the API do if quorum is unavailable after 2 seconds? Should it return `202`?

**Hint:** bounded wait, then reject if uncommitted; `202` is valid only if the API durably accepts a command under a "not yet reserved" contract.

### Exercise 4 — Accepting Comments

Both sides of a partition add comments: A creates C1 and B creates C2.

**Task:** propose IDs, idempotency, display ordering, and post-heal reconciliation.

**Hint:** independent comment IDs and stable operation IDs, append-style merge, source ordering/versions, and delete/permission guards.

### Exercise 5 — Quorum Math

Given \(N=5\), reads require \(R=3\), writes require \(W=3\).

**Task:** verify \(R+W>N\). Under a 2|3 partition, which side can achieve a quorum of 3? Explain why the formula alone does not prove system-wide linearizability.

**Hint:** 6>5; the group of 3 may qualify, yet leader/log/version/conflict protocols and membership still matter.

### Exercise 6 — CRDT Likes

Offline nodes A and B both increment a counter currently at 10.

**Task:** explain why two assignments of `count=11` lose an update, and design a simple G-counter that converges to 12.

**Hint:** increment monotonic per-replica components and merge via component-wise max; remember duplicate-operation protection.

### Exercise 7 — Multi-Region Inventory

Three regions sell from the same 100 items while the WAN can partition.

**Task:** compare a single global authority against per-region escrow quotas. Explain how to prevent double-allocating quota during quota transfers.

**Hint:** finite ownership rights and reliable quota grant/reclaim protocols; never mint extra quota in an isolated region.

### Exercise 8 — Query Staleness

A user changes their account name and the next request routes to a replica that has not yet received the write.

**Task:** list three ways to achieve read-your-writes and each approach's tradeoffs.

**Hint:** sticky sessions, session version watermarks, authoritative reads; all require handling failover and latency.

### Exercise 9 — DynamoDB and Secondary Indexes

A service writes an order to the base table and immediately queries a GSI by status, failing to find the order.

**Question:** should it conclude the write failed? If it needs to verify the newly created order, where should it read?

**Hint:** GSIs are eventually consistent and should not be used as immediate commit proof; query/get from the authoritative base key.

### Exercise 10 — Restoring an Old Replica

A user deleted a document before a partition. A long-offline replica holding the old version reconnects.

**Task:** analyze resurrection risks, the role of tombstones/retention/repair, and access permissions.

**Hint:** deletes must be protected via protocols/ledgers; never purge tombstones before stale replicas are handled.

### Exercise 11 — Pending API

An offline mobile app writes an order command to a local queue and displays "Order Confirmed."

**Task:** explain the UX/contract flaw and propose a proper state machine and messaging.

**Hint:** display "Request Received / Pending Confirmation"; mark confirmed only after authoritative commit succeeds.

### Exercise 12 — Planning a Chaos Test

Create a scenario:

```text
A|B,C partition for 15 seconds
1,000 write requests/sec
20% of clients retry after timeout
some clients cannot reroute to majority
```

**Task:** define metrics for quorum, committed writes, pending, duplicates, p99, conflicts, and invariant violations. Describe pass/fail criteria.

**Hint:** do not optimize solely for HTTP success rate; verify ACKed operations against contracts and post-heal recovery.

## 31. Design Checklist for Network Partitions

### Business Contract

- [ ] Which invariants must never break even during a partition?
- [ ] Which operations may read stale or return pending?
- [ ] When returning success, what guarantee level has actually committed?
- [ ] If a request can still be rejected after sync, does the UI state this clearly?
- [ ] Are compensation and notification rules defined for conflicts?
- [ ] Are creates, updates, deletes, and permission grants distinguished?

### Consistency and Topology

- [ ] Are replication, sharding, quorum, and leader rules known?
- [ ] Are consistency levels / read concerns / write concerns specified per operation?
- [ ] Are minority/majority behaviors and client routing documented?
- [ ] Are stale reads from caches/indexes/secondaries explicitly allowed or barred?
- [ ] Have multi-region replication conflict semantics been checked?
- [ ] Is there an authoritative source or escrow allocation for hard invariants?
- [ ] Are stale leaders and external side effects accounted for?

### Request Lifecycle

- [ ] Are deadlines, retry budgets, and backoff/jitter configured?
- [ ] Are wait, reject, and accept-pending behaviors distinguished?
- [ ] Are operation IDs / idempotency keys enforced?
- [ ] Are unknown commits handled rather than inferred from timeouts?
- [ ] Are status lookup and state transitions explicit?
- [ ] Does `202 Accepted` actually guarantee the promised command durability?
- [ ] Does retry logic avoid silently downgrading consistency?
- [ ] Is backpressure enabled during prolonged quorum outages?

### Recovery and Operations

- [ ] Are merge rules defined per data type?
- [ ] Are repair/reconciliation and compensation implemented?
- [ ] Do tombstone/TTL settings exceed supported offline durations?
- [ ] Are acknowledged, pending, and rolled-back writes audited?
- [ ] Are consistency failures, pending age, and business violations monitored?
- [ ] Are partitions, failovers, lost ACKs, split-brain, and reconnects tested?
- [ ] Are current permissions re-verified when applying offline operations?
- [ ] Do restore procedures avoid resurrecting validly deleted data?

## 32. References

When implementing in production, read documentation for your **exact version, deployment topology, and consistency modes**:

- [MongoDB Replication](https://www.mongodb.com/docs/manual/replication/) — replica sets, primary/secondary, and failover.
- [MongoDB Read Concern](https://www.mongodb.com/docs/manual/reference/read-concern/) — read guarantees, including differences between majority and linearizable.
- [MongoDB Write Concern](https://www.mongodb.com/docs/manual/reference/write-concern/) — acknowledgments and timeouts.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — consistency levels, RF, hinted handoff, repair, LWT, and topology.
- [Amazon DynamoDB Read Consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html) — eventually vs. strongly consistent reads.
- [Amazon DynamoDB Global Tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html) — cross-region replication and supported modes.
- [Amazon DynamoDB Conditional Operations](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html) — conditional writes for single-item invariants.
- [Redis Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — asynchronous replication and failover.
- [etcd API Guarantees](https://etcd.io/docs/v3.5/learning/api_guarantees/) — linearizability and API guarantees.
- [etcd Fault Tolerance](https://etcd.io/docs/v3.5/faq/) — quorums, leaders, and fault tolerance.
- [Jepsen Analyses](https://jepsen.io/analyses) — consistency analyses and testing under fault models.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — consistency models, replication, transactions, and distributed systems.

CAP originated in distributed systems research; terms like "availability" and "consistency" must be understood according to the formal model rather than equated directly with cloud SLAs or product feature names.

## 33. Conclusion

**During a network partition, system choices must flow from the consequences of each request.**

- **Wait** when latency budget remains and reaching quorum/authority before responding is viable.
- **Reject** when a hard invariant cannot be protected; never report unsubstantiated business success.
- **Accept** when the data and workflow genuinely support tentative states, syncing, merging, idempotency, and reconciliation.

CAP explains why you cannot simultaneously promise strong single-copy consistency and valid completion on every side under all partitions. Quorums and consensus let the majority proceed while the minority may lose commit capability; local/eventual writes preserve continuous UX while introducing conflicts and constraints that cannot unconditionally merge.

Do not treat HTTP 202, in-memory queues, automatic retries, or "eventual consistency will sort it out" as unproven promises. Separate **received**, **durably stored**, **committed**, **visible**, and **reconciled**. Then verify everything with real partition scenarios—not just healthy-network benchmarks.

The final question for every API is: **"When one group of nodes cannot reach the rest, how long will we wait, what will we reject, what may we tentatively accept, and can we prove our promises to users still hold once the network recovers?"**
