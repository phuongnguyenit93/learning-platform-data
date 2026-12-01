# Conditional Updates and the Atomicity of Compare-and-Write

## 1. The Problem: Checking Correctly Yet Still Writing Incorrectly

In NoSQL systems, multiple clients can access and modify the same record concurrently. A very common business requirement is:

> “Only update the data **if** a condition still holds **at the moment of the write**.”

For example:

- Deduct inventory only if enough stock remains.
- Create a username only if that username does not already exist.
- Update a profile only if no one else modified the version that was read.
- Transition an order from `PAID` to `SHIPPED`, never from `CANCELLED`.
- Renew a lease only if the caller is still the valid owner.
- Confirm a promo code only if usage has not exceeded its quota.
- Write a worker's result only if that process still holds the latest fencing token.

If an application reads data, checks the condition in memory, and sends a **separate** write command, another client can alter the state during the gap between those two steps.

This is a **race condition** of the *time-of-check to time-of-use (TOCTOU)* class.

### 1.1. Inventory Example: Only One Unit Left

Initial state:

```json
{
  "productId": "P100",
  "available": 1
}
```

Two customers A and B both try to buy one unit. Naive code:

```java
Inventory inventory = repository.findByProductId("P100");

if (inventory.getAvailable() >= 1) {
    inventory.setAvailable(inventory.getAvailable() - 1);
    repository.save(inventory);
    return "RESERVED";
}

return "OUT_OF_STOCK";
```

A possible timeline:

```text
                       Stock P100 = 1

Customer A                               Customer B
----------                               ----------
READ available=1
                                         READ available=1
Check 1 >= 1: true
                                         Check 1 >= 1: true
WRITE available=0
                                         WRITE available=0
Return "reserved"
                                         Return "reserved"

Outcome: Both customers are confirmed, even though only 1 unit existed.
```

Even though the final database value is `available=0` rather than `-1`, **the business invariant was violated**: the system confirmed two reservations for the same single unit of stock.

Adding another read right before writing does not fix this fundamentally, because another client can still write during the next gap.

### 1.2. The Condition Must Accompany the Write Operation

Instead of:

```text
READ
  |
  v
CHECK in application
  |
  v
WRITE
```

we need a database-protected operation:

```text
ATOMIC {
    CHECK available >= 1
    IF true:
        available = available - 1
}
```

If both A and B request it, at most one operation can succeed against `available=1` under the record's appropriate atomic semantics.

That is the foundation of **conditional updates**, **compare-and-set (CAS)**, and **optimistic concurrency control (OCC)**.

## 2. What Is a Conditional Update?

Conceptually, a conditional update takes the form:

\[
\operatorname{UpdateIf}(key,\ predicate,\ mutation)
\]

Where:

- `key`: the target object or set of objects within an appropriate atomic scope;
- `predicate`: the condition that must hold against the current state;
- `mutation`: the change to apply if the condition holds.

Example:

```text
key       = Inventory(P100)
predicate = available >= 1
mutation  = available := available - 1
```

Possible outcomes:

| Outcome | Meaning |
|---|---|
| `APPLIED` / matched | Condition held and the mutation was accepted per database guarantees |
| `NOT_APPLIED` / conflict | Condition failed or version changed |
| `TIMEOUT` / unknown | Client is unsure whether the operation committed |
| Validation / permission error | Request invalid or unauthorized; do not assume a conflict |

**Never lump timeouts and failed conditions into a single “not updated” outcome.** A timeout may occur after the database committed while the response was lost.

### 2.1. CAS: Compare-and-Swap / Compare-and-Set

A classic CAS operation:

\[
CAS(x, expected, newValue)
\]

means:

> If the current value of `x` still equals `expected`, replace it with `newValue`; otherwise, leave it unchanged and report failure.

Example:

```text
CAS(status, "PENDING", "PAID")
```

If the status has already become `CANCELLED`, CAS will not turn it into `PAID`.

In databases, CAS may compare:

- A field's value;
- A `version` or `etag`;
- Presence or absence of a record;
- A compound expression;
- An ownership token or generation.

Exact APIs differ widely across products. Some systems call it **conditional write**; others call it **lightweight transaction** or **precondition**.

### 2.2. Atomic Scope

The critical question is not just “does the database have CAS?” but:

> **Within what scope is CAS atomic, and where does the invariant live?**

For example:

- MongoDB guarantees write operations on **a single document** are atomic under its semantics.
- DynamoDB conditional writes apply to **a single item**; `TransactWriteItems` covers multi-item transactions within product limits.
- Redis can use a single atomic command or Lua script per server semantics, while considering cluster slots and durability.
- Cassandra LWT provides compare-and-set guarantees within supported scopes, with consensus protocol overhead.
- Firestore offers preconditions and transactions within its document/transaction model.
- Cosmos DB for NoSQL provides `_etag`/`If-Match` and transactional batches within a single partition key.

An atomic CAS on item A **does not automatically make an update to item B atomic with it**.

## 3. Atomicity of Compare-and-Write

### 3.1. “Check Then Write” and “Check-and-Write” Are Not the Same

Unsafe approach:

```text
GET K
if K.version == 7:
    PUT K with version 8
```

Two workers can both read v7 and both write v8 with different payloads. The check occurred **outside** the write operation.

Protected approach:

```text
UPDATE K
SET value = newValue, version = 8
WHERE version = 7
```

The database must ensure checking `version = 7` and writing occur as **one atomic operation within its guaranteed scope**. If the first worker advances to v8, the second worker expecting `7` must be rejected under that condition.

### 3.2. Linearization Point

You can visualize a successful conditional write as taking effect at a single logical instant between when the database receives the request and returns the response:

```text
Client A: |----- CAS request A ------|
                        ^
                  Linearization point

Client B:      |----- CAS request B ------|
                              ^
                    Applied or rejected based on
                    state at that instant
```

This is the mental model of **linearizability** for a single object when the system actually provides that guarantee. Not every NoSQL store or consistency setting provides linearizability across all operations, keys, and geographic regions.

Distinguish clearly:

- **Atomicity**: the operation is never observed as half-applied within its guaranteed scope.
- **Isolation**: rules governing how concurrent operations/transactions observe and interact with each other.
- **Linearizability**: outcomes can be ordered respecting the real-time order of completed operations.
- **Serializability**: transactions produce outcomes equivalent to some serial order, not necessarily real-time order.
- **Durability**: after commit, how data survives node/disk failures.

**An atomic conditional update does not by itself prove the whole system has serializable transactions or linearizable reads.**

### 3.3. Where Must the Condition Hold?

If an API reads from a potentially lagging replica and sends a CAS write to the leader, the condition evaluated at the leader may differ from what the client just read. That is normal:

```text
Read replica: version=7
Write authority: version=8

Client sends IF version=7
=> Conflict
```

The application must treat **the conditional write's outcome at the authority** as decisive, never treating the prior read as a promise.

## 4. Optimistic Concurrency Control Using Version

**Optimistic concurrency control (OCC)** lets clients read and prepare edits concurrently, committing only if the authoritative state has not changed unexpectedly.

### 4.1. Storing a `version` Field

A document:

```json
{
  "orderId": "O100",
  "status": "PENDING",
  "shippingAddress": "Address A",
  "version": 7
}
```

Clients A and B both read v7.

Client A edits the address; client B updates the status. If both replace the entire document without version protection, one client overwrites the other's change.

### 4.2. The OCC Flow

1. Read the object along with `version`.
2. Compute desired changes in the application.
3. Send a **conditional update** with `expectedVersion`.
4. If successful, increment `version`.
5. On conflict, re-read current state and decide whether to merge, retry, or report an error to the user.

```text
                      Order v7
                    /          \
                   /            \
              Client A         Client B
              reads v7         reads v7
                 |                |
        UPDATE IF version=7   UPDATE IF version=7
                 |                |
              succeeds         conflict
              Order v8         not written
```

### 4.3. Version Invariant

Under a convention incrementing version by one on each update:

\[
newVersion = expectedVersion + 1
\]

The condition must be bound to the write command:

\[
currentVersion = expectedVersion
\]

Never split:

```text
if current.version == expected:
    update(value)
    update(version)
```

into separate unprotected operations. If version increments only after writing content, another client can interleave and observe inconsistent state.

### 4.4. Integer Version or ETag?

Options include:

- Monotonically increasing integer `version`;
- Database-managed `_etag` or revision token;
- `_seq_no` + `_primary_term` in some search engines;
- Document store CAS tokens.

Integer versions are easy to inspect, though the application must maintain them properly across deletes/recreates. Storage-managed ETags/CAS tokens avoid manual increments, though you still must understand their scope and lifetime.

**Timestamps rarely make good versions.** Two writes can share a timestamp at the chosen clock resolution, clocks can skew, and timestamps do not encode transaction order. Use `updatedAt` as a CAS token only if the database and data model specifically guarantee safe comparison semantics.

## 5. Common Condition Patterns

### 5.1. Create-If-Absent

Create a record only if it does not yet exist:

```text
IF key does not exist:
    INSERT new item
ELSE:
    conflict
```

Good fits:

- Registering a unique username;
- Creating an idempotency record;
- Claiming a slot with a stable ID;
- Creating a once-only job per business key.

Never replace this with **GET then PUT**, because two requests can both observe the key absent.

### 5.2. Update-If-Version

```text
IF current.version == 7:
    UPDATE content, version := 8
```

Fits form editing, multi-user workflows, and preventing lost updates.

### 5.3. Update-If-State

```text
IF status == "PAID":
    status := "SHIPPED"
```

Fits business state machines. Invalid transitions such as `CANCELLED` to `SHIPPED` are rejected right at the write.

### 5.4. Update-If-Capacity

```text
IF available >= quantity:
    available := available - quantity
```

Fits stock counters, single-counter quotas, and sufficient-balance/points checks.

### 5.5. Delete-If-Owner

```text
IF lockOwner == callerId:
    DELETE lease
```

Prevents an expired worker from deleting a lock/lease already acquired by another worker. Still consider **fencing tokens** when resources outside the database are affected.

### 5.6. Conditional Upsert

Some APIs support “update if exists, otherwise create” paired with conditions. However, condition semantics when the record is absent must be explicitly clear; enabling `upsert=true` without a unique index or stable key can create duplicate records under contention.

## 6. Lost Updates: A Bug CAS Solves Very Well

A profile stores:

```json
{
  "userId": "U42",
  "displayName": "An",
  "language": "vi",
  "version": 3
}
```

Client A wants to change `displayName`; client B wants to change `language`. If both load the full v3 document and send full-document replacements:

```text
A reads {name: An, language: vi}
B reads {name: An, language: vi}

A writes {name: Anh, language: vi}
B writes {name: An,  language: en}

Result: B inadvertently restores name=An; A's change is lost.
```

**Lost update** is a classic concurrency race.

### 6.1. Protecting with Version

Both send `IF version=3`; only one succeeds. The other receives a conflict and can:

- Reload the latest data;
- Send only the field it actually modified;
- Merge deterministically;
- Ask the user to review the newer changes.

### 6.2. You Do Not Always Need OCC for Independent Fields

If the database supports **atomic partial updates** per field, two clients editing disjoint fields may not overwrite each other—for example, `$set` targeting only the modified field in MongoDB.

However, if an invariant couples both fields, or the UI submits the entire form state, OCC remains useful to catch unexpected concurrent edits.

**Concurrency optimization must never override business requirements.** Some workflows allow disjoint updates concurrently, while others require users to review the full object whenever anything changed.

## 7. Updating Counters: Atomic Increment vs. Read–Modify–Write

### 7.1. Race in Application-Side Addition

Suppose `views=100`, and two clients both increment by one:

```text
A GET views=100
B GET views=100
A SET views=101
B SET views=101
```

Expected value is 102, yet final value is 101.

### 7.2. Atomic Increment

An atomic database command:

```text
INCREMENT views BY 1
```

allows both increments to apply without lost updates:

```text
100 -> 101 -> 102
```

MongoDB example:

```javascript
db.articles.updateOne(
  { articleId: "A100" },
  { $inc: { views: 1 } }
);
```

Redis example:

```redis
INCR views:A100
```

These operations have atomic semantics within the key/document scope supported by the engine.

### 7.3. Yet Increments Do Not Enforce Limits Automatically

Repeated `INCR` commands can push usage past a quota. If the rule is:

> “Increment `used` only if `used < quota`.”

then both check and update must occur in a single guarded operation:

```text
ATOMIC {
    IF used < quota:
        used := used + 1
    ELSE:
        reject
}
```

If `quota` and `used` reside in **two separate items**, single-item CAS does not make updating both atomic; reconsider the data model or use a suitable transaction.

## 8. DynamoDB: `ConditionExpression` and Conditional Writes

Amazon DynamoDB provides **conditional writes** via `ConditionExpression` on operations such as `PutItem`, `UpdateItem`, and `DeleteItem`.

A design question to ask up front: **does the protected invariant reside inside the same item as the condition?**

### 8.1. Create an Item If Absent

Suppose a table has partition key `PK`, storing a normalized username as the key:

```json
{
  "PK": "USERNAME#an.nguyen",
  "userId": "U42",
  "createdAt": "2026-11-14T08:00:00Z"
}
```

To prevent two requests from claiming the same username:

```json
{
  "TableName": "UsernameClaims",
  "Item": {
    "PK": {"S": "USERNAME#an.nguyen"},
    "userId": {"S": "U42"}
  },
  "ConditionExpression": "attribute_not_exists(PK)"
}
```

This shows the low-level API payload shape illustrating **`PutItem` only when an item with that key does not yet exist**.

Two requests with the same `PK` are mutually exclusive under conditional write semantics. One can succeed; the other receives a conditional check failure.

**Never replace this with**:

```text
GetItem PK
if not found:
    PutItem PK
```

because both callers can read “not found.”

### 8.2. Inventory: Deduct Only If Sufficient

Suppose an item is:

```json
{
  "PK": "PRODUCT#P100",
  "available": 5,
  "version": 7
}
```

Reserve 2 units only when at least 2 are available:

```json
{
  "TableName": "Inventory",
  "Key": {
    "PK": {"S": "PRODUCT#P100"}
  },
  "UpdateExpression": "SET #a = #a - :q, #v = #v + :one",
  "ConditionExpression": "attribute_exists(PK) AND #a >= :q",
  "ExpressionAttributeNames": {
    "#a": "available",
    "#v": "version"
  },
  "ExpressionAttributeValues": {
    ":q": {"N": "2"},
    ":one": {"N": "1"}
  },
  "ReturnValues": "ALL_NEW"
}
```

Here checking `available >= 2` and subtracting `2` happen inside **one conditional `UpdateItem`**. Incrementing `version + 1` is also part of that item mutation.

Depending on requirements, you can add `#v = :expectedVersion` to `ConditionExpression` to guard stock and block concurrent edits at once:

```text
attribute_exists(PK)
AND #a >= :q
AND #v = :expected
```

Adding OCC increases conflict likelihood; add the version condition only when the whole operation depends on the snapshot the caller read.

### 8.3. Distinguish Condition Failures from Other Errors

When the condition fails, DynamoDB returns `ConditionalCheckFailedException` per the SDK. That normally signals the write was rejected because the predicate failed.

Network errors, timeouts, and internal errors **must never be lumped into “out of stock.”** The request might have committed before the connection dropped.

### 8.4. Java with AWS SDK for Java v2

Illustrative example of a conditional inventory deduction:

```java
import java.util.Map;

import software.amazon.awssdk.core.exception.SdkException;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;

public final class InventoryRepository {
    private final DynamoDbClient dynamoDb;

    public InventoryRepository(DynamoDbClient dynamoDb) {
        this.dynamoDb = dynamoDb;
    }

    public boolean reserve(String productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        UpdateItemRequest request = UpdateItemRequest.builder()
                .tableName("Inventory")
                .key(Map.of(
                        "PK", AttributeValue.fromS("PRODUCT#" + productId)
                ))
                .updateExpression("SET #a = #a - :q")
                .conditionExpression(
                        "attribute_exists(PK) AND #a >= :q")
                .expressionAttributeNames(Map.of(
                        "#a", "available"
                ))
                .expressionAttributeValues(Map.of(
                        ":q", AttributeValue.fromN(
                                Integer.toString(quantity))
                ))
                .build();

        try {
            dynamoDb.updateItem(request);
            return true;
        } catch (ConditionalCheckFailedException conflict) {
            return false; // Insufficient stock or item does not exist.
        }
        // Other SdkExceptions propagate:
        // do not assume the operation failed to commit.
    }
}
```

This shows only **the stock-update piece**. A complete ordering workflow also needs idempotency, reservation/order state persistence, rollback/compensation, or transactions as designed.

### 8.5. Conditional Writes Do Not Automatically Join Order + Inventory

If the system updates inventory successfully and then fails to create the order:

```text
Inventory(P100): available 5 -> 3    OK
Order(O100): CREATE                  FAIL
```

inventory and order diverge. A conditional update on inventory protects **only one item**. If both operations must commit together, evaluate `TransactWriteItems` within DynamoDB's item/size/scope limits, or build a reliable reservation/compensation workflow.

### 8.6. Global Tables and Multi-Region Writes

Conditional writes are evaluated where the request is processed under DynamoDB's model. In multi-Region architectures with independent replication and conflict-resolution mechanics, **never assume two independent conditional writes in two Regions enforce a single global invariant**.

Depending on the Global Tables version/configuration and chosen consistency, verify multi-Region semantics and ownership strategy. If usernames or slots must be globally unique, route writes to a single authority or use an appropriate global coordination mechanism rather than relying on two independent `attribute_not_exists` checks.

## 9. MongoDB: Single-Document Updates with Atomic Filters

MongoDB supports updating documents with `updateOne()` or `findOneAndUpdate()`. Matching the document against the filter and applying the mutation to **that document** executes atomically at single-document scope.

### 9.1. Conditional State Transition

Initial document:

```json
{
  "_id": "O100",
  "status": "PAID",
  "version": 7
}
```

Transition to `SHIPPED` only if status is still `PAID`:

```javascript
const result = db.orders.updateOne(
  {
    _id: "O100",
    status: "PAID"
  },
  {
    $set: {
      status: "SHIPPED"
    },
    $inc: {
      version: 1
    }
  }
);

if (result.matchedCount === 0) {
  // No document matched the condition:
  // status may have changed or the order does not exist.
}
```

If another client changed the status first, the `status: "PAID"` filter no longer matches and the mutation is not applied.

Never assume `matchedCount=0` always means the order was cancelled; to distinguish missing, already shipped, or cancelled states, read the current state as required by the API.

### 9.2. Version-Based OCC

```javascript
const expectedVersion = 7;

const result = db.orders.updateOne(
  {
    _id: "O100",
    version: expectedVersion
  },
  {
    $set: {
      shippingAddress: "Address B"
    },
    $inc: {
      version: 1
    }
  }
);

if (result.matchedCount === 0) {
  throw new Error("VERSION_CONFLICT");
}
```

Content and version change together in one document mutation. If two callers both send `expectedVersion = 7`, only the first applied write matches the condition under MongoDB's single-document semantics.

### 9.3. Conditional Atomic Decrement

```javascript
const result = db.inventory.updateOne(
  {
    _id: "P100",
    available: { $gte: 2 }
  },
  {
    $inc: {
      available: -2
    }
  }
);

if (result.matchedCount === 0) {
  // Insufficient quantity or item does not exist.
}
```

This is generally much cleaner than calling `findOne`, computing in JavaScript, and issuing `$set`.

### 9.4. Returning Old/New Document with `findOneAndUpdate`

An API may need the post-update state:

```javascript
const updated = db.orders.findOneAndUpdate(
  {
    _id: "O100",
    version: 7
  },
  {
    $set: { status: "SHIPPED" },
    $inc: { version: 1 }
  },
  {
    returnDocument: "after"
  }
);
```

Return option syntax can vary across MongoDB shell/driver versions. The core idea: the database evaluates filter and update on the document and returns the chosen state. There is no need for a separate read just to fetch the new version number when the API returns it directly.

### 9.5. Unique Indexes Are Still Required for Creation

Suppose an application checks whether an email exists:

```javascript
const existing = db.users.findOne({
  normalizedEmail: "an@example.com"
});

if (!existing) {
  db.users.insertOne({
    normalizedEmail: "an@example.com"
  });
}
```

Two requests can both see “not found.” To enforce collection-wide uniqueness, create a **unique index** matching the data rule:

```javascript
db.users.createIndex(
  { normalizedEmail: 1 },
  { unique: true }
);
```

A unique index prevents two documents from holding the same indexed key value per its semantics, rejecting duplicate inserts.

Points to check:

- Emails must be normalized consistently.
- Collation and case sensitivity must match the contract.
- Null/missing fields, partial unique indexes, and compound keys have specific semantics.
- In sharded collections, unique indexes have restrictions tied to shard keys and product versions.

Do not assume `upsert: true` creates uniqueness on a field unless conditions and indexes actually enforce it.

### 9.6. Multi-Document Transactions When Invariants Span Documents

MongoDB supports multi-document transactions in supported topologies/versions. Still, avoid multi-document transactions when the invariant fits cleanly inside one document using an atomic conditional update.

When a workflow updates multiple documents, evaluate transaction semantics, retries, performance, and system limits. A conditional update on one document does not imply atomicity across two separate collections.

## 10. Cassandra: Lightweight Transactions and `IF` Syntax

Cassandra normally builds writes around replicated mutations and timestamps. When **compare-and-set** is needed, Cassandra provides **Lightweight Transactions (LWT)** using predicates like `IF NOT EXISTS` or `IF column = value` within supported CQL cases.

### 10.1. Create-If-Absent

Example username-claim table:

```sql
CREATE TABLE usernames (
    normalized_username text PRIMARY KEY,
    user_id text,
    created_at timestamp
);
```

Insert only if the key is unclaimed:

```sql
INSERT INTO usernames (
    normalized_username, user_id, created_at
)
VALUES (
    'an.nguyen', 'U42', toTimestamp(now())
)
IF NOT EXISTS;
```

Cassandra returns a result containing the `[applied]` column:

```text
[applied] | ...
----------+----
true      | ...
```

If a row with that key already exists, `[applied] = false`; Cassandra may also return current row values per statement and driver semantics.

### 10.2. Conditional Update by Version

```sql
CREATE TABLE orders_by_id (
    order_id text PRIMARY KEY,
    status text,
    version bigint
);
```

Suppose `O100` currently has `status='PAID', version=7`:

```sql
UPDATE orders_by_id
SET status = 'SHIPPED',
    version = 8
WHERE order_id = 'O100'
IF version = 7 AND status = 'PAID';
```

If the condition is not met, the mutation is not applied. With LWT, do not assume you can string multiple ordinary statements together and treat them as one CAS.

### 10.3. LWT Uses Consensus Coordination

LWT in Cassandra is significantly costlier than regular writes because it coordinates via a Paxos-style consensus protocol within its supported scope. Also consider:

- Latency and multiple round trips between replicas;
- `SERIAL` / `LOCAL_SERIAL` serial consistency by topology;
- Regular consistency level for the mutation phase;
- Contention on the same partition;
- Timeouts and unknown commit outcomes;
- Restrictions when combined with statements/batches.

Do not sprinkle `IF` onto every row just to feel “safer” if the workload does not need CAS.

### 10.4. Contention Example on the Same Partition

Two clients:

```text
A: UPDATE order O100 IF version=7 -> v8, status=SHIPPED
B: UPDATE order O100 IF version=7 -> v8, status=CANCELLED
```

At most one transition should apply when both compete on the exact same expected version, under LWT guarantees and matching consistency settings.

Yet that **does not** create a transaction across other denormalized tables:

```text
orders_by_id(O100)              -> SHIPPED
orders_by_customer_month(O100)  -> PAID
orders_by_seller_status(O100)   -> PAID
```

Updating remaining tables via fan-out/events is a **multi-table** sync flow that can exhibit lag. LWT on the source table protects only the invariant where it is applied.

### 10.5. `IF NOT EXISTS` Does Not Make Multi-Table Batches ACID

A common mistake is assuming `BEGIN BATCH ... APPLY BATCH` across multiple writes turns the whole workflow into a relational-grade ACID transaction. Cassandra batches have their own semantics and limits; never treat them as a generic way to bind multi-partition or multi-table updates.

When an invariant spans multiple objects, consider reshaping aggregates/schemas, using a dedicated authority, or choosing a system with suitable transaction guarantees.

### 10.6. CAS in Cassandra Can Degrade on Hot Partitions

If thousands of workers update one counter/claim in a single partition via LWT, throughput can drop sharply because every request contends on the same state.

Mitigations may include:

- Partitioning workloads by business key;
- Reducing CAS frequency;
- Serializing updates per key in a queue;
- Sharded reservations/counters with compensating invariants;
- Application-level batching where appropriate;
- Avoiding LWT on updates that do not require conditions.

Never use regular-write throughput numbers to forecast LWT throughput.

## 11. Redis: Atomic Commands, Lua, and `WATCH/MULTI/EXEC`

Redis executes individual commands with command-level atomicity in the server's execution model. However, a sequence:

```text
GET inventory:P100
if >= 2:
    DECRBY inventory:P100 2
```

**is not** an atomic check-and-write because another client can interleave between the two commands.

### 11.1. `SET NX` for Create-If-Absent

```redis
SET username:an.nguyen U42 NX
```

`NX` writes only if the key does not exist. You can add an expiration for a temporary claim:

```redis
SET claim:P100:slot1 worker-A NX PX 30000
```

This creates a claim with a TTL in Redis. Still, a Redis claim **does not automatically guarantee permanent ownership or durable uniqueness** across all failover and replication scenarios. When coordinating critical resources, evaluate the deployment architecture carefully.

### 11.2. Atomic Inventory Deduction with Lua

In Redis, a Lua script can check quantity and deduct in a single atomic execution under server semantics:

```lua
-- KEYS[1] = "inventory:P100"
-- ARGV[1] = quantity to deduct

local current = tonumber(redis.call("GET", KEYS[1]))
local requested = tonumber(ARGV[1])

if not current or not requested or requested <= 0 then
    return -1
end

if current < requested then
    return 0
end

redis.call("DECRBY", KEYS[1], requested)
return 1
```

Illustrative return codes:

- `1`: deducted successfully;
- `0`: insufficient stock;
- `-1`: invalid input or state.

Because the check and `DECRBY` execute inside the same server-side script, two clients cannot interleave other Redis commands between these steps under supported script execution semantics.

**Watch out for:**

- Never write long/blocking scripts; slow scripts stall all clients.
- In Redis Cluster, multi-key script access faces key-slot constraints; pass keys properly via `KEYS`.
- Atomic execution does not mean full transaction rollback if a script performs writes and then errors later.
- Redis durability, replication, and failover have their own guarantees; a script atomic on one node is not a multi-region transaction.

### 11.3. `WATCH/MULTI/EXEC` for Optimistic Transactions

Another approach:

```text
WATCH inventory:P100
GET inventory:P100
If sufficient stock:
    MULTI
    DECRBY inventory:P100 2
    EXEC
```

