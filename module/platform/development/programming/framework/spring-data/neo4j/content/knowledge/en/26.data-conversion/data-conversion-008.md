# Testing Symmetric Read-Write Conversion, Nulls, and Invalid Data

## Objectives

After this lesson, you will be able to:

- Explain the symmetry between write conversion and read conversion.
- Design custom converters with explicit normalization rules, input validation, and null handling.
- Test converters in isolation before integrating with Spring Data Neo4j (SDN).
- Write integration tests confirming that actual data in Neo4j can be read back into the proper Java type.
- Test null properties, non-existent properties, and malformed stored data.
- Choose the appropriate converter scope: application-wide or per-property.
- Catch data compatibility errors before deploying converter changes to production.

## 1. Why Must You Test Both Write and Read Directions?

SDN converts data in two directions:

- **Write:** a Java value is converted into a Neo4j Java Driver Value and saved as a node or relationship property.
- **Read:** a Neo4j property is returned by the driver as a Value, which SDN then converts into the Java type in the domain entity.

A converter that only works properly on write does not guarantee the data can be read back. For example, the application writes an object as the string ABC-12345, yet the read converter expects a number or a different JSON structure. In that case, the save operation succeeds, but the repository cannot hydrate the entity.

A reliable converter must satisfy three test groups:

1. **Symmetry:** a written value can be read back as an equivalent domain value.
2. **Nulls:** null values and non-existent properties are handled according to explicit rules.
3. **Invalid data:** wrong types or malformed data must produce diagnosable errors rather than silently turning into default values.

For a domain value x, the fundamental rule is:

\[
read(write(x)) \equiv canonical(x)
\]

The equivalence sign means the read-back value equals the normalized value according to domain rules. If the converter performs no normalization, you can assert using equals. If the converter rounds numbers, normalizes case, or normalizes timezones, test according to the published equivalence rules.

## 2. Choosing the Right Converter to Test

SDN supports default conversions and custom converters.

| Scope | Configuration | Best Fit |
|---|---|---|
| Application-wide for a data type | GenericConverter registered via Neo4jConversions | A Java type needing the same conversion across multiple entities or query parameters |
| A specific property | @ConvertWith and Neo4jPersistentPropertyConverter | Only one field on a node or relationship needs custom storage |
| Standard Java type conversion | Spring converter recognized by SDN | Data type with conversion rules suitable for mapping |

For converters applied to entity properties, test both directions from the Java type to Value and from Value back to the Java type. A converter used solely to convert parameters for certain custom repository queries may only require the write direction to Value.

@ConvertWith can be placed on attributes of @Node or @RelationshipProperties. This annotation accepts a Neo4jPersistentPropertyConverter class via converter, or a Spring bean reference via converterRef. If a converter needs to apply across multiple fields, register a GenericConverter in a Neo4jConversions bean.

## 3. Defining the Conversion Contract Before Writing the Converter

Before implementing, explicitly document how data is stored and read back.

Example of a system with product codes formatted as ABC-12345:

| Component | Rule |
|---|---|
| Java type | ProductCode |
| Storage format in Neo4j | String |
| Normalization | Trim leading/trailing whitespace and convert to uppercase |
| Valid format | Three letters, hyphen, five digits |
| Null | Write as Values.NULL; Neo4j property does not exist |
| Malformed string | Throw error when constructing the value object or reading legacy data |
| Read-back value | Normalized ProductCode |

This contract gives tests clear criteria. If later you want to change the storage format to JSON or split the code into multiple properties, that change must be accompanied by a migration and legacy data compatibility tests.

## 4. Creating a Value Object with Input Validation

Use an immutable domain type instead of letting raw strings scatter everywhere:

~~~java
import java.util.Locale;

public record ProductCode(String value) {

    public ProductCode {
        if (value == null) {
            throw new IllegalArgumentException("Product code must not be null");
        }

        value = value.trim().toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z]{3}-[0-9]{5}")) {
            throw new IllegalArgumentException("Invalid product code format");
        }
    }
}
~~~

The constructor performs two tasks:

- Normalizes valid data into a single canonical form.
- Rejects malformed data right at the domain boundary.

Example:

~~~java
ProductCode code = new ProductCode(" abc-12345 ");

System.out.println(code.value()); // ABC-12345
~~~

