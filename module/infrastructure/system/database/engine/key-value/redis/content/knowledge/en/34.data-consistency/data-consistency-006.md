# Idempotency and Request Deduplication in Redis

## 1. The Problem in Distributed Systems

In the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, Redis is used to build caches, manage ephemeral state, process data structures (`String`, `Hash`, `Set`, `Sorted Set`, and `Streams`), and combine TTL, replication, clustering, and Java clients. When an application runs multiple instances or over unreliable networks, **a single business request can be sent and processed multiple times** even though the user acted only once.

For example, a user clicks "Place Order":

1. The Java application sends an order-creation command to the payment service.
2. The service completes the transaction, but the response is lost due to a timeout.
3. The Java client, gateway, or user retries the request.
4. If the system treats the new request as a brand-new transaction, the user can end up with **two orders** or be charged **twice**.

Common sources of duplicate requests:

- HTTP clients auto-retrying on timeouts, dropped connections, or `502`/`503` responses.
- API gateways / load balancers resending requests; users double-clicking or refreshing pages.
- Redis Streams consumers receiving pending messages again because a worker died before `XACK`.
- Workers re-running jobs after lease expiry or failover; schedulers firing duplicates.
- A Redis primary replying to a command before that write replicated to the replica promoted after failover.

The core issue is that **clients do not always know whether the business effect already occurred**. Redis helps track and coordinate requests, but for critical effects such as payments, ticketing, or transfers, it must be paired with durable storage and business invariants.

After this lesson, learners can define idempotency for an API/job, build scoped deduplication keys, implement atomic claim/replay in Redis, recognize failure windows, design database-backed idempotency, and apply these patterns to Java and Redis Streams.

## 2. Understanding Idempotency Properly

### 2.1. Idempotency Is a Property of Business Outcomes

An operation is **idempotent** if repeating the same operation with the same identifying conditions produces no additional business effect beyond the first valid execution.

Mathematically, an operator `f` is idempotent when:

\[
f(f(x)) = f(x)
\]

In API systems, we interpret this by **observable effect**: resending the same order-creation request with the same idempotency key must not create a second order. The response to the retry may be the stored result, an "in progress" status, or a re-queried outcome; **what matters is never re-executing an effect that must not repeat**.

| Operation | Is the command itself idempotent? | Meaning |
|---|---|---|
| `SET product:42 "A"` | Yes, for the same key/value and ignoring side effects like keyspace notifications | Writes the same target state repeatedly |
| `SADD tags:42 featured` | Yes for set membership | Member appears only once in the `Set` |
| `HSET order:42 status paid` | Yes for a fixed field value | Field state becomes `paid` |
| `DEL key` | Yes for absent-key end state | Repeated deletion leaves no key |
| `INCR stock:sold` | No | Each call increments counter by one |
| `LPUSH queue:work payload`, `XADD events * ...` | No | Each call adds a new element or entry |
| Sending a money transfer request | Not inherently | Must identify the transaction and check if the effect already ran |

Note that `SET ... EX/PX` can **reset the TTL** on retries, so even with the same value, observable expiration behavior can differ. Never deduce whole-system idempotency solely from a Redis command name.

### 2.2. Where Do Deduplication and Idempotency Differ?

**Deduplication** is detecting repeated receipt of the same request/event to block or coalesce processing. **Idempotency** is the commitment that business effects are not duplicated.

- Redis `SET key token NX PX ...` helps ensure **only one worker wins processing rights** for a time window.
- Storing `COMPLETED` state and result in Redis helps **return the previous answer** when the client retries.
- Unique constraints in PostgreSQL and business transactions ensure **no extra order is created** even if the Redis key is lost or expires.
- When external services (like payment gateways) are involved, provider-side idempotency keys, unknown-state handling, and reconciliation procedures are also needed.

A deduplication key in Redis is only a **tool**; true idempotency lives across the entire business workflow.

### 2.3. At-Least-Once Delivery and "Exactly Once"

Distributed applications commonly retry to avoid dropping work. This delivery model can be **at-least-once**: the same message is delivered one or more times. `XREADGROUP`/`XACK` in Redis Streams helps consumers manage pending entries and acknowledgements, yet **does not atomically combine** external database writes with `XACK`.

"Processed once" requires distinguishing three things:

1. **Delivered once:** cannot be assumed under retries or failovers.
2. **Executed handler once:** generally cannot be guaranteed across all crashes if workers restart.
3. **One business effect:** can be protected using durable identifying keys, transactions, and consistency constraints.

The practical design goal is usually: *accept redelivery/re-execution, while making the core effect idempotent and reconcilable*.

## 3. Identifying "The Same Request"

### 3.1. Idempotency Keys

A resource-creating API can require clients to send:

~~~http
POST /api/orders HTTP/1.1
Authorization: Bearer <token>
Idempotency-Key: 4e7b5bb6-xxxx-xxxx-xxxx-2d6c6c3c8b10
Content-Type: application/json

{"cartId":"cart-93","shippingMethod":"standard"}
~~~

