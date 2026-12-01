# Single-Document Atomicity and Multi-Document Transactions by System

## 1. Why Do Document Boundaries Matter?

In a **document database**, data is typically organized into structured documents such as JSON or BSON. A single document can hold scalar fields, nested objects, and arrays.

Example of an order:

```json
{
  "_id": "O-1001",
  "customerId": "C-42",
  "status": "PENDING",
  "items": [
    {"sku": "BOOK-1", "quantity": 2, "unitPriceCents": 120000},
    {"sku": "PEN-2", "quantity": 1, "unitPriceCents": 15000}
  ],
  "totalCents": 255000,
  "version": 3
}
```

If you need to modify `status`, `version`, and an element of `items` together, the first technical question is: **are those changes written as a single atomic unit?** When you also update another document, such as inventory, you must ask: **is there a transaction mechanism spanning both documents?**

These two questions correspond to two distinct scopes:

- **Single-document atomicity:** an update to one document is applied completely or not applied at all, according to the product's guarantees.
- **Multi-document transaction:** a group of operations across multiple documents is coordinated under a transaction contract; scope, isolation level, recoverability, and support conditions vary by product.

Key point: **"document database" is a data-model family, not a universal transaction standard.** Some systems support multi-document ACID transactions, some guarantee atomicity only within a single document, some offer atomic batches that differ from read–write transactions, and every product imposes its own limits.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning and boundaries of single-document atomicity.
2. Distinguish **atomicity**, **isolation**, **consistency**, **durability**, and read consistency across replicas.
3. Recognize when embedding data in the same document protects invariants, and when multi-document transactions are needed.
4. Understand the risks of read–modify–write updates, concurrent writes, timeouts, and retries.
5. Compare transaction approaches across popular document systems without assuming feature parity between products.
6. Design write workflows with idempotency, failure observability, and verification of actual guarantee boundaries.

## 2. Concepts to Distinguish

### 2.1. What Is Atomicity?

An atomic operation is observed as an **all-or-nothing** unit within its defined guarantee scope. For example, suppose a command updates two fields of **the same document**:

```text
Order O-1001
Before: status=PENDING, version=3
After:  status=PAID,    version=4
```

If the product guarantees that the update is atomic at the document level, a valid concurrent read should not observe an **intermediate state created by that command alone**, such as `status=PAID` with `version=3`.

However, that guarantee applies only to **a single operation on a single document**. Two consecutive update commands, even targeting the same document, can still have other operations interleave between them without an appropriate coordination mechanism.

### 2.2. ACID Does Not Mean "One Atomic Write Command"

| Property | Question to Answer | Common Misconception |
|---|---|---|
| **Atomicity (A)** | Which group of changes must succeed or fail together? | One atomic update does not automatically make an entire business flow atomic |
| **Consistency (C)** | Which data invariants must a transaction preserve? | Not synonymous with *consistency* in the CAP theorem |
| **Isolation (I)** | How do concurrent transactions observe and interact with one another? | Supporting transactions does not automatically mean serializable |
| **Durability (D)** | Once acknowledged as successful, which failures does the data survive? | You cannot infer zero data loss guarantees from atomicity alone |

For example, atomically writing `status=PAID` and a version number into one document **does not prove** that the write is durable across power loss, replicated to all replicas, or synchronized with an external payment provider.

### 2.3. "Consistency" Has Multiple Contexts

Distinguish at least three questions:

1. **Business invariants (ACID consistency):** an order must never be both `CANCELLED` and `SHIPPED`; totals must not be negative; balances must not drop below 0.
2. **Read observability consistency:** after a successful write, does a given read see the newly written value or might it read a stale replica?
3. **Cross-replica/cross-region consistency:** how do replicas converge, acknowledge writes, and serve reads?

A system can provide atomic single-document writes while allowing reads from secondary replicas to see briefly stale data. Those two properties **do not contradict each other** because they answer different questions.

## 3. Single-Document Atomicity Unit

### 3.1. When Multiple Fields Live in One Document

Consider an inventory document:

```json
{
  "_id": "SKU-01",
  "available": 18,
  "reserved": 2,
  "updatedAt": "2026-11-14T08:30:00Z"
}
```

The business action "reserve two units" requires:

```text
decrement available by 2
increment reserved by 2
never let available become negative
```

If the database supports a single atomic multi-field update command, all changes can be applied on **one document**. The example below uses **MongoDB syntax**:

```javascript
const result = await db.collection("inventory").updateOne(
  {
    _id: "SKU-01",
    available: { $gte: 2 }
  },
  {
    $inc: {
      available: -2,
      reserved: 2
    },
    $currentDate: { updatedAt: true }
  }
);

if (result.matchedCount === 0) {
  throw new Error("Insufficient stock or SKU does not exist");
}
```

In MongoDB, a single-document update command is atomic within that document, even when modifying multiple fields. The `available >= 2` predicate and the field updates execute as one conditional update; two competing requests on the same document cannot both "slip past" the check using inventory already consumed by the other in a way that drives stock negative here.

**Scope limitation of the example:** the operation updates only `inventory/SKU-01`. If you also need to write `order/O-1001` or `reservation/R-22`, the atomicity of `updateOne` **does not cover** those documents.

### 3.2. A Document Can Contain Nested Objects and Arrays

Example:

```json
{
  "_id": "CART-42",
  "userId": "U-42",
  "items": [
    { "sku": "BOOK-1", "quantity": 1 },
    { "sku": "PEN-2", "quantity": 3 }
  ],
  "totalItems": 4
}
```

In a system supporting document-level atomic updates, modifying an element in `items` and updating `totalItems` **within the same update command** can share one atomic boundary. This is a practical benefit of grouping tightly coupled fields inside a single document.

Still, **not every array should stay embedded in one document forever**. If an array grows unboundedly or many requests concurrently update one hot document, you can hit size limits, write contention, data relocation/rewrite overhead, and coarse access-control boundaries. Document boundaries are a modeling choice balancing correctness and performance.

### 3.3. Atomicity of One Command Differs from Atomicity Across Multiple Commands

Consider this sequence:

```text
1. UPDATE order/O-1001: status=PAID
2. UPDATE inventory/SKU-01: available=available-2
```

Commands (1) and (2) may each be atomic **individually**. Yet if the application server or database fails between them, the system can end up with:

```text
order.status = PAID
inventory.available not decremented
```

Even when both operations target **the same document** as two separate commands, another reader can observe the intermediate state after the first command and before the second. Protecting invariants across multiple operations requires combining them into one atomic update or using an actual transaction mechanism.

## 4. Concurrent Writes: Atomicity Does Not Automatically Prevent Lost Updates

### 4.1. The Read–Modify–Write Scenario

Suppose a cart document holds:

```json
{
  "_id": "CART-42",
  "version": 7,
  "items": [{ "sku": "BOOK-1", "quantity": 1 }]
}
```

Two concurrent requests both:

1. Read the document.
2. Modify data in memory.
3. Overwrite the entire document.

| Time | Request A | Request B |
|---|---|---|
| T1 | Reads version 7, quantity 1 | |
| T2 | | Reads version 7, quantity 1 |
| T3 | Writes quantity 2 | |
| T4 | | Writes quantity 2 |
| Result | | Both requests incremented by one, yet quantity is only 2 |

Each individual write can still be atomic. The bug lies in **multi-step coordination**: both clients computed the new value from the same stale snapshot. This anomaly is called a *lost update*.

### 4.2. Update Directly Using Atomic Operators

If the product offers a direct field-increment operator, let the database perform the increment instead of loading and overwriting the whole document.

MongoDB example:

```javascript
await db.collection("carts").updateOne(
  { _id: "CART-42", "items.sku": "BOOK-1" },
  { $inc: { "items.$.quantity": 1 } }
);
```

This syntax updates **the first matching array element**; it is not a blanket guarantee for every array-update variant or full-cart correctness. Each update command is atomic at the document level.

### 4.3. Optimistic Concurrency with Version Numbers

When business logic must read–compute–write, use **compare-and-set (CAS)** or conditional updates with a version number:

```javascript
const current = await db.collection("carts")
  .findOne({ _id: "CART-42" });

const nextItems = calculateNewItems(current.items);

const result = await db.collection("carts").updateOne(
  {
    _id: "CART-42",
    version: current.version
  },
  {
    $set: { items: nextItems },
    $inc: { version: 1 }
  }
);

if (result.matchedCount === 0) {
  // Another write intervened; reload and recompute.
  throw new Error("VERSION_CONFLICT");
}
```

