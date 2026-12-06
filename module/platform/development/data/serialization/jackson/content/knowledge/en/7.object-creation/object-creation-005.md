# Handling Multiple Constructors and Static Factory Methods

A Java class may provide multiple constructors or multiple static factory methods to instantiate objects for different purposes. When Jackson reads JSON, it must select a specific path to create an instance before assigning or passing property values.

If a class has both a no-argument constructor and a multi-parameter constructor, or multiple static factory methods, picking the wrong creator can leave data missing, retain default values, or cause Jackson to fail because it cannot determine how to instantiate the object.

In Jackson, an important concept is the **creator**: a constructor or static factory method that Jackson uses to instantiate an object during deserialization. You can designate a creator with @JsonCreator and describe parameters with @JsonProperty. When a class has multiple ways to construct objects, specify the creator that matches your JSON contract instead of relying on guesswork.

## 1. How Does Jackson Create Objects?

When reading JSON into a Java object, Jackson must find a way to instantiate the target type. Depending on class structure and configuration, Jackson can use:

- A no-argument constructor, then assign properties via setters or accessible fields.
- A parameterized constructor, receiving property values from JSON.
- A static factory method, receiving data and returning an instance of the target type.
- A builder, if the class is configured for Jackson to create the builder and invoke property-setting methods.

General flow:

~~~text
JSON input
    |
    v
Jackson reads tokens and field names
    |
    v
Determine creator for the Java type
    |
    +---- No-argument constructor
    |
    +---- Parameterized constructor
    |
    +---- Static factory method
    |
    +---- Builder
    |
    v
Create instance
    |
    v
Assign / populate properties
    |
    v
Java object
~~~

For parameterized constructors or factory methods, Jackson needs to know which parameter corresponds to which field in JSON. The @JsonProperty annotation is commonly used to declare this relationship explicitly.

Distinguish the two directions:

- Serialization: Jackson reads an existing object and represents its properties as JSON.
- Deserialization: Jackson must construct the object, choose a creator, and supply input data.

A getter helps Jackson serialize a property, but it does not automatically resolve which constructor to invoke during deserialization.

## 2. What Is @JsonCreator Used For?

@JsonCreator marks the constructor or static factory method that Jackson should use as the creator during deserialization.

Example of a class with multiple constructors:

~~~java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

public class Customer {

    private final String id;
    private final String name;

    public Customer() {
        this("UNKNOWN", "Guest");
    }

    @JsonCreator
    public Customer(
        @JsonProperty("id") String id,
        @JsonProperty("name") String name
    ) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

JSON:

~~~json
{
  "id": "C-100",
  "name": "Minh"
}
~~~

Jackson uses the constructor annotated with @JsonCreator and passes the corresponding id and name values. The no-argument constructor can still exist for other purposes, while the designated creator makes the deserialization path explicit.

In this example, the class has final fields, so constructor-based initialization fits an immutable model. The object is created with complete values from the start.

### 2.1. @JsonProperty on Creator Parameters

For creators with multiple parameters, use @JsonProperty to specify the corresponding JSON field name:

~~~java
@JsonCreator
public Customer(
    @JsonProperty("customer_id") String id,
    @JsonProperty("display_name") String name
) {
    this.id = id;
    this.name = name;
}
~~~

JSON:

~~~json
{
  "customer_id": "C-100",
  "display_name": "Minh"
}
~~~

Java parameter names can differ from JSON field names. This is useful when the API uses snake_case while Java uses camelCase.

Without explicit parameter names, Jackson may require parameter-name metadata from the compiler or a supporting module. Configuring the compiler with -parameters and using ParameterNamesModule can let Jackson infer parameter names in suitable cases. However, explicit annotations are usually easier to read and more reliable when the JSON contract matters.

## 3. Modes of @JsonCreator

@JsonCreator has a mode attribute describing how Jackson interprets creator parameters.

Three modes to know:

| Mode | Meaning | Typical Case |
|---|---|---|
| PROPERTIES | Each creator parameter corresponds to a JSON property | Constructor/factory taking multiple fields |
| DELEGATING | The entire JSON value is passed to one creator parameter | Wrapper around String, number, JsonNode, or another type |
| DISABLED | Do not use this annotated creator | When excluding a creator from selection |

Additionally, the default mode is DEFAULT. Jackson applies inference rules appropriate to the creator and version in use. When a class has multiple constructors/factories or a single parameter could be interpreted in multiple ways, specify the mode to avoid ambiguity.

### 3.1. PROPERTIES: Each Parameter Is a JSON Property

This is common for immutable objects with multiple attributes:

~~~java
public class Money {

