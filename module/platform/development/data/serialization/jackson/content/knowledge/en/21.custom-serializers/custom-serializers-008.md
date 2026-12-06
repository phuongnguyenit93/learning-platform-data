# Creating a Serializer Contextual to Property Metadata

A Java type may appear on multiple properties yet require a different representation in each context. For instance, a `Money` value might be written as an object containing `amount` and `currency` in a detailed response, but written solely as a number in a report where currency is already defined at the parent level. A date might need different formats on two fields; a sensitive value might need to be masked in a public DTO while kept intact in an internal record.

If you write a serializer based solely on the Java type, all properties of that type usually receive the same representation. To vary behavior according to the property being serialized, Jackson provides the **ContextualSerializer** interface. A serializer implementing this interface can inspect property metadata via `BeanProperty` inside `createContextual()`, then return a serializer configured specifically for that property.

This mechanism lets you reuse type-level serialization logic while preserving per-field differences. The key requirement is that contextual configuration must produce an immutable serializer instance; never mutate shared serializer state while processing individual properties.

## 1. Why does a serializer need property context?

Suppose an application has a `Money` type:

~~~java
public record Money(BigDecimal amount, String currency) {}
~~~

The same `Money` type is used in multiple places:

~~~java
public class InvoiceResponse {
    private Money subtotal;
    private Money tax;
    private Money total;
}
~~~

An API might require:

- `subtotal` written as an object so consumers know both the amount and currency unit.
- `tax` written as a number because currency is already fixed at the invoice level.
- `total` written as a string formatted for screen display.

If the serializer only receives `Money`, it does not know whether the current value belongs to `subtotal`, `tax`, or `total`. It only sees `amount` and `currency`.

You could write three separate wrapper types, but that bloats the domain model and duplicates logic. A contextual serializer solves this by receiving property metadata before serializing the value.

~~~text
                 Java Type: Money
                       |
                Shared Serializer
                       |
             createContextual(...)
                       |
          +------------+------------+
          |            |            |
       subtotal       tax          total
          |            |            |
       config A     config B     config C
          |            |            |
        object       number       string
~~~

Context here refers to property metadata in Jackson's model, not the entire HTTP request, user session, or runtime business state. If serialization needs to vary per user or request context, a different explicit design is needed; do not store request state inside a shared serializer.

## 2. What is ContextualSerializer?

`ContextualSerializer` belongs to package `com.fasterxml.jackson.databind.ser`. This interface defines `createContextual()`:

~~~java
public interface ContextualSerializer {
    JsonSerializer<?> createContextual(
        SerializerProvider provider,
        BeanProperty property
    ) throws JsonMappingException;
}
~~~

Jackson invokes this method when preparing a serializer for a specific location in the object graph. The serializer can:

- Read the property's name and type.
- Read annotations on the field or getter.
- Read metadata associated with the property.
- Choose the appropriate format or writing rule.
- Return `this` if no change is required.
- Return a new serializer instance carrying its own configuration.

Two key parameters:

| Parameter | Role |
|---|---|
| `SerializerProvider` | Provides serialization context, configuration, and Jackson utilities |
| `BeanProperty` | Describes the property the serializer is serving, which may be a field or getter on a bean |

`BeanProperty` offers several useful methods:

| Method | Information |
|---|---|
| `getName()` | Property name in Jackson's model |
| `getType()` | `JavaType` of the property |
| `getMember()` | Java member representing the property, if any |
| `getAnnotation(Class)` | Annotation directly associated with the property |
| `getContextAnnotation(Class)` | Annotation from the enclosing context, if any |

Not every contextualization call has a concrete `BeanProperty`. When the serializer is used for a root value, `property` can be `null`. Your code must handle this case with a default configuration.

### 2.1. createContextual() configures the serializer before writing values

The processing flow can be visualized as:

1. Jackson determines the property's type.
2. Jackson looks up a serializer for that type.
3. If the serializer implements `ContextualSerializer`, Jackson calls `createContextual()` with the appropriate `BeanProperty`.
4. The serializer returns the configured instance.
5. Jackson calls `serialize(value, generator, provider)` on that instance.

`createContextual()` is not the place to write JSON tokens. Writing JSON stays inside `serialize()`. Use `createContextual()` to read metadata and prepare configuration; use `serialize()` to write values.

### 2.2. Contextualization does not mean creating a serializer per object instance

