# Bulk Operations, Batches, and Partial Success in NoSQL

When importing 50,000 products, updating thousands of order statuses, or purging expired records, applications often group many writes into a **bulk operation** or **batch**. Doing so cuts database round trips and boosts throughput. However, **a batch is not necessarily a transaction**: some operations may succeed before an error hits, others are never attempted, and sometimes the client has no idea how far the server actually wrote.

A sound design must therefore handle **partial success**, **unknown outcomes**, **idempotent retries**, and **reconciliation**.

This lesson places these concepts in the context of **NoSQL CRUD and queries**, using MongoDB for hands-on examples and extending to how other platforms express batches.

## 1. Distinguishing bulk, batch, and transaction

| Concept | Purpose | What you must NOT assume |
| --- | --- | --- |
| **Bulk operation** | Send multiple insert/update/delete commands via one API | Not automatically atomic across the set |
| **Batch** | Group items for processing in one wave | Does not automatically roll back together |
| **Client-side batching** | Group items to cut network overhead | Not automatically a single server command |
| **Transaction** | Commit or abort within a supported atomic boundary | Does not span systems outside the transaction |
| **Import job** | A multi-batch workflow with checkpoints and reporting | Not automatically transactionally consistent across millions of records |
| **Pipeline** | Reduce round-trip cost for a command sequence | Not automatically identical to transaction semantics |

Three levels must be clearly separated:

~~~text
JOB: import 10,000 products
  |
  +-- Batch 1: 500 operations
  |     +-- insert product-001: succeeded
  |     +-- insert product-002: succeeded
  |     +-- insert product-003: failed
  |
  +-- Batch 2: 500 operations
  |     +-- ...
  |
  +-- Batch 20: 500 operations

Single-document atomicity ≠ batch atomicity ≠ whole-job atomicity
~~~

In MongoDB, **modifying a single document is atomic**; yet multiple operations across multiple documents in `bulkWrite` do not automatically become an all-or-nothing unit. Even `updateMany` outside a transaction does not guarantee all documents update together or roll back together on failure.

**The primary goal of bulk is batch-processing efficiency**; atomicity must be designed and verified separately.

## 2. Why is bulk usually faster than individual requests?

Every database request pays overhead for:

- Network transmission and reception.
- Request/response protocol handling.
- Command dispatch across client, driver, and server.
- Index lookups and write execution.
- Acknowledgment at the chosen durability level.

Sending 20,000 sequential requests turns that overhead into a bottleneck. Grouping operations lets the driver pack and send commands efficiently, cutting round trips.

Still, oversized batches carry risks:

- High application memory consumption.
- Payloads exceeding request/command size limits.
- Costlier timeouts and retries.
- Write spikes impacting user-facing queries.
- Harder per-item status attribution when errors occur.
- Write contention on hot partitions or hot documents.

Therefore, **optimal batch size depends on workload**—there is no universal constant across all databases or document shapes.

## 3. Operation types in MongoDB bulk writes

MongoDB `collection.bulkWrite()` accepts a list of operations. Common types include:

| Operation | Meaning | Key note |
| --- | --- | --- |
| `insertOne` | Insert one document | Can raise duplicate key errors |
| `updateOne` | Modify one matching document | Can match zero docs without a write error |
| `updateMany` | Modify multiple documents | One operation can affect many records |
| `replaceOne` | Replace one document | Can drop fields omitted from the replacement |
| `deleteOne` | Delete one document | No match may simply yield `deletedCount = 0` |
| `deleteMany` | Delete all matching documents | Guard scope against broad accidental deletion |

Two basic error-handling modes:

- **`ordered: true`:** executes in order and **stops on the first write error**. Usually the default mode for bulk writes.
- **`ordered: false`:** attempts remaining operations even after item errors; **does not guarantee original execution order**.

Ordered mode is not a transaction. Items written before an error **can remain in the database**.

## 4. Lab 1: creating sample data

In `mongosh`, use a dedicated practice database `nosql_bulk_lab`.

> The script below drops the `orders` collection in the **practice database** so every run starts identically. Never run on production data.

~~~javascript
const lab = db.getSiblingDB("nosql_bulk_lab");

function seedOrders() {
  lab.orders.drop();

  lab.orders.insertMany([
    {
      _id: "order-A",
      customerId: "c1",
      status: "PENDING",
      totalAmount: 100000
    },
    {
      _id: "order-C",
      customerId: "c3",
      status: "PENDING",
      totalAmount: 300000
    }
  ]);
}

