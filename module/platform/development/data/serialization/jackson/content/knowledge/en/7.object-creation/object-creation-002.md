# Immutable Object Creation via @JsonCreator

An immutable Java class typically has `final` fields, provides no setters, and sets its state only when the object is created. This design prevents arbitrary mutation after initialization, but raises a question when reading JSON: where will Jackson assign data if the class has no setters?

Jackson solves this problem with the `@JsonCreator` annotation. The annotation marks the constructor or static factory method that Jackson will invoke to create the object. Combined with `@JsonProperty`, you can map each JSON key to the corresponding parameter and construct an immutable object in a single step.

## 1. Why Do Immutable Classes Need a Creator?

With a mutable JavaBean, Jackson can usually create an empty object and then assign properties:

```java
public class User {
    private long id;
    private String name;

    public User() {
    }

    public void setId(long id) {
        this.id = id;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

This approach requires the object to exist in a partially populated state. By contrast, an immutable class is usually designed as follows:

```java
public final class User {
    private final long id;
    private final String name;

    public User(long id, String name) {
        this.id = id;
        this.name = name;
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Fields are assigned only in the constructor. There are no setters for Jackson to call after creating the object. You need to tell Jackson which constructor to use and which parameter receives the value from each JSON property.

That is the role of `@JsonCreator`.

## 2. @JsonCreator and @JsonProperty

The two annotations commonly appear together:

| Annotation | Package in Jackson 2.x | Role |
|---|---|---|
| `@JsonCreator` | `com.fasterxml.jackson.annotation` | Marks a constructor or static factory method used to create the object during deserialization |
| `@JsonProperty` | `com.fasterxml.jackson.annotation` | Binds a JSON property name to a creator parameter |

Example:

```java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

public final class User {
    private final long id;
    private final String name;

    @JsonCreator
    public User(
            @JsonProperty("id") long id,
            @JsonProperty("name") String name) {
        this.id = id;
        this.name = name;
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Input JSON:

```json
{
  "id": 42,
  "name": "An"
}
```

Reading data:

```java
ObjectMapper mapper = new ObjectMapper();

User user = mapper.readValue(json, User.class);

System.out.println(user.getId());
System.out.println(user.getName());
```

Jackson reads the JSON properties, converts the values to the corresponding parameter types, and calls the constructor. Once the constructor finishes, the `User` object holds its complete state without needing setters.

## 3. Property-Based Creator

This is the common pattern when JSON is an object with multiple keys and each key corresponds to a constructor parameter.

You can specify the mode explicitly:

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public User(
        @JsonProperty("id") long id,
        @JsonProperty("name") String name) {
    this.id = id;
    this.name = name;
}
```

`JsonCreator.Mode.PROPERTIES` tells Jackson to extract values from individual properties of the JSON object and pass them to the corresponding parameters.

Processing flow:

```text
JSON object
{
  "id": 42,
  "name": "An"
}
       |
       v
Read property "id"   -> parameter id
Read property "name" -> parameter name
       |
       v
Call constructor User(id, name)
       |
       v
Complete immutable User
```

### 3.1. Parameter Names Must Be Known

For a property-based creator to work reliably, explicitly declare `@JsonProperty` on each parameter.

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Account(
        @JsonProperty("account_id") long id,
        @JsonProperty("owner_name") String owner) {
    // ...
}
```

Without explicit property names, Jackson relies on parameter-name metadata from the build environment or a supporting module. Parameter names in Java bytecode are not always retained unless the project enables the appropriate compiler option.

An alternative is compiling with `-parameters` and registering `ParameterNamesModule` when you need to use actual parameter names. However, for API DTOs, explicit `@JsonProperty` keeps the JSON contract clear and independent of compiler settings.

### 3.2. JSON Name Different from Java Name

JSON key names do not have to match Java parameter or field names:

```java
public final class Customer {
    private final String displayName;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public Customer(
            @JsonProperty("display_name") String displayName) {
        this.displayName = displayName;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

Payload:

```json
{
  "display_name": "An"
}
```

Jackson maps `display_name` to the `displayName` parameter. This is helpful when the API uses snake_case while Java code uses camelCase.

You can combine `@JsonAlias` on a creator parameter if you need to accept legacy names:

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Customer(
        @JsonProperty("display_name")
        @JsonAlias({"name", "full_name"})
        String displayName) {
    this.displayName = displayName;
}
```

The canonical name remains `display_name`; aliases only add accepted input names during deserialization.

## 4. Static Factory Method as Creator

Using a constructor is not mandatory. Jackson can also invoke a static factory method annotated with `@JsonCreator`.

```java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

public final class Money {
    private final long amount;
    private final String currency;

    private Money(long amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public static Money of(
            @JsonProperty("amount") long amount,
            @JsonProperty("currency") String currency) {

        if (amount < 0) {
            throw new IllegalArgumentException(
                "amount must not be negative"
            );
        }

        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException(
                "currency must not be blank"
            );
        }

        return new Money(amount, currency);
    }

    public long getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
```

Jackson calls `Money.of(...)` instead of calling the private constructor directly. Static factories offer several benefits:

- Meaningful names such as `of`, `from`, or `create`.
- Input validation before creating the object.
- Returning subtypes or cached instances when the model allows.
- Keeping the constructor private to control instantiation.

A creator method must be static and return a type compatible with the target type being deserialized.

## 5. Creator Modes: PROPERTIES, DELEGATING, and DEFAULT

`@JsonCreator` has a `mode` attribute specifying how Jackson interprets creator parameters.

| Mode | Meaning | Typical JSON Shape |
|---|---|---|
| `PROPERTIES` | Each parameter receives a value from a JSON property | Object `{...}` |
| `DELEGATING` | The entire JSON value is passed to a single creator parameter | String, number, array, object, or node depending on parameter type |
| `DEFAULT` | Let Jackson choose interpretation based on creator rules and metadata | Depends on signature and metadata |
| `DISABLED` | Disables a creator marked elsewhere in certain introspection scenarios | That creator is not used |

For multi-parameter constructors mapping to object keys, use `PROPERTIES` to express intent clearly. For single-parameter constructors representing the entire JSON value, use `DELEGATING`.

### 5.1. Delegating Creator for JSON Scalars

Suppose a `UserId` type simply wraps a string:

```java
import com.fasterxml.jackson.annotation.JsonCreator;

public final class UserId {
    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public UserId(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("UserId is required");
        }
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
```

Input JSON is a single string value:

```json
"usr-42"
```

Reading:

```java
UserId id = mapper.readValue("\"usr-42\"", UserId.class);
```

Jackson converts the entire JSON string into the `value` parameter and calls the constructor.

If you use a property-based creator when JSON is just a scalar, Jackson will not have a matching object property name to assign to the parameter. `DELEGATING` mode accurately describes receiving the whole input value.

### 5.2. Delegating Creator with Objects or General Structures

A delegating creator can also receive an entire JSON object as a `JsonNode` or any other type Jackson can deserialize:

```java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.databind.JsonNode;

public final class Coordinates {
    private final double latitude;
    private final double longitude;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public Coordinates(JsonNode node) {
        this.latitude = node.path("lat").asDouble();
        this.longitude = node.path("lng").asDouble();
    }

    public double getLatitude() {
        return latitude;
    }

    public double getLongitude() {
        return longitude;
    }
}
```

JSON:

```json
{
  "lat": 10.8,
  "lng": 106.7
}
```

In this case, Jackson passes the entire JSON object into a single `JsonNode` parameter. The class is responsible for reading and validating fields. This is flexible, though if the structure is stable and has multiple properties, a property-based creator is usually easier to understand and requires less custom code.

### 5.3. When Should You Declare Mode Explicitly?

A single-parameter constructor can be ambiguous if mode is omitted, because Jackson must decide whether that parameter represents one property or the whole JSON value. Inference depends on metadata and version.

Therefore:

- Use `PROPERTIES` for constructors/factories receiving parameters bound to JSON keys.
- Use `DELEGATING` for wrapper types or creators accepting the entire JSON value.
- Specify mode explicitly whenever the signature could be interpreted in more than one way.
- Do not rely on default inference when the API contract requires predictable behavior.

## 6. Missing Properties, Nulls, and Default Values

When using a creator, distinguish three situations:

1. JSON does not contain the key.
2. JSON has the key with value `null`.
3. JSON has the key with a concrete value.

For example:

```json
{
  "id": 42
}
```

Here `name` is missing.

```json
{
  "id": 42,
  "name": null
}
```

Here `name` is present with a null value.

For reference-type parameters, Jackson usually passes null if the key has a null value. For primitive parameters like `long` or `boolean`, null cannot be represented directly; behavior depends on null-handling configuration, and it may receive the primitive default or trigger an error if strict mode is enabled.

### 6.1. Requiring a Creator Property

You can mark a parameter as required:

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public User(
        @JsonProperty(value = "id", required = true) long id,
        @JsonProperty("name") String name) {
    this.id = id;
    this.name = name;
}
```

`required = true` provides metadata for Jackson to check creator property presence. You can combine it with features like `FAIL_ON_MISSING_CREATOR_PROPERTIES` when you want stricter enforcement for missing creator arguments. Distinguish checking "missing key" from checking "key with null value"; the two cases may need separate policies.

### 6.2. Controlling Nulls for Primitives

If null is not allowed for primitive parameters, enable:

```java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
    .build();
```

JSON containing `"id": null` will then be rejected instead of silently converted to the primitive default value.

For reference types, you can validate inside the constructor or factory:

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public User(
        @JsonProperty("id") long id,
        @JsonProperty("name") String name) {

    if (name == null || name.isBlank()) {
        throw new IllegalArgumentException("name is required");
    }

    this.id = id;
    this.name = name;
}
```

If different rules apply to missing vs. null, define the JSON contract clearly and configure the creator accordingly. Do not treat an explicit null as equivalent to the client omitting the key.

## 7. Validation and Exceptions in Creators

A constructor or static factory is a suitable place to guard invariants of an immutable class. The object is created only when the data satisfies required conditions.

Example:

```java
public final class EmailAddress {
    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public EmailAddress(String value) {
        if (value == null || !value.contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
```

When a creator throws an exception, Jackson usually wraps the instantiation error in a mapping/instantiation exception, preserving the root cause for diagnostics. At the API layer, translate the error into an appropriate validation response without exposing stack traces or internal details to the client.

Do not confuse invoking a creator with automatically running Bean Validation. If the application uses Jakarta Bean Validation, integrate the validator explicitly at the proper layer or invoke validation from a factory/domain service. `@JsonCreator` only specifies how to construct the object.

## 8. Combining Creators with Other Annotations

Creators are often combined with other annotations to describe the JSON contract:

| Annotation | Effect When Used with a Creator |
|---|---|
| `@JsonProperty` | Specifies the JSON name for each parameter |
| `@JsonAlias` | Accepts legacy names for a parameter |
| `@JsonFormat` | Specifies formatting for a particular data type |
| `@JsonSetter` | Controls null/input handling for properties in supported cases |
| `@JsonIgnoreProperties` | Controls unknown-property handling at class scope |
| `@JsonInclude` | Primarily controls which properties are emitted during serialization |

Example of a creator with aliases:

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public User(
        @JsonProperty("user_id")
        @JsonAlias({"id", "legacy_id"})
        long userId,

        @JsonProperty("display_name")
        String displayName) {
    this.userId = userId;
    this.displayName = displayName;
}
```

Legacy clients can send `id` while new clients send `user_id`; both initialize the same Java `userId` property.

## 9. Creator and Serialization Are Separate Directions

`@JsonCreator` governs **deserialization**: JSON into an object. When serializing an object back to JSON, Jackson introspects the class via getters, fields, annotations, and serialization configuration.

Example of an immutable class:

```java
public final class Product {
    private final long id;
    private final String name;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public Product(
            @JsonProperty("product_id") long id,
            @JsonProperty("product_name") String name) {
        this.id = id;
        this.name = name;
    }

    @JsonProperty("product_id")
    public long getId() {
        return id;
    }

    @JsonProperty("product_name")
    public String getName() {
        return name;
    }
}
```

Read then write back:

```java
Product product = mapper.readValue(json, Product.class);
String output = mapper.writeValueAsString(product);
```

Getters provide Jackson with the information needed to serialize. `@JsonProperty` annotations on creator parameters should not be assumed to guarantee that every serialization configuration automatically emits the exact desired structure; declare output metadata on the property or getter when the contract requires specific names, and test both directions independently.

## 10. Comparing @JsonCreator with Builder

Both creators and builders can produce immutable objects, but they suit different scales and data organization styles.

| Criterion | `@JsonCreator` | Builder |
|---|---|---|
| Object creation | Call constructor or static factory with arguments | Create builder, invoke mutators, then call build |
| Configuration level | Mark creator and parameter metadata | `@JsonDeserialize(builder=...)` and `@JsonPOJOBuilder` |
| Best suited for | Classes with few or moderate parameters and clear mapping | Classes with many optional properties and complex construction rules |
| Default values | Handled in constructor/factory or field types | Defaults can be placed directly on builder fields |
| Validation | In constructor/factory or domain factory | In build method or domain factory |
| Code verbosity | Usually concise | More code, but makes state accumulation explicit |

Rules of thumb:

- Use `@JsonCreator` if the object has a stable structure and passing values to a constructor is natural.
- Use a builder if there are many optional fields, defaults are needed, or multiple conditions must be checked before creating the object.
- Do not introduce a builder just to avoid a two- or three-parameter constructor.
- Do not cram complex business logic into a creator; move that logic to a domain factory.

## 11. Java Records and Creators

Java records are designed as immutable data types with components and a canonical constructor. Modern Jackson versions support records, so in simple cases you do not necessarily have to write `@JsonCreator` on the canonical constructor yourself.

```java
public record UserRecord(long id, String name) {
}
```

JSON:

```json
{
  "id": 42,
  "name": "An"
}
```

Reading:

```java
UserRecord user = mapper.readValue(json, UserRecord.class);
```

To rename JSON properties or add metadata, annotate the record components with `@JsonProperty`:

```java
public record UserRecord(
    @JsonProperty("user_id") long id,
    @JsonProperty("display_name") String name
) {
}
```

Record support depends on the Jackson and JDK versions used by the project. With older major/minor versions, verify support before relying on it. If you need a constructor/factory with custom rules or explicit mode control, `@JsonCreator` remains an appropriate choice.

## 12. Common Mistakes with @JsonCreator

**Forgetting `@JsonProperty` on parameters.** Jackson does not know which JSON key maps to which parameter unless parameter-name metadata is available. Declare names explicitly to avoid compiler dependence.

**Using the wrong mode.** A single-parameter constructor expecting a scalar gets interpreted as property-based, or a multi-parameter constructor maps an object with incomplete metadata. Specify `PROPERTIES` or `DELEGATING` explicitly.

**Inaccessible creator.** Jackson needs appropriate access to the constructor or factory. Prefer public creators; if using special visibility, check Java modules, access override configuration, and the runtime environment.

**Mismatched JSON names.** `@JsonProperty("user_id")` does not automatically accept `id` from a client. Add `@JsonAlias("id")` if legacy names must be supported.

**Failing to distinguish missing from null.** Primitives cannot hold null; a missing property does not necessarily mean the same thing as null. Define policies and configure features accordingly.

**Testing only deserialization.** A creator does not define all serialization rules by itself. Test input and output JSON separately.

**Putting too much logic in constructors.** Constructors should guard invariants and build valid state. Database access, service calls, or side effects do not belong in creators invoked by Jackson when reading payloads.

## 13. Testing Creators

JUnit example testing a property-based creator:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class UserCreatorTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void createsImmutableObjectFromProperties() throws Exception {
        User user = mapper.readValue(
            """
            {
              "id": 42,
              "name": "An"
            }
            """,
            User.class
        );

        assertEquals(42L, user.getId());
        assertEquals("An", user.getName());
    }

    @Test
    void serializesUsingExpectedPropertyNames() throws Exception {
        User user = new User(42L, "An");

        String json = mapper.writeValueAsString(user);

        assertEquals(
            """
            {"id":42,"name":"An"}
            """.trim(),
            json
        );
    }
}
```

For each creator, write tests covering:

- JSON with all properties present.
- Missing properties.
- Properties with null values.
- Wrong-type values or invariant violations.
- Aliases if legacy names are supported.
- Serialization of the created object.
- Delegating creators with the exact scalar/object shape they expect.

## 14. Key Takeaways

- `@JsonCreator` marks a constructor or static factory method for Jackson to instantiate an object during deserialization.
- `@JsonProperty` binds JSON keys to creator parameters; declare names explicitly.
- `PROPERTIES` is for JSON objects whose keys match parameters; `DELEGATING` is for creators receiving an entire JSON value.
- Static factory methods can validate input before object creation and keep constructors private.
- Distinguish missing keys, null keys, and keys with concrete values.
- A creator does not automatically replace Bean Validation and does not dictate all serialization rules.
- Use `@JsonCreator` for compact constructors/factories; use a builder when multiple setup steps, defaults, and complex validation are needed.