If the watched key is modified between `WATCH` and `EXEC` under Redis semantics, the transaction aborts (e.g., `EXEC` returns nil/null depending on client).

The application must:

1. Detect whether `EXEC` succeeded or aborted.
2. On abort, re-read state and recompute conditions.
3. Bound retries/backoff under multi-client contention.
4. Never trigger external side effects before knowing the transaction succeeded.

`WATCH` provides Redis-layer optimistic concurrency, unlike an unprotected client read followed by write.

### 11.4. Releasing a Lock Must Verify the Owner

Unsafe snippet:

```redis
DEL lock:resource:R1
```

If worker A acquires the lock, its TTL expires, worker B acquires a new lock, and worker A runs `DEL` late, A deletes B's lock.

Release only under the condition “the owner value is still my token.” A Lua script can compare and delete:

```lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
```

This guards against **accidentally deleting someone else's lock** in Redis, yet it does not stop worker A from writing to another database after A's lock expired. That is why **fencing tokens** matter when locks protect resources external to Redis.

## 12. Azure Cosmos DB for NoSQL: ETag and `If-Match`

In Azure Cosmos DB for NoSQL, items carry metadata such as `_etag` to support **optimistic concurrency**. A client reads an item, captures its ETag, and writes conditioned on that ETag still matching.

### 12.1. Sample Item

```json
{
  "id": "O100",
  "tenantId": "T1",
  "status": "PAID",
  "_etag": "\"some-etag-token\""
}
```

ETags are service-managed tokens, not fields for the application to increment manually. The value above is illustrative.

### 12.2. `If-Match` Flow

```text
Client A                           Cosmos DB
--------                           ---------
READ O100 ------------------------>
        <------------------------- item + ETag e7
Compute change
REPLACE O100 If-Match=e7 -------->
        <------------------------- success, ETag e8
```

If client B modifies `O100` and changes the ETag before A's request arrives, the `If-Match` write with `e7` is rejected with **HTTP 412 Precondition Failed** per the API.

### 12.3. Why Avoid Unconditional Replaces?

If you read v7 and send a full replacement without an ETag precondition, the application can overwrite someone else's edit—especially when intending to change one field while the SDK replaces the whole item.

ETag-based OCC detects **lost updates**.

### 12.4. Transactional Batch Within a Partition

Cosmos DB for NoSQL supports transactional batches within **the same logical partition key** subject to service limits, grouping operations that require atomicity.

However, an ETag-guarded update on item A and a separate write on item B do not automatically commit together. Use a transactional batch/transaction when items share a supported scope, or another workflow when they sit in different partitions.

### 12.5. Multi-Region and Conflict Resolution

When multi-region writes are enabled, check the container's conflict-resolution rules and consistency model. An ETag precondition in one region **does not prove a global invariant holds across independent writable regions**.

For strict uniqueness requirements, verify the guarantees and scope of your exact configuration rather than extrapolating from a single-region demo.

## 13. Cloud Firestore: Preconditions and Transactions

Cloud Firestore supports transactions and document-state preconditions such as existence or update time, depending on SDK/API.

### 13.1. Read-Then-Update Transaction

Server-side SDK transaction pattern:

```javascript
// Illustrative example using an initialized Firestore Admin SDK db instance.
const inventoryRef = db.collection("inventory").doc("P100");

const reserved = await db.runTransaction(async (tx) => {
  const snapshot = await tx.get(inventoryRef);

  if (!snapshot.exists) {
    return false;
  }

  const available = snapshot.get("available");

  if (typeof available !== "number" || available < 2) {
    return false;
  }

  tx.update(inventoryRef, {
    available: available - 2
  });

  return true;
});
```

Transaction APIs may **re-run the callback** upon conflict depending on SDK and settings. Therefore, keep callbacks pure—never send emails, charge payments, or call external APIs on every attempt.

### 13.2. Why Is a Transaction Different from Reading Outside and Updating?

Reads and decisions occur inside Firestore's transaction. The database and SDK coordinate to detect concurrent changes and commit under transaction guarantees, rather than the application checking in one request and writing unconditionally in another.

Rules on read-before-write ordering, duration/size limits, retries, and contention depend on the API and product.

### 13.3. Update-Time Preconditions

If you only need to confirm a document has not changed since it was read, supported APIs provide preconditions based on `updateTime`.

Idea:

```text
read DOC -> updateTime=t1
update DOC IF updateTime=t1
=> success or precondition failure
```

An existence precondition `exists=false` is likewise useful for create-if-absent per the API.

### 13.4. Do Not Mix External Side Effects into Transactions Expecting Exactly-Once

Bad code example:

```javascript
await db.runTransaction(async (tx) => {
  const snapshot = await tx.get(orderRef);

  // Bad design: sending email inside a retryable callback!
  await sendConfirmationEmail();

  tx.update(orderRef, {
    status: "PAID"
  });
});
```

Because the callback can retry or the transaction can abort, emails may be sent even if the database write never commits—or sent multiple times.

A sounder approach is committing state and an outbox/event atomically, then processing external side effects asynchronously and idempotently.

## 14. Couchbase CAS and Elasticsearch Concurrency Tokens

Not every system relies on an application-managed `version` field.

### 14.1. Couchbase CAS

Couchbase returns a **CAS value** on document reads. On update, the client sends back that CAS token to say “replace only if the document is still the version I read.”

Pseudocode:

```text
result = collection.get("product::P100")
currentDocument = result.content
casToken = result.cas

newDocument = modify(currentDocument)

collection.replace(
    "product::P100",
    newDocument,
    cas = casToken
)
```

If another writer modified the document, `replace` fails with a CAS mismatch. Exact syntax and exception classes depend on the SDK; this is pseudocode.

### 14.2. Elasticsearch / OpenSearch

In Elasticsearch, documents carry `_seq_no` and `_primary_term` metadata for optimistic concurrency. Clients can pass `if_seq_no` and `if_primary_term` preconditions on writes in supported APIs.

Idea:

```text
GET document:
    _seq_no = 42
    _primary_term = 3

UPDATE with:
    if_seq_no = 42
    if_primary_term = 3
```

If the document changed or the primary term no longer matches, the write fails with a conflict instead of overwriting blindly.

This is document/index-level concurrency control. It does not turn a search engine into a multi-document transactional store for financial ledgers.

### 14.3. ETag / CAS Tokens Can Be Opaque

Never parse a CAS/ETag as a business version number unless the product guarantees that structure. Store and pass back **the token verbatim** within its valid lifetime and context.

## 15. Comparing NoSQL Systems by Scope and Cost

| System | Typical Mechanism | Scope to Understand | Cost / Caveats |
|---|---|---|---|
| DynamoDB | `ConditionExpression` on Put/Update/Delete | Item; multi-item transactions via dedicated API | Conflicts, capacity, global table semantics |
| MongoDB | Atomic filter and update | Single document; separate multi-document transactions | Unique indexes, upsert races, transaction retries |
| Cassandra | `IF NOT EXISTS`, `IF ...` (LWT) | Condition within supported CQL/LWT scope | Paxos coordination, hot partitions, serial consistency |
| Redis | `SET NX`, Lua, `WATCH/MULTI/EXEC` | Key(s) per server/cluster semantics | Atomic execution != durability; external side effects |
| Cosmos DB for NoSQL | `_etag` + `If-Match`, transactional batch | Item; batch within logical partition | ETag conflicts, RUs, multi-region setup |
| Firestore | Transactions and document preconditions | Document(s) in transaction within limits | Callback retries, contention, cost |
| Couchbase | CAS token on replace/update | Document | CAS mismatches, SDK/version semantics |
| Elasticsearch | `if_seq_no` + `if_primary_term` | Single document/index write | Does not replace source transactions; visibility/indexing |

Never declare “which system is strongest” solely from whether CAS exists. Ask about **the actual invariants**, latency, write load, partitioning, and multi-region needs.

## 16. Single-Record Atomicity vs. Multi-Record Transactions

### 16.1. An Invariant Contained in One Item

Suppose:

```json
{
  "productId": "P100",
  "available": 5,
  "reserved": 2
}
```

If the invariant is solely `available >= 0`, a conditional decrement on that item can suffice to guard inventory deduction.

### 16.2. An Invariant Spanning Two Items

Suppose:

```text
Account A: balance = 100
Account B: balance = 100
```

Transferring 30 units from A to B requires:

1. Deducting 30 from A;
2. Adding 30 to B;
3. Never losing money, duplicating money, or exposing half-committed states outside contract.

A successful CAS on A **does not guarantee** B was credited. If atomicity across both items is required, you need an appropriate transaction or a ledger/reservation/saga workflow with a different invariant model.

### 16.3. “Merge Aggregates for Atomicity” Has Limits

A classic NoSQL pattern is placing fields that must change atomically inside **the same document/item**.

For example, order status and totals belong in the order document. Yet not everything should be crammed into one giant document:

- Item/document size limits;
- Hot keys under concurrent writes;
- Write amplification;
- Unnecessary OCC conflicts;
- Cost of loading the whole aggregate;
- Hardships scaling partitions.

Choose aggregate boundaries around **the invariants that must be protected**, not merely to avoid all transactions.

