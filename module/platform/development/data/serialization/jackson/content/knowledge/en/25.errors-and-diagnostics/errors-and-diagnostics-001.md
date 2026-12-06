# Distinguishing I/O Errors, Syntax Errors, and Type Mapping Errors

When Jackson reads or writes JSON, an operation can fail at different layers. Some errors come from the data source or destination, such as an unopenable file, a disconnected socket, or a full disk. Some errors are caused by syntactically invalid JSON content. Others occur when the JSON is valid but cannot be converted into the Java type requested by the application.

These three error groups require different handling. An I/O error may indicate an environmental issue or a transient connection problem; a syntax error usually indicates that the payload is not valid JSON; a type mapping error usually indicates that the JSON structure or value does not match the Java model, or that the Java model is not configured properly. Lumping everything into a single generic error makes it easy for the application to retry inappropriately, return the wrong HTTP status, log insufficient diagnostic information, or hide programming bugs.

An important detail when using Jackson is that JSON exceptions typically reside in the `IOException` inheritance hierarchy. Therefore, you cannot simply catch `IOException` and conclude that every error is a file or network read failure. You must catch specific Jackson exception types first, and then handle the remaining `IOException` cases.

## 1. The three layers where errors can occur

A JSON reading flow typically consists of three stages:

~~~text
Data source
   |
   v
Read bytes / characters
   |
   |  I/O error
   v
JsonParser parses syntax
   |
   |  JSON syntax error
   v
Databind maps tokens to Java types
   |
   |  Type mapping error
   v
Java object
~~~

For example, with the call:

~~~java
User user = mapper.readValue(inputStream, User.class);
~~~

Jackson needs to read data from `inputStream`, parse the content into tokens, and assign the tokens to the properties of `User`. An exception can occur at any step:

- Unable to read `inputStream`: I/O error.
- Encountering commas, braces, or escapes that violate JSON rules: syntax error.
- Valid JSON, but an object is sent for an `int` property: type mapping error.
- Valid JSON, but the `User` class has no suitable creator: type definition error.

When writing JSON, error groups also appear:

- Unable to write to `OutputStream`: I/O error.
- The generator cannot produce valid tokens or a serializer calls the generator in an invalid state: JSON generation error.
- A serializer cannot map a Java value: mapping/serialization error.

Not every error occurring within the same `readValue` or `writeValue` call shares the same root cause. Classify them by the layer where they arise.

## 2. IOException does not mean a pure I/O error

In Jackson 2.x, JSON-related exceptions are built on Jackson's exception hierarchy and are related to `IOException`. Some important types include:

| Exception | Primary Group | Meaning |
|---|---|---|
| IOException | I/O | Error from the data source or destination, or an I/O error not specifically classified by Jackson |
| JsonParseException | Syntax/token reading | Content cannot be parsed according to JSON syntax |
| JsonEOFException | Syntax/token reading | Input ended unexpectedly while the parser was still expecting required content |
| JsonMappingException | Databind | Error when mapping between JSON and Java types |
| MismatchedInputException | Databind | Input token or structure does not match the target type |
| InvalidDefinitionException | Databind/configuration | Jackson cannot use the type definition or serializer/deserializer configuration |
| UnrecognizedPropertyException | Databind | Encountered a property not recognized by the Java type when configuration does not allow ignoring it |
| InvalidFormatException | Databind | Value has a format that cannot be converted to the target type, such as an enum or number |
| InvalidTypeIdException | Databind/polymorphism | Type id cannot be resolved to a valid subtype |
| JsonGenerationException | JSON generation | Error while generating JSON tokens |

Both `JsonParseException` and `JsonMappingException` can be caught using specific Jackson types before catching `IOException`. If you only write:

~~~java
catch (IOException e) {
    // ...
}
~~~

then file read errors, JSON syntax errors, and type mapping errors can all enter the same branch. This removes the ability to distinguish root causes.

An easy rule to remember:

1. Catch specialized Jackson exceptions first.
2. Catch the general `JsonProcessingException` if needed.
3. Catch the remaining `IOException` for actual I/O errors.

This order matters because Jackson exceptions also belong to the exception hierarchy that can be declared under `IOException`.

## 3. What is an I/O error?

An I/O error occurs when the application cannot read from the data source or write to the data destination. Jackson does not control the full lifecycle of files, sockets, streams, or devices.

Examples when reading:

- File does not exist.
- Process does not have permission to read the file.
- Path points to a directory instead of a file.
- Network socket is reset.
- Connection times out.
- Stream has already been closed or consumed by another component.
- Storage device encounters an error.

Examples when writing:

- No permission to create the file.
- Disk is out of space.
- Socket closes while writing the response.
- Remote server disconnects.
- `OutputStream` is already closed.

Possible exceptions include `FileNotFoundException`, `NoSuchFileException`, `AccessDeniedException`, `SocketTimeoutException`, `SocketException`, `EOFException`, or a general `IOException`. The exact type depends on the data source and operating system.

Example of opening a file:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    User user = mapper.readValue(input, User.class);
}
~~~

If `path` does not exist, `Files.newInputStream` may throw `NoSuchFileException` before Jackson begins parsing JSON. This is a source access error, not a syntax error.

## 4. What is a JSON syntax error?

A syntax error occurs when the parser encounters content that does not conform to the JSON grammar accepted by Jackson.

Invalid JSON:

~~~json
{
  "name": "Mai",
  "age": 25,
}
~~~

A trailing comma after the last element is invalid in standard JSON. Unless the parser enables an extension allowing trailing commas, it will report a parse error.

Other cases:

~~~json
{ name: "Mai" }
~~~

The field name is not enclosed in double quotes according to standard JSON syntax.

~~~json
{
  "name": "Mai
}
~~~

Unterminated string.

~~~json
{
  "message": "Line 1
Line 2"
}
~~~

Raw newline characters inside a JSON string are invalid; they must be escaped as a newline sequence.

~~~json
{
  "value": 12x
}
~~~

Invalid number token.

~~~json
{
  "path": "C:\new\file"
}
~~~

Certain escape sequences in strings are invalid if not written according to JSON rules. For example, a backslash must be escaped when representing a literal backslash character.

Jackson usually reports `JsonParseException` or a related subtype when the parser cannot continue. The exception usually includes the error location to find the line and column.

## 5. JsonParseException and JsonEOFException

