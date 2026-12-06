# Registering a Deserializer with JsonDeserialize by Type or Property

Jackson can usually map JSON into Java objects automatically based on constructors, getters, setters, fields, and data types. However, some systems use custom input formats: dates written in legacy patterns, monetary amounts combined into a single string, status codes with non-standard representations, or an API that returns the same Java type in different JSON forms.

When you need control over how data is read, Jackson allows writing a custom deserializer and binding it with the **`@JsonDeserialize`** annotation. The annotation can be placed at the Java type level so every deserialization of that type uses the same deserializer, or placed on a single property to change how only that attribute is read.

The difference in scope is very important:

- **Type-level:** the rule is attached to a Java type and is used everywhere that type is deserialized, unless overridden by a more specific property configuration.
- **Property-level:** the rule applies only to one property, which is useful when the same Java type appears in multiple places but each API or field has a different input format.

`@JsonDeserialize` binds a deserializer to the target mapping site. It does not turn JSON into valid data by itself; the custom deserializer must still check tokens, convert values, and report appropriate errors.

## 1. What Is a Custom Deserializer?

A deserializer is the component that converts current JSON data into a Java value. In Jackson Databind, a custom deserializer typically extends `StdDeserializer<T>` or implements `JsonDeserializer<T>`.

For example, an API may send money as an object:

```json
{
  "amount": 125.50,
  "currency": "USD"
}
```

While the application uses a value object:

```java
public class Money {
    private final BigDecimal amount;
    private final String currency;

    public Money(BigDecimal amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
```

If the JSON structure does not match how Jackson instantiates the object automatically, you can write `MoneyDeserializer` to read the fields and invoke the constructor.

A deserializer can:

- Read scalars such as strings, numbers, or booleans.
- Read objects or arrays token by token.
- Use `JsonNode` to access a tree structure when convenient.
- Call `DeserializationContext` to look up deserializers for child types.
- Validate data and throw mapping errors with location information.

## 2. Basic Structure of JsonDeserializer

A custom deserializer can be written as follows:

```java
public class MoneyDeserializer extends StdDeserializer<Money> {
    public MoneyDeserializer() {
        super(Money.class);
    }

    @Override
    public Money deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        // Read the current token and construct Money
    }
}
```

Two primary parameters:

- `JsonParser parser`: the parser positioned at the JSON value to deserialize.
- `DeserializationContext context`: the deserialization context providing configuration, type information, error handling, and APIs for finding other deserializers.

Jackson calls `deserialize()` when it needs to convert a JSON value into `Money`. A deserializer should not create a new `ObjectMapper` inside itself to re-read data; use the supplied parser and context to keep the same configuration and avoid creating unnecessary parsers.

### 2.1. Reading an Object with JsonParser

You can traverse tokens directly:

```java
@Override
public Money deserialize(
        JsonParser parser,
        DeserializationContext context) throws IOException {

    if (parser.currentToken() != JsonToken.START_OBJECT) {
        throw JsonMappingException.from(parser, "Expected a Money object");
    }

    BigDecimal amount = null;
    String currency = null;

    while (parser.nextToken() != JsonToken.END_OBJECT) {
        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if ("amount".equals(fieldName) && valueToken.isNumeric()) {
            amount = parser.getDecimalValue();
        } else if ("currency".equals(fieldName)
                && valueToken == JsonToken.VALUE_STRING) {
            currency = parser.getText();
        } else {
            parser.skipChildren();
        }
    }

    if (amount == null || currency == null || currency.isBlank()) {
        throw JsonMappingException.from(
            parser,
            "Money requires numeric amount and non-empty currency"
        );
    }

    return new Money(amount, currency);
}
```

This is streaming reading: the deserializer checks tokens and extracts only the required fields. For large objects or strict token control, this avoids allocating an intermediate JSON tree.

### 2.2. Reading an Object with JsonNode

If the object structure is small and accessing fields by name is helpful, you can read it as a tree:

```java
@Override
public Money deserialize(
        JsonParser parser,
        DeserializationContext context) throws IOException {

    JsonNode node = parser.getCodec().readTree(parser);
    JsonNode amountNode = node.get("amount");
    JsonNode currencyNode = node.get("currency");

    if (amountNode == null || !amountNode.isNumber()
            || currencyNode == null || !currencyNode.isTextual()) {
        throw JsonMappingException.from(parser, "Invalid Money representation");
    }

    return new Money(amountNode.decimalValue(), currencyNode.textValue());
}
```

The tree model is often easier to read when fields can appear in any order or have multiple conditional branches. In return, Jackson allocates nodes in memory. For large payloads, consider traversing tokens directly.

### 2.3. Handling Unexpected Tokens

Do not coerce every token into a string or number without checking. You can report errors via `DeserializationContext`:

```java
return (Money) context.handleUnexpectedToken(Money.class, parser);
```

Or throw `JsonMappingException` with a specific message:

```java
throw JsonMappingException.from(parser, "Expected a Money object");
```

The message should state the expected type and the incompatible input. Do not silently return a default object if invalid data could corrupt business state.

## 3. Registering a Deserializer at the Type Level with @JsonDeserialize

Place `@JsonDeserialize(using = ...)` on a class when every deserialization of that type should use the same rule:

```java
@JsonDeserialize(using = MoneyDeserializer.class)
public class Money {
    private final BigDecimal amount;
    private final String currency;

    public Money(BigDecimal amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
```

`MoneyDeserializer` is bound to `Money`. Whenever Jackson deserializes `Money` at the root or at a property of type `Money`, this deserializer is used according to the resolved annotation configuration.

Input JSON:

```json
{
  "amount": 125.50,
  "currency": "USD"
}
```

Usage:

```java
ObjectMapper mapper = new ObjectMapper();

Money money = mapper.readValue(json, Money.class);
```

Jackson sees the annotation on `Money`, instantiates `MoneyDeserializer`, and calls `deserialize()` to create the object.

### 3.1. When to Place the Annotation at the Type Level?

Type-level fits when the JSON format is the standard representation of that Java type across the entire application.

Examples:

- `Money` is always received from an object with `amount` and `currency`.
- `CountryCode` is always received from a normalized code string.
- `LegacyTimestamp` always uses a fixed format defined by an external system.
- A value object with a special representation must be read identically across all DTOs.

If different endpoints have different contracts for the same Java type, a type-level annotation may be too broad. In that case, attach the deserializer at the property level or use an intermediate DTO.

### 3.2. Annotations Do Not Replace Serializer Logic

`@JsonDeserialize` only specifies how to read JSON. It does not change how objects are serialized to JSON. If you want custom output formatting, you need `@JsonSerialize(using = ...)` or a registered serializer.

For example, `MoneyDeserializer` may accept an input object, while the standard serializer still outputs an object based on getters. If you want output as a string `"125.50 USD"`, you must define a corresponding serializer.

## 4. Registering a Deserializer for a Single Property

Sometimes the same `Money` type appears in multiple places, while one property receives a legacy format. You can place `@JsonDeserialize` directly on the exception property:

```java
public class ProductImport {
    private Money listPrice;

    @JsonDeserialize(using = LegacyMoneyDeserializer.class)
    private Money importedPrice;

    public Money getListPrice() {
        return listPrice;
    }

    public void setListPrice(Money listPrice) {
        this.listPrice = listPrice;
    }

    public Money getImportedPrice() {
        return importedPrice;
    }

    public void setImportedPrice(Money importedPrice) {
        this.importedPrice = importedPrice;
    }
}
```

In this example:

- `listPrice` uses the default deserializer attached to `Money`.
- `importedPrice` uses the dedicated `LegacyMoneyDeserializer`.

JSON can contain two different representations:

```json
{
  "listPrice": {
    "amount": 125.50,
    "currency": "USD"
  },
  "importedPrice": "89.90|EUR"
}
```

This is why property-level binding is useful: the same Java type can accept different input formats depending on the data source or field.

### 4.1. Example LegacyMoneyDeserializer

A dedicated deserializer for strings of the form `amount|currency`:

```java
public class LegacyMoneyDeserializer extends StdDeserializer<Money> {
    public LegacyMoneyDeserializer() {
        super(Money.class);
    }

    @Override
    public Money deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        if (!parser.hasToken(JsonToken.VALUE_STRING)) {
            throw JsonMappingException.from(
                parser,
                "Legacy money must be a string in amount|currency format"
            );
        }

        String raw = parser.getText();
        String[] parts = raw.split("\\|", 2);
        if (parts.length != 2 || parts[0].isBlank() || parts[1].isBlank()) {
            throw JsonMappingException.from(
                parser,
                "Invalid legacy money value: " + raw
            );
        }

        try {
            BigDecimal amount = new BigDecimal(parts[0].trim());
            String currency = parts[1].trim();
            return new Money(amount, currency);
        } catch (NumberFormatException ex) {
            throw JsonMappingException.from(
                parser,
                "Invalid amount in legacy money value: " + raw,
                ex
            );
        }
    }
}
```

This deserializer accepts only JSON strings. If it receives an object or number, it reports a clear error instead of coercing arbitrarily.

### 4.2. Deserializing and Checking Both Properties

```java
String json = """
    {
      "listPrice": {
        "amount": 125.50,
        "currency": "USD"
      },
      "importedPrice": "89.90|EUR"
    }
    """;

ProductImport product = mapper.readValue(json, ProductImport.class);

System.out.println(product.getListPrice().getCurrency());
System.out.println(product.getImportedPrice().getCurrency());
```

Jackson uses the type-level deserializer for `listPrice` and the property-level deserializer for `importedPrice`. The Java result for both properties is still `Money`.

## 5. Annotations on Fields, Setters, Getters, or Creator Parameters

`@JsonDeserialize` can be placed at locations Jackson treats as property or type metadata. In typical models, common locations include:

- Field.
- Setter or getter.
- Constructor/factory method parameter used as a creator property.
- Class/type declaration.

Example on a setter:

```java
public class ProductImport {
    private Money importedPrice;

    @JsonDeserialize(using = LegacyMoneyDeserializer.class)
    public void setImportedPrice(Money importedPrice) {
        this.importedPrice = importedPrice;
    }

    public Money getImportedPrice() {
        return importedPrice;
    }
}
```

Example on a creator parameter:

```java
public class ProductImport {
    private final Money importedPrice;

    @JsonCreator
    public ProductImport(
            @JsonProperty("importedPrice")
            @JsonDeserialize(using = LegacyMoneyDeserializer.class)
            Money importedPrice) {
        this.importedPrice = importedPrice;
    }

    public Money getImportedPrice() {
        return importedPrice;
    }
}
```

Placing the annotation on a creator parameter is useful for immutable objects without setters. Ensure Jackson recognizes the constructor/factory method as a creator and has the matching property name, typically via `@JsonProperty`.

### 5.1. Avoiding Conflicting Annotations Across Multiple Accessors

A field, getter, and setter can represent the same logical property. If different `@JsonDeserialize` annotations are placed in multiple places, annotation merging can become confusing and depend on how Jackson introspects the property.

Choose one clear location for property metadata. If the project uses mix-ins or custom naming/visibility, write a test with the actual mapper to confirm which annotation takes effect.

## 6. Distinguishing using, contentUsing, and keyUsing

`@JsonDeserialize` has multiple attributes, not all of which specify a deserializer for the same data level.

