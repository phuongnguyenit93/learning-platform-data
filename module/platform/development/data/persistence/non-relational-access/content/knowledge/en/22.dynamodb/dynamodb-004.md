# Global Secondary Indexes, Local Secondary Indexes, and Projected Data

## 1. Why Does DynamoDB Need Secondary Indexes?

A Java application manages orders. Its most frequent read path **lists a customer's orders chronologically**, while an operations screen also needs to **filter pending orders of a tenant**, and the customer page offers a feature to **view high-value orders for the same customer**.

If the DynamoDB table uses a customer-based primary key:

~~~text
PK = TENANT#t1#CUSTOMER#c19
SK = ORDER#2026-11-29T09:10:00Z#o108
~~~

then `Query` on `PK` with an `SK` condition serves the first path efficiently. However, `status = PENDING` is not part of the primary key: scanning the whole table with `FilterExpression` to find orders by status typically leads to huge cost and latency. Similarly, to sort orders **within the same customer** by amount without scanning/sorting in Java, we need an alternate sort key.

**Secondary indexes** are DynamoDB's mechanism for providing additional *access patterns* on a table. Still, GSIs and LSIs are not interchangeable: they differ in partition key, creation timing, read consistency, storage limits, and cost.

Within the **DynamoDB** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, this lesson connects to the module's broader goal: exploring how Java applications access NoSQL document, key–value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j; choosing drivers, designing reads/writes, indexes, consistency, transactions, scaling, and error handling. DynamoDB serves as a managed key–value/document example to deepen **query-driven index design**, rather than treating indexes as instantly synchronized replicas.

After this lesson, you will be able to:

1. Distinguish **global secondary indexes (GSI)** and **local secondary indexes (LSI)** by keys, consistency, and operations.
2. Design primary keys, index keys, and *sparse indexes* based on business queries.
3. Choose `KEYS_ONLY`, `INCLUDE`, or `ALL` projections to balance returned data, storage, and write amplification.
4. Understand why `ProjectionExpression`, `FilterExpression`, and `Limit` **do not** replace a proper index key.
5. Write Java with **AWS SDK for Java 2.x**: create schemas with GSI/LSI, `Query` by index, paginate, and handle read-after-write.
6. Evaluate RCU/WCU or request units, hot partitions, GSI back-pressure, the 10 GB item collection limit with LSIs, and backfill when adding a GSI.
7. Test index lag, wrong data types, stale index state, and schema migrations.

> **Principle:** Choose **keys from the query first**, then select GSI/LSI and projections. An index is not a magic tool that makes every filter cheap, and projected data is not guaranteed synchronously fresh for every read need.

## 2. Base Table, Keys, and Diagram of the Two Index Types

### 2.1. What Is a Source Item?

DynamoDB stores items composed of attributes. A primary key can be a partition key alone or **partition key + sort key**. Consider table `Orders` with a composite primary key:

~~~json
{
  "PK": "TENANT#t1#CUSTOMER#c19",
  "SK": "ORDER#2026-11-29T09:10:00Z#o108",
  "orderId": "o108",
  "tenantId": "t1",
  "customerId": "c19",
  "status": "PAID",
  "amountMinor": 255000,
  "gsiStatusPk": "TENANT#t1#STATUS#PAID",
  "gsiStatusSk": "2026-11-29T09:10:00Z#o108",
  "deliveryNote": "Deliver after 18:00",
  "version": 8
}
~~~

This JSON is a **human-readable logical representation**, not the raw wire payload of the low-level DynamoDB API: the low-level SDK represents each value using `AttributeValue` and types like `S`/`N`/`B`/`M`,...; for instance, `amountMinor` uses a DynamoDB Number with wire string `"255000"`.

Fields used in this lesson:

| Attribute | DynamoDB Type | Role |
|---|---|---|
| `PK` | String | Table partition key, combining tenant and customer |
| `SK` | String | Table sort key, ordered chronologically within customer |
| `gsiStatusPk` | String | **GSI partition key**, can differ from `PK` |
| `gsiStatusSk` | String | **GSI sort key**, supports time queries within status |
| `amountMinor` | Number | **LSI sort key**, by order value within the same `PK` |
| `orderId`, `status`, `version` | Appropriate types | Data that may be projected or kept only on the table |
| `deliveryNote` | String | Infrequently read data, e.g., omitted from projection |

**Design note:** `SK` combines a UTC timestamp and `orderId` to avoid key collisions if two orders share a timestamp. `gsiStatusSk` also includes orderId to keep pagination/sorting stable by identity. For descending order, use `ScanIndexForward=false` rather than inverting timestamps manually unless an explicit contract dictates it.

### 2.2. GSI and LSI View the Same Item Differently

~~~mermaid
flowchart LR
    B["Orders Table\nPK + SK\nfull item"]
    G["GSI_ByStatus\nGSI PK=gsiStatusPk\nGSI SK=gsiStatusSk\nkeys + orderId + amountMinor"]
    L["LSI_ByAmount\nPK same as table\nLSI SK=amountMinor\nKEYS_ONLY"]
    Q1["Query: PAID orders in tenant?\nQuery GSI"]
    Q2["Query: high-value orders\nof a specific customer?\nQuery LSI"]
    B -->|"Updates derived index\nasynchronously"| G
    B -->|"Local index structure\nsame partition key"| L
    G --> Q1
    L --> Q2
~~~

In the diagram:

- **Base table** stores full items and receives `PutItem`/`UpdateItem`/`DeleteItem`.
- **GSI** can group items by a partition key completely different from the base table's primary key. DynamoDB maintains GSIs **asynchronously**; GSI reads are strictly eventual consistent.
- **LSI** keeps the **same partition key as the base table** while using an alternate sort key. LSI queries can choose eventually consistent or strongly consistent reads.
- Applications never call `PutItem` directly on a GSI/LSI. They **write to the table**, and DynamoDB updates the corresponding indexes.

## 3. GSI: Querying by a Partition Key Different from the Table

### 3.1. Definition and Properties

A **Global Secondary Index** has a partition key and optional sort key; the GSI's partition key **can differ** from the base table's partition key, allowing a GSI Query to span items across multiple base partitions.

On table `Orders`:

~~~text
Base table:
  PK = TENANT#t1#CUSTOMER#c19
  SK = ORDER#2026-11-29T09:10:00Z#o108

GSI_ByStatus:
  gsiStatusPk = TENANT#t1#STATUS#PAID
  gsiStatusSk = 2026-11-29T09:10:00Z#o108
~~~

Query:

~~~text
Find all PAID orders for tenant t1 in a date range,
without knowing customerId upfront.
~~~

This is why a GSI is needed: the table's `PK` cannot directly serve a `tenant + status` query across all customers.

### 3.2. `gsiStatusPk` Can Create a Hot Key

If you use `status` alone (`PENDING`, `PAID`, `CANCELLED`) as the GSI partition key, every `PAID` order across the system concentrates on one very hot key. Having many tenants does not help distribute traffic if the index key omits the tenant.

A tenant-scoped design:

~~~text
gsiStatusPk = TENANT#t1#STATUS#PAID
~~~

partitions across tenants to some degree, yet a single large tenant can still have a very hot key. When high throughput is genuinely required, you can **write shard** across buckets:

~~~text
TENANT#t1#STATUS#PAID#SHARD#00
TENANT#t1#STATUS#PAID#SHARD#01
...
TENANT#t1#STATUS#PAID#SHARD#07
~~~

Consequence: readers must `Query` multiple shards in bounded parallel, merge by `gsiStatusSk`, and maintain a separate cursor per shard. Sharding adds complexity and read cost; use it only with hotspot metrics rather than adding eight shards for every tenant by default.

### 3.3. GSIs Can Be Added to an Existing Table

Unlike LSIs, **GSIs can be created after a table is already live**, and can also be deleted via AWS workflows. When adding a GSI to a populated table, DynamoDB performs a **backfill** to build index entries from existing items. The index transitions through creating/indexing states; never route production readers to it as if it were complete right after the create request succeeds.

During GSI creation, monitor progress, capacity, and errors. Ongoing writes/updates also incur index maintenance cost; hot keys or insufficient capacity can trigger throttling even when the base table has spare capacity.

### 3.4. Eventual Consistency Reads Only

GSIs do not support `ConsistentRead=true`. After a successful table write:

~~~mermaid
sequenceDiagram
    participant A as Java API
    participant T as Orders table
    participant I as GSI_ByStatus
    A->>T: Update status PENDING -> PAID
    T-->>A: Write success
    Note over T,I: GSI updates asynchronously
    A->>I: Query PAID immediately
    I-->>A: May not see new order yet
    Note over T,I: GSI catches up later
    A->>I: Query again
    I-->>A: Observes new projection
~~~

A successful GSI query returning an empty set **is not** proof the base table lacks matching items. If an endpoint must read its just-committed write, use `GetItem`/`Query` on the base table with strong consistency when full primary keys are known, or an appropriate state-barrier/reconciliation flow. Never try to enable `ConsistentRead=true` on a GSI: the request is unsupported.

## 4. LSI: Keeping the Partition Key, Swapping the Sort Key

