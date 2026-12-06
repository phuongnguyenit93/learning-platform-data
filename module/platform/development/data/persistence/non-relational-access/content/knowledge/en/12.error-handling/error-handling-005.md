# Designing Idempotency Keys and Persisting Operation Outcomes When Needed

## 1. Why Can a Single Request Execute Multiple Times?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications interact with MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). When connections drop, time out, or services restart, callers may resend the exact same request even though the datastore already persisted the write. If order creation, stock deduction, counter increments, or graph relationship creation runs a second time, the system creates **duplicate business effects**.

Consider `POST /orders`:

```text
T1  Client sends create order, requestId = R42
T2  Java service validates request and writes Order O42
T3  Database commits successfully
T4  HTTP connection drops before response reaches client
T5  Client does not know outcome, resends the same operation
T6  Server treats it as a new request => creates Order O43 (WRONG)
```

Business-level **idempotency** means: when *the same intent* arrives again with the same identity/idempotency key and matching valid payload, the system does not apply the business effect a second time. Instead, it typically returns the **recorded outcome** from the initial execution rather than re-running it.

A crucial principle: after a timeout, **clients cannot infer the command failed**. The server may never have received it, may still be processing before commit, or may have committed and lost the response. Consequently, "retry on timeout" is safe only with explicit operation policies and deduplication guards.

### 1.1. Four Scenarios to Distinguish

| Scenario | Did Database Process It? | What Does Client Know? | Correct Decision |
|---|---|---|---|
| Request never reached server | No | Network error or timeout | Safe to resend using the same key |
| Request arrived, still processing | Unknown | No final outcome yet | Prevent two workers from executing the effect concurrently |
| Mutation committed, response lost | Yes | Timeout | Look up and return the committed result |
| Resent with same key but different payload | Earlier operation may exist | Not equivalent to original request | Reject as **key reuse mismatch** |

For domains such as payments, ticketing, or scarce resource allocation, inspecting only the final value of one field is rarely enough: two side effects can leave the same final field value yet still represent two distinct transactions.

## 2. Idempotent Operations Differ from "Exactly-Once"

**Result idempotency** is a property of an operation or business contract. **End-to-end exactly-once** requires tracking and controlling execution of every observable effect across multiple components; it cannot be assumed merely from a Java driver retry option, a local transaction, or a messaging broker.

| Operation | Safe to Repeat by Default? | Reason |
|---|---|---|
| Redis `SET key "ACTIVE"` | Usually yields same final value if no other conditions/side effects exist | Writes a fixed value, though can still overwrite newer versions |
| MongoDB `$set status = "PAID"` | Final value may match | Does not guard transitions, revisions, or attached events/rewards |
| Redis `INCR counter` | **No** | Increments by one on every call |
| MongoDB `$inc available: -1` | **No** | Resending can deduct twice |
| Cassandra counter update | **No** when duplicate-effect protection is required | Retries can repeat the delta in some scenarios |
| Neo4j `CREATE (n:Order {...})` | **No** | Can create extra nodes without uniqueness/idempotency |
| Neo4j `MERGE` on unique business key | Can prevent duplicate entities within design rules | Requires constraints and no external side effects inside transactions |
| HTTP `POST /orders` with key + durable receipt | Can be idempotent under a **properly built API contract** | Requires key scoping, fingerprint, concurrency, and committed-data guards |

Deduplication designs generally target **at-least-once delivery + idempotent processing**. A request or message may arrive multiple times, yet the system recognizes it as **one business intent**.

Do not confuse this with **optimistic locking**: revision/CAS detects concurrent updates, yet if request A succeeded and is retried with its old revision, the system may return `CONFLICT` without recognizing **A itself changed the revision**. Returning A's original result typically requires an operation ID or persisted receipt state.

## 3. Designing Idempotency Keys

Normally the client generates a fresh random key per **logical operation** and keeps that key unchanged across retries. For example:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 8e1d0b55-43fd-4f57-a15e-95d229b9dc53

{"productId":"p-42","quantity":1}
```

The key shown is illustrative. Use a random UUID or an equivalent high-entropy identifier, avoiding collision-prone values or sensitive data like passwords. **A key is not an auth token**: possessing a key never bypasses authorization.

### 3.1. Defining Uniqueness Scope

Never treat the raw header string as a global key for everything. Contracts usually bind keys to:

```text
tenant / principal
  + logical operation or route
  + client-supplied idempotency key
```

For example, logical scope `(tenant-7, CREATE_ORDER, 8e1d...)`. The same key from another tenant or operation **must never resolve to tenant-7's outcome**. Use unambiguous encoding (tuples, length-prefixing, or structured keys); if concatenating with a delimiter, prevent user inputs from injecting that delimiter and causing collisions.

Rules to specify:

- **Who generates the key?** The client must keep it steady across retries. If the backend mints a fresh key on each inbound request, two retries cannot be linked as one intent.
- **Length and character bounds:** reject overly long keys or control characters; apply rate limits/quotas to avoid unbounded dedup record growth.
- **Validity lifetime:** how long is a key remembered? Must exceed actual retry/redelivery windows; irreversible actions like payments may demand longer persistence than short caches.
- **Authorization scope:** derive tenant identity from server authentication context, never trusting an unverified tenant header.
- **Retrievability:** same key + same payload must yield a consistent status or result even when the client missed the initial response.

### 3.2. Request Payload Fingerprinting

**Never equate "same key" with "same request."** A client might reuse an old key while changing `quantity = 1` to `quantity = 3`. If the server looks up only the key and replays the old order, the new request goes silently ignored.

Store a **request fingerprint** alongside the key, such as a hash of:

```text
method + logicalOperation + normalizedRouteParameters
+ canonicalRequestBody + relevantBusinessContext
```

When receiving a duplicate key:

1. If the fingerprint **matches** the stored one: replay the result or return in-progress status.
2. If the fingerprint **differs**: reject with a stable error code, typically `409 Conflict` per API contract.

Define **canonicalization**: normalize JSON key ordering, numeric representations, defaults, and missing-vs-null rules. A body with reordered keys carrying identical semantics should not be treated as a new request solely because raw bytes differ. Conversely, omitting a business-relevant field causes distinct requests to collide. Hashing raw bytes is valid only if your contract explicitly requires byte-level equality.

A SHA-256 fingerprint is not a cryptographic signature and does not replace authorization. If payloads carry personal data or low-entropy domains, storing plain hashes can allow guessing; consider an internal-keyed HMAC and avoid logging raw payloads. Protect idempotency records under your data retention and security policies.

### 3.3. What Should Be Stored Alongside a Key?

A typical **idempotency receipt**:

```json
{
  "tenantId": "tenant-7",
  "operation": "CREATE_ORDER",
  "idempotencyKey": "8e1d0b55-43fd-4f57-a15e-95d229b9dc53",
  "requestFingerprint": "sha256-of-canonical-request",
  "status": "COMPLETED",
  "resourceId": "order-942",
  "httpStatus": 201,
  "responseBody": {"orderId": "order-942", "status": "CREATED"},
  "completedAt": "2026-11-29T10:20:00Z",
  "expiresAt": "2026-12-06T10:20:00Z"
}
```

This is a **logical model**, not a rigid schema forced onto every datastore. Capturing `httpStatus` and `responseBody` lets the server replay the exact committed reply instead of reconstructing it from an entity that may later change or be deleted.

**Avoid storing excessive sensitive data** purely for replay. Store IDs, outcome codes, and versions instead of full JSON whenever replies contain PII/tokens or require live state. When storing only an ID and re-reading, explicitly specify whether replays return **the original snapshot** or **current resource state**; those semantics differ.

## 4. Request State Machine

An idempotency receipt can transition through states:

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: Accept key
    IN_PROGRESS --> COMPLETED: Mutation + receipt completed
    IN_PROGRESS --> REJECTED: Final business failure
    IN_PROGRESS --> RECOVERABLE: Lease expired / unknown outcome
    RECOVERABLE --> IN_PROGRESS: Controlled worker takeover
    RECOVERABLE --> COMPLETED: Reconciliation finds committed
    RECOVERABLE --> REJECTED: Reconciliation confirms impossible
```

