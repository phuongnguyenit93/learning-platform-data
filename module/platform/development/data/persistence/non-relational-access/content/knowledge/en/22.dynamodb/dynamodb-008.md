# Accessing DynamoDB from Java with the AWS SDK and Typed Mapping Choices

## 1. Why Are There Multiple Ways to Access the Same DynamoDB Table from Java?

A Java service stores order summaries in Amazon DynamoDB. Each record has key `PK = TENANT#T-01#ORDER#O-1024`, `SK = META`, status `PAID`, and a source version number. When calling the API, one group of developers wants direct control over every `ConditionExpression`, another wants an `OrderItem` with getters/setters, and another prefers immutable classes.

**All three styles are supported in AWS SDK for Java 2.x**, yet mapping choices should not rely solely on writing fewer lines of code. The choice affects **data type contracts, null handling, schema evolution, optimistic locking, key-based queries, testing, and resilience**.

In module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, we explore Java accessing NoSQL storage models: document-based MongoDB, key–value Redis, wide-column Cassandra, and graph-based Neo4j, evaluating indexing, consistency, transactions, scaling, and error handling. DynamoDB is also a key-based NoSQL system, though **its AWS APIs, partition/sort key model, and managed characteristics** differ from those four stores. This lesson belongs to the **DynamoDB** chapter and focuses on **the Java AWS SDK and typed mapping choices**.

**Learning objectives:**

- Distinguish `DynamoDbClient`, `DynamoDbAsyncClient`, `DynamoDbEnhancedClient`, and `DynamoDbEnhancedAsyncClient`.
- Understand DynamoDB `AttributeValue`, items, partition keys, sort keys, and GSIs before writing mappers.
- Choose appropriately among `@DynamoDbBean`, `@DynamoDbImmutable`, static `TableSchema`, or `EnhancedDocument` based on schema stability.
- Write Java to read, write, query, and paginate without accidentally scanning whole tables or erasing unintended attributes.
- Apply conditional writes, optimistic locking, idempotency, and transactions within proper boundaries.
- Handle `ConditionalCheckFailedException`, throttling, timeouts, and unknown outcomes; design access limits and tests.

## 2. DynamoDB Concepts to Master Before Picking a Mapper

| Concept | Meaning | Java Coding Notes |
|---|---|---|
| **Table** | Collection of items; defines primary key, indexes, and capacity mode | Not equivalent to a SQL table with arbitrary WHERE |
| **Item** | A record of attributes | Each item is identified by its full primary key |
| **Partition key** | Key component used for distribution and lookup | Exact value needed for GetItem/Query |
| **Sort key** | Optional key component enabling order/ranges within a partition key | `begins_with`/ranges apply only on sort keys in valid queries |
| **GSI** | Global secondary index, partition/sort keys independent of base table | Asynchronous; supports eventually consistent reads only |
| **LSI** | Local secondary index sharing base table partition key | Has dedicated creation/storage constraints; supports strong reads |
| **AttributeValue** | Low-level SDK DynamoDB data type | Examples: `S`, `N`, `BOOL`, `M`, `L`, `NULL` |
| **RCU/WCU** | Read/write capacity units billed by size and consistency | Bad scans/filters inflate cost |
| **Conditional write** | Write executes only if condition expression holds | Essential for create-if-absent, CAS, and invariants |

~~~mermaid
flowchart LR
    A["Java Service"] --> B{"Choose SDK API"}
    B --> C["DynamoDbClient / AsyncClient"]
    B --> D["DynamoDbEnhancedClient / EnhancedAsyncClient"]
    C --> E["Map String → AttributeValue, expressions"]
    D --> F["DynamoDbTable<OrderItem> + TableSchema"]
    E --> G[("DynamoDB table / indexes")]
    F --> G
~~~

DynamoDB has no built-in knowledge of your Java classes, generic types, or annotations. **The base table and indexes must physically exist with matching schemas/keys in AWS**, while `TableSchema` is **Java's client-side mapping descriptor**. Calling `enhancedClient.table("Orders", TableSchema.fromBean(...))` **does not create an AWS table automatically**.

## 3. Overview of the Four Client Types in AWS SDK for Java 2.x

| Client | Synchronous? | Java Data Model | When to Use |
|---|---|---|---|
| `DynamoDbClient` | Yes | `Map<String,AttributeValue>` and low-level request/response objects | Need fine-grained control over conditions, projections, metadata, dynamic attributes |
| `DynamoDbAsyncClient` | Non-blocking network I/O via async API | Same `AttributeValue` model returning `CompletableFuture`/publishers | High-concurrency I/O needing throughput with fewer blocked threads |
| `DynamoDbEnhancedClient` | Yes | POJOs/schemas/typed tables, `EnhancedDocument` | Well-structured domain/read models reducing boilerplate |
| `DynamoDbEnhancedAsyncClient` | Non-blocking network I/O via async API | Typed tables; single-item futures, query/scan publishers | Typed operations in an async stack |

**There is no rule that "Enhanced is always better than low-level."** Enhanced Client is a mapping layer atop the standard SDK client, convenient for well-typed CRUD/queries; low-level excels when shapes vary dynamically or when operations don't fit neatly into a domain object. A single service can cleanly use both behind well-defined adapter boundaries.

AWS SDK for Java **v1's** `DynamoDBMapper` is a **legacy** library, not v2's `DynamoDbEnhancedClient`. AWS ended support for Java SDK 1.x at the end of 2025; new projects should use SDK 2.x, and migrations must check annotations, versioning, null/update behavior, and retry semantics because **they are not 1:1 equivalents**.

## 4. Adding Dependencies and Managing SDK Versions

Gradle example for SDK 2.x:

~~~kotlin
dependencies {
    implementation(platform("software.amazon.awssdk:bom:<sdk-version>"))
    implementation("software.amazon.awssdk:dynamodb")
    implementation("software.amazon.awssdk:dynamodb-enhanced")
}
~~~

`<sdk-version>` is a placeholder: pick **a supported 2.x release** and align modules via the BOM/dependency management so AWS SDK artifacts never drift in version. For async clients, include and configure the appropriate HTTP client dependency. With Spring Boot, verify BOM/auto-configuration does not introduce conflicting versions.

### 4.1. Initialize Once, Never Create a Client per Request

~~~java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbEnhancedClient;

public final class DynamoDbClients implements AutoCloseable {
    private final DynamoDbClient lowLevel;
    private final DynamoDbEnhancedClient enhanced;

    public DynamoDbClients(Region region) {
        this.lowLevel = DynamoDbClient.builder()
            .region(region)
            .build(); // Default credentials provider chain.
        this.enhanced = DynamoDbEnhancedClient.builder()
            .dynamoDbClient(lowLevel)
            .build();
    }

    public DynamoDbClient lowLevel() {
        return lowLevel;
    }

    public DynamoDbEnhancedClient enhanced() {
        return enhanced;
    }

    @Override
    public void close() {
        lowLevel.close();
    }
}
~~~

This configures **Region from the caller**, obtaining credentials from the default provider chain (profile/role/workload identity per environment). In production, prefer **IAM roles/temporary credentials** with least privilege; never store access keys in source code or public `application.yml` files. One AWS service client is normally **reused across the application lifecycle**, and `DynamoDbTable<T>` is a lightweight schema façade that can also be shared.

**Region is part of infrastructure identity:** identical table names in two Regions do not point to the same data by default. With Global Tables, replication and consistency depend on explicit mode configuration; never assume "same table name" routes to a single shared instance.

## 5. Sample Data Architecture: Orders Read Model

Suppose an API routinely performs:

1. `GetItem` by `tenantId + orderId`.
2. Listing the 20 **newest orders of a customer** by creation time.
3. Writing status updates only when the command is newer or matches an optimistic version.

We model **one summary item per order**:

~~~text
Base table: OrdersRead
PK = TENANT#T-01#ORDER#O-1024
SK = META
status = PAID
customerId = C-71
sourceVersion = 8
recordVersion = 3              (internal revision for DynamoDB adapter)
createdAt = 2026-11-29T09:00:00Z
GSI1PK = TENANT#T-01#CUSTOMER#C-71
GSI1SK = CREATED#2026-11-29T09:00:00Z#ORDER#O-1024
~~~

With GSI `gsi1` using `GSI1PK` (partition key) and `GSI1SK` (sort key), querying "newest orders of customer" has a key-based read path without scanning the table. GSI data is an **asynchronously updated projection**; APIs needing immediate read-your-write must read the base item or adopt an eventual-consistency contract.

### 5.1. Why Not Use `customerId` as Base Partition Key for Everything?

If the primary API looks up by orderId, the base key should serve that lookup. Replacing the base partition key with customerId makes `GetItem(tenant,orderId)` impossible without knowing the customer, and concentrates traffic for hot customers. **Design from query shapes first**, adding indexes or denormalized items as needed—never pick a mapper before locking down keys.

### 5.2. Do Not Confuse Sort Key with Global Sort

`SK` and GSI sort keys order results **within a single partition key**, not an efficient table-wide `ORDER BY createdAt DESC`. For tenant-wide top-N queries, design a dedicated table/index/bucket or aggregation tier instead of scanning the table per HTTP request.

## 6. Low-Level SDK: Explicit `AttributeValue` Mapping

`DynamoDbClient` accepts typed `AttributeValue` wrappers: String is `S`, numbers are **decimal strings in `N`**, boolean is `BOOL`, maps are `M`, lists are `L`.

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;

final class RawOrderWriter {
    private final DynamoDbClient client;
    private final String tableName;

    RawOrderWriter(DynamoDbClient client, String tableName) {
        this.client = client;
        this.tableName = tableName;
    }

    void create(String tenant, String order, String status) {
        Map<String, AttributeValue> item = Map.of(
            "PK", AttributeValue.builder()
                .s("TENANT#" + tenant + "#ORDER#" + order).build(),
            "SK", AttributeValue.builder().s("META").build(),
            "status", AttributeValue.builder().s(status).build(),
            "sourceVersion", AttributeValue.builder().n("1").build()
        );

        client.putItem(PutItemRequest.builder()
            .tableName(tableName)
            .item(item)
            .conditionExpression("attribute_not_exists(PK)")
            .build());
    }
}
~~~

