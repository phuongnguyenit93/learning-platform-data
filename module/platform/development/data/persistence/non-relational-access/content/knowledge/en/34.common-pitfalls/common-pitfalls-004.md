# Retrying Every Error When the Prior Operation May Already Have Succeeded

> **Chapter: Common Pitfalls.** In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses MongoDB, Redis, Cassandra, and Neo4j using diverse drivers, timeout mechanisms, and consistency policies. A dangerous mistake is **resending a write operation whenever an exception or timeout occurs**, even though the previous write may already have succeeded on the server. This lesson teaches how to recognize ambiguous outcomes, classify operations, design idempotency, and implement bounded retries to preserve business correctness.

## 1. Scenario: A Timeout Does Not Mean Nothing Was Written

An order confirmation API calls MongoDB to transition status `PENDING → CONFIRMED`, while recording history and emitting an event. The Java client sends the request, waits 2 seconds, and catches `SocketTimeoutException`. The developer concludes “the database did not process it” and immediately re-runs the same operation.

What can actually happen:

1. MongoDB receives the command and completes the update.
2. The response from MongoDB is lost, delayed, or the connection drops.
3. The driver reports a timeout; Java has no way to know whether the operation committed.
4. Java sends a new command, potentially incrementing processing counts, issuing another invoice, appending another event, or bumping a counter.

If the query were solely `set status = CONFIRMED`, re-running might look harmless. Yet when paired with `$inc`, `INCR`, generating a new UUID, adding a graph relationship, deducting a balance, or triggering notifications, business effects easily duplicate. Even assigning the same value again can alter `updatedAt`, TTL, write timestamps, versions, or downstream triggers.

```mermaid
sequenceDiagram
    participant C as Java client
    participant N as Network
    participant D as NoSQL server
    C->>N: Send write command K
    N->>D: Forward K
    D->>D: Commit K successfully
    D--xN: ACK lost
    N--xC: Timeout
    Note over C: Commit outcome unknown
    C->>N: Retry K as a new command
    N->>D: Forward K again
    D->>D: May create a second side effect
```

**Foundational rule:** client-side errors describe what the client *observed*, not necessarily what the server *did*. Therefore, you must distinguish **“definitely not executed”**, **“definitely completed”**, and **“outcome unknown”**.

### Example Business Contract

Suppose a call `confirmOrder(tenant=T7, order=O42)` must perform **one** state transition, increment the order version exactly once, and emit one `OrderConfirmed` intent. Clients may resend requests after disconnects; the system must return a consistent outcome for the same intent. Across Redis cache, Cassandra read models, and Neo4j graphs, updates may arrive later under eventual consistency, yet effects must never duplicate.

## 2. Five Points of Failure and What They Mean

```text
T0                 T1               T2                  T3              T4
Client prepares -> sends over net -> server executes -> server commits -> client gets ACK
    |                |                 |                    |              |
    |                |                 |                    |              +-- Proof of response
    |                |                 |                    +-- Commit may have completed
    |                |                 +-- May be processing / rejected
    |                +-- Uncertain packet arrived
    +-- Pre-send error: can conclude unsent if proven
```

| Failure Point | Example | What Can Be Inferred | Appropriate Action |
|---|---|---|---|
| Before sending, positively verified | Input validation fails in Java | No database effect occurred | Fix input; never retry business errors |
| During send or node selection | Connection reset, unclear if server received | Might not have sent, or might have | Check driver guarantees; default to treating writes as ambiguous |
| Server processing | Client times out while server continues | May succeed after client stopped waiting | Query outcome via operation ID; retry only if safe |
| After commit, before ACK | ACK lost, network timeout | **Written, yet client unaware** | Dedupe/idempotency; do not create a new operation |
| After ACK, before HTTP response | API crashes after DB commit | DB succeeded; user thinks it failed | Client retries with same idempotency key; return stored receipt |

Not all client-thrown exceptions are resolved by error codes alone. For example, `ReadTimeout`, `WriteTimeout`, `SocketTimeout`, `TimeoutException`, and `UnknownTransactionCommitResult` have different meanings by driver and execution phase. Inspect **operation type, timing, server acknowledgment, transaction/session state, and driver error labels**.

### Three Essential States in Reasoning

- **Definite FAILED:** the system has evidence the command was rejected prior to causing effects, such as a concrete validation/permission error. Never treat every `500` as FAILED.
- **Definite COMMITTED:** a durable receipt, version, or record bearing the operation identifier proves the effect completed.
- **UNKNOWN:** insufficient evidence to conclude either way. Look up state and reuse the same identifier if guarded retries are performed.

