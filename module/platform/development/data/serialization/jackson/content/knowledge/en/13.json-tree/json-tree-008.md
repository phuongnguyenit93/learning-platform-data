# Creating and Modifying `ObjectNode`, `ArrayNode`

## 1. Role of ObjectNode and ArrayNode in the Tree Model

Jackson's Tree Model represents a JSON document as a tree of nodes in memory. `JsonNode` is the base type for reading and traversing the tree. When creating or modifying structures, the two most important classes are:

- **`ObjectNode`:** represents a JSON object, consisting of property name and value pairs.
- **`ArrayNode`:** represents a JSON array, consisting of ordered elements.

Example JSON:

```json
{
  "id": 101,
  "name": "Lan",
  "profile": {
    "city": "Da Nang"
  },
  "roles": ["admin", "editor"]
}
```

In this tree, the root node and `profile` are `ObjectNode`; `roles` is `ArrayNode`; values such as `101`, `"Lan"`, and `"admin"` are value nodes.

`JsonNode` provides the common API for reading, type-checking, and traversing. `ObjectNode` and `ArrayNode` add structural mutation operations such as adding, replacing, inserting, and removing. Value nodes such as `TextNode`, `IntNode`, `BooleanNode`, and `NullNode` are generally considered immutable; to change a property's value, the program updates the container node that holds it.

## 2. Creating nodes with ObjectMapper

`ObjectMapper` provides two convenient methods for creating container nodes:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

ObjectMapper mapper = new ObjectMapper();

ObjectNode object = mapper.createObjectNode();
ArrayNode array = mapper.createArrayNode();
```

The two created nodes are empty:

- `object` initially corresponds to `{}`.
- `array` initially corresponds to `[]`.

These are mutable objects. You can add properties or elements and then write the tree to JSON using `ObjectMapper.writeValueAsString(...)`.

### Creating an object with scalar values

`ObjectNode.put(...)` has overloads for common data types:

```java
ObjectNode user = mapper.createObjectNode();

user.put("id", 101L);
user.put("name", "Lan");
user.put("active", true);
user.put("score", 9.5);
```

Jackson creates value nodes matching the passed Java types. You can write integers, floating-point numbers, booleans, and strings without manually instantiating `IntNode`, `TextNode`, or `BooleanNode`.

### Creating a nested object

`putObject(fieldName)` creates a child `ObjectNode`, attaches it to the specified property, and returns the child node for further manipulation:

```java
ObjectNode user = mapper.createObjectNode();
user.put("id", 101L);
user.put("name", "Lan");

ObjectNode profile = user.putObject("profile");
profile.put("city", "Da Nang");
profile.put("country", "Vietnam");
```

After calling `putObject("profile")`, `profile` is already part of the `user` tree. There is no need to call `set` afterward to attach the child node.

### Creating a nested array

`putArray(fieldName)` creates an empty `ArrayNode` at the specified property and returns the array to add elements:

```java
ArrayNode roles = user.putArray("roles");
roles.add("admin");
roles.add("editor");
```

Objects and arrays can be combined across multiple levels. Each created child node becomes part of the tree as soon as `putObject` or `putArray` is called.

## 3. Adding and replacing properties in ObjectNode

`ObjectNode` stores properties by name. Common operations include:

| Method | Effect |
|---|---|
| `put(name, value)` | Adds a property or replaces the current value with a node matching the Java type |
| `putNull(name)` | Adds or replaces a property with JSON `null` |
| `set(name, node)` | Attaches an already created `JsonNode` as the property value |
| `putObject(name)` | Creates a child object and returns the child `ObjectNode` |
| `putArray(name)` | Creates a child array and returns the child `ArrayNode` |
| `remove(name)` | Removes a property by name |
| `removeAll()` | Removes all properties from the object |

### put adds or replaces a value

If the property does not yet exist, `put` adds a new property. If the property already exists, the old value is replaced:

```java
ObjectNode user = mapper.createObjectNode();
user.put("name", "Lan");

user.put("name", "Lan Nguyen"); // Replaces old value
user.put("age", 28);             // Adds new property
```

Because `put` both adds and replaces, the program does not need to check whether the property already exists before updating if both cases share the same intent.

### putNull to write JSON null

When you want a property to be present with a JSON null value, use `putNull`:

```java
user.putNull("middleName");
```

The result has property `middleName` with JSON token `null`. This differs from omitting the property or calling `remove("middleName")`.

### set to attach an existing node

When the value is already a `JsonNode`, use `set`:

```java
ObjectNode address = mapper.createObjectNode();
address.put("city", "Da Nang");
address.put("postalCode", "550000");

