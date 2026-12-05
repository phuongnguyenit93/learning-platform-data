# @ReadingConverter and @WritingConverter

In the **Data Conversion** chapter of Spring Data Commons, a converter does not only need to know which type to convert from and to. The persistence infrastructure also needs to know whether that conversion serves the read direction from the data store or the write direction to the data store.

`@ReadingConverter` and `@WritingConverter` provide metadata for this classification. They are especially important when both the source type and target type can be simple types supported by the data store, making it impossible for the framework to infer a single direction from the converter signature alone.

This lesson presents the shared abstraction, then illustrates it with a value object stored as a string in Spring Data MongoDB. The registration mechanism and set of supported storage types still depend on the module; Commons annotations do not turn a MongoDB configuration into a shared configuration for JPA, JDBC, and every other data store.

## 1. Determining Direction from the Persistence Perspective

The two annotations are imported from:

```java
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;
```

Direction is understood from the boundary between the domain model and the storage representation:

```text
Read:
    value from data store → value in domain model

Write:
    value in domain model → value to persist to data store
```

For example, a product code represented by a `ProductCode` value object in Java but stored as a string:

| Direction | Source type | Target type | Annotation |
| --- | --- | --- | --- |
| Read | `String` | `ProductCode` | `@ReadingConverter` |
| Write | `ProductCode` | `String` | `@WritingConverter` |

"Read" does not mean the converter is only used when running a SQL `SELECT`. "Write" is not just the name of an HTTP method such as POST or PUT either. These are roles within the data conversion mechanism of the persistence module.

An HTTP update request might need to read data first and write it back afterward. Those two operations may use two different converters within the same use case.

## 2. Annotations Do Not Change the Converter Signature

A typical converter implements Spring Framework's contract:

```java
import org.springframework.core.convert.converter.Converter;

public interface Converter<S, T> {
    T convert(S source);
}
```

The signature defines the conversion from `S` to `T`. The annotation only supplies the read or write role for classification by the custom conversions infrastructure.

For example:

```java
@ReadingConverter
class ProductCodeReadConverter implements Converter<String, ProductCode> {
    // Converts String to ProductCode.
}
```

The annotation does not make the conversion automatically reversible. If `ProductCode` needs to be converted to `String`, there must be a corresponding implementation for that direction.

Similarly, the two annotations are not a mechanism to block direct calls to the `convert` method. Java code can still invoke the converter like a regular object; the read or write semantics are used by the registration and mapping infrastructure.

Three things must be distinguished:

1. **Implementation:** writing how to convert the value.
2. **Classification:** specifying which direction the custom conversion serves.
3. **Registration:** placing the converter into the module's appropriate mapping infrastructure.

Missing any one of the three can cause data not to be handled as expected.

## 3. When Can the Infrastructure Infer Direction?

If one side is an application-defined domain type and the other side is a type directly supported by the storage module, the infrastructure usually has enough information to classify the converter.

For example:

```text
ProductCode → String
```

For a module that treats `String` as a simple storage type, this is the natural shape of a writing converter.

The opposite direction:

```text
String → ProductCode
```

is the natural shape of a reading converter.

Even when the direction can be inferred, declaring the annotation explicitly still helps readers understand the converter's contract. When classification can be ambiguous, the annotation also helps constrain the role that the registered conversion serves.

### 3.1. Ambiguous Case: Both Sides Are Simple Storage Types

Consider:

```java
Converter<String, Long>
```

If both `String` and `Long` are supported by the module as simple storage types, looking at the signature alone does not reveal the intent:

- Reading a stored string into a `Long` property in the domain?
- Or writing a `String` Java property as an integer in the data store?

Here, the intended direction must be explicitly declared:

```text
@ReadingConverter  + Converter<String, Long>
    used for the corresponding read role

@WritingConverter  + Converter<String, Long>
    used for the corresponding write role
```

The source remains `String` and the target remains `Long` in both cases. Annotations do not swap them.

Such a broad converter can affect multiple properties of the same type within the mapping converter's custom conversions scope. If the meaning is intended only for a specific kind of code, using a dedicated value object usually scopes it better than a general rule for every `String`.

### 3.2. "Native" Depends on the Module

Do not infer that a class in the JDK is always a native type for every data store, or that a type supported by one driver will be supported identically by another driver.

The set of simple types, target types accepted by the driver, and built-in converters are part of the module and mapping configuration. That affects how classification works and how the converter's output is actually written.

## 4. ProductCode Value Object Example