A read returning no record **is also insufficient** to conclude a write did not commit if the read hit an un-converged replica/cache or the source is still processing.

## 3. Harmful Blind-Retry Patterns

```java
// Wrong: catching every RuntimeException and re-running the write.
for (int attempt = 0; attempt < 5; attempt++) {
    try {
        orderRepository.incrementProcessingCount(orderId);
        return;
    } catch (RuntimeException ignored) {
        // The prior attempt may already have incremented the counter.
    }
}
throw new IllegalStateException("Failed");
```

This pattern commits several mistakes simultaneously: no exception classification; no idempotency key; no total time or rate cap; no side-effect protection; masks root causes. If the server incremented the counter yet lost the ACK on the first four attempts, the total increment can exceed 1 regardless of whether the API eventually succeeds or errors.

Another variant looks cleaner yet remains broken:

```java
// Still risks duplication because each attempt creates a new business ID.
retryTemplate.execute(ctx ->
    paymentEvents.insert(new PaymentEvent(UUID.randomUUID(), orderId)));
```

Because the UUID changes on every retry, the system cannot recognize them as the same intent. Even with a fixed UUID, there must be a **uniqueness constraint** and duplicate handling; reusing an ID when the database permits multiple records still creates duplicates.

### What Does Retrying Change?

| Operation | If Re-Sent After Timeout | Default Safety Level |
|---|---|---|
| Read by ID, no side effects | Re-reads; data may change between calls | Usually write-safe; still needs deadlines/rate limits |
| Setting same field to same value | Final value matches; triggers, timestamps, and versions may differ | Safe only when write contract and metadata confirm |
| Insert with unique business ID | May hit duplicate-key; unclear whether prior attempt created it | Compare key + payload + receipt |
| MongoDB `$inc` or Redis `INCR` | Increments multiple times | Unsafe without application-level deduplication |
| Cassandra counter increment | May increment multiple times | Unsafe under blind retry |
| Neo4j `CREATE` node/relationship | May create duplicate entities | Requires constraints and idempotent patterns |
| Sending email / charging payment / external calls | Side effects duplicate, hard to compensate | Needs target idempotency and outbox/saga |
| Changing TTL / renewing session | May extend lifetime unintentionally | Redefine expiration anchor and version |

Evaluate **all business side effects**, not just the final SQL/CQL/Cypher/Redis command. An operation that looks idempotent in the source DB can still cause downstream consumers to send duplicate notifications when events repeat.

## 4. Classify Errors Before Deciding to Retry

No single error-code table applies identically across all versions of MongoDB, Redis, Cassandra, and Neo4j. Driver labels/exceptions are signals to interpret alongside operation semantics.

| Category | Examples | Strategy |
|---|---|---|
| **Permanent request errors** | Bad input, invalid BSON/JSON, Cypher syntax error, CQL schema mismatch | Never retry as-is; fix code/schema |
| **Auth/permission errors** | Bad credentials, access denied, blocked tenant | Do not hammer retries; fix config/permissions |
| **Business conflicts** | Unique constraint violation, CAS/LWT not applied | Read state and handle per contract; duplicate may mean existing receipt |
| **Transient resource errors** | Server overload, rate limit, replica role change, brief pool shortage | May retry safe operations with budget and backoff |
| **Write timeout / connection reset** | Missing ACK or disconnect after send | Outcome is **ambiguous**; requires idempotency or reliable lookup |
| **Ambiguous transaction commit** | Commit sent, client unaware of result | Follow driver transaction protocol; avoid blindly re-running side effects |
| **Caller deadline expired** | HTTP client cancelled, request timeout passed | Stop synchronous retries; rely on background tracking if durably recorded |

**Never blindly retry every HTTP 5xx**, because `500` is sometimes returned after the source committed while a downstream call failed. `429` or `503` may indicate overload; even then, retry writes only if duplicate protection exists. `Retry-After` provides throttling guidance when supplied by the protocol and must fit within the request deadline.

A well-engineered system uses **per-operation policies**: cache reads, conditional state writes, counter increments, payment charges, projection updates, and transaction recovery each have distinct rules. Seeing `maxAttempts=3` applied across every repository is a red flag worth revisiting.

## 5. Idempotency Keys: Same Intent Produces One Valid Effect

A request may span multiple HTTP attempts while carrying **the same business identifier**, typically named `Idempotency-Key` or `operationId`.

```text
POST /orders/O42/confirm
Idempotency-Key: 8b7c1e4a-...

Body: { "tenantId": "T7" }

Attempt 1: client times out after commit.
Attempt 2: client resends same key and payload.
Server: finds stored receipt, returns same recorded result, creates no new effect.
```

