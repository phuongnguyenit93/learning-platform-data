# Avoiding Nested Retries Across Application Code, Spring, and Drivers

## 1. Why Locally Valid Retries at Every Layer Can Make System Failures Worse

An HTTP request in a Java application can traverse an API gateway, controller, application service, Spring AOP/Retry, repository, and NoSQL driver before reaching MongoDB, Redis, Cassandra, or Neo4j. Each layer may detect a transient failure and want to retry—yet **without a coordinated policy**, those retries stack and nest.

For example:

- API gateway retries up to 2 times.
- Application service runs a 3-attempt loop.
- Spring method carries `@Retryable(maxAttempts = 3)`.
- Driver retries up to 2 times for an eligible operation.

If every mechanism hits its limit and each outer call restarts every inner loop, **one business intent** can trigger up to:

```text
2 × 3 × 3 × 2 = 36 attempts at the lowest layer
```

In practice, many driver retries depend on error type, deadlines, and sometimes time-based rather than fixed attempt limits. The multiplication above is an illustrative model of **retry amplification**, not a claim that every driver executes exactly two attempts.

When a database is already overloaded, 100 inbound requests can turn into hundreds or thousands of connection/query attempts. This grows queues, increases timeouts, and triggers even more retries—a **retry storm**.

This lesson belongs to the **Error Handling** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The focus is working with MongoDB, Redis/Lettuce, Cassandra, and Neo4j drivers in Java without letting **application code, Spring, and drivers retry the same work uncontrollably**.

After this lesson, you should be able to:

1. Identify every location where retries actually happen, including gateways, consumers, client libraries, and transaction callbacks.
2. Distinguish **single-command retry**, **transaction retry**, **whole-use-case retry**, and **reconnect**.
3. Assign **one primary retry owner** per operation, or partition scopes with strict shared limits.
4. Retry only when the error is likely transient **and** repeating the operation is semantically safe.
5. Design overall deadlines, backoff, jitter, retry budgets, backpressure, and observability.
6. Handle **UNKNOWN** write outcomes cleanly when the server may have committed yet the ACK was lost.

## 2. What Retry Is—and What It Is Not

**Retrying** means re-executing the same operation or unit of work after an earlier attempt failed or returned an ambiguous result.

Distinguish it from adjacent mechanisms:

| Mechanism | Meaning | Always Replays the Business Request? |
| --- | --- | --- |
| **Command retry** | Re-sending a command/read/query to the database | Possibly, per API and error type |
| **Transaction retry** | Re-running a transaction/callback per driver rules | May re-execute multiple statements |
| **Reconnect** | Re-establishing TCP/TLS transport after a disconnect | Does not imply the prior sent command can safely re-run |
| **Failover / server selection** | Switching to another eligible node | May switch nodes without replaying the whole use case |
| **Circuit breaker** | Failing fast while a dependency is unhealthy | Not a retry |
| **Timeout / deadline** | Bounding how long an operation may wait | Does not cancel effects already executed on the server |
| **Queue redelivery** | Broker re-delivers an unacknowledged message | May re-process the entire event |
| **Compensation** | Running an offsetting action after a committed step | Not equivalent to cross-store ACID rollback |

A client reconnecting cleanly does not prove a timed-out command **never ran**. And a driver-retried transaction callback can re-run Java code inside the callback—not just a single TCP packet.

### 2.1. Does "Spring Retries Automatically" Hold True?

**Not by default.** Spring Framework, Spring Data, and `@Transactional` do not automatically retry every exception. Retries exist only when explicitly enabled/configured via mechanisms like Spring Retry (`@EnableRetry`, `@Retryable`, or `RetryTemplate`), Resilience4j, HTTP client interceptors, custom loops, or Spring Kafka/broker listeners.

Likewise, Spring Data's **exception translation** mapping driver exceptions into `DataAccessException` subclasses is not a retry. Exception names help classify faults; converting exception types never re-sends a command.

Always **inventory active retry configurations** rather than guessing from the mere presence of Spring Boot.

## 3. Retries Amplify Load Multiplicatively

Suppose the gateway allows **2 attempts**, Spring Retry allows **3 attempts**, and the driver allows **2 attempts** on an eligible read query. Theoretical ceiling:

```text
HTTP request
└── Gateway attempt 1
    └── Spring attempt 1
        ├── Driver attempt 1
        └── Driver attempt 2
    └── Spring attempt 2
        ├── Driver attempt 1
        └── Driver attempt 2
    └── Spring attempt 3
        ├── Driver attempt 1
        └── Driver attempt 2
└── Gateway attempt 2
    └── Spring attempts 1..3, each with Driver attempts 1..2

Maximum total: 2 × 3 × 2 = 12 database attempts
```

If **200 requests** hit a brief glitch simultaneously, worst-case attempts jump from 200 to **2,400**. For a database already near CPU, connection pool, or queue limits, that extra load can stall recovery.

### 3.1. Why Per-Layer Backoff Alone Is Insufficient

If the driver sleeps before retrying, Spring sleeps between driver calls, and the gateway sleeps before replaying the request, total latency compounds across wait cycles—causing clients to time out even when no single attempt was slow.

Layers may also use mismatched timeouts:

```text
Gateway deadline:        800 ms
Spring retry attempts:   3 attempts
Driver request timeout:  500 ms/attempt
Spring backoff:          100 ms, 200 ms
```

Without an **overall deadline**, three driver attempts cannot finish inside 800 ms. When the gateway times out and retries the whole request, the server may still be executing earlier attempts.

Backoff slows the cadence between attempts, yet **does not replace** choosing one retry owner, enforcing global limits, and cancelling expired work where supported.

### 3.2. Why Synchronized Retries Across Replicas Are Dangerous

A database node goes unreachable for 10 seconds. Dozens of Java replicas time out and kick off identical retry schedules:

```text
T0:        500 requests fail
T0+100ms: 500 retries fire together
T0+300ms: 500 retries fire together
T0+700ms: 500 retries fire together
```

This is a **thundering herd**. Randomized jitter spreads retry timestamps, yet without in-flight caps and retry budgets, aggregate traffic can still overwhelm the cluster.

## 4. Two Prerequisites Before Retrying: Transient Fault and Safe Operation

A sound retry policy must satisfy **both questions**:

1. **Is the error likely to recover on retry within a reasonable window?**
2. **Does re-executing preserve business correctness even if the earlier attempt already applied on the server?**

