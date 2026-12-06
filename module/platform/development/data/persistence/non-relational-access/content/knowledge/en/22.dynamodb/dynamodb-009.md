# Pagination with Continuation Keys and Handling Partial Responses

A Java endpoint calls DynamoDB `Query` to retrieve a learner's 30 most recent activities. The first call returns 12 items, a `LastEvaluatedKey`, and an HTTP success code. Does DynamoDB only hold 12 items? **No.** The Query may have hit the per-call size/evaluation ceiling, or `FilterExpression` dropped most records post-read. Another endpoint calls `BatchWriteItem` to write 25 events, receiving HTTP success while `UnprocessedItems` still contains 4 operations. Were all 25 events saved? **No again.**

Both cases require follow-up handling, yet **their natures differ fundamentally**:

- **`LastEvaluatedKey` → `ExclusiveStartKey`:** resumes **traversing** `Query`/`Scan` results from where it stopped. It is not a list of failed write operations.
- **`UnprocessedKeys` / `UnprocessedItems`:** read/write units inside a **batch** that DynamoDB **did not process**, which must be retried for the remaining subset per deadline and retry policy. It is not a query cursor.

This lesson sits in the **DynamoDB** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, within the context of Java applications accessing NoSQL stores—MongoDB (document), Redis (key–value), Cassandra (wide-column), Neo4j (graph)—while evaluating drivers, reads/writes, indexing, consistency, transactions, scaling, and error handling. DynamoDB is a managed key–value/document service with its own APIs and quotas. This lesson focuses on **AWS SDK for Java 2.x**, building safe cursor-based pagination APIs, handling partial batch successes, throttling, retries, correctness under concurrent mutations, and operational observability.

> **The contract must be explicit:** "A successful DynamoDB call" **does not necessarily** mean "the entire result set was read" or "every operation in the batch completed". Always check **continuation keys**, **unprocessed collections**, data freshness, and retry safety.

## 1. Sample Scenario and Key Model

Suppose the learning platform stores a `LearningActivity` table with keys:

- `PK` — partition key, e.g., `USER#u42`.
- `SK` — sort key, e.g., `ACT#2026-11-29T07:30:00Z#evt-900`.
- Attributes: `tenantId`, `eventType`, `lessonId`, `state`, `payload`.

A frequent query: "Display activities of user `u42` newest first, filtering `eventType=LESSON_COMPLETED`." When data is partitioned by `PK=USER#u42`, `Query` locates that user's items and traverses by `SK`.

| Key | Meaning | Example |
| --- | --- | --- |
| `PK` | Logical partition scope by user; include tenant in practice when needed | `TENANT#t1#USER#u42` |
| `SK` | Access ordering and item identity within the partition | `ACT#2026-11-29T07:30:00Z#evt-900` |
| `eventType` | Display/filter attribute | `LESSON_COMPLETED` |
| `lessonId` | Lesson identifier | `l03` |
| `state` | Business state | `COMPLETED` |

To limit cross-tenant access, practical examples use `PK=TENANT#t1#USER#u42` instead of `USER#u42` alone. `tenantId` must come from the **authentication context**, never trusting arbitrary caller-supplied values. An activity listing API returns authorized items, and **the cursor itself must also bind to the user, tenant, and original query**.

### 1.1. Cursor Data Type Is Not a Page Number

DynamoDB takes continuation positions as a **map from key attribute names to `AttributeValue`**. Illustrative example:

```json
{
  "PK": {"S": "TENANT#t1#USER#u42"},
  "SK": {"S": "ACT#2026-11-29T07:30:00Z#evt-900"}
}
```

This is DynamoDB JSON for readability; Java SDK v2 represents it as `Map<String, AttributeValue>`. **Never** substitute offset `30` or only the `SK` string if the table/index needs additional key attributes to resume accurately. Preserve exact `S`/`N`/`B` types and every key component returned by the response.

## 2. Three API Families and Three "Incomplete" Contracts

| API | Unit of Work | Response Signaling Incomplete | How to Continue |
| --- | --- | --- | --- |
| `Query` | Traverse items by table/index partition + sort key | Non-empty `LastEvaluatedKey` | `ExclusiveStartKey` with the **same query shape** |
| `Scan` | Traverse table or index within scan scope | Non-empty `LastEvaluatedKey` | `ExclusiveStartKey` with the same scan config/segment |
| `BatchGetItem` | Read a set of known keys | `UnprocessedKeys` contains keys | New `BatchGetItem` with **only the unprocessed keys** |
| `BatchWriteItem` | Put/Delete individual items in batch | `UnprocessedItems` contains requests | New `BatchWriteItem` with **only the unprocessed writes** |

Both `Query` and `Scan` return items plus a continuation key; `BatchGetItem` **has no result-set cursor**, returning a list of unread keys instead. A batch of 100 read requests and a Query returning 100 result items are distinct mechanisms.

### 2.1. "Returned HTTP 200" Is Only a Necessary Condition

For `Query`, a successful response may be an **intermediate page**. For `BatchGetItem` and `BatchWriteItem`, the API can return **partial success** rather than throwing an exception when some items throttle or remain unprocessed. Validation errors, missing permissions, invalid payloads, or full-request throttling can still throw exceptions.

Never design an adapter like:

```java
// Semantically broken if treating one call as "all work done".
dynamoDbClient.query(request).items();
// Or:
dynamoDbClient.batchWriteItem(batchRequest); // ignores unprocessedItems()
```

A proper adapter must return **items and next cursor** or **processed/unprocessed counts**, alongside explicit retry and error policies.

## 3. `Query` Pagination via `LastEvaluatedKey`

`Query` returns up to one **service page of roughly 1 MB** (or stops earlier due to `Limit`). To read further, take `LastEvaluatedKey` from the current page and pass it as `ExclusiveStartKey` in the next request, keeping the exact same query parameters.

```mermaid
sequenceDiagram
    participant J as Java API
    participant D as DynamoDB
    J->>D: Query(PK=user42, Limit=25)
    D-->>J: Items page 1 + LastEvaluatedKey=K1
    J->>D: Query(PK=user42, ExclusiveStartKey=K1)
    D-->>J: Items page 2 + LastEvaluatedKey=K2
    J->>D: Query(PK=user42, ExclusiveStartKey=K2)
    D-->>J: Items page 3 + no LastEvaluatedKey
    Note over J,D: Traversal complete for this query
```

**Standard rules:**

1. Call `Query` with a valid `KeyConditionExpression`.
2. Read `response.items()` for the **current page**.
3. If `response.lastEvaluatedKey()` is a **non-empty** map, you may call `Query` again setting `exclusiveStartKey(lastEvaluatedKey)`.
4. Repeat until `LastEvaluatedKey` is **absent or empty**, or until the **API budget** is exhausted.
5. Only when `LastEvaluatedKey` is gone has traversal for this query ended **as of the time of execution**.

**Easy-to-miss trap:** a non-empty `LastEvaluatedKey` **does not guarantee** later items **match the filter**. Only filtered-out items might remain, or the next page may return zero items. Definitive completion is **the absence of a continuation key**. You cannot guess completion from `items.size()`, `Count`, or status codes.

### 3.1. `ExclusiveStartKey` Skips Past the Boundary Item

`LastEvaluatedKey` marks the **last item evaluated** on the previous page, not necessarily the last item *returned to the client* when filtering applies. `ExclusiveStartKey` resumes immediately after that key per API semantics, avoiding re-returning the boundary item on a stable dataset.

Never increment timestamp strings or UUIDs manually to "step to the next page": keys can combine multiple components and attribute types. Reuse the exact continuation map returned by DynamoDB.

### 3.2. No SQL-Style Offset Pagination

DynamoDB `Query` has no `OFFSET 10000` to jump directly to page 500. Key-based cursors step forward along the chosen access path. If a UI demands "jump to page 500", you must:

- Store cursors for specific page milestones if business logic genuinely requires it.
- Or switch UX to **Next / Load more**.
- Or use an appropriate read model/search/analytics store for arbitrary multi-sort/multi-filter jumping.

