# Optimistic Locking with a Version Field

When multiple users or services update the same record in NoSQL concurrently, a type-valid write operation can still **erase another user's changes**. For example, two staff members open the same customer profile: the first changes the phone number, and the second changes the address. If each submits back the entire document they read, the second write can overwrite the field updated earlier by the first.

**Optimistic locking with a version field** is a concurrency control technique (*optimistic concurrency control – OCC*). Each entity carries a **version** value. The application reads the version alongside the data, processes the request, and allows the write only if the version at commit time **still equals the version that was read**. Upon a successful write, the version is incremented by a single consistent rule.

The core mechanism is not merely adding a `version` field to JSON. What protects the data is an **atomic version comparison and update operation at the database** (*compare-and-set / conditional write*), ensuring two requests both based on the old version cannot both succeed.

This lesson belongs to the **Concurrent Updates** topic in **NoSQL Database**. We will analyze lost updates, atomic conditions, examples in MongoDB, DynamoDB, Cassandra/ScyllaDB, and Redis, Java/API implementations, conflict handling workflows, retry/idempotency, limits of single-document versions in multi-record distributed systems, and concurrency tests.

## 1. Lost Update Error

Suppose the initial document is:

```json
{
  "customerId": "C-101",
  "name": "Mai",
  "phone": "0900000001",
  "address": "Quận 1",
  "version": 7
}
```

Two nearly simultaneous requests:

```text
Time           Request A                    Request B
---------      ---------------------------  ---------------------------
T1             READ document version 7
T2                                          READ document version 7
T3             Change phone = 0900000002
T4                                          Change address = Quận 3
T5             REPLACE document -> success
T6                                          REPLACE document -> success

Result:
    B's address may be saved;
    A's phone may revert to 0900000001.
```

Each request did its own job based on the stale data it read, yet **B's write carried a stale copy of phone**. If the system uses **last-write-wins** without conflict checking, lost updates happen silently.

### Illustration with Version

```text
Initial:                    version 7

A reads:                    version 7
B reads:                    version 7

A UPDATE ... WHERE version=7
    -> success;
    -> document moves to version 8.

B UPDATE ... WHERE version=7
    -> no record matches the condition;
    -> report conflict;
    -> B must re-read version 8.
```

This technique turns a silent data bug into a **detectable conflict that can be handled intentionally**.

### Not Every Concurrent Update Is a Bug

If A increments a counter with an atomic primitive and B also increments the counter with an atomic primitive, both updates may validly succeed. Version-based OCC is especially useful when a change is computed from **previously read state**, or when a user edits an object with multiple interdependent fields.

## 2. Does "Optimistic Locking" Actually Lock the Record?

The name *optimistic locking* can be misleading. This technique typically **does not hold an exclusive lock on the record while the user is editing**.

Workflow:

1. **Read:** read the data and version.
2. **Compute/Edit:** process based on the read snapshot, taking milliseconds or minutes.
3. **Validate-and-write:** ask the database to write only if the version has not changed.
4. **Success/Conflict:** on success, increment version; on failure, do not blindly overwrite.

It is **conflict checking at write time**. Compared to pessimistic locking, OCC assumes contention is low enough that locking upfront is unnecessary. If a conflict occurs, the application handles it.

| Criterion | Version-Based Optimistic Locking | Pessimistic Locking |
| --- | --- | --- |
| On read | Does not hold long-term locks under OCC | May require locks/leases to block other writers |
| On write | Compare version + atomic write | Write while holding an appropriate lock |
| Under contention | Some writers hit conflicts and must handle them | Writers may wait, time out, or deadlock |
| Best suited for | Low-to-moderate contention, edit forms, configurations | High-contention critical sections with suitable lock mechanisms |
| Risks | Retry storms, users seeing conflicts, stale versions | Lock contention, lease expiry, holding locks too long |
| Safety requirement | Database must support atomic conditional writes | Lock protocol must be sound, including fencing when needed |

Neither solves all multi-record invariants on its own. Choosing a technique must consider business semantics and system transaction capabilities.

## 3. Modeling an Entity with a Version Field

Stored document example:

```json
{
  "tenantId": "T1",
  "orderId": "O-500",
  "status": "PENDING",
  "shippingAddress": "12 Nguyễn Huệ",
  "totalMinor": 250000,
  "version": 12,
  "updatedAt": "2026-11-14T08:00:00Z"
}
```

Rules to make explicit:

| Attribute | Rule |
| --- | --- |
| **Identity** | Stable entity key, e.g., `(tenantId, orderId)`. |
| **version** | Non-negative or positive integer by convention; the application must apply it consistently. |
| **Initial version** | For example, 1 on creation, though 0 also works if all writers agree. |
| **Transition** | After an accepted state update: `version := version + 1`. |
| **Ownership** | Managed by the server/database; clients never assign the new version themselves. |
| **Update predicate** | Must include identity, tenant scope, and `version = expectedVersion`. |
| **No-op policy** | Define clearly whether an update that changes no fields increments version. |
| **Delete/recreate** | Maintain a deletion marker or generation so stale updates are rejected. |

**Version is a token of observed state**, not "number of requests sent". If a write fails due to conflict, version must not increment for the failed request. If retrying a request that committed while the response was lost, handle idempotency separately.

### Why Use an Integer Instead of updatedAt?

`updatedAt` is useful for display and auditing, but is generally a poor substitute for version:

- Two updates can share the same timestamp at the available resolution.
- Clocks across nodes can skew.
- Timestamps might be supplied inaccurately by clients.
- Time comparisons do not guarantee monotonicity along commit order.
- Some systems serialize timestamps with varying precision.

**A version counter incremented by an authoritative source inside the conditional update** is much easier to reason about. Keep timestamps for auditing, not as the default concurrency token.

## 4. Standard Optimistic Locking Algorithm

General contract:

```text
Input:
    entityId
    expectedVersion
    requestedChange

Atomic operation at authoritative storage:
    IF entityId exists
       AND stored.version == expectedVersion
       AND required business preconditions still hold
    THEN
       apply requestedChange
       stored.version = stored.version + 1
       commit
       return success with newVersion
    ELSE
       do not overwrite data
       return conflict / not-found / validation error
```

