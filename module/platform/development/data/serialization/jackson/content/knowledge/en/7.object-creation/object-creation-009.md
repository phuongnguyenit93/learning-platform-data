# Checking Required, Missing, and Null Parameters

When Jackson instantiates an object from JSON, three situations must be clearly distinguished:

1. **Required parameter/property:** the data contract requires the client to supply a value.
2. **Missing property:** the property name does not appear in JSON.
3. **Property with a `null` value:** the property name appears, but its JSON value is `null`.

The last two cases are not identical. For example, `{}` does not contain the `name` property, whereas `{"name": null}` contains `name` with a null value. Jackson can handle them differently depending on how the Java class is constructed, annotations, and enabled features.

In the **Object Creation** chapter of Jackson Data Serialization, distinguishing these situations is especially important when using `@JsonCreator` constructors or factory methods, JavaBeans with setters, records, primitive types, and API input DTOs. Without an explicit policy, an object can be constructed with unintended default values or accept invalid data.

## 1. Distinguishing Missing Properties from Null Properties

Consider two JSON payloads:

```json
{}
```

```json
{
  "name": null
}
```

The first JSON lacks the `name` property. The second JSON includes the property with value `null`. With a JavaBean class having setters, Jackson only invokes a setter when the property is provided, unless configuration or the creation mechanism specifies otherwise.

| JSON Data | Meaning |
|---|---|
| `{}` | Property omitted; the application may preserve an initialized or default value. |
| `{"name": null}` | Property sent explicitly with a null value. |
| `{"name": "An"}` | Property sent with a string value. |
| `{"name": ""}` | Empty string sent; this is neither null nor a missing property. |

This distinction often matters for update APIs. A request may intend to keep the existing value if the client omits a field, yet clear the value if the client sends `null`. If the application collapses both cases into one, update semantics change.

## 2. Default Values When Properties Are Missing

### 2.1. JavaBeans with a No-Arg Constructor

With a regular JavaBean class, Jackson can call the no-arg constructor and assign properties present in JSON via setters or accessible fields.

```java
public class ProfileRequest {
    private String displayName = "Guest";
    private int retryCount = 3;

    public ProfileRequest() {
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public int getRetryCount() {
        return retryCount;
    }

    public void setRetryCount(int retryCount) {
        this.retryCount = retryCount;
    }
}
```

When reading JSON:

```java
ObjectMapper mapper = new ObjectMapper();

ProfileRequest a = mapper.readValue("{}", ProfileRequest.class);
ProfileRequest b = mapper.readValue(
        "{\"displayName\": null, \"retryCount\": 5}",
        ProfileRequest.class
);
```

Typical results:

- For `{}`, the constructor runs and no setters are called. `displayName` keeps the initialized value `"Guest"`, and `retryCount` keeps `3`.
- For the second JSON, `displayName`'s setter receives null under the default policy, while `retryCount` is set to `5`.

Without explicit initializers, missing properties typically retain Java defaults: `null` for reference types, `0` for numeric primitives, `false` for `boolean`, and `\u0000` for `char`.

### 2.2. Primitive Types vs. Wrapper Types

`int` and `Integer` behave differently when receiving JSON null:

```java
public class Counts {
    private int primitiveCount;
    private Integer wrapperCount;

    public int getPrimitiveCount() {
        return primitiveCount;
    }

    public void setPrimitiveCount(int primitiveCount) {
        this.primitiveCount = primitiveCount;
    }

    public Integer getWrapperCount() {
        return wrapperCount;
    }

    public void setWrapperCount(Integer wrapperCount) {
        this.wrapperCount = wrapperCount;
    }
}
```

Under common default Jackson settings:

- If a field is missing, `primitiveCount` keeps `0`; `wrapperCount` keeps `null`.
- If JSON sends `wrapperCount: null`, the wrapper value is `null`.
- If JSON sends `primitiveCount: null`, Jackson normally uses the primitive default (`0`) unless null rejection for primitives is enabled.

If `null` is invalid for primitives, enable `DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES` so Jackson throws an error instead of silently converting null into the default value.

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
```

This feature handles cases where JSON supplies a null value for a primitive type. It does not turn a missing primitive property into an error across all JavaBean cases. To control missing properties in creators, see the creator-specific features in the following sections.

## 3. Checking Required Constructor Parameters with `@JsonCreator`

When an object is created via a constructor or factory method, Jackson needs to know which parameter maps to which JSON property. `@JsonCreator` together with `@JsonProperty` declares that link.

```java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

public final class CreateUserRequest {
    private final String username;
    private final Integer age;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public CreateUserRequest(
            @JsonProperty(value = "username", required = true) String username,
            @JsonProperty("age") Integer age
    ) {
        this.username = username;
        this.age = age;
    }

    public String getUsername() {
        return username;
    }

