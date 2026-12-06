# Keeping Behavior Correct When Operations Are Invoked Repeatedly

## 1. The Problem: The Same Business Intent Can Execute Multiple Times

A Java request calling MongoDB to reserve stock may **write successfully**, yet the database response or the HTTP response to the client is lost. Not knowing the outcome, the client resends the request. Event queues also frequently redeliver messages after a consumer crashes. Additionally, drivers, reverse proxies, or applications may perform automatic retries.

If the operation is "set order status to `CANCELLED`", calling it again may produce no extra change. But for "deduct 3 units from inventory", "increment view count once", "create a payment transaction", or "send a notification", re-execution can cause a second side effect.

In the **Read-Write Operations** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java interacts with NoSQL across four models—document, key-value, wide-column, and graph—represented by MongoDB, Redis, Cassandra, and Neo4j. When choosing drivers and designing reads/writes, indexes, consistency, transactions, scaling, and error handling, the question to answer is:

> **How do you ensure that the same business request—even when repeated by retries, timeouts, or message redelivery—still produces outcomes and side effects strictly matching the contract?**

After this lesson, you should be able to:

- Distinguish **retry-safe operations**, **business-intent idempotency**, **duplicate delivery**, and "exactly once" claims.
- Recognize when a call times out with an **indeterminate commit state**.
- Design idempotency keys, key scoping, payload fingerprints, stored outcomes, and key retention lifetimes.
- Use conditional writes, unique constraints, transactions, Redis scripts, Cassandra LWT, and Neo4j transactions within their proper boundaries.
- Structure consumers, outboxes, retry/backoff, mid-step failure testing, and duplicate-invocation monitoring.

## 2. What Is Idempotency? Distinguish Effects from Responses

**Idempotent** means applying the same operation multiple times causes no further change to observable state after the first valid application. For a state transition `f`, this is often written:

\[
f(f(S)) = f(S)
\]

This models **state effects**. In a real API, you also must define **response behavior**: should a repeated call return the original response, return "already exists", or return a conflict? An idempotent state effect does not automatically mean identical HTTP responses every time.

| Operation | Does repeating preserve the effect? | Conditions / Notes |
|---|---|---|
| `SET status = "ACTIVE"` | Usually **yes** | If setting only the same value; triggers, audits, timestamps, or post-write events can still repeat |
| `DELETE key` | Usually **yes** for data state | Deleting twice leaves nothing to delete; HTTP may return `204` then `404` per contract |
| `GET document` | Usually **yes** if side-effect-free | Results between calls can differ due to concurrent writes; cursors/view counters are not inherently idempotent |
| `INCR count`, `$inc` | **No** | Increments once per invocation |
| `SET balance = balance - amount` | **No** if subtraction repeats | Must identify the same transaction intent and apply once |
| `INSERT` with fresh random ID each time | **No** | Each retry can create a new record |
| `UPSERT by business ID` | **Depends** | Setting identical data can be idempotent; upserting counters or fresh timestamps is not |
| `MERGE` a relationship in Neo4j | **Depends** | Can maintain one logical relationship if schema is right; `ON MATCH SET count = count + 1` still repeats effects |
| `INSERT ... IF NOT EXISTS` in Cassandra | **Yes within that primary key** | Does not block the same event under another primary key; does not cover other operations |

**Do not confuse three concepts:**

1. **Idempotent operation:** re-executing the transformation leaves target state unchanged.
2. **Idempotent request:** the same *business intent* carries a stable identifier; retries receive a compatible outcome without re-applying effects.
3. **Exactly-once processing:** usually a guarantee within a bounded processing scope, not "across networks and multiple systems every side effect occurs strictly once". Queues and consumers typically combine **at-least-once delivery + idempotent processing** to achieve the intended business outcome.

Example: clicking "Buy 1 item" twice **may be two valid distinct transactions**. Never deduplicate automatically merely because user, SKU, and quantity match. Conversely, the same payment request resent after a lost response must be recognized as the same intent.

## 3. Why Do Retries Break Things Even When the First Request "Failed"?

### 3.1. The Indeterminate Commit Window

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Java API
    participant DB as Authoritative Store
    U->>S: POST /reservations (key=K)
    S->>DB: Reserve 3 items
    DB->>DB: COMMIT succeeds
    DB--xS: Response lost / timeout
    S--xU: Client gets no result
    Note over U,S: Client cannot infer request rolled back
    U->>S: Retry POST /reservations (key=K)
    S->>DB: Look up status of K
    DB-->>S: Already succeeded, reservation R-17
    S-->>U: Return R-17 outcome
~~~

When a driver call times out, **you cannot conclude** the database rolled back. The request may never have arrived, may still be running, may have committed, or its response may have been lost. For non-idempotent operations, blind retries can increment or deduct a second time.

In multi-store architectures, there are also windows like "MongoDB wrote, Redis cache not yet invalidated" or "MongoDB committed, Cassandra/Neo4j consumers have not received the event yet". **Idempotency must anchor at the authoritative commit point and scope**, not an in-memory Java boolean flag.

