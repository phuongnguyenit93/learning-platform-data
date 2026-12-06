# Identifying Missing Creator and Unsuitable Type Definition Errors

Jackson needs a way to instantiate an object when deserializing. Mutable classes can use a no-argument constructor and setters; immutable classes usually require a constructor or factory method declared as a creator. If Jackson cannot find a suitable creator, the error is typically `InvalidDefinitionException`. This differs from `MismatchedInputException`, which occurs when the target type can be deserialized, but the JSON tokens do not match the expected shape.

## 1. Identifying the error group

| Exception | Meaning |
|---|---|
| InvalidDefinitionException | Target type definition does not provide a valid creator/deserializer |
| MismatchedInputException | JSON shape or token does not match target type |
| ValueInstantiationException | Creator was invoked, but constructor/factory threw an error |
| InvalidTypeIdException | Type discriminator could not resolve a subtype |
| JsonParseException | Syntactically invalid JSON |

Example of an immutable class without creator metadata:

```java
public final class User {
    private final long id;
    private final String name;

    public User(long id, String name) {
        this.id = id;
        this.name = name;
    }
}
```

Even with a syntactically valid JSON object, Jackson may report an error because it does not know which constructor parameter corresponds to which property.

## 2. Declaring a constructor with JsonCreator

For immutable classes, explicitly indicate which constructor to use and map parameter names to JSON property names using `JsonProperty`:

```java
public final class Account {
    private final String accountNumber;
    private final BigDecimal balance;

    @JsonCreator
    public Account(
            @JsonProperty("accountNumber") String accountNumber,
            @JsonProperty("balance") BigDecimal balance
    ) {
        this.accountNumber = accountNumber;
        this.balance = balance;
    }

    public String getAccountNumber() {
        return accountNumber;
    }

    public BigDecimal getBalance() {
        return balance;
    }
}
```

JSON:

```json
{
  "accountNumber": "AC-001",
  "balance": 1250.75
}
```

`JsonCreator` marks the constructor or static factory method as the creator. `JsonProperty` tells Jackson which parameter receives which property's value. This explicit declaration does not depend on parameter names being retained in bytecode.

### 2.1. Java parameter names are not always available

The following code may lack sufficient metadata in some configurations:

```java
@JsonCreator
public Account(String accountNumber, BigDecimal balance) {
    this.accountNumber = accountNumber;
    this.balance = balance;
}
```

Parameter names in source code are not necessarily preserved in bytecode. If Jackson cannot discover the names, the error may state that the creator argument has no property name.

The clearest solution is annotating each parameter with `JsonProperty`. Another option is compiling with `-parameters` and registering `ParameterNamesModule`.

Maven:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

Gradle:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("-parameters")
}
```

Registering the module:

```java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new ParameterNamesModule())
        .build();
```

The `jackson-module-parameter-names` module must match the Jackson Databind version line. For public contracts, explicit `JsonProperty` is often easier to review and more stable because Java parameter names can change during refactoring.

## 3. Choosing the right JsonCreator mode

`JsonCreator` has a `mode` attribute to specify how Jackson interprets parameters.

### 3.1. PROPERTIES: each parameter receives one property

Use `JsonCreator.Mode.PROPERTIES` when the JSON is an object and each parameter corresponds to a field:

```java
public final class Coordinate {
    private final double latitude;
    private final double longitude;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public Coordinate(
            @JsonProperty("latitude") double latitude,
            @JsonProperty("longitude") double longitude
    ) {
        this.latitude = latitude;
        this.longitude = longitude;
    }
}
```

JSON:

```json
{
  "latitude": 10.8231,
  "longitude": 106.6297
}
```

### 3.2. DELEGATING: the entire root value is passed into one parameter

Use `DELEGATING` when the class is constructed from a single value or an entire structure:

```java
public final class UserId {
    private final long value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public UserId(long value) {
        this.value = value;
    }

