# Reading Field Names and Values by Token Type

In Jackson Core, streaming JSON reading means the parser sequentially supplies tokens in the order they appear in the text. Instead of immediately creating a JSON tree or a complete DTO, the application can inspect each token, read the field name, extract the value in the appropriate type, and decide how to proceed.

The key principle to master is that **a field name and the field's value are two separate tokens**. Inside a JSON object, Jackson emits the FIELD_NAME token first, and only then emits the token representing the corresponding value—such as VALUE_STRING, VALUE_NUMBER_INT, VALUE_TRUE, START_OBJECT, or START_ARRAY. Reading correctly must be driven by the current token type rather than guessing the type solely from the field name or calling value-retrieval methods arbitrarily.

## 1. What Is a Token?

A token is a small unit returned by JsonParser while traversing JSON. For example:

~~~json
{
  "name": "Mai",
  "age": 25,
  "active": true
}
~~~

The token stream can be visualized as:

~~~text
START_OBJECT
  FIELD_NAME       "name"
  VALUE_STRING     "Mai"
  FIELD_NAME       "age"
  VALUE_NUMBER_INT 25
  FIELD_NAME       "active"
  VALUE_TRUE       true
END_OBJECT
~~~

Tokens indicate where the parser sits in the JSON structure and what form the current value takes. For an object, the field name is emitted before its value. For an array, the parser emits the array-start token, each element's tokens, and the array-end token.

Applications typically use JsonToken to branch:

- If the token is FIELD_NAME, read the current field name.
- If the token is VALUE_STRING, read the string content.
- If the token is VALUE_NUMBER_INT or VALUE_NUMBER_FLOAT, read the numeric value.
- If the token is VALUE_TRUE or VALUE_FALSE, read the boolean.
- If the token is VALUE_NULL, handle null.
- If the token is START_OBJECT or START_ARRAY, process the nested structure.

## 2. JsonParser and JsonToken

JsonParser belongs to Jackson Core and is responsible for parsing JSON syntax and emitting tokens. JsonToken is an enum describing the type of token the parser is currently standing on.

A parser can be created from JsonFactory:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(json)) {
    JsonToken token;
    while ((token = parser.nextToken()) != null) {
        System.out.println(token);
    }
}
~~~

In applications already using ObjectMapper, you can retrieve the JsonFactory from the mapper to share the underlying configuration:

~~~java
JsonFactory factory = mapper.getFactory();
try (JsonParser parser = factory.createParser(json)) {
    // Read tokens
}
~~~

The nextToken() method advances the parser to the next token and returns that token type. At the end of input, it returns null. The currentToken() method returns the current token without advancing the parser.

Common tokens:

| JsonToken | Meaning |
|---|---|
| START_OBJECT | Start of a JSON object, `{` character |
| END_OBJECT | End of a JSON object, `}` character |
| START_ARRAY | Start of a JSON array, `[` character |
| END_ARRAY | End of a JSON array, `]` character |
| FIELD_NAME | Name of a field in an object |
| VALUE_STRING | String value |
| VALUE_NUMBER_INT | Integer value in JSON |
| VALUE_NUMBER_FLOAT | Number value with a fractional part or floating-point notation |
| VALUE_TRUE | Boolean value true |
| VALUE_FALSE | Boolean value false |
| VALUE_NULL | Null value |
| VALUE_EMBEDDED_OBJECT | Embedded object value, commonly seen in certain streams or extended formats |
| NOT_AVAILABLE | No token available yet, mainly relevant to non-blocking parsers |

For standard textual JSON, the most important tokens are START_OBJECT, END_OBJECT, START_ARRAY, END_ARRAY, FIELD_NAME, and the VALUE_* tokens.

## 3. Distinguishing FIELD_NAME and Value Tokens

This is the core rule when reading an object:

~~~json
{
  "city": "Hà Nội"
}
~~~

The parser does not return a single token containing both the name city and the value Hà Nội. It returns two steps:

1. FIELD_NAME with the field name content city.
2. VALUE_STRING with the value content Hà Nội.

Therefore, the common reading pattern is:

~~~java
if (parser.nextToken() != JsonToken.START_OBJECT) {
    throw new IllegalStateException("Expected JSON object");
}

while (parser.nextToken() == JsonToken.FIELD_NAME) {
    String fieldName = parser.currentName();
    JsonToken valueToken = parser.nextToken();

    // Process fieldName and valueToken
}
~~~

After nextToken() returns FIELD_NAME, currentName() returns the field name. The subsequent nextToken() call moves to the value token. Once the value has been read, the loop continues calling nextToken() to reach the next FIELD_NAME or END_OBJECT.

Do not call nextToken() twice in a row while forgetting to process the token in between. Skipping the FIELD_NAME token causes the application to lose the field name needed to interpret the value.

## 4. Reading Field Names with currentName()

When the parser is on a FIELD_NAME token or a value token belonging to an object field, currentName() returns the corresponding property name in the current object context.

Example:

~~~java
while (parser.nextToken() == JsonToken.FIELD_NAME) {
    String fieldName = parser.currentName();
    JsonToken valueToken = parser.nextToken();

    System.out.println("Field: " + fieldName);
    System.out.println("Value token: " + valueToken);
}
~~~

currentName() does not advance the parser. It only queries the field name associated with the current position. Inside an array context, elements do not have individual field names; currentName() may reflect the enclosing object's field name if any, so do not treat it as an individual array element's name.

In older Jackson versions you may see getCurrentName(). The currentName() API is the modern call; use the API appropriate for your project's Jackson version.

## 5. Reading Token Content with getText()

