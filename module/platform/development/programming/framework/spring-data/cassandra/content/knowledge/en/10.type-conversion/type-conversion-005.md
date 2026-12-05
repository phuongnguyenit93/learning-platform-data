# Converting Domain Value Types to CQL Types in Spring Data Cassandra

## 1. The problem: Java has value objects, Cassandra has storage types

In **Spring Data Cassandra**, Java applications often use types that express business semantics, such as `OrderAmount`, `CurrencyCode`, `CustomerCode`, or `Measurement`. Those types have their own instantiation, comparison, and validation rules. Meanwhile, **Apache Cassandra** stores each column using a CQL type such as `decimal`, `text`, `uuid`, `timestamp`, or a user-defined type (UDT).

For example, an invoicing domain wants to store **a total amount of 125000.50 VND**:

- In Java, `OrderAmount` encapsulates `BigDecimal` and precision rules; `CurrencyCode` ensures currency codes follow a consistent format.
- In Cassandra, the table may store `total_amount decimal` and `currency_code text`.
- On save, Spring Data must convert from **value object → a value CQL/the driver can write**.
- On read, Spring Data must convert from **CQL/driver value → a validated value object**.

That is the job of **type conversion**, typically handled by default conversion mechanisms or **custom converters** in Spring Data Cassandra. This lesson focuses on **converting domain value types to CQL types**, part of the **Type Conversion** chapter of the `SPRING_DATA_CASSANDRA` module.

After this lesson, you will be able to:

1. Identify when the default mapper is sufficient and when to write converters.
2. Design a **write and read** converter pair for a value object.
3. Register converters in `CassandraCustomConversions` and use them with entities, repositories, and `CassandraTemplate`.
4. Preserve numeric precision, units, timezones, `null` values, and key identities.
5. Test Java ↔ CQL **round trips**, while recognizing problems conversion **cannot solve**, such as bad partition keys, consistency, or improper paging.

## 2. Distinguishing the three data conversion layers

~~~mermaid
flowchart LR
    A[Java Entity: OrderAmount] --> B[Spring Data Cassandra Mapping Converter]
    B --> C[Underlying Java value: BigDecimal]
    C --> D[Java driver and CQL codec]
    D --> E[(Cassandra: decimal)]
    E --> D
    D --> C
    C --> B
    B --> A
~~~

| Layer | Responsibility | Example |
| --- | --- | --- |
| **Domain/value object** | Expresses business invariants and semantics | `OrderAmount` must be normalized to 2 decimal places |
| **Spring Data mapping/conversion** | Maps entity fields, converts objects to Java types understood by the driver | `OrderAmount` ↔ `BigDecimal` |
| **Java driver codec** | Encodes/decodes Java values to/from the CQL wire protocol | `BigDecimal` ↔ CQL `decimal` |

Annotations `@Table`, `@Column`, and `@PrimaryKey` tell Spring Data **which table and column to store in**. The `@CassandraType` annotation can specify the **desired CQL type** for a property. Custom converters tell Spring Data **how to transform a custom Java type into a storage value and back**.

These components are **not synonymous**:

- `Converter<OrderAmount, BigDecimal>` solves the **domain object ↔ underlying Java type** transformation at the Spring Data layer.
- `@CassandraType(type = CassandraType.Name.DECIMAL)` indicates the **CQL `decimal` type** of the column.
- The driver codec manages how `BigDecimal` is represented in the Cassandra protocol. You usually **do not need to write a custom codec** when the storage type is already supported by the driver.
- CQL statements executed directly via `CqlSession` normally use **driver codecs**, without automatically applying custom `MappingCassandraConverter` converters as happens when saving entities through repositories or templates.

This distinction matters when an application uses `CassandraRepository`, `CassandraTemplate`, and direct CQL simultaneously.

## 3. Common Java and CQL type mappings

Before adding a custom converter, check the built-in mapping support in your versions of Spring Data Cassandra and the driver.

