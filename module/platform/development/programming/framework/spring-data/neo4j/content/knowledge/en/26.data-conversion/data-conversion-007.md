# Monetary Types, Specialized Enums, and Choosing Representations for Querying

When storing monetary or enum data into Neo4j, you should choose a representation based on both requirements: preserving the exact meaning of the value in Java and supporting the Cypher queries the application needs. A semantically rich Java type such as `BigDecimal`, `Currency`, or a custom enum does not always map directly to a native property type in Neo4j.

In the `SPRING_DATA_NEO4J` module, Spring Data Neo4j provides many default conversions and allows adding custom converters. For example, `BigDecimal` is mapped to a String property, enums are stored by enum constant name by default, and `Currency` requires explicit conversion. For data that needs numeric filtering or sorting, store monetary amounts as integers in the minor unit along with the currency code and scale; do not rely on decimal strings or floating-point numbers as the authoritative source of financial data.

## 1. Separating Domain Types from Neo4j Property Types

Java offers many rich data types. Neo4j stores properties using types such as Boolean, Integer, Float, String, Date, LocalTime, LocalDateTime, DateTime, Duration, and Point. Neo4j does not have a `DECIMAL` property type with arbitrary decimal precision.

Spring Data Neo4j acts as the translator between domain types and types supported by the Neo4j Driver. For example, according to default conversions in Spring Data Neo4j 8.2:

| Java Type | Cypher Property Type | Key Consideration |
|---|---|---|
| `BigDecimal` | `STRING` | Preserves decimal representation, but is no longer numeric for direct arithmetic comparison |
| `BigInteger` | `STRING` | Cannot directly use Cypher arithmetic operators as with INTEGER |
| `Enum` | `STRING` | Stores the enum constant name via `name()` |
| `String` | `STRING` | Suitable for codes, statuses, symbols, and text |
| `Long` | `INTEGER` | Suitable for 64-bit integers such as amounts in the minor unit |
| `Double` | `FLOAT` | 64-bit binary floating-point number, subject to representation error |

Therefore, choosing a storage type must consider how the data will be queried. A `BigDecimal` value can round-trip through the default converter, but if it is stored as a String then `WHERE amount > $minimum` performs string comparison, not numeric monetary comparison.

## 2. BigDecimal Is Stored as String by Default

Spring Data Neo4j has a default conversion for `java.math.BigDecimal` to a String property and converts it back when reading the entity. This is useful when you want to preserve decimal representation in the domain without writing a custom converter.

Entity example:

```java
import java.math.BigDecimal;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Invoice")
public class Invoice {

    @Id
    @GeneratedValue
    private Long id;

    private BigDecimal amount;

    protected Invoice() {
    }

    public Invoice(BigDecimal amount) {
        this.amount = amount;
    }

    public BigDecimal getAmount() {
        return amount;
    }
}
```

When the entity is saved, the `amount` property is represented as a string. For example, the values `9.50`, `12.00`, and `100.00` remain Strings in Neo4j.

### Why Shouldn't Strings Be Used to Compare Money?

Lexicographical string comparison is not equivalent to numeric comparison. For instance, the string `"100.00"` sorts before `"20.00"` lexicographically because the first character `1` is less than `2`, even though 100 is numerically greater than 20.

```cypher
MATCH (i:Invoice)
WHERE i.amount > '20.00'
RETURN i.amount
ORDER BY i.amount;
```

The query above filters and sorts Strings. The result does not have the intended monetary comparison semantics. Do not directly apply `>`, `<`, or `ORDER BY` on a BigDecimal property stored as a string for financial operations.

Cypher can convert a String to FLOAT using `toFloat()`, but FLOAT is a 64-bit binary floating-point number. This conversion is useful for approximate analytics or measurement data, not as a canonical storage format for amounts requiring exact arithmetic. Choose an integer representation or a decimal model with an explicit scale.

## 3. Modeling Money with amountMinor, currency, and scale

A query-friendly representation is to store monetary amounts as integers in the currency's minor unit. For example:

| Currency | Display Value | Minor Unit | Stored Value |
|---|---:|---|---:|
| USD | 12.34 | cent (2 decimal digits) | 1234 |
| JPY | 1200 | yen (0 decimal digits) | 1200 |
| BHD | 12.345 | fils (3 decimal digits) | 12345 |