Reading 10,000 items only to discard the first 9,980 to fake an offset still consumes read capacity and latency.

## 4. 1 MB Page, `Limit`, and `FilterExpression`: Three Different Numbers

A `Query` or `Scan` caps data evaluated per call at **1 MB**, or fewer items if `Limit` hits first. Crucially, `FilterExpression` applies **after reading/evaluating** the page's candidate items.

Example:

```text
Query PK = TENANT#t1#USER#u42
Limit = 20
FilterExpression eventType = LESSON_COMPLETED

Server evaluates 20 items by key:
    18 items LESSON_VIEWED
     2 items LESSON_COMPLETED

Response:
    ScannedCount = 20
    Count = 2
    Items = 2 items
    LastEvaluatedKey = may be present
```

| Component | Meaning | What Not to Infer |
| --- | --- | --- |
| `Limit=20` | At most 20 items **evaluated** in this Query before filtering/byte cap | Does not promise 20 items post-filter |
| 1 MB mark | Server-side per-page cap on processed data | Does not promise one response covers all results |
| `ScannedCount=20` | Items examined/evaluated pre-filter in **this page** | Not total rows across the whole table |
| `Count=2` | Items matching filter in **this page** | Not remaining items on subsequent pages |
| `Items.size()=2` | Items actually returned | Does not say whether `LastEvaluatedKey` exists |
| `LastEvaluatedKey` | Key-order continuation point | Not a failed item requiring retry |

Even though `ScannedCount` appears, a `Query` with `KeyConditionExpression` on a partition key **is not a full-table Scan**. The field name counts items evaluated pre-filter; the scope remains the key/index `Query` path.

### 4.1. Empty Pages Can Appear Before Completion

```json
{
  "Items": [],
  "Count": 0,
  "ScannedCount": 25,
  "LastEvaluatedKey": {
    "PK": {"S": "TENANT#t1#USER#u42"},
    "SK": {"S": "ACT#2026-11-28T11:00:00Z#evt-850"}
  }
}
```

This page had no items **passing the filter**, yet 25 items were evaluated; resume from `LastEvaluatedKey` to check subsequent items. **Never** write `if (items.isEmpty()) break;`, or you silently drop trailing data.

### 4.2. `FilterExpression` Is Not a Shortcut to Cut Read Cost

To display `LESSON_COMPLETED` activities frequently, filtering on `eventType` may read huge volumes of `LESSON_VIEWED` items only to discard them. `FilterExpression` does not lower read RCUs like a selective key condition.

Alternative access designs:

- Format `SK` by event type and time when suited to **primary queries**.
- Add a **GSI** keyed to serve the access pattern, accepting GSI consistency semantics.
- Maintain a dedicated table/read model by learner + event type + time window.
- Run off-request analytics jobs for ad-hoc queries.

Do not add GSIs casually: each adds write cost, storage, and potential hot partitions that must be measured against workload.

### 4.3. `ProjectionExpression` Shrinks Payload, Not Base-Item RCU

Returning only `PK`, `SK`, and `eventType`:

```text
ProjectionExpression = "PK, SK, eventType"
```

Projection reduces **returned bytes** and DTO mapping overhead, yet **does not** make a table `Query` consume fewer RCUs just for returning fewer attributes, because read capacity depends on read item sizes (and consistency). On indexes, projected attributes and index item sizes have their own cost impact depending on index layout. Never confuse "saving network bandwidth" with "reducing base-table read capacity".

## 5. `KeyConditionExpression` and Sort Key Order Yield Steadier Pagination

With `PK` and `SK`, use a query with clear anchors:

```text
PK = TENANT#t1#USER#u42
SK begins_with ACT#
Order: ScanIndexForward=false  // reverse sort key order
Limit: 25
```

DynamoDB `Query` orders items by **sort key**. `ScanIndexForward=false` reads descending within the key condition; it does not sort by an arbitrary `updatedAt` attribute. To return "newest first", `SK` must encode a compatible order, such as normalized ISO-8601 timestamps plus a tie-breaker ID.

**Warning:** even key-sorted queries lack an immutable snapshot across calls. Items may be added, deleted, or re-keyed (effectively deleted and recreated under a new key) between pages.

### 5.1. Base Table, LSI, and GSI Differ in Consistency

- `Query` on a **base table** can request `ConsistentRead=true` when business rules need stronger reads within API scope.
- `Query` on a **local secondary index (LSI)** supports strongly consistent reads per DynamoDB rules.
- `Query` on a **global secondary index (GSI)** **supports eventual consistency only**; passing `ConsistentRead=true` to a GSI will not fix index lag and may be rejected.

A GSI query's continuation key may carry **both index and base-table key attributes**, so never guess and trim the cursor down to two table key strings. **Preserve the full `LastEvaluatedKey` map** and bind it to the index name and query shape.

### 5.2. `ConsistentRead=true` Does Not Create a Journey-Wide Snapshot

Strongly consistent reads apply per individual DynamoDB-supported read; they **do not** establish a snapshot frozen at page 1's timestamp across multi-page `Query` or `Scan` calls. Newly inserted items may or may not appear depending on key position and timing; deleted items shift results. If business reporting demands an exact "as of 12:00" dataset, build dedicated snapshot/export/versioned datasets rather than turning on `ConsistentRead`.

## 6. Java SDK 2.x: Reading Exactly One `Query` Page

The snippet uses `software.amazon.awssdk.services.dynamodb.DynamoDbClient`. The client is managed as a long-lived infrastructure component (configuring region, credentials, HTTP timeouts, and retry modes per environment), never created per HTTP request.

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

import java.util.List;
import java.util.Map;

record ActivityPage(
    List<Map<String, AttributeValue>> items,
    Map<String, AttributeValue> continuationKey,
    int count,
    int scannedCount
) {}

final class ActivityStore {
    private final DynamoDbClient db;
    private final String tableName;

    ActivityStore(DynamoDbClient db, String tableName) {
        this.db = db;
        this.tableName = tableName;
    }

    ActivityPage readOnePage(
            String tenantId,
            String userId,
            Map<String, AttributeValue> startKey,
            int requestedLimit) {

        int limit = Math.max(1, Math.min(requestedLimit, 100));
        String pk = "TENANT#" + tenantId + "#USER#" + userId;

        QueryRequest.Builder request = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression("PK = :pk")
            .expressionAttributeValues(Map.of(
                ":pk", AttributeValue.builder().s(pk).build()
            ))
            .scanIndexForward(false)
            .limit(limit)
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL);

        if (startKey != null && !startKey.isEmpty()) {
            request.exclusiveStartKey(startKey);
        }

        QueryResponse response = db.query(request.build());
        Map<String, AttributeValue> next =
            response.lastEvaluatedKey() == null
                ? Map.of()
                : response.lastEvaluatedKey();

        return new ActivityPage(
            List.copyOf(response.items()),
            next,
            response.count(),
            response.scannedCount()
        );
    }
}
```

**Properties:**

- Calls **one** `Query`, returning **one service page** and its continuation key without silently exhausting all data.
- `limit` bounds **evaluated** items (capped at 100 in this adapter), not guaranteeing 100 post-filter results or staying below 1 MB.
- `startKey` is an `AttributeValue` map **accepted only from verified sources sharing the same query shape**; this is datastore-layer code and must never receive raw HTTP maps.
- `scanIndexForward(false)` works because the sample table defines `SK`. Other queries must match their index definitions.
- `returnConsumedCapacity(TOTAL)` observes RCU usage without reducing cost.
- An empty `next` map signals end of traversal; non-empty lets callers request the next page.
- Java must convert items to DTOs and enforce tenant/authorization checks separately. Never return `Map<String,AttributeValue>` directly in public HTTP responses.

### 6.1. Why Is There No `offset` in the Method?

Continuation keys denote the next position in traversal order; a key map lets DynamoDB resume directly without offset scanning. In frontend APIs, name it `nextCursor` or `nextToken`, never `pageNumber` when page contents are not frozen.

## 7. SDK Paginator: Handy for Full Processing, Risky If Misused

AWS SDK for Java 2.x includes paginators like `queryPaginator`:

```java
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

