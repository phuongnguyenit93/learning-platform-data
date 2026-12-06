# Batch Operations vs. Multi-Item Transactions

A Java service processes orders in DynamoDB. When a user confirms an order, the program wants to update `Order` from `CREATED` to `CONFIRMED` and insert an `OutboxEvent` so a worker can send notifications. The team packs both `PutRequest` operations into `BatchWriteItem`, assuming "batch" means **either both writes succeed, or neither does**. When part of the batch gets throttled, DynamoDB can apply one write and return the other in `UnprocessedItems`. The order changes state while the event is never saved: the business invariant is broken.

**Batches and transactions solve two different needs.** Batches reduce request count and group independent operations; transactions guarantee atomicity for a set of business-related items within DynamoDB's supported scope. Both require handling retries, throughput, and timeouts, yet interpreting success and failure differs sharply.

This lesson belongs to the **DynamoDB** chapter in module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. The module explores Java accessing NoSQL stores—document, key–value, wide-column, and graph—practicing with MongoDB, Redis, Cassandra, and Neo4j while evaluating data models, queries/indexes, consistency, transactions, scaling, and error handling. DynamoDB provides a complementary example of a managed key–value/document database: also NoSQL, yet **the guarantees of `BatchWriteItem` and `TransactWriteItems` cannot be guessed from API names or from batch experience in other systems**.

After this lesson, learners will be able to:

- Distinguish `BatchWriteItem`, `BatchGetItem`, `TransactWriteItems`, `TransactGetItems`, and conditional **single-item updates**.
- Explain why `UnprocessedItems`/`UnprocessedKeys` are valid partial batch outcomes and how to retry **only the unprocessed subset** with backoff.
- State limits on item counts, sizes, tables/Regions, and operation restrictions per current AWS/SDK documentation.
- Use AWS SDK for Java 2.x to batch import/read and commit `Order + OutboxEvent` inside one DynamoDB transaction.
- Understand conditional expressions, versions, idempotency tokens, unknown-outcome timeouts, transaction rollbacks, and cross-Region/cross-store limits.
- Design concurrency/throttling/failover tests, observe capacity, and decide when batches outperform transactions.

## 1. Decision Map: Batches for Throughput, Transactions for Invariants

| DynamoDB API | Primary Operation | Atomicity | Key Response | Best Fit |
| --- | --- | --- | --- | --- |
| `GetItem` | Read **one** item by primary key | Single item read per supported consistency mode | Item present or absent, error | Key lookup |
| `PutItem` / `UpdateItem` / `DeleteItem` | Write **one** item, optionally conditional | Atomic at single-item level | Success, conditional failure, error | Single-item state transition |
| `BatchGetItem` | Read multiple items by key, possibly across tables | **Does not create a shared transactional snapshot** | `Responses`, `UnprocessedKeys` | Fetching multiple independent items |
| `BatchWriteItem` | Multiple `PutRequest` / `DeleteRequest` | **Each write is item-atomic; whole batch is not atomic** | `UnprocessedItems` and request errors | Independent seeding/import/cache projections |
| `TransactGetItems` | Read a set of items by primary key | Atomically reads multiple items within supported transaction scope | Ordered result list or transaction failure | Consistent multi-item state read |
| `TransactWriteItems` | Group `Put`/`Update`/`Delete`/`ConditionCheck` | **All-or-nothing** within DynamoDB transaction scope | Committed or transaction canceled/failed | State transition with outbox, multi-item invariant enforcement |

**No single option fits every request.** If only `Order.version` and `Order.status` change on **the same item**, conditional `UpdateItem` usually suffices. If `Order` and an event in another item must **commit together**, consider `TransactWriteItems`. If importing 20 independent events that allow partial progress, `BatchWriteItem` may fit better.

### Four Design Questions Before Choosing

1. **Do the items depend on each other?** If one changes without the other, is business state broken?
2. **Are write conditions needed?** For example, write only when `status=CREATED` and `version=4`, or insert event only if absent.
3. **If the client times out, can the effect repeat?** Is there a stable `operationId`, unique key, or reconciliation path?
4. **Where do the items live?** Are they in the same supported DynamoDB account/Region, or in MongoDB, Redis, Cassandra, Neo4j, or another Region?

A batch never becomes a transaction just by "sending in one request". Nor do DynamoDB transactions automatically extend to systems outside DynamoDB.

## 2. `BatchWriteItem`: Multiple Puts/Deletes, Potentially Partial Results

`BatchWriteItem` bundles `PutRequest` and `DeleteRequest` operations across multiple items, spanning one or more tables within API limits. It is useful for **bulk seeding, imports, building read models**, and items that can apply independently.

Under common API limits: **up to 25 write requests per call** and **up to 16 MB request payload**. DynamoDB's per-item size limit is typically **400 KB**; item payloads in JSON requests can exceed stored representation size due to encoding. Limits can change across AWS versions/services; verify current quotas/docs before deployment.

`BatchWriteItem` **does not** support:

- `UpdateItem`: batch writes allow only Put or Delete.
- `ConditionExpression`/per-item version checks on batch Puts/Deletes.
- Writing twice to **the same item** in one batch (e.g., Put and Delete on the same primary key).
- Rolling back the entire batch just because some items were throttled or unprocessed.
- Transactions spanning AWS Regions, DynamoDB Global Tables Regions, or external stores.

### A Successful Response Does Not Mean "25 Items Written"

Suppose a request contains:

```text
BatchWriteItem:
  Put Orders[PK=T-1, SK=O-17]
  Put Orders[PK=T-1, SK=O-18]
  Put Orders[PK=T-1, SK=O-19]
  Put Orders[PK=T-1, SK=O-20]
```

