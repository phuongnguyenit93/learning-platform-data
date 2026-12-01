# Scope of an Operation and Conditions for Stating Guarantees

## 1. Introduction: "This Database Is Consistent" Is an Incomplete Statement

When designing distributed NoSQL systems, we frequently hear claims like:

- "MongoDB has transactions, so the system is consistent."
- "Cassandra uses QUORUM, so reads always return the latest data."
- "DynamoDB supports strongly consistent reads."
- "Redis executes atomic commands."
- "My system is CP."
- "My system is AP and always available."
- "Once a write is acknowledged, data can never be lost."
- "The system uses eventual consistency, so all stale read bugs are acceptable."

These claims mislead because **they omit the scope and conditions of the guarantee**.

A trustworthy guarantee must answer at least:

1. **Which operation?** Reading a key, writing a document, conditional update, transaction, index query, batch job, or an entire payment workflow?
2. **Which object(s)?** One item, one partition, one collection, one shard, multiple tables, or multiple services?
3. **Which clients?** One session, all clients in one region, or clients across all regions?
4. **Which timing order?** After write ACK, after commit, at a snapshot, or after replication finishes?
5. **Which mechanism?** Read/write concern, consistency level, transaction isolation, CAS, session token, or leader routing?
6. **Which failures?** Slow replica, process crash, lost node, network partition, lost availability zone, or lost entire region?
7. **Which assumptions?** Surviving replica count, quorums, clocks, topology, storage durability, and time bounds?
8. **Fallback behavior when unmet?** Wait, reject, time out, return stale data, reroute, or process asynchronously?

This lesson sits in the **CAP and Tradeoffs** chapter of the NoSQL Database module. Its focus is not ranking technologies as "CP or AP" with a static sticker, but **defining an operation's boundaries and the assumptions you must state before promising consistency, availability, or durability**.

### 1.1. Running Example

Suppose a ticketing platform has:

~~~text
Event: concert-42
Capacity: 100 seats

Client A: hold 1 seat
Client B: hold 1 seat
Client C: view remaining seats
Payment service: confirm payment
Search service: display available seats
~~~

Executing a counter update atomically **on a single item** does not imply:

- Two holds on **two different items** are atomic together.
- Payment and database commit belong to **the same transaction**.
- The search index reflects results immediately after the write.
- Every region observes the exact same count at the same instant.
- When the network splits in two, both sides can keep selling tickets without overselling.
- A freshly ACKed write survives losing an entire region.

**Every guarantee statement must be narrowed to the exact data path and failure mode it actually covers.**

### 1.2. Learning Objectives

After this lesson, learners will be able to:

- Distinguish **operation**, **request**, **transaction**, **session**, and **business workflow**.
- Explain CAP consistency as **linearizability** in the theoretical model and why it differs from the "consistency" in ACID.
- Accurately state the consistency–availability tradeoff during a network partition.
- Distinguish CAP availability from uptime/SLA and an HTTP error response.
- Identify the preconditions for atomic single-item writes, conditional updates, multi-item transactions, and session guarantees.
- Recognize read paths with distinct semantics: primary, secondary, GSI, cache, materialized view, and multi-region replicas.
- Apply this questioning framework to MongoDB, DynamoDB, Cassandra, Redis, and Azure Cosmos DB.
- Write a testable **consistency contract**, including failure model, scope, and timeout behavior.
- Analyze timeouts, retries, quorums, failovers, and data external to the database.
- Avoid extrapolating a narrow guarantee into an overpromised guarantee for the whole application.

---

## 2. "One Operation" Can Have Very Different Boundaries

A phrase like "save the order" may represent many steps, yet the DBMS does not necessarily treat all of them as **one atomic operation**.

### 2.1. Common Scopes

| Scope | Example | Guarantee Question |
|---|---|---|
| **One key/item** | `PutItem(order-9001)` | Is the write atomic on this exact item? |
| **One document** | Change `inventory.available` | Are the condition and update evaluated together? |
| **One partition** | Update multiple rows in a partition | How far does the system guarantee ordering/atomicity? |
| **One collection/table** | Query all `PAID` orders | Is there a consistent snapshot of the whole set? |
| **Multiple items** | Hold stock and create reservation | Do both commit or roll back together? |
| **Multiple partitions** | Deduct quota across two shards | Does a transaction span both? |
| **One session** | Write then read back from a replica | Do you get read-your-writes? |
| **Multiple sessions/clients** | Two users buy the last ticket | Are write conflicts and overselling prevented? |
| **Multiple regions** | Write in A, read in B | Is replication synchronous before ACK? |
| **Multiple services** | Database + payment + event bus | Are coordination and idempotency enforced? |
| **Report/export** | Read 10 million orders | Do pages share one snapshot or span multiple points in time? |

The word "operation" must be tied to **the concrete API call or unit of work the system actually guarantees**. You cannot default to "one HTTP request" as the unit, because one request can invoke multiple databases, queues, and external services.

### 2.2. Scope Illustration

~~~mermaid
flowchart TD
    A["POST /checkout"] --> B["Read shopping cart"]
    A --> C["Hold inventory"]
    A --> D["Create Order"]
    A --> E["Call Payment"]
    A --> F["Emit OrderCreated"]
    C --> G["Atomic update on Inventory item"]
    D --> H["Insert Order document"]
    F --> I["Message broker"]
    E --> J["Payment system"]
~~~

In this diagram, **the atomic update on Inventory** does not make all of `POST /checkout` atomic. If `Payment` succeeds while `Order` fails, the app needs a separate recovery or compensation workflow.

### 2.3. A "Success" Response Can Come from Different Layers

~~~text
HTTP 200 from API
  != database transaction committed
  != write received by all replicas
  != journal fsynced
  != search index updated
  != email/event sent
  != entire workflow completed
~~~

Each step has its own acknowledgment contract. A careful design names states explicitly—for example `ORDER_CREATED`, `PAYMENT_PENDING`, `PAID`, `FULFILLMENT_ACCEPTED`—rather than using a vague `SUCCESS` across non-atomic steps.

---

## 3. Defining the Start and End of an Operation

When evaluating consistency, represent operations as an **invocation/response history**.

Suppose a key `x` starts at 0:

~~~text
T0: Client A begins W(x=1).
T1: Server receives write.
T2: Server confirms commit.
T3: Client A receives ACK.
T4: Client B begins R(x).
T5: Client B receives result.
~~~

For strong consistency models like **linearizability**, the real-time order between **non-overlapping** operations is crucial.

If the write finished at T3 and the read began at T4, the subsequent read must agree with a sequential history placing the write before the read—unless another valid write intervened or a different scope/semantics was stated.

### 3.1. Overlapping Operations

~~~text
Client A: W(x=1)  [T0 ........ T4]
Client B: R(x)       [T2 ... T3]
~~~

The read starts while the write is still in progress. Under linearizability, the read may observe the state before or after the write, so long as a valid linearization point exists for each operation inside its invocation–response interval and the history obeys the object specification.

Do not conclude that every read concurrent with a write **must** return the new value.

### 3.2. Timeouts Do Not Determine Commit Outcomes

~~~text
Client sends write
Database commits
Response is lost
Client times out
~~~

The write may have happened even though the client never got an ACK. Therefore distinguish:

- `ACKNOWLEDGED`: satisfied the confirmation condition of the layer in question.
- `REJECTED/NOT_APPLIED`: proof exists that the operation was not applied.
- `UNKNOWN`: cannot yet determine whether it committed.
- `PARTIALLY_COMPLETED`: multi-step workflow finished only part of its steps, if the business contract models this state.

Never treat a network timeout as proof that the database rolled back.

### 3.3. Source Timestamp of the Result

An API might return "data as of snapshot T" or "latest data from primary." Those two statements differ:

- A snapshot reads a consistent state at a defined point within supported scope.
- A linearizable read imposes stricter **real-time ordering** on operations within the supported object/scope.
- An eventual read may omit a write recently confirmed elsewhere.

Timelines must reference **the actual data source queried**, not merely when the HTTP server received the request.

## 4. What Is Consistency in CAP?

In common CAP presentations, **C** refers to **linearizability / atomic consistency** of operations on a shared object (specifically read/write on a register) in the theoretical model. This is **not** all the meanings of "consistency" developers encounter.

