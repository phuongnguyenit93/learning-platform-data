# `ClientSession` and Topology Requirements for Transactions

## 1. Problem: One Successful Write Is Not Enough for an Entire Workflow

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications learn to work with NoSQL models including document, key-value, wide-column, and graph. **MongoDB** stores documents in collections, provides single-document atomic operations, and supports **multi-document transactions** when deployment topology and server versions meet prerequisites. This lesson in **MongoDB Foundations** focuses on the MongoDB Java Driver's `ClientSession`, transaction boundaries, and pitfalls frequently overlooked when moving from local development to clustered environments.

Suppose an ordering service must perform three updates:

1. Decrement `available` on a product in `inventory`.
2. Insert a document in `orders`.
3. Insert an event in `outbox` so downstream workers update a Redis cache, Cassandra event store, or Neo4j graph.

If each operation runs independently, a disconnect after step 1 leaves stock deducted with no corresponding order. When all three operations target **the same transaction-capable MongoDB deployment**, we can group them inside a transaction so they commit or abort as one unit.

```mermaid
flowchart TD
    A[Java service receives order] --> B[ClientSession + transaction]
    B --> C[Conditional stock deduction]
    C --> D[Insert Order]
    D --> E[Insert Outbox event]
    E --> F{Commit succeeded?}
    F -->|Yes| G[All three changes become one committed outcome]
    F -->|No| H[Abort / classify indeterminate outcome]
    G --> I[Worker relays Outbox to other stores]
```

**Warning:** MongoDB transactions **do not** extend across Redis, Cassandra, Neo4j, external HTTP payment gateways, or message brokers. An outbox records event intent **inside the MongoDB transaction**, while event delivery and consumption require separate retry and idempotency mechanisms.

### 1.1. Learning Objectives

After this lesson, you will be able to:

- Explain what `ClientSession` is for and how it differs from an active transaction.
- Distinguish MongoDB **standalone**, **replica set**, and **sharded cluster** transaction prerequisites.
- Use the MongoDB Sync Java Driver to pass sessions into commands and commit transactions cleanly.
- Configure read concern, write concern, read preference, and per-request session lifecycles.
- Classify transaction errors, especially when **a commit may have succeeded while the client timed out**.
- Understand Spring Data MongoDB transaction configuration limits, performance trade-offs, and testing on real topologies.

## 2. Core Concepts

### 2.1. `ClientSession` Is a Client-Side Logical Session

`ClientSession` is a Java object representing a **logical session** used by the driver to group causally or transactionally related operations. MongoDB ties capabilities such as causal consistency, retryable operations, and transactions to sessions. However:

> **Having a `ClientSession` does not mean you have a transaction.** Only after explicitly starting a transaction and passing the session to eligible commands do those operations belong to the same transaction.

A session can exist without an active transaction:

```java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import org.bson.Document;

try (ClientSession session = mongoClient.startSession()) {
    Document product = database.getCollection("products")
        .find(session, new Document("_id", productId))
        .first();
    // This operation uses a session, not a multi-document transaction.
}
```

In this snippet, `mongoClient`, `database`, and `productId` already exist in the application. The session is closed via `try-with-resources` to release session state promptly. A session can execute sequential operations, though it must never be shared across independent requests or concurrent threads.

### 2.2. Operations to Keep Separate

| Concept | Unit / Meaning | When to Use |
|---|---|---|
| Single-document atomic update | One qualifying write acting atomically on one document | Deducting stock with filter `available >= 1` and `$inc` |
| Logical session | Context linking related operations | Causal consistency, transactions, logical operation tracking |
| Transaction | Group of MongoDB operations committed/aborted together per supported semantics | Mutating multiple documents/collections that must agree atomically |
| Retryable write | Driver-level retry of eligible commands under supported conditions | Recovering from brief transient network errors on eligible writes |
| Transaction retry | Re-running transaction work or commit per driver error labels | Write conflicts or unknown commit outcomes |
| Outbox | Storing event records alongside business mutations | Synchronizing external stores via eventual consistency |

**Single-document atomicity remains crucial.** Never open a multi-document transaction just to wrap a single conditional `updateOne` that already enforces the invariant within one document. Transactions hold resources longer, add coordination overhead, and introduce additional failure cases.

### 2.3. A Session Is Not a Permanently Pinned Connection

The MongoDB Java Driver uses `MongoClient` and **connection pools** to manage network sockets. Never think of a logical session as "a dedicated TCP connection kept forever"; the driver manages server selection and connection checkout per operation and state. Transactions follow specific driver-managed routing and pinning rules while active.

Application rule: maintain **one long-lived `MongoClient` tied to the application lifecycle**, acquire short-lived sessions per unit of work, pass the session to every command inside the transaction, and close sessions promptly. Never create a new `MongoClient` per HTTP request.

## 3. Transaction Support Depends on Topology

This is the core point of the lesson: **the exact same Java code calling `startTransaction()` can succeed against a replica set and fail against standalone MongoDB**.

| Topology | Supports Multi-Document Transactions? | Practical Implication |
|---|---|---|
| **Standalone `mongod`** | **No** | Supports single-document atomic commands; cannot test multi-document transactions on standalone |
| **Replica set** | **Yes**, with compatible server/driver/feature compatibility versions | Supports cross-document/collection transactions in the deployment; single-node replica set works for learning |
| **Sharded cluster via `mongos`** | **Yes**, on versions/features supporting distributed transactions | Enables cross-shard transactions at higher coordination, constraint, and latency cost |
| Managed MongoDB deployment | Depends on topology, version, service tier, and actual settings | Verify provider transaction support rather than assuming from product branding |

Historical support: multi-document transactions arrived in **MongoDB 4.0 for replica sets** and **MongoDB 4.2 for sharded clusters**. Specific limits and capabilities vary by server version and Feature Compatibility Version (FCV); consult documentation matching your exact version.

### 3.1. Standalone vs. Single-Node Replica Set

Both setups may run **a single `mongod` process**, yet their topologies differ:

```text
Standalone:
  mongod running without replica set enabled
  -> Does NOT support multi-document transactions.

Single-node replica set:
  mongod configured with replSetName
  replica set initialized (rs.initiate)
  -> Can practice transactions against replica-set topology.
```

**A single-node replica set is for learning, not high availability.** It still has only one primary data copy. Never equate "transactions work" with "tolerates node loss or meets production RPO."

