# Unprocessed Operations in Batches and Retry Strategies

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — exploring how Java applications access NoSQL document, key-value, wide-column, and graph stores using MongoDB, Redis, Cassandra, and Neo4j, while evaluating drivers, reads/writes, indexing, consistency, transactions, scaling, and error handling.  
> **Chapter:** DynamoDB. This lesson focuses on **operations returned as unprocessed inside a batch**, reading `UnprocessedItems` from `BatchWriteItem` and `UnprocessedKeys` from `BatchGetItem`, and strategies for **retrying only the remaining subset with exponential backoff + full jitter, resource budgets, and reconciling unknown outcomes** in AWS SDK for Java v2.

A Java service wants to import 25 product records using `BatchWriteItem`. DynamoDB accepts the request and returns HTTP success, yet the response contains **5 unprocessed write requests**. If Java only checks "no exception thrown" and reports all 25 imported, data goes missing. If Java retries **all 25 requests** instead of only the remaining 5, 20 already-completed operations get resent unnecessarily; a `PutRequest` among them can even overwrite fresher updates from another service.

Another scenario: `BatchGetItem` requests 20 keys, returning 17 items and 2 **unprocessed keys**; the 20th key has no matching record. If Java confuses unprocessed with "does not exist", the API concludes data is missing before finishing the read.

**Core principle:** A DynamoDB batch is typically a **collection of independent operations**, not an all-or-nothing transaction. You must distinguish **processed**, **unprocessed**, **not found**, **errors with unknown outcome**, and **exhausted retry budgets**. Retry only the subset *explicitly confirmed unprocessed by the server*; when the response itself is lost, apply idempotency or reconciliation policies.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish `BatchWriteItem` (multiple Puts/Deletes) and `BatchGetItem` (multiple primary-key Gets), understanding they are neither query/filter APIs nor multi-item transactions.
2. Recognize successful responses that still return `UnprocessedItems`/`UnprocessedKeys`.
3. Separate unprocessed requests from non-existent items and from exceptions/timeouts with unknown outcomes.
4. Chunk requests within item/byte limits, spread partition keys, and avoid blasting one hot partition with oversized batches.
5. Write AWS SDK v2 Java code retrying **only the returned subset**, enforcing attempt caps, elapsed time deadlines, backoff, full jitter, and cancellation.
6. Distinguish the SDK retry policy's responsibility on throttling exceptions from the application's responsibility for unprocessed subsets.
7. Assess idempotency of `PutRequest`/`DeleteRequest` under retries, especially with concurrent writers or cross-store side effects.
8. Apply `ConsistentRead` properly on `BatchGetItem`, restore response ordering, and identify missing records only after all keys are processed.
9. Design partial results, queues, dead-letter queues, reconciliation, and metrics so records are never silently dropped.
10. Write integration/fault tests for partial success, throughput throttling, retry exhaustion, timeouts, large payloads, and API contracts.

## 2. Why Can DynamoDB Leave Part of a Batch Unprocessed?

DynamoDB is a NoSQL service distributed across partitions. Inside one batch, items can span multiple partitions and tables. Bundling requests saves API call overhead without **merging everything into one shared transaction**.

Typical reasons a subset of requests is not processed immediately:

- **Throttling:** current read/write capacity of the table, index, or partition cannot absorb the burst at that moment, even in on-demand mode.
- **Hot partition:** multiple keys target the same hot partition key or access range, even when aggregate table capacity looks plentiful.
- **Response size limit:** `BatchGetItem` can stop partially when hitting per-call response byte thresholds or per-partition caps.
- **Transient processing limits:** a few sub-requests could not be served immediately and are returned to retry later.
- **Traffic spikes:** concurrent queues/workers firing batches simultaneously amplify pressure.

**Never infer from unprocessed keys that all remaining items contain data errors.** Usually this signals load throttling or incomplete read/write capacity. Returning `UnprocessedItems`/`UnprocessedKeys` lets the client back off and resend only what remains without duplicating acknowledged operations.

### 2.1. Mental Model

```mermaid
flowchart TD
    A["Java sends batch of N operations"] --> B["DynamoDB processes across keys/partitions"]
    B --> C["Processed subset"]
    B --> D["UnprocessedItems / UnprocessedKeys"]
    C --> E["Collect results or record progress"]
    D --> F{"Retry budget remaining?"}
    F -->|Yes| G["Backoff + full jitter"]
    G --> H["Resend only unprocessed subset"]
    H --> B
    F -->|No| I["PARTIAL/FAILED + persist pending"]
    B --> J["Exception / lost response"]
    J --> K["Outcome may be UNKNOWN;\ncannot infer pending subset"]
```

This retry loop applies only to clear partial responses. The **exception/lost response** branch requires separate handling because the client cannot tell which operations applied.

## 3. Distinguishing Three Call Types

| API | Input | Results to Track | Key Constraints |
| --- | --- | --- | --- |
| `BatchWriteItem` | `PutRequest`/`DeleteRequest` per table | `UnprocessedItems` | No per-attribute updates or condition expressions; not whole-batch atomic |
| `BatchGetItem` | `KeysAndAttributes` per table | `Responses`, `UnprocessedKeys` | Reads by primary key only; cannot Query secondary indexes |
| `TransactWriteItems` | Transaction with Put/Update/Delete/ConditionCheck per API constraints | Success or transaction error per contract | Built for atomicity/conditions; different cost and limits from batch writes |

**Counterexample:** An application needing "write status PAID only if order is currently PENDING" cannot use `BatchWriteItem` with `ConditionExpression`, because that API lacks per-item conditions. Use conditional `UpdateItem`/`PutItem`, or `TransactWriteItems` if invariants span multiple DynamoDB items.

### 3.1. Key Limits of `BatchWriteItem`

Per documented DynamoDB limits for this API:

- Up to **25** Put/Delete operations per request across all tables combined.
- Total request size up to roughly **16 MB**; wire JSON/AttributeValue representation can exceed stored item size.
- Individual items cannot exceed DynamoDB's standard **400 KB** item limit.
- Never submit two operations targeting **the same item** in one batch (e.g., Put and Delete on the same key, or two Puts on the same key).
- `PutRequest` writes a full item and can overwrite existing items; `DeleteRequest` deletes by primary key.
- Does not support `UpdateItem`, condition expressions, or old-item return values like single-item write APIs.
- Individual Puts/Deletes are item-atomic; **the whole batch is not atomic**.
- WCUs, index costs, and quotas still apply to actual writes; batching does not make capacity free.

If a batch violates request structure or validation rules, DynamoDB can **reject the entire call** with a validation error; that is **not** a "partial success" to retry partially.

### 3.2. Key Limits of `BatchGetItem`

