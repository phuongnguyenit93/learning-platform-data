# When You Need a Custom Serializer Instead of Annotations

Jackson provides many annotations to control how a Java type is represented as JSON. You can rename fields, ignore properties, format dates and times, choose a representative value, or control null handling without writing extra serialization code. However, annotations can only describe rules that Jackson already supports or options that those annotations provide.

When the representation logic is more complex, requires creating a special JSON structure, must be computed from multiple properties, or needs to reuse the same rule for a data type in many places, a custom serializer may be more appropriate.

The decision should start from the JSON shape required by the contract:

- If you only need to rename, omit fields, or choose a built-in format, prefer annotations.
- If a type needs to be converted into a custom JSON shape or requires custom token-writing logic, consider a serializer.
- If a rule applies only to a single property, you can attach the serializer directly to that property.
- If every serialization of a type needs the same rule, register the serializer by type in a module.
- If you also need to read the JSON back, design a corresponding deserializer or creator; a serializer only handles writing.

## 1. Annotations are suitable for common representation rules

Jackson has many annotations to describe how properties are emitted as JSON:

| Need | Commonly used annotation |
|---|---|
| Rename a property | @JsonProperty |
| Ignore a property | @JsonIgnore |
| Ignore a group of properties | @JsonIgnoreProperties |
| Read-only or write-only | @JsonProperty(access = ...) |
| Format dates/times or numbers | @JsonFormat |
| Represent an object by a single value | @JsonValue |
| Skip null or empty values | @JsonInclude |
| Order properties | @JsonPropertyOrder |
| Add subtype information | @JsonTypeInfo and related annotations |

For example, if you only need to rename fields from camelCase to agreed-upon wire names, annotations are sufficient:

~~~java
public record UserResponse(
    @JsonProperty("user_id") Long userId,
    @JsonProperty("display_name") String displayName
) {}
~~~

If you need to format a date:

~~~java
public record EventResponse(
    @JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "yyyy-MM-dd")
    LocalDate eventDate
) {}
~~~

If a value object only needs to be written as a string:

~~~java
public record CustomerCode(String value) {
    @JsonValue
    public String value() {
        return value;
    }
}
~~~

These cases do not need a separate serializer. Annotations express intent directly and keep the code simple.

Do not write a custom serializer just to rename a property, ignore a field, or produce a format that `@JsonFormat` already supports. A custom-written serializer adds code that must be maintained and can accidentally change null behavior, data types, or metadata that Jackson already handles properly.

## 2. When annotations are no longer enough to express the rule

A custom serializer becomes useful when the representation is no longer a single option.

Some signs include:

- A Java object needs to be converted into a JSON structure significantly different from its default properties.
- Output is computed from multiple fields or needs to combine and normalize data before writing.
- Serialization rules are conditional on values, state, or context.
- A type used across multiple modules needs a consistent representation.
- Tokens need to be written in a specific order or structure using `JsonGenerator`.
- You need to support a third-party library type whose class cannot be modified to add annotations.
- You need precise control over how a special type or custom wire format is written.

For example, a `Money` object with `amount` and `currency`:

~~~java
public record Money(BigDecimal amount, String currency) {}
~~~

If the JSON needs this structure:

~~~json
{
  "amount": "1250.50",
  "currency": "VND",
  "display": "1.250,50 ₫"
}
~~~

then standard annotations cannot automatically compute `display` from `amount` and `currency` according to a specific locale rule. A serializer can perform that formatting.

However, if the JSON only needs `amount` and `currency` as two ordinary fields, Jackson can already serialize the record without a custom serializer. Write a serializer because there is a real representation requirement, not simply out of a desire to control every field manually.

## 3. Comparing annotations and custom serializers

| Criterion | Annotations | Custom serializer |
|---|---|---|
| Rename or ignore fields | Very suitable | Usually overly complex for this need |
| Standard built-in formatting | Prefer `@JsonFormat` and corresponding annotations | Use when rules exceed built-in configuration capabilities |
| Create a custom JSON shape | Limited by annotations | Can write objects, arrays, or scalars as desired |
| Compute from multiple fields | Inflexible | Suitable |
| Reuse for third-party library types | Possible via mix-ins in some cases | Register via module |
| Property-dependent rules | Property-level annotations are usually easy to understand | Can use a per-property serializer or `ContextualSerializer` |
| Maintainability | Less code, clear intent | Requires testing and maintaining custom logic |
| Reverse deserialization | Annotations can support both directions depending on the type | A serializer does not automatically provide a deserializer |

