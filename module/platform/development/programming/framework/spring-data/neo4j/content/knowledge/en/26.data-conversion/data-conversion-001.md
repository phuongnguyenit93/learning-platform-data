# When Do You Need a Converter Instead of a New Node or Relationship?

In Spring Data Neo4j (SDN), a custom Java type does not necessarily have to become a separate node or relationship in the graph. If that type simply represents a value belonging to an entity, such as currency, a custom-formatted identifier, or a small value object, you can use a converter to transform it into a property type supported by Neo4j. Conversely, if the object has its own identity, is referenced by multiple nodes, needs to be queried independently, or participates in traversals, it should usually be modeled as a node. If the information describes the link itself between two nodes, use a relationship or `@RelationshipProperties`.

Choosing the right representation helps the graph accurately reflect the business domain. A converter keeps a value inside a property; a node represents an entity; a relationship represents a link between entities. These three approaches solve different needs.

## 1. Distinguishing Values, Entities, and Relationships

Before writing a converter, determine what the Java data type represents.

| Nature of Data | Appropriate Representation | Identifying Signs |
|---|---|---|
| A value belonging to an entity | Property with a converter or simple properties | Has no independent identity; lifecycle depends on the owning entity |
| An entity in the business domain | Node with `@Node` | Has its own identifier, is referenced from multiple places, or needs independent querying/traversal |
| A link between two entities | Relationship with `@Relationship` | Expresses a relation and direction between two nodes |
| A link with its own data | `@RelationshipProperties` and `@TargetNode` | Has attributes such as role, start time, quantity, or state of the link itself |

Example in a sales system:

- `Money` describes the monetary value of a product. If it only needs to be stored and read as a value, a converter can be used.
- `Product` has a SKU, name, and its own lifecycle, so it is a node.
- `Category` can be referenced by many products, so it is also a node.
- `IN_CATEGORY` connects a product to a category, so it is a relationship.
- `OrderLine` has a quantity and unit price at the time of purchase, so it is relationship properties, or a separate node if the order line has a more complex independent lifecycle and relationships.

You should not create a node just because a Java class has multiple fields. Nor should you use a converter for an object that needs to be queried like an entity in the graph.

## 2. What Does a Converter Do in Spring Data Neo4j?

Neo4j stores properties using data types supported by the database, such as strings, numbers, booleans, temporal values, points, and some corresponding list types. A custom Java type like `Money`, `ColorCode`, or `ExternalReference` needs to be converted before SDN writes it to the database and converted back when reading it.

Spring Data provides a conversion mechanism. In SDN, you can register reading and writing converters through `Neo4jConversions`. A converter does not create a new node or relationship; it converts a Java value into a Neo4j property type that can be stored.

The write and read flow can be visualized as follows:

```mermaid
flowchart LR
    A[Java value object] -->|Write conversion| B[Neo4j property value]
    B --> C[(Node or relationship property)]
    C --> D[Neo4j property value]
    D -->|Read conversion| E[Java value object]
```

A converter needs a clear conversion direction:

- **Writing converter:** converts the domain type to a property type supported by Neo4j.
- **Reading converter:** converts the property value read from Neo4j back to the domain type.

For a bidirectional converter, you must ensure both directions are consistent so that data written can be read back without losing meaning.

Before writing a converter, check whether the type is already supported out of the box by SDN. Types such as `String`, `Long`, `Boolean`, `LocalDate`, `LocalDateTime`, `UUID`, `URI`, enums, and common point types already have built-in mappings in current SDN versions. Custom converters are meant for domain types that the default mapping does not handle in the way the application requires.

## 3. Example: Value Object `Money` Stored as a Single Property

Suppose the application has a value object `Money` containing a currency code and an amount in the minor unit. This object has no separate ID, is not referenced by other nodes, and is simply a part of the product's price.

```java
public record Money(String currency, long amountMinor) {

    public Money {
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Currency is required");
        }
    }

    public static Money parse(String source) {
        int separator = source.indexOf(':');
        if (separator <= 0 || separator == source.length() - 1) {
            throw new IllegalArgumentException("Invalid stored money value");
        }

        String currency = source.substring(0, separator);
        long amountMinor = Long.parseLong(source.substring(separator + 1));
        return new Money(currency, amountMinor);
    }
}
```

We choose a structured string property representation `CURRENCY:AMOUNT_MINOR`, for example `VND:125000`. This is a storage format defined by the application's convention; for a real-world system, you need to standardize currency code rules, units, and how legacy data is handled.

