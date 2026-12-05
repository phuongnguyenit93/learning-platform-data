# Read and Write Converters Between Domain Types and Neo4j Value

## Lesson Objectives

Java entities often contain data types expressed in business domain language, whereas Neo4j stores properties using value types supported by Cypher and the Neo4j Java Driver. A domain type such as `Money`, `EmailAddress`, or `ProductCode` may need to be converted into a string, number, or another value type when writing to the graph, and then restored into a Java object when reading.

Spring Data Neo4j (SDN) supports default conversions and allows you to add custom converters. This lesson explains two main scopes:

- **Global converter:** registered with `Neo4jConversions`, applied by source/target type pair across the application.
- **Per-property converter:** uses `@ConvertWith` to specify custom conversion logic for a single attribute on a node or relationship properties class.

You will implement the write direction from a domain type to Neo4j Driver `Value`, the reverse read direction, converter registration, null handling, and persistence/retrieval testing to ensure data integrity.

## 1. Why Do You Need a Converter?

SDN already supports many common Java types out of the box without custom converters. For example:

| Java Type | Commonly Used Cypher Type |
|---|---|
| `String` | `STRING` |
| `Boolean` | `BOOLEAN` |
| `Integer`, `Long` | `INTEGER` |
| `Double` | `FLOAT` |
| `LocalDate` | `DATE` |
| `LocalDateTime` | `LOCAL DATETIME` |
| `ZonedDateTime` | `DATETIME` |
| `Duration`, `Period` | `DURATION` |
| `UUID` | `STRING` |
| `URI`, `URL` | `STRING` |
| `Enum` | `STRING` |
| `BigDecimal`, `BigInteger` | `STRING` |

The list of supported types and mapping behavior can vary across SDN versions. Check the conversion table for the exact version your project uses before writing a converter for an already supported type.

Custom converters are useful when:

- The domain model uses value objects instead of primitive types.
- Data needs normalization before saving, such as product codes or email addresses.
- A Java type needs to be represented in a custom format in the graph.
- A repository method needs to convert domain parameters into types the Neo4j Driver can write.
- One property requires a different storage format than other properties of the same type elsewhere.

For example, a domain model uses `Money` containing an amount and a currency unit. Neo4j does not directly store a Java `Money` object as a property. We can encode the object into the string `VND|125000.00`, store that string, and parse it back when reading.

## 2. Conversion Flow Between Java and Neo4j Value

In SDN, the Neo4j Java Driver represents property values using `org.neo4j.driver.Value`. Converters bridge the gap between the domain type and this type.

```mermaid
flowchart LR
    A[Java domain value] -->|write converter| B[Neo4j Driver Value]
    B --> C[Cypher property]
    C --> D[Neo4j Driver Value]
    D -->|read converter| E[Java domain value]
```

Both directions have distinct meanings:

- **Write:** converts a Java object into a `Value` that the driver can write as a property.
- **Read:** reads a `Value` from a record/node and reconstructs the Java object.

For entity properties, both directions are usually required so SDN can save and load the entity. If a converter is only used to convert input parameters of a custom repository query into Cypher values, the write direction from Java to `Value` may suffice.

Do not confuse property converters with entity mapping. A converter handles a single property value; SDN remains responsible for mapping nodes, labels, IDs, and relationships.

## 3. Building the `Money` Domain Type