**Persisting a separate `IN_PROGRESS` step is unnecessary** for short operations that commit both the mutation and receipt **within one transaction**. Long-running tasks or external service calls require in-progress/lease states and crash-recovery rules.

| State | Meaning | Behavior When Same Key Arrives Again |
|---|---|---|
| Absent | No record of this operation yet | Attempt to claim the key via concurrency-safe write |
| `IN_PROGRESS` | A worker is currently executing or awaiting result | Do not run a second parallel effect; return pending or retry hint |
| `COMPLETED` | Final outcome committed | Replay response or fetch resource per contract |
| `REJECTED` (terminal) | Operation permanently rejected under defined rules | May replay the same error per policy |
| `RECOVERABLE`/unknown | Previous worker died or ACK unclear | Reconcile outcome; take over only with lease/fencing/dedup |

### 4.1. Deciding Which Errors to Persist for Replay

Not all errors carry identical semantics:

| Outcome | Persist for Replay? | Reason |
|---|---|---|
| Order created, HTTP 201 | **Yes** | Client retry must receive the same order ID without creating a second order |
| Insufficient stock when policy treats it as final | **Possible** | Same key replays same rejection; retrying after restock requires a new key |
| Malformed payload before key claim | **Usually no** | Pre-execution input error; no business work ran |
| AuthN/AuthZ failure | **Never cache as proof of permission** | Permissions must be verified per request and may change |
| Timeout after sending write | **Indeterminate** | Never store `FAILED` without confirming whether it committed |
| Transient infra failure before work starts | Usually allow retry with same key | Avoid freezing a transient 503 before execution begins |
| External payment pending result | Persist state and transaction ID | Prevent re-charging as a new payment after lost responses |

Some APIs persist certain server errors under explicit contracts, yet **there is no universal rule that every HTTP 500 should be replayed**. Decide based on whether side effects may have committed and how recovery works.

### 4.2. Atomic Boundaries and Crash Windows

Consider a broken sequence:

```text
1. Write "IN_PROGRESS" to Redis.
2. Create Order in MongoDB.
3. Write "COMPLETED" to Redis.
```

If the process crashes between steps 2 and 3, MongoDB holds the Order while Redis still thinks execution didn't finish. Once TTL expires and a new worker creates another Order, the idempotency key fails to stop duplicates.

**Core principle:** whenever possible, write the **business mutation and final receipt within one atomic boundary of the authoritative store**. When spanning two stores without a shared transaction, build a **recovery workflow** with stable IDs, reconciliation queries, state machines, outboxes, or compensation—never string three commands together hoping all three succeed.

## 5. End-to-End Idempotent API Flow

```mermaid
flowchart TD
    A[POST with Idempotency-Key] --> B[Authenticate + authorize + validate]
    B --> C[Canonicalize request and compute fingerprint]
    C --> D[Look up / claim key with atomic guard]
    D --> E{Already exists?}
    E -->|Yes, different fingerprint| F[409 KEY_REUSE_MISMATCH]
    E -->|Yes, COMPLETED| G[Replay stored result]
    E -->|Yes, in progress| H[Pending / Retry-After]
    E -->|No| I[Execute conditional mutation]
    I --> J[Commit mutation + receipt or advance workflow]
    J --> K{Commit outcome clear?}
    K -->|Yes| G
    K -->|No| L[Reconcile via operation ID]
    L --> D
```

This diagram expresses a **logical contract**, not a mandate that each box be a separate database round trip. Better implementations use a single transaction to enforce uniqueness, mutate state, and save the receipt; duplicate-key branches run inside exception handling.

An API specification should clarify:

- Is the key header mandatory for operations with non-repeatable effects?
- When two identical keys arrive concurrently, does the server return pending, wait, or return a retryable error?
- Which code signals mismatch, and does it hide details of the previously stored payload?
- How long are results retained, and after expiration is the key treated as fresh?
- Do replays return the original status/body or read current resource state?
- How are non-database side effects (payments, emails, events) deduplicated?

**Recommendation:** separate "same business ID," "same request key," and "same payload." Buying the same product twice with the same quantity can be **two valid orders** if the user intentionally clicks purchase twice using two distinct keys. Never deduplicate solely by payload hash and accidentally block legitimate repeat purchases.

## 6. Java: Input Contracts, Fingerprints, and Result Types

Place idempotency at the **use-case / command-handler boundary**, not scattered across controllers and repositories where each layer interprets keys differently.

### 6.1. Store-Agnostic Data Model

