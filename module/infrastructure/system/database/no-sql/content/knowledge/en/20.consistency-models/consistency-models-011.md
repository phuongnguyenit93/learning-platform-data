# Consistency Guarantee Scope: Key, Partition, Transaction, Session, or Region

## 1. Why Must We State the *Scope* of a Consistency Guarantee?

In NoSQL systems, saying “this database is strongly consistent” or “that database is eventually consistent” is usually **insufficient to design a feature correctly**. You must also ask:

> Does that guarantee apply to **a single key**, **a partition**, **a multi-record transaction**, **a client session**, or **all replicas across multiple geographic regions**?

Suppose an e-commerce platform stores:

~~~text
Inventory[P100]       -> available = 1
Order[O100]           -> status = CREATED
OrdersByCustomer[U1]  -> U1's order list
SearchIndex[P100]     -> product search document
~~~

The application can hold different guarantees simultaneously:

- Conditional updates on `Inventory[P100]` apply atomically.
- `Inventory[P100]` and `Order[O100]` **do not** automatically commit together.
- After placing an order, the ordering client itself can read back the order within its session.
- Another client in a distant region may see the order later due to asynchronous replication.
- `OrdersByCustomer` may be a read model updated asynchronously behind the source.
- `SearchIndex` may require a refresh interval before new documents appear in search.

Every statement involves **consistency**, yet at completely different scopes. You cannot deduce system-wide guarantees from a single “strong” parameter in an SDK.

### 1.1. Running Scenario

Two clients order product `P100`; initially only one unit exists:

~~~json
{
  "productId": "P100",
  "available": 1,
  "version": 12
}
~~~

If the database guarantees an atomic **conditional decrement on that single key**, at most one request can reduce `available` from 1 to 0.

Yet after decrementing successfully, the application still must:

1. Create `Order[O100]`.
2. Update the per-customer order list.
3. Emit an event to fulfillment.
4. Display status in another region.

Per-key guarantees for inventory are **not enough** to answer whether all four subsequent steps completed. They require **transaction, session, region, or read-model** guarantees respectively.

## 2. Two Separate Axes: Consistency Level and Scope of Application

To avoid confusion, separate two axes:

**Axis A — Ordering / observation guarantee:** linearizability, sequential consistency, causal consistency, eventual consistency, bounded staleness, snapshot/serializable transactions, session guarantees…

**Axis B — Scope:** single key or document, partition, transaction, client session, region, region group, or entire system.

Never force everything onto a single “strong → weak” list while forgetting scope.

| Scope | Core Question | Example Guarantees |
|---|---|---|
| Single key / document | Are two writes to the same key ordered and read back properly? | Atomic updates, conditional writes, linearizable operations |
| Single partition | How are multiple rows in one partition observed and written? | Partition-local ordering, supported partition batches/transactions |
| Transaction | Do multiple operations commit together and isolate from concurrent writes? | Atomicity, snapshot isolation, serializability |
| Client session | After writing/reading, does that client ever see data go backward? | Read-your-writes, monotonic reads/writes, writes-follow-reads |
| Single region | What do clients across intra-region replicas observe? | Strong reads, quorums, read-after-write per configuration |
| Multi-region | When is a write in Region A readable in B? Can two regions both confirm conflicting writes? | Regional replication contracts, conflict resolution, globally coordinated consistency |
| External read model | Do search/caches/secondary indexes keep up with the source? | Async projections, bounded freshness SLOs, reconciliation |

A system can be **strong per key** yet **weak across regions**. One client can receive **session consistency** while another client in the same region has not seen the record yet. A transaction can protect multiple documents yet only within specific topology limits.

## 3. Foundational Concepts: Operations, Replicas, Authority, and Observation History

### 3.1. Operation

An operation can be:

- `GET(K)`;
- `PUT(K, v)`;
- `UPDATE(K) IF version = n`;
- `DELETE(K)`;
- A transaction containing multiple reads/writes;
- An index query;
- A read through a cache or read model.

When evaluating consistency, identify **which operation belongs to the contract**. Reading the primary source and reading a search index rarely share the same guarantee.

### 3.2. Replica

One key may live on multiple machines:

~~~text
                   K = balance:U42
                           |
              +------------+------------+
              |            |            |
              v            v            v
         Replica A    Replica B    Replica C
~~~

A client may read the nearest replica, leader, follower, or quorum group depending on configuration.

### 3.3. Authority

**Authority** is the node or protocol empowered to determine valid state upon conflict. It may be:

- A partition leader;
- An eligible quorum;
- A transaction coordinator;
- A consensus group;
- A record guarded by conditional writes;
- A single event log keyed by business entity.

“Having multiple replicas” **does not mean** every replica can independently decide a global invariant.

### 3.4. When Is a Write Confirmed?

Consider:

~~~text
T0: Client A PUT(K, v2)
T1: Database returns "success"
T2: Client B GET(K)
~~~

If B's `GET` is guaranteed to see v2 when no newer write occurred and B uses the contracted read path, that is a strong read-after-write guarantee. Under eventual consistency only, B may read v1 at T2.

Always ask further:

- Which write concern did A use?
- Where did B read from?
- Did B pass a session token?
- Are multiple regions involved?
- Is a lagging read model involved?
- Did a network partition or failover happen?

**A success response is meaningful only within the scope and acknowledgment level promised by the product.**

## 4. Common Consistency Levels and What They Do *Not* Automatically Guarantee

### 4.1. Linearizability

For operations within the guaranteed scope, outcomes can be explained as if each operation took effect at a single point between its invocation and response, while **respecting real-time order**.

If A completes writing `K=v2` before B starts reading K, and no newer write occurred, a valid linearizable read cannot return v1.

~~~text
A: PUT K=v2       [-------- success]
B: GET K                            [---- result v2]
                     time --->
~~~

**Scope warning:** linearizability of `K1` and `K2` individually does not create an atomic transaction updating both keys together.

### 4.2. Sequential Consistency

Operations can be arranged into a sequential order preserving **each client's program order**, without necessarily preserving real-time precedence across different clients.

Thus sequential consistency governs observation order, yet is weaker than linearizability on **real-time order**.

### 4.3. Causal Consistency

If event B **causally depends** on A, clients observing both must respect A-then-B ordering per system guarantees.

Example:

~~~text
A: Posts article P
B: Reads P then replies with comment C
~~~

B depends on P. A causally consistent observation must not present C as if it appeared before P in the relevant context.

Two independent writes with no causal link may be observed in different orders. **Causal consistency is not a single global total order for all operations.**

### 4.4. Eventual Consistency

When no new writes arrive, healthy replicas eventually converge to compatible states per the system's mechanics, under operational conditions promised by the service.

Before convergence, a client may:

- Read stale values;
- Read different values across replicas;
- Miss newly created records;
- See an un-updated projection.

**“Eventual” carries no absolute time limit** unless the product publishes and enforces a specific bound. Never promise “every replica matches within 100 ms” merely because test environments look fast.

### 4.5. Bounded Staleness

Some products offer a model capping version or time lag under defined conditions.

Conceptual model:

~~~text
Replicas may lag by at most K versions
or at most T time units
~~~

Exact details of K, T, and partition behavior depend on the product contract. When the bound cannot be met, the system may raise latency or make operations unavailable; never assume it keeps returning arbitrarily stale data forever while honoring the bound.

### 4.6. Consistent Prefix

Clients observe a **valid prefix** of the update sequence, never seeing inverted order within the stream covered by the model.

Given updates:

~~~text
v1 -> v2 -> v3
~~~

a client might not see v3 yet, yet must never see v3 while skipping required earlier steps in the prefix contract.

Never equate consistent prefix with serializable transactions across all data.

### 4.7. Session Consistency

Guarantees tied to **a sequence of operations identified as one logical session**. These may include read-your-writes, monotonic reads, monotonic writes, and writes-follow-reads.

Session consistency **does not mean** all other clients see new data immediately.

### 4.8. Transaction Isolation

