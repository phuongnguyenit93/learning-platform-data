# Distinguishing Data Safety from Request Progress Availability

A distributed NoSQL system may keep **answering requests** during a network split while returning wrong state, accepting two conflicting operations, or silently dropping an update. Conversely, a system may **reject or delay certain requests** so it never puts data into a state it cannot prove is valid.

These two goals are related yet distinct:

- **Data safety (safety/correctness):** never allows a forbidden outcome or state to occur. For example: never selling the same seat to two people when the contract says one seat has at most one owner, never confirming a double charge for one command, never returning an older version after a completed write when the API promises linearizability.
- **Request progress (availability/progress):** the system can still complete incoming operations under specific failure conditions and time limits. For example: a region keeps accepting posts, an API keeps reading data, or a transaction still commits when one group of nodes loses contact with another.

In the **CAP and Tradeoffs** chapter of **Database No SQL**, understand clearly that **a system that keeps operating is not automatically safe**, and **a system that pauses writes has not automatically lost data**. At the same time, you should not conclude that correctness requires halting the entire service: partitioning data wisely, choosing appropriate operations, and narrowing consistency scope can keep many features running while protecting critical invariants.

This lesson distinguishes safety from liveness, clarifies how CAP availability differs from operational uptime/SLOs, explains why network partitions force a tradeoff with linearizability, analyzes quorum/leader/active-active models, and covers API design, error handling, retries, testing, and monitoring per business need.

## 1. Two Different Questions: "Is Anything Wrong?" and "Can It Make Progress?"

Start with a ticketing workflow:

```text
Rule:
    Seat A12 of show S1 may be sold to at most one customer.

Requests:
    Client X buys seat A12.
    Client Y also buys seat A12.

Safe outcome:
    At most one request is confirmed SOLD.

Unsafe outcome:
    Both X and Y receive SOLD_CONFIRMED for the same seat.
```

If connectivity between nodes breaks and one node returns `503 Service Unavailable` to Y instead of confirming a second ticket, the system **did not fulfill that request** at that moment, yet **preserved the invariant**.

Conversely, both nodes returning `200 SOLD_CONFIRMED` blazingly fast does not prove a better system; it may have double-sold a unique resource.

Another example is a social feed:

```text
Request:
    User posts a new comment.

Product policy:
    Allow comment to appear immediately in the nearest region.
    Tolerate a few seconds for other regions to see it.
    If duplicated by retries, use operationId to deduplicate.
```

Here, continuing to accept local operations during a network fault can be sensible **if the contract clearly states pending status, confirmation scope, and later merge rules**. Not every workflow needs the same guarantees as ticketing or payments.

**Key takeaway:** specify explicitly *what must never go wrong* and *which requests must keep completing*, instead of stamping "prioritize C" or "prioritize A" without business context.

## 2. Safety in Distributed Systems Theory

In a familiar phrasing, a **safety property** states "**something bad never happens**." Whenever an execution history violates safety, you can typically point to **a finite history prefix** containing proof of the violation.

Examples:

- Two transactions were both confirmed holding the same unique seat number.
- An operation read a stale record after a write completed on an API promising linearizability.
- A balance dropped negative despite promises that every debit checks balance.
- An item deleted per policy was resurrected by an invalid replay mechanism.
- A money-transfer transaction confirmed while updating only one side, despite promising atomic multi-object commits.

Safety is **not just security**. In everyday usage, "data safety" sometimes refers to encryption, anti-leakage, or backups; those are essential, whereas **safety** in concurrency/consistency theory means **which histories and states are permitted**.

### Conceptual Formula

Let the set of valid states be \(I\) with invariant:

\[
\mathrm{Valid}(s) = \mathrm{true}
\]

A system promising invariant safety must ensure every published or committed state within contract satisfies:

\[
\forall s \in \mathrm{CommittedStates},\quad \mathrm{Valid}(s)
\]

Inventory example:

\[
\mathrm{available} \geq 0
\]

However, not every business invariant is simply an expression on a single snapshot. **Linearizability** also constrains operation history order: if a write finished before a read began, the read must reflect that order.

### Safety Is Scoped

A database may guarantee conditional writes on **one item** without guaranteeing transactions across **multiple partitions**. A "safe" conclusion holds only when stating:

1. Which objects, partitions, or transactions are protected.
2. Which read/write operations fall under the contract.
3. Whether external writers bypass the system.
4. Whether replicas, caches, and search are included in scope.
5. During failures, which outcomes count as confirmed.

## 3. Liveness and Progress

A **liveness property** typically states "**something good eventually happens**," under explicit environment and fairness assumptions.

Examples:

- A valid request eventually completes.
- Once connectivity returns, replicas eventually converge.
- A valid queued message is eventually processed.
- A transaction does not remain stuck forever once contention drops and infrastructure stays available.

Liveness is not merely "the server opened a TCP port." An API can accept requests and answer heartbeats without ever finishing business work.

Be careful, though: in asynchronous systems without bounded message delivery or scheduling, **"eventually"** carries no millisecond limit. **Mathematical liveness differs from practical latency SLOs.**

### Example

```text
Request A:
    10:00:00 sends PUT.
    10:00:01 database accepts but has not committed yet.
    10:05:00 finally commits.

Under a liveness model:
    Progress occurred eventually.

Under an API with a 1-second deadline:
    Failed to serve on time.
```

Therefore distinguish:

- **Progress/liveness:** can eventually finish under modeled assumptions.
- **CAP Availability:** tightly defined per operation and node model.
- **Availability SLO:** agreed percentage of requests or uptime meeting serving criteria.
- **Latency SLO:** completion within a threshold, e.g., p99 under 300 ms.

They are related, yet cannot be swapped interchangeably without explanation.

## 4. What Does Availability Mean in CAP?

The **CAP** theorem applies to distributed storage systems where networks can **partition**: groups of nodes remain running yet cannot exchange complete messages.

In the classic CAP model:

- **C – Consistency:** usually interpreted as **atomic consistency / linearizability** of data objects over operation histories, not every meaning of "consistent."
- **A – Availability:** **every request** received by a non-failing node in the model must receive a valid completion response for the operation, even when links to other node groups are severed.
- **P – Partition tolerance:** the system must confront potential message/link loss between active node groups.

When a partition occurs, you cannot simultaneously guarantee **system-wide linearizability** and **availability as defined above** for all requests on the separated sides.

### Availability in CAP Is Not "Port Open" or Returning Errors Quickly

A node returning:

```http
HTTP/1.1 503 Service Unavailable
```

can still be very **safe**: it refuses writes without quorum. However, that response **does not mean the read/write operation completed validly per spec**, so returning an HTTP error does not make the system "available" in CAP's formal sense.

Similarly:

```http
HTTP/1.1 202 Accepted
```

may mean only **accepted into a queue**, not committed to authoritative state. If the API contract separates `ACCEPTED_PENDING` from `COMMITTED`, enqueuing is a different operation from completing the original request. Never use 202 to claim a payment or ticket transaction completed without proof.

In operations, teams might count some errors/202s as "service responsive," yet must state clear **success criteria** without swapping out consistency goals.

## 5. CAP Is Not Simply "Pick Two Out of Three" at All Times

The mnemonic "pick only two of C, A, P" hints at tradeoffs yet easily misleads:

1. **Partitions are not an option you can always turn off.** A real distributed system must decide what happens when links break; you cannot set `P=false` to make networks stop failing.
2. **Impossibility during partitions** does not prevent healthy networks from delivering both fast responses and linearizable reads/writes.
3. **Consistency in CAP has a specific definition** close to linearizability, not ACID "C" or all business invariants.
4. **Availability in CAP also has a specific definition**, distinct from 99.99% uptime.
5. Systems can **choose per operation and scope**: some keys/reads keep serving while some writes reject.
6. Multiple consistency models and convergence strategies exist; **CP/AP labels do not describe an entire product**.
7. Tradeoffs between **latency and consistency** still exist without partitions; see PACELC thinking.