### 5.1. Suggested Durable Structure

A command log/receipt can include:

| Field | Meaning |
|---|---|
| `tenantId` / `callerScope` | Prevents cross-tenant key collisions and result leaks |
| `idempotencyKey` | Stable identifier for a single intent |
| `requestHash` | Detects same key sent with altered payload |
| `state` | `PENDING`, `COMMITTED`, `REJECTED`, or explicit business state |
| `resourceId` / `resultVersion` | References the committed effect |
| `responseCode` / `resultReference` | Replays contractual response on retry |
| `createdAt` / `expiresAt` | Tracks retention and metadata cleanup |
| `lastError` | Operational diagnostics; never store secrets or sensitive data |

You need a **scoped unique constraint/index** (such as `tenantId + idempotencyKey`) and an atomic database claim/commit step. Doing a `SELECT` to check for the key followed by an unprotected `INSERT` leaves a race where two concurrent requests both initiate the effect.

When the same key arrives again:

1. Payload hash **differs** → reject as conflict; do not treat as a new request.
2. Receipt is **COMMITTED** → return stored result without re-executing effects.
3. Receipt is **REJECTED** → return consistent rejection per policy.
4. Receipt is **PENDING** → indicate in-progress or wait briefly; requires lease/fencing and recovery if a worker dies.
5. No receipt found → initiate only if the system guarantees no invisible commit is in flight or the server operation is inherently idempotent.

**Idempotency key TTL must exceed the maximum retry window** and align with the business effect's lifetime. Expiring receipts too soon lets an old request run a second time; conversely, retaining sensitive payloads indefinitely is undesirable. If keys are intentionally reusable after a window, document that clearly in the API contract.

### 5.2. Persist Receipt and Effect in the Same Transaction When Possible

For example, when MongoDB is the authoritative store for orders: updating `orders`, inserting `command_receipts`, and writing `outbox` must commit inside **the same supported MongoDB transaction**. Updating the order first and creating the receipt in a separate call creates a dual-write gap where crashes cause duplicates.

```mermaid
flowchart LR
    C["Client + stable key"] --> A["Java command handler"]
    A --> Q{"Receipt exists?"}
    Q -- "COMMITTED" --> R["Return stored receipt"]
    Q -- "Same key, different payload" --> X["Conflict"]
    Q -- "Absent" --> T["Source transaction"]
    T --> O["Update state"]
    T --> I["Receipt + outbox"]
    I --> Z["Commit/ACK"]
    Z --> S["Relay events"]
    S --> D["Idempotent projection/cache"]
```

When an operation spans two stores with distinct sources of truth, you cannot arbitrarily place a receipt in a third store and pretend it is atomic. Design proper business boundaries: sagas, audited compensation, or one authoritative write store with outbox propagation to derivatives.

## 6. MongoDB: Retryable Writes and Ambiguous Transaction Commits

The MongoDB driver supports **retryable writes** for eligible operations under suitable topology, server version, and configuration. This relies on session/transaction metadata to recognize retries of **the same driver operation**; it does not make arbitrary application-level loops safe.

Example to avoid after a write timeout:

```java
// Risky: application creates two separate operations if retried manually.
collection.updateOne(
    Filters.eq("_id", orderId),
    Updates.inc("processingAttempts", 1)
);
// When outcome is unknown, calling updateOne again as a fresh command
// can increment processingAttempts twice.
```

`retryWrites=true` mitigates transient failures for **eligible driver-retried commands**, yet it does not protect application loops generating fresh requests, side effects outside MongoDB, or ineligible commands. Check your exact driver/server version docs to confirm which operations qualify for automatic retries.

### 6.1. Using State and Version Conditions

For deterministic state transitions, conditional updates prevent repeat application:

```javascript
// Mongosh - example for an existing order.
db.orders.updateOne(
  { tenantId: "T7", orderId: "O42", status: "PENDING", version: 7 },
  {
    $set: { status: "CONFIRMED" },
    $inc: { version: 1 }
  }
);
```

The first successful execution yields `status=CONFIRMED, version=8`; a duplicate no longer matches `PENDING, version=7`. However, `matchedCount=0` could mean someone else updated it, the record does not exist, wrong tenant, or the prior attempt already succeeded. **Never blindly conclude “success” just because a second update matched zero documents.** Read the authoritative state and compare versions and idempotency keys to distinguish.

If a command touches multiple documents, you may need a transaction wrapping command receipts and outbox entries. In MongoDB transactions, two key error labels are:

- `TransientTransactionError`: per supported driver/API mechanics, the **entire transaction** can generally be retried once callback safety and external side effects are verified.
- `UnknownTransactionCommitResult`: commit outcome is unclear; handle via the driver's **commit retry** protocol for that same transaction/session rather than spawning a brand-new business transaction with fresh side effects.

