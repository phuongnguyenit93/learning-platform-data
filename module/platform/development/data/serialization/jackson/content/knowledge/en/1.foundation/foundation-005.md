# Three Processing Approaches: Data Binding, Tree Model, and Streaming

Jackson offers three ways to work with JSON at three different levels of abstraction: **data binding**, **tree model**, and **streaming**. All three can read and write JSON, but they differ in how data is represented in Java, how much data must be kept in memory, and how much control the program has.

For example, given the following JSON:

```json
{
  "id": 25,
  "name": "An",
  "active": true,
  "roles": ["reader", "editor"]
}
```

We can map the JSON directly to a `User` object, traverse nodes such as `id` and `roles` in a `JsonNode` tree, or read tokens sequentially such as `START_OBJECT`, `FIELD_NAME`, `VALUE_NUMBER_INT`, and `END_OBJECT`. Which approach to choose depends mainly on how stable the JSON structure is and the scale of data to be processed.

## 1. Data Binding

Data binding converts JSON data into Java objects and Java objects into JSON. This is the most convenient approach when the data structure is known and corresponds clearly to classes in the application.

In Jackson Databind, `ObjectMapper` is the class commonly used to perform both conversion directions:

- **Serialize:** Java object → JSON string or stream.
- **Deserialize:** JSON → Java object.

### 1.1. Reading and writing an object

Suppose the application has a `User` class:

```java
public class User {
    private long id;
    private String name;
    private boolean active;

    public User() {
    }

    public User(long id, String name, boolean active) {
        this.id = id;
        this.name = name;
        this.active = active;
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

You can read JSON and write the object as follows:

```java
ObjectMapper mapper = new ObjectMapper();

String json = """
    {
      "id": 25,
      "name": "An",
      "active": true
    }
    """;

// Deserialize: JSON into Java object
User user = mapper.readValue(json, User.class);

// Access data using the Java class API
System.out.println(user.getName());

// Serialize: Java object into JSON
String output = mapper.writeValueAsString(user);
System.out.println(output);
```

Jackson matches JSON properties against properties it can access on the Java class. The exact mapping depends on constructors, getters, setters, fields, annotations, and mapper configuration. Therefore, the Java class needs to provide a way to instantiate and assign values that suits the input data structure.

### 1.2. Customizing names and mapping rules

JSON property names may differ from Java field names. Annotations let you declare mapping rules explicitly:

```java
public class Account {
    @JsonProperty("account_id")
    private long id;

    @JsonProperty("display_name")
    private String displayName;

    @JsonIgnore
    private String internalNote;

    // Appropriate constructor, getters, and setters
}
```

In this example, JSON uses `account_id` and `display_name`, while Java code uses `id` and `displayName`. `@JsonIgnore` excludes `internalNote` from mapping according to the annotation's rules.

Some common annotations:

| Annotation | Purpose |
|---|---|
| `@JsonProperty` | Declares the JSON property name or marks a property to be mapped. |
| `@JsonIgnore` | Ignores a property during serialization or deserialization. |
| `@JsonInclude` | Specifies when a property is included in JSON, such as omitting `null` values. |
| `@JsonCreator` | Marks a constructor or factory method used to create the object during deserialization. |
| `@JsonIgnoreProperties` | Ignores specified properties; `ignoreUnknown = true` can be used to ignore JSON properties not declared in the Java model. |

For example, if an API may add fields that the current application does not yet use, the DTO class can declare:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public class User {
    private long id;
    private String name;

    // Constructor, getters, and setters
}
```

Then JSON fields without corresponding properties are ignored for this class. Without enabling this ignore mechanism, behavior for unrecognized fields depends on Jackson configuration; the default configuration typically throws an error when encountering unknown properties during deserialization.

### 1.3. Deserializing collections and generic types

For a concrete type like `User.class`, you can pass `Class<T>` directly. However, Java erases generic type information at runtime, so `List<User>.class` is not a valid class literal. Jackson provides `TypeReference` to preserve generic type descriptions:

```java
String json = """
    [
      {"id": 1, "name": "An", "active": true},
      {"id": 2, "name": "Binh", "active": false}
    ]
    """;

List<User> users = mapper.readValue(
    json,
    new TypeReference<List<User>>() {}
);
```

For generic types determined at runtime, you can construct a `JavaType` via `TypeFactory`:

```java
JavaType userListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

List<User> users = mapper.readValue(json, userListType);
```

### 1.4. When should you use data binding?

Data binding is suitable when:

- The JSON structure is already modeled using DTOs, models, or records in the application.
- Most fields need to be used as strongly typed Java properties.
- You want to leverage the compiler, IDE, data types, and Java business APIs.
- You want to reduce manual handling code for individual JSON fields.

On the other hand, Java structures need to keep pace with the data contract. When JSON changes frequently or has many unpredictable fields, mapping everything into a fixed class can be less flexible.

## 2. Tree Model

The tree model represents JSON as a tree of nodes. Each JSON object becomes an object node, each array becomes an array node, and string, number, boolean, and null become corresponding value nodes.

The base type for reading a tree is `JsonNode`. For object nodes you can use `ObjectNode`; for array nodes you can use `ArrayNode`. You do not need to create a separate Java class for the entire JSON structure before reading data.

### 2.1. Reading JSON into a tree

`ObjectMapper.readTree()` reads JSON and returns the root node:

```java
String json = """
    {
      "id": 25,
      "profile": {
        "name": "An",
        "city": "Da Nang"
      },
      "roles": ["reader", "editor"]
    }
    """;

JsonNode root = mapper.readTree(json);

long id = root.path("id").asLong();
String name = root.path("profile")
                  .path("name")
                  .asText();
String firstRole = root.path("roles")
                      .path(0)
                      .asText();
```

`path()` allows traversing through objects or arrays. If a path does not exist, it returns a `MissingNode` instead of `null`, making it possible to chain `path()` calls on the result without null-checking at every level.

`get()` behaves differently: if a field or index does not exist, it returns `null`. Therefore, when using `get()`, check the result before calling methods on the node:

```java
JsonNode profile = root.get("profile");
if (profile != null && profile.hasNonNull("name")) {
    String name = profile.get("name").asText();
}
```

Three situations should be distinguished:

- Field does not exist: `get()` returns `null`; `path()` returns `MissingNode`.
- Field exists with JSON `null`: the node is `NullNode`.
- Field exists with a concrete value: the node has the corresponding type, such as text, number, object, or array.

Methods like `isMissingNode()`, `isNull()`, `isTextual()`, `isNumber()`, `isObject()`, and `isArray()` help inspect node types before converting values.

### 2.2. Traversing objects and arrays

You can traverse an object's fields with `fields()` and an array's elements by iterating over the node:

```java
JsonNode profile = root.path("profile");
if (profile.isObject()) {
    Iterator<Map.Entry<String, JsonNode>> fields = profile.fields();
    while (fields.hasNext()) {
        Map.Entry<String, JsonNode> field = fields.next();
        System.out.println(field.getKey() + " = " + field.getValue());
    }
}

JsonNode roles = root.path("roles");
if (roles.isArray()) {
    for (JsonNode role : roles) {
        System.out.println(role.asText());
    }
}
```

This traversal style is useful when field names are only known at runtime, or when processing a set of properties that may vary from record to record.

### 2.3. Creating and modifying a JSON tree

`ObjectMapper` can create nodes without reading input JSON:

```java
ObjectNode userNode = mapper.createObjectNode();
userNode.put("id", 25);
userNode.put("name", "An");
userNode.put("active", true);

ArrayNode roles = userNode.putArray("roles");
roles.add("reader");
roles.add("editor");

String json = mapper.writeValueAsString(userNode);
```

`ObjectNode` supports adding, replacing, or removing fields with methods such as `put()`, `set()`, `replace()`, and `remove()`. `ArrayNode` supports adding elements with `add()` and its corresponding variants.

For example, updating the name in a parsed tree:

```java
JsonNode node = mapper.readTree(json);
if (node.isObject()) {
    ObjectNode object = (ObjectNode) node;
    object.put("name", "An Nguyen");
    object.remove("temporaryField");
}

String updatedJson = mapper.writeValueAsString(node);
```

`JsonNode` is the general API type for reading and traversing. When structural modifications are needed, verify that the node is an object or array and cast to `ObjectNode` or `ArrayNode` accordingly.

### 2.4. Converting between trees and Java objects

The tree model can be combined with data binding. Once you locate a branch whose structure matches a DTO, you can convert that branch into an object:

```java
JsonNode userNode = root.path("user");
User user = mapper.treeToValue(userNode, User.class);
```

In the reverse direction, you can convert a Java object into a tree:

```java
User user = new User(25, "An", true);
JsonNode userNode = mapper.valueToTree(user);
```

`treeToValue()` and `valueToTree()` are useful when an application needs to combine schema-defined data with flexible JSON sections. They also avoid having to manually concatenate JSON strings to merge data.

### 2.5. When should you use the tree model?

The tree model is suitable when:

- The JSON structure is only partially known or varies by message type.
- Only a few fields or a single branch of the document need to be read.
- Unknown fields must be preserved for forwarding or updating JSON.
- Fields need to be added, edited, or deleted before re-serializing.
- You want to inspect data flexibly before deciding the target DTO.

In return, the tree holds a node representation of the document in memory. For very large JSON, building the entire tree can consume more memory than sequential reading. Retrieving values also typically requires more explicit node type checks and conversions than accessing Java properties.

## 3. Token Stream Processing (Streaming API)

The Streaming API is the lowest-level and most direct of the three approaches. Rather than creating whole Java objects or node trees, Jackson reads JSON as a sequence of tokens in the order they appear. When writing, the program emits tokens to produce JSON.

This API belongs to Jackson Core. Two key classes are:

- `JsonParser`: reads JSON and provides the current token.
- `JsonGenerator`: writes tokens to generate JSON.

### 3.1. Understanding the token sequence

Given the JSON:

```json
{
  "id": 25,
  "name": "An",
  "roles": ["reader", "editor"]
}
```

The parser encounters tokens with meanings as follows:

| JSON Element | Typical Token |
|---|---|
| Object start `{` | `START_OBJECT` |
| Field name `id` | `FIELD_NAME` |
| Numeric value `25` | `VALUE_NUMBER_INT` |
| String value `"An"` | `VALUE_STRING` |
| Array start `[` | `START_ARRAY` |
| Array end `]` | `END_ARRAY` |
| Object end `}` | `END_OBJECT` |

The parser maintains its current position in the document. Each call to `nextToken()` advances the parser to the next token and returns that token type. The program decides which fields to read, which fields to skip, and when to stop processing.

### 3.2. Reading JSON with JsonParser

The following example reads an object, extracts the two fields `id` and `name`, and skips all remaining fields:

```java
try (JsonParser parser = mapper.getFactory().createParser(json)) {
    if (parser.nextToken() != JsonToken.START_OBJECT) {
        throw new IllegalArgumentException("Expected a JSON object");
    }

    Long id = null;
    String name = null;

    while (parser.nextToken() != JsonToken.END_OBJECT) {
        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if ("id".equals(fieldName)
                && valueToken != null
                && valueToken.isNumeric()) {
            id = parser.getLongValue();
        } else if ("name".equals(fieldName)
                && valueToken == JsonToken.VALUE_STRING) {
            name = parser.getText();
        } else {
            // Skip nested values as well if the field is an object or array.
            parser.skipChildren();
        }
    }

    System.out.println("id=" + id + ", name=" + name);
}
```

The key point is tracking where the parser is currently positioned:

1. The first `nextToken()` moves the parser to the object-opening token.
2. Inside the loop, the first `nextToken()` moves the parser to the field name.
3. `currentName()` retrieves the current field name.
4. The subsequent `nextToken()` moves the parser to the token representing that field's value.
5. If the value is an object or array that does not need processing, `skipChildren()` skips the entire nested content.

`skipChildren()` is especially useful when JSON has many complex fields and the program only needs a few. For scalar tokens, this method does not have to traverse a child structure.

