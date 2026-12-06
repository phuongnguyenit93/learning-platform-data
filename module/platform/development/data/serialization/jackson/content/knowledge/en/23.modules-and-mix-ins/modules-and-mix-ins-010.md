# Designing Modules Testable Independently of the Application

A Jackson Module is a configuration bundle that can be registered on an `ObjectMapper` to extend how Jackson understands and processes data types. A module can provide serializers, deserializers, key serializers, mix-ins, abstract type mappings, modifiers, and several other extension components. When a module is well designed, the Jackson integration can be tested using a small mapper in unit tests without starting the entire Spring application or connecting to databases, HTTP, or message brokers.

The goal of an independent module is to encapsulate a JSON rule with clear boundaries. For instance, a currency module can define how to write and read a `Money` value object; a partner module can attach mix-ins for third-party library types; a date module can standardize certain legacy types. The application is only responsible for registering the module and configuring the parts belonging to its contract.

To achieve independent testability, the module should depend only on Jackson APIs and required domain types, avoiding dependencies on the Spring context, repositories, HTTP requests, environment variables, or a global mapper. Components inside the module should accept configuration through constructors or be created from immutable values, allowing them to be tested directly.

## 1. What Is a Jackson Module?

In Jackson Databind, `Module` is the mechanism for packaging extension components and registering them on a mapper. A module can add:

- Serializers for Java types.
- Deserializers for Java types.
- Serializers/deserializers for `Map` key names.
- Mix-in annotations for classes the application cannot modify.
- Mappings from abstract types to implementations.
- Bean serializer/deserializer modifiers.
- Value instantiators or other Databind extension components.

`SimpleModule` is a utility class for registering common components without implementing the full `Module` API manually. For many applications, extending `SimpleModule` is simple and easy to test.

Distinguish Jackson Modules from the Java Platform Module System (JPMS). A Jackson Module is a Databind configuration object registered on `ObjectMapper`; it is not a `module-info.java` file and does not replace Java modules at the system level.

## 2. Defining Module Boundaries

A module should have an easily describable purpose. For example:

- `MoneyJacksonModule`: JSON rules for `Money`.
- `PartnerApiJacksonModule`: serializers, deserializers, and mix-ins dedicated to the partner contract.
- `LegacyDateJacksonModule`: handling for certain legacy date/time types.
- `ThirdPartyTypesJacksonModule`: mix-ins for external library types.

Avoid creating a giant module containing all application customizations. When a module contains many unrelated rules, registering, testing, modifying, and reusing it becomes difficult.

An independent module should have these characteristics:

1. Has a clear name and responsibility.
2. Does not create or hold a global `ObjectMapper`.
3. Does not access Spring beans, repositories, databases, or HTTP requests.
4. Accepts required options via constructor or immutable configuration.
5. Does not depend on the initialization order of the entire application.
6. Has unit tests registering the module on a minimal mapper.
7. Can be reused by other applications without copying logic.
8. Does not silently alter data types outside its declared scope.

## 3. Example: Creating the Money Value Object

We use `Money` as the business type throughout this lesson. A value consists of an amount and a currency:

~~~java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }
}
~~~

The module's JSON contract is defined as an object:

~~~json
{
  "amount": "125000.50",
  "currency": "VND"
}
~~~

`amount` is represented as a decimal string so clients avoid parsing financial values through binary64 floating-point types. `currency` is an ISO 4217 code. This is the contract choice for this example; another system may choose a JSON number if value ranges and consumers allow.

The module will provide both a serializer and a deserializer so `Money` can be written and read with the same structure.

## 4. Writing Isolated Serializers and Deserializers

The serializer is responsible for converting `Money` to JSON. It does not need to know whether the application runs in Spring, writes HTTP responses, or exports files.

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

