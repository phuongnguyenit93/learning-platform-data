# Binding Constructor Parameters to JSON Properties

A Java class does not have to provide a no-argument constructor and setters for Jackson to construct an object. For immutable classes, data is usually supplied through a constructor: each parameter receives a value, and the constructor assigns those values to final fields.

To do this, Jackson needs to know which constructor parameter corresponds to which JSON property. The @JsonCreator annotation identifies the constructor or factory method used to instantiate the object; @JsonProperty binds a JSON property name to each parameter. When Java names and JSON names differ, this annotation establishes a clear link between the two sides.

This is a key technique when mapping JSON into immutable DTOs, value objects, records, or types that disallow state changes after creation.

## 1. Why Does Jackson Need to Know Constructor Parameter Names?

Suppose the input JSON is:

~~~json
{
  "customer_id": "CUS-100",
  "display_name": "Linh"
}
~~~

In Java, we want to use camelCase property names:

~~~java
public final class CustomerRequest {
    private final String customerId;
    private final String displayName;

    public CustomerRequest(String customerId, String displayName) {
        this.customerId = customerId;
        this.displayName = displayName;
    }

    public String getCustomerId() {
        return customerId;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

The constructor requires two values, while JSON uses customer_id and display_name. Jackson needs to determine:

- The customerId parameter receives its value from the customer_id property.
- The displayName parameter receives its value from the display_name property.

Jackson cannot rely solely on the order of properties in JSON. JSON objects do not enforce a fixed field order, so a client may send display_name before customer_id and the result must still be identical.

Without parameter-name information or appropriate creator annotations, Jackson may fail to find a way to call the constructor and report an error that no suitable creator exists or that the property name for a parameter cannot be determined.

## 2. Using @JsonCreator and @JsonProperty

The most explicit and controllable approach is to mark the constructor with @JsonCreator and annotate each parameter with @JsonProperty.

~~~java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

public final class CustomerRequest {
    private final String customerId;
    private final String displayName;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public CustomerRequest(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("display_name") String displayName
    ) {
        this.customerId = customerId;
        this.displayName = displayName;
    }

    @JsonProperty("customer_id")
    public String getCustomerId() {
        return customerId;
    }

    @JsonProperty("display_name")
    public String getDisplayName() {
        return displayName;
    }
}
~~~

@JsonCreator(mode = JsonCreator.Mode.PROPERTIES) tells Jackson this constructor is invoked by extracting individual values from the properties of a JSON object.

@JsonProperty("customer_id") on the constructor parameter defines the corresponding input field name. The Java parameter name can be customerId, while the JSON name stays customer_id.

The annotations on getters determine the property names when serializing the object back to JSON. Declaring both directions explicitly keeps the contract readable and avoids relying on default naming rules.

Reading JSON:

~~~java
ObjectMapper mapper = new ObjectMapper();

String json = """
    {
      "customer_id": "CUS-100",
      "display_name": "Linh"
    }
    """;

CustomerRequest request =
    mapper.readValue(json, CustomerRequest.class);
~~~

Writing JSON back:

~~~java
String output = mapper.writeValueAsString(request);
~~~

The output reuses the declared wire names customer_id and display_name.

## 3. @JsonCreator Determines How Objects Are Created

@JsonCreator has these primary modes:

| Mode | Meaning |
|---|---|
| PROPERTIES | Extracts properties from a JSON object and passes each value to a constructor or factory method parameter. |
| DELEGATING | Passes the entire root JSON value to a single creator parameter. |
| DEFAULT | Lets Jackson apply default inference rules based on the creator and metadata. |

For multi-parameter constructors, PROPERTIES mode is usually the clearest choice:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public CustomerRequest(
    @JsonProperty("customer_id") String customerId,
    @JsonProperty("display_name") String displayName
) {
    this.customerId = customerId;
    this.displayName = displayName;
}
~~~

The corresponding JSON is an object with properties:

~~~json
{
  "customer_id": "CUS-100",
  "display_name": "Linh"
}
~~~

Jackson matches each property by name and invokes the constructor with the mapped values. Property order in JSON does not determine constructor parameter order.

### Property-Based Creators and Delegating Creators Differ

A single-parameter constructor can still have two distinct meanings.

If the constructor expects a JSON object containing a value property:

~~~java
public final class CustomerCodeRequest {
    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public CustomerCodeRequest(
        @JsonProperty("value") String value
    ) {
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
~~~

Input JSON must look like:

~~~json
{ "value": "CUS-100" }
~~~

If the constructor receives a JSON string directly:

~~~java
public final class CustomerCode {
    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public CustomerCode(String value) {
        this.value = value;
    }

    @JsonValue
    public String value() {
        return value;
    }
}
~~~

Input JSON looks like:

~~~json
"CUS-100"
~~~

In DELEGATING mode, Jackson passes the entire root value into the sole parameter. In PROPERTIES mode, Jackson looks up the property inside an object and passes that property's value to the parameter.

When a constructor has only one parameter, choose the mode matching the JSON shape required by the contract. Specifying mode explicitly avoids relying on inference rules that can vary across versions or configurations.

## 4. Java Parameter Names and JSON Property Names Do Not Have to Match

The constructor parameter name is the name in Java source code. The JSON property name is the wire name exchanged between two systems. These two names can differ:

| Java Parameter | JSON Property |
|---|---|
| customerId | customer_id |
| displayName | display_name |
| createdAt | created_at |
| orderNumber | order_no |

@JsonProperty lets you publish a stable JSON name without renaming Java variables or domain model fields.

This is especially helpful when:

- A legacy API uses snake_case while Java code uses camelCase.
- JSON names are part of a public contract and cannot be changed arbitrarily.
- The domain model uses internal names different from external terminology.
- An application integrates with a system that has its own naming conventions.

You can use @JsonNaming or a global naming strategy to transform naming conventions, such as camelCase to snake_case. However, @JsonProperty is better suited when a specific property needs a fixed wire name.

If you need to accept multiple legacy names on read while emitting only one canonical name on write, consider @JsonAlias on the property. Aliases primarily support deserialization; the canonical serialization name is still governed by the primary property.

## 5. Do Not Depend on JSON Property Order

A JSON object is a collection of name-value pairs. The following two payloads are structurally equivalent:

~~~json
{
  "customer_id": "CUS-100",
  "display_name": "Linh"
}
~~~

~~~json
{
  "display_name": "Linh",
  "customer_id": "CUS-100"
}
~~~

With a property-based creator, Jackson binds values by property name. Both inputs must produce the same object.

That is why you should not design constructor binding around the idea that "the first parameter takes the first value in JSON, the second parameter takes the second value". A JSON object is not a positional argument list.

Property names must match the contract. If JSON sends customerId while the constructor expects customer_id, Jackson will not treat them as equivalent without a matching naming strategy or alias.

## 6. Inferring Parameter Names from Java Metadata

You do not always have to put @JsonProperty on every parameter. Java can store parameter names in bytecode when compiled with the -parameters option. Jackson provides a module to read this metadata: jackson-module-parameter-names.

Declare the dependency, letting your BOM manage the version:

~~~groovy
dependencies {
    implementation "com.fasterxml.jackson.module:jackson-module-parameter-names"
}
~~~

Enable retaining parameter names during compilation in Gradle:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add("-parameters")
}
~~~

Register the module:

~~~java
import com.fasterxml.jackson.module.paramnames.ParameterNamesModule;
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper mapper = JsonMapper.builder()
    .addModule(new ParameterNamesModule())
    .build();
~~~

Parameter names can then be inferred from the constructor:

~~~java
public final class CustomerRequest {
    private final String customerId;
    private final String displayName;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public CustomerRequest(String customerId, String displayName) {
        this.customerId = customerId;
        this.displayName = displayName;
    }
}
~~~

In this example, the default wire names are customerId and displayName, unless a naming strategy or other annotations alter the naming.

Three conditions must be distinguished:

1. The compiler must retain parameter names via -parameters.
2. The parameter-names module must be on the classpath and registered or auto-discovered by the framework configuration.
3. Jackson must identify the constructor as a valid creator; writing @JsonCreator explicitly makes this intent clear.

Without -parameters, reflection may only return synthetic names like arg0 and arg1 instead of source names. The module cannot recover names stripped from bytecode.

Parameter-name inference is convenient when Java names and JSON names match. When wire names differ from Java names or represent a contract that must stay independent of compilation settings, explicit @JsonProperty is generally safer.

## 7. Constructor Binding with Java Records

Records are designed to represent immutable data. Record components simultaneously define state, accessors, and the canonical constructor.

Example:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public record CustomerRequest(
    @JsonProperty("customer_id") String customerId,
    @JsonProperty("display_name") String displayName
) {}
~~~

Jackson supports Java records starting from the Jackson 2.12 line. In versions supporting records, Jackson can use the canonical constructor and record component names to instantiate objects.

When component names match JSON names, annotations may be unnecessary. When wire names differ from component names, @JsonProperty makes the mapping explicit.

Reading JSON:

~~~java
CustomerRequest request = mapper.readValue(
    """
    {
      "customer_id": "CUS-100",
      "display_name": "Linh"
    }
    """,
    CustomerRequest.class
);
~~~

Records reduce constructor and accessor boilerplate, while the binding principle stays the same: Jackson still needs to know how to map JSON properties to canonical constructor parameters.

When using Jackson older than 2.12, do not assume records are supported the same way as in newer versions. Check your actual version and upgrade the full dependency set via the appropriate BOM if needed.

## 8. Handling Missing Parameters and Null Values

Binding parameter names to properties only solves mapping. It does not automatically verify whether data is valid.

For example, JSON missing display_name:

~~~json
{
  "customer_id": "CUS-100"
}
~~~

And JSON with display_name set to null:

~~~json
{
  "customer_id": "CUS-100",
  "display_name": null
}
~~~

These two cases differ:

- **Missing property**: the producer omitted the field.
- **Null**: the producer sent the field with a null value.

You can mark creator properties as required:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public CustomerRequest(
    @JsonProperty(value = "customer_id", required = true)
    String customerId,

    @JsonProperty(value = "display_name", required = true)
    String displayName
) {
    this.customerId = customerId;
    this.displayName = displayName;
}
~~~

required = true expresses that the property must be present for a creator property. FAIL_ON_MISSING_CREATOR_PROPERTIES can also be used to require creator properties not be omitted.

Example:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
    .build();
~~~

Having a property present with null is a separate rule. You can consider FAIL_ON_NULL_CREATOR_PROPERTIES or @JsonSetter(nulls = Nulls.FAIL) depending on modeling and Jackson version. For string values, validation such as @NotBlank also checks empty or whitespace-only strings.

Jackson constructing an object does not mean the data is business-valid. If customerId must not be blank, perform explicit validation at the proper layer—for instance via Bean Validation or checks inside the constructor or domain model.

## 9. Multi-Parameter Constructors, Overloaded Constructors, and Factory Methods

A class may have multiple constructors:

~~~java
public final class Money {
    private final BigDecimal amount;
    private final String currency;

    public Money(BigDecimal amount) {
        this(amount, "VND");
    }

    public Money(BigDecimal amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }
}
~~~

During deserialization, Jackson must know which constructor is the creator. When multiple constructors exist, do not leave constructor selection to ambiguous inference.

Annotate the intended constructor:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Money(
    @JsonProperty("amount") BigDecimal amount,
    @JsonProperty("currency") String currency
) {
    this.amount = amount;
    this.currency = currency;
}
~~~

Or use a static factory method:

~~~java
public final class Money {
    private final BigDecimal amount;
    private final String currency;

    private Money(BigDecimal amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public static Money create(
        @JsonProperty("amount") BigDecimal amount,
        @JsonProperty("currency") String currency
    ) {
        return new Money(amount, currency);
    }
}
~~~

Factory methods are useful when object creation needs condition checks, value normalization, or hiding the constructor. Jackson invokes the annotated method to obtain the object.

Do not annotate multiple competing creators for the same type if Jackson cannot distinguish them unambiguously. If multiple valid JSON representations exist, design creators and modes explicitly and test each input format.

## 10. Naming Strategies and Aliases

A mapper can apply a naming strategy to translate Java property names into JSON names:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
~~~

For a Java type with a customerId property, the naming strategy can produce the JSON name customer_id.

When constructor parameters rely on inferred names, the naming strategy also participates in determining property names according to mapper configuration. If the contract demands a special name or one outside the general rule, declaring @JsonProperty directly on the creator parameter clarifies intent.

If both old and new names must be accepted during a transition, use an alias:

~~~java
public record CustomerRequest(
    @JsonProperty("customer_id")
    @JsonAlias("customerId")
    String customerId
) {}
~~~

In this example, customer_id is the canonical name used for serialization; customerId is an extra name accepted during deserialization. Add aliases only when the contract requires supporting older producers. Leaving aliases indefinitely forces the application to continue supporting multiple payload shapes.

## 11. Verifying Constructor Binding with Unit Tests

Tests should verify at least three things:

- JSON names differing from Java parameter names still map accurately.
- Property order in the object does not affect the result.
- Re-serialization uses the published wire names.

Example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import org.junit.jupiter.api.Test;

class CustomerRequestTest {

    record CustomerRequest(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("display_name") String displayName
    ) {}

    private final ObjectMapper mapper = JsonMapper.builder().build();

    @Test
    void bindsConstructorParametersByJsonPropertyName() throws Exception {
        String json = """
            {
              "display_name": "Linh",
              "customer_id": "CUS-100"
            }
            """;

        CustomerRequest request =
            mapper.readValue(json, CustomerRequest.class);

        assertEquals("CUS-100", request.customerId());
        assertEquals("Linh", request.displayName());
    }

    @Test
    void serializesUsingTheDeclaredWireNames() throws Exception {
        CustomerRequest request =
            new CustomerRequest("CUS-100", "Linh");

        String json = mapper.writeValueAsString(request);

        assertEquals(
            mapper.readTree("""
                {
                  "customer_id": "CUS-100",
                  "display_name": "Linh"
                }
                """),
            mapper.readTree(json)
        );
    }
}
~~~

The example uses a record for concise tests; Jackson requires a version supporting records. For regular classes, apply the same principle: annotate the creator and each parameter, then assert getters or serialized output properties.

If a class has overloaded constructors, add tests verifying that the intended creator is invoked. If parameters are required or disallow null, add separate tests for missing fields and null fields to confirm the policy is enforced.

## 12. Troubleshooting When Jackson Cannot Create an Object

Common error messages include:

- Cannot construct instance ... no Creators, like default constructor, exist: Jackson could not find a suitable creator to instantiate the object.
- Argument ... has no property name: a multi-parameter constructor lacks property names for Jackson to bind each parameter.
- Missing required creator property: JSON is missing a property marked required or enforced by reader configuration.
- ValueInstantiationException: the constructor or factory method was called but threw an exception during instantiation.

Troubleshooting should start from the specific cause:

1. Verify whether input JSON has the object or scalar shape expected by the creator.
2. Check whether @JsonCreator is placed on the right constructor or factory method.
3. Check whether each parameter has @JsonProperty with the right wire name.
4. If relying on inferred parameter names, confirm the compiler has -parameters and the parameter-names module is registered.
5. Check whether the constructor throws an exception due to validation or invalid data.
6. Verify that the Jackson version and supporting modules in use are compatible.

Do not add a no-arg constructor and setters just to silence an error if the design goal is an immutable class. Treat the creator as part of the deserialization contract and configure it explicitly.

## Conclusion

Jackson can construct immutable objects by calling a constructor or factory method. @JsonCreator designates the chosen creator, while @JsonProperty maps each parameter to a JSON property name. As a result, Java names can differ from wire names and mapping does not depend on field order in the JSON object.

When parameter names are inferred from bytecode, retain metadata via -parameters and register ParameterNamesModule; for public contracts or wire names differing from Java conventions, explicit annotations are generally easier to control. Test missing data, nulls, overloaded constructors, and round-trip serialization to ensure both exchange directions stay consistent.
