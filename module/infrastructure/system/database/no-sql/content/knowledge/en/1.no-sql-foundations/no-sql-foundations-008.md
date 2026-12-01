# Transaction Scope and Consistency Must Be Defined per System

In NoSQL databases, the critical question is not "Does NoSQL support transactions or not?" but **which engine, which operation, over what data scope, and under what configuration provides which guarantees?** MongoDB, DynamoDB, Cassandra, Redis, and Elasticsearch differ in data models, replication mechanisms, and transaction interfaces. Even within the same product, guarantees vary by deployment topology, read/write consistency levels, geographic regions, and API type.

A sound design must start from **business invariants**, then map those invariants onto the actual transaction boundaries and consistency model of each engine. You cannot deduce these guarantees solely from labels like "NoSQL," "document," "key-value," or "distributed."

## 1. Separating Questions That Are Often Conflated

Suppose an e-commerce system needs to place an order for a product. The following four requirements are related, yet not synonymous:

1. **Atomicity:** if the system must both decrement stock and create an order, are both changes committed together or aborted together?
2. **Isolation:** when two customers simultaneously order the last item, do the operations prevent both from seeing stock available and both succeeding?
3. **Read consistency:** after an order is confirmed, will a subsequent read via another replica immediately observe the new state?
4. **Durability:** once the system reports a successful write and a node crashes afterward, does the data survive recovery?

An engine may write atomically on **a single document** without automatically having transactions across **multiple documents**. An engine may provide multi-record transactions, yet a read query hitting a replica can still see stale data if the read consistency setting permits it. An atomically executed command is also not necessarily replicated and flushed to durable storage before the server replies.

| Concept | Question to Answer | Misconception to Avoid |
| --- | --- | --- |
| Atomicity | Which changes succeed together or fail together? | "One atomic command" means "the entire workflow is atomic." |
| Isolation | How are concurrent transactions observed and ordered? | "Having transactions" means "every execution schedule is equivalent to serial execution." |
| Read consistency | Which version, from which replica, and with what ordering guarantee is read? | "Write succeeded" means "every reader sees new data instantly." |
| Durability | What are the write acknowledgment conditions and crash-recovery guarantees? | "Already in RAM" means "cannot be lost after a crash." |
| Business invariant | Which condition must always hold regardless of conflicts or failures? | "The database is ACID" automatically protects every application rule. |

In the **C** of ACID, *consistency* primarily refers to a transaction preserving declared/enforced constraints and invariants. The **C** in the CAP theorem refers to **linearizability**, a specific consistency guarantee for distributed reads and writes. Those two uses of "consistency" are not the same definition.

## 2. Define Transaction Boundaries Before Choosing Techniques

Sketch the data boundary that a single business action must modify:

```text
One attribute inside one record
    └─ Example: changing an account's display name

Multiple attributes inside the same document/item/key
    └─ Example: updating a product's price and price version

Multiple documents/items within the same database/partition
    └─ Example: creating an order and reserving inventory

Multiple partitions/shards or multiple geographic regions
    └─ Example: updating balances across accounts on different shards

Multiple independent databases/services
    └─ Example: order confirmation, payment, inventory, and shipping
```

Every expansion of the boundary can introduce coordination overhead, contention, latency, or new failure modes. Grouping data commonly read/written together into one **aggregate** keeps certain invariants inside a single atomic unit, yet can also cause oversized documents, write hot spots, or scaling limits. Conversely, splitting data into multiple aggregates lets each scale independently, yet forces the application to handle operations spanning multiple units.

For example, a shopping cart holding line items can be stored in one document so cart updates stay consistent in a single operation. However, total inventory for an SKU shared across thousands of carts cannot stay safe merely by having each cart update its own document: **the invariant "never sell past available stock" resides on the shared inventory data**.

Before deciding to use multi-record transactions, answer:

- Which conditions **must hold immediately upon returning success**, and which may converge within a few seconds?
- Do participating records live in the same partition, shard, cluster, Region, or across multiple services?
- Could two concurrent tasks violate an invariant even when each task succeeds on its own?
- When a write fails partway, does the system have true rollback, safe retries, or require compensating actions?
- Who will read immediately after the write: the writer itself, another user, a background job, or a search engine?

## 3. Distinguishing Consistency Guarantees

**Strong consistency** is a broad phrase; in design work, specify exactly how strong it needs to be:

- **Linearizability:** a completed operation is observed as taking effect at a single point between its start and finish. A read starting after a write completes must respect real-time ordering for that object.
- **Serializability:** the outcome of concurrent transactions matches some valid serial execution order. It focuses on correctness across transactions; serializability alone does not necessarily enforce real-time order for non-overlapping transactions. *Strict serializability* combines both requirements.
- **Snapshot isolation:** transactions read a consistent snapshot and typically detect write–write conflicts on the same object, yet **can still suffer write skew** when two transactions read a shared condition and then write to different records.
- **Causal consistency:** causally related operations are observed in order; independent changes may be seen in different orders.
- **Read-your-writes:** within a supported session or mechanism, the writer sees their own write when reading back. This is a session-level guarantee; it does not mean every user reads the new version.
- **Eventual consistency:** if updates stop and the system operates normally long enough, replicas eventually converge. It promises neither a fixed time bound nor automatic read ordering.

### A Surprising Sequence of Events

```text
T0  Client A writes order status: PENDING -> PAID to the write node.
T1  Write node reports success under the active acknowledgment policy.
T2  Client B reads from a replica that has not yet received the update -> still sees PENDING.
T3  Replica receives the update -> subsequent reads can see PAID.
```

The scenario above **can** happen if the system permits reading from a lagging replica; it does not mean the write transaction executed halfway. Preventing it requires choosing the exact read mechanism, routing path, and write acknowledgment condition supported by the engine. Returning to the same session or using an appropriate read concern can alter guarantees; product defaults are no substitute for verification.

### When Transactions Are Still Not Enough: Write Skew

Suppose two doctors A and B are on call, with the rule "at least one doctor must always be on call":

```text
Initially: A.onCall = true, B.onCall = true

Transaction T1: reads A, B -> sees both on call -> sets A = false
Transaction T2: reads A, B -> sees both on call -> sets B = false

If both transactions are allowed to commit under snapshot isolation
and there is no direct write conflict, the result can be:
A.onCall = false, B.onCall = false  // invariant violated
```

Fixes depend on the system: stronger isolation, locking/conditions on **a single coordinating record**, or redesigning the aggregate so the invariant is checked and modified atomically. Merely wrapping two operations in a "transaction" does not prove the invariant is protected.

## 4. Reading Guarantees Accurately per System

The descriptions below list **capabilities and verification points**, not a universal configuration applying to all versions, cluster types, or APIs.

| Engine | Typical Atomic / Transaction Scope | Consistency Details to Verify | Easy-to-Misunderstand Points |
| --- | --- | --- | --- |
| **MongoDB** | Writes on a single document are atomic; supports multi-document transactions, including suitable sharded environments. | `readConcern`, `writeConcern`, sessions, replica set/sharded deployment; snapshot, majority, and linearizable reads are distinct guarantees. | Having multi-document transactions does not mean reads from replicas immediately see new data, nor that isolation is serializable by default. |
| **Amazon DynamoDB** | Single-item writes and conditional writes; provides multi-item transaction APIs within supported limits and scope. | Eventually consistent / strongly consistent reads depend on API and target; GSIs update asynchronously; cross-Region replication depends on global table mode. | Strong reads on the base table do not make GSI queries strongly consistent; single-Region transactions do not automatically become cross-Region transactions. |
| **Apache Cassandra** | Partition-oriented writes; conditional updates via lightweight transactions (LWT); batches have write-atomicity mechanisms but do not replace general isolated transactions. | Per-request consistency level, replication factor, locality, LWT/serial consistency, partition model. | Multi-partition batches are not equivalent to multi-table ACID transactions; `QUORUM` does not automatically guarantee linearizability for all read/write combinations. |
| **Redis** | A single command executes atomically under the server's execution model; `MULTI`/`EXEC` groups commands and `WATCH` supports conflict detection. | Standard replicas sync asynchronously; AOF/RDB settings, failover, and key/hash-slot placement in Redis Cluster. | `MULTI`/`EXEC` does not roll back prior commands if one command fails at runtime; primary atomicity alone does not guarantee durability across failovers. |
| **Elasticsearch/OpenSearch** | Document-level updates with version and conflict control; `bulk` operations can partially succeed. | Index refresh, delay between write and search visibility, replicas, optimistic concurrency (`_seq_no`/`_primary_term` depending on API). | API write success does not mean search queries immediately return the document; `bulk` is not an atomic multi-document transaction. |

