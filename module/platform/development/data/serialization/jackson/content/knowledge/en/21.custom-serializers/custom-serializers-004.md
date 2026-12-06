# Registering Serializers with JsonSerialize by Type or Property

Jackson includes built-in serializers for most common Java types. Sometimes, however, the JSON needs a different shape from Jackson's default representation of a data type. For example, an application might want to write `Money` as a custom-structured object, write a `BigDecimal` property as a string to preserve display conventions, or change how each element in a collection is written.

You can write a custom serializer using `JsonSerializer` or a utility class like `StdSerializer`, then attach it to your model with the `@JsonSerialize` annotation. This annotation lets you declare a serializer at two important scopes:

- **Type-level:** place `@JsonSerialize(using = ...)` on a class/record to specify how that type is serialized wherever Jackson inspects the type's annotations.
- **Property-level:** place the annotation on a field or getter to alter only how a specific property is written, while other properties of the same Java type continue using the default serializer.

Besides `using`, `@JsonSerialize` also offers `contentUsing` for values inside collections/arrays/maps and `keyUsing` for map keys. Understanding the exact scope of each attribute helps prevent accidentally replacing the serializer of an entire container when the goal is only to change how its inner elements are written.

## 1. What is a custom serializer?

A serializer is a component that converts a Java value into JSON tokens via `JsonGenerator`. In Jackson Databind, a serializer typically receives three parameters:

- The Java value to write.
- `JsonGenerator` used to emit JSON tokens.
- `SerializerProvider` supplying serializers and other serialization services.

A custom serializer usually extends `StdSerializer<T>` to declare the Java type it handles, then overrides `serialize()`.

For example, the `Money` type:

```java
import java.math.BigDecimal;

public record Money(BigDecimal amount, String currency) {
}
```

By default, Jackson can serialize this record as an object with two properties, `amount` and `currency`. However, an API might require a different JSON structure, such as:

```json
{
  "currency": "VND",
  "amount": "125000.50"
}
```

We can write a dedicated serializer to control the exact structure and token types written.

## 2. Writing a serializer with StdSerializer

Example serializer for `Money`:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.ser.std.StdSerializer;

import java.io.IOException;

public class MoneySerializer extends StdSerializer<Money> {
    public MoneySerializer() {
        super(Money.class);
    }

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider
    ) throws IOException {
        generator.writeStartObject(value);
        generator.writeStringField("currency", value.currency());
        generator.writeFieldName("amount");
        generator.writeNumber(value.amount());
        generator.writeEndObject();
    }
}
```

`StdSerializer<Money>` indicates that the serializer handles `Money`. The constructor calls `super(Money.class)` to provide the type represented by the serializer. Inside `serialize()`:

1. `writeStartObject(value)` begins the JSON object.
2. `writeStringField(...)` writes a string property.
3. `writeFieldName(...)` writes the next property name.
4. `writeNumber(...)` writes `BigDecimal` as a JSON number.
5. `writeEndObject()` closes the object.

Jackson handles escaping field names and strings according to JSON syntax. Avoid manually concatenating JSON strings with quotes or commas, as that easily produces malformed output when data contains special characters.

`SerializerProvider` is passed in so the serializer can ask Jackson to serialize child values under the active configuration. For instance, instead of deciding how to write a complex property manually, you can use:

```java
generator.writeFieldName("amount");
provider.defaultSerializeValue(value.amount(), generator);
```

This lets nested serialization use the appropriate serializer managed by Jackson. For a simple scalar like `BigDecimal`, calling `writeNumber()` directly is also clear.

## 3. Registering a serializer at the type level with @JsonSerialize

If every serialization of `Money` should use `MoneySerializer`, place `@JsonSerialize` on the type itself:

```java
import com.fasterxml.jackson.databind.annotation.JsonSerialize;

@JsonSerialize(using = MoneySerializer.class)
public record Money(BigDecimal amount, String currency) {
}
```

When `ObjectMapper` serializes a `Money` value, Jackson reads the annotation on the type and uses `MoneySerializer`.

Example:

```java
ObjectMapper mapper = new ObjectMapper();

Money money = new Money(new BigDecimal("125000.50"), "VND");
String json = mapper.writeValueAsString(money);