The UUID above is an illustrative identifier. When retrying **the same order intent**, the client must **keep the same idempotency key**; for a new order request, the client must generate a new key. `Idempotency-Key` is a common header convention, and the API must clearly document usage, validity windows, and scope.

**Using only the client-supplied key while ignoring user or tenant is wrong.** Two users accidentally sending the same key string must not interfere with one another.

Example namespaced Redis keys:

~~~text
idem:checkout:v1:{tenant-17}:user-82:4e7b5bb6...
idem:checkout:v1:{tenant-18}:user-82:4e7b5bb6...
idem:stream:orders:v1:{tenant-17}:event-1432
~~~

In Redis Cluster, braces `{tenant-17}` form a hash tag, placing keys sharing the tag into the same hash slot. Only use hash tags when multi-key atomic operations must share a slot; an overly broad tag can create a hotspot on one shard. When multi-key scripts are unnecessary, even key distribution matters more.

### 3.2. Payload Fingerprints

Reusing the same key with **different request content** must be rejected—never accidentally return an earlier order's result for a different order.

Build a fingerprint from canonicalized data:

~~~text
requestFingerprint =
    SHA-256(canonical(
        httpMethod,
        routeVersion,
        authenticatedTenantId,
        authenticatedPrincipalId,
        businessOperation,
        normalizedRequestBody
    ))
~~~

Points that must be clearly defined:

- Include only fields that actually determine the business effect; JSON field ordering and whitespace must not alter the fingerprint unintentionally.
- Monetary amounts must have currency/decimal normalization rules; never let `100.0` and `100.00` become two distinct operations if the API treats them as equivalent.
- Never trust tenant/user info from an untrusted body; use the authenticated identity.
- Never place login tokens, passwords, or raw personal data into Redis key names, metrics, or logs.
- For the same key with a different fingerprint, return a clear error (e.g., `409 Conflict` or `422` per API contract), **without running new business logic**.

Fingerprints establish identity for **one request**. If an order could be created from two different idempotency keys, also add a durable business key such as `cartCheckoutId`, `externalPaymentId`, or an order constraint to uphold the invariant "one checkout yields at most one valid order."

### 3.3. Deduplication Retention and Validity Limits

Choose retention based on the window during which retries may occur:

| Task type | Retention guideline |
|---|---|
| Blocking UI double-clicks | Can be seconds to minutes if no durable effect exists |
| Order creation API with mobile retries | Based on maximum retry lifecycle, offline intervals, and recovery workflows |
| Streams consumers or retry jobs | At least covering valid redelivery windows, unless durable storage also blocks duplicates |
| Payments / transfers | Never use Redis TTL as the final barrier; transaction records, business IDs, and reconciliation must persist per long-term business policy |

**Redis key TTL expiration does not mean the old effect never happened.** When a key is lost to TTL, eviction, failover, or restoring an old backup, query durable storage before re-executing sensitive operations.

## 4. State Model for Idempotent Requests

A baseline design distinguishes:

| State | Meaning | What should a duplicate request receive? |
|---|---|---|
| **ABSENT** | Redis has no record | May attempt to claim execution rights, **after / alongside** checking durable storage |
| **PROCESSING** | A worker is already handling it; stores fingerprint, owner token, lease | Return `202 Accepted`/`409 Conflict` per API, or wait boundedly and re-query; do not execute in parallel |
| **COMPLETED** | Effect confirmed; stores status/result or reference | Return the completed result without executing the effect again |
| **UNKNOWN / RECOVERING** | Worker crashed or side-effect outcome unknown | Reconcile with durable store / external service; do not assume failure |

Typical flow:

~~~mermaid
flowchart TD
  A["Receive request and idempotency key"] --> B["Authenticate, canonicalize, compute fingerprint"]
  B --> C["Check durable business outcome when needed"]
  C --> D{"Already completed for this key?"}
  D -- "Yes" --> E["Return recorded result"]
  D -- "No" --> F["Redis: atomic claim"]
  F --> G{"Returned status"}
  G -- "Different fingerprint" --> H["409/422: key misused"]
  G -- "In progress" --> I["202/409 or bounded wait"]
  G -- "Already completed" --> E
  G -- "Claim acquired" --> J["Execute with durable invariants"]
  J --> K{"Outcome clear?"}
  K -- "Success" --> L["Commit business state, save receipt, write COMPLETED to Redis"]
  K -- "Unknown / timeout" --> M["Query and reconcile before retrying"]
  L --> E
~~~

If Redis lacks the record while the database has already committed, the request retrieves the outcome from the database and can repopulate the idempotency cache. Checking durable storage may be optimized by risk level, **but never drop unique constraints in the transactional source** just to save a query.

### 4.1. Two Separate Lifetimes Must Not Be Conflated

- **Processing lease:** how long a worker temporarily holds execution rights, e.g., 30 seconds.
- **Result retention:** how long the result of a completed request is retained, e.g., 24 hours or per API contract.

Never use one short TTL for both. A lease that is too short can expire while side effects are still running; a completion TTL that is too short leaves late retries with no result to replay. Long-running tasks may renew leases **with owner verification**, while still guarding side effects via transactions/fencing.

