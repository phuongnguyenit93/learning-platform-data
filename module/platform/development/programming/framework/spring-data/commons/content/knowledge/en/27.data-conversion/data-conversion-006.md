# Converting Value Objects, Enums, Currencies, and Custom ID Types

## 1. Preserving Meaning in the Domain, Choosing an Appropriate Representation When Persisting

In a sales application, `CustomerCode`, `OrderStatus`, `Money`, and `OrderId` might all be persisted using familiar data types such as strings, numbers, or UUIDs. However, they carry distinct meanings: a customer code has its own format rules, status accepts only a fixed set of values, money always comes with a currency unit, and an order ID must not be passed by mistake as a customer ID.

This lesson belongs to the **Data Conversion** chapter of the **SPRING_DATA_COMMONS** module. The objective is to design conversions between domain types and storage representations using Spring Data's shared abstractions, while recognizing the integration parts that depend on each data store type. These decisions also affect CRUD, derived query parameters, QBE, projections, and how data is paged and sorted.

A conversion contract must answer three questions:

1. What are valid values in the domain?
2. In what form does the data store actually persist that value?
3. When reading back or using it as a query criterion, does the interpretation remain consistent?

| Domain type | Possible representation | Decision to clarify |
| --- | --- | --- |
| `CustomerCode` | Normalized string | Case sensitivity, whitespace, legacy data |
| `OrderStatus` | Stable string code | Renaming enum constants, unrecognized codes, multi-version compatibility |
| `Money` | Decimal number and currency code; or formatted string | Scale, precision, querying by monetary value |
| `OrderId` | UUID string, native UUID, or store ID type | Repository ID type, ID generation, primary key mapping |

There is no single optimal representation across every store. For example, storing money as a string is convenient for illustrating two-way conversion, but usually unsuitable for requirements like summing totals or filtering by monetary amount ranges in a database.

## 2. Abstractions Participating in Conversion

### 2.1. Converter and ConversionService

`org.springframework.core.convert.converter.Converter<S, T>` describes a single direction of conversion from `S` to `T`; `ConversionService` is the API for invoking registered converters. Converters should not hold mutable state between invocations. When called properly by the conversion infrastructure per contract, the `source` argument of `convert` is not `null`; invalid data can be reported with `IllegalArgumentException`. [Spring Framework: Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html).

```mermaid
flowchart LR
    A[Domain object] --> B[Writing converter]
    B --> C[Stored value]
    C --> D[Reading converter]
    D --> E[Restored domain object]
```

Reading and writing are two independent directions. Having `Converter<CustomerCode, String>` does not mean Spring automatically infers the `String` to `CustomerCode` direction.

### 2.2. CustomConversions and Read/Write Direction

