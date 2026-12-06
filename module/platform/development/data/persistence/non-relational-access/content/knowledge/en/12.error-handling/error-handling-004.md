# Post-Send Timeouts and the Risk of Duplicate Writes on Retry

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — Java applications accessing document, key-value, wide-column, and graph NoSQL stores via MongoDB, Redis, Cassandra, and Neo4j; designing reads/writes, indexes, consistency, transactions, scaling, and error handling.  
> **Chapter:** Error Handling. Focuses on **timeouts occurring after the client has sent a write operation**, recognizing **indeterminate outcomes**, and designing retries without causing duplicate writes or double-executing side effects.

When Java sends `INCRBY balance 100` to Redis, the server may increment the balance and then lose the connection before returning the reply. Java receives a timeout, yet **cannot conclude the command failed**. If Java re-sends the same command without deduplication protection, the balance may be incremented twice. Likewise, a MongoDB `$inc`, a Cassandra counter update, or a Neo4j node/relationship creation command can produce wrong totals or duplicate records under uncontrolled retries.

The key question is **not** "how many times should we retry?", but rather: **"If the first command already committed, is resending safe and how do we verify the outcome?"**

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **pre-send timeouts**, **post-send timeouts with unknown commit status**, and errors explicitly confirmed by the store.
2. Explain why timeouts, socket resets, or lost ACKs **do not prove a transaction rolled back**.
3. Classify idempotent vs. non-idempotent operations; distinguish driver retries from API and message-consumer retries.
4. Design stable `operationId`/`idempotencyKey` values, payload fingerprint checks, result stores, unique constraints, and deduplication windows.
5. Choose suitable mechanisms across MongoDB, Redis, Cassandra, and Neo4j to avoid creating extra records or applying increments/decrements twice.
6. Set retry budgets, backoff, jitter, load limits, and `UNKNOWN/PENDING` states when outcomes cannot yet be determined.
7. Test **post-commit** response loss, concurrent duplicate requests, failovers, message redelivery, and idempotency-key reuse conflicts.

## 2. A Timeout Only Means the Client Ran Out of Waiting Time

A write command can pass through several milestones:

```mermaid
sequenceDiagram
    participant A as Java client
    participant N as Network
    participant D as NoSQL server
    A->>N: Send WRITE, operationId=R42
    N->>D: Forward request
    D->>D: Validate, apply, and commit per policy
    D--xN: Response lost
    Note over A: Wait expired -> timeout
    Note over D: Data may have changed
    A->>D: Reconcile operationId; do not increment again immediately
    D-->>A: Applied / Not applied / Indeterminate
```

If a client fails **before any send attempt occurs**, it may know the request never reached the server. Yet in many async libraries and drivers, a generic exception does not prove whether bytes were already transmitted. Therefore, an application must never infer "unsent" merely from a `timeout` message.

### 2.1. Possible Outcomes

| Failure Timing | What May Have Happened in the Store | Java Response |
| --- | --- | --- |
| Validation rejects before calling driver | This write operation never executed | Return input error; do not retry |
| Failed to select host or connect before sending | Command may be unsent, though must rely on concrete driver evidence | Retry if error is transient and operation is safe |
| Command sent, no response received | May be unstarted, in progress, committed, or aborted | **UNKNOWN**; retry only with idempotency/reconciliation |
| Store returns auth or permission error | Command rejected for specific error reason | Fix credentials/roles; do not retry infinitely |
| Store returns version/unique-key conflict | Business condition mismatched or ID already exists | Read/compare ID + payload; do not blindly assume success |
| Store reports success per ACK policy | Configured ACK threshold met | Record result, while distinguishing ACK from durability across failovers |
| Client times out mid-commit | Outcome unknown; may commit even after first lookup read | Return tracking status; do not conclude "not found = unwritten" |

**Key takeaway:** A lookup query not finding a record **is not absolute proof** that the prior attempt did not or will not commit. The command might still be executing, replicas might lag, or the lookup might use the wrong consistency/routing. Without solid proof, retain an indeterminate state.

### 2.2. Timeouts Across Three Distinct Layers

- **HTTP deadline:** Reverse proxy or HTTP client stops waiting, while the Java API and database may continue executing.
- **Java driver timeout:** Client waited too long to connect, select a node, receive a response, or fetch pages; cancellation semantics depend on the driver.
- **Server-side request/transaction timeout:** Engine terminates work per policy; inspect the concrete response/transaction outcome rather than inferring from HTTP status.

If an HTTP client retries POST, the API server retries the driver, and a message consumer also retries, one business operation can execute **across multiple layers**. Carry a single unified identifier across all layers instead of generating new IDs per layer.