| CQL | Common Java type | What to watch out for |
| --- | --- | --- |
| `text` / `varchar` | `String` | Data with business normalization/validation rules should be wrapped in a domain value object |
| `ascii` | `String` | ASCII strings only; do not use for accented Vietnamese names |
| `boolean` | `Boolean` | Distinguish `false` from `null` if the business needs an "unknown" state |
| `int` | `Integer` | 32-bit integer range |
| `bigint` | `Long` | 64-bit integer range; do not confuse with Java `BigInteger` |
| `varint` | `BigInteger` | Variable-length integer; evaluate size and storage |
| `decimal` | `BigDecimal` | Preserves decimal digits; avoid routing money through `double` |
| `float` / `double` | `Float` / `Double` | Floating-point numbers; unsuitable for exact financial requirements |
| `uuid` | `UUID` | Standard UUID identifier type |
| `timeuuid` | `UUID` with appropriate version rules | Use valid time UUIDs; do not treat random v4 UUIDs as timeuuid |
| `date` | `LocalDate` | Calendar date without time or timezone |
| `time` | `LocalTime` | Time of day without date or timezone |
| `timestamp` | `Instant` or mapper-supported temporal type | CQL timestamp has millisecond precision; check conversion rules |
| `blob` | `ByteBuffer` / `byte[]` as supported | Control size, defensive copies of mutable buffers, and codec handling |
| `list<text>`, `set<uuid>`, `map<text,text>` | `List<String>`, `Set<UUID>`, `Map<String,String>` | Element types and collection sizes must fit the access pattern |
| `frozen<address_type>` | Java `@UserDefinedType` class | UDTs have their own schema in the keyspace; converters and mappings must align |

**Do not define a converter just to turn `BigDecimal` into `String` and store it as `text`** if the data still needs numeric comparisons or queries in CQL. The storage type governs query semantics and operations. For instance, lexicographical order of `"100"` and `"20"` differs from numeric order.

## 4. Start from a query-driven schema

Suppose the application needs to look up orders **by ID**:

~~~sql
-- Inside a keyspace prepared for the test topology.
CREATE TABLE IF NOT EXISTS orders_by_id (
    order_id uuid PRIMARY KEY,
    total_amount decimal,
    currency_code text,
    state text,
    created_at timestamp
);
~~~

This schema reflects deliberate choices:

1. `order_id` is the primary key, used to retrieve a specific order.
2. `total_amount` uses **`decimal`**, suitable for monetary data requiring exact precision.
3. `currency_code` uses `text` because it is a **code**, not used for arithmetic.
4. `state` illustrates a business status; it can map to `String` or another value object.
5. `created_at` uses `timestamp`, appropriate for storing a **point in time**.

In a system that needs to list orders by customer and date, a separate table such as `orders_by_customer_day` with an appropriate partition key may be required. **Type converters do not create indexes, select partition keys, or fix poorly modeled CQL queries.**

A `Money` type containing both amount and currency can be an **aggregate value object** at the domain layer. However, our sample table stores them in **two columns**. A converter like `Converter<Money, BigDecimal>` **does not automatically split one object into two columns**; we will model the two components as **two mapped fields**. If a single column holding a structure is desired, consider a UDT and `@UserDefinedType` with a matching schema.

## 5. Designing immutable domain value objects

### 5.1. Amount: enforcing precision at construction time

The class below stores monetary amounts with **2 decimal places**. This is an **illustrative application rule**, not a universal rule across all currencies; many systems have currencies or measurement units with different decimal places.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class OrderAmount {
    private final BigDecimal value;

    public OrderAmount(BigDecimal value) {
        Objects.requireNonNull(value, "value");
        // Reject values with extra significant digits instead of silently rounding.
        this.value = value.setScale(2, RoundingMode.UNNECESSARY);
    }

    public BigDecimal value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderAmount)) return false;
        OrderAmount that = (OrderAmount) other;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
~~~

**Why use `setScale(2, RoundingMode.UNNECESSARY)`?** It accepts `125.5` as `125.50` while rejecting `125.555`, since reducing to two decimal places would lose data. After normalization, `BigDecimal.equals` and `hashCode` remain consistent with the value object's scale rule. If business rules require rounding, apply an **explicit rounding policy before constructing the value object**, rather than rounding silently inside a converter.

The class has no setters and keeps `BigDecimal` immutable. Negative amounts may be valid for refunds or adjustment entries; if the business forbids negative numbers, add that check in the **domain constructor** rather than assuming it universally.

### 5.2. CurrencyCode: canonicalizing codes

~~~java
import java.util.Locale;
import java.util.Objects;

public final class CurrencyCode {
    private final String value;