- Up to **100 primary keys** across tables per request.
- Total response data capped at roughly **16 MB**; per-partition limits around **1 MB** also apply in documented cases.
- Large items or clustered keys can cause some keys to return in `UnprocessedKeys`.
- Never request the same primary key twice in one request; never use `BatchGetItem` to query a GSI.
- `ConsistentRead=true` can be enabled per table/request; reads default to eventual consistency. Base-table strong consistency follows DynamoDB's scope and never forms a multi-hundred-item snapshot.
- `Responses` **does not promise preserving input key order**.
- Keys processed where no record exists **are omitted** from returned items.

These limits dictate **chunking** inputs before sending; for large items near 16 MB, counting keys alone is insufficient. Measure bytes and shrink batch sizes as needed.

## 4. `BatchWriteItem`: Understanding `UnprocessedItems` Before Coding Retries

Suppose a batch carries 5 PutRequests:

```text
Input:
  Put product-101
  Put product-102
  Put product-103
  Put product-104
  Put product-105

DynamoDB response:
  UnprocessedItems = [
    Put product-103,
    Put product-105
  ]

Conclusion:
  product-101, 102, 104: requests were processed per response
  product-103, 105: NOT processed in this call
  Overall batch: incomplete
```

There is no per-PutRequest `applied` boolean. The **processed** subset is inferred as original requests minus unprocessed entries in a complete response. Never equate "request processed" with "entire system workflow finished".

### 4.1. Simplified AWS JSON Request Example

```json
{
  "RequestItems": {
    "ProductCatalog": [
      {
        "PutRequest": {
          "Item": {
            "pk": {"S": "PRODUCT#101"},
            "sk": {"S": "PROFILE"},
            "name": {"S": "Keyboard"}
          }
        }
      },
      {
        "PutRequest": {
          "Item": {
            "pk": {"S": "PRODUCT#102"},
            "sk": {"S": "PROFILE"},
            "name": {"S": "Mouse"}
          }
        }
      }
    ]
  }
}
```

If the response returns:

```json
{
  "UnprocessedItems": {
    "ProductCatalog": [
      {
        "PutRequest": {
          "Item": {
            "pk": {"S": "PRODUCT#102"},
            "sk": {"S": "PROFILE"},
            "name": {"S": "Mouse"}
          }
        }
      }
    ]
  }
}
```

then retry **only `UnprocessedItems`**, without building a new request re-sending PRODUCT#101. In AWS SDK v2, `BatchWriteItemResponse.unprocessedItems()` returns a map from table name to `List<WriteRequest>`.

### 4.2. Why HTTP Success Is Insufficient

```text
HTTP 200
BatchWriteItemResponse {
  unprocessedItems: {"ProductCatalog": [2 requests]}
}
```

This is **partial completion**, not "writes done". If a controller writes:

```java
dynamoDb.batchWriteItem(request);
return "IMPORT_COMPLETED"; // Wrong without checking unprocessedItems
```

the client gets told the import succeeded while records were dropped.

### 4.3. Independent Puts/Deletes and Overwrites on Retry

`PutRequest` at an existing primary key replaces the item. If producer A writes an old version, loses the response, and retries **after** producer B wrote a newer version, A's stale payload overwrites B. Because `BatchWriteItem` **lacks condition/version guards**, blind retries are safe only when **data contracts allow replay**. For versioned concurrent updates, switch to conditional `PutItem`/`UpdateItem` or design versioned/invariant-safe keys.

Repeating `DeleteRequest` does not raise an "already deleted" error, yet if another writer **recreates the item at that key** between attempts, a retried Delete wipes the new item. "Idempotent if state hasn't changed externally" is a fragile assumption, not an exactly-once guarantee.

## 5. `BatchGetItem`: `Responses`, `UnprocessedKeys`, and `NotFound`

Suppose Java requests keys A, B, C, and D:

```text
Input:
  Get A, B, C, D

Response:
  Responses: [Item A, Item B]
  UnprocessedKeys: [Key D]

Conclusion:
  A, B: found on this call
  D: NOT YET read -> must retry or report PARTIAL
  C: processed yet absent from response
     -> not found under this read's contract
```

"Not found" does not necessarily mean "never existed": it may have been deleted, purged by TTL, missed by eventual consistency, or live under another consistency scope. Still, **never mix "D unread" with "C read and missing"**.

### 5.1. Simplified Response Example

```json
{
  "Responses": {
    "ProductCatalog": [
      {
        "pk": {"S": "PRODUCT#A"},
        "sk": {"S": "PROFILE"},
        "name": {"S": "A"}
      }
    ]
  },
  "UnprocessedKeys": {
    "ProductCatalog": {
      "Keys": [
        {
          "pk": {"S": "PRODUCT#D"},
          "sk": {"S": "PROFILE"}
        }
      ],
      "ConsistentRead": true
    }
  }
}
```

The response can omit B and C because they do not exist while `UnprocessedKeys` lists only D. Because output ordering is unspecified, applications must **index returned items by composite primary key** rather than matching item `i` to input key `i`.

### 5.2. `UnprocessedKeys` Holds Read Settings, Not Just Raw Key Lists

`BatchGetItemResponse.unprocessedKeys()` maps table names to `KeysAndAttributes`, preserving metadata such as keys, projections, and consistent-read settings. When retrying, pass **the exact object returned by the server** instead of extracting bare keys and accidentally dropping `ConsistentRead`, `ProjectionExpression`, or `ExpressionAttributeNames`.

### 5.3. Complete Result Classification Needs Three Sets

A batch get produces:

```text
REQUESTED = {A, B, C, D}
FOUND     = {A, B}
PENDING   = {D}
MISSING   = {C}
```

After retrying D succeeds and returns no item:

```text
FOUND = {A, B}
PENDING = {}
MISSING = {C, D}
```

Only when `PENDING` is empty can you state "all requested keys were read" across those attempts. Data may still shift between attempts, so it **is not a consistent snapshot** across A–D.

## 6. Decision Table: Partial Responses vs Exceptions

| Situation | Known Information | Safe Decision |
| --- | --- | --- |
| `BatchWriteItem` returns `UnprocessedItems=[]` | All writes in call were processed per response | Batch complete; still evaluate external workflows |
| `BatchWriteItem` returns N remaining requests | Exact subset not yet processed in call | Retry **only those N requests** with backoff |
| `BatchGetItem` returns `UnprocessedKeys=[]` | All keys in call were processed | Separate returned items from missing |
| `BatchGetItem` has K unprocessed | Exact K keys not yet read | Retry K keys; never mark them missing yet |
| Server returns clear validation error | Request invalid per API rules | Fix data/shape; do not retry blindly |
| Throttle exception without partial response | No confirmed processed subset | Use SDK retry + backoff per error semantics; reconcile writes if outcome unsure |
| Client timeout/lost response post-send | Server may have processed some or all | **UNKNOWN**; rely on idempotency/reconciliation before resending writes |
| Attempts budget exhausted | Pending subset explicitly returned | Return `PARTIAL`, persist pending durably, or trigger recovery workflow |
| Item missing after all keys processed | Key read and no record present | Return `NOT_FOUND` per read consistency policy |

