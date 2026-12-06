# Access-Pattern Design and Non-Key Query Limits

A Java training platform stores millions of course enrollment orders in Amazon DynamoDB. APIs commonly need to: fetch an order by code within an organization; list this month's orders chronologically; display pending orders; and occasionally look up orders by buyer email. If the engineering team creates a table with only **orderId** as the key and writes every query from a generic repository, the remaining APIs easily fall into full-table **Scans** or **FilterExpressions** over huge numbers of items. Results may look fine with ten test records, yet become expensive and slow at millions of items.

**DynamoDB is designed from access patterns first, not from a list of Java object fields.** One table can hold multiple item types; keys and indexes determine which queries can be routed efficiently. Adding post-read filter conditions does not equate to creating a new access path.

This lesson belongs to the **DynamoDB** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, along the path exploring how Java applications access NoSQL document, key-value, wide-column, and graph models. Alongside MongoDB, Redis, Cassandra, and Neo4j, DynamoDB provides an important example of a key-value/document store operated as a managed service: you must choose APIs, drivers/SDKs, and data models based on query constraints, consistency, indexing, scaling, transactions, and failure modes.

After this lesson, you will be able to:

- Gather and prioritize **access patterns**, and determine which key inputs are available in each API.
- Distinguish **partition key**, **sort key**, **GetItem**, **Query**, **Scan**, and **FilterExpression**.
- Design keys with tenant scope, time buckets, and tie-breakers to serve ordered queries.
- Choose **GSI** and **LSI** based on requirements, weighing throughput, lag, and consistency trade-offs.
- Explain why Query has a **1 MB per-page limit**, and why an empty page can still return a **LastEvaluatedKey**.
- Use **AWS SDK for Java 2.x** to read via GetItem/Query, paginate, and perform conditional writes.
- Identify **hot partitions**, RCU/WCU costs, redundant index designs, multi-tenant issues, and multi-item updates.
- Build integration tests for queries, pagination, uniqueness, eventual consistency, and failures.

## 1. Access Patterns Are the Specification of a DynamoDB Table

Before writing entities, ask:

1. **Who calls the API?** Are there organization/tenant boundaries and roles?
2. **What inputs are available?** Org ID, order ID, month/day, status, time range?
3. **Is the result a single item or a list?** Does it need chronological sorting?
4. **What are the bounds?** 20, 50, or millions of items? Is there pagination?
5. **Read/write frequency, SLA, and consistency?** Must newly written data appear immediately on every screen?
6. **Volume and load distribution?** Can one large tenant account for most requests?
7. **On state transitions, what data must update together?**

Example requirements for an **Orders** service:

| Code | API/Access Pattern | Inputs Actually Available | Result | Frequency | Requirements |
| --- | --- | --- | --- | --- | --- |
| **AP1** | View one order | tenantId + orderId | One order | Very high | Avoid scanning, protect tenant |
| **AP2** | Monthly order list | tenantId + yyyyMM | 50 orders/page | High | Newest first |
| **AP3** | List by status | tenantId + status + yyyyMM | 50 orders/page | High | Tolerates slight lag if dashboard |
| **AP4** | Orders across multiple months | tenantId + set of buckets | Multiple pages | Medium | Limit fan-out and total results |
| **AP5** | Search by customer email | tenantId + email | One or more orders | Low | Clear PII rules and index only if truly needed |
| **AP6** | Full transaction report | Date range/system-wide | Large volume | Scheduled | Never run unbounded Scan in a request |

This table immediately shows **orderId-only** does not satisfy AP2/AP3. Likewise, **tenantId + month** does not automatically satisfy AP1 if the API only knows orderId and not month. Each access pattern requires an explicit access path: base table key, index, lookup item, or a separate reporting pipeline.

### 1.1. Access-Pattern Design Is Not "Index Every Field"

DynamoDB does not offer the same arbitrary query optimizer model as a SQL query planner with general joins and indexes. **FilterExpression does not turn a regular column into an efficiently searchable key**. A GSI adds an access path, but requires writes/throughput/storage and GSI data can lag behind the base table.

**Not every search requirement belongs in the same table.** For full-text search, large-scale aggregations, or multi-dimensional reporting, the right solution is sometimes a dedicated datastore/search index or a separate projection/batch pipeline with a sync strategy.

## 2. Partition Key and Sort Key Determine Query Capability

A DynamoDB table has a **primary key** in one of two forms:

- **Simple primary key:** **partition key** (hash key) only. One partition key value identifies one item.
- **Composite primary key:** **partition key + sort key**. This pair identifies one item; multiple items can share a partition key while having different sort keys.

Example:

~~~text
PK = ORG#org-42#MONTH#202611
SK = ORDER#2026-11-29T09:17:04.123Z#order-100

PK = ORG#org-42#MONTH#202611
SK = ORDER#2026-11-28T15:04:10.000Z#order-099

PK = ORG#org-99#MONTH#202611
SK = ORDER#2026-11-29T11:00:00.000Z#order-300
~~~

For a table with PK/SK:

| Operation | Condition | Characteristics |
| --- | --- | --- |
| **GetItem** | Supply **both exact PK and SK** | Reads one item by full key |
| **Query** | **PK = value**; optional condition on SK | Reads items in one key partition, ordered by sort key |
| **Scan** | No partition key needed | Traverses items on table/index, can be very costly |
| **FilterExpression** | Filters data after the Query/Scan read step | Does not reduce items read for read capacity billing |

In a **Query**, the key condition expression always requires an **equality comparison on the partition key**. The sort key (if present) supports conditions such as equality, range comparisons, **BETWEEN**, or **begins_with** according to the appropriate data type/syntax. You cannot replace **PK = :pk** with **PK LIKE '%foo%'**, nor automatically query all PKs sharing a prefix from the base table key.

### 2.1. Sort Keys Are Byte-Ordered Strings, Not Free-Form Search

If using a String sort key for time, normalize timestamps:

~~~text
ORDER#2026-11-29T09:17:04.123Z#order-100
ORDER#2026-11-29T09:17:04.123Z#order-101
ORDER#2026-11-30T00:00:00.000Z#order-102
~~~

Choose **UTC**, fixed digit counts, and one canonical representation so lexicographic order matches chronological order. The trailing **orderId** acts as a tie-breaker when two orders are created in the same millisecond.

Do not mix **+07:00**, **Z**, and varying millisecond widths and assume string order equals absolute time order. If you want numbers, you can store epoch timestamps in a Number sort key, though prefix and ID concatenation must change; pick one consistent format.

### 2.2. Logical Grouping Does Not Equal One Physical Partition

Items with the same **partition key** form a logical item collection; DynamoDB maps data to internal physical partitions and can adjust as it scales. Still, **an overly hot key value can cause throttling/hotspots**. Never assume every tenant should share a single PK just because the system auto-scales.

## 3. A Practical Design for AP1, AP2, and AP3

To serve multiple requirements without scanning, we use **one CourseOrders table** holding two item types and one **GSI1**. This is an illustrative option, not the only schema.

### 3.1. OrderSummary Item for Monthly Lists

~~~text
PK        = ORG#<tenant>#MONTH#<yyyyMM>
SK        = ORDER#<createdAtUtc>#<orderId>
entity    = OrderSummary
tenantId  = <tenant>
orderId   = <orderId>
createdAt = <ISO-UTC>
status    = PENDING
totalCents = 125000

GSI1PK    = ORG#<tenant>#STATUS#PENDING#MONTH#<yyyyMM>
GSI1SK    = ORDER#<createdAtUtc>#<orderId>
~~~

**AP2:** Query the base table with **PK = ORG#org-42#MONTH#202611**, sort key condition **begins_with(SK,'ORDER#')**, and **ScanIndexForward=false** to reverse order.

**AP3:** Query **GSI1** with **GSI1PK = ORG#org-42#STATUS#PENDING#MONTH#202611**, retrieving newest items first by **GSI1SK**.

Putting tenantId in both the base PK and GSI1PK ensures index queries always start scoped to a tenant. This **does not replace user authorization checks**, but avoids system-wide status GSIs that easily become hot or mix organization data.

### 3.2. OrderLocator Item for orderId Lookup

Because AP1 only has tenantId and orderId without month/createdAt, we store a separate lookup item:

~~~text
PK          = ORG#<tenant>#ORDER#<orderId>
SK          = META
entity      = OrderLocator
tenantId    = <tenant>
orderId     = <orderId>
monthBucket = <yyyyMM>
createdAt   = <ISO-UTC>
status      = PENDING
totalCents  = 125000
~~~

**AP1:** GetItem with exact **PK=ORG#org-42#ORDER#order-100**, **SK=META**. If the locator only holds keys pointing to the summary, a second GetItem can fetch full details. If the locator holds all attributes needed by the detail screen, one read suffices at the cost of duplicated data.

**Trade-off:** when creating an order, both locator and summary must be written. DynamoDB **TransactWriteItems** can execute a supported group of operations across items within DynamoDB's transaction scope, though not for free in cost, latency, and service limits. If one side succeeds and the other fails under two independent PutItem calls, data can diverge. Use a transaction or a projection workflow with reconciliation based on requirements.

### 3.3. Access Path Diagram

~~~mermaid
flowchart TD
    A["AP1: tenant + orderId"] --> B["GetItem: OrderLocator"]
    C["AP2: tenant + month"] --> D["Query: CourseOrders PK"]
    E["AP3: tenant + status + month"] --> F["Query: GSI1PK"]
    B --> G["Order details"]
    D --> H["List by createdAt"]
    F --> I["List by status"]
    J["AP4: multiple months"] --> K["Multiple bounded Queries + merge"]
~~~

### 3.4. Is a Single Table with Multiple Entity Types Complex?

Yes. This is **single-table design**: sharing PK/SK with prefixes to serve multiple access patterns. It can reduce the number of tables/systems to manage and help keep transactions within one table, but it demands strict contracts on:

- Prefixes, item types, and schema versions.
- Which attributes are required on OrderLocator vs OrderSummary.
- Who writes each item type; on status changes, how both copies are updated/reconciled.
- Which GSI applies to which item type.
- TTL, retention, backfill, and migration.

Not every problem should use a single table. If a module is small and access patterns are simple, multiple clear tables can be easier to operate. **Minimizing table count is not a goal that replaces query efficiency and reliability.**

## 4. Query vs Scan: The Key Point About Non-Key Limits

In DynamoDB:

~~~text
Query:
  KeyConditionExpression (uses keys to select read range)
     -> read items by key/index
     -> apply FilterExpression (if any)
     -> return results

Scan:
  read part or all of a table or index
     -> apply FilterExpression (if any)
     -> return results
~~~

Suppose one month has **200,000 orders** for an organization, of which only **500 orders** have status=PENDING.

| Option | Query | Data Examined |
| --- | --- | --- |
| **Table Query + Filter** | PK=tenant-month, filter status=PENDING | May have to read huge numbers of monthly items before filtering |
| **GSI1 Query** | GSI1PK=tenant-status-month | Routes directly to the status item group |
| **Scan + Filter** | No PK, filter tenant/status | May have to read across many organizations/months |

**FilterExpression is applied after the key-based read step**, so it does not reduce read capacity consumed to read those items. It can shrink the returned payload, yet does not turn Query into an index lookup on a non-key field. Similarly, **ProjectionExpression** limits returned attributes without reducing the RCU cost of read data under DynamoDB's item-size billing rules.

### 4.1. KeyConditionExpression and FilterExpression Syntax

Example of a key-valid Query:

~~~text
KeyConditionExpression:
  #pk = :partition AND begins_with(#sk, :prefix)

ExpressionAttributeNames:
  #pk -> PK
  #sk -> SK

ExpressionAttributeValues:
  :partition -> "ORG#org-42#MONTH#202611"
  :prefix    -> "ORDER#"
~~~

With an added filter:

~~~text
FilterExpression:
  #status = :status

ExpressionAttributeNames:
  #status -> status

ExpressionAttributeValues:
  :status -> "PENDING"
~~~

Query still **reads by PK and SK first**, and only then filters status. If status is a frequent criterion, evaluate a **GSI or a different item layout**.

### 4.2. What KeyConditionExpression Cannot Do

Several requirements **cannot be directly translated** into a Query on the sample table:

- "Find all orders whose email contains domain example.com" when email is not a key/index.
- "Get all PENDING orders across all tenants" without a dedicated access path.
- "Find total amount greater than 500,000, sorted descending by value" when amount is not in an appropriate key/index.
- "Search by a substring in the middle of orderId" which is neither key equality nor begins_with on SK.
- "Read a single orderId from the tenant-month summary table" when the request lacks month/createdAt.

Do not patch these cases by adding **FilterExpression** and hoping the database discovers an index. Redefine API inputs, add a locator/GSI, use a projection table, or use another query/search engine.

## 5. How GSIs and LSIs Add Access Paths

A **Global Secondary Index (GSI)** has its own partition key and sort key (sort key is optional), which can differ from the base table's keys. A **Local Secondary Index (LSI)** shares the base table's partition key but has an alternate sort key.

| Criterion | GSI | LSI |
| --- | --- | --- |
| Partition key | Can differ from base table | **Same** as base table |
| Sort key | Optional, can differ | Requires an index sort key |
| Creation time | Can be added after table exists per service capability | Must be defined at table creation |
| Consistent read | **Eventual consistency** for GSI | Can be strong or eventual like table reads, per API |
| Capacity/throughput | Uses separate index read/write capacity per capacity mode | Reads use table capacity, with specific item-collection limits |
| Projection | KEYS_ONLY, INCLUDE, ALL | Similar; LSI can fetch unprojected attributes from table at cost |
| Read by tenant+status+month | Yes, if GSI key is designed accordingly | Only if the base partition key already shares the same key |

### 5.1. A GSI Is Not a Unique Index

A GSI allows **multiple items with the same GSI partition/sort key value**; it does not enforce SQL-style uniqueness constraints. If orderId must be unique per tenant, use a **conditional write on the locator item** or another uniqueness control mechanism. Do not check "Query GSI returns no item" and then Put assuming create-only is safe under concurrent writes.

### 5.2. Sparse GSI

Only items having the required GSI key attributes are included in the index. You can create a **sparse index**: assign GSI1PK/GSI1SK only to items of the needed entity type or statuses that need searching.

For example, only PENDING order summaries have GSI1PK:

~~~text
PENDING OrderSummary:
GSI1PK = ORG#org-42#STATUS#PENDING#MONTH#202611
  GSI1SK = ORDER#2026-11-29T09:17:04.123Z#order-100

COMPLETED OrderSummary:
  No longer has GSI1PK/GSI1SK (under PENDING-only index design)
~~~

Thus Querying GSI1 for PENDING needs no status FilterExpression. However, the status update path must **correctly add/remove GSI key attributes**; index data updates asynchronously, so an item that just transitioned is not guaranteed to appear/disappear immediately in GSI results.

Do not mix two GSI designs in the same adapter without declaring the contract: a full status index and a sparse PENDING-only index have different update and query semantics.

### 5.3. Projection: What Can a GSI Return?

Three common projection types:

- **KEYS_ONLY:** mandatory table/index keys.
- **INCLUDE:** keys plus declared non-key attributes.
- **ALL:** all item attributes.

**A GSI Query only reads data projected into the index.** If the UI requires payload fields missing from the projection, additional GetItem calls to the base table by PK/SK may be needed; do not assume DynamoDB automatically fetches unprojected attributes from the base table during a GSI Query. Conversely, an **LSI** can fetch unprojected attributes from the base table when requested, changing read cost.

The cost of **ALL** can be high when items carry wide payloads: the index consumes extra storage and write capacity. For lists, small fields like orderId, status, createdAt, and totalCents usually suffice.

### 5.4. LSIs Have an Item Collection Constraint

When a table has an LSI, DynamoDB enforces a **10 GB size limit per partition-key item collection** per service rules. Do not pick **PK = ORG#big-tenant** and store years of data in one item collection when an LSI is needed. Time buckets help split data, though they complicate cross-month queries.

## 6. Monthly Query and GSI with Example Data

Suppose:

~~~text
Base table CourseOrders

PK=ORG#org-42#MONTH#202611
  SK=ORDER#2026-11-29T09:17:04.123Z#order-100
  SK=ORDER#2026-11-28T08:15:00.000Z#order-099
  SK=ORDER#2026-11-20T12:00:00.000Z#order-080

