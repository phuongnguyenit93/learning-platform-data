# Processing Flow from Input Bytes to Java Objects and Back

In a Java application, data typically crosses system boundaries as bytes: HTTP requests, queue messages, JSON files, data read from sockets, or content stored on disk. The application's Java code, meanwhile, works with objects, collections, numeric types, enums, and business domain types. Jackson handles converting between those two worlds.

With JSON, the reading direction is called **deserialization**: input bytes are decoded into characters, parsed into a JSON structure, and mapped into Java objects. The writing direction is **serialization**: Jackson reads the state of a Java object, converts it into a JSON structure, encodes it into bytes, and sends it to the destination. Understanding each stage helps pinpoint whether an error lies in encoding, JSON syntax, mapping configuration, constructors, serializers, or the output destination.

## 1. The Big Picture

Jackson does not simply call one function to "turn JSON into an object." The process has multiple layers, each solving a distinct problem.

```text
READ (deserialization)

InputStream / byte[] / Reader / String
        |
        v
Read bytes and decode characters (typically UTF-8)
        |
        v
JsonFactory creates JsonParser
        |
        v
Parser recognizes JSON tokens
        |
        v
ObjectMapper / ObjectReader selects target Java type
        |
        v
Deserializer reads tokens and constructs object
        |
        v
Java object used in the application


WRITE (serialization)

Java object
        |
        v
ObjectMapper / ObjectWriter selects serializer
        |
        v
Serializer traverses properties and values
        |
        v
JsonGenerator emits JSON tokens
        |
        v
Encode characters into bytes (typically UTF-8)
        |
        v
OutputStream / byte[] / Writer / String
```

Conceptually, the pipeline can be divided into four parts:

1. **Data sources and destinations:** where bytes or characters are read from and written to.
2. **JSON syntax processing:** recognizing objects, arrays, field names, strings, numbers, booleans, and null.
3. **Type mapping:** deciding which Java type corresponds to the JSON, instantiating objects, and assigning values.
4. **Configuration and extensions:** naming rules, dates/times, enums, custom types, missing-value handling, and additional modules.

These layers can be used independently. For example, an application can use `JsonParser` to read tokens one by one without creating whole objects, or use `JsonGenerator` to emit JSON without building an intermediate object tree.

## 2. Core Components of Jackson

Jackson is split into modules with distinct roles. In typical applications, the `jackson-databind` dependency usually brings in `jackson-core` and `jackson-annotations`.

| Component | Role |
|---|---|
| `jackson-core` | Reads and writes JSON at the token level via `JsonParser`, `JsonGenerator`, and `JsonFactory`. |
| `jackson-annotations` | Provides annotations such as `@JsonProperty`, `@JsonIgnore`, `@JsonCreator`, and `@JsonFormat`. |
| `jackson-databind` | Maps between JSON and Java objects; provides `ObjectMapper`, `ObjectReader`, `ObjectWriter`, and the tree model. |
| Extension modules | Support specific data types or platforms, such as Java Time, parameter names, or Kotlin. |

### 2.1. `JsonFactory`

`JsonFactory` is the entry point for creating parsers and generators. It belongs to the low-level JSON processing layer and is usually managed internally by `ObjectMapper`. When direct streaming is needed, you can use the factory to create a parser from an `InputStream` or a generator for an `OutputStream`.

### 2.2. `JsonParser` and `JsonGenerator`

`JsonParser` reads JSON content sequentially and provides tokens. For example, given the JSON:

```json
{
  "id": 42,
  "name": "An",
  "active": true
}
```

The parser sequentially receives tokens corresponding to `START_OBJECT`, `FIELD_NAME`, `VALUE_NUMBER_INT`, `FIELD_NAME`, `VALUE_STRING`, `FIELD_NAME`, `VALUE_TRUE`, and `END_OBJECT`.

`JsonGenerator` works in the opposite direction: the program instructs it to write object start, field names, values, and object end. The generator ensures braces, commas, quotes, and escaping are emitted with valid syntax.

### 2.3. `ObjectMapper`

`ObjectMapper` is the most commonly used high-level facade. It coordinates the parser/generator with the databinding mechanism to read or write objects.

