# Distinguishing Handling of Null, Missing Values, and Wrong-Type Data

## 1. Three Distinct Input States

When Jackson reads JSON into a Java object, three situations are often confused:

1. **Explicit null value:** the property is present in JSON and its value is null.
2. **Missing value:** the property does not appear in JSON at all.
3. **Wrong-type data:** the property is present, but its value does not match the type the application expects.

For example, with a quantity property:

~~~json
{}
~~~

The quantity property is missing.

~~~json
{"quantity": null}
~~~

The quantity property is present with a JSON null value.

~~~json
{"quantity": "twelve"}
~~~

The quantity property is present with a string type, while the application expects an integer.

These three states often carry different business meanings. In a partial update request:

- A missing field may mean keeping the current value unchanged.
- Null may mean clearing the value or setting an unknown state.
- A wrong-type value is usually invalid data and should raise an error.

A custom deserializer needs to respect this distinction. Importantly, Jackson does not handle all three states through the same deserialize() call.

## 2. Jackson Handles JSON Null via the Null Value Provider

During deserialization, when the parser encounters a JSON null token, Jackson normally does not invoke the custom deserializer's deserialize() method as it does for a non-null value. Instead, null is handled through the property's null value provider, typically obtaining the value from the deserializer's getNullValue() method.

For example, a custom deserializer:

~~~java
public class StrictIntegerDeserializer
        extends StdDeserializer<Integer> {

    public StrictIntegerDeserializer() {
        super(Integer.class);
    }

    @Override
    public Integer deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {
        // Handle non-null tokens.
        return parser.getIntValue();
    }
}
~~~

If the JSON contains:

~~~json
{"quantity": null}
~~~

do not assume the code inside deserialize() will receive the VALUE_NULL token. Under default handling, Jackson asks the deserializer for the null value via getNullValue(context). This method returns Java null by default in many deserializers.

You can override it explicitly:

~~~java
@Override
public Integer getNullValue(DeserializationContext context)
        throws JsonMappingException {
    return null;
}
~~~

When the property is an Integer wrapper, Jackson can assign this null value to the property. If you want null converted into a special value, you can return that value from getNullValue(), but only when the data contract clearly defines that replacement meaning.

For example, turning null into 0 can erase the difference between "the client sent null" and "the client sent 0". Do not choose a substitute value solely to avoid null if the two states have different meanings.

## 3. A Missing Property Produces No JSON Token

A missing property has no corresponding token in the JSON stream. For a mutable bean created with a no-arg constructor, Jackson typically sets a property only when it appears in the document. If a property does not appear:

- The setter is normally not called.
- The field is not updated by binding.
- Any value set by a field initializer or constructor is preserved.

Example:

~~~java
public class Settings {
    private Integer pageSize = 20;

    public Integer getPageSize() {
        return pageSize;
    }

    public void setPageSize(Integer pageSize) {
        this.pageSize = pageSize;
    }
}
~~~

With JSON:

~~~json
{}
~~~

pageSize remains 20 because Jackson receives no property for which to call the setter.

With JSON:

~~~json
{"pageSize": null}
~~~

Jackson processes null according to the property's null policy. Under typical default behavior, the setter is called with Java null and the initializer value 20 is replaced.

With JSON:

~~~json
{"pageSize": 50}
~~~

the setter is called with 50.

Thus, an initializer can represent the default value for a missing property, while explicit null can still replace that value.

## 4. Full Example: Distinguishing Missing, Null, and Valid Integer

The following custom deserializer accepts only JSON integer tokens. It rejects numeric strings, decimals, booleans, objects, and arrays:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;

public class StrictIntegerDeserializer
        extends StdDeserializer<Integer> {

    public StrictIntegerDeserializer() {
        super(Integer.class);
    }

    @Override
    public Integer deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {
        if (parser.currentToken() == JsonToken.VALUE_NUMBER_INT) {
            // getIntValue() also checks if the number exceeds int range.
            return parser.getIntValue();
        }

        throw JsonMappingException.from(
                parser,
                "Expected a JSON integer token for quantity"
        );
    }

    @Override
    public Integer getNullValue(DeserializationContext context) {
        return null;
    }
}
~~~

Applying the deserializer to a bean:

~~~java
import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

public class QuantityRequest {
    private Integer quantity = 10;

    public Integer getQuantity() {
        return quantity;
    }

