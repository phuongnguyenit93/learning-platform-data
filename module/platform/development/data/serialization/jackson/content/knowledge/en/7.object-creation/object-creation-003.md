# Property-Based vs. Delegating Creators

When Jackson deserializes JSON into a Java class, it needs to know how to create an instance. For POJOs with a default constructor and setters, Jackson typically creates the object first and assigns each property afterward. However, many classes are designed to be immutable, providing only parameterized constructors or static factory methods. In that case, Jackson can use a **creator** to construct the object directly from JSON data.

The two key creator modes are **property-based creators** and **delegating creators**. The core difference lies in what data is passed into the constructor or factory method:

- A property-based creator receives individual JSON values by property name and passes them to the corresponding parameters.
- A delegating creator receives the entire JSON value as a single argument; Jackson converts that entire value to the parameter's type and invokes the creator.

Understanding these two modes helps you choose the right constructor, avoid errors when deserializing single-argument constructors, and keep the JSON contract clear.

## 1. What Is a Creator in Jackson?

A creator is a constructor or factory method that Jackson uses to instantiate an object during deserialization. You can mark a creator using `@JsonCreator`.

Example of a class with only a parameterized constructor:

```java
public class UserId {
    private final long value;

    @JsonCreator
    public UserId(@JsonProperty("value") long value) {
        this.value = value;
    }

    public long getValue() {
        return value;
    }
}
```

Jackson needs to determine how JSON supplies the value for the `value` parameter. The JSON might be an object containing a `value` field, or a scalar such as the number `42`. Those two shapes correspond to two different creator semantics.

The `@JsonCreator` annotation can be placed on:

- A constructor used to create an instance.
- A static factory method returning an instance of the target type.

Factory method example:

```java
public class UserId {
    private final long value;

    private UserId(long value) {
        this.value = value;
    }

    @JsonCreator
    public static UserId fromValue(@JsonProperty("value") long value) {
        return new UserId(value);
    }

    public long getValue() {
        return value;
    }
}
```

A factory method is useful when object construction requires validation, normalization, or initialization rules. Jackson still needs to know how to map JSON data to the method's parameter.

## 2. Property-Based Creator: Each Parameter Matches a JSON Property

A property-based creator fits when the input JSON is an object and the constructor or factory parameters represent properties within that object.

### 2.1. Declaring with @JsonCreator.Mode.PROPERTIES

Suppose the application has an immutable `Money` class:

```java
public class Money {
    private final BigDecimal amount;
    private final String currency;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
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

Corresponding JSON:

```json
{
  "amount": 125.50,
  "currency": "USD"
}
```

Jackson reads the object, looks up `amount` and `currency`, converts them to the matching parameter types, and invokes the constructor. Once the constructor completes, the object is created with `final` fields populated.

You can deserialize it as follows:

```java
ObjectMapper mapper = new ObjectMapper();

String json = """
    {
      "amount": 125.50,
      "currency": "USD"
    }
    """;

Money money = mapper.readValue(json, Money.class);
System.out.println(money.getCurrency());
```

In `PROPERTIES` mode, the name in `@JsonProperty` is the JSON property name Jackson uses to match data to the parameter. Java parameter names do not automatically become JSON names; explicit declaration keeps the contract clear and stable.

### 2.2. Why Do Creator Parameters Need Names?

Java does not always retain parameter names in bytecode. If you want Jackson to infer parameter names, the project must provide appropriate metadata—for example, compiling with `-parameters` and using a parameter-name support mechanism or module. Even so, for property-based creators, declaring `@JsonProperty` on each parameter is usually easier to understand and less dependent on the build environment.

Example of what not to rely on when parameter names are not preserved:

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Money(BigDecimal amount, String currency) {
    this.amount = amount;
    this.currency = currency;
}
```

If Jackson cannot determine parameter names, it cannot know which JSON field corresponds to each argument. It may throw an error indicating a creator property has no name or that a property-based creator cannot be constructed.

Explicit declaration:

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Money(
        @JsonProperty("amount") BigDecimal amount,
        @JsonProperty("currency") String currency) {
    this.amount = amount;
    this.currency = currency;
}
```

### 2.3. Using a Factory Method with a Property-Based Creator

A property-based creator does not have to be a constructor. You can use a static factory method:

```java
public class EmailAddress {
    private final String value;

    private EmailAddress(String value) {
        this.value = value;
    }

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public static EmailAddress create(
            @JsonProperty("address") String address) {
        if (address == null || address.isBlank()) {
            throw new IllegalArgumentException("address is required");
        }
        return new EmailAddress(address.trim());
    }

