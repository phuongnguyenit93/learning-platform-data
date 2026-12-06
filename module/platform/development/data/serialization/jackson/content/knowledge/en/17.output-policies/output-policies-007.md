# Wrapping or Unwrapping the Root Name According to the Data Contract

In JSON, the root object is usually sent directly:

```json
{
  "id": 42,
  "name": "An"
}
```

Some APIs or integration systems instead require an outer object containing the data type name:

```json
{
  "user": {
    "id": 42,
    "name": "An"
  }
}
```

This outer layer is called a **root wrapper**. Jackson supports wrapping and unwrapping the root level using `SerializationFeature.WRAP_ROOT_VALUE` and `DeserializationFeature.UNWRAP_ROOT_VALUE`. The `@JsonRootName` annotation provides the name for the wrapper layer. These three pieces work together to satisfy the data contract of an API or legacy system.

Remember that the root name and enabling wrapping are two separate concerns: `@JsonRootName` only declares the name; it does not automatically cause JSON to be wrapped. Likewise, declaring the name does not make Jackson unwrap automatically when reading. Producer and consumer must agree on both the structure and corresponding configuration.

## 1. What Is a Root Wrapper?

The root is the outermost JSON value of a document. If the document begins with an object, that object is the root object. A root wrapper is an outermost object with a single property bearing the type name or resource name, with the actual data inside that property.

Example DTO:

```java
public class User {
    private long id;
    private String name;

    public User() {
    }

    public User(long id, String name) {
        this.id = id;
        this.name = name;
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Without root wrapping, the JSON is:

```json
{
  "id": 42,
  "name": "An"
}
```

With root wrapping using the name `user`, the JSON is:

```json
{
  "user": {
    "id": 42,
    "name": "An"
  }
}
```

In the second example:

- `user` is the root wrapper name.
- The inner object is the data of the `User` instance.
- `id` and `name` remain properties of the DTO.
- The wrapper surrounds only the root value; it is not automatically added to every nested object.

Root wrappers may appear in legacy APIs, integration protocols, message formats containing resource names, or contracts that need to distinguish root types. For modern JSON APIs, a direct root object is more common, though Jackson lets you support both.

## 2. @JsonRootName Declares the Root Name

The `@JsonRootName` annotation belongs to package `com.fasterxml.jackson.annotation` in Jackson 2.x. It declares the name used when the root value is wrapped or unwrapped:

```java
import com.fasterxml.jackson.annotation.JsonRootName;

@JsonRootName("user")
public class User {
    private long id;
    private String name;

    // Constructor, getters, and setters
}
```

When serialized with root wrapping enabled, Jackson can produce:

```json
{
  "user": {
    "id": 42,
    "name": "An"
  }
}
```

When deserialized with root unwrapping enabled, Jackson expects a wrapper named `user`.

### 2.1. The Annotation Does Not Enable Wrapping Automatically

Simply adding:

```java
@JsonRootName("user")
public class User {
    // ...
}
```

does not make:

```java
String json = mapper.writeValueAsString(user);
```

automatically generate a root wrapper. If the mapper has not enabled `WRAP_ROOT_VALUE`, the result is still a direct JSON object:

```json
{
  "id": 42,
  "name": "An"
}
```

Similarly, `@JsonRootName` does not automatically make Jackson strip a wrapper when reading. You must enable `UNWRAP_ROOT_VALUE` on the mapper or reader.

### 2.2. Default Name When @JsonRootName Is Absent

If root wrapping is enabled without `@JsonRootName` declared on the class, Jackson can use a default name derived from the root type, typically the simple class name. Do not depend on the inferred name if it is part of an external integration contract: renaming a Java class could change the wrapper name.

When a root name is part of an API contract, declare it explicitly with `@JsonRootName` or set the name on the writer/reader.

### 2.3. Namespace Value

`@JsonRootName` has a `namespace` attribute in addition to `value`. Namespaces are useful for data formats with a namespace concept such as XML. JSON has no namespaces in object property syntax, so do not expect the `namespace` attribute to add an extra component to the JSON root.

Example:

```java
@JsonRootName(value = "user", namespace = "urn:example:users")
public class User {
    // ...
}
```

For JSON root wrapping, the relevant name is `user`. If working with XML, check Jackson XML annotations and configurations such as `@JacksonXmlRootElement`, since XML root element rules have their own characteristics.

## 3. Enabling Root Wrapping During Serialization

In Jackson 2.x, enable `SerializationFeature.WRAP_ROOT_VALUE` to place the root value inside an object whose property is the root name.

### 3.1. Configuring on ObjectMapper

```java
ObjectMapper mapper = new ObjectMapper();