If the input is AB-123 or ABC-12X45, the constructor throws IllegalArgumentException. As a result, the converter only receives an already valid domain value when writing.

## 5. Implementing Neo4jPersistentPropertyConverter

The converter stores ProductCode as a Neo4j string and reconstructs the value object on read:

~~~java
import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.data.neo4j.core.convert.Neo4jPersistentPropertyConverter;

public final class ProductCodeConverter
        implements Neo4jPersistentPropertyConverter<ProductCode> {

    @Override
    public Value write(ProductCode source) {
        if (source == null) {
            return Values.NULL;
        }

        return Values.value(source.value());
    }

    @Override
    public ProductCode read(Value source) {
        try {
            return new ProductCode(source.asString());
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "Stored externalCode is not a valid ProductCode",
                ex
            );
        }
    }
}
~~~

Key points to note:

- write must return a Value object, never Java null.
- When the Java value is null, use Values.NULL to represent Neo4j null.
- read receives a Value containing the actual property and converts it to the domain type.
- If the driver cannot read the value as a string or the string is invalid, the converter throws an error preserving the root cause.
- Never replace malformed data with an empty string or default code because doing so hides corrupted data.

According to the Neo4jPersistentPropertyConverter contract, SDN may pass null into write; the converter should return Values.NULL. For the read direction, non-existent properties or null values are handled by SDN at the mapping layer; the read method is invoked for actual values requiring conversion.

If the converter needs to be a Spring bean, reference it via @ConvertWith(converterRef = "..."). For a converter with a default constructor as shown above, specifying the class via converter is sufficient.

## 6. Attaching the Converter to an Entity

Example Product entity:

~~~java
import org.springframework.data.neo4j.core.convert.ConvertWith;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String sku;

    private String name;

    @ConvertWith(converter = ProductCodeConverter.class)
    private ProductCode externalCode;

    protected Product() {
    }

    public Product(String sku, String name, ProductCode externalCode) {
        this.sku = sku;
        this.name = name;
        this.externalCode = externalCode;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public ProductCode getExternalCode() {
        return externalCode;
    }

    public void setExternalCode(ProductCode externalCode) {
        this.externalCode = externalCode;
    }
}
~~~

Repository:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ProductRepository
        extends Neo4jRepository<Product, String> {
}
~~~

When calling save, SDN uses the converter on the externalCode field. When calling findById, SDN uses the read direction of the same converter to restore ProductCode.

## 7. Testing the Converter in Isolation

Unit tests do not need to start a Spring context or Neo4j server. The goal is to verify the converter's contract at the smallest level.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.neo4j.driver.Value;
import org.neo4j.driver.Values;

class ProductCodeConverterTest {

    private final ProductCodeConverter converter =
        new ProductCodeConverter();

    @Test
    void writeThenReadReturnsCanonicalValue() {
        ProductCode original = new ProductCode(" abc-12345 ");

        Value stored = converter.write(original);
        ProductCode restored = converter.read(stored);

        assertThat(stored.asString()).isEqualTo("ABC-12345");
        assertThat(restored).isEqualTo(original);
    }

    @Test
    void nullIsRepresentedAsNeo4jNull() {
        Value stored = converter.write(null);

        assertThat(stored.isNull()).isTrue();
    }

