# Reporting Contextual Errors Instead of Silently Falling Back to Defaults

A custom deserializer does more than convert JSON into Java objects. It also decides which inputs are accepted and how errors are reported when data does not satisfy the contract.

A common design mistake is a deserializer silently replacing invalid data with default values: assigning 0 when a numeric field cannot be read, filling in an empty string when a field is missing, picking the first state for an unknown enum, or catching an exception and continuing. This makes reading appear successful even though the resulting object no longer reflects what the client sent. The real error may surface only at a much later business step, making investigation harder.

A good deserializer reports errors **at the right place, for the right field, and with the right cause**. Jackson provides JsonMappingException, JsonParseException, JsonLocation, DeserializationContext, and helper APIs for producing target-type errors. This lesson focuses on using those mechanisms to reject invalid data contextually while clearly distinguishing missing properties, explicit nulls, wrong types, and out-of-range values.

## 1. Why Should You Not Silently Use Default Values?

Suppose the application receives a product:

~~~json
{
  "sku": "KB-01",
  "quantity": "many",
  "unitPrice": 250000
}
~~~

The Java class expects quantity to be a positive integer. If a custom deserializer catches the conversion error and assigns 0, the object may still be created:

~~~java
int quantity = 0;

try {
    quantity = parser.getIntValue();
} catch (Exception ignored) {
    // Continue with default value.
}
~~~

This hides input errors. The system may save the product with quantity 0, compute a wrong total, or reject the order at another step without pointing back to the original cause that JSON sent the string "many".

Main risks:

- **Loss of input data**: the value sent by the client is replaced with another value.
- **Delayed errors**: exceptions appear in services, databases, or business logic instead of right at the JSON boundary.
- **Harder troubleshooting**: logs fail to show which property was wrong and why.
- **Masking integration bugs**: clients send the wrong schema yet still receive a successful response.
- **Inconsistent data**: different invalid requests may collapse onto the same default value.

The proper principle is: if a value is required or malformed, report an error as soon as the deserializer detects the issue. Use a default value only when the data contract explicitly defines that property as optional with a specific default.

## 2. Distinguishing Error Types When Reading JSON

Not every problem is of the same kind. Distinguishing them properly helps choose the right exception and message.

| Case | Example | Handling Category |
|---|---|---|
| Syntactically invalid JSON | {"sku": } | Parser reports syntax error |
| Structure mismatch for target type | Sending an array when an object is expected | Mapping/token-type error |
| Required property is missing | Missing sku | Data contract error |
| Disallowed null property | "sku": null | Null policy error |
| Wrong data type | "quantity": "many" | Mapping/type error |
| Valid type but out of valid range | "quantity": -2 | Constraint/validation error |
| Unsupported property | "unknownField": 1 | Unknown-property policy |
| Interrupted read source | Socket closes mid-document | I/O or EOF error |

Responsibilities can be divided into three layers:

1. **Parser** validates JSON syntax and emits tokens.
2. **Deserializer/data binding** checks whether JSON can map to the Java type and satisfy that type's contract.
3. **Validation/business logic** checks whether the created object satisfies application constraints and rules.

A custom deserializer fits errors about shape, representation type, and conversion rules for a specific type. Rules depending on databases, permissions, or system state should be checked in the service/domain layer.

## 3. Common Jackson Exceptions

### 3.1. JsonProcessingException

JsonProcessingException is the parent class in the JSON processing exception hierarchy. It provides details such as the original message and error location in the input source.

~~~java
try {
    Product product = mapper.readValue(json, Product.class);
} catch (JsonProcessingException e) {
    System.err.println(e.getOriginalMessage());

    JsonLocation location = e.getLocation();
    if (location != null) {
        System.err.println(
                "line=" + location.getLineNr()
                        + ", column=" + location.getColumnNr()
        );
    }
}
~~~

Do not catch JsonProcessingException and return an empty or default object. If data cannot be mapped, keep the error or translate it into an application error preserving the root cause.

### 3.2. JsonParseException

