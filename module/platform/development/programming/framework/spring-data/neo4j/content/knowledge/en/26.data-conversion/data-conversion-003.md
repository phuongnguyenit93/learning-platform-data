# Registering Conversions with Neo4jConversions

Spring Data Neo4j (SDN) maps properties between Java entities and data types supported by Neo4j. Common types such as strings, numbers, booleans, dates/times, and simple value collections already have built-in conversions. When a domain model uses its own value objects, such as `EmailAddress`, `Money`, or strongly typed identifiers, SDN needs to know how to transform that type into a value storable in Neo4j and how to restore it when reading.

`Neo4jConversions` is the central place to register converters shared across the entire mapping context. Once registered, SDN can use them when reading/writing entity properties, relationship properties, and in supported query parameter conversion scenarios. This lesson covers writing a bidirectional converter, registering the `Neo4jConversions` bean, and testing round-trip data.

## 1. When Do You Need Custom Conversion?

Neo4j stores properties using data types supported by Cypher and the Neo4j Java Driver. An arbitrary Java object cannot be stored directly as a nested property. For example, if an entity has an `EmailAddress` field, SDN needs to know how to represent it as a `String`, number, or another suitable property type.

You can choose one of the following approaches:

- Use a Java type already supported out of the box by SDN if that type expresses the business meaning accurately.
- Use a custom converter when a domain type is uniformly represented as a single Neo4j property type.
- Use a converter attached to a specific property if only one field needs custom conversion logic.
- Model as a node and relationship if the object has its own identity, lifecycle, or links in the graph.

Do not create a converter just to alter the representation of a type that is already well supported. Custom conversion increases data compatibility responsibilities and must be tested whenever the schema or format changes.

## 2. Distinguishing Read and Write Directions

A converter for SDN usually needs to clearly define both directions:

| Direction | Input | Output | Purpose |
| --- | --- | --- | --- |
| Write | Java domain type | Neo4j Driver Value | Prepare the property for saving into the graph |
| Read | Neo4j Driver Value | Java domain type | Restore the property into a Java object |

For example, the domain uses `EmailAddress`, but Neo4j stores the email value as a string:

~~~text
Java: EmailAddress("an@example.com")
             |
             | write converter
             v
Neo4j property: "an@example.com"
             |
             | read converter
             v
Java: EmailAddress("an@example.com")
~~~

Both directions must agree on the same format. If the write converter saves a format that the read converter does not understand, data may be created successfully yet fail when loading the entity back.

## 3. Creating a Value Object in the Domain

Start with a record representing an email address:

~~~java
public record EmailAddress(String value) {

    public EmailAddress {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
    }
}
~~~

An entity can use this domain type directly:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    private EmailAddress email;

    // Constructors, getters, and setters omitted.
}
~~~

The domain model keeps the `EmailAddress` type throughout business logic. Service classes do not need to convert emails to `String` on every read or write. Conversion is centralized at the persistence boundary.

## 4. Writing a Bidirectional Converter Using GenericConverter

For custom SDN property types, current documentation recommends using `GenericConverter` and declaring the type pairs the converter supports. In this example, the converter handles `EmailAddress` to Neo4j Driver `Value` on write and `Value` to `EmailAddress` on read.

~~~java
import java.util.Set;

import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.core.convert.converter.GenericConverter;

public final class EmailAddressConverter implements GenericConverter {

    private static final Set<GenericConverter.ConvertiblePair> CONVERTIBLE_TYPES = Set.of(
        new GenericConverter.ConvertiblePair(EmailAddress.class, Value.class),
        new GenericConverter.ConvertiblePair(Value.class, EmailAddress.class)
    );

    @Override
    public Set<GenericConverter.ConvertiblePair> getConvertibleTypes() {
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

        if (EmailAddress.class.isAssignableFrom(sourceType.getType())) {
            EmailAddress email = (EmailAddress) source;
            return Values.value(email.value());
        }

        if (Value.class.isAssignableFrom(sourceType.getType())) {
            Value value = (Value) source;
            return new EmailAddress(value.asString());
        }

        throw new IllegalArgumentException(
            "Unsupported conversion from " + sourceType.getType().getName()
        );
    }
}
~~~

The converter declares two separate `ConvertiblePair` entries. The `EmailAddress` → `Value` pair serves the write direction; the `Value` → `EmailAddress` pair serves the read direction. `Values.value(...)` creates a `String` value in a Neo4j-supported property format. On read, `asString()` extracts the string back to construct the value object.

