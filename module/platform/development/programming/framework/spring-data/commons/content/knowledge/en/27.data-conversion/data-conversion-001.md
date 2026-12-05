# ConversionService, Converter, and the Role of CustomConversions

A domain property does not necessarily have the same type as the persisted value. An application might use `ProductCode` to represent a product code, while a database or document only stores a string such as `"SKU-0042"`. When writing and reading, a clear conversion contract between these two representations is needed.

This lesson belongs to the **Data Conversion** chapter of **Spring Data Commons**. The focus is on distinguishing three components: `Converter` describes a conversion, `ConversionService` performs type-based conversion, and `CustomConversions` provides configuration along with conversion metadata for the Spring Data infrastructure. The final integration still depends on the module and data store being used.

## 1. Three Abstractions Across Two Library Layers

The main types reside in the following packages:

```java
org.springframework.core.convert.converter.Converter
org.springframework.core.convert.ConversionService
org.springframework.data.convert.CustomConversions
```

The first two types belong to Spring Framework. The third type belongs to Spring Data Commons.

| Component | Question it solves | Primary role |
| --- | --- | --- |
| `Converter<S, T>` | How to convert a value of type `S` to `T`? | Holds the logic for one conversion direction |
| `ConversionService` | Can this type be converted to that type, and how is it performed? | Looks up and executes registered conversions |
| `CustomConversions` | Which converters belong to persistence configuration, apply to reading or writing, and how do they affect type metadata? | Manages the conversion set along with information needed for Spring Data mapping |

`CustomConversions` is not another version of `ConversionService`. It does not replace the `convert(...)` API with a similar call to convert individual business values.

Nor should `ConversionService` be equated with an entire store's converter. A component such as a Mongo mapping converter or relational converter also handles entity metadata, properties, storage names, and object instantiation; value conversion is only one part of that work.

## 2. Viewing the Read and Write Flow from a Domain Perspective

Suppose the Java property is `ProductCode`, while the representation accepted by the store is `String`:

```text
WRITE:
Entity with ProductCode
        |
        | store mapping
        v
Converter<ProductCode, String>
        |
        v
String handed to the storage layer

READ:
String provided by the storage layer
        |
        v
Converter<String, ProductCode>
        |
        | store mapping and object creation
        v
Entity with ProductCode
```

In this model, "reading" and "writing" are defined according to the direction of interaction with the data store:

- **Writing:** from the domain type to the representation supported by the store.
- **Reading:** from the type provided by the store to the domain type.

This is not the HTTP request and response direction. A persistence writing converter does not automatically become a JSON serializer or a converter for URL parameters.

The stored representation does not have to be a string either. It can be a numeric type, temporal type, binary type, or a specific type supported by the driver and module. That choice must match the capabilities of the store.

## 3. Building a Value Object with a Clear Contract

Example using a Java record:

```java
import java.util.Objects;

public record ProductCode(String value) {

    public ProductCode {
        Objects.requireNonNull(value, "product code is required");
        if (!value.matches("[A-Z]{3}-[0-9]{4}")) {
            throw new IllegalArgumentException(
                    "product code must look like SKU-0042"
            );
        }
    }
}
```

The contract of `ProductCode` includes:

- Not accepting null.
- Three uppercase letters, a hyphen, and four digits.
- No automatic whitespace trimming or converting lowercase letters to uppercase.

The last decision helps illustrate a conversion that can round-trip accurately. If the domain has other normalization rules, document and test those rules instead of letting the converter silently modify data.

A value object does not inherently know how to persist itself into every database. It expresses a value in the domain; an appropriate converter or mapping mechanism expresses that value at the persistence boundary.

## 4. Converter Describes One Direction of Conversion

The simplified Spring Framework contract is:

```java
public interface Converter<S, T> {
    T convert(S source);
}
```

For the value object above, two separate implementations can be written. Each public type resides in its own Java file.

