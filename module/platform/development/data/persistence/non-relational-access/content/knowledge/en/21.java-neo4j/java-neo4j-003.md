# Managed Transactions and Callback Re-execution

## Learning Objectives

After this lesson, you will be able to:

- Explain **managed transactions** in the Neo4j Java Driver and why `Session.executeRead(...)` or `Session.executeWrite(...)` may **invoke the transaction callback multiple times** upon retryable errors.
- Distinguish managed transactions, **explicit transactions**, and **auto-commit queries**, including ACID scope, routing, commit/rollback conditions, and how `Result` is consumed.
- Write Java using `Driver`, `Session`, `TransactionContext`, parameterized Cypher, and **materialized DTO** return values without carrying live `Result` instances outside the callback.
- Distinguish **a single callback invocation** from **a committed business transaction**; avoid external side effects outside Neo4j, fresh random IDs, counters, or shared cache mutations that are unsafe on callback replay.
- Design **idempotency keys, unique constraints, operation receipts**, payload fingerprint checks, and reconciliation workflows when commit outcome is unknown.
- Handle timeouts, transient errors, conflicts, connection drops, deadlocks, retry budgets, and domain errors accurately.
- State the limits of Neo4j transactions with respect to Redis, Cassandra, MongoDB, message brokers, emails, and asynchronously synchronized read models.
- Test concurrent writers, callback retries, duplicate write prevention, causal bookmarks, cluster routing, and post-commit response loss.

## 1. A Transaction Callback Does Not Necessarily Run Only Once

The **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module explores Java access to MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph), along with evaluating indexing, transactions, consistency, scalability, and error handling.

In the **Java and Neo4j** chapter, the Neo4j Driver provides a very convenient API:

~~~java
try (var session = driver.session()) {
    String result = session.executeWrite(tx -> {
        // Run Cypher inside a driver-managed transaction.
        return "done";
    });
}
~~~

The critical keyword is not merely `executeWrite`, but **managed transaction**: the driver manages starting the transaction, executing the callback, committing or rolling back, and **retrying the entire callback on eligible failures** according to its retry policy and retry time budget.

Therefore, this callback:

~~~java
session.executeWrite(tx -> {
    graphUpdate(tx);
    sendWelcomeEmail();  // DANGEROUS!
    return true;
});
~~~

is unsafe. If Neo4j reports a retryable error after the email has been sent, the driver may **re-run the callback**, sending the email multiple times. If Neo4j commits and then the response is lost, the application must also handle an unknown outcome rather than assuming the DB did not write.

### 1.1. The Right Mental Model

~~~mermaid
sequenceDiagram
    participant J as Java service
    participant D as Neo4j Driver
    participant N as Neo4j
    J->>D: executeWrite(callback)
    D->>N: BEGIN transaction attempt 1
    D->>N: Cypher from callback
    N-->>D: Transient/retryable failure
    D->>N: Rollback/cleanup attempt 1
    Note over D: Driver decides retry is still eligible
    D->>N: BEGIN transaction attempt 2
    D->>N: Callback re-invoked Cypher
    N-->>D: Query OK
    D->>N: COMMIT
    N-->>D: Commit OK
    D-->>J: Result from successful attempt
~~~

This diagram illustrates **one possible scenario**; it does not guarantee every error is retried nor that every prior attempt rolled back cleanly when the server disconnects.

### 1.2. Three Meanings That Must Never Be Equated

| Concept | Question Answered | What Cannot Be Inferred |
| --- | --- | --- |
| **Callback invocation** | How many times did Java run the lambda? | How many times Neo4j committed |
| **Transaction commit** | Did one Neo4j transaction commit? | That HTTP/email side effects ran exactly once |
| **Business operation** | How many times should business command `op-117` take effect? | That the driver automatically deduplicates by operation ID |

**A callback may be re-invoked; Neo4j data may roll back on an attempt; side effects outside the database do not roll back automatically.** Consequently, transaction callbacks must be designed to be replay-safe.

## 2. Three Ways to Execute Cypher from the Java Driver

### 2.1. High-Level Comparison

| Approach | Illustrative API | Best Suited For | Notes |
| --- | --- | --- | --- |
| **Auto-commit query** | `session.run(cypher, params)` | One simple query | Commit tied to lifecycle/result consumption; does not wrap multiple queries |
| **Explicit transaction** | `session.beginTransaction()` | Manual control over commit/rollback and steps | App owns commit, rollback, timeout, and retry |
| **Managed transaction** | `session.executeRead(tx -> ...)`, `executeWrite(tx -> ...)` | Multi-Cypher logic needing managed transaction & retry | Callback may re-execute; must be replay-safe |

Neo4j also offers high-level APIs like `Driver.executableQuery(...)` in modern Driver releases, with its own execution, routing, parameter, and transaction management features. This lesson focuses on **managed transaction callbacks**; do not assume every execution API shares the exact same contract.

### 2.2. Auto-commit: One Query, Own Lifecycle

~~~java
try (var session = driver.session()) {
    var result = session.run("""
        MATCH (d:Device {key: $key})
        RETURN d.status AS status
        """, org.neo4j.driver.Values.parameters(
                "key", "factory-a|pump-07"));

    String status = result.single()
            .get("status").asString();
}
~~~

`session.run(...)` runs a query in an **auto-commit transaction**. For lazy results, pay attention to **consuming `Result` and session lifecycle**—never close the session and then try to iterate results.

Do not chain:

~~~java
session.run("MATCH ... RETURN ...");
session.run("MATCH ... SET ...");
~~~

and assume the two queries run in the **same ACID transaction**. If business logic requires atomic commit/rollback together, use a managed or explicit transaction.

### 2.3. Explicit Transaction: Caller Controls Termination

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Transaction;
import org.neo4j.driver.Values;

final class ExplicitNeo4jExample {
    static void changeStatus(
            Driver driver, String deviceKey, String nextStatus) {

        try (Session session = driver.session();
             Transaction tx = session.beginTransaction()) {

            long changed = tx.run("""
                MATCH (d:Device {key: $key})
                SET d.status = $status
                RETURN count(d) AS changed
                """, Values.parameters(
                    "key", deviceKey,
                    "status", nextStatus))
                .single().get("changed").asLong();

            if (changed != 1) {
                throw new IllegalStateException(
                        "Expected exactly one device");
            }

            tx.commit();
        }
    }
}
~~~

With an explicit transaction, **the application decides** when to call `commit()`. If uncommitted when closed, uncommitted work rolls back according to lifecycle semantics. The app must implement **retries where appropriate**, never assuming `beginTransaction` will automatically retry a lambda because it has no managed lambda.

A `commit()` returning an error after sending the request **does not always prove** the commit failed. Handling unknown outcomes still requires idempotency/reconciliation.

### 2.4. Managed Transaction: Driver Manages Attempts

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

final class ManagedNeo4jExample {
    static long countDevices(Driver driver, String tenantId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run("""
                    MATCH (d:Device {tenantId: $tenantId})
                    RETURN count(d) AS total
                    """, Values.parameters(
                            "tenantId", tenantId))
                  .single().get("total").asLong()
            );
        }
    }
}
~~~

The driver may start a new transaction and re-invoke the callback on retryable errors. **There is no guarantee that the callback runs exactly once.**

### 2.5. API Naming Across Driver Generations

Older applications may use `readTransaction`/`writeTransaction`. In modern Neo4j Java Driver versions, prefer `executeRead`/`executeWrite` per the corresponding API and check version migration notes. Do not blindly rename methods via search-and-replace if legacy code depended on different transaction config or behaviors.

Java examples in this lesson follow **modern Neo4j Java Driver 5/6** style using `org.neo4j.driver.*`; match your dependency version to your deployed Neo4j server and Spring Data Neo4j versions.

## 3. Properly Scoping Driver, Session, and Transactions

### 3.1. One Long-Lived Driver, Many Short-Lived Sessions