Never maintain a single `success=true` flag just because no exception was thrown. **Successful API call, successful item processing, and successful business workflow are three distinct layers.**

## 7. Retry Algorithm: Unprocessed Subset Only, with Backoff and Jitter

For a **confirmed partial response**:

```text
pending := original request subset (<= API limits)
attempt := 0
deadline := total allowed duration

while pending is non-empty:
    if canceled/deadline/attempt budget exhausted:
        return PARTIAL with recoverable pending
    attempt += 1
    response := send pending to DynamoDB
    record items processed from response
    pending := response.UnprocessedItems or response.UnprocessedKeys
    if pending is empty:
        return COMPLETED
    if budget remains:
        sleep exponential backoff + full jitter
```

**Two things never to do:**

- **Busy loops:** immediately resending 5 `UnprocessedItems` thousands of times per second worsens throttling.
- **Full-input retries:** when the server confirmed 20 succeeded and 5 remain, resending all 25 wastes capacity and risks overwriting newer data.

### 7.1. Exponential Backoff

A ceiling formula after retry `k`:

\[
\operatorname{cap}_k =
\min(\operatorname{maxDelay}, \operatorname{baseDelay} \times 2^{k-1})
\]

Example with `baseDelay=100 ms` and `maxDelay=2,000 ms`:

| Consecutive Failures | Illustrative Delay Cap |
| --- | --- |
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6+ | 2,000 ms |

Not every request should sleep the full cap. **Full jitter** picks a random sleep between 0 and the cap:

\[
\operatorname{sleep}_k \sim U(0,\operatorname{cap}_k)
\]

This prevents hundreds of workers waking up simultaneously in a *thundering herd*. Numbers above are illustrative; production must tune against real throttling, p95/p99, API budgets, and capacity.

### 7.2. Backoff Does Not Replace Rate Limiting

If 100 workers concurrently fire batches every second, even with jittered retries **total load** still exceeds capacity. Combine backoff with:

- Limiting **in-flight batches** and total read/write throughput per table.
- Throttling by partition/hot key where possible.
- Reducing batch concurrency as the unprocessed ratio climbs.
- Queuing/buffering to smooth bursts.
- Prioritizing interactive user requests over background backfills sharing capacity.
- Measuring actual metrics rather than raising `maxAttempts` hoping it will "eventually pass".

### 7.3. Budgets Combine Attempts and Elapsed Time

`maxAttempts=6` says nothing about wall-clock duration if each attempt hits a 20-second network timeout. Configure:

```text
maxAttempts           = 6
overallDeadline       = 8 seconds   (example)
sdkApiCallTimeout     = less than remaining deadline
baseBackoff           = 100 ms
maxBackoff            = 2,000 ms
maxConcurrentBatches  = 4
```

All values are **illustrative**, not universal defaults. When the deadline expires, hand remaining pending items to durable recovery; **never silently drop leftover operations**.

## 8. AWS SDK for Java v2: Building a Properly Structured Write Batch

Example using `software.amazon.awssdk.services.dynamodb.DynamoDbClient` and `BatchWriteItemRequest`, `WriteRequest`, `PutRequest`.

### 8.1. Preparing `PutRequest`

```java
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutRequest;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

static AttributeValue s(String value) {
    return AttributeValue.builder().s(value).build();
}

static WriteRequest putProduct(
        String pk, String sk, String name) {
    var item = Map.of(
        "pk", s(pk),
        "sk", s(sk),
        "name", s(name)
    );

    return WriteRequest.builder()
        .putRequest(PutRequest.builder().item(item).build())
        .build();
}

List<WriteRequest> operations = List.of(
    putProduct("PRODUCT#101", "PROFILE", "Keyboard"),
    putProduct("PRODUCT#102", "PROFILE", "Mouse")
);
```

`pk` and `sk` are assumed attribute names of the sample table's **composite primary key**. Adapt items/keys if the table uses only a partition key.

**Before sending:** confirm `operations.size() <= 25`, all items stay within size limits, no item appears twice, PK/SK types match the schema, and writes are authorized. For large imports, split inputs into batches of at most 25 operations while tracking payload bytes—never take `subList(0,25)` and drop the rest.

### 8.2. Sending the Request and Inspecting Unprocessed Items

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

// dynamoDb: DynamoDbClient injected/initialized by application.
String tableName = "ProductCatalog";

var request = BatchWriteItemRequest.builder()
    .requestItems(Map.of(tableName, operations))
    .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
    .build();

// Assumes dynamoDb and operations are validly initialized.
var response = dynamoDb.batchWriteItem(request);

var unprocessed = response.unprocessedItems();
if (!unprocessed.isEmpty()) {
    // Incomplete: pass remaining map into a retry loop
    // with backoff and deadline.
}
```

This snippet **illustrates request/response shape only**, not a standalone runnable program: `dynamoDb` and `operations` come from earlier setup/application code. In real implementations, inject `DynamoDbClient` with proper lifecycle and call the complete retry loop below instead of ignoring pending items.

## 9. Complete Java: Retrying `UnprocessedItems` of `BatchWriteItem`

The example takes **one already-chunked batch** (at most 25 operations across all tables) and returns attempt counts plus any remaining pending operations if budget runs out. It never hides partial completion behind success.

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

import software.amazon.awssdk.core.exception.SdkException;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

record WriteBatchResult(
    int attempts,
    int processedCount,
    Map<String, List<WriteRequest>> stillPending
) {
    boolean completed() {
        return stillPending.isEmpty();
    }
}

final class DynamoBatchWriter {
    private static final int MAX_ATTEMPTS = 6;

    static WriteBatchResult writeChunk(
        DynamoDbClient client,
        Map<String, List<WriteRequest>> requestItems
    ) throws InterruptedException {
        int total = count(requestItems);
        if (total < 1 || total > 25) {
            throw new IllegalArgumentException(
                "BatchWriteItem requires 1..25 writes"
            );
        }

        Map<String, List<WriteRequest>> pending =
            Map.copyOf(requestItems);
        int processed = 0;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            var request = BatchWriteItemRequest.builder()
                .requestItems(pending)
                .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
                .build();

            BatchWriteItemResponse response;
            try {
                response = client.batchWriteItem(request);
            } catch (SdkException error) {
                // No valid partial response -> unknown which
                // writes committed if failure occurred after send.
                // Classify validation/throttle/network before
                // deciding recovery.
                throw new IllegalStateException(
                    "Batch call failed; classify and reconcile outcome",
                    error
                );
            }

            var next = response.unprocessedItems();
            int previouslyPending = count(pending);
            int nowPending = count(next);

            processed += previouslyPending - nowPending;

            if (next.isEmpty()) {
                return new WriteBatchResult(
                    attempt, processed, Map.of()
                );
            }

            if (attempt == MAX_ATTEMPTS) {
                return new WriteBatchResult(
                    attempt, processed, Map.copyOf(next)
                );
            }

            Thread.sleep(fullJitterMillis(attempt));
            pending = next;
        }

        throw new IllegalStateException("Unreachable");
    }

    private static int count(
        Map<String, List<WriteRequest>> items
    ) {
        return items.values().stream()
            .mapToInt(List::size).sum();
    }

    static long fullJitterMillis(int failureNumber) {
        int exponent = Math.min(failureNumber - 1, 6);
        long cap = Math.min(2_000L, 100L << exponent);
        return ThreadLocalRandom.current()
            .nextLong(cap + 1);
    }
}
```