user.set("address", address);
```

`set` is useful when a node is created in another part of the program or obtained from a parsed tree. If you want to reuse the same node across multiple independent branches, attach a deep copy using `deepCopy()` so subsequent edits do not unintentionally affect shared data.

## 4. Removing properties in ObjectNode

`remove(name)` deletes a property. If the property does not exist, the object remains unchanged:

```java
user.remove("temporaryToken");
```

If you need to remove all properties and reset the object to `{}`, use `removeAll()`:

```java
user.removeAll();
```

You can check before deleting using `has(name)` or get the node with `get(name)`. The `remove` method returns the removed node if the property existed, or Java null if not found. This is useful when you need to log or process the old value:

```java
JsonNode oldValue = user.remove("status");
if (oldValue != null) {
    System.out.println("Removed status: " + oldValue);
}
```

Do not confuse removing a property with assigning JSON null:

```java
user.putNull("middleName"); // Property still exists, value is null
user.remove("middleName"); // Property is no longer in the object
```

These two outcomes have different meanings for APIs, especially when clients use JSON to perform partial updates.

## 5. Adding elements to ArrayNode

Arrays are ordered and each element is accessed by a 0-based index. `ArrayNode.add(...)` appends an element to the end of the array:

```java
ArrayNode roles = mapper.createArrayNode();
roles.add("reader");
roles.add("editor");
roles.add("publisher");
```

Overloads of `add` accept common Java types such as string, boolean, and number. You can add JSON null using `addNull()`:

```java
roles.addNull();
```

If you already have a node, use `add(JsonNode)`:

```java
ObjectNode role = mapper.createObjectNode();
role.put("code", "reviewer");
role.put("enabled", true);

roles.add(role);
```

To create an object or array directly inside the array, use `addObject()` and `addArray()`:

```java
ArrayNode items = mapper.createArrayNode();

ObjectNode first = items.addObject();
first.put("sku", "BK-01");
first.put("quantity", 2);

ArrayNode tags = items.addArray();
tags.add("featured");
tags.add("sale");
```

The created nodes are already added to the array when the methods return. You can populate their contents immediately via the child node variables.

## 6. Inserting, replacing, and removing elements in ArrayNode

Besides appending at the end, `ArrayNode` supports index-based operations:

| Method | Effect |
|---|---|
| `add(value)` | Appends element at the end |
| `insert(index, value)` | Inserts element at index, shifting subsequent elements right |
| `set(index, value)` | Replaces the existing element at index |
| `remove(index)` | Removes element at index, shifting subsequent elements left |
| `removeAll()` | Removes all elements |

For example:

```java
ArrayNode numbers = mapper.createArrayNode();
numbers.add(10);
numbers.add(30);

numbers.insert(1, 20); // [10, 20, 30]
numbers.set(2, 35);    // [10, 20, 35]
numbers.remove(0);    // [20, 35]
```

`insert` changes the positions of subsequent elements. `set` only replaces an element at an existing position without inserting. `remove(index)` shrinks the array size by one element.

Before using an index to get or replace an element, check `index >= 0 && index < array.size()`. Out-of-range indices can lead to `IndexOutOfBoundsException`. For `insert`, comply with the valid insertion range from 0 to the current size of the array.

You can remove elements based on content by iterating and checking each node. When removing multiple elements by index, remember that subsequent elements shift positions; it is usually better to iterate backward from the end of the array to the start to avoid skipping elements.

## 7. Building a complete JSON tree

The example below combines an object, an array, a nested object, and a null value:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

public class BuildJsonTree {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        ObjectNode root = mapper.createObjectNode();
        root.put("id", 101);
        root.put("name", "Lan");
        root.put("active", true);

        ObjectNode profile = root.putObject("profile");
        profile.put("city", "Da Nang");
        profile.put("country", "Vietnam");

        ArrayNode roles = root.putArray("roles");
        roles.add("admin");
        roles.add("editor");

        root.putNull("nickname");

        String json = mapper.writerWithDefaultPrettyPrinter()
                .writeValueAsString(root);
        System.out.println(json);
    }
}
```

The generated JSON has an equivalent structure:

```json
{
  "id" : 101,
  "name" : "Lan",
  "active" : true,
  "profile" : {
    "city" : "Da Nang",
    "country" : "Vietnam"
  },
  "roles" : [ "admin", "editor" ],
  "nickname" : null
}
```

`ObjectMapper` is responsible for serializing the node tree into valid JSON text, including braces, commas, quotes, and string escaping. There is no need to concatenate strings manually to build JSON.

## 8. Reading existing JSON and modifying the tree

In real-world applications, trees are often built from input JSON. `readTree` returns `JsonNode` because the root can be an object, an array, or a scalar value. Only cast to `ObjectNode` after checking `isObject()`:

```java
String input = """
        {
          "id": 101,
          "name": "Lan",
          "roles": ["reader"],
          "profile": {"city": "Da Nang"}
        }
        """;

JsonNode parsed = mapper.readTree(input);
if (parsed == null || !parsed.isObject()) {
    throw new IllegalArgumentException("Root JSON value must be an object");
}

ObjectNode root = (ObjectNode) parsed;
root.put("active", true);
root.put("name", "Lan Nguyen");
root.remove("temporary");

ArrayNode roles = (ArrayNode) root.path("roles");
roles.add("editor");

String updatedJson = mapper.writeValueAsString(root);
```

This snippet assumes `roles` exists and is an array, so it casts after inspecting actual data. For untrusted JSON, check the node before casting:

```java
JsonNode rolesNode = root.get("roles");
if (rolesNode == null || !rolesNode.isArray()) {
    throw new IllegalArgumentException("roles must be an array");
}

ArrayNode roles = (ArrayNode) rolesNode;
roles.add("editor");
```

If the property does not yet exist and you want to create a new array, use `putArray("roles")`. If the property already exists but is not an array, decide explicitly whether overwriting the old value is allowed; do not silently overwrite wrong-type data if doing so loses important information.

## 9. Modifying nested nodes safely

When accessing a child object, `get` returns Java null if the property does not exist. `path` returns `MissingNode` in that case. Both must be distinguished from `NullNode`, where the property is present but holds JSON null.

Example retrieving or creating the `profile` object:

```java
JsonNode profileNode = root.get("profile");
ObjectNode profile;

if (profileNode == null) {
    // Property does not exist yet: create new object.
    profile = root.putObject("profile");
} else if (profileNode.isObject()) {
    // Already an object: can be modified directly.
    profile = (ObjectNode) profileNode;
} else {
    // Property exists but has wrong type (may be null, string, array...).
    throw new IllegalArgumentException("profile must be an object");
}

profile.put("city", "Hue");
```

This example chooses to reject wrong-type values. Another API might allow replacing a null value with a new object, though that decision should be made explicit in the logic.

For nested arrays, apply the same principle: check `isArray()` before casting to `ArrayNode`, then check the index before accessing or replacing elements.

## 10. Copying a tree before editing

`ObjectNode` and `ArrayNode` can be modified in place. If the original tree is still used elsewhere, mutating the original node causes any code holding references to the same node to see the changes.

When you need to preserve the original, use `deepCopy()`:

```java
ObjectNode original = mapper.createObjectNode();
original.put("name", "Lan");
original.putObject("profile").put("city", "Da Nang");

ObjectNode edited = original.deepCopy();
edited.put("name", "Lan Nguyen");
((ObjectNode) edited.get("profile")).put("city", "Hue");

System.out.println(original.path("name").asText());
// Lan
System.out.println(original.path("profile").path("city").asText());
// Da Nang
```

`deepCopy()` copies child nodes as well, so modifying a nested object in the copy does not mutate the original tree. For large trees, a deep copy requires extra memory; only create copies when two independent versions are genuinely needed.

## 11. Iterating over ObjectNode and ArrayNode

You can iterate over property names and corresponding nodes using `fields()`:

```java
Iterator<Map.Entry<String, JsonNode>> fields = root.fields();
while (fields.hasNext()) {
    Map.Entry<String, JsonNode> entry = fields.next();
    System.out.println(entry.getKey() + " -> " + entry.getValue());
}
```

`fieldNames()` returns only property names. With an array, you can iterate directly over each node:

```java
for (JsonNode role : roles) {
    if (role.isTextual()) {
        System.out.println(role.asText());
    }
}
```

Nodes in an array can belong to different types. If the structure is not fixed, check `isObject()`, `isArray()`, `isTextual()`, `isNumber()`, or `isNull()` before processing.

