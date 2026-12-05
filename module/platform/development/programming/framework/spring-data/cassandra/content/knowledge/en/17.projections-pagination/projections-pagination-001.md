# Interface Projections, DTOs, and Selecting Required Columns

When building an API with **Spring Data Cassandra**, a table may store a large amount of information while each screen only needs a small subset. An order list page may only need the timestamp, event type, and short description; only the detail page needs the full content. If every query reads the entire entity, the application easily suffers from **over-fetching**: fetching too many columns, transferring excessive data over the network, materializing large objects, and consuming unnecessary memory.

**Projection** is a way to represent **a specific view of data** rather than necessarily returning the entire entity. In Spring Data, two common approaches are **interface-based projections** and **DTO/class-based projections**. However, with **Apache Cassandra**, you need to separate two questions:

1. **What result type does Java need?** An interface projection, a record/DTO, or the full entity?
2. **Which columns does CQL actually read?** Does the `SELECT` statement have an explicit column list, or is it still `SELECT *`?

These two questions are related, yet **they are not identical**. An interface declaring only two getters is not enough to guarantee that the driver fetches only two columns. Whether Spring Data Cassandra optimizes the column list for a projection type depends on the projection kind, the repository method, any custom `@Query`, and the version in use.

This lesson belongs to the **Projections and Pagination** chapter. We will apply projections with repositories, `CassandraTemplate`, and CQL; examine the impact on partition keys, clustering columns, mapping, paging, consistency levels, and performance; and look at how to test so you know the application is **actually reading only the data it needs**.

> **Goal:** Design a query that fits the Cassandra data model, choose an interface or DTO suited to the use case, and verify the column list being read instead of looking solely at the repository's return type.

## 1. Why do we need projections?

Consider a system with an order events table. Each event has:

- Keys identifying the tenant, customer, time bucket, timestamp, and event ID.
- Small columns such as the event type and summary description.
- Larger columns such as detailed content, payload, or metadata.

An "Order History" screen might display only:

```text
25/11/2026 10:00    PAID       Order has been paid
25/11/2026 09:55    CREATED    Order created
25/11/2026 09:53    VALIDATED  Delivery address validated
```

This screen does not need a JSON payload that is tens of KB long. If the query always reads the payload, the service wastes bandwidth and processing effort.

Projections can help:

- **Clarify the return contract:** Clients only see the properties relevant to the use case.
- **Reduce the number of properties to materialize:** No need to construct the entire aggregate/full entity.
- **Reduce network/payload when CQL selects the right columns:** Especially useful if the table contains large columns.
- **Decouple the read model from the API DTO:** Avoid returning entities containing internal fields directly.
- **Work well with paging:** Each page contains less data when the query genuinely fetches only the required columns.

However, a projection **does not by itself reduce the number of partitions read**. A query filtering on a regular column without a valid access path remains expensive even if it only `SELECT`s two columns.

## 2. Three layers: table, CQL, and Java projection

```mermaid
flowchart LR
    A["Cassandra Table: many columns"]
    B["CQL SELECT: column selection"]
    C["Java Driver: Row/codec"]
    D["Spring Data mapping"]
    E["Full entity"]
    F["Interface projection"]
    G["DTO/record"]
    A --> B --> C --> D
    D --> E
    D --> F
    D --> G
```

There are different kinds of "narrowing":

| Kind of narrowing | Where does it happen? | What does it help with? | What needs verification? |
| --- | --- | --- | --- |
| **Selecting fewer columns in `SELECT`** | Cassandra/CQL/driver | Reduces data returned from the database, especially large columns | Actual CQL, column list, response size |
| **Projection exposing only a few properties** | Spring Data/Java | Simplifies the API, reduces data visible to the caller | Type mapping and generated getters |
| **Dedicated DTO for the frontend** | Service/API boundary | Controls JSON, validation, security | Did it accidentally load the full entity before building the DTO? |

For example:

```java
OrderEvent entity = repository.findById(key).orElseThrow();

EventCard dto = new EventCard(
    entity.getKey().getEventTime(),
    entity.getKey().getEventId(),
    entity.getEventType(),
    entity.getSummary()
);
```

This is **converting an entity into a DTO in Java**, but the preceding query **may have loaded all columns** of the entity. It is useful for the API contract, yet it **does not necessarily** save Cassandra payload. When optimizing performance, you should push column selection down into the `SELECT` statement if the API/framework allows it.

## 3. A sample table designed around the query

Requirement: "Display the latest events for a customer in a given month, and load more when the user scrolls down."

A table serving this exact read path:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.order_events_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    bucket_month text,
    event_time timestamp,
    event_id uuid,
    order_id uuid,
    event_type text,
    summary text,
    detail_text text,
    payload blob,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

Illustrative schema; keyspace `commerce_ks` is assumed to have been created via migration with an appropriate replication strategy and RF for the environment. Do not treat lesson DDL as operations to run automatically in production.

**Column roles:**

| Group | Columns | Purpose |
| --- | --- | --- |
| Partition key | `tenant_id`, `customer_id`, `bucket_month` | Locates the group of events for a customer in a month |
| Clustering key | `event_time`, `event_id` | Orders rows within the partition and distinguishes events with the same timestamp |
| Small regular columns | `order_id`, `event_type`, `summary` | Data needed for the list view |
| Large regular columns | `detail_text`, `payload` | Data needed only for the detail screen |

Reading the list with **only the required columns**:

```sql
SELECT tenant_id, customer_id, bucket_month,
       event_time, event_id,
       order_id, event_type, summary
FROM commerce_ks.order_events_by_customer_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND customer_id = 22222222-2222-2222-2222-222222222222
  AND bucket_month = '2026-11'
LIMIT 25;
```