### 16.4. Write Skew: Two CAS Operations Both Succeed Yet Break the Overall Invariant

Suppose the rule is:

> “At least one doctor must always be on call during a shift.”

Two documents:

```json
{"doctorId": "D1", "onCall": true, "version": 5}
{"doctorId": "D2", "onCall": true, "version": 8}
```

D1 reads that D2 is on call and decides to go off duty. D2 reads that D1 is on call and decides to go off duty. Each performs CAS on **its own document**:

```text
D1 CAS D1.onCall true -> false: succeeds
D2 CAS D2.onCall true -> false: succeeds
```

Each CAS succeeded, yet **zero doctors remain on call**. This is **write skew**: the invariant spans **a set of multiple records** and is not protected by local per-record CAS.

Solutions may include:

- Moving shift state into one shared aggregate guarded by CAS;
- Strong enough transactions/isolation inspecting and writing the record set;
- An authoritative ownership token/slot;
- A centralized reservation/decision authority.

The key is **identifying the invariant's true scope before picking a technique**.

## 17. Conditional Create and Business Key Uniqueness

### 17.1. Checking Unique Names/Emails Requires an Authority

A system might store:

```text
users_by_id[U42] = { email: "an@example.com" }
users_by_email["an@example.com"] = U42
```

If emails must be unique, `users_by_email` can act as a **unique claim table** keyed by normalized email using conditional create.

Flow:

~~~text
Normalize email
       |
       v
Conditional create claim(email -> userId)
       |
       +--> conflict -> email already claimed
       |
       v
Create user document
       |
       v
Mark claim committed / complete workflow
~~~

Issue: the claim succeeds, then creating the user fails. Because the claim and user records are two separate objects, you need a transaction if supported, or workflow states with recovery/timeout/compensation.

### 17.2. Normalize Keys Before CAS

The strings:

```text
An@Example.com
an@example.com
an@example.com␠
```

may or may not be treated by the application as the same email per policy; normalization rules must be explicit. Running CAS on three unnormalized keys will not prevent semantic business duplicates.

Similarly:

- Usernames may need Unicode normalization.
- Phone numbers need canonical international formatting per policy.
- Voucher codes have case-sensitivity rules.
- Slugs can collide when stripping diacritics.

The database protects only **the key string supplied**, without automatically understanding business equivalence.

### 17.3. Global Uniqueness and Sharding

A unique index or conditional put on a partition key protects a specific scope. In sharded or multi-Region setups, clarify:

- Is uniqueness scoped per tenant or globally?
- Does a single authority own each normalized key?
- Is the shard key compatible with unique constraints?
- Can multiple Regions write independently?
- Are conflicts reconciled post-replication or rejected immediately?

Simply checking “username not seen yet” independently in each Region **does not create global uniqueness**.

## 18. The ABA Problem: A Value Returns to Its Previous State

Suppose a client reads:

```text
status = FREE
```

While the client prepares its CAS, two other operations occur:

```text
FREE -> HELD -> FREE
```

The client checks only `status == FREE` and sees the condition still matches, even though the record went through an intervening lifecycle. This is the **ABA problem**.

### 18.1. Why Does ABA Matter?

In some problems, if status returned to `FREE`, proceeding is fine. In leases, ownership, or workflows, a value returning to its old state **does not mean external context stayed unchanged**.

For example:

- A slot was held by booking B1 and then released.
- A stale worker carries computations from before B1.
- The slot returns to `FREE`, so the stale worker's CAS on `FREE` succeeds and writes stale data.

### 18.2. Prevent ABA with Version / Generation

Instead of comparing only:

```text
status = FREE
```

compare both:

```text
status = FREE
AND version = 12
```

Lifecycle:

```text
FREE v12 -> HELD v13 -> FREE v14
```

The stale worker expecting `version = 12` is rejected at `FREE v14`.

A dedicated **generation** helps when a business key can be reused after delete/recreate, preventing old-generation operations from touching a new entity even with the same key name.

### 18.3. Versions Must Advance Durably and Have Clear Scope

If a record is hard-deleted and recreated with `version=0`, an old `expectedVersion=0` token can become valid out of context. You may need:

- Non-reusable generation IDs;
- Tombstones / version markers;
- Fresh entity IDs;
- Authority-issued fencing tokens;
- Appropriate history/ledger data.

This is especially important for locks, reservations, and resources that can be “released and re-allocated.”

## 19. Leases and Distributed Locks: CAS Alone Cannot Stop a Stale Worker

Suppose worker A acquires a job lock with a 30-second TTL:

```text
T0: A acquires lock, starts processing.
T1: A pauses for 60 seconds.
T2: A's lock expires.
T3: B acquires a fresh lock.
T4: A wakes up and writes stale results.
```

Even when Redis `SET NX PX` works perfectly, **A can still continue executing after its ownership expired**.

### 19.1. Compare Owner on Release

Owner-checked lock release stops A from deleting B's lock. It does not stop A from writing to another database.

### 19.2. Fencing Tokens

A stronger safeguard for targets able to validate tokens is issuing monotonically increasing tokens:

```text
A receives fencing token 41
A pauses
B receives fencing token 42
Resource accepts B's write (42)
A wakes up, sends write with token 41
Resource rejects because 41 < 42
```

The target resource must store and validate **`last accepted fencing token`** atomically. Merely attaching a token to the request without target-side validation accomplishes nothing.

### 19.3. Not Every Lock Needs Fencing

For idempotent cache recomputation, a best-effort lock may suffice to cut duplicate work. For money, permissions, or physical actuators, stronger guarantees are mandatory.

Design from **the consequences of a stale worker writing after lease expiry**, not merely from having `SET NX`.

## 20. Retries: Failed Conditions vs. Unknown Outcomes

### 20.1. Conditional Conflict Is a Normal Outcome

If client A read version 7 while B already wrote version 8, A's CAS hits a conflict. That is not necessarily a system error.

The application can:

1. Re-read current data.
2. Decide whether the original intent still makes sense.
3. Recompute the mutation.
4. Retry CAS with the new version.
5. Bound retry count and elapsed time.
6. Return a conflict to the user if safe merging is impossible.

**Never retry the old payload verbatim with the new expected version without checking business intent.** If form A edited the entire v7 document and on conflict blindly bumped `expected=8` to overwrite with A's old snapshot, B's change is still lost.

### 20.2. Timeouts Create Uncertain Outcomes

Suppose a client sends a conditional decrement:

```text
Client -> DB: IF available>=1 DECREMENT 1
DB applies successfully
DB -> Client: response lost
Client observes TIMEOUT
```

If the client sends **another decrement request** without idempotency, it may reserve two units instead of one.

Distinguish these states carefully:

| Situation | Interpretation |
|---|---|
| Condition clearly unmet | Mutation was not applied |
| Success response | Mutation confirmed per guarantee |
| Timeout / network error | May or may not have applied |
| Process crash | Must recover from durable state |
| Duplicate retry | Requires idempotency so business action runs once |

### 20.3. Idempotency Keys

A reservation request with an ID:

```json
{
  "requestId": "RESERVE-1001",
  "productId": "P100",
  "quantity": 2
}
```

Backend stores state:

```json
{
  "requestId": "RESERVE-1001",
  "state": "COMMITTED",
  "productId": "P100",
  "quantity": 2,
  "reservationId": "R1001"
}
```

If the client retries the same `requestId`, the backend returns the original outcome instead of creating a new reservation.

However, **the idempotency record and inventory deduction must also coordinate atomically or via a reliable recovery workflow**. Writing the request record and deducting stock in two uncoordinated steps leaves crash windows.

### 20.4. Idempotency Is Not CAS

- **CAS:** prevents writing when state does not match expectations.
- **Idempotency:** ensures resending the same business intent does not apply its effect multiple times.

Critical workflows usually need **both**. Inventory CAS enforces non-negativity; idempotency ensures one reservation request never deducts stock twice on retries.

## 21. Retries with Backoff and Contention Limits

When 100 workers edit one hot item simultaneously, they may all do:

```text
READ version=7
CAS expected=7
99 workers hit conflict
99 workers re-read version=8
CAS expected=8
...
```

Unbounded immediate retries trigger a **contention storm**:

- Higher latency;
- Higher read/write capacity consumption;
- Higher failure rates;
- Hot partitions/shards;
- Heavy consensus pressure for LWTs;
- Rising cost and instability.

### 21.1. Exponential Backoff with Jitter

Illustrative policy:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n) + jitter
\]

where `jitter` adds bounded randomness. No single constant fits all workloads; tune backoff to your library/SDK, request deadlines, and SLOs.

### 21.2. When Not to Auto-Retry?

- User form edits have a semantic conflict requiring human review.
- State machine already moved to an incompatible state.
- Reservation has expired.
- Retries could trigger non-idempotent external side effects.
- Request deadline already passed.
- A single key suffers extreme contention; switch to queuing or redesign.

### 21.3. Reducing Contention Through Alternative Models

Approaches:

- **Single writer per key:** serialize updates through a partitioned queue.
- **Sharded counters:** spread increments and aggregate later if invariants allow.
- **Reservation tokens:** decouple intake from final commit.
- **Append-only facts/ledger:** write unique per-request events and aggregate, avoiding hot shared counters.
- **Aggregate redesign:** group coupled invariants without bloating items.
- **Smoothing / batching:** combine small periodic updates if latency permits.

Suitability depends on required consistency. Sharded counters do not automatically enforce a strict global quota if shards increment independently without pre-allocated allowances.

## 22. State-Machine-Driven Conditional Updates

An order lifecycle:

```text
CREATED -> PAID -> PACKED -> SHIPPED -> DELIVERED
    \         \
     \         -> REFUNDED (per specific rules)
      -> CANCELLED
```

If an API simply runs:

```text
SET status = "SHIPPED"
```

a stale client could transition a `CANCELLED` order to `SHIPPED`.

### 22.1. Put Source State in the Condition

Example:

```text
UPDATE order O100
IF status == "PACKED" AND version == 8
SET status = "SHIPPED", version = 9
```

This protects one concrete transition.

### 22.2. Version and State Complement Each Other

If you check only version:

```text
IF version = 8
```

an application bug computing the wrong target state from a snapshot can still write an illegal transition.

If you check only state:

```text
IF status = "PACKED"
```

while other important fields changed between read and write, the client may act on stale fields.

You may need both **source state** and **expected version**, or a predicate covering every field tied to the invariant.

### 22.3. Controlling Side Effects

Moving to `SHIPPED` might trigger:

- Updating the order;
- Creating a shipment;
- Emitting an event;
- Sending a notification;
- Updating a status-indexed table.

If the conditional update at the source commits while sending the notification fails, the workflow needs outbox/retries. **CAS does not emit events exactly once**, nor turn external side effects into one database transaction.

## 23. Single-Record Conditions vs. Set-Wide Constraints

### 23.1. Single-Item Quota

```json
{
  "tenantId": "T1",
  "used": 80,
  "quota": 100
}
```

When `used` and `quota` reside in one item, a conditional update checks:

```text
used + requested <= quota
```

and atomically increments `used`.

### 23.2. Quota Split Across Shards

If each shard holds `usedShard` against a shared total quota of 100, checking per shard:

```text
usedShard < 100
```

does not protect tenant-wide usage. Each shard can increment validly while the sum exceeds 100.

Instead, pre-allocate tokens/allowances per shard, use a central quota authority, or use transactions/allocators with suitable semantics.

### 23.3. “No Record Like X Exists” Constraints

Requirement:

> “Each customer may have at most one `ACTIVE` subscription.”

This is a **set constraint**. A conditional update on one record is insufficient if two new subscription records can be inserted concurrently.

Options:

- Map the unique active subscription claim to a deterministic per-customer key;
- Unique partial index (where supported with valid semantics);
- Transaction checking and inserting within an appropriate boundary;
- Single customer-subscription aggregate holding the sole active state.

Sound design places the invariant inside a scope the system can **check and write atomically**.

## 24. CAS with Deletes and Recreates: Old Data Reappearing

Suppose a record is deleted:

```text
v7: K = ACTIVE
v8: K = DELETED
```

If the system hard-deletes immediately and forgets version 8, an old worker can run:

```text
PUT K = ACTIVE IF key absent
```

and resurrect `K`. The “key absent” condition held, yet **business intent was violated**.

### 24.1. When Is Create-If-Absent Enough?

If recreating the same key is valid and no stale workers can replay old commands, create-if-absent may suffice.

If the key represents an identity that must never resurrect after deletion, you need:

- Tombstones / negative markers;
- Generation IDs;
- Operation ledgers;
- Retention exceeding the replay window;
- Authorization checks on recreation;
- Confirmed deletion workflows.

### 24.2. CAS Does Not Replace Tombstone Retention

Pruning a tombstone before all stale events/replicas drain allows deleted data to resurrect. This ties into storage semantics, backup/replay, and delete-marker retention policies.

Never pick a short TTL on delete markers just to save storage without knowing the maximum age of replayed requests or events.

### 24.3. Conditional Deletes Need Versions Too

Instead of:

```text
DELETE K
```

a worker deleting only the instance it owns should check:

```text
DELETE K IF generation = 5 AND owner = workerA
```

If `K` was already re-allocated to generation 6, worker A's delete must be rejected.

## 25. Multi-Region: Guarantees at One Write Point May Not Be Global

Distributed NoSQL across multiple Regions uses models such as:

- Single-Region write leader;
- Multi-Region writes with conflict resolution;
- Asynchronous replication;
- Topology-based quorums;
- Strong consistency within supported scope;
- Eventual consistency across replicas.

### 25.1. Two Regions Both Observing “Not Found”

Suppose Regions A and B receive registration for username `an.nguyen` concurrently:

```text
Region A: key absent -> conditional create succeeds
Region B: key absent -> conditional create succeeds
         |                         |
         +---- asynchronous replication ----+
                           |
                    Resolve conflict
```

Under some multi-master eventual replication models, both requests **can succeed locally** before conflict resolution runs. That violates the promise “at most one registration succeeds globally.”

### 25.2. Design Options

- Route all claims for a business key to **one authoritative Region/partition**.
- Use a service providing global uniqueness/transactions with explicit guarantees.
- Partition non-overlapping name/ID ranges per Region if requirements permit.
- Accept asynchronous conflict resolution only if the product tolerates confirming two registrations and compensating/cancelling one later.
- Distinguish global uniqueness from per-tenant or per-Region uniqueness.

### 25.3. Do Not Equate Consistency Level with Isolation

Using a “strong read” or “quorum write” does not automatically give a multi-item workflow serializable isolation. Inspect **each operation**, its scope, and the engine's actual protocol.

Architecture docs should state:

> “Atomic conditional update on item X at authority Y; no global transaction spanning X and Z.”

rather than:

> “The database supports strong consistency, so every check-and-write in the system is safe.”

## 26. API Design: Returning Clear Outcomes

A conditional-update API should represent three outcome classes:

1. **Applied**;
2. **Not applied due to failed condition**;
3. **Uncertain; requires reconciliation / idempotent retry**.

### 26.1. REST and Optimistic Concurrency

An API might use:

```http
GET /api/orders/O100
```

Response:

```http
HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{
  "orderId": "O100",
  "status": "PACKED",
  "version": 7
}
```

Client sends:

```http
PATCH /api/orders/O100
If-Match: "order-v7"
Content-Type: application/json

{
  "status": "SHIPPED"
}
```

The server maps the precondition to a **real conditional update** in the database. If the version changed, it can return:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{
  "code": "VERSION_CONFLICT",
  "message": "Order has been modified. Please reload."
}
```

This is an illustrative API contract. The ETag here is an application-generated token that must be verified cleanly—never compare headers in memory and then issue an unconditional DB write.

### 26.2. `409` and `412`

- **`412 Precondition Failed`:** typically fits when HTTP `If-Match` or a caller precondition fails.
- **`409 Conflict`:** fits business-state conflicts, e.g., attempting to ship a cancelled order.
- **`400/422`:** invalid payload.
- **`503/504` or transient errors:** never imply the mutation rolled back.

Status code selection must be consistent across your API contract so clients know whether to retry or reload data.

### 26.3. ETags Are Not Authorization

Knowing a document's ETag does not prove the caller is allowed to modify it. Enforce authorization and tenant scoping independently of CAS.

### 26.4. `Idempotency-Key` for Operations with Side Effects

A reservation API can accept:

```http
POST /api/reservations
Idempotency-Key: RESERVE-1001
Content-Type: application/json

{
  "productId": "P100",
  "quantity": 2
}
```

The backend must define:

- Which user/tenant scopes `requestId`;
- How same-key, different-payload requests are handled;
- How long outcomes are retained;
- What retries receive if the original request is still in progress;
- How to reconcile when the server committed but the response was lost.

CAS and idempotency are complementary layers in this workflow.

## 27. Reservation Architecture with CAS and Events

Inventory reservation is a practical case study.

### 27.1. Components

```text
                 Reservation API
                        |
                        v
                 Validate request
                        |
                        v
             Idempotency / request state
                        |
                        v
          Conditional decrement Inventory
                        |
              +---------+----------+
              |                    |
            Applied             Not applied
              |                    |
              v                    v
      Create reservation       OUT_OF_STOCK /
      / record result          retry if conflict
              |
              v
        Emit event via
       reliable workflow
              |
              v
         Orders / Views
```

This is a conceptual step diagram. **Never implement every arrow as uncoordinated separate commands without recovery** and call it a transaction.

### 27.2. Reservation States

You can persist:

```text
REQUESTED
   |
   v
RESERVED
   |
   +--> CONFIRMED
   |
   +--> EXPIRED / CANCELLED
```

Every transition needs a guard:

```text
CONFIRM only if state == RESERVED
EXPIRE  only if state == RESERVED AND expiresAt <= now
```

A late transition must never flip `CONFIRMED` to `EXPIRED` if business policy forbids it.

### 27.3. Reservation Expiration and Stock Restoration

When a reservation expires, stock must be restored **exactly once**. Simply running a job:

```text
if now > expiresAt:
    inventory = inventory + quantity
