# Reading Data from JsonParser with Token-Type Validation

When you need to read JSON in a controlled manner, Jackson Core provides JsonParser to traverse data token by token. Each call to nextToken() advances the parser to a JSON element such as the start of an object, a field name, a string, a number, a boolean, null, or the end of an array/object.

This reading approach lets the application verify the token type before extracting a value. For example, if a contract requires quantity to be an integer, the code can accept only VALUE_NUMBER_INT instead of letting Jackson automatically convert the string "12", the number 12.5, or a boolean into a numeric value under coercion rules.

Reading directly from JsonParser is suitable when strict control over input shape is needed, when streaming large datasets, or when implementing a custom deserializer. For ordinary DTOs, standard databinding is usually more concise; only traverse tokens manually when structural and type requirements genuinely demand that level of control.

## 1. JsonParser Reads JSON as Tokens

JSON has objects, arrays, and scalar values. JsonParser turns JSON text into a sequence of tokens in order of appearance.

Example input:

~~~json
{
  "orderId": "ORD-100",
  "quantity": 2,
  "paid": true,
  "tags": ["priority", "online"]
}
~~~

The main tokens seen by the parser look like:

~~~text
START_OBJECT
FIELD_NAME         orderId
VALUE_STRING       ORD-100
FIELD_NAME         quantity
VALUE_NUMBER_INT   2
FIELD_NAME         paid
VALUE_TRUE         true
FIELD_NAME         tags
START_ARRAY
VALUE_STRING       priority
VALUE_STRING       online
END_ARRAY
END_OBJECT
~~~

JsonToken describes the current token type. The parser does not create DTOs automatically in this example; the application decides how to read and validate each token.

Common tokens:

| JsonToken | Meaning |
|---|---|
| START_OBJECT | Start of a JSON object, character { |
| END_OBJECT | End of a JSON object, character } |
| START_ARRAY | Start of a JSON array, character [ |
| END_ARRAY | End of a JSON array, character ] |
| FIELD_NAME | Property name inside an object |
| VALUE_STRING | String value |
| VALUE_NUMBER_INT | Integer numeric token |
| VALUE_NUMBER_FLOAT | Numeric token with fractional part or exponent |
| VALUE_TRUE | Boolean true value |
| VALUE_FALSE | Boolean false value |
| VALUE_NULL | JSON null value |

Structural tokens such as START_OBJECT and START_ARRAY indicate that the parser is entering a container. VALUE_* tokens represent scalar values. FIELD_NAME is a property name, not the value of that property.

## 2. Creating a Parser and Traversing Tokens

You can create a JsonParser from a JsonFactory. ObjectMapper also provides a correspondingly configured factory.

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(json)) {
    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        System.out.println(token);

        if (token == JsonToken.FIELD_NAME) {
            System.out.println("Field: " + parser.currentName());
        } else if (token == JsonToken.VALUE_STRING) {
            System.out.println("Text: " + parser.getText());
        }
    }
}
~~~

nextToken() moves the parser to the next token and returns that token type. Once the parser has consumed a valid input completely, the method returns null.

Commonly used APIs:

- currentToken() returns the token type at which the parser is currently positioned.
- nextToken() advances to the next token.
- currentName() or getCurrentName() retrieves the current field name inside an object.
- getText() retrieves the text content of the current token.
- getIntValue(), getLongValue(), getDecimalValue() retrieve numeric values after confirming an appropriate token.
- skipChildren() skips an entire open child object or array.
- getParsingContext() provides information about the current object/array context.

In code that must remain compatible across multiple Jackson 2.x versions, you may encounter both currentName() and getCurrentName(). Use the API available in your project's version; the examples below use modern Jackson's currentName().

The parser is stateful. Every call to nextToken() changes the current position, so only call getText() or getIntValue() after verifying the parser is on the expected token.

## 3. Validating the Token Before Reading a Value

Suppose a field must be a string. Do not blindly call getText() and accept every input shape. Check the token:

~~~java
JsonToken token = parser.nextToken();

if (token != JsonToken.VALUE_STRING) {
    throw JsonMappingException.from(
        parser,
        "orderId must be a JSON string"
    );
}

