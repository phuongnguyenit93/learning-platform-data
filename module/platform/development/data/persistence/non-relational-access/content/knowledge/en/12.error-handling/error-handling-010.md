# Mapping Technical Exceptions to Understandable, Testable Application Outcomes

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **valid business outcomes**, **request errors**, **data conflicts**, **infrastructure failures**, **malformed stored data**, and **indeterminate write outcomes**.
- Translate MongoDB, Redis, Cassandra, and Neo4j driver exceptions into application-layer results without leaking database types, queries, credentials, or stack traces.
- Design an **error taxonomy**, typed outcomes, stable error codes, operation context, and clear HTTP contracts in Java.
- Decide retries by **operation, failure timing, and idempotency**, never relying solely on exception class names.
- Separate **READ** timeouts from post-**WRITE** timeouts where mutations may already have applied.
- Verify mappers via table-driven unit tests, integration tests, network-fault scenarios, and business-invariant checks.

## 1. Why Should Raw Driver Exceptions Never Reach the API?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access MongoDB, Redis, Cassandra, and Neo4j across document, key-value, wide-column, and graph models. Each driver defines its own exception hierarchy, whereas API callers only care about questions like:

- Does the order exist?
- Was the creation request a duplicate?
- Did someone else modify the order first?
- Should I retry, and could retrying cause a double effect?
- If a transfer timed out, did it actually succeed or not?

Consider this code:

~~~java
// Anti-pattern: leaks infrastructure errors and erases application semantics.
try {
    repository.createOrder(request);
    return ResponseEntity.ok("OK");
} catch (Exception error) {
    return ResponseEntity.status(500).body(error.toString());
}
~~~

This has several flaws:

1. A `MongoWriteException` from a unique index violation may map to a **business conflict**, not a generic 500.
2. A post-send `MongoTimeoutException` on a write leaves an **unknown outcome**; claiming "definite failure" and auto-retrying can create duplicates.
3. Redis `GET` returning `null` on a cache miss **is not** an exception and does not prove the record is absent from the source.
4. Cassandra LWT `[applied] = false` is an **unmet condition result**, not necessarily a driver failure.
5. Neo4j `MATCH` returning zero records may indicate an **unmatched graph pattern**, not a broken database.
6. `error.toString()` or driver messages can expose hostnames, collection names, indexes, queries, keys, or internal details clients should never see.

The goal is not "catch every exception." The goal is **preserving failure meaning across layers** so callers act accurately and tests can assert exact outcomes.

### 1.1. The Same Technical Signal Carries Multiple Interpretations

| Backend Signal | Context | Appropriate Application Outcome |
| --- | --- | --- |
| MongoDB query returns 0 documents | GET by ID on sufficiently fresh source | Not found at read time, if permitted to disclose |
| MongoDB conditional update matches 0 documents | Status change with `expectedVersion=7` | Could be not found, wrong tenant, version conflict, or invalid status; must distinguish |
| MongoDB duplicate key `11000` | Creating order with new business key | Resource conflict, or idempotency check if request is a retry |
| Redis `GET` returns nil | Cache read | Cache miss; read source if needed |
| Redis `SET NX` fails to set key | Claiming lock/resource | Condition unmet or already held, not Redis unavailable |
| Cassandra `[applied]=false` | Versioned LWT | Conditional conflict; never treat as write timeout |
| Neo4j `MATCH` returns no records | Finding node and relationship | Node **or** relationship may be missing, depending on Cypher query |
| Driver timeout on read | Query returned no result yet | Existence unknown; never turn into not found |
| Driver timeout on write | Request may have reached server | Write state **unknown**; inspect operation/version |

### 1.2. Two Distinct Contracts

The **storage contract** expresses database-level results: `matchedCount`, `wasApplied`, duplicate keys, network timeouts, constraint violations, empty result sets.

The **application contract** expresses use-case meaning: `ORDER_NOT_FOUND`, `ORDER_ALREADY_EXISTS`, `STALE_VERSION`, `PAYMENT_STATE_UNKNOWN`, `DEPENDENCY_UNAVAILABLE`.

A good adapter respects **both**. It avoids blanket mappings like "every timeout is 404" or "every duplicate is a system failure," while application services layer on context such as command type, expected version, tenant permissions, and idempotency keys.

## 2. Error-Handling Responsibilities Across Layers

~~~mermaid
flowchart TD
    Caller[HTTP / Event / Job] --> Controller[Controller / Consumer]
    Controller --> Service[Application service]
    Service --> Port[Domain-oriented port]
    Port --> Adapter[MongoDB / Redis / Cassandra / Neo4j adapter]
    Adapter --> Driver[Driver / Database]
    Driver -->|Result / Exception| Adapter
    Adapter -->|Storage outcome / failure| Port
    Port --> Service
    Service -->|Application result| Controller
    Controller -->|HTTP code / event outcome| Caller
~~~

**Adapters** should:

- Know the exact operation kind: read, insert, upsert, conditional update, delete, transaction commit.
- Decode driver results, classify technical exceptions, and preserve `cause` for internal logs.
- Never construct HTTP status codes inside the data access layer.
- Never auto-retry non-idempotent writes when application state is uncertain.

**Application services** should:

- Interpret `matchedCount=0`, unique conflicts, or version conflicts within the use case.
- Enforce invariants, authorization, and tenant boundaries.
- Own retry policies, fallbacks, idempotency, and reconciliation.
- Decide which errors translate into expected business outcomes.

**Controllers/consumers** should:

- Translate application outcomes into channel-appropriate statuses/codes.
- Emit stable, safe messages plus `requestId`/`operationId`.
- Never leak stack traces or connection details.

**Observability** tracks the full flow via correlation IDs, classified failure metrics, retry budgets, and traces without substituting for proper domain error handling.

## 3. Build Your Taxonomy Before Writing `catch`

### 3.1. Classification by Meaning

