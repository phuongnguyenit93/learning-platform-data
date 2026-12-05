# @ReadingConverter and @WritingConverter

## Learning Objectives

In Spring Data Cassandra, standard Java types such as `UUID`, `String`, `BigDecimal`, and `Instant` already have built-in mappings to their corresponding CQL types. Real-world applications, however, also use **value objects** representing business rules, such as `Price`, `ProductCode`, or `DeviceIdentifier`. These types are not necessarily types that the Apache Cassandra Java Driver can write or read directly.

The two annotations **`@WritingConverter`** and **`@ReadingConverter`** clearly specify **custom conversion directions** for Spring Data. This lesson belongs to the **Type Conversion** chapter of the `SPRING_DATA_CASSANDRA` module and focuses on applying those converters when using entity mapping, repositories, `CassandraTemplate`, and CQL queries.

After completing this lesson, you will be able to:

- Distinguish the **Java entity → CQL value** path from the **CQL row → Java entity** path.
- Write a unidirectional converter using `Converter<S, T>`, annotated appropriately with `@WritingConverter` or `@ReadingConverter`.
- Register converters with `CassandraCustomConversions` for use by Spring Data Cassandra's mapping infrastructure.
- Explain why converters do not alter schemas automatically, replace driver codecs, or make queries missing a partition key valid.
- Design conversions capable of **round-tripping**, preserving precision, handling `null`, and not breaking partition keys.
- Troubleshoot common issues: unregistered converters, inverted directions, unreadable legacy data, or irreversible conversions.

## 1. Where do converters sit in the Cassandra access flow?

Suppose an application uses a Java class `ProductPrice` with a `Price` property, while the CQL table stores prices using `decimal`.

```mermaid
flowchart TD
    A["ProductPrice entity<br/>Price value object"] --> B["Spring Data mapping"]
    B --> C["@WritingConverter<br/>Price → BigDecimal"]
    C --> D["Java Driver codec<br/>BigDecimal ↔ CQL decimal"]
    D --> E["Apache Cassandra<br/>unit_price decimal"]
    E --> D
    D --> F["@ReadingConverter<br/>BigDecimal → Price"]
    F --> G["ProductPrice entity<br/>Price value object"]
```

The diagram illustrates **logical roles**; the framework's actual execution path may involve additional intermediate objects. Responsible layers:

| Layer/concept | Primary responsibility | Example in this lesson |
| --- | --- | --- |
| **CQL schema** | Defines Cassandra columns and data types. | `unit_price decimal`. |
| **Java Driver codec** | Encodes/decodes CQL values to/from driver-supported Java types. | `decimal ↔ BigDecimal`. |
| **Spring Data mapping** | Understands entities, properties, table/column names, and keys. | `@Table`, `@Column("unit_price")`, `@PrimaryKey`. |
| **`@WritingConverter`** | Converts an application type into a Java type suitable for writing to the CQL column. | `Price → BigDecimal`. |
| **`@ReadingConverter`** | Converts the Java type received from CQL into the entity property type. | `BigDecimal → Price`. |
| **`CassandraCustomConversions`** | Registers conversion pairs for the mapping converter to use. | List containing both `Price` converters. |

`CassandraMappingContext` and `MappingCassandraConverter` are core components of Spring Data Cassandra. A custom converter does not run automatically just because the class carries an annotation: it must be **registered in the conversion system** used by the mapping infrastructure.

### Why are two separate annotations needed?

Spring has a general abstraction, `org.springframework.core.convert.converter.Converter<S, T>`:

```java
public interface Converter<S, T> {
    T convert(S source);
}
```

For persisted data, however, the conversion direction carries clear meaning:

- **Write:** converts from the **application domain type** to a **datastore-supported type**.
- **Read:** converts from the **retrieved data type** to the **application domain type**.

Annotating with `@WritingConverter` and `@ReadingConverter` helps Spring Data classify conversion direction, especially when a type pair might otherwise be ambiguous as to which side belongs to the application model and which belongs to storage. Both annotations reside in the `org.springframework.data.convert` package.

**Do not assume** `@WritingConverter` means "automatically runs on every `save()` regardless of type" or `@ReadingConverter` means "arbitrary whole-row CQL transformer". They are selected when the mapping system has a matching conversion path between source and target types.

## 2. Running example: monetary price as a value object

Suppose a product management service stores unit prices as CQL `decimal`. On the Java side, the team wants to use a `Price` value object to enforce **non-negative** and **two-decimal-place** rules.

