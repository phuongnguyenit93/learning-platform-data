# When a Custom Deserializer Is Needed Instead of Default Type Conversion

Jackson can convert many JSON shapes to Java types without custom code. It handles objects, arrays, scalars, collections, enums, date/time when the appropriate module is registered, and many common numeric or string conversions automatically. For clear JSON contracts, using default databinding is usually the simplest and most maintainable approach.

However, real-world data sometimes has multiple representations for the same value, contains legacy system conversion rules, or needs to combine multiple JSON tokens to construct a value object. When such rules cannot be clearly expressed through Java types, annotations, or built-in coercion configuration, a **custom deserializer** is the right choice.

This article explains how to decide when a custom deserializer is needed, when to keep default conversion, how to write and register a deserializer in Jackson, along with issues around null, mapping errors, performance, and testing.

## 1. What Can Jackson's Default Type Conversion Already Do?

When calling:

```java
User user = mapper.readValue(json, User.class);
```

Jackson selects the deserializer matching the target type `User`, reads JSON tokens, and assigns values to properties. For standard structures, there is no need to read each token manually.

Example DTO:

```java
public class User {
    private String id;
    private String name;
    private int age;
    private boolean active;

    // Constructor, getters, and setters
}
```

JSON:

```json
{
  "id": "U-100",
  "name": "An",
  "age": 28,
  "active": true
}
```

Jackson can convert:

- A JSON string into `String`.
- A JSON integer into `int` if the value is within range.
- A JSON boolean into `boolean`.
- A JSON object into a nested POJO.
- A JSON array into a Java collection or array if the element type is specified.
- A JSON object into a `Map` if the target type is a map.

Collection example:

```java
List<User> users = mapper.readValue(
        json,
        new TypeReference<List<User>>() {}
);
```

With full generic type information provided, Jackson knows how to deserialize each element into `User`.

### 1.1. Default Conversion Does Not Mean Accepting Any Input

Jackson still checks JSON syntax, token types, and representability for the target type. For example, a non-numeric string can cause an error when assigned to `int`; a number outside the `int` range cannot be accurately stored in that type.

Some coercions can be enabled via configuration, such as converting numeric strings to numbers or converting floating-point tokens to integer types. Specific behavior depends on the Jackson version and coercion configuration.

Do not write a custom deserializer merely to repeat what databinding already supports. First, determine the actual JSON shape, the target Java type, and the current mapper configuration.

## 2. When Should You Keep Default Databinding?

Prefer default conversion when the JSON already has a structure matching the Java class and mapping rules are standard conventions.

Example:

```json
{
  "first_name": "An",
  "created_at": "2025-01-01T10:00:00Z"
}
```

If the issue is only that field names differ from Java property names, use `@JsonProperty` or a naming strategy:

```java
public class User {
    @JsonProperty("first_name")
    private String firstName;
}
```

If you need to read date/time strings in a supported format, use the Java Time module and `@JsonFormat` when appropriate:

```java
public class AuditRecord {
    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createdAt;
}
```

Some common needs have built-in declarative solutions:

| Need | Try First |
|---|---|
| Rename a JSON property | `@JsonProperty`, naming strategy |
| Accept both old and new field names | `@JsonAlias` |
| Date/time formatting | Java Time module, `@JsonFormat` |
| Ignore, reject, or convert null to empty | `@JsonSetter(nulls = ...)` |
| Immutable object receiving data via constructor | `@JsonCreator`, `@JsonProperty` |
| Unknown JSON fields | `@JsonAnySetter`, `JsonNode` |
| Select subtype by discriminator | `@JsonTypeInfo`, `@JsonSubTypes` |
| Convert a simple input type to a value object | `Converter` / `StdConverter` |
| Complex token conversion rules | Custom `JsonDeserializer` |

If a standard annotation or configuration already expresses the contract accurately, using it usually requires less code and integrates better with Jackson tooling.

## 3. Signs That a Custom Deserializer Is Needed

A custom deserializer is useful when the conversion rule belongs to the structure or semantics of the data, not just renaming fields.