    private final long amount;
    private final String currency;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public Money(
        @JsonProperty("amount") long amount,
        @JsonProperty("currency") String currency
    ) {
        this.amount = amount;
        this.currency = currency;
    }

    public long getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
~~~

Corresponding JSON:

~~~json
{
  "amount": 250000,
  "currency": "VND"
}
~~~

Jackson looks up amount and currency, converts the values to Java types, and passes them into the constructor.

PROPERTIES fits when JSON is an object with multiple fields and each creator parameter represents one field. Parameter names should be declared explicitly with @JsonProperty, especially when JSON names differ from Java names or when multiple creators exist.

### 3.2. DELEGATING: Passing the Entire JSON Value into One Parameter

DELEGATING fits value objects represented by a single JSON value.

Example of EmailAddress represented as a JSON string:

~~~java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonValue;

public final class EmailAddress {

    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public EmailAddress(String value) {
        if (value == null || !value.contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }
        this.value = value;
    }

    @JsonValue
    public String value() {
        return value;
    }
}
~~~

JSON:

~~~json
"minh@example.com"
~~~

Jackson converts the entire JSON string into the constructor's value parameter. @JsonValue specifies the value used when serializing the object to JSON.

Using PROPERTIES here would make Jackson expect an object containing a field matching the parameter, which conflicts with the single JSON string contract.

DELEGATING can also accept a JsonNode or a type representing the entire JSON structure. For example, a factory accepting JsonNode can inspect multiple fields itself and decide how to construct the object. However, if the structure is stable with clear fields, PROPERTIES usually expresses the contract more readably.

### 3.3. DEFAULT and the Single-Parameter Case

A creator with a single parameter can be ambiguous:

- Does the parameter represent the entire JSON value?
- Or does the parameter correspond to a property inside a JSON object?

Choose the mode deliberately.

Example of a value object receiving a string:

~~~java
@JsonCreator(mode = JsonCreator.Mode.DELEGATING)
public ProductCode(String value) {
    this.value = value;
}
~~~

Example of an object receiving a property named code:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public ProductCode(
    @JsonProperty("code") String value
) {
    this.value = value;
}
~~~

These two creators have different JSON contracts:

~~~json
"SKU-100"
~~~

and:

~~~json
{
  "code": "SKU-100"
}
~~~

Do not rely on Jackson's inference when a class has multiple constructors or single-parameter factory methods. An explicit mode ensures the code states the exact expected JSON structure.

## 4. Using a Static Factory Method as Creator

A Java class can expose static factory methods instead of public constructors. Factory methods can carry domain-meaningful names, validate inputs, or return an appropriate subtype.

Jackson lets you mark a static factory method with @JsonCreator.

Example:

~~~java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

public final class PaymentStatus {

    private final String code;
    private final String description;

    private PaymentStatus(String code, String description) {
        this.code = code;
        this.description = description;
    }

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public static PaymentStatus fromJson(
        @JsonProperty("code") String code,
        @JsonProperty("description") String description
    ) {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("code is required");
        }

        return new PaymentStatus(code, description);
    }

    public String getCode() {
        return code;
    }

    public String getDescription() {
        return description;
    }
}
~~~

JSON:

~~~json
{
  "code": "PAID",
  "description": "Payment completed"
}
~~~

Jackson calls fromJson instead of the private constructor. The factory method handles basic data validation and creates the instance.

Static factories offer several advantages:

- Method names convey the creation intent.
- Constructors can remain private or package-private.
- Data can be normalized before instantiating the object.
- An implementation or subtype can be chosen by discriminator when the contract is designed clearly.
- Cached or shared instances can be returned when semantics allow.

However, a factory method should not absorb all business logic. Syntax checks and value-object invariants belong here; permission checks, transaction state, or database calls still belong in the appropriate service/domain layer.

### 4.1. Factory Method Receiving a Single Value

Example of an enum-like value object accepting a string:

~~~java
public final class OrderState {

    private final String value;

    private OrderState(String value) {
        this.value = value;
    }

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public static OrderState fromValue(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("State is required");
        }
        return new OrderState(value);
    }