    @JsonSetter(nulls = Nulls.SET)
    @JsonDeserialize(using = StrictIntegerDeserializer.class)
    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
~~~

Expected results:

| JSON | Behavior | quantity Value After Reading |
|---|---|---:|
| {} | Setter not called; initializer kept | 10 |
| {"quantity": null} | Null handler returns Java null; setter receives null | null |
| {"quantity": 25} | Custom deserializer reads integer token | 25 |
| {"quantity": "25"} | Custom deserializer rejects string token | Mapping error |
| {"quantity": 25.5} | Custom deserializer rejects floating-point token | Mapping error |
| {"quantity": true} | Custom deserializer rejects boolean token | Mapping error |

This illustrates the three separate handling branches:

~~~text
                 JSON object
                      |
             quantity property?
                /           \
              No             Yes
              |               |
       Keep initializer   Is value null?
                          /          \
                        Yes           No
                         |             |
                   getNullValue()   deserialize()
                         |             |
                    Java null      Check token
                                      |
                               valid / invalid type
                                 |       |
                               value   error
~~~

## 5. Null Policy with @JsonSetter

Jackson allows controlling explicit null at the property level using @JsonSetter and the Nulls enum. This policy can change how a setter or field is updated.

| Policy | Behavior When JSON Property Has Value null |
|---|---|
| Nulls.SET | Assign the null value provided by the null provider; this is the normal behavior |
| Nulls.SKIP | Skip the assignment; keep the current value |
| Nulls.FAIL | Report an error on null |
| Nulls.AS_EMPTY | Use the empty value defined by the deserializer |
| Nulls.DEFAULT | Use the mapper/property default null policy |

### Keeping the Current Value on Null

~~~java
public class UserPreferences {
    private Integer pageSize = 20;

    @JsonSetter(nulls = Nulls.SKIP)
    public void setPageSize(Integer pageSize) {
        this.pageSize = pageSize;
    }

    public Integer getPageSize() {
        return pageSize;
    }
}
~~~

With JSON {"pageSize": null}, Jackson skips the assignment and pageSize stays 20. With JSON {"pageSize": 50}, the value updates to 50. With JSON {}, the setter is also not called and the initializer remains preserved.

Note: Nulls.SKIP may prevent the setter from being called for explicit null. If the setter is used to record that the client sent the property, the presence flag will not be set in that case. Consider null policy together with presence-tracking requirements.

### Rejecting Null

~~~java
public class RequiredQuantityRequest {
    private Integer quantity;