Flowchart:

```mermaid
flowchart TD
    A[Read entity and version v] --> B[User or service computes change]
    B --> C[Conditional update: current version = v?]
    C -->|Yes| D[Apply change and increment version atomically]
    D --> E[Return data with new version]
    C -->|No| F[Do not write stale change]
    F --> G[Read latest copy and classify conflict]
    G --> H{Can merge or validly retry?}
    H -->|Yes| I[Recompute on new state]
    I --> C
    H -->|No| J[Return conflict for user decision]
```

Both **comparison** and **write** must sit inside an atomic boundary supported by the database. Comparing in application code alone leaves a race window.

## 5. Broken Pattern: Reading Version Then Updating Unconditionally

Dangerous pseudocode example:

```java
Order order = repository.findById(id);

if (order.version() == expectedVersion) {
    // Another request can write right after this if check.
    repository.save(order.withStatus("PAID"));
}
```

Even if `repository.save` succeeds, it cannot guarantee the state did not change between READ and WRITE. This is a **time-of-check to time-of-use race (TOCTOU)**.

Another broken variant:

```text
1. GET current version = 12.
2. If == 12, compute new version = 13.
3. PUT record with version = 13 but no condition.
```

Two writers can both read 12 and both PUT version 13. The result is a lost update **while both responses still report success**.

It only works when the database executes logic equivalent to:

```sql
UPDATE ...
SET payload = ..., version = version + 1
WHERE id = ... AND version = :expected
```

That is conceptual SQL syntax; in NoSQL, use the product's corresponding **Update filter, ConditionExpression, LWT, or transaction/script**.

## 6. MongoDB: updateOne by Version and $inc

MongoDB supports updates on **a single document** with document-level update atomicity. You can combine the version condition and version increment:

```javascript
const expectedVersion = NumberLong("12");

const result = db.orders.updateOne(
  {
    tenantId: "T1",
    orderId: "O-500",
    version: expectedVersion
  },
  {
    $set: {
      status: "PAID",
      updatedAt: new Date()
    },
    $inc: {
      version: NumberLong("1")
    }
  }
);

if (result.matchedCount === 1) {
  print("Update accepted");
} else {
  print("Missing entity, wrong tenant or stale version");
}
```

If the document is at version 12, the update sets status to PAID and increments version to 13 as **a single document-level atomic operation**. If another request already moved version to 13, the filter `version: 12` no longer matches.

### Why Check matchedCount?

- **matchedCount = 1:** a document matched the condition when the update executed. Because `$inc` always increments version on a valid update, the document will normally be modified.
- **matchedCount = 0:** no document matched the **entire filter**; you cannot immediately assume whether the cause is a conflict, not-found, or tenant scope mismatch.
- **modifiedCount** also depends on whether the update actually produced a change; with a valid `$inc`, it is usually 1 on match, though acceptance criteria must be clearly defined.

Never collapse `matchedCount = 0` into a "record does not exist" error when the entity still exists at a newer version.

### Mistakes to Avoid

**Wrong:** putting version in the query filter while allowing the client to pass `version` inside `$set`.

```javascript
// Do not accept an entire document from the client for unchecked $set.
// Client could pass version or sensitive fields.
db.orders.updateOne(
  { orderId: "O-500", version: 12 },
  { $set: untrustedClientPayload }
);
```

**Better:** the server builds an allowlist of updatable fields, and version is incremented in a server-controlled operation.

If multiple fields belong to the same document, MongoDB can apply them atomically in one update. If a business operation modifies **multiple documents/collections**, evaluate transactions or separate invariant models: single-document OCC does not automatically create atomicity across documents.

## 7. MongoDB: findOneAndUpdate Returning the New Version

When you need the updated document immediately:

```javascript
const updated = db.orders.findOneAndUpdate(
  {
    tenantId: "T1",
    orderId: "O-500",
    version: NumberLong("12")
  },
  {
    $set: {
      shippingAddress: "28 Nguyễn Huệ",
      updatedAt: new Date()
    },
    $inc: {
      version: NumberLong("1")
    }
  },
  {
    returnDocument: "after"
  }
);

if (updated === null) {
  // Did not satisfy the entire filter.
  // Can re-read by identity and tenant scope to classify.
} else {
  // updated.version is the new post-commit version.
}
```

**Advantage:** the client receives the newly written state directly instead of calculating and assuming the version. Ensure every update to the same entity (including background jobs and admin tools) honors the version contract; if a script updates the document **without incrementing version**, OCC can fail to detect that change.

### Should You Use replaceOne?

You can use `replaceOne` with an identity + expectedVersion filter and a new version in the replacement document. However, replacing the whole document risks writing back stale fields, dropping fields outside the request's scope, or accidentally overwriting metadata. For PATCH, updating only the intended fields is usually safer and cheaper. Regardless of update or replace, **the version filter must be inside the atomic write command**.

## 8. Java with MongoDB Driver: Conditional Update Method

Example using the MongoDB Java Sync Driver, illustrating a service receiving an already-validated `expectedVersion`:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.Date;
import java.util.Optional;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class OrderUpdater {
    public static Optional<Document> changeAddress(
            MongoCollection<Document> orders,
            String tenantId,
            String orderId,
            long expectedVersion,
            String newAddress) {

        if (expectedVersion < 0) {
            throw new IllegalArgumentException(
                "expectedVersion must be non-negative"
            );
        }

        Bson filter = and(
            eq("tenantId", tenantId),
            eq("orderId", orderId),
            eq("version", expectedVersion)
        );

        Bson update = combine(
            set("shippingAddress", newAddress),
            set("updatedAt", new Date()),
            inc("version", 1L)
        );

        Document result = orders.findOneAndUpdate(
            filter,
            update,
            new FindOneAndUpdateOptions()
                .returnDocument(ReturnDocument.AFTER)
        );

        return Optional.ofNullable(result);
    }
}
```

Result semantics:

```text
Optional contains document:
    conditional write succeeded;
    document now holds the new version.

Optional.empty():
    filter did not match;
    must classify missing entity vs. conflict.

Exception from network/timeouts:
    MUST NOT assume the write definitely failed;
    commit may have happened before the response was lost.
