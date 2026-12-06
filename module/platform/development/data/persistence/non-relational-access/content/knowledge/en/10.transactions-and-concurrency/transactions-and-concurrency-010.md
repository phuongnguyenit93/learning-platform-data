# Separating Business Precondition Failures From Technical Failures

A Java service receives a request to transition an order from `CREATED` to `PAID`. If the order was already canceled, a business precondition is **not met**; if the order's version changed, that is a **concurrent conflict**; if MongoDB drops the connection, that is a **technical failure**; and if the write succeeded on the server while the response was lost, the execution outcome may be **indeterminate**. These four cases must never be collapsed into a single "Update failed" exception, because they demand different retries, HTTP responses, auditing, and recovery.

This lesson belongs to the **Transactions and Concurrency** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. In Java applications accessing document, key–value, wide-column, and graph models through MongoDB, Redis, Cassandra, and Neo4j, ensuring data correctness relies on more than transactions. Applications must interpret **conditional write** results accurately, distinguish business rejections from transport/driver errors, and recognize when commit cannot be determined.

After this lesson, learners will be able to:

- Precisely define operation preconditions, version conflicts, missing records, and invalid states.
- Represent business outcomes as explicit types instead of turning every unmet condition into an infrastructure failure.
- Accurately interpret MongoDB `matchedCount`/`modifiedCount`, Redis scripts, Cassandra LWT `[applied]`, and Neo4j transactions.
- Design retries, idempotency, and reconciliation workflows when a database reports a timeout or unknown commit outcome.
- Map outcomes to APIs, logs/metrics, and controlled concurrency and failover tests.

## 1. Distinguish "Not Permitted to Execute" From "Unable to Determine Outcome"

A business operation can end in distinct ways:

| Situation | Nature | Should immediately retry exact command? | Example |
| --- | --- | --- | --- |
| **Success** | Conditions met and operation acknowledged by database per config | No; duplicate requests should be idempotent | Transition `CREATED → PAID`, version 8 to 9 |
| **Business precondition not met** | Current state forbids the transition | No, unless a new business action applies | Order is already `CANCELLED` |
| **Concurrent conflict** | Version or condition no longer matches prior read | Re-read, recompute decision; never retry blindly | Client sent `expectedVersion=8` but actual is 9 |
| **Not found / unauthorized** | Object does not exist or lacks access | No technical retry; handle per contract and security policy | No matching order in authorized tenant |
| **Technical failure definitely not applied** | Command rejected before taking effect, with clear driver/server evidence | Retry only if root cause is recoverable and policy permits | Bad client config, rejected credentials |
| **Technical failure with indeterminate outcome** | Unknown whether server received/executed/committed | Must verify or guard with idempotency key before retrying | Timeout after sending update |
| **Data/integrity error** | Stored data violates expected schema/invariants | Do not retry like a network error | Missing `version` or invalid stored enum |

**Key point:** technical errors are not always "just retry and it works"; conflict errors are not always "server broken." An HTTP 409/412 response must represent a verified business outcome, never be emitted merely because an arbitrary write exception occurred.

### Payment Transaction Example

Suppose an order has:

```json
{
  "tenantId": "T-1",
  "orderId": "O-17",
  "status": "CREATED",
  "version": 8,
  "paymentOperationId": null
}
```

A request `PayOrder(orderId=O-17, expectedVersion=8, operationId=pay-701)` must satisfy:

1. Caller is authorized to act on the order in tenant `T-1`.
2. Order exists and is currently in `CREATED` state.
3. Current version equals 8.
4. The same `operationId` never creates two external payments.
5. If inventory/ledger updates on other entities are involved, dedicated transactions or coordination workflows must exist.

**CAS (compare-and-set)** in the data store can protect items 2–3 within atomic operation scope. CAS **does not automatically solve** items 4–5 if calling the payment gateway occurs outside the database or outside the same transaction.

## 2. Three Responsibility Layers: Domain, Application, and Persistence Adapter

An architecture can split responsibilities as:

```text
HTTP/gRPC request
      |
      v
Application use case
  - authorize, identify tenant and idempotency
  - coordinate transaction/operation
      |
      +----> Domain model
      |       - valid states, transition rules
      |
      +----> Repository port (contract)
              - conditional write with expectedVersion
                    |
                    v
              NoSQL adapter
              - MongoDB/Redis/Cassandra/Neo4j driver
              - translate technical results into clear outcomes
                    |
                    v
               Database
```

- **Domain** answers "do business rules allow this?": e.g., a canceled order cannot be paid.
- **Application** handles authorization, idempotency, step ordering, response mapping, and whether to re-read after conflict.
- **Adapter** knows condition/filter syntax and how to distinguish driver result codes vs. exceptions; never invents state rules.
- **Transport layer** returns responses per API contract; never leaks raw MongoDB/Cassandra/Neo4j/Redis technical exceptions straight to clients.

A condition like "version is still 8" lives in the application/repository contract, while **executing that condition atomically** lives in the adapter/engine. Both sides must align to avoid a `read → check → write` gap.

## 3. Explicit Outcome Types in Java

For state-changing operations, outcomes can be modeled with a sealed interface (Java 17+):

```java
import java.util.Objects;

public sealed interface PayOutcome
        permits PayOutcome.Applied, PayOutcome.Rejected,
                PayOutcome.Unavailable, PayOutcome.Unknown {

    record Applied(long newVersion) implements PayOutcome {
        public Applied {
            if (newVersion < 0) throw new IllegalArgumentException("version");
        }
    }

    record Rejected(Reason reason) implements PayOutcome {
        public Rejected { Objects.requireNonNull(reason); }
    }

    record Unavailable(String safeErrorCode) implements PayOutcome {
        public Unavailable {
            if (safeErrorCode == null || safeErrorCode.isBlank()) {
                throw new IllegalArgumentException("error code");
            }
        }
    }

    // Server may have committed; must look up by operationId.
    record Unknown(String operationId) implements PayOutcome {
        public Unknown { Objects.requireNonNull(operationId); }
    }

    enum Reason {
        NOT_FOUND,
        INVALID_STATE,
        VERSION_CONFLICT,
        NOT_ALLOWED
    }
}
```

This is an illustrative application outcome type; not every project must return `Unavailable` instead of throwing exceptions. What matters is **preserving information**: `Rejected` is used when unmet preconditions are verified; `Unknown` is reserved strictly for cases where commit status is unknown; `Unavailable` covers technical errors safely classified per contract.

Repository port example:

```java
public interface OrderStateRepository {
    // Atomically mutate under conditions the adapter can guarantee.
    ConditionalWriteResult markPaid(
        String tenantId,
        String orderId,
        long expectedVersion,
        String operationId
    );
}

public sealed interface ConditionalWriteResult
        permits ConditionalWriteResult.Applied,
                ConditionalWriteResult.ConditionNotMet {
    record Applied(long version) implements ConditionalWriteResult {}
    record ConditionNotMet() implements ConditionalWriteResult {}
}
```

The repository returns `ConditionNotMet` when **the conditional command was processed by the database and confirmed the condition was not satisfied**. It does **not** necessarily know whether the cause was missing record, wrong state, or wrong version. Finer classification requires an extra query, separated conditions, or a richer result protocol.

Connection failures, unknown outcomes, or corrupt data can be represented as standardized infrastructure exceptions (e.g., `TransientStoreFailure`, `UnknownWriteOutcome`, `StoredDataViolation`) or dedicated outcomes. **Never return `ConditionNotMet` from `catch (Exception)`.** Doing so turns a database outage into "the user did something wrong."

### Why a Boolean Is Not Enough

A `boolean pay()` method cannot tell whether `false` means wrong version, not found, or unreachable database. Even `Optional<Order>` fails to describe the outcome of a write. Using explicit types at key boundaries prevents the application layer from retrying a conflict like a timeout or returning HTTP 500 for a legitimate rejection.

