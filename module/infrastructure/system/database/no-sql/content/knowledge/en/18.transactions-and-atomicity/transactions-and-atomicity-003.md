# Multi-Record Transactions and Configuration/Deployment Limits by System

In NoSQL design, the question “does the database support transactions?” is rarely enough to choose an implementation. What you must ask is: **exactly which records does a transaction protect, within which partition/cluster/region scope, with what isolation and durability levels, and under what limits on duration, size, operation count, or performance?**

A document database may guarantee atomic operations on a single document while also offering multi-document transactions. A key–value service may support multi-item transactions yet forbid transactions spanning multiple regions. A wide-column store may offer strong conditional writes within a partition while multi-partition write batches lack semantics equivalent to a SQL transaction. A graph database or another distributed key–value store will have still different guarantees.

The difference does not lie in the “NoSQL” label, but in **write protocols, partitioning models, commit scopes, isolation, deployment configuration, and failure behavior**.

For example, when placing an order, an application might need to update:

~~~text
Order O-100:
    status = CONFIRMED

Inventory SKU-A:
    available = available - 2

Outbox:
    append OrderConfirmed event
~~~

If you only update the Order without deducting Inventory, the system can accept orders beyond stock. If Order and Inventory commit while the Outbox write is missed, downstream consumers never receive the event. Yet trying to stuff an external payment gateway call inside the database transaction can make the transaction long-lived or fail to provide true atomicity.

This lesson helps determine **when to use multi-record transactions, when to change the data model, and when to use sagas/outboxes**, along with how to verify system limits and handle distributed failures.

> **Scope and note:** The products, APIs, and features below are presented conceptually. Quantitative limits, transaction behavior, editions, SDKs, replication modes, and configurations can vary by version or service tier. Never treat a single figure or general statement here as a substitute for the official documentation of the product/cluster you are deploying.

## 1. What Is a Multi-Record Transaction?

A **multi-record transaction** is a unit of work potentially comprising multiple read/write operations in which the management system provides defined guarantees on **committing or rolling back the group together** and how the group interacts with concurrent transactions.

The records may reside in the same collection, different collections, the same partition, or multiple partitions. Not every NoSQL system supports all of those scopes.

Example of a money-transfer transaction between two accounts:

~~~text
Account A: 200
Account B: 100

Transaction T:
    deduct 50 from A
    add 50 to B

Desired state after commit:
    A = 150
    B = 150

If T does not commit:
    A = 200
    B = 100
~~~

If only updating A succeeds and the process crashes before crediting B, the intermediate result violates business rules.

### 1.1. Transactions Differ from Batches

A **batch** may simply be a way to send multiple commands in one request to reduce network round trips. It does not automatically guarantee:

- All commands commit or roll back together.
- Readers never observe intermediate state.
- Commands are isolated from other writers.
- Conditions spanning multiple records are protected atomically.

Some systems provide true **transactional batches**, while others provide **logged batches** aimed at ensuring a degree of atomicity or completion upon failure without offering SQL-style isolation. Always read the exact contract.

### 1.2. Atomic Item vs. Atomic Transaction

If one document holds an Order's line items and total amount, an atomic **single-document** update may suffice to keep the `total` matching `items` invariant. Once `Order` and `Inventory` are split into two separate documents, committing them together requires a transaction supporting both or a different business protocol.

### 1.3. A Transaction Is Not Synonymous with an HTTP Request

A single HTTP request can call three databases and a payment gateway. It is still **not an end-to-end atomic transaction** unless those systems participate in a reliable commit protocol together.

~~~mermaid
flowchart TD
    API["Checkout HTTP request"] --> O["Order storage"]
    API --> I["Inventory storage"]
    API --> P["Payment gateway"]
    O -. "No automatic shared atomicity" .- I
    I -. "No automatic shared atomicity" .- P
~~~

What you must identify is **which system coordinates the transaction** and **what it can roll back**.

## 2. ACID Must Be Read Together with Its Scope

The four letters **ACID** are a useful vocabulary, provided each property is tied to **a specific scope, isolation level, and durability configuration**.

| Property | Core Meaning | What to Verify in NoSQL |
|---|---|---|
| **Atomicity** | Group of changes commits wholly or not at all | Single document, multiple items in one partition, or cross-partition? |
| **Consistency** | Valid transaction preserves represented and enforced invariants | Which constraints does the DB enforce, and which does the app enforce? |
| **Isolation** | How concurrent transactions observe/affect one another | Snapshot isolation, serializable, or another mechanism? |
| **Durability** | After ACK/commit, results persist under the promised fault model | Local journal/fsync, majority/quorum, region failure? |

### 2.1. ACID Consistency vs. Replica Read Consistency

The “C” in ACID refers to preserving data rules at transaction boundaries. “Strong/eventual consistency” in distributed systems usually refers to **which version replicas and readers observe**.

A database may offer multi-document transactions while allowing reads from a lagging replica. Conversely, a key–value service may offer strong single-item reads without arbitrary multi-item transactions. These two dimensions must be evaluated separately.

### 2.2. Atomicity Does Not Prove Isolation

Suppose each document updates atomically:

~~~text
T1: update Account A
T2: update Account B
~~~

Without a shared transaction, a reader can observe A updated while B is unchanged. Even with batch atomicity, verify whether readers can see intermediate states or whether concurrent transactions introduce anomalies.

### 2.3. Durability Does Not Come Automatically from a Commit Call

A system may commit and ACK after writing to a local buffer, after a journal sync, or once a replica quorum confirms. Survival under node power loss or permanent leader loss differs accordingly. A transaction that is atomic yet configured with weak write concern may still fail business RPO requirements.

## 3. Isolation: Not All Transactions Are Equally Strong

Anomalies to understand:

| Anomaly | Example | Consequence |
|---|---|---|
| **Dirty read** | Reading uncommitted changes and the other transaction rolls back | Acting on invalid data |
| **Non-repeatable read** | Two reads of the same item return different results in one transaction | Unstable read logic |
| **Phantom** | Re-querying a record set returns added/removed results | Set-based rules can break |
| **Lost update** | Two writers write from the same stale state | Applied change is overwritten |
| **Write skew** | Two transactions edit separate records after reading a shared condition | Cross-record invariant violation |
| **Serialization failure** | DB detects transactions cannot run concurrently under required model | Application must retry/resolve |

### 3.1. Snapshot Isolation May Be Insufficient for Some Invariants

For example, two doctors A and B and the rule “at least one doctor is on call”:

~~~text
Initially:
    A.onCall = true
    B.onCall = true

T1 reads A=true, B=true; updates A=false.
T2 reads A=true, B=true; updates B=false.

If the two transactions write different records
and the engine allows both to commit:
    A=false, B=false
~~~

This is **write skew**. Some forms of snapshot isolation do not prevent this scenario. You need serializable transactions, suitable predicate/constraint mechanisms, or a data model change forcing both commands to contend on one authoritative record.

