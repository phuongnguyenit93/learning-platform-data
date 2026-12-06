# Testing Null, Missing, Empty, and Default Values

When Jackson deserializes JSON into a Java object, a property can be in several distinct states: absent, present with `null`, present with an empty string, an empty collection, an empty object, or a concrete value. These states can produce different Java results, yet sometimes converge to the same value after binding. If a test checks only the final getter, it can miss bugs in the API contract.

Proper testing requires defining the meaning of each state and observing both the resulting value and how Jackson constructs the object. For instance, a missing property in a mutable bean normally skips the setter and preserves the initializer; an explicit null may invoke the setter with `null`; an empty string assigns an empty string; an empty array creates a collection with zero elements. With creator-based binding, missing and null may be handled according to features or constructor logic. With PATCH, missing usually means keeping the current value, whereas null may mean clearing it.

## 1. Distinguishing Input States

For a property named `nickname`, the following JSON payloads have different meanings:

`````````json
{}
`````````

The `nickname` property is missing. There is no token for this property.

`````````json
{"nickname": null}
`````````

The property is present and has an explicit `null`.

`````````json
{"nickname": ""}
`````````

The property is present with an empty string.

`````````json
{"nickname": "An"}
`````````

The property is present with a concrete value.

For collections and objects, there are additional distinct cases:

`````````json
{"tags": []}
`````````

The collection is present with zero elements.

`````````json
{"tags": null}
`````````

The collection is present and has a `null` value.

`````````json
{"address": {}}
`````````

The nested object is present with no properties.

`````````json
{"address": null}
`````````

The nested object is present and has a `null` value.

Do not conflate these cases simply because several of them yield Java `null` or an empty collection. The contract must specify which states are accepted and what they mean.

### 1.1. Matrix of States to Test

| JSON input | Meaning | Possible expected outcome |
|---|---|---|
| Property absent | Missing | Keep initializer/default or fail |
| Property is `null` | Explicit null | Assign null, skip, use empty, or fail per policy |
| String is empty | Empty string | Assign empty string or fail validation |
| String is whitespace | Text containing whitespace | Preserve, trim, or reject per contract |
| Array is `[]` | Empty collection | Empty collection |
| Array is `null` | Null collection | Null, keep old value, or fail |
| Array contains `null` elements | Null content | Keep, skip, replace with empty, or fail |
| Object is `{}` | Empty object | Instantiate nested object with its defaults |
| Object is `null` | Null nested object | Null or handle per null policy |

## 2. Preparing the ObjectMapper Used in Tests

Create a mapper matching the production configuration or use the application's shared factory method. Do not configure a different mapper in tests and assume production behaves the same way.

Basic example:

`````````java
private final ObjectMapper mapper = new ObjectMapper();
`````````

If the application uses the Java Time module, custom serializers/deserializers, or a naming strategy, the test mapper must register the required modules:

`````````java
ObjectMapper mapper = JsonMapper.builder()
    .findAndAddModules()
    .build();
`````````

In a Spring Boot project, you can inject the `ObjectMapper` used by the application context into tests. For tests targeting an isolated feature, create a dedicated mapper inside that test to make the tested configuration explicit.

Do not mutate a shared mapper's configuration after it has been used. Fully configure mappers before tests execute to prevent cross-test interference.

## 3. Testing Missing and Explicit Null in Mutable Beans

A bean with a default constructor and setters is the easiest case to observe:

`````````java
public class ProfileRequest {
    private String nickname;
    private boolean nicknameSetterCalled;

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nicknameSetterCalled = true;
        this.nickname = nickname;
    }

    public boolean isNicknameSetterCalled() {
        return nicknameSetterCalled;
    }
}
`````````

Tests:

`````````java
class ProfileRequestTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void missingPropertyDoesNotCallSetter() throws Exception {
        ProfileRequest request =
            mapper.readValue("{}", ProfileRequest.class);

        assertNull(request.getNickname());
        assertFalse(request.isNicknameSetterCalled());
    }

    @Test
    void explicitNullCallsSetterWithNull() throws Exception {
        ProfileRequest request = mapper.readValue(
            "{\"nickname\":null}",
            ProfileRequest.class
        );

        assertNull(request.getNickname());
        assertTrue(request.isNicknameSetterCalled());
    }

    @Test
    void emptyStringCallsSetterWithEmptyValue() throws Exception {
        ProfileRequest request = mapper.readValue(
            "{\"nickname\":\"\"}",
            ProfileRequest.class
        );

        assertEquals("", request.getNickname());
        assertTrue(request.isNicknameSetterCalled());
    }
}
`````````