Answering only question 1 is insufficient. A network timeout might clear on the next attempt, yet a Redis `INCR` or payment deduction may already have happened. Blind retries create **double effects**.

### 4.1. Initial Classification Table

| Situation | Auto-Retry? | Reason |
| --- | --- | --- |
| Read by ID hits brief network glitch | Possible if deadline and limits remain | Usually side-effect free |
| Key not found | Normally no | `NOT_FOUND` is a valid outcome, not a transport failure |
| MongoDB schema/validation error | No | Resending identical bad data won't fix it |
| Cassandra LWT `[applied]=false` | Not via infra retry | Condition rejected; handle as conflict |
| Neo4j constraint violation | Never retry as-is | Requires changing data or business intent |
| Redis `INCR` post-send timeout | Never retry blindly | Can increment twice |
| MongoDB write-concern/transport timeout post-send | Classify carefully; may be `UNKNOWN` | Does not prove uncommitted |
| Connection reset proven pre-send | Possible if operation qualifies | Requires clear phase evidence and driver API support |
| Pool acquisition timeout from global saturation | Usually shed/reduce load first | Immediate retries deepen congestion |
| Wrong permissions, password, or TLS config | No | Misconfiguration won't heal in milliseconds |
| Temporary primary/leader failover | Possible within driver capabilities | Must still honor deadlines and safety rules |

This table captures mental rules, **not a fixed list of exception names valid across every driver version**. Exact error codes, labels, and semantics of your driver determine valid retry behavior.

### 4.2. Application-Level "Reads" Can Still Have Side Effects

A method named `getProduct()` might also write audit logs, warm caches, emit analytics, or increment view counts. If Spring Retry wraps the **entire service method**, all of those side effects repeat too—even if the database query inside is read-only.

Keep the retry unit narrow: **retry only the pure read step**, not external side effects merely wrapped inside a "get" method.

## 5. Idempotency: What Makes Write Retries Safe

**Idempotency** means re-executing the same intent creates no additional business effects beyond a single execution under the contract.

Examples:

- Fixed assignment `SET status=ACTIVE` looks idempotent per key, yet if another actor changed it to `PAUSED`, a late retry can **revert state backward**.
- `INCR counter` is not idempotent for the intent "increment once."
- Creating an order with a fresh ID per retry creates multiple orders.
- `UPDATE product WHERE version=7 SET ... version=8` stops an old CAS from applying twice, yet after a timeout a retry returns conflict even when the first attempt succeeded.

### 5.1. Three Mechanisms Frequently Paired Together

| Mechanism | What Problem Does It Solve? | What Is Still Missing? |
| --- | --- | --- |
| Deterministic business key / ID | Avoids accidentally creating multiple records for one entity | Does not distinguish two intents sharing the key |
| CAS / expected version | Prevents overwriting newer state changes | Does not tell which request won after a timeout |
| **Idempotency key / operation ID** | Looks up the outcome of a replayed intent | Requires persisting and querying outcomes within a reliable atomic boundary |

Payment or sensitive state-change requests should carry an **`operationId` unchanged across every attempt**, never generating a fresh UUID per retry.

### 5.2. A Very Common Code Trap

```java
// WRONG if a retry wrapper re-invokes this method:
void placeOrder(CreateOrderCommand command) {
    String orderId = UUID.randomUUID().toString();
    orders.insert(orderId, command);
}
```

If the first insert's reply disappears, the next attempt mints a brand-new ID. Proper design defines the request ID at the **request ingress boundary**, enforces unique constraints or operation records, and ensures one business intent cannot apply twice.

```java
record CreateOrderCommand(
    String operationId, // kept constant across retries
    String customerId,
    List<String> productIds
) {}
```

Putting `operationId` on the DTO alone is not enough: it must be **persisted/checked atomically alongside the mutation** per store guarantees, returning the prior outcome when already processed.

## 6. Choosing One Retry Owner per Unit of Work

A clean way to stop nested retries is declaring **which layer owns retry decisions**.

### 6.1. Suggested Responsibility Matrix

| Operation Type | Usually Suitable Retry Owner | Layer to Restrict |
| --- | --- | --- |
| Eligible MongoDB point read | Driver (if `retryReads` enabled) | Avoid wrapping identical point read with redundant Spring retries |
| Single eligible MongoDB write | Driver when retryable writes meet requirements | Do not wrap un-idempotent use cases with app loops |
| Neo4j managed transaction | Neo4j driver transaction function | Do not wrap `executeWrite`/`executeRead` with Spring Retry |
| Cassandra CQL via `RetryPolicy` | Driver per statement/consistency/idempotence | Adapter must not blindly retry whole batches |
| Simple Redis `GET` | Adapter or one designated bounded wrapper | Avoid stacking HTTP and app retries on top |
| Redis `INCR` / state transitions | Business logic with idempotency/reconciliation | Never retry raw commands on every timeout |
| Multi-store workflow | Application/workflow coordinator per step and operation ID | Never replay an entire saga because a projection step failed |

This is not a rule saying "drivers always beat Spring." Application-level retries make sense when **business semantics decide safety**. What is mandatory is coordinating layers so attempts do not multiply and side effects do not repeat unintentionally.

### 6.2. Declare Policy in One Place Instead of Scattering Across Repositories

Example architecture:

```text
HTTP gateway
  -> overall deadline; never blindly retry sensitive POSTs
Application service
  -> classify intent and track operationId
Storage adapter
  -> inventory default driver retry behavior
NoSQL driver
  -> retry documented eligible commands/errors
Database
```

If an operation requires application-level retries, **document how they interact with driver retries**: either disable overlapping retries where safe and supported, or account for both layers' **attempts, deadlines, and idempotency** inside one shared budget. Never blindly "turn off all driver retries," because drivers often have better visibility into whether bytes were sent and built-in protocol retryable writes safer than homegrown loops.

### 6.3. Retry Owner Need Not Own the Overall Timeout

The request/application boundary typically owns the overall deadline. Drivers still need local connect/socket/request timeouts. The key is **bounding every retry attempt by the remaining time budget** rather than granting each attempt a full fresh timeout.

## 7. Spring Retry: Avoid Annotating Multi-Side-Effect Services with `@Retryable`

Consider this service:

```java
@Service
public class CheckoutService {
    @Retryable(
        retryFor = RuntimeException.class,
        maxAttempts = 3
    )
    public Receipt checkout(CheckoutCommand command) {
        inventory.reserve(command);
        paymentGateway.charge(command);
        orderRepository.save(command);
        emailService.sendConfirmation(command);
        return Receipt.ok();
    }
}
```

