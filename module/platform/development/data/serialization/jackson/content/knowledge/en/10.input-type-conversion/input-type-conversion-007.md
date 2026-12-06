# Configuring Type Conversion by Type Group and Specific Type

When reading JSON, Jackson often has to convert input values into the Java types required by properties. A JSON field may be a number while the Java property is String; a string may contain digits while the target property is Integer; an empty array may be passed into a collection property, or an empty string may be used for an object type. These cases are collectively known as coercion (converting or coercing input data types).

Jackson has default rules for handling many input forms. However, default rules do not always match an API contract or business requirements. Some APIs accept numeric strings while others require numbers to be sent as JSON numbers; in some cases empty strings are treated as null, whereas on other fields empty strings must be rejected.

Starting in Jackson Databind 2.12, the CoercionConfig mechanism allows setting policies by **logical type group** or by **specific Java class**. This lets the application precisely control which input shapes are converted, rejected, turned into null, or turned into empty values.

## 1. What Is Coercion?

Coercion occurs when a JSON token's shape or type does not directly match the target Java type, yet Jackson is permitted to convert it under a rule.

Example JSON:

~~~json
{
  "quantity": "12",
  "price": 19.5,
  "active": "true"
}
~~~

Java model:

~~~java
public class ProductRequest {
    private Integer quantity;
    private BigDecimal price;
    private Boolean active;

    // Getters and setters
}
~~~

In this example:

- quantity receives a JSON string with numeric content while the Java type is Integer.
- price receives a JSON number with a fractional part while the Java type is BigDecimal.
- active receives a JSON string with boolean content while the Java type is Boolean.

Jackson can support several such scalar conversions. If an application wants the API to accept only the exact matching JSON types, it can configure rejection of unwanted input shapes.

Coercion should be distinguished from converting between two Java types in application code. Jackson's coercion configuration controls how deserializers interpret JSON tokens when constructing Java values.

## 2. Two Configuration Levels: Logical Type Group and Specific Java Class

Jackson organizes target types into logical groups. For example, integer types belong to Integer, floating-point types belong to Float, strings belong to Textual, and ordinary bean classes belong to POJO.

Configuration can be applied at two scopes (alongside defaults):

| Scope | API | Effect |
|---|---|---|
| Global defaults | coercionConfigDefaults() | Fallback rules for types when no more specific configuration exists |
| Logical type group | coercionConfigFor(LogicalType.Integer) | Applies to target types belonging to the same logical group |
| Specific Java class | coercionConfigFor(BigDecimal.class) | Customized specifically for an identified Java type |

Logical type groups help set broad policies. Class-specific configuration is used to create an exception for one type within a group.

For instance, an application might allow floating-point types to accept numeric strings, while requiring BigDecimal specifically to receive a JSON number so monetary values are not accidentally sent as strings.

## 3. Components of CoercionConfig

The coercion API uses three core concepts:

- **LogicalType:** the target Java type group.
- **CoercionInputShape:** the shape of the input JSON token.
- **CoercionAction:** the action Jackson performs upon encountering that input shape.

Commonly used classes and enums:

~~~java
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.type.LogicalType;
~~~

### LogicalType

Some commonly encountered logical type groups:

| LogicalType | Typical Java types or data groups |
|---|---|
| Integer | byte, short, int, long, integer wrappers, BigInteger |
| Float | float, double, Float, Double, BigDecimal |
| Boolean | boolean and Boolean |
| Textual | String and text types |
| Enum | Enum types |
| DateTime | Date/time types with corresponding deserializers |
| POJO | Beans or ordinary Java objects |
| Array | Java array types |
| Collection | List, Set, and other collections |
| Map | Map and key/value mapping types |
| Binary | Binary data |
| OtherScalar | Certain scalar types outside the specialized groups above |

LogicalType describes the group of the target type, not the JSON token type being read. For example, if the Java property is Integer while JSON sends the string "12", the target type still belongs to LogicalType.Integer and the input shape is CoercionInputShape.String.

### CoercionInputShape

CoercionInputShape describes the data shape Jackson receives:

| Input shape | Meaning |
|---|---|
| Array | JSON array |
| Object | JSON object |
| Integer | JSON number without fractional part |
| Float | JSON number with fractional part or floating-point form |
| Boolean | JSON true or false |
| String | Ordinary JSON string |
| Binary | Binary data |
| EmptyArray | Empty JSON array |
| EmptyObject | Empty JSON object |
| EmptyString | Empty JSON string |