`GenericConverter` receives `TypeDescriptor` for source and target, so the implementation checks the source type before converting. Do not assume any arbitrary Java object can be converted into `Value`; only handle the declared type pairs.

If you prefer using two strongly typed converters instead of one `GenericConverter`, you can implement `Converter<EmailAddress, Value>` and `Converter<Value, EmailAddress>`. When source and target are both native types or could cause directional ambiguity, use `@WritingConverter` or `@ReadingConverter` to clarify registration intent.

## 5. Registering the Converter in Neo4jConversions

Create a `Neo4jConversions` bean in Spring configuration:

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
            List.of(new EmailAddressConverter())
        );
    }
}
~~~

Spring Data Neo4j uses this `Neo4jConversions` bean to register additional converters. The constructor accepts a collection of converters; you can pass multiple converters when the application has multiple value objects to map.

`Neo4jConversions` manages both SDN's default conversions and the provided custom converters. Therefore, when declaring the bean, instantiate `Neo4jConversions` with the list of additional converters rather than building a separate conversion service and omitting the default conversions.

Converters are registered explicitly. Simply annotating a class with `@Component` or placing it in a component-scanned package does not cause SDN to automatically add the converter into `Neo4jConversions`. You must register the instance in the bean shown above.

## 6. How SDN Uses Converters When Reading and Writing Entities

After the converter is registered, repository operations can work with `EmailAddress` like an ordinary domain property:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
}
~~~

~~~java
Person person = new Person(
    "person-100",
    "An",
    new EmailAddress("an@example.com")
);

personRepository.save(person);

Person loaded = personRepository.findById("person-100")
    .orElseThrow();

EmailAddress email = loaded.getEmail();
~~~

When saving, the converter transforms `EmailAddress` into a `Value` containing a string so SDN writes the property. When reading, the converter receives `Value` and restores `EmailAddress`. The service and domain continue using the `EmailAddress` type on both sides.

Data stored in Neo4j can be verified with Cypher:

~~~cypher
MATCH (person:Person {id: $personId})
RETURN person.email AS email
~~~

The resulting `email` is a `String` property. The converter does not create an `EmailAddress` node or a nested map; it maps the value object to a single property.

## 7. Converting Query Parameters