QueryRequest request = QueryRequest.builder()
    .tableName("LearningActivity")
    .keyConditionExpression("PK = :pk")
    .expressionAttributeValues(Map.of(
        ":pk",
        AttributeValue.builder()
            .s("TENANT#t1#USER#u42").build()
    ))
    .limit(50)
    .build();

for (QueryResponse servicePage : db.queryPaginator(request)) {
    // Each iteration may issue another DynamoDB call as needed.
    processServicePage(servicePage);
}
```

`db` and `processServicePage` are dependencies/handlers supplied by the example caller. The paginator automatically extracts `LastEvaluatedKey` for subsequent requests—convenient for bounded batch jobs or exports.

**Common traps:**

- `limit(50)` on the request caps **items evaluated per service page**, not "the whole job reads at most 50 items".
- A `for` loop draining the paginator **keeps calling DynamoDB until the end**, potentially reading millions of items on huge partitions.
- With `FilterExpression`, many service pages may return few or zero items while the paginator keeps advancing via continuation keys.
- `forEach`, `stream`, `items()`, and async paginators have their own consumption/backpressure rules; never materialize everything just to take a handful of items.
- When users need **one UI page with a next cursor**, executing controlled individual `Query` calls keeps **read counts** and costs much more predictable than unbounded paginators.

### 7.1. Async Paginators Do Not Automatically Limit Load

`DynamoDbAsyncClient.queryPaginator(request)` returns publishers streaming pages/items asynchronously. Consumers must **cap subscriptions, deadlines, page/row counts, and handle cancellation**. Never assume `async` uses fewer RCUs or prevents backlogs. Consuming a publisher to completion still triggers full sequences of API requests.

## 8. HTTP Cursors: Opaque, Bound, and Expiring

Never let frontends pass raw `LastEvaluatedKey` maps and freely swap `tenantId`, `indexName`, `FilterExpression`, or sort order. A cursor is the **continuation state of one specific query**, not a license to explore other data.

A next-token payload could store:

```json
{
  "version": 1,
  "tenantId": "t1",
  "userId": "u42",
  "table": "LearningActivity",
  "index": null,
  "queryFingerprint": "hash-of-approved-query-and-sort",
  "lastEvaluatedKey": {
    "PK": {"S": "TENANT#t1#USER#u42"},
    "SK": {"S": "ACT#2026-11-29T07:30:00Z#evt-900"}
  },
  "issuedAt": 1795940000,
  "expiresAt": 1795940300
}
```

**This payload illustrates structure only**, not a production token; example timestamps are purely illustrative. Protect tokens from tampering via **signed HMAC verification** or **AEAD authenticated encryption**, or store state server-side and issue unpredictable random token IDs. Plain Base64 **provides zero security**.

A cursor contract should include:

1. `version` for format evolution.
2. Identity/scope: tenant, principal/user, endpoint type, required permissions/policies.
3. Query fingerprint: partition key, index, sort order, filter, projection, and path-determining parameters.
4. Full `LastEvaluatedKey` **preserving `AttributeValue` types** without mixing strings/numbers/binaries in Java.
5. `issuedAt`, `expiresAt`, TTL limits, and secret/key rotation strategy.
6. Approved page size; if the API allows varying limit mid-pagination, define whether changing it across pages is valid.
7. Token size caps against input abuse, returning `INVALID_CURSOR` without logging sensitive token contents.

### 8.1. Verification Steps Before Every Request

```text
HTTP GET /activities?limit=25&cursor=opaque-token
  -> Authenticate principal + tenant from login session/token
  -> Decrypt/verify cursor MAC, check version/TTL
  -> Match tenant, principal, endpoint, query fingerprint
  -> Verify page-size limits and current authorization policies
  -> Extract protected full LastEvaluatedKey
  -> Query with ExclusiveStartKey on exact table/index
  -> Return DTOs + new token (if continuation key remains)
```

**Never trust a cursor as authorization:** even a valid token still requires **current authorization checks**; a user's permissions may have been revoked after token issuance. If tokens carry sensitive PKs/IDs, HMAC stops tampering **without hiding plaintext** in Base64 payloads—use AEAD or server-side cursor storage when hiding values.

### 8.2. Never Reuse Query A's Cursor for Query B

A `LastEvaluatedKey` from `GSI1`, `Scan`, or `PK=t1/u42` cannot arbitrarily serve `PK=t1/u55`. Mismatched query shapes trigger validation failures, unexpected results, or broken tenant boundaries. Clients must treat tokens as **opaque strings**, and servers must reject tokens mismatching the current request.

## 9. Filling a UI Page Under `FilterExpression` Without Infinite Loops

Suppose the UI wants up to **20 completed activities**. A `Query` with `Limit=20` and `FilterExpression eventType=COMPLETED` might return only 3 items. You can read a few more service pages to **fill** the UI page, provided you enforce a **budget**.

```mermaid
flowchart TD
  A["Receive UI limit=20 and verified cursor"] --> B["items=[]; calls=0"]
  B --> C{"Have 20, cursor empty, or budget exhausted?"}
  C -->|Done| Z["Return items + remaining cursor"]
  C -->|Budget left| D["Query Limit <= remaining slots"]
  D --> E["Append items; update LastEvaluatedKey"]
  E --> F["Track Count/ScannedCount/capacity"]
  F --> C
```

Constraints:

- `Query Limit` caps items **evaluated pre-filter**, so setting `Limit ≤ remaining UI slots` guarantees a single service response never overflows remaining slots (for this sample query). This avoids **truncating extra items from a service page** and losing the continuation boundary past them.
- Multiple consecutive empty pages with `LastEvaluatedKey` can occur; never stop just because `Items` is empty.
- Enforce `maxServiceCalls`, `maxCapacity`, `deadline`, and max response bytes. When the budget runs out before 20, return a **short page + cursor** or explicit partial status per contract.
- If you actually need to stop once full, **never** read extra items and drop the tail, because the cursor already skipped past them.
- Avoid expensive filters on hot APIs by remodeling access paths with keys/GSIs.

### 9.1. Java Example Reading Multiple Service Pages Within Budget

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

record FilledPage(
    List<Map<String, AttributeValue>> items,
    Map<String, AttributeValue> nextKey,
    int serviceCalls,
    int evaluatedItems
) {}

static FilledPage readCompletedWithinBudget(
        DynamoDbClient db,
        String tableName,
        String pk,
        Map<String, AttributeValue> fromKey,
        int desiredItems,
        int maxServiceCalls) {

    if (desiredItems < 1 || desiredItems > 50 ||
        maxServiceCalls < 1 || maxServiceCalls > 10) {
        throw new IllegalArgumentException("Invalid page budget");
    }

    List<Map<String, AttributeValue>> collected =
        new ArrayList<>();
    Map<String, AttributeValue> cursor =
        fromKey == null ? Map.of() : fromKey;

    boolean finished = false;
    int calls = 0;
    int evaluated = 0;

    while (calls < maxServiceCalls &&
           collected.size() < desiredItems && !finished) {

        int remaining = desiredItems - collected.size();
        QueryRequest.Builder builder = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression("PK = :pk")
            .filterExpression("#etype = :type")
            .expressionAttributeNames(Map.of(
                "#etype", "eventType"))
            .expressionAttributeValues(Map.of(
                ":pk", AttributeValue.builder().s(pk).build(),
                ":type", AttributeValue.builder()
                    .s("LESSON_COMPLETED").build()
            ))
            .scanIndexForward(false)
            .limit(remaining);

        if (!cursor.isEmpty()) {
            builder.exclusiveStartKey(cursor);
        }

        QueryResponse response = db.query(builder.build());
        calls++;
        evaluated += response.scannedCount();
        collected.addAll(response.items());

        cursor = response.lastEvaluatedKey() == null
            ? Map.of()
            : response.lastEvaluatedKey();
        finished = cursor.isEmpty();
    }

    return new FilledPage(
        List.copyOf(collected),
        cursor,
        calls,
        evaluated
    );
}
```

