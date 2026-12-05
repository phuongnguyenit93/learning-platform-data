# Distinguishing Conversion Direction When Both Types Are Simple Types

## 1. The Problem: Which Direction Does String → Long Serve?

A converter with the signature:

```java
Converter<String, Long>
```

only indicates that the source is `String` and the target is `Long`. That signature is not enough to express the persistence intent.

It could be used to:

- Read a string from the store and produce a `Long` value for the Java model.
- Take a string from the Java model and write a `Long` number to the store.

If both `String` and `Long` are simple types supported by the store, the framework cannot infer a single read or write role solely from which side is a native type.

Spring Data Commons provides two annotations to declare intent when registering a custom conversion:

```java
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;
```

The key point is that **persistence direction is determined by the data flow between the store and the model**, not by type names or converter class names.

## 2. Separating Java Direction from Persistence Direction

### 2.1. Source and Target Are the Direction of the convert Function

```java
public interface Converter<S, T> {
    T convert(S source);
}
```

With `Converter<String, Long>`:

```text
String → Long
```

Annotations do not invert this signature.

### 2.2. Reading and Writing Are Roles in Mapping

```text
READ:
Value from store → converter → value for Java model

WRITE:
Value from Java model → converter → value for store
```

The same signature can serve either role:

| Declaration | Which side is Source? | Which side is Target? |
| --- | --- | --- |
| `@ReadingConverter Converter<String, Long>` | String read from store | Number used in model |
| `@WritingConverter Converter<String, Long>` | String in model | Number written to store |
| `@ReadingConverter Converter<Long, String>` | Number read from store | String used in model |
| `@WritingConverter Converter<Long, String>` | Number in model | String written to store |

There is no rule that "String is always database data" or "Long is always domain data."

For example, a business code represented by `String` in the application while a legacy system stores it as a number may require:

```text
Write: Domain String → Store Long
Read: Store Long → Domain String
```

Conversely, a numeric domain property stored as a string requires a converter pair in the opposite direction.

## 3. Simple Types Must Be Understood According to the Store

"Simple type" in mapping does not mean only Java primitives.

A store can directly support types such as:

- `String`.
- `Long`, `Integer`, `Boolean`.
- Specific date/time or binary types.
- Specialized types provided by the driver and module.

The supported set of types depends on the module, driver, custom conversions, and version.

In a straightforward case:

```text
Domain Money → MongoDB Decimal128
```

one side is a dedicated domain type and the other side is a storage type understood by the store. The infrastructure has a clearer basis to classify the converter.

But with:

```text
String ↔ Long
```

both ends can be native/simple types. Checking "which end is supported by the store" no longer determines a single role.

### SimpleTypeHolder and CustomConversions

At the Commons abstraction level:

- Metadata about simple types helps the mapper distinguish simple values from objects requiring structural mapping.
- `CustomConversions` manages registered conversions and read/write direction metadata.
- The store module provides its built-in type set and conversions.

Marking a type as simple does not automatically create a converter. Having a Java converter does not mean the converter is already in the persistence registry actually used by the application.

Do not infer MongoDB's capabilities from JDBC's type set or vice versa.

## 4. The Role of @ReadingConverter and @WritingConverter

### 4.1. Declaring Roles Explicitly

```java
@ReadingConverter
public final class SomeReadingConverter
        implements Converter<StoreValue, DomainValue> {
    // ...
}
```

```java
@WritingConverter
public final class SomeWritingConverter
        implements Converter<DomainValue, StoreValue> {
    // ...
}
```

The names `StoreValue` and `DomainValue` here are symbols illustrating roles.

Annotations help Spring Data classify converters when building custom read/write conversion metadata. This is especially necessary when both source and target are native types.

### 4.2. What Annotations Do Not Do Automatically

The two annotations do not automatically:

- Swap source and target.
- Generate the reverse converter.
- Place the class into the persistence registry.
- Restrict the converter to a field with a specific name.
- Generate schema or change existing stored data types.
- Replace verifying the store's actual conversion behavior.

Marking `Converter<String, Long>` with `@WritingConverter` does not create a `Converter<Long, String>` for the read direction.

You should also avoid attaching both annotations to dodge specifying intent. If a pair needs to serve both roles in a specific design, that must be an intentional, tested choice.

### 4.3. This Is Not a Mechanism That Locks Every convert Call

