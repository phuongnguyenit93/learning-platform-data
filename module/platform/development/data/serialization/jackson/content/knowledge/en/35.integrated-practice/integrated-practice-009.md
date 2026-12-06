# Writing a Module for Custom Value Types and Testing Bidirectional Conversion

In a domain model, many values should not be represented as `String`, `long`, or `BigDecimal` everywhere. For example, order codes, account numbers, email addresses, phone numbers, currencies, and country codes have their own validity rules. You can wrap each value into a **value object** to protect invariants and clarify the data type's meaning.

When Jackson serializes/deserializes these custom types, the application must decide on the wire representation: a string, a number, or a JSON object with multiple fields. If you want to keep domain classes independent of Jackson annotations, you can write a **Jackson module** registering serializers and deserializers for those value objects. A module centralizes conversion rules in one place, allowing multiple endpoints and mappers to share the same contract.

This practice builds `OrderId` as a JSON string and `Money` as a JSON object. Then it registers them in a `SimpleModule`, tests Java → JSON and JSON → Java, and verifies round-trips, nested objects, collections, map keys, nulls, and invalid inputs.

## 1. Value Objects and Wire Representations

A value object represents a value with its own meaning and rules. Example:

```java
OrderId id = OrderId.of("ORD-00001234");
```

This value differs from an arbitrary `String` because it must follow the order ID format. If every method accepts `String`, code can accidentally pass an email address into an order ID position. Using `OrderId` helps the compiler distinguish the two concepts.

Jackson needs to know how to represent value objects in JSON. There are two common choices:

**Scalar representation:** the value object is represented as a JSON primitive.

```json
"ORD-00001234"
```

**Structured representation:** the value object is represented as an object with explicit fields.

```json
{
  "amount": 125.50,
  "currency": "USD"
}
```

Choose the representation based on the public contract and evolvability. Identifiers generally suit scalar strings. A monetary value combining amount and currency generally suits an object so the currency unit is never lost.

## 2. Creating an Immutable Value Object

Suppose `OrderId` is an immutable class. The constructor is private so every instance passes through a factory method enforcing formatting rules.

```java
import java.util.Objects;
import java.util.regex.Pattern;

public final class OrderId {
    private static final Pattern FORMAT = Pattern.compile("ORD-[0-9]{8}");

    private final String value;

    private OrderId(String value) {
        this.value = value;
    }

    public static OrderId of(String value) {
        Objects.requireNonNull(value, "OrderId must not be null");
        if (!FORMAT.matcher(value).matches()) {
            throw new IllegalArgumentException(
                "OrderId must match ORD- followed by 8 digits"
            );
        }
        return new OrderId(value);
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderId)) return false;
        OrderId that = (OrderId) other;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return value;
    }
}
```

Key points:

- The value object protects its own invariants without depending on Jackson.
- `equals()` and `hashCode()` rely on the inner value for stable testing and map key usage.
- `toString()` supports logging/debugging, yet should not serve as an implicit serializer if wire formats need strict control.
- The factory method rejects bad values instead of constructing invalid instances.

The Jackson deserializer will call `OrderId.of()`. Consequently, JSON data cannot construct an `OrderId` that bypasses domain validation.

## 3. Serializer and Deserializer for Scalar Value Objects

The serializer converts `OrderId` to a JSON string. The deserializer requires the input token to be a JSON string, then invokes the factory method.

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.ser.std.StdScalarSerializer;

import java.io.IOException;

public final class OrderIdSerializer extends StdScalarSerializer<OrderId> {
    public OrderIdSerializer() {
        super(OrderId.class);
    }