**Note the example's boundaries carefully:**

- Accepts a single chunk `<=25`; callers must split larger inputs and cap concurrency.
- On a valid response, `pending` is replaced by **exact `response.unprocessedItems()`**; processed writes are never resent in this retry loop.
- Once attempts run out, returns `stillPending` so the app can **persist durably** or hand off to recovery workers; callers **must** check `completed()`.
- On exceptions lacking partial responses, the sample intentionally throws `IllegalStateException` so callers **classify**: clear validation errors differ from post-send network timeouts. **Never** resend the original batch blindly in that branch without proving retry safety.
- Production code also requires an **overall deadline**, cancellation, API call timeouts, global in-flight caps, tracing, SDK exception classification, and PII-safe logs/metrics.
- `processedCount` counts requests confirmed processed by responses; **not** newly created business items (Put can overwrite; Delete can target absent keys).
- This uses the sync API; in async/reactive services, use schedulers/backpressure rather than `Thread.sleep` on event-loop threads.

### 9.1. Why Not Automatically Retry Every Exception?

A `ProvisionedThroughputExceededException`/`ThrottlingException` where the server refused service may be handled safely by **SDK retry policies** per error type. Yet on a **post-send network timeout**, Java cannot know which items executed; for writes lacking business idempotency, blind retries corrupt data. Production code must **classify errors** and inspect write semantics; never catch `DynamoDbException` assuming "the server definitely did not write".

### 9.2. What Is `ReturnConsumedCapacity` For?

`returnConsumedCapacity(TOTAL)` asks the response to report consumed capacity at the requested detail level. Combine it with CloudWatch to gauge read/write pressure. **Never** infer "exactly X writes processed" from total WCU alone; Deletes, Puts, indexes, item sizes, and overwrites carry different costs. Rely on `UnprocessedItems` to identify remaining writes.

## 10. Java SDK v2: `BatchGetItem` and `UnprocessedKeys`

`BatchGetItem` accepts `Map<String, KeysAndAttributes>` per table. Example reading 3 product keys:

```java
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.KeysAndAttributes;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemRequest;

static Map<String, AttributeValue> key(
        String pk, String sk) {
    return Map.of(
        "pk", AttributeValue.builder().s(pk).build(),
        "sk", AttributeValue.builder().s(sk).build()
    );
}

var keys = List.of(
    key("PRODUCT#101", "PROFILE"),
    key("PRODUCT#102", "PROFILE"),
    key("PRODUCT#103", "PROFILE")
);

var readSpec = KeysAndAttributes.builder()
    .keys(keys)
    .consistentRead(true)
    .projectionExpression("pk, sk, #displayName")
    .expressionAttributeNames(
        Map.of("#displayName", "name")
    )
    .build();

var request = BatchGetItemRequest.builder()
    .requestItems(Map.of("ProductCatalog", readSpec))
    .build();

// response.responses(): items read and found.
// response.unprocessedKeys(): keys NOT YET processed.
```

Here `projectionExpression` intentionally includes **both PK and SK** so Java can map each returned item back to its requested key. Returning only `name` without keys makes identifying records unreliable because **`BatchGetItem` does not preserve input order**.

### 10.1. Retrying `UnprocessedKeys` Preserves Read Settings

```java
var response = dynamoDb.batchGetItem(request);

var itemsByTable = response.responses();
var nextReadSpec = response.unprocessedKeys();

if (!nextReadSpec.isEmpty()) {
    var nextRequest = BatchGetItemRequest.builder()
        .requestItems(nextReadSpec)
        .build();

    // Execute nextRequest after backoff,
    // remembering to merge items returned in prior calls.
}
```

With a valid response, `UnprocessedKeys` tells you what to retry; never guess which keys went unread based on absent items, because a key that **was processed yet had no item** is also absent from `Responses`.

### 10.2. `ConsistentRead` Does Not Create a Multi-Item Transaction

Setting `consistentRead(true)` requests strong reads on eligible tables, yet does not turn multiple Gets into an atomic snapshot at one instant. Another writer can modify Product#101 between the first attempt and retrying Product#103. When invariants require "all results belong to the same version", use a **versioning/snapshot model or transactional read** matching requirements.

## 11. Complete Java: Merging `Responses` and Retrying `UnprocessedKeys`

Example for **one chunk of up to 100 distinct primary keys**, returning found items plus any remaining pending keys. Never infer missing from a partial response.

```java
import java.util.HashMap;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.core.exception.SdkException;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.KeysAndAttributes;

record ReadBatchResult(
    Map<String, List<Map<String, AttributeValue>>> foundByTable,
    Map<String, KeysAndAttributes> stillPending,
    int attempts
) {
    boolean completed() {
        return stillPending.isEmpty();
    }
}

static ReadBatchResult readChunk(
    DynamoDbClient client,
    Map<String, KeysAndAttributes> readSpecs
) throws InterruptedException {

    int totalKeys = readSpecs.values().stream()
        .mapToInt(spec -> spec.keys().size()).sum();

    if (totalKeys < 1 || totalKeys > 100) {
        throw new IllegalArgumentException(
            "BatchGetItem requires 1..100 keys"
        );
    }

    Map<String, KeysAndAttributes> pending =
        Map.copyOf(readSpecs);

    Map<String, List<Map<String, AttributeValue>>> found =
        new LinkedHashMap<>();

    for (int attempt = 1; attempt <= 6; attempt++) {
        var request = BatchGetItemRequest.builder()
            .requestItems(pending).build();

        BatchGetItemResponse response;
        try {
            response = client.batchGetItem(request);
        } catch (SdkException error) {
            throw new IllegalStateException(
                "Read call failed; classify before retry",
                error
            );
        }

        response.responses().forEach((table, items) ->
            found.computeIfAbsent(
                table, ignored -> new ArrayList<>()
            ).addAll(items)
        );

        Map<String, KeysAndAttributes> next =
            response.unprocessedKeys();

        if (next.isEmpty()) {
            return new ReadBatchResult(
                snapshot(found), Map.of(), attempt
            );
        }

        if (attempt == 6) {
            return new ReadBatchResult(
                snapshot(found), Map.copyOf(next), attempt
            );
        }

        Thread.sleep(
            DynamoBatchWriter.fullJitterMillis(attempt)
        );
        pending = next;
    }

    throw new IllegalStateException("Unreachable");
}

static Map<String, List<Map<String, AttributeValue>>> snapshot(
    Map<String, List<Map<String, AttributeValue>>> input
) {
    Map<String, List<Map<String, AttributeValue>>> copy =
        new LinkedHashMap<>();
    input.forEach((table, items) ->
        copy.put(table, List.copyOf(items))
    );
    return Map.copyOf(copy);
}
```