The deserializer reads the corresponding structure and reconstructs the value object:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.DeserializationContext;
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

        JsonNode root = parser.getCodec().readTree(parser);
        if (root == null || !root.isObject()) {
            throw JsonMappingException.from(
                parser,
                "Money must be a JSON object"
            );
        }

        JsonNode amountNode = root.get("amount");
        JsonNode currencyNode = root.get("currency");

        if (amountNode == null || !amountNode.isTextual()) {
            throw JsonMappingException.from(
                parser,
                "Money.amount must be a decimal string"
            );
        }

        if (currencyNode == null || !currencyNode.isTextual()) {
            throw JsonMappingException.from(
                parser,
                "Money.currency must be a string"
            );
        }

        try {
            BigDecimal amount = new BigDecimal(amountNode.textValue());
            Currency currency = Currency.getInstance(currencyNode.textValue());
            return new Money(amount, currency);
        } catch (IllegalArgumentException exception) {
            throw JsonMappingException.from(
                parser,
                "Invalid Money value",
                exception
            );
        }
    }
}
~~~

In real code, decide explicitly whether extra fields are allowed, whether `amount` accepts JSON numbers or only strings, whether scale is restricted, and what errors are returned to clients. The example above intentionally requires `amount` as a string and `currency` as a string so the contract is unambiguous.

Serializers and deserializers are two separate components. You can register only a serializer if the application only outputs data; however, if `Money` is used in request DTOs or requires round-tripping, the module should provide the corresponding deserializer.

## 5. Packaging Them in SimpleModule

Create a module class responsible for registering the handlers:

~~~java
import com.fasterxml.jackson.databind.module.SimpleModule;

public final class MoneyJacksonModule extends SimpleModule {
    public MoneyJacksonModule() {
        super("MoneyJacksonModule");
        addSerializer(Money.class, new MoneySerializer());
        addDeserializer(Money.class, new MoneyDeserializer());
    }
}
~~~

The module class only needs to know `Money` and its corresponding serializer/deserializer. It does not need to know which mapper will use it, which application owns the mapper, or where requests originate.

Register the module on the mapper:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new MoneyJacksonModule())
    .build();
~~~

After registration, Databind automatically selects `MoneySerializer` when writing `Money` and `MoneyDeserializer` when reading `Money`.

### 5.1. Why Create a Dedicated Module?

If serializers are registered directly in multiple places and each place constructs handlers separately, rules can become scattered. Grouping into `MoneyJacksonModule` gives you a named configuration unit that can be registered, tested, and reused as one component.

Modules also prevent the application from needing to know which serializer attaches to which type. The composition root simply registers the module according to the contract.

## 6. Testing the Module Independently with a Minimal ObjectMapper

This is the core of "testing independently of the application." Unit tests do not need to create a Spring application context, instantiate controllers, or connect to a database. They only need a mapper configured with the module under test.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class MoneyJacksonModuleTest {
    private ObjectMapper mapper;

    @BeforeEach
    void setUp() {
        mapper = JsonMapper.builder()
            .addModule(new MoneyJacksonModule())
            .build();
    }

    @Test
    void serializesMoneyUsingTheModuleContract() throws Exception {
        Money money = new Money(
            new BigDecimal("125000.50"),
            Currency.getInstance("VND")
        );

        JsonNode json = mapper.readTree(
            mapper.writeValueAsString(money)
        );

        assertEquals("125000.50", json.path("amount").asText());
        assertEquals("VND", json.path("currency").asText());
    }

    @Test
    void deserializesMoneyUsingTheModuleContract() throws Exception {
        String json = """
            {
              "amount": "125000.50",
              "currency": "VND"
            }
            """;

        Money money = mapper.readValue(json, Money.class);

        assertEquals(new BigDecimal("125000.50"), money.amount());
        assertEquals(Currency.getInstance("VND"), money.currency());
    }

    @Test
    void roundTripsMoney() throws Exception {
        Money original = new Money(
            new BigDecimal("10.25"),
            Currency.getInstance("USD")
        );

        String json = mapper.writeValueAsString(original);
        Money restored = mapper.readValue(json, Money.class);

        assertEquals(original, restored);
    }
}
~~~

These tests prove the module works with Jackson Databind without depending on application configuration. They also catch cases where the module forgot to register a serializer or deserializer.