### 4.1. MongoDB: Document as Natural Boundary; Conditional Transactions

In MongoDB, modifying a single document is atomic even when updating multiple fields in that document. Therefore, data modeling should consider grouping fields that change together into a moderately sized aggregate. When multiple documents must change together, transactions are available on supported deployments, though resource hold times, write conflicts, and retries must be factored in.

For example, updating inventory **on a single document** can embed the condition directly in the write:

```javascript
const result = await db.collection('inventory').updateOne(
  { _id: sku, available: { $gte: quantity } },
  { $inc: { available: -quantity } }
);

if (result.modifiedCount !== 1) {
  throw new Error('Insufficient stock or SKU does not exist');
}
```

The `available >= quantity` condition and the decrement belong to one atomic update, preventing two threads from reading stale stock and deducting separately. **However**, this snippet only protects stock accuracy: it does not create the order in the same transaction, handle idempotency, or guarantee durability per business policy.

If `inventory` and `orders` must commit together, consider multi-document transactions. Explicitly choose `writeConcern`, `readConcern`, and retry policies. `readConcern: "snapshot"` provides consistent snapshot reads inside a transaction under proper conditions; it is not a promise of serializability. `writeConcern: "majority"` governs acknowledgment that writes replicated to a majority of voting members; it does not configure how clients read from replicas. Retries must be safe if the transaction callback re-executes, and never place external payment API calls inside a retryable callback.

### 4.2. DynamoDB: Distinguish Items, Transactions, Indexes, and Regions

An `UpdateItem` with a condition (`ConditionExpression`) can protect an invariant residing within **a single item**. When an operation must modify multiple items, use `TransactWriteItems` or `TransactGetItems` within the API's supported limits and scope, rather than assuming separate `PutItem` calls commit together.

Strongly consistent reads are not available on every access path: base table and local secondary index reads can request strong consistency, whereas global secondary index (GSI) reads are eventually consistent. If data replicates across Regions via global tables, verify the **specific replication mode** and cross-Region conflict rules; do not extrapolate a single-Region transaction into cross-Region atomicity. Never use a freshly updated GSI query as sole proof for an invariant needing immediate accuracy.

### 4.3. Cassandra: Partitions, Quorums, and LWTs Solve Different Problems

Cassandra is optimized for query-driven models and partition-key data distribution. Consistency levels such as `ONE`, `LOCAL_QUORUM`, and `QUORUM` control how many replicas must respond relative to replication factor and topology. They affect availability/latency and the likelihood or guarantee of reading recent versions, yet cannot replace analyzing operation ordering, timestamps, network faults, and concurrency contention.

For example, two clients both reading `stock = 1` and writing `stock = 0` in a read-modify-write pattern are not protected merely by raising replica acknowledgment counts. When you need "update only if current value is X," consider LWT (`IF`), which uses a consensus protocol with different cost characteristics from regular writes. LWT scope, performance, and serial consistency semantics must be designed around the partition and version in use.

Cassandra `BATCH` groups mutations with its own write guarantees; multi-partition batches can be observed at different times by concurrent queries and **do not provide general RDBMS-style isolation or rollback**. Do not use batches assuming they turn a multi-step workflow into ACID automatically.

### 4.4. Redis: Command Atomicity Does Not Mean Workflow-Wide ACID