getText() returns the textual content of the current token. The result depends on the token:

| Current Token | Value Typically Returned by getText() |
|---|---|
| FIELD_NAME | Field name |
| VALUE_STRING | String content with escapes already decoded by the parser |
| VALUE_NUMBER_INT | Text representing the integer |
| VALUE_NUMBER_FLOAT | Text representing the floating-point number |
| VALUE_TRUE | The string true |
| VALUE_FALSE | The string false |
| VALUE_NULL | The string null |

Example:

~~~java
String json = """
    {
      "name": "Mai",
      "score": 9.5
    }
    """;

try (JsonParser parser = factory.createParser(json)) {
    while (parser.nextToken() != null) {
        JsonToken token = parser.currentToken();

        if (token == JsonToken.FIELD_NAME) {
            System.out.println("Name: " + parser.currentName());
        } else if (token == JsonToken.VALUE_STRING
                || token == JsonToken.VALUE_NUMBER_FLOAT) {
            System.out.println("Content: " + parser.getText());
        }
    }
}
~~~

getText() is useful when inspecting the textual form of a token. However, for numbers, if the application needs a specific Java numeric type or must preserve precision, use the corresponding numeric accessor methods instead of parsing the string manually.

For VALUE_STRING, getText() returns the content after JSON escapes have been decoded. For example, if JSON contains a string with an escaped newline, the Java string value contains an actual newline character between the two text segments.

## 6. Reading Strings by Token Type

If a field is expected to be a string, check the token before calling getText():

~~~java
if (valueToken == JsonToken.VALUE_STRING) {
    String value = parser.getText();
} else if (valueToken == JsonToken.VALUE_NULL) {
    // Handle null
} else {
    throw new IllegalArgumentException("Expected a JSON string");
}
~~~

This makes the data contract clear: strings must be sent as JSON strings. If the application wants to accept numbers or booleans and convert them to strings, coercion APIs like getValueAsString() can be used, but confirm that this is truly required by the contract.

Example:

~~~java
String textValue = parser.getValueAsString();
~~~

getValueAsString() can convert certain scalars into string form. It is not equivalent to checking for VALUE_STRING. If the token is an object or array, this method does not turn the entire structure into a JSON string.

An overload allows specifying a default value:

~~~java
String textValue = parser.getValueAsString("unknown");
~~~

If the token cannot be converted into a string under the parser's rules, the default value may be returned. When you need to clearly distinguish null, wrong token types, and missing fields, check JsonToken directly.

## 7. Reading Integers and Floating-Point Numbers

JSON has two main numeric token groups:

- VALUE_NUMBER_INT: integer numbers in JSON text.
- VALUE_NUMBER_FLOAT: numbers with a fractional part or floating-point representation.

The parser provides numeric accessor methods:

| Method | Java Type |
|---|---|
| getIntValue() | int |
| getLongValue() | long |
| getBigIntegerValue() | BigInteger |
| getFloatValue() | float |
| getDoubleValue() | double |
| getDecimalValue() | BigDecimal |
| getNumberValue() | Number suited to the value and parser |
| getNumberType() | The numeric type used by the parser |

Example:

~~~java
if (valueToken == JsonToken.VALUE_NUMBER_INT) {
    int quantity = parser.getIntValue();
} else if (valueToken == JsonToken.VALUE_NUMBER_FLOAT) {
    BigDecimal amount = parser.getDecimalValue();
} else {
    throw new IllegalArgumentException("Expected a JSON number");
}
~~~

If a value may exceed the int range, use getLongValue() or getBigIntegerValue() depending on the contract. getIntValue() can throw a conversion error if the number falls outside the int range.

For monetary amounts or decimals requiring exact precision, getDecimalValue() is generally more appropriate than getDoubleValue(). double uses binary floating-point representation and cannot represent every decimal fraction exactly.

### Checking NumberType

getNumberType() indicates which numeric type the parser is currently using to represent the value:

~~~java
if (valueToken == JsonToken.VALUE_NUMBER_INT
        || valueToken == JsonToken.VALUE_NUMBER_FLOAT) {
    JsonParser.NumberType numberType = parser.getNumberType();
    Number number = parser.getNumberValue();
}
~~~

Possible types include INT, LONG, BIG_INTEGER, FLOAT, DOUBLE, and BIG_DECIMAL depending on the parser and configuration. Do not assume every JSON number becomes an Integer or Double.

### Do Not Use getValueAsInt When Strict Checking Is Needed

getValueAsInt() and the getValueAsLong() overloads can perform coercion from certain scalar forms. For instance, a numeric string may be converted into an integer according to the parser's rules. Overloads with a default value can return a fallback if conversion fails.

~~~java
int value = parser.getValueAsInt(-1);
~~~

This is convenient for flexible data, but it can mask the difference between a missing field, null, and a wrong token type. If the contract requires a JSON number, check for VALUE_NUMBER_INT before calling getIntValue().

## 8. Reading Booleans and Null

Booleans in JSON have two distinct tokens:

- VALUE_TRUE
- VALUE_FALSE

Null is VALUE_NULL and is not boolean false.

~~~java
switch (valueToken) {
    case VALUE_TRUE -> {
        boolean enabled = true;
    }
    case VALUE_FALSE -> {
        boolean enabled = false;
    }
    case VALUE_NULL -> {
        // No value
    }
    default -> throw new IllegalArgumentException(
        "Expected true, false or null"
    );
}
~~~

getBooleanValue() retrieves the boolean value of a boolean token. If you need to distinguish null from false, inspect the token first:

~~~java
Boolean enabled;