### 4.1. Linearizability in Practical Terms

An operation history on an object appears as if each operation took effect atomically at some point between invocation and response; the ordering of any operation completing before another begins must be respected.

Example with key `x` initially 0:

~~~text
A: W(x=1) -> ACK
B: R(x)   -> 1
~~~

If B reads after A finishes and no new write occurs, returning 1 conforms.

~~~text
A: W(x=1) -> ACK
B: R(x)   -> 0
~~~

If both operations touch the same register and the contract promises linearizability, the second history violates it.

### 4.2. ACID Consistency Differs from CAP C

In ACID transactions, **consistency** usually means transactions preserve database invariants and business constraints—such as never decrementing stock below zero or creating duplicate usernames.

A database may perform atomic updates on individual documents without making every read across all replicas linearizable. Conversely, a key-value store may offer linearizable single-key operations without automatically preserving `available + reserved + sold = capacity` when the app updates separate keys outside a transaction.

**Never use CAP's "C" as a substitute for analyzing ACID transactions or business invariants.**

### 4.3. Single-Key Linearizability Differs from Multi-Key Serializability

| Guarantee | Object of Concern | Example |
|---|---|---|
| Atomic single-item update | One item/document | Check condition and decrement counter in same item |
| Linearizable key operations | One key/register | Read after completed write sees latest state per contract |
| Serializable transactions | Multiple ops in a transaction | Transaction history is equivalent to some serial order |
| Strict serializability | Transactions + real-time order | Transaction finishing before another must precede it |
| Snapshot isolation | Transactions reading a scoped snapshot | Does not inherently prevent all write skew |
| Causal consistency | Causal dependencies | Comments appear only with already observed parent items |
| Session guarantees | One logical session | Read-your-writes, monotonic reads |

Do not treat the guarantees in this table as a single interchangeable ladder: each has a different **scope and set of allowed anomalies**.

---

## 5. What Does CAP Say During a Network Partition?

CAP describes a tradeoff: in a distributed system model subject to **network partitions**, you cannot simultaneously guarantee **linearizability** and **CAP-defined availability** for every valid request on all non-failing nodes, on every side of the partition, across all possible histories.

Put more briefly: when parts of the system cannot communicate, one side may have to **wait on or reject some operations** to keep state consistent, or **continue serving operations** while accepting uncoordinated state across sides.

### 5.1. What Does Partition Mean?

In this context, a **network partition** is a communication fault preventing nodes that ought to coordinate from exchanging required messages within a duration unbounded by the system's assumptions.

It differs from:

- **Data partitioning / sharding:** splitting data by key for scale.
- **Table partitioning:** splitting a table into physical storage groups.
- **Normal network latency:** messages arrive within expected bounds.
- **Process crash:** a node genuinely stops running.
- **Throttling:** a service limiting rate or capacity.

These phenomena can occur together, yet "partition" in CAP specifically means **loss of communication between components that need to coordinate**.

### 5.2. How Is Availability Understood in CAP?

In the standard theoretical definition, every request sent to a **non-failing** node must eventually receive a valid response for the operation, rather than hanging forever due to the split network.

Key reminders:

- This is not 99.9% uptime or an HTTP 200 dashboard rate.
- Returning "cannot execute because quorum lost" may be **good API error handling**, yet it does not satisfy availability in the CAP sense of **valid completion of the operation**.
- A finite timeout stops the application from hanging forever, yet it does not turn a rejected write into an available write under CAP.
- Availability of **reads**, **writes**, **one key**, **one region**, or **one API** must be specified separately.

### 5.3. Partition Tolerance Is an Environmental Reality, Not an "Enable P" Switch

A real distributed system must decide what to do **when communication links split**. "P" is not simply a feature you omit to get "CA" while keeping full service on all sides of a partition.

If you assume the network never splits, you can design a system that is consistent and available under that assumption. When the network actually partitions, CAP's constraint applies to operations requiring cross-side coordination.

### 5.4. CAP Does Not Say You Must Pick Only One of C or A at All Times

When there is **no partition**, a system can provide both linearizable operations and high request availability. CAP does not claim you must sacrifice consistency or availability continuously.

The crux is that **when a network partition actually occurs** and clients reach different sides, strong CAP C and strong CAP A come into conflict.

---

## 6. Illustrating the CAP Tradeoff on a Single Key

Suppose two replicas hold the same key `seat-42`:

~~~text
Before failure:
  Replica A: seat-42 = FREE
  Replica B: seat-42 = FREE

The link between A and B breaks.
Client on side A wants to book seat-42.
Client on side B also wants to book seat-42.
~~~

### 6.1. Prioritizing Strong Consistency

~~~mermaid
flowchart LR
    CA["Client A"] --> A["Replica A"]
    CB["Client B"] --> B["Replica B"]
    A -. "Network partition" .- B
    A --> OK["Can serve if commit authority retained"]
    B --> NO["Must wait/reject when authority unverifiable"]
~~~

If the leader/quorum protocol grants commit authority to only one side, the other side cannot simultaneously confirm booking **the same seat** while preserving a safe linearizable history.

The outcome may be:

~~~text
Client A: reservation succeeded
Client B: unavailable / timeout / retry later
~~~

This trades off **booking availability** to protect the single-seat invariant.

### 6.2. Prioritizing Serving on Both Sides

If A and B independently return success:

~~~text
Client A: "You booked seat-42"
Client B: "You booked seat-42"
~~~

The system must resolve two conflicting confirmations once the network heals—requiring conflict resolution, compensation, or canceling one booking.

If the business contract promised **each seat is confirmed at most once**, two independent ACKs across both sides cannot both honor that contract in this model.

### 6.3. Not Every Operation Needs Coordination

Two clients writing to **two independent keys**, for instance:

~~~text
A: update profile:user-1
B: update profile:user-2
~~~

may not need to coordinate with each other for correctness **if** each key has appropriate serving authority. Never jump from "cluster is split" to "every operation must fail."

Operation scope is decisive: two disjoint operations are far easier to serve than two operations modifying **the same finite resource**.

### 6.4. Escrow and Pre-Allocated Rights

A system can pre-split quota:

~~~text
Total 100 tickets
Partition A granted right to sell 40
Partition B granted right to sell 60
~~~

During a partition, each side keeps selling **within its granted budget** without immediate communication; total sales never exceed 100.

This is not magic "beating CAP"—it **changes the object and pre-allocates rights**. When transferring additional quota between A and B, a safe coordination protocol is needed again.

---

## 7. Conditions for Writing a Testable Guarantee Statement

A well-formed statement has the structure:

> **For operation O**, over **scope S**, when a client uses **API/config M**, in **topology T** and under **failure model F**, if **preconditions P** hold and the operation receives **outcome R**, the system guarantees **property G**; when unable to meet it, it will **wait/reject/time out** per policy H.

Example:

> For a conditional update on **a single Inventory item**, the application decrements `available` only if the current value is sufficient under the DBMS's atomic operation. This protects **that item's** counter from going negative under concurrent writes; it **does not guarantee** that creating a Reservation record in another table is atomic unless wrapped in an appropriate transaction or protocol.

Another example:

> After an acknowledged write to a **DynamoDB base table** within the region and scope supported by the API, a **strongly consistent GetItem** on the exact same key can read the updated state; this **does not extend** to queries on an eventual GSI or cross-region replicas.

### 7.1. Guarantee Specification Template

~~~yaml
guarantee:
  name: "Inventory conditional allocation"
  operation: "Reserve(resourceId, quantity)"
  scope: "One authoritative Inventory item"
  preconditions:
    - "quantity > 0"
    - "resource exists"
    - "available >= quantity"
  mechanism: "Atomic conditional update"
  success_condition: "Database acknowledged requested write policy"
  property:
    - "available cannot be decremented below zero by this operation"
  exclusions:
    - "Reservation record in another item is not included"
    - "Search index visibility is not included"
    - "Cross-region failover durability requires separate analysis"
  on_unavailable: "Return retryable failure or unknown outcome; do not fabricate allocation"
~~~

This template is **illustrative engineering documentation**, not configuration syntax for a DBMS.

### 7.2. Seven Critique Questions

