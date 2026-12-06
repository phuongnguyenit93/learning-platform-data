# Removing, Replacing, and Adding Properties Without Breaking Structure

The Jackson Tree Model allows an application to read JSON into a `JsonNode` tree, then access and modify individual objects, arrays, or values within the tree. When you need to remove a field, replace an existing value, or add a new property, the main operations are typically performed on `ObjectNode` and `ArrayNode`.

It is important to preserve valid JSON structure throughout editing. An object property can hold an object, array, string, number, boolean, or `null`; replacing a node with the wrong type can break the data contract. In addition, **a removed field, a field with JSON `null`, and a non-existent field are three distinct states**.

The examples in this article use Jackson 2.x with package `com.fasterxml.jackson`. The Tree Model is suitable when flexible manipulation on JSON is needed without mapping the entire document into a fixed POJO.

## 1. Reading JSON into a tree and identifying node types

`ObjectMapper.readTree()` reads JSON into a `JsonNode` object. Depending on the root structure, that node can be an object, an array, or a scalar value.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

ObjectMapper mapper = new ObjectMapper();

String json = """
        {
          "id": 101,
          "name": "An",
          "active": true,
          "tags": ["java", "jackson"],
          "profile": {
            "city": "Ho Chi Minh City",
            "nickname": null
          }
        }
        """;

JsonNode parsed = mapper.readTree(json);
if (parsed == null || !parsed.isObject()) {
    throw new IllegalArgumentException("Expected a JSON object at the root");
}

ObjectNode root = (ObjectNode) parsed;
```

`JsonNode` is the base type used for reading and traversing any node. Container nodes have dedicated modification APIs:

| Node kind | Concrete type | Structure |
|---|---|---|
| Object | `ObjectNode` | Pairs of field name and value node |
| Array | `ArrayNode` | Nodes ordered by index |
| String | `TextNode` | A string value |
| Number | `NumericNode` | A numeric value |
| Boolean | `BooleanNode` | `true` or `false` |
| Null | `NullNode` | JSON `null` value |
| Missing field/path | `MissingNode` when using `path()` | Not a JSON value present in the document |

`ObjectNode` and `ArrayNode` are mutable containers. Value nodes such as `TextNode`, `IntNode`, or `NullNode` are used as values; to change a value, the application replaces the node in its parent container.

### 1.1. Checking node type before casting

Do not cast a `JsonNode` to `ObjectNode` or `ArrayNode` without confirming its type:

```java
JsonNode tagsNode = root.get("tags");

if (tagsNode == null || !tagsNode.isArray()) {
    throw new IllegalArgumentException("tags must be a JSON array");
}

ArrayNode tags = (ArrayNode) tagsNode;
```

Methods such as `isObject()`, `isArray()`, `isTextual()`, `isNumber()`, `isBoolean()`, and `isNull()` help verify structure before performing specific operations. This verification is especially important for JSON coming from clients or external systems.

## 2. Adding properties to `ObjectNode`

To add a field with a scalar value, use the `put()` methods matching the data type:

```java
root.put("displayName", "An Nguyen");
root.put("age", 28);
root.put("score", 9.5);
root.put("verified", true);
```

Jackson creates the corresponding JSON nodes. The result looks like:

```json
{
  "displayName": "An Nguyen",
  "age": 28,
  "score": 9.5,
  "verified": true
}
```

Some commonly used overloads:

| Method | JSON type created |
|---|---|
| `put(String, String)` | String |
| `put(String, int)` / `put(String, long)` | Integer number |
| `put(String, double)` / `put(String, float)` | Decimal number |
| `put(String, boolean)` | Boolean |
| `putNull(String)` | Null |

### 2.1. Adding nested objects or arrays

When you want to create a child object, use `putObject()`:

```java
ObjectNode metadata = root.putObject("metadata");
metadata.put("source", "import-job");
metadata.put("version", 2);
```

When you want to create a child array, use `putArray()`:

```java
ArrayNode labels = root.putArray("labels");
labels.add("internal");
labels.add("reviewed");
```

Generated JSON:

```json
{
  "metadata": {
    "source": "import-job",
    "version": 2
  },
  "labels": ["internal", "reviewed"]
}
```

Note: `putObject("metadata")` and `putArray("labels")` create a new container at that field name. If the field already exists, its current value will be replaced with the new container. Only use these methods when the intent is creating a new field or replacing the entire field; if you want to update an existing child object, get the existing node, check its type, and then modify that node.

### 2.2. Adding an existing `JsonNode`

If the value is already a node, use `set()`:

```java
ObjectNode preferences = mapper.createObjectNode();
preferences.put("theme", "dark");
preferences.put("notifications", true);

