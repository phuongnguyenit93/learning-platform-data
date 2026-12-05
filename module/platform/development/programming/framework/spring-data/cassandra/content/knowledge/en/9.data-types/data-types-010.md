# Enums, Domain Value Types, and Storage Representations in Spring Data Cassandra

In Java domain models, we frequently use `enum`, `Money`, `CurrencyCode`, `OrderStatus`, or `ShippingAddress` to express meaningful data. However, **Apache Cassandra has no native CQL `ENUM` type** and does not enforce the invariants of those Java types automatically. Before Spring Data Cassandra writes an entity, each domain value must be converted into a **storage representation compatible with the CQL schema**.

This lesson belongs to the **Data Types** chapter of the **SPRING_DATA_CASSANDRA** module. The focus is on choosing CQL types for enums and value objects, converting data with Spring Data, preserving compatibility as domain rules evolve, and preventing type choices from breaking partition-key queries. Examples target Java 17+, modern Spring Data Cassandra, and mainstream Apache Cassandra; exact API details may vary across versions.

## 1. From Domain Model to Cassandra Storage

An order system contains concepts such as:

- **Status:** `PENDING`, `PAID`, and `CANCELLED` form a named set of values, well suited for a Java `enum`.
- **Amount:** an exact decimal value; `double` should never represent money.
- **Currency:** a code such as `VND` or `USD`, requiring format/domain validation.
- **Shipping address:** a group of related fields placed in multiple columns or a user-defined type (UDT).

Data flow when using `CassandraRepository` or `CassandraTemplate`:

```mermaid
flowchart LR
    APP["Java Domain Value"] --> MAP["Spring Data Cassandra mapping / converters"]
    MAP --> DRIVER["Java driver / CQL codec"]
    DRIVER --> CQL["CQL Column: text, decimal, date, UDT..."]
    CQL --> BACK["Read CQL and convert back"]
    BACK --> APP
```

Separate four distinct decisions:

| Decision | Example | Impact |
| --- | --- | --- |
| Java type | `OrderStatus`, `CurrencyCode`, `BigDecimal` | Clarity and invariants at the business layer. |
| CQL representation | `text`, `int`, `decimal`, `frozen<shipping_address>` | Compatibility and constraints enforced by Cassandra. |
| Conversion strategy | Converters or UDT mapping | Bidirectional read/write and handling unrecognized values. |
| Table model | `orders_by_id`, `orders_by_status_day` | Which queries are efficient, which partitions become hot, and how paging works. |

A great converter cannot fix a schema with the wrong partition key. Conversely, picking the right partition key does not ensure enums or monetary amounts convert cleanly if Java and CQL types disagree.

## 2. CQL Has No `ENUM`: Choose `text` or `int`?

Suppose Java defines:

```java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
```

Status can be stored in several ways:

| CQL Representation | Stored Example | Pros | Risks |
| --- | --- | --- | --- |
| `text` or `varchar` holding the Java enum name | `"PENDING"`, `"PAID"` | Human-readable and easy to inspect in CQL. | Renaming an enum constant breaks reading legacy data. |
| `text` holding a stable domain code | `"pending"`, `"paid"` | Decouples storage codes from source identifiers; suits multi-client systems. | Requires explicit mapping rules and code governance. |
| `int` holding a predefined numeric code | `10`, `20`, `30` | Compact representation when data contracts define numeric codes. | Harder to read directly; never confuse with enum ordinal. |
| `int` holding `ordinal()` | `0`, `1`, `2` | Minimal initial code. | **Extremely fragile:** reordering or inserting enum constants silently changes the meaning of stored numbers. |

In particular, never store `OrderStatus.ordinal()`. If code `1` originally meant `PAID`, and a developer later inserts another enum constant before it, legacy rows silently decode into the wrong status with zero syntax errors.

Cassandra **does not restrict** a `text` column's contents to the values of your Java enum. Another CQL client with `MODIFY` privileges could still write `"refunded_later"` or `"Piad"`. Enforce validation in the application layer and govern the data contract across clients.