The server can respond HTTP success with:

```json
{
  "UnprocessedItems": {
    "Orders": [
      {
        "PutRequest": {
          "Item": {
            "PK": { "S": "T-1" },
            "SK": { "S": "O-19" }
          }
        }
      },
      {
        "PutRequest": {
          "Item": {
            "PK": { "S": "T-1" },
            "SK": { "S": "O-20" }
          }
        }
      }
    ]
  }
}
```

This JSON is a **simplified illustration** of the `UnprocessedItems` structure, not a full production order payload. Proper conclusion: operations listed in `UnprocessedItems` **were not processed in that attempt**, and the application must retry them. Operations already processed are not rolled back simply because others remain.

Never check only HTTP status or absence of Java exceptions and mark an import complete. Inspect `unprocessedItems()` until empty or retry budget expires.

### `PutRequest` Is Not a Patch

A `PutRequest` replaces an existing item at that key. If a replay job sends an older item, it can overwrite a newer version updated by another writer. `BatchWriteItem` has no conditional expression to reject stale writes. When `version = expectedVersion` or `attribute_not_exists(PK)` is required, use conditional `PutItem`/`UpdateItem` or `TransactWriteItems`.

**Safe retry design depends on data semantics.** Resending the same Put payload appears idempotent without concurrent writers, yet becomes unsafe once another actor bumps the item's version between attempts.

## 3. Java SDK 2.x: Batch Write and Retrying `UnprocessedItems`

AWS SDK for Java 2.x provides `DynamoDbClient` and immutable models such as `BatchWriteItemRequest`, `PutRequest`, and `WriteRequest`. Configure the client centrally with Region, credential provider, timeouts, and retry policy; **never create a new client per item**.

Attribute helper:

```java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

public final class Attr {
    private Attr() {}

    public static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    public static AttributeValue n(long value) {
        return AttributeValue.builder()
            .n(Long.toString(value))
            .build();
    }
}
```

Example importing two test rows:

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.PutRequest;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

public final class BatchOrderImporter {
    private final DynamoDbClient dynamo;

    public BatchOrderImporter(DynamoDbClient dynamo) {
        this.dynamo = dynamo;
    }

    public void importTwoRows() throws InterruptedException {
        List<WriteRequest> writes = List.of(
            putOrder("T-1", "O-17", "CREATED"),
            putOrder("T-1", "O-18", "CREATED")
        );
        Map<String, List<WriteRequest>> pending =
            Map.of("Orders", writes);

        int attempt = 0;
        final int maxAttempts = 8;

        while (!pending.isEmpty() && attempt < maxAttempts) {
            attempt++;
            BatchWriteItemResponse response = dynamo.batchWriteItem(
                BatchWriteItemRequest.builder()
                    .requestItems(pending)
                    .build()
            );

            // Resend only what the server reported unprocessed.
            pending = response.unprocessedItems();

            if (!pending.isEmpty() && attempt < maxAttempts) {
                long capMs = Math.min(2000L, 100L << (attempt - 1));
                long jitterMs = ThreadLocalRandom.current()
                    .nextLong(capMs + 1);
                Thread.sleep(jitterMs);
            }
        }

        if (!pending.isEmpty()) {
            throw new IllegalStateException(
                "Batch still has unprocessed writes: " +
                pending.values().stream().mapToInt(List::size).sum());
        }
    }

    private static WriteRequest putOrder(
            String tenant, String orderId, String status) {
        return WriteRequest.builder()
            .putRequest(PutRequest.builder()
                .item(Map.of(
                    "PK", Attr.s("TENANT#" + tenant),
                    "SK", Attr.s("ORDER#" + orderId),
                    "status", Attr.s(status)
                ))
                .build())
            .build();
    }
}
```

Here `Attr` is the helper declared in the previous block; examples share appropriate package/imports in a project. `Orders` assumes a composite primary key `PK` (partition key) and `SK` (sort key). The code illustrates the happy path for responses containing `UnprocessedItems`, not a full production import pipeline.

**Distinguish two situations:**

- If the service returns a response with `UnprocessedItems`, we **know exactly which requests need retrying**.
- On connection drop/timeout **with no response**, the client cannot always know which subset of the batch applied. Retrying the whole batch can overwrite newer updates; reconcile by business key/version or ensure writes are idempotent.

Production code also needs an overall deadline, cancellation, chunk-size/parallelism limits, awareness of configured SDK retries, reporting of unprocessable items, and job resumability. `InterruptedException` must preserve cancellation semantics; never swallow interrupts and keep sending batches.

### Why Is Retrying All 25 Items Wrong After an `UnprocessedItems` Response?

If 23 writes succeeded and only 2 remained unprocessed, resending all 25 wastes load, can overwrite any of the 23 already modified by another actor, and worsens hot partitions. Retry **only the unprocessed subset**, with jittered backoff; once retry budget runs out, persist pending items to job state and report incomplete status.

## 4. `BatchGetItem`: Bundled Reads Without a Multi-Item Snapshot

`BatchGetItem` retrieves **up to 100 items** by primary key per request and up to **16 MB of returned data** per common API limits. It can read across multiple tables in one request, returns items in **no guaranteed key order**, and can report `UnprocessedKeys` when exceeding capacity/size or hitting execution limits.

Never use `BatchGetItem` to promise that `Order`, `Inventory`, and `Payment` were read at **the same transactional snapshot**. Each item is read per configured consistency mode, yet the combined response does not form an isolated transaction.

### Illustrative Request and Response

```json
{
  "RequestItems": {
    "Orders": {
      "Keys": [
        { "PK": { "S": "TENANT#T-1" }, "SK": { "S": "ORDER#O-17" } },
        { "PK": { "S": "TENANT#T-1" }, "SK": { "S": "ORDER#O-18" } }
      ],
      "ConsistentRead": true
    }
  }
}
```

`ConsistentRead=true` requests strong consistency for table reads as supported, yet **does not** create a shared atomic snapshot across all items, nor make a GSI read strongly consistent. BatchGet reads by **table primary key**, not arbitrary GSI/filter queries.

### Java SDK 2.x Batch Get

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.KeysAndAttributes;

public final class BatchOrderReader {
    private final DynamoDbClient dynamo;

    public BatchOrderReader(DynamoDbClient dynamo) {
        this.dynamo = dynamo;
    }

    public List<Map<String, AttributeValue>> readTwo()
            throws InterruptedException {
        List<Map<String, AttributeValue>> keys = List.of(
            key("T-1", "O-17"),
            key("T-1", "O-18")
        );

        Map<String, KeysAndAttributes> pending = Map.of(
            "Orders",
            KeysAndAttributes.builder()
                .keys(keys)
                .consistentRead(true)
                .build()
        );

        List<Map<String, AttributeValue>> found =
            new ArrayList<>();

        int attempt = 0;
        while (!pending.isEmpty() && attempt < 8) {
            attempt++;
            BatchGetItemResponse response = dynamo.batchGetItem(
                BatchGetItemRequest.builder()
                    .requestItems(pending)
                    .build());

            found.addAll(response.responses()
                .getOrDefault("Orders", List.of()));

            pending = response.unprocessedKeys();

            if (!pending.isEmpty() && attempt < 8) {
                Thread.sleep(Math.min(2000L, 50L * attempt * attempt));
            }
        }

        if (!pending.isEmpty()) {
            throw new IllegalStateException(
                "Some batch-get keys remain unprocessed");
        }

        // Must map results by PK/SK; response order is not guaranteed.
        return List.copyOf(found);
    }

    private static Map<String, AttributeValue> key(
            String tenant, String orderId) {
        return Map.of(
            "PK", Attr.s("TENANT#" + tenant),
            "SK", Attr.s("ORDER#" + orderId)
        );
    }
}
```

