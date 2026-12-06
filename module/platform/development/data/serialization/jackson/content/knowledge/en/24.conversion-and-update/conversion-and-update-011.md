# Testing the Impact of Annotations and Configuration on Conversion

In Jackson, the result of converting a Java object to JSON or JSON to a Java object depends not only on the input data. It also depends on annotations on classes/properties, registered serializers and deserializers, naming strategies, mapper features, coercion rules, mix-ins, views, and per-read/write configuration.

Therefore, whenever changing an annotation or an `ObjectMapper` setting, you must verify the **actual JSON contract** in both directions. A change may rename a field during serialization while altering input handling differently; a feature may apply mapper-wide whereas an annotation affects only one property; an `ObjectWriter` or `ObjectReader` may apply its own configuration without modifying the base mapper.

This lesson focuses on designing tests to observe the impact of annotations and configuration on conversion, isolating individual changes, and avoiding brittle JSON string comparison tests. Examples use Jackson 2.x, JUnit 5, and the `com.fasterxml.jackson` package.

## 1. Testing conversion is testing the data contract

A conversion can be verified at several levels:

1. **JSON structure:** which fields are present, what their names are, and whether nodes have the right type (string/number/boolean/object/array/null).
2. **JSON values:** whether emitted values follow formatting, aliasing, masking, or inclusion rules.
3. **Deserialized object:** whether Java properties receive the right values and right types.
4. **Conversion direction:** whether an annotation or feature affects serialization, deserialization, or both.
5. **Configuration scope:** whether a change affects the whole mapper, one class, one property, one view, or a single read/write call.
6. **Compatibility:** whether legacy payloads, legacy aliases, unknown fields, or boundary values are still handled per contract.

For example, if `password` is marked `WRITE_ONLY`, a test that only serializes an object and asserts password is absent is not enough. You must also test that a JSON request can still populate password on the object if that is the property's purpose.

Similarly, if `@JsonProperty("display_name")` renames a property, verify both that output contains `display_name` and that input can read that exact name. If the API still supports the legacy name, write a separate test for `@JsonAlias`.

## 2. Separating serialization and deserialization in tests

Jackson has two primary conversion directions:

```text
Java object  -- serialize -->  JSON
Java object  <-- deserialize -- JSON
```

Some annotations affect both directions, while others affect only one:

| Annotation/configuration | Serialize Java → JSON | Deserialize JSON → Java |
|---|---|---|
| `@JsonProperty("name")` | Renames output property | Accepts property under declared JSON name |
| `@JsonAlias` | Does not change output name | Accepts additional alternative input names |
| `@JsonIgnore` | Omits property | Usually ignores property |
| `@JsonProperty(access = WRITE_ONLY)` | Does not write property | Allows receiving property from JSON |
| `@JsonProperty(access = READ_ONLY)` | May write property | Ignores client-supplied value |
| `@JsonInclude` | Decides which properties/values are written | Not an input acceptance rule |
| `@JsonFormat` | May format output | May govern how input is parsed |
| `PropertyNamingStrategies` | Applies default property naming | Applies property naming on read |
| `FAIL_ON_UNKNOWN_PROPERTIES` | No effect on output | Controls rejecting unknown properties |
| `WRITE_ENUMS_USING_TO_STRING` | Controls enum representation | Does not govern reading unless configured correspondingly |

Do not lump everything into a single round-trip test. If a round-trip fails, it is hard to tell whether the bug is in serialization or deserialization. Have dedicated tests for each direction and add round-trip tests when both directions are expected to be compatible.

## 3. Building test mappers with explicit configuration

A test should construct a mapper with the exact modules and features under test. Example:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Do not rely on implicit test environment defaults if production uses a mapper configured differently by a framework. With Spring or similar frameworks, test the actual mapper bean or actual HTTP message converter in an integration test layer.

### 3.1. Configure before the mapper is used

`ObjectMapper` is designed to be reused once configuration is complete. Do not continuously alter features or register modules on a mapper serving concurrent requests.