### 4.1. Mandatory Requirements

A **Local Secondary Index** must have:

- A partition key **identical** to the base table's partition key.
- A **different** sort key from the table's sort key, taken from a suitable scalar String/Number/Binary attribute.
- An LSI declared **at table creation time**; you cannot add an LSI to an existing table via a standard index update operation.

Example:

~~~text
Base:
  PK = TENANT#t1#CUSTOMER#c19
  SK = ORDER#2026-11-29T09:10:00Z#o108

LSI_ByAmount:
  PK = TENANT#t1#CUSTOMER#c19   (unchanged)
  amountMinor = 255000          (alternate sort key)
~~~

Querying the LSI lets you find orders between 200,000 and 500,000 **for a known customer**. You cannot use an LSI to find all orders by status across all customers/tenants without knowing the table `PK`: changing the partition boundary requires a GSI or another table design.

### 4.2. LSIs Support Strongly Consistent Reads

When querying an LSI, you can choose `ConsistentRead=true` or `false`. This helps single-partition queries that need the latest successfully written data within standard DynamoDB consistency boundaries for the Region/table.

An LSI **does not mean** an ACID snapshot spanning multiple Queries or a multi-item transaction. Updating multiple independent items and reading via an LSI still requires a separate transactional design if whole-group atomicity is required.

### 4.3. The 10 GB Item Collection Limit

If a table has **any LSI**, an *item collection* consists of the base table items plus all LSI entries sharing the same **base partition key** value, subject to a **10 GB limit per partition key value**.

~~~text
PK = TENANT#t1#CUSTOMER#c19
  Base table items:        7.5 GB
  LSI_ByAmount entries:    1.2 GB
  Other LSIs:              0.7 GB
  Total item collection:   9.4 GB
~~~

These figures are purely illustrative. Once exceeded, DynamoDB can throw `ItemCollectionSizeLimitExceededException`, failing operations that grow the collection. Data under other partition keys can still be written if within their limits.

**Do not apply the LSI 10 GB item collection limit to GSIs or to every DynamoDB table.** It is a design constraint specific to **tables with LSIs**. If a partition key can grow without bound, revisit key/bucket design, partition data by time, or choose a GSI over an LSI.

### 4.4. Choosing LSI vs GSI on an Existing Production Table

LSIs must be declared during `CreateTable`. If an existing table lacks an LSI, you **cannot simply call `UpdateTable` to add one**. You must consider:

- Designing a GSI with an appropriate partition key, if eventual consistency guarantees are acceptable.
- Creating a new table, migrating/backfilling to a schema with an LSI, and cutting over traffic carefully.
- Changing access patterns or reorganizing the primary key if strong consistency is essential.

This decision must be evaluated **before launching a new table**, not after the application accumulates massive data.

## 5. Comparing GSI and LSI by Operational Criteria

| Criterion | GSI | LSI |
|---|---|---|
| Partition key | Can differ from base table | **Must match** base table |
| Sort key | Optional, can differ from table | **Must differ** from table sort key |
| Query scope | Across table partitions, by GSI key | Within a single base partition key |
| Creation timing | At table creation or added later | **Only at table creation** |
| Can index be deleted alone? | Yes, via GSI management workflow | Cannot be deleted separately from an existing table |
| Read consistency | **Eventual only** | Eventual or strong |
| Unprojected attributes | **Not auto-fetched by DynamoDB from table** | Can auto-fetch from table, incurring RCU/latency |
| Provisioned capacity | GSI has dedicated read/write capacity | Index operations draw from the table's capacity |
| On-demand mode | Follows table capacity mode and applicable request units | Follows table mode |
| Hotspots | Follows GSI partition key, may differ from base | Shares base partition key, still subject to item collection limit |
| 10 GB item collection | Limit does not apply to GSIs | **Applies per base PK on tables with LSIs** |
| Common count limit | Default max 20 GSIs/table, adjustable by quota | Max 5 LSIs/table |
| Writing to index | Not direct; updated from base table | Not direct; updated from base table |

Specific quotas, billing, and capabilities should be checked per Region/account/service version at deployment time. Do not confuse **local secondary index** with "an index living inside the application process": local refers to **sharing the base table's partition key**, not zero storage/throughput cost.

## 6. Projection: What Data Actually Lives in the Index?

### 6.1. Index Projection Is Attribute Copying, Not a Query Projection Expression

When creating a GSI/LSI, you choose a **projection type** specifying which attributes are stored in index entries.

**Always projected automatically:** the base table's partition key and sort key (if the table has a sort key), plus the index key attributes. Other attributes depend on configuration.

| `ProjectionType` | Data Stored in Index | Trade-off |
|---|---|---|
| `KEYS_ONLY` | Base primary keys and index key attributes | Small index, lighter non-key updates, no extra display data |
| `INCLUDE` | `KEYS_ONLY` + specified `NonKeyAttributes` | Returns common fields without reading base table; list must be managed |
| `ALL` | All attributes from the base item | Flexible index queries, but storage/write cost can surge |

For `GSI_ByStatus`:

~~~text
ProjectionType = INCLUDE
NonKeyAttributes = ["orderId", "amountMinor"]
~~~

A GSI entry for the sample item holds:

~~~json
{
  "PK": "TENANT#t1#CUSTOMER#c19",
  "SK": "ORDER#2026-11-29T09:10:00Z#o108",
  "gsiStatusPk": "TENANT#t1#STATUS#PAID",
  "gsiStatusSk": "2026-11-29T09:10:00Z#o108",
  "orderId": "o108",
  "amountMinor": 255000
}
~~~

This index **does not contain** `deliveryNote`, `version`, or `status` unless they are also projected. Even though `status` is encoded inside `gsiStatusPk`, the service should not assume a standalone attribute named `status` exists in the GSI entry.

### 6.2. Projection Limits with INCLUDE

DynamoDB caps the number of `NonKeyAttributes` in `INCLUDE` configurations (note the **total across secondary indexes**; per API docs, the sum of listed names cannot exceed 100 and an attribute included in two indexes counts twice). A single index's `NonKeyAttributes` list also has limits; check current quotas when creating.

This limit **does not apply in the same way** to `ALL` or `KEYS_ONLY`. Do not pick `ALL` just to "bypass" the INCLUDE limit without estimating index size, write costs, and data exposure.

### 6.3. Is Projection Always a Pure Cost Savings?

No. Every index entry consumes storage, and every index-relevant update consumes write capacity. Choosing `ALL` on items with large payloads causes updates to projected attributes to trigger frequent index updates.

Conversely, do not mechanically pick `KEYS_ONLY` if every list view must then fetch 50 items from the base table for a few small fields. Measure:

~~~text
Total cost =
  index reads
  + extra table reads (if needed)
  + index writes/maintenance
  + storage
  + latency/network and operational cost
~~~

This is a conceptual formula, not an official pricing schedule. Actual costs depend on Region, billing mode, bytes/item, consistency, and traffic volume.

### 6.4. `ProjectionExpression` in Query Does Not Alter Index Projection

Example:

~~~text
Query GSI with ProjectionExpression="orderId, amountMinor"
~~~

merely selects a subset of **fields already available from the index**. It **does not tell DynamoDB to fetch `deliveryNote` from the base table** during a GSI query, nor does it shrink the index on disk. On tables/LSIs, projection expressions also do not scale down RCUs proportionally to returned fields; read costs normally derive from read item sizes, not response bytes after attribute filtering.

Crucial distinction to avoid:

- **Index projection:** attributes stored/maintained inside the GSI/LSI from configuration time.
- **ProjectionExpression:** attributes the client asks to return in a single `GetItem`/`Query`/`Scan`.
- **FilterExpression:** filtering **after DynamoDB has read** the items matching the key condition.

These three concepts differ in purpose, timing, and cost.

## 7. Query Rules: KeyCondition vs FilterExpression

### 7.1. An Index Only Helps When Query Uses the Index Key

For GSI `GSI_ByStatus`:

~~~text
GSI partition key = gsiStatusPk
GSI sort key      = gsiStatusSk
~~~

An efficient `Query` uses:

~~~text
gsiStatusPk = "TENANT#t1#STATUS#PAID"
AND begins_with(gsiStatusSk, "2026-11")
~~~

The key condition requires an **equality match on the index partition key**; the sort key can use comparisons/ranges or `begins_with` matching its data type. Query cannot swap the key condition for "WHERE status = PAID" across all items and turn it into an index lookup automatically.

### 7.2. FilterExpression Does Not Shrink the Pre-Read Item Set

Suppose you query:

~~~text
gsiStatusPk = "TENANT#t1#STATUS#PAID"
FilterExpression: amountMinor > 1000000
~~~

DynamoDB reads index entries matching the key condition **before filtering**. Filtered-out entries can still consume read capacity. Therefore:

- `FilterExpression` is handy for trimming infrequent outliers when the key-matched set is already small.
- It is not a new index for `amountMinor`; if filtering by amount constantly over large sets, design another index key, bucket, or dedicated query model.
- A Query page can return **0 items yet still have `LastEvaluatedKey`** when the filter eliminates every item on the read page.