    @JsonValue
    public String value() {
        return value;
    }
}
~~~

JSON:

~~~json
"PROCESSING"
~~~

The factory method receives the entire JSON string. When serializing, @JsonValue emits the corresponding string.

If the input values form a closed finite set, consider a Java enum. Value objects like the one above fit better when the value set is extensible or must represent codes from external systems.

## 5. Handling Multiple Constructors in the Same Class

A class can have multiple constructors serving different creation needs:

~~~java
public class UserProfile {

    private String id;
    private String name;
    private String locale;

    public UserProfile() {
        this.locale = "vi";
    }

    public UserProfile(String id, String name) {
        this(id, name, "vi");
    }

    public UserProfile(String id, String name, String locale) {
        this.id = id;
        this.name = name;
        this.locale = locale;
    }
}
~~~

Jackson can use the no-arg constructor and assign properties if those properties are accessible under the current configuration. However, if you want deserialization via the multi-parameter constructor, mark the creator explicitly:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public UserProfile(
    @JsonProperty("id") String id,
    @JsonProperty("name") String name,
    @JsonProperty("locale") String locale
) {
    this.id = id;
    this.name = name;
    this.locale = locale;
}
~~~

When the multi-parameter constructor is designated, Jackson has a deterministic instantiation path. Still, decide clearly how missing or null locale values should be handled. If you want a default locale when JSON omits the field, implement that rule in the creator or use a suitable data type/adapter.

### 5.1. No-Arg Constructor vs. Parameterized Constructor

If a class has both a no-arg constructor and a parameterized constructor, do not assume Jackson always picks the constructor with the most parameters.

Creator selection depends on annotations, parameter-name inference, visibility, and Jackson configuration. When a specific constructor is required, annotate with @JsonCreator and @JsonProperty.

If the class uses setter-based deserialization, a no-arg constructor may be the simplest option. If the class is immutable, a parameterized constructor or factory is usually more appropriate because final fields are initialized at instantiation time.

### 5.2. Multiple Constructors with the Same Number of Parameters

Example:

~~~java
public class Coordinate {

    private final double latitude;
    private final double longitude;

    public Coordinate(double latitude, double longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }

    public Coordinate(String text) {
        String[] parts = text.split(",");
        this.latitude = Double.parseDouble(parts[0]);
        this.longitude = Double.parseDouble(parts[1]);
    }
}
~~~

The two constructors have different input semantics:

- The two-number constructor corresponds to a JSON object with latitude and longitude.
- The string constructor corresponds to a JSON string such as "10.7,106.6".

Do not mark both constructors as creators if the same target type has no clear disambiguation mechanism. Pick one primary JSON contract, or use separate static factories or DTO adapters for each representation.

Example choosing the JSON object as the contract:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Coordinate(
    @JsonProperty("latitude") double latitude,
    @JsonProperty("longitude") double longitude
) {
    this.latitude = latitude;
    this.longitude = longitude;
}
~~~

If an external system sends a string, use a dedicated adapter to parse the string into Coordinate rather than forcing one class to guess between multiple JSON shapes.

## 6. Using @JsonCreator with Java Records

Records fit immutable DTOs well. A record has a canonical constructor matching its declared components.

~~~java
public record Customer(
    String id,
    String name,
    String email
) {}
~~~

In modern Jackson 2 versions with record support, Jackson can use the canonical constructor to deserialize. If the JSON contract needs field names differing from Java components or requires custom validation/creation rules, you can declare @JsonCreator and @JsonProperty explicitly:

~~~java
public record Customer(
    @JsonProperty("customer_id") String id,
    @JsonProperty("display_name") String name,
    String email
) {
    @JsonCreator
    public Customer {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("customer_id is required");
        }
    }
}
~~~

A compact canonical constructor is still the record's constructor. It is a good place to enforce invariants and normalize values before the record is constructed.

Do not add extra constructors solely for Jackson deserialization if the canonical constructor already satisfies the contract. If there are multiple business factory methods, keep them as separate creation APIs while keeping the JSON creator unambiguous.

## 7. Combining Constructors and Static Factory Methods

A class may provide multiple ways to construct objects for business code, while keeping a single unambiguous JSON deserialization path for a given JSON shape.

Example:

~~~java
public final class Temperature {

    private final double celsius;