    @Override
    public void serialize(
            OrderId value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {
        generator.writeString(value.value());
    }
}
```

Deserializer:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.deser.std.StdScalarDeserializer;

import java.io.IOException;

public final class OrderIdDeserializer extends StdScalarDeserializer<OrderId> {
    public OrderIdDeserializer() {
        super(OrderId.class);
    }

    @Override
    public OrderId deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        if (!parser.hasToken(JsonToken.VALUE_STRING)) {
            return (OrderId) context.handleUnexpectedToken(OrderId.class, parser);
        }

        String rawValue = parser.getText();
        try {
            return OrderId.of(rawValue);
        } catch (IllegalArgumentException exception) {
            throw JsonMappingException.from(
                parser,
                "Invalid OrderId value: " + exception.getMessage(),
                exception
            );
        }
    }
}
```

The deserializer handles two layers of checks:

1. **JSON type:** accepts only `VALUE_STRING` tokens. Numbers, booleans, objects, and arrays are not coerced into strings.
2. **Domain value:** the string must match the `OrderId` format. Otherwise, Jackson throws a mapping exception wrapping the value object's validation error.

Do not call `parser.getValueAsString()` and accept arbitrary tokens when the contract specifies a JSON string. Broad coercion could let a client send `1234` when the contract requires `"1234"` and still be accepted.

## 4. Creating a Structured Value Object

Example `Money` containing amount and currency:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public final class Money {
    private final BigDecimal amount;
    private final Currency currency;

    private Money(BigDecimal amount, Currency currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public static Money of(BigDecimal amount, Currency currency) {
        Objects.requireNonNull(amount, "amount must not be null");
        Objects.requireNonNull(currency, "currency must not be null");
        return new Money(amount, currency);
    }

    public BigDecimal amount() {
        return amount;
    }

    public Currency currency() {
        return currency;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Money)) return false;
        Money that = (Money) other;
        return amount.compareTo(that.amount) == 0
            && currency.equals(that.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(amount.stripTrailingZeros(), currency);
    }
}
```

`BigDecimal.equals()` distinguishes scale, so `125.5` and `125.50` are not equal under `equals()` even though numerically equal. In this example, `Money.equals()` uses `compareTo()` for numeric equality and `hashCode()` normalizes scale with `stripTrailingZeros()` to preserve the `equals`/`hashCode` contract.

The example sets no fixed scale limit because decimal digits depend on currency and domain. Real applications may enforce scale, rounding mode, negative checks, or amount bounds inside the factory/service per business rules.

## 5. Serializer for the `Money` Object

Chosen JSON representation:

```json
{
  "amount": 125.50,
  "currency": "USD"
}
```

Serializer:

```java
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

        generator.writeStartObject(value);
        generator.writeNumberField("amount", value.amount());
        generator.writeStringField(
            "currency",
            value.currency().getCurrencyCode()
        );
        generator.writeEndObject();
    }
}
```

`writeNumberField()` writes `BigDecimal` as a JSON number, without converting amount to a string. Consumers must support appropriate decimal semantics. If the contract requires preserving scale or avoiding numeric handling differences across languages, decimal strings or integer minor units can be chosen instead of JSON numbers; decide this before publishing the contract.

## 6. Deserializer for the `Money` Object

The deserializer must verify the root is an object, both required fields have appropriate types, and the currency code is valid.

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.JsonNode;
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
            DeserializationContext context) throws IOException {

        JsonNode node = parser.getCodec().readTree(parser);
        if (node == null || !node.isObject()) {
            return (Money) context.handleUnexpectedToken(Money.class, parser);
        }

        JsonNode amountNode = node.get("amount");
        JsonNode currencyNode = node.get("currency");

        if (amountNode == null || !amountNode.isNumber()) {
            throw JsonMappingException.from(
                parser,
                "Money field 'amount' must be a JSON number"
            );
        }

        if (currencyNode == null || !currencyNode.isTextual()) {
            throw JsonMappingException.from(
                parser,
                "Money field 'currency' must be a JSON string"
            );
        }

        try {
            BigDecimal amount = amountNode.decimalValue();
            Currency currency = Currency.getInstance(currencyNode.textValue());
            return Money.of(amount, currency);
        } catch (IllegalArgumentException exception) {
            throw JsonMappingException.from(
                parser,
                "Invalid Money value: " + exception.getMessage(),
                exception
            );
        }
    }
}
```