**Meaning:**

- `putItem` writes **the entire item**, so calling it on an existing key without a condition/version **replaces the old item** and discards omitted attributes.
- `attribute_not_exists(PK)` on `PutItem` prevents overwriting an item whose full key already exists in this create case. This is a **server-side condition** evaluated atomically with the write, not a Java `getItem` check beforehand.
- `sourceVersion` is stored as a DynamoDB Number via `.n("1")`, not a String `.s("1")`.
- Subsequent events for the same order with updated status require **conditional updates**, not unconditional creates.

### 6.1. Low-Level `GetItem`

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

final class RawOrderReader {
    private final DynamoDbClient client;

    RawOrderReader(DynamoDbClient client) {
        this.client = client;
    }

    GetItemResponse get(String tableName, String pk) {
        return client.getItem(GetItemRequest.builder()
            .tableName(tableName)
            .key(Map.of(
                "PK", AttributeValue.builder().s(pk).build(),
                "SK", AttributeValue.builder().s("META").build()
            ))
            .consistentRead(true)
            .build());
    }
}
~~~

On a **base table**, `consistentRead(true)` requests strongly consistent reads within API limits; it carries its own cost/latency trade-off rather than being a mandatory default everywhere. Inspect `response.hasItem()`/`response.item()` per contract before reading fields. An empty item response from the right key/region/table differs from network/permission errors; never catch all exceptions and report "not found".

### 6.2. When Is Low-Level the Better Choice?

- You need `UpdateExpression` like `SET #s=:new, #v=:newVersion` or complex `ConditionExpression` logic.
- Requests handle dynamic attributes lacking a fixed Java model.
- You want explicit control over `ReturnValues`, consumed capacity, request IDs/metadata, or fine-grained service API options.
- Writing narrow migration/diagnostic adapters without pulling in full reflection-based bean mapping.

**Trade-off:** more boilerplate and higher risk of type, null, decimal, set, or binary mapping mistakes. For stable domain/read models, a typed mapper cuts repetitive conversion bugs.

## 7. Enhanced Client: JavaBean Mapping with `@DynamoDbBean`

To map items to typed objects, AWS SDK 2.x offers `DynamoDbEnhancedClient` and `TableSchema<T>`. The most common approach uses a **mutable JavaBean** with a no-args constructor, standard JavaBean getters/setters, and annotations on getters.

~~~java
import java.time.Instant;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbAttribute;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbBean;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSortKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSecondaryPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSecondarySortKey;
import software.amazon.awssdk.enhanced.dynamodb.extensions.annotations.DynamoDbVersionAttribute;

@DynamoDbBean
public class OrderItem {
    private String pk;
    private String sk;
    private String gsi1pk;
    private String gsi1sk;
    private String status;
    private Instant createdAt;
    private Long sourceVersion;
    private Long recordVersion;

    public OrderItem() {}

    @DynamoDbPartitionKey
    @DynamoDbAttribute("PK")
    public String getPk() { return pk; }
    public void setPk(String pk) { this.pk = pk; }

    @DynamoDbSortKey
    @DynamoDbAttribute("SK")
    public String getSk() { return sk; }
    public void setSk(String sk) { this.sk = sk; }

    @DynamoDbSecondaryPartitionKey(indexNames = "gsi1")
    @DynamoDbAttribute("GSI1PK")
    public String getGsi1pk() { return gsi1pk; }
    public void setGsi1pk(String value) { gsi1pk = value; }

    @DynamoDbSecondarySortKey(indexNames = "gsi1")
    @DynamoDbAttribute("GSI1SK")
    public String getGsi1sk() { return gsi1sk; }
    public void setGsi1sk(String value) { gsi1sk = value; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
    }

    public Long getSourceVersion() { return sourceVersion; }
    public void setSourceVersion(Long v) { sourceVersion = v; }

    @DynamoDbVersionAttribute
    public Long getRecordVersion() { return recordVersion; }
    public void setRecordVersion(Long v) { recordVersion = v; }
}
~~~

**Place `public class OrderItem` in its own matching Java file** in a real project. Design points:

1. `getPk`/`getSk` carry primary key annotations; actual DynamoDB attribute names are `PK`/`SK` via `@DynamoDbAttribute`.
2. `getGsi1pk`/`getGsi1sk` map to GSI named `gsi1`. The AWS table **must physically define a matching GSI name and keys**; annotations never create indexes.
3. `createdAt` uses the built-in converter for `Instant`. Verify and standardize the stored format; if the app constructs `GSI1SK` using ISO timestamps, the **application** enforces sort-key formatting rules.
4. `sourceVersion` is the business version from the upstream source, distinct from the SDK-managed revision number.
5. `recordVersion` uses `@DynamoDbVersionAttribute` for Enhanced Client's **VersionedRecordExtension** (optimistic locking). It does not protect raw/low-level writers automatically.
6. Use **`Long` instead of `long`** for attributes that may be absent; Java primitives blur the line between missing, null, and default 0.

### 7.1. Binding and Reusing `TableSchema`

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbEnhancedClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.TableSchema;

final class OrderTableFactory {
    static DynamoDbTable<OrderItem> table(
        DynamoDbEnhancedClient enhanced
    ) {
        return enhanced.table(
            "OrdersRead",
            TableSchema.fromBean(OrderItem.class)
        );
    }
}
~~~

`TableSchema.fromBean` inspects annotations via JavaBean conventions. **Reflection/mapping setup happens client-side**, so create table adapters once instead of rebuilding schemas per HTTP request. The in-memory schema must match key types, attribute names, and GSIs on the deployed table.

### 7.2. Conversion Flow

~~~mermaid
flowchart LR
    A["OrderItem JavaBean"] --> S["TableSchema.fromBean"]
    S --> M["PK/SK/GSI1PK/GSI1SK converters"]
    M --> D[("DynamoDB OrdersRead")]
    D --> M
    M --> B["Hydrated OrderItem"]
~~~

Automatic mapping cuts boilerplate yet **never enforces business invariants for you**. If an attribute was originally String and another service writes Number, the SDK can fail conversion. As schemas evolve, manage versions and migrations independently of annotations.

## 8. Typed CRUD via `DynamoDbTable<OrderItem>`

### 8.1. `PutItem`: Writing the Whole Item

~~~java
import java.time.Instant;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;

final class OrderWriteRepository {
    private final DynamoDbTable<OrderItem> table;

    OrderWriteRepository(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    void saveExample() {
        OrderItem item = new OrderItem();
        item.setPk("TENANT#T-01#ORDER#O-1024");
        item.setSk("META");
        item.setGsi1pk("TENANT#T-01#CUSTOMER#C-71");
        item.setGsi1sk(
            "CREATED#2026-11-29T09:00:00Z#ORDER#O-1024"
        );
        item.setCreatedAt(Instant.parse("2026-11-29T09:00:00Z"));
        item.setStatus("PAID");
        item.setSourceVersion(8L);

        table.putItem(item);
    }
}
~~~

This is a demo: with `@DynamoDbVersionAttribute`, Enhanced Client applies version extension rules. **Never use unconditional `putItem` as a general create command** when callers can replay stale data; define explicit contracts for **create-if-absent**, **replace**, **update**, and **idempotent replay**. Low-level writers bypassing the extension can break the version contract.

### 8.2. `GetItem`: Reading with Full Primary Key

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.Key;

final class OrderReadRepository {
    private final DynamoDbTable<OrderItem> table;

    OrderReadRepository(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    OrderItem find(String tenantId, String orderId) {
        return table.getItem(Key.builder()
            .partitionValue("TENANT#" + tenantId + "#ORDER#" + orderId)
            .sortValue("META")
            .build());
    }
}
~~~

When absent, `getItem` returns `null`. Never return **404** when reading from an eventually consistent projection if the authoritative source must still be checked per contract. In multi-tenant APIs, enforce authorization separately; **embedding tenant in the key is not a complete permission check**.

### 8.3. `UpdateItem`: Distinct from Full-Item Replacement

~~~java
OrderItem current = table.getItem(Key.builder()
    .partitionValue("TENANT#T-01#ORDER#O-1024")
    .sortValue("META")
    .build());

if (current == null) {
    throw new IllegalStateException("Order item not found");
}
current.setStatus("SHIPPED");
table.updateItem(current);
~~~

This `read → change → update` flow works when `@DynamoDbVersionAttribute` is active and all writers obey optimistic locking. Without a version guard or if raw writers update by key alone, a **race condition** remains. You must also understand **null attribute** semantics on `updateItem`, covered later.

## 9. Key and Sort-Key Queries: Not Scans

### 9.1. Querying the Base Table on One Partition Key

Suppose a base table holds multiple items sharing PK with different SKs. A key-based query reads items in that partition key:

~~~java
import java.util.ArrayList;
import java.util.List;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.model.QueryConditional;
import software.amazon.awssdk.enhanced.dynamodb.model.Page;

final class OrderPartitionReader {
    private final DynamoDbTable<OrderItem> table;

