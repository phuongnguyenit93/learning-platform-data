# Single-Key Atomic Operations, Counter Increments, and Conditional Updates

In the **key–value** database model, an application primarily accesses data by a single key to read, create, replace, or update the associated value. Many NoSQL systems provide **atomic operations** on a single unit of data—such as a key, item, or document: incrementing a counter, creating only if absent, or updating only if the value or version still satisfies a condition. These primitives solve a class of concurrency bugs common to the **read → compute in app → write back** pattern.

However, "atomic on one key" does not mean an entire multi-key business workflow is transactional, nor does it guarantee that every replica sees new writes immediately or that writes survive failover without loss. This lesson clarifies atomicity boundaries, arithmetic commands, **compare-and-set (CAS)**, conditional updates, duplicate-write prevention on retries, and performance/consistency trade-offs across NoSQL systems.

## 1. Why Can a Read-Then-Write Fail?

Suppose key **views:article:42** currently stores a view count of 100. Two visitors open the article nearly simultaneously, and each request runs:

~~~text
value = GET(key)
SET(key, value + 1)
~~~

One valid execution schedule:

~~~text
Initial value: 100

Client A: GET -> 100
Client B: GET -> 100
Client A: computes 100 + 1; SET 101
Client B: computes 100 + 1; SET 101

Actual result: 101
Expected result: 102
~~~

This is a **lost update**: B's write overwrote A's effect. The GET and SET commands may each execute atomically *in isolation*, yet the sequence GET → compute → SET is not a single atomic unit.

If the database supports an atomic **INCREMENT(key, 1)** operation:

~~~text
Initial value: 100

Client A: INCREMENT(key, 1) -> 101
Client B: INCREMENT(key, 1) -> 102

Result: 102
~~~

With the right primitive, the server reads the current value and applies the change under its own atomic guarantee. Clients do not construct an interleavable read/write sequence.

### What Does Atomicity Actually Guarantee?

| Property | Questions You Must Answer | What You Must Not Assume |
|---|---|---|
| **Atomicity** | Which operation on which data unit executes as an indivisible change? | One atomic command protects an entire multi-command workflow. |
| **Isolation** | How can two concurrent operations observe, conflict with, or serialize against each other? | Having atomic updates means all transactions are serializable. |
| **Read consistency** | Which version can a subsequent read via primary/replica/index observe? | A successful write means every replica immediately sees the new value. |
| **Durability** | Once acknowledged, where does the data live and which failures can it survive? | Completing on the primary means data can never be lost. |
| **Idempotency** | Will retrying a business intent apply the side effect a second time? | Retrying an atomic command produces at most one effect. |

In Redis, the operational unit is typically a key/data structure on the primary. In DynamoDB, an update operates on a single **item** identified by its primary key. MongoDB offers atomic updates on a single **document**. Cassandra has distinct counter and lightweight transaction mechanisms. Therefore, before writing "single key" into a design doc, verify the **exact atomic unit for your chosen product and API**.

## 2. Common Atomic Primitives

| Primitive | Meaning | Use Cases |
|---|---|---|
| **Atomic SET** | Write/overwrite a value in one command. | Saving state, replacing a value. |
| **Create-if-absent** | Create only if the key/item does not yet exist. | Preventing duplicate usernames, claiming a resource. |
| **Update-if-present** | Update only if the key/item already exists. | Avoiding resurrecting absent data. |
| **Increment/Decrement** | Add/subtract an existing number directly inside the database. | Counters, view counts, sequence numbers. |
| **Compare-and-set (CAS)** | Compare against an expected value or version before writing. | Optimistic locking, preventing blind overwrites. |
| **Conditional update** | Evaluate a predicate on current state and mutate in one atomic operation. | Deducting stock if sufficient, conditional state transitions. |
| **Scoped script/transaction** | Combine multiple reads/writes within the system's atomicity limits. | Invariants richer than a single operation. |

