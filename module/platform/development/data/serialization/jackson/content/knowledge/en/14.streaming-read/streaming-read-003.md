# Traversing Tokens and Inspecting Position in JSON Structure

Jackson Core provides a streaming API to read JSON sequentially token by token. Instead of building the entire document into Java objects or a `JsonNode` tree, an application can read the current token, inspect which object or array it belongs to, determine the field name and position in the document, and then decide whether to read further, skip a branch, or map part of the data.

This capability is useful when processing large files, message streams, logs, nested data, or when reporting errors with exact locations. To use the streaming parser effectively, you need to understand `JsonParser`, `JsonToken`, moving via `nextToken()`, inspecting the parsing context, and retrieving a token's line/column.

## 1. How the Streaming Parser Works with Tokens

JSON is a structure consisting of objects, arrays, and scalar values. Jackson Core reads this structure as a sequence of tokens.

JSON example:

```json
{
  "id": 42,
  "name": "An",
  "active": true,
  "roles": ["ADMIN", "USER"],
  "address": {
    "city": "Hanoi"
  }
}
```

A corresponding token stream looks like:

```text
START_OBJECT
FIELD_NAME("id")
VALUE_NUMBER_INT(42)
FIELD_NAME("name")
VALUE_STRING("An")
FIELD_NAME("active")
VALUE_TRUE
FIELD_NAME("roles")
START_ARRAY
  VALUE_STRING("ADMIN")
  VALUE_STRING("USER")
END_ARRAY
FIELD_NAME("address")
START_OBJECT
  FIELD_NAME("city")
  VALUE_STRING("Hanoi")
END_OBJECT
END_OBJECT
```

The parser does not need to create a `User` object or `JsonNode` immediately. It tells the application what the next token is, and the application can process it on the spot.

### 1.1. Common JsonToken Groups

| Token | Meaning |
|---|---|
| `START_OBJECT` | Start of a JSON object `{` |
| `END_OBJECT` | End of a JSON object `}` |
| `START_ARRAY` | Start of a JSON array `[` |
| `END_ARRAY` | End of a JSON array `]` |
| `FIELD_NAME` | Name of a property in an object |
| `VALUE_STRING` | String value |
| `VALUE_NUMBER_INT` | Integer number value |
| `VALUE_NUMBER_FLOAT` | Decimal number value |
| `VALUE_TRUE` / `VALUE_FALSE` | Boolean value |
| `VALUE_NULL` | Null value |

Besides the tokens above, the parser can also detect invalid tokens or end of input. `nextToken()` returns `null` when no more tokens remain in the source.

## 2. Creating a JsonParser

In Jackson 2.x, `JsonFactory` is the component that creates parsers and generators. You can obtain the factory from an `ObjectMapper` or create one separately.

```java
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
```

If the application already has a mapper:

```java
JsonParser parser = mapper.getFactory().createParser(inputStream);
```

Use try-with-resources to close the parser and any underlying resource owned by the code. For a parser created from a file or InputStream, closing the parser usually also closes the underlying source under the default auto-close configuration. If the source is managed by another layer and needs to remain usable, align on ownership or configure auto-close appropriately.

The `createParser` overloads accept String, byte array, File, InputStream, Reader, and several other sources. Choose the appropriate source to avoid creating unnecessary copies of the data.

## 3. Traversing Tokens with nextToken()

`nextToken()` moves the parser to the next token and returns that token. The parser stays at the current token until the application calls another movement method.

```java
try (JsonParser parser = factory.createParser(json)) {
    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        switch (token) {
            case START_OBJECT -> System.out.println("Object begins");
            case END_OBJECT -> System.out.println("Object ends");
            case START_ARRAY -> System.out.println("Array begins");
            case END_ARRAY -> System.out.println("Array ends");
            case FIELD_NAME ->
                System.out.println("Field: " + parser.currentName());
            case VALUE_STRING ->
                System.out.println("String: " + parser.getText());
            case VALUE_NUMBER_INT ->
                System.out.println("Integer: " + parser.getLongValue());
            case VALUE_NUMBER_FLOAT ->
                System.out.println("Decimal: " + parser.getDecimalValue());
            case VALUE_TRUE -> System.out.println("Boolean: true");
            case VALUE_FALSE -> System.out.println("Boolean: false");
            case VALUE_NULL -> System.out.println("Null");
            default -> {
                // Handle other tokens if needed by the application
            }
        }
    }
}
```