    private Temperature(double celsius) {
        if (celsius < -273.15) {
            throw new IllegalArgumentException("Below absolute zero");
        }
        this.celsius = celsius;
    }

    public static Temperature fromCelsius(double celsius) {
        return new Temperature(celsius);
    }

    public static Temperature fromFahrenheit(double fahrenheit) {
        return new Temperature((fahrenheit - 32) * 5 / 9);
    }

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public static Temperature fromJson(double celsius) {
        return fromCelsius(celsius);
    }

    @JsonValue
    public double toJson() {
        return celsius;
    }
}
~~~

JSON:

~~~json
25.0
~~~

In business code, callers can choose fromCelsius or fromFahrenheit. During JSON deserialization, Jackson uses the designated creator fromJson. The JSON contract standardizes temperature representation in Celsius.

Do not annotate every factory method with @JsonCreator just because each can return an object. Jackson needs a deterministic selection rule.

## 8. When Should You Use a Builder Instead of Multiple Constructors?

When a class has many optional properties, long multi-parameter constructors become hard to read:

~~~java
new SearchRequest(
    keyword,
    category,
    fromDate,
    toDate,
    page,
    size,
    sort,
    includeArchived
);
~~~

A builder clarifies the meaning of each property and suits objects with many optional fields.

Jackson supports builders via @JsonDeserialize(builder = ...) and @JsonPOJOBuilder.

Example:

~~~java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import com.fasterxml.jackson.databind.annotation.JsonPOJOBuilder;

@JsonDeserialize(builder = SearchRequest.Builder.class)
public final class SearchRequest {

    private final String keyword;
    private final int page;
    private final int size;

    private SearchRequest(Builder builder) {
        this.keyword = builder.keyword;
        this.page = builder.page;
        this.size = builder.size;
    }

    public String getKeyword() {
        return keyword;
    }

    public int getPage() {
        return page;
    }

    public int getSize() {
        return size;
    }

    @JsonPOJOBuilder(withPrefix = "")
    public static class Builder {
        private String keyword;
        private int page = 0;
        private int size = 20;

        public Builder keyword(String keyword) {
            this.keyword = keyword;
            return this;
        }

        public Builder page(int page) {
            this.page = page;
            return this;
        }

        public Builder size(int size) {
            this.size = size;
            return this;
        }

        public SearchRequest build() {
            return new SearchRequest(this);
        }
    }
}
~~~

With @JsonPOJOBuilder(withPrefix = ""), Jackson recognizes keyword(), page(), and size() as property-setting methods. By default, builders typically use the prefix with, such as withKeyword(); the annotation declares the actual prefix.

A builder is suitable when:

- There are many optional fields.
- Default values are needed.
- You want an immutable object after build.
- You want to avoid constructors with too many parameters.
- Invariants need to be validated in build().

If a class has only two or three stable properties, a constructor or record is often simpler than a builder.

## 9. Handling Missing Parameters, Nulls, and Default Values

Parameterized creators face three distinct situations:

1. The field does not appear in JSON.
2. The field appears with a null value.
3. The field has a value that is invalid or cannot be converted.

Example JSON:

~~~json
{
  "id": "C-10",
  "name": null
}
~~~

The id field is present, and name is present with null. If JSON only contains id, name is missing. These two situations are not always equivalent.

Jackson provides related settings such as:

- FAIL_ON_MISSING_CREATOR_PROPERTIES: fails when a creator property is missing according to the configured policy.
- FAIL_ON_NULL_CREATOR_PROPERTIES: fails when a creator property receives null.
- @JsonProperty(required = true): marks a property as required in creator/property metadata; actual enforcement should be verified together with deserialization settings.
- @JsonSetter(nulls = Nulls.SKIP/FAIL/...) or Nulls.*: controls how null is handled for properties in supported scenarios.

Example of a creator requiring mandatory values:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Customer(
    @JsonProperty(value = "id", required = true) String id,
    @JsonProperty(value = "name", required = true) String name
) {
    if (id == null || id.isBlank()) {
        throw new IllegalArgumentException("id is required");
    }
    this.id = id;
    this.name = name;
}
~~~

To enforce missing/null checks at the mapper level, enable the corresponding features:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
    .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
    .build();
~~~

Note that enabling features on the entire mapper affects every creator processed by that mapper. If only one contract requires strictness, use a dedicated mapper or reader and write tests for both missing and null fields.

