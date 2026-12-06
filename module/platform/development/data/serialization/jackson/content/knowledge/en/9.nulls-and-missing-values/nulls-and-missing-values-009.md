# Representing Optional Properties and the Role of the Optional Support Module

In Java, a property may have no value. When representing that data in JSON, you must clearly decide which case is **property absent**, which case is **property with a null value**, and which case is **property with a concrete value**.

`java.util.Optional<T>` provides a way to represent the presence or absence of a value in Java. However, JSON does not have a dedicated `Optional` type. For Jackson to map `Optional` to JSON values naturally, Jackson 2.x applications typically need the `jackson-datatype-jdk8` module with `Jdk8Module`.

This lesson explains how to represent optional properties in DTOs, how to register the module, serialization/deserialization behavior, how to distinguish absent from `null`, and when a different data model is needed instead of relying solely on `Optional`.

## 1. Optional Properties in Java and JSON

An optional property is one for which the data may not be provided or may have no value. For example, a user profile has an optional nickname:

```json
{
  "id": 42,
  "username": "an",
  "nickname": "Annie"
}
```

Another profile without a nickname:

```json
{
  "id": 43,
  "username": "binh"
}
```

And a payload where `nickname` is explicitly sent with a `null` value:

```json
{
  "id": 44,
  "username": "chi",
  "nickname": null
}
```

The three shapes above must be distinguished:

| JSON state | Common meaning |
| --- | --- |
| Property with a value, e.g., `"nickname": "Annie"` | The sender provided a value |
| Property absent | The sender did not provide the property |
| Property present with `null` | The sender sent the property and its value is `null` |

JSON has no `undefined` literal. An absent property is represented by omitting the property name from the object entirely.

The business meaning of missing and `null` depends on the API contract. For a profile update API, missing might mean keeping the current nickname, whereas `null` might mean clearing the nickname. For a creation API, both might be treated as not providing a nickname. Jackson only performs parsing and mapping; the application must define the meaning of each state.

## 2. Optional in Java

`Optional<T>` is a container that can hold a non-null value or represent the state of having no value.

Example:

```java
Optional<String> nickname = Optional.of("Annie");

Optional<String> missingNickname = Optional.empty();
```

Common ways to create and use `Optional`:

| API | Purpose |
| --- | --- |
| `Optional.of(value)` | Creates an `Optional` with a value; throws `NullPointerException` if `value` is `null` |
| `Optional.ofNullable(value)` | Creates an `Optional` with a value if non-null, otherwise empty |
| `Optional.empty()` | Creates an `Optional` with no value |
| `optional.isPresent()` | Checks whether a value is present |
| `optional.isEmpty()` | Checks whether no value is present (Java 11+) |
| `optional.orElse(defaultValue)` | Gets the value or a default value |
| `optional.orElseGet(supplier)` | Gets the value or computes a default value when needed |
| `optional.orElseThrow()` | Gets the value or throws an exception |

Example usage in a DTO:

```java
public record UserResponse(
    long id,
    String username,
    Optional<String> nickname
) {}
```

When `nickname` is present:

```java
UserResponse user = new UserResponse(
    42L,
    "an",
    Optional.of("Annie")
);
```

When `nickname` is absent:

```java
UserResponse user = new UserResponse(
    43L,
    "binh",
    Optional.empty()
);
```

`Optional` cannot hold a Java `null` inside. `Optional.ofNullable(null)` returns `Optional.empty()`. Therefore, `Optional` alone cannot simultaneously represent three independent states: property not provided, `null` provided, and value provided.

### 2.1. Optional does not replace validation

`Optional` represents the presence of a value, not whether that value is valid.

Example:

```java
Optional<String> email = Optional.of("not-an-email");
```

This `Optional` has a value, yet the string may still not be a valid email. The application still needs validation for format, length, ownership, or business rules.

Similarly, `Optional.empty()` does not mean data is allowed to be missing in every situation. If a field is required, validation or constructor/domain rules must reject the empty state.