This example reads two keys; production code needs concurrency caps, jittered backoff, total byte guards, and primary-key mapping. Crucially: **absent items are omitted** even when their keys were processed. Never equate "missing from `Responses`" with "still in `UnprocessedKeys`". Only after pending is empty can you classify truly missing keys.

### What If 100 Items Were Requested and Only 95 Returned?

Separate at least three causes:

- **Some items do not exist**: keys were processed and no record existed.
- **`UnprocessedKeys` present**: remaining keys must be retried.
- **Connection failed before response**: insufficient evidence about the result set; retry the read within deadline.

Furthermore, data can change between BatchGet retry attempts: it **does not** promise a point-in-time snapshot. When an atomic multi-item read is required, see `TransactGetItems`.

## 5. Multi-Item Transactions: `TransactWriteItems` and `TransactGetItems`

DynamoDB provides dedicated transaction APIs:

- `TransactWriteItems`: coordinates `Put`, `Update`, `Delete`, and `ConditionCheck`, **all-or-nothing** within a DynamoDB-supported transaction.
- `TransactGetItems`: atomically reads a set of items by key when consistent state across multiple items is required.

Commonly documented service limits per transaction are **up to 100 distinct items** and **total data size of items not exceeding 4 MB**. Operations stay within supported DynamoDB **same AWS account and Region** scope; transactions do not span global-table Regions or external stores. Always verify quotas/semantics for your deployed service and SDK version.

### Which Action Types Does `TransactWriteItems` Support?

| Action | Purpose | Example |
| --- | --- | --- |
| `Put` | Create/replace an item, optionally conditional | Insert `OutboxEvent` only if key absent |
| `Update` | Modify an item, optionally conditional | Order CREATED → CONFIRMED with matching version |
| `Delete` | Delete an item, optionally conditional | Delete a reservation marker by status |
| `ConditionCheck` | Verify an item without mutating it | Require a permission/quota record to satisfy a condition |

**Do not** target the same item with multiple actions inside **the same transaction**, such as a separate `ConditionCheck` and `Update` on the same primary key. To "check and mutate that item", put `ConditionExpression` **directly on the `Update`/`Put`/`Delete` action**.

### What Invariant Does a Transaction Protect?

Suppose business rules require:

> If Order transitions to CONFIRMED, an OutboxEvent with the corresponding operation ID must exist; if status/version preconditions fail, neither item may be written.

When `Order` and `OutboxEvent` live in **two DynamoDB items**, `TransactWriteItems` ensures both mutations commit together or the transaction cancels. `BatchWriteItem` offers no such guarantee.

When changes touch only **one item**, prefer conditional `UpdateItem` over a transaction. Adding multi-item transactions cannot repair flawed domain modeling or missing application idempotency.

## 6. Safe State Transition: Conditional Update + Outbox Put

Suppose both `Orders` and `Outbox` tables use composite `PK`/`SK`:

```text
Orders
  PK = TENANT#T-1
  SK = ORDER#O-17
  status = CREATED
  version = 4

Outbox
  PK = TENANT#T-1
  SK = EVENT#evt-9001
  type = ORDER_CONFIRMED
  orderId = O-17
  aggregateVersion = 5
```

Write both items in the same DynamoDB transaction:

```text
TransactWriteItems
  1) UPDATE Orders[T-1, O-17]
     Condition: status=CREATED AND version=4 AND item exists
     Set: status=CONFIRMED, version=5

  2) PUT Outbox[T-1, evt-9001]
     Condition: event item does not already exist

COMMIT:
  both Order and Event take effect

CANCEL:
  neither write in the transaction commits
```