function makeOperations() {
  return [
    {
      insertOne: {
        document: {
          _id: "order-B",
          customerId: "c2",
          status: "PENDING",
          totalAmount: 200000
        }
      }
    },
    {
      insertOne: {
        // Intentionally duplicate _id to trigger a duplicate key error.
        document: {
          _id: "order-A",
          customerId: "c1",
          status: "PENDING",
          totalAmount: 999999
        }
      }
    },
    {
      updateOne: {
        filter: {
          _id: "order-C",
          status: "PENDING"
        },
        update: {
          $set: { status: "PAID" }
        }
      }
    }
  ];
}
~~~

A standard MongoDB collection has a default unique index on `_id`. Since `order-A` already exists, the second operation will be rejected for duplicate key.

We run the exact same three operations in two experiments, changing only `ordered`.

## 5. Lab 2: ordered bulk and unattempted operations

~~~javascript
seedOrders();

try {
  const result = lab.orders.bulkWrite(
    makeOperations(),
    { ordered: true }
  );

  printjson(result);
} catch (error) {
  print("Ordered bulk failed:", error.message);
}

printjson(
  lab.orders.find(
    {},
    { _id: 1, status: 1, totalAmount: 1 }
  )
  .sort({ _id: 1 })
  .toArray()
);
~~~

With the expected duplicate key error, execution proceeds as:

~~~text
Operation 0: INSERT order-B         ✓ succeeded
Operation 1: INSERT order-A         ✗ duplicate key
Operation 2: UPDATE order-C         — not attempted
~~~

| Document | Expected state after ordered bulk |
| --- | --- |
| `order-A` | Unchanged original order, `totalAmount = 100000` |
| `order-B` | Created |
| `order-C` | Still `PENDING` |

**Key takeaway:** operation 0 completed and **was not rolled back** when operation 1 failed. Operation 2 was never attempted because ordered bulk halted.

If the client loses connection or the server hits an error other than the duplicate key above, verify actual database state before drawing conclusions. This table shows the **expected lab scenario outcome**, not a guarantee for all error modes.

## 6. Lab 3: unordered bulk and mixed outcomes in one request

~~~javascript
seedOrders();

try {
  const result = lab.orders.bulkWrite(
    makeOperations(),
    { ordered: false }
  );

  printjson(result);
} catch (error) {
  print("Unordered bulk reported errors:", error.message);
}

printjson(
  lab.orders.find(
    {},
    { _id: 1, status: 1, totalAmount: 1 }
  )
  .sort({ _id: 1 })
  .toArray()
);
~~~

For three document-independent operations, execution typically becomes:

~~~text
Operation 0: INSERT order-B         ✓ succeeded
Operation 1: INSERT order-A         ✗ duplicate key
Operation 2: UPDATE order-C         ✓ succeeded
~~~

| Document | Expected state after unordered bulk |
| --- | --- |
| `order-A` | Unchanged |
| `order-B` | Created |
| `order-C` | Transitioned to `PAID` |

Unordered mode helps **process as many independent items as possible** rather than halting the whole batch on the first error.

However, never assume the first operation always executes before the second. If one operation inserts an order and another updates that same order, `ordered: false` is unsafe when updates depend on inserts.

## 7. Partial success: how to classify each item

A single bulk command can yield **mixed per-item outcomes**. Labeling the entire request simply "success" or "failure" loses vital information.

| Item state | Meaning | Next action |
| --- | --- | --- |
| **APPLIED** | Confirmed desired effect was applied | Record completion checkpoint |
| **NO_MATCH** | Valid update/delete matched no document | Check business preconditions |
| **REJECTED** | Explicitly rejected, e.g., duplicate key/validation | Fix input or resolve conflict |
| **NOT_ATTEMPTED** | Skipped because ordered bulk stopped early | Requeue appropriately |
| **UNKNOWN** | Uncertain due to timeout/network/write concern | Reconcile before retrying |
| **PENDING_RETRY** | Classified as eligible for later retry | Retry with backoff and idempotency |

In the ordered bulk example, we classify:

~~~text
row-001 / insert B  -> APPLIED
row-002 / insert A  -> REJECTED
row-003 / update C  -> NOT_ATTEMPTED
~~~

Yet when the client sees only a **timeout**, never assign those three states by assumption. Some operations may have written before the response was lost—mark them **UNKNOWN**.

### 7.1. A filter miss does not mean server failure

~~~javascript
lab.orders.updateOne(
  {
    _id: "order-C",
    status: "PENDING"
  },
  {
    $set: { status: "PAID" }
  }
);
~~~

If `order-C` is already `PAID`, `matchedCount` can be 0. The operation **executed validly** without finding a matching document.

Possible reasons:

1. Document does not exist.
2. Document belongs to another tenant.
3. Status was already changed earlier.
4. Version/precondition differed from expected.

Hence, inspect **final state and business contracts**, not just counts.

### 7.2. Meaning of counts in `BulkWriteResult`