Jackson can cache and reuse serializers. Contextualization configures a serializer for a property site—it does not mean a new serializer must be created every time an object is serialized.

Do not rely on how many times `createContextual()` is called. Write the method so it remains safe if Jackson invokes it multiple times and reuses the returned serializer.

## 3. Distinguishing regular serializers and contextual serializers

A regular serializer only needs to implement `serialize()`:

~~~java
public class MoneySerializer extends JsonSerializer<Money> {

    @Override
    public void serialize(
        Money value,
        JsonGenerator generator,
        SerializerProvider provider
    ) throws IOException {
        generator.writeNumber(value.amount());
    }
}
~~~

This serializer writes every `Money` as a number. It does not know which property is being processed and has nowhere to receive per-field configuration.

A contextual serializer adds `createContextual()`:

~~~java
public class MoneySerializer
        extends JsonSerializer<Money>
        implements ContextualSerializer {

    @Override
    public JsonSerializer<?> createContextual(
        SerializerProvider provider,
        BeanProperty property
    ) throws JsonMappingException {
        // Read property configuration and return the appropriate serializer.
        return this;
    }

    @Override
    public void serialize(
        Money value,
        JsonGenerator generator,
        SerializerProvider provider
    ) throws IOException {
        // Write the value according to the received configuration.
    }
}
~~~

In the skeleton above, returning `this` is only valid if the serializer needs no differing configuration. When per-property scale, shape, or policy is needed, return a new instance holding that configuration.

## 4. Creating an annotation to declare per-property format

A clean approach is creating a dedicated annotation for `Money` serialization rules.

~~~java
import java.lang.annotation.Retention;
import java.lang.annotation.Target;
import java.math.RoundingMode;

import static java.lang.annotation.ElementType.FIELD;
import static java.lang.annotation.ElementType.METHOD;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Target({FIELD, METHOD})
@Retention(RUNTIME)
public @interface MoneyOutput {

    Shape shape() default Shape.OBJECT;

    int scale() default 2;

    RoundingMode rounding() default RoundingMode.HALF_UP;

    enum Shape {
        OBJECT,
        NUMBER
    }
}
~~~

The annotation lets each property declare:

- `OBJECT`: write both `amount` and `currency`.
- `NUMBER`: write only `amount` as a JSON number.
- `scale`: number of decimal places.
- `rounding`: `BigDecimal` rounding rule.

Example DTO:

~~~java
public class InvoiceResponse {

    @MoneyOutput(shape = MoneyOutput.Shape.OBJECT, scale = 2)
    private Money subtotal;

    @MoneyOutput(
        shape = MoneyOutput.Shape.NUMBER,
        scale = 0,
        rounding = RoundingMode.HALF_UP
    )
    private Money tax;

    public Money getSubtotal() {
        return subtotal;
    }

    public Money getTax() {
        return tax;
    }
}
~~~

The annotation is on the field. If Jackson's model discovers the property via the getter, place the annotation on the accessor being used or check the class's annotation merging rules. What matters is that the `BeanProperty` passed to the serializer can see the annotation to be read.

There is no need to put these serialization options onto the `Money` class itself. `Money` remains a value object representing an amount and currency; JSON output formatting belongs to each DTO/property contract.

## 5. Implementing a contextual serializer for Money

The serializer below receives configuration from `MoneyOutput` inside `createContextual()`, then keeps that configuration in `final` fields.

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.BeanProperty;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.ser.ContextualSerializer;
import com.fasterxml.jackson.databind.ser.std.StdSerializer;

