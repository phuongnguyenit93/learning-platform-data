# Mapping Mechanism of MappingCassandraConverter

When a **Spring Data Cassandra** repository returns `OrderRow`, Cassandra does not send a ready-made Java object. The database returns a CQL result consisting of columns and values; the driver decodes the data at the protocol level, and then Spring Data's mapping layer must determine **which column corresponds to which property, which Java type to create, and how to construct the entity**. The central component of this step is **`MappingCassandraConverter`**.

In the **Type Conversion** chapter, we will trace the read and write flows of `MappingCassandraConverter`, examine the role of `@Table`, `@PrimaryKey`, and `@Column` metadata, see how standard data types are mapped, how to register **custom conversions**, and how to diagnose errors when an entity does not match the schema. This topic is directly related to repositories, `CassandraTemplate`, and CQL queries, yet distinct from decisions about partition keys, consistency levels, paging, and performance of the distributed data model.

> **Goal:** After this lesson, you can explain why a CQL row becomes a Java entity, why a value object needs a custom converter, and how to verify both conversion directions against a real Cassandra schema.

## 1. What problem does MappingCassandraConverter solve?

Suppose the application reads a row:

```text
tenant_id     : uuid       = 11111111-1111-1111-1111-111111111111
order_id      : uuid       = 22222222-2222-2222-2222-222222222222
state_code    : text       = "PAID"
total_amount  : decimal    = 125000.50
created_at    : timestamp  = 2026-11-25T03:00:00Z
tags          : set<text>  = {"mobile", "priority"}
```

Meanwhile, the application wants to receive:

```java
OrderRow order = repository.findById(orderKey).orElseThrow();

OrderState state = order.getState();
BigDecimal amount = order.getTotalAmount();
Instant createdAt = order.getCreatedAt();
```

There is much more work involved than just reading a string from CQL:

1. Locate the `OrderRow` entity definition managed by Spring Data.
2. Match the column name `state_code` to the Java property `state`, and `total_amount` to `totalAmount`.
3. Create an `OrderKey` object from the two key columns `tenant_id` and `order_id`.
4. Convert basic values such as `decimal` to `BigDecimal` and `timestamp` to the appropriate Java temporal type.
5. Convert the code `"PAID"` into the `OrderState` value object if the application has declared a custom converter.
6. Select a constructor or property population mechanism to instantiate the entity.
7. Return the entity to the repository or service layer.

**`MappingCassandraConverter` handles object–column mapping at the Spring Data level**. It does not decide which node Cassandra stores a partition on, does not add replicas, does not turn a query missing a partition key into an efficient query, and does not make every `ORDER BY` valid.

### Comparing three easily confused layers

| Layer | Primary responsibility | Examples |
| --- | --- | --- |
| **Apache Cassandra / CQL schema** | Columns, CQL data types, primary key, partition/clustering, replication | `state_code text`, `total_amount decimal` |
| **DataStax/Apache Cassandra Java Driver** | Connections, prepared statements, request routing, CQL ↔ driver/Java value codecs | `timestamp` column value read via driver API; `Row`, `UdtValue` |
| **Spring Data MappingCassandraConverter** | Mapping metadata, entity instantiation, properties, and custom conversions | `state_code` → `OrderState`; `tenant_id` + `order_id` → `OrderKey` |

In documentation and source code, the term **converter** can be used for both driver codecs and Spring Data converters. They operate at **different layers**: adding a Spring Data `Converter` does not mean installing a new codec for every `CqlSession.execute(...)` statement.

## 2. Read and write flow architecture

```mermaid
flowchart TB
    subgraph Read["Read path from Cassandra"]
        C1["CQL response"]
        D1["Java Driver: Row / values via codec"]
        M1["MappingCassandraConverter"]
        E1["Java Entity"]
        C1 --> D1 --> M1 --> E1
    end
    subgraph Write["Write path to Cassandra"]
        E2["Java Entity"]
        M2["MappingCassandraConverter"]
        D2["Spring Data operations + Driver binding / codec"]
        C2["CQL request to Cassandra"]
        E2 --> M2 --> D2 --> C2
    end
```

This diagram is a conceptual model. Intermediate class names and how statements are prepared may vary depending on the repository/template method and the Spring Data Cassandra version. However, two boundaries remain constant:

- **Read:** metadata + values from the driver → entity.
- **Write:** entity + metadata → values/columns used to build/bind the statement.

### Reading a row into an entity

At a conceptual level:

```text
CqlSession / ResultSet / Row
    -> resolve CassandraPersistentEntity and CassandraPersistentProperty
    -> look up column names via @Table, @Column, @PrimaryKeyColumn, naming strategy
    -> retrieve value via driver and convert to target type
    -> apply @ReadingConverter if applicable
    -> instantiate entity via persistence constructor
    -> populate remaining properties according to metadata
    -> return object
```

For immutable entities, `final` properties should be present in the persistence constructor. If the constructor requires a field that the query does not return or whose parameter name cannot be resolved by metadata, materialization may fail.