Driver convenience transaction APIs often include built-in retry loops; avoid stacking independent retry layers across Spring, repositories, and HTTP. Because transaction callbacks can re-run, **never** send emails, call Redis, or publish external events inside the callback assuming single execution.

### 6.2. Unique Keys Are Evidence, Not the Whole Contract

If an insert throws `DuplicateKeyException`, the earlier request may have succeeded, OR **a different request** may have reused the same ID with a different payload. Inspect the record by tenant/operation key and request hash, returning either the stored receipt or a conflict error. Never catch all duplicate-key errors and turn them into `200 OK`.

## 7. Redis: `INCR` After a Timeout Can Increment Twice

Consider a processing-counter API:

```text
INCR orders:O42:confirm-count
# Redis actually returns 1, yet ACK is lost.
INCR orders:O42:confirm-count
# Redis actually returns 2.
```

Redis executes commands quickly and sequentially on its engine, yet **server success does not guarantee response delivery to the client**. Lettuce/Jedis timeout and reconnect settings do not automatically make a business `INCR` command idempotent.

### 7.1. Combining Operation-ID Check and Effect in Redis

If the business effect **only** needs to execute in Redis, a Lua script can read an existing receipt or apply the mutation under the same keys. Illustrative counter example assuming keys are properly typed:

```lua
-- KEYS[1]: {T7:O42}:idem:req-123
-- KEYS[2]: {T7:O42}:confirm-count
-- ARGV[1]: receipt TTL (seconds, positive integer)
-- Both keys share a hash tag on Redis Cluster.
local existing = redis.call("GET", KEYS[1])
if existing then
    return tonumber(existing)
end

local counter = redis.call("INCR", KEYS[2])
redis.call("SET", KEYS[1], tostring(counter), "EX", tonumber(ARGV[1]))
return counter
```

Scripts execute their internal commands without interleaving from other Redis clients; retries can read the stored receipt. However, **validate inputs, key types, and runtime error risks before mutating**: a Lua script failing mid-way after a write **does not automatically roll back earlier writes**, so never treat Lua as a multi-step rollback transaction. For sensitive workflows, favor an atomic primitive/data model resilient to expected faults, or separate receipts and effects in a store with stronger transactional support.

For caches, treat Redis as derived data and emit invalidations after source commits via outbox/CDC; retrying key deletions can be idempotent yet still races with **cache fills** and TTLs. For versioned cache updates, compare versions atomically before overwriting payloads so a delayed v7 event never overwrites v8.

### 7.2. `SET NX` Alone Does Not Solve Everything

Some implementations do:

```text
SET idem:req123 PENDING NX EX 300
# If successful, execute business logic in another database.
```

If the process crashes **after claiming PENDING yet before finishing the work**, the request can get stuck; if the key expires while the other store already committed, a stale retry can run a second time. Claiming in Redis and writing to MongoDB remain **two independent operations**. You still need durable receipts/leases/fencing, reconciliation, and redesigned boundaries for strict correctness.

## 8. Cassandra: Write Timeouts, Counters, and Batch Limits

Cassandra typically runs with multiple replicas and configurable consistency levels. On a write timeout, the coordinator may not have collected enough acknowledgments for the requested CL, yet **one or more replicas may already have applied the write**. Unconditional retries are risky, especially for counter updates and side effects.

| Cassandra Operation | Considerations Before Retrying |
|---|---|
| `INSERT` with same partition/clustering keys and identical values | May converge under certain conditions, yet timestamps, TTLs, collection updates, and concurrent writes can alter outcomes |
| `UPDATE` with identical values | Not inherently safe if write timestamps, TTLs, or side effects must be preserved |
| Counter `counter = counter + 1` | Not idempotent: retries increment multiple times |
| LWT `IF ...` | Protects invariants conditionally, yet timeouts still require reading state; does not make whole flow exactly-once |
| `BATCH` | Not a distributed ACID transaction spanning Redis/MongoDB/Neo4j; logged/unlogged and multi-partition batches differ in cost and guarantees |
| Event write by unique ID | Fixed identity prevents duplicate rows, yet payload consistency, ordering, and retention must still be checked |

In the DataStax/Apache Cassandra Java Driver, statement **idempotence** metadata tells the driver whether retries/speculative executions are permitted by policy. For example, in the Java driver:

```java
// Example when query semantics are genuinely idempotent.
SimpleStatement statement = SimpleStatement.builder(
    "INSERT INTO events_by_id (tenant_id, event_id, payload) VALUES (?, ?, ?)"
).addPositionalValues(tenantId, eventId, payload)
 .setIdempotent(true)
 .build();
```