`JsonParseException` is a common exception when Jackson Core cannot parse JSON content. Example:

~~~java
String json = """
    {
      "name": "Mai",
      "age": 25,
    }
    """;

try {
    mapper.readValue(json, User.class);
} catch (JsonParseException e) {
    System.out.println(e.getOriginalMessage());
}
~~~

`JsonEOFException` indicates that the parser encountered an unexpected end of input while the current structure or token was not yet complete. Example:

~~~json
{
  "name": "Mai",
  "address": {
    "city": "Da Nang"
~~~

The object is not closed. The parser reached the end of the source while still waiting for closing structure delimiters.

In some Jackson versions, `JsonEOFException` is a subtype of `JsonParseException`. You can catch `JsonParseException` to handle syntax errors and unexpected EOF together; catch `JsonEOFException` separately only when the application needs to distinguish truncated input from other grammar errors.

Note that EOF in JSON does not always prove the producer sent an invalid payload. If JSON arrives over the network, a mid-stream dropped connection can also cause the parser to see a byte stream ending prematurely. From the parser's perspective, it is incomplete input; operationally, you need to check `Content-Length`, framing, checksums, or protocol state to determine whether it was a transport error.

## 6. What is a type mapping error?

A mapping error occurs when JSON has been parsed into valid tokens, but Jackson cannot convert those tokens into a Java object given the target type and current configuration.

Valid JSON example:

~~~json
{
  "name": "Mai",
  "age": {
    "value": 25
  }
}
~~~

If the Java class declares:

~~~java
public class User {
    private String name;
    private int age;

    // Getter and setter
}
~~~

The JSON above is syntactically valid, but `age` is an object whereas Java requires `int`. Jackson may throw `MismatchedInputException`.

Another example is an enum:

~~~java
public enum Role {
    USER,
    ADMIN
}
~~~

JSON:

~~~json
{
  "role": "SUPERUSER"
}
~~~

Without configuration to handle unknown enum values, Jackson may throw `InvalidFormatException` or a corresponding mapping error.

A mapping error does not necessarily mean the JSON syntax is invalid. The JSON can be completely valid yet fail to match the Java type contract.

## 7. MismatchedInputException

`MismatchedInputException` is a form of `JsonMappingException` used when the input does not match the data type Jackson is trying to construct.

Common examples:

- A JSON object is provided for an integer property.
- A JSON array is provided for a property that accepts only a single object.
- A JSON string is provided for a type without a suitable coercion path.
- Nested structures do not match the property type.
- Input has no value, yet the target requires a mandatory value under the current configuration.

Example:

~~~java
public class Request {
    private List<String> tags;
}
~~~

JSON:

~~~json
{
  "tags": {
    "first": "java"
  }
}
~~~

The `tags` property expects an array/list, but the input supplies an object. This is a structural mismatch.

It can be caught separately:

~~~java
try {
    Request request = mapper.readValue(json, Request.class);
} catch (MismatchedInputException e) {
    // Input JSON does not match the target type
}
~~~

`MismatchedInputException` is useful when returning validation or bad request errors. However, do not assume every `JsonMappingException` is a client error. Some mapping errors originate from server configuration.

## 8. InvalidDefinitionException

`InvalidDefinitionException` usually indicates that Jackson cannot use the type definition or mapping configuration. This is typically a bug in the application, Java model, or configuration, rather than simply a bad client payload.

Examples:

- No suitable constructor/factory to instantiate an immutable type.
- No serializer for a type that Jackson does not know how to write.
- Conflicting creator or property configuration.
- An abstract type or interface without subtype information or a required instantiation mechanism.
- Annotation configuration that prevents Jackson from determining how to map.

Example class:

~~~java
public class ImmutableUser {
    private final String name;

    public ImmutableUser(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
~~~

Depending on configuration, Jackson version, and constructor metadata, Jackson may not know how to instantiate `ImmutableUser` when reading JSON. `JsonCreator` and `JsonProperty` may be needed:

~~~java
public class ImmutableUser {
    private final String name;

    @JsonCreator
    public ImmutableUser(
            @JsonProperty("name") String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
~~~

If the error is `InvalidDefinitionException`, check the Java type, annotations, modules, and mapper configuration. Simply asking the client to resend JSON usually will not resolve it.

## 9. UnrecognizedPropertyException

`UnrecognizedPropertyException` occurs when JSON contains a property that the Java type does not recognize and the mapper is configured to reject unknown properties.

Example class:

~~~java
public class User {
    private String name;
    // No age property
}
~~~

JSON:

~~~json
{
  "name": "Mai",
  "age": 25
}
~~~

If `FAIL_ON_UNKNOWN_PROPERTIES` is enabled, Jackson may throw `UnrecognizedPropertyException`.

The application can choose a policy:

- Reject unknown fields to detect schema mismatches.
- Ignore unknown fields to support producers adding data that the consumer does not yet use.
- Collect extension fields into a `Map` or `JsonNode` if the contract allows it.

Example of ignoring unknown fields:

~~~java
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

Or apply it only to a single class:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public class User {
    private String name;
}
~~~

Do not disable `FAIL_ON_UNKNOWN_PROPERTIES` globally just to bypass one specific error if other APIs require strict schema checking. You can use annotations or a dedicated mapper for contracts that need tolerant parsing.

## 10. InvalidFormatException

`InvalidFormatException` is a mapping error when the input value has a form or content that cannot be converted into the target type.

Example:

~~~java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
~~~

JSON:

~~~json
{
  "status": "SHIPPED"
}
~~~

If `SHIPPED` is not in the enum and there is no fallback configuration, Jackson may throw `InvalidFormatException`.

Another case:

~~~json
{
  "quantity": "many"
}
~~~

If `quantity` is an `int` and coercion cannot convert the string `"many"` into a number, Jackson reports a format/mapping error.

Do not rely on all default coercions. Jackson may accept certain numeric strings or convert scalars depending on configuration. If the contract requires strictness, configure coercion and validation explicitly.

## 11. InvalidTypeIdException

With polymorphic JSON, Jackson needs a type id to select the subtype. If the type id is unknown or unconfigured, `InvalidTypeIdException` can occur.

Example:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
})
public abstract class Payment {
}
~~~

JSON:

~~~json
{
  "kind": "crypto",
  "amount": 1000
}
~~~

If `crypto` is not a registered subtype, Jackson cannot select the corresponding Java class. This is a polymorphic mapping error, not a JSON syntax error.

When troubleshooting this error, check:

- Did the producer send the type id spelled correctly?
- Was the subtype declared via `JsonSubTypes`, `JsonTypeName`, or `registerSubtypes`?
- Are the producer and consumer using the same schema version?
- Is there an intentional `defaultImpl` or unknown subtype policy?

Do not allow clients to send arbitrary class names for automatic class loading just to avoid type id errors.

## 12. ValueInstantiationException

`ValueInstantiationException` appears when Jackson has determined how to construct a type, but the constructor or factory method throws an error during object instantiation.

Example:

~~~java
public class Age {
    private final int value;

    @JsonCreator
    public Age(@JsonProperty("value") int value) {
        if (value < 0) {
            throw new IllegalArgumentException("Age must not be negative");
        }
        this.value = value;
    }
}
~~~

JSON:

~~~json
{
  "value": -1
}
~~~

The JSON is valid and the value can map to `int`, but the constructor rejects the data based on a business invariant. Jackson may wrap the instantiation error in `ValueInstantiationException` or an equivalent `JsonMappingException`.

When catching this error, inspect the cause to understand which condition failed inside the constructor/factory. Do not return stack traces or internal constructor details directly to the client.

## 13. JSON generation errors when writing

When serializing, Jackson can fail at two layers:

1. Databind cannot convert a Java object into a JSON structure.
2. The generator cannot produce valid JSON tokens or cannot write tokens to the output.

Example serializer:

~~~java
public class UnsafeValueSerializer extends JsonSerializer<String> {

    @Override
    public void serialize(
            String value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeEndObject();
    }
}
~~~

The serializer calls `writeEndObject()` when no corresponding object is open. The generator may report `JsonGenerationException` due to an invalid token state.

Meanwhile, if the output stream is closed or the socket is disconnected while the generator writes, Jackson may receive an `IOException` from the write destination.

Example:

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    mapper.writeValue(output, response);
}
~~~

If write permission is denied or the disk is full, the error belongs to the I/O layer. If the serializer logic is wrong, the error may belong to the mapping or generation layer.

## 14. JsonProcessingException as a useful common class

`JsonProcessingException` is a common base exception class for many JSON processing errors. It is useful when an application layer wants to report that a JSON operation failed without distinguishing details right at that point.

Example:

~~~java
try {
    return mapper.readValue(json, User.class);
} catch (JsonProcessingException e) {
    throw new InvalidPayloadException("Cannot read user JSON", e);
}
~~~

However, if you need to decide retries, HTTP statuses, or logging behavior, catch more specific types:

- `JsonParseException` for syntax.
- `JsonMappingException` for mapping.
- `InvalidDefinitionException` for configuration/type definition.
- Remaining `IOException` for source/destination I/O.

`JsonProcessingException` usually holds a message and location, though not all subclasses provide the same path details. For mapping exceptions, use `JsonMappingException` to retrieve the path.

## 15. Correct exception catch order

Because Jackson exceptions inherit from `IOException`, placing a broad catch first can swallow more specific branches.

Incorrect example:

~~~java
try {
    User user = mapper.readValue(input, User.class);
} catch (IOException e) {
    log.error("I/O error", e);
} catch (JsonParseException e) {
    // Never reached
}
~~~

The compiler will report that the later branch cannot catch an exception already caught by the parent branch, or the classification logic will be wrong depending on the specific hierarchy.

Classification pattern:

~~~java
try {
    User user = mapper.readValue(input, User.class);
    return user;
} catch (JsonMappingException e) {
    // JSON was read but could not be mapped to the Java type
    handleMappingError(e);
} catch (JsonParseException e) {
    // Parser could not read JSON syntax
    handleSyntaxError(e);
} catch (JsonProcessingException e) {
    // Other JSON processing error not classified separately
    handleJsonProcessingError(e);
} catch (IOException e) {
    // Remaining I/O error from the data source
    handleIoError(e);
}
~~~

`JsonMappingException` and `JsonParseException` are specific branches of JSON processing errors; they must be caught before the general `JsonProcessingException` and `IOException`.

If the application uses a Jackson version with additional specific classes such as `StreamReadException` or `DatabindException`, they can be used in the catch design. The pattern above still separates the two primary groups across many Jackson 2.x versions.

## 16. How reading from String differs from reading from InputStream

When reading from a `String`:

~~~java
User user = mapper.readValue(jsonString, User.class);
~~~

The data source is already in memory. The errors of concern are typically syntax and mapping. File/socket I/O errors are not part of reading this `String`, even though the method signature declares exceptions per Jackson's API.

When reading from an `InputStream`:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    User user = mapper.readValue(input, User.class);
}
~~~

In addition to syntax and mapping errors, the operation can fail while reading the source. `Files.newInputStream` can also throw an error before the parser is created.

Therefore, if accurate classification is required, separate opening the source from parsing:

~~~java
InputStream input;
try {
    input = Files.newInputStream(path);
} catch (IOException e) {
    throw new SourceAccessException("Cannot open input file", e);
}

try (input) {
    return mapper.readValue(input, User.class);
} catch (JsonMappingException e) {
    throw new InvalidPayloadException("JSON does not match User", e);
} catch (JsonParseException e) {
    throw new InvalidPayloadException("Malformed JSON", e);
} catch (IOException e) {
    throw new SourceReadException("Cannot read JSON source", e);
}
~~~

Separating source opening clearly distinguishes an unopenable file from file contents that are not valid JSON.

## 17. Reading from a file: complete classification example

~~~java
public User readUser(Path path) {
    final InputStream input;

    try {
        input = Files.newInputStream(path);
    } catch (NoSuchFileException e) {
        throw new SourceAccessException(
            "Input file does not exist: " + path,
            e
        );
    } catch (AccessDeniedException e) {
        throw new SourceAccessException(
            "No permission to read input file: " + path,
            e
        );
    } catch (IOException e) {
        throw new SourceAccessException(
            "Cannot open input file: " + path,
            e
        );
    }

    try (input) {
        return mapper.readValue(input, User.class);
    } catch (JsonMappingException e) {
        throw new InvalidPayloadException(
            "Input JSON does not match User",
            e
        );
    } catch (JsonParseException e) {
        throw new InvalidPayloadException(
            "Input is not valid JSON",
            e
        );
    } catch (IOException e) {
        throw new SourceReadException(
            "I/O failure while reading input",
            e
        );
    }
}
~~~

Application exceptions like `SourceAccessException`, `InvalidPayloadException`, and `SourceReadException` should be defined according to the project's architecture. This example illustrates preserving the cause so upper layers can log or decide how to handle it.

If an error occurs while closing the stream, try-with-resources can also produce an `IOException`. Consider both primary and suppressed exceptions when diagnosing. Do not completely ignore resource-closing errors in critical file-processing flows.

## 18. Classifying errors when writing JSON to a file

When writing, distinguish mapping/generation errors from destination I/O errors:

~~~java
public void writeReport(Path path, Report report) {
    try (OutputStream output = Files.newOutputStream(path)) {
        mapper.writeValue(output, report);
    } catch (JsonMappingException e) {
        throw new SerializationFailure(
            "Cannot map Report to JSON",
            e
        );
    } catch (JsonGenerationException e) {
        throw new SerializationFailure(
            "Cannot generate valid JSON output",
            e
        );
    } catch (JsonProcessingException e) {
        throw new SerializationFailure(
            "JSON serialization failed",
            e
        );
    } catch (IOException e) {
        throw new DestinationWriteException(
            "Cannot write report file",
            e
        );
    }
}
~~~

The specific exception types may vary depending on the Jackson version and serializer. The goal is to preserve the classification:

- Mapping error: the Java object cannot be serialized under the current configuration.
- Generation error: the JSON token sequence cannot be generated given the generator state.
- I/O error: output cannot be written to the destination.

In practice, `JsonMappingException` can also be used for some errors occurring during serialization. Do not rely solely on the method name `writeValue` to conclude an error is I/O.

## 19. Diagnosing syntax error locations with JsonLocation

`JsonParseException` usually provides the location where the parser detected the error. You can retrieve:

- Line via `getLineNr()`.
- Column via `getColumnNr()`.
- Byte offset via `getByteOffset()` when available.
- Character offset via `getCharOffset()` when available.

Example:

~~~java
catch (JsonParseException e) {
    JsonLocation location = e.getLocation();

    if (location != null) {
        log.warn(
            "Malformed JSON at line {}, column {}, byte offset {}",
            location.getLineNr(),
            location.getColumnNr(),
            location.getByteOffset()
        );
    }

    throw e;
}
~~~

The location is the point where the parser detected it could not continue, not necessarily the very first character causing the issue. For instance, a missing opening or closing brace may only be detected when the parser reaches EOF.

With `InputStream`, byte offset is typically useful. With `Reader`/`String`, character offset may be more appropriate. Do not assume every source provides both byte offset and character offset completely.

## 20. Diagnosing property paths with JsonMappingException

`JsonMappingException` can store the path from the root to the failing property. Example:

~~~json
{
  "customer": {
    "addresses": [
      {
        "city": "Ha Noi"
      },
      {
        "city": {
          "name": "Da Nang"
        }
      }
    ]
  }
}
~~~

If the `city` property in the second element expects a `String` but the JSON supplies an object, the mapping error can contain a path similar to:

~~~text
customer.addresses[1].city
~~~

You can retrieve the information:

~~~java
catch (JsonMappingException e) {
    String path = e.getPathReference();
    List<JsonMappingException.Reference> references = e.getPath();

    log.warn(
        "Mapping failed at path {}: {}",
        path,
        e.getOriginalMessage()
    );
}
~~~

`Reference` can describe a field name or the index of a collection element. Using `pathReference` is often convenient for logging; use `getPath()` when building a detailed structured error for an API.

## 21. Extracting field names and indices from mapping paths

Each `JsonMappingException.Reference` can contain:

- The field name if the error is in a bean property.
- The index if the error is in an array/list element.
- The object or type containing the property in certain contexts.

Example:

~~~java
for (JsonMappingException.Reference reference : e.getPath()) {
    if (reference.getFieldName() != null) {
        System.out.println("Field: " + reference.getFieldName());
    }
    if (reference.getIndex() >= 0) {
        System.out.println("Index: " + reference.getIndex());
    }
}
~~~

You can use the path to build a clear message such as `"addresses[1].city must be a string"`. However, do not include internal class names, packages, secret values, or stack traces in public responses.

## 22. getOriginalMessage() and getMessage()

`JsonProcessingException` provides message information. Two common methods are:

- `getOriginalMessage()`: the original message text of the exception.
- `getMessage()`: the message that may include location or path information depending on the implementation.

Example:

~~~java
catch (JsonProcessingException e) {
    log.warn("JSON processing failed: {}", e.getOriginalMessage());
    log.debug("Full Jackson detail", e);
}
~~~

With `JsonMappingException`, `getMessage()` may already include the path. With `JsonParseException`, `getMessage()` usually includes the location. When logging, avoid concatenating messages multiple times so the same location does not appear repeatedly.

## 23. Distinguishing syntax errors from mapping errors in practice

Both JSON snippets below appear problematic, yet they belong to two different layers.

Syntax error:

~~~json
{
  "name": "Mai",
  "age": 25,
~~~

The object is not closed. The parser cannot produce a complete token stream and reports a parse/EOF error.

Mapping error:

~~~json
{
  "name": "Mai",
  "age": {
    "years": 25
  }
}
~~~

This JSON is syntactically valid. However, if `age` in Java is an `int`, an object structure cannot be mapped to an integer.

This distinction helps locate the right place to fix:

- Parse error: fix the payload producer or data transport stream.
- Mapping error: align the schema with Java types, update the DTO, or configure coercion intentionally.

## 24. Do not treat every mapping error as a client error

A request may cause `MismatchedInputException` because the client sent the wrong type. However, `InvalidDefinitionException` usually indicates the server could not prepare the Java type. `ValueInstantiationException` may stem from data violating an invariant or from an error inside a constructor.

They can be grouped at the application layer:

| Mapping error type | Common cause | Operational handling |
|---|---|---|
| MismatchedInputException | JSON structure/type does not match DTO | Usually a payload error; return 400 if from a request |
| UnrecognizedPropertyException | Unknown field, schema drift | Follow strict/tolerant policy |
| InvalidFormatException | Value cannot be converted | Usually a payload error |
| InvalidTypeIdException | Unknown type discriminator | Schema/version error or payload error |
| InvalidDefinitionException | Invalid DTO or Jackson configuration | Usually a server error; fix code/config |
| ValueInstantiationException | Constructor/factory rejected value or threw error | Inspect cause and validation rules |

This is a guideline, not an absolute HTTP rule. The same exception can arise when reading an internal file, a broker message, or a client request. Consider the data source and the producer's responsibility.

## 25. I/O errors and retries

Retries are only appropriate for potentially transient errors. Examples:

- Socket timeout when calling an upstream service.
- Connection reset during a transfer.
- A temporary recoverable storage error.

Do not retry a syntactically invalid JSON payload multiple times with the same content. Parse errors are generally deterministic; retrying will not make a missing brace magically appear.

Similarly, a mapping error caused by `age` being an object instead of a number will keep occurring when resending the same payload. You need to fix the producer, schema, or DTO.

Guideline table:

| Error group | Auto-retry? | Reason |
|---|---|---|
| Transient timeout | Possible, with limits and backoff | Source may recover |
| Connection reset | Possible, depending on idempotency and protocol | Connection can be re-established |
| File not found | Usually no | Retrying will not create the file |
| Permission denied | No | Permissions or configuration must be fixed |
| Malformed JSON | No | Input content remains invalid |
| Mismatched input | No | Payload still does not match the type |
| Invalid type id | No, unless consumer is awaiting an intentional schema rollout | Subtypes need synchronization |
| InvalidDefinitionException | No | Configuration or model must be fixed |

If retrying a write operation, consider whether the operation is idempotent. A write attempt may have sent partial data before the connection dropped; resending could create duplicate records or append JSON onto stale output.

## 26. EOF from a network source: syntax or I/O?

This is an easily confused case. Suppose the producer sends JSON:

~~~json
{
  "name": "Mai",
  "age": 25
}
~~~

But the connection drops after:

~~~text
{"name":"Mai","age":
~~~

The parser may see an input ending midway and report `JsonEOFException`/`JsonParseException`. From a grammar standpoint, the JSON is incomplete. From a system standpoint, the root cause may be truncated transport.

To distinguish, information outside the parser is required:

- `Content-Length` exchanged by the HTTP client/server.
- Whether chunked transfer framing terminated properly.
- Checksums or message length in a broker protocol.
- Expected file size or upload metadata.
- Connection status and transport logs.

Do not classify every `JsonEOFException` as a user error. If data arrives over the network and there is evidence the body was cut off, you can record it as a transport failure / truncated payload at the integration layer, even though the final exception is a parse exception.

## 27. Handling HTTP errors in REST APIs

An API can map errors by source and error category:

| Scenario | HTTP status often considered |
|---|---|
| Request body has invalid JSON syntax | 400 Bad Request |
| Valid JSON syntax but does not match DTO | 400 Bad Request |
| Client sent invalid type id | 400 Bad Request |
| DTO or serializer misconfigured on server | 500 Internal Server Error |
| Failed to read upstream service due to timeout | 502/503/504 depending on gateway role and cause |
| Client closed connection while server was writing response | Usually no longer possible to send a complete error response |

Do not return 500 for every `JsonProcessingException` when the error is clearly due to an invalid request body. Conversely, do not return 400 for an `InvalidDefinitionException` caused by missing server creator configuration.

In Spring MVC, JSON request errors can be handled via an exception handler:

~~~java
@RestControllerAdvice
public class JsonErrorHandler {

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ApiError> handleUnreadable(
            HttpMessageNotReadableException exception) {

        Throwable cause = exception.getMostSpecificCause();
        String message = "Request body is invalid";

        if (cause instanceof JsonParseException parseException) {
            JsonLocation location = parseException.getLocation();
            if (location != null) {
                message = "Malformed JSON at line "
                    + location.getLineNr()
                    + ", column "
                    + location.getColumnNr();
            }
        } else if (cause instanceof JsonMappingException mappingException) {
            message = "Request fields do not match the expected structure";
        }

        return ResponseEntity.badRequest()
            .body(new ApiError("INVALID_JSON", message));
    }
}
~~~

This is an illustrative example. In Spring, exceptions can be wrapped in multiple layers and the specific cause is not necessarily the immediate cause. Walk the cause chain or use the information in `HttpMessageNotReadableException` safely.

If the cause is an `InvalidDefinitionException` due to server configuration, do not always return 400. Classify configuration errors separately to return 500 and log at the error level.

## 28. Cause chains help locate the root cause

Jackson or frameworks may wrap the underlying exception. Example:

~~~text
HttpMessageNotReadableException
  caused by JsonMappingException
    caused by IllegalArgumentException
~~~

Looking only at the outermost exception can miss an internal constructor or converter error.

You can traverse the cause chain:

~~~java
static Throwable rootCause(Throwable error) {
    Throwable current = error;
    while (current.getCause() != null
            && current.getCause() != current) {
        current = current.getCause();
    }
    return current;
}
~~~

The root cause does not always contain the most complete information. `JsonMappingException` may contain a more useful path than the innermost cause. When diagnosing, preserve both the Jackson exception and the cause chain:

~~~java
log.warn(
    "Mapping failed at {}: {}",
    mappingException.getPathReference(),
    mappingException.getOriginalMessage(),
    mappingException
);
~~~

## 29. Safe logging when JSON contains sensitive data

When an error occurs, do not log the entire request body by default. JSON may contain:

- Passwords.
- Access tokens or refresh tokens.
- Account numbers, payment details.
- Addresses, phone numbers, or emails.
- Personal information or confidential business data.

Log information sufficient for diagnosis:

- Correlation/request ID.
- Endpoint name or message type.
- Target Java type.
- Exception type.
- `JsonLocation` if available.
- `JsonMappingException` path if available.
- Sanitized error code or message.

If payloads must be stored to reproduce errors, use a secure store, masking, or controlled sampling according to data policies. Do not send raw payloads into application logs by default.

## 30. Do not return Jackson stack traces to clients

`JsonMappingException` messages may contain class names, internal properties, packages, or configuration details. Stack traces can expose system structure.

Avoid:

~~~java
return ResponseEntity.badRequest()
    .body(exception.getMessage());
~~~

Return a stable error code and message:

~~~json
{
  "code": "INVALID_JSON",
  "message": "Request body does not match the expected format"
}
~~~

Details such as path, location, and cause can be recorded in internal logs after stripping sensitive data. If you want to return field errors to the client, map the path to field names published in the API contract and omit internal class details.

## 31. Identifying whether an error occurred at open, parse, or bind

One way to organize code for clear classification is separating the steps:

~~~java
InputStream openSource(Path path) throws IOException {
    return Files.newInputStream(path);
}

JsonNode parseTree(InputStream input) throws IOException {
    return mapper.readTree(input);
}

User bind(JsonNode tree) throws JsonProcessingException {
    return mapper.treeToValue(tree, User.class);
}
~~~

Processing flow:

~~~java
try (InputStream input = openSource(path)) {
    JsonNode tree;
    try {
        tree = parseTree(input);
    } catch (JsonParseException e) {
        throw new InvalidJsonSyntaxException(e);
    }

    try {
        return bind(tree);
    } catch (JsonMappingException e) {
        throw new InvalidJsonShapeException(e);
    }
}
~~~

This example uses `JsonNode` as a boundary between parsing and binding. It can aid diagnosis or schema inspection, though keep in mind the tree model holds the entire JSON tree in memory. For very large files, a streaming parser may be more suitable.

If you do not need to separate parsing and binding, a single `readValue` call is usually cleaner. Splitting stages is only worthwhile when the application needs to observe, validate, or handle errors separately at each step.

## 32. Using JsonParser to distinguish token reading errors from mapping errors

With Jackson Core, you can parse tokens without mapping to a DTO:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(input)) {
    while (parser.nextToken() != null) {
        // Process tokens
    }
}
~~~

If the parser throws `JsonParseException`, the error occurred while reading syntax/tokens. If the parser finishes reading successfully but Databind fails when creating `User`, the issue belongs to mapping.

Example:

~~~java
JsonNode tree = mapper.readTree(json);
User user = mapper.treeToValue(tree, User.class);
~~~

If `readTree` fails due to malformed JSON, the parse error occurs in the first step. If `readTree` succeeds but `treeToValue` fails because `age` is an object while Java expects `int`, the mapping error occurs in the second step.

However, there is no need to parse into a tree just to classify errors in every case. `JsonParser` and Databind already provide distinct exceptions; splitting steps adds memory and processing overhead.

## 33. Charset and encoding errors

JSON data is typically transmitted in UTF-8. If a byte stream is decoded with the wrong charset, garbled characters or parse errors can occur.

Example:

~~~java
try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    User user = mapper.readValue(reader, User.class);
}
~~~

When using a `Reader`, the application is responsible for choosing the charset when constructing the `Reader`. When passing an `InputStream`, Jackson can detect encoding per JSON rules and BOM, though the protocol/data source should still specify encoding clearly.

Some charset errors may be reported as `CharacterCodingException` or `IOException` from the reader; other data may decode into unexpected characters and subsequently trigger `JsonParseException`. Therefore, verify the header/content type, source charset, and how the `Reader` is constructed.

Do not fix JSON by arbitrarily replacing invalid characters, as this can alter business data or mask producer encoding bugs.

## 34. Errors due to coercion configuration

Jackson may allow certain conversions between JSON scalars and Java types. For example, the string `"123"` might be converted to an integer depending on coercion settings.

This means a payload of an undesired type might not raise an exception. If the contract requires strict types, configure coercion appropriately or validate tokens before binding.

Jackson provides `CoercionConfig` in newer versions to adjust behavior by logical type and input shape. Specific configuration examples depend on the Jackson version; check the API of the dependency in use.

When diagnosing:

- Seeing no exception does not guarantee the payload matches the contract.
- Distinguish successful parsing, successful coercion, and successful business validation.
- Test valid values, coercible values, and values that should be rejected.

## 35. Does enabling/disabling FAIL_ON_UNKNOWN_PROPERTIES change the error type?

Yes. When `FAIL_ON_UNKNOWN_PROPERTIES` is enabled, an unknown field can lead to `UnrecognizedPropertyException`. When disabled, Jackson ignores that field and no mapping exception is thrown for that specific field.

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

ObjectMapper tolerantMapper = JsonMapper.builder()
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

Two mappers can read the same JSON and produce different results. A strict mapper helps detect schema drift; a tolerant mapper supports compatibility when producers add fields that do not affect the consumer.

This is a contract decision, not merely a decision to reduce error logs. If disabling the feature, make sure unknown fields are not required fields or important data being silently dropped.

## 36. Distinguishing mapping errors from business validation

Jackson handles converting JSON into Java types. It does not replace full business validation.

Example:

~~~java
public class TransferRequest {
    private BigDecimal amount;
    private String destination;
}
~~~

JSON:

~~~json
{
  "amount": -100,
  "destination": "ACC-001"
}
~~~

The JSON is valid and can map to `TransferRequest`. However, a negative `amount` may violate transfer rules. This is a business validation error, not a syntax or mapping error.

Distinction:

| Layer | Question | Example |
|---|---|---|
| I/O | Can data be read/written? | Unreadable file |
| Parse | Is the content valid JSON syntax? | Missing closing brace |
| Mapping | Can tokens be converted to Java types? | Object into `int` |
| Validation | Is the value valid by business rules? | Negative amount |

Do not catch `JsonMappingException` to handle all validation errors. Use Bean Validation or service-level business rules after the DTO is constructed.

## 37. Avoid swallowing exceptions and returning an empty object

An anti-pattern is catching every exception and returning an empty DTO:

~~~java
try {
    return mapper.readValue(json, User.class);
} catch (Exception e) {
    log.warn("Invalid JSON");
    return new User();
}
~~~

This turns source errors, syntax errors, mapping errors, and programming bugs into a default object. The system may continue processing bad data unknowingly.

Return a typed error or translate it into a business exception with a cause:

~~~java
try {
    return mapper.readValue(json, User.class);
} catch (JsonParseException | JsonMappingException e) {
    throw new InvalidUserPayloadException(
        "Cannot decode user payload",
        e
    );
}
~~~

The remaining `IOException` should be handled at the data source/destination management layer. Do not turn a file read error into an empty `User`.

## 38. Creating a unified error structure at the application layer

An application can standardize Jackson exceptions into internal error types:

~~~java
public class InvalidJsonSyntaxException extends RuntimeException {
    public InvalidJsonSyntaxException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class JsonTypeMismatchException extends RuntimeException {
    public JsonTypeMismatchException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class JsonConfigurationException extends RuntimeException {
    public JsonConfigurationException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class JsonSourceException extends RuntimeException {
    public JsonSourceException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

The Jackson adapter layer translates exceptions:

~~~java
public User decode(InputStream input) {
    try {
        return mapper.readValue(input, User.class);
    } catch (InvalidDefinitionException e) {
        throw new JsonConfigurationException(
            "User mapping is not configured correctly",
            e
        );
    } catch (JsonMappingException e) {
        throw new JsonTypeMismatchException(
            "JSON does not match User",
            e
        );
    } catch (JsonParseException e) {
        throw new InvalidJsonSyntaxException(
            "Malformed JSON input",
            e
        );
    } catch (JsonProcessingException e) {
        throw new InvalidJsonSyntaxException(
            "JSON processing failed",
            e
        );
    } catch (IOException e) {
        throw new JsonSourceException(
            "Could not read JSON source",
            e
        );
    }
}
~~~

`InvalidDefinitionException` must be caught before the general `JsonMappingException` because it is a form of mapping exception yet typically indicates a definition/configuration error. If the application wants finer classification, it can also catch `InvalidTypeIdException`, `UnrecognizedPropertyException`, or `InvalidFormatException` before the general mapping branch.

## 39. Building error messages using path and location

An error response can provide sufficiently useful information without exposing internals:

~~~java
public record ApiError(
    String code,
    String message,
    String path,
    Integer line,
    Integer column
) {
}
~~~

Function to convert a mapping exception:

~~~java
ApiError toMappingError(JsonMappingException exception) {
    return new ApiError(
        "JSON_TYPE_MISMATCH",
        "A request field has an invalid type",
        exception.getPathReference(),
        null,
        null
    );
}
~~~

Function to convert a parse exception:

~~~java
ApiError toParseError(JsonParseException exception) {
    JsonLocation location = exception.getLocation();

    return new ApiError(
        "MALFORMED_JSON",
        "The request body is not valid JSON",
        null,
        location == null ? null : location.getLineNr(),
        location == null ? null : location.getColumnNr()
    );
}
~~~

For public APIs, you may omit `path` if it contains internal property names. Some APIs return only a general code and message while recording details in internal logs.

## 40. Reading cause and path without losing the original exception

When translating an exception into an internal error, always pass the cause:

~~~java
throw new InvalidJsonSyntaxException(
    "Malformed import document",
    jsonParseException
);
~~~

Do not create a new exception using only a message:

~~~java
throw new RuntimeException("JSON invalid");
~~~

Dropping the cause loses the original stack trace and error location. This makes diagnosis in production environments difficult.

If you need to attach metadata such as file name or message ID, attach it to the internal exception or log context. Do not modify Jackson's exception message by appending raw payload data.

## 41. Reading JSON from a message broker

When JSON arrives from Kafka, RabbitMQ, or another message broker, error classification must tie into the message consumption policy.

Examples:

- Malformed message body: usually a poison message; do not retry indefinitely.
- Valid JSON syntax but schema does not match consumer: may be a version mismatch or producer bug.
- Truncated message or transport error: depends on the broker and protocol; may require integrity checks.
- Mapper missing a new subtype: consumer may need an upgrade or the message may need routing to a dead-letter queue.

Do not infinitely retry a message that consistently throws `JsonParseException` or `InvalidTypeIdException`. Use a dead-letter queue, bounded retries for transient errors, and store metadata for investigation.

When logging, use the message ID, topic/queue, partition/offset, or correlation ID instead of logging the entire payload.

## 42. Reading JSON from an import file

With file imports, errors typically need to be reported by file and line:

- File does not exist or cannot be read: source access error.
- Malformed JSON: file is not syntactically valid.
- Mapping mismatch: file is valid JSON, but schema does not match the import DTO.
- Validation: values have the right type but violate business rules.

If a large file contains many records, consider streaming so faulty records can be identified and processing can continue per policy. Using `readValue` for the entire document can cause one error to fail the whole operation.

Do not automatically skip all bad records. Decide clearly whether the import is atomic (all succeed or all fail) or partial (accept valid records and report faulty ones).

## 43. I/O errors when writing HTTP responses

A server may begin serializing a response and then the client closes the connection. When that happens, the generator can encounter an `IOException` while writing to the socket.

This is not a JSON request error. The server may no longer be able to send another error response because the connection is closed.

Some frameworks log response write errors at the servlet/container layer. Do not catch this error and attempt to write another JSON error body onto the same broken output stream.

If the error occurs before the response begins sending, the framework may still select an appropriate status. If the response is already partially committed, the status and body may no longer be changeable.

## 44. Safe file writing when output can fail mid-way

When writing JSON to an important file, do not write directly to the target file and assume it will always be complete. A mid-way I/O error can leave a truncated file behind.

A common approach is writing to a temporary file, closing it successfully, and then moving it:

~~~java
Path temp = target.resolveSibling(target.getFileName() + ".tmp");

try (OutputStream output = Files.newOutputStream(temp)) {
    mapper.writeValue(output, report);
}

Files.move(
    temp,
    target,
    StandardCopyOption.REPLACE_EXISTING,
    StandardCopyOption.ATOMIC_MOVE
);
~~~

`ATOMIC_MOVE` depends on the filesystem and may not be supported in every environment. If unsupported, the application needs an appropriate fallback decision. You also need to handle and clean up the temporary file if serialization or moving fails.

This is a strategy to protect the output file against partial-write errors; it does not fix mapping or JSON generation errors.

## 45. Information to collect during diagnosis

A useful diagnostic log typically includes:

| Information | Purpose |
|---|---|
| Exception class | Distinguish parse, mapping, generation, and I/O |
| Root cause | Find deeper root causes |
| JsonLocation | Locate where the parser detected the error |
| JsonMappingException path | Identify the failing property/index |
| Target Java type | Know which type Jackson was instantiating or writing |
| Source/destination | Know whether it was a file, socket, request, or broker |
| Correlation/message ID | Link logs across components |
| Jackson version | Identify API/behavior differences |
| Mapper configuration profile | Identify relevant features/modules/mix-ins |

You do not need to include all of this information in client responses. It is primarily for internal logging and tracing.

## 46. Comprehensive example: classifying errors when reading JSON

~~~java
public final class JsonReader {

    private final ObjectMapper mapper;

    public JsonReader(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public <T> T read(InputStream input, Class<T> type) {
        try {
            return mapper.readValue(input, type);
        } catch (InvalidDefinitionException e) {
            log.error(
                "Jackson type definition is invalid for {}",
                type.getName(),
                e
            );
            throw new JsonConfigurationException(
                "JSON mapping configuration is invalid",
                e
            );
        } catch (JsonMappingException e) {
            log.warn(
                "JSON mapping failed for {} at {}: {}",
                type.getName(),
                e.getPathReference(),
                e.getOriginalMessage()
            );
            throw new JsonTypeMismatchException(
                "JSON structure does not match the expected type",
                e
            );
        } catch (JsonParseException e) {
            JsonLocation location = e.getLocation();
            log.warn(
                "Malformed JSON at {}",
                location,
                e
            );
            throw new InvalidJsonSyntaxException(
                "Input is not valid JSON",
                e
            );
        } catch (JsonProcessingException e) {
            log.warn("JSON processing failed", e);
            throw new InvalidJsonSyntaxException(
                "Could not process JSON input",
                e
            );
        } catch (IOException e) {
            log.error("I/O failure while reading JSON", e);
            throw new JsonSourceException(
                "Could not read JSON source",
                e
            );
        }
    }
}
~~~

This example illustrates:

1. `InvalidDefinitionException` is caught before the general mapping exception.
2. `JsonMappingException` is used to retrieve the path.
3. `JsonParseException` is used to retrieve the location.
4. `JsonProcessingException` acts as a fallback branch for other JSON processing errors.
5. `IOException` last represents the remaining I/O errors.

The internal exception classes and logger in the example are illustrative. In a project, adapt them to the existing framework and error policy.

## 47. Common classification mistakes

| Incorrect handling | Why it is wrong | Better approach |
|---|---|---|
| Catching `IOException` and calling everything a file error | JSON exceptions also belong to the `IOException` hierarchy | Catch `JsonMappingException`, `JsonParseException`, and `JsonProcessingException` first |
| Retrying every `JsonProcessingException` | Parse/mapping errors usually do not resolve on their own | Retry only potentially transient I/O errors |
| Returning 500 for every Jackson error | Malformed requests are usually client-side errors | Distinguish payload errors from server configuration errors |
| Returning 400 for `InvalidDefinitionException` | The server may have misconfigured the DTO/mapper | Log a server error and return an appropriate 500 |
| Logging the entire request body | May expose sensitive data | Log path, location, type, correlation ID |
| Returning stack traces to clients | Exposes internal classes/packages/config | Return a stable error code and message |
| Dropping the cause when wrapping exceptions | Loses the original cause and stack trace | Preserve the cause when creating internal exceptions |
| Swallowing exceptions and returning an empty object | Hides bad data, creates fake state | Translate to a typed error or handle failed records explicitly |
| Treating `JsonEOFException` as always client-sent invalid data | May be caused by truncated transport | Check framing, length, and connection status |
| Using mapping exceptions for business validation | The two layers have distinct responsibilities | Validate DTOs after binding |

## 48. Step-by-step diagnostic procedure

When a Jackson operation fails, investigate in order:

1. Identify whether the source or destination is a `String`, file, HTTP stream, broker, or internal stream.
2. Verify whether opening the source/destination succeeded.
3. Identify the specific exception class instead of looking only at the message.
4. If it is `JsonParseException`, read the location and check the payload/encoding.
5. If it is `JsonMappingException`, read the path, target type, and failing property.
6. If it is `InvalidDefinitionException`, check the DTO, creators, modules, and mapper configuration.
7. If it is an I/O exception, check permissions, timeouts, connections, devices, and stream lifecycle.
8. Determine whether the error is potentially transient or a deterministic payload/schema failure.
9. Choose retry, dead-letter, HTTP status, or configuration fix accordingly.
10. Log enough to reproduce without exposing sensitive raw payloads.

Decision diagram:

~~~text
Jackson operation failed
          |
          v
Exception class?
   |
   +--> JsonParseException / JsonEOFException
   |          |
   |          +--> Check JSON syntax, location, encoding,
   |               and possible payload truncation on transport
   |
   +--> JsonMappingException
   |          |
   |          +--> Check target type, path, subtype,
   |               creator, and property shape
   |
   +--> JsonGenerationException
   |          |
   |          +--> Check serializer and generator state
   |
   +--> Other IOException
              |
              +--> Check source/destination, permissions, timeout,
                   connection, and stream lifecycle
~~~

If the exception is wrapped by a framework, inspect the cause chain while retaining the path/location information from the Jackson exception.

## 49. Practical guidelines

- Distinguish I/O, parsing, mapping, generation, and business validation.
- Do not treat every `IOException` as a data source error; Jackson exceptions also belong to this hierarchy.
- Catch `JsonMappingException` and `JsonParseException` before `JsonProcessingException`/`IOException`.
- Use `InvalidDefinitionException` to identify type configuration errors.
- Use `MismatchedInputException`, `InvalidFormatException`, and `UnrecognizedPropertyException` to understand input errors.
- Use `InvalidTypeIdException` for invalid subtypes/type ids.
- Use `JsonLocation` to diagnose syntax and `JsonMappingException` path to locate properties.
- Inspect the cause chain without discarding useful Jackson information.
- Retry only potentially transient I/O errors and ensure the operation is safe to retry.
- Do not infinitely retry malformed payloads or mapping mismatches.
- Classify HTTP status codes by error source and client/server responsibility.
- Do not log sensitive raw JSON or return stack traces to clients.
- Separate business validation from Jackson binding.
- For truncated network streams, cross-check framing/length rather than looking only at the final exception.
- Check both read and write paths, because mapping/generation errors can also occur during serialization.

Properly distinguishing I/O errors, syntax errors, and type mapping errors enables the system to respond accurately to the actual root cause. I/O errors require checking the source/destination and recoverability; parse errors require checking grammar, encoding, and payload integrity; mapping errors require checking schemas, Java types, and Databind configuration. By catching exceptions in the right order, preserving path/location, and avoiding conflating server errors with client errors, Jackson diagnostics become much clearer and more reliable.
