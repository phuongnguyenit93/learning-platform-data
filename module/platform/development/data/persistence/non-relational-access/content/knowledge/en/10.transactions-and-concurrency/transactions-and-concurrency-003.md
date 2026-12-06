# Conditional Writes, Compare-and-Set, and Version Fields

## 1. The Problem: Two Writers Modifying the Same Data

In NoSQL systems, a Java application often has multiple HTTP requests, event consumers, or background jobs concurrently reading and modifying the same entity. If each task performs **read → compute → overwrite** without checking whether the state it read is still valid, one writer's update can be lost.

Suppose product `P-101` has the name "Áo xanh" and field `version = 7`.

```text
T0  A reads: name="Áo xanh", version=7
T1  B reads: name="Áo xanh", version=7
T2  A writes: name="Áo navy"
T3  B writes: name="Áo đen"
T4  Store has: name="Áo đen" — A's change was overwritten
```

If both A and B perform an **unconditional write**, the final result depends on the order of writes. This is a form of **lost update**.

This lesson belongs to the **Transactions and Concurrency** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Its direct topic is **conditional writes, compare-and-set (CAS), and version fields** when accessing document, key–value, wide-column, and graph stores in Java with MongoDB, Redis, Cassandra, and Neo4j.

After this lesson, you will be able to:

1. Describe the steps of **optimistic concurrency control (OCC)** and the difference between CAS and ordinary overwrites.
2. Design a `version` field and handle `expectedVersion` without letting concurrent operations overwrite backward.
3. Understand the atomicity limits and APIs of MongoDB conditional updates, Redis Lua/`WATCH`, Cassandra LWT, and Neo4j transactions.
4. Distinguish **not found**, **conflict**, **applied write**, and **indeterminate outcome** after a timeout.
5. Build Java contracts, retry/idempotency policies, and race-condition tests.

## 2. What Does CAS Solve?

**Compare-and-set** applies a change **only if the current value satisfies a known condition** at the moment the storage engine executes the operation.

Conceptual model:

```text
compareAndSet(key, expected, newValue):
    if currentValue(key) == expected:
        currentValue(key) = newValue
        return APPLIED
    else:
        return CONFLICT
```

The **condition check and update** must execute within the same appropriate atomic boundary. If Java calls `get`, then compares, and then calls `set` separately, another request can interleave between the two steps.

### 2.1. Value-Based CAS vs. Version-Based CAS

There are two common forms:

- **Value comparison:** only change `name` if it currently equals "Áo xanh".
- **Version comparison:** only change the document if `version == 7`, then increment `version` to 8.

Comparing the entire value is cumbersome when an entity has many attributes or when serialization varies. A **monotonic version field** is usually easier to manage because it represents a single accepted state change.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant DB as Data store
    A->>DB: read(P-101) -> version 7
    B->>DB: read(P-101) -> version 7
    A->>DB: update WHERE version=7, SET version=8
    DB-->>A: APPLIED
    B->>DB: update WHERE version=7, SET version=8
    DB-->>B: CONFLICT (currently version 8)
```

In this example, only **one** operation using the same `expectedVersion=7` is applied. The remaining request must reload the state and decide what to do next based on **business intent**, rather than overwriting blindly.

### 2.2. Optimistic Concurrency Differs From Pessimistic Locking

| Concurrency control approach | Mechanism | Best suited for | Trade-offs |
| --- | --- | --- | --- |
| **Optimistic (OCC/CAS)** | Allows parallel reads; checks version on write | Low contention, short operations | On conflict, must reject or recompute |
| **Pessimistic locking** | Holds a lock before/during read and modification | High contention or when work must be serialized | Lock wait, deadlocks, reduced concurrency |
| **Atomic operation** | Uses a single command like increment/append/conditional update | Invariants expressible in one command | Does not automatically span multiple stores |
| **Single-writer / queue** | One execution stream processes updates sequentially per key | Can serialize a group of commands | Requires partitioning, backpressure handling, and failover |

CAS is not a cure-all for every problem. An atomic counter increment can be simpler than reading and running CAS; a multi-record invariant may require a transaction or data redesign.

## 3. Why Just "Reading Before Writing" Is Not Enough

A mistake-prone Java example:

```java
Product current = repository.findById("P-101");
if (current.version() == expectedVersion) {
    repository.save(current.withName("Áo đen"));
}
```

This is a **check-then-act race**:

1. Java checks `version` at read time.
2. Another request updates the store and increments the version.
3. Java still invokes an unconditional `save`, overwriting the newer data.

To be correct, **the condition must accompany the write operation and be executed atomically by the store**, such as `UPDATE ... IF version=?`, `updateOne` with a version filter, a Redis Lua script, or a transaction with locking and checking in the right place.

Even if Java places `synchronized` around the method, that only coordinates threads **within the same JVM/lock object**. When running 12 application replicas, each JVM has its own lock; `synchronized` does not create distributed CAS.

## 4. Designing the `version` Field and Invariants

A source document/record sample:

```json
{
  "_id": "P-101",
  "name": "Áo xanh",
  "priceVnd": 100000,
  "version": 7
}
```

Recommended rules:

- `version` is created alongside the entity, e.g., initialized to 0 or 1 and **kept consistent**.
- For every protected change, a successful write **increments version exactly once** (or follows a published monotonic rule).
- The client sends `expectedVersion` as the version it read, rather than fabricating a new version from system time.
- The store checks `version == expectedVersion` **at update time**.
- When the condition fails, return `CONFLICT`; do not silently overwrite.
- No secondary write path may bypass the version rule, including migration scripts, background jobs, and update consumers.
- If idempotency is needed for the same request, **`version` alone is not enough**; an `operationId`/request ID with durable outcome storage is required.

### 4.1. Which Version Should Be Updated?

There are two strategies:

**Single version per aggregate:** Every change owned by an entity/aggregate competes on the same version number. Easy to detect lost updates, though frequently editing independent attributes can cause many conflicts.

**Version per attribute group:** For example, separate `profileVersion` and `inventoryVersion`. Reduces false conflicts, yet requires knowing which invariants must be observed together. If a price update depends on stock quantity, splitting versions arbitrarily can break the invariant.

Choose version granularity based on **business correctness boundaries**, not solely to reduce conflict counts.

### 4.2. Do Not Use Timestamps as the Default CAS Token

`updatedAt` can be useful for observability, but if used as a version stamp:

- Two writes can collide within the same timestamp resolution.
- Multiple nodes can experience clock skew.
- Timezone/precision conversions across JSON, Java, and the store can truncate sub-precision bits.
- A client-supplied timestamp does not reflect actual commit order.

A monotonically incremented integer version or a source-owned opaque token is usually safer. For a `long` version, you must still consider long-term overflow and avoid resetting the version after deleting/recreating the same ID.

## 5. Java Contract: Outcomes Must Be Clearly Distinguished

Instead of `void save(Product p)` with no stated condition, a port can express the outcomes explicitly:

```java
public record RenameCommand(
    String productId,
    String newName,
    long expectedVersion,
    String operationId
) {}

