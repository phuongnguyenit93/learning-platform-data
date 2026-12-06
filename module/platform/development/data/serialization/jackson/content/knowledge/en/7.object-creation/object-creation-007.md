# Mapping the Builder Pattern and Configuring Object Construction Steps

When a Java class uses the Builder Pattern, instances are typically constructed through a chain of calls like `builder().name(...).active(...).build()`. Jackson can use this exact pattern to instantiate objects when reading JSON. This approach fits immutable classes, classes with many optional properties, or classes that must validate data before full instantiation.

For Jackson to understand a builder, specify the builder class on the target type with `@JsonDeserialize(builder = ...)`, then describe method naming conventions and the build method with `@JsonPOJOBuilder`.

## 1. Why Map a Builder?

With traditional JavaBeans, Jackson usually instantiates an object using a no-arg constructor and sets each property via setters or fields:

```java
User user = new User();
user.setId(42L);
user.setName("An");
```

This is simple, but the class must allow partially populated state. In some models, we want:

- Fields to be `final`, with no public setters.
- The object to be created only once all required data is collected.
- Business invariants validated at a single point.
- Many optional properties where a multi-parameter constructor would be unwieldy.
- Separation between the data-collection step and final object construction.

The Builder Pattern addresses these needs:

```java
User user = User.builder()
    .id(42L)
    .name("An")
    .active(true)
    .build();
```

However, Jackson does not automatically infer every builder merely from a `builder()` method name. You must configure Jackson so it knows which builder class receives JSON properties and which method constructs the target object.

## 2. Two Key Annotations

Two annotations are commonly used together:

| Annotation | Package in Jackson 2.x | Role |
|---|---|---|
| `@JsonDeserialize(builder = ...)` | `com.fasterxml.jackson.databind.annotation` | Specifies the builder class used to deserialize the target type |
| `@JsonPOJOBuilder` | `com.fasterxml.jackson.databind.annotation` | Configures mutator naming conventions and the builder's final build method name |

General structure:

```java
@JsonDeserialize(builder = User.Builder.class)
public class User {
    // State and behavior of the target object

    @JsonPOJOBuilder(withPrefix = "")
    public static class Builder {
        // Methods receiving values from JSON
        public User build() {
            // Create the target object
        }
    }
}
```

Jackson executes the following flow:

```text
JSON input
    |
    v
Deserialize User
    |
    v
Instantiate User.Builder
    |
    +--> Map each JSON property to a builder mutator
    |
    v
Invoke build() method
    |
    v
Complete User instance
```

Jackson interacts with the builder while reading JSON. The target object is created only when the build method is invoked.

## 3. Complete Example with an Immutable Class

Consider a `User` class with three properties: `id`, `name`, and `active`. Fields are `final`, the class constructor is private, and there are no setters.

```java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import com.fasterxml.jackson.databind.annotation.JsonPOJOBuilder;

@JsonDeserialize(builder = User.Builder.class)
public final class User {
    private final long id;
    private final String name;
    private final boolean active;

    private User(Builder builder) {
        this.id = builder.id;
        this.name = builder.name;
        this.active = builder.active;
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public boolean isActive() {
        return active;
    }

    public static Builder builder() {
        return new Builder();
    }

    @JsonPOJOBuilder(withPrefix = "")
    public static class Builder {
        private long id;
        private String name;
        private boolean active = true;

        public Builder id(long id) {
            this.id = id;
            return this;
        }

        public Builder name(String name) {
            this.name = name;
            return this;
        }

        public Builder active(boolean active) {
            this.active = active;
            return this;
        }

        public User build() {
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException(
                    "name must not be blank"
                );
            }

            return new User(this);
        }
    }
}
```

Reading JSON with `ObjectMapper`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

String json = """
    {
      "id": 42,
      "name": "An",
      "active": true
    }
    """;

User user = mapper.readValue(json, User.class);

