# How Jackson Recognizes Fields, Getters, and Setters

When Jackson converts a Java object into JSON, it must decide which members of the class become JSON properties. When reading JSON, Jackson must in turn find a way to assign each value into the object. This is done through **property introspection**: Jackson inspects fields, getters, setters, constructors, or factory methods, and then merges the corresponding members into logical properties.

Understanding how properties are recognized helps explain why a field does not appear in JSON, why a getter creates a property even when the class has no field with the same name, or why Jackson can serialize a property but cannot deserialize it. It also helps you design clear DTOs and avoid reflection configurations that accidentally expose internal data.

The Java examples in this article mainly use the Jackson 2.x API with the `com.fasterxml.jackson.*` packages. The principles of recognizing fields, getters, and setters remain the foundation of databind; when using Jackson 3.x, update the databind packages according to the major version and check the corresponding APIs.

## 1. What is a property in Jackson?

A Jackson property is a **logical property** that the mapper can read from or write to an object. A property does not necessarily have to match a Java field.

Example:

```java
public class Customer {
    private String fullName;

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }
}
```

Jackson sees three members:

- Field `fullName`.
- Getter `getFullName()`.
- Setter `setFullName(String)`.

Together, they represent one logical property named `fullName`. During serialization, Jackson typically calls the getter to retrieve the value. During deserialization, Jackson typically calls the setter to assign the value. A private field does not automatically become an accessor by default simply because it exists; however, in appropriate cases, Jackson can infer the field as a mutator paired with an already-recognized accessor.

Example output:

```json
{
  "fullName": "Nguyen An"
}
```

The key point is that Jackson does not create three JSON keys by default for the three members. It merges them into a single property with a shared logical name.

## 2. How Jackson inspects members by role

Property introspection is not just looking up method names. Jackson checks member kind, signature, visibility, annotations, and mapper configuration rules.

### 2.1. Field

A field is a member variable of a class:

```java
public class Product {
    public String code;
    private BigDecimal price;
}
```

Under the default auto-detection rules commonly used in Jackson 2.x:

- Public fields can be recognized.
- Private, protected, or package-private fields are not automatically selected based on name alone.
- A field explicitly marked with an annotation such as `@JsonProperty` can still become a property.
- Field visibility can be changed using `@JsonAutoDetect` or mapper configuration.

A field can serve both directions. Jackson can read the value directly from the field during serialization and assign the value to the field during deserialization if the field is accessible and the configuration permits it.

Example using public fields:

```java
public class Product {
    public String code;
    public BigDecimal price;
}
```

With the default configuration, the JSON can contain both `code` and `price`:

```json
{
  "code": "P-100",
  "price": 125000.0
}
```

### 2.2. Getter

A getter is a method that takes no parameters and returns a value. Jackson recognizes two common JavaBean forms:

- Regular getter: name starts with `get`, for example `getName()`.
- Boolean is-getter: name starts with `is`, for example `isActive()`.

```java
public class Account {
    public String getOwnerName() {
        return "An";
    }

    public boolean isActive() {
        return true;
    }
}
```

The two methods above create two logical properties, `ownerName` and `active`. Jackson does not require a field with the same name. A getter can return a value computed from multiple fields, retrieved from a cache, or generated from the class's logic.

Example JSON:

```json
{
  "ownerName": "An",
  "active": true
}
```

Important recognition rules:

- `getXxx()` must take no parameters and have an appropriate return value; a `void` method is not a regular getter.
- `isXxx()` is by default for a return type of `boolean` or `Boolean`.
- `getClass()` is not treated as a regular JSON property.
- A static method is not an instance getter of an object.
- Default visibility usually requires a public getter, though this can be changed.

In Jackson 2.14 and later, `MapperFeature.ALLOW_IS_GETTERS_FOR_NON_BOOLEAN` can allow recognizing `isXxx()` methods with a non-boolean return type. This feature is disabled by default in Jackson 2.x; enable it only intentionally, such as for compatibility with a Kotlin property convention.

### 2.3. Setter

A setter is a method that takes one parameter, usually with a name starting with `set`:

```java
public class Account {
    private String ownerName;

    public void setOwnerName(String ownerName) {
        this.ownerName = ownerName;
    }
}
```

A setter provides the ability to write a value into an object during deserialization. In the default Jackson 2.x configuration, a setter can be auto-detected even when it is not public. Therefore, a package-private or protected setter can still be selected depending on visibility configuration and reflection accessibility.