If you need to modify an array while iterating, avoid mutating the structure arbitrarily inside a loop using an iterator. You can iterate by index from the end backward when deleting elements, or collect positions to delete first and perform operations afterward.

## 12. Combining ObjectNode and ArrayNode with data binding

The Tree Model can be combined with POJOs or records. When a JSON branch has a stable structure, you can convert that branch into a Java type using `treeToValue`:

```java
JsonNode orderNode = root.path("order");
Order order = mapper.treeToValue(orderNode, Order.class);
```

In the reverse direction, you can convert a Java object into a tree with `valueToTree` and then add flexible fields:

```java
Order order = new Order("O-100", 250000);
ObjectNode response = mapper.valueToTree(order);
response.put("source", "mobile-app");
response.putArray("warnings").add("address-not-verified");
```

This combination is useful when most data follows a clear schema while the response requires some metadata or dynamic fields.

## 13. Writing the JSON tree to a string or stream

Once creation or editing is complete, use `ObjectMapper` to write the tree:

```java
String compactJson = mapper.writeValueAsString(root);

String prettyJson = mapper.writerWithDefaultPrettyPrinter()
        .writeValueAsString(root);
```

If you need to write directly to a file or `OutputStream`, you can use `writeValue`:

```java
try (OutputStream output = Files.newOutputStream(Path.of("user.json"))) {
    mapper.writerWithDefaultPrettyPrinter().writeValue(output, root);
}
```

When opening a stream yourself, close the resource with `try-with-resources`. If the stream is managed by a framework or another component, clarify who owns and closes the stream before passing it to Jackson.

## 14. Common pitfalls

### Casting without checking node type

Do not cast an arbitrary `JsonNode` to `ObjectNode` or `ArrayNode`. Input JSON may contain a scalar, null, or another node type. Check `isObject()` or `isArray()` first.

### Confusing a missing property with a null property

`get(name) == null` typically means the property does not exist. If the property exists with JSON null, `get(name)` returns `NullNode`. When updating, decide explicitly whether to keep null or delete the property entirely.

### Using set to represent null without clear intent

When you want to write JSON null, `putNull(name)` expresses intent clearly. When you want to attach an existing node, use `set(name, node)`. Avoid passing a Java null reference to an API when the goal is creating a JSON null token.

### Confusing insert with set in ArrayNode

`insert(index, value)` grows the array and shifts subsequent elements. `set(index, value)` replaces the element at an existing position. Choosing the wrong method alters array ordering or size.

### Mutating the original tree unintentionally

If multiple components hold references to the same node, modifying that node affects every place sharing the reference. Use `deepCopy()` when an independent copy is required.

### Concatenating JSON strings manually

Do not concatenate strings manually to construct JSON. Data with quotes, backslashes, or control characters must be escaped properly. Use `ObjectNode`, `ArrayNode`, `ObjectMapper`, or `JsonGenerator` so Jackson handles syntax.

## 15. Summary of commonly used APIs

| Need | ObjectNode | ArrayNode |
|---|---|---|
| Create node | `mapper.createObjectNode()` | `mapper.createArrayNode()` |
| Add scalar value | `put(name, value)` | `add(value)` |
| Write null | `putNull(name)` | `addNull()` |
| Attach existing node | `set(name, node)` | `add(node)` |
| Create child node | `putObject(name)`, `putArray(name)` | `addObject()`, `addArray()` |
| Replace | `put` or `set` by name | `set(index, value)` |
| Insert | Not applicable by index | `insert(index, value)` |
| Remove | `remove(name)`, `removeAll()` | `remove(index)`, `removeAll()` |
| Deep copy | `deepCopy()` | `deepCopy()` |

`ObjectNode` is the tool for managing named properties; `ArrayNode` is the tool for managing ordered element lists. Once you know the APIs for creating, adding, replacing, inserting, and removing, you can build or modify complex JSON without having to create a hierarchy of POJOs for the entire structure beforehand.

## 16. Conclusion

`ObjectNode` and `ArrayNode` are the two mutable node types in the Jackson Tree Model. Use `ObjectMapper.createObjectNode()` and `createArrayNode()` to create new trees; use `put`, `putNull`, `set`, `putObject`, and `putArray` to construct objects; use `add`, `insert`, `set`, and `remove` to work with arrays. When modifying parsed JSON, check node types and distinguish missing properties from null values. Use `deepCopy()` if you need to preserve the original, then write the result with `ObjectMapper` to produce valid JSON.