    @JsonSetter(nulls = Nulls.FAIL)
    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
~~~

Nulls.FAIL rejects JSON {"quantity": null}. It does not automatically reject JSON {} because a missing property does not pass through the null handler. If quantity must be present, check for missing separately.

### Empty Value Is Not Synonyms with Null

Nulls.AS_EMPTY asks the deserializer to provide an empty value via getEmptyValue(). "Empty" depends on the data type:

- For collections, typically an empty collection.
- For types with custom deserializers, possibly an empty value defined by the deserializer.
- Do not assume every type turns null into 0, false, or an empty string.

## 6. Null and Missing Data in Creators or Records

When Jackson instantiates an object via a constructor or creator, missing properties may be handled differently from mutable beans. A creator needs a set of arguments to invoke the constructor, so Jackson must decide what value to pass for parameters absent from JSON.

Commonly relevant features:

- FAIL_ON_MISSING_CREATOR_PROPERTIES: reject if a required creator parameter is not provided.
- FAIL_ON_NULL_CREATOR_PROPERTIES: reject if a creator parameter receives null.
- FAIL_ON_NULL_FOR_PRIMITIVES: reject JSON null mapped to primitive types.

Example with a record:

~~~java
public record CreateOrder(
        String orderId,
        Integer quantity
) {
}
~~~

Strict configuration can be applied:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .build();
~~~

With this configuration, creator properties must be present and non-null. If the application allows an optional component, do not enable mandatory policies globally without checking each data type.

### getAbsentValue() and getNullValue()

In Jackson versions that support getAbsentValue(), JsonDeserializer can provide a separate value for a missing creator property. By default, getAbsentValue(context) usually delegates to getNullValue(context). Thus, if a custom deserializer alters the null value, keep in mind that an absent creator value may inherit that behavior unless overridden.

It can be overridden separately:

~~~java
@Override
public Integer getAbsentValue(DeserializationContext context)
        throws JsonMappingException {
    return null;
}
~~~

getNullValue() answers "JSON sent null, so what is the Java value?". getAbsentValue() answers "the creator property was not sent, so which value should be used?". Both methods may return the same result, though they do not have to share the same policy.

For ordinary mutable beans, a missing property usually causes the setter not to be called; do not rely on getAbsentValue() as a universal way to detect all missing properties. If you need to distinguish states across all DTO kinds, use an explicit presence model or read JsonNode first.

## 7. Primitive vs. Wrapper Types Change Null Outcomes

Primitives cannot hold Java null. Wrappers are reference types and can hold null.

| Java Type | How JSON Null Is Typically Handled | To Reject Null |
|---|---|---|
| int | Default primitive value, usually 0 | FAIL_ON_NULL_FOR_PRIMITIVES |
| long | Default primitive value, usually 0L | FAIL_ON_NULL_FOR_PRIMITIVES |
| boolean | false | FAIL_ON_NULL_FOR_PRIMITIVES |
| Integer | Java null | Nulls.FAIL or validation |
| Long | Java null | Nulls.FAIL or validation |
| Boolean | Java null | Nulls.FAIL or validation |

With a custom deserializer for a wrapper, getNullValue() can return null. With a primitive type, Java cannot store a null result; Jackson has specific rules to handle primitive null or reject it via the corresponding feature.

If the domain needs to distinguish "no value yet" from 0 or false, wrappers express this more clearly. However, a wrapper does not by itself distinguish a missing property from a property with null. To know whether the client sent the field, add presence tracking.

## 8. Detecting Missing Properties and Null Using JsonNode

When you need explicit control over all three states before binding, you can read the payload into a JSON tree:

~~~java
JsonNode root = mapper.readTree(json);

if (root == null || !root.isObject()) {
    throw new IllegalArgumentException("Expected a JSON object");
}

boolean present = root.has("quantity");
JsonNode quantityNode = root.get("quantity");

if (!present) {
    // Property does not exist.
} else if (quantityNode == null || quantityNode.isNull()) {
    // Property exists, but JSON value is null.
} else if (quantityNode.isIntegralNumber()) {
    int quantity = quantityNode.intValue();
    // Property has an integer value.
} else {
    // Property is present, but wrong type.
}
~~~

Important APIs:

| API | Result |
|---|---|
| get("quantity") | Returns Java null if the property does not exist; returns NullNode if the property has JSON null |
| has("quantity") | true if the property exists, even when its value is JSON null |
| hasNonNull("quantity") | true if the property exists and is not JSON null |
| path("quantity") | Returns MissingNode if absent, avoiding Java null during navigation |
| isMissingNode() | Checks whether the node represents a missing property |
| isNull() | Checks whether the node has a JSON null value |
| isIntegralNumber() | Checks whether the node is an integer |
| isTextual() | Checks whether the node is a string |

Do not use hasNonNull() alone if you need to distinguish missing from explicit null, because both return false. Combine has() with isNull() or inspect get() to determine the exact state.

## 9. Tracking Presence via a Setter

Another approach for mutable beans is storing an extra flag indicating whether the property appeared in JSON:

~~~java
public class QuantityPatch {
    private Integer quantity;
    private boolean quantityProvided;

    @JsonSetter("quantity")
    @JsonDeserialize(using = StrictIntegerDeserializer.class)
    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
        this.quantityProvided = true;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public boolean isQuantityProvided() {
        return quantityProvided;
    }
}
~~~

With the normal SET null policy:

~~~java
QuantityPatch absent = mapper.readValue("{}", QuantityPatch.class);

QuantityPatch explicitNull = mapper.readValue(
        "{\"quantity\":null}",
        QuantityPatch.class
);

QuantityPatch supplied = mapper.readValue(
        "{\"quantity\":12}",
        QuantityPatch.class
);

System.out.println(absent.isQuantityProvided());       // false
System.out.println(explicitNull.isQuantityProvided()); // true
System.out.println(explicitNull.getQuantity() == null);// true
System.out.println(supplied.getQuantity());             // 12
~~~

For payloads with the wrong type, the custom deserializer throws before the setter receives a value; the request is not considered valid. If Nulls.SKIP is used, explicit null may not call the setter and the presence flag will not be set. If business logic must record explicit null as well, use Nulls.SET or handle state before applying null policy.

## 10. Designing a Three-State Type for PATCH Requests

In a PATCH API, it may be necessary to represent three explicit states:

~~~java
public enum FieldState {
    ABSENT,
    NULL,
    VALUE
}

public record PatchField<T>(FieldState state, T value) {
    public static <T> PatchField<T> absent() {
        return new PatchField<>(FieldState.ABSENT, null);
    }

    public static <T> PatchField<T> explicitNull() {
        return new PatchField<>(FieldState.NULL, null);
    }