### Writing an entity to a statement

In the reverse direction:

```text
Java Entity
    -> read persistent properties metadata and object values
    -> apply matching @WritingConverter
    -> determine CQL columns and write representation types
    -> Spring Data Cassandra builds/populates statement for insert/update operation
    -> Driver codec encodes parameters
    -> Cassandra processes the CQL statement
```

A converter **does not automatically provide a consistency level** and does not guarantee optimistic locking. Writing to Cassandra also depends on primary keys, request options, replicas, and how the application handles concurrency.

## 3. Components involved in mapping

| Component | Role | What to check on error |
| --- | --- | --- |
| `MappingCassandraConverter` | Implements conversion between objects and the Cassandra data representation used by Spring Data | Does execution actually go through the Spring Data converter? |
| `CassandraMappingContext` | Holds metadata for managed persistent types | Is the entity scanned/recognized? |
| `CassandraPersistentEntity` | Describes the entity, table, primary key, and mapping characteristics | `@Table`, constructor, ID |
| `CassandraPersistentProperty` | Describes a property and its corresponding column | `@Column`, `@PrimaryKeyColumn`, target type |
| `CassandraCustomConversions` | Holds/registers custom converters alongside default mechanisms | Does the converter have the right direction and source/target types? |
| `@ReadingConverter` | Marks a conversion used when reading values into the model | Is it selected for the source type returned by the driver? |
| `@WritingConverter` | Marks a conversion used when writing the model to a storage type | Is the target a type supported by CQL/driver? |
| **Driver codec registry** | Decodes/encodes CQL values at the driver layer | Does the driver have a codec for the corresponding CQL and Java types? |

In Spring Data Cassandra, `CassandraMappingContext` and `MappingCassandraConverter` work together to process metadata. Simply declaring a Java class with the same name as a table does not mean the framework will automatically map it if the entity is outside the scanning scope or the mapping configuration is inconsistent.

The API names shown follow modern Spring Data Cassandra conventions. In older versions, constructor/configuration signatures and mapping capabilities may differ; always consult the documentation for the version your application uses.

## 4. Sample CQL table to trace conversions

We use a simple read model that looks up orders by tenant and order ID. The `orders_ks` keyspace is assumed to have been created by a previous migration:

```sql
CREATE TABLE IF NOT EXISTS orders_ks.orders_by_id (
    tenant_id uuid,
    order_id uuid,
    state_code text,
    total_amount decimal,
    created_at timestamp,
    tags set<text>,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Notes:

- `(tenant_id, order_id)` is a **composite partition key**: each pair of identifiers corresponds to a logical partition containing one row in this table.
- There are no clustering columns; not every table needs a clustering key.
- `state_code` stores the business status code as CQL `text`.
- `total_amount` is `decimal`; `created_at` is `timestamp`; `tags` is `set<text>`.
- The Cassandra schema determines how data is stored; Java mapping determines how it is represented as an object.

A representative query:

```sql
SELECT tenant_id, order_id, state_code, total_amount, created_at, tags
FROM orders_ks.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

This query includes the **full partition key**. It fits the requirement of looking up a specific order and helps distinguish type conversion errors from table access errors. Do not diagnose a converter by changing the query into a full table scan or adding `ALLOW FILTERING`.

## 5. Mapping metadata with @Table, @PrimaryKey, and @Column

Example of an immutable composite key:

```java
import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public final class OrderKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private final UUID tenantId;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private final UUID orderId;

    @PersistenceCreator
    public OrderKey(UUID tenantId, UUID orderId) {
        this.tenantId = Objects.requireNonNull(tenantId, "tenantId");
        this.orderId = Objects.requireNonNull(orderId, "orderId");
    }

    public UUID getTenantId() {
        return tenantId;
    }

    public UUID getOrderId() {
        return orderId;
    }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof OrderKey other)) return false;
        return tenantId.equals(other.tenantId)
            && orderId.equals(other.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId);
    }
}
```

Both `tenantId` and `orderId` are marked as `PARTITIONED`. When the entity is materialized, the two CQL partition key columns are grouped into the `OrderKey` key property.

