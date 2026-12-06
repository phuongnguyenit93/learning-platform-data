# The Token Model of JsonParser

In the Jackson Streaming API, `JsonParser` reads JSON step by step and provides the program with a sequence of **tokens**. Each time `nextToken()` is called, the parser advances to the next token in the document. The program can inspect the token type, read the current property name or value, and then decide whether to continue reading, process part of the data, or skip an entire branch.

The token model is the foundation of streaming JSON reading. Instead of building an entire `JsonNode` tree or object graph in memory, the parser lets you process JSON structures sequentially. This approach is useful when reading large files, processing records one by one, or needing exact control over order and data types.

## 1. JsonParser and the Pull Parsing Model

`JsonParser` belongs to Jackson Core. It is a **pull parser**: the program actively requests the next token via `nextToken()`. The parser does not invoke application callbacks for each token; the application controls the reading progress.

Basic flow:

```text
JSON input
    │
    ▼
JsonFactory.createParser(...)
    │
    ▼
JsonParser
    │
    ├── nextToken() ──> current token
    │                      │
    │                      ├── inspect token type
    │                      ├── read field name / value
    │                      ├── process data
    │                      └── skipChildren() if skipping a branch
    │
    └── nextToken() == null ──> end of document
```

The parser reads the input and maintains state at the current token. The application does not need to locate braces, commas, or colons in the JSON text itself; Jackson Core parses the syntax and emits structured tokens.

`JsonParser` is not a JSON tree. It does not hold every node in memory for random access. Typically, once the parser moves past a token, if the application wants to reprocess that data, it must store the needed values itself or re-read the input source.

## 2. What Is a Token?

A **token** is a structural or value unit detected by the parser while reading JSON. A token has a specific type, such as object start, field name, string value, or array end.

Given the JSON:

```json
{
  "name": "An",
  "age": 21,
  "active": true,
  "roles": ["ADMIN", "USER"]
}
```

The parser sequentially emits the main tokens:

| Order | JsonToken | Content or Meaning |
| ---: | --- | --- |
| 1 | `START_OBJECT` | Start of the root object |
| 2 | `FIELD_NAME` | Field name `name` |
| 3 | `VALUE_STRING` | Value `An` |
| 4 | `FIELD_NAME` | Field name `age` |
| 5 | `VALUE_NUMBER_INT` | Integer value `21` |
| 6 | `FIELD_NAME` | Field name `active` |
| 7 | `VALUE_TRUE` | Boolean `true` |
| 8 | `FIELD_NAME` | Field name `roles` |
| 9 | `START_ARRAY` | Start of the array |
| 10 | `VALUE_STRING` | Element `ADMIN` |
| 11 | `VALUE_STRING` | Element `USER` |
| 12 | `END_ARRAY` | End of the array |
| 13 | `END_OBJECT` | End of the root object |

The parser does not emit separate tokens for commas, colons, quotation marks, or whitespace. These syntactic characters are handled by the parser to determine structure and value boundaries.

A field name and the field's value are two separate tokens. When reading an object, the application usually receives `FIELD_NAME` first, then calls `nextToken()` again to reach the token representing the value.

## 3. Common JsonToken Groups

`JsonToken` is an enum describing the current token type. The tokens to recognize when reading standard JSON include:

| Token | Meaning | JSON Example |
| --- | --- | --- |
| `START_OBJECT` | Start of an object | `{` |
| `END_OBJECT` | End of an object | `}` |
| `START_ARRAY` | Start of an array | `[` |
| `END_ARRAY` | End of an array | `]` |
| `FIELD_NAME` | Property name in an object | `"username"` |
| `VALUE_STRING` | String value | `"An"` |
| `VALUE_NUMBER_INT` | Integer number value | `42` |
| `VALUE_NUMBER_FLOAT` | Number value with decimal part or exponent | `12.5`, `1e3` |
| `VALUE_TRUE` | Boolean true | `true` |
| `VALUE_FALSE` | Boolean false | `false` |
| `VALUE_NULL` | Null value | `null` |
| `VALUE_EMBEDDED_OBJECT` | Embedded value that is not a standard textual JSON token | May be encountered when a parser handles binary/extended representations |