System.out.println(user.getId());
System.out.println(user.getName());
System.out.println(user.isActive());
```

Output:

```text
42
An
true
```

Key points to note:

1. `@JsonDeserialize(builder = User.Builder.class)` goes on the target class `User`. Jackson knows to use `Builder` when reading JSON into `User`.
2. `Builder` is a `static` nested class with a default no-arg constructor so Jackson can instantiate it.
3. The methods `id(...)`, `name(...)`, and `active(...)` receive values and return the builder itself to support a fluent API.
4. `@JsonPOJOBuilder(withPrefix = "")` tells Jackson that unprefixed methods like `name(...)` are property mutators.
5. `build()` returns the complete `User` object. Checking `name` inside `build()` ensures the constructed object satisfies the class's requirements.

No no-arg constructor or setters are needed on `User`. Jackson creates the builder, populates data into the builder, and invokes `build()`.

## 4. Configuring Method Prefixes with withPrefix

`@JsonPOJOBuilder` has a `withPrefix` attribute specifying the prefix of mutator methods.

By default, `withPrefix` is `"with"`. Therefore, a builder written like:

```java
public static class Builder {
    public Builder withId(long id) {
        this.id = id;
        return this;
    }

    public Builder withName(String name) {
        this.name = name;
        return this;
    }

    public User build() {
        return new User(this);
    }
}
```

can use the default annotation:

```java
@JsonPOJOBuilder
public static class Builder {
    // ...
}
```

If the builder uses a `set` prefix, declare:

```java
@JsonPOJOBuilder(withPrefix = "set")
public static class Builder {
    public Builder setId(long id) {
        this.id = id;
        return this;
    }

    public Builder setName(String name) {
        this.name = name;
        return this;
    }

    public User build() {
        return new User(this);
    }
}
```

If methods have no prefix, such as `id(...)` or `name(...)`, use:

```java
@JsonPOJOBuilder(withPrefix = "")
```

The `withPrefix` value must match the builder's actual convention. If Jackson looks for `withName(...)` while the class only defines `name(...)`, the property may not be detected as intended.

## 5. Configuring the Build Method Name with buildMethodName

By default, Jackson calls a method named `build` to obtain the target object. If the builder uses another name such as `create`, specify `buildMethodName`:

```java
@JsonPOJOBuilder(
    withPrefix = "set",
    buildMethodName = "create"
)
public static class Builder {
    public Builder setName(String name) {
        this.name = name;
        return this;
    }

    public User create() {
        return new User(this);
    }
}
```

Summary of configurations:

| Builder Convention | Configuration |
|---|---|
| `withName(...)` and `build()` | `@JsonPOJOBuilder` |
| `name(...)` and `build()` | `@JsonPOJOBuilder(withPrefix = "")` |
| `setName(...)` and `build()` | `@JsonPOJOBuilder(withPrefix = "set")` |
| `setName(...)` and `create()` | `@JsonPOJOBuilder(withPrefix = "set", buildMethodName = "create")` |

The completion method must return the exact object type the builder is responsible for constructing. If the name or return type mismatches, deserialization may fail when Jackson looks up or invokes the build method.

## 6. Mapping JSON Names to Builder Mutators

Builder method names do not have to match JSON key names. You can place `@JsonProperty` on a mutator to specify the canonical JSON name:

```java
@JsonPOJOBuilder(withPrefix = "")
public static class Builder {
    private String displayName;

    @JsonProperty("display_name")
    public Builder displayName(String value) {
        this.displayName = value;
        return this;
    }

    public User build() {
        return new User(displayName);
    }
}
```

If legacy names must be accepted, place `@JsonAlias` directly on the builder mutator:

```java
@JsonPOJOBuilder(withPrefix = "")
public static class Builder {
    private String displayName;

    @JsonProperty("display_name")
    @JsonAlias({"name", "full_name"})
    public Builder displayName(String value) {
        this.displayName = value;
        return this;
    }

    public User build() {
        return new User(displayName);
    }
}
```

Thus, `display_name`, `name`, and `full_name` all update the same builder value. When serializing the target object, Jackson inspects the target class's properties using its serialization metadata; alias configuration on the builder does not emit multiple names in JSON output.

Class-wide naming rules can be combined with builders, though you should test against the actual mapper and annotations. When the contract uses special names, declaring `@JsonProperty` on the mutator usually makes mapping intent clearer.

## 7. Handling Unknown JSON Properties in a Builder

If JSON contains a key for which the builder has no matching mutator, default behavior is usually governed by `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES`. Under common defaults, Jackson throws an error instead of silently ignoring unknown keys.

If the contract allows ignoring extension fields, annotate the builder with `@JsonIgnoreProperties(ignoreUnknown = true)`:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.annotation.JsonPOJOBuilder;

@JsonPOJOBuilder(withPrefix = "")
@JsonIgnoreProperties(ignoreUnknown = true)
public static class Builder {
    // Builder properties and build()
}
```