A successful response typically reports:

- `insertedCount`: confirmed inserts.
- `matchedCount`: documents matched by updates.
- `modifiedCount`: documents actually changed.
- `deletedCount`: documents deleted.
- `upsertedCount` and `upsertedIds`: upserts that created new documents.

**Do not add these numbers together and call it "successful input items."** One `updateMany` can modify thousands of documents from **one operation**; one `updateOne` can match without modifying; one upsert can insert a new document.

When reporting per CSV row or API item, retain a distinct **`inputId`** to map each operation back to source records.

## 8. Error categories and appropriate handling

| Error category | Example | Retry payload verbatim? |
| --- | --- | --- |
| **Duplicate key** | Two inputs share `_id` | Not automatically; distinguish retry vs conflict |
| **Validation** | Missing required field, invalid type | No; fix input data |
| **Size limit** | Document/request exceeds limit | No; adjust model or split data |
| **Unmet write condition** | Version or status mismatch | Not blindly; reload state |
| **Throttling / transient overload** | Exhausted throughput quota or resources | Yes, with backoff |
| **Write concern** | Write may have occurred without reaching ack level | Must reconcile |
| **Network timeout** | Connection lost after sending | State may be UNKNOWN |
| **Code/operator error** | Malformed update expression | Fix code first |

Duplicate key is a clear example. It can mean:

- **The same input resent after an earlier insert succeeded**: target state already reached.
- **A different input reusing the business key with a different payload**: genuine conflict, never ignore.

Therefore, never write `catch duplicate key => success` without comparing data or operation IDs.

### 8.1. Errors indexed by operation position

Some drivers return write errors carrying **index, code, and message**. Exact exception structure depends on client version. An illustrative `mongosh` snippet:

~~~javascript
seedOrders();

try {
  lab.orders.bulkWrite(
    makeOperations(),
    { ordered: false }
  );
} catch (error) {
  print("Error name:", error.name);
  print("Message:", error.message);

  if (Array.isArray(error.writeErrors)) {
    for (const itemError of error.writeErrors) {
      printjson({
        index: itemError.index,
        code: itemError.code,
        message: itemError.errmsg || itemError.message
      });
    }
  }
}
~~~

MongoDB typically reports code **11000** for duplicate key. In production, rely on **your driver version's official error API**, not one assumed error-object shape across all versions.

With write-concern errors or dropped connections, an operation's absence from `writeErrors` **does not prove it committed**.

## 9. Ordered vs unordered should not be chosen by speed alone

| Scenario | Candidate strategy |
| --- | --- |
| Many independent inserts; maximize progress despite bad rows | Unordered |
| Later item depends on earlier item's result | Ordered, or redesign as transaction/atomic update |
| Stop immediately on the first data error | Ordered |
| Collect multiple data errors into one cleanup report | Unordered |
| Updating multiple fields in the **same document** | Single atomic update instead of multiple operations |
| Multi-document writes must all succeed together | Transaction or matching business invariant mechanism |
| Importing millions of records allowing individual rejections | Independent batches + per-item results |
| Transferring funds across accounts | Not bulk alone; requires transaction/ledger design |

### 9.1. Why ordered bulk is insufficient for money transfers

~~~text
1. Deduct 100,000 from wallet A
2. Credit 100,000 to wallet B
~~~

If step 1 succeeds and step 2 fails, ordered bulk leaves wallet A deducted. **Ordered mode does not roll back prior effects.** Use transactions within supported scopes or a consistency-controlled ledger/saga mechanism.

## 10. Splitting batches to balance throughput and recovery

A 100,000-item job might be split into 100 batches of 1,000 items. Yet 1,000 is just a **starting knob**, not a universal optimum.

Three constraints must be weighed together:

1. **Max operations** per API/driver/server limit.
2. **Byte size** of the batch and individual documents.
3. **Processing time**, memory, CPU, disk, and replication.

A batch of 1,000 100-byte records behaves very differently from 1,000 100-KB records. Drivers may internally **split a large bulk into multiple wire batches**, which does not provide cross-batch rollback either.

### 10.1. Simple chunking helper

~~~javascript
function* chunked(items, batchSize) {
  if (!Number.isInteger(batchSize) || batchSize <= 0) {
    throw new Error("batchSize must be a positive integer");
  }

  for (let i = 0; i < items.length; i += batchSize) {
    yield items.slice(i, i + batchSize);
  }
}

const ops = [
  { insertOne: { document: { _id: "x1" } } },
  { insertOne: { document: { _id: "x2" } } },
  { insertOne: { document: { _id: "x3" } } }
];

for (const batch of chunked(ops, 2)) {
  print("Batch size:", batch.length);
}
~~~