Compared to `SELECT *`, this query **does not request** `detail_text` and `payload`. The primary key columns are still selected so that full identifiers are available and key mapping is supported if needed.

**Important:** `LIMIT 25` caps **the total results of this query**. It fits a one-shot fetch of the top 25, but **does not itself create a mechanism to load the second page of the full history**. For multi-page pagination, you need to use page size/paging state or a properly designed cursor, and avoid capping the entire result set at 25 if you need to read beyond 25 rows.

### Query projections do not change the partition key

A statement such as:

```sql
-- Not an efficient access path for the sample table:
SELECT event_time, event_type, summary
FROM commerce_ks.order_events_by_customer_month
WHERE event_type = 'PAID';
```

still does not match the designed partition key. Selecting fewer columns does not turn `event_type` into a partition key and does not give Cassandra a free cluster-wide index.

If the product frequently needs "all PAID events by day", you must consider **another read-model table**, an index suited to the workload, or a search/analytics solution. Do not try to fix a bad query design by changing the Java return type from an entity to a projection.

## 4. Full entity as a baseline for comparison

Suppose Spring Data Cassandra maps the table to `OrderEvent`.

### Primary key class

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class OrderEventKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "customer_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "bucket_month",
        ordinal = 2,
        type = PrimaryKeyType.PARTITIONED
    )
    private String bucketMonth;

    @PrimaryKeyColumn(
        name = "event_time",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant eventTime;

    @PrimaryKeyColumn(
        name = "event_id",
        ordinal = 4,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private UUID eventId;

    // Constructor, getters/setters, equals, and hashCode per project conventions.
}
```

### Entity

```java
import java.nio.ByteBuffer;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("order_events_by_customer_month")
public class OrderEvent {

    @PrimaryKey
    private OrderEventKey key;

    @Column("order_id")
    private UUID orderId;

    @Column("event_type")
    private String eventType;

    @Column("summary")
    private String summary;

    @Column("detail_text")
    private String detailText;

    @Column("payload")
    private ByteBuffer payload;

    // Constructors and accessors suitable for Spring Data Cassandra.
}
```

This is an abbreviated metadata example, not a complete class to copy and compile directly. When implementing, complete the constructors, accessors, and `equals/hashCode` for the key, and verify CQL/Java Driver types and mapping settings against your actual Spring Data version.

With the full entity, a read operation typically aims to populate all persistent properties of the entity. When only a small list is needed, we want to return a **leaner** object and, when feasible, request only the relevant columns in CQL.

## 5. What is an interface-based projection?

**Interface-based projection** declares the getters that callers are allowed to use. Spring Data creates an object/proxy that provides those values based on the mapped data.

Example using regular properties of the entity:

```java
import java.util.UUID;

public interface OrderEventCardView {

    UUID getOrderId();

    String getEventType();

    String getSummary();
}
```

Conceptually, this is a **closed projection**: its getters directly reference properties that exist on the `OrderEvent` entity. The client only needs the card view instead of the entity containing `detailText` and `payload`.

A repository declares a method with the projection return type, following the common Spring Data API style:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderEventRepository
        extends CassandraRepository<OrderEvent, OrderEventKey> {

    List<OrderEventCardView>
        findByKey_TenantIdAndKey_CustomerIdAndKey_BucketMonth(
            UUID tenantId,
            UUID customerId,
            String bucketMonth
        );
}
```

The derived query name uses the Java property paths `key.tenantId`, `key.customerId`, and `key.bucketMonth`. The `_` clarifies traversal through the `key` property. For frequent read paths, you must inspect the generated CQL and choose an appropriate row limit or page size.

**Version note:** Spring Data Cassandra supports projections within the limits of the datastore module and specific release. Do not assume every variant of derived queries, dynamic projections, nested projections, or interface proxies works identically to Spring Data JPA. This example is a pattern to verify with an integration test on the version you are using.

### Does a closed projection automatically exclude columns from SELECT?

**You must not conclude this from the interface alone.** Depending on the query method and execution path, the framework may:

- Construct a broader entity/data source and let the interface proxy expose a subset of properties.
- Optimize column selection according to the closed projection's property list if the datastore and projection type support it.
- Keep the exact column list of an explicitly declared `@Query`, which is decided by the developer.

Therefore, **fewer getters do not guarantee fewer bytes transferred from Cassandra**. Verify the actual statement and compare payload/latency before claiming a performance optimization.

### Should interface projections be used for writes?

Usually **no**. This projection represents a **read view**, not a substitute entity with a complete primary key and update semantics. Do not pass an interface proxy to `save` expecting Cassandra to figure out which subset of columns to update. Updates require an entity, `Update`, a prepared statement, or a dedicated API with clear semantics.

## 6. Nested interface projections and composite primary keys

In our sample table, `eventTime` and `eventId` reside inside the `key` property rather than directly at the root of the entity. To expose the timestamp, you can define a nested projection:

```java
import java.time.Instant;
import java.util.UUID;

public interface OrderEventWithKeyView {

    KeyView getKey();

    UUID getOrderId();

    String getEventType();

    String getSummary();

    interface KeyView {
        Instant getEventTime();
        UUID getEventId();
    }
}
```

Using it in a service:

```java
OrderEventWithKeyView view = ...;

Instant time = view.getKey().getEventTime();
UUID eventId = view.getKey().getEventId();
```

The chained calls `getKey().getEventTime()` here describe a **nested Java property**, not CQL column selection syntax `key.eventTime`. In reality, the Cassandra columns remain `event_time`, `event_id`, and the other key columns.

**Caution:** A nested projection may require the framework to materialize the full `OrderEventKey` object. Do not assume that selecting only `event_time` and `event_id` is enough to build the primary key properly. Check your version and ensure CQL returns the columns required for mapping.

### When should you avoid complex nested projections?

- When you only need very simple fields, yet the property path is overly long.
- When you need a flat DTO to return from an API or send to another system.
- When the parent property is a large UDT/collection and materializing the nested structure is expensive.
- When projection mapping misses key columns, leading to errors or hard-to-explain `null` values.

If you want a stable contract between backend and frontend, a **flat DTO** is usually clearer than a nested proxy mirroring the internal entity structure.

## 7. Open projections: computing values from the source object

Spring Data also has the concept of an **open projection**: a getter does not merely read an existing property, but computes a value from the source object, typically via an expression.

Illustrative example of a Spring Data interface projection:

```java
import org.springframework.beans.factory.annotation.Value;

public interface OrderEventLabelView {

    String getEventType();

    String getSummary();

    @Value("#{target.eventType + ': ' + target.summary}")
    String getLabel();
}
```

The idea is that `getLabel()` combines two properties. However, using an expression makes it difficult for the framework to determine upfront exactly which properties must be loaded, especially since an expression can access arbitrary parts of the source object.

**In Cassandra, you should not rely on open projections as a mechanism to reduce the columns read.** Depending on the version, expression type, and module, support and mapping paths vary. If the primary goal is optimizing payload, choose a **closed projection or DTO with explicit CQL**, then measure the real query.

Another option is to compute the label in the service after receiving a compact DTO:

```java
String label = card.eventType() + ": " + card.summary();
```

This approach is easy to test and does not depend on the expression engine when you do not actually need the power of open projections.

## 8. DTO/class-based projections: a data type tailored to the use case

A **DTO (Data Transfer Object)** is a class or record describing the properties needed by a use case. It does not have to match the full entity and does not need to represent a writable table.

Example for a card:

```java
import java.time.Instant;
import java.util.UUID;

public record EventCard(
    Instant eventTime,
    UUID eventId,
    UUID orderId,
    String eventType,
    String summary
) {}
```

Advantages:

- Flat result type, easy to serialize to JSON.
- Fields are explicit right in the constructor.
- Records automatically provide `equals`, `hashCode`, accessors, and a canonical constructor generated by Java.
- Validation or data normalization can be placed in the constructor when appropriate.
- Reduces coupling between the API response and internal entity mapping details.

**Note:** A Java record DTO **does not automatically tell Spring Data Cassandra to pull `eventTime` from `key.eventTime`**. Mapping nested entity properties to a flat DTO must be designed and verified; you can use query/constructor projections supported by your version or explicitly map from the row.

To keep things clear, we will use **two DTO styles**:

1. `ProfileCard` — A DTO whose fields match the names of a flat entity's properties, convenient for illustrating class-based projections.
2. `EventCard` — A flat DTO derived from an entity with a nested composite key, well suited for illustrating explicit row mapping when you need control over `SELECT`.

## 9. DTO projection with a single-key entity

Example of a customer profile table:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.customer_profiles_by_id (
    profile_id uuid PRIMARY KEY,
    display_name text,
    city text,
    personal_note text,
    avatar_blob blob
);
```

Illustrative entity:

```java
import java.nio.ByteBuffer;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customer_profiles_by_id")
public class CustomerProfile {

    @PrimaryKey("profile_id")
    private UUID profileId;

    @Column("display_name")
    private String displayName;

    @Column("city")
    private String city;

    @Column("personal_note")
    private String personalNote;

    @Column("avatar_blob")
    private ByteBuffer avatarBlob;

    // Constructors + getters/setters.
}
```

A customer selector dropdown only needs the ID and name:

```java
import java.util.UUID;

public record ProfileCard(
    UUID profileId,
    String displayName
) {}
```

Example repository syntax for a DTO projection in Spring Data style:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CustomerProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {

    Optional<ProfileCard> findByProfileId(UUID profileId);
}
```

This is a **pattern that must be verified on your specific Spring Data Cassandra version**. Class-based projections have requirements around constructors, property names, data mapping, and query derivation support. If the code does not support a record DTO here, do not "fix" it by altering the schema: choose a projection method supported by the module or map the row/DTO explicitly.

**Distinguishing names:** `profileId` and `displayName` are Java properties; `profile_id` and `display_name` are CQL column names. Spring Data mapping can translate based on metadata, but DTOs with different names or structures from the entity require extra configuration or explicit mapping.

### DTO with an explicit constructor

In projects that do not use Java records or that require validation, you can use a class:

```java
import java.util.Objects;
import java.util.UUID;

public final class ProfileCardDto {

    private final UUID profileId;
    private final String displayName;

    public ProfileCardDto(UUID profileId, String displayName) {
        this.profileId = Objects.requireNonNull(profileId);
        this.displayName = displayName;
    }

    public UUID getProfileId() { return profileId; }
    public String getDisplayName() { return displayName; }
}
```

With constructor-based projections, the framework needs to identify the right constructor and parameter names. Enable `-parameters` or use the metadata supported by your version; if there are multiple constructors, persistence creator rules may require an appropriate annotation. DTO projections should not rely on assigning `final` fields via reflection after instantiation.

### What if the query omits a required column?

If the DTO constructor requires `displayName != null` while the `SELECT` statement only fetches `profile_id`, materialization can fail. Therefore, selecting fewer columns must go hand in hand with a **matching object contract**. Do not run `SELECT profile_id` and then ask the framework to build a full `CustomerProfile` with several required properties.

## 10. Dynamic projections: choosing the result type at call time

Spring Data offers a **dynamic projection** pattern in many datastore modules using a `Class<T>` parameter:

```java
public interface CustomerProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {

    <T> Optional<T> findByProfileId(
        UUID profileId,
        Class<T> projectionType
    );
}
```

The idea:

```java
Optional<CustomerProfile> full =
    repository.findByProfileId(id, CustomerProfile.class);

Optional<ProfileCard> brief =
    repository.findByProfileId(id, ProfileCard.class);
```

This approach lets you share one method name for two views. However, **verify dynamic projection support in the Spring Data Cassandra release you are running**, for both interfaces and class/record DTOs. Write a real integration test before putting it into a shared library; not every feature supported by Spring Data Commons is implemented identically across all datastore modules.

**Do not accept `Class<T>` from untrusted user input.** The allowed projection types should be decided by server code, never from a class name sent over HTTP.

### When are dynamic projections useful?

- The same primary-key lookup pattern has several valid return shapes.
- The service wants to choose the DTO type in certain cases without duplicating multiple methods.
- The project has verified query generation and mapping for every permitted projection.

If each screen has different column selection, filters, or consistency requirements, separate **explicit methods** are usually easier to maintain than a single complex generic method.

## 11. @Query with an explicit SELECT column list

To be sure that **CQL does not request loading a large column**, the clearest way is to write a `SELECT` listing the columns explicitly. For example:

```sql
SELECT profile_id, display_name
FROM commerce_ks.customer_profiles_by_id
WHERE profile_id = ?;
```

With repositories, Spring Data Cassandra supports declaring CQL queries via `@Query`. For example:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.repository.Query;

public interface CustomerProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {

    @Query("""
        SELECT profile_id, display_name
        FROM customer_profiles_by_id
        WHERE profile_id = ?0
        """)
    Optional<ProfileCard> findCardByProfileId(UUID profileId);
}
```

This is a **pattern combining a declared query with DTO projection that must be checked per version**: the CQL column selection is explicit, yet **mapping the row to `ProfileCard` still depends on Spring Data Cassandra's DTO projection and constructor binding capabilities**. Do not treat this snippet as automatic proof that every version supports this mapping.

To avoid runtime errors:

1. Ensure `profile_id` is the primary key of the actual table.
2. Verify that `SELECT` returns every field required by the DTO constructor.
3. Verify Java property names/types and conversions from `uuid`/`text`.
4. Confirm the repository method is accepted by the module and startup reports no query/mapping errors.
5. Seed test data and assert the DTO values after querying.

### @Query is not a derived query

A method annotated with `@Query` uses the CQL statement provided by the developer instead of letting the framework derive the entire query from the method name. This makes the columns and syntax clearly visible, but **does not automatically guarantee the query is valid or efficient**. A `SELECT` with few columns that lacks a partition key can still be the wrong choice.

### Select only needed columns, but do not omit keys unintentionally

For `ProfileCard`, selecting `profile_id` and `display_name` is sufficient. For an entity with a nested `@PrimaryKeyClass`, some mappings/projections need to read **all key components** to construct the object. Therefore, consider **the shape of the Java result**, not only the columns displayed in the UI.

## 12. Reliable fallback: mapping a Row to a DTO explicitly

When a flat DTO does not match a nested key structure or the projection module does not support the required type, you can use the **Cassandra Java Driver directly** to read the selected columns and construct the DTO yourself. This is not a repository projection, but it is completely transparent about what data is actually requested.

Example for `customer_profiles_by_id`:

```java
import java.util.Optional;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class ProfileCardReader {

    private final CqlSession session;
    private final PreparedStatement findCard;

    public ProfileCardReader(CqlSession session) {
        this.session = session;
        this.findCard = session.prepare("""
            SELECT profile_id, display_name
            FROM commerce_ks.customer_profiles_by_id
            WHERE profile_id = ?
            """);
    }

    public Optional<ProfileCard> find(UUID profileId) {
        Row row = session.execute(findCard.bind(profileId)).one();

        if (row == null) {
            return Optional.empty();
        }

        return Optional.of(new ProfileCard(
            row.getUuid("profile_id"),
            row.getString("display_name")
        ));
    }
}
```

Key differences:

- CQL explicitly **does not select `personal_note` or `avatar_blob`**.
- The driver returns a `Row` with only the specified columns.
- Java code builds `ProfileCard` explicitly, without relying on the projection engine's ability to infer nested DTOs.
- `null` values and codec/type errors must be handled according to the domain contract.

The trade-off is that your code takes responsibility for mapping and type conversion, without automatically leveraging all `MappingCassandraConverter` or repository conveniences. Do not create a new `CqlSession` per request; reuse the session managed and configured by Spring to preserve connection pooling, timeouts, security, and routing.

### When to choose manual mapping?

- A query is performance-critical and requires exact control over the column list.
- Flat DTO mapping is incompatible with nested primary keys in the version in use.
- Custom conversions are needed that Spring Data projections do not handle directly.
- The team wants explicit control over statements, paging state, and DTO conversion.

You do not need to abandon repositories altogether just for one special query; a service can combine repositories for simple CRUD with driver/template queries for specialized read paths.

## 13. CassandraTemplate and column selection

`CassandraTemplate` is the mid-level API between repositories and the Java Driver. It uses mapping metadata to map entities and can build a `Query` from `Criteria`.

Example of a query with the full partition key:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

Query query = Query.query(
    Criteria.where("tenant_id").is(tenantId)
        .and("customer_id").is(customerId)
        .and("bucket_month").is(month)
);

List<OrderEvent> events =
    cassandraTemplate.select(query, OrderEvent.class);
```

With this API, the `OrderEvent.class` argument requests **materializing the entity**, which is not the same as an `EventCard` DTO. If your current version's template/query API supports specifying a column list, keep in mind:

- Selecting a subset of columns while still mapping to the full entity can leave properties `null` or missing.
- An immutable entity's constructor might require columns that were not selected.
- Calling `select(...)` returning a `List` can still read a large number of rows without a limit or paging.
- The query must still include a valid partition key, clustering rules, and consistency options.

Conceptual flow:

```text
CassandraTemplate
  -> Query with WHERE by partition
  -> Column selection mechanism if supported by the API version
  -> Choose an appropriate materialization type:
        full-property entity, or projection/DTO, or Row mapper
```

Because method names for column selection and ways of passing projections to the template can vary by release, check the actual API; do not invent a non-existent `selectProjected(...)` call. If you need immediate control over `SELECT`, the `CqlSession` example above is a transparent option.

## 14. Interface projections vs. DTOs: comparing pros and cons

| Criterion | Interface projection | DTO/class/record |
| --- | --- | --- |
| How it is declared | Getters describing the exposed properties | Constructor/components describing the data |
| Object received | Typically a proxy generated by Spring Data | Concrete Java object |
| Immutability | Depends on the projection/interface and source object | Records/final classes are easy to design as immutable |
| Nested property mapping | Nested interfaces may exist depending on version | Requires matching shape/constructor; flattening may require manual mapping |
| Computed properties | Open projections/expressions or default methods | Computed methods/constructors inside the DTO |
| Object creation cost | Proxies carry some overhead | Constructors are usually direct |
| Optimal CQL column selection | **Must verify actual query** | **Must verify actual query** |
| Clear JSON contract | Exposes getters via proxy | DTOs are usually easier to control |
| Reuse across endpoints | Convenient when views share entity structure | Convenient for dedicated, stable API contracts |
| Writing data back | Do not treat a proxy as an entity for `save` | Read DTOs are not writable entities either |
| Version support | Verify interface/nested/open/dynamic support | Verify class/record/constructor projection support |

### Choose by requirement, not code brevity

**Consider an interface** when the use case only needs a few properties that already exist on the entity, the team is familiar with Spring Data, and projection support has been verified.

**Consider a DTO** when the contract needs to be stable and decoupled from the entity, has dedicated validation/serialization, or is shared between service and API layers.

**Choose explicit CQL + mapper** when you must guarantee only specific columns are selected, need to flatten nested keys, or require special type conversions that automatic projections do not handle.

In all three cases, **querying the right schema** matters more than the return type.

## 15. Combining projections with Slice: reading small pages and the right columns

A list UI may require:

- At most 25 cards at a time.
- A cursor to load the next 25 cards.
- Not reading `payload` or `detail_text`.
- Ordering events by `event_time DESC, event_id DESC` within the partition.

When supported by the framework, a repository method can combine a `Slice` return type with a projection:

```java
import java.util.UUID;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface OrderEventRepository
        extends CassandraRepository<OrderEvent, OrderEventKey> {

    Slice<OrderEventCardView>
        findByKey_TenantIdAndKey_CustomerIdAndKey_BucketMonth(
            UUID tenantId,
            UUID customerId,
            String bucketMonth,
            Pageable pageable
        );
}
```

*This is a conceptual pattern; verify version support for `Slice` of interface projections, query derivation, and generated CQL. Do not declare both this method and the earlier `List`-returning method with the same signature differing only by return type in the same Java interface.*

Reading the first page using the Cassandra paging API supported by your version:

```java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

Pageable firstPage = CassandraPageRequest.first(25);

Slice<OrderEventCardView> first =
    repository.findByKey_TenantIdAndKey_CustomerIdAndKey_BucketMonth(
        tenantId, customerId, "2026-11", firstPage
    );

List<OrderEventCardView> items = first.getContent();

if (first.hasNext()) {
    Pageable nextPage = first.nextPageable();
    // Use nextPage for the exact same query/partition/filter.
}
```

Factory method names, packages, and how `Slice` exposes paging state can differ across Spring Data Cassandra releases. With Cassandra, use **paging state/cursor**; do not assume from `PageRequest.of(100, 25)` that you can jump straight to page 101 using SQL-style offsets.

### Projections reduce data *per page* only if SELECT is optimized

If a full row includes a 64 KB `payload` while the card needs only a few dozen bytes, omitting `payload` in CQL can substantially reduce the bytes returned per page. However:

- Driver page size is a target row count, **not a guarantee of equal byte size**.
- If the framework still executes `SELECT *` and wraps the result in a proxy afterward, network traffic may **not decrease**.
- Large columns can create heap/GC pressure even if the caller never invokes the corresponding getter.
- Correct paging still requires keeping the partition key, sort order, and filters stable and bounding the amount of data read.

### Slice is not a Page with a free total row count

`Slice<T>` typically tells you whether a next page exists, without needing the total element count across the entire dataset. In Cassandra, counting all rows can be very expensive. If the UX asks for "page 1 of 2,435 pages", design a separate aggregation/counter or adjust the UX; do not assume `Slice` provides an exact total count.

## 16. Projections and Stream: when does it help?

A job that only needs a few fields per event can also use projections if the API/version supports `Stream<Projection>` return types or driver paging with an explicit DTO mapper.

Conceptual example:

```java
try (Stream<OrderEventCardView> stream =
         repository.streamByKey_TenantIdAndKey_CustomerIdAndKey_BucketMonth(
             tenantId, customerId, month)) {

    stream.forEach(this::processCard);
}
```

This snippet assumes **the repository defines the corresponding stream method and the module supports that return type**. `processCard` is a business function you must define. Check your version before using it.

Do not mistake projection + stream for:

- Automatic Reactive Streams-style backpressure.
- Automatic reading across a single snapshot spanning multiple driver pages.
- Not needing partition size limits.
- Not needing to close the stream.
- Having checkpoints or exactly-once guarantees for side effects.

If a job may restart midway, organize it around **buckets/pages + checkpoints/idempotency**. Projections only reduce the data to process; they do not solve workflow correctness.

## 17. Limitations when combining column SELECT, mapping, and pagination

### Do not accidentally drop key columns

Example CQL:

```sql
SELECT event_type, summary
FROM commerce_ks.order_events_by_customer_month
WHERE tenant_id = ? AND customer_id = ? AND bucket_month = ?;
```

This query reads regular columns, but if you try to materialize the `OrderEvent` entity that has `@PrimaryKey OrderEventKey`, missing `event_time` and `event_id` can leave the key incomplete or cause mapping to fail. If you only need `event_type`/`summary` and do not need the key in Java, use a **DTO/projection matching the exact `SELECT` shape** and verify the mapping.

In Cassandra, **columns used in `WHERE` do not automatically appear in `SELECT` output** for every access method. Do not assume the framework already has key values in the row if the CQL query does not return them.

### Projections are not free of conversion costs

Even when selecting only `event_type` and `summary`, the framework still has to:

- Decode values from CQL via driver codecs.
- Map columns to properties.
- Construct the proxy or DTO.
- Apply custom converters if a property requires them.

If `eventType` in the entity is a value object while CQL stores `text`, verify that `@ReadingConverter`/`CassandraCustomConversions` applies cleanly on the projection path. A DTO model taking a `String` may fit better than a DTO using a value object if the API only needs a display code.

### Nulls and historical data

A `summary` column may be absent in older rows or may have been deleted. Depending on the type, the projection returns `null` or fails a non-null constructor check:

```java
public record EventCard(
    Instant eventTime,
    UUID eventId,
    UUID orderId,
    String eventType,
    String summary
) {}
```

The record's `summary` can be `null` unless the constructor enforces its own constraint. If you use primitives or enforce non-null on historical columns that may lack data, integration tests must cover that case. Do not use projections to hide migration bugs or assume every row has been backfilled.

### UDTs, collections, and nested data

A getter pointing to a UDT or large collection may require the mapper to read and construct large data structures. A nested interface projection does not necessarily make Cassandra transfer only a small piece inside a UDT. To optimize complex data, consider a read-model schema with the commonly accessed columns or an alternative representation rather than just changing getters.

## 18. Projections do not replace security and authorization

Some developers assume that if a projection does not declare `getPersonalNote()`, sensitive data is safe. In practice, you must distinguish:

- **CQL omits the sensitive column:** Can prevent that data from crossing the network/mapper.
- **Java projection omits the getter:** Reduces the risk of a service/controller serializing that field, though the underlying source entity or row may still contain the data.
- **Authorization:** Must control which partitions a user/tenant is allowed to read.
- **Actual database data:** Still requires role-based access policies and auditing.

If a service executes `SELECT *` and then builds a projection with two getters, the `payload` data may still have been transferred from Cassandra. For sensitive data, prefer **data minimization at both CQL and API boundaries** whenever feasible.

### A projection is not a tenant isolation mechanism

If the partition key contains `tenant_id` and `customer_id`, the server must verify the **tenant ID from the authenticated context**. Never trust a tenant ID supplied by the frontend to query arbitrary partitions. A projection only restricts the shape of the result; it does not prove the caller is authorized to view the data.

### Open projections can carry expression risks

If an expression reads unexpected properties, it can incur extra processing or inadvertently expose information. Use fixed, reviewed expressions; never accept SpEL expressions from client input. For sensitive APIs, explicit DTOs and serialization tests are usually easier to govern than open projection proxies.

## 19. Measuring performance: how do you know projections really help?

Measure **at least three configurations** on the same workload:

1. **Full entity:** Query reads all columns, returning `OrderEvent`.
2. **Java projection:** Repository returns `OrderEventCardView`, without assuming which columns CQL selects.
3. **True CQL projection:** Query selects only the card columns and maps them into a DTO.

### Metrics to monitor

| Metric | Why it matters |
| --- | --- |
| Column list in CQL | Proves whether large columns are actually omitted |
| Bytes/row and network bytes/query | Reflects actual payload size |
| Driver page count and page size | Reflects how much data is fetched per round trip |
| P50/P95/P99 latency | Captures user-facing impact and tail latency |
| CPU for mapping/conversion | Projections/DTOs can introduce different overhead |
| JVM heap/GC | Large entities, `ByteBuffer`, proxies, and collections affect memory |
| Rows read/returned | Detects queries reading too broadly and discarding rows |
| Timeouts/unavailable | Reflects availability under the chosen CL/replicas |
| Partition count and partition size | Detects hot partitions or oversized buckets |
| Materialization errors | Checks whether DTO/constructor/query match |

Do not claim "projection is 80% faster" without measuring. For a table with only two small columns, the difference may be negligible; whereas a large `payload` column can produce a dramatic improvement when excluded from `SELECT`.

### Fair benchmarking

- Use the same partition, same row count, and same consistency level.
- Test with an equivalent page size.
- Warm up the driver and prepared statements reasonably.
- Measure network, CPU, and heap—not just Java method execution time.
- Do not mix benchmark runs with table structure or index changes.
- Use test/anonymized data; do not log full sensitive production contents.

### Projection optimization does not fix badly distributed queries

If a query inherently scans many partitions, reducing columns may shrink the payload, yet it will not fix **fan-out, excessive partitions, high CL, or replica latency**. Optimize in order: **access pattern and schema -> rows/partition -> columns read -> page size -> mapping**.

## 20. Integration testing: proving correct data and correct CQL

Unit testing an `EventCard` record only checks its constructor. To verify Spring Data Cassandra projections, you need a test Cassandra instance with real schema and data.

### Preparing fixtures

Seed at least:

- A profile with `profile_id`, `display_name`, and a large `avatar_blob` column.
- A profile with `display_name = null` if the domain allows it.
- Multiple events within the same `tenant_id/customer_id/bucket_month` partition.
- Events belonging to a different tenant or bucket to catch queries missing key predicates.
- Two events with the same `event_time` but different `event_id` values to verify the tie-breaker.
- A partition containing more than one page of data.

### Testing an interface projection

Conceptual example:

```java
List<OrderEventCardView> cards =
    repository.findByKey_TenantIdAndKey_CustomerIdAndKey_BucketMonth(
        tenantId, customerId, "2026-11"
    );

assertFalse(cards.isEmpty());

OrderEventCardView card = cards.get(0);
assertNotNull(card.getEventType());
```

This snippet assumes the test has seeded data, JUnit imports, and a version-appropriate repository. **A test returning the right getter values does not prove CQL omitted `payload`**; you must observe the actual query separately.

### Testing a DTO projection

```java
Optional<ProfileCard> card =
    customerProfileRepository.findByProfileId(profileId);

assertTrue(card.isPresent());
assertEquals(profileId, card.orElseThrow().profileId());
assertEquals("Nguyen Van A", card.orElseThrow().displayName());
```

With a record DTO, invoke this test only when your version/framework supports and configures that method projection. If DTO mapping is not supported, the test signals that you need to adjust the API or switch to a row mapper, rather than altering fixture values arbitrarily.

### Testing actual column selection

Example of a direct driver read using a query that lists two columns:

```java
Row row = session.execute(
    preparedFindCard.bind(profileId)
).one();

assertNotNull(row);
assertTrue(row.getColumnDefinitions().contains("profile_id"));
assertTrue(row.getColumnDefinitions().contains("display_name"));
assertFalse(row.getColumnDefinitions().contains("avatar_blob"));
```

Here `preparedFindCard` is a prepared statement built from `SELECT profile_id, display_name ...`; this snippet is an illustrative test body lacking full imports and context.

Checking returned columns this way proves **the row shape for a specific statement**. To inspect CQL generated by a repository, use logging, tracing, or driver instrumentation in a test environment without exposing bind values.

### Testing when reading without key columns

Create a query selecting only `event_type, summary` and attempt to map it to the full `OrderEvent` entity. Record the behavior of your version: you may hit a materialization failure or missing key properties. Do not take "no exception thrown" as proof that the entity is valid: assert the full primary key and all required columns.

### Testing projection pagination

With at least three events in the same partition:

```java
Pageable firstRequest = CassandraPageRequest.first(2);

Slice<OrderEventCardView> first =
    repository.findByKey_TenantIdAndKey_CustomerIdAndKey_BucketMonth(
        tenantId, customerId, "2026-11", firstRequest
    );

assertEquals(2, first.getContent().size());

if (first.hasNext()) {
    Slice<OrderEventCardView> second =
        repository.findByKey_TenantIdAndKey_CustomerIdAndKey_BucketMonth(
            tenantId, customerId, "2026-11", first.nextPageable()
        );

    // Assert events are neither duplicated nor missed when the test has no concurrent writes.
}
```

Use a **separate `Slice` method variant** in the test/repository to avoid clashing with a `List` method of the same signature in the same interface. Details of `CassandraPageRequest` and `Slice` projection support must be verified for your version before copying.

## 21. Common pitfalls and how to handle them

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| Interface has only 2 getters, yet query is still slow | CQL still reads all columns, or row/partition count is too large | Inspect `SELECT` and bytes/query, not just the Java return type |
| DTO is missing key field values | Query does not return full key, or nested key mapping is not flattened | Inspect column selection, constructor, and primary-key mapping |
| Repository method fails at startup | Projection/derived query signature is unsupported by the module | Check version, query derivation, and integration tests |
| Record DTO fails at constructor | Parameter names or type conversions do not match | Check CQL columns, Java properties, `-parameters`, record support |
| `getSummary()` returns null | Column is null/absent or mapping name is wrong | Check fixture data, `@Column`, and actual query |
| Open projection does not shrink payload | Expression prevents the framework from knowing the field subset | Switch to closed/DTO + explicit CQL and re-measure |
| Nested projection returns incomplete key object | Missing primary key columns or module mapping limitation | Select all key columns or use a DTO/row mapper |
| Projection `Slice` fails to load next page | Cursor/query mismatch, low `LIMIT`, or API version issue | Check paging state and ensure identical partition/filters |
| CQL rejected when filtering on `event_type` | Regular column without an appropriate partition key or index | Fix the read model or query |
| Client still sees sensitive data | Controller returns the entity or a DTO with unexpected fields | Test JSON schema and apply CQL data minimization |
| `Stream` of projection causes leaks | Stream is not closed or consumed for too long | Use try-with-resources and bounded workloads |
| API wants an exact total page count | `Slice` does not provide a total count | Use a separate aggregate or change the UX |
| Benchmark shows no improvement | Columns are small, driver still runs `SELECT *`, or bottleneck is at replicas | Measure query shape, network, and CPU |
| Errors appear only after migration | DTO/property mismatches new columns or legacy rows lack backfill | Compare against `system_schema` and historical data |

## 22. Practice exercises

### Exercise 1 — does it actually reduce data read?

A repository returns `OrderEventCardView`, which only has `getEventType()` and `getSummary()`. However, tracing shows the CQL is still `SELECT * FROM ...`.

**Question:** Has the projection optimized bandwidth between Cassandra and the application?

<details>
<summary>Suggested answer</summary>

Not necessarily, and in the case where `SELECT *` reads every column, it has not optimized the data requested in CQL. The interface can restrict the service to seeing only a few properties, yet the database still returns all the other columns. You need to use a column-selection mechanism supported by your version or an explicit CQL query, then measure bytes/row and latency.

</details>

### Exercise 2 — choosing an interface or a DTO?

An API returns `eventTime`, `eventId`, `eventType`, and `summary`. The entity stores `eventTime` and `eventId` inside `key`, while the frontend wants flat JSON.

**Question:** Which option should you consider?

<details>
<summary>Suggested answer</summary>

A **flat DTO/record** suits the API contract well, such as `EventCard`. It can be mapped from a projection with a nested key or directly from a CQL row that selects the right columns. If you want to avoid reading a large payload, verify the CQL query; merely building a DTO after reading the full entity may not reduce network traffic.

</details>

### Exercise 3 — projection on a schema-mismatched query

A developer declares `List<EventCardView> findByEventType(String type)` on a table partitioned by `tenant_id/customer_id/bucket_month`, with no suitable index.

**Question:** Does changing the return type from `OrderEvent` to a projection fix the query issue?

<details>
<summary>Suggested answer</summary>

No. The query still lacks a partition-key access path; projections do not create indexes or make filtering free. You need a read model designed by event type or a query solution suited to the workload.

</details>

### Exercise 4 — selecting only two columns while requesting the full entity

A `@Query` selects only `event_type, summary` and returns `OrderEvent`. The entity has `@PrimaryKey OrderEventKey`, and its constructor requires the full key.

**Question:** What is the risk?

<details>
<summary>Suggested answer</summary>

The returned rows lack the columns needed to construct `OrderEventKey`, so mapping may fail or produce an entity missing its identity. Use a projection/DTO tailored to the exact result shape; if you need the full entity, `SELECT` must return all required data.

</details>

### Exercise 5 — combining Slice with a large column

A list has 10,000 events, each row has a 64 KB `payload`, and the UI loads 25 cards at a time.

**Question:** What must you check to guarantee it is optimized?

<details>
<summary>Suggested answer</summary>

Design the query around the partition key and clustering order; use `Slice`/paging state instead of loading everything; ensure CQL selects only the key and card columns; verify `payload` is not read; and measure network bytes, p95/p99, page size, heap, and request count. `Slice` alone does not guarantee excluding `payload` from `SELECT`.

</details>

### Exercise 6 — cursor after changing the month

A user loads the first page of `bucket_month = '2026-11'`, then switches the filter to `2026-10`, but the frontend sends the old cursor.

**Question:** Can the old cursor be reused?

<details>
<summary>Suggested answer</summary>

No. Paging state/cursor is bound to the exact same query and parameters. Switching buckets must start from the first page of the new query. The server should validate user/tenant scope, filters, and query version before accepting a cursor.

</details>

### Exercise 7 — do DTOs ensure security?

A service returns a record DTO containing only `profileId` and `displayName`, but the underlying repository reads both `avatar_blob` and `personal_note`.

**Question:** Has complete data minimization been achieved?

<details>
<summary>Suggested answer</summary>

No. A DTO can restrict the fields returned to the frontend, yet Cassandra may still have sent the sensitive columns to the service. When unnecessary, use CQL that only `SELECT`s the allowed and needed columns, while still enforcing authorization for the tenant/user.

</details>

## 23. Checklist for implementing projections and column selection

- [ ] Clearly identified whether the **use case** needs a full entity, interface projection, or DTO.
- [ ] Query matches the partition key, clustering order, and data distribution.
- [ ] Checked which columns CQL **actually selects**, rather than looking only at getters/constructors.
- [ ] Avoided `SELECT *` when the API only needs a few columns and can be optimized with explicit `SELECT`.
- [ ] Distinguished between **Java projection** and **CQL column selection**.
- [ ] Interface getters match Java persistent properties, not confused with snake_case CQL column names.
- [ ] For nested projections, verified key/UDT mapping and the actual columns read.
- [ ] For DTOs/records, confirmed constructors, property names, and converters match the returned data.
- [ ] Dynamic/open projections are used only when module/version support and mapping paths have been verified.
- [ ] Projections are not treated as writable entities or used for partial writes via `save`.
- [ ] Projections are not treated as a way to filter or sort beyond CQL rules.
- [ ] Selected the right return type: `Optional` for 0/1, `List` for small sets, `Slice` for incremental loading, `Stream` for bounded iteration.
- [ ] With `Slice`, used paging state/cursors bound to the query and avoided confusing `LIMIT` with page size.
- [ ] Cursors are bound to user, tenant, filter, sort, and query version.
- [ ] Accounted for data changing between pages; did not assume a global snapshot.
- [ ] `SELECT` returns sufficient key columns and required properties when the framework needs to materialize entities/keys.
- [ ] Verified nulls, historical data, UDTs/collections, and type conversions.
- [ ] API DTOs do not expose internal data, while authorization and CQL data minimization are still enforced.
- [ ] Integration-tested round trips against real Cassandra and compared performance with the full entity.
- [ ] Monitored heap, network bytes, rows/page, p95/p99, and mapping errors.
- [ ] Checked projection APIs against the Spring Data Cassandra version in use.
- [ ] Have a clear `@Query`/`CassandraTemplate`/driver row-mapper strategy when queries are complex or automatic mapping is unsupported.

**Takeaway:** **Interface projections** and **DTO projections** express *the shape of Java data you want to receive*. Yet Cassandra query efficiency still depends on **the columns listed in `SELECT`**, **the partition key**, **the clustering key**, **the consistency level**, and **paging**. With Spring Data Cassandra, design queries around how data is stored, verify the generated CQL, select only the columns needed by the use case, and test on your actual framework version. Doing so makes projections not only cleaner in code, but also a solid foundation for reducing redundant data, protecting API contracts, and controlling performance in distributed systems.