### 7.3. `Limit` and the 1 MB Page Cap

DynamoDB `Query` evaluates up to about **1 MB of data per response**. `Limit=50` caps **items evaluated before filtering**, promising neither "50 items after FilterExpression" nor loading all 50 if the byte limit is hit first.

To paginate properly:

1. Call `Query` with the same `tableName/indexName/keyConditionExpression`.
2. Read `response.items()`; do not assume exhaustion just because few items came back.
3. Read `response.lastEvaluatedKey()`.
4. If this map is non-empty, issue the next Query with `exclusiveStartKey` set to that exact map.
5. Finish only when `LastEvaluatedKey` is absent.

A non-empty `LastEvaluatedKey` means **stopped at a page boundary**, not a guarantee that the next page holds a matching item. Every page must handle deadlines, cursors, and request limits.

### 7.4. Secondary Indexes Do Not Use `GetItem`

`GetItem` requires the **table's primary key**. To read a GSI/LSI, use `Query` (or `Scan` when truly necessary and budgeted) with `indexName`. Never call `GetItem` with `gsiStatusPk` expecting DynamoDB to guess the index.

If a GSI projection includes base PK and SK, the application can use them to `GetItem` from the base table. That works for "GSI as locator" flows, though extra table reads add network round-trips and cost, and **do not fix items missing from the GSI altogether due to replication lag**.

## 8. AWS SDK for Java 2.x: Client and Schema Lifecycle

### 8.1. Share the Client, Close on Shutdown

Example using the low-level SDK v2 to work explicitly with `AttributeValue`:

~~~java
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

public final class DynamoDbProvider implements AutoCloseable {
    private final DynamoDbClient client;

    public DynamoDbProvider() {
        this.client = DynamoDbClient.builder()
                .region(Region.AP_SOUTHEAST_1)
                .credentialsProvider(DefaultCredentialsProvider.create())
                .build();
    }

    public DynamoDbClient client() {
        return client;
    }

    @Override
    public void close() {
        client.close();
    }
}
~~~

`AP_SOUTHEAST_1` is an illustrative Region, not universally suitable for every project. Use your deployment's credentials chain/IAM role, avoiding hardcoded keys/secrets or logging full requests. `DynamoDbClient` is shared across requests over the application lifecycle; never construct a new HTTP/AWS SDK client per Query call.

If using `DynamoDbEnhancedClient`, remember entity/index schema mappings must match real key attributes; Enhanced Client **does not automatically create** a GSI from annotations on an existing table.

### 8.2. Creating a Table with One GSI and One LSI

The following illustrates **creating a new table in a test environment** with AWS SDK for Java 2.x. Never run this directly on a production AWS account without proper permissions and infrastructure planning.

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

public final class OrdersSchema {
    private static KeySchemaElement key(String name, KeyType type) {
        return KeySchemaElement.builder()
                .attributeName(name)
                .keyType(type)
                .build();
    }

    private static AttributeDefinition attribute(
            String name, ScalarAttributeType type
    ) {
        return AttributeDefinition.builder()
                .attributeName(name)
                .attributeType(type)
                .build();
    }

    public static void create(DynamoDbClient client) {
        var localByAmount = LocalSecondaryIndex.builder()
                .indexName("LSI_ByAmount")
                .keySchema(
                        key("PK", KeyType.HASH),
                        key("amountMinor", KeyType.RANGE))
                .projection(Projection.builder()
                        .projectionType(ProjectionType.KEYS_ONLY)
                        .build())
                .build();

        var globalByStatus = GlobalSecondaryIndex.builder()
                .indexName("GSI_ByStatus")
                .keySchema(
                        key("gsiStatusPk", KeyType.HASH),
                        key("gsiStatusSk", KeyType.RANGE))
                .projection(Projection.builder()
                        .projectionType(ProjectionType.INCLUDE)
                        .nonKeyAttributes("orderId", "amountMinor")
                        .build())
                .build();

        CreateTableRequest request = CreateTableRequest.builder()
                .tableName("Orders")
                .attributeDefinitions(
                        attribute("PK", ScalarAttributeType.S),
                        attribute("SK", ScalarAttributeType.S),
                        attribute("amountMinor", ScalarAttributeType.N),
                        attribute("gsiStatusPk", ScalarAttributeType.S),
                        attribute("gsiStatusSk", ScalarAttributeType.S))
                .keySchema(
                        key("PK", KeyType.HASH),
                        key("SK", KeyType.RANGE))
                .localSecondaryIndexes(localByAmount)
                .globalSecondaryIndexes(globalByStatus)
                .billingMode(BillingMode.PAY_PER_REQUEST)
                .build();

        client.createTable(request);
        // Wait for the table and indexes to reach active state
        // before running Queries; avoid fixed sleep.
    }
}
~~~

Explanation:

- `attributeDefinitions(...)` lists only attributes **participating in table/index key schemas**, not every item attribute. DynamoDB requires no upfront schema declaration for `deliveryNote`.
- The table has `PK+SK`. The LSI **must** share `PK` and uses `amountMinor` as its alternate sort key.
- The GSI has independent `gsiStatusPk` and `gsiStatusSk`.
- With `PAY_PER_REQUEST`, omit `ProvisionedThroughput`. In provisioned mode, configure appropriate capacity for both the table and GSI.
- `ProjectionType.KEYS_ONLY` on the LSI means table/index keys are automatically projected, excluding `deliveryNote`.
- `ProjectionType.INCLUDE` on the GSI copies `orderId` and `amountMinor`. Base keys and GSI keys are **included automatically**.
- GSI/LSI names must be unique within the table; index key attributes must use declared String, Number, or Binary types.
- Creating a table is an asynchronous infrastructure operation; manage via IaC/deployment pipelines and wait for **ACTIVE** status before routing traffic.

**Do not reuse this logic to "add an LSI" to an existing table:** that requires creating a new table and migrating. Nor should you create indexes just because attributes exist: every index must serve a real query and carry a capacity budget.

### 8.3. SDK Resources, Retries, and Timeouts

`DynamoDbClient` uses AWS SDK retry mechanisms by default for eligible errors. For throughput throttling, configure exponential backoff with jitter aligned with end-to-end budgets. A write request can reach DynamoDB while its response is lost; **retries do not automatically make every operation idempotent**, especially counter increments, new ID generation, or external calls.

In production:

- Create the client at application scope and close it on shutdown.
- Use least-privilege IAM scoped to exact tables/indexes, separating schema-management permissions from read/write permissions.
- Set API call timeouts and attempt timeouts aligned with SLAs while monitoring SDK retries.
- Never run frequent `Scan` operations and merely raise retries on throttling; fix the access pattern or capacity.
- For DynamoDB Local/test endpoints, use endpoint overrides **strictly in test configuration**, never leaking test settings into production.

## 9. Java Querying a GSI: Reading Only Projected Attributes

### 9.1. Order List DTO

A GSI projection `INCLUDE(orderId, amountMinor)` suffices for a list view:

~~~java
import java.math.BigInteger;

public record OrderCard(
        String orderId,
        BigInteger amountMinor,
        String basePartitionKey,
        String baseSortKey
) {}
~~~

`BigInteger` represents integer minor currency units without `double` precision loss. If currency contracts fit within Java `long`, you can parse long with validation and overflow checks. Naming `amountMinor` assumes a consistent currency/unit contract; never infer currency from a bare integer.

### 9.2. Java Repository Querying by Status and Month

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

import java.math.BigInteger;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class OrderStatusIndexReader {
    public record Page(
            List<OrderCard> items,
            Map<String, AttributeValue> nextKey
    ) {}

    private final DynamoDbClient client;

    public OrderStatusIndexReader(DynamoDbClient client) {
        this.client = Objects.requireNonNull(client);
    }

    private static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    public Page listStatusByMonth(
            String authenticatedTenantId,
            String status,
            String yearMonthPrefix,
            Map<String, AttributeValue> startKey
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        if (!List.of("PENDING", "PAID", "CANCELLED")
                .contains(status)) {
            throw new IllegalArgumentException("invalid status");
        }
        if (yearMonthPrefix == null
                || !yearMonthPrefix.matches("[0-9]{4}-[0-9]{2}")) {
            throw new IllegalArgumentException("invalid YYYY-MM");
        }

        String indexPk = "TENANT#" + authenticatedTenantId
                + "#STATUS#" + status;

        QueryRequest.Builder request = QueryRequest.builder()
                .tableName("Orders")
                .indexName("GSI_ByStatus")
                .keyConditionExpression(
                        "#gpk = :pk AND begins_with(#gsk, :month)")
                .expressionAttributeNames(Map.of(
                        "#gpk", "gsiStatusPk",
                        "#gsk", "gsiStatusSk"))
                .expressionAttributeValues(Map.of(
                        ":pk", s(indexPk),
                        ":month", s(yearMonthPrefix)))
                .consistentRead(false)
                .scanIndexForward(false)
                .limit(50)
                .returnConsumedCapacity(
                        ReturnConsumedCapacity.TOTAL);

        if (startKey != null && !startKey.isEmpty()) {
            request.exclusiveStartKey(startKey);
        }

        QueryResponse response = client.query(request.build());
        List<OrderCard> cards = response.items().stream()
                .map(item -> new OrderCard(
                        item.get("orderId").s(),
                        new BigInteger(item.get("amountMinor").n()),
                        item.get("PK").s(),
                        item.get("SK").s()))
                .toList();

        return new Page(cards, response.lastEvaluatedKey());
    }
}
~~~

