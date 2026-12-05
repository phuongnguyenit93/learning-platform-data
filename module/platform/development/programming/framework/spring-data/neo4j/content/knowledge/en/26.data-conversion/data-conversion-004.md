# Global Conversion and Per-Property Conversion with @ConvertWith

Spring Data Neo4j (SDN) maps Java types to Neo4j-supported property types. Common types such as String, Boolean, Long, Double, date/time types, and enums already have default conversions. When the domain uses custom types such as monetary amounts, external identifiers, or business values, you need to determine how to represent that type in the graph and how to restore it when reading.

SDN provides two main conversion scopes. **Global conversion** registers a converter in Neo4jConversions to apply to a Java type across multiple places in the application. **Per-property conversion** uses @ConvertWith to attach a converter to a specific field of an entity or relationship properties class. Choosing the right scope avoids code duplication, preserves data semantics, and prevents altering how other properties are stored.

## Why Do You Need Custom Conversion?

Suppose a sales system has a domain type VndAmount to represent monetary amounts in Vietnamese dong. This type helps the domain clearly express the currency unit and prevents confusing a regular integer with a monetary amount.

~~~java
public record VndAmount(long dong) {

    public VndAmount {
        if (dong < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }
}
~~~

A Product entity can use this type:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String sku;

    private String name;

    private VndAmount price;

    protected Product() {
    }

    public Product(String sku, String name, VndAmount price) {
        this.sku = sku;
        this.name = name;
        this.price = price;
    }

    public VndAmount getPrice() {
        return price;
    }
}
~~~

Neo4j does not natively understand the VndAmount type. The application must convert it into a property type Neo4j can store, such as INTEGER, and convert INTEGER back into VndAmount when reading.

For amounts in Vietnamese dong, storing an integer in dong units allows numeric comparison and sorting queries. If the system supports multiple currencies, you must also store the currency code and clearly define the smallest unit for each currency; do not assume all currencies have the same number of decimal places.

## Global Conversion Using GenericConverter

Global conversion is appropriate when the same Java type needs to be represented consistently across multiple entities or properties. SDN uses the Spring Conversion API and accepts additional converters through Neo4jConversions.

To convert VndAmount to a Neo4j INTEGER and read it back from INTEGER, implement GenericConverter with both conversion directions:

~~~java
import java.util.Set;

import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.core.convert.converter.GenericConverter;
import org.springframework.core.convert.converter.GenericConverter.ConvertiblePair;

public final class VndAmountConverter implements GenericConverter {

    @Override
    public Set<ConvertiblePair> getConvertibleTypes() {
        return Set.of(
            new ConvertiblePair(VndAmount.class, Value.class),
            new ConvertiblePair(Value.class, VndAmount.class)
        );
    }

    @Override
    public Object convert(
            Object source,
            TypeDescriptor sourceType,
            TypeDescriptor targetType) {

        if (source == null) {
            return null;
        }

        if (VndAmount.class.isAssignableFrom(sourceType.getType())) {
            VndAmount amount = (VndAmount) source;
            return Values.value(amount.dong());
        }

        if (Value.class.isAssignableFrom(sourceType.getType())) {
            Value value = (Value) source;
            if (value.isNull()) {
                return null;
            }
            return new VndAmount(value.asLong());
        }

        throw new IllegalArgumentException(
            "Unsupported conversion from " + sourceType + " to " + targetType
        );
    }
}
~~~

The converter declares two type pairs:

- VndAmount to Value for writing data.
- Value to VndAmount for reading data.

Values.value(amount.dong()) creates a Neo4j Driver Value containing an integer. When reading, value.asLong() extracts the integer and the VndAmount constructor validates the value range. If the data in the graph is negative, the constructor rejects the invalid value instead of silently creating an object that violates domain rules.

Register the converter with a Neo4jConversions bean:

~~~java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.converter.GenericConverter;
import org.springframework.data.neo4j.core.convert.Neo4jConversions;

@Configuration
public class Neo4jConversionConfiguration {