GSI1 (on OrderSummary):
GSI1PK=ORG#org-42#STATUS#PENDING#MONTH#202611
  GSI1SK=ORDER#2026-11-29T09:17:04.123Z#order-100
  GSI1SK=ORDER#2026-11-20T12:00:00.000Z#order-080
~~~

On the base table, **Query PK** fetches all November orders; **ScanIndexForward=false** returns them in descending SK order. On **GSI1**, Querying GSI1PK retrieves only indexed PENDING orders sorted by GSI1SK.

Both queries can observe different results briefly after a status change, because **GSIs only support eventual consistency**. When an API must verify status right after a payment operation, read the base table/locator as appropriate and check authoritative state rather than assuming the GSI dashboard updated instantly.

## 7. 1 MB, Limit, and LastEvaluatedKey: Paginating Properly

DynamoDB **Query and Scan process up to about 1 MB of data per response page before filtering**, or stop earlier at **Limit** evaluated items, whichever comes first.

Distinguish:

| Attribute/Concept | Meaning |
| --- | --- |
| **Limit = 50** | Caps **items evaluated** in one operation before FilterExpression; does not guarantee 50 matching items |
| **FilterExpression** | Drops items post-read, potentially producing pages with few or 0 items |
| **Count** | Number of items returned after filtering in one response |
| **ScannedCount** | Number of items evaluated before filtering in one response |
| **LastEvaluatedKey** | Position to continue from if more data may remain; not a business ID |
| **ExclusiveStartKey** | Continuation key for the next page request |
| **1 MB/page** | Data size limit per operation, not a fixed row count |

Example: Query with **Limit=50** on a partition with hundreds of orders, where only 3 of the first 50 items match status=PENDING. The response can return **Count=3**, **ScannedCount=50**, and a non-empty **LastEvaluatedKey**. If all 50 items are filtered out, **items can be empty while LastEvaluatedKey is still present**. Stop only when DynamoDB's pagination/continuation rules indicate traversal is complete.

~~~mermaid
flowchart TD
    A["Query PK = tenant-month"] --> B["Read up to 1 MB or Limit items"]
    B --> C["Apply FilterExpression"]
    C --> D["Return items + Count + ScannedCount"]
    D --> E{"LastEvaluatedKey present?"}
    E -- "Yes" --> F["Next request with ExclusiveStartKey"]
    F --> B
    E -- "No" --> G["End traversal"]
~~~

### 7.1. One UI Page Does Not Always Equal One Query

If the UI requests **25 items matching a filter**, yet each page returns only 2 or 3 items due to a selective filter, the backend must decide:

- Return the actual items found along with the continuation token.
- Or loop additional Queries within a **budget of call count/bytes/deadline** until 25 are gathered, preserving the exact continuation token and respecting limits.
- Better yet, if the access pattern is common, design a GSI to minimize filtering.

Never write an unbounded "loop until 25 found" loop: it can read nearly the entire table and cause an RCU storm inside a single HTTP request.

### 7.2. A Page Token Is Not Proof of Authorization

**LastEvaluatedKey** can contain PK/SK and identifying details. Never return a raw token if clients could tamper with it to access another tenant/index/query without verification.

A secure API typically issues an opaque or signed continuation token bound to:

- the authorized tenantId;
- access pattern, index, bucket, sort direction, and filter;
- page size/limits, token expiration timestamp;
- the **LastEvaluatedKey** data needed to reconstruct the request.

Before reading the next page, validate the token and authorization again. A token does not create a snapshot; items added, deleted, or modified between pages can affect results. If exact once-only full export is required, use job-level checkpoints/idempotency instead of treating paging state as a transactional snapshot.

## 8. Java: Normalizing Keys with a KeyFactory

An application should not scatter key string concatenation across controllers, services, repositories, and scheduled jobs. A **KeyFactory** builds valid key strings from validated inputs; it also prevents tenantId or orderId containing the **#** delimiter from causing collisions.

Java 17+ example:

~~~java
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.Objects;

public final class OrderKeyFactory {
    private static final DateTimeFormatter MONTH =
        DateTimeFormatter.ofPattern("yyyyMM")
            .withZone(ZoneOffset.UTC);

    private static final DateTimeFormatter UTC_MILLIS =
        new DateTimeFormatterBuilder()
            .appendInstant(3)
            .toFormatter();

    private static String encoded(String source) {
        Objects.requireNonNull(source, "ID");
        byte[] bytes = source.getBytes(StandardCharsets.UTF_8);
        if (source.isBlank() || bytes.length > 128) {
            throw new IllegalArgumentException("Invalid ID");
        }
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
    }

    private static String utcTime(Instant time) {
        Objects.requireNonNull(time);
        return UTC_MILLIS.format(
            time.truncatedTo(ChronoUnit.MILLIS));
    }

    public String summaryPk(String tenantId, Instant time) {
        return "ORG#" + encoded(tenantId)
            + "#MONTH#" + MONTH.format(time);
    }

    public String summarySk(Instant time, String orderId) {
        return "ORDER#" + utcTime(time)
            + "#" + encoded(orderId);
    }

    public String locatorPk(String tenantId, String orderId) {
        return "ORG#" + encoded(tenantId)
            + "#ORDER#" + encoded(orderId);
    }

    public String statusIndexPk(
            String tenantId, String status, Instant time) {
        String safeStatus = switch (status) {
            case "PENDING" -> "PENDING";
            case "COMPLETED" -> "COMPLETED";
            case "CANCELLED" -> "CANCELLED";
            default -> throw new IllegalArgumentException(
                "Unsupported status");
        };
        return "ORG#" + encoded(tenantId)
            + "#STATUS#" + safeStatus
            + "#MONTH#" + MONTH.format(time);
    }
}
~~~

**Read the limits carefully:**

- URL-safe Base64 of UTF-8 only prevents delimiter ambiguity; **it is not security encryption** and is trivially reversible. Do not put raw emails/tokens/secrets into keys.
- ID canonicalization (case, UUID format) must follow domain contracts before calling the factory. Base64 does not turn two equivalent representations into the same ID.
- The example truncates time to milliseconds for stable sort keys. If business rules must distinguish two instants within the same millisecond, the trailing ID must guarantee uniqueness or a finer timestamp unit must be defined.
- The factory does not verify the caller belongs to the tenant; **authorization must happen beforehand**.
- This code produces the **same structure**, whereas earlier sample items wrote readable tenantIds. In a real DB, dynamic tokens must use the encoded output consistently across all read/write paths.
- A deployed key schema is a durable data contract; changing encoding requires a migration, not just editing one method.

### 8.1. Why Not Use Email or Organization Name as a Key?

Names/emails can change, collide, contain PII, and complicate deletion or namespace moves. Use **stable tenant IDs and order IDs**. If lookup by email is mandatory, create an **HMAC digest using a system-managed secret** or an issued identifier with an appropriate index/lookup; note that this still requires secret rotation policies, email normalization, and access controls. **Plain hashing over an email with a guessable space is not sufficient PII protection.**

## 9. Java AWS SDK v2: Reading One Order with GetItem

Given tenantId and orderId, **OrderLocator** has the full key:

~~~text
PK = ORG#<encodedTenantId>#ORDER#<encodedOrderId>
SK = META
~~~

Example:

~~~java
import java.util.Map;
import java.util.Optional;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

public final class OrderLookupStore {
    private final DynamoDbClient dynamo;
    private final OrderKeyFactory keys;
    private final String tableName;

    public OrderLookupStore(
            DynamoDbClient dynamo,
            OrderKeyFactory keys,
            String tableName) {
        this.dynamo = dynamo;
        this.keys = keys;
        this.tableName = tableName;
    }

    private static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    public Optional<Map<String, AttributeValue>> find(
            String authorizedTenantId, String orderId) {
        Map<String, AttributeValue> key = Map.of(
            "PK", s(keys.locatorPk(
                authorizedTenantId, orderId)),
            "SK", s("META")
        );
        GetItemResponse response = dynamo.getItem(
            GetItemRequest.builder()
                .tableName(tableName)
                .key(key)
                .consistentRead(true)
                .build()
        );
        return response.item().isEmpty()
            ? Optional.empty()
            : Optional.of(response.item());
    }
}
~~~

**This is a key-based lookup**, not a Scan. **consistentRead(true)** can be used when reading the base table directly in a supported Region; it does not provide transactional guarantees across locator/summary items and **does not apply to GSIs**.

