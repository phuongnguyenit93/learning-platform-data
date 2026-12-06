# Ordered vs. Unordered Bulk Writes and Partial Failures

## 1. Why Do Bulk Writes Need Their Own Result Contract?

In a Java application using MongoDB, a feature often wants to insert, update, or delete tens to thousands of documents in a single driver call. For example, a catalog sync service receives four products:

```text
Input index   Operation   ID      Condition
0             INSERT      P-101   Not in MongoDB yet
1             INSERT      P-102   Already exists (duplicate _id)
2             INSERT      P-103   Not in MongoDB yet
3             INSERT      P-104   Not in MongoDB yet
```

If the second insert fails with a duplicate key error, what happens to the remaining operations? The answer depends on `ordered`:

- **`ordered(true)`:** MongoDB executes operations in the requested order and stops at the first reported write error. In this simple scenario, P-101 may be inserted, P-102 rejected, and P-103/P-104 never attempted.
- **`ordered(false)`:** MongoDB may execute operations in another order and **continues attempting the remaining operations** when one fails. In normal scenarios, P-101, P-103, and P-104 can be inserted even though P-102 failed. **Never assume execution order or winning order** among conflicting operations in the same batch.

Neither mode **creates an atomic transaction across the whole batch**. If earlier operations were applied before an error occurred, prior changes are not rolled back automatically.

This lesson belongs to the **MongoDB Queries** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. Within the context of Java accessing document, key–value, wide-column, and graph stores (MongoDB, Redis, Cassandra, Neo4j), this lesson focuses on the **MongoDB Java Sync Driver `bulkWrite`**, interpreting results, and handling partial failures.

Objectives:

1. Construct a `WriteModel<T>` list mixing inserts, updates, replaces, and deletes.
2. Understand the exact effects of `BulkWriteOptions.ordered(true/false)`.
3. Distinguish **per-operation errors**, **write concern errors**, **transport/timeout failures**, and **unmatched filters**.
4. Map errors by **operation index**, rather than guessing from summary counts.
5. Design partial-success handling, retries, idempotency, and transactions when atomicity is required.
6. Choose chunk sizes, write concerns, concurrency bounds, and test multi-failure scenarios.

## 2. What Does Bulk Write Actually Batch?

The MongoDB Java Sync Driver exposes the collection-level API:

```java
BulkWriteResult result = collection.bulkWrite(
    List<WriteModel<Document>> requests,
    new BulkWriteOptions().ordered(true)
);
```

`WriteModel<Document>` is a **write operation specification**, not a result. Common types:

| Write model | Meaning | Result fields to check |
| --- | --- | --- |
| `InsertOneModel<T>` | Insert one new document | Duplicate/validation errors; inserted count |
| `UpdateOneModel<T>` | Update one document matching filter | Matched, modified; upsert if enabled |
| `UpdateManyModel<T>` | Update all documents matching filter | Matched/modified totals span multiple documents |
| `ReplaceOneModel<T>` | Replace contents of one matching document | Matched/modified, upsert |
| `DeleteOneModel<T>` | Delete at most one document | Deleted count |
| `DeleteManyModel<T>` | Delete all documents matching filter | Total deleted count |

Example mixed batch:

```java
List<WriteModel<Document>> operations = List.of(
    new InsertOneModel<>(
        new Document("_id", "P-101")
            .append("name", "Navy Shirt")
            .append("version", 1L)
    ),
    new UpdateOneModel<>(
        Filters.eq("_id", "P-102"),
        Updates.set("name", "Black Shirt")
    ),
    new ReplaceOneModel<>(
        Filters.eq("_id", "P-103"),
        new Document("_id", "P-103")
            .append("name", "White Shirt")
            .append("version", 2L)
    ),
    new DeleteOneModel<>(
        Filters.eq("_id", "P-104")
    )
);

BulkWriteResult result = products.bulkWrite(
    operations,
    new BulkWriteOptions().ordered(true)
);
```

This is an API snippet, not a standalone program: `products` is an initialized `MongoCollection<Document>` and imports come from `com.mongodb.client.model.*`, `com.mongodb.bulk.*`, and `org.bson.Document`.

**Note:** bulk write is not a multi-key read mechanism and does not replace multi-document transactions. It batches **write requests** to cut network round-trips and coordination overhead within driver and server capabilities.

## 3. `ordered(true)`: Preserves Order, Stops at First Write Error

`ordered(true)` is the default of `BulkWriteOptions` when unchanged.

Consider inserting a batch into a collection with unique `_id`:

```text
Ordered inputs:
[0] insert P-101
[1] insert P-102  <- P-102 already exists
[2] insert P-103
[3] insert P-104

Ordered = true:
[0] APPLIED
[1] WRITE_ERROR (duplicate key)
[2] NOT_ATTEMPTED
[3] NOT_ATTEMPTED
```

When MongoDB reports a write error at index 1, trailing positions are skipped in **normal ordered execution**. Operations that already succeeded **remain committed** and are not undone.

### 3.1. Flow Diagram

```mermaid
flowchart TD
    S["Start ordered bulk"] --> A["[0] INSERT P-101"]
    A -->|Success| B["[1] INSERT P-102"]
    B -->|Duplicate key| E["Report error at index 1"]
    E --> N["[2], [3]: not attempted"]
    N --> R["[0] is not rolled back"]
```

This diagram assumes the server processed up to a known write error with sufficient acknowledgment to classify outcomes. **If connection loss or a write concern error occurs**, never use this diagram to infer which positions committed or did not commit.

### 3.2. When to Use Ordered

Useful when:

- Operations have **order dependencies** within a single MongoDB batch.
- A first failure makes continuing later operations pointless.
- You want a sequential **prefix** attempted cleanly so deterministic write errors are easy to reason about.
- A batch creates document A and then updates A, and that order is intentional.

Still, when business rules demand "all succeed or none change", **`ordered` is insufficient**. Use an appropriate transaction or redesign the data model.

### 3.3. Do Not Abuse Ordered as a Transaction

```text
[0] Decrement stock 10 -> 9     APPLIED
[1] Create reservation          DUPLICATE_KEY
[2] Write ledger                NOT_ATTEMPTED
```

Stock can end up decremented while the reservation was never created. If all three steps must uphold a joint invariant, use a transaction and idempotency design, not merely `ordered(true)`.

## 4. `ordered(false)`: Continues Past Errors, No Execution Order Promise

Setting unordered mode:

```java
BulkWriteOptions options =
    new BulkWriteOptions().ordered(false);

products.bulkWrite(operations, options);
```

MongoDB/the driver can **reorder or group operations to optimize execution**. Never build logic relying on original input order among independent operations.

With the P-101 through P-104 example:

```text
Input:
[0] INSERT P-101  (valid)
[1] INSERT P-102  (duplicate _id)
[2] INSERT P-103  (valid)
[3] INSERT P-104  (valid)

With ordered(false):
[0] APPLIED
[1] WRITE_ERROR
[2] APPLIED
[3] APPLIED
```

This status list shows **achievable outcomes** when no infrastructure errors intervene, not a mandated chronological execution sequence.

### 4.1. When Unordered Makes Sense

- Operations are **independent** and do not depend on each other's outcomes or order.
- You want most valid records processed even if a few fail.
- **Partial success** reporting is acceptable and failed operations can be handled individually later.
- Snapshot syncs, data ingestion, creating documents with deterministic IDs, and controlled backfills.

Avoid unordered when:

- Two operations target the same document in a required sequence.
- One operation creates data that a later operation reads or updates.
- Business rules require a strict state transition sequence on the same key.
- You are trying to substitute for transactional atomicity.

### 4.2. Duplicate Keys Within the Same Unordered Batch

Example:

```text
[0] INSERT {_id:"P-9", name:"A"}
[1] INSERT {_id:"P-9", name:"B"}
```

With unique `_id`, at most one insert can succeed. In unordered mode, **there is no guarantee whether "A" or "B" wins** based on input position. If business rules require A to win over B, reject duplicate IDs upfront or use an ordered/transactional workflow.

### 4.3. Unordered Does Not Mean Ignoring Errors

`ordered(false)` does not suppress exceptions or always succeed. The driver still throws `MongoBulkWriteException` containing the list of write errors alongside summary counts for the remaining attempted operations.

Applications must handle the exception, reconcile counts, and decide whether partial success is acceptable.

## 5. Semantic Comparison: Ordered vs. Unordered

| Aspect | `ordered(true)` | `ordered(false)` |
| --- | --- | --- |
| Default setting | Yes | No |
| Execution order | Executed in specified order | May be reordered/regrouped; no order guarantee |
| On write error | Stops remaining operations in normal ordered flow | Continues trying remaining operations where supported |
| Writes committed before error | Not automatically rolled back | Not automatically rolled back |
| Order-dependent operations | Better fit, though still non-atomic | Unsuitable for order dependencies |
| Batch of independent writes | Works, yet stops early on first error | Usually better when leveraging partial success |
| Per-operation outcomes | Not returned automatically in full | Not returned automatically in full |
| Batch-wide transaction | **No** | **No** |
| After network timeout | Ambiguous how far commits progressed | Ambiguous which writes committed |

"Ordering" in bulk writes is an **execution constraint across write models**, unrelated to result ordering in a `find` query.

## 6. Java Sync Driver: Configuring Bulk Writes Deliberately

Suppose a service receives a list of products and wants to insert all new items using String `_id`s matching the collection schema.

```java
import com.mongodb.MongoBulkWriteException;
import com.mongodb.bulk.BulkWriteError;
import com.mongodb.bulk.BulkWriteResult;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

static List<WriteModel<Document>> buildInsertOperations(
    List<ProductInput> inputs
) {
    List<WriteModel<Document>> operations =
        new ArrayList<>(inputs.size());

    for (ProductInput input : inputs) {
        Document document = new Document("_id", input.id())
            .append("name", input.name())
            .append("version", 1L);

        operations.add(new InsertOneModel<>(document));
    }
    return operations;
}

record ProductInput(String id, String name) {}
```

Validate inputs (IDs, duplicates, string lengths, tenant permissions) **before** constructing operations. An `InsertOneModel` failing with duplicate key differs from a null input causing a serialization crash; each failure class needs distinct handling.

Executing `bulkWrite`:

```java
static BulkWriteResult executeBulk(
    MongoCollection<Document> collection,
    List<WriteModel<Document>> operations,
    boolean ordered
) {
    return collection.bulkWrite(
        operations,
        new BulkWriteOptions().ordered(ordered)
    );
}
```

If any write error is reported, the call **throws an exception** instead of returning `BulkWriteResult` normally. Callers must catch and inspect exceptions—never assume "no return value" means "nothing ran".

### 6.1. Verify Write Concern Before Reading Counts

`BulkWriteResult` counts are reliable according to **the configured acknowledgment level** only when `wasAcknowledged() == true`.

```java
BulkWriteResult result = executeBulk(
    products, operations, false
);

if (!result.wasAcknowledged()) {
    throw new IllegalStateException(
        "Bulk result is not acknowledged"
    );
}

int inserted = result.getInsertedCount();
int matched = result.getMatchedCount();
int modified = result.getModifiedCount();
int deleted = result.getDeletedCount();

System.out.printf(
    "inserted=%d matched=%d modified=%d deleted=%d%n",
    inserted, matched, modified, deleted
);
```

With **unacknowledged write concern** like `w:0`, counts cannot be relied on as server confirmation; getter methods throw exceptions. When workflows need per-item reconciliation and evidence-backed retries, **unacknowledged writes are unsuitable**.

## 7. `BulkWriteResult` Is an Aggregate Summary, Not a Per-Item Log

A successful result can contain:

- `getInsertedCount()`: documents inserted.
- `getMatchedCount()`: documents matched by update/replace operations.
- `getModifiedCount()`: documents actually modified per server/driver semantics where available.
- `getDeletedCount()`: documents deleted.
- `getUpserts()`: list of operations that triggered an upsert, with operation index and created/matched ID.
- `wasAcknowledged()`: whether the server acknowledged the write.

**There is no built-in `getOutcomes()` listing `[0..N-1]` with `APPLIED`/`CONFLICT`/`NOT_FOUND` statuses.**

### 7.1. `matchedCount` Differs from `modifiedCount`

Suppose the document already holds:

```javascript
{ _id: "P-101", name: "Navy Shirt", version: NumberLong("7") }
```

Execute:

```java
new UpdateOneModel<Document>(
    Filters.eq("_id", "P-101"),
    Updates.set("name", "Navy Shirt")
);
```

The filter matches a document whose field already holds that value. `matchedCount` increments while `modifiedCount` does not.

Never treat `modifiedCount == 0` as a failure. Likewise, never assume `matchedCount < operations.size()` implies that many **write errors**, because an `UpdateOneModel` matching zero documents is not an exception.

### 7.2. An Unmatched Update Is a Business Outcome, Not a Write Error

```java
new UpdateOneModel<Document>(
    Filters.and(
        Filters.eq("_id", "P-101"),
        Filters.eq("version", 7L)
    ),
    Updates.combine(
        Updates.set("name", "Black Shirt"),
        Updates.inc("version", 1L)
    )
);
```

If version is currently 8, the filter matches nothing. MongoDB treats this as a valid update with **0 documents matched**, raising no `BulkWriteError`.