    OrderPartitionReader(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    List<OrderItem> firstPage(String pk) {
        var pages = table.query(r -> r
            .queryConditional(QueryConditional.keyEqualTo(k ->
                k.partitionValue(pk)))
            .limit(20));

        for (Page<OrderItem> page : pages) {
            return List.copyOf(page.items());
        }
        return List.of();
    }
}
~~~

**`limit(20)` in DynamoDB Query caps evaluated items per request/page, not necessarily 20 post-filter items or a total cap across all pages.** The snippet **intentionally fetches only the first page**; if the API supports subsequent pages, return a suitable cursor/`LastEvaluatedKey`. Never switch to `pages.items().stream().toList()` unless you want to load **every matching page**.

### 9.2. Sort Key Ranges and `begins_with`

If a table uses `PK=TENANT#...#ORDER#...` with timeline SKs like `EVENT#2026-11-29T...`, you can query by prefix:

~~~java
var condition = QueryConditional.sortBeginsWith(k -> k
    .partitionValue("TENANT#T-01#ORDER#O-1024")
    .sortValue("EVENT#"));

var pages = table.query(r -> r
    .queryConditional(condition)
    .scanIndexForward(false)
    .limit(20));
~~~

This fits a **multi-item-per-PK query shape**, not the `OrdersRead` table where every item has `SK=META`. If the table actually holds only META items, `EVENT#...` returns nothing. **Mappers do not generate sort-key records automatically**; physical table design must match your queries.

### 9.3. Query vs Scan

| Query | Scan |
|---|---|
| Requires partition key (outside specialized index/expression capabilities) | Traverses many items across the table/index |
| Supports sort-key equality/ranges | FilterExpression does not turn Scan into a key lookup |
| Efficient for online requests when keys are designed properly | Better suited for budgeted backfills, diagnostics, or exports |
| Paginates with `LastEvaluatedKey` | Also paginates with `LastEvaluatedKey` |
| Querying one customer via a matching GSI | Scanning all orders and filtering customer is a hot anti-pattern |

**FilterExpression runs after DynamoDB reads/evaluates items**, so it does not cut RCUs down to a key lookup. When queries routinely filter by non-key attributes, add a GSI or remodel items.

## 10. GSIs with Enhanced Client: Mapper and Physical Index Must Match

With `OrderItem` annotated with `@DynamoDbSecondaryPartitionKey(indexNames="gsi1")` and `@DynamoDbSecondarySortKey`, read a customer's orders:

~~~java
import java.util.List;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.model.QueryConditional;
import software.amazon.awssdk.enhanced.dynamodb.model.Page;

final class OrdersByCustomer {
    private final DynamoDbTable<OrderItem> orders;

    OrdersByCustomer(DynamoDbTable<OrderItem> orders) {
        this.orders = orders;
    }

    List<OrderItem> newestFirstPage(
        String tenantId, String customerId
    ) {
        String gsiPk = "TENANT#" + tenantId
            + "#CUSTOMER#" + customerId;

        var index = orders.index("gsi1");
        for (Page<OrderItem> page : index.query(r -> r
            .queryConditional(QueryConditional.keyEqualTo(k ->
                k.partitionValue(gsiPk)))
            .scanIndexForward(false)
            .limit(20))) {
            return List.copyOf(page.items());
        }
        return List.of();
    }
}
~~~

**Operational prerequisites:**

- The AWS table must have a physical GSI named `gsi1`, with String partition key `GSI1PK` and String sort key `GSI1SK`.
- GSIs contain only **projected** attributes; if the Java bean expects unprojected fields, they will arrive missing/null or require reading the base item. Choose `ALL`/`INCLUDE`/`KEYS_ONLY` deliberately.
- **GSIs provide eventual consistency**, lacking the base table's strong-read option. Never pass `consistentRead(true)` on a GSI expecting latest writes; DynamoDB rejects it.
- `scanIndexForward(false)` reverses order within **one GSI partition**; it does not impose global order across customers.
- `limit(20)` caps evaluated items for **one page**, not guaranteeing 20 post-filter results.

### 10.1. Sparse GSIs Are an Intentional Design Option

If an item lacks `GSI1PK` or `GSI1SK`, it is omitted from the index. That enables sparse indexes (indexing only relevant subsets), yet also causes **missing records** if mappers/producers accidentally omit GSI keys. Validate mandatory index attributes and cover them in integration tests.

## 11. Mapping Immutable Classes: `@DynamoDbImmutable`

Mutable beans are straightforward for the SDK, whereas domain code often prefers **immutable objects** to prevent cross-thread mutation. AWS Enhanced Client supports `@DynamoDbImmutable(builder=...)` with `TableSchema.fromImmutableClass(...)`.

~~~java
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbImmutable;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbPartitionKey;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbSortKey;

@DynamoDbImmutable(builder = OrderSnapshot.Builder.class)
public final class OrderSnapshot {
    private final String pk;
    private final String sk;
    private final String status;

    private OrderSnapshot(Builder b) {
        this.pk = b.pk;
        this.sk = b.sk;
        this.status = b.status;
    }

    public static Builder builder() { return new Builder(); }

    @DynamoDbPartitionKey
    public String pk() { return pk; }

    @DynamoDbSortKey
    public String sk() { return sk; }

    public String status() { return status; }

    public static final class Builder {
        private String pk;
        private String sk;
        private String status;

        private Builder() {}

        public Builder pk(String v) { pk = v; return this; }
        public Builder sk(String v) { sk = v; return this; }
        public Builder status(String v) { status = v; return this; }
        public OrderSnapshot build() { return new OrderSnapshot(this); }
    }
}
~~~

~~~java
var immutableTable = enhanced.table(
    "OrderSnapshots",
    TableSchema.fromImmutableClass(OrderSnapshot.class)
);

OrderSnapshot snapshot = OrderSnapshot.builder()
    .pk("TENANT#T-01#ORDER#O-1024")
    .sk("META")
    .status("PAID")
    .build();

immutableTable.putItem(snapshot);
~~~

**This is a separate demo `OrderSnapshot` class and table**; it omits `OrderItem`'s GSI and recordVersion. In real projects, maintain **one consistent schema mapping per table/query**—never swap classes and silently drop GSI/version attributes.

### 11.1. Rules for `@DynamoDbImmutable`

- The class exposes getters for mapped attributes; the builder provides matching methods with **identical names and types**.
- The builder exposes `build()` returning the immutable class, and SDK-discoverable builder creation (`public static builder()` or public no-arg builder constructor).
- Public methods that are not DynamoDB getters and not from `Object` should carry `@DynamoDbIgnore` when needed; otherwise schema scanning can misinterpret them.
- Use `TableSchema.fromImmutableClass`, not `fromBean`, for setterless classes.
- With Lombok, annotations must target **generated getters**, not merely fields as in JPA habits.

**Java `record` types are not automatically supported identically to `@DynamoDbImmutable` without compatible builder/mapping schemas.** If you want records in the domain, keep separate persistence beans/immutable DTOs and map explicitly between layers, or use `StaticTableSchema`/compatible extensions.

## 12. `StaticTableSchema`: Explicit Mapping Without Annotations or Reflection

When a project demands fully explicit mapping, define the schema via builder:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.TableSchema;
import software.amazon.awssdk.enhanced.dynamodb.mapper.StaticAttributeTags;
import software.amazon.awssdk.enhanced.dynamodb.mapper.StaticTableSchema;

final class StaticOrderSchemas {
    static final StaticTableSchema<OrderItem> SIMPLE =
        TableSchema.builder(OrderItem.class)
            .newItemSupplier(OrderItem::new)
            .addAttribute(String.class, a -> a
                .name("PK")
                .getter(OrderItem::getPk)
                .setter(OrderItem::setPk)
                .tags(StaticAttributeTags.primaryPartitionKey()))
            .addAttribute(String.class, a -> a
                .name("SK")
                .getter(OrderItem::getSk)
                .setter(OrderItem::setSk)
                .tags(StaticAttributeTags.primarySortKey()))
            .addAttribute(String.class, a -> a
                .name("status")
                .getter(OrderItem::getStatus)
                .setter(OrderItem::setStatus))
            .build();
}
~~~

**Here `SIMPLE` intentionally includes only PK/SK/status to teach the builder API**; **never substitute it for `fromBean(OrderItem.class)` on production `OrdersRead`** because it omits GSI, sourceVersion, and recordVersion. Real static schemas must declare **all** persisted attributes, index tags, and version extension tags.

**When to use static schemas?** When avoiding reflection/JavaBean guessing, keeping domain-to-DynamoDB attribute mappings explicit, or adapting legacy classes that cannot be annotated. Trade-off: verbose code that must stay synchronized with domain and schema migrations.

## 13. `AttributeConverter`: When Java Types Need Custom Serialization

DynamoDB stores a limited set of attribute types, while Java uses `UUID`, `Instant`, `BigDecimal`, `Money`, `EmailAddress`, `Enum`, `List<T>`, etc. The SDK ships many built-in converters, though **not every domain value object serializes in your desired format automatically**.

### 13.1. Prefer Built-In Converters First

| Java Type | Typical Handling | Caution |
|---|---|---|
| `String` | DynamoDB `S` | String sort keys order lexically by bytes, not numerically |
| `Long`/`Integer` | DynamoDB `N` | DynamoDB numbers are not stored as Java binary integers |
| `BigDecimal` | DynamoDB `N` via compatible converter | Verify precision, scale, and range |
| `Boolean` | DynamoDB `BOOL` | Distinguish missing, false, and DynamoDB NULL |
| `Instant` | SDK-compatible converter | Format must be uniform; don't assume automatic time sorting |
| `List<T>`/`Map<K,V>` | DynamoDB `L`/`M` if converters exist | Large nested structures risk item size limits |
| `byte[]`/binary | DynamoDB `B` | Never embed unbounded blobs |
| `Enum`/value object | Default or custom converter | Enum renaming/schema evolution needs versioning |

Use **wrapper types** for optional properties. A primitive `long` can hydrate missing values to 0 in Java logic, confusing absence with zero.

### 13.2. Custom Converter for a Domain Type

Suppose domain `OrderState` should persist as a standard String:

~~~java
enum OrderState { PENDING, PAID, CANCELLED }
~~~

~~~java
import software.amazon.awssdk.enhanced.dynamodb.AttributeConverter;
import software.amazon.awssdk.enhanced.dynamodb.AttributeValueType;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.enhanced.dynamodb.EnhancedType;

public final class OrderStateConverter
    implements AttributeConverter<OrderState> {

    @Override
    public AttributeValue transformFrom(OrderState value) {
        return AttributeValue.builder().s(value.name()).build();
    }

    @Override
    public OrderState transformTo(AttributeValue input) {
        return OrderState.valueOf(input.s());
    }

    @Override
    public EnhancedType<OrderState> type() {
        return EnhancedType.of(OrderState.class);
    }

    @Override
    public AttributeValueType attributeValueType() {
        return AttributeValueType.S;
    }
}
~~~

Attach to the model's `OrderState state` getter:

~~~java
@DynamoDbConvertedBy(OrderStateConverter.class)
public OrderState getState() { return state; }
~~~

**The annotation snippet is a fragment** requiring `software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbConvertedBy` inside a full JavaBean. In production, define behavior when DynamoDB holds an unknown state (e.g., a new enum value from another service version), wrong type `N` instead of `S`, null, or missing field; otherwise `valueOf` throws and breaks the entire read path.

### 13.3. Never Store Secrets or Deserialize Arbitrary Objects

`AttributeConverter` does not encrypt sensitive data, validate arbitrary JSON, or enforce authorization. Encryption requires IAM/KMS/encryption-at-rest/in-transit and tokenization policies at the proper layer. Custom converters control **type representation**, not full security.

## 14. Null, Absent, and Partial Updates: Where Data Gets Lost Easily

A `null` property on a JavaBean does not automatically mean "leave the DynamoDB attribute untouched". AWS Enhanced Client exhibits **different semantics** across `putItem`, `updateItem`, and `IgnoreNullsMode` settings.

Suppose an item currently has `status=PAID`, `sourceVersion=8`, `createdAt`, and `customerNote`. A developer constructs a new bean setting only `PK`, `SK`, and `status=SHIPPED`, then calls `table.updateItem(patch)`. Under **DEFAULT** behavior, mapped attributes holding `null` on the bean can generate **REMOVE** operations, wiping `customerNote` or `createdAt` if mapped in the schema. **Never attempt partial updates with sparse beans before confirming null behavior.**

### 14.1. Update Modes

| Mode | Null-Valued Top-Level Fields | Nested Bean/Map | When to Use |
|---|---|---|---|
| `IgnoreNullsMode.DEFAULT` | Nulls can generate REMOVE | Nested nulls can also remove | Full desired-state updates |
| `IgnoreNullsMode.SCALAR_ONLY` | Ignores nulls; updates non-null scalars | Partial nested scalars when parent map exists | Patching a few fields |
| `IgnoreNullsMode.MAPS_ONLY` | Ignores top-level nulls | Can create/replace provided nested bean/map | Creating/replacing nested maps |

When a nested path does not exist yet, `SCALAR_ONLY` can fail validation due to the missing parent map; pick modes based on **data contracts**. `IgnoreNullsMode` never replaces conditional writes, permission checks, or source-version guards.

### 14.2. Bounded Partial Update Example

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.model.IgnoreNullsMode;

final class OrderStatusPatcher {
    private final DynamoDbTable<OrderItem> table;