### 3.2. Sources of Duplicate Requests

| Duplicate source | Example | How to reason about it |
|---|---|---|
| User resubmission | Clicking button again after spinner | UI can disable the button, yet the server must still prevent duplicates |
| HTTP client/gateway retry | `POST` timed out or hit `503` | Never retry without knowing the request's idempotency semantics |
| Driver retry | Driver auto-retries on network/transient error | Understand driver-supported scope, idempotency, and deadlines |
| Message broker | Consumer processed message then crashed before ACK | Message can be redelivered; deduplicate in consumer |
| Scheduler | Job restarts after crash or overlaps | Assign suitable job-execution/work-unit identifiers |
| Transaction callback retry | Driver re-invokes transaction function | Keep non-idempotent external side effects out of callbacks |

For example, if a client initiates an order with `requestId=K1`, retries must **keep K1 unchanged**. Generating a new UUID per attempt makes the server see brand-new intents and defeats idempotency keys.

## 4. Designing the Idempotency Contract Before Writing the Repository

Illustrative API:

~~~http
POST /reservations
Idempotency-Key: 18fc8194-6ae1-4b47-a109-c0eced83ab09
Content-Type: application/json

{
  "sku": "SKU-A123",
  "quantity": 3
}
~~~

Assume tenant is authenticated from server-side tokens or sessions. On request arrival, construct a business execution identifier:

~~~text
scope          = (tenantId, operationName, idempotencyKey)
fingerprint    = hash(canonicalMeaningfulPayload)
state          = PROCESSING | SUCCEEDED | REJECTED
result         = reservationId, response status, and return payload
createdAt      = start timestamp
expiresAt      = contract-allowed expiration timestamp
~~~

**Key scoping** must be narrow enough that different users do not collide, yet wide enough that all retries of the same request hit the existing record. Never let clients supply `tenantId` freely if tenant is an authenticated privilege. Before using a key as a Redis key or database ID, enforce length and character restrictions.

### 4.1. Why Do We Need a Payload Fingerprint?

Two requests sharing `Idempotency-Key` with different contents cannot be treated as a retry:

~~~text
K1 + { sku: "SKU-A123", quantity: 3 } -> reservation for 3 items
K1 + { sku: "SKU-A123", quantity: 5 } -> must return conflict error
K2 + { sku: "SKU-A123", quantity: 3 } -> new intent, can create a second reservation
~~~

The hash must cover **canonicalized meaningful data**, including every field altering effects: SKU, quantity, currency, amount, source/target accounts, and schema/operation version where relevant. Avoid hashing raw JSON bytes naively since field order or whitespace can differ despite identical meaning; equally, never omit crucial fields so distinct business actions look identical.

The hash is a convenience identifier, not an authorization check. Avoid logging raw payloads with sensitive data or stuffing sensitive values into idempotency keys. For highly sensitive payloads, define hashing, encryption, and retention carefully.

### 4.2. Processing States and Responses for Duplicate Requests

| Key state | Incoming request | Proper behavior |
|---|---|---|
| Absent | Key + valid payload | Attempt to claim execution rights and run business logic |
| `PROCESSING`, matching fingerprint | Prior request still running | Wait briefly, return `409/202`, or a "processing" response per contract; **never execute concurrently a second time** |
| `SUCCEEDED`, matching fingerprint | Request already succeeded | Return stored outcome or created resource without applying new effects |
| Finalized `REJECTED`, matching fingerprint | Deterministic business error | If contract persists rejection outcomes, replay that rejection |
| Key exists, different fingerprint | Key reused for different intent | Return conflict; do not execute |
| Key past retention | No recognition record left | Treat as new only if contract allows; money, orders, or critical jobs may require longer history |

Not every system needs a persisted `PROCESSING` state. Some designs insert the idempotency record and business mutation **in the same committing transaction**, so the key is invisible externally until commit. Contending requests coordinate via unique constraints and read the committed result afterward. For multi-system workflows, a processing state may need leases, heartbeats, recovery, and fencing tokens, ensuring **a `PROCESSING` flag never becomes a permanent lock** if a worker dies.

### 4.3. Choosing Retention Lifetime

An idempotency key's TTL/retention must span the entire window during which the system can genuinely **retry or redeliver**:

- HTTP clients may retry for minutes, whereas message brokers or batch recovery may replay days later.
- Financial flows may require identifier/ledger histories retained far longer than caches.
- Expiring TTL too soon causes the same request ID to execute as brand new.
- Keeping every key forever without cleanup causes unbounded growth; design retention and partitioning accordingly.

**No single "24-hour TTL" fits every domain.** Set retention from business risk, retry windows, message retention, recovery SLAs, and storage regulations.

## 5. Distinguishing Retry-Safe Operations, Conditional Writes, and Deduplication

A simple way to make operations idempotent is converting **increments/decrements** into **target-state assignments**, when semantics allow:

~~~text
Non-idempotent:
    incrementLikes(postId)
    decreaseStock(sku, 3)
    appendNotification(userId, payload)

Potentially idempotent:
    setOrderStatus(orderId, "CANCELLED")  // if no repeated side effects occur
    replaceDocumentById(documentId, samePayload)
    deleteCacheKey(cacheKey)
~~~

Even `setOrderStatus(..., "CANCELLED")` is unsafe if **every call** increments `cancelCount`, sends an email, or updates `cancelledAt = now()`. Idempotency must encompass **every observable side effect in the contract**, not just the document's main field.

**Compare-and-set / optimistic concurrency** guards mutations against current state, yet does not automatically equal request deduplication:

~~~text
UPDATE order WHERE status=PENDING AND version=7
  SET status=PAID, version=8
~~~

The second attempt does not match and avoids re-mutating, yet a client that lost the first response gets "conflict" even though its first call succeeded. To return the created outcome on retry, you need **request ID + stored outcome** or a deterministic way to derive the outcome from business state.

## 6. MongoDB: Idempotency Records and Effects in One Transaction

### 6.1. Data Model

Suppose MongoDB is the source of truth for inventory and reservations:

~~~javascript
// inventory
{ _id: "TENANT-A:SKU-A123", available: 8 }

// reservations
{
  _id: "RES-...-stable",
  tenantId: "TENANT-A",
  sku: "SKU-A123",
  quantity: 3,
  status: "RESERVED"
}

// idempotency_records
{
  tenantId: "TENANT-A",
  operation: "reserve-stock:v1",
  requestId: "18fc8194-6ae1-4b47-a109-c0eced83ab09",
  fingerprint: "sha256:...",
  responseStatus: 201,
  reservationId: "RES-...-stable",
  state: "SUCCEEDED"
}
~~~

Indexes required before handling traffic:

~~~javascript
db.idempotency_records.createIndex(
  { tenantId: 1, operation: 1, requestId: 1 },
  { unique: true }
);

db.reservations.createIndex(
  { tenantId: 1, requestId: 1 },
  { unique: true }
);
~~~

When the idempotency record and stock reservation span **two documents**, both must sit inside **the same MongoDB transaction** when atomicity is required. Writing the ledger in MongoDB and deducting stock in Redis as two separate commands **gives no shared guarantee**.

### 6.2. Conceptual Safe Processing Flow

~~~text
Receive reserve(tenantId, requestId, sku, quantity):
  1. Validate tenant/permissions, requestId, SKU, quantity.
  2. Compute fingerprint from canonicalized command.
  3. Look up record by (tenantId, "reserve-stock:v1", requestId).
     - If found with matching fingerprint, return committed result.
     - If found with different fingerprint, return conflict.
  4. Start MongoDB transaction:
     a. INSERT idempotency record with unique key (races arbitrated by DB).
     b. UPDATE inventory WHERE available >= quantity
          SET available = available - quantity.
     c. If unmatched: rollback (or explicitly record REJECTED outcome).
     d. INSERT reservation and store responseStatus/reservationId in ledger.
     e. COMMIT.
  5. After commit, return result.

On timeout or duplicate unique key:
  - Query ledger at authoritative source and compare fingerprint.
  - If prior transaction outcome is still unclear, wait/retry within bounds and deadline.
  - Never generate a new requestId or reservationId for the same intent.
~~~

**Pre-reading the ledger** is a fast-path optimization; **unique indexes + transactions are the race-prevention barrier**. Two requests can both read "not found" at step 3, yet only one transaction can validly commit that key. On duplicate-key errors, transaction conflicts, or unknown commits, look up the ledger with proper retry policies rather than turning every error into "reservation failed".

### 6.3. Java Illustration of Transaction Boundaries

The snippet below shows the **execute-once** core; the outer caller handles pre-reads, duplicate-key/unknown-commit recovery, and ledger replay per the contract above. Assumes databases/collections exist, unique indexes are created, and MongoDB supports multi-document transactions.

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.util.UUID;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Updates.inc;

public final class StockReservationWriter {
    private final MongoClient client;
    private final MongoCollection<Document> inventory;
    private final MongoCollection<Document> reservations;
    private final MongoCollection<Document> idempotencyRecords;

    public StockReservationWriter(MongoClient client) {
        this.client = client;
        var db = client.getDatabase("commerce");
        this.inventory = db.getCollection("inventory");
        this.reservations = db.getCollection("reservations");
        this.idempotencyRecords = db.getCollection("idempotency_records");
    }