| Category | Example | Typical Handling |
| --- | --- | --- |
| **VALIDATION** | Wrong payload types, missing required fields | Reject request; never hit DB |
| **NOT_FOUND** | Valid lookup ID absent from appropriate source | Controlled absence outcome |
| **ALREADY_EXISTS** | Business key violates unique constraint | Return conflict or reconcile prior operation |
| **VERSION_CONFLICT** | CAS/conditional update failed | Re-read, consider merge, or return 409/412 |
| **BUSINESS_REJECTED** | Cannot transition `SHIPPED -> NEW` | Reject per state machine |
| **FORBIDDEN** | Actor lacks modification permissions | 403 or concealing 404 per contract |
| **RATE_LIMITED/OVERLOADED** | Overload, quotas, throttling | Backoff, shedding, clear messaging |
| **TEMPORARILY_UNAVAILABLE** | Disconnected, missing nodes/quorum, failover | Conditional retry or safe fallback |
| **READ_TIMEOUT** | No read result before deadline | Never infer entity absence |
| **WRITE_OUTCOME_UNKNOWN** | Write may have hit DB, ACK lost | Reconcile by operation ID; never assert failed |
| **BAD_STORED_DATA** | BSON/CQL/JSON property breaks schema | Raise internal data error; never fake 404 |
| **CONFIGURATION/PROGRAMMING_ERROR** | Broken query, codec error, bad driver config | Never retry blindly; fix code/config |

A failure carries **multiple dimensions**, not just one code:

1. **Kind:** which category applies?
2. **Operation:** READ, INSERT, CONDITIONAL_UPDATE, DELETE, or COMMIT?
3. **Knowledge:** definitely unapplied, applied, or uncertain?
4. **Retryability:** directly retryable, retryable only post-reconciliation, or forbidden?
5. **Scope:** isolated to one key/document, transaction, partition, or whole backend?

For instance, `TIMEOUT` only states a wait expired. On a **read**, no mutation awaits confirmation. On a **write** after dispatch, the outcome may be unknown. Those two cases **cannot** share one simplistic retry rule.

### 3.2. "Retryable" Differs from "Safe to Retry"

Backend recovery after a timeout is a **technical precondition** allowing attempts. **Business retry safety** depends on:

- Is the command idempotent?
- Is there an `operationId`/idempotency key?
- Does the client know the prior attempt failed to apply?
- Are version, expected state, or unique-key guards in place?
- Did the driver already retry internally?
- Were external side effects (emails, payments, messages) triggered?

For example, retrying MongoDB `$inc` or Redis `INCRBY` can double-increment; retrying creation when the server generates a new ID per call creates two entities. Marking `retryable=true` from the exception alone is never enough.

### 3.3. Disconnecting During a Write: Always Weigh Certainty

~~~mermaid
sequenceDiagram
    participant Java as Java service
    participant DB as Database
    Java->>DB: WRITE operationId=op-117
    DB->>DB: May have applied/committed
    DB--xJava: Response lost
    Note over Java: Timeout does not prove WRITE failed
    Java->>DB: Query by operationId or version
    DB-->>Java: Evidence of current state
~~~

When the driver proves a request **was never sent**, classify it as unexecuted. Without that proof, stay conservative and **never report definite failure** solely from a client exception.

## 4. Java 17: Named Result Types Instead of Raw Exceptions

### 4.1. Command Outcomes

Important writes can model three outcomes explicitly:

~~~java
enum ErrorCode {
    INVALID_INPUT,
    NOT_FOUND,
    ALREADY_EXISTS,
    VERSION_CONFLICT,
    BUSINESS_REJECTED,
    FORBIDDEN,
    DEPENDENCY_UNAVAILABLE,
    DATA_INVALID,
    INTERNAL_ERROR
}

record AppProblem(
        ErrorCode code,
        String safeMessage,
        boolean retrySuggested,
        String operationId) {}

sealed interface WriteOutcome
        permits Applied, Rejected, OutcomeUnknown {}

record Applied(long newVersion) implements WriteOutcome {}
record Rejected(AppProblem problem) implements WriteOutcome {}
record OutcomeUnknown(
        String operationId,
        String safeMessage) implements WriteOutcome {}
~~~

**`Applied`** is returned only when the operation met the adapter/use-case success criteria. **`Rejected`** covers proven rejections: validation errors, unmet conditional writes, or unique-key conflicts per contract. **`OutcomeUnknown`** captures cases where the command may have mutated the database yet proof is insufficient to claim success or failure.

Never map `OutcomeUnknown` to `Rejected(INTERNAL_ERROR)` where an outer layer might blindly retry, because doing so **erases the most critical signal**.

### 4.2. Separating Empty Reads from Read Errors

~~~java
sealed interface Lookup<T>
        permits Found, Missing, LookupFailed {}

record Found<T>(T value) implements Lookup<T> {}
record Missing<T>() implements Lookup<T> {}
record LookupFailed<T>(AppProblem problem) implements Lookup<T> {}

record OrderView(
        String id,
        String status,
        long version) {}
~~~

`Missing` has meaning only relative to the read path's contract. Reading **Redis cache**, `Missing` is a **cache miss**—do not turn it straight into resource `NOT_FOUND`. Reading from MongoDB source with proper freshness, the application service can validly return 404 when absent.

In simpler APIs, `Optional<OrderView>` for valid absence paired with **dedicated infrastructure exceptions** works too. What matters is **never returning the same `Optional.empty()` for both timeouts and absent records**.

### 4.3. Translating Adapter Failures into Application Outcomes

Internal storage-layer types:

~~~java
enum StorageFailureKind {
    DUPLICATE_KEY,
    CONDITION_FAILED,
    INVALID_OPERATION,
    UNAVAILABLE,
    TIMEOUT,
    DECODE_FAILURE,
    UNEXPECTED
}

record StorageFailure(
        StorageFailureKind kind,
        String backend,
        boolean writeMayHaveExecuted,
        Throwable cause) {}

final class FailureTranslator {
    private FailureTranslator() {}

