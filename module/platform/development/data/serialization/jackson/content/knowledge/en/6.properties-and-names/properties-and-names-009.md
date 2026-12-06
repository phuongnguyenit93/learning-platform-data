# Ignoring Properties with JsonIgnore and JsonIgnoreProperties

When Jackson maps a Java object to JSON or reads JSON into a Java object, it looks for eligible properties according to recognition rules for fields, getters, setters, constructors, and record components. In some data contracts, the application needs to exclude certain properties from mapping. For example: omitting `passwordHash` from responses, refusing a field sent by clients, or ignoring a new field just added by an external system.

Jackson provides two commonly used annotations for this:

- **`@JsonIgnore`**: marks a specific property to be ignored.
- **`@JsonIgnoreProperties`**: declares a list of properties to ignore or a rule to ignore unrecognized properties on a type.

Both annotations have related goals, yet differ in scope and configuration. Choosing the right annotation keeps the JSON contract clear, prevents accidental data leaks, and prevents the application from rejecting payloads merely due to extension fields.

## 1. How does Jackson recognize properties?

Before ignoring a property, you need to understand that Jackson views Java data in terms of **logical properties**. A property can be recognized through:

- Fields, including non-public fields if annotations and visibility allow.
- Getters, such as `getUsername()`.
- Setters, such as `setUsername(...)`.
- Constructor parameters or factory methods recognized by Jackson.
- Record components and their corresponding accessors.

Example of a JavaBean:

```java
public class UserDto {
    private long id;
    private String username;
    private String passwordHash;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getPasswordHash() {
        return passwordHash;
    }

    public void setPasswordHash(String passwordHash) {
        this.passwordHash = passwordHash;
    }
}
```

Jackson normally treats `passwordHash` as one logical property even though it appears as a field, getter, and setter. When an annotation is placed on one member of the property, Jackson can merge metadata from the remaining members under introspection rules.

Therefore, when ignoring a property, think of the entire logical property rather than just a single field line. Placing an annotation in the wrong place or declaring conflicting annotations on getter/setter/field can yield confusing results.

## 2. Ignoring a property with @JsonIgnore

`@JsonIgnore` is the simplest annotation when you want to exclude one property from Jackson mapping.

Example:

```java
public class UserDto {
    private long id;
    private String username;

    @JsonIgnore
    private String passwordHash;

    // Constructors, getters and setters...
}
```

When serializing a `UserDto`, the `passwordHash` property is not written to JSON. When deserializing, Jackson also ignores this property under the annotation's default behavior.

### 2.1. Ignoring during serialization

Suppose the object contains data:

```java
UserDto user = new UserDto();
user.setId(10L);
user.setUsername("an");
user.setPasswordHash("hashed-secret");

String json = mapper.writeValueAsString(user);
```

The emitted JSON looks like:

```json
{
  "id": 10,
  "username": "an"
}
```

`passwordHash` still exists in the Java object, but does not appear in the JSON produced by Jackson.

This is useful for internal data that should not be sent in responses, such as password hashes, admin notes, or private implementation details.

### 2.2. Ignoring during deserialization

`@JsonIgnore` also makes Jackson ignore the corresponding property when reading JSON:

```json
{
  "id": 10,
  "username": "an",
  "passwordHash": "attacker-supplied-value"
}
```

If `passwordHash` is annotated with `@JsonIgnore`, the client-supplied value is not assigned to that property via Jackson. For a normally instantiated JavaBean, the property retains its initial value.

This can prevent clients from directly setting an internal field through request binding. However, do not treat annotations as a general authorization or validation mechanism. Business logic must still validate data and user permissions.

### 2.3. Placing @JsonIgnore on field, getter, or accessor

The annotation can be placed on a member that Jackson recognizes:

```java
public class AccountDto {
    private String username;
    private String secret;

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    @JsonIgnore
    public String getSecret() {
        return secret;
    }

    public void setSecret(String secret) {
        this.secret = secret;
    }
}
```