This is an **illustrative algorithm**, omitting wall-clock deadlines, HMAC cursors, consumed capacity checks, exception handling, auth, and fallbacks. Its core points are **bounded termination** and **no dropped items**: keeping `Limit ≤ remaining` avoids fetching 30 items, returning 20, and losing the final 10 past the returned continuation key.

Production APIs must honor HTTP ingress deadlines and consumed RCU caps. If `maxServiceCalls` hits before reaching 20 items, **never convert the result into Not Found**; return a valid shorter page alongside the next token, or follow your explicit response policy.

## 10. Data Mutating Between Pages: Cursors Are Not Snapshots

`LastEvaluatedKey` is a **traversal position**, not a snapshot version ID. While Java reads page 1, concurrent requests can add new activities, update attributes, or delete items. Page 2 reads the updated state.

Example with `ScanIndexForward=false` (newest first):

```text
T0: page 1 returns SK=ACT#100, ACT#099, ACT#098; cursor=ACT#098.
T1: a new event is written at SK=ACT#101.
T2: page 2 resumes descending after ACT#098.
T3: event ACT#101 does not appear in page 2; users
    do not see it unless refreshing from the top.
```

This often matches expected "load more" feed behavior: new items appear upon refreshing the top of the list. For **fixed reporting snapshots**, however, that is a different requirement.

### 10.1. Risks to Document in the Contract

- New items sorted **before the cursor** will not appear on later pages.
- Items deleted between queries can vanish from later pages.
- Modifying a filtered field like `eventType` can move an item in or out of the result set.
- "Changing an item's sort key" actually creates/deletes under a new key, complicating duplicate/skip definitions.
- GSIs update under eventual consistency; pages can observe index state lagging the table.
- Reusing the same cursor multiple times can yield different results if underlying data changed.

**Never promise** "every item existing at T0 will be returned exactly once" solely because `LastEvaluatedKey` is used. If business rules require a fixed time boundary, add a **high-water mark** in the sort key/query, noting even timestamps cannot create synchronous snapshots under backfills, late arrivals, or GSI lag. Define write constraints and use dedicated snapshot/export datasets when needed.

### 10.2. Deduplicating Across Multiple Pages

In UIs, merge by **stable item key** (`PK`/`SK` or unique event ID) to avoid duplicate display during retries, refreshes, or concurrent shifts. Still, client deduplication improves display UX only; it **does not** guarantee no items were skipped or that data is latest.

For financial totals or reward points, never sum items fetched across mutating multi-page reads as exact authoritative numbers. Use sources with clear consistency/reporting contracts.

## 11. `Scan` Also Paginates, Yet Carries Broad-Access Risks

`Scan` traverses items across a table or index, useful for backfill jobs, data audits, or controlled exports. Unlike `Query`, whose `KeyConditionExpression` targets a partition, `Scan` can read **many partitions**, consuming heavy capacity.

```java
import software.amazon.awssdk.services.dynamodb.model.ScanRequest;
import software.amazon.awssdk.services.dynamodb.model.ScanResponse;

ScanRequest.Builder builder = ScanRequest.builder()
    .tableName("LearningActivity")
    .limit(100);

if (scanCursor != null && !scanCursor.isEmpty()) {
    builder.exclusiveStartKey(scanCursor);
}

ScanResponse response = db.scan(builder.build());
var items = response.items();
var nextKey = response.lastEvaluatedKey();
```

`db` and `scanCursor` are variables supplied by the example adapter. With `Scan`:

- Each service call also enforces a **1 MB pre-filter cap** and may return `LastEvaluatedKey`.
- Keep matching scan parameters when passing `ExclusiveStartKey`.
- `FilterExpression` neither turns full scans into key lookups nor shrinks evaluated reads.
- `ScannedCount` and `Count` belong to **the current page**.
- `ConsistentRead=true` (where supported) **does not create snapshot isolation for the whole scan**.
- On large datasets, avoid running unbounded `Scan` loops inside user requests. Use background jobs, checkpoints, read quotas, and suitable architecture.

### 11.1. Parallel Scan Uses Independent Cursors

DynamoDB supports **parallel scan** via `Segment` and `TotalSegments`. This is not one query with multiple workers sharing a cursor. Each segment is an independent scan stream:

```text
TotalSegments=4
  segment 0: startKey0 -> lastEvaluatedKey0
  segment 1: startKey1 -> lastEvaluatedKey1
  segment 2: startKey2 -> lastEvaluatedKey2
  segment 3: startKey3 -> lastEvaluatedKey3
```

When resuming a segment, preserve **the exact Segment and TotalSegments**, passing that segment's own `ExclusiveStartKey`. Checkpoint each segment separately, avoid worker state overwrites, and cap concurrency to prevent throttling/hot partitions. Parallel scan boosts throughput while consuming capacity that can affect online workloads.

### 11.2. `Scan` Provides No Table-Wide Business Order

`Scan` is not a "table-wide `Query` sorted by `SK`". If users want "20 newest activities across all users", scanning and sorting in Java is a costly mismatch. Design a tenant + day/bucket GSI or read model with explicit sort keys, or use a dedicated analytics/search store.

## 12. `BatchGetItem`: Partial Responses via `UnprocessedKeys`

When 30 exact item keys are already known, `BatchGetItem` requests reading them in one call; it **does not** execute a `KeyConditionExpression` or sort responses.

Under common DynamoDB API limits:

| Limit / Property | `BatchGetItem` |
| --- | --- |
| Items/keys per request | Up to **100** items |
| Total returned payload | Up to **16 MB** |
| Causes of partial results | >16 MB payload, throughput/quotas, >1 MB per partition, internal limits |
| Successful results | `Responses`: map of table → item list |
| Unprocessed results | `UnprocessedKeys`: map of table → `KeysAndAttributes` to resend |
| Output ordering | **Not guaranteed** to match input order |
| Non-existent key | No entry returned in `Responses` |
| Read consistency | `ConsistentRead` selectable per table per API |
| Whole-batch atomicity | **No** shared snapshot/transaction across 100 keys |

Example: Java requests 100 keys; DynamoDB returns 73 items and 20 `UnprocessedKeys`; **the remaining 7 keys may not exist** (assuming distinct inputs and properly interpreted responses). Never look only at `Responses.size()=73` and assume 27 keys are missing data.

### 12.1. Separate Two Kinds of Missing

1. **Unprocessed:** DynamoDB **did not execute** reads for those keys yet; retry them while budget remains.
2. **Not found:** After all keys are processed, absent keys lack entries in `Responses`; subject to read consistency and concurrent mutations, treat as absent at read time.

Deduplicate input keys and keep a key → item mapping in Java. Especially, if `ProjectionExpression` omits `PK` or `SK`, the client may be unable to match returned items back to input keys. **Always project all key attributes** when correlating responses with inputs.

### 12.2. `BatchGetItem` Is Not a `Query` Paginator

`UnprocessedKeys` does not mark "the next page in sort-key order"; it lists **remaining keys from your own input set** that were not processed yet. Resending `UnprocessedKeys` never discovers activities outside your original key list. For "list user activities over time", use `Query`; for "fetch these 80 exact known IDs", use `BatchGetItem`.

## 13. Java SDK 2.x: Retrying Only `UnprocessedKeys` with Backoff

The snippet below shows a **bounded retry** loop for BatchGet. It assumes validated inputs, at most 100 distinct keys on one table, and execution inside an authorized worker/request context.

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchGetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.KeysAndAttributes;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

record BatchGetOutcome(
    List<Map<String, AttributeValue>> found,
    Map<String, KeysAndAttributes> stillUnprocessed,
    int attempts
) {}