What these primitives share is that **the database evaluates the condition at the exact moment of mutation**. Never replace a conditional update with a client-side conditional check followed by an unconditional write.

## 3. Incrementing Counters: Simple Yet Diverse Requirements

### 3.1. Redis INCR, DECR, INCRBY

Redis provides arithmetic commands on integer key values:

~~~redis
SET page:42:views 100
INCR page:42:views
# 101

INCRBY page:42:views 5
# 106

DECR page:42:views
# 105

GET page:42:views
# "105"
~~~

Each increment/decrement executes atomically per Redis command semantics on the primary. For INCR, a nonexistent key is treated as starting at 0. If the existing content is not a valid integer, the command returns an error rather than coercing arbitrary text into a number.

In Spring Data Redis, the Java code can be concise:

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ArticleViewCounter {
    private final StringRedisTemplate redis;

    public ArticleViewCounter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public long recordView(String articleId) {
        String key = "page:" + articleId + ":views";
        Long updated = redis.opsForValue().increment(key);
        if (updated == null) {
            throw new IllegalStateException("No value returned by Redis");
        }
        return updated;
    }
}
~~~

Here **increment** eliminates lost updates when multiple clients increment the counter concurrently. It does not solve repeated user refreshes, duplicate message delivery, client retries, or Redis failover. Those requirements need separate contracts.

### 3.2. "Accurate" Counters Mean Different Things

| Counter Type | Example | Decisions Required |
|---|---|---|
| Display metrics | Article views, page downloads | Are small inaccuracies or eventual convergence acceptable? |
| Time-window stats | Requests per minute | How do keys expire/reset, and how are boundary bursts counted? |
| Presence/state tracking | Online users | When a client disconnects unexpectedly, who decrements the counter and when? |
| Business quotas | Remaining seats, quota usage | Must negative counts be blocked, and how are duplicates and contention handled? |
| Sequence generation | Assigning sequential numbers | Are gaps, resets, or issued-but-unused numbers allowed? |
| Financial/ledger | Total collected amount | Requires idempotency, auditing, durability, and stricter invariants than an increment. |

If a client increments successfully twice, the counter may match the number of **executed commands** while diverging from the number of **unique business events**. Always specify "what is being counted," not merely which INCR command to call.

### 3.3. One Atomic Counter vs. Multiple Atomic Counters

Suppose processing an order must increment both **orders:total** and **orders:day:2026-11-14**:

~~~text
INCR orders:total                  -> succeeded
[Application loses connection]
INCR orders:day:2026-11-14         -> not executed
~~~

Each individual increment is atomic, yet **there is no guarantee both commit together**. If an invariant spanning two counters must hold strictly, use a transaction/script within system-supported bounds, or persist canonical events and aggregate with reconciliation. If used solely for dashboards, eventual convergence may be acceptable provided numbers can be rebuilt.

## 4. Conditional Updates to Prevent Overselling Stock

Suppose an SKU has only 1 unit left. Two clients concurrently run:

~~~text
stock = GET(stock:sku-7)
if stock >= 1:
    DECR(stock:sku-7)
~~~

Both may read 1 and both decrement, producing -1. Even though DECR itself is atomic, the condition **stock ≥ 1** lives outside the database.

The design needs a logical operation like:

~~~text
CONDITIONAL_DECREMENT(key, amount):
    atomically check current >= amount
    if satisfied: write current - amount; return SUCCESS
    otherwise: leave unchanged; return INSUFFICIENT_STOCK
~~~

Condition and update must be evaluated within **the same atomic boundary**. This can be implemented via a database **conditional update** or a script/transaction with equivalent semantics.

### 4.1. Redis Lua: Checking and Deducting in One Execution

~~~lua
-- KEYS[1]: inventory key
-- ARGV[1]: quantity to reserve
local raw = redis.call('GET', KEYS[1])
if not raw then
    return -2 -- key does not exist
