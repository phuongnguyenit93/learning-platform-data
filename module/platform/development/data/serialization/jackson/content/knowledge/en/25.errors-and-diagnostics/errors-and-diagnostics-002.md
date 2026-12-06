# Reading Error Locations and Property Paths

When Jackson deserializes JSON into Java objects, errors can happen deep inside nested structures. A request might contain a list of orders, each with an address and multiple order lines, where a value in the innermost property cannot be converted to the target Java type. A "Cannot deserialize value" message shows that conversion failed, but it is not enough to pinpoint the exact record and field in the payload.

Jackson stores the path traversed through the object graph in databind exceptions. With `JsonMappingException`, you can read the path using `getPath()` or `getPathReference()`, and retrieve the original message with `getOriginalMessage()`. Property paths differ from syntax locations in the input: `JsonLocation` indicates the line, column, or byte/character offset; the property path indicates the fields and indices within the structure being mapped.

This lesson explains how to read both kinds of information, interpret paths for nested DTOs, lists, and maps, handle unknown property errors and custom deserializers, and normalize them into useful messages for logs or APIs.

## 1. Why read the property path?

Consider these DTOs:

~~~java
public class OrderRequest {
    private String orderId;
    private Customer customer;
    private List<OrderLine> lines;

    // Getter and setter
}

public class Customer {
    private String name;
    private Address address;

    // Getter and setter
}

public class Address {
    private String city;
    private Integer postalCode;

    // Getter and setter
}

public class OrderLine {
    private String sku;
    private Integer quantity;

    // Getter and setter
}
~~~

A payload may contain errors at multiple levels:

~~~json
{
  "orderId": "ORD-100",
  "customer": {
    "name": "An",
    "address": {
      "city": "Ho Chi Minh City",
      "postalCode": "not-a-number"
    }
  },
  "lines": [
    {
      "sku": "SKU-1",
      "quantity": 2
    },
    {
      "sku": "SKU-2",
      "quantity": "many"
    }
  ]
}
~~~

Two invalid values are located at:

- `customer.address.postalCode`
- `lines[1].quantity`

Looking only at the target class or JSON line forces the developer to search the payload manually. The property path allows Jackson to describe the branch being deserialized when the exception occurred.

Path information is helpful for logging and investigating faulty payloads, returning binding errors to API clients, identifying the index of a failing item in a batch, tracing errors from custom deserializers, and distinguishing multiple fields of the same data type.

## 2. What information does JsonMappingException store?

`JsonMappingException` is a key base exception in Jackson Databind. Many mapping errors such as wrong data types, unknown properties, or inability to instantiate an object are represented by this class or its subclasses.

Commonly used methods:

| Method | Meaning |
|---|---|
| getMessage() | Full message; usually includes the path if Jackson attached one |
| getOriginalMessage() | Original message before the path portion is appended |
| getPath() | List of path segments |
| getPathReference() | Path as a string for logging or display |
| getLocation() | Parser location in the input, if available |
| getProcessor() | Parser or generator associated with the error, if available |

Example:

~~~java
try {
    OrderRequest request = mapper.readValue(json, OrderRequest.class);
} catch (JsonMappingException ex) {
    System.err.println(ex.getOriginalMessage());
    System.err.println(ex.getPathReference());
}
~~~

The original message answers "what could Jackson not do?". The path answers "which branch was being traversed when the error occurred?". Keep both pieces of information rather than logging only a single concatenated message string.

### 2.1. getMessage() and getOriginalMessage()

`getMessage()` can include a path section added by Jackson, typically formatted as "through reference chain". Illustrative example:

~~~text
Cannot deserialize value of type java.lang.Integer from String "many":
not a valid Integer value
 at [Source: ...; line: 15, column: 19]
 (through reference chain:
 com.example.OrderRequest["lines"]->java.util.ArrayList[1]->
 com.example.OrderLine["quantity"])
~~~

The exact format depends on the Jackson version, parser, and container type. Do not write code to parse the `getMessage()` string to extract the path, because the message is diagnostic text and may change.