Summary counts from 100 updates cannot tell you *which* requests suffered version conflicts. When you need **exact per-item outcomes**, add dedicated mechanisms: individual operations returning results, verification via operation ID/version, or changing execution strategy. Do not treat `bulkWrite` as a per-item CAS API.

### 7.3. `upsert` and Operation Indices

Example:

```java
WriteModel<Document> op = new UpdateOneModel<>(
    Filters.eq("_id", "P-900"),
    Updates.set("name", "New Shirt"),
    new UpdateOptions().upsert(true)
);
```

When no document matches and the server inserts one, `getUpserts()` supplies the operation index and upserted `_id`:

```java
for (BulkWriteUpsert upsert : result.getUpserts()) {
    int operationIndex = upsert.getIndex();
    BsonValue insertedId = upsert.getId();
    System.out.println(operationIndex + " -> " + insertedId);
}
```

These indices help map results back to requests. They **only list upserts**, not ordinary matched updates.

## 8. Catching `MongoBulkWriteException` and Reading Per-Index Errors

In the Java Sync Driver, a bulk write exception can expose:

- `getWriteErrors()`: list of write errors keyed by **operation index**.
- `getWriteConcernError()`: write concern acknowledgment failure, if any.
- `getWriteResult()`: aggregate summary of operations the driver can report despite errors.

Example:

```java
try {
    BulkWriteResult result = products.bulkWrite(
        operations,
        new BulkWriteOptions().ordered(false)
    );
    logBulkSummary(result);
} catch (MongoBulkWriteException ex) {
    for (BulkWriteError error : ex.getWriteErrors()) {
        System.out.printf(
            "index=%d code=%d%n",
            error.getIndex(),
            error.getCode()
        );
    }

    if (ex.getWriteConcernError() != null) {
        System.out.println(
            "Write concern was not satisfied"
        );
    }

    BulkWriteResult partial = ex.getWriteResult();
    if (partial != null && partial.wasAcknowledged()) {
        logBulkSummary(partial);
    }
}
```

`logBulkSummary` is an application helper; this snippet is incomplete regarding full logging and exception mapping.

**Never leak raw database error messages to clients**; duplicate key messages can reveal index names or sensitive values. On public APIs, map error codes to safe domain error codes.

### 8.1. Error 11000: Duplicate Key

A common case is MongoDB error code **11000** for duplicate keys:

```text
BulkWriteError {
  index = 1,
  code = 11000,
  ...
}
```

If an insert violates `_id` or another unique index, the server rejects that operation. Still, **duplicate key is not automatically safe to ignore**:

- If the existing record matches the new payload under **the same operation ID**, it may be a valid retry duplicate requiring reconciliation.
- If the existing record came from a different intent, it is a genuine conflict.
- If the duplicate came from a **unique email** or business key, it may be a domain validation failure.
- If an unordered batch contained two inserts with the same ID and different payloads, never report both as succeeded.

Identify **which unique constraint** failed and verify business intent before classifying.

### 8.2. Error Indices Refer to Operations, Not Product IDs

Given list:

```text
[0] Update P-101
[1] Insert P-102
[2] Delete P-101
[3] Insert P-103
```

`error.index=2` refers to **Delete P-101 at position 2**, not "product ID 2". Multiple operations on the same ID have distinct indices. Preserve per-operation metadata when constructing the list.

## 9. Preserving Mapping Between Inputs, Operations, and Errors

A clean contract:

```java
public record BulkItemRequest(
    int requestIndex,
    String operationId,
    String productId,
    String name
) {}

public enum ItemOutcome {
    APPLIED,
    WRITE_ERROR,
    NOT_ATTEMPTED,
    NO_MATCH,
    CONFLICT,
    UNKNOWN
}

public record BulkItemResult(
    int requestIndex,
    String operationId,
    String productId,
    ItemOutcome outcome,
    String safeErrorCode
) {}
```

In the adapter, keep `requests` and `operations` aligned index-for-index, **or** maintain an explicit map:

```java
List<BulkItemRequest> requests = ...;
List<WriteModel<Document>> operations = new ArrayList<>();
List<Integer> operationToRequestIndex = new ArrayList<>();

for (BulkItemRequest req : requests) {
    // Assume validated and each operation is an insert.
    operations.add(
        new InsertOneModel<>(
            new Document("_id", req.productId())
                .append("name", req.name())
                .append("operationId", req.operationId())
        )
    );
    operationToRequestIndex.add(req.requestIndex());
}
```

When the driver reports an error at `error.getIndex() == i`, resolve:

```java
int originalIndex = operationToRequestIndex.get(i);
BulkItemRequest sourceRequest = requests.stream()
    .filter(r -> r.requestIndex() == originalIndex)
    .findFirst()
    .orElseThrow();
```

In production, use a `Map<Integer, BulkItemRequest>` for O(1) lookup and verify `requestIndex` uniqueness; the key point is **mapping the driver's index back to the original request index**.

### 9.1. When Invalid Inputs Are Filtered Out Before Building Operations

Example input:

```text
Input:
[0] P-101 valid
[1] Empty ID -> REJECTED pre-send
[2] P-103 valid

Sent operation list:
[0] P-101 (inputIndex 0)
[1] P-103 (inputIndex 2)
```

If MongoDB reports `error.index=1`, the failure belongs to **`inputIndex=2`**, not `inputIndex=1`. Never use naive arithmetic or assume indices match after filtering or deduplication.

### 9.2. When the Driver Splits Large Batches into Physical Commands

The MongoDB driver may split a logical `bulkWrite` into multiple wire batches per server/driver batch limits and BSON sizes. Exact limits depend on server/driver versions and document sizes.

The application should track mapping against **the logical `WriteModel` list passed to `bulkWrite`**, rather than guessing "batch two starts at index 1000". When **the application itself** splits into chunks and calls `bulkWrite` repeatedly, `error.getIndex()` is relative to **that chunk's operations list**; map from chunk index back to original request index.

```text
API originalIndex -> appChunkIndex -> operationIndexInChunk
```

Keep all three identifiers when tracing and retrying precisely.

## 10. Distinguishing Item Write Errors, Write Concern Errors, and Transport Errors

This is the core of **partial failure** handling.

| Situation | Observed evidence | What NOT to conclude |
| --- | --- | --- |
| **Specific write error** (e.g., duplicate key) | Error code + index of rejected operation | That the whole batch rolled back |
| **Ordered stops at write error** | Error at one position; trailing commands skipped in normal ordered flow | That earlier commands rolled back |
| **Unordered with write errors** | Rejected items listed; other items may have executed | That all non-errored items share identical business outcomes |
| **Write concern error** | Requested replication/journal ack unmet per response | That no operations were written |
| **Network timeout / connection lost** | Client lacks definitive acknowledgment | That all operations failed |
| **Pre-send validation** | Operation confirmed never sent | That this is a server write error |
| **Unmatched update** | Zero documents matched filter | That MongoDB must throw a write error |