1. **Who is the source of truth?** Primary, a quorum, a base table, or a read model?
2. **Which exact operation?** `GetItem`, `Query`, `Scan`, update, transaction?
3. **What is the atomicity boundary?** One item or multiple items/partitions?
4. **What is the success condition?** Whose ACK, what commit, synced how far?
5. **Which read path?** Base table, secondary, cache, GSI, another region?
6. **What happens on network or node failure?** Wait, reject, or permit stale data?
7. **How is it verified?** Event histories, versions, transaction IDs, error rates, failover tests?

If you cannot answer these, you are not ready to promise a strong application-level guarantee.

---

## 8. Consistency Varies by Operation Type

The same DBMS can expose different consistency levels depending on the API.

### 8.1. Point Lookup

~~~text
GET user:42
~~~

Single-key reads may benefit from stronger or different mechanisms than wide queries. For example, a service may support strong reads on base items without supporting them on secondary indexes.

### 8.2. Range Query

~~~text
List the 100 newest Orders in a tenant
~~~

To claim "the 100 newest records," clarify:

- Which snapshot does the read observe?
- Is there a supporting index/sort order?
- How many partitions/shards does the query touch?
- Do concurrent inserts during execution appear?
- Across pagination, do pages share one snapshot?

Single-item atomicity **does not automatically give a range query a whole-dataset snapshot**.

### 8.3. Aggregate

~~~text
SELECT COUNT(*) across all PENDING records
~~~

A count query may scan partitions at slightly different points in time without snapshot support. Thus the returned total may not correspond to any single instant, even if individual items update atomically.

### 8.4. Conditional Update

~~~text
if available >= q:
    available -= q
~~~

Checking and mutating **inside one atomic unit** protects that item's invariant. Two separate steps—`read available` then `write`—are not equivalent.

### 8.5. Multi-Item Transaction

~~~text
Decrement Inventory
Create Reservation
Write OutboxEvent
~~~

If all three fall within a supported transaction scope, they can commit or roll back together. Still, transactions offer varying isolation levels; atomicity does not automatically mean serializability or strict serializability.

### 8.6. Side Effects Outside the DB

~~~text
DB commits Order
Payment provider charges
Message broker publishes
Email sends
~~~

These are multiple systems with independent ACK milestones. Achieving "workflow-wide exactly-once" requires extra protocols, idempotency, outbox/sagas, and reconciliation. Never project DB transaction guarantees onto external payments or emails.

---

## 9. Distinguishing Consistency, Atomicity, Isolation, and Durability

To scope statements accurately, avoid mixing properties from orthogonal axes.

| Property | Question | Common Design Tools |
|---|---|---|
| Atomicity | Do changes happen all together or not at all? | Transactions / atomic item ops |
| Isolation | How do concurrent transactions see each other? | Isolation levels, serialization, CAS |
| Linearizability | How do operations respect real-time ordering? | Scoped leader/quorum/consensus |
| Causal consistency | Are causal dependencies preserved? | Causal metadata / session tokens |
| Read-your-writes | Does the same session see its own writes? | Sessions / primary reads / watermarks |
| Durability | Which failures do ACKed writes survive? | WAL, fsync, replication, backups |
| Availability | Do valid requests keep getting served under faults? | Topology, quorums, failover policies |

### 9.1. Example: Atomic Source Write Without GSI Read-Your-Writes

An item updates atomically in the base table. An immediate query against a global secondary index may not see it yet. **Atomic source updates and eventual index visibility do not contradict each other** because they have different scopes.

### 9.2. Example: Read-Your-Writes Yet Still Overselling

Two clients each enjoy read-your-writes, yet both read `available=1` and write `available=0` via non-atomic checks. Each reads back `available=0`, yet there are **two reservations for one seat**.

RYW does not replace conditional allocation.

### 9.3. Example: Single-Key Linearizable Yet Non-Atomic Workflow

Key `stock:sku42` supports linearizable decrements. After decrementing stock, the service crashes before writing `reservation:res9`. The counter dropped, yet no reservation record exists for expiry cleanup.

What's missing is **a transaction/protocol spanning both keys**, not linearizability on the standalone decrement.

### 9.4. Example: Durable Yet Stale

A write is majority-committed and journal-synced per contract, yet a secondary replica has not applied the new entry. Reading from that secondary returns stale data. That is a **read consistency** issue, not necessarily a loss of durability.

---

## 10. Quorums: The Intersection Formula Is Not a Blank Check

In some replicated storage models with replication factor \(N\), we use:

- \(W\): replicas acknowledging a write.
- \(R\): replicas participating in a read.
- \(N\): replicas responsible for storing the data.

The condition:

\[
R+W>N
\]

ensures read and write sets **overlap numerically in at least one replica**.

Example:

\[
N=3,\quad W=2,\quad R=2,\quad R+W=4>3.
\]

### 10.1. Why Is Intersection Alone Insufficient?

To build a concrete guarantee on intersection, check:

- Do readers and writers share **the exact same membership and topology epoch**?
- At **what level** did replicas ACK the write: memory, journal, or durable commit?
- How does the read coordinator reconcile values across replicas?
- What ordering/version rules resolve concurrent writes?
- Are read repair, conflict resolution, or timestamps involved?
- Is the client reading within the same datacenter/region?
- Are quorums computed per-DC or cluster-wide?
- During failover, do newly promoted replicas preserve all committed writes?

**`R+W>N` is an intersection condition, not a proof of linearizability or transaction isolation for every system.**

### 10.2. Quorums Do Not Synchronize All Replicas Instantly

With \(W=2\), the third replica may still lack the write. A read touching only that replica or hitting a separate read model can still return stale data if the contract allows it.

### 10.3. Quorums Can Lose Availability on One Side of a Partition

In a 3-node cluster split 2–1, the 1-node side cannot reach a quorum of two. If writes require quorum, that side must wait or reject writes even though its node is healthy.

That is an expected tradeoff for preserving a consistent commit history, not automatically a bug.

### 10.4. Quorum Reads Have a Cost

Waiting for multiple replicas can increase:

- Network traffic.
- Tail latency.
- Exposure to slow replicas.
- Coordinator CPU and work.
- Timeouts when replicas are unreachable.

Never pick higher quorum levels merely because they sound "stronger"—know **which operations require them** and their SLO impact.

---

## 11. CAP Availability Differs from Service SLAs

An operations team may report "99.99% uptime" based on monthly successful requests. That is useful, yet it is not a direct statement about **availability in the CAP theorem**.

### 11.1. Two Measurements

**Operational availability** typically measures:

~~~text
successfulRequests / totalRequests
~~~

over a chosen time window, request class, region, and error definition.

**CAP availability** is the theoretical property that valid requests reaching non-failing nodes must eventually return successful operation responses, even under modeled network partitions.

### 11.2. Is Returning HTTP 503 "Available"?

From an API engineering perspective, HTTP 503 can be right: fail fast rather than return bad data. Yet if valid operations are continuously rejected for lack of quorum, the system does not provide **strong CAP availability** for that operation during the partition.

Do not conflate:

- Server process liveness.
- Bounded response time.
- Business success.
- CAP availability.
- SLA uptime.

### 11.3. Read Availability Differs from Write Availability

A node can continue serving **stale reads** while rejecting **writes**:

~~~text
GET profile -> 200 (older version, with freshness label)
PUT profile -> 503 (quorum unavailable)
~~~

Saying "the service is still up" is too vague; specify **read or write, strong or weak, and which scope**.

### 11.4. Availability Is Not Disproved by One Isolated Error

A system can meet a very high SLA in normal conditions while deliberately rejecting writes during a partition. There is no contradiction because those statements evaluate different properties.

---

## 12. "CP" and "AP" Are Shorthand Labels, Not Immutable Product Traits

In introductory literature, "CP" suggests **prioritizing strong consistency during partitions**, accepting rejection of some requests. "AP" suggests **continuing to serve requests during partitions**, accepting certain forms of divergence or stale reads.

However, a modern NoSQL product may support:

- Multiple per-request consistency levels.
- Primary vs. secondary reads.
- Single-item conditional writes.
- Multi-item transactions.
- Eventual secondary indexes.
- Asynchronous global replication.
- Session tokens.
- Region/partition-specific behaviors.

Hence a single label **cannot describe every operation of that product**.