~~~java
import java.time.Duration;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Config;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jApplication implements AutoCloseable {
    private final Driver driver;

    public Neo4jApplication(
            String uri, String user, String password) {
        Config config = Config.builder()
                .withMaxTransactionRetryTime(
                        Duration.ofSeconds(15))
                .build();

        this.driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password), config);
        driver.verifyConnectivity();
    }

    public String getStatus(String deviceKey) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx ->
                    tx.run("""
                        MATCH (d:Device {key: $key})
                        RETURN d.status AS status
                        """, org.neo4j.driver.Values.parameters(
                            "key", deviceKey))
                        .single().get("status").asString());
        }
    }

    @Override
    public void close() {
        driver.close();
    }
}
~~~

`Driver` manages connection pools and routing metadata, making it suitable for sharing across requests. **`Session` is not an object to be used concurrently from multiple threads**; create a session per unit of work/transaction. Never create a new `Driver` for each HTTP request.

### 3.2. URIs and Routing

| Illustrative URI | Purpose |
| --- | --- |
| `neo4j://host:7687` | Routing mode; the driver can discover the cluster and pick servers by read/write |
| `neo4j+s://host:7687` | Routing with verified TLS connections as supported |
| `bolt://host:7687` | Direct connection to a Bolt address |
| `bolt+s://host:7687` | Direct Bolt + TLS as supported |

In a cluster, `executeRead` helps the driver pick suitable read routing; `executeWrite` uses the write route. However, **routing does not guarantee reads see the latest data in all cases**. Replica lag, bookmarks, topology, network failures, and configuration all matter.

Never hardcode usernames/passwords into source code. Use environment/secret managers, TLS, and least-privilege database roles.

### 3.3. Selecting Database Explicitly

~~~java
SessionConfig config = SessionConfig.forDatabase("neo4j");
try (Session session = driver.session(config)) {
    // executeRead / executeWrite
}
~~~

Explicit database selection is generally preferable to relying on a user's home database in multi-database applications. Still, **database name does not replace tenant authorization**: if multiple tenants share one database, every Cypher query must still filter by tenant or enforce tenant-bound identifiers.

### 3.4. Callbacks Must Never Leak Session/Transaction Outward

Wrong:

~~~java
var session = driver.session();
var holder = new java.util.concurrent.atomic.AtomicReference<
        org.neo4j.driver.Result>();

session.executeRead(tx -> {
    holder.set(tx.run("MATCH (d:Device) RETURN d"));
    return null;
});

// Wrong: Result has escaped the transaction callback.
var records = holder.get().list();
session.close();
~~~

`Result` is a streaming/lazy cursor tied to the transaction/session. Once the callback finishes, the driver must commit/rollback/clean up; unmaterialized data has no safe lifecycle to return to callers.

Right:

~~~java
record DeviceSummary(String key, String status) {}

java.util.List<DeviceSummary> listDevices(
        Session session, String tenantId) {
    return session.executeRead(tx ->
        tx.run("""
            MATCH (d:Device {tenantId: $tenantId})
            RETURN d.key AS key, d.status AS status
            ORDER BY d.key
            LIMIT 100
            """, org.neo4j.driver.Values.parameters(
                    "tenantId", tenantId))
          .list(r -> new DeviceSummary(
                  r.get("key").asString(),
                  r.get("status").asString()))
    );
}
~~~

The returned value is `List<DeviceSummary>` materialized into ordinary Java values. Even so, **`.list()` on a query without LIMIT** can still blow up memory; always bound queries and response sizes.

## 4. Managed Transaction Retry Mechanics

### 4.1. What Does the Driver Retry?

With `Session.executeRead`/`executeWrite`, the driver manages attempts and can **re-run the entire callback** when errors classified as transient/retryable occur within the configured retry time budget.

Examples of situations that may be involved:

- Deadlocks/lock contention with eligible transient error codes.
- Server no longer serving requests per routing/lifecycle changes.
- Connection dropped while needing to re-resolve server/transaction.
- Certain temporary errors as classified by Driver/Server.

**There is no rule that "every exception retries."** Cypher syntax errors, non-retryable constraint violations, authorization errors, mapping bugs, or domain exceptions thrown by the callback will generally not be fixed by re-running identically.

### 4.2. `withMaxTransactionRetryTime` Is a Budget, Not an Attempt Count Guarantee

~~~java
Config config = Config.builder()
    .withMaxTransactionRetryTime(Duration.ofSeconds(15))
    .build();
~~~

It sets a time budget for the managed transaction retry mechanism. It **does not** mean the callback runs exactly three times, nor **does it** mean each Neo4j query has a 15-second timeout.

Distinguish clearly:

| Parameter / Limit | Scope |
| --- | --- |
| API deadline (HTTP/gRPC) | How long the caller still wants a result |
| Driver managed transaction retry budget | Window during which the driver may retry when eligible |
| Server transaction timeout | Lifetime limit of a transaction on the Neo4j side |
| Query execution cost | Actual time Cypher takes to traverse/expand/aggregate |
| Connection acquisition / connect timeout | Time to borrow/open a connection |
| Application-level retries | An independent mechanism that can multiply attempts |

If an API has a 2-second deadline but the driver has a 30-second retry budget, code may keep working after the caller has timed out. Design an overall deadline and feasible cancellation/cleanup for the API in use.

### 4.3. Replays the Whole Callback, Not Just the Failing Query

~~~java
session.executeWrite(tx -> {
    tx.run("""
        MATCH (a:Account {key: $a})
        SET a.lastTouchedAt = datetime()
        """, org.neo4j.driver.Values.parameters(
                "a", "shop-a|account-1")).consume();

    tx.run("""
        MATCH (b:Account {key: $b})
        SET b.lastTouchedAt = datetime()
        """, org.neo4j.driver.Values.parameters(
                "b", "shop-a|account-2")).consume();
    return null;
});
~~~

If the first attempt rolls back at step two and the driver retries, **both step one and step two** run in a new attempt. Because both belong to one transaction, rolling back the earlier attempt protects uncommitted Neo4j data. But if an HTTP call or Redis write sat between the two queries, **Neo4j cannot roll back that external side effect**.

### 4.4. Retry Is Not "Exactly-Once Execution"

~~~text
Attempt 1 callback starts
  Cypher A OK
  Java log counter ++
  HTTP POST to billing OK
  Cypher B triggers retryable error
  Neo4j transaction rolled back

Attempt 2 callback starts
  Cypher A OK
  Java log counter ++
  HTTP POST to billing OK again
  Cypher B OK
  Neo4j commit
~~~

Result: possibly only **one commit in Neo4j**, yet **two billing calls**. Never infer from ACID transactions in a graph database that overall system behavior achieves exactly-once.

### 4.5. Timeout During COMMIT Can Leave the Outcome Unknown

~~~mermaid
sequenceDiagram
    participant J as Java app
    participant N as Neo4j
    J->>N: BEGIN + CREATE receipt + SET count
    J->>N: COMMIT
    N->>N: Transaction committed
    N--xJ: Commit ACK lost
    Note over J: Outcome unknown
    J->>N: Retry operation with same ID
    Note over J,N: Must use uniqueness/receipt to avoid double effect
~~~

Receiving `ServiceUnavailableException` or a timeout does not prove the transaction rolled back or never committed. **When commit outcome is uncertain, business-level idempotency is an essential line of defense.**

## 5. Side Effects That Must Never Be Placed Arbitrarily Inside Callbacks

### 5.1. Risk Table

| Action Inside Callback | Risk on Callback Re-execution | Alternative |
| --- | --- | --- |
| Sending email/SMS | Duplicate messages | Outbox + deduplicating worker |
| HTTP POST payment | Duplicate charges | API idempotency key + workflow/saga |
| Publishing to Kafka/RabbitMQ | Duplicate events / mismatch with commit | Transactional outbox in Neo4j or authoritative source |
| `Redis INCRBY` | Counter incremented twice | Outbox/event-ID dedup; do not update directly inside callback |
| Writing Cassandra counter | Double addition on retry | Event ledger/dedup |
| `UUID.randomUUID()` as operation ID | Every attempt gets a different ID | Generate stable operation ID **before** the callback |
| `Instant.now()` as business timestamp per attempt | Two attempts of one command get different timestamps | Fix business timestamp outside the callback when stability is needed |
| Writing files/object storage | Orphan files or DB mismatch | Staging + outbox/cleanup |
| Mutating external `List`/`Map` | Appended multiple times | Create accumulators **inside** callback or rely only on return value |
| Incrementing "operation success" metric | Counts attempts as successes | Record success only after `executeWrite` returns cleanly |