**Never promise the event reached the message broker the moment the transaction commits.** Outbox is a durable DynamoDB item per DynamoDB policies; a separate publisher reads and sends it. If the publisher crashes after sending yet before marking sent, the message can be redelivered. Consumers still need `eventId`/idempotency.

Also avoid naming an event `ORDER_PAID` if the payment gateway has **not yet confirmed payment**. Transactions guarantee data consistency inside DynamoDB, not external payment gateway side effects.

## 7. Java SDK 2.x: `TransactWriteItems` with Versioning and Idempotency Token

The example below implements a complete use case updating Order + inserting Outbox in a transaction. Tenant is verified by the backend; `operationId` comes from request idempotency and is reused when the client retries **the same payload**.

```java
import java.util.Map;
import java.util.Objects;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.Put;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItem;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItemsRequest;
import software.amazon.awssdk.services.dynamodb.model.Update;

public final class ConfirmOrderTransaction {
    private final DynamoDbClient dynamo;

    public ConfirmOrderTransaction(DynamoDbClient dynamo) {
        this.dynamo = Objects.requireNonNull(dynamo);
    }

    public void confirm(
            String authorizedTenant,
            String orderId,
            long expectedVersion,
            String operationId) {

        requireText(authorizedTenant, "tenant");
        requireText(orderId, "orderId");
        requireText(operationId, "operationId");

        Update update = Update.builder()
            .tableName("Orders")
            .key(Map.of(
                "PK", Attr.s("TENANT#" + authorizedTenant),
                "SK", Attr.s("ORDER#" + orderId)
            ))
            .updateExpression(
                "SET #st = :confirmed, #ver = #ver + :one")
            .conditionExpression(
                "attribute_exists(PK) " +
                "AND #st = :created AND #ver = :expected")
            .expressionAttributeNames(Map.of(
                "#st", "status",
                "#ver", "version"
            ))
            .expressionAttributeValues(Map.of(
                ":confirmed", Attr.s("CONFIRMED"),
                ":created", Attr.s("CREATED"),
                ":expected", Attr.n(expectedVersion),
                ":one", Attr.n(1L)
            ))
            .build();

        Put outbox = Put.builder()
            .tableName("Outbox")
            .item(Map.of(
                "PK", Attr.s("TENANT#" + authorizedTenant),
                "SK", Attr.s("EVENT#" + operationId),
                "type", Attr.s("ORDER_CONFIRMED"),
                "orderId", Attr.s(orderId),
                "aggregateVersion", Attr.n(expectedVersion + 1)
            ))
            .conditionExpression("attribute_not_exists(PK)")
            .build();

        dynamo.transactWriteItems(
            TransactWriteItemsRequest.builder()
                .transactItems(
                    TransactWriteItem.builder().update(update).build(),
                    TransactWriteItem.builder().put(outbox).build()
                )
                .clientRequestToken(operationId)
                .build()
        );
    }

    private static void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
```

`Attr.s(...)` and `Attr.n(...)` are helpers from section 3. The example targets two **distinct items** in two tables within the same account/Region. It assumes tables/keys/indexes exist, IAM permissions match, and the DynamoDB client is configured properly.

### Protections Already Provided

- `ConditionExpression` on Update requires Order exists, equals `CREATED`, and matches `expectedVersion`.
- `#ver = #ver + :one` increments version **inside the Update**, avoiding lost updates from `GetItem` then `PutItem`.
- `Outbox` uses key `(PK,SK)` bound to `operationId`; conditional Put blocks creating duplicate markers at that key.
- `TransactWriteItems` requires both mutations or neither in **that transaction attempt** to commit per server semantics.
- `clientRequestToken` gives the transaction request identity so DynamoDB's idempotency mechanism operates **within the supported window**.

### Gaps to Add in Production

- **Never** accept the same operation ID with a different payload. Persist `payloadHash`/normalized request, user/tenant, and business state, verifying on readback.
- `clientRequestToken` has length limits and a **bounded `TransactWriteItems` idempotency window**; AWS documentation typically specifies **10 minutes** after initial request completion. Verify exact rules for your service version. Past that window, the token does not replace a durable ledger.
- If `operationId` is too long or contains characters invalid for client tokens, derive a short **stable** token (e.g., deterministic UUID) and map it back to the original operation ID.
- After a timeout, the transaction **may have committed** without Java receiving the response. Never infer rollback from an exception alone.
- `expectedVersion + 1` must guard against `long` overflow; validate domain bounds. Classify wrong-typed or absent version data accurately.
- `conditionExpression("attribute_not_exists(PK)")` evaluates on the **item sharing the full primary key** in Outbox; it does not mean a tenant can have only one event across partition `PK`.
- If DynamoDB is authoritative for Order, clarify read/consistency policies; if Order actually resides in MongoDB, this **is not** a transaction spanning MongoDB.

### Cancellations and Conditional Failures

When `status/version` conditions fail or the event key exists, the transaction cancels with `TransactionCanceledException` and cancellation reasons. Never return one generic business error for every cancellation: causes can include **unmet conditions**, concurrent conflicts, capacity/throttling, or other errors. Classify based on SDK-provided details/exceptions, tenant-scoped readbacks when needed, and suitable retry policies.

## 8. `TransactGetItems`: Consistent Multi-Item Reads, Not Higher-Throughput `BatchGet`

When simultaneously inspecting Order, PaymentMarker, and InventoryReservation across multiple items, three `GetItem` calls or one `BatchGetItem` can observe states from different timestamps. `TransactGetItems` atomically reads items within supported bounds.

Java SDK 2.x example:

```java
import java.util.List;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.Get;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItem;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItemsRequest;
import software.amazon.awssdk.services.dynamodb.model.TransactGetItemsResponse;

public final class OrderAndEventSnapshot {
    private final DynamoDbClient dynamo;

    public OrderAndEventSnapshot(DynamoDbClient dynamo) {
        this.dynamo = dynamo;
    }

    public TransactGetItemsResponse read(
            String tenant, String orderId, String eventId) {

        Get order = Get.builder()
            .tableName("Orders")
            .key(Map.of(
                "PK", Attr.s("TENANT#" + tenant),
                "SK", Attr.s("ORDER#" + orderId)
            ))
            .build();

        Get event = Get.builder()
            .tableName("Outbox")
            .key(Map.of(
                "PK", Attr.s("TENANT#" + tenant),
                "SK", Attr.s("EVENT#" + eventId)
            ))
            .build();

        return dynamo.transactGetItems(
            TransactGetItemsRequest.builder()
                .transactItems(
                    TransactGetItem.builder().get(order).build(),
                    TransactGetItem.builder().get(event).build()
                )
                .build()
        );
    }
}
```

Results arrive in the requested order; any position may omit an item if its key does not exist. Callers must check item maps rather than assuming `responses().get(0)` always contains `status`. This code returns raw responses to illustrate the API; production should map immediately to type-checked DTOs rather than caching large `TransactGetItemsResponse` objects.

**Distinguish:**

- `BatchGetItem` suits independent multi-key lookups and requires retrying `UnprocessedKeys`.
- `TransactGetItems` suits items that must be read atomically; it is not a conditional query API, does not query GSIs arbitrarily, and does not replace `Query`/`Scan`.
- Transactional reads carry item/size limits and higher capacity/latency costs than regular reads. When only one Order by key is needed, a strongly consistent `GetItem` is simpler.

When multiple writers mutate state concurrently with reads, decide which **invariants** genuinely require a multi-item snapshot. Never use transactional reads just to keep all dashboard screens "latest"; external projections still have their own lag.

## 9. Sometimes One Conditional `UpdateItem` Suffices

For an Order item storing `status` and `version` together, DynamoDB can protect state transitions with **a single conditional `UpdateItem`**.

```text
UpdateItem Orders[PK=TENANT#T-1,SK=ORDER#O-17]
  UpdateExpression:
    SET #status = :confirmed,
        #version = #version + :one

  ConditionExpression:
    attribute_exists(PK)
    AND #status = :created
    AND #version = :expected
```

If two writers both send `expectedVersion=4`, only the writer whose condition still holds at write time succeeds. The other receives a conditional failure and must re-read before deciding whether to retry per business rules. This is an atomic write **on one item**, requiring no two-item transaction.

### When Are Multiple Items Truly Needed?

- An `Order` changes status and a new `OutboxEvent` must appear together.
- A reservation updates `Inventory` and writes a `Reservation` in another item under the invariant "never reserve beyond stock".
- An ownership transfer updates linked items within one boundary per defined conditions.
- A use case must verify item A's state and atomically update item B; use `ConditionCheck` on A and `Update` on B **if the two items differ**.

If an aggregate fits cleanly inside **one item** without breaching size/hot-key limits while serving reads, that model reduces coordination overhead. Still, never cram unbounded history into a 400 KB item just to dodge transactions; partition/sort keys and access patterns still matter.

## 10. Atomicity Does Not Mean "Every Java Call Knows the Outcome"

One of the most dangerous scenarios occurs when the server commits while the client times out.

```text
T0  Java sends TransactWriteItems(token=op-9001)
T1  DynamoDB checks conditions and commits Order + Outbox
T2  Commit response fails to reach Java
T3  Java observes client timeout / connection error
T4  API must decide whether to retry or return unknown status
```

**A client exception is not a "negative commit receipt".** Failures can happen before reaching the service, during execution, or after commit while returning the response. A generic exception never proves the transaction had no effect.

### Idempotency Window and Durable Idempotency

DynamoDB provides `ClientRequestToken` on `TransactWriteItems` to help safely replay **the same transaction with identical parameters** within the supported window. Reusing the token with different parameters raises `IdempotentParameterMismatch`. Still, applications need a **durable operation record**:

```text
OperationId: op-9001
Tenant: T-1
OrderId: O-17
ExpectedVersion: 4
PayloadHash: sha256(normalizedRequest)
BusinessOutcome: CONFIRMED
EventId: evt-9001
```

An `Outbox` marker uniquely keyed by `eventId` can serve as commit proof from the same transaction, provided no other write path creates that marker. After a timeout, read the marker and compare **tenant + operationId + payloadHash**:

- Marker exists, payload matches, Order version/status aligns → confirm `ALREADY_APPLIED` or return prior result.
- Marker exists, payload differs → `IDEMPOTENCY_CONFLICT`, never report success.
- Marker absent on the chosen read path → insufficient to conclude "transaction rolled back" immediately if in-flight/replication/routing applies; retry/reconcile up to deadline per protocol.
- Order is `CONFIRMED`, yet marker does not match this operation ID → another operation transitioned it; do not claim success for this request.

Use appropriate read consistency during reconciliation. A GSI projection can lag; query by primary key with consistent reads or transactional reads as needed rather than trusting an eventual index to declare the marker absent.

### Batch Timeouts Are Even Harder

With `BatchWriteItem` dropping connection before a response, **part of the batch may already be written**. Because batches lack a single atomic commit, applications may need to reconcile **item by item** via keys and payloads/versions—never invent a fictional operation token to confirm an entire batch.

## 11. Retries, Throttling, Capacity, and Backoff: Batch vs Transaction Recovery