    public static <T> PatchField<T> of(T value) {
        return new PatchField<>(FieldState.VALUE, value);
    }
}
~~~

After reading JsonNode, you can build PatchField:

~~~java
PatchField<Integer> readQuantityPatch(JsonNode root) {
    if (!root.has("quantity")) {
        return PatchField.absent();
    }

    JsonNode value = root.get("quantity");
    if (value == null || value.isNull()) {
        return PatchField.explicitNull();
    }

    if (!value.isIntegralNumber() || !value.canConvertToInt()) {
        throw new IllegalArgumentException(
                "quantity must be a 32-bit integer or null"
        );
    }

    return PatchField.of(value.intValue());
}
~~~

The business layer can handle each state explicitly:

~~~java
switch (patch.state()) {
    case ABSENT -> {
        // Keep current quantity.
    }
    case NULL -> {
        // Clear quantity if contract permits.
    }
    case VALUE -> {
        // Update with patch.value().
    }
}
~~~

This is a useful pattern when an API needs clear semantics. It avoids using sentinel values like -1 or 0 to represent "not sent", since those values may be valid in the domain.

## 11. Distinguishing Wrong-Type Data from Coercible Data

Jackson can convert certain input types according to coercion policy. For instance, some configurations allow reading numeric strings into numbers or converting decimals into integers. Specific behavior depends on target type, Jackson version, and coercion config.

Using a custom deserializer that directly inspects JsonToken like StrictIntegerDeserializer allows the program to actively reject string tokens and floating-point tokens rather than relying on default coercion.

If you want to accept multiple forms:

- JSON integer: accept 25.
- JSON string: may accept "25" if the contract permits.
- JSON floating point: decide whether to allow 25.0 or reject it.
- Boolean, object, array: normally reject when the field is an integer.

Write explicit rules. Do not call getValueAsInt() unconditionally if you want to distinguish type errors, as convenience methods may return fallback values or convert without clearly signaling an error.

### Example of Intentionally Accepting Numeric Strings

~~~java
@Override
public Integer deserialize(
        JsonParser parser,
        DeserializationContext context
) throws IOException {
    JsonToken token = parser.currentToken();

    if (token == JsonToken.VALUE_NUMBER_INT) {
        return parser.getIntValue();
    }

    if (token == JsonToken.VALUE_STRING) {
        String text = parser.getText().trim();
        if (text.isEmpty()) {
            throw JsonMappingException.from(
                    parser,
                    "Empty string is not a valid integer"
            );
        }

        try {
            return Integer.valueOf(text);
        } catch (NumberFormatException error) {
            throw JsonMappingException.from(
                    parser,
                    "String value is not a valid 32-bit integer"
            );
        }
    }

    throw JsonMappingException.from(
            parser,
            "Expected an integer number or numeric string"
    );
}
~~~

This is an application-defined coercion policy. If the API does not want to accept numeric strings, remove the VALUE_STRING branch. If you want to accept decimals with fractional parts, define rounding or reject non-zero fractions; never silently truncate decimals.

## 12. Using CoercionConfig for Standard Types

If you only need to adjust coercion for standard types like Integer, consider CoercionConfig instead of writing a custom deserializer. Jackson Databind 2.12+ provides an API for configuring coercion by logical type or Java type.

Conceptual example:

~~~java
ObjectMapper mapper = JsonMapper.builder().build();

mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(
                CoercionInputShape.String,
                CoercionAction.Fail
        );
~~~

With this configuration, the application can reject strings when mapping to a logical integer type. Other input shapes can be configured according to the contract.

CoercionConfig fits when you want uniform rules across standard data types. A custom deserializer fits when rules are domain-dependent, require custom error messages, or convert to a business type not natively supported by Jackson.

When a property already has a custom deserializer attached, the deserializer's logic directly controls which tokens are accepted. Avoid configuring coercion on the mapper and assuming a custom deserializer will automatically follow all those policies; test the actual execution path.

## 13. Null in Collections and Collection Elements

A collection property can receive null at two levels:

~~~json
{"tags": null}
~~~

~~~json
{"tags": ["java", null, "jackson"]}
~~~

In the first case, the tags property itself is null. In the second case, the collection exists, while one element is null. Jackson lets you set separate policies via nulls and contentNulls:

~~~java
public class TagRequest {
    @JsonSetter(
            nulls = Nulls.AS_EMPTY,
            contentNulls = Nulls.FAIL
    )
    private List<String> tags;

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
~~~

With this configuration, null at the property level is converted into an empty value via List's deserializer; null in an element is rejected. This illustrates that container null policy and content null policy are two separate rules.

If an element has the wrong type, such as a number instead of a string, the element deserializer handles coercion or reports an error according to configuration. contentNulls controls only null, not type validation for all elements.

## 14. Producing Helpful Error Messages

A custom deserializer should clearly report:

- Field name or meaning if known.
- Actual JSON type received.
- Expected type in the application.
- Valid example or rule if non-obvious.

Example:

~~~java
throw JsonMappingException.from(
        parser,
        "Expected a JSON integer for quantity, but received "
                + parser.currentToken()
);
~~~

Jackson can wrap the error in a mapping exception with the path to the property. Path information helps locate the mistake in nested payloads.

Do not place raw input values in logs or public error messages if they may contain sensitive data. Field name, token type, and path are usually sufficient for diagnosis.

## 15. Test Matrix for a Custom Deserializer

A custom deserializer should be tested separately for each state:

| Case | Payload | Goal |
|---|---|---|
| T01 | {} | Missing property; verify initializer or absent policy |
| T02 | {"quantity": null} | Explicit null; verify getNullValue/null policy |
| T03 | {"quantity": 12} | Valid value of expected type |
| T04 | {"quantity": "12"} | String token; accept or reject per contract |
| T05 | {"quantity": 12.5} | Floating-point token; verify decimal policy |
| T06 | {"quantity": true} | Boolean token must be rejected for integer field |
| T07 | {"quantity": {}} | Object token must be rejected |
| T08 | {"quantity": []} | Array token must be rejected |
| T09 | {"quantity": 2147483648} | Number outside int range |
| T10 | {"quantity": null} with Nulls.SKIP | Whether setter is skipped per null policy |
| T11 | Missing creator property | FAIL_ON_MISSING_CREATOR_PROPERTIES or getAbsentValue |
| T12 | Null creator property | FAIL_ON_NULL_CREATOR_PROPERTIES or getNullValue |

JUnit example for a bean:

~~~java
class QuantityRequestTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void missingPropertyKeepsInitializer() throws Exception {
        QuantityRequest request = mapper.readValue(
                "{}",
                QuantityRequest.class
        );