### 10.1. Deterministic Write Error vs. Ambiguous Commit

A duplicate key error returned by the server at `index=1` proves operation 1 did not insert a new document under that command.

Conversely, if the connection drops after sending the batch, the batch may have:

- Never reached the server.
- Been received and partially applied.
- Been fully applied with the response lost.
- Had multiple physical sub-batches handled differently.

Here, **you cannot assume an index absent from errors is `APPLIED`** without proper acknowledgment evidence.

### 10.2. Do Not Rely Exclusively on `MongoBulkWriteException`

Other failures raise different driver exception classes or error labels rather than a `MongoBulkWriteException` populated with `getWriteErrors()`. Handle `MongoException`/transport errors separately, classify pre-send vs. post-send failures from evidence, and mark unverified operations `UNKNOWN`.

```java
try {
    return products.bulkWrite(operations, options);
} catch (MongoBulkWriteException ex) {
    // May contain per-item errors + partial summary.
    throw ex;
} catch (MongoException ex) {
    // Do not assume the entire batch went unapplied.
    throw ex;
}
```

This merely illustrates **two exception branches**, not a production handler. A production adapter must emit a structured report or domain exception carrying operation IDs, statuses, and reconciliation hooks.

## 11. Interpreting Per-Input Statuses in Insert-Only Batches

An adapter designed specifically for **insert-only** batches (no upserts, no duplicate input IDs) can reason tightly when fully acknowledged without write concern or transport errors:

- Successful `BulkWriteResult` with `insertedCount == operations.size()`: evidence all inserts applied under the configured write concern.
- If **ordered** and a write error occurs at index `k`: items before `k` were attempted in order, `k` failed, and trailing items were not attempted in normal execution.
- If **unordered**, execution completed, write errors carry clear indices, and no write concern uncertainty exists: non-errored inserts succeeded per configured ACK, provided total counts reconcile cleanly with expected operations.
- On write concern or transport uncertainty: mark unverified items `UNKNOWN`, even if some deterministic write errors are known.

### 11.1. Illustrative Table

| Input index | Product ID | Ordered with error at index 1 | Unordered without infra error |
| ---: | --- | --- | --- |
| 0 | P-101 | APPLIED | APPLIED |
| 1 | P-102 | WRITE_ERROR (duplicate) | WRITE_ERROR (duplicate) |
| 2 | P-103 | NOT_ATTEMPTED | APPLIED |
| 3 | P-104 | NOT_ATTEMPTED | APPLIED |

This assumes **insert-only**, full acknowledgment, no network/write concern errors, and no concurrent conflicting writers. Never apply this inference to mixed update/delete batches where operations can result in **zero matched**.

### 11.2. Verify Counts Before Classifying

For unordered insert-only:

```text
operations.size() = 4
writeErrors.size() = 1  (index 1)
partialResult.insertedCount = 3
writeConcernError = none
```

The numbers align: three inserts succeeded and one hit a duplicate. If `insertedCount` falls short without an explanation, **never mark the unaccounted items `APPLIED`**; raise a reconciliation error or leave them unknown per contract.

### 11.3. Why Not Claim "Every Item Before the Error Index Is Permanently Durable"?

Durability depends on **write concern, journaling, and replication**. An ACK under `w:1` means something different from `w:"majority"`; during failover, rollback exposure differs. Always qualify status as **APPLIED under the configured ACK**, never assuming permanent survival across every replica and backup.

## 12. An Illustrative Classifier Strictly for Insert-Only Batches

This code focuses on **never losing error indices**. It is not a complete network-timeout recovery engine.

```java
static Map<Integer, Integer> writeErrorCodes(
    MongoBulkWriteException ex,
    int operationCount
) {
    Map<Integer, Integer> result = new HashMap<>();

    for (BulkWriteError error : ex.getWriteErrors()) {
        int index = error.getIndex();

        if (index < 0 || index >= operationCount) {
            throw new IllegalStateException(
                "Bulk write error index out of range"
            );
        }

        Integer previous = result.put(index, error.getCode());
        if (previous != null) {
            throw new IllegalStateException(
                "Duplicate error index: " + index
            );
        }
    }
    return result;
}
```

Next, classification is valid **only after verifying** ordered mode, acknowledged results, zero write concern errors, and insert-only preconditions:

```java
static ItemOutcome classifyInsertOnly(
    boolean ordered,
    int index,
    Map<Integer, Integer> errors,
    boolean acknowledgedWithoutConcernError
) {
    if (!acknowledgedWithoutConcernError) {
        return ItemOutcome.UNKNOWN;
    }

    if (errors.containsKey(index)) {
        return ItemOutcome.WRITE_ERROR;
    }

    if (ordered && !errors.isEmpty()) {
        int firstFailedIndex = errors.keySet().stream()
            .mapToInt(Integer::intValue)
            .min()
            .orElseThrow();

        if (index > firstFailedIndex) {
            return ItemOutcome.NOT_ATTEMPTED;
        }
    }

    // Valid ONLY after reconciling result counts/ACK against
    // all server-processed insert-only operations.
    return ItemOutcome.APPLIED;
}
```

**Important:** `acknowledgedWithoutConcernError` alone is **insufficient proof**. Callers must reconcile total result counts and completion state per contract; on any gap, classify `UNKNOWN` or raise a reconciliation failure. Never copy this as a generic classifier for mixed bulk writes.

## 13. Batches with Update/Replace/Delete: Summary Counts Cannot Pinpoint Individual Outcomes

Suppose three updates run:

```text
[0] UPDATE P-1 WHERE version=2
[1] UPDATE P-2 WHERE version=7
[2] UPDATE P-3 WHERE version=4
```

`BulkWriteResult.getMatchedCount() == 2` tells you two documents matched in total, **never whether P-1, P-2, or P-3 missed**.

Similarly:

- `modifiedCount=1` does not identify which operation changed a document.
- `deletedCount=2` across three `DeleteOneModel` operations does not say which document was missing.
- `UpdateManyModel` can match hundreds of documents in a single operation.
- `upserts` lists indices only for upserts, **not regular matched updates**.

### 13.1. Never Map by Assumed Position

A buggy loop:

```java
int matched = result.getMatchedCount();

for (int i = 0; i < matched; i++) {
    markApplied(requests.get(i));
}
```

This is broken because `matched` is a **count**, not a prefix of winning indices. It can mark an unmatched request `APPLIED` and vice versa.

### 13.2. Alternatives When Per-Request Outcomes Are Required