### 2.1. CQL table storing the standard type

```sql
CREATE TABLE IF NOT EXISTS product_price_by_id (
    product_id uuid PRIMARY KEY,
    product_name text,
    unit_price decimal
);
```

This is a simple table designed for **reading price by `product_id`**. `product_id` is the partition key. We do not need to turn `Price` into a new CQL type; we can store the normalized decimal value in a `decimal` column.

### 2.2. Defining the Price value object

The example below uses Java 17+ with a `record`:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public record Price(BigDecimal amount) {

    public Price {
        Objects.requireNonNull(amount, "amount");
        amount = amount.setScale(2, RoundingMode.UNNECESSARY);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Price must not be negative");
        }
    }
}
```

Meaning:

- `Price` is a **business domain type**, not a CQL type.
- The constructor normalizes scale to 2 decimal places. `RoundingMode.UNNECESSARY` fails if rounding would be required; this is an **example rule**, not a Spring Data default.
- `new Price(new BigDecimal("149.90"))` is valid; `new Price(new BigDecimal("-1.00"))` is rejected.
- `new Price(new BigDecimal("149.999"))` is rejected to avoid silently losing precision.

In real multi-currency applications, a `Price` holding only an amount may be insufficient: currency and per-currency scale must be defined according to business rules. A `decimal` column alone does not solve currency unit questions.

### 2.3. Entity mapped to the table

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("product_price_by_id")
public class ProductPrice {

    @PrimaryKey("product_id")
    private UUID productId;

    @Column("product_name")
    private String productName;

    @Column("unit_price")
    private Price unitPrice;

    public ProductPrice() {
    }

    public ProductPrice(UUID productId, String productName, Price unitPrice) {
        this.productId = productId;
        this.productName = productName;
        this.unitPrice = unitPrice;
    }

    public UUID getProductId() {
        return productId;
    }

    public String getProductName() {
        return productName;
    }

    public Price getUnitPrice() {
        return unitPrice;
    }
}
```

The entity declares column names via `@Column`; that alone is **not** enough to convert a `Price` to `BigDecimal`. Conversions must be declared.

## 3. @WritingConverter: from Price to BigDecimal

When Spring Data builds a write statement for the entity, the `unitPrice` value must be converted into a form the driver can bind to a `decimal` column.

```java
import java.math.BigDecimal;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class PriceWriteConverter
        implements Converter<Price, BigDecimal> {

    @Override
    public BigDecimal convert(Price source) {
        return source.amount();
    }
}
```

Reading the `Converter<Price, BigDecimal>` definition in order:

- **Source:** `Price` — the Java type used by the entity.
- **Target:** `BigDecimal` — the Java type handled by the CQL `decimal` column codec.
- **Direction:** annotated with `@WritingConverter`, used on the write path.

Example:

```text
product.unitPrice = Price(149.90)
       ↓ PriceWriteConverter
BigDecimal("149.90")
       ↓ Java Driver codec
decimal 149.90 in Cassandra
```

In this example, the converter **does not generate INSERT/UPDATE statements**, does not open connections, and does not receive a `Row`. Spring Data handles entity mapping and data operations; the converter only performs a single-value transformation.

### Avoid putting external system dependencies inside converters

A good converter is typically:

- **Deterministic:** the same input produces the same output.
- **Side-effect free:** does not make HTTP calls, query other databases, or log sensitive data on every conversion.
- **Semantically clear:** does not silently turn an invalid price into a different price.
- **Fast:** the transformation may be invoked many times during batch reads/writes.

Do not let a converter query Cassandra for exchange rates or update inventory. Those belong to separate business layers with completely different error and consistency models than value mapping.

## 4. @ReadingConverter: from BigDecimal to Price

The read direction must transform the `BigDecimal` value from the `decimal` column into the `Price` expected by the application.

```java
import java.math.BigDecimal;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class PriceReadConverter
        implements Converter<BigDecimal, Price> {

    @Override
    public Price convert(BigDecimal source) {
        return new Price(source);
    }
}
```

Reading the `Converter<BigDecimal, Price>` definition:

- **Source:** `BigDecimal` — the type decoded by the driver from CQL `decimal`.
- **Target:** `Price` — the entity property type.
- **Direction:** `@ReadingConverter` marks the conversion for reading.

Flow:

```text
decimal 149.90 in Cassandra
       ↓ Java Driver codec
BigDecimal("149.90")
       ↓ PriceReadConverter
Price(149.90)
       ↓
ProductPrice.unitPrice
```