mapper.enable(SerializationFeature.WRAP_ROOT_VALUE);

User user = new User(42L, "An");
String json = mapper.writeValueAsString(user);
```

For a class annotated with `@JsonRootName("user")`, the result is:

```json
{"user":{"id":42,"name":"An"}}
```

To disable the feature:

```java
mapper.disable(SerializationFeature.WRAP_ROOT_VALUE);
```

Jackson writes the object directly, without a wrapper property.

### 3.2. Configuring with JsonMapper.Builder

In Jackson 2.10 and later, you can configure this when building the mapper:

```java
ObjectMapper mapper = JsonMapper.builder()
        .enable(SerializationFeature.WRAP_ROOT_VALUE)
        .build();
```

The builder centralizes serialization policies at initialization time. After configuring the mapper, reuse it instead of toggling features on a shared mapper per request.

### 3.3. Wrapping for a Single Write with ObjectWriter

If most APIs need unwrapped JSON while one legacy endpoint requires a wrapper, you do not have to enable the feature on the shared mapper:

```java
ObjectWriter wrappedWriter = mapper.writer()
        .with(SerializationFeature.WRAP_ROOT_VALUE);

String wrappedJson = wrappedWriter.writeValueAsString(user);
String plainJson = mapper.writeValueAsString(user);
```

`ObjectWriter` keeps write settings isolated to the operation. The original mapper is not modified. This is suitable when only one output flow requires a root wrapper.

You can specify an explicit root name on the writer:

```java
ObjectWriter userWriter = mapper.writer()
        .with(SerializationFeature.WRAP_ROOT_VALUE)
        .withRootName("user");

String json = userWriter.writeValueAsString(user);
```

A name specified on the writer decouples the output contract from the Java class name. When using an explicit root name, keep the same name on the reader side.

## 4. Unwrapping the Root Wrapper During Deserialization

When receiving wrapped JSON, Jackson needs to know that the outermost object is a wrapper rather than a property of the DTO.

### 4.1. Configuring on ObjectMapper

Enable `DeserializationFeature.UNWRAP_ROOT_VALUE`:

```java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.UNWRAP_ROOT_VALUE)
        .build();

User user = mapper.readValue(json, User.class);
```

With JSON:

```json
{
  "user": {
    "id": 42,
    "name": "An"
  }
}
```

Jackson checks the expected wrapper name, removes the outer layer, and deserializes the inner object into `User`.

If the JSON is a direct object while unwrapping is enabled, the data does not match the expected structure and Jackson reports a root name/wrapper error rather than guessing the format.

### 4.2. Configuring with ObjectReader

If only one read flow needs unwrapping:

```java
ObjectReader userReader = mapper.readerFor(User.class)
        .with(DeserializationFeature.UNWRAP_ROOT_VALUE);

User user = userReader.readValue(json);
```

The reader can be reused for multiple payloads of the same type and contract. This is useful when an application integrates with both modern APIs (unwrapped) and legacy APIs (wrapped).

You can specify an explicit root name on the reader:

```java
ObjectReader userReader = mapper.readerFor(User.class)
        .with(DeserializationFeature.UNWRAP_ROOT_VALUE)
        .withRootName("user");