Let's use a value object for illustration. `Money` holds the amount as a `BigDecimal` and the currency unit as a `Currency`:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {

    public Money {
        Objects.requireNonNull(amount, "amount must not be null");
        Objects.requireNonNull(currency, "currency must not be null");
    }

    public String toStorageValue() {
        return currency.getCurrencyCode() + "|" + amount.toPlainString();
    }

    public static Money fromStorageValue(String value) {
        int separator = value.indexOf('|');

        if (separator != 3 || separator == value.length() - 1) {
            throw new IllegalArgumentException(
                    "Invalid Money value: " + value);
        }

        Currency currency =
                Currency.getInstance(value.substring(0, separator));
        BigDecimal amount =
                new BigDecimal(value.substring(separator + 1));

        return new Money(amount, currency);
    }
}
```

The storage format follows the structure `CURRENCY_CODE|AMOUNT`. For example:

| Java Object | String Stored in Neo4j |
|---|---|
| `Money(125000.00, VND)` | `VND|125000.00` |
| `Money(19.95, USD)` | `USD|19.95` |

This format is merely an illustrative choice. When choosing a storage format, ensure that:

- It can be parsed back consistently.
- There are clear rules for scale, rounding, and currency units.
- Legacy data remains readable when the format evolves.
- Untrusted data is not passed to the parser without validation.

In a real-world application, you can add a version prefix to the string if the format will evolve, such as `v1|VND|125000.00`. If you need to filter or sort by amount in Cypher, storing the whole object as one string may be unsuitable because the database cannot compare the numeric part as a numeric property. In that case, choose a better property model, such as storing amount and currency as two separate properties.

## 4. Global Converter Using GenericConverter

When the same domain type is used across multiple entities or multiple repository methods, you can register a global converter. SDN uses `org.springframework.core.convert.converter.GenericConverter` to explicitly declare convertible type pairs.

Example of a bidirectional converter for `Money` and Neo4j Driver `Value`:

```java
import java.util.Set;

import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.core.convert.converter.GenericConverter;
import org.springframework.core.convert.converter.GenericConverter.ConvertiblePair;

public class MoneyValueConverter implements GenericConverter {

    private static final Set<ConvertiblePair> CONVERTIBLE_TYPES = Set.of(
            new ConvertiblePair(Money.class, Value.class),
            new ConvertiblePair(Value.class, Money.class)
    );

    @Override
    public Set<ConvertiblePair> getConvertibleTypes() {
        return CONVERTIBLE_TYPES;
    }

    @Override
    public Object convert(
            Object source,
            TypeDescriptor sourceType,
            TypeDescriptor targetType) {

        if (source == null) {
            return null;
        }

        if (Money.class.isAssignableFrom(sourceType.getType())) {
            Money money = (Money) source;
            return Values.value(money.toStorageValue());
        }

        if (Value.class.isAssignableFrom(sourceType.getType())) {
            Value value = (Value) source;
            return value.isNull()
                    ? null
                    : Money.fromStorageValue(value.asString());
        }

        throw new IllegalArgumentException(
                "Unsupported conversion from " + sourceType
                        + " to " + targetType);
    }
}
```

The two `ConvertiblePair` entries declare:

- `Money.class -> Value.class`: used when writing a domain object to a property.
- `Value.class -> Money.class`: used when reading a property back into a domain object.

On the write side, `Values.value(...)` creates a driver `Value` containing a string. On the read side, the converter checks for null and extracts the string via `asString()` to recreate `Money`.

If a converter only serves custom query parameters and is not used to hydrate entity properties, you can register only the `Money.class -> Value.class` pair. When reading the domain type from an entity property is needed, the reverse direction must be present.

## 5. Registering the Converter in Neo4jConversions

A global converter needs to be registered so SDN knows how to use it. Declare a `Neo4jConversions` bean:

```java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.convert.Neo4jConversions;

@Configuration
public class Neo4jConversionConfiguration {

    @Bean
    Neo4jConversions neo4jConversions() {
        return new Neo4jConversions(
                Set.of(new MoneyValueConverter())
        );
    }
}
```

`Neo4jConversions` manages SDN's default conversions and the additional set of converters provided by the application. You can register multiple converters in the collection passed to the constructor.

If you do not provide this bean, SDN creates its default conversion set and unregistered custom converters will not be used. Therefore, when testing a converter and finding that it is not applied, verify that the application context actually uses the `Neo4jConversions` bean containing that converter.

A global converter affects every property or parameter with the corresponding type pair. Declare type pairs specifically enough, and avoid registering multiple overlapping converters for the same pair that could make converter selection unpredictable.

## 6. Using the Global Converter in an Entity

Once registered, the entity can use the `Money` type directly:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String id;

    private String name;

    private Money price;

    // Constructors, getters, and setters omitted.
}
```

When saving:

```java
Product product = new Product(
        "P-100",
        "Keyboard",
        new Money(new BigDecimal("125000.00"),
                  Currency.getInstance("VND"))
);

productRepository.save(product);
```

SDN converts `price` through the registered converter. Neo4j stores the `price` property as a string. When reading the entity back, SDN receives the property's `Value` and invokes the converter in reverse to construct `Money`.