Assumptions:

1. `authenticatedTenantId` has been verified at the HTTP/service layer. Validate/encode ID formats before constructing keys.
2. `yearMonthPrefix` matches the prefix of `gsiStatusSk` in UTC normalized by writers. This reader validates YYYY-MM shape without verifying months 01–12; production needs full validation.
3. Only items with **all GSI key attributes of the right types** appear in this index. If a writer omits `gsiStatusPk` or `gsiStatusSk`, the Query can miss orders.
4. `orderId` and `amountMinor` are configured as projected; `PK` and `SK` are projected automatically. Thus the code maps a complete `OrderCard` without touching the base table.
5. `consistentRead(false)` makes explicit that GSIs are eventual only; **never** change it to `true`.
6. `lastEvaluatedKey()` is preserved intact for the next page. Never build a cursor from `gsiStatusSk` alone because multiple GSI items can share sort keys and DynamoDB's cursor also carries base key attributes.
7. `Query` consumes billed capacity/throughput; `limit(50)` and the 1 MB cap require the caller to paginate if loading further business pages.

This uses the low-level SDK: the Java compiler needs `software.amazon.awssdk:dynamodb` and a Java version supporting `record` and `Stream.toList()`. Snippets assume placement in appropriate Java files/packages with imports.

### 9.3. Never Send Raw `LastEvaluatedKey` from Browsers Unchecked

`LastEvaluatedKey` reveals query keys/cursors. APIs should wrap it in an **opaque token** with integrity and scope checks:

~~~text
Token payload:
  indexName
  tenantId from auth context
  status + YYYY-MM
  scanIndexForward
  LastEvaluatedKey
  schema/token version
  expiry

Token = encode(payload) + integrity protection (HMAC/signature)
~~~

Before using a cursor, validate the signature, TTL, tenant scope, and query parameters to prevent clients from tampering with keys/cursors or reusing another tenant's token. If the token holds sensitive info, encrypt it per policy rather than plain Base64.

For multi-shard Queries, a single token must store the **cursor state of every shard** alongside merge/sort rules. Tokens must never contain AWS credentials.

## 10. Java Querying an LSI: Strong Reads and Table Fetches

### 10.1. Query by `PK` and Amount Range

In `LSI_ByAmount`, the index sort key is `amountMinor` (Number). Suppose we want orders between 200,000 and 500,000 minor units for **a specific customer**:

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;
import java.util.Map;

public final class CustomerAmountIndexReader {
    private final DynamoDbClient client;

    public CustomerAmountIndexReader(DynamoDbClient client) {
        this.client = client;
    }

    private static AttributeValue text(String value) {
        return AttributeValue.builder().s(value).build();
    }

    private static AttributeValue number(long value) {
        return AttributeValue.builder()
                .n(Long.toString(value)).build();
    }

    public QueryResponse queryAmountRange(
            String authenticatedTenantId,
            String customerId,
            long minAmount,
            long maxAmount
    ) {
        if (minAmount < 0 || minAmount > maxAmount) {
            throw new IllegalArgumentException("invalid amount range");
        }
        String basePk = "TENANT#" + authenticatedTenantId
                + "#CUSTOMER#" + customerId;

        QueryRequest request = QueryRequest.builder()
                .tableName("Orders")
                .indexName("LSI_ByAmount")
                .keyConditionExpression(
                        "#pk = :pk AND #amount BETWEEN :lo AND :hi")
                .expressionAttributeNames(Map.of(
                        "#pk", "PK",
                        "#amount", "amountMinor"))
                .expressionAttributeValues(Map.of(
                        ":pk", text(basePk),
                        ":lo", number(minAmount),
                        ":hi", number(maxAmount)))
                .consistentRead(true)
                .scanIndexForward(false)
                .limit(25)
                .returnConsumedCapacity(
                        ReturnConsumedCapacity.TOTAL)
                .build();

        return client.query(request);
    }
}
~~~

**Note:** Results here include only attributes projected into the LSI (`KEYS_ONLY` gives base PK, base SK, and `amountMinor`), since the Query requests nothing else. Fetching `deliveryNote` via the LSI causes extra reads from the base table, adding latency and read cost.

### 10.2. An LSI Can Request Unprojected Fields

For an infrequent screen needing `deliveryNote`:

~~~java
QueryRequest request = QueryRequest.builder()
        .tableName("Orders")
        .indexName("LSI_ByAmount")
        .keyConditionExpression(
                "#pk = :pk AND #amount >= :min")
        .projectionExpression(
                "#pk, #sk, #amount, #note")
        .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#sk", "SK",
                "#amount", "amountMinor",
                "#note", "deliveryNote"))
        .expressionAttributeValues(Map.of(
                ":pk", text(basePk),
                ":min", number(200000)))
        .consistentRead(true)
        .build();
~~~

Because `deliveryNote` is not projected into the LSI, DynamoDB can automatically **fetch the item from the base table** to return it. Consequently:

- The query no longer reads only the bytes of the LSI entry.
- Read cost and latency can rise; fetching base items consumes read capacity.
- If a screen needs this field on every request, consider `INCLUDE` projection at **table creation time** (you cannot alter an existing LSI's projection via UpdateTable).
- If only needed occasionally, `KEYS_ONLY` + table fetch may be reasonable.

**Crucial contrast:** Adding `#note` to `ProjectionExpression` on **GSI_ByStatus** when that field is absent from the GSI projection does not make DynamoDB fetch it from the base table; the query cannot retrieve unprojected fields that way. To read it, `GetItem` by base PK/SK or revise the GSI/projection strategy.

### 10.3. When Does LSI Strong Consistency Not Solve the Problem?

If an item is written to the table and LSI in the same Region, `ConsistentRead=true` is a valid option for LSI queries. However:

- It does not create a transaction spanning multiple independent reads.
- It does not enable **cross-partition** queries when base `PK` is unknown.
- It does not fix application bugs computing wrong `amountMinor` or tenant keys.
- It does not guarantee replicas of **cross-Region global tables** immediately observe writes under all replication modes; inspect the global tables consistency mode separately.
- It does not make `GSI_ByStatus` strongly consistent.

Choose an LSI for matching access patterns and consistency contracts, not because "local = always cheaper than GSI".

## 11. Sparse Index: Indexing Only Qualifying Items in a GSI

### 11.1. Items Do Not Have to Appear in Every GSI

A GSI holds an entry for an item only when all required index key attributes are present with valid data types. If a GSI has both partition and sort keys, an item missing either has no entry.

Suppose an operations screen only needs a list of **open orders**. We can define:

~~~text
GSI_OpenOrders:
  openPk = TENANT#t1#OPEN
  openSk = 2026-11-29T09:10:00Z#o108

Only PENDING/PROCESSING items have openPk and openSk.
PAID/CANCELLED items lack those two attributes.
~~~

When an order becomes `PAID`, the writer **REMOVEs** `openPk` and `openSk` from the base item; DynamoDB updates the derived GSI to drop the old entry. This is a **sparse GSI**, keeping the index smaller when queried items form a small subset.

Example with 2% of 100 million orders open:

| Option | Logical Index Set | Trade-off |
|---|---|---|
| GSI for all statuses | Nearly 100M items carry index keys | Supports all statuses, high storage/write amplification |
| GSI for open orders only | Roughly 2M items per assumption | Smaller, suited to operations dashboards |
| `Scan` and filter | Reads many items then drops most | Usually expensive/slow if called often |

Numbers are illustrative; real cost depends on item size, state-transition frequency, and throughput. **Sparse does not give strong consistency**: newly opened orders may lag before appearing, and newly closed ones may linger briefly due to update propagation. For inventory deduction or permission checks, validate/write conditionally on the source table.

### 11.2. Key Attributes Must Be Stable and Correctly Typed

GSI/LSI key attributes must use scalar String, Number, or Binary key types. Never use a List, Map, or Set directly as a partition/sort key. If a writer stores `gsiStatusSk` as Number when the key schema expects String, schema/validation errors can occur.

Use a tested key codec/mapper:

~~~text
statusPk(tenantId, status) -> "TENANT#t1#STATUS#PAID"
statusSk(instant, orderId) -> "2026-11-29T09:10:00Z#o108"
amountMinor(number) -> DynamoDB Number "255000"
~~~

To index elements of a List or Set, model derived scalar item/key entries per access pattern; DynamoDB secondary indexes are not automatic inverted indexes over collection elements.

## 12. Updating Status and GSI Keys in the Same Item Mutation

### 12.1. Denormalization Bug When Splitting Writes

Wrong:

~~~text
UpdateItem #1: SET status = "PAID"
UpdateItem #2: SET gsiStatusPk = "TENANT#t1#STATUS#PAID"
~~~

If the Java service crashes between requests, the table holds `status=PAID` while still carrying `gsiStatusPk` for `PENDING`. That is an **application bug**, not merely GSI propagation lag.

When both attributes live on **the same item**, update `status`, GSI keys, and `version` inside **one conditional `UpdateItem`** to avoid intermediate states on the source item.

### 12.2. Java `UpdateItem` with Optimistic Concurrency

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;
import java.util.Map;

public final class OrderStatusWriter {
    private final DynamoDbClient client;

    public OrderStatusWriter(DynamoDbClient client) {
        this.client = client;
    }

    private static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    private static AttributeValue n(long value) {
        return AttributeValue.builder().n(Long.toString(value)).build();
    }

    public UpdateItemResponse markPaid(
            String basePk,
            String baseSk,
            String newStatusPk,
            String newStatusSk,
            long expectedVersion
    ) {
        if (expectedVersion < 1) {
            throw new IllegalArgumentException("invalid version");
        }
        long nextVersion = Math.addExact(expectedVersion, 1);

        UpdateItemRequest request = UpdateItemRequest.builder()
                .tableName("Orders")
                .key(Map.of(
                        "PK", s(basePk),
                        "SK", s(baseSk)))
                .updateExpression(
                        "SET #status = :paid, " +
                        "#gpk = :newPk, #gsk = :newSk, " +
                        "#version = :next")
                .conditionExpression(
                        "#status = :pending AND #version = :expected")
                .expressionAttributeNames(Map.of(
                        "#status", "status",
                        "#gpk", "gsiStatusPk",
                        "#gsk", "gsiStatusSk",
                        "#version", "version"))
                .expressionAttributeValues(Map.of(
                        ":paid", s("PAID"),
                        ":pending", s("PENDING"),
                        ":newPk", s(newStatusPk),
                        ":newSk", s(newStatusSk),
                        ":expected", n(expectedVersion),
                        ":next", n(nextVersion)))
                .returnValues(ReturnValue.ALL_NEW)
                .returnConsumedCapacity(
                        ReturnConsumedCapacity.TOTAL)
                .build();

        return client.updateItem(request);
    }
}
~~~

Constraints to remember:

- `newStatusPk` and `newStatusSk` must be built from **authenticated identity, status, and consistent timestamps**, never accepting arbitrary raw keys from HTTP.
- `ConditionExpression` executes on the source table; if version/status changed, `ConditionalCheckFailedException` signals a precondition conflict, not an infrastructure failure.
- `UpdateItem` updates multiple attributes **within the same item** under DynamoDB's atomicity boundary; the GSI is maintained **asynchronously** afterward so Queries may still observe the prior state briefly.
- When a GSI key changes, the index may have to delete the old entry and insert a new entry, adding write cost.
- This command does not by itself manage payment idempotency or external event publishing outside DynamoDB.

### 12.3. Distinguishing Conflicts from Timeouts

~~~java
try {
    writer.markPaid(pk, sk, paidPk, paidSk, expectedVersion);
    // Base UpdateItem was accepted.
} catch (ConditionalCheckFailedException conflict) {
    // Reload by PK/SK to classify stale version,
    // invalid state transition, or already-applied retry.
}
~~~

If the SDK encounters a network timeout **after sending the request**, the outcome can be unknown: read the item by base key, compare version/request ID, and reconcile. Do not generate a new ID or bump expectedVersion blindly until the update is verified.

### 12.4. Removing Sparse Index Keys on Order Closure

An `UpdateExpression` can combine `SET` and `REMOVE`:

~~~text
SET status = "PAID", version = version + 1
REMOVE openPk, openSk
~~~

This is **explanatory pseudocode**, not a literal runnable update expression where field names need aliases and version needs conditions. Removing `openPk/openSk` drops the item from the sparse index once the GSI syncs. When reopening an order, restore both keys. Removing only one key may omit the index entry while leaving stale metadata on the item; enforce consistent invariants.

## 13. Cost: Index Storage, Read Capacity, and Write Amplification

### 13.1. Index Size

GSI/LSI stores copies of keys and projected attributes plus overhead. `ALL` can make the index nearly as large as or larger than the table depending on dataset; `KEYS_ONLY` is smallest; `INCLUDE` falls in between depending on included field count and size.

~~~text
storageIndex ≈ index entry count ×
  (bytes of base keys + index keys
   + projected attributes + overhead)
~~~

This is a conceptual estimate, not an AWS billing formula. Never use `sizeof(Java object)` as a proxy for actual bytes stored in DynamoDB.

### 13.2. One Base Write Can Trigger Multiple Index Writes

~~~text
Update base item
  -> base table write
  -> GSI_ByStatus update if key/projected attrs changed
  -> LSI_ByAmount update if key/projected attrs changed
  -> sparse GSI_OpenOrders insert/delete if membership changed
~~~

Changing a GSI key from `PENDING` to `PAID` can require removing the old entry and inserting the new one. Changing an unprojected attribute that is not an index key may leave the GSI entry untouched, even though the base table still incurs a write cost.

WCU/write request units round up by item/index entry size steps (typically 1 KB steps for standard writes). If adding small projected fields leaves entries under the same capacity threshold, per-entry write units might not change; still measure storage, network, and index update frequency.

### 13.3. GSI Read Capacity Differs from LSI

GSI Queries consume read capacity from the **GSI**; in provisioned mode a GSI has separate read/write throughput. LSI Queries and fetches of unprojected attributes from the base table consume **table** capacity accordingly.

The AWS SDK can request consumption details:

~~~java
QueryRequest request = QueryRequest.builder()
        .tableName("Orders")
        .indexName("GSI_ByStatus")
        .keyConditionExpression("#gpk = :pk")
        .expressionAttributeNames(
                Map.of("#gpk", "gsiStatusPk"))
        .expressionAttributeValues(
                Map.of(":pk", AttributeValue.builder()
                        .s("TENANT#t1#STATUS#PAID").build()))
        .returnConsumedCapacity(ReturnConsumedCapacity.INDEXES)
        .build();

QueryResponse response = client.query(request);
ConsumedCapacity consumed = response.consumedCapacity();
// Reconcile table/index capacity against AWS metrics and billing.
~~~

Never extrapolate linearly from a 10-item test to hundreds of millions of items; measure across item-size distributions, read consistency, filters, item collections, and index update rates.

### 13.4. GSI Back-Pressure Can Throttle the Base Table

**Insufficient GSI capacity or a hot GSI partition can cause base-table writes to be throttled** even when the base table itself has plenty of spare throughput.

~~~mermaid
flowchart LR
    API["Java UpdateItem Orders"]
    T["Base table\nevenly distributed PK"]
    G["GSI_ByStatus\nhot statusPk"]
    X["Write throttled\nGSI back-pressure"]
    API --> T --> G --> X
~~~

If an index key is just `PAID`, all paid orders concentrate heavily; a GSI's partition distribution is **independent** of the base table's distribution. Monitor throttling reasons (index write provisioned, on-demand max, key-range/hot partition, account limit) and index metrics rather than inspecting only total base table WCU.

### 13.5. Choosing Projection by Workload

| Workload | Projection to Test | What to Measure |
|---|---|---|
| Dashboard needs orderId + amountMinor | `INCLUDE` two fields | Extra write/storage vs saved table GETs |
| Only needs base PK/SK as locator | `KEYS_ONLY` | Extra GET cost if displaying many fields |
| Almost every query needs small whole items | `ALL` may fit | Storage/write amplification, consistency |
| Items have large payloads, API needs 2 fields | `INCLUDE`/`KEYS_ONLY` | Index/network bytes, latency |
| LSI occasionally needs deliveryNote | `KEYS_ONLY` + fetch when needed | Read cost/latency of table fetches |

No projection type is universally optimal. On a GSI, unprojected fields **cannot be auto-fetched**; on an LSI, they can be fetched at a cost. This is an architectural trade-off, not just a display toggle.

## 14. Adding a GSI to a Live Table: Backfill and Migration

### 14.1. An Online Process, Yet Not Instantaneous

~~~mermaid
flowchart TD
    A["Define access pattern and projection"]
    B["Prepare writers/key schema/metrics"]
    C["UpdateTable creates GSI"]
    D["Index CREATING\nDynamoDB backfills"]
    E{"Index ACTIVE\nand data passes checks?"}
    F["Readers stay on old path\nor controlled fallback"]
    G["Canary Query via GSI"]
    H["Shift traffic gradually"]
    I["Monitor throttle/lag/cost"]
    A --> B --> C --> D --> E
    E -->|"No"| F --> E
    E -->|"Yes"| G --> H --> I
~~~

During backfill, monitor `IndexStatus`, index throughput, and data completeness. Do not switch production queries onto the GSI immediately when the create-index request is accepted. Reaching ACTIVE is necessary, and migration must also verify writers populate valid keys and old items backfilled as expected.

### 14.2. Legacy Data Can Violate the Index Key Schema

Common causes:

- Legacy items have `gsiStatusSk` as Number while the GSI key expects String.
- Some legacy items lack `gsiStatusPk`, so **no entry is indexed** (data-driven sparsity).
- Old writers used local timezones while new writers use UTC, skewing sort order.
- Attribute `amountMinor` is String in some items and Number in others, breaking decoders.
- Item key attributes exceed type/size limits, causing backfill violations.

Audit and repair data, align writer versions, and run index key violation checks where appropriate. An index will not auto-generate `gsiStatusPk` from `status` for historical items.

### 14.3. Changing Projection or LSI

Do not treat `ProjectionType`/`NonKeyAttributes` on an existing GSI as mutable in place. To add `deliveryNote`:

1. Create a new GSI `GSI_ByStatus_v2` with the tested projection.
2. Wait for backfill/ACTIVE, measure read/write cost, and run canaries.
3. Shift readers gradually to v2, keeping a valid fallback.
4. Once unreferenced, delete the old GSI per plan.

LSIs **cannot be added or removed independently on an existing table**: you generally need a new table design and migration. If using DynamoDB Streams to copy updates during migration, consumers must be idempotent, checkpointed, handle retries/ordering, and reconcile at the end.

## 15. What Indexes Do Not Guarantee: Uniqueness, Transactions, and RYW

### 15.1. A GSI Is Not a Unique Constraint

Two different base items can share the same GSI key value. Thus:

~~~text
GSI_ByEmail:
  emailNormalized = "user@example.test"

Two distinct base items can still share emailNormalized.
~~~

Never implement `Query GSI; if empty then PutItem` to enforce unique email/username: GSIs are eventual, and there is a race between check and write.

For business keys that must be unique, use a **claim/sentinel item** keyed by canonical email with `ConditionExpression=attribute_not_exists(PK)` on an appropriately keyed table, or `TransactWriteItems` creating the claim alongside the entity within supported DynamoDB transaction limits. Handle retries, ownership, email changes, and claim cleanup.

### 15.2. Read-After-Write Must Know Which Source It Reads

~~~text
PUT /orders/O-108/status
   -> UpdateItem on table by PK/SK and version

GET /orders/O-108
   -> GetItem ConsistentRead=true by PK/SK

GET /operations/orders?status=PAID
   -> Query GSI eventual, may lag
~~~

The two APIs have different consistency contracts despite using the same DynamoDB table. An empty GSI Query does not prove the earlier `UpdateItem` failed.

### 15.3. Java `GetItem` with Strong Read on the Table

~~~java
import software.amazon.awssdk.services.dynamodb.model.*;

GetItemRequest request = GetItemRequest.builder()
        .tableName("Orders")
        .key(Map.of(
                "PK", AttributeValue.builder().s(basePk).build(),
                "SK", AttributeValue.builder().s(baseSk).build()))
        .consistentRead(true)
        .build();

GetItemResponse response = client.getItem(request);
if (response.hasItem()) {
    // Read status/version and verify tenant/authorization.
} else {
    // Key absent on a successful read, distinct from network errors.
}
~~~

Strong consistency here applies to the **base table** within DynamoDB-supported capabilities, not GSIs. If the caller knows base PK/SK, this is the proper read path when confirming the latest committed version after a write.

### 15.4. Table Transactions Do Not Make GSIs Strongly Consistent

`TransactWriteItems` executes a set of operations on **table items** atomically within service limits. GSIs are derived structures maintained by DynamoDB; a transaction on the base table **does not** turn a GSI `Query` into a strong read.

When MongoDB is the source and DynamoDB holds a projection, DynamoDB transactions also do not commit atomically with MongoDB, Redis, Cassandra, or Neo4j. Multi-store architectures require outbox, idempotent consumers, checkpoints, and reconciliation.

## 16. Common Errors: Distinguishing Index Issues from Missing Data

### 16.1. Classification Table When Using the Java SDK

| Symptom / Error Category | Possible Meaning | Correct Action |
|---|---|---|
| `Query GSI` returns nothing right after `UpdateItem` | GSI has not caught up or item lacks index key | Check consistency contract, verify source table and index keys |
| `ValidationException` with `ConsistentRead=true` on GSI | GSIs do not support strong reads | Use eventual GSI or base table/LSI where suitable |
| `ValidationException` on sort/index key type | Writer used wrong String/Number/Binary | Fix mapper and data, do not retry unchanged |
| GSI Query requests unprojected field | Unprojected attributes cannot be fetched from GSI | Project upfront, use `GetItem`, or create a new GSI |
| `ItemCollectionSizeLimitExceededException` | Item collection on an LSI table may exceed 10 GB | Bucket/archive data, evaluate schema migration |
| `ProvisionedThroughputExceededException`/`ThrottlingException` | Table or GSI hit capacity limit or hot partition | Inspect throttling reasons/ARN, backoff/jitter, fix key/capacity |
| `ConditionalCheckFailedException` | ConditionExpression no longer met | Handle conflict/replay, do not treat as timeout |
| `ResourceNotFoundException` | Table/index missing, unavailable, or wrong name/Region | Verify deployment, status, config, and permissions |
| `AccessDeniedException`/IAM errors | Role lacks permission to Query index/table | Fix least-privilege policy, do not retry blindly |
| `DynamoDbException` after timeout/network | Uncertain whether write was applied | Query base item/ledger by stable ID to reconcile |
| `Query` returns 0 after filter with cursor remaining | Filter dropped all items on read page | Continue via `LastEvaluatedKey` or revise access pattern |
| LSI Query very slow returning `deliveryNote` | LSI fetches unprojected data from base table | Measure consumed capacity, reconsider projection/schema |
| New index `CREATING` | Backfill incomplete | Wait for index `ACTIVE` and validate data before switching readers |

Exact exception/response names vary by AWS SDK/version and cause. The key rule is **never conflate "index did not return item" with "source item does not exist"**, and never turn every error into `404`.

### 16.2. Short Runbook for Debugging a GSI Query Miss

Suppose the API successfully wrote order `o108`, yet `GSI_ByStatus` does not list it:

1. Verify the app queries the **right Region, account, table, and indexName**.
2. Inspect the base item via `GetItem` by real `PK/SK`; verify tenant and authorization.
3. Verify `gsiStatusPk` and `gsiStatusSk` are **present, properly typed, and encoded correctly**.
4. Compare `begins_with` prefixes and timezone/case of `gsiStatusSk` against the stored string.
5. Check index status is `ACTIVE`; if newly created, inspect backfill progress and key violations.
6. Check GSI replication lag/throttling metrics; eventual reads can lag.
7. Check projection: if the item appears but fields are missing, `INCLUDE` probably omits them.
8. Check pagination logic: did the client follow `LastEvaluatedKey`, or did FilterExpression drop a full page?
9. When searching by tenant/status from the UI, do not use base GetItem to infer **completeness of the whole GSI list**.
10. Record traces with query pattern and index name, avoiding logging full PKs/PII/sensitive tokens.

### 16.3. Never Handle Throttling with Infinite Retries

Throttling signals the need for backoff/jitter and reviewing capacity/hot partitions. A retry storm across thousands of Java instances worsens the outage.

Remedies:

- Cap concurrency and total attempts within deadlines.
- Use AWS SDK v2's standard retry mechanisms with appropriate backoff.
- Determine whether the **table or GSI** is throttling via reason metadata; raise capacity on the right resource if needed.
- For hot GSI keys, consider sharding, lowering write rate, or re-bucketing keys to match access patterns.
- Measure p95/p99 and error rates after changes; do not assume raising WCU fixes a localized hot key.

### 16.4. Index Projection Limits Can Become Business Bugs

If the "Order Details" screen uses `GSI_ByStatus` with `INCLUDE(orderId, amountMinor)` and tries to display `deliveryNote`, never interpret the missing field in the projection as "customer left no delivery note". It simply means **the data was not projected into the index**.

Distinguish:

~~~text
Absent from base table
   !=
Absent from GSI due to lag/sparse key
   !=
Not projected into GSI
   !=
Attribute genuinely unset on source item
~~~

Each case requires a different action and error response; when permissions, pricing, or payments are involved, misclassification causes real incidents.

## 17. Testing GSIs, LSIs, and Projections

### 17.1. Mandatory Test Matrix

| Scenario | Setup | Expected Result |
|---|---|---|
| Base table Query | Multiple orders sharing `PK` | Sorted by base `SK`, supports SK range |
| GSI by status | Different customers same tenant/status | Queryable by GSI `gsiStatusPk` without knowing customer |
| LSI by amount | One customer with multiple `amountMinor` values | Query by same `PK` + amount range/order |
| GSI read right after write | Update status then query immediately | Tolerates index lag; never promises strong |
| LSI strong read | Update source then Query LSI `ConsistentRead=true` | Observes strong consistency contract within supported scope |
| GSI `ConsistentRead=true` | Attempt to enable on GSI Query | Request rejected cleanly, never silently downgraded |
| `KEYS_ONLY` projection | Query LSI/GSI requesting keys only | Base keys and index key present |
| GSI `INCLUDE` | Query `orderId, amountMinor` | Projected fields returned; `deliveryNote` not auto-fetched |
| LSI unprojected field | Request `deliveryNote` from `KEYS_ONLY` LSI | Table fetch occurs; cost/latency rise can be observed |
| Sparse GSI membership | Item missing `openPk` or `openSk` | Not indexed; appears after keys added and propagated |
| Changing GSI key | PENDING → PAID | Old entry removed gradually, new entry appears, no instant handover assumed |
| Wrong GSI key type | `gsiStatusPk` Number instead of String | Write validation/violation caught, reader does not crash |
| 1 MB Query page | Many items and large payloads | Cursor returned, paginates cleanly to end |
| Filter drops whole page | `FilterExpression` matches nothing | Empty items yet cursor still present |
| Hot GSI partition | Heavy writes sharing `gsiStatusPk` | Measure throttling/latency, evaluate sharding |
| GSI back-pressure | Under-provisioned GSI in test | Base writes can throttle; error source logged |
| GSI online backfill | Create GSI on populated table | Wait for ACTIVE, verify data/violations before cutover |
| LSI near 10 GB | Simulate/estimate large item collection | Alert prior to threshold, archival/bucketing plan |
| Conditional update | Two writers same expected version | One writer wins, other gets conflict |
| Timeout after base write | Drop response after server applies write | Reconcile by base PK/SK/version, no duplicate side effects |
| Restricted IAM | Role permitted to Query only chosen index | Least privilege enforced; no admin credentials in API |
| Tenant boundary | Client attempts to use another tenant's cursor/PK | Cursor and tenant scope rejected, no leak |

### 17.2. Unit Testing Key Codecs Before Writing to DynamoDB

To prevent GSI formatting mistakes, isolate key builders as pure functions:

~~~java
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.util.Objects;

public final class OrderIndexKeys {
    private OrderIndexKeys() {}

    public static String statusPk(String tenantId, String status) {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(status);
        // Before calling, the application must validate charset/length
        // and obtain tenantId from the authenticated context.
        return "TENANT#" + tenantId + "#STATUS#" + status;
    }

    public static String statusSk(
            Instant createdAt,
            String orderId
    ) {
        Objects.requireNonNull(createdAt);
        Objects.requireNonNull(orderId);
        // Sample contract supports whole-second timestamps only,
        // keeping ISO UTC strings at fixed precision/width.
        if (createdAt.getNano() != 0) {
            throw new IllegalArgumentException(
                    "createdAt must have whole-second precision");
        }
        return DateTimeFormatter.ISO_INSTANT.format(createdAt)
                + "#" + orderId;
    }
}
~~~

**Point to test:** This function intentionally **rejects sub-second timestamps** so every writer uses one resolution matching the illustrative keys in this lesson. If a system requires millisecond/microsecond ordering, change **both writers and readers** to a matching fixed-width UTC contract (e.g., ISO with exactly three millisecond digits, or zero-padded epoch milliseconds). Never use `ISO_INSTANT` with variable fractional digits and assume lexicographic key order holds across every pair of timestamps.

JUnit 5 example:

~~~java
import org.junit.jupiter.api.Test;
import java.time.Instant;
import static org.junit.jupiter.api.Assertions.*;

public class OrderIndexKeysTest {
    @Test
    void scopedPartitionKey() {
        assertEquals(
                "TENANT#t1#STATUS#PAID",
                OrderIndexKeys.statusPk("t1", "PAID"));
    }

    @Test
    void stableSortKeyForSameInstantAndId() {
        var time = Instant.parse("2026-11-29T09:10:00Z");
        assertEquals(
                OrderIndexKeys.statusSk(time, "o108"),
                OrderIndexKeys.statusSk(time, "o108"));
    }

    @Test
    void wholeSecondsPreserveChronologicalOrder() {
        String earlier = OrderIndexKeys.statusSk(
                Instant.parse("2026-11-29T09:10:00Z"), "o108");
        String later = OrderIndexKeys.statusSk(
                Instant.parse("2026-11-29T09:10:01Z"), "o109");
        assertTrue(earlier.compareTo(later) < 0);
    }

    @Test
    void rejectsFractionalSecondsInsteadOfSilentlyReordering() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderIndexKeys.statusSk(
                        Instant.parse("2026-11-29T09:10:00.100Z"),
                        "o109"));
    }
}
~~~

