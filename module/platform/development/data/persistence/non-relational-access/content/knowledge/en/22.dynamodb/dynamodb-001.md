# Tables, Items, Partition Keys, and Sort Keys

## 1. Opening Problem: From Queries to Key Design

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications learn how to access NoSQL models: MongoDB (document), Redis (key-value), Cassandra (wide-column), Neo4j (graph), and systems with their own characteristics. The **DynamoDB** chapter begins with four concepts that determine read/write paths: **table, item, partition key, and sort key**.

Suppose an order-processing system needs to:

1. Retrieve a specific order by tenant and orderId.
2. Return the 30 newest orders of a customer within a tenant.
3. Read order history within a time range.
4. Filter PAID orders for a dashboard.
5. Handle many concurrent requests, retry on timeout, and never expose another tenant's data.

A table may serve the first use case very well without automatically serving the second. With DynamoDB, key conditions determine the set of items that can be queried efficiently; **data modeling must start from access patterns**, not from a list of Java entities.

### Objectives

After this lesson, learners will be able to:

- Distinguish DynamoDB tables, items, attributes, and primary keys.
- Write simple primary keys and composite primary keys.
- Explain uniqueness by partition key or by the pair partition + sort key.
- Predict sort order and use key prefixes/ranges.
- Distinguish GetItem, Query, and Scan, including FilterExpression.
- Choose a partition key that avoids concentrating load on a single logical key.
- Design a GSI/LSI or supplementary table when a query does not fit the base key.
- Integrate AWS SDK for Java 2.x with DynamoDbClient and Enhanced Client.
- Understand pagination, consistency, conditional writes, TTL, retries, and cost.
- Create isolated tests to verify key semantics and query performance.

## 2. DynamoDB Tables and Items

Amazon DynamoDB is a managed NoSQL database service by AWS supporting key-value and document models. Applications declare the **table**, primary key, and secondary indexes; DynamoDB manages partitioning infrastructure, capacity, and the underlying storage mechanisms.

~~~mermaid
flowchart LR
    A["Java service"] --> B["AWS SDK v2"]
    B --> C["DynamoDB API"]
    C --> D["Table"]
    D --> E["Key routing"]
    E --> F["Items in storage partitions"]
~~~

An **item** is a collection of attribute name-value pairs:

~~~json
{
  "PK": "TENANT#tenant-a#CUSTOMER#cust-01",
  "SK": "ORDER#2026-11-29T08:30:00.000Z#ord-102",
  "tenantId": "tenant-a",
  "customerId": "cust-01",
  "orderId": "ord-102",
  "status": "PAID",
  "totalCents": 259000,
  "createdAt": "2026-11-29T08:30:00.000Z",
  "lines": [
    {"sku": "P-101", "quantity": 2},
    {"sku": "P-102", "quantity": 1}
  ]
}
~~~

This is **logical descriptive JSON**. In DynamoDB's wire format, each attribute has a type such as S, N, M, L; the low-level SDK represents these types with AttributeValue. Do not confuse illustrative JSON with the direct input of all SDK commands.

### 2.1. A Table Does Not Define Every Column Like SQL

A table enforces that every item has the **primary-key attributes** with the exact names and types. Non-key attributes can differ across items:

~~~json
{"PK":"CUSTOMER#cust-01","SK":"PROFILE","name":"An"}
{"PK":"CUSTOMER#cust-01","SK":"ORDER#ord-101","totalCents":259000}
{"PK":"CUSTOMER#cust-01","SK":"SETTINGS","notificationsEnabled":true}
~~~

That does not mean the application should accept arbitrary payloads. Flexible schema at the storage layer still requires validation, schema versioning, access control, and migration at the Java layer.

### 2.2. Attribute Types

| DynamoDB Type | Meaning | Example |
|---|---|---|
| S | String | Name, code |
| N | Number | Price in cents |
| B | Binary | Appropriate byte data |
| BOOL | Boolean | Status flag |
| NULL | Null marker value | Optional field |
| M | Map | Address, metadata |
| L | List | List of line items |
| SS, NS, BS | String/number/binary set | Tags, identifier sets |

In the **low-level Java SDK**, a number is passed as <code>AttributeValue.builder().n("259000").build()</code>: the digit string is the wire representation of the number in the protocol, not the DynamoDB String type.

Table/index key attributes must be scalar types: **String, Number, or Binary**. Do not use a map/list as a primary key. Key values must also obey length and type constraints and must not be null/empty where DynamoDB disallows it. Items have a size limit, typically 400 KiB, so do not use a single item as an unbounded history store.

### 2.3. Having an Attribute Does Not Mean Having an Index

Adding <code>status = "PAID"</code> to an item does not create an index on status. To filter PAID orders within a tenant with predictable online queries, you must evaluate the access pattern and choose an appropriate key/index. You cannot conclude from a field's presence in JSON that you can query that field at low cost.

## 3. Simple Primary Key: Partition Key Only

A simple table:

~~~text
Table: ProductById
Partition key: productId (String)
Sort key: None
~~~

Items:

~~~json
{"productId":"P-101","name":"Keyboard"}
{"productId":"P-102","name":"Monitor"}
{"productId":"P-103","name":"Mouse"}
~~~

With a **simple primary key**, each partition key value identifies **at most one item** in the table. Two PutItem commands with the same <code>productId="P-101"</code> will not create two separate items; an unconditional PutItem can replace the previous item entirely.

When you need "get Product by ID", a simple key fits well. When you need "get a Product's change history by timestamp", a key with only productId cannot store multiple history rows for the same ID: you must change the model, use a sort key, or use another table.

### 3.1. Keys and Tenant Boundaries

If <code>productId</code> is only unique **within each tenant**, using the bare productId as the key can cause collisions across tenants. One option is encoding the composite business identity into the key string:

~~~text
PK = TENANT#tenant-a#PRODUCT#P-101
PK = TENANT#tenant-b#PRODUCT#P-101
~~~

This is still a **simple key in DynamoDB** if the table only has the PK attribute; a string containing multiple components does not automatically make it a composite DynamoDB primary key. Distinguish between "encoding multiple business fields into one key" and "a table with PK and SK".

### 3.2. Conditions to Prevent Unintended Overwrites

An unconditional PutItem is an item replacement operation by key. If an API requires insert-only semantics, use an appropriate condition expression so the command fails when the item already exists. Do not check with GetItem followed by an unconditional PutItem, because two writers could both observe it does not exist yet and overwrite each other.

## 4. Composite Primary Key: Partition Key and Sort Key

A table with a composite key:

~~~text
Table: CustomerOrders
Partition key (HASH): PK, String
Sort key (RANGE):     SK, String

Item identity: (PK, SK)
~~~

Example:

~~~text
PK = TENANT#tenant-a#CUSTOMER#cust-01
SK = ORDER#2026-11-29T08:00:00.000Z#ord-101

PK = TENANT#tenant-a#CUSTOMER#cust-01
SK = ORDER#2026-11-29T08:30:00.000Z#ord-102

PK = TENANT#tenant-a#CUSTOMER#cust-02
SK = ORDER#2026-11-29T08:15:00.000Z#ord-201
~~~

In a composite primary key:

- Multiple items with the **same PK** are allowed to exist if their **SKs differ**.
- The pair <code>(PK,SK)</code> identifies at most one item.
- SKs can be identical across **different PKs**.
- SK enables Query to retrieve items of a PK in order and by value range.

| PK | SK | Can coexist with A/001? |
|---|---|---|
| A | 001 | Is the item A/001 itself |
| A | 002 | Yes, different SK |
| B | 001 | Yes, different PK |
| A | 001 again | Does not create a second item |

**Be careful:** A DynamoDB composite primary key is one HASH attribute and one RANGE attribute. It is not the same as Cassandra's <code>PRIMARY KEY ((a,b),c)</code> even though an application can encode multiple business components into PK.

### 4.1. Sort Key Is an Additional Identifier, Not Just for ORDER BY

If the same customer creates two orders in the same millisecond, an SK containing only the timestamp will **collide** and risk overwriting. You should append a stable orderId:

~~~text
SK = ORDER#2026-11-29T08:30:00.000Z#ord-102
~~~

When retrying an event, keep the original occurredAt/orderId to recompute the exact same SK. Do not use the **consumer processing** timestamp as the SK if the same event can be replayed on another day.

### 4.2. Keys Cannot Be Modified Like Regular Properties

When you want to "change PK" or "change SK" of an item, you cannot directly update primary-key attributes with UpdateItem like regular fields. Typically you must write a new item under the new key and delete the old item in a controlled workflow, or design keys from immutable fields. If both steps need atomicity within DynamoDB, consider DynamoDB transactions within service limits and item ownership boundaries.

## 5. Partition Key: Logical Routing and Hot Key Risk

DynamoDB uses the partition key value as input to hashing and internal data organization. A Query with <code>PK = a specific value</code> accesses the **item collection** for that logical key. The sort key determines which items in the collection are retrieved and their return order.

~~~mermaid
flowchart TD
    A["Specific PK"] --> B["Hash and routing"]
    B --> C["DynamoDB physical partitions"]
    C --> D["Item collection with same PK"]
    D --> E["Filter/read by SK"]
~~~

The diagram only describes the logical access path. DynamoDB can split/reorganize physical partitions and apply adaptive capacity under appropriate conditions. Do not rigidly claim that a logical PK always corresponds to **exactly one physical partition** or can never be split.

### 5.1. Why PK = tenantId Alone Is Often Insufficient

If a table stores every Order of a tenant under:

~~~text
PK = TENANT#tenant-a
SK = ORDER#timestamp#id
~~~

then a large tenant can hold millions of items and send high traffic to the same logical key. Moreover, querying "orders of customer cust-01" lacks the customer key and must filter after reading many Orders or build another index.

A potentially more suitable design:

~~~text
PK = TENANT#tenant-a#CUSTOMER#cust-01
SK = ORDER#timestamp#id
~~~

Each customer has its own collection; querying a customer's history uses PK from context and then sorts/ranges on SK.

### 5.2. Hash Distribution Does Not Eliminate Hotspots

If an extremely hot customer sends tens of thousands of writes per second, those requests still concentrate on that customer's logical PK. DynamoDB has capacity/adaptive mechanisms, yet limits and throttling by key/index/partition still exist, especially under skewed access or when sort keys create a continuously hot range.

You must monitor hot keys, throttling, p95/p99, ConsumedCapacity, and actual workloads. Do not just switch billing to on-demand and assume all hot-key bottlenecks disappear.

