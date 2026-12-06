# Packaging Serializers and Deserializers with SimpleModule

Jackson allows customizing how a Java type is written to JSON and how JSON is read into a Java type. When there is only a single special property, a serializer or deserializer can be attached directly using annotations. However, when an application needs to reuse multiple handlers, apply them to types from an external library, or keep the domain model free from Jackson annotations, packaging those components into a module makes management easier.

SimpleModule is a Jackson Databind utility class for registering serializers, deserializers, key serializers, key deserializers, and several other extension components. After registering the module with an ObjectMapper, serialization and deserialization operations using that mapper can utilize the declared handlers.

This lesson focuses on how to build a module, register it with the proper scope, and perform round-trip testing. Remember that a serializer only governs the Java-to-JSON direction; to read JSON back into an object, you must have a deserializer or a suitable binding mechanism.

## 1. What Problem Does a Module Solve?

Suppose the application has a `Money` value object:

~~~java
public record Money(BigDecimal amount, String currency) {}
~~~

Jackson can serialize the record using its default property structure. However, an external system's contract requires a specific wire format, such as:

~~~json
{
  "amount": 1250.50,
  "currency": "VND"
}
~~~

The application also wants to strictly validate that `amount` must be a JSON number, `currency` must be a JSON string, and fields with incorrect types are rejected.

You can write `MoneySerializer` and `MoneyDeserializer`. If every class is annotated individually or every service creates its own mapper, configuration can become scattered. A module groups related handlers into a single unit:

~~~text
Money JSON module
  |
  +-- MoneySerializer
  |
  +-- MoneyDeserializer
  |
  +-- CurrencyKeySerializer
  |
  +-- CurrencyKeyDeserializer
  |
  +-- related Jackson configurations
~~~

`ObjectMapper` registers the module once. Components using that mapper will share the same policy for the registered types.

SimpleModule is particularly useful when:

- Multiple types require custom serializers/deserializers.
- You need to package the JSON rules of an integration or bounded context.
- You cannot modify the class because the type belongs to an external library.
- You do not want the domain model to depend on Jackson annotations.
- You need to register Map key handling or related extension components.
- You want to centralize mapper configuration and test the module as a unit.

If only a single property needs to be renamed or formatted using built-in capabilities, annotations are usually simpler. A module is appropriate when there is real processing logic or a group of configurations that need to be reused.

## 2. SimpleModule Belongs to Jackson Databind

SimpleModule resides in the package:

~~~java
import com.fasterxml.jackson.databind.module.SimpleModule;
~~~

It belongs to `jackson-databind`, not `jackson-core`. The module works with Databind APIs such as `JsonSerializer`, `JsonDeserializer`, `KeyDeserializer`, and `ObjectMapper`.

With Maven, dependencies are typically managed using the Jackson BOM so that artifacts share the same version:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
~~~

With Gradle:

~~~groovy
dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

If the project uses Spring Boot or another BOM, let the project's dependency management determine the version rather than declaring a separate Jackson version for the module.

Create a named module:

~~~java
SimpleModule moneyModule = new SimpleModule("money-json-module");
~~~

The module name helps identify the configuration during debugging and is meaningful for the registered-module detection mechanism. For a shared module in an application, choose a clear and unique name.

## 3. Writing a Serializer for a Java Type

A serializer receives a Java value and writes JSON tokens via `JsonGenerator`. You can extend `StdSerializer` to declare the handled type.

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
        generator.writeNumberField("amount", value.amount());
        generator.writeStringField("currency", value.currency());
        generator.writeEndObject();
    }
}
~~~

The serializer writes an object with two fields. `amount` is written using `writeNumberField` so JSON receives a number; `currency` is written using `writeStringField` so JSON receives a string.

Do not manually concatenate JSON strings using `StringBuilder`. `JsonGenerator` handles braces, commas, escaping, and token types. If you change `writeNumberField` to `writeStringField`, the contract also changes from a number to a string.

