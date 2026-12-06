# Testing Custom Serializers, Deserializers, and Modules

When Jackson converts a Java object to JSON or reads JSON into a Java object, it uses the serializer and deserializer registered for that type. The serializer determines how values are written to tokens/JSON; the deserializer determines how tokens are read and Java values constructed. When default formats do not satisfy the data contract, an application can write custom serializers/deserializers and register them via a Jackson module.

Custom serializers and deserializers are executable code in the data processing path. Therefore, checking only that the class compiles or that the module is registered is not enough. You need to test the JSON contract in both directions, boundary values, mistyped tokens, nulls, nested objects, collections, conversion errors, and the application's actual mapper. For custom modules, verify that the mapper selects the right handler and that other configurations do not accidentally override the intended behavior.

This lesson uses Jackson 2.x, Java 17, and JUnit 5. Examples use `com.fasterxml.jackson`. If your project uses Jackson 3.x, check API/package changes and module compatibility for that major version before applying.

## 1. Distinguishing Serializers, Deserializers, and Modules

A serializer converts a Java value into JSON tokens:

```text
Java value
    |
    v
JsonSerializer<T>
    |
    v
JsonGenerator
    |
    v
JSON output
```

A deserializer performs the reverse direction:

```text
JSON input
    |
    v
JsonParser
    |
    v
JsonDeserializer<T>
    |
    v
Java value
```

A module is the packaging unit for Databind configuration. A module can register serializers, deserializers, key serializers/deserializers, subtypes, mix-ins, modifiers, or other extension points.

| Component | Responsibility |
|---|---|
| `JsonSerializer<T>` | Writes a Java value of type `T` to JSON |
| `JsonDeserializer<T>` | Reads JSON tokens and constructs a Java value of type `T` |
| `SimpleModule` | Registers common Databind handlers and configurations |
| `ObjectMapper` | Manages configuration, serializer/deserializer caches, and read/write operations |
| `ObjectReader` / `ObjectWriter` | Encapsulates immutable read/write configuration for specific use cases |

A good test must prove observable outcomes: does the JSON have the right shape and values, does the deserialized object match expectations, and are invalid inputs rejected properly.

## 2. Organizing Example Code: The `Money` Type

Suppose an API represents money as a single string:

```json
"VND 1500.00"
```

In Java, we want a value object holding currency and amount rather than concatenating strings everywhere:

```java
import java.math.BigDecimal;

public record Money(String currency, BigDecimal amount) {
}
```

Wire format conventions:

- Currency is a three-letter uppercase code, such as `VND`, `USD`, or `EUR`.
- Exactly one space separates currency and amount.
- Amount uses decimal notation with a period and no thousands separators.
- Values are serialized with `BigDecimal.toPlainString()` to avoid scientific notation.

Examples:

| Java value | JSON |
|---|---|
| `new Money("VND", new BigDecimal("1500.00"))` | `"VND 1500.00"` |
| `new Money("USD", new BigDecimal("12.5"))` | `"USD 12.5"` |

This is an application-defined contract. If the API needs to represent currency and amount as a JSON object, use standard object serialization rather than forcing everything into a string.

## 3. Writing a Custom Serializer

A custom serializer extends `JsonSerializer<T>` and implements `serialize()`:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;

import java.io.IOException;

public final class MoneySerializer extends JsonSerializer<Money> {

    @Override
    public void serialize(Money value,
                          JsonGenerator generator,
                          SerializerProvider provider) throws IOException {
        String text = value.currency() + " " + value.amount().toPlainString();
        generator.writeString(text);
    }
}
```

The serializer does not need to emit quotes or escape JSON manually. `JsonGenerator.writeString()` handles writing a valid JSON string, including any necessary character escaping.

Do not do this:

```java
generator.writeRaw("\"" + value.currency() + " " + value.amount() + "\"");
```

`writeRaw()` bypasses generator safeguards. If a value contains quotes, backslashes, or control characters, manual string concatenation can produce invalid JSON or injection vulnerabilities. Use the typed APIs on `JsonGenerator` such as `writeString`, `writeNumber`, `writeStartObject`, `writeFieldName`, and `writeEndObject`.

### 3.1. Defining Serializer Responsibilities

A serializer should focus solely on converting a value to JSON. It should not:

- Call databases or HTTP services.
- Execute transactions or mutate business state.
- Read files or invoke shell commands.
- Pull the current user from global mutable state.
- Mutate the object being serialized.

If output depends on context, use appropriate Jackson mechanisms such as contextual serializers, provider attributes, or a DTO/output model built prior to serialization. Do not introduce side effects inside serializers, as serializers can be cached and invoked across multiple threads.

## 4. Writing a Custom Deserializer

A deserializer reads the current token from `JsonParser`, validates the token type, and converts it into a Java value.

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonDeserializer;
import com.fasterxml.jackson.databind.JsonMappingException;

import java.io.IOException;
import java.math.BigDecimal;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class MoneyDeserializer extends JsonDeserializer<Money> {
    private static final Pattern FORMAT = Pattern.compile(
            "^([A-Z]{3}) ([+-]?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?)$");

    @Override
    public Money deserialize(JsonParser parser,
                             DeserializationContext context) throws IOException {
        if (!parser.hasToken(JsonToken.VALUE_STRING)) {
            throw JsonMappingException.from(
                    parser,
                    "Money must be represented as a JSON string");
        }

        String text = parser.getText();
        Matcher matcher = FORMAT.matcher(text);
        if (!matcher.matches()) {
            throw JsonMappingException.from(
                    parser,
                    "Expected money in the form 'CCC amount'");
        }

        try {
            String currency = matcher.group(1);
            BigDecimal amount = new BigDecimal(matcher.group(2));
            return new Money(currency, amount);
        } catch (NumberFormatException exception) {
            throw JsonMappingException.from(
                    parser,
                    "Invalid decimal amount in money value",
                    exception);
        }
    }
}
```