```java
import java.util.Objects;

record CommandIdentity(
    String tenantId,
    String operation,
    String idempotencyKey,
    String fingerprint
) {
    CommandIdentity {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(operation);
        Objects.requireNonNull(idempotencyKey);
        Objects.requireNonNull(fingerprint);
    }
}

enum ReceiptState {
    IN_PROGRESS, COMPLETED, REJECTED, RECOVERABLE
}

record StoredReply(
    int httpStatus,
    String responseJson,
    String resourceId
) {}

sealed interface CommandResult
    permits Applied, Replayed, Pending, KeyMismatch, Unknown {}

record Applied(StoredReply reply) implements CommandResult {}
record Replayed(StoredReply reply) implements CommandResult {}
record Pending(String operationId) implements CommandResult {}
record KeyMismatch() implements CommandResult {}
record Unknown(String operationId) implements CommandResult {}
```

This uses Java 17+ `record` and `sealed` types. It represents an application-layer contract, **not** an implication that MongoDB, Redis, Cassandra, and Neo4j drivers emit identical errors or support identical transactions.

Distinguishing `Applied` from `Replayed` helps observability, while clients may still receive the same HTTP status/body per contract. Never convert `Pending`/`Unknown` into "final failure" without proof.

### 6.2. Deterministic Fingerprinting Rules

The Java 17 snippet below assumes the API layer already produced **canonical JSON** via a tested canonicalizer (formatting, defaults, key ordering, numbers, missing vs. null):

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class RequestFingerprints {
    static String sha256(
            String tenantId, String logicalOperation,
            String canonicalJson) {
        try {
            String input = tenantId.length() + ":" + tenantId
                + logicalOperation.length() + ":" + logicalOperation
                + canonicalJson.length() + ":" + canonicalJson;
            byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(input.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
```

Length-prefixing Java strings separates segments cleanly to prevent delimiter-injection collisions. In production across multiple languages, standardize encoding explicitly (typically UTF-8 byte lengths or a canonical binary format). Use HMAC if raw payload fingerprints could be brute-forced; protect HMAC secrets carefully.

**Never call `toString()` on an arbitrary Java Map and hash it**: map iteration order, value formatting, and object representations can vary across versions. When upgrading request schemas, version canonicalization rules and define compatibility for older receipts.

### 6.3. Consistent HTTP Responses

| Scenario | Suggested Response | Notes |
|---|---|---|
| First execution succeeds | `201 Created`, `Location`, body with order ID | Persist replayable status/body or sufficient data to reconstruct |
| Same key, same fingerprint, finished | Return original response (e.g. 201) or documented replay contract | Do not create a second resource |
| Same key, different payload | `409 Conflict` or documented equivalent | Never leak prior payload, especially across principals |
| Same key currently running | `202 Accepted` + operation URL / `Retry-After`, or `409` in-progress per design | Never start a second worker |
| Missing/invalid required key | `400 Bad Request` per API convention | Validate before side-effect execution |
| Invalid authorization | `401/403` | Never let receipts bypass current permission checks |
| Commit outcome unknown | `202/503` or domain-specific status lookup response | Never claim "order not created" when uncertain |

APIs may emit a diagnostic header like `Idempotency-Replayed: true` if no sensitive data leaks. Replaying a stored `201` is valid when documented in API specs; there is no rule forcing it into `200` merely because it is a retry.

## 7. MongoDB: Receipt and Business Mutation in the Same Transaction

MongoDB supports **unique indexes**, conditional updates, and multi-document transactions on compatible topologies. When order creation must also save a separate receipt, a **transaction within the same MongoDB deployment** avoids "Order exists without receipt" mismatches.

### 7.1. Scoped Unique Indexes

```javascript
db.idempotency_receipts.createIndex(
  { tenantId: 1, operation: 1, key: 1 },
  { unique: true }
);

// Consider TTL only when policy permits forgetting idempotency keys.
db.idempotency_receipts.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);

db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);
```

Do not rely on `findOne(receipt)` followed by `insertOne` to stop races: **two concurrent requests can both observe no receipt**. The unique index guarantees only one record per scope exists, while the transaction binds the receipt to the business write.

When TTL deletes a receipt, reusing that key later can look like a fresh request. For operations that must never repeat during a resource's lifetime, store **permanent idempotency markers inside the business data** or use a non-expiring unique index; align shorter receipt TTLs with product contracts.

### 7.2. Sample Transaction with MongoDB Sync Driver

The Java example below illustrates the **first-attempt write path**. It assumes validated inputs: `tenantId`, `key`, `fingerprint`, `orderId`, and `responseJson`.

```java
import com.mongodb.ReadConcern;
import com.mongodb.TransactionOptions;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.Date;

final class MongoOrderUnit {
    static void createOnce(
        MongoClient client,
        MongoCollection<Document> orders,
        MongoCollection<Document> receipts,
        String tenantId, String key, String fingerprint,
        String orderId, String responseJson, Date expiresAt
    ) {
        // Generate orderId and responseJson outside the callback
        // so callback retries reuse the exact same logical outcome.
        var options = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .build();

        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                receipts.insertOne(session, new Document()
                    .append("tenantId", tenantId)
                    .append("operation", "CREATE_ORDER")
                    .append("key", key)
                    .append("fingerprint", fingerprint)
                    .append("state", "COMPLETED")
                    .append("resourceId", orderId)
                    .append("httpStatus", 201)
                    .append("responseJson", responseJson)
                    .append("createdAt", new Date())
                    .append("expiresAt", expiresAt));

                orders.insertOne(session, new Document()
                    .append("tenantId", tenantId)
                    .append("orderId", orderId)
                    .append("status", "CREATED")
                    .append("requestKey", key));
                return null;
            }, options);
        }
    }
}
```

The transaction commits only when both inserts succeed. If the same scope appears a second time, the receipt's unique index fails the losing writer with **duplicate-key/conflict**, preventing a second Order from committing. The caller should:

1. Catch and match the **exact duplicate-key error code**, rather than treating every exception as a duplicate key.
2. Read the existing receipt from an authoritative source.
3. Verify the current request's fingerprint and authorization.
4. If matching and `COMPLETED`, return stored `httpStatus`/`responseJson`; if differing, return `KEY_REUSE_MISMATCH`.
5. If no receipt is visible and commit state is uncertain, reconcile/retry **safely** using the operation ID without minting a new key.

This code intentionally **avoids calling payment gateways, sending emails, or publishing messages** inside the callback, because managed transactions can retry callbacks on transient failures. Computing IDs and expected replies outside the callback avoids regenerating fresh IDs during internal retries. After confirmed commit, trigger external side effects via outbox/idempotent consumers.

### 7.3. When MongoDB Needs No Separate Receipt

If a client supplies a unique resource ID—such as a workflow `orderId`—and only one document needs inserting, the **resource's unique key** itself acts as the deduplication guard. On duplicate key, read the existing resource and verify ownership and fingerprint. However:

- Never treat someone else's `orderId` as proof that the current caller's request succeeded.
- If an Order undergoes multiple subsequent actions, define per-operation idempotency policies.
- If responses include fields that mutate later, decide how to replay original snapshots.
- If creation spans multiple documents, a single unique key does not guard the whole operation.

With conditional `findOneAndUpdate`, `lastOperationId`/revision can protect a document against immediate replay. Remember that **a single `lastOperationId` field retains only the latest operation**; an older request replayed after subsequent updates will no longer be recognized. Size retention and history tracking to match real retry windows.

## 8. Redis: Key Check, Mutation, and Receipt in One Script

Redis fits key/hash/counter operations when **all mutated data fits inside one command/script boundary**. Commands like `INCR` or `DECR` mutate again on resend, requiring an operation ID whenever double execution is unacceptable.

Assume Redis is the **authoritative source for a temporary quota**, not a cache over another store. Each request decrements one quota unit and stores the decided outcome:

- `KEYS[1]`: Receipt Hash for a scoped, validated key.
- `KEYS[2]`: String storing remaining quota.
- `ARGV[1]`: fingerprint; `ARGV[2]`: receipt TTL in milliseconds.

### 8.1. Deduplicated Lua Script

```lua
-- KEYS[1] = idem:{tenant-7:quota}:<request-key>
-- KEYS[2] = quota:{tenant-7:quota}
-- ARGV[1] = request fingerprint
-- ARGV[2] = receipt TTL milliseconds, already validated > 0