    public String getValue() {
        return value;
    }
}
```

JSON must be an object with an `address` property:

```json
{
  "address": "dev@example.com"
}
```

A factory method can apply validation or normalize data before returning an instance. Exceptions thrown during object creation fail deserialization; handle and translate errors at the appropriate application boundary.

### 2.4. Handling Missing Fields, Nulls, and Default Values

A property-based creator needs a clear policy for missing or `null` fields.

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Money(
        @JsonProperty("amount") BigDecimal amount,
        @JsonProperty("currency") String currency) {
    this.amount = amount;
    this.currency = currency;
}
```

If `currency` does not appear in JSON, the parameter value may be `null` if the parameter type permits it. If a parameter is a primitive such as `long` or `boolean`, the Java type's default value may be used depending on Jackson configuration and features.

Relevant features:

| Feature | Effect |
|---|---|
| `FAIL_ON_MISSING_CREATOR_PROPERTIES` | Fails when a creator property is missing according to the feature's policy. |
| `FAIL_ON_NULL_CREATOR_PROPERTIES` | Fails when a creator property has a null value. |
| `FAIL_ON_NULL_FOR_PRIMITIVES` | Fails when JSON null is assigned to a primitive type. |

These can be configured per mapper or per reader:

```java
ObjectReader strictMoneyReader = mapper
    .readerFor(Money.class)
    .with(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
    .with(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES);
```

Each feature has its own scope and applicability. `@JsonProperty(required = true)` can also express requirements on creator properties, though it does not replace defining the application's null and default policies clearly.

## 3. Delegating Creator: Entire JSON Converted into One Argument

A delegating creator fits when a constructor or factory method takes a single value representing the entire JSON payload. Jackson does not match individual JSON fields to multiple parameters. Instead, it deserializes the entire JSON value into the parameter's type and passes that value to the creator.

### 3.1. Declaring with @JsonCreator.Mode.DELEGATING

A `UserId` class can be represented in JSON as a scalar number:

```java
public class UserId {
    private final long value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public UserId(long value) {
        this.value = value;
    }

    public long getValue() {
        return value;
    }
}
```

Input JSON:

```json
42
```

Jackson converts `42` to `long`, then calls `new UserId(42)`. No wrapper object like `{"value": 42}` is needed.

Usage example:

```java
ObjectMapper mapper = new ObjectMapper();

UserId id = mapper.readValue("42", UserId.class);
System.out.println(id.getValue());
```

This is the main distinction from a property-based creator: the JSON scalar is the entire creator input, rather than an object containing a field named after the parameter.

### 3.2. Delegating Creator with JSON Objects

Delegating is not limited to scalars. An entire JSON object or array can also be converted into a single parameter. For instance, a class may receive a JSON tree and decide how to process it:

```java
public class EventPayload {
    private final String eventType;
    private final JsonNode body;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public EventPayload(JsonNode root) {
        this.eventType = root.path("type").asText();
        this.body = root.path("payload");
    }

    public String getEventType() {
        return eventType;
    }

    public JsonNode getBody() {
        return body;
    }
}
```

The JSON can still be an object:

```json
{
  "type": "user-created",
  "payload": {
    "id": 25,
    "name": "An"
  }
}
```

Jackson converts the entire JSON object into a `JsonNode`, then passes the root node to the constructor. The constructor reads `type` and `payload` itself.

Another example is accepting the entire object as a `Map`:

```java
public class Settings {
    private final Map<String, Object> values;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public Settings(Map<String, Object> values) {
        this.values = Map.copyOf(values);
    }

    public Map<String, Object> getValues() {
        return values;
    }
}
```

In this example, the JSON object is first deserialized into `Map<String, Object>`, and the map is passed as a single argument to the constructor. When using generic collection types, ensure Jackson has sufficient parameter type information to convert nested values as intended.

### 3.3. Delegating Creator with a Factory Method

A factory method can also receive the whole JSON as a single value:

```java
public class Temperature {
    private final BigDecimal celsius;

    private Temperature(BigDecimal celsius) {
        this.celsius = celsius;
    }

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public static Temperature fromCelsius(BigDecimal value) {
        return new Temperature(value);
    }

    public BigDecimal getCelsius() {
        return celsius;
    }
}
```

JSON is a number:

```json
36.5
```

Jackson converts the scalar to `BigDecimal` and invokes the factory method. This works well for value objects whose natural JSON representation is a scalar.