### 5.3. Write Sharding Is a Trade-off

For example, adding a shard to PK:

~~~text
TENANT#tenant-a#CUSTOMER#cust-01#SHARD#00
TENANT#tenant-a#CUSTOMER#cust-01#SHARD#01
TENANT#tenant-a#CUSTOMER#cust-01#SHARD#02
TENANT#tenant-a#CUSTOMER#cust-01#SHARD#03
~~~

The shard can be computed from a stable hash of eventId modulo the shard count. On retry, the same event must keep the same shard. **In return:** reading the 30 newest events must Query multiple shards and merge-sort; the API cursor must hold the positions across shards. Do not shard before measuring, as it can turn a simple read into an expensive fan-out.

### 5.4. Partition Key Is Not Authorization by Itself

Putting the tenant in PK helps prevent logical collisions between tenants, but **does not automatically prevent an IAM principal or API code from reading another tenant's PK**. The Java server must obtain the tenant from the authenticated identity, enforce authorization checks, and apply appropriate IAM/resource policies. Do not trust a caller-supplied <code>tenantId</code> as valid authorization data.

## 6. Sort Key: Ordering, Prefixes, and Ranges

For a customer's item collection:

~~~text
PK = TENANT#tenant-a#CUSTOMER#cust-01

SK = ORDER#2026-11-01T09:00:00.000Z#ord-100
SK = ORDER#2026-11-15T12:30:00.000Z#ord-101
SK = ORDER#2026-11-29T08:30:00.000Z#ord-102
~~~

DynamoDB orders Query results by SK; <code>ScanIndexForward=true</code> goes ascending, <code>false</code> goes descending. If a string sort key has a normalized UTC timestamp, reversing order retrieves newest-first.

### 6.1. String and Number Do Not Sort the Same Way

| SK Type | Order | Things to Watch |
|---|---|---|
| String | Lexicographic by UTF-8/byte representation | String "10" can come before string "2" |
| Number | By numeric value | Do not stringify arbitrarily |
| Binary | By byte order | Does not use locale collation |
| Normalized UTC ISO timestamp string | Matches chronological order when formatted uniformly | Timezone, padding, and precision must be consistent |

For example, strings <code>2026-11-29T08:30:00Z</code> and <code>2026-11-29T08:30:00.000Z</code> can denote the same instant yet produce **different lexicographic keys**. Choose a fixed format with milliseconds and UTC, and test round-trip behavior. Do not mix formats across multiple Java services.

### 6.2. Conditions on the Sort Key

After providing PK equality, Query can add a supported SK condition:

- Equal to a specific value.
- Greater/less than or equal comparisons.
- <code>BETWEEN</code> two values.
- <code>begins_with</code> for applicable SK types.

With SK <code>ORDER#yyyy-MM-dd...#orderId</code>, the prefix <code>ORDER#2026-11</code> can select orders in November **if all writers follow the same encoding**.

A condition <code>begins_with(SK, 'ORDER#')</code> is not an arbitrary substring search at any position, and it does not create an index for regular fields.

### 6.3. Prefixing Multiple Entity Types in One Table

~~~text
PK = TENANT#tenant-a#CUSTOMER#cust-01
SK = PROFILE
SK = SETTINGS#NOTIFICATIONS
SK = ORDER#2026-11-01T09:00:00.000Z#ord-100
SK = ORDER#2026-11-29T08:30:00.000Z#ord-102
~~~

Under the same PK, profiles and related orders can be stored using multiple prefixes. This is a building block of **single-table design**; not every DynamoDB table has to follow this pattern. You must have conventions for namespaces, delimiters, escaped IDs, schema versions, and migrations to prevent collisions.

### 6.4. There Is No Global Sort by SK

Querying **one PK** gives SK ordering; you cannot directly run one Query across all customers to return "the top 20 newest orders across the entire tenant" just because every item has an SK containing a timestamp. You must build a separate read path (for example, a tenant+time GSI with sharding if needed, a summary table, or an analytics pipeline), while accounting for hotspots.

## 7. Designing Tables from Access Patterns

Before creating a table, build a matrix:

| Use case | Input | Result |
|---|---|---|
| UC1: Order by ID | tenantId, orderId | One Order |
| UC2: Customer's newest Orders | tenantId, customerId | Top 30 by createdAt |
| UC3: Orders by day/month | tenantId, customerId, time window | Range of items |
| UC4: Tenant's PAID orders | tenantId, status, date | List/dashboard |
| UC5: Order event history | tenantId, orderId | Chronological list |

### 7.1. Design A: CustomerOrders

~~~text
Table CustomerOrders
PK = TENANT#t#CUSTOMER#c
SK = ORDER#createdAt#orderId
~~~

UC2 and UC3 have a clear single-PK Query path ordered by SK. UC1 **lacks sufficient key information** if only orderId is known; it needs a lookup index/table or additional inputs such as customerId and createdAt. Do not use a full-table Scan to find orderId in large-scale production.

### 7.2. Design B: Orders with a GSI by Customer

~~~text
Base table Orders
PK = TENANT#t#ORDER#orderId
No SK

GSI CustomerCreatedAt
GSI_PK = TENANT#t#CUSTOMER#customerId
GSI_SK = CREATED#createdAt#ORDER#orderId
~~~

UC1 uses GetItem on the base key. UC2/UC3 Query on the GSI. **Trade-off:** GSIs incur write/storage costs, and GSI reads have eventual consistency; immediately after a base-table PutItem, the GSI may not yet reflect the item. If the UI requires immediate read-your-write for history, choose a different contract or design.

### 7.3. Design C: Writing Two Access-Path Items

~~~text
PK = TENANT#t#ORDER#id
SK = META

PK = TENANT#t#CUSTOMER#customerId
SK = ORDER#createdAt#id
~~~

One item holds details by order ID, and one item is a projection for listing by customer. Being in the same table **does not make one item automatically appear under two PKs**; Java must write both items properly and have a transaction or replay strategy when partial failures occur.

DynamoDB has transaction APIs within supported limits, though they do not make dual-writes to MongoDB/Redis/Cassandra/Neo4j atomic. If using a rebuildable read model, you need event IDs, reconciliation, and lag metrics.

### 7.4. Which Design to Choose?

- UC1 accounts for most traffic; UC2 tolerates eventual consistency → consider B.
- UC2/UC3 dominate; callers have customer/time → A can be simpler.
- Need both direct lookup and a strong timeline with clear ownership → C or dedicated tables, trading off write amplification.
- UC4 is a different query strategy → design an additional index/summarization rather than adding FilterExpression to UC2's query and assuming low cost.

Key decisions are based on **query shapes, load distribution, required consistency, cost, and failure handling**, not on which schema looks most like a Java class.

## 8. Creating a Table with Partition Key and Sort Key

Example using AWS CLI to create the table <code>CustomerOrders</code> with both PK and SK, on-demand capacity mode:

~~~bash
aws dynamodb create-table \
  --table-name CustomerOrders \
  --attribute-definitions \
    AttributeName=PK,AttributeType=S \
    AttributeName=SK,AttributeType=S \
  --key-schema \
    AttributeName=PK,KeyType=HASH \
    AttributeName=SK,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST
~~~

In the DynamoDB API/CLI:

- <code>HASH</code> denotes the **partition key**.
- <code>RANGE</code> denotes the **sort key**.
- <code>AttributeDefinitions</code> in create-table focuses on attributes used as table/index keys; it does not declare all non-key properties like SQL CREATE TABLE.
- <code>PAY_PER_REQUEST</code> is on-demand mode, distinct from provisioned capacity. It lets the service manage capacity, but does not guarantee unlimited throughput for any hot key.

This is an example to run in a selected AWS account/test environment. Do not run it automatically inside an HTTP handler; manage schemas through infrastructure-as-code/migrations with clear permissions, region/account, and cleanup policies.

### 8.1. Putting an Item by Key

~~~bash
aws dynamodb put-item \
  --table-name CustomerOrders \
  --item '{
    "PK":{"S":"TENANT#tenant-a#CUSTOMER#cust-01"},
    "SK":{"S":"ORDER#2026-11-29T08:30:00.000Z#ord-102"},
    "orderId":{"S":"ord-102"},
    "status":{"S":"PAID"},
    "totalCents":{"N":"259000"}
  }'
~~~

If the key does not exist, the item is created. If the same key already exists, an unconditional PutItem can replace the entire item. Do not confuse PutItem with <code>UpdateItem</code>, which modifies specified attributes on an item with distinct semantics.

### 8.2. Minimal Table Schema Does Not Replace Business Schema

Even though the table only needs AttributeDefinitions for PK/SK, Java code must still validate:

- tenantId, customerId, orderId are non-null/non-blank.
- Timestamps share the same timezone/precision/format.
- totalCents is an integer without overflow; status belongs to a valid set.
- Key lengths and payload sizes meet DynamoDB limits.
- Sensitive data is authorized, encrypted, and does not appear arbitrarily in keys/logs.

### 8.3. Primary Keys Cannot Be Changed In Place

A table created with a simple key cannot have an SK "added" via a relational-style ALTER TABLE that automatically converts all old items into composite keys. Changing primary-key design typically requires a new table, migration/backfill, dual-read/write or event replay, and a cutover plan. That is why deciding access patterns before creating a table is critical.

## 9. GetItem: Reading When the Full Primary Key Is Known

With a composite-key table, retrieving a single exact item requires providing **both PK and SK**.

~~~json
{
  "TableName": "CustomerOrders",
  "Key": {
    "PK": {"S": "TENANT#tenant-a#CUSTOMER#cust-01"},
    "SK": {"S": "ORDER#2026-11-29T08:30:00.000Z#ord-102"}
  }
}
~~~

This is an example GetItem request structure, not Java command syntax. If you only know <code>orderId="ord-102"</code> and cannot determine PK/SK, do not issue a GetItem missing keys and expect DynamoDB to search the whole table.

### 9.1. Read Result: Missing Item Differs from Network Error

- Item exists, request succeeds → returns attributes.
- No item matches key, request succeeds → item is absent.
- Access denied, request timeout, throttling, or service error → must handle the specific exception type.

Do not turn every exception into "order does not exist". In multi-tenant systems, also do not reveal that an order ID belongs to another tenant when permissions forbid it.

### 9.2. ProjectionExpression

If an endpoint only needs status and total:

~~~text
ProjectionExpression = orderId, #status, totalCents
ExpressionAttributeNames = {"#status": "status"}
~~~

