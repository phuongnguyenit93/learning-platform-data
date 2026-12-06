# Tracking Error Locations in Input Streams

When reading JSON from files, HTTP requests, or large data sources, Jackson often works directly with an InputStream or Reader. If the data has invalid syntax, mismatched types, or is cut off mid-stream, knowing where the error occurred helps quickly pinpoint the section to inspect.

Jackson provides location details through JsonLocation. When an error occurs during parsing or data binding, Jackson exceptions can carry this location. For errors mapping into nested objects, JsonMappingException also provides a property path showing which field failed.

Three kinds of information should be distinguished:

- **Stream location:** line, column, byte offset, or character offset.
- **Path in JSON/Java structure:** properties and indices leading to the offending value.
- **Error cause:** malformed JSON syntax, incompatible data type, missing creator, or source I/O error.

These pieces complement one another. Location tells you roughly where in the input the error sits; path tells you which property is involved; cause tells you whether to fix the syntax, data, Java model, or I/O source.

## 1. How Does Jackson Read Data as a Stream?

Jackson Core provides JsonParser to read JSON token by token. When reading from an InputStream, the parser receives bytes; when reading from a Reader, the parser receives already-decoded characters.

JSON example:

~~~json
{
  "orderId": "ORD-100",
  "customer": {
    "name": "An",
    "age": 25
  },
  "items": [
    {"sku": "KB-01", "quantity": 2},
    {"sku": "MS-02", "quantity": 1}
  ]
}
~~~

The parser reads tokens such as:
- Object start.
- Field name orderId.
- String value ORD-100.
- Field name customer.
- Nested object start.
- Field name name, string value.
- Field name age, numeric value.
- Array items start.
- Objects and values inside the array.
- Structure closing tokens.

Jackson Databind uses the parser together with the target Java type to construct objects. If a token is syntactically invalid or cannot map to the target type, the exception can carry location information.

~~~mermaid
flowchart TD
    A[InputStream or Reader] --> B[JsonParser]
    B --> C[Read token]
    C --> D{Valid token?}
    D -->|No| E[JsonParseException / parse location]
    D -->|Yes| F[Jackson Databind]
    F --> G{Mappable to Java type?}
    G -->|No| H[JsonMappingException / path and location]
    G -->|Yes| I[Java object]
~~~

When working with streams, the parser may have buffered ahead before detecting an error. Therefore, rely on the location attached to the exception or token rather than inspecting the outer stream's current position directly.

## 2. What Information Does JsonLocation Contain?

JsonLocation is a Jackson Core type describing a position inside the JSON source.

Commonly used information:

| Method | Meaning |
|---|---|
| getLineNr() | Line number at the location |
| getColumnNr() | Column number at the location |
| getByteOffset() | Byte offset if available from the parser |
| getCharOffset() | Character offset if available from the parser |
| getSourceRef() | Reference to the input source, if present |

Lines and columns are normally 1-based. Offsets count from the start of the source; if the parser cannot provide a particular offset type, the value may be -1.

Example log output:

~~~text
JSON error at line 8, column 17, byte offset 143
~~~

This information helps you open the file or payload near the area of the error.

### 2.1. Byte Offset and Character Offset Differ

Bytes and characters are not the same unit.

Example Vietnamese string:

~~~text
Xin chào
~~~

When encoded in UTF-8, accented characters can take multiple bytes. Therefore, byte offset can differ from character offset.

- Byte offset counts position in the raw byte input.
- Character offset counts position by characters recognized by the parser.
- With InputStream, byte offset is usually helpful for locating positions in files or byte payloads.
- With Reader, the parser receives decoded characters, so character offset is usually more relevant.
- A value of -1 indicates that offset type is unavailable.

Do not take a byte offset and use it as a substring index into a Java String. Those two units can differ, especially with UTF-8 and Unicode.

### 2.2. Line/Column Position and Offset Serve Different Purposes

Line/column is convenient for humans reading logs and opening editors. Offsets are convenient for tools processing files or binary payloads.

If the input spans multiple lines, line/column locates errors quickly. If the input is a single very long JSON line, an offset can be more useful.

Not every input source provides full support for both types of information. Check returned values before displaying them.

## 3. Retrieving Location from JsonProcessingException

Jackson's JSON processing exceptions commonly inherit from JsonProcessingException. You can retrieve the location via getLocation().

Example reading JSON from an InputStream:

~~~java
import com.fasterxml.jackson.core.JsonLocation;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public class JsonLocationExample {

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        Path path = Path.of("data", "order.json");

        try (InputStream input = Files.newInputStream(path)) {
            Order order = mapper.readValue(input, Order.class);
            System.out.println(order.getOrderId());
        } catch (JsonProcessingException e) {
            JsonLocation location = e.getLocation();

            System.err.println("Cannot process JSON: " + e.getOriginalMessage());

            if (location != null) {
                System.err.println("Line: " + location.getLineNr());
                System.err.println("Column: " + location.getColumnNr());
                System.err.println("Byte offset: " + location.getByteOffset());
                System.err.println("Character offset: " + location.getCharOffset());
            }

            throw e;
        }
    }
}
~~~

getOriginalMessage() returns the original message part of the exception. getLocation() may return null depending on the exception type or error context, so check for null before reading line, column, and offsets.

Do not assume every IOException is a JsonProcessingException. If a file does not exist, read permissions are denied, or a connection drops, the error may be a standard IOException without a JsonLocation.

### 3.1. Distinguishing Parse Exceptions and Mapping Exceptions

Two common error categories:

- JsonParseException: the parser could not read the JSON structure under the active syntax rules.
- JsonMappingException: JSON was parsed far enough, yet Jackson could not map the data into the target Java type or encountered a mapping issue.

Example of syntactically invalid JSON:

~~~json
{
  "name": "An",
  "age": 25,
}
~~~

A trailing comma at the end of an object is invalid in standard JSON. The error occurs inside the parser.

Example of syntactically valid JSON with the wrong type:

~~~json
{
  "name": "An",
  "age": {
    "value": 25
  }
}
~~~

If the Java field age is an int, a JSON object cannot map to int under standard rules. This is a mapping error.

You can distinguish them when catching exceptions:

~~~java
try {
    Customer customer = mapper.readValue(input, Customer.class);
} catch (JsonParseException e) {
    // JSON syntax or structural error at the parser layer.
} catch (JsonMappingException e) {
    // Error mapping JSON to Java type.
} catch (JsonProcessingException e) {
    // Other JSON processing error.
}
~~~

In practice, both JsonParseException and JsonMappingException are subclasses of JsonProcessingException. Catch the two specific groups first if they need separate handling, followed by the parent class.

## 4. Retrieving Property Paths from JsonMappingException

Line/column indicates where the error occurred in the stream. For nested objects, you also need to know which Java property was being mapped.

JsonMappingException provides path information:

- getPath(): list of path reference segments.
- getPathReference(): string representation of the path for logging.
- getMessage(): error message, often enriched with path/location info depending on the exception.

Java type example:

~~~java
public class Order {
    private String orderId;
    private Customer customer;

    // Constructor, getters, and setters.
}

public class Customer {
    private String name;
    private int age;

    // Constructor, getters, and setters.
}
~~~

Input JSON:

~~~json
{
  "orderId": "ORD-100",
  "customer": {
    "name": "An",
    "age": "not-a-number"
  }
}
~~~

The age field expects an int, yet JSON sends an unconvertible string. The exception can carry a path corresponding to customer followed by age.

~~~java
try {
    Order order = mapper.readValue(json, Order.class);
} catch (JsonMappingException e) {
    System.err.println("Mapping path: " + e.getPathReference());
    System.err.println("Reason: " + e.getOriginalMessage());

    JsonLocation location = e.getLocation();
    if (location != null) {
        System.err.println(
                "At line " + location.getLineNr()
                        + ", column " + location.getColumnNr()
        );
    }
}
~~~

Path references usually format object/property names or indices descriptively. Do not depend on the exact string format for business logic; it is primarily intended for diagnostics.

### 4.1. Paths Can Include Array Indices

JSON example:

~~~json
{
  "orders": [
    {"quantity": 2},
    {"quantity": "many"}
  ]
}
~~~

If quantity is an int, the error in the second element can produce a path containing:
- Property orders.
- Index 1.
- Property quantity.

The path identifies the offending nested structure. The location identifies the position in the text source. Both complement each other in logs.

### 4.2. Reading Individual Path Segments

If you need structured logging instead of just printing a string:

~~~java
for (JsonMappingException.Reference reference : e.getPath()) {
    if (reference.getFieldName() != null) {
        System.err.println("Field: " + reference.getFieldName());
    } else if (reference.getIndex() >= 0) {
        System.err.println("Index: " + reference.getIndex());
    }
}
~~~

A reference can represent a field name or an array index. Not every reference contains both. The target object instance may also be available, though it is rarely needed for routine logs.

## 5. Tracking Token Locations with JsonParser

When using the Streaming API directly, you can retrieve the current token's location or the parser's current reading position.