```

This snippet demonstrates only the OCC protocol. In production you also need authorization, validation, exception mapping, timeout handling, idempotency, and checks for updates outside this service. Version is shown as **long**, and stored data must use a compatible type consistently.

### Spring Data and @Version

Some frameworks such as Spring Data MongoDB support a `@Version` annotation to implement optimistic locking in supported repository/template operations. This reduces boilerplate, but you must verify:

- How version is initialized and incremented in your framework/version.
- Whether bulk operations, custom updates, scripts, or direct driver calls go through the version mechanism.
- Actual write concern and write conditions.
- Which operations throw exceptions on conflict.
- Whether multiple write paths share the same contract.

**Never assume annotating a class with `@Version` automatically protects every write statement to the collection.**

## 9. DynamoDB: ConditionExpression + UpdateExpression

DynamoDB supports **conditional writes** on items. Version can be a Number attribute:

```json
{
  "PK": { "S": "TENANT#T1" },
  "SK": { "S": "ORDER#O-500" },
  "status": { "S": "PENDING" },
  "version": { "N": "12" }
}
```

API-level UpdateItem pattern:

```text
Key:
    PK = TENANT#T1
    SK = ORDER#O-500

UpdateExpression:
    SET #status = :newStatus,
        #version = #version + :one

ConditionExpression:
    attribute_exists(PK) AND #version = :expected

ExpressionAttributeNames:
    #status  -> status
    #version -> version

ExpressionAttributeValues:
    :newStatus -> S("PAID")
    :one       -> N("1")
    :expected  -> N("12")

ReturnValues:
    ALL_NEW
```

If the current version is 12, it updates and increments to 13 within the item scope. If it is already 13, **ConditionExpression** fails and DynamoDB returns a condition error, typically **ConditionalCheckFailedException** in the corresponding SDK.

### Practical Notes

- **ConditionExpression and UpdateExpression** are evaluated atomically within the item's write operation.
- If business logic also requires `status = PENDING`, put that condition **in the same ConditionExpression**, not just a prior client check.
- Query's **FilterExpression** does not substitute for a write condition.
- Never use an unconditional `PutItem` to overwrite a versioned item.
- If the updated data spans multiple items, evaluate **TransactWriteItems** and its transaction limits.
- GSIs update asynchronously; **reading a stale version from a GSI** can trigger unnecessary conflicts even when source writes are correct. For workflows requiring the latest version, consider reading from the appropriate primary key path.
- Use typed SDK Numbers consistently; do not round large versions through unsafe floating-point types.

### Status and Version Conditions

A payment update might require simultaneously:

```text
#version = :expected
AND #status = :pending
AND attribute_exists(PK)
```

Version protects against **stale updates**, while status protects the **state transition**. Both conditions complement each other.

## 10. Cassandra/ScyllaDB: Lightweight Transactions (LWT)

In the CQL model, version comparison and conditional updates can use a **lightweight transaction** with an `IF` clause. Example table:

```sql
CREATE TABLE profiles_by_id (
    tenant_id text,
    profile_id text,
    display_name text,
    version bigint,
    PRIMARY KEY ((tenant_id, profile_id))
);
```

Suppose version is currently 7:

```sql
UPDATE profiles_by_id
SET display_name = ?,
    version = ?
WHERE tenant_id = ?
  AND profile_id = ?
IF version = ?;
```

Illustrative bindings:

```text
display_name = "Mai"
new_version  = 8
tenant_id    = "T1"
profile_id   = "C-101"
old_version  = 7
```

When LWT applies successfully, it returns **[applied] = true** via the CQL/driver interface. If version has changed, `[applied] = false` and the data is not written by that condition.

### How Does This Differ from MongoDB Updates?

- In the CQL example, the application computes `newVersion = expectedVersion + 1`, and LWT guarantees only one update matching expectedVersion is applied.
- LWT uses a consensus protocol within its supported scope, incurring higher **latency/throughput cost** than normal writes; do not use it indiscriminately for every telemetry write.
- Do not infer that a row-level LWT creates a serializable transaction across arbitrary partitions or tables.
- Check consistency settings, driver retry policies, and specific behavior of your Cassandra/ScyllaDB version.
- Legacy data missing a version needs migration or an appropriate initialization condition; do not assume every row already has version 0.

### Do Not Use Batches as an Arbitrary Substitute

A CQL batch does not automatically turn changes across multiple partitions into a traditional SQL transaction. When an invariant spans multiple entities, determine the engine-supported mechanism and data model instead of putting a version on one row and assuming the whole workflow is atomic.

## 11. Redis: WATCH/MULTI/EXEC or Lua Script

A Redis hash can store a version:

```redis
HSET profile:T1:C-101 name Mai version 7
HGETALL profile:T1:C-101
```

### WATCH/MULTI/EXEC

A workflow:

```text
WATCH profile:T1:C-101
HGET profile:T1:C-101 version
Compare with expectedVersion from request.
If equal:
    MULTI
    HSET profile:T1:C-101 name Mai
    HINCRBY profile:T1:C-101 version 1
    EXEC

If key changed before EXEC:
    EXEC may abort the transaction due to WATCH.
```

Key point: the client-side comparison **is guarded by WATCH** until EXEC; running HGET then MULTI without WATCH still suffers from TOCTOU.

### Lua Script: Compare and Write in One Execution

Illustrative script on **a single Redis hash key**:

```lua
-- KEYS[1]: profile key.
-- ARGV[1]: expected version, integer string.
-- ARGV[2]: new display name.

local current = redis.call("HGET", KEYS[1], "version")
if not current then
    return {0, "MISSING_OR_UNVERSIONED"}
end

if current ~= ARGV[1] then
    return {0, "VERSION_CONFLICT"}
end

