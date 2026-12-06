# Configuring Visibility and Scope of Mapped Properties

When Jackson converts a Java object into JSON or reads JSON to create an object, it must decide **which properties of the Java type are recognized** and **whether each property is used for reading, writing, or both**. These two decisions are related, but they are not the same.

- **Visibility** controls which fields, getters, setters, and constructors/factory methods Jackson automatically detects.
- **Property access** controls whether an already-recognized property is serialized to JSON, deserialized from JSON, or both.

Understanding this distinction helps you design JSON that matches your contract, control sensitive data, and avoid overly broad configuration changes that affect other classes in the application.

## 1. How does Jackson recognize Java properties?

Jackson Databind does not simply take every field in a class and turn it into JSON. It performs introspection to find members that can represent data properties.

The members typically considered include:

- **Field:** a member variable of the class, for example `private String email`.
- **Getter:** a method that reads a value, for example `getEmail()`.
- **Is-getter:** a method that reads a boolean value by convention, for example `isActive()`.
- **Setter:** a method that accepts a value, for example `setEmail(String email)`.
- **Creator property:** a constructor or factory method parameter used to instantiate the object, such as a parameter of a constructor annotated with `@JsonCreator`.

Example:

```java
public class Customer {
    private String name;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Jackson can recognize `name` through the getter and setter. The getter supports the serialization direction because it provides the value from the Java object. The setter supports the deserialization direction because it allows assigning the value read from JSON into the object.

A field, getter, and setter with the same logical name are usually merged into **one property** in Jackson's model. Thus, the class above usually produces a single JSON field `name`, rather than three separate fields named after the field, getter, and setter.

```json
{
  "name": "An"
}
```

The default detection rules depend on the member type and the mapper version/configuration. Under typical configurations, public getters are recognized for writing, suitable setters are recognized for reading, and fields are evaluated according to the mapper's visibility rules. If you need to rely directly on private fields or alter these rules, you can configure visibility.

## 2. Visibility: controlling which members are auto-detected

Jackson provides `JsonAutoDetect.Visibility` to describe the acceptable visibility level when auto-detecting each kind of member.

Commonly used values:

| Value | Meaning |
| --- | --- |
| `ANY` | Accepts all access levels, including private, protected, and public. |
| `NON_PRIVATE` | Accepts all levels except private. |
| `PROTECTED_AND_PUBLIC` | Accepts only protected and public. |
| `PUBLIC_ONLY` | Accepts only public members. |
| `NONE` | Do not auto-detect members of the configured kind. |
| `DEFAULT` | Uses Jackson's default rule for that kind of member. |

You can configure visibility separately for fields, getters, is-getters, setters, and creators. This is important because a class might want to read data via setters while writing data via getters, or use fields directly for both directions.

### 2.1. Configuring visibility on a class with JsonAutoDetect

If a Java type needs custom rules, you can declare `@JsonAutoDetect` on the class:

```java
import com.fasterxml.jackson.annotation.JsonAutoDetect;

@JsonAutoDetect(
        fieldVisibility = JsonAutoDetect.Visibility.ANY,
        getterVisibility = JsonAutoDetect.Visibility.NONE,
        isGetterVisibility = JsonAutoDetect.Visibility.NONE,
        setterVisibility = JsonAutoDetect.Visibility.NONE
)
public class InternalCustomer {
    private String name;
    private boolean active;
}
```

With this configuration, Jackson auto-detects fields at all access levels, including `private`, while not auto-detecting getters, is-getters, or setters. Recognized fields can be used for reading/writing according to the accessibility Jackson establishes.

This approach is useful when working with data types without getters/setters or when you want to model data using fields. However, consider the scope carefully because allowing access to all fields can bring internal data into the mapping process.

### 2.2. Configuring visibility on ObjectMapper

If you want to apply the rule to all types processed by a mapper, you can configure it on `ObjectMapper`:

```java
import com.fasterxml.jackson.annotation.JsonAutoDetect;
import com.fasterxml.jackson.annotation.PropertyAccessor;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