public enum WriteOutcome {
    APPLIED,
    NOT_FOUND,
    VERSION_CONFLICT,
    REJECTED,
    UNKNOWN
}

public record RenameResult(
    WriteOutcome outcome,
    Long resultingVersion
) {}

public interface ProductCommandPort {
    RenameResult renameIfVersionMatches(RenameCommand command);
}
```

`UNKNOWN` indicates **it has not been verified whether the operation committed** after a network error/timeout. Do not automatically turn `UNKNOWN` into `VERSION_CONFLICT` merely because a subsequent read sees a different version; that change could have been performed by **the timed-out request itself** or by someone else.

When you need to know exactly which request was applied, the port must have or coordinate with a mechanism that **persists `operationId` and its result** durably within an appropriate transactional boundary.

### 5.1. How Should Controllers and Services Handle Conflicts?

- `APPLIED`: return success with the new version.
- `NOT_FOUND`: return "entity not found," if the API allows disclosing that information.
- `VERSION_CONFLICT`: return conflict (typically `HTTP 409`), along with guidance to reload/merge.
- `REJECTED`: invalid business condition or input.
- `UNKNOWN`: state requiring verification/idempotency; do not assert "not written."

For REST, **ETag/If-Match** can serve as the HTTP concurrency protocol; the adapter must still translate that condition into real CAS in the store. You cannot merely check `If-Match` in the controller and then perform an unconditional write.

## 6. MongoDB: Putting the Version Filter Inside the Same Update Operation

MongoDB has atomic update semantics for **a single document**, making CAS on document fields relatively straightforward.

### 6.1. Java Sync Driver Example

Assume the `products` collection has unique String `_id` values and an always-present BSON Int64 `version` field.

```java
public RenameResult renameInMongo(
    MongoCollection<Document> products,
    RenameCommand command
) {
    long nextVersion = Math.addExact(command.expectedVersion(), 1L);

    Document updated = products.findOneAndUpdate(
        Filters.and(
            Filters.eq("_id", command.productId()),
            Filters.eq("version", command.expectedVersion())
        ),
        Updates.combine(
            Updates.set("name", command.newName()),
            Updates.inc("version", 1L)
        ),
        new FindOneAndUpdateOptions()
            .returnDocument(ReturnDocument.AFTER)
    );

    if (updated != null) {
        return new RenameResult(
            WriteOutcome.APPLIED,
            updated.getLong("version")
        );
    }

    // No match could mean missing ID or changed version.
    Document current = products.find(
        Filters.eq("_id", command.productId())
    ).first();

    return new RenameResult(
        current == null
            ? WriteOutcome.NOT_FOUND
            : WriteOutcome.VERSION_CONFLICT,
        current == null ? null : current.getLong("version")
    );
}
```

Key point: both the `_id` **and** `version` filters are evaluated by the server as part of the update operation. If A has already incremented version from 7 to 8, B carrying `expectedVersion=7` cannot modify that document.

**Limitations of the example:** re-reading after a non-matching update is used to classify the failure, yet the state may continue changing between the two operations. That provides diagnostic information at re-read time, not an immutable snapshot. The code does not yet handle driver exceptions, unknown write outcomes, idempotency, or timeouts; production adapters must add those.

### 6.2. Why Use `MatchedCount` Rather Than Only `ModifiedCount`?

With `updateOne`:

```java
UpdateResult result = products.updateOne(
    Filters.and(
        Filters.eq("_id", id),
        Filters.eq("version", expectedVersion)
    ),
    Updates.combine(
        Updates.set("name", newName),
        Updates.inc("version", 1L)
    )
);