This illustrates splitting by **item count**. For large inputs, stream from source with bounded buffers and track cumulative byte sizes per batch.

### 10.2. Why oversized batches can perform worse

- One failing item complicates classification and retries.
- Timeouts leave many items UNKNOWN.
- Resending an entire large batch creates redundant load.
- Clients buffer data and hold responses longer.
- Write bursts degrade live user queries.

During testing, compare batch sizes like 50/250/1,000 or product-appropriate levels; measure **applied-item throughput**, p95 latency, retries, CPU, disk, and queue backlog.

## 11. Idempotency: the foundation for safe retries

**Idempotent** means reapplying the same logical operation leaves the system in **the same business state as applying it once**.

| Operation | What can retries cause? | Safeguard |
| --- | --- | --- |
| Insert with stable `_id` | Duplicate key on repeat | Read and compare payload by key |
| Insert generating new ID each time | Duplicate business records | Fixed business key / `operationId` |
| `$set` to fixed value | Usually reaches same state | Add version if concurrent writers exist |
| `$inc` | **Adds/subtracts multiple times** | `operationId`, ledger, or transaction |
| `$push` | Appends duplicate elements | Element key, condition, or idempotency |
| `$addToSet` | Skips already-present values | Still requires equality definition |
| Delete by `_id` | Later calls return `deletedCount = 0` | Interpret target state per contract |
| Upsert lacking unique constraint | Two writers can create duplicates | Properly scoped unique index |

### 11.1. Upsert with a stable business key

~~~javascript
lab.orders.updateOne(
  { _id: "external-order-001" },
  {
    $setOnInsert: {
      customerId: "c100",
      status: "PENDING",
      totalAmount: 150000,
      source: "external-system"
    }
  },
  { upsert: true }
);
~~~

If the record already exists, `$setOnInsert` does not overwrite current values. Retries are generally much safer than inserting with a newly generated random ID every attempt.

However, if a colliding ID holds **different content from the expected payload**, never treat it as success. Store `sourceId`, `operationId`, or `payloadHash` to verify.

### 11.2. Version-conditioned updates

~~~javascript
lab.orders.updateOne(
  {
    _id: "order-C",
    status: "PENDING",
    version: 7
  },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
);
~~~

The first call bumps version 7 → 8; retrying with expected version 7 fails to match. Yet **`matchedCount = 0`** could mean the first attempt succeeded or someone else edited the record. Confirming a specific logical operation requires storing/reconciling `operationId` or reliable state history.

### 11.3. `$inc` cannot be retried blindly

Suppose a payment deducts a balance:

~~~javascript
lab.accounts.updateOne(
  { _id: "wallet-A" },
  { $inc: { balance: -100000 } }
);
~~~

If the request times out after the server applied it, resending deducts another 100,000. For money, track **`paymentId`/`transactionId`** and processed status within the same consistency boundary as balances or ledgers. `bulkWrite` does not guarantee exactly-once business effects by itself.

## 12. Write concern and uncertain outcomes

Four situations to distinguish:

- **Write error:** server rejected the operation (e.g., duplicate key or schema validation).
- **Write concern error:** the write may have occurred yet failed to achieve desired acknowledgment before timeout.
- **Network error/timeout:** client does not know how far the server received or executed.
- **Filter miss:** operation executed without modifying any record; normally not a write error.

On client timeout, three realities are possible:

~~~text
A. Command never reached the server
B. Command arrived and partially executed
C. Command finished, but response was lost
~~~

Because the client cannot tell, assign **UNKNOWN** and reconcile—never assume nothing was written.

Some drivers support **retryable writes** under specific conditions, yet that does not automatically allow retrying an **entire job** or external service calls without idempotent design.

Under **unacknowledged writes**, applications also cannot rely on detailed per-item results to confirm persistence. For reconcilable data, align acknowledgment and durability levels with business requirements.

## 13. Transactions when operations must commit or abort together

Suppose an order requires:

1. Marking payment succeeded.
2. Decrementing available inventory.
3. Recording a ledger entry.

If business logic demands **all succeed together** within a database-supported scope, use a transaction or equivalent invariant-preserving design. Ordered bulk **is not enough**.

Illustrative MongoDB transaction example:

~~~javascript
const session = lab.getMongo().startSession();

try {
  session.startTransaction();

  const txDb = session.getDatabase("nosql_bulk_lab");

  const result = txDb.orders.bulkWrite(
    [
      {
        updateOne: {
          filter: { _id: "order-A", status: "PENDING" },
          update: { $set: { status: "PAID" } }
        }
      },
      {
        updateOne: {
          filter: { _id: "order-C", status: "PENDING" },
          update: { $set: { status: "PAID" } }
        }
      }
    ],
    { ordered: true }
  );

  // Illustration: verify preconditions before committing.
  if (result.matchedCount !== 2) {
    throw new Error("At least one order was not PENDING");
  }

  session.commitTransaction();
} catch (error) {
  session.abortTransaction();
  throw error;
} finally {
  session.endSession();
}
~~~