String orderId = parser.getText();
~~~

If the input is:

~~~json
{ "orderId": 100 }
~~~

the parser returns VALUE_NUMBER_INT for the value of orderId. The check above rejects it instead of automatically converting 100 into a string.

Similarly, if a field requires a boolean:

~~~java
JsonToken token = parser.nextToken();

if (token != JsonToken.VALUE_TRUE
        && token != JsonToken.VALUE_FALSE) {
    throw JsonMappingException.from(
        parser,
        "enabled must be a JSON boolean"
    );
}

boolean enabled = token == JsonToken.VALUE_TRUE;
~~~

This accepts only the two true boolean tokens. A string "true", the number 1, or null is not treated as a valid boolean.

If the contract allows null, handle VALUE_NULL in a separate branch before checking the value type. Do not lump null together with wrong-type tokens if the two cases need different errors.

## 4. Distinguishing Integer Numbers from Floating-Point Numbers

JSON has a single general number type, but Jackson distinguishes integer tokens from floating-point tokens by representation.

For example:

~~~json
12
~~~

is VALUE_NUMBER_INT, whereas:

~~~json
12.0
~~~

and:

~~~json
12.5
~~~

are VALUE_NUMBER_FLOAT. Exponential notation like 1e3 is also classified as a floating-point numeric token, even though its mathematical value is 1000.

If quantity must be sent as an integer, check the token strictly:

~~~java
JsonToken token = parser.nextToken();

if (token != JsonToken.VALUE_NUMBER_INT) {
    throw JsonMappingException.from(
        parser,
        "quantity must use an integer JSON token"
    );
}

int quantity = parser.getIntValue();
~~~

This rejects 12.0, 12.5, and 1e3. It checks token shape, not just mathematical value.

If the contract allows 12.0 because its mathematical value is still an integer, read it as a BigDecimal and check its scale and range. Do not call getIntValue() directly if you need to reject a non-zero fractional part.

To check the int range without relying on casting, you can read a BigInteger:

~~~java
BigInteger value = parser.getBigIntegerValue();

if (value.compareTo(BigInteger.valueOf(Integer.MIN_VALUE)) < 0
        || value.compareTo(BigInteger.valueOf(Integer.MAX_VALUE)) > 0) {
    throw JsonMappingException.from(parser, "quantity is outside int range");
}

int quantity = value.intValue();
~~~

Only call this after confirming the token is VALUE_NUMBER_INT. If the token is VALUE_NUMBER_FLOAT, reject it or handle it under a separate decimal rule.

## 5. Checking Object Structure and Field Names

When reading an object, the parser generally moves through these steps:

1. START_OBJECT.
2. FIELD_NAME.
3. The field's value token.
4. The next FIELD_NAME or END_OBJECT.

Example of a basic loop:

~~~java
if (parser.nextToken() != JsonToken.START_OBJECT) {
    throw JsonMappingException.from(parser, "Expected a JSON object");
}

while (parser.nextToken() != JsonToken.END_OBJECT) {
    if (parser.currentToken() != JsonToken.FIELD_NAME) {
        throw JsonMappingException.from(parser, "Expected a field name");
    }

    String fieldName = parser.currentName();
    JsonToken valueToken = parser.nextToken();

    if (valueToken == null) {
        throw JsonMappingException.from(parser, "Unexpected end of JSON input");
    }

    // Check valueToken and handle fieldName here.
}
~~~

Do not assume fields appear in the order declared in the class or in the order shown in a JSON example. JSON objects do not require a fixed field order. Branch by field name.

If a required field is absent, the loop can still terminate normally with END_OBJECT. The application needs to track which fields have been seen and check after the object ends.

If the input ends before END_OBJECT, the parser may throw JsonEOFException when nextToken() needs more data. Do not treat null in the middle of an object as a valid ending.

## 6. Example: Reading an Object with Token-Type Validation

Suppose a request has the contract:

~~~json
{
  "orderId": "ORD-100",
  "quantity": 2
}
~~~

orderId is a required string; quantity is a required integer within the int range. The following example shows how to read it directly:

~~~java
public record OrderRequest(String orderId, int quantity) {}

public OrderRequest readOrder(JsonParser parser) throws IOException {
    if (parser.currentToken() == null
            && parser.nextToken() != JsonToken.START_OBJECT) {
        throw JsonMappingException.from(parser, "Expected an object");
    }

    if (parser.currentToken() != JsonToken.START_OBJECT) {
        throw JsonMappingException.from(parser, "Expected an object");
    }

    String orderId = null;
    Integer quantity = null;

    while (parser.nextToken() != JsonToken.END_OBJECT) {
        if (parser.currentToken() != JsonToken.FIELD_NAME) {
            throw JsonMappingException.from(parser, "Expected a field name");
        }

        String name = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if (valueToken == null) {
            throw JsonMappingException.from(parser, "Unexpected end of input");
        }

        switch (name) {
            case "orderId" -> {
                if (valueToken != JsonToken.VALUE_STRING) {
                    throw JsonMappingException.from(
                        parser,
                        "orderId must be a string"
                    );
                }
                orderId = parser.getText();
            }
            case "quantity" -> {
                if (valueToken != JsonToken.VALUE_NUMBER_INT) {
                    throw JsonMappingException.from(
                        parser,
                        "quantity must be an integer"
                    );
                }
                quantity = parser.getIntValue();
            }
            default -> parser.skipChildren();
        }
    }

    if (orderId == null) {
        throw JsonMappingException.from(parser, "Missing orderId");
    }

    if (quantity == null) {
        throw JsonMappingException.from(parser, "Missing quantity");
    }

    return new OrderRequest(orderId, quantity);
}
~~~

The example assumes the parser is already on START_OBJECT when the method is called, or has no current token yet and needs nextToken() to reach START_OBJECT. When implementing a custom deserializer, Jackson usually already positions the parser at the starting token of the value to deserialize.

In production code, you should check for duplicate field names if the contract requires rejecting duplicate keys. You also need to decide explicitly whether unknown fields are skipped or rejected; skipChildren() only skips data and does not validate that the field is allowed.

## 7. Reading an Array and Validating Each Element

An array starts with START_ARRAY and ends with END_ARRAY. Elements can be scalars, objects, or nested arrays.

Suppose tags must be an array containing only strings:

~~~json
{
  "tags": ["java", "jackson"]
}
~~~

It can be read as follows:

~~~java
List<String> readStringArray(JsonParser parser) throws IOException {
    if (parser.currentToken() != JsonToken.START_ARRAY) {
        throw JsonMappingException.from(parser, "Expected an array");
    }

    List<String> values = new ArrayList<>();

    JsonToken token;
    while ((token = parser.nextToken()) != JsonToken.END_ARRAY) {
        if (token == null) {
            throw JsonMappingException.from(
                parser,
                "Unexpected end of array"
            );
        }

        if (token != JsonToken.VALUE_STRING) {
            throw JsonMappingException.from(
                parser,
                "Every array element must be a string"
            );
        }

        values.add(parser.getText());
    }

    return values;
}
~~~

This code rejects:

~~~json
["java", 10, true]
~~~

because the second element is not VALUE_STRING.

If the array is allowed to contain null, add a VALUE_NULL branch and decide how null is represented in the List. If the array contains child objects, read each object using a separate helper method or use databinding per element.

For very large arrays, you can process each element as the parser reaches it instead of keeping everything in a List. However, only commit an element after its tokens and structure are complete.

## 8. Reading Nested Objects and Skipping Subtrees

When the parser is positioned at START_OBJECT or START_ARRAY of a field that does not need processing, skipChildren() skips the entire subtree and leaves the parser at the matching container end token.

Example:

~~~java
String name = parser.currentName();
JsonToken valueToken = parser.nextToken();

if ("metadata".equals(name)) {
    parser.skipChildren();
} else {
    // Handle other fields.
}
~~~

If metadata is an object or array, the parser skips its nested contents. If metadata is a scalar, skipChildren() does nothing.

This is useful when a schema has many fields but a consumer only needs a few. It avoids manually traversing every level of an irrelevant subtree.