The final two tests verify ordering at **second** precision and reject data breaking the contract. If sub-second ordering is needed, implement a fixed-width codec and test timestamps like `09:10:00.000Z`, `09:10:00.100Z`, and `09:10:00.100500Z` before rollout instead of silently truncating business precision.

### 17.3. Integration Testing with DynamoDB Local

In an isolated test environment, you can use DynamoDB Local or an AWS test environment (to verify real distributed characteristics/latency):

1. Create table `Orders` with base keys, `GSI_ByStatus`, and `LSI_ByAmount` matching the schema.
2. Wait for table/indexes to become ready; write multiple items sharing base PK with distinct sort keys.
3. Query base, GSI, and LSI with the proper `indexName` and verify projected attributes.
4. Read projected fields from GSI, test requesting unprojected fields, and classify errors.
5. Query LSI with `consistentRead(true)` and an unprojected field; check response/capacity where supported.
6. Test an item missing a GSI sort key (sparse), then add the key and inspect index state.
7. Update status/gsiStatusPk in one `UpdateItem`; compare base item and GSI post-propagation.
8. Paginate with `lastEvaluatedKey` to the end; also test FilterExpression returning 0 items.
9. Test two writers sharing a version via conditional update and verify only one wins.
10. Test key codecs on timestamps/Unicode/tenant scope and cursor API protection.