For a serializer used in a module, the `StdSerializer` constructor should declare the exact type. When registering, pass both the class and the serializer instance so the mapping is explicit.

## 4. Writing the Corresponding Deserializer

The deserializer performs the reverse operation: reading tokens from `JsonParser`, validating the structure, and creating the Java object.

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;
import java.math.BigDecimal;

public final class MoneyDeserializer extends StdDeserializer<Money> {

    public MoneyDeserializer() {
        super(Money.class);
    }

    @Override
    public Money deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        JsonToken token = parser.currentToken();

        if (token == null) {
            token = parser.nextToken();
        }

        if (token != JsonToken.START_OBJECT) {
            throw JsonMappingException.from(
                parser,
                "Money must be a JSON object"
            );
        }

        BigDecimal amount = null;
        String currency = null;
        boolean amountSeen = false;
        boolean currencySeen = false;

        while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
            if (token == null) {
                throw JsonMappingException.from(
                    parser,
                    "Unexpected end of Money object"
                );
            }

            if (token != JsonToken.FIELD_NAME) {
                throw JsonMappingException.from(
                    parser,
                    "Expected a property name"
                );
            }

            String name = parser.currentName();
            JsonToken valueToken = parser.nextToken();

            if (valueToken == null) {
                throw JsonMappingException.from(
                    parser,
                    "Missing value for property " + name
                );
            }

            switch (name) {
                case "amount" -> {
                    if (amountSeen) {
                        throw JsonMappingException.from(
                            parser,
                            "Duplicate property: amount"
                        );
                    }
                    amountSeen = true;

                    if (valueToken != JsonToken.VALUE_NUMBER_INT
                            && valueToken != JsonToken.VALUE_NUMBER_FLOAT) {
                        throw JsonMappingException.from(
                            parser,
                            "amount must be a JSON number"
                        );
                    }

                    amount = parser.getDecimalValue();
                }
                case "currency" -> {
                    if (currencySeen) {
                        throw JsonMappingException.from(
                            parser,
                            "Duplicate property: currency"
                        );
                    }
                    currencySeen = true;

                    if (valueToken != JsonToken.VALUE_STRING) {
                        throw JsonMappingException.from(
                            parser,
                            "currency must be a JSON string"
                        );
                    }

                    currency = parser.getText();
                }
                default -> parser.skipChildren();
            }
        }

        if (!amountSeen || amount == null) {
            throw JsonMappingException.from(parser, "Missing amount");
        }

        if (!currencySeen || currency == null || currency.isBlank()) {
            throw JsonMappingException.from(parser, "Missing or empty currency");
        }

        return new Money(amount, currency);
    }
}
~~~

The deserializer checks that the root is an object, reads each field by name, and verifies the token type before extracting the value. `amount` accepts `VALUE_NUMBER_INT` or `VALUE_NUMBER_FLOAT` because `BigDecimal` can represent both. `currency` only accepts `VALUE_STRING`.

This example skips unknown fields using `skipChildren()`. If the contract requires rejecting unknown fields, replace the `default` branch with a `JsonMappingException`. The unknown property policy must be explicitly chosen in a custom deserializer; do not assume `FAIL_ON_UNKNOWN_PROPERTIES` will automatically check fields that custom code reads manually.

The example also rejects duplicate `amount` or `currency` fields. For an object with more properties, you can use a `Set` of seen field names or enable strict duplicate detection on `JsonFactory`.

## 5. Registering Serializers and Deserializers in SimpleModule

Once you have the handler classes, register them in the module:

~~~java
SimpleModule moneyModule = new SimpleModule("money-json-module");

moneyModule.addSerializer(Money.class, new MoneySerializer());
moneyModule.addDeserializer(Money.class, new MoneyDeserializer());
~~~

These methods pair a Java type with its corresponding handler:

- `addSerializer(type, serializer)` registers how to write the type.
- `addDeserializer(type, deserializer)` registers how to read the type.

Next, register the module with `ObjectMapper`:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(moneyModule)
    .build();
~~~

Or with a directly instantiated mapper:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(moneyModule);
~~~

Both approaches serve the purpose of registering the module. Using the builder is often convenient when you want to finalize configuration before creating the mapper. In applications with a framework-managed mapper, you need to register the module on the exact mapper that the HTTP converter or message serializer actually uses.

After the mapper is configured, share that mapper rather than creating a new mapper per request. `ObjectMapper` is designed to be shared once configuration is complete; do not mutate module configuration while threads are serializing/deserializing.

## 6. Two-Way Module Usage Example

After registration, serialize `Money`:

~~~java
Money money = new Money(new BigDecimal("1250.50"), "VND");

String json = mapper.writeValueAsString(money);
~~~

The resulting JSON:

~~~json
{
  "amount": 1250.50,
  "currency": "VND"
}
~~~

Deserialize it back:

~~~java
Money restored = mapper.readValue(json, Money.class);
~~~

The deserializer checks the tokens and creates `Money`. You can use the same mapper for both directions.

Round-trip tests help verify that the serializer and deserializer agree with each other. If the serializer writes `amount` as a JSON string while the deserializer only accepts a JSON number, the two-way contract will mismatch. When the two directions are intentionally different, document clearly that it is an output-only or input-only API.

## 7. Registering Key Serializers and Key Deserializers for Map

A `Map` is written as a JSON object. Map values are serialized as regular values, whereas keys become JSON property names. Therefore, keys have their own separate mechanism.

Example:

~~~java
Map<Currency, BigDecimal> balances;
~~~

`Currency` is a Java type, while the field name in JSON must be a string such as `USD` or `VND`. A value serializer for `Currency` does not govern how this key is written.

Key serializer:

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;

import java.io.IOException;
import java.util.Currency;

public final class CurrencyKeySerializer extends JsonSerializer<Currency> {

    @Override
    public void serialize(
            Currency value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeFieldName(value.getCurrencyCode());
    }
}
~~~

Key deserializer:

~~~java
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.KeyDeserializer;

import java.io.IOException;
import java.util.Currency;

public final class CurrencyKeyDeserializer extends KeyDeserializer {

    @Override
    public Object deserializeKey(
            String key,
            DeserializationContext context) throws IOException {

        try {
            return Currency.getInstance(key);
        } catch (IllegalArgumentException exception) {
            return context.handleWeirdKey(
                Currency.class,
                key,
                "Expected a supported ISO 4217 currency code"
            );
        }
    }
}
~~~

Register them in the same module:

~~~java
moneyModule.addKeySerializer(
    Currency.class,
    new CurrencyKeySerializer()
);

moneyModule.addKeyDeserializer(
    Currency.class,
    new CurrencyKeyDeserializer()
);
~~~

Map example:

~~~java
Map<Currency, BigDecimal> balances = new HashMap<>();
balances.put(Currency.getInstance("VND"), new BigDecimal("250000"));
balances.put(Currency.getInstance("USD"), new BigDecimal("10.50"));

String json = mapper.writeValueAsString(balances);
~~~

The JSON can look like:

~~~json
{
  "USD": 10.50,
  "VND": 250000
}
~~~

When reading:

~~~java
JavaType mapType = mapper.getTypeFactory()
    .constructMapType(
        Map.class,
        Currency.class,
        BigDecimal.class
    );

Map<Currency, BigDecimal> restored =
    mapper.readValue(json, mapType);
~~~

The key deserializer receives the property name as a `String` and converts it into a `Currency`. If the key is invalid, `context.handleWeirdKey` reports a mapping error using Jackson's mechanism.

Distinguish the four roles clearly:

| Registration API | Handles |
|---|---|
| `addSerializer` | Value of a Java type. |
| `addDeserializer` | Reading a JSON value into a Java type. |
| `addKeySerializer` | Converting a Map key into a JSON field name. |
| `addKeyDeserializer` | Converting a JSON field name into a Java Map key. |

If a Map uses a custom key type, verify that converting the key to a `String` produces unique results. Two distinct Java keys should not be written as the same JSON name.

## 8. Serializers for Collection Elements and Map Values

A collection has a container structure, while the elements inside are serialized according to the serializer for the element type. If the module has registered `MoneySerializer` for `Money`, properties of type `List<Money>` will normally use the `Money` serializer for each element.

~~~java
public record InvoiceResponse(
    String invoiceId,
    List<Money> lineAmounts
) {}
~~~

There is no need to register a separate serializer for `List<Money>` if you only want each `Money` to be written using `MoneySerializer`.

If only a single collection property needs a different output format, you can use an annotation on the property:

~~~java
@JsonSerialize(contentUsing = SpecialMoneySerializer.class)
private List<Money> specialAmounts;
~~~

The annotation attributes have distinct roles:

- `using`: serializer for the property itself.
- `contentUsing`: serializer for collection elements or container values.
- `keyUsing`: serializer for Map keys.

SimpleModule can also register serializers by element type for reuse across multiple collections. If requirements depend on complex generic types, do not try to register a serializer for `List.class` and expect to distinguish every `List<Money>`, `List<String>`, and `List<OtherType>`. Type erasure means mapping by raw class does not provide enough information about generic arguments. When advanced generic type handling is needed, consider a contextual serializer or a more appropriate extension API.

## 9. Modules Can Package More Components Than Serializers

SimpleModule also supports registering other Databind components, depending on the Jackson version, such as:

| Component | Purpose |
|---|---|
| `addSerializer` | Serializer for a value type. |
| `addDeserializer` | Deserializer for a value type. |
| `addKeySerializer` | Serializer for a Map key. |
| `addKeyDeserializer` | Deserializer for a Map key. |
| `addAbstractTypeMapping` | Maps an abstract type to an implementation type. |
| `addBeanSerializerModifier` | Customizes the bean serializer construction process. |
| `addBeanDeserializerModifier` | Customizes the bean deserializer construction process. |
| `addValueInstantiator` | Customizes how instances are created. |

Example of mapping an interface to an implementation:

~~~java
module.addAbstractTypeMapping(
    PaymentMethod.class,
    CardPaymentMethod.class
);
~~~

When Jackson needs to instantiate `PaymentMethod`, the mapping can direct object creation to `CardPaymentMethod`. Ensure the implementation type is compatible and the JSON contains enough information to create the instance.

Modifiers and value instantiators are deeper extension mechanisms. If you only need a serializer/deserializer for a specific type, `addSerializer` and `addDeserializer` are sufficient; avoid adding complex modifiers before there is a real need.

Specific APIs may vary across Jackson release lines. Refer to the `jackson-databind` version your project uses before adopting advanced extensions.

## 10. Distinguishing SimpleModule from Mix-ins

Modules and mix-ins solve two related but different needs.

**SimpleModule** registers execution logic such as serializers, deserializers, key serializers, and Databind components.

**Mix-ins** add annotation metadata to a class without modifying that class's source code. Mix-ins are typically attached using `ObjectMapper.addMixIn()`.

Example of a class from an external library:

~~~java
public class VendorUser {
    public Long getId() { ... }
    public String getName() { ... }
}
~~~

To rename a property during serialization, you can create a mix-in:

~~~java
abstract class VendorUserMixIn {

    @JsonProperty("user_id")
    abstract Long getId();
}
~~~

Registration:

~~~java
ObjectMapper mapper = new ObjectMapper();

mapper.addMixIn(VendorUser.class, VendorUserMixIn.class);
~~~

A mix-in tells Jackson to apply annotations as if they were on the target class. It does not itself contain custom serialization logic.