A callback may emit **attempt diagnostics** at debug level knowing it is per-attempt, but must never record "order paid successfully" before the transaction finishes with a confirmed final outcome.

### 5.2. Wrong Example Using an External Variable

~~~java
var visited = new java.util.ArrayList<String>();

var result = session.executeRead(tx -> {
    var rows = tx.run("""
        MATCH (d:Device {tenantId: $tenant})
        RETURN d.key AS key
        LIMIT 20
        """, org.neo4j.driver.Values.parameters(
                "tenant", "factory-a"));

    for (var row : rows.list()) {
        visited.add(row.get("key").asString());
    }
    return visited;
});
~~~

If the callback runs a second time, `visited` can hold **duplicate** keys from the previous attempt. Even though `executeRead` only reads the graph, the callback still has a side effect in Java memory.

Fix:

~~~java
var result = session.executeRead(tx ->
    tx.run("""
        MATCH (d:Device {tenantId: $tenant})
        RETURN d.key AS key
        LIMIT 20
        """, org.neo4j.driver.Values.parameters(
                "tenant", "factory-a"))
      .list(r -> r.get("key").asString())
);
~~~

Each attempt constructs a **local** list, and the driver returns only the result of the successful attempt. For large queries, still use pagination or scoped streaming rather than returning a list of millions of elements.

### 5.3. Prepare an Immutable Command Before Entering the Callback

~~~java
record RegisterDeviceCommand(
        String operationId,
        String tenantId,
        String deviceId,
        String model,
        java.time.Instant requestedAt) {}

RegisterDeviceCommand command = new RegisterDeviceCommand(
        stableOperationIdFromRequest,
        trustedTenantId,
        validatedDeviceId,
        validatedModel,
        trustedRequestTimestamp);

session.executeWrite(tx -> {
    // Use only the immutable command to run Cypher.
    // Never generate a new operationId inside the callback.
    return applyCommandInsideNeo4j(tx, command);
});
~~~

`applyCommandInsideNeo4j` is an **illustrative method to implement yourself**, not a built-in Driver API. The pattern shows: validate and freeze `operationId`, fingerprint, business timestamp, and tenant scoping before the callback; inside the callback, only read/write Neo4j and return pure results.

### 5.4. Do Not "Fix" with a Catch-All Loop Retrying the Entire Use Case

~~~java
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        return session.executeWrite(tx ->
                writeGraphAndReturn(tx));
    } catch (Exception ex) {
        // Wrong: can repeat the whole callback for any error.
    }
}
~~~

An outer loop can **multiply** attempt counts with the driver's managed retries and replay after a commit whose response was lost. Never retry syntax, constraint, schema, or authorization errors. If an application needs an outer retry loop, it must have **operation-level idempotency** and a total budget.

## 6. Designing a Graph Model with Constraints Protecting Identity Keys

### 6.1. Device / Factory Model

~~~cypher
(:Tenant {id: "factory-a"})
(:Device {
    key: "factory-a|pump-07",
    tenantId: "factory-a",
    deviceId: "pump-07",
    status: "ACTIVE",
    version: 7,
    heartbeatCount: 120
})
(:Site {key: "factory-a|site-2"})

(Device)-[:LOCATED_AT]->(Site)
~~~

This is a **graph illustration**, not executable `CREATE` syntax to copy verbatim.

Choose an **immutable, collision-free** identifier key. If concatenating `tenantId + "|" + deviceId`, the application must validate/escape `|` or choose a composite key with unambiguous encoding rules.

### 6.2. Unique Constraints Protecting MERGE/CREATE

~~~cypher
CREATE CONSTRAINT device_key_unique IF NOT EXISTS
FOR (d:Device)
REQUIRE d.key IS UNIQUE;
~~~

~~~cypher
CREATE CONSTRAINT applied_command_id_unique IF NOT EXISTS
FOR (o:AppliedCommand)
REQUIRE o.id IS UNIQUE;
~~~

Schema configuration should be deployed via managed migrations after inspecting existing data. With a unique constraint on `Device.key`, two concurrent requests registering the same device cannot silently create two nodes with the same key if all writers adhere to the schema.

**`MERGE` does not replace a unique constraint.** Under competing writers, correctness and lock cost depend on indexes/constraints, concurrency, and the `MERGE` pattern. Protect business keys with database constraints.

### 6.3. Cypher Parameters, Never String Concatenation

~~~java
tx.run("""
    MATCH (d:Device {key: $key, tenantId: $tenantId})
    RETURN d.status AS status
    """,
    org.neo4j.driver.Values.parameters(
        "key", deviceKey,
        "tenantId", tenantId));
~~~

Never use:

~~~java
// Anti-example: concatenating input directly into query.
String cypher = "MATCH (d:Device {key: '" + inputKey
        + "'}) RETURN d";
~~~

Parameters keep user values out of query syntax, improving safety and plan reuse. For **dynamic labels/property keys**, never accept raw Cypher strings from callers; use whitelists or version-supported dynamic syntax with authorization and plan verification.

## 7. Basic Managed Write Transaction with Materialized Results

### 7.1. Simple Status Transition

~~~java
import java.util.OptionalLong;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;

final class DeviceStatusNeo4jAdapter {
    private final Driver driver;

    DeviceStatusNeo4jAdapter(Driver driver) {
        this.driver = driver;
    }

    OptionalLong updateStatus(
            String tenantId,
            String deviceKey,
            String nextStatus) {

        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {

            return session.executeWrite(tx -> {
                var rows = tx.run("""
                    MATCH (d:Device {
                        key: $key, tenantId: $tenantId
                    })
                    SET d.status = $nextStatus,
                        d.updatedAt = datetime()
                    RETURN d.version AS version
                    """, Values.parameters(
                        "key", deviceKey,
                        "tenantId", tenantId,
                        "nextStatus", nextStatus))
                    .list();

                if (rows.isEmpty()) {
                    return OptionalLong.empty();
                }
                if (rows.size() != 1) {
                    throw new IllegalStateException(
                            "Device identity is not unique");
                }
                return OptionalLong.of(
                        rows.get(0).get("version").asLong());
            });
        }
    }
}
~~~

Inside the callback there is only Neo4j write work and local Java mapping. However, this example **does not yet** check `expectedVersion` and allowed transitions; two admins can still overwrite status in an unintended transaction order.

Also, `datetime()` executes in Neo4j and may differ across attempts. If business rules require `requestedAt` to be a fixed command timestamp, pass an immutable parameter from Java instead of sampling a fresh timestamp per attempt.

### 7.2. Returning `OptionalLong.empty()` Does Not Mean a Connection Error

When a query `MATCH`es no node, an empty result is a **valid outcome**, mappable to not found or forbidden per scope/authorization contract. It is **not** the same as `ServiceUnavailableException` or a transaction timeout.

In multi-tenant APIs, do not reveal whether a device exists in another tenant; choose the returned error based on security principles rather than raw Neo4j row counts alone.

### 7.3. Updating a Relationship

~~~cypher
MATCH (d:Device {key: $deviceKey, tenantId: $tenantId})
MATCH (s:Site {key: $siteKey, tenantId: $tenantId})
MERGE (d)-[r:LOCATED_AT]->(s)
ON CREATE SET r.since = $assignedAt
RETURN d.key AS deviceKey, s.key AS siteKey
~~~

`MERGE` on a relationship pattern operates on the schema and bound nodes. When business rules state a device belongs to **only one active site**, merely `MERGE`ing a new edge **does not delete old edges** or enforce cardinality automatically. You need a transaction with appropriate cleanup/migration logic and concurrent assignment tests.

One Neo4j transaction protects mutations **within that graph database and transaction**, and does not automatically synchronize Cassandra telemetry or Redis site caches.

## 8. Idempotency When Both Callbacks and Requests Can Replay

### 8.1. Two Distinct Problems

**Problem A — rollback then replay:** the first attempt did not commit and the driver retries the callback. If all side effects are Cypher inside the transaction, rollback prevents accumulating mutations from failed attempts.

