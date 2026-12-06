# Role of `JsonNode` in Jackson's Tree Model

## 1. What Is the Tree Model in Jackson?

JSON has a hierarchical structure: an object can contain properties, and each property can be a scalar value, another object, or an array. Jackson provides the **Tree Model** to represent that structure as a tree of Java objects in memory.

In the Tree Model, each element of the tree is represented by an object of type `JsonNode` or one of its subclasses. Thus, `JsonNode` is the foundational type for reading, traversing, inspecting, and manipulating JSON data when the program does not know the full data structure in advance or does not want to map it immediately to a specific Java class.

For example, the following JSON has a root object, a nested object, and an array:

```json
{
  "id": 101,
  "name": "Lan",
  "active": true,
  "profile": {
    "city": "Da Nang"
  },
  "roles": ["admin", "editor"],
  "nickname": null
}
```

The corresponding tree can be visualized as follows:

```text
JsonNode (root object)
├── "id"        -> number node: 101
├── "name"      -> string node: "Lan"
├── "active"    -> boolean node: true
├── "profile"   -> ObjectNode
│   └── "city"  -> string node: "Da Nang"
├── "roles"     -> ArrayNode
│   ├── element 0 -> string node: "admin"
│   └── element 1 -> string node: "editor"
└── "nickname"  -> NullNode
```

Branches represent containment relationships; leaf nodes hold values such as strings, numbers, booleans, or `null`. An array is also a node in the tree, and its elements are child nodes.

## 2. Where Does `JsonNode` Sit in Jackson's Architecture?

Jackson is typically used through components belonging to two main functional layers:

- **Jackson Core** provides stream-level JSON processing APIs. `JsonFactory` creates `JsonParser` to read JSON tokens and `JsonGenerator` to write JSON tokens.
- **Jackson Databind** provides `ObjectMapper`, data mapping mechanisms, and the Tree Model. `JsonNode` belongs to the Tree Model of the `jackson-databind` module.

When calling `ObjectMapper.readTree(...)`, Jackson reads the JSON content and constructs the corresponding nodes. When writing a tree with `ObjectMapper.writeValue(...)` or `writeValueAsString(...)`, Jackson traverses the tree and generates JSON content.

```text
JSON text
    |
    v
JsonFactory / JsonParser          (Jackson Core)
    |
    v
ObjectMapper                      (Jackson Databind)
    |
    v
Root JsonNode
    |
    +-- ObjectNode
    +-- ArrayNode
    +-- value nodes

JsonNode tree -- ObjectMapper / JsonGenerator --> JSON text
```

`ObjectMapper` is a convenient entry point for the application. `JsonNode` is the data type the application receives when choosing to read JSON into a tree. The two components have distinct roles: `ObjectMapper` coordinates the conversion, while the nodes store the converted structure and values.

## 3. `JsonNode` as the Common Abstract Type for Nodes

`JsonNode` is an abstract class serving as a unified interface for different kinds of JSON elements. Thanks to this, a variable of type `JsonNode` can reference a root node, an object node, an array node, or a value node. The program can traverse the tree without knowing the concrete class of every node in advance.

Commonly encountered classes include:

| Class or Node Group | Representation | JSON Example |
|---|---|---|
| `ObjectNode` | An object consisting of property name and value pairs | `{"name":"Lan"}` |
| `ArrayNode` | An ordered array of elements | `["admin","editor"]` |
| `TextNode` | A string value | `"Lan"` |
| Numeric classes such as `IntNode`, `LongNode`, `DecimalNode` | Numeric values with appropriate representation types | `101`, `12.5` |
| `BooleanNode` | True or false value | `true` |
| `NullNode` | JSON `null` value | `null` |

`ObjectNode` and `ArrayNode` are container nodes that can have child nodes. Nodes such as `TextNode`, `BooleanNode`, `NullNode`, and numeric nodes are value nodes. This classification helps the program know whether a node can be traversed further as a structure or simply holds a value.

Jackson also has `MissingNode`, a special node used to represent the case where an accessed path does not exist. `MissingNode` is not equivalent to `NullNode`: `NullNode` represents a `null` value present in the JSON, whereas `MissingNode` represents not finding a node at the requested path.

## 4. Reading JSON into a Tree and Obtaining the Root `JsonNode`

