# Converting Between JSON Trees and Java Objects

Jackson does not only read JSON into POJOs or write POJOs to JSON strings. It also provides the **Tree Model** to represent JSON as an in-memory tree of nodes. From this tree, an application can read a few properties, inspect the structure, add or remove fields, transform data, and then convert the result into Java objects.

In Jackson, the base class of the Tree Model is `JsonNode`. A JSON object is usually represented by `ObjectNode`, an array by `ArrayNode`, and strings, numbers, booleans, and null by their corresponding value nodes. `ObjectMapper` provides key APIs for moving back and forth between JSON trees and Java objects:

- `readTree(...)`: reads JSON into a `JsonNode` tree.
- `valueToTree(...)`: converts a Java object into a JSON tree.
- `treeToValue(...)`: converts a JSON tree into a specific Java type.
- `convertValue(...)`: converts a Java value or node to a target type via Jackson's mapping mechanism.

The Tree Model is useful when the JSON structure varies, when only part of the data needs processing, or when JSON must be transformed before creating a DTO. If the schema is known and the entire payload just needs conversion, direct Data Binding is usually more concise.

## 1. JSON trees and Java objects are two different models

A Java object has concrete types, fields, methods, constructors, and access rules. JSON only describes a data structure consisting of objects, arrays, and scalar values. The Tree Model represents JSON structure as nodes that can be traversed and manipulated in memory.

Example JSON:

```json
{
  "id": 42,
  "name": "An",
  "active": true,
  "roles": ["USER", "EDITOR"],
  "address": {
    "city": "Ho Chi Minh City",
    "postalCode": null
  }
}
```

The corresponding tree can be visualized as follows:

```mermaid
flowchart TD
    A[ObjectNode] --> B[id: NumericNode 42]
    A --> C[name: TextNode An]
    A --> D[active: BooleanNode true]
    A --> E[roles: ArrayNode]
    E --> E1[TextNode USER]
    E --> E2[TextNode EDITOR]
    A --> F[address: ObjectNode]
    F --> G[city: TextNode Ho Chi Minh City]
    F --> H[postalCode: NullNode]
```

The Tree Model does not automatically know that node `id` is a `long`, `name` is a property of class `User`, or `roles` is `List<String>`. It only stores JSON data types and nested structure. When converting a tree to a POJO, the application must provide the target Java type so Jackson can perform the mapping.

## 2. Reading JSON into a tree with `readTree()`

When JSON is already in a `String`, it can be read directly:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

String json = """
        {
          "id": 42,
          "name": "An",
          "active": true,
          "roles": ["USER", "EDITOR"]
        }
        """;

JsonNode root = mapper.readTree(json);
```

`root` is the root node. In this example, it is an `ObjectNode` because the root JSON is an object. `readTree()` also has overloads reading from `InputStream`, `Reader`, `byte[]`, and other data sources supported by Jackson.

If the JSON source is a file, there is no need to read the entire file into a string first:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

try (InputStream input = Files.newInputStream(Path.of("user.json"))) {
    JsonNode root = mapper.readTree(input);
    // Continue processing root within this scope.
}
```

`readTree()` still builds the tree in memory. For very large JSON, the tree can consume substantial memory; when you need to process token by token without holding the entire structure, consider the Streaming API (`JsonParser`).

## 3. Accessing properties in `JsonNode`

`JsonNode` provides several ways to get child nodes. Two common methods are `get()` and `path()`.

### 3.1. Using `get()`

```java
JsonNode nameNode = root.get("name");

if (nameNode != null) {
    String name = nameNode.asText();
}
```

`get("name")` returns `null` if the object lacks that field. If the field exists and its JSON value is `null`, the method returns a `NullNode`, not Java `null`.

### 3.2. Using `path()`

```java
String city = root.path("address").path("city").asText("Unknown");
```

`path()` returns `MissingNode` when the field does not exist. Therefore, you can chain multiple `path()` calls without checking for Java `null` after each level. `asText("Unknown")` uses the default value if the node cannot provide an appropriate text value.

### 3.3. Distinguishing missing fields and null fields

When handling input data, distinguish:

- Field does not exist: `get()` returns Java `null`, while `path()` returns `MissingNode`.
- Field has a JSON null value: the node is `NullNode`.
- Field has an empty value: e.g., `TextNode` containing `""`, empty `ArrayNode`, or empty `ObjectNode`.