### 3.2. Why Sharded Clusters Are More Complex

A transaction on a sharded cluster can span multiple shards. Drivers route commands through `mongos` routers and MongoDB coordinates distributed commit protocols. Coordination overhead, failure surface, and latency grow with the number of shards, documents, and duration.

For multi-tenant data, design **shard keys**, query filters, and aggregate boundaries so transactions target as few shards as possible when business logic allows. Still:

- Never assume all transactions are single-shard merely because one query filters by shard key.
- Never connect directly to individual shards thinking Java can span a transaction across them manually; always connect through supported cluster topology, typically `mongos`.
- Never assume administrative commands, collection/index creation, or shard-key changes are permitted inside arbitrary transactions; restrictions vary by server version, partitioning, and command type.

### 3.3. Replica Sets and the Primary Requirement

Standard MongoDB transactions must route reads under **`primary` read preference semantics**. Configuring a transaction to read from secondaries is generally unsupported. If your application uses `secondaryPreferred` for ordinary reads, **explicitly set primary read preference on the session/transaction or transactional path** instead of inheriting secondary settings.

MongoDB handles elections and replication automatically per topology. If a primary steps down mid-transaction, clients can encounter transient errors or indeterminate commit outcomes; handle these via transaction retries, `operationId` checks, and appropriate write concerns.

## 4. Inspecting Topology Before Assuming Transaction Support

Quick check in `mongosh`:

```javascript
db.adminCommand({ hello: 1 });
```

Response indicators:

| `hello` Field | Topology Hint |
|---|---|
| `setName` | Connected to a replica set member |
| `msg: "isdbgrid"` | Connected via a sharded cluster `mongos` router |
| Neither replica set nor `mongos` marker | Likely standalone; verify deployment configuration |

This provides an initial diagnostic signal, **not a complete readiness check**. Also verify cluster health, compatible server/driver versions, user privileges, FCV, and URI host resolution. Connecting straight to an individual shard member or custom proxy can yield incomplete topology context.

Diagnostic snippet in Java:

```java
import org.bson.Document;

Document hello = mongoClient
    .getDatabase("admin")
    .runCommand(new Document("hello", 1));

String replicaSetName = hello.getString("setName");
String message = hello.getString("msg");

if ("isdbgrid".equals(message)) {
    System.out.println("Connected through mongos");
} else if (replicaSetName != null) {
    System.out.println("Replica set detected");
} else {
    System.out.println("No replica set/mongos marker; inspect topology");
}
```

Use only **non-sensitive** topology markers for diagnostics; never print full server configs or URIs containing credentials. If user roles prohibit the command or connectivity fails, do not misclassify the failure as "standalone."

### 4.1. Setting Up a Local Learning Environment

Conceptual example for running MongoDB locally:

```bash
# Start mongod with replica set enabled locally.
mongod --dbpath /path/to/mongo-data --replSet rs0 --port 27017

# Connect with mongosh, then initialize if unconfigured.
mongosh --port 27017
```

Inside `mongosh`:

```javascript
rs.initiate();
rs.status();
```

Java applications can connect via an illustrative URI:

```text
mongodb://localhost:27017/?replicaSet=rs0
```

**Never run `rs.initiate()` repeatedly on an already-initialized replica set.** In Docker/Kubernetes, every hostname/port advertised in replica-set config must be **resolvable and reachable from the Java app**. If a replica set advertises `localhost` inside its container, a Java client in another container will fail to connect even though `mongosh` works inside that container. Configure proper network-reachable hostnames and verify discovery—never "fix" connectivity by disabling replica sets and expecting transactions to keep working.

Production environments also require authentication, TLS, secret management, monitoring, health checks, and backups. Never hardcode credentials in URIs or enable logs that expose usernames/passwords.

## 5. Scope and Semantics of MongoDB Transactions

A transaction can combine multiple supported CRUD operations across documents and collections **within the same MongoDB deployment**. Within supported limits, transactions:

- Read related documents and apply inserts, updates, or deletes.
- Ensure included changes commit atomically together or abort without exposing partial states.
- Detect storage/engine write conflicts, causing a transaction to abort and require retry.
- Support transaction-level read concern and write concern settings.

However, transactions **do not**:

- Prevent business logic bugs if the application fails to verify preconditions or invariants.
- Act as a global distributed lock across unrelated requests and external datastores.
- Deduplicate retried HTTP requests when a lost response causes a user to submit a brand-new call.
- Protect cluster resources from unbounded queries or long-running transactions.
- Guarantee exactly-once email delivery, payment charging, or broker publishing.

### 5.1. ACID Does Not Replace Business Constraint Design

Suppose two orders try to buy the last unit (`available = 1`) of product `p-42`. A buggy implementation reads `available = 1` in both transactions and then inserts two separate Orders **without conditionally updating the shared inventory record**. Both transactions insert distinct Order documents without conflicting on any shared write resource.

To prevent overselling, include a **conditional write guard**:

```javascript
db.inventory.updateOne(
  { _id: "p-42", available: { $gte: 1 } },
  { $inc: { available: -1 } }
);
```

Inside the transaction, if no document matches, treat it as **insufficient stock**, abort the transaction, and avoid inserting an Order. Logically, the conditional write guards the invariant, while the transaction binds stock deduction to order creation.

### 5.2. Setup Tasks Belonging Outside Transactions

Provision **collections, indexes, and validation rules beforehand**, outside order-processing paths. While MongoDB allows certain collection/index creations in transactions under specific versions and constraints, sharded clusters, catalog locks, and permissions impose limits. Never rely on "auto-creating indexes mid-transaction during an order."

Create supporting indexes for transactional filters and updates ahead of time:

```javascript
// Assuming each product has a unique _id.
db.inventory.createIndex({ tenantId: 1, sku: 1 }, { unique: true });

// Prevent one operation ID from creating duplicate outbox events of the same type.
db.outbox.createIndex(
  { tenantId: 1, operationId: 1 },
  { unique: true }
);
```

Design unique indexes around proper business scopes. If `_id` is an order ID without a tenant prefix, prevent cross-tenant collisions or use composite keys. Never accept client-supplied tenant IDs without authorization.

## 6. Lifecycle of `ClientSession` and Transactions in Java

Logical flow:

```text
1. Create a long-lived MongoClient connected to a valid topology.
2. Call startSession() for a task-scoped ClientSession.
3. Start the transaction with appropriate TransactionOptions.
4. Pass the same ClientSession to every command in the transaction.
5. Commit; on errors, classify abort, retry, vs. unknown commit outcome.
6. Close ClientSession via try-with-resources.
```

### 6.1. Pass `session` to **Every** Statement

A frequent bug:

```java
try (ClientSession session = mongoClient.startSession()) {
    session.startTransaction();
    orders.insertOne(session, orderDocument); // Inside transaction.
    outbox.insertOne(eventDocument);           // Forgot session!
    session.commitTransaction();
}
```

Here, `outbox.insertOne(eventDocument)` runs **outside the transaction**. If the transaction aborts, the outbox event still persists, falsely broadcasting "order created." Fixed version:

```java
try (ClientSession session = mongoClient.startSession()) {
    session.startTransaction();
    try {
        orders.insertOne(session, orderDocument);
        outbox.insertOne(session, eventDocument);
        session.commitTransaction();
    } catch (RuntimeException failure) {
        // Illustrates pre-commit abort only;
        // never treat a commit timeout as proven rollback.
        if (session.hasActiveTransaction()) {
            session.abortTransaction();
        }
        throw failure;
    }
}
```

This shows a **basic lifecycle** without full retry or unknown-commit policies. If `commitTransaction()` throws a network error, the commit might have succeeded; calling `abortTransaction()` afterward does not prove rollback. In production, prefer the `withTransaction` convenience API and reconcile ambiguous outcomes.

### 6.2. Never Run Concurrent Operations on One Session

A `ClientSession` represents a sequential transactional context. Never share one session across threads or HTTP requests, invoke `parallelStream()` against one session, or fire concurrent reactive streams inside one transaction expecting the driver to serialize them cleanly.

Keep this in mind in Java:

```java
// NEVER do this with a shared ClientSession.
productIds.parallelStream().forEach(id -> {
    inventory.updateOne(session, /* filter */, /* update */);
});
```

That is an **anti-pattern, not compilable production code**. Run operations sequentially inside the transaction when genuinely required, or redesign aggregates and single-document updates. Avoid long transactions updating thousands of independent documents.

### 6.3. Can One Session Run Multiple Sequential Transactions?

A session can execute **sequential** operations or transactions under supported APIs, with each transaction owning its own start and commit/abort lifecycle. Never start a new transaction while one is still active. Never store a session inside a singleton repository or serialize it across queues: sessions belong to driver/topology interaction, not long-lived business state.

## 7. Full Java Example: Inventory, Orders, and Outbox

Suppose `inventory`, `orders`, and `outbox` collections already exist. `inventory` stores:

```json
{
  "_id": "p-42",
  "tenantId": "tenant-7",
  "available": 5,
  "revision": 9
}
```

Each HTTP request supplies a deterministic `operationId` and `orderId` determined **before the transaction callback executes**, ensuring driver retries do not mint fresh IDs.

### 7.1. Service Method Using `withTransaction`

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.TransactionOptions;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

record PlaceOrderCommand(
    String tenantId,
    String productId,
    String orderId,
    String operationId
) {}

final class OutOfStockException extends RuntimeException {
    OutOfStockException() {
        super("Product unavailable");
    }
}

final class MongoOrderService {
    private final MongoClient client;
    private final MongoDatabase database;

    MongoOrderService(MongoClient client, MongoDatabase database) {
        this.client = client;
        this.database = database;
    }

    String placeOrder(PlaceOrderCommand command) {
        // command and caller authorization already validated upstream.
        MongoCollection<Document> inventory =
            database.getCollection("inventory");
        MongoCollection<Document> orders =
            database.getCollection("orders");
        MongoCollection<Document> outbox =
            database.getCollection("outbox");

        TransactionOptions options = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .readPreference(ReadPreference.primary())
            .build();

        try (ClientSession session = client.startSession()) {
            return session.withTransaction(() -> {
                UpdateResult reserved = inventory.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", command.productId()),
                        Filters.eq("tenantId", command.tenantId()),
                        Filters.gte("available", 1)),
                    Updates.combine(
                        Updates.inc("available", -1),
                        Updates.inc("revision", 1)));

                if (reserved.getMatchedCount() != 1) {
                    throw new OutOfStockException();
                }

                orders.insertOne(session, new Document()
                    .append("_id", command.orderId())
                    .append("tenantId", command.tenantId())
                    .append("productId", command.productId())
                    .append("status", "CREATED")
                    .append("operationId", command.operationId()));

                outbox.insertOne(session, new Document()
                    .append("_id", command.operationId())
                    .append("tenantId", command.tenantId())
                    .append("type", "OrderCreated")
                    .append("orderId", command.orderId())
                    .append("state", "NEW"));

                return command.orderId();
            }, options);
        }
    }
}
```

**Reading the example within its exact scope:**

- Every write passes `session`; all three mutations belong to the transaction on supported servers.
- If `reserved.getMatchedCount() != 1`, the callback throws a domain exception, preventing an Order from committing.
- Fixed `orderId`/`operationId` enables unique indexes to catch duplicate requests, though this snippet **does not yet implement full HTTP response replay** on duplicates or commit timeouts.
- `orders` and `outbox` need properly scoped unique keys/indexes. Here `_id` must be unique per collection; scope IDs with tenant prefixes to avoid cross-tenant collisions.
- `withTransaction` may **re-invoke the callback** on eligible transient errors; never generate fresh IDs, charge payments, send emails, or update Redis inside the callback.
- Hot products under heavy contention may experience write conflicts/aborts; measure latency and enforce bounded retries.

### 7.2. API Layer Responsibility Around Transactions

```text
HTTP request (tenant, operationId, payload)
    |
    v
Authenticate, validate fingerprint + idempotency
    |
    v
placeOrder() inside MongoDB transaction
    |
    +-- commit confirmed       --> return orderId, record receipt
    |
    +-- out of stock           --> return business error
    |
    +-- duplicate ID/key       --> read existing operation and compare
    |
    +-- timeout/commit unknown --> reconcile by operationId