Projection limits returned attributes, reducing payload size and deserialization cost. For GetItem, read capacity is charged according to DynamoDB's capacity rules for the item; **a small projection does not by default reduce read capacity charges** like a SQL covering index. Measure payload and capacity separately.

### 9.3. Strongly Consistent GetItem

GetItem on a base table can specify <code>ConsistentRead=true</code> when the use case needs a strong read under DynamoDB-supported conditions. Eventual reads have different cost/latency characteristics. Choose consistency based on the contract rather than enabling strong reads for every GET just because it sounds "safer".

## 10. Query: Partition Key Equality and Sort Key Conditions

DynamoDB <code>Query</code> does not express an arbitrary SQL WHERE clause. The primary read path requires an **equality condition on the partition key of the table or index being queried**. An optional sort key condition can be added if present.

Example retrieving the 30 newest orders of cust-01:

~~~json
{
  "TableName": "CustomerOrders",
  "KeyConditionExpression": "#pk = :pk AND begins_with(#sk, :prefix)",
  "ExpressionAttributeNames": {
    "#pk": "PK",
    "#sk": "SK"
  },
  "ExpressionAttributeValues": {
    ":pk": {"S": "TENANT#tenant-a#CUSTOMER#cust-01"},
    ":prefix": {"S": "ORDER#"}
  },
  "ScanIndexForward": false,
  "Limit": 30
}
~~~

This example illustrates the Query API shape. Conditions:

1. <code>PK = :pk</code> selects one item collection.
2. <code>begins_with(SK,"ORDER#")</code> selects only Order item types.
3. <code>ScanIndexForward=false</code> traverses SK in descending order.
4. <code>Limit=30</code> caps **the number of items evaluated by DynamoDB in the page**, not a guarantee of always returning 30 orders under all filters/pagination.

### 10.1. What Does KeyConditionExpression Support?

| Part | Condition | Purpose |
|---|---|---|
| Partition key | Equal to a specific value | Select one logical item collection |
| Sort key | Equality | A specific SK within the PK |
| Sort key | Greater/less comparison | Key range |
| Sort key | BETWEEN | Closed range in SK order |
| Sort key | begins_with | Applicable String/Binary prefix group |

Do not put an OR across multiple partition keys in a single Query expecting it to behave like a single table-wide query. If you have a list of exact keys, you can use BatchGetItem or controlled multiple Queries depending on data and API contract. Each approach has its own pagination, throughput, and unprocessed-keys behavior.

### 10.2. Querying a Month by Prefix

If SK always follows:

~~~text
ORDER#2026-11-29T08:30:00.000Z#ord-102
~~~

then:

~~~text
PK = TENANT#tenant-a#CUSTOMER#cust-01
begins_with(SK, "ORDER#2026-11")
~~~

can read Orders for November. This is a **prefix on a designed sort key**; it is not filtering on an arbitrary createdAt column. If two different timestamp timezone formats were accidentally used or the prefix changed during migration, the query will miss items.

### 10.3. BETWEEN on Timestamps

If you want from the start of 2026-11-20 to the end of 2026-11-29, you can choose two SK bounds based on the verified encoding. You must account for the orderId suffix, inclusive boundaries, and timezone; do not just concatenate <code>23:59:59</code> and miss events with milliseconds. One pattern is a half-open interval using the next day, translated into an appropriate comparison condition if closed BETWEEN does not reflect the exact boundary.

### 10.4. Query Does Not Join Data Across Different PKs

To retrieve all Orders of a tenant, partitioning by Customer may require querying many customers or designing another GSI. A single Query cannot "walk the entire table and return the 30 newest" without a PK equality condition.

## 11. KeyConditionExpression vs FilterExpression

Two frequently confused concepts:

- **KeyConditionExpression** identifies the item set under PK and optionally constrains SK during DynamoDB access.
- **FilterExpression** discards items after DynamoDB has already read/evaluated them along the query path; it **does not change the key set accessed** and usually does not reduce consumed capacity just by filtering out results.

Suppose you ask for "30 PAID Orders of a customer" on table CustomerOrders with timestamp-based SK. One approach:

~~~text
KeyConditionExpression:
  PK = customerKey AND begins_with(SK, "ORDER#")

FilterExpression:
  status = "PAID"
~~~

This may read many CREATED/CANCELLED Orders before discarding them. If PAID orders are rare, 30 evaluated items might return only 2 PAID Orders.

### 11.1. Filtering Does Not Guarantee 30 Results

With <code>Limit=30</code> and only 10% of Orders being PAID:

~~~text
Items evaluated in page:  30
Items left after filter:   3
LastEvaluatedKey:         may still be present
~~~

Do not return "no more data" just because the filtered item count is smaller than the limit. You must keep paging until enough results are collected or LastEvaluatedKey is empty, while enforcing limits on page count, capacity, and deadline. If filtered queries are too expensive, design a suitable GSI or precomputed view.

### 11.2. FilterExpression Is Not for Filtering Primary Keys

In Query, conditions on table/index keys belong in <code>KeyConditionExpression</code>; do not move partition/sort key conditions into FilterExpression to rescue a Query without a valid key. Specific restrictions must be checked against the API; the core rule is **key predicates select the access path, filters do not replace key predicates**.

### 11.3. Returning Fewer Attributes and Cost

ProjectionExpression typically reduces data returned over the network. FilterExpression can reduce returned items. However, read capacity is usually calculated from the data read along the key path **before filtering**, with size-rounding and consistency rules; therefore a small response does not mean a cheap operation.

## 12. Query vs Scan and BatchGetItem

| API | Input | Work/Limits |
|---|---|---|
| GetItem | Full primary key of one item | Single-item lookup |
| BatchGetItem | List of full keys | Batch lookup; must handle unprocessed keys |
| Query | PK equality, optional SK condition | Reads items in a key collection/index |
| Scan | Does not require PK | Traverses table/index, cost grows with data read |
| TransactGetItems | List of keys within supported transaction scope | Transactional read per service semantics/limits |

### 12.1. Why Scan Is Usually Dangerous for Online APIs

Example:

~~~text
Scan entire CustomerOrders
Filter: orderId = "ord-102"
~~~

If the table has millions of items, DynamoDB may still have to read many pages to reach that order; Filter does not turn it into a key lookup. One customer viewing one order should not trigger a full-table scan.

Scan has legitimate use cases: bounded exports/admin tasks, migrations, backfills, data audits, analytics pipelines, or small datasets whose cost is accounted for. Even then, it requires rate limiting, a parallel scan policy if appropriate, pagination, and resumability after failure. Do not use Scan just to avoid designing a GSI.

### 12.2. BatchGetItem Is Not a Multi-PK Query

BatchGetItem requires a list of **full keys**, without BETWEEN/prefix per key. It can return unprocessed keys under limits/load; Java must retry with bounded backoff and must not assume response order matches input key order.

### 12.3. Do Not Add an Index for Every Rare Query

Each GSI increases write amplification, storage, and operational overhead. If a monthly administrative query tolerates a bounded batch scan, it may not need a dedicated index. Choose based on frequency, SLA, cost, consistency, and recoverability.

## 13. Pagination: LastEvaluatedKey, Limit, and Page Boundaries

A Query can return results across **multiple pages**. DynamoDB caps the amount of data read in one page by service limits (typically up to around 1 MiB of data before filtering) or by Limit. If more data may remain, the response includes <code>LastEvaluatedKey</code> to pass into the next call as <code>ExclusiveStartKey</code>.

~~~mermaid
sequenceDiagram
    participant Java as Java client
    participant DB as DynamoDB
    Java->>DB: Query PK, limit, empty startKey
    DB-->>Java: Items page 1 + LastEvaluatedKey
    Java->>DB: Query same condition + ExclusiveStartKey
    DB-->>Java: Items page 2 + LastEvaluatedKey
    Java->>DB: Continue Query
    DB-->>Java: Last page of items, no LastEvaluatedKey
~~~

### 13.1. An Empty Page Might Not Be the End

When FilterExpression eliminates all items on a page, response <code>Items</code> can be empty **while LastEvaluatedKey is still present**. Do not use <code>items.isEmpty()</code> to conclude "no more data". Check the continuation key properly.

### 13.2. Limit Is Not UI pageSize

If the UI needs 30 PAID Orders and only a small fraction of items match the filter, Java may have to traverse multiple pages to gather 30. The API must enforce a **work budget**: max pages, evaluated items, deadline, capacity, and retry budget. Otherwise, a seemingly simple query can burn throughput when a tenant has huge order volumes.

### 13.3. Cursors Must Be Bound to the Query Shape

When exposing a cursor over HTTP, protect integrity (e.g., sign or encrypt the token per policy) and bind it to:

- table/index being queried;
- tenant and principal scope;
- PK, sort key condition/prefix;
- ScanIndexForward, filter, and projection if needed;
- token expiration and schema version.

Do not accept an arbitrary ExclusiveStartKey from a user and apply it to another tenant's query. Do not assume a cursor yields an immutable snapshot; items may be added, deleted, or modified between pages.

### 13.4. Do Not Use LastEvaluatedKey as a Business ID

It is a continuation token for a query, not a permanent business key or system-wide checkpoint usable across table/index migrations. If an application needs exact long-running data exports, it needs a dedicated workflow with checkpoints, watermarks, export semantics, and reconciliation.

## 14. Global Secondary Index (GSI): Alternative Access Path

Suppose base table <code>Orders</code> is keyed by:

~~~text
Base PK = TENANT#t#ORDER#orderId
~~~

To query a Customer's newest orders, create a GSI:

~~~text
GSI named CustomerCreatedAt

GSI_PK = TENANT#tenant-a#CUSTOMER#cust-01
GSI_SK = CREATED#2026-11-29T08:30:00.000Z#ORDER#ord-102
~~~

A GSI is an index structure maintained by DynamoDB with its **own partition key** and optional sort key. Querying a GSI must provide equality on **GSI_PK**, not the base table PK.

### 14.1. A GSI Does Not Store Every Attribute Unless Projected

A GSI has projection settings such as keys-only, include selected attributes, or all attributes. If an API returns name/status/total and the GSI does not project those fields, you must choose: change the index projection or use GSI results to fetch details from the base table; DynamoDB does not automatically fetch every non-projected attribute from the base table during a GSI Query like some SQL index plans.

Adding ALL projection increases index storage/write cost. Keys-only can shrink index size but increases base table lookups. Decide based on how many fields the query needs and workload cost.