    OrderStatusPatcher(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    OrderItem patchStatus(
        String pk, String nextStatus, long expectedRecordVersion
    ) {
        OrderItem patch = new OrderItem();
        patch.setPk(pk);
        patch.setSk("META");
        patch.setStatus(nextStatus);
        patch.setRecordVersion(expectedRecordVersion);

        return table.updateItem(r -> r
            .item(patch)
            .ignoreNullsMode(IgnoreNullsMode.SCALAR_ONLY));
    }
}
~~~

This assumes `recordVersion` was previously read/verified per the SDK extension and the item **already exists**. It shows partial updates preserving null scalars with optimistic versioning, while **not yet checking business transitions**, `sourceVersion`, or tenant authorization. When updates must verify source version, include a comparison condition atomically on the write.

### 14.3. Missing Differs from DynamoDB `NULL`

At the low level, DynamoDB `NULL` is an **explicit attribute value type**; an **absent** attribute is distinct. `attribute_exists(field)` tests presence, not "is Java value non-null". Mappers reading both missing attributes and explicit NULLs may hydrate Java `null`, losing part of the distinction.

When contracts must distinguish **absent/null/empty string/empty collection**, use DTO presence flags or the low-level `AttributeValue`/Enhanced Document API. For optional numbers, use `Long` instead of `long` to avoid confusing missing with zero.

## 15. Conditional Writes: Server-Side Check-and-Write

A lost-update race:

~~~text
Client A: GetItem -> sourceVersion=7
Client B: GetItem -> sourceVersion=7
Client A: UpdateItem status=PAID, sourceVersion=8
Client B: UpdateItem status=CANCELLED, sourceVersion=8
~~~

If B writes solely by key, A's state gets **overwritten**. You need a condition **evaluated by DynamoDB atomically with the write**, not merely `if (old.version == expected)` in Java beforehand.

### 15.1. Low-Level `UpdateItem` with `sourceVersion` Guard

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemResponse;

final class GuardedOrderProjectionWriter {
    private final DynamoDbClient client;
    private final String table;

    GuardedOrderProjectionWriter(
        DynamoDbClient client, String table
    ) {
        this.client = client;
        this.table = table;
    }

    UpdateItemResponse applyIfNewer(
        String pk, String status, long incomingSourceVersion
    ) {
        return client.updateItem(UpdateItemRequest.builder()
            .tableName(table)
            .key(Map.of(
                "PK", AttributeValue.builder().s(pk).build(),
                "SK", AttributeValue.builder().s("META").build()
            ))
            .updateExpression(
                "SET #state = :state, #srcVer = :incoming"
            )
            .conditionExpression(
                "attribute_exists(PK) AND " +
                "(attribute_not_exists(#srcVer) OR " +
                "#srcVer < :incoming)"
            )
            .expressionAttributeNames(Map.of(
                "#state", "status",
                "#srcVer", "sourceVersion"
            ))
            .expressionAttributeValues(Map.of(
                ":state", AttributeValue.builder().s(status).build(),
                ":incoming", AttributeValue.builder()
                    .n(Long.toString(incomingSourceVersion)).build()
            ))
            .returnValues(ReturnValue.ALL_NEW)
            .build());
    }
}
~~~

**Semantics:** `attribute_exists(PK)` requires the item to exist. A new event applies only if `sourceVersion` is absent or strictly less than `incoming`; `status` and version update in **the same item write**. When v7 arrives **after v8**, the condition rejects it—that is a **STALE_EVENT**, not necessarily an infrastructure failure. Two writers both sending v8 against v7 also cannot both apply.

If `sourceVersion` can be absent on legacy rows, establish a migration/validation policy distinguishing new vs malformed records. If the caller hits a timeout, **never assume the command was rejected** without a response.

### 15.2. What Does `ConditionalCheckFailedException` Mean?

~~~java
import software.amazon.awssdk.services.dynamodb.model
    .ConditionalCheckFailedException;

try {
    writer.applyIfNewer(pk, "PAID", 8L);
} catch (ConditionalCheckFailedException conflict) {
    // Re-read/reconcile: was the event already applied?
    // Does a newer version exist? Was the item deleted?
}
~~~

`ConditionalCheckFailedException` means **the condition failed**, not "network failure". On conditional create, it may mean the item already exists; on a source-version guard, it may mean the current version is newer, equal, or the item is missing. **Never retry infinitely unchanged**, and never collapse all outcomes into 404.

## 16. `@DynamoDbVersionAttribute`: Typed Optimistic Locking

`@DynamoDbVersionAttribute` uses Enhanced Client's **VersionedRecordExtension** to track item revisions and attach version conditions to writes:

~~~java
// Fragment inside @DynamoDbBean, annotation imported from
// software.amazon.awssdk.enhanced.dynamodb.extensions.annotations.
private Long recordVersion;

@DynamoDbVersionAttribute
public Long getRecordVersion() { return recordVersion; }
public void setRecordVersion(Long version) { recordVersion = version; }
~~~

Two requests read the same `recordVersion`; once A writes and increments the version, B holding the old snapshot is rejected by the version check. Initial and step values can be configured via `startAt`/`incrementBy`; **verify exact behavior on your SDK version** before hardcoding assumptions like "initial version is always 0" or "always 1".

### 16.1. Two Version Types Do Not Replace Each Other

- `recordVersion`: CAS for the **DynamoDB item**, when using writes routed through the extension.
- `sourceVersion`: sequence/freshness of the **business event** from the authoritative source.

A consumer reading a v8 item with its latest `recordVersion` could still overwrite **with stale event v7's status** if it checks only recordVersion and ignores sourceVersion. Therefore **SDK optimistic locking does not replace a sourceVersion guard**.

### 16.2. Delete Is Not Automatically Protected by the Annotation

In AWS SDK Java v2 Enhanced Client, the version annotation **does not automatically add a condition to `deleteItem`**. To delete only when revision matches, use `DeleteItemEnhancedRequest` with `conditionExpression`:

~~~java
import software.amazon.awssdk.enhanced.dynamodb.Expression;
import software.amazon.awssdk.enhanced.dynamodb.Key;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

final class GuardedOrderDelete {
    private final DynamoDbTable<OrderItem> table;

    GuardedOrderDelete(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    void deleteIfVersion(String pk, long expected) {
        Expression guard = Expression.builder()
            .expression("recordVersion = :expected")
            .putExpressionValue(":expected", AttributeValue.builder()
                .n(Long.toString(expected)).build())
            .build();

        table.deleteItem(r -> r
            .key(Key.builder()
                .partitionValue(pk).sortValue("META").build())
            .conditionExpression(guard));
    }
}
~~~

If the item is missing or version differs, the condition fails; callers must handle domain distinctions. Deletions also require authorization and audit/retention checks. Calling bare `deleteItem(key)` **does not** check revisions even when the bean carries `@DynamoDbVersionAttribute`.

### 16.3. Custom Extensions Can Disable Default Version Handling

When configuring explicit extensions on Enhanced Client, default extensions may **no longer load automatically**. To keep `VersionedRecordExtension` alongside custom extensions, explicitly include it in the extension list per SDK docs. Whenever client extensions change, verify optimistic conflicts with an integration test.

## 17. DynamoDB Transactions and Multi-Store Boundaries

When a use case must update multiple **DynamoDB items** all-or-nothing, use `TransactWriteItems` or Enhanced `transactWriteItems` instead of firing unrelated `putItem` calls and pretending they are transactional.

~~~mermaid
flowchart LR
    C["Java Command"] --> T["TransactWriteItems (DynamoDB)"]
    T --> O[("Order item")]
    T --> E[("Outbox / command receipt item")]
    E --> P["Event relay"]
    P --> R[("Redis cache")]
    P --> M[("MongoDB projection")]
    P --> A[("Cassandra timeline")]
    P --> N[("Neo4j graph")]
~~~

**DynamoDB transactions are atomic only within DynamoDB.** Per current API limits, a write transaction supports up to **100 actions across distinct items** with total size up to **4 MiB**, within **the same AWS account and Region**. Never target **the same item** with two actions in one transaction; there is no atomic commit spanning Redis/MongoDB/Cassandra/Neo4j.

### 17.1. Writing Two Distinct-Key Items in One Transaction

~~~java
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.Put;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItem;
import software.amazon.awssdk.services.dynamodb.model.TransactWriteItemsRequest;

final class OrderTransactionExample {
    private final DynamoDbClient client;