This is an **illustrative anti-pattern**:

- Any `RuntimeException`—including validation or authorization errors—triggers retries.
- If `paymentGateway.charge` succeeds and `orderRepository.save` times out, the retry can charge twice.
- If `emailService` fails, the service re-runs reserve/charge/save even though earlier steps already committed.
- If repositories also trigger driver retries, attempts multiply further.

**Never wrap a multi-side-effect use case in a broad retry** without idempotency, compensation, transactions, and outcome ledgers.

### 7.1. Scoping Retries to an Idempotent Read

If **Spring is chosen as retry owner** for a specific idempotent read, configure it narrowly:

```java
@Configuration
@EnableRetry
class RetryConfiguration {
}

@Service
public class ProductLookup {
    private final ProductReadPort readPort;

    ProductLookup(ProductReadPort readPort) {
        this.readPort = readPort;
    }

    @Retryable(
        retryFor = TemporarilyUnavailableException.class,
        maxAttempts = 3,
        backoff = @Backoff(
            delay = 100,
            multiplier = 2.0,
            maxDelay = 300
        )
    )
    public Product loadFromStore(String id) {
        return readPort.findRequired(id);
    }
}
```

In this example:

- `TemporarilyUnavailableException` is an **application-defined exception** emitted after adapter classification.
- The read must genuinely be safe to repeat.
- The annotation fires only when Spring Retry/AOP is enabled and the call **passes through the proxy**.
- Coordinate with driver retries; if the driver retries too, two layers still stack. This annotation **does not enforce an overall deadline**.

You can use `RetryTemplate` or Resilience4j for finer policies (predicates, events, budgets), yet avoid stacking another mechanism alongside it "just in case."

### 7.2. Spring Proxies and Self-Invocation

In standard AOP proxy mode:

```java
@Service
class CatalogService {
    public Product get(String id) {
        return loadWithRetry(id);  // internal call: BYPASSES proxy
    }

    @Retryable(
        retryFor = TemporarilyUnavailableException.class,
        maxAttempts = 3
    )
    public Product loadWithRetry(String id) {
        return ...;
    }
}
```

Calling `this.loadWithRetry()` inside the same bean bypasses the AOP proxy, so `@Retryable` silently fails to run—causing inconsistent behavior across call paths. Extract the retried method into an injected bean and verify actual attempt counts in tests, or configure AOP appropriately instead of assuming.

### 7.3. `@Transactional` and Advice Ordering

`@Transactional` does not retry. When combining `@Transactional` and `@Retryable` on the same or nested methods, verify **interceptor ordering** and where transactions open/close for each attempt.

Often each **attempt needs its own fresh transaction** (where domain rules permit), rather than retrying inside a transaction already marked rollback-only. Still, if a transaction spans multiple steps or leaked external side effects, retrying the whole transaction repeats them.

Never rely on default ordering without verifying in tests. With MongoDB/Neo4j, driver transaction callbacks also retry internally; combining multiple layers demands extra scrutiny.

## 8. MongoDB Java Driver: Retryable Reads/Writes and Transaction Callbacks

MongoDB Java Driver supports **retryable reads** and **retryable writes** for eligible operations under deployment, topology, and command rules.

### 8.1. Distinguishing Driver Retry Scopes

- **Retryable reads:** the driver can retry certain reads on eligible errors.
- **Retryable writes:** the driver can retry supported write commands using MongoDB's operation-identification rules.
- **Transaction callbacks:** helpers like `ClientSession.withTransaction` can retry callbacks or commits on supported error labels.

Do not assume "the driver retries every command" or "every update is safe for the application to repeat." Ineligible operations fail directly; write concerns and topology shape the guarantees.

### 8.2. Illustrative Configuration

```java
MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(mongoUri))
    .retryReads(true)
    .retryWrites(true)
    .build();

MongoClient client = MongoClients.create(settings);
```

When relying on driver retries, **never habitually wrap every `MongoRepository` with Spring `@Retryable(RuntimeException.class)`**. For each use case, clarify which faults the driver handles and which must surface as errors or `UNKNOWN` to the application.

Driver retries can be turned off in specialized designs (e.g., `retryReads(false)`, `retryWrites(false)`, or connection-string parameters), yet **disabling retryable writes does not grant your application idempotency**. Choose based on actual semantics and requirements.

### 8.3. Transaction Callbacks Can Re-Execute

```java
try (ClientSession session = client.startSession()) {
    session.withTransaction(() -> {
        products.updateOne(
            session,
            Filters.eq("_id", productId),
            Updates.set("status", "ACTIVE")
        );
        outbox.insertOne(
            session, new Document("eventId", eventId)
        );
        return null;
    });
}
```

This shows the intended use: updating the product and inserting an outbox entry inside **one MongoDB transaction**, backed by uniqueness/idempotency on `eventId` and business preconditions.

**Never do this** inside the callback:

```java
session.withTransaction(() -> {
    products.updateOne(session, ...);
    paymentGateway.charge(...); // Side effect outside transaction!
    emailService.send(...);      // Can repeat if callback retries
    return null;
});
```

If the callback re-runs, MongoDB aborts writes from the failed attempt, yet cannot roll back external HTTP calls or emails. Use an outbox and post-commit consumers for reliable event delivery.

### 8.4. Errors with Unknown Commit Outcomes

In some failures during commit or lost ACKs, the driver **cannot determine** the final outcome. MongoDB exposes error labels and dedicated transaction rules indicating whether to retry the commit or the transaction.

Never catch any `MongoException` and re-run the **entire `createOrder` service**. If the server already committed, retrying with a new order ID creates duplicates. Maintain operation IDs, look up results, and follow explicit policies for indeterminate cases.

## 9. Redis/Lettuce: Auto-Reconnect Does Not Mean Safe Command Retries

Lettuce uses stateful connections with configurable auto-reconnect. During flaky networking, commands may sit queued, wait to flush, or leave uncertain outcomes—completely different from MongoDB retryable writes.

### 9.1. Which Commands Retry More Safely?

| Command / Group | Initial Assessment | Notes |
| --- | --- | --- |
| `GET` | Retryable when needed within deadline | Data may change between reads |
| `EXISTS` | Usually no side effects | Reflects state at retry time |
| `SET key fixedValue` | Appears key-idempotent | Late retries can overwrite newer writes |
| `DEL key` | Target state "absent" appears idempotent | Key could be recreated between calls |
| `INCR`, `DECR` | **Never retry blindly** | Can increment/decrement twice |
| `LPUSH`, `RPUSH` | **Never retry blindly** | Can push duplicate elements |
| `MULTI/EXEC` | Check connection state and replies | Lost ACK makes execution unclear |
| Multi-field Lua scripts | Depends on script | Redis script atomicity does not make running it twice idempotent |