local existing = redis.call('HGET', KEYS[1], 'fingerprint')
if existing then
  if existing ~= ARGV[1] then
    return {'KEY_REUSE_MISMATCH'}
  end
  return {
    'REPLAY',
    redis.call('HGET', KEYS[1], 'httpStatus'),
    redis.call('HGET', KEYS[1], 'body')
  }
end

local raw = redis.call('GET', KEYS[2])
if not raw or not tonumber(raw) then
  return {'MISSING_OR_INVALID_QUOTA'}
end

local status = '200'
local body = '{"reserved":true}'
local remaining = tonumber(raw)

if remaining < 1 then
  status = '409'
  body = '{"reserved":false,"reason":"NO_CAPACITY"}'
else
  redis.call('DECR', KEYS[2])
end

redis.call('HSET', KEYS[1],
    'fingerprint', ARGV[1],
    'httpStatus', status,
    'body', body)
redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[2]))
return {'APPLIED', status, body}
```

In Redis Cluster, **every key accessed by the script must map to the same hash slot**; hash tags illustrate one way to co-locate them. In production, encode scope and key names cleanly from tenant/resource values while preventing delimiter injection from user input.

A Redis script executes atomically with respect to **interleaving from other commands**, yet **provides no SQL-style transaction rollback** if a runtime error occurs mid-script after earlier writes. The snippet validates inputs before decrementing to minimize errors, while production code must still check key types, TTLs, numeric bounds, and failure paths rather than assuming every command inside the script always succeeds.

When a first request finds zero quota, this example **chooses to store 409 as the terminal outcome for that key**. Once quota is replenished, a **new key** starts a new business attempt. If your product expects 409 to be retryable with the same key once conditions improve, implement a different state policy explicitly—never cache 409 while simultaneously expecting the old key to retry.

### 8.2. Why `SET NX` Followed by Separate Steps Is Insufficient

A common mistake:

```text
SET idem:R42 IN_PROGRESS NX EX 60
DECR quota:tenant-7
SET idem:R42 COMPLETED
```

If the worker crashes right after `DECR`, `IN_PROGRESS` expires and another worker runs `DECR` a second time. `SET NX` only blocks **concurrent execution during a lease window**; it does not form a transaction with another mutation.

When Redis itself owns the mutated state, bundling check–mutate–receipt inside a script/function solves that single-store case. When the business mutation resides in **MongoDB or Neo4j**, a Redis script cannot commit for the other database: use the authoritative store's mechanisms and reconciliation.

### 8.3. TTL, Memory Eviction, and Persistence

Redis receipts can vanish due to TTL, eviction, failover, or persistence settings. If a receipt disappears while the quota/order change remains, an old retry looks new. Evaluate:

- Is Redis allowed to **evict** idempotency keys? If not, adjust `maxmemory-policy` and storage tier.
- With unsynced AOF/RDB, how well do receipts and mutations survive crashes? Can replication lag drop receipts on failover?
- **An atomic script does not guarantee durability across all failures.**
- Does `responseBody` inside the Hash contain PII or tokens? Should you keep only outcome codes/resource IDs?
- Once a key expires, does another durable business identity prevent long-term repeats?

Spring Data Redis invokes Lua scripts via `RedisTemplate.execute(...)` or Redis client script/function APIs. Keep return codes/structures typed, test Redis timeout behavior, and never store a receipt in Redis if it is the **sole proof** of a mutation committed in a different datastore.

## 9. Cassandra: Conditional Receipt Inserts and Cross-Partition Limits

Cassandra distributes data by partition and provides **lightweight transactions (LWT)** such as `IF NOT EXISTS` to resolve contention when accepting an operation at most once.

### 9.1. Accepting One Command Record per Scope

Suppose **the accepted command row itself is the business data to persist** (appending an identified command/event):

```sql
CREATE TABLE accepted_commands (
    tenant_id text,
    operation_id text,
    request_fingerprint text,
    command_type text,
    result_code text,
    result_json text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, operation_id))
);

INSERT INTO accepted_commands (
    tenant_id, operation_id, request_fingerprint,
    command_type, result_code, result_json, created_at
)
VALUES (
    'tenant-7', 'R42', 'fingerprint-1',
    'ACCEPT_EVENT', 'ACCEPTED', '{"eventId":"R42"}',
    toTimestamp(now())
)
IF NOT EXISTS;
```

Here `(tenant_id, operation_id)` defines one partition and one command. **LWT** ensures under Cassandra semantics that two competing conditional inserts for the same key cannot both return `[applied] = true`.

The application must read `[applied]`, and when false:

1. Read the existing record.
2. Compare `request_fingerprint` with the current request.
3. If identical, return stored `result_code`/`result_json` per contract.
4. If different, report a key-reuse mismatch.

When recording a unique event is the entire mutation, this avoids a separate receipt table because **the command row itself is the business effect**. If a downstream worker reads `accepted_commands` and triggers external side effects, add worker-side idempotency; LWT on the command row does not automatically deduplicate external calls.

### 9.2. Java Driver: Inspecting `[applied]`

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;

final class CassandraCommandReceipt {
    static boolean acceptOnce(
            CqlSession session,
            String tenantId, String operationId, String fingerprint,
            String resultJson) {

        PreparedStatement statement = session.prepare(
            "INSERT INTO accepted_commands " +
            "(tenant_id, operation_id, request_fingerprint, " +
            "command_type, result_code, result_json, created_at) " +
            "VALUES (?, ?, ?, ?, ?, ?, ?) IF NOT EXISTS");

        ResultSet result = session.execute(statement.bind(
            tenantId, operationId, fingerprint,
            "ACCEPT_EVENT", "ACCEPTED", resultJson, Instant.now()));

        Row first = result.one();
        if (first == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return first.getBoolean("[applied]");
    }
}
```