### 12.1. Bad Phrasing

> "Cassandra is AP, so every write succeeds during a partition."

This ignores consistency level, replica count, topology, node state, and operation scope. A `QUORUM` write still fails when insufficient replicas are reachable.

### 12.2. Better Phrasing

> "With RF=3 and write consistency level ONE in the target datacenter, a request can be acknowledged after one qualifying replica responds. With CL=QUORUM, the coordinator requires enough responding replicas per Cassandra semantics; when unavailable, requests may time out or error. Visibility, durability, and failover guarantees must be evaluated separately."

### 12.3. One Application Can Choose Differently by Business Need

~~~text
Product feed:
  Allow bounded stale reads to increase availability.

Payment ledger:
  Prioritize strong commits/transactions.
  When quorum is missing, refuse rather than confirming payments blindly.

Search:
  Eventual index with a freshness SLO.

Session/profile:
  Session read-your-writes if required by product.
~~~

These are **per-path choices**, not a blanket claim that the entire system "is CP/AP" in all cases.

---

## 13. Consistency Scope Across a Single Document/Item

Many NoSQL systems offer strong atomic operations on **one item or document**.

Inventory example:

~~~json
{
  "_id": "sku-42",
  "capacity": 100,
  "available": 1,
  "held": 99
}
~~~

Two requests both reserve one unit:

~~~text
A: reserve(sku-42, 1)
B: reserve(sku-42, 1)
~~~

A conditional update:

~~~javascript
db.inventory.updateOne(
  {
    _id: "sku-42",
    available: { $gte: 1 }
  },
  {
    $inc: {
      available: -1,
      held: 1
    }
  }
);
~~~

In MongoDB, matching the condition and updating **the same document** is an atomic operation under product semantics. Two requests cannot both decrement `available=1` to valid states if both require that condition and data is updated properly.

### 13.1. Accurate Statement

> For an existing Inventory document and valid requested quantity, an `updateOne` with filter `available >= qty` modifies the document only if sufficient stock exists, because condition checking and updating on that document are atomic. Make no claims about a separate Reservation record unless it runs inside the same transaction.

### 13.2. Inaccurate Statement

> "MongoDB is atomic, so checkout can never oversell or lose Orders."

Single-document guarantees do not cover Orders, payments, message brokers, search indexes, rollbacks, or failovers.

### 13.3. Multi-Document Flows Require More Questions

When the application needs:

~~~text
Inventory.available -= 1
Reservations.insert(res-9001)
Outbox.insert(event-9001)
~~~

ask:

- Is there a shared transaction?
- Which collections/shards does the transaction span?
- What are the isolation level and conflict behavior?
- At which write concern is commit ACKed?
- If commit outcome is unknown, how do retries handle it?
- Outside the DB, when does the event broker receive the message?

---

## 14. Transactions: Three Conditions You Must Not Skip

A transaction groups operations, yet saying "we have transactions" is never enough.

### 14.1. Atomicity Scope

Define exactly which items/tables the transaction spans. A DBMS might support transactions only within one table, one partition, or one region; never assume all items, regions, or services share one transaction.

### 14.2. Isolation

Concurrent transactions may observe data under different snapshots or isolation levels. **Atomic commit** does not automatically prevent write skew or lost updates if isolation is too weak for your invariant.

For instance, two doctors both read that another doctor is on call, and each marks themselves off duty. If they update separate rows and isolation does not guard the predicate "at least one doctor on call," the invariant breaks even though each transaction was atomic.

### 14.3. Durability and Commit State

A transaction commit ACK must be understood in light of write concern, replication, journaling, and managed-service contracts. If a timeout happens after server commit, the client may not know the final state.

Never blindly retry a checkout with a new Order ID after a commit timeout.

### 14.4. In-DB Transactions Do Not Include External Payments

~~~mermaid
sequenceDiagram
    participant API as Checkout API
    participant DB as Database
    participant PAY as Payment Provider
    participant BUS as Message Broker

    API->>DB: Transaction: Inventory + Order
    DB-->>API: Commit ACK
    API->>PAY: Charge
    PAY-->>API: Payment response
    API->>BUS: Publish OrderPaid
~~~

These are three separate systems with three contracts. Even a strong DB transaction does not create all-or-nothing atomicity across the whole flow. You need idempotency, outbox, compensation/sagas, and reconciliation if the business requires them.

---

## 15. Session Guarantees: When Scope Is One Session, Not All Users

Session guarantees typically include:

| Guarantee | Meaning |
|---|---|
| Read-your-writes | After a successful write, the session reads that write or a newer valid state |
| Monotonic reads | The session never steps backward to older state than previously read |
| Monotonic writes | Writes within the session are applied in order |
| Writes-follow-reads | New writes in the session respect dependencies previously observed by reads |

### 15.1. One Session Can Span Multiple HTTP Requests

~~~text
Request 1: UPDATE profile -> ACK, version=12
Request 2: GET profile from lagging replica -> version=10
~~~

If the app promises read-your-writes for the session, returning version 10 breaks the contract. The system must reroute, wait, fall back to source, or return an error.

### 15.2. Session Scope Must Be Defined

A session can bind to:

- A DB driver session.
- A browser tab.
- A device.
- A request chain carrying a token.
- One user across devices if the app explicitly shares causal context.

Never assume sharing an account automatically gives all devices the same watermark.

### 15.3. Tokens Are Not Durability Certificates

A session token carries an observed watermark. If a write received a weak ACK and was later rolled back during failover, the token cannot resurrect that write.

### 15.4. Session Consistency Does Not Replace Invariants

Reading your own writes does not stop two clients from booking the last seat if allocation lacks conditional atomicity.

---

## 16. Read-Path Scope Matters Just as Much as Write-Path Scope

A single system may serve reads from:

- Base table / primary.
- Follower / secondary replica.
- Local replica in a datacenter.
- Global secondary index.
- Materialized view.
- Redis cache.
- Search index.
- Data warehouse.
- CDN or application memory.

**Never lump all of those under "the database reads consistently."**

### 16.1. Write to Source, Read from Index

~~~text
WRITE Order to base table: ACK
READ via GSI: Order not visible yet
~~~

If the GSI is eventual, both observations conform to contract. Write atomicity at the source does not extend to index visibility.

### 16.2. Write to Source, Read from Cache

~~~text
DB source: profile.version = 12
Cache:     profile.version = 10
~~~

Even with strong DB reads, the app violates read-your-writes if GET returns cache version 10 without checking watermarks.

### 16.3. Do Range Queries Have Snapshot Consistency?

Suppose an API returns two pages of Orders:

~~~text
Page 1: read at T1
Page 2: read at T2
~~~

Without a proper snapshot/cursor, inserts/deletes between T1 and T2 can cause missing or duplicate rows. Strong point reads do not prove multi-page pagination forms a unified snapshot.

### 16.4. Deleted Data Still Needs Versions

A session saw a tombstone at version 12, then a subsequent GET hits a stale replica returning version 10. That can violate monotonic reads. Define delete/tombstone and version semantics against source state, not just response payloads.

---

## 17. MongoDB: Document Atomicity, Transactions, and Linearizable Reads

MongoDB offers multiple mechanisms with distinct scopes:

- Writes to **one document** are atomic at the document level.
- **Multi-document transactions** are available in supported configs/topologies.
- Read concern and write concern govern distinct aspects of reads and writes.
- Causal sessions provide session-level guarantees when product requirements are met.
- `linearizable` read concern has its own conditions, scope, and constraints.

### 17.1. Single-Document Conditional Update

~~~javascript
const qty = 1;

const result = db.inventory.updateOne(
  {
    _id: "sku-42",
    available: { $gte: qty }
  },
  {
    $inc: {
      available: -qty,
      held: qty
    }
  }
);

if (result.modifiedCount !== 1) {
  // Insufficient quantity or resource does not exist.
}
~~~

**Scope:** one Inventory document. Do not assume writing to `reservations` is atomic too if executed as a separate step outside a transaction.

### 17.2. Write Concern

~~~javascript
db.orders.insertOne(
  {
    _id: "order-9001",
    status: "CREATED"
  },
  {
    writeConcern: {
      w: "majority",
      j: true,
      wtimeout: 5000
    }
  }
);
~~~