`getOriginalMessage()` retrieves the error description without having to strip the trailing path manually:

~~~java
String message = ex.getOriginalMessage();
String path = ex.getPathReference();
~~~

### 2.2. getPath() returns structured data

If you need to process each segment, use `getPath()`:

~~~java
List<JsonMappingException.Reference> path = ex.getPath();

for (JsonMappingException.Reference reference : path) {
    System.out.println(reference.getDescription());
}
~~~

Each `Reference` describes one step in the path, such as a property name or an array/list index. This approach is better than parsing the path string because code can distinguish fields from indices via the API.

## 3. JsonMappingException.Reference: each segment of the path

A path often passes through several types of components:

- A bean property.
- An element at a specific index in an array or collection.
- An entry in a map.
- Another nested object.

Jackson represents each step with `JsonMappingException.Reference`.

Useful methods:

| Method | Meaning |
|---|---|
| getFrom() | Object or class serving as the origin of the segment |
| getFieldName() | Property name if the segment is a field; may be null if it is an index |
| getIndex() | Index if the segment is an element; usually -1 if not an index |
| getDescription() | String description of the segment |
| toString() | Textual representation of the reference |

Example of reading each segment:

~~~java
for (JsonMappingException.Reference ref : ex.getPath()) {
    String fieldName = ref.getFieldName();
    int index = ref.getIndex();
    Object from = ref.getFrom();

    if (fieldName != null) {
        System.out.println("Field: " + fieldName);
    } else if (index >= 0) {
        System.out.println("Index: " + index);
    }

    if (from != null) {
        System.out.println("From: " + from.getClass().getName());
    }
}
~~~

Not every segment has both a field name and an index. Properties typically have a field name; collection elements typically have an index. Check for null and negative values before using them.

### 3.1. getFrom() is the source object of the segment

`getFrom()` helps identify which object or type the segment belongs to. Depending on when Jackson recorded the path, this value may be a bean instance, a class, or a related container. Do not assume it is always a fully constructed instance.

If only logging is needed, the class name is usually sufficient:

~~~java
Object from = ref.getFrom();

String sourceType;
if (from == null) {
    sourceType = "<unknown>";
} else if (from instanceof Class<?> type) {
    sourceType = type.getName();
} else {
    sourceType = from.getClass().getName();
}
~~~

Do not call `toString()` on the entire source object for logging; the object might contain sensitive data or produce a very large string.

## 4. Reading the path of nested objects

With a payload containing the branch:

~~~json
{
  "customer": {
    "address": {
      "postalCode": "not-a-number"
    }
  }
}
~~~

If `postalCode` is an `Integer`, Jackson may throw a conversion error. The logical path passes through:

~~~text
OrderRequest
  -> customer
  -> address
  -> postalCode
~~~

A displayed path reference might look close to:

~~~text
com.example.OrderRequest["customer"]->
com.example.Customer["address"]->
com.example.Address["postalCode"]
~~~

This is an illustrative example; do not depend on exact delimiters or class names in the display string. For programmatic processing, read `getPath()`.

### 4.1. Converting a path into a list of fields

You can write a helper that retrieves only field names:

~~~java
static List<String> fieldNames(JsonMappingException exception) {
    List<String> names = new ArrayList<>();

    for (JsonMappingException.Reference ref : exception.getPath()) {
        if (ref.getFieldName() != null) {
            names.add(ref.getFieldName());
        }
    }

    return names;
}
~~~

With the path from the example above, the list may be:

~~~text
["customer", "address", "postalCode"]
~~~

This helper omits indices. If the payload contains collections, preserve both fields and indices rather than concatenating only property names.

### 4.2. Not every error has a complete path

A path contains only the segments Jackson can determine during databinding. A parser error occurring before Jackson knows the target object/property may have only a location without a property path. Type configuration errors or serializer/deserializer initialization errors may also lack a path like a field binding error.

Therefore, diagnostic code should accept an empty path. Do not treat an empty path as a bug in the helper.