    @Bean
    public Neo4jConversions neo4jConversions() {
        Set<GenericConverter> converters = Set.of(
            new VndAmountConverter()
        );

        return new Neo4jConversions(converters);
    }
}
~~~

Neo4jConversions manages SDN's default conversions and accepts additional converters provided by the application. When multiple domain types require global conversion, you can register multiple GenericConverter instances in the same collection.

After registration, the Product entity can store VndAmount as an INTEGER property. There is no need to place annotations on each price field. Any property using VndAmount can use the same registered conversion rules.

### Inspecting the Stored Data Type

After saving Product, you can inspect the value directly with Cypher:

~~~cypher
MATCH (p:Product {sku: $sku})
RETURN p.price AS storedPrice;
~~~

With VndAmount(199000), the expected stored value is 199000 of type INTEGER. When SDN reads Product, the converter transforms Value back into VndAmount.

You can declare a derived query accepting the domain type itself:

~~~java
import java.util.List;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ProductRepository extends Neo4jRepository<Product, String> {

    List<Product> findByPriceGreaterThan(VndAmount minimumPrice);
}
~~~

Because the global converter registered the VndAmount and Value pair, SDN can convert the domain-typed parameter into a Neo4j value when building the condition for the derived query. This lets the service layer continue working with VndAmount instead of unwrapping the numeric value at every call site.

If a converter only serves parameters for custom repository queries, only the write direction from the Java type to Value may be needed. If that type is also an entity property that needs to be read back, you must provide the Value to Java type direction as well.

## Per-Property Conversion Using @ConvertWith

There are cases where a Java type only needs special storage handling on one field. For example, CustomerReference is a reference code from a legacy system. One entity needs to normalize this code to an uppercase string, while other fields in the application do not necessarily share the same rule.

Create the domain type:

~~~java
public record CustomerReference(String value) {

    public CustomerReference {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Customer reference is required");
        }
    }
}
~~~

Implement Neo4jPersistentPropertyConverter:

~~~java
import java.util.Locale;

import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.data.neo4j.core.convert.Neo4jPersistentPropertyConverter;

public final class CustomerReferenceConverter
        implements Neo4jPersistentPropertyConverter<CustomerReference> {

    @Override
    public Value write(CustomerReference source) {
        if (source == null) {
            return Values.NULL;
        }

        return Values.value(source.value().toUpperCase(Locale.ROOT));
    }

    @Override
    public CustomerReference read(Value source) {
        return new CustomerReference(source.asString());
    }
}
~~~

write() converts the Java value into a Neo4j Driver Value. read() restores the CustomerReference type from the stored Value. The write method must return Values.NULL to represent null; read receives a Value that has content rather than Values.NULL according to the interface contract.

Attach the converter to the specific field using @ConvertWith:

~~~java
import org.springframework.data.neo4j.core.convert.ConvertWith;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Customer")
public class Customer {

    @Id
    private String customerId;

    @ConvertWith(converter = CustomerReferenceConverter.class)
    private CustomerReference legacyReference;

    protected Customer() {
    }

    public Customer(String customerId, CustomerReference legacyReference) {
        this.customerId = customerId;
        this.legacyReference = legacyReference;
    }

    public CustomerReference getLegacyReference() {
        return legacyReference;
    }
}
~~~

The converter is attached only to the legacyReference property. When writing Customer, SDN uses CustomerReferenceConverter to store the code as an uppercase string. Other properties continue using default mappings and converters or the corresponding global converters.

@ConvertWith can also be placed on properties of entities annotated with @Node and properties inside @RelationshipProperties classes. This is useful when an attribute on a relationship needs a custom representation, such as a role code or a temporal value formatted for legacy system compatibility.

## Using converterRef to Obtain a Converter from a Spring Bean

If the converter requires dependencies managed by Spring, such as a normalization service or formatting configuration, you should not instantiate it via a default constructor. You can register the converter as a bean and reference it using converterRef:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.convert.Neo4jPersistentPropertyConverter;

@Configuration
public class PropertyConverterConfiguration {