Ask instead: *When two groups of nodes lose contact, how must each specific operation behave on each side?* That question beats "is this database CP or AP?" when config and APIs are unknown.

## 6. Two-Node Experiment: Why Is a Tradeoff Unavoidable?

Suppose a value X starts at 0 across two nodes A and B:

```text
Before failure:
    Node A: X = 0
    Node B: X = 0

Network partition:
    A  X---X  B
    No messages cross between sides.
```

During the partition:

```text
T1: Client 1 sends WRITE X=1 to A.
T2: A returns WRITE_COMMITTED to Client 1.

T3: After Client 1 received the response,
    Client 2 sends READ X to B.
```

If the system promises **linearizability**, a READ starting after a completed WRITE must not return X=0 within the same contract scope.

Yet B received no messages from A and **cannot distinguish**:

```text
Case 1: A just committed X=1.
Case 2: A never received any WRITE; X is still 0.
```

If B returns X=0 immediately to guarantee a response, it **violates linearizability safety** in Case 1. If B waits or rejects until state can be verified, it **fails to complete the read** during the partition, giving up CAP availability on B's side.

### Sequence

```mermaid
sequenceDiagram
    participant C1 as Client 1
    participant A as Node A
    participant B as Node B
    participant C2 as Client 2
    Note over A,B: Network partition; A cannot reach B
    C1->>A: WRITE X=1
    A-->>C1: COMMITTED
    C2->>B: READ X after COMMITTED
    Note over B: Unaware A wrote X=1
    alt Return X=0 immediately
        B-->>C2: X=0
        Note over B,C2: May violate linearizability
    else Wait or reject
        B-->>C2: UNAVAILABLE / TIMEOUT
        Note over B,C2: Preserves safety, sacrifices availability at B
    end
```

This illustrates **the underlying principle**, not a complete model of every quorum protocol. A real system might block A from confirming WRITE without quorum in the first place, allow one authorized side to continue, or assign distinct policies per read/write type. Do not infer from this diagram that every partition **always** shuts down half the cluster.

## 7. Safety Is Often Preserved by Refusing Unverified Confirmations

In the example above, if Node B is unsure it holds the latest copy, it has several options:

- **Reject strong reads** with `UNAVAILABLE`.
- **Wait** for connectivity, a read barrier, or authority confirmation.
- **Forward** requests to an authorized group if an alternate network path exists.
- **Return stale reads explicitly labeled stale** on an API with a weaker contract.
- **Serve a cached representation** only when callers accept older data.
- **Accept requests into a pending queue**, without reporting committed before commit.

Only some of these options preserve **strong/linearizable** semantics. Still, the app need not disable every screen: serving cached catalogs can remain helpful while inventory deduction waits on authority.

**Rejecting when safety conditions are missing is proper behavior for a data-protecting system**, not a sign the database "lost consistency."

## 8. Quorums: Maintaining Safety on the Majority Side

A common model uses three replicas:

```text
Replica R1 ---- Replica R2     |     Replica R3
   Group A can communicate     |   Group B is isolated
                             NETWORK PARTITION
```

Suppose the protocol uses a **2-of-3 quorum** for certain operations:

- Group R1–R2 can keep processing strong operations **if** the protocol, leader/epoch/fencing, and read/write paths permit.
- R3 lacks quorum, so it **must not unilaterally confirm conflicting writes** under the same contract.
- Clients reaching only R3 may see errors, reroute, or wait.

### Why Does Quorum Intersection Matter?

Any two majority quorums of a three-node set always share at least one node. A sound protocol leverages that intersection alongside version/term ordering and commit rules to stop two different leaders from confirming conflicting states.

However, **`R + W > N` alone is not a proof of linearizability for all NoSQL systems**. Check:

- Do quorums share the exact same replica set, or did topology shift?
- Is there a valid leader/term?
- Do reads verify latest committed state or use a read barrier?
- Are quorum writes merely **replica ACKs** or protocol commits?
- How are clocks, version resolution, and concurrent writes handled?
- Are sloppy quorums, hinted handoff, or read repair semantics involved?
- Do multi-key/cross-partition writes need separate transactions?

Quorums are **one building block of a protocol**, not a configuration equation that creates strong consistency by magic.

## 9. Split-Brain: Accepting Writes on Both Sides Can Be Dangerous

**Split-brain** occurs when two node groups or two leaders both believe they hold authoritative write power.

Example:

```text
Node A: old leader, unaware of new leader due to partition.
Node B: elected new leader in the quorum group.

Same object O:
    A confirms O.status = PAID.
    B confirms O.status = CANCELLED.
```

If clients believe both are `COMMITTED`, network recovery must pick one or merge—yet no merge turns two contradictory confirmations into a single-authority history valid for all business rules.

### Leader Election Is Not Enough: Fencing Is Required

A **fencing token** or **monotonically increasing term/epoch** lets storage reject actions from an old leader after a new leader takes over.

Example:

```text
Leader A holds epoch 41.
Leader B is elected with epoch 42.

Storage/resource accepting writes:
    accepts only the current or newer epoch
    per defined protocol.

Write from A with epoch 41:
    rejected once B/epoch 42 holds authority.
```

Tokens are safe only when **the target resource itself enforces fencing**. Keeping `epoch=42` in a service's RAM while underlying storage lets Leader A write unconditionally will not stop split-brain.

In practice, handle lease expirations, clock uncertainty, and leader failovers too. Never rely on client clocks alone to decide authority when strong guarantees matter.

## 10. Eventual Consistency: Keeping Progress by Tolerating Temporary Divergence

A system continuing across partitioned sides lets replicas accept local updates and **sync/merge later**.

Display-name update example:

```text
Region A:
    Alice sets displayName to "An".

Region B:
    Alice sets displayName to "Anh".

The two regions temporarily lose connectivity.
```

Both writes may be accepted, yet upon reconnection there must be a **conflict resolution policy**:

- Last-write-wins using defined metadata/timestamps/priorities.
- Version/vector-clock siblings surfacing concurrent writes.
- Prompting the user to pick one version.
- Merging if the data structure permits.
- CRDTs or data models with deterministic merge operators.

**Eventual convergence does not mean every write intent is preserved.** If LWW picks one value, the other update can be overwritten even though its region previously reported "accepted." The API must define what acknowledgment means.

### Conditions for "Eventual" to Hold

Convergence typically assumes:

- Updates persist durably per policy.
- Messages eventually deliver or anti-entropy/replay runs.
- Replicas do not lose history required for merging.
- Conflict-resolution logic is deterministic and idempotent on replay.
- The system is not permanently partitioned in ways preventing convergence.

Never treat "eventual" as an unconditional convergence promise when logs are lost or conflicts have no resolution rules.

## 11. Not Every AP Operation Corrupts Data

Saying "accepting writes on both sides always corrupts data" is overbroad. Certain operations **merge safely** under chosen invariants.

Independent tagging example:

```text
Region A: ADD tag "backend"
Region B: ADD tag "nosql"
```

If modeled as a set with proper merge semantics and distinct event IDs, merging yields:

```text
tags = {"backend", "nosql"}
```

Neither value overwrites the other. With properly designed commutative and idempotent operations, specific invariants remain intact across disconnects.

However, **removing vs. adding** the same element, element-count caps, or access-control checks complicate things. Never assume "CRDT" automatically protects all business invariants.

### Per-Operation AP Scope

Safe candidates for local writes include:

- Likes or reactions with clear deduplication.
- Personal drafts not contending over shared scarce resources.
- Appended events tagged with `operationId` and merged by contract.
- Local updates marked `PENDING_SYNC`.

Even these require checking **durability**: if a local node accepts a request and crashes before persisting logs, data can be lost. Availability and durability are separate axes.

## 12. Inventory Example: Fast Replies Do Not Mean Accurate Quantities

A warehouse has 1 item left:

```json
{
  "sku": "SKU-42",
  "available": 1,
  "version": 12
}
```

Two regions partition, each reading `available=1`.

