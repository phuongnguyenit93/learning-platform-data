# @Version and Optimistic Concurrency Control

## 1. The Problem: Two Users Editing the Same Order

Suppose a Java application has two users concurrently opening order `O-1024` in status `PENDING`. Staff A confirms payment; Staff B cancels the order based on the screen opened earlier. If both follow `findById → edit object → save` without concurrency control, one save can overwrite the other's change.

~~~text
T0  MongoDB: { _id:"O-1024", status:"PENDING" }
T1  A reads PENDING
T2  B reads PENDING
T3  A saves PAID
T4  B saves CANCELLED from stale snapshot
T5  MongoDB: CANCELLED; A's change was overwritten
~~~

This is a **lost update**. MongoDB guarantees atomicity for a single update operation on **one document**, yet that **does not prevent** a client from writing back a stale object after another client updated it.

Spring Data MongoDB provides **optimistic locking** via the **`@Version`** annotation. When a persisted entity is updated through version-aware APIs, Spring Data includes the read version in the write predicate. If the database document now has a different version, the operation is not applied as a silent overwrite.

This lesson belongs to the **Spring Data MongoDB** chapter in the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module teaches how Java accesses document, key–value, wide-column, and graph NoSQL stores including MongoDB, Redis, Cassandra, and Neo4j, while evaluating indexes, consistency, transactions, scaling, and error handling. This lesson focuses on **concurrency control in MongoDB** using repositories, templates, transactions, data versioning, and HTTP mapping; the other stores appear in caching/read-model and multi-store update scenarios.

**After this lesson, you will be able to** analyze lost updates, create entities with `@Version`, understand how `save` detects conflicts, write conditional updates with `MongoTemplate`, distinguish optimistic conflicts from not-found/timeouts, test two concurrent writers, and pick appropriate retry/transaction strategies.

## 2. Compare-and-Set (CAS) with Versions

Suppose the MongoDB document currently holds:

~~~javascript
{
  _id: "O-1024",
  status: "PENDING",
  version: NumberLong(7)
}
~~~

A version-conditioned update:

~~~javascript
db.orders.updateOne(
  { _id: "O-1024", version: NumberLong(7) },
  {
    $set: { status: "PAID" },
    $inc: { version: NumberLong(1) }
  }
)
~~~

Checking **version equals 7** and mutating **status + version** happen as a single atomic update on the **same document**. If request A wins, version becomes 8; request B sending expected version 7 will no longer match. Spring Data applies the same idea when saving `@Version` entities via supported APIs.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as MongoDB
    participant B as Request B
    A->>DB: Read Order
    DB-->>A: PENDING, v7
    B->>DB: Read Order
    DB-->>B: PENDING, v7
    A->>DB: Update WHERE version=7, set PAID, bump v8
    DB-->>A: APPLIED
    B->>DB: Update WHERE version=7, set CANCELLED
    DB-->>B: NOT_MATCHED
    Note over DB: Retains status PAID, v8
~~~

| Property | Plain Atomic Update | Version-Based Optimistic Locking |
|---|---|---|
| Is a single-document update atomic? | Yes, per MongoDB semantics | Relies on that atomicity |
| Rejects stale snapshots? | No, if filtering only by ID | Yes, if query retains expected version |
| Protects two documents simultaneously? | No | No |
| Protects state transition rules? | Not automatically | Not automatically |
| Forces all replicas/caches to show the new version immediately? | No | No |
| Prevents duplicate re-sent requests? | Not by default | Not by default |

Optimistic locking **is not a distributed lock** and does not hold a lock while a user keeps a form open. It detects conflicts **at write time**.

## 3. Right Annotation and Spring Data Version Rules

The annotation to use is **`org.springframework.data.annotation.Version`** from Spring Data Commons:

~~~java
import org.springframework.data.annotation.Version;
~~~

It **differs** from JPA's `jakarta.persistence.Version` and is not an annotation of `PojoCodecProvider` in the raw MongoDB Java Driver. Spring Data MongoDB uses the framework's mapping mechanism to handle versions on supported persistence operations.

### 3.1. When Saving an Existing Database Entity

1. Repository/template reads the entity including `id` and current version.
2. Application modifies valid properties.
3. Calling an optimistic-locking-aware `save` puts the read version into the update filter.
4. On match, the new data and incremented version are persisted.
5. On mismatch because the document changed, Spring Data can throw **`OptimisticLockingFailureException`** instead of silently overwriting.

For instance, reading version 7, saving to version 8, then attempting to save another version-7 copy fails. **Correctness also requires all other writers to maintain version**; a raw update bypassing version can break this mechanism.

### 3.2. Initial Version: Wrapper vs. Primitive

In Spring Data MongoDB, for common numeric version types:

| Java Type | Java Value When Unset | Initial Value on Insert |
|---|---|---|
| `Long` (wrapper) | `null` | `0` |
| `long` (primitive) | `0` | `1` |

`@Version Long version` is often more convenient when distinguishing new objects from already-persisted objects. Spring Data has rules determining whether an entity is new based on version/id; if code accidentally resets a wrapper version on an existing entity to `null`, the framework may treat it as **new**, leading to insert/duplicate-key errors instead of the conflict developers expected.

**Never manually assign versions** in controllers or business code. Version is storage metadata for concurrency control; it is neither a timestamp nor a system-wide sequence number.

## 4. Java Entity with `@Id` and `@Version`

~~~java
import java.util.Date;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "orders")
public class OrderDocument {
    @Id
    private String id;

    @Version
    private Long version;

    private String customerId;
    private String status;
    private Date updatedAt;

    public OrderDocument() {}

    public OrderDocument(String id, String customerId, String status) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public Date getUpdatedAt() { return updatedAt; }