This configuration requests majority/journaling acknowledgment per MongoDB semantics. It governs **acknowledgment and durability/replication**, not whether arbitrary `find()` queries across all replicas are linearizable.

### 17.3. Linearizable Read Concern

For supported read operations, MongoDB offers **`linearizable` read concern**, typically paired with primary reads and requiring attention to majority write concern conditions and DBMS limits.

Illustrative example using `runCommand` for a single document:

~~~javascript
db.runCommand({
  find: "inventory",
  filter: { _id: "sku-42" },
  limit: 1,
  singleBatch: true,
  readConcern: { level: "linearizable" },
  maxTimeMS: 2000
});
~~~

Verify your MongoDB version, read preference, supported topologies/conditions, and behavior when majority is unavailable. **A linearizable read on one document does not automatically elevate all aggregations, index reads, or multi-document operations to global strong consistency.**

### 17.4. Causal Sessions Are Not Transactions

Using causally consistent sessions with appropriate read/write concerns, MongoDB supports RYW/MR and causal session guarantees. However, independent writes inside a session do not merge into an atomic transaction.

### 17.5. Statements to Prefer

Good:

> "Conditional `updateOne` prevents a single Inventory document from dropping below 0; separate Reservation documents require an explicit transaction or protocol."

Good:

> "Reads of `inventory._id` use linearizable read concern within MongoDB's supported scope, with explicit timeouts and fallbacks; when unreachable, the API does not pretend to return the latest copy."

Bad:

> "MongoDB is CP so all endpoints are linearizable."

---

## 18. DynamoDB: Strong Reads Depend on Read Type and Regional Scope

DynamoDB provides operations:

- `GetItem` by key.
- `Query` by partition/sort key.
- `Scan`.
- `PutItem` / `UpdateItem` with conditions.
- Multi-item transactions within service limits.
- Global Secondary Indexes (GSIs) and Local Secondary Indexes (LSIs).

### 18.1. Strongly Consistent Reads on Supported Paths

AWS SDK for JavaScript v3:

~~~javascript
import { GetCommand } from "@aws-sdk/lib-dynamodb";

const response = await documentClient.send(new GetCommand({
  TableName: "Orders",
  Key: { orderId: "order-9001" },
  ConsistentRead: true
}));

console.log(response.Item);
~~~

Base-table reads support `ConsistentRead: true` per DynamoDB contract. Understand its scope within the accessed region/table after a successful write.

### 18.2. GSI Eventual Consistency

GSIs **do not support strongly consistent reads** like base tables. A GSI query right after a write can return stale state.

So the claim:

> "DynamoDB supports strong reads"

must be restated as:

> "Reads from the base table (and supported index scopes) can request strongly consistent reads via the API; GSIs support only eventual consistency."

### 18.3. Single-Item Conditional Write

~~~javascript
import { UpdateCommand } from "@aws-sdk/lib-dynamodb";

await documentClient.send(new UpdateCommand({
  TableName: "Inventory",
  Key: { resourceId: "sku-42" },
  UpdateExpression:
    "SET available = available - :q, held = held + :q",
  ConditionExpression:
    "attribute_exists(resourceId) AND available >= :q",
  ExpressionAttributeValues: {
    ":q": 1
  }
}));
~~~

This is a **single-item conditional operation**. It protects that item's invariant against concurrent updates within service guarantees, without covering a reservation in another item or table.

### 18.4. Multi-Item Transactions

To atomically update Inventory and create a Reservation in DynamoDB, use `TransactWriteItems` within supported item count, payload size, and regional limits.

Transactions still need:

- Condition verifying availability.
- Stable request ID.
- Retries on unknown outcomes.
- Inclusion of all involved items.
- Separating atomicity from eventual GSI updates.

### 18.5. Global Tables and Multiple Regions

A successful write in Region A does not guarantee Region B immediately holds that version under all global replication modes. Distinguish strong reads **within supported scope** from multi-region replication, conflict resolution, and DR contracts.

---

## 19. Cassandra: Consistency Levels, Partition Keys, and LWTs

Cassandra lets requests specify consistency levels such as `ONE`, `LOCAL_QUORUM`, `QUORUM`, and `ALL`, with semantics governed by RF and topology.

### 19.1. ONE vs. QUORUM

Suppose RF=3. A `ONE` write can be acknowledged once one qualifying replica responds; `QUORUM` requires more responses per topology.

When a node is unreachable, a low-CL write can still succeed where a high-CL write fails. That is a **per-request** tradeoff, not a static AP label.

### 19.2. Querying by Partition Key

~~~sql
CREATE TABLE events_by_device_day (
  tenant_id text,
  device_id text,
  event_day date,
  event_at timestamp,
  event_id text,
  value text,
  PRIMARY KEY (
    (tenant_id, device_id, event_day),
    event_at,
    event_id
  )
);
~~~

~~~sql
SELECT event_id, event_at, value
FROM events_by_device_day
WHERE tenant_id = 'tenant-7'
  AND device_id = 'sensor-01'
  AND event_day = '2026-11-14';
~~~

The query specifies a valid partition key. That helps routing, yet **does not mean the query automatically has a multi-row snapshot transaction or system-wide strong linearizability**.

### 19.3. LWT for Conditional Updates

~~~sql
CREATE TABLE inventory_by_resource (
  resource_id text PRIMARY KEY,
  available int,
  version bigint
);
~~~

After reading `available=1`, `version=7`, the app can attempt:

~~~sql
UPDATE inventory_by_resource
SET available = 0,
    version = 8
WHERE resource_id = 'sku-42'
IF version = 7;
~~~

Lightweight Transactions (LWT/CAS) use consensus within Cassandra's supported scope to resolve competing conditions. They carry different latency and cost profiles than standard writes.

Important assumptions:

- Clients accept success only when `applied=true`.
- If CAS fails, the client re-reads before recomputing state.
- On timeout, outcome may be unknown; verify/retry per protocol.
- Never treat a single-row CAS as an atomic transaction spanning a Reservation in another partition.
- Normal operation `QUORUM` CL does not automatically match LWT semantics.

### 19.4. Timestamp Conflict Resolution

Cassandra uses timestamp-based conflict resolution rules; sending two requests in client order does not ensure every replica applies them in that exact order in all cases.

For hard invariants, specify conditional update mechanisms and their scope; **never simply pick `CL=QUORUM` and ignore write conflicts**.

### 19.5. LWTs Do Not Expand Arbitrarily

A requirement like "let one user book all 5 seats across 5 partitions" is not covered by single-row LWT atomicity. You may need to remodel keys, add a transactional coordinator, or pre-allocate clear ownership rights.

---

## 20. Redis: Primary Atomicity, Replication, and Persistence Are Three Separate Things

Redis executes certain commands sequentially on a primary and supports Lua scripts for check-and-update logic within one node's scope.

### 20.1. Atomic Commands Do Not Protect an Entire Workflow

~~~text
DECR available
HSET reservation:9001 state HELD
~~~

As two separate commands, a crash between them leaves the counter decremented without creating the reservation.

A Lua script can bundle conditions and updates across keys in the same hash slot on an eligible Redis node, yet that solves **atomicity only within the script's scope**.

### 20.2. Asynchronous Replication

After a primary ACK, replicas may not yet have the write. Reads from replicas can be stale. If the primary fails before replication/durability completes, check the risk of losing ACKed writes on failover.

### 20.3. Persistence

AOF/RDB and `appendfsync` govern local durability. They do not automatically provide linearizable reads across all replicas.

### 20.4. The WAIT Command

`WAIT` waits for a number of replicas to acknowledge writes per Redis semantics. However, receiving a write and fsyncing AOF are distinct conditions; never infer universal durability/linearizability across all replicas from `WAIT` alone.

### 20.5. Redis Cluster and Hash Slots

Multi-key Lua scripts in Redis Cluster generally require keys to share the same hash slot. Thus script atomicity cannot be stated as a transaction across arbitrary nodes/keys cluster-wide.

### 20.6. Accurate Statement

> "For keys sharing a hash slot on the handling node, the Lua script checks and updates state as a single Redis atomic unit within supported scope; preventing write loss across failover requires evaluating persistence and replication separately."

---

