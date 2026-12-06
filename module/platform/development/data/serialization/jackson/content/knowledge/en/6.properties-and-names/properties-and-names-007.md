# Handling Boolean Getters and Ambiguous Property Names

Jackson typically determines JSON properties from a Java class's getters, setters, fields, and constructors. For boolean properties, the getter naming convention has a common source of confusion: the method `isActive()` typically represents the JSON property `active`, whereas `getIsActive()` typically represents the property `isActive`. When fields, getters, and setters use inconsistent names, JSON can end up with unexpected names, duplicate properties, or fail to deserialize as intended.

To control the output, you need to understand Jackson's getter recognition rules, distinguish primitive `boolean` from the `Boolean` wrapper, and use annotations to declare explicit JSON names when Java conventions are not expressive enough for the data contract.

## 1. How does Jackson recognize Java properties?

In data binding, Jackson constructs logical properties from the members it recognizes on the Java class. A property can be built from:

- A getter used to read the value during serialization.
- A setter used to assign the value during deserialization.
- A field that Jackson is permitted to access.
- A constructor or factory method used to instantiate the object.
- Annotations such as `@JsonProperty`, `@JsonIgnore`, and `@JsonCreator`.

Members that represent the same property name can be merged into a single logical property. For example, field `active`, getter `isActive()`, and setter `setActive(boolean)` together describe the `active` property.

```java
public class User {
    private boolean active;

    public boolean isActive() {
        return active;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
```

Under standard JavaBeans conventions, this property has the logical name `active`. By default, JSON will use that name:

```json
{
  "active": true
}
```

Importantly, Jackson does not simply take the raw field name and put it into JSON. The property name can be derived from the getter or setter, and then adjusted by annotations, visibility, and naming strategies.

## 2. Boolean getter naming rules

JavaBeans has two common getter forms:

- Regular getter: `getX()`.
- Boolean getter: `isX()`.

For the primitive `boolean` type, Jackson recognizes the `isX()` form according to the bean convention. The `X` portion is converted into the property name following JavaBeans capitalization rules.

| Method | Typically Derived Property Name |
|---|---|
| `getName()` | `name` |
| `isActive()` returning `boolean` | `active` |
| `getActive()` | `active` |
| `getIsActive()` | `isActive` |
| `isReady()` returning `boolean` | `ready` |
| `getURL()` | `URL` |

Example:

```java
public class Device {
    public boolean isReady() {
        return true;
    }

    public boolean isOnline() {
        return false;
    }

    public boolean getIsArchived() {
        return false;
    }
}
```

The derived property names are `ready`, `online`, and `isArchived`. The `is` prefix in `isReady()` indicates a boolean getter and is stripped from the property name. In `getIsArchived()`, the getter prefix is `get`, so the remaining name portion is `IsArchived`, which is converted to `isArchived`.

### 2.1. `isActive()` does not mean JSON must have key `isActive`

This is the most common misunderstanding. The method name:

```java
public boolean isActive() {
    return active;
}
```

typically produces the property `active`, not `isActive`. If the JSON contract requires the exact key `isActive`, declare the name explicitly:

```java
public class User {
    private boolean active;

    @JsonProperty("isActive")
    public boolean isActive() {
        return active;
    }

    @JsonProperty("isActive")
    public void setActive(boolean active) {
        this.active = active;
    }
}
```

Then the JSON property name is `isActive` per the annotation. Another option is to place `@JsonProperty` on the field and keep names consistent for the accessors. Avoid placing annotations with different names on the field, getter, and setter of the same value, as this can create separate logical properties or conflicts when Jackson merges properties.

### 2.2. Initial uppercase letters and acronym rules

Jackson uses property name derivation rules similar to the JavaBeans convention. If the first two characters of the remaining name are both uppercase, they are usually preserved. Therefore:

```java
public String getURL() {
    return "https://example.com";
}

public String getName() {
    return "An";
}
```

typically produce properties `URL` and `name`. If the JSON API requires lowercase `url`, you can use `@JsonProperty("url")`:

```java
@JsonProperty("url")
public String getURL() {
    return url;
}
```

Acronym rules can also make field names and getter names look inconsistent. For data exchange DTOs, define the JSON name with an annotation when the name has a special form or must match an external API contract verbatim.

## 3. Distinguishing boolean and Boolean

Java has two types commonly used to represent state:

- `boolean`: primitive type, only `true` or `false`.
- `Boolean`: wrapper type, can be `true`, `false`, or `null`.

This difference affects getter conventions and data semantics.

### 3.1. `isX()` getter for primitive boolean

This is the familiar JavaBeans form:

```java
public class Feature {
    private boolean enabled;

    public boolean isEnabled() {
        return enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }
}
```

Jackson recognizes `isEnabled()` as a boolean getter and derives the `enabled` property.

### 3.2. `getX()` getter for Boolean wrapper

For `Boolean`, the clearest and most compatible form is `getX()`:

```java
public class Feature {
    private Boolean enabled;

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

The derived property is `enabled`, and a `null` value can represent an unknown or unprovided state.

By default, Jackson only recognizes `isX()` as a boolean getter when the return type is primitive `boolean`. The following example might not be recognized as a getter under default rules:

```java
public class Feature {
    private Boolean enabled;

    public Boolean isEnabled() {
        return enabled;
    }
}
```

If you want to use the `isEnabled()` form with a non-primitive-boolean return type, Jackson provides `MapperFeature.ALLOW_IS_GETTERS_FOR_NON_BOOLEAN`. This feature can be enabled before the mapper is used:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.configure(MapperFeature.ALLOW_IS_GETTERS_FOR_NON_BOOLEAN, true);
```

This feature changes the mapper's getter recognition rules. Enable it only when the project genuinely needs that convention and has agreed on naming; otherwise, using `getEnabled()` for `Boolean` is usually clearer.

### 3.3. Choosing a type based on business meaning

If a state has only two possibilities, `boolean` usually expresses it better. If the data can be omitted or the state is not yet determined, `Boolean` may be appropriate.

For example, in a partial update request:

```json
{
  "emailVerified": null
}
```

`null` can carry a different meaning from `false`, depending on the API contract. With primitive `boolean`, Jackson cannot store a null state in the field; the value can become the default or trigger behavior depending on configuration and target type. Therefore, choose the Java type based on data semantics, not just getter appearance.

## 4. Naming patterns that easily create unexpected properties

### 4.1. Field starts with `is`, while getter drops `is`

Example:

```java
public class Device {
    private boolean isReady;

    public boolean isReady() {
        return isReady;
    }
}
```

The getter `isReady()` is derived as the `ready` property. The field is named `isReady`, but private fields are generally not treated by Jackson as standalone properties under default visibility. The typical result is JSON using the key `ready`.

To make the code easier to read, name the field `ready`:

```java
public class Device {
    private boolean ready;

    public boolean isReady() {
        return ready;
    }

    public void setReady(boolean ready) {
        this.ready = ready;
    }
}
```

The field and accessors now represent the same `ready` property.

### 4.2. Both `isReady()` and `getIsReady()` exist

The following two methods can create two different property names:

```java
public boolean isReady() {
    return ready;
}

public boolean getIsReady() {
    return ready;
}
```

The first getter typically represents `ready`; the second typically represents `isReady`. If both are recognized by Jackson, the output can contain two properties reading the same value:

```json
{
  "ready": true,
  "isReady": true
}
```

If this is not the intended JSON contract, keep one clearly named getter or mark them explicitly with annotations. Do not create multiple accessors just to accommodate different calling styles in Java.

### 4.3. Having both isX() and getX() for the same property

A class might accidentally declare both forms:

```java
public boolean isEnabled() {
    return enabled;
}

public boolean getEnabled() {
    return enabled;
}
```

Both derive the `enabled` property. Jackson must choose a suitable getter during introspection; conflicting getters can produce confusing results or errors depending on class structure and precedence rules. A more maintainable design is to provide only one standard getter. If both are strictly required for the Java API, explicitly declare which accessor Jackson should use with annotations and test serialization/deserialization results.