| Attribute | Applies To |
|---|---|
| `using` | The value of the annotated type or property itself |
| `contentUsing` | The contents inside a container/reference, such as collection elements or Map values |
| `keyUsing` | Map keys |
| `as` | Concrete type used instead of the declared type during deserialization |
| `contentAs` | Concrete type of container contents |
| `keyAs` | Concrete type of Map keys |
| `converter` | Converter used to transform the deserialized result |
| `contentConverter` | Converter for contents inside a container/reference |

In particular, `using` on a `List<T>` property means the deserializer applies to the entire list property. If you only want to customize how each `T` element is deserialized, use `contentUsing`.

### 6.1. Deserializer for an Entire Collection

For example, a `tags` property needs to be read by a custom deserializer for the whole list:

```java
public class SearchRequest {
    @JsonDeserialize(using = TagListDeserializer.class)
    private List<String> tags;
}
```

`TagListDeserializer` must produce the complete `List<String>`. This is the choice when the format of the entire property has special rules.

### 6.2. Deserializer for Each Element Using contentUsing

If a property is a list of dates and only each element has a custom format:

```java
public class ScheduleImport {
    @JsonDeserialize(contentUsing = FlexibleLocalDateDeserializer.class)
    private List<LocalDate> dates;
}
```

With JSON:

```json
{
  "dates": ["31/12/2026", "01/01/2027"]
}
```

Jackson still uses the standard collection deserializer to build the list, while each element is read with `FlexibleLocalDateDeserializer`.

Example deserializer for a single date:

```java
public class FlexibleLocalDateDeserializer extends StdDeserializer<LocalDate> {
    private static final DateTimeFormatter FORMATTER =
        DateTimeFormatter.ofPattern("dd/MM/uuuu");

    public FlexibleLocalDateDeserializer() {
        super(LocalDate.class);
    }

    @Override
    public LocalDate deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        if (!parser.hasToken(JsonToken.VALUE_STRING)) {
            throw JsonMappingException.from(parser, "Expected date string dd/MM/yyyy");
        }

        try {
            return LocalDate.parse(parser.getText(), FORMATTER);
        } catch (DateTimeParseException ex) {
            throw JsonMappingException.from(parser, "Invalid date: " + parser.getText(), ex);
        }
    }
}
```

For collections, `contentUsing` keeps the standard collection deserializer and replaces only the element deserializer.

### 6.3. Deserializer for Map Keys Using keyUsing

JSON object keys are always read from string field names. If a map uses a custom Java type as its key, you can specify a key deserializer:

```java
public class MetricsImport {
    @JsonDeserialize(keyUsing = MetricKeyDeserializer.class)
    private Map<MetricKey, BigDecimal> values;
}
```

`MetricKeyDeserializer` typically extends `KeyDeserializer`:

```java
public class MetricKeyDeserializer extends KeyDeserializer {
    @Override
    public Object deserializeKey(
            String key,
            DeserializationContext context) throws IOException {

        try {
            return MetricKey.parse(key);
        } catch (IllegalArgumentException ex) {
            throw context.weirdKeyException(
                MetricKey.class,
                key,
                "Invalid metric key"
            );
        }
    }
}
```

`keyUsing` changes only how JSON key names are converted into Java keys. Value deserialization still follows `BigDecimal` or its own configuration.

## 7. Distinguishing using from as and converter

Not every attribute of `@JsonDeserialize` takes a custom deserializer.

### 7.1. using: Specifying Custom Reading Logic

```java
@JsonDeserialize(using = MoneyDeserializer.class)
private Money total;
```

Jackson calls the custom deserializer to read the JSON value and create `Money`.

### 7.2. as: Selecting a Concrete Type

`as` is used when the declared type is an interface or abstract class but the data must be instantiated as a specific implementation:

```java
public class Configuration {
    @JsonDeserialize(as = LinkedHashMap.class)
    private Map<String, Object> properties;
}
```

`as` is not a custom deserializer. It only supplies a concrete type for Jackson to perform standard data binding with the appropriate deserializer.

Similarly, `contentAs` and `keyAs` specify concrete types for container elements/values or map keys.