if (result.getMatchedCount() == 1L) {
    // Condition matched and operation was acknowledged per
    // write concern; version increment was requested.
} else {
    // No match: must distinguish NOT_FOUND and CONFLICT.
}
```

`ModifiedCount` is not always the sole indicator you can use to infer business outcome: an update setting fields to their existing values can match without modifying data if version is not incremented; certain operations/driver conditions also have distinct semantics. With explicit version-incrementing CAS, `MatchedCount` expresses whether the condition was accepted.

### 6.3. Field-Based Conditions Instead of Version

In some use cases, you can write conditionally directly:

```java
UpdateResult result = products.updateOne(
    Filters.and(
        Filters.eq("_id", id),
        Filters.eq("status", "PENDING")
    ),
    Updates.set("status", "APPROVED")
);
```

This is sensible if you only need to transition `PENDING -> APPROVED` and that condition sufficiently represents the invariant. If the status can return to `PENDING` after multiple transitions, consider the **ABA problem** covered later.

### 6.4. Writing the Product and Outbox

If after renaming you must notify Redis to evict cache or Neo4j to update a projection, a MongoDB transaction can write **the source document and the outbox event** together. Both the version check and event write must occur in the same transaction on a MongoDB deployment supporting transactions.

Do not replace it with:

```java
// NOT an atomic transaction across two systems:
products.updateOne(...);
redis.del("product:" + id);
neo4jProjection.updateName(...);
```

When Redis or Neo4j fails, MongoDB may already have committed. Use outbox/events and idempotent consumers if replicas accept asynchronous synchronization.

## 7. Redis: CAS With Lua Scripts or WATCH/MULTI/EXEC

Redis is a key–value store; there is no generic `compareAndSet(key, expected, newValue)` operation across every data structure and deployment. Two common approaches are **Lua scripts** running atomically on the server (within supported scope) or **optimistic transactions** with `WATCH`.

### 7.1. A Script Updating a Redis Hash by Version

Assume each product is a Hash at `product:P-101`:

```text
HGETALL product:P-101
  name     -> "Áo xanh"
  version  -> "7"
```

Lua script:

```lua
-- KEYS[1] = product hash key
-- ARGV[1] = expectedVersion as string
-- ARGV[2] = newName
-- ARGV[3] = nextVersion as string

local current = redis.call('HGET', KEYS[1], 'version')

if not current then
    return -1 -- NOT_FOUND (or hash lacks version)
end

if current ~= ARGV[1] then
    return 0 -- VERSION_CONFLICT
end

redis.call(
    'HSET', KEYS[1],
    'name', ARGV[2],
    'version', ARGV[3]
)

return 1 -- APPLIED
```

A Redis script executes atomically with respect to other commands on the executing instance, preventing another client from interleaving between comparison and write. However, Redis Lua **is not a transaction with arbitrary rollback**: if the script already executed some write commands and then hits a runtime error in a later command, earlier side effects may persist. The script above intentionally performs checks first and writes both fields in **a single HSET command**.

### 7.2. Calling Lua From Lettuce

Synchronous Lettuce API example (imports omitted, Redis connection created at bootstrap):

```java
static WriteOutcome casRedisName(
    RedisCommands<String, String> commands,
    String redisKey,
    long expectedVersion,
    String newName
) {
    long nextVersion = Math.addExact(expectedVersion, 1L);

    Long code = commands.eval(
        CAS_SCRIPT,
        ScriptOutputType.INTEGER,
        new String[] {redisKey},
        Long.toString(expectedVersion),
        newName,
        Long.toString(nextVersion)
    );

    if (code == 1L) return WriteOutcome.APPLIED;
    if (code == 0L) return WriteOutcome.VERSION_CONFLICT;
    if (code == -1L) return WriteOutcome.NOT_FOUND;

    throw new IllegalStateException("Unexpected Redis CAS result");
}
```

`CAS_SCRIPT` is a string containing the script above, supplied by the application. Comparing version strings and computing `nextVersion` in Java avoids relying on how Lua handles large integers; **all writers must store the exact same canonical decimal integer string format**. If a Hash has an invalid version, classify it as a data error rather than treating it as a normal conflict.

**Redis Cluster:** scripts operating on multiple keys have hash-slot constraints; this example uses only **one** key. It does not create CAS across multiple slots and does not turn asynchronous replication into guaranteed durability.

### 7.3. `WATCH`, `MULTI`, and `EXEC`

Another approach:

1. Use a Redis connection **isolated to the unit of work**.
2. `WATCH key`.
3. Read `version`, compare with `expectedVersion`.
4. If matched, `MULTI`; enqueue update commands into the transaction queue.
5. `EXEC`; if the key changed before `EXEC`, the transaction is aborted per `WATCH` semantics.
6. `UNWATCH` or close the context as needed; return the connection to the pool per contract.

```text
WATCH product:P-101
HGET product:P-101 version   -> 7
MULTI
HSET product:P-101 name "Áo navy" version "8"
EXEC                          -> succeeds or aborted
```

Do not share a `WATCH/MULTI/EXEC` connection across threads allowing interleaved commands, because transaction and watch state are bound to the connection. `EXEC` returns results/cancellation per the API; you must check them rather than assuming a write succeeded merely because the call did not throw an exception. `WATCH` by itself cannot roll back multi-store transactions.

### 7.4. Redis as Cache or System of Record?

CAS on a Redis Hash can protect changes **inside Redis**, yet if MongoDB is the source of truth, performing CAS on MongoDB and Redis simultaneously has no shared transaction. Two stores should not independently decide the authoritative version.

If Redis is a cache, typically modify the source in MongoDB and then **invalidate/refresh the cache** via an appropriate mechanism; the version in the cache helps prevent stale replica overwrites. If Redis is chosen as the source for a specific counter or state, consider replication, failover, persistence, and the possibility of losing acknowledged writes.

## 8. Cassandra: Compare-and-Set via Lightweight Transactions (LWT)

Cassandra supports conditional operations in CQL via `IF`, commonly known as **Lightweight Transactions (LWT)**. This is a consensus mechanism for supported conditions, unlike regular timestamp-based writes or a multi-table SQL transaction.

### 8.1. Schema and CQL

Suppose the table is:

```sql
CREATE TABLE product_by_id (
    product_id text PRIMARY KEY,
    name text,
    version bigint
);
```

Conditional write:

```sql
UPDATE product_by_id
SET name = 'Áo navy', version = 8
WHERE product_id = 'P-101'
IF version = 7;
```

If `version = 7` holds within the LWT boundary for the relevant row/partition, the update is applied. Otherwise, the server returns `[applied] = false`; do not treat it as success merely because `execute` returned a `ResultSet`.

### 8.2. Java Driver 4.x

```java
PreparedStatement cas = session.prepare(
    "UPDATE product_by_id " +
    "SET name = ?, version = ? " +
    "WHERE product_id = ? IF version = ?"
);