For example:

```java
JsonNode missing = root.path("unknownField");
JsonNode postalCode = root.path("address").path("postalCode");

System.out.println(missing.isMissingNode()); // true if field does not exist
System.out.println(postalCode.isNull());     // true if JSON specifies null
```

`has()` and `hasNonNull()` are also useful:

```java
boolean fieldExists = root.has("name");
boolean fieldHasValue = root.hasNonNull("name");
```

`has()` returns true when the field exists even if its value is JSON null. `hasNonNull()` returns true only if the field exists and is not `NullNode`.

### 3.4. Reading values by type

Commonly used methods:

| Method | Purpose |
|---|---|
| `asText()` | Gets value as text when the node supports conversion. |
| `asInt()` / `asInt(defaultValue)` | Gets integer value or default value. |
| `asLong()` | Gets long value. |
| `asDouble()` | Gets double value. |
| `asBoolean()` | Gets boolean value. |
| `isTextual()` | Checks if node is a string. |
| `isIntegralNumber()` | Checks if node is an integer number. |
| `isNumber()` | Checks if node is a number. |
| `isBoolean()` | Checks if node is a boolean. |
| `isObject()` / `isArray()` | Checks object or array structure. |
| `isNull()` / `isMissingNode()` | Distinguishes JSON null and non-existent field. |

`asXxx()` methods generally attempt conversion and may return a default value if the node is incompatible. If exact data types are strictly required, check `isTextual()`, `isIntegralNumber()`, or the corresponding node type before reading.

```java
JsonNode ageNode = root.path("age");
if (!ageNode.isIntegralNumber()) {
    throw new IllegalArgumentException("age must be an integer JSON number");
}
int age = ageNode.intValue();
```

## 4. Traversing objects and arrays

With an object, you can iterate over pairs of field name and node:

```java
Iterator<Map.Entry<String, JsonNode>> fields = root.fields();

while (fields.hasNext()) {
    Map.Entry<String, JsonNode> field = fields.next();
    System.out.println(field.getKey() + " = " + field.getValue());
}
```

Other traversal APIs:

- `fieldNames()` returns an iterator of field names.
- `fields()` returns an iterator of name and node pairs.
- `elements()` returns an iterator of child nodes.
- `size()` returns the direct element count of the object or array.

With an array, you can access by index:

```java
JsonNode roles = root.path("roles");

if (roles.isArray()) {
    for (JsonNode role : roles) {
        System.out.println(role.asText());
    }
}
```

Or access a specific element with `get(index)`/`path(index)`. Check `isArray()` and index bounds if the index comes from external data.

## 5. Converting a Java object to a JSON tree with `valueToTree()`

When you already have a Java object and want to work with its JSON structure, you can use `valueToTree()`:

```java
User user = new User(42L, "An", true);

ObjectNode userNode = mapper.valueToTree(user);
```

Jackson uses active serialization rules to build the node tree. Annotations such as `@JsonProperty`, `@JsonIgnore`, naming strategies, custom serializers, and registered modules can affect the result just like when writing JSON.

Example Java class:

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

    public String getName() {
        return name;
    }

    public boolean isActive() {
        return active;
    }
}
```

`valueToTree()` returns a JSON node, not a JSON string. If you need to send the content over HTTP or write it to a file, you can subsequently use `writeValueAsString()` or `writeValue()` on the node.

```java
JsonNode tree = mapper.valueToTree(user);
String json = mapper.writeValueAsString(tree);
```

There is no need to serialize an object to a string and then call `readTree()` just to get a tree:

```java
// Unnecessary round-trip conversion:
String json = mapper.writeValueAsString(user);
JsonNode tree = mapper.readTree(json);

// More direct:
JsonNode tree = mapper.valueToTree(user);
```

`valueToTree()` uses Jackson's internal conversion mechanism and avoids creating an intermediate JSON string.

## 6. Converting a JSON tree to a POJO with `treeToValue()`

When a JSON tree has a structure matching a Java class, use `treeToValue()`:

```java
JsonNode root = mapper.readTree(json);
User user = mapper.treeToValue(root, User.class);
```

Jackson uses the deserializer for type `User` to map the properties in the tree. Rules such as `@JsonProperty`, `@JsonCreator`, modules, and unknown property settings remain active according to the mapper in use.

For example, if `root` contains:

```json
{
  "id": 42,
  "name": "An",
  "active": true
}
```

then `treeToValue(root, User.class)` creates a `User` with the corresponding values. If the node does not fit the target type—such as a root node being an array while the target type is a regular POJO—Jackson can throw a mapping error.

### 6.1. Generic types when converting trees

`treeToValue()` with `Class<T>` is convenient for concrete types. With `List<User>` or generic wrappers, preserve full type information using `JavaType`, `TypeReference`, or `ObjectReader`.

You can use `convertValue()` with `TypeReference`:

```java
JsonNode root = mapper.readTree(json);