In tests, each case needing different settings can create a fresh mapper or use `mapper.copy()`:

```java
ObjectMapper baseMapper = new ObjectMapper();

ObjectMapper strictMapper = baseMapper.copy();
ObjectMapper tolerantMapper = baseMapper.copy()
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Both mappers have independent configurations. This lets you compare the impact of a feature without letting shared state affect other tests.

### 3.2. Using `ObjectReader` and `ObjectWriter` for per-call configuration

If only a single read or write requires custom settings, prefer `ObjectReader` and `ObjectWriter`:

```java
ObjectReader reader = mapper.readerFor(UserRequest.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectWriter writer = mapper.writer()
        .with(SerializationFeature.INDENT_OUTPUT);
```

`ObjectReader` and `ObjectWriter` are configurationally immutable, making them suitable for read/write variants without mutating a shared mapper. Tests should invoke the exact reader/writer that the application will use.

## 4. Verifying JSON structure with `JsonNode`

When testing serialization, comparing full JSON strings is not always ideal. Object property order is rarely part of the business contract, and whitespace can vary with pretty printers.

Instead of:

```java
assertEquals("{\"id\":1,\"name\":\"An\"}", json);
```

you can parse the output and assert its structure:

```java
JsonNode node = mapper.readTree(json);

assertEquals(1, node.path("id").asInt());
assertEquals("An", node.path("name").asText());
assertTrue(node.path("active").isBoolean());
assertFalse(node.has("password"));
```

Node types should be checked separately when data type is part of the contract. For example, JSON number `123` differs from JSON string `"123"`; `asText()` can coerce both to text and hide a type bug. Use `isNumber()`, `isTextual()`, `isBoolean()`, `isArray()`, and `isObject()` when needed.

Exact string comparison still fits when exact formatting is the contract, such as signature payloads, canonical JSON, specific date format strings, or JSON Lines. In those cases, make clear why ordering/whitespace matters.

## 5. Testing `@JsonProperty` and naming strategies

Suppose a class has property `displayName`, yet the API requires JSON field `display_name`:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public class UserProfile {
    private Long id;
    private String displayName;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    @JsonProperty("display_name")
    public String getDisplayName() {
        return displayName;
    }

    @JsonProperty("display_name")
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Serialization test:

```java
@Test
void writesExplicitJsonPropertyName() throws Exception {
    UserProfile profile = new UserProfile();
    profile.setId(10L);
    profile.setDisplayName("An Nguyen");

    JsonNode json = mapper.readTree(mapper.writeValueAsString(profile));

    assertEquals("An Nguyen", json.path("display_name").asText());
    assertFalse(json.has("displayName"));
}
```

Deserialization test:

```java
@Test
void readsExplicitJsonPropertyName() throws Exception {
    String input = """
            {"id":10,"display_name":"An Nguyen"}
            """;

    UserProfile profile = mapper.readValue(input, UserProfile.class);

    assertEquals(10L, profile.getId());
    assertEquals("An Nguyen", profile.getDisplayName());
}
```

### 5.1. Checking the impact of a global naming strategy

Jackson can apply a naming strategy to properties via mapper configuration:

```java
ObjectMapper snakeCaseMapper = new ObjectMapper()
        .setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
```

A class without `@JsonProperty` can be converted from `firstName` to `first_name`. Tests should verify the exact mapper and exact class:

```java
@Test
void appliesGlobalSnakeCaseNamingStrategy() throws Exception {
    PlainUser user = new PlainUser("An", "Nguyen");

    JsonNode json = snakeCaseMapper.readTree(
            snakeCaseMapper.writeValueAsString(user));

    assertTrue(json.has("first_name"));
    assertTrue(json.has("last_name"));
}
```

Explicit names via `@JsonProperty` are normally used as the specified property name instead of being transformed further by a naming strategy. When a class combines explicit annotations with a naming strategy, test the output on your exact Jackson version and configuration; do not deduce JSON names solely from Java names.

## 6. Testing `@JsonAlias` and legacy input compatibility

`@JsonAlias` allows deserialization to accept additional legacy or alternative names, while serialization still uses the primary property name:

```java
public class PartnerUser {
    @JsonProperty("display_name")
    @JsonAlias({"displayName", "name"})
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Alias test:

```java
@ParameterizedTest
@ValueSource(strings = {"display_name", "displayName", "name"})
void acceptsCurrentAndLegacyNames(String propertyName) throws Exception {
    String json = "{\"" + propertyName + "\":\"An\"}";

    PartnerUser user = mapper.readValue(json, PartnerUser.class);

    assertEquals("An", user.getDisplayName());
}
```

Canonical output test:

```java
@Test
void writesOnlyCanonicalPropertyName() throws Exception {
    PartnerUser user = new PartnerUser();
    user.setDisplayName("An");

    JsonNode json = mapper.readTree(mapper.writeValueAsString(user));

    assertTrue(json.has("display_name"));
    assertFalse(json.has("displayName"));
    assertFalse(json.has("name"));
}
```

This pattern is useful when an API renames a field yet must continue accepting old payloads during a transition period. Tests should document which aliases are supported and when legacy aliases are scheduled for removal.

## 7. Testing `@JsonIgnore` and access direction

Annotations can create marked differences between input and output.

```java
public class CredentialsRequest {
    private String username;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String password;

    @JsonIgnore
    private String internalNote;

    // getters and setters
}
```

Deserializing password test:

```java
@Test
void readsWriteOnlyPassword() throws Exception {
    CredentialsRequest request = mapper.readValue(
            "{\"username\":\"an\",\"password\":\"secret\"}",
            CredentialsRequest.class);

    assertEquals("secret", request.getPassword());
}
```

Serialization test:

```java
@Test
void doesNotWriteWriteOnlyOrIgnoredProperties() throws Exception {
    CredentialsRequest request = new CredentialsRequest();
    request.setUsername("an");
    request.setPassword("secret");
    request.setInternalNote("private");

    JsonNode json = mapper.readTree(mapper.writeValueAsString(request));

    assertEquals("an", json.path("username").asText());
    assertFalse(json.has("password"));
    assertFalse(json.has("internalNote"));
}
```

Do not use a round-trip test to verify `password` is preserved: serialization intentionally omits password, so deserializing that output back will not restore the value. Test each direction according to the annotation's purpose.

## 8. Testing `@JsonInclude` and null/empty differences

`@JsonInclude` decides which properties are included in JSON output based on value state. Example:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class ProfileResponse {
    private String displayName;
    private String phone;
    private List<String> tags;

    // getters and setters
}
```

Null test:

```java
@Test
void omitsNullProperties() throws Exception {
    ProfileResponse response = new ProfileResponse();
    response.setDisplayName("An");
    response.setPhone(null);
    response.setTags(List.of());

    JsonNode json = mapper.readTree(mapper.writeValueAsString(response));

    assertTrue(json.has("displayName"));
    assertFalse(json.has("phone"));
    assertTrue(json.has("tags"));
    assertTrue(json.path("tags").isArray());
    assertEquals(0, json.path("tags").size());
}
```

`NON_NULL` only omits null; empty lists are still written. If using `NON_EMPTY`, empty lists and certain other empty values may be omitted per inclusion rules. Tests should cover null, empty string, empty collection, and normal values to ensure the contract does not change unexpectedly.

`@JsonInclude` is an output rule. Do not write a deserialization test expecting `NON_NULL` to reject or skip an incoming null; use different annotations or deserialization configuration if input also has a dedicated policy.

## 9. Testing `@JsonFormat` and date/time modules

A date property can use a custom format:

```java
public class ReportRequest {
    @JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "dd/MM/uuuu")
    private LocalDate reportDate;

    public LocalDate getReportDate() {
        return reportDate;
    }

    public void setReportDate(LocalDate reportDate) {
        this.reportDate = reportDate;
    }
}
```

The mapper needs the Java Time module registered:

```java
ObjectMapper dateMapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Test both directions:

```java
@Test
void formatsAndParsesDateUsingPropertyPattern() throws Exception {
    ReportRequest request = new ReportRequest();
    request.setReportDate(LocalDate.of(2026, 11, 12));

    JsonNode output = dateMapper.readTree(
            dateMapper.writeValueAsString(request));
    assertEquals("12/11/2026", output.path("reportDate").asText());

    ReportRequest restored = dateMapper.readValue(
            "{\"reportDate\":\"12/11/2026\"}",
            ReportRequest.class);
    assertEquals(LocalDate.of(2026, 11, 12), restored.getReportDate());
}
```

Test invalid format input:

```java
@Test
void rejectsDateOutsideDeclaredPattern() {
    assertThrows(JsonProcessingException.class,
            () -> dateMapper.readValue(
                    "{\"reportDate\":\"2026-11-12\"}",
                    ReportRequest.class));
}
```

A format annotation on a property can override the module's default format for that property. Test both annotated properties and unannotated properties if the same date type appears in multiple places.

## 10. Testing enum annotations and mapper features

Example enum whose `toString()` differs from `name()`:

```java
public enum OrderStatus {
    NEW("new"),
    IN_PROGRESS("in_progress");

    private final String wireName;

    OrderStatus(String wireName) {
        this.wireName = wireName;
    }

    @Override
    public String toString() {
        return wireName;
    }
}
```

The mapper can enable features to serialize enums via `toString()`:

```java
ObjectMapper enumMapper = new ObjectMapper()
        .enable(SerializationFeature.WRITE_ENUMS_USING_TO_STRING)
        .enable(DeserializationFeature.READ_ENUMS_USING_TO_STRING);
```

Test:

```java
@Test
void usesToStringWhenConfiguredForEnumValues() throws Exception {
    String json = enumMapper.writeValueAsString(OrderStatus.IN_PROGRESS);
    assertEquals("\"in_progress\"", json);

    OrderStatus restored = enumMapper.readValue(json, OrderStatus.class);
    assertEquals(OrderStatus.IN_PROGRESS, restored);
}
```

If only `WRITE_ENUMS_USING_TO_STRING` is enabled, deserialization tests must reflect the actual read configuration; do not assume serializer and deserializer flip together automatically. Also do not change `toString()` for debugging purposes if the mapper uses `toString()` as the wire representation.

## 11. Testing unknown-property features

A strict mapper can reject undeclared properties:

```java
ObjectMapper strictMapper = new ObjectMapper();
ObjectMapper tolerantMapper = new ObjectMapper()
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Strict test:

```java
@Test
void strictMapperRejectsUnknownProperty() {
    String json = "{\"name\":\"An\",\"legacyFlag\":true}";

    assertThrows(UnrecognizedPropertyException.class,
            () -> strictMapper.readValue(json, SimpleUser.class));
}
```

Tolerant test:

```java
@Test
void tolerantMapperIgnoresUnknownProperty() throws Exception {
    String json = "{\"name\":\"An\",\"legacyFlag\":true}";

    SimpleUser user = tolerantMapper.readValue(json, SimpleUser.class);

    assertEquals("An", user.getName());
}
```

If using `@JsonIgnoreProperties(ignoreUnknown = true)` on a class, tests should verify that class's policy independently of the strict mapper. The annotation can cause the class to accept unknown properties even when the default mapper is strict.

Do not disable `FAIL_ON_UNKNOWN_PROPERTIES` globally just so one endpoint stays compatible with legacy payloads if other endpoints require strict validation. Use a dedicated `ObjectReader` or a separate DTO for that endpoint.

## 12. Testing coercion and input data types

Jackson can convert certain scalars into other types depending on features/coercion configuration. For example, some configurations allow reading numeric strings as integers or single scalars as collections.

When the contract requires `quantity` to be a JSON number, do not just assert the Java value after deserialization. If the mapper allows coercion, JSON string `"3"` can be accepted and become integer `3`.

Strict contract tests should assert that wrong-type input is rejected:

```java
@Test
void rejectsStringWhenJsonNumberIsRequired() {
    String json = "{\"quantity\":\"3\"}";

    assertThrows(JsonProcessingException.class,
            () -> strictQuantityMapper.readValue(json, QuantityRequest.class));
}
```

If using Jackson 2.12 or later, `CoercionConfig` can configure behavior by logical type or raw class. Because coercion APIs and defaults can vary across versions, configure explicitly for your version and write tests for each important input rather than relying on defaults.

Boundary inputs to test:

- Number instead of string, and string instead of number.
- `null` into primitive or wrapper types.
- String boolean `"true"` vs. JSON boolean `true`.
- Single scalar into collection properties.
- Single-element array into scalar when that feature is enabled.
- Empty strings and whitespace-only strings.

## 13. Testing property annotations vs. mapper-wide configuration

An important point is that annotations usually have narrower scope than mapper configuration. For instance, a naming strategy applies across many properties, while `@JsonProperty` specifies a concrete name for one property.

Both layers of effect can be verified in a single test:

```java
ObjectMapper mapper = new ObjectMapper()
        .setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);