import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class MoneySerializer
        extends StdSerializer<Money>
        implements ContextualSerializer {

    private final MoneyOutput.Shape shape;
    private final int scale;
    private final RoundingMode rounding;

    public MoneySerializer() {
        this(
            MoneyOutput.Shape.OBJECT,
            2,
            RoundingMode.HALF_UP
        );
    }

    private MoneySerializer(
        MoneyOutput.Shape shape,
        int scale,
        RoundingMode rounding
    ) {
        super(Money.class);
        this.shape = shape;
        this.scale = scale;
        this.rounding = rounding;
    }

    @Override
    public JsonSerializer<?> createContextual(
        SerializerProvider provider,
        BeanProperty property
    ) throws JsonMappingException {

        if (property == null) {
            return this;
        }

        MoneyOutput config = property.getAnnotation(MoneyOutput.class);

        if (config == null) {
            return this;
        }

        if (config.scale() < 0) {
            throw JsonMappingException.from(
                provider,
                "Money scale cannot be negative for property: "
                    + property.getName()
            );
        }

        return new MoneySerializer(
            config.shape(),
            config.scale(),
            config.rounding()
        );
    }

    @Override
    public void serialize(
        Money value,
        JsonGenerator generator,
        SerializerProvider provider
    ) throws IOException {

        BigDecimal amount = value.amount().setScale(scale, rounding);

        if (shape == MoneyOutput.Shape.NUMBER) {
            generator.writeNumber(amount);
            return;
        }

        generator.writeStartObject();
        generator.writeNumberField("amount", amount);
        generator.writeStringField("currency", value.currency());
        generator.writeEndObject();
    }
}
~~~

There are three key points in this implementation:

1. The no-argument constructor supplies a default configuration so Jackson can instantiate the serializer.
2. `createContextual()` reads `MoneyOutput` from `BeanProperty` and creates a new instance holding `shape`, `scale`, and `rounding`.
3. `serialize()` only reads immutable configuration and writes tokens with `JsonGenerator`.

The serializer never modifies configuration fields after construction. As a result, the serializer for `subtotal` cannot accidentally alter the configuration of the serializer for `tax`.

The example assumes `Money` already ensures `amount` and `currency` are non-null via constructor or domain validation. If the type permits nulls, define an explicit null policy before serializing; do not let `NullPointerException` become your contract handling.

## 6. Registering the serializer with ObjectMapper

There are two common ways for Jackson to use the serializer.

### 6.1. Registering the serializer via a module

If every `Money` property should go through this serializer, register it with `SimpleModule`:

~~~java
SimpleModule moneyModule = new SimpleModule("money-module");
moneyModule.addSerializer(Money.class, new MoneySerializer());

ObjectMapper mapper = JsonMapper.builder()
    .addModule(moneyModule)
    .build();
~~~

Jackson looks up `MoneySerializer` for `Money`. When the serializer is used on a property, contextualization allows it to read that property's `MoneyOutput` annotation.

This approach fits when you want one shared serializer for `Money` while letting each DTO decide its output format.

### 6.2. Specifying the serializer on a property

If you do not want global registration, you can specify the serializer directly:

~~~java
public class InvoiceResponse {

    @JsonSerialize(using = MoneySerializer.class)
    @MoneyOutput(shape = MoneyOutput.Shape.OBJECT, scale = 2)
    private Money subtotal;

    @JsonSerialize(using = MoneySerializer.class)
    @MoneyOutput(shape = MoneyOutput.Shape.NUMBER, scale = 0)
    private Money tax;
}
~~~

Jackson instantiates the specified serializer for the property and contextualizes it with the corresponding metadata.

This approach fits when only certain properties need special logic. If you use both module registration and `@JsonSerialize(using = ...)`, make sure you know which serializer wins under annotations and active configuration; normally you do not need to declare both for the same property.

### 6.3. Comparing the two registration approaches

| Approach | Scope | Where it fits |
|---|---|---|
| `SimpleModule.addSerializer()` | `Money` type in the mapper | One shared implementation, multiple properties configured differently |
| `@JsonSerialize(using = ...)` | Annotated properties | Only a few fields need custom serialization |
| Jackson's default serializer | Remaining types | No special logic needed |

You can combine a module with custom configuration annotations such as `MoneyOutput`. The module selects the serializer for the type; the annotation supplies per-property parameters.

## 7. Different serialization results per property

With `InvoiceResponse` having `subtotal` and `tax` as in the example, suppose:

~~~java
InvoiceResponse invoice = new InvoiceResponse(
    new Money(new BigDecimal("125.5"), "VND"),
    new Money(new BigDecimal("10.4"), "VND")
);
~~~

The serializer for `subtotal` uses `OBJECT` and scale 2. The serializer for `tax` uses `NUMBER` and scale 0.

Resulting JSON:

~~~json
{
  "subtotal": {
    "amount": 125.50,
    "currency": "VND"
  },
  "tax": 10
}
~~~

The same `Money` class gets a distinct representation for each property.

Note that `tax` only outputs a number, so currency is no longer inside that value itself. That representation only makes sense when currency is already clearly defined at the invoice level or in the surrounding contract. If consumers need currency independently, use `OBJECT` or another structure carrying complete information.