## 5. Reading array and collection indices

With a JSON array:

~~~json
{
  "lines": [
    {"sku": "SKU-1", "quantity": 2},
    {"sku": "SKU-2", "quantity": "many"}
  ]
}
~~~

Logical path of the failing value:

~~~text
OrderRequest
  -> lines
  -> element at index 1
  -> quantity
~~~

The string path may display:

~~~text
OrderRequest["lines"]->ArrayList[1]->OrderLine["quantity"]
~~~

Read the index using `getIndex()`:

~~~java
for (JsonMappingException.Reference ref : ex.getPath()) {
    if (ref.getIndex() >= 0) {
        System.out.println("Invalid element index: " + ref.getIndex());
    }
}
~~~

Indices typically start at 0. If an API displays 1-based numbering to end users, convert only at the presentation layer; keep the 0-based index in logs for easy cross-referencing with JSON and code.

### 5.1. Nested arrays

With the structure:

~~~json
{
  "batches": [
    {
      "items": [
        {"code": "A"},
        {"code": 123}
      ]
    }
  ]
}
~~~

The path can traverse multiple segments:

~~~text
batches -> index 0 -> items -> index 1 -> code
~~~

Do not take only the first or last index. A single path can contain multiple indices at different collection levels.

## 6. Reading the path of a Map

Maps have dynamic keys, so the path may contain a key instead of a property name declared in a class.

Example:

~~~json
{
  "prices": {
    "SKU-1": 100,
    "SKU-2": "invalid"
  }
}
~~~

If the target type is `Map<String, Integer>`, the error may occur at the value of key `SKU-2`. Depending on the Jackson version, the displayed path may describe the map along with the associated key or element.

A map key differs from a list index:

- An index is a numeric position in an array/collection.
- A key is a value identifying an entry in a map.
- A property name is a field declared in a bean object.

Do not force every segment into `fieldName`. For maps, the path API may use a container/key description without a corresponding JavaBean field name. Keep `getDescription()` for diagnostics or use `getPathReference()` when a combined string is needed.

## 7. Path for unknown property errors

A common case is JSON containing a field not declared by the DTO:

~~~json
{
  "id": "U-100",
  "displayName": "An",
  "adress": {
    "city": "HCMC"
  }
}
~~~

Here, `adress` may be a typo for `address`. If `FAIL_ON_UNKNOWN_PROPERTIES` is enabled, Jackson may throw `UnrecognizedPropertyException`.

Example:

~~~java
try {
    User user = mapper.readValue(json, User.class);
} catch (UnrecognizedPropertyException ex) {
    System.out.println("Unknown property: " + ex.getPropertyName());
    System.out.println("Path: " + ex.getPathReference());
    System.out.println("Known properties: " + ex.getKnownPropertyIds());
}
~~~

`UnrecognizedPropertyException` additionally provides:

- `getPropertyName()`: the unrecognized property name.
- `getKnownPropertyIds()`: the set of properties Jackson knows on that object.
- The path inherited from `JsonMappingException`: the branch leading to the object containing the unknown field.

With nested objects, the path identifies which object contains the unknown field. For example, `customer.adress` is different from `shippingAddress.adress`, even though both have the misspelled key.

### 7.1. Unknown properties and FAIL_ON_UNKNOWN_PROPERTIES

If disabled:

~~~java
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

Jackson normally ignores unknown properties rather than throwing `UnrecognizedPropertyException`. In that case, there will be no error path for that field because it is no longer treated as an error.

If extension fields need to be preserved, `@JsonAnySetter` or `JsonNode` can be used. Choose the policy based on the contract: strict to catch schema mistakes from producers, tolerant for compatibility with new fields, and preserve to forward unknown data.

## 8. Path differs from JsonLocation

These are two types of information that are easily confused.

| Information | Question answered | API |
|---|---|---|
| Property path | Which property/index in the object graph failed? | `JsonMappingException.getPath()`, `getPathReference()` |
| Parser location | Which line, column, or offset in the input was the parser at? | `JsonProcessingException.getLocation()` / `JsonLocation` |