For SDN entity properties, a global custom converter needs to convert the domain type to a Neo4j Driver `Value` and convert `Value` back to the domain type. Both directions can be implemented in a single `GenericConverter`:

```java
import java.util.Set;

import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.core.convert.converter.GenericConverter;

public class MoneyValueConverter implements GenericConverter {

    @Override
    public Set<ConvertiblePair> getConvertibleTypes() {
        return Set.of(
                new ConvertiblePair(Money.class, Value.class),
                new ConvertiblePair(Value.class, Money.class)
        );
    }

    @Override
    public Object convert(Object source, TypeDescriptor sourceType,
                          TypeDescriptor targetType) {
        if (Money.class.isAssignableFrom(sourceType.getType())) {
            Money money = (Money) source;
            return Values.value(money.currency() + ":" + money.amountMinor());
        }

        Value value = (Value) source;
        return value.isNull() ? null : Money.parse(value.asString());
    }
}
```

`getConvertibleTypes()` declares both directions `Money` ↔ `Value`. The write branch uses `Values.value(...)` to create the Driver value; the read branch extracts the string from `Value` and reconstructs `Money`. The example focuses on non-null values; SDN handles null properties according to its mapping rules. The converter validates the format via `Money.parse`, so malformed legacy data triggers an error instead of silently turning into a different value.

## 4. Registering the Converter with Neo4jConversions

Register the `GenericConverter` in a `Neo4jConversions` bean:

```java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.converter.GenericConverter;
import org.springframework.data.neo4j.core.convert.Neo4jConversions;

@Configuration
public class Neo4jConversionConfiguration {

    @Bean
    Neo4jConversions neo4jConversions() {
        Set<GenericConverter> additionalConverters =
                Set.of(new MoneyValueConverter());
        return new Neo4jConversions(additionalConverters);
    }
}
```

Spring Data Neo4j uses the registered converters during mapping. If the application already has a `Neo4jConversions` bean, add the converter to the existing configuration rather than declaring multiple competing beans. With Spring Boot, check how the conversion bean is configured in the SDN version you are using and ensure the converter is registered in the application context.

### Converting Only a Single Property with @ConvertWith

If `Money` only needs conversion on a specific field, SDN also supports `@ConvertWith` and `Neo4jPersistentPropertyConverter`. A property-level converter accepts and returns a Driver `Value` directly:

```java
import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.data.neo4j.core.convert.Neo4jPersistentPropertyConverter;

public class MoneyPropertyConverter
        implements Neo4jPersistentPropertyConverter<Money> {

    @Override
    public Value write(Money source) {
        return source == null
                ? Values.NULL
                : Values.value(source.currency() + ":" + source.amountMinor());
    }

    @Override
    public Money read(Value source) {
        return source == null || source.isNull()
                ? null
                : Money.parse(source.asString());
    }
}
```

Attach the converter to the specific field:

```java
import org.springframework.data.neo4j.core.convert.ConvertWith;

@ConvertWith(converter = MoneyPropertyConverter.class)
private Money price;
```

`@ConvertWith` is suitable when a single field requires its own representation, or when the same Java type is stored differently across different properties. If all `Money` properties in the application need the same format, a global converter registered in `Neo4jConversions` is usually easier to manage. For a field-specific converter, you do not need to register it again in `Neo4jConversions`.

## 5. Using the Value Object in an Entity

After registering the converter, you can use `Money` as a property of the `Product` node:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String sku;

    private String name;

    private Money price;

    protected Product() {
    }

    public Product(String sku, String name, Money price) {
        this.sku = sku;
        this.name = name;
        this.price = price;
    }
}
```

When SDN saves `Product`, the converter transforms `price` into a string property. The graph data might look like:

```cypher
(:Product {
    sku: 'PRD-01',
    name: 'Keyboard',
    price: 'VND:125000'
})
```

When reading the node, the reverse converter recreates `Money("VND", 125000)`. `Money` does not become a separate node and does not create a relationship.

Note: encoding a value object into a single string keeps storage and retrieval compact, but Cypher cannot query `currency` or `amountMinor` separately as two independent properties. If the business logic needs to filter by price range, sort by amount, or index the currency code, store the components as separate properties with appropriate types, or choose a different data model. Do not choose an encoded string simply because a converter is faster to write.

## 6. When Should You Create a Node Instead of a Converter?

A Java type should be modeled as a node when it has an independent identity and role in the graph. Common signs include:

1. Having its own identifier such as `customerId`, `warehouseId`, or `categoryCode`.
2. Being referenced by multiple other nodes.
3. Needing to be queried or updated independently of the owning entity.
4. Having its own relationships that require traversal or analysis.
5. Having its own business lifecycle, such as creation, activation, archiving, and deletion.

For example, `Address` can be a value object if it is merely a shipping address snapshotted inside an order. However, if the address is managed as an independent location, referenced by multiple customers or delivery hubs, and needs validation and separate querying, it may be suitable as an `Address` node.

When it is a node, map it with `@Node` and reference it through a relationship:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Warehouse")
public class Warehouse {

    @Id
    private String warehouseId;

    private String name;
}
```