Cypher to inspect the stored value:

```cypher
MATCH (p:Product {id: 'P-100'})
RETURN p.price AS storedPrice
```

Expected result:

```text
VND|125000.00
```

If the converter is used for an entity property, test the full save-and-read lifecycle. Checking only the returned Cypher string proves the write direction; it does not prove the read direction correctly restores the domain object.

## 7. Per-Property Converter Using @ConvertWith

You do not always want to apply conversion to every property of the same type. If a single field needs a custom storage format, SDN provides `@ConvertWith`.

A property-level converter must implement `Neo4jPersistentPropertyConverter<T>`. The interface has two methods:

- `write(T source)`: converts the Java type to a driver `Value`.
- `read(Value source)`: converts a driver `Value` back to the Java type.

Example:

```java
import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.data.neo4j.core.convert.Neo4jPersistentPropertyConverter;

public class MoneyPropertyConverter
        implements Neo4jPersistentPropertyConverter<Money> {

    @Override
    public Value write(Money source) {
        if (source == null) {
            return Values.NULL;
        }

        return Values.value(source.toStorageValue());
    }

    @Override
    public Money read(Value source) {
        if (source == null || source.isNull()) {
            return null;
        }

        return Money.fromStorageValue(source.asString());
    }
}
```

Attach the converter to the specific field:

```java
@Node("Product")
public class Product {

    @Id
    private String id;

    private String name;

    @ConvertWith(converter = MoneyPropertyConverter.class)
    private Money price;

    // Constructors, getters, and setters omitted.
}
```

Import the annotation:

```java
import org.springframework.data.neo4j.core.convert.ConvertWith;
```

This approach is suitable when only `Product.price` requires a special format. A `Money` property on another entity can still use global conversion or a different mapping approach.

When `write()` needs to represent null, return `Values.NULL` instead of returning Java `null`. When reading, the converter can return `null` if the driver value is null. Keep null-handling behavior consistent with your application's domain rules.

## 8. Using converterRef When the Converter Is a Spring Bean

If the converter needs dependencies managed by Spring, you can register it as a bean and reference it via `converterRef`. This is an alternative implementation to the converter class with a default constructor from the previous section. For a single property, choose the converter instantiation method that matches its dependency needs; do not declare two different converters simultaneously for the same field.

```java
@Component("moneyPropertyConverter")
public class MoneyPropertyConverter
        implements Neo4jPersistentPropertyConverter<Money> {

    private final MoneyFormatPolicy formatPolicy;

    public MoneyPropertyConverter(MoneyFormatPolicy formatPolicy) {
        this.formatPolicy = formatPolicy;
    }

    @Override
    public Value write(Money source) {
        if (source == null) {
            return Values.NULL;
        }

        return Values.value(formatPolicy.format(source));
    }

    @Override
    public Money read(Value source) {
        if (source == null || source.isNull()) {
            return null;
        }

        return formatPolicy.parse(source.asString());
    }
}
```

Property referencing the bean:

```java
@ConvertWith(converterRef = "moneyPropertyConverter")
private Money price;
```

The referenced bean must exist in the application context and implement `Neo4jPersistentPropertyConverter`. When `converterRef` is set, SDN prioritizes the bean with that name over the class specified via the `converter` attribute.

Use `converter = SomeConverter.class` when the converter can be instantiated with a default constructor and requires no dependencies. Use `converterRef` when constructor injection, configuration, or supporting services are needed.

## 9. Applying to Relationship Properties

Per-property converters are not limited to fields on node entities. They can also be used for attributes inside classes annotated with `@RelationshipProperties`.

```java
@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long id;

    @ConvertWith(converter = MoneyPropertyConverter.class)
    private Money monthlyFee;

    @TargetNode
    private Group group;

    // Constructors, getters, and setters omitted.
}
```

This example uses `Money` to represent a membership fee on the relationship. The converter only controls how `monthlyFee` is stored/read; SDN still manages the relationship's identity, edge type, and target node according to the declared mapping.

If the same `Money` type appears in multiple places with identical storage rules, a global converter can reduce repetitive configuration. If individual properties have different rules, `@ConvertWith` helps narrow the scope of impact.

## 10. Converters for Repository Query Parameters

Custom converters are also useful when a repository method accepts a domain type as a parameter:

```java
@Query("MATCH (p:Product) " +
       "WHERE p.price = $price " +
       "RETURN p")
List<Product> findProductsByPrice(@Param("price") Money price);
```

If SDN needs to convert `Money` into a Cypher value for the `$price` parameter, a global converter with the `Money -> Value` pair enables one-way conversion. If the query also returns an entity containing a `Money` property, the corresponding read direction is required for that property.

For a dedicated converter attached via `@ConvertWith`, conversion is applied to the property and to repository method parameters mapped to that property in derived queries and Query by Example. This mechanism does not apply in the same way to parameters of string-based queries such as `@Query`; for custom string-based Cypher queries, use an appropriate global converter or manually convert the parameter to a driver value before binding.

Do not assume an entity property converter automatically converts every nested object in arbitrary custom Cypher queries. Explicitly verify parameter types, query execution paths, and test with the exact repository method type.

## 11. Choosing Between Global Converter and Per-Property Converter

| Criterion | `Neo4jConversions` + `GenericConverter` | `@ConvertWith` |
|---|---|---|
| Scope | By type pair across the entire application | A single specific property |
| Interface | `GenericConverter` | `Neo4jPersistentPropertyConverter<T>` |
| Conversion direction | Declared via `ConvertiblePair` | `write` and `read` methods |
| Registration | `Neo4jConversions` bean | Annotation on the property |
| Dependency injection | Converter can be managed as a bean if configured appropriately | Uses `converterRef` |
| Use for custom query parameters | Can register a write pair `DomainType -> Value` | Does not apply to string-based `@Query` via the same mechanism |
| Best fit | A domain type with uniform storage rules | A single field requiring custom storage rules |

Selection rules:

- Use a global converter if all properties of type `Money` require the same format.
- Use `@ConvertWith` if only one field needs a special format.
- Use `converterRef` when dependencies from Spring are needed.
- Do not write a converter if SDN already supports the type directly and the default rules meet your needs.

## 12. Nulls, Malformed Data, and Compatibility

Converters form the boundary between domain data and stored data. Edge cases must be handled explicitly.

**Null:** A property without a value can be represented by null/absence of the property in the graph. With `Neo4jPersistentPropertyConverter`, return `Values.NULL` on write and return null on read when the source is null. Do not turn null into the string `"null"` unless that is an intentional data convention.

**Malformed data:** If a string cannot be parsed into `Money`, throw an error with enough context to identify the property and invalid format. Do not silently return a zero amount or a default currency, as doing so masks corrupted data.

**Precision:** Use `BigDecimal` for monetary values. Do not convert through `double` if the business domain requires decimal precision.

**Format changes:** When migrating from `VND|125000.00` to a new format, have a strategy to read legacy data or migrate the graph. A new converter should only be deployed after defining how nodes saved in the previous format are handled.

**Queryability:** If data is encoded into a single string, Cypher can only filter/sort by that string. If the business logic needs to filter by amount or currency separately, consider storing them as separate properties using an appropriate mapping model instead of encoding everything into one property.

**Type safety:** A converter must return a driver type that can be written as a Neo4j property. Neo4j does not allow storing an arbitrary Java object or unsupported nested structure as a single property.

If a domain object needs to be split into multiple separate properties on a node or relationship, a single-property converter to one `Value` may not be the right model. SDN offers `@CompositeProperty` for maps and lets you provide a `Neo4jPersistentPropertyToMapConverter` to decompose a domain type into a map and reassemble the object from the map. Entries are stored as separate properties on the node/relationship rather than storing the entire nested map as a single property.

## 13. Testing Converters and Entity Lifecycle

Converters should be tested at two levels.

### Unit Tests for Conversion Rules

Verify round-trip conversion:

```java
class MoneyPropertyConverterTest {

    private final MoneyPropertyConverter converter =
            new MoneyPropertyConverter();

    @Test
    void shouldRoundTripMoney() {
        Money original = new Money(
                new BigDecimal("125000.00"),
                Currency.getInstance("VND")
        );

        Value stored = converter.write(original);
        Money restored = converter.read(stored);

        assertEquals(original, restored);
    }

    @Test
    void shouldRepresentNullWithDriverNullValue() {
        assertTrue(converter.write(null).isNull());
        assertNull(converter.read(Values.NULL));
    }
}
```