    public void setStatus(String value) { status = value; }
    public void setCustomerId(String value) customerId = value; }
    public void setUpdatedAt(Date value) updatedAt = value; }
}
~~~

This is a **storage entity**, not necessarily a domain aggregate. `@Id` maps field `id` to BSON `_id`. `@Version` marks field `version` as the optimistic locking token. Omitting a public setter for version prevents application code from overriding version arbitrarily; Spring Data maps private fields directly.

**Do not confuse mapping stacks:** `MongoRepository<OrderDocument,String>` uses Spring Data MongoDB, whereas `MongoCollection<OrderDocument>` from the **MongoDB Java Sync Driver** uses `CodecRegistry/PojoCodecProvider`. The raw driver does not understand Spring Data's `@Version` behavior just because the class bears the annotation.

### 4.1. Domain Guards Remain the Application's Responsibility

Having `setStatus("PAID")` on an entity does not prove a status change is valid. If an order is already `CANCELLED`, a writer reading the fresh version and setting `PAID` would pass the version check. Protect all three:

- **Version guard:** state has not changed since reading.
- **Business guard:** only `PENDING → PAID` is allowed by business rules.
- **Authorization guard:** caller is permitted to update that order/tenant.

Version does not replace these conditions.

## 5. Using `MongoRepository` to Persist Versioned Entities

~~~java
import org.springframework.data.mongodb.repository.MongoRepository;

interface OrderRepository
    extends MongoRepository<OrderDocument, String> {
}
~~~

A service can read and save:

~~~java
import java.util.Date;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderDocument markPaid(String orderId) {
        OrderDocument current = orders.findById(orderId)
            .orElseThrow(() -> new IllegalArgumentException(
                "Order does not exist"
            ));

        if (!"PENDING".equals(current.getStatus())) {
            throw new IllegalStateException(
                "Invalid transition to PAID"
            );
        }

        current.setStatus("PAID");
        current.setUpdatedAt(new Date());
        return orders.save(current);
    }
}
~~~

If another writer bumps the version between `findById` and `save`, a `@Version`-aware save path rejects the stale snapshot instead of overwriting. The domain state in the example is validated **before** saving, while the version guard protects the window between read and write.

Distinguish outcomes:

- `findById` returns `Optional.empty()`: not found on current read path.
- Status is not `PENDING`: fails business guard.
- `save` raises optimistic conflict: snapshot is stale or document no longer matches.
- Access timeout/exception: **do not assume** it was not written; outcome may be indeterminate.

After a successful save, use the object returned by `save` in API responses rather than guessing the new version by manually mutating a Java snapshot.

## 6. Real Contention: One Winner, One Conflict

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Spring repository
    participant B as Worker B
    participant DB as MongoDB
    A->>R: findById(O-1024)
    R->>DB: FIND
    DB-->>A: v7 PENDING
    B->>R: findById(O-1024)
    R->>DB: FIND
    DB-->>B: v7 PENDING
    A->>R: save(PAID, v7)
    R->>DB: UPDATE expected version=7
    DB-->>A: APPLIED v8
    B->>R: save(CANCELLED, v7)
    R->>DB: UPDATE expected version=7
    DB-->>B: No matching version
    R-->>B: OptimisticLockingFailureException
~~~

This is an **expected conflict**, not evidence that MongoDB is broken. When a client makes an important decision like cancelling an order that was just paid, load the new state and re-evaluate business rules. Automatically overwriting the new version just to "retry until success" can destroy the valid decision of the earlier writer.

### 6.1. Optimistic Concurrency vs. Pessimistic Locking

| Approach | Conflict Handling Time | Trade-offs |
|---|---|---|
| Optimistic locking | At write time, via version | No long-held locks; can increase conflicts/retries on hot documents |
| Pessimistic locking/serialization | Before or during operation, via lock mechanism | Reduces collisions when coordinated properly, at higher wait/coordination cost |
| Server-side atomic operators | Applied directly on server | Suits increments/array pushes; still needs invariant guards |
| Multi-document transactions | When grouped changes must commit together | Higher overhead; isolation alone doesn't solve all business rules |

Never use Java `synchronized` as the primary solution across multiple service instances: JVM locks do not coordinate writers in other instances.

## 7. Optimistic Locking Exceptions and Outcome Classification

Spring Data typically surfaces conflicts via:

~~~java
import org.springframework.dao.OptimisticLockingFailureException;
~~~

| Outcome | Cause | Appropriate Handling |
|---|---|---|
| **APPLIED** | Conditional write succeeded | Return new version/state |
| **NOT_FOUND** | Authoritative read path cannot find ID | Usually HTTP 404 |
| **VERSION_CONFLICT** | Stale entity version attempted update | Usually HTTP 409 or 412 per contract |
| **INVALID_TRANSITION** | Order no longer in allowed state | Business rejection, no blind retry |
| **DUPLICATE_KEY** | Insert violated `_id`/unique index | Return conflict or idempotent replay if proven |
| **UNKNOWN_OUTCOME** | Timeout after command may have been sent | Reconcile by command ID/source |
| **STORE_UNAVAILABLE** | Connection, auth, TLS, driver errors | Report infrastructure error, not conflict |

**Never do:**

~~~java
try {
    return orders.save(order);
} catch (RuntimeException ex) {
    return null; // WRONG: swallows conflict, network, and codec errors alike.
}
~~~

An optimistic failure can happen because the document was **deleted** or its **version changed**. If the API must distinguish 404 from 409, re-read from the source under an appropriate read policy. Keep in mind data can mutate further between the failed write and the re-read: never treat the re-read as an atomic snapshot of the failed conflict moment.

## 8. Retrying Conflicts: Retry Only After Re-Reading and Re-Evaluating