### 7.3. converter: Transforming After the Deserialization Step

`converter` allows using `Converter<IN, OUT>` to transform a deserialized value into the type the application needs. Unlike `using`, a converter does not have to read JSON tokens manually; Jackson can deserialize the input into an intermediate type first and then invoke the converter.

Example:

```java
public class StringToCountryCodeConverter
        extends StdConverter<String, CountryCode> {

    @Override
    public CountryCode convert(String value) {
        return CountryCode.of(value);
    }
}
```

Attaching the converter:

```java
public class CustomerImport {
    @JsonDeserialize(converter = StringToCountryCodeConverter.class)
    private CountryCode countryCode;
}
```

Choose `using` when you need parser/token control or must accept non-standard JSON structures. Choose `converter` when the input can already be deserialized into an intermediate type and only needs conversion to the domain type.

## 8. Property-Level Deserializers Can Depend on Property Metadata

A deserializer sometimes needs to know which property it is being used for. For example, both properties have type `LocalDate` but:

- `startDate` uses format `dd/MM/yyyy`.
- `invoiceDate` uses format `yyyyMMdd`.

You can write a deserializer implementing `ContextualDeserializer`. Jackson calls `createContextual()` to provide the corresponding `BeanProperty`. The deserializer can inspect the property's annotations and return a configured instance.

```java
public class PropertyDateDeserializer extends StdDeserializer<LocalDate>
        implements ContextualDeserializer {

    private final DateTimeFormatter formatter;

    public PropertyDateDeserializer() {
        this(DateTimeFormatter.ISO_LOCAL_DATE);
    }

    private PropertyDateDeserializer(DateTimeFormatter formatter) {
        super(LocalDate.class);
        this.formatter = formatter;
    }

    @Override
    public LocalDate deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        try {
            return LocalDate.parse(parser.getText(), formatter);
        } catch (DateTimeParseException ex) {
            throw JsonMappingException.from(parser, "Invalid date value", ex);
        }
    }

    @Override
    public JsonDeserializer<?> createContextual(
            DeserializationContext context,
            BeanProperty property) {

        if (property == null) {
            return this;
        }

        JsonFormat format = property.getAnnotation(JsonFormat.class);
        if (format == null || format.pattern().isEmpty()) {
            return this;
        }

        return new PropertyDateDeserializer(
            DateTimeFormatter.ofPattern(format.pattern())
        );
    }
}
```

Usage:

```java
public class ReportRequest {
    @JsonDeserialize(using = PropertyDateDeserializer.class)
    @JsonFormat(pattern = "dd/MM/uuuu")
    private LocalDate startDate;

    @JsonDeserialize(using = PropertyDateDeserializer.class)
    @JsonFormat(pattern = "uuuuMMdd")
    private LocalDate invoiceDate;
}
```

Jackson creates an appropriate contextual instance for each property. Because deserializers may be cached and reused, do not mutate a shared formatter inside `createContextual()`. Returning a new immutable instance as shown is safer and easier to reason about.

If you only need standard date formatting without custom parsing, consider the Java Time module and `@JsonFormat` before writing a custom deserializer. A custom contextual deserializer is suitable when reading rules go beyond standard configuration.

## 9. Handling Null, Empty, and Missing Fields

Jackson normally handles JSON `null` via the deserializer's `getNullValue()` or property null handling; `deserialize()` is not necessarily called for a null token.

If a special value is needed when input is JSON null, you can override:

```java
@Override
public Money getNullValue(DeserializationContext context) {
    return null;
}
```

If you want to return a custom sentinel, do so only when the domain contract explicitly defines the sentinel's meaning. Do not use a dummy object to mask missing or invalid data.

Distinguish the cases:

| Input JSON | Meaning |
|---|---|
| Key absent | Property is missing; setter is usually not called, creator may receive default/absent value depending on config |
| `"field": null` | Key is present with JSON null value; null handling applies |
| `"field": ""` | Empty string; custom deserializer may receive the string token |
| `"field": []` | Empty array; may need specific handling for the target type |
| `"field": {}` | Empty object; custom deserializer must determine whether it is valid |