redis.call("HSET", KEYS[1], "name", ARGV[2])
local newVersion = redis.call("HINCRBY", KEYS[1], "version", 1)
return {1, tostring(newVersion)}
```

The script executes atomically under Redis's command execution model for valid keys, eliminating any gap between HGET and HSET. This example compares a **normalized string representation of version** (avoiding rounding through Lua numbers). In practice, you must:

- Validate that expectedVersion is a canonical integer form without multiple equivalent representations like `07` and `7`.
- Check that version stays within the integer range supported by Redis HINCRBY; handle overflow.
- In Redis Cluster, keys used by a script must follow the same-hash-slot rule if multiple keys are involved.
- Define TTL and expiry behavior: a key expiring between user read and write must lead to a safe outcome.
- Never confuse atomic script execution with **crash durability** guarantees; Redis persistence/replication have their own contracts.
- Validate caller permissions and key paths; never trust keys/tenants from the client.

### How Does Redis WATCH Differ from a Version Field?

WATCH detects key modifications within a single transaction window, whereas a **version field** stores a state token that can travel across APIs, caches, clients, and multiple requests over time. Both can be used together. If you do not need to persist a version long-term, WATCH may suffice for a brief operation, but APIs editing documents over several minutes usually need a stable version token.

## 12. A Consistent HTTP API Flow

Suppose the client reads:

```http
GET /api/orders/O-500
```

Response:

```json
{
  "orderId": "O-500",
  "status": "PENDING",
  "shippingAddress": "12 Nguyễn Huệ",
  "version": 12
}
```

When updating:

```http
PATCH /api/orders/O-500
Content-Type: application/json

{
  "expectedVersion": 12,
  "shippingAddress": "28 Nguyễn Huệ"
}
```

Server:

1. Authenticate and determine the actual tenant.
2. Validate updatable fields and expectedVersion.
3. Build a **conditional update** on `(tenantId, orderId, version)`.
4. Increment version **inside the same successful operation**.
5. Return the representation with `version = 13`, or a structured conflict.

Success example:

```json
{
  "orderId": "O-500",
  "shippingAddress": "28 Nguyễn Huệ",
  "version": 13
}
```

### Distinguishing Version Roles

- **expectedVersion:** the version observed by the client; used as the condition.
- **storedVersion:** the actual version at the source when the database processes the write.
- **newVersion:** the new version, appearing only after the update commits successfully.

Never let the client dictate `newVersion`. A client must not be able to send `version: 999` in the payload to "force priority".

## 13. HTTP ETag and If-Match

Instead of putting expectedVersion inside JSON, HTTP provides **conditional requests** using **ETag**.

Example API representation:

```http
HTTP/1.1 200 OK
ETag: "order-O-500-v12"
Content-Type: application/json

{
  "orderId": "O-500",
  "shippingAddress": "12 Nguyễn Huệ"
}
```

The client sends an update with the received validator:

```http
PATCH /api/orders/O-500
If-Match: "order-O-500-v12"
Content-Type: application/json

{
  "shippingAddress": "28 Nguyễn Huệ"
}
```

The server must map the ETag to **the state it represents**, then execute an atomic conditional write against the source. If the ETag no longer matches, HTTP standards typically use **412 Precondition Failed** when If-Match fails.

### 409, 412, or 428?

| HTTP status | When to consider |
| --- | --- |
| **409 Conflict** | Business/version conflict per an API contract not relying on HTTP preconditions. |
| **412 Precondition Failed** | If-Match header / HTTP precondition no longer holds. |
| **428 Precondition Required** | API requires the client to send a precondition before updating. |
| **404 Not Found** | Resource does not exist or must be hidden per access control. |
| **403 Forbidden** | Caller lacks permission for the operation. |
| **400/422** | Malformed payload or validation failure per API convention. |

**ETag does not automatically enable optimistic locking in the database.** The server must actually bind the write to the state token. Strong/weak ETags, comparison methods, and representation changes must follow the chosen HTTP semantics. If a resource is served in multiple encodings/representations, the token must be designed so it does not falsely claim two distinct states are equivalent.

If an operation must prevent stale updates, the server can reject PATCH requests missing `If-Match` by policy rather than falling back to last-write-wins.

## 14. Handling Conflicts in the API: Do Not Always Auto-Retry

Suppose:

```text
A reads v12, changes address.
B reads v12, changes phone.

A commits -> v13.
B writes expectedVersion=12 -> conflict.
```

Depending on business rules, B has several options:

1. **Return conflict to the user:** show the latest values alongside their edits so they can decide whether to reapply.
2. **Field-level merge:** if there is enough information to prove the two changes are independent, recompute the patch on v13 and write with expectedVersion=13.
3. **Conditional retry:** the service loads the fresh copy, recomputes from scratch, and retries within bounds.
4. **Reject permanently:** if the state transition is no longer valid, e.g., CANCELLED cannot become PAID.

**Do not** do this:

```text
CONFLICT
    -> read latest version
    -> re-submit the exact old payload, changing only expectedVersion
```

Because the old payload may hold stale fields. Bumping version to force the write through is not a proper merge.

### Classify Conflicts Before Retrying

| Situation | Handling direction |
| --- | --- |
| Two changes on independent fields | Can merge if the domain permits and based on the fresh state. |
| Two users editing the same address | Ask the user to choose or apply a clear domain rule. |
| Transitioning an already CANCELLED order | Reject or route to a different workflow. |
| Accumulating counter increments | Consider an atomic primitive instead of whole-document OCC. |
| Recording money or payments | Never auto-retry side effects; require operationId and financial invariants. |
| Inventory deducted by two orders | Use stock/version conditions in the same write or an appropriate transaction. |
| Resource already deleted | Do not recreate it just because of a stale request. |

## 15. Retrying Under Contention and Bounding Retries

OCC works well when conflicts are low. On a hot document, many requests can repeatedly read the same version and contend.

```text
10 requests read version 100.
One request wins -> version 101.
Nine requests conflict.
If all nine immediately retry at once,
they may all read version 101 again,
and only one succeeds next.
```

This creates a **retry storm**.

Common strategies:

- Bound attempts, e.g., **3 attempts** where business logic permits.
- After conflict, **re-read the real state**; never just increment expectedVersion in memory.
- Recompute changes from fresh data and re-validate business rules.
- Use **backoff with jitter** on automatic retries to desynchronize callers.
- Never retry unboundedly inside an HTTP flow with timeouts.
- Surface meaningful conflict details to users when merging is impossible.
- Track conflict rates by entity/tenant and operation group.

Pseudocode example:

```java
for (int attempt = 0; attempt < maxAttempts; attempt++) {
    Order current = repository.readCurrent(orderId, tenantId);

    Change change = domain.recalculate(current, command);

    if (!change.isStillValid()) {
        return BusinessRejected.INSTANCE;
    }

    WriteResult result =
        repository.compareAndUpdate(
            orderId,
            tenantId,
            current.version(),
            change
        );

    if (result.isApplied()) {
        return result;
    }

    backoffWithJitter(attempt);
}