The following Java example uses a record, suitable for Java 17 and later. The product code has at most 32 characters, starting with an uppercase letter or digit; the remaining characters may include uppercase letters, digits, and hyphens.

```java
package com.example.catalog;

import java.util.Objects;
import java.util.regex.Pattern;

public record ProductCode(String value) {

    private static final Pattern VALID_CODE =
            Pattern.compile("[A-Z0-9][A-Z0-9-]{0,31}");

    public ProductCode {
        Objects.requireNonNull(value, "product code must not be null");
        if (!VALID_CODE.matcher(value).matches()) {
            throw new IllegalArgumentException("invalid product code");
        }
    }
}
```

The value object does not automatically uppercase or trim whitespace. This design intentionally keeps the contract clear: valid values are preserved as-is; invalid values are rejected.

If business logic requires normalization, define that rule separately and evaluate its impact on stored data, uniqueness, and queries. Do not add implicit normalization inside a converter just to make an example pass easily.

## 5. Writing Converter: From Value Object to String

File `ProductCodeWriteConverter.java`:

```java
package com.example.catalog;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class ProductCodeWriteConverter
        implements Converter<ProductCode, String> {

    @Override
    public String convert(ProductCode source) {
        return source.value();
    }
}
```

Contract:

```text
ProductCode("BOOK-001") → "BOOK-001"
```

The converter does not use the record's `toString()` to write data. An object's `toString()` may serve diagnostics and contain class names or property names, not a stable storage format.

The returned value must match a storage type that the module will process further. In the example, string is the chosen representation for the product code.

## 6. Reading Converter: From String to Value Object

File `ProductCodeReadConverter.java`:

```java
package com.example.catalog;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class ProductCodeReadConverter
        implements Converter<String, ProductCode> {

    @Override
    public ProductCode convert(String source) {
        return new ProductCode(source);
    }
}
```

Contract:

```text
"BOOK-001" → ProductCode("BOOK-001")
```

The value object's constructor validates the data being read. Therefore, an old record containing an invalid value can cause the read path to fail. This is a consequence of the chosen contract, not a reason to silently return null or fabricate a dummy code.

If the system has historical data in another format, an explicit compatibility policy or migration is needed. A reading converter may intentionally support multiple formats, but it must specify how to distinguish them and when legacy support will be retired.

## 7. Both Converters Must Have a Round-Trip Contract

For a valid domain value `code`, the basic expectation is:

```text
read(write(code)) equals code
```

In the example:

```java
ProductCode original = new ProductCode("BOOK-001");

String stored = new ProductCodeWriteConverter().convert(original);
ProductCode restored = new ProductCodeReadConverter().convert(stored);

// restored.equals(original) is true.
```

This snippet illustrates the conversion contract; it does not verify registration with the storage module yet.

The reverse direction also needs consideration:

```text
write(read(storedValue))
```

If the reading converter normalizes data, the result may differ from the original string even though the domain object is valid. That can affect indexes, equality comparisons, and uniqueness.

In the example there is no implicit normalization, so a valid string is preserved across both directions. This decision keeps the stored format predictable.

### 7.1. Null Handling Is a Separate Contract

Spring Framework's `Converter<S, T>` contract provides a non-null source for standard conversion calls through the conversion infrastructure. How null properties, missing properties, or default values are handled also depends on the mapping path and module.

Do not assume that a converter will always be invoked with null to generate a default value automatically. Nor should a converter from `String` be treated as a way to recover a property that is completely absent from the data.

If called directly by application code, the caller must still obey the input contract. Annotations do not add a separate null-checking mechanism.

## 8. Annotations Do Not Automatically Register Converters

Two properly annotated classes are not enough for the mapping converter to know to use them.

```text
Converter class present on the classpath
    ≠
Converter registered in the running module's custom conversions
```

Similarly, a `Converter` bean serving Spring MVC or an application `ConversionService` is not automatically the same conversion infrastructure used by Spring Data MongoDB, JDBC, or another module.

Registration must follow the module's mechanism. When constructing a mapping converter manually, custom conversions must also be passed into the exact mapping converter instance used by the repository or template.

## 9. Practical Configuration with Spring Data MongoDB

### 9.1. Registering the Converter Pair

The example below is for a Spring Boot application using auto-configured MongoDB infrastructure and the `MongoCustomConversions.create` API. Define only one custom conversions configuration suitable for the application; if a configuration already exists, merge the converters into that configuration.

```java
package com.example.catalog;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.core.convert.MongoCustomConversions;

@Configuration
public class MongoConversionConfiguration {

    @Bean
    MongoCustomConversions mongoCustomConversions() {
        return MongoCustomConversions.create(adapter -> {
            adapter.registerConverter(new ProductCodeReadConverter());
            adapter.registerConverter(new ProductCodeWriteConverter());
        });
    }
}
```