## 5. How Does Redis Implement Atomic Claim and Replay?

### 5.1. Storage Layout

For a logical operation, a Redis `Hash` can hold:

~~~text
Key: idem:checkout:v1:{tenant-17}:user-82:request-abc

state        = PROCESSING | COMPLETED
fingerprint  = sha256:...
owner        = uuid-worker-attempt
http_status  = 201
result_ref   = order-2026-00042
~~~

Store `result_ref` or sanitized outcomes instead of raw payment details or unnecessary PII. A Redis Hash shares one TTL across **the entire key**, rather than per-field TTLs in this model.

Using `SET lock NX PX` plus a separate result `Hash` with independent commands can create races when checking/creating two keys. An easier starting point is **one Hash key** combined with Lua so checking and state creation run in **one atomic Redis operation**.

### 5.2. Lua Claim: One Process Wins

Below is example `EVAL`/`EVALSHA` script logic running on the Redis node owning the key. The Java client passes:

- `KEYS[1]`: idempotency Hash key.
- `ARGV[1]`: request fingerprint.
- `ARGV[2]`: new random owner token **per attempt**.
- `ARGV[3]`: processing lease duration (milliseconds).

~~~lua
-- KEYS[1] = idempotency Hash
-- ARGV[1] = request fingerprint
-- ARGV[2] = owner token
-- ARGV[3] = processing lease milliseconds
local key = KEYS[1]
local fp = ARGV[1]
local owner = ARGV[2]
local leaseMs = tonumber(ARGV[3])

if not leaseMs or leaseMs <= 0 then
  return {"INVALID_LEASE"}
end

if redis.call("EXISTS", key) == 0 then
  redis.call("HSET", key,
    "state", "PROCESSING",
    "fingerprint", fp,
    "owner", owner)
  redis.call("PEXPIRE", key, leaseMs)
  return {"ACQUIRED"}
end

local oldFp = redis.call("HGET", key, "fingerprint")
if oldFp ~= fp then
  return {"PAYLOAD_CONFLICT"}
end

local state = redis.call("HGET", key, "state")
if state == "COMPLETED" then
  return {
    "REPLAY",
    redis.call("HGET", key, "http_status") or "",
    redis.call("HGET", key, "result_ref") or ""
  }
elseif state == "PROCESSING" then
  return {"IN_PROGRESS"}
end

return {"UNKNOWN_STATE"}
~~~

Redis executes the script atomically with respect to other Redis commands on that node. If two API instances call claim concurrently on **the same key**, only one establishes `PROCESSING`. Lua checks both fingerprint and state at the same serialization point.

**Critical limitation:** Lua atomicity applies only to Redis operations executed on that node; it does not put external PostgreSQL/HTTP calls in the same transaction. During failover, a Redis write that returned success might not have reached the replica yet; if the key is lost, the system sees `ABSENT` again.

### 5.3. Lua Completion with Owner Token

Once the business effect **is committed and its outcome is clearly known**, the worker attempts to record the final state:

~~~lua
-- KEYS[1] = idempotency Hash
-- ARGV[1] = request fingerprint
-- ARGV[2] = owner token of the completing attempt
-- ARGV[3] = HTTP status to replay
-- ARGV[4] = business result reference (e.g., order ID)
-- ARGV[5] = completed result retention (milliseconds)
local key = KEYS[1]
local retentionMs = tonumber(ARGV[5])

if not retentionMs or retentionMs <= 0 then
  return {"INVALID_RETENTION"}
end

if redis.call("HGET", key, "fingerprint") ~= ARGV[1] then
  return {"MISSING_OR_FINGERPRINT_CHANGED"}
end
if redis.call("HGET", key, "state") ~= "PROCESSING" then
  return {"INVALID_STATE"}
end
if redis.call("HGET", key, "owner") ~= ARGV[2] then
  return {"STALE_OWNER"}
end

redis.call("HSET", key,
  "state", "COMPLETED",
  "http_status", ARGV[3],
  "result_ref", ARGV[4])
redis.call("HDEL", key, "owner")
redis.call("PEXPIRE", key, retentionMs)
return {"COMPLETED"}
~~~

The owner token prevents **worker A** from deleting or finalizing a `PROCESSING` state currently held by **worker B**. On successful completion, expiration switches to the final state's retention window.

However, checking a token in Redis **cannot undo side effects already sent to external systems**. If A loses its lease while calling a payment gateway, B can claim the lease and also call payment. **Only durable transactional constraints, provider-side idempotency, or fencing tokens enforced by the target resource** block that class of duplicates.

### 5.4. Releasing/Recovering State on Errors

Never call `DEL idemKey` blindly in a catch block. Options:

1. Effect committed yet Redis completion failed: **keep durable evidence** so retries check the source and replay.
2. External timeout with unknown success: keep a reconciliation-needed state rather than assuming "failed" and issuing a new transaction ID.
3. Validation failed prior to any side effect: return contract error; optionally finalize and cache deterministic errors if the API requires it.
4. Transient failure before starting side effects: clear state via compare-owner or let lease expire and retry with backoff.

