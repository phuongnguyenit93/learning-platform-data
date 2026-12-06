# MongoDB Transactions in Spring and Their Real Support Scope

A Java service transitions an order from `CREATED` to `PAID` and simultaneously inserts an event into the `outbox` collection. If the order update succeeds while the event insert fails, the system can lose payment notifications. Placing both commands inside a MongoDB transaction properly managed by Spring guarantees **atomicity of both changes within MongoDB**. However, `@Transactional` does not create transactions across Redis, Cassandra, Neo4j, message brokers, or payment gateways; nor does it roll back every exception by default or eliminate the possibility that a commit succeeded while the client timed out.

This lesson belongs to the **Spring Data MongoDB** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module explores how Java applications access document, key–value, wide-column, and graph NoSQL stores using MongoDB, Redis, Cassandra, and Neo4j, covering driver selection, read/write design, indexing, consistency, transactions, scaling, and error handling. Here we focus on **MongoDB transactions in Spring and what is actually supported**, clarifying when to use a transaction, when an atomic single-document update suffices, and when outbox, idempotency, or sagas are needed.

After this lesson, learners can:

- Distinguish **single-document atomicity**, **MongoDB multi-document transactions**, and **cross-system distributed workflows**.
- Configure `MongoTransactionManager` and `ReactiveMongoTransactionManager` on deployments supporting sessions/transactions.
- Understand when `@Transactional` takes effect: Spring proxies, matching transaction managers, sessions, rollback rules, reactive subscriptions, and transaction propagation.
- Design services writing across multiple collections with version conditions, outbox storage, ambiguous commit handling, and duplicate side-effect prevention.
- Evaluate write concern/read concern/read preference, DDL restrictions, sharding, duration, volume, and throughput impact.
- Test using real replica sets, fault injection, and source-state inspection rather than relying solely on mocks or annotations.

## 1. Distinguishing Three Atomicity Boundaries

| Boundary | Example | What Can Be Guaranteed? | What Is Not Automatically Guaranteed |
| --- | --- | --- | --- |
| **Single MongoDB document** | `updateOne` changing `status` and bumping `version` on one order | Single-document mutation is atomic per MongoDB semantics | Does not atomically write a separate outbox document |
| **MongoDB transaction** | Updating order, inserting outbox, inserting audit document | Commits/aborts changes inside the transaction on supported MongoDB deployments | Does not include Redis, Cassandra, Neo4j, HTTP gateways, or separate transactions |
| **Distributed business workflow** | Saving order, charging money, updating cache and graph | Needs orchestration, outbox, retries/idempotency, compensation | Spring annotations do not create ACID across multiple products |

An essential question before reaching for transactions: **Do these pieces of data truly need to change together inside one atomic boundary?** If `status` and `version` live inside the same `Order` document, adding a multi-document transaction just to update both fields is usually unnecessary.

Single-document update example:

```javascript
db.orders.updateOne(
  {
    _id: "T-1:O-17",
    tenantId: "T-1",
    status: "CREATED",
    version: 4
  },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
);
```

If two clients pass `expectedVersion=4`, the document-level predicate ensures only one update matching the old version succeeds. **Transactions do not replace defining valid states, versions, and idempotency keys.**

### Which Problem Does a Transaction Solve?

In a payment requirement:

```text
Service.pay(orderId, operationId)
      |
      v
MongoDB transaction
  1. Conditional update Order (CREATED -> PAID)
  2. Insert OutboxEvent (ORDER_PAID)
      |
      +-- COMMIT: both changes take effect
      |
      +-- ABORT: neither change is committed

After COMMIT:
  Outbox publisher -> broker -> Redis/Cassandra/Neo4j consumers
                         (asynchronous, retryable)
```

The transaction protects the invariant **"a paid order must have a pending outbound event"** inside the same MongoDB source. It does not ensure the broker receives the event at commit time, nor that derived-store consumers have processed it.

## 2. Prerequisites: MongoDB Server, Topology, and Versions

MongoDB supports multi-document transactions on **replica sets** and **sharded clusters** in appropriate deployed versions. A standalone server normally does not support multi-document transactions. Never assume "because the app has `@Transactional`, transactions definitely work" when infrastructure only runs a standalone `mongod`.