### 9.2. Reconnect Configuration Is a Transport Policy

Lettuce exposes options governing reconnection and queued-command behavior on disconnect. None of them lets an application assume a timeout means Redis never executed the command.

Example:

```java
RedisClient redisClient = RedisClient.create(redisUri);

StatefulRedisConnection<String, String> connection =
    redisClient.connect();

RedisCommands<String, String> commands =
    connection.sync();

String value = commands.get("product:P-101");

// On shutdown: connection.close(); redisClient.shutdown();
```

In production, configure command timeouts, pending command limits, reconnection policies, backpressure, and disconnected behavior. **Never** call `commands.incr(...)` inside an arbitrary retry loop just because `RedisException` or `RedisCommandTimeoutException` was caught.

### 9.3. Lua Script with Operation ID When Once-Only Semantics Are Required

When business rules demand "one request increments the counter at most once," a Lua script can **check the operation ID and increment inside one script** on keys sharing the same slot/instance.

Sketch:

```lua
-- KEYS[1]: counter key
-- KEYS[2]: processed operations set
-- ARGV[1]: operationId
--
-- Conceptual example: design TTL/retention and bound set growth;
-- both keys must share a hash slot under Cluster.

if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
    return {0, redis.call('GET', KEYS[1])}
end

local after = redis.call('INCR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return {1, after}
```

This illustrates putting **check + update + mark** in one atomic Redis scope—not a production-ready design. Production requires handling script errors, invalid counter values, growth of the operation set, TTL sizing so markers **never expire inside the retry window**, replication/failover, and post-timeout lookups. If exact reply replay is needed, store **per-operation results** rather than just a boolean flag.

### 9.4. Wrong Retries in Cache-Aside

Suppose Redis times out on read and the service falls back to MongoDB. If Spring Retry wraps the whole `ProductService.get`, the app retries both the failing cache and the primary store repeatedly—causing a **cache stampede**.

For non-authoritative caches, after a brief error/miss, fall back to the primary store under bounded concurrency, optionally using single-flight coalescing or TTL jitter so concurrent callers don't hammer the same key. Never turn a non-critical cache glitch into a retry storm against your source of truth.

## 10. Cassandra Java Driver: `RetryPolicy`, Idempotence, and Consistency

Apache Cassandra Java Driver 4.x uses configurable retry policies aligned with request properties. Standard **`SELECT`** queries can often retry safely under policy rules, whereas non-idempotent operations like **counter updates** or **LWTs** need special care.

### 10.1. Do Not Assume Every Statement Is Idempotent

An idempotent statement yields the same data state when re-executed under contract conditions. In Cassandra:

- Fixed-value upserts may look idempotent at the row level, yet server timestamps, TTLs, counters, or side effects alter semantics.
- Regular CQL counter updates **must never be blindly retried** if the first attempt may have applied.
- LWT `IF version = ?` requires checking `[applied]`; a timeout does not prove the condition failed.
- Multi-partition batches do not become SQL transactions and do not permit arbitrary retries.

### 10.2. Set `idempotent` Accurately per Statement

```java
PreparedStatement prepared = cqlSession.prepare(
    "SELECT name FROM product_by_id WHERE product_id = ?"
);

BoundStatement statement = prepared.bind(productId)
    .setIdempotent(true)
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    );

Row row = cqlSession.execute(statement).one();
```

This executes a partition-key `SELECT` with no application side effects, properly flagged idempotent. Never call `setIdempotent(true)` as a blanket trick to "enable fast retries" on `INSERT`, `UPDATE`, or counter statements.

### 10.3. What Does the Driver's Retry Policy Know That the App Does Not?

The driver knows read vs. write error types, how many replicas responded, request/consistency details, and protocol retry eligibility. Thus a driver `RetryPolicy` makes better transport-level retry decisions than a coarse `catch (Exception) { retry(); }` in a service.

However, policies **do not understand full business intent**, such as "this is the sole inventory deduction for order X." Mutations with duplicate-effect hazards require business-level operation IDs, conditions, and reconciliation.

### 10.4. LWT Conflicts Are Outcomes, Not Retryable Errors

```java
PreparedStatement cas = cqlSession.prepare(
    "UPDATE product_by_id " +
    "SET name = ?, version = ? " +
    "WHERE product_id = ? IF version = ?"
);

Row result = cqlSession.execute(
    cas.bind(newName, nextVersion, productId, expectedVersion)
).one();

if (result == null) {
    throw new IllegalStateException("Missing LWT result");
}
boolean applied = result.getBoolean("[applied]");

if (!applied) {
    // VERSION_CONFLICT per business contract.
    // Do not retry the same expectedVersion as a transient error.
}
```

Even without throwing an exception, `[applied] = false` is an unmet condition. Multi-layer retries on "any non-applied outcome" amplify Paxos/LWT load without resolving contention.

## 11. Neo4j Java Driver: Managed Transaction Functions Re-Run Callbacks

Neo4j Java Driver exposes `Session.executeRead` and `Session.executeWrite` (in supported versions) to run **managed transaction functions**. The driver automatically retries the callback on eligible transient errors.

### 11.1. Transaction Callback Example

```java
try (Session session = driver.session()) {
    session.executeWrite(tx -> {
        tx.run(
            "MATCH (p:Product {id: $id}) " +
            "SET p.name = $name",
            Map.of("id", productId, "name", newName)
        ).consume();

        return null;
    });
}
```

When the driver retries, it re-executes the **entire callback body**, which may span several queries. Never send emails, charge APIs, write files, or emit non-idempotent external events inside the callback.

### 11.2. Stacking Spring Retry Multiplies Transaction Attempts

```java
@Retryable(
    retryFor = RuntimeException.class,
    maxAttempts = 3
)
public void updateGraph(String id, String name) {
    try (Session session = driver.session()) {
        session.executeWrite(tx -> {
            tx.run("...", Map.of("id", id, "name", name))
              .consume();
            return null;
        });
    }
}
```

This is an **anti-pattern unless intentionally budgeted**: Neo4j's driver may already have retried the transaction function before throwing; Spring opens a new session and re-runs the **whole transaction** multiple times more. Any external side effects amplify the risk further.

