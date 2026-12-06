# Preserving the Mapping Between Source Records and Per-Operation Outcomes

A Java process imports **1,200 lesson-completion events** into data stores. The system splits the list into batches, drops invalid records, deduplicates some records, and sends write commands to MongoDB, Redis, Cassandra, or Neo4j. One batch returns **three indexed errors**, another returns a set of **unprocessed commands**, and a third **loses its response after sending**. If the application only records "batch succeeded/failed" or mechanically zips responses with source records by position, it can:

- Incorrectly report that source record #147 failed when the actual error belonged to operation #12 **of the filtered batch**.
- Resend the entire batch even though 22 out of 25 commands were confirmed processed, overwriting newer data or duplicating side effects.
- Mark a record as successfully written just because the command did not appear in the error list, even though **write concern** or a network issue leaves the outcome uncertain.
- Drop records with no returned item because an operation **did not match a condition**, was filtered out, or was rejected before sending.
- Fail to reconcile error responses when asynchronous command completion order changes.

That is why **"Preserving the mapping between source records and per-operation outcomes"** is not merely summing success counts. It is a contract covering **identity, ordering, completion evidence, and recoverability** between source data and every command sent to a target store.

This lesson belongs to the **Batch Operations** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`: learning how Java applications access NoSQL storage models including document (MongoDB), key–value (Redis), wide-column (Cassandra), and graph (Neo4j), while evaluating drivers, reads/writes, indexes, consistency, transactions, scaling, and error handling. The lesson also compares **DynamoDB** because its batch APIs provide a very clear example of partially processed results. The focus is designing a Java adapter capable of **tracing source → command → outcome** even under filtering, batching, async execution, retries, out-of-order responses, and lost acknowledgments.

> **Core Rule:** Never infer a source record's status from the aggregate status of an entire batch. Every operation must have **a stable reference**, outcomes may only be recorded to the **extent that the response actually proves**, and uncertain outcomes must be reconciled or replayed idempotently.

## 1. Data Contract: One Source Record Does Not Equal One Target Operation

Suppose the source is an event log:

```json
{
  "sourceSystem": "learning-events",
  "sourcePartition": "tenant-t1-user-u42",
  "sourceOffset": "00000147",
  "eventId": "evt-901",
  "eventVersion": 4,
  "tenantId": "t1",
  "userId": "u42",
  "lessonId": "l03",
  "status": "COMPLETED"
}
```

One event may produce:

1. An upsert command for learner progress in MongoDB.
2. A write command for latest-status cache in Redis.
3. An insert command for activity history in Cassandra.
4. An update command for a learned relationship in Neo4j.

These are **four distinct target operations** from the same source. A succeeded MongoDB call **does not** prove Redis/Cassandra/Neo4j succeeded as well. Conversely, a source record may be skipped due to duplication/stale version, or fan out into multiple sub-operations such as writing an event and updating a checkpoint.

```mermaid
flowchart LR
  S["Source event evt-901 / offset 147"] --> T["Transform + validate"]
  T --> M["MongoDB: upsert progress"]
  T --> R["Redis: update cache"]
  T --> C["Cassandra: append event"]
  T --> N["Neo4j: update relation"]
  M --> L["Per-operation ledger"]
  R --> L
  C --> L
  N --> L
  L --> A["Ack/checkpoint source when policy met"]
```

Therefore, the minimum tracking unit should be **source record × target operation** (or an equivalent unique business operation ID), not merely `eventId` if one event generates multiple side effects.

### 1.1. Three Identity Layers That Must Not Be Mixed

| Layer | Example | Used for | Stable across retries? |
| --- | --- | --- | --- |
| **Source identity** | `learning-events/t1-u42/00000147` | Pinpointing the input record position | Must be stable when re-reading the same source |
| **Business/event identity** | `evt-901` | Preventing duplicate event processing, reconciliation | Must be stable across redeliveries |
| **Operation identity** | `evt-901/mongodb-progress/v4` | Deduplicating and auditing each target effect | Must be stable for the same intent |
| **Target key** | `(tenantId=t1,userId=u42,lessonId=l03)` | Locating the target object for read/write | Business-stable, though multiple operations may share it |
| **Batch ID** | `batch-2026-11-29-14` | Coordinating a group of requests | May change when splitting/rerunning batches |
| **Local request index** | `12` | Looking up indexed errors in a single driver call | **Not** stable if the batch is reordered/split |

**An Operation ID is not a local index.** A retry may resend only three records, turning an operation originally at index 12 of the old batch into index 0. If you only store "operation 12 failed" without the reference, the application can no longer tell which event it belonged to.

### 1.2. One Target Operation Also Does Not Mean One Record Was Modified

An `UpdateOne` command can match 1 document whose values already match, resulting in `modifiedCount=0`. A Neo4j `MERGE` can match an existing node/edge; a Redis `SETNX` may skip writing because the key already exists. These cases must distinguish:

- **The request was processed/acknowledged.**
- **Whether the business condition matched.**
- **Whether the data state actually changed.**
- **Whether the idempotency goal was satisfied.**

Never assign a generic `SUCCESS` status and infer "exactly one new row was created."

## 2. Four Questions to Answer for Every Source Row

Each input record needs to track at least:

1. **Was it selected for submission?** Validation, deduplication, routing, and business conditions may filter it out before calling the database.
2. **If sent, what command was built?** Target store, key, operation type, payload/version, operation ID, and request index.
3. **What does the response prove?** Processed, unprocessed, condition failed, explicit error, or unknown outcome?
4. **What action follows?** Ack source, retry only the unprocessed subset, reconcile by key/operation ID, move to retry queue/DLQ, or report a fixable error.

An in-memory map may suffice for **a single short request**, yet a durable pipeline must have **checkpoint/ledger storage** or a deterministic reconstruction mechanism from source events upon worker crash.

### 2.1. Immutable Source Reference Model

```java
import java.util.Map;

record SourceRef(
    String sourceSystem,
    String sourcePartition,
    String sourceOffset,
    String eventId,
    long eventVersion
) {}

record OperationRef(
    SourceRef source,
    String operationId,
    String targetStore,
    String targetCollection,
    String operationKind,
    String targetKey,
    String payloadHash
) {}

record SubmittedOperation<T>(
    OperationRef reference,
    int batchNumber,
    int requestIndex,
    T command
) {}
```

`T` is the driver-built command, such as MongoDB `WriteModel<Document>`, Redis command metadata, or DynamoDB `WriteRequest`. In a real design, encode `targetKey` cleanly to avoid collisions from joining fields with delimiters; `payloadHash` should be computed from a reliable canonicalized payload, not `toString()` on an arbitrarily ordered object/map.

**Invariant:** Once an `OperationRef` is created for a given business event and target, retries **must not arbitrarily regenerate the operation ID**. If input has a different payload while reusing the same operation ID, report an **idempotency conflict** instead of treating it as the same request.

## 3. Each Outcome Kind Carries a Different Level of Proof

No single enum fits every NoSQL driver cleanly. A useful intermediate model:

| Status | Proof | Can auto-ack source? |
| --- | --- | --- |
| `SKIPPED_VALIDATION` | Invalid input before sending | Do not ack as written; handle per policy |
| `SKIPPED_DUPLICATE` | Reconciled duplicate input | May ack if dedupe policy is proven |
| `NOT_SUBMITTED` | Never sent due to early ordered-batch stop or budget | No |
| `ACKNOWLEDGED` | Adapter received a valid processing response | Depends on operation semantics and durability policy |
| `NO_MATCH` | Proof that query/update matched no specific target | Per business goal |
| `CONDITION_REJECTED` | Conditional command rejected; must check duplicate/conflict | Do not treat as success |
| `WRITE_REJECTED_KNOWN` | API explicitly reported a write error/rejection; classify code and reconcile | Do not treat as success |
| `UNPROCESSED_RETRYABLE` | API explicitly reported command unprocessed in partial response | No; retry only this subset |
| `REJECTED_PERMANENT` | Confirmed validation/schema/permission error | No; fix input or config |
| `UNKNOWN_OUTCOME` | Timeout/reset/write concern leaves result undetermined | Do not ack; reconcile/idempotent replay |
| `BUDGET_EXHAUSTED` | Ran out of attempts/deadline with work remaining | Retain for retry/investigation |

**`ACKNOWLEDGED` does not mean "modified exactly one record."** With bulk APIs, the driver may only expose total `matchedCount` and `modifiedCount` for the whole batch without per-`UpdateOne` status. Without granular proof, do not mark individual source rows as `NO_MATCH` or `MODIFIED`.

### 3.1. Distinguishing Errors with Responses from Lost Responses

```mermaid
flowchart TD
  A["Send a group of operations"] --> B{"Valid response received?"}
  B -->|Yes| C{"Per-item error/unprocessed present?"}
  C -->|No| D["Acknowledged per API semantics"]
  C -->|Yes| E["Map by index/key/operation ref"]
  E --> F["Retry unprocessed subset or handle explicit errors"]
  B -->|No, timeout/reset| U["UNKNOWN_OUTCOME"]
  U --> R["Reconcile by op ID/version/key or idempotent replay"]
```

A client disconnect exception **is not** proof that the server rolled back everything. Likewise, an "HTTP 200 response" **is not** proof that DynamoDB `UnprocessedItems` is empty or that certain pipeline commands did not return individual failures.

### 3.2. "An Atomic Batch" Differs from "Per-Item Status"

A Neo4j transaction containing 100 commands can commit or roll back **the entire transaction**, yet an `UNWIND` query returning 80 rows does not automatically mean the remaining 20 sources errored. They may have been filtered out by `MATCH`, `WHERE`, or merged duplicates. A Cassandra logged batch also does not return a per-CQL-statement success/failure list like an API returning `List<Outcome>`. You must understand each system's **own** atomicity, isolation, and response contract.

## 4. Why Positional Mapping Breaks After Filtering and Batching

Suppose the source has 8 records:

| Source ordinal | Event | Validation/transform | Sent operation |
| ---: | --- | --- | --- |
| 0 | `e100` | valid | Mongo upsert |
| 1 | `e101` | invalid schema | not sent |
| 2 | `e102` | valid | Mongo upsert |
| 3 | `e103` | duplicate of `e102` | skipped per dedupe policy |
| 4 | `e104` | valid | Mongo upsert |
| 5 | `e105` | valid | Mongo upsert |
| 6 | `e106` | valid | Mongo upsert |
| 7 | `e107` | valid | Mongo upsert |

Actual operations list after transform: `[e100,e102,e104,e105,e106,e107]`. Split into batch size 3:

```text
Batch 0:
  request index 0 -> source ordinal 0 -> e100
  request index 1 -> source ordinal 2 -> e102
  request index 2 -> source ordinal 4 -> e104

Batch 1:
  request index 0 -> source ordinal 5 -> e105
  request index 1 -> source ordinal 6 -> e106
  request index 2 -> source ordinal 7 -> e107