Example payload with an extra `trace_id` field that the class does not use:

```json
{
  "id": 42,
  "name": "An",
  "trace_id": "req-123"
}
```

If the builder is configured to ignore unknown properties, Jackson can still construct the object from known properties. Enable this only when the API intentionally allows extra fields; if you need to catch clients sending misspelled property names, keep strict failure enabled so contract mismatches are not hidden.

## 8. Default Values and Data Validation in build()

Builders commonly set default values for optional properties:

```java
@JsonPOJOBuilder(withPrefix = "")
public static class Builder {
    private String name;
    private boolean active = true;
    private int retryCount = 3;

    public Builder name(String name) {
        this.name = name;
        return this;
    }

    public Builder active(boolean active) {
        this.active = active;
        return this;
    }

    public Builder retryCount(int retryCount) {
        this.retryCount = retryCount;
        return this;
    }

    public Settings build() {
        if (retryCount < 0) {
            throw new IllegalArgumentException(
                "retryCount must be >= 0"
            );
        }

        return new Settings(name, active, retryCount);
    }
}
```

If JSON omits `active` or `retryCount`, the builder's initialized values remain intact. If JSON includes those keys, the corresponding mutators update the values.

Distinguish missing properties from properties with null values:

- Missing property: the mutator may not be called, so the builder default stays untouched.
- Property present with `null`: the mutator may be called with null for reference types; for primitives, behavior depends on Jackson's coercion and null-handling configuration.
- Property with a concrete value: the builder receives the value converted by Jackson to the parameter type.

Therefore, if you need to distinguish "not sent" from "explicitly sent as null", the builder can use a wrapper or an explicit state representation rather than relying solely on a reference field being null.

Place validation at object construction or inside a domain factory called by the builder. Do not assume Jackson automatically runs Bean Validation simply because it calls the build method; validation integration must be wired explicitly by the application.

## 9. Builders vs. Other Object-Creation Approaches

Jackson supports multiple ways to create objects. Choose the simplest option that satisfies the data model.

| Creation Approach | How Jackson Uses It | When It Fits |
|---|---|---|
| No-arg constructor + setters/fields | Create object then assign each property | Mutable DTOs, simple structures |
| `@JsonCreator` constructor/factory | Pass JSON values into creator parameters | Immutable classes with few parameters |
| Builder | Create builder, call mutators, then call build method | Classes with many properties, optional defaults, and construction rules |
| Record | Invoke the record's canonical constructor | Immutable DTOs with fixed data structure |

### 9.1. Compared to @JsonCreator

For classes with few properties, a creator constructor is usually more concise than a builder:

```java
public class Point {
    private final int x;
    private final int y;

    @JsonCreator
    public Point(
            @JsonProperty("x") int x,
            @JsonProperty("y") int y) {
        this.x = x;
        this.y = y;
    }

    public int getX() {
        return x;
    }

    public int getY() {
        return y;
    }
}
```

A builder becomes more valuable when a constructor would take many parameters or have many optional properties. It also provides a clear point to verify cross-property conditions before returning the final object.

### 9.2. Builders Do Not Replace Serialization Mechanisms

`@JsonDeserialize(builder = ...)` controls how Jackson reads JSON to construct the object. When writing the object out to JSON, Jackson still introspects the target class via getters, fields, annotations, and standard serialization settings.

Consequently, a class with a builder but no Jackson-recognizable getters or fields may deserialize successfully yet serialize with missing properties or no properties at all. When both directions must be supported, design serialization metadata on the target class and test it separately.

## 10. Using Lombok Builders with Jackson

If a project uses Lombok to generate builders, `@Builder` alone is usually not enough for Jackson to recognize the builder as a deserialization mechanism. Lombok provides `@Jacksonized` to connect generated builders with Jackson.