end

local stock = tonumber(raw)
local quantity = tonumber(ARGV[1])

if not stock or not quantity
   or quantity < 1
   or quantity ~= math.floor(quantity) then
    return -3 -- invalid data
end

if stock < quantity then
    return -1 -- insufficient stock
end

return redis.call('DECRBY', KEYS[1], quantity)
~~~

Redis executes the script without letting other commands interleave on the server, eliminating the **GET → check → DECR** race. Return codes in this example:

| Return Value | Meaning |
|---|---|
| Non-negative integer | Deduction succeeded; remaining stock. |
| **-1** | Insufficient stock. |
| **-2** | Key does not exist. |
| **-3** | Current value or input is invalid. |

This example assumes inventory is a non-negative integer within supported bounds and the application rejects huge/invalid quantities. In production, validate numeric ranges, arithmetic bounds, and retry policies; a script can still error if values exceed limits or another writer stores malformed data. Redis Lua is atomic in that **commands cannot interleave**, yet it provides **no general rollback** for writes performed before a runtime error inside the script.

This example modifies only **one key**. If a script touches multiple keys in Redis Cluster, all keys must satisfy the cluster's same-hash-slot routing rules.

### 4.2. DynamoDB: Attaching Conditions Directly to UpdateItem

DynamoDB supports **ConditionExpression** and **UpdateExpression** in a single **UpdateItem**. For a table with only partition key **pk** and item:

~~~json
{
  "pk": "SKU#sku-7",
  "available": 1
}
~~~

You can send the equivalent request:

~~~text
Key:
    pk = "SKU#sku-7"

UpdateExpression:
    SET #stock = #stock - :qty

ConditionExpression:
    attribute_exists(pk) AND #stock >= :qty

ExpressionAttributeNames:
    #stock = "available"

ExpressionAttributeValues:
    :qty = 1
~~~

DynamoDB evaluates the condition against the item and executes the update atomically if true. When two requests contend for the last unit requiring **available ≥ 1**, at most one succeeds in this scenario. The other receives an API conditional failure error instead of decrementing stock to -1.

Java example using AWS SDK for Java v2 with low-level **AttributeValue**:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemResponse;

public final class DynamoStock {
    private final DynamoDbClient client;
    private final String tableName;

    public DynamoStock(DynamoDbClient client, String tableName) {
        this.client = client;
        this.tableName = tableName;
    }

    public long reserve(String sku, long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        UpdateItemRequest request = UpdateItemRequest.builder()
            .tableName(tableName)
            .key(Map.of(
                "pk", AttributeValue.builder().s("SKU#" + sku).build()
            ))
            .updateExpression("SET #stock = #stock - :qty")
            .conditionExpression(
                "attribute_exists(pk) AND #stock >= :qty"
            )
            .expressionAttributeNames(Map.of(
                "#stock", "available"
            ))
            .expressionAttributeValues(Map.of(
                ":qty", AttributeValue.builder()
                    .n(Long.toString(quantity)).build()
            ))
            .returnValues(ReturnValue.ALL_NEW)
            .build();

        try {
            UpdateItemResponse response = client.updateItem(request);
            return Long.parseLong(
                response.attributes().get("available").n()
            );
        } catch (ConditionalCheckFailedException ex) {
            throw new IllegalStateException(
                "SKU not found or insufficient stock", ex
            );
        }
    }
}
~~~

This sample assumes the table has only **pk**. If the schema defines a sort key, the request must supply the full primary key; if attribute names, numeric types, or initial states differ, adjust the expressions accordingly. Both insufficient stock and missing items trigger a conditional failure here; the application can issue a follow-up read to disambiguate, though that read never replaces the atomic condition check.

**Important note:** this command only deducts stock in one item. It does not create an order in another item within the same transaction, does not provide idempotency by **orderId**, and a timeout can still leave the client uncertain whether the deduction happened.