### 3.2. Serializable Does Not Mean Never Retrying

At high isolation levels, the engine can **reject/abort a transaction** upon detecting conflicts to preserve outcomes equivalent to a serial order. The application must handle retries properly rather than treating transaction aborts as data corruption.

### 3.3. Test Isolation Using Invariants, Not Just Isolation Level Names

If the business requires no overselling, non-negative balances, or unique usernames, simulate **multiple competing writers and re-read final state**. The label “transaction” does not replace invariant tests.

## 4. Transaction Scope: Record, Partition, Cluster, Region

A classification diagram:

~~~mermaid
flowchart TD
    ITEM["One item / one document"] --> PART["Multiple items in one logical partition"]
    PART --> NODE["Multiple partitions / shards in a cluster"]
    NODE --> REGION["Multiple regions"]
    REGION --> SERVICE["Multiple databases or external services"]
~~~

Moving from top to bottom, coordination generally becomes harder. A system supporting a higher level **does not by default support the levels below it**.

### 4.1. Single Document

Most document and key–value engines offer atomic writes at a single storage unit. This scope typically delivers low latency, minimal coordination, and fits small aggregates well.

### 4.2. Same Logical Partition

Some systems, particularly partitioned document services, support multi-item transactions when items share **the same partition key**. This can suffice when an aggregate or constrained group fits in one partition.

However, do not cram all of a tenant's data into a single partition merely for transactions, as large tenants can create **hot partitions, size limits, and write contention**.

### 4.3. Cross-Partition / Cross-Shard

Transactions require coordinating multiple components. Some DBs support this, typically with extra round trips, coordinator state, locks/conflicts, or commit/log protocols; limits on item count and duration may be stricter than single-item operations.

### 4.4. Cross-Region

A transaction in Region A does not automatically guarantee the same atomicity/serializability with writers in Region B. Multi-writer topologies may reconcile conflicts via last-write-wins or application resolvers, breaking invariants if both regions independently update the authoritative source.

### 4.5. Cross-Service and Third-Party

HTTP calls to a payment gateway, email sending, or object storage uploads **do not automatically join a NoSQL database transaction**. Unless external systems participate in a reliable commit protocol with the right scope, you must use durable workflows, idempotency, sagas, outboxes, and reconciliation.

## 5. Comparison Matrix of NoSQL Transaction Approaches

| System / Technology Family | Notable Scope | Typical Mechanism | What to Verify Before Deployment |
|---|---|---|---|
| **MongoDB** | Multi-document transactions, potentially spanning collections/shards in supported deployments | Session transactions | Topology, read/write concern, isolation, retries, size/time limits |
| **DynamoDB** | Multi-item transactions via transaction APIs within supported account/region scope | `TransactWriteItems`, `TransactGetItems`, conditions | Item/action limits, capacity, hot keys, retries, global tables |
| **Cloud Firestore** | Multi-document transactions within service limits | Read–modify–write inside transaction callback | Callback retries, duration/size, contention, read-before-write |
| **Azure Cosmos DB for NoSQL** | Multi-item transactions within **one logical partition key** | Transactional batch, stored procedures | Partition key, batch size/time, ETag, multi-region |
| **Couchbase** | Multi-document transactions via SDK / supported cluster | Distributed ACID transactions | SDK, deployment, staged mutations, cleanup, durability |
| **Cassandra / ScyllaDB** | Conditional transactions / LWT within supported scope; batches are not arbitrary SQL transactions | `IF`/LWT, batches | Partition scope, isolation, Paxos/LWT cost, cross-partition invariants |
| **Redis** | Atomic commands/scripts, `MULTI/EXEC`, and `WATCH` within appropriate instance/cluster scope | `WATCH`, `MULTI/EXEC`, Lua | No full rollback on command runtime error, durability, cluster key slots |
| **FoundationDB and transactional KV stores** | Multi-key/range transactions under their own models | MVCC and optimistic conflict detection | Duration, size, conflict scope, cluster availability |

This table compares **design approaches**, not exact limit commitments. For any specific product, **version, edition/plan, deployment mode, region, and SDK** are part of the answer.

## 6. MongoDB: Multi-Document Transactions

MongoDB supports multi-document transactions in supported topologies, using a **session** to group operations. This is useful when records must commit together and cannot reasonably fit inside a single document.

An operation consists of:

~~~text
BEGIN transaction in session S
  update Inventory SKU-A (only if sufficient stock)
  insert Order O-100
  insert OutboxEvent E-100
COMMIT transaction S
~~~

### 6.1. Illustrative Java Example

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

public final class MongoCheckout {
    private final MongoClient mongoClient;
    private final MongoCollection<Document> inventory;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    public MongoCheckout(MongoClient client) {
        this.mongoClient = client;
        MongoDatabase db = client.getDatabase("commerce");
        this.inventory = db.getCollection("inventory");
        this.orders = db.getCollection("orders");
        this.outbox = db.getCollection("outbox");
    }

    public void checkout(String orderId, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        try (ClientSession session = mongoClient.startSession()) {
            session.withTransaction(() -> {
                UpdateResult reserved = inventory.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", sku),
                        Filters.gte("available", quantity)
                    ),
                    Updates.inc("available", -quantity)
                );

                if (reserved.getMatchedCount() != 1) {
                    throw new IllegalStateException("Insufficient stock");
                }

                orders.insertOne(
                    session,
                    new Document("_id", orderId)
                        .append("sku", sku)
                        .append("quantity", quantity)
                        .append("status", "CONFIRMED")
                );
                outbox.insertOne(
                    session,
                    new Document("_id", "order-confirmed:" + orderId)
                        .append("type", "OrderConfirmed")
                        .append("orderId", orderId)
                );
                return null;
            });
        }
    }
}
~~~

This snippet illustrates commands **sharing the same `ClientSession`**. It is not yet a production checkout flow: you still need tenant scoping, monetary amounts, idempotency, unique indexes, authorization, retry definitions, write concern/durability, validation, and gateway reconciliation. In some cases the driver may re-run the transaction callback after transient errors; therefore **never place payment capture or email-sending calls inside the callback**.

### 6.2. Configuration and Topology Checks

- Are transactions supported in the current deployment (replica set / sharded cluster)?
- Are collections, indexes, and shard keys compatible with the write path?
- What are the transaction's read concern, write concern, read preference, and isolation level?
- Does the ACK level meet the required node-fault tolerance?
- What limits apply to transaction lifetime, lock contention, oplog, or journal?
- How does the driver surface transient transaction errors and unknown commit results?

Do not assume a simple MongoDB standalone node has the same features and guarantees as a replica set or sharded deployment.

### 6.3. Transactions Can Abort Under Contention

Multiple writers concurrently modifying `Inventory SKU-A` can trigger conflicts. An aborted transaction does not mean data was corrupted; the application needs a valid retry strategy with bounded attempts. For heavy hotspots, coupling `Order` and `Inventory` in one transaction can drive latency sharply upward.