Example path:

~~~text
OrderRequest["lines"]->ArrayList[1]->OrderLine["quantity"]
~~~

Example location:

~~~text
line: 14, column: 22
byte offset: 318
~~~

The path helps locate the property in the data model. The location helps locate the character region in the file or request body.

### 8.1. Reading JsonLocation

~~~java
JsonLocation location = ex.getLocation();

if (location != null) {
    System.out.println("Line: " + location.getLineNr());
    System.out.println("Column: " + location.getColumnNr());
    System.out.println("Byte offset: " + location.getByteOffset());
    System.out.println("Char offset: " + location.getCharOffset());
}
~~~

Some input sources do not provide all offsets. Offset values may be undefined depending on the parser/source. Therefore, do not assume byte offset is always available or always equals character offset.

### 8.2. Why path and location do not replace each other

A single property may span multiple tokens, and the parser location points only to the token where the error was detected. Conversely, errors from constructors or custom validation may have a path but no exact token position.

In good logs, you typically store the exception type, original message, property path, line/column or byte offset if available, and the correlation ID of the request or record.

## 9. Distinguishing exception types during diagnosis

Not all Jackson errors have the same meaning.

| Exception | Common meaning | Information to inspect |
|---|---|---|
| JsonParseException | Invalid JSON syntax/token | `getLocation()`, message |
| MismatchedInputException | Input shape/token does not match target type | Path, location, target type |
| InvalidFormatException | Value format cannot be converted to target type | Path, value, target type |
| UnrecognizedPropertyException | JSON has an unrecognized property | Property name, known IDs, path |
| InvalidDefinitionException | Configuration/model cannot be processed by Jackson | Message, target type; path may be absent |
| JsonMappingException | General databinding error | Original message, path, location |

### 9.1. MismatchedInputException

For example, a field expects an object but the input is a string:

~~~json
{
  "customer": "An"
}
~~~

If the `customer` property has type `Customer`, Jackson may throw `MismatchedInputException`. The path indicates the property being bound.

### 9.2. InvalidFormatException

Example:

~~~json
{
  "age": "twenty"
}
~~~

If `age` is an integer, Jackson may throw `InvalidFormatException`. You can retrieve the failing value and target type:

~~~java
catch (InvalidFormatException ex) {
    Object rejectedValue = ex.getValue();
    Class<?> targetType = ex.getTargetType();

    log.error(
            "Invalid value at {} for target {}",
            ex.getPathReference(),
            targetType.getName()
    );
}
~~~

Avoid logging `rejectedValue` if it might contain tokens, passwords, or personal data. The failing value is useful for debugging, but data protection policies must be followed.

### 9.3. JsonParseException

Syntactically invalid JSON, such as missing quotes or braces, usually arises at the parser layer:

~~~json
{
  "name": "An,
  "age": 20
}
~~~

At this stage, Jackson may not yet have identified a specific bean property to construct a path. Read the location and parser message first. Do not conclude that an empty path means the JSON error is at the root; the parser may have stopped before databinding began.

### 9.4. InvalidDefinitionException

For example, the target class lacks a suitable constructor or has an invalid serializer/deserializer configuration. This is usually an application model/configuration error rather than invalid JSON sent by the client.

Do not return HTTP 400 for every `JsonMappingException` without classifying it. A server configuration error may need to be handled as an internal error rather than telling the client to fix the payload.

## 10. Building a structured path extraction helper

A helper can return a list of segments without depending on display string formatting:

~~~java
public record PathSegment(
        String fieldName,
        Integer index,
        String description,
        String sourceType
) {
}