long next = Math.addExact(expectedVersion, 1L);

BoundStatement statement = cas.bind(
        newName, next, productId, expectedVersion
    )
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    )
    .setSerialConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_SERIAL
    );

Row row = session.execute(statement).one();
if (row == null) {
    throw new IllegalStateException("Missing LWT response");
}

boolean applied = row.getBoolean("[applied]");
if (applied) {
    // Write was accepted per chosen CL.
} else {
    // Condition not met; returned columns may be inspected
    // per schema/driver to describe the conflict.
}
```

`LOCAL_SERIAL` applies to the consensus phase of the conditional operation per topology; `LOCAL_QUORUM` is the regular consistency level for the write. Do not copy a CL pair mechanically: evaluate replication factor, datacenters, availability, correctness requirements, and real cost. `CqlSession` must be shared, and prepared statements should be reused.

### 8.3. Conditional Creation

CAS to create an object when absent can use:

```sql
INSERT INTO product_by_id (product_id, name, version)
VALUES ('P-101', 'Áo xanh', 1)
IF NOT EXISTS;
```

The application must read `[applied]`. Version initialization should align with subsequent update CAS. Do not interpret `UPDATE ... IF version = 0` as "create if absent"; conditions on non-existent rows have different semantics.

### 8.4. LWT Has Overhead and Boundaries

- LWT requires a consensus protocol, incurring higher latency/throughput costs than regular writes in many cases.
- Conditions apply within the partition model and CQL capabilities; **they do not create a general ACID transaction across multiple partitions**.
- Do not mix regular unconditional writes with LWT on the same versioned state without a verified strategy: one write path bypassing CAS can break the invariant.
- A timeout on an LWT does not prove "not applied"; the client may simply have missed the final result. You need retry/reconciliation by ID and state.

### 8.5. When to Avoid LWT?

If only appending an immutable event under a stable `eventId`, key design and duplicate handling can be used instead of LWT on every write. If every request on a hot partition performs CAS on the same version number, throughput is bottlenecked by contention; revisit aggregate boundaries, sharding, or algorithms rather than merely adding nodes.

## 9. Neo4j: Version Conditions in Cypher and Locking Concerns

Neo4j has ACID transactions within a database and allows checking a version before updating a node. However, pay close attention to **when the condition is evaluated relative to when the write lock is acquired**.

### 9.1. Cypher Expressing the Intent

```cypher
MATCH (p:Product {id: $productId})
WHERE p.version = $expectedVersion
SET p.name = $newName,
    p.version = $nextVersion