    @Bean("customerReferenceConverter")
    public Neo4jPersistentPropertyConverter<CustomerReference>
            customerReferenceConverter() {
        return new CustomerReferenceConverter();
    }
}
~~~

Field using that bean:

~~~java
@ConvertWith(converterRef = "customerReferenceConverter")
private CustomerReference legacyReference;
~~~

The referenced bean must match the converterRef name and implement Neo4jPersistentPropertyConverter. If the bean is not found or has the wrong type, the mapping context will report an error during initialization.

@ConvertWith has three important attributes:

| Attribute | Purpose |
|---|---|
| converter | The Neo4jPersistentPropertyConverter class instantiated for the property |
| converterRef | Name of the Spring bean holding the converter; takes precedence if set |
| converterFactory | Factory that creates a converter based on property metadata |

Converters with a default constructor usually only need converter specified. converterRef is suitable when using a bean already configured in Spring. converterFactory is useful when conversion depends on property metadata, such as a date format or custom rules declared on annotations. The factory can accept Neo4jConversionService or BeanFactory via a constructor supported by SDN.

## Comparing Global Conversion and Per-Property Conversion

| Criterion | Global GenericConverter | Per-Property @ConvertWith |
|---|---|---|
| Scope | Everywhere the registered type pair is used | A single annotated property |
| Converter API | Spring GenericConverter | Neo4jPersistentPropertyConverter |
| Target/source types | Typically declares pairs of Java type and Driver Value | read(Value), write(Java type) |
| Registration | Neo4jConversions bean | Annotation on field or meta-annotation |
| Spring bean dependencies | Converter can be registered in Spring configuration | Can use converterRef |
| Use for entity properties | Yes, if both directions are declared | Yes |
| Use for relationship properties | Yes, by data type | Can be attached directly to the property |
| Blast radius | Broad, consistent by type | Narrow, only where annotated |

Choose GenericConverter when a domain type always has the same representation in the graph. Choose @ConvertWith when a single property requires special rules or the same Java type may be stored differently in different places.

Do not register a global converter just because a single field has a special format. Doing so can alter how SDN stores that type in other entities in ways the converter author did not intend.

## Impact on Repository Query Parameters

Custom conversion also affects how Java parameters are converted into values used in queries. It is important to distinguish between derived queries, Query by Example, and string-based queries declared with @Query.

With @ConvertWith, SDN applies conversion to the entity property and to repository method parameters mapped to that property. This includes derived queries and Query by Example. For example, if a repository method filters by legacyReference, the converter attached to the property can be used to convert the parameter:

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface CustomerRepository extends Neo4jRepository<Customer, String> {

    Optional<Customer> findByLegacyReference(CustomerReference reference);
}
~~~

For queries declared with a @Query string, do not assume the field's property converter will automatically be applied to parameters. If @Query requires a parameter of type CustomerReference, register an appropriate global conversion from CustomerReference to Value or convert the value to a Neo4j-native form before calling the query.

Example query using a normalized string parameter:

Add the following method to CustomerRepository:

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (c:Customer {legacyReference: $reference})
    RETURN c
    """)
Optional<Customer> findByStoredReference(
    @Param("reference") String normalizedReference
);
~~~

In the example, the service is responsible for normalizing the parameter into a string matching the stored format. This is clean when only one query needs the stored representation. If many queries use that domain type, consider a global converter to reduce manual conversion.

## Conversion for Properties vs. Conversion for Query Parameters

A converter serving property persistence needs to handle both directions so SDN can save and read entities. A converter serving only query parameters may only need to convert from the Java type to Value.

| Use Case | Required Conversion Direction |
|---|---|
| Saving and reading an entity property | Java type to Value and Value to Java type |
| Derived query parameter | Java type to the matched property type |
| Query by Example probe | Java type to the matched property type |
| Parameter for a custom string-based query | Convert to Value or an appropriate Neo4j-native type |
| Writing data only via a custom query | May only need Java type to Value |
| Reading results into a custom type | Needs Value to Java type or explicit mapping |

Clarify whether the converter serves property mapping, query parameters, or both. The fact that a converter works when saving an entity does not automatically prove every custom query uses that same converter.

## Handling Nulls, Format Errors, and Legacy Data

Converters sit at the boundary between the Java model and the storage format. You must clearly define behavior for nulls, invalid data, and values persisted by previous application versions.

- **Null:** a property converter should return Values.NULL when write receives null. On read, only convert a Value containing data according to the interface contract.
- **Malformed format:** do not return a default value that might hide corrupted data. Report a conversion error with enough context to identify the property and record.
- **Value bounds:** validate the value domain in the constructor or converter before creating the domain object.
- **Storage format:** keep encoding rules stable; changing from string to number or changing a string format requires data migration.
- **Backward compatibility:** if the graph contains data written by an older version, the new converter must be able to read that format or data must be migrated before deployment.

For example, VndAmountConverter reads using Value.asLong(). If legacy data was stored as a string, the converter will not automatically guess what that string means. A migration is needed to convert legacy properties to INTEGER, or a compatibility reading strategy must be implemented during the transition period.

You can inspect data before migration:

~~~cypher
MATCH (p:Product)
WHERE p.price IS NOT NULL
RETURN p.sku, p.price
LIMIT 50;
~~~

The query helps inspect the stored values. Check property types using Neo4j tools appropriate for the running DBMS version. Perform the conversion only after identifying actual data shapes, handling invalid values, and testing the migration on a copy of the data.

## Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Forgetting to register GenericConverter in Neo4jConversions | SDN does not recognize the domain type during mapping | Declare a Neo4jConversions bean containing the converter |
| Implementing only the write direction when the entity needs to be read | Cannot restore the Java type from Value | Add the Value to domain type direction |
| Using a global GenericConverter for a special field | Properties of the same type elsewhere are affected | Use @ConvertWith on the field needing custom rules |
| Attaching @ConvertWith when the converter lacks a suitable constructor or factory | Mapping context fails to instantiate the converter | Use a default constructor, converterFactory, or converterRef |
| Wrong bean name or wrong bean type in converterRef | Application fails when initializing mapping context | Check the bean name and Neo4jPersistentPropertyConverter type |
| Assuming @ConvertWith automatically applies to string-based @Query | Query parameters are not converted as expected | Use a global converter or pass a Neo4j-native value |
| Returning null from write instead of Values.NULL | Violates the return value contract of property converter | Return Values.NULL to represent null |
| Changing storage format without migration | Legacy data cannot be read or has the wrong type | Plan a data migration and test compatibility |
| Testing the converter only in isolation | Fails to catch integration issues with SDN mapping | Run round-trip tests through repository and Neo4j |

## Hands-On Exercise

Build conversions for two domain types:

1. Create VndAmount storing the amount in dong as a Neo4j INTEGER.
2. Write a bidirectional GenericConverter between VndAmount and Driver Value.
3. Register the converter through Neo4jConversions.
4. Declare Product with a price property of type VndAmount and save a product.
5. Reload Product and verify price is restored as VndAmount.
6. Write a derived query finding products priced higher than a given VndAmount.
7. Create CustomerReference and a converter that only normalizes the code on the legacyReference property.
8. Attach @ConvertWith(converter = ...) to the field, then try replacing it with converterRef backed by a Spring bean.
9. Write a derived query repository method by legacyReference and verify the parameter is converted.
10. Write a custom @Query using a normalized string parameter, and explain how it differs from a property converter.
11. Test null data, malformed strings, and negative numeric values.
12. Write integration tests checking data after save, after read, and the actual property type in Neo4j.

When designing custom conversions for Spring Data Neo4j, use a GenericConverter registered via Neo4jConversions if a domain type needs the same representation across multiple places. Use @ConvertWith if only one property or a group of properties needs custom rules. Test the write direction, read direction, query parameters, and existing data to ensure consistent conversion behavior across the entire data lifecycle.

Official references:

- [Spring Data Neo4j - Conversions](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
- [ConvertWith API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/ConvertWith.html)
- [Neo4jPersistentPropertyConverter API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/Neo4jPersistentPropertyConverter.html)
