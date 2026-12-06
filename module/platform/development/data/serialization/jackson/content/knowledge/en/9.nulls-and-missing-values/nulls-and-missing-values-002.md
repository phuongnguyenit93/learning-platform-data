# Impact of `null` When Mapping to Primitive and Wrapper Types

## 1. Why Does the Same JSON `null` Produce Different Results?

Java has two groups of data types commonly used to represent numbers, booleans, and characters:

- **Primitive types:** `int`, `long`, `double`, `boolean`, `char`, and the remaining primitive types. A primitive variable always holds a value within that type's value domain; it cannot hold a Java `null` reference.
- **Wrapper types:** `Integer`, `Long`, `Double`, `Boolean`, `Character`, and their corresponding wrapper classes. These are reference types, so a variable can hold an object or a Java `null` reference.

When Jackson deserializes JSON, this difference directly affects how `null` values are handled. For wrappers, JSON `null` can be mapped to Java `null`. For primitives, Jackson cannot assign Java `null`, so by default it typically converts JSON `null` into the primitive's default value. If you want to reject that case, you can enable `DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES`.

In addition to an explicit `null` value, you must also distinguish a property that is **absent** from the JSON. When a property is missing, Jackson has no value to assign to that property. The final result also depends on how the object is constructed, field initializers, setters, constructors, and creator-property configuration.

## 2. Default Values of Primitives and Wrappers in Java

Fields of a Java object are initialized with default values if there is no explicit initializer:

| Type | Field Default Value |
|---|---|
| `byte`, `short`, `int`, `long` | `0` |
| `float`, `double` | `0.0` |
| `char` | Null character `\u0000` |
| `boolean` | `false` |
| `Byte`, `Short`, `Integer`, `Long` | `null` |
| `Float`, `Double` | `null` |
| `Character` | `null` |
| `Boolean` | `null` |

Example:

```java
public class Defaults {
    int primitiveCount;
    Integer wrapperCount;
    boolean primitiveEnabled;
    Boolean wrapperEnabled;
}
```

An instance `new Defaults()` has `primitiveCount == 0`, `wrapperCount == null`, `primitiveEnabled == false`, and `wrapperEnabled == null`.

This is Java's initialization rule. Jackson can preserve these values if the property is not provided in JSON, or update them when the property appears. If a field has an initializer or a constructor sets a custom value, the state when the property is missing may differ from Java's default values.

## 3. Mapping JSON `null` to Primitives

Consider a class with an `int` property:

```java
public class PrimitiveRequest {
    private int quantity;

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
```

With the typical default configuration of Jackson Databind, the following JSON:

```json
{"quantity": null}
```

can be deserialized into an object with `quantity == 0`. Jackson must supply a primitive value because the setter accepts `int` and cannot receive Java `null`. The default value for numeric primitives is `0`, `false` for `boolean`, and the null character for `char`.

This is convenient in some data models, but it can lose the meaning of the input. If `quantity` is a client-submitted quantity, `0` might be a valid value that differs from the client sending `null`. If the application treats `null` as invalid data, enable validation/rejection instead of silently converting `null` to `0`.

### Rejecting JSON null for primitives

You can enable `FAIL_ON_NULL_FOR_PRIMITIVES`:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper strictMapper = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);