    public Integer getAge() {
        return age;
    }
}
```

In this example, `username` is marked `required = true`, while `age` is an optional parameter. `@JsonCreator.Mode.PROPERTIES` tells Jackson to construct the object by mapping JSON properties to constructor parameters.

### 3.1. What Does `required = true` Mean?

`@JsonProperty(required = true)` declares that the property must appear in input data during creator-based deserialization. Specifically, `required` metadata is supported for constructor/factory creator parameters; do not assume that putting `required = true` on every field or setter automatically validates all JavaBean requests.

An important point: **a present property with a null value is still a property that was sent**. `required = true` mainly expresses that the property must be present. If null values are also disallowed, add a null-rejection policy or check it in the constructor/validation layer.

### 3.2. Enabling Checks for Missing Creator Properties

Jackson provides the feature:

```java
DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES
```

When enabled, Jackson rejects missing creator properties instead of passing default/null values to the corresponding parameters. This is a broad policy covering creator-participating properties; it can turn parameters meant to be optional into required ones. Consider its scope carefully before enabling it globally.

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES);
```

If only a few parameters are required, `required = true` on the exact creator parameters usually expresses the contract more clearly than enabling the feature globally.

## 4. Distinguishing Missing Creator Properties from Null Creator Properties

Jackson has two separate features to control these two cases:

| Feature | Rejected Case |
|---|---|
| `FAIL_ON_MISSING_CREATOR_PROPERTIES` | Creator property is absent from JSON. |
| `FAIL_ON_NULL_CREATOR_PROPERTIES` | Creator property is present with a JSON null value. |

Both can be enabled when every creator parameter must have a non-null value:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES);
mapper.enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES);
```

With both enabled, JSON `{}` fails if the target type has creator properties that must be supplied. JSON `{"username": null}` also fails if `username` is a creator property. This configuration suits strict contracts, but is unsuitable when a constructor has optional parameters.

If you want certain parameters to remain optional, you can:

- Leave the global feature disabled and set `required = true` only on mandatory parameters.
- Validate required values directly inside the constructor or factory method.
- Use wrapper types to represent nullability explicitly.
- Split requests into separate types if each operation has a different input contract.

## 5. Checking Nulls for JavaBean Properties with `@JsonSetter`

For classes using setters instead of creators, `@JsonSetter` specifies how to handle JSON null values on a property.

```java
import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;

public class UpdateProfileRequest {
    private String displayName = "Guest";

    public String getDisplayName() {
        return displayName;
    }

    @JsonSetter(value = "displayName", nulls = Nulls.FAIL)
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

With this setup:

- `{}` does not call the setter; the initialized value `"Guest"` is kept.
- `{"displayName": null}` is rejected because of `Nulls.FAIL`.
- `{"displayName": "An"}` invokes the setter with `"An"`.

`Nulls` provides these commonly used policies:

| Policy | Behavior When Property Value Is Null |
|---|---|
| `Nulls.SET` | Assigns null normally; this is the common default. |
| `Nulls.SKIP` | Skips assignment; the current or initialized value is kept. |
| `Nulls.FAIL` | Fails when receiving null. |
| `Nulls.AS_EMPTY` | Uses the empty value supplied by the target type's deserializer, such as an empty string or empty collection. |
| `Nulls.DEFAULT` | Uses the default policy configured for the property or mapper. |

Example using `Nulls.SKIP` so null does not overwrite an initialized value:

```java
@JsonSetter(value = "displayName", nulls = Nulls.SKIP)
public void setDisplayName(String displayName) {
    this.displayName = displayName;
}
```

When JSON sends `displayName: null`, the setter does not apply null; `displayName` keeps `"Guest"`. However, if the property is missing, the setter is not called either. Thus, in this example both missing and null keep the current value, even though they remain two distinct input states.

### 5.1. `Nulls` Applied to Collection Elements

`@JsonSetter` also provides `contentNulls` to control null elements inside a collection or map:

```java
@JsonSetter(value = "tags", contentNulls = Nulls.FAIL)
public void setTags(List<String> tags) {
    this.tags = tags;
}
```

For `{"tags": ["java", null]}`, Jackson throws an error because the second element is null. This governs null handling for collection contents, separate from `nulls`, which governs the `tags` property itself.

## 6. Default Values and `@JsonProperty(defaultValue)`

Jackson provides a `defaultValue` attribute on `@JsonProperty` to supply metadata about default values. However, in standard Jackson Databind, this metadata does not automatically make Jackson assign that value to a property when JSON omits the field.

```java
@JsonProperty(value = "retryCount", defaultValue = "3")
private int retryCount;
```

Do not assume the annotation above guarantees `retryCount` becomes `3`. To actually apply a default value, use a field initializer, constructor, factory method, or explicit initialization logic.

Example using a constructor to assign a default for an optional parameter:

```java
public final class RetryOptions {
    private final Integer retryCount;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public RetryOptions(@JsonProperty("retryCount") Integer retryCount) {
        this.retryCount = retryCount == null ? 3 : retryCount;
    }

    public Integer getRetryCount() {
        return retryCount;
    }
}
```

With this implementation, both missing `retryCount` and `retryCount: null` normalize to `3`, provided the corresponding creator-property rejection features are not enabled. If business logic needs to differentiate the two cases, do not merge them with a `null` check like this; use a reading approach that tracks property presence or an appropriate request model.

## 7. Records and Immutable Objects

Java records are generally supported by Jackson via their canonical constructor. Each record component corresponds to a creator property. You can explicitly declare JSON names and required rules:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record RegisterRequest(
        @JsonProperty(value = "username", required = true) String username,
        @JsonProperty("display_name") String displayName
) {
    public RegisterRequest {
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("username is required");
        }
    }
}
```

Records are immutable after construction, so Jackson must supply creator values before the constructor finishes. Features for missing/null creator properties can be used to enforce input checks. Validation inside the compact constructor protects the object's invariants even when instantiated from Java code rather than JSON.

Record detection and certain constructor details depend on Java and Jackson versions. For regular immutable classes, explicit `@JsonCreator` and `@JsonProperty` keep parameter mapping clear.

## 8. Validating Data After Jackson Creates the Object

Jackson handles parsing JSON and mapping values into an object. That does not mean all business rules have been verified. A value can have the right Java type and still be invalid, for example:

- A `username` string is present but contains only spaces.
- A `quantity` number is present but less than 1.
- A start date is present but falls after the end date.
- An email is a valid string type but fails email format rules.

You can use Jakarta Bean Validation to declare constraints:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

public record CreateOrderRequest(
        @NotBlank String customerId,
        @NotNull @Positive Integer quantity
) {
}
```