Here **Optional.empty** means the item was not found. If DynamoDB returns a permission error, timeout, throttling, or schema error, the SDK throws an exception; never catch all exceptions and return Optional.empty, because infrastructure failures do not mean data is absent.

For production data, map **Map<String, AttributeValue>** into a validated domain DTO: verify entity type, tenantId, version, String/Number types, status, and permissions. Never return raw items containing internal attributes directly to HTTP clients.

## 10. Java AWS SDK v2: Querying Monthly Lists

**QueryRequest** uses KeyConditionExpression to select items by **PK and SK prefix**. Java example:

~~~java
import java.time.Instant;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

public final class OrderListStore {
    private final DynamoDbClient dynamo;
    private final OrderKeyFactory keys;
    private final String tableName;

    public OrderListStore(
            DynamoDbClient dynamo,
            OrderKeyFactory keys,
            String tableName) {
        this.dynamo = dynamo;
        this.keys = keys;
        this.tableName = tableName;
    }

    private static AttributeValue s(String text) {
        return AttributeValue.builder().s(text).build();
    }

    public QueryResponse newestInMonth(
            String authorizedTenantId,
            Instant dateWithinMonth,
            Map<String, AttributeValue> continuation) {

        QueryRequest.Builder request = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression(
                "#pk = :pk AND begins_with(#sk, :prefix)")
            .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#sk", "SK"
            ))
            .expressionAttributeValues(Map.of(
                ":pk", s(keys.summaryPk(
                    authorizedTenantId, dateWithinMonth)),
                ":prefix", s("ORDER#")
            ))
            .scanIndexForward(false)
            .limit(50)
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL);

        if (continuation != null && !continuation.isEmpty()) {
            request.exclusiveStartKey(continuation);
        }
        return dynamo.query(request.build());
    }
}
~~~

Here **dateWithinMonth** is only used to compute the yyyyMM bucket; it is not a granular time filter. If the API needs a window from day 10 to day 20 of the month, add an appropriate SK condition rather than using FilterExpression on createdAt when SK ordering can serve the range.

**Important:** this method returns **one DynamoDB page**, not necessarily 50 items. It does not auto-fetch all pages. Callers must inspect **response.lastEvaluatedKey()** and pass it to the next request when valid.

### 10.1. Capped Page Traversal in a Job

~~~java
import java.time.Instant;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

public int inspectAtMostThreePages(
        OrderListStore store, String authorizedTenantId,
        Instant month) {

    Map<String, AttributeValue> last = Map.of();
    int totalReturned = 0;

    for (int page = 0; page < 3; page++) {
        QueryResponse response =
            store.newestInMonth(authorizedTenantId, month, last);

        totalReturned += response.items().size();
        System.out.println(
            "page=" + page +
            ", returned=" + response.count() +
            ", evaluated=" + response.scannedCount()
        );

        last = response.lastEvaluatedKey();
        if (last == null || last.isEmpty()) {
            break;
        }
    }
    return totalReturned;
}
~~~

This is a **method fragment** inside a class using OrderListStore. Real jobs need deadlines, call caps, RCU metrics, memory control, and checkpoints. If stopping after three pages while a last key remains, report **incomplete results** explicitly instead of claiming the entire month was scanned.

### 10.2. Why Not Use FilterExpression to Always Return 50 Rows?

If a Query reads 50 items and filters down to 0, continuing requires **ExclusiveStartKey**. If a callback/API only checks **response.items().isEmpty()** and concludes there is no more data, valid records on later pages will be lost.

Example adding a filter to QueryRequest:

~~~java
QueryRequest.Builder filtered = QueryRequest.builder()
    .tableName(tableName)
    .keyConditionExpression("#pk = :pk")
    .filterExpression("#st = :status")
    .expressionAttributeNames(Map.of(
        "#pk", "PK",
        "#st", "status"
    ))
    .expressionAttributeValues(Map.of(
        ":pk", s(pk),
        ":status", s("PENDING")
    ))
    .limit(50);
~~~

This fragment uses variables **tableName, pk** and helper **s** at the call site. When using FilterExpression like this, **Limit=50** applies at the evaluated-items step, **not** guaranteeing 50 PENDING items returned. For frequent AP3 queries, **Querying GSI1** is more suitable.

## 11. Java AWS SDK v2: Querying via GSI1

Suppose index **GSI1** has key schema:

~~~text
GSI1PK (String partition key)
GSI1SK (String sort key)
~~~

For a PENDING status summary, the index keys have already been written/maintained on the item. Query:

~~~java
import java.time.Instant;
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

public QueryResponse pendingInMonth(
        String authorizedTenantId, Instant month) {

    String pk = keys.statusIndexPk(
        authorizedTenantId, "PENDING", month);

    QueryRequest request = QueryRequest.builder()
        .tableName(tableName)
        .indexName("GSI1")
        .keyConditionExpression(
            "#gpk = :pk AND begins_with(#gsk, :prefix)")
        .expressionAttributeNames(Map.of(
            "#gpk", "GSI1PK",
            "#gsk", "GSI1SK"
        ))
        .expressionAttributeValues(Map.of(
            ":pk", s(pk),
            ":prefix", s("ORDER#")
        ))
        .scanIndexForward(false)
        .limit(50)
        .consistentRead(false)
        .build();

    return dynamo.query(request);
}
~~~

This is a **method fragment** reusing fields **dynamo, keys, tableName** and helper **s** from an adapter similar to OrderListStore. **consistentRead(false)** is written explicitly as a reminder that **GSIs only support eventual-consistent reads**; requesting **consistentRead(true)** on a GSI is invalid.

**You cannot simply add indexName if the item lacks the GSI key attributes.** You must design the write path to update GSI1PK/GSI1SK and projections; when status changes, GSI data updates asynchronously. If the application must return exact results right after payment, verify with a base-table lookup or an appropriate consistency workflow rather than treating the GSI dashboard as an instantaneous source of truth.

## 12. DynamoDbEnhancedClient: Should It Replace the Low-Level SDK?

AWS SDK for Java 2.x provides **DynamoDbClient** (low-level, returns AttributeValue) and **DynamoDbEnhancedClient** (bean/immutable schema mapping). Enhanced Client reduces mapping boilerplate:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbBean;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbAttribute;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSortKey;

@DynamoDbBean
public class OrderLocatorItem {
    private String pk;
    private String sk;
    private String tenantId;
    private String orderId;
    private String status;

    @DynamoDbPartitionKey
    @DynamoDbAttribute("PK")
    public String getPk() { return pk; }
    public void setPk(String pk) { this.pk = pk; }

    @DynamoDbSortKey
    @DynamoDbAttribute("SK")
    public String getSk() { return sk; }
    public void setSk(String sk) { this.sk = sk; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }
    public String getOrderId() { return orderId; }
    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }
    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }
}
~~~

Table mapping example:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbEnhancedClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.TableSchema;

DynamoDbEnhancedClient enhanced =
    DynamoDbEnhancedClient.builder()
        .dynamoDbClient(dynamo)
        .build();

DynamoDbTable<OrderLocatorItem> orders =
    enhanced.table(
        "CourseOrders",
        TableSchema.fromBean(OrderLocatorItem.class)
    );
~~~

Enhanced Client keeps the schema of one **item type** clear, but **does not design PK/SK/GSI for you or rewrite a Query into an index lookup**. In a single-table design with multiple item types, you may need separate schemas/adapters with an **entity** discriminator, or use the low-level SDK for certain reads/writes. Production usage requires understanding null behavior, converters, versioning, and index keys.

**Do not confuse @DynamoDbPartitionKey/@DynamoDbSortKey annotations with Spring Data Cassandra/MongoDB annotations**; each technology has different key/index semantics.

## 13. Conditional Writes: Uniqueness and Idempotency by Exact Key

An order creation request may arrive twice due to double clicks or gateway retries. Regular **PutItem** can replace an item with the same key; for conditional creation, use **ConditionExpression**.

Locator creation example:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;

Map<String, AttributeValue> locator = Map.of(
    "PK", AttributeValue.builder()
        .s(keys.locatorPk(tenantId, orderId)).build(),
    "SK", AttributeValue.builder().s("META").build(),
    "entity", AttributeValue.builder().s("OrderLocator").build(),
    "orderId", AttributeValue.builder().s(orderId).build(),
    "tenantId", AttributeValue.builder().s(tenantId).build()
);