### 4.4. Field and getter produce two different names

When field visibility is enabled via global configuration or annotations, an `isEnabled` field can be recognized separately while the `isEnabled()` getter creates the `enabled` property.

Example:

```java
public class Feature {
    @JsonProperty
    private boolean isEnabled;

    public boolean isEnabled() {
        return isEnabled;
    }
}
```

The annotated field can carry the JSON name `isEnabled`, while the getter derives the name `enabled`. If the two are not merged under the same logical name, the output can contain both keys or hit property conflicts.

To avoid this situation, name the field after the logical property and declare the JSON name in one consistent place:

```java
public class Feature {
    private boolean enabled;

    @JsonProperty("isEnabled")
    public boolean isEnabled() {
        return enabled;
    }

    @JsonProperty("isEnabled")
    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }
}
```

Here, the Java field is `enabled`, and the JSON name is explicitly published as `isEnabled`.

## 5. Using annotations to define the JSON contract

When Java naming conventions are not explicit enough, annotations decouple the JSON API name from internal method or field names.

### 5.1. @JsonProperty

`@JsonProperty` specifies the JSON property name:

```java
public class Account {
    private boolean active;

    @JsonProperty("is_active")
    public boolean isActive() {
        return active;
    }

    @JsonProperty("is_active")
    public void setActive(boolean active) {
        this.active = active;
    }
}
```

The JSON name is `is_active`, regardless of the Java property name derived from the getter being `active`. Using the same name on both the getter and setter makes the bidirectional intent clear.

If the field, getter, and setter are all annotated, make sure they use the same JSON name. Inconsistent annotations can cause Jackson to treat them as different properties.

### 5.2. @JsonIgnore

If an auxiliary getter is only for internal use and must not appear in JSON, you can use `@JsonIgnore`:

```java
public class Device {
    private boolean ready;

    public boolean isReady() {
        return ready;
    }

    @JsonIgnore
    public boolean getReadyForDisplay() {
        return ready;
    }
}
```

`getReadyForDisplay()` could otherwise be recognized as a getter for property `readyForDisplay`; `@JsonIgnore` excludes that property from annotation-based mapping. If asymmetric read/write behavior is needed, consider `@JsonProperty(access = ...)` instead of ignoring it completely.

### 5.3. @JsonProperty.Access

`@JsonProperty.Access` determines the access direction of a property:

```java
public class Account {
    private String username;
    private String serverGeneratedToken;

    @JsonProperty(access = JsonProperty.Access.READ_WRITE)
    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    public String getServerGeneratedToken() {
        return serverGeneratedToken;
    }

    public void setServerGeneratedToken(String token) {
        this.serverGeneratedToken = token;
    }
}
```

In the example, `WRITE_ONLY` means the property can be accepted from JSON during deserialization but is not emitted to JSON during serialization. `READ_ONLY` means it is only emitted during serialization and does not accept input values via that property. Choose the direction matching the API contract and place the annotation on the member representing the property.

### 5.4. @JsonAlias for alternative input names

If the system needs to read legacy data with multiple field names while always emitting one canonical name, `@JsonAlias` can be used for deserialization:

```java
public class Feature {
    private boolean enabled;

    @JsonProperty("enabled")
    @JsonAlias({"isEnabled", "is_enabled"})
    public boolean isEnabled() {
        return enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }
}
```

`@JsonAlias` allows accepting alternative names when reading JSON. When serializing, Jackson still uses the declared canonical property name. This is useful when evolving an API contract over time while maintaining compatibility with older payloads.

## 6. Do naming strategies alter boolean property names?

After Jackson derives the logical name from the getter, a naming strategy can convert that property name to another JSON convention. For example, `PropertyNamingStrategies.SNAKE_CASE` turns `isActive()` into property `active`, then serializes it as `active` (not `is_active`, because `is` was the getter prefix and was stripped when deriving the property).

```java
ObjectMapper mapper = new ObjectMapper();
mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);

public class User {
    private boolean active;

    public boolean isActive() {
        return active;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
```