A practical rule: use annotations to configure behavior Jackson already knows; use a serializer when you must programmatically construct the JSON output.

## 4. What is a custom serializer?

A serializer is a component that takes a Java value and writes its JSON representation to a `JsonGenerator`.

In Jackson Databind, you can extend `StdSerializer<T>`. The type `T` is the Java type handled by the serializer.

Example serializer for `Money`:

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.ser.std.StdSerializer;

import java.io.IOException;

public final class MoneySerializer extends StdSerializer<Money> {

    public MoneySerializer() {
        super(Money.class);
    }

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeStringField("amount", value.amount().toPlainString());
        generator.writeStringField("currency", value.currency());
        generator.writeEndObject();
    }
}
~~~

This serializer writes `Money` as a JSON object with two fields. `amount` is written as a decimal string using `toPlainString()`, because the example contract wants to preserve the decimal representation as a string.

If the contract requires a JSON number, use `writeNumberField` or `writeNumber` with `BigDecimal` instead of `writeStringField`:

~~~java
generator.writeNumberField("amount", value.amount());
~~~

Do not arbitrarily turn a number into a string or vice versa. The JSON type is part of the contract, and consumers may rely on it.

`JsonGenerator` is responsible for writing braces, separators, string escaping, and JSON tokens. Do not concatenate JSON strings manually with `StringBuilder` inside a serializer.

## 5. Attaching a serializer with @JsonSerialize

If a custom serializer is dedicated to a specific type or usage site, you can attach it directly with `@JsonSerialize`.

~~~java
import com.fasterxml.jackson.databind.annotation.JsonSerialize;

@JsonSerialize(using = MoneySerializer.class)
public record Money(
    BigDecimal amount,
    String currency
) {}
~~~

Then use `ObjectMapper` normally:

~~~java
ObjectMapper mapper = new ObjectMapper();

Money money = new Money(new BigDecimal("1250.50"), "VND");

String json = mapper.writeValueAsString(money);
~~~

Jackson selects `MoneySerializer` when serializing `Money`.

Attaching at the type level means that everywhere `Money` is used through that mapper receives the representation defined on the class, unless another local configuration is applied.

You can attach a serializer at the property level when only one field needs a custom representation:

~~~java
public record InvoiceResponse(
    String invoiceId,

    @JsonSerialize(using = MaskedPhoneSerializer.class)
    String customerPhone
) {}
~~~

This example is appropriate when the type is `String` but only `customerPhone` needs to be masked. Do not register a serializer for `String` across the entire mapper just to mask phone numbers, because that would affect every string in the application.

## 6. Registering a serializer with SimpleModule

If you cannot modify the source class—such as a type from a third-party library—or want to centralize configuration at the application layer, register the serializer through a module.

~~~java
import com.fasterxml.jackson.databind.module.SimpleModule;
import com.fasterxml.jackson.databind.json.JsonMapper;

SimpleModule module = new SimpleModule();
module.addSerializer(Money.class, new MoneySerializer());

ObjectMapper mapper = JsonMapper.builder()
    .addModule(module)
    .build();
~~~

When the mapper serializes `Money`, the module provides the serializer for that type.

Module registration is useful when:

- The Java type belongs to a library and annotations cannot be added.
- You do not want to place Jackson annotations on domain models.
- The application needs to choose serialization behavior per integration.
- Multiple DTOs or services share a wire representation.
- You need to package related serializers into a configuration module.

Modules should be registered when building the `ObjectMapper`, before the mapper is shared and used. Do not mutate the module list on a mapper that is being used concurrently.

You can create multiple mappers or writers with different configurations if two integrations have different wire contracts. Name and scope them clearly so a global serializer does not accidentally alter another API.

## 7. Type-wide serializers and property-specific serializers

There are two common scopes:

A **type-wide serializer** applies to every value of that Java type in the mapper. It can be attached with `@JsonSerialize` on the class or registered through a module.

A **property-level serializer** applies only to a specific property. For example, one `String` field is masked while other `String` fields are still written verbatim.

A property-level serializer:

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.ser.std.StdSerializer;

import java.io.IOException;

public final class MaskedPhoneSerializer extends StdSerializer<String> {

    public MaskedPhoneSerializer() {
        super(String.class);
    }