System.out.println(json);
```

The output looks like:

```json
{"currency":"VND","amount":125000.50}
```

Because the annotation is on `Money`, this serializer is used when `Money` is serialized as a root value or as a nested value, provided Jackson introspection sees that annotation and no more specific property-level configuration overrides it.

### 3.1. When should type-level be used?

Place the serializer on the class/record when the JSON representation is a shared convention for that type:

- `Money` must always be emitted in one standard structure.
- A value object has its own JSON representation, independent of the property holding it.
- All usages of a domain type require the same wire format.
- The type belongs to the application's source code and annotations can be added without introducing unwanted dependencies.

A type-level serializer avoids repeating the same annotation across many fields. However, it also has a broad blast radius: if the same type is used across multiple APIs that each require different formats, a type-level serializer may be too sweeping.

## 4. Registering a serializer at the property level

Sometimes the same Java type needs to be written differently depending on context. For instance, one DTO needs to write `BigDecimal total` as a string to preserve display formatting, while other `BigDecimal` fields across the application must remain JSON numbers.

Write a serializer for `BigDecimal`:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.ser.std.StdSerializer;

import java.io.IOException;
import java.math.BigDecimal;

public class BigDecimalAsStringSerializer extends StdSerializer<BigDecimal> {
    public BigDecimalAsStringSerializer() {
        super(BigDecimal.class);
    }

    @Override
    public void serialize(
            BigDecimal value,
            JsonGenerator generator,
            SerializerProvider provider
    ) throws IOException {
        generator.writeString(value.toPlainString());
    }
}
```

Attach the serializer to the specific property:

```java
import com.fasterxml.jackson.databind.annotation.JsonSerialize;
import java.math.BigDecimal;

public class Invoice {
    private BigDecimal subtotal;

    @JsonSerialize(using = BigDecimalAsStringSerializer.class)
    private BigDecimal total;

    public BigDecimal getSubtotal() {
        return subtotal;
    }

    public void setSubtotal(BigDecimal subtotal) {
        this.subtotal = subtotal;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
```

When serializing an `Invoice`, `total` is written as a JSON string, while `subtotal` is still written using the default `BigDecimal` serializer:

```json
{
  "subtotal": 1000.50,
  "total": "1250.75"
}
```

This is property-level scope: the serializer is attached only to `total`. Another `BigDecimal` property in another DTO or in the same class is not automatically affected.

### 4.1. Placing annotations on fields vs. getters

`@JsonSerialize` can be placed on a field or an accessor recognized by Jackson. For example:

```java
public class Invoice {
    private BigDecimal total;

    @JsonSerialize(using = BigDecimalAsStringSerializer.class)
    public BigDecimal getTotal() {
        return total;
    }
}
```

Jackson merges fields, getters, and setters into a logical property according to its introspection rules. Place annotations in a clear and consistent location across your project. Avoid placing conflicting serializers on both the field and the getter of the same property, because annotation merging can make the configuration confusing and hard to maintain.

Property-level annotations are especially useful on DTOs: they express the field's JSON contract directly without changing how the Java type is used elsewhere.

## 5. Distinguishing using and contentUsing

A common configuration mistake is putting `using` on a collection when the goal is only to change the serializer of each element.

- `using` specifies the serializer for **the entire property value**.
- `contentUsing` specifies the serializer for **the contents inside a container**, such as each element of a collection/array or each value of a map.

Suppose there is a list of `BigDecimal`:

```java
public class Invoice {
    @JsonSerialize(contentUsing = BigDecimalAsStringSerializer.class)
    private List<BigDecimal> lineAmounts;
}
```

Here, Jackson still uses the standard collection serializer to produce a JSON array, while each `BigDecimal` element is written using `BigDecimalAsStringSerializer`:

```json
{
  "lineAmounts": ["10.50", "20.00", "30.00"]
}
```

If you instead write:

```java
@JsonSerialize(using = CustomListSerializer.class)
private List<BigDecimal> lineAmounts;
```

then `CustomListSerializer` is responsible for serializing the entire `lineAmounts` property. That serializer must write the array structure and all elements itself. Jackson does not automatically apply the default collection serializer inside that custom serializer.

Comparison table:

| Annotation attribute | Scope | Usage example |
| --- | --- | --- |
| `using` | Entire property/value | Replace how a whole `List`, `Map`, DTO, or scalar is written |
| `contentUsing` | Collection/array elements or map values | Write each `BigDecimal` in `List<BigDecimal>` as a string |
| `keyUsing` | Map keys | Write `Currency` keys as currency code strings |

## 6. Customizing serializers for Map keys and values

JSON objects represent keys as string property names. If a Java map uses a key type other than `String`, Jackson needs an appropriate key serializer. `@JsonSerialize(keyUsing = ...)` lets you specify a serializer dedicated to keys.

Example exchange rate map with `Currency` keys and `BigDecimal` values:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.ser.std.StdSerializer;

import java.io.IOException;
import java.util.Currency;

public class CurrencyKeySerializer extends StdSerializer<Currency> {
    public CurrencyKeySerializer() {
        super(Currency.class);
    }

    @Override
    public void serialize(
            Currency value,
            JsonGenerator generator,
            SerializerProvider provider
    ) throws IOException {
        generator.writeFieldName(value.getCurrencyCode());
    }
}
```

Attach serializers for both keys and values:

```java
public class ExchangeRates {
    @JsonSerialize(
            keyUsing = CurrencyKeySerializer.class,
            contentUsing = BigDecimalAsStringSerializer.class
    )
    private Map<Currency, BigDecimal> rates;

    public Map<Currency, BigDecimal> getRates() {
        return rates;
    }

    public void setRates(Map<Currency, BigDecimal> rates) {
        this.rates = rates;
    }
}
```

The JSON output might be:

```json
{
  "rates": {
    "USD": "25450.00",
    "EUR": "27600.00"
  }
}
```

`keyUsing` writes the JSON object's key names; `contentUsing` writes each entry's value. The two serializers have different responsibilities: a key serializer uses `writeFieldName()`, whereas a value serializer writes a JSON value such as a string, number, object, or array.

## 7. Comparing type-level and property-level scopes

| Criterion | Type-level | Property-level |
| --- | --- | --- |
| Annotation location | On class/record | On field/getter/property |
| Scope | Serializations of values of that type | One specific property |
| Purpose | Shared JSON convention of the type | Exception for a specific DTO or API context |
| Example | Every `Money` has the same JSON structure | Only `Invoice.total` is written as a string |
| Impact on other usages | Can affect every place using the type | Does not automatically affect other properties of the same type |
| When appropriate | Type has a single uniform JSON representation | Same type needs different representations per field |

Practical rule: if the serializer describes the intrinsic representation of the type, consider placing it on the class. If the serializer describes the contract of a specific field, place it on the property.

## 8. Custom serializers can use SerializerProvider

Inside a serializer, you should not always write every nested value manually. `SerializerProvider` lets you ask Jackson to use the serializer matching the active configuration.

For example, a serializer for `ProductView` needs to write a JSON object while letting `price` be serialized according to Jackson's rules:

```java
public class ProductViewSerializer extends StdSerializer<ProductView> {
    public ProductViewSerializer() {
        super(ProductView.class);
    }

    @Override
    public void serialize(
            ProductView value,
            JsonGenerator generator,
            SerializerProvider provider
    ) throws IOException {
        generator.writeStartObject(value);
        generator.writeStringField("name", value.name());

        generator.writeFieldName("price");
        provider.defaultSerializeValue(value.price(), generator);

        generator.writeEndObject();
    }
}
```

`defaultSerializeValue()` asks the provider to choose the appropriate default serializer for the child value. If you want to apply a specific serializer to a child value, you can obtain it from the provider or invoke the provided serializer in a way that fits Jackson's lifecycle.

Avoid calling `provider.defaultSerializeValue(value, generator)` with the same `value` currently being handled by the serializer. That can cause Jackson to select the same serializer again, creating infinite recursion. In a custom serializer, write the structure directly or serialize child attributes—do not re-invoke itself on the same object.

## 9. Collection serializers: when do you need full control?

If a property's JSON requirement is a completely different structure from the default array, a serializer for the whole collection may be appropriate.

For instance, an application wants to write `List<String>` as a `|`-delimited string:

```java
public class TagsSerializer extends StdSerializer<List<String>> {
    public TagsSerializer() {
        super((Class<List<String>>) (Class<?>) List.class);
    }