This deserializer reads the object into a `JsonNode` and inspects fields. This is concise and fits small objects. For large payloads or tighter streaming control, read tokens directly with `JsonParser` to avoid allocating intermediate trees.

Note: a custom deserializer is responsible for checking the structure it reads. `FAIL_ON_UNKNOWN_PROPERTIES` does not automatically check fields inside `MoneyDeserializer` the way it does when Jackson binds a normal bean. If the contract must reject unknown fields, inspect `node.fieldNames()` and reject keys outside the allowlist. If extension fields must be supported, define explicitly how they are preserved or dropped.

## 7. Grouping Serializers and Deserializers in a `SimpleModule`

`SimpleModule` is a convenient way to register serializers/deserializers for concrete types.

```java
import com.fasterxml.jackson.databind.module.SimpleModule;

public final class DomainValueModule extends SimpleModule {
    public DomainValueModule() {
        super("domain-value-module");

        addSerializer(OrderId.class, new OrderIdSerializer());
        addDeserializer(OrderId.class, new OrderIdDeserializer());

        addSerializer(Money.class, new MoneySerializer());
        addDeserializer(Money.class, new MoneyDeserializer());
    }
}
```

The module has a single responsibility: defining how domain value types convert through Jackson. When adding new types, register their serializers and deserializers here, or split modules by bounded context if the type count grows large.

### 7.1. Registering the Module with `ObjectMapper`

Direct style:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new DomainValueModule());
```

Or using `JsonMapper` builder:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new DomainValueModule())
    .build();
```

Register modules before the mapper is used. Once configured, reuse the mapper rather than altering modules per request.

### 7.2. Do Not Forget Mappers at Every Boundary

An application can have multiple mappers/factories:

- Spring MVC JSON `HttpMessageConverter`.
- Kafka/Rabbit message serializers.
- Redis/cache serializers.
- File import/export.
- HTTP clients calling other services.
- Test fixture utilities.

Registering the module on one mapper does not cause independent mappers to pick it up. Verify every boundary that needs to understand `OrderId` and `Money`.

### 7.3. Module Auto-Discovery

`findAndRegisterModules()` searches for Jackson modules declared via the classpath service provider mechanism. A custom `SimpleModule` is not discovered automatically just by existing in the project. If auto-discovery is desired, package the module and declare the corresponding provider metadata; otherwise, register explicitly via Spring configuration or mapper builders.

## 8. Using Value Objects in DTOs and Nested Objects

Once the module is registered, DTOs can use domain types directly:

```java
import java.util.List;

public class CreateOrderRequest {
    private OrderId orderId;
    private Money total;
    private List<OrderId> relatedOrders;

    public OrderId getOrderId() {
        return orderId;
    }

    public void setOrderId(OrderId orderId) {
        this.orderId = orderId;
    }

    public Money getTotal() {
        return total;
    }

    public void setTotal(Money total) {
        this.total = total;
    }

    public List<OrderId> getRelatedOrders() {
        return relatedOrders;
    }

    public void setRelatedOrders(List<OrderId> relatedOrders) {
        this.relatedOrders = relatedOrders;
    }
}
```

JSON:

```json
{
  "orderId": "ORD-00001234",
  "total": {
    "amount": 125.50,
    "currency": "USD"
  },
  "relatedOrders": [
    "ORD-00001235",
    "ORD-00001236"
  ]
}
```

Jackson applies `OrderId`'s serializer/deserializer to both single properties and collection elements. `Money` uses its defined object representation. The DTO does not need to know regexes or currency parsing; invariants live in the value objects, while wire mapping lives in the module.

## 9. Map Keys Need Separate Key Serializers and Key Deserializers