## 3. Distinguishing Safe Retries from Duplicate Writes

**Idempotency** is a property of *observable effects*: executing the same logical operation multiple times yields the same business outcome as executing it once, within the defined scope.

| Operation | Naturally Safe to Resend? | Reason / Conditions |
| --- | --- | --- |
| Redis `SET key "ACTIVE"` | Usually same final value, **but** TTL/event/timestamp side effects may differ | Must consider expiration policy and intervening writes |
| MongoDB `$set status="PAID"` | Same field value, yet can overwrite newer changes | Requires version and status guards for concurrent updates |
| MongoDB `$inc balance by 100` | **No**, if two app attempts execute as independent logical writes | Two runs add 200 unless deduplicated |
| Redis `INCRBY balance 100` | **No** | Increments a second time |
| Cassandra `UPDATE col = constant` | Converges on same value, though timestamps/TTL/concurrent writes apply | Evaluate idempotence per actual statement and semantics |
| Cassandra `UPDATE counter = counter + 1` | **No** | Counter updates can double-count |
| Neo4j `SET n.status = 'PAID'` | Final value may match, yet state transitions need protection | Does not substitute for versioning/authorization |
| Neo4j `CREATE (o:Order ...)` | **No** without constraints/identity | Can create two duplicate business nodes |
| API creating order with `orderId` + unique constraint | Can be **designed** idempotent | Stable ID, matching payload, response replayed |

**Updating to the same value is not enough to make an entire API idempotent.** An API might also bump versions, update `updatedAt`, write audit logs, send emails, record outbox rows, or trigger payments. All of those effects must be covered by deduplication.

### 3.1. Three Retry Layers

1. **Driver retry:** Certain drivers and topologies support retryable commands/transactions via protocol-level request/transaction IDs. This **does not automatically cover every statement, business step, or brand-new POST request**.
2. **Application retry:** A Java service re-invokes a repository method after an exception. Generating a fresh `orderId` or running another `$inc` per attempt causes duplicates even when the underlying driver works properly.
3. **Consumer/API retry:** HTTP gateways, users clicking submit again, job queues redelivering events, or workers crashing post-processing before ACK. Deduplicate at the **business boundary**, not solely inside a single connection.

Never enable three independent retry layers without a shared total cap and unified idempotency.

## 4. Idempotency Contract for a Business Command

API example:

```http
POST /v1/orders
Idempotency-Key: 18f51b7c-7a08-45f2-8844-b783efb227a2
Content-Type: application/json

{
  "cartId": "cart-42",
  "amountMinor": 1999,
  "currency": "USD"
}
```

The backend reuses the exact same key across all attempts of **one logical request**, and uses a new key for a genuinely distinct request.

### 4.1. Minimum Components

| Field / Contract | Role |
| --- | --- |
| `tenantId` / principal | Security boundary; prevents one tenant from inspecting another's results |
| `operationId` or `Idempotency-Key` | Stable identifier of **one** business intent |
| `payloadFingerprint` | Detects key reuse with a modified payload |
| `state` | `IN_PROGRESS`, `SUCCEEDED`, `FAILED_FINAL`, or `UNKNOWN` depending on design |
| `resourceId` | Order/event/transfer ID pre-determined or saved alongside the operation |
| `result` | Sufficient data to replay on retry without re-running side effects |
| `createdAt/expiresAt` | Deduplication retention window covering retries, replays, and policy |
| `version` | Supports compare-and-set / state transitions when workers compete |

**Uniqueness constraint:** e.g., unique on `(tenantId, operationId)` or a tenant-namespaced unique ID. If a repeated key carries a different fingerprint, reject with **409 Conflict** or an equivalent contract error; never arbitrarily pick one payload and report success.

### 4.2. Idempotency State Machine

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> IN_PROGRESS: Claim unique key
    IN_PROGRESS --> SUCCEEDED: Business commit
    IN_PROGRESS --> FAILED_FINAL: Confirmed business error
    IN_PROGRESS --> UNKNOWN: Timed out / commit unclear
    UNKNOWN --> SUCCEEDED: Reconciliation shows committed
    UNKNOWN --> IN_PROGRESS: Proven safe to resume
    UNKNOWN --> MANUAL_REVIEW: Cannot verify
    SUCCEEDED --> SUCCEEDED: Retry same key -> return prior result
    FAILED_FINAL --> FAILED_FINAL: Retry same key -> return prior error