Do not force every simple CRUD action into a complex state machine. Prioritize explicit typing for operations with important invariants, concurrency, and side effects.

## 4. MongoDB: Unmet Conditions Are Not a `MongoException`

MongoDB lets you place status and version into the `updateOne` filter. An operation on **one document** is atomic per engine semantics.

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class MongoOrderStateAdapter {
    private final MongoCollection<Document> orders;

    public MongoOrderStateAdapter(MongoCollection<Document> source) {
        this.orders = source
            .withReadConcern(ReadConcern.MAJORITY)
            .withWriteConcern(WriteConcern.MAJORITY)
            .withReadPreference(ReadPreference.primary());
    }

    public ConditionalWriteResult markPaid(
            String tenantId, String orderId, long expectedVersion) {
        UpdateResult result = orders.updateOne(
            and(
                eq("_id", orderId),
                eq("tenantId", tenantId),
                eq("status", "CREATED"),
                eq("version", expectedVersion)
            ),
            combine(
                set("status", "PAID"),
                inc("version", 1)
            )
        );

        if (result.getMatchedCount() == 0) {
            return new ConditionalWriteResult.ConditionNotMet();
        }
        return new ConditionalWriteResult.Applied(expectedVersion + 1);
    }
}
```

This code focuses on outcome classification and assumes `_id=orderId` with consistent numeric `version`. Because the update always increments version on match, `matchedCount=1` corresponds to a meaningful mutation in this design; for a `$set` with the exact existing value, `matchedCount=1` yet `modifiedCount=0` is a different valid case. If strict correctness is needed, verify acknowledged results, update conditions, and version overflow risks; never rely on `modifiedCount=0` alone to conclude a conflict.

**Distinguish two branches**:

- Driver returns a valid `UpdateResult` with `matchedCount=0`: the query was processed and **no document matched all conditions**. This is a conditional-write outcome, not a network failure.
- Driver **throws** an exception or request times out: analyze error type, dispatch stage, retryability, and whether the write may have succeeded. Never turn this into `matchedCount=0`.

Note that `w:"majority"` does not automatically guarantee transactions with Redis or a payment gateway, nor does read concern `majority` mean every query on every secondary instantaneously sees the new value.

### What Does "No Match" Mean?

The filter checks `_id`, `tenantId`, `status`, and `version`. When `matchedCount=0`, it could mean:

1. Order does not exist.
2. Order belongs to a different tenant.
3. Status is already `CANCELLED` or `PAID`.
4. Version was incremented by another request.

If the client needs a specific message, the application can re-read **within authorized scope** and determine `NOT_FOUND`, `INVALID_STATE`, or `VERSION_CONFLICT`. However, state may keep changing between the failed write and the classifying read. Thus, the re-read is **a fresh snapshot for messaging purposes**, not absolute proof of why the filter failed at the exact instant of the write.

If everything must be decided within one strongly guaranteed snapshot/transaction, design a transaction or conditional command suited to the engine and evaluate performance. For tenant-sensitive resources, you may intentionally return the same not-found code on unauthorized tenants to avoid leaking existence.

### Is Duplicate Key Always a Technical Error?

A `MongoWriteException` from a duplicate key can be a **business conflict** (e.g., creating an order with an existing idempotency key), yet it can also be a **design or integrity bug** if duplicates were unexpected. The adapter must know **which index** was violated and what it means. Never catch every duplicate key and return `409`; if `operationId` collided, you may need to look up the stored result and return the prior successful outcome.

## 5. Redis: Scripts Return Business Codes, Client Exceptions Are a Separate Channel

Redis executes each command atomically on one node, and Lua scripts combine condition checks with updates across eligible keys. For example, storing order status in a Redis hash with `status` and `version` fields.

Illustrative Lua script:

```lua
-- KEYS[1]: hash key
-- ARGV[1]: expected version, ARGV[2]: expected state
-- ARGV[3]: next state
if redis.call("EXISTS", KEYS[1]) == 0 then
  return 0   -- hash absent
end