Round-trip tests help catch cases where `write` produces a format that `read` cannot parse. Add cases for negative numbers, decimal scales, invalid currency codes, and strings missing delimiters if those situations can occur.

### Integration Tests with Neo4j

Unit tests do not prove SDN has registered and used the converter. Verify through the repository:

```java
@DataNeo4jTest
class ProductMoneyConversionTest {

    @Autowired
    private ProductRepository productRepository;

    @Test
    void shouldPersistAndReadMoneyProperty() {
        Money price = new Money(
                new BigDecimal("125000.00"),
                Currency.getInstance("VND")
        );

        Product product = new Product("P-100", "Keyboard", price);
        productRepository.save(product);

        Product loaded = productRepository.findById("P-100")
                .orElseThrow();

        assertEquals(price, loaded.getPrice());
    }
}
```

If using a global converter, the test must initialize an application context with the `Neo4jConversions` bean containing the converter. If using `@ConvertWith`, verify the annotation and bean reference if applicable.

The test suite should cover:

1. Saving an entity with a domain-typed property.
2. Reading the entity and verifying the domain object is accurately restored.
3. Inspecting the actual property value in Neo4j using Cypher.
4. Saving and reading null values.
5. Testing malformed data.
6. Testing repository methods that accept the domain type as a parameter.
7. Testing properties on `@RelationshipProperties` if used.
8. Confirming converters do not alter properties of the same type outside their custom configuration scope.

## 14. Common Mistakes

| Mistake | Cause | How to Fix |
|---|---|---|
| Entity writes succeed, but reads fail | Only the `DomainType -> Value` direction was registered | Add the `Value -> DomainType` direction |
| Converter is never invoked by SDN | Not registered in `Neo4jConversions` or wrong property annotation | Check the bean and `@ConvertWith` configuration |
| Stored value is formatted inconsistently | Write and read use different rules | Centralize formatting in a shared function and write round-trip tests |
| Null causes errors on save | Converter returns Java null instead of driver null value | Use `Values.NULL` in property converters |
| Wrong property type when reading | Cypher property does not match the type expected by the converter | Check the actual type and `Value` accessor |
| Converter applies more broadly than intended | Global converter registered for a type used in multiple places | Use `@ConvertWith` for the property needing custom rules |
| `converterRef` cannot be found | Incorrect bean name or bean does not implement the right interface | Check bean name and `Neo4jPersistentPropertyConverter` type |
| Custom `@Query` does not convert parameters as expected | Confusing per-property conversion with string-based query parameter conversion | Register a global converter or convert the value explicitly before binding |
| Format change breaks loading of legacy data | No compatibility/migration strategy | Support reading multiple versions or migrate data first |
| Encoding multiple fields into one string makes filtering hard | Storage representation is unsuitable for querying | Store as separate properties or use composite mapping |

## 15. Self-Check

1. Why does a domain type like `Money` require a converter before being stored as a Neo4j property?
2. Which type pairs does `GenericConverter` declare for bidirectional conversion?
3. Why does a converter used for entity properties need both write and read directions?
4. What role does `Neo4jConversions` play in registering global converters?
5. What is the difference between a global converter and `@ConvertWith`?
6. Which two methods must `Neo4jPersistentPropertyConverter<T>` implement?
7. When should you use `converterRef` instead of `converter = SomeClass.class`?
8. Why might a custom query parameter only require one-way conversion?
9. Why does `@ConvertWith` not automatically apply to string-based `@Query` methods?
10. What should you test besides unit tests to confirm SDN actually uses the converter?

Implement `Money` and a converter that serializes it to a Neo4j string. Register it once using `Neo4jConversions`, save and read an entity through a repository, and inspect the stored value in the graph. Then create another property using `@ConvertWith` to observe how conversion can be scoped to a single field. Finally, test null handling, malformed data, and a repository method accepting `Money` as a parameter.

## References

- [Spring Data Neo4j — Conversions](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
- [Spring Data Neo4j — Neo4jConversions API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/Neo4jConversions.html)
- [Spring Data Neo4j — Neo4jPersistentPropertyConverter API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/Neo4jPersistentPropertyConverter.html)
- [Spring Data Neo4j — ConvertWith API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/ConvertWith.html)