An independent module test should focus on the module's JSON contract: tokens, field names, data types, nulls, boundary values, and round-trips if supported. Tests do not need to start Spring merely to confirm a serializer writes the right object.

## 7. Testing Invalid Data

Modules do not only need to handle valid data. Deserializers must reject data that does not conform to the contract.

~~~java
@Test
void rejectsNumericAmountWhenContractRequiresString() {
    String json = """
        {
          "amount": 125000.50,
          "currency": "VND"
        }
        """;

    assertThrows(
        JsonMappingException.class,
        () -> mapper.readValue(json, Money.class)
    );
}

@Test
void rejectsUnknownCurrencyCode() {
    String json = """
        {
          "amount": "100.00",
          "currency": "NOT_A_CURRENCY"
        }
        """;

    assertThrows(
        JsonMappingException.class,
        () -> mapper.readValue(json, Money.class)
    );
}
~~~

You can add tests for non-object JSON roots, missing `amount` or `currency`, empty/malformed/oversized `amount`, null or nonexistent `currency` codes, extra fields if the contract requires a strict schema, negative values or scales disallowed by the domain, and JSON null.

If the module enforces business limits such as maximum amount or scale, decide whether those are `Money` invariants or API policies. Domain rules should be protected in constructors/factories; the module focuses on JSON conversion and reporting contextual errors.

## 8. Modules Can Be Tested with Differently Configured Mappers

A module should cooperate with common mapper configurations without needing to control the entire mapper. For example, the same module can be used with different naming strategies or features:

~~~java
ObjectMapper snakeCaseMapper = JsonMapper.builder()
    .addModule(new MoneyJacksonModule())
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();

ObjectMapper strictMapper = JsonMapper.builder()
    .addModule(new MoneyJacksonModule())
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

Because the serializer writes token names directly via `JsonGenerator`, the names `amount` and `currency` are determined by the serializer. Naming strategies meant for bean properties do not automatically rename names written manually by a serializer. Document this in the module contract.

For deserializers, enabling strict unknown properties on the mapper does not automatically enforce extra-field checks inside a custom deserializer. If the deserializer reads `JsonNode` directly, it must validate the allowed key set itself if a strict schema is required.

## 9. Testing Mix-ins Inside a Module

Modules do not register only serializers/deserializers. They can also attach mix-ins to classes the application does not own, such as a type from a third-party library.

Suppose a library provides:

~~~java
public class VendorAddress {
    public String getStreetName() { /* ... */ }
    public String getPostalCode() { /* ... */ }
}
~~~

The application wants to change JSON names without editing the library class. Create a mix-in:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

abstract class VendorAddressMixin {
    @JsonProperty("street")
    abstract String getStreetName();

    @JsonProperty("postal_code")
    abstract String getPostalCode();
}
~~~

Register the mix-in in the module:

~~~java
public final class VendorApiJacksonModule extends SimpleModule {
    public VendorApiJacksonModule() {
        super("VendorApiJacksonModule");
        setMixInAnnotation(
            VendorAddress.class,
            VendorAddressMixin.class
        );
    }
}
~~~

Unit tests can build a mapper with just this module and check the output of `VendorAddress`. There is no need to run the main application or call vendor services.

Mix-ins should live with the module that owns the integration contract. If a mix-in is only meaningful for one partner, do not place it in a module shared across all APIs because it can alter JSON out of scope.

## 10. When Should You Implement Module or Override setupModule?

For common cases, `SimpleModule` is sufficient. When needing to register an advanced mechanism such as `BeanSerializerModifier`, override `setupModule()`:

~~~java
public final class AuditJacksonModule extends SimpleModule {
    public AuditJacksonModule() {
        super("AuditJacksonModule");
    }

    @Override
    public void setupModule(SetupContext context) {
        super.setupModule(context);

        context.addBeanSerializerModifier(
            new AuditBeanSerializerModifier()
        );
    }
}
~~~

Call `super.setupModule(context)` so serializers, deserializers, mix-ins, or configurations registered via `SimpleModule` APIs are installed. Then add modifiers or other extensions.