@Test
void explicitPropertyNameAndGlobalNamingStrategyAreBothAppliedAsExpected()
        throws Exception {
    NamingExample value = new NamingExample();
    value.setFirstName("An");
    value.setExternalCode("X-1");

    JsonNode json = mapper.readTree(mapper.writeValueAsString(value));

    assertTrue(json.has("first_name"));
    assertTrue(json.has("partnerCode"));
    assertFalse(json.has("external_code"));
}
```

Model:

```java
public class NamingExample {
    private String firstName;
    private String externalCode;

    public String getFirstName() {
        return firstName;
    }

    public void setFirstName(String firstName) {
        this.firstName = firstName;
    }

    @JsonProperty("partnerCode")
    public String getExternalCode() {
        return externalCode;
    }

    @JsonProperty("partnerCode")
    public void setExternalCode(String externalCode) {
        this.externalCode = externalCode;
    }
}
```

This test documents expected behavior when combining global settings with explicit property names. If the Jackson version or naming strategy changes, the test catches contract regressions.

## 14. Testing `@JsonView` and per-writer filters

If a class has multiple output levels, test each view separately:

```java
public class Views {
    public interface Public {}
    public interface Internal extends Public {}
}

public class AccountViewModel {
    @JsonView(Views.Public.class)
    private String displayName;