This shows **transaction boundaries**, not a complete production transaction handler. Real apps need transient-error retries, uncertain-commit handling, transaction size/time limits, and guards against repeating external side effects.

**Multi-document transactions carry cost**—never wrap a million-row import in one giant transaction just to avoid designing checkpoints. Scope transactions to **business units** (e.g., one order and its coupled changes), while the overall job runs independent units with per-item reporting.

## 14. Java MongoDB Driver: `bulkWrite` and error details

In the Java synchronous driver, a collection accepts a list of `WriteModel<Document>`. The example assumes `collection` is a `MongoCollection<Document>` connected to the practice database.

~~~java
import com.mongodb.MongoBulkWriteException;
import com.mongodb.bulk.BulkWriteError;
import com.mongodb.bulk.BulkWriteResult;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.UpdateOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

import java.util.List;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

public class BulkImportExample {
    public static void write(MongoCollection<Document> collection) {
        List<WriteModel<Document>> operations = List.of(
            new InsertOneModel<>(
                new Document("_id", "order-B")
                    .append("status", "PENDING")
            ),
            new InsertOneModel<>(
                new Document("_id", "order-A")
                    .append("status", "PENDING")
            ),
            new UpdateOneModel<>(
                eq("_id", "order-C"),
                set("status", "PAID")
            )
        );

        try {
            BulkWriteResult result = collection.bulkWrite(
                operations,
                new BulkWriteOptions().ordered(false)
            );

            System.out.println(
                "Inserted=" + result.getInsertedCount()
                + ", Matched=" + result.getMatchedCount()
                + ", Modified=" + result.getModifiedCount()
            );
        } catch (MongoBulkWriteException ex) {
            for (BulkWriteError err : ex.getWriteErrors()) {
                System.out.println(
                    "Operation index=" + err.getIndex()
                    + ", code=" + err.getCode()
                    + ", message=" + err.getMessage()
                );
            }

            if (ex.getWriteConcernError() != null) {
                System.out.println(
                    "Write concern issue: "
                    + ex.getWriteConcernError().getMessage()
                );
            }

            // Classify outcomes, reconcile against actual state,
            // and retry only appropriate logical operations.
        }
    }
}
~~~

Classes and accessors match the MongoDB Java sync driver; exception details can vary across versions. Beyond `MongoBulkWriteException`, also catch **network errors and other exceptions** so `UNKNOWN` outcomes are never missed.

### 14.1. Maintaining operation index → `inputId` mappings

~~~text
operations[0] -> row-001 / order-B
operations[1] -> row-002 / order-A
operations[2] -> row-003 / order-C
~~~

When an error reports index 1, the app maps it to **row-002**. To avoid relying on transient array indices across multi-batch layers, persist stable `inputId` and `operationId` values in job state.

Never log full sensitive payloads on error unless required and authorized.

## 15. Import APIs must report per-item status

A hypothetical request:

~~~json
{
  "jobId": "import-01",
  "items": [
    {
      "inputId": "row-001",
      "orderId": "order-B",
      "action": "CREATE"
    },
    {
      "inputId": "row-002",
      "orderId": "order-A",
      "action": "CREATE"
    },
    {
      "inputId": "row-003",
      "orderId": "order-C",
      "action": "MARK_PAID"
    }
  ]
}
~~~

An application response might be shaped as:

~~~json
{
  "jobId": "import-01",
  "state": "COMPLETED_WITH_ERRORS",
  "items": [
    { "inputId": "row-001", "state": "APPLIED" },
    {
      "inputId": "row-002",
      "state": "REJECTED",
      "code": "DUPLICATE_BUSINESS_KEY"
    },
    { "inputId": "row-003", "state": "APPLIED" }
  ]
}
~~~

This is an **illustrative API schema**, not a raw MongoDB response. With ordered bulk in the error scenario above, `row-003` would be `NOT_ATTEMPTED`. After a network timeout, some items would be `UNKNOWN`.

An API may return HTTP `200` with per-item statuses, `202 Accepted` for async jobs, or another documented convention. **HTTP success never proves every item succeeded**, especially for bulk APIs.

### 15.1. Job state vs item state

~~~text
QUEUED -> RUNNING
           |
           +--> COMPLETED
           +--> COMPLETED_WITH_ERRORS
           +--> RECOVERING (still has UNKNOWN/PENDING_RETRY)
           +--> CANCELLED/FAILED per contract
~~~