If an external class needs a completely custom wire format, a module can register a serializer/deserializer. If you only need to add standard annotations such as `@JsonProperty`, `@JsonIgnore`, or `@JsonFormat`, a mix-in may be enough.

Both can be combined: a module packages custom handlers, while mix-ins add annotations for other properties. Avoid configuring both mechanisms to control the same type in conflicting ways; when a custom serializer writes the entire object manually, many default property annotations may no longer affect that output.

## 11. Packaging a Module as a Reusable Class

Instead of creating and registering `SimpleModule` in scattered places, you can create a factory:

~~~java
public final class MoneyJacksonModule {

    private MoneyJacksonModule() {
    }

    public static SimpleModule create() {
        SimpleModule module = new SimpleModule("money-json-module");

        module.addSerializer(Money.class, new MoneySerializer());
        module.addDeserializer(Money.class, new MoneyDeserializer());

        module.addKeySerializer(
            Currency.class,
            new CurrencyKeySerializer()
        );
        module.addKeyDeserializer(
            Currency.class,
            new CurrencyKeyDeserializer()
        );

        return module;
    }
}
~~~

Usage:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(MoneyJacksonModule.create())
    .build();
~~~

This factory helps applications share a single `Money` configuration. If the module has multiple interdependent components, you can create a dedicated constructor or builder instead of a static factory.

A module can be packaged into an internal library for multiple services to share. When doing so:

- Clearly publish the supported Java types.
- Document the JSON shape produced by the serializer.
- Document the input accepted by the deserializer.
- Align the Jackson version with the application's dependency management.
- Avoid having the module depend on a global mapper or mutable request state.
- Include standalone tests for the module and integration tests in consuming applications.

## 12. Registering a Module in Framework Applications

In a plain Java application, you can register directly using `JsonMapper.builder()` or `ObjectMapper.registerModule()`.

In Spring Boot, common auto-configuration versions can automatically detect beans of type `Module` and register them with the framework-created `ObjectMapper`. For example:

~~~java
@Configuration
public class JacksonConfiguration {

    @Bean
    public Module moneyJacksonModule() {
        return MoneyJacksonModule.create();
    }
}
~~~

This behavior depends on the Spring Boot configuration and version. If the application creates its own `ObjectMapper`, uses a custom `HttpMessageConverter`, or has multiple mappers for different integrations, you must register the module on each mapper actually being used.

A common mistake is creating a valid module but registering it on a mapper not used by the endpoint. Unit tests with a manually created mapper may still pass, while actual HTTP requests continue using the default mapper.

Therefore, with frameworks, check the bean, converter, or message codec on the actual data path. Integration tests through HTTP or message consumers help confirm the module has actually been applied.

## 13. Registration Order and Conflicts Between Modules

An application can register multiple modules:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(dateModule)
    .addModule(moneyModule)
    .addModule(apiCompatibilityModule)
    .build();
~~~

Each module can add handlers for different types. However, if two modules both register a serializer or deserializer for the same type, the configuration can conflict or depend on registration order and the lookup mechanism of the Jackson version.

Do not let multiple modules define a wire representation for `Money` without an explicit decision. Ensure:

- Each wire type has one primary owner.
- Separate mappers are used if two integrations require different representations.
- Modules are named clearly.
- Registration order is verified if there is an intentional override.
- Tests are written against the final configured mapper.

Registering the same module multiple times is also not a way to update a serializer. Build the mapper with the complete set of modules from the start. If a different policy is needed, create an appropriate mapper or `ObjectWriter`/`ObjectReader` instead of mutating configuration during request processing.

## 14. Limitations of Type-Based Registration in SimpleModule

SimpleModule is designed for common class-to-handler mappings. When registering a serializer for a base class or interface, do not assume every subtype will be handled by that exact serializer in every situation.

Example:

~~~java
module.addSerializer(PaymentMethod.class, new PaymentMethodSerializer());
~~~