    OrderTransactionExample(DynamoDbClient client) {
        this.client = client;
    }

    void createOrderAndOutbox(String tableName, String commandId) {
        String orderPk = "TENANT#T-01#ORDER#O-1024";

        Map<String, AttributeValue> order = Map.of(
            "PK", AttributeValue.builder().s(orderPk).build(),
            "SK", AttributeValue.builder().s("META").build(),
            "status", AttributeValue.builder().s("PENDING").build()
        );

        Map<String, AttributeValue> outbox = Map.of(
            "PK", AttributeValue.builder()
                .s("OUTBOX#" + commandId).build(),
            "SK", AttributeValue.builder().s("EVENT").build(),
            "eventType", AttributeValue.builder()
                .s("OrderCreated").build()
        );

        var orderPut = TransactWriteItem.builder()
            .put(Put.builder().tableName(tableName)
                .item(order)
                .conditionExpression("attribute_not_exists(PK)")
                .build())
            .build();

        var outboxPut = TransactWriteItem.builder()
            .put(Put.builder().tableName(tableName)
                .item(outbox)
                .conditionExpression("attribute_not_exists(PK)")
                .build())
            .build();

        client.transactWriteItems(
            TransactWriteItemsRequest.builder()
                .transactItems(List.of(orderPut, outboxPut))
                .clientRequestToken(commandId)
                .build()
        );
    }
}
~~~

`commandId` must comply with **`ClientRequestToken`** format/length rules (e.g., UUID string) and remain **unchanged** when retrying the same payload. DynamoDB `TransactWriteItems` provides token idempotency within a **bounded window** (per current docs: 10 minutes), not eternal deduplication. `OUTBOX#commandId` with a unique key and condition helps reconciliation once the window expires, though an outbox relay/reconciliation protocol is still needed for durable ordered publishing.

This snippet omits event lifecycles, authorization, sourceVersion, and full production keys; it demonstrates **two distinct-key items committing together in DynamoDB**. If **MongoDB** owns orders, the outbox belongs in **MongoDB's source transaction**, rather than shifting ownership to DynamoDB just because the SDK has `TransactWriteItems`.

### 17.2. `BatchWriteItem` Is Not a Transaction

`BatchWriteItem` bundles puts/deletes and can return `UnprocessedItems` requiring retries. It **does not** provide all-or-nothing atomicity like `TransactWriteItems`, nor per-item conditional CAS primitives. Bulk writes never replace transactions or workflows protecting business invariants.

## 18. Async Enhanced Client: Futures for Items, Publishers for Pages

When a Java API handles high concurrent I/O without tying up blocking threads, use `DynamoDbAsyncClient` with `DynamoDbEnhancedAsyncClient`.

~~~java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbAsyncClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbEnhancedAsyncClient;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbAsyncTable;
import software.amazon.awssdk.enhanced.dynamodb.TableSchema;

final class AsyncOrderTables implements AutoCloseable {
    private final DynamoDbAsyncClient lowLevel;
    private final DynamoDbAsyncTable<OrderItem> orders;

    AsyncOrderTables(Region region) {
        lowLevel = DynamoDbAsyncClient.builder()
            .region(region).build();

        var enhanced = DynamoDbEnhancedAsyncClient.builder()
            .dynamoDbClient(lowLevel).build();

        orders = enhanced.table(
            "OrdersRead",
            TableSchema.fromBean(OrderItem.class)
        );
    }

    DynamoDbAsyncTable<OrderItem> orders() {
        return orders;
    }

    @Override
    public void close() { lowLevel.close(); }
}
~~~

### 18.1. Async `GetItem` Returns `CompletableFuture`

~~~java
import java.util.concurrent.CompletableFuture;
import software.amazon.awssdk.enhanced.dynamodb.Key;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbAsyncTable;

final class AsyncOrderReader {
    private final DynamoDbAsyncTable<OrderItem> orders;

    AsyncOrderReader(DynamoDbAsyncTable<OrderItem> orders) {
        this.orders = orders;
    }

    CompletableFuture<OrderItem> get(
        String tenantId, String orderId
    ) {
        return orders.getItem(Key.builder()
            .partitionValue(
                "TENANT#" + tenantId + "#ORDER#" + orderId
            )
            .sortValue("META")
            .build());
    }
}
~~~

Errors complete the **future exceptionally**. Never call `join()` on an event-loop thread expecting non-blocking behavior; compose with `thenApply`, `thenCompose`, or reactive bridges with backpressure. When strong consistency is needed, configure the `getItem` request explicitly rather than assuming async implies strong.

### 18.2. Async `Query` Returns `PagePublisher`

~~~java
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbAsyncTable;
import software.amazon.awssdk.enhanced.dynamodb.model.PagePublisher;
import software.amazon.awssdk.enhanced.dynamodb.model.QueryConditional;

final class AsyncOrderPages {
    private final DynamoDbAsyncTable<OrderItem> orders;

    AsyncOrderPages(DynamoDbAsyncTable<OrderItem> orders) {
        this.orders = orders;
    }

    PagePublisher<OrderItem> byPartition(String pk) {
        return orders.query(r -> r
            .queryConditional(QueryConditional.keyEqualTo(k ->
                k.partitionValue(pk)))
            .limit(20));
    }
}
~~~

`PagePublisher<T>` is a **publisher of pages**, not `CompletableFuture<List<T>>`. Subscribers receive pages by demand, yet iterating pages still does not create an immutable table snapshot and **does not cap total rows** solely from request `limit`. Enforce page/row budgets, deadlines, memory bounds, and concurrency at the adapter.

### 18.3. Async Does Not Lower DynamoDB Cost

An async client can fire thousands of requests using very few threads. Enforce in-flight limits, per-tenant/use-case quotas, SDK retry budgets, HTTP/client timeouts, and metrics. Queries/Scans reading up to 1 MiB per page across hundreds of partitions still consume full capacity even when no Java thread blocks.

## 19. Pagination: `LastEvaluatedKey` Is a Cursor, Not an Offset

Each DynamoDB `Query`/`Scan` processes up to **1 MiB of data** in a single service page before filtering, or stops earlier at `Limit`. If more data remains, the response returns `LastEvaluatedKey` to pass as `ExclusiveStartKey` on the next request.

~~~mermaid
sequenceDiagram
    participant API as Java Reader
    participant DDB as DynamoDB
    API->>DDB: Query PK=C-71, Limit=20
    DDB-->>API: Page 1, LastEvaluatedKey=K1
    API->>DDB: Query same predicate, ExclusiveStartKey=K1
    DDB-->>API: Page 2, LastEvaluatedKey=K2
    API->>DDB: Query same predicate, ExclusiveStartKey=K2
    DDB-->>API: Page 3, no next key
~~~

### 19.1. Why Does Limit 20 Not Guarantee 20 Results?

If `FilterExpression` keeps only 2 out of 20 items, the response returns **2 items** while still carrying `LastEvaluatedKey`. Even **0 items** does not prove traversal ended if a next key remains. Conversely, without filters and with small items, limit usually bounds evaluated items, though a page can still cut off early on response size.

### 19.2. Using Cursors with Enhanced Client

~~~java
import java.util.Map;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.model.Page;
import software.amazon.awssdk.enhanced.dynamodb.model.QueryConditional;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

record OrderPage(
    java.util.List<OrderItem> items,
    Map<String, AttributeValue> nextKey
) {}

final class OrderPageReader {
    private final DynamoDbTable<OrderItem> table;

    OrderPageReader(DynamoDbTable<OrderItem> table) {
        this.table = table;
    }