### 14.2. GSIs Have Eventual Consistency

**GSI Query does not support strongly consistent reads.** After a base table write succeeds, the GSI may not reflect the item immediately. Do not set ConsistentRead=true on a GSI expecting strong reads; it is not a valid option.

For an API needing the Order immediately after creation, GetItem on the base table with appropriate consistency can be the primary path. For a customer's Order list that tolerates minor lag, a GSI is very useful. If business rules require immediate appearance in the list, design a different data flow/consistency contract or consider transactionally projected items on the base table.

### 14.3. Sparse Index

An item is only included in a GSI if all required index key attributes are present with valid types. You can leverage this to create a **sparse GSI**: for example, only writing <code>PAID_GSI_PK</code> and <code>PAID_GSI_SK</code> for PAID Orders. When status leaves PAID, remove the corresponding index-key attributes so the item disappears from the index after propagation.

A sparse GSI lets you Query a meaningful subset, though it adds complexity to the write/update path and remains eventual. Do not put status inside a String key and forget to clean up old keys on status changes.

### 14.4. Hot Keys Also Exist in GSIs

GSIs have their own partitioning/capacity. A GSI with <code>GSI_PK=TENANT#t#STATUS#PAID</code> for a huge tenant can become a hot key. Adding an index does not eliminate hotspots; you may need time buckets/shards or summary read models.

## 15. Local Secondary Index (LSI): Same PK, Different Sort Key

An LSI shares the base table's partition key, but allows sorting/querying by a **different sort key**. It is useful when you want multiple sort orders within the same item collection.

For example, the base table has:

~~~text
PK = TENANT#t#CUSTOMER#c
SK = ORDER#createdAt#id
~~~

An LSI could have:

~~~text
PK = TENANT#t#CUSTOMER#c   (same as base)
LSI sort key = totalCents  (Number)
~~~

When you need to query a customer's Orders by totalCents, an LSI can help instead of scanning many Orders and sorting in Java. However, LSIs have design constraints: they typically **must be created at table creation time**, cannot be added freely after the table exists, and impose item collection storage limits on tables with LSIs. Check quotas and use cases before choosing one.

### 15.1. How Does an LSI Differ from a GSI?

| Characteristic | GSI | LSI |
|---|---|---|
| Partition key | Can differ from base table | Same as base table |
| Sort key | Optional, independent | Different from base table's sort key |
| Created after table exists | Possible via supported API/process | Usually must be defined at table creation |
| Strongly consistent read | Not supported | Can be supported within DynamoDB scope |
| Cost considerations | Index storage/write, capacity | Storage/read/write and item collection constraints |
| Use case | Add access pattern on different partition key | Alternate sort/query within the same PK |

An LSI does not solve "find Order by orderId without knowing customerId" if the base PK is Customer. Because an LSI shares the **same PK**, querying an LSI still requires the customer PK. For lookup by orderId, you may need a GSI, an additional table, or a redesigned base primary key.

### 15.2. LSIs and Large Item Collections

When a table has an LSI, DynamoDB enforces an item collection size limit per partition-key value. A tenant-only PK or a customer with massive history can grow past the limit. Do not pick an LSI to avoid addressing partition key cardinality and retention.

### 15.3. An Index Is Not an Independent Business Table

GSIs/LSIs are maintained by DynamoDB from base items, not written directly by Java via PutItem. If a workflow needs uniqueness on an alternate business key, a GSI does not enforce a unique constraint on GSI_PK; you must design conditional writes/lock items or transactions on the base table.

## 16. AWS SDK for Java 2.x: Creating DynamoDbClient with Proper Lifecycle

In Java, a common access path is **AWS SDK for Java v2**, specifically module <code>software.amazon.awssdk:dynamodb</code>. The Maven dependency can be declared once the project has selected an appropriate SDK BOM/version:

~~~xml
<dependency>
  <groupId>software.amazon.awssdk</groupId>
  <artifactId>dynamodb</artifactId>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation("software.amazon.awssdk:dynamodb")
}
~~~

The exact AWS SDK version should be managed by a BOM or dependency management in your project; do not copy a fixed version from a lesson assuming it is the latest. Verify JDK, HTTP client, retry behavior, AWS region, IAM, and endpoints in real deployments.

### 16.1. Share the Client, Do Not Create One per HTTP Request

~~~java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

public class DynamoDbHello {
    public static void main(String[] args) {
        try (DynamoDbClient client = DynamoDbClient.builder()
                .region(Region.AP_SOUTHEAST_1)
                .build()) {

            client.listTables().tableNames().forEach(
                    System.out::println);
        }
    }
}
~~~

This is just an example client connecting to a chosen AWS Region. The SDK uses the credentials provider chain appropriate for the environment (profile, IAM role, or configured credential sources); never hard-code access keys/secret keys in code. Synchronous <code>DynamoDbClient</code> can be shared across the application lifecycle; each call builds an independent request object.

**Do not** open and close a DynamoDbClient per HTTP request. Doing so increases HTTP connection overhead, credential discovery, resource churn, and tail latency. In Spring, typically inject a singleton bean and let the container close the client on shutdown.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

@Configuration
public class DynamoDbConfiguration {

    @Bean(destroyMethod = "close")
    DynamoDbClient dynamoDbClient() {
        return DynamoDbClient.builder()
                .region(Region.AP_SOUTHEAST_1)
                .build();
    }
}
~~~

If the project's Spring/AWS integration already creates a client bean, avoid unintentionally creating a duplicate bean. Production should externalize Region, credential policy, timeouts, endpoint, retry settings, and logging.

### 16.2. DynamoDbClient vs DynamoDbAsyncClient

<code>DynamoDbClient</code> provides synchronous APIs suited to Spring MVC/blocking workers. <code>DynamoDbAsyncClient</code> returns futures/asynchronous results and has its own lifetime/resources; a handler does not become non-blocking if it calls <code>join()</code> on an event loop. Choose the API based on request model and in-flight operation limits, not performance buzzwords.

## 17. Java PutItem: Creating an Item with PK and SK

Helper examples for creating String/Number AttributeValues:

~~~java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

static AttributeValue s(String value) {
    return AttributeValue.builder().s(value).build();
}

static AttributeValue n(long value) {
    return AttributeValue.builder()
            .n(Long.toString(value))
            .build();
}
~~~

Using an injected client and stable item keys:

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;
import java.util.Map;

String pk = "TENANT#tenant-a#CUSTOMER#cust-01";
String sk = "ORDER#2026-11-29T08:30:00.000Z#ord-102";

PutItemRequest request = PutItemRequest.builder()
        .tableName("CustomerOrders")
        .item(Map.of(
                "PK", s(pk),
                "SK", s(sk),
                "orderId", s("ord-102"),
                "status", s("PAID"),
                "totalCents", n(259000L)))
        .returnConsumedCapacity(
                ReturnConsumedCapacity.TOTAL)
        .build();

client.putItem(request);
~~~

Computing PK/SK must use a function with a stable contract: taking tenant/customer from trusted context and createdAt/event ID from the source; do not re-randomize the sort key during retries. Do not pass null values to <code>Map.of</code> or pass raw <code>Optional</code> objects without converting them to appropriate AttributeValues.

### 17.1. Unconditional PutItem Can Replace the Existing Item

The first PutItem creates the item. A second PutItem with the same PK/SK can **replace the item** with the attributes supplied by the new request, dropping older properties not included in the request.

If you want to **insert only when absent**, use a condition expression:

~~~java
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;

PutItemRequest insertOnly = PutItemRequest.builder()
        .tableName("CustomerOrders")
        .item(itemAttributes)
        .conditionExpression("attribute_not_exists(PK)")
        .build();
~~~

With a composite-key table, the condition is evaluated on the item **with the same full key (PK,SK)**, not across all items with the same PK. Thus <code>attribute_not_exists(PK)</code> on a conditional PutItem prevents overwriting an exact-key item, **not** inserting a second Order with the same orderId under a different SK or PK.

### 17.2. ConditionalCheckFailedException Is Not a Network Timeout

If the key already exists, conditional insert can throw <code>ConditionalCheckFailedException</code>. This is a failed condition outcome, not a transient failure, so retrying the same command indefinitely only adds load. When handling event replay, read/reconcile the existing item by stable key to decide whether it is a valid duplicate or a payload conflict.

If a network timeout occurs after a write, the client cannot infer the item was not created; you need readback or an operation ID/idempotency scheme.

## 18. Java GetItem: Looking Up an Exact Item

~~~java
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;
import java.util.Map;

GetItemRequest req = GetItemRequest.builder()
        .tableName("CustomerOrders")
        .key(Map.of(
                "PK", s(pk),
                "SK", s(sk)))
        .consistentRead(true)
        .build();

GetItemResponse result = client.getItem(req);

if (result.item() == null || result.item().isEmpty()) {
    // No item matches the full key.
} else {
    String status = result.item().get("status").s();
    long totalCents = Long.parseLong(
            result.item().get("totalCents").n());
}
~~~

This snippet assumes the item contains fields matching the application schema. In real code, check <code>containsKey</code>, AttributeValue types, and validation to prevent NullPointerException on optional/legacy fields.

### 18.1. DTO Mapping and Versioning

Do not leak <code>Map&lt;String,AttributeValue&gt;</code> into every business layer when the service has a clear contract; convert to DTOs. Check item <code>schemaVersion</code> (if present) and missing/null fields, and do not arbitrarily turn a missing totalCents into 0. DynamoDB non-key attributes are not required on every item.

### 18.2. Failed GetItem Does Not Mean Missing

On permission denied, throttling, service unavailable, or timeout, the SDK throws an exception; do not convert every exception into Optional.empty. Distinguish:
- not found after a successful response;
- retryable infrastructure errors;
- permanent validation/auth errors;
- unknown outcome for **writes**.

## 19. Java Query: Key Conditions, Sort Order, and Paging

Querying Orders of a Customer:

~~~java
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;

import java.util.Map;

String customerKey = "TENANT#tenant-a#CUSTOMER#cust-01";

QueryRequest query = QueryRequest.builder()
        .tableName("CustomerOrders")
        .keyConditionExpression(
                "#pk = :pk AND begins_with(#sk, :prefix)")
        .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#sk", "SK"))
        .expressionAttributeValues(Map.of(
                ":pk", s(customerKey),
                ":prefix", s("ORDER#")))
        .scanIndexForward(false)
        .limit(30)
        .build();

