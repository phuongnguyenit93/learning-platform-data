# Designing a Serializer for a Business Value Type

In Java applications, many data types represent business concepts with their own rules: money (`Money`), date ranges (`DateRange`), phone numbers (`PhoneNumber`), order codes, or coordinates. These types are often designed as value objects to protect invariants and provide meaningful behavior.

When serializing value objects to JSON, the Java structure is not always the JSON structure an API wants to expose. A `Money` type might be represented as an object containing an amount and a currency code, as a string `"125000.50 VND"`, or as another structure defined by the contract. When Jackson's default mapping does not satisfy the contract, you can write a custom serializer.

Jackson provides `JsonSerializer<T>` and the convenience base class `StdSerializer<T>` to define how a Java value is written as JSON. A serializer uses `JsonGenerator` to write tokens and `SerializerProvider` to access Databind serializers and services. The serializer is then attached using `@JsonSerialize` or registered through a module such as `SimpleModule`.

## 1. When is a custom serializer needed?

Suppose an application has a `Money` value object:

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }
}
~~~

This type carries two pieces of information: the amount and the currency. It can appear in multiple domain objects:

~~~java
public class InvoiceResponse {
    private String invoiceNo;
    private Money total;
    private Money tax;

    // Getters and setters.
}
~~~

Without custom configuration, Jackson can serialize `Money` based on the properties it discovers from the record or class. That may produce technically valid JSON that does not necessarily fit the API contract.

For example, the API might want:

~~~json
{
  "invoiceNo": "INV-2026-001",
  "total": {
    "amount": "125000.50",
    "currency": "VND"
  },
  "tax": {
    "amount": "10000.00",
    "currency": "VND"
  }
}
~~~

A custom serializer is useful when:

- JSON needs a different structure from the default Java properties.
- A value object needs a consistent representation across multiple DTOs.
- Formatting needs to be normalized, such as uppercase currency codes or contract-defined timestamps.
- Internal details of a value object need to be hidden from JSON.
- A value needs to be written as a scalar or a custom-structured object.
- Specialized serialization rules need to be applied that simple annotations cannot express.

Do not write a serializer solely to change a simple field name if `@JsonProperty` already solves it. Custom serializers introduce code that requires testing and maintenance; use them only when the representation contract genuinely needs custom logic.

## 2. Define the JSON contract before writing code

Before implementing a serializer, decide what the JSON should represent. The same `Money` can have multiple valid, non-equivalent forms.

### 2.1. Object form

~~~json
{
  "amount": "125000.50",
  "currency": "VND"
}
~~~

The advantage is clear field names that are easy to extend with metadata such as units or conversion sources. Consumers can inspect each field individually. This is a good choice for business APIs that need to describe both value and currency explicitly.

### 2.2. String form

~~~json
"125000.50 VND"
~~~

This form is concise and easy to display, but consumers must parse the string according to a specific format. Changing the separator, decimal convention, or currency code position can break the contract.

### 2.3. JSON number form

~~~json
{
  "amount": 125000.50,
  "currency": "VND"
}
~~~

JSON numbers are convenient for many clients, though some platforms such as JavaScript typically parse numbers into binary64 floating-point values. Financial values may lose precision on the consumer side. If cross-platform decimal precision must be preserved, representing `amount` as a decimal string is a safer option; if the contract requires a number, document the value range and precision.

In this article, the serializer uses an object with `amount` as a decimal string and `currency` as an ISO 4217 code. This is a contract choice for the example, not a mandatory rule of Jackson or every API.

## 3. Writing a serializer with StdSerializer

You can implement `JsonSerializer<Money>` directly in Jackson. In practice, `StdSerializer<Money>` is often more convenient because it provides the target type and foundational behavior out of the box.

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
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
        generator.writeStringField(
            "amount",
            value.amount().toPlainString()
        );
        generator.writeStringField(
            "currency",
            value.currency().getCurrencyCode()
        );
        generator.writeEndObject();
    }
}
~~~

Explanation:

- `extends StdSerializer<Money>` declares a serializer for the `Money` type.
- `super(Money.class)` supplies the Java type handled by the serializer.
- `serialize(...)` is invoked by Jackson when it needs to write a non-null `Money` value.
- `JsonGenerator` writes the JSON structure in token order.
- `SerializerProvider` holds the serialization context and registered serializers; this example does not need to call the provider directly yet.
- `toPlainString()` produces a decimal string without scientific notation, making the example contract easy to read.
- `Currency.getCurrencyCode()` returns currency codes such as `VND`, `USD`, or `EUR`.

With `BigDecimal`, avoid calling `doubleValue()` and writing a floating-point number if precision must be preserved. If the contract wants a JSON number instead of a string, you can change how `amount` is written to:

~~~java
generator.writeNumberField("amount", value.amount());
~~~

`JsonGenerator` automatically escapes strings and writes structurally valid tokens. Do not assemble JSON manually via string concatenation or `writeRaw()` for business data; doing so risks invalid JSON or missed escaping.

## 4. Attaching a serializer with @JsonSerialize

You can attach the serializer directly on the value object type:

~~~java
import com.fasterxml.jackson.databind.annotation.JsonSerialize;

@JsonSerialize(using = MoneySerializer.class)
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }
}
~~~

When Jackson encounters `Money`, the annotation specifies which serializer to use. This approach works well when `Money` is owned by the application and a single JSON representation is used everywhere.

You can also place the annotation on a property if only one attribute needs a custom serializer:

~~~java
public class InvoiceResponse {
    @JsonSerialize(using = MoneySerializer.class)
    private Money total;

    private Money internalCalculation;
}
~~~

In this example, `total` uses the custom serializer; `internalCalculation` still follows whatever serialization rule applies to `Money` elsewhere. Avoid creating multiple different representations for the same value object unless the contract has a clear reason.

## 5. Registering a serializer with SimpleModule

If you do not want to modify the `Money` class, or want to centralize serialization rules in Jackson configuration, register the serializer through a module:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;