### 4.1. From Domain to Stored String

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class ProductCodeWritingConverter
        implements Converter<ProductCode, String> {

    @Override
    public String convert(ProductCode source) {
        return source.value();
    }
}
```

### 4.2. From Stored String Back to Domain

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class ProductCodeReadingConverter
        implements Converter<String, ProductCode> {

    @Override
    public ProductCode convert(String source) {
        return new ProductCode(source);
    }
}
```

The two annotations belong to Spring Data:

```java
org.springframework.data.convert.WritingConverter
org.springframework.data.convert.ReadingConverter
```

They clarify the converter's role when analyzed by the `CustomConversions` infrastructure. They do not automatically register the converter into every `ConversionService` or every repository in the application.

### 4.3. No Automatic Reverse Direction

Registering `Converter<ProductCode, String>` does not make `Converter<String, ProductCode>` appear automatically. Many conversions do not even have a unique inverse.

For example, if writing only keeps a normalized string and discards original information, reading cannot always be expected to restore the exact original input.

For the two converters in this lesson, the goal can be written as:

```text
read(write(productCode)) equals productCode
```

This goal makes sense because `ProductCode` and the stored string retain the same information. Do not apply it mechanically to every converter that rounds numbers, changes precision, or drops data.

## 5. ConversionService Executes Registered Conversions

`ConversionService` provides operations such as:

```java
boolean canConvert(Class<?> sourceType, Class<?> targetType);

<T> T convert(Object source, Class<T> targetType);
```

This is a simplified form for illustration, not the complete API and nullability annotations of a specific version. The API also has variants that use more detailed type information, useful when generics or property metadata need to be considered.

A store-independent example:

```java
import org.springframework.core.convert.support.DefaultConversionService;

DefaultConversionService service = new DefaultConversionService();
service.addConverter(new ProductCodeWritingConverter());
service.addConverter(new ProductCodeReadingConverter());

ProductCode original = new ProductCode("SKU-0042");

String stored = service.convert(original, String.class);
ProductCode restored = service.convert(stored, ProductCode.class);

System.out.println(stored);               // SKU-0042
System.out.println(original.equals(restored)); // true
```

The example proves that the two converters work in the configured `service` instance. It does not prove that the application's MongoDB, JDBC, R2DBC, or JPA is using that instance.

### 5.1. The Reading API and Registration API Are Two Contracts

A variable of type `ConversionService` allows checking and converting. Adding converters belongs to the registration API, such as `ConverterRegistry`:

```java
org.springframework.core.convert.converter.ConverterRegistry
```

`DefaultConversionService` has the ability to register converters, so the example can call `addConverter(...)`. A component that only needs to perform conversions can typically depend on the `ConversionService` interface, rather than requiring permission to mutate the registry.

Registration should be completed during the configuration phase. Shared converters need to be safe when called concurrently; implementations without mutable state like in the example are usually easier to reason about.

### 5.2. canConvert Does Not Validate Every Input Value

After registration, the call:

```java
service.canConvert(String.class, ProductCode.class);
```

may return true. That states that a conversion path exists for the type pair, not that every string is valid.

For example:

```java
service.convert("invalid", ProductCode.class);
```

still fails because the `ProductCode` constructor rejects the data. A failure when converting a value and a failure due to a missing converter are two different situations; the framework may wrap the cause inside a conversion exception.

Do not use `canConvert(...)` as validation for individual product codes.

### 5.3. Generic Metadata of a Converter Must Be Clear Enough

Concrete classes like `Converter<ProductCode, String>` help the infrastructure identify the type pair. When registering a lambda in the registry, provide the source and target types if the metadata inference mechanism does not have enough information:

```java
service.addConverter(
        ProductCode.class,
        String.class,
        ProductCode::value
);
```

This is an alternative way to register instead of a writing converter in an appropriate registry, not a requirement to register both ways redundantly. For persistence configuration that needs read and write classification, annotated converter classes make the contract clearer.

## 6. What Does CustomConversions Add to Spring Data?

Persistence mapping needs more information than the question "which function to call to convert a value". It also needs to know whether a type is a store simple value or an object that should be decomposed into properties.

`CustomConversions` is where information such as the following is aggregated and analyzed:

- The application's set of custom converters.
- Conversions and simple types supported by the store.
- Conversion pairs used in the read or write direction.
- The custom write target type of a domain type.
- Simple type information needed by the mapping context.

It can also register the managed converters into a `ConverterRegistry` via `registerConvertersIn(...)`. That is one part of the infrastructure integration; the configured store mapping still needs to use the corresponding metadata properly.

### 6.1. Simple Types Are Not Just Java Primitives

In the mapping context, a simple type is a value that the infrastructure treats as a single unit according to the store's capabilities and conversion configuration. It is not limited to `int`, `long`, or other primitives.

With a writing converter from `ProductCode` to a simple stored type such as `String`, the conversions configuration helps mapping recognize `ProductCode` as a converted simple value, instead of continuing to decompose it as an object with a `value` property.

This is an important difference between:

```text
Only adding a converter to an arbitrary ConversionService
```

and:

```text
Registering the converter through the store's CustomConversions infrastructure,
so that mapping and conversion share the same configuration
```

If only the conversion service is modified while the mapping context still uses mismatched metadata, objects may be classified or mapped according to a different structure than intended.

### 6.2. CustomConversions Has Metadata About Conversion Direction

In an appropriate API, questions of the form can be checked:

```java
customConversions.hasCustomWriteTarget(ProductCode.class, String.class);
customConversions.hasCustomReadTarget(String.class, ProductCode.class);
```

These checks speak about the configured set of custom conversions, not as a substitute for performing a value conversion.

Do not use the result of `canConvert(...)` on an independent conversion service to conclude that the store has properly recognized the read direction, write direction, or simple type of a domain property.

### 6.3. Configuration Must Preserve the Store's Foundation

A module may provide a specialized conversions type and integrate default converters, simple types, dialects, or required driver support.

When adding application converters, use the extension point supported by the module. Do not arbitrarily replace the entire store configuration with an empty list and only add your own converters; doing so can drop foundational conversions that mapping depends on.

Nor should you assume `CustomConversions` is a single global bean for every store. An application with multiple repository types may have different mapping infrastructures and registries.

## 7. Why Are ReadingConverter and WritingConverter Needed?

The infrastructure can infer direction based on whether a type is a store simple type. However, a type pair can be ambiguous, especially when both source and target are types natively supported by the store.

For example, a `String` to `Long` conversion might be conceivable in both the read and write directions depending on the source data and domain contract. Such a broad converter should not accidentally alter every property with the same type pair.

Annotations help declare intent:

```java
@ReadingConverter
```

or:

```java
@WritingConverter
```

However, they do not turn an unsuitable type pair into a valid storage capability. The store and driver must still receive a target type they support, or module-specific integration mechanisms are needed.

In addition, annotations are not a registration mechanism. Simply placing `@WritingConverter` on a class without including that class in the conversions configuration gives persistence no reason to use it.

## 8. Module-Specific Integration Example with Spring Data MongoDB

This example illustrates a specific module, not a shared configuration for every repository. With a Spring Data MongoDB version that supports the `MongoCustomConversions.create(...)` API, you can declare:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.core.convert.MongoCustomConversions;

@Configuration(proxyBeanMethods = false)
class MongoConversionConfiguration {

    @Bean
    MongoCustomConversions mongoCustomConversions() {
        return MongoCustomConversions.create(adapter -> {
            adapter.registerConverter(new ProductCodeWritingConverter());
            adapter.registerConverter(new ProductCodeReadingConverter());
        });
    }
}
```

The important condition is that the application's Mongo mapping converter must be configured to use this conversions bean. How it integrates depends on whether the application uses auto-configuration or configures the mapping converter manually.

If the project already has a Mongo conversions configuration or extends the module's configuration class, add to the existing extension point rather than creating multiple competing beans. Method names, factory APIs, and extension points must be compatible with the actual version in use.

An illustrative entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("products")
public record ProductDocument(
        @Id String id,
        ProductCode code,
        String name
) {
}
```

When mapping and converters are properly integrated, the persistence goal is for the `code` field to have a string representation:

```json
{
  "code": "SKU-0042",
  "name": "Keyboard"
}
```

The JSON above only illustrates the two relevant fields; it does not describe the entire document, ID, or additional metadata that the store configuration might write.

When reading back, the reading converter restores `ProductCode`. If existing data stores `code` under a different structure, such as an object containing a `value` field, adding a new converter does not automatically transform all legacy documents. A compatibility contract or separate migration is needed.

### 8.1. A Converter Bean Is Not Guaranteed to Be Used by Persistence

In an application with a Spring container, an object being a bean does not mean it has been registered in every registry.

Do not deduce that adding `@Component` to a converter will automatically make every store use that converter. A specific configuration or auto-configuration may support collecting beans, but you must rely on the mechanism of the exact module and application.

A meaningful way to verify is to write and read through the configured repository or template, then observe both the stored representation and the restored domain type.

## 9. Module Boundaries: Distinguishing Specifically from JPA

| Context | Approach to consider |
| --- | --- |
| Spring Data MongoDB | Mongo custom conversions and the module's mapping converter |
| Spring Data JDBC or R2DBC | Conversions, driver data types, and extension points of the corresponding relational module |
| Spring Data JPA, entity property conversion | JPA/provider mechanisms, typically `AttributeConverter` when appropriate |
| Web binding or application service | The conversion service of that specific context |
| JSON serialization | The corresponding serializer/deserializer configuration |

In particular, the following two types are not the same interface:

```java
org.springframework.core.convert.converter.Converter
jakarta.persistence.AttributeConverter
```

A core converter placed into `CustomConversions` does not automatically become a JPA attribute converter. Conversely, a JPA attribute converter is not automatically registered into the conversion service used for web parameters.

Similarly, the ability to convert a value object into `String` does not mean any arbitrary driver accepts every domain object without additional configuration.

On the query path, converting condition values, written values, and projection results also depends on the module's query mapper or API. Each use case must be checked separately; do not conclude that an entity reading converter will automatically fix every DTO mapping or every native query.

## 10. Type Conversion Does Not Replace Object Instantiation and Name Mapping

The following three tasks are related but distinct:

```text
Stored name -> Java property
Source value type -> property type or creator argument
Prepared values -> entity or DTO
```

For example, a column or field named `product_code` needs to be mapped to the `code` property. A `String -> ProductCode` converter resolves the value's type; it does not automatically fix an incorrect property name configuration.

If the persistence creator requires `code` but the query does not supply it, the converter will not re-query to fetch the missing data either.

Similarly, the entity's constructor still has its own invariants. After converting to `ProductCode`, the infrastructure still has to provide the other properties and construct the entity using the supported mechanism.

If an object appears to be stored under a strange structure, inspect both mapping metadata and conversions. If the error lies in creator parameter names or insufficient data, merely adding a converter usually will not address the root cause.

## 11. Null, Invalid Data, and Converter Stability

### 11.1. Null Does Not Pass Through convert as a Normal Value by Default

In Spring's conversion mechanism, null is typically handled at the conversion service or mapping layer; do not design a `Converter<S, T>` assuming it is guaranteed to be called with `source == null` for every missing property.

Therefore, a converter rejecting null does not establish the nullability policy for the entire entity. If a property is required, an appropriate domain and mapping contract is needed. If a property is optional, determine how null is preserved or represented in the store.

Do not use a product code converter to silently replace null with `"SKU-0000"`. That turns unknown data into an apparently valid code and can cause multiple records to share a fake value.

### 11.2. Invalid Data Must Be Distinguished from a Missing Converter

There are three common error categories:

| Error category | Example | Where to inspect |
| --- | --- | --- |
| No conversion path | `String -> ProductCode` not registered | Registry and actual conversions configuration |
| Converter exists but data is invalid | Store contains `"not-a-code"` | Data contract and cause from the converter |
| Converter runs but mapping is still wrong | Property mapped to wrong name or creator lacks data | Mapping metadata, query, and object instantiation |

Do not catch all exceptions and return a default value object. That approach removes the ability to distinguish configuration errors from invalid legacy data.