Do not call skipChildren() before processing a field you need to keep. Once the parser has skipped a subtree, child tokens can no longer be read from the current position. If you need to process it multiple times, you can store a node, buffer the data, or parse it separately by design.

## 9. Distinguishing Null, Missing Fields, and Wrong Token Types

These three cases are different:

~~~json
{}
~~~

~~~json
{ "quantity": null }
~~~

~~~json
{ "quantity": "2" }
~~~

- Absent quantity: the field is missing.
- VALUE_NULL: the field is present with explicit null.
- VALUE_STRING: the field is present with the wrong type if the contract requires a number.

When reading manually, the application can preserve the distinction by tracking seen fields:

~~~java
boolean quantitySeen = false;
Integer quantity = null;

// When encountering field quantity:
quantitySeen = true;

if (valueToken == JsonToken.VALUE_NULL) {
    throw JsonMappingException.from(parser, "quantity must not be null");
}

if (valueToken != JsonToken.VALUE_NUMBER_INT) {
    throw JsonMappingException.from(parser, "quantity must be an integer");
}
~~~

After END_OBJECT:

~~~java
if (!quantitySeen) {
    throw JsonMappingException.from(parser, "quantity is required");
}
~~~

For reference types, use a boolean flag or a set of seen field names if you need to distinguish missing from null. Checking only whether the value variable is non-null is insufficient if null is allowed while the field is required to appear.

For primitive int, Java has a default value of 0. If you use a primitive variable to track parsing, you cannot tell whether 0 came from the input or is just the initial value. Use Integer or a presence flag during reading, and only construct the primitive DTO after checking.

## 10. Handling Unknown Fields and Duplicate Fields

When the parser encounters a FIELD_NAME not in the schema, the application has two main choices:

**Ignore unknown fields:**

~~~java
default -> parser.skipChildren();
~~~

This keeps the consumer compatible with producers that may add new fields. If the value is an object or array, skipChildren() discards all of its nested contents.

**Reject unknown fields:**

~~~java
default -> throw JsonMappingException.from(
    parser,
    "Unknown property: " + name
);
~~~

This suits closed contracts where every field must be declared.

Duplicate fields also require an explicit policy. For example:

~~~json
{
  "quantity": 2,
  "quantity": 9
}
~~~

If the parser reads sequentially and code reassigns the variable, the later value may overwrite the earlier one. To reject duplicate names, track seen names:

~~~java
Set<String> seen = new HashSet<>();

if (!seen.add(name)) {
    throw JsonMappingException.from(
        parser,
        "Duplicate property: " + name
    );
}
~~~

Or enable StreamReadFeature.STRICT_DUPLICATE_DETECTION on JsonFactory so the parser detects repeated names within an object. This parser-wide mechanism is useful when many object types need the same policy.

Do not rely on whether consumers typically take the first or last value of a duplicate key. Different parsers and systems can behave differently.

## 11. Validating Token Types for Nested Objects

Suppose the customer field must be an object:

~~~json
{
  "customer": {
    "id": "CUS-17",
    "name": "Linh"
  }
}
~~~

Before reading child fields, confirm the token is START_OBJECT:

~~~java
if (valueToken != JsonToken.START_OBJECT) {
    throw JsonMappingException.from(parser, "customer must be an object");
}
~~~

Then loop over the inner FIELD_NAMEs and verify the token of each value. Do not call parser.getText() assuming every value is a string.

If the child field is an array, confirm START_ARRAY. If it is a scalar, confirm the corresponding VALUE_* token. Nested structures should be extracted into small helper methods like readCustomer(), readTags(), or readAddress() so token logic stays clear and easy to test.

When a child helper returns, the parser must sit on the exact END_OBJECT or END_ARRAY token of that subtree. If the helper consumes too many tokens or stops too early, the parent loop loses synchronization.

## 12. Reading Data with a Custom JsonDeserializer

When you want to integrate token validation with ObjectMapper, write a JsonDeserializer<T>. Jackson calls deserialize() at the parser's exact position for the value being converted.

Complete example:

~~~java
public record OrderRequest(
    String orderId,
    int quantity,
    List<String> tags
) {}
~~~