```

This is a conceptual model. For operations backed by transactions, claiming the key and storing the outcome should sit **within the same atomic boundary** as the business mutation. If deduplication markers live in Redis while orders live in MongoDB, losing either store desynchronizes state: use an outbox/saga or choose a single authoritative source.

### 4.3. Key Lifecycle and Retention Limits

An idempotency key expiring before a late replay arrives **opens the door to duplicates**. Compute:

```text
dedupeRetention >= max(
    HTTP client retry window,
    queue redelivery/replay window,
    offline retry window,
    reconciliation window
)
```

This is a design requirement, not an absolute formula if markers can be lost or clocks/retention misconfigured. High-value operations may require a durable **operation ledger**, not just a 24-hour TTL cache. Never embed passwords or PII inside idempotency keys; keys need high entropy, bounded length, and tenant scoping.

## 5. MongoDB: Retryable Writes Differ from Business Retries

### 5.1. `retryWrites` Helps Yet Does Not Replace Business Keys

MongoDB supports **retryable writes** for eligible write operations when connected to compatible deployments and versions. The driver can retry an operation using protocol session/transaction IDs on certain transient errors. Keep in mind:

- Not every command is retryable; multi-document transactions follow separate retry mechanics.
- Driver retries of **one protocol command** differ from an API receiving a new POST and issuing a new `insertOne` or `$inc`.
- If a `withTransaction` callback re-runs, external side effects inside that callback also risk re-running.
- Business integrity still requires **unique IDs, conditional updates, per-operation records, and outcome checks**.

### 5.2. Creating an Order with a Stable ID and Reconciliation Read

MongoDB Java Sync Driver example. Assume `orders` is a `MongoCollection<Document>` configured with an appropriate write concern and `operationId` has been validated:

```java
import com.mongodb.MongoException;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;

String operationId = request.operationId();  // Unchanged across retries.
String fingerprint = request.payloadFingerprint(); // Canonical payload hash.
long amountMinor = request.amountMinor();

Document order = new Document("_id", operationId)
    .append("tenantId", tenantId)
    .append("payloadFingerprint", fingerprint)
    .append("amountMinor", amountMinor)
    .append("state", "CREATED");

try {
    orders.insertOne(order);
    return new OrderResult(operationId, "CREATED");
} catch (MongoException writeFailure) {
    // Same ID may already be committed or claimed concurrently.
    // Reconciliation query should target an authoritative read concern.
    Document existing = orders.find(
        Filters.and(
            Filters.eq("_id", operationId),
            Filters.eq("tenantId", tenantId)
        )
    ).first();

    if (existing != null) {
        String actual = existing.getString("payloadFingerprint");
        if (!fingerprint.equals(actual)) {
            throw new IllegalStateException(
                "Idempotency key reused with different payload"
            );
        }
        // If API needs identical response, persist and read the committed result.
        return new OrderResult(operationId, existing.getString("state"));
    }
    // Not finding it does not prove the first attempt did not or will not commit.
    throw new UncertainWriteException(operationId, writeFailure);
}
```

`OrderResult`, `UncertainWriteException`, and `request` are illustrative application types, not built-in driver classes. Handle cases separately if the reconciliation read itself fails or if access control forbids confirming records owned by another tenant. Here `CREATED` reflects the persisted document state, **not** a completed payment guarantee.

`_id` is collection-wide unique; in multi-tenant systems, namespace IDs properly or use a compound unique key per schema. Keeping `operationId` constant prevents repeated `insertOne` attempts from creating a second document. If the workflow represents a money transfer, **creating only one document** does not make updating balances in another collection atomic; use transactions and scoped idempotency.

### 5.3. Unsafe Example: `$inc` After Timeout

```java
// Without idempotency guard:
accounts.updateOne(
    Filters.eq("_id", accountId),
    new Document("$inc", new Document("balanceMinor", 500))
);

// If the response times out and the app re-runs this same updateOne,
// it may execute as a fresh logical write => balance increases twice.
```

To credit safely, insert a transfer record with a unique `operationId` and update the balance inside the **same MongoDB transaction** when all resources reside in a supported deployment. When duplicate key occurs, reconcile fingerprint/result instead of incrementing again.

## 6. Redis: Increment and Deduplication Marker in One Script

`INCR`/`INCRBY` commands are convenient yet **non-idempotent**. For example:

```redis
INCRBY stock:sku-42:reserved 1
# If the command ran and the ACK was lost, retrying can raise reserved by 2.
```

### 6.1. Lua with One Data Key and One Receipt Key

Example reserving stock units using a Redis Hash `stock:{sku-42}` and marker `op:{sku-42}:req-104`. Both keys share hash tag `{sku-42}` so they map to the same hash slot in Redis Cluster. The marker records the processed quantity to catch same-ID, different-payload retries.

```java
import io.lettuce.core.ScriptOutputType;