In Spring MVC, you can request validation for a request body:

```java
@PostMapping("/orders")
public OrderResponse createOrder(
        @Valid @RequestBody CreateOrderRequest request
) {
    return orderService.create(request);
}
```

`@NotNull` checks for null after the object is instantiated; `@NotBlank` additionally checks that the string is non-null, non-empty, and has at least one non-whitespace character; `@Positive` checks that the number is greater than 0. For validation to execute, the application needs a Jakarta Bean Validation dependency/provider (such as Spring Boot's validation starter).

Distinguish three layers:

- **Structural/mapping constraints:** does JSON have valid types and all creator properties required by Jackson policy?
- **Data constraints:** are values null, blank, or outside permitted ranges?
- **Business constraints:** does the current user have permission, and does system state permit the operation?

All three layers complement one another and do not replace each other.

## 9. Error Handling for Missing Parameters or Nulls

When Jackson cannot create an object due to a missing creator property, disallowed null, or rejected null for a primitive, JSON reading may throw a mapping exception such as `MismatchedInputException` or a subclass of `JsonMappingException`.

At the API layer, syntax errors or request mapping errors are typically translated into `400 Bad Request` responses. In Spring MVC, validation failures after binding should also be handled to return clear messages, such as field names and violated constraints. Avoid returning stack traces, internal details, or sensitive data in error responses.

Examples of scenarios to test:

| Input JSON | Policy | Expected Result |
|---|---|---|
| `{}` | `username` is a required creator property | Missing property error. |
| `{"username": null}` | `FAIL_ON_NULL_CREATOR_PROPERTIES` enabled or null check in constructor | Invalid null error. |
| `{"username": "An"}` | `username` required, `age` optional | Object created successfully. |
| `{"displayName": null}` | Setter uses `Nulls.FAIL` | Property null error. |
| `{"retryCount": null}` | Primitive with `FAIL_ON_NULL_FOR_PRIMITIVES` enabled | Null for primitive error. |
| `{"quantity": 0}` | Bean Validation uses `@Positive` | Binding may succeed; validation fails. |

## 10. Choosing the Right Policy

| Requirement | Mechanism to Consider |
|---|---|
| One constructor/factory parameter must be present | `@JsonProperty(required = true)` on the creator property |
| Every creator property must be present | `FAIL_ON_MISSING_CREATOR_PROPERTIES` |
| Every creator property must be non-null | `FAIL_ON_NULL_CREATOR_PROPERTIES` |
| JSON null for primitives must be rejected | `FAIL_ON_NULL_FOR_PRIMITIVES` |
| A JavaBean property cannot accept null | `@JsonSetter(nulls = Nulls.FAIL)` |
| Null must not overwrite an existing value | `@JsonSetter(nulls = Nulls.SKIP)` |
| Null inside collection elements must be rejected | `@JsonSetter(contentNulls = Nulls.FAIL)` |
| Missing values need an actual default | Field initializer, constructor, or factory method |
| Strings/numbers must satisfy business rules | Jakarta Bean Validation or checks inside domain constructors |

When designing a JSON-receiving DTO, decide for each property individually: whether it must be present, whether null is allowed, and whether values need further validation after binding. Do not equate a missing property with a null property, and do not rely on Java defaults as data validation. Jackson provides creator annotations, deserialization features, and null-handling policies to govern object instantiation; constructors and Bean Validation protect data constraints after mapping.