```

can add stock multiple times if the job retries.

A sounder approach:

1. Conditional transition `RESERVED -> EXPIRED` succeeds for at most one caller.
2. Emit an event carrying a stable request/reservation ID.
3. Run an idempotent stock-restoration workflow keyed by reservation ID.
4. Reconcile reservations, inventory, and orders.

Still, updating reservation and inventory across two separate items requires a transaction or a crash-safe workflow to handle mid-way failures.

### 27.4. Never Rely on TTL Deletion Alone for Reservations

If a reservation vanishes via TTL, answering “was stock already restored?” becomes hard without a ledger, tombstone, or event. TTLs clean up storage, but **never automatically undo committed business state**.

## 28. Testing Concurrency: Generate Real Contention

A sequential test:

```text
reserve(1) -> succeeds
reserve(1) -> out of stock
```

does not prove your implementation is race-free under concurrent requests.

### 28.1. Competing-Clients Test

Initialize:

```text
Inventory P100 = 1
```

Have 20 workers concurrently call `reserve(1)` and await completion. For protected invariants:

- Exactly one business reservation succeeds;
- Final stock is non-negative;
- Never two ownership claims for the same slot;
- Rejected requests leave no side effects;
- Retrying the same request ID never creates a second reservation.

### 28.2. Using a Barrier to Trigger Races

Java example showing concurrent test structure:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ConcurrencyScenario {
    public void run(InventoryService service) throws Exception {
        int workers = 20;
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);

        ExecutorService executor = Executors.newFixedThreadPool(workers);
        List<Future<Boolean>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < workers; i++) {
                final int requestIndex = i;
                futures.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return service.reserve(
                            "P100",
                            1,
                            "request-" + requestIndex
                    );
                }));
            }

            ready.await();
            start.countDown();

            int successCount = 0;
            for (Future<Boolean> future : futures) {
                if (future.get()) {
                    successCount++;
                }
            }

            System.out.println("successful reservations = " + successCount);
        } finally {
            executor.shutdownNow();
        }
    }

    public interface InventoryService {
        boolean reserve(
                String productId,
                int quantity,
                String requestId
        );
    }
}
```

This is a **concurrency harness skeleton**, not a full test: you still need real database setup (`available=1`), invariant assertions, data cleanup, and timeout handling.

### 28.3. Post-Commit Timeout Test

A critical scenario:

1. Request reaches database and commits cleanly.
2. Drop/block the response back to the client.
3. Client retries with the same idempotency key.
4. Assert reservation count and inventory deduction count both remain 1.

This is precisely where code with “working CAS” **still duplicates business effects** if idempotency is missing.

### 28.4. Version-Change and Retry Test

- Two clients read v7; one writes first.
- The other receives a conflict.
- It must re-read v8 and merge cleanly rather than overwriting with its stale snapshot.
- Assert the first caller's changes remain intact.

### 28.5. ABA and Lease-Expiration Test

- Worker A holds token 41, then pauses.
- Worker B acquires token 42 and writes successfully.
- A resumes and sends token 41.
- The target must reject the stale writer.

### 28.6. Multi-Region Tests When Multi-Write Is Enabled

If the product allows concurrent writes in two Regions, test under network partitions, replication lag, and conflicts. Testing one healthy Region never proves global uniqueness.

## 29. Observability and Metrics for Conditional Writes

### 29.1. Metric Groups

| Group | Metrics | Meaning |
|---|---|---|
| Outcomes | Applied/s, condition-failed/s | Write success vs. conflict rate |
| Latency | p50/p95/p99 CAS latency | Coordination overhead |
| Contention | Conflicts per key/partition | Spot hot keys |
| Retries | Attempts per operation, retry delay | Spot retry storms |
| Timeouts | Unknown-outcome operations | Monitor ambiguous commits |
| Idempotency | Replayed request IDs, duplicates prevented | Track side-effect protection |
| Data quality | Oversells, negative stock, duplicate usernames | Verify real invariants |
| System | CPU, RU/RCU/WCU, network, Paxos/LWT metrics | Assess database cost |
| Multi-region | Replication lag, resolved conflicts | Watch cross-region conflict risk |
| Workflow | Pending reservations, compensation backlog | Track multi-step convergence |

Not every metric is emitted natively by the database; several require application-level instrumentation.

### 29.2. High Conflict Rates Are Not Always Bugs

On a very hot item with heavy legitimate competition, rising conflicts can show CAS is **successfully preventing invariant violations**.

Still, high conflict rates can also indicate:

- Poor hot-key design;
- Clients retrying too aggressively;
- Caches serving stale versions;
- Zombie writers replaying;
- Workflows lacking idempotency;
- UIs submitting forms repeatedly.

Evaluate conflict rates alongside latency and business throughput.

### 29.3. SLOs Must Measure the Right Invariants

For example:

> No reservation is ever confirmed once available units are exhausted; a single request ID never creates more than one reservation.

That is the business invariant. A secondary latency SLO:

> p95 conditional reservation latency stays below the product-defined threshold at representative load.

If CAS is blazing fast yet allows two conflicting reservations to succeed, the system is broken. If CAS is accurate yet p95 spikes from a hot key, optimize the architecture without dropping the guard.

## 30. Common Mistakes

**“Read, check in code, then write is CAS.”** No. Without atomic evaluation and mutation at the authoritative store, TOCTOU remains.

**“The database has atomic writes, so my read–modify–write code is atomic.”** No. Single-command atomicity does not span multiple client round trips.

**“Storing a version field is enough even if writes don't check it.”** No. `version` only protects if included in the write predicate.

**“Just check stock before calling DECREMENT.”** No. Use conditional decrement or an appropriate transaction.

**“Atomic counter increments protect quotas too.”** Not without enforcing the quota condition inside the same operation.

**“CAS on document A protects an invariant across A and B.”** No. Write skew can still happen.

**“LWT and normal writes in Cassandra cost the same.”** No. LWT coordinates via consensus with higher latency and contention cost.

**“Cassandra `BATCH` is an ACID transaction across all partitions.”** No. Understand actual batch and conditional-batch semantics and scope.

**“MongoDB upsert prevents duplicate business keys automatically.”** Not without proper unique indexes and keys.

**“Unique indexes replace business-key normalization.”** No. Indexes do not guess application-defined equivalence across unnormalized strings.

**“Redis `SET NX` locks guarantee stale workers can never write.”** No. TTL expiry and pauses may require fencing/validation at the target resource.

**“Atomic Lua scripts roll back all writes if the script errors.”** No. Redis script execution is not relational ACID rollback.

**“ETag/CAS tokens prove authorization.”** No. Callers still must be authorized separately.

**“Timeout means the condition wasn't applied.”** No. The database may have committed while the response was lost.

**“CAS success guarantees external emails/payments ran once.”** No. External side effects require idempotency, outboxes, and workflows.

**“On conflict, bump `expectedVersion` to the new number and resend the old object.”** Can overwrite newer edits and cause lost updates.

**“Conditions in two Regions enforce global uniqueness.”** Not by default under multi-master eventual replication.

**“Status returning to `FREE` is identical to never having changed.”** ABA may occur; use version/generation when history matters.

**“Deleting a record deletes its version marker, so old events can't return.”** No. Tombstones or deletion ledgers may be needed to block replays.

## 31. Process for Choosing a Conditional Write Mechanism

### Step 1 — Express the Invariant as a Concrete Predicate

For example:

```text
available >= requested
status in allowedPredecessors
version == expectedVersion
owner == callerOwner
usernameClaim == absent
```

If you cannot state the condition clearly, you cannot identify the atomic scope to protect.

### Step 2 — Identify the Authoritative Data Location

- Which item/document is authoritative?
- Are there asynchronously updated read models?
- Do multiple Regions write?
- Are there stale caches or replicas?

Never enforce a critical business CAS against a lagging copy without authoritative checks.

### Step 3 — Determine the Invariant's Scope

- One field?
- One document/item?
- One partition?
- Multiple items in one partition?
- Multiple partitions?
- Multiple systems?

If the invariant exceeds what the database can check-and-write atomically, use a transaction or redesign.

### Step 4 — Pick Predicates and Tokens

- Status condition?
- Incrementing version?
- ETag / CAS token?
- Presence / absence?
- Fencing generation?
- Counter bounds?

Compare only what is necessary to avoid spurious conflicts without omitting invariant-critical fields.

### Step 5 — Bind the Check to the Mutation

Use native API support:

- `ConditionExpression`;
- `updateOne(filter, update)`;
- CQL `IF` / LWT;
- Lua / `WATCH`;
- `If-Match` / ETag;
- Transactions / preconditions.

Never check in application code and call `save()`.

### Step 6 — Design Outcomes and Retries

Distinguish:

- Applied;
- Conflict;
- Timeout / unknown;
- Validation / permission error.

Bound retries and pair with idempotency whenever requests carry business side effects.

### Step 7 — Handle the Rest of the Workflow

When multiple steps remain:

- Transactions where viable;
- Outboxes / events;
- Reservations / compensation;
- Reconciliation;
- Audits / metrics;
- Fencing against stale workers.

### Step 8 — Test Concurrency and Failures