### 2.2. Is Optional suitable as a DTO field?

By Java design, `Optional` is typically used as a return type when a method may not find a result. Using `Optional` as a field, parameter, or DTO component is a design choice that requires careful consideration.

`Optional` can be used in a DTO when:

- The JSON contract has a genuinely optional property.
- The team wants to explicitly express presence/absence in the Java layer.
- Jackson modules and related frameworks are appropriately configured and tested.

Consider ordinary nullable field types when:

- The project uses Bean Validation, persistence, or frameworks that do not handle `Optional` fields as expected.
- You need to distinguish missing, explicit `null`, and a concrete value.
- The DTO needs to describe patch/update operations with three-state semantics.

Do not use `Optional` solely to avoid every Java `null`. Choose the type based on the data contract and how the layers of the application process it.

## 3. Jackson's Optional Support Module

Jackson core/databind does not natively define JSON tokens for `Optional`. For Jackson 2.x, the module for Java 8 data types is:

- Artifact: `jackson-datatype-jdk8`
- Module class: `com.fasterxml.jackson.datatype.jdk8.Jdk8Module`
- Supported types include `Optional<T>` and primitive variants such as `OptionalInt`, `OptionalLong`, `OptionalDouble`.

The module registers serializers/deserializers so Jackson converts `Optional` into the underlying JSON value instead of treating `Optional` like an ordinary JavaBean.

### 3.1. Declaring the Gradle dependency

With Gradle:

```groovy
dependencies {
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jdk8")
}
```

If the project does not use a BOM or dependency platform to manage Jackson, declare a version compatible with the remaining Jackson artifacts. Do not let `jackson-databind`, `jackson-core`, `jackson-annotations`, and the JDK 8 module drift to mismatched versions arbitrarily.

### 3.2. Declaring the Maven dependency

With Maven:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jdk8</artifactId>
</dependency>
```

If the project uses a Spring Boot parent/BOM or Jackson BOM, let dependency management manage the version. Otherwise, declare the version explicitly and keep Jackson artifacts on the same matching release line.

### 3.3. Registering Jdk8Module in a standalone Java application

You can register it directly:

```java
ObjectMapper mapper = new ObjectMapper()
    .registerModule(new Jdk8Module());
```

Or use the `JsonMapper` builder:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new Jdk8Module())
    .build();
```

Once configured, reuse the mapper. Do not mutate module configuration while threads are using the mapper.

Another option is:

```java
ObjectMapper mapper = new ObjectMapper()
    .findAndRegisterModules();
```

`findAndRegisterModules()` discovers modules available via the service loader mechanism on the classpath. This is convenient when the application has many modules, though explicit registration makes configuration easier to read and predict in examples or small applications.

### 3.4. Using with Spring Boot

In a Spring Boot application, Jackson modules present on the classpath are normally integrated into the framework-configured mapper. However, verify your Spring Boot version and how the project customizes `ObjectMapper`.

Prefer injecting the Spring-managed mapper:

```java
@Service
public class UserJsonService {

    private final ObjectMapper mapper;

    public UserJsonService(ObjectMapper mapper) {
        this.mapper = mapper;
    }
}
```

Do not instantiate a separate `new ObjectMapper()` inside a service and expect it to share the same modules, naming strategies, inclusion rules, and customizers as Spring Boot's HTTP mapper.

If the project has a custom mapper or builder, ensure `Jdk8Module` is registered on the exact mapper used for requests/responses. Write an integration test through the Spring context to confirm actual behavior.

## 4. Serializing Optional to JSON

Once `Jdk8Module` is registered, `Optional` is represented by the value it contains.

### 4.1. Present Optional

```java
public record UserResponse(
    long id,
    String username,
    Optional<String> nickname
) {}

UserResponse user = new UserResponse(
    42L,
    "an",
    Optional.of("Annie")
);

String json = mapper.writeValueAsString(user);
```