return RetryBudgetExhausted.INSTANCE;
```

This is **pseudocode**, without real `backoffWithJitter` or repository implementations. What matters is that each iteration **re-reads, recomputes, and re-validates**, never repeating a blind write from an old snapshot.

Do not retry user edits to the same field by arbitrarily picking a winner if the product has no explicit policy for it.

## 16. OCC Does Not Equal Idempotency

**Optimistic locking** solves two writers trying to write from the same stale snapshot. **Idempotency** solves **the same request being resent** without executing the business effect twice.

Scenario:

```text
Client sends PayOrder(requestId=R1, expectedVersion=12).
Database commits: status=PAID, version=13.
Response is lost due to network timeout.

Client retries PayOrder(R1, expectedVersion=12).
Database returns version conflict.
```

Looking only at the conflict, the client might think payment failed even though the prior operation committed. Worse, if the client re-triggers an external payment charge before checking idempotency, it could double-charge.

### Idempotency Key

A workflow might store:

```json
{
  "operationId": "R1",
  "entityId": "O-500",
  "requestFingerprint": "canonical-hash",
  "status": "APPLIED",
  "resultVersion": 13
}
```

When the same `operationId` arrives again, the system returns **the committed result** instead of executing again. Ensure operation status and business state changes are bound atomically or via a sound recovery protocol—not merely saving operationId after an update with an unhandled crash window in between.

### Three Outcomes to Distinguish

- **Confirmed conflict:** database reports the version condition failed.
- **Confirmed write success:** client receives the commit result.
- **Unknown outcome:** timeout/disconnect after sending; unknown whether commit occurred.

The third case must be resolved via **read-back/operation status/idempotency**, never assumed to have definitely failed.

## 17. Updating Counters: When Is Full-Document CAS Unnecessary?

Suppose two requests both want to **increment view count by 1**:

```text
A reads views=10.
B reads views=10.
A computes views=11.
B computes views=11.
```

If they send unconditional PUTs of 11, one view is lost. Version-based OCC can detect the conflict, but there is a simpler solution when the business intent is simply independent increments:

MongoDB:

```javascript
db.articles.updateOne(
  { articleId: "A-1" },
  { $inc: { views: 1 } }
);
```

Redis:

```redis
INCR article:A-1:views
```

DynamoDB can use UpdateExpression with addition on a number, alongside any needed conditions.

**Atomic increment** avoids client-side read-modify-write for addition. However, if there is an invariant:

```text
stock >= quantity
AND stock must be deducted once per order R1
```

you need an appropriate **conditional update** and idempotency; an unconditional negative `$inc` is insufficient to prevent overselling or double deductions.

### Should Atomic Increments Bump Version?

Depends on the contract:

- If version represents **every entity change**, counter updates must increment version.
- If views is an independent metric that does not affect edited state, move the counter to a separate entity/key.
- If a writer updates views without bumping version while other paths rely on version to guard the entire state, the OCC contract breaks.

Never arbitrarily change version semantics just to reduce conflicts without cleanly separating invariants.

## 18. Whole-Document Version or Partial Versions?

Whole-document versioning is simple:

```json
{
  "customerId": "C-101",
  "phone": "0900000002",
  "address": "Quận 3",
  "preferences": {
    "language": "vi",
    "theme": "dark"
  },
  "version": 18
}
```

Advantage: one token protects all state in the document. Disadvantage: changing theme and changing phone conflict even if they are independent.

Some designs split the entity into:

```text
customer_profile:
    name, phone, address, profileVersion

customer_preferences:
    language, theme, preferenceVersion

customer_view_counter:
    views
```

Changing theme no longer contends with address updates. However, if an invariant depends on **profile + preferences**, you need a proper control protocol; splitting versions does not create a global transaction.

### Boundary Principle

Scope versions around **the aggregate whose invariants must be protected together**, field independence, and write frequency.

Do not add separate versions for every field just to reduce conflicts if doing so sacrifices the ability to enforce cross-field changes.

## 19. OCC and PATCH: Missing, Null, Replace

PATCH request:

```json
{
  "expectedVersion": 12,
  "shippingAddress": "28 Nguyễn Huệ"
}
```

If the API has **partial update** semantics, other fields must remain untouched. Avoid converting this payload into a full-document replacement.

Distinguish:

| Field state | Possible meaning |
| --- | --- |
| Field omitted | Do not modify the field in PATCH. |
| Explicit null | Set to null or remove, per the PATCH contract. |
| Empty string | Concrete value; may be invalid. |
| False/0 | Valid values to preserve, not missing. |

If an endpoint uses **JSON Merge Patch**, null means removing a member per RFC 7396, unlike a custom PATCH that stores null. Document the API explicitly.

### Validating Final State

Suppose stored data is:

```text
startAt = 10:00
endAt   = 12:00
version = 4
```

An update request with `startAt = 13:00` has a valid time format, yet breaks the invariant `startAt < endAt`. If the service reads data to validate, it must ensure the write applies only to the validated version. If the version changes, re-read and re-validate rather than writing stale assumptions.

## 20. Creating New Records and Preventing Identity Duplicates

A create operation has no existing record to compare a version against. Uniqueness must be guarded via primary keys or conditional inserts.

### MongoDB

```javascript
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);

db.orders.insertOne({
  tenantId: "T1",
  orderId: "O-500",
  status: "PENDING",
  version: NumberLong("1")
});
```

If two requests both insert `(T1,O-500)`, the unique index prevents two documents with the same identity within the constraint scope. One request gets a duplicate-key conflict to handle; never silently overwrite the existing document.

### DynamoDB

With PK/SK identifying the entity:

```text
PutItem:
    version = 1
    ConditionExpression = attribute_not_exists(PK)
