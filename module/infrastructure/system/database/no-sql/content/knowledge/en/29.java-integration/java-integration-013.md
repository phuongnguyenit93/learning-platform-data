# Transactions and Conditional Updates from the Data Access Layer

When writing Java code connecting to a **NoSQL Database**, a Repository method like `save()`, `updateOne()`, or `execute()` may look like a routine technical operation. Yet that is often where you decide whether a business invariant stays intact under concurrent requests. If two customers buy the last unit at once, two staff members approve the same order simultaneously, or two workers claim the same job, the **Data Access Layer (DAL)** must execute writes with **conditions checked atomically at the database** whenever correctness demands it.

For example:

~~~text
Inventory: available = 1

Request A reads available=1
Request B reads available=1
Request A wants to decrement by 1
Request B wants to decrement by 1
~~~

If Java simply performs `read()` followed by an unconditional `save(available - 1)`, both requests may believe checkout succeeded. A safer pattern is letting the database execute a **conditional decrement**:

~~~text
UPDATE inventory
IF available >= 1
THEN available = available - 1
~~~

For business workflows spanning multiple documents or data sources, you may need transactions, sagas, an outbox, or an appropriate aggregate model. This lesson belongs to the **Java Integration** chapter of **NoSQL Database**, focusing on how to express those guarantees across the Repository, Unit of Work, driver, and service layer.

Core topics include: single-document atomic operations; optimistic concurrency via version/ETag; multi-document transactions; isolation, snapshots, and write skew; DAL interfaces that avoid hiding engine semantics; MongoDB Java driver and Spring Data MongoDB; DynamoDB SDK v2; Cassandra lightweight transactions; Redis transactions/Lua; retry errors, unknown commits, idempotency, outbox, and concurrency testing.

> **Core principle:** Enforce business preconditions using commands **executed atomically at the authoritative source**, rather than relying on stale reads in Java memory.

## 1. Where Does the DAL Fit in a Java Architecture?

A typical system has these layers:

~~~mermaid
flowchart TD
    API["Controller / API"] --> App["Application Service"]
    App --> Domain["Domain Policy / Aggregate"]
    App --> Repo["Repository / DAL"]
    Repo --> Driver["NoSQL Java Driver"]
    Driver --> DB["Authoritative NoSQL database"]
    App --> Out["Outbox / Event dispatcher"]
~~~

The **Controller** accepts requests and authenticates context. The **Application Service** coordinates the use case and transaction scope. The **Domain Policy** defines invariants. The **DAL** maps those requirements into read/write conditions guaranteed by the driver and database.

For instance, `OrderService.placeOrder()` can invoke `inventoryRepository.reserveIfAvailable()` instead of reading `available` itself and calling `inventoryRepository.save()`.

A strong Repository offers more than CRUD; it provides **primitives aligned with invariants**.

## 2. Three Guarantee Levels to Distinguish

| Level | Guarantee Scope | Example |
|---|---|---|
| Atomic operation | A single database operation executed atomically within its supported boundary | Conditional update on one MongoDB document |
| Optimistic concurrency | Writes only if version/ETag or condition still matches | Compare-and-swap on `version` |
| Multi-item transaction | A group of reads/writes committed or aborted per engine contract | MongoDB multi-document transaction; DynamoDB TransactWriteItems |
| Cross-service workflow | Multiple independent sources lacking a single default atomic transaction | Order + Payment + Shipping via saga/outbox |

You cannot assume SQL-style transaction guarantees apply identically across all NoSQL engines. Verify **entity scope, isolation level, commit acknowledgment, limits, and topology** for each engine.

## 3. An Atomic Write Differs from Read-Then-Write

Error-prone approach:

~~~java
Inventory inventory = repository.findBySku(sku);
if (inventory.available() >= quantity) {
    repository.save(
        inventory.withAvailable(inventory.available() - quantity)
    );
}
~~~

Two Java threads can both observe `1` before either writes. `synchronized` protects only one JVM; across multiple API pods or workers, it fails to prevent race conditions system-wide.

Better design:

~~~java
ReservationResult result =
    inventoryRepository.reserveIfAvailable(tenantId, sku, quantity);
~~~

Underneath, the Repository issues an atomic conditional update against the authoritative store.

## 4. Invariants Must Be Expressed Precisely

Inventory example:

\[
available \ge 0
\]

A reservation for quantity `q` must preserve:

\[
available_{after}=available_{before}-q
\]

subject to:

\[
q > 0 \quad \text{and} \quad available_{before}\ge q
\]

`q > 0` is typically validated in the service/DAL before sending. `available >= q` must be **evaluated at write time** whenever concurrent writers may exist.

For Order state transitions:

~~~text
PENDING -> APPROVED
PENDING -> CANCELLED
APPROVED -> FULFILLED
~~~

A command might require `status == PENDING` and `version == expectedVersion`; if status already became CANCELLED, you must not keep retrying to force APPROVED.

## 5. Generic CRUD Is Often Insufficient

An interface like:

~~~java
interface GenericRepository<T> {
    T findById(String id);
    void save(T item);
}
~~~

obscures conditions, versions, commit outcomes, and affected record counts.

A domain-aligned DAL:

~~~java
interface InventoryRepository {
    ReserveOutcome reserveIfAvailable(
        String tenantId,
        String sku,
        long quantity,
        String operationId
    );
}
~~~

Outcomes should be explicitly classified:

- `RESERVED`: updated successfully.
- `INSUFFICIENT_STOCK`: business precondition not met.
- `NOT_FOUND`: no entity in scope.
- `ALREADY_APPLIED`: same operation ID was already executed.
- `CONFLICT_RETRYABLE`: state changed, though retry may be valid.
- `UNAVAILABLE` or `UNKNOWN_OUTCOME`: result cannot be confirmed.

Never flatten everything into `boolean` when callers must choose between retrying and rejecting.

## 6. Single-Document Atomicity in MongoDB

MongoDB guarantees atomicity for updates targeting **a single document** within its supported scope. For example:

~~~javascript
db.inventory.updateOne(
  {
    _id: "tenant-17#sku-A",
    available: { $gte: 2 }
  },
  {
    $inc: { available: -2 }
  }
);
~~~

If another request lowered `available` from 2 to 1 before this command runs, the filter `available >= 2` fails to match. The database does not perform an invalid subtraction.

This eliminates the **time-of-check-to-time-of-use race** without needing a multi-document transaction just to guard one field.

## 7. Java MongoDB: Conditional Update

MongoDB Java Sync Driver example:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

public final class MongoInventoryRepository {
    private final MongoCollection<Document> collection;

    public MongoInventoryRepository(
            MongoCollection<Document> collection) {
        this.collection = collection;
    }

    public boolean reserveIfAvailable(
            String tenantId, String sku, long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be > 0");
        }

        String key = tenantId + "#" + sku;
        UpdateResult result = collection.updateOne(
            and(
                eq("_id", key),
                gte("available", quantity)
            ),
            inc("available", -quantity)
        );

        return result.getMatchedCount() == 1;
    }
}
~~~

This snippet illustrates the driver API only; it omits idempotency/tenant authorization, timeouts, and distinguishing `NOT_FOUND` from `INSUFFICIENT_STOCK`.

Crucially, **the filter and update travel as a single operation**. Returning `false` means the condition did not match—**not automatically a network failure or retryable error**.

## 8. Why Do `matchedCount` and `modifiedCount` Differ?

Typical result counts:

- `matchedCount`: documents matching the filter.
- `modifiedCount`: documents actually mutated.

For instance, `$set: {status: "ACTIVE"}` on a document already ACTIVE matches without modifying. Never treat `modifiedCount == 0` alone as a conflict if an idempotent no-op is acceptable.

For a conditional decrement with positive quantity, `matchedCount == 1` indicates the filter matched. However, if write acknowledgment is not ensured or the command errored before returning a result, never assume the update failed.

## 9. `findOneAndUpdate` and Post-Write State

When you need the updated document back after an atomic mutation, MongoDB provides `findOneAndUpdate` with an option to return the post-update document.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

public Document reserveAndReturn(
        MongoCollection<Document> inventory,
        String key,
        long quantity) {

    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be > 0");
    }

    return inventory.findOneAndUpdate(
        and(
            eq("_id", key),
            gte("available", quantity)
        ),
        inc("available", -quantity),
        new FindOneAndUpdateOptions()
            .returnDocument(ReturnDocument.AFTER)
    );
}
~~~