| Error / Scenario | Batch API | Transaction API |
| --- | --- | --- |
| Capacity/throttling | May return `UnprocessedItems/Keys`; retry subset | Transaction normally does not commit if canceled, yet classify error/response |
| Business condition unmet | BatchWrite does not support per-item conditions | Transaction canceled; whole group does not commit per service semantics |
| Invalid item on request validation | May reject entire request by error type | May cancel entire transaction |
| Network timeout with no response | Unknown which items processed | Unknown whether commit occurred; requires token/reconciliation |
| Retry after clear response | Only Unprocessed subset | Never "retry half a transaction"; retry whole unit when safe |
| Multi-item atomicity | No | Yes within transaction scope |
| Capacity cost | Each executed/read item consumes capacity | Transactions incur higher overhead/capacity cost |
| Hot partition | Still throttles even on small batches | Still causes conflicts/throttling; transactions do not cure hot keys |

### Exponential Backoff with Jitter

Illustrative policy:

```text
attempt = 1..N
baseDelay = 100ms
capDelay = 3000ms

maxDelay = min(capDelay, baseDelay * 2^(attempt-1))
sleep random(0, maxDelay)
retry only when classification permits
```

Enforce a total `deadline` and prevent retry storms when multiple services fail together. For `UnprocessedItems`, retry only the subset. For transactions, separate **conditional business rejections** (do not retry unchanged), **transaction conflicts/throttling** (bounded retries), and **unknown commit outcomes** (token + reconciliation, never blindly creating fresh side effects).

The SDK also runs HTTP/client-layer retries. If the service, repository, and API gateway each add retries independently, total attempts **multiply**. Maintain one coordinated policy and per-layer metrics.

### Capacity Can Still Bottleneck Even on 2-Item Requests

A transaction updating a very hot Order and inserting a quiet outbox item can hit conflicts or throttling from the hot item/partition. Switching `BatchWriteItem` to `TransactWriteItems` for atomicity **does not solve** partition distribution, WCU/RCU, GSI write amplification, or contention bottlenecks. Measure P95/P99 latency, consumed capacity, throttling reasons, key distribution, and retries.

## 12. Isolation, Strongly Consistent Reads, and Global Table Limits

DynamoDB supports read modes and transaction isolation within API boundaries. Important distinctions:

- **Per-item strongly consistent `GetItem`/`BatchGetItem`** is not a multi-item transactional snapshot.
- **`TransactGetItems`** atomically reads multiple items within supported service boundaries.
- **`TransactWriteItems`** commits or cancels a set of mutations, yet a sequence of **separate `GetItem`/`Query` calls** does not automatically form a shared transactional snapshot.
- **GSIs** typically use eventual consistency; index updates and GSI reads do not replace transactional primary-key reads.
- Data replicated via **DynamoDB Global Tables** to another Region cannot automatically be assumed inside the regional transaction. Verify your Global Tables replication/consistency mode and cross-Region semantics in current docs.

### Interleaved Reads Across Two Requests

Suppose a transaction updates two items:

```text
Order.status: CREATED -> CONFIRMED
OutboxEvent: absent -> present
```

A client reading Order with `GetItem` and Outbox with `GetItem` **at two different instants** can observe states from different points when concurrent transactions interleave. If an endpoint needs a consistent pair, use `TransactGetItems` or model data/read protocols appropriately.

Conversely, if outbox is purely an internal worker mechanism, the UI usually only needs to read Order by key and needs no multi-item transactional read on every request.

### No ACID Across DynamoDB and Redis/MongoDB/Cassandra/Neo4j

`TransactWriteItems` can span multiple DynamoDB tables **within the same supported account/Region**. It **does not** span:

- Writing MongoDB orders or another MongoDB transaction.
- Updating Redis caches, rate limiters, or leases.
- Writing Cassandra history projections.
- Creating relationships in Neo4j.
- Publishing Kafka/SNS/SQS messages or calling payment gateways directly.
- Corresponding transactions in another Region.

Use outbox/Streams, publishers, idempotent consumers, versioned events, compensations, or sagas as required. A successful source transaction proves only **the source** committed; read models catch up asynchronously.

## 13. DynamoDB Streams, Outbox, and Idempotent Consumers

To update a Neo4j graph or Redis cache after an Order is written to DynamoDB, you can use **DynamoDB Streams** or an outbox item as an event source. Still, distinguish:

- Streams record item changes per stream view config; **they do not make external message publishing part of `TransactWriteItems`**.
- If a consumer fails and retries, the same record/event can be processed multiple times per delivery/replay semantics.
- If a workflow mutates multiple items in one transaction, receiving a single stream record does not imply all external projections have completed.
- Outbox events carry `eventId`/`aggregateVersion` so consumers can track progress and deduplicate.
- Stream/outbox TTL, retention, and replay windows must cover outage durations; have a rebuild plan when exceeding retention.

Example:

```text
DynamoDB TransactWriteItems
  Orders[O-17] -> CONFIRMED
  Outbox[evt-9001] -> ORDER_CONFIRMED
          |
          v
Publisher / DynamoDB Streams processor
          |
          +--> Redis: invalidate cached order
          +--> Cassandra: append history by eventId
          +--> Neo4j: MERGE nodes/relationships + dedup marker
          |
          v
Projection watermark / reconciliation
```

Distinguish **business idempotency** from **transport retries**. One event can be redelivered repeatedly; each consumer needs stable identifiers, version/payload checks, and double-effect guards. Redis `INCR` is atomic yet not idempotent on event replay; Neo4j `MERGE` identifies nodes without automatically guarding every side effect of the same event; Cassandra batches likewise never form a cross-store transaction with DynamoDB.

## 14. Common Misconceptions to Spot