When using this approach, store the currency code and scale alongside the integer. The scale defines how to reconstruct the decimal value; the currency code defines the unit and prevents comparing different currencies as if they had the same unit value.

Value object in Java:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;

public record Money(long minorUnits, Currency currency, int scale) {

    public Money {
        if (currency == null || scale < 0) {
            throw new IllegalArgumentException("Currency and a non-negative scale are required");
        }
    }

    public static Money of(BigDecimal amount, Currency currency) {
        if (amount == null || currency == null) {
            throw new IllegalArgumentException("Amount and currency are required");
        }
        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new IllegalArgumentException(
                "Currency requires an explicit scale: " + currency.getCurrencyCode()
            );
        }

        return of(amount, currency, scale);
    }

    public static Money of(BigDecimal amount, Currency currency, int scale) {
        if (amount == null || currency == null || scale < 0) {
            throw new IllegalArgumentException("Amount, currency and a non-negative scale are required");
        }
        BigDecimal normalized = amount.setScale(scale, RoundingMode.UNNECESSARY);
        long minorUnits = normalized.movePointRight(scale).longValueExact();
        return new Money(minorUnits, currency, scale);
    }

    public BigDecimal toBigDecimal() {
        return BigDecimal.valueOf(minorUnits, scale);
    }
}
```

`RoundingMode.UNNECESSARY` ensures that data with more decimal places than the currency allows is rejected rather than silently rounded. `longValueExact()` also rejects values exceeding the `long` range. If business logic permits rounding, explicitly choose and document a rule such as `HALF_EVEN` or `HALF_UP` in the domain layer before saving.

`Currency.getDefaultFractionDigits()` returns the default number of decimal places for an ISO currency recognized by the JDK. For currencies without a default number of decimal places (`-1`), digital assets, or custom units, pass the scale according to domain policy instead of guessing.

### Entity Storing Separate Components

In the Neo4j entity, store each component as a separate property:

```java
import java.util.Currency;
import org.springframework.data.neo4j.core.convert.ConvertWith;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Invoice")
public class Invoice {

    @Id
    @GeneratedValue
    private Long id;

    private long amountMinor;
    private int amountScale;
    private Currency currency;

    @ConvertWith(converter = PaymentStatusConverter.class)
    private PaymentStatus status;

    protected Invoice() {
    }

    public Money amount() {
        return new Money(amountMinor, currency, amountScale);
    }

    public void setAmount(Money amount) {
        this.amountMinor = amount.minorUnits();
        this.amountScale = amount.scale();
        this.currency = amount.currency();
    }

    public PaymentStatus getStatus() {
        return status;
    }
}
```

In this example, `Money` is the domain value object; the fields actually mapped by Spring Data Neo4j are `amountMinor`, `amountScale`, and `currency`. This lets Cypher directly access each property while the domain continues working with `BigDecimal` and `Currency` in its API.

## 4. Converting Currency to an ISO Code

`java.util.Currency` is not a native Neo4j property type and is not in the default conversion list of Spring Data Neo4j 8.2. A suitable approach is to convert `Currency` into an ISO 4217 code as a String, such as `USD`, `VND`, `JPY`.

Do not store display symbols like `$` or `đ` as currency identifiers. Symbols can collide across currencies or change by locale. ISO codes are stable and can be used directly in Cypher predicates.

### Writing a GenericConverter

When `Currency` needs to be used across multiple entities, you can register a global converter through `Neo4jConversions`:

```java
import java.util.Currency;
import java.util.Set;

import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.core.convert.converter.GenericConverter;

public class CurrencyValueConverter implements GenericConverter {

    @Override
    public Set<ConvertiblePair> getConvertibleTypes() {
        return Set.of(
            new ConvertiblePair(Currency.class, Value.class),
            new ConvertiblePair(Value.class, Currency.class)
        );
    }