EmptyString, EmptyArray, and EmptyObject are separate cases. Do not assume they are always equivalent to ordinary String, Array, or Object.

### CoercionAction

CoercionAction specifies how Jackson handles the input:

| Action | Behavior |
|---|---|
| TryConvert | Attempt conversion per normal deserializer rules |
| Fail | Reject input and raise a mapping error |
| AsNull | Treat input value as null |
| AsEmpty | Ask the deserializer to provide an empty value of the target type |

AsEmpty does not mean every type receives the same value. The empty value depends on the target type and deserializer. For example, a collection type may return an empty collection, a textual type may return an empty string; other types may have their own behavior or lack a suitable empty value.

TryConvert also does not guarantee every value converts successfully. It allows Jackson to try normal conversion rules; if content is invalid or the target type does not support that conversion, reading can still fail.

## 4. Configuring by Logical Type Group

To apply a policy to an entire type group, use ObjectMapper.coercionConfigFor(LogicalType):

~~~java
ObjectMapper mapper = JsonMapper.builder().build();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
~~~

This setting tells Jackson to reject JSON strings when the target is a type in the Integer group. For example, an Integer property will no longer accept the string "12" through ordinary scalar coercion.

~~~json
{
  "quantity": "12"
}
~~~

If quantity has type Integer, reading fails instead of converting the string to a number. Correctly typed input is still accepted:

~~~json
{
  "quantity": 12
}
~~~

Because the policy is set on LogicalType.Integer, it can affect multiple integer types such as Integer, Long, Short, Byte, or BigInteger. This is useful when the API contract stipulates that all integer values must be sent as JSON numbers.

### Example policies per group

Multiple groups can be configured independently:

~~~java
ObjectMapper mapper = JsonMapper.builder().build();

// Reject strings for integer types.
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );

// Reject floating-point numbers for integer types.
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.Float,
        CoercionAction.Fail
    );

// Allow attempting string-to-float conversion.
mapper.coercionConfigFor(LogicalType.Float)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.TryConvert
    );

// Do not coerce arbitrary strings into Boolean.
mapper.coercionConfigFor(LogicalType.Boolean)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
~~~

After configuration:

| Target type | Input JSON | Policy |
|---|---|---|
| Integer | 12 | Matching JSON type, read normally |
| Integer | "12" | Fail |
| Integer | 12.5 | Fail |
| Double | "12.5" | TryConvert |
| Boolean | "true" | Fail |
| Boolean | true | Matching JSON type, read normally |

The rules above only describe configured coercions. Input types that naturally match the deserializer continue to be handled under normal rules.

## 5. Configuring Separately for a Specific Java Class

When one type needs a policy different from others in its group, use the overload taking a Class:

~~~java
mapper.coercionConfigFor(BigDecimal.class)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
~~~

Suppose the mapper already allows the Float group to accept numeric strings:

~~~java
mapper.coercionConfigFor(LogicalType.Float)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.TryConvert
    );

// BigDecimal specifically does not accept strings.
mapper.coercionConfigFor(BigDecimal.class)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
~~~

Other floating-point types can then continue using the group policy while BigDecimal follows its own rule. This is helpful when types in the same group have different business requirements.

Example DTO:

~~~java
public class Invoice {
    private Double exchangeRate;
    private BigDecimal totalAmount;

    public Double getExchangeRate() {
        return exchangeRate;
    }