| Prerequisite | Must Verify | If Missing |
| --- | --- | --- |
| Deployment supports transactions | Replica set or suitable sharded cluster; discoverable topology | Driver can fail when starting/running transactions |
| Compatible server/driver | MongoDB, MongoDB Java Driver, Spring Data MongoDB, Spring Framework versions | APIs or restrictions differ across versions |
| Active sessions | Driver connects to deployment supporting logical sessions | No session context to bind commands to one transaction |
| Transaction manager registered | Appropriate `MongoTransactionManager` or `ReactiveMongoTransactionManager` bean | `@Transactional` may pick wrong manager or fail silently |
| Operations share context | Same MongoDB transaction-bound session/manager, compatible templates/repos | Commands outside session commit independently |
| Collections/indexes ready | Create schemas/indexes outside transactions per version limits | Implicit collection/index creation in transactions can fail |
| Read/write settings aligned | Write concern, read concern, read preference, timeouts, majority availability | Required durability/isolation not met |
| Small and short transactions | Bounded data, document count, locks, resources, transaction lifetime | Higher latency, aborts, or timeouts |

**Local setup note:** To test transactions on one machine, run an actual configured **single-node replica set**, not standalone MongoDB. It is useful for testing transaction APIs, yet **does not simulate** elections, replica lag, three-member majority quorums, or failovers.

### Transactions Are Not the Default for Large Batches

Wrapping 100,000 documents in a single transaction inflates resource lock duration, write conflicts, replication overhead, memory, oplog usage, and timeout risk. MongoDB enforces transaction lifetime limits and version/deployment constraints. For independent imports, chunking with checkpoints and idempotency usually fits better than one massive transaction.

## 3. Spring Data MongoDB: Who Opens and Manages Transactions?

In Spring Data MongoDB, there are two main programming models:

| Access Path | Data API | Transaction Manager | Context |
| --- | --- | --- | --- |
| **Imperative/blocking** | `MongoTemplate`, `MongoRepository`, synchronous repositories/templates | `MongoTransactionManager` | Spring transaction context bound to execution thread via transaction synchronization |
| **Reactive** | `ReactiveMongoTemplate`, `ReactiveMongoRepository` | `ReactiveMongoTransactionManager` | Reactor `Context` bound to subscription rather than ThreadLocal |
| **Direct MongoDB Java Driver** | `MongoClient`, `ClientSession` | Manually managed when bypassing Spring | Must pass session and handle begin/commit/abort explicitly |

Imperatively, `MongoTransactionManager` uses `MongoDatabaseFactory` to start and bind a `ClientSession` to the transaction. `MongoTemplate`/repository operations sharing that factory participate in the transaction. If code instantiates a second `MongoClient` and calls `collection.insertOne(...)` **without passing the session**, it runs outside the active Spring transaction.

Reactively, `ReactiveMongoTransactionManager` uses `ReactiveMongoDatabaseFactory` and the Reactor transaction context. An imperative `@Transactional` cannot automatically govern `Mono`/`Flux` reactive driver pipelines.

### Conceptual Minimal Dependencies

Spring Boot projects use the corresponding starter:

```groovy
dependencies {
    // Choose imperative or reactive matching actual architecture.
    implementation("org.springframework.boot:spring-boot-starter-data-mongodb")

    // For reactive services instead of imperative:
    // implementation("org.springframework.boot:spring-boot-starter-data-mongodb-reactive")
}
```

Do not add both starters thinking it makes "stronger transactions". Both rely on MongoDB server transactions; they differ in I/O model, API types, and transaction context propagation. Manage starter/Spring Data versions via your project's BOM to prevent driver mismatches.

## 4. Configuring `MongoTransactionManager` for Imperative Code

Minimal configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
public class MongoTransactionsConfig {
    @Bean(name = "mongoTransactionManager")
    public MongoTransactionManager mongoTransactionManager(
            MongoDatabaseFactory databaseFactory) {
        return new MongoTransactionManager(databaseFactory);
    }
}
```

With this bean, a Spring-proxied service can declare `@Transactional(transactionManager = "mongoTransactionManager")`. When a project has **multiple transaction managers** (e.g., PostgreSQL and MongoDB), naming the manager explicitly avoids picking the wrong one.

Depending on Spring Boot configuration/versions and declared beans, some components may be auto-configured. **Do not guess** that adding a starter makes every `@Transactional` method run a MongoDB transaction: inspect active managers in the context and which one each annotation targets.

### Selecting `TransactionOptions` When Needed

The MongoDB Driver supports `TransactionOptions` such as:

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.TransactionOptions;
import com.mongodb.WriteConcern;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
public class ExplicitMongoTransactionsConfig {
    @Bean(name = "mongoTransactionManager")
    MongoTransactionManager mongoTransactionManager(
            MongoDatabaseFactory factory) {
        TransactionOptions options = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .readPreference(ReadPreference.primary())
            .build();

        return new MongoTransactionManager(factory, options);
    }
}
```

This is an **alternative configuration** to the previous snippet, not a directive to declare two identically named beans in one app. These values illustrate workloads needing snapshot isolation and majority commits; confirm journaling policies, default write concern, and real failover requirements.