A setter does not necessarily need a corresponding getter. A setter-only property can be recognized for reading JSON into an object, but it will not be emitted during serialization if there is no suitable read accessor.

Example:

```java
public class ImportRequest {
    private String source;

    public void setSource(String source) {
        this.source = source;
    }
}
```

Jackson can use `setSource()` to accept the JSON value `source`, but there is no recognized getter or field to write that value back out to JSON.

### 2.4. Constructors and factory methods

For immutable objects or classes without setters, Jackson can instantiate objects through a constructor or static factory method. This is another source of properties, often called creator properties.

```java
public class UserId {
    private final String value;

    @JsonCreator
    public UserId(@JsonProperty("value") String value) {
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
```

Here:

- `@JsonCreator` indicates the constructor used to instantiate the object.
- `@JsonProperty("value")` names the property corresponding to the constructor parameter.
- `getValue()` provides an accessor for serialization.

This approach is useful for immutable DTOs, value objects, or classes where you do not want to expose public setters. The ability to infer constructor parameter names also depends on the Jackson version, compiler metadata, and supporting modules; when a clear contract is needed, declare `@JsonCreator` and `@JsonProperty` explicitly.

## 3. Property naming rules from fields and JavaBean methods

Jackson needs to convert Java member names into logical property names before writing JSON or looking up input values.

| Java Member | Default Property |
|---|---|
| Field `firstName` | `firstName` |
| Getter `getFirstName()` | `firstName` |
| Boolean getter `isEnabled()` | `enabled` |
| Setter `setFirstName(String)` | `firstName` |
| Getter `getURL()` | Typically `url` under Jackson 2.x default rules |
| Getter `getURL()` when standard Bean naming is enabled | `URL` |

By default, Jackson uses JavaBean naming rules that have some historical differences from `java.beans.Introspector`. Specifically, `MapperFeature.USE_STD_BEAN_NAMING` is disabled by default in Jackson 2.x; when enabled, names with consecutive uppercase letters such as `getURL()` are handled according to stricter standard Bean naming rules.

Example:

```java
public class Endpoint {
    public String getURL() {
        return "https://example.test";
    }
}
```

The property name can be `url` under Jackson's default rules or `URL` when `USE_STD_BEAN_NAMING` is enabled. This is a notable difference when integrating with APIs that have uppercase acronym conventions.

## 4. How Jackson merges fields, getters, and setters into one property

Jackson groups members with the same logical name into a single property. This is why a private field can be used when a class has a public getter with the same name, or why an annotation placed on a getter can affect how a setter is handled.

Consider the class:

```java
public class Employee {
    private String department;

    public String getDepartment() {
        return department;
    }

    public void setDepartment(String department) {
        this.department = department;
    }
}
```

The `department` property has multiple accessors but represents only one value:

| Member | Common Role |
|---|---|
| `getDepartment()` | Reads the value from the object during serialization |
| `setDepartment(...)` | Assigns the value during deserialization |
| `department` | Can act as a backing mutator field if visibility/inference rules allow |

In Jackson 2.x, `MapperFeature.INFER_PROPERTY_MUTATORS` is enabled by default. If Jackson finds a visible accessor for a property, it can infer a less visible field or setter with the same logical name as a mutator for that property. This mechanism makes the JavaBean model convenient to work with, but it should not be used as a substitute for explicit configuration when designing a data contract.

Serialization and deserialization also do not have to use the same accessor:

- Serialization requires a readable accessor, usually a getter or field.
- Deserialization requires a writable accessor, usually a setter, field, or creator parameter.

Therefore, a class can succeed at serialization yet fail at deserialization. For example, a getter exists, but the class lacks a setter, suitable field, or creator that Jackson can use to populate the value.

### 4.1. Getter-only property

A getter-only property can still appear in JSON:

```java
public class Report {
    public String getStatus() {
        return "READY";
    }
}
```

When serializing, Jackson can produce:

```json
{
  "status": "READY"
}
```

However, when deserializing, Jackson has no general way to assign a different value to this property. A common exception in Jackson 2.x is a getter that returns an already-initialized collection or map: with `MapperFeature.USE_GETTERS_AS_SETTERS` enabled by default, Jackson can call the getter and add elements to the existing collection/map. This is a special mechanism and should not be generalized to mean that all getter-only properties are writable.