### 3.1. One Java Type Accepts Multiple JSON Shapes

For example, a `Money` value object may arrive from an API in two forms:

```json
{
  "total": {
    "amount": 125.50,
    "currency": "VND"
  }
}
```

While a legacy system sends:

```json
{
  "total": "125.50 VND"
}
```

Both forms carry the same domain meaning: an amount and a currency. If you do not want to create two different DTOs for the same property, a deserializer can inspect the current token and read according to the matching shape.

### 3.2. A Value Is Built from Multiple Tokens or Multiple Fields

A target type may need to combine multiple parts of JSON:

```json
{
  "coordinates": {
    "latitude": 10.7769,
    "longitude": 106.7009
  }
}
```

If the domain type is an immutable `GeoPoint` and the constructor needs two parameters, `@JsonCreator` may already be sufficient. However, if the data has multiple input shapes, requires checking relationships between fields, or has custom normalization rules, a custom deserializer can make the logic clearer.

### 3.3. Legacy System-Specific Conversion Rules

For example, an old API sends booleans as `"Y"`, `"N"`, `"1"`, `"0"`. If only one property needs this rule, a dedicated converter or deserializer can be used instead of changing coercion globally across the mapper.

### 3.4. Validating Token Shape Before Creating the Object

Some properties strictly require a JSON integer, even though Jackson might allow numeric strings. If the contract requires a specific token type, a custom deserializer can reject immediately when the token does not match.

### 3.5. Normalizing Data Before the Object Is Created

For example, an identifier might have whitespace, legacy prefixes, or inconsistent casing. If normalization is a stable part of parsing that type, a deserializer/converter can bring the data into canonical form before constructing the object.

### 3.6. Instantiating a Library or Third-Party Type

If a class is not owned by the application and cannot have annotations or suitable constructors added, you can register a deserializer via a `Module` or use a mix-in to attach configuration.

## 4. When Is a Custom Deserializer Overkill?

Do not create a custom deserializer just for any of the following reasons:

- Renaming a JSON property.
- Ignoring unknown fields.
- Mapping a field to a constructor.
- Accepting field name aliases.
- Formatting date/time already supported by the Java Time module.
- Converting a simple string into a value object via a single transformation.
- Performing business validation after the object has been created.

A custom deserializer makes the application directly responsible for token traversal, coercion, errors, nulls, and compatibility. If the logic is just a one-line transformation, using a converter is usually easier to understand.

You should also not cram all domain validation into a deserializer. Deserialization should focus on converting the wire representation into a Java type. Rules such as "balance must not be negative for an active account" or "user must own the order" belong in the domain/service layer.

## 5. Comparing Options Before Writing a Deserializer

| Approach | Suitable Input | Where Logic Lives | When to Choose |
|---|---|---|---|
| Default databinding | JSON whose shape matches the DTO | Jackson | Most standard objects/collections |
| Annotations | Names, formats, creators, nulls, polymorphism | Class/property | Declarative rules |
| Coercion configuration | Adjust token conversion by logical type | Mapper/type config | Shared rules across many properties |
| Converter | One source type converted to one target type | Converter class | Relatively simple value transformations |
| Custom deserializer | Multiple token shapes, custom structures, complex parsing | `JsonDeserializer` | Need control over JSON reading process |
| Tree model then convert to DTO | Dynamic structures, discriminators, or varying branches | Integration layer | Schema is known only after reading part of the payload |

A useful rule of thumb: choose the narrowest solution that still expresses the contract completely. For an individual property, use property-level annotations; for shared rules across a group of types, consider mapper config; only switch to a custom deserializer when you need control over how tokens are read.

## 6. Example: Money Accepting an Object or a Legacy String