Notable caveat: **historical data may violate new rules**. For instance, if the table previously allowed writing `149.999`, the new reading converter calls `new Price(...)` and throws an exception due to `RoundingMode.UNNECESSARY`. This is not a network error or missing partition key, but a conflict between stored data and the value object's invariants.

Before applying a converter to live data:

1. Assess whether existing stored data complies with the new rules.
2. Decide a policy for non-conforming records: clean/backfill, reject, route to an error workflow, or use a compatible reader version.
3. Do not silently turn `149.999` into `150.00` unless the business explicitly approves it.

A system with millions of records must prepare specifically for cases where changing read logic causes consecutive pages of results to fail.

## 5. Registering with CassandraCustomConversions

Writing the two converter classes and adding annotations **does not guarantee they will be used**. Spring Data Cassandra needs a conversions set declared in the configuration that `MappingCassandraConverter` actually uses.

For Spring Data Cassandra version combinations supporting the converter list constructor, configuration can be declared as follows:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration
public class PriceConversionConfiguration {

    @Bean
    public CassandraCustomConversions cassandraCustomConversions() {
        return new CassandraCustomConversions(List.of(
                new PriceWriteConverter(),
                new PriceReadConverter()
        ));
    }
}
```

**Verify bean creation for your exact Spring Boot/Spring Data Cassandra version.** Different versions and Java-based configuration styles may offer extension points, factory methods, or alternative registration APIs. If the project already extends `AbstractCassandraConfiguration` or has its own conversions configuration, integrate into **one unified configuration source** instead of accidentally declaring multiple `CassandraCustomConversions` or `MappingCassandraConverter` beans.

### Why not just annotate converters with @Component?

`@Component` (if used) only lets Spring discover an ordinary bean. What matters is that **the converter must be registered with the custom conversions system** used by the mapping layer. Do not assume every `Converter` bean in the application context will automatically be used for CQL conversion under every configuration.

Verify that the converters are wired into `CassandraCustomConversions` via an integration read–write test rather than merely checking that the two converter beans exist.

### Do both directions need to be registered?

It depends on the use case:

| Scenario | Converters needed |
| --- | --- |
| Only converting values for writes, never mapping back to the value object | `@WritingConverter` may suffice on that write path. |
| Only reading legacy data into a value object | `@ReadingConverter` may suffice if there is no corresponding write path. |
| Entity must write and read back the same domain type | **Both directions**, as in the `Price ↔ BigDecimal` example. |

For ordinary CRUD entities, omitting the read direction can let `INSERT` succeed while `findById()` fails during entity materialization. Conversely, omitting the write direction can let reads succeed while `save()` fails to bind the custom property.

## 6. Using via repositories and CassandraTemplate

Once the schema, entity, and conversions are properly configured, repositories can operate on `ProductPrice` without calling converters manually.

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface ProductPriceRepository
        extends CassandraRepository<ProductPrice, UUID> {
}
```

Example service:

```java
import java.math.BigDecimal;
import java.util.UUID;

public final class ProductPricingService {

    private final ProductPriceRepository repository;

    public ProductPricingService(ProductPriceRepository repository) {
        this.repository = repository;
    }

    public Price saveAndReload(UUID productId) {
        Price value = new Price(new BigDecimal("149.90"));
        repository.save(new ProductPrice(productId, "Roasted ground coffee", value));
        return repository.findById(productId)
                .orElseThrow()
                .getUnitPrice();
    }
}
```

To work, the application must connect to the keyspace containing `product_price_by_id` and use the registered conversions configuration. `save()` performs a write according to Cassandra semantics; this is **not a relational ORM transaction** and does not implicitly create schemas.

The same applies to `CassandraTemplate`:

```java
// Assume template is injected and product already has a primary key.
template.insert(product);

// Query results through the mapping API can be converted into an entity.
ProductPrice loaded = template.selectOneById(
        product.getProductId(), ProductPrice.class);
```

This snippet uses typical `CassandraTemplate` APIs; exact signatures, return variants, and insert/upsert differences must be checked for your version. Both repository and template must use a **mapping converter configured with the custom conversions**.

### What happens with direct CqlSession.execute?

If a service calls the Java Driver directly:

```java
// Raw driver: Price is not a CQL type with a default codec.
PreparedStatement prepared = session.prepare("""
    UPDATE product_price_by_id
    SET unit_price = ?
    WHERE product_id = ?
    """);

BoundStatement bound = prepared.bind(
        price.amount(),  // BigDecimal, not Price
        productId
);
session.execute(bound);
```