try {
    dynamo.putItem(PutItemRequest.builder()
        .tableName(tableName)
        .item(locator)
        .conditionExpression("attribute_not_exists(#pk)")
        .expressionAttributeNames(Map.of("#pk", "PK"))
        .build());
} catch (ConditionalCheckFailedException alreadyExists) {
    // This is a key conflict or duplicate attempt, not a network error.
    // Read/reconcile business ID and return an appropriate result.
}
~~~

This is a fragment assuming **dynamo, keys, tenantId, orderId, tableName** are defined. Because PutItem targets an item with full **PK+SK**, **attribute_not_exists(PK)** is evaluated on the item at that exact key. It prevents overwriting an already-existing item with the same PK/SK.

**Do not assume global orderId uniqueness** from a key combining tenantId and orderId. If system-wide uniqueness of orderId is required, you need a globally scoped key/locator or separate deduplication mechanism with proper security constraints.

### 13.1. Creating Locator and Summary Together

If business flows require both locator and summary to appear simultaneously, use **TransactWriteItems** for a DynamoDB-supported group of changes:

~~~java
import java.util.List;
import software.amazon.awssdk.services.dynamodb.model.Put;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItem;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItemsRequest;

TransactWriteItem locatorWrite = TransactWriteItem.builder()
    .put(Put.builder()
        .tableName(tableName)
        .item(locatorItem)
        .conditionExpression("attribute_not_exists(PK)")
        .build())
    .build();

TransactWriteItem summaryWrite = TransactWriteItem.builder()
    .put(Put.builder()
        .tableName(tableName)
        .item(summaryItem)
        .conditionExpression("attribute_not_exists(PK)")
        .build())
    .build();

dynamo.transactWriteItems(
    TransactWriteItemsRequest.builder()
        .clientRequestToken(operationId)
        .transactItems(List.of(locatorWrite, summaryWrite))
        .build()
);
~~~

Here **locatorItem/summaryItem** are two AttributeValue maps containing full keys and contract fields; **operationId** is a stable request token across retries, subject to DynamoDB API length/format/idempotency window limits. Generating a different payload while reusing the same token can cause idempotent parameter mismatch conflicts.

**Transaction scope covers base items supported by TransactWriteItems**, not cross-store transactions across DynamoDB and Redis/MongoDB/Neo4j. Verify item count, total size, Region/account, and operation-type limits for your service version. GSIs update asynchronously from base-table changes; transactions do not turn GSI Queries into consistent reads immediately afterward.

If the architecture chooses an **eventual projection** instead of a transaction, explicitly document that locator/summary can lag temporarily, and include retries, event idempotency, reconciliation, and observability.

### 13.2. Conditional/Versioned Status Updates

When an order transitions from PENDING to COMPLETED, update conditionally:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;

dynamo.updateItem(UpdateItemRequest.builder()
    .tableName(tableName)
    .key(orderSummaryKey)
    .updateExpression(
        "SET #st = :next, #v = :nextVersion, " +
        "#gsi = :newGsiPk")
    .conditionExpression(
        "#st = :expected AND #v = :expectedVersion")
    .expressionAttributeNames(Map.of(
        "#st", "status",
        "#v", "version",
        "#gsi", "GSI1PK"
    ))
    .expressionAttributeValues(Map.of(
        ":next", AttributeValue.builder().s("COMPLETED").build(),
        ":expected", AttributeValue.builder().s("PENDING").build(),
        ":expectedVersion", AttributeValue.builder().n("3").build(),
        ":nextVersion", AttributeValue.builder().n("4").build(),
        ":newGsiPk", AttributeValue.builder().s(
            keys.statusIndexPk(tenantId, "COMPLETED", createdAt)
        ).build()
    ))
    .build());
~~~

This is an **illustrative fragment**, assuming the item has status/version and GSI1PK under a **full status-indexed design**. If using a **sparse GSI indexing only PENDING**, transitioning to COMPLETED must **REMOVE GSI1PK/GSI1SK** per design rules instead of setting a COMPLETED key.

**UpdateItem modifies only one item.** If the locator also stores status, it must be updated/reconciled as well, potentially inside a transaction if needed. ConditionExpression stops writers holding stale versions from overwriting; **ConditionalCheckFailedException** should map to conflict/reconciliation, not infinite retries.

On response timeout, do not assume the write failed. Re-read the item by key (with appropriate consistency), inspect version/operationId, and decide how to retry. Retrying **ADD counter** operations or generating new IDs on each attempt can cause duplicate side effects.

## 14. Read/Write Cost: Know Which Item DynamoDB Bills For

DynamoDB offers **on-demand** and **provisioned throughput** models using read/write capacity units. Actual billing depends on table class, Region, capacity type, item size, consistency, transactions, backups, and related features; never use a single formula to predict an entire invoice.

In principle:

- Reads are billed by **item size units** and consistency mode. For standard reads, a strongly consistent read up to 4 KB typically consumes 1 read capacity unit; an eventually consistent read of the same size typically uses half that capacity. Transactional reads follow separate rules.
- Writes consume capacity by item size and operation type, typically in 1 KB increments for standard writes. Transactional writes and add-on features carry different costs.
- **Query with FilterExpression** still consumes read capacity for all data read/evaluated before filtering.
- **Query on a GSI** consumes index read capacity based on projected items, whose size may differ from base-table items.
- **GSI writes** incur index write capacity and storage; changing status and altering GSI key attributes can trigger multiple index operations.
- Querying across many partitions or pages increases total cost even if each individual request looks small.

| Design Change | Likely Impact | What to Measure |
| --- | --- | --- |
| Status filter on base table | Reads non-matching items then drops them | **ScannedCount/Count**, RCU, and latency |
| Querying proper status GSI | Reads matching item group directly | GSI RCU, write/storage overhead, lag |
| Projecting only list fields to GSI | Smaller index items | GSI cost vs needing extra GetItem calls |
| Querying multiple months | Increases Query count/fan-out | Request count, tail latency, total RCU |
| Using ALL projection on wide payloads | Index bloats | Storage, WCU, latency |
| Repeated GetItem calls for details | Increases round-trips | BatchGetItem when suitable, unprocessed-key retries |
| Putting status in partition key | Better status reads | Migration/update cost when status changes |

**ProjectionExpression does not "reduce RCU by returned column count."** DynamoDB bills capacity based on the size of items read from the table/index and consistency mode, not solely the bytes emitted over HTTP. However, projection still reduces network payload and Java deserialization overhead, so it remains useful.

### 14.1. Tracking ConsumedCapacity

With AWS SDK v2, requests can enable:

~~~java
QueryRequest request = QueryRequest.builder()
    .tableName(tableName)
    .keyConditionExpression("#pk = :pk")
    .expressionAttributeNames(Map.of("#pk", "PK"))
    .expressionAttributeValues(Map.of(":pk", s(pk)))
    .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
    .build();

QueryResponse result = dynamo.query(request);
if (result.consumedCapacity() != null) {
    System.out.println(
        "capacity=" + result.consumedCapacity().capacityUnits()
    );
}
System.out.println(
    "returned=" + result.count()
    + ", evaluated=" + result.scannedCount()
);
~~~

This fragment shares the namespace/helper imports of **OrderListStore** above. **ConsumedCapacity** is a per-request figure, not the complete bill or full system impact. For transactions, indexes, and multi-request workloads, record metrics on each operation/source. Never attach raw tenantId/orderId as unbounded metric labels.

## 15. Hot Partitions, Write Sharding, and Time Buckets

Suppose a very large organization creates tens of thousands of orders per second. If all orders in a month share:

~~~text
PK = ORG#big-tenant#MONTH#202611
~~~

then a single partition key value can create a **hot key** even though DynamoDB manages physical partitions and applies throughput adaptation. This is a specific design risk under tenant skew.

### 15.1. Sizing Buckets to Data and Load

| Bucket | Strengths | Weaknesses |
| --- | --- | --- |
| One PK per tenant | Simple history queries | Easily becomes a large item collection/hot key |
| Monthly | Few logical partitions, convenient monthly UI | Huge tenants still run hot |
| Daily | Better time distribution | Monthly queries require multiple days/Queries |
| Hourly | Caps per-bucket volume | Multi-hour queries complicate sorting/aggregation |
| Tenant + month + shard | Reduces load per PK value | Queries must fan out across shards and merge |