RETURN p.id AS id, p.version AS version
```

This is a readable way to express "update node when version matches." However, **do not assume simply putting `WHERE` before `SET` proves linearizable CAS under all concurrent histories**: how the query planner evaluates properties and when locks are taken can matter. When an application must strictly prevent lost updates, ensure **the write lock is acquired before reading/checking the protected version**, or use an update/extension with an atomic contract verified by concurrency tests on the deployed Neo4j version.

One approach is placing **lock acquisition, version check, and node modification in the same transaction**, rather than splitting into two read/write transactions.

### 9.2. Java Example Illustrating Locking Before Comparing

The snippet below uses a technical property `_casGuard` to trigger a write operation on the node inside the transaction, thereby requesting a lock on the node before querying the version. This is an illustrative strategy to **force the version read in the later statement to occur after the lock-acquiring write**, at the cost of write amplification; it must be tested against the actual Neo4j version and no other writer may bypass the same rule.

```java
public WriteOutcome renameInGraph(
    Driver driver,
    String productId,
    String newName,
    long expectedVersion
) {
    long nextVersion = Math.addExact(expectedVersion, 1L);

    try (Session session = driver.session()) {
        return session.executeWrite(tx -> {
            // This write step acquires a write lock on the node, held for the transaction.
            Result lock = tx.run(
                "MATCH (p:Product {id: $id}) " +
                "SET p._casGuard = coalesce(p._casGuard, 0) + 1 " +
                "RETURN p.id AS id",
                Map.of("id", productId)
            );

            if (!lock.hasNext()) {
                return WriteOutcome.NOT_FOUND;
            }
            lock.consume();

            Result changed = tx.run(
                "MATCH (p:Product {id: $id}) " +
                "WHERE p.version = $expected " +
                "SET p.name = $name, p.version = $next " +
                "RETURN p.version AS version",
                Map.of(
                    "id", productId,
                    "expected", expectedVersion,
                    "name", newName,
                    "next", nextVersion
                )
            );

            if (!changed.hasNext()) {
                // Do not commit the _casGuard change when CAS fails.
                throw new VersionConflictException();
            }
            changed.consume();
            return WriteOutcome.APPLIED;
        });
    } catch (VersionConflictException conflict) {
        return WriteOutcome.VERSION_CONFLICT;
    }
}
```

`VersionConflictException` is a **project-defined business exception** (not a standard driver class). Throwing an exception inside the callback rolls back the transaction, including the `_casGuard` modification from the locking step. Returning `VERSION_CONFLICT` without rolling back could unintentionally commit the `_casGuard` update.

**Important preconditions:** the example assumes a uniqueness constraint on `Product.id`, the presence of a valid `version`, and that all operations modifying the same node follow an appropriate concurrency strategy. Other strategies may use transactions/procedures with explicit guarantees; avoid adding technical lock properties unnecessarily since they increase writes and contention.

### 9.3. Uniqueness Constraints Do Not Replace CAS

```cypher
CREATE CONSTRAINT product_id_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.id IS UNIQUE;
```

This constraint ensures one ID cannot be assigned to two different product nodes. Yet it does **not** protect the condition "update only when version = 7." Uniqueness and CAS solve **two different problems**.

### 9.4. Managed Transaction Callbacks Can Be Retried

`executeWrite` may re-run the callback on retryable errors per driver mechanics. Do not call payment services, send emails, or emit events to a broker directly inside the callback if those side effects are not idempotent.

A Neo4j transaction only covers changes inside Neo4j; it cannot roll back committed MongoDB or Redis changes.

## 10. The ABA Problem: Value Returns to Old State While State Has Changed

CAS that compares only **values** can miss a sequence of changes that returns to the original value (*ABA problem*).

```text
T0: status = ACTIVE
T1: A reads status = ACTIVE
T2: B changes ACTIVE -> PAUSED
T3: B changes PAUSED -> ACTIVE
T4: A compares only status == ACTIVE and updates to ARCHIVED
```

At T4, the value matches T1, yet two state transitions occurred that may affect business invariants. If A needs to know "nothing changed since I read," comparing `status` alone is insufficient.

Using a version:

```text
T0: (ACTIVE, version=7)
T2: (PAUSED, version=8)
T3: (ACTIVE, version=9)
T4: A expectedVersion=7 -> CONFLICT
```

**Do not reset the version** when a value returns to an earlier state. Deleting and recreating a record with the same ID and resetting the version can also cause an "entity-level ABA"; you may need a `generationId`/different ID or tombstones/conditional creation logic to distinguish new lifecycles.

Versions must increase in a source-managed order. If a version approaches the `long` limit, apply an overflow policy or change representation before failure occurs; never silently wrap back to 0.

## 11. Conflicts Are Not Infrastructure Failures

A CAS returning `VERSION_CONFLICT` is a **normal business outcome under contention**, not necessarily a server outage.

| Situation | Correct outcome | Handling direction |
| --- | --- | --- |
| `expectedVersion` matches and store acknowledges write | `APPLIED` | Return new version |
| ID does not exist | `NOT_FOUND` | Report entity missing, per access permissions |
| Version differs | `VERSION_CONFLICT` | Reload, merge, or ask user to confirm |
| New value is invalid | `REJECTED` | Return validation/domain error |
| Timed out before knowing if server wrote | `UNKNOWN` | Reconciliation/idempotency, do not guess |
| Server rejects due to unavailable resources | Classified infrastructure error | Bounded retry if safe |
| A writer bypasses the version check | **Architectural violation** | Lock down write paths, audit, and fix invariant |

Do not use a generic "save failed" message for both `CONFLICT` and `UNKNOWN`. Clients can actively handle conflicts; with unknown, the operation may already have succeeded and blind retries can produce duplicate side effects.

### 11.1. Should Conflicts Be Automatically Retried?

For an associative atomic counter increment, a bounded retry algorithm may be considered. However, for "rename product to X" after someone else just edited the name, automatically retrying by fetching the new version and writing X can **overwrite the other user's choice**.

For **user intent**, return the conflict so the user can review the new content and decide to merge/overwrite. For tasks that can be safely recomputed (e.g., updating a price from deterministic rules), the service can re-read and recompute against the new version, though it must cap retry attempts and track contention.

## 12. Timeout After CAS: The Write May Have Succeeded

This is the easiest case to get wrong:

```text
A sends CAS expected=7, next=8, operationId=req-301
Server applies update to version 8
ACK is lost due to network failure
A receives timeout
```

If A immediately retries CAS with `expected=7`, the server returns `CONFLICT` because it is now at version 8. Yet that **does not prove someone else won**: A's own first CAS attempt may have succeeded.

### 12.1. Distinguish Four Kinds of Evidence

1. **Successful acknowledgment:** the write reached the confirmation level published by driver/store; can return `APPLIED`.
2. **Unmet condition result:** if a meaningful response was received from the store, return `VERSION_CONFLICT`.
3. **Failed to send and known the server never received it:** can classify as unapplied error depending on provability.
4. **Lost connection when the command may have reached the server:** return `UNKNOWN` and look for evidence.

Observing that the current version is 8 and the name changed to X does not always identify **which request** produced it, because another request could have written a similar value.

### 12.2. Idempotency Keys and Outcome Ledgers

If a business command requires reliable retryability, record a stable `operationId` and the committed result **within the same atomic boundary as the primary update** when the store supports it.

MongoDB design example:

```text
Transaction:
  1) Check/create operation record with unique operationId.
  2) CAS update product expectedVersion.
  3) Save outcome and resultingVersion of the operation.
  4) Commit all.