JsonParseException typically occurs when JSON syntax is invalid, such as a missing delimiter, unclosed string, or invalid escape sequence.

~~~json
{
  "sku": "KB-01",
  "quantity": ,
  "unitPrice": 250000
}
~~~

Custom deserializers usually do not need to construct JsonParseException manually for business-level errors. This is the error type the parser detects when the token stream violates JSON syntax.

### 3.3. JsonMappingException

JsonMappingException suits errors when mapping JSON into a Java type: wrong type, missing data per the model's contract, creator unable to instantiate the object, or unconvertible values.

You can create an exception tied to the current parser:

~~~java
throw JsonMappingException.from(
        parser,
        "Property 'quantity' must be a positive integer"
);
~~~

from(parser, message) attaches the parser's current location to the exception when available. Consequently, logs can pinpoint the line/column where the offending data was read.

When writing a custom deserializer, JsonMappingException is usually the clearest choice for data that does not match the target type.

## 4. Creating Errors via DeserializationContext

DeserializationContext provides utilities for reporting errors within the data-binding context. Two notable APIs:

- handleUnexpectedToken(...): handles cases where the current token is not of the type expected by the deserializer.
- reportInputMismatch(...): reports input data failing expected conditions for the target type.

Example checking the root token:

~~~java
@Override
public Product deserialize(
        JsonParser parser,
        DeserializationContext context
) throws IOException {

    if (!parser.isExpectedStartObjectToken()) {
        return (Product) context.handleUnexpectedToken(
                Product.class,
                parser
        );
    }

    // Read remaining fields.
}
~~~

handleUnexpectedToken() lets Jackson build an error for the target type and current token. This API can also coordinate with DeserializationProblemHandler if the application registers a handler for abnormal situations.

To report a specific condition:

~~~java
return context.reportInputMismatch(
        Product.class,
        "Property '%s' is required",
        "sku"
);
~~~

reportInputMismatch() typically throws JsonMappingException; its generic return type allows placing it directly in a return statement. If you only want readable code and do not need to leverage a problem handler, you can use JsonMappingException.from(parser, message).

Avoid throwing generic exceptions like RuntimeException("Invalid data") when you can use a Jackson exception carrying location and mapping context.
## 5. Writing a Custom Deserializer Without Silently Replacing Data

Suppose the class is:

~~~java
public class Product {
    private String sku;
    private int quantity;
    private BigDecimal unitPrice;

    public Product() {
    }