    @Test
    void rejectsMalformedStoredValue() {
        Value malformed = Values.value("AB-123");

        assertThatThrownBy(() -> converter.read(malformed))
            .isInstanceOf(IllegalArgumentException.class)
            .hasRootCauseInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void rejectsWrongNeo4jValueType() {
        Value number = Values.value(12345L);

        assertThatThrownBy(() -> converter.read(number))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

The first test verifies both the stored representation and the restored value. The null test confirms the converter uses Values.NULL. The remaining two tests verify malformed strings and non-string Neo4j types.

You can add boundary tests for the value object:

~~~java
@Test
void normalizesLowercaseAndWhitespace() {
    assertThat(new ProductCode(" abc-12345 ").value())
        .isEqualTo("ABC-12345");
}

@Test
void rejectsInvalidDomainInput() {
    assertThatThrownBy(() -> new ProductCode("ABC-12X45"))
        .isInstanceOf(IllegalArgumentException.class);
}
~~~

These unit tests run fast and pinpoint bugs inside converter or value object logic. However, they do not prove SDN applies the converter properly for the repository.

## 8. Round-Trip Testing via Repository and Real Neo4j

Integration tests verify the entire path:

~~~text
ProductCode
    |
    v
ProductCodeConverter.write()
    |
    v
Neo4j Driver Value
    |
    v
Neo4j property
    |
    v
Neo4j Driver Value
    |
    v
ProductCodeConverter.read()
    |
    v
ProductCode
~~~

Use @DataNeo4jTest to load repositories, Neo4jClient, Neo4jTemplate, and transaction infrastructure. This test slice does not provide a database on its own; you must configure Neo4j Testcontainers or Neo4j Test Harness.

Testcontainers configuration example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.neo4j.Neo4jContainer;

@Testcontainers
@DataNeo4jTest
class ProductConversionIntegrationTest {

    @Container
    static final Neo4jContainer<?> neo4j =
        new Neo4jContainer<>(DockerImageName.parse("neo4j:5"))
            .withAdminPassword("test-password");

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add(
            "spring.neo4j.authentication.password",
            neo4j::getAdminPassword
        );
    }

    // Tests are declared in the following sections.
}
~~~

Test dependencies require Spring Boot Starter Test, the Testcontainers Neo4j module, and Testcontainers JUnit integration matching the project version. Use a Neo4j image compatible with the SDN and driver versions the application runs.

### Verifying the Actual Stored Value and Reading It Back

~~~java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.neo4j.core.Neo4jClient;

@Autowired
private ProductRepository products;

@Autowired
private Neo4jClient client;

@Test
void savesCanonicalValueAndReadsItBack() {
    Product product = new Product(
        "sku-100",
        "Keyboard",
        new ProductCode("abc-12345")
    );

    products.save(product);

    String rawValue = client.query("""
            MATCH (p:Product {sku: $sku})
            RETURN p.externalCode AS externalCode
            """)
        .bind("sku-100").to("sku")
        .fetchAs(String.class)
        .one()
        .orElseThrow();

    Product loaded = products.findById("sku-100").orElseThrow();

    assertThat(rawValue).isEqualTo("ABC-12345");
    assertThat(loaded.getExternalCode())
        .isEqualTo(new ProductCode("ABC-12345"));
}
~~~

This test has two key assertions:

- Direct Cypher reading confirms Neo4j stores the canonical string ABC-12345.
- Repository reading confirms SDN invokes the read direction and restores the proper ProductCode type.

If you only verify that products.save(...) does not throw an error, you only know the write operation completed; you do not yet know whether the read direction is symmetric.

## 9. Testing Nulls and Non-Existent Properties

Neo4j does not store properties with null values. On a node or relationship, the expression SET p.externalCode = null removes the property. Therefore, when reading a non-existent property, SDN maps it to null in the corresponding Java field.

Distinguish between:

- Java null: the object has no value for the field.
- Values.NULL: null value at the Neo4j Driver level.
- Non-existent property: the actual storage state on the node or relationship.

For node/relationship properties, Neo4j treats null values and non-existent properties as equivalent. If business logic needs to distinguish "never declared" from "explicitly deleted", store a separate status or event; you cannot represent both states with a single null property.

### Saving an Entity with a Null Field

~~~java
@Test
void nullPropertyIsAbsentAndReadsAsNull() {
    Product product = new Product(
        "sku-null",
        "Mouse",
        null
    );

    products.save(product);

    Boolean propertyIsNull = client.query("""
            MATCH (p:Product {sku: $sku})
            RETURN p.externalCode IS NULL
            """)
        .bind("sku-null").to("sku")
        .fetchAs(Boolean.class)
        .one()
        .orElseThrow();

    Product loaded = products.findById("sku-null").orElseThrow();

    assertThat(propertyIsNull).isTrue();
    assertThat(loaded.getExternalCode()).isNull();
}
~~~

This test confirms that a null field does not create a Neo4j property with a null value, and when reading the entity, the field remains null.

### Clearing an Existing Property Value

~~~java
@Test
void settingFieldToNullRemovesStoredProperty() {
    Product product = products.save(
        new Product(
            "sku-clear",
            "Monitor",
            new ProductCode("MON-54321")
        )
    );

    product.setExternalCode(null);
    products.save(product);

    Boolean propertyIsNull = client.query("""
            MATCH (p:Product {sku: $sku})
            RETURN p.externalCode IS NULL
            """)
        .bind("sku-clear").to("sku")
        .fetchAs(Boolean.class)
        .one()
        .orElseThrow();

    assertThat(propertyIsNull).isTrue();
}
~~~

This is an important test when the application updates entities: setting a Java field to null must produce a storage state consistent with Neo4j's property removal policy.

For nullable fields, prefer reference types such as Integer, Long, Boolean, or value objects. Primitive types like int and boolean cannot hold null, so they cannot directly represent the absence of a property.

## 10. Testing Malformed Stored Data

Data in the database may have been created by an older application version, imported from CSV, inserted via manual Cypher queries, or written by another service. Therefore, converters must validate data read from Neo4j, not just new data produced by Java.

You can insert malformed data using Neo4jClient to simulate legacy data:

~~~java
@Test
void failsWhenStoredValueHasInvalidFormat() {
    client.query("""
            CREATE (:Product {
                sku: $sku,
                name: $name,
                externalCode: $externalCode
            })
            """)
        .bind("sku-bad").to("sku")
        .bind("Old product").to("name")
        .bind("AB-123").to("externalCode")
        .run();

    assertThatThrownBy(() -> products.findById("sku-bad"))
        .hasRootCauseInstanceOf(IllegalArgumentException.class);
}
~~~

When the repository reads the node, the converter receives the string AB-123, the value object rejects the format, and the error propagates up to the persistence layer.

Depending on the mapping path, the outer exception may be wrapped by a Spring Data exception. Tests should assert on the root cause or conversion error category rather than relying on a message string that can change across versions.

### Wrong Data Type

Beyond malformed formats, a property might hold a different Cypher type than the converter expects:

~~~cypher
CREATE (:Product {
    sku: "sku-wrong-type",
    name: "Legacy product",
    externalCode: 12345
})
~~~

A converter calling Value.asString() cannot read an integer as a string under its contract. This is a data error that must be detected and addressed through migration or explicit compatibility rules.

Do not automatically turn every error into null:

~~~java
// Avoid: hiding corrupted data.
try {
    return new ProductCode(source.asString());
} catch (RuntimeException ex) {
    return null;
}
~~~

This practice turns invalid data into missing data, making it hard for the system to distinguish input errors, migration bugs, and cases where a user intentionally cleared a property.

## 11. Testing Application-Wide Conversion with Neo4jConversions

If a data type appears across multiple entities, you can register a converter at the application scope using GenericConverter and Neo4jConversions.

Example bidirectional GenericConverter:

~~~java
import java.util.Set;

import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.core.convert.converter.GenericConverter;

public final class ProductCodeGenericConverter implements GenericConverter {

    @Override
    public Set<ConvertiblePair> getConvertibleTypes() {
        return Set.of(
            new ConvertiblePair(ProductCode.class, Value.class),
            new ConvertiblePair(Value.class, ProductCode.class)
        );
    }

    @Override
    public Object convert(
            Object source,
            TypeDescriptor sourceType,
            TypeDescriptor targetType
    ) {
        if (ProductCode.class.isAssignableFrom(sourceType.getType())) {
            ProductCode code = (ProductCode) source;
            return code == null ? Values.NULL : Values.value(code.value());
        }

        Value value = (Value) source;
        try {
            return new ProductCode(value.asString());
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "Stored value is not a valid ProductCode",
                ex
            );
        }
    }
}
~~~

In the example, the ProductCode → Value pair is used for writing and the Value → ProductCode pair is used for reading. Spring may handle nulls at the conversion/mapping layer; the converter should still check for null if invoked directly or if application conversion rules require it.

Configuration example:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.convert.Neo4jConversions;

@Configuration
public class Neo4jConversionConfiguration {