static BatchGetOutcome batchGetBounded(
        DynamoDbClient db,
        Map<String, KeysAndAttributes> input,
        int maxAttempts,
        long deadlineNanos) throws InterruptedException {

    if (maxAttempts < 1 || maxAttempts > 5) {
        throw new IllegalArgumentException("Invalid attempts");
    }

    Map<String, KeysAndAttributes> pending = input;
    List<Map<String, AttributeValue>> found = new ArrayList<>();
    int attempts = 0;

    while (!pending.isEmpty() &&
           attempts < maxAttempts &&
           System.nanoTime() < deadlineNanos) {

        BatchGetItemResponse response = db.batchGetItem(
            BatchGetItemRequest.builder()
                .requestItems(pending)
                .returnConsumedCapacity(
                    ReturnConsumedCapacity.TOTAL)
                .build()
        );

        attempts++;
        response.responses().values().forEach(found::addAll);

        // ONLY resend keys DynamoDB did not process yet.
        pending = response.unprocessedKeys();

        if (!pending.isEmpty() &&
            attempts < maxAttempts) {
            long maxSleepMs = Math.min(
                400L,
                25L << (attempts - 1));
            long sleepMs =
                ThreadLocalRandom.current()
                    .nextLong(maxSleepMs + 1);
            long remainingMs = Duration.ofNanos(
                Math.max(0L, deadlineNanos - System.nanoTime())
            ).toMillis();

            if (remainingMs < 1) break;
            Thread.sleep(Math.min(sleepMs, remainingMs));
        }
    }

    return new BatchGetOutcome(
        List.copyOf(found),
        pending,
        attempts
    );
}
```

**Read semantics carefully:**

- `pending` holds **`UnprocessedKeys`**, not "all unfound keys".
- `response.responses()` holds only returned items; correlate them to requested keys using full PK/SK rather than list indexes.
- If `pending` remains non-empty after `maxAttempts`/deadline, **return incomplete status**—never discard pending keys and claim all keys were read.
- `Thread.sleep` fits synchronous adapters where blocking threads is permitted. Reactive/async services should use non-blocking schedulers and backpressure.
- This loop handles **partial-success responses**. If `db.batchGetItem(...)` **throws an exception** or times out, apply exception/unknown-outcome policies rather than retrying infinitely or swallowing errors.
- Monitor RCUs, attempts, hot tables/keys, and ensure the overall deadline covers internal SDK retries plus application sleep intervals.

### 13.1. Never Subtract `Responses.size()` Without Checking Pending

A batch request sends 100 keys, returning 65 items and 30 `UnprocessedKeys`:

```text
Requested  = 100
Returned   = 65
Unprocessed= 30
Potentially not found = 5
```

This is an **intuitive breakdown** for 100 distinct keys on one table, not a universal calculation across multi-table/duplicate/projected cases. To determine which keys are not found, find the **keys processed with no returned item**, after deduplicating inputs and indexing responses by key.

### 13.2. Request `ConsistentRead` Intentionally

`KeysAndAttributes` allows `consistentRead(true)` per table when needed. That raises per-item read freshness, yet **does not create an atomic snapshot** across BatchGet items. If 100 items update concurrently, returned items can reflect different instants. For transactional multi-item reads, evaluate `TransactGetItems` limits or data modeling rather than flipping a flag on BatchGet expecting a frozen snapshot.

## 14. `BatchWriteItem`: Per-Put/Delete Success, Not All-or-Nothing

`BatchWriteItem` takes a group of `PutRequest`/`DeleteRequest` items. It excels at bulk imports or writing read models, **not whole-group transactions**.

| Rule | Meaning |
| --- | --- |
| Operations per call | Up to **25** Puts/Deletes |
| Total request size | Up to **16 MB** request representation |
| Per-item limit | Up to **400 KB** stored item; wire JSON may be larger |
| Updates | **No `UpdateItem`**; Put at an existing key replaces the whole item |
| Conditions | No per-operation `ConditionExpression` inside the batch |
| Atomicity | **Individual Put/Delete** calls are item-atomic; the batch **is not** |
| Remaining work | `UnprocessedItems` lists uncompleted `WriteRequest` entries |
| Retry | Resend **only `UnprocessedItems`** after exponential backoff + jitter |
| Duplicate target item | Multiple Put/Delete requests targeting the same key in one batch are rejected |
| Full throttling | Can throw an exception instead of returning `UnprocessedItems` |

```mermaid
sequenceDiagram
    participant W as Java worker
    participant D as DynamoDB
    W->>D: BatchWriteItem(25 Put/Delete)
    D-->>W: HTTP OK, UnprocessedItems=4
    Note over W: 21 processed; 4 remaining
    W->>D: Retry 4 unprocessed after backoff
    D-->>W: HTTP OK, UnprocessedItems=0
    Note over W: Operations processed per observed responses
```

Never infer from a successful response that **all 25 writes definitely landed**. Never check HTTP status alone and delete all 25 events from a queue. Inspect `UnprocessedItems`, acknowledge only confirmed outcomes, and keep unprocessed items replayable.

### 14.1. `Put` and `Delete` Characteristics in `BatchWrite`

- `PutRequest` on an existing key **replaces the entire item**, losing attributes absent from the payload—unlike `UpdateItem` which modifies selected attributes.
- `DeleteRequest` deletes by key even if absent; it checks no version before deleting.
- If two writers touch the same item while a batch job replays, an older Put can overwrite a newer version.
- Without per-operation conditions, **never** use BatchWrite to enforce CAS or version invariants.
- A processed write may still be superseded immediately afterward by another writer; define business idempotency and observation points clearly.

If the rule is "write progress version 8 only when current version is below 8", use conditional `UpdateItem` (or a transaction when needed)—**never** swap in BatchWrite for speed.

## 15. Java SDK 2.x: Bounded Retry of `UnprocessedItems` with Remaining State

The example assumes inputs are already split into valid chunks of at most 25 write requests without duplicate keys or schema errors.

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

record BatchWriteOutcome(
    Map<String, List<WriteRequest>> stillUnprocessed,
    int attempts
) {}

static BatchWriteOutcome writeWithBackoff(
        DynamoDbClient db,
        Map<String, List<WriteRequest>> input,
        int maxAttempts,
        long deadlineNanos) throws InterruptedException {

    if (maxAttempts < 1 || maxAttempts > 5) {
        throw new IllegalArgumentException("Invalid attempts");
    }

    Map<String, List<WriteRequest>> pending = input;
    int attempts = 0;

    while (!pending.isEmpty() &&
           attempts < maxAttempts &&
           System.nanoTime() < deadlineNanos) {

        BatchWriteItemResponse response = db.batchWriteItem(
            BatchWriteItemRequest.builder()
                .requestItems(pending)
                .returnConsumedCapacity(
                    ReturnConsumedCapacity.TOTAL)
                .build()
        );
        attempts++;

        // Never retry the entire "input" after a
        // partial-success response.
        pending = response.unprocessedItems();

        if (!pending.isEmpty() &&
            attempts < maxAttempts) {
            long maxSleepMs = Math.min(
                500L,
                30L << (attempts - 1));
            long waitMs =
                ThreadLocalRandom.current()
                    .nextLong(maxSleepMs + 1);
            long leftMs = Math.max(
                0L,
                (deadlineNanos - System.nanoTime())
                    / 1_000_000L
            );

            if (leftMs < 1) break;
            Thread.sleep(Math.min(waitMs, leftMs));
        }
    }

    return new BatchWriteOutcome(pending, attempts);
}
```

**Remember:** this code handles **valid partial responses**. When `db.batchWriteItem` throws `ThrottlingException`/`ProvisionedThroughputExceededException` or loses the ACK, never assume `pending` represents only unexecuted writes. When an exception happens before a definitive response, **the outcome may be unknown** depending on error type and request history. Adapters must classify exceptions, account for SDK internal retries, and enforce reconciliation/idempotency before resending the whole batch.

### 15.1. Separating "Incomplete" States in the Worker Layer

A sound worker tracks explicit statuses:

| Status | Evidence | Action |
| --- | --- | --- |
| `PROCESSED_ACKNOWLEDGED` | Valid response and item absent from `UnprocessedItems` | Mark processed per batch contract, keep audit/event ID |
| `UNPROCESSED_RETRYABLE` | DynamoDB listed item in `UnprocessedItems` | Retry that specific item with backoff and budget |
| `UNKNOWN_OUTCOME` | Timeout/reset/incomplete response | Never assume unwritten; look up key/version or idempotent replay |
| `PERMANENT_REJECTED` | Schema/validation/permission error | Do not retry blindly; fix input or config |
| `BUDGET_EXHAUSTED` | Attempts/deadline expired with pending left | Send to DLQ/retry queue or return explicit partial status |