```text
Region A:
    Order A reserves 1 -> CONFIRMED.

Region B:
    Order B reserves 1 -> CONFIRMED.
```

When connectivity returns, both physical promises cannot be fulfilled if real stock is 1. The system ends up having to:

- Oversell and cancel one order later.
- Refund or backorder.
- Overwrite one reservation, erasing the other promise.
- Leave one order pending approval upfront instead of confirming.

The first three options **break the "never confirm more than stock" invariant** if confirmed means guaranteed allocation. If the product intentionally permits overselling/backorders, that is **a different invariant** that must be disclosed honestly in APIs and UI.

### Strong-Protection Design

One approach restricts reservation confirmation to **an authority with quorum** via conditional updates or transactions; sides lacking authority return unavailable or `PENDING` with explicit semantics.

Safety stays intact, in exchange for not confirming immediately in every region.

## 13. Escrow: Pre-Allocating Usage Rights Before Partitions

Certain operations can keep running **safely** during disconnects if resources are **pre-allocated**.

Suppose total stock is 10 units:

```text
Global stock authority:
    Region A granted right to reserve up to 6.
    Region B granted right to reserve up to 4.

Invariant:
    rightsA + rightsB <= totalStock.
```

During a partition:

```text
Region A can confirm up to 6 local reservations.
Region B can confirm up to 4 local reservations.
```

With proper grant/consume protocols, total confirmed reservations never exceed 10 without cross-region round trips per order.

### Tradeoffs

- Region A may exhaust its 6 quota while B still holds 4 unused and disconnected.
- Must prevent spending the same right twice across retries/failovers.
- Granted rights must persist durably and never duplicate on leader changes.
- Rebalancing rights across regions needs a safe transfer protocol.
- Refunds, cancellations, and returns need quota-return rules.
- Physical stock can still be affected by damaged goods, restocks, or inventory audits.

**Escrow / bounded counters** improve availability **within allocated rights** while preserving a global invariant. They do not erase CAP tradeoffs for every request: once A spends its quota, A must still wait or reject.

## 14. Money Transfers: Safety Differs from Intake Availability

Suppose transferring 100,000 VND from Wallet A to Wallet B:

```text
A.balance = 500,000
B.balance = 300,000

Transfer T:
    A.balance := 400,000
    B.balance := 400,000
```

Invariants may include:

1. Never create or destroy money in internal transfers.
2. Never let A go negative without overdraft limits.
3. One `operationId` never executes the transfer twice.
4. If the API returns `COMMITTED`, both sides must be recorded per contract.
5. Maintain a ledger/audit trail for reconciliation and recovery.

During a partition, an API may choose:

```text
POST /transfers
    -> 503 UNAVAILABLE: insufficient authority to confirm.

Or:
    -> 202 PENDING: command saved for later processing.
```

`202 PENDING` improves **command intake**, yet **does not equal money transferred**. Clients need a status endpoint or confirmation event later.

### A Dangerous Design

```text
Node A debits funds and reports SUCCESS.
Node B is unreachable so it hasn't credited yet.
```

If the API promises atomic transfers, that is a false confirmation state. You can use a ledger/saga model with intermediate states, provided you define **when the business action is complete** and which parts can compensate. Never report `COMPLETED` when only one side executed.

## 15. History Safety: What Is Linearizability?

**Linearizability** is a consistency model requiring each operation to appear to take effect atomically at a point between its start and completion, while respecting real-time order between non-overlapping operations.

Example:

```text
Initial X = 0.

Client A:
    WRITE X=1
    receives success ACK.

Strictly after ACK:
Client B:
    READ X.
```

If both APIs promise linearizability, B must not read X=0 merely because it hits an older replica.

### Why Is Linearizability a Safety Property?

A history like:

```text
WRITE X=1 COMMITTED
    completed strictly before
READ X=0 SUCCESS
```

provides finite evidence of an invalid order and value. You do not need to wait for the system to "fix itself" later to judge the history broken; replicas converging afterward never erases the stale result returned to Client B.

### Do Not Confuse with "Consistent Within One Session"

Read-your-writes and monotonic reads stop a single client from seeing older copies, yet do not necessarily force **another client** starting after commit to see that write. Linearizability imposes real-time constraints across clients within the scoped object/operation.

## 16. Safety of Multi-Object Transactions

CAP is often taught with one linearizable key, while business workflows span multiple documents/items. Then also distinguish:

- **Atomicity:** all writes in a transaction commit or abort together.
- **Serializability:** concurrent transactions are equivalent to some serial order.
- **Strict serializability:** serializability plus real-time precedence.
- **Durability:** ACKed writes survive crashes per policy.
- **Business invariants:** domain rules the application must uphold.

Two doctors on call:

```text
A.onCall = true
B.onCall = true
Invariant: at least one doctor must remain on call.
```

Both transactions read A and B as true:

```text
T1: take A off call -> A=false.
T2: take B off call -> B=false.
```

If each transaction modifies a separate document under snapshot isolation or per-document OCC, both can commit, leaving zero doctors on call. That is **write skew**: guarding single-key lost updates is insufficient.

You need serializable transactions, a shared guard record, or an aggregate forcing both actions to contend on one authority. **Single-item safety does not guarantee multi-item invariants.**

## 17. Availability Can Differ Between Reads and Writes

Within the same network fault, a system can choose:

| Operation | Policy Example | Tradeoff |
|---|---|---|
| Strong write | Only quorum/authority group commits | Minority cannot confirm |
| Strong read | Requires valid read barrier/quorum | May time out without enough info |
| Stale read | Local replica returns data within published stale bound | Never use for decisions needing latest state |
| Append-only event | Accept locally with `operationId` and sync later | Pending state; needs merge/idempotency |
| Read-only catalog | Serve age-labeled cache | May show old products/prices |
| Payment/stock commit | Protect one authoritative source | One region may fail to finish requests |

"The database is still available" does not mean **every API** stays up at the same consistency level. Sound systems use **per-endpoint degraded modes**.

### Never Downgrade Silently

If `/inventory/confirm` promises exact inventory confirmation, losing quorum must never silently fall back to cache and return `CONFIRMED`. To allow pending requests, use an explicit status and API contract.

Example:

```json
{
  "reservationId": "R-100",
  "status": "PENDING_CONFIRMATION",
  "message": "Request recorded but stock not yet reserved"
}
```

is completely different from:

```json
{
  "reservationId": "R-100",
  "status": "CONFIRMED"
}
```

Clients, accounting, UI, and downstream consumers must clearly understand the difference.

## 18. Safety vs. Availability During Partitions Comparison Table

| Criterion | Prioritize Safety / Strong Consistency | Prioritize Local Processing |
|---|---|---|
| Node disconnected from authority | Reject or wait on strong ops | Accept local ops if protocol allows |
| Linearizable read/write | Preserved within guaranteed scope | Cannot hold across all partition sides |
| Replica state | Conflicting writes blocked | Can temporarily diverge |
| Post-reconnect conflicts | Minimized via single authority | Needs merge / LWW / CRDT / manual resolution |
| Latency during faults | May spike or time out | Can stay low locally |
| Universal node availability | Not guaranteed per CAP | Serves more operations under weaker model |
| Business correctness | Define invariants and guard them | Also must define; use escrow or op restrictions |
| Operational overhead | Quorums, leader fencing, failover | Anti-entropy, reconciliation, deduplication |
| Good fit | Unique bookings, stock, payment authority | Drafts, reactions, analytics events, stale-tolerant caches |

Do not misread this table as "AP ignores safety." A **good AP design** picks data types and operations so required invariants hold under weaker consistency. Conversely, a **CP design** can still lose money if business transactions have bugs or APIs falsely report `COMMITTED`.

## 19. PACELC: Tradeoffs Persist When the Network Is Healthy

CAP focuses on **Partitions**. A complementary model is **PACELC**:

```text
If Partition (P):
    trade off Availability (A) vs. Consistency (C).

Else (E), during normal operation:
    trade off Latency (L) vs. Consistency (C)
    by architecture and workload.
```