```

If the reader expects the name `user`, a payload with a different wrapper name such as `customer` is rejected. Checking this name helps catch producers sending the wrong contract.

## 5. Enabling Wrap and Unwrap Together

A mapper can enable both features if the application wants round-trip behavior under the same contract:

```java
ObjectMapper mapper = JsonMapper.builder()
        .enable(SerializationFeature.WRAP_ROOT_VALUE)
        .enable(DeserializationFeature.UNWRAP_ROOT_VALUE)
        .build();
```

DTO:

```java
@JsonRootName("user")
public class User {
    private long id;
    private String name;

    public User() {
    }

    public User(long id, String name) {
        this.id = id;
        this.name = name;
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Round-trip:

```java
User original = new User(42L, "An");

String json = mapper.writeValueAsString(original);
User restored = mapper.readValue(json, User.class);
```

Intermediate JSON:

```json
{
  "user": {
    "id": 42,
    "name": "An"
  }
}
```

The two features are functionally independent:

- `WRAP_ROOT_VALUE` affects serialization.
- `UNWRAP_ROOT_VALUE` affects deserialization.

Enabling one feature does not automatically enable the other. If producer and consumer reside in different applications, each side must be configured according to its role.

## 6. Mismatched Wrapper Names Cause Errors

Suppose the class declares:

```java
@JsonRootName("user")
public class User {
    // ...
}
```

The reader expects the `user` wrapper. However, the producer sends:

```json
{
  "customer": {
    "id": 42,
    "name": "An"
  }
}
```

When `UNWRAP_ROOT_VALUE` is enabled, Jackson does not treat `customer` as an automatic alias. The root name does not match the expected name, so deserialization fails.

Check common causes:

- Producer and consumer use different wrapper names.
- `@JsonRootName` was omitted or changed.
- Writer/reader sets `withRootName(...)` differently from the contract.
- Consumer enabled `UNWRAP_ROOT_VALUE` while producer sends a direct object.
- Consumer did not enable unwrapping while producer sends a wrapper.
- A Java class was renamed while the system relied on the default root name.

Do not handle errors by disabling strictness and arbitrarily ignoring wrappers. Identify which payload belongs to which contract and configure the reader accordingly.

## 7. Root Wrapper vs. DTO Envelope

A common source of confusion is the difference between a Jackson-generated root wrapper and an envelope that is part of the application data model.

### 7.1. Root Wrapper Created by Jackson

```java
@JsonRootName("user")
public class User {
    private long id;
    private String name;
}
```

With `WRAP_ROOT_VALUE` enabled, the JSON is:

```json
{
  "user": {
    "id": 42,
    "name": "An"
  }
}
```

The `user` property is not a field on the `User` class; it is added at the root serialization layer.

### 7.2. Envelope as a Real Java Class

```java
public class ApiResponse<T> {
    private boolean success;
    private T data;
    private String message;

    // Getters/setters
}
```

Serializing `ApiResponse<User>` produces an object with `success`, `data`, and `message` properties:

```json
{
  "success": true,
  "data": {
    "id": 42,
    "name": "An"
  },
  "message": "ok"
}
```

This is a real business structure of the DTO. It does not depend on `WRAP_ROOT_VALUE`.

### 7.3. Both Mechanisms Can Appear Together

If you both use an envelope and enable root wrapping, the JSON can end up with two layers:

```json
{
  "apiResponse": {
    "success": true,
    "data": {
      "id": 42,
      "name": "An"
    },
    "message": "ok"
  }
}
```

Only do this when the contract explicitly requires both layers. Otherwise, the payload will have a redundant wrapper and consumers may fail to read it.

## 8. Root Wrapper Applies Only to the Root Value

Suppose a DTO contains a nested object:

```java
public class Order {
    private long id;
    private User customer;

    // Getters/setters
}
```

When `WRAP_ROOT_VALUE` is enabled for an `Order` instance, Jackson wraps only the root:

```json
{
  "order": {
    "id": 100,
    "customer": {
      "id": 42,
      "name": "An"
    }
  }
}
```

It does not automatically wrap each nested object into:

```json
{
  "order": {
    "id": 100,
    "customer": {
      "user": {
        "id": 42,
        "name": "An"
      }
    }
  }
}
```

If a wrapper is needed for a nested property, that is a different structural requirement. It can be modeled with a DTO envelope, a custom serializer, or annotations for the corresponding property structure; root wrapping does not solve that requirement.

## 9. Root Name When Serializing Collections and Generic Types

A case to watch is when the root value is not a single POJO, but a collection:

```java
List<User> users = List.of(
        new User(1L, "An"),
        new User(2L, "Binh")
);
```

When root wrapping is enabled, the root value is the list. Jackson does not automatically infer that it should use `@JsonRootName("user")` from each element to name the wrapper. The root name is determined for the root type the mapper is serializing, usually based on the container type or explicit root name configuration.

If the contract requires a wrapper named `users`, specify the name explicitly on the writer:

```java
ObjectWriter usersWriter = mapper.writer()
        .with(SerializationFeature.WRAP_ROOT_VALUE)
        .withRootName("users");

String json = usersWriter.writeValueAsString(users);
```

Expected result:

```json
{
  "users": [
    {
      "id": 1,
      "name": "An"
    },
    {
      "id": 2,
      "name": "Binh"
    }
  ]
}
```

The read side must provide the full generic type and matching wrapper name:

```java
ObjectReader usersReader = mapper.readerFor(
        new TypeReference<List<User>>() {}
).with(DeserializationFeature.UNWRAP_ROOT_VALUE)
 .withRootName("users");

List<User> restored = usersReader.readValue(json);
```

Do not use `List.class` if you need to preserve the `User` element type; root wrapping does not replace generic metadata.

## 10. Root Wrapping and Naming Strategies

Naming strategies such as snake_case typically govern property names inside an object, e.g., `firstName` becoming `first_name`. The root name is a separate naming layer.

If the contract's root name is `user-profile`, declare it explicitly:

```java
@JsonRootName("user-profile")
public class UserProfile {
    private String firstName;

    // Getters/setters
}
```

Do not assume a property naming strategy will automatically transform the root name in the same way. When a root name is part of an external contract, verify the actual JSON or set the name explicitly via the writer/reader.

Additionally, `@JsonProperty` on fields/getters names properties inside the DTO; it does not replace `@JsonRootName` for defining the wrapper of the whole document.

## 11. Applying Root Wrapping per API Contract

An application may connect to multiple systems with different conventions. For example:

- API A requires a direct JSON object.
- API B requires an object with wrapper `user`.
- API C requires wrapper `customer` even though it uses the same Java class `User`.

Do not repeatedly toggle features on a singleton mapper. Use separate writers/readers per contract:

```java
ObjectMapper mapper = new ObjectMapper();

ObjectWriter apiAWriter = mapper.writer()
        .without(SerializationFeature.WRAP_ROOT_VALUE);

ObjectWriter apiBWriter = mapper.writer()
        .with(SerializationFeature.WRAP_ROOT_VALUE)
        .withRootName("user");

ObjectWriter apiCWriter = mapper.writer()
        .with(SerializationFeature.WRAP_ROOT_VALUE)
        .withRootName("customer");
```

On the deserialization side:

```java
ObjectReader apiAReader = mapper.readerFor(User.class)
        .without(DeserializationFeature.UNWRAP_ROOT_VALUE);

ObjectReader apiBReader = mapper.readerFor(User.class)
        .with(DeserializationFeature.UNWRAP_ROOT_VALUE)
        .withRootName("user");

ObjectReader apiCReader = mapper.readerFor(User.class)
        .with(DeserializationFeature.UNWRAP_ROOT_VALUE)
        .withRootName("customer");
```

This makes the contract explicit at the integration boundary. Each reader/writer can be created once and reused, rather than changing shared mapper state between requests.

If contracts differ in more than just the root name—such as modules, date formats, unknown field policies, or custom serializers—separate mappers per boundary may be needed.

## 12. Jackson 2.x and Jackson 3.x

The examples above use Jackson 2.x package names such as `com.fasterxml.jackson.databind`. Starting from Jackson 2.10, configuration can use `JsonMapper.builder()`. Using `SerializationFeature.WRAP_ROOT_VALUE`, `DeserializationFeature.UNWRAP_ROOT_VALUE`, `@JsonRootName`, `ObjectWriter`, and `ObjectReader` are standard databind APIs.

Jackson 3 changes the main databind package to `tools.jackson.databind` and moves mappers/factories to an immutable model. Consequently, custom configurations should be constructed via a builder, and the finished mapper should then be shared. The annotation package remains in the `com.fasterxml.jackson.annotation` ecosystem.

Example builder configuration in Jackson 3 style:

```java
import tools.jackson.databind.SerializationFeature;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.json.JsonMapper;

JsonMapper mapper = JsonMapper.builder()
        .enable(SerializationFeature.WRAP_ROOT_VALUE)
        .enable(DeserializationFeature.UNWRAP_ROOT_VALUE)
        .build();
```

When upgrading major versions, verify the features and overloads used in the Javadoc for that exact version. Do not mix `ObjectMapper` from Jackson 2 with mapper or feature classes from Jackson 3 in the same code.

## 13. When to Wrap vs. Unwrap the Root?

| Situation | Recommended Choice |
|---|---|
| API requires a direct object | Disable `WRAP_ROOT_VALUE`; do not enable `UNWRAP_ROOT_VALUE` |
| Legacy API requires a wrapper with class/resource name | Use `@JsonRootName` and enable wrap/unwrap accordingly |
| Same DTO but multiple partners require different wrapper names | Use `ObjectWriter`/`ObjectReader` with dedicated root names |
| Root is a collection | Set root name explicitly, e.g., `users`; pass full generic type when reading |
| Need an envelope with metadata like success, message, data | Create a real envelope DTO |
| Only want to rename properties inside the object | Use `@JsonProperty` or a naming strategy |
| Using XML | Consider XML-specific root element annotations/configurations |

Root wrapping is useful when complying with existing contracts. For new API designs, decide based on consumer requirements and schema clarity. Do not add a wrapper just to expose the Java class name in JSON.

## 14. Common Mistakes

**Adding only @JsonRootName and expecting JSON to be wrapped automatically.** The annotation only supplies the name. `WRAP_ROOT_VALUE` must be enabled for serialization to produce a wrapper.

**Enabling WRAP_ROOT_VALUE without declaring a stable root name.** Jackson can infer a name from the root type. Renaming a class or changing the root type can change the contract. Use `@JsonRootName` or `withRootName()` if the name is part of the protocol.

**Enabling UNWRAP_ROOT_VALUE when the input has no wrapper.** Jackson looks for a wrapper with the expected name and throws an error if the structure does not match.

**Wrapper names differ between producer and consumer.** `user`, `User`, and `customer` are different names. Agree on exact casing and spelling.

**Confusing a root wrapper with a property envelope.** Wrappers are created by a Jackson feature, whereas `ApiResponse.data` is a real field on the class. Combining both creates two nested layers.

**Assuming every nested object is also wrapped.** The root feature applies only to the root value of that serialization/deserialization call.

**Assuming @JsonRootName on an element names a List's wrapper.** The root value is the collection; the root name must be determined for the collection, usually set explicitly.

**Sharing a mapper and toggling features per request.** This makes configuration dependent on operation ordering and is unsafe when the mapper is shared across threads. Use dedicated readers/writers.

**Using root wrapping to solve polymorphism.** Root names do not automatically provide subtype metadata for abstract classes/interfaces. If subtype resolution is needed, use `@JsonTypeInfo`, subtype registration, or custom deserializers.

## 15. Testing Root Wrapper Contracts

Test the JSON output, the read-back process, and behavior on mismatched wrapper names.

### 15.1. Testing Serialization with a Wrapper

```java
@Test
void shouldWrapRootWithConfiguredName() throws Exception {
    ObjectMapper mapper = JsonMapper.builder()
            .enable(SerializationFeature.WRAP_ROOT_VALUE)
            .build();

    User user = new User(42L, "An");

    String json = mapper.writeValueAsString(user);

    JsonNode root = mapper.readTree(json);

    assertTrue(root.has("user"));
    assertEquals(42L, root.path("user").path("id").asLong());
}
```

This test assumes `User` is annotated with `@JsonRootName("user")`.

### 15.2. Testing Deserialization Unwrapping

```java
@Test
void shouldUnwrapExpectedRootName() throws Exception {
    ObjectMapper mapper = JsonMapper.builder()
            .enable(DeserializationFeature.UNWRAP_ROOT_VALUE)
            .build();

    User user = mapper.readValue(
            """
            {
              "user": {
                "id": 42,
                "name": "An"
              }
            }
            """,
            User.class
    );

    assertEquals(42L, user.getId());
    assertEquals("An", user.getName());
}
```

### 15.3. Testing Mismatched Wrapper Names

```java
@Test
void shouldRejectUnexpectedRootName() {
    ObjectMapper mapper = JsonMapper.builder()
            .enable(DeserializationFeature.UNWRAP_ROOT_VALUE)
            .build();

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(
                    """
                    {
                      "customer": {
                        "id": 42,
                        "name": "An"
                      }
                    }
                    """,
                    User.class
            )
    );
}
```

This test confirms that the reader does not accept `customer` when the class expects `user`.

### 15.4. Testing Readers/Writers per Separate Contract

If a class serves multiple APIs, test each writer/reader:

- Unwrapped APIs must emit a direct object.
- Wrapped APIs must emit the exact name.
- That API's reader accepts only the correctly named wrapper.
- Malformed payloads must return a clear error.
- Root collections must use the specified wrapper name and full generic type.

Contract tests catch accidental changes when renaming classes, upgrading Jackson, or modifying mapper configuration.

## 16. Implementation Process

When integrating root wrapping into an API:

1. **Identify the contract:** do producer/consumer expect a direct object or an object wrapped in a property?
2. **Choose the root name:** use a schema-stable name, not relying on the class name if external contracts require a fixed name.
3. **Annotate the type:** use `@JsonRootName` if the name belongs to the class; set root names on writers/readers if each API needs a distinct name.
4. **Enable the right direction:** serialization uses `WRAP_ROOT_VALUE`; deserialization uses `UNWRAP_ROOT_VALUE`.
5. **Isolate configuration per contract:** use separate readers/writers or separate mappers; do not dynamically mutate a shared mapper.
6. **Handle collections:** set the container's root name and pass a `TypeReference`/JavaType when reading generic types.
7. **Test both directions:** verify output, input, wrong root names, and unwrapped cases.
8. **Verify the consumer:** ensure the receiving system actually expects a wrapper; do not add a name layer just because Jackson supports it.

## 17. Conclusion

Jackson supports wrapping root values with `SerializationFeature.WRAP_ROOT_VALUE` and unwrapping them on read with `DeserializationFeature.UNWRAP_ROOT_VALUE`. `@JsonRootName` supplies the root name, while `ObjectWriter` and `ObjectReader` allow choosing features and root names per integration contract.

A root wrapper surrounds only the outermost value; it is not a DTO property and does not replace an envelope class. Annotations also do not enable wrap/unwrap automatically. When designing APIs, finalize the structure and wrapper names clearly, configure producer and consumer consistently, use explicit names for collection roots, and test against real payloads. That way, the application can satisfy both direct JSON contracts and legacy contracts with a root name layer without making shared mapper configuration hard to control.

## References

- [Jackson Annotations — JsonRootName API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonRootName.html)
- [Jackson Databind — SerializationFeature API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/SerializationFeature.html)
- [Jackson Databind — DeserializationFeature API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/DeserializationFeature.html)
- [Jackson Databind — ObjectWriter API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectWriter.html)
- [Jackson Databind — ObjectReader API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectReader.html)