    public String createOnce(
            String tenantId,
            String requestId,
            String sku,
            int quantity,
            String fingerprint
    ) {
        // Inputs already validated in service; collections have unique indexes.
        // Keep ID stable if callback is re-invoked.
        String reservationId = UUID.randomUUID().toString();
        try (ClientSession session = client.startSession()) {
            return session.withTransaction(() -> {
                idempotencyRecords.insertOne(session, new Document()
                        .append("tenantId", tenantId)
                        .append("operation", "reserve-stock:v1")
                        .append("requestId", requestId)
                        .append("fingerprint", fingerprint)
                        .append("state", "PROCESSING"));

                var result = inventory.updateOne(
                        session,
                        and(eq("_id", tenantId + ":" + sku),
                            gte("available", quantity)),
                        inc("available", -quantity)
                );
                if (result.getModifiedCount() != 1) {
                    throw new InsufficientStockException();
                }

                reservations.insertOne(session, new Document()
                        .append("_id", reservationId)
                        .append("tenantId", tenantId)
                        .append("requestId", requestId)
                        .append("sku", sku)
                        .append("quantity", quantity)
                        .append("status", "RESERVED"));

                idempotencyRecords.updateOne(
                        session,
                        and(eq("tenantId", tenantId),
                            eq("operation", "reserve-stock:v1"),
                            eq("requestId", requestId)),
                        new Document("$set", new Document()
                                .append("state", "SUCCEEDED")
                                .append("reservationId", reservationId)
                                .append("responseStatus", 201))
                );
                return reservationId;
            });
        }
    }

    static final class InsufficientStockException extends RuntimeException {}
}
~~~

Important caveats on this example:

- `PROCESSING` is inserted **inside the transaction**, and only the final `SUCCEEDED` record becomes visible if the transaction commits. It is not an externally visible `PROCESSING` lease while running.
- On insufficient stock, the exception rolls back the transaction: neither reservation nor ledger is written. This choice **does not persist rejection outcomes**; if retries must replay the exact original rejection, a separate design is needed to persist that result.
- `withTransaction` can retry the callback under transient conditions. Never send emails, call payment gateways, or execute non-database side effects inside the callback.
- `UUID` is generated **before** the callback so callback retries keep the ID stable. Across full HTTP retries, callers still rely on the committed outcome ledger.
- `createOnce` alone **is not a complete idempotent API**; the service layer must handle unique conflicts, outcome lookups, and unknown commits for the same `requestId`. Never treat every exception as proof of non-commit.
- Transactions enforce atomicity within MongoDB only; they do not commit Redis, Cassandra, or Neo4j updates simultaneously.

If each retry creates a new ledger entry because `requestId` changes, every database transaction looks valid while the business action executes repeatedly.

## 7. Redis: Atomic Scripts and Limits of `SET NX`

### 7.1. A Standalone Duplicate Flag Is Not Enough

A common pattern:

~~~text
SET idem:K PROCESSING NX EX 3600
if success:
    UPDATE MongoDB inventory
    SET idem:K DONE
~~~

Failure windows exist between commands: if `SET NX` succeeds and the worker crashes before updating MongoDB, retries see `PROCESSING` until TTL expires; if MongoDB commits and writing `DONE` fails, retries after TTL can re-apply the effect. Redis and MongoDB **do not share a transaction**, so a Redis flag alone cannot safely protect MongoDB-owned state.

Redis `SET key value NX EX ...` works well as a **temporary contention-blocking layer**, provided it pairs with an authoritative ledger/unique constraint, lease-expiration handling, and source verification before retrying. Never treat "Redis key absent" as proof an important transaction never ran.

### 7.2. An Effect Entirely Inside Redis Can Be Atomic via Script

When Redis itself is the authoritative store for a counter whose loss/failover profile is acceptable, **duplicate check + deduction + outcome storage** can run inside one Lua script:

~~~lua
-- KEYS[1] = inventory:{SKU-A123}:available
-- KEYS[2] = inventory:{SKU-A123}:idem:<requestId>
-- ARGV[1] = payload fingerprint
-- ARGV[2] = validated quantity
-- ARGV[3] = outcome retention (seconds)
local fingerprint = ARGV[1]
local quantity = tonumber(ARGV[2])
local ttl = tonumber(ARGV[3])

if not quantity or quantity < 1 or quantity % 1 ~= 0
    or not ttl or ttl < 1 or ttl % 1 ~= 0 then
    return redis.error_reply("invalid arguments")
end

local existingFp = redis.call("HGET", KEYS[2], "fingerprint")
if existingFp then
    if existingFp ~= fingerprint then
        return {-2, -1}  -- same requestId, different payload
    end
    return {1, tonumber(redis.call("HGET", KEYS[2], "remaining"))}
end

local available = tonumber(redis.call("GET", KEYS[1]) or "0")
if not available or available < quantity then
    return {0, available or -1}  -- not deducted; rejection not persisted
end

local remaining = redis.call("DECRBY", KEYS[1], quantity)
redis.call("HSET", KEYS[2],
    "fingerprint", fingerprint,
    "remaining", remaining)
redis.call("EXPIRE", KEYS[2], ttl)
return {1, remaining}
~~~

**Script outcome contract:** `{1, remaining}` = success or replay of same request; `{0, available}` = insufficient quantity at check time, result unpersisted; `{-2, -1}` = key reused with differing payload. If "insufficient stock" must also be permanently replayed, write the rejection state into the ledger inside the same script.