```java
ObjectMapper mapper = new ObjectMapper();

User user = mapper.readValue(json, User.class);
String output = mapper.writeValueAsString(user);
```

When `readValue` is called, the mapper determines the target type, locates the appropriate deserializer, and asks the deserializer to read data from the parser. When `writeValueAsString` is called, the mapper determines the serializer for the object's type, and the serializer writes data through the generator.

In real applications, configure the mapper once during application startup and reuse it. Once in use, avoid modifying shared mapper configuration while multiple threads are processing. If different read rules are needed per call site, create an `ObjectReader`; if different write rules are needed, create an `ObjectWriter`.

## 3. Reading Direction: From Input Bytes to Java Objects

Suppose a service receives JSON representing a user:

```json
{
  "id": 42,
  "name": "An",
  "active": true
}
```

Target Java type:

```java
public class User {
    private long id;
    private String name;
    private boolean active;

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

    public boolean isActive() {
        return active;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
```

Reading the data:

```java
ObjectMapper mapper = new ObjectMapper();

try (InputStream input = Files.newInputStream(Path.of("user.json"))) {
    User user = mapper.readValue(input, User.class);
    System.out.println(user.getName());
}
```

### 3.1. Receiving the data source

Jackson can accept data from multiple input forms:

```java
User fromString = mapper.readValue(jsonString, User.class);
User fromBytes = mapper.readValue(jsonBytes, User.class);
User fromStream = mapper.readValue(inputStream, User.class);
User fromReader = mapper.readValue(reader, User.class);
User fromFile = mapper.readValue(jsonFile, User.class);
```

When the input is an `InputStream` or `byte[]`, Jackson must determine how to decode bytes into characters. JSON exchanged between modern systems should be UTF-8 encoded. If the calling layer already provides a `Reader`, the data is already in character form and byte decoding has been performed by that layer.

Avoid casually converting bytes to a `String` using the machine's default charset:

```java
// Avoid depending on the OS default charset
String json = new String(bytes);

// Explicitly specify charset when decoding bytes yourself
String jsonUtf8 = new String(bytes, StandardCharsets.UTF_8);
```

In many cases, passing an `InputStream` or `byte[]` directly to Jackson avoids creating an intermediate string. If you perform the conversion yourself, agree on the charset with the sender.

### 3.2. Parsing syntax into tokens

Once a data source is available, `JsonFactory` creates a `JsonParser`. The parser reads the JSON structure and identifies tokens. At this stage, Jackson checks syntax such as braces, commas, colons, properly closed strings, and valid literals.

Example of syntactically invalid JSON:

```json
{
  "id": 42,
  "name": "An",
}
```

The trailing comma after the last field makes the document invalid under standard JSON syntax. This error occurs at the parsing layer; Jackson cannot complete constructing `User`.

### 3.3. Selecting the target Java type

Calling `readValue(input, User.class)` supplies an explicit target type. For collections or generic types, preserve type information using `TypeReference` or `JavaType` because generic types are erased at runtime.

```java
List<User> users = mapper.readValue(
    jsonArray,
    new TypeReference<List<User>>() {}
);

Map<String, User> usersByName = mapper.readValue(
    jsonObject,
    new TypeReference<Map<String, User>>() {}
);
```

If you only pass `List.class`, Jackson knows the target is a `List` but does not know elements should be `User`; the result is typically maps or generic value types instead of `User`.

### 3.4. Instantiating objects and assigning properties

Databinding looks for a way to instantiate the target type and then reads each JSON field to assign it to the corresponding property. How an instance is created depends on class structure and metadata Jackson recognizes, such as:

- A no-argument constructor combined with setters or accessible fields.
- A constructor or factory method annotated with `@JsonCreator`.
- Constructor parameters linked to property names via annotations or suitable metadata.
- Built-in support for records and modern Java types in the corresponding Jackson version.

Example using an explicit constructor:

```java
public class User {
    private final long id;
    private final String name;

    @JsonCreator
    public User(
        @JsonProperty("id") long id,
        @JsonProperty("name") String name
    ) {
        this.id = id;
        this.name = name;
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

`@JsonProperty` specifies the JSON property name corresponding to each constructor parameter. This approach works well with immutable objects because fields are initialized upon instantiation.

### 3.5. Converting values by type

Jackson converts JSON tokens into suitable Java types: numbers into numeric types, strings into `String`, `true`/`false` into booleans, arrays into Java collections or arrays, objects into objects or maps. For enums, dates/times, and business domain types, Jackson may require additional configuration or modules.

Example mapping a JSON name different from the Java property name:

```java
public class User {
    @JsonProperty("user_id")
    private long id;