```

This condition ensures the insert does not overwrite an existing item at the specified key. Make sure the key design matches the required uniqueness scope.

### Cassandra/ScyllaDB

A conditional insert can use LWT:

```sql
INSERT INTO profiles_by_id (
    tenant_id, profile_id, display_name, version
)
VALUES (?, ?, ?, 1)
IF NOT EXISTS;
```

LWT carries its own cost. When deduplication is unnecessary, other models may fit; never use a blind upsert for an entity where uniqueness and version are invariants.

## 21. Record Deletion and the ABA Problem

Suppose:

```text
T1: Client A reads customer C-101 version=7.
T2: Client B deletes C-101.
T3: System recreates C-101 with version=7.
T4: Client A UPDATE WHERE id=C-101 AND version=7.
```

If the system allows ID reuse and resets version, A's stale update can **accidentally match the new entity**. This is a variant of the **ABA problem**: state/tokens return to an identical value even though the lifecycle changed.

### How to Prevent It

- Avoid reusing IDs unless the domain requires it.
- Use a **generation/incarnation ID** alongside entityId.
- Keep tombstones or deletion markers long enough to block updates from old incarnations.
- Never arbitrarily reset version when recreating the same identity.
- For restores, require authorization and a new generation/version.

Example:

```json
{
  "customerId": "C-101",
  "generation": 4,
  "version": 1,
  "status": "ACTIVE"
}
```

Writers must check `(customerId, generation, version)` whenever IDs can be reused.

### Conditional Delete

MongoDB illustration:

```javascript
db.customers.deleteOne({
  tenantId: "T1",
  customerId: "C-101",
  version: NumberLong("7")
});
```

Versioned deletion prevents a stale client from deleting a modified document, though a **hard delete removes the current version**. If stale replays/updates or ID reuse can occur, a tombstone/generation policy is needed. With soft delete, you can update `status = DELETED` and increment version while blocking stale writers from reverting it to ACTIVE.

## 22. Version Overflow, Data Types, and Token Durability

If version is a monotonically increasing integer, pick a sufficiently wide range:

- Java `long` is signed 64-bit.
- MongoDB provides BSON int64 (`NumberLong`) and other numeric types.
- DynamoDB Number has service-specific precision/range rules.
- JavaScript `Number` loses precision on integers above `Number.MAX_SAFE_INTEGER`.
- Redis `HINCRBY` operates on integers within its supported range.
- Cassandra CQL `bigint` is typically used for versions larger than `int`.

Do not use floating-point types for versions if precision loss is possible. For JSON/APIs transmitting large versions, represent them as canonical integer strings if clients include JavaScript and versions can exceed safe integer bounds.

If a version risks overflow or needs a representation change, plan a conditional migration; never let the counter wrap around and match old tokens.

### Opaque Versions

Some systems use opaque tokens such as a **CAS token or ETag** instead of a direct counter. The key idea is that the client does not need to understand how the token is generated; it simply sends the token back to verify observed state. An integer `version` field is one implementation of OCC, not the only one.

## 23. Multi-Document Write Skew: Limits of a Single Version

A critical pitfall not to overlook: per-document OCC **does not automatically protect invariants spanning multiple documents**.

On-call schedule example:

```text
Invariant:
    Always at least one doctor on call.

Doctor A: onCall=true, version=5
Doctor B: onCall=true, version=8

Transaction T1 reads A/B, decides A can go off call.
Transaction T2 reads A/B, decides B can go off call.
```

If T1 only conditionally updates **A.version=5** and T2 only conditionally updates **B.version=8**, both can succeed. Both A and B end up off call, violating the invariant even though **no lost update occurred on either document**.

This is a variant of **write skew**.

### How to Handle It

Depending on the database and model:

- Place the invariant inside **one aggregate/item** so it has an atomic conditional update.
- Use transactions with appropriate isolation over the related documents/items.
- Maintain a shared **guard/version record** that every operation affecting the invariant must conditionally update.
- Design domain-appropriate locks/uniqueness or transactions.
- If choosing eventual consistency, explicitly document transient states and reconciliation/compensation workflows.

**Never** assume "every document has a version, so all concurrent operations are safe."

## 24. Active-Active Replication and Global Versions

In a single authoritative primary writer system, `version: 12 → 13` has a clear order. In a **multi-primary/active-active** setup where multiple Regions accept writes concurrently:

```text
Region A reads v12 -> writes v13_A.
Region B reads v12 -> writes v13_B.
Replication merges later.
```

If both Regions allow writes based on local version 12, a single integer `13` is insufficient to express global ordering and conflict.

Check:

- Are conditional writes arbitrated **by one authority** or independently per Region?
- Does the database resolve conflicts via last-writer-wins, timestamps, vector clocks, CRDTs, or another policy?
- Can concurrent writes to the same logical entity be accepted in two Regions?
- Are versions issued by a cluster/global protocol or local counters?
- During failover, how lagged might replicas read by clients be?
- Does this operation require external consistency/serializability?

In some designs, **single-writer per entity/partition** keeps scalar OCC simple. If true multi-writer is needed, pick a conflict resolution technique suited to the system—never slap on a version field and assume cross-Region safety.

## 25. Caches and Replica Lag Causing Spurious Conflicts

Suppose source version = 13 while a cache/read replica still returns version = 12. A client reads v12 and sends a conditional update to the source:

```text
Client reads cache: v12
Source current:     v13

PATCH expectedVersion=12:
    -> conflict