Annotations are used by Spring Data to describe custom conversion registration roles. They do not make the `convert` method aware of whether it is being called from a read or write flow.

The following code is still an ordinary Java call:

```java
Long value = new DecimalNumberWritingConverter().convert("1250");
```

In addition, a general-purpose `ConversionService` may have other built-in or fallback converters. Therefore, do not interpret `@WritingConverter` as a guarantee that "across the entire application, this type pair can never appear in the read direction."

Inspect the actual mapper and call path in use. Annotations define the role in the Spring Data registry, not an access control mechanism.

## 5. Example: Domain Numeric String Stored as Long

Suppose the application uses an external code as a canonical string, while the store requires saving a non-negative 64-bit integer.

Contract:

- Domain: `"1250"`.
- Store: `1250L`.
- Reject negative numbers, plus signs, whitespace, or numbers with leading zeros.
- Value must fall within the non-negative range of `long`.

The canonical rule avoids cases where `"001250"` turns into `"1250"` after a save-read cycle.

This example illustrates the ambiguity of two simple types. The `String ↔ Long` pair has a very broad scope; a later section shows how to use a dedicated domain type to narrow the impact.

### 5.1. Writing Converter

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class DecimalNumberWritingConverter
        implements Converter<String, Long> {

    @Override
    public Long convert(String source) {
        if (source == null
                || !source.matches("0|[1-9][0-9]*")) {
            throw new IllegalArgumentException(
                    "Expected a canonical non-negative decimal number");
        }

        return Long.valueOf(source);
    }
}
```

`Long.valueOf` rejects values outside the 64-bit range. Do not use casts that could cause data loss.

Business direction:

```text
Model value "1250"
    → DecimalNumberWritingConverter
    → Long 1250 for store
```

### 5.2. Reading Converter

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class DecimalNumberReadingConverter
        implements Converter<Long, String> {

    @Override
    public String convert(Long source) {
        if (source == null || source < 0) {
            throw new IllegalArgumentException(
                    "Expected a non-negative Long");
        }

        return source.toString();
    }
}
```

Business direction:

```text
Long 1250 from store
    → DecimalNumberReadingConverter
    → model value "1250"
```

The two converters have opposite signatures and different annotations because the domain/store contract differs in each direction.

### 5.3. Null Is Not a Default Code

The methods above check for null if called directly. In many standard conversion paths, null is handled by the infrastructure without invoking converters meant for non-null values.

Therefore, do not rely on `convert(null)` to automatically produce `0L` or an empty string for every missing field.

Separately determine:

- Is the field nullable?
- How does an absent field differ from a field with a null value?
- Does the domain constructor accept null?
- How does the mapper handle missing data?

A converter does not replace the model's entire nullability policy.

## 6. Registering in the Store's Proper Registry

### 6.1. Annotations Do Not Make Converters Auto-Discovered

A class with `@ReadingConverter` or `@WritingConverter` still needs to be registered according to the module's mechanism.

Similarly:

- A Spring MVC `Converter` bean does not prove persistence uses it.
- `@Component` on a converter does not guarantee every mapper automatically adds it to its registry.
- A `ConversionService` created manually in a test is not necessarily the conversion service inside the store converter.

You must go to the right configuration point of Spring Data MongoDB, JDBC, R2DBC, or whichever module is in use.

### 6.2. MongoDB Configuration Example

For a Spring Data MongoDB branch that has the `MongoCustomConversions.create` API:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.core.convert.MongoCustomConversions;

@Configuration
public class MongoConversionConfiguration {

    @Bean
    public MongoCustomConversions mongoCustomConversions() {
        return MongoCustomConversions.create(adapter -> {
            adapter.registerConverter(
                    new DecimalNumberWritingConverter());
            adapter.registerConverter(
                    new DecimalNumberReadingConverter());
        });
    }
}
```

Plug the configuration into the application's actual converter creation mechanism. If using a base configuration or a manually constructed `MongoTemplate`, connect custom conversions to the converter that the template actually uses.

For branches with a different configuration API, use that branch's corresponding hook or constructor. Do not create a parallel converter and only test the new converter in tests.

### 6.3. When Constructing MappingMongoConverter Manually

A fixture or manual configuration must align the registry and mapping context:

```java
MongoCustomConversions conversions =
        MongoCustomConversions.create(adapter -> {
            adapter.registerConverter(
                    new DecimalNumberWritingConverter());
            adapter.registerConverter(
                    new DecimalNumberReadingConverter());
        });