    public Product(String sku, int quantity, BigDecimal unitPrice) {
        this.sku = sku;
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
~~~

Input contract:
- sku is a required, non-blank string.
- quantity is a required integer and must be greater than 0.
- unitPrice is a required, non-negative JSON number.
- Unknown properties are rejected to detect client errors.

The deserializer can read tokens in order of appearance and keep separate state per field:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.HashSet;
import java.util.Set;

public class ProductDeserializer extends StdDeserializer<Product> {

    public ProductDeserializer() {
        super(Product.class);
    }

    @Override
    public Product deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {

        if (!parser.isExpectedStartObjectToken()) {
            return (Product) context.handleUnexpectedToken(
                    Product.class,
                    parser
            );
        }

        String sku = null;
        Integer quantity = null;
        BigDecimal unitPrice = null;
        Set<String> seenFields = new HashSet<>();

        JsonToken token;

        while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
            if (token == null) {
                throw JsonMappingException.from(
                        parser,
                        "Unexpected end of input while reading Product"
                );
            }

            if (token != JsonToken.FIELD_NAME) {
                throw JsonMappingException.from(
                        parser,
                        "Expected a property name in Product object"
                );
            }

            String fieldName = parser.currentName();

            if (!seenFields.add(fieldName)) {
                throw JsonMappingException.from(
                        parser,
                        "Duplicate property '" + fieldName + "'"
                );
            }

            token = parser.nextToken();

            if (token == null) {
                throw JsonMappingException.from(
                        parser,
                        "Missing value for property '" + fieldName + "'"
                );
            }

            switch (fieldName) {
                case "sku" -> {
                    if (token == JsonToken.VALUE_NULL) {
                        throw JsonMappingException.from(
                                parser,
                                "Property 'sku' must not be null"
                        );
                    }
                    if (token != JsonToken.VALUE_STRING) {
                        throw JsonMappingException.from(
                                parser,
                                "Property 'sku' must be a JSON string"
                        );
                    }

                    sku = parser.getText();

                    if (sku.isBlank()) {
                        throw JsonMappingException.from(
                                parser,
                                "Property 'sku' must not be blank"
                        );
                    }
                }

                case "quantity" -> {
                    if (token == JsonToken.VALUE_NULL) {
                        throw JsonMappingException.from(
                                parser,
                                "Property 'quantity' must not be null"
                        );
                    }
                    if (token != JsonToken.VALUE_NUMBER_INT) {
                        throw JsonMappingException.from(
                                parser,
                                "Property 'quantity' must be an integer"
                        );
                    }

                    BigInteger value = parser.getBigIntegerValue();

                    if (value.signum() <= 0) {
                        throw JsonMappingException.from(
                                parser,
                                "Property 'quantity' must be greater than zero"
                        );
                    }

                    try {
                        quantity = value.intValueExact();
                    } catch (ArithmeticException e) {
                        throw JsonMappingException.from(
                                parser,
                                "Property 'quantity' is outside the supported integer range",
                                e
                        );
                    }
                }

                case "unitPrice" -> {
                    if (token == JsonToken.VALUE_NULL) {
                        throw JsonMappingException.from(
                                parser,
                                "Property 'unitPrice' must not be null"
                        );
                    }
                    if (token != JsonToken.VALUE_NUMBER_INT
                            && token != JsonToken.VALUE_NUMBER_FLOAT) {
                        throw JsonMappingException.from(
                                parser,
                                "Property 'unitPrice' must be a JSON number"
                        );
                    }

                    unitPrice = parser.getDecimalValue();

                    if (unitPrice.signum() < 0) {
                        throw JsonMappingException.from(
                                parser,
                                "Property 'unitPrice' must not be negative"
                        );
                    }
                }

                default -> throw JsonMappingException.from(
                        parser,
                        "Unknown Product property '" + fieldName + "'"
                );
            }
        }

        if (sku == null) {
            throw JsonMappingException.from(
                    parser,
                    "Required property 'sku' is missing"
            );
        }
        if (quantity == null) {
            throw JsonMappingException.from(
                    parser,
                    "Required property 'quantity' is missing"
            );
        }
        if (unitPrice == null) {
            throw JsonMappingException.from(
                    parser,
                    "Required property 'unitPrice' is missing"
            );
        }

        return new Product(sku, quantity, unitPrice);
    }
}
~~~

The example illustrates important points:
- Validating the root token before reading fields.
- Using wrapper Integer and BigDecimal in temporary variables to distinguish absent properties from default values.
- Rejecting explicit null when the contract forbids it.
- Checking token types before calling value-extraction APIs.
- Validating ranges after conversion.
- Detecting duplicate properties and unsupported properties under strict policy.
- Constructing Product only after all required fields have been read.

In real code, you can use context.reportInputMismatch() instead of some JsonMappingException.from() calls to integrate with problem handlers. What matters is that errors are raised rather than turning invalid data into an object with fabricated values.

## 6. Missing, Null, and Default Values Must Be Handled Separately

For any property, at least three states must be distinguished:

~~~json
{}
~~~

~~~json
{"quantity": null}
~~~

~~~json
{"quantity": 0}
~~~

Meaning:
- Absent quantity key: client did not send the property.
- Present quantity key with null: client explicitly sent null.
- Present quantity equal to 0: client sent an integer with value 0.

If you use primitive int and initialize the temporary variable to 0, missing and sending 0 easily collapse into one case. Using wrapper Integer quantity = null during reading detects missing; checking token VALUE_NULL detects explicit null; a numeric token indicates the client sent an actual value.

### 6.1. When a Property Is Required

If quantity is required:
- Missing: report "Required property 'quantity' is missing".
- Null: report "Property 'quantity' must not be null".
- 0 or negative number: report a valid-range violation.
- String or object: report a JSON type mismatch.

Distinct messages help clients see what needs fixing.

### 6.2. When an Optional Property Has a Defined Default

Not all default values are wrong. For example, if the contract specifies currency defaults to VND when missing:

~~~java
String currency = "VND";
boolean currencyProvided = false;
~~~

When encountering the currency field:
- If the token is a valid string, assign the value and mark provided.
- If the token is null, reject or handle according to contract.
- If the field does not appear, keep the default VND.

What matters is that the default is specified and applied intentionally. Do not use a default to hide wrong types, out-of-range data, or parser errors.

### 6.3. Default Differs from Fallback on Parse Failure

Valid:

~~~java
// Contract specifies currency defaults when the property is missing.
String currency = "VND";
~~~

Invalid:

~~~java
// Do not swallow errors and assign an assumed quantity.
int quantity = 1;

try {
    quantity = parser.getIntValue();
} catch (Exception ignored) {
    // Invalid data is masked.
}
~~~

If parsing fails, report the error. If the property is absent and the contract specifies a default, use the default strictly for that absent case.

## 7. Checking Type Before Conversion

Convenience methods such as getValueAsInt(), asInt(), or asText() may return default values when a token is of the wrong type or cannot be converted according to API rules. This is helpful in flexible scenarios, yet unsuitable when the contract requires rejecting invalid data.

For example, for an integer field:

~~~java
if (parser.currentToken() != JsonToken.VALUE_NUMBER_INT) {
    throw JsonMappingException.from(
            parser,
            "Property 'quantity' must be an integer"
    );
}

int quantity = parser.getIntValue();
~~~

If you need to check ranges larger than the target type, read as BigInteger and validate bounds before converting:

~~~java
BigInteger value = parser.getBigIntegerValue();

if (value.compareTo(BigInteger.ONE) < 0) {
    throw JsonMappingException.from(
            parser,
            "Property 'quantity' must be at least 1"
    );
}

try {
    int quantity = value.intValueExact();
} catch (ArithmeticException e) {
    throw JsonMappingException.from(
            parser,
            "Property 'quantity' exceeds the supported range",
            e
    );
}
~~~

For money or decimals requiring precision, use BigDecimal and check sign/scale per contract instead of converting through double.
## 8. Reporting Errors by Property Path

When a custom deserializer is called for a property buried deep in an object graph, the error should report the path from the root down to the offending field.

Example JSON:

~~~json
{
  "order": {
    "product": {
      "sku": "KB-01",
      "quantity": "many"
    }
  }
}
~~~

The error may need to identify order, product, and quantity.

JsonMappingException provides:
- getPath(): list of path reference segments.
- getPathReference(): string describing the path.
- getLocation(): position in the JSON input.
- getOriginalMessage(): the original message.

Logging example:

~~~java
catch (JsonMappingException e) {
    System.err.println("Reason: " + e.getOriginalMessage());
    System.err.println("Path: " + e.getPathReference());

    JsonLocation location = e.getLocation();
    if (location != null) {
        System.err.println(
                "Line " + location.getLineNr()
                        + ", column " + location.getColumnNr()
        );
    }

    throw e;
}
~~~

The path reference is for diagnostics; business logic should not depend on its exact string formatting.

### 8.1. Adding Path When Manually Calling Nested Logic

If a custom deserializer invokes a child-object reader method or converts a field manually, you can append path segments with JsonMappingException.wrapWithPath():

~~~java
try {
    details = readDetails(parser, context);
} catch (JsonMappingException e) {
    throw JsonMappingException.wrapWithPath(
            e,
            Product.class,
            "details"
    );
}
~~~

This API wraps the exception and attaches information about the containing property/object. Overloads accept an object or class as the reference. Use it when the application orchestrates nested reading manually and Jackson does not automatically append path segments for that code.

Do not catch an exception and throw a new one without keeping the cause/path, as that discards the original location and diagnostic information.

### 8.2. Path in Collections

When an error occurs at the third element of items, the mapping path can contain index 2 alongside the items property. This identifies which record in the array failed.

~~~json
{
  "items": [
    {"sku": "A", "quantity": 1},
    {"sku": "B", "quantity": 2},
    {"sku": "C", "quantity": "many"}
  ]
}
~~~

If Jackson maps the list via its standard mechanism, it automatically adds the index to the path. If custom code loops over the array manually, keep the current index and wrap errors with path context so logs do not merely say "invalid item".

## 9. Reporting Errors at the Right Parser Position

JsonMappingException.from(parser, message) creates a mapping exception tied to the parser's current position. Therefore, detect errors immediately while positioned on the relevant token.

Example:

~~~java
if (token != JsonToken.VALUE_STRING) {
    throw JsonMappingException.from(
            parser,
            "Property 'sku' must be a JSON string"
    );
}
~~~

The error is created while the parser stands at the value of sku, so location stays close to the offending input position.

If the entire object is read into JsonNode first and validated afterward, the parser may already be at the end of the object when an invalid field is discovered. Then location is no longer near the original token. You can still identify the property via message/path, or if exact token location is needed, validate while the parser is on the field value or save the corresponding JsonLocation:

~~~java
JsonLocation valueLocation = parser.currentTokenLocation();
~~~

You can store this location in a temporary variable alongside the field name and use it when creating the error later. Do not assume the parser's location after readTree() still points to each individual field.

## 10. Unknown Properties: Skip or Reject?

When writing a custom deserializer, the application must choose how to handle unrecognized properties.

### 10.1. Strict Mode: Reject Unknown Fields

~~~java
default -> throw JsonMappingException.from(
        parser,
        "Unknown Product property '" + fieldName + "'"
);
~~~

Suitable when:
- The schema must remain strict.
- Unknown fields usually indicate typos.
- Client and server must catch contract mismatches early.
- Ignoring a field could drop business meaning.

### 10.2. Forward-Compatible Mode: Skip Unknown Fields

~~~java
default -> parser.skipChildren();
~~~

Suitable when:
- The API must stay compatible with new fields from producers.
- The consumer cares about only a small subset of fields.
- The contract explicitly stipulates that unknown fields are ignored.

If the current token is an object or array, skipChildren() skips all nested contents. If it is a scalar, the parser is already on that value and the loop advances to the next token.

Do not ignore unknown fields solely because it is easier to implement. Decide based on the API's compatibility policy. If you choose to ignore them, logging or counting unknown fields can still be useful, while avoiding logging sensitive values.

## 11. Enums and Unknown Values

Enums are easily mishandled via fallbacks.

~~~java
public enum PaymentStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

If JSON sends:

~~~json
{
  "status": "REFUNDED"
}
~~~

Do not silently pick PENDING or CANCELLED. An unknown value may be a typo, a version skew between client and server, or a newly introduced state not yet supported.

An explicit creator can reject it:

~~~java
@JsonCreator
public static PaymentStatus fromJson(String value) {
    if (value == null) {
        throw new IllegalArgumentException("Payment status is required");
    }

    try {
        return PaymentStatus.valueOf(value);
    } catch (IllegalArgumentException e) {
        throw new IllegalArgumentException(
                "Unsupported payment status: " + value,
                e
        );
    }
}
~~~

Jackson can wrap creator errors into mapping exceptions. If the system must support unknown values, define an explicit UNKNOWN constant and enforce in business logic that no sensitive action proceeds on that state.

An intentional fallback differs from silently picking an arbitrary valid state.

## 12. When to Use Bean Validation Instead of a Custom Deserializer?

Do not turn a custom deserializer into a catch-all for every application rule.

A custom deserializer suits:
- JSON values requiring a special shape.
- A field needing conversion from a custom representation.
- Required properties mandated by message format.
- Data types that standard deserializers cannot map.
- Rejecting wrong tokens immediately during parse/mapping.

Jakarta Bean Validation suits constraints on an object after it has been created:
- @NotBlank
- @Size
- @Min, @Max
- @Positive
- @Email
- Custom multi-field constraints.

Example DTO:

~~~java
public class ProductRequest {