### 6.4. Never Ignore Unknown Commit Outcomes

A network timeout right at commit can leave the client unsure whether the transaction committed. Use stable `orderId`/`commandId` values, unique constraints, and outcome lookup before replaying an intent—never charge payment twice.

## 7. DynamoDB: Multi-Item Transactions with Dedicated APIs

Amazon DynamoDB provides transactional operations such as **TransactWriteItems** and **TransactGetItems**, allowing multiple actions to be grouped within supported API limits.

A write transaction might include:

~~~text
TransactWriteItems:
  Update Inventory(SKU-A)
    condition available >= 2
    set available = available - 2

  Put Order(O-100)
    condition order does not exist

  Put OutboxEvent(E-100)
    condition event does not exist
~~~

If the transaction fails a condition and does not commit, no partial subset of actions should be treated as succeeded. Still, distinguish **business-driven transaction cancellations** from **timeouts with unknown outcomes** on the client side.

### 7.1. Actions Have Scopes and Limits

Within the specific API, actions include `Put`, `Update`, `Delete`, and `ConditionCheck`. Verify:

- Limits on action count, total request size, and individual item size.
- Rules on whether multiple actions can target the same item within one transaction.
- Capacity/throughput consumption and cost of transactions versus standard writes.
- How conflicts and cancellation reasons are reported.
- Whether conditions are supported on every selected item type.
- Which operations cannot participate in the same transaction.

Never “split an oversized transaction into two `TransactWriteItems` requests” and assume atomicity still holds across both.

### 7.2. Idempotency of Transaction Requests

Some transactional write APIs offer a **client request token** with specific idempotency rules. When using it, follow the validity window, scope, and matching-payload rules in the product documentation; never assume the token protects arbitrary infinite retries.

For long-lived business workflows, you should still persist a unique **business `commandId`** or `orderId` in the data itself to reconcile across retries, client versions, and other workflows.

### 7.3. Not a Global Multi-Region Transaction

A transaction in one Region does not automatically ensure related writes to global tables in other Regions coordinate as a cross-Region serializable transaction. With multi-Region writers, inspect replication/conflict-resolution modes and decide where the invariant is owned.

### 7.4. Derived Data and GSIs

Indexes or streams may update via separate mechanisms. Never assume readers on every index/replica immediately observe the exact transaction snapshot at the moment of commit. When an application needs to check the latest committed state, use a read path and consistency mode guaranteed by the API.

## 8. Cloud Firestore: Transaction Callbacks Can Re-Execute

Cloud Firestore supports multi-document read–write transactions within service limits. The common pattern reads the needed documents inside the transaction, validates, and then writes.

Conceptual JavaScript SDK example:

~~~javascript
await runTransaction(db, async (tx) => {
  const stockSnap = await tx.get(stockRef);

  if (!stockSnap.exists()) {
    throw new Error("Stock record missing");
  }

  const available = stockSnap.data().available;
  if (available < 2) {
    throw new Error("Insufficient stock");
  }

  tx.update(stockRef, { available: available - 2 });
  tx.set(orderRef, {
    orderId: "O-100",
    sku: "SKU-A",
    quantity: 2,
    status: "CONFIRMED"
  });
});
~~~

This example highlights transaction mechanics; production also requires unique IDs/idempotency, validation, authorization, outbox, and SDK configuration.

### 8.1. Transaction Callbacks Can Run Multiple Times

When state is modified by another writer, the SDK can retry the transaction according to its policy. Therefore, callbacks must avoid non-rollbackable side effects such as:

~~~text
Calling a payment gateway.
Sending an email.
Writing business logs to another system without idempotency.
Uploading a large file.
~~~

Perform only pure computation and transactional DB operations inside the callback, or use an outbox/post-commit workflow.

### 8.2. Read–Write Ordering

In Firestore transactions, follow the read-before-write rules required by your API and SDK. Do not assume calling `tx.get` after `tx.update` returns the uncommitted updated state; understand the transaction semantics.

### 8.3. Limits and Contention

Verify limits on execution duration, operation counts/sizes, index update accounting, contention on hot documents, and offline behavior. For client-executed transactions, also verify security rules and whether untrusted clients are allowed to write all business fields.

### 8.4. Transactions Differ from Batched Writes

Batched writes across multiple documents provide an atomic write group, but **are not the same** as a transaction callback that reads, checks conditions against a snapshot, and retries. Choose the right API for the job.

## 9. Azure Cosmos DB for NoSQL: Logical Partition Boundaries

In Cosmos DB for NoSQL, a key transaction scope is **items sharing the same logical partition key**. Transactional batch and stored procedures are two mechanisms to evaluate within supported limits.

Example:

~~~text
Partition key = (tenantId, orderId) per deployment model

Within the same logical partition:
    Item Order: O-100
    Item OrderLine: O-100/I-1
    Item OrderLine: O-100/I-2

Transactional batch:
    update Order
    insert OrderLine I-2
    update Order total/version
~~~

This diagram illustrates the item model; the actual partition key must match your configured path/hierarchical partition key. When items belong to **different logical partitions**, you cannot simply group them into one Cosmos DB transactional batch.

### 9.1. Partition Key Is a Correctness Decision

If `Inventory SKU-A` is in one partition and `Order O-100` is in another, you cannot call a transactional batch and expect a cross-partition transaction. Options include:

- Placing data that must change atomically into the same logical partition if business semantics and load allow.
- Separating aggregates, using conditional writes in each place, and coordinating with a saga.
- Moving the requirement to a system offering cross-scope transactions as needed.

Never pick a partition key solely to get transactions while ignoring growth or hot partitions.

### 9.2. ETags and Conditional Updates

Cosmos DB supports revisions/ETags on supported operations. When protecting a single item, use `If-Match`/conditions per the specific API rather than separating application-level version checks from the write command.

### 9.3. Stored Procedures and Batches Do Not Replace Sagas

Stored procedures run within supported partition boundaries. They do not automatically join transactions with payment gateways or object storage. When a workflow exceeds that boundary, durable state and compensation are still required.

### 9.4. Multi-Region and Consistency

Multi-region writes or consistency levels change how clients observe state and how conflicts are resolved. Local transactions within a logical partition do not suffice to infer a strong global invariant across multiple regions.

## 10. Couchbase: Multi-Document Transactions via SDK

Couchbase provides multi-document transaction mechanisms via SDKs in supported topologies, with specific implementation details around staging, commit, cleanup, and durability.

Conceptual model:

~~~text
runTransaction(ctx):
    stock = ctx.get(Inventory/SKU-A)
    require stock.available >= 2
    ctx.replace(stock, available - 2)
    ctx.insert(Order/O-100, orderPayload)
commit
~~~