For a JSON object, the typical order is:

1. `START_OBJECT`.
2. `FIELD_NAME`.
3. Token representing the field's value.
4. Repeat FIELD_NAME and value for subsequent properties.
5. `END_OBJECT`.

For an array, the parser emits `START_ARRAY`, followed by the tokens of each element, then `END_ARRAY`. Elements can be scalars, objects, or nested arrays.

### 3.1. FIELD_NAME and Value Are Two Separate Tokens

Consider:

```json
{
  "age": 25
}
```

The parser does not return a single token containing the whole `age: 25` pair. It emits two tokens:

```text
FIELD_NAME("age")
VALUE_NUMBER_INT(25)
```

When the parser is at `FIELD_NAME`, use `currentName()` to retrieve the field name. Then call `nextToken()` or `nextValue()` to move to the value token.

```java
if (parser.nextToken() == JsonToken.START_OBJECT) {
    while (parser.nextToken() == JsonToken.FIELD_NAME) {
        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        System.out.printf(
            "field=%s, valueToken=%s%n",
            fieldName,
            valueToken
        );

        if (valueToken == JsonToken.VALUE_NUMBER_INT) {
            long value = parser.getLongValue();
            System.out.println(value);
        }
    }
}
```

The code above illustrates an object with only scalar values. If a field value is a nested object or array, the parser must traverse its child tokens or skip that branch with `skipChildren()`.

## 4. Quickly Reading Field Names with nextFieldName()

While iterating an object, `nextFieldName()` is a utility that advances to the next field and returns the field name if that token is `FIELD_NAME`.

```java
if (parser.nextToken() == JsonToken.START_OBJECT) {
    String fieldName;

    while ((fieldName = parser.nextFieldName()) != null) {
        JsonToken valueToken = parser.nextToken();

        if ("id".equals(fieldName)
                && valueToken == JsonToken.VALUE_NUMBER_INT) {
            long id = parser.getLongValue();
            System.out.println("id = " + id);
        } else if ("name".equals(fieldName)
                && valueToken == JsonToken.VALUE_STRING) {
            String name = parser.getText();
            System.out.println("name = " + name);
        } else if (valueToken == JsonToken.START_OBJECT
                || valueToken == JsonToken.START_ARRAY) {
            parser.skipChildren();
        }
    }
}
```

When there are no more fields, `nextFieldName()` returns null and the parser is at the object's closing token. This approach works well when you know you are traversing a specific object.

Note: if a field value is an object/array and the application does not process that branch, you must call `skipChildren()` so the parser skips all nested content. Otherwise, the loop may continue seeing `FIELD_NAME` tokens inside the child object and mistake them for fields of the outer object.

## 5. Using nextValue() to Step Past FIELD_NAME

`nextValue()` moves to the next token, except if the current token is `FIELD_NAME`, it advances one extra step to reach the value token. This is convenient when processing key/value pairs.

```java
if (parser.nextToken() == JsonToken.START_OBJECT) {
    while (parser.nextToken() == JsonToken.FIELD_NAME) {
        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextValue();

        if ("enabled".equals(fieldName)) {
            if (valueToken == JsonToken.VALUE_TRUE) {
                System.out.println("enabled=true");
            } else if (valueToken == JsonToken.VALUE_FALSE) {
                System.out.println("enabled=false");
            }
        } else if (valueToken == JsonToken.START_OBJECT
                || valueToken == JsonToken.START_ARRAY) {
            parser.skipChildren();
        }
    }
}
```

Here, the loop calls `nextToken()` to reach the next field; `nextValue()` retrieves the value of that field. This is a useful pattern for flat objects. For deeply nested structures, manage context or use explicit parser state so child fields are not confused with parent fields.

## 6. Inspecting Position in the JSON Structure

The parser does not only report the current token. It also maintains a parsing context representing which root, object, or array the parser is currently inside.

Getting the context:

```java
import com.fasterxml.jackson.core.JsonStreamContext;

JsonStreamContext context = parser.getParsingContext();

System.out.println("in object: " + context.inObject());
System.out.println("in array: " + context.inArray());
System.out.println("field name: " + context.getCurrentName());
System.out.println("array index: " + context.getCurrentIndex());
```

Key methods:

- `inRoot()`: the current context is the root context.
- `inObject()`: the parser is currently inside an object.
- `inArray()`: the parser is currently inside an array.
- `getCurrentName()`: the current field name in an object context, if any.
- `getCurrentIndex()`: the current element index in an array context.
- `getParent()`: the parent context, allowing traversal back up to outer structures.

Example with JSON:

```json
{
  "users": [
    {
      "id": 42,
      "name": "An"
    }
  ]
}
```

When the parser is reading the `name` value, the innermost context is the array element's object. Its parent context is the `users` array, and the context above that is the root object. By walking up via `getParent()`, the application can determine which branch a token belongs to.

### 6.1. Printing the Entire Context Stack

```java
private static void printContext(JsonParser parser) throws IOException {
    JsonStreamContext context = parser.getParsingContext();

    for (JsonStreamContext current = context;
         current != null;
         current = current.getParent()) {

        String kind = current.inRoot()
            ? "ROOT"
            : current.inObject()
                ? "OBJECT"
                : "ARRAY";

        System.out.printf(
            "kind=%s, name=%s, index=%d%n",
            kind,
            current.getCurrentName(),
            current.getCurrentIndex()
        );
    }
}
```

This helper is useful when debugging nested structures. It prints the current context first, then each parent context up to the root.

### 6.2. Building a JSON Pointer from Context

For a value or field token located inside an object/array, you can build a JSON Pointer path by walking the context stack from inside out. JSON Pointer escapes `~` as `~0` and `/` as `~1` in property names.

```java
import com.fasterxml.jackson.core.JsonStreamContext;
import java.util.ArrayDeque;
import java.util.Deque;

private static String currentPath(JsonParser parser) {
    Deque<String> segments = new ArrayDeque<>();

    for (JsonStreamContext context = parser.getParsingContext();
         context != null && !context.inRoot();
         context = context.getParent()) {

        if (context.inObject()) {
            String name = context.getCurrentName();
            if (name != null) {
                segments.push(name.replace("~", "~0").replace("/", "~1"));
            }
        } else if (context.inArray()) {
            segments.push(Integer.toString(context.getCurrentIndex()));
        }
    }

    StringBuilder path = new StringBuilder("#");
    while (!segments.isEmpty()) {
        path.append('/').append(segments.pop());
    }
    return path.toString();
}
```

An example path might look like:

```text
#/users/0/name
```

This is a URI-fragment JSON Pointer, suitable for logging or error reporting. When the parser is at the start token of an empty container or before the first element of an array, the index may not yet represent a specific element; interpret the path according to the current token state.

## 7. Distinguishing Token Location and Current Location

Jackson provides two useful location types:

- `getTokenLocation()`: the starting position of the current token in the source.
- `getCurrentLocation()`: the parser's current position in the source, usually the point the parser has read up to after the token or data being processed.

Example:

```java
JsonLocation tokenLocation = parser.getTokenLocation();
JsonLocation currentLocation = parser.getCurrentLocation();

System.out.printf(
    "token starts at line %d, column %d%n",
    tokenLocation.getLineNr(),
    tokenLocation.getColumnNr()
);

System.out.printf(
    "parser is at line %d, column %d%n",
    currentLocation.getLineNr(),
    currentLocation.getColumnNr()
);
```

`JsonLocation` can provide:

| Method | Meaning |
|---|---|
| `getLineNr()` | Line number |
| `getColumnNr()` | Column number |
| `getCharOffset()` | Character offset if supported by the source |
| `getByteOffset()` | Byte offset if supported by the source |
| `sourceDescription()` | Description of the data source |

Line and column numbers are usually 1-based. Byte/character offsets may not be available for all source types; unavailable values are typically represented by negative numbers. Therefore, do not assume the parser always knows the byte offset when the source is a Reader or String.

### 7.1. Reporting Errors with Token Location

```java
if (token == JsonToken.VALUE_NUMBER_INT) {
    long value = parser.getLongValue();

    if (value < 0) {
        JsonLocation location = parser.getTokenLocation();

        throw new IllegalArgumentException(
            "Value must be non-negative at line "
                + location.getLineNr()
                + ", column "
                + location.getColumnNr()
        );
    }
}
```

In real-world applications, also include the current field path or context so users know where the error occurred, for example:

```text
Invalid value at $["users"][2]["age"], line 8, column 17
```