    @JsonView(Views.Internal.class)
    private String email;
}
```

```java
String publicJson = mapper.writerWithView(Views.Public.class)
        .writeValueAsString(account);
String internalJson = mapper.writerWithView(Views.Internal.class)
        .writeValueAsString(account);
```

Test that public output omits email; test that internal output includes email. If the mapper enables `MapperFeature.DEFAULT_VIEW_INCLUSION`, properties without `@JsonView` may still appear in views. Choose this feature explicitly and write tests reflecting the real configuration.

For property filters, construct separate `ObjectWriter`s with different allowlists and test each output. Do not only test that the filter provider was created; test actual JSON to ensure the target class has `@JsonFilter` and the writer uses the right provider.

## 15. Testing custom serializers/deserializers registered via modules

When a module changes how a type is converted, verify that the module is registered on the active mapper and that the serializer/deserializer is actually invoked.

Module example:

```java
SimpleModule module = new SimpleModule("money-module");
module.addSerializer(Money.class, new MoneySerializer());
module.addDeserializer(Money.class, new MoneyDeserializer());

ObjectMapper mapper = new ObjectMapper().registerModule(module);
```

Serialization and deserialization tests:

```java
@Test
void usesRegisteredMoneySerializer() throws Exception {
    String json = mapper.writeValueAsString(new Money("VND", new BigDecimal("1000")));
    assertEquals("\"VND 1000\"", json);
}