This example assumes `session`, `price`, `productId`, and driver imports are present. When calling the driver directly, bind a Java type supported by a driver codec. **Spring Data custom converters are not automatically used by the Java Driver** when you call `session.execute()` outside Spring Data mapping.

If you want direct support for a custom Java type at the driver level, that is a different task involving a **Java Driver `TypeCodec`** or manual value conversion prior to binding. Do not confuse the two extension layers:

| Approach | Scope of effect |
| --- | --- |
| Spring Data `@ReadingConverter`/`@WritingConverter` | Spring Data Cassandra entity mapping layer. |
| Custom Java Driver `TypeCodec` | How the driver encodes/decodes Java types with CQL types. |
| Manual value conversion before binding | Applies only at the call sites where the developer invokes it. |

## 7. Principles of precision and reversibility

A solid converter design generally has two properties:

1. **Valid round trip:** after writing and reading back, the object has domain meaning equivalent to the original.
2. **Stable representation rules:** the same domain value converts to the same CQL representation when business logic needs comparisons, keys, or retries.

### 7.1. Do not lose precision on numeric conversions

Monetary prices must not go through `double` before becoming `BigDecimal`:

```java
// Avoid: going through double can introduce binary precision errors.
BigDecimal unsafe = new BigDecimal(0.1);

// Recommended: construct directly from a decimal string representation.
BigDecimal exact = new BigDecimal("0.10");
```

With `Price ↔ BigDecimal`, both directions stay within `BigDecimal`, never passing through `Double`. Even so, using `BigDecimal` does not automatically ensure precision if a converter applies rounding contrary to business policy.

### 7.2. Do not use the default timezone for temporal conversions

For temporal types, distinguish `Instant` (absolute point in time), `LocalDate` (calendar date without timezone), and `LocalDateTime` (local wall-clock time without offset).

For example, a converter turning `Instant` into a date via:

```java
// Create a fixed date bucket in UTC:
LocalDate day = instant.atZone(ZoneOffset.UTC).toLocalDate();
```

is far more stable than `ZoneId.systemDefault()` if services run across timezones and business logic defines UTC buckets. However, **converting `Instant → LocalDate` is irreversible**, because hour/minute/second information is discarded; do not use it as a symmetric read–write pair when exact timestamps must be preserved.

### 7.3. String normalization can alter partition keys

If a `ProductCode` value object converts to `String` by trimming whitespace and lowercasing, that rule must be applied **consistently before writes and across all related services**.

Example:

```text
"SKU-001"  -> "sku-001"
"sku-001"  -> "sku-001"
```

Two distinct Java values can collapse into the same stored value if the converter normalizes them. This may be intentional, or it may cause primary key collisions and lose identifier distinctions. Changing normalization rules when legacy data exists requires a compatibility/migration plan.

## 8. Conversions for primary key components: exercise extra caution

In Cassandra, **the entire partition key determines data routing**; clustering columns determine row identity and ordering within a partition. A converter that alters how a key value is represented can prevent the application from ever finding previously written rows.

For example, a domain `tenantId` field stored in a CQL `uuid` column. A converter writing a different UUID on every call causes severe bugs:

```java
// Anti-pattern, do not use in applications:
@WritingConverter
class BadTenantIdWriter implements Converter<TenantId, UUID> {
    @Override
    public UUID convert(TenantId value) {
        return UUID.randomUUID(); // Same tenant, yet a different key on every write!
    }
}
```

Minimum requirements for key converters:

- **Deterministic:** the same input always yields the same CQL value.
- **Environment-independent:** avoid depending on locale, timezone, or random values.
- **Reproducible:** read/query paths and other services can compute the exact same key.
- **Collision-free where unintended:** two distinct business identifiers must not collapse into the same key when business logic distinguishes them.
- **Migration-planned:** changing a key-writing algorithm means records may need to move to different partitions.

Converters do not enable Cassandra to perform `JOIN`s, free `ALLOW FILTERING`, or read data when requests omit partition key components.

### When should converters on keys be avoided?

If CQL already uses `uuid` and the application can use `UUID` directly, adding a converter with no clear domain benefit only adds complexity. Use a value object in a key only when it genuinely improves domain correctness and has verified stability and reversibility.

## 9. Handling null, missing data, and exceptions

In Java, `null` is not an instance of `Price`. At the mapping layer, Spring Data may handle `null` values without invoking the converter's `convert()` method, depending on the conversion path. **Do not build default business logic assuming a converter will always receive `null`**.

