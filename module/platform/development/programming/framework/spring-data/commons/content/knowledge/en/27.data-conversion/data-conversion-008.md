# Type-Level or Property-Level Conversion Within Supported Scope

## 1. Choosing Conversion Scope from Data Requirements

In the **Data Conversion** chapter of the `SPRING_DATA_COMMONS` module, it is necessary to distinguish two requirements that look similar yet have different scopes:

- Every `ProductCode` value passing through the configured mapper uses one uniform storage representation.
- Only the `CatalogEntry.supplierReference` property needs a custom format, while other `String` properties retain normal storage.

The first requirement fits **type-level** conversion. The second requirement fits **property-level** conversion, provided the module and store version in use integrate this mechanism.

For example, the system needs to persist a product code as a string and add a `v1:` format prefix to the supplier reference code. A desired document might look like:

```json
{
  "code": "P-204",
  "supplierReference": "v1:SUP-204",
  "displayLabel": "Component Kit 204"
}
```

In the domain, `code` is a `ProductCode` value object, while `supplierReference` and `displayLabel` are both `String`. You should not register a `String -> String` converter for the entire mapping just to handle `supplierReference` specifically.

This lesson focuses on Spring Data Commons' shared abstractions: converter contracts, registration scope, property metadata, and how to identify integration limits. The MongoDB configuration examples below are explicitly marked; they are not a shared configuration for every Spring Data repository.

## 2. Distinguishing the Abstractions

| Component | Role | Scope to understand |
| --- | --- | --- |
| `Converter<S, T>` | Converts a value from source type to target type | Type pair in the configured conversion service |
| `@ReadingConverter` | Marks direction from store representation to domain | Read direction of a custom conversion |
| `@WritingConverter` | Marks direction from domain to store representation | Write direction of a custom conversion |
| `CustomConversions` | Manages converter registrations and conversion type metadata | The mapping infrastructure using that configuration |
| `PropertyValueConverter<DV, SV, C>` | Converts a property's value between domain and store | Selected property in a supporting mapper |
| `@ValueConverter` | Declares a converter for a property | Metadata that the store must recognize and process |
| `PropertyValueConversions` | Looks up the converter corresponding to a persistent property | Integration infrastructure for property-level conversion |
| `ValueConversionContext` | Provides the persistent property and context-aware conversion capability | Context supplied by the store |

`Converter` is Spring Framework's conversion SPI. On the call path through a conversion service, the argument passed to `convert` is guaranteed non-null; implementations must be thread-safe and can report invalid data via an appropriate exception. [Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html).

A converter can be used by many different layers. Therefore, a converter registered for HTTP binding, application configuration, or a standalone conversion service does not automatically become a converter of the persistence mapper. Identify which component is actually performing the conversion.

## 3. Type-Level Conversion: ProductCode and String

### 3.1. Value Object in the Domain

Example using a Java record to hold a product code as an immutable value:

```java
import java.util.Objects;

public record ProductCode(String value) {

    public ProductCode {
        Objects.requireNonNull(value, "Product code is required");
        if (value.isBlank()) {
            throw new IllegalArgumentException("Product code must not be blank");
        }
    }
}
```

This example keeps the input content unchanged. It does not automatically convert to uppercase, strip whitespace, or repair codes because such normalizations should be explicit business decisions. Consequently, the conversion contract can be described simply: store the exact string held by the domain, then reconstruct the value object from the stored string.

### 3.2. Two Separate Conversion Directions

```java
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

```java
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

The two classes have distinct responsibilities:

```text
Write: ProductCode("P-204") -> "P-204"
Read:  "P-204"              -> ProductCode("P-204")
```

For valid values, `read(write(value))` is expected to equal `value` by value equality. This does not mean the object after reading must have the same memory address.

Spring Data uses the source type, target type, and the store's native storage capabilities to determine conversion direction. When both types can be native types, clarify the direction with the appropriate annotation. Directional annotations do not replace registering the converter with the mapper. [Custom Conversions](https://docs.spring.io/spring-data/commons/reference/custom-conversions.html).

### 3.3. How Broad Is "Type-Level" Scope?