Here, the getter `getSecret()` is part of the `secret` property. When Jackson merges property metadata, `secret` is treated as an ignored property. Do not assume the remaining setter will automatically cause the property to be deserialized; `@JsonIgnore` normally ignores the property in both directions.

To keep code readable and avoid scattered annotations, place annotations consistently according to project conventions. When a property has a field, getter, and setter, test both serialization and deserialization.

### 2.4. Using with records

Records can also declare the annotation on a component:

```java
public record UserResponse(
    long id,
    String username,
    @JsonIgnore String passwordHash
) {}
```

When serializing, Jackson skips the `passwordHash` component. When deserializing, the JSON property of the same name is also ignored under ignore rules. Because a record is instantiated via its canonical constructor, the ignored component does not receive a value from that JSON property; the exact outcome also depends on the component type and features handling missing/null values.

If a component is required data to construct a valid record, do not ignore it casually. Clarify whether that data genuinely belongs in the JSON contract.

## 3. Ignoring multiple properties with @JsonIgnoreProperties

When you need to ignore a list of properties on a type, use `@JsonIgnoreProperties`.

Example:

```java
@JsonIgnoreProperties({
    "passwordHash",
    "internalNote",
    "legacyCode"
})
public class UserResponse {
    private long id;
    private String username;
    private String passwordHash;
    private String internalNote;
    private String legacyCode;

    // Getters and setters...
}
```

The names in the `value` list are the property names Jackson recognizes, typically the JSON names after applying naming strategies and related annotations. When serializing, these properties are not written. When deserializing, they are ignored.

Equivalent explicit declaration form:

```java
@JsonIgnoreProperties(
    value = {"passwordHash", "internalNote", "legacyCode"}
)
public class UserResponse {
    // ...
}
```

Use `@JsonIgnoreProperties` when a type has a group of properties that must always be excluded from JSON. For just a single property, `@JsonIgnore` is usually easier to read.

### 3.1. Ignoring known properties that should not appear

Suppose an internal response contains extra details:

```java
@JsonIgnoreProperties({"passwordHash", "adminComment"})
public class AccountResponse {
    private long id;
    private String username;
    private String passwordHash;
    private String adminComment;

    // Getters and setters...
}
```

When writing JSON, clients receive only the properties permitted by the remaining configuration. When reading JSON, the two listed properties are likewise not assigned by Jackson from the input.

This is a type-level rule. All mapping operations on that type are affected by the annotation, unless other settings or mix-ins adjust the metadata.

### 3.2. Ignoring unrecognized properties with ignoreUnknown

Another requirement is reading payloads from an external system. That system may add new fields that the current application does not yet use.

Example payload:

```json
{
  "eventId": "evt-100",
  "eventType": "USER_CREATED",
  "source": "identity-service",
  "traceContext": {
    "traceId": "abc-123"
  }
}
```

The application only needs `eventId` and `eventType`:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public class IncomingEvent {
    private String eventId;
    private String eventType;

    // Getters and setters...
}
```

With `ignoreUnknown = true`, Jackson ignores properties absent from the Java model when deserializing `IncomingEvent`. The example above can be read even though the DTO does not declare `source` and `traceContext`.

This is useful for integrations requiring forward compatibility: producers add new fields while older consumers continue reading the parts of the data they understand.

`ignoreUnknown = true` does not mean ignoring all properties. Known properties are still mapped normally; only unrecognized property names are skipped during reading.

It also cannot fix malformed JSON syntax, turn an object into an array, skip type errors on a known property, or replace business validation.

### 3.3. Combining an ignore list and ignoreUnknown

Both goals can be declared together:

```java
@JsonIgnoreProperties(
    value = {"internalToken", "debugInfo"},
    ignoreUnknown = true
)
public class PartnerEvent {
    private String id;
    private String eventType;