## 5. Compare-and-Set (CAS) and Optimistic Locking

**Compare-and-set** expresses an update that succeeds only if the state has not changed since the client observed it:

~~~text
CAS(key, expectedValue, newValue):
    if currentValue == expectedValue:
        write newValue and return SUCCESS
    otherwise:
        do not write and return CONFLICT
~~~

Many systems implement this using a **version**, **ETag**, field predicate, or server-issued token. CAS works well when updates depend on previously read state without pessimistically locking every operation.

### 5.1. Example: Two Tabs Editing a Profile Concurrently

~~~json
{
  "pk": "USER#42",
  "displayName": "An",
  "city": "Ha Noi",
  "version": 7
}
~~~

Tabs A and B both read version 7. A edits the display name; B edits the city. If each tab unconditionally overwrites the entire item, B can accidentally revert A's name change.

Include the version in the update condition:

~~~text
SET displayName = "Binh",
    version = version + 1
WHERE pk = "USER#42" AND version = 7
~~~

In DynamoDB, this can be expressed as:

~~~text
UpdateExpression:
    SET #name = :newName, #version = #version + :one

ConditionExpression:
    attribute_exists(pk) AND #version = :expected

Values:
    :newName = "Binh"
    :one = 1
    :expected = 7
~~~

The winning write bumps version to 8. The client still expecting version 7 receives a **conflict**. The application can surface the conflict to the user, or re-read the new state and merge only **intentionally modified fields** if business rules allow. Never silently re-read and overwrite the entire item, as that can still cause lost updates on retry.

### 5.2. The ABA Problem

A CAS comparing only current payload equality can miss this sequence:

~~~text
A -> B -> A
~~~

Client 1 reads **A**. Another client changes **A → B → A**. When Client 1 compares against **A**, it does not notice two intermediate changes occurred. This is the **ABA problem**.

Adding a monotonically increasing version per mutation:

~~~text
(A, version 10) -> (B, version 11) -> (A, version 12)
~~~

A client still holding **expectedVersion = 10** receives a conflict even though the payload returned to A. Versions must be managed so they never wrap around or reset within the protected lifetime.

### 5.3. Redis WATCH and MULTI/EXEC

When a client needs to read, compute, and write back, Redis supports optimistic locking with **WATCH**:

~~~text
Client A: WATCH stock:sku-7
Client A: GET stock:sku-7       -> 2
Client A: computes newStock = 1
Client A: MULTI
Client A: SET stock:sku-7 1
Client A: EXEC
~~~

If the watched key changes between WATCH and EXEC, EXEC aborts the queued transaction per WATCH semantics; the client can re-read and retry with bounds. Note that WATCH is bound to a single connection and transaction lifecycle; execute it carefully through your driver, especially when using connection pools. TTL expiration, Redis Cluster, and Redis versions also affect behavior and must be verified.

**MULTI/EXEC** executes queued commands sequentially on the server, yet does not roll back already-executed writes if a command fails at runtime. Do not equate it with multi-row relational ACID transactions.

## 6. Create-If-Absent: Resolving Registration Races

An incorrect example:

~~~text
if GET username:mai == null:
    SET username:mai user-101
~~~

Two requests can both see null and both run SET, letting the later write overwrite the earlier owner.

Replace with atomic **create-if-absent**:

~~~redis
SET username:mai "user-101" NX
# Returns OK if key did not exist; does not write if key already exists

SET claim:worker:abc "worker-7" NX EX 60
# Claims the key if absent and sets a 60-second TTL simultaneously
~~~

DynamoDB can use **PutItem** with **ConditionExpression = attribute_not_exists(pk)** to insert only when the key is absent; MongoDB can rely on a unique index with insert/upsert operations and handle duplicate-key errors on contention.