    @NotBlank
    private String sku;

    @Min(1)
    private Integer quantity;

    @NotNull
    @DecimalMin("0.00")
    private BigDecimal unitPrice;

    // Getters and setters.
}
~~~

Jackson maps JSON into the DTO. Then the application calls validator.validate(request) or lets a framework like Spring trigger validation.

Division of responsibilities:
- Jackson answers: can JSON be converted into this Java type?
- Bean Validation answers: does the object satisfy data constraints?
- Domain service answers: is the operation valid in the current system state?

If a custom deserializer checks certain representation conditions, keep business constraints in the right layer to avoid duplicating logic.
## 13. Registering a Custom Deserializer

You can annotate directly on the class:

~~~java
@JsonDeserialize(using = ProductDeserializer.class)
public class Product {
    // Fields and methods.
}
~~~

Or register via a module:

~~~java
SimpleModule module = new SimpleModule("product-module");

module.addDeserializer(
        Product.class,
        new ProductDeserializer()
);

ObjectMapper mapper = JsonMapper.builder()
        .addModule(module)
        .build();
~~~

Module registration is useful when the class belongs to an external library or when centralizing mapping configuration. Maintain one clear deserializer policy per type to avoid ambiguity about which handler is chosen.

Do not create and reconfigure an ObjectMapper for every request. Configure modules before sharing the mapper, then reuse the configured mapper.

## 14. Testing Contextual Errors

Tests should not merely check that an exception is thrown. They should verify the error type and ensure the message is clear enough to catch accidental fallback to defaults.

### 14.1. Missing Required Property

~~~java
@Test
void rejectsMissingQuantity() {
    String json = """
            {
              "sku": "KB-01",
              "unitPrice": 250000
            }
            """;

    JsonMappingException exception = assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, Product.class)
    );

    assertTrue(
            exception.getOriginalMessage().contains("quantity")
    );
    assertTrue(
            exception.getOriginalMessage().contains("missing")
    );
}
~~~