    static WriteOutcome forWrite(
            StorageFailure failure,
            String operationId) {

        if (failure.writeMayHaveExecuted()
                && (failure.kind() == StorageFailureKind.TIMEOUT
                    || failure.kind() == StorageFailureKind.UNAVAILABLE)) {
            return new OutcomeUnknown(
                    operationId,
                    "Write outcome uncertain; reconciliation required");
        }

        return switch (failure.kind()) {
            case DUPLICATE_KEY -> new Rejected(new AppProblem(
                    ErrorCode.ALREADY_EXISTS,
                    "Resource or business key already exists",
                    false, operationId));
            case CONDITION_FAILED -> new Rejected(new AppProblem(
                    ErrorCode.VERSION_CONFLICT,
                    "Data changed; reload latest version",
                    false, operationId));
            case INVALID_OPERATION -> new Rejected(new AppProblem(
                    ErrorCode.INVALID_INPUT,
                    "Invalid request",
                    false, operationId));
            case UNAVAILABLE, TIMEOUT -> new Rejected(new AppProblem(
                    ErrorCode.DEPENDENCY_UNAVAILABLE,
                    "Storage service temporarily unavailable",
                    true, operationId));
            case DECODE_FAILURE -> new Rejected(new AppProblem(
                    ErrorCode.DATA_INVALID,
                    "Unable to process existing data",
                    false, operationId));
            case UNEXPECTED -> new Rejected(new AppProblem(
                    ErrorCode.INTERNAL_ERROR,
                    "Unable to complete request",
                    false, operationId));
        };
    }
}
~~~

This is a **taxonomy pattern**, not exception-catching logic for every driver. `writeMayHaveExecuted` must be populated by checking **operation phase and driver evidence**, never defaulting to `false` just because no ACK came back. When confirmed **never sent**, `UNAVAILABLE` can be a definite rejection; once sent and disconnected, preserve `OutcomeUnknown`.

Watch `DUPLICATE_KEY`: if a request retries with the **same idempotency key**, duplicate key may actually prove **the earlier write succeeded**. Look up the record by operation/payload fingerprint before raising a conflict. That logic belongs in the use case, never inferred from code 11000 alone.

### 4.4. Do Not Mix Domain Exceptions and Results Inconsistently

A codebase may choose:

- **Expected outcomes** (not found, version conflict, unmet condition) as typed result values.
- **Unexpected infrastructure failures** as normalized exceptions caught at the boundary.
- **Unknown write outcomes** as explicit types enforcing reconciliation workflows.

Alternatively, carry `Result<T, Error>` uniformly across layers. Just avoid returning `null` in one place, throwing exceptions in another, and returning an unexplained `false` elsewhere for identical cases. Establish a **consistent, testable contract**.

## 5. MongoDB: From Driver Results and Write Exceptions to Outcomes

### 5.1. Do Not Confuse Filter Mismatches with Infrastructure Errors

~~~javascript
db.orders.updateOne(
  {
    _id: "o-117",
    tenantId: "shop-a",
    status: "NEW",
    version: NumberLong(7)
  },
  {
    $set: { status: "PAID" },
    $inc: { version: NumberLong(1) }
  }
);
~~~

When `matchedCount = 0`, no exception occurs. Causes could be:

1. `_id` does not exist.
2. `tenantId` does not match.
3. Status is no longer `NEW`.
4. Version already changed.

The adapter knows only that **the combined filter didn't match**. The application service can run a follow-up read, **respecting scope and permissions**, to distinguish `NOT_FOUND` from `VERSION_CONFLICT`. When concealing other tenants' data, returning external 404 even when the internal reason is unauthorized can be the intended policy.

Never treat `modifiedCount == 0` as "not found": setting a field to its existing value matches the document without modifying it.

### 5.2. Duplicate Key Has a Specific Error Code

In MongoDB, duplicate keys normally report error code `11000`. Given a unique index:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderNoCanonical: 1 },
  { unique: true, name: "uniq_tenant_order_no" }
);
~~~

When two requests race with the same `orderNoCanonical` in one tenant, one succeeds and the other hits duplicate key. Still:

- Never parse **message strings** for `E11000` when the driver exposes structured integer codes.
- Never assume every duplicate key means colliding `orderNo`: `_id` or another unique index may have collided.
- Never leak index/collection names or sensitive key values to the API.
- On retries carrying `operationId`, check whether that exact operation already applied.

### 5.3. Java MongoDB Sync Driver: Illustrative Adapter

~~~java
import com.mongodb.MongoException;
import com.mongodb.MongoSocketException;
import com.mongodb.MongoTimeoutException;
import com.mongodb.MongoWriteConcernException;
import com.mongodb.MongoWriteException;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

final class MongoOrderCommands {
    private final MongoCollection<Document> orders;

    MongoOrderCommands(MongoCollection<Document> collection) {
        this.orders = collection.withWriteConcern(WriteConcern.MAJORITY);
    }

    WriteOutcome create(
            Document document,
            String operationId) {
        try {
            orders.insertOne(document);
            return new Applied(document.getLong("version"));
        } catch (MongoWriteException ex) {
            if (ex.getError().getCode() == 11000) {
                return new Rejected(new AppProblem(
                        ErrorCode.ALREADY_EXISTS,
                        "Order or key already exists",
                        false, operationId));
            }
            throw new StorageAdapterException(
                    "MongoDB rejected write", ex);
        } catch (MongoException ex) {
            if (ex instanceof MongoWriteConcernException
                    || ex instanceof MongoSocketException
                    || ex instanceof MongoTimeoutException) {
                return new OutcomeUnknown(
                        operationId, "Order creation status must be verified");
            }
            throw new StorageAdapterException(
                    "MongoDB command failed", ex);
        }
    }

    WriteOutcome changeStatus(
            String tenant, String id,
            long expectedVersion,
            String nextStatus,
            String operationId) {
        try {
            UpdateResult result = orders.updateOne(
                    Filters.and(
                            Filters.eq("_id", id),
                            Filters.eq("tenantId", tenant),
                            Filters.eq("version", expectedVersion)),
                    Updates.combine(
                            Updates.set("status", nextStatus),
                            Updates.inc("version", 1L)));
            if (result.getMatchedCount() == 0) {
                return new Rejected(new AppProblem(
                        ErrorCode.VERSION_CONFLICT,
                        "Update condition did not match",
                        false, operationId));
            }
            return new Applied(expectedVersion + 1);
        } catch (MongoException ex) {
            if (ex instanceof MongoWriteConcernException
                    || ex instanceof MongoSocketException
                    || ex instanceof MongoTimeoutException) {
                return new OutcomeUnknown(
                        operationId, "Update result unconfirmed");
            }
            throw new StorageAdapterException(
                    "MongoDB update failed", ex);
        }
    }
}