Never mark a job completed merely because **all batches were sent**. You must know which items are confirmed and which still await reconciliation.

For a million-item job, do not return a million statuses in one payload. Return `jobId`, expose a progress endpoint, and serve paginated error reports or downloadable files.

## 16. Checkpoints and recovery after worker crashes

A common bug:

~~~text
Worker reads 10,000 CSV rows
Worker successfully writes 7,000 rows
Worker saves checkpoint: "read through row 10,000"
Worker crashes

Restart from row 10,001 => skips 3,000 rows.
~~~

Checkpoints must reflect **items confirmed at their target state**, not merely items read or dispatched.

### 16.1. Recommended processing flow

~~~mermaid
flowchart TD
    A[Read input, assign stable ID] --> B[Validate and normalize]
    B --> C[Split batches by item/byte cap]
    C --> D[Send bulkWrite]
    D --> E{Deterministic result?}
    E -->|Yes| F[Classify each input]
    E -->|No| G[Mark UNKNOWN]
    G --> H[Reconcile by business key and operationId]
    H --> F
    F --> I{Reached target state?}
    I -->|Yes| J[Checkpoint APPLIED]
    I -->|No| K[REJECTED or PENDING_RETRY]
    K --> L[Conditional retry with backoff]
    L --> C
~~~

### 16.2. Reconciling `UNKNOWN` states

For an input:

~~~text
inputId       = row-042
businessKey   = external-order-042
operationId   = import-01:row-042
payloadHash   = sha256(normalizedPayload)
~~~

After a timeout:

- Document exists containing matching `operationId` or payload/hash → evidence the operation already applied.
- Absent → verify whether the in-flight write could still land; retry using unique keys and idempotent writes.
- Exists with same key yet different payload → conflict; never overwrite blindly.
- Record has a newer version → evaluate business rules before retrying.

**A single read right after timeout does not prove the server will not commit a moment later.** Unique keys, conditional writes, and idempotency still must hold at the database layer.

### 16.3. Writing checkpoints can fail too

If business data committed yet saving `job_items` failed, the worker will reprocess the item. Hence every logical operation must remain retry-safe. When job state and business data must be **mutually atomic**, consider transactions or recording events within the same consistency boundary.

## 17. Not just inserts: `updateMany`, `replace`, and `delete`

### 17.1. `updateMany` can touch multiple documents

~~~javascript
lab.orders.bulkWrite([
  {
    updateOne: {
      filter: { _id: "order-A" },
      update: { $set: { status: "PAID" } }
    }
  },
  {
    updateMany: {
      filter: { status: "PENDING" },
      update: { $set: { needsReview: true } }
    }
  }
], { ordered: true });
~~~

There are two operations, yet `updateMany` can modify many documents. Thus `modifiedCount` **does not equal successful operation count**.

With `ordered: false`, if a later operation depends on state mutated by an earlier operation, results become unpredictable.

### 17.2. `replaceOne` can drop fields

~~~javascript
lab.orders.replaceOne(
  { _id: "order-A" },
  {
    _id: "order-A",
    customerId: "c1",
    status: "PAID"
  }
);
~~~

If the old document had `totalAmount`, replacement drops it unless included in the replacement body. Bulk importers must distinguish **full replacement** from **partial update**. For a few fields, `$set` is far safer.

### 17.3. `deleteMany` and soft delete

~~~javascript
lab.orders.deleteMany({
  status: "CANCELLED",
  createdAt: {
    $lt: new Date("2025-01-01T00:00:00Z")
  }
});
~~~

One `deleteMany` can wipe vast numbers of documents. If policy mandates **soft delete**, never substitute hard delete just for bulk convenience. If per-record reporting is needed, a broad delete also does not emit per-ID outcomes like keyed `deleteOne` calls.

## 18. Batches in other NoSQL engines

The word "batch" carries different guarantees across products.

### 18.1. DynamoDB `BatchWriteItem`

`BatchWriteItem` groups **Put/Delete** requests subject to item and payload caps; under common API limits, up to **25 Put/Delete requests** per call. Key points:

- Does not support arbitrary `UpdateItem` calls.
- Puts overwrite existing items; `PutItem`-style `ConditionExpression` rules cannot be expressed directly here.
- **Not an all-or-nothing transaction.**
- Responses can return **`UnprocessedItems`** when items could not be processed.
- Retry **only the unprocessed items** with exponential backoff and jitter.

Illustrative response snippet:

~~~json
{
  "UnprocessedItems": {
    "Orders": [
      {
        "PutRequest": {
          "Item": {
            "PK": { "S": "ORDER#42" },
            "status": { "S": "PENDING" }
          }
        }
      }
    ]
  }
}
~~~

Items inside `UnprocessedItems` were not processed in that call. When the entire call fails or drops connection, handle uncertain outcomes separately.