Define clear policies for:

| Case | Decision required |
| --- | --- |
| CQL row lacks `unit_price` | Should the entity allow `Price` to be `null` or raise a business error? |
| Historical data violates new rules | Backfill/remediate data or read with version-compatible logic? |
| Invalid input from API | Validate before saving instead of waiting for the converter to fail? |
| Request updates only a single column | Use targeted column updates to avoid accidentally writing `null` fields? |
| Converter throws an exception | Log the root cause clearly and control retry behavior? |

When talking to Cassandra, writing `null` to a regular column can carry deletion/tombstone semantics depending on how the statement is built; `null` does not mean "keep existing value" in all cases. This is a write-operation concern, not something `@WritingConverter` solves on its own.

**Strictly avoid** a rule like "if unreadable, return price 0" for monetary columns. A price of `0.00` is a meaningful business value; never mask corrupt records by fabricating a zero price.

## 10. Can a converter affect the whole entity or just one property?

In our example, the `Price ↔ BigDecimal` pair serves `Price`-typed properties that the mapping infrastructure determines must be converted to/from `BigDecimal`. The converter does not automatically distinguish `unitPrice` from `discountPrice` by property name.

This matters if the **same Java type** is used for two fields with different storage rules:

- `unitPrice` must store prices to 2 decimal places.
- `exchangeRate` must store 6 decimal places.
- Both are accidentally modeled with the same `Price` type.

A single shared type converter cannot guess that each column has a different scale rule. When rules differ, consider **distinct value objects**, clearer domain modeling, or dedicated context-aware conversions. Do not register an overly broad conversion expecting it to run for just one specific field.

### Converting complex structures

For a group of attributes like an address or structured payload, before writing a converter that serializes the entire object into JSON/text, consider:

- Does CQL have a better-suited type such as a UDT or collection for your query patterns?
- Do you need to filter on individual inner attributes?
- Does the JSON format have versioning and backward compatibility with old data?
- Will payload size affect paging, partitions, and network transfer?

Spring Data Cassandra supports multiple data types and mapping mechanisms; **a custom converter is not always the first choice** for storing objects.

## 11. Testing: unit tests, round-trip checks, and integration tests

### 11.1. Unit tests for both converters