Owner-checked release script, strictly for cases **certain not to have created side effects**:

~~~lua
-- KEYS[1] = idempotency Hash; ARGV[1] = owner token
if redis.call("HGET", KEYS[1], "state") == "PROCESSING"
   and redis.call("HGET", KEYS[1], "owner") == ARGV[1] then
  return redis.call("DEL", KEYS[1])
end
return 0
~~~

Never run this script for a payment transaction whose outcome is unknown. In that state, a durable `UNKNOWN/RECONCILE_REQUIRED` record is needed in the database or transaction manager so retries do not trigger new side effects.

## 6. Failure Windows Redis Cannot Close Alone

Consider an order-creation request:

~~~text
T0  Redis claim succeeds: PROCESSING
T1  Worker calls database / payment provider
T2  Database commits order 42 or payment is accepted
T3  Worker writes COMPLETED + result to Redis
T4  Client receives HTTP 201
~~~

| Failure point | Observable state | Proper handling |
|---|---|---|
| Before T0 | No claim exists | Request may retry |
| After T0, before effect at T2 | Redis may hold PROCESSING; lease may expire | Wait boundedly or retry after lease; verify no effect occurred before executing |
| After T2, before T3 | Effect occurred, Redis lacks result | **Query database / provider by business key before retrying** |
| After T3, before T4 | Redis holds COMPLETED, client missed response | Replay stored result after verifying fingerprint |
| Redis loses key via TTL, eviction, failover, or restore | Cannot tell new vs. prior requests from Redis alone | Durable unique business key / transaction record must act as final guard |
| Lease expires while worker A is still running | Worker B can claim the same key | Owner token protects only Redis writes; side-effect target must block duplicates |

Standard Redis replication is **asynchronous**. Redis Sentinel/Cluster, AOF, RDB, `WAIT`, or adding replicas improve availability or reduce loss in specific ways, **yet do not guarantee every idempotency key survives every failure**. `WAIT` waits for replicas to acknowledge receiving writes on the calling connection; it is not an atomic commit across Redis, PostgreSQL, or a payment gateway.

### 6.1. TTL and Eviction Shrink the Deduplication Scope

Suppose an order is created at 09:00 and Redis keeps `COMPLETED` with a 24-hour TTL. After 24 hours, a client resends the old request; Redis reports `ABSENT`. If business protection is required beyond one day, **the database must still remember the request/business ID**.

Even before 24 hours, Redis can evict keys if `maxmemory-policy` allows it, or a promoted replica after failover may lack the `COMPLETED` write. Therefore, designs must accept that Redis can return missing/stale state while the transactional layer returns the accurate outcome.

### 6.2. Do Not Cache Errors Arbitrarily

Do not store every `500` in Redis and replay it indefinitely as an official transaction outcome:

- `400` from invalid request prior to side effects: may be cached boundedly if the API contract requires identical responses for identical bad requests.
- `409` due to same key with different payload: an idempotency violation detected via fingerprint.
- `500`/timeout calling a provider: may be **unknown success**, requiring status queries before deciding whether to retry or finalize.
- `201`/`200` with committed resource ID or outcome: store the verified reference for replay.
- Deterministic business errors like "out of stock" require specifying whether that is the final outcome for the **same request** or whether retries are permitted when conditions change; document this explicitly in the API contract.

## 7. Stronger Architecture Pattern: Redis as Fast Path, Database Holding Invariants

Redis provides the **fast path**: quickly returning completed status, curbing concurrency, and bounding retries. The transactional database enforces **business invariants**.

Suppose a Java/Spring checkout API uses PostgreSQL. Illustrative tables:

~~~sql
CREATE TABLE checkout_idempotency (
    tenant_id        text        NOT NULL,
    idempotency_key  text        NOT NULL,
    request_hash     text        NOT NULL,
    state            text        NOT NULL,
    order_id         text,
    response_status  integer,
    response_body    jsonb,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, idempotency_key)
);

-- Prevent two requests from creating two orders for the same business checkout,
-- even when they use two different idempotency keys.
ALTER TABLE orders
  ADD CONSTRAINT uk_orders_tenant_checkout
  UNIQUE (tenant_id, checkout_intent_id);
~~~

This is an example schema; retention, tenant scoping, indexing, encryption, and states must be tailored appropriately. In PostgreSQL, **unique constraints** provide a reliable concurrency barrier inside transactions. A completion transaction should record:

1. Idempotency identifier + fingerprint.
2. Business mutation (e.g., creating the order if not present).
3. Receipt/outcome sufficient for querying and replay.

When all three happen **in the same database transaction**, committing prevents a split outcome ("one saved, the other missing") even if the Java process dies. Updating Redis afterward is a retryable cache step. If commit succeeds and Redis dies, the next API call retrieves the outcome from the database.