```

To replay identical responses across HTTP retries, include a **receipt** (fingerprint, status, resource ID) inside the same transaction alongside the outbox event, or use a business record with a queryable unique `operationId`. Never mistake `MongoOrderService` above for a complete exactly-once payment system.

### 7.3. Verifying That Transactions Truly Abort

In integration tests against a replica set:

1. Seed `inventory.available = 0` for the product.
2. Invoke `placeOrder` and expect `OutOfStockException`.
3. Assert **no** new Order and **no** Outbox event exist for that operation.
4. Set `available = 1`, invoke with a fresh `operationId`, and verify both Order and Outbox appear together.
5. Replay with the same `operationId` and verify unique constraint/replay logic without deducting stock a second time.

When the second or third statement inside a transaction fails (e.g., duplicate key), **the first update must roll back**. If an outbox record still exists after an aborted transaction, check whether you forgot to pass `session` to one statement.

## 8. Read Concern, Write Concern, and Read Preference in Transactions

These three settings serve **three distinct roles**:

| Setting | Question Asked | Example |
|---|---|---|
| `readConcern` | Which versions of data may reads inside the transaction observe? | `SNAPSHOT` |
| `writeConcern` | What acknowledgement/durability is required for writes and commit? | `MAJORITY` |
| `readPreference` | Which replica member type receives reads? | `primary` inside transactions |

### 8.1. `SNAPSHOT` Read Concern

`ReadConcern.SNAPSHOT` provides a consistent snapshot view across supported operations in a transaction. When paired with an appropriate commit write concern (typically `majority`), snapshot data reflects majority-committed state per MongoDB semantics.

However:

- A snapshot **within one transaction** does not span two separate HTTP requests.
- Snapshot isolation alone does not eliminate all **write skew** or logical conflicts if two writers modify disjoint documents without a shared constraint.
- Querying a collection, ending the transaction, and opening a second transaction can observe newer state.
- Transactions do not align snapshots across MongoDB, Redis, Cassandra, or Neo4j.

### 8.2. `MAJORITY` Write Concern at Commit

For transactions, specify write concern on **`TransactionOptions`** rather than overriding individual statements inside the transaction expecting independent ACKs:

```java
TransactionOptions options = TransactionOptions.builder()
    .readConcern(ReadConcern.SNAPSHOT)
    .writeConcern(WriteConcern.MAJORITY)
    .readPreference(ReadPreference.primary())
    .build();
```

`majority` improves commit durability across replica-set failovers, yet it does not replace backups, idempotency, transaction error handling, or recovery from replicated accidental deletes. Exact semantics also involve topology, journaling, and server versions.

If choosing `w:1` or another commit concern, evaluate failover rollback risks carefully rather than assuming lower latency implies unconditional durability.

### 8.3. Causal Sessions Are Not Transactions

A logical session can provide **causally consistent operations** when configured properly, supporting guarantees such as read-your-writes. In MongoDB, causal guarantees typically pair `readConcern: "majority"` with `writeConcern: "majority"` per documented semantics.

This differs from snapshot isolation: **causal consistency does not freeze an entire dataset** and does not combine independent writes into an atomic multi-document transaction. Choose based on exact needs: observing your own prior write, reading a consistent snapshot across queries, or surviving crashes and region failures.

## 9. Transaction Errors and Retries: Not Ordinary CRUD Errors

In distributed deployments, a transaction exception can stem from:

- **Deterministic business errors:** out of stock, duplicate ID, constraint violation.
- **Data contention:** write conflicts or snapshot conflicts forcing abort and retry.
- **Transient infrastructure errors:** network resets, primary step-downs, elections, server selection failures.
- **Ambiguous commit results:** server may have committed while the response or ACK was lost.
- **Configuration/topology errors:** standalone server, missing permissions, unsupported transaction options, unhealthy cluster.

Each requires a distinct policy. **Never write `catch (Exception e) { retry(); }` everywhere.**

### 9.1. Two Special Error Labels

The MongoDB Driver attaches **error labels** to aid transaction error handling. Two key labels:

| Error Label | Conceptual Meaning | Handling |
|---|---|---|
| `TransientTransactionError` | Transient failure occurred during the transaction; transaction can be retried | Retry **the entire transaction** if idempotency, side effects, and timeout budgets permit |
| `UnknownTransactionCommitResult` | Outcome of the commit operation is uncertain | Retry **committing the same transaction** per driver protocol or reconcile by `operationId`; do not submit a fresh business command |

**Crucial distinction:** retrying the entire callback and retrying commit are **two different actions**. If commit succeeded and only the response dropped, re-running the callback as a brand-new order request can duplicate business effects if identity is not deterministic.

Inspecting labels in Java:

```java
import com.mongodb.MongoException;

void inspectTransactionFailure(MongoException error) {
    if (error.hasErrorLabel("UnknownTransactionCommitResult")) {
        // Do not assume transaction aborted.
        // Per driver protocol, retry commit or look up operationId.
    } else if (error.hasErrorLabel("TransientTransactionError")) {
        // Consider retrying full transaction within defined budget.
    } else {
        // Classify business, permission, schema, or system error.
    }
}
```

Error labels are **classification signals**, not blank checks for infinite retries. Follow driver/server docs for your exact version and handle exception wrapping cleanly in your Java stack.

### 9.2. What Does the `withTransaction` Convenience API Do?

In the Sync Java Driver, `ClientSession.withTransaction(...)` manages transaction lifecycles and retries eligible transient and unknown-commit errors per driver protocol. It prevents buggy hand-rolled retry loops, though **your callback may run multiple times**.

Therefore, callbacks must:

1. Execute only eligible MongoDB commands using **the same session**.
2. Avoid external side effects such as sending emails, calling HTTP payment APIs, or mutating Redis.
3. Keep business IDs and `operationId` **identical** across callback retries.
4. Throw exceptions to abort when business invariants fail; never swallow errors and return success.
5. Avoid reading unstable external state outside the transaction assuming it shares the snapshot.

Note carefully: `withTransaction` **does not** automatically make arbitrary callbacks end-to-end idempotent. If a callback mints a fresh timestamp or ID on each attempt, the final HTTP response may diverge from an earlier side effect. Pre-allocate command identity and deterministic payloads before entering the callback.

### 9.3. Manual Transactions When Explicit Control Is Required

Frameworks building custom transaction abstractions may invoke `startTransaction`, `commitTransaction`, and `abortTransaction` directly:

```text
BEGIN
  Execute statements with session.
  If pre-commit error -> abort per supported semantics.
  If TransientTransactionError -> retry full transaction with bounds.
  If commit throws UnknownTransactionCommitResult ->
      retry commit per protocol; do not assume failure.
  If commit acknowledged -> return result.