    @Override
    public Object convert(
        Object source,
        TypeDescriptor sourceType,
        TypeDescriptor targetType
    ) {
        if (source == null) {
            return null;
        }

        if (Currency.class.isAssignableFrom(sourceType.getType())) {
            Currency currency = (Currency) source;
            return Values.value(currency.getCurrencyCode());
        }

        if (Value.class.isAssignableFrom(sourceType.getType())) {
            Value value = (Value) source;
            return Currency.getInstance(value.asString());
        }

        throw new IllegalArgumentException(
            "Unsupported conversion from " + sourceType + " to " + targetType
        );
    }
}
```

The converter writes the currency as a Neo4j Driver `Value` containing the ISO code and restores it using `Currency.getInstance(...)`. If the data contains an invalid currency code, reading raises an error instead of creating an undefined currency object.

### Registering in Neo4jConversions

```java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.convert.Neo4jConversions;

@Configuration
public class Neo4jConversionConfiguration {

    @Bean
    Neo4jConversions neo4jConversions() {
        return new Neo4jConversions(Set.of(new CurrencyValueConverter()));
    }
}
```

The `Neo4jConversions` bean adds the custom converter to Spring Data Neo4j's conversion set. Once registered, the `Currency currency` field in the entity is stored as a String property containing the currency code. For a type used on only a single field, consider a per-property converter instead of global registration.

## 5. Default Enums and the Risk of Renaming Constants

By default, Spring Data Neo4j converts enums to String using `Enum.name()` and reads them back using `Enum.valueOf()`. For example:

```java
public enum PaymentStatus {
    PENDING,
    SETTLED,
    REFUNDED
}
```

The node may store:

```cypher
(:Invoice {status: 'PENDING'})
```

This is simple, readable, and queryable with Cypher:

```cypher
MATCH (i:Invoice)
WHERE i.status = 'PENDING'
RETURN i;
```

However, the enum name becomes persisted data. If `PENDING` is renamed to `WAITING_FOR_PAYMENT`, existing data still contains `PENDING`; `Enum.valueOf("PENDING")` will fail to find a matching constant if the old constant was removed. Renaming an enum may require a data migration.

If an enum is part of a long-lived data contract, use a stable code independent of the Java constant name.

## 6. Enums with Stable Storage Codes

Declare an enum with its own code:

```java
import java.util.Arrays;

public enum PaymentStatus {
    PENDING("pending"),
    SETTLED("settled"),
    REFUNDED("refunded");

    private final String code;

    PaymentStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static PaymentStatus fromCode(String code) {
        return Arrays.stream(values())
            .filter(status -> status.code.equals(code))
            .findFirst()
            .orElseThrow(() -> new IllegalArgumentException(
                "Unknown payment status code: " + code
            ));
    }
}
```

Here, the constant names can be renamed in Java while the persisted values remain `pending`, `settled`, or `refunded`, as long as the codes do not change. Codes should be treated as part of the data schema: do not reuse an old code for a new meaning.

### Writing a Neo4jPersistentPropertyConverter

`@ConvertWith` allows attaching a converter to the exact property requiring conversion:

```java
import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.data.neo4j.core.convert.Neo4jPersistentPropertyConverter;

public class PaymentStatusConverter
        implements Neo4jPersistentPropertyConverter<PaymentStatus> {

    @Override
    public Value write(PaymentStatus source) {
        return source == null ? Values.NULL : Values.value(source.code());
    }

    @Override
    public PaymentStatus read(Value source) {
        return PaymentStatus.fromCode(source.asString());
    }
}
```

On the entity:

```java
@ConvertWith(converter = PaymentStatusConverter.class)
private PaymentStatus status;
```

The converter applies only to the `status` property and does not alter how other enums in the application are stored. `write()` returns `Values.NULL` when the Java value is `null`; `read()` receives a Neo4j `Value` and restores the enum from its code.

If a code in the graph is no longer recognized by the enum, the converter throws an error to expose legacy or invalid data. When changing a code, write a migration to convert old values to new values before deploying the updated enum.

## 7. How Do Converters Affect Queries?

Property conversion and query parameter conversion are related, but not every query type converts parameters the same way.

With `@ConvertWith`, Spring Data Neo4j applies conversion to the property and to repository parameters bound to that property in derived queries and Query by Example. This conversion is not automatically applied to string-based queries declared with `@Query`.

Therefore, in custom Cypher queries, pass the normalized code explicitly:

```java
import java.util.List;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface InvoiceRepository extends Neo4jRepository<Invoice, Long> {

    @Query("""
        MATCH (i:Invoice)
        WHERE i.status = $statusCode
        RETURN i
        ORDER BY i.amountMinor
        """)
    List<Invoice> findByStatusCode(@Param("statusCode") String statusCode);
}
```

Call the repository with the code:

```java
List<Invoice> pending = invoiceRepository.findByStatusCode(
    PaymentStatus.PENDING.code()
);
```

Here, the parameter has type `String` because Cypher matches the property stored as a code. Do not pass `PaymentStatus.PENDING.name()` if the data is stored using custom codes.

Similarly with `Neo4jClient`, bind the normalized value:

```java
import org.springframework.data.neo4j.core.Neo4jClient;