### Default Recommendation

For domain status fields that may evolve over time, prefer **`text` holding a stable code** such as `"pending"` or `"paid"`. The code is the data contract; the Java constant name is an implementation detail. When a system already standardizes on stable `int` codes followed by all consumers, `int` remains valid.

## 3. Designing Enums with Stable Storage Codes

Avoid letting `enum.name()` accidentally become the storage protocol if the domain needs the freedom to rename Java constants.

```java
import java.util.Arrays;

public enum OrderStatus {
    PENDING("pending"),
    PAID("paid"),
    CANCELLED("cancelled");

    private final String storageCode;

    OrderStatus(String storageCode) {
        this.storageCode = storageCode;
    }

    public String storageCode() {
        return storageCode;
    }

    public static OrderStatus fromStorageCode(String code) {
        return Arrays.stream(values())
            .filter(status -> status.storageCode.equals(code))
            .findFirst()
            .orElseThrow(() -> new IllegalArgumentException(
                "Unknown order status code: " + code));
    }
}
```

Here:

- `PENDING` is the Java constant name; `"pending"` is the representation stored in Cassandra.
- You can rename Java constants during refactoring while keeping `storageCode` and persisted data intact.
- `fromStorageCode` handles reads and **fails intentionally** on unknown codes rather than silently mapping to an incorrect status.

Table example:

```sql
-- Assume the commerce keyspace already exists.
CREATE TABLE commerce.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    total_amount decimal,
    currency_code text,
    created_at timestamp
);

INSERT INTO commerce.orders_by_id (
    order_id, customer_id, status, total_amount,
    currency_code, created_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    'pending',
    125000.00,
    'VND',
    '2026-11-25T09:00:00Z'
);
```

In CQL, `status` is `text` and `'pending'` is a string literal. `total_amount` uses `decimal` for exact decimal precision without binary floating-point rounding errors. `currency_code` is its own column because **a monetary amount is incomplete without its currency**.

## 4. Mapping Enums in Spring Data Cassandra

In a Spring Data Cassandra application, you can explicitly convert `OrderStatus` to `String` on write and back on read. This avoids relying on default framework behavior across versions when the storage contract mandates stable codes.

### 4.1. Bidirectional Converters

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class OrderStatusWriteConverter
        implements Converter<OrderStatus, String> {

    @Override
    public String convert(OrderStatus source) {
        return source.storageCode();
    }
}
```

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class OrderStatusReadConverter
        implements Converter<String, OrderStatus> {

    @Override
    public OrderStatus convert(String source) {
        return OrderStatus.fromStorageCode(source);
    }
}
```

`@WritingConverter` and `@ReadingConverter` clarify conversion direction so Spring Data never mistakes a reading converter for a writing converter. Each class can live in its own Java file in a real application.

### 4.2. Registering `CassandraCustomConversions`

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration(proxyBeanMethods = false)
public class CassandraValueConversionConfig {

    @Bean
    public CassandraCustomConversions cassandraCustomConversions() {
        return new CassandraCustomConversions(List.of(
            new OrderStatusWriteConverter(),
            new OrderStatusReadConverter()
        ));
    }
}
```

This configuration illustrates a Spring Data Cassandra setup. If the project already defines `CassandraCustomConversions` or extends `AbstractCassandraConfiguration`, **merge these converters into the existing configuration** rather than registering conflicting beans. Check converter registration hooks and existing converters for your exact Spring Data version.

### 4.3. Entity Mapping

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderEntity {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("status")
    private OrderStatus status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @Column("currency_code")
    private String currencyCode;

    @Column("created_at")
    private Instant createdAt;

    public OrderEntity() {}

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID orderId) { this.orderId = orderId; }
    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID customerId) { this.customerId = customerId; }
    public OrderStatus getStatus() { return status; }
    public void setStatus(OrderStatus status) { this.status = status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal amount) { this.totalAmount = amount; }
    public String getCurrencyCode() { return currencyCode; }
    public void setCurrencyCode(String code) { this.currencyCode = code; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant time) { this.createdAt = time; }
}
```

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderRepository
        extends CassandraRepository<OrderEntity, UUID> {
}
```

Data path:

```text
Java:   OrderStatus.PAID
           |
           v