Some SDKs accept a callback/lambda and may retry attempts on transient errors or conflicts. Never call external APIs with side effects directly inside a retryable callback.

### 10.1. Deployment Boundaries

Verify:

- Which SDK, server version, and topology support transactions?
- Which collections, buckets, and scopes may participate?
- Where do transaction metadata, staging, and cleanup run?
- How must durability levels be configured?
- During node failover or commit timeouts, how does the application determine the outcome?
- What visibility and index semantics apply to queries inside transactions?

Do not copy transaction code verbatim from MongoDB or DynamoDB to Couchbase; coordination mechanics differ.

### 10.2. Large Transactions and Hot Keys

Long transactions touching many documents increase conflicts, retries, and network cost. If many orders concurrently deduct `Inventory SKU-A`, that inventory item remains a contention point even though the transaction API allows modifying multiple documents.

## 11. Cassandra and ScyllaDB: Batches Are Not Arbitrary Transactions

In the Cassandra/ScyllaDB family, distinguish:

- Standard writes to a row/partition with appropriate consistency/durability levels.
- Conditional writes using **`IF`** and lightweight transactions (LWT) within product-supported scope.
- **Batches** for grouping mutations, with logged/unlogged batch types and distinct semantics.

### 11.1. Conditional Writes / LWT

CQL example:

~~~sql
UPDATE inventory
SET available = 3,
    version = 8
WHERE warehouse_id = 'W-1'
  AND sku = 'SKU-A'
IF version = 7;
~~~

The `IF` clause succeeds only if `version` satisfies the condition within the supported scope. In systems like Cassandra, LWT/Paxos incurs different costs and scope constraints than regular writes.

### 11.2. Logged Batches Are Not SQL Transactions

A logged batch can support guarantees that mutations are eventually applied per the protocol, but **never treat it as an arbitrary serializable transaction across multiple partitions**. Concurrent readers and writers can have different semantics from ACID transactions; cross-record constraints can still break without additional mechanisms.

For example, do not rely on a normal batch to confidently implement “debit account A, credit account B, nobody ever sees an intermediate state, and all concurrent writes are serializable.”

### 11.3. Conditional Batches Have Constraints

Conditional batches carry specific partition and statement limits. Verify your version's documentation before building a multi-row aggregate around them; do not infer from the existence of `IF` that arbitrary multi-partition ACID transactions are supported.

### 11.4. Remodel Data or Use a Saga

If a tight invariant belongs to one aggregate that maps to a single partition/row and can be conditionally guarded, that may fit well. If the operation spans multiple partitions, evaluate transactions in another store, a single-writer/quota pattern, or a saga/ledger with reconciliation.

## 12. Redis: Transactions and Atomic Scripts Have Specific Limits

Redis offers **MULTI/EXEC**, **WATCH**, and scripts/Functions for atomic operations within an appropriate instance/cluster scope.

### 12.1. MULTI/EXEC

~~~text
MULTI
DECRBY inventory:SKU-A 2
HSET order:O-100 status CONFIRMED
EXEC
~~~

Commands execute under Redis's transaction semantics without other clients' commands interleaving within the supported scope. However, **Redis `MULTI/EXEC` does not provide SQL-database-style rollback in all cases**: if one command encounters a runtime error, other commands may still execute. Never treat this as an RDBMS transaction that rolls back all side effects.

### 12.2. WATCH to Guard Conditions

~~~text
WATCH inventory:SKU-A
available = GET inventory:SKU-A

if available < 2:
    UNWATCH
    return INSUFFICIENT

MULTI
DECRBY inventory:SKU-A 2
EXEC
~~~

If the key changes before `EXEC`, the transaction can abort. The client must handle conflicts and retry with bounded attempts. This is optimistic concurrency control (OCC), not an application check that can be separated arbitrarily from commit.

### 12.3. Lua / Scripts

A script can check and deduct stock in a single atomic operation under Redis semantics. You still need an idempotency `commandId` so retries after timeouts do not deduct twice.

### 12.4. Cluster and Durability

In Redis Cluster, multi-key operations have hash-slot constraints; verify whether commands run on keys sharing the same slot via the actual API. AOF/RDB persistence, replication, and failover carry different guarantees from logical transactions. Never assume “`EXEC` succeeded” means every byte is durable on a quorum under any fault model.

## 13. Not Every NoSQL Store Lacks Cross-Key Transactions

Some transactional key–value stores, such as FoundationDB, are engineered around multi-key transactions with optimistic conflict detection and their own operational limits. This is a counterexample to the claim that “NoSQL always has only single-record atomicity.”

Even when a system supports multi-key transactions, you must still evaluate:

- Maximum duration, byte size, and read/write sets.
- Data partitioning and key/range contention.
- Behavior on transaction conflicts or timeouts.
- Durability, replication, and fault tolerance.
- Transaction scope relative to external services.

**Having transactions does not mean a transaction should encompass every business step.**

## 14. Preferred Design Direction: Design Aggregates Before Transactions

One way to reduce the need for cross-record transactions is to **place data that genuinely must change atomically inside a reasonably sized aggregate**.

Example:

~~~text
Order Aggregate
├── Order status/version
├── OrderItem I-1
├── OrderItem I-2
└── Total
~~~

If the number of line items is bounded and always updated via the Order root, one Order document can enforce:

~~~text
total == sum(item.quantity * capturedUnitPrice) - discounts
~~~

in a single atomic update. If `OrderItem` records were split into separate documents, a multi-item transaction might be needed to uphold the same invariant.

### 14.1. Do Not Embed Everything Just for Atomicity

Do not embed all Orders of a Customer, all Comments of a Post, or all Reservations of a SKU into one unbounded document. Risks include:

- Document/item size limits.
- Hot keys and high contention.
- Write amplification when modifying a small part.
- Divergent retention lifecycles.
- Difficult pagination and indexing.

### 14.2. Data Relationships Alone Do Not Define Transaction Boundaries

`Product` and `Order` are related, yet catalogs have independent lifecycles; finalized prices should be saved as a **snapshot** in the Order. `Customer` and `Orders` are related, yet each order can be its own aggregate. The **never oversell stock** invariant must be enforced at the authoritative Inventory source, not by trusting a copy of stock inside Order.

### 14.3. Practical Principle

Keep aggregates **small enough to avoid contention and unbounded growth**, yet **large enough so invariants that must commit together are not split into error-prone workflows**.

## 15. Selection Matrix by Requirement