neo4jClient.query("""
        MATCH (i:Invoice)
        WHERE i.status = $statusCode
        RETURN count(i) AS total
        """)
    .bind(PaymentStatus.PENDING.code()).to("statusCode")
    .fetchAs(Long.class)
    .mappedBy((typeSystem, record) -> record.get("total").asLong())
    .one()
    .orElse(0L);
```

This clarifies the contract between the domain and Cypher: the Java enum is converted into a code at the query boundary, while Neo4j only works with Strings.

## 8. Querying Monetary Values by amountMinor and currency

When an entity uses `amountMinor`, `amountScale`, and `currency`, Cypher can filter by currency, scale, and integer range:

```cypher
MATCH (i:Invoice)
WHERE i.currency = $currencyCode
  AND i.amountScale = $scale
  AND i.amountMinor >= $minimumMinor
RETURN i
ORDER BY i.amountMinor;
```

For example, to find invoices of 12.34 USD or more:

```java
String currencyCode = "USD";
int scale = 2;
long minimumMinor = 1234L;
```

The currency and scale conditions ensure that only integers with the same unit are compared. Never compare `amountMinor` of USD with `amountMinor` of JPY or BHD without normalizing to the same currency and using a defined conversion rule.

A repository can declare the query as follows:

```java
import java.util.List;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

// Method inside InvoiceRepository.
@Query("""
    MATCH (i:Invoice)
    WHERE i.currency = $currencyCode
      AND i.amountScale = $scale
      AND i.amountMinor >= $minimumMinor
    RETURN i
    ORDER BY i.amountMinor
    """)