| Requirement | Option to consider | Trade-off |
| --- | --- | --- |
| Independent bulk inserts with deterministic `_id` | `bulkWrite` + error indices + aggregate count | Duplicate/timeout handling, reconciliation |
| Bulk updates not needing per-item no-op visibility | `bulkWrite` + aggregate summary | Lacks full per-item breakdown |
| Per-product version CAS needing per-item conflict status | Individual `updateOne`/`findOneAndUpdate` calls with bounded concurrency, or operation-ID tracking | More round-trips, needs throttling |
| Multi-field invariant on one aggregate | Single-document atomic update | Scoped to one document |
| All-or-nothing across multiple documents | MongoDB transaction | Transaction overhead, topology requirements |
| Exact intent tracking across huge batches | Operation ledger/outbox, versioning/idempotency, and reconciliation | Extra data modeling and operational work |

Bulk writes are not automatically the right tool when business rules require **distinct compare-and-set outcomes per update**.

### 13.3. Never Use Unverified Readbacks to Claim Your Request Committed

If a readback after a timeout shows `name="Navy Shirt"`, that does not prove **your** request wrote it—another concurrent writer may have written the same value. When proof is needed, record an `operationId`, `version`, or operation log entry inside an atomic boundary.

## 14. Write Concern: "Sent" Differs from "Acknowledged"

A MongoDB collection can configure write concern:

```java
MongoCollection<Document> majorityProducts =
    products.withWriteConcern(
        WriteConcern.MAJORITY
    );

BulkWriteResult result = majorityProducts.bulkWrite(
    operations,
    new BulkWriteOptions().ordered(false)
);
```

`WriteConcern.MAJORITY` requests majority acknowledgment per MongoDB rules. It improves durability and failover resilience per deployment semantics, yet does not make a bulk batch transactional.

Options to verify:

- `w:1`: primary or eligible member acknowledges per write-concern semantics.
- `w:"majority"`: requires acknowledgment from a majority of eligible voting members.
- Journal flag `j` and timeout `wtimeout` per deployment policy.
- `w:0`: unacknowledged; insufficient to know per-operation outcomes.

### 14.1. A Write Concern Error Does Not Mean All Writes Failed

A `writeConcernError` states that **the requested acknowledgment level was not satisfied** under execution conditions—not that the server rolled back or skipped writing documents.

When exact per-item tracking matters, keep affected unverified items as `UNKNOWN`, then reconcile via operation IDs or authoritative state.

### 14.2. Retrying After a Write Concern Timeout Requires Care

```text
Client sends bulk insert
Primary may have applied 10 documents
Majority write concern times out
Client receives write concern error
```

If the application retries the batch with **fresh IDs**, it can create duplicate business entities. Retrying with identical `_id`s can trigger duplicate keys because initial inserts already succeeded—check whether existing records match the same intent or reflect a conflict.

Never treat duplicate keys on retry as universal proof that the original batch completed completely.

## 15. Network Timeouts and `UNKNOWN`: The Hardest State

A `bulkWrite` can lose its connection after the server already applied part or all of the operations.

```mermaid
sequenceDiagram
    participant App as Java service
    participant Driver as MongoDB Driver
    participant Server as MongoDB
    App->>Driver: bulkWrite([op0, op1, op2])
    Driver->>Server: Send batch
    Server->>Server: May apply op0 and op1
    Server--xDriver: Response lost / network error
    Driver-->>App: MongoException or timeout
    Note over App,Server: Cannot infer commit status of op0/op1/op2
```

For transport errors lacking detailed results, distinguish:

1. **Failed before send with proof the server never received it:** safe to retry per policy.
2. **Sent or unknown whether sent:** outcomes may be `UNKNOWN`.
3. **Specific write error returned for an index:** proof that operation was rejected.
4. **Clear ACK received:** can report `APPLIED` under the configured acknowledgment level.
5. **Write concern error returned:** server may have applied operations without reaching requested ACK; never assume nothing wrote.

### 15.1. Never Wrap `bulkWrite` in a Blind Retry Loop for All `MongoException`s

Anti-pattern:

```java
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        products.bulkWrite(buildNewRandomIds(), options);
        break;
    } catch (MongoException ignored) {
        // DANGEROUS: resends whole batch with fresh IDs
    }
}
```

This duplicates data because:

- IDs change between attempts.
- Writes may have committed before the timeout.
- It blurs validation errors, duplicates, missing primary, and write concern errors.
- The driver may already perform internal **retryable writes** for eligible operations; outer retries multiply load.

If the application must retry, use deterministic operation IDs, error classification, per-item reconciliation, and an overall deadline.

## 16. Driver Retryable Writes Differ from Workflow Retries

The MongoDB driver supports retryable writes for **eligible commands and conditions**, depending on deployment, sessions, topology, and write type. Not every bulk write is safely retryable end-to-end; e.g., `UpdateManyModel` and `DeleteManyModel` differ from single-document writes.

Verify:

- Driver version and MongoDB deployment topology.
- Whether `retryWrites` is enabled.
- Which `WriteModel` types in the batch qualify.
- Whether write concern is acknowledged.
- Whether the retry unit is an internal wire command or a business intent.
- Whether driver transaction callbacks or external Spring Retry wrappers stack retries.

### 16.1. Insert Semantics with Deterministic IDs

When each `InsertOneModel` uses a deterministic `_id` for **one intent** and retries with that ID, unique indexes prevent duplicate inserts. Yet:

- A duplicate key returned on retry does not prove the stored document's payload is yours.
- Another new request accidentally reusing that ID is a real conflict.
- Other documents in the batch may still have completed only partially.
- If inserts trigger external events or charges, unique `_id` alone does not make external side effects exactly-once.

For reliable ingestion, attach a **request/operation ID** distinguishing intents and record outcomes for reconciliation.

### 16.2. Idempotency for Updates and Deletes

- `$set` to the same values on one document **may** be state-idempotent alone, yet a late retry can overwrite another request's newer update.
- `$inc` is not idempotent if re-executed as a fresh intent.
- `DeleteOneModel` on `_id` may delete 0 documents on retry, yet if a document is recreated with the same ID between attempts, a late retry deletes the new record.
- Version-filtered CAS prevents double-application for a given version, yet a timeout after success leaves a retry returning **no match**, without proving which caller won first.

Thus **idempotency depends on intent and concurrency**, not solely on operator name.

## 17. Transactions When Multi-Document Atomicity Is Required

MongoDB supports multi-document transactions on eligible topologies and versions. When business rules require a set of edits to commit atomically, use `ClientSession` and transactions rather than relying on `ordered(true)`.

Java Sync Driver example:

```java
try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        products.bulkWrite(
            session,
            operations,
            new BulkWriteOptions().ordered(true)
        );

        audit.insertOne(
            session,
            new Document("_id", auditId)
                .append("event", "BULK_IMPORTED")
        );

        return null;
    });
}
```

This illustrates MongoDB operations sharing one transaction. Prerequisites:

- Collections and deployment support transactions per configuration.
- `auditId` or event ID semantics handle duplicate prevention if the callback retries.
- **Never send emails, charge payments, or mutate Redis/Neo4j** as side effects inside the callback.
- Understand that `withTransaction` can retry the callback or commit upon eligible error labels per driver rules.
- When a transaction aborts properly, its writes do not commit—**unlike** non-transactional bulk writes.

### 17.1. Does `ordered(false)` Inside a Transaction Replace Rollback?

No. Inside a transaction, atomicity comes from **the transaction**, not `ordered(false)`. If a bulk write errors inside a transaction, follow driver transaction rules—typically aborting/failing the transaction rather than "ignoring errors and committing the rest".

Never design non-transactional partial-success handling inside a transaction unless you fully understand supported behavior and business requirements.

### 17.2. Transactions Are Costlier and Bounded

Multi-document transactions incur lock/resource retention, runtime, memory, and operational limits. For ingesting millions of **independent** records, one giant transaction is usually wrong. Bounded chunks, operation IDs, and checkpoint/recovery fit better when eventual completion suffices.

## 18. Reconciling and Recovering Partial Results

A large ingestion system should distinguish:

- **Batch ID**: identity of the overall job/request.
- **Operation ID**: identity of one write intent.
- **Input index**: position in the caller's input list for response reporting.
- **Mongo operation index**: `WriteModel` index within a single `bulkWrite` call.
- **Item status**: applied, rejected, not attempted, unmatched, or unknown.

Illustrative schema:

```json
{
  "batchId": "batch-2026-117",
  "items": [
    {
      "requestIndex": 0,
      "operationId": "op-701",
      "productId": "P-101",
      "status": "APPLIED"
    },
    {
      "requestIndex": 1,
      "operationId": "op-702",
      "productId": "P-102",
      "status": "WRITE_ERROR",
      "errorCode": "DUPLICATE_KEY"
    },
    {
      "requestIndex": 2,
      "operationId": "op-703",
      "productId": "P-103",
      "status": "NOT_ATTEMPTED"
    },
    {
      "requestIndex": 3,
      "operationId": "op-704",
      "productId": "P-104",
      "status": "NOT_ATTEMPTED"
    }
  ]
}
```

This shows an **ordered** response when index 1 fails with sufficient execution evidence. In unordered mode, the last two could be `APPLIED`; on an ambiguous timeout, they could be `UNKNOWN`.

### 18.1. Suggested State Machine

```mermaid
flowchart TD
    P["PENDING"] --> S["SUBMITTED"]
    S --> A["APPLIED (confirmed)"]
    S --> E["WRITE_ERROR (deterministic)"]
    S --> U["UNKNOWN (ack/transport uncertainty)"]
    P --> N["NOT_ATTEMPTED (ordered stop)"]
    U --> Q["Reconciliation by operationId/version"]
    Q --> A
    Q --> E
    Q --> U
    E --> D["Domain decision / corrected retry"]
    N --> D
```

Persist `PENDING` and `SUBMITTED` in a durable job ledger or queue when crash recovery is needed. Never mark completion just because Java futures were created.

### 18.2. Building an Idempotent Import Flow

Suppose new products are imported by stable `sourceRecordId`:

1. Validate inputs and assign `operationId = importJobId + ":" + sourceRecordId`.
2. Use a deterministic `_id` or unique business key—never generate random IDs on retry.
3. Before retrying, inspect whether the target record holds the matching `operationId`/payload hash.
4. For inserts already present with **the same intent and payload**, return confirmed status per contract.
5. For duplicate IDs with differing payloads, report conflict.
6. Safely retry only incomplete items with bounded backoff and max attempts.
7. Maintain checkpoints and end-of-job reconciliation; never replay an entire partially committed batch blindly.

When updating the same document repeatedly, use version-checked CAS workflows rather than treating bulk insert as a general-purpose solution.

## 19. Chunking and Batch Limits: One API Call, Multiple Physical Commands

A large logical batch can exceed limits on:

- Maximum operations per batch allowed by server/driver.
- BSON document sizes.
- Wire message/command sizes.
- Client and server memory.
- Environment execution times and timeouts.
- Load on a single shard/cluster node.

The MongoDB driver automatically splits oversized logical batches into compliant wire batches. Applications can also chunk explicitly to bound memory, retries, checkpoints, and progress tracking.

### 19.1. Chunking with Original Index Mapping

```text
Original requests:  [0 .. 999]
App chunk A:        original [0 .. 199]
App chunk B:        original [200 .. 399]
...
Mongo error index:  17 in chunk B
Original index:     mapping of B[17], typically 217
```

**Never compute 217 by fixed multiplication** if chunks filtered invalid requests, deduplicated, or reordered items. Keep `List<OriginalRequest> chunkRequests` alongside `List<WriteModel> chunkOperations` and resolve via exact mapping.

### 19.2. Computing Chunk Counts

With 4,200 operations chunked at max 200 per chunk:

\[
\left\lceil \frac{4200}{200} \right\rceil = 21\ \text{chunks}
\]

If 21 chunks execute concurrently, each chunk carries its own failure/timeout risk; **`ordered(true)` inside one chunk never orders execution across parallel chunks**.

When job-wide ordering is required, run chunks sequentially or change the processing model. Never extrapolate local `ordered(true)` into global ordering across concurrent `bulkWrite` calls.

### 19.3. Application Memory

Never materialize millions of `Document` and `WriteModel` instances into one giant list upfront. A pipeline reading inputs page-by-page, validating, chunking, and writing under concurrency bounds avoids heap bloat, GC pauses, and connection pool exhaustion.

## 20. Sharding: Ordering, Distribution, and Hot Shards

On sharded collections, a bulk batch can hit multiple shards. Unordered execution can improve throughput for independent workloads, yet there is no universal rule that "unordered is always faster than ordered" on every topology.

Consider:

- Whether update/delete filters contain enough shard-key fields for targeted routing.
- Whether inserts create hot shards via monotonically increasing keys or skewed distributions.
- Whether each operation's required indexes and unique constraints exist.
- Cross-shard transaction costs and restrictions.
- Reconciling retries, chunks, and errors even when the caller views the job as one logical batch.

In sharded collections, **uniqueness enforcement and single-shard targeting** follow rules governed by the shard key and MongoDB version. Never assume arbitrary unique indexes work on every sharded deployment.

### 20.1. Choose Ordered for Dependencies, Not Because It Feels "Safer Overall"

Ordered clarifies model sequence within one batch, yet still allows partial success on error. When atomicity is needed, choose transactions. When items are independent and throughput matters, unordered is typically worth benchmarking first.

### 20.2. What to Benchmark and Monitor