```

An error at `index=1` in **Batch 1** belongs to `e106`, **not** source ordinal 1 (`e101`) and not `e102`. If a worker regroups retries into a new batch, indices shift again. Hence you must map `(batch/request identity, requestIndex) → OperationRef → SourceRef`.

### 4.1. Never Use Local Index Alone as a Global Identifier

`index=1` is meaningful only within the request response containing it. Do not store a global table of `errorIndex=1` for reconciliation. Store:

```text
requestAttemptId
batchId / subBatchId
localRequestIndex
operationId
sourceRef
targetKey
driverResponseCategory
timestamp
```

A retried command can appear across multiple attempts. The ledger must allow multiple attempt records to reference **one stable operation ID**.

### 4.2. Deduplication Must Not Drop Tracked Source Decisions

If `e103` duplicates `e102` and is not sent, record `SKIPPED_DUPLICATE(source=e103, canonical=e102)` for reconciliation. If two inputs share payload and event ID yet produced different side effects, raw content dedupe alone is unsafe.

Dedupe keys must match business rules, e.g., `(tenantId,eventId,targetOperationKind)`. Two events with different event IDs targeting the same `lessonId` may be two valid distinct events; do not merge them unconditionally just because they update the same target key.

## 5. Distinguishing Identity, Mapping, Order, and State

| Concept | Keep stable? | Why |
| --- | --- | --- |
| `SourceRef` | Yes | Identifies which input produced the command |
| `OperationRef` | Yes | Idempotency, audit, replay, status |
| `TargetKey` | Business-stable | Inspect target object after unknown outcome |
| `RequestAttemptId` | Fresh per send | Binds responses/errors of each call |
| `requestIndex` | Fresh per request | Mongo indexed error/upsert mapping |
| `SubmissionOrder` | Meaningful for ordered APIs | Identifies unattempted tail |
| `CompletionOrder` | May vary | Futures/callbacks finish out of input order |
| `PayloadHash` | Immutable for same intent | Distinguishes valid duplicate from conflict |
| `FinalOutcome` | Monotonically updated by proof | Prevents downgrading applied to unknown via late retry |

**Never equate completion order with source order.** Async task #50 can finish before task #2. Continuously appending results and `zip`ping them against source inputs breaks mapping the moment completions arrive out of order.

## 6. Java Model for a Per-Operation Ledger

An adapter should return identified outcomes rather than a bare `List<Boolean>`:

```java
enum OutcomeKind {
    SKIPPED_VALIDATION,
    SKIPPED_DUPLICATE,
    NOT_SUBMITTED,
    ACKNOWLEDGED,
    NO_MATCH,
    CONDITION_REJECTED,
    WRITE_REJECTED_KNOWN,
    UNPROCESSED_RETRYABLE,
    REJECTED_PERMANENT,
    UNKNOWN_OUTCOME,
    BUDGET_EXHAUSTED
}

record OperationOutcome(
    OperationRef operation,
    String attemptId,
    OutcomeKind kind,
    String errorCategory,
    String evidence,
    boolean requiresReconciliation
) {}
```

`errorCategory` should be a normalized code free of sensitive payloads or credentials; `evidence` should store only enough audit context, such as driver error code/index, request ID, version, or reconciliation result. Never expose raw exception messages in public APIs if they might leak secret keys/payloads.

### 6.1. Result Ledger Design Invariants

1. Every **source operation** has a unique ID and a traceable outcome.
2. One operation can have multiple attempts, yet only one **business intent**.
3. Verified outcomes cannot be regressed by a late response from an older attempt.
4. Transient errors are not conflated with invalid input.
5. Pending work is not discarded when retry budgets exhaust.
6. Source ack/checkpoint advances only when **mandatory operations** satisfy completion policy.
7. Side effects that cannot roll back across stores require outbox/saga/compensation or accepted eventual consistency.
8. Distinguish `APPLIED`, `ALREADY_APPLIED`, and `NO_MATCH` only when the API or a readback step **actually provides proof**.

### 6.2. Example Ledger After One Submission

```text
source=event-100  op=mongo-progress/v4 attempt=a1  ACKNOWLEDGED
source=event-101  op=mongo-progress/v4 attempt=none SKIPPED_VALIDATION
source=event-102  op=mongo-progress/v4 attempt=a1  REJECTED_PERMANENT(E11000)
source=event-103  op=mongo-progress/v4 attempt=none SKIPPED_DUPLICATE(event-102)
source=event-104  op=mongo-progress/v4 attempt=a1  ACKNOWLEDGED
source=event-105  op=redis-cache/v4     attempt=a2  UNKNOWN_OUTCOME
```

Row `e103` is not lost just because no request was sent, and `e105` is not marked definitely failed just because Redis did not return an ACK.

## 7. Pipeline Flow: Map Before Calling the Driver

```mermaid
flowchart TD
  A["Source records + stable IDs"] --> B["Validate / route / canonical dedupe"]
  B --> C["Emit one or more OperationRef per source"]
  C --> D["Build immutable batch commands + index map"]
  D --> E["Submit with attempt ID"]
  E --> F{"Complete API response?"}
  F -->|Yes| G["Interpret indexed/keyed/per-command status"]
  F -->|No| H["Mark UNKNOWN_OUTCOME"]
  G --> I["Update durable outcome ledger"]
  H --> I
  I --> J{"All mandatory target operations resolved?"}
  J -->|Yes| K["Advance source checkpoint"]
  J -->|No| L["Retry pending / reconcile / DLQ"]
```

The step **build immutable batch commands + index map** is critical. If `List<WriteModel>` is mutated or re-sorted while a request is being built/sent, error indices stop matching. Build, freeze the list, create the map, and send. Retries construct a **new batch** with a new map still pointing back to the original `OperationRef`s.

### 7.1. Never Ack an Entire Kafka Partition When Any Operation Is Unresolved

When Kafka is the source, offsets are **cumulative per partition**: committing past offset N implies prior records satisfied policy. An event at offset 147 in `UNKNOWN_OUTCOME` can block the checkpoint from advancing unless there is a **durable retry/outbox handoff** ensuring the record will not be lost. You cannot simply see the latest batch succeed and commit the highest offset while earlier offsets remain pending in memory.

With per-message ACK queues, you must still distinguish durably handing work off to a retry queue from all side effects having succeeded. There is no "exactly-once across MongoDB, Redis, Cassandra, Neo4j" merely because the source broker has a transactional producer.

## 8. What Proof Does Each Store Return?

| System and API | Per-command ordering? | Readable per-item proof | What **not** to infer |
| --- | --- | --- | --- |
| **MongoDB `bulkWrite`** | Errors/upserts typically include **operation index in batch** | `writeErrors[index]`, `upserts[index]`, total counters, write concern errors | Total counters do not identify which individual updates matched/modified |
| **Redis pipeline** | Each queued command has a corresponding reply/future in command order **on the same connection** | Per-command reply/exception/future | Pipeline does not make the group atomic; timeout does not prove rollback |
| **Cassandra `BatchStatement`** | No per-CQL-statement status list | Batch/transaction-semantics outcome | No per-row success bitmap despite the name "batch" |
| **Cassandra async single statements** | Futures can complete out of order | Result/error bound to that statement's own future | Do not zip completion order with source list |
| **Neo4j `UNWIND`** | Returned rows follow query logic; order unguaranteed without `ORDER BY` | Can `RETURN row.opId` or `row.sourceIndex` | `MATCH`/`WHERE` can drop rows; missing row is not automatically a write error |
| **DynamoDB `BatchWriteItem`** | `UnprocessedItems` is a set of unprocessed requests, **no positional index** | Map of table → unprocessed `WriteRequest`s | HTTP 200 does not guarantee all operations completed |
| **DynamoDB `BatchGetItem`** | `Responses` does not guarantee input order | Returned items and `UnprocessedKeys` | Not-found key differs from unprocessed key; do not map positionally |

Choose **a mapping strategy matching each API's response**; you cannot build one universal `zip(inputs,results)` function that works accurately across all systems.

## 9. MongoDB: `bulkWrite`, `writeErrors[index]`, and `upserts[index]`

The MongoDB Java Sync Driver supports `MongoCollection.bulkWrite(List<WriteModel<T>>, BulkWriteOptions)`. The response provides:

- `BulkWriteResult`: aggregate counters such as inserted, matched, modified, deleted, and the list of upserts.
- `MongoBulkWriteException`: details on write errors for specific operations, write concern errors, and the partially confirmed result.
- `BulkWriteError.getIndex()`: **the operation index within the bulk list passed to the driver call**, not the source record ordinal prior to filtering/batching.
- `BulkWriteUpsert.getIndex()`: maps from **update model position** to the upserted document's ID. It is not a 1-to-1 array for every source item.

### 9.1. `ordered=true` and `ordered=false` Change Error Handling

| Setting | Effect | When seeing error at index 2 |
| --- | --- | --- |
| `ordered(true)` | Executes sequentially and stops at the first write error under normal conditions | Operations after the error may **not have been sent/attempted** |
| `ordered(false)` | Driver/server may reorder, run independent operations, and continue on write errors | Other operations may have processed; **never** treat index 2 as a stopping boundary |
| Write concern failure | Requested durability/replication acknowledgment was not met | Outcomes of some or all bulk items may be **uncertain** |
| Disconnect before response | Client has no complete response | Unknown which operations committed |

For example, in an **ordered** bulk with `error index=2`, if the server followed the ordered contract and the error is not ambiguous, operations after index 2 did not execute in that call. Never apply this rule to **unordered** bulks, network failures, or unmet write concerns.

### 9.2. Build `WriteModel` and the Reference List Together

Example using a create-only document with a stable `_id` from `tenantId + eventId` to enable duplicate reconciliation:

```java
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;

record ActivityEvent(
    SourceRef source,
    String tenantId,
    String eventId,
    String lessonId,
    String payloadHash
) {}

record PreparedMongoBulk(
    List<WriteModel<Document>> models,
    List<OperationRef> refs
) {}

static PreparedMongoBulk prepareMongoBulk(
        List<ActivityEvent> events) {

    List<WriteModel<Document>> models = new ArrayList<>();
    List<OperationRef> refs = new ArrayList<>();

    for (ActivityEvent e : events) {
        // Example building an ID from normalized components.
        // Production should use a delimiter-safe codec/ID.
        String documentKey = e.tenantId() + ":" + e.eventId();

        Document doc = new Document("_id", documentKey)
            .append("tenantId", e.tenantId())
            .append("eventId", e.eventId())
            .append("lessonId", e.lessonId())
            .append("payloadHash", e.payloadHash());

        models.add(new InsertOneModel<>(doc));
        refs.add(new OperationRef(
            e.source(),
            e.eventId() + "/mongo-activity/v1",
            "mongodb",
            "LearningActivity",
            "INSERT_ONE",
            documentKey,
            e.payloadHash()
        ));
    }

    return new PreparedMongoBulk(
        List.copyOf(models),
        List.copyOf(refs)
    );
}
```

For an entry at `models.get(i)`, its source operation is `refs.get(i)`. Do not assume `eventId` is globally encoded into `_id` in a single universal format; the example only requires IDs to be **stable and collision-free** in the actual schema.

**Critical constraint:** If `events` contains two records with the same `tenantId,eventId` yet different payloads, do not submit two `InsertOneModel`s and treat duplicate key as "identical data already exists." Reconcile `payloadHash` and version. A unique key only verifies identical ID; it does not prove identical intent.

### 9.3. Java Mapping Indexed Write Errors Back to `OperationRef`

```java
import com.mongodb.MongoBulkWriteException;
import com.mongodb.MongoException;
import com.mongodb.bulk.BulkWriteError;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