local currentVersion = redis.call("HGET", KEYS[1], "version")
local currentState = redis.call("HGET", KEYS[1], "status")
if not currentVersion or not currentState then
  return -3  -- schema missing required fields: integrity error
end
if currentVersion ~= ARGV[1] then
  return -1  -- version conflict
end
if currentState ~= ARGV[2] then
  return -2  -- invalid state
end

local versionAsNumber = tonumber(currentVersion)
if not versionAsNumber then
  return -3
end
redis.call("HSET", KEYS[1],
           "status", ARGV[3],
           "version", tostring(versionAsNumber + 1))
return 1
```

With a controlled hash/version contract, the script performs checks and updates atomically on the node handling that key. Return codes:

| Code | Adapter interpretation | Category |
| ---: | --- | --- |
| `1` | Updated | Success |
| `0` | Hash does not exist | Not found, if key existence is authoritative |
| `-1` | Version mismatch | Conflict |
| `-2` | Invalid state | Business precondition |
| `-3` | Missing/invalid hash fields | Data error; do not auto-retry like network failure |

Example calling from Java using Lettuce, where `script` holds the exact Lua code above:

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisConditionalWriter {
    public static long apply(
            RedisCommands<String, String> commands,
            String script,
            String key, long expectedVersion,
            String expectedState, String nextState) {
        Long code = commands.eval(
            script,
            ScriptOutputType.INTEGER,
            new String[] { key },
            Long.toString(expectedVersion), expectedState, nextState
        );
        if (code == null) {
            throw new IllegalStateException("Missing Redis script result");
        }
        return code;
    }
}
```

**Caveat:** this example assumes small integer versions within Lua number exact-precision bounds. For very large versions, avoid `tonumber(version) + 1` rounding into floating-point, or choose a suitable representation. In Redis Cluster, multi-key scripts must respect hash slots; here only one key is used.

A client **timeout** when calling the script does not mean Redis returned `0`, `-1`, or `-2`. The server may have run the script and lost the response. On retry after timeout, if version incremented, the new attempt may return `-1`; never conclude the first attempt failed. Use an operation ID/idempotency marker or re-read state and evaluate side effects.

Redis also has its own replication/failover and durability semantics. A script running atomically on the primary does not make the data durable across all replicas or shared transactionally with other data stores.

## 6. Cassandra: LWT `[applied]` Is a Conditional Outcome, Not an Exception

Cassandra supports conditional mutations via **lightweight transactions (LWT)** using `IF`. It differs from regular updates and carries consensus overhead.

Keyed lookup schema example:

```sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id text,
    status text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Conditional update:

```sql
UPDATE orders_by_id
SET status = ?, version = ?
WHERE tenant_id = ? AND order_id = ?
IF status = ? AND version = ?;
```

Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraOrderStateAdapter {
    private final CqlSession session;
    private final PreparedStatement pay;

    public CassandraOrderStateAdapter(CqlSession session) {
        this.session = session;
        this.pay = session.prepare(
            "UPDATE orders_by_id SET status=?, version=? " +
            "WHERE tenant_id=? AND order_id=? " +
            "IF status=? AND version=?"
        );
    }

    public ConditionalWriteResult markPaid(
            String tenantId, String orderId, long expectedVersion) {
        var stmt = pay.bind(
            "PAID", Math.addExact(expectedVersion, 1),
            tenantId, orderId, "CREATED", expectedVersion
        ).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
         .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        Row row = session.execute(stmt).one();
        if (row == null) {
            throw new IllegalStateException("No LWT result");
        }
        if (!row.getBoolean("[applied]")) {
            return new ConditionalWriteResult.ConditionNotMet();
        }
        return new ConditionalWriteResult.Applied(expectedVersion + 1);
    }
}
```

Guarantees must be understood within your real **topology, local datacenter, and Cassandra version**; `LOCAL_QUORUM` and `LOCAL_SERIAL` are two separate settings. Do not use LWT for all writes by default if business conditions do not require it, as latency and throughput differ from ordinary write paths.