final class StorageAdapterException extends RuntimeException {
    StorageAdapterException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

This example assumes `_id` is a string, `version` is a `Long` inside `Document`, and validators checked `status`. It **conservatively** treats write socket/timeout/write-concern exceptions as needing reconciliation; server-selection errors proven pre-send could be marked unexecuted with evidence, though never guessed from the exception name alone.

`changeStatus` returns `VERSION_CONFLICT` on filter mismatch **as a simplified contract**. When APIs distinguish not-found, stale version, and wrong tenant, perform an authorized follow-up classification in the application service. Also reconcile duplicate keys on **same-operation retries** before returning 409.

### 5.4. Transaction Error Labels Are Dedicated Signals

In MongoDB transactions, drivers/servers emit labels such as:

- `TransientTransactionError`: transient error during a transaction eligible for driver-guided retry.
- `UnknownTransactionCommitResult`: **commit** outcome uncertain; apply commit-retry/reconciliation logic rather than blindly re-running all side effects.

Inspect structured driver labels/helpers rather than searching English phrases inside `getMessage()`. Helpers like `withTransaction` already perform eligible retries, so understand **what the driver did** before layering a second retry loop.

Never call payment gateways or send emails **inside a retryable transaction callback**, unless those side effects are genuinely idempotent. Use an outbox for integrations outside MongoDB.

### 5.5. BSON Mapping Errors Are Not "Not Found"

When a document stores `totalAmount` with the wrong type or lacks a field due to a bad schema migration, the read finds the document yet the mapper fails. That is **`BAD_STORED_DATA`**, not `NOT_FOUND`.

Distinguish clearly:

~~~text
find() returns 0 documents          -> lookup missing per read contract
find() returns doc, mapper fails    -> invalid stored data / schema mismatch
find() times out                    -> no read result obtained
find() returns stale version doc    -> result present, though potentially stale
~~~

Count mapping failures by `schemaVersion` and safe field names without logging full documents containing personal data.

## 6. Redis: Cache Misses, Unmet Conditions, and Command Errors

### 6.1. `nil` Is Not an Exception

Redis command:

~~~redis
GET order:shop-a:o-117
~~~

Returning `nil` means the key is absent **on the Redis node queried**. When Redis serves as a cache, that is simply a **cache miss**. The key might be unwarmed, expired by TTL, evicted, deleted, or waiting on a lagging replica. Never map this directly to `ORDER_NOT_FOUND` without reading the authoritative source.

~~~java
import io.lettuce.core.api.sync.RedisCommands;
import java.util.Optional;

final class RedisOrderCache {
    private final RedisCommands<String, String> redis;

    RedisOrderCache(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    Optional<String> cachedJson(String key) {
        String json = redis.get(key);
        return Optional.ofNullable(json);
    }
}
~~~

Lettuce synchronous `GET` returns `null` when absent. Cache adapters must separate **absent key**, `RedisCommandTimeoutException`/`RedisConnectionException`, and malformed JSON payloads into three distinct branches: **miss**, **infrastructure fault**, and **corrupted cache data**.

### 6.2. Conditional Command Outcomes

~~~redis
SET claim:shop-a:slot-7 op-117 NX EX 60
~~~

When `NX` fails because the key exists, that is an **unmet condition**, not a "broken Redis" exception. On Redis hashes:

~~~redis
HSET order:shop-a:o-117 status PAID
HGET order:shop-a:o-117 status
~~~

`HGET` missing a field returns nil, without implying the entire hash/key is absent—interpret reads accurately.

Under `WATCH` + `MULTI`/`EXEC`, an aborted transaction when watched keys mutate is an **expected concurrency conflict**, distinct from losing connectivity. A custom CAS Lua script might return:

~~~text
-1 = key absent
 0 = version conflict
 >0 = new version
~~~

These are **application script conventions**, not standard Redis error codes. Mappers must preserve the script's exact semantics.

### 6.3. Redis Driver Exceptions

Examples of Lettuce exceptions:

| Technical Signal | Safe Conclusion | What Never to Do |
| --- | --- | --- |
| `RedisCommandTimeoutException` on GET | Current cached value unknown | Silently convert to cache miss without a fallback policy |
| `RedisCommandTimeoutException` on INCR | Increment outcome uncertain | Immediately resend INCR without deduplication |
| `RedisConnectionException` | Redis connectivity problem | Return 404 pretending key "doesn't exist" |
| `RedisCommandExecutionException` | Server rejected command (e.g., WRONGTYPE, ACL/config) | Retry all command errors with the exact same payload |
| `GET` succeeds returning nil | Key absent at read target | Report Redis unavailable |
| CAS script returns conflict | App condition unmet | Turn into HTTP 500 |

Redis commands behave differently across connection pools, pipelines, transactions, and clusters. Handle `MOVED`, `ASK`, failovers, and `READONLY` via proper driver/topology support—never regex error messages to retry infinitely.

### 6.4. Cache Fallbacks Must Be Bounded

When Redis errors and MongoDB is the authoritative source:

~~~text
Redis GET timeout
  -> record cache-failure metric
  -> fall back to MongoDB only if policy permits
  -> cap concurrent fallbacks to avoid thundering herds
  -> never treat cache timeout as source not-found
~~~

Not every system can skip Redis: when Redis owns locks or sole session state, Redis failures may halt the use case safely instead. Base handling on **Redis's architectural role**, not just the product name.

## 7. Cassandra: LWT `[applied]`, Timeouts, Unavailable, and Invalid Queries

### 7.1. Empty Ordinary Reads Differ from Quorum Errors

CQL table:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

A full-partition-key `SELECT` may return zero rows—simply the lookup result at the **chosen consistency level**. If replicas lag, weak reads do not even prove the cluster lacks the record.

Conversely:

- `UnavailableException`: insufficient live replicas/nodes per Cassandra operation semantics.
- `ReadTimeoutException`: too few read responses arrived within deadline.
- `WriteTimeoutException`: insufficient write ACKs received; a subset of replicas may already have applied the mutation.
- `InvalidQueryException`: malformed query; normally a code/schema bug, never a reason for infinite retries.

Verify exact exception classes and hierarchies for your Cassandra/Java Driver version. **Never infer from a Cassandra exception that zero replicas wrote anything.**

### 7.2. LWT Returns a Conditional Result Instead of Throwing

~~~sql
UPDATE orders_by_id
SET status = 'PAID', version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000
IF version = 7;
~~~

In LWT, `[applied] = true` confirms the condition succeeded per operation semantics; `[applied] = false` signals an unmet condition. Java Driver 4:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.util.UUID;

final class CassandraOrderCommands {
    private final CqlSession session;
    private final PreparedStatement update;