JSON object keys are always strings. When a value object is used as a `Map` key, regular value serializers/deserializers are insufficient because keys are not written as JSON values; Jackson uses key serializers and key deserializers instead.

Register additionally in the module:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.KeyDeserializer;
import com.fasterxml.jackson.databind.SerializerProvider;

import java.io.IOException;

public final class OrderIdKeySerializer extends JsonSerializer<OrderId> {
    @Override
    public void serialize(
            OrderId value,
            JsonGenerator generator,
            SerializerProvider serializers) throws IOException {
        generator.writeFieldName(value.value());
    }
}

public final class OrderIdKeyDeserializer extends KeyDeserializer {
    @Override
    public Object deserializeKey(
            String key,
            DeserializationContext context) throws IOException {
        try {
            return OrderId.of(key);
        } catch (IllegalArgumentException exception) {
            throw context.weirdKeyException(
                OrderId.class,
                key,
                "Expected an OrderId in ORD-######## format"
            );
        }
    }
}
```

Registration:

```java
addKeySerializer(OrderId.class, new OrderIdKeySerializer());
addKeyDeserializer(OrderId.class, new OrderIdKeyDeserializer());
```

Then:

```java
Map<OrderId, String> labels = new LinkedHashMap<>();
labels.put(OrderId.of("ORD-00001234"), "priority");
```

can be serialized as:

```json
{
  "ORD-00001234": "priority"
}
```

Key serializers are unnecessary if the value object only appears in JSON value positions. Register this extension only when the domain type is actually used as a map key.

## 10. `@JsonValue` and `@JsonCreator` vs. Custom Modules

For a simple value object, Jackson annotations may suffice:

```java
public final class OrderId {
    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public OrderId(String value) {
        this.value = validate(value);
    }

    @JsonValue
    public String value() {
        return value;
    }
}
```

`@JsonValue` specifies the value emitted when serializing the object; `@JsonCreator(DELEGATING)` accepts a scalar JSON value and creates the instance.

| Approach | Best When | Trade-off |
|---|---|---|
| `@JsonValue` + `@JsonCreator` | Simple type where Jackson annotations in domain types are acceptable | Domain depends on Jackson; easy to read and concise |
| Custom serializer/deserializer | Type needs custom mapping logic or strict token/error control | Must write and test conversion code |
| `SimpleModule` | Multiple types share policy or domain must avoid Jackson dependency | Centralizes registration; must ensure every mapper installs the module |
| Mix-in | Original class cannot be edited yet Jackson metadata is desired | Configuration can be harder to locate with many mix-ins |

No need to build a module for every scalar wrapper if annotations satisfy the contract. A module shines when keeping the domain module free of Jackson dependencies or grouping multiple mappings into a single integration adapter.

## 11. Testing the Serializer: Java Value → JSON

Serializer tests must verify the right wire representation. Do not compare raw output strings if object field ordering is not part of the contract.

```java
class DomainValueModuleSerializationTest {
    private final ObjectMapper mapper = JsonMapper.builder()
        .addModule(new DomainValueModule())
        .build();

    @Test
    void serializesOrderIdAsString() throws Exception {
        String json = mapper.writeValueAsString(
            OrderId.of("ORD-00001234")
        );

        assertEquals("\"ORD-00001234\"", json);
    }

    @Test
    void serializesMoneyAsObject() throws Exception {
        Money money = Money.of(
            new BigDecimal("125.50"),
            Currency.getInstance("USD")
        );

        JsonNode json = mapper.readTree(mapper.writeValueAsBytes(money));

        assertEquals(new BigDecimal("125.50"), json.get("amount").decimalValue());
        assertEquals("USD", json.get("currency").asText());
    }
}
```

For `OrderId`, a scalar JSON string is the contract, so exact string comparison makes sense. For `Money`, assert tree fields/values to avoid coupling to field emission order.

## 12. Testing the Deserializer: JSON → Java Value

Verify valid inputs:

```java
class DomainValueModuleDeserializationTest {
    private final ObjectMapper mapper = JsonMapper.builder()
        .addModule(new DomainValueModule())
        .build();