```

This is not necessarily a bug; OCC prevented overwriting newer data. However, if the cache lags severely, users hit frequent conflicts and poor UX.

Possible mitigations:

- Read version from the source or an appropriately consistent read path when starting an edit.
- Invalidate/version caches properly on write.
- Return the latest representation after a successful update.
- Monitor replica lag and cache age.
- Never force clients to bump expectedVersion without reloading data.
- If using read-your-writes, coordinate sessions/tokens appropriately.

**OCC protects correctness, but does not guarantee good UX** if read paths routinely serve stale versions.

## 26. Security: Version Does Not Replace Authorization

A client knowing `version=13` does not mean it is authorized to edit that entity. Update filters must include **trusted identity and tenant scope**, and authorization must verify permissions.

Broken filter example:

```javascript
db.orders.updateOne(
  { orderId: "O-500", version: 13 },
  { $set: { status: "PAID" }, $inc: { version: 1 } }
);
```

If `orderId` is only unique per tenant and the request lacks a tenant filter, there is a risk of updating the wrong object. Also, never let external callers supply `tenantId`, `status`, `role`, or `version` unchecked in the payload.

An API must:

1. Authenticate the caller.
2. Derive tenant/ownership from a trusted source.
3. Authorize field edits and state transitions.
4. Validate expectedVersion.
5. Execute a conditional write with the exact identity and version.
6. Avoid leaking cross-tenant data when distinguishing conflict vs. not-found.
7. Log requestId, version, and error codes cleanly; avoid unnecessary PII in logs.

Version is not a secret security token. It is a concurrency precondition.

## 27. Designing Useful Conflict Responses

Example response when the API uses business error 409:

```json
{
  "error": "VERSION_CONFLICT",
  "message": "Resource has changed since it was read",
  "resourceId": "O-500",
  "expectedVersion": 12,
  "currentVersion": 13,
  "requestId": "req-456",
  "resolution": "REFETCH_AND_REVIEW"
}
```

Return `currentVersion` or newer data only if the caller is authorized to view the resource. You may return the **current representation** to aid UI merging, or provide a reload endpoint.

### UI Can Handle Three Cases

**Editing an independent field:** display the latest value and let the user reapply their intended change.

**Editing the same field:** display conflicting values side by side and ask for a decision; never silently apply last-write-wins.

**Executing a state transition:** reject if the current state no longer permits the rule, e.g., paying an already CANCELLED order.

Avoid having the UI auto-retry indefinitely or hide all conflicts, as that defeats OCC's main benefit: **surfacing changes that need review**.

## 28. Migration When Legacy Data Lacks a Version

A legacy collection may contain:

```json
{
  "orderId": "O-100",
  "status": "PENDING"
}
```

while new code expects `version`. If you immediately start filtering `version=1`, legacy records lacking this field will not match and cannot be updated.

A compatibility plan:

1. **Audit** records missing version, null, strings, or incompatible numeric types.
2. Decide an **initial version** for legacy data, e.g., 1, and its impact on active writers.
3. Upgrade all new write paths to use the version contract.
4. Backfill the field on legacy data using conditional updates matching missing/old schema.
5. Handle races between backfill and new writers using expected state/version.
6. Monitor conflicts, skipped records, and serializer errors.
7. Tighten validation once both data and writers are compatible.
8. Never omit version from scripts, admin tools, or batch jobs.

MongoDB illustration showing only a basic backfill step:

```javascript
db.orders.updateMany(
  {
    version: { $exists: false }
  },
  {
    $set: { version: NumberLong("1") }
  }
);
```

This is **not a universally safe runbook** when old and new writers coexist in production. You must orchestrate the rollout, check write conflicts, avoid overwriting existing versions, and ensure all writes during migration remain protected.

### Do Not Apply Defaults Blindly

If `version: null` indicates corrupt data, it is not automatically equivalent to missing. If an older script wrote version as string `"1"`, normalize types deliberately rather than assuming numeric comparisons work properly.

## 29. Observing Contention and Retries in Production

Useful metrics:

```text
optimistic_update_attempts_total
optimistic_update_applied_total
optimistic_update_conflicts_total
optimistic_update_retries_total
optimistic_update_retry_exhausted_total

conditional_write_latency_p50_p95_p99
read_to_write_gap_ms
time_since_version_read_ms

idempotency_duplicate_requests_total
unknown_write_outcomes_total
operation_status_reconciliation_total

hot_entity_conflicts_by_bucket
per_tenant_conflict_ratio
conditional_transaction_cost
```

Per-entity-ID metrics can cause **high cardinality or expose sensitive info**. Use buckets, tenant groupings, or policy-compliant sampling instead of putting every ID into time-series labels.

### Analyzing Conflict Rate

\[
\text{Conflict rate} =
\frac{\text{Conditional writes rejected due to version}}
{\text{Total conditional write attempts}}
\]

Exclude or categorize non-version failures like authorization denials, missing resources, or failed business predicates. If a ConditionExpression checks both version and status and the API only sees a generic condition failure, provide safe classification so metrics do not misrepresent reality.

A high conflict rate can signal:

- An overly hot entity.
- Users keeping edit forms open too long.
- Caches/replicas serving stale versions.
- Synchronized retries causing storms.
- Overly broad aggregate boundaries.
- Writers not updating version consistently.
- A workflow that should use an atomic primitive instead of read-modify-write.

## 30. When to Choose a Different Technique

| Workload | Is version-based OCC suitable? | Additional considerations |
| --- | --- | --- |
| Users editing profiles | Very suitable for detecting others' edits | UI conflict/merge |
| Versioned configuration edits | Suitable | Audit, ETag/If-Match |
| Order status changes | Suitable, but needs state predicates | Idempotency, transactions |
| Continuously incrementing counters | May cause excessive conflicts | Atomic increments |
| Inventory with non-negative constraint | Can combine with version | Conditional decrement & idempotency |
| Multi-writer data on a hot key | Risk of retry storms | Partition/aggregate split, queue serialization |
| Independent updates to different fields | Whole-document version may be too coarse | Field-level merge, split aggregates |
| Cross-document invariants | Per-document version is insufficient | Transactions/guard items/protocols |
| Multi-primary active-active | Local scalar version may be insufficient | Single authority, vector clocks/CRDT/conflict resolution |
| Append-only event workloads | Can use dedicated sequence numbers | Expected stream revision, idempotent append |

The choice depends not only on request volume, but on **whether operations commute semantically**. Two independent additions differ from two users editing the same shipping address.

## 31. Concurrency Testing Matrix

An OCC test suite must not stop at a single successful request. You must actively induce races.

| Scenario | Setup | Expected Outcome |
| --- | --- | --- |
| Normal update | Read v7, update v7 | Succeeds, becomes v8 |
| Stale version | Current v8, expected v7 | Rejected, data unchanged |
| Two writers on same version | A/B both read v7 | Only one conditional update for v7 succeeds |
| Two different fields | A/B edit two fields from v7 | One conflicts; merge only if domain permits |
| Same-field conflict | Two different addresses | No silent lost update |
| Missing document | Versioned update for nonexistent ID | No stale upsert |
| Wrong tenant | Same ID/version, different tenant | Must not touch other tenant's data |
| Explicit null | PATCH with null | Follows contract, no blind defaults |
| No-op update | Value equals current value | Follows defined version policy |
| Delete then stale update | Delete v7, then PATCH v7 | Must not resurrect old document |
| Delete/recreate same ID | Generation changes | Stale writer blocked |
| Retry after timeout | Request committed, response lost | Side effect not executed twice |
| Retry storm | Many writers contend on hot key | Bounded retries and metrics |
| Multi-document invariant | Two writers edit two records | Never claim safety solely from separate versions |
| Replica lag | Client reads stale version | Safe conflict, no overwrite |
| Version overflow/type mismatch | Out-of-range token or wrong type | Rejected or controlled migration |

### Reproducible Concurrency Test Scenario

```text
Given:
    profile version = 10