Spring: OrderStatusWriteConverter
           |
           v
CQL:    text 'paid'
           |
           v
Spring: OrderStatusReadConverter
           |
           v
Java:   OrderStatus.PAID
```

When `repository.save(order)` runs, the mapper invokes the write converter for `status`; when `repository.findById(id)` runs, it invokes the read converter. `CassandraTemplate` uses the same configured entity metadata and conversion service.

**Note:** `@Column("status")` only sets the **column name**; it does not declare valid enum values or choose `text` vs. `int`. The CQL schema and converters determine what gets sent to the driver.

## 5. Value Objects: Domain Types Carrying Invariants

A value object represents a value through its **meaning and invariants**, typically without an independent identity like an entity. For example, `CurrencyCode` must always have three uppercase letters; `Money` pairs an amount with a currency code.

In Java 17:

```java
import java.util.Locale;

public record CurrencyCode(String value) {

    public CurrencyCode {
        if (value == null || !value.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException(
                "Currency code must have three uppercase letters");
        }
    }

    public static CurrencyCode of(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Currency code is required");
        }
        return new CurrencyCode(raw.toUpperCase(Locale.ROOT));
    }
}
```

The check above validates **format** only; it does not verify that the code belongs to the business's supported currencies. If needed, validate against standard ISO codes or a supported-currency catalog.

Converters for a value object stored in a **single `text` column**:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;
import org.springframework.data.convert.ReadingConverter;

// Each public type can be placed in its own file.
@WritingConverter
public final class CurrencyWriteConverter
        implements Converter<CurrencyCode, String> {

    @Override
    public String convert(CurrencyCode source) {
        return source.value();
    }
}

@ReadingConverter
public final class CurrencyReadConverter
        implements Converter<String, CurrencyCode> {

    @Override
    public CurrencyCode convert(String source) {
        return new CurrencyCode(source);
    }
}
```

When using `CurrencyCode` instead of `String` in an entity, register **both converters** in the existing `CassandraCustomConversions` bean. A converter from `CurrencyCode` to `String` cannot create an extra column to store the amount; that belongs to data modeling.

### Multi-Attribute Value Objects Cannot Be Arbitrarily Forced into One Column

Suppose:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record Money(BigDecimal amount, CurrencyCode currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount must be non-negative");
        }
    }
}
```

Two common representations exist:

1. **Split into separate columns** `total_amount decimal` and `currency_code text`. Very readable in CQL and flexible across query-driven tables. Services reconstruct `Money` from the two columns when mapping from persistence models to domain models.
2. **Use a UDT** with fields `amount` and `currency_code` if you want to encapsulate a structure stored as a single Cassandra value. This requires a UDT schema, appropriate mapping/codecs, and an evolution plan.

Never store money using `double` or `float` when business logic requires exact decimal math. CQL `decimal` aligns with Java `BigDecimal`, while **rounding rules, decimal places, bounds, and unit conversions** remain business-layer responsibilities.

## 6. When to Use a UDT to Store a Group of Values

Apache Cassandra supports **user-defined types (UDTs)**: named structures holding predefined CQL fields. UDTs suit tightly coupled groups of values attached to a row, such as a shipping address.

```sql
-- Assume the commerce keyspace is active.
CREATE TYPE commerce.shipping_address (
    line1 text,
    city text,
    country_code text
);

CREATE TABLE commerce.orders_with_shipping (
    order_id uuid PRIMARY KEY,
    status text,
    shipping_address frozen<shipping_address>
);