The logical property is `active`; the naming strategy converts that logical name according to snake case rules. For names containing acronyms or explicit name annotations, verify actual behavior rather than guessing by concatenating prefixes.

The `@JsonProperty` annotation can specify the contract name directly. When an API name must stay fixed regardless of the global naming strategy, use the annotation and test both serialization and deserialization.

## 7. Lombok and tool-generated getters

If a class uses Lombok, actual getters may be auto-generated. Lombok's getter naming rules can depend on the field name, primitive/wrapper type, and `lombok.config` settings.

Example:

```java
@Getter
public class Feature {
    private boolean active;
    private Boolean archived;
}
```

Lombok typically generates a boolean-style getter for `active` and a regular getter for `archived`. Jackson only sees the methods/fields present in the compiled class and associated metadata, not the annotation author's intent.

When output contains an unexpected key, inspect the Lombok-generated code (for example using Delombok or your IDE's generated-sources view), then match the method names against Jackson's rules. Do not deduce solely from the original field name.

## 8. Troubleshooting ambiguous boolean properties

When JSON has an unexpected `isX` key, is missing a key, or contains two keys carrying the same value, investigate in order:

1. **Identify the data type.** Is the field `boolean` or `Boolean`? What type does the getter return?
2. **List actual accessors.** Find every `isX()`, `getX()`, `getIsX()`, and `setX()` in the class, including Lombok-generated methods.
3. **Derive the logical property.** Apply JavaBeans/Jackson rules: `isActive()` is usually `active`; `getIsActive()` is usually `isActive`.
4. **Check field visibility.** Determine whether private fields are recognized via annotations or visibility settings.
5. **Check annotations.** Look for `@JsonProperty`, `@JsonIgnore`, `@JsonAlias`, `@JsonGetter`, and `@JsonSetter` on fields/accessors.
6. **Check naming strategies.** Determine whether the mapper uses snake case or a custom strategy.
7. **Check read and write directions separately.** A property can be recognized differently for serialization and deserialization if accessors/annotations are inconsistent.
8. **Run a small test with the actual mapper.** Serialize an object with recognizable values and deserialize JSON with the expected key names.

Quick verification example:

```java
ObjectMapper mapper = new ObjectMapper();

Feature feature = new Feature();
feature.setEnabled(true);

String json = mapper.writeValueAsString(feature);
System.out.println(json);

Feature restored = mapper.readValue(json, Feature.class);
System.out.println(restored.isEnabled());
```

Use the exact `ObjectMapper` configured by your application when investigating framework bugs. A new mapper with default settings can behave differently from the production mapper.

## 9. DTO design principles to avoid ambiguity

- Name boolean fields after the state itself, such as `active`, `ready`, `enabled`, rather than repeating the `is` prefix in the field name.
- Use `isX()` for getters returning primitive `boolean`.
- Use `getX()` for getters returning wrapper `Boolean`, unless the project intentionally enables another rule.
- Avoid declaring both `isX()` and `getIsX()` if they represent the same state yet produce two JSON names.
- Use `@JsonProperty` when the JSON name is a fixed contract or differs from the Java name.
- Keep annotation names consistent across accessors of the same property.
- Use `@JsonAlias` when multiple legacy names must be accepted while still emitting one canonical name.
- Choose `boolean` or `Boolean` based on data semantics, especially when distinguishing `false` from `null`.

For records, builders, Lombok, or models with custom accessors, introspection rules can differ from plain JavaBeans POJOs. When using those model styles, inspect actual accessors and verify JSON with the application's mapper/configuration.

## Conclusion

The JSON name of a boolean property is derived from accessors and introspection rules, not necessarily matching the field name or method name. `isActive()` usually creates the `active` property, while `getIsActive()` usually creates the `isActive` property; `isX()` getters by default fit primitive `boolean` return types. When the JSON contract requires a different name, use `@JsonProperty` consistently, avoid duplicate accessors or field/getter combinations that create multiple logical properties, and test both serialization and deserialization with the application's actual mapper.