| Metric | Meaning |
| --- | --- |
| `bulk.items.total` | Logical input operations |
| `bulk.items.applied` | Operations confirmed applied per contract |
| `bulk.items.write_error` | Deterministic write failures |
| `bulk.items.unknown` | Unreconciled outcomes |
| `bulk.duration.p95/p99` | Call-level latency |
| `bulk.throughput.ops_per_second` | Measured completed operations per second |
| `bulk.retry.count` | Whether retries help or amplify load |
| `bulk.chunk.count` | Chunk counts and actual sizes |
| Pool wait / server CPU / disk IOPS | Where bottlenecks form |
| Duplicate key rate | Input quality or concurrency issues |

Never put operation IDs into **metric labels** due to unbounded cardinality; use guarded traces/logs when reconciling individual intents.

## 21. API Design: Return Useful Partial Success Instead of "500"

An HTTP bulk-import API must define completion semantics and result retrieval:

- `COMPLETED`: every item has a verified outcome.
- `PARTIAL`: verified mix of applied and errored items.
- `PENDING_RECONCILIATION`: `UNKNOWN` items remain, requiring async resolution.
- `REJECTED`: pre-send validation failed, per whole-request policy.

Return `batchId` and `items` as in Section 18. Do not try to map per-item HTTP status codes; HTTP wraps the overall request outcome. HTTP `200` or `202` can fit synchronous vs. asynchronous execution; `500` should not be the sole way to report partially saved batches.

### 21.1. Key Contract Principles

1. Every input receives exactly one outcome if the API promises per-input reporting.
2. Include `operationId` for retries/reconciliation, not only `productId`.
3. Preserve `requestIndex` across chunking.
4. Never report success for unknown outcomes.
5. Distinguish `WRITE_ERROR` from `NO_MATCH/CONFLICT`.
6. Never let a retry replay the whole batch when some items already committed without idempotency.
7. Provide a `batchId`/progress lookup endpoint for long async jobs.

### 21.2. Security in Per-Item Reporting

Never echo raw `MongoBulkWriteException` messages in API responses—index details or values can leak emails, names, or other tenants' identifiers. Return stable `safeErrorCode` values such as `DUPLICATE_KEY` or `VALIDATION_FAILED`, exposing details only to authorized callers.

## 22. Two Error Classes Easily Confused: Duplicates vs. CAS Conflicts

Suppose two requests try to create `P-101`; one succeeds and the other hits duplicate key. That is a **uniqueness conflict**.

Conversely, suppose two requests update the same document with `expectedVersion=7`:

```java
UpdateOneModel<Document> cas = new UpdateOneModel<>(
    Filters.and(
        Filters.eq("_id", "P-101"),
        Filters.eq("version", 7L)
    ),
    Updates.combine(
        Updates.set("name", "Navy Shirt"),
        Updates.inc("version", 1L)
    )
);
```

One request matches and increments version; the second gets **`matchedCount=0`**, which generally **does not produce a duplicate key error or `BulkWriteError`**.

The two require different handling:

| Issue | Store feedback | Application action |
| --- | --- | --- |
| Insert violates `_id`/unique index | Write error (typically code 11000) | Determine conflict vs. same-intent retry |
| CAS misses version | Matched count doesn't increment (in summary) | If per-item needed, use operation-level commands or reconcile |
| Update writes identical value | Matched but unmodified | Do not treat as an error |
| Upsert creates document | Upsert index/ID present in result | Map back to operation index |
| Timeout after send | Outcome potentially unknown | Operation ID, idempotency, evidence-backed readback |

For many independent CAS updates needing per-item outcomes, **bounded-concurrency individual commands returning per-command results** often beats running one bulk call and guessing from summary counts.

## 23. Practice Exercises

### Exercise A: Ordered Insert with Duplicate

Collection initially contains `_id=P-2`. Input:

```text
[0] INSERT P-1
[1] INSERT P-2
[2] INSERT P-3
[3] INSERT P-4
```

**Question:** With `ordered(true)` and a write error at index 1 (no write concern or transport errors), describe the outcome. What happens if you retry the whole batch with new IDs to "fix the error"?

**Hint:** P-1 inserted per ACK, P-2 rejected as duplicate, P-3 and P-4 never attempted. Retrying with new IDs risks creating duplicate business entities; handle each item explicitly.

### Exercise B: Unordered with Two Duplicates

Collection already holds P-2 and P-4:

```text
[0] INSERT P-1
[1] INSERT P-2
[2] INSERT P-3
[3] INSERT P-4
```

`ordered(false)` batch reports errors at indices 1 and 3, `insertedCount=2`.

**Question:** Assuming full ACK and no infrastructure errors, how are the four items classified?

**Hint:** P-1 and P-3 `APPLIED`; P-2 and P-4 `WRITE_ERROR`. Do not conclude P-1 ran before P-3.

### Exercise C: Mixed Bulk

Input:

```text
[0] UPDATE P-1 WHERE version=1
[1] UPDATE P-2 WHERE version=2
[2] UPDATE P-3 WHERE version=3
```

Result has `matchedCount=2`, `modifiedCount=2`, zero write errors.

**Question:** Can you tell whether P-1, P-2, or P-3 conflicted? Why?

**Hint:** No. Total `matched=2` lacks per-update indices. If the API promises per-item CAS outcomes, switch execution mechanism or add operation records/reconciliation.

### Exercise D: Chunk Mapping

Original input indices `0..6`, where index 2 fails pre-send validation. The adapter creates operations for inputs `[0,1,3,4,5,6]`, splits chunk 1 `[0,1,3]` and chunk 2 `[4,5,6]`. Chunk 1 returns error index 2.

**Question:** Which original input index failed?

**Hint:** Original index **3**, not 2. Error indices refer to the operation list sent in that chunk call.

### Exercise E: Write Concern Timeout

Application sends 50 inserts with `WriteConcern.MAJORITY`; the driver reports a write concern error. Per-item status is uncertain.

**Question:** Can you return `FAILED` for all 50 and automatically retry with fresh IDs?

**Hint:** No; the primary may have applied some or all of them. Mark unverified items `UNKNOWN`, use stable IDs/`operationId`s, inspect authoritative state, and retry safely.

### Exercise F: Multi-Document Transaction

A flow decrements product stock, inserts a reservation, and writes an outbox event. It uses `ordered(true)`, and the reservation insert hits a duplicate key error.

**Question:** What risk remains? How would `ClientSession.withTransaction` apply?

**Hint:** Ordered bulk does not roll back the decremented stock. Wrap MongoDB edits in a transaction, enforce stock/idempotency predicates, and keep external side effects out of retryable transaction callbacks.

### Exercise G: Choosing Ordered vs. Unordered

A sync job ingests 100,000 independent profiles, each with a stable `sourceId` and no cross-item dependencies. Some records have bad data or duplicate keys.