**Problem B — commit succeeded, acknowledgement lost:** the client does not know whether the operation committed. Re-sending `SET d.heartbeatCount = d.heartbeatCount + 1` risks **incrementing a second time**.

Thus, a callback "without HTTP/email" is **necessary but not sufficient** for non-idempotent commands when requests can be resent after an unknown outcome.

### 8.2. Operation ID Must Be Stable

~~~text
operationId = heartbeat-factory-a-pump-07-event-550e8400...
tenantId    = factory-a
deviceKey   = factory-a|pump-07
action      = COUNT_HEARTBEAT
payloadHash = SHA-256 canonical payload
~~~

An operation ID must distinguish **two different valid heartbeats**, while staying identical when the same heartbeat retries. It must not be generated via `UUID.randomUUID()` **inside the callback**.

A **payload fingerprint** blocks reusing the same operation ID for a different payload. Never trust a caller-supplied fingerprint; compute it from canonical representation and trusted business fields.

### 8.3. Recording Receipt and Mutation in One Transaction

Create constraint `AppliedCommand.id IS UNIQUE` as in Section 6, then execute:

~~~cypher
MATCH (d:Device {key: $deviceKey, tenantId: $tenantId})
CREATE (op:AppliedCommand {
    id: $operationId,
    payloadHash: $payloadHash,
    deviceKey: $deviceKey,
    createdAt: datetime()
})
SET d.heartbeatCount = coalesce(d.heartbeatCount, 0) + 1
CREATE (op)-[:APPLIED_TO]->(d)
RETURN d.heartbeatCount AS heartbeatCount
~~~

All changes above are mutations **within a single Neo4j transaction**. If the operation has never been recorded, it creates the receipt and increments the count; if two writers contend on the same `operationId`, the **unique constraint** prevents both transactions from committing duplicate receipts with the same ID.

If the device does not `MATCH`, the query creates no receipt and does not increment the count. The application must detect zero results and handle not-found rather than treating it as "already applied."

### 8.4. Java Callback for a Fixed Operation

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;

record HeartbeatCommand(
        String operationId,
        String payloadHash,
        String tenantId,
        String deviceKey) {}

final class HeartbeatGraphWriter {
    private final Driver driver;

    HeartbeatGraphWriter(Driver driver) {
        this.driver = driver;
    }

    long applyNewOperation(HeartbeatCommand command) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {

            return session.executeWrite(tx -> {
                var records = tx.run("""
                    MATCH (d:Device {
                        key: $deviceKey,
                        tenantId: $tenantId
                    })
                    CREATE (op:AppliedCommand {
                        id: $operationId,
                        payloadHash: $payloadHash,
                        deviceKey: $deviceKey,
                        createdAt: datetime()
                    })
                    SET d.heartbeatCount =
                        coalesce(d.heartbeatCount, 0) + 1
                    CREATE (op)-[:APPLIED_TO]->(d)
                    RETURN d.heartbeatCount AS value
                    """, Values.parameters(
                        "deviceKey", command.deviceKey(),
                        "tenantId", command.tenantId(),
                        "operationId", command.operationId(),
                        "payloadHash", command.payloadHash()))
                    .list();

                if (records.size() != 1) {
                    throw new IllegalStateException(
                            "Device missing or invalid result");
                }
                return records.get(0)
                        .get("value").asLong();
            });
        }
    }
}
~~~

This example assumes the operation key is validated, the constraint exists, and `d.heartbeatCount` is managed by synchronous queries in Neo4j. If the client resends the same `operationId` after a commit, `CREATE op` hits a uniqueness conflict; the new transaction **must not increment the count twice**.

**This is not a complete API experience yet:** the layer above does not yet distinguish duplicate with matching payload, duplicate with differing payload, and missing device. Upon a uniqueness error or unknown outcome, the application must **look up the receipt by `operationId`**, verify fingerprint/tenant, and return the appropriate outcome.

### 8.5. Receipt Reconciliation Must Never Guess

A lookup:

~~~cypher
MATCH (op:AppliedCommand {id: $operationId})
RETURN op.payloadHash AS payloadHash,
       op.deviceKey AS deviceKey,
       op.createdAt AS createdAt
~~~

In another session with appropriate causal consistency, if the receipt exists and the hash matches, the application recognizes the command was already recorded. If the ID matches but the fingerprint differs, return **idempotency conflict**—never accept a new payload under an old operation ID.

**Not seeing a receipt on a lagging replica read** does not prove the first transaction did not commit. For unknown outcomes, select appropriate read consistency/bookmarks/routing and bounded retry/reconciliation; when indeterminable, return `UNKNOWN/PENDING` rather than incrementing again.

### 8.6. Unique Constraints Protect Effects, Not Automatically Retention

If `AppliedCommand` nodes are purged too early, an old operation ID can be reused and increment the counter again. Keep receipts for a retention window covering client/job replay horizons. For financial or long-term audit trails, never treat a short TTL cache as permanent idempotency proof.

A request might carry the **same `operationId` while trying to switch `deviceKey`**; during reconciliation, compare tenant, device, `payloadHash`, and outcome, not only `op.id`.

## 9. Managed Read Transactions Can Also Be Re-invoked

### 9.1. Read-Only Callbacks Still Must Be Replay-Safe

~~~java
var raw = session.executeRead(tx -> {
    var result = tx.run("""
        MATCH (d:Device {tenantId: $tenantId})
        RETURN d.key AS key
        ORDER BY d.key
        LIMIT 30
        """, Values.parameters(
            "tenantId", "factory-a"));
    return result.list(r -> r.get("key").asString());
});
~~~

The driver may retry a read transaction upon eligible errors. If the callback contains:

~~~java
session.executeRead(tx -> {
    auditWriter.recordReadAttempt();
    sendPushNotification();
    return tx.run("RETURN 1 AS n")
            .single().get("n").asInt();
});
~~~

then the first two actions can execute multiple times. Reading only the graph **does not mean the lambda has no side effects outside the graph**.

### 9.2. Pure Functions and Local Deterministic Mapping

Safest design:

~~~text
transaction callback:
  input: immutable command/query from outside
  inside: tx.run(...) + local DTO mapping
  output: immutable DTO/primitive
  external effects: none
~~~

Do not capture and mutate a shared `Map<String, Device>`, do not mutate external caches inside the callback, and do not log "completed" before `executeRead/Write` returns.

### 9.3. Read Callbacks Must Never Return a Lazy Graph Cursor

Wrong:

~~~java
var result = session.executeRead(tx ->
        tx.run("MATCH (d:Device) RETURN d"));
~~~

This risks leaving a `Result` bound to a finished transaction. Call `.list(mapper)`, `.single()`, or `.consume()` inside the callback and return only materialized DTOs.

### 9.4. Pagination Options and Graph Expansion Cost

~~~cypher
MATCH (d:Device {tenantId: $tenantId})
RETURN d.key AS key, d.status AS status
ORDER BY d.key
SKIP $offset
LIMIT $limit
~~~

`SKIP/LIMIT` is easy to write, yet **deep offsets** can incur heavy scan/sort costs; it does not mean graph traversal touches only 20 nodes. For large datasets with a stable sort key, consider **seek/keyset pagination** backed by an appropriate index and a cursor bound to tenant and query signature.

Example:

~~~cypher
MATCH (d:Device {tenantId: $tenantId})
WHERE d.key > $afterKey
RETURN d.key AS key, d.status AS status
ORDER BY d.key ASC
LIMIT $limit
~~~

Effectiveness requires matching indexes and query plans; do not just add `WHERE d.key > ...` and assume optimal performance. If multiple nodes can share the sort key, add a unique tie-breaker key.

## 10. Graph Transaction Boundaries: Cypher, Locks, and Concurrency

### 10.1. ACID in Neo4j Does Not Replace Domain State Machines

A transaction can update multiple nodes/relationships and commit/rollback atomically in Neo4j. Yet a successful transaction does not mean:

- The caller is authorized to transition a device `DISABLED -> ACTIVE`.
- A user is allowed to create relationships across tenants.
- A device has at most one active `LOCATED_AT` relationship.
- Duplicate operation IDs are blocked if no corresponding constraint exists.