In a mapper using this converter pair, every position processed by the mapper as `ProductCode` is a candidate for applying the same representation. That scope is broader than a specific field, yet still bound to the mapping infrastructure that received the configuration—not every Java object in the JVM.

Registering a custom write conversion can also cause `CustomConversions` to treat that domain type as a simple type. Therefore, do not assume the mapper will continue storing `ProductCode` as a nested object with a `value` field. [CustomConversions](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/CustomConversions.html).

A design consequence in the example is that once `code` is stored as a string, query paths like `code.value` no longer describe the stored data structure. Queries must be designed according to the actual mapping.

If the same `ProductCode` must have two different representations depending on the property, a single type-level registration may be too broad. In that case, evaluate store-supported property conversion, or clarify the model with distinct domain types if they represent different concepts.

## 4. Property-Level Conversion: Changing Only supplierReference

### 4.1. The PropertyValueConverter Contract

Conceptual signature:

```java
PropertyValueConverter<DV, SV, C>
```

Where:

- `DV` is the value type in the domain.
- `SV` is the value type belonging to the store representation.
- `C` is the conversion context suited to the store.

This example uses `String` on both sides while changing the format on one selected property. `read` converts from store to domain; `write` converts from domain to store. The contract also has `readNull` and `writeNull` for separate null handling. [PropertyValueConverter](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/PropertyValueConverter.html).

### 4.2. Converter with an Explicit Format

```java
import org.springframework.data.convert.PropertyValueConverter;
import org.springframework.data.convert.ValueConversionContext;

public final class VersionedReferenceConverter
        implements PropertyValueConverter<
                String, String, ValueConversionContext<?>> {

    private static final String PREFIX = "v1:";

    @Override
    public String write(String value, ValueConversionContext<?> context) {
        return PREFIX + value;
    }

    @Override
    public String read(String value, ValueConversionContext<?> context) {
        if (!value.startsWith(PREFIX)) {
            throw new IllegalArgumentException(
                    "Unsupported supplier reference format");
        }
        return value.substring(PREFIX.length());
    }
}
```

The converter does not keep mutable per-entity state. It also does not call repositories, read user information, or log reference values.

Concrete transformations:

| Domain value | Stored value | Read-back value |
| --- | --- | --- |
| `SUP-204` | `v1:SUP-204` | `SUP-204` |
| Empty string | `v1:` | Empty string |
| `v1:SUP-204` | `v1:v1:SUP-204` | `v1:SUP-204` |

The last row shows that the domain can still contain that prefix itself as part of the data. The converter strips exactly one formatting layer on read and adds exactly one layer on write. The write path expects a domain value; accidentally passing a storage-encoded string into the write path will give the data an extra prefix layer.

This is an example of a versioned storage format, not a security mechanism. The reader intentionally rejects data missing the prefix so format errors become visible. If the data store currently holds old strings without the prefix, design compatibility or migration before deploying.

### 4.3. Declaring on the Right Property

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.convert.ValueConverter;

public class CatalogEntry {

    @Id
    private String id;

    private ProductCode code;

    @ValueConverter(VersionedReferenceConverter.class)
    private String supplierReference;

    private String displayLabel;

    public CatalogEntry() {
    }

    // Getters and setters omitted to focus on mapping.
}
```

`@ValueConverter` declares a converter for the annotated property. This annotation requires checking the store's documentation for support details and how converter instances are provided. Merely being able to import the annotation from Commons does not prove the persistence provider executes it. [ValueConverter](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/ValueConverter.html).

When the mapper supports it and has received the right configuration, `supplierReference` uses `VersionedReferenceConverter`, whereas `displayLabel` is unaffected by that converter. This is the reason for choosing property scope instead of registering a converter applied globally to type `String`.

## 5. Registration and Integration with the Store

### 5.1. Do Not Confuse Directional Annotations with Registration

`@ReadingConverter` and `@WritingConverter` describe a converter's role, not a directive to automatically scan every converter class into the persistence mapper. Similarly, a converter bean existing in the container is not enough to conclude that mapping uses it.

Integration needs to connect all the links:

```text
Type-level converter
  -> store's CustomConversions configuration
  -> actual mapper used by repository or template