## 4. Comparing PROPERTIES and DELEGATING

Both modes can be used on a single-parameter constructor, yet the meaning of the input JSON differs.

| Criterion | Property-based (`PROPERTIES`) | Delegating (`DELEGATING`) |
|---|---|---|
| Data passed to creator | Multiple values keyed by property name | One complete JSON value |
| Typical JSON | Object with mapped fields | Scalar, array, or object converted to parameter type |
| Constructor parameters | Each parameter represents one property | One parameter represents the entire payload |
| Data matching | `@JsonProperty` or parameter-name metadata | Jackson deserializes entire token/value to parameter type |
| Ideal use cases | Immutable DTOs with multiple properties | Value objects, wrappers, or self-parsing payload types |

Example showing the same single-parameter shape with two different JSON contracts:

```java
// Property-based: JSON object {"value": 42}
public class PropertyId {
    private final long value;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public PropertyId(@JsonProperty("value") long value) {
        this.value = value;
    }
}

// Delegating: JSON scalar 42
public class ScalarId {
    private final long value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public ScalarId(long value) {
        this.value = value;
    }
}
```

These two classes illustrate two different JSON shapes. Changing the mode without changing the input contract will cause deserialization to fail or produce unexpected results.

## 5. Why Are Single-Parameter Creators Easy to Misunderstand?

A single-parameter constructor can have two meanings:

```java
public UserId(long value) { ... }
```

The `value` parameter might represent:

- A property named `value` inside a JSON object.
- An entire JSON scalar, such as the number `42`.

If not declared explicitly, Jackson must infer the mode based on parameter names, annotations, metadata, and version/configuration rules. This inference can behave differently when changing compiler options or upgrading library versions.

For single-parameter creators, declare the mode explicitly once the JSON contract is known:

```java
// Expecting {"value": 42}
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public UserId(@JsonProperty("value") long value) {
    this.value = value;
}
```

Or:

```java
// Expecting 42
@JsonCreator(mode = JsonCreator.Mode.DELEGATING)
public UserId(long value) {
    this.value = value;
}
```

`JsonCreator.Mode.DEFAULT` allows Jackson to apply its inference rules. This mode is useful when it aligns with project conventions, but you should not rely on inference when a constructor could plausibly represent two different contracts. Writing `PROPERTIES` or `DELEGATING` explicitly makes intent clear and reduces reliance on metadata.

## 6. Multiple Parameters and Property-Based Creators

Multi-parameter constructors naturally pair with property-based creators:

```java
public class PersonName {
    private final String firstName;
    private final String lastName;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public PersonName(
            @JsonProperty("first_name") String firstName,
            @JsonProperty("last_name") String lastName) {
        this.firstName = firstName;
        this.lastName = lastName;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }
}
```

JSON:

```json
{
  "first_name": "An",
  "last_name": "Nguyen"
}
```

Each creator parameter is matched to a separate property. Jackson reads the object's fields, converts each value to the corresponding Java type, and calls the constructor.

For multi-parameter constructors, use `@JsonProperty` on every parameter. If the project relies on parameter names stored in bytecode, configure the compiler and supporting module properly; do not assume every build environment preserves parameter names.

## 7. Choosing a Mode for Constructors and Factory Methods

### 7.1. Property-Based Creator for Immutable DTOs

Choose `PROPERTIES` when JSON is an object with multiple independent properties and the constructor receives each value:

```java
public class Book {
    private final String title;
    private final int pages;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public Book(
            @JsonProperty("title") String title,
            @JsonProperty("pages") int pages) {
        this.title = title;
        this.pages = pages;
    }
}
```

Matching JSON shape:

```json
{
  "title": "Effective Java",
  "pages": 416
}
```

The constructor can validate input and keep fields `final`. Every parameter has an explicit name, so the JSON contract can be read directly from the annotations.

### 7.2. Delegating Creator for Value Objects

Choose `DELEGATING` when a Java type wraps a single core value:

```java
public class OrderNumber {
    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public OrderNumber(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Order number is required");
        }
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
```

JSON can simply be:

```json
"ORD-2026-001"
```

Jackson converts the entire JSON string to `String`, then invokes the constructor. This provides a compact representation for types built around a single core value.

### 7.3. Factory Methods When Validation or Normalization Is Needed

A factory method can enforce initialization rules before returning an object:

```java
public class CountryCode {
    private final String value;

    private CountryCode(String value) {
        this.value = value;
    }

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public static CountryCode of(String rawValue) {
        if (rawValue == null || rawValue.isBlank()) {
            throw new IllegalArgumentException("Country code is required");
        }
        return new CountryCode(rawValue.trim().toUpperCase(Locale.ROOT));
    }

    public String getValue() {
        return value;
    }
}
```

Input JSON is a string. The factory method checks the value and normalizes it before creating the instance. This separates object-creation logic from the constructor call and suits domain value objects.

## 8. Missing Fields, Nulls, and Creator Property Validity

Property-based creators need an explicit policy for missing or null data. For example:

```java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Account(
        @JsonProperty("id") long id,
        @JsonProperty("displayName") String displayName) {
    this.id = id;
    this.displayName = displayName;
}
```

If JSON omits `displayName`, the reference parameter may receive `null` depending on configuration. If `id` is missing, the primitive type may receive its default value under current processing rules. If JSON provides `null` for a primitive, the result also depends on Jackson features.

Common features to know:

| Feature | Meaning |
|---|---|
| `FAIL_ON_MISSING_CREATOR_PROPERTIES` | Fails when a creator property is missing according to feature policy. |
| `FAIL_ON_NULL_CREATOR_PROPERTIES` | Fails when a creator property has a null value. |
| `FAIL_ON_NULL_FOR_PRIMITIVES` | Fails when JSON null is assigned to a primitive type. |

Strict policies can be configured on a reader:

```java
ObjectReader accountReader = mapper
    .readerFor(Account.class)
    .with(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
    .with(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
    .with(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
```

These features have specific scopes and conditions; do not enable all of them blindly. Determine which fields are truly required and whether `null` carries distinct business meaning. `@JsonProperty(required = true)` can express requirements for creator properties, but must be paired with an appropriate null policy.

## 9. Common Errors and How to Diagnose Them

### Jackson Cannot Find Parameter Names

If a property-based constructor lacks `@JsonProperty`, Jackson may be unable to determine parameter names. Check whether bytecode retains parameter names, whether the compiler uses `-parameters`, and whether the parameter-names module is configured. For API DTOs, explicit property names are generally more reliable.

### JSON Object Cannot Deserialize into a Scalar Constructor

A delegating constructor taking `long` expects a JSON value convertible to a number, such as `42`. If `{"value":42}` is sent, that is a JSON object. To accept an object field-by-field, use a property-based creator with `@JsonProperty("value")`; to accept the whole object as one argument, use a delegating creator with a suitable type like `JsonNode` or `Map`.

### JSON Scalar Does Not Match a Property-Based Creator

A property-based constructor expects properties of a JSON object. If the input is `"ORD-1"` or `42`, consider a delegating creator. Do not change annotations without verifying the JSON contract sent and received across the system.

### Multiple Creators Are Annotated

Having multiple annotated constructors or factory methods in the same class can prevent Jackson from resolving an unambiguous creator or trigger a conflict error. Keep one primary creator per data type and declare mode explicitly when needed. Secondary constructors for regular Java code do not have to be Jackson creators.

### Constructor Runs but Data Is Invalid

A creator can validate input and throw exceptions. Place validation appropriately, include contextual error messages, and handle deserialization failures at the API/messaging boundary. Do not swallow exceptions and construct an object in an invalid state.

## 10. Quick Selection Checklist

Before annotating a constructor or factory method with `@JsonCreator`, answer:

1. Is the input JSON an object with multiple fields, or a single complete value such as a string, number, or array?
2. Does each creator parameter correspond to an individual field, or is the entire JSON converted into one parameter?
3. If property-based, is every parameter name declared with `@JsonProperty` or supported metadata?
4. If delegating, can the parameter type accept and represent the entire JSON value?
5. Has a single-parameter creator explicitly specified `Mode.PROPERTIES` or `Mode.DELEGATING`?
6. Do missing-field, null, and default policies match the domain rules?
7. Could another constructor or factory method also be treated by Jackson as a creator?
8. Has deserialization been tested using the application's actual `ObjectMapper` and configuration?

## Conclusion

Property-based creators receive values by JSON object field name and fit immutable DTOs with multiple attributes. Delegating creators receive the entire JSON as one argument and fit value objects or self-parsing payload types. For single-parameter constructors, specify the mode explicitly to avoid relying on parameter-name and configuration inference. Once the JSON shape is clear, `@JsonCreator`, `@JsonProperty`, and explicit null-handling policies allow Jackson to construct objects consistently with your data contract.