    @Bean
    Neo4jConversions neo4jConversions() {
        return new Neo4jConversions(
            List.of(new ProductCodeGenericConverter())
        );
    }
}
~~~

A GenericConverter for an entity property needs to declare two conversion pairs:

- ProductCode to Neo4j Driver Value.
- Value to ProductCode.

Unit tests for a global converter still need to test both directions as shown earlier. Integration tests need to initialize a Spring context containing the Neo4jConversions bean, save entities through the repository, reload entities, and verify raw data in Neo4j.

If the converter only serves parameters for custom repository queries, SDN documentation allows registering only the conversion direction to Value. However, a converter for an entity property needs both directions for symmetric read-write behavior.

For a converter applying to a single field, @ConvertWith makes the scope clearer and avoids affecting properties of the same type on other entities.

Note: custom conversion on a property can participate in mapping for derived queries and Query by Example. Do not assume @ConvertWith will automatically apply to parameters in a Cypher @Query string; for string-based queries, check the binding mechanism and converters registered for that query.

## 12. Testing Default Data Types and Precision

Not every Java type is stored as the same Cypher type. Some default conversions have specific representation rules:

| Java Type | Common Representation in Neo4j | What to Verify |
|---|---|---|
| BigDecimal, BigInteger | String | Accurate re-parsing, preserving scale if required by domain |
| java.util.Date | ISO-8601 string in UTC | Timezone rules and time precision |
| Float, float[] | String | Formatting and parsing rules |
| Instant, OffsetDateTime | DateTime | Offset, timezone, and precision |
| Enum | Constant name String | Compatibility when renaming enum constants |
| UUID | String | Format normalization |

When testing floating-point types, do not always use exact equality comparisons. Floating-point representation and storage can cause read-back values to differ slightly due to binary precision. Choose a tolerance appropriate for the domain.

For temporal types, clearly decide whether the application needs to preserve the instant or also the original timezone/offset. If only an instant is needed, compare equivalent points in time; if the original timezone is required, store the timezone region information separately rather than expecting every temporal type to preserve full context automatically.

For enums, renaming a constant can make old data unreadable. If enum names are part of a long-lived storage contract, use stable storage codes or a converter mapping Java names to independent domain codes.

## 13. Minimum Test Suite for a Converter

You can use the following checklist when adding or modifying a converter:

| Category | Test Case | Expected Result |
|---|---|---|
| Write | Valid domain value | Returns Value of the expected type and representation |
| Read | Valid Value | Constructs the expected domain type |
| Symmetry | read(write(x)) | Equals the canonical value of x |
| Normalization | Case, whitespace, formatting | Result matches domain contract |
| Write null | Java null | Returns Values.NULL |
| Stored null | Non-existent property | Entity receives null per mapping |
| Update null | Changing field from non-null to null | Property is removed |
| Malformed format | Invalid string | Raises conversion error |
| Wrong type | Number instead of String | Raises conversion error |
| Integration | Save then findById | Restores the exact value object |
| Compatibility | Data created by previous version | Readable or produces intended migration error |

Beyond these cases, add tests for boundary values, empty strings, Unicode characters, overly long values, and legacy data if the domain requires them.

## 14. Testing Workflow Before Deploying a New Converter

A safe workflow can be executed in this order:

1. Write the storage contract: Cypher type, format, nulls, normalization rules, and error handling.
2. Write unit tests for the value object and converter.
3. Run integration tests against real Neo4j using Testcontainers or Test Harness.
4. Inspect raw values in the database using Cypher, not just Java objects.
5. Reload through the repository to verify the read direction.
6. Seed legacy data and malformed data to test compatibility.
7. If the storage format changes, write a migration and test before/after migration.
8. Deploy the converter alongside data changes in a compatible sequence.

Do not deploy a converter that only reads the new format before existing data has been migrated or the converter supports reading both old and new formats.

## Conclusion

Testing converters must cover both write and read directions. Define the storage format, value normalization, null handling, and error policy before implementing the converter. Unit tests verify conversion logic; integration tests with Neo4j verify the repository actually writes and reads the property properly.

In Neo4j, a null property is treated as non-existent. Therefore, test both creating a new entity with null and updating a property from a non-null value to null. Malformed or wrong-typed data must produce diagnosable errors so the application can handle them via validation or migration, rather than silently substituting default values.

## References

- [Spring Data Neo4j 8.1: Conversions and custom converters](https://docs.spring.io/spring-data/neo4j/reference/8.1/appendix/conversions.html)
- [Spring Data Neo4j API: Neo4jPersistentPropertyConverter](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/org/springframework/data/neo4j/core/convert/Neo4jPersistentPropertyConverter.html)
- [Spring Data Neo4j API: Neo4jConversionService](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/org/springframework/data/neo4j/core/convert/Neo4jConversionService.html)
- [Spring Data Neo4j: Testing with @DataNeo4jTest](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Neo4j: Understanding non-existent properties and NULL](https://support.neo4j.com/s/article/360049691994-Understanding-non-existent-properties-and-working-with-nulls)