    public long value() {
        return value;
    }
}
```

JSON is a root number:

```json
101
```

Jackson passes the entire root number into the constructor. It does not look for a property named `value` inside an object.

### 3.3. DEFAULT and DISABLED

`JsonCreator.Mode.DEFAULT` lets Jackson apply creator detection rules based on metadata and signature. For single-parameter constructors, if the input shape might be ambiguous, specify the mode explicitly.

`JsonCreator.Mode.DISABLED` excludes a constructor/factory from being selected as a creator in applicable introspection scenarios. This is a specialized case, rarely used in typical DTOs.

| Mode | How data is passed | Typical JSON |
|---|---|---|
| PROPERTIES | Each parameter receives one property | `{"id":101,"name":"An"}` |
| DELEGATING | Entire root value goes to one parameter | `101` or `"AC-001"` |
| DEFAULT | Jackson decides from metadata | Depends on creator signature |
| DISABLED | Do not use this creator | No dedicated input shape |

### 3.4. Single-parameter constructors are easily confused

If you want a JSON string:

```json
"an@example.test"
```

declare:

```java
@JsonCreator(mode = JsonCreator.Mode.DELEGATING)
public EmailAddress(String value) {
    this.value = value;
}
```

If you want a JSON object:

```json
{"value":"an@example.test"}
```

declare:

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public EmailAddress(@JsonProperty("value") String value) {
    this.value = value;
}
```

Before changing a constructor, confirm whether the contract expects a root string or an object. Do not simply rename parameters hoping it works by chance.

## 4. Static factory methods are also creators

Jackson allows static factory methods instead of constructors. This is useful when an object needs validation or the constructor is kept private:

```java
public final class CurrencyCode {
    private final String value;

    private CurrencyCode(String value) {
        this.value = value;
    }

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public static CurrencyCode fromJson(String value) {
        if (value == null || !value.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException(
                    "Currency code must have 3 uppercase letters"
            );
        }
        return new CurrencyCode(value);
    }

    public String value() {
        return value;
    }
}
```

JSON:

```json
"USD"
```

If the factory is found but throws an exception, Jackson usually wraps the error in `ValueInstantiationException` or an appropriate `JsonMappingException`. That indicates the creator actually ran; the cause lies in validation or instantiation logic, not a missing creator.

## 5. No-argument constructors and setters

For mutable classes, Jackson can create an empty object and then assign properties:

```java
public class Product {
    private long id;
    private String name;
    private BigDecimal price;

    public Product() {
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

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

This is straightforward when a class is designed to be mutable. Not every model is required to have an empty constructor. For immutable domain objects, a property creator is usually better because invariants are enforced right at object creation.

Private or package-private constructors may depend on visibility/access override configurations and JVM module restrictions. For standard DTOs, prefer creators/constructors with suitable visibility rather than relying on the mapper accessing private members.

## 6. Java records and creators

Jackson supports Java records starting from Jackson 2.12. In typical cases, Jackson uses the canonical constructor and component metadata:

```java
public record UserRecord(
        long id,
        String name,
        boolean active
) {
}
```

JSON:

```json
{
  "id": 101,
  "name": "An",
  "active": true
}
```

Deserializing:

```java
UserRecord user = mapper.readValue(json, UserRecord.class);
```

If the JSON name differs from the component name, annotate with `JsonProperty`:

```java
public record UserRecord(
        @JsonProperty("user_id") long id,
        @JsonProperty("display_name") String name,
        boolean active
) {
}
```

If the project uses Jackson older than 2.12, record support may be missing or incomplete. Check the actual Databind version; JDK support for records does not automatically mean an older Jackson version understands records.

## 7. Builder pattern for immutable classes

If a class is constructed exclusively through a builder, declare the builder for Jackson using `JsonDeserialize(builder = ...)`:

```java
@JsonDeserialize(builder = ServerConfig.Builder.class)
public final class ServerConfig {
    private final String host;
    private final int port;

    private ServerConfig(Builder builder) {
        this.host = builder.host;
        this.port = builder.port;
    }

    public String getHost() {
        return host;
    }

    public int getPort() {
        return port;
    }

    @JsonPOJOBuilder(withPrefix = "")
    public static class Builder {
        private String host;
        private int port;

        public Builder host(String host) {
            this.host = host;
            return this;
        }

        public Builder port(int port) {
            this.port = port;
            return this;
        }

        public ServerConfig build() {
            return new ServerConfig(this);
        }
    }
}
```

`JsonPOJOBuilder(withPrefix = "")` specifies that `host(...)` and `port(...)` are mutators for the corresponding properties. If the builder uses a `with` prefix, declare `JsonPOJOBuilder(withPrefix = "with")`.

With Lombok, `@Jacksonized` can be combined with `@Builder` in supported versions. Inspect the generated builder and actual annotations; do not assume every builder is automatically recognized by Jackson.

## 8. Non-static inner classes cannot be instantiated independently

A non-static inner class holds an implicit reference to an outer class instance:

```java
public class Container {
    public class Item {
        private String name;
    }
}
```

To instantiate `Container.Item`, Java needs a `Container`:

```java
Container container = new Container();
Container.Item item = container.new Item();
```

If you ask Jackson to deserialize `Container.Item.class` independently, it has no outer instance to pass to the constructor. Convert it to a `static` nested class or a top-level DTO:

```java
public class Container {
    public static class Item {
        private String name;