To handle null on a property, `@JsonSetter(nulls = ...)` and `Nulls` are the dedicated mechanism. To handle missing fields, check creator properties, field initializers, and relevant `DeserializationFeature` settings. `@JsonDeserialize` primarily selects how a present value is read.

## 10. Deserializers Need Appropriate Constructors and Instantiation

When an annotation declares:

```java
@JsonDeserialize(using = MoneyDeserializer.class)
```

Jackson needs to instantiate `MoneyDeserializer`. The simplest way is providing a public no-arg constructor or one compatible with Jackson's instantiation mechanism:

```java
public class MoneyDeserializer extends StdDeserializer<Money> {
    public MoneyDeserializer() {
        super(Money.class);
    }
}
```

If a deserializer needs dependencies such as a service, repository, or runtime config, do not call `new` on dependencies inside the deserializer. Use a `HandlerInstantiator` or your framework's dependency injection integration to construct handlers. Another option is keeping the deserializer stateless and moving business checks to a service after deserialization.

Deserializers should be designed to be thread-safe. Jackson may cache and reuse instances across multiple reads. Avoid storing the current parser, request data, or per-call mutable state in deserializer fields.

## 11. Using Mix-ins When the Source Class Cannot Be Modified

If a class comes from an external library and annotations cannot be added, you can use a Jackson mix-in to attach annotations at runtime:

```java
@JsonDeserialize(using = ExternalMoneyDeserializer.class)
abstract class ExternalMoneyMixin {
}

ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(ExternalMoney.class, ExternalMoneyMixin.class);
```

A mix-in supplies annotations as though they were placed on the source type. This is useful for keeping third-party models decoupled from Jackson.

For properties inside an external class, create a mix-in matching the field/getter/setter and place the annotation on the member Jackson introspects. Ensure signatures and member names match the target class.

## 12. Comparing @JsonDeserialize with Module Registration

`@JsonDeserialize` is not the only way to associate a custom deserializer. You can register by type using `SimpleModule`:

```java
SimpleModule module = new SimpleModule("money-module");
module.addDeserializer(Money.class, new MoneyDeserializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

Comparison:

| Approach | Scope | Suitable When |
|---|---|---|
| `@JsonDeserialize` on class | Annotated Java type | The model owns its standard reading rules |
| `@JsonDeserialize` on property | One property | The same Java type has multiple representations per field |
| `@JsonDeserialize(contentUsing = ...)` | Elements/values inside a container | Each element needs a custom parser while the container uses standard handling |
| `@JsonDeserialize(keyUsing = ...)` | Map keys | JSON keys must convert to a custom Java type |
| `SimpleModule.addDeserializer()` | Java type within the mapper | Keeping config outside the model or working with unmodifiable classes |
| Mix-in | Indirectly annotated type or member | You do not own the source class but want annotation semantics |

Module-level registration is usually the right choice when the policy belongs to the application or mapper, whereas annotations fit when placing metadata directly next to the model/property. If the same type is configured via both an annotation and a module, verify the actual precedence order in your configuration; avoid registering two competing deserializers without tests.

## 13. Testing Type-Level and Property-Level Deserializers

Because the two scopes can behave differently, test both separately.

### 13.1. Testing a Type-Level Deserializer

```java
@Test
void usesMoneyDeserializerDeclaredOnType() throws Exception {
    String json = """
        {
          "amount": 125.50,
          "currency": "USD"
        }
        """;

    Money money = mapper.readValue(json, Money.class);

    assertEquals(new BigDecimal("125.50"), money.getAmount());
    assertEquals("USD", money.getCurrency());
}
```

The test verifies that the annotation on the class is used when deserializing a root `Money`.

### 13.2. Testing Property-Level Override

```java
@Test
void usesDifferentDeserializerForLegacyProperty() throws Exception {
    String json = """
        {
          "listPrice": {
            "amount": 125.50,
            "currency": "USD"
          },
          "importedPrice": "89.90|EUR"
        }
        """;

    ProductImport product = mapper.readValue(json, ProductImport.class);

    assertEquals("USD", product.getListPrice().getCurrency());
    assertEquals(new BigDecimal("89.90"), product.getImportedPrice().getAmount());
    assertEquals("EUR", product.getImportedPrice().getCurrency());
}
```

The test confirms two properties of the same type `Money` can use two different representations.

### 13.3. Testing Malformed Input

```java
@Test
void rejectsInvalidLegacyMoney() {
    String json = """
        { "importedPrice": "not-a-money-value" }
        """;

    assertThrows(JsonProcessingException.class,
        () -> mapper.readValue(json, ProductImport.class));
}
```

Also test:

- Valid JSON shapes and valid values.
- Wrong-type tokens, such as number instead of string.
- Missing required fields inside an object.
- Null, empty strings, and whitespace.
- Unparseable values.
- The same type appearing on multiple properties with different policies.
- Root-level deserialization and property-level deserialization.

## 14. Common Mistakes

**Putting a collection element deserializer in `using` when only element reading should change.** `using` applies to the entire collection property; use `contentUsing` for individual elements.

**Putting a custom deserializer on a class while expecting only one field to be affected.** Type-level applies broadly to that type. Use property-level if only one field needs a custom format.

**Using a property-level deserializer without verifying the annotation is recognized.** Check field/getter/setter/creator parameter and visibility; test with the real mapper.

**Not checking the token before reading.** Calling `getText()` on an unexpected token can produce confusing errors. Check `currentToken()` and report contextual errors.

**Using `deserialize()` to handle JSON null.** Jackson has a separate null-handling path via `getNullValue()` and null handling. Override the appropriate method if custom semantics are needed.

**Creating a new ObjectMapper inside a deserializer.** A new mapper may lack modules/configuration and adds overhead. Use the provided parser, codec, and context.

**Storing per-request state in the deserializer.** Deserializers may be cached and reused across threads. Keep them immutable or store only immutable configuration.

**Using `as` as if it were `using`.** `as` selects a concrete type; `using` specifies a custom deserializer.

**Confusing a deserializer with a converter.** A deserializer reads JSON tokens; a converter transforms an already-deserialized intermediate type into the target type.

**Assuming `@JsonDeserialize` changes JSON output.** This annotation controls input; use `@JsonSerialize` for output.

## 15. Workflow for Selecting and Registering a Deserializer

1. Identify the JSON representation to read and the target Java type.
2. Check whether default Jackson or an existing module already supports that representation.
3. If the entire Java type shares one format, put `@JsonDeserialize(using = ...)` on the class.
4. If only one property has a custom format, put the annotation on that property's field/accessor/creator parameter.
5. If the property is a collection/map, determine whether you need a deserializer for the container (`using`), content (`contentUsing`), or key (`keyUsing`).
6. Choose `converter` when only transforming an intermediate type; choose `using` when controlling token reading.
7. Write a stateless deserializer that validates tokens and reports contextual errors.
8. Define policies for null, empty, and missing fields separately.
9. Use the existing mapper/context; do not create a new mapper in each deserialization.
10. Test root-level, property-level, wrong-type inputs, and cases where the same type appears in multiple positions.

## Conclusion

`@JsonDeserialize(using = ...)` binds a custom deserializer to a Java type or a specific property. Type-level fits when a type has a single standard input representation across the application; property-level fits when the same type is received in different formats. For collections and maps, distinguish `using`, `contentUsing`, and `keyUsing`; `as` picks a concrete type while `converter` transforms intermediate deserialized data. Custom deserializers must validate tokens, handle errors clearly, stay thread-safe when cached, and use the current `DeserializationContext` to reuse Jackson configuration.