| Claim | Why It Is Wrong | Accurate Understanding |
| --- | --- | --- |
| "BatchWriteItem returned HTTP 200 so all items wrote." | Response can include `UnprocessedItems`. | Read pending list and retry subset. |
| "BatchWriteItem executes 25 items atomically together." | Atomicity is per Put/Delete, not whole-batch. | Use transactions for multi-item invariants. |
| "Batch can UPDATE with conditions." | BatchWriteItem supports only Put/Delete with no condition expressions. | Use UpdateItem/TransactWriteItems. |
| "BatchGetItem with ConsistentRead=true is a multi-item snapshot." | Per-item consistency differs from multi-item transactions. | Use TransactGetItems when atomic reads are required. |
| "Retrying the whole batch is always safe." | Can overwrite items updated after the initial attempt. | Retry Unprocessed only; reconcile/version on unknown outcomes. |
| "Transactions are just costlier batches." | Transactions provide all-or-nothing, conditions, and conflict semantics. | Choose by invariant, not item count. |
| "Client tokens prevent duplicates forever." | Idempotency tokens expire and require identical parameters. | Keep a durable operation marker/ledger. |
| "Failed transaction means nothing happened." | On response timeout, commit may have succeeded. | Keep UNKNOWN, query marker/source. |
| "If one condition fails, DynamoDB writes the rest." | In valid transactions, the group cancels with no partial commit. | Classify cancellation instead of reporting partial success. |
| "DynamoDB transactions update GSIs and other Regions immediately." | Indexes and replication have their own consistency. | Understand primary-key reads and global table modes. |
| "Writing Outbox and calling gateway in a transaction is one ACID unit." | External gateways are outside DynamoDB transactions. | Outbox, idempotent external calls, reconciliation. |
| "Transactions stop hot-key throttling." | Capacity and partition contention still apply. | Design keys, distribute load, and measure throughput. |

## 15. Risk-Based Design Checklist

Before deploying, answer explicitly:

1. **Source of truth:** is DynamoDB or MongoDB authoritative? Are Redis/Cassandra/Neo4j projections only, or do they hold business write authority?
2. Which write paths touch **one item**, and which touch **multiple dependent items**?
3. Are there business invariants like "Order confirmed ⇔ outbox event exists"?
4. Which actions need `ConditionExpression`, uniqueness, versioning, or idempotency keys?
5. When a batch returns `UnprocessedItems/Keys`, what persists pending work and drives retries?
6. When a request times out without a response, how is outcome queried by operation ID?
7. How are SDK retries and application retries bounded? Are jitter, deadlines, and backpressure configured?
8. Do all transactional items reside in **the exact same supported account/Region and tables**?
9. Are reads touching GSIs or global tables? What staleness/freshness does the API promise?
10. Is a multi-item snapshot read required, or does one strong GetItem suffice?
11. Will a multi-item transaction hit hot partitions, contention, or quota caps?
12. Outside DynamoDB, can events replay? Do consumers have ledgers and replay recovery?
13. When records expire via TTL/retention, is duplicate-retry protection still intact for the business window?
14. Are concurrency and fault-injection integration tests run in a suitable test environment?

Do not wrap every API in transactions just because it feels "safer", and do not use batches for critical invariants just because they seem "faster". Good architecture picks the **smallest atomicity boundary protecting the rule**, measures cost, and builds recovery around the rest.

## 16. Testing Concurrency, Partial Batches, and Unknown Outcomes

Unit tests verifying request builders prove only SDK syntax. Integration tests on DynamoDB Local where appropriate plus controlled DynamoDB/AWS test runs are required to prove throttling, capacity, IAM, and failure behavior.

| Scenario | Setup | Oracle |
| --- | --- | --- |
| BatchWrite 2 items succeeds | Send 2 independent PutRequests | `UnprocessedItems` empty; both readable |
| BatchWrite partial processing | Throttle/harness returns pending items | Retries only pending subset, not full batch |
| BatchWrite lost response | Drop network after request | Does not declare whole batch failed; reconciles per item |
| PutRequest overwrite | Two writers write same key old/new | Confirms batch lacks conditional versioning |
| BatchGet missing item | Send 3 keys, only 2 exist | Absent key not treated as pending when unprocessed empty |
| BatchGet UnprocessedKeys | Server/harness returns unread key | Retries that key without duplicating results by index |
| BatchGet shuffled order | Server returns rows out of request order | Maps by PK/SK, never array position |
| Single UpdateItem CAS | Two writers use expectedVersion=4 | Both cannot succeed |
| TransactWrite success | Order CREATED + Outbox absent | Both items appear with expected state/version |
| Transaction condition false | Wrong Order version | Neither item in transaction commits |
| Transaction duplicate event | Same eventId, identical/changed payload | Idempotent replay or mismatch conflict, no duplicate event |
| Transaction conflict | Two transactions mutate same Order concurrently | Classifies transient/condition and preserves invariant |
| Transaction post-commit timeout | Drop response at appropriate point | UNKNOWN; checks operation marker, no blind retry |
| ClientRequestToken mismatch | Reuse old token with changed payload inside window | Rejects mismatch rather than treating as replay |
| Expired token | Controlled late retry past window | Durable marker/condition still guards business effect |
| Transaction exceeds quota | Beyond item count or total size limit | Request rejected; never swapped for batch faking ACID |
| Global tables | Check Region and replication mode | Does not promise cross-Region atomic transactions beyond contract |
| Projection replay | Redeliver Outbox event repeatedly to consumers | Redis/Cassandra/Neo4j avoid corrupt side effects |
| Hot key/throttling | Heavy load on same PK, concurrent writers | P95/P99, retries, capacity, conflicts stay within budget |

### Testing a Failed Condition Across Two Items