This reuses `fullJitterMillis` from the previous example and retains returned items **per table** via `foundByTable`. Methods/records belong inside an appropriate Java class with required imports; this is not a standalone `main` program. Production code also tracks the original per-table key list, overall deadlines, typed error handling, read permissions, and SDK retry policies.

### 11.1. Building a Status Table After Retries Complete

Once `completed()==true`:

1. Build a `Map<CompositeKey, Item>` from returned items, keying by full partition+sort key.
2. Iterate the **original primary key list** in the desired order.
3. If the map holds the item, status is `FOUND`; otherwise `NOT_FOUND` per read policy.
4. If `completed()==false`, any key in `stillPending` is `PENDING`—**never** report `NOT_FOUND`.
5. If reads spanned noticeable time, clarify results are not a multi-item snapshot.

### 11.2. Stable Key Indexing Example

```java
record ProductKey(String pk, String sk) {}

static ProductKey productKey(
        Map<String, AttributeValue> item) {
    var pk = item.get("pk");
    var sk = item.get("sk");
    if (pk == null || sk == null) {
        throw new IllegalStateException(
            "Projection did not return complete PK/SK"
        );
    }
    return new ProductKey(pk.s(), sk.s());
}

// Returned items have no guaranteed order: index first before
// building responses in caller's requested key order.
Map<ProductKey, Map<String, AttributeValue>> byKey =
    new HashMap<>();
for (var item : result.foundByTable()
        .getOrDefault("ProductCatalog", List.of())) {
    byKey.put(productKey(item), item);
}
```

`result` is the `ReadBatchResult` from the previous example. For Number/Binary primary keys, map accordingly instead of assuming `.s()`. A table with only a partition key needs no `sk`; match your actual schema.

## 12. Retry Trap: AWS SDK Retries and Unprocessed Retries Are Two Layers

AWS SDK for Java v2 runs a **retry strategy** for eligible API call failures like throttling or transient errors. Yet **an HTTP success response carrying `UnprocessedItems`** is not an exception for the SDK to automatically fix across the whole batch.

```text
Layer 1 — SDK:
  Sends one API call.
  May retry the call on retryable exceptions.
  Standard/adaptive policy, token bucket, backoff,
  and timeouts depend on client config.

Layer 2 — Application:
  Receives BatchWriteItemResponse / BatchGetItemResponse.
  Reads UnprocessedItems / UnprocessedKeys.
  Retries only the remaining subset with backoff + budget.
  Tracks partial completion and business outcomes.
```

If Layer 1 allows many attempts and Layer 2 loops 20 times, total network requests explode. Set a **combined retry budget**, not just `maxAttempts` on one loop.

### 12.1. Standard and Adaptive Retries Are Not Exactly-Once Guarantees

SDK retry modes support backoff, jitter, retry quotas, or rate adaptation depending on version and config. They **know nothing about business operation IDs** and cannot detect that "an old PutRequest will overwrite a newer version". Enable adaptive retry only when you understand how clients are shared across resources and how throttling behaves.

### 12.2. A Timeout Can Occur After DynamoDB Has Written

```mermaid
sequenceDiagram
    participant A as Java SDK
    participant D as DynamoDB
    participant W as Other writer
    A->>D: BatchWriteItem Put product-101 v7
    D->>D: Put succeeds
    D--xA: Response lost on network
    W->>D: Update product-101 v8
    A->>D: Retry Put product-101 v7
    D-->>A: 200, UnprocessedItems empty
    Note over A,D: Batch "succeeded" yet v7 overwrote v8
```

When receiving `UnprocessedItems` in a valid response, DynamoDB confirmed those items **were not processed in that attempt**. When **no response arrives**, Java lacks that distinction.

Therefore, retrying after a timeout is safe only when **write semantics permit replay** or when reconciliation/conditions apply. Never treat a lost response as proof that none of the PutRequests ran.

## 13. Idempotency: Same-Value Put Is Not Enough Under Concurrency

An operation is idempotent if repeating the same intent causes no unwanted extra business effect. In DynamoDB:

| Operation | What Looks Idempotent | Real Risk |
| --- | --- | --- |
| `PutRequest` same item, no other writers | Same final state when replayed identically | Overwrites newer concurrent updates; streams/changefeeds or downstream side effects may refire |
| `DeleteRequest` same key, no other writers | Key stays absent | Deletes an item recreated between attempts |
| `BatchGetItem` by key | Read-only, retry writes nothing | Values can mutate between attempts; no snapshot |
| Conditional `UpdateItem ADD/SET` | Guards version/state with conditions | Cannot be used as a `WriteRequest` inside `BatchWriteItem` |
| Writing unique event/item version | Safely replayable under immutable keys | Requires checking uniqueness/domain and retention |

### 13.1. When Data Has Optimistic Versioning

Suppose Product carries `version`. Operation:

```text
Writer A wants to replace v7 with v8 if version is still 7.
Writer B may already have written v9.
```

Never use `BatchWriteItem` Put to perform CAS because the API lacks `ConditionExpression`. Use `UpdateItem` or `PutItem` with `ConditionExpression = version = :expected` in the AWS SDK, treating `ConditionalCheckFailedException` as a business conflict instead of retrying infinitely.

Abbreviated CQL-style pseudocode:

```text
UpdateItem:
  Key = PRODUCT#101
  UpdateExpression = SET #name=:newName, #version=:v8
  ConditionExpression = #version=:v7
  => if version already became 9, do not overwrite.
```

DynamoDB does not use CQL; this is simply an **expression illustration** contrasted against `BatchWriteItem`.

### 13.2. Operation IDs Must Remain Stable

If an import job has `jobId=job-42` and each item has `logicalId=PRODUCT#101`, persist state:

```text
jobId
logicalId
payloadVersion / sourceVersion
attemptCount
lastKnownOutcome
lastErrorCategory
nextRetryAt
```

This lets workers reconcile items by business ID and version. **Never** mint a new operation ID on each HTTP retry if business rules require "execute this import once".

### 13.3. Writing to DynamoDB and Publishing Messages Are Not One Transaction

```text
BatchWriteItem succeeds 23/25
Java publishes "ImportDone" to Redis Stream
Two pending items have not been processed yet
```

This is a business bug. Publish completion only once every item is confirmed/reconciled per policy—or emit an explicit partial result with the pending list for recovery. If MongoDB is authoritative, prefer outboxes and idempotent consumers rather than treating a batch write as a system-wide commit.

## 14. Throughput, Partition Keys, and Why Endless Retries Fail

A batch of 25 PutRequests spread across many partition keys processes far better than 25 writes hitting one hot partition key. DynamoDB distributes storage/capacity logically and physically by key, yet **one hot key/access pattern** still bottlenecks.