**Requirements:** Choose mode, chunk policy, response contract, and reconciliation plan.

**Hint:** `ordered(false)` fits continuing past invalid records; use bounded chunks, preserve operation IDs and per-item errors, and never replay partially committed batches blindly. Monitor write concern, throughput, memory, and post-send timeouts.

## 24. Integration Test Matrix Against Real MongoDB

A solid implementation requires integration tests beyond unit tests:

| Scenario | Expected |
| --- | --- |
| Ordered insert, unique violation at index 1 | Index 0 applied; index 1 errored; trailing indices not attempted |
| Unordered insert, one or more duplicates | Remaining independent inserts still attempted |
| Unordered with two colliding IDs and different payloads | Never rely on "first input always wins" |
| Mixed bulk update with zero matches | No write error thrown for unmatched filters per standard API |
| Matched but unmodified | Never treated as failure |
| `upsert(true)` | Map `getUpserts()` back to exact original index |
| Duplicate on non-`_id` unique index | Never conflate with same-`operationId` retry |
| Inputs filtered pre-send | Error indices still resolve to original indices |
| Application-level chunking | No skipped or duplicated input indices |
| Batch exceeding wire batch limit | Driver splitting preserves logical index mapping |
| Timeout after partial commit | Never mark all failed; reconcile |
| Write concern timeout | Classify `UNKNOWN` accurately |
| Document validation failure | Surface right error code; no blind retries |
| Transaction hitting bulk error | Verify rollback/abort per contract |
| Retried transaction callback | Never emit external emails/events twice |
| Concurrent writers racing on CAS version | Never mark `APPLIED` from total `matchedCount` alone |
| `w:0` | Refuse to treat counts as acknowledged outcomes |

### 24.1. Unit Testing Error Index Mapping

Extract mapping logic into a pure function testable without MongoDB:

```java
@Test
void mapsChunkOperationIndexToOriginalIndex() {
    List<Integer> originalIndices =
        List.of(0, 1, 3);

    int driverErrorIndex = 2;
    int original = originalIndices.get(driverErrorIndex);

    assertEquals(3, original);
}
```

This tiny test prevents a severe bug: attributing a duplicate error to the wrong user or ID after pre-send filtering.

### 24.2. Testing Both Modes

```java
@Test
void unorderedContinuesAfterDuplicate() {
    MongoCollection<Document> c = testCollection();
    c.insertOne(new Document("_id", "P-2"));

    List<WriteModel<Document>> ops = List.of(
        new InsertOneModel<>(new Document("_id", "P-1")),
        new InsertOneModel<>(new Document("_id", "P-2")),
        new InsertOneModel<>(new Document("_id", "P-3"))
    );

    MongoBulkWriteException ex = assertThrows(
        MongoBulkWriteException.class,
        () -> c.bulkWrite(
            ops, new BulkWriteOptions().ordered(false)
        )
    );

    assertEquals(1, ex.getWriteErrors().size());
    assertEquals(1, ex.getWriteErrors().get(0).getIndex());

    assertNotNull(c.find(Filters.eq("_id", "P-1")).first());
    assertNotNull(c.find(Filters.eq("_id", "P-3")).first());
}
```

`testCollection()` is a setup helper providing an isolated collection per test run. This assumes no environment failures and MongoDB's default unique `_id`.

### 24.3. Testing Failover and Partial Responses

Mocking an exception after a call cannot prove system state when **the server applied writes and the response was lost**. In suitable integration environments, use failpoints or network fault injection to simulate:

1. Failure before sending the command.
2. Failure after the server applies some operations.
3. Failure during write concern acknowledgment.
4. Primary stepdown/failover between physical batches.
5. Driver automatic retries stacked with application retries if any.

Trace operation IDs and assert actual stored documents rather than merely asserting Java caught an exception.

## 25. Bulk Write Code Review Checklist

Before merging, verify:

1. **Which `WriteModel` types are in this batch?** Insert, update, replace, delete, `updateMany`?
2. **Are items independent?** If not, is ordered or a transaction required?
3. **Is `ordered` explicit?** If omitted, is the default understood?
4. **Can multiple operations target the same ID?** If so, what ordering invariants apply?
5. **Is batch-wide atomicity required?** If so, non-transactional bulk writes are insufficient.
6. **Which write concern is configured?** Is acknowledgment sufficient to reconcile?
7. **Does code catch `MongoBulkWriteException`?** Does it inspect `getWriteErrors()`, `getWriteConcernError()`, and summary?
8. **How do error indices map back to original inputs?** Even after filtering, chunking, or reordering?
9. **Are unmatched updates confused with write errors?** `matchedCount` is only an aggregate total.
10. **Is `modifiedCount` misused to infer which items succeeded?**
11. **Are upsert indices mapped properly?** Are upserted IDs handled?
12. **Do transport/timeout failures produce `UNKNOWN`?**
13. **Do retries carry stable idempotency keys/`operationId`s?** With bounded deadlines and backoff?
14. **Are driver retries, Spring Retry, or gateway retries accidentally nested?**
15. **Are batches chunked by count/bytes with bounded concurrency?**
16. **Are unique indexes, validation, and tenant permissions checked pre-send?**
17. **Are error codes logged safely alongside per-item metrics?**
18. **Are there integration tests for ordered/unordered, duplicates, write concern, and failover?**
19. **Do statuses distinguish "source committed" from "Redis/Cassandra/Neo4j synced"?**
20. **Are checkpoints and reconciliation in place for batches that cannot finish immediately?**

## 26. Key Takeaways

- **`ordered(true)`** executes sequentially and stops at the first write error under normal flow; changes prior to the error **do not roll back**.
- **`ordered(false)`** continues attempting remaining operations and may reorder execution; use only when operations are order-independent.
- **Bulk writes are not transactions.** For all-or-nothing across multiple documents, use MongoDB transactions and weigh their cost.
- **`BulkWriteResult` is an aggregate summary.** Inserted/matched/modified/deleted counts never identify individual successes or conflicts.
- **`MongoBulkWriteException` carries per-index write errors**, optional write concern errors, and partial summaries; always maintain mapping to original request indices.
- **Unmatched updates/replaces are not write errors.** Never infer per-item `NO_MATCH` from aggregate `matchedCount`.
- **Write concern timeouts and network timeouts never prove nothing committed.** Use `UNKNOWN`, operation IDs, idempotency, and reconciliation.
- **Never blindly retry an entire batch** after partial application, especially if generating fresh IDs or running non-idempotent operators.
- **Chunk with bounds**, limit concurrency, understand driver batch splitting, and map every error back to its input.
- **Pick ordered/unordered by business dependencies, not speed alone.** Benchmark and test duplicates, partial failures, and failovers on target topologies.