The deserializer checks `JsonToken.VALUE_STRING` before reading text. If the input is a number, object, or array, it reports a mapping error with parser location instead of attempting implicit coercion.

The regex in this example is purely for format illustration. In a production system, decide whether negative numbers or zero are allowed, how many decimal places are permitted, which currencies are valid, and how whitespace is handled. Format checking and business rules are distinct concerns: serializers/deserializers enforce wire-format syntax, while amount bounds or allowed currencies belong in the validation/domain layer.

### 4.1. Distinguishing Parse Errors from Mapping Errors

If JSON is missing braces or quotes, the Jackson Core parser throws `JsonParseException`. If the JSON is syntactically valid yet the token does not satisfy `MoneyDeserializer`, the error is typically `JsonMappingException` or a subtype.

Examples:

```json
"VND 1500.00"
```

is valid JSON matching the custom format.

```json
1500
```

is valid JSON with the wrong token type for the deserializer.

```text
"VND 1500.00
```

is syntactically invalid JSON. Do not collapse all failures into an arbitrary exception claiming the custom deserializer failed; preserve the distinction between parser and mapping layers.

## 5. Packaging Serializers/Deserializers in a `SimpleModule`

Create the module:

```java
import com.fasterxml.jackson.databind.module.SimpleModule;

public final class MoneyModule extends SimpleModule {

    public MoneyModule() {
        super("money-module");
        addSerializer(Money.class, new MoneySerializer());
        addDeserializer(Money.class, new MoneyDeserializer());
    }
}
```

Register the module on the mapper:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new MoneyModule());
```

From then on, whenever Databind encounters `Money`, the mapper selects the registered serializer and deserializer.

Modules should be configured in one central place, such as the application's mapper configuration. Do not register modules per request, and do not mutate a mapper after sharing it across threads.

### 5.1. Registering Multiple Handlers in One Module

One module can register multiple types:

```java
public final class DomainJsonModule extends SimpleModule {
    public DomainJsonModule() {
        super("domain-json-module");
        addSerializer(Money.class, new MoneySerializer());
        addDeserializer(Money.class, new MoneyDeserializer());
        addSerializer(PhoneNumber.class, new PhoneNumberSerializer());
        addDeserializer(PhoneNumber.class, new PhoneNumberDeserializer());
    }
}
```

Grouping related handlers simplifies registration and configuration testing. However, avoid creating one giant module with no clear boundaries; split modules by domain or integration boundary where appropriate.

### 5.2. When Is `SimpleModule` Appropriate?

`SimpleModule` fits registrations keyed by concrete types such as `Money.class`, `PhoneNumber.class`, or `LegacyStatus.class`.

For generic types needing to distinguish `Box<String>` from `Box<Integer>`, registering serializers/deserializers by raw class may be insufficient because both share the raw type `Box.class`. When selection depends on `JavaType`/generic parameters, use advanced extension points like `Serializers`, `Deserializers`, `BeanSerializerModifier`, or `BeanDeserializerModifier`, or design dedicated value types so handlers do not have to guess generic arguments.

## 6. Testing Serializers via JSON Output

Using JUnit 5:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.*;

class MoneyModuleTest {
    private ObjectMapper mapper;

    @BeforeEach
    void setUp() {
        mapper = new ObjectMapper();
        mapper.registerModule(new MoneyModule());
    }

    @Test
    void serializesMoneyAsCanonicalString() throws Exception {
        Money money = new Money("VND", new BigDecimal("1500.00"));

        String json = mapper.writeValueAsString(money);
        JsonNode node = mapper.readTree(json);

        assertTrue(node.isTextual());
        assertEquals("VND 1500.00", node.asText());
    }
}
```