String json = "{\"quantity\":null}";
PrimitiveRequest request = strictMapper.readValue(
        json,
        PrimitiveRequest.class
);
```

With this configuration, mapping an explicit JSON `null` to a primitive fails with a Jackson mapping exception instead of assigning the default value. In an application, you can catch the Jackson exception at the API boundary and translate it into an appropriate validation response.

This feature applies to explicit `null` sent to a primitive. It does not mean every missing primitive property automatically causes an error. Missing properties must be handled separately, especially when Jackson constructs objects via constructors or creators.

## 4. Mapping JSON `null` to Wrappers

Change the property to `Integer`:

```java
public class WrapperRequest {
    private Integer quantity;

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
```

When reading:

```json
{"quantity": null}
```

Jackson can assign Java `null` to `quantity` because `Integer` is a reference type. This preserves the "no value" state in the object.

Comparing the two types:

| Input JSON | `int` property (default) | `Integer` property |
|---|---:|---|
| `{"quantity": 7}` | `7` | `7` |
| `{"quantity": 0}` | `0` | `0` |
| `{"quantity": null}` | `0` by default, or error if `FAIL_ON_NULL_FOR_PRIMITIVES` is enabled | Java `null` |
| `{}` and field has no initializer | `0` because primitive field is default-initialized | Java `null` because reference field is default-initialized |

Wrappers are suitable when the application needs to represent an additional "not yet set" state. However, simply changing from `int` to `Integer` does not necessarily preserve the distinction between an omitted property and a property explicitly sent with `null`; both cases often yield Java `null` without a presence-tracking mechanism.

## 5. Distinguishing Missing Properties from Null-Valued Properties

Consider the following two JSON documents:

```json
{}
```

```json
{"quantity": null}
```

The first JSON has no `quantity` property. The second JSON has a `quantity` property, and its value is `null`. At the JSON syntax level, these two documents are different.

With a mutable bean having a no-arg constructor:

- If Jackson does not encounter the `quantity` property, it normally does not call the setter for that property. The field retains whatever value it had after the constructor and initializers ran.
- If Jackson encounters `"quantity": null`, it handles the `null` value according to the target type and null policy. For a wrapper, the setter may be called with Java `null`. For a primitive, `null` is converted by default to the primitive default value or rejected if the corresponding feature is enabled.

Example using initializers to illustrate the difference between missing and `null`:

```java
public class MutableSettings {
    private int primitiveLimit = 5;
    private Integer wrapperLimit = 5;

    public int getPrimitiveLimit() {
        return primitiveLimit;
    }

    public void setPrimitiveLimit(int primitiveLimit) {
        this.primitiveLimit = primitiveLimit;
    }

    public Integer getWrapperLimit() {
        return wrapperLimit;
    }

    public void setWrapperLimit(Integer wrapperLimit) {
        this.wrapperLimit = wrapperLimit;
    }
}
```

If reading `{}`, the setters are not called and both fields retain the initial value `5`. If reading `{"primitiveLimit":null,"wrapperLimit":null}`, the primitive defaults to being assigned `0`, while the wrapper is assigned Java `null`. This example shows that the result depends not only on the declared type, but also on whether the property is present.

### Preserving "was sent" information

If business logic needs to distinguish "field not sent" from "field sent as `null`", you can track presence separately:

```java
import com.fasterxml.jackson.annotation.JsonSetter;

public class PatchRequest {
    private Integer quantity;
    private boolean quantityProvided;

    public Integer getQuantity() {
        return quantity;
    }

    public boolean isQuantityProvided() {
        return quantityProvided;
    }

    @JsonSetter("quantity")
    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
        this.quantityProvided = true;
    }
}
```

With a bean having a setter as above:

```java
PatchRequest absent = mapper.readValue("{}", PatchRequest.class);
PatchRequest explicitNull = mapper.readValue(
        "{\"quantity\":null}",
        PatchRequest.class
);

System.out.println(absent.isQuantityProvided());       // false
System.out.println(explicitNull.isQuantityProvided()); // true
System.out.println(explicitNull.getQuantity() == null);// true
```

The setter is only invoked when the property is present under normal configuration. If the application enables a null policy such as `Nulls.SKIP`, the setter may not be called for `null` values; in that case, the presence flag no longer reflects the input intent as in the example. Choose a null policy that matches your presence-tracking approach.

Another option is to read into a `JsonNode` first, use `has(...)` and `hasNonNull(...)` to identify the state, and then map or update the model. For `PATCH` requests, keeping presence and value separate is often more important than merely using a wrapper.

## 6. Handling Null with `@JsonSetter` and `Nulls`

Jackson allows defining how explicit `null` values are handled per property using `@JsonSetter` and the `Nulls` enum.

| Policy | Meaning when property receives JSON null |
|---|---|
| `Nulls.SET` | Assigns `null` in the normal way; this is the common default behavior for reference properties |
| `Nulls.SKIP` | Skips assigning the property; the object's existing value is retained |
| `Nulls.FAIL` | Throws an error when encountering `null` |
| `Nulls.AS_EMPTY` | Uses the empty value as defined by the target type's deserializer |
| `Nulls.DEFAULT` | Uses the default null policy of the mapper/property |

Example of rejecting `null` for a required property:

```java
import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;