if (valueToken == JsonToken.VALUE_TRUE) {
    enabled = Boolean.TRUE;
} else if (valueToken == JsonToken.VALUE_FALSE) {
    enabled = Boolean.FALSE;
} else if (valueToken == JsonToken.VALUE_NULL) {
    enabled = null;
} else {
    throw new IllegalArgumentException("Expected boolean or null");
}
~~~

Do not use getValueAsBoolean(false) if you need to distinguish invalid tokens from false. Default-value APIs suit intentional coercion, whereas strict processing should rely on token types.

## 9. Reading an Object and Retrieving Values by Field Name

The following example reads an object containing name, age, and active fields. Each field's token type is checked before extracting the value:

~~~java
String json = """
    {
      "name": "Mai",
      "age": 25,
      "active": true
    }
    """;

String name = null;
Integer age = null;
Boolean active = null;

try (JsonParser parser = factory.createParser(json)) {
    if (parser.nextToken() != JsonToken.START_OBJECT) {
        throw new IllegalArgumentException("Expected an object");
    }

    JsonToken token;
    while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
        if (token == null) {
            throw new IllegalArgumentException("Unexpected end of JSON");
        }
        if (token != JsonToken.FIELD_NAME) {
            throw new IllegalArgumentException("Expected a field name");
        }

        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if (valueToken == null) {
            throw new IllegalArgumentException("Missing field value");
        }

        switch (fieldName) {
            case "name" -> {
                if (valueToken == JsonToken.VALUE_STRING) {
                    name = parser.getText();
                } else if (valueToken == JsonToken.VALUE_NULL) {
                    name = null;
                } else {
                    throw new IllegalArgumentException("name must be a string");
                }
            }
            case "age" -> {
                if (valueToken == JsonToken.VALUE_NUMBER_INT) {
                    age = parser.getIntValue();
                } else if (valueToken == JsonToken.VALUE_NULL) {
                    age = null;
                } else {
                    throw new IllegalArgumentException("age must be an integer");
                }
            }
            case "active" -> {
                if (valueToken == JsonToken.VALUE_TRUE) {
                    active = true;
                } else if (valueToken == JsonToken.VALUE_FALSE) {
                    active = false;
                } else if (valueToken == JsonToken.VALUE_NULL) {
                    active = null;
                } else {
                    throw new IllegalArgumentException("active must be boolean");
                }
            }
            default -> parser.skipChildren();
        }
    }
}
~~~

This pattern cleanly separates four operations:

1. Read FIELD_NAME.
2. Save the field name.
3. Advance to the value token.
4. Select the reading method based on token type and field contract.

The example also shows that a field absent from JSON keeps the Java variable's initial value. If a field must be required, the application must track whether the field has been seen and validate it after the loop.

## 10. Reading Nested Objects

A field's value can be another object:

~~~json
{
  "id": 10,
  "address": {
    "city": "Đà Nẵng",
    "country": "VN"
  }
}
~~~

After the parser reads FIELD_NAME address, the next nextToken() call returns START_OBJECT. The application needs to step into the child object and read its fields until the matching END_OBJECT.

~~~java
if ("address".equals(fieldName)
        && valueToken == JsonToken.START_OBJECT) {

    while (parser.nextToken() != JsonToken.END_OBJECT) {
        JsonToken childToken = parser.currentToken();
        if (childToken == null) {
            throw new IllegalArgumentException("Unexpected end in address");
        }
        if (childToken != JsonToken.FIELD_NAME) {
            throw new IllegalArgumentException("Expected address field");
        }

        String childName = parser.currentName();
        JsonToken childValueToken = parser.nextToken();

        if ("city".equals(childName)
                && childValueToken == JsonToken.VALUE_STRING) {
            city = parser.getText();
        } else if ("country".equals(childName)
                && childValueToken == JsonToken.VALUE_STRING) {
            country = parser.getText();
        } else {
            parser.skipChildren();
        }
    }
}
~~~

Here, the inner loop consumes the entire address object and ends when the parser is at the child object's END_OBJECT. The outer loop then continues from the token following the child object.

When nesting is deep or there are multiple object types, extract separate reading methods such as readAddress(parser) and readCustomer(parser) to keep code readable. Each method must clearly specify that the parser is positioned at START_OBJECT when called and will end at the matching END_OBJECT.

## 11. Reading Arrays and Individual Elements

A JSON array begins with START_ARRAY and ends with END_ARRAY. Each element can be a scalar, an object, or another array.

Example:

~~~json
{
  "tags": ["java", "jackson", "json"]
}
~~~

After reading the field name tags, the parser reaches START_ARRAY. Each element can be read as follows:

~~~java
if ("tags".equals(fieldName)
        && valueToken == JsonToken.START_ARRAY) {

    List<String> tags = new ArrayList<>();

    JsonToken itemToken;
    while ((itemToken = parser.nextToken()) != JsonToken.END_ARRAY) {
        if (itemToken == null) {
            throw new IllegalArgumentException("Unexpected end of tags");
        }

        if (itemToken == JsonToken.VALUE_STRING) {
            tags.add(parser.getText());
        } else if (itemToken == JsonToken.VALUE_NULL) {
            tags.add(null);
        } else {
            throw new IllegalArgumentException("Tag must be a string");
        }
    }
}
~~~

There is no FIELD_NAME inside an array unless an element of the array is an object. The parser simply returns each element's tokens in order.

For an array of objects:

~~~json
{
  "items": [
    {"sku": "A01", "quantity": 2},
    {"sku": "B02", "quantity": 1}
  ]
}
~~~

Abbreviated token stream:

~~~text
FIELD_NAME "items"
START_ARRAY
  START_OBJECT
    FIELD_NAME "sku"
    VALUE_STRING "A01"
    FIELD_NAME "quantity"
    VALUE_NUMBER_INT 2
  END_OBJECT
  START_OBJECT
    FIELD_NAME "sku"
    VALUE_STRING "B02"
    FIELD_NAME "quantity"
    VALUE_NUMBER_INT 1
  END_OBJECT
END_ARRAY
~~~

Each START_OBJECT can be delegated to an item-reading method. That method reads up to the matching END_OBJECT, after which the array loop continues to the next element.

## 12. skipChildren() to Skip Unneeded Structures

When the parser is at START_OBJECT or START_ARRAY, skipChildren() skips all nested content and stops at the matching END_OBJECT or END_ARRAY.

Example:

~~~json
{
  "id": 10,
  "debug": {
    "trace": ["a", "b", "c"],
    "details": {
      "source": "internal"
    }
  },
  "name": "Mai"
}
~~~

If the application does not need debug, it can skip it:

~~~java
if ("debug".equals(fieldName)) {
    parser.skipChildren();
}
~~~

After skipChildren() completes, the parser is at the closing token of the child structure. The next nextToken() call moves to the next token in the parent object—in this example, FIELD_NAME name.

skipChildren() is useful when JSON has large branches but the application only needs a few fields. It also helps handle unknown fields without manually traversing every level. On scalar tokens, skipChildren() skips no additional structure.

## 13. Optimized Field Reading with nextFieldName()

JsonParser provides nextFieldName() to advance to the next field and return the field name if the new token is FIELD_NAME. The method returns null if the next token is not a field name or the object's content has ended.

~~~java
if (parser.nextToken() != JsonToken.START_OBJECT) {
    throw new IllegalArgumentException("Expected object");
}

String fieldName;
while ((fieldName = parser.nextFieldName()) != null) {
    JsonToken valueToken = parser.nextToken();

    if ("name".equals(fieldName)
            && valueToken == JsonToken.VALUE_STRING) {
        name = parser.getText();
    } else {
        parser.skipChildren();
    }
}
~~~

nextFieldName() is a concise shorthand for calling nextToken() and checking FIELD_NAME. Some parsers can optimize field-name comparison, especially when using the overload accepting SerializableString.

Example:

~~~java
SerializedString expectedName = new SerializedString("name");

if (parser.nextFieldName(expectedName)) {
    JsonToken valueToken = parser.nextToken();
    // Read the value of the name field
}
~~~

The overload taking SerializableString is useful when reading a structure with known field names that requires optimization. For typical code, nextToken() and currentName() are usually easier to read.

Note: nextFieldName() returns null in multiple situations where the token is not a field name. If you need to distinguish END_OBJECT from EOF or another token, check currentToken() or use an explicit nextToken() loop.

## 14. Fast-Read Methods: nextTextValue(), nextIntValue(), and nextBooleanValue()

Jackson provides several methods that combine advancing the parser and retrieving a value if the next token has the right type:

| Method | Behavior |
|---|---|
| nextTextValue() | Advances token; returns content if the new token is VALUE_STRING |
| nextIntValue(defaultValue) | Advances token; returns int if the new token matches, otherwise returns default |
| nextLongValue(defaultValue) | Same for long |
| nextBooleanValue() | Advances token; returns Boolean for VALUE_TRUE/FALSE, otherwise may return null |

Example:

~~~java
if (parser.nextToken() == JsonToken.FIELD_NAME
        && "name".equals(parser.currentName())) {
    String name = parser.nextTextValue();
}
~~~

nextTextValue() already calls nextToken() to move to the next value. Do not call nextToken() a second time before processing the value, or the parser will skip that token.

These fast-read methods can return the same default value or null across multiple cases: wrong token type, null token, or end of data depending on the method. If you need to distinguish those cases precisely, use nextToken() and inspect JsonToken directly.

## 15. Reading by Field Name and Validating Token Type

A common mistake is checking only the field name and then calling a value getter without verifying the token. Example:

~~~java
if ("age".equals(parser.currentName())) {
    int age = parser.getIntValue();
}
~~~

This snippet is safe only if the parser is guaranteed to be on a numeric token. If the actual value is a string, null, or an object, the call may fail or violate the contract.

Check both the name and the token:

~~~java
if (token == JsonToken.FIELD_NAME
        && "age".equals(parser.currentName())) {

    JsonToken valueToken = parser.nextToken();

    if (valueToken == JsonToken.VALUE_NUMBER_INT) {
        int age = parser.getIntValue();
    } else if (valueToken == JsonToken.VALUE_NULL) {
        // Null policy
    } else {
        throw new IllegalArgumentException("age must be an integer");
    }
}
~~~

The field name identifies the business meaning; the token identifies the actual data shape. Both must be checked before conversion.

## 16. Distinguishing getText(), getValueAsString(), and getXxxValue()

These methods serve different purposes:

| Method | Purpose | When to Use |
|---|---|---|
| getText() | Gets the textual representation of the current token | Reading strings, viewing field name content or numeric text |
| getValueAsString() | Gets scalar value as a String, with possible coercion | When the contract allows converting certain scalars to strings |
| getIntValue() | Gets integer value as int | When the token is confirmed numeric and within range |
| getDecimalValue() | Gets number as BigDecimal | When decimal precision is required |
| getBooleanValue() | Gets boolean from a boolean token | When VALUE_TRUE/FALSE is confirmed |
| getEmbeddedObject() | Gets an embedded object | With parsers/formats supporting embedded objects |

Do not use getText() and manually parse everything when Jackson already provides typed accessors. Conversely, do not use getValueAsXxx() to mask wrong token types when a strict contract is required.