Do not rely on Java defaults such as 0 or false to silently represent missing fields when the contract requires the sender to supply data. For optional properties, represent them explicitly using Optional, wrapper types, builder defaults, or rules in a factory method.

## 10. Common Errors When Multiple Creators Exist

| Error | Common Cause | Resolution |
|---|---|---|
| Jackson cannot find a suitable creator | Multiple constructors without clear metadata | Specify @JsonCreator and @JsonProperty |
| Single-parameter creator fails on JSON shape | PROPERTIES and DELEGATING confused | Choose mode explicitly and verify JSON contract |
| Multiple creators annotated | Jackson has no unique choice or configuration conflicts | Annotate only the creator for the intended deserialization path |
| Constructor parameter has no name | Compiler stripped metadata and @JsonProperty is missing | Declare property names explicitly or configure ParameterNamesModule |
| Field is null after deserialization | Creator does not accept field or another initialization path ran | Check actual creator, JSON name, and setter/field visibility |
| Factory method is not called | Method is non-static, wrong return type, or annotation misplaced | Use a static factory returning the target type and annotate with @JsonCreator |
| JSON string treated as object | Incompatible creator mode | Use DELEGATING for scalars or PROPERTIES for objects |
| Builder does not receive fields | Method prefix mismatch | Configure @JsonPOJOBuilder(withPrefix = ...) |
| Missing field replaced with default | Creator/builder and missing/null features undefined | Set clear required/default policies and test |

When encountering an error, read Jackson's creator/property error message to determine whether it cannot instantiate the object, cannot resolve parameter names, or cannot convert a value. Do not add new constructors by trial and error, as doing so can increase ambiguous candidates.

## 11. Testing Creators and Factory Methods

Every type with multiple creators should have tests demonstrating which creation path is chosen.

Example testing a PROPERTIES constructor:

~~~java
@Test
void shouldUsePropertiesCreator() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    Money money = mapper.readValue(
        """
        {
          "amount": 250000,
          "currency": "VND"
        }
        """,
        Money.class
    );

    assertEquals(250000, money.getAmount());
    assertEquals("VND", money.getCurrency());
}
~~~

Example testing a DELEGATING factory:

~~~java
@Test
void shouldUseDelegatingFactory() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    EmailAddress email = mapper.readValue(
        "\"minh@example.com\"",
        EmailAddress.class
    );

    assertEquals("minh@example.com", email.value());
}
~~~

You should also verify:

- JSON objects and JSON scalars have the exact shape the creator expects.
- Factory methods enforce invariants.
- Missing and null fields follow the intended policy.
- Secondary constructors do not accidentally become unintended creators.
- Serialization produces JSON compatible with the creator.
- All Jackson versions supported by the project exhibit the expected behavior.

A round-trip test that merely serializes and deserializes the same object may not be enough. If both serializer and deserializer are wrong in matching ways, a round-trip test can still pass. Add fixed sample JSON payloads to protect the real contract.

## 12. Process for Selecting a Creator for a Class

When designing a class with multiple constructors or static factories, follow this sequence:

1. Determine the JSON shape: object, scalar, or nested structure.
2. Identify which constructor or factory creates a valid object from that data.
3. Choose PROPERTIES if parameters correspond to individual fields; choose DELEGATING if a single parameter accepts the entire JSON value.
4. Place @JsonCreator on the single object-creation path for that contract.
5. Use @JsonProperty to declare field names for multi-parameter creators or whenever explicit names are needed.
6. Specify missing, null, and default policies clearly.
7. If multiple JSON contracts exist, consider separate DTOs or adapters instead of making one creator guess multiple shapes.
8. Write tests using standalone sample JSON and round-trip tests.

## 13. Conclusion

A class can have multiple constructors and multiple static factory methods for business code. However, when Jackson deserializes, the object-creation path must be deterministic and match the JSON shape.

Use @JsonCreator to designate the constructor or factory method, @JsonProperty to map parameters to fields, PROPERTIES for JSON objects with multiple properties, and DELEGATING for a single JSON value passed into one parameter. When a class has many optional fields, a builder can be easier to maintain than a long constructor. For records, the canonical constructor usually meets the need and only requires annotations when the contract needs customization.

Keep invariants inside constructors/factories, keep JSON contracts explicit, and test the actual object-creation path. Doing so allows Jackson to construct immutable objects consistently without relying on guesswork when a class has multiple initialization paths.