        public Item() {
        }

        public String getName() {
            return name;
        }

        public void setName(String name) {
            this.name = name;
        }
    }
}
```

## 9. Abstract classes and interfaces require subtype mapping

If the target type is an interface or abstract class, Jackson cannot instantiate it directly:

```java
public interface Payment {
    BigDecimal amount();
}
```

If JSON is read into `Payment.class` without an implementation mapping, Jackson may report an abstract type error or fail to find a concrete class. One of the following is required:

- `JsonTypeInfo` and a list of allowed subtypes.
- `SimpleAbstractTypeResolver` if it always maps to one implementation.
- A custom deserializer if class selection rules are specialized.
- Deserializing directly into the concrete class if the contract has only one type.

Polymorphic mapping example:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "type"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransfer.class, name = "bank")
})
public interface Payment {
}
```

JSON:

```json
{
  "type": "card",
  "cardNumber": "****1234",
  "amount": 1250.75
}
```

This is a subtype selection problem, not a missing no-args constructor on the interface. Do not add a constructor to an abstract class/interface to resolve this error.

## 10. Missing properties, explicit null, and creator validation

Having a valid creator does not mean every JSON payload can construct the object. Nor does it mean missing fields are always rejected.

```java
public record CreateUserRequest(
        String username,
        Integer age
) {
}
```

With input:

```json
{"username":"an"}
```

Jackson may pass `null` for the `Integer` wrapper depending on configuration. If creator properties must be mandatory, enable:

```java
ObjectMapper strictMapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .build();
```

- `FAIL_ON_MISSING_CREATOR_PROPERTIES` rejects missing creator properties.
- `FAIL_ON_NULL_CREATOR_PROPERTIES` rejects creator properties receiving `null`.
- `FAIL_ON_NULL_FOR_PRIMITIVES` rejects JSON `null` for primitives instead of using default values.

`JsonProperty(required = true)` can express requiredness, especially for creator properties; behavior varies by property kind and version. Test both missing fields and explicit nulls.

These features do not replace business validation. For example, `age = -2` can deserialize successfully yet still be invalid; Bean Validation or domain checks are needed.

## 11. Multi-parameter creators missing property names

Example:

```java
public final class Customer {
    private final long id;
    private final String name;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public Customer(long id, String name) {
        this.id = id;
        this.name = name;
    }
}
```

With a property-based creator, Jackson must know which parameter maps to which property. Without `JsonProperty`, parameter metadata, or a suitable name-discovery mechanism, the error may state that a creator argument has no property name.

Fix by declaring explicitly:

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Customer(
        @JsonProperty("id") long id,
        @JsonProperty("name") String name
) {
    this.id = id;
    this.name = name;
}
```

## 12. Multiple creators can cause ambiguity

A class may have multiple constructors and factory methods. If multiple creators are annotated or metadata is inconsistent, Jackson may not know which construction path to pick.

Avoid marking multiple creators for the same input shape without clear disambiguation:

```java
public class Identifier {
    private final String value;

    @JsonCreator
    public Identifier(String value) {
        this.value = value;
    }

    @JsonCreator
    public static Identifier fromNumber(long value) {
        return new Identifier(Long.toString(value));
    }
}
```

Choose one explicit JSON creator; keep other constructors/factories for internal Java code without marking them as JSON creators. If multiple input shapes are needed, use a custom deserializer or an explicit contract discriminator.

## 13. When the creator runs but the constructor fails

Example:

```java
public final class Age {
    private final int value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public Age(int value) {
        if (value < 0 || value > 150) {
            throw new IllegalArgumentException("Age is out of range");
        }
        this.value = value;
    }
}
```

Input:

```json
-5
```

Jackson found the creator and invoked the constructor, but the constructor rejected the value. The error is typically wrapped in `ValueInstantiationException` with `IllegalArgumentException` as its cause.

Distinction:

- `InvalidDefinitionException`: Jackson has no valid way to construct the type or serializer.
- `MismatchedInputException`: input token/shape/value does not match the expected type.
- `ValueInstantiationException`: the creator ran but failed to instantiate the object successfully.

The specific wrapper exception may differ by version and deserialization path. Inspect the cause chain rather than looking only at the final exception line.

## 14. When is a custom deserializer needed?

Do not write a custom deserializer just to mask a creator error when `JsonCreator` can describe the mapping. Custom deserializers are appropriate when the input format is genuinely specialized, such as:

- A value can be either a string or an object per the contract.
- Multiple fields need to be read together to build a domain value.
- Supporting a complex legacy format.
- Input structures cannot be described by standard creators.
- Custom token checking and error messages are required.

Example of a custom deserializer for `UserId` accepting a string:

```java
public final class UserIdDeserializer extends StdDeserializer<UserId> {
    public UserIdDeserializer() {
        super(UserId.class);
    }