Prefer letting **the driver own managed-transaction retries** per Neo4j error policy with configured max retry time, and let the application handle final failures or `UNKNOWN` outcomes once the driver finishes.

### 11.3. Time-Based Retries Rather Than Fixed Attempt Counts

Neo4j Driver configures a maximum retry duration for managed transactions via `Config` in supported versions. Therefore, **never compute Neo4j's retry ceiling as a fixed attempt count** without checking real configuration or measurements.

Align the driver's max retry time with HTTP deadlines and sibling dependency timeouts. Driver retries still inside driver budget yet past the caller's deadline only generate wasted load.

### 11.4. Auto-Commit Differs from Managed Transactions

Auto-commit queries, explicit transactions, and managed transactions follow **different error/retry paths**. Never assume arbitrary Cypher statements inherit `executeWrite` retry behavior. Likewise, a Neo4j commit never rolls back changes already sent to MongoDB, Redis, or a message broker.

## 12. Comparing All Four Drivers Through a Retry Lens

| System / Java Driver | Mechanisms to Inventory | Operations Requiring Extra Caution | Policy Direction |
| --- | --- | --- | --- |
| **MongoDB Sync Driver** | Retryable reads/writes, transaction callbacks, commit retries | Post-timeout writes, side effects inside `withTransaction` | Let driver handle supported retries; app tracks operation ID and avoids blind workflow loops |
| **Redis Lettuce** | Reconnect, command queue/replay behavior, timeouts, custom retries | `INCR`, `LPUSH`, Lua, `MULTI/EXEC`, cached writes | Assign adapter/app owner per command; manage uncertainty and TTLs |
| **Cassandra Driver 4.x** | `RetryPolicy`, speculative execution if enabled, idempotence flag | Counters, LWTs, TTL/timestamp-sensitive mutations | Bind policy to statement and error class; never stack Spring fan-out retries |
| **Neo4j Driver** | Managed transaction callback retries, routing/failover | Callbacks with external side effects, non-idempotent writes | Driver owns transaction retries; app handles final outcome |
| **Spring / App** | `@Retryable`, `RetryTemplate`, Resilience4j, custom loops, broker redelivery | Services spanning multiple DBs/gateways | Retry only steps with clear contracts inside a shared budget |

**Speculative execution** in some drivers dispatches an extra attempt when a request runs slowly, not after an error. It also **multiplies load** and should only be enabled for truly safe operations per contract.

## 13. Never Retry an Entire Distributed Chain

Consider a product-update use case:

```text
1. MongoDB: update price (source of truth)
2. Redis: DEL cache
3. Neo4j: update graph projection
4. Cassandra: write analytics event
5. HTTP: return response
```

Wrapping the whole method with `@Retryable` means a failure at step 3 after step 1 commits causes the next attempt to re-run step 1—potentially altering versions, duplicating outbox/events, or corrupting state.

### 13.1. Diagram of a Failure-Prone Retry Path

```mermaid
flowchart TD
    A["Spring @Retryable - whole service"] --> M["MongoDB write"]
    M --> R["Redis invalidate"]
    R --> N["Neo4j projection"]
    N --> C["Cassandra event"]
    N -->|Timeout| X["Spring retries service"]
    X --> M
```

The danger is **the service retry restarts from MongoDB**, even though MongoDB already committed before the error.

### 13.2. Authoritative Source Plus Decoupled Per-Step Workflows

Better pattern:

```mermaid
flowchart TD
    API["Java application service"] --> DB["MongoDB transaction\nsource change + outbox"]
    DB --> RESP["Return committed source result"]
    DB --> PUB["Outbox publisher"]
    PUB --> BUS["Broker"]
    BUS --> R["Redis invalidation consumer"]
    BUS --> N["Neo4j projection consumer"]
    BUS --> C["Cassandra event consumer"]

    R --> RD["Independent retry by eventId"]
    N --> ND["Independent retry by eventId/version"]
    C --> CD["Independent retry by eventId"]
```

Key points:

- Write source changes and outbox entries in **one store-supported transaction**.
- Publishers may emit duplicate events on lost ACKs; consumers must be idempotent.
- Each consumer retries **only its own single step** using operation/event IDs, never re-running the whole API.
- On prolonged consumer errors, manage queues, delays, dead-lettering, and reconciliation without tight retry loops.
- Expose clear API semantics: **source committed** differs from **all projections synced**.

When a business invariant strictly requires cross-store atomicity, outbox/eventual consistency alone cannot satisfy it. Redesign data boundaries or use a formal stateful workflow with explicit compensations.

## 14. Retry Budgets: Attempts, Time, and Load Together

A complete retry policy bounds:

1. **Attempts:** includes the initial call. `maxAttempts=3` means at most three calls at that layer, not one initial call plus three retries.
2. **Overall deadline:** total elapsed time from start until giving up.
3. **Per-attempt timeout:** dependency connect/read/request timeouts.
4. **Backoff/jitter:** spacing and randomness between attempts.
5. **Concurrency/bulkhead:** maximum simultaneous executions.
6. **Global retry budget:** ratio or cap on extra retries relative to fresh traffic, especially during outages.
7. **Cancellation:** stop firing futile new attempts once the caller cancels, recognizing client cancellation never rolls back the server.

### 14.1. Time Allocation Example

An endpoint has a 900 ms deadline. After validation, auth, and serialization, ~650 ms remain for DB work:

```text
Request deadline: 900 ms
DB budget:        at most 650 ms
Attempt 1:        200 ms timeout
Backoff + jitter: 50..100 ms
Attempt 2:        timeout <= remaining time
Return/fallback:  before request deadline
```

These numbers are illustrative. **Never** configure Spring for 3 attempts with 500 ms driver timeouts each and expect the endpoint to finish inside 900 ms.

### 14.2. Stopping on Expiry

Pseudocode:

```java
long deadlineNanos = System.nanoTime()
    + totalBudget.toNanos();

for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    long remainingNanos =
        deadlineNanos - System.nanoTime();

    if (remainingNanos <= 0) {
        throw new DeadlineExceededException();
    }

    // Pass per-attempt timeout <= remainingNanos to the driver/client
    // rather than checking only in Java.
    try {
        return store.readWithTimeout(
            productId, Duration.ofNanos(remainingNanos)
        );
    } catch (TemporarilyUnavailableException ex) {
        if (attempt == maxAttempts ||
            !retryClassifier.canRetry(ex)) {
            throw ex;
        }

        Duration pause = backoffWithJitter(attempt);
        if (pause.toNanos() >=
            deadlineNanos - System.nanoTime()) {
            throw new DeadlineExceededException();
        }

        // Sleep or async scheduler matching sync/async execution model.
        pauseBeforeNextAttempt(pause);
    }
}
throw new IllegalStateException("Unreachable");
```