On a Redis primary, a command like `INCR` executes atomically under its command execution model, preventing lost updates compared to an application doing `GET` then `SET`. `MULTI`/`EXEC` executes a command queue sequentially on the primary without other commands interleaving; `WATCH` aborts execution if watched keys changed before `EXEC`.

However, if a command errors **during execution** of the queued batch, Redis does not automatically roll back prior succeeded commands. In Redis Cluster, multi-key commands/transactions are constrained by key routing to the same hash slot. Replication to replicas is typically asynchronous; primary acknowledgment or even waiting via `WAIT` is not equivalent to a consensus commit protocol with absolute durability guarantees. Distinguish whether Redis is used as a rebuildable **cache** or as a primary datastore needing strict persistence and recovery policies.

### 4.5. Elasticsearch/OpenSearch: Written Data and Searchable Data Are Two Distinct Moments

Search indexes typically operate in **near real-time**: a successfully written document may not appear in `search` queries until the relevant index refresh runs. Some get-by-ID APIs have different visibility semantics from search; check exact API semantics. `bulk` returns per-item statuses and can partially succeed, so the application must inspect individual item results and retry appropriately.

If orders require strict payment confirmation, a search index should not be the sole enforcer of that invariant. The transactional source of truth emits updates to search; the UI can tolerate search index lag while critical business flows check a datastore with suitable guarantees.

## 5. From Invariants to Design: Order Placement Example

Suppose SKU `P-01` has 1 unit left and two customers order simultaneously. The invariants are:

```text
available >= 0
Each orderId may reserve stock at most once.
If returning "order succeeded", corresponding reservation evidence must exist.
```

An error-prone approach:

```text
Client A: READ available = 1
Client B: READ available = 1
Client A: WRITE available = 0; create Order A
Client B: WRITE available = 0; create Order B

Result: two orders confirmed, yet only one item exists.
```

A sounder design must account for **the full lifecycle**:

1. Use conditional writes / compare-and-set on the inventory record to reserve stock, rather than unconditional read-then-write.
2. Use a unique `orderId` or `reservationId` so retried requests do not reserve stock twice; explicitly define states `PENDING`, `RESERVED`, `CONFIRMED`, and `CANCELLED`.
3. If inventory and orders live in the same engine supporting multi-record transactions, place both changes in one transaction and specify isolation, write conditions, and read/write concerns.
4. If they live in **two different services or databases**, design state machines, reliable events, idempotent consumers, and compensation/restocking on payment failure; one database's transaction does not span both.
5. Verify what each response means: `RESERVED` means stock was reserved; `CONFIRMED` may only be returned after required steps succeed, not merely because a message was queued.

### If Using a Single Database Supporting Multi-Record Transactions

The pseudocode below expresses **business intent**, not universal syntax across all NoSQL engines:

```text
TRANSACTION:
    IF orderId already exists:
        RETURN existing status (do not reserve a second time)

    UPDATE inventory
      SET available = available - quantity
      WHERE sku = :sku AND available >= :quantity
    ASSERT updated row count = 1

    INSERT order(orderId, sku, quantity, status = RESERVED)
COMMIT
```

This is only safe if the engine truly guarantees atomic commit across both changes, evaluates the update condition atomically, enforces `orderId` uniqueness, and handles retries properly. If the transaction aborts due to write conflict, the application may perform bounded retries; never invoke an external payment gateway inside a retryable block without proper idempotency mechanisms.

### If Boundaries Cross a Single Database

```mermaid
flowchart LR
    A[Order placement request] --> B[Order: PENDING]
    B --> C[Outbox: ReservationRequested]
    C --> D[Worker publishes event]
    D --> E{Inventory reserved?}
    E -->|Yes| F[ReservationSucceeded]
    E -->|No| G[ReservationRejected]
    F --> H[Order: RESERVED]
    G --> I[Order: CANCELLED]
```