Deserializer:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class OrderRequestDeserializer
        extends StdDeserializer<OrderRequest> {

    public OrderRequestDeserializer() {
        super(OrderRequest.class);
    }

    @Override
    public OrderRequest deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        if (parser.currentToken() == null
                && parser.nextToken() != JsonToken.START_OBJECT) {
            throw JsonMappingException.from(parser, "Expected an object");
        }

        if (parser.currentToken() != JsonToken.START_OBJECT) {
            throw JsonMappingException.from(parser, "Expected an object");
        }

        String orderId = null;
        Integer quantity = null;
        List<String> tags = new ArrayList<>();

        Set<String> seen = new HashSet<>();

        JsonToken token;
        while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
            if (token == null) {
                throw JsonMappingException.from(
                    parser,
                    "Unexpected end of OrderRequest"
                );
            }

            if (token != JsonToken.FIELD_NAME) {
                throw JsonMappingException.from(parser, "Expected a field name");
            }

            String name = parser.currentName();

            if (!seen.add(name)) {
                throw JsonMappingException.from(
                    parser,
                    "Duplicate property: " + name
                );
            }

            JsonToken valueToken = parser.nextToken();

            if (valueToken == null) {
                throw JsonMappingException.from(
                    parser,
                    "Missing value for property " + name
                );
            }

            switch (name) {
                case "orderId" -> {
                    if (valueToken != JsonToken.VALUE_STRING) {
                        throw JsonMappingException.from(
                            parser,
                            "orderId must be a string"
                        );
                    }
                    orderId = parser.getText();
                }
                case "quantity" -> {
                    if (valueToken != JsonToken.VALUE_NUMBER_INT) {
                        throw JsonMappingException.from(
                            parser,
                            "quantity must be an integer"
                        );
                    }
                    quantity = parser.getIntValue();
                }
                case "tags" -> {
                    if (valueToken != JsonToken.START_ARRAY) {
                        throw JsonMappingException.from(
                            parser,
                            "tags must be an array"
                        );
                    }

                    tags.clear();

                    JsonToken element;
                    while ((element = parser.nextToken()) != JsonToken.END_ARRAY) {
                        if (element == null) {
                            throw JsonMappingException.from(
                                parser,
                                "Unexpected end of tags array"
                            );
                        }

                        if (element != JsonToken.VALUE_STRING) {
                            throw JsonMappingException.from(
                                parser,
                                "Every tag must be a string"
                            );
                        }

                        tags.add(parser.getText());
                    }
                }
                default -> parser.skipChildren();
            }
        }

        if (orderId == null) {
            throw JsonMappingException.from(parser, "Missing orderId");
        }

        if (quantity == null) {
            throw JsonMappingException.from(parser, "Missing quantity");
        }

        return new OrderRequest(orderId, quantity, List.copyOf(tags));
    }
}
~~~

This deserializer applies a specific policy:

- Root must be an object.
- orderId must be VALUE_STRING.
- quantity must be VALUE_NUMBER_INT and within int range.
- tags, if present, must be an array containing only strings.
- Missing tags is treated as an empty list.
- Unknown fields are skipped.
- Duplicate fields are rejected.
- Explicit null for declared fields is rejected because it does not match the required token type.

If you want tags to allow null, add a VALUE_NULL branch and define the corresponding Java result. If you want unknown fields rejected, replace default with JsonMappingException. These are policies of a specific contract, not mandatory rules for every deserializer.

## 13. Registering a Custom Deserializer

You can register a deserializer via SimpleModule:

~~~java
SimpleModule module = new SimpleModule();
module.addDeserializer(
    OrderRequest.class,
    new OrderRequestDeserializer()
);

ObjectMapper mapper = JsonMapper.builder()
    .addModule(module)
    .build();
~~~

Then use ObjectMapper as usual:

~~~java
OrderRequest request = mapper.readValue(json, OrderRequest.class);
~~~

If only one property needs custom reading, you can place @JsonDeserialize(using = ...) on that property or corresponding type.

Modules should be registered when the mapper is built, before the mapper is shared across threads. Do not add modules or mutate mapper configuration after the application has started handling concurrent requests.