`DeadlineExceededException`, `TemporarilyUnavailableException`, and helpers are **application abstractions**, not built-in APIs across all drivers. In production, preserve interrupt flags, never block Lettuce/Netty event loops, and propagate cancellation through async APIs.

### 14.3. Exponential Backoff with Jitter

Design sketch:

```text
maxDelay = 1,000 ms
base = 100 ms

attempt 1 failure: policy-defined delay, <= base
attempt 2 failure: delay up to 200 ms
attempt 3 failure: delay up to 400 ms
...
Cap at maxDelay; add random jitter.
```

For *full jitter*, draw uniformly in `[0, min(maxDelay, base × 2^k)]`. Guard exponentiation against overflow and clamp to remaining deadline. Avoid identical fixed delays across replicas when thundering herds are a risk.

### 14.4. Why Retry Budgets Matter Even When Individual Requests Are Safe

If all 10,000 read requests retry even once during an outage, traffic nearly doubles right when the backend is crippled. A retry budget **throttles secondary retries** to preserve capacity for fresh requests and recovery. Circuit breakers, bulkheads, and load shedding complement retries, each with clear responsibilities and metrics.

## 15. Classify Errors at the Adapter Instead of Leaking Driver Exceptions

Application services should depend on **behaviors and responsibilities**, not raw MongoDB, Redis, Cassandra, or Neo4j exception classes.

Model sketch:

```java
public enum FailureKind {
    VALIDATION,
    NOT_FOUND,
    CONFLICT,
    AUTHORIZATION,
    TEMPORARY_UNAVAILABLE,
    OVERLOADED,
    TIMEOUT_UNKNOWN_COMMIT,
    PERMANENT_STORAGE_FAILURE
}

public record StoreFailure(
    FailureKind kind,
    String safeCode,
    boolean retryPermitted,
    String operationId
) {}
```

Never compute `retryPermitted` from the exception class alone; weigh **operation type**, dispatch status, idempotency, and deadline. Nor should non-owning callers resend blindly merely because `retryPermitted=true`.

### 15.1. Four Distinct Post-Write States

| Situation | Conclusion | Handling |
| --- | --- | --- |
| Valid ACK meeting required level | `APPLIED` | Return result |
| CAS/LWT returns unmet condition | `CONFLICT` | Caller reloads/merges; no infra retry |
| Pre-send validation failed | `REJECTED` | Fix input |
| Lost response after likely send and commit | `UNKNOWN` | Inspect operation record / reconcile; never claim failed |

`UNKNOWN` is the primary reason **never to repeat mutations blindly**. Some drivers safely retry commands carrying protocol transaction/statement identities; that stays internal to the driver's rules and never authorizes the app to mint a new intent.

### 15.2. Never Treat `NOT_FOUND` as a Retryable Error

Repositories return `Optional.empty()` when an item is absent. If a service throws "not found" and Spring retries it three times, the database takes useless load. In eventual-consistency use cases that **wait for a projection to catch up**, model that as a distinct deadline-bound `minVersion` / event-ACK wait—not conflating "missing key" with "network failure."

## 16. HTTP, Gateway, and Broker Retries: Inventory Outside the Java Service

Retries also occur **upstream and around Spring**:

- Reverse proxies / API gateways retrying configured HTTP methods/statuses.
- Load balancers / service meshes retrying failed connections.
- Internal HTTP clients retrying downstream calls.
- Spring Kafka / message consumers redelivering unacknowledged messages.
- Schedulers/jobs re-running tasks after restarts or failures.

When a business action must apply once per intent, **disabling Spring Retry alone is insufficient**. Trace the entire call chain and keep `operationId` constant across HTTP retries and broker redeliveries.

### 16.1. HTTP Methods Alone Do Not Prove End-to-End Idempotency

`GET` is supposed to be safe per HTTP semantics, yet buggy handlers can mutate state. `PUT` expresses idempotent resource replacement, yet a service that charges a card or sends notifications on each call breaks idempotency.

`POST` **must not be blindly retried** without idempotency. If a gateway retries `POST` after a lost ACK, both HTTP requests reach the server; durable idempotency keys and receipts are mandatory.

### 16.2. Redelivery Repeats the Whole Consumer, Not One Statement

Neo4j consumer example:

```text
Receive ProductUpdated(eventId=evt-101, version=9)
  -> Neo4j transaction commits
  -> Consumer crashes before ACK
Broker delivers evt-101 again
```

The consumer must detect the **already-processed event** or apply version-guarded conditional updates. Relying on Neo4j managed transaction retries helps nothing here; broker redelivery operates at a **completely different outer layer**.

## 17. When Retries Amplify Load: Circuit Breakers, Bulkheads, Fallbacks

Retries should never be the sole response to prolonged store degradation.

### 17.1. Circuit Breakers

Upon repeated eligible failures, a circuit breaker rejects calls fast so unhealthy backends aren't hammered. In half-open state, it admits only limited probes.

Tune thresholds carefully and filter fault types: **business conflicts** are not database outages. Counting `CONFLICT` toward breaker trips during heavy concurrent edits on a popular product can lock out the whole system unnecessarily.

### 17.2. Bulkheads

Cap concurrent/queued operations per dependency so one slow store doesn't drain every thread and connection pool. For Cassandra async fan-outs, Redis pipelines, and expensive graph traversals, bounding concurrency matters more than adding retries.

### 17.3. Semantically Sound Fallbacks

- Redis cache error: fall back to MongoDB if primary capacity allows.
- Neo4j recommendations error: return a default list if contract permits.
- Cassandra view-count error: buffer to a durable queue if event loss is unacceptable.
- MongoDB authoritative pricing failure: never serve stale cached prices to finalize checkout just because "fallbacks are nice."

Fallback paths need **concurrency limits, deadlines, and metrics** too; a cache outage shifting 100% of read load onto MongoDB can cause a cascading outage.

## 18. Observability: Measure Real Attempts, Not Just Exceptions

To detect nested retries, measure **actual database commands issued** per business request and record **which layer retried**.