With standard textual JSON, most applications handle object, array, field name, and scalar tokens. `VALUE_EMBEDDED_OBJECT` is generally only relevant when using a parser or data format that supports embedded values.

Some asynchronous parsers may have a `NOT_AVAILABLE` state when there is not yet enough input data to form the next token. With synchronous parsers reading from a standard String, File, Reader, or InputStream, applications typically loop until `nextToken()` returns `null`.

## 4. Token Reading Lifecycle

Basic pattern:

```java
JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(json)) {
    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        System.out.println(token);
    }
}
```

Key points to remember:

1. `createParser` creates a parser for the data source.
2. Before the first `nextToken()` call, the parser is not yet positioned on a document token.
3. On each `nextToken()` call, the parser advances to the next token and returns that token type.
4. `currentToken()` reports the current token.
5. Once an entire JSON document has been read, `nextToken()` returns `null`.
6. Close the parser when finished; try-with-resources helps ensure resources are released.

A JSON document can be read from multiple source types:

```java
try (JsonParser parser = factory.createParser(jsonString)) {
    // Read from String
}

try (JsonParser parser = factory.createParser(jsonBytes)) {
    // Read from byte[]
}

try (JsonParser parser = factory.createParser(inputStream)) {
    // Read from InputStream
}

try (JsonParser parser = factory.createParser(file)) {
    // Read from File
}
```

Specific overloads depend on the input source type. When a parser is created from a stream or reader, manage the data source lifecycle explicitly and close resources according to ownership. By default, Jackson typically closes the source when the parser closes if the auto-close source feature is enabled; if the application needs to keep the stream open, configure the source-closing policy explicitly.

## 5. Reading the Current Token

After calling `nextToken()`, the parser stands at the token just returned. The value-reading methods depend on the current token.

### 5.1. Reading a Field Name

When the token is `FIELD_NAME`, use `currentName()` to retrieve the property name:

```java
try (JsonParser parser = factory.createParser(json)) {
    while (parser.nextToken() != null) {
        if (parser.currentToken() == JsonToken.FIELD_NAME) {
            String fieldName = parser.currentName();
            System.out.println(fieldName);
        }
    }
}
```

A field name is not a regular string value in the token stream. It is represented by `FIELD_NAME`. You can use `getText()` on a field name token to get the name, but `currentName()` clearly expresses the intent of accessing the current property name.

### 5.2. Reading a String Value

When the token is `VALUE_STRING`:

```java
if (parser.currentToken() == JsonToken.VALUE_STRING) {
    String value = parser.getText();
}
```

`getText()` returns the textual content of the current token. For a JSON string, the parser has already processed escape sequences according to JSON syntax, so the application receives the unescaped string value.

JSON example:

```json
{"message": "Line 1\nLine 2"}
```

The value returned by `getText()` contains the actual newline character corresponding to the `\n` escape in the JSON.

### 5.3. Reading Numbers

For an integer token, you can use:

```java
if (parser.currentToken() == JsonToken.VALUE_NUMBER_INT) {
    long value = parser.getLongValue();
}
```

For a decimal number:

```java
if (parser.currentToken() == JsonToken.VALUE_NUMBER_FLOAT) {
    BigDecimal value = parser.getDecimalValue();
}
```

Commonly used numeric methods:

| Method | Result |
| --- | --- |
| `getIntValue()` | Reads the integer value as an int |
| `getLongValue()` | Reads the integer value as a long |
| `getBigIntegerValue()` | Reads a large integer as a BigInteger |
| `getFloatValue()` | Reads the numeric value as a float |
| `getDoubleValue()` | Reads the numeric value as a double |
| `getDecimalValue()` | Reads the decimal value as a BigDecimal |
| `getNumberValue()` | Gets a Number representation suited to the token and parser |