    @Override
    public UserId deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {
        if (!parser.hasToken(JsonToken.VALUE_STRING)) {
            return (UserId) context.handleUnexpectedToken(
                    UserId.class,
                    parser
            );
        }

        String raw = parser.getText();
        try {
            return new UserId(Long.parseLong(raw));
        } catch (NumberFormatException exception) {
            throw JsonMappingException.from(
                    parser,
                    "UserId must contain a numeric value",
                    exception
            );
        }
    }
}
```

Registering:

```java
SimpleModule module = new SimpleModule("user-id-module");
module.addDeserializer(UserId.class, new UserIdDeserializer());

ObjectMapper mapper = new ObjectMapper()
        .registerModule(module);
```

A custom deserializer is responsible for checking tokens, parsing, and creating objects. Use it when the format requires custom logic, not as a substitute for simply missing creator metadata.

## 15. Reading stack traces and reference chains

Jackson typically appends the property path to the exception, for example:

```text
through reference chain:
OrderRequest["payment"]->CardPayment["amount"]
```

The path indicates whether the error is at the root or a nested property.

When debugging, read in order:

1. The first meaningful exception class: `InvalidDefinitionException`, `MismatchedInputException`, `ValueInstantiationException`, or `JsonParseException`.
2. The primary message: missing creator, abstract type, unexpected token, unknown property, or creator threw an exception.
3. The target Java type being deserialized.
4. The reference chain / property path.
5. The cause chain if a constructor/factory threw an exception.
6. The JSON fragment corresponding to the failing property.
7. The actual mapper, modules, mix-ins, and features in use.

You can log the path:

```java
try {
    User user = mapper.readValue(json, User.class);
} catch (JsonMappingException exception) {
    log.error("JSON mapping failed at {}", exception.getPathReference(), exception);
    throw exception;
}
```

Do not log the entire payload if it contains passwords, tokens, personal info, or payment data. In production, logging the error type, target type, path, and correlation ID is usually better than logging sensitive raw JSON.

## 16. Quick diagnostic matrix

| Message or symptom | Common cause | Resolution |
|---|---|---|
| no Creators, like default constructor, exist | No no-args constructor or recognized creator | Add no-args + setters, or `JsonCreator`/builder |
| has no property name | Multi-parameter creator missing property name metadata | `JsonProperty` or parameter names module + `-parameters` |
| Cannot construct instance of abstract type | Target is an interface/abstract class | Type ID/subtype mapping or concrete target |
| cannot deserialize from Object value | Creator does not support object input or property creator not found | Check `PROPERTIES` mode and parameters |
| cannot deserialize from String value | Target expects object but input is string | Check JSON shape or use delegating creator if contract is string |
| cannot deserialize from Array value | Array input while target expects object | Fix contract or choose suitable target/format |
| ValueInstantiationException | Constructor/factory threw an exception | Check validation and cause |
| InvalidTypeIdException | Type discriminator missing or unknown | Register subtype, check type ID |
| UnrecognizedPropertyException | JSON has field not recognized by class | Fix field name or configure unknown property handling intentionally |
| MismatchedInputException | Token/value does not match target | Check shape, scalar type, and coercion |
| Error occurs only in another runtime | Different mapper/module/compiler flags | Inspect dependencies and actual configuration |

## 17. Testing creators independently

For immutable classes, test that the creator reads JSON matching the contract:

```java
class AccountCreatorTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void createsAccountFromProperties() throws Exception {
        String json = """
                {
                  "accountNumber": "AC-001",
                  "balance": 1250.75
                }
                """;

        Account account = mapper.readValue(json, Account.class);