String script = """
    local stockKey = KEYS[1]
    local opKey = KEYS[2]
    local qtyText = ARGV[1]
    local ttlSeconds = 604800

    if not qtyText:match('^[1-9]%d*$') then
        return -2
    end
    local qty = tonumber(qtyText)
    local maxSafe = 9007199254740991
    if qty == nil or qty > maxSafe then
        return -2
    end

    local recorded = redis.call('GET', opKey)
    if recorded then
        if recorded == qtyText then return 2 end
        return -3
    end

    local availableText = redis.call('HGET', stockKey, 'available')
    if availableText == false then return -4 end
    if availableText ~= '0'
       and not availableText:match('^[1-9]%d*$') then
        return -4
    end
    local available = tonumber(availableText)
    if available == nil or available > maxSafe then return -4 end
    if available < qty then return 0 end

    -- Numeric bounds checked before mutating state.
    redis.call('HINCRBY', stockKey, 'available', '-' .. qtyText)
    redis.call('SET', opKey, qtyText, 'EX', ttlSeconds)
    return 1
    """;

String[] keys = {
    "stock:{sku-42}",
    "op:{sku-42}:" + operationId
};
Long outcome = connection.sync().eval(
    script, ScriptOutputType.INTEGER, keys, String.valueOf(quantity)
);
// 1=applied, 2=same-content retry, 0=insufficient stock;
// -2=invalid qty, -3=ID reused with different payload, -4=invalid stock.
```

`connection` is a managed Lettuce connection. The example restricts Lua numbers to `2^53 - 1` to avoid integer precision loss in comparisons; `quantity` is a pre-validated positive integer. **Never use this script directly as a full accounting ledger.** Two critical limitations apply:

1. **No rollback on script runtime errors after a write command.** Redis executes scripts without interleaving other commands, yet if `HINCRBY` runs and `SET` marker fails (e.g., OOM or permissions), state is left without a marker. Preflight checks and fault testing are essential; for strict financial invariants, choose a store with true transactional rollback.
2. **Markers have a TTL and Redis replication may be asynchronous.** If a marker expires or vanishes during failover while the stock update survives, a late retry can apply again. Size TTLs beyond the retry window; if effects are permanent, keep a durable operation ledger rather than relying solely on short-lived cache markers.

Logical operations may also span Redis and MongoDB. A Redis Lua script **never** forms an atomic transaction across two separate stores.

### 6.2. Do `MULTI/EXEC` and `WATCH` Replace Idempotency?

`WATCH` detects key modifications prior to `EXEC`, yet if `EXEC` executes and its reply is lost, the client still faces an **unknown outcome**. `MULTI/EXEC` runs queued commands sequentially without interleaving; it does not deduplicate automatically or roll back earlier commands on runtime failures. You still need operation markers or a business state machine rather than relying solely on Redis transactions.

## 7. Cassandra: Counter Retries and LWT `IF NOT EXISTS`

Cassandra distinguishes idempotent from non-idempotent statements; the Java driver includes retry policies, speculative execution, and idempotence flags depending on statement type and configuration. **Never mark a statement idempotent merely to make it retry faster.**

### 7.1. Statements Prone to Duplicate Writes

```sql
UPDATE counters_by_account
SET event_count = event_count + 1
WHERE account_id = 'acc-42';
```

This is a counter update: if the response is lost and the request re-runs, the counter can increment twice. Even for fixed-value assignments, evaluate write timestamps, TTLs, concurrent ordering, and side effects before marking a statement idempotent.

### 7.2. Recording Events with an Operation ID via LWT

An illustrative design treats an **event/operation table as the source of truth**, keyed by a stable request ID:

```sql
CREATE TABLE transfer_requests (
    request_id uuid PRIMARY KEY,
    account_id text,
    amount_minor bigint,
    payload_hash text
);
```

Java Driver 4:

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement insert = session.prepare(
    "INSERT INTO transfer_requests " +
    "(request_id, account_id, amount_minor, payload_hash) " +
    "VALUES (?, ?, ?, ?) IF NOT EXISTS"
);

Row row = session.execute(
    insert.bind(requestId, accountId, amountMinor, payloadHash)
).one();

boolean applied = row != null && row.getBoolean("[applied]");
if (applied) {
    // Recorded new operation within this partition's LWT boundary.
} else {
    // Operation ID already exists: read and compare accountId,
    // amountMinor, payloadHash before returning prior result.
}
```