```

The outcome record allows request `req-301` to read back its exact status after a timeout. To be safe with two requests carrying the same `operationId`, you need a unique index and controlled transaction/duplicate-key handling. Simply adding an `operationId` field to a DTO does not make it idempotent.

In stores that do not easily support multi-record transactions, an operation marker can be placed **in the same record/partition** if storage semantics allow; otherwise, design explicit workflows/reconciliation rather than promising unsubstantiated exactly-once behavior.

### 12.3. Safe Retries Beat Infinite Retries

Suggested flow:

```mermaid
flowchart TD
    Start["CAS request"] --> Result{"Response received?"}
    Result -->|Applied| Success["APPLIED + newVersion"]
    Result -->|Conflict| Conflict["VERSION_CONFLICT"]
    Result -->|Not found| Missing["NOT_FOUND"]
    Result -->|Timeout / transport| Unknown["UNKNOWN"]
    Unknown --> Lookup["Lookup operationId / evidence in source"]
    Lookup --> Known{"Verified?"}
    Known -->|Already applied| Success
    Known -->|Not applied, with evidence| Retry{"Safe to retry?"}
    Known -->|Still unclear| Pending["Keep UNKNOWN / handle further"]
    Retry -->|Yes| Start
    Retry -->|No| Pending
```

Do not coerce timeouts into `CONFLICT` or `NOT_FOUND`. Design deadlines, backoff, retry budgets, and monitor lingering `UNKNOWN` operations.

## 13. Placing CAS in the Right Transaction Boundary

### 13.1. One Key/Document vs. Multiple Keys

| Case | Viable mechanism | Limits |
| --- | --- | --- |
| Single MongoDB product document | Conditional `updateOne`/`findOneAndUpdate` | Atomic within one document |
| Single-key Redis Hash | Lua CAS or `WATCH/MULTI/EXEC` | Single instance/slot per support; separate replication/failover behavior |
| Single Cassandra row/partition | LWT `IF` | Consensus cost; not a multi-partition transaction |
| Single Neo4j node | Transaction and suitable locking/version | Must verify lock before condition; not cross-store |
| Multiple documents in the same MongoDB | MongoDB transaction + conditional CAS | Depends on topology/cost/transaction limits |
| Two aggregates in different stores | Workflow/saga, single-owner, or adjust data boundaries | No atomic CAS across drivers simply via sequential calls |

Suppose moving stock from warehouse A to warehouse B requires simultaneously decrementing A and incrementing B. Two independent CAS calls can decrement A without incrementing B if a request fails. If the invariant "total quantity stays constant" must hold instantaneously, place the changes within a **suitable transaction boundary** or design a ledger/workflow with compensating states and a documented consistency policy.

### 13.2. Updating a Product and Refreshing Cache

An application uses MongoDB as the product source, Redis as cache, and Neo4j as a recommendation projection. A possible flow:

```mermaid
sequenceDiagram
    participant API as Java service
    participant DB as MongoDB source
    participant OUT as Outbox publisher
    participant BUS as Broker
    participant C as Projection consumers
    participant R as Redis / Neo4j

    API->>DB: CAS product version 7 -> 8 + outbox
    DB-->>API: APPLIED (transaction committed)
    OUT->>DB: Load committed outbox event
    OUT->>BUS: ProductUpdated(id, version=8)
    BUS-->>C: Deliver event (may duplicate)
    C->>R: Apply only if projection version older
    C-->>BUS: Ack after durable handling
```

CAS in MongoDB prevents lost updates at the **source**. Consumers for Redis/Neo4j still need **idempotency and replica version conditions** so a late version-7 event does not overwrite version 8.

If a cache holds a single value that is hard to update conditionally, **invalidating the key** and re-reading from source may be simpler; however, consider races where a request reads stale source data and writes it to cache after an invalidation. TTLs, versions, and consistency requirements guide the design choice.

## 14. Distinguishing CAS, Idempotency, and Unique Constraints

These three mechanisms answer different questions:

| Mechanism | Primary question | Example |
| --- | --- | --- |
| **CAS/expectedVersion** | "Is the state still the same as when I read it?" | Rename only if version is 7 |
| **Idempotency key** | "Is this the same business request already processed?" | `req-301` resent after timeout |
| **Unique constraint / IF NOT EXISTS** | "Can two entities be created with the same identifier?" | Only one product `P-101` |

An application may need **all three**. For order placement: a unique ID prevents two order records with the same ID; an idempotency key prevents double-clicking pay from creating two distinct intents; CAS protects the order's state version against conflicting updates.

Do not substitute `operationId` with `version`: the same old version may be used by different requests, and after a timeout a request cannot identify its own outcome solely from the version number.

## 15. Designing Errors and Transactions at the Java Adapter Layer

The application service layer should not have to catch individual `MongoException`, Redis errors, Cassandra `WriteTimeout`, and Neo4j errors and infer the same meaning. The adapter should classify outcomes:

```java
public sealed interface ConditionalWriteResult {
    record Applied(long version) implements ConditionalWriteResult {}
    record Conflict(long observedVersion)
        implements ConditionalWriteResult {}
    record NotFound() implements ConditionalWriteResult {}
    record Rejected(String code)
        implements ConditionalWriteResult {}
    record Unknown(String operationId)
        implements ConditionalWriteResult {}
}
```

`Conflict.observedVersion` should only be populated when the adapter **reads and verifies** a reliable version, never guessed. Reading the version after CAS fails may already observe further updates by another writer; the UI should treat it as advisory info for refreshing.

Principles:

- Validate IDs, versions, and input data before sending to the store.
- Do not map a **network timeout** to conflict without a conditional result from the server.
- Do not treat a Redis cache miss as a CAS conflict on the MongoDB source.
- Do not arbitrarily wrap HTTP requests or external calls inside a database transaction.
- Do not swallow all driver errors into `Optional.empty()`.
- Ensure events/side effects are created only after the source has committed per intent; use an appropriate outbox/workflow for reliability.

### 15.1. HTTP ETag and `If-Match`

Over HTTP, you can return:

```http
HTTP/1.1 200 OK
ETag: "product-P-101-v7"
Content-Type: application/json