## 8. Using BeanProperty to read various kinds of metadata

A contextual serializer is not restricted to reading custom-built annotations. It can inspect property information to choose behavior.

For example:

~~~java
@Override
public JsonSerializer<?> createContextual(
    SerializerProvider provider,
    BeanProperty property
) throws JsonMappingException {

    if (property == null) {
        return this;
    }

    String propertyName = property.getName();
    JavaType propertyType = property.getType();

    // Can read annotations or rely on published metadata.
    // Return a serializer tailored to this property.
    return this;
}
~~~

Common applications:

- Reading custom formatting annotations.
- Choosing representation based on the property's generic type.
- Checking whether the property belongs to a specific DTO group.
- Reading the property name to include in error messages.
- Combining field/getter metadata with serializer configuration.

Avoid relying on property names as implicit rules if you can declare explicit annotations. For instance, logic like "if field name is `total`, write a number" breaks easily when a property is renamed. Annotations state intent directly and are easier to review.

## 9. @JsonFormat and built-in annotations

Before writing a custom annotation, check whether Jackson already has an annotation that fits your need.

`@JsonFormat` is commonly supported by standard serializers to adjust shape or format, such as dates/times, numbers, or certain container types.

For example:

~~~java
public class Report {
    @JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "yyyy-MM-dd")
    private LocalDate reportDate;
}
~~~

If you only need to change date formatting, there is no need to write a new `ContextualSerializer`. The `LocalDate` serializer in the Java Time module can read per-property format configuration.

Use `ContextualSerializer` when:

- The rule is not supported by standard annotations.
- You need to read custom business annotations.
- You need to choose different JSON structures for the same Java type.
- You need to combine multiple pieces of metadata to build a configured serializer.

Avoid duplicating formatting features Jackson already provides, because custom code increases what must be tested and maintained.

## 10. Annotations on fields, getters, and MixIns

`BeanProperty` represents a property according to how Jackson introspects the class, not necessarily a single Java field.

A property may be described by:

- Field.
- Getter.
- Setter.
- Constructor parameter.
- Record component in supported Java/Jackson versions.

If an annotation is placed on the field while Jackson uses the getter, annotation visibility depends on annotation merging and visibility configuration.

For example:

~~~java
public class InvoiceResponse {

    private Money total;

    @MoneyOutput(shape = MoneyOutput.Shape.NUMBER, scale = 0)
    public Money getTotal() {
        return total;
    }
}
~~~

You can place the annotation directly on the getter Jackson uses for serialization.

If the source class cannot be modified, a Jackson MixIn can add annotations to a property or type:

~~~java
abstract class InvoiceResponseMixIn {

    @JsonSerialize(using = MoneySerializer.class)
    @MoneyOutput(shape = MoneyOutput.Shape.NUMBER, scale = 0)
    abstract Money getTotal();
}
~~~

Register the MixIn:

~~~java
mapper.addMixIn(InvoiceResponse.class, InvoiceResponseMixIn.class);
~~~

MixIns are useful when integrating third-party libraries or keeping domain models independent of Jackson annotations. Verify in tests that `BeanProperty` receives the expected annotation from the MixIn in your real mapper configuration.

## 11. Contextual serializers for collections and Maps

A property may contain multiple values of the same type:

~~~java
public class InvoiceResponse {
    private List<Money> lineAmounts;
}
~~~

If collection elements need a custom serializer, you can use `contentUsing`:

~~~java
public class InvoiceResponse {

    @JsonSerialize(contentUsing = MoneySerializer.class)
    @MoneyOutput(shape = MoneyOutput.Shape.NUMBER, scale = 2)
    private List<Money> lineAmounts;
}
~~~

A contextual element serializer can receive metadata of the property holding the collection. Thus, an annotation on the collection property can serve as shared configuration for its elements, depending on how serializers are contextualized in that structure. Verify the exact behavior with tests on your project's Jackson version.

Related annotations:

| `@JsonSerialize` attribute | Purpose |
|---|---|
| `using` | Serializer for the property itself |
| `contentUsing` | Serializer for collection elements or Map values |
| `keyUsing` | Serializer for Map keys |
| `nullsUsing` | Serializer for null values of the property |