If implementing `Module` directly, provide a name, version, and register components via `SetupContext`. This may be needed for complex modules, though it adds boilerplate. Choose it only when `SimpleModule`'s API cannot meet the goal.

Every component added to `SetupContext` should be individually testable. For instance, a modifier can have unit tests verifying how it alters a specific bean's serializer; a module test verifies the modifier was registered on the mapper.

## 11. Avoiding Module Dependencies on the Application

A module that is hard to test independently often contains application-layer logic. For example:

~~~java
public final class MoneyJacksonModule extends SimpleModule {
    public MoneyJacksonModule(ApplicationContext context) {
        MoneyService service = context.getBean(MoneyService.class);
        // Register serializer using the service.
    }
}
~~~

This design forces unit tests to create a Spring context or mock containers just to test Jackson. It also makes the module difficult to reuse in command-line tools, batch jobs, or other applications.

Similarly, avoid accessing repositories from serializers/deserializers, making HTTP or message broker calls during serialization, reading environment variables or config files directly inside serializers, using static global mappers, storing request/session context in shared serializers, calling `new ObjectMapper()` inside serializers to handle nested objects, or executing business logic such as pricing, authorization, or state transitions inside serializers.

Serializers and deserializers should be adapters converting between Java models and JSON. Business logic should be handled before or after this boundary.

If a serializer genuinely needs a configuration parameter, pass that value through the constructor of the module or serializer:

~~~java
public final class MoneyJacksonModule extends SimpleModule {
    public MoneyJacksonModule(int scale) {
        super("MoneyJacksonModule");
        addSerializer(Money.class, new MoneySerializer(scale));
    }
}
~~~

Parameters should be validated and stored immutably. The module can be tested under multiple configurations by creating separate modules/mappers per test.

## 12. Avoiding Mutating Global ObjectMapper from a Module

A module should register components within its own scope. Do not use a module to silently alter application-wide features without documentation.

If a module requires enabling a feature for its serializer to work, consider whether that feature is truly a prerequisite for the serializer, whether it can be handled locally inside the serializer/deserializer, whether the feature affects other types, and whether enabling the feature is an explicit part of the module contract.

Broad settings such as default timezone, unknown property handling, default typing, or visibility should normally be managed at the application's composition root. If a module requires a global setting, publish it clearly and include tests proving its effect.

Do not mutate a mapper after it has been used by multiple threads. Mapper/module configuration must finish before the application starts handling requests.

## 13. Modules Can Be Packaged as Separate Libraries

When a module is reusable, place it in a separate Gradle/Maven module, for example:

~~~text
money-jackson/
  src/
    main/
      java/
        com/example/money/
          MoneyJacksonModule.java
          MoneySerializer.java
          MoneyDeserializer.java
    test/
      java/
        com/example/money/
          MoneyJacksonModuleTest.java
~~~

The library should declare appropriate Jackson dependencies and avoid pulling in unnecessary frameworks. If the module only uses Jackson Databind, do not add Spring Boot merely to register a serializer.

Consuming application:

~~~gradle
dependencies {
    implementation("com.example:money-jackson:1.0.0")
}
~~~

Then register the module in mapper configuration:

~~~java
@Bean
ObjectMapper objectMapper() {
    return JsonMapper.builder()
        .addModule(new MoneyJacksonModule())
        .build();
}
~~~

In Spring Boot applications, integrate the module with the Boot-managed mapper using a `Module` bean or corresponding customizer mechanism. Do not replace the default mapper if you only need to add a module and the framework has already configured other modules.

### 13.1. Managing Jackson Versions

Jackson consists of artifacts such as `jackson-core`, `jackson-annotations`, and `jackson-databind`. A module should use versions compatible with consuming applications. Avoid bundling a divergent Jackson set or forcing applications to upgrade/downgrade versions unnecessarily.

Notes:

- Use the project's dependency management/BOM to keep Jackson artifacts compatible.
- Do not place multiple conflicting `jackson-databind` versions in the same runtime.
- Verify the APIs used exist in the minimum version supported by the library.
- If the module is published broadly, state the supported Jackson version range.
- Test against target versions if the library must support multiple Jackson lines.
- Do not assume code compiled against Jackson 2.x will require no adjustments when moving to Jackson 3.x.

## 14. Explicit vs. Automatic Module Registration

The easiest approach to control is registering the module explicitly:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new MoneyJacksonModule())
    .build();
~~~

Jackson also has a mechanism to discover modules via `findAndRegisterModules()` in applications packaging modules using service discovery. Automatic discovery reduces manual configuration, yet makes discovered modules depend on the classpath and service loader metadata.

For critical business modules, explicit registration helps readers see which rules the mapper uses. If using auto-discovery, verify the artifact properly declares its provider and include tests confirming the module is actually discovered.

Do not simultaneously register manually and auto-discover the same module unless you understand the duplicate-handling behavior of the active version. Choose one registration policy and document it in application configuration.

## 15. Testing Modules at Multiple Levels

An independent module can be tested at the following levels:

| Test Level | Goal | Needs Application Startup? |
|---|---|---|
| Serializer unit test | Tokens and JSON structure written by serializer | No |
| Deserializer unit test | Input types, validation, and mapping errors | No |
| Module registration test | Mapper actually uses the module's handlers | No |
| Mix-in test | Annotations from mix-in take effect | No |
| Compatibility test | Module works with target Jackson settings | Does not need Spring |
| Integration test | Spring Boot registers module on HTTP converter | May need MVC context |
| Contract test | Actual response/request matches API schema | Often needs application layer or test slice |

You do not need integration tests to cover every serializer edge case. Module unit tests should cover most conversion logic. Integration tests only confirm the integration boundary: the framework registered the module and endpoints use the right mapper.

## 16. Testing That the Module Does Not Alter Out-of-Scope Types

A well-behaved module affects only the types it owns or is designed to extend. Include a test confirming ordinary Java types still serialize with default behavior:

~~~java
@Test
void doesNotChangeUnrelatedTypes() throws Exception {
    ObjectMapper mapper = JsonMapper.builder()
        .addModule(new MoneyJacksonModule())
        .build();

    String json = mapper.writeValueAsString(
        new SimpleMessage("hello")
    );

    assertEquals("{\"value\":\"hello\"}", json);
}

public record SimpleMessage(String value) {
}
~~~

This test catches cases where a module accidentally installs modifiers or broad configuration altering unrelated beans.

If a module includes a `BeanSerializerModifier`, global mix-ins, or default typing, the blast radius can be wider than a single-class serializer. In that case, test both in-scope and out-of-scope types.

## 17. Testing Duplicate Registration and Module Order

An application can register multiple modules. If two modules both register a serializer for the same type, the outcome depends on Jackson's registration rules and processing order. Do not let two modules own the same type without a convention.

Confusing configuration example:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new LegacyMoneyModule())
    .addModule(new MoneyJacksonModule())
    .build();
~~~

If both modules register a serializer for `Money`, readers cannot easily tell which contract is active. Have a single module own the serializer for that type, or create separate mappers for two distinct contracts.

Full configuration tests can verify the mapper's output after all modules are registered. Yet each module's unit tests should still run independently so failures are quickly localized.

## 18. Designing Module Configuration with Constructors

If a module requires options, model them as a small, immutable configuration validated upon construction:

~~~java
public record MoneyJsonSettings(boolean amountAsString) {
}
~~~

Module accepting configuration:

~~~java
public final class ConfigurableMoneyModule extends SimpleModule {
    public ConfigurableMoneyModule(MoneyJsonSettings settings) {
        super("ConfigurableMoneyModule");

        if (settings.amountAsString()) {
            addSerializer(Money.class, new MoneyStringSerializer());
        } else {
            addSerializer(Money.class, new MoneyNumberSerializer());
        }
    }
}
~~~

In the application, configuration is built from application properties and passed into the module. In unit tests, tests can instantiate settings directly without Spring configuration binding.