A system may support snapshot isolation or serializable isolation for a transaction while individual queries hitting other replicas still use different consistency policies.

**Transaction isolation and replica consistency are related yet distinct axes.**

## 5. Per-Key Consistency Scope

### 5.1. What Is a Key?

Depending on the NoSQL store, a key may be:

- A Redis key;
- A DynamoDB item identified by partition key and sort key;
- A MongoDB document by `_id`;
- A Firestore document path;
- An HBase row key;
- A document in Couchbase;
- An aggregate/cell per Cassandra rules.

Never assume “key” always equals **partition**. Many items can share one partition; one item is not the entire partition.

### 5.2. Atomic Updates on a Single Key

Counter example:

~~~text
Counter[page:A] = 100

Client A: INCREMENT 1
Client B: INCREMENT 1
~~~

If the database provides atomic increments per key, applying both yields 102.

That fixes **lost updates** for simple increments. It does not ensure a report in another index sees 102 right away.

### 5.3. Conditional Writes for Single-Key Invariants

Inventory:

~~~json
{
  "productId": "P100",
  "available": 1,
  "version": 12
}
~~~

Atomic operation:

~~~text
IF available >= 1 AND version = 12:
    available = available - 1
    version = 13
ELSE:
    NOT_APPLIED
~~~

Two clients racing with expected version 12 cannot both succeed if the engine executes CAS properly within the same authority/scope.

**What you gain:** the item invariant is protected against same-item races.

**What you do not gain automatically:** an order record created, payment charged, GSI/search updated, or distant regions seeing the item right away.

### 5.4. Per-Key Linearizability Does Not Equal Multi-Key Atomicity

Suppose accounts A and B live on two keys, transferring 30:

~~~text
A.balance = 100
B.balance = 100
~~~

Two separate mutations:

~~~text
UPDATE A.balance -= 30
UPDATE B.balance += 30
~~~

Each mutation can be individually linearizable, yet a reader can observe:

~~~text
A.balance = 70
B.balance = 100
Total = 170
~~~

if reading between the two steps. The invariant “sum stays 200” **is not protected** by per-key correctness.

### 5.5. Notes on Deletes and Versions

A key deleted and recreated can hit the **ABA problem** if clients compare only current values. To protect lifecycle state, use generations, ETags, versions, or tombstones as supported.

Never treat reading `not found` on a potentially lagging replica as global proof that a key does not exist for unique creation.

## 6. Per-Partition Consistency Scope

### 6.1. Logical Partitions vs. Physical Partitions

A **logical partition** is the dataset sharing a partition key treated as a logical unit of querying/distribution by the product.

A **physical partition / shard** is an infrastructure storage/coordination unit. One physical partition may hold many logical partitions, and mappings can shift as the cluster scales.

Example:

~~~text
Logical partition key = customerId

Customer U42:
   Order O1
   Order O2
   Order O3
~~~

Yet not every system groups multiple orders of one customer into **one transaction** merely because they share a partition key. Specific APIs/guarantees are required.

### 6.2. Same Partition Does Not Automatically Mean One Atomic Write

A Cassandra partition holds many clustering rows. That optimizes reads/writes by access pattern, yet does not turn separate `INSERT`s in the partition into an SQL-style snapshot transaction.

Similarly, in DynamoDB, multiple items sharing a partition key do not automatically become one atomic item. Conditional writes guard one item; multi-item transactions use separate APIs.

### 6.3. Local Ordering

An engine may preserve mutation apply order within one partition, without any equivalent order across two different partitions.

~~~text
Partition P1:  A1 -> A2 -> A3
Partition P2:  B1 -> B2 -> B3
~~~

There is no basis to infer one global order:

~~~text
A1 -> B1 -> A2 -> B2 -> ...
~~~

unless the database or application provides an explicit global coordinator or transaction mechanism.

### 6.4. Hot Partitions and Consistency

Cramming every invariant into one partition shrinks coordination scope yet spikes contention:

- Many competing writers;
- Rising latency;
- Throughput capped by one partition's leader/replicas;
- Oversized partitions harder to maintain;
- Unrelated workloads slowed by a hot key.

Putting “every order in the whole system into one partition” makes consistency easy to reason about yet fails to scale. Balance correctness against aggregate boundaries.

### 6.5. Transactions Within One Logical Partition

Some systems like Azure Cosmos DB for NoSQL support transactional batches within the same **logical partition key**, subject to service limits. This is an example of **a transaction guarantee bounded by partition scope**, not something every NoSQL store gives for free within a partition.

## 7. Transaction Consistency / Isolation Scope

### 7.1. Multi-Operation Atomicity

An ideal transfer transaction:

~~~text
BEGIN
  Debit(A, 30)
  Credit(B, 30)
COMMIT
~~~

If either step fails before commit, the transaction must never expose half the result under its atomicity contract.

When a store supports multi-document/multi-item transactions, real scope still depends on:

- Which collections/tables;
- Which partitions/shards;
- Single vs. multiple regions;
- Transaction timeouts;
- Payload size / item count limits;
- Isolation level;
- Retry and unknown-commit handling.

### 7.2. Atomicity Differs from Isolation

**Atomicity:** all changes in the group commit as one unit or none do.

**Isolation:** what concurrent transactions are allowed to observe while running together.

A transaction can be atomic while developers still must understand snapshots, serializability, and conflict behavior to protect invariants.

### 7.3. Snapshot Isolation

A transaction reads a consistent snapshot at its logical start point, then applies writes per conflict rules.

~~~text
Tx A reads state S at snapshot t1
Tx B updates data
Tx A can keep reading data at snapshot t1
~~~

Snapshot isolation helps avoid **fractured reads** in many cases, yet **does not always prevent write skew**.

### 7.4. Write Skew Even When Individual Records Use CAS / Valid Writes

Hospital rule:

> Every shift must always have at least one doctor on call.

Data:

~~~text
Doctor D1: onCall=true
Doctor D2: onCall=true
~~~

Transaction A reads D1/D2, sees D2 on call, and sets `D1=false`. Transaction B reads D1/D2 in another snapshot, sees D1 on call, and sets `D2=false`.

If both transactions write **two disjoint documents** and isolation only blocks write–write conflicts on the same document, both can commit:

~~~text
D1=false
D2=false
~~~

This is write skew. Protecting set invariants may require **serializable isolation**, an atomic conditional aggregate, or a shared lock/authority.

### 7.5. Serializability and Strict Serializability

**Serializability** requires transaction outcomes equivalent to some valid serial order. **Strict serializability** adds real-time order between completed transactions, making it a stronger guarantee.

Do not confuse:

- Linearizable single-document updates;
- Serializable multi-document transactions;
- Causal reads within a session.

They answer different questions and can exist at different scopes.

### 7.6. A Transaction's Snapshot Does Not Apply to Later External Reads

A transaction commits, and then a client reads through a cache, search index, or another region: that read does not automatically inherit **the old snapshot** or the finished transaction's guarantees.

Every post-commit observation contract must specify **the read path**.

## 8. Session Consistency Scope

### 8.1. What Is a Logical Session?

A session may be an operation sequence on an SDK connection, a client object, or a logical session carrying an explicit token—depending on the product.

Example:

~~~text
Mobile client U42
    |
    +--> Write profile: language="en"
    |
    +--> Read profile in another region/replica
~~~

The user expects saving language “en” and reloading to show “en,” even if another user reads a lagging replica.

That is the classic **read-your-writes** use case.

### 8.2. Read-Your-Writes (RYW)

After a session writes `K=v2` successfully, subsequent reads of K in **the same session** must see v2 or a valid newer state per system semantics.

~~~text
Session S:
  PUT K=v2 -> success
  GET K    -> v2 (or a valid newer version)
~~~

RYW does not force every other session to see v2 right away.

### 8.3. Monotonic Reads (MR)

If a session already read v5, it must never regress to v3 in subsequent reads under the model's rules.

~~~text
Session S:
  GET K -> v5
  GET K -> v6
  GET K -> v4   // Violates monotonic reads unless another write explains it
~~~