Set `setIdempotent(true)` only if re-sending the identical statement **truly creates no new business effect** given the same ID, timestamps/TTLs, and concurrency. Counters or statements generating fresh IDs per call must stay non-idempotent. Driver retries or speculative execution will not preserve data contracts if operations are mislabeled.

When an `IF NOT EXISTS`/LWT statement returns `[applied]=false`, read the existing record and compare payload/operation keys to distinguish “first attempt already created it” from a genuine conflict. Never treat `[applied]=false` as universal success. For Cassandra TTLs, repeating a write can shift expiration timestamps; test cases where original `expiresAt` must be kept.

## 9. Neo4j: Transaction Callback Retries Re-Run Your Code

The Neo4j Java Driver supports managed transactions; `executeWrite` can re-invoke the transaction function on eligible transient errors per its retry policy. **Code inside the callback can run multiple times**, so side effects external to the database must stay outside the callback.

```java
// Wrong: sending email may happen multiple times if the callback retries.
session.executeWrite(tx -> {
    tx.run("""
        MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
        SET o.status = 'CONFIRMED'
        """, parameters);
    emailService.sendOrderConfirmed(orderId);
    return null;
});
```

A safer approach: perform graph updates and write durable state/events inside the Neo4j transaction per your supported model; dispatch notifications via a separate worker/relay with target idempotency. If Neo4j is only a projection, keep the source of truth and outbox at the source, letting a consumer apply graph changes.

Running `CREATE (o:Order {...})` after a timeout can create duplicate nodes. `MERGE` matches or creates patterns, yet concurrency safety also depends on **uniqueness constraints** and pattern design. In Neo4j:

```cypher
CREATE CONSTRAINT order_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

This reference syntax applies to Neo4j versions supporting composite uniqueness constraints; check your actual version and edition. Update queries should use parameters, tenant keys, version guards, and suitable transactions. On replica read paths, consider causal bookmarks when verifying “written or not” so you do not read a lagging replica and retry erroneously.

Above all: never call `executeWrite` inside a second outer retry wrapper lacking a global budget. A single HTTP call can multiply into dozens of transaction executions across layered retries, spiking P99 and cluster load.

## 10. Writing Across Multiple Stores: Outbox and Idempotent Consumers

Suppose MongoDB is the source of truth, while Redis cache, Cassandra read history, and Neo4j graph are derived data. Code like the following invites **partial success**:

```java
mongoOrders.confirm(orderId);      // Committed
redisCache.invalidate(orderId);    // Timed out
cassandraHistory.append(event);    // Never called
neo4jGraph.upsert(orderId);        // Never called
```

If HTTP retries the whole method, `mongoOrders.confirm` may re-run while each target sits in a different state. Rather than faking a transaction across four stores, design:

1. **Commit source changes and outbox events in the same transaction** at a supporting source, carrying `eventId`, `tenantId`, `aggregateId`, `aggregateVersion`, and schema version.
2. **Publisher** dispatches events from the outbox with retry/backoff and checkpoints; if it crashes after publishing yet before marking sent, events may redeliver.
3. **Consumers** for Redis, Cassandra, and Neo4j deduplicate, enforce per-aggregate/version ordering, and route unrecoverable errors.
4. **Reconciliation** compares the source against projections by version and timestamp; run controlled replays/backfills if lag breaches SLOs.

```mermaid
flowchart LR
    A["Java command + operation key"] --> B["Transactional source"]
    subgraph T["Atomic source transaction"]
      B --> O["Order state"]
      B --> X["Outbox event"]
    end
    X --> P["Publisher / CDC"]
    P --> E["Broker: at-least-once"]
    E --> R["Redis cache"]
    E --> C["Cassandra history"]
    E --> N["Neo4j projection"]
    R --> Q["Version / reconciliation"]
    C --> Q
    N --> Q