When `false`, never assume fingerprints match; inspect the stored row. On timeouts or uncertain LWT outcomes, **do not assume it wasn't inserted**. Re-read by key under suitable consistency or reconcile using the operation ID.

LWT adds coordination latency under contention; reserve it for writes requiring CAS. Scope conditions and serial consistency must be configured and tested against your Cassandra version and topology.

### 9.3. Receipts and Writes Across Separate Tables/Partitions

A common design flaw:

```text
LWT: INSERT receipt R42 IF NOT EXISTS  -> APPLIED
UPDATE inventory_by_product SET quantity = quantity - 1
```

Here we have **two operations**, with the inventory table likely in a different partition. Crashing after LWT and before updating inventory leaves a receipt saying accepted while stock wasn't deducted. Reordering simply flips the inconsistency window.

**Cassandra LWT is not a general ACID transaction spanning arbitrary partitions, tables, or datastores.** To preserve invariants:

- Model data so **the mutation and dedup state share one conditional update unit**, where Cassandra semantics truly support it.
- Or persist an **identified command/event** and have workers execute it via a retry + idempotency protocol at the effect's authoritative store.
- Or host the invariant in a transaction-capable datastore and treat Cassandra as history/read model.

Creating a separate `request_receipts` table with a different key does not make two writes atomic merely because both use `LOCAL_QUORUM`. Consistency levels govern replica acknowledgments, not multi-statement business atomicity.

### 9.4. Receipt TTL Is Not Business TTL

When setting TTLs on receipts or commands:

- Receipts can expire while the business effect persists.
- Expiring/deleting data in Cassandra produces tombstones, impacting compaction and repair; factor in the cost of high-volume short-TTL receipts.
- If an operation must never repeat over a resource's lifetime, enforce a durable identifier or constraint where the outcome lives rather than relying solely on TTL receipts.
- Across multiple datacenters, verify read consistency for receipt lookups after failovers or partitions.

The `accepted_commands` example omits TTL because commands may be durable business records. If storing temporary dedup metadata only, isolate it in a dedicated table with explicit retention and cleanup planning.

## 10. Neo4j: Receipt and Graph Mutation in One Transaction

Neo4j provides graph transactions and uniqueness constraints for supported data models. When a use case creates an Order node and stores an operation receipt, perform both **inside one Neo4j transaction**.

### 10.1. Uniqueness-Constrained Scope Keys

```cypher
CREATE CONSTRAINT receipt_scope_unique IF NOT EXISTS
FOR (r:RequestReceipt)
REQUIRE r.scopeKey IS UNIQUE;

CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE o.id IS UNIQUE;
```

Compute `scopeKey` unambiguously from tenant, operation name, and key. Never place sensitive payload values into `scopeKey`. In multi-tenant graphs, ensure ID values and access checks prevent cross-tenant collisions.

A Cypher transaction creating receipt, order, and relationship:

```cypher
CREATE (r:RequestReceipt {
    scopeKey: $scopeKey,
    fingerprint: $fingerprint,
    state: 'COMPLETED',
    httpStatus: 201,
    responseBody: $responseBody,
    createdAt: datetime()
})
CREATE (o:Order {
    id: $orderId,
    tenantId: $tenantId,
    status: 'CREATED'
})
CREATE (r)-[:RESULTED_IN]->(o)
RETURN r.httpStatus AS status, r.responseBody AS body;
```

When two transactions race with the same `scopeKey`, the uniqueness constraint allows only one to commit. The losing transaction catches the constraint/transaction conflict **outside the transaction callback**, reads the existing receipt, and compares fingerprints. Never retry with a fresh key just to "get past the error."

### 10.2. Neo4j Java Driver: Safe Callback Retries

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import java.util.Map;

final class GraphOrderUnit {
    static String createOnce(
            Driver driver, String scopeKey, String fingerprint,
            String tenantId, String orderId, String responseBody) {

        try (Session session = driver.session()) {
            return session.executeWrite(tx -> tx.run(
                "CREATE (r:RequestReceipt {" +
                " scopeKey:$scopeKey, fingerprint:$fingerprint," +
                " state:'COMPLETED', httpStatus:201," +
                " responseBody:$body }) " +
                "CREATE (o:Order {" +
                " id:$orderId, tenantId:$tenantId, status:'CREATED' }) " +
                "CREATE (r)-[:RESULTED_IN]->(o) " +
                "RETURN r.responseBody AS body",
                Map.of(
                    "scopeKey", scopeKey,
                    "fingerprint", fingerprint,
                    "tenantId", tenantId,
                    "orderId", orderId,
                    "body", responseBody)
            ).single().get("body").asString());
        }
    }
}
```

This shows only the happy-path transaction write; duplicate handling, stale reads, authorization, and unknown commit handling belong in the caller. **Managed transaction callbacks can be retried by the driver** on transient errors. Therefore:

- Generate `orderId` and expected response payloads **outside the callback**.
- Never send emails, call payment providers, or publish messages directly inside the callback.
- Rely on uniqueness constraints and inspect receipts after uncertain failures.
- If subsequent steps create additional relationships, define idempotency for those steps; creating an Order in one transaction does not guard external systems.

Never assume every `MERGE` is duplicate-safe across all graph patterns. Pair proper constraints, relationship identity modeling, and concurrency testing. Neo4j transactions guard the Neo4j graph; they do not span Redis, Cassandra, or MongoDB.

## 11. When Receipts Cannot Co-Commit: Long Workflows and External Side Effects

A use case may need to:

1. Create an Order in MongoDB.
2. Call a payment provider.
3. Update Redis cache.
4. Append an event in Cassandra.
5. Update purchase relationships in Neo4j.

Annotating a method with Spring `@Transactional` for one transaction manager does **not** make those five steps atomic. Losing power after step 2 leaves MongoDB with an Order and the payment provider charged, while HTTP responses and projections remain unwritten.

### 11.1. Choosing the Operation Owner and Storing Workflow State

A common pattern: **the Order aggregate in MongoDB is the authoritative source**, storing receipts/idempotency and workflow state:

- A transaction persists the Order, receipt, and outbox event in the same datastore.
- A publisher relays outbox events to a queue/broker, potentially **multiple times**.
- Consumers update Redis/Cassandra/Neo4j and deduplicate by event ID or version.
- For payments, the workflow persists a stable payment attempt ID and uses the provider's idempotency support where available.
- The service returns pending or completed status per contract—never creating a new Order when the client retries.

```mermaid
flowchart LR
    A[Client + Idempotency-Key] --> B[Java order service]
    B --> C[(MongoDB: Order + Receipt + Outbox)]
    C --> D[Outbox publisher]
    D --> E[Event broker]
    E --> F[Redis cache consumer]
    E --> G[Cassandra audit consumer]
    E --> H[Neo4j graph consumer]
    B --> I[Payment workflow]
    I --> J[Provider with stable payment attempt ID]