@Test
void usesRegisteredMoneyDeserializer() throws Exception {
    Money money = mapper.readValue("\"VND 1000\"", Money.class);
    assertEquals("VND", money.currency());
    assertEquals(new BigDecimal("1000"), money.amount());
}
```

Beyond behavioral tests, spies/fakes can be used in unit tests if you need to assert the serializer was called, though in most cases asserting the JSON and resulting object is stronger evidence because it verifies the observable contract.

## 16. Round-trip tests: when to use them

A round-trip serializes an object, then deserializes the resulting JSON back:

```java
String json = mapper.writeValueAsString(original);
UserProfile restored = mapper.readValue(json, UserProfile.class);
```

Properties that must be preserved can be compared:

```java
assertEquals(original.getId(), restored.getId());
assertEquals(original.getDisplayName(), restored.getDisplayName());
```

Round-trips are useful when the contract requires data preservation across both directions. However, they do not fit every model:

- `WRITE_ONLY` intentionally excludes properties from output.
- `READ_ONLY` intentionally ignores input.
- `@JsonIgnore` drops properties from binding.
- `@JsonInclude` may omit null/empty from output.
- Serializers may normalize values, such as converting timezones or rounding numbers.
- `@JsonAlias` accepts multiple input names yet produces only one canonical output name.

In such cases, verify each direction per policy instead of comparing the entire object before and after.

## 17. Verifying JSON contracts with reusable helpers

For many tests, you can create a helper that parses JSON and compares nodes:

```java
private JsonNode toTree(ObjectMapper mapper, Object value) throws Exception {
    return mapper.readTree(mapper.writeValueAsString(value));
}
```

Or compare expected and actual JSON structurally:

```java
JsonNode expected = mapper.readTree("""
        {
          "id": 10,
          "display_name": "An"
        }
        """);