### 14.1. Both Provisioned and On-Demand Have Limits

- **Provisioned mode:** explicit RCU/WCU capacity; Auto Scaling reacts with lag and is not immune to bursts.
- **On-demand mode:** adapts throughput automatically in many cases, yet remains bound by table/partition ceilings and burst ramp characteristics.
- **Global secondary indexes:** every write can trigger extra index updates; index throttling backs up the write path.
- **Throttling:** does not mean only "table limit reached"; hot partitions, quotas, or indexes also throttle.

Never turn every issue into "bump maxAttempts from 6 to 60". Unless producers slow down, repeated retries deepen congestion.

### 14.2. Batch Size Does Not Equal Throughput

Strategies to measure:

| Strategy | Benefit | Risk |
| --- | --- | --- |
| 1 write/request | Easy per-item outcome tracking | Many HTTP calls |
| 25 writes/batch | Fewer calls, high throughput when well distributed | Partial responses needing retries; overwrites without conditions |
| Batch size 10 | Smaller work units, easier throttling control | More requests |
| High concurrent batches | Can utilize idle capacity | Throttling, retries, higher p99; hard to tame hot partitions |
| Batches + per-key rate limiter | Reduces hot-key concentration | Higher coordination and fairness complexity |

No single batch size fits every table. Tune by count, item size, key distribution, indexes, deadlines, and metrics.

### 14.3. Reading Capacity and CloudWatch Metrics

Useful signals:

```text
ConsumedReadCapacityUnits
ConsumedWriteCapacityUnits
ThrottledRequests / ReadThrottleEvents / WriteThrottleEvents
SuccessfulRequestLatency
SystemErrors / UserErrors
ReturnedItemCount (for applicable APIs)
```

Exact metric names depend on the AWS API and configuration; verify against current docs/Region/setup. Alongside CloudWatch, Java needs **application-level batch/unprocessed metrics** because server dashboards do not know which import job is missing items.

## 15. Responsible Retries: Bounding Work by Job and Shard

An import of 1 million items splits into many batches. If every batch retries unboundedly:

```text
1,000,000 items / 25 ~= 40,000 initial batch calls
+ unprocessed retry requests
+ SDK-internal retries
+ other concurrent readers/writers
```

Actual load easily exceeds 40,000 calls. Coordinate via:

1. **Chunking inputs** by item count and bytes, checking for duplicate keys within each chunk.
2. **Spreading keys evenly** and stopping multiple workers from fighting over one hot partition/key.
3. **Capping global concurrency**/per-table rates and queue lengths.
4. **Tracking per-chunk state:** total, confirmed processed, pending, unknown, attempts, deadline.
5. **Retrying unprocessed items** with backoff + jitter.
6. **When budget runs out**, moving remaining requests into a **durable** queue/recovery store that survives JVM restarts.
7. **Final job reconciliation** against keys/versions/source of truth, not merely counting HTTP 200 responses.
8. **Updating progress** only on definitive outcomes; distinguish partial/unknown in APIs.
9. **Persisting event/operation IDs** so worker restarts do not spawn duplicate workflows.
10. **Alerting** when pending age, retry rate, or job deadlines breach thresholds.

### 15.1. Minimum Job States

```text
PENDING     : Not sent yet or awaiting retry.
IN_PROGRESS : Actively being executed by a worker.
PARTIAL     : Partially confirmed with unprocessed items remaining.
UNKNOWN     : Outcome of a sent request could not be verified.
COMPLETED   : All keys/operations succeeded and reconciled.
FAILED      : Terminal failure or exhausted budget needing operator/scheduler intervention.
```

**Important:** `PARTIAL` and `UNKNOWN` are not interchangeable. In `PARTIAL`, responses identified the unprocessed subset; in `UNKNOWN`, evidence is missing to know which writes succeeded.

### 15.2. Dead-Letter Queues and Quarantine

Requests failing validation, schema checks, or business conflicts should not be retried endlessly like throttling. Route them to quarantine/DLQ with reason, stable ID, owner, and remediation path. Never delete the original/pending item before durable DLQ storage succeeds; if DLQ writes and original-queue ACKs span two systems, handle the loss/duplicate window via idempotent recovery.

## 16. When to Abandon Batches for Another API

Some needs are **fundamentally incompatible** with `BatchWriteItem`/`BatchGetItem`:

| Requirement | Appropriate Alternative |
| --- | --- |
| Write only if item absent | `PutItem` with `attribute_not_exists(...)` |
| Increment version only when matching expected version | Conditional `UpdateItem`/`PutItem` with `ConditionExpression` |
| Mutate multiple items transactionally | `TransactWriteItems` within supported limits and conditions |
| Read multiple items as a transactional snapshot | `TransactGetItems` when required and within scope |
| Find all orders by status/range | `Query` by PK/SK or designed index; never BatchGet with filters |
| Scan entire table | Paginated/segmented rate-limited `Scan` when truly needed |
| Backfill massive/large items | Checkpointed export/import/ETL pipelines with capacity planning |
| Read from a GSI | `Query`/`Scan` on the index, never BatchGet by GSI key |
| Exactly-once business effect across two services | Operation ledger/outbox/reconciliation, not just swapping APIs |

DynamoDB transactions carry action/byte limits and specific semantics; never assume a million-item import job can become **one** giant transaction.

## 17. End-to-End Example: Importing 200 Products

Suppose an import job must write 200 products, each with a unique PK and validated payload.

### 17.1. Splitting into Chunks

```text
200 items / 25 = 8 batches
Batches 1..8: 25 requests each
```

For batch 3:

```text
Attempt 1: send 25
Response: 20 processed, 5 UnprocessedItems

Attempt 2: wait 0..100 ms, send exact 5
Response: 3 processed, 2 UnprocessedItems

Attempt 3: wait 0..200 ms, send exact 2
Response: 2 processed, 0 UnprocessedItems

Batch 3 result: completed, 25 processed
Network operations sent = 25 + 5 + 2 = 32
Never resent the 20 operations completed on attempt 1
```

If Attempt 3 runs past the overall deadline before sending, batch 3 ends as `PARTIAL` with 2 pending requests—**not** completed.

### 17.2. Counting Alone Is Insufficient for Reconciliation

Even though Java counted `processedCount=25`, if another writer concurrently deleted or overwrote Product#101, final state may differ from the import payload. Per policy, jobs may compare `sourceVersion`/hashes or issue conditional writes, at which point `BatchWriteItem` no longer fits versioned updates.

### 17.3. If the Client Retries the Import Endpoint

If a client resends **the entire job** after a timeout, earlier batches may already have finished. The system must:

- Recognize the same `jobId` rather than treating each call as a fresh import.
- Load saved progress and pending/unknown lists.
- Avoid blindly retrying writes that could overwrite newer data.
- Return current job status or resume reconciliation per policy.
- Report `COMPLETED` only once all business criteria are met.