    @Test
    void deserializesOrderIdFromString() throws Exception {
        OrderId id = mapper.readValue(
            "\"ORD-00001234\"",
            OrderId.class
        );

        assertEquals(OrderId.of("ORD-00001234"), id);
    }

    @Test
    void deserializesMoneyFromObject() throws Exception {
        Money money = mapper.readValue(
            """
            {
              "amount": 125.50,
              "currency": "USD"
            }
            """,
            Money.class
        );

        assertEquals(new BigDecimal("125.50"), money.amount());
        assertEquals(Currency.getInstance("USD"), money.currency());
    }
}
```

Independent deserializer tests pinpoint errors on the read side. If only round-trips are tested and both serializer and deserializer share the same bug, the two bugs can mask each other.

## 13. Testing Bidirectional Round-Trips

Round-trip tests confirm a value object equals its original value after serialization and deserialization:

```java
@Test
void orderIdRoundTrips() throws Exception {
    OrderId original = OrderId.of("ORD-00001234");

    String json = mapper.writeValueAsString(original);
    OrderId restored = mapper.readValue(json, OrderId.class);

    assertEquals(original, restored);
}

@Test
void moneyRoundTrips() throws Exception {
    Money original = Money.of(
        new BigDecimal("125.50"),
        Currency.getInstance("USD")
    );

    byte[] json = mapper.writeValueAsBytes(original);
    Money restored = mapper.readValue(json, Money.class);

    assertEquals(original, restored);
}
```

Round-trip is necessary but insufficient. Serializer and deserializer might agree on a representation that violates the contract. Therefore, add independent golden JSON fixtures:

```java
@Test
void readsPublishedOrderIdRepresentation() throws Exception {
    OrderId restored = mapper.readValue(
        "\"ORD-00001234\"",
        OrderId.class
    );

    assertEquals(OrderId.of("ORD-00001234"), restored);
}
```

Golden fixtures must come from the API contract, never generated automatically by the serializer under test.

## 14. Testing Nested Objects and Collections

Define an envelope:

```java
public class OrderEnvelope {
    private OrderId orderId;
    private Money total;
    private List<OrderId> relatedOrders;

    public OrderEnvelope() {
    }

    // Getters and setters
}
```

Test:

```java
@Test
void roundTripsValueObjectsInsideAnotherDto() throws Exception {
    OrderEnvelope original = new OrderEnvelope();
    original.setOrderId(OrderId.of("ORD-00001234"));
    original.setTotal(Money.of(
        new BigDecimal("125.50"), Currency.getInstance("USD")
    ));
    original.setRelatedOrders(List.of(
        OrderId.of("ORD-00001235"),
        OrderId.of("ORD-00001236")
    ));

    byte[] json = mapper.writeValueAsBytes(original);
    OrderEnvelope restored = mapper.readValue(json, OrderEnvelope.class);

    assertEquals(original.getOrderId(), restored.getOrderId());
    assertEquals(original.getTotal(), restored.getTotal());
    assertEquals(original.getRelatedOrders(), restored.getRelatedOrders());
}
```

Nested tests matter because a module might work when serializing a standalone `OrderId` yet not be registered on the mapper actually used for DTOs or generic collections. Testing at the envelope level verifies the module applies throughout the object graph.

## 15. Testing Map Keys

If the module registers key serializers/deserializers, test both directions:

```java
@Test
void roundTripsOrderIdMapKeys() throws Exception {
    Map<OrderId, String> original = new LinkedHashMap<>();
    original.put(OrderId.of("ORD-00001234"), "priority");

    String json = mapper.writeValueAsString(original);

    Map<OrderId, String> restored = mapper.readValue(
        json,
        new TypeReference<Map<OrderId, String>>() {}
    );

    assertEquals(original, restored);
}
```

`TypeReference` retains generic types so Jackson knows the key is `OrderId`. Passing raw `Map.class` lets type erasure read keys as `String` instead of the value object.

## 16. Testing Invalid Inputs

Deserializers are boundaries receiving untrusted data. Test both wrong JSON types and invalid domain values.

```java
@Test
void rejectsInvalidOrderIdFormat() {
    assertThrows(JsonMappingException.class,
        () -> mapper.readValue("\"BAD-123\"", OrderId.class));
}