- `ReadConcern.SNAPSHOT` provides snapshot consistency inside the transaction per MongoDB semantics.
- `WriteConcern.MAJORITY` governs acknowledgment of the **transaction commit**; it does not mean every secondary immediately reflects reads.
- `ReadPreference.primary()` fits transactional write flows; transactions impose read preference/routing restrictions, so avoid forcing secondaries to "load-balance" transactional writes.
- Client timeouts, server selection timeouts, `maxTimeMS`, and transaction lifetime limits are distinct concepts and do not substitute for one another.

**Never conclude the entire application is linearizable** merely from snapshot + majority settings. Snapshot isolation yields a consistent view within a transaction, yet does not automatically elevate all multi-document invariants to serializable isolation.

## 5. `@Transactional`: Example Updating Order and Inserting Outbox in One Commit

Suppose collection `orders` holds:

```json
{
  "_id": "T-1:O-17",
  "tenantId": "T-1",
  "status": "CREATED",
  "version": 4,
  "totalMinor": 300000,
  "currency": "VND"
}
```

Two changes must happen together: update status/version and insert `OrderPaid` into collection `outbox`.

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
public class PayOrderService {
    private final MongoTemplate mongoTemplate;

    public PayOrderService(MongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    @Transactional(transactionManager = "mongoTransactionManager")
    public void markPaid(
            String tenantId,
            String orderId,
            long expectedVersion,
            String operationId) {

        Query condition = new Query(
            Criteria.where("_id").is(orderId)
                .and("tenantId").is(tenantId)
                .and("status").is("CREATED")
                .and("version").is(expectedVersion)
        );

        Update change = new Update()
            .set("status", "PAID")
            .inc("version", 1);

        UpdateResult result = mongoTemplate.updateFirst(
            condition, change, "orders");

        if (result.getMatchedCount() != 1) {
            throw new BusinessPreconditionFailed(
                "Order state or version no longer matches");
        }

        Document event = new Document()
            .append("_id", tenantId + ":" + operationId)
            .append("tenantId", tenantId)
            .append("orderId", orderId)
            .append("type", "ORDER_PAID")
            .append("version", expectedVersion + 1);

        mongoTemplate.insert(event, "outbox");
    }

    public static final class BusinessPreconditionFailed
            extends RuntimeException {
        public BusinessPreconditionFailed(String message) {
            super(message);
        }
    }
}
```

Here `orderId` **is already the `_id` stored in the document** (e.g., `T-1:O-17`). If an API receives `O-17` and stores `_id` as a composite key, normalize the key before calling the repository. Tenant verification must originate from an authenticated context, never blindly trusting arbitrary client input.

### What Does the Transaction Protect?

- If the conditional update matches one document and the outbox insert succeeds, Spring requests committing both changes inside the same MongoDB transaction.
- If `matchedCount=0` and `BusinessPreconditionFailed` (a `RuntimeException`) is thrown, Spring defaults to rolling back; no separate outbox event is committed.
- If inserting into outbox fails (e.g., duplicate `_id`), the order status update does not commit independently when the exception propagates and triggers rollback properly.
- If commit returns an unknown outcome due to a timeout, **you cannot** infer from the client exception that neither change committed.

**This illustrates the atomic boundary, not a complete payment workflow.** You still need tenant authorization, `operationId` idempotency, payment-provider double-charge protection, technical error classification, commit reconciliation, and retry policies.

### Separating Unmet Preconditions from Infrastructure Errors

`matchedCount=0` is a **valid conditional-update result**, caused by invalid status, changed version, or missing order in that tenant. Never catch all `DataAccessException` instances and map them to business conflicts. When a connection drops mid-commit, the outcome is unknown; responses need an operation ID lookup path or source-verification flow.

On a retried request carrying the same `operationId`, the first attempt's commit causes `status=CREATED` to no longer match. **Never immediately return a conflict** before checking whether an outbox/operation record with matching content already exists. Production systems must inspect the idempotency record, payload hash/tenant, and prior outcome; markers must persist atomically with the authoritative source.

## 6. Why `@Transactional` Might Not Behave as Expected

In Spring's standard proxy model, `@Transactional` relies on **interception** of calls passing through a Spring proxy. Common pitfalls include:

| Situation | Risk | Fix |
| --- | --- | --- |
| Object instantiated via `new`, not a Spring bean | Not wrapped by proxy/transaction interceptor | Invoke Spring-managed injected beans |
| Self-invocation within same class | Call bypasses proxy in proxy mode | Move operation to another bean or invoke through proxy |
| Method cannot be proxied as intended | Depends on proxy type, visibility, `final`, or metadata | Use suitable public service methods and integration tests |
| Wrong transaction manager chosen | Mongo commands run outside transaction or under another manager | Specify manager name/qualifier and verify active transactions |
| Raw driver invoked without session | MongoDB command omits Spring's active session | Use matching `MongoTemplate`/repo or pass session explicitly |
| Exception caught and swallowed | Interceptor sees normal return and may commit | Propagate exception or mark rollback explicitly |
| Default checked exception behavior | Spring typically does not roll back on escaping checked exceptions | Specify `rollbackFor` or configured rollback rules |
| New thread/subscription drops context | Commands in different execution context run outside transaction | Avoid splitting threads/subscriptions; propagate context properly |

### Self-Invocation Example

```java
@Service
public class WrongBoundary {
    public void importOrder() {
        saveBoth(); // Call on 'this': bypasses Spring proxy.
    }