Custom conversion is also useful when a domain type is used as a parameter in a repository query or SDN query operation. For example, a method accepting `EmailAddress`:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (person:Person {email: $email})
        RETURN person
        """)
    Optional<Person> findByEmail(@Param("email") EmailAddress email);
}
~~~

SDN needs to convert `EmailAddress` into a value the Driver can bind to a Cypher parameter. In cases where a converter only serves custom query parameters, SDN documentation allows providing only the write direction to `Value`. However, when the same type is used as an entity property and needs to be read back, both read and write directions must be registered.

Do not concatenate the email value directly into the Cypher string. Use a named parameter like `$email` to keep query structure separate from input data.

## 8. When Does a Converter Apply Globally vs. to a Single Field?

`Neo4jConversions` registers converters by type pair. If `EmailAddress` is used across multiple entities, all corresponding properties can use that same conversion rule. This is the right choice when a domain type always has a consistent storage representation.

If the same Java type needs two different representations depending on the field, a global converter may be too broad. SDN provides `@ConvertWith` to attach a `Neo4jPersistentPropertyConverter` to a specific attribute, including properties in `@Node` entities and relationship properties.

| Need | Approach |
| --- | --- |
| A domain type is always stored in the same format | Register converter in `Neo4jConversions` |
| One special field has its own format | Consider `@ConvertWith` |
| An object has graph identity and relationships | Model with node/relationship |
| Type is already supported by SDN by default | Use built-in conversion |

Do not register a global converter for a type used with multiple meanings if each place needs its own format. Choose a per-property converter or separate the domain types so the data contract remains clear.

## 9. Default Conversions and Temporal Considerations

SDN already provides many default converters, including conversions for JSR-310 temporal types and data types supported by Neo4j/Driver. Before writing a custom converter, check whether the Java type is already supported out of the box.

Some default temporal conversions between local date/time types and `java.util.Date` depend on the system's default timezone. If the domain requires specific timezone rules, standardize how values are stored, converted, and read back across environments. Do not override a default converter simply to change API display formatting; API formatting should normally be handled at the serialization or DTO layer.

For date-time types representing an absolute point in time, consider `Instant` or a type with an offset/zone matching business requirements. For local times without an attached timezone, use `LocalDateTime` when that is truly the meaning of the data. Custom converters must preserve accurate temporal semantics, not just character strings.

## 10. Testing Converters and Round-Trips

Converters should be tested independently before testing through a repository. For `EmailAddress`, test both directions:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.core.convert.TypeDescriptor;
import org.junit.jupiter.api.Test;

class EmailAddressConverterTest {

    private final EmailAddressConverter converter =
        new EmailAddressConverter();

    @Test
    void convertsDomainValueToNeo4jValue() {
        EmailAddress email = new EmailAddress("an@example.com");

        Value stored = (Value) converter.convert(
            email,
            TypeDescriptor.valueOf(EmailAddress.class),
            TypeDescriptor.valueOf(Value.class)
        );

        assertThat(stored.asString()).isEqualTo("an@example.com");
    }

    @Test
    void convertsNeo4jValueToDomainValue() {
        Value stored = Values.value("an@example.com");

        EmailAddress email = (EmailAddress) converter.convert(
            stored,
            TypeDescriptor.valueOf(Value.class),
            TypeDescriptor.valueOf(EmailAddress.class)
        );

        assertThat(email.value()).isEqualTo("an@example.com");
    }
}
~~~

Next, run integration tests with Neo4j to confirm the mapping context actually uses the `Neo4jConversions` bean:

1. Create a `Person` with an `EmailAddress`.
2. Save the entity using the repository.
3. Read the `email` property with Cypher and verify the `String` value is stored correctly.
4. Reload the `Person` using the repository.
5. Verify `email` is restored to `EmailAddress` and equals the original value.

Round-trip tests help catch cases where the write converter works properly but the read converter fails, or where a converter was written but not yet registered in the SDN configuration.

You should also test null values, invalid strings, and legacy data if a storage format already existed before the new converter was deployed. Null behavior must align with Neo4j's property rules: a property with a null value is not stored as a separate value on a node.

## 11. Common Mistakes

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| Cannot save value object | Missing write converter or converter not registered | Check the `domain -> Value` type pair and the `Neo4jConversions` bean |
| Type conversion error when reading entity | Missing read converter or converter does not handle `Value` | Register the `Value -> domain type` pair and inspect the data |
| Converter is never invoked | Declared class without adding it to `Neo4jConversions` | Register the instance in the bean |
| Converter selected in wrong direction | Type pair or read/write intent is ambiguous | Declare proper `ConvertiblePair`; use `@ReadingConverter`/`@WritingConverter` with typed `Converter` when needed |
| Legacy data cannot be read | Storage format has changed | Design a migration or a converter compatible with the old format |
| Same domain type has multiple formats | Global converter applies too broadly | Use `@ConvertWith` for the specific field or split the domain type |
| Query parameter fails to bind | Missing conversion from domain type to `Value` | Register a write-direction converter for the parameter |

When troubleshooting errors, check in order: source/target types, declared converter pairs, the `Neo4jConversions` bean, actual property format, and the SDN/Driver version in use.

## 12. Process for Adding a New Converter

1. Identify the Java type and the Neo4j property type that will be used for storage.
2. Verify that the type is not already supported out of the box by SDN in a suitable way.
3. Write a write converter from the domain type to Neo4j Driver `Value`.
4. Write a read converter from `Value` back to the domain type if the entity needs to be reloaded.
5. Register the converter instance in the `Neo4jConversions` bean.
6. Test both directions independently along with null/invalid cases.
7. Run round-trip tests through the repository against real Neo4j or a compatible integration environment.
8. If the storage format changes, prepare a migration or support for reading legacy data.

Each converter should have a clear conversion responsibility. Avoid putting business rules, database queries, or service calls inside a converter; those belong in other layers of the application.

## 13. Self-Check Exercises

1. What role does `Neo4jConversions` play in Spring Data Neo4j mapping?
2. Why do property converters usually need both write and read directions?
3. Which method does `GenericConverter` use to declare type pairs?
4. Why is annotating a converter with `@Component` alone not enough for SDN to use it?
5. When is only a write converter to `Value` needed for custom query parameters?
6. When should you use `@ConvertWith` instead of a global converter?
7. Why do you need round-trip tests after registering a converter?
8. What risks arise when changing the storage format of a value object that already has persisted data?

Upon completing this lesson, you should be able to write converters for custom domain types, register them with `Neo4jConversions`, and verify both read and write directions. This keeps the domain model richly typed in Java while ensuring properties are represented using types that Neo4j can store and query.

## References

- [Spring Data Neo4j – Conversions](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
- [Neo4jConversions API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/Neo4jConversions.html)
- [Spring Data – Custom Conversions](https://docs.spring.io/spring-data/commons/reference/custom-conversions.html)