The JSON looks like:

```json
{
  "id": 42,
  "username": "an",
  "nickname": "Annie"
}
```

Jackson writes the value inside the `Optional`. It does not produce an object like:

```json
{
  "nickname": {
    "present": true,
    "value": "Annie"
  }
}
```

`Optional` is a Java representation detail; JSON preserves the contract's `string` type.

### 4.2. Optional.empty()

When `Optional` has no value:

```java
UserResponse user = new UserResponse(
    43L,
    "binh",
    Optional.empty()
);

String json = mapper.writeValueAsString(user);
```

Under default settings, `Optional.empty` is normally serialized as JSON `null`:

```json
{
  "id": 43,
  "username": "binh",
  "nickname": null
}
```

If the contract requires omitting properties with no value altogether, configure inclusion. Whether `Optional.empty` is written as `null` or excluded from the object are two different behaviors.

### 4.3. Omitting Optional.empty with NON_ABSENT

Use `JsonInclude.Include.NON_ABSENT` to omit absent values, including `Optional.empty`:

```java
@JsonInclude(JsonInclude.Include.NON_ABSENT)
public record UserResponse(
    long id,
    String username,
    Optional<String> nickname
) {}
```

With `Optional.empty()`, JSON can be written as:

```json
{
  "id": 43,
  "username": "binh"
}
```

It can be applied at the property level:

```java
public record UserResponse(
    long id,
    String username,
    @JsonInclude(JsonInclude.Include.NON_ABSENT)
    Optional<String> nickname
) {}
```

Or configure inclusion at the mapper level if that policy applies to many DTOs:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new Jdk8Module())
    .build();

mapper.setDefaultPropertyInclusion(
    JsonInclude.Value.construct(
        JsonInclude.Include.NON_ABSENT,
        JsonInclude.Include.ALWAYS
    )
);
```

Consider the scope of configuration. Global inclusion affects many other property types, so property/DTO-level annotations may be more suitable when the contract only requires omitting certain `Optional` fields.

### 4.4. How does NON_NULL differ from NON_ABSENT?

| Inclusion | Behavior with Optional.empty | Behavior with Java null |
| --- | --- | --- |
| `ALWAYS` | Emits property; `Optional` serializer typically writes JSON `null` | Writes `null` |
| `NON_NULL` | The `Optional` object is not Java `null` so it is usually still evaluated for writing; result is usually JSON `null` | Omits property |
| `NON_ABSENT` | Omits `Optional.empty` property | Omits `null` property |
| `NON_EMPTY` | Can omit values considered empty by the serializer | Omits `null` property |

For the specific goal of not emitting `Optional.empty`, `NON_ABSENT` expresses the intent more accurately than `NON_NULL`.

Do not rely on `Optional` being a non-null object to infer that JSON will always contain a string. The module's serializer treats `Optional.empty` as an absent value and can write `null` or omit it depending on inclusion.

## 5. Deserializing JSON into Optional

With `Jdk8Module`, Jackson can read the inner JSON value into the corresponding `Optional` type.

### 5.1. JSON with a value

Example:

```json
{
  "id": 42,
  "username": "an",
  "nickname": "Annie"
}
```

Deserialize:

```java
UserResponse user = mapper.readValue(json, UserResponse.class);

String nickname = user.nickname().orElse("No nickname");
```

The string property is mapped to `Optional.of("Annie")`.

### 5.2. JSON with explicit null

Payload:

```json
{
  "id": 43,
  "username": "binh",
  "nickname": null
}
```

With `Jdk8Module`, a `null` value for an `Optional` property is typically represented as `Optional.empty`, according to the module and mapper's null handling.

```java
if (user.nickname().isEmpty()) {
    // No nickname available.
}
```

This means ordinary `Optional` does not retain whether the property appeared explicitly with `null` or did not appear at all. If business logic needs to distinguish those two states, presence information must be kept at another layer.

### 5.3. JSON missing the property

Payload:

```json
{
  "id": 44,
  "username": "chi"
}
```

With a mutable JavaBean, when a property does not appear, Jackson normally does not invoke the corresponding setter. The final value can therefore be the field's initializer, or `null` if uninitialized.

With constructor-based DTOs or records, missing property values are handled by Jackson's creator parameter mechanism and absent/null configuration. Do not assume every DTO type automatically receives `Optional.empty` when a field is absent. Initialize a default explicitly or test with your exact DTO type and Jackson version.

Example of a JavaBean with an explicit default:

```java
public class UserRequest {
    private Optional<String> nickname = Optional.empty();