root.set("preferences", preferences);
```

`set()` fits nested objects/arrays or nodes created via `mapper.createObjectNode()`, `mapper.createArrayNode()`, or `mapper.valueToTree(...)`.

Example converting a POJO into a node and attaching it to the tree:

```java
UserSummary user = new UserSummary(7L, "An");
JsonNode userNode = mapper.valueToTree(user);
root.set("owner", userNode);
```

`valueToTree()` converts a Java object into an in-memory JSON tree. This avoids manually concatenating JSON strings and re-parsing.

## 3. Distinguishing adding new properties and replacing existing values

In `ObjectNode`, field names are unique following a map model. Calling `put()` or `set()` with an existing name replaces the old value with the new value; it does not create another field with the same name in an "append" sense.

```java
root.put("status", "draft");
root.put("status", "published");
```

After the two calls, `status` has the value `published`.

There are two common APIs:

- `set(name, node)` assigns the new node to the field name and returns `ObjectNode`, convenient for chaining operations.
- `replace(name, node)` also assigns the new node, but returns the old node, or `null` if the field did not exist before.

Example when needing to retain the old value:

```java
import com.fasterxml.jackson.databind.node.TextNode;

JsonNode previousStatus = root.replace("status", TextNode.valueOf("published"));

if (previousStatus == null) {
    System.out.println("status did not exist before the update");
} else {
    System.out.println("Previous value: " + previousStatus);
}
```

`replace()` can still add the field if that name did not yet exist because the underlying operation updates the map. If you need to distinguish "only replace an existing field" from "add if absent", check `has()` before calling.

```java
if (!root.has("status")) {
    throw new IllegalArgumentException("status is required");
}

root.put("status", "published");
```

Do not interpret `set()` or `replace()` as operations that append duplicate-named fields. If you need to store multiple values of the same kind, the appropriate structure is usually a JSON array.

## 4. Removing properties with `remove()`

`ObjectNode.remove(name)` deletes a field by name:

```java
JsonNode removed = root.remove("internalNote");
```

The return value is the node that was just removed; if the field did not exist, the result is `null`. Therefore, you can use it to log or verify the deletion:

```java
JsonNode removed = root.remove("temporaryToken");
if (removed != null) {
    System.out.println("Temporary token was removed");
}
```

Removing multiple fields using a collection of names:

```java
import java.util.List;

root.remove(List.of("debugInfo", "internalNote", "legacyFlag"));
```

`remove()` does not corrupt the remaining fields; it simply removes the corresponding entry from the object. If the field does not exist, the remove call does not create a new field and generally does not throw an error.

### 4.1. Removing differs from assigning `null`

The following two JSON payloads have different meanings:

```json
{}
```

```json
{
  "nickname": null
}
```

To remove the field:

```java
root.remove("nickname");
```

To keep the field but set a JSON null value:

```java
root.putNull("nickname");
```

In APIs, omitting a field can mean "do not update", whereas `null` can mean "clear current value". Follow the exact contract of the endpoint or message.

### 4.2. Removing all properties

`removeAll()` deletes every field of the object:

```java
root.removeAll();
```

After this call, the object still exists but becomes `{}`. This is a broad operation; use it only when you truly want to empty the object. If you only want to drop a few fields, use `remove(name)` or `remove(names)` to avoid deleting data by mistake.

## 5. Distinguishing non-existent fields, null fields, and fields with values

When editing JSON, check the state before deciding to delete or replace. `get()`, `path()`, `has()`, and `hasNonNull()` behave differently:

| API | Field does not exist | Field has JSON `null` | Field has a value |
|---|---|---|---|
| `get(name)` | Returns Java `null` | Returns `NullNode` | Returns corresponding node |
| `path(name)` | Returns `MissingNode` | Returns `NullNode` | Returns corresponding node |
| `has(name)` | `false` | `true` | `true` |
| `hasNonNull(name)` | `false` | `false` | `true` |

For example:

```java
if (!root.has("nickname")) {
    System.out.println("Field is absent");
} else if (root.get("nickname").isNull()) {
    System.out.println("Field exists with JSON null");
} else {
    System.out.println("Field has a value");
}
```

Do not use `get(name) == null` to test for both "absent" and "JSON null"; `get()` returns a `NullNode` for a field with a JSON null value.

## 6. Replacing a node with the right JSON type

A field can be a string, number, boolean, object, array, or null. When replacing, choose a node that reflects the expected schema.

```java
root.put("retryCount", 3);                  // number
root.put("enabled", false);                // boolean
root.put("description", "Imported record"); // string
root.putNull("deletedAt");                 // JSON null