        assertEquals(10, request.getQuantity());
    }

    @Test
    void explicitNullSetsWrapperToNull() throws Exception {
        QuantityRequest request = mapper.readValue(
                "{\"quantity\":null}",
                QuantityRequest.class
        );

        assertNull(request.getQuantity());
    }

    @Test
    void validIntegerIsAccepted() throws Exception {
        QuantityRequest request = mapper.readValue(
                "{\"quantity\":25}",
                QuantityRequest.class
        );

        assertEquals(25, request.getQuantity());
    }

    @Test
    void stringIsRejectedByStrictDeserializer() {
        assertThrows(
                JsonMappingException.class,
                () -> mapper.readValue(
                        "{\"quantity\":\"25\"}",
                        QuantityRequest.class
                )
        );
    }
}
~~~

Tests should run on the exact Jackson version used by the application. Null providers, creator handling, and coercion can vary across versions and mapper configurations; fixtures help document the desired contract behavior.

## 16. Choosing the Right Mechanism for Requirements

| Requirement | Mechanism to Consider |
|---|---|
| Convert explicit null to Java null | getNullValue() or Nulls.SET |
| Reject explicit null | Nulls.FAIL |
| Skip explicit null and keep old value | Nulls.SKIP |
| Use an empty value for explicit null | Nulls.AS_EMPTY and getEmptyValue() |
| Require creator property to be present | FAIL_ON_MISSING_CREATOR_PROPERTIES |
| Require creator property to be non-null | FAIL_ON_NULL_CREATOR_PROPERTIES |
| Reject null for primitives | FAIL_ON_NULL_FOR_PRIMITIVES |
| Distinguish missing vs. explicit null in PATCH bean | Setter presence flag or JsonNode |
| Control accepted JSON token types | Custom deserializer checking JsonToken |
| Adjust coercion for standard types | CoercionConfig |
| Keep explicit ABSENT/NULL/VALUE states | PatchField or custom tri-state type |

Do not write custom deserializers for every property just to handle null. Built-in annotations and features are usually enough for general policies. A custom deserializer is useful when you need type-specific data rules, strict token validation, or domain-oriented error messages.

## 17. Conclusion

Jackson handles explicit JSON null via the null value provider, typically getNullValue(), rather than necessarily passing VALUE_NULL to a custom deserialize() method. Missing properties emit no tokens; for mutable beans, setters are usually not called and initializers are kept. For creators or records, consider absent-value handling and creator property validation features. Wrong-type data enters the deserializer and should undergo token checks or coercion according to the contract. When an API needs to distinguish ABSENT, NULL, and VALUE, track presence via setters or read JsonNode before binding. When the three states are handled separately, custom deserializers can report errors accurately without accidentally turning missing data, null, and wrong-type data into the same value.