MongoMappingContext context = new MongoMappingContext();
context.setSimpleTypeHolder(
        conversions.getSimpleTypeHolder());
context.afterPropertiesSet();

MappingMongoConverter converter =
        new MappingMongoConverter(
                NoOpDbRefResolver.INSTANCE,
                context);

converter.setCustomConversions(conversions);
converter.afterPropertiesSet();
```

The classes from the corresponding MongoDB packages are shown in full in the test example below.

Providing `SimpleTypeHolder` is especially important when a custom conversion causes a domain value object to be treated as a simple value, rather than a nested object requiring structural mapping.

This fixture does not require a database connection if only testing document conversion and not using DBRefs.

## 7. Consequences of a Global String → Long Converter

Registering a writing converter with source `String` does not mean "apply only to the `externalNumber` property."

Suppose the model has:

```java
public record LegacyDocument(
        String externalNumber,
        String description) {
}
```

Data:

```text
externalNumber = "1250"
description    = "Notebook"
```

A global `String → Long` writing converter can become a candidate for other string properties along the mapping path. When encountering `"Notebook"`, the numeric rule will fail.

String ID fields, usernames, emails, and strings inside nested objects must also be evaluated along the actual mapping path.

### Approaches That Do Not Properly Solve Scope

Do not modify the converter into:

```java
// Not a solution to scope a converter to a single field.
// If the string is not a number, return 0.
```

That only replaces a clear error with silent data corruption.

Nor should you create a `String → Object` converter that sometimes returns a string and sometimes returns a number to dodge the type contract without clearly designing mapping behavior.

Better options are:

- Use a dedicated value object for the external code.
- Use property-level conversion if supported by the module and version.
- Perform explicit conversion at an adapter when only one integration path needs it.

## 8. Narrowing with a Value Object

### 8.1. Domain Type

```java
public record ExternalNumber(String value) {

    public ExternalNumber {
        if (value == null
                || !value.matches("0|[1-9][0-9]*")) {
            throw new IllegalArgumentException(
                    "Invalid external number");
        }

        Long.parseLong(value);
    }
}
```

The constructor enforces the same numeric contract as soon as the domain value is created. If the external code must preserve leading zeros or can exceed `long`, choose a different storage representation.

### 8.2. Writing Converter with Narrow Source

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class ExternalNumberWritingConverter
        implements Converter<ExternalNumber, Long> {

    @Override
    public Long convert(ExternalNumber source) {
        return Long.valueOf(source.value());
    }
}
```

### 8.3. Reading Converter with Narrow Target

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class ExternalNumberReadingConverter
        implements Converter<Long, ExternalNumber> {

    @Override
    public ExternalNumber convert(Long source) {
        return new ExternalNumber(source.toString());
    }
}
```

Model:

```java
public record ScopedLegacyDocument(
        ExternalNumber externalNumber,
        String description) {
}
```

Now:

```text
ExternalNumber("1250") → Long 1250
String "Notebook"     → remains a string under normal mapping
```

Register the new converter pair **instead of** the broad `String ↔ Long` pair in this application configuration. Keeping both the broad pair and the narrow pair will not automatically eliminate the impact on other string properties.

Using a value object also allows repository or query APIs to express the parameter's true meaning, instead of using `String` for every kind of data.

## 9. Testing Both Roles and Real Data Properly

### 9.1. Direct Tests Only Prove the Algorithm

You can check:

```java
assertEquals(
        Long.valueOf(1250L),
        new DecimalNumberWritingConverter().convert("1250"));

assertEquals(
        "1250",
        new DecimalNumberReadingConverter().convert(1250L));
```

However, this test does not prove:

- Annotations are recognized by the registry.
- Converters are registered in the mapper.
- The model is not written as a different structure.
- The native type in the document is right.
- Unrelated fields are unaffected.

You must test through the actual persistence converter.

### 9.2. MongoDB Fixture Illustrating a Pair of Simple Types

The model used in the test has only one field to isolate the broad converter example:

```java
public record LegacyNumberDocument(String externalNumber) {
}
```

Example using JUnit Jupiter and a MongoDB mapping version that supports records:

```java
import org.bson.Document;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.mongodb.core.convert.MappingMongoConverter;
import org.springframework.data.mongodb.core.convert.MongoCustomConversions;
import org.springframework.data.mongodb.core.convert.NoOpDbRefResolver;
import org.springframework.data.mongodb.core.mapping.MongoMappingContext;