If `Map` keys need separate context, Jackson has a contextual interface for key serializers, typically implemented via `ContextualKeySerializer`. That is a dedicated mechanism for key serialization; do not assume a value serializer can handle `Map` keys.

### 11.1. Container context vs. element context

A `List<Money>` property is a property of type `List<Money>`. The `Money` serializer is used for each element, yet `BeanProperty` may represent the property holding the list rather than a separate field per element.

Therefore, if an annotation describes how to serialize the entire list, do not accidentally apply the same rule to each `Money`. Distinguish:

- `using`: serialize the property value itself.
- `contentUsing`: serialize each element or value.
- `keyUsing`: serialize `Map` keys.

When individual elements need distinct metadata, consider a wrapper type, a container serializer, or an explicitly structured DTO.

## 12. Contextual serializers and null serializers

Jackson normally handles null via `SerializerProvider`'s null serializer; `serialize()` on a regular `Money` serializer is not called with a null value the way it is for a normal object.

Consequently, when a `Money` property is null, do not expect null checks inside `MoneySerializer.serialize()` to determine the output.

If a property needs a custom null policy, you can use `nullsUsing` in `@JsonSerialize` or the corresponding null serialization mechanisms. Separate the two questions:

- Property has a `Money` value: `MoneySerializer` decides how to write it.
- Property is null: null serializer/policy decides how to write it.

Annotation example:

~~~java
@JsonSerialize(
    using = MoneySerializer.class,
    nullsUsing = CustomNullSerializer.class
)
private Money optionalAmount;
~~~

`CustomNullSerializer` must implement a serializer for the appropriate type and write JSON tokens matching the contract, such as null, a placeholder string, or a special structure. Avoid placeholders if they could cause consumers to confuse null with a real monetary value.

## 13. Do not mutate shared serializers in createContextual()

This is the single most important rule when writing a contextual serializer.

Avoid:

~~~java
public JsonSerializer<?> createContextual(
    SerializerProvider provider,
    BeanProperty property
) {
    this.scale = readScale(property);
    return this;
}
~~~

If Jackson shares the serializer instance across multiple properties, the configuration of the last property can overwrite earlier ones. In multi-request or multi-threaded environments, behavior becomes nondeterministic.

The right pattern is using `final` fields and returning a new instance:

~~~java
public JsonSerializer<?> createContextual(
    SerializerProvider provider,
    BeanProperty property
) {
    int propertyScale = readScale(property);

    return new MoneySerializer(
        MoneyOutput.Shape.NUMBER,
        propertyScale,
        RoundingMode.HALF_UP
    );
}
~~~

The created contextual serializer holds only immutable configuration. Never store `BeanProperty`, request, user, or the object being serialized in mutable fields.

### 13.1. When to return this?

If the property has no annotation or has the exact same configuration as the current instance, you can return `this`:

~~~java
if (config == null) {
    return this;
}
~~~

If the annotation carries the same values as the current configuration, you can check and return `this` to avoid allocating unnecessary instances. This is a minor optimization; prioritize clear and correct code first.

### 13.2. Do not store state across serializations

Do not put any of the following into mutable fields of a serializer:

- The value currently being serialized.
- The name of the property just processed.
- Current user.
- Request ID.
- Locale varying per request.
- Active `JsonGenerator`.
- `SerializerProvider` from a single call.

Serializers can be reused and run concurrently. Per-property immutable configuration is appropriate; per-invocation state must stay in local variables or be passed through a context mechanism with an explicit lifecycle.

## 14. ContextualSerializer and ContextualDeserializer

The two interfaces address two different directions:

| Interface | Direction | Purpose |
|---|---|---|
| `ContextualSerializer` | Java object -> JSON | Choose writing behavior per property |
| `ContextualDeserializer` | JSON -> Java object | Choose reading behavior per property |

For example, `Money` is serialized as a number on `tax` and as an object on `subtotal`. To deserialize both shapes back into the same `Money` type, the custom deserializer also needs to know which property is being read so it can interpret a number or an object according to the corresponding contract.

`ContextualDeserializer` has a `createContextual()` method accepting `DeserializationContext` and `BeanProperty`. It can read the same `MoneyOutput` annotation or a separate input annotation, then return a configured deserializer.

Do not assume `@JsonValue` or `ContextualSerializer` automatically generates deserialization. Both directions must be designed and tested separately, especially when one Java type has multiple JSON representations.