In Jackson 2.13 and newer, the recommended methods are:
- currentTokenLocation(): starting location of the current token.
- currentLocation(): location the parser has currently read up to.

In older versions, you may encounter getTokenLocation() and getCurrentLocation(); these getter-prefixed methods have gradually been superseded by the unprefixed names in newer APIs.

Example:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(input)) {
    while (parser.nextToken() != null) {
        JsonToken token = parser.currentToken();

        JsonLocation tokenLocation = parser.currentTokenLocation();
        JsonLocation currentLocation = parser.currentLocation();

        System.out.printf(
                "Token=%s, starts at line=%d column=%d%n",
                token,
                tokenLocation.getLineNr(),
                tokenLocation.getColumnNr()
        );
    }
}
~~~

The differences:

| API | Information |
|---|---|
| currentTokenLocation() | Starting position of the token currently selected by the parser |
| currentLocation() | Parser's current position after reading/processing the token |
| JsonProcessingException.getLocation() | Location attached to the thrown error |

When you want to log a value's location, capture currentTokenLocation() right after the parser moves onto that token. If you wait until many subsequent tokens are read, currentLocation() will point further ahead.

### 5.1. Example Logging Each Token

~~~java
JsonFactory factory = mapper.getFactory();

try (JsonParser parser = factory.createParser(input)) {
    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        JsonLocation location = parser.currentTokenLocation();

        System.out.printf(
                "%s at line %d, column %d%n",
                token,
                location.getLineNr(),
                location.getColumnNr()
        );

        if (token == JsonToken.FIELD_NAME) {
            System.out.println("Field: " + parser.currentName());
        } else if (token == JsonToken.VALUE_STRING) {
            System.out.println("Text: " + parser.getText());
        } else if (token == JsonToken.VALUE_NUMBER_INT) {
            System.out.println("Integer: " + parser.getLongValue());
        }
    }
}
~~~

This is useful when processing large files, message streams, or building custom data-reading pipelines. You do not need to construct a full JsonNode tree if you only need to process records sequentially.

## 6. Tracking Errors When Reading from InputStream

When the parser accepts an InputStream, it reads bytes and decodes JSON according to the detected or configured encoding. JSON exchanged over networks should normally use UTF-8.

Example:

~~~java
Path path = Path.of("data", "orders.json");

try (InputStream input = Files.newInputStream(path);
     JsonParser parser = mapper.getFactory().createParser(input)) {

    while (parser.nextToken() != null) {
        // Process tokens as needed.
    }

} catch (JsonProcessingException e) {
    JsonLocation location = e.getLocation();

    if (location != null) {
        System.err.printf(
                "JSON error at line %d, column %d, byte offset %d%n",
                location.getLineNr(),
                location.getColumnNr(),
                location.getByteOffset()
        );
    }

    throw e;
}
~~~

When reading an InputStream:
- Byte offset is typically useful for locating positions in files or byte payloads.
- Character offset may be provided depending on the parser and source.
- UTF-8 characters can span multiple bytes, so byte offset does not necessarily equal character offset.
- For network streams, offsets count from the start of the data slice received by the parser, not necessarily across the entire connection or HTTP message if framing wraps it.

If a stream is compressed or has passed through a decoding layer, offsets typically reflect the data the parser actually receives. They do not necessarily correspond to offsets inside the original compressed file.

## 7. Tracking Errors When Reading from Reader

A Reader supplies already-decoded characters. When opening a Reader from a file, specify the charset explicitly:

~~~java
Path path = Path.of("data", "orders.json");

try (Reader reader = Files.newBufferedReader(
        path,
        StandardCharsets.UTF_8
)) {
    Order order = mapper.readValue(reader, Order.class);
}
~~~

When reporting location:

~~~java
try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    Order order = mapper.readValue(reader, Order.class);
} catch (JsonProcessingException e) {
    JsonLocation location = e.getLocation();

    if (location != null) {
        System.err.printf(
                "JSON error at line %d, column %d, character offset %d%n",
                location.getLineNr(),
                location.getColumnNr(),
                location.getCharOffset()
        );
    }

    throw e;
}
~~~

Because the Reader already decoded bytes to characters, byte offset may be unavailable. If exact byte offsets are needed to cross-reference against a file, consider reading the InputStream directly and letting Jackson handle the byte stream.

Do not rely on the operating system's default charset for JSON files exchanged across environments. Explicit UTF-8 ensures consistent results.

## 8. Error Location Is Not Always the Exact Offending Character

When the parser detects an error, the reported location normally points to the current position or token area where the error was recognized. In some situations, the error is detected only after the parser reads further characters.