The test parses the output into `JsonNode` to verify it is a JSON string, rather than just inspecting text content. If the serializer accidentally wrote `1500.00` as a JSON number or object, the node-type assertion catches it.

You can assert exact JSON strings when string formatting is the wire contract, though structural/type assertions are usually more resilient to unrelated whitespace or formatting changes.

## 7. Testing Deserializers with Valid Input

```java
@Test
void deserializesCanonicalMoneyString() throws Exception {
    Money money = mapper.readValue("\"VND 1500.00\"", Money.class);

    assertEquals("VND", money.currency());
    assertEquals(new BigDecimal("1500.00"), money.amount());
}
```

Checking each component shows whether failures occur in currency or amount. `BigDecimal.equals()` distinguishes scale, so `1500.00` differs from `1500.0` under equality. If the contract cares only about numeric value, use `compareTo()`:

```java
assertEquals(0, money.amount().compareTo(new BigDecimal("1500.0")));
```

If scale is part of the monetary contract, keep explicit scale assertions. Do not normalize scale arbitrarily in tests, as that can hide important discrepancies in financial data.

## 8. Testing Round-Trip

Round-trip tests verify whether a value serialized and deserialized returns to the expected value:

```java
@Test
void roundTripsMoney() throws Exception {
    Money original = new Money("USD", new BigDecimal("12.50"));

    byte[] json = mapper.writeValueAsBytes(original);
    Money restored = mapper.readValue(json, Money.class);

    assertEquals(original, restored);
}
```

Round-tripping is helpful when a serializer and deserializer are designed as a pair for the same wire format. However, it does not replace independent tests:

- Serializer and deserializer may share symmetric bugs.
- Both may agree on a format that violates the contract.
- A round-trip test does not prove payloads sent by older clients still parse.
- A round-trip test does not verify failures on mistyped or malformed inputs.

Therefore, maintain separate canonical output tests, canonical input tests, round-trip tests, and negative tests.

## 9. Testing Mistyped Tokens and Invalid Formats

Custom deserializers must reject inputs violating the contract:

```java
@Test
void rejectsNumberToken() {
    assertThrows(JsonMappingException.class,
            () -> mapper.readValue("1500", Money.class));
}

@Test
void rejectsMalformedMoneyText() {
    assertThrows(JsonMappingException.class,
            () -> mapper.readValue("\"1500 VND\"", Money.class));
}

@Test
void rejectsUnknownCurrencyShape() {
    assertThrows(JsonMappingException.class,
            () -> mapper.readValue("\"VN 1500.00\"", Money.class));
}
```

These tests confirm the parser does not silently coerce a JSON number into a string or accept malformed strings.

### 9.1. Testing Malformed JSON Separately

```java
@Test
void malformedJsonFailsBeforeMoneyDeserializerCanReadValue() {
    assertThrows(JsonProcessingException.class,
            () -> mapper.readValue("\"VND 1500.00", Money.class));
}
```

Syntax errors can occur before the custom deserializer is ever invoked. If verifying the exact error kind, catch `JsonParseException` per your Jackson version. Do not lump this test into invalid money format tests.

### 9.2. Checking Path Information When Deserializing Nested Properties

Example:

```java
public record Invoice(Money total) {
}
```

Input:

```json
{
  "total": "1500 VND"
}
```

Jackson wraps errors with the `total` property path. Tests can inspect the path/reference chain:

```java
@Test
void reportsInvalidNestedMoneyProperty() {
    JsonMappingException exception = assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue("{\"total\":\"1500 VND\"}", Invoice.class));

    assertFalse(exception.getPath().isEmpty());
    assertEquals("total", exception.getPath().get(0).getFieldName());
}
```

Do not depend on full exception messages since wording can change across Jackson versions. Paths and exception types are much more stable for testing.

## 10. Testing Null Semantics

Ordinarily, Jackson handles JSON `null` via a null value provider; a custom deserializer's `deserialize()` method is not necessarily invoked for null tokens. By default, `null` for reference types becomes Java `null`, unless null-handling annotations or configurations specify otherwise.

Tests:

```java
@Test
void mapsJsonNullToJavaNullByDefault() throws Exception {
    Money money = mapper.readValue("null", Money.class);
    assertNull(money);
}

@Test
void writesNullAsJsonNull() throws Exception {
    String json = mapper.writeValueAsString(null);
    assertEquals("null", json);
}
```