If an option alters token types or JSON structure, it is part of the API contract. Do not let default values depend on the host machine environment without documentation.

## 19. Common Mistakes

### Creating an ObjectMapper Inside the Module

A module should not construct a mapper to process data. The application owns the mapper and the module merely registers extension components. If a module creates its own mapper, it can bypass shared configuration and produce two different JSON policies.

### Depending on the Spring Context

Serializers pulling services from the application context make unit tests heavy and prevent using the library outside Spring. Move business logic out of serializers or pass immutable configuration.

### Registering a Module While Tests Bypass the Module

Tests calling a serializer directly do not prove the actual mapper registered it properly. Build the mapper via builder and call `writeValueAsString()`/`readValue()` to verify registration.

### Giving a Module Too Many Responsibilities

A module mixing currency, dates, security, entities, and all partner APIs becomes hard to reuse. Split by contract or related type groups.

### Not Checking Jackson Versions

Jackson APIs can change across major release lines. Declared dependencies and supported APIs must match the application's version.

### Two Modules Registering the Same Type

When multiple serializers exist for the same type, results depend on registration/configuration. Designate a single owner or separate mappers by contract.

### Using a Module to Unexpectedly Alter Global Policies

Features like default typing, visibility, or unknown property handling can affect the entire application. Document the impact clearly and test unrelated types.

### Using Module Tests Instead of Integration Tests

Module unit tests prove Jackson logic; they do not prove Spring MVC uses the right mapper. Include a small integration test at the framework boundary when required by the application.

## 20. Workflow for Designing and Testing an Independent Module

1. Identify the business or third-party types the module must support.
2. Write the JSON contract first: field names, token types, nulls, formatting, and invalid inputs.
3. Implement serializers/deserializers or mix-ins as small classes free of application service dependencies.
4. Create a `SimpleModule` class to register those components.
5. If options are needed, pass immutable configuration via constructor.
6. Create a minimal `ObjectMapper` in unit tests and register only the module under test.
7. Test serialization, deserialization, round-trips, invalid inputs, and boundary values.
8. Test unrelated types to confirm the blast radius.
9. Verify the module against supported Jackson versions and avoid dependency conflicts.
10. Register the module at the composition root or through framework integration mechanisms.
11. Add integration/contract tests in the application to confirm the actual mapper received the module.
12. Document registration order, global configurations, and JSON changes that may affect consumers.

## 21. Reference Table

| Need | Approach |
|---|---|
| Packaging serializers/deserializers | Extend `SimpleModule` |
| Registering a serializer | `addSerializer(Type.class, serializer)` |
| Registering a deserializer | `addDeserializer(Type.class, deserializer)` |
| Applying annotations to third-party classes | `setMixInAnnotation(Target.class, Mixin.class)` |
| Configuring module for test mapper | `JsonMapper.builder().addModule(...).build()` |
| Advanced Databind extensions needed | Override `setupModule()` and call `super.setupModule(context)` |
| Module needs options | Constructor accepting immutable configuration |
| Spring Boot integration | Register `Module` bean or matching customizer |
| Avoiding application dependencies | Do not call Spring context, repositories, or HTTP from serializers |
| Testing independently | Unit tests with minimal mapper, no application context startup |
| Testing framework integration | Separate integration test for actual mapper/converter |
| Avoiding conflicts | One module clearly owns each type's serializer |

## 22. Conclusion

A Jackson Module is independently testable when it encapsulates a clearly bounded JSON contract and does not depend on the application's lifecycle. `SimpleModule` is usually sufficient to register serializers, deserializers, and mix-ins. Handlers should be small, stateless components focused solely on converting data and accepting any required configuration via constructors.

Create a minimal `ObjectMapper` in unit tests, register the module, and verify serialization, deserialization, round-trips, invalid inputs, and unrelated types. This confirms the module works without starting Spring or connecting infrastructure. Afterward, the application only needs to register the module at the composition root; a small integration test can confirm the framework uses the right mapper. Separating module unit tests from application integration tests localizes failures quickly, makes modules reusable, and keeps JSON contracts well controlled.