## 18. Testing: Proving Partial Handling and Retries

Unit testing "when mock returns empty unprocessed, method exits" is inadequate. Test across layers:

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| BatchWrite complete | Mock/service returns `UnprocessedItems={}` | COMPLETED, no retries |
| BatchWrite partial | 25 writes, 5 unprocessed | Next attempt sends only exact 5 writes |
| Multi-round partial | 25 → 5 → 2 → 0 | Never resends the 20/3 processed |
| Exhausted attempts | 25 → 5 repeating until max | Returns PARTIAL + all 5 pending requests |
| BatchGet partial | Keys A–D, D unprocessed | Retries D, never marks D=NOT_FOUND |
| BatchGet missing | C read with no item | C=NOT_FOUND once complete |
| BatchGet ordering | Response B,A instead of A,B | Mapper correlates by PK/SK |
| BatchGet > 100 keys | 101 keys | Client chunks instead of sending invalid request |
| BatchWrite > 25 | 26 WriteRequests | Client chunks cleanly |
| Duplicate key in batch | Two Puts same key | Validated beforehand; validation error not retried |
| Oversized payload | Item >400 KB / request >16 MB | Fails validation; never retried endlessly |
| Provisioned throttling | Restrict capacity in permitted test env | Backoff/jitter without busy loops |
| Hot partition | Heavy writes sharing PK pattern | Observes unprocessed/latency; rate limiter eases pressure |
| Retry exhaustion | `maxAttempts=3` | Never reports COMPLETED |
| Client canceled | Thread interrupt/worker shutdown | Pending preserved; controlled stop |
| Post-send timeout | Drop response after service processed write | UNKNOWN; never assumes entire request unwritten |
| Concurrent Put overwrite | Writer B updates after A | Highlights A's retry risk; switches to conditional write if needed |
| Recreated key Delete | Delete A, writer recreates, retry Delete | Evaluates unsafe replay idempotency |
| ConsistentRead | Get with consistentRead true | Retries preserve read spec without reverting to default |
| Mutating data across attempts | Product changes between retries | Never claims multi-item snapshot |
| SDK + app retries | SDK retries throttles, app retries subsets | Total attempts/deadline stay within budget |
| Recovery after JVM crash | Persist pending durably then restart worker | No lost jobs; idempotent recovery |
| Multi-store workflow | Partial DynamoDB write, Redis publish | Never emits false "completed" event |

### 18.1. Mandatory Unit Test: Retrying Exact Subset

```text
Given:
  input writes = [A, B, C, D, E]
  attempt1 response unprocessed = [B, E]
  attempt2 response unprocessed = [E]
  attempt3 response unprocessed = []

When:
  writeChunk() runs

Then:
  request1 = [A, B, C, D, E]
  request2 = [B, E]
  request3 = [E]
  attempts = 3
  completed = true
  A/C/D are not resent in attempt 2
  B is not resent in attempt 3
```

For unconditional writes, this test proves the **algorithm** and avoids redundant retries, though it does not prove business idempotency across concurrent writers.

### 18.2. Mandatory Unit Test: Unread Key Differs from Non-Existent Key

```text
Given:
  Request keys = [A, B, C]
  Attempt1:
     Responses = [Item A]
     UnprocessedKeys = [Key C]
  Attempt2:
     Responses = []
     UnprocessedKeys = []

Then:
  A = FOUND
  B = NOT_FOUND
  C = NOT_FOUND after Attempt2 processed C
  C is never reported missing between Attempt1 and Attempt2
```

### 18.3. Fault Injection and Side-Effect Verification

In an authorized staging environment, use a network proxy to drop the response after DynamoDB executes `BatchWriteItem`; introduce a newer concurrent update before the worker retries. Expect the system to detect **UNKNOWN** and prevent stale records from overwriting newer records where business rules require CAS. Never run destructive tests on production tables.

## 19. Monitoring and Alerting

| Application Metric | Meaning | Alert Condition |
| --- | --- | --- |
| `dynamodb_batch_calls_total` | API calls issued | Spike relative to ingress |
| `dynamodb_batch_items_requested` | Operations/keys requested | Mismatch with chunked source count |
| `dynamodb_batch_items_processed` | Operations confirmed processed from responses | Sustained drop below demand |
| `dynamodb_batch_unprocessed_count` | Requests remaining after each call | Continuous rise / hot partition |
| `dynamodb_batch_get_missing_count` | Keys read with no item | Drift against source of truth |
| `dynamodb_batch_retry_attempts` | Application-layer retries | Retry storm / budget breach |
| `dynamodb_sdk_retry_attempts` | SDK-layer retries if observable | Multi-layer retry stacking |
| `dynamodb_batch_unknown_outcomes` | Unverified timeouts/connection errors | Reconciliation required |
| `dynamodb_batch_pending_age` | Age of batch items awaiting retry | Breaches job SLO |
| `dynamodb_batch_deadletter_total` | Terminal/quarantined errors | Abnormal upward trend |
| `dynamodb_batch_latency_p95_p99` | API/processing latency | Exceeds target or rises from throttling |
| `dynamodb_read_write_capacity` | Consumed capacity and throttling | Approaching limits / hot partitions |
| `dynamodb_inflight_batches` | Concurrent batch calls | Exceeds configured concurrency cap |
| `import_job_completion_ratio` | Batches/items completed per policy | Jobs stuck in PARTIAL/UNKNOWN |

Metric names in this table are **suggested application-level logical metrics**, not assertions that every name exists built into CloudWatch. Avoid raw primary keys, tenant IDs, or user IDs in high-cardinality metric labels; protect PII and AWS credentials in logs.

### 19.1. A Useful Log Record

```text
jobId=job-42
table=ProductCatalog
batchId=batch-003
attempt=2
requested=5
processed=3
unprocessed=2
elapsedMs=...
throttlingCategory=...
outcome=PARTIAL
nextRetryAt=...
```

Never log full item payloads, access keys, or customer PII. Include safe correlation IDs per policy, and isolate sensitive exception details to restricted-access logs.

## 20. Common Mistakes