public static List<PathSegment> extractPath(
        JsonMappingException exception
) {
    List<PathSegment> result = new ArrayList<>();

    for (JsonMappingException.Reference ref : exception.getPath()) {
        Object from = ref.getFrom();

        String sourceType = null;
        if (from instanceof Class<?> type) {
            sourceType = type.getName();
        } else if (from != null) {
            sourceType = from.getClass().getName();
        }

        Integer index = ref.getIndex() >= 0
                ? ref.getIndex()
                : null;

        result.add(new PathSegment(
                ref.getFieldName(),
                index,
                ref.getDescription(),
                sourceType
        ));
    }

    return result;
}
~~~

Example logical segments:

| Order | Field | Index | Illustrative source type |
|---:|---|---:|---|
| 1 | lines | — | com.example.OrderRequest |
| 2 | — | 1 | java.util.ArrayList |
| 3 | quantity | — | com.example.OrderLine |

This is an illustrative representation. The contents of `description` and `sourceType` depend on the actual types and Jackson version. If an API requires a stable schema, define your own application segment structure from `fieldName` and `index`, rather than returning Jackson's `toString()` verbatim as a long-term contract.

### 10.1. Creating a dot/bracket notation path

A human-readable string can follow the convention:

~~~text
lines[1].quantity
~~~

Helper:

~~~java
public static String toSimplePath(JsonMappingException exception) {
    StringBuilder path = new StringBuilder();

    for (JsonMappingException.Reference ref : exception.getPath()) {
        if (ref.getFieldName() != null) {
            if (path.length() > 0) {
                path.append('.');
            }
            path.append(ref.getFieldName());
        } else if (ref.getIndex() >= 0) {
            path.append('[').append(ref.getIndex()).append(']');
        } else {
            if (path.length() > 0) {
                path.append('.');
            }
            path.append(ref.getDescription());
        }
    }

    return path.toString();
}
~~~

The helper above formats for logs/UI. It is not JSON Pointer or JSONPath syntax. If field names contain dots or square brackets, dot notation can become ambiguous. For arbitrary field names, return a structured segment array or use JSON Pointer with proper escaping rules.

## 11. Attaching paths when writing custom deserializers

When writing a custom deserializer, create mapping errors associated with the parser:

~~~java
if (parser.currentToken() != JsonToken.VALUE_STRING) {
    throw JsonMappingException.from(
            parser,
            "code must be a JSON string"
    );
}
~~~

When the error passes through a bean deserializer, Jackson usually adds the path of the property that invoked the custom deserializer. If the custom deserializer is used at `order.customer.code`, the outer path can be prepended as the exception propagates back through the binding layers.

### 11.1. Using handleUnexpectedToken when the token is wrong

~~~java
if (parser.currentToken() != JsonToken.VALUE_NUMBER_INT) {
    return (Integer) context.handleUnexpectedToken(
            Integer.class,
            parser
    );
}
~~~

This API lets Jackson create a mismatch error in the context of the target type. If a specific business message is needed, you can create a `JsonMappingException` from the parser.

### 11.2. Preserving cause and path when wrapping exceptions

If catching an exception from an external parsing library, wrap it into a mapping exception:

~~~java
try {
    return parseDomainValue(parser.getText());
} catch (IllegalArgumentException ex) {
    throw JsonMappingException.from(
            parser,
            "Invalid value for DomainValue",
            ex
    );
}
~~~

Do not create a new exception using only `ex.getMessage()` and drop the cause. Keeping the cause aids logging and deeper root cause investigation. Also avoid catching a `JsonMappingException` and replacing it with a new exception that loses the existing path.

### 11.3. Avoid attaching duplicate paths manually

In most custom deserializers invoked via property databinding, Jackson attaches the context path as the exception propagates outward. Do not manually call `wrapWithPath()` for the same property if the framework already attaches that segment; doing so can duplicate the field in the path.

If manually parsing a structure outside bean binding or invoking nested deserializers manually, understand the current exception path before adding segments. `JsonMappingException.wrapWithPath(...)` and `prependPath(...)` are lower-level APIs and should only be used when the application is genuinely responsible for managing the path.

## 12. Error paths in nested collections and maps

Consider a multi-level request:

~~~json
{
  "warehouse": {
    "bins": [
      {
        "products": {
          "SKU-1": {
            "quantity": 4
          },
          "SKU-2": {
            "quantity": "unknown"
          }
        }
      }
    ]
  }
}
~~~

Logical path of the error:

~~~text
warehouse -> bins -> index 0 -> products -> key SKU-2 -> quantity
~~~

This is why keeping the path as a list of segments is preferable to keeping only the final field. Logging only `quantity` would not show which product or warehouse it belongs to.

When dealing with maps, key names may come from users or external systems. Before putting keys into logs/UI, limit their length and escape control characters to prevent log injection. Do not assume keys are always valid Java field names.

## 13. Root collections and batch records

If the JSON root is an array:

~~~json
[
  {"id": "A-1", "amount": 100},
  {"id": "A-2", "amount": "bad"},
  {"id": "A-3", "amount": 300}
]
~~~

Reading into:

~~~java
List<Payment> payments = mapper.readValue(
        json,
        new TypeReference<List<Payment>>() {}
);
~~~

An error in the second element can produce a path containing index `1`. The path helps identify the element's position in the batch.

If reading JSON Lines and parsing each line individually, an index in a root list is no longer the file's line number. In that case, track the line number at the framing layer:

~~~java
long lineNumber = 0;

while ((line = reader.readLine()) != null) {
    lineNumber++;

    try {
        Event event = objectReader.readValue(line);
        process(event);
    } catch (JsonMappingException ex) {
        log.error(
                "Invalid record at line {}, path {}",
                lineNumber,
                ex.getPathReference()
        );
    }
}
~~~

The property path and record number complement each other: the line number locates the record in the stream; the path locates the field within the record.

## 14. Paths in constructor and creator property errors

When Jackson uses `@JsonCreator` or a constructor to create an immutable object, errors can occur while binding a constructor parameter.

Example:

~~~java
public final class Customer {
    private final String id;
    private final Integer age;

    @JsonCreator
    public Customer(
            @JsonProperty("id") String id,
            @JsonProperty("age") Integer age
    ) {
        this.id = id;
        this.age = age;
    }
}
~~~

If `age` cannot be converted, the path can reference the `age` property/creator parameter. If the constructor itself throws an exception due to an invariant, Jackson may represent the error via a creator mapping exception, and the path may point to the related object or parameter depending on where it arose.

Do not assume every constructor error has the exact same path granularity as setter-based binding. For errors caused by domain invariants, it can be better to validate separately after deserialization or throw a domain exception carrying the application's own field path.

## 15. Jackson property path vs. Bean Validation path

Jackson paths describe where an error occurred during JSON parsing/binding. Bean Validation describes constraint violations after the object has been created or during validation.

Example:

~~~java
public class UserRequest {
    @NotBlank
    private String email;

    @Min(18)
    private int age;
}
~~~

JSON:

~~~json
{
  "email": "",
  "age": 15
}
~~~

Jackson can deserialize this successfully because both values have the right types. Bean Validation then reports that `email` violates `@NotBlank` and `age` violates `@Min(18)`.

With Bean Validation, read the path from `ConstraintViolation.getPropertyPath()`, not `JsonMappingException.getPath()`.

| Scenario | Path source |
|---|---|
| String cannot be converted to Integer | Jackson `JsonMappingException` |
| Unknown JSON property | Jackson `UnrecognizedPropertyException` |
| Invalid JSON syntax | Parser location; bean path may be absent |
| Empty email violating `@NotBlank` | Bean Validation `ConstraintViolation.getPropertyPath()` |
| Invalid business rule in service | Domain/application error path defined by the application |

An API can normalize these errors into the same response schema, yet should keep the internal source and error category distinct so input data errors are not confused with configuration or business logic errors.

## 16. Handling paths when building API error responses

Do not return raw stack traces or full exception messages to clients. Instead, normalize errors into a structure:

~~~json
{
  "code": "INVALID_REQUEST",
  "message": "Submitted data is invalid",
  "errors": [
    {
      "path": "lines[1].quantity",
      "message": "Value must be an integer"
    }
  ]
}
~~~