END
```

Never try to recover a lost or aborted session by firing `commitTransaction` on a fresh session. Commit retries belong to the active driver session/transaction; if the session is gone, query **`operationId`/receipt** to verify whether changes took effect.

### 9.4. Timeouts and Write Concerns Are Not "Proof of Rollback"

Suppose:

```text
T1  Java sends commitTransaction().
T2  MongoDB primary accepts commit.
T3  Response drops due to network reset.
T4  Java receives timeout.
```

At T4, the transaction may already be committed. **Never** open a new session, generate a new `orderId`, and re-execute the workflow as if no order existed. Proper design:

- Maintain a stable `operationId` per business command.
- Keep a unique key or receipt inside MongoDB.
- When commit outcome is unknown, query by `operationId` with an appropriate read consistency policy.
- If absent, do not jump to declaring failure during failovers or replica lag; apply bounded retry/reconciliation workflows and explicit deadlines.

**Transactions enforce database atomicity, whereas idempotency keys recognize one business intent across repeated HTTP retries.** The two complement each other.

### 9.5. Retry Budgets, Backoff, and Non-Retryable Errors

Practical policies enforce overall deadlines, attempt limits, and resource caps. Backoff with jitter works for classified transient errors, never endlessly:

| Situation | Should You Retry Transaction? | Rationale |
|---|---|---|
| `TransientTransactionError` | Yes, per protocol and budget | Temporary conflict or transient fault |
| `UnknownTransactionCommitResult` | Retry commit or verify outcome | Unknown whether commit succeeded |
| Out of stock | Never blindly with same request | Business precondition failed; state/input must change |
| Duplicate key on `operationId` | Never mint new `orderId` to bypass | Original request likely succeeded earlier |
| Standalone lacks transaction support | No | Topology/configuration must be fixed |
| Permission denied | No | Requires valid privileges, not retries |
| Schema/validation error | No | Bad input or code must be fixed |
| Exceeded transaction time/cache limits | Never infinitely | Shrink scope or redesign workflow |

If multi-step workflows take minutes, do not hold a MongoDB transaction open across HTTP timeouts—split into durable commands with IDs and asynchronous workflows.

## 10. Spring Data MongoDB and `@Transactional`

Spring Data MongoDB provides transaction abstractions, yet **never eliminates topology requirements**. An app using `MongoTemplate` or repositories still cannot run multi-document transactions on standalone MongoDB merely by adding `@Transactional`.

### 10.1. Configuring Transaction Manager (Imperative / Synchronous)

Spring Boot example with synchronous MongoDB driver:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
class MongoTransactionConfiguration {

    @Bean
    MongoTransactionManager mongoTransactionManager(
            MongoDatabaseFactory factory) {
        return new MongoTransactionManager(factory);
    }
}
```

With the transaction manager registered, Spring Data binds `ClientSession` to the transaction context so `MongoTemplate` operations participate together. Ensure all templates/repositories target **the same MongoDB transaction manager and deployment**.

Service example:

```java
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class SpringOrderService {
    private final MongoTemplate template;

    SpringOrderService(MongoTemplate template) {
        this.template = template;
    }

    @Transactional(transactionManager = "mongoTransactionManager")
    public String place(String tenantId, String productId,
                        String orderId, String operationId) {
        Query filter = Query.query(
            Criteria.where("_id").is(productId)
                .and("tenantId").is(tenantId)
                .and("available").gte(1));
        UpdateResult stock = template.updateFirst(
            filter, new Update().inc("available", -1),
            "inventory");

        if (stock.getMatchedCount() != 1) {
            throw new OutOfStockException();
        }

        template.insert(new Document("_id", orderId)
            .append("tenantId", tenantId)
            .append("status", "CREATED"), "orders");

        template.insert(new Document("_id", operationId)
            .append("orderId", orderId)
            .append("type", "OrderCreated"), "outbox");

        return orderId;
    }
}
```

This assumes `MongoTransactionManager` is configured, `place` is invoked through the Spring proxy, collections/indexes exist, and outer layers handle duplicates/timeouts. `OutOfStockException` is the runtime exception defined earlier; Spring transactions roll back by default when runtime exceptions cross the proxy boundary.

### 10.2. Pitfalls with Spring Transactions

- **Self-invocation:** a method inside the same bean calling another `@Transactional` method bypasses Spring's default proxy, skipping transaction creation.
- **Wrong transaction manager:** in multi-datasource apps, specify the MongoDB manager explicitly instead of defaulting to a JDBC manager.
- **Mixing raw driver with template:** calling raw `MongoClient` without retrieving Spring's bound session runs outside the transaction.
- **Swallowing exceptions:** catching failures and returning normally can commit incomplete business state.
- **Rollback rules:** checked exceptions and custom rollback rules behave differently from runtime exceptions; configure `rollbackFor` explicitly when needed.
- **Async/thread boundaries:** work spawned on another thread does not inherit the current thread-local imperative transaction context.
- **Cross-store calls:** MongoDB `@Transactional` never rolls back Redis, Cassandra, or Neo4j writes.

For outbox patterns, write event records via **the same template/database/transaction** and let a separate worker publish **after commit**. Never publish directly to a message broker mid-method expecting the broker to roll back if MongoDB aborts.

### 10.3. Reactive MongoDB Uses a Different Transaction Context

Reactive MongoDB apps use `ReactiveMongoTransactionManager` with `ReactiveMongoDatabaseFactory`. Session/transaction state flows through the **Reactor context** of the reactive pipeline rather than thread-local imperative bindings.

Conceptual configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.ReactiveMongoDatabaseFactory;
import org.springframework.data.mongodb.ReactiveMongoTransactionManager;