The database enforces transaction semantics; the application needs **invariants and constraints** to define what is valid.

### 10.2. Counter Increments and Read–Modify–Write

Anti-example:

~~~java
long current = session.executeRead(tx ->
        tx.run("""
            MATCH (d:Device {key: $key})
            RETURN d.heartbeatCount AS n
            """, Values.parameters("key", key))
            .single().get("n").asLong());

session.executeWrite(tx -> {
    tx.run("""
        MATCH (d:Device {key: $key})
        SET d.heartbeatCount = $newValue
        """, Values.parameters(
                "key", key,
                "newValue", current + 1)).consume();
    return null;
});
~~~

Two clients can both read `current=10`, compute `11`, and overwrite with `11` twice when `12` was expected. Never use two separate managed transactions to guard a read–modify–write operation.

A database-side increment query:

~~~cypher
MATCH (d:Device {key: $key})
SET d.heartbeatCount = coalesce(d.heartbeatCount, 0) + 1
RETURN d.heartbeatCount AS value
~~~

lets the database handle the node update under transaction locking mechanisms. However, **retrying the same operation** after an unknown commit outcome can still increment twice without a receipt/idempotency check as in Section 8.

### 10.3. Version Guards Need Concurrency Testing, Not Just a WHERE Clause

A readable pattern:

~~~cypher
MATCH (d:Device {key: $key, tenantId: $tenantId})
WHERE d.version = $expectedVersion
  AND d.status = $expectedStatus
SET d.status = $nextStatus,
    d.version = d.version + 1
RETURN d.version AS newVersion
~~~

This expresses optimistic update intent, yet concurrent read/write transactions on one node, lock acquisition ordering, property-dependent expressions, and re-evaluation must be **verified against the actual Cypher planner and Neo4j version**. Do not treat a standalone `WHERE version = ?` as sufficient proof for the entire isolation model on high-risk invariants.

Under high contention or strict state machines, consider:

1. Combining node-level locking/conditional mutations using mechanisms supported and tested in Neo4j.
2. Letting only one service/partition owner decide state transitions.
3. Using operation IDs / unique constraints alongside real parallel-writer tests.
4. Where needed, anchoring the invariant in a store whose transactions/constraints fit that case.

### 10.4. Constraints and Indexes Affect Both Correctness and Performance

~~~cypher
CREATE CONSTRAINT device_key_unique IF NOT EXISTS
FOR (d:Device) REQUIRE d.key IS UNIQUE;
~~~

Unique constraints speed up key lookups and enforce uniqueness. Even so, a query like:

~~~cypher
MATCH (d:Device {tenantId: $tenantId})
MATCH (d)-[:LOCATED_AT]->(s:Site)
RETURN s
~~~

can still traverse massive numbers of nodes/relationships for large tenants. Use `EXPLAIN`/`PROFILE`, bound hops, labels, predicates, cardinality, and paginate to avoid **unbounded graph expansion**.

## 11. `MERGE` Does Not Automatically Equal an Idempotent Business Workflow

### 11.1. `MERGE` Matches or Creates a Pattern

~~~cypher
MERGE (d:Device {key: $key})
ON CREATE SET
    d.tenantId = $tenantId,
    d.deviceId = $deviceId,
    d.status = "ACTIVE",
    d.version = 0
RETURN d.key AS key
~~~

This statement helps prevent duplicate nodes if the key has a unique constraint and valid input. However:

- `MERGE` does not prove `tenantId` authorization was verified.
- `ON MATCH SET d.counter = d.counter + 1` still increments on every retry.
- `MERGE (a)-[:REL]->(b)` does not enforce graph-wide cardinality if the pattern is under-constrained.
- `MERGE` on multiple mutable properties can unexpectedly create new nodes.

### 11.2. Anti-example: `MERGE` Followed by Increment

~~~cypher
MERGE (d:Device {key: $key})
ON CREATE SET d.heartbeatCount = 0
SET d.heartbeatCount = d.heartbeatCount + 1
RETURN d.heartbeatCount AS count
~~~

Sending the same HTTP command twice increments twice. **Node uniqueness does not equal event uniqueness.**

To count each heartbeat/event at most once, you need a dedicated operation/event key with a unique constraint such as `AppliedCommand.id`, or an event ledger model with equivalent deduplication.

### 11.3. Operation Fingerprints and Mismatch Policy

~~~text
Operation ID: req-117
Payload A: tenant=factory-a, device=pump-07, delta=1
Payload B: tenant=factory-a, device=pump-11, delta=100
~~~

If two payloads share `req-117`, never look only at receipt existence and return "success" to B. Compare canonical fingerprints and return **conflict** when they differ.

An operation should also have retention aligned with the replay window, owner/tenant, and committed outcome. `AppliedCommand` is a **graph receipt node**, not a global idempotency system for downstream services unless they share the same IDs.

## 12. Transaction Outcomes and Exception Handling

### 12.1. Distinguishing Business Outcomes from Infrastructure Failures

| Situation | Example | Handling |
| --- | --- | --- |
| Matched and committed cleanly | `executeWrite` returns DTO | Success |
| No Device for tenant | Query returns 0 rows | Not found / forbidden per contract |
| Version mismatch | Conditional query updates nothing | Conflict, not a timeout |
| Unique constraint conflict | Duplicate operation ID or business key | Read receipt/reconcile or report conflict |
| Retryable transient error | Deadlock / server role change | Driver can retry within budget |
| Cypher syntax/schema error | Invalid query | Fail; never retry the same request forever |
| Authentication/authorization error | Insufficient credentials/roles | Fail closed; fix config/permissions |
| Connectivity/timeout | Neo4j did not respond in time | Outcome may be unknown if write was sent |
| Graph `Result` read after transaction | Lifecycle misuse | Fix code to return DTO/primitive |
| Callback throws business exception | Invalid domain state | Transaction rolls back, map domain error |

Never catch all `Neo4jException` or `Exception` instances and turn them into `Optional.empty()`. An empty graph result and an unavailable database are fundamentally different states.

### 12.2. Do Not Rely Only on Exception Class Names

The Neo4j Driver provides exception groups such as `Neo4jException`, `TransientException`, `ClientException`, `ServiceUnavailableException`, and server/driver-specific error codes. Retryability is a **contract of the driver and error classification**, not a homemade `instanceof` check alone.

Exception example:

~~~java
try (var session = driver.session(
        org.neo4j.driver.SessionConfig.forDatabase("neo4j"))) {
    return session.executeWrite(tx ->
            performGraphMutation(tx));
} catch (org.neo4j.driver.exceptions.ClientException ex) {
    // Some constraint/schema/permission errors fall here.
    // Distinguish by code and context; never retry unconditionally.
    throw ex;
} catch (org.neo4j.driver.exceptions.ServiceUnavailableException ex) {
    // Do not assume the write did not occur.
    // Reconcile operationId via an appropriate read path.
    throw ex;
}
~~~

`performGraphMutation` is an **illustrative helper**. Do not copy this snippet as compile-ready without defining the helper and return type. Across Driver 5/6 releases, methods/types and error codes can vary; verify against your pinned dependency version.

### 12.3. Mistake: Catching Transient Errors Inside the Callback and Pretending Everything Is Fine

~~~java
session.executeWrite(tx -> {
    try {
        tx.run("MATCH ... SET ...").consume();
        return true;
    } catch (RuntimeException ex) {
        return false; // Wrong when swallowing driver/transaction errors.
    }
});
~~~

Once a transaction enters a failed state, swallowing exceptions prevents the driver from **seeing retryable errors**, or makes the callback return as if completed cleanly. Normally, let infrastructure errors propagate to the managed transaction machinery; express business conflicts via explicit query/result states rather than catching every exception.

### 12.4. When Commit Outcome Is Unknown, Never Claim "FAILED" with Certainty

~~~text
Graph command op-117:
  client sends CREATE receipt + update node
  server commits
  network drops ACK

Java sees timeout
~~~

The API can return `PENDING`/`UNKNOWN`, or return 5xx along with an operation ID so the caller can **look up the outcome**. HTTP status conventions depend on the product contract, yet you must never mint a fresh operation ID when the client retries.