Suppose the domain has an immutable `Money` type:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public final class Money {
    private final BigDecimal amount;
    private final Currency currency;

    public Money(BigDecimal amount, Currency currency) {
        this.amount = Objects.requireNonNull(amount);
        this.currency = Objects.requireNonNull(currency);
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public Currency getCurrency() {
        return currency;
    }
}
```

The new contract sends an object:

```json
{
  "amount": 125.50,
  "currency": "VND"
}
```

The old contract sends a string:

```json
"125.50 VND"
```

We want both to be read into the same `Money`, while rejecting other tokens such as arrays or booleans.

### 6.1. Writing StdDeserializer

`StdDeserializer<T>` is a convenience base class for implementing `JsonDeserializer<T>`. Example:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;
import java.math.BigDecimal;
import java.util.Currency;

public final class MoneyDeserializer extends StdDeserializer<Money> {

    public MoneyDeserializer() {
        super(Money.class);
    }

    @Override
    public Money deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {
        JsonToken token = parser.currentToken();

        if (token == JsonToken.VALUE_STRING) {
            return parseCompactValue(parser.getText(), parser);
        }

        if (token == JsonToken.START_OBJECT) {
            return parseObject(parser);
        }

        return (Money) context.handleUnexpectedToken(Money.class, parser);
    }

    private Money parseObject(JsonParser parser) throws IOException {
        BigDecimal amount = null;
        Currency currency = null;

        while (parser.nextToken() != JsonToken.END_OBJECT) {
            if (parser.currentToken() == null) {
                throw JsonMappingException.from(
                        parser,
                        "JSON Money object has not ended"
                );
            }

            if (parser.currentToken() != JsonToken.FIELD_NAME) {
                throw JsonMappingException.from(
                        parser,
                        "Expected a field name in Money object"
                );
            }

            String fieldName = parser.currentName();
            JsonToken valueToken = parser.nextToken();

            if (valueToken == null) {
                throw JsonMappingException.from(
                        parser,
                        "Missing value for field " + fieldName
                );
            }

            if ("amount".equals(fieldName)) {
                amount = readAmount(parser);
            } else if ("currency".equals(fieldName)) {
                currency = readCurrency(parser);
            } else {
                parser.skipChildren();
                throw JsonMappingException.from(
                        parser,
                        "Unknown Money property: " + fieldName
                );
            }
        }

        if (amount == null) {
            throw JsonMappingException.from(parser, "Money is missing amount");
        }

        if (currency == null) {
            throw JsonMappingException.from(parser, "Money is missing currency");
        }

        return new Money(amount, currency);
    }

    private BigDecimal readAmount(JsonParser parser) throws IOException {
        JsonToken token = parser.currentToken();

        try {
            if (token == JsonToken.VALUE_NUMBER_INT
                    || token == JsonToken.VALUE_NUMBER_FLOAT) {
                return parser.getDecimalValue();
            }

            if (token == JsonToken.VALUE_STRING) {
                return new BigDecimal(parser.getText().trim());
            }
        } catch (NumberFormatException ex) {
            throw JsonMappingException.from(
                    parser,
                    "amount is not a valid decimal number",
                    ex
            );
        }

        throw JsonMappingException.from(
                parser,
                "amount must be a JSON number or numeric string"
        );
    }

    private Currency readCurrency(JsonParser parser) throws IOException {
        if (parser.currentToken() != JsonToken.VALUE_STRING) {
            throw JsonMappingException.from(
                    parser,
                    "currency must be a currency code string"
            );
        }

        try {
            return Currency.getInstance(parser.getText().trim());
        } catch (IllegalArgumentException ex) {
            throw JsonMappingException.from(
                    parser,
                    "currency is not a valid ISO 4217 code",
                    ex
            );
        }
    }

    private Money parseCompactValue(
            String text,
            JsonParser parser
    ) throws JsonMappingException {
        String[] parts = text.trim().split("\\s+", 2);

        if (parts.length != 2) {
            throw JsonMappingException.from(
                    parser,
                    "Money string must have the form '<amount> <currency>'"
            );
        }

        try {
            BigDecimal amount = new BigDecimal(parts[0]);
            Currency currency = Currency.getInstance(parts[1]);
            return new Money(amount, currency);
        } catch (NumberFormatException ex) {
            throw JsonMappingException.from(
                    parser,
                    "amount in Money string is invalid",
                    ex
            );
        } catch (IllegalArgumentException ex) {
            throw JsonMappingException.from(
                    parser,
                    "currency in Money string is invalid",
                    ex
            );
        }
    }
}
```

The deserializer checks the current token:

- `VALUE_STRING`: reads the legacy format.
- `START_OBJECT`: reads the two fields `amount` and `currency`.
- Any other token: reports an unexpected input type error.

For numbers inside the object, `parser.getDecimalValue()` reads the decimal token directly into `BigDecimal`, avoiding going through `double`. For currency, `Currency.getInstance()` validates the currency code against the ISO 4217 list supported by the JDK.

The example above chooses a policy of rejecting unknown fields in the Money object. If the contract needs forward compatibility, you can skip unknown fields with `skipChildren()` instead of throwing an error. Choose the policy explicitly and test it.

### 6.2. Registering a Deserializer Using SimpleModule

You can register the deserializer for `Money` on the mapper:

```java
SimpleModule moneyModule = new SimpleModule();
moneyModule.addDeserializer(Money.class, new MoneyDeserializer());

ObjectMapper mapper = JsonMapper.builder()
        .addModule(moneyModule)
        .build();
```

DTO:

```java
public class Invoice {
    private String id;
    private Money total;

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public Money getTotal() {
        return total;
    }

    public void setTotal(Money total) {
        this.total = total;
    }
}
```

Jackson uses the registered deserializer whenever it encounters a property of type `Money`, even when the property is nested deep inside another object.

### 6.3. Attaching a Deserializer to a Single Property

If only one property needs custom reading logic, you can use `@JsonDeserialize`:

```java
public class Invoice {
    @JsonDeserialize(using = MoneyDeserializer.class)
    private Money total;

    // Getter/setter
}
```

This approach limits the rule to that property. If everywhere `Money` is used must follow the same wire contract, registering via a module or annotating the type itself may be more appropriate.

Avoid registering both globally and at the property level at the same time without a clear reason; overlapping configuration makes it harder to tell which deserializer is actually selected.

## 7. Converter or Custom Deserializer?

If the input is always a JSON string and only needs a transformation from string to object, a converter can be simpler.

Example:

```java
public final class CurrencyCode {
    private final Currency value;

    public CurrencyCode(Currency value) {
        this.value = value;
    }

    public Currency getValue() {
        return value;
    }
}
```

Converter:

```java
import com.fasterxml.jackson.databind.util.StdConverter;

public final class CurrencyCodeConverter
        extends StdConverter<String, CurrencyCode> {

    @Override
    public CurrencyCode convert(String value) {
        return new CurrencyCode(Currency.getInstance(value.trim()));
    }
}
```

Attaching the converter:

```java
public class Payment {
    @JsonDeserialize(converter = CurrencyCodeConverter.class)
    private CurrencyCode currency;
}
```

A converter fits when Jackson can already read the input into a source type—here `String`—and the application only needs to convert that source type to the target type.

A custom deserializer is more suitable when you need to:

- Check whether the token is a string, object, array, or number.
- Read multiple fields in an object.
- Decide how to parse based on a discriminator.
- Control token ordering or presence.
- Produce errors tied to a specific JSON location.
- Support multiple different JSON representations for the same target type.

Do not use a custom parser for a simple scalar conversion if a converter is enough.

## 8. Other Ways to Solve the Problem Without a Custom Deserializer

Before implementing one, check the built-in mechanisms.

### 8.1. @JsonProperty and @JsonAlias for Field Names

If an old API uses `user_name` and the new API uses `username`:

```java
public class User {
    @JsonProperty("username")
    @JsonAlias("user_name")
    private String username;
}
```

Jackson accepts both names during deserialization, while using the primary name during serialization. There is no need to write a parser just to rename a field.

### 8.2. @JsonCreator for Immutable Objects

If the JSON already has clear fields but the class has no setters:

```java
public final class Coordinates {
    private final double latitude;
    private final double longitude;

    @JsonCreator
    public Coordinates(
            @JsonProperty("latitude") double latitude,
            @JsonProperty("longitude") double longitude
    ) {
        this.latitude = latitude;
        this.longitude = longitude;
    }
}
```

A creator is suitable when the data already has a structure corresponding to constructor parameters. Only consider a deserializer if you need to accept multiple shapes or combine complex rules.

### 8.3. @JsonFormat and the Java Time Module

If the input is a date/time with a known pattern:

```java
public class AuditRecord {
    @JsonFormat(pattern = "dd/MM/yyyy")
    private LocalDate createdOn;
}
```

With Jackson 2.x, you need to register `JavaTimeModule` for `java.time` types. Only write a deserializer if the format has special rules that a standard formatter cannot express, such as multiple coexisting legacy patterns or a timestamp unit that depends on another field.

### 8.4. @JsonSetter to Control Nulls

If the issue is only JSON null:

```java
public class Profile {
    private String nickname = "guest";

    @JsonSetter(nulls = Nulls.SKIP)
    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
```

There is no need for a custom deserializer just to preserve an initializer value when the input is null.

### 8.5. Coercion Configuration for General Rules

Jackson 2.12+ has a coercion API to control how a group of types handles input shapes. For example, if all integer properties must reject JSON strings:

```java
ObjectMapper mapper = JsonMapper.builder().build();

mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

This is a logical-type-scoped configuration. If only a single property has a custom contract, a property-level converter/deserializer usually has less impact.

## 9. Where to Place a Deserializer?

Jackson allows attaching a deserializer at multiple scopes. Choose the narrowest scope that satisfies the contract.

| Scope | Declaration | Effect |
|---|---|---|
| Java type | `@JsonDeserialize(using = ...)` on class | Everywhere that type is deserialized when the annotation applies |
| Property | Annotation on field/getter/setter/parameter | One specific property |
| Container content | `@JsonDeserialize(contentUsing = ...)` | Elements of collection/map/array |
| Mapper/module | `SimpleModule.addDeserializer(...)` | The registered type within the mapper |
| Third-party type | Mix-in or module | Add configuration without modifying the original class |

Example of a custom deserializer for collection elements:

```java
public class ImportBatch {
    @JsonDeserialize(contentUsing = MoneyDeserializer.class)
    private List<Money> amounts;

    // Getter/setter
}
```

If a deserializer is already registered globally for `Money.class`, there is no need to repeat `contentUsing`. Use a content deserializer when only this collection needs different rules.

## 10. Context-Aware Deserializers: ContextualDeserializer

Some types need to be read differently depending on the property. For example, an `Identifier` type used for both user IDs and invoice IDs, where each property has its own prefix or format. In that case, a single stateless deserializer may lack enough information.

Jackson supports `ContextualDeserializer`. It allows a deserializer to receive `BeanProperty` and create an instance configured for the current property.

Implementation skeleton:

```java
public final class IdentifierDeserializer
        extends StdDeserializer<Identifier>
        implements ContextualDeserializer {

    private final String requiredPrefix;

    public IdentifierDeserializer() {
        this(null);
    }

    private IdentifierDeserializer(String requiredPrefix) {
        super(Identifier.class);
        this.requiredPrefix = requiredPrefix;
    }

    @Override
    public JsonDeserializer<?> createContextual(
            DeserializationContext context,
            BeanProperty property
    ) throws JsonMappingException {
        if (property == null) {
            return this;
        }

        // Read property annotation or metadata
        // and return a configured deserializer.
        return new IdentifierDeserializer(requiredPrefix);
    }

    @Override
    public Identifier deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {
        String value = parser.getValueAsString();

        if (value == null) {
            return (Identifier) context.handleUnexpectedToken(
                    Identifier.class,
                    parser
            );
        }

        if (requiredPrefix != null && !value.startsWith(requiredPrefix)) {
            throw JsonMappingException.from(
                    parser,
                    "Identifier does not have the expected prefix"
            );
        }

        return new Identifier(value);
    }
}
```

This is a skeleton illustrating the contextualization lifecycle; a real application needs to provide an annotation or metadata to extract `requiredPrefix` from the property. You can define a custom annotation like `@IdentifierPrefix("USR-")`, read it via `property.getAnnotation(...)`, and create a new deserializer holding that configuration.

Importantly, do not store per-parse state in mutable fields of a shared deserializer. Jackson may reuse deserializers. A contextual instance should hold immutable configuration; data for a single record must live in local variables inside `deserialize()`.

## 11. Handling Null and Missing Properties

A custom deserializer is not always called when a JSON value is null. In standard databinding, Jackson typically handles null tokens through a null value provider and `getNullValue()`; `deserialize()` primarily handles non-null tokens.

Therefore, if the target type does not accept null, you can choose one of these approaches:

- Put `@JsonSetter(nulls = Nulls.FAIL)` on the property.
- Use Bean Validation such as `@NotNull` after deserialization.
- Override `getNullValue(DeserializationContext)` in the custom deserializer if the null rule belongs to the type itself.

A missing property is a different situation: the property's deserializer is not called because there is no corresponding token. If a field is required to be present, you need required-property/creator semantics or post-construction validation.

Do not treat `null` and missing as the same case. In partial update APIs, missing may mean keep unchanged; null may mean clear; a concrete value means replace.

## 12. Handling Unknown Fields in a Custom Deserializer

When Jackson deserializes a POJO automatically, `FAIL_ON_UNKNOWN_PROPERTIES` can determine how unrecognized fields are handled. However, when the application writes a custom deserializer and traverses tokens manually, the deserializer itself is responsible for the fields it encounters.

Example in the Money deserializer:

```java
if ("amount".equals(fieldName)) {
    amount = readAmount(parser);
} else if ("currency".equals(fieldName)) {
    currency = readCurrency(parser);
} else {
    parser.skipChildren();
    throw JsonMappingException.from(
            parser,
            "Unknown Money property: " + fieldName
    );
}
```

If you replace the throw block with a plain `skipChildren()`, unknown fields will be ignored regardless of normal unknown-property settings. This is an explicit decision of the custom deserializer.

Define one of these policies:

- Strict: reject unknown fields to detect producers sending the wrong schema.
- Tolerant: ignore unknown fields to support backward/forward-compatible extensions.
- Preserve: keep unknown fields in a `Map<String, JsonNode>` or tree for round-tripping.

Do not accidentally ignore unknown fields just because the parser needs to advance to the next token.

## 13. Reporting Errors Properly

A custom deserializer should throw mapping exceptions that carry information about the token and cause. Avoid returning null on invalid input or catching exceptions and ignoring them, because the error will surface later in the business layer.

Common exception types:

- `JsonMappingException`: JSON structure or value cannot be mapped to the target type.
- `MismatchedInputException`: token/input shape does not match the expected type.
- `InvalidFormatException`: value has an invalid format for the target type.
- `JsonParseException`: invalid JSON syntax at the parser layer.

Example:

```java
if (parser.currentToken() != JsonToken.VALUE_STRING) {
    return (Money) context.handleUnexpectedToken(Money.class, parser);
}
```

Or create a specific error:

```java
throw JsonMappingException.from(
        parser,
        "currency must be an ISO 4217 code string"
);
```

When an exception occurs during property binding, Jackson usually adds a path containing field names and positions in the object graph. This helps pinpoint that the error is at `invoice.total.currency` rather than only knowing the whole JSON is invalid.

Do not put sensitive raw payloads into exception messages. Messages should describe the field/token/constraint, and logs must comply with masking policies.

## 14. Deserializers with Generic Types and Collections

If a custom deserializer handles a generic type such as `Envelope<T>`, you must pay attention to `JavaType` and contextualization. You cannot assume the type parameter is resolved just by writing `Envelope.class`.

For standard collections, Jackson already has built-in deserializers and knows the element type from `List<User>`. There is no need to write a custom deserializer for a list just to loop over its elements.

If a generic wrapper has a custom structure, you can:

- Use `@JsonCreator` with full property types if the structure is already clear.
- Use `JsonNode` for the dynamic branch and then `treeToValue()` with a constructed `JavaType`.
- Implement `ContextualDeserializer` to obtain the contained type from the property.
- Use the standard deserializer of the child type via `DeserializationContext` instead of manually re-parsing every type.

When invoking another deserializer from inside a custom deserializer, avoid looking up the currently running deserializer itself, as that can cause infinite recursion. If you need to delegate, identify the concrete source/child type and use the contextual value deserializer API properly.

## 15. Performance and Reusability

Custom deserializers are cached and reused by Jackson across many reads. Therefore:

- Keep deserializers stateless or store only immutable configuration.
- Do not store `JsonParser`, the object being deserialized, or request data in fields.
- Do not create a new `ObjectMapper` inside each `deserialize()` call.
- Avoid serializing a node back to a string and re-parsing it if you can read tokens directly.
- Use the tree model when the structure is complex enough that a tree makes code clearer, while considering memory for large payloads.
- Use a streaming parser when only a few fields need to be read from a large object.
- Register modules before the mapper is shared across the application.

A well-written custom deserializer can be faster than multiple layers of manual conversion, while an overly complex one can increase allocations and maintenance cost. Measure on realistic payloads if performance is the main reason for customization.

## 16. Security When Reading Untrusted Data

A deserializer is code running on data sent by a producer. Do not treat input as valid merely because the parser can produce tokens.

Key principles:

- Limit request size, nesting depth, and token length using parser constraints appropriate to your Jackson version.
- Check token types before calling getters.
- Limit string lengths and element counts if the domain has limits.
- Do not instantiate classes by arbitrary names found in JSON.
- Do not perform database queries or HTTP side effects during parsing if they can be separated into a service.
- Do not let a JSON field control file paths, class names, or executable expressions.
- Handle duplicate fields explicitly if the contract requires it; strict duplicate detection can be enabled on the parser.
- Return controlled mapping errors and avoid leaking sensitive data.

In particular, a custom deserializer does not replace a subtype allowlist. If a payload has a polymorphic discriminator, configure subtype logic explicitly and do not enable broad class-name default typing for untrusted JSON.

## 17. Testing a Custom Deserializer

Do not test only a single valid input. A deserializer is the boundary of a wire contract, so it needs tests for token shapes and edge cases.

With `MoneyDeserializer`, you can use JUnit:

```java
class MoneyDeserializerTest {
    private final ObjectMapper mapper = createMapper();

    private ObjectMapper createMapper() {
        SimpleModule module = new SimpleModule();
        module.addDeserializer(Money.class, new MoneyDeserializer());

        return JsonMapper.builder()
                .addModule(module)
                .build();
    }

    @Test
    void shouldReadLegacyString() throws Exception {
        Invoice invoice = mapper.readValue(
                """
                {"total":"125.50 VND"}
                """,
                Invoice.class
        );

        assertEquals(
                new BigDecimal("125.50"),
                invoice.getTotal().getAmount()
        );
        assertEquals("VND", invoice.getTotal().getCurrency().getCurrencyCode());
    }

    @Test
    void shouldReadStructuredObject() throws Exception {
        Invoice invoice = mapper.readValue(
                """
                {
                  "total": {
                    "amount": 125.50,
                    "currency": "VND"
                  }
                }
                """,
                Invoice.class
        );

        assertEquals(
                new BigDecimal("125.50"),
                invoice.getTotal().getAmount()
        );
    }

    @Test
    void shouldRejectUnsupportedTokenShape() {
        assertThrows(
                JsonMappingException.class,
                () -> mapper.readValue(
                        """
                        {"total": true}
                        """,
                        Invoice.class
                )
        );
    }

    @Test
    void shouldRejectMissingCurrency() {
        assertThrows(
                JsonMappingException.class,
                () -> mapper.readValue(
                        """
                        {"total":{"amount":125.50}}
                        """,
                        Invoice.class
                )
        );
    }
}
```

These tests verify the two supported formats, that a boolean token is rejected, and that required fields cannot be omitted. You can add tests for invalid currency, malformed amount, unknown fields, null, and decimal numbers with many digits.

### 17.1. Testing Both Input and Output Contracts

A deserializer only controls the reading side. If `Money` is serialized into another format, you need to define a serializer or rely on the corresponding default serializer.

For example, the deserializer accepts both legacy strings and new objects, while the default serializer outputs an object according to the class properties. That can be intentional: accept multiple legacy versions on read while emitting only the new canonical format on write.

If you want custom output formatting, use `JsonSerializer` or `@JsonSerialize`; do not try to put write logic into a deserializer.

## 18. Common Implementation Mistakes

**Writing a deserializer to rename fields.** Using `@JsonProperty` or `@JsonAlias` is clearer.

**Manually parsing date/time formats that are already supported.** Register the Java Time module and use `@JsonFormat` if standard formatting meets the requirement.

**Not checking the token type.** Calling `getText()` or `getDecimalValue()` on an incompatible token can cause confusing errors. Check `currentToken()` first.

**Forgetting that null is handled separately.** Explicit JSON null usually goes through `getNullValue()` / the null provider and does not necessarily call `deserialize()`. Use `Nulls` or override null handling appropriately.

**Confusing missing with null.** An absent field does not invoke the deserializer; an explicit null is handled according to the null policy.

**Swallowing exceptions and returning null.** Invalid data turns into an object with missing values and causes errors elsewhere. Throw a contextual mapping exception.

**Creating a new ObjectMapper on every parse.** This wastes resources and can lose shared modules/configuration. Use the configured mapper.

**Storing request state in deserializer fields.** Jackson may reuse deserializers. Store only immutable configuration and use local variables per read.

**Accidentally ignoring unknown fields.** When traversing tokens manually, the deserializer must explicitly decide whether unknown fields are rejected, skipped, or preserved.

**Calling the deserializer recursively on itself.** Improper delegation can create infinite recursion. Specify the exact source or child type to delegate to.

**Using a deserializer to query persistence.** Reading JSON should convert data; services should resolve IDs, check permissions, and manage transactions.

## 19. Decision Process for Whether a Custom Deserializer Is Needed

When a property cannot be read as desired, follow this sequence:

1. **Inspect the actual JSON:** is the token a string, number, object, array, null, or is the field missing?
2. **Check the target Java type:** is generic type information lost or is the type mismatched?
3. **Check mapper configuration:** modules, date/time, coercion, naming, and null policy.
4. **Try standard annotations:** `@JsonProperty`, `@JsonAlias`, `@JsonFormat`, `@JsonCreator`, `@JsonSetter`.
5. **Consider a converter:** if you only need to transform one simple source type into a target type.
6. **Choose the tree model:** if the schema is known only after inspecting a discriminator or a JSON branch.
7. **Write a custom deserializer:** when you need control over token shapes, reading multiple fields, normalization, or custom structural validation.
8. **Choose registration scope:** property, class, content, or module; use the narrowest scope that satisfies the contract.
9. **Define null/unknown/error policies:** do not leave behavior to chance defaults.
10. **Test real data and edge cases:** valid input, invalid format, missing, null, wrong token types, and large payloads.

## 20. Conclusion

Jackson's default databinding should be the first choice when the JSON structure matches Java types and only standard mapping rules are needed. Annotations, modules, coercion configuration, creator constructors, and converters already address many requirements without manual parser control.

A custom deserializer fits when the same target type must accept multiple JSON shapes, when multiple tokens need to be combined, when custom parsing rules apply, or when strict token-type and error control is required. Keep deserializers stateless, handle null and unknown fields explicitly, throw contextual mapping exceptions, and keep business logic and persistence access in the appropriate layer. Choosing the right level of customization keeps the wire contract flexible while keeping the code testable and maintainable.

## References

- [Jackson Databind — JsonDeserializer API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/JsonDeserializer.html)
- [Jackson Databind — StdDeserializer API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/deser/std/StdDeserializer.html)
- [Jackson Databind — JsonDeserialize annotation](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/annotation/JsonDeserialize.html)
- [Jackson Databind — SimpleModule API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/module/SimpleModule.html)
- [Jackson Databind — ContextualDeserializer API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/deser/ContextualDeserializer.html)
- [Jackson Databind — StdConverter API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/util/StdConverter.html)