Examples:

- Reading from a nearby replica is fast yet stale.
- Strong reads via quorums or distant leaders add latency.
- Cross-region transactions protect commit order at the cost of extra coordination.
- CDC-driven read models speed up dashboards while lagging behind fresh commits.

**PACELC is a thinking tool, not enough by itself to classify every API.** One database can expose multiple read modes and SLAs.

### Cost Is More Than Average Latency

Measure **p95/p99**, timeouts, failover pauses, pending counts, retry amplification, and behavior under jitter or packet loss. Great p50 with frequent p99 deadline misses still fails product needs.

## 20. Network Partitions Are Not Every System Failure

Distinct fault modes:

- **Network partition:** live node groups cannot exchange required messages.
- **Node crash:** a node stops completely and may recover later.
- **Slow network:** messages exceed timeouts, looking like failures.
- **Asymmetric connectivity:** A reaches B while B cannot reach A.
- **Packet loss/reordering:** messages arrive late or drop.
- **Storage full:** nodes cannot write WAL entries.
- **CPU saturation:** nodes stay alive yet fall behind.
- **Dependency outage:** payment gateway or cache fails while DB stays healthy.
- **Deployment/config bug:** schema, cert, or routing errors.

In asynchronous models, a very slow node and a disconnected node are **hard to distinguish externally**. Timeouts are operational triggers, not proof a node crashed.

CAP does not explain every unavailability incident. A weakly consistent store can still return 503 when out of RAM; a strongly consistent store can reply fast on healthy networks.

## 21. Safety Differs from Durability: What Does an ACK Mean?

Suppose a write is acknowledged:

```text
PUT X=1 -> SUCCESS
```

Three separate questions:

1. **Visibility/consistency:** which version do reads starting after ACK see?
2. **Durability:** after crashes, do ACKed writes survive per policy?
3. **Idempotency:** does re-sending the same `operationId` cause a second side effect?

A write served from memory can be fast without durable persistence; a system can be linearizable while running yet still lose data on crash if policy allows. Conversely, a durable stale replica can return old reads even after newer state committed elsewhere.

Sample ACK policy table:

| ACK | May Imply | Does Not Automatically Guarantee |
|---|---|---|
| `RECEIVED` | Server received request | Committed |
| `QUEUED` | Command stored per queue policy | Business state updated |
| `APPLIED_LOCAL` | Applied on one node | Other replicas received it |
| `COMMITTED_QUORUM` | Protocol confirmed via quorum | Multi-object invariants outside transaction |
| `BUSINESS_CONFIRMED` | Business action complete per contract | Exactly-once email/payment side effects without design |

Name responses strictly after **what is actually guaranteed**.

## 22. Safety Differs from Security and Privacy

Correctness of consistency histories does not replace:

- Authenticating caller identity.
- Tenant/role authorization.
- Encryption at rest and in transit.
- Audit trails and retention policies.
- Data deletion rights, masking, and secret management.
- Backups/restores and incident response.

A strict-serializable system can still **leak user data** if APIs skip `tenantId` checks. An eventually consistent system can keep access tightly secured with proper authorization.

Conversely, when permissions change during a partition, continuing to allow operations from **overly stale cached permissions** violates an application security invariant. In that case, include **authorization freshness** in your safety requirements rather than treating it as unrelated.

## 23. API Design Pattern with Explicit Response States

A reservation workflow can expose three clear states:

```text
PENDING:
    Request recorded; stock not yet definitively held.

CONFIRMED:
    Stock hold secured at the authority.

REJECTED:
    Confirmed unable to hold stock per policy.
```

Flow:

```mermaid
flowchart TD
    A[POST reservation with operationId] --> B{Safe commit path available?}
    B -->|Yes| C[Conditional write / transaction]
    C -->|Applied| D[CONFIRMED with commit token]
    C -->|Conflict or out of stock| E[REJECTED]
    B -->|No| F{Pending queue permitted?}
    F -->|Yes| G[Persist PENDING durably per contract]
    G --> H[Worker waits for authority recovery]
    H --> I{Commit succeeds?}
    I -->|Yes| D
    I -->|No| E
    F -->|No| J[503 UNAVAILABLE / Retry-After]
```

On the PENDING branch:

- The API must never return `CONFIRMED` without proof.
- Queues can fill up; reject rather than buffering infinitely.
- `operationId` lets retries avoid creating duplicate reservations.
- Provide a status endpoint for clients to check progress.
- Enforce TTL/deadlines so expired commands never apply late.
- Workers must revalidate stock and order state at commit time.
- Notifications and UI must handle uncertain intermediate states.

**Accepting a request differs from completing it.** Preserving safety requires reflecting that boundary accurately in the API contract.

## 24. HTTP Status Codes Do Not Prove Consistency on Their Own

Example:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operationId": "R-101",
  "status": "PENDING",
  "finalized": false
}
```

This keeps command intake running yet **must not count as reservation completion** if the SLO defines success as `CONFIRMED`.

Another response:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/json

{
  "error": "CONSISTENCY_AUTHORITY_UNAVAILABLE",
  "operationId": "R-101"
}
```

`Retry-After: 2` is a retry hint if deadline remains and the op is retry-safe; it **does not guarantee the DB recovers in two seconds**. Never signal "retry forever," as that triggers retry storms.

In practice, HTTP status codes must align with your project's API contract. What matters for consistency is **how far outcomes are verified**, not merely returning a 2xx code.

## 25. Timeout After Commit: Never Guess It Failed

Timeline:

```text
T1: Client sends reserve operationId=R-101.
T2: Database commits reservation.
T3: Network drops the response.
T4: Client sees TIMEOUT.
```

The client does not know if the request committed. Retrying with a **new `operationId`** risks creating a second reservation or deducting stock twice.

Proper design:

1. Generate `operationId` before sending.
2. Record `operationId` alongside the source mutation inside an atomic scope or recoverable protocol.
3. On timeout, look up status by `operationId`.
4. If already committed, return the stored result.
5. If uncommitted and policy allows, run bounded retries reusing the same `operationId`.
6. If still unresolved, keep `UNKNOWN/PENDING_RECONCILIATION` rather than fabricating `FAILED`.

**Both safety and progress matter:** avoid applying twice while ensuring users eventually learn the outcome.

## 26. Retries Can Hurt Availability Instead of Helping

When requests fail due to missing quorum:

```text
1,000 initial requests/s
    -> 1,000 connection/quorum errors

Each client retries 3 times immediately:
    -> +3,000 attempts/s

Total hitting backend:
    4,000 attempts/s
```

This spikes connections, queues, CPU, and timeouts right when the system needs to recover. A service trying to look "more available" via retries can trigger a **retry storm**, prolonging the outage.

Mitigations:

- **Capped exponential backoff + jitter.**
- **Max attempts** and overall deadlines.
- **Retry budgets** on clients/services.
- Separate **version conflicts**, **throttling**, **unknown commits**, and business errors.
- Per-tenant / per-operation rate limits.
- Bounded queues and admission control.
- Circuit breakers on failing dependencies.
- Never retry the exact stale payload after an OCC conflict without re-reading and recomputing.

Retries cannot manufacture quorum or authority. While a partition persists, repeating calls creates load without creating consistent state.

## 27. Defining Availability SLOs Around Business Correctness

An SLO saying "99.9% of requests return under 500 ms" fails to ask **whether requests returned the right outcome**.

For a payment endpoint:

```text
POST /payments
  Success = COMMITTED exactly once,
            no overspend, and recorded operationId.

202 PENDING:
  Must not count as final payment completion,
  unless the SLO strictly measures command intake.

503:
  Failed at API layer,
  potentially the right safety-preserving decision.
```

Publish at least:

| Metric | Question |
|---|---|
| **Accepted rate** | How many requests were recorded? |
| **Committed success rate** | How many business ops finished accurately? |
| **Rejected due to invariant** | How many were validly rejected? |
| **Unavailable rate** | How many failed due to missing authority/resources? |
| **Pending completion age** | How long do PENDING commands wait? |
| **p95/p99 latency** | How long does business completion take? |
| **Safety violations** | Any duplicate bookings, oversells, or stale strong reads? |
| **Unknown outcomes** | How many timed-out requests remain unverified? |

A single invariant violation may be **unacceptable even once**, whereas API availability can have an error budget. These are two different goal types; never trade a safety bug for extra HTTP 200s and call it an improvement.

## 28. Formulas for Availability and Safety Violations

A business SLO might be defined as:

\[
\text{CommittedAvailability} =
\frac{\text{Valid requests completed accurately and on time}}
{\text{Total valid requests in measurement scope}}
\]

Denominator definitions must state whether **requests rejected for business invariants** are excluded or treated as good. For instance, `OUT_OF_STOCK` is not an outage when inventory is genuinely zero; it can count as handled properly even though no sale happened.

A safety metric:

\[
\text{DoubleBookingViolations} =
\#\{\text{seats with more than one active confirmation}\}
\]

Target:

```text
DoubleBookingViolations = 0
```

However, **seeing 0 in monitoring is not mathematical proof of safety**. Logging gaps, missing audits, flawed definitions of "active," or untested failure scenarios can hide bugs. Run adversarial tests and history audits.

### Never Lump Errors into One Generic Code

```text
VERSION_CONFLICT      -> state changed concurrently.
BUSINESS_REJECTED     -> invariant/rule forbids it.
UNAVAILABLE           -> missing authority/resources.
UNKNOWN_OUTCOME       -> unsure if commit occurred.
APPLIED               -> completed per contract.
PENDING               -> accepted, not yet finalized.
```

Clear codes let clients choose properly between re-reading, showing business errors, backing off, or polling status.

## 29. Why a Request "Still Succeeds" Yet Violates Safety

Common failure patterns:

**1. Stale read of price/stock.**

```text
Source: price=120,000 committed.
Lagging replica: price=100,000.
API creates order using replica price without checking authority.
```

If orders must charge the latest confirmed price, the API broke contract. If the product offers a "15-minute price lock" via quote tokens, protect quotes explicitly rather than reading stale cache.

**2. Lost update.**

Two writers read `version=3` and overwrite the whole object without CAS. One silently clobbers the other.

**3. Double spend / double reservation.**

Two regions confirm the same scarce resource.

**4. Split-brain.**

Old and new leaders both accept writes without fencing.

**5. Duplicate side effect.**

Timeouts trigger payment retries with a fresh `operationId`.

**6. Resurrected deleted data.**

A long-offline replica replays old values after tombstones were prematurely purged.

**7. Cross-document write skew.**

Two independent transactions read a shared invariant and write separate records into a forbidden combined state.

Every one of these can happen while the system **returns fast responses**. Speed never replaces correctness verification.

## 30. Why a Safe System Fails to Complete Requests

Conversely, a correct system may temporarily fail requests due to:

- Insufficient quorum to confirm a write.
- Only stale replicas reachable, unable to serve strong reads per contract.
- Ongoing leader election or unconfirmed fencing.
- Transaction coordinator recovering commit state.
- Rate limits or circuit breakers protecting stability.
- Lock/transaction contention exceeding deadlines.
- Cross-region partition blocking read barriers.
- Encryption keys or authorization authority unreachable, failing closed.

These responses do not mean data is corrupted. They signal the service **cannot prove required conditions to finish a strong operation** at that moment.

At the same time, saying "it's safe so slowness is fine" is lazy. Engineer **failovers, traffic routing, degraded reads, and recovery plans** to minimize downtime without breaking invariants.

## 31. Classifying Features by Risk Level

| Feature | Key Invariant | Serve Stale/Local During Partition? | Common Design Options |
|---|---|---|---|
| Read old posts | Never expose unauthorized data | Yes, if auth/freshness allows | Cache with TTL/age |
| Record reaction | No duplicates per operation | Yes, with merge/dedup | CRDTs / event logs |
| Save draft | No loss of ACKed edits | Local pending if contract clear | Durable local log + sync |
| Update address | Avoid silent overwrites | Pending intake, merge later | OCC / field conflicts |
| Payment capture | Never charge twice | Never confirm without authority | Idempotent strong commits |
| Hold inventory | Never exceed quota | Within granted escrow rights | Conditional reservations / escrow |
| Sell unique seat | Never sell twice | Usually needs single authority | CAS / unique seat claims |
| Read dashboard | Freshness within SLA | Yes | Eventual read models |
| User-requested deletion | Never resurrect past policy | Queue deletion intent safely | Tombstones / version fencing |
| Admin role change | Never honor revoked access | Favor fail-closed | Strong auth state / read barriers |

This table is not a rigid decree for every product. What matters is **defining acceptable divergence** and the fallout of a wrong confirmation.

## 32. DynamoDB: Strong Reads, Transactional Writes, and GSIs Are Distinct Paths

In DynamoDB, never assume from the brand name that every operation shares one consistency level:

- **Table `GetItem`/`Query`** supports configurable read consistency per API capability.
- **Global Secondary Indexes (GSIs)** update asynchronously; GSI reads can miss newly committed changes briefly.
- **`ConditionExpression`** guards a single item when preconditions no longer hold.
- **`TransactWriteItems`/`TransactGetItems`** have their own scope and item/size limits.
- **Global tables / multi-region** require checking replication and conflict-resolution modes for your deployment.

Example:

```text
Source item:
    stock=0 after committed reservation.

GSI/search-like read path:
    may still report stock=1 briefly.

If client trusts GSI output to place an order
without a conditional check at the source:
    risk of false confirmation.
```

The right design uses **conditional writes/transactions on the authority** for stock invariants, while GSIs power discovery with clear freshness bounds. When requests hit throttling or conditional check failures, classify errors accurately instead of retrying everything as network faults.

**Never use consumed capacity units to infer safety or commit timing.** Those are resource metrics, not proof of a linearizable history.

## 33. Cassandra/ScyllaDB: Consistency Levels Do Not Enforce Every Invariant

In Cassandra/ScyllaDB, read/write consistency levels govern **how many replicas participate or acknowledge** per protocol, while LWTs provide conditional operations within supported bounds.

Example CAS/LWT update:

```sql
UPDATE inventory_by_sku
SET available = ?, version = ?
WHERE tenant_id = ?
  AND sku = ?
IF version = ?;
```

If `[applied] = false`, the precondition failed; never force-write stale state. If a node cannot satisfy the required consistency/quorum, it returns unavailable/timeout rather than confirming baselessly.

Distinguish clearly:

- **Quorum reads/writes** are not automatically serializable transactions across arbitrary partitions.
- **LWTs** do not automatically span arbitrary tables or multiple partitions.
- Replication, repairs, and tombstones govern **durability and deletion safety**.
- Broad scans using `ALLOW FILTERING` add no correctness guarantees.
- Topology, pending repairs, timestamp conflicts, and read/write paths all affect outcomes.

Never conclude "QUORUM + QUORUM = all workflows safe" when workflows span two documents sharing an invariant or mix protocols.

## 34. MongoDB: Read Concern, Write Concern, and Transactions

MongoDB offers read concern, write concern, sessions, and transactions depending on topology and version. Each answers a different question:

| Mechanism | Core Question |
|---|---|
| **Write concern** | At what level must writes be acknowledged? |
| **Read concern** | Which committed/snapshot state may reads observe? |
| **Read preference** | Which node serves reads? Can it lag? |
| **Sessions / causal consistency** | Which intra-session orderings are preserved? |
| **Multi-document transactions** | Which reads/writes commit atomically together? |
| **Version/CAS filters** | Are lost updates prevented on single-document writes? |

Example single-document CAS:

```javascript
const result = db.orders.updateOne(
  {
    tenantId: "T1",
    orderId: "O-100",
    version: NumberLong("12")
  },
  {
    $set: { status: "PAID" },
    $inc: { version: NumberLong("1") }
  }
);

if (result.matchedCount === 0) {
  // Do not overwrite; check conflict or missing record.
}
```