If custom null semantics are needed for a specific type, override `getNullValue(DeserializationContext)` or configure property-level null handling using appropriate annotations/settings. Test root nulls and nested property nulls separately, as property-level settings can override mapper defaults.

Do not rely on `deserialize()` assuming it receives every null case. If logic must distinguish missing fields from explicit nulls, a regular DTO may not suffice; represent absent/null/value states via specialized types or deserializers.

## 11. Testing Custom Handlers in Nested Objects

A module registered for `Money.class` should also apply when `Money` is a property of another object:

```java
public record Invoice(String id, Money total) {
}
```

Serialization test:

```java
@Test
void usesMoneySerializerForNestedProperty() throws Exception {
    Invoice invoice = new Invoice(
            "INV-100",
            new Money("VND", new BigDecimal("1500.00")));

    JsonNode json = mapper.readTree(mapper.writeValueAsString(invoice));

    assertEquals("INV-100", json.path("id").asText());
    assertTrue(json.path("total").isTextual());
    assertEquals("VND 1500.00", json.path("total").asText());
}
```

Deserialization test:

```java
@Test
void usesMoneyDeserializerForNestedProperty() throws Exception {
    Invoice invoice = mapper.readValue(
            """
            {"id":"INV-100","total":"VND 1500.00"}
            """,
            Invoice.class);

    assertEquals("INV-100", invoice.id());
    assertEquals(new Money("VND", new BigDecimal("1500.00")), invoice.total());
}
```

This test matters because applications rarely serialize value objects only at the root. Most custom types appear inside DTOs, collections, maps, or nested object graphs.

## 12. Testing Collections and Maps

Type-registered custom serializers/deserializers can apply to each collection element:

```java
@Test
void serializesMoneyCollection() throws Exception {
    List<Money> values = List.of(
            new Money("VND", new BigDecimal("100")),
            new Money("USD", new BigDecimal("2.50")));

    JsonNode json = mapper.readTree(mapper.writeValueAsString(values));

    assertTrue(json.isArray());
    assertEquals("VND 100", json.get(0).asText());
    assertEquals("USD 2.50", json.get(1).asText());
}
```

Collection deserialization:

```java
@Test
void deserializesMoneyCollection() throws Exception {
    List<Money> values = mapper.readValue(
            "[\"VND 100\",\"USD 2.50\"]",
            new TypeReference<List<Money>>() {});

    assertEquals(2, values.size());
    assertEquals("VND", values.get(0).currency());
    assertEquals("USD", values.get(1).currency());
}
```

For maps, distinguish map values from map keys. `addSerializer(Money.class, ...)` registers a serializer for values of type `Money`; it does not turn `Money` into a JSON object key. JSON object keys are strings, so if `Money` is used as a key, a separate key serializer/deserializer and a clear key-string convention are required.

## 13. Testing Key Serializers and Key Deserializers

Suppose a map uses `CurrencyCode` as keys. A module can register:

```java
addKeySerializer(CurrencyCode.class, new CurrencyCodeKeySerializer());
addKeyDeserializer(CurrencyCode.class, new CurrencyCodeKeyDeserializer());
```

Key serializers typically write field names via `JsonGenerator.writeFieldName(...)`; key deserializers receive field names from the parser/context. Tests should confirm:

- Keys serialize as the expected JSON field names.
- Valid keys deserialize back to the expected type.
- Malformed keys are rejected.
- Distinct keys are not normalized into the same string causing overwrites.

Do not test a key serializer by calling `writeValueAsString(key)`, because that exercises the scalar serializer rather than the map key serializer. Put the key inside a `Map<CurrencyCode, Value>` and serialize/deserialize the map to exercise the true extension point.

## 14. Testing Module Registration

A module can compile yet never be registered on the production mapper. Tests must prove the actual mapper invokes the handlers:

```java
@Test
void registeredModuleControlsMoneyWireFormat() throws Exception {
    ObjectMapper configuredMapper = new ObjectMapper()
            .registerModule(new MoneyModule());

    String json = configuredMapper.writeValueAsString(
            new Money("EUR", new BigDecimal("9.99")));

    assertEquals("\"EUR 9.99\"", json);
}
```

Without the module registered, Jackson would handle `Money` via bean introspection or fail depending on the model. Asserting the canonical output proves the module actually took effect.

### 14.1. Module IDs and Duplicate Registration

Give modules meaningful names:

```java
super("money-module");
```