### 14.2. Explicit Null Property

~~~java
@Test
void rejectsNullQuantity() {
    String json = """
            {
              "sku": "KB-01",
              "quantity": null,
              "unitPrice": 250000
            }
            """;

    JsonMappingException exception = assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, Product.class)
    );

    assertTrue(
            exception.getOriginalMessage().contains("must not be null")
    );
}
~~~

### 14.3. Wrong Data Type

~~~java
@Test
void rejectsStringForIntegerQuantity() {
    String json = """
            {
              "sku": "KB-01",
              "quantity": "many",
              "unitPrice": 250000
            }
            """;

    JsonMappingException exception = assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, Product.class)
    );

    assertTrue(
            exception.getOriginalMessage().contains("must be an integer")
    );
    assertNotNull(exception.getLocation());
}
~~~

### 14.4. Out-of-Range Value

~~~java
@Test
void rejectsNegativeQuantity() {
    String json = """
            {
              "sku": "KB-01",
              "quantity": -2,
              "unitPrice": 250000
            }
            """;

    JsonMappingException exception = assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, Product.class)
    );

    assertTrue(
            exception.getOriginalMessage().contains("greater than zero")
    );
}
~~~

### 14.5. Not Turning Invalid Data into a Default Object

~~~java
@Test
void doesNotSilentlyReplaceInvalidQuantityWithZero() {
    String json = """
            {
              "sku": "KB-01",
              "quantity": "many",
              "unitPrice": 250000
            }
            """;

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, Product.class)
    );
}
~~~