Version conditions reject stale payloads on that document. For multi-document changes, analyze transactions, isolation, and cross-document invariants explicitly. Lagging secondary reads are not automatically equivalent to authoritative reads.

Never assume every `readConcern`/`writeConcern` combination holds identical end-to-end guarantees across failovers; verify against your exact version and API contract.

## 35. Redis: Fast In-Memory Replies Still Require Consistency Distinctions

Redis delivers low latency for in-memory operations. Scripts or atomic commands can guard invariants within one key/hash-slot scope:

```lua
-- KEYS[1]: inventory key
-- ARGV[1]: requested quantity
local stock = tonumber(redis.call("GET", KEYS[1]) or "0")
local requested = tonumber(ARGV[1])

if requested == nil or requested <= 0 then
    return {0, "INVALID_QUANTITY"}
end

if stock < requested then
    return {0, "OUT_OF_STOCK"}
end

redis.call("DECRBY", KEYS[1], requested)
return {1, "RESERVED"}
```

This script checks and deducts atomically on one authority within Redis's scope, yet **lacks idempotency**—timeouts/retries can deduct twice. Nor does it prove durability or strict serializability across Redis shards or regions.

Limits to watch:

- **Replica reads** can lag depending on replication mode.
- **Failover** and persistence policies must be audited.
- Multi-key scripts/`MULTI` in Redis Cluster carry hash-slot constraints.
- Critical orders need `operationId`/uniqueness and recovery workflows.
- Never make an eventual Redis cache the sole inventory authority unless source data and sync protect invariants.

A 1 ms GET is still wrong if it returns stale data on an endpoint promising freshness.

## 36. Active-Active, LWW, and the Risk of "Both Sides Succeeded"

In multi-region active-active setups, each region accepts local writes:

```text
Region A:
    customer.phone = "0900..."
    ACK local.

Region B:
    customer.phone = "0911..."
    ACK local.
```

Upon reconnection, a last-write-wins (LWW) policy selects one value by timestamp or version resolution.

If the API promises only "eventual LWW state," that matches specification. If the API promises **zero loss of confirmed updates**, LWW breaks expectations.

### Clocks Do Not Create a Global Business Order

- Host clocks drift apart.
- Timestamps collide or invert under clock skew.
- Wall-clock write time in one region does not prove causal order.
- A post-timeout retry can arrive after a newer operation.
- Matching version numbers do not mean identical histories.

When domains must preserve all intents, consider **append-only logs + `operationId` + conflict resolution**, or single-writer entity ownership. Even append-only events require deduplication, retention, ordering, and replay semantics.

## 37. Consistency Budgets Instead of a Single Label

A practical application can publish:

```yaml
operations:
  view_catalog:
    consistency: eventual
    maxAcceptableStalenessSeconds: 30
    fallback: cached_response
  update_profile:
    consistency: optimistic_conditional_write
    onConflict: require_reconciliation
  reserve_inventory:
    consistency: authoritative_conditional_write
    onNoQuorum: unavailable_or_pending
  create_payment:
    consistency: transactional_authority
    idempotencyKeyRequired: true
    onUnknownCommit: reconcile
  analytics_dashboard:
    consistency: event_driven_read_model
    freshnessSloSeconds: 120
```

This is an **illustrative contract template**. Verify every level against real DB/SDK/topology capabilities. One API can expose multiple read modes—such as `GET /orders` for normal UI and `GET /orders/authoritative` for business checks.

A **consistency budget** invests strong guarantees where invariants demand them and allows bounded staleness elsewhere. It never waives authorization or durability obligations.

## 38. Intentional Degraded-Mode Design

When connectivity to the authority drops, applications can preserve partial UX:

```text
Catalog GET:
    serve cached content, display "last updated".

Cart edits:
    save draft locally, do not promise held stock yet.

Checkout:
    temporarily disable CONFIRM if safe reservation is impossible.

Payment:
    show PENDING if safely queued,
    never display CHARGED before confirmation.

Notifications:
    enqueue idempotent events, send on recovery.
```

Policy table:

| API | Normal Mode | Authority Unreachable | Post-Recovery |
|---|---|---|---|
| Browse catalog | Use cache | Labeled stale reads | Refresh/revalidate |
| Edit draft | Local/remote sync | Local pending | Merge/conflict UI |
| Reserve stock | Conditional commit | Reject or pending | Recheck quota and commit |
| Payment | Transaction + idempotency | Never confirm unverified | Query `operationId` |
| Analytics | Event-driven read | Show snapshot/lag | Catch up events |
| Admin role changes | Strong authority | Fail closed if unverifiable | Controlled audit/replay |

The whole system need not go dark when one strong endpoint stalls. **Shrinking blast radius** improves practical availability without silently lowering safety on risky operations.

## 39. Read Repair, Anti-Entropy, and Reconciliation

In systems permitting temporary replica divergence, recovery typically involves:

1. Identifying versions/events committed or received on each side.
2. Comparing via version vectors, timestamps, log positions, or engine metadata.
3. Merging per domain policy.
4. Deduplicating replayed `operationId`s.
5. Applying tombstones/delete markers without resurrecting deleted state.
6. Issuing compensating actions when tentative promises were made and must unwind.
7. Auditing invariants post-reconciliation.
8. Surfacing unresolvable conflicts for intervention.

**"Eventual consistency" does not mean blindly overwriting one node with another.** Deletes can revert if deletion markers are mishandled. A payment overwritten by LWW requires ledger reconciliation—you cannot just "merge JSON."

Define upfront **which operations may merge** and **which must never execute without authority**.

## 40. Test Safety and Availability with Two Separate Question Sets

A system can have high availability SLOs with poor safety, or solid safety with painfully slow failover. Test both in parallel.

### Safety Tests

- Two writers holding the same seat/stock unit: can both receive commits?
- A read starting after a completed strong write: can it return stale state?
- Two transactions updating separate documents: can they break a shared invariant?
- Post-commit timeout followed by retry: does a duplicate business effect occur?
- Long-offline replica rejoining: can deleted data resurrect?
- Old leader writing after failover: does fencing block it?
- Cached read feeding business logic: can stale cache approve an invalid action?
- HTTP 202: does the UI mistakenly treat it as committed?

### Availability / Progress Tests

- When one node dies, what share of requests keep succeeding?
- When a node group loses quorum, do clients get fast, clear errors?
- How long does failover take, and how much does p99 spike?
- Up to what limit does the pending queue keep accepting?
- On reconnection, how fast does backlog drain?
- Do retry budgets stop retry storms?
- Do small tenants stay served when a large tenant spikes traffic?
- When strong ops fail, do degraded endpoints still hit SLAs?

A test checking only "did we get an HTTP response?" ignores safety. A test checking only final converged state misses stale reads and duplicate confirmations emitted mid-partition.

## 41. Fault-Injection Experiment: Split Three Replicas 2–1

Hypothetical setup:

```text
R1, R2, R3 are replicas for the same data scope.
R1 and R2 communicate normally.
R3 is isolated from R1/R2.
```

Steps:

1. Write X=0; verify healthy baseline and initial state.
2. Inject a controlled 2–1 network partition in the test environment.
3. Send strong write `X=1` to group R1–R2.
4. Send strong read to R3 via the API promising strong reads.
5. Log invocations, responses, timeouts, error codes, and topology.
6. Have another writer attempt `X=2` at R3.
7. Heal the network and wait for protocol replication/recovery.
8. Read final state and verify operation history.
9. Repeat with the pre-partition leader sitting in R3.
10. Repeat with packet loss, severe latency, and failovers.

In a **sound strong protocol**, the quorum group continues while R3 refuses writes and non-contract strong reads. Exact outcomes depend on protocol, role, and commit semantics.

### Do Not Try to Force Every Request to Succeed in Tests