At the API layer:

1. Catch Jackson exceptions belonging to input mapping.
2. Retrieve `getOriginalMessage()` or map the exception subtype to a safe message.
3. Extract the structured path from `getPath()`.
4. Convert it to the API's path format.
5. Do not return internal class names, stack traces, or sensitive raw values.
6. Retain a correlation ID to link with server logs.

Illustrative example:

~~~java
@ExceptionHandler(JsonMappingException.class)
public ResponseEntity<ApiError> handleJsonMapping(
        JsonMappingException exception
) {
    String path = toSimplePath(exception);

    ApiError body = new ApiError(
            "INVALID_REQUEST",
            "Data at " + path + " is invalid"
    );

    return ResponseEntity.badRequest().body(body);
}
~~~

This is a conceptual Spring MVC example. In a real application, classify exceptions before returning 400: `InvalidDefinitionException` may be a server configuration error; some parser errors can also stem from truncated requests; and validation errors do not belong to `JsonMappingException`.

### 16.1. Avoid returning internal details

Do not directly return internal package/class names when unnecessary, stack traces, raw JSON containing tokens or personal data, rejected values if they contain secrets, file paths, or internal parser source details.

A path like `customer.address.postalCode` is usually useful enough for clients. Internal logs can retain the exception type, location, source type, and correlation ID.

## 17. Structured diagnostic logging

Instead of logging the entire `getMessage()` in one string, log individual fields:

~~~java
catch (JsonMappingException ex) {
    JsonLocation location = ex.getLocation();

    log.warn(
            "JSON mapping failed: exceptionType={}, message={}, path={}, line={}, column={}",
            ex.getClass().getSimpleName(),
            ex.getOriginalMessage(),
            ex.getPathReference(),
            location == null ? null : location.getLineNr(),
            location == null ? null : location.getColumnNr()
    );

    throw ex;
}
~~~

Benefits:

- Searchable by exception type.
- Metrics can be aggregated by path or field.
- Easy to distinguish property errors from syntax errors.
- Individual values can be hidden or masked.
- Avoids parsing message text in log analytics systems.

If the path contains user-controlled key names, cap the length and escape newlines/control characters before logging. This reduces the risk of log injection and oversized logs.

## 18. Paths and locations in the streaming parser

When using `JsonParser` directly, the application may not have a full bean path because there is no databinding context automatically creating property references.

Example:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(json)) {
    while (parser.nextToken() != null) {
        // Application drives tokens manually
    }
}
~~~

The parser still provides the current position via `currentLocation()` or `getCurrentLocation()` depending on the API/version, though that is the position in the input. If writing custom token traversal logic, the application must track field names, array indices, and paths itself if structured error messages are desired.

In databinding, Jackson knows which property is being assigned and can attach the path. In pure streaming, the parser knows only tokens and positions; the business path is the responsibility of the handling code.

An intermediate strategy is reading a branch into a `JsonNode`, then converting that branch into a DTO with `treeToValue()`. When an error occurs during conversion, Jackson can provide a path corresponding to the converted tree portion, while the application still preserves the outer path of that branch if extracted from the root.

## 19. Limitations when interpreting property paths

A few notes to avoid wrong conclusions:

- The path is not standard JSONPath. `getPathReference()` is Jackson's display format; do not treat it as a stable query syntax for other systems.
- The path may be empty or incomplete. Parser errors, configuration errors, and errors occurring before binding a property may have no path.
- Class/container names may appear. Path strings can include class names or collection types, not just field names.
- Map keys are not like bean properties. Map paths may describe keys/containers in their own way.
- The path is not a line number. Use `JsonLocation` for lines/columns.
- The path is not a validation path. Bean Validation has its own path API.
- Do not parse message strings to extract fields. Use `getPath()` and `Reference`.
- Do not depend on the exact text format of the path. It may vary by version or source type.
- The path does not prove a payload is invalid by business logic. It only indicates where Jackson encountered a mapping error.