Choose buckets based on **peak single-tenant traffic**, read/write distribution over time, API requirements, and operational limits. More shards is not always better: more shards force list APIs to Query more partitions, complicating concurrency control, sorting, and checkpointing.

### 15.2. Write Sharding for Very Hot Tenants

One approach:

~~~text
PK = ORG#<tenant>#MONTH#<yyyyMM>#SHARD#00
PK = ORG#<tenant>#MONTH#<yyyyMM>#SHARD#01
PK = ORG#<tenant>#MONTH#<yyyyMM>#SHARD#02
PK = ORG#<tenant>#MONTH#<yyyyMM>#SHARD#03
~~~

Writers select the shard via a **stable hash of orderId** modulo the shard count, avoiding random shards that change across retries. Readers must Query all supported shards and merge by createdAt/orderId. Changing shard count later can route the same orderId differently; you need a shard scheme version, stable lookup, or migration plan.

**GSIs can also run hot.** If all PENDING orders of a large tenant share one **GSI1PK**, optimizing only the base table is insufficient. Measure traffic across both **base PK and GSI PK**; consider bucketing or sharding the index if required.

### 15.3. Querying Across Multiple Buckets

AP4 ("all orders in the last three months") can:

1. Determine the list of UTC month buckets to read.
2. Query each bucket with bounded page limits and concurrency.
3. Merge results by timestamp and tie-breaker.
4. Return a page of results with a validated token containing the continuation state **for each bucket**.
5. Cap maximum buckets and set a deadline.

Simply concatenating three lists and sorting one page is not enough for general pagination: if bucket A has thousands of items and B/C have fewer, you need a merge strategy that neither drops nor duplicates items on subsequent pages. For frequent cross-bucket needs, consider a better-suited index/projection.

## 16. Multi-Tenancy: Tenant in Key Does Not Grant Authorization

In the sample schema, PK always starts with **ORG#...**, yet the application must guarantee tenantId comes from an authenticated/authorized context. A request:

~~~text
GET /orgs/org-B/orders/order-100
Logged-in user belongs to org-A
~~~

can construct a valid PK for org-B. If the controller feeds orgId directly from the URL into KeyFactory without checking membership, DynamoDB does not automatically know which organization the HTTP user belongs to.

Safe flow:

~~~mermaid
flowchart TD
    A["HTTP request + identity"] --> B["Authenticate"]
    B --> C{"Authorized for tenant and action?"}
    C -- "No" --> F["Return error before calling DB"]
    C -- "Yes" --> D["Validate ID/bucket/filter/page size"]
    D --> E["OrderKeyFactory builds PK/SK and GSI key"]
    E --> G["GetItem/Query/Conditional Update"]
    G --> H["Map item -> DTO by permissions"]
~~~

Defense layers:

- **Application authorization:** resolve active tenant from security context; enforce roles/permissions on every API.
- **IAM least privilege:** grant the service only the actions/tables/indexes needed; consider condition keys such as **dynamodb:LeadingKeys** in architectures that support key-prefix binding.
- **Credential scope:** a shared IAM role across all tenants does not automatically map an HTTP user to a separate IAM principal. When sharing roles, the application boundary remains critical.
- **Encryption, logging, backup, and retention:** avoid unnecessary PII in PK/GSI keys or logs.
- **Per-tenant rate limits/quotas:** protect shared capacity from an organization sending excessive queries.
- **Tenant isolation tests:** identical orderIds across two tenants must never cross-leak, including via GSIs, pagination tokens, or lookups.

**ConditionExpression and PK scoping do not replace authorization.** They protect data correctness and conflict safety, whereas access control is an independent decision.

## 17. Consistency: Base Table, GSI, and Transactions Are Different

A sound design must specify **which screens tolerate eventual consistency** and **which must read the latest write**.

| Read Path | Consistency | Design Consequence |
| --- | --- | --- |
| GetItem on base table | Eventual or strongly consistent per request/API/Region | Use strong if immediate read-after-write is required |
| Query on base table | Can select strong per DynamoDB capabilities | Watch cost/latency and paging |
| Query on LSI | Can be strong or eventual where supported | LSI shares the base table's partition key |
| Query on GSI | **Eventual consistency only** | Never request strong read on a GSI |
| TransactGetItems | Transactionally consistent across read items within API scope | Does not turn GSIs into consistent snapshots |
| TransactWriteItems | Multi-item writes per service transactional semantics within limits | GSIs still reflect changes asynchronously post-commit |

Example when payment just updated status:

~~~text
T0: OrderSummary status transitions PENDING -> COMPLETED.
T1: Base-table transaction finishes.
T2: GET API by primary key (strong read) sees COMPLETED.
T3: PENDING or COMPLETED GSI may still reflect stale state.
T4: GSI updates, dashboard reflects new state.
~~~

**Do not treat GSI lag as proof an order has not been paid.** If the UI needs immediate feedback, use the status from the write result/base table or add a valid read-after-write strategy. For reports/dashboards, eventual consistency is usually an acceptable trade-off that must be documented.

### 17.1. Transactions Do Not Include MongoDB/Redis/Neo4j

If the service writes an order to DynamoDB, updates a Redis cache, and publishes a message, **TransactWriteItems** does not cover Redis or the message broker. When failures happen across systems, you need **outbox, event-driven projections, sagas, or reconciliation** per business requirements. Never wrap multiple SDK calls in one Java method and call it an ACID transaction.

## 18. Item Size Limits and Data Modeling

DynamoDB enforces a **400 KB limit per item**. Therefore, one item holding an entire course's lessons, all interactions, or a growing enrollment list may not fit.

Instead of:

~~~text
PK = COURSE#course-100
SK = META
enrollments = [hundreds of thousands of userIds...]
~~~

think in terms of relational-style items shaped by access pattern:

~~~text
PK = COURSE#course-100
SK = ENROLLMENT#user-001

PK = COURSE#course-100
SK = ENROLLMENT#user-002
~~~

Querying a course by PK and SK prefix **ENROLLMENT#** supports pagination. If you also need "all courses of a user", you need a user-keyed GSI or projection table. This illustrates how **an additional access pattern leads to another key path**, rather than a FilterExpression over a growing array.

**Do not use DynamoDB as an arbitrary full-text search engine.** Large blobs can live in suitable object storage while DynamoDB stores metadata/paths/versions; manage transactions, IAM, and lifecycles across both systems.

## 19. TTL and Lifecycle: Deletion Does Not Happen at the Exact Expiration Time

DynamoDB supports **TTL** via an appropriate expiration attribute, typically **epoch seconds**. After that timestamp, the service deletes items **asynchronously**, without promising the item vanishes at the exact second.

An item:

~~~text
PK = ORG#org-42#ORDER#order-100
SK = META
expiresAt = 1796000000
~~~

If the service treats TTL as a security boundary or session deadline, **the read path must check expiresAt**, not merely trust that GetItem returns nothing. TTL is not the sole mechanism for immediate sensitive data erasure or proving compliance across backups/replicas.

In the OrderLocator + OrderSummary schema:

- If locator TTL expires before summary, AP1 cannot find the order while AP2 still shows it.
- If summary TTL expires before locator, the detail API still sees the order while the monthly list omits it.
- When a summary is deleted by TTL, related GSI entries also disappear through asynchronous index updates with lag.
- Putting TTL on mandatory audit data can violate retention rules. Classify data carefully.

**DynamoDB TTL is not like Redis EXPIRE keys or Cassandra per-cell TTL.** Each engine uses different units and cleanup timing; applications must not hide these semantics behind a generic abstraction.

## 20. Throttling, Retries, and Uncertain Write Outcomes

Even with well-designed PKs and indexes, a Java application can encounter:

| Case | Interpretation and Handling |
| --- | --- |
| **ThrottlingException** or throughput limits | Retry with bounded backoff/jitter; inspect hot keys/capacity |
| **ProvisionedThroughputExceededException** | Inspect provisioned capacity, workload/index; avoid tight infinite retries |
| **ConditionalCheckFailedException** | Business/version precondition failed; usually conflict, not network outage |
| **TransactionCanceledException** | Check cancellation reasons/conditions; do not assume all cancellations are retryable |
| **ResourceNotFoundException** | Wrong table/index/Region or not ready; investigate configuration |
| **ValidationException** | Invalid key schema, expression, type, size, or request; fix input/code, do not retry unchanged |
| **AccessDenied/IAM** | Missing permissions or wrong credentials; do not mask as cache miss |
| **Timeout after a Put/Update** | Write may already have succeeded; reconcile by business key/version before retrying |
| **Item missing from GSI** | Possible index lag or item absent; check consistency and verify primary source if required |