| Metric / Trace Attribute | Meaning |
| --- | --- |
| `request_id` / `operation_id` | Correlates attempts belonging to one intent |
| `retry.owner` | `driver`, `spring`, `application`, `gateway`, `consumer` |
| `retry.attempt` | Attempt sequence within that owner |
| `retry.reason` | Sanitized classified failure code |
| `db.commands.total` | Physical commands dispatched to the database |
| `retry.additional_attempts_total` | Extra attempts beyond the initial call |
| `retry_exhausted_total` | Attempts or deadline exhausted |
| `retry_budget_rejected_total` | Retries blocked to protect capacity |
| `unknown_write_total` | Writes left unverified after failures |
| `db.pool.wait` | Connection wait time indicating saturation |
| `p95/p99 request latency` | Reveals whether retries push tail latency up |

Keep metric cardinality bounded: never put per-request `operationId` or `productId` in **metric tags**, which explodes time series. Keep correlation IDs in privacy-controlled traces and logs.

### 18.1. Traces Expose Multiplicative Attempts

```text
HTTP request req-301
 └─ Spring ProductService.load  [attempt 1/3]
     └─ MongoDB find             [driver attempt 1]
     └─ MongoDB find             [driver attempt 2]
 └─ Spring ProductService.load  [attempt 2/3]
     └─ MongoDB find             [driver attempt 1]
     └─ MongoDB find             [driver attempt 2]
 └─ Spring ProductService.load  [attempt 3/3]
     └─ MongoDB find             [driver attempt 1]
     └─ MongoDB find             [driver attempt 2]

One request -> up to 6 database attempts
```

Many drivers omit spans for internal retries by default; wire command listeners, driver tracing hooks, or adapter counters. Never judge solely by application exception counts, because driver-handled retries hide beneath the service layer.

### 18.2. Safe Logging

Sample log entry:

```json
{
  "operationId": "req-301",
  "component": "product-read-adapter",
  "retryOwner": "spring",
  "attempt": 2,
  "reason": "TEMPORARY_UNAVAILABLE",
  "remainingDeadlineMs": 220
}
```

Never log credentialed URIs, passwords, tokens, sensitive payloads, or repetitive full stack traces on every attempt. Log diagnostic exception chains cleanly on final failure and emit summary counters for intermediate attempts.

## 19. Testing Nested Retries: Count Real Dispatches

### 19.1. Do Not Just Assert Final "Success"

A test where attempt 1 fails and attempt 2 succeeds can pass even while hitting the database 12 times instead of twice. Verify:

- Call counts at the lowest port/driver boundary.
- Which layer actually performed retries.
- Behavior on permanent failures, transient errors, and unknown-commit timeouts.
- Zero repeated side effects outside transactions.
- Halting new attempts upon deadline expiration.
- Capacity protection when many requests fail concurrently.

### 19.2. Spring Retry Unit Test Example

Assuming `ProductLookup` is proxied by Spring as in Section 7 and a mock port fails twice before succeeding:

```java
@Test
void retriesOnlyTransientReadThreeAttempts() {
    ProductReadPort port = mock(ProductReadPort.class);

    when(port.findRequired("P-101"))
        .thenThrow(new TemporarilyUnavailableException())
        .thenThrow(new TemporarilyUnavailableException())
        .thenReturn(new Product("P-101", "Navy Shirt"));

    // Obtain ProductLookup bean from a Spring test context with @EnableRetry.
    Product actual = productLookup.loadFromStore("P-101");

    assertEquals("P-101", actual.id());
    verify(port, times(3)).findRequired("P-101");
}
```

This illustrates the **core test logic** requiring a Spring test context and project types. It does not measure internal driver retries: if the port wraps a retry-enabled MongoDB driver, three *port calls* can trigger far more wire commands. Pair with integration tests and driver command listeners to verify real dispatch counts.

### 19.3. Minimum Test Matrix

| Scenario | Expected Behavior |
| --- | --- |
| Read succeeds first try | Zero retries |
| Read fails transiently then succeeds | Retries solely via designated owner within budget |
| Validation error | Zero retries |
| `NOT_FOUND` | Zero infrastructure retries |
| MongoDB write commits, ACK lost | Never mints a new write intent; reconciles |
| Redis `INCR` timeout | Never double-increments via automatic app retries |
| Cassandra LWT `[applied]=false` | Returns conflict; never retried as transient |
| Neo4j callback retried by driver | Spring does not multiply attempts past budget |
| Spring self-invocation | Test explicitly verifies whether `@Retryable` triggers |
| Prolonged outage | Breaker/budget caps extra load |
| Concurrent retries across callers | Jitter/bulkhead prevents synchronized spikes |
| Broker redelivers same event | Consumer processes idempotently |
| Deadline expires mid-backoff | Next attempt never starts |
| Java request cancelled | Never claims committed server writes rolled back |

### 19.4. Fault Injection and Execution Traces

Simulate these conditions:

1. Disconnect **before sending** the command.
2. Drop connection **after server applies but before client receives ACK**.
3. Switch primary/leader mid-write.
4. Throttle database latency past the request deadline.
5. Exhaust the connection pool.
6. Fail a secondary step after the primary source committed.

Inspect operation IDs, row/version counts, transaction logs, and outcome ledgers. Especially, the "drop ACK post-commit" test proves the application surfaces **UNKNOWN** instead of blindly retrying.

## 20. Refactoring an Existing App with Overlapping Retries

Suppose an existing system configures:

```text
Gateway retry = 2
Spring @Retryable = 3
Custom RetryTemplate = 3
Mongo driver retryWrites = true
Mongo transaction withTransaction callback retry
```

Never fix this by blindly deleting a `@Retryable` line without understanding the use case. Follow a structured plan:

1. **Map all retries:** list callers, interceptors, libraries, drivers, and brokers/jobs; document predicates, attempt counts, and timeouts everywhere.
2. **Classify operations:** reads, idempotent writes, conditional writes, counters, transactions, multi-store workflows.
3. **Assign one owner:** let drivers handle low-level commands/transactions they understand; let the application coordinate operation-ID workflows; avoid duplicating loops over identical code.
4. **Set overall deadlines:** budget each step and align timeouts so total retries stay inside the deadline.
5. **Identify unsafe retries:** post-timeout writes, callbacks with HTTP/emails, counters, ID generation inside attempts.
6. **Push idempotency to the business boundary:** stable request IDs, unique constraints, operation ledgers, outboxes as needed.
7. **Tune beneficial retries:** narrow transient predicates, max attempts/budgets, backoff + jitter, bulkheads.
8. **Measure before and after:** DB attempts/request, error rates, p95/p99 latency, unknown writes, server load.
9. **Fault-test:** post-commit timeouts, failovers, redeliveries, high concurrency, and fallbacks.
10. **Publish the contract:** clients know when something "definitely failed," "committed," or is "reconciling."