## 21. Azure Cosmos DB: Consistency Levels and Session Tokens

Azure Cosmos DB provides service-supported consistency levels—Strong, Bounded Staleness, Session, Consistent Prefix, and Eventual—with scope, topology, and limits defined by configuration and service version.

### 21.1. Session Consistency

A session can receive:

- Read-your-writes.
- Monotonic reads.
- Monotonic writes.
- Writes-follow-reads.

SDKs manage **session tokens** so subsequent requests carry the observed session watermark.

### 21.2. Session Consistency Is Not Global Strong Consistency

A different client lacking that token may observe stale data under the Session consistency contract. Two devices belonging to the same user do not share a session token by default.

### 21.3. Switching Regions

A session token has service-defined scope and usage rules. When routing requests across regions, the app must follow SDK rules for propagating session context rather than assuming every replica caught up.

### 21.4. One API Service Across Multiple Backends

If an API backend instantiates a fresh DB client/token state per HTTP request, verify how context persists across requests. Never claim "cross-request session consistency" if tokens or session state are dropped between API instances.

### 21.5. Why Does Cosmos Also Need a Concrete Contract?

Because consistency of a single-item read, cross-partition query, multi-region write, or app cache does not follow automatically from the chosen consistency level name alone. Inspect **operation, scope, SDK context, and actual topology**.

---

## 22. Multi-Region: Distinguish Local from Global

Suppose a system spans Region A and Region B:

~~~text
Client in A writes profile.version=20.
Region A returns ACK.
Region B still has profile.version=18.
Client switches to B and reads.
~~~

The statement:

> "Read-your-writes is guaranteed within Region A after write ACK when reading from the appropriate source path."

is vastly different from:

> "Every request from every device in every region will always see version 20 immediately after ACK."

### 22.1. Local Consistency Does Not Imply Global Consistency

If cross-region replication is async, Region B may not yet have the new write. To preserve cross-region RYW, the app can:

- Route the read back to A.
- Wait for B to reach the session watermark.
- Use a stronger global consistency mode if supported.
- Return a not-ready state instead of stale data.

### 22.2. Multi-Leader Conflicts

If both A and B accept concurrent writes to the same key:

~~~text
A: status = PAID
B: status = CANCELLED
~~~

you need conflict resolution rules and business invariants. Timestamp-based LWW may drop one write, which does not automatically preserve payment or reservation correctness.

### 22.3. Cross-Region Latency

Waiting for synchronous cross-region confirmation adds RTT and network coupling. A system may choose local write availability and eventual replication for feeds while requiring strong coordination for payments.

Document decisions **per operation**, rather than stamping one label onto the whole system.

### 22.4. DR and CAP Differ

CAP addresses maintaining linearizability and availability when communication partitions. **Disaster recovery** involves replicas, backups, durability, losing an entire region, and restore times.

Never cite "the system is CP" as proof of RPO=0 when a region is destroyed, nor "the system is AP" as proof every node has backups.

---

## 23. Contract When Clients Observe Timeouts or Errors

A rigorous API must distinguish these outcomes:

| Outcome | Can We Conclude? | Action |
|---|---|---|
| Write ACK per policy | Promised confirmation condition met | Proceed per contract |
| Clear conditional check failure | Allocation precondition failed | Return business conflict / out-of-stock |
| Insufficient quorum | Chosen consistency/availability unmet | Controlled retry or temporary unavailable |
| Network timeout | May or may not have committed | Preserve stable ID, reconcile |
| Read behind watermark | Cannot meet session guarantee in time | Wait, reroute, fallback, or error |
| GSI/search lagging | Read model lacks newest version | Read source or wait for index |
| Transaction commit unknown | Final outcome unknown | Verify via request ID or transaction protocol |

### 23.1. Idempotency Differs from Consistency

An `Idempotency-Key` identifies retries of the same intent. It does not automatically provide linearizable reads, global transactions, or journal sync.

A session token protects observed ordering, yet does not stop a payment from being charged twice if the payment provider lacks idempotency.

### 23.2. Java Example: Structured Outcome Handling

~~~java
public enum WriteOutcome {
    COMMITTED,
    REJECTED_BY_CONDITION,
    UNKNOWN
}

public record WriteResult(
    WriteOutcome outcome,
    String operationId
) {}
~~~

Pseudocode:

~~~java
WriteResult reserve(
    String operationId,
    String resourceId,
    int quantity
) {
    // 1. Validate permissions and quantity.
    // 2. Reuse stable operationId across all retries.
    // 3. Perform conditional write within supported atomic scope.
    // 4. If ACKed -> COMMITTED.
    // 5. If condition clearly failed -> REJECTED_BY_CONDITION.
    // 6. On timeout or unclear commit outcome:
    //    query request status from a sufficiently consistent source;
    //    never assume uncommitted.
    // 7. If still unclear -> UNKNOWN + reconciliation.
    throw new UnsupportedOperationException("Pseudocode");
}
~~~

### 23.3. Retries Need a Budget

On a partition side lacking quorum, infinite retries merely amplify load. Enforce:

- Overall deadline.
- Exponential backoff with jitter.
- Per-dependency circuit breakers.
- Stable request IDs.
- Separation of business rejections from transient failures.
- `PENDING/UNKNOWN` status while outcome is unresolved.

A transparent fail-fast API is almost always better than **returning "success" before business preconditions are met**.

---

## 24. Writing Guarantee Documentation for a Real Endpoint

Example endpoint:

~~~http
POST /reservations
Idempotency-Key: hold-9001
Content-Type: application/json

{
  "resourceId": "seat-42",
  "quantity": 1
}
~~~

### 24.1. Incomplete Statement

> "This endpoint is strongly consistent and highly available."

Missing:

- Strongly consistent on which operation?
- What is behavior during a network partition?
- Where does the reservation record live?
- What is the ACK condition?
- What if payment times out?
- Which source serves GET status?

### 24.2. More Concrete Statement

> `POST /reservations` makes its allocation decision at item `Inventory(resourceId)`. Within a supported DBMS transaction, the system creates a reservation and decrements `available` only if sufficient capacity remains. Status `HELD` is returned only after transaction commit is acknowledged under the defined write policy. If commit conditions cannot be met within the deadline, the API returns an error/unknown status and never confirms holding the seat. Display/search replicas may lag; `GET /reservations/{id}` queries a source path meeting the consistency contract. External payment confirmation follows a separate idempotency workflow.

Even this statement should be supplemented with:

- DBMS product and version.
- Transaction scope and isolation.
- Replication topology.
- Failure model.
- Write concern / CL settings.
- Timeout limits and RPO/RTO.
- Counter/record repair cases.
- Failover and unknown-commit-outcome handling.

### 24.3. A Short ADR Template

~~~markdown
# ADR: Consistency of Reserve Seat

## Business invariant
- At most one CONFIRMED reservation per seat.
- Never create HELD if the seat is already allocated.

## Operation scope
- Atomic transaction across Seat + Reservation.
- Payment/notifications sit outside the transaction.

## Consistency
- Conditional update/transaction per chosen DBMS.
- Read status from an authoritative path, never an eventual search index.

## Availability under partition
- If required commit/quorum is unreachable, reject reserve.
- Allow GET status from cache with freshness label,
  but never use cache for allocation decisions.

## Durability
- Specify write ACK/journal/replication policy.
- Define failure model and backup/DR.

## Retry
- Stable idempotency key.
- Reconcile unknown commits by reservationId.

## Observability
- Oversell count, condition failures, write p99,
  quorum failures, unknown outcomes, replica lag.

## Validation
- Concurrency tests and fault-injection in staging.
~~~

When reviewing an ADR, check that every "strong," "always," and "never" comes with explicit conditions and supporting evidence.

---

## 25. Stating Guarantees Under Normal Operation vs. Failures

A system can have multiple **operating modes**:

### 25.1. Normal Operation

- Leader and quorum are reachable.
- Strong writes receive ACKs.
- Replication lag stays within target.
- Replica reads stay close to source.
- Transactions and conditional updates succeed under normal load.

### 25.2. Node Communication Loss

- One side retains commit authority.
- Sides lacking quorum cannot accept strong writes.
- Stale reads may continue if contract permits.
- APIs opting into eventual availability may continue divergent reads/writes within their own scope.
- Once healed, the system reconciles per protocol.