mapper.setVisibility(
        PropertyAccessor.FIELD,
        JsonAutoDetect.Visibility.ANY
);
```

The setting above changes the mapper's field auto-detection rule. Getter, setter, and creator rules remain according to their existing configurations.

If you want to disable auto-detection for other accessors and rely only on fields, you can set each group explicitly:

```java
mapper.setVisibility(PropertyAccessor.ALL, JsonAutoDetect.Visibility.NONE);
mapper.setVisibility(PropertyAccessor.FIELD, JsonAutoDetect.Visibility.ANY);
```

When `ALL` is set to `NONE`, the mapper stops auto-detecting accessor groups by visibility rules; fields are then re-enabled with `ANY`. Explicit annotations such as `@JsonProperty` can still participate in the property model according to Jackson's introspection rules.

Do not set field visibility to `ANY` on a global mapper just because one DTO needs to read private fields. It can cause many other classes to start exposing internal fields in JSON. If the rule is only meant for one type, consider `@JsonAutoDetect` on that type or a separate mapper with a clear scope.

## 3. Property access: determining read and write directions

After Jackson recognizes a property, the application also needs to decide in which direction that property is allowed to be used.

In the `@JsonProperty` annotation, the `access` attribute accepts values from `JsonProperty.Access`:

| Value | During serialization Java → JSON | During deserialization JSON → Java |
| --- | --- | --- |
| `AUTO` | Follows standard detection rules and configuration | Follows standard detection rules and configuration |
| `READ_ONLY` | Can output the value from the Java object to JSON | Does not accept a value from JSON to assign to the property |
| `WRITE_ONLY` | Does not output the property to JSON | Can accept a value from JSON to assign to the property |
| `READ_WRITE` | Allows both directions | Allows both directions |

The names `READ_ONLY` and `WRITE_ONLY` should be understood from Jackson's data flow perspective: `READ_ONLY` means Jackson only reads the value from the object to write JSON; `WRITE_ONLY` means Jackson only writes the value from JSON into the object.

### 3.1. READ_ONLY: output-only data

For example, an identifier generated by the server and returned to the client. The client must not use a JSON request to overwrite this identifier:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public class AccountResponse {
    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    private String id;

    private String displayName;

    public AccountResponse(String id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

When serializing `AccountResponse`, `id` can appear in the JSON response. When deserializing JSON into this type, the `id` value in the input is not used to assign to that property. The server still controls the identifier value through the constructor or internal logic.

### 3.2. WRITE_ONLY: input-only data

For example, an account registration request needs to receive a password from the client, but the response must not return the password:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public class RegistrationRequest {
    private String username;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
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

When reading the JSON request, Jackson can assign `password` into the object. When serializing this object, the `password` property is omitted from JSON. In real applications, the password still must be handled securely in the business layer, such as hashing the password before storing it; `WRITE_ONLY` only controls JSON mapping direction and does not protect data in memory or the database by itself.

### 3.3. READ_WRITE and AUTO

`READ_WRITE` allows the property to participate in both serialization and deserialization. This is the appropriate behavior for most regular data properties.

`AUTO` is the default mode, letting Jackson decide based on visibility, recognized accessors, other annotations, and mapper configuration. Unless there are special requirements, you usually do not need to write `access = AUTO` explicitly.

## 4. Visibility and property access do not replace each other

These two concepts solve two different steps:

1. Visibility decides whether Jackson auto-detects a field/getter/setter/creator.
2. Property access decides in which direction the property is mapped after it has been recognized.

For example, a private field might not be auto-detected under current visibility. Adding `@JsonProperty(access = WRITE_ONLY)` describes the property's access direction, but you should not assume that every private field automatically becomes visible in every configuration. To ensure a property is recognized, use an appropriate accessor, an explicit `@JsonProperty`, or a matching visibility configuration.

Conversely, setting field visibility to `ANY` only helps Jackson auto-detect fields. That does not automatically turn all fields into `READ_ONLY` or `WRITE_ONLY`; mapping direction still follows property access rules and related metadata.

This can be summarized with a matrix:

| Question | Controlling Mechanism |
| --- | --- |
| Does Jackson automatically find private fields? | `JsonAutoDetect` / `ObjectMapper` visibility |
| Is the property written out to JSON? | Serialization rules, `JsonProperty.Access`, ignore, and related settings |
| Is the property accepted from JSON? | Deserialization rules, `JsonProperty.Access`, creator/setter/field, and related settings |
| What name is the property given in JSON? | `@JsonProperty`, naming strategy, and related metadata |

## 5. @JsonIgnore, @JsonInclude, and JsonView have different roles

When controlling property scope, you may encounter several similar-sounding annotations with different goals:

- `@JsonIgnore` marks a property to be ignored during mapping according to ignore rules.
- `@JsonProperty(access = ...)` specifies the read/write direction of a property.
- `@JsonInclude` controls the condition under which a value is included in JSON during serialization, such as only writing non-null properties. It does not determine whether a field is recognized or deserialized.
- `@JsonView` selects the group of properties included or read according to the corresponding view when the operation uses that view.
- `@JsonAutoDetect` controls auto-detection of class members.

For example, `@JsonInclude(Include.NON_NULL)` can cause an already-recognized property whose value is currently null to be omitted from JSON. This differs from `@JsonIgnore`, which marks a property to be ignored under ignore rules. Do not use `@JsonInclude` as a mechanism to protect sensitive fields.

## 6. Choosing the right configuration scope

Prefer the narrowest scope that satisfies the requirement:

| Need | Suitable Approach |
| --- | --- |
| One DTO needs to read private fields | `@JsonAutoDetect` on the DTO or explicit `@JsonProperty` |
| All types share a field-based rule | Configure visibility on a dedicated mapper, or a global mapper if that is truly an application-wide policy |
| One property may only be output in responses | `@JsonProperty(access = READ_ONLY)` |
| One property may only be accepted from requests | `@JsonProperty(access = WRITE_ONLY)` |
| One property needs to be ignored completely | `@JsonIgnore` or an appropriate ignore mechanism |
| Only omit null values when writing JSON | `@JsonInclude` |
| Responses have different sets of fields | Separate DTOs or `@JsonView` with clearly configured views |

For public APIs, separate DTOs for requests and responses usually make data contracts clearer than using a single entity with many access rules. `READ_ONLY` and `WRITE_ONLY` are very useful, but they should not replace proper model design or business validation.

## 7. Checklist when configuring

When a property does not appear or is not assigned as expected, check in order:

1. Does Jackson recognize the property? Check fields, getters, setters, creators, and visibility.
2. Is the property ignored or restricted by `JsonProperty.Access`?
3. Does the JSON name match the property name after applying `@JsonProperty` or the naming strategy?
4. Is the value excluded from the output due to `@JsonInclude` or a filter?
5. Does the read/write operation use a JSON View or a reader/writer with custom configuration?
6. Does the application's actual mapper have a different configuration from the mapper in your test snippet?

Especially in Spring Boot, controllers usually use a framework-configured mapper. A test snippet creating `new ObjectMapper()` might not accurately reflect the mapper used by the HTTP message converter. When investigating API issues, inspect the actual mapper and converter configuration.

## 8. Key takeaways

- Visibility controls auto-detection of fields, getters, setters, and creators.
- Property access controls whether a property is used in serialization, deserialization, or both.
- `@JsonAutoDetect` and mapper visibility settings answer whether Jackson sees a Java member.
- `@JsonProperty(access = READ_ONLY/WRITE_ONLY)` controls the mapping direction of an already-recognized property.
- `@JsonIgnore`, `@JsonInclude`, and `@JsonView` serve different purposes; choose the right annotation rather than treating them as interchangeable.
- For sensitive data, design clear DTOs and API contracts. Annotations control JSON mapping; they do not replace security and business logic.

When configuring a property, determine three things separately: how Jackson finds the property, which direction the property is allowed to flow, and under what name the property is represented. Separating those three questions makes Jackson configurations much easier to predict and maintain.