@Test
void rejectsNumberWhenOrderIdRequiresString() {
    assertThrows(JsonMappingException.class,
        () -> mapper.readValue("1234", OrderId.class));
}

@Test
void rejectsMoneyWithMissingCurrency() {
    assertThrows(JsonMappingException.class,
        () -> mapper.readValue(
            "{\"amount\":125.50}",
            Money.class
        ));
}

@Test
void rejectsUnknownCurrencyCode() {
    assertThrows(JsonMappingException.class,
        () -> mapper.readValue(
            "{\"amount\":10,\"currency\":\"NOT_A_CURRENCY\"}",
            Money.class
        ));
}
```

Specific exception types may be wrapped by context when deserializing nested properties. In endpoint tests, you may need to assert higher-level exceptions such as Spring's `HttpMessageNotReadableException` wrapping the Jackson error.

## 17. Null and Missing Properties

Jackson handles JSON `null` separately from non-null value serializers/deserializers. For a value object property:

```json
{
  "orderId": null
}
```

custom `OrderIdDeserializer.deserialize()` is typically not called for a null token; Jackson applies the deserializer/context's null handling. If `null` is invalid in a DTO, add `@NotNull`/validation or use a custom null value provider as needed.

Two cases to distinguish:

```json
{}
```

and:

```json
{"orderId":null}
```

With ordinary Java beans, both can leave the property `null` after binding. If the API must distinguish absent from explicit null, use presence wrappers or JSON Patch/Merge Patch semantics; a plain custom value deserializer cannot recover information about an absent key.

Test null policies separately:

```java
@Test
void readsExplicitNullAsNullByDefault() throws Exception {
    OrderId id = mapper.readValue("null", OrderId.class);
    assertNull(id);
}
```

If the domain forbids `null`, check it at the DTO/service boundary instead of making non-null type serializers/deserializers responsible for all field presence rules.

## 18. Testing Custom Modules with Spring Boot

In Spring Boot, register the module on the `ObjectMapper` used by HTTP message converters. One approach is declaring a `Module` bean:

```java
@Configuration
public class JacksonConfiguration {
    @Bean
    public Module domainValueModule() {
        return new DomainValueModule();
    }
}
```

Spring Boot normally auto-registers Jackson `Module` beans onto the auto-configured mapper. Exact mechanisms and conditions depend on Spring Boot version and custom application configuration. If the application defines its own `ObjectMapper` bean or `Jackson2ObjectMapperBuilder`, verify the module is still added to the final mapper.

Testing the mapper bean:

```java
@SpringBootTest
class SpringDomainValueModuleTest {
    @Autowired
    ObjectMapper objectMapper;