### 7.1. Recommended Processing Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant R as Redis
    participant D as PostgreSQL
    C->>A: POST /orders + Idempotency-Key K
    A->>R: Claim K, fingerprint F
    R-->>A: ACQUIRED
    A->>D: Transaction: enforce unique(K) and business key
    D-->>A: Commit order 42 + receipt
    A->>R: COMPLETED(K, order 42)
    R-->>A: OK
    A-->>C: 201 Created, order 42
    Note over C,D: Network drops before client sees result
    C->>A: Retry same K, F
    A->>R: Read/claim K
    R-->>A: REPLAY order 42
    A-->>C: Result for order 42
~~~

In the diagram, Redis can expire or lose data. **Mandatory fallback branch:** whenever Redis returns `ABSENT` or an unknown state, the application must rely on the database to detect/recover the outcome. Never treat `ACQUIRED` in Redis as an excuse to remove unique constraints in the database.

### 7.2. Java Service Pseudocode

The following expresses control flow and component contracts; `redisIdempotency` and `orderTx` are adapters to be implemented with Spring Data Redis/JPA/JDBC/Lettuce. `orderTx.commitOrFindExisting` must use database transactions and unique constraints.

~~~java
ApiResult checkout(AuthenticatedUser user,
                   String idempotencyKey,
                   CheckoutRequest request) {
    requireValidKey(idempotencyKey);

    String tenant = user.tenantId();
    String fingerprint = canonicalSha256(user, request);
    String redisKey = keyFor(tenant, user.id(), idempotencyKey);

    // Query durable receipt here or inside the transaction below.
    Optional<ApiResult> saved = orderTx.findCompleted(tenant, idempotencyKey);
    if (saved.isPresent()) {
        return saved.get();
    }

    String owner = UUID.randomUUID().toString();
    ClaimResult claim = redisIdempotency.tryClaim(
        redisKey, fingerprint, owner, Duration.ofSeconds(30)
    );

    if (claim.isPayloadConflict()) {
        throw new ConflictException("Idempotency key reused with other payload");
    }
    if (claim.isCompleted()) {
        return orderTx.verifyOrReturn(claim.resultReference(), tenant);
    }
    if (claim.isInProgress()) {
        throw new ProcessingException("Retry later with same idempotency key");
    }
    if (!claim.isAcquired()) {
        // Redis unavailable / unknown: take DB-only path protected by unique key,
        // or return 503 if policy disallows degraded mode.
        return orderTx.commitOrFindExisting(tenant, idempotencyKey, fingerprint, request);
    }

    // DB transaction must block duplicates even if multiple instances enter here.
    // External payments require separate flows/outbox/reconciliation.
    ApiResult result = orderTx.commitOrFindExisting(
        tenant, idempotencyKey, fingerprint, request
    );

    // Cache is purely an optimization. Redis complete failure does not undo DB commit.
    redisIdempotency.completeIfOwner(
        redisKey, fingerprint, owner,
        result.status(), result.orderId(), Duration.ofHours(24)
    );
    return result;
}
~~~

In production implementations, `findCompleted` must check for a **matching fingerprint** on the idempotency key before replaying; `verifyOrReturn` must also check tenant/user scope and reference validity. `commitOrFindExisting` must never return success for an existing key with a different payload. If the database shows `PROCESSING/UNKNOWN`, the API needs a wait/query/reconcile branch rather than creating a new order.

Pay special attention to transaction duration and concurrency: to avoid holding table locks too long, separate durable claims, work queues, short commit transactions, and recovery states before confirming outcomes. This pseudocode illustrates the principle, not standalone compilable Java.

### 7.3. Calling External Payment Systems

You cannot open a PostgreSQL transaction and treat an HTTP call to a payment gateway as part of the same transaction. Safer steps are typically:

1. Persist a **payment intent** with a unique `merchantOperationId` and durable state.
2. Send the same **provider idempotency key** if the provider supports it; every retry of that transaction keeps that key.
3. On timeout, query status by operation ID / webhook and **reconcile** before issuing new actions.
4. Store provider state and order state in the database with invariants preventing double capture/charge.
5. Use an outbox if events must follow commit, with consumers deduplicating by event ID.

If a provider **does not** support idempotency and cannot reliably be queried for outcomes, the system cannot promise "two effects can never happen" using Redis locks alone. In that case, establish a provider agreement or exception-handling process rather than advertising "exactly once."

## 8. Deduplication in Redis Streams and Job Workers

### 8.1. Why `XACK` Is Not Enough

Consumer groups read messages via `XREADGROUP`. Un`XACK`ed entries sit in the Pending Entries List (PEL) and can be redelivered/reclaimed via `XAUTOCLAIM` or `XCLAIM` per policy.

~~~text
T0  Worker A receives event ID e-19 from Streams
T1  A updates order in PostgreSQL
T2  A crashes before XACK
T3  Worker B reclaims event e-19
T4  If handler is non-idempotent: business effect runs a second time
~~~

Conversely, calling `XACK` **before** PostgreSQL commits followed by a crash can drop the event without the effect occurring. No ordering of `XACK` and commit makes Redis and PostgreSQL an atomic transaction.

### 8.2. Using Event IDs with a `processed_events` Table

A common approach for consumers:

~~~sql
CREATE TABLE processed_events (
    consumer_name text        NOT NULL,
    event_id      text        NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within **a single PostgreSQL transaction**, the worker:

1. Inserts `(consumer_name, event_id)` or checks existence via the unique constraint.
2. If not yet processed: applies order changes and commits alongside the `processed_events` record.
3. If already present: skips side effects and treats it as already succeeded.
4. After commit, calls `XACK` on the Redis Streams entry. If `XACK` is lost, redelivery checks the database and skips the old effect.

Define `event_id` explicitly as a **stable business event identifier**. Redis Stream entry IDs work for dedup within **one specific stream**, yet if the same business event is republished under a new entry ID, relying solely on the Stream entry ID misses the duplicate. Store a `businessEventId` in the payload when needed and scope by producer/event type.

For events altering order or cumulative totals (e.g., `INCR` collected revenue), add business invariants and ordering/versioning. Blocking identical event IDs does not handle events A and B arriving out of order.

### 8.3. Redis Set as a Short-Term Deduplication Window

For data **that can be reprocessed without severe consequences**, a Redis `Set` can mark seen events:

~~~redis
SADD seen:analytics:2026-11-29 event-1432
SISMEMBER seen:analytics:2026-11-29 event-1432
EXPIRE seen:analytics:2026-11-29 86400
~~~

`SADD` returns `1` if the member is new and `0` if already present, atomically on a single Set key. However, **marking seen before the side effect** risks skipping unexecuted work on crash, while **marking after the side effect** risks duplicates on crash between the two steps. Redis Sets suit best-effort TTL dedup or as an optimization layer **in front of a system with durable business invariants**.

Never use Bloom filters or probabilistic structures as the final barrier for payments: false positives can drop an unprocessed transaction.

### 8.4. Key Points When Working with Streams

- `XACK` confirms processing for one consumer group; it does not "delete" the entry from the stream and does not confirm external DB commits.
- `XPENDING`/`XAUTOCLAIM` inspect and reclaim work from old consumers; reprocessing must be idempotent.
- When configuring TTL, trimming (`XTRIM`), `MAXLEN`, or stream retention, ensure sufficient retention for retries and reconciliation.
- Redis Stream IDs identify stream entries; when a producer retries `XADD *`, include a stable **businessEventId** in the payload to recognize republished duplicates.
- Dedup keys and streams may reside in different hash slots in Redis Cluster; do not rely on Lua/`MULTI` to combine multiple slots in one atomic transaction.

## 9. Choosing the Right Redis Tool for Each Problem

| Tool | When to use | Limitations |
|---|---|---|
| `SET key token NX PX ttl` | Acquire a short lock/lease, keep multiple workers from running the same step concurrently | Does not store outcomes; expired leases do not undo external side effects |
| `Hash + Lua` | Atomic claim state, fingerprint check, result replay, and owner check on **one key** | Losing the Redis key loses proof; cannot replace external transactions |
| `Set + SADD` | Track seen events in a time window for analytics / best-effort jobs | Crash between mark and effect causes loss or duplicates; large Sets require retention bounds |
| `Sorted Set` | Track deadlines/retries and clean up jobs by timestamp score | Does not protect business invariants alone; workers must handle races |
| `Streams` | Distribute events/jobs and manage consumer groups, PEL | Usually at-least-once needing idempotent handlers; not atomic with databases |
| `MULTI/EXEC` | Group Redis commands inside a Redis transaction | Does not roll back like a relational DB and does not join HTTP/PostgreSQL |
| PostgreSQL unique constraint/transaction | Enforce unique business keys/receipts and durable business mutations | Requires locking, isolation, and DB failover design; does not protect external HTTP calls alone |

**Selection rule:** Use Redis as the coordination and fast state-caching layer; the database or source business system must guard non-repeatable effects. Low-risk jobs may use Redis-only under an accepted SLA, provided the loss/duplicate windows are explicitly documented.

## 10. Java Clients, Timeouts, and Retry Protocols

### 10.1. Retry with the Same Identity

Suppose a Java client calls a REST API:

~~~java
String idemKey = UUID.randomUUID().toString(); // Generated once per order intent
CheckoutRequest request = buildCheckoutRequest();

for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        return checkoutApi.createOrder(request, idemKey);
    } catch (RetryableTimeoutException e) {
        // Retry with the exact same key and payload.
        backoffWithJitter(attempt);
    }
}

throw new UnknownOutcomeException(
    "Must query checkout status by idempotency key before creating a new request"
);
~~~

This is pseudocode illustrating the retry protocol; HTTP adapters, timeouts, retry counts, and outcome lookup methods must be implemented for the real environment. **Never call `UUID.randomUUID()` on each retry.** Clients must persist the key across app restarts or disconnects if retries may occur later.

### 10.2. When Multiple Clients Retry Concurrently

The API should clearly specify:

| Scenario | Suggested response |
|---|---|
| Same key + same fingerprint, already completed | Return stored outcome/receipt along with order/payment ID |
| Same key + different fingerprint | `409 Conflict` or another contract-specified error |
| Same key + in progress | `202 Accepted` with polling details, or `409 Conflict` + `Retry-After` |
| Outcome unknown due to provider timeout | `202` and a status lookup endpoint; do not initiate a new transaction |
| Key expired from Redis retention, DB record exists | Query DB and replay/reissue outcome of the same effect |
| Redis unavailable | Follow designed durable transaction path or return transient error; do not bypass deduplication |

Never assume `Retry-After` makes every HTTP client behave properly; document and integrate clients with timeouts and jittered backoff. Choosing between `202` and `409` is an API contract decision, not a Redis rule.

### 10.3. Timeout Is Not Rollback

Suppose a client sets a 2-second timeout. PostgreSQL commits at 1.9 seconds, yet the server's HTTP response arrives late at 2.1 seconds. The client sees a timeout. That **does not mean the database failed to commit**.

Therefore:

- Never automatically retry with a new key on `SocketTimeoutException` or application timeouts.
- For external transactions, never conclude failure merely because the response channel dropped.
- Design a status query endpoint keyed by idempotency key / business operation ID distinguishing `PENDING`, `SUCCEEDED`, `FAILED_FINAL`, and `UNKNOWN`.
- Retain sufficient receipts for reconciliation while keeping unnecessary sensitive payment data out of logs and Redis.

## 11. RPO/RTO, Replication, and Redis Cluster Operations

### 11.1. Redis Failover Can Lose Deduplication Markers

A primary accepts `HSET`/Lua and returns success. If it crashes before the replica receives that write, the promoted replica after failover may lack the key. Even with AOF enabled, durability depends on `appendfsync`, disk, recovery, and failure mode. Periodic RDB backups do not preserve recent markers.

When recovering idempotency caches from an older backup:

- Some `COMPLETED` markers may be missing; never treat their absence as proof the transaction never ran.
- Some old `PROCESSING` markers may remain whose leases already expired; never treat them as active workers.
- Keys whose TTL already elapsed must not have retention extended upon restore.
- Detect/reconcile DB-committed states whose outcomes were never written to Redis.

Thus, the RPO of **Redis markers** can differ from the RPO of **business effects**. If policy demands RPO = 0 for money/orders, rely on durable unique barriers and test failovers against the source data rather than relying on Redis state alone.

### 11.2. Hot Keys, Partitioning, and RAM Limits

An individual idempotency key can turn very hot when thousands of clients retry the same operation; Lua on one key still serializes and contention rises. Optimize by:

- Returning `PROCESSING`/`COMPLETED` fast without calling source systems inside Lua.
- Storing compact outcomes referencing order IDs instead of large sensitive responses.
- Distributing namespaces/tenants evenly across Redis Cluster; avoid hashing everything into one slot.
- Sizing TTLs to retry windows and monitoring `used_memory`, `evicted_keys`, Lua latency, and failed claims.
- Rate-limiting per principal so bugs or attacks cannot generate unbounded idempotency keys.

For example, 2 million concurrent active markers averaging 1 KiB of application data each already consume **roughly 2 GiB before Redis key overhead, allocator, replication, persistence, and fragmentation**. Load-test and measure `MEMORY USAGE` for the actual Hash/String structures rather than equating raw JSON size with total RAM.

### 11.3. Data Cleanup and Retention

- Redis TTL bounds temporary marker memory.
- Durable transaction records follow business retention and audit policies; when deleting under personal-data requests, retain **the minimum permitted identifier/evidence** to block illicit reprocessing.
- Never run `KEYS idem:*` in production for bulk inspection/deletion; use metrics, designed secondary indexes, or rate-limited `SCAN` when truly needed.
- Grant Redis ACL permissions for `EVAL`/`EVALSHA` and required command groups with least privilege; keep secrets in secret managers.

## 12. Monitoring and Testing Real Distributed Failures

### 12.1. Metrics

| Metric | What to observe |
|---|---|
| `idempotency_claim_acquired_total` | How many requests begin fresh processing |
| `idempotency_replay_total` | How many retries receive cached outcomes |
| `idempotency_conflict_total` | Same key reused with a different payload |
| `idempotency_in_progress_total` | Contention from in-flight duplicate requests |
| `idempotency_unknown_outcome_total` | Transactions requiring reconciliation |
| `idempotency_redis_miss_db_hit_total` | Redis lost/expired key while DB already held outcome |
| `idempotency_lease_expired_total` | Jobs exceeding lease, risking dual execution |
| `business_duplicate_prevented_total` | Unique constraints / business invariants blocking duplicate execution |
| `stream_redelivery_total`, `stream_pending_age_seconds` | Stream reprocessing or stalled messages |
| `redis_evicted_keys`, `redis_replication_lag` | Marker cache health and failover risk |

Do not put idempotency keys, user IDs, or order IDs directly into Prometheus labels due to high cardinality and data leakage risks. Traces/logs may record access-controlled request IDs; fingerprints and sensitive payloads must follow logging policies.

### 12.2. Test Matrix