### 4.2. Setter-only property

A setter-only property can accept input data without necessarily appearing in the output JSON:

```java
public class SecretInput {
    private String token;

    public void setToken(String token) {
        this.token = token;
    }
}
```

If you need to explicitly model a property that is only accepted from JSON, you can use `@JsonProperty(access = JsonProperty.Access.WRITE_ONLY)` instead of relying on the absence of a getter. The annotation clarifies intent and depends less on the current structure of the class.

## 5. Visibility: which fields/getters/setters are auto-detected?

Visibility determines which members are eligible for Jackson to recognize automatically. You should distinguish between **auto-detection** and **reflection accessibility**: a member that is not auto-detected under default visibility can still be selected when explicitly annotated or when visibility is expanded.

In Jackson 2.x, common defaults are:

| Accessor Type | Default Auto-Detection Rule |
|---|---|
| Field | Public fields |
| Getter `getXxx()` | Public getters |
| Is-getter `isXxx()` | Public, returning `boolean`/`Boolean` |
| Setter `setXxx(value)` | Setters can be detected regardless of visibility |
| Creator | Separate rules apply for constructors/factory methods |

These rules can be changed at the class level using `@JsonAutoDetect`, or at the mapper level using `setVisibility(...)` in Jackson 2.x.

### 5.1. Using @JsonAutoDetect for a class

If you want Jackson to work directly with all fields, including private ones, you can configure:

```java
import com.fasterxml.jackson.annotation.JsonAutoDetect;

@JsonAutoDetect(
        fieldVisibility = JsonAutoDetect.Visibility.ANY,
        getterVisibility = JsonAutoDetect.Visibility.NONE,
        isGetterVisibility = JsonAutoDetect.Visibility.NONE,
        setterVisibility = JsonAutoDetect.Visibility.NONE
)
public class InternalConfig {
    private String region;
    private boolean enabled;
}
```

The visibility levels have the following meanings:

| Value | Meaning |
|---|---|
| `ANY` | Detects members at any access level |
| `NON_PRIVATE` | Detects non-private members |
| `PROTECTED_AND_PUBLIC` | Protected and public only |
| `PUBLIC_ONLY` | Public only |
| `NONE` | Do not auto-detect that kind of member |
| `DEFAULT` | Use the current default visibility configuration |

Using `ANY` for fields makes it possible to serialize/deserialize private fields without getters/setters. However, it also makes every eligible field part of the JSON contract. When an internal field is added to the class, the exchanged data can change unintentionally. Therefore, field-based visibility is better suited for tightly controlled DTOs; it should not be enabled globally across an application if entities contain many internal states.

### 5.2. Configuring visibility on a mapper in Jackson 2.x

If you want to apply the rules across an entire mapper, you can use:

```java
ObjectMapper mapper = new ObjectMapper();

mapper.setVisibility(PropertyAccessor.FIELD, JsonAutoDetect.Visibility.ANY);
mapper.setVisibility(PropertyAccessor.GETTER, JsonAutoDetect.Visibility.NONE);
mapper.setVisibility(PropertyAccessor.IS_GETTER, JsonAutoDetect.Visibility.NONE);
mapper.setVisibility(PropertyAccessor.SETTER, JsonAutoDetect.Visibility.NONE);
```

This configuration makes the mapper use fields as automatic accessors and disables auto-detection of getters/setters. Consider the impact on all classes processed by the mapper, including library classes and nested types.

If only one class needs different visibility, `@JsonAutoDetect` is usually easier to scope. If a project shares one mapper across many contracts, avoid overly broad global visibility settings.

## 6. Using annotations to specify properties explicitly

Annotations help Jackson understand application intent when JavaBean conventions are not clear enough.

### 6.1. @JsonProperty: naming and marking a property

`@JsonProperty` can be used on a field, getter, setter, or constructor parameter. It can mark a member as a property and specify the external name:

```java
public class User {
    @JsonProperty("user_id")
    private Long id;

    @JsonProperty("display_name")
    public String getName() {
        return name;
    }

    private String name;
}
```

When serializing, the JSON names of the marked properties are `user_id` and `display_name`. An annotation on a private field can also cause the field to be recognized even if default field visibility does not auto-select it.

When the same property has multiple accessors, keep the explicit name consistent or place the annotation where it clearly expresses the contract. Avoid placing different names on the field/getter/setter unless you intentionally want separate properties.