| Requirement | Candidate Mechanism | Rationale / Conditions |
|---|---|---|
| Update total alongside small, bounded items | Atomic document update | Single aggregate in one document |
| Deduct stock if sufficient | Conditional update / CAS on Inventory item | Local invariant per SKU/warehouse |
| Create Order and Outbox in same source | Supported multi-item transaction | Avoid committing Order while losing event intent |
| Create multiple documents in one logical partition | Transactional batch if supported by DB | Batch scope truly covers all records |
| Transfer funds between two accounts in one transactional DB | Appropriate transaction/isolation or ledger transaction | Requires atomicity and concurrent debit control |
| Order + Inventory in separate systems | Saga, quota, or boundary redesign | No built-in cross-system transaction |
| Payment gateway + Order | Idempotent workflow and reconciliation | External APIs do not join DB transactions |
| Query history by Customer | Read model / projection | Read path is not the invariant authority |
| Create unique username | Unique index / conditional create | Never use query-then-insert |
| High-volume event append with replay source | Idempotent ingest + durability contract | Not every event requires a multi-record transaction |

Decisions must rest on **invariants, read/write patterns, and your deployed product's capabilities**—never pick mechanically from labels like “document” or “wide-column.”

## 16. Case Study: Confirming an Order and Reserving Inventory

Suppose order `O-100` wants to reserve 2 units of `SKU-A`. Inventory has `available=3`.

A requirement:

~~~text
Create Order O-100
Reserve 2 units of SKU-A
Commit Order status
Emit OrderConfirmed event
~~~

### 16.1. When Records Live in the Same Transactional System

You can consider a transaction:

~~~text
Transaction:
    check Inventory.available >= 2
    decrease Inventory.available by 2
    create Order O-100 if not exists
    create Outbox E-100 if not exists
Commit
~~~

To remain correct under contention, the stock check must be protected at commit via conditional updates or appropriate isolation. Two transactions both reading `available=3` must never simultaneously approve reserving a total of 4.

If the transaction spans multiple partitions, verify DB support, cost, and latency. If unsupported, never simply split it into three separate writes and name the function `transactionalCheckout`.

### 16.2. When Order and Inventory Live in Two Systems

A workflow might look like:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RESERVING: Request inventory
    RESERVING --> RESERVED: Reservation accepted
    RESERVING --> CANCELING: Not enough stock
    RESERVED --> CONFIRMING: Finalize order
    CONFIRMING --> CONFIRMED: Commit + outbox
    CONFIRMING --> CANCELING: Failure requiring compensation
    CANCELING --> CANCELED: Release reservation
    CONFIRMED --> [*]
    CANCELED --> [*]
~~~

Inventory must hold a **`reservationId`** and protect stock counts atomically. Order uses version/state transitions so it cannot confirm after being cancelled. The workflow persists durable state to resume after crashes; releases must be idempotent.

### 16.3. Timeout During the Reserve Step

A client timeout does not mean the reservation failed. The reservation may have committed while the ACK was lost. If a retry generates a new `reservationId` and deducts again, the system reserves stock twice. Always reuse the same `reservationId` and provide an outcome-lookup API.

### 16.4. TTL Does Not Replace Compensation

An expired reservation TTL does not automatically restore stock according to business rules if the record vanishes before a worker knows to release it. You need explicit deadlines, durable states, idempotent retries, and reconciliation.

## 17. Case Study: Money Transfer Between Two Accounts

This is a classic example where a transaction must not be replaced by two independent updates.

~~~text
Account A = 200
Account B = 100
Transfer T-100: 50 from A to B
~~~

### 17.1. Wrong Model

~~~text
if A.balance >= 50:
    A.balance -= 50
    B.balance += 50
~~~

Two concurrent transactions deducting from A can drive A negative if check-then-act is unprotected. Crashing after debiting A leaves B uncredited.

### 17.2. Properly Scoped Transaction

When the DB supports suitable multi-item transactions:

~~~text
Transaction T-100:
    ASSERT transferId not processed
    ASSERT A.balance >= 50
    UPDATE A.balance -= 50
    UPDATE B.balance += 50
    INSERT TransferLedger(T-100, 50, A, B)
COMMIT
~~~

Beyond atomicity, you need isolation preventing write skew/lost updates and idempotency by `transferId`. If transactional isolation alone does not guard the balance constraint, enforce an atomic predicate on A or another provably sound strategy.

### 17.3. Ledger and Auditing

A serious financial design often uses **immutable ledger entries** and derives balances via postings/balance projections, backed by transactions or durable protocols. Monetary amounts must use fixed-point decimals or integer minor units per contract, never arbitrary floating-point numbers.

### 17.4. Two Independent Systems

If A and B belong to two separate services/organizations, two independent CAS commands do not form an atomic transfer. You need a dedicated transfer protocol with states, holds, settlement, and reconciliation; returning HTTP 200 from two APIs does not make a reliable distributed transaction.

## 18. Transactional Outbox: Bridge to Event-Driven Architectures

Consider the failure:

~~~text
1. Write Order CONFIRMED succeeds.
2. Worker crashes before publishing OrderConfirmed.
3. Search/index, email, and analytics never learn the order was confirmed.
~~~

If the database supports transactions spanning `Order` and `Outbox`:

~~~text
BEGIN
    UPDATE Order status=CONFIRMED
    INSERT Outbox(eventId=E-100, type=OrderConfirmed)
COMMIT

Publisher:
    read committed Outbox
    publish event

Consumer:
    update projection idempotently
~~~

### 18.1. Outbox Must Share the Atomic Boundary

If `Order` is in partition A and `Outbox` is in partition B while the DB only supports single-partition transactions, the two writes are unprotected. Place the outbox item in the same partition if appropriate, use supported cross-partition transactions, or adopt CDC/another dual-write safety mechanism with clear guarantees.

### 18.2. Publishers Can Emit Duplicates

A publisher may send an event and crash before marking it sent. Upon restart, it publishes again. **Outbox does not automatically guarantee exactly-once processing at every consumer.** Consumers must deduplicate by `eventId` or perform idempotent updates.

### 18.3. Event Ordering

If an Order advances through versions 7 -> 8 -> 9, projections must handle ordering or compare versions. An older v8 event arriving after v9 must never overwrite newer state. Source transactions ensure events are recorded alongside state, yet consumers still need ordering/idempotency protocols.

## 19. Retries and “Unknown Commit Outcomes”

In distributed transactions, there is a tricky scenario:

~~~text
Client sends COMMIT.
Database has committed.
Network drops connection before response.
Client receives timeout.
~~~

The client cannot determine **commit succeeded** or **commit failed** from a timeout alone.

### 19.1. Outcomes to Distinguish

| Outcome | Meaning | Handling |
|---|---|---|
| **Committed** | Transaction confirmed committed per protocol | Return durable result, proceed with workflow |
| **Aborted / Conflict** | DB refused to commit transaction | Evaluate retry from fresh state |
| **Business precondition failed** | Insufficient stock, invalid status | Do not blindly retry |
| **Transient failure** | Temporary error safe to retry | Retry per SDK/DB guidelines |
| **Unknown commit outcome** | Unsure whether commit occurred | Look up by `commandId` or follow proper commit-retry protocol |

### 19.2. Business-Layer Idempotency

A transaction may retry within the driver's window, yet a user might resend the exact same request minutes later. Persist a **business `commandId`** within the same transaction whenever possible.