A well-engineered system may **forbid retries** on hazardous operations while **retrying efficiently** on safe reads and transient errors within a tight budget.

## 21. Practical Exercises

### Exercise A: Calculating Retry Amplification

A request passes through a gateway with max 2 attempts, Spring with max 4 attempts, and a driver with max 2 attempts. 100 requests hit errors concurrently and every layer exhausts its attempts.

**Question:** What is the theoretical DB attempt ceiling, and why can real counts differ?

**Answer guide:** `100 × 2 × 4 × 2 = 1,600` attempts. Actual counts can be lower because each layer filters specific error types, deadlines/timeouts cut retries short, drivers retry conditionally, and circuit breakers may reject early. Still, **the configuration exposes a 16× amplification hazard**.

### Exercise B: Redis Counter Timeout

A system tracks purchases using `INCR sales:P-101`. The driver reports a post-send timeout. A Spring service with `@Retryable(maxAttempts=3)` re-invokes the entire method.

**Question:** Why can sales jump by 2–3×? Propose an alternative design.

**Answer guide:** The server may have incremented before losing the ACK. Never retry blindly. Track a stable event/operation ID with an atomic once-only increment mechanism, or append events to a durable source and derive projections from deduplicated events.

### Exercise C: Neo4j and Email

An `executeWrite` callback creates `(User)-[:FOLLOWS]->(Product)` and sends an email. Neo4j hits a transient error and re-runs the callback.

**Question:** How many emails could be sent, and how do you fix it?

**Answer guide:** Multiple emails if sent before the final transaction commits. Persist the change and event intent inside the Neo4j transaction (or use an outbox/workflow) and deliver the email post-commit via an `eventId`/idempotent consumer. Never send emails directly inside retryable callbacks.

### Exercise D: Cassandra LWT Not Applied

`UPDATE ... IF version=7` returns `[applied]=false`. Spring Retry retries every outcome other than `APPLIED`.

**Question:** Should this be retried like a transient failure?

**Answer guide:** No. That is a conditional conflict, not a timeout; reload state and resolve the conflict in business logic. Retrying the stale `expectedVersion` only wastes cluster capacity.

### Exercise E: Is This Test Sufficient?

A test mocks a read repository to fail twice then succeed, asserting `verify(repo, times(3))`. Underneath, the MongoDB driver enables retryable reads.

**Question:** Does this test prove at most three database attempts occurred?

**Answer guide:** No. It only counts repository method calls; each call may execute internal driver retries. Use driver command listeners/tracing or integration tests with fault injection to count wire attempts.

### Exercise F: Assigning Retry Ownership

An API reads a Redis cache, falls back to MongoDB on cache error, and writes a "product viewed" event to Cassandra.

**Task:** Separate the three boundaries; specify where to retry, where not to retry, and where idempotency is needed; describe behavior when Redis is down and when Cassandra event writes end with unknown status.

**Answer guide:** Redis reads use a short timeout and fallback; cap fallback concurrency to MongoDB to prevent cache stampedes. Never retry the entire API just because Cassandra event logging fails after data was already read. Give Cassandra events a stable `eventId`, buffer through a durable queue/outbox/workflow as needed, deduplicate on consumption, and treat unconfirmed event writes as `UNKNOWN`. Assign distinct retry owners per step under a unified total budget.

## 22. Pull Request Review Checklist for Retries

Before merging, verify:

1. **Where do retries live** in this change: gateway, Spring, custom code, driver, broker, or job?
2. Does each layer retry **one command** or a broader scope?
3. Which layer is the **primary owner** for this operation and why?
4. Does `maxAttempts` include the initial attempt, and what is the worst-case aggregate attempt count?
5. Are **overall deadlines** and per-attempt timeouts enforced?
6. Do retries target only eligible transient faults—excluding validation, auth, conflicts, and normal `NOT_FOUND`?
7. Is the operation truly **idempotent**, or backed by an operation ID and outcome ledger to detect duplicates?
8. If the server **commits yet the ACK drops**, does the app return `UNKNOWN` and reconcile instead of creating a new intent?
9. Are MongoDB/Neo4j transaction callbacks free of external side effects?
10. Can retries replay a multi-store workflow after one step already committed?
11. Does Spring `@Retryable` go through a proxy properly, and is its interaction with `@Transactional` verified?
12. Are bulkheads, circuit breakers, backoff + jitter, and retry budgets preventing storms?
13. Do metrics track **attempts per request** by retry owner, and do traces correlate operation IDs?
14. Do tests count physical driver/DB attempts and cover outages, failovers, post-commit timeouts, and consumer redelivery?
15. Have policies been verified against the exact **driver versions and deployment topology** in production?

## 23. Key Takeaways

- **Multi-layer retries multiply database traffic.** Small retry counts at gateway, Spring, and driver layers stack into dozens of DB attempts per user action.
- **Spring does not retry every error automatically.** Retries appear only when Spring Retry, Resilience4j, or custom mechanisms are configured; `@Transactional` and exception translation are not retries.
- **Assign one retry owner per unit of work**, specifying when drivers handle faults, when apps require idempotency/reconciliation, and when retries are forbidden.
- **Retries must evaluate both fault type and re-execution safety.** Idempotent reads differ sharply from `INCR`, payments, emails, and transactions with external side effects.
- **MongoDB** offers conditional retryable reads/writes and transaction callback retries; avoid piling unbounded Spring retries on top.
- **Redis/Lettuce** reconnections do not prove commands didn't run; handle timeout uncertainty carefully for counters, queues, Lua, and transactions.
- **Cassandra** pairs `RetryPolicy` with consistency and statement idempotence; LWT `[applied]=false` is a conflict, not a transient error.
- **Neo4j** managed transaction functions can re-run callbacks repeatedly; keep emails and payments outside callbacks.
- **Timed-out writes may have committed.** Use stable operation IDs, idempotency, versions, and outcome ledgers to reconcile rather than turning timeouts into definite failures.
- **Deadlines, backoff + jitter, circuit breakers, bulkheads, and retry budgets** bound blast radius; observe actual physical attempts rather than just counting exceptions.
- **Never blindly retry a multi-store workflow once a step commits.** Outboxes, idempotent consumers, and step-level orchestration handle local failures without duplicating source writes.