List<User> users = mapper.convertValue(
        root,
        new TypeReference<List<User>>() {}
);
```

Or construct a `JavaType`:

```java
JavaType userListType = mapper.getTypeFactory()
        .constructCollectionType(List.class, User.class);

List<User> users = mapper.convertValue(root, userListType);
```

The key point is not to use `List.class` if you need Jackson to instantiate each element as `User`; pass the full generic type.

## 7. Distinguishing `treeToValue()`, `convertValue()`, and `readValue()`

These three APIs have closely related goals, but take different inputs:

| API | Input | Goal |
|---|---|---|
| `readValue(json, User.class)` | JSON string, bytes, or stream | Parse JSON and create a Java object. |
| `treeToValue(node, User.class)` | Already created `TreeNode`/`JsonNode` | Convert JSON tree into a Java object. |
| `convertValue(source, User.class)` | Any Jackson-supported Java value or node | Map source value to target type via Jackson's conversion mechanism. |
| `valueToTree(user)` | Java object | Create a JSON tree from an object. |

`convertValue()` is not a JSON string parser. For example, if variable `source` is a `String` containing JSON text, calling `convertValue(source, User.class)` treats `source` as a Java `String` value rather than parsing the string content into a JSON object. When input is JSON text, use `readValue()` or `readTree()`.

```java
// Correct: parse JSON text into User.
User user = mapper.readValue(jsonText, User.class);

// Correct: parse into a tree, then convert tree to User.
JsonNode node = mapper.readTree(jsonText);
User fromTree = mapper.treeToValue(node, User.class);

// Do not use convertValue to parse JSON String content.
// User wrong = mapper.convertValue(jsonText, User.class);
```

`convertValue()` uses Jackson's internal mapping mechanism and usually goes through an intermediate token representation without generating a textual JSON string. It is useful when converting among DTOs, maps, nodes, and other Java types. However, it should not be treated as a cast or a guarantee that any conversion between two classes is valid; the source and target types must still have compatible mapping rules.

## 8. Editing the JSON tree

`JsonNode` is the base type for reading trees. When structural modifications are needed, operations are usually done via `ObjectNode` and `ArrayNode`.

### 8.1. Adding or updating fields

```java
ObjectNode object = (ObjectNode) mapper.readTree(json);

object.put("verified", true);
object.put("displayName", "An Nguyen");
object.putNull("temporaryCode");
object.set("metadata", mapper.createObjectNode().put("source", "import"));
```

`put()` methods have overloads for string, boolean, and numeric types. `putNull()` assigns JSON null. `set()` takes a child node and attaches it to the object.

### 8.2. Removing fields

```java
object.remove("temporaryCode");
```

If multiple fields need to be removed:

```java
object.remove(List.of("internalNote", "debugInfo"));
```

Removing a field differs from setting a field to null. After `remove()`, the property no longer exists; after `putNull()`, the property still exists with a JSON null value.

### 8.3. Working with arrays

```java
JsonNode rolesNode = object.path("roles");
if (rolesNode.isArray()) {
    ArrayNode roles = (ArrayNode) rolesNode;
    roles.add("AUDITOR");
    roles.remove(0);
}
```

Before casting, ensure the node is actually an array. You can create a new array via `mapper.createArrayNode()` and append values using `add()`.

### 8.4. Creating a new tree

```java
ObjectNode event = mapper.createObjectNode();
event.put("eventType", "USER_CREATED");
event.put("userId", 42L);

ArrayNode tags = mapper.createArrayNode();
tags.add("audit");
tags.add("account");