AWS SDK v2 has its own SDK retry policy. When adding retries at HTTP/gateway/service layers, control **total attempts**, deadlines, jitter, exponential backoff, and circuit breakers to prevent retry storms.

### 20.1. Idempotent vs Non-Idempotent Writes

| Operation | Risk When Retrying After Timeout |
| --- | --- |
| **GetItem/Query** | Usually safe to re-read, though data may have changed |
| **PutItem same key/value with create-only condition** | Second call may throw ConditionalCheckFailed; reconcile whether first attempt succeeded |
| **UpdateItem SET field = fixed value** | May overwrite a newer writer if lacking condition/version |
| **UpdateItem ADD counter :one** | May increment twice if first response was lost |
| **TransactWriteItems with stable clientRequestToken** | Supports idempotency within service window; still check token/payload and long-term business dedup |
| **Generating a new orderId per attempt** | Can create two distinct orders for one placement command |

**Safe retries are not just calling the same Java method again.** They require an immutable operationId and a data model capable of distinguishing "not written", "already written", and "modified by another writer".

## 21. Changing Access Patterns Is a Migration Problem

Suppose phase one only needed AP1 by orderId. Six months later, the product adds dashboard AP3 by status. The team may need a GSI:

1. **Confirm the new query:** tenant+status+month, order, pagination, freshness, load limits.
2. **Design GSI keys:** choose GSI1PK/GSI1SK and projection, estimate hot keys/costs.
3. **Update writers:** all new orders carry valid GSI key attributes; status transitions must update/remove index keys per contract.
4. **Backfill existing items:** items lacking GSI1PK/GSI1SK will not appear in a sparse index. Run a bounded scan/batch migration or checkpointed pipeline.
5. **Wait for index readiness and monitor backfill:** do not switch full traffic until the index is active and queries are verified.
6. **Bounded dual-read/reconciliation:** compare old/new query results on sample data, accounting for GSI eventual consistency.
7. **Cut over API to Query GSI:** measure Count/ScannedCount, ConsumedCapacity, latency, and errors.
8. **Clean up old path:** only once no clients depend on it and a rollback plan is ready.

**Adding a GSI does not automatically populate index key values on old items** if those items never had the required GSI attributes. Migrations must distinguish **indexing existing attributes** from **backfilling new GSI attributes onto every item**.

### 21.1. Changing Base Table PK/SK

Switching from monthly buckets to daily buckets cannot be done just by editing Java's KeyFactory and expecting DynamoDB to move items. **A table's primary key schema cannot be altered in place like a regular field.** Usually you need a new table/projection, backfill, planned dual-write/dual-read, and traffic cutover.

Even changing only how PK/SK **values** are formatted within the same table requires handling legacy items, indexes, and active client continuation tokens. Never treat a key-prefix change as an internal refactor with no data impact.

## 22. Observing Workload by Access Pattern

| Metric | Design Question |
| --- | --- |
| **query_shape** | AP1, AP2, AP3, or an unexpected scan path? |
| **ConsumedCapacity** | How much capacity does each request/page consume? |
| **Count vs ScannedCount** | Is FilterExpression discarding most read data? |
| **LastEvaluatedKey rate** | Are APIs traversing many pages? |
| **Latency p50/p95/p99** | Which GSI/query shape/bucket is slow? |
| **ThrottledRequests** | Hot key, GSI write bottleneck, or insufficient capacity? |
| **Conditional failures** | Unusual version/idempotency conflicts? |
| **Transaction cancellations** | High contention on two-item transactions? |
| **GSI lag/consistency symptoms** | Are dashboards reading stale data post-write? |
| **Item bytes/index bytes** | Are projections and payloads bloating? |
| **Tenant traffic distribution** | Is one organization generating most traffic? |
| **Scan usage** | Is any production API accidentally calling Scan? |
| **Pagination token failures** | Tokens mismatching tenant/query or being tampered with? |

**Never use raw PK, email, orderId, or tenantId as high-cardinality metric labels.** Log safely with traceId and query shape while redacting identifiers; measure tenant skew via dashboards/bounded cardinality mechanisms.

## 23. Testing Real Access Paths Instead of Only Mocking the SDK

Mocking DynamoDbClient can verify code calls **query**, yet cannot prove **KeyConditionExpression** matches the key schema or **GSI projection** holds the fields the DTO requires. You need KeyFactory unit tests and integration tests against DynamoDB Local or an appropriate AWS test environment.

| Test | Expectation |
|---|---|
| Canonical same tenant/orderId | KeyFactory produces identical locator PK |
| Tenant A and B same orderId | Distinct locator PKs, no cross-read |
| Timestamp at UTC month boundary | Bucket and SK use same UTC contract |
| Two orders in same millisecond | Distinct SKs via orderId |
| GetItem locator | Reads exact item by PK+SK |
| Monthly Query | Only OrderSummary items in bucket, newest first |
| GSI status Query | Only items with valid GSI keys and sufficient projection |
| Query with FilterExpression | Count differs from ScannedCount per test data |
| Page returns 0 items with LastEvaluatedKey | Consumer does not stop early |
| Data > 1 MB or low Limit | Pagination continues without unbounded reads |
| Reuse LastEvaluatedKey with another tenant | API token validation rejects it |
| Create-only same locator key | One attempt succeeds, duplicate blocked by condition |
| Two-item transaction | Locator/summary appear together or error handled cleanly |
| Concurrent version updates | One writer wins, stale writer gets conflict |
| GSI eventual consistency | Does not demand strong read; falls back/reads base when needed |
| Hot tenant/stress | Measures skew, throttling, fan-out, and p99 |
| TTL expiration | Application enforces expiration, does not assume exact-second deletion |
| GSI migration | Old items carry index keys post-backfill; no missing slice |
| Missing field/wrong AttributeValue type | Rejected or repaired cleanly |

### 23.1. Unit Tests for KeyFactory

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class OrderKeyFactoryTest {
    private final OrderKeyFactory keys = new OrderKeyFactory();

    @Test
    void tenantAndOrderIdentityAreSeparated() {
        String a = keys.locatorPk("org-A", "order-42");
        String b = keys.locatorPk("org-B", "order-42");
        assertNotEquals(a, b);
        assertEquals(a, keys.locatorPk("org-A", "order-42"));
    }

    @Test
    void utcMonthIsDeterministic() {
        Instant timestamp =
            Instant.parse("2026-11-29T23:45:00Z");
        String pk = keys.summaryPk("org-A", timestamp);
        assertTrue(pk.endsWith("#MONTH#202611"));
    }

    @Test
    void separatorCharactersCannotBreakTheKey() {
        String key = keys.locatorPk(
            "org:#A", "order#with:delimiters");
        assertFalse(key.contains("org:#A"));
        assertFalse(key.contains("order#with:delimiters"));
    }

    @Test
    void invalidStatusIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> keys.statusIndexPk(
                "org-A", "PENDING#OTHER",
                Instant.parse("2026-11-29T09:00:00Z")));
    }
}
~~~

These tests verify key strings and UTC bucketing; they **do not** prove queries/indexes/consistency behave properly. Integration tests against real DynamoDB or an emulator with appropriate semantics are needed for the DB path.

### 23.2. Integration Tests for Key Conditions and Pagination

One test plan:

1. Create table with PK/SK and GSI1 following the managed test schema.
2. Create tenants A and B with the same orderId across different tenants.
3. Write at least 120 OrderSummary items for tenant A in the same month with distinct timestamps and IDs; add OrderLocators per contract.
4. Query AP2 with Limit=20, verifying key order and multi-page continuation.
5. Query AP3 on GSI1; if testing eventual-consistent results, use **bounded polling** rather than assuming immediate GSI visibility.
6. Test a Query whose FilterExpression yields **Count=0** while **LastEvaluatedKey** remains; verify cursor continuation.
7. Issue conditional PutItem for two competing requests on the same locator; verify key uniqueness.
8. Attempt a version update with a stale expectedVersion; verify ConditionalCheckFailedException.
9. Pass tenant A's page token to a tenant B request; API must reject it.
10. Clean up by dedicated test keys, avoiding unbounded Scan/Delete in production.