When multi-item atomicity is required, DynamoDB offers **transaction APIs** with different scope and limits.

### 18.2. Elasticsearch / OpenSearch Bulk API

An HTTP request can succeed while **individual items inside fail**. Sample response:

~~~json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "p1",
        "status": 201
      }
    },
    {
      "index": {
        "_id": "p2",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception"
        }
      }
    }
  ]
}
~~~

Inspect `errors` and **each item's status**. Mapping errors usually require fixing data; throttling errors (`429`) can be retried with backoff. Never assume HTTP `200` means all items indexed cleanly.

### 18.3. Redis pipelines

Redis pipelining reduces round trips by sending commands without waiting for each reply individually. However, **pipelines are not atomic**.

~~~text
SET key:a 1       -> succeeds
INCR key:b        -> may fail if key:b holds an incompatible type
SET key:c 3       -> succeeds
~~~

Redis `MULTI/EXEC` provides its own transaction model without rolling back prior commands if one command hits a runtime error like SQL transactions do. Understand Redis semantics before relying on them for business invariants.

### 18.4. Cassandra CQL `BATCH`

Cassandra provides `BEGIN BATCH ... APPLY BATCH` in logged and unlogged forms. It is **not a general speedup tool for independent bulk inserts**:

- Logged batches use batchlog recovery to ensure mutations eventually apply per Cassandra guarantees—**not full SQL-style transaction isolation**.
- Unlogged batches differ in semantics and recovery guarantees.
- Multi-partition batches add coordinator overhead and are often slower than well-paced async driver writes.

Design around partition keys, consistency levels, topology, batch types, and exact engine version docs.

## 19. Measuring bulk performance accurately

Useful metrics:

| Metric | Meaning |
| --- | --- |
| **Applied items/second** | Items **reaching target state** per second |
| **p50/p95/p99 latency** | Latency distribution including tail |
| **Error rate** | Rejected item ratio |
| **Retry rate** | Retried item ratio |
| **UNKNOWN rate** | Items left uncertain after failures |
| **Queue/backlog** | Pending items and job lag |
| **CPU, RAM, disk, network** | Client and database resource usage |
| **Index/replication lag** | Impact on concurrent read paths |
| **Recovery time** | Time to resume cleanly after a crash |

A benchmark boasting 20,000 operations/sec with 30% retries and 10% rejections **does not mean 20,000 valid records landed per second**.

### 19.1. Testing across batch sizes and concurrency

| Run | Batch size | Concurrent workers | Question |
| --- | ---: | ---: | --- |
| A | 50 | 1 | How large is per-request overhead? |
| B | 250 | 1 | How much does throughput rise? |
| C | 1,000 | 1 | Do large batches inflate tail latency? |
| D | 250 | 4 | Can the database sustain concurrent writes? |
| E | 1,000 | 4 | Do throttling or hot partitions appear? |

These are **suggested test points to observe**, not default optima. Use representative data: small/large docs, malformed rows, hot keys, real indexes, concurrent reads, and background load.

### 19.2. Test correctness, not just speed

Beyond latency, verify:

- Zero missing records.
- Zero duplicate business records.
- Zero double-applied balances/quantities on retries.
- Zero dropped fields from improper replace calls.
- Zero forgotten items after ordered errors.
- Jobs never mark `COMPLETED` while `UNKNOWN` items remain.
- Live APIs stay within SLO while bulk runs.

A blazing-fast pipeline that drops or duplicates records **fails requirements**.

## 20. Common design pitfalls

### 20.1. Treating ordered as all-or-nothing

Ordered mode stops on error without rolling back prior operations. If all-or-nothing is required, use transactions or business compensation.

### 20.2. Retrying an entire batch containing `$inc`

Some items may have incremented before the timeout, so retrying double-counts them. Use operation IDs or conditional target states.

### 20.3. Using unordered mode for dependent operations

An update needing an inserted document can execute before the insert. Split dependencies or use ordered/transactional boundaries.

### 20.4. Catching an exception and reporting every item failed

Earlier items may already have written. Classify per item.

### 20.5. Seeing HTTP 200 and reporting every item succeeded

Bulk APIs can embed item-level failures. Always inspect detailed per-item results.

### 20.6. Checkpointing items read instead of items confirmed

Crash recovery skips uncommitted items. Checkpoint verifiable final states.

### 20.7. Storing only offsets without input IDs

If source ordering shifts, offsets stop matching earlier records. Use reliable snapshots/cursors and stable IDs.

### 20.8. Oversized batches

Huge payloads spike memory, timeouts, and retry blast radius. Cap operation counts, byte sizes, and concurrency.

### 20.9. Buffering the entire input in RAM