JsonNode actual = mapper.readTree(mapper.writeValueAsString(profile));

assertEquals(expected, actual);
```

`JsonNode.equals()` compares structure and node values; property order inside objects does not need to be part of the check. For numbers, keep numeric types and representations consistent if the contract cares about precision or scale.

Do not create overly generic helpers that obscure mapper configuration. Test names should state which mapper, which feature, and which contract are being verified.

## 18. Using parameterized tests for multiple configurations or inputs

JUnit 5 parameterized tests let you verify the same rule across multiple inputs:

```java
@ParameterizedTest
@CsvSource({
        "2026-11-12, 2026-11-12",
        "2024-02-29, 2024-02-29"
})
void readsSupportedIsoDates(String input, String expected) throws Exception {
    LocalDate actual = dateMapper.readValue(
            "\"" + input + "\"",
            LocalDate.class);

    assertEquals(LocalDate.parse(expected), actual);
}
```

You can build a test matrix for:

- Legacy field aliases and new field names.
- Valid and invalid enum IDs.
- Valid dates, nonexistent dates, and malformed patterns.
- Null, empty, and non-empty.
- Unknown properties with strict and tolerant mappers.
- Scalars/arrays with features enabled and disabled.

Each test case should state clearly which configuration applies. When varying one feature between two mappers, keep all other settings identical so results map directly to a single cause.

## 19. Testing differences between default and production mappers

A common mistake is creating a fresh mapper in tests:

```java
ObjectMapper mapper = new ObjectMapper();
```

while production uses a mapper configured by a framework with different modules, mix-ins, naming strategies, or features. Unit tests can pass while the live endpoint serializes differently.

Maintain two testing layers:

1. **Unit tests:** construct small, explicitly configured mappers to test annotations or isolated features.
2. **Integration tests:** inject the real mapper bean or call HTTP endpoints/message converters to verify production configuration.

For example, a Spring test can inject the `ObjectMapper` bean:

```java
@SpringBootTest
class JacksonConfigurationIntegrationTest {
    @Autowired
    ObjectMapper objectMapper;