import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class DecimalNumberMappingTest {

    private MappingMongoConverter converter;

    @BeforeEach
    void setUp() throws Exception {
        MongoCustomConversions conversions =
                MongoCustomConversions.create(adapter -> {
                    adapter.registerConverter(
                            new DecimalNumberWritingConverter());
                    adapter.registerConverter(
                            new DecimalNumberReadingConverter());
                });

        MongoMappingContext context = new MongoMappingContext();
        context.setSimpleTypeHolder(
                conversions.getSimpleTypeHolder());
        context.setInitialEntitySet(
                Set.of(LegacyNumberDocument.class));
        context.afterPropertiesSet();

        converter = new MappingMongoConverter(
                NoOpDbRefResolver.INSTANCE,
                context);
        converter.setCustomConversions(conversions);
        converter.afterPropertiesSet();
    }

    @Test
    void writesDomainStringAsNativeLong() {
        Document target = new Document();

        converter.write(
                new LegacyNumberDocument("1250"),
                target);

        assertTrue(
                target.get("externalNumber") instanceof Long);
        assertEquals(
                Long.valueOf(1250L),
                target.get("externalNumber"));
    }

    @Test
    void readsNativeLongAsDomainString() {
        Document source =
                new Document("externalNumber", 1250L);

        LegacyNumberDocument restored =
                converter.read(
                        LegacyNumberDocument.class,
                        source);

        assertEquals(
                "1250",
                restored.externalNumber());
    }

    @Test
    void rejectsLossyDomainRepresentation() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new DecimalNumberWritingConverter()
                        .convert("001250"));
    }
}
```

The read fixture is built independently using a raw `Document`, not merely taking the output of the writing converter itself. This helps detect discrepancies between the required schema and a self-consistent round-trip that uses the wrong representation.

The Java files in the example are understood as corresponding source units in the test project, not multiple public classes combined into the same file.

### 9.3. With Value Objects, Add Scope Checks

When switching to the narrow converter pair, an important test is:

```text
Input:
externalNumber = ExternalNumber("1250")
description    = "Notebook"

