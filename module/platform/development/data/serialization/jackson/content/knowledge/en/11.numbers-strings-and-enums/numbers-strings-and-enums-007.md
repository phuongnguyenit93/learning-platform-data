# Distinguishing Strings Containing JSON from Actual JSON Objects

A common mistake when working with Jackson is confusing **JSON text stored inside a Java String** with **a JSON value of type object**. The two payloads may look nearly identical when printed to the console, yet their structure and type differ.

For example, this is a JSON object:

```json
{
  "id": 42,
  "name": "An"
}
```

Whereas this is a JSON string whose content is JSON text:

```json
"{\"id\":42,\"name\":\"An\"}"
```

The second case is a JSON string. The double quotes and backslashes are part of the syntax for representing a string in JSON. When Jackson reads the second document, it receives a `String` value; it does not automatically turn the string's content into an object.

Understanding this difference helps design DTOs with the right types, avoid unintended double parsing, and avoid producing double-encoded payloads during serialization.

## 1. Two different JSON structures

JSON defines several value types. Among them:

- **Object** is a collection of key/value pairs enclosed in curly braces `{ }`.
- **String** is a sequence of characters enclosed in double quotes.
- **Array** is a list of values enclosed in square brackets `[ ]`.
- Number, boolean, and null are separate value types.

Compare the two payloads:

**JSON object:**

```json
{
  "payload": {
    "id": 42,
    "name": "An"
  }
}
```

The value of the `payload` key is an object with two properties, `id` and `name`.

**JSON string containing JSON text:**

```json
{
  "payload": "{\"id\":42,\"name\":\"An\"}"
}
```

The value of the `payload` key is a string. The string's content happens to look like a JSON object, but the outer document's parser treats it solely as text.

| Characteristic | Nested object | String containing JSON |
|---|---|---|
| JSON type of `payload` | Object | String |
| Starting character after colon | `{` | `"` |
| Has key/value pairs at the current JSON level? | Yes | No, only a character string |
| Suitable Java DTO | A nested class or `JsonNode` | `String` |
| Needs another parse to access inner fields? | No | Yes, if you want to interpret the string content as JSON |

## 2. JSON text and Java String are not the same concept

A Java `String` variable simply stores characters. It can hold JSON text, plain text, XML, SQL statements, or any other string.

```java
String jsonText = """
    {
      "id": 42,
      "name": "An"
    }
    """;
```

The variable `jsonText` is a Java `String`. Its content is a JSON object document. When passed as the input argument to `readValue`, Jackson parses the string's content as a JSON source.

```java
User user = mapper.readValue(jsonText, User.class);
```

Here, the first parameter is the JSON text source; the second parameter is the target Java type.

This differs from when the JSON document itself represents a string:

```java
String jsonStringValue = "\"hello\"";

String value = mapper.readValue(jsonStringValue, String.class);

System.out.println(value);
```

The output is:

```text
hello
```

The JSON document `"hello"` has JSON type String, so Jackson maps it to a Java `String`.

Conversely, if the JSON document is an object but the target type is `String.class`:

```java
String value = mapper.readValue(
    """
    {"id":42,"name":"An"}
    """,
    String.class
);
```

Jackson does not interpret this as a request to "stringify the object". The input token type is object, while the target type is `String`; typically the operation fails with a type-mismatch mapping error.

If you want to obtain the JSON text of an object, keep the original JSON text source or use an appropriate serialization API. Do not use `readValue(..., String.class)` to convert a JSON object into a string.

## 3. Reading a nested JSON object into a DTO

When the API contract defines `payload` as an object, declare a corresponding Java type.

```java
public class User {
    private long id;
    private String name;

    public User() {
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}

public class ApiResponse {
    private User payload;

    public User getPayload() {
        return payload;
    }

    public void setPayload(User payload) {
        this.payload = payload;
    }
}
```

JSON:

```json
{
  "payload": {
    "id": 42,
    "name": "An"
  }
}
```

Read directly:

```java
ApiResponse response = mapper.readValue(json, ApiResponse.class);

long id = response.getPayload().getId();
String name = response.getPayload().getName();
```

Jackson parses the outer object, recognizes `payload` as a JSON object, and maps that object into type `User`. There is no need to call `readValue` a second time.

This is the preferred approach when the API controls the schema and nested data has a stable structure.

