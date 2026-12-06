# Deserialization via No-Arg Constructor and Setters

In Jackson, a common way to create an object when reading JSON is to **call the no-argument constructor first, then assign each property through a setter**. This is the familiar JavaBean model: the class provides a constructor to create an instance and `setXxx(...)` methods to receive data.

This mechanism is suitable for mutable DTOs, request/response models, and many traditional Java classes. To use it properly, you need to understand the order in which Jackson creates objects, detects setters, converts JSON value types, and handles missing or null properties. These details determine why an object is created successfully, why a setter is not called, or why the deserialized data differs from the constructor's initial values.

## 1. JavaBean Deserialization Flow

Suppose JSON needs to be read into a `Customer` object:

```json
{
  "name": "An",
  "email": "an@example.test"
}
```

The Java class has a no-arg constructor and corresponding setters:

```java
public class Customer {
    private String name;
    private String email;

    public Customer() {
    }

    public void setName(String name) {
        this.name = name;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

When calling:

```java
ObjectMapper mapper = new ObjectMapper();
Customer customer = mapper.readValue(json, Customer.class);
```

Conceptually, Jackson performs the following steps:

1. Determine the target type as `Customer`.
2. Find a way to create an instance. In this case, the mapper chooses the no-argument constructor.
3. Call the constructor to create the initial object.
4. Read each property from JSON.
5. Find the corresponding mutator, here the setter `setName(...)` or `setEmail(...)`.
6. Convert the JSON value to the Java type of the setter parameter.
7. Call the setter to assign the value to the instance.
8. Return the populated object.

```text
JSON input
   |
   v
Select deserializer for Customer
   |
   v
Call Customer()
   |
   v
Create initial instance
   |
   +-------------------------------+
   | Read property "name"          |
   | Convert JSON string -> String |
   | Call setName("An")            |
   +-------------------------------+
   |
   +-------------------------------+
   | Read property "email"         |
   | Convert JSON string -> String |
   | Call setEmail(...)            |
   +-------------------------------+
   |
   v
Populated Customer object
```

The constructor runs before setters in this default deserialization path. Therefore, initial values set in the constructor or field initializers may remain if JSON does not provide the corresponding property; if JSON includes that property, the setter usually overwrites the initial value.

## 2. What Is the Role of the No-Arg Constructor?

A no-argument constructor (or no-arg constructor) is a constructor that takes no parameters:

```java
public Customer() {
}
```

Jackson needs a way to create an instance before assigning properties. For a mutable JavaBean, a no-arg constructor provides a simple initialization point: create the object first, then populate the data afterward.

### 2.1. Explicit Constructor vs. Java-Generated Default Constructor

If a class does not declare any constructor, the Java compiler automatically generates a no-argument constructor with the same visibility as the class:

```java
public class Customer {
    private String name;

    // Java automatically provides public Customer() if the class is public
}
```

However, if the class declares a parameterized constructor, Java no longer generates a no-arg constructor:

```java
public class Customer {
    private final String name;

    public Customer(String name) {
        this.name = name;
    }
}
```

The class above does not have a no-argument constructor. Without providing a suitable creator, Jackson cannot use the default JavaBean object-creation path. A common error looks like:

```text
Cannot construct instance of Customer:
(no Creators, like default constructor, exist)
```

If you want to use constructor + setters, declare a no-arg constructor and ensure the class has the necessary mutators:

```java
public class Customer {
    private String name;

    public Customer() {
    }