**DynamoDB Local does not fully simulate all managed service limits** such as capacity/throttling, replication, GSI lag, and IAM. Use the emulator to verify basic schema/APIs, and use a budgeted/cleaned AWS test account when validating real managed behavior. Never claim local benchmarks reflect production throughput.

## 24. Common Misconceptions

**"FilterExpression makes Query consume fewer RCUs when status is rare."** False. Filters apply after reading items; read cost does not drop just because many items are filtered out.

**"Query can search any attribute of an item."** False. Query requires the table/index partition key and supported sort key conditions; other fields can only be filtered post-read.

**"Scan with FilterExpression is an index lookup."** False. Scan traverses table/index items before filtering.

**"GSIs can do strongly consistent reads when needed."** False. GSIs support eventual consistency.

**"A GSI enforces uniqueness of customerId/orderId."** False. GSIs are not unique constraints.

**"LSIs can be added later at any time."** False. LSIs are defined at table creation and carry item collection constraints.

**"A GSI contains every item attribute."** False if KEYS_ONLY/INCLUDE projections omit attributes.

**"Query Limit=50 guarantees 50 items after FilterExpression."** False. Limit applies before filtering, and page size limits also apply.

**"Empty response items means no more data."** False while **LastEvaluatedKey** is present.

**"Query 1 MB is the maximum total data retrievable."** False. That is the per-request/page limit; you can paginate further.

**"One PK per tenant automatically scales infinitely."** False. Risks hot keys and large item collections.

**"Putting tenantId in PK means HTTP users cannot read another tenant."** False. Application/IAM authorization is still required.

**"TransactWriteItems updates GSIs immediately and includes Redis."** False. GSIs update asynchronously and transactions do not span Redis.

**"TTL expiration means the item vanishes immediately."** False. DynamoDB TTL deletes asynchronously; applications must check deadlines when mandatory.

**"A failed conditional PutItem is a network error requiring infinite retries."** False. Conditional failure usually indicates a business conflict.

**"Adding an index automatically backfills missing index key attributes on old items."** False. You must backfill attributes and verify index state.

## 25. Scenario Exercises

**Q1 — Access patterns.** An API needs orders listed by tenant+month sorted newest first. The table only has partition key orderId. Why cannot Query solve this directly? Propose keys.

**Q2 — Missing input.** Summary table uses PK tenant-month and SK createdAt-orderId; GET API only receives tenantId/orderId. What is missing and which lookup path should you choose?

**Q3 — Filter vs index.** A tenant has 200,000 orders/month, 500 PENDING. Why can Query PK+Filter PENDING cost more than Querying a tenant-status-month GSI?

**Q4 — Sort key.** An API stores timestamps sometimes as **2026-11-29T09:00:00Z** and sometimes as **2026-11-29T16:00:00+07:00** in a String SK. Will sort order always reflect absolute time?

**Q5 — LastEvaluatedKey.** Query Limit=50 returns 0 items, yet LastEvaluatedKey is non-empty. What should the client do?

**Q6 — Count/ScannedCount.** Response has Count=2, ScannedCount=50. Explain what this means and how to optimize if frequent.

**Q7 — GSI consistency.** After changing PENDING → COMPLETED, Querying GSI PENDING still shows the order. Did the update transaction definitely fail?

**Q8 — GSI projection.** Index is KEYS_ONLY, yet the UI needs totalCents and status. Can those two fields be read directly from the GSI Query?

**Q9 — Uniqueness.** Two requests place the same orderId; code Queries a GSI, sees nothing, and both PutItem. Has the GSI protected uniqueness?

**Q10 — Hot partition.** An organization has huge order volume and its monthly PK becomes a hotspot. Which bucketing/sharding options fit and what are the trade-offs?

**Q11 — Sparse index.** An OrderSummary lacks GSI1PK while having status=PENDING. Will it appear in a PENDING GSI1 Query?

**Q12 — Higher write load with GSI.** Adding GSI1 sped up status reads; why might write cost and storage increase?

**Q13 — Item size.** A team wants to store 200,000 enrollment IDs in an array property of one course item. What are the risks and an alternative design?

**Q14 — Tenant security.** A user in org-A passes org-B's orgId; the adapter builds org-B's PK and queries successfully. Where is the bug?

**Q15 — TTL.** A session item expires at 12:00, yet GetItem at 12:02 still returns it. Is DynamoDB TTL broken? How should the service handle it?

**Q16 — Retries.** UpdateItem ADD points +10 times out. SDK/client retries and points increase by +20. Why, and what mechanism is needed?

**Q17 — Transactions.** A service creates locator and summary via two separate PutItems and crashes after Put locator. What state results and which tool fixes it?

**Q18 — GSI lag after transaction.** TransactWriteItems creates two base items successfully, yet the GSI does not show the summary immediately. Does this contradict transaction atomicity?

**Q19 — Reporting.** An admin wants to search all orders by email across all tenants and filter by price range. Should you scan the entire table on every HTTP request? How should the architecture change?

**Q20 — Migration.** Old table lacked GSI1PK; the team added a GSI and immediately switched the API to it. Why do old orders not appear?

### Suggested Answers

1. An orderId-keyed table does not group items by tenant/month. Design PK = tenant-month, SK = ORDER#UTC-timestamp#orderId and Query PK descending by sort key.
2. Missing month/createdAt to build the summary key; use an OrderLocator by tenantId+orderId, or change the API contract to supply full keys.
3. Filters drop items post-read; a GSI organizes data by status in an index partition so fewer items are read, trading off GSI cost and lag.
4. No. String sort compares characters without normalizing timezones. Use UTC, fixed precision, and a single format.
5. Do not conclude traversal ended; pass LastEvaluatedKey as ExclusiveStartKey for the next page within budget limits.
6. 2 items returned post-filter, 50 items evaluated pre-filter. If a primary workload, design keys/GSI for the access pattern.
7. Not necessarily. GSIs are eventual-consistent; verify base table/locator with appropriate consistency and allow index propagation for dashboards.
8. No, KEYS_ONLY does not project totalCents/status unless those fields are required key attributes. Use INCLUDE/ALL or base-table GetItem.
9. No. GSIs are not unique. Use conditional PutItem on a locator key or transactional uniqueness on business ID.
10. Daily/hourly buckets or stable sharding by orderId; reads must fan-out/merge and cursor handling becomes more complex.
11. No. Sparse GSIs only contain entries when all index key attributes qualify; writers/backfills must populate them.
12. GSIs store and update derived items, incurring write capacity/storage and potential hot partitions.
13. Exceeds the 400 KB limit and creates oversized items/writes. Model each enrollment as a separate item by course/user access pattern and query by key.
14. Missing authorization before the adapter; a tenant-prefixed key does not block unauthorized requests by itself.
15. Not necessarily. TTL deletes asynchronously; read paths must check expiresAt in UTC/epoch seconds when expiration is mandatory.
16. ADD is not idempotent, and response timeout does not prove the first command failed. Use an operationId/dedup or conditional version/counter workflow.
17. Orphan locator/missing summary causes detail and list APIs to diverge. Use TransactWriteItems within limits or a reconciled projection.
18. No. Base-table transactions do not produce strongly consistent GSI reads immediately; indexes update asynchronously.
19. No. Define dedicated reporting/search per business needs, indexes/projections, and PII rules; use batch/export/search engines as appropriate.
20. Adding a GSI does not generate GSI1PK/GSI1SK values for items lacking them. Backfill key attributes, wait for index readiness, and reconcile.

## Remember

**In DynamoDB, table design begins with asking which keys the API will query with.** Partition key and sort key govern GetItem and Query; **FilterExpression does not lower read cost for non-key fields**, and Scan does not replace a proper access path. Use GSI/LSI when appropriate, understanding projections, consistency, storage, write costs, and item collection limits. For growing datasets, use buckets/shards to avoid hot keys; for pagination, handle **1 MB, Limit, and LastEvaluatedKey** rather than treating an empty page as the end. In Java, centralize KeyFactory, use AWS SDK v2, apply conditional writes and transactions within their proper scope, and enforce tenant authorization and idempotency. A sound access model is proven by **Query/GetItem calls that never unexpectedly scan**, measured capacity costs, and integration tests under realistic data and load skew.