INSERT INTO commerce.orders_with_shipping (
    order_id, status, shipping_address
) VALUES (
    33333333-3333-3333-3333-333333333333,
    'pending',
    {line1: '12 Nguyen Hue', city: 'HCM', country_code: 'VN'}
);
```

`frozen<shipping_address>` stores the field group as one value updated wholesale: to change a single component, the application normally supplies the **complete new UDT value**. Atomicity and field-level operations on non-frozen UDTs vary by version and schema, so distinguish the two models clearly during design.

In Spring Data Cassandra, map this type using `@UserDefinedType` and `@Field`:

```java
import org.springframework.data.cassandra.core.mapping.Field;
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("shipping_address")
public class ShippingAddress {

    @Field("line1")
    private String line1;

    @Field("city")
    private String city;

    @Field("country_code")
    private String countryCode;

    public ShippingAddress() {}

    public String getLine1() { return line1; }
    public void setLine1(String line1) { this.line1 = line1; }
    public String getCity() { return city; }
    public void setCity(String city) { this.city = city; }
    public String getCountryCode() { return countryCode; }
    public void setCountryCode(String countryCode) {
        this.countryCode = countryCode;
    }
}
```

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_with_shipping")
public class OrderWithShipping {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private OrderStatus status;

    @Column("shipping_address")
    private ShippingAddress shippingAddress;

    public OrderWithShipping() {}

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID orderId) { this.orderId = orderId; }
    public OrderStatus getStatus() { return status; }
    public void setStatus(OrderStatus status) { this.status = status; }
    public ShippingAddress getShippingAddress() { return shippingAddress; }
    public void setShippingAddress(ShippingAddress address) {
        this.shippingAddress = address;
    }
}
```

In this example, the `status` enum continues using the converters from Section 4, while `shipping_address` uses UDT mapping. You do not need a `ShippingAddress -> String` converter to serialize the address as JSON once the schema chooses a UDT.

### UDT or Multiple Flat Columns?

| Criterion | Multiple Flat Columns | UDT |
| --- | --- | --- |
| Queries | Easy to select individual columns and design access paths. | Expresses nested structure; field-level ops depend on frozen/non-frozen. |
| Java mapping | Entity holds attributes directly. | Uses `@UserDefinedType` for the nested type. |
| Schema evolution | Adding new columns is relatively simple, still checking compatibility. | Changing a UDT requires checking `ALTER TYPE`, client/driver, and version limits. |
| Updates | Columns can be updated independently. | With `frozen`, usually replaces the whole value. |
| Best suited for | Attributes read/edited independently, favoring simplicity. | Cohesive structured value groups sharing the record's lifecycle. |

Never choose a UDT merely to imitate relational entities or reduce Java file counts. Cassandra data modeling still starts from queries and partition keys.

## 7. Watch Out for Status in Partition Keys and Querying by Enum

A common mistake is storing `status text` and expecting to find all `paid` orders via:

```sql
-- With orders_by_id having PRIMARY KEY (order_id), this is not
-- an efficient single-partition query path.
SELECT * FROM commerce.orders_by_id
WHERE status = 'paid';
```

Without an appropriate index or secondary access model, Cassandra cannot route this query like an `order_id` lookup. Spring Data repositories and enum converters **do not create indexes or change partition keys**.

If the business needs "the 50 most recent `paid` orders for a tenant/day," design a dedicated read table:

```sql
CREATE TABLE commerce.orders_by_tenant_status_day (
    tenant_id text,
    status text,
    order_day date,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_amount decimal,
    PRIMARY KEY ((tenant_id, status, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Read path:

```sql
SELECT created_at, order_id, customer_id, total_amount
FROM commerce.orders_by_tenant_status_day
WHERE tenant_id = 'store-42'
  AND status = 'paid'
  AND order_day = '2026-11-25'