### 6.2. @JsonGetter and @JsonSetter

These two annotations clarify method roles:

```java
public class User {
    private String displayName;

    @JsonGetter("display_name")
    public String display() {
        return displayName;
    }

    @JsonSetter("display_name")
    public void updateDisplayName(String value) {
        this.displayName = value;
    }
}
```

The example shows that methods do not need names following the JavaBean convention if they are explicitly annotated. `@JsonGetter` designates the method that provides the value during serialization; `@JsonSetter` designates the method that receives the value during deserialization.

### 6.3. @JsonIgnore and read/write access

`@JsonIgnore` can exclude a property from data binding:

```java
public class User {
    private String username;

    @JsonIgnore
    public String getPasswordHash() {
        return passwordHash;
    }

    private String passwordHash;
}
```

An annotation placed on one accessor usually affects the entire logical property, including corresponding accessors. This is important to remember when a field, getter, and setter belong to the same property.

If you need a property to be read-only or write-only from the JSON perspective, use `@JsonProperty(access = ...)`:

```java
public class RegistrationRequest {
    private String username;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String password;

    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    private Long generatedId;
}
```

- `READ_ONLY`: Jackson can output the property from the object to JSON, but does not accept that value from input JSON.
- `WRITE_ONLY`: Jackson accepts the property from input JSON, but does not output it during serialization.
- `READ_WRITE`: allows both directions.
- `AUTO`: lets Jackson apply the default rules.

For example, a password is usually input data and must not be echoed back in the response. A server-generated ID can be read-only data from the client's perspective.

## 7. Renaming properties with a naming strategy

Auto-detection produces the initial logical name, while a naming strategy translates that name to the convention of the data exchange format.

For example, Java uses camelCase:

```java
public class UserProfile {
    private String firstName;
    private String lastName;
}
```

If the API requires snake_case, you can configure:

```java
ObjectMapper mapper = JsonMapper.builder()
        .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
        .build();
```

The resulting JSON names will be:

```json
{
  "first_name": "An",
  "last_name": "Nguyen"
}
```

It can be applied at the class level with `@JsonNaming`:

```java
@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public class UserProfile {
    private String firstName;
    private String lastName;
}
```

When a specific name is needed that differs from the naming strategy, use `@JsonProperty("...")` to specify the external property name. In Jackson 2.x, an explicitly specified name is usually not transformed again by the naming strategy, unless `MapperFeature.ALLOW_EXPLICIT_PROPERTY_RENAMING` is enabled.

Do not confuse naming strategy with visibility: a naming strategy only renames properties that have already been recognized; it does not turn a private field that is not auto-detected into a property.

## 8. Combined example: one property across both directions

Consider the following DTO:

```java
public class CustomerRequest {
    private String firstName;
    private String email;
    private String password;

    public String getFirstName() {
        return firstName;
    }

    public void setFirstName(String firstName) {
        this.firstName = firstName;
    }

    @JsonProperty("email_address")
    public String getEmail() {
        return email;
    }

    @JsonProperty("email_address")
    public void setEmail(String email) {
        this.email = email;
    }

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    public String getPassword() {
        return password;
    }

    public void setPassword(String password) {
        this.password = password;
    }
}
```

You can configure a mapper with snake_case for the remaining properties:

```java
ObjectMapper mapper = JsonMapper.builder()
        .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
        .build();
```

For an object with `firstName = "An"`, `email = "an@example.test"`, and `password = "secret"`, the output JSON can be:

```json
{
  "first_name": "An",
  "email_address": "an@example.test"
}
```

The `password` property does not appear because it is marked `WRITE_ONLY`. During deserialization, Jackson still accepts the password value from JSON and calls the corresponding setter. `email_address` is explicitly named, while `firstName` is converted by the naming strategy to `first_name`.

This example illustrates three separate steps: Jackson recognizes accessors, merges accessors into a logical property, and then applies naming and read/write access to that property.

## 9. Special cases to be aware of

### 9.1. Computed getters can become unexpected properties

A method like `getDisplayLabel()` can be recognized as a property even without a corresponding field:

```java
public String getDisplayLabel() {
    return code + " - " + name;
}
```

If this is derived data that you do not want included in JSON, mark it with `@JsonIgnore` or use a separate DTO. Do not assume Jackson only serializes declared fields.

### 9.2. Overloaded setters