### 25.3. Failover

- Clients may observe timeouts/unknown results.
- The new leader may lack writes that had not committed per policy.
- Session tokens or read models may need to catch up.
- Retries must not trigger duplicate side effects.

### 25.4. Region Loss

- In-region consistency does not survive losing the entire region.
- Requires cross-region replication/backups and a DR runbook.
- RPO/RTO must be measured independently.
- Some cross-region states may require reconciliation.

### 25.5. Ask Four Questions per Operating Mode

| Mode | Serve Reads? | Serve Writes? | Returned Data Level? | Fallback When Unmet? |
|---|---|---|---|---|
| Normal | ? | ? | Strong/session/eventual? | ? |
| Network partition | ? | ? | Is staleness permitted? | ? |
| Leader failover | ? | ? | Which commit point? | ? |
| Region loss | ? | ? | Which recovery point? | ? |

Leave no blank cells in production decision docs when the business requires concrete guarantees.

---

## 26. Testing Consistency Requires Operation Histories, Not Just Final Snapshots

Checking only the final value after 1,000 writes misses reads that returned invalid stale values mid-flight.

### 26.1. Simple History

~~~text
A starts W(x=1) at 00:00:00.000
A gets ACK         at 00:00:00.100
B starts R(x)      at 00:00:00.200
B sees x=0         at 00:00:00.220
~~~

On the same key with a linearizable read/write contract and no newer writes, this history warrants immediate investigation.

### 26.2. History with Overlapping Operations

~~~text
A starts W(x=1) at 00:00:00.000
B starts R(x)   at 00:00:00.050
B sees x=0      at 00:00:00.060
A gets ACK      at 00:00:00.100
~~~

A read occurring before the write finishes can linearize before the write. Do not automatically flag this as a violation.

### 26.3. Data to Record

- Operation ID and session/client ID.
- Key or partition scope.
- Invocation and response timestamps.
- Request payload/condition.
- Read value/version or hash.
- Write ACK policy and status.
- Node/region/shard routing.
- Errors, timeouts, retries, and failover events.
- DBMS/server/driver versions and topology.

Avoid logging unnecessary sensitive payloads; hashes and synthetic IDs work well in test environments.

### 26.4. Valid Fault Injection

In an authorized staging/test environment:

1. Record sequences with stable IDs.
2. Configure the consistency levels under test.
3. Induce network partitions between replicas using approved test tools.
4. Send reads and writes to all sides.
5. Capture request histories.
6. Inspect which operations were ACKed, errored, or timed out.
7. Heal the network and verify conflict resolution and recovery.
8. Audit business invariants.

**Never disrupt production networks or storage without an explicit procedure, scope, and authorization.**

### 26.5. Distinguish Correctness from Performance

A system may preserve linearizability by blocking a request until timeout when quorum is missing. That can be consistency-correct yet fail latency/availability targets. Report both rather than judging solely by stale-read counts.

---

## 27. Metrics to Track by Guarantee Type

| Guarantee | Metric | Interpretation |
|---|---|---|
| Single-item invariant | Items with negative counters | Signal of conditional allocation breach |
| Transaction atomicity | Half-finished states after recovery | Possible transaction scope mistake |
| Linearizable read | Histories where post-ACK read returns stale | Possible contract violation |
| RYW | Sessions missing their own writes | Post-save UX degradation |
| Monotonic reads | Sessions reading older versions backward | Routing/cache/session token bug |
| Quorum availability | Share of requests lacking quorum | Partition/failure tradeoff |
| Replication | Lag and committed/applied index | Whether read paths keep up |
| Journal/durability | Fsync latency, rollback incidents | Protection of acknowledged writes |
| Multi-region | Cross-region propagation lag | Cross-region RYW or DR exposure |
| API availability | 2xx, 4xx, 5xx, timeouts per operation | Operational SLO |
| Idempotency | Duplicate requests / replayed side effects | Retries and unknown outcomes |
| Workflow | DB/event/payment mismatches | Guarantees outside single transactions |
| Backup/DR | Restore success, observed RPO/RTO | Data-loss recovery readiness |
| Cost | Read/write units, CPU/I/O, p99 | Cost of strong policies |

### 27.1. Break Out Metrics by Operation

An API-wide dashboard can hide that:

- `GET feed` stays available.
- `POST payment` is rejected for missing quorum.
- Search queries return stale results.
- Profile reads wait on session tokens.

Group metrics by **API + operation + consistency policy + region**.

### 27.2. Never Use 2xx Rates as Proof of Consistency

An API returning 200 to two clients booking the same seat still achieves a 100% success rate while violating the business invariant. Conversely, rejecting requests on one side of a partition protects invariants while lowering success rate.

Both axes must be tracked.

---

## 28. Common Overbroad Claims and How to Fix Them

| Overbroad Claim | Problem | Properly Scoped Statement |
|---|---|---|
| "NoSQL is eventual." | Levels vary by operation | State read/write APIs and consistency mode |
| "MongoDB is CP." | Omits read/write/transaction scope | Specify read concern, write concern, and topology |
| "DynamoDB is always strong." | GSIs and multi-region differ | Strong reads on supported paths; GSIs eventual |
| "Cassandra QUORUM is linearizable." | Quorum math alone is insufficient | Specify CL, LWT/conditional semantics, and scope |
| "Redis is atomic so writes never vanish." | Atomicity differs from durability | Specify script scope, AOF/replication/failover |
| "3 replicas protect every write." | Omits ACK and failure domain | Specify ACK count, storage durability, topology |
| "HTTP 200 means workflow completed." | API spans multiple steps | Specify state of each dependency |
| "Write ACK means all caches updated." | Caches/indexes update asynchronously | Specify RYW strategy and freshness |
| "We have transactions so all data is consistent." | Transaction scope/isolation varies | Specify items, isolation, and external systems |
| "Network partitions won't affect our API." | CAP tradeoffs apply | Specify behavior per read/write path |
| "Rejecting requests is still CAP availability." | CAP availability differs from API liveness | Separate error responses from valid successes |
| "Drop P to get CA." | Networks can partition | State failure-model assumptions |
| "One key is strong so all aggregates are strong." | Multi-item queries have different snapshots | Specify snapshot/isolation for queries |
| "Strong read in Region A is globally strong." | Cross-region semantics differ | Specify region and replication mode |
| "RYW prevents overselling." | RYW does not stop cross-client races | Use conditional transactions |
| "Timeout means write doesn't exist." | Commit may have occurred before timeout | Use idempotency and reconciliation |
| "Journaling gives RPO=0 for any disaster." | Local disks differ from region loss | Specify durability/DR and failure types |
| "CAP predicts everyday latency." | CAP focuses on partition tradeoffs | Measure latency, cost, and PACELC too |
| "Seeing v10 then v9 is normal under eventual." | May violate session contracts | Check monotonic reads |
| "Primary reads are always faster." | Depends on load, network, routing | Benchmark against workload and SLOs |

### 28.1. CAP Alone Is Not Enough to Pick a System

Outside partitions, apps must also balance **latency and consistency under normal conditions**. Complementary models like PACELC remind us that even without partitions, latency remains a critical cost.

CAP does not decide:

- Data models and access patterns.
- Indexing.
- Transaction scope.
- Storage costs.
- Cache/read-model consistency.
- RPO/RTO.
- Recovery from logic bugs.
- Observability and operations.

Use CAP as **a questioning framework**, not a two-letter product picker.

---

## 29. Exercise 1: Classify Operation Boundaries

A checkout service executes:

~~~text
A. Update Inventory item if available >= 1.
B. Insert Reservation document.
C. Publish ReservationCreated to broker.
D. Call payment provider.
E. Query search index to display booked ticket.
~~~

Answer:

1. If A is an atomic conditional update, what is protected?
2. If A succeeds and B fails, what risk arises?
3. If A and B share a transaction, are C/D/E automatically inside that transaction?
4. If the source DB ACKed while E hasn't seen it yet, what kind of consistency issue is that?
5. If the network partitions without quorum, what should the endpoint do to avoid confirming bookings prematurely?
6. If the client times out after A/B commit, which ID should retries use?
7. Which constraints belong in the consistency contract?