When `[applied]=false`, the server returned that the condition was not met. That is a valid conditional-operation result, **not** a `DriverTimeoutException`. Conversely, an LWT request timeout can happen when the change already committed or is about to commit; verify instead of treating it as `applied=false`.

### LWT `false` Does Not Specify the Exact Cause

Just like MongoDB, if the condition covers `status` and `version`, `[applied]=false` may mean missing row, wrong status, or wrong version. Some LWT responses return current values of relevant columns, though scope and mapping depend on the statement and driver. Never let controllers parse raw `Row` objects to produce business errors. Adapters must clarify semantics, especially since a subsequent read can observe further changes under contention.

Cassandra counter columns lack normal version-CAS semantics; retrying a counter increment after a timeout can double-increment. Never use counters to guard payment invariants merely because they contain the word "counter" or support updates.

## 7. Neo4j: Transactions Can Commit Even When `MATCH` Finds Nothing

Neo4j supports transactions over nodes/relationships within a database. A `MATCH/WHERE` query can match nodes meeting state and version conditions and `SET` properties; **returning zero rows does not mean the driver failed**.

Cypher example:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
WHERE o.status = 'CREATED'
  AND o.version = $expectedVersion
SET o.status = 'PAID',
    o.version = o.version + 1
RETURN o.id AS orderId, o.version AS newVersion
```

If nothing matches, the query returns no records; the adapter can return `ConditionNotMet`. If the server rejects the transaction, the network drops, or commit times out, that is a separate failure channel.

Java Driver example:

```java
import java.util.Optional;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jOrderStateAdapter {
    private final Driver driver;
    private final String database;

    public Neo4jOrderStateAdapter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public Optional<Long> markPaid(
            String tenantId, String orderId, long expectedVersion) {
        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx -> {
                var cursor = tx.run(
                    "MATCH (o:Order {tenantId:$tenantId, id:$orderId}) " +
                    "WHERE o.status='CREATED' AND o.version=$expectedVersion " +
                    "SET o.status='PAID', o.version=o.version+1 " +
                    "RETURN o.version AS newVersion",
                    parameters(
                        "tenantId", tenantId,
                        "orderId", orderId,
                        "expectedVersion", expectedVersion
                    )
                );
                if (!cursor.hasNext()) return Optional.<Long>empty();
                return Optional.of(cursor.next().get("newVersion").asLong());
            });
        }
    }
}
```

In this example, `Optional.empty()` is returned **only when the transaction completes normally and the query matched no rows**. Exceptions from `executeWrite` must never be turned into `Optional.empty()`. Transaction callbacks can be retried by the driver on eligible transient errors; do not call payment gateways or send emails directly from the callback assuming single execution.

**Concurrency warning:** a `MATCH ... WHERE version=... SET ...` query must not be claimed as strong CAS across all concurrent histories without checking locking behavior and condition evaluation timing on your Neo4j version. For critical invariants, use a **conditional check under appropriate write locks/transactions**, design version increments carefully, and test two concurrent writers targeting the same version on the target cluster. This snippet illustrates "no match" vs. "exception," not a formal proof of linearizability.

If you need to distinguish "no node" from "node exists with wrong state," re-query or expand the locked/guarded transaction logic. On a subsequent read, data may have changed again. In multi-step graphs, conditions can also involve relationship existence, soft-deleted nodes, or uniqueness constraints; each case merits explicit business codes where needed.

## 8. Classifying Technical Exceptions Without Masking Write Outcomes

Many drivers throw exceptions for scenarios lacking a valid query result. Yet never write `catch (RuntimeException e) { return CONFLICT; }`. A technical error classifier must rely on trustworthy evidence:

| Group | Examples | Recommended behavior |
| --- | --- | --- |
| **Configuration/authentication error** | Wrong endpoint, TLS certificate, credentials, database permissions | Do not retry indefinitely; raise ops alert and return appropriate error |
| **Data/schema error** | Wrong field type, unexpected constraint, codec failure | Investigate/migrate or handle integrity; never treat as user conflict |
| **Transient error before dispatch** | Pool exhausted / cannot borrow connection, when confirmed unsent | Bounded retry, backoff/jitter, honor deadlines |
| **In-flight request failure** | Network reset, response timeout, leader switch | Outcome is **UNKNOWN** unless protocol/driver gives stronger proof |
| **Retryable server error** | Busy/overload, eligible transient errors | Retry only when operation is idempotent or unknown outcomes are controlled |
| **Storage-layer conflict** | Duplicate key, unique constraint, optimistic locking | Classify as business conflict **only if** violation maps to a defined invariant |

For example, if unique key `(tenantId, externalOrderId)` collides, that may be a duplicate order-creation request. If `(tenantId, email)` collides, a user picked an already-used email. Yet a duplicate key exception on an unexpected internal index may be a deployment/schema bug. The adapter must know the constraint source and idempotency contract before mapping to `Rejected`.

### Limits of Automatic Retries

Drivers may auto-retry certain operations (depending on engine, version, config, and error class). Adding retries at the repository and again at the HTTP gateway can multiply attempts beyond expectations. For conditional updates, if the first call committed yet lost its response, retrying with the same `expectedVersion` can return "condition not met." Immediately returning 409 tells the client it failed even though **their own request succeeded**.

A safer rule:

1. Every business command carries a stable `operationId` across attempts.
2. Before or inside the source transaction, record the operation marker/ensure idempotency per design.
3. If the outcome is ambiguous, look up results by `operationId` or inspect source state and related side effects.
4. Retry only when what may repeat and how duplicates are handled are clear.
5. Enforce retry limits, deadlines, and ways to report in-progress/indeterminate states.

## 9. Application Flow and HTTP Mapping

A Java service can branch cleanly:

```text
Client -> PayOrder(operationId, expectedVersion)
  |
  v