**Environment limits:** DynamoDB Local helps verify logic/APIs, yet does not fully simulate production partitioning, GSI replication lag, autoscaling, throttling, hot keys, cross-Region latency, or cost. Evaluate these on an appropriately permissioned, budgeted AWS test environment with cleanup automation.

### 17.4. Meaningful Fault Injection

Faults worth injecting in tests:

- Lower GSI capacity in a provisioned test environment to observe back-pressure.
- Have a writer omit `gsiStatusSk` or use a wrong key type, then repair it.
- Test against a `CREATING` index in staging to confirm readers do not switch early.
- Drop the response after a committed `UpdateItem` to test unknown outcome/retries.
- Create a 1 MB page or a FilterExpression dropping many items to test cursors.
- Drive abnormally high status writes for one tenant to observe hot keys.

Never run destructive load tests against production or run full-table `Scan` on huge tables just to experiment.

## 18. Deciding GSI vs LSI by Access Pattern

### 18.1. Decision Matrix

| Need | Suitable Mechanism to Evaluate | Reason |
|---|---|---|
| Read one order by known PK/SK, must see fresh writes | Table `GetItem` with strong consistency | No secondary index needed |
| List one customer's orders by date | Table `Query` by `PK` and `SK` range/prefix | Access pattern already matches base key |
| Sort one customer's orders by amount, strong read needed | **LSI** with same PK + amount sort | Only if table was created with LSI and 10 GB item collection fits |
| List all PENDING orders of a tenant | **GSI** by tenant/status + timestamp sort | Needs a different partition key from base table |
| List only "open" orders (tiny subset) | **Sparse GSI** | Shrinks index entries for targeted workload |
| Unique username/email lookup | Claim item + conditional write/transaction on table | GSIs do not enforce uniqueness |
| Full-text search on delivery notes | Proper search solution, not simple GSI keys | GSIs are not full-text inverted indexes |
| Free-form multi-criteria order search | Strategic query/index design or search analytics | Each access pattern carries trade-offs; avoid unbounded scans |
| GSI query yet must see writes immediately | Base-key strong read path, barrier, or alternate design | GSIs are eventual only |
| Existing table needs a second sort key | Usually evaluate GSI or table migration | Cannot add LSI directly to existing table |

### 18.2. Case: A Tenant with Millions of PAID Orders

The operations team plans to create:

~~~text
gsiStatusPk = status        (PAID)
gsiStatusSk = createdAt
~~~

Problems:

- `PAID` is an extremely low-cardinality partition key.
- Updating statuses to `PAID` across all tenants creates a GSI hotspot.
- Querying "PAID orders of tenant t1" must filter out other tenants after reading many items because tenant is missing from the GSI key.

A better direction:

~~~text
gsiStatusPk = TENANT#t1#STATUS#PAID
gsiStatusSk = fixed-width UTC timestamp#orderId
~~~

If a single tenant is still hot, evaluate time-based bucketing/sharding and multi-shard routing. Re-evaluate pagination, merge overhead, and list completeness requirements accordingly.

### 18.3. Case: LSI Prevents Unbounded Partition Key Growth

A table groups **a customer's entire lifetime event history** under `PK=CUSTOMER#c19` with an LSI on `eventScore`. If a customer generates tens of millions of events, the item collection can approach 10 GB.

Redesign:

~~~text
PK = TENANT#t1#CUSTOMER#c19#MONTH#2026-11
SK = EVENT#timestamp#eventId
~~~

With monthly buckets, long-history queries span multiple buckets; in exchange, each partition key stays bounded in size. Pick bucket granularity using real numbers rather than assuming monthly buckets stay under 10 GB for every tenant/customer.

### 18.4. Case: Write-Cheap Projection That Is Read-Expensive

`GSI_ByStatus` uses `KEYS_ONLY`, while a dashboard displays 50 orders needing customer name, total amount, and delivery window. The app Queries the GSI and then executes 50 `GetItem` calls against the table.