## 17. Reading Values Using a Switch on JsonToken

When handling a field that can hold multiple scalar types, switching on the token makes the code clear:

~~~java
Object readScalar(JsonParser parser) throws IOException {
    JsonToken token = parser.currentToken();

    return switch (token) {
        case VALUE_STRING -> parser.getText();
        case VALUE_NUMBER_INT -> parser.getNumberValue();
        case VALUE_NUMBER_FLOAT -> parser.getDecimalValue();
        case VALUE_TRUE -> Boolean.TRUE;
        case VALUE_FALSE -> Boolean.FALSE;
        case VALUE_NULL -> null;
        default -> throw new IllegalArgumentException(
            "Expected a scalar value, got " + token
        );
    };
}
~~~

This method assumes the parser is positioned on a value token, not FIELD_NAME or an object/array start token. For JSON numbers, whether to fetch Number or BigDecimal depends on the application's precision policy.

If you want to support objects and arrays, handle START_OBJECT and START_ARRAY with a child parser helper or a tree/Databind mechanism; you cannot retrieve an entire structure using getText().

## 18. Reading Data by Structure and Skipping Unknown Fields

When streaming JSON, an application can choose to process only the fields it needs. Other fields are skipped:

~~~java
while (parser.nextToken() == JsonToken.FIELD_NAME) {
    String fieldName = parser.currentName();
    JsonToken valueToken = parser.nextToken();

    switch (fieldName) {
        case "id" -> {
            if (valueToken == JsonToken.VALUE_NUMBER_INT) {
                id = parser.getLongValue();
            } else {
                throw new IllegalArgumentException("id must be an integer");
            }
        }
        case "name" -> {
            if (valueToken == JsonToken.VALUE_STRING) {
                name = parser.getText();
            } else {
                throw new IllegalArgumentException("name must be a string");
            }
        }
        default -> parser.skipChildren();
    }
}
~~~

skipChildren() skips unknown fields even when their values are nested objects or arrays. This is useful when a consumer needs forward compatibility with JSON that adds new fields.

However, skipping unknown fields is a contract decision. For data requiring strict validation, the application can reject unknown fields instead of skipping them. The Streaming API lets you implement either policy.

## 19. Reading Tokens in a Root Array

The JSON root does not have to be an object. A document can start directly with an array:

~~~json
[
  {"id": 1, "name": "Mai"},
  {"id": 2, "name": "An"}
]
~~~

Reading pattern:

~~~java
if (parser.nextToken() != JsonToken.START_ARRAY) {
    throw new IllegalArgumentException("Expected array");
}

while (parser.nextToken() != JsonToken.END_ARRAY) {
    if (parser.currentToken() == null) {
        throw new IllegalArgumentException("Unexpected end of array");
    }

    if (parser.currentToken() == JsonToken.START_OBJECT) {
        User user = readUser(parser);
        process(user);
    } else {
        parser.skipChildren();
    }
}
~~~

readUser(parser) must read from START_OBJECT to the matching END_OBJECT. Upon return, the parser must be standing at the current user's END_OBJECT so the array loop can call nextToken() and move to the next element.

## 20. Reading Nested Objects with Dedicated Methods

Extracting child-object reading logic into separate methods keeps parser positioning clear:

~~~java
private User readUser(JsonParser parser) throws IOException {
    if (parser.currentToken() != JsonToken.START_OBJECT) {
        throw new IllegalArgumentException("Expected user object");
    }

    Long id = null;
    String name = null;

    JsonToken token;
    while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
        if (token == null) {
            throw new IllegalArgumentException("Unexpected end of user");
        }
        if (token != JsonToken.FIELD_NAME) {
            throw new IllegalArgumentException("Expected user field");
        }

        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        switch (fieldName) {
            case "id" -> {
                if (valueToken == JsonToken.VALUE_NUMBER_INT) {
                    id = parser.getLongValue();
                } else if (valueToken == JsonToken.VALUE_NULL) {
                    id = null;
                } else {
                    throw new IllegalArgumentException("Invalid id");
                }
            }
            case "name" -> {
                if (valueToken == JsonToken.VALUE_STRING) {
                    name = parser.getText();
                } else if (valueToken == JsonToken.VALUE_NULL) {
                    name = null;
                } else {
                    throw new IllegalArgumentException("Invalid name");
                }
            }
            default -> parser.skipChildren();
        }
    }

    return new User(id, name);
}
~~~

This method reads only a single object. It does not call nextToken() after END_OBJECT before returning. That is an essential parser-position contract when composing nested reading functions.

In a real project, you can create immutable or mutable DTOs depending on the design. The core point here is the explicit convention: the method receives the parser at START_OBJECT and returns when the parser is at the matching END_OBJECT.

## 21. Reading Numbers and Preserving Precision

Numeric tokens can be retrieved in multiple types. JSON example:

~~~json
{
  "quantity": 3,
  "amount": 125000.50,
  "largeId": 123456789012345678901234
}
~~~

It can be read as:

~~~java
if (valueToken == JsonToken.VALUE_NUMBER_INT) {
    BigInteger integer = parser.getBigIntegerValue();
}

if (valueToken == JsonToken.VALUE_NUMBER_FLOAT) {
    BigDecimal decimal = parser.getDecimalValue();
}
~~~

If data bounds are known, you can choose int or long. If very large integers must be preserved, use BigInteger. For money or exact decimals, use BigDecimal.

getText() can return the original numeric text, but parsing strings manually forces the application to handle formatting, overflow, and numeric errors itself. The parser's typed accessors make the target type explicit and report appropriate conversion errors.