    public void setExchangeRate(Double exchangeRate) {
        this.exchangeRate = exchangeRate;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
~~~

With the configuration illustrated above, the following JSON can be read if exchangeRate accepts numeric strings, whereas totalAmount must be a JSON number:

~~~json
{
  "exchangeRate": "1.25",
  "totalAmount": 250000.00
}
~~~

If totalAmount is sent as the string "250000.00", the class-specific BigDecimal configuration instructs Jackson to reject it.

## 6. Configuration Resolution Order

Jackson looks up coercion policies by specificity. In principle, configuration for the specific target class is checked first, followed by the LogicalType group, and then the global defaults.

~~~text
Target Java type
      │
      ▼
Specific Class configuration
      │  if no matching action
      ▼
LogicalType configuration
      │  if no matching action
      ▼
Default coercion configuration
      │  if still no action
      ▼
Jackson default/fallback rules
~~~

An important point is that a specific configuration overrides only the exact input shape it declares. If the specific class has no action for an input shape, Jackson continues checking the logical group or defaults.

For example:

~~~java
mapper.coercionConfigFor(LogicalType.Float)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.TryConvert
    );

mapper.coercionConfigFor(BigDecimal.class)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
~~~

For BigDecimal and a JSON string, the class-specific configuration takes precedence. For Double and a JSON string, there is no class override, so the Float group policy is used.

When designing configurations, place common policies at the logical group level and add class-level overrides only when there is a clear business reason. This avoids an unwieldy list of exception configurations.

## 7. Global Default Configuration

ObjectMapper provides coercionConfigDefaults() to set fallback behavior for types without a more specific configuration:

~~~java
ObjectMapper mapper = JsonMapper.builder().build();

mapper.coercionConfigDefaults()
    .setCoercion(
        CoercionInputShape.EmptyString,
        CoercionAction.AsNull
    );
~~~

This example treats empty strings as null at the global default level, unless overridden by a group or class-specific configuration for that case.

Defaults can be used to establish a broad baseline policy, then refined per group:

~~~java
mapper.coercionConfigDefaults()
    .setCoercion(
        CoercionInputShape.EmptyString,
        CoercionAction.AsNull
    );

mapper.coercionConfigFor(LogicalType.Textual)
    .setCoercion(
        CoercionInputShape.EmptyString,
        CoercionAction.AsEmpty
    );

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.EmptyString,
        CoercionAction.Fail
    );
~~~

In this example, empty strings have different policies depending on the target type:

- For Textual, it can convert to the empty value of the text type.
- For Integer, it is rejected.
- For types without a specific configuration, the default is AsNull.

The exact outcome of AsNull and AsEmpty still depends on the deserializer and target type. In particular, if a null result is assigned to a primitive property, primitive null-handling features can further affect the outcome.

## 8. Distinguishing String, EmptyString, and Whitespace-Only Strings

CoercionInputShape.String and CoercionInputShape.EmptyString allow separating ordinary strings from empty strings.

For example:

~~~json
{
  "quantity": "",
  "description": "Keyboard"
}
~~~

They can be configured separately:

~~~java
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.EmptyString,
        CoercionAction.AsNull
    );

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
~~~

For Integer, an empty string can become null while a non-empty string like "12" is rejected. These are two separate rules.

Whitespace-only strings like "   " are not necessarily treated identically to empty strings across all configurations and versions. Jackson has a blank-as-empty setting in coercion configuration. When the contract needs to distinguish or normalize whitespace, explicitly verify the behavior of the version in use and consider normalizing input in a separate layer.

Do not assume all String values are automatically trimmed before coercion. If business rules require stripping whitespace, specify it explicitly in a deserializer, setter, creator, or validation layer.

## 9. Controlling Empty Strings for POJOs and Collections

A common scenario is an API sending an empty string for a field that is normally an object:

~~~json
{
  "address": ""
}
~~~

If address is of type Address, Jackson may reject it because a string is not a JSON object. If the contract treats empty strings as null, you can configure the POJO group:

~~~java
mapper.coercionConfigFor(LogicalType.POJO)
    .setCoercion(
        CoercionInputShape.EmptyString,
        CoercionAction.AsNull
    );
~~~

Similarly, policies can be set for collections:

~~~java
mapper.coercionConfigFor(LogicalType.Collection)
    .setCoercion(
        CoercionInputShape.EmptyArray,
        CoercionAction.AsEmpty
    );
~~~

However, an empty JSON array is already a valid shape for a collection; configuring EmptyArray makes sense when explicitly specifying target-type coercion behavior or overriding defaults. For empty strings, decide separately because a string is not an array.

If an API sends:

~~~json
{
  "items": ""
}
~~~

and items has type List<Item>, a policy for LogicalType.Collection and EmptyString can be considered. Convert to null or an empty collection only when the data contract defines that meaning.

## 10. Converting Between Integers and Floating-Point Numbers

An important case is a JSON number with a fractional part read into an integer type:

~~~json
{
  "quantity": 12.7
}
~~~

If the Java property is Integer, Jackson may have a rule converting floats to integers. To reject this input for the entire Integer group:

~~~java
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.Float,
        CoercionAction.Fail
    );
~~~