```java
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Direction;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Product")
public class Product {

    @Id
    private String sku;

    @Relationship(type = "STORED_AT", direction = Direction.OUTGOING)
    private List<Warehouse> warehouses;
}
```

Here `Warehouse` has its own identity and can be referenced by multiple products. A converter is not suitable because it does not create a node for the graph to traverse to the warehouse.

## 7. When Should You Create Relationship Properties?

If the data describes the link itself between two nodes, place it on the relationship. For example, a product stored at a warehouse with stock quantity and last count date:

```java
import java.time.LocalDate;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class StockAtWarehouse {

    @RelationshipId
    private Long id;

    private long quantity;
    private LocalDate lastCountedOn;

    @TargetNode
    private Warehouse warehouse;
}
```

In the `Product` entity, you can replace the direct `List<Warehouse>` property with a collection of relationship properties:

```java
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Direction;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Product")
public class Product {

    @Id
    private String sku;

    @Relationship(type = "STORED_AT", direction = Direction.OUTGOING)
    private List<StockAtWarehouse> stockLocations;
}
```

`quantity` and `lastCountedOn` depend on the product-warehouse pair, so they belong on the relationship. If `StockAtWarehouse` is only information about the link, there is no need to create a separate node. If later the inventory count record gets an ID, an operator, multiple counts, and its own relationships, each inventory count can be modeled as a `StockCount` node.

## 8. Converters Do Not Replace Queryable Data Modeling

A converter allows a complex Java type to be stored as a single property, but encoding it can cause you to lose the ability to query by individual components.

For example, if `Money` is stored as the string `VND:125000`, the following query can only match the entire string:

```cypher
MATCH (p:Product)
WHERE p.price = 'VND:125000'
RETURN p;
```

Querying by an amount range cannot naturally compare `amountMinor` because it is not a separate property. If you need to find products between 100,000 and 200,000 VND, store the data in a queryable form:

```cypher
(:Product {
    sku: 'PRD-01',
    priceCurrency: 'VND',
    priceMinor: 125000
})
```

Then Cypher can filter and sort by the amount:

```cypher
MATCH (p:Product)
WHERE p.priceCurrency = $currency
  AND p.priceMinor >= $minimum
  AND p.priceMinor <= $maximum
RETURN p
ORDER BY p.priceMinor;
```

If you still want to keep the `Money` domain API, you can use a separate persistence model or simple properties in the entity and construct the value object at the domain layer. The goal is to preserve both the clarity of the Java model and the queryability of the graph.

If a value object has multiple components that need to be stored as separate properties on the same node or relationship, without needing an independent identity, consider `@CompositeProperty`. SDN supports mapping `Map<String, Object>` to multiple properties sharing a common prefix; for other domain types, you can provide a `Neo4jPersistentPropertyToMapConverter` to decompose and reassemble the object from a map. These remain properties of the owning node/relationship without creating extra nodes. Nested maps are not supported in default composite properties.

## 9. Converters and Relationship Properties Can Be Combined

Converters apply to property values, so a custom-typed field in a `@RelationshipProperties` class may also need conversion if that type is not directly supported by SDN.

For example, a `MEMBER_OF` relationship can store `membershipFee` as a `Money` value object:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