        assertEquals("AC-001", account.getAccountNumber());
        assertEquals(
                0,
                new BigDecimal("1250.75").compareTo(account.getBalance())
        );
    }
}
```

For delegating creators, test the root scalar:

```java
@Test
void createsUserIdFromNumber() throws Exception {
    UserId id = mapper.readValue("101", UserId.class);

    assertEquals(101L, id.value());
}
```

For builders, records, or abstract types, test the appropriate JSON shape and target types. Use the same modules, naming strategy, coercion, and deserialization features as the production mapper.

## 18. Testing intentional failure cases

Do not test only valid payloads. Verify behavior when creator properties are missing or input has the wrong shape.

Example rejecting a missing creator property:

```java
ObjectMapper strictMapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
        .build();

String json = """
        {
          "accountNumber": "AC-001"
        }
        """;

assertThrows(
        JsonMappingException.class,
        () -> strictMapper.readValue(json, Account.class)
);
```

Example of wrong JSON shape:

```java
String jsonArray = """
        [
          "AC-001",
          1250.75
        ]
        """;

assertThrows(
        MismatchedInputException.class,
        () -> mapper.readValue(jsonArray, Account.class)
);
```

The exact exception depends on the target type, creator, and configuration. Assert the specific failure condition you want to enforce in tests, avoiding overly broad assertions just because some exception was thrown.

## 19. Wrong fixes to avoid

### 19.1. Adding an empty constructor to every class

An empty constructor lets Jackson instantiate a mutable object, but it is unsuitable if the class needs invariants or final fields. Do not sacrifice immutability just to dodge an error. Use a property creator or builder if that matches the model's design.

### 19.2. Enabling overly broad visibility

Jackson can be configured to access private fields/constructors, yet increasing visibility does not automatically supply creator parameter names and does not solve all immutable types. Declare creators explicitly instead of exposing all private members for every class.

### 19.3. Disabling all unknown property errors

`FAIL_ON_UNKNOWN_PROPERTIES` only controls unrecognized fields; it does not create a creator for a class. Turning this feature off can cause payloads with wrong fields to be silently ignored while the instantiation error remains.

### 19.4. Using default typing to fix abstract type errors

Default typing is not a general fix for missing creators. With untrusted input, overly broad polymorphic configuration can introduce security risks. Use a subtype allowlist and logical type IDs when polymorphism is genuinely needed.

### 19.5. Catching exceptions and returning an empty object

This hides contract errors and can send incomplete objects into business logic. Return a clear input error or use a fallback explicitly defined in the contract.

## 20. Workflow for resolving creator errors

When encountering a deserialization error for a class lacking a suitable creator:

1. Identify the first meaningful exception and the target type.
2. Check whether the JSON root/field matches the shape the class expects.
3. Check whether the class has a valid no-args constructor and setter/field access.
4. If the class is immutable, determine which constructor/factory should be used.
5. For multi-parameter constructors, declare `JsonCreator(mode = PROPERTIES)` and `JsonProperty` on each parameter.
6. For a single parameter representing the entire root value, use `DELEGATING`; if it is a property inside an object, use `PROPERTIES`.
7. If using records, check that the Jackson version supports records.
8. If using a builder, declare `JsonDeserialize(builder = ...)` and configure `JsonPOJOBuilder`.
9. If the target is abstract/an interface, configure subtypes or implementation mapping.
10. Verify parameter metadata, modules, and the actual mapper.
11. If the creator was invoked and then failed, inspect the cause for validation/constructor failures.
12. Write tests for valid inputs, missing/null values, wrong shapes, and subtypes if applicable.

## 21. Takeaways

Missing creator errors are usually target type definition errors: Jackson does not yet know how to create an instance. For mutable classes, a no-argument constructor and setters can be used. For immutable classes, use a constructor/factory with `JsonCreator` and `JsonProperty`; choose `PROPERTIES` for multi-field objects and `DELEGATING` when the entire root value is passed into a single parameter. Records are supported from Jackson 2.12; builders need dedicated configuration; abstract types/interfaces require subtype mapping.

Distinguish `InvalidDefinitionException` from `MismatchedInputException` and `ValueInstantiationException` to fix the actual cause. Check JSON shape, creator metadata, parameter names, version/modules, reference chain, and cause. Avoid adding empty constructors, disabling validation, or enabling default typing mechanically. Test with the exact production mapper, covering both valid payloads and missing/null/mismatched-type cases.