Especially important when clients switch replicas or regions.

### 8.4. Monotonic Writes (MW)

Writes issued by **the same session** must apply in their required order:

~~~text
Session S:
  PUT profile.status="STARTED"
  PUT profile.status="COMPLETED"
~~~

A replica must not apply “COMPLETED” and later overwrite it with a delayed “STARTED” when the contract promises monotonic writes.

### 8.5. Writes-Follow-Reads (WFR)

If a session read a state, subsequent writes depending on that state must be ordered **causally after the writes that produced what was read**.

Example:

~~~text
Session B:
  READ post P
  WRITE comment C replying to P
~~~

C depends on P. WFR preserves “saw P before writing C” within the model's scope and conditions.

### 8.6. Session Tokens / Causal Metadata

To preserve these guarantees across replicas or regions, SDKs/services attach tokens representing:

- Observed versions or log positions;
- Causal dependencies;
- Session progress;
- Partition progress.

Clients or backends must propagate tokens cleanly across requests. If every HTTP request spins up a fresh DB client and discards session metadata, guarantees **can vanish even though the SDK supports session consistency**.

### 8.7. A Session Is Not an Eternal User Account

One person logged into the same account on a phone and a laptop does not automatically mean both devices share a database session token.

If you need “Device A's edit appears immediately on Device B,” you cannot rely solely on A's RYW. You need cross-device contracts, propagation, synchronization, and read routing.

### 8.8. Causal Consistency Does Not Create Multi-Record Transactions

A session can observe operations in causal order yet still read a state where two keys were updated by two separate operations rather than one atomic commit.

For instance, “update Order then update Inventory” preserves order while still leaving a window where readers see the new Order and old Inventory. Causal ordering **does not equal atomicity**.

## 9. Deployment Region Scope (Region Consistency)

### 9.1. A Single Region Holds Multiple Replicas

A physical region often spans multiple availability zones and replicas:

~~~text
Region A
  ├── AZ1 / Replica A1
  ├── AZ2 / Replica A2
  └── AZ3 / Replica A3
~~~

A product can provide strongly consistent reads or quorum writes **within a region** without making other regions see writes instantaneously.

### 9.2. Cross-Region Replication

~~~text
       Region A                      Region B
     +----------+                  +----------+
     | Replica  | -- async log --> | Replica  |
     | A        |                  | B        |
     +----------+                  +----------+
        ^
        |
   Client writes
~~~

At T1, A confirms write v2; B still holds v1 due to network/replication lag. A client reading B at T2 may see v1 if the deployment model permits stale reads.

**Thus “write succeeded” must always be read alongside its write acknowledgment scope.**

### 9.3. Single-Writer Region

A design funneling writes to Region A:

- Easy single authority for write ordering.
- Region B receives asynchronous replication.
- Reads in B may lag.
- If A fails, failover must determine commit checkpoints and replicated state.

If cross-region read-your-writes is needed, route reads to A, wait for replication, or carry tokens selecting caught-up replicas.

### 9.4. Multi-Writer Regions

If both A and B accept writes:

~~~text
Region A: UPDATE K -> vA
Region B: UPDATE K -> vB
~~~

you need **conflict detection/resolution** rules or pre-commit coordination.

Policies may include:

- One region/leader owning authority per key;
- Cross-region consensus/quorums;
- Last-write-wins by timestamp/metadata;
- CRDT merges;
- Application-level conflict resolution;
- Rejecting certain operations.

**Last-write-wins does not enforce business invariants** like non-negative inventory or unique usernames. Two regions may both return success for conflicting claims before one value is later picked as “winner.”

### 9.5. Asynchronous Replication and Durability

A write confirmed in Region A may be **durable inside A** yet absent in B. If A fails unrecoverably before replicating, failing over to B can lose some acknowledged writes per the designed RPO.

That is a related **durability / disaster recovery** question, distinct from read consistency. Separate:

- Do reads see the latest state?
- After failover, do ACKed writes survive?
- How much data can be lost (RPO)?
- How long does recovery take (RTO)?

Never use the word “strong” while ignoring region scope and failure models.

## 10. Five-Layer Summary Diagram

~~~text
                       Client session S1
                              |
                     causal/session token
                              |
                              v
                  +-----------------------+
                  | Region A              |
                  |                       |
                  | Partition P1          |        Region B
                  |  K1, K2, K3           |        +-------------+
                  |  key-level operations | --rep-> | replicas    |
                  |                       |        | stale/fresh  |
                  | Partition P2          |        +-------------+
                  |  K4, K5               |
                  |                       |
                  | Transaction boundary  |
                  |  {K1, K4}? Depends    |
                  |  on database/API       |
                  +-----------------------+
                              |
                              v
                     Search / cache view
                   (separate propagation)
~~~

Each boundary poses its own question:

1. **Key:** Is `K1` updated atomically?
2. **Partition:** Do `K1,K2,K3` share ordering or transaction guarantees?
3. **Transaction:** Can `K1,K4` commit together?
4. **Session:** After writing `K1`, does `S1` read it back?
5. **Region:** When does `S2` in Region B see `K1`?
6. **Projection:** Do search/caches reflect `K1` yet?

A feature is correct only when every boundary crossed by its invariants is properly handled.

## 11. Common Observation Bugs When Scope Is Misunderstood

### 11.1. Stale Read

~~~text
PUT K=v2 -> success at leader
GET K at lagging replica -> v1
~~~

A user edited their profile yet sees old data.

### 11.2. Read Skew / Fractured Read

A transfer updates A and B; a reader without a multi-key snapshot sees one key pre-transfer and the other post-transfer:

~~~text
Read A.balance -> 70
Read B.balance -> 100
~~~

If reports expect total 200 at one consistent instant, that violates the reporting contract even though each individual key read was valid.

### 11.3. Lost Update

Two clients both read v7 and write from snapshot v7; one overwrites the other's work. Needs CAS, versioning, or transactions.

### 11.4. Write Skew

Two transactions read snapshots of two records and write disjoint records, breaking a set invariant. Snapshot isolation does not necessarily prevent it; serializability or a shared authority is needed.

### 11.5. Read-Your-Writes Violation

Session S writes v2 successfully, then reads v1 despite requesting RYW. Often caused by dropped tokens or read routes outside the guarantee scope.

### 11.6. Monotonic-Read Violation

A session reads v5 and then v4 across region/replica switches without any valid reverting write.

### 11.7. Non-Repeatable Read

The same transaction/flow reads one row twice and observes two different values. May be permitted or forbidden depending on isolation level—never assume every transaction has repeatable reads.

### 11.8. Phantom Read

A transaction queries a predicate, a concurrent mutation commits, and re-running the predicate returns added/removed rows. Phantom prevention depends on isolation and index/locking protocols; per-key atomicity is insufficient.

## 12. DynamoDB: Separating Items, Transactions, Indexes, and Regions

Amazon DynamoDB clearly illustrates **one product offering multiple read paths with different consistency scopes**.

### 12.1. Single Item

DynamoDB supports conditional writes on an item, e.g.:

~~~json
{
  "TableName": "Inventory",
  "Key": {
    "PK": {"S": "PRODUCT#P100"}
  },
  "ConditionExpression": "#a >= :one",
  "UpdateExpression": "SET #a = #a - :one",
  "ExpressionAttributeNames": {
    "#a": "available"
  },
  "ExpressionAttributeValues": {
    ":one": {"N": "1"}
  }
}
~~~

The condition evaluates atomically within the item. This protects the single-item invariant without atomically creating a separate order item.

### 12.2. Table / Index Read Consistency

Within supported APIs and configs:

- Base-table reads can select eventually consistent or strongly consistent reads within service scope.
- Local secondary indexes offer strong read options matching the base table.
- Global secondary indexes (GSIs) replicate asynchronously and **do not support strongly consistent reads like base tables**.
- DynamoDB Streams have their own semantics, not GET snapshot semantics.

For example, a base item changed status while its status GSI lags: querying the GSI may not reflect the update yet. Never treat a GSI miss right after a write as absolute proof the mutation never happened.