~~~json
{
  "commandId": "checkout-7281",
  "orderId": "O-100",
  "result": "CONFIRMED",
  "createdAt": "2026-11-14T09:00:00Z"
}
~~~

When the same `commandId` arrives again, the API looks up the already-processed result instead of creating another order or charging again.

### 19.3. Never Put External Side Effects in Retryable Callbacks

Wrong:

~~~text
runTransaction(() -> {
    deductInventory()
    callPaymentGateway()  // may execute more than once!
    insertOrder()
})
~~~

If the SDK re-runs the transaction callback after a conflict, the payment gateway can be invoked multiple times. Separate payment into an idempotent workflow before/after commit as appropriate, tracking state and reconciliation.

### 19.4. Retries Can Cause Retry Storms

When many clients edit `Inventory SKU-A` simultaneously, repeated transaction conflicts can trigger a **retry storm**. Use bounded retries, exponential backoff with jitter, rate limiting, per-key queues, or controlled quota allocation. Unbounded retries typically degrade p99 latency.

## 20. Transaction Isolation and Reading from Replicas

A transaction committed on the primary does not necessarily appear instantaneously on every read replica or search index.

### 20.1. Read-Your-Writes

After responding “Order confirmed,” if the UI immediately reads from a lagging replica, it may see `PENDING`. Configure appropriate read concern/consistency, session/causal consistency if supported, or read from the authoritative source to preserve UX.

### 20.2. Index Queries Are Not Transaction Snapshots by Default

Secondary/global indexes or search projections can have their own lag and semantics. Never assume every index query observes a snapshot synchronized with the source transaction.

### 20.3. Transaction Commit vs. Consumer Event Arrival

Order and Outbox may commit together, while email, search, and analytics update later. This is **eventual consistency of derived systems**, not evidence that the source transaction lacked atomicity.

### 20.4. Multi-Region Write Skew

Two Regions might both approve reservations on the same SKU using local conditions and synchronize later. If conflict resolution picks one winning version, a customer may have been promised stock that the winning state omits. You need a single global decision source or regional quotas/coordination aligned with the invariant.

## 21. Configuration and Deployment Limits Must Be Verified Explicitly

When adopting transactions, build a checklist for your **production deployment** rather than testing only on local development.

| Limit Dimension | Questions to Check in Docs and Measure |
|---|---|
| **Version / edition / plan** | Are transactions supported in your current version and service tier? |
| **Topology** | Do standalone, replica set, cluster, sharded, or serverless topologies behave differently? |
| **Partition scope** | Single logical partition or cross-partition? |
| **Region scope** | Single-region only, or are cross-region guarantees provided? |
| **Cross-container / table** | Can transactions span multiple collections, tables, or buckets? |
| **Action count** | What is the maximum number of operations or items? |
| **Request / document size** | What are total byte limits and per-record size limits? |
| **Transaction duration** | What execution timeouts, lifetimes, or idle timeouts apply? |
| **Read / write sets** | Are there limits on reads, writes, queries, or index accesses? |
| **Isolation** | Snapshot, serializable, or what exact guarantee? |
| **Durability / write concern** | ACK after local journal, quorum, or another point? |
| **Conflict handling** | How do driver auto-retries, abort codes, and unknown commits work? |
| **Capacity / cost** | How many read/write units, throughput, or network overhead do transactions consume? |
| **SDK limitations** | Read/write ordering, callback retries, session binding, and async behavior? |
| **Security rules** | Do all items share permissions and tenant context? |
| **Data model / indexes** | How do secondary indexes, TTL, CDC, and change streams interact? |

### 21.1. Do Not Hardcode Numeric Limits into Architecture

Limits on item counts, bytes, and durations vary across services and change across releases. If a transaction already hugs current limits, the system struggles to grow as line items, metadata, or indexes expand.

Designs need **headroom**, tooling to measure real payload sizes, and a fallback plan when transactions outgrow boundaries—not error-catching only after production failures.

### 21.2. Dev Clusters Differ from Production

Local emulators may omit certain limits or conflict/replication behaviors. A single test passing locally does not prove a sharded cluster, multi-region topology, or serverless tier has the same ACK points and latency.

### 21.3. Transaction Scope Can Influence Partition Keys

Co-locating data in one partition enables transactions, yet if that partition holds all activity for a large tenant, it can become a hot partition. Balance **atomic requirements** against **load distribution and data size**.

## 22. Costs of Multi-Record Transactions

A transaction coordinating multiple items can:

- Increase round trips between coordinator and storage nodes.
- Increase write-ahead, intent, and commit metadata.
- Hold snapshots, locks, or conflict tracking longer.
- Cause retries to consume extra capacity.
- Create hotspots on shared items such as `Inventory`.
- Raise p95/p99 latency as transactions lengthen.
- Reduce availability under certain network partition scenarios.

### 22.1. Avoid Long Transactions

Never open a transaction and then:

~~~text
BEGIN
    read Order
    call tax-calculation API over the Internet
    wait for customer payment confirmation
    upload large PDF
    update Inventory
COMMIT
~~~

Network and human wait times do not belong inside transactions. Prepare data beforehand, keep only **the reads/writes needing atomicity** inside a short transaction, and run external steps in a workflow.

### 22.2. Small Transactions Can Still Bottleneck

If 50,000 checkouts/sec deduct the same flash-sale SKU, one `Inventory` item becomes heavily contended. Shrinking the number of documents inside the transaction will not solve a hot key; you need quotas, queues, or sharded allocation.

### 22.3. Measure Costs by Percentiles

Never track averages alone. Monitor throughput, p95/p99 transaction duration, abort/conflict rates, retry counts, lock/intent wait times, capacity throttling, hot partitions, and tail latency during failover.

## 23. When Should You Use a Saga Instead of a Large Transaction?

A **Saga** is a workflow composed of multiple local transactions, each with durable state and, when needed, **compensating actions**. It fits when no shared ACID transaction exists or when a single transaction would be too large or expensive.

Checkout example:

~~~mermaid
flowchart TD
    O["Create Order PENDING"] --> R["Reserve Inventory"]
    R --> A{"Reserved?"}
    A -->|Yes| P["Authorize Payment"]
    A -->|No| C["Cancel Order"]
    P --> B{"Payment accepted?"}
    B -->|Yes| F["Confirm Order"]
    B -->|No| REL["Release Inventory"]
    REL --> C
~~~

### 23.1. Compensation Is Not True Rollback

If an email was already sent to a customer before cancelling an order, you cannot “unsend” that email like rolling back a row. You can send a correction notice, issue a refund, release a reservation, or update status.

Compensating actions typically:

- Can fail and require retries.
- Require idempotency so refunds are never issued twice.
- May expose valid intermediate states.
- Need reconciliation jobs or manual intervention when stuck.

### 23.2. Sagas Do Not Allow Breaking Local Invariants