## 22. Reading Null Values, Missing Fields, and Duplicate Fields

A streaming parser lets you distinguish:

- Field absent: the loop never encounters the corresponding FIELD_NAME.
- Field with null value: the parser emits VALUE_NULL.
- Field with empty value: the parser emits VALUE_STRING with empty string content, or START_ARRAY/END_ARRAY for an empty array.

Example:

~~~json
{
  "name": null,
  "tags": [],
  "note": ""
}
~~~

name is null; tags is an empty array; note is an empty string. They are not equivalent.

JSON can also contain duplicate field names:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

A streaming parser can emit both occurrences in input order. The application must decide the policy: reject duplicate names, use the first value, use the last value, or process each occurrence. If the contract requires unique field names, track seen names with a Set.

~~~java
Set<String> seen = new HashSet<>();

while (parser.nextToken() == JsonToken.FIELD_NAME) {
    String fieldName = parser.currentName();
    if (!seen.add(fieldName)) {
        throw new IllegalArgumentException(
            "Duplicate field: " + fieldName
        );
    }

    JsonToken valueToken = parser.nextToken();
    // Process value
}
~~~

Do not rely on an intermediate Map to detect duplicate fields because a Map typically retains only one value per key and can lose information about earlier occurrences.

## 23. Reading Tokens Without Holding Entire Contents in Memory

The main benefit of streaming is that the application can process data as the parser passes each token. For a large array, there is no need to create a List holding all elements:

~~~java
try (JsonParser parser = factory.createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IllegalArgumentException("Expected array");
    }

    while (parser.nextToken() != JsonToken.END_ARRAY) {
        if (parser.currentToken() == JsonToken.START_OBJECT) {
            User user = readUser(parser);
            process(user);
        } else {
            parser.skipChildren();
        }
    }
}
~~~

Here, each User is created, processed, and can be reclaimed before the parser reads the next element. Required memory depends on the element currently being processed and business state, rather than the entire array.

If process(user) stores all elements in a collection, the memory savings diminish. Streaming is most effective when processing sequentially, writing to a sink, or aggregating results incrementally.

## 24. Parser Position After Each Operation

A common streaming bug is not knowing which token the parser is positioned on after calling a read method.

| Operation | Parser Position After Operation |
|---|---|
| nextToken() | Next token |
| currentToken() | Does not move; returns current token |
| currentName() | Does not move; returns field name in current context |
| getText() | Does not move; gets current token content |
| getIntValue()/getDecimalValue() | Does not move; converts current token value |
| skipChildren() when at START_OBJECT/START_ARRAY | Positioned at matching END_OBJECT/END_ARRAY |
| nextFieldName() | Moves to next token; returns name if that token is FIELD_NAME |
| nextTextValue() | Moves to next token; returns text if that token is VALUE_STRING |

When writing helper methods, document the entry condition and exit position clearly. For example, readAddress receives the parser at START_OBJECT and returns when the parser is at END_OBJECT. That way, the caller knows exactly when to call nextToken() next.

## 25. Reading Large Text with getTextCharacters()

For a very large string value, getText() creates or returns a complete String. If you need to process character data directly to reduce allocations, JsonParser provides:

- getTextCharacters(): the character array containing the current token's content.
- getTextOffset(): the starting offset of the content within the array.
- getTextLength(): the length of valid content.

Example:

~~~java
if (parser.currentToken() == JsonToken.VALUE_STRING) {
    char[] buffer = parser.getTextCharacters();
    int offset = parser.getTextOffset();
    int length = parser.getTextLength();

    processCharacters(buffer, offset, length);
}
~~~

Do not assume the content always starts at index 0 or occupies the entire array. Only the slice starting at offset with length belongs to the current token.

The character array may be reused by the parser when advancing to the next token. Do not retain a reference to the buffer for long-term use after the parser moves. If you need to keep the data, copy the necessary characters or process them immediately while the buffer is still valid.

This optimization is worth using only when profiling shows large strings or String allocations are a bottleneck. For most regular data fields, getText() is readable and sufficiently efficient.

## 26. Reading Field Names and Values with JsonLocation

When JSON is structurally invalid or contains an invalid value, token locations help diagnose the error:

~~~java
JsonLocation tokenLocation = parser.getTokenLocation();
JsonLocation currentLocation = parser.getCurrentLocation();

System.out.println(tokenLocation.getLineNr());
System.out.println(tokenLocation.getColumnNr());
~~~

getTokenLocation() provides the start position of the current token; getCurrentLocation() provides the parser's current position in the input. Depending on the input source, JsonLocation can supply a byte offset or character offset along with line/column info.

Example when the age field is not a number:

~~~java
if (valueToken != JsonToken.VALUE_NUMBER_INT) {
    JsonLocation location = parser.getTokenLocation();
    throw new IllegalArgumentException(
        "age must be an integer at line "
            + location.getLineNr()
            + ", column "
            + location.getColumnNr()
    );
}
~~~

Location information is useful when reading large files or receiving complex payloads. For JSON syntax errors, Jackson typically throws JsonParseException containing location and parsing context.

## 27. Combining the Streaming Parser with Databind

You do not always need to map every field manually. You can use JsonParser to find the right position or handle a large outer structure, then hand a child object to ObjectMapper to read into a DTO.

Example:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(json)) {
    if (parser.nextToken() != JsonToken.START_OBJECT) {
        throw new IllegalArgumentException("Expected root object");
    }

    while (parser.nextToken() == JsonToken.FIELD_NAME) {
        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if ("payload".equals(fieldName)
                && valueToken == JsonToken.START_OBJECT) {
            User user = mapper.readValue(parser, User.class);
            process(user);
        } else {
            parser.skipChildren();
        }
    }
}
~~~