Pure transformations should have unit tests that do not require a Cassandra connection:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class PriceConvertersTest {

    private final PriceWriteConverter writer = new PriceWriteConverter();
    private final PriceReadConverter reader = new PriceReadConverter();

    @Test
    void roundTripKeepsAmount() {
        Price original = new Price(new BigDecimal("149.90"));

        BigDecimal stored = writer.convert(original);
        Price restored = reader.convert(stored);

        assertEquals(new BigDecimal("149.90"), stored);
        assertEquals(original, restored);
    }

    @Test
    void rejectsMoreThanTwoDecimalPlaces() {
        assertThrows(ArithmeticException.class,
                () -> reader.convert(new BigDecimal("149.999")));
    }
}
```

In this example, `setScale(2, RoundingMode.UNNECESSARY)` throws `ArithmeticException` whenever rounding would be required. This unit test verifies value object and converter rules, **not** that Spring Data actually picks them up at runtime.

### 11.2. Integration tests through Spring Data Cassandra

Add tests using a real Cassandra environment (e.g., a dedicated test instance, test container, or provisioned integration environment):

1. Create the `product_price_by_id` table with a `unit_price decimal` column.
2. Boot the Spring context with the registered `CassandraCustomConversions`.
3. Call `repository.save(...)` on an entity holding `Price("149.90")`.
4. Verify the actual stored CQL value is `decimal 149.90`.
5. Call `repository.findById(...)` and verify the read-back `Price` matches.
6. Test missing data, invalid scales, repeated writes/reads, and the unconfigured-converter failure case.

Do not run only `new PriceReadConverter().convert(...)` in a unit test and conclude every repository uses that conversion. Test Spring Data's **actual wiring**.

### 11.3. Testing rule changes across application versions

Suppose an older version allowed negative unit prices to represent refunds, while the new version forbids negative values in `Price`. Old rows can crash the new reading converter. Before rolling out:

- Audit historical data for remaining negative values.
- Decide whether refunds should use a separate type.
- Plan data cleanup, versioning, or read compatibility.
- Test rolling deployments when old and new instances run side by side.

Converters are part of your **storage contract**, not merely a Java coding convenience.

## 12. Common pitfalls and troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `save()` fails unable to convert `Price` | Missing `@WritingConverter` or improper registration. | Inspect `CassandraCustomConversions` used by the mapping converter. |
| Write succeeds yet `findById()` fails | Missing `@ReadingConverter` or stored data violates value object invariants. | Check `BigDecimal → Price` direction, actual row data, and root exception. |
| Converter passes unit test yet does not run in repository | Class missing from active conversions config, duplicate beans, or different context. | Check Boot configuration, `MappingCassandraConverter`, and integration tests. |
| `CqlSession.execute` does not recognize `Price` | Driver codecs do not automatically know Spring Data custom conversions. | Bind `BigDecimal` or use a driver extension point when needed. |
| Monetary amounts drift in last decimal digits | Routed through `float/double` or inconsistent rounding. | Use `BigDecimal` and explicit scale/rounding policy. |
| Cannot read legacy data back | New validation/conversion rules are incompatible. | Audit historical data, run migration/backfill, or add compatibility logic. |
| Product lookup finds no records | Key conversion changed stored values or query misses partition key. | Compare Java–CQL key values and primary key schema. |
| App fails startup due to multiple mapping/converter beans | Manual config overrides or conflicts with auto-configuration. | Consolidate configuration into a single clear `CassandraCustomConversions` source. |
| Queries slow down after adding a converter | Heavy converter work, large payloads, or underlying partition design. | Profile conversion, measure latency, page size, partition distribution, and network. |

An effective debugging checklist:

1. **Verify CQL schema:** is the actual column really `decimal`?
2. **Verify entity:** do `@Table`, `@Column`, and Java properties have the right names and types?
3. **Verify registry:** are both converters in the `CassandraCustomConversions` actually in use?
4. **Verify direction:** `Price → BigDecimal` is writing; `BigDecimal → Price` is reading.
5. **Verify data:** do legacy values violate invariants?
6. **Verify query:** does `WHERE product_id = ...` target the partition properly?
7. **Verify operations:** use appropriate page sizes, timeouts, consistency, and load testing; do not blame converters for unrelated issues.

## 13. Practice exercises

**Question 1.** An entity has a `ProductCode` field, and CQL stores `sku text`. Which annotation does `Converter<ProductCode, String>` need?

**Hint:** `@WritingConverter`, because it converts the application value into the Java type used to write to `text`. You will also need `Converter<String, ProductCode>` with `@ReadingConverter` when reading entities back.

**Question 2.** Both `Price ↔ BigDecimal` converters work when called directly in a unit test, yet `repository.findById()` still fails. What is the next step?

**Hint:** Verify `CassandraCustomConversions` is properly registered in the application context and that the repository's `MappingCassandraConverter` uses that registry; run an integration test to confirm.

**Question 3.** If legacy data has `unit_price = 149.999`, will the current reading converter return `Price(150.00)`?

**Hint:** No. With `RoundingMode.UNNECESSARY`, needing to round causes the constructor to throw an exception. A business decision on remediation or compatible reading is required before changing rules.

**Question 4.** Does registering `@WritingConverter` make `session.prepare(...).bind(price, id)` automatically use the Spring Data converter?

**Hint:** Not automatically. The Java Driver has its own codec layer; bind `price.amount()` as `BigDecimal` or implement a driver-layer conversion solution when genuinely required.

**Question 5.** Should `TenantId` be converted into a new random UUID on every write to "distribute partitions better"?

**Hint:** No. The same tenant would produce different partition keys and could never be queried back by the same identifier. Partitioning and sharding must be designed deterministically around query patterns.

**Question 6.** Why does a properly working converter still not guarantee `WHERE unit_price > 100` is valid and fast?

**Hint:** Converters only handle value representation. The `product_price_by_id` table routes by `product_id`; filtering on `unit_price` is a separate table/index/CQL design problem.

## Summary

`@WritingConverter` and `@ReadingConverter` specify the **two conversion directions** between Java domain types and storage types supported by Spring Data Cassandra. In the `Price ↔ BigDecimal` example, the writing converter turns the value object into a `decimal`-compatible number, and the reading converter reconstructs the value object from the decimal read by the driver. To operate inside repositories or `CassandraTemplate`, converters must be registered in the appropriate `CassandraCustomConversions` configuration.

Design conversions to be **explicit in direction, deterministic, lossless, and covered by round-trip tests**. Be especially careful when converters affect partition keys, monetary amounts, timestamps, or historical data. Spring Data mapping makes value objects convenient to use, yet it does not replace CQL schemas, partition-key query rules, consistency, paging, or Apache Cassandra performance tuning.