public class CreateOrderRequest {
    @JsonSetter(nulls = Nulls.FAIL)
    private Integer quantity;

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
```

When JSON contains `"quantity": null`, Jackson rejects that value. However, `Nulls.FAIL` does not turn a missing property into an error by itself; if the JSON is `{}`, the null handler is not invoked because no `null` value was supplied. Checking property presence is a separate requirement.

Example of skipping `null` to keep the existing value:

```java
public class UpdatePreferences {
    @JsonSetter(nulls = Nulls.SKIP)
    private Integer pageSize = 20;

    public Integer getPageSize() {
        return pageSize;
    }

    public void setPageSize(Integer pageSize) {
        this.pageSize = pageSize;
    }
}
```

When reading `{"pageSize":null}`, Jackson skips the assignment and `pageSize` retains `20`. When reading `{"pageSize":50}`, the value becomes `50`. When reading `{}`, the property is also unassigned so the initial value remains `20`.

`Nulls.AS_EMPTY` depends on the deserializer's definition of "empty". For collections, it usually creates an empty collection; for other types, the result depends on the type and deserializer. Do not assume it always equals `0` or an empty string for every type.

## 7. Distinguishing Property Null from Collection Element Null

A collection property can receive `null` in two different places:

1. The collection property itself is `null`: `"tags": null`.
2. The collection exists, but an element inside it is `null`: `"tags": ["java", null]`.

`@JsonSetter` provides both `nulls` and `contentNulls` to control those two levels:

```java
public class TagRequest {
    @JsonSetter(nulls = Nulls.AS_EMPTY, contentNulls = Nulls.FAIL)
    private List<String> tags;

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
```

With this configuration, `"tags": null` is handled by the property's null policy and requests the list deserializer's empty value. Meanwhile, `"tags": ["java", null]` is rejected because the `null` element violates `contentNulls = Nulls.FAIL`.

When designing a schema, decide separately whether a collection may be absent, may be `null`, may be empty, or may contain `null` elements. These are four distinct data states.

## 8. Null in Constructors and Java Records

With a record or a class using a constructor-based creator, Jackson passes property values into the constructor instead of creating an empty object and calling setters. Therefore, features for creator properties are especially useful:

- `FAIL_ON_MISSING_CREATOR_PROPERTIES`: rejects if a creator parameter is not supplied.
- `FAIL_ON_NULL_CREATOR_PROPERTIES`: rejects if a creator parameter receives a `null` value.
- `FAIL_ON_NULL_FOR_PRIMITIVES`: rejects JSON `null` when the target value is a primitive.

Example:

```java
public record Shipment(String trackingCode, Integer packageCount) {
}

ObjectMapper strictMapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .build();
```

With this configuration, every creator property must be provided and must not be `null`. This can be suitable for a record representing a business command requiring complete data. If a component is allowed to be optional, do not enable mandatory policies globally without care; choose an appropriate configuration or use a different DTO for that request type.

For a record with a primitive component, the component cannot hold Java `null` after creation. If an unknown or unprovided state is needed, consider using a wrapper such as `Integer` or `Boolean`, while separately deciding how to handle missing properties.

## 9. Serialization: Is Null Written to JSON?

On the serialization side, primitives cannot be `null` and therefore always have a value to write, such as `0` or `false`. Wrappers can be `null`. By default, Jackson typically writes wrapper properties with a `null` value as JSON `null`:

```java
public class Profile {
    private Integer age;
    private Boolean active;

    public Integer getAge() {
        return age;
    }