    @Test
    void springManagedMapperUsesDomainValueModule() throws Exception {
        OrderId id = objectMapper.readValue(
            "\"ORD-00001234\"",
            OrderId.class
        );

        assertEquals(OrderId.of("ORD-00001234"), id);
    }
}
```

This tests the actual mapper injected in the application. Do not test only `new ObjectMapper()` if production uses the Spring-managed mapper.

### 18.1. Testing the HTTP Boundary

Use `@WebMvcTest`/`MockMvc` to verify request DTOs containing value objects bind properly:

```java
@WebMvcTest(OrderController.class)
class OrderControllerJsonTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void acceptsOrderIdInPublishedScalarFormat() throws Exception {
        mockMvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "orderId": "ORD-00001234"
                    }
                    """))
            .andExpect(status().is2xxSuccessful());
    }
}
```

This example requires the corresponding controller/request DTO and mocked service in your project. `@MockBean` can be replaced with the mock bean annotation suited to your Spring Boot version. The goal is verifying `HttpMessageConverter` uses the module properly.

## 19. Testing the Module Independently of the Application

Have unit tests for the module without Spring dependencies:

- Each value type's serializer.
- Each value type's deserializer.
- Round-trips.
- Nested properties and collections.
- Map keys if supported.
- Null/missing policies.
- Wrong-type and wrong-domain-value inputs.

Follow with integration tests on the production mapper and HTTP/message boundaries. Unit tests prove the module works; integration tests prove the module is registered in the right places.

## 20. Module Registration Order and Serializer Conflicts

An `ObjectMapper` can have multiple modules registered. If two modules register serializers for the same type, the outcome depends on registration/priority order and how the mapper builds its serializer cache. Never leave multiple modules competing for the same type unintentionally.

Rules:

- Each value type should have one canonical serializer/deserializer for the wire contract.
- Centralize module registration in mapper factories/configurations.
- Avoid putting `@JsonSerialize` on a type/property while also registering a different serializer for that type unless precedence is understood.
- When changing modules, create a new mapper or re-initialize the context; never swap modules on an active mapper.
- Test the final mapper after all modules are registered.

If a single endpoint needs a different representation for the same domain type, use a DTO adapter, property-level serializer, or a dedicated mapper with a clear contract. Never change a global serializer to serve one endpoint.

## 21. Generic Value Types and Type Erasure

`SimpleModule.addSerializer(MyType.class, ...)` works for concrete types. For generic wrappers like `Value<T>`, Java type erasure prevents runtime from always knowing `T`.

Example:

```java
public final class Box<T> {
    private final T value;
    public Box(T value) { this.value = value; }
    public T value() { return value; }
}
```

If a serializer needs the generic parameter to pick a representation, you may need:

- `ContextualSerializer`/`ContextualDeserializer` to inspect property/type context.
- `ResolvableSerializer` or resolution hooks when delegating to nested serializers.
- `Serializers`/`Deserializers` providers registered by `JavaType`.
- `TypeReference`/`JavaType` when calling `readValue()` on generic roots.

Never register a serializer for `Object.class` just to handle all wrappers. That intercepts too broadly and breaks other types. For non-generic domain value types, registering by concrete class is simpler and safer.

## 22. Versioning Value Object Wire Representations

Once a JSON representation is published, it becomes part of the contract. For instance, changing `OrderId` from a string:

```json
"ORD-00001234"
```

to an object:

```json
{
  "value": "ORD-00001234"
}
```

is a breaking change for consumers expecting a string. Similarly, changing `Money.amount` from number to string or renaming `currency` to `currencyCode` can break consumers.

Before changing representations:

- Retain old JSON fixtures.
- Determine whether new readers can accept both old and new forms.
- Determine whether new writers must keep emitting the old form during migration.
- Version the API/message if both forms cannot safely coexist.
- Test consumers in other languages, not only Java round-trips.

A deserializer can temporarily accept multiple input forms, yet the writer should emit only one canonical form. Avoid letting output vary depending on which legacy input was just read.

## 23. Scoping and Limiting Custom Module Responsibilities

Custom modules should focus on representation and conversion. Never put database queries, authorization, or workflow logic inside serializers/deserializers.

Do not:

- Look up entities in the database while deserializing `CustomerId`.
- Call external services while serializing `Money`.
- Read request context or security principals inside shared serializers.
- Trigger side effects when reading JSON.
- Use serializers to replace business validation.

Serializers/deserializers can be cached and reused across many requests. Keep them stateless or thread-safe, never storing mutable request-specific state in fields.

Syntactic validation and value object invariants can reside in deserializers/factories. Business checks requiring system state belong after binding in the service/domain layer.

## 24. Common Mistakes

**Creating a value object without overriding `equals`/`hashCode`.** Round-trips create new instances, so identity comparison fails even with equal values. Implement value equality.

**Serializer writing an object when the contract specifies a scalar string.** JSON shape is part of the API contract. Test exact scalar/object representations.

**Deserializer forwarding strings without calling factory validation.** Invalid data can construct invariant-violating value objects. Use validating factories/constructors.

**Accepting arbitrary JSON tokens via coercion.** If the contract requires a string, reject numbers/booleans/objects instead of converting them to text.

**Forgetting to register the deserializer.** Serialization may succeed while reading fails or falls back to default bean mapping. Test both directions.

**Registering the module only on unit-test mappers.** Spring, Kafka, or cache mappers may differ. Test every boundary requiring the module.

**Using a value serializer for map keys.** JSON object keys require dedicated key serializers/key deserializers.

**Assuming `FAIL_ON_UNKNOWN_PROPERTIES` validates fields inside a custom deserializer.** Custom deserializers read nodes/tokens themselves and must enforce their own unknown-field policies.

**Assuming `null` goes through `deserialize()` like a string token.** Jackson handles nulls separately. Define null policies and validate required properties at the right layer.

**Putting business logic or I/O inside a custom module.** Modules convert representations; services/domains handle external state.

**Testing only round-trips.** Serializer and deserializer can share the same contract bug. Add independent golden inputs/outputs and semantic tests.

**Changing wire shapes without versioning.** String to object or number to string is a contract change. Use migration/aliases or version the API/message.

## 25. Workflow for Implementing a Custom Value Type Module

1. Identify value objects and their invariants in the domain.
2. Choose explicit wire representations: scalar or structured object.
3. Keep value object constructors/factories responsible for invariants, free of Jackson dependencies if required by architecture.
4. Write serializers for Java → JSON.
5. Write deserializers for JSON → Java, checking token types and domain values.
6. For structured values, validate required fields, field types, and unknown-field policies.
7. Register serializer/deserializer pairs inside a `SimpleModule`.
8. If a type is used as a JSON map key, register separate key serializers/key deserializers.
9. Add the module to every mapper/factory actually using those types.
10. Test serialization, deserialization, round-trips, nested collections, map keys, nulls, and invalid inputs.
11. Add independent golden fixtures confirming the wire contract.
12. Test real Spring/HTTP/message mappers.
13. Version representations if changing after publication.
14. Keep serializers/deserializers stateless, with no I/O or side effects.

## Conclusion

A Jackson module centralizes how value objects convert between Java and JSON without forcing domain classes to depend on Jackson annotations. `SimpleModule` registers serializers/deserializers for concrete types; scalars like `OrderId` can serialize as strings, while structured values like `Money` can serialize as objects. Deserializers must check JSON tokens, invoke invariant-protecting factories, and report clear errors on invalid input. When value objects serve as map keys, register dedicated key serializers/deserializers. Testing must cover each direction independently, round-trips, golden representations, nested DTOs, collections, nulls, missing fields, and invalid inputs, followed by verifying module registration on actual Spring or transport mappers. Keep modules stateless and strictly focused on representation conversion so domains and services continue managing invariants and business logic.

## References

- [Jackson Databind — Custom Serializers and Deserializers](https://github.com/FasterXML/jackson-databind) — serializer/deserializer and data binding APIs.
- [Jackson Module API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/module/SimpleModule.html) — registering serializers, deserializers, and key handlers via `SimpleModule`.
- [Jackson JsonSerializer](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/JsonSerializer.html) — serializer contract.
- [Jackson JsonDeserializer](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/JsonDeserializer.html) — deserializer contract.
- [Spring Boot JSON support](https://docs.spring.io/spring-boot/reference/features/json.html) — integrating Jackson mappers and modules in Spring Boot.