**SET NX EX** is often used to acquire a temporary lease/lock. However, a TTL-based lease alone cannot protect external systems unconditionally: if a worker pauses for a long time, the lease expires, another worker acquires it, and the old worker wakes up and writes to another store. For critical resources, validate tokens/versions at the target resource using a **fencing token** or a protocol proven across real failure boundaries.

## 7. Retries: Atomic Does Not Mean Idempotent

A client increments a counter and hits a timeout:

~~~text
Client                  Database
   |  INCR views         |
   |-------------------->|
   |             5 -> 6  |
   |    response lost    X
   |<--------------------X
   | timeout             |
   |  INCR views again   |
   |-------------------->|
   |             6 -> 7  |
~~~

Both commands executed atomically, yet **one business intent** incremented twice. A timeout never proves the first command failed; the database may have committed while the ACK was lost.

| Property | Meaning in This Example |
|---|---|
| **Atomic** | Each INCR cannot be interleaved by other commands within the primitive's scope. |
| **Idempotent** | Re-issuing the same intent causes no further state change. INCR does **not** have this property. |
| **At-most-once effect** | One operationId produces at most one business side effect. Requires persisting identifiers and safe deduplication. |
| **At-least-once delivery** | Messages/requests may arrive multiple times; consumers must prevent duplicate effects when needed. |

### 7.1. Idempotency Key for Stock Reservations

~~~text
POST /reservations
Idempotency-Key: order-937

First call:
  if order-937 has not been processed:
    check and deduct inventory
    create/save reservation for order-937
    record outcome
  return reservationId

Subsequent calls with the same order-937:
  return the recorded outcome
  do not deduct inventory again
~~~

The check "has operationId been processed?" and the reservation mutation must sit within **the same atomic boundary** or use a sufficiently safe transactional/reconciliation protocol. The following logic is **unsafe** if each line is a separate operation:

~~~text
IF NOT EXISTS processed:order-937:
    DECR stock:sku-7
    SET processed:order-937 true
~~~

Two requests can both pass the check, or the process can crash between DECR and SET so a retry deducts twice. If multiple keys/items must be updated, check whether multi-item/document transactions are supported, or design a ledger, reservation state machine, and recovery mechanism. Idempotency tokens also need an appropriate retention window; expiring a token before an old retry arrives reopens the duplicate-execution window.

### 7.2. Handling Ambiguous Outcomes

For conditional updates, distinguish:

- **Condition failed:** the server confirmed the condition was false; typically a conflict or valid rejection—do not retry blindly forever.
- **Timeout/connection lost:** outcome unknown. Look up state by operationId or idempotency record before re-sending a non-idempotent mutation.
- **Pre-send failure:** safe to retry with bounded backoff/jitter if the operation permits.
- **CAS conflict:** re-read state and retry within limits, or surface the conflict to the caller. Never tight-loop infinite retries on a hot key.

If a CAS retry loop triggers external API calls such as charging a card or sending email, side effects can run multiple times. Isolate external side effects outside the retry loop or protect them with separate idempotency and state transitions.

## 8. TTLs and Windowed Counters

One naive way to count requests per minute:

~~~text
INCR rate:user-42
if count == 1:
    EXPIRE rate:user-42 60
~~~

If the application crashes between INCR and EXPIRE, the key can persist **without a TTL**, accumulating counts across windows indefinitely. Splitting increment and TTL setup into two calls leaves the pair non-atomic.

Use a Redis script to combine them:

~~~lua
-- KEYS[1]: window counter
-- ARGV[1]: TTL in seconds
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return count
~~~

This closes the crash gap between INCR and EXPIRE for keys managed by the script. However, if a key already exists with a value above 1 and **no TTL** from legacy data or another writer, the script will not repair it. Production systems can inspect TTLs and handle malformed keys per an explicit policy.

If rate limiting must decide **allow/deny before incrementing**, combine check and increment in one atomic operation:

~~~lua
-- KEYS[1]: user bucket in a fixed window
-- ARGV[1]: limit; ARGV[2]: window TTL (seconds)
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not limit or not ttl or limit < 1 or ttl < 1 then
    return redis.error_reply('invalid config')
end

local count = tonumber(redis.call('GET', KEYS[1]) or '0')
if not count then
    return redis.error_reply('counter not numeric')
end
if count >= limit then
    return 0 -- reject without incrementing
end

if count == 0 then
    redis.call('SET', KEYS[1], 1, 'EX', ttl)
else
    redis.call('INCR', KEYS[1])
end
return 1 -- allow
~~~

This implements a single-key **fixed-window limiter**, assuming no other actor mutates the key. Fixed windows permit bursts across window boundaries: requests at the end of minute N and start of minute N+1 can arrive back-to-back. Sliding-window or token-bucket algorithms carry different logic and trade-offs. If Redis backs a critical limiter, also evaluate replicas, failover, disconnects, and expiration lag.

## 9. Comparing NoSQL Systems and Operational Scopes

| System | Common Primitives | Boundaries and Caveats |
|---|---|---|
| **Redis** | INCR, DECR, SET NX/XX, HINCRBY, WATCH/MULTI/EXEC, Lua | Commands/scripts run on server per Redis guarantees; replicas are typically async; cluster enforces hash-slot rules for multi-key ops. |
| **DynamoDB** | UpdateItem with SET/ADD and ConditionExpression; conditional PutItem; transaction APIs | Update and condition on the same item are atomic; item is identified by full primary key. Strong/eventual reads and GSIs are separate concerns. |
| **MongoDB** | $inc, $set, findOneAndUpdate, filter by _id/version | Single-document updates are atomic; multi-document operations require transactions and appropriate write concerns. |
| **Cassandra** | Counter columns, UPDATE … IF using LWT | Counters and LWTs have different semantics; LWT incurs consensus overhead and specific partition scoping. |
| **Couchbase** | Counter operations, document CAS tokens | CAS prevents writes based on stale versions; durability and replica reads require separate configuration/verification. |

### 9.1. MongoDB: $inc and Predicates Within One Document

~~~javascript
// Increment view count on a single document.
db.pageViews.updateOne(
  { _id: "article-42" },
  { $inc: { views: 1 } },
  { upsert: true }
);

// Reserve two units if sufficient stock exists in the same document.
const result = db.inventory.updateOne(
  { _id: "sku-7", available: { $gte: 2 } },
  { $inc: { available: -2 } }
);

if (result.modifiedCount !== 1) {
  // Condition failed or SKU does not exist.
}
~~~

MongoDB evaluates the filter and applies the increment/decrement atomically under single-document write semantics. If two clients contend for the last unit on **the same document**, both cannot succeed when each requires `available ≥ 1`. Yet if creating an order in a separate document is also required, **updateOne** is not a multi-document transaction.

### 9.2. Cassandra: Counters Are Not LWTs

Cassandra offers a **counter** type with dedicated updates:

~~~sql
UPDATE article_views
SET views = views + 1
WHERE article_id = 42;
~~~

This assumes a schema defining `views` as a counter. Counters carry data restrictions and retry semantics that must be studied for your Cassandra version. If an update succeeds but the ACK is lost, retrying can double-count; never treat Cassandra counters as a sole financial ledger.

For state-conditioned mutations, **Lightweight Transactions (LWT)** use consensus and can be expressed as:

~~~sql
UPDATE orders
SET status = 'RESERVED'
WHERE order_id = 937
IF status = 'PENDING';
~~~

The application must inspect the **applied** flag and handle conflicts. LWTs carry different latency/cost profiles than ordinary writes and do not turn arbitrary multi-partition batches into general ACID transactions.

## 10. Hot Keys and Sharded Counters

A counter updated by every incoming request becomes a **hot key**:

~~~text
pageviews:total  <-  every INCR concentrates on one spot
~~~