### 11.3. Converters Should Focus on Value Representation

Shared converters should avoid depending on mutable request state, session state, or invocation order. Implementations like the example that only read input and produce output are easier to use concurrently.

Calling repositories from inside a converter to load additional data should also be avoided. If a type conversion silently performs I/O, a query reading many entities can trigger numerous extra queries, create circular dependencies, or make behavior unpredictable.

If business logic needs enrichment or coordination across multiple data sources, express it via a service, fragment, or separate processing step with a clear contract.

## 12. Converter Scope Is a Design Decision

A converter registered by type pair can affect multiple properties using the same type within the configured mapping scope.

For example, `ProductCode -> String` has a fairly clear scope because the domain type expresses a specific meaning. Conversely, a generic `String -> String` converter that trims all values could alter codes, descriptions, and data where whitespace is significant.

If two properties of the same Java type need different representations, consider:

- Separating them into value objects with distinct meanings.
- Using a per-property conversion mechanism if supported by the module.
- Writing explicit mapping at the appropriate boundary.

Do not create multiple converters for the same type pair and rely on bean scanning order as a selection mechanism by property name. A simple `Converter<S, T>` does not receive the property name as a parameter to `convert(S source)`.

If property metadata or conditional conversion is needed, choose a supported extension API for that requirement and verify how the module integrates it; do not attribute extra capabilities to this simple interface.

## 13. Verifying from Conversion Logic to Actual Persistence

Verification can be split into three levels, each confirming something different.

### 13.1. Converter Logic

With the two converters from this lesson:

```java
ProductCodeWritingConverter writer = new ProductCodeWritingConverter();
ProductCodeReadingConverter reader = new ProductCodeReadingConverter();

ProductCode code = new ProductCode("SKU-0042");

assertEquals("SKU-0042", writer.convert(code));
assertEquals(code, reader.convert("SKU-0042"));
assertEquals(code, reader.convert(writer.convert(code)));
```

The assertions illustrate using a testing framework like JUnit. Invalid data should also be tested to confirm it is not silently altered.

### 13.2. Registry and Conversions Metadata

Verify that the appropriately scoped service has received both conversion directions. For persistence, verify that the module's conversions recognize custom read/write targets and the mapping context uses the corresponding configuration.

Do not only test a `DefaultConversionService` created in isolation inside a unit test and conclude that the repository configuration is correct.

### 13.3. Reading and Writing Through the Store

With the chosen module, verify:

| Scenario | What to confirm |
| --- | --- |
| Saving an entity containing `ProductCode` | The value is stored with the expected type and structure |
| Reading that entity | The property is restored to `ProductCode` with the right value |
| Reading previously stored data | Legacy contracts are explicitly supported or rejected with a clear cause |
| Null or missing property | Matches the domain and store nullability policy |
| Using the value object in query criteria | The module's query mapper handles the value properly if that use case is supported |
| Using a DTO or projection | The result type is constructed according to the corresponding API contract |

Inspecting the stored representation is very useful. Merely seeing that the read-back object equals the original object does not prove the store saved a string instead of a sub-object, because another configuration could also round-trip using a different structure.

## 14. Hands-on Exercises

In a project with a specific Spring Data module configured:

1. Create the `ProductCode` value object with a clear data contract.
2. Write two separate converters for the reading and writing directions.
3. Register them in an isolated conversion service to observe value conversion.
4. Register them next via the custom conversions mechanism of the right persistence module, preserving the store's foundational configuration.
5. Save an entity, inspect the external representation, and then read the value object back.
6. Test a malformed string and distinguish a data error from a missing converter.
7. Test a null or missing property if the model and store support it; do not assume the converter will always receive null.
8. Explain why registering a converter for web or creating a service in a unit test does not guarantee the repository uses it.

Proper usage starts from separating three responsibilities: **the converter defines the transformation**, **the conversion service executes registered transformations**, and **custom conversions connect the conversion set with Spring Data's metadata and persistence infrastructure**. The final contract must be verified against the application's actual module and data store type.