    public Customer(String name) {
        this.name = name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Having an additional parameterized constructor does not make Jackson automatically select that constructor. If you want Jackson to pass data into a parameterized constructor, that is a different creator mechanism, covered in section 9.

### 2.2. Constructor Visibility and Accessibility

A public constructor is the least surprising choice:

```java
public class Customer {
    public Customer() {
    }
}
```

Jackson can also use certain non-public constructors when creator detection and reflection accessibility allow it. The outcome depends on visibility configuration, `MapperFeature.CAN_OVERRIDE_ACCESS_MODIFIERS`, the security environment, and Java module system access restrictions.

You should not design a class assuming a private constructor will always be accessed successfully by Jackson. If a non-public constructor is intentional, configure and test it on the actual target runtime. If the class needs to be deserialized like a regular DTO, a public or accessible package/protected constructor is easier to operate.

### 2.3. What Should the Constructor Do?

Because the constructor runs before Jackson assigns properties, it should establish a safe initial state:

```java
public class ImportJob {
    private String source;
    private String status;
    private List<String> warnings = new ArrayList<>();

    public ImportJob() {
        this.status = "NEW";
    }

    public void setSource(String source) {
        this.source = source;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public void setWarnings(List<String> warnings) {
        this.warnings = warnings;
    }
}
```

In this example, the constructor sets the default status to `NEW`. If JSON lacks the `status` property, this value is preserved. If JSON contains `"status": "QUEUED"`, the setter replaces the initial value with `QUEUED`.

The constructor should not assume that JSON properties already have values. It should also not execute business logic that depends on data assigned later, because when the constructor runs, setters have not yet been called.

## 3. How Does Jackson Detect Setters?

A JavaBean setter typically starts with `set` followed by the property name and takes one parameter:

```java
public void setEmail(String email) {
    this.email = email;
}
```

The method name is converted into a property name according to JavaBean conventions. For example:

| Setter | Default Property Name |
|---|---|
| `setName(String)` | `name` |
| `setEmail(String)` | `email` |
| `setCreatedAt(Instant)` | `createdAt` |
| `setURL(String)` | Depends on the active Bean naming rules |

Jackson needs to determine whether a method is a suitable mutator, then pair it with other members of the same logical property if any exist.

### 3.1. A Setter Does Not Require a Getter

A class can provide only a setter:

```java
public class SearchRequest {
    private String keyword;

    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }
}
```

When reading JSON:

```json
{
  "keyword": "jackson"
}
```

Jackson can call `setKeyword("jackson")`. However, if the class has no readable getter or field, the property may not be output during serialization.

This is often suitable for input-only request models. If you want to express the contract more explicitly, you can use `@JsonProperty(access = JsonProperty.Access.WRITE_ONLY)`.

### 3.2. Setters Can Have Non-Public Visibility

In Jackson 2.x, default visibility rules for setters are broader than for getters and fields; JavaBean-style setters can be detected even when non-public. Still, the ability to invoke the method depends on reflection access configuration and the runtime environment.

You can adjust visibility with `@JsonAutoDetect` or mapper configuration. If a setter is private/protected and needs to work inside a Java module with strict encapsulation, verify on the actual runtime instead of relying on IDE behavior or unit tests on a non-modular classpath.

### 3.3. A Setter Can Return the Object Itself

In classic JavaBean style, setters usually return `void`. However, Jackson detects mutators primarily by naming convention and parameter signature; some fluent setters returning the object itself can still be recognized:

```java
public Customer setName(String name) {
    this.name = name;
    return this;
}
```

Even so, for readability and compatibility with other bean-introspection libraries, setters returning `void` remain the standard choice.

### 3.4. Overloaded Setters Can Cause Ambiguity

Avoid declaring multiple setters with the same name differing only in parameter type:

```java
public void setAmount(BigDecimal amount) {
    this.amount = amount;
}

public void setAmount(String amount) {
    this.amount = new BigDecimal(amount);
}
```

Jackson may have to choose one mutator among candidates for the same property. The selection result can depend on parameter types and conflict-resolution rules; if the candidates cannot be resolved, the mapper may report a definition error.

Keep a single setter with a clear type. If JSON must accept multiple input representations, write a custom deserializer or use an intermediate type with explicit conversion rules.

## 4. Mapping JSON Names to Setters

Jackson uses the logical property name to find the matching mutator. For example:

```java
public class Employee {
    private String department;

    public void setDepartment(String department) {
        this.department = department;
    }
}
```

The following JSON maps to the `setDepartment(...)` setter:

```json
{
  "department": "Engineering"
}
```

The JSON name does not have to match the method name. You can specify the external property name with `@JsonSetter` or `@JsonProperty`:

```java
public class Employee {
    private String department;

    @JsonSetter("department_name")
    public void setDepartment(String department) {
        this.department = department;
    }
}
```

Jackson then reads the `department_name` key and calls `setDepartment(...)`.

### 4.1. Aliases for Old and New Names

If an API must accept multiple input names during a transition period, you can use `@JsonAlias`:

```java
public class Employee {
    private String department;

    @JsonSetter("department_name")
    @JsonAlias({"department", "dept"})
    public void setDepartment(String department) {
        this.department = department;
    }
}
```

Alias names are accepted during deserialization. During serialization, Jackson still uses the primary property name `department_name`. `@JsonAlias` does not emit multiple output keys.

This is useful when renaming an API while maintaining compatibility with legacy payloads. Plan to remove aliases once producers have migrated to the new name.

### 4.2. Naming Strategy and Explicit Names

A mapper can apply a global naming strategy, such as camelCase to snake_case:

```java
ObjectMapper mapper = JsonMapper.builder()
        .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
        .build();
```

The setter `setCreatedAt(...)` then typically corresponds to the JSON key `created_at`. If you use `@JsonSetter("created_time")`, the explicit name determines the input name of the property. When placing annotations on multiple accessors of the same property, keep the names consistent to avoid accidentally creating separate properties or conflicts.

## 5. How Are Values Passed to a Setter?

Jackson does not pass raw JSON tokens to a setter. It first selects a deserializer for the parameter type, converts the input value to the Java type, and then calls the setter.

For example:

```java
public class Invoice {
    private BigDecimal total;
    private LocalDate dueDate;
    private List<String> tags;

    public void setTotal(BigDecimal total) {
        this.total = total;
    }

    public void setDueDate(LocalDate dueDate) {
        this.dueDate = dueDate;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
```

JSON:

```json
{
  "total": 1250.50,
  "dueDate": "2026-12-31",
  "tags": ["urgent", "online"]
}
```

For each property, Jackson converts:

| JSON | Setter Parameter Type | Java Value |
|---|---|---|
| `1250.50` | `BigDecimal` | `BigDecimal` |
| `"2026-12-31"` | `LocalDate` | `LocalDate` |
| Array of strings | `List<String>` | List containing Strings |

In Jackson 2.x, `java.time` types typically require the `jackson-datatype-jsr310` module to be on the classpath and registered with the mapper. For example:

```java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();
```

Jackson 3 builds basic Java Time support directly into databind. Configure according to the API and dependencies of the major version in use.

For collections or nested objects, Jackson recursively invokes the corresponding deserializer for each element or property before passing the constructed value to the setter. If an element fails to convert, deserialization may fail before the setter completes.

## 6. Constructors, Field Initializers, and Missing Properties

The no-arg constructor and field initializers run before Jackson assigns JSON properties. As a result, a property absent from the input usually keeps its initial value.

```java
public class JobRequest {
    private String name = "untitled";
    private int retryCount = 3;

    public JobRequest() {
    }

    public void setName(String name) {
        this.name = name;
    }

    public void setRetryCount(int retryCount) {
        this.retryCount = retryCount;
    }

    public String getName() {
        return name;
    }

    public int getRetryCount() {
        return retryCount;
    }
}
```

If the JSON is:

```json
{
  "name": "daily-import"
}
```

Result:

- `name` becomes `daily-import` because Jackson calls `setName(...)`.
- `retryCount` remains `3` because JSON does not contain this property and the setter is not called for a missing property.

Distinguish between a **missing property** and a **present property with a null value**. The two cases can produce different outcomes.

## 7. Handling Nulls and Present Properties

### 7.1. Reference Types Receiving Null

For properties with reference types such as `String`, `BigDecimal`, `List`, or a DTO class, JSON null is typically converted to Java null and the setter is called with null:

```json
{
  "name": null
}
```

If the setter simply assigns directly:

```java
public void setName(String name) {
    this.name = name;
}
```

the previous value of `name` will be replaced with null.

If you want to ignore null values and keep the initialized value, you can use `@JsonSetter(nulls = Nulls.SKIP)`:

```java
public class JobRequest {
    private String name = "untitled";

    @JsonSetter(nulls = Nulls.SKIP)
    public void setName(String name) {
        this.name = name;
    }
}
```

When JSON has `"name": null`, the setter is skipped and `untitled` is preserved. This mechanism is useful for patch-like inputs, but you must clearly distinguish the meaning of null in the API contract.

### 7.2. Primitives and Null

Java primitives such as `int`, `long`, and `boolean` cannot store null. In Jackson 2.x, incoming null for a primitive is normally converted to the primitive's default value unless strict checking is enabled:

- `int`: 0
- `long`: 0L
- `boolean`: false

If you want to reject null for primitives, enable `DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES`:

```java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .build();
```

With this feature enabled, input containing null for a primitive causes a mapping error instead of silently becoming 0/false. For APIs that need to distinguish "not sent", "sent null", and "sent 0", using a wrapper type like `Integer` or a dedicated patch model is usually clearer.

### 7.3. Nulls.SKIP, Nulls.FAIL, and Nulls.AS_EMPTY

Jackson 2.x supports per-property null policies via `@JsonSetter`:

```java
public class Preferences {
    private String nickname = "guest";

    @JsonSetter(nulls = Nulls.SKIP)
    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
```

Several options:

| Policy | Meaning |
|---|---|
| `Nulls.SET` | Assign null as a normal value (common default) |
| `Nulls.SKIP` | Do not call the setter when the input is null |
| `Nulls.FAIL` | Reject null input |
| `Nulls.AS_EMPTY` | Use the empty value provided by the type's deserializer |
| `Nulls.DEFAULT` | Use the default policy of the property/mapper |

For collections, `contentNulls` controls null elements inside the collection. This policy is separate from null for the collection itself.

## 8. Properties Missing from JSON vs. Unrecognized Properties

If JSON does not contain a recognized property, its setter is not called. The post-deserialization value depends on the constructor and field initializers.

If JSON contains a key with no corresponding property, that is an **unknown property**. These two situations are different:

- Missing known property: Jackson has no new value to assign.
- Unknown key present: Jackson must decide whether to reject, ignore, or handle it via an extension mechanism.

In Jackson 2.x, `FAIL_ON_UNKNOWN_PROPERTIES` is enabled by default. You can disable it on the mapper or reader if the contract requires ignoring unknown fields:

```java
ObjectMapper mapper = JsonMapper.builder()
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .build();
```

If you want to capture unknown properties, you can use `@JsonAnySetter`:

```java
public class Metadata {
    private final Map<String, JsonNode> attributes = new LinkedHashMap<>();

    @JsonAnySetter
    public void addAttribute(String name, JsonNode value) {
        attributes.put(name, value);
    }
}
```

Keys without dedicated setters are routed to `addAttribute`. This approach fits extensible metadata or payloads with dynamic attributes. Limit and validate data if this map holds externally supplied information.

## 9. When Can a Setter Cause an Error?

Deserialization errors do not necessarily happen when locating the constructor. You can distinguish these error categories:

| Stage | Example Cause | Typical Outcome |
|---|---|---|
| Instance creation | No suitable constructor, abstract/interface class | Cannot construct instance |
| Property detection | Inappropriate visibility, conflicting annotations | Property unrecognized or definition error |
| Reading value | Malformed JSON syntax, wrong token type | Parse/mapping exception |
| Type conversion | Non-numeric string, malformed date/time | Deserializer error |
| Invoking setter | Setter throws exception, incompatible parameter | Mapping error with property path |
| Object completion | Invariant checked only after assignment | Object may be in invalid state without validation |

For example, a setter may validate data itself:

```java
public void setQuantity(int quantity) {
    if (quantity < 0) {
        throw new IllegalArgumentException("quantity must not be negative");
    }
    this.quantity = quantity;
}
```

If JSON contains `"quantity": -1`, the setter throws an exception and Jackson wraps it in a mapping exception. When reading the stack trace, look for the property path to identify which setter or field caused the error.

Avoid placing side effects such as HTTP calls, database writes, or message publishing inside a DTO setter. Jackson may invoke setters during parsing; side effects make deserialization unpredictable, hard to test, and prone to partial execution before another property fails.

## 10. Setter Ordering and Object Consistency

With the default bean deserializer, Jackson creates an instance and then processes properties in the input stream. Thus, setters are usually called as the corresponding properties are read; do not rely on JSON key order to guarantee one setter always runs before another.

Example of what not to write:

```java
public void setTotal(BigDecimal total) {
    this.total = total;
    recalculateTax(); // countryCode might not be assigned yet.
}

public void setCountryCode(String countryCode) {
    this.countryCode = countryCode;
}
```

If logic depends on multiple properties, run it after the object has been completely deserialized in a service, factory, or validation layer. If strong invariants are required and data must be valid upon creation, consider a creator constructor or a factory with explicit validation.

Constructor + setters fit mutable objects, but during binding the object can temporarily be only partially populated. Do not pass that instance into another processing flow before `readValue()` completes.

## 11. Comparing No-Arg Constructor + Setters with Creator Constructors

Both approaches can create objects from JSON, but their lifecycles differ.

| Criterion | No-arg constructor + setters | Creator/property-based constructor |
|---|---|---|
| Object creation | Create empty or default-initialized instance | Read arguments then invoke constructor/factory |
| Property assignment | After object creation | Arguments passed directly upon creation |
| Setters | Usually required for properties to assign | Not needed if constructor receives all data |
| Best suited for | Mutable DTOs, JavaBeans | Immutable objects, value objects |
| Intermediate state | Partially populated object can exist during deserialization | Object is created only once creator arguments are available |
| Missing values | Usually keeps initializer/default if no setter is called | Depends on default/optional parameters and creator configuration |

Example of a creator constructor:

```java
public class Money {
    private final BigDecimal amount;
    private final String currency;

    @JsonCreator
    public Money(
            @JsonProperty("amount") BigDecimal amount,
            @JsonProperty("currency") String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
```

With this class, Jackson passes values into the constructor instead of creating an empty object and calling setters. This is an alternative when designing immutable objects; do not force an immutable class into a setter-based model.

## 12. Complete Example and Testing

The example below illustrates a constructor/initializers setting default values, setters receiving JSON properties, and getters allowing result verification:

```java
public class ImportRequest {
    private String source = "manual";
    private int retryCount = 2;

    public ImportRequest() {
        // No-arg constructor used by Jackson.
    }

    public String getSource() {
        return source;
    }

    public void setSource(String source) {
        this.source = source;
    }

    public int getRetryCount() {
        return retryCount;
    }

    public void setRetryCount(int retryCount) {
        this.retryCount = retryCount;
    }
}
```

Deserialization:

```java
ObjectMapper mapper = new ObjectMapper();

ImportRequest request = mapper.readValue(
        """
        {
          "source": "s3",
          "retryCount": 5
        }
        """,
        ImportRequest.class
);

System.out.println(request.getSource());      // s3
System.out.println(request.getRetryCount());  // 5
```

If the input only has `source`:

```json
{
  "source": "s3"
}
```

then `retryCount` keeps the value `2` set by the field initializer. Without the `retryCount` key, Jackson has no reason to call `setRetryCount(...)`.

A unit test can verify both present and missing properties:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class ImportRequestTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void shouldCreateObjectAndPopulatePropertiesThroughSetters() throws Exception {
        ImportRequest request = mapper.readValue(
                """
                {
                  "source": "s3",
                  "retryCount": 5
                }
                """,
                ImportRequest.class
        );

        assertEquals("s3", request.getSource());
        assertEquals(5, request.getRetryCount());
    }

    @Test
    void shouldKeepInitializerWhenPropertyIsMissing() throws Exception {
        ImportRequest request = mapper.readValue(
                """
                {
                  "source": "s3"
                }
                """,
                ImportRequest.class
        );

        assertEquals("s3", request.getSource());
        assertEquals(2, request.getRetryCount());
    }
}
```

The first test confirms that properties present in JSON are assigned. The second test confirms that a missing property keeps its initializer value. When testing null, unknown properties, or setter errors, add dedicated tests matching the data contract.

## 13. JavaBean Design Checklist for Jackson

When using a no-arg constructor and setters for predictable deserialization:

- Provide a no-arg constructor accessible to Jackson.
- If a parameterized constructor is declared, remember Java does not generate an implicit no-arg constructor.
- Name setters using the `setXxx(...)` convention and avoid unnecessary overloads.
- Choose visibility intentionally; do not expose private fields globally unless all fields are meant to be part of the JSON contract.
- Use `@JsonSetter` or `@JsonProperty` when the JSON name differs from the Java name.
- Clarify the semantics of missing properties versus null properties.
- Do not place logic that depends on setter execution order inside setters.
- Do not perform external side effects inside DTO constructors or setters.
- Finish configuring the mapper before sharing it across the application.
- Test present, missing, null, wrong-type properties, and unrecognized keys.

## 14. Conclusion

In the JavaBean model, Jackson typically calls a no-argument constructor to create an instance, then maps each JSON property to the matching setter or mutator. Constructors and field initializers establish initial state; setters update properties present in the input. Consequently, missing properties usually retain initialized defaults, while present properties with null can overwrite them.

To keep behavior predictable, a class needs an accessible constructor, clearly named and typed setters, and appropriate visibility/annotation rules. When an object needs to be immutable or enforce invariants at creation time, a creator constructor is usually a better fit. Choosing the right object-creation model keeps deserialization clear, testable, and faithful to the JSON contract.

## References

- [Jackson Databind — Deserialization Features](https://github.com/FasterXML/jackson-databind/wiki/Deserialization-Features)
- [Jackson Annotations — @JsonCreator, @JsonProperty, and @JsonSetter](https://github.com/FasterXML/jackson-annotations/wiki/Jackson-Annotations)
- [Jackson 2.17 — ObjectMapper API](https://javadoc.io/static/com.fasterxml.jackson.core/jackson-databind/2.17.0/com/fasterxml/jackson/databind/ObjectMapper.html)
- [Jackson Databind — POJOPropertiesCollector source](https://github.com/FasterXML/jackson-databind/blob/2.17/src/main/java/com/fasterxml/jackson/databind/introspect/POJOPropertiesCollector.java)