Also test:
- Wrong root token.
- Blank string for non-blank fields.
- Number outside int range.
- Negative price.
- Unknown properties according to the chosen policy.
- Duplicate properties if rejected by the application.
- Syntactically invalid JSON and truncated JSON.

## 15. Error Messages Should Be Specific Without Leaking Data

A good error message typically includes:
- Property name.
- Expected type or condition.
- Reason for non-compliance.
- Location and path if available.

Good example:

~~~text
Property 'quantity' must be an integer
Path: Product["quantity"]
Location: line 4, column 19
~~~

Overly generic example:

~~~text
Invalid input
~~~

Example to avoid:

~~~text
Invalid product: {"cardNumber":"4111111111111111", ...}
~~~

Do not embed the entire payload in exception messages or logs if it may contain sensitive data. Log the request ID, source name, property path, location, and error code. Input values should only be logged under an appropriate masking/encryption policy.

If exceptions are returned to clients, never send stack traces or internal class names. Translate Jackson errors into responses with stable error codes and API-appropriate messages.

## 16. Common Implementation Mistakes

| Practice | Problem | Solution |
|---|---|---|
| Catching Exception and assigning 0/null | Hides data errors | Throw a contextual mapping exception |
| Using primitives to detect required fields | Missing and default value collapse together | Use wrappers while reading or a presence flag |
| Calling asInt() without checking token | Strings/objects may turn into defaults | Check JsonToken first |
| Returning an empty object on error | Caller assumes data is valid | Fail fast and preserve cause |
| Logging only Invalid JSON | Cannot tell which field failed | Include field, expected type, location, and path |
| Ignoring all unknown properties | Can mask typos | Choose strict or forward-compatible per contract |
| Turning every error into IllegalArgumentException | Loses Jackson location/path info | Keep JsonMappingException or wrap with cause |
| Manually parsing nested fields without adding path | Logs lack context | Use wrapWithPath() when orchestrating mapping manually |
| Using default for both missing and null | Client cannot explicitly express state | Handle the two states separately |
| Logging the entire payload | Can expose sensitive data | Log metadata and position, mask values |