Example entity:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public final class OrderRow {

    @PrimaryKey
    private final OrderKey key;

    @Column("state_code")
    private final OrderState state;

    @Column("total_amount")
    private final BigDecimal totalAmount;

    @Column("created_at")
    private final Instant createdAt;

    @Column("tags")
    private final Set<String> tags;

    @PersistenceCreator
    public OrderRow(
        OrderKey key,
        OrderState state,
        BigDecimal totalAmount,
        Instant createdAt,
        Set<String> tags
    ) {
        this.key = Objects.requireNonNull(key, "key");
        this.state = Objects.requireNonNull(state, "state");
        this.totalAmount = totalAmount;
        this.createdAt = createdAt;
        this.tags = tags == null ? Set.of() : Set.copyOf(tags);
    }

    public OrderKey getKey() { return key; }
    public OrderState getState() { return state; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getCreatedAt() { return createdAt; }
    public Set<String> getTags() { return tags; }
}
```

The `state` property has the domain type `OrderState`, while the CQL column `state_code` has type `text`. This is where a **custom converter** is needed in the next section.

The `@PersistenceCreator` pattern illustrates how the framework binds properties to a constructor. The **Java parameter name** such as `totalAmount` must match the Java persistent property; `@Column("total_amount")` is used to map the property to the **CQL column name**. When using the Java compiler, ensure that parameter name metadata (such as `-parameters`) is discoverable by Spring Data. `final` fields should be initialized in the constructor rather than expecting assignment afterward.

**Regarding null data:** the example chooses `state` and `key` as required at the Java level, but Cassandra does not automatically enforce an equivalent non-null rule on regular columns. If historical data is missing `state_code`, the constructor may reject materialization. Nullability policies must be based on the business domain and data migration approach.

## 6. Basic type conversions: what usually does not need a custom converter

Common CQL types already have support mechanisms through the driver and Spring Data:

| CQL | Common Java type | Notes |
| --- | --- | --- |
| `uuid` | `UUID` | Distinguish from the special requirements of `timeuuid` |
| `text` / `varchar` | `String` | Must define status codes explicitly if a domain type is desired |
| `int` | `Integer` / `int` | Use the wrapper when values may be missing/null |
| `bigint` | `Long` / `long` | Check numeric range |
| `boolean` | `Boolean` / `boolean` | Wrapper is suitable when a value is not yet set |
| `decimal` | `BigDecimal` | Useful for decimal numbers requiring precision |
| `double` | `Double` / `double` | Floating point; not ideal for currency |
| `timestamp` | `Instant` or a converter-supported temporal type | Avoid confusion with display timezones |
| `date` | `LocalDate` or a version-supported type | Contains only a date, not an absolute point in time |
| `blob` | `ByteBuffer` or a codec-supported representation | Be careful with `ByteBuffer` position and mutability |
| `list<text>` | `List<String>` | List order is significant; understand collection update semantics |
| `set<text>` | `Set<String>` | Do not rely on `Set` iteration order |
| `map<text, int>` | `Map<String, Integer>` | Converters for nested types must be verified per version |

This is a **reference guide**, not a guarantee that every Java type pair is supported by every driver version. Certain types such as `timeuuid`, tuples, UDTs, durations, vectors, or custom scalars require checking the codecs and mappings of your deployed version stack.

For example, `decimal` → `BigDecimal` should generally **preserve precision**. Do not convert currency from `BigDecimal` to `double` just to make Java code shorter. For `timestamp`, use `Instant` to represent a point in time; if the UI needs the Hanoi/Ho Chi Minh City timezone, perform display conversion at the application boundary using an appropriate `ZoneId`.

### Type conversion does not change the query model

For example, just because a `total_amount decimal` column maps to `BigDecimal` does not mean the `orders_by_id` table supports:

```sql
-- Not suitable for the partition key design in this example:
SELECT * FROM orders_ks.orders_by_id
WHERE total_amount > 100000;
```

The converter only determines how `decimal` is represented as `BigDecimal` after the row is retrieved. Cassandra still requires an appropriate read model, index, or another query engine if the business genuinely needs to filter by total amount. Likewise, converters do not sort across partitions or solve paging.

## 7. Creating a domain value object instead of String

Suppose `state_code` only accepts the codes `"NEW"`, `"PAID"`, and `"CANCELLED"`. If Java uses `String` everywhere, developers could accidentally construct `"PADI"` without any compiler warning. We define a dedicated type:

```java
import java.util.Set;

public record OrderState(String code) {

    private static final Set<String> ALLOWED =
        Set.of("NEW", "PAID", "CANCELLED");

    public OrderState {
        if (code == null || !ALLOWED.contains(code)) {
            throw new IllegalArgumentException(
                "Unknown order state: " + code
            );
        }
    }

    public static OrderState paid() {
        return new OrderState("PAID");
    }
}
```

In Java, this is an immutable value object. Cassandra still stores `text`. We need to specify:

- **Read:** a `String` retrieved from the `state_code` column becomes `OrderState`.
- **Write:** `OrderState` becomes a `String` to bind to the `text` column.

The advantage of this approach is separating **business rules** from the storage format. If the domain wants a validated type, services are not forced to pass raw strings around the system.

However, a value object and two converters do not give Cassandra a built-in value-list constraint. Other applications writing raw CQL can still insert different codes into the same column; maintain a data policy and status-code compatibility across service versions.

## 8. @ReadingConverter: from String to OrderState

Create the reading converter:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class StringToOrderState
        implements Converter<String, OrderState> {

    @Override
    public OrderState convert(String source) {
        return new OrderState(source);
    }
}
```

This converter accepts a **`String` read from CQL text** and constructs `OrderState`. It does not run automatically on every driver statement; it participates when Spring Data uses its registered conversion system.

If the database contains an unfamiliar code such as `"UNKNOWN"`, the `OrderState` constructor will throw an exception. That can be useful for catching bad data, but in a system with multiple application versions, you should consider **forward compatibility**: a newer version may write a code that an older version does not yet recognize.

Common strategies:

1. Reject invalid codes when business rules strictly require it.
2. Use an intentional "unknown" state with logging/metrics if screens must tolerate new codes.
3. Plan schema/data contract rollouts so older consumers do not read new values beyond their capability.
4. Do not silently turn unknown codes into `"NEW"` if doing so distorts the true meaning of the state.

`@ReadingConverter` requires exact source/target types. If the driver returns a source type other than `String` due to a different column or codec configuration, the converter may not be selected.

## 9. @WritingConverter: from OrderState to String

Create the writing converter:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class OrderStateToString
        implements Converter<OrderState, String> {

    @Override
    public String convert(OrderState source) {
        return source.code();
    }
}
```

When Spring Data prepares an entity save operation, it can use this converter to turn the `state` property into a `String` value compatible with CQL `text`.

### Why mark the converter direction?

In some cases, both source and target are Java types and the framework does not know which side should be treated as the **stored value**. Marking `@ReadingConverter` and `@WritingConverter` disambiguates the intent. This is especially useful when neither source nor target is obvious to the default conversion system.

A standard converter pair should satisfy the **round-trip** property:

\[
\operatorname{read}(\operatorname{write}(x)) = x
\]

If `OrderState("PAID")` is written as `"PAID"`, reading it back should produce an equivalent `OrderState`. Equivalence here can mean `equals` on the value object, not necessarily the same object reference.

Do not write reading and writing converters with asymmetric logic unless it is a documented and tested business rule, because doing so can alter the meaning of data after a save/read cycle.

## 10. Registering CassandraCustomConversions

Merely creating converter classes in the project is not enough to ensure they are used. They must be registered with Spring Data Cassandra's custom conversions system.

Illustrative Java configuration following modern Spring Data Cassandra APIs:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration
public class CassandraConversionConfig {

    @Bean
    CassandraCustomConversions cassandraCustomConversions() {
        return new CassandraCustomConversions(
            List.of(
                new StringToOrderState(),
                new OrderStateToString()
            )
        );
    }
}
```

Key things to understand:

- `CassandraCustomConversions` aggregates custom conversions for the mapping layer.
- When the configuration is picked up by Spring, Spring Data Cassandra needs to receive this exact custom conversions instance when building its converter/mapping infrastructure.
- An application may customize Cassandra infrastructure in its own way; if manually constructing a `MappingCassandraConverter` or `CassandraMappingContext` bean, ensure custom conversions are wired properly.
- The constructor/factory/adapter signature for configuration may vary across **Spring Data Cassandra versions**. Check the API signatures, Spring Boot auto-configuration, and avoid creating multiple conflicting custom conversions beans.
- Register only the conversions you truly need. An overly broad converter, such as `String` → another type applied to unintended properties, can cause incorrect mapping scope.

**Mandatory test checkpoint:** a test that performs `repository.save(...)` followed by `repository.findById(...)` with `OrderState`. Successful creation of the converter bean is only the first step; a round-trip result confirms both directions are actually used by the framework.

### Checking the scope of application

If `OrderState` appears in multiple entities, the conversion can be reused for properties recognized by Spring Data with the same type pair. This is usually desirable for a system-wide value object. If only one table uses a special representation, consider the converter's scope or the data model to avoid applying unintended logic.

For example: table A stores `OrderState` as `text`, whereas table B uses `int` as a code. Registering a global `OrderState` → `String` converter does not automatically provide an `int` writing rule for B. You must standardize the representation or design explicit conversions matching the actual schema.

## 11. Using repositories and CassandraTemplate with converters

Illustrative repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderRepository
        extends CassandraRepository<OrderRow, OrderKey> {
}
```

Reading a row:

```java
OrderKey key = new OrderKey(tenantId, orderId);

OrderRow row = repository.findById(key)
    .orElseThrow(() -> new IllegalArgumentException("Not found"));

OrderState state = row.getState();
```

When the repository performs entity mapping, data from the `state_code` column can flow through `StringToOrderState`. When saving an object containing `OrderState`, the write path can use `OrderStateToString` to bind the `text` value.

`CassandraTemplate` is also a Spring Data Cassandra API that works with entities and mapping metadata. Example of reading an entity by key:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;

OrderRow row = cassandraTemplate.selectOneById(
    new OrderKey(tenantId, orderId),
    OrderRow.class
);
```

With the appropriate API of your Spring Data Cassandra version, the template and repository typically share the configured converter infrastructure. **Switching from a repository to `CassandraTemplate` will not fix missing tables, wrong CQL types, or queries missing a partition key.**

### Are direct CQL queries via CqlSession different?

Yes. If using the Java Driver directly:

```java
import com.datastax.oss.driver.api.core.cql.Row;

Row raw = session.execute(
    "SELECT state_code FROM orders_ks.orders_by_id " +
    "WHERE tenant_id = 11111111-1111-1111-1111-111111111111 " +
    "AND order_id = 22222222-2222-2222-2222-222222222222"
).one();

String stateCode = raw == null
    ? null
    : raw.getString("state_code");
```

This is a **driver `Row`**, not an `OrderRow` mapped via Spring Data. `Converter` instances registered in `CassandraCustomConversions` are not automatically invoked in this `Row.getString(...)` call. If `OrderState` is needed, the service must convert it manually or pass the result through an appropriate Spring Data mapping mechanism.

Therefore, before claiming "the converter is not running", inspect the execution path: repository, template entity mapping, query projection, or raw driver API.

## 12. @CassandraType and cases where the Java type is ambiguous

Many Java types can correspond to more than one CQL representation. For example, `UUID` can be used with a `uuid` column; some use cases using `timeuuid` have distinct requirements. For collections, element/key/value types must be known. Spring Data Cassandra provides annotations such as **`@CassandraType`** to declare Cassandra type information when needed.

Conceptual example:

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.CassandraType;
import org.springframework.data.cassandra.core.mapping.Column;

// Inside an entity annotated with @Table:
@CassandraType(type = CassandraType.Name.TIMEUUID)
@Column("event_id")
private UUID eventId;
```

This annotation expresses the expected Cassandra type for the property. It **does not** alter an existing `uuid` column into `timeuuid` or turn an arbitrary `UUID` into a valid version 1 UUID. The schema and the values generated by the application must agree.

With a custom converter like `OrderState` → `String`, the `state_code text` column already has a clear storage type. Some versions/configurations may require explicit type information during DDL generation or value binding; verify against the actual schema and driver instead of assuming annotations are always inferred correctly.

### Concrete values from Cassandra still matter

Distinguish between:

- **Java type**: `UUID`, `String`, `BigDecimal`, `Instant`, `OrderState`.
- **CQL type**: `uuid`, `text`, `decimal`, `timestamp`, `timeuuid`.
- **Intermediate driver type**: the Java value exposed by the driver codec for a specific column.
- **Target type during entity mapping**: the persistent property after Spring Data conversions run.

If an error indicates "no codec found" or "invalid type", the root cause may be at the driver binding layer. If an error states that the property cannot be converted to `OrderState`, inspect `CassandraCustomConversions` and the mapping metadata. Both issues can occur together, yet require different fixes.

## 13. How UDTs, tuples, and collections pass through converters

Cassandra data is not limited to scalars. It includes collections, user-defined types (UDTs), tuples, and other composite types. These constructs require accurate metadata and support from the driver and Spring Data Cassandra versions in use.

### User-defined type example

CQL:

```sql
CREATE TYPE IF NOT EXISTS orders_ks.shipping_address (
    city text,
    postal_code text
);

CREATE TABLE IF NOT EXISTS orders_ks.orders_shipping_by_id (
    tenant_id uuid,
    order_id uuid,
    destination frozen<shipping_address>,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Illustrative Java mapping:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("shipping_address")
public class ShippingAddress {

    @Column("city")
    private String city;

    @Column("postal_code")
    private String postalCode;

    // Constructor, getters/setters according to entity design.
}
```

The application can use `ShippingAddress` as a property of the corresponding entity with appropriate UDT metadata. At the driver level, a UDT is represented via a value/codec mechanism such as `UdtValue`; Spring Data can materialize the mapped Java type.

**Note:** this example does not show all annotations or the entity schema containing `destination`. Depending on the version, type information, frozen UDTs, nested UDTs, and collections of UDTs have different mapping requirements. Always run CQL ↔ Java integration tests before putting them into production.

### Collections

For `tags set<text>`, a `Set<String>` property is a natural choice. However:

- `Set` does not guarantee display order; if the UI needs ordering, define explicit rules.
- `Map<K,V>` requires both key and value to have compatible types.
- Collections can grow large, creating read/write overhead and tombstones if updated repeatedly.
- Custom conversion for **elements inside collections** should not be assumed to always run identically to scalar properties; verify the API and test with your specific collection/UDT types.
- For immutable entities, `Set.copyOf(...)` or defensive copies help protect Java state, but do not alter collection semantics in Cassandra.

### Tuples

A CQL tuple is positional. The driver has a `TupleValue` mechanism and corresponding codecs. If using tuples in an entity, you need metadata and conversion support for the actual tuple type. Do not assume a Java record will be inferred automatically across all versions of Spring Data.

## 14. Constructor selection and the impact of null on reads

`MappingCassandraConverter` needs to instantiate the entity. For a class with a persistence constructor annotated with `@PersistenceCreator`, the framework uses property information to supply arguments. If the `createdAt` parameter lacks data or its name does not match, the object may fail to construct.

Example of a query missing columns:

```sql
SELECT tenant_id, order_id, state_code
FROM orders_ks.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

If this query is used to materialize a full `OrderRow`:

- `total_amount`, `created_at`, and `tags` are not returned.
- Some properties may receive null/defaults according to mapping; this does not mean the entity is valid.
- If the persistence constructor requires non-null values, materialization may throw an error.
- If the entity uses wrappers/defaults that still allow construction, the application can confuse **columns that were not queried** with **columns genuinely missing data**.

The solution is to select all columns required for the full entity or use a **projection/DTO matching the selected column set**. How Spring Data Cassandra supports projections must be verified per version, and DTO mapping also has its own constructor rules.

### Null, UNSET, and tombstones are not the same

Keep three concepts distinct:

| Concept | Practical meaning |
| --- | --- |
| **Null in Java** | A property has no value in the object |
| **Null in a CQL write** | Depending on the statement/driver, writing null may mean deleting the column value and creating a tombstone |
| **UNSET when binding a prepared statement** | A signal not to provide a value for the parameter / not to update the corresponding column according to Cassandra semantics |

Do not assume `repository.save(entity)` with `null` always means "keep the old column value", nor assume every `null` field creates a tombstone across all statement-building paths. **Behavior depends on the operation, framework version, binding mechanism, and null-handling configuration**; write integration tests to verify your project's write path.

A converter is typically not invoked when the source value is null per conversion system conventions; do not rely on a converter to turn every null into a default business value without checking null-handling behavior. Silent defaults can mask historical data errors.

## 15. Write updates: type conversion vs. concurrency control

An entity may be immutable and custom converters may work flawlessly, yet updates can still be lost if two requests write to the same primary key.

Example:

```text
Request A reads: state = NEW
Request B reads: state = NEW
A creates OrderState(PAID) and writes
B creates OrderState(CANCELLED) and writes
```

`OrderStateToString` only decides how to turn `OrderState` into a stored code string. It does not check "is the old state still NEW?" and does not lock the row.

Cassandra processes writes according to timestamps and its conflict-resolution rules. If conditional state transitions are needed, the application may have to use **lightweight transactions (LWT)/CAS**, idempotent design, or a controlled contention-handling workflow. Using a repository, `CassandraTemplate`, or custom conversions does not eliminate this requirement.

Similarly, **changing an entity's partition key** changes the row's identity and storage location, rather than performing an ordinary column update. A converter can properly convert `UUID` types, but it will not automatically move and delete the old record.

## 16. Conversion, SchemaAction, and migrations are three different things

| Question | Relevant component |
| --- | --- |
| How is a Java object converted to/read from columns? | `MappingCassandraConverter` and custom conversions |
| Does the framework attempt to create tables from entities at startup? | `SchemaAction` and schema configuration |
| How are columns added or schemas changed on production tables? | Controlled CQL migrations |
| How is historical data moved to a new read model? | Backfill, reconciliation, dual-write if needed |
| Which partition is queried? | CQL + partition key |
| How many replicas must respond? | Replication factor and consistency level |

For example, when changing how state is stored from `text` to another structure:

- Changing the Java converter **does not** alter the CQL type of an existing column.
- Setting `SchemaAction.CREATE_IF_NOT_EXISTS` **does not** run `ALTER TABLE` on existing tables.
- When changing data or schema, you need migrations, an application backward-compatibility plan, backfill, and query verification.
- If storing the same domain object in another table with a different column type, design appropriate representations per read path.

A well-solved mapping problem must align **the values in Cassandra**, **the entities materialized by Spring Data**, and **the contracts of business endpoints**.

## 17. Workflow for diagnosing conversion errors

When encountering an exception during read or write, do not change the schema, converter, and consistency level all at once. Go layer by layer:

1. **Inspect the CQL query and actual schema.** `DESCRIBE TABLE` or `system_schema.columns` shows column names, kinds, and types.
2. **Check whether the query returns the right columns.** A projection missing a column needed by the constructor can break entity instantiation.
3. **Identify the access path.** Repository/template entity mapping or raw `CqlSession`?
4. **Check the source type from the driver.** `text` usually returns `String`; `decimal` usually returns `BigDecimal`. If no codec exists, inspect the driver/type/binding.
5. **Check the persistent property.** Java name, `@Column`, composite key, constructor parameters, and `-parameters` metadata.
6. **Check the converter.** Are `@ReadingConverter`/`@WritingConverter`, generic types, and `CassandraCustomConversions` registration correct?
7. **Try a small round trip.** Write a test row with explicit values and read it back through the same repository.
8. **Add tests for nulls and older versions.** Unfamiliar codes, new columns, empty collections, and historical data are common sources of failure.

### Table of symptoms and likely causes

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| `CodecNotFound` or codec error | Driver lacks a matching codec between the CQL type and Java bind type | Check column type, Java type, codec, and statement |
| Error failing to convert `String` to `OrderState` | Reading converter not registered or mismatched type pair | Check `@ReadingConverter` and `CassandraCustomConversions` |
| Saving entity fails on `OrderState` type | Writing converter did not run, or target is incompatible with CQL | Add/register an appropriate `@WritingConverter` |
| `state` is null after reading | Column is null/missing, query does not select column, wrong mapping name | Check row, `@Column("state_code")`, and constructor |
| New status code breaks old app | Converter validation does not recognize the new code | Plan version compatibility or unknown handling |
| Columns are read properly but constructor fails | Parameter metadata, multiple constructors, or ambiguous creator | `@PersistenceCreator` and `-parameters` |
| `decimal` type loses precision | Converted through `double` or improper formatting | Keep `BigDecimal`, verify conversion |
| `set<text>` reads fine but display order changes | `Set` does not guarantee order in the UI | Sort at the presentation layer or choose an appropriate model |
| Converter runs in repository but not in direct driver calls | Raw driver does not use the Spring Data mapping layer | Convert manually or route through Spring Data's mapping API |
| Added converter yet table still has wrong type | Converters are not migrations | Run appropriate DDL/migrations and verify data |

You can enable logging at an appropriate scope to inspect CQL and converter errors; avoid logging secrets, personal data, sensitive values, or full production records. If parameter logging is necessary, use test/sanitized data and rate-limit the output.

## 18. Testing MappingCassandraConverter properly

A unit test for `StringToOrderState` is useful, but not sufficient. It does not prove that entity scanning, constructor binding, the CQL schema, and driver codecs all work together.

### Layer 1 — unit test for bidirectional conversion

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class OrderStateConverterTest {

    private final StringToOrderState reader =
        new StringToOrderState();
    private final OrderStateToString writer =
        new OrderStateToString();

    @Test
    void shouldRoundTripState() {
        OrderState initial = new OrderState("PAID");

        String stored = writer.convert(initial);
        OrderState reloaded = reader.convert(stored);

        assertEquals("PAID", stored);
        assertEquals(initial, reloaded);
    }
}
```

This test checks pure Java logic without requiring Cassandra.

### Layer 2 — integration test saving and reading the entity

On a test Cassandra instance with the `orders_by_id` schema prepared, using the real repository and custom conversions configuration.

Illustrative test body:

```java
OrderKey key = new OrderKey(
    UUID.randomUUID(),
    UUID.randomUUID()
);

OrderRow expected = new OrderRow(
    key,
    new OrderState("PAID"),
    new BigDecimal("125000.50"),
    Instant.parse("2026-11-25T03:00:00Z"),
    Set.of("mobile", "priority")
);

repository.save(expected);

OrderRow actual = repository.findById(key).orElseThrow();

assertEquals(expected.getState(), actual.getState());
assertEquals(expected.getTotalAmount(), actual.getTotalAmount());
assertEquals(expected.getCreatedAt(), actual.getCreatedAt());
assertEquals(expected.getTags(), actual.getTags());
```

This snippet assumes the repository, imports, test context, and test schema are set up; add setup/cleanup and CL configuration appropriate for your environment. If timestamp values are rounded to the precision supported by CQL/driver, compare at the precision supported by the storage type rather than requiring unstorable nanoseconds.

### Layer 3 — verify actual data in CQL

After saving, inspect via `cqlsh` or the driver:

```sql
SELECT state_code, total_amount, created_at, tags
FROM orders_ks.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

This UUID pair is illustrative only; use the newly generated key in your test. The goal is to verify that **Cassandra actually stores `"PAID"` as `text`**, rather than an `OrderState` object or another implicit representation.

### Edge cases to include

- `state_code` has another valid code, such as `NEW`.
- `state_code` is null or missing if schema/data migrations could produce this case.
- `state_code` contains a new code unknown to older versions.
- `tags` is empty, null, or contains multiple elements.
- `total_amount` has fractional digits, large values, or varying scales.
- `created_at` has sub-millisecond precision if the application generates such `Instant` values.
- A row read via the **raw driver** to verify the converter boundary.
- A table and entity with mismatched column names to ensure the test catches mapping errors.
- Writes/reads with a consistency level compatible with the test environment's RF.

## 19. Evaluating performance when mapping many rows

Every row read from Cassandra must be decoded and potentially materialized into an entity. Object creation, type conversion, defensive copying, and complex converters all consume CPU and memory.

However, before optimizing a converter, examine the **query model**:

| Symptom | What to measure first |
| --- | --- |
| List query returns hundreds of thousands of rows | Page size, LIMIT, number of partitions, and returned payload |
| High latency despite simple conversion | Network, replicas, CL, hot partitions, query pattern |
| High JVM CPU during materialization | Profile converter, object allocation, string parsing, collection copies |
| Increased GC when reading large collections | Collection size, projections, entities per page |
| Increasing latency when writing the same data repeatedly | Collection/UDT updates, write amplification, tombstones |
| Mapping slows down when data changes | Schema drift, converter validation/exceptions, and inappropriate retries |

Recommendations:

- Do not place network calls, secondary DB queries, or expensive processing inside `Converter.convert(...)`; converters should be concise and deterministic functions.
- Avoid parsing large JSON payloads from a `text` column on every row when the table model can represent the data using proper CQL types.
- Use projections when an API only needs a subset of data, while ensuring DTO/constructor mapping is correct.
- Choose appropriate page sizes and query limits; Spring Data supports paging via driver mechanisms and corresponding APIs, which does not mean cheap `OFFSET` exists for distributed data.
- Do not use custom converters as a substitute for partition key or index design.

**Data correctness matters more than micro-optimizations.** A converter that silently drops decimal places, shifts timezones, or defaults invalid states can create business bugs far harder to detect than a few milliseconds of processing.

## 20. Practice exercises

### Exercise 1 — find the right processing layer

An application uses `CqlSession.execute(...)` to read a `Row` and calls `row.getString("state_code")`. It has declared `StringToOrderState` in `CassandraCustomConversions`, yet the API still receives a `String`.

**Question:** Is the converter broken?

<details>
<summary>Suggested answer</summary>

There is not enough evidence to conclude the converter is broken. The raw driver path `Row.getString(...)` does not automatically run the full Spring Data entity mapping pipeline. To obtain `OrderState`, invoke the converter explicitly or use a repository/`CassandraTemplate` with configured mapping.

</details>

### Exercise 2 — distinguish CQL column names from properties

The CQL column is `total_amount decimal`. The Java entity has:

```java
@Column("total_amount")
private final BigDecimal totalAmount;
```

The constructor accepts a parameter named `total_amount`.

**Question:** What risk arises?

<details>
<summary>Suggested answer</summary>

Persistence constructor binding typically matches by the **Java persistent property name**, namely `totalAmount`, rather than the column name `total_amount`. Rename the parameter to `totalAmount`, keep `@Column` for column mapping, and ensure parameter metadata is discoverable by the framework.

</details>

### Exercise 3 — choose both conversion directions

An application stores `Temperature` in a `temperature_celsius double` column and wants to avoid using raw `double` directly in Java services.

**Requirement:** Specify the required converter pair.

<details>
<summary>Suggested answer</summary>

A reading converter that accepts a numeric type supported by the driver/Spring Data (such as `Double`) and returns `Temperature`; and a writing converter that accepts `Temperature` and returns `Double`. Mark the directions with `@ReadingConverter` and `@WritingConverter`, register them in `CassandraCustomConversions`, and test both directions. Verify measurement units and avoid unintended rounding.

</details>

### Exercise 4 — schema changed, converter stayed the same

The `orders_by_id` table changes the `state_code` column from `text` to a different representation via migration. The application still uses `Converter<OrderState, String>`.

**Question:** Can simply upgrading the Spring Data Cassandra version fix this?

<details>
<summary>Suggested answer</summary>

No. The actual CQL type, driver codec, and writing converter must agree. You must design a data/schema migration, update the converter pair accordingly, and run integration tests. Upgrading the framework version does not automatically infer business conversions between representations.

</details>

### Exercise 5 — null values on update

A service loads an entity, sets a property to `null`, and calls `save`. A developer assumes any null field means "leave unchanged" in Cassandra.

**Question:** Is that assumption guaranteed to be true?

<details>
<summary>Suggested answer</summary>

No. Null semantics in CQL writes differ from UNSET; writing null may represent deleting the column and creating a tombstone depending on the statement, driver, and framework. Verify how your version's repository/template binds nulls and test data before and after an update. Do not infer behavior merely from a Java property being nullable.

</details>

## 21. Checklist when using MappingCassandraConverter

- [ ] Known the actual CQL columns and types of the table, not just Java property names.
- [ ] Entities are scanned and mapped properly with `@Table`, `@PrimaryKey`, `@PrimaryKeyColumn`, and `@Column`.
- [ ] Distinguished the driver codec layer from the Spring Data custom conversions layer.
- [ ] Common CQL types are represented with appropriate Java types, especially `BigDecimal` and `Instant`.
- [ ] Custom domain types have reading/writing converters with accurate source and target types.
- [ ] Converters are properly registered in `CassandraCustomConversions` and the application's wiring.
- [ ] Constructors/`@PersistenceCreator` accept all required properties; parameter names have proper metadata.
- [ ] Non-null rules, legacy data handling, and forward compatibility of domain values are defined.
- [ ] Collections, UDTs, and tuples are tested against the actual schema/driver/framework if used.
- [ ] Verified symmetry of read/write conversions and actual stored data in Cassandra.
- [ ] Do not assume raw `CqlSession` automatically applies Spring Data converters.
- [ ] Do not use converters to solve filtering, sorting, partition keys, or consistency levels.
- [ ] Understood the difference between null, UNSET, and tombstone behavior on writes.
- [ ] Have repository/`CassandraTemplate` integration tests, including nulls, mapping mismatches, and boundary data types.
- [ ] When changing CQL types or read models, have appropriate migrations and backfills.
- [ ] Measured page size, row count, latency, and CPU before optimizing converters.

**Key takeaway:** `MappingCassandraConverter` bridges **Spring Data entity metadata** with **CQL values provided by the driver**. It handles column ↔ property mapping and coordinates configured converters, while driver codecs handle data representation at the CQL layer. Using both layers properly lets repositories and `CassandraTemplate` return meaningful domain objects; using proper schemas, partition keys, paging, and consistency levels enables applications to access Apache Cassandra efficiently and accurately in a distributed environment.