    @Test
    void applicationMapperUsesExpectedNamingStrategy() throws Exception {
        JsonNode json = objectMapper.readTree(
                objectMapper.writeValueAsString(new PlainUser("An", "Nguyen")));

        assertTrue(json.has("first_name"));
    }
}
```

If the application has multiple mapper beans, inject the exact bean with a qualifier. When verifying HTTP serialization, call endpoints through a test client so traffic passes through the real converter.

## 20. Testing precedence and configuration interactions

Annotations and mapper settings can act on the same property simultaneously. Do not only test them individually if production combines them.

Combinations to consider:

| Combined configuration | What to verify |
|---|---|
| `@JsonProperty` + naming strategy | Final JSON property name |
| `@JsonFormat` + date module | Whether property pattern applies to both reading and writing |
| `@JsonInclude` + global inclusion | Whether null/empty properties appear |
| `@JsonIgnore` + getter/setter visibility | Whether property is truly excluded in both directions |
| `@JsonView` + `DEFAULT_VIEW_INCLUSION` | Whether properties without a view appear |
| `@JsonAlias` + unknown property policy | Aliases accepted while other unknown names follow policy |
| Mix-in + target annotations | Final annotations recognized by Jackson |
| Module serializer + property `using` | Which serializer is used at that site |

There is no single precedence table covering every annotation. Jackson merges metadata by annotation kind, member, property, type introspection, and version. Thus, when two configuration sources interact, testing actual JSON output is the most reliable verification.

## 21. Testing per-read/write configuration

`ObjectReader` and `ObjectWriter` help verify per-call policies without modifying the mapper:

```java
ObjectReader strictReader = mapper.readerFor(SimpleUser.class);
ObjectReader tolerantReader = mapper.readerFor(SimpleUser.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectWriter compactWriter = mapper.writer();
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();
```

Tests can compare:

```java
@Test
void readerSpecificFeatureDoesNotChangeOtherReader() throws Exception {
    String json = "{\"name\":\"An\",\"legacy\":true}";

    assertThrows(JsonProcessingException.class,
            () -> strictReader.readValue(json));

    SimpleUser user = tolerantReader.readValue(json);
    assertEquals("An", user.getName());
}
```

This is a clean way to verify that an endpoint needing tolerant input does not alter the behavior of stricter endpoints.

## 22. Regression testing when changing annotations

When changing annotations, capture the JSON contract before and after the change. For example, changing:

```java
@JsonProperty("fullName")
```

to:

```java
@JsonProperty("display_name")
@JsonAlias("fullName")
```

Regression tests should assert:

- New output writes only `display_name`.
- New input with `display_name` reads properly.
- Legacy input with `fullName` still reads during the compatibility period.
- Input with unsupported names is still rejected or handled per unknown-property policy.
- Other properties do not change names unexpectedly.

A small annotation change can affect multiple endpoints if a class is shared. Before editing, identify every serialization/deserialization boundary using that class; afterward, test critical contracts at each boundary.

## 23. Testing errors and error messages

Do not merely test that deserialization fails. For APIs, verify errors are translated into structured responses and do not leak sensitive payloads.

Example test for wrong-type input:

```java
@Test
void rejectsInvalidQuantity() {
    String json = "{\"quantity\":\"many\"}";

    JsonProcessingException error = assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(json, QuantityRequest.class));

    assertTrue(error.getMessage().contains("quantity"));
}
```

At the controller/service layer, test that exception handlers return appropriate error codes and messages do not expose passwords/tokens or full raw inputs. Do not depend on exact full internal Jackson exception strings if version upgrades may alter wording; assert exception types and key paths/fields.

## 24. A comprehensive sample test suite

A test class can combine these core examples:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class JacksonConversionContractTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void writesCanonicalFieldName() throws Exception {
        UserProfile profile = new UserProfile();
        profile.setDisplayName("An");

        JsonNode json = mapper.readTree(mapper.writeValueAsString(profile));

        assertTrue(json.has("display_name"));
        assertFalse(json.has("displayName"));
    }

    @Test
    void readsCanonicalFieldName() throws Exception {
        UserProfile profile = mapper.readValue(
                "{\"display_name\":\"An\"}",
                UserProfile.class);

        assertEquals("An", profile.getDisplayName());
    }

    @Test
    void ignoresWriteOnlySecretOnOutput() throws Exception {
        CredentialsRequest request = new CredentialsRequest();
        request.setUsername("an");
        request.setPassword("secret");

        JsonNode json = mapper.readTree(mapper.writeValueAsString(request));

        assertFalse(json.has("password"));
    }

    @Test
    void keepsJsonNumberAsNumber() throws Exception {
        QuantityResponse response = new QuantityResponse(3);

        JsonNode json = mapper.readTree(mapper.writeValueAsString(response));

        assertTrue(json.path("quantity").isNumber());
        assertEquals(3, json.path("quantity").intValue());
    }
}
```