To use the Tree Model, the project needs the `jackson-databind` module on the classpath. Then, create an `ObjectMapper` and call `readTree`:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public class ReadJsonTree {
    public static void main(String[] args) throws Exception {
        String json = "{\"id\":101,\"name\":\"Lan\","
                + "\"profile\":{\"city\":\"Da Nang\"},"
                + "\"roles\":[\"admin\",\"editor\"]}";

        ObjectMapper mapper = new ObjectMapper();
        JsonNode root = mapper.readTree(json);

        System.out.println(root.isObject());
        System.out.println(root.path("name").asText());
        System.out.println(root.path("profile").path("city").asText());
    }
}
```

`readTree` returns `JsonNode` because the type of the root node depends on the input JSON. If the input is an object, the actual root node is an `ObjectNode`; if the input is an array, the root node is an `ArrayNode`. Declaring the variable as `JsonNode` allows the code to handle both cases and check the node type before performing specific operations.

Commonly used read methods:

- `get("field")` retrieves a child node by property name. If the property does not exist, the method returns Java `null`.
- `path("field")` also accesses a property, but returns `MissingNode` if not found. Thus, you can chain multiple `path` calls to navigate deep into the structure without checking for `null` after each step.
- `get(index)` or `path(index)` accesses an array element by zero-based index.
- `at("/profile/city")` locates a node by JSON Pointer. The result is also `MissingNode` if the path does not match.

Example accessing a nested object and the first element of an array:

```java
String city = root.path("profile").path("city").asText();
String firstRole = root.path("roles").path(0).asText();

JsonNode cityNode = root.at("/profile/city");
```

With JSON Pointer, `/` separates path segments. If a property name contains `~` or `/`, they must be encoded as `~0` and `~1`, respectively, according to JSON Pointer rules.

## 5. Checking Node Types Before Extracting Values

Because `JsonNode` can represent many kinds of data, you should not assume a property always has the expected type. Common type-checking methods include:

| Method | Meaning |
|---|---|
| `isObject()` | Node is a JSON object |
| `isArray()` | Node is a JSON array |
| `isTextual()` | Node is a string |
| `isNumber()` | Node is a number |
| `isIntegralNumber()` / `isFloatingPointNumber()` | Node is an integer / floating-point number |
| `isBoolean()` | Node is a boolean |
| `isNull()` | Node represents JSON `null` |
| `isMissingNode()` | Node marks a non-existent path |

For example, only read `age` as an integer when the node is actually an integral number within the `int` range:

```java
JsonNode ageNode = root.path("age");

if (ageNode.isIntegralNumber() && ageNode.canConvertToInt()) {
    int age = ageNode.intValue();
    System.out.println(age);
} else {
    System.out.println("age is not a valid integer");
}
```

Methods such as `asText()`, `asInt()`, and `asBoolean()` help convert values to corresponding Java types. Some `as...` methods may return default values when the node is missing or cannot be converted. When you need to distinguish valid data from mistyped data, check the node type first, or use methods taking a default value like `asInt(0)` intentionally.

### Distinguishing a Missing Property, a `null` Property, and a Property with a Value

These three states often need to be handled differently:

```java
boolean containsNickname = root.has("nickname");
boolean nicknameHasValue = root.hasNonNull("nickname");

JsonNode absentByGet = root.get("phone");
JsonNode absentByPath = root.path("phone");
```

- `has("nickname")` returns `true` if the property exists, even when its value is `null`.
- `hasNonNull("nickname")` returns `true` only when the property exists and its value is not JSON `null`.
- `get("phone")` returns Java `null` when the `phone` property is absent.
- `path("phone").isMissingNode()` returns `true` when that property is absent.

Distinguishing these states is especially useful when handling APIs: an omitted property might mean “no information sent,” whereas a property with value `null` might mean “explicitly cleared” or “has no value.” The exact meaning depends on the API contract.

## 6. Iterating Over Child Nodes in the Tree

For an `ObjectNode`, `fields()` provides pairs of property names and value nodes. For an `ArrayNode`, `elements()` provides element nodes. `fieldNames()` returns only property names.

```java
JsonNode profile = root.path("profile");
if (profile.isObject()) {
    var fields = profile.fields();
    while (fields.hasNext()) {
        var entry = fields.next();
        System.out.println(entry.getKey() + " = " + entry.getValue());
    }
}

JsonNode roles = root.path("roles");
if (roles.isArray()) {
    for (JsonNode role : roles) {
        System.out.println(role.asText());
    }
}
```

The important point is that each child node still has type `JsonNode`. Thus, inside a loop iterating over an array, elements can be strings, numbers, objects, or other arrays. If the structure is not fixed, check the type of each element before processing.

## 7. Modifying the Tree with `ObjectNode` and `ArrayNode`

`JsonNode` provides unified read access, while structural modifications are performed through concrete container node classes:

- `ObjectNode` uses `put(...)` to add or replace a scalar value, `set(...)` to assign a `JsonNode`, and `remove(...)` to delete a property.
- `ArrayNode` uses `add(...)` to append an element to the end of the array, along with methods to insert, replace, or remove elements when needed.
- `deepCopy()` creates a deep copy of a subtree so you can modify the copy while preserving the original tree.

The following example adds a property, updates a nested object, and appends an element to an array:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

ObjectNode edited = ((ObjectNode) root).deepCopy();

edited.put("verified", true);

JsonNode profileNode = edited.get("profile");
if (profileNode != null && profileNode.isObject()) {
    ((ObjectNode) profileNode).put("country", "Vietnam");
}

JsonNode rolesNode = edited.get("roles");
if (rolesNode != null && rolesNode.isArray()) {
    ((ArrayNode) rolesNode).add("reviewer");
}

edited.remove("nickname");
```