Here, the `nicknameSetterCalled` flag is used purely to observe binding behavior in tests. Do not put real side effects like database writes or message publishing inside a setter just to check whether the setter was called.

If a field has no initializer, both missing and explicit null cause the getter to return `null`. Only a presence flag shows whether the property appeared and the setter ran. In production models, add presence flags only when the contract actually needs to distinguish those states.

## 4. Testing Initializers and Default Values

In mutable beans, field initializers are typically preserved when properties are missing:

`````````java
public class SearchRequest {
    private String query = "";
    private int page = 1;
    private boolean includeArchived = false;

    public String getQuery() { return query; }
    public void setQuery(String query) { this.query = query; }

    public int getPage() { return page; }
    public void setPage(int page) { this.page = page; }

    public boolean isIncludeArchived() { return includeArchived; }
    public void setIncludeArchived(boolean value) {
        this.includeArchived = value;
    }
}
`````````

Test that missing preserves initializers:

`````````java
@Test
void missingPropertiesKeepFieldInitializers() throws Exception {
    SearchRequest request =
        mapper.readValue("{}", SearchRequest.class);

    assertEquals("", request.getQuery());
    assertEquals(1, request.getPage());
    assertFalse(request.isIncludeArchived());
}
`````````

Explicit null can overwrite an initializer depending on type and null policy:

`````````java
@Test
void explicitNullCanReplaceReferenceDefault() throws Exception {
    ProfileWithDefault request = mapper.readValue(
        "{\"nickname\":null}",
        ProfileWithDefault.class
    );

    assertNull(request.getNickname());
}
`````````

Meanwhile, if the setter uses `Nulls.SKIP`, explicit null is ignored and the initializer stays intact. Therefore, default tests must cover both missing and explicit null; testing an empty JSON object alone is not enough to verify the null policy.

### 4.1. Primitive Defaults

Java primitives cannot hold `null`. Example:

`````````java
public class CounterRequest {
    private int count = 7;
    private boolean enabled = true;

    public int getCount() { return count; }
    public void setCount(int count) { this.count = count; }

    public boolean isEnabled() { return enabled; }
    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }
}
`````````

When a property is missing, the initializer may be preserved. When explicit null is bound to a primitive, Jackson's default behavior may convert it to the primitive default such as `0` or `false`. To avoid silently accepting null values, enable:

`````````java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
    .build();
`````````

Test:

`````````java
@Test
void explicitNullForPrimitiveFailsWhenConfigured() {
    ObjectMapper strictMapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .build();

    assertThrows(JsonMappingException.class, () ->
        strictMapper.readValue(
            "{\"count\":null}",
            CounterRequest.class
        )
    );
}
`````````

If the contract needs to distinguish `null` from `0` or `false`, use wrapper types `Integer`/`Boolean` instead of primitives. Wrapper types can hold `null`; primitives cannot.

### 4.2. Do Not Confuse Java Defaults with Contract Defaults

`0`, `false`, and `null` may merely be Java's zero-initialization defaults, not necessarily business defaults. For example, default `page` might be `1`, default retry count `3`, while a default `accountBalance` of `0` may need to be initialized by a domain factory.

Write tests that verify business defaults explicitly. Do not rely on Java zero initialization to implicitly represent API rules.

## 5. JsonSetter and Null Handling Policies

Jackson supports per-property null policies via `@JsonSetter`:

`````````java
public class ProfileWithNullPolicies {
    private String preserve = "initial";
    private String reject = "initial";
    private String empty = "initial";

    @JsonSetter(value = "preserve", nulls = Nulls.SKIP)
    public void setPreserve(String value) {
        preserve = value;
    }

    @JsonSetter(value = "reject", nulls = Nulls.FAIL)
    public void setReject(String value) {
        reject = value;
    }

    @JsonSetter(value = "empty", nulls = Nulls.AS_EMPTY)
    public void setEmpty(String value) {
        empty = value;
    }

    public String getPreserve() { return preserve; }
    public String getReject() { return reject; }
    public String getEmpty() { return empty; }
}
`````````