    public Optional<String> getNickname() {
        return nickname;
    }

    public void setNickname(Optional<String> nickname) {
        this.nickname = nickname;
    }
}
```

If the field is absent and the setter is not called, the field retains the initialized `Optional.empty()`.

### 5.4. Enabling reading absent as null

`Jdk8Module` has an option related to how absent values are handled during deserialization, depending on the module version. Some versions provide `configureReadAbsentAsNull` to request that absent values be handled as `null` rather than the default absent value.

Example with a module API supporting this option:

```java
Jdk8Module module = new Jdk8Module()
    .configureReadAbsentAsNull(true);

ObjectMapper mapper = new ObjectMapper()
    .registerModule(module);
```

Check the Javadoc for the exact Jackson version you are using before enabling this option, as it affects the meaning of missing properties. For patch DTOs, turning absent into `null` can destroy the ability to distinguish "field not sent" from "sent `null`".

## 6. Optional and the Three States of a Property

This is critical when designing update APIs.

Suppose an endpoint updates `nickname`:

- Client sends `{"nickname":"Annie"}`: set `nickname` to `Annie`.
- Client sends `{"nickname":null}`: clear `nickname`.
- Client omits the `nickname` property altogether: keep the current `nickname`.

A plain `Optional<String>` only represents two states:

- Has value: `Optional.of("Annie")`.
- Has no value: `Optional.empty()`.

It does not separately store JSON property presence. Explicit `null` and missing can both become `Optional.empty` depending on deserialization. Therefore, do not use `Optional` alone when patch logic requires three states.

### 6.1. Checking presence with JsonNode

You can read the request into a tree first:

```java
JsonNode root = mapper.readTree(json);

if (!root.has("nickname")) {
    // nickname not sent: keep unchanged.
} else if (root.get("nickname").isNull()) {
    // null sent: clear nickname.
} else {
    String nickname = root.get("nickname").asText();
    // Assign new nickname.
}
```

`has("nickname")` checks whether the property appears. If the property exists with JSON `null`, `has` still returns `true`; check `isNull()` next to distinguish.

This can be encapsulated into a helper to avoid repeating logic across endpoints.

### 6.2. Using a three-state representation type

For complex patch APIs, you can create a dedicated type representing:

```java
public sealed interface FieldUpdate<T> {

    record Unspecified<T>() implements FieldUpdate<T> {}

    record Clear<T>() implements FieldUpdate<T> {}

    record SetValue<T>(T value) implements FieldUpdate<T> {}
}
```

Meaning:

| State | Action |
| --- | --- |
| `Unspecified` | Keep current value |
| `Clear` | Clear value |
| `SetValue(value)` | Set new value |

Jackson does not automatically know the convention of this custom type without an appropriate deserializer or conversion layer. You can write a custom deserializer, use `JsonNode` to convert at the service boundary, or use a nullable wrapper library with a corresponding Jackson module.

The key point is that the Java model must preserve presence information if business logic requires it.

### 6.3. Comparing Optional, nullable, and JsonNode

| Model | Has value | Explicit null | Explicit missing |
| --- | --- | --- | --- |
| Nullable Java type such as `String` | Yes | Can be Java `null` | Not automatically distinguished after normal mapping |
| `Optional<T>` | Yes | Usually merged into empty during deserialization | Not automatically distinguished from empty/null |
| `JsonNode` | Has value node | Has `NullNode` | Can identify `MissingNode`/absent property |
| Custom `FieldUpdate<T>` type | Yes | Can represent `Clear` separately | Can represent `Unspecified` separately |

Choose a model matching the API semantics. `Optional` fits when you only need value presence/absence. `JsonNode` or a three-state wrapper fits when presence is business information.

## 7. Nesting Optional with Generics and Collections

`Optional` can appear inside complex generic types. `Jdk8Module` provides serializers/deserializers for `Optional`; Jackson Databind continues processing the inner nested types according to their declared types.

### 7.1. Optional containing an object

```java
public record UserSummary(
    long id,
    String username
) {}