Test competing writers, post-commit timeouts, same-ID retries, ABA, delete/recreate, node failovers, and multi-Region conflicts where applicable.

## 32. Practice Exercises

### Exercise 1 — Spot TOCTOU

An application runs:

```text
stock = read("P100")
if stock.available >= 1:
    write("P100", stock.available - 1)
```

Two clients both read `available=1`.

**Question:** Why can both report success?

**Hint:** Check and write are two separate operations; both can act on the same stale snapshot. Use an atomic conditional decrement.

### Exercise 2 — Version-Based OCC

Order `O100` is at `version=9`. Clients A and B both read v9 and want to update it.

**Question:** With `IF version=9 SET version=10`, how many clients can succeed for that initial version?

**Hint:** Under valid CAS semantics, at most one mutation advances v9 to v10; the other hits a conflict.

### Exercise 3 — MongoDB Conditional Update

Write `updateOne()` to decrement `available` by 3 only when `available >= 3` on document `_id="P100"`.

**Hint:**

```javascript
db.inventory.updateOne(
  { _id: "P100", available: { $gte: 3 } },
  { $inc: { available: -3 } }
);
```

### Exercise 4 — DynamoDB Create-If-Absent

Two clients simultaneously try to register username `an.nguyen`.

**Question:** Is `GetItem` then `PutItem` safe? What condition is needed?

**Hint:** No. Use `PutItem` with `ConditionExpression: attribute_not_exists(PK)` on the normalized username key.

### Exercise 5 — Cassandra LWT

Table `orders_by_id` has `status="PAID", version=5`.

**Task:** Write CQL to transition to `SHIPPED`, version 6, only when version is 5 and status is `PAID`.

**Hint:**

```sql
UPDATE orders_by_id
SET status='SHIPPED', version=6
WHERE order_id='O100'
IF version=5 AND status='PAID';
```

### Exercise 6 — Redis `WATCH`

Worker A `WATCH`es an inventory key, reads 2, and prepares to deduct 2. Worker B modifies the key before A calls `EXEC`.

**Question:** How must A handle this?

**Hint:** Detect the aborted transaction per Redis semantics, re-read, recompute, and retry with bounds. Never assume the deduction succeeded.

### Exercise 7 — Redis Lua and Side Effects

A Lua script finishes deducting stock; the app calls a payment API which times out.

**Question:** Does the Lua script make stock deduction + payment a single transaction?

**Hint:** No. It protects only the Redis step. You need an idempotent workflow/transaction or compensation across both systems.

### Exercise 8 — ETag

A client reads a Cosmos DB item with ETag `e7`; another client writes and advances the ETag to `e8`.

**Question:** What happens to an `If-Match: e7` request?

**Hint:** The precondition fails, typically HTTP 412 per the API; the client must reload or surface a conflict.

### Exercise 9 — Firestore Transaction Callback

A transaction callback sends an email before commit. The SDK retries the callback three times due to contention.

**Question:** What is wrong?

**Hint:** External side effects can repeat. Never send emails directly inside a retryable callback; use events/outbox with idempotent handling.

### Exercise 10 — Write Skew

Two doctors D1 and D2 are on call; each checks the other is on call and uses CAS on their own document to go off duty.

**Question:** Why can both CAS operations succeed while breaking the invariant?

**Hint:** The “at least one on call” invariant spans two documents. Use a transaction, shared aggregate, or authority protecting the set.

### Exercise 11 — ABA

A slot transitions `FREE v10 -> HELD v11 -> FREE v12`. A stale worker checks only `expectedStatus=FREE`.

**Question:** Why is checking `status` alone insufficient?

**Hint:** Status returned to the same string, yet generation/version changed. Check version/generation when intermediate changes matter.

### Exercise 12 — Unknown Commit

A client sends conditional decrement 1 and times out. The DB may have committed.

**Question:** Can it retry a fresh decrement with a different request ID?

**Hint:** No, if one intent must deduct only once. Use an idempotency key, query request status/reconcile, and retry via a safe protocol.

### Exercise 13 — Form Version Conflict

Two users edit a profile. A changes the name and commits v8; B edits language based on v7 and hits a conflict.

**Question:** Should B bump `expectedVersion=8` and resend B's full v7 snapshot?

**Hint:** No, that would overwrite A's new name. Read v8 and merge only B's edited field or prompt the user.

### Exercise 14 — Sharded Quota

Tenant quota is 100. `used` is split across 4 shards, each checking `usedShard < 100`.

**Question:** Does this keep total usage below 100?

**Hint:** No. You need quota pre-allocation, a single authority guarding total quota, or a suitable transaction.

### Exercise 15 — Multi-Region Usernames

Two independent Regions both accept username writes. Both conditionally create the same key before seeing each other's replication.

**Question:** What can happen?

**Hint:** Both can succeed locally and then trigger conflict resolution. Global uniqueness requires a single authority, strong global consistency, or a product-supported mechanism.

### Exercise 16 — Expired Lock

Worker A grabs a 30-second lock and pauses for 60 seconds; B acquires a fresh lock. A wakes up and writes a file.

**Question:** Does owner-checked lock release stop A from writing the file?

**Hint:** No. If the file/resource supports validation, use fencing tokens or verify latest ownership at the write target.

### Exercise 17 — Testing Concurrent Reservations

Stock has 1 unit left. 100 concurrent requests arrive, each with a distinct idempotency key.

**Question:** Which invariants must be asserted?

**Hint:** At most 1 successful business reservation, non-negative stock, no duplicate idempotency entries, no side effects from rejected requests, and no lost state on retries.

### Exercise 18 — Choosing Atomic Scope

Three designs:

1. One order document containing `status` and `version`.
2. Two items `accountA` and `accountB` for a money transfer.
3. One Redis key caching a non-critical counter.

**Question:** Which mechanism fits each case?

**Hint:** (1) conditional document update / OCC; (2) transaction or ledger/workflow protecting the full invariant; (3) atomic `INCR` or Lua if conditional—no cross-system LWT needed.

### Exercise 19 — Delete and Recreate

A worker processes `DELETE Product P100 version=12`; an older `UPSERT P100 version=10` arrives afterward while the record is gone from the sink.

**Question:** How do you prevent resurrection?

**Hint:** Keep a tombstone/version marker or entity generation, compare versions atomically, and size retention to cover the replay window.

### Exercise 20 — Comparing Operational Choices

An app hits Cassandra LWT on the same partition at 5,000 requests/sec; p99 spikes and conflicts soar.

**Question:** Should you just shorten timeouts or retry tighter?

**Hint:** No. Address the hot partition and contention using single-writer queues, fewer CAS calls, sharded work models, or a better-fit authority for the invariant.

## 33. Pre-Production Checklist for Conditional Writes

- [ ] Stated the protected invariant explicitly as an enforceable condition.
- [ ] Identified the authoritative record and true atomic scope.
- [ ] Condition is evaluated **inside the same operation** as the mutation, never read-first then unconditional write.
- [ ] Selected appropriate CAS via status, version, ETag, owner, or absence.
- [ ] Added safeguards against ABA, delete/recreate, and stale workers if needed.
- [ ] Reviewed index/partition keys, uniqueness, and key normalization.
- [ ] Identified side effects outside transaction boundaries.
- [ ] Added idempotency keys wherever retries could duplicate business effects.
- [ ] Distinguished condition failures from timeouts/unknown commits.
- [ ] Implemented bounded retries, backoff, and user-facing conflict handling.
- [ ] Checked multi-Region and replication semantics.
- [ ] Tested concurrent writers and post-commit failures.
- [ ] Added applied, conflict, latency, and hot-key metrics.
- [ ] Prepared recovery/reconciliation plans for multi-step workflow failures.
- [ ] Avoided treating CAS as a blanket guarantee for multi-record transactions.

## 34. Summary

**Conditional updates** uphold a vital principle: *write only when a condition about current state still holds*, and **compare and write must execute within the same atomic boundary guaranteed by the database**. Thus “read → check in code → write” is never equivalent to CAS.

NoSQL databases offer diverse mechanisms expressing this idea across different scopes: DynamoDB `ConditionExpression`, MongoDB filters in atomic single-document updates, Cassandra LWT `IF`, Redis `SET NX`/Lua/`WATCH`, Cosmos DB ETags, Firestore transactions/preconditions, Couchbase CAS, and search engine concurrency tokens. Syntax varies, yet the core questions stay constant: **on which key/document/partition is the condition enforced, by which authority, and under which consistency model?**

CAS excels at preventing **lost updates, overselling, invalid state transitions, and duplicate business keys** when the invariant fits the supported scope. However, it does not automatically protect invariants spanning multiple objects, turn external side effects into transactions, make timed-out requests “uncommitted,” or stop stale workers after a lock lease expires.

A production-ready design combines **versions/generations, idempotency, error classification, bounded retries, multi-item transactions or compensating workflows when needed, and real contention testing**. Whenever an invariant outgrows a single item, adjust aggregate boundaries or choose a suitable transaction mechanism rather than expecting isolated CAS writes to compose into a transaction on their own.

**Final principle:** a condition protects data only when checked and written **atomically at the authority owning state decisions**. Every step outside that boundary must be designed and recovered as a distinct part of the workflow.