    @JsonProperty("display_name")
    private String name;
}
```

Jackson will look for `user_id` and `display_name` in the JSON to assign to the corresponding properties.

## 4. Writing Direction: From Java Objects to Output Bytes

With the same `User` object, JSON can be produced via:

```java
String json = mapper.writeValueAsString(user);
byte[] bytes = mapper.writeValueAsBytes(user);

try (OutputStream output = Files.newOutputStream(Path.of("user.json"))) {
    mapper.writeValue(output, user);
}
```

The writing process proceeds through the following steps.

### 4.1. Resolving the serializer

`ObjectMapper` inspects the runtime type of the object and finds a matching serializer. The serializer may be a built-in default serializer for the Java type, a serializer registered by a module, or a custom serializer provided by the application.

### 4.2. Discovering properties to write

Jackson determines serializable properties based on getters, fields, annotations, and visibility configuration. Annotations can adjust behavior:

```java
public class User {
    private long id;

    @JsonProperty("display_name")
    private String name;

    @JsonIgnore
    private String internalToken;
}
```

In this example, the `name` property is written under the name `display_name`, while `internalToken` is ignored during databinding under default annotation configuration.

### 4.3. Writing JSON tokens

A serializer does not concatenate JSON strings manually. It instructs `JsonGenerator` to emit the corresponding tokens: object start, field names, values, and object end. The generator handles syntax and escaping of special characters.

Example of a string containing double quotes:

```java
user.setName("An \"A\"");
String json = mapper.writeValueAsString(user);
```

Jackson escapes the quotes so the output string remains valid JSON. Do not build JSON by manually concatenating strings with `+`, as it easily introduces bugs in escaping, data types, and delimiters.

### 4.4. Encoding and writing data

When writing to an `OutputStream` or obtaining a `byte[]`, Jackson emits bytes using the appropriate JSON encoding, typically UTF-8. When writing to a `Writer`, the writer layer determines how characters are encoded into bytes if the writer is connected to a stream.

Distinguish two cases:

- `writeValueAsString`: the result is a Java string, not yet bytes on the network or disk.
- `writeValue(OutputStream, value)` or `writeValueAsBytes`: the result goes out as bytes, suitable when sending or storing binary data.

If the protocol requires UTF-8, ensure the application's headers and byte-writing behavior also consistently use UTF-8.

## 5. Three Ways of Working with JSON Data

Jackson supports three common approaches. Choose one suited to data size, structure, and processing needs.

| Approach | Typical API | Characteristics | When Appropriate |
|---|---|---|---|
| Databinding | `ObjectMapper`, `ObjectReader`, `ObjectWriter` | Converts directly between JSON and known Java types. | API requests/responses, configuration, messages with clear schemas. |
| Tree model | `JsonNode`, `ObjectNode`, `ArrayNode` | Reads into a JSON tree that can be traversed and modified before type conversion. | Flexible structures, optional fields, inspecting or transforming JSON. |
| Streaming | `JsonParser`, `JsonGenerator` | Processes token by token without holding the entire document in memory. | Large files, continuous streams, per-record processing, or fine-grained control. |

### 5.1. Databinding

This is the most concise approach when the data types are known:

```java
Order order = mapper.readValue(json, Order.class);
String output = mapper.writeValueAsString(order);
```

The advantages are readable code, explicit types, and smooth integration with business classes. The downsides are that the JSON structure must match the Java types and instantiating all objects can consume significant memory for large documents.

### 5.2. Tree model

The tree model represents JSON as nodes. You can read elements without having to define corresponding Java classes upfront:

```java
JsonNode root = mapper.readTree(json);

long id = root.path("id").asLong();
String name = root.path("name").asText();