LIMIT 50;
```

**Critical trade-off:** when `status` is part of the partition key, transitioning an order from `pending` to `paid` means **moving the row to a different partition**—you cannot simply `UPDATE` a primary key in place. The application must maintain the read table via appropriate writes/deletes by key, handling retries and temporary divergence across tables. Additionally, low-cardinality status/day combinations can create a **hot partition** for high-traffic tenants; introduce bucketing when real metrics demand it.

Therefore, enum coding and column placement in the primary key must be decided alongside **query-driven table design**, not solely inside Java classes.

## 8. Evolving Enums Safely When Data Already Exists

Suppose v1 of an application only knows `pending` and `paid`. Version v2 introduces `refunded`. During a rolling deployment, v1 and v2 instances read the same table simultaneously. If v1's converter **throws an exception on unknown codes**, rows created by v2 will cause v1 reads to fail.

A phased rollout strategy:

1. **Expand readers first:** deploy code across all readers that recognizes the new code or applies an explicit unknown-value policy.
2. **Enable writing the new value later:** allow producers to write `refunded` only once all readers support it.
3. **Monitor compatibility:** track unknown-code occurrences, mapping error rates, and active versions.
4. **Clean up legacy code:** remove compatibility branches or legacy values only after every client has migrated.

### Throw an Exception or Use an `UNKNOWN` Status?

| Strategy | When Appropriate | Risk |
| --- | --- | --- |
| **Fail fast** with an exception | Closed domain state where an unknown code indicates a serious system error. | During rolling deployments, older readers fail on rows written by newer writers. |
| **`UNKNOWN` sentinel** | UI can display "unrecognized status" and keep operating. | Risks losing the **original code** if accidentally written back as `unknown`. |
| **Open value type** preserving raw code | Multi-version/multi-client integrations needing lossless round-trips of unknown codes. | Higher domain complexity; each business action must decide how to handle unknown codes. |

When unknown codes must be preserved intact, a plain `enum` falls short. Consider a value object like `OrderStatusCode(String raw)` paired with domain recognition for known codes. If you must map to an `UNKNOWN` sentinel on read, ensure it is never written back to Cassandra in place of the original code unintentionally.

### Migrating When `enum.name()` or `ordinal()` Is Already Stored

Suppose a legacy system wrote `"PENDING"` into `text` and wants to migrate to `"pending"`:

1. Update readers to accept both `"PENDING"` and `"pending"`.
2. Once all readers are compatible, switch writers to `"pending"`.
3. Backfill old rows within controlled scope and throughput limits, mindful of TTL/timestamps, consistency, and I/O cost.
4. Monitor until zero legacy-coded rows remain before removing the legacy read branch.

If ordinals `0`, `1`, `2` were stored, lock down the historical mapping explicitly and never guess from the **current** enum order. Changing a column from `int` to `text` is not always possible via a simple `ALTER TABLE`; many cases require a new column/table and data migration.

## 9. Nulls, TTL, and Invalid Data

Enum and value object conversions must handle missing values explicitly:

- **An absent column** in Cassandra typically reads as `null` in Java. Converters do not necessarily receive `null` inputs; verify mapping behavior and business constraints.
- Writing `null` to a column can act as a delete/tombstone depending on the operation; it is not the string `"null"`.
- With **TTL**, data can expire and become absent; `@NotNull` or required constructor checks in Java do not stop TTLs from expiring rows.
- `BigDecimal` and `decimal` preserve decimal digits, yet do not verify that an order has a valid currency, positive amount, or required decimal scale.
- Date/time types like `Instant` and CQL `timestamp` require clear time-zone and precision rules; absolute instants and business dates are distinct concepts.

When reading legacy rows missing `currency_code`, instead of defaulting to `USD` for coding convenience, establish the data contract: valid default, reject invalid data, or backfill. This prevents silent business-layer corruption.

## 10. Testing Mappings and Operations

Never conclude a mapping is valid simply because the application starts up. Test writes, reads, and invalid inputs.

| Test | Action | Expected Result |
| --- | --- | --- |
| Enum round-trip | `OrderStatus.PAID` → write → read | Java value is `PAID`; CQL holds `'paid'`. |
| Renaming Java constant | Keep `storageCode`, refactor constant name | Historical rows still deserialize cleanly once converter is updated. |
| Unknown code | Read `'refunded'` with an older reader | Matches designed behavior: throws or retains raw code. |
| Valid value object | `CurrencyCode.of("vnd")` | Stores `'VND'` when normalization rules permit. |
| Invalid value object | Read `'V-N'` | Raises validation error instead of silently mutating the code. |
| Currency amount | Write `BigDecimal("125000.00")` | Reads back accurately per domain arithmetic rules. |
| UDT | Write and read `ShippingAddress` | Correct fields and frozen/non-frozen update behavior. |
| Direct CQL | Query by `order_id` key | Matches repository output and schema. |

Example converter-level unit test **without needing a running Cassandra**:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderStatusConverterTest {

    private final OrderStatusWriteConverter writer =
        new OrderStatusWriteConverter();

    private final OrderStatusReadConverter reader =
        new OrderStatusReadConverter();

    @Test
    void preservesStableCodeAcrossRoundTrip() {
        assertEquals("paid", writer.convert(OrderStatus.PAID));
        assertEquals(OrderStatus.PAID, reader.convert("paid"));
    }

    @Test
    void rejectsUnknownPersistedCode() {
        assertThrows(IllegalArgumentException.class,
            () -> reader.convert("unrecognized"));
    }
}
```