```

**At-least-once delivery** means events can be delivered multiple times; consumers must ensure duplicate events do not duplicate business effects. “Exactly once” within a specific broker or API segment does not mean **end-to-end exactly-once across external systems outside the transaction boundary**.

If two stores both hold authoritative data with independent business effects, you need multi-step sagas, audited compensation, and incident procedures. Compensation is not ACID rollback: a sent email cannot be “recalled”, and financial adjustments require explicit reversing entries.

## 11. Safe Retry Policies Require an End-to-End Budget

Only after **proving an operation is safe to retry** should you pick a policy. A policy for idempotent writes typically includes:

- **Global deadline** measured from request arrival; all retries, backoffs, and driver timeouts must fit inside it.
- **Small, justified max attempts** (e.g., max 3); never retry infinitely inside synchronous APIs.
- **Exponential backoff + jitter** to keep clients from retrying in lockstep.
- **Exception classification**: retry only transient classes on guarded operations; fail fast on validation/auth/permission/schema errors.
- **Per-attempt timeouts** and pool wait budgets; never let one attempt outlast the global deadline.
- **Respect overload signals** like `Retry-After` when present, plus load shedding/circuit breakers.
- **Preserve operation ID, payload hash, and context** across all attempts; never rotate keys on retry.
- **Single retry owner** or coordinated cross-layer caps; avoid stacking driver + library + HTTP retries blindly.

Rule-of-thumb estimate: if three independent layers each configure 3 attempts, underlying calls **can reach 27** for a single request. This is an illustrative upper bound when each layer exhausts its attempts; actual amplification depends on drivers, timeouts, and error flows. Uncontrolled retries prolong outages via overload and pool exhaustion.

### 11.1. Java Example: Retrying With Same Key, Receipt Lookup, and Deadline

This is a **logic skeleton** decoupled from specific drivers; `IdempotentCommandPort` must only be implemented if the server durably deduplicates commands by `tenant + operationKey`. `findReceipt` must use a read path sufficiently consistent for the contract, remembering that an unseen receipt could still represent an in-flight commit.

```java
import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

record Command(String tenantId, String orderId, String operationKey) {}
record Receipt(String orderId, long version) {}

interface IdempotentCommandPort {
    Receipt confirm(Command command) throws TransientCommandException;
    Optional<Receipt> findReceipt(String tenantId, String operationKey);
}

class TransientCommandException extends RuntimeException {
    TransientCommandException(String message) { super(message); }
}

final class SafeRetryCoordinator {
    private final IdempotentCommandPort port;

    SafeRetryCoordinator(IdempotentCommandPort port) {
        this.port = port;
    }

    Receipt execute(Command command) throws InterruptedException {
        long deadlineNanos = System.nanoTime()
            + Duration.ofSeconds(3).toNanos();
        TransientCommandException last = null;

        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                // Server must deduplicate using the same operationKey.
                return port.confirm(command);
            } catch (TransientCommandException e) {
                last = e;
                Optional<Receipt> receipt = port.findReceipt(
                    command.tenantId(), command.operationKey());
                if (receipt.isPresent()) {
                    return receipt.get();
                }

                // Missing receipt does not prove the prior attempt did not commit.
                // Retrying is valid only because port.confirm is genuinely idempotent.
                long remaining = deadlineNanos - System.nanoTime();
                if (remaining <= 0 || attempt == 3) {
                    break;
                }
                long capMillis = Math.min(400L, 50L << (attempt - 1));
                long jitterMillis = ThreadLocalRandom.current()
                    .nextLong(capMillis + 1);
                long sleepNanos = Math.min(
                    remaining, TimeUnit.MILLISECONDS.toNanos(jitterMillis));
                TimeUnit.NANOSECONDS.sleep(sleepNanos);
            }
        }
        throw new IllegalStateException(
            "Outcome still unknown; query by operation key", last);
    }
}
```

In a real application, `findReceipt` can also fail or time out; give it its own policy and clear exception mapping. The snippet assumes `confirm` will not run past the deadline because **each driver call has its own timeout configured**; otherwise a loop-level deadline alone cannot guarantee finishing within 3 seconds. `InterruptedException` must be propagated or restore the interrupt flag per project conventions.

When the budget expires, return **UNKNOWN/PENDING** for APIs offering status lookup (e.g., via `operationId`) and let reconciliation/workers follow up. Never claim “failed and rolled back” merely because Java ran out of attempts. For non-idempotent operations, never place them behind `IdempotentCommandPort` to legitimize retries by interface naming.

### 11.2. Stop Retrying When Caller Timed Out Without Background Obligation

If an HTTP request is cancelled, the server may still be completing the operation. Distinguish **stopping synchronous waiting** from **cancelling business intent**. A command durably written to an outbox must still finish in the background per contract, while the API may close with a receipt/operation status. Do not spawn extra synchronous requests once the deadline has passed.

## 12. Testing the “Committed Yet Lost ACK” Scenario

Pure logic unit tests verify deduplication, yet this failure mode must also be tested at the integration layer using real databases/drivers, fault injection, and reliable hooks around commit points.

### 12.1. Simple JUnit 5 Simulation

This example creates **one** effect before simulating a lost ACK, then accepts the same operation key again:

```java
import org.junit.jupiter.api.Test;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;

class LostAckIdempotencyTest {
    record Receipt(String key, int sequence) {}