## 4. Reading a JSON string whose content is a JSON document

If the contract genuinely declares `payload` as a string, the DTO must reflect that type:

```java
public class StringPayloadResponse {
    private String payload;

    public String getPayload() {
        return payload;
    }

    public void setPayload(String payload) {
        this.payload = payload;
    }
}
```

Outer JSON:

```json
{
  "payload": "{\"id\":42,\"name\":\"An\"}"
}
```

Read the outer layer first:

```java
StringPayloadResponse response =
    mapper.readValue(outerJson, StringPayloadResponse.class);

String innerJsonText = response.getPayload();

System.out.println(innerJsonText);
```

The value of `innerJsonText` is JSON text without the escapes required for the outer JSON string:

```json
{"id":42,"name":"An"}
```

If the application needs to interpret that text as an object, it must parse it one more time:

```java
User user = mapper.readValue(innerJsonText, User.class);
```

Processing flow:

```text
Outer JSON document
        |
        v
Read key "payload"
        |
        v
Java String: "{\"id\":42,\"name\":\"An\"}"
        |
        v
mapper.readValue(innerJsonText, User.class)
        |
        v
Java User object
```

This is an intentional two-layer parsing process:

1. Parse the outer JSON document to extract the string.
2. Parse the string content as a new JSON document.

Only perform the second step if the data contract states that the string contains a JSON document.

## 5. Double encoding when serializing

Double encoding typically occurs when an object is serialized to JSON text, and that JSON text is then assigned to a `String` property of another object.

Example:

```java
User user = new User();
user.setId(42L);
user.setName("An");

String innerJson = mapper.writeValueAsString(user);

StringPayloadResponse response = new StringPayloadResponse();
response.setPayload(innerJson);

String outerJson = mapper.writeValueAsString(response);
System.out.println(outerJson);
```

The output looks like:

```json
{
  "payload": "{\"id\":42,\"name\":\"An\"}"
}
```

This is valid JSON. However, `payload` is a string, not an object. Jackson must escape the inner double quotes to preserve the string content according to JSON syntax.

If the API wants to send a nested object, use a Java object type:

```java
public class ObjectPayloadResponse {
    private User payload;

    public User getPayload() {
        return payload;
    }

    public void setPayload(User payload) {
        this.payload = payload;
    }
}
```

Serialize:

```java
ObjectPayloadResponse response = new ObjectPayloadResponse();
response.setPayload(user);

String outerJson = mapper.writeValueAsString(response);
```

Output:

```json
{
  "payload": {
    "id": 42,
    "name": "An"
  }
}
```

The two approaches differ in the type of the Java property:

- `String payload`: Jackson serializes it as a JSON string.
- `User payload`: Jackson serializes it as a JSON object.

Do not manually escape or unescape quotes using string replacement. Choose the proper data type and let Jackson handle JSON syntax.

## 6. Using JsonNode when structure may vary

If the application does not know the type or structure of `payload` beforehand, you can use `JsonNode`.

```java
import com.fasterxml.jackson.databind.JsonNode;

JsonNode root = mapper.readTree(json);
JsonNode payload = root.path("payload");

if (payload.isObject()) {
    long id = payload.path("id").asLong();
    String name = payload.path("name").asText();
} else if (payload.isTextual()) {
    String innerJsonText = payload.textValue();
    JsonNode innerNode = mapper.readTree(innerJsonText);

    long id = innerNode.path("id").asLong();
    String name = innerNode.path("name").asText();
}
```

`isObject()` and `isTextual()` distinguish an object from a string at the current JSON level. With this approach, the application can support data arriving from multiple sources with different schemas, though each branch must be validated explicitly.

If the schema is controlled, a strongly typed DTO is usually safer and easier to maintain. Use `JsonNode` when handling dynamic structures or when you must inspect tokens before deciding how to map them.

## 7. Jackson APIs to distinguish

The following APIs have similar names yet different responsibilities:

| API | Input | Output | Purpose |
|---|---|---|---|
| `readValue(jsonText, Type.class)` | JSON text | Java object | Parses JSON text and binds to the target type |
| `readTree(jsonText)` | JSON text | `JsonNode` | Parses into a JSON tree |
| `treeToValue(node, Type.class)` | `JsonNode` | Java object | Binds an existing JSON tree to a Java type |
| `valueToTree(value)` | Java object | `JsonNode` | Converts a Java value into a JSON tree |
| `convertValue(value, Type.class)` | Java object or compatible tree/value | Java object | Converts data through databinding mechanisms |
| `writeValueAsString(value)` | Java object or tree | Java String containing JSON text | Serializes into a textual JSON document |

### 7.1. readValue is used to parse JSON text

```java
User user = mapper.readValue(innerJsonText, User.class);
```

Jackson parses the content of `innerJsonText` as a JSON document.

### 7.2. readTree is used to obtain a JSON tree

```java
JsonNode node = mapper.readTree(innerJsonText);
```

The result is a tree containing object, array, text, number, boolean, or null nodes. Keys can be accessed without declaring a DTO first.

### 7.3. treeToValue is used when you already have a JsonNode

```java
JsonNode node = mapper.readTree(innerJsonText);
User user = mapper.treeToValue(node, User.class);
```

There is no need to serialize the node back to a `String` and parse it again. `treeToValue` converts the JSON tree directly into the target Java type.

### 7.4. convertValue is not a way to parse JSON text

Example:

```java
Map<String, Object> values = Map.of(
    "id", 42,
    "name", "An"
);

User user = mapper.convertValue(values, User.class);
```

`convertValue` is useful when you already have a Java object, map, or tree and want to convert it to another type according to Jackson databinding rules.

Do not write:

```java
String innerJsonText = "{\"id\":42,\"name\":\"An\"}";

// Do not use convertValue to parse JSON text content.
User user = mapper.convertValue(innerJsonText, User.class);
```

In this case, `innerJsonText` is a Java `String`. `convertValue` treats it as a `String` value to convert, not as a JSON source to parse. Using `readValue(innerJsonText, User.class)` is the right tool for the job.

### 7.5. valueToTree converts an object into a tree

```java
User user = new User();
user.setId(42L);
user.setName("An");

JsonNode node = mapper.valueToTree(user);
```

The result is an object `JsonNode`. If you need to convert that node into another type, use `treeToValue`.

## 8. When is parsing twice necessary?

Parsing twice only makes sense when the outer layer genuinely defines a string property whose content is JSON text.

Some situations you may encounter:

- Legacy systems wrapping a JSON payload as a string.
- Message brokers or logging systems storing a body as a text field.
- An API returning a `rawPayload` field as a string to preserve the original content.
- Data stored as a JSON string in a database and then read back.

Example:

```json
{
  "eventType": "USER_CREATED",
  "rawPayload": "{\"id\":42,\"name\":\"An\"}"
}
```

DTO:

```java
public class EventEnvelope {
    private String eventType;
    private String rawPayload;

    public String getEventType() {
        return eventType;
    }

    public void setEventType(String eventType) {
        this.eventType = eventType;
    }

    public String getRawPayload() {
        return rawPayload;
    }

    public void setRawPayload(String rawPayload) {
        this.rawPayload = rawPayload;
    }
}
```

Reading the event and payload:

```java
EventEnvelope event = mapper.readValue(json, EventEnvelope.class);

JsonNode payloadNode = mapper.readTree(event.getRawPayload());
long id = payloadNode.path("id").asLong();
```

If services jointly control the schema, consider changing `rawPayload` to a nested object or using an envelope with typed fields. Then the receiver only needs to parse once and can validate the schema at the JSON level.

## 9. Content-Type and boundaries between systems

Beyond the JSON content, HTTP headers also help describe how data should be interpreted.

A response with:

```http
Content-Type: application/json
```

typically has a JSON document body. If the body is:

```json
{"payload":{"id":42}}
```

then `payload` is an object.

If the body is:

```json
{"payload":"{\"id\":42}"}
```

then the body is still JSON, yet the `payload` property has type string.

Do not infer that a field is a JSON object merely because its string content looks like JSON. The actual type is determined by the token in the document and the API schema/contract.

When designing an API, agree on:

- Whether the payload field is an object, array, or string.
- If it is a string, whether it contains plain text or a JSON document.
- How many times the sender serializes.
- How many times the receiver needs to parse.
- Schema versioning and how malformed data is handled.

If a field is JSON text embedded in a string, the API documentation should state that clearly. Names like `rawPayloadJson` or `payloadText` can help readers understand the intent better than a generic name like `payload`.