The **transactional outbox** pattern writes the business change and the outgoing message in the same local transaction where supported. A worker forwards outbox entries to a broker and may retry on failure; consumers must be idempotent. This flow yields **system-level eventual consistency**, without claiming every service updates instantaneously together. If a later step fails, the saga executes a compensating action (such as releasing reserved stock); compensating actions must also be retryable and monitored.

Do not confuse **exactly-once business effect** with "the broker never delivers duplicates": in distributed systems, redelivery is expected and must be designed for. Idempotency keys, unique constraints, processing states, and reconciliation are practical tools to prevent duplicate side effects.

## 6. What Does CAP Explain, and What Does It Not Explain?

CAP frames a trade-off **during a network partition** between consistency in the sense of linearizability and availability in the sense that every request to a non-failing node receives a non-error response in finite time. A design may prioritize preserving update order by rejecting or waiting on some requests when communication breaks; or keep accepting requests on multiple sides and resolve conflicts once the network heals.

CAP does **not** say "NoSQL = AP, SQL = CP," nor does it directly determine whether a database has ACID transactions. During normal network operation, latency and coordination overhead remain significant; replica configuration, leader election, write acknowledgment levels, and read routing dictate actual behavior. Notably, a single database may allow different choices **per request**.

Example distinguishing requirements:

| Scenario | Acceptable Trade-Off | Must Prioritize |
| --- | --- | --- |
| Article view counts | Delayed updates, brief approximate counts | High write throughput, eventual convergence |
| Product search catalog | Brief index lag; show "updating" if needed | Fast search, reliable indexing pipeline |
| Ordering the last SKU unit | Never confirm two orders holding the same unit | Conditional writes, concurrency control, transactions/compensation |
| Wallet-to-wallet transfer | Never lose or double money; auditable history | Balance invariants, commit/ledger, idempotency, and recovery |
| Recently edited user profile | The editor should see new values on reload | Read-your-writes / session semantics or strong read paths |

Choices in the table are **suggested design requirements**, not latency promises for any product.

## 7. Configuration and Topology Are Part of the Consistency Contract

The same product name under different deployments can behave differently:

- **Single node vs. replica set/cluster:** writes acknowledged on primary differ from writes acknowledged by sufficient replicas; failovers can change read/write routing.
- **Single partition vs. multiple partitions/shards:** transactions may require distributed coordination or only be supported on a specific key scope.
- **Single Region vs. multi-Region:** cross-Region replication introduces distinct latency and conflict policies; "multi-region" does not automatically mean a single global transaction.
- **Reading from primary, follower, or index:** reading the same object through different paths can exhibit different data freshness.
- **Driver and request defaults:** API choice, read preference, read concern, consistency level, retry policy, and timeouts all influence outcomes.
- **When a client times out:** a timeout does not prove the write failed; the operation may have committed while the response was lost. Retries must use idempotency identifiers or verify exact state.

Likewise, `acknowledged`, `replicated`, `durable`, `visible to search`, and `visible to all readers` are **distinct milestones**. When designing an API, pick which milestone suffices to return `200/201` or an async processing status; do not lump them all into "save OK."

## 8. How to Document the Data Contract per System

Every storage component should have a concise, verifiable specification. You can use this template in design documents:

```yaml
storage: "<engine name and version/deployment type>"
purpose: "<source of truth, cache, search index, event store...>"
businessInvariant: "<what must always hold true>"
atomicBoundary: "<item/document/partition/multi-document/...>"
transactionApi: "<specific API or none>"
isolation: "<isolation level and limitations>"
writeAcknowledgement: "<condition to report success>"
readGuarantee: "<read level, replica source, session guarantees>"
replicationTopology: "<nodes, shards, Region, replication mode>"
durabilityAndRecovery: "<persistence, failover, backup/restore>"
conflictHandling: "<conditional write, LWT, optimistic lock, retry>"
crossSystemWorkflow: "<transaction, saga/outbox, reconciliation>"
failureCases: "<timeout, partition, leader failover, duplicate event>"
```

Example of **two different contracts within the same product**:

| Characteristic | MongoDB: Profile Update | MongoDB: Create Order & Reserve Stock |
| --- | --- | --- |
| Invariant | Fields of one profile change together | No reserved order without corresponding stock deduction |
| Boundary | Single document | At least two documents/collections |
| Mechanism | Atomic document update | Multi-document transaction and conditional update |
| Concurrency | Version filter if preventing overwrites | Conditional decrement, unique orderId, write-conflict/retry handling |
| Read after write | Choose session/read preference to match UX | Order-status read path must match acknowledgment guarantees |
| Trade-offs | Simple operation, minimal coordination | Transaction overhead, conflict potential, complex error handling |

Never merely write in architecture docs that "we use MongoDB so we have transactions" while omitting **guarantees for specific operations**.

## 9. Failure Scenarios to Test Before Locking Down a Design

Without documentation or empirical tests, a "paper" design easily misses distributed failures. These scenarios help verify whether chosen guarantees truly hold:

1. **Two concurrent commands on the same condition:** send simultaneous requests buying the last unit; zero overselling allowed.
2. **Timeout right after sending a write:** retry with the same `orderId`; no extra reservation or double payment.
3. **Failure between two steps:** for transaction solutions, verify rollback; for sagas, verify intermediate states and compensation.
4. **Immediate read after write across paths:** compare primary, replica, GSI, or search depending on the engine; record actual guarantees.
5. **Replica failure or leader failover:** assess whether acknowledged writes can be lost, read stale, or require recovery.
6. **Late, duplicate, or out-of-order events:** consumers must be idempotent with valid versioning/ordering rules.
7. **Cross-Region disconnect or network partition:** which requests are answered, which wait/fail, and how conflicts are resolved.
8. **Restore from backup / log replay:** verify whether business data and outbox/consumer states re-establish a consistent state.

These are scenarios **to verify during design and system testing**, not assertions that any product always produces one specific outcome.

## 10. Practical Decision-Making Process

```mermaid
flowchart TD
    A[Write business invariant] --> B{Must be true immediately on confirmation?}
    B -->|No| C[Accept convergence; set staleness limits and reconciliation]
    B -->|Yes| D[Identify records that must change together]
    D --> E{Fits in one atomic unit?}
    E -->|Yes| F[Design aggregate and conditional write]
    E -->|No| G{Does the same system have suitable transactions?}
    G -->|Yes| H[Choose transaction, isolation, retries, and read/write guarantees]
    G -->|No| I[Design saga/outbox, intermediate states, and compensation]
    C --> J[Test concurrency, timeouts, replica lag, and failover]
    F --> J
    H --> J
    I --> J
    J --> K[Document the contract per engine and API]
```

Application sequence:

1. **State the invariant as a falsifiable claim:** "never oversell stock," "each payment request recorded once," "never lose confirmed transactions."
2. **Find the smallest boundary** containing all data deciding that invariant; consider single atomic units before expanding to transactions.
3. **Inspect documentation for the exact version, API, and topology** deployed: transaction scope, isolation, read/write concerns, conflict resolution, and durability.
4. **Design failure paths alongside happy paths:** ambiguous timeouts, retries, duplicate writes, concurrency, network loss, failover, and out-of-order events.
5. **Choose a success confirmation** clients can trust: immediate completion under strong guarantees, or returning a processing status with lookup/reconciliation support.
6. **Document the contract and validate with targeted tests**, then monitor drift (replica lag, stuck orders, expired sagas, inventory mismatches).

## Conclusion

**NoSQL does not have a single shared transaction or consistency level.** Atomicity may apply only to a document, item, or partition; multi-record transactions may exist yet remain bounded by deployment and isolation; replicas, indexes, and Regions can provide differing visibility guarantees. A datastore is only "strong enough" for a requirement when **business invariants, atomic boundaries, concurrency mechanisms, read paths, write acknowledgment rules, and failure handling** align together.

Rule of thumb: **do not ask "Is NoSQL consistent?"; ask "What does this specific engine guarantee for this specific operation, over what scope, and under which configurations and failure modes?"**