// Assume Group is a @Node entity already declared in the domain.
@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long id;

    private Money membershipFee;

    @TargetNode
    private Group group;
}
```

The converter transforms `membershipFee` into a property value on the relationship. It does not turn the relationship into a node and does not replace `@RelationshipProperties`. If you need to query by amount or currency, consider storing them as separate properties such as `feeCurrency` and `feeMinor`.

## 10. Designing Safe and Maintainable Converters

When creating a converter, consider the following points:

1. **Stable format:** define the exact serialization and parsing logic, avoiding reliance on the class's default `toString()`.
2. **Consistent round-trip:** the written value must be readable back into the same domain meaning.
3. **Null handling:** clearly understand how SDN handles null properties; Neo4j does not store properties with null values, and a converter should not invent a string representation for null unless explicitly required.
4. **Legacy data:** when changing a property format, plan for data migration or backward-compatible converters during the transition period.
5. **Supported target types:** the value returned by the converter must be a Neo4j-storable property type.
6. **Validation:** reject malformed data with diagnosable errors rather than silently producing a default value that corrupts business logic.
7. **Queryability:** do not serialize into a hard-to-query string if the components need to be filtered, sorted, or indexed.

A converter should be a pure transformation component—do not call repositories, execute Neo4j queries, or include business logic requiring transactions. This keeps converters easy to test and avoids triggering extra queries during mapping.

## 11. Testing Converters and Mapping

First, test both conversion directions in isolation:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.neo4j.driver.Value;
import org.springframework.core.convert.TypeDescriptor;
import org.junit.jupiter.api.Test;

class MoneyConverterTest {

    @Test
    void convertsMoneyToDriverValueAndBack() {
        MoneyValueConverter converter = new MoneyValueConverter();
        Money original = new Money("VND", 125000);

        Value stored = (Value) converter.convert(
                original,
                TypeDescriptor.valueOf(Money.class),
                TypeDescriptor.valueOf(Value.class));

        Money restored = (Money) converter.convert(
                stored,
                TypeDescriptor.valueOf(Value.class),
                TypeDescriptor.valueOf(Money.class));

        assertThat(stored.asString()).isEqualTo("VND:125000");
        assertThat(restored).isEqualTo(original);
    }
}
```

After unit tests, write integration tests with Neo4j to verify the converter is registered and used by SDN when saving and loading entities:

1. Save `Product` with `Money("VND", 125000)`.
2. Read the `price` property directly with Cypher and verify the encoded value is stored properly.
3. Reload `Product` via the repository.
4. Verify `price` is converted back to the exact `Money`.
5. Test malformed legacy properties and verify the application handles them according to the chosen policy.

Unit tests verify the converter logic; integration tests verify the converter is wired into the mapping context and compatible with the real database.

## 12. Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Creating a converter for an object with its own identity | Cannot traverse or reference the object as a node | Model it with `@Node` |
| Using a converter for data describing a link | Loses relationship structure and graph direction | Use `@Relationship` or `@RelationshipProperties` |
| Serializing multiple fields into one string even when querying individual fields is needed | Difficult to filter, sort, and index | Store components as separate properties or choose an appropriate graph model |
| Only declaring the `Money -> Value` direction in `GenericConverter` | Writes succeed, but SDN does not know how to restore `Money` on read | Register both `ConvertiblePair` entries: `Money -> Value` and `Value -> Money` |
| Using a global converter when only one field needs a custom format | Other properties of the same type may be converted unintentionally | Use `@ConvertWith` on that specific property |
| Using `toString()` as the storage format | Format may change depending on implementation | Define a stable format and an explicit parser |
| Changing format without handling legacy data | Old entities may fail to load | Migrate data or support backward compatibility |
| Calling repositories or querying the database inside a converter | Mapping triggers extra queries and depends on transactions | Keep converters as pure value transformations |

## 13. Hands-On Exercise

Build a product model with a monetary value:

1. Create a `Money` value object containing `currency` and `amountMinor`.
2. Write `MoneyValueConverter` implementing `GenericConverter`, supporting both `Money -> Value` and `Value -> Money`.
3. Register the converter in `Neo4jConversions`.
4. Use `Money` as a property of the `Product` node and save a test product.
5. Use Cypher to inspect the converted property value.
6. Reload the entity via the repository and verify `Money` is restored.
7. Discuss why string encoding is unsuitable if products need to be searched by price range.
8. Extend the model with `Warehouse` as a node and `StockAtWarehouse` as relationship properties; explain why `quantity` belongs to the link rather than being converted into a string.

After this exercise, you should be able to explain when a Java type is a value object, when it needs a separate node, when data belongs on a relationship, and why queryability must influence converter choices.

## Conclusion

Converters are appropriate when a Java type is a value belonging to an entity or relationship and can be converted into a Neo4j-supported property type. For global conversion on entity properties, use `GenericConverter` to declare both directions between the domain type and Driver `Value`, then register it in `Neo4jConversions`; for a single specific field, consider `@ConvertWith`. Ensure a stable bidirectional format and test both conversion and actual mapping. If the object has its own identity, lifecycle, or needs independent traversal, model it as a node. If the data describes the link itself, use relationship properties. Do not let the convenience of a converter compromise queryability and the graph meaning of your domain.

## References

- [Spring Data Neo4j – Conversions](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
- [Neo4jConversions API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/Neo4jConversions.html)
- [Neo4jPersistentPropertyConverter API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/Neo4jPersistentPropertyConverter.html)