Authorize tenant/order + validate request
  |
  +-- unauthorized -> NOT_ALLOWED / 404 per concealment policy
  |
  v
Repository conditional write
  |
  +-- APPLIED ----------------------> 200/204, or 202 if async steps remain
  |
  +-- CONDITION_NOT_MET -----------> read/inspect (if permitted)
  |                                   |
  |                                   +-- absent -> 404
  |                                   +-- wrong state -> 409
  |                                   +-- wrong version -> 412 (If-Match) / 409
  |
  +-- TECHNICAL FAILURE -----------> classify transient / invalid config
  |                                   -> 503/500 per contract
  |
  +-- UNKNOWN COMMIT --------------> reconcile by operationId
                                      -> status endpoint / 202 if processing
                                         was durably recorded
```

Example outcome mapping:

| Verified outcome | Illustrative HTTP | Condition |
| --- | --- | --- |
| Change completed | `200 OK` / `204 No Content` | Only once mandatory side effects reach promised level |
| Request durably accepted and still processing | `202 Accepted` | Tracking ID/status endpoint exists; never falsely claim done |
| Object absent within authorized scope | `404 Not Found` | May be used to hide cross-tenant existence |
| Unauthorized to perform action | `403 Forbidden` or `404` | Per existence-disclosure and authorization policy |
| Invalid state | `409 Conflict` | E.g., order already canceled |
| `If-Match` precondition mismatch | `412 Precondition Failed` | HTTP conditional request contract |
| Required precondition omitted | `428 Precondition Required` | When API mandates client-supplied preconditions |
| DB temporarily unavailable | `503 Service Unavailable` | No sensitive details; can hint safe retry |
| Implementation or unexpected data bug | `500 Internal Server Error` | Log/alert; never disguise as 409 |
| Commit outcome unverified | Status response with `operationId` per contract | Never force 409/503 or 202 without durable processing guarantee |

**One note:** `202 Accepted` applies only when the server actually **accepted a trackable/persisted job**. An ambiguous database timeout **does not automatically create** a durably recorded job. Without a status lookup mechanism, the API must state the uncertain outcome and guide the client to verify rather than promising work will continue.

### Should Repeated Commands Return the Same Result?

Yes, when supported. With the same `operationId`, if querying the idempotency record confirms the prior payment succeeded, return the stored success response without calling the payment provider again. For a brand-new request trying to pay an already `PAID` order, policy may return a conflict or treat it as a no-op, yet you must distinguish **resending the same operation** from **a new operation**.

## 10. Beyond a Single Database: Business Preconditions Must Still Hold

Suppose MongoDB holds orders, Redis caches status, Cassandra stores the event stream, and Neo4j stores customer–order links. The transition flow:

```text
Order command
   |
   v