```

**An outbox prevents losing event intent when local transactions commit**, yet does not make consumers execute once. Consumers still need per-target idempotency keys or last-applied revisions. An HTTP request receipt does not replace consumer event IDs, as they operate in different scopes.

### 11.2. Payment Provider Timeouts

Never write:

```java
// WRONG: the charge request may already have succeeded at the provider.
try {
    paymentProvider.charge(orderId, amount);
} catch (TimeoutException timeout) {
    paymentProvider.charge(orderId, amount); // May charge twice.
}
```

Instead, assign a stable payment attempt ID per payment intent and send it as the provider's idempotency key when supported. When the outcome is unknown, query status by attempt ID and reconcile internal state. If a provider lacks idempotency or reconciliation support, design a dedicated safety workflow rather than assuming a MongoDB key alone prevents double charges.

An API operation ID and a payment attempt ID need not be 1:1: one order can have multiple valid payment attempts after an earlier decline. Model the 1-to-N relationship explicitly and never reuse a key for a **different business intent**.

### 11.3. Worker Leases and Fencing

For long tasks, a receipt might track:

```json
{
  "operationId": "R42",
  "state": "IN_PROGRESS",
  "owner": "worker-3",
  "leaseExpiresAt": "2026-11-29T10:21:00Z",
  "leaseEpoch": 18
}
```

If a worker crashes, another can take over after the lease expires. Yet the old worker might simply have paused (e.g., GC) and resume later. If both emit external calls, leases alone **cannot stop duplicates**.

Apply one or more defenses:

- **Fencing:** increment `leaseEpoch` on each takeover and make target datastores/services reject lower-epoch operations.
- **Target-side operation ID deduplication:** even if both workers submit, the destination accepts at most one.
- **Conditional transaction** at the invariant owner so only one transition can win.
- **Pre-takeover reconciliation:** read committed state from the authoritative source before issuing new mutations.

A `leaseExpiresAt` field alone does not enforce fencing. Multi-host leases must also handle clock skew; prefer store-controlled timestamps and atomic conditions where possible, and never assume different backends share identical lease/CAS semantics.

### 11.4. When Is the Outcome Generated?

Workflows generally choose between two contracts:

| Contract | When Outcome Is Stored and Returned | Retry Behavior |
|---|---|---|
| **Synchronous result** | Mutation committed with final receipt | Replay stored response |
| **Accepted asynchronous operation** | Command durably accepted, workflow runs in background | Return `202` with operation ID/URL for tracking |

In asynchronous mode, **`202` only confirms acceptance**, not final payment or creation success. Status endpoints must separate `PENDING`, `SUCCEEDED`, `REJECTED`, `UNKNOWN`, and manual-intervention states. Reusing the same idempotency key must map back to **the same operation** throughout the committed retention window.

## 12. Receipt Retention, Storage Sizing, and Security

Receipt stores cannot always grow forever, yet deleting too early allows replays to re-run effects. Balance these trade-offs:

| Concern | Policy Decision Required |
|---|---|
| Client retry window | Receipts must outlive the window in which clients may resend an operation |
| Queue/outbox redelivery | Consumer dedup records live long enough or store durable versions |
| Business outcomes never repeatable over entity lifetime | Durable natural unique keys / operation records, not short TTL caches |
| Very high request volume | Per-tenant quotas, key validation, cleanup, indexing, minimal storage |
| Presence of PII or tokens | Minimize stored fields, encrypt if needed, enforce retention and access control |
| Backup/restore/failover | Receipts and mutations must recover consistently together |
| Response schema changes | Store response version or compatible reconstruction rules |
| Fingerprint algorithm upgrades | Version fingerprints rather than breaking comparisons with legacy receipts |

### 12.1. Store Full Responses or References Only?

Three options:

1. **Full response snapshot:** store status, body, and replay headers. Guarantees faithful replay of original answers at the cost of space, sensitive-data exposure, and serialization versioning.
2. **Resource reference:** store ID, result code/revision, and re-read the resource. Compact, though the entity may have changed, been deleted, or become unauthorized.
3. **Hybrid:** store minimal immutable response fields plus ID for authorized detail lookup.

If a secret token is displayed only once, **never store plaintext tokens in receipts for unlimited replay**. Document that plaintext cannot be retrieved a second time or use proper token issuance lifecycles. Likewise, never replay a user's data via an old idempotency key after their permissions were revoked.

### 12.2. Example of an Unsafe TTL

```text
Day 1: POST /charge, key=R42, card charged successfully.
Day 2: Receipt R42 hits TTL and is deleted.
Day 3: A retry job resends POST /charge, key=R42.
       Checking only receipts: key absent => charges a second time!