    @Transactional(transactionManager = "mongoTransactionManager")
    public void saveBoth() {
        // Two MongoTemplate writes here may run outside any transaction
        // if importOrder() invokes saveBoth() internally as shown.
    }
}
```

A cleaner structure places a separate `OrderImportTransactionService` bean exposing a public method called through the proxy, putting all operations requiring atomicity inside **that single transactional method**.

### Rollback Rules for Checked Exceptions

```java
@Transactional(
    transactionManager = "mongoTransactionManager",
    rollbackFor = ExternalValidationException.class
)
public void importWithValidation() throws ExternalValidationException {
    // When this checked exception escapes the method,
    // rollback is requested per the annotation.
}
```

`ExternalValidationException` is an application-defined checked exception. To roll back on unmet business preconditions, you can throw a clear `RuntimeException` like `BusinessPreconditionFailed`. Still, avoid abusing exceptions arbitrarily: a "no-op" result should be designed cleanly per business semantics.

If a callback catches an exception, logs it, and returns normally, the transaction manager can **commit** writes executed before the error. For all-or-nothing workflows, abort/roll back inside the transaction flow rather than merely logging.

## 7. `ReactiveMongoTransactionManager`: Transactions via Reactor Context

In reactive applications, use `ReactiveMongoTemplate` with `ReactiveMongoTransactionManager`. Transactions bind to the **Reactor subscriber context**, not the caller thread's ThreadLocal.

Configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.ReactiveMongoDatabaseFactory;
import org.springframework.data.mongodb.ReactiveMongoTransactionManager;

@Configuration
public class ReactiveMongoTransactionsConfig {
    @Bean(name = "reactiveMongoTransactionManager")
    ReactiveMongoTransactionManager reactiveMongoTransactionManager(
            ReactiveMongoDatabaseFactory factory) {
        return new ReactiveMongoTransactionManager(factory);
    }
}
```

Matching reactive service:

```java
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class ReactivePayOrderService {
    private final ReactiveMongoTemplate mongoTemplate;

    public ReactivePayOrderService(ReactiveMongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    @Transactional(transactionManager = "reactiveMongoTransactionManager")
    public Mono<Void> markPaid(
            String tenantId,
            String orderId,
            long expectedVersion,
            String operationId) {

        Query filter = new Query(
            Criteria.where("_id").is(orderId)
                .and("tenantId").is(tenantId)
                .and("status").is("CREATED")
                .and("version").is(expectedVersion));

        Update change = new Update().set("status", "PAID")
            .inc("version", 1);

        return mongoTemplate.updateFirst(filter, change, "orders")
            .flatMap((UpdateResult result) -> {
                if (result.getMatchedCount() != 1) {
                    return Mono.error(new IllegalStateException(
                        "Order precondition not met"));
                }

                Document event = new Document()
                    .append("_id", tenantId + ":" + operationId)
                    .append("orderId", orderId)
                    .append("tenantId", tenantId)
                    .append("type", "ORDER_PAID")
                    .append("version", expectedVersion + 1);

                return mongoTemplate.insert(event, "outbox").then();
            });
    }
}
```

**Requirements:** the reactive transaction manager, template, and factory must share the reactive stack and target the configured database/cluster. Pipelines must be **subscribed properly** (e.g., WebFlux subscribing to the response publisher); a reactive transaction does not run merely because a method returned an unsubscribed `Mono`.

### Never Manually Subscribe Inside a Transaction

**Wrong:**

```java
@Transactional(transactionManager = "reactiveMongoTransactionManager")
public Mono<Void> wrong() {
    mongoTemplate.insert(new Document("kind", "A"), "outbox")
        .subscribe(); // Detached subscription, not composed into the chain.
    return Mono.empty();
}
```

Calling `subscribe()` creates an independent execution context that can run outside the expected transaction; the main method returns empty, finishing the transaction before the detached write completes. **Compose** all operations inside the returned `Mono`/`Flux`; never call `block()` or mix blocking driver calls into reactive chains as a shortcut.

You can also use `TransactionalOperator` for explicit reactive chain boundaries instead of annotations:

```java
import org.springframework.transaction.reactive.TransactionalOperator;

TransactionalOperator operator =
    TransactionalOperator.create(reactiveMongoTransactionManager);

// Assumes 'businessFlow' is a Mono built from reactive Mongo operations:
Mono<Void> inTransaction = operator.transactional(businessFlow);
```

This snippet illustrates the concept given an existing manager and `businessFlow`; it is not a standalone Java class. When using the operator, ensure the transactional wrapper encloses the entire reactive chain needing atomicity.

### Parallel Reactive Operations on the Same Session

The MongoDB Driver does not support running arbitrary parallel operations concurrently on the same transaction/session while preserving transactional correctness. Avoid fanning out concurrent writes within one transaction via high-concurrency `flatMap`, `parallel()`, or scheduler switches without understanding session serialization and Reactor Context. To parallelize large ingestion workloads, split them into **independent transactions** with idempotency rather than running concurrent threads inside one transaction.

## 8. `TransactionTemplate` and Explicit Boundaries in Imperative Code

Beyond `@Transactional`, Spring provides `TransactionTemplate` paired with `MongoTransactionManager`. This helps define explicit transaction blocks inside a service without relying on proxy self-invocation rules.

```java
import org.springframework.data.mongodb.MongoTransactionManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.bson.Document;

@Service
public class AuditWriter {
    private final TransactionTemplate transactions;
    private final MongoTemplate mongo;

    public AuditWriter(
            MongoTransactionManager manager,
            MongoTemplate mongo) {
        this.transactions = new TransactionTemplate(manager);
        this.mongo = mongo;
    }

    public void writeAuditAndMarker(String eventId) {
        transactions.execute(status -> {
            mongo.insert(
                new Document("_id", eventId).append("type", "AUDIT"),
                "audit");
            mongo.insert(
                new Document("_id", eventId).append("status", "QUEUED"),
                "dispatch_queue");
            return null;
        });
    }
}
```

`TransactionTemplate` commits/rolls back per the transaction manager's contract and configured propagation. It **does not** add new transaction features to MongoDB Server, nor atomically write external stores. If the callback calls an external API, rolling back MongoDB does not undo external side effects.

Keep transaction boundaries tight—separate them from slow HTTP calls, heavy computations, or unnecessary lock waits. For jobs spanning thousands of records, checkpoint and transact in small chunks rather than holding one session open across the entire job.

## 9. Write Concern, Read Concern, Read Preference, and Isolation

MongoDB transactions distinguish **commit durability guarantees** from **read snapshot visibility**:

| Policy | Role | Common Misconception |
| --- | --- | --- |
| `WriteConcern.MAJORITY` on commit | Requires replication acknowledgment of commit per MongoDB | "Every secondary and every cache is already updated" |
| `ReadConcern.SNAPSHOT` in transaction | Reads run against a consistent snapshot per transaction semantics | "All operations across the app are serializable" |
| `ReadPreference.primary()` | Routes transactional operations to the appropriate primary | "Reading secondaries inside a transaction is always faster" |
| Timeouts / transaction lifetime | Wait and duration bounds affecting completion | "A timeout means the transaction definitely rolled back" |

### Snapshot Isolation Can Still Violate Invariants if Misdesigned

Suppose two doctors are on call: A and B. The rule is **at least one doctor must stay on call**. Two concurrent transactions read the same snapshot: both see the other doctor on call. Transaction T1 updates document A to `offDuty=true`, while T2 updates document B to `offDuty=true`. Because they edit **two distinct documents**, snapshot isolation alone does not prevent breaking "at least one on call"; this **write skew** anomaly requires locks, coordinator documents, or serialized conditions.

This example illustrates isolation model limits, not claiming every MongoDB schedule causes write skew. The lesson: **never slap on `@Transactional` and ignore cross-document invariants**.

### Preventing Lost Updates

Even inside snapshot transactions, state transitions normally still need conditional predicates:

```text
WHERE _id = orderId
  AND tenantId = authorizedTenant
  AND status = CREATED
  AND version = expectedVersion

SET status = PAID
INC version by 1
```

MongoDB detects certain write conflicts between transactions and aborts; still, applications must handle **version conflicts and retries**. Never retry a conditional command without confirming whether the first attempt already committed, especially if external side effects exist.

### Multi-Document Transactions Do Not Create Foreign-Key Constraints

If `orders.customerRef` points to `customers._id`, transactions can group edits into one commit, yet MongoDB does not enforce foreign-key constraints just because transactions are enabled. Applications must manage referential validation, deletion lifecycles, tenant permissions, and orphan handling.

## 10. Failures in Transactions: Rollback, Retry, and Ambiguous Commits

A transaction can conclude in several states:

| Observed Outcome | What Is Known | What the Application Should Do |
| --- | --- | --- |
| Commit succeeded, fully confirmed | MongoDB acknowledged transaction per chosen write concern | Return result once all mandatory business conditions hold |
| Business precondition unmet | Conditional query unmatched; app aborts/rolls back deliberately | Return conflict/not found per context; not a DB outage |
| Write conflict / transient error | Transaction may need full retry per driver/Spring rules and idempotency | Bounded retry of the entire **unit of work** when safe |
| Commit returned unknown result | May have committed while response was lost/unclear | Look up `operationId`/marker; never falsely assert rollback |
| Auth/config/schema error | Not a business conflict or transient glitch safe for blind retry | Fix config, privileges, data, or deployment |
| Timeout from holding transaction long | Exact stage and outcome unknown | Inspect logs/sessions/operation IDs; shrink scope and load |

MongoDB uses **error labels** like `TransientTransactionError` and `UnknownTransactionCommitResult` to categorize scenarios. Labels may be wrapped across driver/Spring exception layers; inspect concrete error types and version behavior. **Retrying the entire transaction** vs. **retrying only the commit command** are two distinct strategies: never conflate them.

Specifically, never assume `MongoTransactionManager` or an annotation automatically handles **every** commit retry and ambiguity. Custom commit-retry strategies must align with verified transaction manager/driver APIs and application policies; avoid `while(true)` loops re-invoking the entire service on timeout.

### Lost Response Followed by Retry: A Dangerous Example

```text
T0  Service receives pay(operationId=P-91)
T1  Transaction updates Order and inserts outbox P-91
T2  MongoDB COMMIT succeeds
T3  Commit response lost en route to Java; client gets timeout
T4  Client retries pay(operationId=P-91)
T5  Condition status=CREATED fails to match because order is already PAID
```

Returning `409 Conflict` at T5 tricks the client into thinking the first attempt failed even though the transaction committed. Look up **outbox/idempotency record P-91** verifying tenant and matching payload, then return the prior outcome or verified state.

**Ordering note:** look up idempotency records upfront or inside a suitable protocol guarded by unique constraints. Merely finding an order in `PAID` **is not enough** to prove `operationId=P-91` paid it; another operation could have transitioned it. Match the marker tied to the exact intent and payload.

### Never Call External Systems Inside a Transaction Callback

**Wrong:** open MongoDB transaction, update order, call payment gateway, send email, then commit. If the transaction aborts or the callback retries, money/email side effects have occurred while source data rolled back.

**Design pattern:**

1. Record command/source state with an idempotency key.
2. Commit source changes and outbox event inside the MongoDB transaction.
3. Out-of-transaction publisher/worker delivers events **at least once**.
4. Consumer/payment provider uses its own operation key and stores deduplication state.
5. If an external step fails, retry/compensate via state machine; never claim MongoDB rolled it back.

In real payments, also define at what point the system may respond "paid"; marking `PAID` before gateway confirmation can violate business rules. The `OrderPaid` example assumes the business event was already verified or belongs to a fuller protocol detailed elsewhere.

## 11. Transaction Propagation and Service Scope

Spring supports `@Transactional` propagation modes such as `REQUIRED` and `REQUIRES_NEW`. Actual behavior depends on the transaction manager and proxy interception:

- `REQUIRED`: joins an existing compatible transaction if present; opens a new one if none exists.
- `REQUIRES_NEW`: opens an independent transaction scope via the manager, requiring a separate session/resources; does not make it a nested subtransaction tied to the outer rollback.
- When one MongoDB service calls another MongoDB service, verify whether they share the **same manager/factory and proxy context**.
- Calling another microservice over HTTP **does not propagate** Spring transaction context across the network.
- Calling repositories targeting another database/cluster or separate raw client requires verifying whether commands actually join the same transaction.
- Never assume JDBC relational nested/savepoint semantics exist in MongoDB; check propagation support for your exact manager/version.

### Transactions Across MongoDB, Redis, Cassandra, and Neo4j?

A MongoDB transaction writes to a MongoDB cluster per deployment capabilities; it does not span:

```text
MongoDB transaction
  - orders
  - outbox
  - audit
  COMMIT
        |
        +--> Redis cache invalidation (outside transaction)
        +--> Cassandra events projection (outside transaction)
        +--> Neo4j graph projection (outside transaction)
        +--> Message broker publish (outside transaction)
```

Never expect `@Transactional` on a Spring service to orchestrate **two-phase commit/XA** across four NoSQL drivers. To coordinate multiple stores, designate one authoritative source, use outbox/CDC, idempotent consumers, versioned events, accepted lag bounds, and reconciliation.

## 12. Practical Limits to Factor into Design

| Topic | Limit / Trade-off | Handling Direction |
| --- | --- | --- |
| **Creating collections/indexes** | DDL or implicit collection creation inside transactions faces version/deployment restrictions | Create collections, indexes, and validators in separate migrations/startup steps |
| **Transaction duration** | Long transactions hold locks/resources, raising abort/timeout risk; lifetime caps apply | Keep scope narrow, avoid external waits, chunk work |
| **Data volume** | Huge batches raise contention, memory, and replication overhead | Use bulk writes/chunking with idempotency when whole-batch atomicity isn't needed |
| **Concurrency** | Concurrent transactions can conflict; snapshots don't protect all cross-doc invariants | CAS, unique constraints, coordinator docs, or adjust aggregate boundaries |
| **Sharded clusters** | Cross-shard distributed transactions are supported by version, adding coordination cost and rules | Benchmark real topology; avoid unnecessary scatter-gather |
| **Indexes/query plans** | Transactions do not make slow queries fast | Proper indexes, bounded ops, inspect `explain` and timeouts |
| **Replica lag/failover** | Majority commits and post-commit reads have distinct semantics | Align read/write concern, sessions, and read paths |
| **Session/thread/reactive context** | Commands outside the transaction-bound session aren't protected | Use matching template, manager, and execution context |
| **Rollback on exceptions** | Checked exceptions, swallowed errors, or non-proxied calls cause unintended commits | Explicit rollback policies; test failure paths |
| **Cross-store side effects** | Brokers, Redis, Cassandra, Neo4j don't roll back with MongoDB | Outbox, deduplication, compensation, reconciliation |
| **Unknown commits** | Commit timeouts don't prove abort | Operation IDs, outcome lookups, governed commit retries |
| **Tenant security** | Transactions don't replace auth or tenant filtering | Verify tenant auth, tenant-scoped unique keys, isolation tests |

### Transactions on Sharded Clusters

MongoDB supports distributed transactions across shards in compatible deployments, carrying coordination overhead and rules around namespaces, DDL, routing, and lifetime. Modeling an aggregate within a single document or co-locating collections under aligned shard keys can eliminate costly distributed transactions. **Never move from standalone to a sharded cluster assuming latencies and limits stay identical.**

### Retryability and Unique Indexes

An outbox operation ID often uses `_id=tenantId:operationId` to leverage `_id` uniqueness. If two competing requests reuse an ID with different payloads, one hits a duplicate key error. Distinguish **"same request already processed"** from **"duplicate key with conflicting payload"**, rather than treating every duplicate key as success.

Queries filtering `tenantId`, `_id`, `status`, and `version` need suitable indexes. Transactions raise consistency guarantees yet **never replace proper indexing**. Filtering by `_id` uses the default `_id` index normally; never create redundant indexes just because transactions are used.

## 13. Verification with Integration Tests and Fault Injection

Unit tests mocking `MongoTemplate` do not prove a transaction actually rolls back two collections. Write integration tests against a **real replica set** with an active `MongoTransactionManager`/`ReactiveMongoTransactionManager`, reading back from the source to verify.

### Test 1: Rollback When Outbox Fails

1. Seed `orders` with `status=CREATED`, `version=4`.
2. Pre-seed an outbox `_id` collision so the second insert fails on unique constraint.
3. Call `PayOrderService.markPaid(...)` via **Spring proxy**, never on a manually `new`-ed instance.
4. Assert the method throws and the transaction rolls back.
5. Read back `orders`: `status` remains `CREATED`, `version=4`; no erroneous outbox event exists.

Be careful with Spring Test: if the test method itself is annotated `@Transactional`, observations can reflect the test's outer transaction and test-end rollback. Verify persisted state **after the transactional service call truly finishes** using an independent read path.

### Test 2: Atomic Success

- Use a fresh operation ID and matching version.
- Call the service; commit succeeds.
- Read back both `orders` and `outbox` under matching read concern.
- Assert version, event type, tenant, and operation ID—not just that no exception was thrown.

### Test 3: Two Writers at the Same Version

- Two independent clients/requests both send `expectedVersion=4`.
- Both execute through the real Spring service and transaction manager.
- At most one state transition succeeds per invariant; verify write conflict/rollback on the loser.
- On retry, verify idempotency and that no duplicate payment event is written.

### Test 4: Self-Invocation and Rollback Rules

- Invoke the annotated method through a proxy vs. deliberate self-invocation.
- Throw `RuntimeException` after update and verify rollback.
- Test checked exceptions with and without `rollbackFor`; do not assume both behave identically.
- Verify the component picks the right transaction manager when multiple exist.

### Test 5: Reactive Execution and Subscription

- Call a reactive service without subscribing to `Mono`: confirm zero I/O occurs.
- Subscribe to a valid chain and fail at the outbox insert step: verify update rollback.
- Test a flawed variant calling `subscribe()` internally in a test environment (never production) to observe the bug.
- Monitor Reactor Context and avoid arbitrary parallel execution within one transaction.

### Test 6: Commit Timeout and Primary Failover

- Use a multi-node replica set in an authorized test environment.
- Disrupt response delivery or isolate the primary during commit.
- Record `operationId`, timestamps, driver error labels, traces, and election events.
- When the client times out, **never assert the transaction rolled back**; read back source/outbox to confirm outcome, or mark `INCONCLUSIVE` if evidence is lacking.
- Resend the same operation ID and verify zero duplicate business side effects.

### Summary Matrix

| Scenario | What Must Be Proven | Common Mistake |
| --- | --- | --- |
| Standalone MongoDB | Multi-document transactions unsupported by deployment | Treating passing mocks as proof |
| Replica set | Real transaction with active session and right manager | Checking only that the annotation exists |
| Outbox insert fails | Order update rolls back atomically | Catching exception and letting update commit partially |
| Read concern/commit | Post-commit reads follow chosen policy | Assuming every secondary sees changes immediately |
| Checked exceptions | Rollback policy explicitly defined and tested | Assuming every checked exception rolls back automatically |
| Self-invocation | Proxy interception required in proxy mode | Calling `this.method()` expecting a transaction |
| Reactive chain | Commands share one subscription/context | Calling detached `subscribe()` |
| Concurrent updates | Two ops at same version never break invariants | Relying on snapshot isolation for everything |
| Lost commit response | Reconciliation path via operation ID | Concluding timeout = aborted |
| Outbox consumer fails | MongoDB source keeps valid commit; consumer retries | Deleting order to "roll back" Redis |
| Sharded deployment | Verified under real workload/topology/version | Extrapolating from single-node runs |

**Never run fault injection against shared production clusters.** Tests must observe whether requests reached the server, readback paths, and commit outcomes. Where evidence is incomplete, report `INCONCLUSIVE` instead of guessing PASS/FAIL.

## 14. Exercise: Building an Order API with Spring Data MongoDB

A Java system has:

- `orders` storing `Order` documents with `tenantId`, `status`, `version`, `totalMinor`, and `currency`.
- `outbox` storing `OrderPaid` events for post-commit worker delivery.
- Redis caching order status, Cassandra storing history, and Neo4j storing customer–order relationships. These stores **are outside the MongoDB transaction**.
- API `POST /orders/{id}/pay` accepting `operationId` and `expectedVersion`.
- Production runs a three-member MongoDB replica set; staging can use a Testcontainers replica set.

**Implementation Requirements:**

1. Configure `MongoTransactionManager` and `@Transactional` on a service performing conditional order update + outbox insert.
2. Explain why updating `status + version` on one document does not strictly need a transaction, and why adding outbox introduces the need.
3. Try self-invoking the `@Transactional` method within the same class and explain why proxy mode may skip the transaction.
4. Write a `ReactiveMongoTemplate` and `ReactiveMongoTransactionManager` variant ensuring all operations share one reactive chain.
5. Define rollback policies for business conflicts, checked exceptions, and schema/duplicate-key errors; never swallow exceptions.
6. Design an idempotency record by `tenantId + operationId` and a reconciliation flow for commit timeouts.
7. Design tests covering success, outbox failure rollback, two writers at same version, unknown commit, replica failover, and Redis consumers receiving duplicate events.
8. Explain when snapshot/majority settings are needed and why they do not extend transactions to Cassandra/Neo4j.

**Reference Solution Guidance:**

- Wire the manager explicitly from `MongoDatabaseFactory` and expose a public service method called through Spring proxy. Run `MongoTemplate`/repositories through the same factory so commands join the session-bound transaction.
- Conditionally update `_id + tenantId + status=CREATED + version=expectedVersion` and insert outbox in the same transaction. On zero matches, return business conflict and roll back; on infrastructure errors, preserve unknown-outcome handling if unverified.
- For repeated `operationId`, read the committed record and compare payload/tenant before replaying; never charge the gateway twice. Transactions protect only the MongoDB source; publishers/consumers operate `at-least-once` with deduplication/versioning.
- Reactive flows must compose and subscribe within one `Mono`/`Flux`, never calling nested `subscribe()`. Never pair blocking transaction managers with `ReactiveMongoTemplate`.
- Verify rollbacks by reading back the database after the transaction ends; never assume commit timeouts rolled back. Real replica sets are essential to verify behavior beyond single-document CRUD.

**Key Takeaways:** In Spring Data MongoDB, `@Transactional` works only when **the MongoDB deployment supports transactions, Spring selects the right transaction manager, operations share the session/context, and error paths are handled accurately**. It protects a MongoDB boundary—not replacing CAS, tenant authorization, idempotency, ambiguous commit handling, or cross-store coordination across Redis, Cassandra, and Neo4j. Use transactions only when invariants demand them and verify on real topologies.