Spring Data provides `CustomConversions` to manage registrations by type pair. `@ReadingConverter` marks the direction from the store's representation to the domain; `@WritingConverter` marks the direction from the domain to the store's representation. Annotations only clarify intent; they do not register converters automatically. [Spring Data Commons: Custom Conversions](https://docs.spring.io/spring-data/commons/reference/custom-conversions.html).

The practical rule of this lesson is to use one concrete class per direction and register them explicitly in the active mapping configuration. Avoid creating overly broad converters like `Converter<Object, String>` just to call `toString()` for every object.

Do not equate Spring MVC's conversion service, JSON configuration, and persistence conversion. Using the same `Converter` interface does not mean these components share a single registry.

### 2.3. Scope of Commons and of the Store

Modules that implement their own object mapping such as MongoDB, Redis, Cassandra, and Relational have their own integration mechanisms. Spring Data JPA delegates mapping to the JPA provider; do not apply another module's custom conversion configuration verbatim to JPA. [Spring Data Commons: Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html).

The examples below use Java 17 and Spring's conversion API. Each `public` type is placed in its own Java file when practiced. The part calling `DefaultConversionService` illustrates in-memory conversion behavior; the MongoDB registration part at the end is a specifically scoped integration example.

## 3. Single-Value Object: Customer Code

### 3.1. Placing Rules on the Domain Type

Suppose a customer code in this system must consist of the `CUS-` prefix and exactly six digits. The domain accepts input with leading/trailing whitespace, normalizes to uppercase, and keeps a canonical representation for comparison.

```java
import java.util.Locale;
import java.util.Objects;

public record CustomerCode(String value) {

    public CustomerCode {
        Objects.requireNonNull(value, "value");
        value = value.strip().toUpperCase(Locale.ROOT);

        if (!value.matches("CUS-[0-9]{6}")) {
            throw new IllegalArgumentException("Invalid customer code");
        }
    }
}
```

This is the policy of the illustrative application. Do not apply uppercasing to every value object; emails, person names, or codes issued by external systems may require different contracts.

A record provides equality based on the `value` component. Because the constructor normalizes data, two values created from `" cus-000123 "` and `"CUS-000123"` will have the same domain representation.

### 3.2. Writing Both Directions

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class CustomerCodeReadConverter
        implements Converter<String, CustomerCode> {

    @Override
    public CustomerCode convert(String source) {
        return new CustomerCode(source);
    }
}
```

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class CustomerCodeWriteConverter
        implements Converter<CustomerCode, String> {

    @Override
    public String convert(CustomerCode source) {
        return source.value();
    }
}
```

The writer uses the `value()` accessor, not relying on the record's `toString()`. Log-oriented representations may change and should not alter the persisted data format.

The reader goes through the constructor to properly restore invariants. If legacy data contains `"CUS-X"`, reading must fail under this contract. Do not catch the error and return a default code that causes the record to be attached to the wrong customer.

### 3.3. Observing a Conversion Round-Trip

```java
import org.springframework.core.convert.support.DefaultConversionService;

var conversions = new DefaultConversionService();
conversions.addConverter(new CustomerCodeReadConverter());
conversions.addConverter(new CustomerCodeWriteConverter());

CustomerCode original = new CustomerCode(" cus-000123 ");
String stored = conversions.convert(original, String.class);
CustomerCode restored = conversions.convert(stored, CustomerCode.class);

System.out.println(stored);                     // CUS-000123
System.out.println(original.equals(restored));  // true
```

This snippet only uses the newly created registry. It does not configure a repository or write data to any store.

When normalization exists, the desired condition is that `read(write(domainValue))` equals the original domain value. The opposite direction may produce a canonical representation: `write(read(" cus-000123 "))` returns `"CUS-000123"`, not keeping the exact input string. Therefore, clearly decide whether the system allows normalizing legacy data when re-saving.

## 4. Enum: Choosing Storage Codes Independent of Constant Names

### 4.1. Do Not Use Ordinal Positions to Express Business Meaning

If you store an enum's `ordinal()`, inserting a constant in the middle of the list can cause the same number to point to a different status. Storing the constant name with `name()` avoids positional dependency, but still depends on naming choices in source code.

One option in the illustrative system is defining dedicated stable codes:

```java
public enum OrderStatus {
    CREATED("N"),
    PAID("P"),
    CANCELLED("C");

    private final String storageCode;

    OrderStatus(String storageCode) {
        this.storageCode = storageCode;
    }

    public String storageCode() {
        return storageCode;
    }

    public static OrderStatus fromStorageCode(String code) {
        return switch (code) {
            case "N" -> CREATED;
            case "P" -> PAID;
            case "C" -> CANCELLED;
            default -> throw new IllegalArgumentException(
                    "Unsupported order status code");
        };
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

The codes `N`, `P`, `C` become part of the data contract. Renaming `CREATED` to `PLACED` in Java does not force changing code `N`; conversely, changing code `N` to `NEW` requires a compatibility plan and data migration.

### 4.2. Decisions When Encountering an Unknown Code

The example intentionally throws an error on unknown codes. Another system might need to read records created by a newer version, yet returning `UNKNOWN` also carries risk: when written back, the original code could be lost.

If preserving unknown codes is necessary, a wrapper retaining `rawCode` may fit better than a plain enum. If choosing to reject, monitor read errors and establish a data handling procedure. Do not automatically turn an unknown code into `CREATED`, because that changes business state.

In a rolling deployment, the new reading version can be rolled out before the version that starts writing new codes. Once all readers understand the format, writers switch to producing the new data. This is an application deployment decision, not an automatic feature of the converter.

## 5. Currency: Amount and Unit Must Travel Together

### 5.1. Defining the Money Contract

`19.95 USD` and `19.95 VND` are two different values. A converter that only writes `amount` already loses information if the system handles multiple currencies.

The example uses `BigDecimal` for the amount and `Currency` for the currency code. `Currency.getCurrencyCode()` provides codes such as `USD`; display symbols like `$` are not unambiguous identifiers for a storage contract. [Java API: Currency](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Currency.html).

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {

    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        int scale = switch (currency.getCurrencyCode()) {
            case "VND", "JPY" -> 0;
            case "USD", "EUR" -> 2;
            default -> throw new IllegalArgumentException(
                    "Currency not supported by the application");
        };

        amount = amount.setScale(scale, RoundingMode.UNNECESSARY);
    }
}
```

The scale table here is **the illustrative application's finalized policy**, not a complete currency catalog. `Currency.getDefaultFractionDigits()` can provide reference metadata, but does not replace agreements on product scale, historical data, or supported currencies.

The constructor does not round automatically. For example, `USD 19.999` is rejected because representing it with two decimal digits would lose data. If the application needs to round taxes or discounts, that rule must be applied explicitly before constructing the value to persist.

`BigDecimal.equals` distinguishes both value and scale, whereas `compareTo` compares numeric values differently. Normalizing scale in the constructor keeps record equality consistent with the example contract. When creating decimal numbers from constants, use strings like `new BigDecimal("19.95")` to avoid introducing binary floating-point inaccuracy. [Java API: BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html).

### 5.2. String Converter to Illustrate a Two-Way Contract

Suppose the storage field uses the exact format `CURRENCY_CODE|AMOUNT`, such as `USD|19.95`. This format is for machine-readable data, not using user-locale grouping separators or decimal marks.

```java
import java.math.BigDecimal;
import java.util.Currency;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class MoneyReadConverter implements Converter<String, Money> {

    @Override
    public Money convert(String source) {
        int separator = source.indexOf('|');

        if (separator != 3
                || separator != source.lastIndexOf('|')
                || separator == source.length() - 1) {
            throw new IllegalArgumentException("Invalid stored money format");
        }

        String currencyCode = source.substring(0, separator);
        String amountText = source.substring(separator + 1);

        if (!currencyCode.matches("[A-Z]{3}")
                || !amountText.matches("-?[0-9]+(?:[.][0-9]+)?")) {
            throw new IllegalArgumentException("Invalid stored money component");
        }

        return new Money(
                new BigDecimal(amountText),
                Currency.getInstance(currencyCode));
    }
}
```

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class MoneyWriteConverter implements Converter<Money, String> {

    @Override
    public String convert(Money source) {
        return source.currency().getCurrencyCode()
                + "|"
                + source.amount().toPlainString();
    }
}
```

```java
import java.math.BigDecimal;
import java.util.Currency;

Money price = new Money(new BigDecimal("19.95"), Currency.getInstance("USD"));
String stored = new MoneyWriteConverter().convert(price);
Money restored = new MoneyReadConverter().convert(stored);

System.out.println(stored);                  // USD|19.95
System.out.println(price.equals(restored));  // true
```

The reader accepts only a single separator and the specified decimal number syntax. Values like `USD|1,000.00`, `USD|19.999`, `ABC|10.00`, or strings missing the currency unit are rejected by the corresponding validation steps.

A delimiter-based format is safe here only because both components are tightly constrained. Do not infer that person names, addresses, or free-form content can be concatenated arbitrarily the same way without escaping or structured formatting.

### 5.3. When Is a Structured Representation Needed?

If you need to filter `amount >= 100`, sum revenue, or index by currency and amount, prefer a design with a separate numeric field alongside a currency code field. How this is implemented depends on the store:

| Representation | Interpretation and trade-offs |
| --- | --- |
| String `USD|19.95` | A single simple value; string comparison does not reflect monetary ordering |
| Decimal `amount` and string `currency` | Keeps both components queryable; must finalize precision, scale, and actual mapping |
| Integer minor units with currency code | Requires scale convention; must control overflow and representability |
| Nested object in a document | Preserves money structure; field names and numeric types must be configured and tested in the store |

For example, lexicographical ordering of `USD|100.00` and `USD|20.00` is not numerical ordering. Registering a converter cannot change how the database compares strings. Similarly, do not directly add amounts of different currencies just because both amounts are `BigDecimal`.

A `Money -> String` converter produces a single string value; it does not distribute data into two columns automatically. If two columns or a two-field document is needed, use structured mapping or the module's appropriate converter mechanism. Do not assume `BigDecimal` is always stored by the driver as the same native type across all versions and configurations.

## 6. Custom ID Types: Preserving Type Safety at the Repository Boundary

### 6.1. Creating a Wrapper for UUID

```java
import java.util.Objects;
import java.util.UUID;

public record OrderId(UUID value) {

    public OrderId {
        Objects.requireNonNull(value, "value");
    }

    public static OrderId newId() {
        return new OrderId(UUID.randomUUID());
    }

    public static OrderId parse(String text) {
        UUID parsed = UUID.fromString(text);

        if (!parsed.toString().equalsIgnoreCase(text)) {
            throw new IllegalArgumentException("ID must be in standard UUID format");
        }

        return new OrderId(parsed);
    }
}
```

The example chooses standard hyphenated textual UUID format and accepts uppercase or lowercase when reading. The post-parse comparison condition prevents the input contract from depending on whether the UUID parser accepts shorthand forms.

Another type `CustomerId(UUID value)` still needs to be a separate Java type. That way, a method accepting `OrderId` cannot mistakenly receive `CustomerId` even though both wrap a UUID.

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class OrderIdReadConverter implements Converter<String, OrderId> {

    @Override
    public OrderId convert(String source) {
        return OrderId.parse(source);
    }
}
```

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class OrderIdWriteConverter implements Converter<OrderId, String> {

    @Override
    public String convert(OrderId source) {
        return source.value().toString();
    }
}
```

If the schema uses native UUIDs, you can design an `OrderId <-> UUID` pair instead of this string pair. In that case, identify which representation the store and driver actually support; in the current example, the chosen contract is string.

### 6.2. Declaring the Repository with the Right Type Still Needs Mapping

`Repository<T, ID>` records the domain type and identifier type; methods like `findById` use the declared ID type. [Spring Data Commons: Core concepts](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html).

```java
import org.springframework.data.annotation.Id;

public record PurchaseOrder(
        @Id OrderId id,
        CustomerCode customerCode,
        OrderStatus status,
        Money total) {
}
```

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface PurchaseOrderRepository
        extends CrudRepository<PurchaseOrder, OrderId> {

    List<PurchaseOrder> findByStatus(OrderStatus status);
}
```

The domain above illustrates modules that implement their own mapping with corresponding support; the MongoDB configuration below is one example. `@Id` and generic `OrderId` do not automatically guarantee every store supports this wrapper as a primary key.

Three separate tasks must be solved: mapping the `id` property to the primary key, converting the wrapper to the store's key representation, and deciding who generates the ID. The reader only restores the ID from data; it does not call `newId()` to replace a malformed or missing ID.

With IDs assigned by the application before saving, you must also check the new-entity detection mechanism. A non-`null` ID can affect whether the store chooses insert or update; a converter does not resolve that decision automatically. Choose a new-entity strategy suited to the module rather than treating UUID generation as the entire persistence configuration.

## 7. Registration: From In-Memory Example to Store Configuration

### 7.1. Registry for Observing Conversions

```java
import org.springframework.core.convert.support.DefaultConversionService;

var conversions = new DefaultConversionService();

conversions.addConverter(new CustomerCodeReadConverter());
conversions.addConverter(new CustomerCodeWriteConverter());
conversions.addConverter(new OrderStatusReadConverter());
conversions.addConverter(new OrderStatusWriteConverter());
conversions.addConverter(new MoneyReadConverter());
conversions.addConverter(new MoneyWriteConverter());
conversions.addConverter(new OrderIdReadConverter());
conversions.addConverter(new OrderIdWriteConverter());

System.out.println(conversions.convert(OrderStatus.PAID, String.class)); // P
System.out.println(conversions.convert("P", OrderStatus.class));         // PAID
```

When added directly to `DefaultConversionService`, the service processes type pairs; it does not use read/write annotations to determine persistence direction. Annotations play their role when Spring Data's infrastructure processes custom conversion registration.

`canConvert(String.class, Money.class)` only indicates that a matching conversion path exists in the registry; it does not guarantee every string can be converted. `USD|abc` is still invalid data.

### 7.2. Scoped Integration Example for MongoDB

If the application uses Java configuration based on `AbstractMongoClientConfiguration`, add the following method to the existing configuration class. Do not create a duplicate connection configuration just to register converters.

```java
import org.springframework.data.mongodb.core.convert.MongoCustomConversions
        .MongoConverterConfigurationAdapter;

@Override
protected void configureConverters(MongoConverterConfigurationAdapter adapter) {
    adapter.registerConverter(new CustomerCodeReadConverter());
    adapter.registerConverter(new CustomerCodeWriteConverter());
    adapter.registerConverter(new OrderStatusReadConverter());
    adapter.registerConverter(new OrderStatusWriteConverter());
    adapter.registerConverter(new MoneyReadConverter());
    adapter.registerConverter(new MoneyWriteConverter());
    adapter.registerConverter(new OrderIdReadConverter());
    adapter.registerConverter(new OrderIdWriteConverter());
}
```

This is a method snippet inside a configuration class, not a standalone Java file. It requires Spring Data MongoDB; having only the Commons dependency does not provide `MongoConverterConfigurationAdapter`. The `configureConverters` hook belongs to MongoDB configuration and participates in creating custom conversions. [MongoConfigurationSupport API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/config/MongoConfigurationSupport.html).

The standard mapping configuration of `AbstractMongoClientConfiguration` uses custom conversions when creating `MappingMongoConverter`. If the application manually constructs a mapping converter or has multiple connections, ensure the registry is wired into the exact mapper serving that repository. [AbstractMongoClientConfiguration API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/config/AbstractMongoClientConfiguration.html).

In this example, the representation is intentionally chosen as string for all four value types. After integration, still inspect the actual persisted data, especially the primary key field. Do not infer from the class names `UUID` or `OrderId` that the database definitely stores binary UUIDs or auto-generates keys for the wrapper.

### 7.3. Type-Based Registration Changes How Mapping Views That Type

Custom conversions also interact with the simple types set: a type with a writing converter to a supported simple type may be treated as a single value, instead of continuing to be analyzed as a nested object. [CustomConversions API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/CustomConversions.html).

The design consequence is that you cannot both register `Money -> String` and simultaneously assume the mapper will keep saving `money.amount` and `money.currency` as two nested components. You must choose a consistent mapping contract for that processing path.

## 8. When the Same Type Needs Different Per-Property Policies

Suppose two properties both have type `String`, yet only one property needs code normalization. Registering a global `Converter<String, String>` is too broad in scope: identical type pairs do not carry enough information to distinguish the intent of two fields.

Design options include:

- Capturing meaning in a dedicated type like `CustomerCode` instead of keeping everything as `String`.
- Using separate mapping or adapters for the storage data layer.
- If supported by the module, using per-property value conversion.

Commons provides `PropertyValueConverter` with `read`, `write` directions, conversion context, and dedicated `readNull`, `writeNull` hooks. Support availability and how to configure properties must be checked in the module being used; do not treat a Commons annotation as a guarantee that every store executes it. [PropertyValueConverter API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/PropertyValueConverter.html).

You must also distinguish converters meant for normalization from business behavior. Converting `CustomerCode` to a string is not the place to look up customers, check credit limits, or update total revenue. Converters should focus on representation transformation so read and write behavior remains predictable.

## 9. Null, Invalid Data, and Legacy Data Compatibility

| Case | Contract to decide |
| --- | --- |
| Property with `null` value | Is it allowed; does the store keep null or omit the field; how does the domain restore it |
| Empty string | Is it invalid data, a valid empty value, or a legacy form with a special policy |
| Unrecognized enum | Reject, preserve the raw code, or provide an extensible representation |
| Money with wrong scale | Reject or execute an explicit rounding rule before conversion |
| Invalid ID | Report a data error; do not generate a replacement ID in the reader |
| Missing a Money component | Report an error or apply a defined data repair procedure |

A constructor rejecting `null` only constrains the inside of an already created value object. An entity's `Money` property can still be `null` if the entity and mapping allow it. Do not infer that `Objects.requireNonNull(amount)` has made the entire `total` property required in the database.

Do not call `converter.convert(null)` directly to deduce the null behavior of the entire persistence pipeline. Null may be handled by the infrastructure before the converter; missing fields and null fields must also be observed per store.

A reader should fail diagnosably when data does not meet the contract. Avoid catching all exceptions and returning `null`, `0`, or a default status, as that turns invalid data into an apparently valid result.

When changing an existing format, maintain the ability to read old data during the transition period or migrate the data beforehand. A new writer does not make old records change format automatically. For enums and Money, keep documentation of the data contract so operators understand what a code or scale means.

## 10. Impact on Queries, QBE, Projections, and Sorting

A successful `read(write(value))` cycle in memory does not prove every query path uses the same converter.

| Operation | What to observe after store integration |
| --- | --- |
| `save` then read back | Actual stored native value, restored domain type, and equality |
| `findById(OrderId)` | Does the query key representation match the stored key |
| `findByStatus(OrderStatus.PAID)` | Does the condition sent to the store use code `P` per contract |
| QBE with value objects | Matcher, property mapping, and actual matched representation |
| Hand-written or native queries | Do they go through parameter mapping; do literals need domain form or store form |
| Projection | Does the result type returned from a specific query path match expectations |
| Sort, range query, pagination | Does the ordering applied by the database reflect domain meaning |

These rows are scenarios to verify per module, not guarantees of identical behavior across all repositories. Derived queries and queries with hand-written literals may travel through different processing paths.

For example, if `Money` is stored as a string, sorting by `total` will be subject to the store's string sorting rules. That order determines which elements appear on each page. A Java converter cannot turn database string sorting into monetary amount sorting after the query has already completed.

If `CustomerCode` is normalized on write while the legacy database still holds values with whitespace or lowercase letters, querying with the canonical form may fail to match old records. Plan data normalization and corresponding indexes instead of only fixing the converter.

Auditing remains the responsibility of each module's auditing infrastructure. A value object having a converter does not automatically populate creation date, modification date, or modifier user on records.

## 11. Practice Observing Conversion Contracts

In a demo application with a chosen store, follow this sequence:

1. Write down the representation table for the four types: `CustomerCode -> String`, `OrderStatus -> String`, `Money -> String`, `OrderId -> String` within the example's scope.
2. Register all eight converters into a registry for in-memory testing. Observe round-trips with customer codes, each status, USD/VND amounts, and valid UUIDs.
3. Test invalid data: malformed code, unknown enum code, money missing currency, money exceeding scale, non-standard UUID format. Identify at which step the error is raised.
4. Add the converters to the mapping configuration of the active store. Create an order and read it back via the repository, then inspect the actual stored native data.
5. Look up using `findById`, derived query by status, and a hand-written query if supported by the module. Compare actual parameters with the chosen representation.
6. Test records with null or missing fields according to store capabilities; explain the difference from an existing value object with an invalid component.
7. Compare sorting money stored as a string against a design using a decimal field. Explain the schema choice before adding range queries or pagination by monetary amount.
8. Simulate renaming an enum constant in source code while keeping the storage code unchanged; then try adding a new code to recognize cross-version compatibility requirements.

The expected outcome is being able to explain that the domain preserves meaning through dedicated types, converters perform transformation with an explicit contract, and the store persists as well as queries the chosen representation properly. A configuration is only complete when the read, write, and relevant query paths all align with the data module being used.