## 17. Error-Handling Workflow in a Custom Deserializer

When writing a deserializer for a data type, follow this sequence:

1. Verify the root token has the expected structure.
2. Read each property and maintain separate presence state.
3. For each property, distinguish missing, null, and value.
4. Check token type before reading values.
5. Convert using an API suited to the value range.
6. Validate range/format if it is part of the representation condition.
7. Reject unknown or duplicate fields according to the published policy.
8. When errors occur, create a JsonMappingException tied to the current parser or use DeserializationContext.
9. When manually reading nested objects, append path context using wrapWithPath() if needed.
10. Construct the object only after required data has been confirmed.
11. Let Bean Validation/domain layers enforce constraints belonging to their responsibilities.
12. Test every error case, not just the happy path.

## 18. Key Takeaways

- A custom deserializer should never silently turn invalid data into default values.
- Missing, explicit null, empty string, 0, and false are distinct states.
- Use wrappers or presence flags to separate missing properties from primitive defaults.
- Check JsonToken before calling conversion methods.
- Use JsonMappingException.from(parser, message) to create errors with location.
- Use DeserializationContext.handleUnexpectedToken() when a token does not match the expected type.
- Use reportInputMismatch() for input conditions failing the contract.
- Use getPathReference() and getLocation() for contextual logging.
- Use wrapWithPath() when manually coordinating nested mapping and needing property/index paths.
- Use defaults only when the contract explicitly specifies when they apply; never use defaults to hide parse or conversion errors.
- Separate parse errors, mapping errors, validation errors, and business rule violations.
- Do not write full sensitive payloads into exceptions or logs.
- Test missing, null, wrong type, out-of-range, unknown fields, and valid data.

Contextual error reporting ensures invalid data is caught right at the JSON boundary before entering business logic. A custom deserializer should clearly state which property failed, what type or condition was expected, and where the error occurred if known. Preserving the cause, location, and mapping path makes applications easier to diagnose and prevents silently creating objects with fabricated data.