`INCLUDE` with a few small fields can eliminate those round-trips. However, if those fields update frequently, index writes increase. Benchmark:

~~~text
Cost A = Query KEYS_ONLY + N GetItem + network round-trips
Cost B = Query INCLUDE + storage + write amplification
~~~

For read-heavy, infrequently mutated data, `INCLUDE` often pays off. For write-heavy data backing a rarely used dashboard, `KEYS_ONLY` + fetch on demand can win. Both still operate under GSI eventual consistency.

## 19. Exercises and Guided Answers

### Exercise 1 — Different Partition Key: What to Choose?

Table `Orders` uses `PK=CustomerId`. You need to Query all `PENDING` orders of a tenant without knowing CustomerId upfront. Should you choose an LSI or a GSI?

**Answer:** GSI, because an alternate partition key by tenant/status is needed. LSIs must share the base PK and cannot directly serve cross-customer queries.

### Exercise 2 — Sorting by Amount for One Customer

You know CustomerId, want orders between 200,000 and 500,000, and require strong reads. Does an LSI fit?

**Answer:** Potentially, if the table was created with an amount LSI upfront and the item collection stays under 10 GB. Query the LSI with base PK, amount range, and `ConsistentRead=true`. If the existing table lacks an LSI, you need another design or migration.

### Exercise 3 — Why Is the GSI Missing a New Write?

`UpdateItem` on the table succeeds, and a `Query` on the GSI for the new status returns empty. Did the write definitely fail?

**Answer:** No. GSIs update asynchronously and only offer eventual reads. Read the base item by PK/SK with strong consistency to confirm. Also verify the writer populated GSI keys properly.

### Exercise 4 — GSI Projection Missing a Field

GSI is `INCLUDE(orderId, amountMinor)` and a query wants `deliveryNote`. Can you pass `ProjectionExpression=deliveryNote` so DynamoDB fetches the base item automatically?

**Answer:** No. GSIs do not fetch unprojected attributes. Use `GetItem` by PK/SK or build a new projection/GSI via plan.

### Exercise 5 — Are Unprojected LSI Fields Different?

LSI is `KEYS_ONLY` and a Query requests `deliveryNote`. Can DynamoDB return it?

**Answer:** Yes, LSIs can fetch from the base table, at the cost of extra read capacity and latency. If the field is frequently needed, consider projecting it at schema creation time.

### Exercise 6 — `Limit=50` Yet Only 3 Items Returned

A GSI Query with FilterExpression and Limit 50 returns 3 items and a `LastEvaluatedKey`. Can you treat this as the last page?

**Answer:** No. Limit applies pre-filter alongside the 1 MB limit. Follow the cursor until empty; a page can return 0 items and still carry a cursor.

### Exercise 7 — GSI Key with Only Three Statuses

A GSI partition key is `status` with values `PENDING,PAID,CANCELLED`. State two risks.

**Answer:** Low cardinality causes hot partitions/throttling; tenant queries must post-filter across many tenants after reading. Consider composite tenant/status keys and sharding when justified by load data.

### Exercise 8 — LSI Hits 10 GB

A customer partition on a table with an LSI reaches the 10 GB item collection limit. Will adding WCU solve it?

**Answer:** No. That is a storage size limit per base partition key on tables with LSIs. Reduce/archive data, bucket/redesign the schema, or migrate; adding WCU does not allow a larger item collection.

### Exercise 9 — Does a GSI Enforce Uniqueness?

An app Queries an email GSI, sees no match, and creates a user. Can two concurrent requests create duplicate emails?

**Answer:** Yes. GSIs are not unique constraints, and eventual queries create a race condition. Use a claim item with conditional put/transaction keyed by canonical email.

### Exercise 10 — Production GSI Backfill

You just created a GSI on a 50-million-item table. Can the API immediately shift 100% of reads to Query the GSI once `UpdateTable` succeeds?

**Answer:** No. Monitor CREATING/ACTIVE, inspect legacy data/violations, watch capacity, run canaries, and shift traffic gradually. Keep a fallback or degraded mode per contract.

### Exercise 11 — Sparse GSI and Business Guarantees

A PAID order remains briefly in GSI_OpenOrders. Should a worker ship the order twice just because the index still has an entry?

**Answer:** No. Sparse GSIs are also eventual. Workers must check/claim state via base-key conditional updates or an authoritative transaction/ledger.

### Exercise 12 — Choosing Projection by Total Cost

An item has a 20 KB note while a dashboard needs 100 bytes. Is `ALL` always better than `INCLUDE` because it avoids extra GETs?

**Answer:** No. Projecting the full item raises index storage/write costs and can expose unnecessary data. `INCLUDE` on small fields is usually worth evaluating against read/write frequencies, sizes, and latency.

## 20. Secondary Index Design Checklist in Java/DynamoDB

1. **Access pattern:** Which concrete query needs a secondary index rather than base `Query/GetItem`?
2. **Base key:** Are PK/SK stable, well-distributed, tenant-scoped, and using a consistent codec?
3. **GSI vs LSI:** Do you need a different partition key or only an alternate sort key within the same PK?
4. **LSI lifecycle:** Was the LSI declared at `CreateTable` with a plan to stay under the 10 GB item collection limit?
5. **GSI consistency:** Does the API tolerate eventual reads, or does it need a base strongly consistent read/read barrier?
6. **Index key types:** Are String/Number/Binary types and timestamp/canonicalization rules consistent with the schema?
7. **Hot keys:** Does the GSI partition key have adequate cardinality/throughput, or does it need sharding/bucketing?
8. **Sparse index:** Do only qualifying items carry index keys, and do writers remove keys when items leave the set?
9. **Projection type:** Is `KEYS_ONLY`/`INCLUDE`/`ALL` chosen based on actually read fields and total cost?
10. **GSI unprojected fields:** Does code avoid requesting unprojected fields or mistaking missing projection for "absent"?
11. **LSI table fetch:** Did you measure table read costs when fetching unprojected attributes?
12. **Query semantics:** Are indexName, key conditions, ranges, 1 MB pages, pre-filter Limit, and cursors handled accurately?
13. **Read capacity:** Did you measure consumed capacity on both table and index with realistic consistency and workloads?
14. **Write amplification:** How many GSIs/LSIs does each mutation touch, including old-to-new index key shifts?
15. **Back-pressure:** Are GSI throttling reasons, partition hotspots, and separate capacity monitored?
16. **Atomic updates:** Are status, business version, and GSI keys updated in the same item mutation when required?
17. **Uniqueness:** Avoid eventual GSI lookups as unique constraints; use conditional claims/transactions?
18. **Online changes:** Is there a process for GSI backfill, ACTIVE/violation verification, canary, dual-read, and rollback?
19. **SDK lifecycle:** Shared `DynamoDbClient`, least-privilege IAM, clear retries/backoff/deadlines?
20. **Testing:** Tested sparse keys, eventual lag, LSI strong reads, missing projections, pagination, hot keys, 10 GB collections, and unknown writes?
21. **Data authority:** Is DynamoDB authoritative or a projection from MongoDB/Redis/Cassandra/Neo4j? Are outbox/checkpoints/reconciliation in place?

## 21. Official References to Cross-Check During Implementation

AWS rules, quotas, and APIs can evolve. Before deploying, check official documentation and the settings of your target AWS account/Region:

- [Secondary indexes in DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/SecondaryIndexes.html): comparing GSI/LSI on keys, read consistency, and capacity.
- [Global Secondary Indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GSI.html): projection, update behavior, sparse indexes, and read constraints.
- [Local Secondary Indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/LSI.html): same partition key, strong reads, fetching unprojected attributes, 10 GB item collections.
- [General guidelines for secondary indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-indexes-general.html): keeping projections lean and choosing indexes by workload.
- [Secondary index projection API](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_Projection.html): `KEYS_ONLY`/`INCLUDE`/`ALL` and `NonKeyAttributes` limits.
- [Query pagination](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.Pagination.html): 1 MB, `LastEvaluatedKey`, `ExclusiveStartKey`, and filters.
- [DynamoDB read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html): GSI eventual, LSI/table strong, and related limits.
- [GSI write throttling/back-pressure](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/gsi-throttling.html): how index throttling affects base writes.
- [Managing global secondary indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GSI.OnlineOps.html): online GSI creation, backfill, progress, and capacity.

**Conclusion:** A **GSI** allows querying by a partition key that can differ from the base table, updates asynchronously, supports eventual reads, has independent read/write throughput in provisioned mode, and can be added after table creation. An **LSI** retains the base partition key while changing the sort key, supports strong consistency, must be defined at table creation, and imposes a 10 GB item collection limit per base PK. **Projections `KEYS_ONLY`, `INCLUDE`, and `ALL`** determine which bytes are physically copied into the index, rather than merely filtering fields in a response. Strong design starts from access patterns, separates projected from unprojected fields, accounts for write amplification and read cost, keeps key codecs and versions consistent, and thoroughly tests pagination, throttling, and eventual lag—instead of expecting indexes to make every query cheap, instantaneous, and complete.