Both converters are registered explicitly, so there is no need to rely on component scanning to discover converter classes.

If the application manually configures `MappingMongoConverter` or uses multiple Mongo templates, determine which converter receives this set of custom conversions. A bean created without being wired into the active template will not change the corresponding repository's behavior.

Do not replace an existing converter configuration with a new one that omits the application's other customizations. Other temporal types, value types, or special storage rules must still be preserved according to system requirements.

### 9.2. Entity Using ProductCode

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.mongodb.core.mapping.Document;

import java.util.Objects;

@Document("catalog_products")
public class CatalogProduct {

    @Id
    private String id;

    private ProductCode code;
    private String name;

    @PersistenceCreator
    public CatalogProduct(String id, ProductCode code, String name) {
        this.id = id;
        this.code = Objects.requireNonNull(
                code, "code must not be null");
        this.name = Objects.requireNonNull(
                name, "name must not be null");
    }

    public String getId() {
        return id;
    }

    public ProductCode getCode() {
        return code;
    }

    public String getName() {
        return name;
    }
}
```

When writing, mapping uses the writing converter for the `code` value. When reading a string for the `ProductCode` property, the reading converter supplies the domain value before the object is reconstructed along the corresponding mapping path.

Constructor parameter name metadata and creator configuration still need to be accurate. Conversion annotations do not automatically fix a constructor selection error or a parameter that cannot be matched to a property.

### 9.3. Repository

```java
package com.example.catalog;

import org.springframework.data.mongodb.repository.MongoRepository;

import java.util.Optional;

public interface CatalogProductRepository
        extends MongoRepository<CatalogProduct, String> {

    Optional<CatalogProduct> findByCode(ProductCode code);
}
```

Usage in a service with the repository injected:

```java
CatalogProduct draft = new CatalogProduct(
        null,
        new ProductCode("BOOK-001"),
        "Spring Data Handbook");

CatalogProduct saved = repository.save(draft);
CatalogProduct loaded = repository.findById(saved.getId())
        .orElseThrow();