The `version = current.version` check must be **evaluated atomically together with the write** by the database. Never do "GET version → compare in client → unconditional write" and call it CAS.

Optimistic concurrency does not make conflicts disappear. It makes conflicts **explicit**, allowing the application to fail cleanly or perform bounded retries from fresh state.

### 4.4. Put Business Preconditions Inside the Update When Possible

Instead of:

```text
READ order.status
IF status == PENDING:
    WRITE order.status = PAID
```

use a conditional update:

```javascript
const result = await db.collection("orders").updateOne(
  { _id: "O-1001", status: "PENDING" },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
);

if (result.matchedCount === 0) {
  // Order does not exist or is no longer PENDING.
}
```

This works well for **single-document state transitions**, such as ensuring `PENDING → PAID` occurs at most once. It is not enough for workflows simultaneously involving payment history, balances, inventory, and external systems.

## 5. When Must You Consider Multi-Document Transactions?

### 5.1. Invariants Spanning Document Boundaries

Common scenarios:

- Transferring funds from wallet A to wallet B stored in **two documents**.
- Creating an order and deducting inventory across **two collections**.
- Claiming a limited slot and recording the registrant in another document.
- Transferring ownership of a resource while updating both old and new owner documents.
- Creating a primary document alongside multiple secondary index records that business rules require to stay immediately consistent.

Money transfer example: moving 5,000 minor units from wallet A to wallet B:

```text
Wallet A: 20,000 -> 15,000
Wallet B: 10,000 -> 15,000

Invariant: A is non-negative; sum A+B is unchanged
```

If updating wallet A succeeds while wallet B fails, conservation of funds breaks. If business logic requires **both updates to commit together or neither to take effect**, you need a suitable transaction mechanism or an alternative workflow with compensation and reconciliation.

### 5.2. Transaction Is Not Another Name for Batch

A batch API may merely reduce network round trips. It does not automatically promise that:

- all commands in the batch succeed or fail together;
- no concurrent operation interleaves between commands;
- earlier writes roll back if a later command fails;
- reads observe a consistent snapshot;
- committed results survive a specific failure set.

Only when product documentation **explicitly specifies atomicity/isolation/durability guarantees and their scope** can a batch API be treated as satisfying transactional requirements.

### 5.3. Typical Steps in a Transaction

```mermaid
flowchart TD
    A["Start transaction/session"] --> B["Read data and check preconditions"]
    B --> C["Update first document"]
    C --> D["Update second document"]
    D --> E{"Error or invariant violation?"}
    E -->|Yes| F["Abort / rollback per API"]
    E -->|No| G["Commit"]
    G --> H{"Commit acknowledged?"}
    H -->|Yes| I["Return success"]
    H -->|Uncertain| J["Handle unknown outcome & safe retry"]
```

This is a **conceptual** diagram. Whether a database provides sessions/transactions, snapshots, retry hooks, or rollback boundaries as drawn depends on each product's specification.

Never assume "after commit, every replica immediately returns the new data." **Result visibility across read paths** depends on read preferences, read consistency settings, replication, and transaction configuration.

## 6. Multi-Document Transaction Example in MongoDB

MongoDB guarantees single-document write atomicity and supports multi-document transactions on supported topologies and versions, such as replica sets and supported sharded clusters. Drivers provide sessions to group operations into a transaction.

Illustrative example using the **MongoDB Node.js driver**, assuming a `wallets` collection:

```json
{ "_id": "A", "balanceCents": 20000 }
{ "_id": "B", "balanceCents": 10000 }
```

Business action: transfer 5,000 minor units from A to B:

```javascript
async function transferMoney(client, fromId, toId, amountCents) {
  if (!Number.isSafeInteger(amountCents) || amountCents <= 0) {
    throw new Error("Amount must be a positive safe integer");
  }
  if (fromId === toId) {
    throw new Error("Source and destination wallets must differ");
  }

  const wallets = client.db("demo").collection("wallets");
  const session = client.startSession();

  try {
    await session.withTransaction(async () => {
      const debit = await wallets.updateOne(
        {
          _id: fromId,
          balanceCents: { $gte: amountCents }
        },
        {
          $inc: { balanceCents: -amountCents }
        },
        { session }
      );

      if (debit.matchedCount !== 1) {
        throw new Error("Source wallet missing or insufficient balance");
      }

      const credit = await wallets.updateOne(
        { _id: toId },
        { $inc: { balanceCents: amountCents } },
        { session }
      );

      if (credit.matchedCount !== 1) {
        throw new Error("Destination wallet does not exist");
      }
    }, {
      readConcern: { level: "snapshot" },
      writeConcern: { w: "majority" }
    });
  } finally {
    await session.endSession();
  }
}
```

**Meaning of this example:**

- Both `updateOne` calls modify separate documents within the same transaction managed by `session`.
- The balance sufficiency check is embedded in the source wallet update, preventing negative balances along this path.
- If either step fails and the transaction aborts, no partial writes commit.
- `withTransaction` implements retry handling for certain transient errors per driver API. Because the callback **can be invoked more than once**, never place emails, payment HTTP calls, or any non-database side effects inside the callback without dedicated deduplication.
- `readConcern` and `writeConcern` are specified at the transaction level to illustrate configuration scope; consult official docs and rules for each concern before choosing production values.

This illustrates **multi-document atomicity**, not a complete money-transfer system: it still lacks a ledger, unique request IDs, reconciliation, auditing, security, integer money governance, and handling **ambiguous commit outcomes** after API-boundary timeouts.

### 6.1. Retrying a Transaction Differs from Retrying a Business Request

A transaction may commit at the database while the connection drops before the client receives the acknowledgment. The client sees an error or timeout, and the user clicks "transfer" again.

Simply re-running `transferMoney` above **can transfer the funds a second time**. Transaction atomicity does not imply **idempotency across multiple HTTP requests**.

A common solution is assigning a unique **requestId/transferId** to each business request and writing a transfer ledger record with a uniqueness constraint **inside the same transaction** as the balance updates:

```text
transfers:
  _id: "REQ-9A7F"
  fromId: "A"
  toId: "B"
  amountCents: 5000
  status: "COMMITTED"
```

On a retry with the same ID, the application does not re-execute the transfer; it inspects the existing record, verifies matching request parameters, and returns the corresponding result. This still relies on uniqueness constraints, transactions, and unknown-outcome handling supported by the database.

**Never treat a "duplicate key" error as proof that the new request succeeded** without verifying the conflicting record actually belongs to the same request and reached the expected business state.

### 6.2. Transactions Still Have Conflicts and Limits

Multiple concurrent transactions modifying overlapping documents cause write conflicts, aborts, or retries. Long-running transactions hold resources, raise latency, and amplify impact across shards.

Therefore:

- Keep operation counts and transaction durations reasonable.
- Implement bounded retries with backoff based on retryable error classes exposed by the driver.
- Never call external services inside a transaction assuming a database rollback undoes those HTTP calls.
- Check matched document counts; an update returning "0 matched" may **not be a database error**, yet still be a business failure.
- Choose post-commit read paths matching required read consistency.
- Check transaction limits, timeouts, locking/conflict semantics, supported topologies, and versions in official MongoDB documentation.

Transactions expand atomicity scope; they do not replace proper access patterns and invariant design.

## 7. How Do Document Systems Differ?

The fact that MongoDB offers `withTransaction` does not mean every document system provides the same API or guarantees. The table below is a **conceptual guide**, not a substitute for version- and deployment-specific documentation:

| System | Single-Document Write | Multi-Document | What to Verify Before Using |
|---|---|---|---|
| **MongoDB** | Single-document write operations are atomic | Supports multi-document transactions on supported topologies | Sessions, transaction scope, read/write concern, sharding, write conflicts, limits, and retries |
| **Apache CouchDB** | Single-document updates use revisions/MVCC; per-document writes are processed atomically | Do not treat `_bulk_docs` as an all-or-nothing ACID transaction across documents | Revision conflicts, per-document responses, replication, and conflict resolution |
| **Couchbase** | Provides document-level KV operations and CAS/atomic operations | Provides multi-document transactions via the Transactions API in supported versions/services | SDK and server versions, cluster setup, transaction scope, retries, timeouts, and query integration |
| **Cloud Firestore** | Document writes follow service semantics | Supports atomic transactions and batched writes within service limits/conditions | Operation limits, transaction retry behavior, offline behavior, concurrency mode, and consistency |