## 15. Using contextual serializers for data masking

An application may need different visibility levels for the same data type. For example, a full `EmailAddress` in internal events, but partially masked in public responses.

You can define an annotation:

~~~java
@Target({FIELD, METHOD})
@Retention(RUNTIME)
public @interface EmailView {
    boolean masked() default true;
}
~~~

The contextual serializer reads the annotation and returns an instance configured with `masked`:

~~~java
public final class EmailSerializer
        extends StdSerializer<EmailAddress>
        implements ContextualSerializer {

    private final boolean masked;

    public EmailSerializer() {
        this(false);
    }

    private EmailSerializer(boolean masked) {
        super(EmailAddress.class);
        this.masked = masked;
    }

    @Override
    public JsonSerializer<?> createContextual(
        SerializerProvider provider,
        BeanProperty property
    ) {
        EmailView view = property == null
            ? null
            : property.getAnnotation(EmailView.class);

        return view == null
            ? this
            : new EmailSerializer(view.masked());
    }

    @Override
    public void serialize(
        EmailAddress value,
        JsonGenerator generator,
        SerializerProvider provider
    ) throws IOException {
        String output = masked
            ? mask(value.value())
            : value.value();

        generator.writeString(output);
    }

    private String mask(String email) {
        int at = email.indexOf('@');

        if (at <= 1) {
            return "***" + email.substring(Math.max(at, 0));
        }

        return email.charAt(0)
            + "***"
            + email.substring(at);
    }
}
~~~

DTO:

~~~java
public class UserResponse {

    @EmailView(masked = true)
    private EmailAddress publicEmail;

    @EmailView(masked = false)
    private EmailAddress internalEmail;
}
~~~

This example only illustrates the per-property mechanism. Do not rely on serialization annotations as your sole authorization or data-protection mechanism. Public DTOs should contain only data permitted for exposure; data masking should be tested and enforced at the appropriate API layer.

## 16. When runtime information varies per request

`ContextualSerializer` fits static property metadata such as annotations, data types, and mapper settings. It is not the default mechanism for reading the current user or request permissions.

For instance, the same property might need email masking depending on the caller's permissions. Do not create a mutable serializer and update a `masked` field per request. Serializers can be cached and used concurrently.

Better options include:

- Creating separate DTOs for public vs. internal responses.
- Preparing masked values before serialization.
- Using a provider/context mechanism with an explicit lifecycle if the architecture truly requires per-request serialization.
- Using a custom serializer that accesses a properly designed and controlled context, while ensuring no request state is stored in shared instances.

If differences only exist between two APIs, two response DTOs are usually clearer and safer than a serializer that depends on user permissions.

## 17. Error handling in contextualization and serialize()

`createContextual()` can throw `JsonMappingException` if metadata is invalid—for example, a negative scale or conflicting annotations.

`serialize()` can throw `IOException`/`JsonMappingException` if a value cannot be represented or the generator encounters an error.

Include the property name in error messages whenever possible:

~~~java
if (config.scale() < 0) {
    throw JsonMappingException.from(
        provider,
        "Invalid scale for property " + property.getName()
    );
}
~~~

Do not silently fall back to another format when configuration is invalid. Silent fallback can produce syntactically valid JSON that violates the contract.

Common errors:

- Annotation not visible to `BeanProperty`.
- Serializer missing a suitable constructor for Jackson to instantiate.
- `createContextual()` mutating a shared instance.
- Serializer assigned to an incompatible type.
- Root serialization having no `BeanProperty`, while code assumes it is always non-null.
- Confusing a null serializer with a value serializer.
- Mistaking a collection annotation for a per-element annotation.
- Serializer calling `ObjectMapper` recursively on the current value.

## 18. Testing contextual serializers

Verify that the same Java type on different properties actually produces different JSON according to annotations.

Example module configuration on the mapper:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(
        new SimpleModule()
            .addSerializer(Money.class, new MoneySerializer())
    )
    .build();
~~~

Test:

~~~java
@Test
void serializesSameTypeDifferentlyByProperty() throws Exception {
    InvoiceResponse invoice = new InvoiceResponse(
        new Money(new BigDecimal("125.5"), "VND"),
        new Money(new BigDecimal("10.4"), "VND")
    );

    JsonNode json = mapper.readTree(
        mapper.writeValueAsString(invoice)
    );

    assertTrue(json.path("subtotal").isObject());
    assertEquals(
        new BigDecimal("125.50"),
        json.path("subtotal").path("amount").decimalValue()
    );
    assertEquals("VND", json.path("subtotal").path("currency").asText());

    assertTrue(json.path("tax").isNumber());
    assertEquals(10, json.path("tax").intValue());
}
~~~

This test proves that per-property annotations affect the serializer.

### 18.1. Testing properties without annotations

If a property lacks `MoneyOutput`, the serializer must use the defined defaults:

~~~java
@Test
void usesDefaultConfigurationWithoutPropertyAnnotation() throws Exception {
    Money value = new Money(new BigDecimal("12.3"), "VND");

    JsonNode json = mapper.readTree(
        mapper.writeValueAsString(value)
    );

    assertTrue(json.isObject());
    assertEquals(
        new BigDecimal("12.30"),
        json.path("amount").decimalValue()
    );
}
~~~

Root values have no `BeanProperty`, so the serializer uses default configuration. If a root value needs a different format, provide a separate writer/serializer or wrap the value in an annotated DTO.

### 18.2. Testing that serializer configuration does not leak across properties

Serialize a DTO having two properties of the same type with different configurations repeatedly:

~~~java
@Test
void contextualConfigurationDoesNotLeakBetweenProperties()
        throws Exception {

    InvoiceResponse invoice = sampleInvoice();

    String first = mapper.writeValueAsString(invoice);
    String second = mapper.writeValueAsString(invoice);

    assertEquals(first, second);

    JsonNode json = mapper.readTree(first);
    assertTrue(json.path("subtotal").isObject());
    assertTrue(json.path("tax").isNumber());
}
~~~

This test helps catch mutable serializer bugs where one property's configuration overwrites another's.

### 18.3. Additional cases to test

- Annotations on fields and getters.
- MixIns adding annotations.
- Root values with a null `property` context.
- Null values and `nullsUsing`.
- `Money` inside `List` or `Map`.
- `contentUsing` and `keyUsing`.
- `BigDecimal` rounding, scale, and negative values.
- Properties without annotations.
- Two properties of the same type with different formats.
- Multiple concurrent serialization requests.
- Ensuring JSON output matches the schema and does not unintentionally drop currency.

Do not only assert that the serializer was called. Assert the final JSON structure and values consumers receive.

## 19. Process for implementing a contextual serializer

1. Determine whether the same Java type requires multiple representations per property.
2. Check if `@JsonFormat` or standard serializers already cover the need.
3. Design a custom annotation containing only the options actually needed.
4. Implement `JsonSerializer<T>` and `ContextualSerializer`.
5. Read annotations from `BeanProperty` inside `createContextual()`.
6. Return a new instance with `final` configuration fields; never mutate a shared serializer.
7. Handle a null `property` context with default configuration.
8. Write tokens in `serialize()` using `JsonGenerator`.
9. Register via `SimpleModule` or `@JsonSerialize(using = ...)`.
10. Distinguish property serializers, content serializers, key serializers, and null serializers.
11. Test the same type across multiple properties, root values, collections, and null cases.
12. Verify the JSON output is the stable contract consumers expect.

## 20. Principles to keep

- Use `ContextualSerializer` when output depends on property metadata.
- Read annotations and property types in `createContextual()`, write JSON in `serialize()`.
- Handle `BeanProperty` being null when serializing root values.
- Use `final` fields and a new serializer instance for each distinct configuration.
- Do not mutate shared serializer state.
- Do not store request, user, or serialized object data in mutable fields.
- Use `@JsonFormat` when standard annotations already satisfy requirements.
- Place `@JsonSerialize(using)`, `contentUsing`, and `keyUsing` appropriately.
- Separate null serialization from value serialization.
- Do not confuse container metadata with per-element metadata.
- Use separate DTOs if formatting depends on authorization or API purpose.
- Test real JSON output, multiple properties of the same type, and absence of configuration leakage.

A contextual serializer lets Jackson tailor how a Java type is serialized based on the property holding it. `BeanProperty` supplies annotations and metadata; `createContextual()` builds a configured serializer; `serialize()` writes the value using that configuration. By keeping serializers immutable, clearly separating properties from container contents, and testing different representations, applications can reuse serialization logic while preserving per-property JSON contracts.