If Spring Boot auto-configures ObjectMapper, register the module on the mapper actually used by the HTTP message converter. Creating a new mapper in a service does not change how the framework deserializes @RequestBody.

## 14. Parser Position When Jackson Calls a Custom Deserializer

A common mistake is calling nextToken() too many times at the start of deserialize().

When Jackson Databind invokes a custom deserializer for an object property, the parser is normally already positioned at the first token of the value, such as START_OBJECT. If code always calls nextToken() immediately, it may skip the opening token and land on FIELD_NAME.

A safe pattern is usually:

~~~java
JsonToken current = parser.currentToken();

if (current == null) {
    current = parser.nextToken();
}

if (current != JsonToken.START_OBJECT) {
    throw JsonMappingException.from(parser, "Expected an object");
}
~~~

After that, the loop calls nextToken() to fetch the next FIELD_NAME.

When writing custom reader helpers invoked from manual streaming code, document the parser position contract clearly: which token the parser is on when the helper is called, and which token it is on when the helper returns. This prevents parent and child methods from consuming the same token.

For scalar or array custom deserializers, the same logic applies: check currentToken() before reading the value or traversing elements.

## 15. skipChildren() and Keeping the Parser Synchronized

skipChildren() is useful, but you must understand the resulting position after calling it.

If the parser is on START_OBJECT or START_ARRAY, the method skips all nested contents and stops at the matching END_OBJECT or END_ARRAY.

Example:

~~~java
JsonToken valueToken = parser.nextToken();

if (valueToken == JsonToken.START_OBJECT
        || valueToken == JsonToken.START_ARRAY) {
    parser.skipChildren();
}
~~~

After this call, the outer loop can call nextToken() to move to the next field. You do not need to call nextToken() an extra time to pass the END_* token because skipChildren() already positioned the parser at the container's end token.

If skipChildren() is called while the parser is on a scalar, it does not skip the next token. Therefore, only use it once you know the current token is a container or when no-op behavior on scalars is intended.

## 16. Checking the Root and Trailing Data

A custom deserializer is usually responsible only for reading the value of the type it handles. Verifying that the entire input contains only a single root JSON value is a policy at the ObjectReader or ObjectMapper level.

If the contract requires a single document, enable FAIL_ON_TRAILING_TOKENS:

~~~java
ObjectReader strictReader = mapper
    .readerFor(OrderRequest.class)
    .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

OrderRequest request = strictReader.readValue(json);
~~~

The deserializer finishes reading OrderRequest's END_OBJECT. The strict reader continues checking for remaining tokens and rejects input if there is a second root value.

Example input:

~~~text
{"orderId":"ORD-100","quantity":2} true
~~~

The first object is valid, but the trailing boolean is extra data. This is a document-boundary error, distinct from a field inside an object having the wrong token type.

## 17. Handling EOF and Parse Errors During Token Reading

If the source ends while the parser still needs more tokens to close an object or array, Jackson may throw JsonEOFException or JsonParseException accordingly.

Example:

~~~json
{
  "orderId": "ORD-100",
  "tags": ["java"
~~~

Do not catch the error and return a DTO constructed from the fields read so far. An object is valid only when the entire structure has been completely read.

JsonMappingException applies to syntactically parseable input that violates mapping rules or token types required by the deserializer. JsonEOFException reflects an input source ending before syntax is complete. IOException may also originate from files, sockets, or transport.

Let parse/I/O errors propagate to the appropriate adapter layer. There, the application decides whether to return HTTP 400, mark a message failed, or request redelivery from the producer. Do not treat every error as a type mismatch; transport errors have a different retry policy from contract errors.

## 18. Testing Token Validation with JUnit

Tests should verify both valid inputs and wrong-type tokens:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;
import org.junit.jupiter.api.Test;

class OrderRequestDeserializerTest {

    private final ObjectMapper mapper;

    OrderRequestDeserializerTest() {
        SimpleModule module = new SimpleModule();
        module.addDeserializer(
            OrderRequest.class,
            new OrderRequestDeserializer()
        );

        mapper = JsonMapper.builder()
            .addModule(module)
            .build();
    }

    @Test
    void readsExpectedTokenTypes() throws Exception {
        String json = """
            {
              "quantity": 2,
              "tags": ["java", "jackson"],
              "orderId": "ORD-100"
            }
            """;

        OrderRequest request = mapper.readValue(json, OrderRequest.class);

        assertEquals("ORD-100", request.orderId());
        assertEquals(2, request.quantity());
        assertEquals(List.of("java", "jackson"), request.tags());
    }

    @Test
    void rejectsStringForIntegerField() {
        String json = """
            {
              "orderId": "ORD-100",
              "quantity": "2"
            }
            """;

        assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(json, OrderRequest.class)
        );
    }

    @Test
    void rejectsFloatingPointTokenForIntegerField() {
        String json = """
            {
              "orderId": "ORD-100",
              "quantity": 2.0
            }
            """;

        assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(json, OrderRequest.class)
        );
    }

    @Test
    void rejectsNonStringArrayElement() {
        String json = """
            {
              "orderId": "ORD-100",
              "quantity": 2,
              "tags": ["java", 10]
            }
            """;

        assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(json, OrderRequest.class)
        );
    }
}
~~~

Imports for List, OrderRequest, and the types inside the deserializer need to be added in a real project. These tests verify token types, not just final values.

Additional tests should cover:

- Root is an array or scalar instead of an object.
- Missing required field.
- Explicit null.
- Unknown field.
- Duplicate field.
- Out-of-range integer.
- Truncated nested array or object.
- A second root value after a valid object.

If the project has a policy allowing null or unknown fields, tests must reflect that policy accurately.

## 19. When to Use JsonParser Instead of readValue or readTree?

| Reading Approach | Suitable When |
|---|---|
| readValue() into a DTO | Schema is stable, Java types are clear, and default coercion satisfies the contract. |
| readTree() into JsonNode | Flexible structural inspection or modification is needed, and holding the tree in memory is acceptable. |
| JsonParser token-by-token | Exact token checking, large payload processing, or sequential reading is needed. |
| Custom JsonDeserializer | Custom token validation is needed while still integrating with ObjectMapper and DTOs. |

JsonParser provides high control, but the code is longer and error-prone if token positions are not tightly managed. For ordinary data, prefer databinding and appropriate features/annotations. When you need to reject a specific token form or handle complex schemas, a custom deserializer is a sensible place to centralize the rules.

The tree model sits between the two approaches: easier to manipulate than streaming, but holds the entire tree in memory. If the payload is very large, streaming is usually more memory-efficient.

## 20. Workflow for Writing a Safe Token Reader

When implementing a parser or custom deserializer, follow this sequence:

1. Determine whether the root must be an object, array, or scalar.
2. Check currentToken() before consuming tokens.
3. For objects, read FIELD_NAME before reading the value token.
4. Check JsonToken before calling value-extraction getters.
5. Distinguish VALUE_NULL, missing fields, and wrong-type tokens.
6. Check numeric ranges before converting to primitives.
7. Use skipChildren() for subtrees that do not need processing.
8. Track seen fields if missing or duplicate detection is required.
9. Read up to the root's END_OBJECT/END_ARRAY.
10. Use FAIL_ON_TRAILING_TOKENS if only one root value is permitted.
11. Let EOF and I/O errors be handled at the appropriate adapter layer.
12. Create or commit the business result only after the entire value has been read completely.

## Conclusion

JsonParser provides token-by-token JSON reading and allows validating data types before converting them into Java values. By checking START_OBJECT, FIELD_NAME, VALUE_STRING, VALUE_NUMBER_INT, START_ARRAY, and their corresponding tokens, applications can enforce strict input contracts and avoid unintended coercion.

Use JsonParser directly when streaming or low-level token control is needed; use a custom JsonDeserializer when you want to encapsulate those rules inside ObjectMapper. Managing parser position, distinguishing missing/null/wrong type, skipping subtrees properly, and reading the full root will make readers predictable. For standard DTOs, regular databinding remains the simpler option; move to token-level validation only when the contract genuinely requires it.