Example:

```java
import lombok.Builder;
import lombok.Value;
import lombok.extern.jackson.Jacksonized;

@Value
@Builder
@Jacksonized
public class Customer {
    long id;
    String name;
    boolean active;
}
```

- `@Builder` generates the builder API.
- `@Value` makes the class immutable with final fields and getters.
- `@Jacksonized` adds the Jackson metadata required to deserialize through the Lombok-generated builder, including the matching builder prefix configuration.

Use a Lombok version supporting `@Jacksonized` and inspect the generated annotations if the project uses custom builder settings. When builders use custom method names or prefixes, ensure Lombok's generated Jackson metadata reflects that convention.

If not using Lombok, manually configuring `@JsonDeserialize` and `@JsonPOJOBuilder` as in the earlier examples remains direct and easy to control.

## 11. Testing Builder Deserialization

Test complete JSON payloads, missing optional properties, invalid data, and serialization of the constructed object.

JUnit example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class UserBuilderTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void createsImmutableObjectFromJson() throws Exception {
        User user = mapper.readValue(
            """
            {
              "id": 42,
              "name": "An",
              "active": false
            }
            """,
            User.class
        );

        assertEquals(42L, user.getId());
        assertEquals("An", user.getName());
        assertEquals(false, user.isActive());
    }

    @Test
    void keepsBuilderDefaultWhenOptionalPropertyIsMissing()
            throws Exception {
        User user = mapper.readValue(
            """
            {
              "id": 42,
              "name": "An"
            }
            """,
            User.class
        );

        assertEquals(true, user.isActive());
    }

    @Test
    void rejectsInvalidStateAtBuildTime() {
        assertThrows(
            Exception.class,
            () -> mapper.readValue(
                """
                {"id": 42, "name": ""}
                """,
                User.class
            )
        );
    }
}
```

The third test simply illustrates that failures from the construction step propagate out of deserialization; in real tests, you can assert the exact Jackson wrapper exception around the validation error according to your version and configuration.

Add serialization tests as well to confirm the target class's getters emit JSON matching the contract. Do not only assert that `readValue` throws no exception; verify every property value and default state.

## 12. Common Mistakes When Configuring Builders

**Forgetting `@JsonDeserialize(builder = ...)`.** Jackson keeps using its default object-creation mechanism and may fail if the target class lacks a suitable constructor or setters.

**Forgetting `@JsonPOJOBuilder`.** Jackson applies default builder conventions. If the method prefix or build method name differs from defaults, methods may go unrecognized.

**Wrong `withPrefix`.** The builder uses `name(...)`, while the annotation leaves the default `with`; Jackson fails to map mutators properly. Use `withPrefix = ""` or rename methods to match the convention.

**Wrong `buildMethodName`.** The builder has `create()`, yet Jackson looks for `build()`. Declare `buildMethodName = "create"` explicitly.

**Builder cannot be instantiated by Jackson.** Ensure the builder class and its constructor have proper accessibility. A nested builder should normally be `public static` with an accessible no-arg constructor.

**Mutator does not return the builder.** Fluent builders normally return `this`; if a method returns a type incompatible with the builder model or lacks the signature Jackson recognizes, review the mutator API.

**Missing values without defaults or validation.** Primitive fields get defaults like 0/false; reference fields get null. If that is not a valid state, validate inside the build method and raise a contextual error.

**Testing only deserialization.** Builder annotations do not guarantee serialization uses the same names or includes every property. Verify serialized output from the constructed object separately.

## 13. Key Takeaways

- Place `@JsonDeserialize(builder = MyType.Builder.class)` on the target class so Jackson constructs objects through the builder.
- Use `@JsonPOJOBuilder` to configure the mutator prefix and completion method name.
- By default, builders use prefix `with` and build method `build`; unprefixed fluent methods require `withPrefix = ""`.
- Builders can hold temporary state, default values, and validation before creating an immutable object.
- `@JsonProperty` and `@JsonAlias` can be placed on mutators to map canonical or legacy JSON names.
- `@JsonDeserialize(builder = ...)` governs reading; serialization still relies on the target class's metadata.
- With Lombok, combine `@Builder` and `@Jacksonized` to generate Jackson integration metadata.