SimpleModule moneyModule = new SimpleModule("MoneyModule");
moneyModule.addSerializer(Money.class, new MoneySerializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(moneyModule);
~~~

Once registered, properties of type `Money` are handled by `MoneySerializer` according to the module configuration.

You can use the `JsonMapper` builder:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(moneyModule)
    .build();
~~~

### 5.1. When to use annotations vs. modules?

| Criterion | `@JsonSerialize` | `SimpleModule` |
|---|---|---|
| Configuration location | On class or property | In mapper configuration |
| Need to edit source class? | Yes if placed on class; no if placed on a DTO property | No |
| Scope of effect | Annotated type or property | Mappers that register the module |
| Best suited for | Application-owned types with a single fixed rule | Third-party types or per-application/per-integration policies |
| Reusability | Annotation travels with the class/property | Module can be reused across multiple mappers |

Pick one clear source of configuration. If both a type-level annotation and a module register a serializer for the same type, test which serializer is actually selected in your project's configuration; avoid having multiple mechanisms define the same contract unintentionally.

### 5.2. Registering in Spring Boot

With Spring Boot, you can provide a `Module` bean so the framework-managed mapper registers it automatically:

~~~java
import com.fasterxml.jackson.databind.Module;
import com.fasterxml.jackson.databind.module.SimpleModule;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JacksonConfiguration {
    @Bean
    public Module moneyModule() {
        SimpleModule module = new SimpleModule("MoneyModule");
        module.addSerializer(Money.class, new MoneySerializer());
        return module;
    }
}
~~~

Spring Boot typically discovers `Module` beans and registers them with the auto-configured `ObjectMapper`. Exact integration details can depend on the Boot version and how the application customizes its mapper. Do not instantiate `new ObjectMapper()` inside a controller just to use a serializer, as that mapper may lack application-wide modules and policies.

## 6. Using SerializerProvider to serialize nested values

A business serializer may need to write additional values of other types. Instead of instantiating serializers manually or converting them to strings by hand, use `SerializerProvider` to delegate to Jackson:

~~~java
provider.defaultSerializeValue(value.someNestedValue(), generator);
~~~

This method uses the appropriate registered serializer for the nested value. If the value is null, the provider uses the default null serializer.

For example, a complex value object with an `effectiveAt` field:

~~~java
generator.writeFieldName("effectiveAt");
provider.defaultSerializeValue(value.effectiveAt(), generator);
~~~

If `effectiveAt` is an `Instant`, the mapper needs an appropriate Java Time module and formatting configuration. A custom serializer should not manually format every nested type with `toString()`, as that can bypass naming strategies, date formats, or specialized application serializers.

## 7. Handling null properly

Jackson normally does not call a value serializer's `serialize()` method for a null property. Writing null is handled by `SerializerProvider`'s null serializer and the property/container's null policy.

For example:

~~~java
public class InvoiceResponse {
    private Money total;
}
~~~

If `total == null`, Jackson normally writes `"total": null` under the default policy. If the application uses `@JsonInclude(Include.NON_NULL)`, the property may be omitted from the JSON.

You do not need to write `if (value == null)` inside `MoneySerializer.serialize()` for the normal flow, because the serializer is called with a non-null value. If your code manually writes a nested value that might be null, use:

~~~java
provider.defaultSerializeNull(generator);
~~~

or let `defaultSerializeValue()` handle null.

Null and a `Money` with a zero amount are two different cases:

~~~json
{
  "total": null
}
~~~

is different from:

~~~json
{
  "total": {
    "amount": "0.00",
    "currency": "VND"
  }
}
~~~

Do not turn null into zero inside a serializer unless the business contract explicitly specifies it. A serializer should represent values; whether something is absent, null, or zero must be decided in the domain and DTO layers.

## 8. Keeping serializers stateless and thread-safe

`ObjectMapper` is typically shared across many requests. Serializers registered in the mapper can also be called concurrently from multiple threads. Therefore, a serializer should be stateless: do not store data from previous serializations in mutable fields.

Avoid keeping a shared mutable `StringBuilder` in a serializer. When temporary variables are needed, create local variables inside `serialize()`:

~~~java
String amountText = value.amount().toPlainString();
generator.writeStringField("amount", amountText);
~~~

Do not store `JsonGenerator`, the object being serialized, or request context in serializer fields. If per-property or per-request information is needed, use the contextual mechanism or pass/configure the serializer in a thread-safe design.

## 9. Property-contextual serializers with ContextualSerializer

Some types need different formats depending on the property. For example, `Money` might be displayed as a string on one field and as an object on another, or its scale/unit might depend on an annotation. In such cases, a single fixed serializer may not be enough.

Jackson provides `ContextualSerializer`, allowing a serializer to inspect metadata on the property using it and return a properly configured instance.

Example custom annotation declaring the format:

~~~java
@Target({ElementType.FIELD, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
public @interface MoneyFormat {
    Style value() default Style.OBJECT;

    enum Style {
        OBJECT,
        STRING
    }
}
~~~

A contextual serializer can read the annotation from `BeanProperty` inside `createContextual(...)`, then return an instance configured with that style:

~~~java
public final class ContextualMoneySerializer
        extends StdSerializer<Money>
        implements ContextualSerializer {

    private final MoneyFormat.Style style;

    public ContextualMoneySerializer() {
        this(MoneyFormat.Style.OBJECT);
    }

    private ContextualMoneySerializer(MoneyFormat.Style style) {
        super(Money.class);
        this.style = style;
    }

    @Override
    public JsonSerializer<?> createContextual(
            SerializerProvider provider,
            BeanProperty property) {

        MoneyFormat annotation = property == null
            ? null
            : property.getAnnotation(MoneyFormat.class);

        MoneyFormat.Style selected = annotation == null
            ? MoneyFormat.Style.OBJECT
            : annotation.value();

        return new ContextualMoneySerializer(selected);
    }

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        if (style == MoneyFormat.Style.STRING) {
            generator.writeString(
                value.amount().toPlainString() + " "
                    + value.currency().getCurrencyCode()
            );
            return;
        }

        generator.writeStartObject();
        generator.writeStringField("amount", value.amount().toPlainString());
        generator.writeStringField(
            "currency",
            value.currency().getCurrencyCode()
        );
        generator.writeEndObject();
    }
}
~~~

This sketch requires the Jackson imports (`BeanProperty`, `JsonSerializer`, `ContextualSerializer`, `JsonGenerator`, `SerializerProvider`, `StdSerializer`) and Java annotation imports. You can then place `@MoneyFormat(MoneyFormat.Style.STRING)` on a property that requires string format.

Key points:

- `createContextual()` may be called when Jackson resolves the serializer for a property.
- Do not mutate a shared instance; return a new immutable instance holding the selected style.
- `property` can be null in some root contexts or when there is no specific property; always handle that case.
- If there is only one system-wide format, a contextual serializer is unnecessary; a plain `StdSerializer` is easier to maintain.

## 10. A serializer does not automatically provide a deserializer

A custom serializer only defines how Java is written to JSON. It does not define how JSON is read back into a value object.

If the API needs round-tripping for `Money`, you need a corresponding deserializer or a creator mechanism Jackson can use. Both can be registered in the module:

~~~java
SimpleModule moneyModule = new SimpleModule("MoneyModule");
moneyModule.addSerializer(Money.class, new MoneySerializer());
moneyModule.addDeserializer(Money.class, new MoneyDeserializer());
~~~

`MoneyDeserializer` must validate `amount` and `currency`, parse `BigDecimal`, and look up a valid currency code. If the JSON uses a string amount:

~~~java
BigDecimal amount = new BigDecimal(amountNode.textValue());
Currency currency = Currency.getInstance(currencyNode.textValue());
return new Money(amount, currency);
~~~

Do not assume serialization and deserialization are always automatically symmetric. Clearly define:

- Does JSON accept numeric amounts or only strings?
- Are whitespace or alternative separators allowed?
- Is the currency code case-sensitive?
- How are invalid currencies reported?
- Is scale preserved or normalized according to business rules?
- Is null accepted?

If the application only returns responses and never accepts `Money` from JSON, a standalone custom serializer may suffice. If the type is used in request DTOs, test the reading direction as well.

## 11. Enforcing invariants before serialization

Value objects should protect invariants upon construction. For instance, `Money` disallows null `amount` or `currency`. Rules such as maximum scale, rounding, and whether negative amounts are permitted belong in domain constructors/factories or business logic.

A serializer should not silently alter data:

~~~java
// Avoid arbitrarily rounding inside a serializer.
BigDecimal normalized = value.amount().setScale(2, RoundingMode.HALF_UP);
~~~

Rounding can change business values. If the contract requires two decimal places, clarify whether the domain stores a fixed scale or the serializer merely formats according to an agreed rule. If rounding is performed, it must have an explicit policy and dedicated tests.

If a value object is invalid, let the constructor/factory reject it before the serializer is ever called. If an invalid state can still arrive due to legacy code or reflection, the serializer can throw a mapping exception rather than emitting invalid JSON:

~~~java
if (value.amount() == null || value.currency() == null) {
    throw JsonMappingException.from(
        generator,
        "Money must contain amount and currency"
    );
}
~~~

With a record having a compact constructor and `Objects.requireNonNull`, this check is normally already enforced when the object is created.

## 12. Do not instantiate ObjectMapper inside a serializer

An anti-pattern is calling `new ObjectMapper()` inside `serialize()` to serialize a nested field:

~~~java
// Avoid this.
String nestedJson = new ObjectMapper().writeValueAsString(value.details());
generator.writeStringField("details", nestedJson);
~~~

Problems:

- Repeatedly creates new mappers, incurring overhead and bypassing application configuration.
- May miss modules, naming strategies, serializers, or date formats.
- Writes the nested JSON as a string containing JSON instead of a nested JSON object.
- Easily creates hard-to-control nested serialization loops.

Write the structure directly with the generator or delegate to the provider:

~~~java
generator.writeFieldName("details");
provider.defaultSerializeValue(value.details(), generator);
~~~

If a specific target type is needed, use the appropriate serializer resolved from the provider instead of creating a standalone mapper.

## 13. Respect naming, escaping, and JSON structure

A custom serializer actively determines JSON field names. The mapper's naming strategy does not automatically rename names written directly via `writeStringField()` or `writeFieldName()` inside a serializer.

For example, if a serializer writes `currency`, JSON uses `currency` verbatim, even if the mapper applies snake case to other bean properties. If the contract expects `currency_code`, write that exact name in the serializer or read the appropriate configuration metadata.

Always use typed APIs on `JsonGenerator`:

~~~java
generator.writeStringField("currency", currencyCode);
generator.writeNumberField("quantity", quantity);
generator.writeBooleanField("active", active);
generator.writeStartArray();
generator.writeEndArray();
~~~

These methods handle escaping and token structure. Do not concatenate JSON strings using manual braces, commas, or quotes. In particular, user-supplied names or values must be written via string APIs so special characters are properly escaped.

## 14. Handling collections and nested value objects

Jackson automatically looks up the serializer for each element in a collection. If `List<Money>` is written through Data Binding, the serializer registered for `Money` is used for the elements.

For example:

~~~java
public class CartResponse {
    private List<Money> lineTotals;

    public List<Money> getLineTotals() {
        return lineTotals;
    }

    public void setLineTotals(List<Money> lineTotals) {
        this.lineTotals = lineTotals;
    }
}
~~~

If an aggregate's serializer manually writes a child list, it can use:

~~~java
generator.writeArrayFieldStart("lineTotals");
for (Money item : value.lineTotals()) {
    provider.defaultSerializeValue(item, generator);
}
generator.writeEndArray();
~~~

This preserves serializer selection for `Money` according to the mapper configuration. If an element is null, `defaultSerializeValue()` uses the corresponding null serializer.

## 15. Testing custom serializers

A custom serializer should be tested through a realistically configured `ObjectMapper`, not only by invoking `serialize()` directly. That confirms Jackson selects the right serializer and the output has the right structure.

Example with JUnit 5:

~~~java
class MoneySerializerTest {
    private final ObjectMapper mapper;

    MoneySerializerTest() {
        SimpleModule module = new SimpleModule("MoneyModule");
        module.addSerializer(Money.class, new MoneySerializer());
        this.mapper = JsonMapper.builder()
            .addModule(module)
            .build();
    }

    @Test
    void writesAmountAndCurrencyAsStrings() throws Exception {
        Money money = new Money(
            new BigDecimal("125000.50"),
            Currency.getInstance("VND")
        );

        JsonNode json = mapper.readTree(mapper.writeValueAsString(money));

        assertEquals("125000.50", json.path("amount").asText());
        assertEquals("VND", json.path("currency").asText());
    }

    @Test
    void usesMoneySerializerInsideAnotherDto() throws Exception {
        InvoiceResponse invoice = new InvoiceResponse();
        invoice.setInvoiceNo("INV-2026-001");
        invoice.setTotal(new Money(
            new BigDecimal("125000.50"),
            Currency.getInstance("VND")
        ));

        JsonNode json = mapper.readTree(
            mapper.writeValueAsString(invoice)
        );

        assertEquals(
            "125000.50",
            json.path("total").path("amount").asText()
        );
        assertEquals("VND", json.path("total").path("currency").asText());
    }
}
~~~

The two tests confirm the serializer works at the root and when `Money` is a nested property inside a DTO. Comparing via `JsonNode` keeps tests focused on structure and values without depending on whitespace or field order.

Add cases for:

- Negative amounts if allowed by the domain (refunds/adjustments).
- Zero amounts.
- Amounts with different scales such as `1.0` and `1.00`.
- Valid and invalid currency codes in constructors/deserializers.
- Null `Money` properties and `@JsonInclude` policies.
- Lists containing `Money` and null elements.
- DTOs with multiple `Money` properties.
- Serializers registered through real Spring Boot/module setups.
- Ensuring output contains no internal fields of the value object.

If the serializer supports multiple formats via `ContextualSerializer`, test each annotation style as well as null property metadata.

## 16. Evaluating API contract impact

Changing a custom serializer can alter the JSON of every endpoint that uses that type. For example, changing `amount` from a JSON number to a JSON string:

~~~json
{"amount": 125000.50}
~~~

to:

~~~json
{"amount": "125000.50"}
~~~

This is a data-type change in the contract that can break older clients' parsing. Similarly, changing an object to a scalar or renaming fields can be a breaking change.

Before modifying a shared serializer:

- Identify all DTOs/endpoints using the value object.
- Check JSON clients and consumers.
- Determine whether API versioning or a property-level serializer is needed.
- Update OpenAPI/JSON Schema definitions if present.
- Write contract tests to catch unintended changes.
- Avoid mutating a singleton mapper per request to serve a single endpoint.

If only one endpoint has a different contract, a property-attached serializer or a separate DTO may be preferable to changing the global serializer for `Money`.

## 17. Common pitfalls

### Serializer written, but Jackson does not use it

The cause is usually placing the annotation on the wrong class/property or failing to register the module on the mapper actually in use. Test with the application's real mapper/HTTP converter.

### Writing JSON via string concatenation

String concatenation does not handle escaping and delimiters safely. Use `JsonGenerator` to write typed tokens.

### Converting BigDecimal to double

This can lose precision. Use `toPlainString()` if the contract uses strings, or `writeNumber(BigDecimal)` if the contract requires a JSON number.

### Rounding inside the serializer

A serializer should not silently alter business values. Scale and rounding belong to the domain or an explicitly defined contract.

### Creating a new ObjectMapper inside a serializer

A new mapper skips application modules and settings and can turn nested objects into JSON strings. Use the generator and provider.

### Serializer holding mutable state

A mapper may invoke a serializer concurrently across threads. Keep serializers stateless or create immutable contextual instances.

### Assuming a serializer also handles reading

A serializer only writes Java to JSON. If reading JSON into a value object is needed, provide an appropriate deserializer or creator.

### Forgetting null policies

Nulls are typically handled by a null serializer rather than passing through the value serializer's `serialize()`. Test null and zero/empty separately.

### Changing format without checking consumers

Changing a number to a string or an object to a scalar is a contract change. Evaluate compatibility before releasing.

## 18. Process for designing a value object serializer

1. Identify the business meaning and invariants of the value object.
2. Define the JSON contract: object, scalar, or string; field names, token types, null handling, and format.
3. Determine whether decimal precision, scale, timezone, or unit must be preserved.
4. Choose `StdSerializer<T>` and implement `serialize()` with `JsonGenerator`.
5. Use `SerializerProvider` for nested values to reuse Jackson configuration.
6. Attach with `@JsonSerialize` if the rule belongs to the type/property, or register via `SimpleModule` if it belongs to mapper configuration.
7. If format varies by property, consider `ContextualSerializer` with immutable instances.
8. Define deserialization separately if the application receives that type from JSON.
9. Test root, nested properties, collections, nulls, and boundary values.
10. Verify the serializer is used by the application's actual mapper/converter.
11. Assess impact on schemas and consumers before changing a contract.

## 19. Quick reference table

| Need | Approach |
|---|---|
| Customize how a Java type is written | `JsonSerializer<T>` or `StdSerializer<T>` |
| Write properly structured objects/arrays/scalars | `JsonGenerator` |
| Access Databind serializers and policies | `SerializerProvider` |
| Attach a serializer to a class/property | `@JsonSerialize(using = ...)` |
| Register a serializer without editing source class | `SimpleModule.addSerializer(...)` |
| Write nested values using mapper configuration | `provider.defaultSerializeValue(...)` |
| Property-dependent format | `ContextualSerializer` |
| Handle JSON null | Null serializer and appropriate `@JsonInclude`/null policy |
| Read JSON back into a value object | `JsonDeserializer<T>` or custom creator |
| Verify the contract | Test through the actual `ObjectMapper`/HTTP converter |

## 20. Conclusion

A custom serializer lets Jackson represent a business value type according to the exact JSON contract instead of relying on default Java structure. Start by deciding whether the JSON should be an object, a string, or a number; then implement `StdSerializer<T>` using `JsonGenerator`, use `SerializerProvider` for nested values, and register it via `@JsonSerialize` or `SimpleModule`.

Serializers should be stateless, should not instantiate mappers, should not round or mutate business values outside the contract, and must handle null according to an explicit policy. When format depends on individual properties, use a contextual serializer with immutable configuration. Finally, a serializer only handles writing; if round-tripping is required, design a dedicated deserializer and test JSON structure, data accuracy, consumers, and the application's actual mapper.