| Test case | Conditions | Mandatory outcome |
|---|---|---|
| Two requests arrive simultaneously with same key/payload | 2 Java instances | One business effect; the second waits or replays |
| Same key with different payload | Body changes amount or cart | Conflict error; no new effect created |
| Client timeout after DB commit | Lost HTTP response | Retry with same key gets exact prior receipt/order |
| Worker dies after claim, before commit | Redis still holds PROCESSING | Safe retry after timeout/reconcile; not stuck forever |
| Worker dies after commit, before Redis complete | DB has order, Redis has PROCESSING | Retry queries DB and replays; no second order created |
| Lease expires while worker A is still running | B reclaims | No doubled side effects; A cannot overwrite/delete B's state |
| Failover loses Redis marker | Primary fails right after claim/complete | Business unique constraint still blocks duplicates |
| Eviction or TTL removes key | DB still holds transaction | Late retry still finds outcome or is blocked from duplicating |
| Stream committed yet un`XACK`ed | Redelivered to consumer B | `processed_events`/business key blocks duplicate updates, then safely `XACK`s |
| Stream ACK before commit (simulated design bug) | Worker crashes after ACK | Test demonstrates lost-work risk; fix ordering and transactions |
| Provider times out yet charge succeeded | Response never seen | Query provider by operation ID; do not issue a new charge |
| Redis unavailable | Connection refused | DB-only path with unique constraint or controlled degraded-mode error |

Assert on **observable business effects**: order count, payment capture count, unique constraint status, applied events, receipt rows, and API statuses. Simply counting successful `SET NX` calls is insufficient.

### 12.3. Quantitative Reasoning Scenario

An order API receives 5 requests with the same `Idempotency-Key` within 3 seconds. If Redis claiming works, one request may get `ACQUIRED` and four see `PROCESSING` or `REPLAY`. Still, **Redis claim count = 1 does not prove charge count = 1**, because the lease-holding worker can time out after charging the provider and get re-run.

To prove "one checkout yields one charge," verify:

1. `checkout_intent_id` has a unique constraint / durable record.
2. Every provider call shares the same operation ID / idempotency key.
3. Timed-out responses are reconciled before retrying.
4. Database/provider records show exactly one valid capture.

## 13. Hands-On Exercise

A Java system uses PostgreSQL as the order source of truth, Redis Cluster for idempotency markers, and Redis Streams for confirmation-email workers. A customer calls `POST /orders` with `Idempotency-Key: K-42`; the API uses a 20-second processing lease and 24-hour Redis completed retention.

Timeline:

~~~text
10:00:00  Request A with K-42 creates PROCESSING in Redis
10:00:02  A commits order #9001 into PostgreSQL
10:00:03  A crashes before writing COMPLETED to Redis or returning HTTP
10:00:10  Request B retries with same K-42; Redis still shows PROCESSING
10:00:21  Processing lease expired; request C retries with same K-42
10:00:22  Streams worker processes email event #E77 and sends successfully
10:00:23  Worker crashes before XACK; event #E77 can be reclaimed
10:00:24  Redis primary for the marker shard fails over; key K-42 vanishes
~~~

Answer:

1. Why can Redis grant `ACQUIRED` to a new request after 10:00:21, yet the application **must not create a second order**?
2. Which fields must be stored in PostgreSQL so B/C can reconcile `K-42` and the fingerprint? If B sends the same key with a different cart, what must the API do?
3. How should the `COMPLETED` result be stored so retries get `order #9001` back? If updating Redis fails, which source must the system rely on?
4. Why might Redis Streams send the confirmation email twice? What must the `processed_events` design and email/provider handling watch out for?
5. If the requirement is "each customer is charged only once per checkout," what evidence is needed during a failover drill?

**Hint:** Redis leases only control processing windows. PostgreSQL needs unique constraints on `(tenant, idempotency_key)` and/or `checkout_intent_id`, storing fingerprint, state, order ID, and receipt in the same transaction. C queries the durable outcome and returns #9001. B with a different payload receives a conflict. Email is also an external side effect: marking an event processed in PostgreSQL before sending risks dropping it, while marking after sending risks duplicates. You need outbox/job state, provider idempotency, or explicit reconciliation policies when delivery cannot be verified, rather than trusting `XACK` alone to guarantee one email.

## 14. Key Takeaways to Apply

- **Idempotency** guarantees a logical operation creates no extra business effect beyond its first valid execution; **deduplication** detects duplicate deliveries.
- Keys must bind tenant/principal, endpoint or operation, and payload fingerprint; **retries must preserve both key and payload**.
- Redis `SET NX`, `Hash + Lua`, TTLs, and owner tokens are great for claiming and replay, but are atomic **only inside Redis**. Lease expiry, eviction, persistence limits, and failover can lose markers or allow re-execution.
- For orders and payments, rely on **business IDs + database unique constraints + transactions + durable receipts**; for external services, add matching idempotency and reconciliation.
- For Redis Streams, `XACK` is not atomic with database writes; consumers must be idempotent and recognize identical business events.
- Tests must deliberately inject timeouts, post-commit crashes, lease expirations, failovers, redeliveries, and replays; evaluate **final business effects**, not just Redis lock states.