QueryResponse page = client.query(query);
for (Map<String, AttributeValue> item : page.items()) {
    System.out.println(
            item.get("orderId").s());
}
~~~

Aliases <code>#pk</code>/<code>#sk</code> are attribute names, and <code>:pk</code>/<code>:prefix</code> are values. Never concatenate user-supplied customerId or prefix directly into expression text. For dynamic query patterns, whitelist operators and attribute names.

### 19.1. A Loop Over All Pages

~~~java
Map<String, AttributeValue> lastKey = Map.of();
int pages = 0;
int maxPages = 10;

do {
    QueryRequest next = lastKey.isEmpty()
            ? query
            : query.toBuilder()
                    .exclusiveStartKey(lastKey)
                    .build();

    QueryResponse response = client.query(next);

    for (Map<String, AttributeValue> item : response.items()) {
        // Map item to DTO or stream to consumer.
    }

    lastKey = response.lastEvaluatedKey();
    pages++;

} while (lastKey != null
        && !lastKey.isEmpty()
        && pages < maxPages);
~~~

This illustrates bounded pagination: if LastEvaluatedKey remains when maxPages is reached, the result is **incomplete**, and the application must return a cursor or incomplete status per contract. Never silently treat 10 pages as all data.

### 19.2. Empty Results Do Not Automatically End a Query

When FilterExpression is present, a page can have no items yet still have LastEvaluatedKey. Termination must rely on the continuation key and deadline/capacity budget, not just <code>response.items().isEmpty()</code>.

### 19.3. Querying on a GSI

To query an index:

~~~java
QueryRequest onIndex = QueryRequest.builder()
        .tableName("Orders")
        .indexName("CustomerCreatedAt")
        .keyConditionExpression(
                "#gpk = :gpk AND begins_with(#gsk, :prefix)")
        .expressionAttributeNames(Map.of(
                "#gpk", "GSI_PK",
                "#gsk", "GSI_SK"))
        .expressionAttributeValues(Map.of(
                ":gpk", s(customerKey),
                ":prefix", s("CREATED#")))
        .scanIndexForward(false)
        .limit(30)
        .build();
~~~

Do not set <code>consistentRead(true)</code> on a GSI because GSIs do not support strongly consistent reads. The GSI projection must contain the attributes the API actually needs, or additional base table lookups are required.

## 20. Enhanced Client: Mapping POJOs to Keys

AWS SDK for Java v2 includes **DynamoDB Enhanced Client**, which maps Java beans to items without manually writing every AttributeValue. It requires a separate module:

~~~xml
<dependency>
  <groupId>software.amazon.awssdk</groupId>
  <artifactId>dynamodb-enhanced</artifactId>
</dependency>
~~~

Simple bean example (each public class belongs in its own Java file):

~~~java
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbBean;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSortKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbAttribute;

@DynamoDbBean
public class CustomerOrderItem {
    private String pk;
    private String sk;
    private String orderId;
    private String status;
    private Long totalCents;

    @DynamoDbPartitionKey
    @DynamoDbAttribute("PK")
    public String getPk() { return pk; }
    public void setPk(String value) { pk = value; }

    @DynamoDbSortKey
    @DynamoDbAttribute("SK")
    public String getSk() { return sk; }
    public void setSk(String value) { sk = value; }