**Hint:** treat A as atomic only on that item unless proof shows B shares the same transaction. Event bus, payment, and search have separate acknowledgments and consistency semantics.

## 30. Exercise 2: Analyze CAP on a Single Seat

Two replicas A and B both store `seat-42=FREE`. The network splits completely between them. Client X hits A and Client Y hits B; both want to book the same seat.

### Part A — Strict Requirement

The business commits that each seat is confirmed at most once.

Answer:

- If A holds commit authority, may B return a successful booking ACK without contacting A?
- When B lacks quorum or leadership, what response is appropriate?
- Which operation's availability does that behavior reduce?
- May B keep returning seat info via stale reads if the API permits?
- Why does a finite HTTP 503 not mean CAP availability is satisfied?

### Part B — Offline-First Requirement

The business allows each side to accept tentative requests and reconcile later.

Answer:

- When the network heals with two conflicting bookings, how does the business resolve them?
- Should requests be marked `PENDING` instead of `CONFIRMED`?
- Can users be supported via waitlists, refunds, or compensation?
- If quotas/seat ownership are pre-split per region, how does the problem change?

### Part C — Two Independent Seats

If X books `seat-42` and Y books `seat-43`, do both requests still need the same coordination? Answer based on **shared state scope and invariants**, not just CP/AP labels.

## 31. Exercise 3: Write a DynamoDB Contract

Table `Orders` has primary key `orderId`, a GSI `status-createdAt`, and multi-region Global Tables.

Tasks:

1. State the guarantee of `PutItem` on the base table.
2. State the guarantee of `GetItem(orderId, ConsistentRead=true)` within supported scope.
3. Explain explicitly why `Query` on the GSI is not automatically a strong read.
4. State the requirements when reading in another region right after a write.
5. If Order and PaymentLog are two items, which API/transaction is needed for atomicity?
6. On timeout after `PutItem`, how do you use stable IDs and conditional writes?
7. Which details must be verified against current service feature/limit docs?

Draft two statements: one **overbroad** and one **properly scoped**.

## 32. Exercise 4: Cassandra and Quorum Conditions

Assume RF=3 with replicas A/B/C.

History:

~~~text
T0: A receives write x=7.
T1: A returns ACK at CL=ONE.
T2: B and C have not seen x=7 yet.
T3: Read at CL=ONE from B returns x=6.
~~~

Questions:

1. Can this read occur under the stated conditions?
2. If the API promises read-your-writes to clients, what more is needed?
3. If write CL=QUORUM and read CL=QUORUM, what is the intersection condition?
4. Which assumptions are still missing before inferring a strong guarantee?
5. To "deduct inventory only when sufficient," does standard QUORUM replace LWT/CAS?
6. If state spans multiple partitions, is a single-row CAS enough?

**Hint:** a replica response-count condition alone does not prove atomic conditional updates or multi-partition transactions.

## 33. Exercise 5: Design an API for a Ticketing System

Context:

~~~text
1,000,000 tickets sold across several days.
100,000 concurrent clients on a hot event.
3 web-serving regions.
Payment provider external to the database.
Search index updated via CDC.
Business forbids overselling numbered seats.
~~~

Prepare a document containing:

### 33.1. Business Invariants

- Each seat ID is `CONFIRMED` at most once.
- Holds expire cleanly; concurrent confirm/cancel/expiry transitions are safe.
- Duplicate payment callbacks never confirm twice.
- Never return booking ACK before commit preconditions hold.

### 33.2. Operation Matrix

| Operation | Scope | Consistency | Availability During Partition | Retry |
|---|---|---|---|---|
| `GET event summary` | ? | ? | ? | ? |
| `GET seat availability` | ? | ? | ? | ? |
| `POST hold seat` | ? | ? | ? | ? |
| `POST confirm` | ? | ? | ? | ? |
| `GET reservation status` | ? | ? | ? | ? |
| `SEARCH booked events` | ? | ? | ? | ? |

### 33.3. Failure Model

- Loss of one replica.
- Network partition between two regions.
- Commit timeout.
- Search index lag.
- Payment callback arriving after hold expiry.
- Region loss.

For each fault, record **what is guaranteed, what is not, and what the API returns**.

### 33.4. Testing

Propose read/write histories, concurrency races, staging partition simulations, and metrics for quorum failures, oversell counts, and post-recovery reconciliation.

Never run destructive fault injection in production.

---

## 34. Exercise 6: Audit an Architecture Claim

A development team states:

> "We have three replicas, QUORUM consistency, transactions, and a Redis cache. Therefore the entire app is both CP and AP, all reads are strong, data can never be lost, and responses always return within 50 ms."

List at least ten missing pieces of information.

Hints:

1. DBMS / version / driver?
2. Is `QUORUM` used for reads, writes, or both?
3. RF, membership, and topology?
4. Are replica ACKs memory-only or fsynced?
5. Transaction scope and isolation?
6. Is Redis a cache or an authoritative store?
7. Do reads hit replicas, GSIs, or search?
8. When quorum is missing, which endpoints reject?
9. How are cross-region partitions handled?
10. What is the durability/backup/DR scope?
11. Under what workload were p95/p99 measured?
12. How are unknown commit outcomes and idempotency handled?
13. Does the API trigger external side effects?
14. Do sessions/users get RYW/MR?
15. Does the "50 ms" claim apply to cross-region strong reads?

Rewrite the claim into several **small, conditional, testable guarantees**.

---

## 35. Final Checklist: Before Promising a Distributed Property

Whenever writing a design doc, ADR, SLA, or review response for a NoSQL system, fill in:

| Field | Required Content |
|---|---|
| **Operation** | Specific API/command and expected outcome |
| **Data scope** | Key, item, partition, table, multi-item, or workflow |
| **Client scope** | One session, one tenant, all clients, which regions |
| **Consistency model** | Linearizable, session, causal, eventual, or transaction constraints |
| **Mechanism** | Read/write concern, CL, CAS, LWT, transactions, tokens |
| **ACK condition** | When the client considers the write successful |
| **Read source** | Primary, replica, GSI, cache, search, regional view |
| **Failure assumptions** | Node/zone/region, partitions, quorums, clocks, storage |
| **On failure** | Wait, reject, time out, labeled stale, reconcile |
| **Durability** | Which faults writes survive; backup/PITR strategy |
| **Time bounds** | Deadlines, consistency waits, p95/p99 targets |
| **Excluded paths** | Systems/read paths not covered by the guarantee |
| **Verification** | Operation histories, invariants, fault-injection tests, metrics |

### 35.1. Watch Out for Absolute Words

- "**Always** consistent."
- "**Never** loses data."
- "**All** replicas update immediately."
- "**Every** read is strong."
- "**At all times** the system is available."
- "**Any** transaction is atomic."
- "**Impossible** to oversell."

These phrases require **explicit operation, topology, assumption, and timing bounds**; otherwise, they are almost certainly overbroad.

## 36. Summary

In distributed NoSQL systems, **guarantees do not exist as standalone labels**. Every guarantee is bound to an operation, a data scope, a client scope, an acknowledgment mechanism, a failure model, and a fallback policy when unmet.

Core principles:

1. **CAP addresses the tradeoff between linearizability and availability during network partitions**, not an all-times game of picking two out of three labels.
2. **Single-item atomicity does not make an entire workflow atomic.** Transactions, sessions, and event buses each have separate scopes.
3. **One strong read does not make every read strong.** Base tables, replicas, secondary indexes, caches, and cross-region paths can have distinct semantics.
4. **Quorums are response/intersection conditions in a defined model**, not substitutes for commit protocols, conflict resolution, or durability.
5. **An ACK only means what the write policy promises.** Timeouts can leave commits in an unknown state; retries need idempotency.
6. **Consistency differs from durability, availability, isolation, and business invariants.** Never use one term as a catch-all.
7. **When a partition happens, state explicitly which operations stay up, which reject, and which stale reads are permitted.**
8. **A sound statement is a testable statement.** Record operation histories, metadata, topology, failure assumptions, and SLOs per access path.

**Instead of saying "this system is CP/AP and data is always right," state precisely: "for this operation, over these objects, after this acknowledgment condition, and under these failures, the system guarantees this—and when unable to meet it, here is how it responds."**