If the system uses an asynchronous workflow, store command state and expose an `/operations/{id}` endpoint for final results. This requires a **reliable state store**, not just one Java instance's memory.

## 13. Bookmarks and Causal Consistency Across Sessions

### 13.1. Why Can Read-After-Write See Stale Data?

In a Neo4j cluster, a write transaction commits on a writer, while a separate read session may route to a different read replica/server. Without causal metadata, an immediate read may miss the expected write.

~~~text
Session A executeWrite:
    update d.status=DISABLED
    commit

Session B executeRead:
    routed to read server
    may need a causal bookmark to wait for relevant write history
~~~

### 13.2. Bookmarks Are Causal Checkpoints

The Neo4j Driver supports **bookmarks** to preserve causal ordering across sessions/transactions. The flow:

1. Transaction A commits.
2. Driver captures bookmarks representing that progress.
3. Session B is opened with A's bookmarks (per the matching API/version).
4. The database ensures causal visibility conditions apply for the next session, or waits/fails upon timeout.

Bookmarks are **not wall-clock timestamps**, not node IDs, and not a guarantee that every read replica synchronizes instantaneously.

### 13.3. Same-Session Scope Differs from Multiple Independent Requests

Within one Session, the driver manages bookmark/transaction sequencing automatically. Yet two HTTP requests can hit **two Java instances**, each opening a new session. When read-your-writes is required across requests, pass/maintain causal context via bookmark managers, session config, or equivalent supported mechanisms.

Never serialize raw bookmarks into unprotected public tokens if that risks topology/metadata exposure or tampering. Define expiry, user/tenant binding, and validation; a bookmark is not an access permission.

### 13.4. Do Not Confuse Bookmarks with Cross-Store Transactions

A Neo4j bookmark only helps Neo4j causal chains. It does not guarantee that:

- Redis caches have been invalidated.
- Cassandra telemetry tables have received the event.
- MongoDB source has committed the same operation.
- Kafka consumers have finished.

If the graph updates asynchronously from external events, the application needs **source versions/event watermarks and reconciliation** to gauge graph projection freshness.

## 14. Multi-Step Cypher Inside One Callback

### 14.1. Example Creating a Relationship After Existence Checks

A use case assigning a device to a site:

~~~java
import java.util.Optional;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

record Assignment(String deviceKey, String siteKey) {}

final class DeviceAssignmentService {
    private final Driver driver;

    DeviceAssignmentService(Driver driver) {
        this.driver = driver;
    }

    Optional<Assignment> assign(
            String tenantId, String deviceKey,
            String siteKey, String assignedAt) {

        try (Session session = driver.session()) {
            return session.executeWrite(tx -> {
                var rows = tx.run("""
                    MATCH (d:Device {
                        key: $deviceKey, tenantId: $tenantId
                    })
                    MATCH (s:Site {
                        key: $siteKey, tenantId: $tenantId
                    })
                    MERGE (d)-[r:LOCATED_AT]->(s)
                    ON CREATE SET r.since = datetime($assignedAt)
                    RETURN d.key AS deviceKey,
                           s.key AS siteKey
                    """, Values.parameters(
                        "tenantId", tenantId,
                        "deviceKey", deviceKey,
                        "siteKey", siteKey,
                        "assignedAt", assignedAt))
                    .list();

                return rows.isEmpty()
                        ? Optional.empty()
                        : Optional.of(new Assignment(
                            rows.get(0).get("deviceKey").asString(),
                            rows.get(0).get("siteKey").asString()));
            });
        }
    }
}
~~~

This example **only creates the edge if that exact pattern is absent**. It does not enforce that a device has only one `LOCATED_AT` to one site, because an old edge to another site can still exist. Enforcing that business invariant requires tighter transaction/query design and concurrency tests.

### 14.2. Deleting Old Edges Then Creating New One: Same-Database Transaction

~~~cypher
MATCH (d:Device {key: $deviceKey, tenantId: $tenantId})
MATCH (s:Site {key: $siteKey, tenantId: $tenantId})
OPTIONAL MATCH (d)-[old:LOCATED_AT]->(:Site)
DELETE old
CREATE (d)-[r:LOCATED_AT {since: $assignedAt}]->(s)
RETURN d.key AS deviceKey, s.key AS siteKey
~~~

This query shows multiple relationship edits in one transaction. Still:

- Under concurrent assignments for the same device, verify locking/serialization or ownership so two active edges are never left behind.
- `OPTIONAL MATCH` may match multiple old relationships; understand cardinality and query plans.
- `Device.key` and `Site.key` must be unique, with consistent tenant scoping.
- `assignedAt` should be a normalized value in a Neo4j temporal type; the snippet passes an illustrative parameter, whereas real code uses `datetime($assignedAt)` for ISO string input.

Multi-step transactions can lengthen lock hold times. Never place network I/O or long CPU work inside the callback.

### 14.3. Transaction Callbacks Return DTOs, Not Graph Handles

~~~java
record AssignmentResult(
        String deviceKey, String siteKey,
        java.time.OffsetDateTime effectiveAt) {}
~~~

When reading `Node`, `Relationship`, or `Path` from `Record`, map them to domain DTOs inside the callback. Never carry out an object assuming it can lazy-load relationships after the transaction closes.

## 15. Transaction Performance: Minimizing Lock Hold Times

### 15.1. Anti-pattern: Heavy Processing Inside Callbacks

~~~java
session.executeWrite(tx -> {
    var rows = tx.run("MATCH (d:Device) RETURN d").list();
    for (var row : rows) {
        expensiveCpuWork(row);
        callExternalService(row);
    }
    return rows.size();
});
~~~

Problems:

- Query reads the entire graph without bounds.
- Callback holds the transaction open during CPU/HTTP work.
- Driver may retry and repeat the heavy work.
- External calls can execute multiple times and cannot roll back.
- Unbounded `.list()` consumes excessive memory.

### 15.2. Prepare Outside, Write Inside

A safer flow:

~~~text
1. Java validates tenant/command, parses input, computes immutable payload.
2. Java reads needed data via bounded queries if appropriate.
3. Java prepares stable operationId/payloadHash.
4. executeWrite:
     - MATCH by indexed/constrained keys
     - check/apply short Neo4j mutations
     - create receipt/outbox inside the same graph transaction
     - return primitive/DTO
5. After executeWrite returns cleanly:
     - emit business operation success metrics
     - separate worker performs deduplicated external side effects
~~~

If step 2 reads data for an invariant decision that another writer can alter, **re-verify inside the write transaction** or use appropriate locking/versioning. Preparing outside the callback never licenses reading a stale snapshot and writing unconditionally.

### 15.3. `EXPLAIN` and `PROFILE`

~~~cypher
EXPLAIN
MATCH (d:Device {key: $key})
MATCH (d)-[:LOCATED_AT]->(s:Site)
RETURN s.key AS siteKey
~~~

`EXPLAIN` analyzes the plan without executing mutations/queries in the usual sense. `PROFILE` executes the query and collects runtime statistics; **never run `PROFILE` on write queries in production just to inspect a plan**, because the query still applies side effects.

Signals to inspect:

- Is there an index seek on `Device.key`/`Site.key`?
- Are there `NodeByLabelScan`, `AllNodesScan`, or overly broad expansions?
- `dbHits`, intermediate row counts, sort/aggregation costs?
- Lock hold duration and transaction time?
- Retry attempts, deadlocks, and memory usage?

### 15.4. Longer Transactions Are Not Automatically Faster

Packing 100,000 mutations into one managed callback causes:

- Prolonged lock holding.
- Growing transaction state memory.
- Re-running huge batches if a transient error hits near the end.
- Harder-to-control API deadlines.

Break work into bounded batches using operation IDs and checkpoints when progress must resume after failures. When data truly requires an all-or-nothing transaction, verify feasibility and SLOs; never sacrifice business invariants just to split batches.

## 16. When the Application Also Uses Spring Data Neo4j

### 16.1. Two Distinct Transaction Layers

A Spring application may use:

- **Direct Neo4j Java Driver:** `Driver`, `Session`, `executeRead`/`executeWrite`.
- **Spring Data Neo4j:** repositories/templates and `@Transactional` via the corresponding transaction manager.