    @Override
    public void serialize(
            String value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        String masked = value.length() <= 4
            ? "****"
            : "*".repeat(value.length() - 4) + value.substring(value.length() - 4);

        generator.writeString(masked);
    }
}
~~~

Usage:

~~~java
public record CustomerResponse(
    String name,

    @JsonSerialize(using = MaskedPhoneSerializer.class)
    String phone,

    String note
) {}
~~~

As a result, only `phone` is masked. `name` and `note` still use the default `String` serializer.

This is an example of property-specific logic. In a real system, define how to handle null strings, empty strings, Unicode characters, and phone numbers shorter than the masking rule. Do not use the same masking algorithm for every identifier format if the contract includes multiple kinds of data.

## 8. Using ContextualSerializer when rules depend on the property

Sometimes a serializer needs metadata about the property being serialized. For example, the same `Money` type may need to display two decimal places on one field and no decimal places on another.

You can use `ContextualSerializer` so Jackson provides the corresponding `BeanProperty`:

~~~java
public final class MoneySerializer
        extends StdSerializer<Money>
        implements ContextualSerializer {

    private final int scale;

    public MoneySerializer() {
        this(2);
    }

    private MoneySerializer(int scale) {
        super(Money.class);
        this.scale = scale;
    }

    @Override
    public JsonSerializer<?> createContextual(
            SerializerProvider provider,
            BeanProperty property) {

        if (property == null) {
            return this;
        }

        MoneyScale annotation =
            property.getAnnotation(MoneyScale.class);

        if (annotation == null) {
            return this;
        }

        return new MoneySerializer(annotation.value());
    }

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        BigDecimal amount = value.amount()
            .setScale(scale, RoundingMode.HALF_UP);

        generator.writeStartObject();
        generator.writeNumberField("amount", amount);
        generator.writeStringField("currency", value.currency());
        generator.writeEndObject();
    }
}
~~~

`MoneyScale` is an application-defined annotation, for example:

~~~java
@Target({ElementType.FIELD, ElementType.RECORD_COMPONENT, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
public @interface MoneyScale {
    int value();
}
~~~

Usage:

~~~java
public record InvoiceResponse(
    @MoneyScale(0) Money roundedTotal,
    @MoneyScale(2) Money exactTotal
) {}
~~~

This example illustrates how a serializer receives per-property metadata. When implementing it, import the corresponding reflection, Jackson, and `BigDecimal`/`RoundingMode` types. You also need to decide clearly whether rounding is a display rule or alters a business value; a serializer should only format output, not mutate the source object.

`ContextualSerializer` fits when a serializer has a shared processing core whose presentation depends on metadata on each property. If each property has completely different logic, separate per-property serializers may be easier to understand.

## 9. Serializers can produce objects, arrays, or scalars

A custom serializer is not limited to writing fields that mirror a Java class.

For example, `Money` can be written as a scalar string:

~~~java
@Override
public void serialize(
        Money value,
        JsonGenerator generator,
        SerializerProvider provider) throws IOException {

    generator.writeString(
        value.amount().toPlainString() + " " + value.currency()
    );
}
~~~

Output:

~~~json
"1250.50 VND"
~~~

Or written as an array if the wire contract requires a tuple:

~~~java
@Override
public void serialize(
        Money value,
        JsonGenerator generator,
        SerializerProvider provider) throws IOException {

    generator.writeStartArray();
    generator.writeNumber(value.amount());
    generator.writeString(value.currency());
    generator.writeEndArray();
}
~~~

Output:

~~~json
[1250.50, "VND"]
~~~

Object, string, and array forms can all represent `Money`, but they are three different JSON contracts. Choose the form consumers need and document it clearly in the API documentation.

If you only need to represent an object by a single stable scalar, `@JsonValue` can be simpler than a custom serializer. A serializer is more appropriate when multiple steps, calculations, or complex structures are needed.

## 10. Map key serializers are a separate case

A `Map` is serialized as a JSON object in which Java keys become JSON property names. A regular value serializer does not handle keys.

For example:

~~~java
Map<Currency, BigDecimal> balances;
~~~

If `Currency` is a custom type, you must define how to convert the key into a field name. Jackson provides key serializers:

~~~java
module.addKeySerializer(Currency.class, new CurrencyKeySerializer());
~~~

Or use `keyUsing` on the property annotation:

~~~java
@JsonSerialize(keyUsing = CurrencyKeySerializer.class)
Map<Currency, BigDecimal> balances;
~~~

Distinguish between:

- `using`: serializer for the property value.
- `contentUsing`: serializer for elements inside a collection or values of a container.
- `keyUsing`: serializer for `Map` keys.

If you only write a value serializer for `Currency` while a `Map` uses `Currency` as its key, that serializer will not automatically determine the JSON field names. This is a case that requires a role-specific serializer.

## 11. A serializer does not replace a deserializer

A custom serializer only specifies how to write a Java object as JSON. It does not automatically define how to read JSON back into a Java object.

For example, the `Money` serializer writes:

~~~json
{
  "amount": "1250.50",
  "currency": "VND"
}
~~~

To read it back, Jackson needs to know how to construct `Money` from this object. You can use a creator constructor:

~~~java
public record Money(
    BigDecimal amount,
    String currency
) {
    @JsonCreator
    public Money(
        @JsonProperty("amount") String amount,
        @JsonProperty("currency") String currency
    ) {
        this(new BigDecimal(amount), currency);
    }
}
~~~

Or write a `JsonDeserializer<Money>` if the input format is complex, needs to support multiple legacy forms, or has special validation rules.

When a serializer changes the shape from an object to a string or array, the default deserializer may not be able to read that form. If the application requires round-tripping, design both directions and test with real payloads.

If the output is only for one-way export, a deserializer is not strictly required. However, that should be understood as an export-only contract rather than a representation that can be automatically read back.

## 12. Handling null and empty values

Regular serializers handle non-null values. Jackson usually manages null through a separate null serializer, so you should not assume a custom serializer's `serialize()` method will be called with a `null` value.

If special null rules are needed, consider:

- `@JsonInclude` to omit null or empty values during serialization.
- `@JsonSerialize(nullsUsing = ...)` to specify a serializer for null on the appropriate property.
- Configuring a null serializer at the mapper/provider level when the policy applies broadly.
- `@JsonSetter` or a deserializer when the rule relates to reading.

If a serializer needs to influence whether a value is considered empty for `NON_EMPTY`, you can override `isEmpty(SerializerProvider, T)` in the serializer.

For example, a blank code can be considered empty:

~~~java
@Override
public boolean isEmpty(SerializerProvider provider, CustomerCode value) {
    return value == null || value.value() == null || value.value().isBlank();
}
~~~

Treating a value as empty only affects the corresponding inclusion policies; it does not automatically convert empty strings to null or mutate Java values.

Test null, empty string, empty collection, and empty object separately. These are distinct states in JSON and can carry different meanings in the contract.

## 13. Avoid calling ObjectMapper recursively inside a serializer

Inside a custom serializer, write tokens directly using `JsonGenerator`. Do not call `mapper.writeValueAsString(value)` on the very type being handled by the serializer, because that can invoke the serializer again and cause recursion.

Avoid:

~~~java
@Override
public void serialize(
        Money value,
        JsonGenerator generator,
        SerializerProvider provider) throws IOException {

    String json = mapper.writeValueAsString(value);
    generator.writeRawValue(json);
}
~~~

If the mapper uses this serializer for `Money`, `writeValueAsString(value)` calls `MoneySerializer` again, repeating endlessly.

Write directly instead:

~~~java
generator.writeStartObject();
generator.writeNumberField("amount", value.amount());
generator.writeStringField("currency", value.currency());
generator.writeEndObject();
~~~

If you want to delegate to the default serializer of a nested type or another property, use `provider.findValueSerializer(...)` or `provider.defaultSerializeValue(...)` with the appropriate type/value. Avoid calling back into the currently executing serializer for the same value.

Writing tokens directly also gives the serializer clear control over JSON types, nested structure, and write order.

## 14. Registering serializers at the right scope

There are three common ways to organize registration:

| Registration approach | Scope |
|---|---|
| `@JsonSerialize` on class | That type when serialized by an annotation-enabled mapper. |
| `@JsonSerialize` on property | Only the annotated property. |
| `SimpleModule.addSerializer(...)` | The registered type in mappers using the module. |

If domain models should not depend on Jackson, module registration can maintain cleaner boundaries. If a public DTO has one special property, a property-level annotation can be more readable and self-documenting.

For third-party library types, a module is the usual choice because the source class cannot be modified. Mix-ins can add annotations without modifying the original class, though a custom serializer still needs to be implemented if behavior goes beyond built-in annotations.

Do not register a global serializer for common types like `String`, `Integer`, or `BigDecimal` unless the entire application truly wants to change how that type is represented. An overly broad serializer can silently affect many APIs.

## 15. When should you use a converter instead of a serializer?

Jackson has `JsonSerializer` and `JsonDeserializer`, but also has the concept of a converter. A converter transforms one Java type into another, and then Jackson serializes the resulting type through its normal mechanism.

For example, a value object can be converted to a `String`:

~~~java
public final class CustomerCodeConverter
        extends StdConverter<CustomerCode, String> {

    @Override
    public String convert(CustomerCode value) {
        return value.value();
    }
}
~~~

Attach the converter:

~~~java
@JsonSerialize(converter = CustomerCodeConverter.class)
private CustomerCode customerCode;
~~~

A converter is suitable when the logic is mainly mapping from a source type to a target type already supported by Jackson. A serializer is suitable when you need direct control over token writing, object/array structure, or output metadata.

Some simple rules:

- Convert a value object to a `String`: consider `@JsonValue` or a converter.
- Format standard dates/times: consider `@JsonFormat`.
- Write a customized object composed of multiple computed fields: custom serializer.
- Write `Map` keys: key serializer.
- Write collection elements with custom rules: content serializer.

## 16. Testing custom serializers

A custom serializer should be tested against actual JSON output. Merely checking that `serialize` does not throw an exception is not enough.

For example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;
import org.junit.jupiter.api.Test;

class MoneySerializerTest {

    private final ObjectMapper mapper;

    MoneySerializerTest() {
        SimpleModule module = new SimpleModule();
        module.addSerializer(Money.class, new MoneySerializer());

        mapper = JsonMapper.builder()
            .addModule(module)
            .build();
    }

    @Test
    void writesMoneyAsExpectedObject() throws Exception {
        Money money = new Money(new BigDecimal("1250.50"), "VND");

        String json = mapper.writeValueAsString(money);
        JsonNode tree = mapper.readTree(json);

        assertEquals("1250.50", tree.path("amount").asText());
        assertEquals("VND", tree.path("currency").asText());
    }
}
~~~

If the serializer writes `amount` as a JSON number, check `isNumber()` and `decimalValue()` instead of `asText()` to ensure the correct wire type.

Include tests for:

- Normal and boundary values.
- Null and empty values.
- Decimal numbers, scale, and rounding.
- Locale/timezone if the serializer performs environment-dependent formatting.
- Property-level serializers and type-level serializers.
- Collections/maps containing the serialized type.
- Map keys if a key serializer exists.
- The corresponding deserializer if round-trip is needed.
- Ensuring JSON output contains no out-of-contract fields.

Avoid tests that only compare raw strings when object property ordering is not part of the contract. You can parse the JSON into a `JsonNode` and verify structure and value types. If ordering or canonical bytes are genuinely required, test that policy separately.

## 17. Decision checklist before writing a serializer

Before creating a new serializer class, answer:

1. Is the requirement merely renaming, ignoring fields, formatting dates/times, or choosing a scalar value?
2. Does Jackson already have an annotation or feature for that exact need?
3. Does the output need to be computed from multiple properties or change the JSON structure?
4. Does the rule apply to the entire type or just a single property?
5. Can the Java type be annotated, or does it belong to an external library?
6. Do you need to read the JSON back?
7. How are null, empty values, and formatting errors handled?
8. Do you need a separate serializer for `Map` keys or collection contents?
9. Can you use a converter instead of controlling `JsonGenerator` directly?
10. Are there tests proving the output matches the wire contract?

A good custom serializer has a clear scope, writes the right JSON types, and has tests for edge cases. If it only replaces one annotation with many lines of code, reconsider whether a serializer is actually needed.

## Conclusion

Annotations are the first choice for representation rules that Jackson already supports, such as renaming, ignoring fields, formatting dates/times, choosing a scalar value, or controlling inclusion. Custom serializers are suitable when you need a custom JSON shape, computation from multiple inputs, complex conditional writing, or reuse of a special wire rule.

Use `@JsonSerialize` to attach a serializer on a class or property, or register via `SimpleModule` when applying it to types you cannot modify or to a specific mapper. Write tokens with `JsonGenerator`, handle null through its dedicated mechanism, distinguish value serializers from key/content serializers, and design a deserializer if reverse reading is needed. Testing the output JSON against the contract helps prevent custom code from accidentally changing data types or losing information.