ObjectNode audit = mapper.createObjectNode();
audit.put("actor", "system");
audit.put("reason", "data migration");
root.set("audit", audit);                   // object

ArrayNode history = mapper.createArrayNode();
history.add("created");
history.add("approved");
root.set("history", history);               // array
```

If the schema defines `retryCount` as a number, replacing it with string `"3"` can break other clients reading it. A JSON parser still considers it valid JSON, but the data type contract has been altered.

### 6.1. Avoiding turning objects/arrays into JSON strings

A common mistake is serializing a child node into a string and then assigning that string to the field:

```java
String profileJson = mapper.writeValueAsString(profileNode);
root.put("profile", profileJson); // Wrong if profile must be a JSON object
```

The result will be a JSON string containing JSON characters:

```json
{
  "profile": "{\"city\":\"Ho Chi Minh City\"}"
}
```

If you want to keep `profile` as an object, attach the node directly:

```java
root.set("profile", profileNode);
```

Result:

```json
{
  "profile": {
    "city": "Ho Chi Minh City"
  }
}
```

Do not confuse a string containing JSON text with an actual JSON object. These two forms have different structures even if they look somewhat similar when printed.

## 7. Updating nested properties safely

To modify a field deep inside an object, step through each level and confirm the parent node is indeed an object. Example updating `profile.city`:

```java
JsonNode profileNode = root.get("profile");
if (profileNode == null || !profileNode.isObject()) {
    throw new IllegalArgumentException("profile must be an object");
}

ObjectNode profile = (ObjectNode) profileNode;
profile.put("city", "Da Nang");
```

If `profile` is missing, null, or an array/string, the code stops with a clear error instead of making a bad cast or accidentally replacing the whole node.

### 7.1. Updating deeper across multiple levels

Suppose the structure is `customer.address.city`:

```java
JsonNode customerNode = root.get("customer");
if (customerNode == null || !customerNode.isObject()) {
    throw new IllegalArgumentException("customer must be an object");
}

JsonNode addressNode = customerNode.get("address");
if (addressNode == null || !addressNode.isObject()) {
    throw new IllegalArgumentException("customer.address must be an object");
}

ObjectNode address = (ObjectNode) addressNode;
address.put("city", "Da Nang");
```

Checking each level pinpoints exactly where the structure deviates from expectations. In particular, if `address` is an array while code expects an object, creating a new object and overwriting it could destroy existing data.

### 7.2. Creating parent objects if a field does not exist yet

Sometimes the contract allows creating `customer` or `address` if absent. Define clearly how to handle when the node is currently null or wrong-type:

```java
JsonNode customerNode = root.get("customer");
ObjectNode customer;

if (customerNode == null || customerNode.isNull()) {
    customer = mapper.createObjectNode();
    root.set("customer", customer);
} else if (customerNode.isObject()) {
    customer = (ObjectNode) customerNode;
} else {
    throw new IllegalArgumentException("customer must be an object or null");
}

JsonNode addressNode = customer.get("address");
ObjectNode address;

if (addressNode == null || addressNode.isNull()) {
    address = mapper.createObjectNode();
    customer.set("address", address);
} else if (addressNode.isObject()) {
    address = (ObjectNode) addressNode;
} else {
    throw new IllegalArgumentException("customer.address must be an object or null");
}

address.put("city", "Da Nang");
```

The code only creates a new object when the field does not exist or is null. If the field currently holds another type, it rejects the change. This is a safe policy when the existing node type might carry data the application is not permitted to overwrite.

## 8. Modifying elements in `ArrayNode`

Arrays use indices instead of field names. You can add, insert, replace, or remove elements:

```java
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.TextNode;

ArrayNode tags = (ArrayNode) root.get("tags");

tags.add("tree-model");          // Append at the end
tags.insert(0, "java");          // Insert at index 0
tags.set(1, TextNode.valueOf("jackson")); // Replace element at index 1
tags.remove(2);                  // Remove element at index 2
```

Operations have different behaviors:

| API | Behavior |
|---|---|
| `add(value)` | Appends element at the end of the array |
| `insert(index, value)` | Inserts element at index; subsequent elements shift right |
| `set(index, value)` | Replaces existing element at index; array length unchanged |
| `remove(index)` | Removes element at index; subsequent elements shift left |
| `removeAll()` | Removes all elements |

Before calling `set()` or `remove(index)`, confirm the index is valid. `ArrayNode` has `size()` to get the element count:

```java
int index = 2;
if (index < 0 || index >= tags.size()) {
    throw new IndexOutOfBoundsException("Invalid tag index: " + index);
}