static List<OperationOutcome> runMongoUnordered(
        MongoCollection<Document> collection,
        PreparedMongoBulk prepared,
        String attemptId) {

    List<WriteModel<Document>> models = prepared.models();
    List<OperationRef> refs = prepared.refs();

    if (models.size() != refs.size()) {
        throw new IllegalArgumentException("Mismatched mapping");
    }

    try {
        // Returns cleanly only when server/driver confirms
        // per the configured write concern.
        collection.bulkWrite(
            models,
            new BulkWriteOptions().ordered(false)
        );

        List<OperationOutcome> result = new ArrayList<>();
        for (OperationRef ref : refs) {
            result.add(new OperationOutcome(
                ref, attemptId, OutcomeKind.ACKNOWLEDGED,
                null, "bulkWrite returned acknowledged response", false
            ));
        }
        return List.copyOf(result);

    } catch (MongoBulkWriteException failure) {
        Map<Integer, BulkWriteError> errors = new HashMap<>();
        for (BulkWriteError error : failure.getWriteErrors()) {
            errors.put(error.getIndex(), error);
        }

        boolean concernUnknown =
            failure.getWriteConcernError() != null;
        List<OperationOutcome> result = new ArrayList<>();

        for (int i = 0; i < refs.size(); i++) {
            OperationRef ref = refs.get(i);
            BulkWriteError error = errors.get(i);

            if (error != null) {
                // Duplicate key 11000 requires payload/operation ID reconciliation.
                result.add(new OperationOutcome(
                    ref, attemptId,
                    OutcomeKind.WRITE_REJECTED_KNOWN,
                    "MONGO_WRITE_" + error.getCode(),
                    "write error at bulk operation index " + i,
                    true
                ));
            } else if (concernUnknown) {
                result.add(new OperationOutcome(
                    ref, attemptId,
                    OutcomeKind.UNKNOWN_OUTCOME,
                    "WRITE_CONCERN",
                    "write concern not satisfied",
                    true
                ));
            } else {
                // Unordered bulk: no individual error at this index.
                // Do not infer per-operation modifiedCount.
                result.add(new OperationOutcome(
                    ref, attemptId,
                    OutcomeKind.ACKNOWLEDGED,
                    null, "not listed as an indexed write error", false
                ));
            }
        }
        return List.copyOf(result);

    } catch (MongoException failure) {
        // Classify exceptions at a higher layer:
        // timeout/network may be UNKNOWN_OUTCOME;
        // validation/auth are typically permanent errors.
        List<OperationOutcome> unknown = new ArrayList<>();
        for (OperationRef ref : refs) {
            unknown.add(new OperationOutcome(
                ref, attemptId, OutcomeKind.UNKNOWN_OUTCOME,
                "MONGO_COMMAND_UNCONFIRMED",
                "no usable per-operation bulk response",
                true
            ));
        }
        return List.copyOf(unknown);
    }
}
```

**Intentional scope of the example:** It illustrates **preserving mapping when responses contain indexed errors**, not a full MongoDB error-classification library. Some errors are business/permission errors rather than timeouts; production must classify by error code/driver exception, retryability labels, and logs. `WRITE_REJECTED_KNOWN` only means the command was explicitly rejected: duplicate key 11000 could be an identical-intent retry or a data conflict and must be reconciled before marking terminal.

Additionally, configure an **acknowledged write concern** when relying on `ACKNOWLEDGED`. With `w:0` (unacknowledged writes), never claim per-operation success; exception or response counter visibility may differ. Any `ACKNOWLEDGED` here is only confirmation per the call's write concern, **not** proof that other read models or downstream stores are updated.

### 9.4. `upserts[index]` and Aggregate Counters Are Not a Per-Item Status Table

An unordered bulk has three `UpdateOneModel`s:

```text
index 0 -> source e100 -> matched 1, modified 0
index 1 -> source e101 -> matched 0, inserted via upsert
index 2 -> source e102 -> matched 1, modified 1

BulkWriteResult:
  matchedCount = 2
  modifiedCount = 1
  upserts = [{index: 1, id: "..."}]
```

`upserts[0].index=1` shows that **the operation at position 1** created a document. However, from `matchedCount=2, modifiedCount=1` alone, you cannot tell for sure **whether index 0 or index 2** modified data without extra evidence. If an API requires per-source `CREATED`/`UPDATED`/`UNCHANGED` outcomes, use individual writes returning per-command results, readback/query by operation ID, or an appropriate audit/version design; never extrapolate from aggregate counters.

### 9.5. Conditional Updates and Duplicate Keys During Upsert

With `upsert=true`, two competing writers can collide on a unique key, especially if the filter does not match the unique index or includes version/soft-delete fields. MongoDB duplicate error code `11000` **does not automatically mean a retry of the same request succeeded**; another process may have created a document with the same business key yet a different payload. Read back by the unique key and compare `operationId/payloadHash/version` before flipping status to `ALREADY_APPLIED`.

## 10. DynamoDB: `UnprocessedItems` Must Be Mapped by Key, Not Index

DynamoDB's `BatchWriteItem` accepts up to 25 valid `PutRequest`/`DeleteRequest` operations in a single call (along with other payload/structure limits). It **does not** return a list of `success=true/false` flags for the 25 items. A successful response can still include `UnprocessedItems`—**unprocessed** requests that the application must retry selectively.

```text
Source operations:
  e100 -> Put PK=T#t1#USER#u1, SK=LESSON#l1
  e101 -> Put PK=T#t1#USER#u2, SK=LESSON#l2
  e102 -> Put PK=T#t1#USER#u3, SK=LESSON#l3