event.set("tags", tags);
```

`ObjectMapper.createObjectNode()` and `createArrayNode()` let you construct JSON trees without manually parsing JSON strings.

## 9. Copying trees and avoiding unintended data mutation

Object and array nodes are mutable. If multiple parts of a program hold references to the same tree, editing a node can affect other places using the same node.

When an independent copy is needed before editing, use `deepCopy()`:

```java
ObjectNode original = (ObjectNode) mapper.readTree(json);
ObjectNode workingCopy = original.deepCopy();

workingCopy.put("status", "PROCESSED");
workingCopy.remove("internalNote");
```

`deepCopy()` also copies mutable child nodes. For immutable scalar nodes, Jackson can reuse the corresponding node. What matters is that the copied object/array does not share mutable structures in a way that lets edits propagate back into the original tree.

Do not cast every node to `ObjectNode` or `ArrayNode` without checking the type first. A root node can be a string, number, boolean, or null. An invalid cast throws `ClassCastException`.

## 10. Example transforming JSON before creating a DTO

Suppose the system receives data from a legacy service where the field name is `user_name`, while the internal DTO uses `username`. You can read it into a tree, inspect it, and normalize field names before converting into a DTO.

```java
String incomingJson = """
        {
          "user_name": "An",
          "age": 25,
          "legacy_code": "OLD-42"
        }
        """;

JsonNode parsed = mapper.readTree(incomingJson);
if (!parsed.isObject()) {
    throw new IllegalArgumentException("Expected a JSON object");
}

ObjectNode normalized = ((ObjectNode) parsed).deepCopy();
JsonNode legacyName = normalized.remove("user_name");
if (legacyName != null) {
    normalized.set("username", legacyName);
}
normalized.remove("legacy_code");

UserImportRequest request = mapper.treeToValue(
        normalized,
        UserImportRequest.class
);
```

The process consists of three clear steps:

1. `readTree()` parses JSON and creates the tree.
2. `ObjectNode` is modified to rename the field and remove legacy data.
3. `treeToValue()` maps the normalized tree into the target DTO.

This approach is useful when integrating multiple schema versions or variable input structures. If you only need to rename a fixed field and the schema does not vary, `@JsonAlias`, `@JsonProperty`, or a naming strategy can be simpler.

## 11. Converting trees with generic types and `ObjectReader`

When one kind of tree is frequently converted into the same type, you can create an `ObjectReader` bound to the target type:

```java
JavaType userListType = mapper.getTypeFactory()
        .constructCollectionType(List.class, User.class);

ObjectReader userListReader = mapper.readerFor(userListType);

JsonNode root = mapper.readTree(json);
List<User> users = userListReader.readValue(root.traverse(mapper));
```

`JsonNode.traverse(mapper)` creates a parser walking through the tree's tokens. `ObjectReader` reads those tokens as `List<User>`. This approach is useful when you need to reuse the reader or want to apply streaming/databinding APIs on an existing tree.

For a simple one-off conversion, `convertValue(root, userListType)` is usually shorter. Choose the API that fits your needs and make sure full generic types are supplied.

## 12. Impact of annotations and mapper configuration

Conversions through the Tree Model still use the mapper's serialization/deserialization rules. For example:

- `@JsonProperty` affects field names written to the tree or read from the tree.
- `@JsonIgnore` can exclude a property when an object is converted to a tree.
- `@JsonCreator` determines how objects are instantiated when converting a tree to a POJO.
- `@JsonInclude` affects which properties are included in the tree during serialization.
- Naming strategies, date/time modules, and custom serializers/deserializers remain active.

Therefore, `valueToTree(user)` does not necessarily produce a field-by-field copy of the Java object. It creates a tree according to the **JSON contract** Jackson is applying. Ignored or unrecognized fields may be omitted. If you need to clone a Java object to preserve internal state, the Tree Model is not a general-purpose cloning tool.

## 13. Known limitations of the Tree Model

The Tree Model represents JSON structure at the data level and does not preserve all details of the original text.

- Whitespace, line breaks, and indentation are not preserved as in the source JSON.
- Original number formatting may be normalized according to node type and serializer when written back.
- The Tree Model does not store Java methods, constructors, or reference relationships.
- Converting a tree to a POJO can still fail if the target type is incompatible.
- Large trees can consume more memory than sequential token processing.
- Certain nodes can be mutable; `deepCopy()` is required for independent editing.

The Tree Model also does not replace validation. A tree with an integer `age` field can still hold a negative value; after mapping to a DTO, the application must still enforce business rules.

## 14. Choosing between Data Binding, Tree Model, and Streaming API

| Need | Suitable approach |
|---|---|
| JSON has a stable schema, want to create POJOs directly | Data Binding with `readValue()` |
| Only need a few fields or flexible structure inspection | Tree Model with `readTree()` |
| Need to rename, add, remove, or transform nodes before creating DTO | Tree Model with `ObjectNode`/`ArrayNode` |
| Want to turn a POJO into a JSON structure for manipulation | `valueToTree()` |
| Want to turn an existing tree into a POJO | `treeToValue()` or `convertValue()` |
| Need to convert a Java value to another type without JSON text | `convertValue()` |
| Very large data requiring token-by-token processing and bounded memory | Streaming API with `JsonParser`/`JsonGenerator` |
| Target type is a collection or generic wrapper | `TypeReference`, `JavaType`, or `ObjectReader` |

## 15. Comprehensive example: reading JSON, modifying a tree, and converting to a Java object

The following example combines commonly used operations:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

public class JsonTreeConversionExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        String json = """
                {
                  "user_name": "An",
                  "age": 25,
                  "internal_note": "imported from legacy system"
                }
                """;

        // 1. JSON text -> JsonNode tree.
        JsonNode parsed = mapper.readTree(json);
        if (!parsed.isObject()) {
            throw new IllegalArgumentException("Expected object JSON");
        }

        // 2. Copy to avoid mutating original tree.
        ObjectNode normalized = ((ObjectNode) parsed).deepCopy();

        // 3. Rename field and remove internal field.
        JsonNode username = normalized.remove("user_name");
        if (username != null) {
            normalized.set("username", username);
        }
        normalized.remove("internal_note");

        // 4. Tree -> Java DTO.
        UserImportRequest request = mapper.treeToValue(
                normalized,
                UserImportRequest.class
        );

        // 5. Java DTO -> tree -> JSON text.
        JsonNode outputTree = mapper.valueToTree(request);
        String outputJson = mapper.writeValueAsString(outputTree);

        System.out.println(outputJson);
    }
}
```