    CassandraOrderCommands(CqlSession session) {
        this.session = session;
        update = session.prepare("""
            UPDATE orders_by_id
            SET status = ?, version = ?
            WHERE tenant_id = ? AND order_id = ?
            IF version = ?
            """);
    }

    WriteOutcome changeStatus(
            String tenant, UUID id,
            long expectedVersion,
            String newStatus,
            String operationId) {
        BoundStatement stmt = update.bind(
                newStatus, expectedVersion + 1,
                tenant, id, expectedVersion)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_SERIAL);

        try {
            ResultSet result = session.execute(stmt);
            if (!result.wasApplied()) {
                return new Rejected(new AppProblem(
                        ErrorCode.VERSION_CONFLICT,
                        "Version has changed",
                        false, operationId));
            }
            return new Applied(expectedVersion + 1);
        } catch (com.datastax.oss.driver.api.core.servererrors
                .WriteTimeoutException ex) {
            return new OutcomeUnknown(
                    operationId, "Reconcile LWT after timeout");
        } catch (com.datastax.oss.driver.api.core
                .DriverTimeoutException ex) {
            return new OutcomeUnknown(
                    operationId, "Reconcile sent command outcome");
        }
    }
}
~~~

Assumes datacenter RF/topology supports `LOCAL_QUORUM`/`LOCAL_SERIAL`. Production adapters must also classify `AllNodesFailedException`, `UnavailableException`, schema errors, connectivity faults, and pre-send timeouts rather than having only two `catch` clauses.

Some LWT operations return current column values alongside `[applied]=false`; those help interpret conflicts if typed cleanly and permitted for disclosure. **`wasApplied() == false` never automatically implies the row does not exist**.

### 7.3. Difference Between Consistency and Conditional Updates

Setting an ordinary `UPDATE` to `QUORUM` controls replica acknowledgments; it **does not create CAS**. Guarding versions or invariants requires `IF` predicates or appropriate domain mechanisms.

When a write timeout hits after partial replica application, keep **outcome unknown**; even a later LWT conflict does not prove the prior attempt failed, because **that earlier attempt may be what applied**. Pair operation IDs with proper reconciliation.

### 7.4. Interaction Between Driver Retries and Client Retries

Cassandra Java Driver ships with built-in retry policies. Before adding a `retry(3)` wrapper around calls, verify:

- Does the driver already retry that statement?
- Was query idempotence declared accurately?
- Does the statement touch counters, conditional updates, or side effects?
- What are the overall deadline, backoff, and jitter?
- Are retry storms prevented when the cluster slows?

Driver retry policies never understand business concepts like payments. **CQL statement idempotence** and **use-case idempotency** are not identical, especially when emitting events or calling external APIs.

## 8. Neo4j: Transaction Errors, Constraints, and Empty `MATCH` Results

### 8.1. Zero Records Does Not Mean a Broken Driver

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
MATCH (o)-[:HAS_SHIPMENT]->(s:Shipment)
RETURN o.uid AS orderId, s.uid AS shipmentId;
~~~

An empty result may mean `Order` is missing, or `Order` exists without a `HAS_SHIPMENT` relationship. If the use case must distinguish them, query the root node separately or use `OPTIONAL MATCH` after matching the root.

### 8.2. Constraint Violations Differ from Transient Errors

Neo4j groups technical exceptions by client errors, database errors, and transient states. A unique constraint rejecting two nodes with identical business keys maps naturally to `ALREADY_EXISTS`. Conversely, invalid Cypher syntax, missing parameters, or missing privileges are **not** valid business conflicts to turn blindly into 409.

Classify using **structured error codes** and Neo4j Driver exception types:

- Constraint violations map to business conflicts when matching an adapter-managed invariant.
- `ServiceUnavailableException` or `SessionExpiredException` indicate connection/session faults; during commit, outcomes may be unknown.
- `TransientException` may be eligible for managed-transaction retries.
- `ClientException` from broken Cypher is a code/config bug—do not lump it into user `INVALID_INPUT`.

Exact error codes can evolve across Neo4j versions; test mappings against your deployed version rather than parsing `getMessage()` text.

### 8.3. Java Driver: Transaction Callbacks Must Survive Re-Execution

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

final class Neo4jOrderLookup {
    private final Driver driver;

    Neo4jOrderLookup(Driver driver) {
        this.driver = driver;
    }

    boolean exists(String tenantId, String orderId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx -> tx.run("""
                MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
                RETURN count(o) > 0 AS present
                """, Values.parameters(
                    "tenantId", tenantId,
                    "orderId", orderId))
                .single().get("present").asBoolean());
        }
    }
}
~~~

This uses a managed read transaction. Driver errors can occur when opening the session, running the query, consuming results, or committing. Never do:

~~~java
// Anti-pattern: turns every Neo4j error into "node does not exist."
try {
    return lookup.exists(tenantId, id);
} catch (Exception ignored) {
    return false;
}
~~~

`executeWrite` in managed transactions retries callbacks on eligible transient failures. Keep **non-idempotent external side effects** out of callbacks. If a graph update commits yet the commit reply drops, reconcile operation/version before re-applying unsafe effects.

### 8.4. Guard Business Conflicts at Write Time

If two operators assign an order simultaneously, a plain `MATCH` followed by `SET` fails to protect invariants once another request modifies the node. Enforce transactions, version checks/locks, or properly scoped constraints. Return `VERSION_CONFLICT` when conditions fail; if a transaction errors on disconnect, never turn it into a conflict merely because the updated state isn't visible.

## 9. Mapping Errors to HTTP Without Leaking Internal Data

Reference mapping at the API boundary:

| Application Outcome | Common HTTP Status | Notes |
| --- | --- | --- |
| Create succeeds | `201 Created` | Optionally include `Location`/version |
| Valid source lookup finds nothing | `404 Not Found` | May intentionally conceal unauthorized resources |
| Deleted resource when API discloses deletion | `410 Gone` | Not mandatory for all soft deletes |
| Syntax/type-invalid payload | `400 Bad Request` | Return safe field violations |
| Syntactically valid yet violates domain rule | `422 Unprocessable Content` or `409` | Keep consistent across API |
| Duplicate business key | `409 Conflict` | Idempotent replays may return original outcome |
| CAS conflict without HTTP precondition header | `409 Conflict` | Include `VERSION_CONFLICT` code |
| `If-Match` mismatch | `412 Precondition Failed` | Pair with `ETag`/version |
| Endpoint requires precondition header, omitted | `428 Precondition Required` | When contract mandates preconditions |
| API rate limit hit | `429 Too Many Requests` | Include `Retry-After` if grounded |
| Dependency temporarily unavailable | `503 Service Unavailable` | Include `Retry-After` when justified |
| Gateway/upstream timeout | `504 Gateway Timeout` where appropriate | Never assert write didn't apply |
| Stored data/schema invalid | `500` or `503` per architecture | Log internally; expose no DB internals |
| Write outcome unknown | No single mandatory HTTP code | Prefer operation ID + lookup endpoint; `202` only if truly accepted for tracked async execution |

Never dump everything into `500`, and **never map server errors to `400`** simply because Neo4j's `ClientException` contains the word "Client."

### 9.1. Stable Error Response Examples

~~~json
{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "code": "VERSION_CONFLICT",
  "detail": "Data has changed. Please reload.",
  "requestId": "req-14ea"
}
~~~

This aligns with **Problem Details** structure plus `code` and `requestId` extensions. Document your exact schema and content type. **Never** return `sqlState`, raw stack traces, MongoDB shard hostnames, secret-bearing Redis keys, or messages like `"unique index on customer_ssn"` to clients.

Response for an indeterminate outcome:

~~~json
{
  "code": "WRITE_OUTCOME_UNKNOWN",
  "message": "Unable to confirm outcome yet. Check operation status.",
  "operationId": "pay-shop-a-o-117",
  "requestId": "req-14ea"
}
~~~

When `/operations/{operationId}` exists, clients can poll status instead of generating a new ID and re-submitting. Without genuine async tracking, **never** return `202 Accepted` pretending a durable workflow exists.

### 9.2. Avoid Information Disclosure Across Not Found and Forbidden

In multi-tenant systems:

~~~text
ORDER_NOT_FOUND in tenant A
ORDER_EXISTS_BUT_OWNED_BY_TENANT_B
~~~

can both return 404 to unauthorized callers to avoid leaking tenant B's existence. Internally, log the **safe classification** and correlation ID while preventing callers from enumerating IDs via differing error codes.

A database lookup missing a `tenantId` filter can still expose existence or data regardless of how clean the error mapper is. Enforce **authorization and tenant scoping** before and inside queries—never rely solely on error mapping for isolation.

## 10. Retries, Circuit Breakers, and Uncertain Write Outcomes

### 10.1. Decision Matrix by Operation Kind

| Operation | On Timeout | Safe Decision |
| --- | --- | --- |
| `GET` by ID | Read not completed | Bounded retry if policy allows; never return not found |
| Cache `SET` with key and fixed value | Value may have been set | Retryable if value unchanged, TTL/version policy and side effects safe |
| MongoDB `insertOne` with stable ID | Document may have been created | Query by ID/operation and payload before retrying |
| MongoDB `$inc` | May have incremented once | Never retry blindly; requires dedup / operation ledger |
| Redis `INCRBY` | May have incremented | Reconcile operation; never resend solely on timeout |
| Cassandra LWT | May or may not have applied | Inspect version/operation; never treat timeout as `[applied]=false` |
| Neo4j write transaction | May have committed | Use managed transactions cleanly with outcome tracking |
| Emit event / charge payment | External side effect may have run | Destination idempotency key + outbox/workflow |

### 10.2. Driver Retries and Application Retries Are Separate Layers

MongoDB Java Driver handles retryable reads/writes and transaction retries under supported configs. Cassandra Java Driver runs retry policies; Neo4j managed transactions retry transient faults. Redis clients manage reconnects and cluster routing per library.

Consequently, **one Java method invocation can represent multiple physical attempts**. Applications must know:

- Which conditions trigger automatic driver retries?
- Do those retries fit the operation and topology?
- Is business-level idempotency enforced?
- Does an overall timeout/deadline bound all attempts combined?

Wrapping every driver call in `while (true) retry();` turns brief hiccups into **retry storms**. Use retry budgets, exponential backoff, jitter, rate limits, and circuit breakers appropriately.

### 10.3. Circuit Breakers Do Not Mean Data Does Not Exist

When a dependency is unhealthy, a circuit breaker rejects calls as **`DEPENDENCY_UNAVAILABLE`**, never not-found. Optional caches may fall back to the source; authoritative payment stores may have to reject safely.

Never route **authorization checks, stock allocation, or payment verification** to stale replicas when primary reads are down unless the fallback provides strong contractual guarantees.

### 10.4. Definite Rejection Differs from Unknown Outcome

Keep these two distinct:

~~~text
DEFINITELY_REJECTED:
  Atomic condition failed, validation errored,
  or server clearly rejected before applying the write.

OUTCOME_UNKNOWN:
  Command may have reached/applied on server, yet client received
  no completion proof at the required ACK level.
~~~

Be especially careful on `COMMIT` timeouts: a failing call may already have mutated state. Reconcile via **stable operation IDs and source evidence**, never just checking whether one field happens to match the expected value.

## 11. Observability, Alerting, and Error Security

### 11.1. Two-Layer Logging: Public vs. Internal

**Public responses** contain only stable codes, safe messages, and request/operation IDs.

**Internal logs** can include:

~~~text
operation=order.changeStatus
backend=mongodb
failureKind=TIMEOUT
outcomeKnowledge=UNKNOWN
attempt=2
requestId=req-14ea
operationId=op-117
expectedVersion=7
durationMs=2040
~~~

Never log passwords, tokens, credentialed connection strings, sensitive raw keys, queries carrying personal data, or full documents. Log query shapes, operation names, and collection names within security policy boundaries.