@Configuration
class ReactiveMongoTxConfiguration {
    @Bean
    ReactiveMongoTransactionManager reactiveMongoTransactionManager(
            ReactiveMongoDatabaseFactory factory) {
        return new ReactiveMongoTransactionManager(factory);
    }
}
```

When using the reactive stack:

- Never call `.subscribe()` mid-pipeline expecting detached streams to join the transaction.
- Never mix blocking/sync calls recklessly with reactive sessions.
- Never execute concurrent DB operations inside one MongoDB transaction/session where unsupported by the driver.
- Ensure publishers are actually subscribed inside the transaction boundary; unsubscribed publishers execute nothing.

**Pick one consistent execution model** per stack, test on a replica set, and verify commit/abort via actual database state.

## 11. Performance Trade-offs and Operational Limits

Multi-document transactions enforce cross-document invariants, yet **they are not free**. Potential impacts include:

- Holding snapshots and resources longer, raising memory/cache pressure and execution overhead.
- Higher write-conflict rates when concurrent requests update hot documents.
- Lock acquisition/waiting during operations, elevating tail latency.
- Distributed coordination costs when touching multiple shards in sharded clusters.
- Increased oplog/journal/commit volume, especially across many modified documents.
- Ambiguous outcomes on failover/timeout requiring lookup and retry machinery.

### 11.1. Keep Transactions Short and Bounded

MongoDB enforces **transaction lifetime limits** (such as `transactionLifetimeLimitSeconds`), cache-pressure caps, operation restrictions, and size limits. Exact defaults and limits depend on server version, topology, and managed service tiers; never assume "transactions can run for minutes."

Implementation guidelines:

1. Perform non-DB computations and validation **before** starting the transaction when safe.
2. Keep only operations requiring atomicity inside the transaction—never make HTTP calls or await user input.
3. Ensure filters/indexes are sharp so transactions never perform slow collection scans.
4. Minimize touched documents, collections, and shards through sound aggregate design.
5. Measure contention, latency, and retry behavior under real load—not just happy paths.

### 11.2. When Should You Avoid Multi-Document Transactions?

| Need | Alternative to Consider |
|---|---|
| Conditional counter/stock deduction on one document | Single atomic `updateOne` with `$inc` and filter |
| Appending event log without multi-aggregate synchronization | Insert with unique `operationId` |
| Updating multiple fields of one aggregate | Proper aggregate embedding and single-document update |
| Syncing external caches/read models | Outbox + idempotent consumers; MongoDB tx spans source + outbox only |
| Multi-minute workflows / external payment waits | State machines / Sagas / compensating workflows |
| Updating many unrelated tenants | Bounded controlled batches instead of one giant transaction |

These are design guidelines, not dogma against transactions. Whenever an invariant truly requires multiple documents to commit atomically and topology permits, transactions are the right tool.

## 12. Topology Checklist: From Local to Production

The same Java application needs environment-appropriate settings as it progresses:

| Item | Local Testing | Production Replica Set | Sharded Cluster |
|---|---|---|---|
| MongoDB topology | Use single-node replica set to test transactions | Multi-member replica set with voting majority | Connect via `mongos` or supported router endpoint |
| URI | Includes `replicaSet=rs0` and reachable host | Seed list/discovery, TLS/auth, exact `replicaSet` name | Router/discovery URI per deployment |
| Privileges | Granted roles on target collections | Least privilege, secret rotation | Scoped permissions across target namespaces/shards |
| Write concern | Verify logic and rollback semantics | Durability matched to SLA | Evaluate cross-shard commit costs and topology |
| Read concern | Test `SNAPSHOT` and post-commit visibility | Match consistency requirements | Check distributed transaction support and overhead |
| Indexes/filters | Small test set with representative indexes | Tuned for tenant, aggregate, and update filters | Evaluate shard-key targeting and shard fan-out |
| Retries | Test timeouts and transient errors | Test primary step-downs, conflicts, unknown commits | Test router/shard faults and coordinated commits |
| Backups/monitoring | Reproducible seed data | Backups, failover drills, RPO/RTO | Cluster-consistent backup and restore |

**Never check `rs.status()` alone and declare production-readiness.** A replica set can support transactions while still lacking TLS, advertising unresolvable hostnames, holding over-privileged accounts, having untested backups, or starving connection pools.

### 12.1. URI and Discovery Misconfigurations That Masquerade as "Transaction Bugs"

Common culprits:

- Replica set advertises Docker-internal hostname `mongo-1`, while host-run Java only resolves `localhost`.
- Java connects to an endpoint returning member addresses unresolvable from the client's network.
- TLS certificate SANs do not match discovered member hostnames.
- `replicaSet` name in the URI mismatches actual cluster config.
- Cluster is undergoing election or lacks an available primary.
- URI/config forces non-primary read preference onto a transactional flow.
- Driver version, MongoDB server version, or FCV lacks requested transaction features.

Separate **server selection timeouts**, **authentication failures**, **unsupported transaction errors**, and **business write conflicts**. All can surface externally as "order creation failed," yet each demands a different fix.

### 12.2. Checking Replica Set Health

In `mongosh` in an authorized environment:

```javascript
rs.status();
db.adminCommand({ hello: 1 });
```

Check which member is primary, whether secondaries are keeping up, whether elections are occurring, and whether clients can resolve discovered hosts. Never paste raw outputs containing sensitive details into public logs.

In sharded clusters, inspect router, shard health, and topology via appropriate operational commands; do not run replica-set member commands on `mongos` expecting `mongod`-member output.

## 13. Troubleshooting by Symptom

| Symptom | Likely Cause to Inspect | Remediation |
|---|---|---|
| Transaction number / transaction unsupported error | Running against standalone, or unsupported endpoint/config | Inspect `hello`, URI, replica set/sharded topology, and version; do not retry endlessly |
| Cannot locate primary | Election in progress, DNS/network/TLS issue, unhealthy topology | Fix routing and server selection; bounded transient retry |
| `MongoCommandException` permission error | User lacks privileges on target collection/database | Grant least-privilege role; do not map to 409 |
| `WriteConflict` / transient error | Concurrent transaction contention or snapshot conflict | Retry per error label and budget; measure contention |
| Transaction exceeded time/cache limit | Transaction held too long or touched too much data | Shrink scope, add indexes, redesign workflow |
| Duplicate key on `orders`/`outbox` | Reused `operationId` or bad data | Look up receipt/resource within scope and fingerprint; never mint fresh IDs |
| Commit timeout | Uncertain outcome | Use protocol commit retry / `operationId` lookup; avoid creating fresh records |
| Outbox persisted despite Order abort | Forgot to pass `session` or wrong transaction manager | Audit all statements in transaction and test abort |
| `@Transactional` does not roll back | Self-invocation via `this`, wrong manager, swallowed exception, or rollback rules | Verify Spring proxy, transaction boundary, and exception flow |
| Fast locally, slow in production | Distributed/sharded transactions, missing indexes, network RTT, hot documents | Inspect shard targeting, explain plans, metrics, transaction scope |

### 13.1. Classifying Errors Before Choosing HTTP Responses

For an order creation API:

```text
OUT_OF_STOCK       -> 409 or equivalent domain error code.
DUPLICATE_REQUEST  -> replay stored response for the same operation.
INVALID_INPUT      -> 400; caller must fix payload.
PERMISSION_DENIED   -> 403; never auto-retry.
TRANSIENT_DB_ERROR  -> bounded internal retry or 503 if budget exhausted.
UNKNOWN_COMMIT     -> inspect operationId; may return pending/status lookup.
```

Never expose stack traces, MongoDB connection URIs with credentials, sensitive documents, or internal topology in HTTP responses. Keep correlation IDs, `operationId`, and sanitized error categories in observability logs for incident response.

## 14. MongoDB Transactions in a Multi-Store NoSQL Architecture

Services in this module may combine MongoDB, Redis, Cassandra, and Neo4j for distinct read/write models. MongoDB transactions protect data **solely within the same supported MongoDB deployment**, never extending to external stores.

Proper boundary flow:

```mermaid
flowchart LR
    A[HTTP create order] --> B[Java + MongoDB transaction]
    B --> C[(MongoDB: order, inventory, outbox)]
    C --> D[Outbox relay]
    D --> E[Broker]
    E --> F[Redis: update/invalidate cache]
    E --> G[Cassandra: event read model]
    E --> H[Neo4j: graph projection]