This snippet assumes the root node is an object, so it casts to `ObjectNode`. In a program handling unfixed JSON, check `root.isObject()` before casting. Similarly, only cast a child node to `ObjectNode` or `ArrayNode` after confirming the appropriate node type.

Value nodes such as `TextNode` or `IntNode` are generally treated as immutable values. When you need to change a value inside an object, update the container node with `put` or `set` rather than trying to mutate the value node directly.

## 8. Converting Between `JsonNode` and Java Objects

The Tree Model does not preclude mapping data to POJOs. It lets the program choose when to perform the mapping:

```java
// Convert a JSON tree to a Java class with a known structure.
User user = mapper.treeToValue(root, User.class);

// Convert a Java object to a JSON tree.
JsonNode userTree = mapper.valueToTree(user);

// Write the modified tree as a human-readable JSON string.
String output = mapper.writerWithDefaultPrettyPrinter()
        .writeValueAsString(edited);
```

`treeToValue(...)` is useful when you have already read JSON into a tree, inspected or modified certain fields, and then want to convert the needed data into a Java class. `valueToTree(...)` works in the reverse direction: converting a Java object into a tree so it can be traversed or manipulated using the `JsonNode` API.

Jackson also has `convertValue(...)` to convert between mappable data types. Choose the method that clearly expresses the operation's intent: `readTree` to read into a tree, `treeToValue` to convert a tree into a POJO, and `valueToTree` to convert an object into a tree.

## 9. When Should You Use the Tree Model?

`JsonNode` is suitable when JSON structure varies by data source, when the program only needs a few fields, or when part of the JSON needs to be modified before writing it back out. For example, a service receiving multiple response versions from an API can check the `status` field and then only read the `payload` branch if that branch exists.

Jackson's three common approaches can be compared as follows:

| Processing Approach | Characteristics | Consider When |
|---|---|---|
| Streaming API (`JsonParser` / `JsonGenerator`) | Sequential token processing without keeping the whole document in memory | Data is very large or detailed control over the processing flow is needed |
| Tree Model (`JsonNode`) | Builds the entire structure into a traversable and editable tree | Structure is flexible, multiple branches need inspection, or JSON needs editing |
| Data Binding (POJO) | Maps JSON directly into strongly typed Java classes | Data structure is stable and the domain model is already defined |

The Tree Model has several limitations to keep in mind:

1. Jackson must hold the document's nodes in memory. For very large documents, building the entire tree can consume more memory than streaming processing.
2. `JsonNode` is flexible but offers fewer compile-time type guarantees than POJOs. The program must check node types and field presence when reading untrusted data.
3. The tree represents JSON structure and values, not a verbatim copy of the input document. Whitespace and original formatting are not preserved as part of the tree; when written back, Jackson produces JSON according to the current write configuration.
4. Successfully reading a tree does not mean the data is valid under business rules. Constraints such as required fields, value ranges, and cross-field relationships still need to be validated separately.

## 10. Principles for Using `JsonNode` Effectively

- Keep variables typed as `JsonNode` when the structure may vary; only cast to `ObjectNode` or `ArrayNode` after checking `isObject()` or `isArray()`.
- Use `path(...)` when you want safe path chaining against missing nodes; use `get(...)` when you need to explicitly distinguish Java `null` caused by a missing property.
- Distinguish `NullNode` and `MissingNode` so the meaning of input data is not lost.
- Check node types before calling value-extraction methods if data might be mistyped.
- Use `deepCopy()` before editing if you need to preserve the original tree.
- Choose POJOs for stable structures and the Streaming API for large documents; use the Tree Model when the flexibility of a tree structure brings clear benefits.

## 11. Conclusion

`JsonNode` is the central abstract type of Jackson's Tree Model. It enables applications to represent JSON as a tree of Java objects, access branches and elements, inspect data types, distinguish `null` values from missing nodes, and collaborate with `ObjectNode` and `ArrayNode` to edit structures. Through `ObjectMapper`, a tree can be constructed from JSON, converted to POJOs, or written back out as JSON. Consequently, the Tree Model is a suitable choice when an application needs flexible JSON handling without yet being able or needing to map all data into a fixed Java class.