public record SearchResult(
    Optional<UserSummary> featuredUser
) {}
```

JSON when the object is present:

```json
{
  "featuredUser": {
    "id": 42,
    "username": "an"
  }
}
```

Jackson reads the object into `UserSummary` and wraps it in `Optional`.

### 7.2. Optional containing a List

```java
public record SearchResult(
    Optional<List<UserSummary>> users
) {}
```

Value with data:

```json
{
  "users": [
    {"id": 42, "username": "an"},
    {"id": 43, "username": "binh"}
  ]
}
```

`Optional<List<UserSummary>>` distinguishes a present list from an `Optional` with no list. However, when the list is empty, it is still a present value: `Optional.of(List.of())`. It differs from `Optional.empty()`.

| Java value | Meaning |
| --- | --- |
| `Optional.empty()` | No list |
| `Optional.of(List.of())` | List present, but list is empty |
| `Optional.of(List.of(user))` | List present with elements |

### 7.3. List containing Optional

You can also declare:

```java
List<Optional<String>> aliases;
```

This type expresses that each position may or may not have a value. However, JSON arrays can hold `null` directly, and modeling this way often complicates code. Use it only when each element genuinely has its own presence semantics.

### 7.4. Primitive Optionals

The JDK 8 module supports the types:

- `OptionalInt`
- `OptionalLong`
- `OptionalDouble`

Example:

```java
public record Metrics(
    OptionalInt retryCount,
    OptionalLong elapsedMillis,
    OptionalDouble confidence
) {}
```

These types avoid boxing to `Optional<Integer>`, `Optional<Long>`, or `Optional<Double>` in Java APIs. When using with Jackson, you still must register `Jdk8Module` and verify the JSON shape in tests.

Do not use `OptionalDouble` for financial data requiring decimal accuracy; use `Optional<BigDecimal>` if precision must be preserved.

## 8. Controlling Inclusion for Optional

Inclusion rules determine which properties are written to JSON. With `Optional`, you must understand the difference among `Optional.empty`, Java `null`, and a present `Optional`.

### 8.1. Property-level inclusion

```java
public record UserResponse(
    long id,
    @JsonInclude(JsonInclude.Include.NON_ABSENT)
    Optional<String> nickname
) {}
```

When `nickname` is `Optional.empty`, the property is omitted from JSON. When `nickname` has a value, the property is written. When the Java component is `null` rather than an `Optional`, `NON_ABSENT` also omits that value.

### 8.2. Inclusion for inner content

`JsonInclude` also has the `content` attribute to control inclusion of container/map content. With `Optional`, specific behavior depends on the serializer/module and version. If you need to control a complex rule, test the JSON output rather than inferring solely from inclusion names.

### 8.3. Avoiding null Optional references

A field declared as `Optional` whose reference itself is Java `null` defeats the goal of expressing presence clearly with `Optional`:

```java
Optional<String> nickname = null; // Avoid
```

Maintain the invariant that an `Optional` reference is always an `Optional` object, either empty or holding a value:

```java
Optional<String> nickname = Optional.empty();
```

With constructors/records, ensure callers do not pass Java `null` into an `Optional` component if the contract requires `Optional.empty`. You can check in a compact constructor:

```java
public record UserResponse(
    long id,
    Optional<String> nickname
) {
    public UserResponse {
        nickname = Objects.requireNonNull(nickname);
    }
}
```

If you want to normalize Java `null` to empty, you can use `Optional.ofNullable` at the DTO creation boundary, but do not silently alter data if `null` carries a distinct meaning.

## 9. Common Errors When Using Optional with Jackson

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Jackson serializes `Optional` as an object or throws an error | `Jdk8Module` not registered or the mapper in use lacks the module | Add `jackson-datatype-jdk8` and register the module on the right mapper |
| `Optional.empty` appears as `null` even though field should be omitted | Inclusion is `ALWAYS` or unsuitable rule | Use `NON_ABSENT` on the property/type |
| Used `NON_NULL` yet `Optional.empty` is still written | `Optional.empty` is an `Optional` object, not Java `null` | Use `NON_ABSENT` |
| Field absent yet `Optional` component differs from expectations | Creator/record/mutable bean handles absent differently | Check constructors, initializers, and module version |
| Cannot distinguish explicit `null` from missing | `Optional` merges non-value states | Use `JsonNode` or a three-state wrapper |
| Spring Boot endpoint differs from test mapper | Two mappers have different modules/configurations | Test using the actual mapper bean and HTTP converter |
| `Optional` has a value yet JSON has the wrong type | Generic type or inner DTO mismatch | Check type signature and JSON payload |
| Java `Optional` field is `null` | Code initialized/passed `null` instead of `Optional.empty` | Enforce invariant in constructor/factory |

When debugging, check in order:

1. Has the actual mapper registered `Jdk8Module`?
2. Does the runtime classpath have the right artifact/version?
3. Is the property being serialized or deserialized?
4. Does the JSON send a value, `null`, or omit the property?
5. Is the inclusion rule `NON_ABSENT`?
6. Is the DTO a mutable bean, constructor-based class, or record?
7. Does business logic need to distinguish missing from explicit `null`?

## 10. Testing Optional with Jackson

A test should confirm that the module unwraps `Optional` and round-trips properly.

### 10.1. Testing present Optional

```java
class OptionalMappingTest {