    // Getters and setters...
}
```

Meaning:

- `internalToken` and `debugInfo` are known properties explicitly requested to be ignored.
- Other properties that the class does not recognize are also ignored during deserialization.
- Remaining known properties continue to be read/written under normal mapping rules.

Think carefully before enabling `ignoreUnknown`. For an internal API with a strict schema, rejecting unknown fields can help catch producers sending wrong names or breaking contracts. For consumers that must tolerate extension fields from external sources, ignoring unknown properties can be more appropriate.

## 4. Controlling read and write directions separately

By default, properties listed in `@JsonIgnore` or `@JsonIgnoreProperties`'s `value` are ignored in both directions. However, some APIs need one-way behavior.

`@JsonIgnoreProperties` provides two options:

- `allowGetters = true`: allows getters of the listed properties to participate in serialization; those properties remain ignored during deserialization.
- `allowSetters = true`: allows setters of the listed properties to participate in deserialization; those properties remain ignored during serialization.

Reference table:

| Configuration | Serialize Java → JSON | Deserialize JSON → Java |
| --- | --- | --- |
| `value = {"secret"}` | Ignores `secret` | Ignores `secret` |
| `value = {"secret"}, allowGetters = true` | Allows writing `secret` via getter | Ignores `secret` |
| `value = {"secret"}, allowSetters = true` | Ignores `secret` | Allows assigning `secret` via setter |
| `ignoreUnknown = true` | Does not govern writing known properties | Ignores unrecognized property names |

### 4.1. allowGetters: read-out to JSON only

One scenario is when the server wants to return a property yet does not want to accept values sent by the client:

```java
@JsonIgnoreProperties(
    value = {"status"},
    allowGetters = true
)
public class AccountResponse {
    private long id;
    private String status;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

With the configuration above:

- When serializing, the getter `getStatus()` is allowed to supply the value to JSON.
- When deserializing, `status` remains ignored; input cannot assign this property via Jackson.

This expresses a server-supplied property. However, if this is an API response, a separate response DTO usually expresses intent more clearly.

### 4.2. allowSetters: accept from JSON only

Another scenario is when the application receives a value from the client yet does not want to send that value back in responses:

```java
@JsonIgnoreProperties(
    value = {"password"},
    allowSetters = true
)
public class RegistrationRequest {
    private String username;
    private String password;

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getPassword() {
        return password;
    }

    public void setPassword(String password) {
        this.password = password;
    }
}
```

With this configuration, `password` is accepted during deserialization via the setter, yet is not serialized to JSON via the getter.

For cases needing only one-way control, `@JsonProperty(access = JsonProperty.Access.WRITE_ONLY)` or `READ_ONLY` usually expresses the property's access semantics more directly. Pick a consistent convention in the project and test both directions.

### 4.3. Distinguishing from @JsonIgnore

Do not place `@JsonIgnore` on a property and expect `allowGetters` or `allowSetters` from another annotation to always restore one mapping direction. Annotations on the same logical property can interact according to Jackson's metadata merging rules.

If read-only or write-only is needed, prefer explicit configuration on the property itself, such as `@JsonProperty(access = ...)`, or use `@JsonIgnoreProperties` with the property list and corresponding option. Then write tests to confirm actual behavior.

## 5. Comparing the two annotations

| Criterion | `@JsonIgnore` | `@JsonIgnoreProperties` |
| --- | --- | --- |
| Typical scope | One specific property | One or more properties on a type |
| List declaration | No | Has `value` |
| Ignoring unknown properties | Not the purpose of this annotation | Has `ignoreUnknown = true` |
| Controlling getters/setters by list | No corresponding attribute | Has `allowGetters`, `allowSetters` |
| Common placement | Field, getter, setter, record component | Class/type, property, or mix-in depending on purpose |
| Suitable use case | One sensitive or internal value | A group of properties or extensible payloads |

Quick selection rules:

- One property always ignored: use `@JsonIgnore`.
- Multiple known properties to ignore: use `@JsonIgnoreProperties(value = {...})`.
- Consumer needs to ignore new unknown fields: use `@JsonIgnoreProperties(ignoreUnknown = true)` on the appropriate type.
- Need read-only or write-only: consider `allowGetters`, `allowSetters`, or `@JsonProperty(access = ...)`.

Do not attach `ignoreUnknown = true` to every DTO just to make current tests pass. Unknown fields can be a sign that a client sent a misspelled property name or a producer unexpectedly changed the contract.

## 6. Ignoring properties on third-party classes using Mix-ins

Sometimes you cannot modify the source class—for example, a class from a library or a generated model. Jackson Mix-ins let you supply annotations externally.

Suppose a library class is:

```java
public class ExternalAccount {
    public String getUsername() {
        // ...
        return "an";
    }

    public String getApiSecret() {
        // ...
        return "secret";
    }
}
```

Create a Mix-in with the matching method and mark the property to ignore:

```java
abstract class ExternalAccountMixin {

    @JsonIgnore
    abstract String getApiSecret();
}
```

Register the Mix-in with the mapper:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(ExternalAccount.class, ExternalAccountMixin.class);
```

Jackson applies annotations from the Mix-in when introspecting `ExternalAccount`, even though the source class is untouched. This is a useful way to customize serialization of external types.

A Mix-in must match the target member accurately: method name, return type, and parameter signature. Test the mapper that has the Mix-in registered; a Mix-in applies only to the mapper configured with it, and does not automatically affect every `ObjectMapper` in the application.

If using Spring Boot, register the Mix-in on the mapper bean via the appropriate configuration mechanism rather than creating a new mapper in one spot and expecting the HTTP mapper to pick it up.

## 7. Impact on input data and security

Ignoring properties helps control payloads, but you must understand its limits:

### 7.1. Preventing exposure of sensitive data

`@JsonIgnore` or `@JsonIgnoreProperties` can stop Jackson from writing a property into serialized JSON. However, data can still appear elsewhere, such as:

- Logs written by the application itself.
- Exception messages or debug output.
- Other DTOs or other endpoints.
- Manual mapping into a Map.
- Serialization by another library.
- Databases, message queues, or separate event payloads.

Therefore, for sensitive data such as passwords, access tokens, secret keys, or private information, design response DTOs containing only fields permitted to be public. Ignore annotations are an additional layer of control, not a system-wide security policy.

### 7.2. Preventing clients from assigning internal fields

If a request DTO contains server-managed fields like `role`, `isAdmin`, `balance`, or `status`, ignoring the property can prevent Jackson from binding values from input. Even safer, however, is not including those fields in the request DTO in the first place.

Example:

```java
public record CreateUserRequest(
    String username,
    String email
) {}
```

The server determines the default role, status, and administrative fields itself. This approach reduces the risk of mass assignment and makes the API contract easier to understand.

### 7.3. ignoreUnknown is not validation

When `ignoreUnknown = true` is enabled, a payload can contain extra fields that the application skips. This does not prove the payload is valid in terms of business rules. Known fields still need checks:

- Is it required?
- Can it be null?
- Is it the right type?
- Is it within the allowed range of values?
- Does the sender have permission to supply that value?

Jackson handles parsing and binding; validation and authorization belong to subsequent processing layers.

## 8. Key distinctions to make

### 8.1. Ignored properties vs. unknown properties

These two concepts are not the same:

| Concept | Example | Handling |
| --- | --- | --- |
| Ignored property | DTO has `passwordHash`, marked as ignored | Jackson knows the property and skips it per the annotation |
| Unknown property | JSON has `futureField`, DTO has no matching property | Can fail or be ignored depending on configuration/`ignoreUnknown` |
| Missing property | DTO has `username`, JSON omits the field | Jackson treats it as a property with no input value; result depends on type and configuration |
| Explicit null | JSON has `"username": null` | Jackson recognizes the property and the null value; handled per type/configuration |

In particular, `@JsonIgnoreProperties(value = {"passwordHash"})` and `@JsonIgnoreProperties(ignoreUnknown = true)` address two different situations. They can be combined, but should not be used interchangeably.

### 8.2. Ignoring a property vs. ignoring an entire type

`@JsonIgnore` and `@JsonIgnoreProperties` control properties. They do not mean ignoring an entire class or all nested objects of that type.

If an entire type needs to be ignored completely, Jackson provides another mechanism such as `@JsonIgnoreType`. That is a separate annotation and should not be confused with the focus of this lesson.

### 8.3. Ignoring a property vs. ignoring parse errors

Invalid JSON can still fail before Jackson determines which properties to ignore. For example:

```json
{
  "username": "an",
  "passwordHash":
}
```

The payload above has invalid syntax because the value after the colon is missing. Even though `passwordHash` is ignored, the parser still cannot read a valid JSON document.

Similarly, if a known property has an incompatible type, `ignoreUnknown = true` does not automatically skip that error. It only handles unrecognized properties.

## 9. Testing annotation behavior

Do not just check that JSON output lacks a field. Test deserialization, unknown properties, and one-way configurations as well.

### 9.1. Testing @JsonIgnore in both directions

For a DTO with `passwordHash` annotated with `@JsonIgnore`:

```java
@Test
void ignoredPropertyIsNotWritten() throws Exception {
    UserDto user = new UserDto();
    user.setId(10L);
    user.setUsername("an");
    user.setPasswordHash("hash-value");

    String json = mapper.writeValueAsString(user);

    assertFalse(json.contains("passwordHash"));
    assertFalse(json.contains("hash-value"));
}
```

Testing the read direction:

```java
@Test
void ignoredPropertyIsNotRead() throws Exception {
    String json = """
        {
          "id": 10,
          "username": "an",
          "passwordHash": "client-value"
        }
        """;

    UserDto user = mapper.readValue(json, UserDto.class);

    assertEquals(10L, user.getId());
    assertEquals("an", user.getUsername());
    assertNull(user.getPasswordHash());
}
```

This test confirms the property is not assigned through Jackson. If the object has a constructor or non-null initial value, assert the intended default state per the class design.

### 9.2. Testing ignoring unknown properties

For a class annotated with `@JsonIgnoreProperties(ignoreUnknown = true)`:

```java
@Test
void ignoresUnknownProperties() throws Exception {
    String json = """
        {
          "eventId": "evt-100",
          "eventType": "USER_CREATED",
          "newFieldFromProducer": "future-value"
        }
        """;

    IncomingEvent event = mapper.readValue(json, IncomingEvent.class);

    assertEquals("evt-100", event.getEventId());
    assertEquals("USER_CREATED", event.getEventType());
}
```

To verify the contrast, create a DTO without `ignoreUnknown` and use a mapper with `FAIL_ON_UNKNOWN_PROPERTIES` enabled. When the payload includes an unknown field, Jackson throws the corresponding error. Configure the test explicitly so results do not depend on framework defaults.

### 9.3. Testing getter/setter direction

With `allowGetters` or `allowSetters`, test both directions independently:

- Serialize an object that has a property value and verify JSON includes or excludes the field as intended.
- Deserialize JSON containing that field and verify the Java property is or is not assigned.

Do not infer behavior from the option names alone; a small test verifies the configuration running on your actual Jackson version.

## 10. Notes when using in Spring Boot

Spring Boot typically configures `ObjectMapper` and `MappingJackson2HttpMessageConverter` for JSON requests/responses. Annotations on DTOs apply when the converter uses that mapper.

Some notes:

1. Use separate request and response DTOs when the two directions have different field policies.
2. Check the actual mapper bean if the project has customizers, mix-ins, or custom modules.
3. Do not instantiate a fresh `ObjectMapper` in a test and assume HTTP endpoints share the exact same behavior.
4. Test requests with ignored fields and ensure responses do not contain sensitive fields.
5. Check `Content-Type` and the actual body when endpoints return scalars or collections.
6. For partner payloads, decide explicitly whether to enable `ignoreUnknown` per DTO.

For example, a request might need to receive `password` for registration, whereas the response must never return the password. Use separate DTOs for the two purposes:

```java
public record RegisterUserRequest(
    String username,
    String password
) {}

public record UserResponse(
    long id,
    String username
) {}
```

This approach is clearer than sharing one class and trying to control multiple directions with complex ignore annotations.

## 11. Common errors and troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Field still appears in JSON | Annotation placed on wrong member, mapper does not use expected metadata, or another setting applies | Inspect logical property, getter/field, and actual mapper |
| Field still gets assigned when reading JSON | Property is not actually ignored or annotations conflict | Write a deserialization test and inspect property metadata |
| ignoreUnknown = true fails to skip error | Known field with wrong type, invalid JSON syntax, or error is not an unknown property | Read exception and error token/path |
| allowGetters enabled but field missing | No matching getter/visibility or property name mismatch | Check getter and property name after naming strategy |
| allowSetters enabled but field not assigned | No matching setter/creator or invalid data type | Check setter, constructor, and payload |
| Unit test passes yet endpoint still leaks field | Test uses a different mapper from Spring's | Test via HTTP with Spring context |
| Property lost after deserializing record | Ignored component or missing input value | Check canonical constructor and component types |

When debugging, identify the exact direction where the issue occurs: serialization or deserialization. Then inspect the logical property name, annotations on field/getter/setter/record component, the active mapper, and relevant feature settings.

## 12. Hands-on exercise

Build two DTOs for an account management feature:

- Request accepts `username`, `password`, and registration details.
- Response returns only `id`, `username`, and `status`.

Steps:

1. Create a JavaBean class with a `passwordHash` property; add `@JsonIgnore` and check the JSON output.
2. Send JSON containing `passwordHash` into that class and confirm Jackson does not assign the value.
3. Create an event class with `@JsonIgnoreProperties(ignoreUnknown = true)` and read a payload with new fields.
4. Create another class with a property list in `value` to ignore internal fields.
5. Try `allowGetters = true` so a property is written to JSON yet not read from input.
6. Try `allowSetters = true` so a property is read from input yet not written to JSON.
7. Register a Mix-in to ignore a getter on a third-party class.
8. Write tests for both serialization and deserialization, including unknown fields and mistyped fields.
9. Create separate request/response DTOs and compare clarity against using one shared DTO.
10. Document which fields clients are allowed to send, which fields the server owns, and which fields are allowed to appear in responses.

The exercise is complete when you can explain accurately which property each annotation affects, in which direction, and within which mapper/type scope.

## 13. Principles to remember

- `@JsonIgnore` ignores one property by default during both serialization and deserialization.
- `@JsonIgnoreProperties(value = {...})` ignores a list of known properties.
- `@JsonIgnoreProperties(ignoreUnknown = true)` allows skipping unrecognized properties during deserialization.
- `allowGetters = true` allows serializing properties in the ignore list.
- `allowSetters = true` allows deserializing properties in the ignore list.
- Ignored properties differ from unknown properties, missing properties, and explicit nulls.
- Ignore annotations do not fix malformed JSON and do not replace validation/authorization.
- Use Mix-ins when you cannot edit the source class.
- Do not treat ignore annotations as a system-wide security policy; prefer DTOs containing only fields permitted to be public.
- Test both directions on the actual `ObjectMapper`, especially when running in Spring Boot.

When deciding to ignore a property, determine which direction it needs to be excluded from, whether it is a known property or an unknown extension field, and then choose the annotation with the narrowest, most testable scope.