**Never call** `UNPROCESSED_RETRYABLE` `NOT_FOUND`: an unprocessed write differs from a missing key. **Never call** `UNKNOWN_OUTCOME` `FAILED_SURELY`: the client lacks proof of final state.

## 16. Post-Timeout Retries: Idempotency Differs from Partial Responses

A worker sends a BatchWrite, then loses connection before receiving a response. Now **there is no trustworthy `UnprocessedItems` list from that call**. Resending the whole input can execute every Put/Delete a second time.

| Operation Type | Resending Exact Payload | Risk |
| --- | --- | --- |
| `GetItem`/`BatchGetItem` | Re-read data | Usually no write side effects, though values may differ |
| `PutItem` same PK/SK | Replaces item again | May overwrite newer updates, drop attributes, or alter TTL/versions |
| `DeleteItem` same PK/SK | Deletes again | May delete an item recreated since the previous delete |
| `UpdateItem ADD counter :delta` | Adds again | **Not idempotent** |
| `UpdateItem SET state=:sameState` | Looks identical | Must evaluate versions, concurrent writers, timestamps/TTL/side effects |
| `ConditionExpression attribute_not_exists(PK)` | Second call may fail condition | Reconcile whether **the prior request** created the item |
| `TransactWriteItems` with client request token | Built-in API idempotency within supported window | Verify token/payload/version limits per docs; unavailable on BatchWrite |

DynamoDB provides conditional writes for single items and transactions for supported multi-item invariants. **`BatchWriteItem` does not allow per-request `ConditionExpression`.** When business logic strictly requires deduplication or version ordering, choose the slower yet correct write path: conditional `PutItem`/`UpdateItem`, operation-ID checks, or transactions with matching conditions.

### 16.1. Conditional Version Update Example

Suppose a progress item holds integer `version` and the worker receives event version 8. Use a condition to write only when current state is older:

```java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;

UpdateItemRequest request = UpdateItemRequest.builder()
    .tableName("LearningProgress")
    .key(Map.of(
        "PK", AttributeValue.builder()
            .s("TENANT#t1#USER#u42").build(),
        "SK", AttributeValue.builder()
            .s("LESSON#l03").build()
    ))
    .updateExpression(
        "SET #st = :state, #ver = :incoming")
    .conditionExpression(
        "attribute_not_exists(#ver) OR #ver < :incoming")
    .expressionAttributeNames(Map.of(
        "#st", "state",
        "#ver", "version"
    ))
    .expressionAttributeValues(Map.of(
        ":state", AttributeValue.builder()
            .s("COMPLETED").build(),
        ":incoming", AttributeValue.builder()
            .n("8").build()
    ))
    .build();

db.updateItem(request);
```

**Clear semantics:** the condition permits creating/updating if version is missing or below incoming; equal or lower versions are rejected, preventing regression. Still:

- `ConditionalCheckFailedException` can mean a stale event or **first attempt succeeded and this is a retry**; reconcile via `eventId`/payload when identifying the exact request matters.
- If the item has the same version with a different payload, enforce conflict/audit policies; never treat every equality silently as the same operation succeeding.
- Reuse the exact key and version from the original event; never bump versions per retry.
- This snippet is illustrative, omitting auth, deadlines, retry/exception taxonomies, source of truth, and full schemas.
- This is a **conditional `UpdateItem`**, which cannot be placed inside `BatchWriteItem`.

### 16.2. Authoritative Source Boundaries

If Redis caches leaderboards, MongoDB stores profiles, Cassandra holds activity feeds, and Neo4j stores recommendations, a successful DynamoDB `BatchWriteItem` **never confirms** those external stores committed. Use durable outboxes/event logs, operation IDs, idempotent consumers, and reconciliation to sync across stores—never rely on putting client calls inside the same HTTP request.

## 17. Backoff Retries, Throttling, and Request Budgets

DynamoDB can throttle at the table, index, partition, account, or capacity-mode level; SDK v2 runs an **internal retry strategy** per configuration. When the application adds a partial-batch retry loop, account for **both layers** inside the total deadline and attempt budget.

### 17.1. Exponential Backoff with Full Jitter

Illustration:

```text
attempt=1, max delay=min(cap, base * 2^0)
attempt=2, max delay=min(cap, base * 2^1)
attempt=3, max delay=min(cap, base * 2^2)

sleep = random(0, max delay)
```

Jitter prevents synchronized workers waking up together and triggering a **retry storm**. Backoff alone does not guarantee success. If a partition is hot or writes exceed capacity, slow down producers, distribute keys, cap concurrency, or adjust capacity modes.

### 17.2. Semantic Error Classification

| Signal | Interpretation | Action |
| --- | --- | --- |
| `Query` returns `LastEvaluatedKey` | Traversal position remains | Issue cursor and continue as needed within budget |
| `Query` returns `Items=[]`, non-empty LEK | Page yielded no matches, **not finished** | Continue while budget permits |
| `BatchGetItem` returns `UnprocessedKeys` | Unread keys remain | Retry exact subset with backoff |
| `BatchWriteItem` returns `UnprocessedItems` | Unprocessed Puts/Deletes remain | Retry exact subset with backoff |
| `ProvisionedThroughputExceededException`/`ThrottlingException` | Throttling | Bounded SDK/app retry policy; shed load |
| `ValidationException` | Invalid request/schema or format quota exceeded | Fix request, never retry unchanged infinitely |
| `AccessDenied`/auth error | Missing permissions or invalid credentials | Fix IAM/config; never leak secrets to clients |
| Network timeout/reset, response lost | Outcome may be unknown | Reconcile and retry only when idempotent |
| `ConditionalCheckFailedException` | Condition failed on a valid call | Business conflict or duplicate event; reconcile IDs |
| Deadline exhausted with pending left | Workload incomplete | Return partial status or enqueue retry, never claim full success |

Match AWS SDK exception types and retryable/throttling metadata; never parse message strings rigidly. Never downgrade conditional writes to BatchWrite just because batch throughput looks appealing when business invariants forbid it.

### 17.3. Budgeting the End-to-End Deadline

Suppose an API has a 1,200 ms deadline:

```text
Validation, auth, cursor decode:   100 ms
Connection/queue allowance:         50 ms
DynamoDB and retry budget:         850 ms
DTO mapping + response:            100 ms
Safety margin:                     100 ms

Total:                            1200 ms
```

Multi-page `Query` loops or multi-attempt `BatchWriteItem` retries must fit inside the datastore slice. Never configure a 1-second per-call timeout, run 5 calls + backoff, and expect to meet a 1.2-second SLO.

Background imports can allow longer deadlines, yet still require checkpoints/quotas, max in-flight caps, retry queues, and controlled shutdown. Returning fewer items before deadline does not automatically mean a data error; distinguish **business/budget limit reached** from **end of query reached**.

## 18. Capacity, Cost, and Hotspots During Heavy Pagination

Pagination splits work across calls without eliminating total read cost. A `Query` returning 10 post-filter items after evaluating 1,000 items still consumes RCUs for the data read. A full-table `Scan` job can burn read capacity and degrade online API latency.

### 18.1. Read Capacity Depends on Item Size and Consistency

DynamoDB bills reads by item size and consistency mode. Separate:

- **Evaluated item count** (`ScannedCount`).
- **Post-filter item count** (`Count`).
- **Consumed capacity** (`ConsumedCapacity` and service metrics).
- **Returned bytes** and network/serialization cost.
- **Page/call count** and p95/p99 latency.

These metrics measure different units and never substitute for one another.

Examples:

| Scenario | Returned | Read/Evaluated | Impact |
| --- | --- | --- | --- |
| `Query` by `PK`, no filter, 20 small items | 20 items | 20 items | Relatively narrow read path |
| `Query PK` + 1/100 selective filter | 20 items | Potentially thousands across pages | High RCU and latency |
| Full-table `Scan` filtering tenant | 20 items | Potentially huge items across other tenants | Expensive and over-broad read scope |
| `BatchGet` 100 known keys | Up to 100 items | Exact key set; may partial/unprocess | Efficient when PK/SK known; not a Query substitute |
| `BatchWrite` 25 Puts/Deletes | 0 returned data items | Up to 25 mutations; may partial | Bills WCU per item; not whole-batch atomic |