In the example, `UserImportRequest` is a DTO with properties `username` and `age`. The JSON output is regenerated according to the serialization rules of the DTO class and mapper. The `internal_note` data was stripped prior to mapping; other fields are kept only if they match the target type and active configuration.

## 16. Common pitfalls

### 16.1. Calling `convertValue()` to parse a JSON string

`convertValue()` treats the input string as a Java `String` value. To parse JSON text content, use `readValue()` or `readTree()`.

### 16.2. Casting nodes without checking

Casting `JsonNode` to `ObjectNode` when the root node is an array or scalar will throw `ClassCastException`. Check `isObject()` or `isArray()` before casting.

### 16.3. Confusing missing fields with null fields

`get()` returns Java null when a field is missing, while a JSON null value is a `NullNode`. `has()` and `hasNonNull()` have different meanings. Preserve this distinction if update logic depends on whether the client sent the field.

### 16.4. Using `asInt()` without checking type

`asInt()` can return a default value when a node cannot be converted to an integer. If a field must be a JSON integer, check `isIntegralNumber()` before calling `intValue()`.

### 16.5. Using the Tree Model for overly large data

`readTree()` constructs the entire tree in memory. For very large files or long streams, use the Streaming API to process token by token or element by element.

### 16.6. Treating `valueToTree()` as object cloning

`valueToTree()` produces a JSON representation according to serializers and configuration. Ignored internal fields or fields outside the JSON contract will not be preserved. To clone a domain object, use a constructor/copy method or a mechanism dedicated to the data model.

### 16.7. Ignoring mapping errors after building a tree

A valid JSON tree can still be incompatible with a DTO. `treeToValue()` and `convertValue()` can still throw errors if a field has the wrong type, lacks a creator property, or violates configuration. Handle errors at the conversion boundary and enforce business validation afterward.

Converting between JSON trees and Java objects lets an application combine the flexibility of the Tree Model with the explicit typing of POJOs. `readTree()` creates a tree from JSON; `valueToTree()` creates a tree from an object; `treeToValue()` or `convertValue()` turns a tree back into a Java type. When working with trees, check node types, distinguish missing fields from null, copy before editing when the original must be preserved, and supply full generic types for collections or wrappers. Choose the Tree Model when structural inspection or transformation is needed; choose direct Data Binding when the schema is clear; and use the Streaming API when large data requires sequential processing.