    private final ObjectMapper mapper = new ObjectMapper()
        .registerModule(new Jdk8Module());

    @Test
    void serializesPresentOptionalAsItsValue() throws Exception {
        UserResponse user = new UserResponse(
            42L,
            "an",
            Optional.of("Annie")
        );

        String json = mapper.writeValueAsString(user);

        assertTrue(json.contains("\"nickname\":\"Annie\""));
    }
}
```

### 10.2. Testing default Optional.empty

```java
@Test
void serializesEmptyOptionalAsJsonNullByDefault() throws Exception {
    UserResponse user = new UserResponse(
        43L,
        "binh",
        Optional.empty()
    );

    String json = mapper.writeValueAsString(user);

    JsonNode root = mapper.readTree(json);
    assertTrue(root.has("nickname"));
    assertTrue(root.get("nickname").isNull());
}
```

This test illustrates default behavior when `NON_ABSENT` is not applied. If the DTO has an inclusion annotation, the result must be verified against that annotation.

### 10.3. Testing NON_ABSENT

```java
@JsonInclude(JsonInclude.Include.NON_ABSENT)
public record CompactUserResponse(
    long id,
    Optional<String> nickname
) {}

@Test
void omitsEmptyOptionalWithNonAbsent() throws Exception {
    CompactUserResponse user = new CompactUserResponse(
        43L,
        Optional.empty()
    );

    String json = mapper.writeValueAsString(user);
    JsonNode root = mapper.readTree(json);

    assertFalse(root.has("nickname"));
}
```

### 10.4. Testing deserializing values and null

```java
@Test
void readsPresentOptional() throws Exception {
    UserResponse user = mapper.readValue(
        """
        {"id": 42, "username": "an", "nickname": "Annie"}
        """,
        UserResponse.class
    );

    assertEquals(Optional.of("Annie"), user.nickname());
}