JsonNode address = root.path("address");
if (!address.isMissingNode() && !address.isNull()) {
    String city = address.path("city").asText();
}
```

`get("field")` can return `null` when the field does not exist. `path("field")` returns `MissingNode`, which is convenient when traversing node chains without null-checking at every step. Distinguish a missing field from a field present with a JSON `null` value if business logic cares about that distinction.

You can modify the JSON tree:

```java
ObjectNode object = (ObjectNode) mapper.readTree(json);
object.put("source", "imported");
object.remove("internalToken");

String transformed = mapper.writeValueAsString(object);
```

The tree model is more flexible than databinding, though it still holds the entire tree in memory. For very large documents, streaming is usually more suitable.

### 5.3. Streaming

Streaming reads and processes tokens sequentially. Example reading a large array of objects while processing only one object at a time:

```java
JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IOException("Expected a JSON array");
    }

    while (parser.nextToken() == JsonToken.START_OBJECT) {
        User user = mapper.readValue(parser, User.class);
        process(user);
    }
}
```

The example above illustrates the pattern: the parser advances through each array element and databinding creates one `User` at a time. In real implementations, explicitly define how closing tokens, malformed tokens, and trailing data after the array are handled.

Streaming helps bound memory usage because the application does not need to hold the entire document or object list. In return, code must manage parser state and token structure more carefully.

## 6. Common Mapping Configurations

Not all JSON matches Java property names and types identically. Jackson provides annotations, modules, and features to describe conversion rules.

### 6.1. Property names and ignored properties

```java
public class Customer {
    @JsonProperty("customer_id")
    private long id;

    @JsonAlias({"full_name", "customer_name"})
    private String name;

    @JsonIgnore
    private String passwordHash;
}
```

- `@JsonProperty` sets the canonical JSON name for the property.
- `@JsonAlias` declares alternative names accepted during deserialization; during serialization, the canonical name is still used.
- `@JsonIgnore` excludes the property from mapping according to annotation behavior.

### 6.2. Missing values in JSON vs. null values

The following two situations are different:

```json
{}
```

```json
{"name": null}
```

In the first case, the field does not appear. In the second case, the field appears with a null value. For object-typed properties, the value after deserialization may be `null` in both cases unless separate configuration or presence tracking is used. For primitive types such as `int` or `boolean`, Java cannot store null, so default values or null-handling settings can affect the outcome.

If you need to distinguish "field omitted" from "request to clear value," the DTO must capture presence state, for example via wrappers, custom setters, the tree model, or an appropriate patch data type. Do not assume a plain Java property always preserves that distinction.

### 6.3. Unknown fields

When JSON contains a field absent from the Java class, Jackson by default can throw `UnrecognizedPropertyException`, depending on configuration. You can ignore unknown fields when the API contract permits:

```java
ObjectMapper mapper = new ObjectMapper()
    .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);
```

This decision impacts the ability to detect misspelled field names. Disabling the check globally may silently ignore typos in JSON. For strict internal APIs with tight schemas, keeping the check helps catch bugs early; for integrations needing forward compatibility, ignoring new fields can be useful.

### 6.4. Dates, times, and Java Time

Types in `java.time` are typically supported through the `jackson-datatype-jsr310` module:

```java
ObjectMapper mapper = new ObjectMapper()
    .registerModule(new JavaTimeModule());
```

You can configure dates/times to serialize as ISO strings rather than numeric timestamps:

```java
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

The exact JSON format should be agreed upon in the API contract. For absolute points in time, specify the time zone explicitly or use a type such as `Instant`/`OffsetDateTime` matching the data semantics. Do not rely on the server's default time zone.

### 6.5. Enums

By default, enums are typically serialized by their constant name, such as `"PENDING"`. If the API needs another representation, you can use `@JsonValue`, `@JsonCreator`, or custom serializers/deserializers. Clearly decide how unknown enum values from newer versions will be handled.

## 7. Custom Serializers and Deserializers

When mapping rules exceed what annotations or general settings can express, you can write custom serializers/deserializers.

Example of a monetary value represented in JSON as a decimal string:

```java
public class MoneySerializer extends JsonSerializer<BigDecimal> {
    @Override
    public void serialize(
        BigDecimal value,
        JsonGenerator generator,
        SerializerProvider serializers
    ) throws IOException {
        generator.writeString(value.toPlainString());
    }
}
```

Corresponding deserializer:

```java
public class MoneyDeserializer extends JsonDeserializer<BigDecimal> {
    @Override
    public BigDecimal deserialize(
        JsonParser parser,
        DeserializationContext context
    ) throws IOException {
        String value = parser.getValueAsString();
        try {
            return new BigDecimal(value);
        } catch (NumberFormatException ex) {
            return (BigDecimal) context.handleWeirdStringValue(
                BigDecimal.class,
                value,
                "Expected a decimal amount"
            );
        }
    }
}
```

Register directly on a property:

```java
public class Invoice {
    @JsonSerialize(using = MoneySerializer.class)
    @JsonDeserialize(using = MoneyDeserializer.class)
    private BigDecimal total;
}
```

Or register through a `SimpleModule` when the rule applies to a data type across many places:

```java
SimpleModule module = new SimpleModule();
module.addSerializer(BigDecimal.class, new MoneySerializer());
module.addDeserializer(BigDecimal.class, new MoneyDeserializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

This example illustrates the extension mechanism. In financial applications, explicitly specify scale, rounding mode, negative signs, magnitude limits, and whether JSON uses numbers or strings. Avoid letting a global serializer unintentionally alter `BigDecimal` representation across APIs with different contracts.

## 8. Generic Types, Collections, and Nested Objects

JSON frequently contains nested objects and arrays. Jackson can map them to corresponding Java models:

```java
public class Order {
    private String orderId;
    private Customer customer;
    private List<OrderLine> lines;
}

public class OrderLine {
    private String productCode;
    private int quantity;
}
```

For nested generic types, use `TypeReference`:

```java
List<Map<String, List<OrderLine>>> result = mapper.readValue(
    json,
    new TypeReference<List<Map<String, List<OrderLine>>>>() {}
);
```

`TypeReference` retains generic information via an anonymous subclass type. Another option is constructing a `JavaType` with `TypeFactory`, useful when types must be assembled dynamically at runtime.

## 9. Common Errors and Pinpointing the Failing Layer

A JSON reading error can originate from multiple layers. Inspect the exception type, byte/line/column location, and target type to isolate the cause.

| Symptom | Likely Layer Involved | What to Check |
|---|---|---|
| `JsonParseException` | Syntax or input encoding | Check raw bytes, charset, braces, commas, strings, and error location. |
| `UnrecognizedPropertyException` | Databinding | JSON field absent from Java type; check field names and unknown-field policy. |
| `MismatchedInputException` | Type conversion | JSON value incompatible with target type, e.g., object instead of number. |
| `InvalidDefinitionException` | Java type definition/configuration | Jackson does not know how to instantiate or serialize type; check constructors, creators, getters, modules. |
| `JsonMappingException` | General mapping | Read the reference path to nested properties to find where mapping failed. |
| Corrupted characters | Input/output charset | Verify sender encoding, headers, and how bytes are converted to strings. |

Example catching errors at a processing boundary:

```java
try {
    User user = mapper.readValue(inputStream, User.class);
    handle(user);
} catch (JsonProcessingException ex) {
    // Log the error type and relevant location details.
    // Do not log the entire payload if it contains sensitive data.
    throw new InvalidRequestException("Invalid JSON payload", ex);
} catch (IOException ex) {
    throw new RequestReadException("Unable to read request body", ex);
}
```

`JsonProcessingException` covers JSON content-processing errors; `IOException` can also reflect stream-reading failures or I/O errors. Exact exception classification depends on the Jackson version and API signature being called.

## 10. Performance and Resource Management

Several design choices directly affect processing overhead:

- **Reuse the mapper:** create and configure `ObjectMapper` at application startup, then share it once configuration is settled.
- **Use per-task readers/writers:** `ObjectReader` and `ObjectWriter` are good choices for applying per-read/write configuration without mutating the shared mapper.
- **Avoid intermediate strings when unnecessary:** pass streams directly or use byte APIs when the final destination is byte-based I/O.
- **Choose streaming for large documents:** databinding and tree model typically hold objects or trees in memory; streaming processes tokens sequentially.
- **Close resources where owned:** close streams opened by the application using try-with-resources. For streams passed in by a framework, follow the framework's resource-ownership contract; do not close them if the framework still needs them.
- **Measure before optimizing:** payload size, object count, nesting depth, and custom serializer cost can all impact performance.

Do not casually enable permissive features or over-optimize settings. Every choice should be grounded in the data contract and how the application consumes the result.

## 11. Safety When Deserializing Untrusted Data

JSON from clients, partners, or message brokers should be treated as untrusted input. Key principles include:

1. **Limit payload size and nesting depth.** Overly large or deeply nested documents can consume excessive memory and CPU. Enforce limits at the HTTP/message-broker layer and parser limits appropriate to your Jackson version.
2. **Do not arbitrarily enable polymorphic default typing.** Allowing input data to dictate Java types must be designed with an allowlist and a suitable `PolymorphicTypeValidator`. Avoid deserializing arbitrary types from untrusted sources.
3. **Use well-scoped input DTOs.** Avoid deserializing requests directly into internal entities that expose sensitive properties or broad mutation rights.
4. **Validate data after mapping.** Jackson verifies syntax and converts types; it does not replace business validation such as quantity bounds, ownership checks, valid state transitions, or currency rules.
5. **Do not log sensitive payloads.** Tokens, passwords, personal data, and payment details may appear in JSON. Log necessary exceptions and metadata while masking or omitting sensitive content.

## 12. Complete Two-Way Example

The following example combines common steps: configuring a mapper, deserializing JSON into an object, modifying data, and serializing it back.

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;

public class JacksonRoundTrip {
    public static class User {
        private long id;

        @JsonProperty("display_name")
        private String name;

        private boolean active;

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

        public boolean isActive() {
            return active;
        }

        public void setActive(boolean active) {
            this.active = active;
        }
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper()
            .enable(SerializationFeature.INDENT_OUTPUT);

        String incomingJson = """
            {
              "id": 42,
              "display_name": "An",
              "active": true
            }
            """;

        // JSON text -> parser -> deserializer -> User
        User user = mapper.readValue(incomingJson, User.class);

        // Process object in application logic
        user.setName(user.getName() + " Nguyen");

        // User -> serializer -> generator -> JSON text
        String outgoingJson = mapper.writeValueAsString(user);

        System.out.println(outgoingJson);
    }
}
```