// loaded.getCode() is ProductCode, not String.
```

The business data portion in the desired document has the shape:

```json
{
  "code": "BOOK-001",
  "name": "Spring Data Handbook"
}
```

The document also has an identifier according to MongoDB mapping. The example only focuses on the representation of `code`: a string instead of a nested object containing a `value` field.

Changing from a nested object to a string is a change to the actual storage format. If data was previously saved in another form, registering a new converter does not automatically migrate old documents.

## 10. Converter Scope Is Broader Than a Single Field

A converter registered by type pair can apply to multiple properties of the same type within that mapping converter's scope.

For example:

```text
ProductCode → String
```

typically expresses a consistent format for every `ProductCode` property handled by this configuration.

If only one field needs a different format, a global converter for `String → String` or a common type pair may be too broad. Evaluate the module's per-property conversion capabilities, a dedicated domain type, or a separate storage model.

Do not use `@ReadingConverter` as an annotation placed on a field to request that only that field be processed. In the model presented here, the annotation classifies the converter class; it does not specify a target property name.

### 10.1. Impact on Queries

Storage representation affects queries and indexes. When `ProductCode` is stored as a string, a MongoDB query using the appropriate mapping path may need to convert the domain parameter into the corresponding string.

Verify the actual query path, such as `findByCode`, instead of only testing saving and reading by ID. Do not assume every raw query or direct driver call automatically uses the same custom conversions.

If queries previously used the path `code.value`, after switching to a string that path no longer reflects the same structure. Similarly, sorting and indexing strategies must align with the stored value.

A converter does not automatically update schemas, indexes, or every previously written query.

## 11. Differences from JDBC, JPA, and JSON

### 11.1. Spring Data JDBC

JDBC has the module's own custom conversions mechanism and a set of types handled by the driver or relational mapping. The converter pair may look similar conceptually, but a MongoDB configuration cannot be used in place of a JDBC configuration.

A writing converter must return a representation accepted by the JDBC write path. When specific SQL type information or special type handling is required, additional JDBC mechanisms may be necessary instead of assuming a Java string is always sufficient for every column.

### 11.2. JPA AttributeConverter

JPA has its own conversion contract, such as `jakarta.persistence.AttributeConverter` along with the JPA provider's registration mechanism.

Placing `@ReadingConverter` or `@WritingConverter` on a Spring `Converter` does not turn that class into a JPA attribute converter for entity properties.

Determine which component is performing the mapping: Spring Data's mapping converter or the JPA provider. Identical repository method names do not make the two conversion mechanisms the same.

### 11.3. JSON and HTTP Binding

A JSON deserializer or converter serving request binding has a different purpose from a persistence converter.

The fact that an API accepts the string `"BOOK-001"` and constructs a `ProductCode` does not prove MongoDB is configured to store that value object as a string. Conversely, a MongoDB reading converter does not configure how Jackson constructs `ProductCode` from a JSON request.

Keeping this boundary clear helps diagnose accurately when one path works while the other still reports an error.

## 12. Designing Controllable Converters

A value converter should have small responsibilities and predictable results:

- Maintain a clearly declared storage format.
- Do not call repositories to enrich information for each converted value.
- Do not publish business events or send notifications while reading data.
- Do not keep mutable state from a previous conversion to decide the next one.
- Report invalid data errors according to the chosen policy, instead of silently fabricating dummy values.

Converters are typically invoked repeatedly and may be called concurrently. Stateless implementations like those in the example fit this usage pattern.

If a conversion needs to know the tenant, current time, or a changing configuration, evaluate the context source and stability of the stored representation. A context-dependent rule can cause the same stored data to be read with different meanings.

Converters should not be chosen as the place to orchestrate use cases. They serve representation conversion, while transactions and multi-step business logic need separate boundaries.

## 13. Common Pitfalls

| Symptom | What to check |
| --- | --- |
| Converter is annotated but never called | Is it registered in the right custom conversions and mapping converter? |
| Write works but reading fails | Is there a reading converter in the right direction for the actual source type? |
| A value type still persists as a nested object | Is the writing converter recognized and used in the active configuration? |
| Multiple String properties changed representation unexpectedly | Is the type-pair converter's scope too broad? |
| Query cannot find newly saved data | Are parameter values, path names, and stored representations consistent? |
| Old data fails to read after deployment | Was a format or validation rule changed without migration? |
| JPA does not use the Spring Converter | Is JPA's `AttributeConverter` mechanism needed instead of another module's custom conversion? |
| REST works but persistence fails | Is JSON or MVC configuration being confused with data mapping configuration? |

Do not fix direction errors by placing both annotations on the same converter and expecting the framework to invert the conversion automatically. Write and register two separate conversions when both directions are needed.

Nor should you add multiple converters for the same type pair without deciding which implementation is the primary contract. Duplication makes behavior hard to evaluate and may depend on registration order, converter selection, or actual configuration.

## 14. How to Verify During Integration

Two levels of verification serve two different purposes:

| Level | What it proves |
| --- | --- |
| Calling the converter directly | Value conversion logic and error policy |
| Going through the configured repository or template | Registration, direction classification, stored representation, and the actual read path |

Scenarios worth verifying:

1. A valid `ProductCode` going through both directions remains equivalent to the original value.
2. The actual stored value is the chosen string, not `toString()` or an unintended nested object.
3. Reading back creates the right value object and the constructor receives the appropriate type.
4. Malformed data produces a clear error result.
5. Null or missing properties are handled according to the model and module contract.
6. Queries by `ProductCode` use the same representation as the written data.
7. The converter does not affect types or mapping converters outside the intended scope.
8. Historical records are handled according to the designed compatibility policy.

A round-trip check is useful but not enough to catch every format bug. If both the write and read directions share the same wrong rule, they can still restore the value while being incompatible with existing data or other systems.

Therefore, keep known stored values for comparison, especially when the format is shared across multiple services or application versions.

## 15. Applied Exercise

An application has a `WarehouseCode` value object intended to be stored as a string. The development team writes `Converter<WarehouseCode, String>`, marks it with `@WritingConverter`, but does not add it to the custom conversions configuration. Later, the team writes another `String → Long` converter specifically for a numeric warehouse code in another feature.

Analyze:

1. Why does the right annotation still not guarantee the first converter is used?
2. Which converter needs to be added to read the string back into `WarehouseCode`?
3. Why does the `String → Long` pair need its read or write role clarified?
4. How might the scope of this common type pair be broader than the requirements of a single field?
5. Besides testing direct calls to `convert`, what needs to be verified through the storage module?

The solution direction is to register the right pair of converters, declare the direction of each conversion, and consider a dedicated value object for a narrow meaning. Verify the stored data shape, the read path, and the queries using that value.

When reading a conversion configuration, fully identify **source type, target type, persistence direction, and registration location**. Only these four pieces of information together explain which data path a converter will participate in.