Policies:

| Policy | Behavior when JSON contains explicit null |
|---|---|
| `Nulls.SET` | Assigns `null` to the property |
| `Nulls.SKIP` | Skips assignment, preserving the existing value |
| `Nulls.FAIL` | Throws a mapping error |
| `Nulls.AS_EMPTY` | Uses the empty value provided by the target type's deserializer |
| `Nulls.DEFAULT` | Uses Jackson's default policy |

Test each policy:

`````````java
@Test
void nullSkipPreservesInitializer() throws Exception {
    ProfileWithNullPolicies value = mapper.readValue(
        "{\"preserve\":null}",
        ProfileWithNullPolicies.class
    );

    assertEquals("initial", value.getPreserve());
}

@Test
void nullFailRejectsExplicitNull() {
    assertThrows(JsonMappingException.class, () ->
        mapper.readValue(
            "{\"reject\":null}",
            ProfileWithNullPolicies.class
        )
    );
}

@Test
void nullAsEmptyUsesStringDeserializerEmptyValue() throws Exception {
    ProfileWithNullPolicies value = mapper.readValue(
        "{\"empty\":null}",
        ProfileWithNullPolicies.class
    );

    assertEquals("", value.getEmpty());
}
`````````

`Nulls.AS_EMPTY` depends on the empty value provided by the target type's deserializer. For `String`, the empty value is typically an empty string; for collections, typically an empty collection. Do not assume every custom type shares the same empty value. If specific behavior is needed, write a custom deserializer or handle it in a factory/domain constructor.

### 5.1. Nulls.SKIP Does Not Distinguish Missing from Null

For the `preserve` property in the example above:

- Missing: setter is not called; the initializer value remains intact.
- Explicit null: the `SKIP` policy skips the setter; the initializer value also remains intact.

The getter produces the same result. If a use case needs to know whether the client sent the property, track presence separately. `Nulls.SKIP` only controls assignment; it does not provide a flag indicating that `null` appeared.

### 5.2. Content Nulls for Collections

A property's null policy and the null policy for elements inside a collection are two separate settings:

`````````java
public class TagRequest {
    private List<String> tags = new ArrayList<>();

    @JsonSetter(
        value = "tags",
        nulls = Nulls.SET,
        contentNulls = Nulls.SKIP
    )
    public void setTags(List<String> tags) {
        this.tags = tags;
    }

    public List<String> getTags() {
        return tags;
    }
}
`````````

With this configuration, the `tags` property itself can receive `null`, while `null` elements inside the list are skipped when Jackson processes content nulls. Test:

`````````java
@Test
void contentNullSkipRemovesNullElements() throws Exception {
    TagRequest request = mapper.readValue(
        "{\"tags\":[\"java\",null,\"jackson\"]}",
        TagRequest.class
    );

    assertEquals(List.of("java", "jackson"), request.getTags());
}
`````````

To reject `null` elements:

`````````java
@JsonSetter(contentNulls = Nulls.FAIL)
public void setTags(List<String> tags) {
    this.tags = tags;
}
`````````

Test arrays containing `null` separately and assert the failure. Do not test only `tags: null`; that tests null for the entire collection, not content nulls.

## 6. Testing Empty Strings, Whitespace, and Empty Collections

Empty is not null:

`````````java
@Test
void emptyStringIsPreserved() throws Exception {
    ProfileRequest request = mapper.readValue(
        "{\"nickname\":\"\"}",
        ProfileRequest.class
    );

    assertEquals("", request.getNickname());
}
`````````

Whitespace is also not automatically empty:

`````````java
@Test
void whitespaceStringIsPreservedByDefaultBinding() throws Exception {
    ProfileRequest request = mapper.readValue(
        "{\"nickname\":\"   \"}",
        ProfileRequest.class
    );

    assertEquals("   ", request.getNickname());
}
`````````