### 12.3. `TransactWriteItems` and `TransactGetItems`

DynamoDB offers multi-item transaction APIs subject to item-count, size, and scope limits. Those provide **multi-item transaction** guarantees, distinct from single-item conditional updates.

Never assume a single-region transaction automatically includes Global Table replicas in other regions inside one atomic commit.

### 12.4. Global Tables

Global Tables replication and consistency depend on table type, deployment mode, supported regions, and service version. Never apply a blanket rule “every global table is always eventual” or “every global table is always strong” across all modern modes.

For multi-region writes, check the exact enabled replication/consistency mode, conflict behavior, and post-replication transaction visibility. **Single-item conditional success in one region does not prove global uniqueness across regions if concurrent writes and separate conflict resolution remain possible.**

### 12.5. Designing an Order Flow Properly

To create an Order and decrement Inventory together, use an appropriate transaction or an idempotent reservation ledger. To read a just-created Order, use a supported strong read or session/read routing; never promise instant GSI results while the index is eventual.

## 13. Cassandra: Consistency Levels and Replica Scope

Apache Cassandra lets you select a **consistency level** per read/write request within a given topology.

### 13.1. ONE, QUORUM, ALL

With replication factor = 3 in one datacenter, the conceptual model:

| Consistency Level | General Meaning |
|---|---|
| ONE | Requires response from one eligible replica |
| QUORUM | Requires majority of eligible replicas in quorum scope |
| ALL | Requires all replicas in scope to respond |
| LOCAL_QUORUM | Quorum within the local datacenter per replication config |
| EACH_QUORUM | Quorum in each datacenter per supported semantics |
| SERIAL / LOCAL_SERIAL | Serial consistency tied to LWT/Paxos within corresponding scope |

This is conceptual—never a substitute for docs on replication strategies, pending replicas, transient replication, failures, and Cassandra versions.

### 13.2. Quorum Intersection Rule

A familiar heuristic:

\[
R + W > RF
\]

In a simple replica model, if read replica count R plus write replica count W exceeds replication factor RF, the two replica sets must overlap.

Example `RF=3, R=2, W=2`:

~~~text
Write acknowledged by A, B
Read queries B, C
Intersection = B
~~~

Overlap raises the chance of observing newer writes, yet **does not automatically prove strong linearizability across all histories**. You still must examine timestamp reconciliation, concurrent writes, clock skew, failures, stale replicas, tombstones, LWTs, and read paths.

### 13.3. LWT vs. Regular Writes

Cassandra uses LWT with `IF` for conditional mutations via consensus within supported scope:

~~~sql
UPDATE reservations_by_id
SET state = 'CONFIRMED',
    version = 8
WHERE reservation_id = 'R100'
IF state = 'PENDING' AND version = 7;
~~~

LWT has different latency and conflict semantics from regular writes; setting `CL=QUORUM` on a regular write does not equal CAS. Nor is an LWT on one partition an atomic transaction spanning multiple different partitions.

### 13.4. Multi-DC and `LOCAL_QUORUM`

If a cluster spans datacenters A and B, `LOCAL_QUORUM` from a client in A only requires quorum inside A per topology. It does not guarantee replicas in B already received the mutation.

When a client switches DC/region and reads in B, it can observe older state if replication lags and the read contract does not force waiting.

### 13.5. Repair and Tombstones

A quorum-acknowledged write does not prove every replica knows about a delete. If a replica stays offline past tombstone grace periods without repair, stale data can resurrect under certain conditions.

Per-request consistency levels never replace **anti-entropy repairs, tombstone policies, and node operations**.

### 13.6. Materialized Views and Denormalized Tables

Cassandra apps often maintain multiple query tables per access pattern. Updating base and query tables in one request does not automatically form an **ACID transaction across all read models**. Design idempotency, event propagation, and reconciliation.

## 14. MongoDB: Read Concern, Write Concern, and Sessions / Transactions

MongoDB exposes several independent controls:

- **Write concern**: write acknowledgment level;
- **Read concern**: snapshot/read guarantees requested;
- **Read preference**: choosing primary vs. secondary nodes for reads;
- **Client session**: context for causal consistency / transactions;
- **Multi-document transactions**: grouping operations within supported scope.

### 14.1. Single-Document Atomic Updates

~~~javascript
db.inventory.updateOne(
  {
    _id: "P100",
    available: { $gte: 1 }
  },
  {
    $inc: { available: -1 }
  }
);
~~~

Filter and update apply atomically to the matching document. That does not automatically create a separate Order document atomically.

### 14.2. Majority Write Concern Does Not Mean Every Read Is Latest

A write with majority acknowledgment satisfies write-concern durability/replication rules. If a client then reads a secondary using an unsuitable read preference/concern, **never assume** that read carries primary-linearizable semantics.

Likewise, `readConcern: "majority"` does not mean a cluster-wide real-time read like `linearizable`. Each concern addresses a distinct condition.

### 14.3. Causally Consistent Sessions

When configured and paired with matching read/write concerns (typically `majority` for causal guarantees documented by MongoDB), causal sessions preserve:

- Read-your-writes;
- Monotonic reads;
- Monotonic writes;
- Writes-follow-reads.

This depends on **reusing the same session / propagating causal metadata**, not merely sharing a `userId`.

### 14.4. Snapshot Transactions

MongoDB supports multi-document transactions on eligible topologies, with dedicated read concerns, write concerns, and commit semantics. When multiple document reads must share one snapshot, use a transaction rather than separate `findOne()` calls hoping they align.

Keep transactions short, and follow driver retry/unknown-commit mechanics on uncertain commits. Never hold a transaction open while awaiting an external payment API.

### 14.5. Reads via Cache or Search Do Not Inherit Sessions

If after a MongoDB commit the app reads Redis or Elasticsearch/OpenSearch, MongoDB's causal session **does not follow along**. For smooth UX, APIs must check freshness/versions in each read model or temporarily read the source.

## 15. Azure Cosmos DB for NoSQL: Five Models and Distinct Scopes

Azure Cosmos DB for NoSQL defines five consistency levels:

1. Strong;
2. Bounded staleness;
3. Session;
4. Consistent prefix;
5. Eventual.

Understand these guarantees by **account configuration, regions, sessions, and supported operations**, rather than assuming a level name grants multi-item transactions across all partitions.

### 15.1. Strong

Strong consistency aims to serve the latest committed state per contract within supported scope, trading off coordination, latency, and deployment constraints. Never assume every multi-region configuration supports strong mode as desired; verify regions and replication setup.

### 15.2. Bounded Staleness

Guarantees staleness bounded by version count or time under documented service conditions. Useful when trading freshness for latency with a **meaningful bound**, while still planning for unavailability/latency spikes if partitions prevent meeting the bound.

### 15.3. Session

Usually ideal when a client must see its own writes while other sessions may read slightly lagging replicas. Session tokens must be propagated across requests or SDK instances by design.

### 15.4. Consistent Prefix and Eventual

Weaker models on freshness/ordering, chosen when applications tolerate propagation lag to optimize performance/availability. **Do not lump both into “anything goes”**; prefix still carries ordering guarantees.

### 15.5. Transactional Batches per Logical Partition

Cosmos DB for NoSQL provides transactional batches and server-side execution scoped to **the same logical partition key**, not atomically across arbitrary partitions.

Separate two questions:

- At what consistency level do clients read?
- Which writes share **the same transaction boundary**?

Changing consistency level does not expand transactional batch boundaries.

### 15.6. Session Tokens Do Not Prove Every Region Caught Up

If two clients/SDKs do not share the same session token or read via different routes, one client can still observe older state per session rules. A **session** guarantee is not a guarantee for all global readers.

## 16. Firestore: Strong Reads, Transactions, and Document Scope

Cloud Firestore provides consistency guarantees for document/query reads and transactions per its service model. Transactions can provide **commit-time serializable isolation** under supported conditions.

### 16.1. Reading and Writing Documents

A document path:

~~~text
inventory/P100
~~~