Line/column locates the position in the document; path locates the position in the data structure. Combining both makes troubleshooting errors easier.

## 8. Skipping an Object or Array with skipChildren()

When the parser is at `START_OBJECT` or `START_ARRAY`, `skipChildren()` skips all nested content and stops at the matching closing token.

Example:

```json
{
  "id": 42,
  "debug": {
    "request": {
      "headers": {
        "trace": "abc"
      }
    }
  },
  "name": "An"
}
```

If the application only needs `id` and `name`, there is no need to inspect every token inside `debug`:

```java
while (parser.nextToken() != null) {
    if (parser.currentToken() == JsonToken.FIELD_NAME) {
        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if ("debug".equals(fieldName)
                && valueToken == JsonToken.START_OBJECT) {
            parser.skipChildren();
        } else if ("id".equals(fieldName)
                && valueToken == JsonToken.VALUE_NUMBER_INT) {
            long id = parser.getLongValue();
        } else if ("name".equals(fieldName)
                && valueToken == JsonToken.VALUE_STRING) {
            String name = parser.getText();
        }
    }
}
```

In this example, `skipChildren()` skips a large branch without creating objects or JsonNodes for it. The parser continues right after `END_OBJECT` of the `debug` branch.

If you need to inspect or validate child fields, you must not skip that branch.

## 9. Traversing a Large Array Without Holding All Data in Memory

A common case is a JSON file containing a very large array:

```json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Bình"},
  {"id": 3, "name": "Chi"}
]
```

You can read each element and process it immediately:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.ObjectMapper;

try (JsonParser parser = mapper.getFactory().createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IllegalArgumentException("Expected a JSON array");
    }

    while (parser.nextToken() == JsonToken.START_OBJECT) {
        User user = mapper.readValue(parser, User.class);

        // Process each user and release references when no longer needed
        process(user);
    }

    if (parser.currentToken() != JsonToken.END_ARRAY) {
        throw new IllegalArgumentException("Unexpected JSON structure");
    }
}
```

Here:

1. The parser advances to `START_ARRAY`.
2. On each `nextToken()`, the parser moves to the next object.
3. `mapper.readValue(parser, User.class)` maps the current object into a User.
4. The application processes the user immediately and moves on to the next element.
5. When `END_ARRAY` is reached, the loop ends.

This approach avoids creating a `List<User>` containing every element. Memory primarily depends on the single object currently being processed and the parser state, provided the application does not retain every object inside `process`.

If the JSON array contains primitives or other structures, inspect the corresponding token and handle it according to that data type.

## 10. Traversing an Array Manually and Reading Partial Objects

When you want full control over individual fields, instead of using databind you can read tokens directly:

```java
try (JsonParser parser = mapper.getFactory().createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IllegalArgumentException("Expected array");
    }

    while (parser.nextToken() == JsonToken.START_OBJECT) {
        Long id = null;
        String name = null;

        while (parser.nextToken() == JsonToken.FIELD_NAME) {
            String field = parser.currentName();
            JsonToken valueToken = parser.nextToken();

            switch (field) {
                case "id" -> {
                    if (valueToken == JsonToken.VALUE_NUMBER_INT) {
                        id = parser.getLongValue();
                    } else {
                        throw new IllegalArgumentException(
                            "id must be an integer"
                        );
                    }
                }
                case "name" -> {
                    if (valueToken == JsonToken.VALUE_STRING) {
                        name = parser.getText();
                    } else {
                        throw new IllegalArgumentException(
                            "name must be a string"
                        );
                    }
                }
                default -> {
                    if (valueToken == JsonToken.START_OBJECT
                            || valueToken == JsonToken.START_ARRAY) {
                        parser.skipChildren();
                    }
                }
            }
        }

        process(id, name);
    }
}
```

This fits when the schema is small, strict token type checks are needed, or only a few fields are required. For large, stable DTOs, databind is usually easier to maintain. You can combine a streaming parser with `readValue(parser, Type.class)` for child objects that need full mapping.

## 11. Distinguishing Parser Context from Object Path

Several concepts are easily confused:

- **Current token:** the token type the parser is currently positioned on, e.g., `VALUE_STRING`.
- **Current field name:** the field name containing the current token, e.g., `name`.
- **Parsing context:** the current object/array and its parent contexts.
- **Token location:** the starting position of the token in the document.
- **Current location:** the position the parser has read up to.
- **JSON path:** the logical path from the root to the value, e.g., `$["users"][0]["name"]`.

Do not use line/column in place of a JSON path. Line/column points to a character position in the file, whereas a path points to a logical position in the structure. A minified JSON payload might be on a single line yet contain thousands of fields; a path is especially useful in that situation.

## 12. Handling Parse Errors and Structural Errors

The parser can raise errors when JSON syntax is invalid, such as missing braces, misplaced commas, or unclosed strings. Jackson typically throws `JsonParseException` along with the error location.

Mapping errors when using databind can throw `JsonMappingException`. This exception type can contain path references indicating the relevant field or index.

Example of catching errors. Place this inside a method declared `throws IOException` so I/O errors outside `JsonProcessingException` propagate to the caller:

```java
import com.fasterxml.jackson.core.JsonLocation;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;