@Test
void readsExplicitNullAsEmptyOptional() throws Exception {
    UserResponse user = mapper.readValue(
        """
        {"id": 43, "username": "binh", "nickname": null}
        """,
        UserResponse.class
    );

    assertTrue(user.nickname().isEmpty());
}
```

Add separate tests for missing properties on the exact DTO kind used by the application. Between records, JavaBeans with initializers, and ordinary constructors, absent behavior can differ; tests should reflect actual configuration rather than general assumptions.

## 11. Designing Update APIs with Optional

For a creation endpoint, an `Optional` can fit to represent an optional field:

```java
public record CreateProfileRequest(
    String username,
    Optional<String> nickname
) {}
```

However, for a patch endpoint, clearly determine whether missing and `null` have different behaviors.

An example contract table:

| Request JSON | Action |
| --- | --- |
| `{}` | Do not change nickname |
| `{"nickname": null}` | Clear nickname |
| `{"nickname": "Annie"}` | Set nickname to `Annie` |

If you only deserialize into `Optional`, the first two cases can both become empty. Therefore, read `JsonNode` or use a wrapper with explicit presence state before updating the entity.

Do not let the service infer patch intent from a single `Optional.empty` if the API needs three states. That easily leads to accidentally deleting data or failing to apply changes the client requested.

## 12. Comprehensive Practice Exercise

Build a user profile API with an optional `nickname` field:

1. Declare the `jackson-datatype-jdk8` dependency per your project's build tool.
2. Register `Jdk8Module` in a standalone Java mapper.
3. Create a `UserResponse` record with an `Optional<String> nickname` component.
4. Serialize `Optional.of("Annie")` and observe the JSON string.
5. Serialize `Optional.empty` and observe the default JSON `null`.
6. Add `@JsonInclude(NON_ABSENT)` and confirm the property is omitted from output.
7. Deserialize JSON with a string `nickname` and verify `Optional.of`.
8. Deserialize JSON with a `null` `nickname` and verify `Optional.empty`.
9. Test a payload without `nickname` on a record and a JavaBean with an initializer; record the behavior on your actual Jackson version.
10. Write a Spring Boot test using the real mapper bean to confirm the module is registered.
11. Design a `PATCH` payload that must distinguish missing, `null`, and a concrete value; use `JsonNode` or a three-state wrapper.
12. Check validation to ensure a required field is not treated as valid merely because it is wrapped in `Optional`.

The exercise is complete when you can explain how `Optional` is represented in JSON, which module handles the mapping, how inclusion affects output, and when `Optional` is insufficient to preserve payload semantics.

## 13. Key Principles to Remember

- `Optional` represents presence or absence of a value in Java; JSON has no dedicated `Optional` type.
- Jackson 2.x uses the `jackson-datatype-jdk8` artifact and `Jdk8Module` to support `Optional`.
- Register the module on the exact `ObjectMapper` the application actually uses.
- A valued `Optional` is usually serialized as its inner value; `Optional.empty` defaults to JSON `null`.
- Use `JsonInclude.Include.NON_ABSENT` when you want to omit `Optional.empty` from output.
- `NON_NULL` and `NON_ABSENT` have different meanings; `Optional.empty` is not Java `null`.
- Missing JSON properties differ from explicit `null`, yet plain `Optional` does not preserve these two states separately after mapping.
- For `PATCH` requiring three states, use `JsonNode` or a presence-aware wrapper.
- Test absent properties separately for records, constructor-based DTOs, and JavaBeans with initializers.
- `Optional` does not replace validation and should not be used to hide undefined null/missing rules.

When representing optional properties, first clarify whether the contract needs presence/absence of a value or needs to distinguish missing from `null`. Then configure `Jdk8Module`, inclusion rules, and an appropriate DTO type, and confirm the behavior with tests on the actual mapper.