Only call the appropriate accessor after confirming the token is numeric. `getIntValue()` or `getLongValue()` may throw an error if the token is not a number or if the value is outside the target type's range.

If decimal precision must be preserved, use `getDecimalValue()` or an appropriate numeric type. Do not read monetary values through a double and then convert to BigDecimal, as precision may already be lost.

### 5.4. Reading Booleans and Null

Booleans are distinguished by token:

```java
switch (parser.currentToken()) {
    case VALUE_TRUE -> {
        boolean value = true;
    }
    case VALUE_FALSE -> {
        boolean value = false;
    }
    case VALUE_NULL -> {
        // JSON null
    }
    default -> {
        // Token does not belong to the boolean/null group.
    }
}
```

`VALUE_TRUE` and `VALUE_FALSE` already indicate the boolean value. For `VALUE_NULL`, there is no scalar content to fetch with `getText()` as a substitute for null.

## 6. Example: Printing the Entire Token Sequence

The following example prints each token type and its associated value:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

public class TokenTraceExample {

    public static void main(String[] args) throws Exception {
        String json = """
            {
              "name": "An",
              "age": 21,
              "active": true,
              "roles": ["ADMIN", "USER"]
            }
            """;

        JsonFactory factory = new JsonFactory();

        try (JsonParser parser = factory.createParser(json)) {
            JsonToken token;

            while ((token = parser.nextToken()) != null) {
                System.out.print(token);

                if (token == JsonToken.FIELD_NAME
                        || token == JsonToken.VALUE_STRING
                        || token == JsonToken.VALUE_NUMBER_INT) {
                    System.out.print(" -> " + parser.getText());
                }

                System.out.println();
            }
        }
    }
}
```

The output looks like:

```text
START_OBJECT
FIELD_NAME -> name
VALUE_STRING -> An
FIELD_NAME -> age
VALUE_NUMBER_INT -> 21
FIELD_NAME -> active
VALUE_TRUE
FIELD_NAME -> roles
START_ARRAY
VALUE_STRING -> ADMIN
VALUE_STRING -> USER
END_ARRAY
END_OBJECT
```

The example shows that the parser provides structure in the order it appears in JSON. When encountering an array, the parser emits a start token, the elements, and then an end token. The application can use these tokens to process data sequentially.

## 7. Understanding Parser State When Reading an Object

When the parser reads an object, the token sequence follows a predictable pattern:

```text
START_OBJECT
  FIELD_NAME
  VALUE or START_OBJECT or START_ARRAY
  FIELD_NAME
  VALUE or START_OBJECT or START_ARRAY
END_OBJECT
```

For each `FIELD_NAME`, the next token begins that property's value. The value can be a scalar, a nested object, or an array.

Example:

```json
{
  "id": 10,
  "address": {
    "city": "Da Nang"
  }
}
```

Key tokens:

```text
START_OBJECT
FIELD_NAME(id)
VALUE_NUMBER_INT(10)
FIELD_NAME(address)
START_OBJECT
FIELD_NAME(city)
VALUE_STRING(Da Nang)
END_OBJECT
END_OBJECT
```

A nested object creates its own pair of start/end tokens. Once the parser finishes reading the child object, the next token belongs to the parent level.

### 7.1. Reading an Object by Field Name

Example of reading a simple DTO using tokens:

```java
public record UserSummary(long id, String name) {}