The models in these examples must declare the corresponding annotations from earlier sections. In real projects, split test classes by contract or module so it is easy to identify which mapper and model are under test.

## 25. Common testing pitfalls

| Symptom | Possible cause | Improvement |
|---|---|---|
| JSON string comparison test fails despite valid data | Property order or whitespace changed | Parse into `JsonNode` and compare structure |
| Round-trip test misses dropped field | Both directions omit the field or test doesn't check it | Test serialization and deserialization independently |
| Password is lost after round-trip | `WRITE_ONLY` intentionally omits password from JSON | Test input and output in two separate tests |
| Tests pass but production fails | Custom test mapper differs from framework mapper | Test the actual mapper bean or HTTP converter |
| Changing a global feature breaks other tests | Shared mapper configuration mutated | Create separate mappers or use dedicated readers/writers |
| `asText()` makes test ignore wrong JSON type | Both numbers and strings can be read as text | Check `isNumber()`/`isTextual()` first |
| Legacy alias accidentally becomes output name | Confusing `@JsonAlias` with `@JsonProperty` | Test canonical output name and individual input names |
| Tests only cover happy paths | Missing null, empty, unknown, or wrong-type inputs | Build a test matrix for boundary inputs |
| Annotation/feature conflicts go undetected | Only testing each configuration in isolation | Test production-like combinations |
| Tests depend on exact exception wording | Wording changes across Jackson versions | Assert exception type and relevant path |

## 26. Workflow for building a test matrix

When a model has many annotations and mapper features, create a test table before writing tests:

| Group | Verification question | Evidence to assert |
|---|---|---|
| Property name | Which JSON name is used? | `has()` for right name and `has()` for unwanted names |
| Access direction | Does field accept input, emit output, or both? | Java value after read and field presence/absence after write |
| Inclusion | Are null/empty values omitted? | `has()`, `isNull()`, `size()` |
| Format | How are dates/numbers/enums represented? | Output string and parsed object |
| Unknown input | Are unknown fields rejected or ignored? | Exception or resulting object |
| Coercion | Are wrong-type inputs converted? | Exception or specific node/value type |
| Scope | Which mapper/property/writer does setting affect? | Compare two mappers or two readers/writers |
| Compatibility | Do legacy aliases or payloads still work? | Parameterized tests for each variant |
| Regression | Are other properties affected? | Assert key fields across the full JSON contract |

Each test should vary one primary factor. When testing interactions, document which annotations and features are combined so maintainers understand why the output looks the way it does.

## 27. Takeaways

Jackson annotations and configuration can affect serialization and deserialization differently, at the scope of a property, class, mapper, or individual read/write call. Test JSON output and deserialized objects independently; use `JsonNode` to check field names, types, and presence; use `ObjectReader`/`ObjectWriter` or separate mappers to isolate configuration; and use round-trips only when the contract genuinely requires preserving data across both directions.

A strong test suite not only verifies happy paths, but also documents behavior for aliases, null/empty values, unknown fields, wrong types, formats, secrets, and combined settings. By testing against the application's actual mapper and asserting the observable contract, annotation or feature changes are far less likely to break clients or integrated systems.