can update with preconditions or transactions to prevent lost updates.

Conceptual example:

~~~javascript
const ref = db.collection("inventory").doc("P100");

await db.runTransaction(async (tx) => {
  const snapshot = await tx.get(ref);
  if (!snapshot.exists) {
    throw new Error("NOT_FOUND");
  }

  const available = snapshot.get("available");
  if (available < 1) {
    throw new Error("OUT_OF_STOCK");
  }

  tx.update(ref, { available: available - 1 });
});
~~~

Transaction callbacks may retry, so never call payment APIs or send emails directly inside the callback.

### 16.2. Transaction Scope vs. Session Scope

A transaction spanning multiple reads/writes within service limits protects wider invariants than a single-document update. Yet once committed, external search/exports/caches outside Firestore do not share that transaction.

### 16.3. Concurrency Modes and SDKs

Firestore uses optimistic/pessimistic concurrency modes depending on edition/configuration and SDK type (mobile/web vs. server). Never assume “reading a document in a transaction locks out every other reader” in all cases.

### 16.4. Multi-Region Locations

Selecting a multi-region location shapes replication distribution and availability/latency traits; it is never a reason to ignore transaction limits or external access paths. Check exact guarantees for your edition, SDK, and configuration.

## 17. Redis: Single-Key Atomic Commands Are Not Multi-Region Consistency

Redis executes commands like `INCR` atomically on a key within its instance/cluster semantics.

~~~redis
INCR counter:page:A
~~~

Yet a Redis deployment has its own primary/replica setup, replication, and failover behavior:

- Client writes succeed on primary.
- Replicas may not have received updates yet.
- Replica reads can see stale values.
- Failover before replication completes can lose writes depending on configuration.

### 17.1. `WAIT` Does Not Make Everything Linearizable

Redis provides commands to wait for replica acknowledgments under specific conditions. Yet that does not turn Redis into a durable consensus transaction store surviving every failover with zero write loss.

Distinguish **replica received**, **durable on replica disk**, **failover preserves commits**, and **reads see the right version**.

### 17.2. Redis Cluster and Multi-Key Operations

Two keys in different hash slots can live on different shards. Never assume Lua or `MULTI` on one node gives multi-shard atomic transactions.

When using Redis as a distributed lock guarding MongoDB/Cassandra, every writer must honor the lock or targets must verify fencing tokens; Redis command atomicity does not police writes in external stores.

## 18. Search Indexes and Read Models: Consistency Scope Outside the Source Database

### 18.1. Search Refresh

Elasticsearch/OpenSearch use **near-real-time search**: a document may be indexed and write-acknowledged yet require a refresh before `_search` queries see it.

~~~text
Source Write -> Search index update acknowledged
                          |
                          | refresh interval
                          v
                       Search visible
~~~

A direct GET by ID or special API can have different visibility semantics than `_search`. Never treat an empty search result as proof a document was never written.

### 18.2. Read Models via CDC / Outbox

~~~text
Orders DB
   |
   +--> OrderByCustomer projection
   |
   +--> Search index
   |
   +--> Analytics
~~~

Projections can sit at different points:

~~~text
Orders DB        : Order O100 version=12
OrderByCustomer  : version=11
Search           : version=10
Analytics        : latest batch
~~~

No matter how strong source transactions are, each read model needs its own freshness contract.

### 18.3. Expressing Freshness With Versions / Checkpoints

An API can store:

~~~json
{
  "orderId": "O100",
  "sourceVersion": 12,
  "status": "PAID"
}
~~~

In a projection:

~~~json
{
  "orderId": "O100",
  "sourceVersion": 11,
  "status": "CREATED"
}
~~~

Clients/backends can detect lagging projections when they know the target version. However, **per-item versions do not create a snapshot of an entire list**; list-wide consistency needs checkpoints or snapshot semantics.

### 18.4. Never Promise Cache Freshness Using Source Consistency

If Redis caches update behind MongoDB, MongoDB returning a strong `readConcern` does not stop Redis from returning stale entries. Use cache invalidation, versioned keys, post-write cache bypasses, TTLs, or application consistency tokens.

## 19. Choosing a Read Level Does Not Mean Choosing the Right Read Location

An API may expose a “strong read” parameter, yet if queries flow through:

~~~text
API -> Redis cache -> Search -> Data source
~~~

check which layer actually served the read:

- Does Redis hold a stale key?
- Has Search refreshed?
- Did the API bypass the read model?
- Did the client send a session token?
- Did routing reach the right authority?

**Consistency is an end-to-end guarantee of the read path the user actually experiences**, not just a driver flag buried deep inside.

## 20. Pagination Does Not Automatically Carry a Snapshot

Suppose a user browses latest orders:

~~~text
Page 1: O105, O104
Page 2: O103, O102
~~~

With offsets and arriving orders, items can duplicate or vanish as offsets shift.

Keyset/continuation tokens reduce offset-shift bugs, yet **do not create a snapshot** of the full result set:

- New records with backdated timestamps can slip onto later pages.
- Records changing sort keys can duplicate or skip.
- Database continuation tokens may mark cursor position rather than a snapshot ID.

To export an exact dataset at a single point in time, use engine-supported snapshots, PIT exports, transactions, or explicitly versioned data cuts.

## 21. Quorum Intersection Does Not Replace Multi-Key Transactions

A design mistake:

> “We use QUORUM for all writes and reads, so transferring between two accounts is ACID.”

Per-operation quorums coordinate replicas within each single operation, yet two separate mutations:

~~~text
Debit(A)
Credit(B)
~~~

can still crash between steps. Transfer atomicity cannot be deduced from `R+W>RF`.

Likewise:

- MongoDB majority writes do not merge two `updateOne()` calls into a transaction.
- DynamoDB strong reads do not join two separate conditional writes.
- Cosmos session consistency does not create multi-partition transactions.
- Redis single-key atomic commands do not protect multi-shard transactions.

**The guarantee boundary must encompass the entire invariant.**

## 22. Session Consistency and Multi-Request Web APIs

### 22.1. Stateless Web APIs

Each HTTP request can hit a different pod:

~~~text
Browser
  |
  +--> POST /profile  -> Pod A -> DB client session SA
  |
  +--> GET /profile   -> Pod B -> DB client session SB
~~~

If DB sessions live only in Pod A's memory, Pod B may miss the latest write the user needs to see.

### 22.2. Three Design Approaches

1. **Sticky routing/sessions:** pin requests to one context, while handling failovers and scaling.
2. **Session token propagation:** API returns a token the client sends back; backend validates and passes it into the DB SDK per contract.
3. **Read from authority after write:** freshness-critical reads route to leaders / strong reads.

Each has trade-offs. Sticky routing does not fix stale read models; tokens cannot cross into unrelated engines without an integration protocol.

### 22.3. Illustrative API Contract

Response after update:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "profile": {
    "userId": "U42",
    "language": "en",
    "version": 13
  },
  "consistencyToken": "opaque-token"
}
~~~

Subsequent read request:

~~~http
GET /api/profiles/U42
X-Consistency-Token: opaque-token
~~~

The backend uses the token to enforce a minimum read point or route properly—**only if it can actually enforce it**. Never emit decorative headers and promise RYW if the DB/API cannot back it up.

### 22.4. Bind Tokens to Authorization / Context

If a token embeds session/region/partition checkpoints, never trust it as a credential. APIs must still authenticate users and tenants, bounding token size, version, lifetime, and scope.

Tenant T1's token must never authorize reading Tenant T2's data.

## 23. Multi-Region, Latency, and Availability

### 23.1. Physical Latency Does Not Disappear

If a write in Vietnam must await quorums in distant regions, network round-trip times add significant latency.

Designs often prioritize:

- Strong consistency within one region;
- Session/causal guarantees for clients;
- Asynchronous replication to other regions;
- Global strong coordination only for a small set of critical operations.

No single choice fits every data type.

### 23.2. During Network Partitions

If connectivity between Regions A and B splits:

- A system prioritizing global strong consistency may reject reads/writes to avoid dual authorities.
- A system prioritizing local availability may accept writes and resolve conflicts later.
- A system using session tokens may **wait** or error when replicas fall behind the session watermark.

These are deliberate consistency, availability, and latency trade-offs under network faults—never simplify to “NoSQL is AP, SQL is CP.”

### 23.3. CAP and PACELC Are Reasoning Tools, Not Fixed Product Labels

CAP states a constraint on consistency and availability during network partitions in a theoretical model. PACELC highlights latency/consistency trade-offs even without partitions.

Never label an entire database without asking:

- Which operation?
- Which key?
- Which read/write concern?
- Which region/topology?
- Which failure model?
- Is availability defined as valid responses or accepting writes blindly?

One product often provides multiple configurations and APIs with different trade-offs.

## 24. Scenario: Updating a Profile Across Two Devices

User U42 uses a phone and a laptop.

~~~text
T0 Phone: sets language=ja, confirmed
T1 Phone: reloads screen
T2 Laptop: refreshes profile
~~~

### 24.1. Requirement: RYW Only

If the product only requires the phone not to see stale state after saving, **session consistency** on the phone can suffice. The laptop may temporarily see the old version per contract with appropriate UI messaging.

### 24.2. Requirement: Both Devices See Updates Immediately

Single-session RYW is **no longer enough**. You need supported strong/global read paths, push invalidation, synchronization, or shared version watermarks—with explicit SLAs.

### 24.3. Requirement: Concurrent Edits Without Lost Updates

Phone edits language while laptop edits timezone from the same snapshot. Use versions/ETags, independent field-level patches, or proper conflict resolution to prevent lost updates. RYW alone does not prevent cross-device lost updates.

## 25. Scenario: Cart, Checkout, and Inventory

### 25.1. Per-Item Invariant

~~~text
available(P100) >= 0
~~~

Use conditional decrements at the inventory source.

### 25.2. Multi-Item Invariant

~~~text
If order is confirmed, inventory is reserved and
the reservation belongs to that exact order.
~~~

If inventory and order sit in two items, use a scoped transaction or a stateful reservation/idempotency/compensation workflow.

### 25.3. Single-Session Experience

After placing an order, the user expects “My Orders” to list `O100`. If that list is an async projection, the API can:

- Return `O100` directly from the create response;
- Read the authoritative source after create;
- Pass a version/token to wait for the projection watermark;
- Display “syncing” status within SLO bounds.

Never promise RYW on an async projection solely because the source write succeeded.

### 25.4. Customer Support in Another Region

Support staff in Region B might not see a brand-new order under async replication. Decide whether business workflows tolerate a few seconds of lag or must route reads to the source.

## 26. Scenario: Accounts and Balances

A financial application must protect balances and journal entries:

~~~text
Account A -> debit 30
Account B -> credit 30
Ledger L -> record transfer
~~~

Desired guarantees may include:

- No negative balances if ruled;
- At most one transfer per idempotency key;
- Never losing one leg of a transfer;
- Durable audit trail;
- Never reporting total balances from mismatched versions.

With three separate conditional writes, **each write can succeed on its own key while the overall workflow breaks** on a mid-flight crash.

Choose a transaction/ledger design or a saga with explicit compensation states. For “total balance as of time T” reports, also enforce matching snapshot/read consistency.

Never equate “every item supports consistent reads” with “reading multiple items gives a shared snapshot.”

## 27. Scenario: Login Sessions and Access Permissions

Suppose an admin revokes U42's permissions at T0. A session in another region still hits a stale ACL cache.

This is not merely UX:

- Accepting stale permissions post-revocation creates security risk.
- User U42's own session consistency will not automatically reflect an admin session's revocation.
- Asynchronous ACL read models turn replication lag into security exposure.

### 27.1. Safer Contract

For sensitive actions, systems can:

- Verify permissions at the authority;
- Use revocation epochs/versions;
- Bind tokens/sessions to permission versions and check freshness;
- Bound cached credential lifetimes tightly;
- Deny or wait when current permissions cannot be confirmed.

Define threat models and revocation SLAs. **Eventual consistency is rarely an adequate contract for permissions requiring immediate revocation.**

### 27.2. Per-Session Guarantees Do Not Replace Authorization

A client holding an RYW token cannot use it to read outside its tenant or bypass ACLs. Consistency and security are independent requirements that must both hold.

## 28. Selection Patterns by Access Path

| Requirement | True Scope | Design Direction |
|---|---|---|
| Atomic view-count increment | One key | Atomic increment |
| Never oversell one SKU | One inventory item | Conditional update / CAS |
| No duplicate usernames | One global business key | Unique claim/constraint at proper authority |
| Update Order and Reservation together | Multiple items | Scoped transaction or durable workflow |
| Read multi-item report at one point | Set of records | Snapshot/serializable read or data cut |
| Save profile and reload accurately | One session | RYW / session token or strong route |
| Phone and laptop always see newest state | Multiple sessions | Cross-session visibility contract / strong reads |
| Read documents in a distant region | Cross-region | Regional consistency / freshness SLO |
| Search reflects edits in seconds | Projection | CDC lag/refresh SLO + reconciliation |
| Immediate ACL revocation | Multi-service / session / region | Authoritative checks, revocation generations |
| Export full dataset without duplicates/gaps | Multiple pages | Snapshots / exports / checkpoints, not offsets alone |
| Non-duplicate payments | Multiple systems | Idempotency + ledger / reconciliation |

Right choices start from **the scope of invariants and observers**, not from picking a consistency buzzword.

## 29. Performance Trade-Offs by Scope

### 29.1. Broader Coordination Costs More

Guarantees spanning multiple machines or regions add:

- Extra network round trips;
- Quorum/consensus coordination;
- Higher contention;
- Higher tail latency;
- Lower write availability during network faults;
- Higher transaction/retry overhead.

A strong per-key operation inside one partition can be much cheaper than an atomic transaction across many shards.

### 29.2. Yet Weak Consistency Has Costs Too

Choosing eventual consistency for availability shifts work onto the application:

- Conflict resolution;
- Idempotency;
- Reconciliation;
- Syncing UI state;
- Versioned read models;
- Handling duplicate work;
- Supporting users confused by divergent views.

Cost never vanishes—it **shifts from database coordination to application correctness**.

### 29.3. Do Not Crank Everything to Maximum by Instinct

One product may combine:

- Strong/conditional operations for inventory and quotas;
- Serializable transactions for transfers;
- Session consistency for profile UI;
- Eventual replication for analytics/search;
- Cross-region strong coordination for critical admin permissions.

Classifying per use case balances performance and correctness far better than one blanket setting for all data.

## 30. Designing Verifiable API Contracts

An API specification should state clearly:

1. Which store is the authoritative source?
2. After a write succeeds, what guarantee does the client get?
3. Which reads count as part of the same session?
4. How stale can cache/index reads be?
5. Must reads from another region wait for replication?
6. Which objects does a transaction cover?
7. When required consistency cannot be met, does the server wait, error, or return labeled stale data?
8. Across which partitions, queries, or regions is a token/checkpoint valid?
9. Are shared snapshot reads supported?
10. On failover, are ACKed writes guaranteed to survive?

### 30.1. Sample “Single Session” Contract

> After a profile update succeeds, subsequent profile GETs within the same logical session and API route will not return a version older than the confirmed version, provided the session token is maintained per contract.

### 30.2. Sample “Eventual Projection” Contract

> After an order commits at the source, search listings may lag before showing it. The API returns `sourceVersion` and sync status; actions requiring exact state re-verify against the source.

### 30.3. Sample “Transaction” Contract

> Writes inside transaction T across supported resources commit atomically at the specified isolation level. Reads hitting external read models are not covered.

### 30.4. When a Promise Cannot Be Honored

If a replica has not reached the token or the authority region is isolated, the backend must not silently fall back to an eventual read while claiming “saw your write.” Depending on domain rules, it may:

- Wait within a deadline;
- Route to a sufficiently fresh node;
- Return a retryable error;
- Return explicitly labeled/versioned stale data **only when the contract permits it**.

## 31. Designing History-Based Consistency Tests

Simple “PUT then GET” tests on a healthy cluster easily miss bugs.

### 31.1. Capturing Operation Histories

Record:

~~~json
{
  "operationId": "op-1001",
  "clientId": "C1",
  "sessionId": "S1",
  "region": "A",
  "type": "WRITE",
  "key": "K1",
  "value": "v2",
  "startedAt": "...",
  "completedAt": "...",
  "result": "ACK"
}
~~~

Capture both start/end times and results. On timeout, record `UNKNOWN` rather than guessing `FAIL`.

### 31.2. Per-Key Linearizability Tests

Have multiple clients read/write key K concurrently with overlapping intervals. Check whether a valid sequential order exists respecting real-time precedence of completed operations.

A stale read after a completed write, with no intervening concurrent write, violates linearizability on that read path.

### 31.3. Transaction Atomicity Tests

Inject a crash after debiting and before crediting in a workflow:

- With transactions, verify zero half-committed states appear.
- With sagas/ledgers, verify recovery/compensation matches domain rules—without calling it an atomic transaction if it lacks that guarantee.

### 31.4. Session Guarantee Tests

Within one session:

~~~text
WRITE K=v2
READ K
READ K
Switch region/replica
READ K
~~~

Verify read-your-writes and monotonic reads. Tests must genuinely propagate session tokens; dropping the token tests a different path.

### 31.5. Causal Ordering Tests

Client A posts P; Client B reads P and posts comment C. Check whether another client ever observes C before P within the causal consistency scope.

### 31.6. Cross-Region Lag Tests

Write v2 in A and measure how long until B observes v2 across varying key counts and loads. Measure p95/p99 and failover behavior, not just averages.

Unless the product guarantees bounded staleness, this is **observed lag**, not a hard guarantee you can promise unconditionally.

### 31.7. Distributed Fault Injection

- Shut down or disconnect a replica;
- Inject network latency;
- Partition two regions;
- Trigger leader failover;
- Introduce safe clock skew in test environments;
- Retry after timeouts / unknown commits;
- Pause CDC / introduce consumer lag;
- Restore from older backups.

Run fault experiments in controlled environments with tested recovery plans—never arbitrarily on production.

## 32. Monitoring Consistency and Freshness

| Metric Group | Examples | Question Answered |
|---|---|---|
| Replication | Per-region/replica lag in bytes, time, log position | How far behind is Region B? |
| Session | Reads waiting on tokens, watermark-unmet errors | Are RYW/MR holding up? |
| Transaction | Commits, aborts, conflicts, timeouts | Are multi-record invariants heavily contended? |
| Quorum | Read/write CL, timeouts, unavailabilities | Are regions/replicas failing to respond? |
| Read model | `sourceVersion - projectionVersion` | How stale are search/indexes/caches? |
| Failover | Observed RPO, recovery time, rollbacks | Do ACKed writes survive as promised? |
| Correctness | Oversells, duplicate claims, fractured reports, stale ACLs | Are business invariants breaking? |
| Latency | p50/p95/p99 by consistency mode and region | How does strictness affect UX? |
| Retry | Unknown outcomes, duplicate request IDs | Are uncertain commits reconciled? |
| Repair | Anti-entropy progress, tombstone age risk | Are replicas converging safely? |

A system with great p99 latency that reads stale permissions or drops confirmed orders still fails correctness. Conversely, strong consistency with downtime exceeding SLOs fails availability goals.

## 33. Common Mistakes

**“The database supports strong consistency, so every table, region, and index is strong.”** False. Specify operation and scope.

**“An atomic single-document update means the whole collection updates atomically.”** False. Atomicity has strict boundaries.

**“Items sharing a partition key automatically form a transaction.”** No. Explicit transaction features are required.

**“Quorum reads/writes automatically make two keys ACID.”** No. Quorums do not bundle separate mutations into one transaction.

**“Strong reads give a snapshot across all pagination pages.”** No. Pages fetched across time still see changing datasets.

**“Snapshot isolation always prevents write skew.”** No. Multi-record invariants must be checked.

**“Majority writes mean secondary reads always return the latest value.”** Not unless read routing and read concerns match.

**“Session consistency means every user sees new writes immediately.”** No. Guarantees apply per recognized session / causal context.

**“Same `userId` means two devices share a database session.”** Not by default.

**“Read-your-writes works even if you drop the session token.”** Never assume that when SDKs rely on tokens.

**“Eventual consistency means everything syncs in exactly 1 second.”** No, unless a formal bound exists.

**“Multi-region means a write ACKed in A is already durable in B.”** Not by default under asynchronous replication.

**“Last-write-wins protects quotas and uniqueness.”** No. LWW can merge away valid updates or allow dual claims.

**“Source transactions make search indexes update atomically.”** No. Projections have separate freshness pipelines.

**“Enabling strong consistency on the DB makes caches strong too.”** No. Caches need their own invalidation/version protocols.

**“Not finding a record in GSI/search means it was never written.”** No. Index lag may hide it temporarily.

**“A write timeout proves rollback.”** No. The commit may have succeeded while the ACK got lost.

**“Once you read v2, all later reads are at least v2.”** Only if the read path/session guarantees monotonic reads or stronger.

**“Causal consistency and atomic multi-key transactions are the same.”** No. Causal ordering does not bundle multiple mutations into one commit.

**“All NoSQL stores offer only eventual consistency.”** False. Engines offer many modes and APIs with distinct scopes.

## 34. Decision Process From Business Requirements

### Step 1 — Write Down What Must Never Happen

Examples:

- Inventory never negative;
- One email belongs to at most one user;
- Transfers never lose one leg;
- Users who just saved never see old data;
- Revoked permissions never authorize actions;
- Reports read a consistent snapshot.

### Step 2 — Bound the Invariant's Data Scope

- Single key?
- Single partition?
- Multiple items?
- Multiple read models?
- Multiple regions?
- Single session or all sessions?

Without clear boundaries, you cannot select the right guarantee.

### Step 3 — Map the Read/Write Paths

- Leader or replica reads?
- Secondary index or base table?
- Are caches involved?
- Does the API pass session tokens?
- Can clients switch regions?
- Are writes ACKed before global replication?

### Step 4 — Pick Native Database Operations / Transactions

Prefer database-enforced primitives:

- Atomic increments / conditional writes for single keys;
- Transactions for multiple items within supported scope;
- Session tokens / causal reads on eligible paths;
- Cross-region coordination when global invariants demand it;
- Snapshots/exports for fixed point-in-time datasets.

Never simulate strong consistency via unguarded check-then-write outside the DB.

### Step 5 — Define Acceptable Staleness

Some data tolerates lag:

- Analytics dashboards: minutes;
- Search: seconds;
- Own profile in-session: nearly immediate post-write per contract;
- Inventory at reservation time: never rely on stale caches;
- ACLs: may require authoritative checks.

Distinguish clearly between **hard guarantees** and **operational SLOs**.

### Step 6 — Handle Errors and Retries

Plan for:

- Conflicts;
- Timeouts / unknown commits;
- Unavailable replicas;
- Region failovers;
- Unsatisfiable session tokens;
- Projection lag;
- Partial workflow failures.

Pair with idempotency, bounded retries/backoff, and reconciliation.

### Step 7 — Test at the Right Scope

Tests must exercise concurrency and failovers on real production-like paths—not just single requests on one healthy node.

## 35. Practice Exercises

### Exercise 1 — One Key Is Not Two Keys

Inventory and Order are two separate items. Conditional inventory decrement succeeds; creating Order fails.

**Question:** Is per-item atomicity enough to ensure both steps commit together?

**Hint:** No. You need a multi-item transaction in supported scope or a durable reservation workflow.

### Exercise 2 — Per-Session RYW

Client A writes profile v7, then A reads v6 from another replica.

**Question:** Which guarantee is violated if the API promised clients always see their own new writes?