tags.remove(index);
```

Removing an element shifts the indices of subsequent elements. If iterating forward by index through an array and deleting elements inside the loop, the next element may be skipped because it shifts into the current position. You can iterate backward from the end to the start or build a new array containing only the elements to keep.

## 9. Removing nested fields and elements inside child arrays

Example removing `profile.nickname`:

```java
JsonNode profileNode = root.get("profile");
if (profileNode != null && profileNode.isObject()) {
    ((ObjectNode) profileNode).remove("nickname");
}
```

If `items` is an array of objects and you need to remove the `debug` field from every item:

```java
JsonNode itemsNode = root.get("items");
if (itemsNode == null || !itemsNode.isArray()) {
    throw new IllegalArgumentException("items must be an array");
}

ArrayNode items = (ArrayNode) itemsNode;
for (JsonNode item : items) {
    if (item.isObject()) {
        ((ObjectNode) item).remove("debug");
    }
}
```

The snippet above skips elements that are not objects. If the schema requires every element to be an object, throw an error when encountering a wrong-type element instead of silently skipping. How to handle it depends on whether the input JSON is considered trusted data.

## 10. Working with JSON paths and `JsonPointer`

`JsonNode.at()` supports looking up nodes by JSON Pointer, such as `/customer/address/city`:

```java
JsonNode cityNode = root.at("/customer/address/city");

if (cityNode.isMissingNode()) {
    throw new IllegalArgumentException("customer.address.city is missing");
}

if (!cityNode.isTextual()) {
    throw new IllegalArgumentException("customer.address.city must be a string");
}
```

JSON Pointer is very convenient for reading a deep location without writing many `get()` calls. However, `at()` returns the found node or `MissingNode`; it does not provide a direct `set` operation at the path. To modify, the application must still find the parent node, verify the parent is an `ObjectNode` or `ArrayNode`, and replace the child there.

Example updating the final field of a path:

```java
JsonNode addressNode = root.at("/customer/address");
if (!addressNode.isObject()) {
    throw new IllegalArgumentException("customer.address must be an object");
}

((ObjectNode) addressNode).put("city", "Da Nang");
```

If a field name contains `/` or `~`, JSON Pointer requires corresponding escaping (`~1` for `/`, `~0` for `~`). Use properly constructed/escaped paths instead of arbitrary string concatenation.

## 11. Keeping the original tree intact with `deepCopy()`

Operations on `ObjectNode` and `ArrayNode` mutate the referenced tree directly. If you need to preserve the original for auditing, comparison, or trying transformations, create a deep copy first:

```java
ObjectNode original = (ObjectNode) mapper.readTree(json);
ObjectNode working = original.deepCopy();

working.remove("internalNote");
working.put("status", "published");
```

`deepCopy()` copies nested container nodes so changes on `working` do not mutate child objects/arrays in `original`.

If you merely assign another variable pointing to the same node:

```java
ObjectNode working = original;
working.remove("internalNote");
```

then `working` and `original` reference the same object. Changes through one variable are visible through the other. This is a common cause of unintended mutation of original data.

## 12. A complete JSON update workflow

Suppose you need to process a profile with these requirements:

1. Remove internal field `debugToken`.
2. Change `status` to `active`.
3. Update `profile.city` if `profile` is an object.
4. Add `metadata.updatedBy`.
5. Keep the original tree for comparison.

Code:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

public class JsonTreeUpdateExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        String json = """
                {
                  "id": 101,
                  "status": "pending",
                  "debugToken": "internal-only",
                  "profile": {
                    "city": "Ho Chi Minh City",
                    "nickname": null
                  }
                }
                """;

        JsonNode parsed = mapper.readTree(json);
        if (parsed == null || !parsed.isObject()) {
            throw new IllegalArgumentException("Expected object JSON");
        }

        ObjectNode original = (ObjectNode) parsed;
        ObjectNode updated = original.deepCopy();

        updated.remove("debugToken");
        updated.put("status", "active");

        JsonNode profileNode = updated.get("profile");
        if (profileNode == null || !profileNode.isObject()) {
            throw new IllegalArgumentException("profile must be an object");
        }
        ((ObjectNode) profileNode).put("city", "Da Nang");

        ObjectNode metadata = updated.putObject("metadata");
        metadata.put("updatedBy", "system");

        String updatedJson = mapper.writerWithDefaultPrettyPrinter()
                .writeValueAsString(updated);

        System.out.println(updatedJson);
        System.out.println("Original still has debugToken: "
                + original.has("debugToken"));
    }
}
```