The output looks like:

```json
{
  "id" : 42,
  "active" : true,
  "display_name" : "An Nguyen"
}
```

Property order and whitespace may vary depending on configuration and version. In terms of data, the output JSON retains the mapped values, while the `name` field is emitted as `display_name` thanks to the annotation.

## 13. Choosing the API by Scenario

| Scenario | Starting Choice |
|---|---|
| Reading JSON requests into a known DTO | `ObjectMapper.readValue` or `ObjectReader` |
| Writing a DTO into a JSON response | `ObjectMapper.writeValue` or `ObjectWriter` |
| Reading a list with generic types | `TypeReference<List<T>>` or `JavaType` |
| Inspecting dynamic fields with no fixed model | `readTree` and `JsonNode` |
| Editing a few fields in JSON | Tree model with `ObjectNode`/`ArrayNode` |
| Processing very large files item by item | `JsonParser` streaming combined with per-item databinding |
| Writing large JSON record by record | `JsonGenerator` streaming |
| Data types with custom rules | Annotations, modules, or custom serializers/deserializers |

When designing an integration flow, establish the JSON contract first: encoding, field names, data types, null rules, unknown fields, date/time formats, and version compatibility policy. Only then select Java models and Jackson configuration. Clarifying the contract upfront helps avoid patching mapping errors with overly permissive settings that hide bad data or produce inconsistent JSON output.

## 14. Key Points to Remember

- Input bytes must be decoded with the proper charset before the parser can interpret JSON content.
- The parser handles JSON syntax and produces tokens; databinding converts tokens into Java types.
- `ObjectMapper` orchestrates reading and writing; serializers and deserializers perform mapping for each type.
- During writing, the generator creates JSON syntax and the output layer encodes characters into bytes.
- Databinding is convenient for known models, the tree model is flexible for dynamic structures, and streaming suits large data.
- Generic types must be preserved with `TypeReference` or `JavaType`.
- Annotations, modules, and custom serializers/deserializers allow adjusting mapping rules.
- Successful deserialization does not mean the data is business-valid; the application must still validate and enforce safety limits.