**Hint:** Read-your-writes; proper tokens or routing are needed.

### Exercise 3 — Monotonic Reads

A client reads version 9 in Region A, then reads version 7 in B.

**Question:** Can this be valid under eventual consistency? Is it valid under monotonic reads in the same session?

**Hint:** Possible under eventual consistency; violates MR if no valid reverting write occurred and the session contract remains active.

### Exercise 4 — Two Devices

A phone saves language `"en"` and sees `"en"`. A laptop on the same account still sees `"vi"` for a few seconds.

**Question:** Does this contradict the phone's read-your-writes?

**Hint:** Not necessarily. Two devices do not share one session by default; cross-session/cross-region visibility needs a separate contract.

### Exercise 5 — Quorum Intersection

`RF=3, R=2, W=2`.

**Question:** Why must the two replica sets intersect? Is that enough to conclude all multi-key transactions are serializable?

**Hint:** `R+W>RF` forces intersection in a simple model; it does not imply multi-key serializability.

### Exercise 6 — DynamoDB GSI

An app updates item `status=PAID` successfully, then queries a status GSI and finds nothing.

**Question:** Did the update definitely fail?

**Hint:** No. GSIs update asynchronously, so index queries can lag behind the base table.

### Exercise 7 — Cassandra `LOCAL_QUORUM`

A client writes in DC A with `LOCAL_QUORUM`, then switches to DC B and reads at local consistency.

**Question:** Is B automatically guaranteed to see the new version right away?

**Hint:** No. Examine cross-DC replication, datacenter scope, and the actual read path.

### Exercise 8 — Snapshot Isolation and Write Skew

Two transactions clear the `onCall` flag of two different doctors after each reads a snapshot showing the other on call.

**Question:** Why can this still leave nobody on call?

**Hint:** Both transactions wrote disjoint records; snapshot isolation does not automatically block write skew.

### Exercise 9 — Cosmos Session Tokens

A backend handles POST on Pod 1 and GET on Pod 2, without Pod 2 receiving the prior session token.

**Question:** What is the design flaw?

**Hint:** Logical session state was not propagated across requests; token propagation or strong routing is needed.

### Exercise 10 — Multi-Region Asynchronous Replication

Region A confirms v2 while B still holds v1.

**Question:** Does “write durable in A” equal “reads in B see v2”?

**Hint:** No. Durability in A and visibility in B are distinct scopes.

### Exercise 11 — Conflicting Multi-Region Writes

Regions A and B both accept creating username `an.nguyen` before replicating, and LWW later keeps only one record.

**Question:** Does that satisfy “at most one person receives a successful registration confirmation”?

**Hint:** No. You need authority/coordination to block conflicting confirmations upfront, not just resolve afterward.

### Exercise 12 — Search Refresh

Source commits a document, yet `_search` misses it for 200 ms.

**Question:** Can we conclude the source failed to save the data?

**Hint:** No. Search refresh/replication has a separate visibility path from the source.

### Exercise 13 — Two-Balance Report

A report reads A before and B after a transfer commits, yielding an temporarily skewed total.

**Question:** Is picking strong reads per single key enough?

**Hint:** Not if both reads need one shared snapshot; use transactions, snapshots, or consistent data cuts.

### Exercise 14 — Caches and Permissions

An admin revokes access, the source commits, yet the ACL cache holds the old value.

**Question:** Where should this be handled if immediate revocation is required?

**Hint:** Authority checks, revocation epochs, and cache invalidation/bypass; the user's own session guarantee is insufficient.

### Exercise 15 — Unknown Commits

`PUT v2` times out yet committed on the server. The client unconditionally retries the same side-effecting business action.

**Question:** What is the risk?

**Hint:** Duplicating the business action. Use idempotency and reconciliation rather than assuming timeouts mean rollback.

### Exercise 16 — Pagination Snapshots

Page 1 uses strong consistency, then a new record is inserted, and Page 2 uses an offset.

**Question:** Are both pages guaranteed to come from one fixed snapshot?

**Hint:** No. Strong reads per page do not create a snapshot across separate calls.

### Exercise 17 — Causal Order

B reads post P and writes comment C. Another client sees C without P.

**Question:** Which guarantee should be analyzed?

**Hint:** Causal relation `P→C` and the causal consistency scope of the read/projection path.

### Exercise 18 — Putting Consistency in the Right Places

A system has four needs:

1. Never oversell inventory;
2. UI sees own newly edited profile;
3. Analytics updates every minute;
4. Transferring money between two accounts.

**Hint:** (1) conditional item update; (2) RYW/session; (3) eventual with freshness SLO; (4) transaction/ledger enforcing multi-record invariants.

### Exercise 19 — Measuring Cost

A write requires ACKs from both Region A and Region B across high RTT. The team wants to cut p99 by ACKing only A and replicating to B asynchronously.

**Question:** Which guarantees can this change affect?

**Hint:** Cross-region visibility/durability, failover RPO, latency, and availability; contracts and recovery architecture must update accordingly.

### Exercise 20 — Designing an API

Write a contract for a profile-edit API covering:

- Version/ETag for optimistic concurrency;
- In-session RYW;
- Policy-defined token TTL;
- Read path when the current region lags;
- Conflict responses;
- No promise of instant search-index updates.

**Hint:** Specify request/response shapes, session tokens, guarantee scope, and fallback behavior when watermarks cannot be met.

## 36. Guarantee Scope Review Checklist

- [ ] Documented all critical business invariants.
- [ ] Identified required per-key atomicity.
- [ ] Distinguished logical partitions, items, and physical shards.
- [ ] Avoided assuming same-partition implies multi-item transactions.
- [ ] Specified transaction boundaries and isolation levels.
- [ ] Verified whether snapshot isolation suffices or serializability is required.
- [ ] Configured explicit read/write concerns and read preferences.
- [ ] Defined sessions and token propagation paths.
- [ ] Verified read-your-writes and monotonic reads where UI requires them.
- [ ] Mapped write/ACK regions vs. read-serving regions.
- [ ] Evaluated multi-region conflicts and failovers.
- [ ] Separated read consistency from durability/RPO.
- [ ] Documented explicitly where GSIs/search/caches/read models may lag.
- [ ] Chosen authoritative paths for money, inventory, and permissions.
- [ ] Distinguished true bounded staleness from observed freshness SLOs.
- [ ] Designed timeout, unknown-commit, and idempotency handling.
- [ ] Added tests for concurrency, region hops, partitions/failovers, and read-model lag.
- [ ] Instrumented monitoring for replication lag, conflicts, aborts, and correctness.
- [ ] Ensured APIs never claim strong/session guarantees on unsupported read routes.
- [ ] Verified guarantees against exact deployed product versions and configs.

## 37. Summary

**The scope of a consistency guarantee is part of the guarantee itself.** An atomic update on key `K` does not protect `K1` and `K2` together. Consistent ordering inside a partition does not create cross-partition transactions. A multi-record transaction does not make caches, search, and analytics update instantaneously. A session with read-your-writes does not force other sessions or regions to see new writes immediately.

When designing with NoSQL, separate clearly:

1. **Consistency level:** linearizable, causal, session, eventual, bounded staleness, snapshot/serializable…
2. **Scope:** key/document, partition, transaction, session, region, multi-region, and read models.
3. **Access path:** source GET, secondary index query, cache, transaction, message/CDC.
4. **Failure model:** crashes, replica lag, leader failovers, network partitions, timeouts/unknown commits.

Systems such as DynamoDB, Cassandra, MongoDB, Cosmos DB, Firestore, Redis, and search engines expose different mechanisms. Never choose solely by a “NoSQL” label or a “strong” flag; align **business invariants, data boundaries, consistency configuration, real read paths, and coordination costs**.

**Most important rule:** promise an observable outcome or invariant only when all involved operations fall within a scope the system genuinely guarantees. Whenever an invariant crosses that boundary, use an appropriate transaction/authority or design a workflow with explicit versioning, idempotency, retries, and reconciliation—rather than stretching a local guarantee by assumption.