private static void readJson(
        ObjectMapper mapper,
        InputStream inputStream) throws IOException {

    try (JsonParser parser = mapper.getFactory().createParser(inputStream)) {
        while (parser.nextToken() != null) {
            // Process tokens
        }
    } catch (JsonProcessingException ex) {
        JsonLocation location = ex.getLocation();

        if (location != null) {
            System.err.printf(
                "JSON error at line %d, column %d: %s%n",
                location.getLineNr(),
                location.getColumnNr(),
                ex.getOriginalMessage()
            );
        } else {
            System.err.println(ex.getOriginalMessage());
        }
    }
}
```

If token-processing code throws its own business exceptions, include the path and location from the parser where the error was detected. Do not collapse every error into a generic message like "Invalid JSON" when senders need help fixing payloads.

## 13. Considerations When Working with the Streaming Parser

**The parser is stateful.** Every call to `nextToken()`, `nextValue()`, `nextFieldName()`, or `skipChildren()` changes the parser's position. Know the current token clearly before calling the next method.

**Do not call getText() for every token.** Structural tokens like `START_OBJECT` do not have business-meaningful textual values. Check the token before reading a scalar.

**Distinguish integer and float.** Use `VALUE_NUMBER_INT` and `VALUE_NUMBER_FLOAT` if the contract requires specific numeric types. Do not coerce all numbers to double when large-integer or decimal precision must be preserved.

**Do not skip a branch if it still needs inspection.** `skipChildren()` is very useful, but it also bypasses all child content.

**Keep the parser open throughout reading.** Do not close the parser before finishing. When using try-with-resources, place the entire loop inside the block.

**Streaming input does not mean constant memory for every application.** If code adds every record to a List or caches all results, memory still grows with data size.

**Set resource limits.** For untrusted sources, consider limiting nesting depth, string length, token counts, request size, and processing time according to system requirements.

## 14. When Should You Use the Streaming API?

| Scenario | Approach |
|---|---|
| Small JSON, stable schema | `ObjectMapper.readValue` into DTO |
| JSON needing flexible querying | `readTree` into `JsonNode` |
| Very large array, processing record by record | `JsonParser` + per-element databind |
| Only a few fields needed from a large document | Streaming parser and skip unneeded branches |
| Exact position-based error reporting needed | Streaming parser + parsing context + JsonLocation |
| Need to inspect tokens before binding | Streaming parser or `JsonNode` |

The Streaming API is not always the best choice. For small requests and clear DTOs, `ObjectMapper` requires less code and is easier to maintain. Streaming shines when you need control over the reading flow, fewer intermediate objects, or processing of very large structures.

## 15. Takeaways

- `JsonParser` reads JSON sequentially and emits `JsonToken`; `nextToken()` moves to the next token.
- `FIELD_NAME` and value are two separate tokens; use `currentName()` to retrieve the field name.
- `nextFieldName()` and `nextValue()` make object loops more concise.
- `skipChildren()` skips an entire nested object/array when that branch does not need processing.
- `getParsingContext()` provides the current object/array, field name, index, and parent context.
- `getTokenLocation()` indicates the token's start position; `getCurrentLocation()` indicates the parser's current position.
- Combine JSON path with line/column to make error messages easy to locate.
- You can use `mapper.readValue(parser, Type.class)` to map each object in a large array without retaining the full list.
- Streaming saves memory only if the application processes incrementally and does not accumulate all results.