    OrderPage readOnePage(
        String partitionKey,
        Map<String, AttributeValue> startKey,
        int maxEvaluated
    ) {
        if (maxEvaluated < 1 || maxEvaluated > 100) {
            throw new IllegalArgumentException("Bad page size");
        }

        var pages = table.query(r -> {
            r.queryConditional(QueryConditional.keyEqualTo(k ->
                k.partitionValue(partitionKey)));
            r.limit(maxEvaluated);
            if (startKey != null && !startKey.isEmpty()) {
                r.exclusiveStartKey(startKey);
            }
        });

        for (Page<OrderItem> page : pages) {
            return new OrderPage(
                java.util.List.copyOf(page.items()),
                page.lastEvaluatedKey()
            );
        }
        return new OrderPage(java.util.List.of(), Map.of());
    }
}
~~~

**This snippet fetches exactly one page** by returning immediately on the first iterator element instead of auto-fetching all pages. In HTTP APIs, never expose raw `AttributeValue` maps/cursors to untrusted callers; issue **signed/opaque continuation tokens** bound to table/index/query/tenant/permissions with expiration. Next-page requests must keep **the exact query shape**; never pass GSI A's `LastEvaluatedKey` to the base table or tenant B.

### 19.3. Pagination Is Not a Fixed Snapshot

Between pages, items can be added, updated, or deleted; a cursor never freezes the result set. When business reports need point-in-time snapshots, build dedicated watermark/snapshot keys or export pipelines instead of assuming pages 1 and 2 belong to one transactional read.

## 20. Strong Reads, GSIs, Global Tables, and Freshness

| Scope | Selectable Consistency | Warning |
|---|---|---|
| Base table `GetItem`/`Query`/`Scan` | Eventual default; optional strong | Strong costs more, not a cross-item transaction |
| LSI | Eventual or strong | Shares index/local capacity constraints |
| GSI | **Eventual only** | Never set `consistentRead(true)` on a GSI |
| DynamoDB Streams | Eventual | Not a client transactional read-after-write API |
| Global Tables MREC | Cross-Region replication **eventual**, last-writer-wins conflicts | Local optimistic locking is not global CAS |
| Global Tables MRSC where supported | Offers cross-Region strong consistency with dedicated limits/topologies | Never assume all global tables use MRSC |

**Important:** modern DynamoDB docs distinguish **MREC** and **MRSC** for Global Tables. Never blanket-state "all global tables are eventual" or "every region reads strongly" without checking the deployed mode, Regions, and configuration.

### 20.1. Does an Empty GSI Query Mean the Customer Has No Orders?

Not necessarily: an item just written to the base table may not appear in the GSI yet. An API reading customer state "immediately after order creation" needs a clear policy: read the base item if orderId is known, display pending while the index catches up, or document eventual consistency. `@DynamoDbBean` cannot alter replication or index freshness.

## 21. TTL, Item Size, and Nested Data

DynamoDB supports TTL based on a **table-configured Number attribute holding Unix epoch seconds**. Marking an item "expired" **does not delete it at that exact instant**; TTL deletion runs asynchronously. APIs must check expiration directly in Java/domain code when expired data must be rejected immediately.

~~~java
import java.time.Instant;

long expireAt = Instant.now().plusSeconds(3600).getEpochSecond();
// Pass expireAt into the Long-typed TTL mapped attribute.
~~~

Never store epoch **milliseconds** in a TTL seconds field. When expiring cache summaries with TTL, account for cache role, lingering pre-deletion items, and eventual deletion across GSIs/Streams.

DynamoDB enforces a **400 KiB limit per item**, so never embed unbounded binaries, documents, or timelines inside one item. A POJO holding a growing `List<LineItem>` can still exceed 400 KiB even if the mapper serializes it. For large payloads, store blobs in S3 with references or split entities/read models by access pattern with matching security and consistency.

## 22. AWS SDK Error Handling: Separating Conditions, Throttling, and Unknown Outcomes

AWS SDK 2.x distinguishes **service exceptions** and **client-side exceptions**. When mappers, network, or DynamoDB fail, never catch all `RuntimeException`s and return `null` as though the item did not exist.

| Scenario | Typical Signal | Interpretation |
|---|---|---|
| `GetItem` with valid key, no item | `null` (Enhanced) or empty item (low-level) | Truly absent on chosen read path/consistency |
| Conditional write unmet | `ConditionalCheckFailedException` | Conflict/stale/missing depending on condition; do not retry identically |
| Request throttled | `ProvisionedThroughputExceededException`/`ThrottlingException` or matching service error | Capacity/quota/hot partition; bounded backoff |
| Missing table/index or wrong Region | `ResourceNotFoundException` | Config/rollout bug, not "order 404" |
| Invalid key/expression/type/size | `ValidationException` or DynamoDB service error | Programming/schema/data bug |
| Transaction canceled | `TransactionCanceledException`, cancellation reasons when available | Classify conflict/capacity/validation |
| DNS, TLS, connect timeout, closed client | `SdkClientException` and cause | Client/network failure; writes may have unknown outcome |
| Future completed exceptionally | `CompletionException` / `ExecutionException` wrapper | Unwrap `getCause()` before mapping |
| Item read but converter failed | Mapping/codec exception | Schema drift/invalid stored data, not a cache miss |

### 22.1. Minimal Classifier Layer

~~~java
import software.amazon.awssdk.core.exception.SdkClientException;
import software.amazon.awssdk.services.dynamodb.model
    .ConditionalCheckFailedException;
import software.amazon.awssdk.services.dynamodb.model.DynamoDbException;

final class DynamoErrors {
    enum Kind {
        CONDITION_NOT_MET,
        RETRYABLE_SERVICE_FAILURE,
        UNKNOWN_OUTCOME_OR_CLIENT_FAILURE
    }

    static Kind classify(RuntimeException failure) {
        if (failure instanceof ConditionalCheckFailedException) {
            return Kind.CONDITION_NOT_MET;
        }
        if (failure instanceof DynamoDbException serviceFailure) {
            if (serviceFailure.isThrottlingException() ||
                serviceFailure.statusCode() >= 500) {
                return Kind.RETRYABLE_SERVICE_FAILURE;
            }
        }
        if (failure instanceof SdkClientException) {
            return Kind.UNKNOWN_OUTCOME_OR_CLIENT_FAILURE;
        }
        throw failure; // Other mapping/validation bugs, never mask.
    }
}
~~~

This sample illustrates **error categories** only, not a complete production error taxonomy. In real code, `SdkClientException` can occur **before sending** or **after the request was sent**: not every client error is an unknown commit, yet **without proof it was never sent**, writes may have to be treated as unknown outcome. In async code, unwrap `CompletionException` before classifying and keep sanitized request/trace metadata.

### 22.2. Never Collapse ConditionFailed into One Fixed Code

Suppose new event `v8` updated the item, while the first call's response dropped. Retrying v8 can receive `ConditionalCheckFailedException` because the item **is already at v8**. That is not necessarily a business failure. Adapters should inspect **sourceVersion + eventId/commandId + payload contract** to confirm whether our own command applied or another writer won.

## 23. Retries, Idempotency, and Post-Write Timeouts

~~~mermaid
sequenceDiagram
    participant A as Java caller
    participant D as DynamoDB
    A->>D: UpdateItem if sourceVersion < 8
    D->>D: Commit status=PAID, sourceVersion=8
    D--xA: ACK lost / timeout
    Note over A: UNKNOWN_OUTCOME
    A->>D: Retry same v8
    D-->>A: ConditionalCheckFailed
    Note over A: Must read/reconcile, do not assume another writer won
~~~

Some commands have **idempotent effects** when repeated (such as setting the same value at the same key, with TTL/version/concurrency caveats); others like incrementing counters, minting new event IDs, charging payments, or emitting external side effects are **not idempotent**.

### 23.1. Retry Matrix

| Operation | Safe to Retry Blindly? | Reason |
|---|---|---|
| `GetItem` / key query | Bounded retry on transient errors | No write side effects, though costs deadline/capacity |
| `PutItem` create-if-absent with stable key | Reconcile or conditionally retry | First attempt may have succeeded so retry gets condition failed |
| `UpdateItem` with expected sourceVersion | Never retry indefinitely | Prior attempt may have applied, making condition false now |
| `ADD counter` | No when exact count matters | Retries can double-increment |
| `TransactWriteItems` with `ClientRequestToken`/payload | SDK/service supports idempotency within window | Beyond window needs receipt/domain protection |
| Batch write unprocessed items | Retry **only `UnprocessedItems`** with backoff | Batch is not all-or-nothing |
| DynamoDB Streams projection consumer | Needs eventId/record key and dedup | Events can redeliver or arrive late |

### 23.2. Rules for One Business Command

1. Generate **commandId/eventId** prior to the first call and keep it constant across retries.
2. Keep business identity and item keys **immutable** across retries.
3. Protect side effects using server-side conditions, receipts, or transactions.
4. When outcome is unknown, check the source/receipt before deciding to recreate.
5. Enforce **deadlines, max attempts, exponential backoff + jitter**, avoiding overloading throttled downstreams.
6. Any 5xx/connection-timeout retry policy must distinguish **reads** from **writes**.

The SDK has built-in standard/adaptive retry strategies that automatically retry eligible errors. Applications must check **how many times the driver already retries** before wrapping another retry loop at the service layer; stacked retry layers trigger retry storms and spike WCU/RCU.

## 24. Choosing Mapping APIs by Data Shape and Change Workflow

| Scenario | Recommended Mapping | Avoid as Default |
|---|---|---|
| Stable Order read model schema | `@DynamoDbBean` + `DynamoDbTable<OrderItem>` | `Map<String,Object>` with manual casts everywhere |
| Domain requiring immutable snapshots | `@DynamoDbImmutable` or domain record + persistence mapper | Sharing mutable beans across threads |
| Legacy models disallowing annotations | `StaticTableSchema` | Forcing domain rewrites just for reflection |
| Flexible fields or JSON documents | `EnhancedDocument`/`DocumentTableSchema` or low-level | JavaBean with dozens of untyped fields |
| Complex write/update conditions | Low-level `DynamoDbClient.updateItem` or conditional enhanced request | Read-then-write lacking server-side CAS |
| Async event ingestion | `DynamoDbEnhancedAsyncClient` with bounded concurrency | `join()` on WebFlux event loops |
| Polyglot service integration | Public attribute names, converters, versions, and schemas | Private Java serialization lacking cross-language contract |
| Queries by customer and time | Proper GSI or denormalized key pattern | Full-table Scan with filters |
| Many optional/nested attributes | Schema with presence strategy and explicit `IgnoreNullsMode` | Default `updateItem(new SparseBean)` |
| Multi-item atomic writes in DynamoDB | `TransactWriteItems`/enhanced transactions | `BatchWriteItem` pretending to be transactional |

### 24.1. `EnhancedDocument` for Flexible Schemas

`EnhancedDocument` paired with `DocumentTableSchema` lets the Enhanced API work with items whose attributes **do not fit a fixed JavaBean**. It suits variable payloads or JSON-like documents. Still:

- You must explicitly define the **primary/index key schema**.
- 400 KiB item limits, partition hotspots, and index costs still apply.
- It does not automatically validate business schemas, PII, enums, or payloads.
- Query rules remain standard DynamoDB rules—it does not become MongoDB's aggregation engine.

When domain shapes are actually stable, typed beans or immutable mappings catch errors earlier in Java and clarify migrations.

### 24.2. Keep DynamoDB Schemas Out of Domain Models

An application-layer `OrderCommandPort` or read port can return:

~~~java
record OrderSummary(
    String orderId,
    String status,
    long sourceVersion
) {}

interface OrderReadPort {
    java.util.Optional<OrderSummary> getSummary(
        String tenantId, String orderId
    );
}
~~~

Infrastructure adapters use `DynamoDbTable<OrderItem>`, mapping `PK`/`SK`/GSI projections into `OrderSummary`; domain/application code stays decoupled from `AttributeValue`, `QueryConditional`, and `ConditionalCheckFailedException`. A separate write port can expose `APPLIED`, `CONFLICT`, `STALE_EVENT`, and `UNKNOWN_OUTCOME` with clear error mapping.

## 25. IAM, Regions, Local Testing, and Secrets

### 25.1. Least-Privilege IAM Scoped to Exact Tables/Indexes

Grant only required actions, such as `dynamodb:GetItem`/`Query` for readers, `PutItem`/`UpdateItem` for writers, and needed GSI or transaction permissions. **Never grant `dynamodb:*` across all tables** just to get a demo running. Use IAM policy conditions/leading keys alongside Java-layer multi-tenant authorization where appropriate.

Production credentials should come from **IAM roles/temporary credentials** (ECS/EKS/EC2/Lambda per runtime) rather than hardcoded keys. The SDK uses HTTPS/TLS to AWS; never disable certificate validation. Never log full request bodies holding customer data, access keys, tokens, or PII.

### 25.2. DynamoDB Local for Integration Tests

When using **DynamoDB Local** or a compatible test endpoint, override the endpoint:

~~~java
import java.net.URI;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

// Strictly for local integration tests/sandboxes:
try (DynamoDbClient local = DynamoDbClient.builder()
    .endpointOverride(URI.create("http://localhost:8000"))
    .region(Region.US_EAST_1)
    .credentialsProvider(StaticCredentialsProvider.create(
        AwsBasicCredentials.create("dummy", "dummy")))
    .build()) {
    // Create test tables and verify CRUD/mapping here.
}
~~~

**Never put dummy credentials, local HTTP endpoints, or test `endpointOverride` settings into production configs.** DynamoDB Local speeds up functional checks, yet **never replaces real AWS testing** for IAM, real throttling, billing/capacity, Global Tables, GSI propagation timings, Streams, and infrastructure permissions.

### 25.3. Deploy Physical Tables and Indexes Before Code

`TableSchema.fromBean` knows only the **Java mapping structure**, not whether the table exists. Use IaC (CloudFormation/CDK/Terraform per workflow) to provision base keys, GSIs, TTL, capacity modes, encryption, alarms, and backups/restores. Deploying code with a new GSI annotation before the physical index exists and becomes ACTIVE breaks queries or misses data.

## 26. Capacity, Hot Partitions, and Cost of Typed Mappings

Typed mapping **does not alter DynamoDB throughput or partitioning laws**. An API using `DynamoDbEnhancedClient` with clean JavaBeans can still incur huge bills if Queries lack sort-key bounds, over-filter, Scan, or hammer one hot partition key.

### 26.1. Cost Drivers

- **Reads:** RCU by item size read, consistency, and service rules; post-read filters never become cheap like key lookups.
- **Writes:** WCU by item size, transaction mode, and updated indexes/streams.
- **GSIs:** store projected data copies, adding write amplification, capacity, and independent lag.
- **TTL/Streams:** lifecycle and downstream processing carry operational cost.
- **Async concurrency:** reduces blocked threads, yet can **spike request rates** and trigger throttling without admission control.
- **Large payloads:** hurt latency, item limits, and network bytes.

### 26.2. Suggested Query Budget

~~~text
Endpoint: GET /customers/{customerId}/orders?limit=20
Access path: GSI gsi1 on GSI1PK / GSI1SK
Tenant predicate: in GSI1PK
Sort: GSI1SK descending (scanIndexForward=false)
Page size: bounded, with cursor
Consistency: eventual (GSI only)
Maximum evaluated items/pages per request: explicit
Timeout + retries: bounded by HTTP deadline
No Scan in hot path
Metrics: consumed capacity, p95/p99, throttling, next-key rate
~~~

These are **targets to configure and measure**, not pre-run benchmark results. If a customer has hundreds of thousands of orders, `Query` on `GSI1PK` still needs pagination and item-size budgets; never materialize all pages with `stream().flatMap(...).toList()` on every request.

### 26.3. Hot Keys and GSI Hotspots

An extremely active customer, skewed tenant workload, or a single GSI partition key collecting all daily events can trigger a **hot partition**. Consider controlled key bucketing/sharding if workload demands it and accept read fan-out. Measure p95/p99 per query shape, throttled requests, consumed capacity, GSI lag, and shard skew instead of merely adding HTTP worker threads.

## 27. Testing Real Mappings and Failures, Not Just Java Mocks

Mocking `DynamoDbTable<OrderItem>` verifies Java calls `getItem`, yet **never verifies** converters, key annotations, condition expressions, or real GSIs. Pair integration tests on DynamoDB Local/test endpoints for functional flows with controlled AWS sandbox tests for cloud-specific behavior.

### 27.1. JUnit Example with Optimistic Locking

~~~java
import java.util.UUID;
import org.junit.jupiter.api.Test;
import software.amazon.awssdk.enhanced.dynamodb.DynamoDbTable;
import software.amazon.awssdk.enhanced.dynamodb.Key;
import software.amazon.awssdk.services.dynamodb.model
    .ConditionalCheckFailedException;

import static org.junit.jupiter.api.Assertions.*;

class DynamoOrderOptimisticLockingIT {
    private DynamoDbTable<OrderItem> table; // Injected from fixture.