If no document matches, the return value can be `null`. The caller must decide whether an extra read is warranted to distinguish missing items from insufficient stock; bear in mind that extra read is a separate operation that may see later state changes.

## 10. Optimistic Locking with `version`

Document:

~~~json
{
  "_id": "order-100",
  "tenantId": "t-17",
  "status": "PENDING",
  "version": 7
}
~~~

Two requests both read version 7. Both try transitioning the Order to another state. Only one succeeds if the DAL requires `version=7` in the filter and increments version during the write.

~~~javascript
db.orders.updateOne(
  {
    _id: "order-100",
    tenantId: "t-17",
    status: "PENDING",
    version: 7
  },
  {
    $set: { status: "APPROVED" },
    $inc: { version: 1 }
  }
);
~~~

Once the first request commits version 8, the second request targeting expectedVersion 7 fails to match.

**Version must increment atomically alongside the mutation**; updating version in a separate statement breaks the concurrency guard.

## 11. Java Repository with `expectedVersion`

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

public enum ApprovalOutcome {
    APPLIED, STATE_CHANGED
}

public ApprovalOutcome approve(
        MongoCollection<Document> orders,
        String tenantId,
        String orderId,
        long expectedVersion) {

    UpdateResult result = orders.updateOne(
        and(
            eq("_id", orderId),
            eq("tenantId", tenantId),
            eq("status", "PENDING"),
            eq("version", expectedVersion)
        ),
        combine(
            set("status", "APPROVED"),
            inc("version", 1)
        )
    );

    return result.getMatchedCount() == 1
        ? ApprovalOutcome.APPLIED
        : ApprovalOutcome.STATE_CHANGED;
}
~~~

This example intentionally folds missing documents, unauthorized scope, and state transitions into `STATE_CHANGED` to avoid drawing false conclusions from an unmatched filter. Production APIs can run follow-up logic to return precise codes without leaking another tenant’s resources.

## 12. What Happens When a CAS Update Fails?

Never blindly replace expectedVersion 7 with 8 and replay the previously computed values. The new version may reflect a new status, price, or permission change.

Workflow:

~~~text
Read Order(version=7, status=PENDING)
Try approve if version=7
CAS fails
Read current Order(version=8, status=CANCELLED)
Re-evaluate business rule
Return ORDER_NOT_APPROVABLE
~~~

If the current Order is still PENDING and only an unrelated field changed, policy may permit a retry; however, you must **re-read all decision dependencies**, not just the version number.

## 13. Reading Beforehand Does Not Replace CAS at Commit

Suppose Java calls:

~~~java
Order order = repository.findById(id);
if ("PENDING".equals(order.status())) {
    repository.setStatus(id, "APPROVED");
}
~~~

Between those two calls, another request can CANCEL the Order. Seeing a valid state on read does not guarantee it stays valid when writing.

Include `status=PENDING` / `expectedVersion` directly in the write filter. For multi-document invariants, use a transaction or a data model offering equivalent guarantees.

## 14. Existence / Uniqueness Conditions

Problem: each customer may redeem a coupon only once:

~~~text
Key = tenantId#campaignId#customerId
~~~

Instead of:

~~~text
Read if CouponUsage exists
If none -> Insert
~~~

use a **unique key** and database conditional insert / unique constraint. Two concurrent requests could both read “none” before either writes.

MongoDB example:

~~~javascript
db.couponUsages.createIndex(
  { tenantId: 1, campaignId: 1, customerId: 1 },
  { unique: true }
);
~~~

On sharded collections, verify unique index compatibility with the shard key in your deployed MongoDB version. Never assume every unique index acts globally across all sharding layouts.

## 15. Duplicate Key: Business Conflict or Retry?

When an insert hits a duplicate key:

- If the record belongs to **the same idempotency key** that already committed, return the prior outcome.
- If the key was already claimed by someone else (such as a username), return `USERNAME_TAKEN`.
- If the duplicate arises while retrying a transaction with an unknown outcome, **reconcile** first.
- Never loop endlessly retrying an insert with the same unique key expecting it to become available.

Technical error codes must map to domain outcomes rather than collapsing into one catch-all `DatabaseException`.

## 16. Multi-Document Transactions Need Clear Justification

Consider a checkout needing:

~~~text
1. Reserve Inventory
2. Record CouponUsage
3. Create Order
4. Append OutboxEvent
~~~

If invariants demand all four changes **commit together or abort together** and the database supports transactions across that scope, the application service can open a transaction.

~~~mermaid
flowchart TD
    Start["Checkout command"] --> Tx["Begin transaction"]
    Tx --> Read["Read current dependencies"]
    Read --> Check{"Business conditions valid?"}
    Check -->|"No"| Abort["Abort / rejection"]
    Check -->|"Yes"| Writes["Reserve, Order, CouponUsage, Outbox"]
    Writes --> Commit["Commit according to DB protocol"]
    Commit --> End["Return outcome"]
~~~

Never stretch database transactions across non-database side effects such as payment gateways, emails, or external message brokers unless backed by a specialized distributed protocol (seldom appropriate in basic DAL code).

## 17. Transaction Scope Belongs in the Application Service

Repositories handle queries and updates; services manage **use cases**.

~~~text
OrderService.checkout()
  -> begin transaction
  -> inventoryRepo.reserve(tx)
  -> couponRepo.consume(tx)
  -> orderRepo.insert(tx)
  -> outboxRepo.append(tx)
  -> commit
~~~

If each repository method opens and commits its own transaction, the overall flow **is no longer atomic**:

~~~text
inventoryRepo.reserve() commits
couponRepo.consume() commits
orderRepo.insert() fails
```

Then stock and coupons are deducted while no Order exists. Coordinate a shared transaction context or switch to a workflow with compensation.

## 18. Unit of Work Is an Abstraction with Limits

A DAL may define:

~~~java
interface UnitOfWork {
    <T> T inTransaction(TransactionalWork<T> work);
}

@FunctionalInterface
interface TransactionalWork<T> {
    T execute(TransactionContext context);
}
~~~

Its actual behavior depends on implementation:

- MongoDB: `ClientSession` with a transaction.
- Another engine: transaction APIs with different limits.
- Standalone Redis `MULTI` is not equivalent to a snapshot-isolated multi-document transaction.
- Cassandra LWT only gives conditional semantics within its supported scope.
- A service calling two independent databases **cannot** be made atomic merely by an interface named `UnitOfWork`.

**Abstractions must reflect real guarantees**; never disguise differences in isolation and commit behavior.

## 19. Java MongoDB: Multi-Document Transaction

MongoDB Sync Driver example using `ClientSession` and `withTransaction`:

~~~java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.TransactionOptions;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

public final class CheckoutStore {
    private final MongoClient client;
    private final MongoCollection<Document> inventory;
    private final MongoCollection<Document> orders;
    private final MongoCollection<Document> outbox;

    public CheckoutStore(
            MongoClient client,
            MongoCollection<Document> inventory,
            MongoCollection<Document> orders,
            MongoCollection<Document> outbox) {
        this.client = client;
        this.inventory = inventory;
        this.orders = orders;
        this.outbox = outbox;
    }

    public String checkout(
            String tenantId, String sku,
            String orderId, String operationId) {

        TransactionOptions options = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .readPreference(ReadPreference.primary())
            .build();

        try (ClientSession session = client.startSession()) {
            return session.withTransaction(() -> {
                var reserve = inventory.updateOne(
                    session,
                    and(
                        eq("_id", tenantId + "#" + sku),
                        gte("available", 1)
                    ),
                    inc("available", -1)
                );

                if (reserve.getMatchedCount() != 1) {
                    throw new InsufficientStockException();
                }

                orders.insertOne(session, new Document()
                    .append("_id", orderId)
                    .append("tenantId", tenantId)
                    .append("sku", sku)
                    .append("operationId", operationId)
                    .append("status", "PENDING"));

                outbox.insertOne(session, new Document()
                    .append("_id", "event#" + operationId)
                    .append("eventType", "OrderCreated")
                    .append("orderId", orderId));

                return orderId;
            }, options);
        }
    }
}
~~~

`InsufficientStockException` is a hypothetical domain exception that must be declared. The snippet omits full business checks, error mapping, unique indexes, read dependencies, timeouts, and driver-version specifics. **Do not copy it verbatim into production checkout.**

Key detail: the stock update, Order insert, and Outbox append all receive **the exact same transactional session**.

## 20. MongoDB Transactions Require Supported Deployments

Never assume multi-document transactions work on every deployment topology. Your MongoDB deployment and version must support transactions (e.g., a replica set or a qualifying sharded cluster).

Verify:

- Server and driver transaction support.
- Transaction lifetime and size limits.
- Read/write concerns.
- Read preference during transactions.
- Indexes and unique constraints.
- Shard targeting and cross-shard transaction overhead.
- Retryable error labels.
- Never run operations concurrently on the same `ClientSession` unless supported by the driver.
- Never hold transactions open across external HTTP API calls.

## 21. `withTransaction` Can Execute Its Callback Multiple Times

Driver helpers may automatically retry the callback on qualifying transient transaction errors. Thus:

~~~java
session.withTransaction(() -> {
    updateInventory(session);
    paymentGateway.charge(card, amount);
    emailService.sendReceipt(email);
    return orderId;
});
~~~

is dangerous. If the transaction aborts and retries, payment charges or emails may fire repeatedly while the database commits only one attempt.

Replace with:

~~~text
Transaction:
  validate
  reserve stock
  insert Order
  insert OutboxEvent
  commit

Worker after commit:
  dispatch OrderCreated
  process payment with stable idempotency key
  reconcile unknown external result
~~~

The outbox worker must also handle duplicate deliveries and crashes between send and ACK.

## 22. Read Sets Must Stay Inside the Retried Attempt

Wrong:

~~~text
price = readPriceOutsideTransaction()
coupon = readCouponOutsideTransaction()

retryTransaction(() -> {
    stock = readStock()
    total = price - coupon
    insertOrder(total)
})
~~~

If the transaction aborts and retries, stale `price`/`coupon` values persist. Whenever current pricing or quotas matter, re-read mutable state inside the proper consistency scope.

Better:

~~~text
retryTransaction(() -> {
    price = readPriceFromAuthority()
    coupon = readCouponFromAuthority()
    stock = readStockFromAuthority()
    validateAndCalculate()
    reserveAndCreateOrder()
})
~~~

If a price quote is immutable and still valid by contract, reusing it can work—provided validity and version are checked at commit time.

## 23. Transaction Isolation Is Not an Arbitrary Label

A transaction API must clarify:

- Which set of writes shares atomicity?
- Which snapshot do reads observe?
- Are dirty reads and non-repeatable reads prevented?
- Are predicates/phantoms protected?
- Is write skew permitted?
- How are write conflicts detected?
- Which regions serve reads and writes?
- How is recovery handled if a commit response is lost?

**Snapshot isolation does not equal serializable isolation.** Inspect engine guarantees and concrete workloads.

## 24. Write Skew: Reading Multiple Documents, Writing Different Ones

Rule: at least one doctor must stay on call.

~~~text
Doctor A: onCall=true
Doctor B: onCall=true

T1 reads A,B -> writes A=false
T2 reads A,B -> writes B=false
~~~

Because the two writes touch disjoint documents, some snapshot-isolation engines allow both commits, violating the invariant.

Safeguards:

- Serializable isolation where supported over the needed scope.
- A shared owner/counter document updated conditionally.
- An aggregate design placing the invariant inside one document.
- Another verified coordination protocol.

**Multi-document transactions do not automatically turn arbitrary predicate reads serializable.**

## 25. Phantoms and Absence Checks

Rule: a room cannot have overlapping bookings.

~~~text
T1 queries overlapping bookings -> none
T2 queries overlapping bookings -> none
T1 inserts booking A
T2 inserts booking B
~~~

If the database lacks predicate locking, both transactions commit. Reading “none” inside a transaction fails to prevent overlap if isolation permits write skew/phantoms.

You can model room-time slots using unique owner keys, write-time enforced constraints, or an explicit serialization mechanism—balancing slot granularity against span length.

## 26. Atomic Conditional Owner Document

For on-call doctors, maintain a shift policy document:

~~~json
{
  "_id": "hospital-17#on-call",
  "onCallCount": 2,
  "version": 11
}
~~~

When a doctor goes off call, the transaction decrements `onCallCount` conditioned on `onCallCount >= 2` while updating the doctor’s status document.

Both transactions now contend on the same policy document so the database detects the conflict. Bear in mind the policy document can become a **hot spot**, requiring throughput and partitioning evaluation.

## 27. MongoDB `@Version` in Spring Data

Spring Data MongoDB supports optimistic locking via `@Version` in qualifying usage patterns.

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("orders")
public class OrderDocument {
    @Id
    private String id;

    private String tenantId;
    private String status;

    @Version
    private Long version;

    // Project-specific constructors/getters/setters.
}
~~~

When using supported save methods, the framework includes the current version in the update condition and increments it. If the version mismatches, an optimistic locking exception is thrown.

Caveats:

- Not every custom `MongoTemplate.update...` automatically honors the `@Version` contract.
- Acknowledged writes are essential for detecting mismatches properly.
- Understand how entity mapping treats initial/`null` version values.
- Never blindly retry `save()` on a stale object without reloading and re-evaluating.
- Never treat `@Version` as a substitute for business predicates like `status == PENDING`.

## 28. Spring `@Transactional` and MongoDB

Illustrative service example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final InventoryRepository inventory;

    public OrderApplicationService(
            OrderRepository orders,
            InventoryRepository inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public void confirmOrder(String orderId) {
        OrderDocument order = orders.load(orderId);
        inventory.reserveFor(order);
        orders.markConfirmed(order);
    }
}
~~~

This is a Java/Spring skeleton that **does not compile verbatim** until Repository types and a transaction manager are declared.

More importantly, `@Transactional` **works only when Spring transaction infrastructure is properly configured for the datastore**, such as `MongoTransactionManager` on a supported MongoDB deployment. The annotation alone does not conjure distributed transactions spanning MongoDB, Redis, and a payment API.

## 29. Spring Transaction Proxies and Self-Invocation

In standard Spring proxy mechanics:

~~~java
public void outer() {
    innerTransactionalMethod();
}

@Transactional
public void innerTransactionalMethod() {
    // ...
}
~~~

Because the call is a **self-invocation** within the same bean instance, it may bypass the transaction proxy, causing the annotation not to take effect as expected. Understand Spring proxy/AOP mechanics, transaction managers, exception rollback rules, and reactive transaction contexts.

Never assume “method has the annotation” guarantees every nested operation runs inside a real transaction. Write tests proving actual commit and rollback behavior.

## 30. Passing Transaction Context into Repositories

A DAL can adopt:

1. **Explicit context:** Repositories accept `ClientSession`/transaction context and pass it to every operation.
2. **Framework-bound context:** Repositories/Templates pull the active session from the transaction manager/context.
3. **Application-level Unit of Work:** A wrapper coordinates work, provided it maps strictly to real engine scope.

With explicit MongoDB sessions, forgetting to forward the session on one query is an easy bug:

~~~java
orders.insertOne(session, order);
audit.insertOne(auditEvent); // Missing session!
~~~

When the audit write falls outside the session, commit/abort leaves it unaffected. Enforce consistent signatures and write rollback tests to catch calls escaping transaction boundaries.

## 31. Repositories Must Not Hide Non-Atomic Fallbacks

An interface:

~~~java
interface WalletRepository {
    void transfer(String from, String to, long amount);
}
~~~

whose implementation executes:

~~~text
debit(from)
credit(to)
```

without a transaction or ledger protocol creates the false impression that transfers are atomic.

Better alternatives:

- Explicitly declare the supported transaction scope.
- Execute the transfer inside an engine transaction covering that scope.
- Or implement double-entry ledger / booking workflows with explicit state machines and recovery.
- Return `PENDING` when external or multi-source workflows have not completed.

Method names are not guarantees.

## 32. DynamoDB: Conditional `UpdateItem`

DynamoDB supports conditional writes. An update can deduct stock only when version and available count match.

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;
import java.util.Map;