This policy is useful when quantities, counts, or integral identifiers must be true integers. It prevents the application from silently accepting a decimal number for an integral property.

If only one type needs to be stricter, configure by class:

~~~java
mapper.coercionConfigFor(Integer.class)
    .setCoercion(
        CoercionInputShape.Float,
        CoercionAction.Fail
    );
~~~

When needing to apply to both primitive int and wrapper Integer, check the actual property types and configure accordingly by class if needed. Configuring by LogicalType.Integer is usually preferable when the policy should apply to the entire integer group.

## 11. Boolean and Enum

Booleans can encounter string inputs such as "true", "false", "yes", "no", or numeric 0/1 depending on configuration and conversion rules. If the API requires true JSON booleans, reject other scalars:

~~~java
mapper.coercionConfigFor(LogicalType.Boolean)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );

mapper.coercionConfigFor(LogicalType.Boolean)
    .setCoercion(
        CoercionInputShape.Integer,
        CoercionAction.Fail
    );
~~~

Compliant JSON:

~~~json
{
  "enabled": true
}
~~~

Non-compliant JSON under this policy:

~~~json
{
  "enabled": "true"
}
~~~

Enums may also need separate policies when receiving numbers or strings. For example, an application wants to accept only enum names, not ordinals:

~~~java
mapper.coercionConfigFor(LogicalType.Enum)
    .setCoercion(
        CoercionInputShape.Integer,
        CoercionAction.Fail
    );
~~~

String input:

~~~json
{
  "status": "ACTIVE"
}
~~~

Numeric input:

~~~json
{
  "status": 1
}
~~~

If the policy requires enum names, reject numbers to avoid depending on enum declaration order. Mapping invalid strings to enums remains subject to enum deserializer rules and related features.

## 12. Class-Specific Coercion for Domain Types

Not every Java type is categorized as Integer, Float, or Textual. A custom value object class may require its own coercion rules.

For example:

~~~java
public class OrderNumber {
    private final String value;

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public OrderNumber(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Order number is required");
        }
        this.value = value;
    }

    @JsonValue
    public String getValue() {
        return value;
    }
}
~~~

You can set a specific rule for OrderNumber:

~~~java
mapper.coercionConfigFor(OrderNumber.class)
    .setCoercion(
        CoercionInputShape.Integer,
        CoercionAction.Fail
    );
~~~

If the contract requires order numbers to always be JSON strings, the configuration above rejects integers before Jackson attempts to convert them into String for the creator. Other OrderNumber-like types can have their own rules without affecting all of LogicalType.Textual.

With custom deserializers or complex creators, coercion can interact with custom conversion logic. Understand the order in which Jackson invokes deserializers and creators for that type; do not treat CoercionConfig as a validation mechanism replacing constructors or custom deserializers.

## 13. CoercionConfig and Legacy Conversion Features

Before CoercionConfig, Jackson provided several features to control conversions. They may still appear in codebases:

| Feature | Common scope or purpose |
|---|---|
| MapperFeature.ALLOW_COERCION_OF_SCALARS | Controls whether certain coercions between scalars are permitted |
| DeserializationFeature.ACCEPT_FLOAT_AS_INT | Controls accepting floating-point numbers for integral types |
| DeserializationFeature.ACCEPT_EMPTY_STRING_AS_NULL_OBJECT | Controls certain cases where empty strings are treated as null for objects |
| DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES | Controls errors when null is assigned to primitive types |

CoercionConfig provides granular configuration by input shape and target type. Instead of simply toggling a broad behavior on or off, the application can set different actions per type group or specific class.

For example, ACCEPT_FLOAT_AS_INT is a familiar feature to control float-to-integer. With CoercionConfig, it can be expressed more explicitly:

~~~java
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.Float,
        CoercionAction.Fail
    );
~~~

In projects using both legacy features and CoercionConfig, consult documentation for the exact Jackson version to understand the relationship between settings and fallback defaults. Avoid configuring the two mechanisms in conflicting directions and guessing precedence. Choose a single clear, centralized policy and verify it with representative data.

## 14. Configuring Coercion When Creating ObjectMapper

CoercionConfig is part of mapper configuration. Create the mapper first, then configure coercion before use:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .build();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );

mapper.coercionConfigFor(BigDecimal.class)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );

// Only start sharing and reading/writing after configuration is complete.
~~~

Configuration can be grouped into a factory method:

~~~java
public final class JacksonConfiguration {