Document:
externalNumber has value Long 1250
description still has value String "Notebook"
```

The test must use a registry containing only the intended custom pair. Do not let the test configuration accidentally retain the broad converter from another configuration.

### 9.4. Same Numeric Value May Not Have the Same Runtime Type

In MongoDB, integers can have a 32-bit or 64-bit representation. The raw fixture:

```java
new Document("externalNumber", 1250)
```

differs from:

```java
new Document("externalNumber", 1250L)
```

A `Converter<Long, ...>` pair should not be assumed to have verified all `Integer`, `Double`, or `Decimal128` inputs.

If historical data contains multiple numeric types, design conversions and tests for each relevant type. Do not widen the source to `Number` and ignore fractional parts, overflow, or precision loss.

## 10. Queries, Projections, and Other Write Operations

### 10.1. Queries Must Use the Same Storage Representation

If a field is stored as `Long`, a raw query with the string `"1250"` may not be equivalent to querying with the number `1250L`.

Repositories and query mappers can apply conversions based on property metadata. However, native queries or native drivers may bypass the same conversion path.

Check:

- Does a derived query convert parameters properly?
- Does a template query use entity metadata?
- Does an update map values according to the property?
- Do raw documents or native clients bypass conversion?

Do not merely prove `save` writes properly and assume all queries also work properly.

### 10.2. Stored Type Determines Comparison Semantics

Strings and numbers can have different ordering:

```text
As strings:  "10" comes before "2"
As numbers:  2 is less than 10
```

Changing the stored representation from string to number can affect:

- Sorting.
- Range conditions.
- Indexes and existing index data.
- Query parameter types.
- Unmigrated historical data.

A converter does not automatically migrate an entire collection or table.

### 10.3. Projections Also Have a Target Type

A projection returning `String` may have different conversion needs than a projection returning `Long` or a value object.

DTO construction capability depends on the selected data, target type, and the module's mapper. Do not use the fact that an entity reads cleanly as proof that every DTO constructor also receives the right type.

If a DTO is solely for display, consider formatting at the appropriate layer rather than changing application-wide persistence conversion.

## 11. Other Stores Apply Their Own Configuration

| Context | What to use or check |
| --- | --- |
| Spring Data MongoDB | Mongo custom conversions, document converter, and corresponding query mapping |
| Spring Data JDBC | JDBC custom conversions, column/driver types, and metadata needed for the write direction |
| Spring Data R2DBC | R2DBC custom conversions and value types provided by the reactive driver |
| Spring Data JPA | JPA provider mechanisms, such as `AttributeConverter`, when appropriate |
| Spring MVC or request binding | Web conversion service, separate from the persistence registry |
| Native driver | Driver conversion rules or adapters managed by the application |

Do not treat `@WritingConverter` as a universal directive forcing every module to write the same physical type.

For example, in JDBC there are cases requiring SQL type metadata in addition to the Java value. In MongoDB, BSON types matter. In JPA, provider-managed converters are not configured merely by Commons read/write annotations.

Before applying the example to another module, re-verify:

1. What is the source runtime type?
2. What must the target runtime type be?
3. Which registry does the mapper use?
4. Which annotations take effect on that path?
5. Do query/update operations go through the converter?

## 12. Case Where Source and Target Types Are the Same

A converter such as:

```text
String → String
```

is even harder to distinguish because the signature does not show a change in type representation.

Even with read/write annotations, the scope of a type-based converter still does not automatically narrow to a specific field. Additionally, a mapper path may handle a value that already has the right type in a way that differs from the custom conversion path the application expects.

Do not use a global same-type converter as a way to implicitly transform every string when business rules only concern one property.

Consider:

- A dedicated value object.
- A property-level converter supported by the module.
- Explicit conversion logic at the integration boundary.

Then test through the actual mapper to confirm the converter is actually invoked.

## 13. Common Errors and Diagnostics

| Symptom | Possibilities to consider | How to inspect |
| --- | --- | --- |
| Converter runs directly but persistence does not use it | Not registered or registered in wrong context | Check the real mapper's custom conversions |
| Data changes type in an unexpected direction | Native-to-native converter not clearly classified | Check read/write annotations and source/target pair |
| Added annotation but nothing changed | Annotation does not auto-register or API bypasses mapper | Identify the actual call path |
| Names/emails start failing after adding converter | `String → Long` pair is too broad | Switch to a value object or per-property conversion |
| Small numbers read fine, others fail | Runtime type or numeric range differs from fixture | Check Integer/Long/decimal and bounds |
| Codes with leading zeros get altered | Storing identifier codes as numbers loses representation | Finalize domain contract and storage type |
| Write succeeds but query finds nothing | Query uses a parameter type different from stored representation | Check query mapping and raw requests |
| Null turns into constructor error | Missing data in mapping does not get a default from converter | Check nullability and creator |
| Unit test passes, application fails | Fixture does not use the actual conversion configuration | Add an integration test with the application mapper |
| Changing converter breaks reading old data | No compatibility policy or migration in place | Prepare historical raw fixtures |
| String → String does not run as expected | Same-type mapper path or unsuitable scope | Use a property-level mechanism and verify |

When diagnosing, record the module, version, runtime class of the source, expected target, and operation being performed. A field's Java name alone is not enough to explain which converter gets selected.

## 14. Practice Exercise

A system stores customer codes as 64-bit numbers, while the application wants to represent the code as a dedicated domain type.

Tasks:

1. Clearly describe the store → domain and domain → store directions.
2. Write the converter pair with appropriate annotations.
3. Register them in the chosen store's custom conversions.
4. Create raw fixtures with the exact runtime type.
5. Test the read direction and write direction separately.
6. Test code 0, maximum valid code, out-of-range values, and codes with leading zeros.
7. Add an ordinary string property and prove it is not modified.
8. Test querying by code using the API the application actually uses.
9. Determine how to handle legacy data stored under a different type.

Completion criteria are being able to explain why each converter is classified as reading or writing, which registry uses it, and which properties may be affected.

When both ends are simple types, the converter signature is no longer enough to express the persistence role. Declaring direction explicitly, registering with the right mapper, and narrowing domain types make conversion a verifiable contract.