### 11.2. Essential Metrics

| Metric | Question Answered |
| --- | --- |
| `storage_operations_total{backend,operation,outcome}` | How many reads/writes succeed, conflict, or fail availability? |
| `storage_operation_duration` p50/p95/p99 | Which backend or adapter shows rising latency? |
| `version_conflicts_total` | Are business conflicts spiking abnormally? |
| `write_outcome_unknown_total` | How many writes require reconciliation? |
| `write_reconciliations_total{result}` | Are reconciliations succeeding, pending, or needing intervention? |
| `retry_attempts_total` | Are retry storms or nested retries occurring? |
| `cache_fallback_total` | How much fallback load is a Redis issue pushing onto the source? |
| `bad_stored_data_total{schemaVersion}` | Which migration/codec is failing? |
| `dependency_circuit_state` | Which backends are currently tripped? |

Never use raw `orderId`, `tenantId`, `operationId`, or exception messages as high-cardinality metric labels. Keep correlation IDs in access-controlled traces/logs with defined retention.

### 11.3. Error Budgets and SLOs

Tracking raw `500` counts alone is blind: hiding timeouts inside `404` makes dashboards look clean while corrupting business behavior. Set explicit targets:

~~~text
99% of key lookups return valid data or evidence-backed missing
within the published latency budget.

100% of write timeouts that may have applied enter UNKNOWN
or reconcile with evidence before any retry.

Mis-mapping infrastructure faults to not-found rate must be 0 in tests.
~~~

These illustrate **quality contracts**, not universal defaults. Define exact workloads, measurement windows, and scopes per production service.

## 12. Contract-Based Mapper Testing

### 12.1. Pure Unit Tests for the Mapper

`FailureTranslator` in Section 4 needs no database connection to verify normalized fault-to-outcome mapping:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FailureTranslatorTest {
    @Test
    void duplicateKeyBecomesAlreadyExists() {
        StorageFailure failure = new StorageFailure(
                StorageFailureKind.DUPLICATE_KEY,
                "mongodb", false, new IllegalStateException());

        WriteOutcome result =
                FailureTranslator.forWrite(failure, "op-101");

        Rejected rejected = assertInstanceOf(Rejected.class, result);
        assertEquals(ErrorCode.ALREADY_EXISTS,
                rejected.problem().code());
        assertFalse(rejected.problem().retrySuggested());
    }

    @Test
    void sentWriteTimeoutRemainsUnknown() {
        StorageFailure failure = new StorageFailure(
                StorageFailureKind.TIMEOUT,
                "cassandra", true, new RuntimeException());

        WriteOutcome result =
                FailureTranslator.forWrite(failure, "op-102");

        OutcomeUnknown unknown =
                assertInstanceOf(OutcomeUnknown.class, result);
        assertEquals("op-102", unknown.operationId());
    }

    @Test
    void timeoutKnownBeforeSendIsNotUnknown() {
        StorageFailure failure = new StorageFailure(
                StorageFailureKind.UNAVAILABLE,
                "redis", false, new RuntimeException());

        WriteOutcome result =
                FailureTranslator.forWrite(failure, "op-103");

        Rejected rejected = assertInstanceOf(Rejected.class, result);
        assertEquals(ErrorCode.DEPENDENCY_UNAVAILABLE,
                rejected.problem().code());
    }
}
~~~

These test the **mapper contract**, not whether the driver actually emits `MongoWriteConcernException` or `WriteTimeoutException` in the wild. Cover that with adapter integration tests and fault injection.

### 12.2. Table-Driven Tests

Minimum matrix to cover:

| Adapter-Layer Input | Operation | Required Application Outcome |
| --- | --- | --- |
| Mongo duplicate key 11000 | CREATE | `ALREADY_EXISTS` or idempotency replay result |
| Mongo `matchedCount=0` | CONDITIONAL_UPDATE | Condition failed, classified further by domain |
| Mongo write concern timeout | WRITE | `OutcomeUnknown` unless proven unapplied |
| Redis GET nil | CACHE_READ | `CacheMiss`; never synthesize 404 |
| Redis command timeout | CACHE_READ | Controlled cache unavailable/fallback |
| Redis INCR timeout | NON_IDEMPOTENT_WRITE | Unknown outcome; never blindly re-increment |
| Redis WATCH conflict | CONDITIONAL_UPDATE | Version conflict, not unavailable |
| Cassandra LWT `[applied]=false` | CONDITIONAL_UPDATE | `VERSION_CONFLICT` |
| Cassandra `WriteTimeout` | WRITE | Unknown outcome if potentially applied |
| Cassandra `InvalidQuery` | READ/WRITE | Code/schema bug; never retry infinitely |
| Neo4j MATCH returns no record | READ | Pattern not matched, not a driver error |
| Neo4j uniqueness violation | CREATE | Business conflict if matching managed constraint |
| Neo4j session/commit timeout | WRITE | Preserve unknown state |
| Mapper finds wrong field type | READ | `DATA_INVALID`, not not-found |
| Missing tenant permission | READ/WRITE | Never disclose another tenant's resources |

Do not assert only `errorCode`. Also verify: **is auto-retry blocked/allowed properly, is `operationId` preserved, is the client payload safe, and was state left uncorrupted?**

### 12.3. Integration Tests with Real Databases and Drivers

Exercise each engine thoroughly:

**MongoDB:** create unique indexes and test duplicate inserts; run stale-version conditional updates; simulate failovers/timeouts in test environments; verify read preference and read concern.

**Redis:** test missing keys, TTL expiration, `WRONGTYPE`, mid-`WATCH` key edits, and timeouts on potentially executed `INCR`; verify fallback and TTL rules.

**Cassandra:** test LWT success/failure, RF and read/write CL settings, unavailable/timeout errors, invalid prepared statements; separate `[applied]` from exceptions.

**Neo4j:** test uniqueness constraints, empty `MATCH`, missing relationships, managed transaction retries, session errors, and causal bookmarks in clusters where supported.

**Note:** mocks cannot prove ACK semantics, rollbacks, replica lag, race conditions, timeouts, or unknown commit states. Run controlled fault injection in authorized test environments and verify **final source state**, not just exception counts.