    public void setAge(Integer age) {
        this.age = age;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

If both wrappers are `null`, the JSON typically looks like:

```json
{"age":null,"active":null}
```

If you want to omit `null` properties from the output, you can use `@JsonInclude`:

```java
import com.fasterxml.jackson.annotation.JsonInclude;

@JsonInclude(JsonInclude.Include.NON_NULL)
public class Profile {
    private Integer age;
    private Boolean active;
    // getters/setters
}
```

Or configure it on the mapper:

```java
ObjectMapper mapper = JsonMapper.builder()
        .serializationInclusion(JsonInclude.Include.NON_NULL)
        .build();
```

`NON_NULL` only affects serialization: properties with a Java `null` value will not be written to JSON. It does not change how Jackson accepts JSON `null` during deserialization. Therefore, do not use `NON_NULL` as a way to validate input.

For primitives, `NON_NULL` does not remove default values such as `0` or `false` because primitives cannot be `null`. If the goal is to omit default values, consider another inclusion policy such as `NON_DEFAULT`, keeping in mind that such a policy can also omit valid values that happen to match the default. Choose according to the response contract.

## 10. Primitive or Wrapper: Choosing Based on Data Semantics

There is no rule that wrappers are always better than primitives or vice versa. Choose the type based on the value domain and the meaning of the missing state:

| Requirement | Commonly suitable type | Reason |
|---|---|---|
| Value always exists and has no unknown state | `int`, `long`, `boolean` | Compact, non-nullable, and clearly indicates a value is always present |
| Value may not be provided | `Integer`, `Long`, `Boolean` | Can represent Java `null` |
| Need to distinguish missing from explicit `null` | Wrapper plus presence flag, setter tracking, or `JsonNode` | A standalone wrapper usually cannot preserve this distinction |
| Required component in constructor/record | Primitive or wrapper with strict creator features/validation | Can reject missing/null according to the contract |
| `PATCH` field with rule "not sent = keep existing" | Wrapper with presence tracking or dedicated patch model | Needs to know whether the property appeared in the request |

For numeric data, `0` can be a valid value. If you use a primitive and let Jackson convert JSON `null` into `0`, the application cannot tell whether `0` was sent by the user or resulted from replacing `null`. Wrappers preserve `null`, but distinguishing "not sent" from "sent `null`" still requires additional presence information.

## 11. An Example Handling PATCH That Distinguishes Missing and Null

Suppose an API allows clients to update `displayName` and `age`:

- `displayName` not sent: keep current name.
- `displayName: null` sent: request to clear name if business rules allow.
- A string sent: update name.
- `age` not sent: keep current age.
- `age: null` sent: request to clear age or report an error per the contract.
- A number sent: update age.

A simple DTO can retain presence state as follows:

```java
public class ProfilePatch {
    private String displayName;
    private boolean displayNameProvided;
    private Integer age;
    private boolean ageProvided;

    @JsonSetter("displayName")
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
        this.displayNameProvided = true;
    }

    @JsonSetter("age")
    public void setAge(Integer age) {
        this.age = age;
        this.ageProvided = true;
    }

    public String getDisplayName() {
        return displayName;
    }

    public boolean isDisplayNameProvided() {
        return displayNameProvided;
    }

    public Integer getAge() {
        return age;
    }

    public boolean isAgeProvided() {
        return ageProvided;
    }
}
```

Service logic can rely on both `value` and `provided` information:

```java
if (patch.isDisplayNameProvided()) {
    if (patch.getDisplayName() == null) {
        profile.clearDisplayName();
    } else {
        profile.rename(patch.getDisplayName());
    }
}

if (patch.isAgeProvided()) {
    if (patch.getAge() == null) {
        profile.clearAge();
    } else {
        profile.changeAge(patch.getAge());
    }
}
```

The example assumes the API allows clearing both fields. If business rules do not allow it, the `null` branch should return a validation error instead of calling a clear method. The core point is that the DTO preserves the "field was sent" intent before update logic decides the action.

## 12. Practical Guidelines

- Use primitives when a value always exists and the type's default has clear meaning.
- Use wrappers when you need to represent `null` or an unset state.
- Enable `FAIL_ON_NULL_FOR_PRIMITIVES` if JSON `null` into a primitive must be rejected.
- For constructors/records, consider `FAIL_ON_MISSING_CREATOR_PROPERTIES` and `FAIL_ON_NULL_CREATOR_PROPERTIES` according to the data contract.
- Use `@JsonSetter(nulls = ...)` to control `null` at a property; use `contentNulls` for `null` inside collections.
- Do not confuse explicit `null` with an absent property; use presence tracking or tree reading when business logic needs to distinguish them.
- Remember that `@JsonInclude(NON_NULL)` affects JSON writing, not input validation during reading.
- Test normal values, `0`/`false`, `null`, missing properties, and wrong types using intentional sample data.

## 13. Conclusion

When Jackson maps JSON `null` to a primitive type, by default it typically uses the corresponding primitive value such as `0` or `false`; enable `FAIL_ON_NULL_FOR_PRIMITIVES` to reject this case. With wrapper types such as `Integer` or `Boolean`, JSON `null` is represented by Java `null`. An absent property is a separate state: a bean can retain its initializer or default value because Jackson does not assign that property. If you need to distinguish missing from explicit `null`, track presence using setters, a patch DTO, or `JsonNode`. `@JsonSetter` policies, creator features, and `@JsonInclude` allow controlling each direction of mapping, but should be chosen based on the data contract rather than enabled mechanically by default.