The example above looks up fields at the root object level. If JSON contains multiple nested objects sharing the same field names, you must track nesting depth or parent structure to avoid mistakenly processing a field with the same name in a different branch.

### 3.3. Writing JSON with JsonGenerator

`JsonGenerator` emits tokens in the proper order. Jackson handles braces, commas, quotes, and character escaping for string values:

```java
StringWriter output = new StringWriter();

try (JsonGenerator generator = mapper.getFactory().createGenerator(output)) {
    generator.writeStartObject();
    generator.writeNumberField("id", 25);
    generator.writeStringField("name", "An");
    generator.writeBooleanField("active", true);

    generator.writeArrayFieldStart("roles");
    generator.writeString("reader");
    generator.writeString("editor");
    generator.writeEndArray();

    generator.writeEndObject();
}

String json = output.toString();
System.out.println(json);
```

Some commonly used methods:

| Method | Effect |
|---|---|
| `writeStartObject()` / `writeEndObject()` | Begins / ends a JSON object. |
| `writeStartArray()` / `writeEndArray()` | Begins / ends a JSON array. |
| `writeFieldName()` | Writes the next field name in an object. |
| `writeString()` / `writeNumber()` / `writeBoolean()` | Writes scalar values. |
| `writeNull()` | Writes the JSON `null` value. |
| `writeObject()` | Writes a Java value through the codec configured on the generator. |

The generator builds JSON sequentially without needing to construct a `JsonNode` tree or a complete object graph beforehand. Concatenating JSON strings by hand easily introduces errors with commas, escaping, and special characters; the generator enforces these syntax rules.

### 3.4. Processing large data incrementally

Streaming's clearest advantage appears when reading from an `InputStream` or `Reader`, rather than loading the entire content into a `String` first. The parser can process portions of the data source, and the program keeps only the values needed at the moment.

For example, a JSON file containing an array of many users can be read one object at a time:

```java
try (InputStream input = Files.newInputStream(Path.of("users.json"));
     JsonParser parser = mapper.getFactory().createParser(input)) {

    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IllegalArgumentException("Expected a JSON array");
    }

    while (parser.nextToken() == JsonToken.START_OBJECT) {
        User user = mapper.readValue(parser, User.class);
        System.out.println(user.getName());
    }
}
```

The snippet combines streaming with data binding: the parser navigates through each array element, while `ObjectMapper` maps each current object into a `User`. The program can finish processing one user and release the reference before moving to the next element.

Note: if you create a parser from a large `String`, that string is already in memory. To benefit from sequential reading of large data sources, create the parser directly from an `InputStream`, `Reader`, or another appropriate source.

### 3.5. When should you use streaming?

Streaming is suitable when:

- The JSON file or message is very large, especially arrays with many elements.
- Only certain fields need to be extracted and the rest can be skipped.
- Output must be written sequentially to a file, network stream, or writer.
- You want control over the order of reading, writing, and token-by-token processing.
- Memory consumption must remain stable as data size grows.

On the other hand, streaming code is usually longer and more error-prone because the program must manage parser position, current tokens, nesting levels, and object boundaries. This API level is appropriate when the benefits in control or memory outweigh that complexity.

## 4. Comparing the Three Approaches

| Criterion | Data binding | Tree model | Streaming |
|---|---|---|---|
| Representation in Java | DTO, model, record, or collection | `JsonNode` nodes | Current token and parser/generator state |
| JSON structure | Fits a known schema | Flexible, may not be fully known | No need to build the full structure |
| Access method | Via Java properties | Via field names, indices, and nodes | Sequential reading token by token |
| Modifying data | Modify Java objects | Add, edit, remove nodes | Emit new tokens or process while reading |
| Memory | Usually holds the mapped object graph | Holds the document's node tree | Can process incrementally, holding less data |
| Code complexity | Typically low for stable schemas | Moderate | Typically higher due to token management |
| Typical use cases | DTOs for API requests/responses | Flexible JSON, modifying a few fields | Large files, long arrays, selective processing |