static UserSummary readUser(JsonParser parser) throws IOException {
    if (parser.currentToken() != JsonToken.START_OBJECT) {
        throw new IOException("Expected a JSON object");
    }

    Long id = null;
    String name = null;

    JsonToken token;
    while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
        if (token == null) {
            throw new IOException("Unexpected end of input");
        }

        if (token != JsonToken.FIELD_NAME) {
            throw new IOException("Expected a field name");
        }

        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if (valueToken == null) {
            throw new IOException("Missing value for " + fieldName);
        }

        switch (fieldName) {
            case "id" -> {
                if (valueToken != JsonToken.VALUE_NUMBER_INT) {
                    throw new IOException("id must be an integer");
                }
                id = parser.getLongValue();
            }
            case "name" -> {
                if (valueToken != JsonToken.VALUE_STRING) {
                    throw new IOException("name must be a string");
                }
                name = parser.getText();
            }
            default -> parser.skipChildren();
        }
    }

    if (id == null || name == null) {
        throw new IOException("Required user fields are missing");
    }

    return new UserSummary(id, name);
}
```

The method above assumes the parser is already positioned at the user's `START_OBJECT`. It reads each field, validates the value token, and then creates the record once the required data is collected.

This is a manual processing example. If the object structure is stable and token-level control is not needed, `ObjectMapper.readValue` into a DTO is usually more concise and requires less code.

## 8. Reading Arrays and Nested Elements

An array has the token sequence:

```text
START_ARRAY
  VALUE or START_OBJECT or START_ARRAY
  VALUE or START_OBJECT or START_ARRAY
END_ARRAY
```

JSON example:

```json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Binh"}
]
```

The parser emits `START_ARRAY`, each child object with its `START_OBJECT`/`END_OBJECT` pair, and then `END_ARRAY`.

You can read and process each element immediately without holding the entire list in memory:

```java
try (JsonParser parser = factory.createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IOException("Expected a JSON array");
    }

    while (parser.nextToken() != JsonToken.END_ARRAY) {
        if (parser.currentToken() != JsonToken.START_OBJECT) {
            throw new IOException("Expected an object item");
        }

        UserSummary user = readUser(parser);
        processUser(user);
    }
}
```

In this example, `readUser` ends with the parser at `END_OBJECT` of the current element. The outer loop continues by calling `nextToken()` to move to the next element or `END_ARRAY`.

For files containing millions of elements, processing element by element like this can significantly reduce memory compared to deserializing the whole array into a `List<UserSummary>`. The application still needs to watch the memory consumed by `processUser`.

## 9. Skipping a Child Object or Array with skipChildren

When the parser is at `START_OBJECT` or `START_ARRAY`, the `skipChildren()` method can jump over the entire child structure up to its matching closing token.

Example:

```json
{
  "id": 10,
  "debug": {
    "request": {
      "headers": ["A", "B"],
      "payload": {"raw": true}
    }
  },
  "name": "An"
}
```

If the application does not need the `debug` property, there is no need to iterate through every token inside it manually:

```java
while (parser.nextToken() != JsonToken.END_OBJECT) {
    String fieldName = parser.currentName();
    JsonToken valueToken = parser.nextToken();

    if ("id".equals(fieldName)) {
        long id = parser.getLongValue();
    } else if ("name".equals(fieldName)) {
        String name = parser.getText();
    } else {
        parser.skipChildren();
    }
}
```

When the value token is an object or array, `skipChildren()` advances the parser to the closing token of that branch. The outer loop then calls `nextToken()` to continue at the next property of the parent object.

If the current token is a scalar, `skipChildren()` has no child branch to skip. However, when clearer code is desired, you can call this method only when the token is `START_OBJECT` or `START_ARRAY`.

This is an important technique for handling large schemas where only a few fields matter.

## 10. Selectively Reading a Nested Structure

Suppose we have the payload:

```json
{
  "eventId": "evt-100",
  "type": "USER_CREATED",
  "payload": {
    "user": {
      "id": 42,
      "name": "An"
    },
    "debug": {
      "rawHeaders": ["x-a", "x-b"]
    }
  },
  "metadata": {
    "source": "identity-service"
  }
}
```

The application only needs `eventId` and `payload.user`, and ignores `debug` and metadata. You can read sequentially, call helpers for each child object, and use `skipChildren()` for unneeded branches.

An important rule: an object-reading helper should have a clear contract regarding the parser's position on entry and exit. For example:

- When the helper is called, the parser is at `START_OBJECT`.
- When the helper finishes, the parser is at the matching `END_OBJECT`.
- The helper does not read past into the parent object's next token.

This convention lets you compose nested parser functions without dropping tokens or double-processing a field.

When a structure has many branches and complex rules, consider splitting it into methods such as `readEnvelope`, `readPayload`, and `readUser`. Each method handles exactly one structural level and clearly specifies the parser's start/end position.

## 11. Reading Values and Source Positions with JsonLocation

The parser can provide token locations to aid error reporting and debugging:

- `getTokenLocation()`: the starting location of the current token.
- `currentLocation()`: the parser's current location after reading the token.
- `getParsingContext()`: information about the current structural context, such as which object/array the parser is in.

Example:

```java
JsonToken token = parser.nextToken();