{"id":"P-101","name":"Áo xanh","version":7}
```

The client sends:

```http
PATCH /products/P-101
If-Match: "product-P-101-v7"
Content-Type: application/json

{"name":"Áo navy"}
```

The controller parses the ETag per API rules, extracts `expectedVersion=7`, and calls the CAS port. If the `If-Match` precondition no longer matches, HTTP `412 Precondition Failed` fits HTTP semantics; if the application API passes version inside the payload rather than an HTTP precondition, `409 Conflict` may be appropriate. **Do not merely check ETag in the controller and then write unconditionally**, as a race can happen after the check.

## 16. Performance and Contention: Optimizing in the Right Place

If many clients continuously CAS on the same hot key, many conflicts will occur:

```text
100 requests concurrently read version 7
1 request can win CAS version 7 -> 8
99 remaining requests receive conflicts if all attempt version 7
```

Real behavior can be complicated by ordering, retries, and concurrency, yet the example illustrates that **adding threads does not increase concurrent successful updates on the same version**.

### 16.1. Strategies to Reduce Contention

- **Shrink aggregates sensibly:** if changes are independent, consider separate version groups with invariant controls.
- **Atomic increment:** for simple counters, use an engine-supported atomic operation instead of a read + CAS loop.
- **Per-key queues:** serialize high-contention commands, accepting queue latency and managing failover.
- **Batching/coalescing:** accumulate safely mergeable changes to reduce contention frequency.
- **Bounded retries:** exponential backoff with jitter so all requests do not retry simultaneously.
- **Change the data model:** use event ledgers, sharded counters, or commutative merges where the domain allows.

Do not apply sharded counters if immediate strongly consistent totals are required without designing an aggregation mechanism.

### 16.2. Metrics to Measure

| Metric | Purpose |
| --- | --- |
| `cas_attempts_total` | Volume of conditional modification requests |
| `cas_applied_total` | Number of requests confirmed applied |
| `cas_conflict_total` | Rate of legitimate contention |
| `cas_unknown_total` | Count of unverified outcomes after timeout |
| `cas_retry_total` | Are retries amplifying load? |
| P95/P99 CAS latency | Latency under locks, LWT, or contention |
| Hot-key/partition distribution | Which keys cause high contention |
| Outbox/projection lag | Are replicas preserving version order? |

A high conflict rate can indicate that the UI lets many users edit the same entity or the data model packs too many independent mutations under one version. Do not jump to concluding the database is "slow."

## 17. Testing Concurrency: Create Real Races

Unit tests checking a single CAS with the right version do not prove correctness when two clients contend. For adapters, write **integration/contract tests against real stores** and exercise concurrent histories.

### 17.1. Minimum Test Cases Required

| Test case | Expected result |
| --- | --- |
| Single CAS with matching version | `APPLIED`; version increments per rule |
| Single CAS with mismatched version | `CONFLICT`; data unchanged |
| Two clients with same `expectedVersion=7` | Both cannot succeed on the same entity per CAS contract |
| Multiple clients advancing state via CAS | No lost updates; conflicts detected |
| CAS after values A → B → A | Version detects ABA |
| MongoDB non-matching update | Do not confuse `NOT_FOUND` with `CONFLICT` |
| Redis script when Hash lacks version | Missing/corrupt data state handled per contract |
| Cassandra LWT `[applied]=false` | Not reported as success |
| Neo4j transaction contention | Lock and version check prevent overwrites per deployment contract |
| Timeout after server already committed | Do not declare failure; operation ID lookup exists |
| Event v9 arrives before v8 | Projection does not overwrite backward |
| Version near `long` ceiling | No silent overflow or wrap-around |

### 17.2. Pseudocode Running Two Concurrent Tasks

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<WriteOutcome> task = () -> {
    ready.countDown();
    start.await();
    return adapter.renameIfVersionMatches(
        new RenameCommand("P-101", "New name", 7L,
            UUID.randomUUID().toString())
    ).outcome();
};

Future<WriteOutcome> first = executor.submit(task);
Future<WriteOutcome> second = executor.submit(task);

ready.await();
start.countDown();

List<WriteOutcome> outcomes = List.of(
    first.get(), second.get()
);

long success = outcomes.stream()
    .filter(o -> o == WriteOutcome.APPLIED)
    .count();

// Under normal operation and the same version 7:
// success must equal 1; the other request must not apply.
assertEquals(1L, success);

executor.shutdown();
```

This is an illustrative test structure; you must prepare `P-101` at version 7 and wire a real adapter. Because releasing threads simultaneously does not guarantee database operations interleave on every run, repeat tests, use failpoint/chaos testing when available, and inspect write histories across multiple clients.

The example test assumes no infrastructure errors. If a request times out or the cluster fails over, `UNKNOWN` can appear; in that case, reconcile before concluding a violation.

### 17.3. Property-Based and Boundary Testing

For a key and any valid `expectedVersion`, check these properties:

- If CAS returns `APPLIED`, the post-update version equals `expectedVersion+1`, per confirmation level and assuming no subsequent writer interleaved.
- No two CAS operations with the same old version succeed on the same entity in a valid update sequence.
- On `CONFLICT`, the failed operation does not alter business state.
- Retrying the same `operationId` does not produce **two business effects** if the system promises idempotency.
- `UNKNOWN` outcomes are never automatically treated as `FAILED`.
- Projection-updating consumers never apply an event with an older version than the durably persisted version.

## 18. Scenario Exercises

### Exercise A: Two Administrators Editing Price

MongoDB currently holds:

```json
{"_id":"P-55","priceVnd":100000,"version":4}
```

Both A and B read version 4. A wants to raise the price to 110,000 VND; B wants to lower it to 95,000 VND.

**Requirements:**

1. Write an update filter ensuring only one wins version 4.
2. Determine outcomes if A succeeds and B loses.
3. Why should you not automatically retry B by loading version 5 and writing 95,000 VND without asking again?

**Hint:** Filter `_id=P-55 AND version=4`; update price and increment version to 5 in the same atomic operation. B receives `VERSION_CONFLICT`. Re-writing B's price against the new version is a **new business decision** that would overwrite A's just-succeeded intent.

### Exercise B: Shared Redis WATCH

Two threads A and B share one Lettuce `StatefulRedisConnection`: A calls `WATCH product:P-1`, B calls `MULTI`, then A calls `EXEC`.

**Question:** Why is this a dangerous design? How can it be fixed?

**Hint:** `WATCH`/`MULTI`/`EXEC` use connection-level state; commands from different threads can interleave in the wrong context. Use a Lua script for single-key CAS or dedicate a separate connection per transaction unit, borrowing/returning cleanly from a pool and bounding concurrency.

### Exercise C: Cassandra With `IF version = 9`

Cassandra has a row with `version = 10`. Java executes:

```sql
UPDATE product_by_id
SET name = 'X', version = 10
WHERE product_id = 'P-5'
IF version = 9;
```

The driver returns `[applied] = false`.

**Question:** Does `execute` not throwing an exception mean the write succeeded? What is the impact on data?

**Hint:** No. The LWT ran, yet the condition failed. Return `VERSION_CONFLICT` and do not report `APPLIED`. Always inspect the `[applied]` flag rather than treating any returned `ResultSet` as committed.

### Exercise D: Neo4j Checking Version Before Acquiring a Lock

Someone writes `MATCH ... WHERE p.version=$expected SET ...` and claims "every transaction is 100% safe under contention."

**Question:** What must be verified before trusting that claim?

**Hint:** Determine when the query evaluates `version` relative to when the write lock is acquired, the isolation level, other write paths, uniqueness constraints on IDs, and test two contending transactions. You may need to lock the node before reading version/applying updates within the same transaction.

### Exercise E: Timeout After Success

A CAS with `operationId=req-501` updates version 11 → 12; the server commits, yet the response is lost. The client retries with expectedVersion 11 and gets a conflict.

**Question:** What does the second conflict prove? How do you decide the final response to the user?

**Hint:** It proves only that the current state is no longer version 11 under the condition, not who changed it. Read **the outcome record tied to `operationId`** or trustworthy source evidence. If `req-501` is confirmed applied, return the corresponding idempotent outcome; if still unclear, keep `UNKNOWN`.

## 19. Checklist for Designing CAS in Java

Before shipping a conditional write path to production, check:

1. **Atomicity boundary:** Do compare and set live in the same operation/transaction of the right store?
2. **Authoritative source:** Is there a single source deciding the entity's version?
3. **Initialization:** How is conditional creation handled, and what is the initial version?
4. **Delete/recreate:** Can ABA occur when reusing IDs or resetting versions?
5. **Secondary write paths:** Do migrations, jobs, admin tools, and consumers honor the version?
6. **Version bounds:** Are overflow and data limits checked?
7. **Conflicts:** Does the application return conflicts or auto-merge? Can it overwrite another user's intent?
8. **Timeouts:** Are unapplied outcomes distinguished from unknown outcomes, and is an `operationId` present?
9. **Idempotency:** Can retrying the same request create two business effects?
10. **Performance:** Have contention, lock waits, LWT latency, and hot partitions been measured?
11. **Multi-store:** Caches/projections can lag; how are stale-version events prevented from overwriting backward?
12. **Tests:** Have two contending clients and failovers/transport timeouts been tested in a realistic environment?

## 20. Takeaway

- **CAS must execute inside the store within an atomic boundary**, not as three separate Java steps of read, compare, and write.
- **A `version` field detects changes since the read**, preventing lost updates and ABA variants when monotonicity is preserved.
- **MongoDB:** combine `_id` and `version` conditions in single-document `updateOne`/`findOneAndUpdate`.
- **Redis:** use Lua scripts or `WATCH/MULTI/EXEC` respecting connection/slot boundaries; do not assume SQL-like script rollback.
- **Cassandra:** use LWT with `IF version = ?`, inspect `[applied]`, pick suitable serial consistency, and account for consensus cost.
- **Neo4j:** place version checks inside the transaction and ensure locks are acquired at the right time; uniqueness constraints do not replace CAS.
- **CONFLICT differs from UNKNOWN:** conflict means the condition no longer holds; timeouts can happen after commit and require reconciliation/idempotency.
- **CAS, unique constraints, and idempotency keys complement one another**, rather than being three names for the same feature.
- **CAS in one store does not create transactions across MongoDB, Redis, Cassandra, and Neo4j.** When replicas exist, use versioned events, outbox, idempotent consumers, and declared consistency levels per use case.