    @Override
    public void serialize(
            List<String> value,
            JsonGenerator generator,
            SerializerProvider provider
    ) throws IOException {
        generator.writeString(String.join("|", value));
    }
}
```

Attach to the property:

```java
public class Article {
    @JsonSerialize(using = TagsSerializer.class)
    private List<String> tags;
}
```

Result:

```json
{
  "tags": "java|jackson|json"
}
```

In this example, `using` applies to the entire `List`, because the output is no longer a JSON array. If the goal is merely to transform each tag while keeping an array, use `contentUsing` rather than a whole-list serializer.

Note on generic types: Java type erasure means `List<String>` has no separate class literal. The example serializer above uses raw `List.class` as its representative type with a controlled cast. For complex collection serializers, you may need more careful generic type/contextualization handling or a dedicated serializer for an explicit container type.

## 10. Serializers for third-party types using Mix-ins

You cannot always modify a class to add annotations. For example, `Currency`, `LocalDate`, or a type from an external library is not part of your application's source code.

Jackson Mix-ins let you supply annotations for that type from a separate class:

```java
import com.fasterxml.jackson.databind.annotation.JsonSerialize;

@JsonSerialize(using = ExternalValueSerializer.class)
abstract class ExternalValueMixin {
}
```

Register the mix-in:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(ExternalValue.class, ExternalValueMixin.class);
```

Once registered, Jackson uses annotations from the mix-in when introspecting `ExternalValue`. This is useful when you want to apply a serializer to a third-party type without modifying the library or creating wrappers solely for serialization.

If only one property needs a different format, you can place `@JsonSerialize` directly on the DTO property instead of altering the representation of the entire third-party type via a mix-in.

## 11. @JsonSerialize only controls serialization

`@JsonSerialize` defines how a Java value is written as JSON. It does not automatically define how JSON is read back into a Java object.

For example, `BigDecimalAsStringSerializer` writes `BigDecimal` as a JSON string:

```json
{
  "total": "1250.75"
}
```

When deserializing into a `BigDecimal` property, Jackson may convert numeric strings into `BigDecimal` depending on coercion configuration and version, but you should never assume every custom serializer can be automatically reversed.

If the JSON output has a structure that does not match default deserialization, write a matching deserializer using `@JsonDeserialize(using = ...)` or design an appropriate DTO/wire model. Serializers and deserializers are two separate components:

- `@JsonSerialize(using = ...)`: Java -> JSON.
- `@JsonDeserialize(using = ...)`: JSON -> Java.

A serializer can write multiple properties, rename fields, combine multiple values, or change JSON types; Jackson cannot infer a general reverse rule from serializer code.

## 12. Handling null

Normally, when a property has a Java `null` value, Jackson uses the provider's configured null serializer rather than calling `serialize()` on the regular object-value serializer. Therefore, do not write logic inside `serialize()` expecting it to handle all null property cases.

If the API needs null represented according to a special convention, configure appropriate null handling on the mapper/property or use Jackson's corresponding null serializer mechanism. Also distinguish between:

- Property omitted due to an inclusion rule.
- Property written with JSON `null`.
- Property having a custom serializer for non-null values.

These are distinct behaviors. Verify actual output with `null`, empty values, and regular values whenever a serializer is part of a DTO.

## 13. How should a serializer be instantiated?

When an annotation references a serializer by class:

```java
@JsonSerialize(using = MoneySerializer.class)
```

Jackson needs to instantiate the serializer through its serializer/handler mechanism. The usual way is for the serializer to have a public no-argument constructor. Serializers should keep state immutable or avoid storing per-serialization data, because instances may be reused across many requests.

For example, do not store the value being serialized in a mutable field of the serializer:

```java
// Avoid: the serializer can be reused concurrently.
private String currentCurrency;
```

Use local variables inside `serialize()` to hold data for the current invocation. If a serializer requires dependencies or complex configuration, consider registering it via a module, `HandlerInstantiator`, or a framework-appropriate dependency injection integration rather than relying on simple annotation instantiation.

## 14. Difference between @JsonSerialize and registering a serializer with a Module