Even if the database holds millions of keys, one key absorbing most traffic can saturate its owning node/shard. Symptoms include rising p99 latency, growing queues, and one hot node at high CPU while the rest of the cluster sits idle.

One strategy for analytics counters that tolerate eventual convergence is a **sharded counter**:

~~~text
pageviews:42:shard:0 = 100
pageviews:42:shard:1 = 96
pageviews:42:shard:2 = 121
pageviews:42:shard:3 = 83

Total read = SUM = 400
~~~

Distributing increments across shards relieves hot-spot contention, at the cost of:

- Having to read and sum multiple keys; no free point-in-time global snapshot.
- Lagging totals if periodic rollups are cached.
- Requiring clear counting rules across shard resizing, retries, recovery, or duplicate events.
- **Being unsuitable for strict global quota/inventory caps** without extra coordination, because each shard sees only its local subtotal.

Depending on requirements, you may choose buffering/batching, queues, time-bucketed aggregation, or other distributed designs. The rule is to distinguish **statistical counters** from **invariant-enforcing counters**.

## 11. Single-Key Atomicity Does Not Create Cross-Key Transactions

Suppose:

~~~text
account:A.balance = 100
account:B.balance = 0
~~~

Transferring 30 from A to B with two commands:

~~~text
DECRBY account:A.balance 30
INCRBY account:B.balance 30
~~~

Each command is atomic individually, yet crashing after the first command leaves the total balance short by 30. Re-running both commands deducts 30 twice. When data spans shards or services, you cannot assume a single-primary script or transaction covers everything.

Money transfers require **ledgers**, idempotency, transactions, or recoverable state-transition protocols with reconciliation. Likewise, decrementing **stock:sku-7** does not guarantee **order:937** was created. If an invariant spans two items, verify whether multi-item/document transactions are supported; otherwise design reservations, state machines, or sagas with compensating actions.

## 12. Replicas, Write Acknowledgements, and Failover

An atomic INCR on the primary may return success before replicas receive the update:

~~~text
T0  INCR executes on primary.
T1  Client receives ACK per write acknowledgement policy.
T2  Another client reads a lagging replica -> sees stale value.
T3  Replica applies update -> reads can see newer value.
~~~

If the primary fails around T1–T2, whether acknowledged writes survive depends on persistence, replication, failover, and ACK policies. Durability cannot be inferred from command atomicity alone.

Before adopting a primitive in production, clarify:

- **Read path:** reading from primary or replica; are read-your-writes or strong reads required?
- **Acknowledgement criteria:** does ACK mean executed in memory, written to journal, or replicated to N replicas?
- **Key scope:** single key, item, document, partition, or cross-shard?
- **Timeouts:** how can the application determine the true outcome when no response arrives?
- **Failover:** after leader election, do counters, versions, and idempotency records stay consistent?
- **TTL:** when a key expires and is later recreated, could version or identifier reuse break business logic?

These questions belong to the specific system's contract and cannot be answered from the "key–value" label alone.

## 13. Pre-Production Verification Scenarios

### 13.1. No Lost Counter Updates

Initialize a counter to 0, fire concurrent INCR requests, wait for deterministic outcomes, and read back with appropriate consistency. If **10,000** increments genuinely succeeded once each, expect 10,000. Any timed-out requests with unknown status must be classified and reconciled separately before concluding exact execution counts.

### 13.2. Contention for the Last Unit in Stock

Initialize `available = 1`, have **200** clients concurrently attempt to reserve 1. Expect at most one reservation to succeed and inventory never to go negative. Reconcile final stored state directly rather than checking HTTP status codes alone.

### 13.3. CAS Preventing Blind Overwrites

Two clients both read version 7 and submit distinct updates. One succeeds; the other receives a conflict or performs a controlled retry. Neither update silently overwrites the other.

### 13.4. Timeouts and Duplicate Requests