ObjectMapper reads the current object into a User and consumes that object's content. After reading completes, the parser stands at the closing token of the payload object; the outer loop continues from the next token. Maintain consistent parser-position conventions so fields after payload are not skipped.

This combination works well when the root contains multiple sections of data but only certain branches need DTOs. The streaming parser controls the high-level flow; Databind handles child object details.

## 28. Checking the Token Before Reading Values

Several utility methods help identify structure:

- isExpectedStartObjectToken(): checks whether the current token is START_OBJECT.
- isExpectedStartArrayToken(): checks whether the current token is START_ARRAY.
- currentToken().isScalarValue(): checks whether the current token is a scalar.
- currentToken().isNumeric(): checks whether the token is numeric.
- currentToken().isStructStart(): checks whether the token starts a structure.
- currentToken().isStructEnd(): checks whether the token ends a structure.

Example:

~~~java
JsonToken token = parser.currentToken();

if (token != null && token.isScalarValue()) {
    String scalarText = parser.getText();
} else if (token == JsonToken.START_OBJECT) {
    // Read child object
} else if (token == JsonToken.START_ARRAY) {
    // Read child array
}
~~~

These predicates make code more general, but when the contract requires a specific type such as Integer or Boolean, compare directly against VALUE_NUMBER_INT or VALUE_TRUE/VALUE_FALSE.

## 29. Reading a Complete JSON Document and Checking Trailing Content

A standard JSON document typically has a single root value. After finishing the root, you can call nextToken() one more time to confirm no trailing tokens remain:

~~~java
try (JsonParser parser = factory.createParser(json)) {
    JsonToken rootToken = parser.nextToken();
    if (rootToken == null) {
        throw new IllegalArgumentException("Empty JSON input");
    }

    // Read the root value according to its token type.
    readRoot(parser, rootToken);

    if (parser.nextToken() != null) {
        throw new IllegalArgumentException("Trailing JSON content");
    }
}
~~~

This is useful when an application writes its own streaming loop and wants to reject input containing an extra JSON value after the root. If the parser is used to read a sequence of consecutive JSON values under a custom protocol, the rules differ and the caller must manage each root.

## 30. Common Mistakes When Reading Names and Values

| Mistake | Cause | How to Fix |
|---|---|---|
| Losing field name | Calling nextToken() to reach value without saving FIELD_NAME | Save currentName() before advancing to value |
| Skipping value | Calling nextToken() again after already reaching value | Track current token and advance only when done processing |
| Calling getIntValue() on a string | Not inspecting JsonToken | Confirm VALUE_NUMBER_INT first |
| Confusing null with false or 0 | Using coercion APIs with default values | Check VALUE_NULL separately |
| Stopping parent object prematurely | Not managing nested END_OBJECT | Extract helpers and define clear start/end tokens |
| Skipping next field | skipChildren() already moved parser to child END | The next nextToken() reaches the following field |
| Losing unknown fields | Skipping unrecognized tokens without agreeing on contract | Choose an explicit ignore or reject policy |
| Wrong numeric type or overflow | Using an accessor with too small a range | Choose long, BigInteger, or BigDecimal appropriately |
| Unintended scalar coercion | Using getValueAsXxx() without checking token | Use typed accessors after confirming token |
| Using character buffer after parser moves | Parser reuses buffer | Process immediately or copy the data |

## 31. Comprehensive Example: Reading Field Names and Values by Token

The following example reads an order containing scalars, a nested object, and an array. It keeps only the required fields and skips unknown fields:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

import java.io.IOException;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

public class OrderStreamReader {

    private final JsonFactory factory = new JsonFactory();