Module names assist diagnostics and support Jackson's module registration mechanism. When `MapperFeature.IGNORE_DUPLICATE_MODULE_REGISTRATIONS` is active, modules with duplicate type IDs may be ignored per configuration. Do not rely on re-registering a module to overwrite an earlier handler; construct the mapper with a single, clean final configuration and test the selected module.

### 14.2. Registration via `findAndRegisterModules()`

`ObjectMapper.findAndRegisterModules()` discovers modules via service loading. This is convenient when dependencies ship service metadata and the runtime preserves it.

However, tests should not implicitly rely on classpath scanning when a module is a mandatory part of the contract. For critical business modules, explicit registration in mapper configuration is easier to read and control. If production intentionally uses auto-discovery, include an integration test confirming the production mapper loaded the module.

## 15. Testing Annotation-Level Serializers and Deserializers

In addition to type-wide module registration, Jackson allows specifying handlers on a class or property via annotations:

```java
public class LegacyRecord {
    @JsonSerialize(using = LegacyCodeSerializer.class)
    @JsonDeserialize(using = LegacyCodeDeserializer.class)
    private LegacyCode code;

    // getters and setters
}
```

Tests should verify that the annotated property uses the custom handler while other properties of the same type elsewhere retain the intended default or module policy.

Annotation-level handlers fit formats unique to one property. Module registration fits value types sharing the same wire representation everywhere. Avoid combining annotations and modules to declare conflicting formats at the same location without tests confirming which handler wins.

## 16. Testing Custom Deserializers on Structurally Invalid Tokens

A scalar deserializer checks the token type. An object deserializer must also check field names and token boundaries:

```java
@Override
public Coordinate deserialize(JsonParser parser,
                              DeserializationContext context) throws IOException {
    if (!parser.isExpectedStartObjectToken()) {
        return (Coordinate) context.handleUnexpectedToken(
                Coordinate.class, parser);
    }

    Integer x = null;
    Integer y = null;

    while (parser.nextToken() != JsonToken.END_OBJECT) {
        String fieldName = parser.currentName();
        parser.nextToken();

        if ("x".equals(fieldName)) {
            x = parser.getIntValue();
        } else if ("y".equals(fieldName)) {
            y = parser.getIntValue();
        } else {
            context.handleUnknownProperty(
                    parser, this, Coordinate.class, fieldName);
        }
    }

    if (x == null || y == null) {
        throw JsonMappingException.from(parser, "Coordinate requires x and y");
    }

    return new Coordinate(x, y);
}
```

This is an illustrative skeleton; production implementations must handle `END_OBJECT`/end-of-input, nulls, duplicate fields, unknown properties, and coercions per policy. For most ordinary objects, let Jackson bind beans/records using its default deserializer and customize only properties with truly special formats. Re-implementing full object binding increases maintenance burden and risks skipping Databind features.

Negative tests should cover:

- Root token is not an object.
- Missing required field.
- Field with mistyped token.
- Unknown field.
- Duplicate field.
- Truncated JSON mid-object.
- Value exceeding Java type bounds.

## 17. Testing Deserializers with Contextual Behavior

A deserializer can implement `ContextualDeserializer` when reading behavior depends on property annotations or generic types. In that case, tests calling only `readValue()` at the root miss contextual paths.

For example, a `FlexibleCodeDeserializer` might parse the same `Code` type against different patterns depending on a property annotation. Tests must create a model with at least two properties of the same type carrying different metadata:

```java
public record PartnerPayload(
        @CodeFormat("[A-Z]{3}-[0-9]{2}") Code externalCode,
        @CodeFormat("[0-9]{6}") Code internalCode) {
}
```

Then deserialize a payload containing both fields and verify each property applied its own pattern. Also test sending an input valid only for the first property's pattern into the second property; the deserializer must reject it.

For contextual deserializers, avoid storing `BeanProperty` or mutable request state inside a shared instance. `createContextual()` should return an immutable instance configured for that property. Tests should verify that two properties do not leak configuration to each other under concurrent mapper usage.

## 18. Testing Custom Serializers/Deserializers with Generic Types

A `SimpleModule` registered by raw class cannot distinguish types such as:

```java
Box<String>
Box<Integer>
```

Both share raw class `Box.class`, yet their contents must deserialize differently. If a custom handler depends on generic parameters, test with concrete `JavaType`s:

```java
JavaType type = mapper.getTypeFactory()
        .constructParametricType(Box.class, String.class);

Box<String> box = mapper.readValue(json, type);
```

Test at least two distinct parameter types plus nested generic types. If the current module registers only by raw class, verify that it does not mistakenly read every `Box<T>` as the same type. You may need `ContextualDeserializer`, `Deserializers`, or type-specific adapters.

## 19. Testing Module Modifiers