```text
Seed:
  Orders[T-1,O-17] = { status=CREATED, version=5 }
  Outbox[T-1,evt-9001] = absent

Request:
  TransactWriteItems:
    Update Order IF version=4
    Put Outbox evt-9001 IF absent

Expected:
  Transaction canceled (condition fails)
  Order remains version=5, status=CREATED
  Outbox remains absent
```

This test separates **all-or-nothing transactions** from batches. With a batch, one Put could succeed while the other stays pending, with neither conditional versioning nor group rollback.

### Barrier Concurrency Test

Two requests share `expectedVersion=4` with distinct operation IDs, both confirming the Order:

```text
T0  Seed Order version=4, status=CREATED
T1  Worker A prepares TransactWrite token=op-A
T1  Worker B prepares TransactWrite token=op-B
T2  Barrier releases A/B near-simultaneously
T3  DynamoDB resolves contention/conditions

Assert:
  at most one transition succeeds
  final version is 5
  exactly one outbox event from the winning transition commits
  no ghost outbox event from the canceled transaction
```

If the losing worker sees a transaction conflict and retries, it must re-read state/version instead of endlessly retrying `expectedVersion=4`. Distinguish `TransactionCanceledException` carrying condition info from missing responses caused by timeouts.

### Evidence-Based Failure Testing

- Record `operationId`, payload hash, tenant, request token, API type, retry attempt, and timestamp.
- Save normalized `UnprocessedItems/Keys` (without logging PII/secrets), total sent, returned count, and pending count.
- For transactions, log cancellation reasons/error codes, commit/unknown status, and sanitized target keys.
- Re-read by primary key under matching consistency policy to verify source state.
- Assign **PASS**, **FAIL**, or **INCONCLUSIVE** if commit evidence is missing.
- Never induce throttling/failover on shared production clusters; note DynamoDB Local's simulation limits compared to the managed service.

## 17. Exercise: Choosing Batch vs Transaction in a Java NoSQL Service

An e-commerce platform uses:

- DynamoDB storing `Orders` and `Outbox` in the same AWS account/Region.
- MongoDB storing the document catalog, Redis caching state, Cassandra storing history, and Neo4j storing customer–order graphs.
- `POST /orders/{orderId}/confirm` taking `operationId` and `expectedVersion`.
- A batch importer adding 10,000 independent `ProductReadModel` items from the source datastore.
- A dashboard loading 50 orders by key and occasionally comparing Order with PaymentMarker at a consistent point.
- Event consumers receiving duplicates on publisher timeouts; Global Tables serving some reads in another Region.

### Tasks

1. Choose the right API for importing 10,000 independent items vs committing Order + Outbox together. Explain how partial success differs.
2. Design chunking for `BatchWriteItem` within quota limits and retrying only `UnprocessedItems` with exponential backoff/jitter/deadline.
3. Write `BatchGetItem` to fetch 50 Order keys; distinguish absent keys from `UnprocessedKeys` and ensure mapping by primary key rather than response order.
4. Write `TransactWriteItems` with conditional Order Update and unique/conditional Outbox Put. State the rule against targeting the same item twice in one transaction.
5. Design `ClientRequestToken`, operation ID, payload hash, and reconciliation records to handle post-commit timeouts and retries past the token window.
6. Write `TransactGetItems` reading Order and PaymentMarker for a multi-item snapshot; explain why `BatchGetItem ConsistentRead=true` is not equivalent.
7. Design tests for two concurrent confirms sharing a version, mid-flight transaction cancellation, and dropped responses.
8. Explain why DynamoDB transactions do not commit atomically with MongoDB/Redis/Cassandra/Neo4j or another global-table Region; propose outbox/Streams and deduplicated consumers.
9. Measure capacity, p95/p99 latency, throttling, hot partitions, transaction conflicts, and pending counts after each batch.
10. Create a runbook for `APPLIED`, `REJECTED_PRECONDITION`, and `UNKNOWN`; never lump everything into HTTP 500 or infinite retries.

### Reference Hints

- **Independent bulk import:** chunked `BatchWriteItem`, track `UnprocessedItems`, retry subsets with backoff, and checkpoint. If writes require versioning or conditional overwrite checks, switch to conditional single-item or transactional APIs instead of unconditional batch Puts.
- **Order + Outbox:** `TransactWriteItems` with status/version condition on Update and unique event key on Put protects the all-or-nothing invariant inside DynamoDB.
- **Independent multi-key lookups:** `BatchGetItem`, remembering unordered responses and `UnprocessedKeys`. When a multi-item snapshot read is required, use `TransactGetItems`.
- **Timeouts:** retry with the same token inside the idempotency window when valid, paired with readback of marker/operation ID and payload hash for durable protection. Never treat exceptions as proof of no write.
- **Multi-store:** emit versioned/ID-tagged events via outbox/Streams; Redis, Cassandra, and Neo4j sync separately with replay, dedup, and reconciliation. DynamoDB transactions do not span external stores.
- **Evaluation:** examine invariant correctness, capacity cost, latency, hot keys, error rates, and recovery from partial/unknown outcomes rather than steady-state throughput alone.

**Key takeaway:** `BatchWriteItem` and `BatchGetItem` **bundle operations to reduce overhead**, without creating group ACID guarantees; `UnprocessedItems` and `UnprocessedKeys` are work left to handle. `TransactWriteItems` and `TransactGetItems` provide **multi-item atomicity** within DynamoDB's supported scope, carrying their own limits, condition checks, and coordination costs. Choose APIs by business invariants, inspect every response thoroughly, maintain durable operation identifiers, and design retry/reconciliation paths—especially when Java times out or data flows onward to MongoDB, Redis, Cassandra, and Neo4j.