```

The fix is not necessarily "store full HTTP bodies forever." You can keep a **compact operation-ID ledger permanently** while expiring larger HTTP response bodies sooner, aligned with legal retention, deletion mandates, and backup-restore behavior.

### 12.3. Receipts Are Not Authorization Boundaries

A guessed or leaked idempotency key might be replayed from a different account. Therefore:

- Authenticate and authorize every request before accessing receipts.
- Scope by tenant/principal/operation and verify current resource permissions.
- Never let mismatch errors reveal another caller's payload, email, order ID, or tenant.
- Never log raw payloads, credentials, tokens, or PII solely for replay debugging.
- Restrict service-account read/write scopes, audit unusual replay spikes, and rate-limit per source.

In multi-version APIs, tie receipts explicitly to logical operations. A key used for `CREATE_ORDER` must not accidentally block `CANCEL_ORDER`—they are separate business intents even on the same orderId.

## 13. Handling Errors Under Idempotency Semantics

Proper retry policies look beyond exception class names:

| Outcome or Error | Classification | Action |
|---|---|---|
| Duplicate receipt, matching fingerprint | Replay | Return stored result; do not re-execute |
| Duplicate receipt, differing fingerprint | Conflict | Return key-reuse error; create no resource |
| CAS/unique constraint lost to another request | Business/data conflict | Read current state and re-evaluate; never change keys to "force success" |
| Transaction commit timeout | Unknown outcome | Look up receipt/operation ID; retry only with same intent and safety guards |
| Redis script timeout | Unknown outcome | Inspect receipt and resource state; factor in replication/durability |
| Cassandra LWT `[applied] = false` | First-attempt claim rejected | Inspect existing record and fingerprint |
| Neo4j uniqueness violation | Key already exists or business ID conflict | Classify exact constraint, check receipt and permissions |
| HTTP 400 validation before mutation | Invalid input | No terminal receipt needed if unaccepted |
| Payment provider returns pending | External unknown/pending | Track payment attempt ID; never send a fresh charge with a new ID |
| MongoDB/Neo4j transient transaction error | Retryable per driver/contract | Keep callback free of external side effects; bound retries |
| Permission denied / schema bug | Permanent/configuration | Never retry infinitely; alert operations properly |

Distinguish **mutation applied** from **durability confirmed**: engines vary in ACK and replication guarantees. Recovering from an older replica after failover can lose a receipt while an external side effect already ran. Align durability, backups/reconciliation, and receipt retention with business value.

### 13.1. Retry Budgets and Backoff

Solid designs typically enforce:

- Separate timeouts for connections, datastore commands, and overall request handling.
- Caps on retry attempts and total elapsed time (retry budget).
- Exponential backoff with jitter for transient failures to prevent retry storms.
- Zero retries on business conflicts like `KEY_REUSE_MISMATCH` or validation errors.
- Returning `Retry-After` / operation status for pending work instead of re-executing mutations.
- Separating operations into **safe to repeat**, **safe to query**, and **unknown**, rather than applying one policy to all writes.

When responses must finish in hundreds of milliseconds while workflows take seconds, returning `202` with an operation ID beats holding HTTP connections open and provoking client-side retries.

## 14. Testing Concurrency, Retries, and Crash Recovery

**Mocked repository unit tests do not prove real-database idempotency.** Full testing targets transaction boundaries, uniqueness guards, durability, retries, and crash points via integration tests against real MongoDB/Redis/Cassandra/Neo4j versions and concurrent load generators.

### 14.1. Minimum Test Matrix

| Scenario | What to Verify |
|---|---|
| Two concurrent requests with **same key / same payload** | At most one mutation commits; both receive the same result or pending followed by replay |
| Two requests with **same key / different payload** | Exactly one valid operation; the other is rejected as mismatch |
| Two requests with **different keys / same payload** | Both succeed as separate business operations unless a resource invariant forbids it |
| Process crash before transaction commit | No orphaned mutations or mismatched receipts inside the atomic boundary |
| Crash after commit, before HTTP response | Retry with same key produces no second effect and returns the prior result |
| Timeout with uncertain DB outcome | Reconciled by operation ID; never returns "unwritten" when unknown |
| 10 retries across multiple Java instances | Resource/side-effect counts match business intent counts |
| `IN_PROGRESS` receipt when worker dies | New worker takes over via lease/fencing without concurrent dual writes |
| Receipt TTL expires while resource remains | Policy prevents duplicate execution within promised SLA window |
| Duplicate outbox event delivered | Redis/Cassandra/Neo4j projections do not double-apply |
| Revision 11 event arrives before revision 10 | Snapshot projection is not overwritten backward by stale events |
| Replica/failover mid-write | Receipts and mutations uphold durability per selected ACK/topology contract |
| Fingerprint version or API version upgrade | Legacy request replays obey explicit compatibility rules |
| Principal loses permissions after initial request | Replay cannot leak data the caller is no longer authorized to view |
| Oversized keys, weird characters, or key floods | Inputs bounded; no DoS or delimiter-collision vulnerabilities |

### 14.2. Concurrent Java Test Scenario

Suppose 100 concurrent requests send **the same key** to create an order:

```text
Given:
  tenant=tenant-7, key=R42, payload={productId:p-42, quantity:1}
  No receipt or Order exists for R42.

When:
  100 requests arrive concurrently across multiple Java instances.

Then:
  Order count for R42 = 1.
  Receipt count for that scope = 1.
  No successful response points to a different Order.
  Every completed request with matching fingerprint returns the same result,
  or a contract-compliant pending status for retry/lookup.