This test verifies **application-written converters**, not that Spring Data actually registered them or that the Java Driver writes the right column. Complete verification requires **integration tests** against a Cassandra instance matching your target version: create the schema, write via repository/template, inspect actual CQL data, and read it back.

### Checklist Before Introducing a New Type

1. What invariants does the domain type enforce (e.g., valid statuses, currency codes, non-negative amounts)?
2. Which CQL type represents the data accurately (`text`, `int`, `decimal`, UDT)?
3. Are **bidirectional** converters registered in the right context and handling unknown codes/`null`?
4. Can existing tables or older application versions read records written by the new writer?
5. Do status or currency values appear in a **partition key** or query predicates needing table redesign?
6. Do you need migrations, backfills, load tests, retry handling, or multi-table consistency mechanisms?
7. Do you have schema checks, round-trip tests, and post-deploy mapping error metrics?

## 11. Case-Study Exercises

**Scenario A — Order Status:** Team A stores `OrderStatus.ordinal()` in CQL `int`. They want to insert `ON_HOLD` between `PENDING` and `PAID` in the Java enum. What happens to persisted rows? Propose a fix for new data and a plan for reading legacy rows.

**Scenario B — Monetary Values:** Team B creates `Money(BigDecimal amount, CurrencyCode currency)` but stores only `amount decimal`. What data is missing? When should you use two separate columns vs. a UDT?

**Scenario C — Querying by Status:** An endpoint searches for all `paid` orders, yet the table only has `PRIMARY KEY (order_id)`. Why doesn't adding an `OrderStatus -> String` converter make this query efficient? How should you design a query-serving table if you must fetch 50 orders for a tenant/day?

**Scenario D — Rolling Deployment:** Reader v1 only recognizes `pending`/`paid`; writer v2 starts writing `refunded`. Why can errors appear in v1, and in what order should changes deploy?

**Suggested Answers:**

1. `ordinal()` shifts meaning whenever enum order changes; use stable storage codes, and migrate legacy integers using the historical mapping rather than the new enum order.
2. Currency is missing; two columns suit independent access and filtering, while a UDT suits a cohesive structure sharing one lifecycle. Money always requires explicit rounding, precision, and unit validation.
3. Converters only change a single cell's representation; they never create partition keys or indexes. Design `orders_by_tenant_status_day` or another query-matched table while handling status transitions across partitions.
4. Reader v1 fails on unknown codes if its converter is strict. Expand readers first, enable the new writer afterward, and drop legacy compatibility last.

**Key takeaway:** Enums and value objects express **domain meaning in Java**, while Cassandra persists the **chosen CQL type**. Use stable storage codes instead of ordinals, implement intentional bidirectional conversions, enforce domain invariants, and evaluate long-term compatibility alongside query-driven table design. Whether using `CassandraRepository` or `CassandraTemplate`, data integrity depends on converters, schema, partition keys, and deployment order together.