List<Invoice> findInvoicesAtLeast(
    @Param("currencyCode") String currencyCode,
    @Param("scale") int scale,
    @Param("minimumMinor") long minimumMinor
);
```

If using a fixed ISO currency policy, the scale can be retrieved from `Currency.getDefaultFractionDigits()` at the domain layer. Still, storing `scale` separately keeps the data self-describing and preserves interpretation if currency rules or asset types change.

### Index for Search Predicates

If queries frequently filter by currency and scale and then search an amount range, you can create a composite range index:

```cypher
CREATE RANGE INDEX invoice_currency_scale_amount_idx IF NOT EXISTS
FOR (i:Invoice)
ON (i.currency, i.amountScale, i.amountMinor);
```

Property order in a composite index matters. The first two predicates are equality, and the last property is range. Measure with `PROFILE` on representative data and confirm the index is in the `ONLINE` state; do not create indexes for every filter combination if actual workloads do not need them.

## 9. Choosing a Representation Based on Requirements

| Storage Approach | Advantages | Limitations | When to Use |
|---|---|---|---|
| Default `BigDecimal` as String | Keeps familiar domain type; built-in conversion | Comparison and sorting in Cypher are string-based | Storing values for reading/display or controlled string equality queries |
| `Double` / FLOAT | Direct arithmetic operators and range queries | Binary floating-point precision error | Approximate analytical data, not for financial ledgers |
| `amountMinor` INTEGER + currency code + scale | Exact integer comparison within type bounds; range-indexable | Must normalize scale and cannot compare different currencies directly | Prices, invoices, payments, balances, and arithmetic queries |
| Single combined Money string like `USD:12.34` | Packs multiple components into one property | Hard to filter, sort, and index individual components | Storing snapshots solely for display or exchange without component queries |
| Separate node or relationship properties | Can attach currency/amount to a relation or price history | More complex model | Prices varying over time, by product, region, or transaction |

If a product has multiple price points by store or time interval, you can model price as a `Price` node or `@RelationshipProperties` on the appropriate relationship. Each price should store amount, currency, scale, effective start time, and applicable context. In that case, do not cram multiple prices into a single String or an awkward-to-query Map.

## 10. Migrating When Changing Storage Types or Codes

Changing a representation changes the data contract between the application and the graph. For example, migrating from a `BigDecimal` String to an `amountMinor` INTEGER requires a controlled migration:

1. Identify existing String formats and applicable currencies for each node.
2. Choose uniform scale and rounding rules.
3. Convert each value into `amountMinor`, `amountScale`, and `currency`.
4. Verify the count of successfully converted nodes, negative values, values overflowing `long`, and invalid data.
5. Reconcile total amounts per currency before and after migration.
6. Switch queries and the application to the new fields only after the data has been verified.
7. Remove old fields once no application version reads them anymore.

For enums, if previously stored as `PENDING` and switching to `pending`, update existing data first or support both old and new codes during the transition period. Never change the enum name, persistence code, and business meaning simultaneously without a migration.

## 11. Common Mistakes

| Symptom | Cause | How to Fix |
|---|---|---|
| `BigDecimal` range query returns wrong results | Property was stored as a String | Use `amountMinor` INTEGER or a numeric model with explicit scale |
| `ORDER BY amount` sorts unexpectedly | Sorting decimal Strings | Sort `amountMinor` within the same currency and scale |
| Comparing two amounts of different currencies | Omitted currency condition | Always filter by the same currency or convert using an exchange rate with a defined timestamp and source |
| Monetary values silently rounded | Converter or service applies unspecified rounding | Choose an explicit `RoundingMode` and validate before saving |
| `longValueExact()` throws an error | Value exceeds the `long` range | Constrain the value domain or choose a controlled alternative numeric model |
| Cannot read enum after renaming constant | Neo4j still holds the old enum name | Keep names stable or migrate to independent codes |
| Enum code cannot be restored | `fromCode()` does not recognize the value in the graph | Inspect the data, support transition aliases, or run a migration |
| `@Query` does not automatically convert enum to custom code | Custom property converter does not apply to string-based queries | Pass `status.code()` or an explicit String code |
| `Currency.getInstance()` throws an error | Currency code is not a valid ISO code | Validate input codes and normalize to uppercase |
| Index is not used | Query omits properties in composite index order or index is not ONLINE | Check predicates, `SHOW INDEXES`, and `PROFILE` |

## 12. Self-Check

1. Which Cypher type does Spring Data Neo4j 8.2 store `BigDecimal` as by default?
2. Why cannot a String property containing `"100.00"` be used for numeric monetary comparison?
3. Why should you store currency codes instead of display symbols like `$`?
4. What accompanying information does `amountMinor` need to reconstruct the monetary amount?
5. Why must decimal places exceeding the currency's scale be rejected or explicitly rounded?
6. Which name is used by default to store enums, and what risk arises when renaming constants?
7. How does `@ConvertWith` differ in scope from a global converter registered in `Neo4jConversions`?
8. Why does a custom converter not automatically apply to parameters of string-based `@Query` methods?
9. When should you create a composite range index on currency, scale, and amountMinor?

Choose representations according to how the data will be queried. Spring Data Neo4j's default `BigDecimal` mapping works well when storing and restoring values as Strings; default enums store constant names, while enums with stable codes require an appropriate converter. For monetary values needing numeric filtering and sorting, store integers in the minor unit alongside currency and scale, bind codes explicitly in custom Cypher, and verify index usage via execution plans.

## References

- [Spring Data Neo4j 8.2 — Conversions and custom converters](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
- [Spring Data Neo4j — `Neo4jPersistentPropertyConverter` API](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/convert/Neo4jPersistentPropertyConverter.html)
- [Spring Data Neo4j — `ConvertWith` API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/ConvertWith.html)
- [Neo4j Cypher Manual — Property values and types](https://neo4j.com/docs/cypher-manual/current/values-and-types/property-structural-constructed/)
- [Neo4j Cypher Manual — Create range and composite indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/create-indexes/)