public boolean reserve(
        DynamoDbClient client,
        String pk,
        String sk,
        long quantity,
        long expectedVersion) {

    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be > 0");
    }

    UpdateItemRequest request = UpdateItemRequest.builder()
        .tableName("Inventory")
        .key(Map.of(
            "pk", AttributeValue.fromS(pk),
            "sk", AttributeValue.fromS(sk)
        ))
        .updateExpression(
            "SET available = available - :q, "
          + "version = version + :one"
        )
        .conditionExpression(
            "attribute_exists(pk) AND available >= :q "
          + "AND version = :v"
        )
        .expressionAttributeValues(Map.of(
            ":q", AttributeValue.fromN(Long.toString(quantity)),
            ":one", AttributeValue.fromN("1"),
            ":v", AttributeValue.fromN(Long.toString(expectedVersion))
        ))
        .build();

    try {
        client.updateItem(request);
        return true;
    } catch (ConditionalCheckFailedException ex) {
        return false;
    }
}
~~~

This AWS SDK for Java v2 example assumes a table with keys `pk` + `sk` and initialized numeric attributes. Never fold network timeouts into `false`; transport and throttling exceptions must map to separate outcomes.

## 33. `ConditionExpression` Enforces Invariants

A prior `GetItem` is insufficient because data can change immediately after. `ConditionExpression` evaluates preconditions **atomically per DynamoDB write semantics**.

Useful patterns:

- `attribute_not_exists(pk)` for conditional creation by key.
- `version = :expected` for optimistic concurrency.
- `available >= :q` to forbid negative stock.
- `status = :pending` to protect state transitions.
- Timestamp/lease generation checks when properly modeled.

Do not leave critical conditions outside the write and trust prior GET results. Every invariant essential to correctness belongs at the write boundary.

## 34. DynamoDB: `TransactWriteItems`

Multi-item workflows can use `TransactWriteItems` combining Put, Update, Delete, and ConditionCheck actions within API bounds.

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;
import java.util.List;
import java.util.Map;

public void createOrderAtomically(
        DynamoDbClient client,
        String operationId,
        String orderPk,
        String orderSk) {

    Put orderPut = Put.builder()
        .tableName("Orders")
        .item(Map.of(
            "pk", AttributeValue.fromS(orderPk),
            "sk", AttributeValue.fromS(orderSk),
            "status", AttributeValue.fromS("PENDING")
        ))
        .conditionExpression("attribute_not_exists(pk)")
        .build();

    TransactWriteItemsRequest request =
        TransactWriteItemsRequest.builder()
            .clientRequestToken(operationId)
            .transactItems(
                TransactWriteItem.builder().put(orderPut).build()
            )
            .build();

    client.transactWriteItems(request);
}
~~~

This snippet uses a single Put merely to show transaction API shape—**not a complete multi-item checkout**. Real flows add transactional Inventory, Coupon, Idempotency, and Outbox actions respecting API limits, item ownership, and key design.

**DynamoDB forbids targeting the same item twice inside one `TransactWriteItems` request**; avoid pairing a separate `ConditionCheck` and `Update` on the identical item. Place the condition directly inside the Update or Put action instead.

## 35. DynamoDB Client Request Tokens Do Not Replace Business Idempotency

`clientRequestToken` provides idempotency for `TransactWriteItems` within **the service’s documented window and semantics**. Never treat it as infinite exactly-once proof.

If the same token is reused with a changed payload inside the idempotency window, the service returns a mismatch error per API rules. Business-layer idempotency keys should be:

- Stable per business intent.
- Namespaced by tenant and operation.
- Paired with a payload hash to detect cross-payload reuse.
- Durably mapped from key to outcome.
- Retained long enough to cover business retry/offline windows.
- Free of sensitive data.

## 36. DynamoDB Transaction Cancellations Must Be Classified

A transaction can be cancelled due to:

- Transaction conflict.
- Condition failure.
- Validation or schema error.
- Capacity/throttling.
- API limits or constraints.
- Region/table/index misconfiguration.

Never treat every `TransactionCanceledException` as “always retry”. When `available >= 1` fails, that may mean **SOLD_OUT**, not a transient fault.

Depending on SDK and service details, cancellation reasons aid investigation; handle structured codes per contract rather than free-text error parsing.

## 37. DynamoDB Read Consistency and GSIs

DynamoDB offers strong/consistent read options on supported base-table APIs, yet **GSIs do not support strongly consistent reads** like base tables.

If an application queries a GSI to find an item and writes back blindly, the GSI read may be stale. Use authoritative keys and source-side conditional writes whenever invariants matter.

Global Tables follow deployment-specific replication and conflict semantics; a single-region transaction does not automatically serialize globally across all regions.

## 38. Cassandra: LWT Instead of Arbitrary Transactions

Cassandra provides Lightweight Transactions (LWT) with conditional clauses like `IF version = ?` or `IF NOT EXISTS` within supported scope.

CQL example:

~~~sql
UPDATE inventory
SET available = ?, version = ?
WHERE tenant_id = ?
  AND sku = ?
IF version = ?;
~~~

In Java:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.*;

public final class CassandraInventoryRepository {
    private final CqlSession session;
    private final PreparedStatement statement;

    public CassandraInventoryRepository(CqlSession session) {
        this.session = session;
        this.statement = session.prepare(
            "UPDATE inventory SET available=?, version=? "
          + "WHERE tenant_id=? AND sku=? IF version=?"
        );
    }

    public boolean compareAndSet(
            String tenantId,
            String sku,
            long newAvailable,
            long newVersion,
            long expectedVersion) {

        BoundStatement bound = statement.bind(
            newAvailable, newVersion,
            tenantId, sku, expectedVersion
        );

        ResultSet result = session.execute(bound);
        Row row = result.one();
        return row != null && row.getBoolean("[applied]");
    }
}
~~~

This driver 4.x-style example assumes reading state and **evaluating business conditions** beforehand, with schema-aligned CQL column types. A `[applied]=false` result is a **failed conditional check**, not automatically a network error.

## 39. Cassandra LWT Has Strict Scope Boundaries

Do not extrapolate from a Cassandra conditional update that the system supports arbitrary serializable transactions spanning multiple partitions.

Keep in mind:

- Partition key and Paxos/LWT scope.
- Consistency and serial consistency levels.
- Higher latency and cost of LWT compared to regular writes.
- Statement and batch limits.
- Retry behavior and duplicate commands.
- Single-row/partition conditions cannot enforce invariants spanning separate entities.

Transferring balances across two accounts in different partitions requires a ledger/workflow model or properly designed transactional infrastructure—never slap `IF` onto one row and call it cross-partition atomic.

## 40. Cassandra: Balance Preconditions Cannot Be Inferred from Stale Reads

Suppose:

~~~text
Read credits=10, version=7
Want debit 8 -> proposed credits=2, version=8
LWT IF version=7 fails
~~~

Wrong retry: keep `credits=2` and bump expected version to 8. Another transaction may have deducted 5 already, leaving only 5 credits.

Correct retry:

1. Read current state.
2. Recompute proposed values.
3. Check `credits >= debit`.
4. Issue conditional update against the new version.
5. Reject on business grounds if insufficient.

Where an invariant fits an atomic single-item primitive, prefer checking the condition at write time rather than fragile read–modify–write loops.

## 41. Redis `MULTI`/`EXEC` Is Not a General ACID Transaction

Redis `MULTI`/`EXEC` queues commands and executes them sequentially in one block per Redis semantics, yet **does not roll back prior commands like an SQL transaction when one command hits a runtime error**.

Never assume:

~~~text
MULTI
DECRBY wallet:A 100
INCRBY wallet:B 100
EXEC
```

shares the validation, durability, rollback, and failover guarantees of an ACID transactional database. To guard `wallet:A >= 100`, place the check inside an atomic script/function/command or use an authoritative transactional store.

In many architectures, Redis acts as a cache/queue helper; using it as a financial ledger demands careful durability and failover analysis.

## 42. Redis `WATCH`/`MULTI`/`EXEC` Is Optimistic Concurrency

Pattern:

~~~text
WATCH inventoryKey
GET inventoryKey
if value < requested:
    UNWATCH
    return SOLD_OUT

MULTI
DECRBY inventoryKey requested
EXEC
~~~

If another writer modifies the key before `EXEC`, the transaction is aborted. The client must **re-WATCH, re-GET, and recompute** within a bounded retry loop.

An `EXEC` aborted by `WATCH` is completely different from an `EXEC` that executed while the network response dropped.

## 43. Redis with Lettuce in Java

Synchronous Lettuce pseudo-code using a connection **not shared concurrently** across transactional threads:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisReservation {
    public boolean reserve(
            RedisClient client, String key, long quantity) {

        if (quantity <= 0) {
            throw new IllegalArgumentException();
        }

        try (StatefulRedisConnection<String, String> conn =
                 client.connect()) {
            RedisCommands<String, String> commands = conn.sync();

            for (int attempt = 1; attempt <= 3; attempt++) {
                commands.watch(key);
                String raw = commands.get(key);

                if (raw == null || Long.parseLong(raw) < quantity) {
                    commands.unwatch();
                    return false;
                }

                commands.multi();
                commands.decrby(key, quantity);
                TransactionResult result = commands.exec();

                if (!result.wasDiscarded()) {
                    return true;
                }

                // Backoff within deadline; next attempt re-WATCHes and re-GETs.
            }
            return false;
        }
    }
}
~~~

This example explains `WATCH` semantics only; production code must handle parse errors, network unknown outcomes, reconnects, Redis Cluster slot constraints, backoff, error classification, and proper connection pooling. Returning `false` after loop exhaustion should distinguish `RETRY_EXHAUSTED` from `SOLD_OUT`.

In Redis Cluster, multi-key operations generally must target the same hash slot; `WATCH/MULTI` is not a cross-slot distributed transaction.

## 44. Redis Lua/Functions for Single-Key Invariants

Atomic script:

~~~lua
local available = tonumber(redis.call('GET', KEYS[1]) or '0')
local qty = tonumber(ARGV[1])

if qty == nil or qty <= 0 then
  return redis.error_reply('INVALID_QUANTITY')
end

if available < qty then
  return 0
end

redis.call('DECRBY', KEYS[1], qty)
return 1
~~~

The script executes atomically on the Redis server per Redis execution semantics, eliminating the gap between `GET` and `DECRBY`.

Caveats:

- Execution atomicity does not guarantee durable survival across every failover.
- Slow Lua scripts block the Redis event loop.
- In Redis Cluster, keys must obey hash-slot constraints.
- External side effects remain outside the script.
- Retries after network timeouts still require idempotency since the script may already have run.

## 45. DAL Conditions Must Match Canonical Data Types

If the store persists `available` as a number yet a Java filter passes string `"5"`, comparisons can silently fail or misbehave.

Other hazards:

- BSON Long vs Integer vs Decimal128.
- DynamoDB Number transmitted as numeric strings.
- Cassandra bigint/decimal vs Java type mappings.
- Currency `amountMinor` and currency codes.
- Dates/UTC, TTLs, and server-side time.
- Missing vs `null` field semantics.
- Case normalization for usernames and emails.
- Tenant namespace prefixes.

A conditional write is only right when **schema, units, field types, and normalization** are right too.

## 46. Never Use Floating Point Arbitrarily for Money

For payments:

~~~text
priceMinor = 1290000
currency = VND
```

or use an engine/driver-supported decimal type with explicit rounding rules. Never compare exact monetary amounts with `double` or update balances using floating-point arithmetic prone to drift.

Java can compute money with `BigDecimal`, provided scale and currency align cleanly when serializing to BSON/NoSQL types. Conditional comparisons must use matching units.

## 47. Version Fields Need Clear Lifecycles

A `version` field works reliably when:

- Incremented on every relevant mutation.
- Written atomically with the data.
- Never reset arbitrarily during restores.
- Kept distinct from `schemaVersion` (`entityVersion` vs `schemaVersion`).
- Paired with `generation` if IDs can be reused.
- Never built from untrusted client timestamps as `expectedVersion`.
- Defined consistently across create, delete, and tombstone states.

If a document is deleted and recreated with the same ID, an earlier entity’s version does not automatically order cleanly against the new entity. Prefer non-reused IDs or explicit generations/epochs.

## 48. Predicate-Level Invariants Need More Than Single-Document CAS

Rule:

~~~text
Each customer may hold at most five ACTIVE bookings.
```

Running `SELECT COUNT` followed by insert races. Optimistic locking on the **new booking** cannot stop two requests from inserting two different bookings past the quota.

Possible approaches:

- A counter/owner document coordinating the quota.
- Unique/conditional slot tokens.
- Transactions sharing a common write-conflict record.
- Serializable predicate protection if supported by the engine.
- Serializing mutations via a per-customer/aggregate queue.
- Quota reservations with appropriate TTLs/fencing.

This is an **invariant modeling** challenge—you cannot solve it by sprinkling `@Version` on every entity and hoping for the best.

## 49. Unique Constraints and Sharding

A unique index in a sharded system may be constrained by shard-key prefixes or engine implementation. A globally unique `email` inside a collection sharded by `tenantId` demands clear uniqueness scoping:

- Unique email per tenant.
- Globally unique email across all tenants.
- Email/username normalization.
- Ownership of a global directory.
- Races between entity creation and uniqueness registration.

Never declare an index assuming the database enforces global uniqueness under every sharding topology. You may need an authoritative registry collection with a matching shard key.

## 50. Transaction or Saga?

Comparison:

| Scenario | Typically Appropriate Approach |
|---|---|
| Condition within one document | Atomic conditional update |
| Single-entity version CAS | Optimistic locking |
| Multiple documents in one transaction-capable DB | DB transaction |
| Multiple partitions on an engine supporting only single-partition conditionals | Redesign aggregate, ledger, or workflow |
| Write Order DB + charge Payment gateway | Saga / outbox / idempotency |
| Publish event after Order commit | Transactional outbox |
| Update cache / search projection | Eventual projection + reconciliation |
| Long-running workflow over minutes/hours | Durable state machine; never hold DB tx open |

**Never hold transactions open waiting on users or external APIs.** Keep transactions short and bounded to supported DB scope.

## 51. Idempotency Keys Are Business Contracts

Client retries after timeouts can resend identical intent repeatedly:

~~~text
POST /orders
Idempotency-Key: checkout-K100
```

If the first call committed while its response vanished, the service must not create a second Order.

Sample idempotency record:

~~~json
{
  "_id": "t-17#Checkout#checkout-K100",
  "requestHash": "canonical-request-digest",
  "status": "COMPLETED",
  "resourceId": "order-101",
  "resultCode": "CREATED"
}
~~~

Protect key uniqueness inside the authoritative scope, reject key reuse with mismatched payloads, and define retention plus response replay.

**Driver retries differ from client/queue retries.** Idempotency must be designed end-to-end, not delegated to a single SDK retry flag.

## 52. Unknown Commit Result Is Not Transaction Abort

Timeline:

~~~text
t0 Client sends COMMIT
t1 Database commits successfully
t2 Network drops response
t3 Java receives timeout
~~~

Java does not know whether the transaction committed. Opening a fresh transaction and re-executing the body risks duplicating business effects.

Use the driver’s commit retry mechanism where appropriate, or inspect the idempotency record and reconcile. In MongoDB, errors labeled `UnknownTransactionCommitResult` carry very different semantics from errors warranting **full transaction** retries.

Never grep error strings for `"timeout"` and assume “nothing wrote”.

## 53. Retryable Transaction Aborts Must Re-Run Decisions

Suppose a transaction reads:

~~~text
Inventory v10
Price v5
Coupon v3
~~~

and aborts on write conflict because Inventory changed. Proper retry steps:

1. Close/abort the old attempt per driver rules.
2. Start a fresh transaction/snapshot.
3. Re-read all **decision dependencies** that could have changed.
4. Recompute quantities, prices, discounts, permissions, and quotas.
5. Issue fresh conditional writes/transactions.
6. Commit.
7. On repeated conflict, apply backoff within the deadline.

Never replay only the final UPDATE carrying stale prices or coupons from an aborted attempt when current state is required.

## 54. Outcome Classification at the DAL

Outcome types:

~~~java
public sealed interface WriteOutcome
        permits Applied, BusinessRejected,
                RetryableConflict, UnknownOutcome,
                TemporarilyUnavailable {}

record Applied(String resourceId) implements WriteOutcome {}
record BusinessRejected(String reason) implements WriteOutcome {}
record RetryableConflict(String code) implements WriteOutcome {}
record UnknownOutcome(String operationId) implements WriteOutcome {}
record TemporarilyUnavailable(String code) implements WriteOutcome {}
~~~