### 12.4. Information-Security Tests

Construct synthetic exceptions containing:

~~~text
mongodb://user:secret@internal-host:27017
key=customer:private:ssn
token=secret-token
~~~

Pass them through the error mapper and HTTP serializer. Assert the response **never contains** `secret`, internal hostnames, stack traces, or queries with sensitive data—only stable error codes, safe messages, and request IDs. Enforce redaction and retention rules on internal logs as well.

### 12.5. Retry Stability Tests

Scenario:

```text
1. Client sends CREATE operationId=op-117
2. DB applies CREATE, response drops
3. Client receives TIMEOUT -> OutcomeUnknown
4. Client calls GET /operations/op-117
5. Service confirms operation succeeded
6. Client does not create a second order
```

Converse test:

```text
1. Write never reached DB, with solid evidence confirming it
2. Service reuses same operationId and entity ID
3. Retries per policy and confirms outcome
4. Zero duplicate external side effects emitted
```

Another vital integration test: **two requests using the same idempotency key with different payloads** must be rejected or resolved per contract, never accepted as two independent valid commands.

## 13. Design Scenario: Ordering Across Multiple Stores

A Java application uses:

- **MongoDB** for orders (`tenantId`, `orderNo`, `version`, payment status).
- **Redis** to cache orders and hold temporary state.
- **Cassandra** for tracking event history.
- **Neo4j** for order – shipment – route relationships.

Events:

1. User submits `POST /orders` with `SO-117`, `operationId=op-117`.
2. MongoDB creates the order, yet the client times out.
3. Client resends `POST` with the same `operationId` and payload.
4. Redis cache lacks the key.
5. Cassandra LWT updating a projection returns `[applied]=false`.
6. Neo4j query for shipment relationships returns zero records.

### 13.1. Questions

1. Should it immediately retry `insertOne` with a fresh ID? Why or why not?
2. When MongoDB returns duplicate key 11000 on retry, should it always return 409 or sometimes replay the prior result?
3. How does a Redis cache miss differ from `ORDER_NOT_FOUND`?
4. Is Cassandra `[applied]=false` a network error, missing row, or unmet CAS condition?
5. Does an empty Neo4j `MATCH` prove no Order exists?
6. If timeouts are handled by retrying the whole MongoDB → Cassandra → Neo4j chain, what effects can repeat?
7. Which error codes and details should the API return without leaking another tenant's data?
8. Write tests distinguishing `READ_TIMEOUT`, `WRITE_OUTCOME_UNKNOWN`, and `VERSION_CONFLICT`.

### 13.2. Solution Guide

**Question 1:** No. Keep `operationId` and business keys constant; look up the initial write at the authoritative source. Timeouts never prove creation failed.

**Question 2:** Duplicate key can reflect a retry of **the same already-committed operation**. When payload fingerprint and ownership match, replay the stored result; when another operation collided on the business key, return conflict.

**Question 3:** Redis is just a cache. `GET nil` means absent from cache; MongoDB may still hold the order. Use bounded fallback and never let cache misses bypass authorization.

**Question 4:** It is an **unapplied LWT conditional result**, not a write timeout. Check versions and contract rules to resolve conflict; never infer entity absence.

**Question 5:** No. The pattern may fail simply for lacking the relationship even when the `Order` node exists. Query the root node independently or use `OPTIONAL MATCH`, mindful of stale cluster reads.

**Question 6:** Duplicate orders, double-applied state increments, duplicate events, extra relationships, or repeated notifications without idempotency. Use outboxes, event IDs/versions, and idempotent consumers.

**Question 7:** Return stable codes (`ALREADY_EXISTS`, `VERSION_CONFLICT`, `DEPENDENCY_UNAVAILABLE`, `WRITE_OUTCOME_UNKNOWN`), safe messages, and request/operation IDs—never hostnames, queries, cross-tenant keys/IDs, or stack traces.

**Question 8:** Read-timeout tests must produce a read failure, not missing; post-send write-timeout tests must produce unknown outcome; LWT false / conditional mismatches must produce definite conflicts. Verify distinct retry policies across all three.

## 14. Production Readiness Checklist for Error Mappers

1. **Inventory every read/write path** and its verifiable success criteria.
2. **Establish a stable taxonomy:** validation, missing, conflict, unavailable, timeout, unknown, invalid data.
3. **Define explicit `outcome unknown`** for writes that may have executed.
4. **Never parse error message strings** when drivers expose structured codes/labels.
5. **Never expose raw technical exceptions** in controllers, events, or public SDKs.
6. **Never turn every empty query into not-found** on caches, secondaries, or projections.
7. **Never map every exception to `Optional.empty()` or HTTP 404**.
8. **Enforce tenant/permission filters** in queries alongside anti-enumeration policies.
9. **Decouple idempotency from retryability**; account for internal driver retries.
10. **Use versions/CAS/conditions** to distinguish conflicts from lost updates.
11. **Guard payload mappers** and track schema-mismatch errors explicitly.
12. **Apply deadlines, backoff, retry budgets, and circuit breakers** in production.
13. **Maintain operation IDs and reconciliation paths** for critical commands.
14. **Craft safe client messages** with stable error codes and request IDs.
15. **Emit categorized metrics** without high-cardinality sensitive IDs in labels.
16. **Unit-test mappers** and integration/fault-test real backend behavior.
17. **Test post-commit lost ACKs** before enabling automatic write retries.
18. **Verify end-to-end** that failures outside MongoDB/Redis/Cassandra/Neo4j never corrupt authoritative source state.

## Conclusion

**Mapping technical exceptions** is far more than converting `MongoWriteException`, `RedisCommandTimeoutException`, Cassandra LWT failures, or Neo4j `ClientException` into HTTP codes. A sound error mapper **preserves operation semantics**, separates expected outcomes from infrastructure faults, and never masks **indeterminate write outcomes** behind false failure claims. In Java services spanning MongoDB, Redis, Cassandra, and Neo4j, separate adapters, use cases, and API boundaries; combine typed outcomes, stable error codes, idempotency, versioning/conditions, and tests covering timeouts, conflicts, decoding errors, and replica/cache lag. When every outcome carries clear meaning backed by tests, systems become far easier to operate and avoid serious data corruption from naive exception handling.