    public String getOrderId() { return orderId; }
    public void setOrderId(String value) { orderId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public Long getTotalCents() { return totalCents; }
    public void setTotalCents(Long value) { totalCents = value; }
}
~~~

Creating the Enhanced Client and table reference:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbEnhancedClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.TableSchema;

DynamoDbEnhancedClient enhanced =
        DynamoDbEnhancedClient.builder()
                .dynamoDbClient(client)
                .build();

DynamoDbTable<CustomerOrderItem> table =
        enhanced.table(
                "CustomerOrders",
                TableSchema.fromBean(CustomerOrderItem.class));
~~~

Reading an item with full key:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.Key;

CustomerOrderItem order = table.getItem(
        Key.builder()
                .partitionValue(pk)
                .sortValue(sk)
                .build());
~~~

To query:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.model.QueryConditional;
import software.amazon.awssdk.enhanced.dynamodb.model.QueryEnhancedRequest;

QueryEnhancedRequest request =
        QueryEnhancedRequest.builder()
                .queryConditional(QueryConditional.sortBeginsWith(
                        Key.builder()
                                .partitionValue(customerKey)
                                .sortValue("ORDER#")
                                .build()))
                .scanIndexForward(false)
                .limit(30)
                .build();

for (CustomerOrderItem row : table.query(request).items()) {
    System.out.println(row.getOrderId());
}
~~~

Enhanced Client simplifies mapping but **does not change DynamoDB semantics**: GetItem still needs the full key, Query needs PK equality, GSIs remain eventual, and paging/RCU/hot keys still require proper design. Do not move all business invariants into annotations and skip validation/authorization.

### 20.1. Mismatched POJO and Attribute Names

In the Java example, field <code>pk</code> maps to DynamoDB attribute <code>PK</code>. Missing <code>@DynamoDbAttribute("PK")</code> can cause the table schema to use a different attribute name than the real table. You must test that mapped items have the exact key names and types, not just assert that a Java object exists.

### 20.2. Enhanced Client Also Has Conditional Writes

Enhanced APIs provide ways to supply condition expressions and version extensions depending on the version. Still, a simple putItem call can replace an existing item. Do not assume "Enhanced" automatically means insert-only or optimistic locking; you must configure and test the contract explicitly.

## 21. Immutable Keys, Conditional Updates, and Optimistic Locking

### 21.1. UpdateItem Modifies Non-Primary-Key Fields

If an Order already exists and only status changes, use <code>UpdateItem</code> to modify only the needed fields instead of full-replacement PutItem.

~~~java
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;

UpdateItemRequest update = UpdateItemRequest.builder()
        .tableName("CustomerOrders")
        .key(Map.of(
                "PK", s(pk),
                "SK", s(sk)))
        .updateExpression(
                "SET #st = :newStatus, #ver = :nextVersion")
        .conditionExpression(
                "attribute_exists(PK) AND #ver = :expectedVersion")
        .expressionAttributeNames(Map.of(
                "#st", "status",
                "#ver", "version"))
        .expressionAttributeValues(Map.of(
                ":newStatus", s("PAID"),
                ":expectedVersion", n(7L),
                ":nextVersion", n(8L)))
        .returnValues(ReturnValue.ALL_NEW)
        .build();

client.updateItem(update);
~~~

If the current version is not 7, the condition fails and the operation is not applied. If the current item lacks a version, a migration/contract for the initial value is needed. Conditional version updates on **one item** prevent a class of lost updates without GetItem followed by an unconditional PutItem.

### 21.2. ConditionalCheckFailed Does Not Distinguish Every Cause

If a condition checks <code>attribute_exists(PK)</code>, version, and status, a failed condition could be due to a missing item, a stale version, or a different status. Do not infer from the same exception that "the order does not exist" and leak cross-tenant information; the API must map errors appropriately and reconcile when needed.

### 21.3. Idempotency Differs from Optimistic Version

Version checks prevent multiple writers from applying state transitions based on the same snapshot. An idempotency key prevents the same logical command from being re-applied after a timeout. An <code>ADD viewCount :one</code> or increment on an item can be atomic yet **not idempotent** if retried twice.

If an event consumer re-processes <code>OrderPaid(eventId=e1)</code>, it needs a stable eventId, event version/condition, or a separate dedupe record so once-only effects are not repeated, rather than relying solely on SDK retries.

## 22. DynamoDB Transactions Are Not Cross-Store Transactions

DynamoDB provides APIs such as <code>TransactWriteItems</code> and <code>TransactGetItems</code> for supported operations within service scope and transaction limits. They are useful when atomically updating multiple DynamoDB items, for example:

~~~text
Put Order metadata item
Put Customer Order timeline item
ConditionCheck business key does not exist yet
~~~

However:

- MongoDB, Redis, Cassandra, and Neo4j cannot automatically join a DynamoDB transaction just because Java calls them in the same method.
- DynamoDB transactions have item count/size/scope restrictions; check service documentation at deployment time.
- A transaction failure can result from condition conflict, throttling, validation, or an unknown state after a network failure.
- With the transactional write API, consider an idempotency token when supported and when retry payloads are unchanged; the token has a limited lifetime/scope per API semantics, not an eternal exactly-once guarantee.
- If DynamoDB only holds a read model fed from a MongoDB outbox, eventual projection with replay/idempotency and reconciliation may fit better than a non-existent cross-store transaction.

### 22.1. PutItem Followed by UpdateItem Is Not Automatically a Transaction

If one request Puts item A and the next request Updates item B, a crash or timeout can occur between commands. Do not treat them as atomic just because they use the same DynamoDbClient. If they must commit together in DynamoDB, look at TransactWriteItems; if eventual consistency is acceptable, design retry/repair and monitoring.

### 22.2. Cross-Store Source of Truth

If Order is authoritative in MongoDB and DynamoDB holds the CustomerOrders read view, order confirmation success **should not depend** on an unrecoverable "MongoDB then DynamoDB" dual-write. A transactional outbox from MongoDB and a DynamoDB consumer using stable keys/conditions can recover the projection, provided lag, dead letters, and event retention are monitored.

## 23. Consistency, Capacity, and Cost Limits

### 23.1. Eventual and Strong Reads

| Read Path | Eventual | Strong |
|---|---|---|
| Base table GetItem | Yes | Yes under service conditions |
| Base table Query | Yes | Yes under service conditions |
| LSI Query | Yes | Can be available |
| GSI Query | Yes | **Not supported** |
| Global Tables cross-region | Other region replicas may lag | A local read option does not mean cross-region strong |

Do not broadly claim "all DynamoDB reads are strong" or "DynamoDB is only eventual". Consistency is a property of the **read path, index, and topology**. If the base table returns a new item but the GSI does not yet, that may simply be normal GSI propagation lag per contract.

### 23.2. On-Demand vs Provisioned

DynamoDB offers on-demand and provisioned capacity modes (optionally with auto scaling). Cost and throttling depend on item size, request rate, consistency, indexes, transactions, and workload. On-demand reduces pre-provisioned capacity management but does not remove all service/quota/hot-key limits.

### 23.3. Write Amplification from Indexes

A PutItem can trigger updates on corresponding GSIs, consuming index storage and write capacity. If a GSI has a very hot partition key, writes to the base table can also run into index capacity/throttling issues. Do not add indexes without accounting for write cost and SLAs.

### 23.4. Measuring ConsumedCapacity

The low-level SDK provides <code>ReturnConsumedCapacity.TOTAL</code> or another appropriate level on requests. Monitor:

- Consumed read/write capacity by operation/index.
- Throttled requests and throttle reasons.
- Latency p50/p95/p99.
- Item size/payload bytes.
- Query Count vs ScannedCount.
- LastEvaluatedKey/pagination depth.
- GSI write lag and business-level projection timeliness.

Metric <code>ScannedCount</code> in Query reports items evaluated before filtering in the response, not that a table Scan ran. Distinguish key-query cost from post-filter cost.

### 23.5. Quotas and Limits

Besides item size, DynamoDB has limits on key lengths, index counts, requests, batch/transaction sizes, and operational quotas. Do not hard-code a quota table as "permanently fixed"; in production designs, verify current AWS quotas and limits for your account/Region/table. In lab exercises, measure/configure targets based on a representative workload.

## 24. TTL, DynamoDB Streams, and Item Lifecycle

### 24.1. TTL Is an Expiration Attribute with Asynchronous Deletion

DynamoDB supports TTL on a designated **attribute**, typically a Unix epoch seconds number:

~~~json
{
  "PK": "TENANT#tenant-a#SESSION#sess-123",
  "SK": "META",
  "expiresAt": 1795968000
}
~~~

This is logical descriptive JSON. When TTL is enabled on <code>expiresAt</code>, DynamoDB can automatically delete expired items via an asynchronous process; **it does not guarantee items disappear on the exact expiration second**. An expired item can still be read during the window before TTL deletion completes.

If <code>expiresAt</code> determines whether a session is still valid, Java must still compare against current time and reject expired sessions per security policy. Do not just call GetItem and trust "item still exists = not expired".

### 24.2. TTL and Primary Keys Do Not Share Roles

TTL does not alter PK/SK, and TTL expiration is not a sort-key range query. If you need to query "all tenant items expiring soon", design an appropriate index/read model; do not run frequent table-wide Scans filtering expiresAt.

### 24.3. TTL Deletion Differs from Business Delete

When deleting an Order due to business cancellation or privacy requirements, the application needs dedicated workflows for retention, audit, backups, and propagation to MongoDB/Redis/Cassandra/Neo4j. DynamoDB TTL does not delete data in those stores, does not create cross-store transactions, and does not replace SLA-bound or legally mandated deletion confirmations.

### 24.4. DynamoDB Streams

DynamoDB Streams can emit item change records according to configuration (keys only/new image/old image...). Streams are useful for updating read models or handling events after a DynamoDB item changes; however, consumers may have to handle retries, duplicates, ordering boundaries, and checkpoints.

If DynamoDB is the source of truth, Streams can be part of an event pipeline. If MongoDB is the source and DynamoDB is a projection, having Streams does not make both atomic. You must define the **source of truth** to avoid infinite event loops between multiple stores.

## 25. Error Handling and Retries in the Java DynamoDB Client

### 25.1. Error Categories to Distinguish

| Category | Example | Decision to Consider |
|---|---|---|
| Input/schema | Null/wrong-type key, invalid expression, item exceeds limit | Fix request, do not retry blindly |
| Permission | IAM denies PutItem/Query | Report configuration/permission error |
| Condition conflict | ConditionalCheckFailedException | Readback/409 or idempotent duplicate handling |
| Throttling/capacity | Request exceeds capacity or hot key/index | Backoff/jitter, cap concurrency, analyze keys |
| Transient service/network | Connection drop, temporary server error | Bounded retry when safe |
| Unknown write outcome | Server may have written but ACK was lost | Dedupe, stable key, readback/reconciliation |
| Index lag | Base table shows item, GSI does not yet | Eventual consistency contract/monitoring |
| Invalid cursor | ExclusiveStartKey outside query scope | Validate/protect token |

The SDK has retry mechanisms depending on policy/version, which does not mean every operation can be re-executed infinitely. The application must also determine **business-level idempotency** and total request deadlines.

### 25.2. Illustrating Unknown Outcome

~~~mermaid
sequenceDiagram
    participant Java as Event consumer
    participant DB as DynamoDB
    Java->>DB: PutItem with PK/SK of event e1
    DB->>DB: Commit item
    DB--xJava: Response lost
    Note over Java: Timeout - outcome unknown
    Java->>DB: GetItem with same PK/SK
    DB-->>Java: Item may already exist
    Java->>Java: Check event ID, payload, version
~~~

With an unconditional PutItem, retrying can replace the current item. With a conditional insert-only PutItem, retrying after commit can return ConditionalCheckFailedException. That is **not necessarily a business failure** if the existing item is the result of the prior command; compare stable key/payload/version before returning idempotent success.

### 25.3. Incrementing a Counter Is Not Automatically Idempotent

~~~text
T0 Client sends ADD viewCount 1
T1 DynamoDB applies it
T2 Response lost, client sees timeout
T3 Client sends ADD viewCount 1 again
T4 Counter increments twice
~~~

An atomic update on a single item prevents lost increments between concurrent writers, yet **does not** guarantee exactly-once under retry after timeout. If the counter drives accurate reporting, consider event IDs, a dedupe table, log-based aggregation, and reconciliation.

### 25.4. Retry Strategy

- Use timeout/attempt policies aligned with the HTTP request deadline.
- Bounded exponential backoff with jitter; do not multiply unbounded retry layers.
- Track retry attempts and throttle reasons.
- Distinguish transient exceptions from condition failures and permanent authorization errors.
- Use stable PK/SK, eventId, and version on reprocessing.
- Limit Query fan-out when using write sharding; increasing concurrency does not cure a hot key.
- For multi-item transactions, consider the API idempotency token and its validity window per service documentation.

## 26. Java, IAM, and Multi-Tenant Security

### 26.1. Never Store Credentials in Source

On AWS, prefer the environment-appropriate credentials provider chain (e.g., workload IAM role). Do not embed access keys/secrets in the repository or public configs. For local emulators, mock credentials belong strictly in test configuration.

### 26.2. Region/Account/Table Is Part of Operational Identity

A table named <code>CustomerOrders</code> can exist in multiple AWS accounts/Regions. Java must know which endpoint it targets rather than relying on an uncontrolled default Region and writing to the wrong environment. Separate dev/staging/prod via account/resource policies and verify deployments.

### 26.3. A Tenant Key Does Not Enforce Authorization by Itself

~~~text
PK = TENANT#tenant-b#CUSTOMER#cust-01
~~~

is still a String value that an API could pass. If an application user of tenant-a is allowed to supply tenant-b directly, DynamoDB will not know the application's business authorization rules. Java must extract the tenant from the authenticated principal, validate IDs, and apply least-privilege IAM/resource policies; condition mechanisms on leading keys can help when designed properly.

### 26.4. Do Not Log Keys Containing Sensitive Data

DynamoDB key names/values may appear in metrics, traces, or error logs. Do not put emails, tokens, card numbers, or session secrets in PK/SK. Use opaque IDs and key namespaces; do not use individual customerIds as high-cardinality metric labels. Payloads containing PII require corresponding encryption, access control, and log redaction.

### 26.5. Constrain APIs to Reduce Abuse Risk

A public endpoint must not let clients arbitrarily choose table name, index, key expression, or a full-table Scan. Define concrete query templates, cap page size/time windows/shard counts, and restrict readable fields by role. A valid AWS SDK request does not equate to a safe query for business SLAs.

## 27. Integration Testing with DynamoDB Local and Testcontainers

**Goal:** do not rely solely on mocking DynamoDbClient. Mocks do not prove PK/SK uniqueness, sort order, KeyConditionExpression, pagination, invalid key types, or conditional writes are handled properly by DynamoDB.

You can use DynamoDB Local in an isolated container to verify logic. Local tests **do not fully simulate production AWS capacity throttling, GSI propagation lag, or replication consistency**; those aspects require testing in an appropriate AWS sandbox/staging environment.

### 27.1. DynamoDB Local Container + AWS SDK

Example JUnit 5/Testcontainers setup (image artifact versions should be pinned and verified in CI):

~~~java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;

import java.net.URI;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class DynamoKeyIntegrationTest {

    @Container
    static final GenericContainer<?> DYNAMO_LOCAL =
            new GenericContainer<>(
                DockerImageName.parse("amazon/dynamodb-local:latest"))
                .withExposedPorts(8000);

    private static DynamoDbClient client;

    @BeforeAll
    static void setUp() {
        String endpoint = "http://" + DYNAMO_LOCAL.getHost()
                + ":" + DYNAMO_LOCAL.getMappedPort(8000);

        client = DynamoDbClient.builder()
                .endpointOverride(URI.create(endpoint))
                .region(Region.US_EAST_1)
                .credentialsProvider(StaticCredentialsProvider.create(
                        AwsBasicCredentials.create("test", "test")))
                .build();

        client.createTable(CreateTableRequest.builder()
                .tableName("CustomerOrders")
                .attributeDefinitions(
                        AttributeDefinition.builder()
                                .attributeName("PK")
                                .attributeType(ScalarAttributeType.S)
                                .build(),
                        AttributeDefinition.builder()
                                .attributeName("SK")
                                .attributeType(ScalarAttributeType.S)
                                .build())
                .keySchema(
                        KeySchemaElement.builder()
                                .attributeName("PK")
                                .keyType(KeyType.HASH)
                                .build(),
                        KeySchemaElement.builder()
                                .attributeName("SK")
                                .keyType(KeyType.RANGE)
                                .build())
                .billingMode(BillingMode.PAY_PER_REQUEST)
                .build());
    }

    @AfterAll
    static void tearDown() {
        if (client != null) {
            client.close();
        }
    }

    private static AttributeValue s(String value) {
        return AttributeValue.builder().s(value).build();
    }

    @Test
    void samePartitionDifferentSortKeysAreDistinct() {
        String pk = "TENANT#test#CUSTOMER#cust-01";

        client.putItem(PutItemRequest.builder()
                .tableName("CustomerOrders")
                .item(Map.of(
                        "PK", s(pk), "SK", s("ORDER#001"),
                        "orderId", s("ord-1")))
                .build());

        client.putItem(PutItemRequest.builder()
                .tableName("CustomerOrders")
                .item(Map.of(
                        "PK", s(pk), "SK", s("ORDER#002"),
                        "orderId", s("ord-2")))
                .build());

        QueryResponse response = client.query(
                QueryRequest.builder()
                        .tableName("CustomerOrders")
                        .keyConditionExpression("#pk = :pk")
                        .expressionAttributeNames(
                                Map.of("#pk", "PK"))
                        .expressionAttributeValues(
                                Map.of(":pk", s(pk)))
                        .scanIndexForward(false)
                        .build());

        assertEquals(2, response.items().size());
        assertEquals("ORDER#002",
                response.items().get(0).get("SK").s());
        assertEquals("ORDER#001",
                response.items().get(1).get("SK").s());
    }
}
~~~

The sample test above may need a waiter/readiness check if the DynamoDB Local/driver version used creates tables asynchronously during test setup; in real implementations, add <code>waitUntilTableExists</code> or a bounded readiness retry and pin an appropriate image tag. Never use test credentials against a real AWS endpoint; endpointOverride must always point to the container.

### 27.2. Key Testing Matrix

| Case | Data | Expected |
|---|---|---|
| Unique simple PK | Put Product P-101 twice | Only one item with key P-101 |
| Composite uniqueness | One PK, two different SKs | Two items |
| Exact-key duplicate | Same PK/SK a second time | PutItem overwrites or condition conflicts |
| Tenant isolation | tenant-a and tenant-b same customerId | Two distinct logical keys |
| Sort order | ORDER#001, ORDER#002 | Query asc/desc is correct |
| Prefix | ORDER# and SETTINGS# | Query begins_with returns only Orders |
| Range | Timestamp boundaries | No missed items at boundaries |
| Missing key | Put missing SK | Validation error, no item created |
| Wrong key type | AttributeValue N for String PK | Validation/type error |
| Insert-only condition | Two writers same full key | No silent overwrite |
| Status filter | 30 evaluated, only 3 PAID | Verify Count/ScannedCount |
| Pagination | Multi-page Query | Do not stop just because page Items is empty |
| GSI alternate query | Order ID vs Customer timeline | Correct results, eventual consistency understood |
| Sparse index | Only items with GSI keys | Only subset indexed |

### 27.3. Testing Concurrent Writers

1. Create table with PK/SK and no target item.
2. Have two threads attempt PutItem on the same full key with an insert-only condition.
3. Verify there are no duplicate items for the key; one writer may receive a conditional failure.
4. Verify the final payload matches the chosen contract.
5. Test optimistic version transitions: two writers with the same expectedVersion cannot both win.
6. Test the same event ID with different processing-time sort keys: demonstrates duplicate logical events and the fix.

DynamoDB Local helps verify basic API semantics; an AWS test environment is needed to evaluate real performance, throttling, GSI propagation, and consistency across Regions/Global Tables.

### 27.4. DynamoDB Tests Do Not Verify Multi-Store Sync Alone

If MongoDB is authoritative and DynamoDB is only a projection, also test the outbox event, consumer checkpoint, post-commit retries, and reconciliation; a single-table DynamoDB Local test does not prove an event stream never loses events or that Neo4j/Cassandra/Redis are synchronized.

## 28. Observability and Performance Control

### 28.1. Metrics Worth Measuring

| Component | Metric |
|---|---|
| Java API | p50/p95/p99 latency, timeouts, retry attempts |
| DynamoDB table | Consumed capacity, throttling, item size |
| Query | Count, ScannedCount, page count, LastEvaluatedKey |
| Partition keys | Workload distribution, hot keys, throttled keys |
| GSI | Read/write usage, business-level write lag, hot index keys |
| IAM/auth | AccessDenied, wrong Region/account/endpoint |
| Projection | Event lag, duplicate/replayed events, reconciliation mismatches |
| Cost | Capacity, storage, index count, streams, backup/export |

### 28.2. Benchmarks Need Skewed Data, Not Just Uniform Data

Create two scenarios:

~~~text
A. 10,000 customers, each 20 Orders/day
B. 1 extremely hot customer, 100,000 Orders/hour
~~~

In scenario A, per-customer PK distributes well. In B, one PK can run hot even though the table has millions of other PKs. Compare before/after sharding using throttled requests, p95/p99, capacity, and Query fan-out cost.

### 28.3. Do Not Rely on Scan to Check If an Index "Works"

A test with 10 items can make Scan + filter look very fast, whereas on millions of items costs skyrocket. When measuring, run Query with key conditions and record Count/ScannedCount. For GSIs, measure consistency lag and index capacity instead of just query latency.

### 28.4. Schema Changes and Migrations

Changing PK/SK encoding or migrating from a simple key to a composite key usually requires a new table and data migration. Before cutover, create the target table/indexes, backfill from source, handle concurrent updates by version, reconcile counts/IDs, and prepare a rollback. Do not change a key prefix in one Java service while other consumers still write the old prefix.

## 29. Common Mistakes When Choosing PK/SK

| Mistake | Why It Is Wrong | Redesign |
|---|---|---|
| Choosing PK from Java entity name without listing queries | Unknown read paths need index/scan | Build an access-pattern matrix first |
| PK is only tenantId for all orders | Large tenant creates hot logical key, hard to filter customer | Tenant+customer or Order ID per use case |
| Putting all items under a shared PK "GLOBAL" | Concentrates throughput and fails to scale access patterns | Multiple distributed PKs and bounded fan-out |
| Thinking one PK always equals one physical partition forever | Misunderstands DynamoDB storage/split management | Distinguish logical PK, item collection, and physical partition |
| Timestamp SK without a tie-breaker | Two events at the same instant can collide on full key | Add a stable event/order ID |
| Computing SK from processing time on each retry | Same event can write two distinct items | Use immutable event time/ID |
| Mixing local timezone and UTC ISO formats | String order no longer equals chronological order | Normalize UTC/padding/precision |
| Using a Number SK stored as String | Sorts lexically instead of numerically | Choose the proper DynamoDB key type |
| Calling GetItem without knowing full PK/SK | API cannot locate item | GSI/lookup table or change inputs |
| Running Query without PK equality | Not a valid key-access Query | Choose an index/table matching the access path |
| Using FilterExpression instead of KeyConditionExpression | Reads many items before filtering, wastes capacity | Design PK/SK/index for primary filters |
| Scanning to find Order ID on a large table | Full table scan, unstable latency/cost | GetItem by Order ID or GSI |
| Assuming Limit=30 always returns 30 items | Filter can drop many items | Pagination and work budget |
| Stopping when Items is empty despite LastEvaluatedKey | Drops items on subsequent pages | Continue via continuation key |
| Using tenant A's LastEvaluatedKey for tenant B | Scope/security/cursor bug | Bind cursor to query/tenant |
| Assuming GSIs support strong reads | GSIs are eventual only | Base table/LSI or eventual contract |
| Assuming GSI keys are always unique | GSIs do not enforce base-key-like uniqueness | Conditional item/transaction |
| Adding many GSIs for every dashboard filter | Increases write/storage/capacity cost | Measure workload, precompute where reasonable |
| Forgetting GSI projection fields | Index query lacks fields the API needs | Design projection or base lookup |
| Using an LSI for an alternate PK | LSI uses the same base PK | GSI or separate table |
| Trying to add an LSI after table creation | LSIs are constrained to table creation time | Design upfront/migrate table |
| Using PutItem to update a single field | Can replace the whole item and drop fields | UpdateItem with proper expression |
| Doing GetItem then unconditional PutItem | Race/lost update | Conditional writes/versioning |
| Retrying increments without deduplication | Double increment | Event IDs/idempotency scheme |
| Catching all exceptions as not found | Masks auth/throttling/timeout errors | Error taxonomy |
| Creating DynamoDbClient per request | Wastes resources, hard to manage lifecycle | Singleton client |
| Hard-coding access keys | Credential leak risk | IAM role/credential chain |
| Enabling TTL and expecting exact-second deletion | Expired items can still be read | Check expiresAt in application |
| Assuming on-demand prevents all throttling | Hot keys/quotas can still throttle | Measure/distribute/shard as needed |
| Expecting DynamoDB transactions to span MongoDB/Redis | Wrong atomicity boundary | Outbox/saga/reconciliation |
| Testing only with SDK mocks | Does not verify real key/query semantics | DynamoDB Local + AWS staging tests |

### 29.1. Hot Key Diagnostic Questions

When Query/PutItem throttles or p99 spikes, ask:

1. Do a few PKs receive most of the traffic?
2. Is PK tenant-only or a constant namespace?
3. Is SK monotonically increasing into a hot region of the same item collection?
4. Does a GSI have a hot partition key even though the base table is well distributed?
5. Would adding sharding push fan-out Query latency past SLA?
6. Can workload be reduced via aggregation/cache/read model?
7. Which capacity mode and quotas are limiting, and what do the metrics say?

Do not jump straight to increasing retries or parallelism; that can raise load and cost.

### 29.2. Slow Query Diagnostic Questions

1. Is the right table/index selected?
2. Are PK equality and SK condition properly set?
3. Is FilterExpression filtering out most results?
4. How do <code>Count</code> and <code>ScannedCount</code> compare?
5. How many pages and shards is a single request reading?
6. Are payloads/attributes overly large?
7. Does the app handle cursors and deadlines properly?
8. Is GSI eventual lag causing callers to over-retry Queries?

## 30. Case Study: Key Selection for a Multi-Tenant Order Service

An organization has:

~~~text
50,000 tenants
Average 20,000 customers per tenant
Each customer has 1 to several thousand orders
Some enterprise customers generate 100,000 events/day
Main APIs:
  getOrder(tenantId, orderId)
  listOrders(tenantId, customerId, from, to, pageSize)
  listPaidOrdersForTenant(tenantId, date)
  recordOrderEvent(event)
~~~

### 30.1. Option 1: Base Key by Order ID

~~~text
Table Orders
PK = TENANT#t#ORDER#id
Non-key fields:
  customerId, createdAt, status, totalCents
GSI CustomerOrders:
  GSI_PK = TENANT#t#CUSTOMER#c
  GSI_SK = CREATED#timestamp#ORDER#id
~~~

Pros: <code>getOrder</code> is a simple-key GetItem. Cons: <code>listOrders</code> uses an eventual GSI; the GSI needs appropriate capacity/projection. If tenant-status queries are critical, you may need a dedicated status+date read model/index rather than a hot constant PAID GSI PK.

### 30.2. Option 2: Base Key by Customer

~~~text
Table CustomerOrders
PK = TENANT#t#CUSTOMER#c
SK = ORDER#timestamp#id
~~~

Pros: time-ordered listOrders is a single-PK Query. Cons: <code>getOrder</code> with only orderId cannot GetItem without customer/time. Needs a lookup item or GSI and sync management.

### 30.3. Option 3: Immutable Order Snapshot and Timeline Projection Items

~~~text
Table Application
PK = TENANT#t#ORDER#id
SK = META
  attrs: customerId, status, totalCents, createdAt, version

PK = TENANT#t#CUSTOMER#c
SK = ORDER#timestamp#id
  attrs: orderId, summary, version
~~~

Pros: base table supports both key access paths. Cons: one business event updates multiple items. If atomicity within DynamoDB is needed, TransactWriteItems can be used within limits. If this is a projection of a MongoDB source-of-truth, eventual consistency with retry/repair can be acceptable as long as the API documents lag.

### 30.4. Handling an Extremely Hot Customer

If most customers have few Orders while a few are extremely hot, evaluate:

- Do not shard normal customers; keep their Query path simple.
- For hot customers, choose a bounded shard count hashing a stable eventId/orderId or time buckets.
- Record the sharding strategy version so old/new events are read properly.
- For listOrders, perform bounded fan-out and merge by timestamp/ID.
- Monitor hot keys and p99 before/after changes.
- Plan cursor handling when shard count or key encoding changes.

Do not pick a random shard on each retry; that routes replays of the same event to different shards and duplicates items.

### 30.5. Deciding Consistency by Use Case

| API | Need | Suitable Choice |
|---|---|---|
| getOrder after update | Needs latest version | Strong GetItem on base table when appropriate |
| listOrders | Tolerates brief list lag | Eventual GSI Query |
| Payment confirmation | Needs transaction invariants | Handle at authoritative source and conditional updates |
| PAID total analytics | Can lag by minutes | Aggregation/projection instead of full-table Scan |
| Event replay | No duplicate logical orders | Stable PK/SK, condition/version/dedupe |

Document these decisions in ADRs and API contracts. You cannot simply declare "DynamoDB is strong" or "DynamoDB is eventual" for all requests.

## 31. Hands-on Exercise: Designing and Accessing CustomerOrders

**Context:** A Java service processes OrderPlaced/OrderPaid and provides an order history API. DynamoDB is chosen to hold the read model, while MongoDB is the primary order source for the problem. Redis can cache results, Cassandra holds the event timeline, and Neo4j stores graph relationships.

### Part A — Table Design

Input:

~~~text
tenantId = tenant-a
customerId = cust-01
orderId = ord-102
createdAt = 2026-11-29T08:30:00Z
status = CREATED
totalCents = 259000
~~~

Requirements:

1. Define table <code>CustomerOrders</code> with String PK and SK.
2. Define key-builder functions with clear prefixes and normalized UTC timestamps.
3. Describe uniqueness of (PK, SK) and two events in the same millisecond.
4. Create at least 10 items including two customers in tenant-a and a customer with the same ID in tenant-b.
5. Run GetItem, Query key-prefix, Query range, and reverse-order operations.
6. Propose how to GetItem by <code>tenantId+orderId</code> without knowing customerId.
7. Explain why FilterExpression on status is not an index.
8. Propose when to use a GSI, LSI, sparse index, or separate table.

### Part B — Java Repository Contract

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

interface OrderTimelinePort {
    void insertOnce(OrderView item);