Stream inputs and flush per batch rather than holding millions of documents in one array.

### 20.10. Ignoring write concern and network uncertainty

A lost response never proves nothing wrote. Track `UNKNOWN`, reconcile, and retry idempotently.

### 20.11. Treating every duplicate key as success

A duplicate can be a valid retry **or a real conflict**. Compare business keys and payloads.

### 20.12. Using giant transactions instead of recovery logic

Long transactions drain resources; keep atomic boundaries tight around business units and checkpoint the job.

### 20.13. Dropping `inputId` mappings

When imports fail, you will not know which source rows need fixing. Maintain `inputId` → status/error/attempt tracking.

### 20.14. Canceling a job and assuming everything rolled back

Cancellation stops only unsent work; already committed batches may require explicit compensation.

## 21. Practice exercises

### Exercise 1. Is a bulk job a transaction?

A job importing 100,000 products is split into 100 batches. Can you conclude the whole job is atomic?

**Hint:** No. A multi-batch job is not inherently atomic.

### Exercise 2. Ordered bulk hitting duplicate key

Op 0 inserts B, Op 1 inserts duplicate A, Op 2 updates C. After ordered bulk, what state are B and C in?

**Hint:** B may already be created; C was never attempted.

### Exercise 3. Unordered bulk

With the same three independent operations and only a duplicate key error, how does the outcome differ?

**Hint:** The server continues attempting remaining ops, so C can move to PAID even though A was rejected.

### Exercise 4. `matchedCount` equals 0

A conditional update `status: "PENDING"` matches nothing. Is this definitely a write error?

**Hint:** No. The document may be missing or already in another status.

### Exercise 5. Retrying a balance deduction

`$inc: {balance: -100}` times out, the client retries, and the balance drops twice. What design change is needed?

**Hint:** Idempotency via transaction ID/ledger, never blind retries.

### Exercise 6. Valid retry duplicate or conflict?

Inserting `external-order-01` raises duplicate key. When can you treat it as target state reached, and when must you raise a conflict?

**Hint:** Compare the existing record against the intended logical operation and payload.

### Exercise 7. Write concern error

A bulk write raises a write concern error. Can you mark every item `NOT_ATTEMPTED`?

**Hint:** No. Some writes may already have applied; mark `UNKNOWN` and reconcile.

### Exercise 8. DynamoDB `UnprocessedItems`

`BatchWriteItem` returns 5 of 25 items in `UnprocessedItems`. How should you handle them?

**Hint:** Retry only the unprocessed items with backoff/jitter, rather than blindly resending all 25.

### Exercise 9. Choosing transactions

Creating an order, deducting inventory, and writing a ledger entry must all succeed together. Is ordered bulk enough?

**Hint:** No. You need a transaction or equivalent consistency mechanism at the business boundary.

### Exercise 10. Broken checkpoint

A worker reads 10,000 rows, writes 7,500, crashes, and its checkpoint recorded 10,000. What is the consequence?

**Hint:** 2,500 rows can be skipped. Checkpoint only confirmed states.

### Exercise 11. API design

Construct a response for four inputs: two `APPLIED`, one `REJECTED` for duplicate key, and one `UNKNOWN` from timeout.

**Hint:** Include `jobId`, job status `RECOVERING` while `UNKNOWN` remains, and per-item results keyed by `inputId`.

### Exercise 12. Measuring throughput

A benchmark reports 10,000 operations/sec with 25% retries and 5% rejections. Can you claim 10,000 valid records/sec?

**Hint:** No; measure items reaching final target state per second alongside retry and error cost.

## 22. Workflow for building a NoSQL bulk job

When designing a batch write feature, decide in order:

1. **Define business units:** which operations are independent, and which must commit together?
2. **Choose atomic boundaries:** single document, small transaction, or compensating workflow.
3. **Assign stable identifiers:** business key, `inputId`, `operationId`, and version.
4. **Pick the right operations:** insert/update/upsert/replace/delete, and verify idempotency.
5. **Choose ordered vs unordered** based on dependencies, not speed alone.
6. **Size batches** by item count, bytes, timeout, and resource limits.
7. **Select write concern** matching durability needs.
8. **Parse and classify results** per item, not just per request.
9. **Reconcile `UNKNOWN` outcomes** instead of retrying blindly.
10. **Checkpoint confirmed completion** so workers resume safely.
11. **Benchmark under errors and retries**, watching throughput and tail latency.
12. **Report clearly**, distinguishing received, sent, applied, and reconciled counts.

**Conclusion:** Bulk operations and batches boost throughput **without guaranteeing all-or-nothing success**. A reliable design tracks **applied, rejected, unattempted, and unknown items**, and can resume or recover **without writing duplicates or corrupting business state**.