Examples:
- Missing closing brace: the parser only discovers the error upon hitting EOF.
- Unclosed string: the error is detected when reaching the end of source.
- Malformed number: the parser may read part of the token before failing.
- Unclosed nested object/array: the error may surface at the next token or end of file.

Thus, location is a very helpful diagnostic guide, though not always the very first byte of the root cause. Inspect a window of data around the reported offset or line/column to understand the context.

### 8.1. The Parser May Read Ahead

Parsers typically use internal buffers for efficiency. The outer stream's position or the number of bytes read from InputStream can be ahead of the last token processed by the application.

If you need the location tied to a token, use currentTokenLocation(). If you need where the parser currently sits, use currentLocation(). Once an error has occurred, prefer getLocation() on the exception.

Do not use InputStream.available() to infer error position. That method only estimates how many bytes can be read without blocking; it is neither total source length nor parser offset.

### 8.2. EOF and Truncated Streams

If JSON is cut off mid-way:

~~~json
{
  "orderId": "ORD-100",
  "customer": {
    "name": "An"
~~~

The parser may report unexpected end-of-input. Location typically points near the end of source or where the parser recognized the incomplete structure.

However, EOF can also happen when a network stream closes abnormally. If the exception is an IOException from a socket or data source, it may be a transport failure rather than a JSON syntax error. Preserve the original exception cause to distinguish them.

## 9. Logging Errors Helpfully

A good error log should record:
- Source name or request ID to trace the payload.
- Exception type.
- Original message.
- Line and column if present.
- Byte/character offset if present.
- Mapping path if the exception is a JsonMappingException.

Helper example:

~~~java
public final class JsonErrorLogger {

    private JsonErrorLogger() {
    }

    public static void log(JsonProcessingException exception) {
        JsonLocation location = exception.getLocation();

        System.err.println("JSON processing failed");
        System.err.println("Reason: " + exception.getOriginalMessage());

        if (location != null) {
            System.err.println("Line: " + location.getLineNr());
            System.err.println("Column: " + location.getColumnNr());
            System.err.println("Byte offset: " + location.getByteOffset());
            System.err.println("Character offset: " + location.getCharOffset());
        }

        if (exception instanceof JsonMappingException) {
            JsonMappingException mappingException =
                    (JsonMappingException) exception;

            System.err.println(
                    "Mapping path: " + mappingException.getPathReference()
            );
        }
    }
}
~~~

Avoid logging full payloads by default if they contain personal info, tokens, or sensitive data. Instead, log request ID, source, location, and path; store payloads only under controlled access or with masking per system policy.

## 10. Distinguishing JSON Errors from I/O Errors

Not every failure when reading a stream carries a JsonLocation.

| Error Type | Example | Location Info |
|---|---|---|
| Parse error | Trailing comma, unclosed string | Usually has JsonLocation |
| Mapping error | String cannot map to int | Usually has location and mapping path |
| Object creation error | No suitable creator or constructor rejected | May have location/path depending on cause |
| I/O error | File not found, socket interrupted | Usually has no JsonLocation |
| Post-mapping validation error | Invalid email format, negative quantity | Not a parser error; needs validation property path |

Separate handling example:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Order order = mapper.readValue(input, Order.class);

    Set<ConstraintViolation<Order>> violations =
            validator.validate(order);

    if (!violations.isEmpty()) {
        // Handle validation errors after the object has been constructed.
    }
} catch (JsonProcessingException e) {
    JsonErrorLogger.log(e);
    throw e;
} catch (IOException e) {
    // Error opening or reading the I/O source.
    throw new UncheckedIOException("Cannot read order input", e);
}
~~~

Here JsonProcessingException is handled separately to extract location. Remaining IOExceptions are treated as I/O errors. Depending on the Jackson version, the exception hierarchy may include additional subclasses; order catch blocks from most specific to most general if distinct handling is needed.

## 11. Comprehensive Example: Reading a Stream and Reporting Errors with Path/Location

Suppose we have classes:

~~~java
public class Order {
    private String orderId;
    private Customer customer;

    public Order() {
    }

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    public Customer getCustomer() {
        return customer;
    }

    public void setCustomer(Customer customer) {
        this.customer = customer;
    }
}

public class Customer {
    private String name;
    private int age;

    public Customer() {
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getAge() {
        return age;
    }

    public void setAge(int age) {
        this.age = age;
    }
}
~~~

The orders.json file contains:

~~~json
{
  "orderId": "ORD-100",
  "customer": {
    "name": "An",
    "age": "twenty-five"
  }
}
~~~

Program reading and reporting errors:

~~~java
import com.fasterxml.jackson.core.JsonLocation;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public class OrderReader {

    public static void main(String[] args) throws IOException {
        ObjectMapper mapper = new ObjectMapper();
        Path path = Path.of("orders.json");

        try (InputStream input = Files.newInputStream(path)) {
            Order order = mapper.readValue(input, Order.class);
            System.out.println(order.getOrderId());

        } catch (JsonMappingException e) {
            logMappingError(e);
            throw e;

        } catch (JsonProcessingException e) {
            logJsonError(e);
            throw e;
        }
    }

    private static void logMappingError(JsonMappingException e) {
        System.err.println("Cannot map JSON to Order");
        System.err.println("Path: " + e.getPathReference());
        logLocation(e);
    }

    private static void logJsonError(JsonProcessingException e) {
        System.err.println("Cannot parse/process JSON");
        System.err.println("Reason: " + e.getOriginalMessage());
        logLocation(e);
    }

    private static void logLocation(JsonProcessingException e) {
        JsonLocation location = e.getLocation();

        if (location == null) {
            System.err.println("Location unavailable");
            return;
        }

        System.err.printf(
                "Line %d, column %d, byte offset %d%n",
                location.getLineNr(),
                location.getColumnNr(),
                location.getByteOffset()
        );
    }
}
~~~

With the JSON above, the error belongs to the age property inside customer. Logging the path identifies the property; location lets you open the file at the corresponding data region. If the file has a syntax error, the parse/process branch reports the reason and where the parser detected it.

In production code, convert this output into structured logging rather than printing directly to stderr. Include a request ID or file identifier to correlate errors with input sources.

## 12. Notes When Tracking Error Locations

### 12.1. Reading with InputStream or Reader?

| Requirement | Choice |
|---|---|
| Need to handle byte stream directly | InputStream |
| Need byte offset to cross-reference file/payload | Prefer InputStream |
| Already have character data | Reader |
| Want explicit charset control during decoding | Reader with explicit charset |
| Large file or network data | Streaming parser from InputStream |
| Just need to map one object | ObjectMapper.readValue(stream, Type.class) |

For JSON exchanged between systems, UTF-8 is the standard choice and should be specified explicitly. Do not convert bytes into a String using the default charset before reading unless there is a specific reason.

### 12.2. Using the Right Kind of Location

- Use exception.getLocation() when an operation has failed.
- Use parser.currentTokenLocation() to find the starting position of the token being processed.
- Use parser.currentLocation() to see where the parser is currently positioned.
- Use JsonMappingException.getPathReference() to supplement with property/index paths.
- Check for null and -1 before logging location fields.

### 12.3. Do Not Confuse Path with Pointer

JsonMappingException's mapping path describes the path Jackson traversed while mapping Java objects. It is not necessarily an RFC 6901 JSON Pointer string.

If you need a JSON Pointer for a node in a JsonNode tree, construct a separate pointer following RFC 6901 syntax. Do not pass getPathReference() directly to JsonNode.at() as if both formats were identical.

### 12.4. Do Not Use Current Parser Location After Reading Further

If the application reads a token and then calls nextToken() multiple times, currentLocation() advances. To retain the location of an important token, save JsonLocation immediately while the parser is positioned on that token.

### 12.5. Do Not Treat Every Error as a JSON Error

Missing files, broken streams, or charset decoding failures can throw I/O exceptions. Classify the cause before reporting to a client that its JSON syntax is invalid.

## 13. Investigation Workflow When Input Errors Occur

When Jackson reports an error while reading a stream, follow these steps:

1. Determine whether the input source is an InputStream or a Reader.
2. Identify the specific exception: parse, mapping, object creation, or I/O.
3. If it is a JsonProcessingException, retrieve getLocation() and check for null.
4. Log line, column, and available offset types; do not confuse byte offset with character offset.
5. If it is a JsonMappingException, retrieve getPathReference() or iterate getPath().
6. If doing manual streaming, save currentTokenLocation() at the moment each token is processed.
7. Inspect the data region surrounding the location for context, especially for EOF or token errors.
8. Include request/file identifiers in logs and avoid logging sensitive payloads.
9. After mapping succeeds, run data validation at the appropriate layer.

Tracking error locations in input streams is more than fetching line and column numbers. Combine JsonLocation, mapping path, and exception type to see where the parser stopped, which property failed, and which layer owns the cause. Capturing these details accurately makes troubleshooting issues in large files, HTTP requests, or message streams faster and better grounded.