## 10. Common mistakes

### 10.1. Reading a JSON object into String.class

The source is a JSON object, but the target type is `String`:

```java
mapper.readValue("{\"id\":42}", String.class);
```

Typically a mapping error will occur because the object token is not a JSON string. If you need to keep the JSON text, retain the original text source or use `writeValueAsString` on a parsed object.

### 10.2. Reading a JSON string containing an object directly into a DTO

The source is a JSON string:

```json
"{\"id\":42}"
```

If read directly as `User.class`, Jackson receives a string token at the outer level, not an object. Read it as `String.class` first, then parse the content if the contract requires it.

### 10.3. Serializing inner JSON text one extra time

```java
String inner = mapper.writeValueAsString(user);
String outer = mapper.writeValueAsString(inner);
```

The result is a JSON string containing JSON text, not a nested JSON object. If you want an object, serialize `user` directly or place `user` in a property of type `User` on an envelope.

### 10.4. Using convertValue to parse a string

`convertValue` does not read a string as a JSON source. Use `readValue` or `readTree` when the input is JSON text.

### 10.5. Manually replacing escapes

Escape sequences such as `\\\"`, `\\\\`, and `\\n` belong to JSON string syntax. Removing them with `replace` can alter data or produce invalid JSON. Let Jackson parse and serialize exactly one layer of data at a time.

### 10.6. Not validating the inner JSON

Successfully parsing the outer layer only proves the outer document is valid. If a string field is parsed further, the inner content may still have syntax errors, missing fields, or wrong types. Catch and handle parse errors at the proper layer, and validate the schema after parsing.

## 11. Error handling and data protection

When parsing JSON text embedded in a string, treat it as an independent input:

```java
try {
    User user = mapper.readValue(innerJsonText, User.class);
    // Validate business conditions of user
} catch (JsonProcessingException ex) {
    // Log formatting error with appropriate context
}
```

In practice, you may need to distinguish JSON syntax errors from type-mapping errors and post-creation validation errors. Do not swallow exceptions and return an empty object or null if doing so hides invalid data.

In addition:

- Limit the size of nested JSON strings to prevent oversized payloads.
- Validate depth and data structure according to application needs.
- Do not enable broad polymorphic default typing for untrusted JSON.
- Use explicit DTOs and validate required fields.
- Do not log entire raw payloads if they contain sensitive data.

Parsing twice is not inherently a vulnerability, but each parse is a data boundary that must be controlled.

## 12. Choosing the appropriate data model

| Scenario | Recommended Java type | How Jackson handles it |
|---|---|---|
| Payload is an object with a stable schema | Specific DTO/class | `readValue` directly into the DTO |
| Payload is an object with unknown structure | `JsonNode` | `readTree`, then access nodes |
| Payload is genuinely JSON text | `String` | Read outer layer as `String`, parse again if needed |
| Payload needs to be kept verbatim as text | `String` | Do not parse content if unnecessary |
| Already have a JsonNode and want a DTO | Specific DTO/class | `treeToValue` |
| Already have a Map/Java object and want a DTO | Specific DTO/class | `convertValue` |
| Need to produce JSON text from an object | `String` | `writeValueAsString` |

When designing a DTO, let field types reflect the true JSON structure. If a key represents an object, use a Java object or `JsonNode`; if a key represents a string, use `String`. Do not choose `String` merely to "accept any data" and then parse manually in many places.

## 13. Takeaways

- A JSON object `{"id":42}` and a JSON string `"{\"id\":42}"` are two different data types.
- A Java `String` containing JSON text does not mean the outer JSON document also contains an object.
- Use a nested DTO when a JSON key is an object; use `String` when the contract genuinely defines that key as a string.
- If a string contains JSON text, parse the outer layer to get the `String` before calling `readValue` or `readTree` again.
- `readValue` parses JSON text; `readTree` creates a `JsonNode`; `treeToValue` converts a node to a DTO; `convertValue` converts Java values/trees rather than parsing JSON content of a `String`.
- Double encoding produces valid JSON but may violate the expected schema; avoid serializing JSON text into a `String` field when a nested object is desired.
- Do not strip escapes with manual `replace`; let Jackson handle one JSON layer at a time and validate data after each parse.