Let the server apply a mutation while dropping the response. The client retries with the same operationId. For balances or inventory, expect exactly one business effect. If an increment lacks idempotency protection, the test should expose the risk of double-counting.

### 13.5. TTLs and Key Recreation

Create a new key, verify the TTL is attached within the intended operation, and test both expiration and recreation. Also test a pre-existing key missing a TTL to verify detection and remediation.

### 13.6. Hot Keys and Failover

Drive concentrated traffic onto a single key, measuring p95/p99 latency, throughput, conflicts, queuing, and node/shard load. Inject primary failure or network partitions within your deployment model, then reconcile acknowledged writes against your chosen durability guarantees.

## 14. Solution Selection Table by Requirement

| Requirement | Starting Primitive | What Else Is Needed |
|---|---|---|
| View counter tolerating slight inaccuracy | Atomic increment | Retry rules, TTL, aggregation, hot-key handling. |
| Billable event counter (exactly once) | Increment tied to operationId / idempotent ledger | Auditing, timeout handling, durability. |
| Unique username registration | Create-if-absent | Key normalization, uniqueness, name lifecycle. |
| Profile update preventing lost updates | CAS/version | Conflict handling, field merging, ABA protection. |
| Prevent overselling inventory | Conditional decrement | Idempotency, order state, multi-item coordination. |
| Time-window rate limiting | Atomic check-and-increment + TTL | Window definition, boundary behavior, retries, failover. |
| Timed worker claim | Set-if-absent + TTL/token | Lease expiry and fencing at the protected resource. |
| Massive-scale view totals | Sharded/aggregated counter | Convergence lag and rebuild procedures. |
| Moving value between two keys | Transaction/ledger or suitable guaranteed protocol | Cross-key invariants, compensation, recovery, reconciliation. |

## 15. Workflow for Choosing a Primitive

~~~mermaid
flowchart TD
    A["Write down business invariant"] --> B{"Is invariant within one key/item?"}
    B -->|Yes| C{"Simple increment or write only?"}
    C -->|Yes| D["Atomic increment / single-key write"]
    C -->|No| E["Conditional update / CAS / server-side script"]
    B -->|No| F["Multi-key transaction or ledger/state machine"]
    D --> G["Idempotency and retry policy"]
    E --> G
    F --> G
    G --> H["TTL, consistency, ACK, and durability"]
    H --> I["Test contention, timeouts, hot keys, failover"]
~~~

A minimum implementation contract should answer:

1. **Invariant:** Counting per command execution or per unique business event? Non-negative constraint or informational metric?
2. **Keys:** One or multiple keys/items, and do keys share a shard/partition as required by the API?
3. **Primitive:** Increment, create-if-absent, CAS, conditional update, or transaction/script?
4. **Conflicts:** What does a failed condition return, and how does the client respond?
5. **Retries:** Is the operation idempotent, and how long are operationIds retained?
6. **TTL:** Can the key expire, reset, or be recreated? Who owns lifecycle management?
7. **Replicas/durability:** Which read consistency, ACK policy, and failover behavior truly satisfy requirements?
8. **Performance:** Are there hot keys, retry storms, CAS contention, or heavy consensus costs?
9. **Evidence:** Have contention, retries, timeouts, stale reads, and reconciliation been tested and measured?

## Conclusion

**Atomic increments** eliminate lost updates when multiple clients increment a value concurrently; **conditional updates** enforce invariants checked within the same atomic unit; **CAS/optimistic locking** prevents overwriting newer state based on stale reads. These are foundational primitives for key–value data design.

Each primitive has **its own scope, preconditions, and limits**. One atomic command does not become a multi-key transaction; a write ACK does not guarantee every replica serves fresh reads; and an atomic increment can still execute twice on client retries. Business correctness requires combining key boundaries, write conditions, idempotency, TTLs, consistency guarantees, and recovery into one verifiable contract.