`session` is an initialized `CqlSession`, `requestId` is a stable UUID, and parameters are pre-validated. LWT carries consensus overhead and requires appropriate consistency/serial consistency settings for your topology. Having a single event record via `IF NOT EXISTS` **does not mean** an account balance in another partition updated atomically with it.

When both creating an event and updating balances across partitions are required, Cassandra does not provide general multi-partition ACID transactions like an RDBMS. Consider an event ledger with idempotent materialized projections, or place co-committed invariants in a store with suitable transactions. Relying on an LWT key claim followed by a separate counter update leaves a crash window where the operation is "claimed" yet unapplied.

### 7.3. LWT Timeouts Can Also Leave Outcomes Indeterminate

If a coordinator times out while proposing/accepting `IF NOT EXISTS`, the client cannot be sure whether the transaction completed. Retrying with the **same** `requestId` may return `[applied]=false` because the first attempt wrote it; read the row and verify its fingerprint. If the read returns nothing or quorum is unavailable, keep UNKNOWN status—never mint a new event ID.

Do not assume `LOCAL_QUORUM` guarantees fsync on every replica, or that `QUORUM` prevents duplicates when **the app generates a fresh `request_id` on every attempt**.

## 8. Neo4j: Transaction Retries and Duplicate Nodes/Relationships

Neo4j Java Driver supports managed transactions via `Session.executeRead`/`executeWrite`. The driver may re-run the callback on certain transient errors. A graph write callback must **never trigger external side effects** such as sending emails or charging cards.

### 8.1. `CREATE` with a Unique Operation ID in the Same Transaction

First establish the schema through proper migrations:

```cypher
CREATE CONSTRAINT applied_operation_id IF NOT EXISTS
FOR (op:AppliedOperation)
REQUIRE op.id IS UNIQUE;
```

Suppose an account node exists with an integer `balanceMinor` property. Within one transaction, create the unique operation and update the account:

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

String cypher = """
    MATCH (a:Account {id: $accountId})
    CREATE (op:AppliedOperation {
        id: $operationId,
        accountId: $accountId,
        deltaMinor: $deltaMinor
    })
    SET a.balanceMinor = a.balanceMinor + $deltaMinor
    RETURN a.balanceMinor AS balanceMinor
    """;