JsonLocation tokenLocation = parser.getTokenLocation();
JsonLocation currentLocation = parser.currentLocation();

System.out.println("Token: " + token);
System.out.println("Starts at: " + tokenLocation);
System.out.println("Current at: " + currentLocation);
```

Location information typically includes offset and line/column depending on the source type. It is useful when a JSON file is large and the parser reports an error at a specific position.

Do not assume every source has identical line/column numbers. With a byte stream, encoding and buffering can affect how locations are reported. Use location information for relative positioning and combine it with exception messages.

## 12. Token Text, Parsed Values, and Coercion

`getText()` returns the textual form of the current token. For numbers, it generally represents the numeric text in the input. Accessors such as `getLongValue()` or `getDecimalValue()` return the value already converted by the parser into a numeric type.

Example:

```json
{"amount": 1250.75}
```

You can read it as:

```java
if (parser.currentToken() == JsonToken.VALUE_NUMBER_FLOAT) {
    String rawNumberText = parser.getText();
    BigDecimal amount = parser.getDecimalValue();
}
```

The differences:

- `getText()` is useful when you need the textual form of the token.
- `getNumberValue()` returns a Number.
- `getDecimalValue()` is useful when exact decimal numbers are required.
- `getLongValue()` is suitable for integers within the `long` range.

Do not use numeric accessors to read a string token and expect the parser to perform all coercions automatically like Databind. At the streaming layer, check the token type and decide the conversion explicitly. If the application wants to accept numeric strings, it can read `getText()` and parse using the appropriate Java API while handling format errors.

## 13. Commonly Used Utility Methods

Besides `nextToken()` and `getText()`, `JsonParser` provides several helper methods:

| Method | Purpose |
| --- | --- |
| `currentToken()` | Gets the current token type |
| `nextToken()` | Advances to the next token |
| `currentName()` | Gets the current field name if present |
| `getText()` | Gets the textual content of the token |
| `getValueAsString()` | Gets the value as a String using utility conversion rules |
| `getValueAsInt()` | Gets the value as an int using API coercion/default rules |
| `getValueAsBoolean()` | Gets the value as a boolean |
| `getNumberValue()` | Gets the Number value |
| `getDecimalValue()` | Gets a BigDecimal from a numeric token |
| `getTokenLocation()` | Gets the starting location of the token |
| `currentLocation()` | Gets the current parser location |
| `getParsingContext()` | Gets the current object/array context |
| `skipChildren()` | Skips the current child object/array |
| `nextFieldName()` | Utility to quickly read the next field name in certain loops |
| `nextTextValue()` | Utility to advance to the next token and get text if it is a string |

The `getValueAs...` methods may apply utility conversion rules and defaults. When strict validation is needed, check `currentToken()` first and then call a specific accessor rather than accepting any input type.

### 13.1. nextFieldName and nextTextValue

In an optimized loop for a known structure, you can use utility methods:

```java
if (parser.nextToken() == JsonToken.START_OBJECT) {
    while (parser.nextToken() != JsonToken.END_OBJECT) {
        String fieldName = parser.currentName();

        if (parser.nextToken() == JsonToken.VALUE_STRING) {
            String value = parser.getText();
        } else {
            parser.skipChildren();
        }
    }
}
```

`nextFieldName()` can help compare field names without allocating a separate String in certain reading patterns. `nextTextValue()` advances to the next token and returns the text when that token is a string. These are optimization and shorthand utilities; when first learning, an explicit `nextToken()` loop is usually easier to understand.

## 14. Checking the JSON Root and First Token

Not every document starts with an object. A JSON root can be an object, an array, or a scalar. Check the first token before processing:

```java
try (JsonParser parser = factory.createParser(json)) {
    JsonToken rootToken = parser.nextToken();

    if (rootToken == null) {
        throw new IOException("Empty JSON input");
    }

    switch (rootToken) {
        case START_OBJECT -> readRootObject(parser);
        case START_ARRAY -> readRootArray(parser);
        case VALUE_STRING -> readRootString(parser.getText());
        case VALUE_NUMBER_INT -> readRootNumber(parser.getLongValue());
        case VALUE_NUMBER_FLOAT -> readRootDecimal(parser.getDecimalValue());
        case VALUE_TRUE -> readRootBoolean(true);
        case VALUE_FALSE -> readRootBoolean(false);
        case VALUE_NULL -> handleNullRoot();
        default -> throw new IOException("Unsupported root token: " + rootToken);
    }
}
```

After the helper finishes processing the object or array, the parser must be right at the root's closing token. If the contract requires only a single JSON value, you can call `nextToken()` one more time to verify that no trailing data tokens remain. In Databind, there is the `FAIL_ON_TRAILING_TOKENS` feature; when using Core directly, the application checks the remainder itself.

Do not assume the root is always `START_OBJECT` if the data source can return an array or scalar.

## 15. Parser and JsonGenerator

`JsonParser` is the token-reading API. The corresponding token-writing API is `JsonGenerator`.

| API | Role |
| --- | --- |
| `JsonParser` | Reads JSON and emits tokens in order |
| `JsonGenerator` | Emits tokens to write JSON |
| `JsonFactory` | Creates parsers and generators |

Generator example:

```java
JsonFactory factory = new JsonFactory();