MongoDB: conditional update Order (authoritative source)
       + outbox event if same transaction is supported
   |
   v
Event: OrderPaid(orderId, version, operationId)
   |---------------|------------------|
   v               v                  v
Redis cache     Cassandra log      Neo4j projection
   |               |                  |
   +---------------+------------------+
                   |
                   v
        Reconcile / replay / monitor
```

MongoDB confirming `APPLIED` does **not** mean Redis/Cassandra/Neo4j are updated yet. Those stores may time out, consumers may duplicate, or updates may arrive out of order. Never turn a cache sync failure into "undoing" a business action that succeeded at the source without an explicit compensation mechanism.

A design approach:

- **Authoritative source:** keeps invariants and `operationId` inside a transaction boundary with adequate guarantees.
- **Outbox/CDC:** emits replayable changes after source commit; never triggers external side effects before source acknowledgment.
- **Idempotent consumers:** track `eventId`/`version`; ignore already-processed or older events.
- **Read models:** declare update lag and which fields can be stale; strict domain APIs read the source.
- **Compensation:** when multi-step flows truly require undoing, define forward states, compensatable failures, and non-rollbackable conditions (e.g., settled funds).

**The difference:** an unmet condition in MongoDB may require returning a conflict; a Redis cache invalidation failure after MongoDB committed is typically a **derived sync error** requiring independent retry/reconciliation. Never collapse both behind a single `success=false` flag.

## 11. Testing: Refuting Confusion Between `false` and Exceptions

### Test Matrix

| Scenario | Domain/application expectation | What must never happen |
| --- | --- | --- |
| State `CREATED`, matching version | `APPLIED`, version increments by 1 | Duplicate update without idempotency check |
| State `CANCELLED` | `INVALID_STATE` or classified conditional failure | Spurious driver exception |
| Version changed by another writer | `VERSION_CONFLICT`, reload guidance | Blind retry with stale data |
| Record does not exist | `NOT_FOUND` or non-disclosing status per policy | Leaking ID/tenant via error details |
| Two writers with same expectedVersion | At most one operation succeeds per CAS contract | Both pay the order |
| Timeout before clear outcome | `UNKNOWN` when evidence is insufficient | Guessing `CONFLICT`/`SUCCESS` |
| Write succeeded yet response lost | Reconcile by `operationId` to recover exact outcome | Retrying payment gateway twice |
| Redis hash missing version field | Observable integrity error | Treating as unmet business condition |
| Cassandra `[applied]=false` | Conditional rejection | Logging outage severity or retrying infinitely |
| Neo4j query matches nothing | Valid empty result after successful transaction | Mapping to database unavailable |
| Driver auth/codec/schema error | Properly typed infrastructure/deployment error | Returning 409 and blaming the user |
| Cache consumer fails after source commit | Source keeps outcome; consumer retries/reconciles | Reporting source write rolled back |

### Contention Test

1. Seed order with `status=CREATED`, `version=8`, and no processed payment operation.
2. Create two independent Java clients/connections and use a barrier to send conditional updates for version 8 simultaneously.
3. Verify **at most one** client is confirmed applied by the engine; re-read source state and version.
4. Repeat with fault injection: drop the response after the server receives the command, forcing one client to time out.
5. Verify the program **does not** turn the timeout into `ConditionNotMet`, and can reconcile via operation ID or source state.
6. If a payment gateway exists, use a stub counting calls and checking idempotency keys to prove no double charge occurs for one operation.

Mock repositories test mapping logic, yet **do not prove atomicity or concurrency semantics of real engines**. MongoDB/Cassandra/Redis/Neo4j tests need real databases or Testcontainers/test clusters; failover tests require topologies supporting those failure modes and cannot be proven with standalone mocks.

### Fault Injection Requires an Oracle

For every operation, record `operationId`, `expectedVersion`, before/after states, call and reply timestamps, read path, and exception types (with secrets redacted). Test verdict labels:

- **PASS:** outcomes match invariants with full observed evidence.
- **FAIL:** a violating history is proven, such as two requests both charging.
- **INCONCLUSIVE:** missing evidence to decide (e.g., timeout without operation ID and lost logs).

Never write tests like "on timeout, assert zero changes," because that is precisely the assumption you must verify.

### Logging and Metrics

Emit distinct labels:

- `business_precondition_failed{reason=state|version|missing}`;
- `store_failure{kind=timeout|auth|unavailable|integrity}`;
- `unknown_commit_outcome`;
- `duplicate_operation_reconciled`;
- `conditional_write_latency` and `conditional_write_conflicts`.

Avoid putting `tenantId`, `orderId`, or `operationId` directly into high-cardinality metric labels; keep them in access-controlled logs/traces. Never log passwords, connection strings with tokens, or full sensitive payloads.

## 12. Scenario Exercise: Seat Reservation Across Four NoSQL Models

A Java ticketing service needs to reserve `seatId=S-42` for exactly one customer. API:

```text
POST /reservations
{
  "seatId": "S-42",
  "userId": "U-9",
  "expectedVersion": 14,
  "operationId": "reserve-7001"
}
```

Source data shows the seat is `AVAILABLE`, version 14. Two people may try reserving simultaneously. The system may use a MongoDB document, Redis hash, Cassandra row with LWT, or Neo4j node/relationship per query needs; it does not need to use all four by default.

**Requirements:**

1. Define at least four outcomes: `RESERVED`, `SEAT_ALREADY_TAKEN`, `VERSION_CONFLICT`, `UNKNOWN_COMMIT`; explain when they cannot be separated from a single command alone.
2. Write the MongoDB `updateOne` condition on `seatId + status + version`; explain `matchedCount=0` vs. driver exceptions.
3. Sketch a Redis Lua script returning distinct codes for missing key, wrong version, and seat already taken; explain limits during primary failover.
4. Write a Cassandra conditional update `IF status='AVAILABLE' AND version=14` and distinguish `[applied]=false` from LWT timeouts.
5. For Neo4j, propose a transaction locking and checking seat status before creating the reservation relationship; do not claim an arbitrary `MATCH/WHERE/SET` prevents double-booking without concurrency tests.
6. Design an `operationId` mechanism so repeated requests never create a new reservation; explain how stored outcomes are returned.
7. Propose a test table: two concurrent requests, retry after lost response, wrong tenant, schema-corrupted stored data, and cache sync failure after source success.

**Solution hints:**

- In MongoDB, a single atomic update filtering on seat key, `AVAILABLE` status, and version 14 lets at most one writer succeed on the same document; include tenant scope and increment version.
- In Redis, Lua combines checking and writing on the seat key. Negative/positive codes are conditional outcomes **when the script returns normally**; timeouts produce no return code.
- In Cassandra, use LWT to guard the condition on the properly partition-keyed row, inspect `[applied]`, and design safe retries around operation IDs.
- In Neo4j, use proper uniqueness constraints, transactions/locks, and real two-writer tests; reservation relationships have their own lifecycle and rules.
- If handling payment after reservation, that is a multi-step workflow: require `RESERVED/PAYMENT_PENDING/CONFIRMED/EXPIRED` states, payment idempotency, expirations, and failure compensation. Never treat a Redis or MongoDB transaction as spanning the payment gateway.

**Key takeaway:** when business preconditions are not met, the database can return **a valid result that applies no change**; when technical failures occur, the client may **not know whether the change applied or not**. Separating those two cases cleanly is the foundation of safe transactions, concurrency handling, controlled retries, and reliable APIs across all NoSQL systems.