The output written is a valid JSON object. `debugToken` is no longer in the updated version; `status` is a string; `profile` remains an object; `metadata` is a child object. The `original` tree still keeps `debugToken` because operations were performed on a deep copy.

## 13. When to use `set()`, `put()`, `replace()`, or `remove()`?

| Need | Suitable API | Notes |
|---|---|---|
| Add/replace scalar | `put(name, value)` | Choose the overload matching the type |
| Set JSON null | `putNull(name)` | Keeps field with null value |
| Add/replace object or array node | `set(name, node)` | Do not serialize node to string |
| Add new child object | `putObject(name)` | Replaces old content at that name if already present |
| Add new child array | `putArray(name)` | Replaces old content at that name if already present |
| Replace node and get old node | `replace(name, node)` | Returns previous node or null if absent |
| Remove a field | `remove(name)` | Returns removed node or null |
| Remove multiple fields | `remove(names)` | Pass collection of field names |
| Remove all fields | `removeAll()` | Resulting object is `{}` |
| Add/insert array element | `add(value)` / `insert(index, value)` | `insert` shifts subsequent indices |
| Replace/remove array element | `set(index, value)` / `remove(index)` | Check index before operating |

## 14. Mistakes that easily break JSON structure

### 14.1. Replacing an object with a string

Passing `writeValueAsString(child)` to `put()` turns an object node into a JSON string. Use `set()` to preserve the node structure.

### 14.2. Overwriting a container without checking

`putObject()` and `putArray()` create a new container at the specified field. If the old field held data, that data is replaced. When an update is intended, get the existing node and check `isObject()`/`isArray()` first.

### 14.3. Confusing a null field with a missing field

`remove()` deletes a field; `putNull()` keeps the field with JSON null. These two operations can carry different business meanings.

### 14.4. Casting a node without verifying structure

Casting `JsonNode` to `ObjectNode` or `ArrayNode` when input might be another type causes `ClassCastException`. Check the type before casting.

### 14.5. Removing array elements in a forward loop

When deleting elements, subsequent indices shift left. Iterating forward and deleting can skip the next element. Iterate backward or build a new array if filtering multiple elements.

### 14.6. Modifying the original tree when initial data must be kept

Assigning a new variable with `ObjectNode working = original` does not create a copy. Use `deepCopy()` if an independent tree is needed.

### 14.7. Creating JSON objects with duplicate fields via string concatenation

Do not concatenate JSON strings manually to add fields. JSON may end up with bad commas, broken escaping, or duplicate keys. Use the Tree Model to add, replace, and remove nodes, then let Jackson serialize.

## 15. Verifying results after editing

Once edits are complete, you can serialize the tree to JSON:

```java
String output = mapper.writeValueAsString(root);
```

If human-readable formatting is needed:

```java
String output = mapper.writerWithDefaultPrettyPrinter()
        .writeValueAsString(root);
```

You can re-parse the output to verify it is valid JSON and check its structure:

```java
JsonNode reparsed = mapper.readTree(output);

if (!reparsed.isObject()) {
    throw new IllegalStateException("Updated document is no longer an object");
}

if (reparsed.has("debugToken")) {
    throw new IllegalStateException("Internal field was not removed");
}

if (!reparsed.path("profile").path("city").isTextual()) {
    throw new IllegalStateException("profile.city must be a string");
}
```

Re-parsing helps check JSON syntax and necessary structural conditions. For complex contracts, map the tree to a DTO or validate the schema at the appropriate step; successful parsing does not prove all business rules are satisfied.

## 16. Takeaways when working on a JSON Tree

`ObjectNode` is where you add, replace, and remove JSON object properties; `ArrayNode` is where you edit elements by index. Use `put()` for scalars, `putNull()` for JSON null, `set()` for child nodes, and `remove()` to delete fields. Before updating nested nodes, check parent node types and policies for missing or null fields. Use `deepCopy()` if you need to keep the original tree unchanged.

Let Jackson manage JSON structure instead of concatenating strings yourself. By preserving proper node types, clearly distinguishing missing/null, and checking nested levels before modifying, an application can transform JSON flexibly without accidentally breaking the data contract.