```

Additional requirements:

1. **Outbox lives inside the MongoDB transaction** with the domain write so events never appear when transactions abort.
2. **Publishers can redeliver events.** Running post-commit cannot atomically commit both broker and MongoDB as a single local transaction; consumers must deduplicate.
3. **Redis/Cassandra/Neo4j have distinct write semantics.** Each consumer needs event IDs, revision checks, or store-specific idempotency.
4. **Derived projections can lag.** UIs may see the Order exists while cache/graph lags; define freshness contracts explicitly.
5. **Maintain reconciliation.** If consumers miss events, provide a path to rebuild projections from the authoritative source.

### 14.1. Anti-Pattern: Holding a Transaction Open While Calling External Services

```text
BEGIN MONGODB TRANSACTION
  UPDATE inventory
  INSERT order
  HTTP call payment provider     <-- May take seconds or time out
  PUBLISH to message broker      <-- Cannot roll back with MongoDB
COMMIT MONGODB TRANSACTION
```

If the payment gateway charges the card and MongoDB then aborts, the money is not automatically refunded. If the driver retries the callback, the payment charge could fire twice. Furthermore, holding transactions open across HTTP waits inflates timeouts, write conflicts, and resource holds.

A better design writes **command/state/outbox** inside the MongoDB transaction, then orchestrates payments and event publishing post-commit using deterministic payment attempt IDs, idempotent consumers, and compensating actions if needed.

### 14.2. Why Transactions Do Not Replace Idempotency

Suppose the first HTTP call commits Order `O1`, then the response drops. The client retries, code generates `O2`, and opens a **brand-new transaction**. Both transactions succeed cleanly unless unique business keys/`operationId` guards stop them.

Therefore, pair transactions with:

- A caller-preserved idempotency key across retries.
- Request fingerprinting scoped to tenant and operation.
- A receipt or unique resource/event ID written inside the transaction.
- Replay logic returning the original response when key and fingerprint match.
- Ambiguous-commit lookup so timeouts never spawn duplicate operations.

**Transaction = single-commit atomicity. Idempotency = ensuring a repeated request or message does not re-execute the same business intent.**

## 15. Testing Transactions on Representative Topologies

Do not run all tests on standalone MongoDB and ignore transactions. Maintain integration tests on a **replica set**, and if production uses sharding, test scenarios against a compatible **sharded cluster**.

### 15.1. Technical Test Matrix

| Test Case | Environment | Expected Result |
|---|---|---|
| Start transaction and write multiple collections | Standalone | Transaction unsupported error; classified as config failure |
| Write Order + Outbox and commit | Replica set | Both documents appear together after commit |
| Throw exception after Order insert, before Outbox | Replica set | Aborted Order does not remain |
| Omit `session` from Outbox insert | Replica set | Test proves Outbox leaks despite transaction abort |
| Two transactions race for last inventory unit | Replica set | Never accepts both Orders; stock stays non-negative |
| Same unique `operationId` submitted twice | Replica set | Only one business action; retry classified/replayed |
| Primary step-down mid-transaction | Multi-member replica set | Driver/app handles transient failure with safe retry |
| Network cut right after sending commit | Replica set/cluster test | Does not create fresh operation; reconciles unknown commit |
| Transaction spanning multiple shards | Sharded cluster | Observes latency and commit/retry behavior per topology |
| Transaction exceeding lifetime limit | Test environment | Aborts/times out per config; no partial commit left behind |
| Concurrent ops sharing one session | Code review / negative test | Disallowed unsupported session sharing |
| `@Transactional` wrong manager or self-invocation | Spring Data integration test | Catches transaction silently failing to engage |

### 15.2. Testing Lost Responses After Commit

A test can simulate:

```text
Attempt 1:
  requestId=R42, orderId=O42
  MongoDB commits Order + Outbox + Receipt
  HTTP response dropped; client times out

Attempt 2:
  client retries requestId=R42 with same fingerprint
  service reads committed Receipt/Order
  returns O42 without deducting stock again

Assertions:
  count(Orders for R42) = 1
  count(Outbox for R42) = 1
  available decremented by exactly 1