try (JsonGenerator generator = factory.createGenerator(outputStream)) {
    generator.writeStartObject();
    generator.writeNumberField("id", 42);
    generator.writeStringField("name", "An");
    generator.writeBooleanField("active", true);
    generator.writeEndObject();
}
```

The result is a JSON object written to the output stream. The generator lets the application control field order and values without building a DTO or concatenating JSON strings manually.

In a streaming pipeline, the application can read tokens from a parser, filter or transform them, and write corresponding tokens to a generator. This approach can process large data without creating an entire tree or object graph.

## 16. Streaming API vs. Data Binding

Both the streaming API and databind have their own use cases:

| Criterion | Streaming with JsonParser | Data Binding with ObjectMapper |
| --- | --- | --- |
| Unit of processing | Token | Java object/collection/value |
| Control | Very granular | High at the data-type level |
| Code required | More code, manual state management | Usually less code |
| Memory | Can process sequentially, keeping minimal data | Typically builds an object graph for the bound part |
| Best suited for | Large files, selective fields, sequential record processing | Stable DTOs, requests/responses, known structures |
| Risk | Easy to make mistakes managing tokens/nesting | Requires appropriate type models and configuration |

Simply using an `InputStream` does not mean you are using token streaming. For example, `mapper.readValue(inputStream, List.class)` still deserializes into an in-memory collection. To process tokens sequentially, the application must work directly with `JsonParser` or an iterator API with appropriate streaming behavior.

You can combine both layers: use the parser to locate a child object in a large file, then use `ObjectMapper` to bind that object part into a DTO if needed. Choose the boundary so that you both control memory and keep the code easy to understand.

## 17. Common Mistakes When Reading Tokens

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| `nextToken()` returns null immediately | Empty input or parser is already at the end of the document | Check the source and parser position |
| Mistaking field name for value | Forgetting that `FIELD_NAME` and value are two separate tokens | Call `nextToken()` after field name |
| Calling `getLongValue()` on a string token | Not checking the token type beforehand | Check `VALUE_NUMBER_INT` or parse text explicitly |
| Accidentally skipping the next field | Helper reads past its assigned structure | Clearly define entry/exit tokens for each helper |
| Array loop terminates incorrectly | Not handling `END_ARRAY` or `END_OBJECT` at the right level | Track matching start/end pairs |
| Reading nested object causes desynchronization | Not consuming the child object's closing token | Have the helper finish right at the child's END_OBJECT |
| Unneeded data is still traversed | Iterating manually over every child token | Use `skipChildren()` for unneeded branches |
| Parser throws syntax error | Invalid JSON or unsuitable parser feature | Inspect the exception and location |
| Large file still uses lots of memory | Application accumulates all results in a List/Map | Process each record and release references after use |
| Parser or stream is not closed | Not managing resources | Use try-with-resources and define source ownership |

A helpful rule is to write helpers following a token contract. For instance, `readUser(parser)` accepts the parser at `START_OBJECT` and returns when the parser is at the matching `END_OBJECT`. This convention makes nested code easier to control.

## 18. Comprehensive Practice Exercise

Create a JSON array containing multiple users:

```json
[
  {
    "id": 1,
    "name": "An",
    "active": true,
    "roles": ["ADMIN", "EDITOR"],
    "debug": {"trace": "a-1"}
  },
  {
    "id": 2,
    "name": "Binh",
    "active": false,
    "roles": ["READER"],
    "debug": {"trace": "b-2"}
  }
]
```

Tasks:

1. Create a `JsonFactory` and `JsonParser` from the JSON string.
2. Print all tokens using `nextToken()`.
3. Record the order of `START_ARRAY`, `START_OBJECT`, `FIELD_NAME`, values, and closing tokens.
4. Read `id`, `name`, and `active` individually for each user.
5. Iterate through the `roles` array and extract each string.
6. Use `skipChildren()` to skip the `debug` object.
7. Extract a `readUser` helper and clearly specify the parser's entry/exit position.
8. Log the token location when encountering a value of the wrong type.
9. Test malformed input and observe the exception.
10. Test a root object, root scalar, and empty input to verify root token logic.
11. Write the results back out through `JsonGenerator` to an OutputStream.
12. Compare with reading the entire array into `List<UserDto>` using `ObjectMapper`.

The exercise is complete when you can predict the token sequence from JSON, read each structural level accurately, and process one element without building the entire list in memory.

## 19. Key Principles to Remember

- `JsonParser` is Jackson Core's pull parser: the application calls `nextToken()` to request the next token.
- Tokens describe structure such as objects/arrays, field names, and scalar values.
- `FIELD_NAME` and value are two separate tokens inside an object.
- `START_OBJECT`/`END_OBJECT` and `START_ARRAY`/`END_ARRAY` define nested structural boundaries.
- `currentToken()` reports the current token; `nextToken()` advances the parser and returns null at the end of a synchronous document.
- Use the accessor matching the token; check the type before reading numbers or strings.
- `skipChildren()` lets you skip an entire child object/array when it does not need processing.
- `getTokenLocation()` and `currentLocation()` assist in locating errors.
- `JsonParser` reads tokens; `JsonGenerator` writes tokens; both are created from `JsonFactory`.
- Token streaming can save memory, but the application must manage state and avoid accumulating all results.
- `ObjectMapper.readValue(InputStream, List.class)` is still data binding; only using `JsonParser` directly allows custom token-by-token processing.

When working with the token model, always identify which token the parser is currently on, which structural level the next token belongs to, and where a helper must stop. Mastering that state is the foundation for reading nested JSON accurately and building controllable streaming pipelines.