Inventory must still guard stock counts during reservation. Payment must still guard capture/refund by `paymentId`. A saga coordinates **steps**, rather than replacing atomic predicates inside each aggregate.

### 23.3. Transaction or Saga?

| Criterion | Multi-Record Transaction | Saga / Workflow |
|---|---|---|
| Single DB provides strong enough guarantees | Usually simpler | Often unnecessary |
| Multiple services / external gateways | Usually cannot span everything | Often a better fit |
| Invariant must hold at every commit instant | Use if transaction covers right scope | Must tighten local invariants carefully |
| Are intermediate states acceptable? | Less exposed | Must be explicitly defined |
| Extreme load / hot keys | May face high contention | May need queues / quotas |
| Crash recovery | DB handles internal rollback/recovery | App must persist workflow and compensate |
| Business complexity | Simpler for small scopes | Higher due to state/retries/reconciliation |

## 24. Two-Phase Commit (2PC) and Why Not to Roll Your Own Casually

Some distributed transaction systems use a **prepare → commit/abort** protocol with a coordinator and participants. All participants prepare first, then receive the shared decision.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Participant A
    participant B as Participant B
    C->>A: PREPARE
    C->>B: PREPARE
    A-->>C: READY
    B-->>C: READY
    C->>A: COMMIT
    C->>B: COMMIT
    A-->>C: ACK
    B-->>C: ACK
~~~

In practice, coordinator and participants must persist durable state, handle crashes at every step, recover commit decisions, and resolve timeouts. Classic 2PC can suffer **blocking** if the coordinator fails at certain phases without proper recovery mechanisms.

Never mimic 2PC with a few HTTP `prepare` and `commit` requests and claim ACID. When strong distributed transactions are required, rely on a proven database/protocol and verify its fault model. Across business services, sagas carry different costs and semantics, yet fit far better when side effects cannot be rolled back.

## 25. Common Mistakes

### “NoSQL has no multi-record transactions”

False. Many products support multi-item/document transactions, though scopes and limits differ.

### “Having a transaction API means ACID across all clusters, regions, and services”

False. Check topology, partition boundaries, isolation, durability, and external API boundaries.

### “A batch sent in one request is a transaction”

Not by default. A batch may only reduce round trips or offer partial guarantees without serializable isolation.

### “Atomic writes on two separate documents suffice for a shared invariant”

No. Two separate atomic writes can still expose intermediate states or suffer write skew.

### “Snapshot isolation eliminates all anomalies”

No. Some snapshot isolation models still permit write skew when transactions modify different records.

### “Once a transaction commits, all read replicas and search indexes already have it”

Not by default. Replication, read concerns, and index propagation have separate semantics.

### “Adding a transaction means we don't need CAS”

Not always. Business predicates such as sufficient stock, expected status, or unique keys must still be enforced under actual isolation/constraints.

### “A Firestore transaction callback runs exactly once”

Never assume this. SDKs may retry callbacks, so keep non-idempotent side effects out of them.

### “Redis `MULTI/EXEC` rolls back everything if one command hits a runtime error”

No. Redis semantics differ from SQL database transaction rollbacks.

### “A Cassandra logged batch equals a serializable transaction across all partitions”

No. Batches have specific semantics and do not automatically protect arbitrary invariants.

### “Cosmos DB transactional batches span all partitions”

No. Logical partition scope is a hard boundary.

### “DynamoDB transactions automatically protect multi-region global tables”

You cannot infer that guarantee; inspect replication and conflict resolution.

### “If a transaction times out, it definitely rolled back”

No. The client may miss the ACK even though commit succeeded. Resolve unknown outcomes.

### “Retry a transaction by re-calling the payment gateway too”

Dangerous. The gateway can charge repeatedly if callbacks/retries re-execute.

### “With transactions, we don't need idempotency”

Transactions handle atomicity within a commit scope; idempotency handles repeated submissions of the same business intent.

### “Putting all related data into one partition is always best”

Can create hot partitions, unbounded growth, bloated indexes, and reduced scalability.

### “A Saga is rollback”

A saga is a sequence of compensating steps that can fail, lag, and cannot erase every already-observed effect.

## 26. Process for Choosing Transactions for a New Feature

1. **List business commands:** `CreateOrder`, `ReserveStock`, `CapturePayment`, `Refund`.
2. **Write invariants:** what must hold immediately after commit, and what can converge later?
3. **Identify aggregates/roots:** which record owns each rule?
4. **Map storage boundaries:** item, logical partition, table, shard, region, service.
5. **Try a single-item model:** can bounded data be embedded and updated atomically?
6. **Check transaction APIs:** do they cover all required records, and with what isolation?
7. **Look up production limits:** version, edition, capacity, size, duration, retries.
8. **Guard concurrency:** predicates, CAS, unique keys, serialization failures.
9. **Design idempotency:** `commandId` and unknown-outcome reconciliation.
10. **Separate external side effects:** outbox, event consumers, sagas, payment gateways.
11. **Measure performance:** conflict rate, p99, capacity, hot partitions, failover.
12. **Test failures:** mid-commit crashes, retries, rollbacks, replication lag.
13. **Document the decision:** why a transaction or saga satisfies invariants and SLOs.

A sample decision record:

~~~text
Feature: Create Order with inventory reservation
Invariant: do not reserve more stock than available

Source of truth:
    Order aggregate in Orders
    Inventory aggregate by (warehouseId, sku)

Transaction scope:
    multi-item within deployment if supported
    else use reservation saga with local atomic predicates

Concurrency:
    inventory available >= requested
    unique orderId and reservationId

Durability:
    configured DB commit/write concern verified
    external Payment API not in DB transaction

Idempotency:
    checkout commandId stored with outcome
    retry after unknown commit does not duplicate order

Events:
    Order and Outbox in same atomic boundary if possible
    consumer idempotent by eventId

Operational limits:
    item count, bytes, transaction lifetime, p99, hot SKU
    topology/version/region restrictions documented

Testing:
    two concurrent reservations
    network loss at commit
    worker crash and duplicate event
    region failover
~~~

## 27. Testing Correctness and Deployment Limits

A test showing “the transaction commits when uncontested” proves only the happy path. Test these scenarios as well.

### 27.1. Concurrent Stock Reservation

Inventory `available=5`; two concurrent requests try to reserve 4 and 3. Expect at most one reservation accepted unless another quota exists; total reserved never exceeds 5.

### 27.2. Write Skew

Two doctors are on call; each transaction turns off one doctor's shift after reading the other's. If the invariant requires at least one on call, the system must reject or serialize one transaction, or the model must force both commands to contend on one shared record.

### 27.3. Crash Mid-Transaction

Kill the worker after the first update but before commit. After recovery, no partial state may exist for transactions claiming atomicity.

### 27.4. Timeout Right at Commit

Simulate a successful commit whose ACK is dropped. Client retries with the same `commandId` must not create a second Order or Payment.