    Optional<OrderView> getByKey(
            String tenantId,
            String customerId,
            Instant createdAt,
            String orderId);

    List<OrderView> recent(
            String tenantId,
            String customerId,
            int pageSize);

    List<OrderView> between(
            String tenantId,
            String customerId,
            Instant fromInclusive,
            Instant toExclusive,
            int maxItems);
}
~~~

Implementation requirements:

- A singleton <code>DynamoDbClient</code> or Enhanced Client wrapping it.
- Conditional insert-only PutItem and duplicate business event handling.
- GetItem using both PK/SK; return Optional.empty when missing, without swallowing infrastructure errors.
- Query with PK equality and valid SK condition, sorting descending for newest items.
- Proper page size/work budget and LastEvaluatedKey handling.
- Tenant scope from authenticated context, not arbitrary input.
- No <code>Scan</code> per Order lookup.
- DTO distinguishes missing attributes, NULL, and valid data types.
- Use operation ID, version, or stable keys to avoid duplicate retries.

### Part C — Deliberate Failure Scenarios

| Scenario | Learner Must Prove |
|---|---|
| Two items same PK, different SK | Both exist |
| Two PutItems same full PK/SK | Overwrite without condition; conflict if insert-only |
| Two orders same timestamp | Key with ID suffix does not collide |
| Different timezones | Normalize SK for correct sorting |
| Query missing PK | Not a valid key-path Query |
| Status filter when 95% items don't match | Capacity/pages read exceed output |
| Empty page with LastEvaluatedKey present | Not end of data |
| GSI read immediately after PutItem | Item may not appear yet |
| One hot customer | Throttling/p99 can rise despite many table keys |
| Retry ADD/increment after timeout | Can double count |
| TTL expired | Item not guaranteed deleted at that exact second |
| Caller tampers tenantId | Authorization must block |
| DynamoDB Local vs AWS | Local tests do not prove real capacity/failover/lag |

### Part D — Fault Injection and Measurement

Run in an **isolated test environment**:

1. Increase concurrent readers/writers and measure p95/p99.
2. Measure Count, ScannedCount, pages, and consumed capacity of Query with/without filters.
3. Create one very high-load customer and compare against uniformly loaded customers.
4. Simulate network timeout after PutItem and reconcile key/payload.
5. Cap retry budget and measure retries/timeouts.
6. Test missing attributes and wrong AttributeValue types.
7. Calculate write cost when adding a GSI or projection.
8. When the backend is a DynamoDB projection, drop an event, replay from source, and reconcile the Orders list.

### Part E — Report

| Criterion | Evidence |
|---|---|
| Access-pattern matrix | Queries, inputs, latency/consistency |
| Primary key | PK/SK definitions and uniqueness examples |
| Sort key | Prefix, UTC timestamp, tie-breaker |
| Hot key | Traffic distribution and shard/bucket solution |
| Query | GetItem vs Query vs Scan, FilterExpression |
| Pagination | LastEvaluatedKey/ExclusiveStartKey |
| Secondary index | GSI/LSI/sparse projection and eventual lag |
| Java | SDK v2 client lifecycle, typed AttributeValue/Enhanced |
| Consistency | Base/GSI, strong/eventual by use case |
| Concurrency | Conditional writes, version conflict/idempotency |
| Security | Tenant scope and IAM least privilege |
| Testing | DynamoDB Local + AWS sandbox if capacity testing needed |
| Recovery | Retries/timeouts and projection reconciliation |

**Passing criteria:** the application does not Scan to serve primary queries, keys identify items properly and remain stable across retries, Query uses PK equality and proper sort/range, pagination is complete, and there is test/measurement evidence for hot keys, GSI lag, and conditional writes.

## 32. Self-Assessment Questions

1. How does a DynamoDB table differ from items and attributes?
2. Must every DynamoDB item contain all non-key attributes declared in the app?
3. Which attribute types can be used as primary-key values?
4. By what component does a simple primary key determine uniqueness?
5. By what pair does a composite primary key determine uniqueness?
6. Do the same PK with different SKs create two valid items?
7. Do the same SK with different PKs collide in uniqueness?
8. Why does a timestamp SK need a stable orderId suffix?
9. Does a PK string containing multiple business fields automatically become a DynamoDB composite key?
10. What role does the partition key play in routing and item collections?
11. Why should you not say "one PK always maps to exactly one physical partition"?
12. Does hashing across many keys automatically eliminate a hot logical key?
13. What problem arises when PK is only tenantId for a large tenant?
14. When sharding PK, what extra logic must a newest-first read API add?
15. Why must retries of the same event keep a stable shard ID?
16. How do String sort keys differ from Number sort keys in ordering?
17. Why is mixing timestamps with different timezones or millisecond formats dangerous?
18. What does ScanIndexForward=false mean?
19. Which prefixes is begins_with on SK used to select?
20. Can Query read all PKs and globally sort by SK?
21. Why must design start from an access-pattern matrix?
22. What fields does GetItem need on a composite-key table?
23. If you only know orderId while PK is by Customer, what should you do?
24. How do KeyConditionExpression and FilterExpression differ in read path and cost?
25. Why can Limit=30 still return 3 items?
26. What does a Query returning empty Items with LastEvaluatedKey still present mean?
27. How should LastEvaluatedKey be protected when exposed over an HTTP API?
28. Does ProjectionExpression always reduce read capacity charges?
29. When is Scan useful, and when is it an anti-pattern?
30. Does BatchGetItem accept begins_with per key?
31. Can a GSI use a different partition key from the base table?
32. Does GSI Query support strongly consistent reads?
33. How do GSI projections ALL and KEYS_ONLY differ in cost?
34. By what mechanism is a sparse GSI formed?
35. Why does a GSI not automatically enforce uniqueness on GSI_PK?
36. Which partition key does an LSI keep?
37. Can an LSI be added arbitrarily after a table already exists?
38. Why does a very large item collection need special care when using an LSI?
39. How can an unconditional PutItem lose old attributes?
40. When should you use conditional PutItem instead of GetItem followed by PutItem?
41. Can UpdateItem modify primary keys directly?
42. How do optimistic version and idempotency key differ?
43. Is an atomic increment idempotent when retried after a timeout?
44. Does TTL expiration mean the item disappears at that exact second?
45. How do base table strong reads and GSI eventual reads differ?
46. Does on-demand mode guarantee no throttling from hot keys?
47. Why does Enhanced Client not change access-path semantics?
48. Why should DynamoDbClient normally live for the Spring application lifecycle?
49. Which production aspects can DynamoDB Local not verify?
50. Do DynamoDB transactions provide atomicity with MongoDB, Redis, Cassandra, and Neo4j?

**Conclusion:** In DynamoDB, a **table** is a collection of **items** with flexible schemas for non-key attributes, while the **primary key** determines identity and efficient access. The **partition key** defines the logical item collection and routing input; the **sort key** allows multiple items in a collection, distinguishes them by (PK,SK), and supports ordering/prefixes/ranges. A good design derives PK/SK from access patterns, distinguishes GetItem–Query–Scan, avoids hot keys, and uses secondary indexes with a clear grasp of consistency and cost. In Java, AWS SDK v2 is only the tool for sending proper requests; correctness also depends on validation, conditional writes, pagination, tenant authorization, timeout/idempotency handling, and reconciliation when DynamoDB coordinates with other NoSQL stores.