If the domain requires trimming or rejecting whitespace-only strings, test that rule in the validation/domain layer instead of assuming Jackson normalizes every `String`.

Empty collection:

`````````java
@Test
void emptyArrayCreatesEmptyCollection() throws Exception {
    TagRequest request = mapper.readValue(
        "{\"tags\":[]}",
        TagRequest.class
    );

    assertNotNull(request.getTags());
    assertTrue(request.getTags().isEmpty());
}
`````````

Empty object:

`````````java
@Test
void emptyNestedObjectCreatesObjectWithItsDefaults() throws Exception {
    CustomerRequest request = mapper.readValue(
        "{\"address\":{}}",
        CustomerRequest.class
    );

    assertNotNull(request.getAddress());
    assertEquals("unknown", request.getAddress().getCity());
}
`````````

Empty-object tests require the nested model to have clear defaults. An object `{}` does not mean the nested object is `null`; Jackson can still instantiate it and leave its child properties in their default states.

### 6.1. Distinguishing Collection Variants

| Input | What the test should verify |
|---|---|
| `tags` absent | Are defaults/initializers preserved? |
| `tags: null` | What is the property-level null policy? |
| `tags: []` | Is an empty list created? |
| `tags: [null]` | Are content nulls kept, skipped, or rejected? |
| `tags: [""]` | Are empty strings valid? |
| `tags: [" "]` | Is whitespace preserved or rejected by validation? |

For `Map`, test similarly: missing property, null, empty map, entries with null values, and empty keys/values per contract.

## 7. Testing Creator-Based Binding

With constructors or factories annotated with `@JsonCreator`, Jackson collects properties and then invokes the creator. Missing and explicit null can both enter the creator as `null` unless rejection features are enabled.

Example:

`````````java
public final class PageRequest {
    private final String query;
    private final Integer page;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public PageRequest(
            @JsonProperty(value = "query", required = true) String query,
            @JsonProperty("page") Integer page) {
        this.query = query;
        this.page = page == null ? 1 : page;
    }

    public String getQuery() { return query; }
    public Integer getPage() { return page; }
}
`````````

In this example, both a missing `page` and an explicit `null` `page` normalize to `1`. That is a constructor decision; if distinguishing the two states is necessary, a constructor taking a plain `Integer` parameter does not carry enough information.

Test defaults:

`````````java
@Test
void creatorAppliesPageDefaultForMissingAndNull() throws Exception {
    PageRequest missing = mapper.readValue(
        "{\"query\":\"jackson\"}",
        PageRequest.class
    );
    PageRequest explicitNull = mapper.readValue(
        "{\"query\":\"jackson\",\"page\":null}",
        PageRequest.class
    );

    assertEquals(1, missing.getPage());
    assertEquals(1, explicitNull.getPage());
}
`````````

### 7.1. Rejecting Missing Creator Properties

You can enable:

`````````java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
    .build();
`````````

This feature applies to creator properties and can reject parameters otherwise considered optional. If only specific properties must be required, use required metadata/creator logic and test the behavior on your Jackson version. Do not enable global features without checking all creator DTOs.

Test:

`````````java
@Test
void missingRequiredCreatorPropertyFails() {
    ObjectMapper strictMapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
        .build();

    assertThrows(JsonMappingException.class, () ->
        strictMapper.readValue("{}", RequiredCommand.class)
    );
}
`````````

### 7.2. Rejecting Null Creator Properties

Corresponding feature:

`````````java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
    .build();
`````````

It rejects creator properties given an explicit `null`. If missing and null need to be distinguished, test both separately since they can trigger two different exception paths.

### 7.3. JsonProperty.defaultValue Does Not Automatically Assign Defaults in All Cases

The `defaultValue` attribute on `@JsonProperty` is primarily metadata for introspection/schemas or framework integration. Do not assume simply declaring:

`````````java
@JsonProperty(defaultValue = "1")
private int page;
`````````

causes Jackson Databind to assign `1` when the property is missing. Put defaults in field initializers, creators, builders, or custom deserializers, and write tests for that behavior.

## 8. Testing Presence with JsonNode

When you need to determine whether a property appeared in JSON, `JsonNode` offers explicit checks:

`````````java
JsonNode root = mapper.readTree(json);

JsonNode nickname = root.get("nickname");
`````````

Cases:

| JSON | `root.get("nickname")` | `has("nickname")` | `hasNonNull("nickname")` |
|---|---|---:|---:|
| `{}` | Java `null` reference | `false` | `false` |
| `{"nickname":null}` | `NullNode` | `true` | `false` |
| `{"nickname":""}` | Empty `TextNode` | `true` | `true` |
| `{"nickname":"An"}` | `TextNode` with content | `true` | `true` |

Test:

`````````java
@Test
void treeModelDistinguishesMissingNullAndEmpty() throws Exception {
    JsonNode missing = mapper.readTree("{}");
    JsonNode explicitNull = mapper.readTree("{\"nickname\":null}");
    JsonNode empty = mapper.readTree("{\"nickname\":\"\"}");

    assertFalse(missing.has("nickname"));
    assertNull(missing.get("nickname"));

    assertTrue(explicitNull.has("nickname"));
    assertTrue(explicitNull.get("nickname").isNull());

    assertTrue(empty.has("nickname"));
    assertTrue(empty.get("nickname").isTextual());
    assertEquals("", empty.get("nickname").textValue());
}
`````````

`hasNonNull` returns `false` for both missing and explicit null, so do not rely on that method alone to distinguish the two states. `path("nickname")` returns `MissingNode` when a property does not exist, whereas `get` returns a Java `null` reference; these are two distinct APIs.

### 8.1. Checking Empty Objects and Empty Arrays in the Tree

`````````java
JsonNode objectNode = mapper.readTree("{\"address\":{}}");
JsonNode arrayNode = mapper.readTree("{\"tags\":[]}");

assertTrue(objectNode.get("address").isObject());
assertEquals(0, objectNode.get("address").size());

assertTrue(arrayNode.get("tags").isArray());
assertEquals(0, arrayNode.get("tags").size());
`````````

Empty objects and empty arrays both have size 0, yet have different node types. Assert both `isObject()` and `isArray()` to avoid silently accepting the wrong structure.

## 9. Testing Update Semantics with readerForUpdating

When updating an existing object, missing normally means keeping the old value; explicit null may overwrite or be skipped per policy; empty strings/lists may replace old values with empty ones.

Example:

`````````java
public class UserProfile {
    private String nickname = "initial";
    private List<String> tags = new ArrayList<>(List.of("java"));

    public String getNickname() { return nickname; }
    public void setNickname(String nickname) { this.nickname = nickname; }

    public List<String> getTags() { return tags; }
    public void setTags(List<String> tags) { this.tags = tags; }
}
`````````

Test missing:

`````````java
@Test
void updatingWithMissingPropertyKeepsExistingValue() throws Exception {
    UserProfile existing = new UserProfile();

    mapper.readerForUpdating(existing)
        .readValue("{ }");

    assertEquals("initial", existing.getNickname());
    assertEquals(List.of("java"), existing.getTags());
}
`````````

Test explicit null:

`````````java
@Test
void updatingWithExplicitNullSetsReferencePropertyToNull() throws Exception {
    UserProfile existing = new UserProfile();

    mapper.readerForUpdating(existing)
        .readValue("{\"nickname\":null}");

    assertNull(existing.getNickname());
}
`````````

Test empty:

`````````java
@Test
void updatingWithEmptyValuesReplacesWithEmptyValues() throws Exception {
    UserProfile existing = new UserProfile();

    mapper.readerForUpdating(existing)
        .readValue("{\"nickname\":\"\",\"tags\":[]}");

    assertEquals("", existing.getNickname());
    assertTrue(existing.getTags().isEmpty());
}
`````````

These examples illustrate updates for simple beans/setters. Collection update behavior can depend on property type, setter/field access, and merge configuration. `readerForUpdating` is not a general-purpose deep merge. If you need to append, merge by ID, or keep old elements when missing, write explicit domain update logic and test its semantics separately.

### 9.1. Nulls.SKIP During Updates

If a setter has `@JsonSetter(nulls = Nulls.SKIP)`, explicit null can preserve the old value when using `readerForUpdating`. Tests must instantiate an object with existing values and verify:

- Missing preserves the value.
- Explicit null also preserves the value because of `SKIP`.
- Empty string replaces with an empty string.

These three inputs can produce identical outcomes for the first two cases for different reasons. If auditing which fields the client sent is required, store presence metadata explicitly.

## 10. Testing Serialization and JsonInclude

`@JsonInclude` controls properties during serialization. It does not set defaults during deserialization:

`````````java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class PublicProfile {
    private String nickname;
    private String city;

    // Getters and setters
}
`````````

Test:

`````````java
@Test
void nonNullOmitsNullPropertiesDuringSerialization() throws Exception {
    PublicProfile profile = new PublicProfile();
    profile.setNickname(null);
    profile.setCity("Da Nang");

    JsonNode json = mapper.readTree(mapper.writeValueAsBytes(profile));

    assertFalse(json.has("nickname"));
    assertEquals("Da Nang", json.get("city").asText());
}
`````````

With `NON_EMPTY`, empty strings and empty collections may also be omitted from output depending on property type:

`````````java
@JsonInclude(JsonInclude.Include.NON_EMPTY)
public class SearchResponse {
    private String message = "";
    private List<String> results = new ArrayList<>();

    // Getters and setters
}
`````````

Tests should verify that output omits `message`/`results` when empty according to policy. Do not conclude that missing fields in input will receive defaults from `NON_EMPTY`; inclusion only governs serialization.

### 10.1. Round-Trip Does Not Necessarily Preserve Initial State

Example:

1. An object has `nickname = null`.
2. The serializer uses `NON_NULL`, so it omits the property.
3. Deserializing that JSON into a bean with initializer `nickname = "Guest"`.
4. The result has `nickname = "Guest"`, no longer `null`.

This is not a parser bug; the serializer intentionally stripped null information from the representation. If round-tripping must preserve `null`, do not use a null-omitting inclusion policy for that contract, or use another representation to express the state.

Round-trip tests should check the semantics that must be preserved, rather than mechanically serializing, deserializing, and calling `equals`.

## 11. Testing Defaults for Nested Objects

A nested object can be missing, null, or empty:

`````````java
public class AddressRequest {
    private String city = "unknown";

    public String getCity() { return city; }
    public void setCity(String city) { this.city = city; }
}

public class CustomerRequest {
    private AddressRequest address = new AddressRequest();

    public AddressRequest getAddress() { return address; }
    public void setAddress(AddressRequest address) {
        this.address = address;
    }
}
`````````

Inputs:

`````````json
{}
`````````

Preserves the initialized `AddressRequest`.

`````````json
{"address":null}
`````````

Explicit null can replace the nested object with `null` under default policy.

`````````json
{"address":{}}
`````````

Jackson creates a new `AddressRequest`; `city` may keep its `"unknown"` initializer.

Test:

`````````java
@Test
void nestedMissingNullAndEmptyObjectAreDifferent() throws Exception {
    CustomerRequest missing =
        mapper.readValue("{}", CustomerRequest.class);
    CustomerRequest nil =
        mapper.readValue("{\"address\":null}", CustomerRequest.class);
    CustomerRequest empty =
        mapper.readValue("{\"address\":{}}", CustomerRequest.class);

    assertNotNull(missing.getAddress());
    assertEquals("unknown", missing.getAddress().getCity());

    assertNull(nil.getAddress());

    assertNotNull(empty.getAddress());
    assertEquals("unknown", empty.getAddress().getCity());
}
`````````

Missing preserves the initializer instance; empty object creates a different instance with the same default fields. If nested object identity matters, add `assertNotSame` or `assertSame` assertions per contract.

## 12. Testing with JUnit 5 Parameterized Tests

When multiple inputs share the same test structure, parameterized tests group cases cleanly while keeping each state explicit:

`````````java
@ParameterizedTest
@CsvSource({
    "'{\"nickname\":\"\"}', ''",
    "'{\"nickname\":\"An\"}', 'An'"
})
void readsStringValues(String json, String expected) throws Exception {
    ProfileRequest request = mapper.readValue(json, ProfileRequest.class);
    assertEquals(expected, request.getNickname());
}
`````````