### 27.5. Transaction Callback Re-Execution

Force a transaction conflict so the SDK retries the callback. Verify no email, webhook, or payment is triggered multiple times due to side effects inside the callback.

### 27.6. Approaching Size/Duration Limits

Create an Order with many line items, large metadata, and index updates. Verify your product's transaction limits and behavior when exceeded; never let the system crash or half-commit.

### 27.7. Hot Partition

Send thousands of concurrent checkouts competing for a flash-sale SKU. Measure transaction aborts, p95/p99, throughput, throttling, and retry load, and apply backpressure.

### 27.8. Replica Lag and Failover

Read after commit under different consistency modes; simulate leader failover and verify durability commitments. Never look only at HTTP 200 responses.

### 27.9. Multi-Region Concurrency

If writes are enabled in two Regions, send concurrent requests affecting the same invariant. Verify the state after replication convergence, not only within each local Region.

### 27.10. Saga Compensation

Reserving `SKU-A` succeeds, reserving `SKU-B` fails, and the worker crashes before releasing A. After restart, the system must resume/compensate idempotently without leaving reservations stuck forever.

## 28. Monitoring and Operations

| Metric | Meaning |
|---|---|
| Transaction success/abort rate | Overall success and failure rates |
| Conflict/serialization failure rate | Whether concurrency exceeds capacity |
| Transaction duration p95/p99 | Whether transactions are running too long |
| Items/bytes per transaction | Proximity to API limits |
| Lock/intent/snapshot wait | Detecting long transactions causing blocking |
| Capacity units / throttling | Load and transaction cost |
| Retry count and jitter effectiveness | Detecting retry storms |
| Unknown commit outcomes | Number of commands needing reconciliation |
| Hot partition / aggregate | Which keys drive contention |
| Replication / read lag | Whether readers see recent commits |
| Outbox lag | How delayed downstream events are |
| Stuck saga / compensation | Incomplete workflows |
| Invariant violations | Balance errors, overselling, duplicates |

### 28.1. Classify Errors Rather Than Grouping Under One Code

`INSUFFICIENT_STOCK` is a normal business rejection. `VERSION_CONFLICT` signals concurrent writers or stale reads. `TRANSACTION_TOO_LARGE` is a scope-design defect. `THROTTLED` indicates a capacity limit. `UNKNOWN_COMMIT` requires reconciliation. Each category requires a different action—never retry all errors with the same policy.

### 28.2. Long Transactions Affect More Than Themselves

A transaction holding a snapshot or conflicting for a long time can increase latency for other transactions, retain resources, delay garbage collection, or pressure logs/replication depending on the engine. Track **oldest active transaction** and related backlogs where the product exposes those metrics.

## 29. Practice Exercises

### Exercise 1 — Atomic Document or Transaction?

An Order has 12 items, a total, and a coupon; every quantity update must recompute `total` immediately. Propose storing items in one document versus separating them, and explain when a multi-record transaction becomes necessary.

### Exercise 2 — Partition Scope

A service stores `Order` and `Inventory` under two different partition keys; the system only supports single-logical-partition transactions. Propose three approaches: remodeling data, switching transactional technology, or using a saga. State the trade-offs.

### Exercise 3 — Write Skew

Two doctors A/B are on call, and the rule forbids taking both off call. Two transactions both read the initial snapshot and update separate records. Identify the bug and propose serializable isolation, a shared invariant item, or another suitable mechanism.

### Exercise 4 — DynamoDB

Design a transaction updating `Inventory` conditionally, putting `Order` if absent, and putting an `Outbox` event. List real limits to check in your current service tier and how to handle `ClientRequestToken`.

### Exercise 5 — MongoDB

Write pseudocode or Java using `ClientSession` to update two collections in a transaction. When the driver retries the callback, why must payment calls never run inside the callback?

### Exercise 6 — Firestore

A transaction reads `Stock` and creates an `Order`. The client may re-run the callback. Distinguish pure calculation logic, read-before-write rules, and side effects that belong outside the transaction.

### Exercise 7 — Cosmos DB

Design `Order` and `OrderLine` in the same logical partition to use a transactional batch. If `Inventory` lives in a different partition, how do you prevent overselling? Why can't a batch be treated as a cross-partition transaction?

### Exercise 8 — Cassandra

Compare LWT within one partition against a logged batch spanning multiple partitions. Can a money transfer from A to B use a batch as a serializable transaction? Explain why or why not, and propose alternatives.

### Exercise 9 — Redis

Explain the difference between `WATCH/MULTI/EXEC` and SQL transaction rollback. If a command inside `EXEC` encounters a runtime error, what must be checked? Design an idempotent reservation when Redis can fail over.

### Exercise 10 — Unknown Outcome

A client sends `COMMIT` and times out, though the transaction may have committed. Design `commandId`, outcome lookup, unique keys, and a retry flow that avoids duplicates.

### Exercise 11 — Outbox

`Order` committed, yet the event was never published. Design an outbox sharing the source transaction and an idempotent consumer. If `Outbox` cannot share the partition and the DB only supports single-partition transactions, how would you handle it?

### Exercise 12 — Hot Key Benchmark

10,000 checkouts compete to reserve one SKU with 100 units left. Outline how to measure conflict rate, p99, capacity, and retry attempts, and compare direct transactions against queues or sharded quotas.

### Exercise 13 — Multi-Region

Two Regions can both write to `Inventory` using local conditions while replication lags. Analyze why post-convergence state can violate invariants and design a single-writer or regional-quota approach.

### Exercise 14 — Saga

Reserving `Inventory` succeeds, `Payment` fails, and the worker crashes before releasing stock. Build the state machine, timeouts, idempotent release, reconciliation, and criteria marking the Order cleanly `CANCELED`.

### Exercise 15 — Product Contract

A team is selecting a NoSQL database for money transfers. Draft a questionnaire for the vendor/infrastructure team covering topology, transaction scope, isolation, durability, size/time limits, failover, billing, SDK retries, and testing tools. Never decide based solely on “has ACID.”

---

**Conclusion:** Multi-record transactions are not a simple yes/no checkbox for “NoSQL.” You must ask **which records the transaction covers, whether it protects the required invariants and isolation, how durable a commit is, and what limits apply across partitions, regions, payload sizes, execution durations, contention, and SDKs**. MongoDB, DynamoDB, Firestore, Cosmos DB, Couchbase, Cassandra/ScyllaDB, Redis, and transactional key–value stores each provide different mechanisms; guarantees from one cannot be assumed for another. Favor **well-bounded aggregates and atomic operations**, use transactions where scope fits, and rely on **idempotency, outboxes, sagas, compensation, and reconciliation** whenever workflows exceed a single transaction. Correctness must be proven via **concurrency tests, commit-failure tests, failovers, and measurements on production-like topologies**, not merely a local happy-path transaction example.