No single approach is always best for every case. Data binding optimizes convenience when working with Java models. The tree model balances flexibility with structured manipulation. Streaming provides direct control and incremental processing.

## 5. Combining the Approaches

The three approaches are not mutually exclusive. A workflow can use each approach where it fits best.

### 5.1. Streaming to split, data binding to map each item

When a file contains millions of objects, you can use `JsonParser` to iterate through the array and `ObjectMapper.readValue()` to convert each object into a DTO. This keeps business processing strongly typed in Java while the parser controls incremental reading.

### 5.2. Tree model to inspect structure, data binding to create DTOs

A message might contain flexible metadata alongside a payload with a stable schema. The program can read the message into a `JsonNode`, check the event type or version in metadata, and then convert just the payload into the corresponding Java class:

```java
JsonNode message = mapper.readTree(json);
String eventType = message.path("type").asText();
JsonNode payload = message.path("payload");

if ("user-created".equals(eventType)) {
    User user = mapper.treeToValue(payload, User.class);
    // Process user
}
```

### 5.3. Data binding to build data, tree model to add fields

If most of the data belongs to a DTO but a few dynamic fields need to be added before returning it, you can convert the DTO into a tree, update nodes, and then serialize:

```java
User user = new User(25, "An", true);
ObjectNode response = mapper.valueToTree(user);
response.put("source", "import");

String json = mapper.writeValueAsString(response);
```

These combinations keep business code readable while still handling flexible or large JSON payloads.

## 6. Choosing an Approach per Situation

You can use the following questions to decide:

1. **Do you already have Java classes representing the data?** If yes and most of the structure is stable, start with data binding.
2. **Do you need to work with unfixed fields or only partially known structures?** Use the tree model to access and modify nodes flexibly.
3. **Is the data too large to hold the entire object graph or tree in memory?** Use streaming and process incrementally.
4. **Do you need both sequential processing and typed DTOs?** Combine streaming with data binding per object.
5. **Do you need to inspect flexible metadata before mapping the payload?** Combine the tree model with data binding.

A practical rule is to pick the highest-level API that still meets requirements. If DTOs solve the problem, data binding is usually easier to maintain. When structural flexibility is needed, move to the tree model. When data scale or stream-control demands require it, use streaming for that part.

## 7. Practical Notes When Using Jackson

### Configure ObjectMapper before sharing

`ObjectMapper` is designed to be reused and is thread-safe once configuration is complete. Register modules and configure required features before sharing the mapper across threads. Avoid changing configuration while the application is actively serializing or deserializing.

If per-operation configuration is needed, `ObjectReader` and `ObjectWriter` are specialized, reusable reader/writer instances.

### Distinguish missing fields from null fields

In the tree model, a nonexistent field and a field with JSON `null` are two distinct cases. In data binding, how missing or null fields are handled also depends on Java types, constructors, setters, and configuration. For critical input data, clarify whether the application needs to distinguish these two cases.

### Handle errors according to data source

Read/write operations can fail due to invalid JSON syntax, incompatible value types, invalid required fields, or I/O errors. Handle exceptions at an appropriate application boundary and provide sufficient context to identify the offending data source. Do not silently turn every deserialization failure into a default object if doing so could corrupt business data.

### Manage resources

When the program creates `JsonParser`, `JsonGenerator`, `InputStream`, `Reader`, or `Writer`, close resources properly, typically using `try-with-resources`. For streams managed by another component, understand resource ownership and stream-closing configuration before passing them to Jackson.

### Do not build JSON by string concatenation

Do not construct JSON by manually concatenating strings from user data. Characters such as double quotes, backslashes, and control characters must be escaped according to specification. Let `ObjectMapper`, `ObjectNode`, or `JsonGenerator` handle serialization.

## Conclusion

Data binding fits data with clear Java models; the tree model fits flexible JSON structures that need traversal or editing; streaming fits sequential, selective processing and large datasets. Understanding the differences in abstraction level, representation, and memory helps you select the right Jackson API or combine them to keep code maintainable while meeting data-processing requirements.