For missing/null/empty cases with differing outcomes, use `MethodSource` to supply both JSON and expected behavior:

`````````java
static Stream<Arguments> nicknameCases() {
    return Stream.of(
        Arguments.of("{}", null, false),
        Arguments.of("{\"nickname\":null}", null, true),
        Arguments.of("{\"nickname\":\"\"}", "", true),
        Arguments.of("{\"nickname\":\"An\"}", "An", true)
    );
}

@ParameterizedTest
@MethodSource("nicknameCases")
void checksNicknameBinding(
        String json,
        String expectedValue,
        boolean expectedSetterCall) throws Exception {

    ProfileRequest request = mapper.readValue(json, ProfileRequest.class);

    assertEquals(expectedValue, request.getNickname());
    assertEquals(expectedSetterCall, request.isNicknameSetterCalled());
}
`````````

Parameterized tests fit input matrices well, but avoid cramming unrelated semantics into one hard-to-read test. Keep method names descriptive of what is being verified.

## 13. Testing Mapping Errors and Validation Errors

Jackson mapping errors and Bean Validation errors are two distinct kinds of errors.

Example JSON with wrong type:

`````````json
{"page":"first"}
`````````

If `page` is an `Integer` and coercion does not accept that input, Jackson reports a binding error before the DTO is constructed.

Conversely:

`````````json
{"page":-1}
`````````

may bind to `Integer` successfully, after which Bean Validation or domain validation rejects the negative value.

Mapping test:

`````````java
assertThrows(JsonMappingException.class, () ->
    mapper.readValue("{\"page\":\"first\"}", SearchRequest.class)
);
`````````

Bean Validation test:

`````````java
Set<ConstraintViolation<SearchRequest>> violations =
    validator.validate(request);

assertTrue(violations.stream()
    .anyMatch(v -> v.getPropertyPath().toString().equals("page")));
`````````

Do not catch every exception and only assert that an error occurred. Assert the appropriate Jackson exception type for mapping tests, and specific constraints/properties for validation tests.

## 14. Testing Unknown Properties and Duplicate Properties

Unknown property:

`````````java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

assertThrows(JsonMappingException.class, () ->
    strictMapper.readValue(
        "{\"nickname\":\"An\",\"unexpected\":true}",
        ProfileRequest.class
    )
);
`````````

If a DTO is configured to ignore unknown properties, write a test confirming unexpected fields are ignored per contract. Do not leave behavior dependent on an uncontrolled mapper configuration.

Duplicate property:

`````````java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();
ObjectMapper duplicateStrictMapper = new ObjectMapper(factory);

assertThrows(JsonProcessingException.class, () ->
    duplicateStrictMapper.readValue(
        "{\"nickname\":\"An\",\"nickname\":null}",
        ProfileRequest.class
    )
);
`````````

This test confirms the parser rejects repeated properties before the second value silently overwrites the first. If the contract allows duplicates (usually undesirable for command APIs), define the policy explicitly.

## 15. Testing Nulls in Arrays, Maps, and Nested Elements

Nulls can appear at multiple levels:

`````````json
{
  "tags": null,
  "metadata": {},
  "attributes": {
    "nickname": null
  },
  "items": [
    null,
    {"name": "A"}
  ]
}
`````````

Test separately:

- Collection property is `null`.
- Empty collection.
- `null` elements inside a collection.
- Empty map.
- Map entries with `null` values.
- `null` nested object.
- Empty nested object.
- `null` nested property.

Testing only root-level property nulls can miss content-null or nested-null bugs. Use `contentNulls` when an element-level policy is needed; use validation or domain constructors to check empty collections or cross-element invariants.

## 16. Test Helpers to Reduce Duplication

Small helpers can make JSON reading tests cleaner:

`````````java
private <T> T read(String json, Class<T> type) throws IOException {
    return mapper.readValue(json, type);
}
`````````

Or an error-checking helper:

`````````java
private void assertMappingFailure(String json, Class<?> type) {
    assertThrows(JsonMappingException.class, () ->
        mapper.readValue(json, type)
    );
}
`````````