If the application has `CardPaymentMethod` and `BankTransferMethod`, check how Jackson selects the serializer for each runtime type. If each subtype has its own JSON shape, register a specific serializer for each subtype or use an appropriate polymorphic/extension mechanism.

Similarly, registering for raw `List.class` does not provide enough information to distinguish `List<Money>` from `List<String>`. A serializer for the `Money` element type is usually the right choice if all `Money` instances in collections share the same wire format.

When matching by inheritance hierarchy, generic types, or complex conditions is needed, you may need extension APIs such as `Serializers`, `Deserializers`, `BeanSerializerModifier`, or `ContextualSerializer`. Choose an extension based on actual requirements rather than turning `SimpleModule` into an overly complex registry framework.

## 15. Handling Nulls in Custom Serializers and Deserializers

Jackson normally handles null values using a dedicated null serializer. Therefore, `MoneySerializer.serialize()` is typically not called with a null value in the normal serialization path.

If you want null properties to be omitted, you can use `@JsonInclude` or configure inclusion on the mapper. If you need a custom null serializer, you can use `nullsUsing` on the property or the corresponding provider mechanism.

On the reading side, an explicit JSON null can be handled via the deserializer's `getNullValue()` or appropriate null configuration. Do not assume `deserialize()` is always called with the `VALUE_NULL` token.

A missing property also differs from an explicit null. A deserializer for a type does not automatically know that a property was absent in the parent object if Databind does not invoke it for that property. To enforce missing required fields, you need creator/property validation or a custom deserializer for the parent object.

Test separately:
- Missing property.
- Property with JSON null.
- Property with a valid-type value.
- Property with an empty value.
- Property with a wrong token type.

## 16. Avoiding Per-Request State in Serializers

Serializers and deserializers are managed by the mapper and can be reused across many calls. Do not store temporary per-request data in a mutable field of a serializer and mutate it during serialization.

Avoid:

~~~java
public final class MoneySerializer extends StdSerializer<Money> {
    private String currentCurrency;

    // serialize() updates currentCurrency for each value
}
~~~

If multiple threads use the serializer concurrently, this state can be overwritten and cause nondeterministic results.

Serializers should preferably be stateless: receive a value, write output, and finish. If rules depend on property metadata, use `ContextualSerializer` to create a per-property configured instance rather than holding request state in a mutable singleton.

Deserializers should also avoid accumulating data across invocations. All parsing variables such as `amount`, `currency`, and the set of seen fields must be local variables inside `deserialize()`.

## 17. Testing a Module with Round-Trip Tests

Tests should build a mapper using the exact module used in production, then verify both serialization and deserialization.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.json.JsonMapper;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

class MoneyJacksonModuleTest {

    private final ObjectMapper mapper = JsonMapper.builder()
        .addModule(MoneyJacksonModule.create())
        .build();

    @Test
    void serializesMoneyUsingModuleSerializer() throws Exception {
        Money money = new Money(new BigDecimal("1250.50"), "VND");

        String json = mapper.writeValueAsString(money);
        JsonNode tree = mapper.readTree(json);

        assertEquals(new BigDecimal("1250.50"), tree.path("amount").decimalValue());
        assertEquals("VND", tree.path("currency").asText());
    }

    @Test
    void deserializesMoneyUsingModuleDeserializer() throws Exception {
        String json = """
            {
              "amount": 1250.50,
              "currency": "VND"
            }
            """;

        Money money = mapper.readValue(json, Money.class);

        assertEquals(new BigDecimal("1250.50"), money.amount());
        assertEquals("VND", money.currency());
    }

    @Test
    void roundTripsMoney() throws Exception {
        Money original = new Money(new BigDecimal("1250.50"), "VND");

        String json = mapper.writeValueAsString(original);
        Money restored = mapper.readValue(json, Money.class);

        assertEquals(original, restored);
    }
}
~~~