Two classes of situations:

**Human/business decisions:** cancelling orders, capturing payments, changing permissions. On conflict, reload fresh data and verify whether the transition still applies. Never silently force the old intent onto the new version.

**Recomputable transformations:** updating non-permission metadata or recomputing metrics under clear contracts. **Bounded retries** can reload each attempt, recheck invariants, and avoid external side effects.

~~~text
attempt 1:
  current = repository.findById(orderId)
  validate business rules on current
  update current
  try save(current)
  catch OptimisticLockingFailureException:
    if remaining budget: retry from findById
    else: return CONFLICT
~~~

Calling `save` repeatedly on **the same snapshot and expected version** is not a valid retry; it simply wastes load because the stale version will keep failing.

### 8.1. Example: Retrying a Change Without External Side Effects

~~~java
import org.springframework.dao.OptimisticLockingFailureException;

final class OrderMetadataService {
    private final OrderRepository orders;

    OrderMetadataService(OrderRepository orders) {
        this.orders = orders;
    }

    OrderDocument updateCustomerLabel(
        String orderId, String newCustomerId
    ) {
        for (int attempt = 1; attempt <= 3; attempt++) {
            OrderDocument fresh = orders.findById(orderId)
                .orElseThrow(() ->
                    new IllegalArgumentException("Order not found")
                );

            // Mapping example only; real domains must verify permissions.
            fresh.setCustomerId(newCustomerId);
            try {
                return orders.save(fresh);
            } catch (OptimisticLockingFailureException conflict) {
                if (attempt == 3) {
                    throw conflict;
                }
                // Retry from findById, never reusing the stale entity.
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
~~~

For decision-sensitive data, recheck permissions and state rules on every attempt. Under high conflict rates, consider backoff/jitter, concurrency caps, or altering the update model. **Never send emails, process payments, or publish messages inside a retryable block** without idempotency.

## 9. `MongoTemplate`: Direct Updates Require Explicit Guards

`MongoTemplate` allows updating specific fields without reading/replacing whole entities. However, **an update by ID alone does not become CAS** simply because the entity class carries `@Version`.

| API | Effect | Risks to Understand |
|---|---|---|
| `save(entity)` | Persists entity with version semantics | Stale snapshots raise optimistic conflict |
| `updateFirst(query, update, type)` | Updates one document matching query | Must include expectedVersion in query for CAS |
| `updateMulti(query, update, type)` | Updates multiple matching documents | No whole-set transaction from annotations alone |
| `findAndModify(query, update, options, type)` | Updates one document and returns before/after | Guard, upsert, and version must all be right |
| Bulk operations | Batches operations for throughput | Check bulk version semantics separately; do not infer from save |
| Raw MongoDB Driver | Direct BSON/collection access | Unaware of Spring Data `@Version` |

Spring Data MongoDB documentation notes that for certain `Update` operations, a `@Version` property **can be incremented automatically** when **omitted from the Update**. That maintains metadata on those updates, yet **does not inject expectedVersion into arbitrary queries**. Verify exact API semantics and place explicit guards whenever protecting invariants.

### 9.1. CAS with `updateFirst`

~~~java
import com.mongodb.client.result.UpdateResult;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

final class OrderCasAdapter {
    private final MongoTemplate mongo;

    OrderCasAdapter(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    boolean pay(String id, long expectedVersion) {
        Query query = Query.query(
            Criteria.where("id").is(id)
                .and("version").is(expectedVersion)
                .and("status").is("PENDING")
        );
        Update change = new Update()
            .set("status", "PAID")
            .inc("version", 1L);

        UpdateResult result =
            mongo.updateFirst(query, change, OrderDocument.class);
        return result.getMatchedCount() == 1L;
    }
}
~~~

With Spring Data entity mapping, property `id` maps to BSON `_id`. Checking `id`, `version`, and `status` sits **inside the same update filter**. `.inc("version",1L)` bumps version explicitly without relying on auto-bump behavior when version is omitted.

`false` only means no document satisfied **all three** predicates at update time. It does not distinguish missing ID, version mismatch, or altered status.

### 9.2. Check-Then-Update Anti-Pattern

~~~java
OrderDocument current = mongo.findById(
    id, OrderDocument.class
);
if (current != null && "PENDING".equals(current.getStatus())) {
    mongo.updateFirst(
        Query.query(Criteria.where("id").is(id)),
        new Update().set("status", "PAID"),
        OrderDocument.class
    );
}
~~~

Between the read and the update, another request could cancel the order. The second command filters only by ID and can still set `PAID`; even if the framework bumps version, it **cannot fix the missing status and expectedVersion preconditions**. Put all guarded preconditions into the update query itself.

## 10. `findAndModify`: Returning New State from a Conditional Operation

When the API needs the new version **directly from the update command**, `findAndModify` eliminates a separate read:

~~~java
import org.springframework.data.mongodb.core.FindAndModifyOptions;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

final class OrderFindAndModifyAdapter {
    private final MongoTemplate mongo;

    OrderFindAndModifyAdapter(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    OrderDocument pay(String id, long expectedVersion) {
        Query query = Query.query(
            Criteria.where("id").is(id)
                .and("version").is(expectedVersion)
                .and("status").is("PENDING")
        );
        Update change = new Update()
            .set("status", "PAID")
            .inc("version", 1L);

        return mongo.findAndModify(
            query,
            change,
            FindAndModifyOptions.options().returnNew(true),
            OrderDocument.class
        );
    }
}
~~~

`returnNew(true)` requests the **post-update** document when matched. When unmatched, the result can be `null` (with upsert disabled). Never assume `null` guarantees NOT_FOUND; version or status may also have changed.

**Never enable `upsert(true)` on commands meant solely to transition existing orders.** When unmatched, upsert can attempt to insert a new document, violating payment semantics.

### 10.1. `matchedCount` Differs from `modifiedCount`

| Field | Interpretation |
|---|---|
| `matchedCount=1` | One document satisfied the filter |
| `matchedCount=0` | No document satisfied all preconditions |
| `modifiedCount=0` | Matched, though `$set` kept existing value; not necessarily NOT_FOUND |
| Driver/template exception | Must classify auth, timeout, codec, write concern, or transaction errors |

With CAS incrementing version, version changes when applied. Even so, application logic should follow the **command result contract** rather than assuming identical counter behavior across every write operation.

## 11. Deleting Versioned Entities: Not All Delete APIs Behave the Same

Scenario:

~~~text
T1  A reads Order v7 to delete
T2  B updates and saves Order v8
T3  A requests deletion from snapshot v7
~~~

Per Spring Data MongoDB documentation, deleting a **versioned entity** via supported APIs checks the version and throws an optimistic locking exception if the document changed or was already deleted. **Deleting by ID/query** has different semantics.

| API | Important Note |
|---|---|
| `repository.delete(entity)` | Versioned entity delete path checks outcome/version per Spring Data |
| `repository.deleteById(id)` | Bypasses entity optimistic locking, deletes by ID |
| `MongoTemplate.remove(entity)` | Respects entity version in supported APIs |
| `MongoTemplate.remove(query, type)` | Relies solely on predicates you provide |
| Raw `collection.deleteOne(filter)` | Unaware of Spring annotations; must write version guard manually |

An explicit version-guarded delete:

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

static boolean deleteIfVersionMatches(
    MongoTemplate mongo, String id, long expectedVersion
) {
    Query query = Query.query(
        Criteria.where("id").is(id)
            .and("version").is(expectedVersion)
    );
    return mongo.remove(query, OrderDocument.class)
        .getDeletedCount() == 1L;
}
~~~

This is a **sample method placed inside a class**. `deletedCount=0` does not distinguish missing ID from version mismatch. For auditable data, **soft-delete with version/state guards** is often preferable to physical deletion.

## 12. Write Paths That Can Break Optimistic Locking

`@Version` is effective only when **all authoritative write paths** follow the same versioning rules:

| Write Path | Risk |
|---|---|
| `MongoRepository.save` | Version reset to `null` or incomplete business guards |
| `MongoTemplate.updateFirst` | Omitting expectedVersion from filter, silently overwriting newer decisions |
| `MongoTemplate.updateMulti` | Updates multiple documents without whole-set CAS |
| Bulk operations | Cannot assume `save`-style semantics are preserved |
| Raw Java Driver | Unaware of Spring `@Version` |
| `mongosh` migration scripts | Modify status without incrementing version |
| Sync/CDC jobs | Upsert stale data into the source without version checks |
| Another service writing directly to collection | Bypasses ownership, version, and authorization |

Example of a dangerous raw update:

~~~javascript
db.orders.updateOne(
  { _id: "O-1024" },
  { $set: { status: "CANCELLED" } }
)
~~~

It omits expectedVersion and **does not bump version**. If a Spring Data entity holding the old version subsequently saves, CAS may fail to realize someone already changed the status.

**Principle:** for fields sharing an invariant, use one of three approaches: versioned entity save, atomic update with `id + expectedVersion + business guard` and version increment, or a verified transactional/serialized strategy.

## 13. `@Version` and Multi-Document Transactions

A payment operation may need to update two collections:

- `orders`: order status, version, and related fields.
- `outbox`: `OrderPaid` event record for a relay process to publish to a broker **after commit**.

When both must commit together, use a **MongoDB transaction** with a supported topology and transaction manager. Version guards are still needed to reject competing writers on the same order; the transaction protects the **multi-document commit** boundary.

~~~mermaid
flowchart LR
    A["Java PayOrder"] --> T["MongoDB local transaction"]
    T --> O[("Order status + version")]
    T --> E[("Outbox OrderPaid")]
    E --> R["Post-commit relay"]
    R --> B["Broker"]
    B --> D[("Redis summary")]
    B --> C[("Cassandra timeline")]
    B --> G[("Neo4j graph projection")]
~~~

### 13.1. Example: `TransactionTemplate` with CAS and Outbox

~~~java
import com.mongodb.client.result.UpdateResult;
import java.util.Objects;
import org.bson.Document;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.transaction.support.TransactionTemplate;

record PayReceipt(String orderId, long version, String commandId) {}

final class MongoPayOrderHandler {
    private final MongoTemplate mongo;
    private final TransactionTemplate transactions;

    MongoPayOrderHandler(
        MongoTemplate mongo, TransactionTemplate transactions
    ) {
        this.mongo = mongo;
        this.transactions = transactions;
    }

    PayReceipt pay(
        String orderId, long expectedVersion, String commandId
    ) {
        return Objects.requireNonNull(transactions.execute(tx -> {
            Query guard = Query.query(
                Criteria.where("id").is(orderId)
                    .and("version").is(expectedVersion)
                    .and("status").is("PENDING")
            );

            Update change = new Update()
                .set("status", "PAID")
                .inc("version", 1L);

            UpdateResult updated = mongo.updateFirst(
                guard, change, OrderDocument.class
            );
            if (updated.getMatchedCount() != 1L) {
                throw new IllegalStateException(
                    "Order not found or precondition failed"
                );
            }

            long nextVersion = expectedVersion + 1;
            Document event = new Document("_id", commandId)
                .append("type", "OrderPaid")
                .append("aggregateId", orderId)
                .append("aggregateVersion", nextVersion)
                .append("payload", new Document("orderId", orderId)
                    .append("status", "PAID"));

            mongo.insert(event, "outbox");
            return new PayReceipt(
                orderId, nextVersion, commandId
            );
        }));
    }
}
~~~

This assumes `TransactionTemplate` uses the matching **`MongoTransactionManager`** for the same `MongoTemplate`, MongoDB supports transactions, and `commandId` is assigned upfront and **preserved across retries**. The unique `_id` on outbox blocks duplicate events with the same ID, yet if an already-processed command is resent, the application must look up **receipt/command state** to distinguish replay from another writer's conflict.

**Do not treat this snippet as a complete payment system:** it omits 404 vs. 409 classification, idempotency lookup, and authorization/tenant scoping. It demonstrates **two commands in one source transaction**; never put Redis, Cassandra, Neo4j, or payment providers inside a MongoDB transaction.

### 13.2. Transactions Do Not Prevent Every Anomaly

Optimistic locking catches contention on **one versioned aggregate**. A multi-document snapshot transaction must also design invariants spanning multiple records. For example, if two transactions both verify "at least one on-call doctor remains" and each marks a different doctor off-duty, because they modify **two distinct documents**, snapshot isolation alone does not prevent **write skew**—requiring locking, coordinator records, or serialized conditions.

When workflows span services owning independent stores, use sagas/compensation and outbox/idempotent messages rather than holding a MongoDB transaction open across remote network calls.

## 14. Write Concern: Writes Must Be Acknowledged to Detect Conflicts

According to Spring Data MongoDB documentation, **optimistic locking requires write acknowledgement**. With `WriteConcern.UNACKNOWLEDGED`, the client does not receive sufficient server outcome information, causing `OptimisticLockingFailureException` to **not be reliably detected**.

| Policy | Question It Answers | What It Does Not Guarantee |
|---|---|---|
| Acknowledged write | Did the server confirm the write at the configured level? | Does not guarantee replication to all nodes |
| Majority write concern | Was the write confirmed by an appropriate quorum? | Does not mean caches/read models have caught up |
| Read concern | What observation guarantees does a read request require? | Not a CAS guard for writes |
| Read preference | Can reads hit primary or specific secondaries? | Does not alter write concern |
| Transaction commit | How do commands inside a source transaction commit together? | Does not create transactions across Redis/Cassandra/Neo4j |

**Do not equate optimistic locking with linearizability across every API.** If GET reads from a lagging secondary, it may observe an old version even after a writer committed on the primary under policy. When read-your-writes is required, configure appropriate read policies/sessions rather than just adding annotations.

Every deployment environment must verify **topology, write concern, timeouts, retry policies, and read paths**. Never let a production profile use unacknowledged writes while promising conflict detection.

## 15. Post-Commit Timeouts and Unknown Outcomes

A harder scenario than ordinary optimistic conflicts:

~~~mermaid
sequenceDiagram
    participant API as Java Application
    participant DB as MongoDB
    API->>DB: Save Order expectedVersion=7
    DB->>DB: Commit status=PAID, version=8
    DB--xAPI: ACK lost / timeout
    Note over API: Outcome unknown
    API->>DB: Retry same snapshot v7
    DB-->>API: No matching version
    Note over API: Conflict may be caused by first attempt already succeeding
~~~

**A timeout does not mean the operation did not happen.** If the client misses the response and automatically retries `save` with version 7, the retry may be rejected because **the first attempt already succeeded**. Never conclude another writer won purely from a conflict during a retry.

For commands with significant business effects, you need:

1. A stable **`commandId`/idempotency key** for the entire request, unchanged across retries.
2. Persisting the command receipt/state inside the source transaction where design permits.
3. After a timeout, querying the command and authoritative data; if already processed for that command, return the receipt.
4. If the outcome remains unclear, return **UNKNOWN_OUTCOME/PENDING_RECONCILIATION** per contract with a reconciliation mechanism.
5. Never issue a second payment, increment a counter, or resend an email while the prior attempt's outcome is unknown.

| Situation | Automatically Retry Immediately? |
|---|---|
| Confirmed version conflict | Usually **no**; reload and re-evaluate |
| Command already processed with same key/payload | Do not create new side effects; return stored outcome |
| Timeout that may have committed | Never blindly retry; inspect/reconcile |
| Transient error on idempotent operation | Can retry with bounds, backoff, deadline |
| Invalid state or unauthorized | Never retry; return domain/security error |

Optimistic locking is **concurrency control**, not an "exactly-once" guarantee for entire commands.

## 16. HTTP `ETag` and `If-Match`: Bringing Versions into the API Contract

Users often edit resources across separate HTTP requests. Version can be exposed in the response **ETag**:

~~~http
GET /orders/O-1024

200 OK
ETag: "order-v7"
Content-Type: application/json

{"id":"O-1024","status":"PENDING","version":7}
~~~

Then the client sends a conditional update:

~~~http
PATCH /orders/O-1024
If-Match: "order-v7"
Content-Type: application/json

{"status":"PAID"}
~~~

The server parses `If-Match` as expectedVersion=7, checks authorization and business transition rules, and passes the version into **MongoDB CAS** (or saves the entity with that version via repository). When version is already 8, **`412 Precondition Failed`** fits because the HTTP precondition failed.

| Situation | Suggested HTTP Status |
|---|---|
| Write succeeded, returning updated resource | 200 + new ETag |
| Write succeeded, no body | 204, new ETag when appropriate |
| Resource does not exist at source | 404 |
| `If-Match` no longer matches | 412 Precondition Failed |
| API requires precondition but client omitted it | 428 Precondition Required |
| Business conflict not tied to HTTP precondition | 409 Conflict or suitable domain code |
| Database unavailable / uncertain outcome | 503 or published async status |

**Wrong:** server compares ETag against a freshly read record, sees a match, and sends an update **by ID alone**. Another writer can slip in between those two steps. **Right:** the expected version from the precondition goes directly inside the write filter itself.

Version/ETag never replaces authorization. A client knowing `"order-v8"` does not earn permission to edit that order. In multi-tenant systems, queries and authorization must enforce tenant scope and ownership.

### 16.1. Machine-Readable Error Payloads

~~~json
{
  "type": "https://api.example.internal/problems/order-version",
  "title": "Stale order version",
  "status": 412,
  "code": "ORDER_VERSION_CONFLICT",
  "detail": "Order has changed; reload before editing.",
  "retryable": false
}
~~~

Never leak raw MongoDB exceptions, connection URIs, sensitive data, or stack traces to clients. `retryable=false` means **do not resend the exact same request**; it does not stop users from reloading fresh data and making a new decision.

## 17. Reactive Spring Data MongoDB

`ReactiveMongoRepository` and `ReactiveMongoTemplate` return publishers instead of blocking results. On optimistic-locking-capable APIs, version semantics remain identical: a writer saving a stale copy receives an **error signal**, never silently overwriting.

~~~java
import org.springframework.data.mongodb.repository.ReactiveMongoRepository;

interface ReactiveOrderRepository
    extends ReactiveMongoRepository<OrderDocument, String> {
}
~~~

~~~java
import reactor.core.publisher.Mono;

final class ReactiveOrderService {
    private final ReactiveOrderRepository orders;

    ReactiveOrderService(ReactiveOrderRepository orders) {
        this.orders = orders;
    }

    Mono<OrderDocument> markPaid(String id) {
        return orders.findById(id)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Order missing")
            ))
            .flatMap(order -> {
                if (!"PENDING".equals(order.getStatus())) {
                    return Mono.error(new IllegalStateException(
                        "Invalid transition"
                    ));
                }
                order.setStatus("PAID");
                return orders.save(order);
            });
    }
}
~~~

Two reactive requests can still read the same version and race on save. Optimistic failures propagate via **`onError`**, never turning into `Mono.empty()` by default on save.

Avoid:

- `onErrorResume(ex -> Mono.empty())` swallowing all errors, turning timeouts/conflicts into NOT_FOUND.
- Blindly chaining `retryWhen` on pipelines with side effects; retries must re-evaluate **fresh snapshots and command identity**.
- `.block()` on WebFlux event loops or mixing blocking `MongoTemplate` inside reactive transactions expecting shared transaction participation.
- Sharing mutable entity instances across subscribers/threads without ownership discipline.

Multi-document reactive transactions require a **reactive MongoDB transaction manager** and reactive context; they do not inherit imperative transactions simply because both target MongoDB.

## 18. Testing Optimistic Locking on Real MongoDB

Mocking repositories only verifies Java logic; it **does not verify the framework sends the right version predicate**. Run integration tests against a compatible MongoDB with acknowledged write concern and real schemas/mappings.

### 18.1. Test Reading Two Snapshots at the Same Version

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderOptimisticLockingIT {
    private OrderRepository orders; // Injected in test fixture.

    @Test
    void staleSnapshotCannotOverwriteNewValue() {
        OrderDocument created = orders.save(
            new OrderDocument("O-test-1", "C-1", "PENDING")
        );

        OrderDocument a = orders.findById(created.getId())
            .orElseThrow();
        OrderDocument b = orders.findById(created.getId())
            .orElseThrow();

        a.setStatus("PAID");
        OrderDocument saved = orders.save(a);

        b.setStatus("CANCELLED");
        assertThrows(
            OptimisticLockingFailureException.class,
            () -> orders.save(b)
        );

        OrderDocument actual = orders.findById(created.getId())
            .orElseThrow();
        assertEquals("PAID", actual.getStatus());
        assertEquals(saved.getVersion(), actual.getVersion());
    }
}
~~~

This is a **test skeleton without repository wiring/injection or execution**. Use an approved MongoDB test fixture, isolated test IDs, proper cleanup, and confirm framework/server versions. Do not execute Gradle/tests during content authoring here.

Two reads yield **two distinct objects** with the same version. One save succeeds and the subsequent stale save is rejected, verifying basic CAS. To test **real concurrency**, coordinate two concurrent writers with a barrier and separate connections/sessions where appropriate.

### 18.2. Essential Test Matrix

| Scenario | Expectation |
|---|---|
| Insert entity with `Long version=null` | Version initializes per active Spring Data version |
| Save existing entity | Version increments after successful persist |
| Two snapshots at same version | Only one save applies; the other conflicts |
| `updateFirst` with expectedVersion | `matchedCount=0` when condition no longer holds |
| `updateFirst` by ID alone | Demonstrates overwrite risk when preconditions are omitted |
| `findAndModify(returnNew=true)` | Returns updated document with incremented version |
| Delete versioned entity | Verifies optimistic failure when stale |
| `deleteById` or remove(Query) | Confirms callers do not implicitly get expectedVersion |
| Raw driver mutates status without bumping version | Reproduces invariant violation risk |
| Another writer deleted the document | Distinguishes optimistic conflict from NOT_FOUND where needed |
| Timeout when DB may have committed | No blind retry; reconcile command ID |
| Read from lagging secondary | Stale read differs from CAS conflict |
| Legacy documents missing/wrong version | Migration/validation or categorized error |
| Multiple application instances | Never rely on local JVM locks |

~~~mermaid
flowchart TD
    B["Two writers both read v7"] --> A["Writer A saves PAID"]
    B --> C["Writer B saves CANCELLED"]
    A --> D["MongoDB CAS"]
    C --> D
    D --> E["One APPLIED, one CONFLICT"]
    E --> F["Read source: new version + winning writer state"]
~~~

## 19. Schema Evolution: Legacy Documents Without Versions

A collection created before adding the annotation may contain:

~~~javascript
{ _id:"O-201", status:"PAID" }
{ _id:"O-202", status:"PENDING", version:null }
{ _id:"O-203", status:"PENDING", version:NumberLong(4) }
~~~

**Missing field, explicit null, and numeric version** are not equivalent states. Because Spring Data has rules determining whether an entity is new based on version/id, adding `@Version` to a Java class **is not an automatic safe migration** for legacy documents.

### 19.1. Controlled Migration Workflow

1. Inventory documents missing `version`, having null, wrong types, negative numbers, and audit active writers.
2. Define the initial version and compatibility behavior with entity/framework rules.
3. Prevent legacy writers from ignoring version, or plan a staged compatibility window.
4. Backfill in checkpointed, idempotent batches with guards against overwriting newer data.
5. Track remaining legacy document percentages and decode errors; test both old and new schemas.
6. Remove compatibility branches only after all writers and readers support versioning.

~~~javascript
// Migration idea for completely missing fields;
// does not handle explicit null/wrong types or running writers.
db.orders.updateMany(
  { version: { $exists: false } },
  { $set: { version: NumberLong(0) } }
)
~~~

**Do not run this migration snippet directly in production without evaluation.** It only illustrates touching documents missing the field; if concurrent writers are updating documents while ignoring version, races remain. Moreover, `updateMany` does not automatically provide an atomic collection-wide transaction.

Version is typically a **logical per-aggregate revision**, not a global timestamp. Avoid using `System.currentTimeMillis()` as a CAS token without an explicit clock and ordering protocol.

## 20. Performance, Indexes, and Hot Documents

### 20.1. Is a Compound Index `{_id, version}` Needed?

When querying by unique `_id` and checking version, MongoDB typically locates the document via the `_id` index and compares version. Therefore, **do not automatically add `{_id:1,version:1}` compound indexes to every collection**; add them only if workload and `explain` prove a benefit.

Extra indexes add write cost, RAM, disk, migration time, and can hurt p99. When updating by a non-ID business key, design indexes/uniqueness aligned with the exact query shape, tenant scope, and preconditions.

### 20.2. When All Writers Contend on One Document

A hot document receiving 1,000 read-and-save requests per second triggers severe contention:

- Frequent `OptimisticLockingFailureException` and wasted retries.
- High CPU/GC from deserializing and reserializing objects.
- Elevated tail latency, connection pool waits, and retry traffic.
- Reduced effective throughput because most writes fail.

For independent numeric increments, consider server-side `$inc` rather than read–modify–save. When distinct hot fields contend, consider splitting aggregates, sharding counters, serializing via keyed work queues, or remodeling data. **Every alternative must re-evaluate invariants and idempotency**: even an atomic increment can execute twice if a client retries after a timeout.

### 20.3. Observing Conflicts with Metrics

| Metric | How to Use |
|---|---|
| `optimistic_conflict_total` | Break down by operation, entityType, and cause |
| `conditional_not_applied_total` | Track rejected template CAS operations |
| `unknown_write_outcome_total` | Timeouts leaving outcomes unconfirmed |
| `repository_latency_p95/p99` | Tail latency of read/write paths |
| `retry_attempts_total` | Detect retry storms |
| `mongo_pool_wait` | Connection pool waits, distinct from query execution |
| `projection_lag_p95/p99` | Detect Redis/Cassandra/Neo4j lagging behind source |

Never attach `orderId`/`userId` as metric labels due to high cardinality and privacy risks. Use controlled traces/logs to debug individual commands when needed.

## 21. Syncing MongoDB to Redis, Cassandra, and Neo4j

~~~mermaid
flowchart TD
    O["MongoDB Order: @Version / CAS"] --> TX["Commit + Outbox"]
    TX --> B["Broker / Relay"]
    B --> R[("Redis latest-state cache")]
    B --> C[("Cassandra event timeline")]
    B --> N[("Neo4j relationship graph")]
~~~

`@Version` only guards compatible updates inside the **MongoDB source**. It does not create optimistic locks across all four stores. When `OrderPaid(version=8)` is published:

- **Redis latest state** should update only if the incoming event carries a newer version for the **same order**, using CAS/atomic scripts or an equivalent mechanism.
- **Cassandra timeline** can retain multiple events keyed by `eventId` and version; never delete event v7 merely because v8 arrived if history is the goal.
- **Neo4j projection** needs idempotency, identity constraints, and transactions for graph effects.
- Projections may exhibit **eventual consistency**; APIs needing read-your-writes can require `minVersion` or fall back to the source.

Avoid reading from a lagging Redis cache to decide whether an order can be paid or cancelled. Invariants must be checked against the **authoritative source**.

## 22. Decoupling Domain Ports from Spring Data Entities

An application-layer interface can express outcomes cleanly without coupling controllers directly to `OptimisticLockingFailureException`:

~~~java
record OrderSnapshot(
    String id, String status, long version
) {}

sealed interface ChangeOrderResult {
    record Applied(OrderSnapshot order)
        implements ChangeOrderResult {}
    record Conflict() implements ChangeOrderResult {}
    record Missing() implements ChangeOrderResult {}
    record InvalidTransition(String status)
        implements ChangeOrderResult {}
}

interface OrderCommandPort {
    ChangeOrderResult changeStatus(
        String orderId,
        long expectedVersion,
        String nextStatus
    );
}
~~~

The Spring Data adapter handles:

- Mapping entities and queries with `@Id`/`@Version`.
- Enforcing `tenantId`/authorization within allowed boundaries.
- Choosing `repository.save` or template CAS and inspecting outcomes.
- Classifying missing only with proof; never inferring it from `matchedCount=0`.
- Keeping technical exceptions distinct from business conflicts.
- Returning the post-write version and attaching command identity/outbox when required.

If part of the workload later moves to Cassandra LWT or Neo4j transactions, the domain still expresses **conditional update intent**, while each adapter implements it per store semantics. Never assume transaction, consistency, and performance behavior match across stores.

## 23. Practical Exercise

**Context:** A Spring Boot service uses MongoDB as the order source of truth, Redis as cache, Cassandra for timelines, and Neo4j for purchase relationships. Order `O-42` is `PENDING, version=7`. Two staff members may act almost simultaneously, and some database responses may be lost during failovers.

**Tasks:**

1. Write `OrderDocument` with `@Id` and `@Version Long version`; create a new entity and explain initial version behavior.
2. Write `MongoRepository` and a `PENDING→PAID` use case. What happens when two readers at version 7 attempt conflicting saves?
3. Write `MongoTemplate.updateFirst` filtering `id, status, version`, incrementing version atomically with the status change.
4. Write `findAndModify` returning the new record. Why does a null result not necessarily mean NOT_FOUND?
5. Two staff read version 7; A saves first. Compute the final version and describe the exception B must handle.
6. If `repository.deleteById` runs after another user updated the order, does the API preserve the caller's precondition? Propose an `expectedVersion`-guarded delete.
7. If the raw driver updates status without bumping version, demonstrate why `@Version` cannot fully protect the entity.
8. Design GET with `ETag: "order-v7"` and PATCH with `If-Match`; select the HTTP status when version changed.
9. Suppose MongoDB committed version 8 but lost the ACK; retrying with version 7 reports conflict. How do you distinguish "first attempt applied" from "another writer won"?
10. Diagram a transaction writing order + outbox, and explain why Redis/Cassandra/Neo4j may still observe version 7.
11. Propose a migration for documents missing `version` and a test plan verifying zero lost updates.
12. Build a test/metric matrix for a hot document handling 100 concurrent requests.

### Solution Guidelines

- `@Version` protects stale snapshots on optimistic-locking-aware persistence paths, yet does not enforce business transitions automatically.
- A successful save from v7 advances to v8; the remaining v7 save must be rejected. Never blindly retry that stale snapshot forever.
- Template CAS filters `id + version + status` alongside `$set + $inc`; `matchedCount=0` does not distinguish missing ID from unmet conditions.
- On HTTP `If-Match` mismatch, **412** usually fits. ETag is meaningful only when expected version is enforced atomically in MongoDB.
- A post-commit timeout produces an **unknown outcome**, never proving the write didn't happen. Command IDs/receipts and reconciliation are required.
- Outbox shares the MongoDB transaction with the order; broker-driven projections are asynchronous and may receive duplicate events.
- Tests must exercise two writers, raw updates, deletes, replica read lag, legacy documents, and failovers—not just happy paths.

## 24. Pre-Production Checklist

1. Using **`org.springframework.data.annotation.Version`** rather than JPA/BSON annotations?
2. Are `@Id` and `_id`/`version` types consistent across all documents?
3. Tested initial wrapper/primitive version values on the **active Spring Data version**?
4. Do all writers (repository, template, raw driver, migrations, bulk) obey version guards/increments?
5. Do use cases enforce business guards, tenant scope, and authorization—not just version checks?
6. Is write concern **acknowledged**, and are durability plus read concern/preference configured appropriately?
7. When using `MongoTemplate`, is expectedVersion inside the **update query**, not just an earlier read?
8. Does `findAndModify` return the new document where needed without enabling upsert mistakenly?
9. Do deletes by ID/query accidentally bypass client preconditions?
10. Are optimistic conflicts distinguished from missing, invalid transition, duplicate key, and timeout?
11. Are retries bounded, reloading fresh snapshots, rechecking business rules, and preserving command IDs?
12. Do post-write timeouts have **unknown outcome/reconciliation** handling to avoid duplicate side effects?
13. Do transactions/outbox only promise source-store commits, never cross-store transactions?
14. Do legacy documents missing/null version have controlled migrations?
15. Are integration tests designed for two snapshots, concurrent writers, failovers, and unversioned writers?
16. Do HTTP `If-Match`/ETag and 404/409/412/428 responses follow a clear contract?
17. Are conflict rates, retries, p95/p99, hot keys, and projection lag monitored?
18. Is there a rollback plan if a migration or write-path change raises error rates?

## 25. Key Takeaways

**Spring Data MongoDB's `@Version` is an optimistic locking mechanism** preventing a writer holding a stale snapshot from silently overwriting a newer document—provided the persistence operation supports versioning and all authoritative write paths obey the rules. It relies on an **expectedVersion condition** at write time; it is not a distributed lock, not a multi-document transaction, and does not force replicas or caches to update instantaneously.

In Java, use `repository.save` when working with full entities; when updating a few fields, use `MongoTemplate.updateFirst` or `findAndModify` with **ID + expectedVersion + business guard**. Separate **conflicts, missing records, invalid transitions, and unknown outcomes**; retry only after reloading fresh data and re-evaluating business rules.

When MongoDB coordinates with Redis, Cassandra, Neo4j, or external services, enforce **invariants at the authoritative source**, use outbox/idempotent projections, and design explicit read consistency. The goal is not merely avoiding lost updates on the happy path, but **explaining outcomes and recovering cleanly under concurrency, retries, timeouts, and failovers**.

### Official Reference to Cross-Check Against Your Deployed Version

- [Spring Data MongoDB – Saving, Updating, and Removing Documents (Optimistic Locking)](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-crud-operations.html). When upgrading Spring Data, re-verify the semantics of `save`, `update`, `delete`, `@Version`, and write concern in the official documentation for your exact version.