Do not build overly generic helpers that hide inputs and expected results. In null/missing tests, the JSON string itself is a crucial part of the contract; keep it visible in the test.

## 17. Common Mistakes When Writing Tests

| Symptom | Cause | Correct Verification |
|---|---|---|
| Missing and null tests both pass, yet contract is broken | Only asserting the final getter | Track setter/presence or inspect `JsonNode` |
| Defaults go untested | Testing only JSON with all fields present | Test `{}` and each property omitted individually |
| Primitive null silently becomes `0`/`false` | `FAIL_ON_NULL_FOR_PRIMITIVES` not enabled | Use wrapper types or enable feature and test explicit null |
| `@JsonInclude` mistaken for input defaults | Confusing serialization policy with deserialization policy | Test serialization and deserialization independently |
| `Nulls.SKIP` treated as missing detection | `SKIP` only skips assigning `null` | Use a presence flag if knowing field presence is needed |
| Empty string treated as `null` | Coercion/custom deserializer/validation normalizing it | Test empty, whitespace, and null separately |
| Null array and array with null items conflated | Only testing property-level null | Test `nulls` and `contentNulls` separately |
| Empty object treated as `null` | Asserting nested field instead of nested instance | Assert object presence and default fields |
| Creator defaults fail to behave as expected | Relying on `@JsonProperty.defaultValue` | Put defaults in constructor/factory and test them |
| Updates accidentally clear fields | Incorrect null/missing semantics | Test `readerForUpdating` with missing, null, and empty |
| Round-trip loses `null` | `NON_NULL` or `NON_EMPTY` omits properties when writing | Check intermediate JSON and inclusion policy |
| Tests diverge from production mapper | Creating test mapper with mismatched configuration | Use production mapper or shared factory |

## 18. Minimum Test Matrix for a DTO

For each property, build a matrix by data type and contract:

| Property type | Missing | Null | Empty | Valid value | Invalid value |
|---|---|---|---|---|---|
| `String` | Default/required | `SET`/`SKIP`/`FAIL` | Empty string or validation error | Text | Wrong token type/length |
| `Integer` | Default/required | Null/`FAIL` | Not applicable | In range | String, decimal, overflow |
| `Boolean` | Default/required | Null/`FAIL` | Not applicable | `true`/`false` | Wrong token type |
| `List` | Default/null | Null policy | `[]` | Elements present | Null content/too many elements |
| `Map` | Default/null | Null policy | `{}` | Valid entries | Wrong value type/duplicates per contract |
| Nested object | Default/null | Null policy | `{}` | Valid object | Wrong structure |

Every cell does not need its own standalone test method if multiple cases share identical semantics, but there must be tests proving every important state. For DTOs used in PATCH requests, presence and null usually require closer verification than DTOs used solely for create requests.

## 19. Test Design Checklist

1. List each property and its missing, null, empty, and value states.
2. Identify whether defaults come from field initializers, constructors, builders, or the application layer.
3. Test missing on mutable beans to verify setters are not invoked and initializers are preserved.
4. Test explicit null against `Nulls.SET`, `SKIP`, `FAIL`, or `AS_EMPTY`.
5. Test primitive nulls with `FAIL_ON_NULL_FOR_PRIMITIVES` or switch to wrapper types if null must be retained.
6. Test empty strings, whitespace, empty arrays, empty maps, and empty objects separately.
7. Test content nulls in collections/maps, not just property-level null.
8. Test creator missing/null features and constructor defaults.
9. Use `JsonNode` to check presence when the final getter does not preserve the distinction.
10. Test `readerForUpdating` if the DTO is used for PATCH/partial updates.
11. Test serialization inclusion separately from deserialization defaults.
12. Test round-trip if the contract requires preserving semantics across both directions.
13. Test mapping errors and Bean Validation errors as two separate layers.
14. Use the exact production `ObjectMapper` or matching test configuration.

Testing null, missing, empty, and default values is testing the data contract. Missing indicates the producer did not supply the property; `null` is a transmitted value; empty is a present value containing no elements or content; default is a model or application decision when the data supplies no value. By testing each state with dedicated inputs, observing both values and presence, and using the exact production mapper, update bugs, data loss, and unintended defaults are caught easily before reaching services or databases.