This illustrative Java 17+ DTO set requires concrete driver/version mapping for:

- MongoDB duplicate keys, write conflicts, and transaction labels.
- DynamoDB conditional check failures, transaction cancellations, and throttling.
- Cassandra LWT `[applied]` results and timeouts.
- Redis `WATCH` aborts, `EXEC` failures, and transport uncertainty.

Never obscure the boundary between **business rejection** and **retryable transient failure**.

## 55. Reclassifying Conditional Mismatches via Follow-Up Reads

When a CAS fails to match:

~~~text
Expected status=PENDING, version=7
matchedCount=0
~~~

Reasons may include:

- Order does not exist.
- Order already became APPROVED under the same operation ID.
- Order was CANCELLED by another actor.
- Version increased while status stayed PENDING.
- Tenant scope mismatch.
- Another filter condition changed.

To return specific API outcomes, the DAL/service can re-read authoritative state—taking care **never to leak existence of another tenant’s records** through error messages. Remember any follow-up read can see further concurrent updates; it is diagnostic context, not a replacement for the atomic condition already evaluated.

## 56. Bounded Retries and Backoff

Retrying a hot document immediately fuels contention storms:

~~~text
Higher contention
  -> more transaction aborts
  -> more retries
  -> even higher contention
~~~

Apply exponential backoff with full jitter:

\[
delay_a = U(0,\min(maxDelay,baseDelay\cdot 2^{a-1}))
\]

where `a` is the attempt number and `U` samples uniformly over the interval. Bound by:

- `maxAttempts`.
- Total request deadline.
- Maximum backoff cap.
- Combined SDK and application attempts.
- Cancellation signals.
- Transaction lifetimes.
- Quote/lease expiration.
- Operation priority.

Never sleep for backoff **inside an open transaction**, holding locks/snapshots needlessly.

## 57. Multi-Layer Retries Multiply Load

Suppose:

~~~text
HTTP gateway retries 3
Application service retries 3
Driver retries 3
```

Combinatorially, a single business intent can generate numerous backend attempts, fueling storms.

Establish one unified retry policy aligned on deadlines, idempotency, and layer responsibilities. Do not disable driver retries blindly without understanding semantics, yet never let every layer independently retry everything three times.

## 58. Transactional Outbox

When a use case must write an Order and emit an event:

~~~text
Database transaction:
  Create Order
  Insert OutboxEvent(OrderCreated, stable eventId)
  Commit

Background dispatcher:
  Read Outbox event
  Send to message broker
  Mark dispatched (idempotent/retriable)
~~~

If the dispatcher crashes after publishing yet before marking success, the event will redeliver. Consumers must deduplicate idempotently.

Never publish events directly inside a transaction body without recovery: events could escape even if the transaction aborts, or the commit could succeed while publishing fails.

## 59. Sagas for External Side Effects Outside the Database

Example Order → Inventory → Payment flow:

~~~mermaid
flowchart TD
  A["Create Order PENDING"] --> B["Reserve inventory"]
  B --> C["Authorize payment"]
  C --> D{"Payment successful?"}
  D -->|"Yes"| E["Confirm Order"]
  D -->|"No"| F["Release reservation"]
  E --> G["Publish confirmed state"]
  F --> H["Mark failed / reconcile"]
~~~

Each step needs a stable operation ID, durable state, retry policy, and compensation where applicable. Never assume `@Transactional` on a Java method wraps remote HTTP APIs.

## 60. Conditional Deletes and Soft Deletes

Important deletes require conditions too:

~~~text
Delete Order only if status=DRAFT and version=7
```

Include `status="DRAFT"` and `version=7` directly in the delete/update filter. Soft deletes with tombstones/versions may be necessary if delayed events can arrive after deletion or asynchronous projections lag behind.

Avoid:

~~~text
Read Order as DRAFT
... time passes ...
deleteById(orderId)
```

because the Order may have transitioned to APPROVED right before deletion.

## 61. Conditional Upserts and Duplicate Keys

An upsert combining a non-key filter with a unique key can race between two writers. If the filter misses the current version, the upsert may attempt inserting a new document sharing `_id` and throw a duplicate-key error.

Never convert every duplicate-key error into infinite upsert retries. For create-only flows, use insert-if-absent/unique constraints and treat duplicates as domain outcomes; for updates, use CAS and re-reads.

## 62. Transaction Context and Tenant Scope

Repository methods should require tenant identity sourced from authenticated context:

~~~java
Optional<Order> findByTenantAndId(
    String trustedTenantId,
    String orderId
);
~~~

Conditional updates must retain the tenant predicate:

~~~text
WHERE tenantId = trustedTenant
AND orderId = requestedOrder
AND version = expectedVersion
```

Otherwise, colliding Order IDs across tenants can lead to cross-tenant corruption. Shard routing alone does not substitute for explicit authorization filters.

Namespace idempotency keys by tenant and operation type so distinct tenants never collide or read one another’s outcomes.

## 63. Read Concern, Read Preference, and Write Concern

For MongoDB:

- **Read preference:** which node types may serve reads.
- **Read concern:** isolation/durability level of returned data.
- **Write concern:** acknowledgment criteria for writes/commits.
- **Session/transaction options:** scoping read/write behavior together.
- **Retryable writes:** driver-supported protocol retries, not a substitute for business idempotency.

For DynamoDB:

- Read consistency varies by API, table, and index scope.
- Conditional writes execute under service semantics.
- Transaction APIs carry specific item/size caps.
- Global Tables require separate analysis of replication and conflict rules.

For Cassandra and Redis, terms like consistency, transaction, and atomicity carry engine-specific scopes.

**Never introduce a method named `saveStronglyConsistent()` without specifying exact engine settings.**

## 64. Durability Differs from Atomicity

An operation can execute atomically on a single node without guaranteeing survival across failovers under weaker acknowledgment or replication policies.

For example, a Redis atomic Lua script protects concurrent primary updates, yet persistence/replication still matter; MongoDB local acknowledgment differs from majority write concern; DynamoDB SDK success carries defined durability guarantees.

Any repository operation specification should answer:

1. Which fields/items share atomicity?
2. What isolation applies?
3. When is success acknowledged?
4. What durability holds after node crash?
5. On response timeout, is the outcome known?
6. Are idempotency and read-your-writes guaranteed?

## 65. Multi-Region Transactions Have Boundaries

If Orders live in Region A and Payment/Inventory live in Region B, opening a Java transaction against one database will not atomically commit across independent services or regions.

Evaluate:

- Source-of-truth region.
- Global Tables replication and conflict resolution.
- Active-active writes vs single-writer regions.
- Network partition behavior.
- Quorum/leader availability.
- Data residency rules.
- Sagas and compensation.
- Cross-region failover idempotency.

Never assume identically named tables/collections across two regions form one global atomic transaction.

## 66. Proper Connection Pool and Client Lifecycle in the DAL

Operational rule:

~~~text
Startup:
  create MongoClient / DynamoDbClient / CqlSession / Redis client
  initialize repositories

Per request:
  reuse client and pools
  create short-lived session/transaction as supported
  execute conditional operation
  classify outcome
  close session/resources

Shutdown:
  stop accepting requests
  drain work if possible
  close clients
~~~

Never instantiate a fresh client per update—that causes socket/TLS churn. Equally, never **share a single transaction session** concurrently across HTTP requests when the driver forbids it.

## 67. Async/Reactive Transaction Contexts

In asynchronous or reactive Java:

- Pass session/transaction context explicitly along future/reactive chains instead of assuming synchronous `ThreadLocal` propagation.
- Never block event-loop threads with `sleep` or retry backoff.
- Cancellation can fire between write and response, leaving an unknown outcome.
- Subscribing twice to a Publisher can execute side effects twice unless guarded.
- Configure reactive transaction managers/operators explicitly for true reactive drivers.

Changing a return type to `Mono<Void>` does not automatically carry over Spring’s imperative thread-bound transaction context.

## 68. Transaction Timeouts and Pool Saturation

Long transactions cause:

- Prolonged snapshot/lock/resource retention.
- Higher conflict probability.
- Longer connection pool acquisition waits.
- Elevated p95/p99 latency.
- Amplification of retries during failover.
- Heavy database pressure.

Mitigate by:

- Reading only needed fields with proper indexes.
- Keeping external API calls outside transactions.
- Minimizing documents touched per transaction.
- Using atomic single-document operations wherever sufficient.
- Keeping transactions short and bounded.
- Offloading heavy analytics to read models.
- Limiting concurrency on hot aggregates.

Never “solve” timeouts by setting transaction limits to infinity.

## 69. A Transaction Alone Does Not Guard External Locks

If a worker holds a Redis lease while updating MongoDB, guard against stale workers:

~~~text
Worker A acquires lease epoch 41
A pauses beyond TTL
Worker B acquires lease epoch 42
A wakes up and sends update
```

Without an owner/fencing-epoch check or version condition in the MongoDB write, A overwrites despite an expired lease. TTL expiration releases the lock entry, **it does not halt an already-running JVM thread**.

When relying on external leases, verify fencing tokens/epochs inside the authoritative write, or adopt an architecture enforcing invariants directly at the datastore.

## 70. Data Types and Timezones in Conditional Checks

A predicate `expiresAt > now` can misfire if one writer stores UTC while another constructs unnormalized local time, or relies on untrusted client clocks.

Standardize:

- Clock authority used.
- Timestamp precision.
- `Date` / `Instant` / BSON Date / CQL timestamp mapping.
- `NumberLong` vs `Integer` vs Decimal types.
- Meaning of missing vs `null` fields.
- Array/predicate comparison semantics.
- Timezone and daylight-saving handling.

Never pass timezone-less `LocalDateTime` values for absolute instants without explicit conversion rules.

## 71. Transaction Tests Must Exercise Concurrency

Sequential tests cannot prove overselling protection.

Example:

~~~text
Initial stock=1
Start request A and B concurrently
Both reserve quantity=1
Wait for outcomes

Assert:
  exactly one business reservation succeeds
  available never negative
  successful Order has one stock reservation
  loser receives SOLD_OUT/CONFLICT_BUSY
  no duplicate side effects
~~~

Run concurrency tests repeatedly under varied scheduling and fault injection, rather than asserting just one exception class.

## 72. Multi-Repository Rollback Tests

Essential test:

~~~text
Begin transaction
Reserve inventory
Insert Order
Intentionally fail before commit
Assert:
  Order not visible as committed
  Inventory reservation not committed
  Outbox event not committed
~~~

If Inventory remains decremented after rollback, one repository call **escaped the transaction scope**, or the engine does not provide the transaction semantics claimed by the abstraction.

## 73. Write-Skew Tests

Start with two doctors on call. Launch two concurrent transactions toggling opposite doctors off call.

Assert `onCallCount >= 1` always holds. If both commit despite each reading both doctors, **redesign invariant protection** or upgrade isolation—do not just tune retry limits.

## 74. Post-Commit Lost-Response Tests

Scenario:

~~~text
Database commits CreateOrder(operationId=K)
Network drops commit response
Client retries same K
~~~

Assert:

- Zero duplicate Orders created.
- Inventory reserved only once.
- Idempotency lookup returns the original Order ID.
- Outbox/consumer creates no duplicate payment intents.
- API surfaces `UNKNOWN_OUTCOME` properly when unresolved.

This complements optimistic conflict testing: transactions can commit cleanly while business actions still duplicate without idempotency.

## 75. Conditional Write Tests Under Failover

In an authorized staging/lab setup:

1. Start concurrent CAS attempts.
2. Trigger a legitimate node failover or step-down.
3. Verify outcomes classify accurately into success, retryable conflict, temporary unavailable, or unknown.
4. Confirm zero invariant violations.
5. Confirm zero infinite retry loops.
6. Verify sessions and pool connections drain cleanly.
7. Verify audit and correlation IDs.

Never run chaos or kill primaries in production without authorization and an approved plan.

## 76. DAL Observability Metrics

| Metric | Meaning |
|---|---|
| `conditionalWriteSuccess` | Condition-matched updates |
| `conditionalMismatch` | Unmatched updates |
| `businessRejectCount` | Invariant rejections |
| `optimisticConflictCount` | Version mismatches |
| `transactionAbortCount` | Transaction aborts |
| `retryableErrorRate` | Retryable transient errors |
| `unknownCommitCount` | Uncertain outcomes |
| `attemptsPerOperation` | Attempts per business intent |
| `idempotencyHitCount` | Duplicate requests served cached outcomes |
| `outboxBacklog` | Undispatched outbox events |
| `transactionDuration` | Open transaction lifetime |
| `poolCheckoutWait` | Connection borrow wait |
| `operationP95/P99Latency` | Tail latency |
| `invariantViolationCount` | Detected correctness violations |
| `hotKeyConflictRate` | Per-aggregate contention rate |

Look beyond raw throughput and exception counts. A system showing zero conflicts because it **skips concurrency checks** is far riskier than one reporting moderate conflicts with preserved invariants.

## 77. Tracing and Correlation

Sample structured operation log:

~~~json
{
  "tenantClass": "small",
  "operationType": "ReserveInventory",
  "operationId": "checkout-K100",
  "attemptNo": 2,
  "expectedVersion": 11,
  "resultCategory": "RETRYABLE_CONFLICT",
  "durationMs": 35
}
~~~

Never log payment card details, credentials, raw PII, or bloated full payloads. Avoid high-cardinality tenantId labels in time-series metrics; record granular IDs in secured traces and logs per policy.

## 78. Common Anti-Patterns

1. `findById` → recompute → `save` without CAS.
2. Protecting concurrency via `synchronized` inside a single JVM across scaled API pods.
3. Treating `matchedCount=0` as a transient database error.
4. Catching generic `Exception` and retrying endlessly.
5. Retrying entire transactions after an unknown commit outcome.
6. Sending emails or charging cards inside retryable transaction callbacks.
7. Letting every Repository method commit its own separate transaction.
8. Adding `@Transactional` with no configured transaction manager.
9. Assuming snapshot isolation prevents write skew like serializable isolation.
10. Using `@Version` while letting secondary update paths bypass version checks.
11. Checking quotas with count queries lacking atomic constraints.
12. Using Redis `MULTI` as a cross-slot transaction in Redis Cluster.
13. Assuming Cassandra LWT protects arbitrary multi-partition workflows.
14. Treating eventual GSI reads as authoritative authorization/concurrency checks.
15. Generating a fresh idempotency key on every retry of the same intent.
16. Updating version in a separate statement from the data.
17. Storing exact money in `double`.
18. Hiding distinct error categories behind a generic `boolean`.
19. Relying on lease TTLs without fencing stale owners on writes.
20. Skipping tests for lost responses after commit.

## 79. Exercise A — Single-Unit Inventory

Two Java requests attempt to buy the same item when `available=1`.

**Question:** Where must the precondition be enforced?

**Suggested solution:** Inside the database write primitive—for example, a filter `available >= 1` paired with an atomic decrement. A preceding GET is insufficient.

## 80. Exercise B — Version Mismatch

Order v7 is PENDING. Request A approves it and increments to v8. Request B from v7 tries to cancel.

**Question:** Should B simply set `expectedVersion = 8` and retry?

**Suggested solution:** No. B must re-read current state and re-evaluate transition rules rather than reusing a decision based on v7.

## 81. Exercise C — `matchedCount=0`

A MongoDB conditional update returns `matchedCount=0`.

**Question:** Is this definitely a network failure?

**Suggested solution:** No. The filter may miss because stock is exhausted, the entity is missing, tenant scope mismatches, or state/version changed. Network failures surface via separate exception paths.

## 82. Exercise D — Multiple Repository Calls

`OrderService` invokes `reserve()`, `insertOrder()`, and `appendOutbox()`, where each method commits independently.

**Question:** Is the use case atomic overall?

**Suggested solution:** No. You need one shared transaction context on a supporting engine or a workflow with explicit compensation.

## 83. Exercise E — Spring `@Transactional`

A Spring service annotates its method yet never configures `MongoTransactionManager`.

**Question:** Does the annotation automatically create MongoDB transactions?

**Suggested solution:** No. You need active transaction infrastructure and a transaction-capable deployment; self-invocation is another trap.

## 84. Exercise F — DynamoDB Condition Failed

Inventory has `available=0`, and `UpdateItem` requiring `available >= 1` raises `ConditionalCheckFailed`.

**Question:** Is retrying immediately 100 times appropriate?

**Suggested solution:** No. This likely signals `SOLD_OUT`, requiring a business rejection; only classified conflicts or transient faults warrant bounded retries.

## 85. Exercise G — Cassandra LWT

A client reads `credits=10, v7` and tries deducting 8. LWT `v7` fails; new state is `credits=5, v8`.

**Question:** Can it retry writing `credits=2` with expected `v8`?

**Suggested solution:** No. It must recompute from fresh state; `5 - 8` is negative, so reject the request.

## 86. Exercise H — Redis `WATCH`

Java runs `WATCH key`, `GET=2`, `MULTI DECRBY 1`, and `EXEC` aborts because the key mutated.

**Question:** What should the next attempt do?

**Suggested solution:** Re-WATCH and re-GET the key, re-evaluate preconditions, recompute the mutation, and retry within budget.

## 87. Exercise I — Redis `MULTI` and Rollback

One command inside `MULTI` encounters a runtime execution error.

**Question:** Can you assume prior commands roll back like an SQL transaction?

**Suggested solution:** No. Understand Redis `MULTI`/`EXEC` semantics and use atomic Lua scripts or appropriate commands instead.

## 88. Exercise J — Transaction Callback with Payment

A callback retries due to a write conflict after already invoking the payment gateway charge.

**Question:** What is the hazard and how do you fix it?

**Suggested solution:** Duplicate charge; move external calls to an outbox/saga with external idempotency keys rather than keeping non-idempotent external side effects inside a retryable callback.

## 89. Exercise K — Unknown Commit

Java sends `COMMIT` and times out.

**Question:** Did the transaction definitely abort?

**Suggested solution:** No. It may have committed; use driver commit-retry/reconciliation flows paired with stable idempotency keys.

## 90. Exercise L — Write Skew

Two transactions both read two doctors on call, then mark different doctors off call.

**Question:** Why can both commit under certain snapshot-isolation engines?

**Suggested solution:** They have no overlapping write-write target; enforce serializable isolation or share an owner/counter constraint.

## 91. Exercise M — Tenant Scope

Two tenants both happen to have `orderId=o100`. A DAL update filters solely by `orderId`.

**Question:** What is the bug?

**Suggested solution:** Cross-tenant data corruption risk. Include trusted tenant identity in keys and filters, independent of shard routing.

## 92. Exercise N — Idempotency TTL

A DynamoDB `clientRequestToken` expires after a bounded window, yet clients may retry days later.

**Question:** Is relying solely on the SDK token sufficient?

**Suggested solution:** No. Maintain a business-level idempotency record with matching retention.

## 93. Exercise O — Quota Predicate

Rule: max 5 bookings. Two concurrent transactions both read `count=4` and insert separate documents.

**Question:** Does `@Version` on the two newly inserted booking documents stop quota overflow?

**Suggested solution:** No. You need a shared authoritative counter/constraint or serializable predicate protection.

## 94. Exercise P — Single Document vs Transaction

You only need to decrement stock when available is sufficient.

**Question:** Is a multi-document transaction always better?

**Suggested solution:** No. An atomic conditional single-document update is usually simpler and lower overhead when the entire invariant resides in that document.

## 95. Exercise Q — Write Concern Metadata

A write is acknowledged on the primary without meeting the desired multi-node durability policy.

**Question:** Does update atomicity automatically guarantee survival across every failover?

**Suggested solution:** No. Atomicity, durability, and acknowledgment policy are distinct guarantees.

## 96. DAL Transaction / Conditional-Write Design Checklist

1. Which business invariants must hold?
2. Does each invariant reside within one document/item or across several?
3. Can an atomic conditional update replace read–modify–write?
4. Are quantities, currencies, types, and domain scopes validated?
5. Do Repository interfaces expose atomic operations explicitly?
6. Are `matchedCount=0` responses classified accurately?
7. Does `version` increment atomically without improper resets?
8. Is `expectedVersion` re-read before retrying?
9. Does the database enforce uniqueness within the intended tenant/global scope?
10. Are predicates, phantoms, and write skew accounted for?
11. Is transaction scope opened at the use case rather than per repository method?
12. Do all repository calls share the exact same session/transaction context?
13. Does `@Transactional` have proper transaction-manager and proxy wiring?
14. Does the engine support transactions on the current deployment topology?
15. Are isolation levels and read/write concerns explicitly chosen?
16. Can driver transaction callbacks re-execute?
17. Are external side effects kept out of retryable transaction bodies?
18. Are outboxes and idempotent consumers implemented?
19. Is there a dedicated reconciliation path for unknown commit outcomes?
20. Are idempotency keys stable per business intent?
21. Are DynamoDB conditional and `TransactWriteItems` scopes respected?
22. Is Cassandra LWT kept within its single-partition scope?
23. Are Redis `WATCH`/Lua/`MULTI` and Cluster hash slots properly honored?
24. Are retry budgets, backoff, jitter, and deadlines enforced?
25. Is contention on hot aggregates bounded?
26. Do repositories return typed business outcomes instead of opaque booleans/exceptions?
27. Do post-conflict re-reads use matching read consistency?
28. Are tenant authorization keys/filters present on every conditional write?
29. Do transaction/session/client lifecycles prevent leaks and pool exhaustion?
30. Are concurrency, rollbacks, phantom/write skew, failovers, and unknown commits tested?
31. Are conflicts, retries, idempotency hits, and invariant violations observed?

## 97. Sample DAL Contract Specification

~~~yaml
useCase: Checkout
owner: OrderApplicationService
sourceOfTruth:
  inventory: InventoryCollection
  orders: OrdersCollection
  couponUsage: CouponUsageCollection
transaction:
  engine: MongoDB
  scope:
    - inventory
    - order
    - couponUsage
    - outbox
  requiresSupportedDeployment: true
  reads:
    - inventoryAvailable
    - currentPriceOrValidQuote
    - couponEligibility
    - customerState
    - idempotencyRecord
  writes:
    - conditionalInventoryReserve
    - uniqueCouponUsageInsert
    - idempotentOrderInsert
    - outboxAppend
  onRetryableAbort: newAttemptAndReread
  onUnknownCommit: retryCommitOrReconcile
conditionalWrites:
  inventory: "available >= requestedQuantity"
  orderCreate: "orderId does not exist"
  couponUsage: "unique tenant-campaign-customer"
  idempotency: "unique tenant-operation-requestId"
externalSideEffects:
  payment: idempotentSagaStep
  email: outboxConsumer
retry:
  attempts: bounded
  deadline: bounded
  backoff: exponentialWithJitter
observability:
  - conditionalMismatch
  - transactionAbort
  - unknownCommit
  - idempotencyHit
  - outboxBacklog
  - p99Latency
tests:
  - concurrentLastItemCheckout
  - abortRollsBackAllWrites
  - droppedCommitResponse
  - duplicateIdempotencyRequest
  - priceChangesDuringRetry
  - quotaWriteSkew
~~~

This YAML is an **architectural specification**, not a drop-in Spring or MongoDB config file. Each condition must be implemented explicitly in DAL code and the target engine’s transaction APIs.

## 98. Conclusion

In Java NoSQL integrations, **the DAL does far more than convert objects into documents**. It translates domain concurrency and consistency rules into preconditions enforced directly by the database.

- For single-document invariants, prefer **atomic conditional updates**.
- Version-based updates require **CAS/optimistic locking** plus re-reads upon conflict.
- Multi-item writes that must commit together within one database can use **multi-document transactions** when supported by the engine and topology.
- **Snapshot isolation does not prevent all write skew or phantoms**; model constraints deliberately.
- Transaction callbacks can re-run, so never invoke payments or emails directly inside them.
- **Unknown commit outcomes** are not confirmed aborts: handle commit retries, reconciliation, and idempotency explicitly.
- MongoDB, DynamoDB, Cassandra, and Redis expose different guarantees; Repositories must reflect real boundaries rather than faking uniform ACID.
- Measure conflicts, unknown outcomes, pool pressure, and invariant violations—not just successful request counts.

> **A correct update checks its precondition right at the authoritative write point. A sound transaction has well-understood and empirically verified scope, isolation, commit, and retry semantics—not merely a Java method named `transaction`.**

When the DAL is designed around explicit invariants, versions, and typed outcomes, Java applications gain the flexibility of NoSQL data models while standing resilient against concurrent writers, failovers, and retries without silently corrupting business data.