    public OrderData read(String json) throws IOException {
        try (JsonParser parser = factory.createParser(json)) {
            if (parser.nextToken() != JsonToken.START_OBJECT) {
                throw new IllegalArgumentException("Expected order object");
            }

            Long orderId = null;
            String customerName = null;
            List<ItemData> items = new ArrayList<>();

            JsonToken token;
            while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
                if (token == null) {
                    throw new IllegalArgumentException("Unexpected end of order");
                }
                if (token != JsonToken.FIELD_NAME) {
                    throw new IllegalArgumentException("Expected order field");
                }

                String fieldName = parser.currentName();
                JsonToken valueToken = parser.nextToken();

                switch (fieldName) {
                    case "orderId" -> {
                        if (valueToken == JsonToken.VALUE_NUMBER_INT) {
                            orderId = parser.getLongValue();
                        } else if (valueToken != JsonToken.VALUE_NULL) {
                            throw new IllegalArgumentException("Invalid orderId");
                        }
                    }
                    case "customer" -> {
                        if (valueToken == JsonToken.START_OBJECT) {
                            customerName = readCustomerName(parser);
                        } else if (valueToken != JsonToken.VALUE_NULL) {
                            throw new IllegalArgumentException("Invalid customer");
                        }
                    }
                    case "items" -> {
                        if (valueToken == JsonToken.START_ARRAY) {
                            items = readItems(parser);
                        } else if (valueToken != JsonToken.VALUE_NULL) {
                            throw new IllegalArgumentException("Invalid items");
                        }
                    }
                    default -> parser.skipChildren();
                }
            }

            if (parser.nextToken() != null) {
                throw new IllegalArgumentException("Trailing JSON content");
            }

            return new OrderData(orderId, customerName, items);
        }
    }

    private String readCustomerName(JsonParser parser) throws IOException {
        String name = null;

        JsonToken token;
        while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
            if (token == null) {
                throw new IllegalArgumentException("Unexpected end of customer");
            }
            if (token != JsonToken.FIELD_NAME) {
                throw new IllegalArgumentException("Expected customer field");
            }

            String fieldName = parser.currentName();
            JsonToken valueToken = parser.nextToken();

            if ("name".equals(fieldName)) {
                if (valueToken == JsonToken.VALUE_STRING) {
                    name = parser.getText();
                } else if (valueToken != JsonToken.VALUE_NULL) {
                    throw new IllegalArgumentException("Invalid customer name");
                }
            } else {
                parser.skipChildren();
            }
        }

        return name;
    }

    private List<ItemData> readItems(JsonParser parser) throws IOException {
        List<ItemData> items = new ArrayList<>();

        JsonToken token;
        while ((token = parser.nextToken()) != JsonToken.END_ARRAY) {
            if (token == null) {
                throw new IllegalArgumentException("Unexpected end of items");
            }

            if (token == JsonToken.START_OBJECT) {
                items.add(readItem(parser));
            } else if (token == JsonToken.VALUE_NULL) {
                // Example policy: skip null elements.
            } else {
                throw new IllegalArgumentException("Item must be an object");
            }
        }

        return items;
    }

    private ItemData readItem(JsonParser parser) throws IOException {
        String sku = null;
        Integer quantity = null;
        BigDecimal price = null;

        JsonToken token;
        while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
            if (token == null) {
                throw new IllegalArgumentException("Unexpected end of item");
            }
            if (token != JsonToken.FIELD_NAME) {
                throw new IllegalArgumentException("Expected item field");
            }

            String fieldName = parser.currentName();
            JsonToken valueToken = parser.nextToken();

            switch (fieldName) {
                case "sku" -> {
                    if (valueToken == JsonToken.VALUE_STRING) {
                        sku = parser.getText();
                    } else if (valueToken != JsonToken.VALUE_NULL) {
                        throw new IllegalArgumentException("Invalid sku");
                    }
                }
                case "quantity" -> {
                    if (valueToken == JsonToken.VALUE_NUMBER_INT) {
                        quantity = parser.getIntValue();
                    } else if (valueToken != JsonToken.VALUE_NULL) {
                        throw new IllegalArgumentException("Invalid quantity");
                    }
                }
                case "price" -> {
                    if (valueToken == JsonToken.VALUE_NUMBER_INT
                            || valueToken == JsonToken.VALUE_NUMBER_FLOAT) {
                        price = parser.getDecimalValue();
                    } else if (valueToken != JsonToken.VALUE_NULL) {
                        throw new IllegalArgumentException("Invalid price");
                    }
                }
                default -> parser.skipChildren();
            }
        }

        return new ItemData(sku, quantity, price);
    }

    public record OrderData(
        Long orderId,
        String customerName,
        List<ItemData> items
    ) {}

    public record ItemData(
        String sku,
        Integer quantity,
        BigDecimal price
    ) {}
}
~~~

Illustrative JSON input:

~~~json
{
  "orderId": 501,
  "customer": {
    "name": "Mai",
    "country": "VN"
  },
  "items": [
    {
      "sku": "P01",
      "quantity": 2,
      "price": 125000.50
    },
    {
      "sku": "P02",
      "quantity": 1,
      "price": 45000
    }
  ],
  "trace": {
    "source": "mobile"
  }
}
~~~

The example demonstrates the key points:

1. FIELD_NAME is read separately before the value token.
2. Scalars are retrieved using accessors suited to the token type.
3. The customer object is read in a dedicated method.
4. The items array is iterated element by element.
5. Each item object is read up to its matching END_OBJECT.
6. The unneeded trace field is skipped with skipChildren().
7. The price value uses BigDecimal to preserve decimal precision.
8. The parser is closed with try-with-resources.

## 32. When to Use Streaming Tokens Instead of DTO or JsonNode?

| Reading Approach | Best Suited When | Characteristics |
|---|---|---|
| ObjectMapper into DTO | Structure is stable and full Java objects are needed | Minimal manual code, easy to use in business logic |
| JsonNode tree model | Need flexible structural inspection or modification | Keeps the entire tree in memory |
| JsonParser streaming | Data is large or only partial info is needed | Processes token by token, exact flow control |

Streaming requires more careful management of parser position and token types. In return, the application can skip unneeded branches, process large arrays sequentially, and avoid building an entire JSON tree.

If you just need to map a typical API request into a DTO, Databind is usually much shorter. If you need to read large logs, multi-record JSON files, or payloads with many unnecessary branches, streaming may be a better fit.

## 33. Practical Principles

- Always distinguish FIELD_NAME from the field's value token.
- Save the field name before calling nextToken() to read the value.
- Check JsonToken before calling getIntValue(), getText(), or getBooleanValue() when the contract requires strict types.
- Use BigDecimal for decimals requiring precision.
- Distinguish VALUE_NULL, empty strings, and missing fields.
- For nested objects/arrays, manage matching START and END tokens properly.
- Use skipChildren() to skip branches that do not need processing.
- Use coercion methods like getValueAsString() only when scalar conversion is intentionally accepted.
- Clearly define the parser's position before and after every helper method.
- Use getTextCharacters() only when optimization is needed, and process the buffer before the parser advances.
- Check for trailing tokens after the root if the protocol requires exactly one JSON document.

Reading field names and values by token type is the foundation of Jackson streaming. Once you understand the sequence of FIELD_NAME followed by a value token, your application can read scalars accurately, descend into objects and arrays, skip unnecessary data, and process large JSON without loading the entire structure into memory.