`@JsonSerialize` attaches a serializer close to the type or property. Jackson also lets you register serializers via `SimpleModule`:

```java
SimpleModule module = new SimpleModule();
module.addSerializer(Money.class, new MoneySerializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

The two approaches serve different needs:

| Approach | Scope | When appropriate |
| --- | --- | --- |
| `@JsonSerialize` on class | Annotated type | Type belongs to application source code and has one shared JSON rule |
| `@JsonSerialize` on property | Single property | Same Java type needs different output per DTO/context |
| `SimpleModule.addSerializer()` | Mappers registered with the module | Centralized configuration, third-party types, or keeping domain models free of annotation dependencies |
| Mix-in combined with `@JsonSerialize` | External type needing annotation metadata | Cannot edit original class but want to use annotation mechanics |

If the same type is configured through multiple mechanisms, make sure you understand the precedence order and how your specific mapper resolves serializers. Avoid unintended duplicate registrations; test with the exact `ObjectMapper` your application uses.

## 15. Common pitfalls

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Serializer is not called | Annotation placed on a member Jackson does not recognize or mapper lacks appropriate annotation introspector | Check visibility, field/getter, and mapper configuration |
| Entire collection written as an unexpected value | Using `using` on a collection when only wanting to change each element | Use `contentUsing` |
| Map key format unchanged | Only configuring `contentUsing` and forgetting key serializer | Use `keyUsing` |
| Serializer enters infinite recursion | Calling `defaultSerializeValue()` on the same object currently being serialized | Write structure/child values directly |
| A type changes format across multiple APIs unexpectedly | Placing serializer at type level when only one property should change | Move annotation down to property-level |
| JSON cannot be read back | Serializer produces a wire format incompatible with the default deserializer | Write a corresponding deserializer or adjust the contract |
| Serializer fails on null | Expecting regular value serializer to handle Java null | Configure null handling separately |
| Error instantiating serializer | Serializer constructor or dependencies incompatible with instantiation mechanism | Provide a no-arg constructor or register via module/handler |

When debugging, inspect the exact `ObjectMapper` being used, annotation placement, property types after introspection, and the serializer actually chosen. A manually constructed mapper in a unit test may not have the same modules or mix-ins as a framework-configured mapper.

## 16. Process for choosing registration scope

1. Identify the Java type whose output needs to change.
2. If every serialization of that type needs the same representation, put `@JsonSerialize(using = ...)` on the class.
3. If only one field/getter needs custom writing, put the annotation on the property.
4. If the property is a collection/array and only element serialization needs changing, use `contentUsing`.
5. If the property is a map and key/value serializers need changing, use `keyUsing` and/or `contentUsing`.
6. Write the serializer with `StdSerializer<T>` and emit JSON via `JsonGenerator`.
7. Use `SerializerProvider` to serialize child values using Jackson's configuration when appropriate.
8. If the original class cannot be edited, consider Mix-ins or registering the serializer through a module.
9. If the output must be read back under custom rules, design a matching deserializer.

## 17. Key takeaways

- `@JsonSerialize(using = MySerializer.class)` attaches a custom serializer to the annotated type or property.
- Type-level applies a shared convention to the type; property-level changes only a specific property.
- `StdSerializer<T>` declares the handled type and overrides `serialize(value, generator, provider)`.
- Use `JsonGenerator` to write JSON tokens; do not concatenate JSON strings manually.
- `using` applies to the entire property/container; `contentUsing` applies to elements or values inside a container; `keyUsing` applies to map keys.
- Use `SerializerProvider.defaultSerializeValue()` when you want Jackson to pick serializers for child values; avoid calling back into the object currently being serialized.
- `@JsonSerialize` only controls Java -> JSON; `@JsonDeserialize` is needed for custom reverse-reading rules.
- Serializers referenced by class should have an appropriate instantiation mechanism and must not hold mutable per-request state.
- For third-party types or centralized configuration, consider Mix-ins or `SimpleModule`.

When registering a serializer, choose the smallest scope that satisfies the JSON contract. Use type-level when a type has one unified representation; use property-level when only one field needs to differ; use `contentUsing` and `keyUsing` when controlling individual elements or keys/values of a container. Scoping properly keeps serializers reusable without unintentionally altering other properties across the application.