    static final class FakeServer {
        private final Map<String, Receipt> receipts = new ConcurrentHashMap<>();
        private final AtomicInteger effects = new AtomicInteger();
        private boolean dropFirstAck = true;

        Receipt submit(String tenant, String operationKey) {
            String scopedKey = tenant + ":" + operationKey;
            Receipt receipt = receipts.computeIfAbsent(scopedKey,
                key -> new Receipt(key, effects.incrementAndGet()));

            if (dropFirstAck) {
                dropFirstAck = false;
                throw new RuntimeException("ACK lost after commit");
            }
            return receipt;
        }

        int effectCount() {
            return effects.get();
        }
    }

    @Test
    void sameKeyAfterLostAckDoesNotDuplicateEffect() {
        FakeServer server = new FakeServer();

        assertThrows(RuntimeException.class,
            () -> server.submit("T7", "req-123"));
        assertEquals(1, server.effectCount()); // Server committed.

        Receipt second = server.submit("T7", "req-123");
        assertEquals(1, second.sequence());
        assertEquals(1, server.effectCount()); // Did not increment again.
    }
}
```

This test demonstrates that **a client-side error does not prove the server did not write**. Because `FakeServer` uses an in-memory map, it cannot prove crash consistency, unique indexes, transactions, or real retries of MongoDB/Redis/Cassandra/Neo4j. In production, receipts must be durably persisted and atomically claimed rather than relying on an in-JVM boolean.

### 12.2. Required Integration / Fault-Injection Matrix

| Injected Fault Point | Expected Behavior After Retry With Same Key |
|---|---|
| Error before server receives request | Processed once when connectivity recovers |
| Server commits, ACK cut | Receipt reflects commit, side effect occurs once |
| Driver timeout during transaction commit | Uses driver's commit verification/retry flow without re-running external side effects |
| HTTP server crashes after DB commit | Client retrying same key gets stored result |
| Two concurrent HTTP requests with same key | No duplicate records/effects; in-progress state handled |
| Same key, different payload | Conflict error; two operations never conflated |
| Outbox publisher crashes after broker ACK | Events may repeat, yet idempotent consumers absorb them |
| Consumer receives v9 then v8 | Projection does not regress |
| Redis `INCR` ACK lost | Deduplication ensures counter increments once if required by contract |
| Cassandra LWT timeout | State re-read; timeout never equated with `[applied]=false` |
| Neo4j managed transaction callback re-runs | No duplicate emails or external side effects |
| Retries hit budget under DB overload | Stops on time; metrics and UNKNOWN outcome clearly reported |

In Java, JUnit 5, Testcontainers, and Toxiproxy can inject latency or sever connections. To accurately reproduce **commit succeeded yet ACK lost**, you often need a server/proxy hook or controlled test double: cutting connections “at random” does not prove a commit actually occurred. Inspect source records, receipts, and actual side effects before concluding.

For eventual read models, poll with a timeout (e.g., Awaitility) waiting for the target `aggregateVersion`; avoid fixed `Thread.sleep` assertions. Note replica/cache read settings, as “not yet visible” may simply be propagation lag.

## 13. Observability and Mitigating Retry Storms

Systems with broken retries exhibit: climbing P99, multiple DB calls inside one trace, duplicate events, high waiting connection counts, high DB CPU/IO, and flat error rates despite raising `maxAttempts`.

| Metric | Why It Matters | Analysis Tip |
|---|---|---|
| Attempts per logical operation | Detects single business commands running excessively | Break down by operation and store |
| Retry reasons | Distinguishes timeouts, rate limits, conflicts, auth | Alert on retrying non-retryable errors |
| Ambiguous outcomes | Tracks writes with unknown results | Verify receipts and lookup flows exist |
| Idempotency hit/miss/conflict | Measures deduped requests and misused keys | Rising conflicts hint at client bugs |
| Duplicate side effects | Catches repeated counters/events/relationships | Reconcile by business ID |
| Retry budget exhausted | Shows which operations hit deadlines | Verify UNKNOWN handling and follow-up |
| Pool wait/active connections | Retries saturating pools | Compare offered load vs real throughput |
| Outbox pending age / consumer lag | Multi-store sync falling behind | Compare against freshness SLOs |
| Circuit breaker/overload | Checks if retries amplify incidents | Reduce attempts, enforce backpressure |
| P95/P99 latency | Shows per-layer retry impact | Measure end-to-end and server separately |

Never put `idempotencyKey`, `tenantId`, `orderId`, raw commands, or tokens into **metric labels**: cardinality explodes and leaks data. Record correlation IDs in access-controlled traces/logs along with operation fingerprints, attempt counts, and final outcomes. During production incidents, never replay counter-increment or payment commands just to “see if it still fails”.

### Short Runbook When Duplicate Processing Is Observed

1. **Stop the duplication source:** temporarily disable the offending retry layer or faulty write path to halt irreversible side effects.
2. **Identify the operation:** correlate tenant, business ID, idempotency key, traces, attempt timestamps, and receipt/transaction IDs.
3. **Verify the source:** read state at sufficient consistency, inspect versions, events/outbox, and effect counts; separate double execution from double delivery/logging.
4. **Pinpoint the failure window:** lost ACK post-commit, callback retries, duplicate consumer, or client rotating keys on each attempt?
5. **Controlled remediation:** rebuild/replay versioned derived data; for payments or authoritative state, reconcile/audit and execute business-level compensating actions.
6. **Prevent recurrence:** fix idempotency scope, unique constraints, retry policies, timeout budgets, fault-injection tests, and duplicate alerts.
7. **Verify:** re-sending the same key produces one effect; genuine transient faults recover within limits; UNKNOWN states report cleanly.

## 14. Hands-On Exercise: Fixing an Order Confirmation API

**Problem:** A Java API serves `POST /orders/{id}/confirm`. Currently it calls `mongoOrders.setConfirmed()`, `redisCounters.incr()`, and `neo4jRelations.create()`. On any `RuntimeException`, the method retries up to five times. When a proxy drops the Redis command ACK, the counter increments twice; occasionally Neo4j ends up with duplicate relationships.

**Redesign Requirements:**

1. Draw timelines for pre-commit faults and **post-commit lost-ACK** faults at each store. State what may have been written and what remains uncertain at each point.
2. Designate MongoDB as the authoritative order-state store (for this exercise). Create unique receipts on `tenantId + idempotencyKey`, storing request hash, result/order version, and outbox events **inside the source transaction**.
3. Update the API to accept a stable client key. Repeating the same key returns the stored receipt; reusing a key with a different body reports a conflict.
4. Replace synchronous Redis/Neo4j updates with outbox consumers. Redis updates caches/counters idempotently; Neo4j uses uniqueness constraints and version guards. If the counter is purely a projection, consider deriving/recomputing it from the source rather than blindly incrementing on each pass.
5. Configure per-operation retry budgets. Never retry validation/auth errors; write timeouts must rely on receipts or idempotent semantics; avoid unbounded multi-layer retries.
6. Write integration tests for **post-commit lost ACK**, two concurrent identical keys, Neo4j callback re-execution, duplicate event delivery, and out-of-order events. Isolate test data per tenant.
7. Measure attempts per operation, idempotency hits, duplicate side effects, P95/P99 latency, and outbox lag before and after the change.

### Acceptance Criteria

- For one command and one idempotency key, **one** order version commits per business state and emits one matching outbox intent.
- Client timeout followed by retrying the same key creates **zero** extra side effects; a lookup path exists while outcomes remain UNKNOWN.
- Redis/Neo4j/Cassandra (when acting as projections) converge by version within agreed SLOs; duplicate deliveries do not corrupt data.
- Retries enforce deadlines and backoff/jitter and apply only where proven safe; expired budgets report status accurately rather than claiming rollback.
- Tests, traces, and reconciliation evidence confirm no unauthorized duplicate records or relationships remain.

### Incident Analysis Template

```text
Operation / tenant (anonymized) / stable idempotency key:
Primary operation and side effects:
Source of truth / projections:
Attempt 1: sent at / failed at / server ACK seen?:
Status COMMITTED / FAILED / UNKNOWN and evidence:
Receipt / payload hash / source version:
Retry counts at HTTP, framework, and driver layers:
Redis / Cassandra / Neo4j and outbox event outcomes:
Operations verified idempotent:
Timeout budget / backoff / retryable error classes:
Fault-injection and reconciliation results:
Safeguards against recurrence and manual escalation cases:
```

## 15. Key Takeaways

No “retry on any error” rule is safe for all NoSQL commands. **A timeout only proves the client did not receive a response on time, not that the server failed to commit.** Before retrying a write, prove that repeating the same intent cannot duplicate effects—even if a prior request completed with a lost ACK or a transaction callback re-runs.

In Java applications, define source-of-truth boundaries, use durable operation/idempotency keys, implement conditional updates or receipt-backed transactions, classify driver errors, enforce deadlines/backoff, and test failures inside commit windows. When syncing to Redis, Cassandra, or Neo4j, handle duplicate delivery via outbox, versioning, and reconciliation. Good retry logic **helps systems recover from transient faults while preserving business correctness**.