Key limitations:

- Redis scripts execute atomically against interleaved commands **on the same server**; they are not distributed transactions across databases.
- In Redis Cluster, both keys must map to the **same hash slot**. Hash tag `{SKU-A123}` across both key names routes them to the same slot, though heavy traffic on a hot SKU still concentrates on that slot.
- If Redis fails over or persistence config does not meet durability needs, both effects and duplicate history may be lost unlike a durable transactional ledger. Verify RPO, replication, and real semantics.
- Result TTL must exceed the retry/redelivery window; after TTL expiration, old keys appear new again.
- Avoid CPU-heavy long scripts that stall other commands. Measure latency and keep scripts concise.

With Jedis or Lettuce, pass `KEYS` and `ARGV` via parameterized script APIs and bound input sizes/counts in the service. Never interpolate user input directly into Lua code.

## 8. Cassandra: Idempotence Within Primary Key Scope and LWT

Cassandra uses wide-column storage, upserts, and timestamp-based last-write-wins. You must separate **"same data key"** from **"same business intent"**.

### 8.1. Event Table with Stable Event ID

Example device event recorded by `eventId`:

~~~sql
CREATE TABLE device_events_by_id (
    tenant_id uuid,
    event_id uuid,
    device_id uuid,
    observed_at timestamp,
    payload text,
    PRIMARY KEY ((tenant_id, event_id))
);
~~~

If the producer consistently reuses the **exact `(tenantId, eventId)`** for the same event, upserting identical data converges the row to the same state. However, if the consumer generates a new `eventId` on each retry or stamps a column like `processedAt=now()`, state changes across calls. Unconditional upserts can also overwrite newer values with delayed payloads depending on write timestamps.

### 8.2. Conditional Writes with `IF NOT EXISTS`