Some systems described as **key–value + document** (such as DynamoDB) also support atomic single-item writes and multi-item transactions via dedicated APIs like `TransactWriteItems`. However, items, documents, partitions, and transactions have product-specific semantics; never port APIs or guarantee assumptions verbatim from MongoDB to DynamoDB.

### 7.1. Apache CouchDB: Revision Updates and Conflicts

CouchDB uses **multi-version concurrency control (MVCC)**. A document carries a `_rev` revision field; when updating, clients typically send the revision they are modifying.

Example document read:

```json
{
  "_id": "order-1001",
  "_rev": "3-abc123",
  "status": "PENDING"
}
```

The client submits an update with `_rev = "3-abc123"`. If another client already updated the document to a newer revision, writing against the stale revision is rejected with **HTTP 409 Conflict**. The application must re-read, decide how to merge, or report the conflict.

This is **document-level conflict control**. It does not create an atomic multi-document transaction when updating dozens of documents via `_bulk_docs`. In CouchDB, each document in a bulk call can succeed or fail independently; clients must inspect per-document results.

Also distinguish **conflicts from two clients editing the same document** from **revision conflicts across replicas after replication**. Understand detection and resolution rules from CouchDB documentation and your replication topology.

### 7.2. Couchbase: Multi-Document Transactions Have a Dedicated API

Couchbase provides document/KV operations and, in supported versions, a multi-document Transactions API via its SDK. Instead of MongoDB syntax, applications work with a **transaction context** and allowed operations inside that context.

Conceptually:

```text
transactions.run(ctx => {
    walletA = ctx.get(idA)
    walletB = ctx.get(idB)

    assert(walletA.balance >= amount)

    ctx.replace(walletA, balanceA - amount)
    ctx.replace(walletB, balanceB + amount)
})
```

This is **pseudocode illustrating scope**, not compilable Couchbase API syntax. Exact method names, transaction models, retry conditions, timeouts, SDK versions, and SQL++/KV interaction rules must come from official documentation.

The right mindset is: **a transaction obeys the contract implemented by the product and SDK**, not "anything placed inside a callback automatically rolls back." External side effects still need separate handling.

### 7.3. Cloud Firestore: Transactions Differ from Batched Writes

Firestore distinguishes two mechanisms:

- **Batched writes:** group document write operations to commit atomically within service limits; not meant for performing arbitrary reads and conditional logic inside the same batch API.
- **Transactions:** read documents, compute decisions from read values, and write under the transaction contract; the SDK may re-run the transaction function when underlying data changes or conflicts.

Conceptual "reserve if seats remain" example:

```text
transaction:
    read event/E-1001
    verify seatsAvailable > 0
    write event/E-1001: seatsAvailable -= 1
    write registration/R-xyz
commit
```

This pattern holds only when the service supports that operation scope and the app obeys read-before-write ordering, limits, concurrency modes, and retries documented by Firestore. In particular, transaction callbacks can re-execute, so **never send emails or call payment gateways directly inside the callback**.

### 7.4. Why Must You Check Version-Specific Docs?

Even within the same product, guarantees vary by:

- Server and driver/SDK versions.
- Self-hosted vs. managed cloud service.
- Single node, replica set, sharded cluster, or multi-region deployment.
- Selected read/write concerns, target replicas, and consistency mode.
- Operation type (single document, batch, transaction, query, index update).
- Timeouts, size/length/operation-count limits, and retry policies.

Official documentation portals to cross-check:

- [MongoDB — Transactions](https://www.mongodb.com/docs/manual/core/transactions/)
- [MongoDB — Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/)
- [Apache CouchDB — Documentation](https://docs.couchdb.org/en/stable/)
- [Couchbase — Transactions](https://docs.couchbase.com/server/current/learn/data/transactions.html)
- [Cloud Firestore — Transactions and batched writes](https://firebase.google.com/docs/firestore/manage-data/transactions)
- [Amazon DynamoDB — Transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transactions.html)

These URLs are starting points; in real projects always consult **the docs matching your exact version, SDK, and topology**.

## 8. Embedding vs. Referencing: Shaping Atomic Boundaries Through Modeling

In a document database, many correctness decisions happen **before writing any transaction**, when deciding which data lives together in a single document.

### 8.1. Embedding When Data Usually Changes Together

Example of an order containing snapshots of each line item:

```json
{
  "_id": "O-1001",
  "status": "PENDING",
  "items": [
    {
      "sku": "BOOK-1",
      "nameAtPurchase": "NoSQL Foundations",
      "quantity": 2,
      "unitPriceCents": 120000
    }
  ],
  "subtotalCents": 240000
}
```

Benefits of embedding:

- Reading one document retrieves everything needed to display the order.
- Multiple fields of **that order** can update in a single atomic write.
- No cross-document joins required to render snapshot fields.

Trade-offs:

- Payloads can grow large; document size limits vary by product.
- Unboundedly growing arrays bloat documents and complicate updates.
- Intentional duplication (such as product name at purchase time) must be managed deliberately.
- Data edited by many concurrent actors can become a contention hotspot.

This is **aggregate design along domain boundaries**, not merely "stuffing everything into one JSON object."

### 8.2. Referencing When Lifecycles and Access Paths Differ

Documents like `order`, `inventory`, `payment`, and `shipment` may be owned by different services/teams with separate lifecycles:

```text
order/O-1001  -> paymentId=P-900, shipmentId=S-22
payment/P-900 -> providerStatus=CAPTURED
shipment/S-22 -> deliveryStatus=CREATED
```

Referencing lets each entity evolve independently and scale to its own access patterns. However, cross-document invariants are no longer protected by a single-document write alone.

Before choosing multi-document transactions, ask:

1. Which conditions **must hold immediately** after every commit?
2. Which conditions can **converge asynchronously** via events, retries, or reconciliation?
3. Do all documents truly need to update simultaneously, or can aggregate boundaries be adjusted?
4. Would the transaction span partitions or scopes unsupported by the product?
5. Are external systems outside the database involved (payments, email, logistics)?

## 9. Transactions Do Not Cover External Side Effects

### 9.1. Payments and Orders

Consider a flow:

```text
1. Call payment gateway API to charge customer
2. Update order.status = PAID in database
3. Send confirmation email
```

Even when the database supports multi-document transactions, it **cannot roll back** a charge already captured at an external provider or unsend an email if the transaction aborts.

Multi-system workflows require application-level coordination:

- **Idempotency keys** on external API calls where supported by the provider.
- **Transactional outbox** to record outgoing events inside the same transaction as source state changes, with a worker publishing reliably.
- **Sagas / compensating actions** for distributed steps that must be undone via explicit business actions, with clear state tracking and reconciliation.
- **Inbox / deduplication** so consumers never apply business side effects twice on redelivered events.

Never pick a pattern for its buzzword. Identify the exact failures and invariants to handle, then pick mechanisms fitting the data boundaries and participating systems.

### 9.2. Outbox Example in a Multi-Document Transaction

Suppose you must update an order and record an `OrderPaid` event together:

```text
Transaction:
  UPDATE orders/O-1001 -> status=PAID
  INSERT outbox/EV-2026-11-001 -> {type: OrderPaid, orderId: O-1001}
Commit

Worker:
  read unpublished outbox entries
  publish event
  mark sent or retain for retry
```

The transaction ensures the order and outbox record commit together **if both fall within the transaction scope supported by the product**. It does not make broker publishing strictly once-only. Consumers still need idempotency or deduplication.

If your document store **lacks** suitable multi-document transactions, adjust the design: for example, embed the outbox entry in the same document when appropriate, use a reliable conditional change feed, or apply an alternative coordination/reconciliation pattern. Never assume two consecutive writes equal a transaction.

## 10. Failure Modes and Edge Cases You Must Handle

### 10.1. A Timeout Does Not Guarantee the Transaction Rolled Back

Consider:

```text
Client                     Database
  |---- COMMIT -------------->|
  |                           | commit succeeds
  |        X connection lost  |
  |<--- no ACK received ------|
```

The client sees a timeout, yet the database may have committed. Retrying the transfer under a new request ID risks double-charging or double-transferring. This is an **uncertain commit outcome**.

Proper handling includes commit retries per driver guidance, querying business state via the request ID, enforcing idempotency, and running reconciliation. **Never treat every timeout as a rollback.**

### 10.2. Write Conflicts, Deadlocks, and Retries

When concurrent transactions touch overlapping data, the database may let one proceed and force another to abort/retry. Errors may appear as write conflicts, aborted transactions, transient transaction errors, or product-specific codes.

Applications must distinguish:

- **Business errors that must not be retried verbatim:** insufficient balance; cancelled order; resource gone.
- **Transient errors retryable per contract:** write conflicts or topology changes.
- **Uncertain-commit errors:** query actual state or use supported commit-retry/idempotency protocols.
- **Configuration or permission errors:** blind retries will never succeed.

Retries must be bounded, use backoff, and emit metrics; if a transaction callback retries automatically, code inside must be safe to re-run.

### 10.3. Write Skew and Isolation Levels

Suppose two doctors `A` and `B` are stored in two documents. Invariant: **at least one doctor is always on call**.

Two concurrent transactions:

1. Transaction X reads `A=on, B=on` and switches A to `off`.
2. Transaction Y reads `A=on, B=on` and switches B to `off`.

If both commit under an isolation level permitting this interleaving, **neither doctor remains on call**, even though each transaction verified the invariant against what it read. This is a classic example of *write skew*.

**Atomicity does not guarantee serializability.** Even snapshot isolation behaves differently from serializability for cross-document invariants. When an invariant spans multiple concurrent objects, verify the exact isolation guarantees provided by your product and design conditional writes, locks, or coordination records accordingly.

### 10.4. Queries or Indexes Outside Transactions

Some products allow key-based document operations in transactions while imposing special rules on queries, indexes, aggregations, or full-text search inside transactions. Never assume an asynchronously updated index reflects the same snapshot or guarantees as direct document writes.

Questions to verify in documentation:

- Which query types are allowed inside a transaction?
- Which snapshot do queries read, and do they observe writes made earlier in the same transaction?
- What are the guarantees and update ordering of indexes?
- Does reading from another replica immediately after commit observe the committed state?

### 10.5. Wider Transactions Carry Higher Coordination Costs

A multi-document transaction can introduce:

- Commit coordination and transaction-state persistence overhead.
- Contention across multiple documents, collections, or partitions.
- Snapshot/MVCC retention and resources held for the duration of the transaction.
- Extra network round trips and retry overhead under conflicts.
- Limits on operation counts, sizes, durations, and participating partitions.
- Complex recovery and observability during failovers.

These costs vary dramatically by product. Use single-document atomic updates whenever the invariant genuinely fits inside one document; reserve multi-document transactions **for when business requirements truly demand that atomicity**, rather than wrapping every operation in a broad transaction by default.

## 11. Decision Workflow for Update Boundaries

You can follow this workflow:

```mermaid
flowchart TD
    A["Identify business invariant"] --> B{"Does invariant belong to one document?"}
    B -->|Yes| C["Design single-document atomic update"]
    C --> D["Verify write conditions / version / concurrent updates"]
    B -->|No| E{"Can data model boundaries change?"}
    E -->|Yes| F["Consider embedding or grouping into an aggregate"]
    F --> G["Evaluate size, hotspots, lifecycle, access patterns"]
    E -->|No| H{"Is immediate consistency required?"}
    H -->|Yes| I["Check product multi-document transactions"]
    H -->|No| J["Evaluate events, outbox, sagas, reconciliation"]
    I --> K["Verify isolation, durability, retries, limits"]
    J --> L["Design idempotency and error recovery"]
    D --> M["Test under write contention and failures"]
    G --> M
    K --> M
    L --> M
```

### 11.1. Architecture Decision Record Template

```yaml
businessInvariant: "Available quantity of a SKU is non-negative"
documentsInvolved:
  - "inventory/<sku>"
atomicBoundaryNeeded: "Single inventory document"
candidateMechanism: "Conditional atomic update"
product:
  name: "<database name>"
  version: "<version>"
  topology: "<replica/sharded/managed, ...>"
guaranteesToVerify:
  - "Condition and update execute atomically"
  - "Behavior when two requests order concurrently"
  - "Durability and post-write read consistency"
failureCases:
  - "Insufficient stock"
  - "Timeout after sending write"
  - "Retry with same request ID"
validation:
  - "Two competing requests on the same SKU"
  - "Simulated timeouts and failovers"
  - "Verify outcomes via quantities and audit history"
```

If the invariant changes to "inventory must decrement **and** the order document must be created simultaneously," `atomicBoundaryNeeded` changes: evaluate multi-document transactions or an alternative business workflow. Do not cling to the old solution merely because the `inventory` update itself stays atomic.

## 12. Practice Exercises

### Exercise 1 — Marking the Atomic Scope

Document:

```json
{
  "_id": "O-1001",
  "status": "PENDING",
  "payment": { "method": "CARD", "authorized": false },
  "items": [{ "sku": "A", "quantity": 1 }]
}
```

Three operations:

1. One command updating both `status` and `payment.authorized` inside document `O-1001`.
2. Two consecutive commands: the first updates `status` and the second updates `payment.authorized` on the same document.
3. One command updates `O-1001`, and another command updates `inventory/A`.

**Identify:** which case can be protected solely by a single-document atomic operation, and which cases require another mechanism?

**Hint:** (1) can fit inside a single atomic update if supported by the product; (2) still exposes an intermediate state between the two commands; (3) crosses document boundaries and requires examining transactions or redesigning the workflow.

### Exercise 2 — Why Can Atomicity Still Produce the Wrong Count?

Two users concurrently increment `cart.items[0].quantity` by reading the whole cart and calling `replace` on the full document.

**Question:** if both replace calls are atomic, why can one increment still be lost? How do you fix it?

**Hint:** both clients computed from the same stale snapshot; use atomic increment operators, version/CAS preconditions, or transactions matching the actual read–write flow.

### Exercise 3 — Transactions Cannot Save an Email

An application opens a transaction and executes:

```text
1. Update order=PAID
2. Send "payment confirmed" email
3. Commit
```

What happens if sending the email succeeds while the commit fails? What happens if the driver retries the callback?

**Hint:** email is an external side effect that cannot be rolled back by a database transaction; callback retries can send duplicate emails. Separate it via an outbox/event pattern with idempotent consumers or a suitable coordination guarantee.

### Exercise 4 — Choosing a Technology and Verifying Scope

A business operation must update 3 documents across 2 collections concurrently. Compare MongoDB, Apache CouchDB, Couchbase, and Firestore using this table:

| Criterion to Research | Question |
|---|---|
| Atomicity | Does it support multi-document transactions or only single-document atomicity? |
| Isolation | Snapshot, serializable, or what isolation level applies to this operation? |
| Deployment | Are there topology/SDK/version requirements? |
| Limits | How many operations/documents, timeouts, sizes, or partitions are allowed? |
| Retries | How are conflicts and uncertain commit outcomes handled? |
| Cost | How does it impact latency and throughput? |

**Requirement:** look up official version-specific docs and cite the exact URL for each conclusion. Never write "supports ACID" without specifying the exact scope where ACID applies.

### Exercise 5 — Cross-Document Invariant Under Snapshot Isolation

Two doctors A and B are stored in two documents. Each transaction checks "at least one doctor remains on call" before letting one doctor go off-duty.

**Question:** can two concurrent transactions both pass the check? Which strategies can protect the invariant?

**Hint:** write skew can occur depending on isolation level. Add a shared coordination document updated conditionally, use a stronger isolation level if supported, or remodel so the invariant sits inside one atomic boundary.

## 13. Connecting to Real System Design

In a document database, **the single-document boundary** is usually where applications get simple updates that protect multiple fields together. That is a clear advantage of modeling data frequently read and mutated together as a structured aggregate.

However, single-document atomicity answers only **what a single write can mutate together**. It does not automatically prevent two requests from reading stale state, does not provide transactions across other documents, does not guarantee the strongest isolation level, does not by itself define durability against every failure, and does not stop duplicate HTTP requests.

When invariants span multiple documents, verify **the exact transactional capabilities of your chosen product**; when workflows span multiple systems, also address idempotency, events, compensation, and reconciliation. Sound design starts from **invariants to protect, data boundaries, and failure scenarios**, and only then selects atomic updates, transactions, or coordination workflows.