If Spring already opened a transaction via `Neo4jTransactionManager`, do not open a separate raw driver session/managed transaction in the middle and assume it **joins the same Spring transaction**. Doing so can create two uncoordinated transactions outside Spring's transaction boundary.

### 16.2. Spring Retries Differ from Driver Retries

Service example:

~~~java
@org.springframework.transaction.annotation.Transactional
public void assignDevice(String deviceKey, String siteKey) {
    // Spring Data Neo4j repository/template operations.
}
~~~

This defines a Spring transaction boundary; it **does not automatically mean** Spring retries the method using the driver's `Session.executeWrite` mechanics. Adding `@Retryable` or an outer retry loop introduces its own lifecycle, exception mapping, and transaction boundaries that must be verified.

Never stack `@Transactional`, `@Retryable`, `executeWrite`, and external side effects without diagramming attempts and clarifying **who actually retries what**.

### 16.3. Reactive and Asynchronous APIs Have Separate Contracts

The Neo4j Driver offers async/reactive APIs depending on version; Spring Data Neo4j provides corresponding abstractions. The principles that callbacks may retry and side effects do not roll back still apply under managed retries, yet **API signatures, session lifecycles, cancellation, and publisher subscriptions** differ from the synchronous API.

Never copy a blocking callback onto a reactive event loop and assume it is safe; blocking HTTP, filesystem, or synchronous DB calls inside callbacks can stall event loops. Build pipelines with appropriate backpressure and resource lifecycles.

## 17. Synchronizing Neo4j with MongoDB, Redis, and Cassandra: No Cross-Store ACID

### 17.1. One Neo4j Transaction Does Not Coordinate Other Databases

Example architecture:

~~~text
MongoDB      -> authoritative device records
Neo4j        -> device/site/staff relationships
Redis        -> status and membership cache
Cassandra    -> time-series telemetry
~~~

When a Neo4j callback succeeds, **it does not mean** Redis has been invalidated or Cassandra has written the event. If a callback contains:

~~~java
session.executeWrite(tx -> {
    updateNeo4jRelationship(tx);
    redisClient.del(cacheKey);
    mongoClient.updateOne(...);
    return null;
});
~~~

then on a Neo4j retry, Redis/MongoDB may already have changed while the earlier graph transaction rolled back. This is a cross-store anti-pattern.

### 17.2. Outbox and Idempotent Consumers

An architectural pattern:

~~~mermaid
flowchart LR
    A[Java Command Handler] --> N[(Neo4j transaction)]
    N --> G[Graph mutation + Operation receipt]
    N --> O[Outbox node in same database]
    O --> P[Outbox publisher/CDC]
    P --> M[(MongoDB projection)]
    P --> R[(Redis cache)]
    P --> C[(Cassandra telemetry)]
~~~

**If Neo4j is the authoritative source** for a use case, write an outbox record inside the same graph transaction and let a separate publisher emit events. Since the publisher may redeliver after crashes, consumers need operation IDs/versions/deduplication.

**If MongoDB is the authoritative source**, write to MongoDB and its outbox first, keeping Neo4j as a read projection. Never create two competing "sources of truth" just because both databases support transactions.

### 17.3. Transactional Outbox Does Not Guarantee Exactly-Once Delivery

A publisher can:

~~~text
Send event E-117 to Redis consumer -> OK
Publisher crashes before marking outbox delivered
Restart -> sends E-117 again
~~~

Consumers must be idempotent on `eventId` and `version`, or verify already-applied state. For graph projections, maintain tombstones/generations when deleting nodes so delayed old events do not resurrect revoked relationships.

### 17.4. Sagas and Compensation

A workflow may require:

1. Writing the device in MongoDB.
2. Linking the site relationship in Neo4j.
3. Updating the Redis cache.
4. Emitting an audit event.

No single Neo4j managed transaction spans all four steps. When workflows span services, build a **saga/state machine** with idempotency, bounded retries, and well-defined compensations. Compensation is not absolute rollback: sent emails or unlocked physical devices cannot simply be "undone."

## 18. Testing Callback Re-execution

### 18.1. Unit Tests Must Simulate Replay, Not Only Success

A test that only mocks:

~~~text
session.executeWrite(callback) -> invoke callback exactly once
~~~

misses the most dangerous scenario. Build a **test harness** that:

1. Runs the callback once in a simulated rolled-back transaction.
2. Re-runs the callback with the same command ID and inputs.
3. Asserts no email/HTTP calls happen inside the callback.
4. Asserts no external lists or success metrics accumulate across invocations.
5. Checks the Java return value from the winning attempt.

You do not need real database failures to verify pure **business callback logic**, though mocks never replace a real test database.

### 18.2. Unit Testing Local Mutable State

Example of a pure list-mapping function:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class CallbackReplaySafetyTest {
    static List<String> mapKeys(List<String> raw) {
        return raw.stream()
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .toList();
    }

    @Test
    void repeatedEvaluationDoesNotAccumulateState() {
        List<String> input = List.of(" pump-07 ", " pump-11 ");

        List<String> attempt1 = mapKeys(input);
        List<String> attempt2 = mapKeys(input);

        assertEquals(List.of("pump-07", "pump-11"), attempt1);
        assertEquals(attempt1, attempt2);
        assertNotSame(attempt1, attempt2);
    }
}
~~~

This is only a **unit test verifying no shared mutable accumulator is used**; it does not prove how the Neo4j Driver retries in a given scenario or that commit/rollback behaved properly.

### 18.3. Integration Tests Against Real Neo4j

An integration test suite should cover:

| Scenario | Outcome to Verify |
| --- | --- |
| `executeRead` returns DTO | Result has no dependency on closed session |
| `executeWrite` updates property and creates relation | Committed together, no partial state in DB |
| Callback throws business exception | Neo4j rolls back transaction |
| Invalid query/constraint | Clear failure, never mapped to empty |
| Two writers create same Device key | Unique constraint prevents duplicates |
| Two writers create same AppliedCommand ID | At most one receipt and one count increment |
| Retry after simulated commit-ACK-lost | App reconciles receipt, does not double-increment |
| Same operation ID, different payloadHash | Conflict, does not fake success |
| Driver transient/deadlock retry | Callback may re-run without duplicate external side effects |
| Sessions across threads | No concurrent sharing of one Session |
| Cluster read with bookmark | Causal read works across sessions |
| Multiple relationships to Site | Test active single-site invariant |
| Query over 1 million devices | LIMIT/index/plan, no unbounded list |
| Graph export/batch | Bounded work, checkpoints, and retries |
| Outbox publisher replay | Downstream idempotency |

### 18.4. Example Uniqueness/Idempotency Test

Write a fixed `operationId` twice:

~~~text
Seed:
  Device factory-a|pump-07: heartbeatCount = 0

Apply command op-117, payloadHash=H:
  Device.heartbeatCount = 1
  AppliedCommand{id=op-117, payloadHash=H} exists

Re-apply command op-117, payloadHash=H:
  Blocked by unique constraint or recovered via receipt
  Device.heartbeatCount remains = 1

Apply op-117 with payloadHash=OTHER:
  Idempotency mismatch/conflict
  Device.heartbeatCount remains = 1
~~~

To test properly, apply schema constraints beforehand, use a dedicated database / Testcontainers Neo4j, and inspect the **actual count in the graph** after each attempt. Never wipe a shared database to reset fixtures.

### 18.5. Controlled Fault Injection

In authorized test environments, simulate:

- Driver dropping the connection after sending the request.
- Server role switch/failover during a managed transaction.
- Deadlock between two transactions updating the same node set in opposite orders.
- Transaction timeout from a slow query.
- Publisher crashing after sending outbox events but before marking them acknowledged.

Tests must assert **outcomes and invariants**, not only that "the driver threw the expected exception class." A single fault-injection run cannot reproduce every commit-ack-lost interleaving; idempotency-by-design remains essential.

## 19. Comprehensive Scenario: Safe Device Site Transfer

### 19.1. Context

A multi-factory system has:

- `(:Device)` with `key`, `tenantId`, `status`, `version`.
- `(:Site)` with `key`, `tenantId`.
- Relationship `(Device)-[:LOCATED_AT]->(Site)`.
- MongoDB holds approved device metadata.
- Redis holds `device -> site` cache.
- Cassandra holds telemetry.

API:

~~~text
POST /tenants/me/devices/pump-07/assign-site
{
  "siteId": "site-2",
  "expectedVersion": 7,
  "operationId": "op-117"
}
~~~

Requirements:

1. Do not assign a device from tenant A to a site in tenant B.
2. Each device may have at most one active site.
3. Retrying HTTP with the same `operationId` must not duplicate assignments or emit uncontrolled duplicate events.
4. On transient Neo4j errors, the driver may retry the managed callback.
5. Redis and MongoDB are not implicitly inside the Neo4j transaction.
6. Distinguish conflict, not found, timeout, and unknown outcomes.

### 19.2. Proposed Design

~~~text
Application boundary:
  - Authenticate + authorize tenant.
  - Parse, validate site/device IDs.
  - Generate stable operation ID/fingerprint.
  - Load authority state/version where needed.

Neo4j managed transaction:
  - Resolve Device/Site by scoped unique keys.
  - Check and protect version/relationship invariant.
  - Apply graph mutation.
  - CREATE unique AppliedCommand receipt.
  - CREATE outbox event in same transaction.
  - Return immutable DTO only.

After successful return:
  - Return result to client.
  - Outbox worker publishes event to Redis/MongoDB projection.
  - Consumers deduplicate by operation/version.

If timeout/commit unknown:
  - Query receipt with correct causal/routing policy.
  - Same fingerprint -> recover recorded outcome.
  - Different fingerprint -> conflict.
  - Still unknown -> expose PENDING/UNKNOWN, do not fake failure.
~~~

### 19.3. Questions

1. Why is `session.executeWrite(tx -> sendEmail(); graphUpdate(tx))` unsafe?
2. Does the driver retrying a callback mean the first attempt's commit succeeded or failed?
3. Can `executeRead` re-invoke its callback?
4. If Java increments `AtomicInteger attempts` inside the callback, should that value be used as a business counter?
5. Does `MERGE (d:Device {key:...})` guarantee an HTTP operation increments a counter only once?
6. How does a unique constraint on `AppliedCommand.id` help when a client retries after a timeout?
7. How should a matching operation ID with a different payload be handled?
8. Does `executeWrite` automatically commit Redis and Cassandra alongside Neo4j?
9. Why should a callback never return `Result` directly?
10. Do `neo4j://` and `bolt://` have the same routing semantics in a cluster?
11. What do bookmarks protect, and what do they not protect?
12. Why does increasing `withMaxTransactionRetryTime` fail to fix a `MATCH` query expanding the entire graph?
13. Is `SKIP 100000 LIMIT 20` guaranteed to be cheap?
14. Should a Neo4j request timeout be mapped to `Optional.empty()`?
15. How do you ensure a device keeps only one `LOCATED_AT` edge when two admins edit concurrently?

### 19.4. Solution Hints

- **Q1:** The callback may run multiple times, and emails do not roll back; use an outbox and idempotent worker.
- **Q2:** Neither can be concluded from the retry alone; inspect the error type, account for unknown commit outcomes, and enforce idempotency.
- **Q3:** Yes, managed read transactions also retry eligible errors.
- **Q4:** No; it counts execution attempts rather than successful business operations.
- **Q5:** No; `MERGE` protects pattern existence, whereas increments still re-run on operation replay.
- **Q6:** It blocks duplicate receipts/commits with the same ID and enables reconciliation; verify fingerprints too.
- **Q7:** Return an idempotency conflict; never give payload B the outcome of payload A.
- **Q8:** No; a Neo4j transaction only protects Neo4j data in its transaction scope; external stores require separate coordination.
- **Q9:** `Result` is tied to the transaction/session; materialize DTOs/primitives before the callback returns.
- **Q10:** `neo4j://` uses routing; `bolt://` is a direct connection per driver semantics.
- **Q11:** Causal progress across Neo4j sessions; they do not guarantee Redis/MongoDB/Cassandra updates.
- **Q12:** The retry budget governs retryable errors, not the volume of data Cypher scans/traverses.
- **Q13:** No; deep offsets can still scan and sort many rows.
- **Q14:** No; timeout indicates a dependency failure or unknown write outcome, not not-found.
- **Q15:** Enforce concurrency-tested locks/versions/conditional graph mutations, identity constraints, and/or serialized ownership; `MERGE` on the edge alone is insufficient.

### 19.5. Scenario Extension

Suppose `op-117` committed in Neo4j, but the response was lost. The retry arrives with `operationId=op-118` because the controller generated a fresh UUID. Explain why **no unique constraint on `op-118` can detect** that this is the same user request.

Next, suppose receipt `op-117` remains, yet event `DeviceAssigned(version=8)` is delivered twice by the publisher while `DeviceRemoved(version=9)` was already processed by the Redis consumer. How do you use **version/generation/tombstone** so the cache does not resurrect the removed relationship? Why is a retry-safe Neo4j callback alone not enough to make the whole pipeline exactly-once?

## 20. Checklist for Using Managed Transactions in Java/Neo4j

1. **Know whether to use `executeRead` or `executeWrite`** and its routing impact.
2. **Never assume a callback runs only once.**
3. **Never place HTTP/email/Redis/Cassandra/MongoDB side effects inside a callback** expecting rollback.
4. **Freeze `operationId`, payloadHash, tenant, and business timestamp before the callback** if those values must stay stable across replays.
5. **Keep callbacks short**, avoiding heavy CPU work or blocking external I/O.
6. **Run only Neo4j transaction work and local mapping** inside the callback.
7. **Materialize `Result` into DTOs/primitives** before the callback ends.
8. **Use one long-lived Driver and short-lived Sessions**; never share a Session concurrently across threads.
9. **Specify the database explicitly** when needed; do not confuse database scope with tenant authorization.
10. **Use Cypher parameters**, avoiding concatenating user input.
11. **Enforce unique constraints on business keys and operation IDs** when correctness demands it.
12. **Do not treat `MERGE` as business idempotency for increments or external effects.**
13. **Distinguish commit success, conflict, not found, and unknown outcome.**
14. **Never blindly retry all exceptions** outside managed transactions.
15. **Align retry budgets, query timeouts, and API deadlines.**
16. **Understand driver/bookmark routing** when read-your-writes is required across sessions.
17. **Test contention, deadlocks, and version/cardinality guards on a real graph.**
18. **Do not assume Neo4j transactions cover Redis/Cassandra/MongoDB**; use outbox/sagas.
19. **Give downstream consumers deduplication/versioning** since publishers can redeliver events.
20. **Measure latency, retries, locks, transaction duration, plans, and memory.**
21. **Bound graph expansion, SKIP/LIMIT, and response sizes** per query pattern.
22. **Do not turn errors into `Optional.empty()`** or `applied = false` when state is unknown.
23. **Separate Spring `@Transactional` from managed driver retries** when using both abstractions in one app.
24. **Define operation receipt retention and reconciliation policies** for lost commit ACKs.
25. **Run integration tests against matching Neo4j versions and topologies**; never treat mocks as proof of retry/ACID behavior.

## Conclusion

**Managed transactions** in the Neo4j Java Driver keep Java code cleaner because the Driver manages transaction lifecycles and **can re-run the entire transaction callback** on errors classified as retryable. In exchange, callbacks must be **replay-safe**: no side effects outside Neo4j, no shared mutable state, no fresh operation IDs per attempt, and materialized results before the transaction closes. A Neo4j transaction commits/rolls back graph mutations atomically, yet **does not automatically make an HTTP command execute exactly once**, especially when commit ACKs are lost. For non-idempotent writes, use **stable operation IDs, unique constraints, receipts/fingerprints, and reconciliation paths for unknown outcomes**. When updating Redis, Cassandra, MongoDB, or emitting messages, choose **outbox, idempotent consumers, or sagas** rather than placing external effects inside callbacks. A reliable Java/Neo4j solution combines managed retries, transaction boundaries, causal bookmarks, concurrency testing, query plans, and resource limits aligned with the business contract.