A module can register a `BeanSerializerModifier` or `BeanDeserializerModifier` to alter how Jackson constructs handlers for beans. When using modifiers, test through the mapper after registering the module and inspect actual bean input/output.

For instance, a modifier may swap a serializer for a bean type or customize property writers. Modifiers typically run when serializers/deserializers are constructed, and the results are cached. Therefore:

- Register modules before the mapper is used.
- Do not change modifiers dynamically per request.
- Test both annotated and unannotated beans.
- Test nested properties to confirm the modifier applies at the right scope.
- Test with a fresh mapper after configuration changes; do not expect old caches to reflect updated settings.

If a modifier serves only a single concrete type, consider registering an explicit serializer/deserializer instead, which is simpler to understand and test.

## 20. Testing Configuration Precedence and Conflicts

A single property can be influenced simultaneously by:

- `@JsonSerialize`/`@JsonDeserialize` annotations.
- Mix-in annotations.
- Serializers/deserializers registered in a module.
- Module modifiers.
- Default Databind serializers/deserializers.

Do not rely on broad assumptions like "modules always win" or "annotations always win" in every scenario. Jackson merges metadata based on extension point type and property context. When configurations overlap, write tests against the final mapper to confirm which handler is actually selected.

A helpful technique is using two handlers with distinct output markers in test fixtures to observe which handler was chosen. Do not leave marker/debug serializers in production code.

## 21. Testing That Custom Serializers Do Not Leak Data

Serializers often decide which fields appear in output. If a model holds tokens, passwords, or internal metadata, tests must confirm they are absent from JSON output.

Example:

```java
@Test
void doesNotSerializeInternalSecret() throws Exception {
    ApiCredential credential = new ApiCredential("client-1", "secret-value");

    String json = mapper.writeValueAsString(credential);
    JsonNode node = mapper.readTree(json);

    assertFalse(node.has("secret"));
    assertFalse(json.contains("secret-value"));
}
```

If a custom serializer constructs object output manually, verify that every emitted field belongs to an allowlist. Do not assert only that expected fields exist; also assert sensitive fields are absent.

Serializers do not replace authorization. Hiding a field during serialization does not prevent other services or endpoints from accessing that value.

## 22. Testing Determinism and Canonical Representation

If a custom serializer produces output used for signatures, hashes, or cache keys, output may require determinism. In such cases, tests must verify:

- Identical inputs produce identical bytes within the same contract/version.
- Whether field order is specified.
- Whether decimals preserve scale or normalize.
- Whether dates/times keep fixed timezone and precision.
- Whether Unicode normalization is part of the contract.
- Whether null/missing/empty have distinct representations.

Do not treat regular JSON output as canonical bytes for signing unless a clear canonicalization rule is defined. JSON object property order is not always part of the contract. If signatures depend on bytes, use a canonical JSON specification or a signature scheme designed for that purpose.

## 23. Testing Exception Mapping and Error Paths

Custom deserializers can throw `JsonMappingException` with parser context. Jackson typically wraps or appends path segments when errors occur inside nested properties or lists.

Example testing an invalid element inside a list:

```java
@Test
void reportsInvalidMoneyInsideCollection() {
    String json = "[\"VND 10\",\"not-money\"]";

    JsonMappingException exception = assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, new TypeReference<List<Money>>() {}));

    assertFalse(exception.getPath().isEmpty());
}
```

For root collections, the path may contain an index rather than a field name. Tests should verify the relevant path segment without pinning entire error messages or stack traces.

At the API boundary, translate mapping errors into stable responses such as `INVALID_FIELD_FORMAT`. Never return stack traces or raw input containing potential secrets to clients.

## 24. Testing Thread Safety and Lifecycle

Jackson mappers are typically shared once configured; serializers and deserializers can be cached and invoked concurrently. Custom handlers should be stateless or hold only immutable configuration.

Do not store per-request data in instance fields:

```java
// Avoid: this state can be shared across concurrent requests.
private String currentCurrency;
```

Use local variables inside `serialize()`/`deserialize()`, or immutable contextual instances when per-property configuration is needed.

If a handler requires an internal cache, use a thread-safe, bounded structure. Avoid retaining `JsonParser`, `JsonGenerator`, request objects, or mutable `BeanProperty` references after the callback completes.

A concurrency test can serialize/deserialize the same type across multiple threads and confirm no cross-request leakage occurs. Still, design handlers statelessly first; concurrency tests supplement rather than replace sound design.

## 25. Testing Production Mappers in Spring

In Spring Boot, modules can be registered as `Module` beans and picked up by the auto-configured `ObjectMapper` depending on version and configuration:

```java
@Configuration
public class JacksonConfiguration {
    @Bean
    public Module moneyModule() {
        return new MoneyModule();
    }
}
```

Do not assume every Spring application uses only one mapper. Separate mappers may exist for HTTP, message brokers, file imports, or distinct `@Qualifier` beans.

Test the bean configuration:

```java
@SpringBootTest
class MoneyModuleConfigurationTest {
    @Autowired
    ObjectMapper objectMapper;

    @Test
    void applicationMapperUsesMoneyModule() throws Exception {
        String json = objectMapper.writeValueAsString(
                new Money("VND", new BigDecimal("1500.00")));

        assertEquals("\"VND 1500.00\"", json);
    }
}
```

This test confirms the injected mapper in the application context includes the module. If an endpoint uses a different mapper, test the specific HTTP message converter or invoke the endpoint with `MockMvc`/`WebTestClient`.

## 26. Using `@JsonTest` When Appropriate

Spring Boot provides the `@JsonTest` slice for JSON components such as `ObjectMapper`, Jackson modules, and JSON testers. It allows testing serializers/deserializers without starting the full application.

Example:

```java
@JsonTest
class MoneyJsonSliceTest {
    @Autowired
    JacksonTester<Money> json;

    @Test
    void writesMoneyAsString() throws Exception {
        Money money = new Money("VND", new BigDecimal("1500.00"));

        assertThat(json.write(money))
                .extractingJsonPathStringValue("$")
                .isEqualTo("VND 1500.00");
    }
}
```

For the test slice to load custom modules, ensure the module is imported or configured in the test context according to your Spring Boot version. If the slice does not automatically pick up your application's module bean, add explicit test configuration. Do not treat `@JsonTest` as automatic proof that HTTP endpoints use the exact same mapper.

## 27. Contract Testing with Golden Files

When wire formats stabilize with multiple sample payloads, store JSON fixtures in `src/test/resources`:

```text
src/test/resources/json/
  money-v1.json
  invoice-v1.json
  partner-event-v2.json
```

Test reading a fixture:

```java
String json = Files.readString(
        Path.of("src/test/resources/json/money-v1.json"),
        StandardCharsets.UTF_8);

Money money = mapper.readValue(json, Money.class);
assertEquals("VND", money.currency());
```

Golden fixtures are valuable for compatibility testing with payloads published by producers. Retain fixtures representing both old and new versions; when altering serializers, tests ensure new outputs do not accidentally break contracts.

Do not store real tokens, passwords, or personal data in fixtures. Use synthetic test data.

## 28. Testing Compatibility When Formats Change

Suppose the old version used a JSON object:

```json
{
  "currency": "VND",
  "amount": 1500.00
}
```

The new version uses a string:

```json
"VND 1500.00"
```

If both must be supported during a migration window, the deserializer can accept both token shapes or the application can use versioned DTOs/readers. In that case, tests must explicitly verify:

- Legacy inputs still parse.
- New canonical inputs parse.
- Output always emits the new canonical representation.
- Inputs matching neither format are rejected.
- Removal of legacy format support is governed by a versioning/deprecation policy.

Do not expand parsers indefinitely to accept every historical variant. Document the compatibility window and track metrics to see whether producers still send the old format.

## 29. Testing That Modules Do Not Override Unrelated Types

A domain module should affect only its registered types. Test an ordinary type alongside it:

```java
@Test
void leavesOrdinaryStringSerializationUnchanged() throws Exception {
    String json = mapper.writeValueAsString("hello");
    assertEquals("\"hello\"", json);
}
```

If a module registers global modifiers, also test unrelated beans to verify no unintended serialization changes occur.

For modules with multiple handlers, test each handler independently and at least one integrated object graph to catch interactions.

## 30. Testing Without Depending on Property Order

If a serializer writes an object with multiple fields, do not assume JSON property order is part of the contract. Example:

```java
JsonNode expected = mapper.readTree("""
        {"id":"INV-100","total":"VND 1500.00"}
        """);
JsonNode actual = mapper.readTree(mapper.writeValueAsString(invoice));

assertEquals(expected, actual);
```

Tree comparison verifies structure and values without forcing the serializer to emit properties in a fixed textual sequence. If downstream signs bytes or mandates canonical ordering, establish a separate canonicalization contract and test bytes against that standard.

## 31. Module Testing Matrix

A comprehensive test suite can be structured as follows:

| Test group | Example | What to prove |
|---|---|---|
| Serializer unit/contract | `Money` → JSON string | Output type and format are correct |
| Deserializer unit/contract | JSON string → `Money` | Currency/amount match |
| Round-trip | Object → JSON → object | Values preserved per contract |
| Invalid token | Number/object instead of string | Mapping rejects wrong token |
| Invalid value | Malformed money string | Deserializer reports mapping error |
| Null | Root/property `null` | Null policy works as designed |
| Nested object | `Invoice.total` | Module applies to nested properties |
| Collection | `List<Money>` | Handler applies to every element |
| Map key | `Map<CurrencyCode, ...>` | Key serializer/deserializer works |
| Module registration | Production/test mapper | Module is actually loaded |
| Annotation interaction | Property with `using` | Right handler takes precedence |
| Contextual behavior | Two properties, same type, different annotations | Metadata does not leak between properties |
| Generic types | `Box<String>` vs `Box<Integer>` | Generic arguments handled accurately |
| Error path | Invalid nested/list item | Path points to right property/index |
| Concurrency | Multiple threads sharing mapper | Handlers share no mutable state |
| Regression | Old/new golden payloads | Contract compatibility intact |
| Integration | HTTP converter/message mapper | Exact mapper used at real boundaries |

Not every module needs all categories. Select tests matching the extension points actually used, while always covering canonical input/output, negative cases, and registration.

## 32. Organizing Tests and Fixtures

A sample directory layout:

```text
src/test/java/
  com/example/json/
    MoneySerializerTest.java
    MoneyDeserializerTest.java
    MoneyModuleTest.java
    MoneyModuleIntegrationTest.java
    MoneyContractCompatibilityTest.java

src/test/resources/
  json/
    money-v1.json
    invoice-v1.json
```

Separating serializer and deserializer tests makes isolating failures straightforward. Module tests focus on registration and interactions. Integration tests verify framework-managed mappers. Compatibility tests use fixtures to protect wire contracts across upgrades.

If a module contains only one tiny handler, combining unit tests into one class is fine. Avoid creating empty boilerplate test classes; structure should mirror real code boundaries.

## 33. Common Mistakes When Testing Custom Handlers

| Symptom | Possible cause | Resolution |
|---|---|---|
| Serializer never invoked | Module unregistered or a different mapper is used | Test the final mapper and production configuration |
| JSON output is an object instead of a string | Custom serializer not selected | Check type registration and annotation/property overrides |
| Deserializer accepts wrong tokens | `JsonToken` not checked | Validate token before reading value |
| Null test bypasses `deserialize()` | Jackson handles null via null provider | Override/test `getNullValue()` or property null policy |
| Round-trip passes, contract fails | Both handlers share the same bug | Test canonical input and output independently |
| Nested property uses default handler | Module/target type not applied as expected | Test object graphs and inspect mapper configuration |
| Map key is not converted | Registered only value serializer | Register key serializer/deserializer separately |
| Generic type binds wrong argument | Handler registered only by raw class | Use contextual/type-aware extension points |
| Tests depend on exception messages | Wording changes across versions | Assert exception types and required paths |
| Unit tests pass, HTTP fails | HTTP converter uses a different mapper | Run integration tests through endpoint/converter |
| Concurrency corrupts data | Custom handler holds mutable request state | Keep handlers stateless or contextually immutable |
| Module registration ignored | Duplicate module ID or auto-discovery differs by env | Register explicitly and test the final mapper |

## 34. Workflow for Developing a Custom Module

When adding a custom serializer/deserializer, follow this sequence:

1. Define the wire contract with sample input and output JSON.
2. Determine whether the handler applies type-wide, per property, to map keys, or to generic types.
3. Write the serializer using `JsonGenerator`'s typed APIs.
4. Write the deserializer checking tokens, formats, and data bounds.
5. Define handling for null, missing, unknown fields, and mapping errors.
6. Package handlers in a `SimpleModule` or suitable extension point.
7. Register the module before the mapper is used.
8. Write tests for output, input, round-trip, negative cases, and nulls.
9. Test nested objects, collections/maps, and property context if applicable.
10. Test the actual framework/integration mapper.
11. Verify handlers are stateless/thread-safe with no side effects.
12. Retain compatibility fixtures to guard the contract across upgrades.

## 35. Key Takeaways

Serializers decide how Java values become JSON; deserializers read tokens to construct Java values; modules package handlers together with Databind settings. Custom handlers must be verified at the wire-contract level: does output have the expected token type/format, does canonical input build the right object, are invalid inputs rejected, and are nulls and nested errors handled properly.

Test serializers and deserializers independently, supplement with round-trips without relying on them exclusively, verify module registration on the actual mapper, and cover nested objects, collections, map keys, and generic/contextual types when used by the application. Keep custom handlers immutable, side-effect-free, and built on typed generator/parser APIs. Testing modules with both unit and integration tests catches wire-format changes early and prevents compatibility regressions.