```

Separately test **100 distinct keys** trying to buy a product with only 7 units in stock: idempotency keys do not replace inventory checks. Exactly **7 valid order intents** should succeed, with the rest rejected for insufficient stock. Combine **idempotency** with **conditional stock updates/CAS** and sound transaction boundaries.

Benchmark performance as well: unique indexes, LWTs, and locks create contention on hot keys. Measure p95/p99 latency, conflict rates, replay counts, receipt storage growth, and cleanup impact.

### 14.3. Controlled Fault Injection at Each Boundary

In a test environment, inject stops at:

```text
P1  Before accepting the key
P2  After claiming IN_PROGRESS (if used)
P3  After business mutation commits
P4  After final receipt commits
P5  Before returning the HTTP response
P6  After publishing event, before broker ACK
P7  After consumer applies event, before message ACK
```

When mutation and receipt share **one transaction**, P3/P4 collapse into a logical boundary with no split commit window when transactions are properly configured. In cross-store workflows, they are real failure windows requiring recovery designs.

You do not need to break production infrastructure to run these tests. Use fault injection, network proxies, container restarts, and test fixtures while observing real driver exceptions. After every run, verify **business invariants**, not simply whether HTTP requests returned a response.

## 15. Implementation and Operations Checklist

Before releasing an idempotent API, verify:

1. **Key scoping:** are keys bound to tenant, principal/operation, and schema/API version without delimiter collisions?
2. **Fingerprints:** do they cover all intent-changing inputs with canonicalization and missing/null rules?
3. **Atomicity:** where do business mutations and receipts persist—same transaction or reconcilable workflow?
4. **Concurrency:** have unique constraints, CAS, scripts, LWTs, and transactions been load-tested concurrently?
5. **Indeterminate state:** are post-commit timeouts, callback retries, and failovers reconciled via operation ID?
6. **Replay responses:** what status/body/headers are stored, and do replays return original snapshots or live state?
7. **Terminal vs. transient:** which failures are persisted, which allow same-key retries, and which need new keys?
8. **Retention:** do receipts outlive retry SLAs, message replays, and business lifetimes?
9. **Security:** do replays re-authenticate/re-authorize, cap key sizes, and scrub sensitive fields from receipts/logs?
10. **Side effects:** do outboxes, payment providers, and consumers maintain scoped deduplication?
11. **Durability:** do backups, replication, and ACK policies ensure receipts and mutations recover together?
12. **Observability:** are conflicts, duplicates, pending ages, unknown outcomes, cleanups, and recoveries measured?

Recommended metrics:

| Metric | Purpose |
|---|---|
| `idempotency_first_applied_total` | Valid operations applied for the first time |
| `idempotency_replay_total` | Duplicate requests recognized and replayed |
| `idempotency_mismatch_total` | Keys reused with differing payloads |
| `idempotency_pending_age_seconds` | Detects hung workflows or leases |
| `idempotency_unknown_outcome_total` | Tracks indeterminate commit frequency |
| `idempotency_receipt_count` | Monitors ledger growth and cleanup |
| `idempotency_reconciliation_failed_total` | Flags failures reconciling against authoritative sources |

Never attach raw idempotency keys, request bodies, payment details, or PII as metric labels: they explode cardinality and leak data. Use logical operation names and allowlisted error classes. For investigative correlation in logs, use access-controlled correlation IDs or protected identifiers per internal policy.

## 16. Practical Exercises

### Exercise 1 — MongoDB: Creating an Order Across Retries

An API accepts `POST /orders` with a 7-day client retry window. MongoDB stores `orders` and `idempotency_receipts`.

1. Propose a unique index for receipts scoped by tenant, operation, and key.
2. Write pseudocode for a transaction creating the Order + receipt with HTTP 201 and `orderId` in the body.
3. Two instances receive key R42 concurrently with the same fingerprint. Which creates the Order, and how does the other handle the duplicate?
4. If the client loses the response after commit, how is the exact created `orderId` returned?
5. If receipts expire after 24 hours despite a 7-day retry SLA, what can go wrong? Propose a fix.
6. If creating an Order also calls a payment provider, why must that call stay outside a retryable MongoDB transaction callback?

### Exercise 2 — Redis: Decrementing Quota Once

Redis holds `quota:{tenant-7:quota} = 1`. Two requests with key R42 and one request with key R43 arrive concurrently.

1. Using the Lua script in Section 8, predict remaining quota and return values across valid execution orderings.
2. Why is the script superior to three separate `SET NX → DECR → SET COMPLETED` commands?
3. If the server crashes and loses the receipt key while the decremented quota survives, what happens when R42 retries?
4. Explain why AOF, replication, and TTL belong in receipt durability design.
5. If MongoDB actually owns the quota, why isn't a Redis Lua script sufficient proof that the business step succeeded?

### Exercise 3 — Cassandra: Conditional Receipts

Cassandra stores `accepted_commands` partitioned by `(tenant_id, operation_id)`.

1. Write the CQL `INSERT ... IF NOT EXISTS` and explain `[applied]`.
2. When `[applied] = false`, why must you still read the stored fingerprint and result?
3. If a worker updates inventory in another partition immediately after the LWT, trace the crash window that creates inconsistency.
4. Propose a workflow or data model avoiding double effects on worker redelivery.
5. Why don't `LOCAL_QUORUM` or batches create an ACID transaction across arbitrary partitions?

### Exercise 4 — Neo4j and External Side Effects

A system creates an `Order` node, a `(Customer)-[:PLACED]->(Order)` relationship, and sends a confirmation email.

1. Define uniqueness constraints for order ID and receipt `scopeKey`.
2. Write Cypher within one graph transaction to create the Order and receipt.
3. If two transactions share `scopeKey`, how is the final response resolved?
4. Why shouldn't an `executeWrite` callback send the email directly?
5. Propose an outbox/event with a dedicated event ID so the email consumer never sends twice on message redelivery.

### Exercise 5 — Complete API Design

Design `POST /payments`, which may take 30 seconds while the client HTTP timeout is 5 seconds.

1. Define idempotency key header and fingerprint semantics.
2. Design the `202 Accepted` response, operation status endpoint, and same-key retry behavior.
3. Define a state machine handling worker crashes and expired leases.
4. Explain how to detect that the payment provider charged the card even though the client/service lost the response.
5. Distinguish a retried payment request from a new payment attempt for the same order.
6. Specify retention for receipts, operation IDs, and payment records per business requirements.

### Self-Check Questions

1. How does an idempotent operation differ from an "atomic write statement"?
2. Why can `$inc` or `INCR` execute twice even though each execution is atomic?
3. How should same key with differing payload be handled?
4. Why store the final result—or at least a lookup reference—rather than just `true`?
5. What bug occurs if a crash happens after business commit and before receipt commit?
6. Which distinct parts of the problem do MongoDB unique indexes and transactions solve?
7. Why doesn't a TTL-based Redis `SET NX` protect against an old worker resuming after lease expiry?
8. What does Cassandra LWT prevent, and which writes does it leave uncovered?
9. How do Neo4j transaction callback retries impact email/payment side effects?
10. When an HTTP response contains a secret token, what must you consider before storing it in a receipt?
11. Why can expiring receipts on TTL allow an old request to re-execute?
12. When an operation touches MongoDB, Redis, Cassandra, Neo4j, and a payment provider, at which boundaries is idempotency required?
13. Why does recognizing duplicate messages not guarantee a consistent snapshot across all data?
14. After a timeout, why must `UNKNOWN` not become `FAILED` without reconciliation?

**Key takeaway:** An idempotency key identifies **one business intent**, not just one HTTP call. Safe retries require scoping keys by caller/operation, verifying payload fingerprints, preventing races via appropriate unique constraints/CAS/scripts/transactions, and persisting **outcomes or lookup states**. MongoDB can co-commit receipts and mutations inside a transaction; Redis can bundle mutation and receipt in a single script when it is the source of truth; Cassandra requires honoring LWT/cross-partition limits; Neo4j offers graph transactions and uniqueness constraints. When side effects span **multiple stores or external services**, rely on workflows, operation IDs, idempotent consumers, and reconciliation. **Never treat timeouts as definitive failures, and never treat expired receipts as proof an old operation never ran.**