~~~sql
INSERT INTO device_events_by_id (
    tenant_id, event_id, device_id, observed_at, payload
) VALUES (?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

This is a **lightweight transaction (LWT)**: Cassandra checks/inserts conditionally and returns `[applied]`. If `[applied] = false`, the client must read and compare existing contents: matching ID with a different payload is a conflict, never silently treated as the same event.

Limitations:

- `IF NOT EXISTS` deduplicates only within the **row's primary-key scope**. If the same event ID arrives under another `tenantId` or another day-bucket partition, it targets a different row.
- LWT carries significantly higher coordination cost than normal writes; use only where invariants and workload justify it.
- LWT on one row **does not form a shared transaction** between inserting an event row and incrementing a counter or writing a projection in another partition.
- If the command returns timeout/unknown, do not infer `[applied]=false`. Query by key and verify payload before applying another effect.

### 8.3. Preventing Old Writes from Overwriting New Writes

For projections requiring versions, use an appropriate compare-and-set, such as:

~~~sql
UPDATE device_state
SET status = ?, version = ?
WHERE tenant_id = ? AND device_id = ?
IF version = ?;
~~~

The service must enforce valid next versions and handle unapplied outcomes. `device_state` must be keyed around the query and condition. In Cassandra, **upserting the same primary key does not automatically stop stale events from overwriting**. Understand write timestamps, versioning, out-of-order handling, and consistency settings.

When consumers build multiple projections from events, never assume "Cassandra has LWT so all side effects are exactly-once". Separate concerns: stable source event IDs, idempotent per-projection updates, checkpoints/retries, and error reconciliation.

## 9. Neo4j: `MERGE`, Uniqueness, and Transaction Callbacks

In a graph, an action like "follow user U-2" creates a relationship. We want retries neither to duplicate the edge nor to increment a counter twice.

### 9.1. `MERGE` Helps but Is Not the Full Contract

~~~cypher
MATCH (from:User {tenantId: $tenantId, userId: $fromId})
MATCH (to:User {tenantId: $tenantId, userId: $toId})
WHERE from.userId <> to.userId
MERGE (from)-[:FOLLOWS]->(to)
~~~

This query expresses "reuse matching relationship if present; create if absent". However:

- Endpoint nodes must have explicit identifiers and constraints; never take tenant from untrusted request bodies.
- Under concurrent requests, **standalone `MERGE` is not an absolute guarantee against duplicate relationships** without matching constraints/concurrency strategies.
- Appending `SET from.followCount = from.followCount + 1` after `MERGE` increments on **every call**, even when the edge already existed.
- Logical relationships and derived counters need separate update rules, or recomputation from the graph where feasible.

When a business intent needs its own ID, create a request/operation node guarded by a unique constraint:

~~~cypher
CREATE CONSTRAINT follow_request_unique IF NOT EXISTS
FOR (r:FollowRequest)
REQUIRE (r.tenantId, r.requestId) IS UNIQUE;
~~~

Inside one Neo4j transaction, check the request record and fingerprint; if new, create the record and corresponding effect; if duplicate, return the stored result; if payload differs, report conflict. Unique constraints prevent races across transactions, though error classification and post-timeout outcome lookups are still required.

### 9.2. Transaction Callbacks Can Be Retried

The Neo4j Java Driver provides managed transactions via `session.executeWrite(tx -> ...)`. The driver may **re-run the callback** on retryable transient errors. Therefore:

~~~java
// Concept: callback contains only retry-safe Neo4j operations.
try (var session = driver.session()) {
    String followId = session.executeWrite(tx -> {
        // Parameterized Cypher checking requestId/constraints.
        // Return committed or stable ID.
        return createOrReadFollowWithinTransaction(tx, command);
    });
    // Email/HTTP stays outside callback with separate dedup/outbox.
    return followId;
}
~~~

This is **conceptual code**; `createOrReadFollowWithinTransaction` must be implemented by the application. Never send emails, invoke payments, publish external messages, or generate unguarded new random IDs inside the callback: when the callback reruns, external side effects can fire multiple times even if the prior attempt rolled back.

In large Neo4j graphs, if creating a relationship mutates multiple nodes/counters, the transaction must protect those invariants; never treat "a per-request session" as proof of business-level idempotency.

## 10. Java Service: Centralizing Request ID, Payload, and Outcome Tracking

A clean architecture separates three responsibilities:

1. **Boundary:** validate key and payload; obtain tenant/subject from authentication context.
2. **Service:** compute operation scope + fingerprint; read/write ledger, classify duplicates/conflicts, handle retries and unknown commits.
3. **Repository:** execute atomic/transactional operations within the authoritative database, mapping driver errors to business states.

Java 17 immutable command record:

~~~java
import java.util.Objects;
import java.util.UUID;

public record ReserveCommand(
        String tenantId,
        UUID requestId,
        String sku,
        int quantity
) {
    public ReserveCommand {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(sku);
        if (tenantId.isBlank() || sku.isBlank()
                || quantity < 1 || quantity > 20) {
            throw new IllegalArgumentException("invalid reservation");
        }
    }
}
~~~

Typical request pipeline:

~~~text
POST /reservations, Idempotency-Key=K
          |
          v
validate input, authorization, scope K
          |
          v
canonicalize command -> fingerprint F
          |
          v
find committed idempotency record
          |
     +----+-----------------------+
     |                            |
record K exists                  K not found
     |                            |
     +-- F differs -> CONFLICT     +-- attempt atomic transaction
     |                                     |
     +-- F same -> return stored           +-- commit -> store outcome
                   outcome                 +-- duplicate/race -> reread K
                                           +-- unknown commit -> reconcile K
~~~

**Avoid methods that "retry infinitely until the database accepts".** Services need an overall deadline, bounded attempts, jittered backoff, and a clear path for in-flight/unknown results. If status cannot be confirmed in time, the API can return an indeterminate/processing state with an ID for the client to poll later, rather than claiming failure and encouraging a new `requestId`.

### 10.1. Request ID vs. Entity ID

`requestId` identifies **execution intent**; `reservationId` identifies the **created resource**. One request might create one entity, multiple entities, or zero entities. They can be derived from one another if the identity contract allows, yet should not be silently conflated.

When generating random entity IDs:

- Generate the ID once prior to any retryable callback in the same transaction.
- Save the entity ID in the committed ledger so HTTP retries return the **same result**.
- Place unique constraints on business keys and request scope; never rely solely on low UUID collision probability to handle duplicates.

### 10.2. Store Full Response or Only Entity ID?

Two common approaches:

| Storage choice | Benefit | Trade-off |
|---|---|---|
| Store confirmed status + response body | Retries return identical first response, predictable for clients | Higher storage; must manage sensitive data, schema evolution, retention |
| Store outcome + entity ID and rebuild response on read | Less storage, reflects current entity data | Response may vary if entity later changes; contract must specify "creation snapshot" vs. "current state" |

If the API promises **replaying exact status/body**, persist enough data to fulfill that promise. If it promises only "the same reservation ID", document that retried responses may reflect newer reservation state.

## 11. Outbox and Consumers: Preventing Double Event Publishing and Projection Updates

Writing an order to MongoDB and emitting messages to Cassandra/Neo4j is a classic setup:

~~~mermaid
flowchart LR
    A["Java API: write order"]
    B["MongoDB: orders + outbox\nin same transaction"]
    C["Outbox relay"]
    D["Broker / event delivery"]
    E["Cassandra consumer"]
    F["Neo4j consumer"]
    A --> B --> C --> D
    D -->|"may redeliver"| E
    D -->|"may redeliver"| F
~~~

**Transactional outbox** ensures source mutations and pending event records commit together in one database transaction. Still, the relay can crash after publishing and before marking "published", causing duplicate event emissions. Consumers must maintain idempotency by **`eventId`** and/or perform conditional projection updates keyed by **`aggregateVersion`**.

Example consumer incrementing total revenue:

~~~text
Receive OrderPaid(eventId=E-8, orderId=O-108, version=4, amount=50000)

Wrong:
  totalRevenue += 50000   // redelivered message -> adds twice

Right by source-aligned design:
  If E-8 already applied to this projection -> skip / return success.
  If not yet applied:
    Record E-8 processed and update projection atomically
    within the supported transaction/atomic unit.
  If not atomic together:
    Use idempotent projection keyed by orderId/version, or
    an explicit reconciliation and recovery process.
~~~

If `processed_events` lives in one database while revenue increments in another, a failure window exists between them. Message checkpointing order also matters: **never ACK "done" before required effects commit per contract**. Conversely, ACKing after processing does not prevent redelivery; consumers must remain replay-safe.

### 11.1. Freshness and Ordering Are Also Part of Correctness

Idempotency stops an event from applying twice; it **does not by itself fix out-of-order arrival**:

~~~text
E1: OrderStatusChanged(version=7, status=PAID)
E2: OrderStatusChanged(version=8, status=CANCELLED)

Consumer processes E2 first, then receives E1:
  Unconditional upsert reverts projection back to PAID (wrong).
~~~

Projections must check version/sequence, apply only valid progressions, or rebuild when gaps appear. For independent aggregate additions, ensure the addition and processed-event marker cannot split and double-count. Distinguish **deduplication**, **ordering**, and **convergence**.

## 12. Retry Policy: When to Retry vs. Reconcile

| Case | Safe to retry? | Conditions |
|---|---|---|
| Read by key, no side effects | Usually yes | Deadlines, consistency, backend load, and bounded attempts |
| Setting same value with matching preconditions | Usually yes | No extra side effects emitted; version/timestamp rules honored |
| `INCR`/`$inc` or creating new entity | Only with idempotency design | Request/event ID, ledger, atomicity, and outcome replay |
| Timeout after write command | **Do not retry blindly** | Commit state unknown; look up/reconcile first |
| Unique constraint conflict | Never retry endlessly | Read existing record, compare fingerprint; return stored result or conflict |
| Transaction transient abort | Yes per driver guidance | Callback has no external side effects; entire unit safely retried |
| Business version conflict | Never force-write | Return conflict or recompute command per business rules |
| Broker redelivery | Must tolerate repeats | Idempotent consumer; track progress and reconcile |
| Database overload / pool exhausted | Bounded retry, sometimes fail fast | Backoff/jitter, circuit breaker, queues, concurrency limits |

**Layered retries multiply execution attempts.** If the HTTP client retries 3 times, the service retries 3 times, and the driver also retries, actual attempts are no longer simply "at most 3". Coordinate retry policies around a single shared deadline and track attempt counts per layer.

Never log "payment failed" to the client solely because a driver threw a network timeout while business logic is still checking commit state. Separate **confirmed business rejections**, **transient errors**, and **indeterminate outcomes** in APIs and monitoring.

## 13. Testing Repeated Operations and Failure Windows

### 13.1. Minimum Test Matrix

| Scenario | Desired behavior |
|---|---|
| Same `requestId` sent twice, same payload | Single business effect; returns stored outcome |
| Same `requestId`, modified quantity/amount | Returns conflict, never executes new intent |
| Two concurrent requests with same key | Unique constraint/transaction picks one; other reads result or gets clear in-progress status |
| Two requests with **different keys**, same SKU/quantity | Treated as two independent intents; never wrongly deduplicated |
| Crash **before** commit | Retryable and applies once; no half-baked state inside transaction scope |
| Crash **after** commit, before HTTP response | Retry finds stored outcome, does not re-write |
| Driver reports "unknown commit" | Queries committed state within deadline; never defaults to failed |
| Redis lock/dedup key TTL expires | Never re-applies primary effect while authoritative ledger still records it |
| Broker redelivery after consumer wrote | Projection neither double-counts nor duplicates relationships |
| Two events arrive in reverse version order | Projection never regresses state |
| Schema/payload version changes | Fingerprint and response reconstruction obey version contract |
| Rebuild projection from history | Final state matches source without duplicating effects |

### 13.2. Testing at Exact Failure Points

To catch real bugs, intentionally inject faults **between steps**:

1. After MongoDB commits but before the HTTP server sends its response.
2. After the outbox relay publishes but before it saves its checkpoint.
3. After the consumer updates the projection but before it ACKs the message.
4. When two same-key requests run concurrently and both read "ledger not found".
5. When Redis cache/dedup state disappears due to TTL, restart, or failover.

Never merely mock the repository and call the same method twice in one thread: mocks skip transaction conflicts, replica lag, races, and unknown-commit errors. Run integration tests against real databases/drivers and assert final invariants.

Example repeat-test with initial inventory `8` and reservation `3`:

~~~text
Attempt 1: POST key=K, quantity=3 -> reservation R-17, remaining 5
Attempt 2: POST key=K, quantity=3 -> R-17, still remaining 5
Attempt 3: POST key=K, quantity=4 -> CONFLICT, still remaining 5
Attempt 4: POST key=K2, quantity=3 -> reservation R-18, remaining 2
~~~

This is the expected behavior **provided** the primary store, ledger, and transactions are designed as shown. Seeing HTTP `201` alone does not prove correctness; verify reservation counts, real inventory, keys/fingerprints, and emitted events.

### 13.3. Operational Metrics

- Counts of new idempotency-key requests, same-payload duplicates, and payload-mismatch conflicts.
- Rate of long-running requests, `PROCESSING`/lease age, and recovery runs.
- Counts of timeouts/unknown commits, reconciliation duration, and unresolved operations.
- Counts of MongoDB unique conflicts/transaction retries, Redis script replays, Cassandra LWT `[applied]=false`, and Neo4j transaction retries.
- Message broker redeliveries, outbox lag, projection lag, and events skipped due to duplicate or stale version.
- TTL/retention distribution, ledger storage size, and late requests arriving post-expiration.

Include correlation IDs and request/event IDs in traces/logs appropriately, never logging raw sensitive payloads or untrusted keys verbatim when exposure risk exists. Hash IDs before sending them to observability systems if needed.

## 14. Analysis Exercises

**Scenario A — MongoDB.** A service writes `$inc: { available: -1 }` and times out. The client retries with the same request ID, and the server runs `$inc` a second time. Why is the result wrong and what is missing?

**Answer:** `$inc` is not idempotent. Keep the request ID stable, record the intent marker and outcome in the same transaction/atomic unit as the inventory deduction, and look it up on duplicates or unknown commits. Conditional filters prevent negative stock, yet do not prevent a single request from deducting twice while stock remains.

**Scenario B — Redis.** Using `SET idem:K 1 NX EX 60` before calling an external payment service. If payment succeeds and the process crashes before saving the outcome, does the Redis key fully solve the problem?

**Answer:** No. TTL expiration can trigger payment a second time; Redis and the payment gateway share no transaction. Use an idempotency key supported by the payment gateway itself if available, paired with a durable ledger and authoritative payment-status reconciliation.

**Scenario C — Cassandra.** Table `events_by_day` has primary key `((device_id, day), event_time, event_id)`. A producer resends the same event ID, yet the writer computes `day` from the new arrival time, shifting from yesterday to today. Does upsert prevent duplicates?

**Answer:** No, because the primary key changed. Buckets must derive deterministically from stable event metadata; if event ID uniqueness must span partitions, a separate deduplication/identification mechanism is needed.

**Scenario D — Neo4j.** Cypher uses `MERGE` to create a `FOLLOWS` relationship and increments `followCount` on every execution. Are retries idempotent?

**Answer:** No. The logical relationship stays unique while the counter keeps incrementing. Derive counts from graph data, increment only on actual new creation inside a concurrency-safe transaction, or use a ledger/reconciliation mechanism.

**Scenario E — Two valid purchases.** A user buys the same SKU with quantity 1 at 9:00 and 9:05. If the server deduplicates by hashing `(user, SKU, quantity)` per day, what happens?

**Answer:** The second order is wrongly collapsed. Idempotency keys must represent **one specific business intent**, not matching input parameters. Each new purchase uses a new key; retries of one purchase reuse its original key.

**Scenario F — Consumer.** A consumer updates a projection and crashes before ACKing. The broker redelivers the event; the consumer checks `eventId` in a Redis cache whose TTL just expired. Can revenue be double-counted?

**Answer:** Yes. Processed markers must have sufficient durability and share the same atomic boundary with the side effect, or the projection must be naturally idempotent by source key/version with recovery/reconciliation. Short-lived caches cannot replace durable ledgers.

## 15. Design Checklist and Takeaways

When reviewing a Java write operation, answer:

1. **What counts as the same intent?** Where does the key live, who generates it, is it stable across retries, and how is it scoped by tenant/operation?
2. **How are mismatched payloads with the same key handled?** Does the fingerprint include all meaningful business fields?
3. **Is the effect inherently idempotent?** Are there `INCR`, `$inc`, emails, fresh ID generation, or timestamp updates on every call?
4. **Where is the commit boundary?** Do ledger and effect share a transaction/atomic unit? If not, what is the reconciliation plan?
5. **What if a timeout happens right after commit?** Is there a way to look up the confirmed outcome without re-applying the effect?
6. **What about concurrent duplicates?** Do unique constraints, conditional writes, or scripts prevent two requests from both claiming execution?
7. **How long can retries happen?** Does TTL/retention cover all replay and recovery windows?
8. **What if events arrive late or out of order?** How do consumers enforce versions and avoid double-applying side effects?
9. **Is it verifiable?** Do integration tests inject faults between commit and response, between processing and ACK, and under same-key concurrency?

**Core takeaway:** Repeated invocations are normal behavior in distributed systems. Read-then-write flows, counters, resource creation, transaction callbacks, and event consumers all need explicit contracts for **intent identification**, **atomic boundaries**, **replaying recorded outcomes**, **bounded retries**, and **failure recovery**. Only then will Java applications working with MongoDB, Redis, Cassandra, and Neo4j maintain exact behavior under repeated calls.