```

**Never assert HTTP 200/201 alone:** returning "success" for two requests that silently created two distinct Orders is a critical bug. Always assert database records and invariants.

### 15.3. Metrics to Observe

- Transaction commit, abort, retry counts, and duration.
- Latency distribution (p50/p95/p99) for transactional order paths.
- Write conflicts, duplicate keys, server-selection timeouts, primary elections.
- Frequency of `TransientTransactionError` and `UnknownTransactionCommitResult`.
- Connection pool wait times and number of MongoDB commands per transaction.
- Document/collection/shard fan-out and query index efficiency.
- Outbox backlog, publish/replay rates, and projection lag to Redis/Cassandra/Neo4j.

Never attach raw request IDs or full payloads as metric labels due to high cardinality and data-leakage risk. Use allowlisted route/operation names, error codes, and trace IDs per logging policies.

## 16. Common Misconceptions to Avoid

| Misconception | Why It Is Wrong | Accurate Understanding |
|---|---|---|
| "Having a `ClientSession` means I have a transaction" | Sessions can run non-transactional operations | Transactions must be started explicitly and commands must attach the session |
| "Standalone MongoDB supports multi-doc transactions because the driver has the API" | Java API does not alter server topology | Requires a supported replica set or sharded cluster |
| "A single node definitely cannot run transactions" | Single-node replica set differs from standalone | Replica-set configuration is the key prerequisite |
| "Only the first command in a transaction needs `session`" | Commands omitting `session` execute outside the transaction | Every statement must receive the same session or Spring tx context |
| "`withTransaction` executes its callback once" | Driver may retry the callback on transient faults | Keep callbacks free of external side effects and use stable IDs |
| "Commit timeout means rolled back" | Server may have committed while response dropped | Handle unknown results and reconcile via `operationId` |
| "`MAJORITY` means data can never be lost under any disaster" | ACK depends on fault model and does not replace backups | Combine write concern, journaling, replication, and DR |
| "Read concern SNAPSHOT freezes data across HTTP requests" | Snapshots are scoped to a single transaction | Long-lived snapshots require separate designs |
| "`@Transactional` always applies to any repository" | Transaction managers, proxies/contexts, and datasources differ | Verify `MongoTransactionManager` and boundaries |
| "Sharded transactions cost the same as single-node commands" | Cross-shard coordination and operational limits apply | Narrow scope and optimize shard targeting |
| "MongoDB transactions roll back Redis/Neo4j automatically" | They are separate storage engines | Use outbox, workflows, idempotency, and reconciliation |
| "MongoDB transactions prevent all lost updates/write skew" | Business rules and constraints must still be enforced | Guard invariants with conditional writes and unique keys |

## 17. Practice Exercises

### Exercise 1 — Identifying Topologies

Given three environments:

```text
Environment A: mongod running without replSetName
Environment B: mongod --replSet rs0 with rs.initiate() completed
Environment C: app connects to a sharded cluster via mongos
```

1. Which environments support MongoDB multi-document transactions?
2. Why can A and B both run a single process yet differ in support?
3. Inspect `hello` output to locate `setName` or `isdbgrid`.
4. If Java in another container cannot reach member hosts advertised by B, explain the hostname/discovery issue and fix.
5. If C spans multiple shards, what costs and operational constraints must be checked before production?

### Exercise 2 — Implementing a Java Transaction

Create a service with two collections:

```text
inventory(_id, tenantId, available)
orders(_id, tenantId, productId, operationId)
```

Requirements:

1. Using the same `ClientSession`, decrement `available` when `available >= 1` and insert an Order.
2. Configure `TransactionOptions` with `SNAPSHOT`, `MAJORITY`, and `primary`.
3. Throw an exception when out of stock so the transaction aborts.
4. Prove via integration test that no Order appears when inventory deduction fails.
5. Intentionally omit `session` from the insert call and observe how an abort can leave corrupt partial state.

### Exercise 3 — Primary Failover and Idempotency

Suppose a client sends `operationId=R42`, the transaction commits, and the response drops during an election:

1. Why must you never generate a new `orderId` and retry as a fresh request?
2. What distinguishes `TransientTransactionError` from `UnknownTransactionCommitResult`?
3. Design unique indexes or receipts so HTTP retries still return the original `orderId`.
4. Sketch a timeline showing a committed transaction whose client observes a timeout.
5. How should retries be bounded and measured to prevent hanging requests?

### Exercise 4 — Spring Data MongoDB

1. Declare a `MongoTransactionManager` bean backed by `MongoDatabaseFactory`.
2. Write a `@Transactional` method updating two collections via `MongoTemplate`.
3. Test self-invocation and mismatched transaction manager bugs.
4. Explain how imperative and reactive transaction contexts differ.
5. Explain why `@Transactional` on a service cannot roll back already-sent emails or updated Redis caches.

### Exercise 5 — Multi-Store Architecture

A Java app stores orders in MongoDB, caches status in Redis, logs audit events in Cassandra, and stores user–order edges in Neo4j.

1. Identify the authoritative source of truth for orders.
2. Design the MongoDB transaction writing Order, inventory, and Outbox.
3. Specify separate idempotency keys for HTTP requests and event consumers.
4. If the Outbox publisher redelivers the same message, how must Redis/Cassandra/Neo4j consumers handle it?
5. If MongoDB is restored to an earlier backup than projections, how should reconciliation proceed?

### Self-Check Questions

1. How does `ClientSession` differ from `ClientSession.startTransaction()`?
2. Why does standalone MongoDB lack multi-document transactions despite having single-document atomicity?
3. When is a single-node replica set useful, and why does it not provide high availability?
4. Why connect via `mongos` and pay attention to shard keys for sharded transactions?
5. If an `insertOne` forgets to pass `session`, does it roll back with the transaction?
6. Why must you never share one `ClientSession` across concurrent threads or requests?
7. What distinct purposes do `ReadConcern.SNAPSHOT`, `WriteConcern.MAJORITY`, and `ReadPreference.primary()` serve?
8. Why does a snapshot transaction not automatically eliminate every business concurrency conflict?
9. When can `withTransaction` re-run its callback, and which side effects must stay out of it?
10. What does a timeout after `commitTransaction` tell you, and what remains uncertain?
11. What configuration does Spring Data MongoDB need for `@Transactional` to manage MongoDB transactions?
12. Why must Outbox writes happen inside the MongoDB transaction while publishing and consumption use separate mechanisms?
13. Which metrics reveal overly long transactions or high contention?
14. In inventory management, when is a single atomic `updateOne` sufficient without needing a multi-document transaction?

**Takeaway:** `ClientSession` provides the MongoDB Java Driver session context; **transactions must be started explicitly, and every participating command must pass that same session**. Multi-document transactions require a supported MongoDB topology—a **replica set** or **sharded cluster**, never standalone. In Java, `withTransaction` manages commits, aborts, and eligible retries, yet callbacks can re-execute and commit timeouts can yield indeterminate outcomes. Choose read/write concerns and primary routing deliberately, keep transactions short, test on real topologies, guard invariants with conditional writes and unique keys, and combine **idempotency + outbox** when synchronizing downstream to Redis, Cassandra, or Neo4j.