A class with multiple methods sharing the same name but taking different parameter types can make it difficult for Jackson to choose a mutator:

```java
public void setAmount(BigDecimal amount) { ... }
public void setAmount(String amount) { ... }
```

When overloading is necessary, clearly declare the data type and appropriate annotations; better yet, keep a single unambiguous setter for one JSON property. If multiple input conversions are needed, use a custom deserializer to express the rules explicitly.

### 9.3. Collection getter without a setter

For an already-initialized collection:

```java
public class Cart {
    private final List<String> items = new ArrayList<>();

    public List<String> getItems() {
        return items;
    }
}
```

Jackson 2.x can use the getter to obtain the existing collection and add elements from JSON if `USE_GETTERS_AS_SETTERS` is enabled. If the collection is immutable or the getter returns a copy, this approach is not suitable. When exact control is needed, provide an explicit setter or creator.

### 9.4. Java records

Records do not use getters following the JavaBean convention. A component `name` generates an accessor `name()`, not `getName()`. Jackson supports records in modern versions; during deserialization, the mapper uses the canonical constructor along with component names. For systems using older Jackson versions, check the minimum version and specific record behavior before adopting it.

### 9.5. Lombok and generated code

If Lombok generates `getName()` and `setName(...)`, Jackson typically sees the bytecode methods like normal Java methods. However, where annotations are copied or not copied by Lombok can affect introspection results. When a property disappears after adding Lombok or changing annotations, inspect the bytecode and annotation target configuration rather than looking only at the source field.

## 10. How to diagnose a property that does not appear or cannot be read

When a property does not appear in JSON or Jackson reports that it cannot assign a value, check in order:

1. **Member name:** does the method match `getXxx()`, `isXxx()`, `setXxx(...)`? Does the getter have parameters or return `void`? Does the is-getter return `boolean`/`Boolean`?
2. **Visibility:** does the field/getter/setter meet default visibility or is it opened by `@JsonAutoDetect`/mapper configuration?
3. **Property merging:** do the field, getter, and setter share the same logical name? Are there conflicting naming annotations or overloaded setters?
4. **Annotations:** are `@JsonIgnore`, `@JsonProperty(access=...)`, `@JsonInclude`, or mix-ins affecting the property?
5. **Operation direction:** does the error occur during serialization or deserialization? Does the property have a corresponding read accessor or write mutator?
6. **Naming strategy:** does the JSON use camelCase, snake_case, or a name specified by `@JsonProperty`? Does the input name match the external property name?
7. **Actual mapper configuration:** which mapper is the application using? Does the framework-created mapper have a different configuration from a manually created mapper? Was the mapper finished being configured before use?

You can enable logging or write a small test to verify the actual JSON:

```java
@Test
void shouldSerializeCustomer() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    Customer customer = new Customer();
    customer.setFullName("Nguyen An");

    String json = mapper.writeValueAsString(customer);

    assertThat(json).contains("\"fullName\":\"Nguyen An\"");
}
```

Tests should verify the JSON contract the application needs, rather than depending on which specific internal method Jackson called. If the property must be readable, add a deserialization test and verify the value on the object afterward.

## 11. Conclusion

Jackson recognizes properties from fields, getters, is-getters, setters, and creators based on signatures, visibility, logical names, and annotations. Members with the same logical name are merged into a single property; getters/fields usually provide the value during serialization, while setters/fields/creators assist with deserialization. Therefore, a property's readability and writability can differ.

When designing DTOs, use clear JavaBean conventions, place annotations when the JSON contract requires specific names or access permissions, and keep visibility tightly scoped. If a property disappears, identify the serialization/deserialization direction first, then inspect accessor signatures, visibility, annotations, and the actual mapper.

## References

- [Jackson Annotations — Property naming, visibility, and accessor annotations](https://github.com/FasterXML/jackson-annotations/wiki/Jackson-Annotations)
- [Jackson Databind — Mapper Features](https://github.com/FasterXML/jackson-databind/wiki/Mapper-Features)
- [Jackson 2.21 — JsonAutoDetect API](https://javadoc.io/static/com.fasterxml.jackson.core/jackson-annotations/2.21/com/fasterxml/jackson/annotation/JsonAutoDetect.html)
- [Jackson 3.1 — MapperFeature API](https://javadoc.io/static/tools.jackson.core/jackson-databind/3.1.0/tools.jackson.databind/tools/jackson/databind/MapperFeature.html)