Property-level converter
  -> property metadata or registry
  -> PropertyValueConversions and appropriate factory
  -> store mapper that integrates this mechanism
```

The diagram describes configuration responsibilities; it does not assert a fixed precedence order among all converter kinds across all modules.

### 5.2. Spring Data MongoDB Configuration Example

In a MongoDB application using auto-configuration that accepts a `MongoCustomConversions` bean, the two type-level converters can be declared as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.core.convert.MongoCustomConversions;

@Configuration(proxyBeanMethods = false)
public class CatalogConversionConfiguration {

    @Bean
    MongoCustomConversions mongoCustomConversions() {
        return MongoCustomConversions.create(adapter -> {
            adapter.registerConverter(new ProductCodeReadConverter());
            adapter.registerConverter(new ProductCodeWriteConverter());
        });
    }
}
```

If the application constructs `MappingMongoConverter` manually, connect the conversions configuration to that exact converter instance according to the application's initialization mechanism. Do not create an additional standalone mapper and assume the repository will automatically switch to using it. Spring Data MongoDB has its own converter configuration points and documentation describing registration into MongoDB's mapping infrastructure. [MongoDB Custom Conversions](https://docs.spring.io/spring-data/mongodb/reference/mongodb/mapping/custom-conversions.html).

In a MongoDB configuration supporting property conversion, the annotation on `CatalogEntry.supplierReference` is processed via the property converter mechanism. If changing the default property conversions configuration, ensure the new configuration still serves the active declarations properly.

### 5.3. Programmatic Property-Level Registration

If you do not want to place annotations in the domain, you can register by owning class and property name. The following example is an **alternative** to the annotation on `supplierReference` in a MongoDB application:

```java
import org.springframework.data.convert.PropertyValueConversions;
import org.springframework.data.mongodb.core.convert.MongoCustomConversions;
import org.springframework.data.mongodb.core.mapping.MongoPersistentProperty;

PropertyValueConversions propertyConversions =
        PropertyValueConversions.<MongoPersistentProperty>simple(registrar -> {
            registrar.registerConverter(
                    CatalogEntry.class,
                    "supplierReference",
                    new VersionedReferenceConverter());
        });

MongoCustomConversions conversions = MongoCustomConversions.create(adapter -> {
    adapter.registerConverter(new ProductCodeReadConverter());
    adapter.registerConverter(new ProductCodeWriteConverter());
    adapter.setPropertyValueConversions(propertyConversions);
});
```

The configuration-building snippet must be returned or wired into the mapper at the real configuration point; the local `conversions` variable by itself does not register anything in the application. `PropertyValueConversions` provides lookup by persistent property, while the registrar builds the registration for the selected property. [PropertyValueConversions](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/PropertyValueConversions.html), [PropertyValueConverterRegistrar](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/PropertyValueConverterRegistrar.html).

In this example, remove the annotation from `supplierReference` if choosing the registry as the source of configuration. Avoid declaring the same property in multiple ways and relying on an unspecified override order.

MongoDB's property conversion documentation also notes a registration limit: do not use dot notation like `address.street` to navigate through nested properties automatically. Register the converter on the type that actually owns the corresponding property. [MongoDB Property Converters](https://docs.spring.io/spring-data/mongodb/reference/mongodb/mapping/property-converters.html).

## 6. Context and Converter Lifecycle

`ValueConversionContext` provides the persistent property currently being processed. For instance, the property name can be retrieved to build a meaningful error message:

```java
String propertyName = context.getProperty().getName();
```

The context also has read and write APIs to delegate to store context-aware conversions. Do not assume it always provides the entire owning entity, every sibling field, the current transaction, or the user's identity. Specific extensions belong to the store's implementation. [ValueConversionContext](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/ValueConversionContext.html).

Only invoke conversions through the context when you clearly understand the input representation and target type. A converter calling back into a conversion path that leads to itself can create a loop; calling back unnecessarily also makes it hard to tell where data gets altered.

Regarding instance provisioning, `PropertyValueConverterFactory` provides mechanisms for simple creation, bean factory lookup, combining factories, and caching. The simple factory supports no-arg constructors or enums; dependency injection requires configuring an appropriate factory. [PropertyValueConverterFactory](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/convert/PropertyValueConverterFactory.html).

In the example, `VersionedReferenceConverter` declares no constructor, so it has a suitable no-arg constructor. If switching to a converter that needs a configuration service, adding a parameterized constructor must accompany a change in how instances are provisioned.

Treat converters as components that can be reused across many calls. Do not store the current entity, current tenant, or temporary results in mutable fields of the converter. Keep temporary data in local variables and keep conversions deterministic according to the chosen contract.

## 7. Null, Missing Data, and Round-Trip Contracts

For `PropertyValueConverter`, the `read` and `write` methods handle non-null values; `readNull` and `writeNull` are separate hooks that preserve null by default. Thus, the prefix converter above does not need to prepend the prefix to null itself.

Separate these cases:

| State | Decision needed |
| --- | --- |
| Domain holds null | Is it allowed to be persisted; does the mapper omit the property or write null? |
| Store contains null | Return null or apply a special policy? |
| Store lacks the property | How do mapping and entity instantiation handle it? |
| Empty string | Is it valid data or a domain violation? |
| Malformed string | Report error, read under legacy format, or execute migration? |

Null, an absent property, and an empty string are not three names for the same state. A mapper policy that skips a field can cause a converter not to be called the way the author expects. Verify against actual persisted data and the active store module.

In the example:

- `ProductCode` disallows null or blank strings inside the value object; whether the `code` property itself may be null is a rule of the entity and mapping.
- `VersionedReferenceConverter` distinguishes null from empty string, and rejects strings lacking the `v1:` format.
- Replacing null with a sentinel string requires ensuring the sentinel cannot collide with valid data and has a matching reverse reading rule.

Beyond `read(write(domainValue))`, examine `write(read(storedValue))` as well. If a converter normalizes data, the second direction may alter legacy representations even though business meaning stays identical. That alteration must be an intentional decision, especially when reading and re-saving an old entity.

## 8. Boundaries of Repositories, Queries, and Updates

A successful save-then-read only confirms one part of the mapping path. Other paths may go through a different mapper, lack property metadata, or bypass mapping entirely.

### 8.1. Query Parameters

Suppose the repository has the method:

```java
List<CatalogEntry> findBySupplierReference(String supplierReference);
```

The domain passes `SUP-204`, while the store holds `v1:SUP-204`. For the query to match, the query mapping path must process the value according to the property's configuration. Do not infer from `save` running the converter that every query form does the same.

Separately verify derived queries, Query by Example, declared queries, and template-built queries within the scope actually used by the product. Raw data can differ from domain data; manually prepending `v1:` in a service while the query mapper also prepends the prefix produces a double-prefixed value and finds no matching records.

### 8.2. Sorting and Operators

The store sorts and compares using the persisted representation and the store's rules. Converting a number to a string can make lexicographical order differ from numerical order. A conversion that does not preserve order cannot guarantee semantics for range operators either.

The prefix format in the example does not prove that all `contains`, regex, range, or sort operators preserve domain semantics. Pagination only slices results; it cannot fix a query condition that compared the wrong representation.

### 8.3. Direct Updates, Projections, and Raw Data

| Operation path | What to verify |
| --- | --- |
| Saving and reading an entity | Right converter, target type, and null rules |
| Partial update or bulk update | Is property metadata present and is the converter applied? |
| Projection or aggregation result | Does the result go through domain property mapping or another mapper? |
| Native query, raw document, or direct driver | Does it bypass Spring Data mapping? |
| Data import scripts | Do they follow the exact same storage format? |

Reading a raw document to observe `v1:SUP-204` is not a converter bug: that is the example's storage representation. Conversely, if a raw write path inserts `SUP-204` directly into the store, the strict reader will reject that data.

Data conversion does not replace auditing either. Populating creator, modifier, or modification timestamps requires appropriate auditing abstractions and configuration; converters should focus on value representation.

## 9. Understanding "Within Supported Scope" Properly

Spring Data Commons provides shared contracts; the store module determines the level of integration into read, write, and query paths.

| Environment | Approach |
| --- | --- |
| Spring Data mapper supporting type-level custom conversion | Register in that mapper's conversions configuration |
| Mapper supporting property value conversion | Use annotations or registry accepted by the module |
| JPA persistence | Use Jakarta Persistence and provider attribute conversion mechanisms |
| JDBC, R2DBC, or other store module | Check registration API and limits of the exact module and version |
| HTTP API JSON | Use the corresponding serializer/deserializer or DTO mapping |
| Libraries calling the driver directly | Apply the representation contract manually or plug converters into the right pipeline |

For JPA, `AttributeConverter<X, Y>` defines conversion between an entity attribute type and a basic type used for column representation; `@Convert` controls per-attribute application. This is a Jakarta Persistence mechanism, not a renamed version of `PropertyValueConverter`. [Jakarta Persistence AttributeConverter](https://jakarta.ee/specifications/webprofile/11/apidocs/jakarta/persistence/AttributeConverter.html).

Therefore, do not copy a `MongoCustomConversions` configuration directly into a JPA application, nor merely add `@ValueConverter` expecting the JPA provider to understand it automatically. For IDs, versions, relationships, or special mapping types, also adhere to the constraints of the active conversion mechanism.

When determining support, answer three questions: does this version have the API, does the running mapper integrate that API, and does the specific operation path pass through that integration? Having the classes on the classpath only answers the first question.

## 10. Verifying in a Practice Exercise

A meaningful practice exercise needs to observe both the domain and the store representation. The following scenarios can be used when building tests for a real integrated application:

| Scenario | Expected result in the example |
| --- | --- |
| Convert `ProductCode("P-204")` then read back | Restores value object equal to the original value |
| Save `supplierReference = "SUP-204"` | Store holds `v1:SUP-204` |
| Save `displayLabel = "Component Kit 204"` | Property does not receive prefix |
| Read prefixed supplier reference | Domain receives the data portion after one `v1:` layer |
| Read string missing prefix | Reports unsupported format error |
| Save and read null or empty string | Follows the declared policy for each property |
| Search by domain value | Matches store representation on supported query mapping paths |
| Write via raw path | Succeeds at the contract level only if data follows the format |

Testing individual converters confirms the transformation. Testing through a repository or template confirms registration, metadata, and the mapping path. These two levels answer different questions; a direct call `new ProductCodeWriteConverter().convert(...)` does not prove the mapper uses the converter.

Include another property of the same type without conversion configured to detect overly broad scope. For example, if `displayLabel` also gets `v1:`, look for a `String -> String` converter or a general mapping configuration applied accidentally.

For pre-existing data, sample legacy representations, boundary values, and malformed formats. Do not mask errors by returning an empty code: that makes the entity look like it read successfully when information was already lost.

## 11. Choices in Common Scenarios

| Need | Initial choice | Reason |
| --- | --- | --- |
| Product code has the same format everywhere the mapper uses it | Value object and type-level converter | Representation contract is tied to the domain concept |
| One String property has a custom format | Property conversion when supported by store | Keeps other String properties out of scope |
| Cannot modify domain classes | Property-level registry when integrated | Separates configuration from model annotations |
| Changing an entire aggregate's structure | Dedicated mapping design or large-structure converter, after consideration | Value-level converters may be insufficient to describe data relationships |
| Changing date/time presentation on API | DTO and serialization | Requirement belongs to the interface layer |
| Store lacks needed property conversion | Split value object, adapter, or store-specific mapping mechanism | Choose an extension point with real support |

Do not register multiple converters for the same type pair just to test which converter gets selected. Clarify scope, conversion direction, and the consuming mapper before adding implementations.

Type-level conversion fits when the representation is a stable property of a domain type. Property-level conversion fits when the rule is tied to a specific location in the model. Both only take effect once wired into the right mapping infrastructure, and correctness must cover both persisted data and the query paths used by the application.