try (Session neoSession = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {

    long newBalance = neoSession.executeWrite(tx ->
        tx.run(cypher, Map.of(
            "accountId", accountId,
            "operationId", operationId,
            "deltaMinor", deltaMinor
        )).single().get("balanceMinor").asLong()
    );
}
```

If a duplicate-ID request arrives after the first commit, the uniqueness constraint causes the subsequent `CREATE` to reject the transaction; hence the balance **cannot be incremented again** in a second successful transaction. The application catches the matching constraint error, reads the existing `AppliedOperation`, compares `accountId`/`deltaMinor`/fingerprint, and returns either the prior outcome or a conflict. If the reconciliation query cannot read, keep the outcome unknown.

**Note:** A unique ID prevents repeating the same operation, yet does not automatically enforce `balanceMinor >= 0`, prevent all concurrent update races, or guard integer overflow. Those invariants need dedicated predicates/locking/state transitions and concurrency tests. Never replace this with `MERGE (op)` followed by **unconditionally** running `SET a.balanceMinor = a.balanceMinor + delta`, as retries would add again.

### 8.2. Graph Transactions Do Not Guard External Side Effects

Creating an `Order` node and `PLACED` relationship in one database transaction is atomic within the graph, while a message broker, Redis cache, or MongoDB collection sits outside it. To emit events, use an outbox/worker or idempotent orchestration rather than publishing inside the managed callback.

## 9. Multi-NoSQL APIs: Source of Truth and State Machines

An order flow might span:

- MongoDB storing orders and payment state.
- Redis caching inventory summaries.
- Cassandra storing event history.
- Neo4j holding customer–order relationships.

No magical `Idempotency-Key` header makes all four stores commit atomically. Choose **one source of truth for business decisions**, and build an explicit stateful pipeline:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant A as Java API
    participant M as MongoDB (source of truth)
    participant W as Outbox Worker
    participant R as Redis/Cassandra/Neo4j
    C->>A: POST order, key=R42
    A->>M: Transaction: order + operation R42 + outbox
    M--xA: Commit response lost
    A->>M: Look up operation R42
    M-->>A: SUCCEEDED (matching fingerprint)
    A-->>C: Result of operation R42
    W->>M: Read committed outbox
    W->>R: Send update with stable eventId
    R-->>W: ACK / timeout
    W->>R: Retry (consumer deduplicates eventId)
```

This illustrates a **reconcilable** outcome. If MongoDB has not answered, Java must never fabricate `SUCCEEDED`; return `PENDING/UNKNOWN` alongside a status-check endpoint.

### 9.1. Outbox Does Not Equal Exactly-Once Transport

A worker can publish successfully and crash before marking the outbox row sent. Upon restart, the event publishes again. Consumers must store `eventId` and process idempotently within their target store. When a target store lacks transactions spanning dedup state and business effects, close the gap with state modeling or reconciliation; **never claim end-to-end exactly-once merely because an outbox exists**.

### 9.2. External Side Effects Need Their Own Identifier

If a payment gateway supports idempotency keys, pass a **stable `paymentOperationId`** when retrying payment calls. If the gateway lacks idempotency support, reconcile transaction status with the provider. Never charge twice over an HTTP 504; never send an email every time a transaction callback retries.

### 9.3. When "At-Least-Once" Is the Right Choice

A system may accept **at-least-once delivery + deduplication** instead of demanding exactly-once network delivery, provided side effects carry stable identities and are reconcilable. For a Redis cache, repeated invalidations of the same key may be acceptable; for payments, balance updates, and shipments, enforce stricter guards.

## 10. Bounded Retry Policies

Retries should not be a knee-jerk reaction to every error. Map behavior by **root cause** and **idempotency**:

| Error Category | Retry Immediately? | Action |
| --- | --- | --- |
| Missing config, bad credentials, unauthorized | No | Fix configuration and access grants |
| Validation / domain rejection | No | Return structured error; preserve state |
| Duplicate key with matching fingerprint | No need to write again | Return stored result |
| Duplicate key with differing payload | No | `409 Conflict` / investigate key misuse |
| Version conflict / failed conditional update | No blind retry | Re-read latest state; decide in domain logic |
| Post-send network reset / timeout | Retry only when effects are guarded | Reuse same `operationId`; reconcile or return UNKNOWN |
| Cluster failover / not leader / temporary unavailable | Possible if operation is idempotent | Bounded exponential backoff + jitter within deadline |
| Rate limit / overload | Can wait per `Retry-After` | Respect budget; prevent retry storms |
| Corrupted data or invalid query/schema | No | Fix code/schema; do not repeat |

### 10.1. Calculating Total Time Budgets

Suppose an API has a 1,500 ms deadline (**illustrative** figures, not product defaults):

```text
Total deadline:          1500 ms
Attempt 1:               400 ms
Backoff + jitter:       ~100 ms
Attempt 2:               400 ms
Outcome reconciliation:  <= 300 ms
Network/CPU headroom:    remainder of deadline
```

Account for pool waits, server selection, connection, TLS, driver retries, and HTTP gateways. Avoid configuring 3 layers with 3 retries each—creating 27 executions—especially on an overloaded cluster. Only retry operations designed to be idempotent; tune real timeouts to SLOs and workload telemetry.

### 10.2. Pseudocode: Deadline-Bound Retries with Stable ID

```java
record Command(
    String operationId,
    String payloadFingerprint,
    long amountMinor
) {}

Result executeSafely(Command command, Deadline deadline) {
    for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
        try {
            return repository.applyIfAbsent(command);
        } catch (PermanentFailure permanent) {
            throw permanent;
        } catch (OutcomeUncertain uncertain) {
            var confirmed = repository.findOperation(
                command.operationId()
            );
            if (confirmed.isPresent()) {
                return validateAndReuse(
                    confirmed.get(), command.payloadFingerprint()
                );
            }
            if (!deadline.hasTimeForAnotherAttempt()) {
                return Result.pending(command.operationId());
            }
            // Retry only when applyIfAbsent provides atomic deduplication.
            backoffWithJitter(attempt, deadline);
        }
    }
    return Result.pending(command.operationId());
}
```

`Deadline`, `Result`, `repository`, exceptions, and helpers are **illustrative application abstractions**, not built-in Java/driver APIs. `findOperation` returning empty does not prove the request didn't commit: the retry loop is safe **only** because `applyIfAbsent` enforces atomic deduplication, identity matching, and payload checks. Without those guarantees, return UNKNOWN and reconcile asynchronously instead of re-executing.

## 11. HTTP Response Classification and User Experience

| Business State | Suggested API Behavior | Meaning |
| --- | --- | --- |
| Confirmed committed | `200/201` with resource ID and stable result | Do not re-run if retried with same key |
| Newly accepted for processing | `202 Accepted` + operation status URL | Business completion not yet guaranteed |
| Confirmed rejected for invalid data | `400/422` per API | Do not retry unmodified payload |
| Key reused with different payload | `409 Conflict` | Client must fix key management |
| Version condition mismatch | `409/412` per ETag/precondition | Read fresh state or resolve conflict |
| Commit outcome unknown | `202/PENDING` if state-tracked, or `503` with operation ID if unverifiable | Must never present as "definitely not created" |
| Store lacks quorum / unavailable | `503` or contract-appropriate error | Keep operation ID so retries don't duplicate |

HTTP status is only an **interface contract**; `503`/`504` itself never proves no side effect occurred. Nor should `202` pretend to be a durable queue unless the server persisted the request under its stated contract.

Frontends should show "Verifying" and poll `GET /operations/{operationId}`. A "Retry" button must reuse the **exact same key** for the same intent rather than minting a new ID per click.

## 12. Observability: Seeing Retries and Duplicates

To detect duplicate-write hazards early, track at minimum:

- `operation_name`, `store`, error category, retry attempt count, timeout count, retry exhausted, outcome unknown count.
- `idempotency_hit`, `idempotency_conflict`, operations stuck `IN_PROGRESS` too long, reconciliation success rate.
- Command/transaction latency p50/p95/p99; total user request duration; connection pool wait; server selection/failover.
- Replication lag, write concern/consistency errors, commit errors, and quorum loss indicators.
- Queue redeliveries, outbox lag, duplicate events suppressed, and committed consumer side effects.
- Unique constraint violation rates split between valid duplicates and payload conflicts.

**Never use raw `operationId`, `userId`, or Redis keys as high-cardinality metric labels.** Investigative traces/logs may store `operationId` under security policies while masking payloads, PII, and credentials. Logs should mark "attempt sent," "response lost," and "reconciliation result" when driver evidence supports them—never claiming "committed" solely because a client logged "sent."

## 13. Fault-Injection Testing

Happy-path tests never prove retry safety. Simulate **lost ACKs after server commit**:

| Scenario | How to Reproduce | Acceptance Criteria |
| --- | --- | --- |
| Pre-send timeout | Block network at connect time | No commit claimed; retries cleanly when safe |
| Post-commit response loss | Proxy/driver harness drops reply after DB write | Exactly one business effect after reconciliation/retry |
| Two requests with same idempotency key | Concurrent launch behind barrier | At most one effect; both get same result or pending |
| Same key, differing payload | Second request alters amount | `409 Conflict`; first record untouched |
| Premature key expiration | Retry after marker TTL | Exposes duplicate risk; tune retention/ledger |
| MongoDB driver + API both retrying | Enable retryable writes + resend POST | Unique identity prevents two orders |
| MongoDB `$inc` without dedup | Drop ACK and re-run | **Bug-proving** test: balance increments twice |
| Redis Lua marker + stock | Drop ACK after script; retry same ID | Marker blocks second reservation while present |
| Redis script fails mid-way after write | Deliberately error on second command | Demonstrates **lack of rollback**; adjust design |
| Cassandra counter timeout | Increment counter then lose response | No auto-retry on non-idempotent counter |
| Cassandra LWT replay | Repeat `INSERT ... IF NOT EXISTS` with same UUID | Single event; replay sees `applied=false` and reconciles |
| Neo4j managed retry | Simulate transient exception / callback retry | Unique operation prevents double increment |
| Crash after event publish | Worker crashes before outbox ACK | Consumer deduplicates; no double payment/email |
| Failover / replica lag | Write then switch primary / read route | Single missing read not treated as uncommitted |
| Multi-layer retries | HTTP + app + driver + consumer | No retry storm; total attempts bounded |
| Status lookup | GET operation while store still unavailable | API returns UNKNOWN/PENDING honestly without false confirmation |

Run destructive fault-injection tests only in authorized environments with test data and recovery paths. Never drop packets or kill production primaries to learn retry mechanics.

### 13.1. A Repeatable Verification Scenario

```text
Given:
  balanceMinor = 1000
  operationId = "R42"
  deltaMinor = 200
When:
  attempt #1 commits at the source of truth
  response is blocked; Java times out
  attempt #2 reuses operationId "R42"
Then:
  balanceMinor = 1200 (not 1400)
  exactly 1 operation ledger row exists for R42
  payloadFingerprint for R42 matches
  operation status returns or reconciles to SUCCEEDED
  emitted outbox/event uses stable eventId; consumer processes once
```

Repeat with two concurrent workers and with a primary change between attempts. Measure actual commands dispatched by the driver, store commits, and external side effects; counting HTTP responses alone never proves the invariant.

## 14. Practical Exercises

**Context:** A Java system manages loyalty point transfers. The source of truth must add exactly `500` points **once** per operation. MongoDB holds user profiles and an operation ledger, Redis caches point balances, Cassandra stores events, and Neo4j tracks relationships. The API gateway times out at 800 ms, though the DB can continue executing.

### Exercise 1 — Scenario Analysis

A user clicks "Add 500 points"; Java calls `$inc` and times out. The client clicks again, and the API generates a new ID and calls `$inc` a second time.

- Identify **every duplicate-creation point** across client, API, driver, and message consumers.
- Why doesn't HTTP 504 prove the first attempt failed to commit?
- Propose updates to the API contract and operation status table.
- If a re-read shows balance = 1,500, is that enough to identify which request wrote it? Explain.

### Exercise 2 — Source-of-Truth and Cache Design

Pick a source of truth for points and design the workflow:

1. Stable `operationId` and fingerprint covering user, delta, and transaction type.
2. Unique constraint/conditional insert combined with point update within a store-supported transaction boundary.
3. Outbox event with stable `eventId`; idempotent Redis cache invalidation/update.
4. Cassandra/Neo4j consumers checking dedup records before side effects using mechanisms with real guarantees.
5. Replay stored result for same key/payload, 409 for mismatched payload, PENDING when unknown.
6. Deadline-bounded retries without weakening durability/consistency under load.

### Exercise 3 — Failure-Injection Test Suite

Build a minimal test suite covering post-commit response loss, two concurrent requests with the same ID, payload conflict, post-publish crash, and expired keys. Expectations:

```text
appliedBusinessEffects(operationId) == 1
recordedFingerprint(operationId) == originalFingerprint
noCrossTenantAccess == true
retryAttempts <= configuredBudget
noUnboundedPendingOperations == true
```

Explain which test proxy/harness tool can drop responses **post-commit**, and distinguish source-of-truth verification metrics from client-side logs.

### Exercise 4 — Design Critique

A teammate suggests: "Just add three retries with exponential backoff to every MongoDB/Redis/Cassandra/Neo4j operation, since NoSQL stores are eventually consistent."

Explain why this proposal fails for `INCRBY`, `$inc`, Cassandra counters, Neo4j `CREATE`, callbacks with external payments, and TTL-based operations. Then state the exact preconditions under which retries *are* allowed for each.

## 15. Pre-Deployment Checklist

- [ ] Explicit **SUCCEEDED/FAILED_FINAL/UNKNOWN** outcomes defined; post-send timeouts never assumed aborted.
- [ ] Every business intent carries one stable operation ID across HTTP, Java, drivers, and consumers.
- [ ] Idempotency keys are scoped by tenant/principal and checked against payload fingerprints.
- [ ] Identity/unique constraints or CAS guard business effects **within the same transaction boundary** wherever possible.
- [ ] No blind retries on `$inc`, `INCRBY`, Cassandra counter updates, or Cypher `CREATE`.
- [ ] Real scope of MongoDB retryable writes, Redis Lua, Cassandra LWT, and Neo4j managed transactions understood.
- [ ] Missing data during reconciliation does not conclude the first attempt cannot commit; in-flight/replica lag handled.
- [ ] Deduplication marker/ledger retention exceeds the retry/replay window; lost/expired marker cases tested.
- [ ] Driver, application, and gateway share a single deadline/retry budget with exponential backoff + jitter and load caps.
- [ ] Retryable callbacks emit no external side effects; outbox/consumer deduplication or gateway idempotency designed.
- [ ] Write concern/consistency is never downgraded just to retry faster during quorum loss.
- [ ] PENDING status endpoint/state available so users check status instead of submitting duplicate requests.
- [ ] Metrics track timeouts, idempotency hits/conflicts, unknown outcomes, replays, reconciliations, and p95/p99.
- [ ] Tests cover lost post-commit ACKs, concurrency, failover, duplicate IDs, payload conflicts, and retry storms.
- [ ] Sensitive data/credentials never appear in logs, operation IDs, or metric labels.

**Completion criteria:** When a NoSQL write times out **after dispatch**, the Java application must explicitly communicate **unknown commit status**, reuse the **exact same business identifier** on retry, ensure retries never duplicate side effects, and provide **reconciliation or pending status** when unverified. Idempotency mechanisms and atomic boundaries—not retry counts—protect correctness across MongoDB, Redis, Cassandra, and Neo4j during network faults and failovers.