BatchWriteItem response:
  UnprocessedItems = {
    "Progress": [Put(PK=T#t1#USER#u3, SK=LESSON#l3)]
  }

=> Only operation e102 needs retrying in this partial response.
=> Do not resend e100/e101 just because the original batch had 3 items.
```

**Do not rely on position inside `UnprocessedItems`.** This map can group across multiple tables and request order may differ from input order. The correlation key must include **table name + full partition/sort key matching the schema**. If a batch contains two commands targeting the same item, DynamoDB can reject the request; validate against duplicate target keys before sending.

### 10.1. Java AWS SDK 2.x: Identifying a `WriteRequest`

```java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

import java.util.Map;

record DynamoItemKey(String table, String pk, String sk) {}

static DynamoItemKey itemKey(
        String table,
        WriteRequest write) {

    Map<String, AttributeValue> values =
        write.putRequest() != null
            ? write.putRequest().item()
            : write.deleteRequest().key();

    AttributeValue pk = values.get("PK");
    AttributeValue sk = values.get("SK");

    if (pk == null || sk == null ||
        pk.s() == null || sk.s() == null) {
        throw new IllegalArgumentException(
            "Missing string PK/SK in example schema");
    }
    return new DynamoItemKey(table, pk.s(), sk.s());
}
```

This helper is **specific to the exercise table with String `PK/SK`**, not a general encoder for all DynamoDB tables. Other tables may use partition-only keys or numeric/binary keys, in which case `AttributeValue` must be canonicalized by exact type. **Never use only `SK` or `eventId`** unless guaranteed unique across the entire table.

### 10.2. Mapping Succeeded and Unprocessed Items by Item Key

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

static List<OperationOutcome> mapBatchWriteResponse(
        String table,
        List<SubmittedOperation<WriteRequest>> submitted,
        BatchWriteItemResponse response,
        String attemptId) {

    List<WriteRequest> remaining = response
        .unprocessedItems()
        .getOrDefault(table, List.of());

    Set<DynamoItemKey> remainingKeys = new HashSet<>();
    for (WriteRequest write : remaining) {
        remainingKeys.add(itemKey(table, write));
    }

    List<OperationOutcome> outcomes = new ArrayList<>();
    Set<DynamoItemKey> allKeys = new HashSet<>();

    for (SubmittedOperation<WriteRequest> op : submitted) {
        DynamoItemKey key = itemKey(table, op.command());

        // DynamoDB BatchWrite forbids multiple requests for the same
        // item in one batch; validate instead of guessing correlation.
        if (!allKeys.add(key)) {
            throw new IllegalArgumentException(
                "Duplicate target item in batch: " + key);
        }

        boolean pending = remainingKeys.contains(key);
        outcomes.add(new OperationOutcome(
            op.reference(), attemptId,
            pending ? OutcomeKind.UNPROCESSED_RETRYABLE
                    : OutcomeKind.ACKNOWLEDGED,
            pending ? "DDB_UNPROCESSED" : null,
            pending ? "returned in UnprocessedItems"
                    : "processed according to BatchWrite response",
            false
        ));
    }
    return List.copyOf(outcomes);
}
```

**Mandatory preconditions:** this response must come from **the exact request** containing this `submitted` list, the table has the matching `PK/SK` schema, no duplicate target keys exist, and the caller verified that keys returned in `UnprocessedItems` belong to the input. The sample code does **not** yet verify `remainingKeys` is a subset of `submitted`, handle multiple tables, or handle SDK exceptions. Production should assert `remainingKeys` is a subset of submitted keys; if an unexpected key or anomalous response appears, never mark remaining operations as succeeded.

### 10.3. Full Request Failures Have No Reliable `UnprocessedItems`

If `BatchWriteItem` throws a timeout/reset before receiving a response, the application **has no `UnprocessedItems` map** showing which operations processed. With unconditional `PutRequest`, replay can overwrite a newer item. Use idempotency by key/version/operation ID, conditional `PutItem`/`UpdateItem` when invariants require it, or reconciliation; **never** turn unknown into "retrying everything is surely harmless."

### 10.4. `BatchGetItem` Has Two Kinds of Absence

`BatchGetItem` returns:

- `Responses`: items found, **with no guarantee of matching input order**.
- `UnprocessedKeys`: keys not yet processed.
- Keys absent from both `Responses` and `UnprocessedKeys`: likely **not found** during the read performed.

Example input of 5 keys: `[A,B,C,D,E]`. Response returns items `B,D` and `UnprocessedKeys=[C]`. Assuming valid input, distinct keys, and projections retaining keys, **A/E** were processed and returned no item in that response; do not classify `C` as not-found.

When using `ProjectionExpression`, request both **PK/SK** to map every returned item back to its input. Never grab `Responses` as a list and `zip` it with the source list.

## 11. Redis Pipeline: Bind `RedisFuture` to the Exact Source, Never `zip` by Completion Time

Redis pipelining sends multiple commands on one connection without waiting for each round trip. Under RESP and a standard single connection, replies match the order commands were sent **on that connection**; libraries such as Lettuce expose a **future per command**. However:

- Pipelining **does not** make the group an atomic transaction.
- One command can return an error while preceding/following commands execute.
- With async callbacks, **callback completion order** may not match source record order or queue append order.
- A future timeout only shows Java did not receive the result in time; it **does not** confirm Redis did not execute the command.
- Redis Cluster uses per-node routing and distinct pipeline semantics; never infer a global ordering across multiple connections.

### 11.1. Lettuce Example: Record Paired with Its Future

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

record RedisWrite(String key, String value) {}
record IssuedRedis(
    OperationRef reference,
    RedisFuture<String> future
) {}

static List<OperationOutcome> pipelineRedis(
        RedisClient client,
        List<SubmittedOperation<RedisWrite>> submitted,
        String attemptId) throws InterruptedException {

    List<OperationOutcome> outcomes = new ArrayList<>();

    // Demo uses a dedicated connection: never disable autoFlush on
    // a connection shared with other requests.
    try (StatefulRedisConnection<String, String> connection =
             client.connect()) {

        RedisAsyncCommands<String, String> commands =
            connection.async();
        List<IssuedRedis> issued = new ArrayList<>();

        connection.setAutoFlushCommands(false);
        try {
            for (SubmittedOperation<RedisWrite> item : submitted) {
                RedisWrite write = item.command();
                RedisFuture<String> future =
                    commands.set(write.key(), write.value());

                issued.add(new IssuedRedis(
                    item.reference(), future));
            }
            connection.flushCommands();
        } finally {
            connection.setAutoFlushCommands(true);
        }

        long deadline = System.nanoTime()
            + TimeUnit.MILLISECONDS.toNanos(800);

        for (IssuedRedis item : issued) {
            try {
                long remaining = deadline - System.nanoTime();

                if (remaining <= 0) {
                    throw new java.util.concurrent.TimeoutException(
                        "Redis pipeline deadline exhausted");
                }

                String reply = item.future().get(
                    remaining, TimeUnit.NANOSECONDS);

                outcomes.add(new OperationOutcome(
                    item.reference(),
                    attemptId,
                    "OK".equals(reply)
                        ? OutcomeKind.ACKNOWLEDGED
                        : OutcomeKind.UNKNOWN_OUTCOME,
                    null,
                    "Redis command reply recorded",
                    !"OK".equals(reply)
                ));
            } catch (java.util.concurrent.TimeoutException |
                     java.util.concurrent.ExecutionException error) {
                outcomes.add(new OperationOutcome(
                    item.reference(),
                    attemptId,
                    OutcomeKind.UNKNOWN_OUTCOME,
                    "REDIS_COMMAND_UNCONFIRMED",
                    "future did not yield trusted success reply",
                    true
                ));
            }
        }
    }

    return List.copyOf(outcomes);
}
```

**Example uses plain `SET`, not `SET NX`:** a successful `SET` normally returns `OK`. Unexpected replies are tentatively classified as `UNKNOWN_OUTCOME` to force classification/reconciliation; in production, interpret replies per the exact command type. When `SET NX` is used, a `null` reply means the key already existed—a **condition not met**, not a network failure, requiring a dedicated enum/status.

**Notes for proper operation:**

- `client` is a `RedisClient` created and reused for the application lifecycle. Opening/closing a connection per batch in the example only clarifies ownership; production uses pooled/long-lived connections with proper concurrency protection.
- Calling `setAutoFlushCommands(false)` on a shared connection can stall commands from other requests; own the connection or use a dedicated pipeline design.
- If an exception occurs **during dispatch/flush** before the future-reading loop, the sample snippet may throw. The outer layer must preserve submitted references and record `UNKNOWN_OUTCOME` for undetermined commands rather than dropping them.
- If the thread is interrupted, Java must preserve the interrupt flag and move unverified results to pending/unknown. Never swallow `InterruptedException` and ack everything.
- If a future times out, it can still complete later; the ledger must prevent a late ACK from overwriting a newer retry's state outside policy.
- For Redis Cluster, connections/routing/replies must follow the appropriate cluster client abstraction; this code uses a **standalone `RedisClient`** to teach future–source correlation.

### 11.2. Redis Transactions Have Different Semantics

`MULTI/EXEC` can group commands into a transaction on a single Redis connection, yet the `EXEC` response still returns a list of replies corresponding to the commands in the transaction, and **a runtime error in one command does not automatically roll back all other commands like an SQL database**. A Redis transaction is not a distributed transaction across Redis–MongoDB–Cassandra. Never treat an `EXEC` response as proof that cache updated every target if a command errored or replies went unchecked.

### 11.3. Versioned Batch Cache Updates

An unconditional `SET key value` can be replayed and overwrite a newer result. If learner progress cache should only update when event version increases, use a Lua script/Redis Function or appropriate conditional operation to check version atomically **per key**, then bind the reply to the operation ID. Never use a pipeline of `GET`s followed by `SET`s as an atomic compare-and-set when concurrent writers exist.

## 12. Cassandra: `BatchStatement` Has No Per-Row Result; Individual Futures Provide Granular Mapping

In Cassandra, `BATCH` is often mistaken for a "bulk API with 100 success flags." In reality:

- `LOGGED BATCH` uses a batch log to support atomicity of the mutation group under Cassandra's guarantees; it **does not** provide general SQL-transaction isolation and does not return per-statement success/failure flags.
- `UNLOGGED BATCH` lacks the batch log protecting cross-partition atomicity; it usually hurts rather than helps throughput when grouping writes across many partitions.
- `COUNTER BATCH` has special semantics for counter mutations; retries require extra care because counter increments may not be idempotent.
- To get **per-source status** for independent commands, send **single-row async statements** and retain each `OperationRef`'s future, with a concurrency cap/driver backpressure.

### 12.1. Java Driver 4.x: Each `CompletionStage` Carries Its Source

Simple example storing an activity event keyed by `(tenant_id,event_id)`. The table is assumed to already exist; schema creation is outside this lesson's scope.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

record CassandraEvent(
    OperationRef reference,
    String tenantId,
    UUID eventId,
    String lessonId,
    String payload
) {}

static List<CompletableFuture<OperationOutcome>>
submitCassandraEvents(
        CqlSession session,
        List<CassandraEvent> events,
        String attemptId) {

    PreparedStatement prepared = session.prepare("""
        INSERT INTO learning_activity (
            tenant_id, event_id, lesson_id, payload
        ) VALUES (?, ?, ?, ?)
        """);

    List<CompletableFuture<OperationOutcome>> stages =
        new ArrayList<>();

    for (CassandraEvent event : events) {
        BoundStatement bound = prepared.bind(
            event.tenantId(),
            event.eventId(),
            event.lessonId(),
            event.payload()
        );

        CompletionStage<AsyncResultSet> stage =
            session.executeAsync(bound);

        // Capture event inside the lambda: never guess from
        // completion order of stages.
        CompletableFuture<OperationOutcome> mapped =
            stage.handle((result, error) -> {
                if (error == null) {
                    return new OperationOutcome(
                        event.reference(), attemptId,
                        OutcomeKind.ACKNOWLEDGED, null,
                        "Cassandra statement acknowledged at CL",
                        false
                    );
                }
                return new OperationOutcome(
                    event.reference(), attemptId,
                    OutcomeKind.UNKNOWN_OUTCOME,
                    "CASSANDRA_WRITE_UNCONFIRMED",
                    "exception requires classification/reconciliation",
                    true
                );
            }).toCompletableFuture();

        stages.add(mapped);
    }
    return List.copyOf(stages);
}
```

**Key point:** `event.reference()` is captured inside **that exact future's** callback so regardless of which response arrives first, it is never matched to the wrong source. The code does not materialize results by completion order and zip them. Still, this is only a **mapping illustration**, not a complete implementation:

- Bound the number of concurrent `executeAsync` calls; firing 1 million requests at once will overwhelm the pool, coordinator, and heap.
- `error != null` does not automatically mean unknown: validation/authorization errors are permanent, while timeouts/unavailable errors have distinct semantics. Classify specific Cassandra Driver exceptions before picking retry/ledger states.
- `ACKNOWLEDGED` confirms per the operation's consistency level (CL); it does not prove all replicas are synchronized or that operations on other stores committed.
- Cassandra `INSERT` is essentially an upsert; resending an old payload can affect timestamp/last-write-wins resolution on the same cell. Define an event ID/version/timestamp policy and avoid blind replays that regress business state.
- With `IF NOT EXISTS` (LWT), check `result.wasApplied()` per the API; an executed statement returning false condition is **condition not met**, not a "network failure."
- Futures can complete after an HTTP request times out. Never use `CompletableFuture.cancel` to infer Cassandra rolled back the statement.

### 12.2. When Actually Using Cassandra `BATCH`

```cql
BEGIN LOGGED BATCH
  INSERT INTO learning_activity (
    tenant_id, event_id, lesson_id, payload
  ) VALUES ('t1', 11111111-1111-1111-1111-111111111111,
            'l03', 'COMPLETED');

  INSERT INTO activity_audit (
    tenant_id, event_id, status
  ) VALUES ('t1', 11111111-1111-1111-1111-111111111111,
            'RECORDED');
APPLY BATCH;
```

This illustrates **two logically related mutations** considering an atomic batch, not a recommendation to pack thousands of partitions into one `BATCH` for speed. If the coordinator fails to respond due to timeout, the group's outcome may be undetermined; you cannot extract a per-row failure bitmap from a `BATCH` response.

**Atomicity and isolation differ.** A logged batch supports atomic application of mutations under Cassandra's model yet does not provide multi-partition SQL transaction isolation in all cases; readers may observe intermediate states depending on consistency/timing and data layout. When per-record feedback/IDs are needed, prefer single-row operations with proper mapping/reconciliation or redesign the aggregate.

## 13. Neo4j: `UNWIND` Must Echo `operationId` and Actively Preserve Cardinality

`UNWIND $rows AS row` is a common way to pass a list of records into a Cypher query. However, subsequent clauses can **drop rows** or **multiply rows**:

- `MATCH` finding no node **drops the row** from the pipeline.
- `OPTIONAL MATCH` keeps the row yet can multiply it if multiple relationships match.
- `MERGE` enforces the pattern per Cypher transaction semantics, but avoiding duplicate nodes under concurrency requires a matching unique constraint/key.
- Without `ORDER BY`, **never rely on returned row order** to align with the source list.
- Transaction commit can fail after Cypher already `RETURN`ed records; mark committed only after the **entire write transaction succeeds**.

### 13.1. Read Query Returning Exactly One Result Per Input

```cypher
UNWIND $rows AS input
OPTIONAL MATCH (s:Skill {
  tenantId: $tenantId,
  skillId: input.skillId
})
RETURN
  input.operationId AS operationId,
  input.sourceOffset AS sourceOffset,
  CASE WHEN s IS NULL
       THEN 'NOT_FOUND'
       ELSE 'FOUND'
  END AS outcome
ORDER BY input.sourceOffset;
```

If `(tenantId,skillId)` is guaranteed unique and `$rows` contains distinct `operationId`s, the query preserves **one row per input**, even when a node does not exist. Rather than matching `records.get(i)` positionally with `rows.get(i)`, build a map `operationId → OperationRef`.

If the schema does not guarantee uniqueness, `OPTIONAL MATCH` can still return **multiple** rows for a single input. Thus key constraints and cardinality validation are prerequisites of the mapping contract.

### 13.2. Write Example Echoing `operationId`

```cypher
UNWIND $rows AS input
MERGE (e:LearningEvent {
  tenantId: $tenantId,
  eventId: input.eventId
})
ON CREATE SET
  e.lessonId = input.lessonId,
  e.operationId = input.operationId,
  e.eventVersion = input.eventVersion
RETURN
  input.operationId AS operationId,
  e.eventId AS eventId,
  e.operationId AS storedOperationId,
  e.eventVersion AS storedVersion;
```

Thanks to `RETURN input.operationId`, the client knows which row belongs to which source regardless of result order. If an event with a different payload already exists under the same key, `MERGE` alone does not prove it is the same operation; compare `storedOperationId/storedVersion` and payload hash per contract.

**Never mark a row committed as soon as the query starts returning rows.** If the transaction ultimately rolls back, none of those rows were saved. With Neo4j Driver 5.x `Session.executeWrite`, the managed transaction callback can retry; never publish external events, send emails, or ACK Kafka inside the callback.

### 13.3. Java Driver 5.x Preserving Identity When Reading Results

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

record GraphCommand(
    OperationRef operation,
    String skillId
) {}

record GraphStatus(String operationId, String status) {}

static List<GraphStatus> verifySkills(
        Driver driver,
        String tenantId,
        List<GraphCommand> commands) {

    List<Map<String, Object>> rows =
        commands.stream().map(item -> Map.<String, Object>of(
            "operationId", item.operation().operationId(),
            "sourceOffset", item.operation()
                .source().sourceOffset(),
            "skillId", item.skillId()
        )).toList();

    try (Session session =
             driver.session(SessionConfig.forDatabase("neo4j"))) {
        return session.executeRead(tx -> tx.run("""
            UNWIND $rows AS input
            OPTIONAL MATCH (s:Skill {
              tenantId: $tenantId, skillId: input.skillId
            })
            RETURN input.operationId AS operationId,
                   CASE WHEN s IS NULL
                     THEN 'NOT_FOUND'
                     ELSE 'FOUND'
                   END AS status
            """, Values.parameters(
            "rows", rows,
            "tenantId", tenantId
        )).list(record -> new GraphStatus(
            record.get("operationId").asString(),
            record.get("status").asString()
        )));
    }
}
```

Use `operationId` to join results back to the source mapping built in Java. If `rows` has 100 distinct operation IDs yet the query returns 98 rows, **never** assign the two missing items as "the 99th and 100th errors": inspect cardinality/constraints/query semantics. With `executeRead`, results may be retried/observed at a different state if the graph changes; it is not proof of a separate write transaction committing.

### 13.4. Never Send Unbounded `UNWIND`

A Cypher request with 500,000 maps can create a huge transaction, causing high heap/lock/timeout pressure. Split batches by record count **and bytes**, tracking each batch ID, timeout, and transaction boundary. If a 100-row transaction rolls back, all 100 follow **the whole transaction's** outcome; never assume the first 90 rows committed just because Java already read 90 rows from the result.

## 14. Batch-Level Results Cannot Be Interpolated into Per-Record Outcomes

Some drivers return only totals:

```text
batchSize      = 100
insertedCount  = 40
matchedCount   = 50
modifiedCount  = 30
upsertedCount  = 10
errors         = []
```

Even if the sum of counters looks neat, you still **must not** infer:

```text
source 0..39   = INSERTED
source 40..89  = MATCHED
source 90..99  = UPSERTED
```

Counters do not represent an ordered list of outcomes. An `UpdateOne` can match without modifying; an `upsert` has its own index; mixed write operations do not contribute 1-to-1 to counters per source in a neat sequence. To obtain per-record outcomes, verify that the API provides explicit **indexes/keys/results**, or perform readback/use another write strategy.

### 14.1. Observable Boundary Table

| Return shape | What can be asserted | What cannot be asserted |
| --- | --- | --- |
| Total counts + success | A number of operations were acknowledged per API definition | Which record was created vs. modified without indexes |
| List of indexed errors | Operations at those exact indices errored | All other operations are durable if write concern/network uncertainty exists |
| `UnprocessedItems` | Listed commands are unprocessed | Commands whose entire response was lost are unprocessed |
| Per-command futures | Reply of command corresponding to that future | Timed-out future means server never executed it |
| `UNWIND RETURN opId` | Returned rows have those exact `opId`s | Missing row means transaction failed or data committed |
| Succeeded CQL `BatchStatement` | Batch was acknowledged per CL/semantics | Per-statement inserted/updated/unchanged per source |

**API design must not lie about its level of proof.** If the response only proves "batch processed," you may return `ACKNOWLEDGED` at the submission level, but do not label individual items `CREATED`/`MODIFIED` without evidence.

## 15. From Response to Status: Mapping Must Be Checked Bidirectionally

Mapping each error back to a source is not enough. Verify:

1. **Every submitted operation has exactly one `OperationRef`.**
2. **Every indexed result/error** has an index within `[0, requestSize)`.
3. For key-based APIs, **every returned key** belongs to the submitted request set.
4. If a response contains an anomalous duplicate index/key, flag a contract violation rather than treating it as two valid outcomes.
5. **Every source selected for submission** appears in the ledger, even when the response is partial or timed out.
6. **Every skipped source** has an explicit reason and ack/retry policy.
7. Never let a result from a **different attempt** overwrite the current batch.
8. For one-to-many transforms, each child operation tracks its own status before aggregating source state.

### 15.1. Freeze the Batch and Assign Local Indices Once

```java
import java.util.ArrayList;
import java.util.List;

record PendingCommand<T>(
    OperationRef operation,
    T command
) {}

static <T> List<SubmittedOperation<T>> freezeBatch(
        int batchNumber,
        List<PendingCommand<T>> pending) {

    List<SubmittedOperation<T>> submitted = new ArrayList<>();

    for (int localIndex = 0;
         localIndex < pending.size(); localIndex++) {

        PendingCommand<T> item = pending.get(localIndex);
        submitted.add(new SubmittedOperation<>(
            item.operation(),
            batchNumber,
            localIndex,
            item.command()
        ));
    }

    return List.copyOf(submitted);
}
```

`freezeBatch` prevents mapping from shifting simply because one command finishes earlier. If a batch is sorted by partition key/hotspot or re-split, call `freezeBatch` **after the final sort step**, right before sending, and store the attempt ID to match the right response.

### 15.2. Validating Indices from Driver Responses

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

static <T> Map<Integer, OperationRef> indexMap(
        List<SubmittedOperation<T>> submitted) {

    Map<Integer, OperationRef> byIndex = new HashMap<>();

    for (SubmittedOperation<T> item : submitted) {
        OperationRef previous = byIndex.put(
            item.requestIndex(), item.reference());

        if (previous != null) {
            throw new IllegalArgumentException(
                "Duplicate request index");
        }
    }

    for (int i = 0; i < submitted.size(); i++) {
        if (!byIndex.containsKey(i)) {
            throw new IllegalArgumentException(
                "Missing request index " + i);
        }
    }
    return Map.copyOf(byIndex);
}
```

If MongoDB returns error index 7 when the batch only had 5 operations, that is a **response–request mismatch** or adapter bug; never treat index 7 as source offset 7 or map it into another batch. Record an investigation state and retain all operation references.

### 15.3. Matching Responses by Key Differs from Matching by Content

DynamoDB `UnprocessedItems` returns `WriteRequest` objects; beginners sometimes compare `toString()` or non-canonical JSON to find the source. However, map key ordering in JSON, serializers, default values, or attribute representations can diverge.

Better: define a **canonical key per schema**: `(tableName, PK, SK)` with `S/N/B` types, and store the mapping. If a batch contains two writes to the same key (which DynamoDB can reject), no key-only lookup can disambiguate them; **block duplicate target keys during the build phase** or separate them sequentially per semantics before sending.

## 16. One-to-Many and Many-to-One: Not Always a Bijection

One source record `evt-901` emits four operations:

```text
source evt-901
  -> MongoDB progress upsert (mandatory)
  -> Cassandra event history append (mandatory)
  -> Redis cache invalidate (best-effort)
  -> Neo4j skill relation update (eventually consistent)
```

If MongoDB/Cassandra succeed while Redis times out, is the source "done"? The answer depends on the **commitment policy**:

- **All mandatory sync**: only ACK the source once all mandatory operations are confirmed/reconciled.
- **Durable handoff**: ACK the source once the record and pending target operations are **durably** saved to an outbox/retry log; downstream can finish asynchronously.
- **Best effort**: allow cache updates to fail when the authoritative source is durable; require TTL/invalidation/rebuild to prevent unbounded staleness.
- **Saga/compensation**: if partial side effects are unacceptable, define compensations rather than faking rollback across MongoDB–Cassandra–Neo4j–Redis.

```mermaid
flowchart TD
  E["Source evt-901"] --> M["Mongo mandatory"]
  E --> C["Cassandra mandatory"]
  E --> R["Redis best effort"]
  E --> N["Neo4j projected async"]
  M --> G{"Mandatory operations resolved?"}
  C --> G
  G -->|Yes| ACK["Ack source / durable checkpoint"]
  G -->|No| HOLD["Keep pending, reconcile/retry"]
  R -. "Repair via TTL/cache invalidation" .-> HOLD
  N -. "Outbox checkpoint" .-> ACK
```

One input can produce **multiple operation results**; never return a single boolean "source success" if consumers need per-target status.

### 16.1. Many-to-One: Aggregating Multiple Events into One Update

You might fold 100 completion events into one aggregate `completedCount +100`. That single target operation corresponds to **100 sources**, and a failure will not isolate which event was "counted" without an operation ID/version/recorded set of event IDs.

For exact business counting:

1. Deduplicate each event ID before aggregating.
2. Record the set of input event IDs or offset/version range aggregated.
3. Write the aggregate along with the checkpoint in a suitable transaction/condition.
4. On lost ACK, verify the checkpoint/operation ID before adding again.
5. Never blindly resend `+100` on retry without knowing whether the first batch applied.

An **idempotent snapshot** pattern is often easier to reconcile than an additive update: `SET completedCount = countAtVersion42` with a version gate avoids double-counting when computable from a canonical source. Yet it requires defining the version/counter source and must not be applied unconditionally when events arrive out of order.

### 16.2. Deduplication Maps Multiple Sources to One Canonical Operation

`e101` and `e102` may share `eventId=e100`. If the adapter proves they represent the same intent and deduplicates `e102`, the ledger must record:

```text
e101 -> canonicalOperation=event-100/progress
e102 -> SKIPPED_DUPLICATE of event-100/progress
```

If the canonical operation is still `UNKNOWN_OUTCOME`, source `e102` cannot yet be considered business-applied simply because it was deduplicated from the batch; it depends on the canonical operation resolving or durably entering the retry workflow.

## 17. Idempotency: Why Retry by Operation ID Instead of "Same Position"

When a response is lost, what matters is not the old batch index, but which **write intent** was or was not applied. A proper operation ID:

```text
operationId =
  hash(
    sourceSystem,
    sourcePartition,
    sourceRecordIdentity,
    targetStore,
    targetOperationKind,
    targetKey,
    businessVersion
  )
```

This is a **deterministic** identity idea, not a mandatory formula. Ensure collision-free canonical encoding, an accurate version scheme, and a separate payload hash to detect **same ID with different content**.

### 17.1. Retry Behavior by Command Type

| Command | Resending exact payload | Watch out for |
| --- | --- | --- |
| `INSERT` with unique ID | May hit duplicate key | Reconcile payload/operation ID; never treat every duplicate as success |
| `UPSERT SET state=COMPLETED` | May be idempotent on state value | Concurrent update/newer version may be overwritten backward |
| `INCR count`/`$inc` | **Not idempotent** | Executing twice adds twice |
| Redis `SET key value` | Appears idempotent with same value | May overwrite newer cache; TTL/timestamp changes |
| Redis `SET NX` | Second attempt may return nil | Must read/compare intent; do not treat nil as failure |
| Cassandra `INSERT` | May overwrite same key/cell | Timestamp/TTL/last-write-wins and version policy |
| Neo4j `MERGE` edge | May match existing edge | Unique constraints, pattern, and other side effects still need reconciliation |
| DynamoDB `BatchWrite Put` | May replace entire item by key | No per-item conditional write; overwrite risk |
| DynamoDB conditional `UpdateItem` | Can block stale versions | `ConditionalCheckFailed` must distinguish duplicate from conflict |

Idempotency is a property of the **entire business operation**, not just how the statement looks on the surface. If a retry executes `SET updatedAt=now()`, the new timestamp makes responses/side effects differ from the first attempt even when the main key and value look similar.

### 17.2. Never Generate a New ID on Each Retry

Wrong:

```java
// Wrong when retrying after a timeout:
String operationId = java.util.UUID.randomUUID().toString();
sendWrite(operationId);
```

In a proper retry, `operationId` was derived from the source event or durably saved before the first attempt:

```java
record OperationEnvelope(
    String operationId,
    String payloadHash,
    OperationRef sourceAndTarget
) {}

// All subsequent attempts for the same intent reuse this envelope.
```

`sendWrite(...)` in the snippet is a hypothetical adapter API, not a built-in MongoDB/Redis/Cassandra method. Reusing `operationId` only helps when the **backend or reconciliation layer actually enforces** the ID/version for deduplication; simply logging the string does not make a write idempotent.

### 17.3. Reconciling `UNKNOWN_OUTCOME`

Suppose Mongo insert `_id=t1:evt-901` was sent and the ACK was lost:

1. Stop creating attempts with a new ID.
2. Read the document by unique key with the required consistency.
3. If the document exists, compare `operationId/payloadHash/version` against the original intent.
4. If everything matches, record `ALREADY_APPLIED` per policy.
5. If it exists with a different payload, record `CONFLICT`/investigate—**never** blindly overwrite.
6. If absent, account for replication lag/consistency/uncertain-outcome windows; retry the same idempotent command only within budget.
7. If still inconclusive, retain durably as pending rather than dropping the source.

For counter increments, reading back "value is currently 100" **does not** prove a specific event was added once. You need a ledger/idempotency key bound to the transaction/counter update, or a versioned snapshot aggregate.

## 18. Partial Retry with Exponential Backoff and Deadline

Apply a distinct retry policy per **outcome category**:

| Category | Retry? | How |
| --- | --- | --- |
| `UNPROCESSED_RETRYABLE` | Yes, if within budget | Resend **only the remaining subset** |
| `UNKNOWN_OUTCOME` | Only with idempotency/reconciliation | Check state or replay safely |
| `CONDITION_REJECTED` | Do not immediately resend raw input | Verify duplicate/optimistic conflict |
| `REJECTED_PERMANENT` | No | Fix payload/schema/permissions |
| `SKIPPED_VALIDATION` | Do not send to DB | Return input error or quarantine |
| `ACKNOWLEDGED` | No | Update ledger/checkpoint per policy |
| `NO_MATCH` | Per business logic | 404, conflict, or valid no-op |

### 18.1. Full Jitter Prevents Retry Storms

You can cap wait time as:

\[
d_a = \min(d_{\max}, d_{\text{base}}\cdot 2^{a-1})
\]

Then choose `sleepMs` uniformly at random in `[0,d_a]`. Exponential backoff + jitter prevents multiple workers from retrying simultaneously when a MongoDB primary, Redis node, Cassandra partition, or DynamoDB table is overloaded.

**Never** build an unbounded retry loop inside an HTTP request. A retry policy must define:

- Max attempts.
- Overall deadline, including SDK internal retries.
- Max in-flight writes/queries.
- Concurrency cap/bulkhead per store.
- Bounded queue + DLQ/quarantine for persistent failures.
- Never retry operations already ACKed in a reliable partial response.
- Recovery mechanism to retain/resume pending work after worker crashes.

### 18.2. "Retry Only the Remaining Subset" Does Not Share One Algorithm Across Stores

- DynamoDB: take the exact `UnprocessedItems`/`UnprocessedKeys`.
- MongoDB: for indexed write errors, classify errors, ordered tail, and write concern; **never** assume all error-free items are safe if the outcome is uncertain.
- Redis: retry commands whose replies show retryable/unknown errors only when **idempotent**, without relying on callback order.
- Cassandra: retry statements per CL/idempotence/driver policy; never blindly replay counter increments.
- Neo4j: managed transactions can retry the entire callback, so external side effects must be excluded from the callback; if the client loses the commit ACK, reconcile by operation ID before replaying.
- Multi-store batches: no single transaction manager commits/rolls back everything automatically.

## 19. Sizing Batches by Count, Size, and Transaction Scope

Batch sizing depends on more than record count. Account for:

- **Maximum requests/items** allowed by each API.
- **Total payload bytes** and single-item size.
- **Partition key distribution** and hotspots.
- **Concurrent writes** and Java memory.
- **Transaction/session duration.**
- **Write concern/consistency level.**
- **Retry/reconciliation latency** and durable state overhead.

For example, DynamoDB `BatchWriteItem` caps at 25 Put/Delete operations per request plus payload size limits; `BatchGetItem` caps at 100 item keys and 16 MB returned data per API rules. In MongoDB, driver/server batch-size/document-size/message-size limits depend on command and version; never apply DynamoDB's limits to MongoDB. Redis pipelining lacks DynamoDB's "25 commands" ceiling, yet huge pipelines inflate memory/latency; Cassandra should not pack unrelated partitions into a logged batch just for speed.

### 19.1. When a Batch Is Re-Split, Rebuild the Mapping

```text
Original attempt:
  batch A [e100,e101,e102,e103,e104]
  errors/unprocessed: [e101,e104]

Retry attempt:
  batch B [e101,e104]
  request index 0 = e101
  request index 1 = e104
```

**Never carry raw error indices `[1,4]` from attempt A into attempt B.** Retain `OperationRef(e101)` and `OperationRef(e104)`, and construct new `SubmittedOperation` entries with indices `0,1`. The ledger can record:

```text
op=e101  attempt=A index=1  UNPROCESSED
op=e101  attempt=B index=0  ACKNOWLEDGED

op=e104  attempt=A index=4  UNPROCESSED
op=e104  attempt=B index=1  UNKNOWN_OUTCOME
```

Do not mark `op=e104` as succeeded merely because it was retried; it still requires reconciliation or an attempt with valid proof.

### 19.2. Batching Can Alter Business Update Ordering

If `e100` (version 7) and `e101` (version 8) update the same progress key, unordered/async execution can make version 7 land after version 8. Use version gates, per-key ordering, or idempotent commands converging to the same state regardless of reordering. **Ordered batches** preserve order only within API-defined scopes—not across worker instances, shards, or datastores.

## 20. Durable Ledger and Source Checkpoint: Avoiding Lost Work on Worker Crash

A minimal durable ledger tracks:

```text
OperationLedger
  operationId        -> stable unique key
  sourceSystem
  sourcePartition
  sourceOffset
  sourceEventId
  targetStore
  targetKey
  payloadHash
  businessVersion
  latestOutcome
  lastAttemptId
  attemptCount
  nextRetryAt
  acknowledgedAt
  lastEvidenceCode
  sourceCheckpointEligibility
```

A separate table/collection can store **attempt history** so information is not lost when a late ACK arrives after a timeout. Ledger state updates must be **conditional on version/sequence** so an old worker cannot overwrite a verified outcome.

### 20.1. Typical State Transitions

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> SENT
    SENT --> ACKNOWLEDGED: accepted response
    SENT --> UNPROCESSED_RETRYABLE: partial response
    SENT --> REJECTED_PERMANENT: known permanent error
    SENT --> UNKNOWN_OUTCOME: timeout/ambiguous ack
    UNPROCESSED_RETRYABLE --> READY: scheduled retry
    UNKNOWN_OUTCOME --> RECONCILING
    RECONCILING --> ACKNOWLEDGED: verified applied
    RECONCILING --> READY: safe replay
    RECONCILING --> CONFLICT: mismatched intent
    ACKNOWLEDGED --> [*]
    REJECTED_PERMANENT --> [*]
    CONFLICT --> [*]
```

This is an **illustrative state model**, excluding `SKIPPED`/DLQ and business policies. Even some "terminal" states still require auditing/compensation. Never transition `UNKNOWN_OUTCOME → ACKNOWLEDGED` just because "we waited 5 seconds without another exception."

### 20.2. Ack Source Under One of Two Deliberate Contracts

**Contract A — Full synchronous processing:** Commit offsets/ACK messages only when mandatory operations reach the acknowledgment policy. On error, retain the source for replay while preventing duplicates.

**Contract B — Durable handoff:** Persist all intents/operation refs to an outbox/ledger within a durable source transaction (when the architecture supports it), then ACK the input event. Independent workers push to MongoDB/Redis/Cassandra/Neo4j. On worker crash, pending operations can still be scanned/retried.

Never use a **volatile in-memory queue** as proof of durable handoff before ACKing Kafka. A process crash will lose all pending operations.

### 20.3. Reconciliation When Stores Have Diverged

Example:

```text
MongoDB progress:  version=8 ACK
Cassandra activity: eventId=e901 ACK
Redis cache:       version=7 UNKNOWN/STALE
Neo4j projection:  version=6 pending

Business source of truth: version=8
```

A reconciler can fetch source version 8, issue version-gated cache updates, and advance the projector to version 8. There is no need to roll back MongoDB just because Redis cache is stale if policy allows eventual consistency; yet never label "the whole system is in sync" before those projection checkpoints advance.

## 21. Mapping Accuracy Matters More Than Single-Call Throughput

A batch API can be faster than individual requests, yet an adapter with broken mapping is far harder to debug than slowness. When designing a multi-storage abstraction layer, never force every result into `List<SuccessFlag>`.

### 21.1. Three Counts That Must Be Kept Separate

Suppose 1,000 source records enter a pipeline:

```text
sourceRecordsRead          = 1000
validationRejected         =   20
deduplicatedSources        =   30
canonicalSourcesToProcess  =  950

operationsEmitted          = 1800
operationsSubmitted        = 1780
operationsNotSubmitted     =   20

databaseAcknowledged       = 1680
knownRejected              =   10
unprocessedRetryable       =   50
unknownOutcome             =   40
                             ----
operation outcomes         = 1780
```

This is only an accounting example. `operationsEmitted` can exceed source count because one source produces multiple targets. The sum of final states for operations **submitted in the same snapshot** must match the submitted count, barring non-mutually-exclusive special states—design enums so every operation has one clearly classified outcome per attempt.

Certain metrics cannot be directly added together:

- Completed source records may be fewer than acknowledged operations.
- MongoDB `modifiedCount` may be smaller than `matchedCount` with no error.
- `BatchGetItem` returned items may be fewer than processed keys due to missing keys.
- `UNWIND RETURN` rows may be fewer/more than source count due to the Cypher plan.
- Completed futures may differ from committed operations if a future timed out after the server executed it.

### 21.2. Accounting Invariant

For every call with `N` submitted operations, after handling the response/exception there must be **N outcome records or N explicitly recorded "no-proof" statuses**. Never let an operation vanish silently due to an exception. With pre-send validation, rejected/skipped sources still have source-level ledger/audit entries.

With a batch of 25 PutRequests, a response returning 4 `UnprocessedItems` and 21 confirmed processed per the API means:

\[
25 = 21 + 4
\]

Yet for a **completely lost** response, there is no proven partition; never arbitrarily set `25 = 0 + 25 unprocessed`. The accurate state is **25 unknown** (or a narrower operation set if independent proof exists).

## 22. Real-World Scenario: Input Changes Between Preparation and Send

A worker may prepare commands while the business source is at version 8, then receive a version 9 event before the batch is sent. The question is not only whether mapping still holds, but whether **the intent is still valid**.

### 22.1. Snapshot Inputs and Freeze Commands

Before sending, freeze:

```text
operationId      = evt-901/progress/v8
sourceRef        = events/p1/00000147
tenantId         = t1
targetKey        = progress/t1/u42/l03
expectedVersion  = 7
incomingVersion  = 8
payloadHash      = hash(canonical payload of v8)
commandKind      = CONDITIONAL_SET
batchId          = A
localIndex       = 3
attemptId        = A-1
```

If event v9 arrives later, do not mutate the v8 command object at the same index before the driver reads it, or the response will no longer match the payload hash/intent stored in the ledger. You may cancel **before sending** per policy or send v8 with a version gate; never silently mutate a command inside an in-flight attempt.

### 22.2. Ordered Writes Do Not Solve System-Wide Ordering

MongoDB `ordered(true)` only preserves order **within a single bulk call** per driver/server semantics; it does not ensure workers A and B commit in source order across separate calls. Cassandra futures may hit different coordinators; Redis Cluster distributes across slots; Neo4j transactions can retry. When two versions of the same target key require order, use:

- Version/compare-and-set in storage.
- Single-writer per aggregate/partition where appropriate.
- Ordered processing per source partition **plus** a version guard against replays.
- Event sourcing/append logs with checkpointed read models.
- Never blindly apply `lastWriteWins` by arrival time when event time/version is authoritative.

### 22.3. Payload Hash and Canonicalization

Payload hashes must derive from a **stable canonical representation**: field ordering, Unicode normalization, `1` vs `1.0`, timezones, null/absent fields, and default values must follow strict rules. If two requests share an operation ID yet differ in payload hash, treat it as a **conflict** or input corruption; never pick the last-arriving payload automatically.

The hash should also include the model/schema version: an event transformed under two logic versions can produce different payloads; the pipeline must know when replays use the old transform versus rebuilding from source under the new schema.

## 23. Observability: Metrics by State, Not Individual Source Keys

| Signal | Purpose |
| --- | --- |
| `sourceRecordsRead` | Total input volume |
| `validationRejectedCount` | Sources failing before command generation |
| `deduplicatedSourceCount` | Sources mapped to canonical operations |
| `commandsEmitted/submitted` | Target workload created and sent |
| `acknowledgedOperations` | Operations confirmed per API |
| `unprocessedOperations` | Count remaining in partial responses |
| `unknownOutcomeOperations` | Scope needing reconciliation |
| `reconciliationSuccess/Conflict` | Recovery and idempotency health |
| `retryAttempts/backoffMillis` | Retry amplification |
| `batchSize/items/bytes` | Dispatch thresholds/overload |
| `batchLatencyP50/P95/P99` | Per-driver-call latency |
| `sourceToTargetLagSeconds` | Lag from source event to target |
| `ledgerPendingAge` | Work stuck pending too long |
| `sourceCheckpointLag` | How far behind source ACKs lag |
| `writeConcernErrorRate` | Uncertain-durability ACKs |
| `driverPoolWait/inFlight` | Connection/concurrency bottlenecks |
| `idempotencyConflictCount` | Same op ID with different payload/version |
| `perOperationResultMissingCount` | Missing/mismatched driver responses |
| `DLQCount` | Operations needing manual intervention |

Never use `eventId`, `userId`, `tenantId`, `sourceOffset`, or raw target keys as **metric labels** due to high cardinality/sensitivity. Operation IDs can be included in access-controlled correlation logs/traces with defined retention and normalized hashes for investigation.

### 23.1. Per-Attempt Logs Must Carry Identifying Fields for Reconciliation

Trimmed structured log example:

```json
{
  "event": "batch_operation_outcome",
  "targetStore": "mongodb",
  "batchId": "batch-A",
  "attemptId": "attempt-A1",
  "requestIndex": 2,
  "operationId": "evt-901/mongo-activity/v1",
  "outcome": "UNKNOWN_OUTCOME",
  "errorCategory": "WRITE_CONCERN",
  "reconcileRequired": true
}
```

In production, operation IDs may contain identifying info; encrypt/hash them in logs per policy. Never log connection URIs with passwords, full document payloads, Redis values, or sensitive learner data just to debug a batch.

### 23.2. Measuring "Batch Succeeded" Is Insufficient

A dashboard showing only `batchSuccessRate=98%` masks a 25-item batch processing 24 items and leaving 1 unprocessed every time. Measure **per-operation completion rate**, pending count/age, version conflicts, unknown outcomes, retried command count, and broker redelivery rate.

## 24. Test Matrix for Source → Operation → Outcome Mapping

| Test | Data/Condition | What must be proven |
| --- | --- | --- |
| Filter out middle record | 8 sources, record 1 invalid | Request index is not confused with source ordinal |
| Deduplicate a source | `e103` duplicates `e102` | `e103` gets skip status/canonical link rather than vanishing |
| Split into two batches | 6 commands, batch size 3 | Error index 1 of batch 1 maps to `e106` |
| Split retry batch | First try fails indices 1,4; retry has 2 ops | New indices 0/1 map to the exact same operation IDs |
| Mongo ordered error | Error at index 2 | Tail marked `NOT_SUBMITTED` per response contract |
| Mongo unordered errors | 2 indexed errors among 10 ops | Maps exact 2 sources; does not mark subsequent ops skipped |
| Mongo write concern error | Insufficient durability ACK | Affected ops marked `UNKNOWN`, not blindly ACKed |
| Mongo upsert index | Upsert at index 3 | Only the event at position 3 gets the upserted ID |
| Mongo matched/modified counts | matched 2, modified 1 | Does not guess per-item modified from aggregate counts |
| Duplicate key on retry | `_id` exists with matching hash | Reconciles as already-applied when intent matches |
| Duplicate key different payload | `_id` collides with different hash | Conflict/DLQ; never treats duplicate as success |
| Redis out-of-order async callbacks | B completes before A | Each future remains bound to its exact `OperationRef` |
| Redis `SETNX` null | Key already exists | Does not treat nil as a network error |
| Redis timeout after `SET` | ACK lost after server apply | `UNKNOWN`, idempotent reconciliation |
| Cassandra async partial errors | One statement fails, two succeed | Futures bind to exact sources; classified by error |
| Cassandra `BATCH` timeout | Client gets no response | Does not fabricate a per-statement bitmap |
| Cassandra counter retry | `UPDATE` counter applied then timed out | Does not blindly double-count |
| Neo4j `MATCH` drops rows | One input has no node | Detects missing result; uses `OPTIONAL MATCH` if row needed |
| Neo4j `OPTIONAL MATCH` duplicate | Two nodes share business key | No per-input cardinality guarantee without constraint |
| Neo4j `UNWIND` reordered return | Query returns different order | Matches by `opId`, not list index |
| Neo4j transaction rollback | Rows observed before commit failure | Not reported committed |
| DynamoDB 25 writes, 4 unprocessed | Successful partial response | Retries only the 4 by `PK/SK`, never the 21 |
| DynamoDB reordered unprocessed | Map items differ from input order | Key-based correlation is exact |
| DynamoDB batch duplicate key | Two Puts with same `PK/SK` | Validation rejects before submission |
| DynamoDB BatchGet missing key | Item absent from response and pending | Distinguishes `NOT_FOUND` from `UNPROCESSED` |
| DynamoDB lost response | Timeout before `UnprocessedItems` | `UNKNOWN`, does not assume all unprocessed |
| Multiple target operations | One source -> Mongo/Cassandra/Redis | Never ack source until mandatory targets meet policy |
| Cross-tenant duplicate | Same event ID, different tenant | Operation IDs/target keys remain isolated |
| V8 arrives before V7 | Out-of-order workers | Version gate prevents backward write |
| Crash after DB commit before ACK | Worker restart/replay | Stable operation ID + ledger/reconcile avoids duplicate side effects |
| Crash after source ACK before retry enqueue | Missing durable handoff | Test catches lost operation; fixes outbox/ACK order |
| 10,000-message load | Batch/bytes/in-flight budgets | No unbounded futures/pipelines |
| Late result in ledger | Attempt A-2 ACKs before A-1 times out | Does not downgrade confirmed outcome |

### 24.1. Java Unit Test: Source Index Differs from Request Index

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;

class BatchMappingTest {

    private OperationRef op(String id) {
        SourceRef source = new SourceRef(
            "learning-events", "partition-0",
            "offset-" + id, id, 1L);

        return new OperationRef(
            source, id + "/mongo-activity",
            "mongodb", "events", "INSERT",
            "tenant-t1/" + id, "hash-" + id
        );
    }

    @Test
    void mapsErrorIndexWithinItsOwnBatch() {
        // Assume e101 was validation-rejected; e103 was deduplicated.
        List<PendingCommand<String>> first = List.of(
            new PendingCommand<>(op("e100"), "cmd100"),
            new PendingCommand<>(op("e102"), "cmd102"),
            new PendingCommand<>(op("e104"), "cmd104")
        );
        List<PendingCommand<String>> second = List.of(
            new PendingCommand<>(op("e105"), "cmd105"),
            new PendingCommand<>(op("e106"), "cmd106"),
            new PendingCommand<>(op("e107"), "cmd107")
        );

        Map<Integer, OperationRef> firstIndex =
            indexMap(freezeBatch(0, first));
        Map<Integer, OperationRef> secondIndex =
            indexMap(freezeBatch(1, second));

        assertEquals("e102",
            firstIndex.get(1).source().eventId());
        assertEquals("e106",
            secondIndex.get(1).source().eventId());
    }

    @Test
    void retryHasNewIndexesButSameOperationIds() {
        List<PendingCommand<String>> retry = List.of(
            new PendingCommand<>(op("e104"), "cmd104"),
            new PendingCommand<>(op("e106"), "cmd106")
        );

        Map<Integer, OperationRef> retryIndex =
            indexMap(freezeBatch(2, retry));

        assertEquals("e104",
            retryIndex.get(0).source().eventId());
        assertEquals("e106",
            retryIndex.get(1).source().eventId());
    }
}
```

This snippet is an **illustrative unit test** using the records/helpers defined in the lesson. It verifies that `requestIndex` is assigned over the post-transform/post-batch list rather than copied from source ordinals. It **does not** replace integration tests against real drivers to verify exact error indices/keys/results returned by each API.

### 24.2. Fake Response for Partial Success

A fake DynamoDB client might return:

```text
Attempt A:
  input = [e100,e101,e102,e103,e104]
  UnprocessedItems = [e101,e104]

Attempt B:
  input = [e101,e104]  // preserves exact operation IDs
  UnprocessedItems = [e104]

Attempt C:
  input = [e104]
  UnprocessedItems = []

Final:
  e100 ACK from A
  e101 ACK from B
  e102 ACK from A
  e103 ACK from A
  e104 ACK from C
```

Outcomes can complete across multiple attempts; the ledger must preserve `sourceRef` for all of them. If B times out instead of returning a valid response, **do not** infer `e101`/`e104` were unwritten; both need reconciliation. If C hits the deadline before sending, `e104` remains pending and must not be marked ACKed.

### 24.3. Integration Tests Must Inspect Target State Too

- Read the MongoDB document by `_id` and verify operation ID/version/hash after code 11000.
- For Redis, check the key's value and version, not only the `OK` reply.
- For Cassandra, read the row by partition/clustering key with proper CL and freshness.
- For Neo4j, read the node/relationship by tenant and ID, confirming transactions did not partially persist against policy.
- For DynamoDB, verify only the right operations retried on partial response, and use conditions/readback when business idempotency is required.

Never run fault injection only against a Java fake client and claim server/replication semantics are verified. Use an isolated test environment with easily resettable data; never deliberately disrupt production writes to test.

## 25. Practice Exercise: Importing 1,200 Sources with Three Response Shapes

The learning platform receives 1,200 events with `SourceRef` and `eventId`. Among them:

- 12 events fail schema validation and are not sent to storage.
- 8 events exactly duplicate existing canonical operations.
- 1,180 canonical events need writing to MongoDB history.
- Each event can also emit Redis cache invalidation and Cassandra activity append.
- The MongoDB adapter splits batches within controlled limits.
- One unordered MongoDB bulk returns indexed errors at `[2,17]`; another reports duplicate `11000`.
- One DynamoDB `BatchWrite` (for a separate read model) receives 25 Puts and returns `UnprocessedItems` with 3 requests.
- A group of Redis `SET` commands was sent, then the client disconnected before ACKs.
- A Neo4j `UNWIND` returns 98 rows for 100 inputs because `MATCH` dropped two nonexistent inputs.
- The broker may only be checkpointed when no mandatory operation is irrecoverably lost.

### 25.1. Questions

1. Why can `sourceOrdinal` not be used as MongoDB bulk's `writeError.index`?
2. Compute how many source records can produce MongoDB operations after dropping 12 invalid and 8 duplicates, assuming no other transforms.
3. Trace `SourceRef → OperationRef → SubmittedOperation → OperationOutcome` for one event.
4. When splitting into batch size 100, how does index 17 of the 4th batch map back?
5. Why does an unordered MongoDB bulk error at index 2 **not** mean indices `3..N` were not attempted?
6. If an ordered bulk fails at index 2 with a confirmed write error, what status does the tail receive?
7. Is `matchedCount=2, modifiedCount=1` enough to identify which source was modified?
8. When `BulkWriteUpsert.index=5`, which map finds the source?
9. Is duplicate `11000` from retrying the same `_id` always a success? Which fields must be read?
10. Why must `writeConcernError` be handled separately from indexed write errors?
11. With DynamoDB 25 Puts and 3 `UnprocessedItems`, how many operations are resent?
12. How do you map `UnprocessedItems` when the map's order differs from input order?
13. If a DynamoDB batch times out before response, can all 25 operations be labeled `UNPROCESSED_RETRYABLE`?
14. `BatchGetItem` requests 10 keys, returns 7 items and 2 unprocessed—what could the 10th key be?
15. Why should `BatchGet` returned items not be matched by array position?
16. In a Redis pipeline, what information should be bound to each callback/future?
17. Does a Redis `SET` timeout prove the command did not execute?
18. Why is Redis `MULTI/EXEC` not equivalent to an SQL transaction that rolls back all runtime errors?
19. In Cassandra, why does `LOGGED BATCH` not return 100 individual outcomes?
20. If per-event status is desired in Cassandra, how can `CompletionStage` and concurrency caps be used?
21. Why can retrying a Cassandra counter mutation after a timeout double-count?
22. In Neo4j, why can `MATCH` drop an input row after `UNWIND`?
23. Why can `OPTIONAL MATCH` still **multiply** rows?
24. How can `operationId` be returned from a Cypher mutation to correlate results?
25. When a Neo4j transaction returns rows yet fails on commit, may `ACKNOWLEDGED` be recorded?
26. Propose a rule preventing backward writes if version 8 arrives before version 7 for the same progress key.
27. If one source emits Mongo/Cassandra/Redis operations, when may the source be ACKed?
28. Distinguish `source checkpoint` and `outbox/ledger durable handoff`.
29. Design retries with backoff, max attempts, deadline, and reconciliation.
30. Design a test for "crash after DB commit before ACK," explaining why a stable operation ID is needed.
31. If two sources are folded into one counter increment, how do you verify each event was counted once?
32. Propose metrics to detect operations dropped from mapping or stuck in pending queues too long.
33. If a response contains an indexed error outside the submitted batch's range, what must the adapter do?
34. Which fields belong in an audit log so an operator/worker can trace the exact failing command?
35. When should single-operation writes be chosen for per-record granularity instead of max-throughput bulk?

### 25.2. Suggested Answers

- **Canonical sources count:** 1,200 − 12 − 8 = **1,180**, per the problem assumptions; these 1,180 sources can produce more than 1,180 target operations due to one-to-many fan-out.
- **Indexed errors:** build a map by `(attemptId,localRequestIndex)` and trace `OperationRef/SourceRef`; never use global source ordinal.
- **MongoDB:** ordered tail may be unattempted; unordered may process other commands. Aggregate counters do not tell which source modified.
- **DynamoDB:** after a partial response with 3 unprocessed items, retry only **3**; on lost response, the outcome is unknown and requires idempotency/reconciliation.
- **Redis/Cassandra:** each future/callback closes over its exact source ref; never zip by callback completion order.
- **Neo4j:** return `input.operationId`, use `OPTIONAL MATCH` when a row is needed for every input, and enforce unique constraints to avoid row multiplication; mark committed only after transaction commit succeeds.
- **Version:** use CAS/conditions/unique op ID or per-key ordered processing; never blindly resend counter increments.
- **Ack:** commit/checkpoint only when mandatory operations satisfy policy or after a durable handoff ensures work resumes after crash.
- **Testing:** cover indexed errors, keyed partial responses, no-response timeouts, duplicates, late ACKs, concurrent versions, invalid inputs, and source-to-target reconciliation.

## 26. Release Checklist and Conclusion

Before shipping a Java batch adapter:

1. **Source identity:** Are source system/partition/offset/event ID and source recovery defined?
2. **Operation identity:** Is there a stable operation ID per target side effect?
3. **Deduplication:** Does a duplicate source link to its canonical operation instead of vanishing?
4. **Payload:** Is there a canonical hash/version distinguishing identical retries from conflicts?
5. **Transform:** Are one-to-many and many-to-one flows explicitly modeled?
6. **Batch mapping:** Is the command list frozen after filtering/sorting before dispatch?
7. **Index:** Are indexed errors/upserts mapped by **local batch index**, never source ordinal?
8. **Key-based results:** Are DynamoDB pending items matched by table + full target key, never order?
9. **Async:** Do futures/callbacks carry their references instead of zipping by completion order?
10. **Partial success:** Are acknowledged, unprocessed, rejected, and unknown classified separately?
11. **No response:** Are timeouts/resets/write concerns treated as unknown when proof is missing?
12. **Counters:** Are aggregate counters never extrapolated into per-item inserted/matched/modified?
13. **No-op:** Is `ACK` distinguished from `NO_MATCH`, already-applied, and skipped conditions?
14. **MongoDB:** Are ordered/unordered, error index, upsert index, and write concern handled properly?
15. **Redis:** Are pipeline/transaction semantics, `SETNX` nil, cluster routing, and timeouts handled?
16. **Cassandra:** Are logged batches never assumed to return per-row results, with async futures and CL/idempotency clear?
17. **Neo4j:** Does `UNWIND` return input `opId`, avoid unintended row drops/multiplications, and verify commit?
18. **DynamoDB:** Are `UnprocessedKeys`/`UnprocessedItems` retried selectively without treating lost responses as proven partials?
19. **Retries:** Are max attempts, jitter, overall deadline, and retry budgets enforced?
20. **Idempotency:** Do counter increments, cache/progress overwrites, and event replays avoid multiplying side effects?
21. **Concurrency:** Do version gates/per-target-key ordering prevent backward writes?
22. **Ledger:** Are pending work and attempts persisted durably, preventing late responses from overwriting verified outcomes?
23. **Checkpoint:** Does source ACK never advance past pending mandatory work lacking a durable handoff?
24. **Security:** Are tenant/keys taken from auth/context, with sensitive data excluded from logs/metrics?
25. **Capacity:** Are batch size, bytes, pool wait, in-flight limits, and hotspots controlled?
26. **Metrics:** Are pending age, unknown outcome count, retry amplification, and mismatched response count tracked?
27. **Tests:** Are filtering/deduping/splitting/reordering/partial/unknown/crash/version conflicts covered?
28. **Recovery:** Are DLQ, replay, reconciliation, and conflict resolution procedures in place?
29. **Multi-store:** Are source of truth, mandatory vs. best-effort targets, and projection lag documented?
30. **Contract:** Does the API report **actually proven outcomes** instead of guessing per-record success?

**Conclusion:** Preserving the mapping between source records and per-operation outcomes is what makes batch processing **correct, retryable, and auditable**. In MongoDB, mapping typically uses **local write index**; DynamoDB returns **sets of Unprocessed keys/requests** correlated by key; Redis and Cassandra bind **futures to commands**; Neo4j can `RETURN operationId` per input yet must control cardinality and transaction commits. Mechanisms differ across atomicity, ordering, durability, and per-item evidence.

A verifiable design always includes **SourceRef → OperationRef → Attempt/RequestIndex → Outcome**, plus **stable operation ID/version/payload hash**, a durable ledger, selective retries, and `UNKNOWN_OUTCOME` reconciliation. Only once this contract is solid should you optimize batch size, pipeline depth, and throughput. In multi-NoSQL architectures, **an operation confirmed in one store does not mean all projections completed**: the source checkpoint and pending operations map must survive crashes and replays.

### Guiding References

- MongoDB Java Sync Driver — bulk write operations, ordered/unordered, and results: https://www.mongodb.com/docs/drivers/java/sync/current/crud/bulk/
- MongoDB Manual — Bulk write operations and write concern: https://www.mongodb.com/docs/manual/core/bulk-write-operations/
- AWS DynamoDB API — `BatchWriteItem` and `UnprocessedItems`: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchWriteItem.html
- AWS DynamoDB API — `BatchGetItem` and `UnprocessedKeys`: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchGetItem.html
- AWS SDK for Java 2.x — DynamoDB examples: https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/java_dynamodb_code_examples.html
- Redis — Pipelining: https://redis.io/docs/latest/develop/using-commands/pipelining/
- Redis — Transactions: https://redis.io/docs/latest/develop/using-commands/transactions/
- Lettuce — Async API and pipelining: https://redis.github.io/lettuce/user-guide/
- Apache Cassandra — Batch statements and consistency: https://cassandra.apache.org/doc/latest/
- Apache Cassandra Java Driver 4.x — Async queries, batch statements, and idempotence: https://docs.datastax.com/en/developer/java-driver/4.17/
- Neo4j Java Driver Manual — Sessions, transaction functions, and results: https://neo4j.com/docs/java-manual/current/
- Neo4j Cypher Manual — `UNWIND`, `MATCH`/`OPTIONAL MATCH`, and query semantics: https://neo4j.com/docs/cypher-manual/current/