    public CurrencyCode(String raw) {
        Objects.requireNonNull(raw, "raw");
        String normalized = raw.trim().toUpperCase(Locale.ROOT);
        if (!normalized.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException(
                "Currency code must be three ASCII letters");
        }
        this.value = normalized;
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof CurrencyCode)) return false;
        return value.equals(((CurrencyCode) other).value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
~~~

Checking `[A-Z]{3}` only validates **format**; it **does not guarantee the code is a valid ISO 4217 code**. If you need to validate against an allowed set, use an official registry or application-managed catalog data. Turning `"vnd"` into `"VND"` is the domain's canonicalization policy.

### 5.3. Why convert from value objects instead of passing Strings everywhere?

If every service operates directly on `String currency` and `BigDecimal amount`, validation or normalization is easily forgotten. Encapsulating rules inside constructors guarantees that every path creating values—including database reads—enforces the **same domain definition**. Conversion then has the sole responsibility of translating validated values to/from underlying types.

## 6. Writing read/write converter pairs in Spring Data

Spring Data supports the `org.springframework.core.convert.converter.Converter<S,T>` interface. Two annotations mark direction:

- **`@WritingConverter`:** used when **writing** a domain object to a Cassandra-compatible value.
- **`@ReadingConverter`:** used when **reading** a value from Cassandra into a domain object.

### 6.1. Converting OrderAmount ↔ BigDecimal

~~~java
import java.math.BigDecimal;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class OrderAmountWritingConverter
        implements Converter<OrderAmount, BigDecimal> {

    @Override
    public BigDecimal convert(OrderAmount source) {
        return source.value();
    }
}

@ReadingConverter
public final class OrderAmountReadingConverter
        implements Converter<BigDecimal, OrderAmount> {

    @Override
    public OrderAmount convert(BigDecimal source) {
        return new OrderAmount(source);
    }
}
~~~

**Write direction:** `OrderAmount(BigDecimal("125000.50"))` → `BigDecimal("125000.50")` → CQL `decimal`.

**Read direction:** CQL `decimal` → `BigDecimal("125000.50")` → `OrderAmount`. The domain constructor continues enforcing scale checks and validation.

If legacy data has a scale or range **violating the new rules**, reading may throw an exception when constructing `OrderAmount`. This is a **data incompatibility signal** requiring a migration or legacy handling strategy; do not silently catch the exception and substitute `0`.

### 6.2. Converting CurrencyCode ↔ String

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class CurrencyCodeWritingConverter
        implements Converter<CurrencyCode, String> {

    @Override
    public String convert(CurrencyCode source) {
        return source.value();
    }
}

@ReadingConverter
public final class CurrencyCodeReadingConverter
        implements Converter<String, CurrencyCode> {

    @Override
    public CurrencyCode convert(String source) {
        return new CurrencyCode(source);
    }
}
~~~

If the database previously stored `"vnd"`, `CurrencyCodeReadingConverter` normalizes it to `"VND"`. This normalizes the value object in memory, yet **does not automatically update existing stored data in Cassandra**. Requirements such as filtering explicitly on `currency_code = 'VND'` must still account for raw stored data if inconsistent codes ever existed.

### 6.3. Why declare converter directions explicitly?

For pairs between simple types and domain objects, Spring Data can struggle to infer direction if multiple conversions involve native types like `String` or `BigDecimal`. `@ReadingConverter` and `@WritingConverter` clarify intent and reduce the risk of the framework applying a conversion in an unintended direction. When multiple value objects convert from `String`, the **property's target type** distinguishes which reading converter applies; always test the actual entity fields.

## 7. Registering converters in CassandraCustomConversions

Defining converter classes alone is not enough; Spring Data Cassandra must know about them when creating **`MappingCassandraConverter`**. A common registration pattern is declaring a `CassandraCustomConversions` bean.

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration(proxyBeanMethods = false)
public class DomainCassandraConversionsConfig {

    @Bean
    public CassandraCustomConversions cassandraCustomConversions() {
        return new CassandraCustomConversions(List.of(
            new OrderAmountWritingConverter(),
            new OrderAmountReadingConverter(),
            new CurrencyCodeWritingConverter(),
            new CurrencyCodeReadingConverter()
        ));
    }
}
~~~

This example shows a common registration pattern in Spring Data Cassandra. **Construction APIs and how Spring Boot integrates custom conversions beans can change across versions**: check your project's Spring Boot/Spring Data Cassandra version and verify with an integration test. If the project already defines a `CassandraCustomConversions` bean, **add new converters to the shared configuration** instead of declaring a duplicate bean or overwriting active converters.

If the application manually defines `MappingCassandraConverter` or multiple `CassandraTemplate` beans, ensure **the right converter instance is attached to the right mapping converter/template**. Having multiple sessions to different keyspaces does not automatically guarantee templates share the same custom conversions configuration.

~~~mermaid
flowchart TD
    A[DomainCassandraConversionsConfig] --> B[CassandraCustomConversions]
    B --> C[MappingCassandraConverter]
    C --> D[CassandraTemplate]
    D --> E[Repository using CassandraTemplate]
    D --> F[CQL via Java driver]
~~~

**Keep the distinction clear:** custom converters are applied by Spring Data within **its mapping pipeline**. If a service calls `CqlSession.execute(...)` directly with an `OrderAmount` argument without converting it first, the driver will not recognize `OrderAmount` merely because a Spring `CassandraCustomConversions` bean exists.

## 8. Entity mapped to the right CQL types

A Java entity can hold **value objects on its properties** and specify Cassandra types on columns where needed:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.CassandraType;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderRow {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("total_amount")
    @CassandraType(type = CassandraType.Name.DECIMAL)
    private OrderAmount totalAmount;

    @Column("currency_code")
    @CassandraType(type = CassandraType.Name.TEXT)
    private CurrencyCode currencyCode;

    @Column("state")
    private String state;

    @Column("created_at")
    private Instant createdAt;

    public OrderRow() {
    }

    public OrderRow(UUID orderId, OrderAmount totalAmount,
                    CurrencyCode currencyCode, String state,
                    Instant createdAt) {
        this.orderId = orderId;
        this.totalAmount = totalAmount;
        this.currencyCode = currencyCode;
        this.state = state;
        this.createdAt = createdAt;
    }

    public UUID getOrderId() { return orderId; }
    public OrderAmount getTotalAmount() { return totalAmount; }
    public CurrencyCode getCurrencyCode() { return currencyCode; }
    public String getState() { return state; }
    public Instant getCreatedAt() { return createdAt; }
}
~~~

This class illustrates **usage-level immutability** (no public setters). The mapper still needs a compatible construction/population mechanism; for example, having a no-arg constructor and non-`final` fields simplifies mapping. If full immutability is required, use constructor binding where supported and test against your actual Spring Data version.

| Java property | CQL target | Conversion needed |
| --- | --- | --- |
| `UUID orderId` | `order_id uuid` | Default mapping/codec |
| `OrderAmount totalAmount` | `total_amount decimal` | Custom write `OrderAmount → BigDecimal`, read `BigDecimal → OrderAmount` |
| `CurrencyCode currencyCode` | `currency_code text` | Custom write `CurrencyCode → String`, read `String → CurrencyCode` |
| `String state` | `state text` | Default mapping/codec |
| `Instant createdAt` | `created_at timestamp` | Driver/Spring Data temporal mapping, subject to precision limits |

**Note:** `@CassandraType` provides CQL mapping metadata. Exactly how converters are invoked depends on the framework version and `CassandraCustomConversions` configuration. Verify both *read-back Java values* and *raw stored CQL values*, rather than just seeing `save` succeed.

## 9. Saving and reading via repository, CassandraTemplate, and CqlSession

### 9.1. Repository: conversion accompanies mapping

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderRepository
        extends CassandraRepository<OrderRow, UUID> {
}
~~~

In a service/test with an injected `OrderRepository repository`:

~~~java
UUID id = UUID.randomUUID();
OrderRow order = new OrderRow(
    id,
    new OrderAmount(new BigDecimal("125000.50")),
    new CurrencyCode("vnd"),
    "CREATED",
    Instant.parse("2026-11-25T02:00:00Z")
);

repository.save(order);
OrderRow loaded = repository.findById(id).orElseThrow();

assertEquals(new OrderAmount(new BigDecimal("125000.50")),
             loaded.getTotalAmount());
assertEquals(new CurrencyCode("VND"), loaded.getCurrencyCode());
~~~

This snippet uses the corresponding Java/JUnit types and assumes Cassandra and its schema are prepared. It tests bidirectional conversion at the repository level. Actual CQL column changes should still be verified with an independent query in tests.

### 9.2. CassandraTemplate follows the same rules when sharing converters

~~~java
import org.springframework.data.cassandra.core.CassandraOperations;

public class OrderService {
    private final CassandraOperations operations;

    public OrderService(CassandraOperations operations) {
        this.operations = operations;
    }

    public OrderRow load(UUID id) {
        return operations.selectOneById(id, OrderRow.class);
    }

    public OrderRow insert(OrderRow order) {
        return operations.insert(order);
    }
}
~~~

`CassandraTemplate` implements `CassandraOperations` and passes through the corresponding mapping converter for entity operations. However, raw string CQL statements, raw row mappers, or components using `CqlSession` directly may take a **different conversion path**. Test the exact operations you use in production.

### 9.3. Raw CQL uses driver-supported types

When calling the Java driver 4.x directly, prepare a statement and bind `BigDecimal`/`String`:

~~~java
PreparedStatement ps = session.prepare(
    "INSERT INTO orders_by_id " +
    "(order_id, total_amount, currency_code, state, created_at) " +
    "VALUES (?, ?, ?, ?, ?)"
);

OrderAmount amount = new OrderAmount(new BigDecimal("125000.50"));
CurrencyCode currency = new CurrencyCode("VND");

session.execute(ps.bind(
    id,
    amount.value(),        // BigDecimal, do not bind OrderAmount directly
    currency.value(),      // String, do not bind CurrencyCode directly
    "CREATED",
    Instant.parse("2026-11-25T02:00:00Z")
));
~~~

This example requires a configured `session` and driver imports. When using unqualified table names in CQL, `CqlSession` must target the proper default keyspace; in multi-keyspace applications, consider using fully qualified `keyspace.table` names.

**Never concatenate user input into CQL strings.** Bound parameters preserve type safety, prevent injection issues, and avoid repeated prepare overhead.

## 10. Boundaries you cannot ignore

### 10.1. Precision, scale, and rounding of decimals

Never go through `double` when converting monetary amounts requiring exact precision:

~~~java
// Recommended when receiving decimal string input:
new OrderAmount(new BigDecimal("0.10"));

// Avoid unnecessary conversion through floating-point numbers:
new OrderAmount(new BigDecimal(0.1));
~~~

The value of `new BigDecimal(0.1)` reflects binary floating-point representation error, which is usually incompatible with exact scale rules. If the domain requires rounding, define it explicitly at the **data ingestion boundary** and verify the result. Spring converters cannot automatically know the valid precision of every currency or unit of measure.

Another detail: `BigDecimal.equals` compares scale as well, so `1.0` and `1.00` are not equal under `equals` even though `compareTo` returns 0. By canonicalizing inside the constructor, `OrderAmount` maintains deterministic equality. This is especially important if the value object is used as a key in a `Map` or inside a `Set`.

### 10.2. Timestamps, UTC, and precision

CQL `timestamp` represents an **instant in time**; it does not store the original timezone name. `Instant` matches an absolute timestamp; conversely, `LocalDateTime` has no timezone and needs explicit conversion rules before becoming an instant.

CQL `timestamp` has **millisecond precision**. If a Java `Instant` contains nanoseconds, data read back after a round trip may differ from the input in sub-millisecond fractions. For accurate comparisons, normalize before writing:

~~~java
import java.time.temporal.ChronoUnit;

Instant normalized = rawInstant.truncatedTo(ChronoUnit.MILLIS);
~~~

Do not manually add or subtract timezone offsets to "fix" timestamps. Choosing `Instant` stored in UTC and applying a timezone only for display is usually right; if the business stores **local calendar wall-clock times**, you may need to store an explicit zone ID and processing rules.

### 10.3. Null differs from UNSET and missing column data

Converters usually receive **non-null values**; do not rely on assuming `convert(null)` will be invoked by the framework across all operations. In Cassandra:

- **`null` in a CQL mutation** can be interpreted as deleting the value / writing a tombstone.
- **UNSET** (in driver/statement contexts that support it) normally means leaving the existing column unchanged.
- `null` in an entity can be handled differently by the mapper across `insert`, `update`, template methods, and configuration options.
- For nullable value objects, clarify whether "no value" differs from "delete value".

If **partial updates** are needed, verify the exact CQL generated and the null/unset behavior of your library version. Do not assume `repository.save(entity with null fields)` always leaves existing data untouched.

### 10.4. Validation and invalid data

A reading converter may encounter legacy data like `currency_code = 'INVALID'` or `total_amount` with more decimal places than the new rule allows. You should:

1. Detect errors **at the conversion boundary**, reporting the offending field/record without exposing sensitive data.
2. Distinguish legacy data needing migration from new input validation bugs.
3. Never silently invent replacement values that corrupt financial books.
4. Plan backfill and compatibility if multiple application versions read the same data.

Do not place network I/O, external lookups, or side-effecting logic inside a converter: it may be invoked repeatedly while mapping result pages or retrying queries.

### 10.5. Limitations of conversions on primary keys

Converting a domain `CustomerId`/`OrderId` to `UUID` can make sense, provided you ensure:

- **One domain value always maps to the same CQL value**, never using random IDs or conversion-time timestamps.
- Read and write converters are consistent without losing bits or precision.
- Every component of the **partition key and clustering key** is canonical, immutable, and non-null.
- If you change key normalization rules, you may **change the logical storage location of data**; you need data migration/rewriting rows rather than just updating the converter.

For instance, `new CustomerId(UUID)` is a good wrapper; converters writing `UUID` and reading `CustomerId` can follow the same pattern as `OrderAmount`. Conversely, a converter calling `UUID.randomUUID()` on every write destroys the ability to query previously saved data.

### 10.6. Conversion and performance

Converters run on every mapped value and can be invoked heavily when reading large lists or paging. Therefore:

- Keep transformations **lightweight, pure, and I/O-free**, avoiding repeated compilation of complex regexes when they can be precompiled.
- Choose proper CQL types instead of serializing entire domain objects into JSON strings just for "easy conversion" when you still need filtering, pagination, and calculations.
- Measure real CQL latency, row/partition sizes, GC pressure, mapper CPU, and object allocations under heavy load.
- Optimize **access patterns and partition keys** before micro-optimizing getters or converters.

Conversion will not fix hot partitions, inappropriate consistency levels, tombstones, timeouts, or multi-partition paging.

## 11. When to use custom conversion, UDT, or driver TypeCodec?

| Need | Usually appropriate mechanism | Limitations |
| --- | --- | --- |
| Wrap `decimal` in domain `OrderAmount` | **Spring Data custom converters** | Must register and test both read and write directions |
| Wrap `text` in `CurrencyCode` | **Spring Data custom converters** | Must align normalization for legacy data |
| Store a multi-field object in **one structured column** | **UDT** with `@UserDefinedType` and matching mapping | Requires `CREATE TYPE`, schema/frozen management, and version testing |
| One domain aggregate spanning multiple columns | **Multi-field mapping** or verified custom mapping/converter | `Converter<Money, BigDecimal>` will not automatically write a `currency_code` column |
| Java driver needs to encode **a new Java type** directly to a CQL type | Custom **Driver TypeCodec** | Operates at driver layer; distinct from Spring Data custom converters |
| Need to change the CQL data type of an existing column | **Schema/data migration** | Changing annotations alone will not alter cluster data |

**Choose the lowest-complexity layer that satisfies the need:** if the Java driver already understands `BigDecimal` and Cassandra stores `decimal`, Spring Data converters are usually sufficient for using value objects. Only write a `TypeCodec` when you genuinely need control over driver encoding and have verified compatibility—not merely because a new Java class exists.

## 12. Testing properly: from unit tests to real Cassandra

### 12.1. Unit testing symmetric converters

~~~java
@Test
void amountConvertersRoundTrip() {
    OrderAmount amount = new OrderAmount(new BigDecimal("125000.50"));

    BigDecimal stored =
        new OrderAmountWritingConverter().convert(amount);
    OrderAmount restored =
        new OrderAmountReadingConverter().convert(stored);

    assertEquals(new BigDecimal("125000.50"), stored);
    assertEquals(amount, restored);
}

@Test
void currencyCodeIsCanonicalized() {
    CurrencyCode input = new CurrencyCode(" vnd ");

    String stored =
        new CurrencyCodeWritingConverter().convert(input);
    CurrencyCode restored =
        new CurrencyCodeReadingConverter().convert(stored);

    assertEquals("VND", stored);
    assertEquals(input, restored);
}

@Test
void amountRejectsUnexpectedFraction() {
    assertThrows(ArithmeticException.class,
        () -> new OrderAmount(new BigDecimal("12.345")));
}
~~~

These tests need imports for `org.junit.jupiter.api.Test`, assertions, `BigDecimal`, and the domain/converter classes. Unit tests validate business rules and the bidirectional contract, but **do not prove Spring Data registered the converters properly, chose the right CQL type, or wrote to the right column via the driver**.

### 12.2. Repository and raw CQL integration tests

Create a test keyspace containing `orders_by_id` and start Spring Boot connected to Cassandra. Follow these steps:

1. Ensure the `CassandraCustomConversions` bean contains all converters and templates/repositories use that exact mapping converter.
2. Create an `OrderRow` with `OrderAmount("125000.50")` and `CurrencyCode("vnd")`.
3. Save via the repository; read back via `findById` and verify equivalent value objects.
4. Query **CQL directly via the driver** to verify values are stored as `decimal` and `text`:

~~~java
PreparedStatement select = session.prepare(
    "SELECT total_amount, currency_code " +
    "FROM orders_by_id WHERE order_id = ?"
);
Row raw = session.execute(select.bind(id)).one();
assertNotNull(raw);
assertEquals(new BigDecimal("125000.50"),
             raw.getBigDecimal("total_amount"));
assertEquals("VND", raw.getString("currency_code"));
~~~

5. Test **null values**, amounts with extra decimal places, invalid currency codes, and non-standard legacy data. Define whether expected behavior is rejection, migration, or explicit compatibility rules.
6. For `createdAt` containing nanoseconds, test a timestamp read/write round trip after millisecond normalization.
7. If the project uses multiple keyspaces with **two templates**, verify converters operate within the expected scopes.

### 12.3. Verification matrix after changing a converter

| Case | Question to answer |
| --- | --- |
| Write valid object | Did CQL receive the expected underlying type value? |
| Read back via repository | Was the value object reconstructed with equivalent semantics? |
| Read via raw driver | Does the actual Cassandra value match the normalized domain value? |
| Direct bound parameter | Was it converted to a driver-supported type? |
| Legacy data | Can the new converter read all previously valid values? |
| Null/unset | Are missing writes and value deletions properly distinguished? |
| Key conversion | Are identity and row retrievability preserved? |
| Multiple templates/keyspaces | Are converters applied in the right mapping contexts? |
| Multi-page reads | Does conversion cause excessive CPU/GC overhead or mid-page errors? |

## 13. Comprehensive exercise and self-check questions

**Prompt:** Build a Spring Boot application that stores orders by `order_id`, where all services work with `OrderAmount` and `CurrencyCode` instead of raw `BigDecimal`/`String`.

Implementation steps:

1. Create the `orders_by_id` table with `total_amount decimal` and `currency_code text`.
2. Implement immutable value objects enforcing 2-decimal-place scale and uppercase currency codes.
3. Implement `@WritingConverter` and `@ReadingConverter` for each value object.
4. Register them in `CassandraCustomConversions` without dropping existing project converters.
5. Map `OrderRow` and use `OrderRepository` to write and read.
6. Cross-check raw CQL to prove data is genuinely stored as `decimal` and `text`.
7. Test legacy values, timeouts, type/scale changes, and null handling; distinguish converter errors from CQL/cluster errors.
8. Measure paged multi-row reads and explain why converters do not replace partition key design or consistency settings.

Self-check questions:

1. Why should domain `OrderAmount` be stored as `decimal` instead of `double` or `text`?
2. How do `@WritingConverter` and `@ReadingConverter` differ?
3. Why must converters be registered in `CassandraCustomConversions`?
4. How does the role of `@CassandraType` differ from that of a custom converter?
5. When calling `CqlSession.execute(...)` directly, can you bind `OrderAmount` by default?
6. Why is `new BigDecimal(0.1)` unsuitable for representing `0.10` accurately?
7. How does CQL `timestamp` differ from an `Instant` with nanosecond precision?
8. Are Null and UNSET the same operation in Cassandra?
9. Why might a reading converter fail after adding new validation?
10. If one domain object must be stored across two columns, is writing `Converter<Money, BigDecimal>` alone sufficient?
11. If a converter represents a partition key, what determinism rule must be upheld?
12. Is a passing repository test alone enough to prove the underlying CQL data is stored properly?

**Key takeaway:** Type conversion in **Spring Data Cassandra** bridges two models: **Java value objects carrying business rules** and **CQL storage types**. Choose CQL types with appropriate semantics, write pure and testable bidirectional converters, register them in the right mapping context, and verify actual data in Cassandra. Decisions around partition keys, consistency, paging, and performance still need to be solved at the distributed design layer.