## 20. Testing property paths

Test paths at the public API level that the application relies on, rather than comparing full message strings that easily change across versions.

Example:

~~~java
@Test
void shouldExposeNestedPropertyPath() {
    String json = """
            {
              "lines": [
                {"sku": "SKU-1", "quantity": 2},
                {"sku": "SKU-2", "quantity": "many"}
              ]
            }
            """;

    JsonMappingException exception = assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(json, OrderRequest.class)
    );

    assertFalse(exception.getPath().isEmpty());

    List<String> fields = exception.getPath().stream()
            .map(JsonMappingException.Reference::getFieldName)
            .filter(Objects::nonNull)
            .toList();

    assertTrue(fields.contains("lines"));
    assertTrue(fields.contains("quantity"));

    assertTrue(
            exception.getPath().stream()
                    .anyMatch(ref -> ref.getIndex() == 1)
    );
}
~~~

The test checks key segments without depending on full class name strings or separators.

### 20.1. Testing locations separately

If the parser source is a `String` or byte array, location can provide line/column. Location tests should verify values in the exact parser/version and should not treat byte offset as character offset.

### 20.2. Testing unknown properties

~~~java
@Test
void shouldExposeUnknownPropertyNameAndPath() {
    UnrecognizedPropertyException exception = assertThrows(
            UnrecognizedPropertyException.class,
            () -> mapper.readValue(
                    """
                    {
                      "customer": {
                        "adress": {}
                      }
                    }
                    """,
                    OrderRequest.class
            )
    );

    assertEquals("adress", exception.getPropertyName());
    assertFalse(exception.getPath().isEmpty());
}
~~~

This test assumes the mapper has `FAIL_ON_UNKNOWN_PROPERTIES` enabled. If the application configuration ignores unknown fields, the exception will not be thrown.

## 21. Step-by-step diagnosis of a Jackson error

When receiving an exception from `readValue()`, follow this sequence:

1. Identify the exception type: parser, mapping, format, unknown property, or definition/configuration.
2. Retrieve the original message: use `getOriginalMessage()` to see the underlying error.
3. Read the property path: use `getPath()` or `getPathReference()`.
4. Read the segments: field name, index, source type, and description.
5. Read the parser location: line, column, byte/char offset if available.
6. Identify the error layer: JSON syntax, coercion, bean construction, custom deserializer, or validation.
7. Cross-check payload and DTO: inspect the actual token at that path versus the target type.
8. Normalize the message: build a safe API error while keeping structured internal logs.
9. Regression test: write a test for the invalid payload and verify useful path information is preserved.

## 22. Conclusion

Jackson's property path shows the path in the object graph leading to a mapping error. `JsonMappingException.getPath()` provides structured segments via `Reference`; `getPathReference()` produces a readable string; `getOriginalMessage()` retrieves the original error message. For each segment, `getFieldName()`, `getIndex()`, `getFrom()`, and `getDescription()` help identify the field, collection position, and source type.

The path differs from `JsonLocation`: the path identifies the property/index in the Java model, while the location identifies the line/column/offset in the input. Unknown properties, type mismatches, and custom deserializer errors usually carry a path; parser syntax errors or configuration errors may not. Read exceptions using structured APIs instead of parsing message strings, and distinguish Jackson errors from Bean Validation. When logging and returning API errors, emit only necessary information, avoid sensitive raw payloads, and retain correlation IDs for tracing.

## References

- [Jackson Databind — JsonMappingException API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/JsonMappingException.html)
- [Jackson Databind — JsonMappingException.Reference API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/JsonMappingException.Reference.html)
- [Jackson Core — JsonProcessingException API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/JsonProcessingException.html)
- [Jackson Core — JsonLocation API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/JsonLocation.html)
- [Jackson Databind — UnrecognizedPropertyException API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/exc/UnrecognizedPropertyException.html)
- [Jackson Databind — MismatchedInputException API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/exc/MismatchedInputException.html)