1. **Checking only HTTP 200 and reporting success.** Always inspect `UnprocessedItems`/`UnprocessedKeys`.
2. **Retrying the full batch after a partial response.** Resends completed writes unnecessarily and risks overwrites.
3. **Busy loops with no backoff.** Amplifies throttling.
4. **Fixed delays without jitter across many workers.** Causes synchronized retry storms.
5. **Enforcing only `maxAttempts` without deadlines.** Total duration can breach SLAs.
6. **Using backoff without global concurrency control.** Underlying load remains unchecked.
7. **Confusing `UnprocessedKeys` with missing records.** Falsely reports NOT_FOUND before reading.
8. **Relying on BatchGet response order.** Corrupts key-to-data mapping.
9. **Dropping `ConsistentRead`/`ProjectionExpression` on retries.** Silently changes read semantics.
10. **Using BatchGet to query a GSI.** The API reads only by specified base primary keys.
11. **Assuming BatchWriteItem supports conditions or updates.** It only accepts Puts/Deletes.
12. **Thinking batch writes are atomic all-or-nothing.** Partial success is normal behavior.
13. **Treating same-payload Puts as strictly idempotent.** Concurrent writers can be overwritten and downstream events refired.
14. **Treating repeated Deletes as always safe.** Recreated keys can be deleted unexpectedly.
15. **Retrying every timeout as definitely unwritten.** Outcomes may be UNKNOWN.
16. **Ignoring SDK internal retries.** Network calls can multiply exponentially.
17. **Allowing duplicate keys inside one batch.** Triggers validation rejections.
18. **Ignoring request/response byte limits.** Triggers rejections or forced partial reads.
19. **Ignoring hot partitions/GSI throttling.** Raising attempts won't cure localized bottlenecks.
20. **Losing pending state on JVM crash.** Partial results need durable state/recovery.
21. **Publishing "ImportDone" before all items complete.** Multi-store workflows are not atomic.
22. **Not testing partial, missing, and unknown separately.** Happy paths never prove resilience.

## 21. Hands-on Exercises

**Context:** A Java service imports `ProductCatalog` into DynamoDB, stores orders in MongoDB, caches in Redis, and emits events for Cassandra/Neo4j projections. One import holds 1,000 products; some writes hit throttling while other services concurrently modify certain products.

### Exercise A — Classifying Responses

Given these responses:

```text
BatchWriteItem:
  input = [A, B, C, D, E]
  unprocessed = [B, E]

BatchGetItem:
  input = [A, B, C, D]
  responses = [Item C, Item A]
  unprocessed = [Key D]
```

State the exact **processed, unprocessed, found, and missing** sets. Specify which keys the next call must send and why responses cannot be matched by index.

### Exercise B — Java SDK v2 Implementation

Implement multi-table `writeChunk` and `readChunk`:

- Validate limits of 25 writes / 100 gets and estimated payload byte caps.
- Chunk large inputs and catch duplicate primary keys within a batch.
- Retry only the subset returned by the response.
- Apply exponential backoff + full jitter, overall deadline, and bounded concurrency.
- Persist pending items durably when attempts run out.
- For reads, return `Map<table, Map<CompositeKey, Result>>` without dropping table names.
- Separate `NOT_FOUND` from `PENDING` and `UNKNOWN`.
- Never block event-loop threads with `Thread.sleep` in async implementations.

### Exercise C — Idempotency and Conflicts

Writer A sends Put for `PRODUCT#101 version=7` and times out; writer B updates `version=8`. Explain:

1. What is the risk of retrying BatchWrite Put version=7?
2. Why does an `UnprocessedItems` response differ from a timeout without a response?
3. Which conditional `PutItem`/`UpdateItem` should you switch to?
4. How should Operation ID and `sourceVersion` be stored and reconciled?
5. When is retrying a Delete also unsafe?

### Exercise D — Controlling Throughput

40 workers each send batches of 25 writes to an on-demand table. `UnprocessedItems` jumps from 1% to 30%. Design a policy specifying:

```text
maxConcurrentBatches
perTableRateLimit
baseDelayMs
maxDelayMs
maxAttempts
overallDeadline
pendingQueueCapacity
alertThreshold
```

Explain why raising attempts alone will not increase throughput under a hot partition. Propose metrics to decide whether to throttle concurrency or redesign partition keys.

### Exercise E — Multi-Store Integration

An import writes 980/1,000 items to DynamoDB with 20 still pending. Java is about to publish `CatalogImportCompleted` to Redis Streams.

- Why must completion not be published yet?
- If MongoDB is authoritative, where should outboxes and reconciliation live?
- If the worker crashes after writing 980 items, what state must be persisted?
- If publishing times out after emitting, how do consumers use event IDs and versions to avoid duplicate effects?
- What evidence justifies moving from PARTIAL to COMPLETED?

**Grading criteria:** learners must not only invoke `BatchWriteItem`/`BatchGetItem`, but also properly handle **partial responses, subset retries, deadlines/backoff, `NOT_FOUND` vs `PENDING`, idempotency, and cross-store transaction boundaries**.

## 22. Pre-Deployment Checklist for DynamoDB Batches

- [ ] Confirmed whether request requires `BatchWriteItem` or `BatchGetItem`, not Query/Scan/transaction.
- [ ] Chunked requests within operation/key and byte limits; validated against duplicate primary keys.
- [ ] `BatchWriteItem` uses only Put/Delete without assuming Update or `ConditionExpression` support.
- [ ] `BatchGetItem` reads by primary key, never querying a GSI.
- [ ] Every response checks `UnprocessedItems`/`UnprocessedKeys`.
- [ ] Never reports COMPLETED while pending items remain, even on HTTP 200.
- [ ] Retries **only the subset confirmed unprocessed** by the response; never resends full input.
- [ ] For Gets, accumulates returned items across attempts and correlates by PK/SK, never order.
- [ ] Distinguishes `NOT_FOUND`, `PENDING`, `PARTIAL`, `UNKNOWN`, and terminal failures.
- [ ] BatchGet retries preserve `ConsistentRead`/`ProjectionExpression`/read options.
- [ ] Configured exponential backoff + jitter, attempt caps, elapsed deadline, and cancellation.
- [ ] Enforced global concurrency/rate limiting to avoid hot partitions and retry storms.
- [ ] Accounted for SDK retry strategies potentially retrying an API call before returning.
- [ ] Never treats write timeouts as proof zero operations executed.
- [ ] Evaluated replay/overwrite semantics of Puts and Deletes under concurrent writers.
- [ ] Switched to conditional `PutItem`/`UpdateItem`/`TransactWriteItems` where CAS/uniqueness is required.
- [ ] Persisted `jobId`/`operationId` and pending items durably for crash recovery.
- [ ] Built idempotent downstream consumers/outboxes or reconciliation for multi-store effects.
- [ ] Monitoring partial ratio, unprocessed age, SDK/app retries, consumed capacity, throttling, and p95/p99.
- [ ] Redacted PII payloads, sensitive primary keys, and AWS credentials from metrics/logs.
- [ ] Tested multi-round partial responses, timeouts, hot keys, validation failures, missing keys, and concurrency.
- [ ] Verified limits and SDK behaviors against actual Region, table mode, and library version.

**Completion criteria:** Whenever DynamoDB returns a partially processed batch, Java must **(1)** retain confirmation of processed items, **(2)** retry only `UnprocessedItems` or `UnprocessedKeys` with jittered backoff and deadlines, **(3)** distinguish unread keys from absent items, **(4)** prevent data corruption when Puts/Deletes resend after timeouts or concurrent updates, and **(5)** persist PARTIAL/UNKNOWN states for recovery rather than reporting false success. Calling a batch API successfully is only step one; **correctness comes from per-operation tracking, retry budgets, and clear business boundaries**.