Barrier:
    Worker A reads version 10.
    Worker B reads version 10.
    Both pause before conditional write.

Release:
    A updates phone WHERE version=10.
    B updates address WHERE version=10.

Assert:
    exactly 1 request applied.
    final version = 11.
    losing request's data is not overwritten in.
    losing request receives structured conflict.
```

Tests must run **against a real database or integration environment with equivalent semantics**, not a mocked repository that always returns success. To verify storage behavior, test failure injection (lost responses, restarts/failovers) safely.

## 32. Business Example: Avoiding Lost Edits During Order Review

Initial state:

```json
{
  "tenantId": "T1",
  "orderId": "O-501",
  "status": "PENDING",
  "shippingAddress": "Old address",
  "version": 4
}
```

Two flows:

```text
Support agent:
    Reads v4.
    Wants to edit shippingAddress.

Payment service:
    Reads v4.
    Wants to transition status PENDING -> PAID.
```

If both use unconditional full-document replacement, either the address or payment status could be lost.

### Implementation

**Support flow:**

```text
Conditional update:
    identity = (T1, O-501)
    expectedVersion = 4
    SET shippingAddress = ...
    INC version
```

**Payment flow:**

```text
Conditional update:
    identity = (T1, O-501)
    expectedVersion = 4
    AND status = PENDING
    SET status = PAID
    INC version
```

Suppose payment wins first, moving version to 5. Support receives a conflict. The application can re-read v5, verify whether editing the address is still permitted after PAID, and submit a request with expectedVersion=5. **Never** force the edit through if business rules forbid changing the address after payment.

### Payment Requires Idempotency

In the payment workflow, the database version is one layer protecting order state. The **external payment charge** requires its own operationId and gateway/workflow idempotency mechanism. If a response times out, never blindly charge again just because of a version conflict.

## 33. Acceptance Criteria for an OCC Design

Example verifiable criteria:

| ID | Criterion | Verification Method |
| --- | --- | --- |
| AC-01 | Never accept two writes with the same expectedVersion on one entity generation | Barrier/concurrency test |
| AC-02 | Version increments by exactly one step per commit per policy | Post-update readback |
| AC-03 | Losing update leaves payload unchanged | Compare snapshots before/after conflict |
| AC-04 | Client cannot assign new version arbitrarily | Request tampering test |
| AC-05 | Wrong tenant cannot update | Authorization integration test |
| AC-06 | Never upsert when expected entity is absent | Delete/stale update test |
| AC-07 | Successful response includes new version | API contract test |
| AC-08 | Conflicts return stable error codes without leaking unauthorized data | API/security test |
| AC-09 | Retrying after unknown outcome causes no duplicate side effects | Timeout/idempotency test |
| AC-10 | Background jobs and batch writes also increment version | Mixed writer test |
| AC-11 | Tokens do not reset when IDs are reused | Generation/ABA test |
| AC-12 | Conflict rate and exhausted retries are observable | Monitoring test |
| AC-13 | Cross-document invariants have dedicated mechanisms | Write-skew test |
| AC-14 | Failover/replication does not break documented expectedVersion semantics | Failure/consistency test |

Thresholds like maximum conflict rate, retry count, or p99 latency must be set per actual workload, never guessed from generic defaults.

## 34. Implementation Checklist

```text
[ ] Entity has stable identity and clear tenant scope.
[ ] Version has consistent type, initial value, and increment rule.
[ ] Every writer goes through conditional updates or an equivalent protocol.
[ ] Version check and update execute atomically at the database.
[ ] Version is updated together with the committed fields.
[ ] Clients cannot arbitrarily alter version or sensitive fields.
[ ] Return new version on success; define a clear conflict contract.
[ ] Distinguish conflict, not-found, forbidden, and business rejection.
[ ] PATCH/replace and null/missing semantics are documented.
[ ] Retries are bounded, re-read, and recompute from fresh state.
[ ] Unknown outcomes are handled via idempotency/readback.
[ ] Delete/recreate is guarded via tombstones or generations.
[ ] Migrations for records missing or having wrong-typed versions are planned.
[ ] Never claim single-document version protects all cross-document invariants.
[ ] Replica lag, active-active, and consistency have been evaluated.
[ ] Tests cover concurrency, failover, timeouts, and monitoring.
```

## Conclusion

**Optimistic locking with a version field** is a practical way to detect and prevent **lost updates** in NoSQL: the client reads data along with its version, the server executes a **conditional write against expectedVersion**, and only upon success does it increment the version. Comparison and update must be **executed atomically by the database**; merely adding a version field while still overwriting unconditionally provides zero protection.

MongoDB can combine a version filter with `$inc`, DynamoDB offers **ConditionExpression**, Cassandra/ScyllaDB uses **LWT** when appropriate, and Redis provides **WATCH/MULTI/EXEC** or scripts to eliminate the check–write gap. The API layer can use expectedVersion or **HTTP ETag/If-Match** to surface conflicts cleanly.

OCC does not replace **authorization, idempotency, multi-record transactions, state validation, or multi-primary synchronization protocols**. A sound design handles conflicts properly, avoids blind retries, keeps versioning consistent across all write paths, and tests real contention between two concurrent writers. The ultimate goal is not merely making requests succeed, but **never losing committed changes and always reacting safely when state has changed since it was read**.