    @Test
    void staleBeanCannotOverwriteNewerUpdate() {
        String pk = "TEST#ORDER#" + UUID.randomUUID();
        Key key = Key.builder()
            .partitionValue(pk).sortValue("META").build();

        try {
            OrderItem created = new OrderItem();
            created.setPk(pk);
            created.setSk("META");
            created.setStatus("PENDING");
            created.setSourceVersion(1L);
            table.putItem(created);

            OrderItem a = table.getItem(key);
            OrderItem b = table.getItem(key);
            assertNotNull(a);
            assertNotNull(b);

            a.setStatus("PAID");
            table.updateItem(a);

            b.setStatus("CANCELLED");
            assertThrows(
                ConditionalCheckFailedException.class,
                () -> table.updateItem(b)
            );

            assertEquals("PAID", table.getItem(key).getStatus());
        } finally {
            table.deleteItem(key);
        }
    }
}
~~~

**This is an unexecuted test skeleton**: you must provision a composite-PK table, mapper, and compatible `VersionedRecordExtension`, plus isolated test items/Regions, teardown, and fixtures. This test shows **a stale snapshot getting rejected**, yet does not prove the service rejects event v7 arriving after v8. Source-version checks and conditional `UpdateItem` races need dedicated tests.

Note `table.deleteItem(key)` in `finally` is solely fixture cleanup, **not the recommended revision-guarded deletion pattern for production**.

### 27.2. Testing Null Attributes and Nested Updates

To prevent accidental data loss:

1. Insert a complete item with `status`, `createdAt`, and `customerNote`.
2. Build a sparse bean containing only `PK`, `SK`, and `status`.
3. Run default `updateItem` in a sandbox and observe how null attributes behave under actual semantics.
4. Recreate data, test `ignoreNullsMode(SCALAR_ONLY)`, and verify omitted attributes stay intact.
5. On a non-existent nested map, test `SCALAR_ONLY` to observe the failure, then initialize the map with `MAPS_ONLY` where appropriate.
6. Test explicit `NULL` vs missing attributes; verify whether the mapper preserves the difference.

**Never run destructive tests on production.** Any change to `IgnoreNullsMode` can dramatically alter existing records.

### 27.3. Minimum Test Matrix

| Test Case | What Must Be Proven |
|---|---|
| `TableSchema.fromBean` with OrderItem | PK/SK map to `PK`/`SK`, not `pk`/`sk` |
| GSI annotations | Match `GSI1PK`/`GSI1SK` and index name `gsi1` |
| Immutable mapping | Builder hydrates fields with accurate types |
| Static schema | Distinguishes incomplete demo schema from full production schema |
| `Instant`/`BigDecimal` converters | Round-trip cleanly regardless of JVM timezone |
| Custom enum converter | Unknown/newer enum values classify cleanly |
| Low-level `N` vs `S` | No mixing Number and String |
| `GetItem` missing item | Not mistaken for network failure |
| Second create-if-absent | Throws `ConditionalCheckFailedException` |
| 2 snapshots sharing recordVersion | Stale snapshot cannot overwrite |
| Raw update bypassing recordVersion | Demonstrates risk of breaking mapper version contract |
| Event v8 then v7 | Conditional sourceVersion guard prevents regression |
| Unconditional delete | Confirms version annotation does not guard deletes |
| Conditional delete | Rejects stale revision |
| Sparse bean DEFAULT vs SCALAR_ONLY | No accidental data loss |
| New nested map with SCALAR_ONLY | Classifies document path error |
| Query base key vs Scan | Queries target partition; Scan carries different cost |
| GSI query right after base write | Does not assume strong reads / handles lag |
| Filtered pagination yielding 0 items + next key | Does not treat empty page as end |
| Async `getItem` and `query` | Future vs PagePublisher semantics |
| Two-item transaction | All-or-nothing, condition conflicts roll back |
| Transaction with same ClientRequestToken | Retries inside idempotency window avoid double effect |
| Timeout after possible commit | Reconciliation handles outcome cleanly |
| DynamoDB Local vs AWS sandbox | Local limits vs cloud-specific behavior understood |

### 27.4. Load and Cost Tests Require Representative Data

Never test 10 items and conclude hot partitions are harmless or GSIs are always fast. Build representative query mixes, item sizes, tenant skew, and pagination depths; monitor:

- `SuccessfulRequestLatency`, end-to-end HTTP p95/p99.
- `ConsumedReadCapacityUnits` / `ConsumedWriteCapacityUnits` or equivalents.
- `ThrottledRequests`, system errors, SDK retry attempts.
- GSI read latency and post-write lag/missing visibility.
- Pages/item bytes processed per request.
- Connection pool waits, JVM heap, and in-flight async operations.

Exact metric names depend on CloudWatch/SDK metrics and exporter configs. Never put raw orderId/customerId/PII in metric labels; use correlation IDs and redaction in logs.

## 28. Hands-on Exercise: Choosing a Mapper for Order Service

**Context:** A Java service manages orders in MongoDB, uses Redis as a short-lived cache, Cassandra for timelines, and Neo4j for graphs. A new feature stores a customer-facing order read model in DynamoDB; it consumes outbox events and must tolerate **at-least-once delivery**. Some APIs read by orderId; others list a customer's 20 newest orders.

### Task A — Choosing SDK and Dependencies

1. Explain differences among `DynamoDbClient`, `DynamoDbAsyncClient`, and the two Enhanced clients.
2. Write Gradle dependencies using the AWS SDK BOM; explain why SDK v1 `DynamoDBMapper` must not be blindly mixed with v2.
3. Design a singleton client using Region and default credentials provider chain; never hardcode access keys.
4. When does a raw migration tool suit `AttributeValue` better than a fixed JavaBean?

### Task B — Mapping `OrderItem`

Given:

~~~json
{
  "PK": "TENANT#T-01#ORDER#O-42",
  "SK": "META",
  "status": "PAID",
  "sourceVersion": 8,
  "GSI1PK": "TENANT#T-01#CUSTOMER#C-71",
  "GSI1SK": "CREATED#2026-11-29T09:00:00Z#ORDER#O-42"
}
~~~

**Requirements:**

- Write `@DynamoDbBean` with accurate primary key and GSI annotations.
- Write `TableSchema.fromBean` and `DynamoDbTable<OrderItem>`.
- Build a `@DynamoDbImmutable` class with a builder for a simple snapshot; explain why `fromBean` cannot be used identically.
- Explain how `sourceVersion` and `recordVersion` differ in meaning.

### Task C — Query and GSI

1. Write `GetItem` by `PK+SK`.
2. Write `Query` on `gsi1` for customer C-71 with `scanIndexForward(false)` and `limit(20)`.
3. When the GSI returns 0 rows right after a new order lands on the base table, can you return a definitive 404?
4. Why does `FilterExpression customerId=?` on `Scan` not replace a GSI?
5. Design a continuation token across pages; how must it bind permissions, tenant, and query shape?

### Task D — Nulls and Data Types

An item holds `customerNote`; PATCH sends only status. When mapping a fresh bean without setting `customerNote`, what does `updateItem` do under default mode? Pick `IgnoreNullsMode.SCALAR_ONLY` or `MAPS_ONLY` and explain missing nested parent maps.

For enum `OrderState`, write an `AttributeConverter` storing DynamoDB `S`. If the server returns `RETURNED` unknown to the Java enum, what must the adapter do instead of defaulting to PENDING?

### Task E — Concurrency and Replay

Two consumers receive `OrderPaid v8` concurrently. One sends the write; DynamoDB commits, yet the ACK drops. The other tries to write v8; later, stale event v7 arrives late.

**Requirements:**

1. Write `UpdateItem` with `attribute_exists(PK)` and `sourceVersion < :incoming`.
2. Distinguish `ConditionalCheckFailedException` from a request timeout.
3. Describe using eventId/receipts to distinguish "already applied this exact event" from "stale event superseded".
4. Explain why `@DynamoDbVersionAttribute` alone does not stop v7 from overwriting v8 once a writer loads the latest revision.

### Task F — Transactions, Async, and Monitoring

- Write `TransactWriteItems` inserting two distinct-key items: order and outbox receipt.
- Explain `ClientRequestToken` and its bounded idempotency time window.
- Compare `BatchWriteItem` with transactions.
- Write async `getItem` returning `CompletableFuture<OrderItem>` and async query returning `PagePublisher<OrderItem>`.
- Propose concurrency budgets, p99/RCU/WCU/GSI lag metrics, and throttling handling avoiding retry storms.

### Task G — Selecting Mapper by Domain Policy

Choose one of **mutable bean**, **immutable class**, **static schema**, **EnhancedDocument**, or **low-level** for:

- A profile with many optional fields and frequently evolving schema.
- A ledger event needing typed, immutable ID and payload.
- A simple read model with PK/SK/GSI read by multiple Java APIs.
- A migration tool converting `String→Number` attribute types.
- An UPDATE endpoint requiring condition expressions, partial fields, and a sourceVersion guard.

Explain pros/cons **per operation** instead of picking one tool for every case.

### Reference Solutions

- **A:** SDK v2 + BOM, shared client, role/credentials chain; Enhanced for clear schemas, low-level for dynamic payloads and tight control.
- **B:** `PK/SK` are physical attributes so getter mappings must match; GSI annotations do not create indexes; source version differs from internal record version.
- **C:** Key/GSI Query over Scan; `LastEvaluatedKey` for pagination; GSIs are eventual-only so never treat stale empty results as 404 when strong freshness is needed.
- **D:** Default update can remove null mapped attributes; `SCALAR_ONLY` ignores null scalars; new nested maps have caveats. Unknown enums must fail/follow migration policy rather than falling back to PENDING.
- **E:** Server-side conditional writes and event receipts; post-timeout condition failures can reflect the first attempt succeeding; never regress sourceVersion.
- **F:** DynamoDB transactions are atomic within the same account/Region; `BatchWriteItem` is not whole-batch atomic; async uses publishers and needs concurrency limits.
- **G:** Each mapping style fits specific scopes chosen by schema stability, update control, performance, and testability.

## 29. Pre-Production Checklist for DynamoDB Java Adapters

1. **Ownership:** Is DynamoDB authoritative or a projection from MongoDB/another service?
2. **SDK:** Using AWS SDK for Java 2.x with aligned BOM, not legacy v1 `DynamoDBMapper`?
3. **Client lifecycle:** Are `DynamoDbClient`/`DynamoDbAsyncClient` shared singletons closed cleanly on shutdown?
4. **Region/credentials:** Explicit Region, default provider chain/IAM roles, no hardcoded secrets?
5. **Access patterns:** Documented list of GetItem/Query/Scan/GSI calls and real traffic rates?
6. **Keys:** Stable base PK/SK and GSI attributes with tenant scope and hot-partition defenses?
7. **Infrastructure:** Physical AWS tables, indexes, TTL, and capacity modes provisioned before deploying mappers?
8. **Mapping:** Clear rationale for choosing bean, immutable, static schema, document, or low-level?
9. **Bean conventions:** Annotations on getters, no-arg constructor and setters present?
10. **Immutable conventions:** Matching builder/getters and `TableSchema.fromImmutableClass` verified?
11. **Static schema:** All attributes, GSI tags, and version tags explicitly declared without accidental omissions?
12. **Converters:** `Instant`, `BigDecimal`, and enum/domain converters round-trip cleanly and handle unknown values?
13. **Null semantics:** Partial updates tested with explicit `IgnoreNullsMode`/presence strategies?
14. **Put semantics:** Create/replace/upsert separated explicitly so stale snapshots never overwrite?
15. **Conditional writes:** Server-side CAS/source-version guards protecting invariants?
16. **Versions:** `recordVersion` never confused with `sourceVersion`; raw writers honor the same contract?
17. **Deletes:** Explicit condition applied when expectedVersion is required; never relying on version annotations for deletes?
18. **Transactions:** `TransactWriteItems` used for atomic multi-item DynamoDB writes, never calling batches transactional?
19. **Idempotency:** `commandId`/`eventId` immutable across retries, with durable receipts past token windows?
20. **Consistency:** Base strong option, GSI eventual, and real Global Tables MREC/MRSC mode understood?
21. **Pagination:** `LastEvaluatedKey`, pre-filter Limit, signed cursors, and max pages/bytes enforced?
22. **Async:** `CompletableFuture` vs `PagePublisher` understood, no `join()` in event loops, bounded concurrency?
23. **Capacity:** Measured RCU/WCU, item sizes, GSI projection/write amplification, and hot keys?
24. **TTL:** Stored as epoch seconds, deletion known to be async, business logic checks `expiredAt` when mandatory?
25. **Errors:** `NOT_FOUND`, condition-failed, validation, throttle, network timeout, and `UNKNOWN_OUTCOME` separated?
26. **Retries:** Bounded backoff/jitter/deadlines; never retrying non-idempotent side effects?
27. **IAM/security:** Least privilege, PII/log redaction, TLS, and tenant authorization?
28. **Testing:** Verified on both DynamoDB Local and AWS sandboxes for differing behaviors?
29. **Observability:** Tracking p95/p99, SDK retries, throttling, consumed capacity, GSI lag, and error taxonomy?
30. **Deployment:** Plans in place for schema/index rollout, migrations, backfills, reconciliation, and rollbacks?

## 30. Key Takeaways

**AWS SDK for Java 2.x offers two access tiers for DynamoDB:** low-level `DynamoDbClient`/`DynamoDbAsyncClient` operating on `AttributeValue` and expressions; and **Enhanced Client** mapping Java types via `TableSchema` and `DynamoDbTable<T>`, in both synchronous and asynchronous variants. **No single mapper fits all scenarios**: pick based on schema stability, required control, and data contracts.

For structured data, use **`@DynamoDbBean`**, **`@DynamoDbImmutable`**, or **`StaticTableSchema`** aligned with physical PK/SK/GSI definitions. For dynamic documents, pick `EnhancedDocument` or low-level. Always govern **null/update semantics**, converters, optimistic versions, and **server-side write conditions** to prevent lost updates or out-of-order events.

**Typed mapping cannot fix a broken data model or wrong consistency assumptions.** DynamoDB Queries perform efficiently only when targeting proper keys/indexes; GSIs can lag, pagination is not a snapshot, transactions stop at DynamoDB's boundary, and post-write timeouts never prove writes did not apply. In polyglot architectures, keep business invariants at the authoritative source, emit eventIds/sourceVersions via an outbox, and build idempotent, reconciled projections.

### Official References

- [AWS SDK for Java 2.x — Working with DynamoDB / choose client](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/examples-dynamodb.html)
- [AWS SDK for Java 2.x — DynamoDB Enhanced Client](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/dynamodb-enhanced-client.html)
- [AWS SDK for Java 2.x — Enhanced Client get started](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-getting-started.html)
- [AWS SDK for Java 2.x — Enhanced Client basics, null updates](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-use.html)
- [AWS SDK for Java 2.x — Immutable class mapping](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-use-immut.html)
- [AWS SDK for Java 2.x — Attribute conversion](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-adv-features-conversion.html)
- [AWS SDK for Java 2.x — Advanced nested bean/map updates](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-adv-features-nested.html)
- [AWS SDK for Java 2.x — VersionedRecordExtension and extensions](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-extensions.html)
- [AWS SDK for Java 2.x — Async Enhanced Client](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-async.html)
- [AWS SDK for Java 2.x — Query/scan pagination](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-use-multirecord.html)
- [AWS SDK for Java 2.x — Transaction operations](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-en-client-use-multiop-trans.html)
- [Amazon DynamoDB — Read consistency and Global Tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html)
- [Amazon DynamoDB — Transactions: how it works](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)
- [AWS SDK for Java 2.x — Mapping API changes from v1](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/ddb-mapping.html)