The assertions above compare `BigDecimal` directly to avoid precision loss from converting via `double`. For the `Money` record, `BigDecimal.equals()` distinguishes scale, so keep scale consistent in inputs or compare using `compareTo()` if the contract does not treat scale as a difference.

Add a test for Map keys:

~~~java
@Test
void roundTripsCurrencyMapKeys() throws Exception {
    Map<Currency, BigDecimal> balances = Map.of(
        Currency.getInstance("USD"), new BigDecimal("10.50")
    );

    JavaType type = mapper.getTypeFactory().constructMapType(
        Map.class,
        Currency.class,
        BigDecimal.class
    );

    String json = mapper.writeValueAsString(balances);

    Map<Currency, BigDecimal> restored =
        mapper.readValue(json, type);

    assertEquals(balances, restored);
}
~~~

Additional tests are needed for invalid keys, missing fields, nulls, wrong token types, unknown fields, and duplicate fields according to the module's policy.

## 18. Common Mistakes When Packaging Modules

| Issue | Common Cause | Resolution |
|---|---|---|
| Serializer is not invoked | Module is not registered on the actual mapper, or runtime type differs from registered type. | Check the mapper and the runtime type of the value. |
| Deserializer is not invoked | Endpoint uses a different mapper/converter. | Inspect the actual binding path. |
| Map keys are still formatted incorrectly | Only the value serializer was registered. | Register a separate key serializer/deserializer. |
| List elements have the wrong wire format | Serializer was registered for raw collection instead of element type. | Register the serializer for the element type or use `contentUsing`. |
| Unknown fields are still accepted | Custom deserializer skips unknown fields itself. | Replace skip with an error if the contract requires strictness. |
| Null does not go through `deserialize()` | Jackson uses separate null handling. | Check `getNullValue()`, null configuration, or `nullsUsing`. |
| Serializer works in unit tests but not over HTTP | Test uses a manually created mapper different from the framework's mapper. | Write an integration test through the actual endpoint/converter. |
| Two modules write the same type differently | Duplicate mapping registration. | Separate mappers or designate a single owning handler. |
| Serializer fails under concurrent execution | Mutable state shared across requests. | Keep the serializer stateless or contextualize configuration. |

## 19. Workflow for Building a Reusable Module

When creating a module for a group of data types, you can follow this sequence:

1. Identify the Java types and JSON shapes the module is responsible for.
2. Write the serializer for the write direction and the deserializer for the read direction if round-trip is needed.
3. Write separate key serializers/key deserializers for Map keys.
4. Clearly define policies for null, missing, empty, unknown fields, and duplicate fields.
5. Register all handlers in a clearly named `SimpleModule`.
6. Register the module on `ObjectMapper` before the mapper is used.
7. If using mix-ins, register metadata separately via `ObjectMapper.addMixIn()`.
8. Test the module independently and through the actual mapper/framework.
9. Publish the wire contract alongside the module version.
10. Avoid registering conflicting handlers for the same type across multiple modules.

A good module groups rules with a shared responsibility. Do not create a giant module containing every serializer in the application if the data groups belong to different integrations or contracts. Splitting modules ensures mappers receive only the policies they need.

## Conclusion

SimpleModule helps package serializers, deserializers, and related JSON handlers into a single unit that can be registered with `ObjectMapper`. Use `addSerializer`/`addDeserializer` for values, `addKeySerializer`/`addKeyDeserializer` for Map keys, and register the module before the mapper begins being used.

Keep serializers/deserializers stateless, validate tokens and nulls according to the contract, verify that the actual mapper received the module, and test both directions. Mix-ins add annotation metadata to classes that cannot be modified, while SimpleModule registers processing logic; the two mechanisms can work together, but they do not replace each other. When the requirement is simply renaming or standard formatting, annotations remain more concise; a module is appropriate when you need to reuse a group of conversion rules with explicit logic.