`ReturnConsumedCapacity=TOTAL` or `INDEXES` exposes per-call consumption where supported, helping spot high-cost filtered queries or batch workers hitting hot partitions.

### 18.2. "Many Pages" Does Not Automatically Mean Wrong Design

A legitimate report/export may traverse millions of items. Problems occur when running unbounded traversals inside 200 ms HTTP requests or letting background jobs starve online capacity. For valid batch jobs:

1. Prefer **`Query`** by partition/bucket when access patterns match.
2. On full-table `Scan`, apply **rate limiters**, checkpoints, and planned parallel segments if needed.
3. Cap **concurrency, in-flight pages, bytes, and RCU/WCU** within budget.
4. Persist stop/resume cursors **durably** with matching permissions and schema versions.
5. Watch CloudWatch metrics, throttling reasons, consumed capacity, and pending drain rates.
6. Never starve online services with un-bulkheaded background exports.

High table-level read/write quotas do not mean a single hot partition key can reach that throughput. Key design governs load spread; raising retries/concurrency against a throttled partition usually makes things worse.

## 19. Observability: Knowing Whether You Are Advancing, Retrying, or Stuck

An effective dashboard separates **cursor progress** from **pending batch drain**:

| Metric/Log (Controlled Labels) | Meaning |
| --- | --- |
| `queryServiceCallsPerApiRequest` | How many service pages one UI request calls |
| `lastEvaluatedKeyPresentRate` | Frequency of results returning a continuation key |
| `emptyPageWithCursorRate` | Whether filters drop entire pages |
| `scannedCount / max(Count,1)` | Filter selectivity and read amplification signal |
| `consumedCapacityUnits` | Actual read/write units by operation/table/index |
| `queryLatency p50/p95/p99` | Tail latency across `Query` calls |
| `batchGetUnprocessedKeys` | Unread keys / remaining backlog |
| `batchWriteUnprocessedItems` | Unwritten Put/Delete backlog |
| `retryAttempts`, `backoffMs` | Retry amplification and wait time |
| `throttlingErrors` by table/index/reason | Pinpoints overload, quotas, or hot partitions |
| `deadlineExhausted` | How many requests/jobs stopped incomplete |
| `unknownWriteOutcomes` | How many mutations need reconciliation |
| `cursorInvalid/Expired/ScopeMismatch` | Stale/wrong client tokens or potential tampering |
| `readModelLagVersion` | DynamoDB projection lag behind authoritative source |
| `pendingQueueAge` | How long unprocessed batch items wait for retry |

Never place raw `PK`, `SK`, `userId`, `tenantId`, or cursors in high-cardinality metric labels or plaintext logs. For troubleshooting, log **request ID, operation name, query fingerprint, attempt, and pending counts** (never secrets or raw tokens) per data policies.

### 19.1. Separate Business Metrics from Technical Metrics

A response `Count=4` means 4 items in the current **service page** after filtering—not "4 completed lessons across the user's lifetime". Accurate business totals require querying all relevant partitions, maintaining aggregates/projections, or using analytics stores. `ScannedCount` is not unique user count.

## 20. Testing Pagination and Partial Responses

Unit tests can exercise cursor/pending loops via fake clients or stubs, yet integration tests against DynamoDB/SDK with realistic payloads and throttling remain essential. Testing "3 items with Limit 25" never proves 1 MB pages or partial batch retries work properly.

| Scenario | Setup | What to Assert |
| --- | --- | --- |
| 3-page Query | Stub `LEK K1, K2, empty` | Sends exact `ExclusiveStartKey` and stops after K2 |
| Empty Query page | `Items=[]` with non-empty `LEK` | Loop does not stop early |
| Page matches `Limit` | `Items.size()==limit`, empty LEK | Stops cleanly without extra call |
| Non-empty LEK followed by empty final page | Page 1 has LEK | Never promises next page has matches |
| Low-selectivity filter | 100 evaluated, 2 matched | Measures `Count`/`ScannedCount` and service call budget |
| Page hitting 1 MB | Large items exceeding 1 MB | DynamoDB splits page and returns LEK cleanly |
| Cross-tenant cursor | t1's token sent as t2 | Rejected before calling DynamoDB |
| Tampered cursor (1-byte flip) | Invalid HMAC/AEAD | Rejected, tampered key never used |
| Expired cursor or changed query fingerprint | Old token or altered index/filter | Clear cursor error, query skipped |
| Concurrent insert between page 1 and 2 | New activity SK ahead of cursor | Follows load-more contract without promising snapshot |
| GSI eventual consistency | Item written to table, index lags | Never promises read-your-writes on GSI |
| Multi-segment Scan | Segment 0/1 have separate LEKs | Continuation keys never mixed across segments |
| BatchGet partial | 10 keys, 7 items, 2 unprocessed | Retries only the 2 keys; remaining 1 may be not-found |
| BatchGet shuffled order | Reversed response order | Correlates by PK/SK, never array index |
| BatchGet > 100 keys | 101 keys | Client chunks instead of sending oversized request |
| BatchWrite > 25 items | 26 WriteRequests | Client chunks cleanly |
| Duplicate key in batch | Two Puts sharing key | Validated upfront, validation error not retried |
| Oversized payload | Item >400 KB / request >16 MB | Fails validation, never retried endlessly |
| Provisioned throttling | Throttled test environment | Backoff/jitter without busy loops |
| Hot partition | Heavy writes on same PK pattern | Observes unprocessed/latency; rate limiter throttles load |
| Retry exhaustion | Pending remains after N attempts | Returns partial/queues remainder with alert |
| Client canceled | Thread interrupt/shutdown | Pending preserved; controlled stop |
| Post-`PutItem` timeout | Drop response after server write | `UNKNOWN_OUTCOME`, never blindly overwrites newer state |
| Conditional version update | Event v8 before v7 | No regression; separates duplicates from conflicts |
| Max retry budget | Pending stalls across N attempts | Returns partial/queues remainder and alerts |
| Retry storm | Concurrent workers hit throttling | Backoff+jitter and concurrency caps hold |
| Projection omits PK/SK | BatchGet projection lacks full keys | Mapping fails fast; projection fixed |
| Cross-store source/projection | Source v8, DynamoDB projection v7 | Freshness/checkpoints and replay work |

### 20.1. Testing Pagination Loop Correctness

A fake DynamoDB service returns three sequential responses:

```text
Page 1:
  Items=[a,b]
  LEK=K1

Page 2:
  Items=[]
  ScannedCount=10
  LEK=K2

Page 3:
  Items=[c]
  LEK={}
```

Expected output: `[a,b,c]` when caller wants all within budget; `ExclusiveStartKey` passed as `K1`, then `K2`. Stopping on page 2 because `Items.isEmpty()` loses `c`. Repeating page 1 by forgetting `ExclusiveStartKey` loops infinitely or duplicates items.

### 20.2. Testing Partial Batch Retries

```text
BatchWrite request: [A,B,C,D,E]
Response 1:
  UnprocessedItems = [B,E]

Retry request:
  [B,E] (excluding A,C,D)

Response 2:
  UnprocessedItems = [E]

Retry request:
  [E]

Response 3:
  UnprocessedItems = []
=> Complete per observed responses
```

Tests must assert **the exact request list sent on each retry**, not merely attempt count. If `E` still remains after attempt 3, the adapter must return `stillUnprocessed=[E]` without dropping it. The worker can persist `E` in a durable retry queue to finish later, avoiding claiming "all events written" prematurely.

## 21. Scenario Exercise: Progress Dashboard and Event Ingestion

The learning platform has two APIs:

**Flow A — Dashboard:** Java reads `u42`'s activities in `LearningActivity` under `PK=TENANT#t1#USER#u42`, timestamp + event-ID `SK`, descending. The UI wants **20 `LESSON_COMPLETED` events** with a Load More button. Data contains many `LESSON_VIEWED` events, so filtering retains ~1 in 10.

**Flow B — Import:** A consumer reads 80 events from an authoritative source and uses `BatchWriteItem` to write the DynamoDB read model. After a 25-item batch, the response returns 4 PutRequests in `UnprocessedItems`. Occasionally the consumer times out after the service already processed some PutRequests. Events carry `eventId` and `version`.

### 21.1. Design Questions

1. Distinguish `Query` and `BatchGetItem`: which must the dashboard API pick and why?
2. Why does `Limit=20` with a filter not guarantee returning 20 items?
3. Explain how `Count=2`, `ScannedCount=20`, and non-empty `LastEvaluatedKey` coexist.
4. A page has `Items=[]` while `LEK K2` is non-empty—what should Java do?
5. Write an SDK v2 method taking `Map<String,AttributeValue>` and returning `items+nextKey` for **one** Query.
6. Why can a draining paginator loop make the Load More API consume thousands of RCUs?
7. Design an HTTP `nextCursor` protecting against tampering and binding tenant, user, query/filter/sort/index, and TTL.
8. If the UI switches filter from `LESSON_COMPLETED` to `LESSON_VIEWED` while passing the old cursor, what should the server do?
9. If a new activity is inserted ahead of the cursor while the user is on page 2, is the user guaranteed to see it?
10. If the read target is a GSI, can you request strongly consistent reads?
11. When `Scan` uses 4 segments, why does each segment need its own checkpoint and continuation key?
12. With 80 events, what is the minimum initial number of BatchWrite calls respecting the 25-operations/request limit?
13. After `BatchWriteItem` returns 4 unprocessed items, may you resend all 25? Why?
14. If the BatchWrite response drops completely, is there an `UnprocessedItems` list telling you which items failed to write?
15. Why can retrying a Put at the same key overwrite an event with a newer version?
16. Distinguish unprocessed events, BatchGet not-found keys, and unknown-outcome events.
17. With event v8 arriving before v7, propose an `UpdateItem ConditionExpression` preventing regression.
18. Design retries with max attempts, full jitter, overall deadline, and DLQ/retry queue.
19. Which metrics reveal filters scanning excessive data, batches failing to drain, or cursor abuse?
20. Design 5 integration tests covering empty pages with LEK, partial batches, timeouts, GSI lag, and tenant isolation.

### 21.2. Solution Hints

- **Dashboard:** use `Query` by `PK` and `SK`, keeping `LastEvaluatedKey` as the cursor. `Limit` sets the pre-filter evaluation cap; multiple service pages may be needed within `maxServiceCalls`, capacity, and deadline budgets.
- **HTTP cursor:** opaque signed/encrypted token bound to authenticated tenant, query fingerprint, and TTL; never accept raw client-constructed LEK maps.
- **Import:** 80 PutRequests take at least **4 initial batches** (25+25+25+5) assuming valid payloads within quotas. When 4 unprocessed return, retry **only those 4** after backoff.
- **Unknown outcome:** lost response does not mean no Puts landed. When version integrity matters, use conditional `UpdateItem` or transactions/event-safe models instead of unconditional batch Put overwrites.
- **GSI:** eventual consistency means no read-your-writes guarantees while projectors/indexes lag. Read the authoritative source when strict freshness is mandatory.
- **Testing:** mock/stub responses for `LEK` and `UnprocessedItems`; test against real services for quotas, sort keys, schemas/indexes, and concurrent mutations.

## 22. Release Checklist for Java–DynamoDB

1. **Access pattern:** querying by PK/SK/index or scanning the table? Misusing BatchGet?
2. **Trust anchor:** tenant and partition key derived from auth context rather than caller input?
3. **Page semantics:** accounted for 1 MB/page, pre-filter `Limit`, and per-call `Count`/`ScannedCount`?
4. **Continuation:** passing full `LastEvaluatedKey` into `ExclusiveStartKey` with identical query shape?
5. **Stopping rule:** treating traversal as finished only when LEK is empty, handling empty pages with LEK?
6. **UI limits:** bounded service calls/bytes/RCU without dropping trailing items behind a cursor?
7. **Paginators:** aware request `limit` does not cap total items pulled by an auto-paginator?
8. **Cursors:** opaque, HMAC/AEAD protected or server-state, TTL, version, scope, and query fingerprint?
9. **Mutating data:** snapshot/freshness contract documented with duplicate/gap handling during concurrent writes?
10. **Indexes:** GSIs eventual only; queries verified against right table/index and key mappings?
11. **Scans:** avoided in online requests, parallel scans bounded, per-segment checkpoints saved?
12. **BatchGet:** ≤100 keys/call, reads `UnprocessedKeys`, maps Responses by PK/SK rather than order?
13. **BatchWrite:** ≤25 operations/call, ≤16 MB, never used for UpdateItem/conditional writes?
14. **Partial success:** retries **only the unprocessed subset** from valid responses?
15. **Unknown outcome:** on lost write replies, idempotency/operation IDs/versions reconcile state?
16. **Retries:** exponential backoff + jitter, attempt caps, deadlines, avoiding SDK/app double retries?
17. **Overload:** bulkheads, rate limiters, bounded queues, hot partition and throttling monitoring?
18. **Consistency:** distinguished base-table/LSI strong reads from GSI eventual reads?
19. **Capacity:** monitoring `ConsumedCapacity` and RCU/WCU rather than returned item count alone?
20. **Security:** never logging raw cursors, key-bearing tokens, or sensitive learner data?
21. **Testing:** covered empty pages, LEK not promising matches, partial batches, throttling, concurrency, and timeouts?
22. **Architecture:** clear whether DynamoDB is source of truth or a read model from MongoDB/Redis/Cassandra/Neo4j with replay/reconciliation?

## 23. Conclusion

**Continuation-key pagination and partial-response handling are two mandatory skills for Java–DynamoDB integration, yet they are distinct mechanisms.** For `Query`/`Scan`, `LastEvaluatedKey` marks a **traversal cursor**, passed into `ExclusiveStartKey` under the exact same query shape. An empty page does not prove traversal ended, `Limit` caps items evaluated pre-filter, and a non-empty `LastEvaluatedKey` does not guarantee matching items remain ahead.

For `BatchGetItem`/`BatchWriteItem`, successful responses can contain **`UnprocessedKeys`/`UnprocessedItems`**. Retry only the unprocessed subset with exponential backoff, attempt/deadline caps, and RCU/WCU monitoring. When a **response drops completely** after a write, separate `UNKNOWN_OUTCOME` from confirmed partial responses—never assume the server rolled back. Writes needing version safety or deduplication require conditional writes, operation IDs, transactions, or proper event models instead of unconditional BatchWrite overwrites.

A reliable Java–DynamoDB adapter **returns full continuation state to callers, never drops unprocessed work, avoids retries causing duplicate effects, and prevents unbounded read loops from draining capacity**. Alongside MongoDB, Redis, Cassandra, and Neo4j in this module, every projection also requires a clear source of truth, freshness contract, and replay/reconciliation independent of API pagination.

### Official References

- Amazon DynamoDB Developer Guide — Paginating table query results: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.Pagination.html
- Amazon DynamoDB API Reference — Query, LastEvaluatedKey, Count/ScannedCount: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_Query.html
- Amazon DynamoDB Developer Guide — Scan: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Scan.html
- Amazon DynamoDB API Reference — BatchGetItem, UnprocessedKeys, 100/16 MB limits: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchGetItem.html
- Amazon DynamoDB API Reference — BatchWriteItem, UnprocessedItems, 25/16 MB limits and retries: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchWriteItem.html
- AWS SDK for Java 2.x — Using paginated results: https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/pagination.html
- DynamoDB Developer Guide — Programming DynamoDB with Java SDK 2.x: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ProgrammingWithJava.html
- Amazon DynamoDB Developer Guide — Working with items and attributes: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html
- DynamoDB Developer Guide — Best practices for querying and scanning: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-query-scan.html