    private JacksonConfiguration() {
    }

    public static ObjectMapper createMapper() {
        ObjectMapper mapper = JsonMapper.builder().build();

        mapper.coercionConfigFor(LogicalType.Integer)
            .setCoercion(
                CoercionInputShape.String,
                CoercionAction.Fail
            );

        mapper.coercionConfigFor(LogicalType.Integer)
            .setCoercion(
                CoercionInputShape.Float,
                CoercionAction.Fail
            );

        mapper.coercionConfigFor(LogicalType.Boolean)
            .setCoercion(
                CoercionInputShape.String,
                CoercionAction.Fail
            );

        return mapper;
    }
}
~~~

Once a mapper has been published and used concurrently, do not continue mutating coercion config. Complete configuration during initialization and reuse the configured mapper.

## 15. Separating Policies with ObjectReader

If two ingestion paths have different policies, use separate mappers or create readers tailored to the configuration. ObjectReader allows attaching per-operation read settings without mutating the base mapper.

For example:

~~~java
ObjectMapper mapper = new ObjectMapper();

ObjectReader strictReader = mapper.readerFor(ProductRequest.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectReader tolerantReader = mapper.readerFor(ProductRequest.class)
    .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

For coercion, reader APIs have per-operation configuration options depending on the Jackson version. If CoercionConfig needs to change for a target type, the most controllable approach is creating a separate mapper configured specifically for that policy or using reader/configuration APIs supported by the project's version. Do not toggle coercion directly on a shared mapper across requests.

A practical design may use:

- A strict mapper for public APIs requiring strictly typed JSON.
- A compatibility mapper for legacy sources still sending numeric strings.
- Immutable readers/writers to adjust per-operation features when underlying coercion does not need to change.

Two mappers can share the same modules or naming strategies, but must finish their separate configurations before being used.

## 16. Testing Coercion Behavior

When configuring type conversion, test both accepted cases and rejected cases. For example:

~~~java
public class QuantityRequest {
    private Integer quantity;

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
~~~

Configuration rejecting strings for the Integer group:

~~~java
ObjectMapper mapper = JsonMapper.builder().build();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
~~~

Valid JSON:

~~~json
{"quantity": 12}
~~~

Invalid JSON under the policy:

~~~json
{"quantity": "12"}
~~~

Testing with JUnit:

~~~java
class QuantityRequestTest {

    private final ObjectMapper mapper = createMapper();

    private static ObjectMapper createMapper() {
        ObjectMapper mapper = JsonMapper.builder().build();
        mapper.coercionConfigFor(LogicalType.Integer)
            .setCoercion(
                CoercionInputShape.String,
                CoercionAction.Fail
            );
        return mapper;
    }

    @Test
    void acceptsIntegerToken() throws Exception {
        QuantityRequest request = mapper.readValue(
            "{\"quantity\":12}",
            QuantityRequest.class
        );

        assertEquals(12, request.getQuantity());
    }

    @Test
    void rejectsNumericString() {
        assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(
                "{\"quantity\":\"12\"}",
                QuantityRequest.class
            )
        );
    }
}
~~~

Beyond these two cases, also test:

- JSON null.
- Empty strings and whitespace-only strings.
- Floating-point numbers for integral properties.
- Empty arrays or empty objects.
- Both primitive and wrapper types.
- Specific types with overrides compared to group policy.
- Valid data that falls outside the target type's value domain.

The goal is to confirm the coercion policy has the right scope without accidentally altering other types.

## 17. Reading Coercion Errors

When the action is Fail or TryConvert fails, Jackson typically throws a databinding error. The exact exception type and message depend on the target type, JSON token, and Jackson version.

For instance, if quantity is Integer while JSON passes "many", Jackson cannot convert the content into an integer. If Fail is configured for String, even a valid numeric string "12" is rejected per policy.

These two errors carry different meanings:

| Input | Policy | Error meaning |
|---|---|---|
| "12" | Fail for String | JSON shape is not permitted by the contract |
| "many" | TryConvert | Shape can be attempted, but content cannot convert to a number |
| 12.5 | Fail for Float | Floating-point token not accepted for integral type |
| null | Fail or matching null feature | Null value not permitted for that property |

At the application layer, catch JsonProcessingException or specific databind exceptions to translate them into input error responses. Avoid relying strictly on message text because messages can change across versions.

## 18. Notes on Choosing AsNull and AsEmpty

AsNull and AsEmpty look similar but express two different meanings:

- AsNull treats the input as null. This fits when an empty string means no value was provided.
- AsEmpty asks the deserializer to create an empty value of the target type. This fits when the application wants to keep an object or collection in an empty state.

Example with a collection property:

~~~java
public class SearchRequest {
    private List<String> tags;

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
~~~

If input is handled as AsEmpty, the collection deserializer can return an empty collection. If AsNull, the property receives null unless another null-handling rule applies.

For primitive types, AsNull cannot produce an actual Java null value. Final behavior depends on features such as FAIL_ON_NULL_FOR_PRIMITIVES. Therefore, when representing an absent value, wrapper types are generally clearer than primitives.

## 19. Scope of Impact and Policy Design

When adding coercion config, identify the exact target types and input shapes to control:

1. If the rule applies to all integer types, configure LogicalType.Integer.
2. If only a specific type needs an exception, configure its corresponding Class.
3. If the rule is a general fallback, use coercionConfigDefaults().
4. If only empty strings matter, use EmptyString instead of applying broadly to all String values.
5. If floats should be rejected for integers, configure input shape Float for the Integer group or specific class.
6. If input should become null or an empty value, choose AsNull or AsEmpty and clarify business semantics.
7. Finalize configuration before the mapper is shared and used.

Do not enable broad coercion just to make one legacy API work if doing so lets other APIs accept malformed data. Separating mappers by integration domain or using policies specific to target types is easier to control.

## 20. Comprehensive Multi-Level Configuration Example

The following example illustrates global defaults, logical groups, and specific types:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.type.LogicalType;

import java.math.BigDecimal;

public final class ApiMapperFactory {

    private ApiMapperFactory() {
    }

    public static ObjectMapper create() {
        ObjectMapper mapper = JsonMapper.builder().build();

        // Fallback: empty strings are treated as null.
        mapper.coercionConfigDefaults()
            .setCoercion(
                CoercionInputShape.EmptyString,
                CoercionAction.AsNull
            );

        // Integer group does not accept numeric strings.
        mapper.coercionConfigFor(LogicalType.Integer)
            .setCoercion(
                CoercionInputShape.String,
                CoercionAction.Fail
            );

        // Integer group does not accept floating-point numbers.
        mapper.coercionConfigFor(LogicalType.Integer)
            .setCoercion(
                CoercionInputShape.Float,
                CoercionAction.Fail
            );

        // Boolean group accepts only boolean tokens.
        mapper.coercionConfigFor(LogicalType.Boolean)
            .setCoercion(
                CoercionInputShape.String,
                CoercionAction.Fail
            );

        // BigDecimal specifically rejects numeric strings,
        // even if the Float group has a different policy.
        mapper.coercionConfigFor(BigDecimal.class)
            .setCoercion(
                CoercionInputShape.String,
                CoercionAction.Fail
            );

        return mapper;
    }
}
~~~

In this example:

- Global defaults treat EmptyString as null.
- The Integer group rejects strings and floats.
- The Boolean group rejects strings.
- BigDecimal has its own policy for String.

This illustrates a configuration for an API requiring strictly typed JSON inputs. Another system might choose TryConvert for numeric strings or AsEmpty for certain collection fields. What matters is that every behavior is selected based on the data contract and desired scope of impact.

## 21. Choosing Configuration by Need

| Requirement | Configuration to consider |
|---|---|
| All integers reject strings | LogicalType.Integer + String + Fail |
| All integers reject floats | LogicalType.Integer + Float + Fail |
| Only BigDecimal rejects strings | BigDecimal.class + String + Fail |
| Empty strings become null by default | coercionConfigDefaults + EmptyString + AsNull |
| Empty strings become empty value for textual group | LogicalType.Textual + EmptyString + AsEmpty |
| Booleans do not accept strings | LogicalType.Boolean + String + Fail |
| Enums do not accept numeric ordinals | LogicalType.Enum + Integer + Fail |
| A domain class has custom rules | coercionConfigFor(MyType.class) |

CoercionConfig helps Jackson handle inputs intentionally rather than relying entirely on default conversion rules. Group-level configuration keeps policies consistent across related types; class-level configuration allows creating exceptions without affecting the rest. By combining both levels with global defaults, the application can clearly express which data is converted, which is rejected, and which is treated as null or empty.