If R3 returns unavailable in steps 4–6, that can be **correct safety-preserving behavior**. Tests must evaluate together:

- Were there any safety violations?
- Which group kept serving?
- Were errors accurate and non-misleading to clients?
- Post-recovery, do data order and operation status match?

## 42. Record Histories Rather Than Snapshotting Only Final State

An operation history can log:

```json
{
  "operationId": "op-002",
  "client": "client-B",
  "type": "READ",
  "key": "X",
  "invocationOrder": 42,
  "responseOrder": 45,
  "result": {
    "status": "SUCCESS",
    "value": 0
  }
}
```

Use reliable **happens-before** tracking across clients rather than comparing skewed machine wall clocks. For instance, Client B starts only after receiving a commit signal from Client A—establishing verifiable real-time order.

Example violation:

```text
T1: WRITE X=1 -> COMMITTED.
    (Client A receives response first.)

T2: READ X -> 0.
    (Client B starts only after signal from A.)
```

Within the same linearizable read/write API, that history is invalid. A test checking only **X=1 after reconnection** completely misses the violation at T2.

History checkers like **Jepsen/Elle** can help when appropriate, provided you validate checker assumptions, instrumentation, and operation scope. Zero observed bugs in one run never proves a system is universally safe across all executions.

## 43. Fault Matrix to Test

| Failure | Safety to Verify | Progress / Availability to Measure |
|---|---|---|
| 2–1 partition | No two authorities commit conflicting state | Which side keeps serving? |
| Leader crash after commit | No lost confirmed writes beyond durability contract | How long does failover take? |
| Old leader rejoins | Fencing blocks stale leader | Time to resume |
| Read replica lag | Strong API never returns stale | Stale API carries freshness label |
| Timeout after commit | Zero duplicate operations | Time to resolve UNKNOWN |
| Thousands of CAS conflicts | Zero lost updates | Retry rate, p99, queue depth |
| Disk full | No false durability ACKs | When rejections start; recovery |
| CDC backlog | Source invariants remain intact | Read-model lag |
| Cache invalidation failure | Stale state never drives strong decisions | Fallback latency |
| Replica with old tombstones | Zero resurrections | Repair convergence |
| High network latency | No out-of-order conflicting commits | Timeouts / throughput |
| Traffic bursts | Never skip preconditions under load | Load shedding and fairness |
| Prolonged region disconnect | Escrow quotas never overspent | Pending request backlog |
| Clock skew | Never breaks leader leases or version order | p99 / commit wait if applicable |

Run fault-injection tests only in approved environments isolated from production. Record exact versions, topology, read/write modes, and test datasets.

## 44. Evaluate by Data and Contracts, Not Just CP/AP Labels

Useful specification template:

```yaml
system:
  domain: reservations
  replicaCount: 3
  writeAuthority: quorum_protocol
  readPaths:
    authoritative:
      contract: linearizable
    catalog:
      contract: bounded_staleness
  outagePolicy:
    lostQuorum:
      reservations: unavailable
      drafts: pending_local
  idempotency:
    required: true
  safetyInvariants:
    - "no duplicate committed reservation for a seat"
  metrics:
    - committed_success_rate
    - safety_violation_count
    - quorum_unavailable_requests
    - pending_age_seconds
    - failover_duration
```

This is a **design specification template**, not configuration syntax for any product.

When evaluating a NoSQL system, ask:

1. Does linearizability/serializability apply to **one key, one partition, or multiple items**?
2. Do transactions span shards or regions?
3. Is default reading from leader, follower, eventual, or strong?
4. What conditions trigger write ACKs?
5. When quorum is lost, which APIs reject and which keep serving?
6. If local writes are accepted, how are conflicts resolved afterward?
7. Are retries after timeouts safe?
8. Can stale caches affect business decisions?
9. Can PENDING states and commits be observed and audited?
10. Do fault tests verify these promises within the chosen scope?

## 45. Java Pseudocode: Separating "Applied" from "Unavailable"

A reservation service can return an explicit sealed outcome instead of a generic boolean:

```java
public sealed interface ReservationOutcome
        permits Applied, BusinessRejected, Unavailable,
                Pending, UnknownOutcome {
}

public record Applied(
        String reservationId,
        long committedVersion) implements ReservationOutcome {
}

public record BusinessRejected(
        String reason) implements ReservationOutcome {
}

public record Unavailable(
        String reason,
        long retryAfterMillis) implements ReservationOutcome {
}

public record Pending(
        String operationId) implements ReservationOutcome {
}

public record UnknownOutcome(
        String operationId) implements ReservationOutcome {
}
```

Illustrative Java using sealed interfaces/records, **not a complete runnable program**. Meanings:

- `Applied`: proof of business commit.
- `BusinessRejected`: invariant forbids the operation.
- `Unavailable`: cannot process safely right now.
- `Pending`: command accepted into workflow, not yet committed.
- `UnknownOutcome`: unsure if write committed; must look up `operationId`.

Logic:

```java
ReservationOutcome reserve(ReserveCommand command) {
    validate(command);
    authorize(command);

    if (!authority.canProveCommitCapability()) {
        if (pendingQueue.isDurablyAvailable()) {
            return pendingQueue.enqueueIdempotently(
                command.operationId(), command
            );
        }

        return new Unavailable(
            "AUTHORITY_UNAVAILABLE", 1000
        );
    }

    try {
        return authoritativeStore.reserveConditionally(
            command.operationId(),
            command.seatId(),
            command.expectedVersion()
        );
    } catch (CommitOutcomeUnknown ex) {
        return new UnknownOutcome(command.operationId());
    }
}
```

This is **domain pseudocode**: `authority`, `pendingQueue`, `authoritativeStore`, and exceptions must be implemented against real protocols. Crucially, **never report `Applied` merely because a request was sent or the local node is alive**.

### Implementation Notes

- There is a race window between `canProveCommitCapability()` and `reserveConditionally`; **the store itself must still enforce atomic authority/conditional checks**.
- Idempotency records must share the commit boundary or use a matching recovery protocol.
- Never allow clients to spoof `tenant` or unauthorized `seatId`.
- If the queue lives only in RAM and disappears on node crash, never call it "durably accepted."
- `retryAfterMillis` is a hint, not a guarantee the system recovers on schedule.
- On older Java versions without sealed interfaces/records, use equivalent classes/interfaces.

## 46. Acceptance Criteria: Measuring Both Goals

Ticketing system example:

| ID | Criterion | Evidence |
|---|---|---|
| AC-01 | Never commit two reservations for the same seat | Concurrent booking + audit |
| AC-02 | No stale reads after strong commit on authoritative API | Real-time history test |
| AC-03 | Missing quorum creates zero minority confirmed writes | Partition test |
| AC-04 | Old leader cannot commit after losing authority | Fencing / failover test |
| AC-05 | Pending is never presented as committed | API / UI contract test |
| AC-06 | Post-timeout retries create zero duplicate reservations | OperationId test |
| AC-07 | Post-heal reconciliation preserves invariants | Anti-entropy / repair test |
| AC-08 | Graceful degradation for catalog/drafts per policy | Partial outage test |
| AC-09 | Version conflicts distinct from quorum unavailable | API error mapping test |
| AC-10 | p95/p99 and committed availability meet SLOs | Load test with fault injection |
| AC-11 | Queues are bounded and handle expired commands | Pending / backpressure test |
| AC-12 | Safety violations independently audited | Reconciliation / ledger check |
| AC-13 | Stale caches never drive stock/payment authority | Source-of-truth integration test |
| AC-14 | Prolonged region-disconnect policy defined and drilled | Network partition recovery drill |

Set latency, success-rate, and pending-age bounds to match real needs. Never accept a "< 1% safety violation rate" for an invariant that the business requires to be absolute—nor claim infinite retries are a valid way to raise availability.

## 47. Practice Exercise 1: Choosing Behavior During Outages

A store runs across two regions, each displaying product inventory. During a 5-minute disconnect:

```text
SKU-A:
    Only 1 item left, no pre-allocated quota.

SKU-B:
    100 items in stock.
    Escrow rights pre-split: Region 1 = 60, Region 2 = 40.

Catalog:
    Prices/images may lag up to 30 seconds.

Payment:
    Each operationId must be charged exactly once.
```

Tasks:

1. May SKU-A confirm purchases in both regions if zero oversell is required?
2. May SKU-B confirm within granted escrow rights?
3. When Region 1 exhausts its rights while Region 2 has surplus, how should Region 1 respond?
4. May Catalog serve stale cache, and what must it display?
5. How must post-send payment timeouts be handled?

**Solution hints:**

- SKU-A must not let both sides confirm without a single-unit protection protocol.
- SKU-B can proceed within escrow quotas if rights and consumption persist safely.
- Once local rights run out, return unavailable/pending or forward to authority; never exceed quota.
- Catalog serves cache within freshness contract, displaying data age.
- Payments require `operationId` and outcome lookup; never unconditionally re-charge.

## 48. Practice Exercise 2: Classifying Safety vs. Availability Faults

Classify these events:

| Event | Primary Issue Type |
|---|---|
| API returns 503 to minority lacking quorum | **Availability/progress** limited; preserves safety |
| API returns 200 to two orders buying the same sole seat | **Safety violation** if only one seat exists |
| Strong read returns stale value after completed write | **Safety/linearizability violation** within contract |
| GET catalog returns 10 s stale cache; policy allows 30 s | **Not a violation**; satisfies bounded-staleness contract |
| DB commits yet client times out | **Unknown outcome**; insufficient to claim safety or commit failure |
| Queue holds command 10 min before running; SLO is 1 min | **Liveness/latency SLO** breach; verify pending correctness |
| Replicas converge after partition despite earlier double sale | Safety was violated earlier; later convergence doesn't erase it |
| Atomic Redis script loses ACKed write on failover outside durability contract | **Durability failure** |
| Write uses valid CAS yet caller modifies another tenant | **Authorization/security failure** |
| Read-only transaction sees new A and old B in atomic transfer | Potential **isolation/transaction safety violation** under contract |

This exercise separates **availability, logic correctness, durability, and security** instead of labeling everything a "consistency issue."

## 49. Practice Exercise 3: Designing Policy Without Quorum

Assume a 3-replica cluster:

```text
R1 + R2 can communicate.
R3 is isolated.
Protocol requires majority for strong writes.
```

Write policies for:

1. `PUT /seats/A12/confirm` sent to R3.
2. Strong read `GET /seats/A12` sent to R3.
3. `GET /catalog` allowing 60 s staleness.
4. `POST /drafts` allowing local pending.
5. `POST /payments` with `operationId`.
6. Once R3 reconnects: how are local pending commands processed?

**Solution guide:**

- Strong confirm at R3 must never return committed without quorum/authority.
- Strong read at R3 must route/wait/reject per contract—never silently return stale.
- Catalog can return stale with age/freshness markers.
- Drafts can enqueue local pending with durable logs and conflict policies.
- Payments never confirm without commit proof; resolve unknown outcomes via idempotency.
- Pending requests revalidate once authority returns; handle expirations, duplicates, and reconciliation before marking committed.

## 50. Common Misconceptions

**"CAP requires picking two of three properties and you're done configuring."** In reality you must analyze partitions per API and data scope.

**"P is a feature you can toggle off to keep both C and A."** Networks fail even when apps wish they wouldn't; design fault behavior explicitly.

**"Returning HTTP 200 means available and data is right."** HTTP status codes prove neither business commits nor safety.

**"Returning 503 means data was lost."** Data may be completely safe while lacking authority to serve strong operations.

**"AP means data is always wrong."** Many operations merge safely under invariants or use escrow rights; define exact properties.

**"CP means every business flow is safe."** Single-key strong consistency does not protect multi-document invariants or external side effects.

**"Quorum R+W>N always guarantees linearizability."** You also need protocols, version/leader ordering, read barriers, topology, and fault handling.

**"Eventual convergence means every ACKed update is kept."** LWW can drop one of two concurrent write intents.

**"Enqueuing a request means it succeeded."** PENDING differs from COMMITTED; APIs and SLOs must separate them.

**"Timeout means the server didn't write."** The server may have committed with a lost response; use idempotency.

**"Just retrying increases availability."** Retry storms overload the system and stall recovery.

**"Strict consistency means data is always durable."** Linearizability/isolation differ from durability.

**"Read-your-writes means every client sees new writes."** Session guarantees do not automatically scale to global linearizability.

**"Stale caches are always fine."** Valid only when contracts permit, never for decisions requiring authority.

**"If final state ends up right, no error occurred."** Stale strong reads or double confirmations emitted earlier are unsafe histories, even if reconciled later.

**"Availability just means 99.99% uptime."** Define timely completion of operations and required consistency levels.

**"A database is CP/AP for every feature."** One product spans multiple read/write/transaction modes, topologies, and policies.

## 51. Business-Driven Decision Workflow

```mermaid
flowchart TD
    A[Identify API and business invariants] --> B[Define explicit success/commit semantics]
    B --> C{Does operation require global authority?}
    C -->|Yes| D[Design strong reads/writes, quorums, fencing]
    C -->|No| E[Evaluate local processing, CRDTs, or read models]
    D --> F{Authority currently reachable?}
    F -->|Yes| G[Conditional write / transaction]
    F -->|No| H[Reject, wait, or genuinely pending]
    E --> I[Define merges, freshness, and idempotency]
    G --> J[Return committed only with sufficient proof]
    H --> K[Return accurate status; never fake committed]
    I --> L[Accept locally under matching contract]
    J --> M[Test safety and liveness independently]
    K --> M
    L --> M
    M --> N[Measure p99, SLOs, failovers, and reconciliation]
    N --> O[Roll out with monitoring/audits]
```

Practical rollout steps:

1. **List forbidden invariant violations:** zero oversells, zero double charges, zero stale strong reads.
2. **Define scope:** keys, items, partitions, multi-object transactions, regions, caches, read models.
3. **Choose per-API consistency contracts:** linearizable, transactional, conditional, eventual, or bounded staleness.
4. **Define COMMITTED vs. PENDING:** which proof backs each state?
5. **Write the partition playbook:** what may each side do and never do?
6. **Pick conflict protocols:** quorum/leader fencing, version CAS, escrow, CRDTs, or reconciliation.
7. **Design unknown outcomes and idempotency:** retries never apply business effects twice.
8. **Separate safety, progress, durability, and security metrics:** never lump everything under "availability."
9. **Test fault injection and real-time histories:** never check only final states.
10. **Measure cost/latency:** p95/p99, failovers, pending age, retry load, and fairness.
11. **Communicate degraded modes to users:** never confirm unverified commits.
12. **Monitor long-term:** stale reads, reconciliation backlogs, split-brain, and invariant audits.

## Conclusion

In distributed NoSQL systems, **data safety** and **request progress** answer two different questions. **Safety** asks whether the system ever confirms a forbidden outcome or violates its promised consistency history. **Liveness/availability** asks whether the system continues completing operations within defined nodes, fault models, and deadlines.

The CAP theorem demonstrates that during a **network partition**, a system cannot simultaneously guarantee **linearizability** and **CAP-defined availability** across all separated sides. A group lacking authority may have to **wait on or reject strong operations to preserve safety**; a system accepting local writes must explicitly define **acknowledgment levels, conflict resolution, merges, idempotency, and invariant boundaries**. Many features can keep running via **freshness-bounded caches, pending workflows, CRDTs, or escrow**, yet never silently downgrade a hard confirmation into a tentative promise.

Evaluate the final system with **two independent bodies of evidence**: histories/tests proving zero anomalies or invariant violations, and metrics proving timely completion at published service levels. **A correct system does not always reply "success" during faults; a system that always replies "success" is not necessarily correct.** Sound architecture makes crystal clear what must be right, what can wait, and how to recover without breaking user trust.
