# Iterating Object Fields and Array Elements

When JSON has a variable structure or an application only needs to extract a few fields without creating DTOs for the entire payload, Jackson provides the **Tree Model** with the `JsonNode` type. After reading JSON into a node tree, the program can check whether a node is an object or an array, iterate through the field names and values of an object, or iterate sequentially through array elements.

The two key operations to remember are:

- For a **JSON object**, use `fields()` to iterate over each pair of field name and value node; use `fieldNames()` if only field names are needed.
- For a **JSON array**, use `elements()` to iterate over the element nodes in order.

When data is nested, check the node type before iterating further. This allows code to handle objects containing arrays, arrays containing objects, and multi-level JSON structures without assuming every node has the same type.

## 1. Reading JSON into JsonNode

`JsonNode` is the base node type in Jackson Databind's Tree Model. A JSON object is typically represented by `ObjectNode`, an array by `ArrayNode`, and simple values like string, number, boolean, and null are represented by their corresponding value nodes.

Example payload:

```json
{
  "id": "ORD-1001",
  "customer": {
    "name": "An",
    "active": true
  },
  "items": [
    { "sku": "BK-01", "quantity": 2 },
    { "sku": "PN-02", "quantity": 5 }
  ]
}
```

Reading JSON into a tree:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
JsonNode root = mapper.readTree(json);
```

`readTree()` parses the JSON structure and returns the root node. In the example above, `root` is an object node. You can start iterating over the object's fields or accessing child nodes.

## 2. Distinguishing objects and arrays before iterating

A `JsonNode` can represent many JSON types. Before using a specific operation, check the node type:

```java
if (root.isObject()) {
    System.out.println("This is a JSON object");
} else if (root.isArray()) {
    System.out.println("This is a JSON array");
} else if (root.isNull()) {
    System.out.println("This is JSON null");
} else if (root.isValueNode()) {
    System.out.println("This is a scalar value");
}
```

Common checks include:

| Method | Checks |
| --- | --- |
| `isObject()` | Node is a JSON object |
| `isArray()` | Node is a JSON array |
| `isTextual()` | Node is a string |
| `isNumber()` | Node is a number |
| `isBoolean()` | Node is a boolean |
| `isNull()` | Node is JSON null |
| `isMissingNode()` | Node represents a value not found, usually returned by `path()` |
| `isValueNode()` | Node is a scalar value rather than a container |

Do not call `fields()` on an arbitrary node without verifying that the node is an object. Similarly, `elements()` only makes sense when the node is an array or an appropriate container.

## 3. Iterating over each field of a JSON object with fields()

`fields()` returns an `Iterator<Map.Entry<String, JsonNode>>`. Each entry contains:

- `getKey()`: the field name in JSON.
- `getValue()`: the node representing the field's value.

For example:

```java
import com.fasterxml.jackson.databind.JsonNode;

Iterator<Map.Entry<String, JsonNode>> fields = root.fields();

while (fields.hasNext()) {
    Map.Entry<String, JsonNode> field = fields.next();

    String fieldName = field.getKey();
    JsonNode fieldValue = field.getValue();

    System.out.println(fieldName + " -> " + fieldValue);
}
```

With a simple object:

```json
{
  "name": "An",
  "age": 28,
  "active": true
}
```

The loop receives name/value pairs corresponding to `name`, `age`, and `active` in sequence. `fieldValue` is still a `JsonNode`, so you can check its type before extracting the Java value.

### 3.1. Getting the value type of each field

```java
Iterator<Map.Entry<String, JsonNode>> fields = root.fields();

while (fields.hasNext()) {
    Map.Entry<String, JsonNode> field = fields.next();
    String name = field.getKey();
    JsonNode value = field.getValue();

    if (value.isTextual()) {
        System.out.println(name + " is string: " + value.textValue());
    } else if (value.isNumber()) {
        System.out.println(name + " is number: " + value.numberValue());
    } else if (value.isBoolean()) {
        System.out.println(name + " is boolean: " + value.booleanValue());
    } else if (value.isNull()) {
        System.out.println(name + " is null");
    } else if (value.isObject()) {
        System.out.println(name + " is nested object");
    } else if (value.isArray()) {
        System.out.println(name + " is array");
    }
}
```

Checking by type helps avoid calling `asInt()` or `asText()` arbitrarily when the data might have a different type.

## 4. Iterating only over field names with fieldNames()

If you only need property names without values, use `fieldNames()`:

```java
Iterator<String> names = root.fieldNames();

while (names.hasNext()) {
    String name = names.next();
    System.out.println(name);
}
```

With the object:

```json
{
  "id": "ORD-1001",
  "status": "PAID",
  "total": 250.00
}
```

the iteration yields the names `id`, `status`, and `total`. Use `fieldNames()` when you need to inspect a dynamic schema, record which fields are present, or check whether a field name appears in the object.

If both names and values are needed, `fields()` is more suitable because you do not have to look up each node again by name.

## 5. Iterating over elements of a JSON array with elements()

A JSON array is an ordered list. `elements()` returns an `Iterator<JsonNode>` to read each element in array order.

For example:

```json
[
  "Java",
  "Jackson",
  "Spring"
]
```

Code:

```java
JsonNode tags = root.get("tags");

if (tags != null && tags.isArray()) {
    Iterator<JsonNode> elements = tags.elements();

    while (elements.hasNext()) {
        JsonNode element = elements.next();
        System.out.println(element.asText());
    }
}
```

With an array of objects, each element is still a `JsonNode`:

```json
[
  { "sku": "BK-01", "quantity": 2 },
  { "sku": "PN-02", "quantity": 5 }
]
```

You can iterate over the array and then extract each field from the object:

```java
JsonNode items = root.path("items");

if (items.isArray()) {
    for (JsonNode item : items) {
        String sku = item.path("sku").asText();
        int quantity = item.path("quantity").asInt();

        System.out.println(sku + ": " + quantity);
    }
}
```

`JsonNode` implements Iterable over container elements, so an enhanced for loop is a concise way to write it. If you want an explicit iterator, use `items.elements()`.

## 6. Iterating over nested objects and nested arrays

Real-world payloads often combine objects and arrays. Check the node type at each level before going deeper.

With the order JSON from the beginning of the article:

```java
JsonNode customer = root.path("customer");
if (customer.isObject()) {
    Iterator<Map.Entry<String, JsonNode>> customerFields = customer.fields();
    while (customerFields.hasNext()) {
        Map.Entry<String, JsonNode> field = customerFields.next();
        System.out.println("customer." + field.getKey() + " = " + field.getValue());
    }
}

JsonNode items = root.path("items");
if (items.isArray()) {
    for (JsonNode item : items) {
        if (item.isObject()) {
            String sku = item.path("sku").asText();
            int quantity = item.path("quantity").asInt();
            System.out.println(sku + " x " + quantity);
        }
    }
}
```

In this code snippet:

1. `root.path("customer")` retrieves the customer object.
2. `fields()` iterates over each name/value pair inside customer.
3. `root.path("items")` retrieves the items array.
4. The loop walks through each element of the array.
5. `item.path(...)` retrieves properties inside each item object.

Do not assume every element in an array is an object unless the JSON contract guarantees it. If data may contain mixed types, check `isObject()`, `isArray()`, or `isValueNode()` before processing.

## 7. get(), path(), and handling non-existent fields

When retrieving a field by name, `JsonNode` has two common methods:

- `get("name")` returns the node if the field exists; returns `null` if the field does not exist.
- `path("name")` returns the corresponding node if it exists; if missing, returns `MissingNode` instead of Java null.

For example:

```java
JsonNode emailWithGet = root.get("email");
if (emailWithGet == null) {
    System.out.println("Field email does not exist");
}

JsonNode emailWithPath = root.path("email");
if (emailWithPath.isMissingNode()) {
    System.out.println("Field email does not exist");
}
```

`path()` is convenient when accessing multiple levels because calls can be chained without checking for null at each step:

```java
String city = root.path("customer")
        .path("address")
        .path("city")
        .asText("Unknown");
```

If `customer`, `address`, or `city` does not exist, `path()` returns `MissingNode` for the missing part. However, you must distinguish a missing field from a field present with a JSON null value:

```json
{
  "email": null
}
```

With this JSON, `get("email")` returns `NullNode`, not Java null. `path("email").isNull()` returns true; `path("missing").isMissingNode()` returns true.

| State | `get("x")` | `path("x")` |
| --- | --- | --- |
| Field does not exist | Java `null` | `MissingNode` |
| Field exists with JSON null | `NullNode` | `NullNode` |
| Field has a value | Corresponding node | Corresponding node |

This difference matters when an API needs to distinguish "field not sent" from "null sent".

## 8. Getting array elements by index

Arrays are ordered, so they can be accessed directly by index:

```java
JsonNode items = root.path("items");

if (items.isArray() && items.size() > 0) {
    JsonNode firstItem = items.get(0);
    System.out.println(firstItem.path("sku").asText());
}
```

Or use `path(index)` if you want to avoid Java null when the index does not exist:

```java
JsonNode firstItem = items.path(0);
if (firstItem.isMissingNode()) {
    System.out.println("Array has no first element");
}
```

Indices start at 0. `size()` returns the number of elements in an array or the number of fields in an object. For large arrays, iterating with an iterator/enhanced for loop is usually more natural than calling `get(i)` repeatedly if the index is not needed.

## 9. Recursively traversing every node in a JSON tree

When the JSON nesting depth is unknown in advance, you can write a recursive function. Basic rules:

- If the node is an object, iterate over `fields()` and call the function recursively on each value.
- If the node is an array, iterate over `elements()` and call the function recursively on each element.
- If the node is a value node or null, process the value and stop that branch.

Example printing all paths and values:

```java
import com.fasterxml.jackson.databind.JsonNode;

import java.util.Iterator;
import java.util.Map;

public class JsonTreePrinter {
    public static void printTree(JsonNode node, String path) {
        if (node == null || node.isNull() || node.isMissingNode()) {
            System.out.println(path + " = null/missing");
            return;
        }

        if (node.isObject()) {
            Iterator<Map.Entry<String, JsonNode>> fields = node.fields();
            while (fields.hasNext()) {
                Map.Entry<String, JsonNode> field = fields.next();
                String childPath = path.isEmpty()
                        ? field.getKey()
                        : path + "." + field.getKey();
                printTree(field.getValue(), childPath);
            }
            return;
        }

        if (node.isArray()) {
            for (int i = 0; i < node.size(); i++) {
                printTree(node.get(i), path + "[" + i + "]");
            }
            return;
        }

        System.out.println(path + " = " + node.asText());
    }
}
```

With the order JSON, the output can have paths such as:

```text
id = ORD-1001
customer.name = An
customer.active = true
items[0].sku = BK-01
items[0].quantity = 2
items[1].sku = PN-02
items[1].quantity = 5
```

Recursion helps handle arbitrary structures. However, if JSON has very deep nesting, recursion can increase call stack depth. For untrusted data, limit JSON depth and consider explicit stack-based traversal.

## 10. Using forEach for quick processing

`JsonNode` provides `forEach` to iterate over child elements of a container. With an array:

```java
JsonNode tags = root.path("tags");
if (tags.isArray()) {
    tags.forEach(tag -> System.out.println(tag.asText()));
}
```

With an object, `fields()` is still usually more suitable if field names are needed. `forEach` on an object iterates over child values without directly providing field names in the callback. If both name and value are needed, use `fields()`.

## 11. Converting nodes to Java types when reading values

After obtaining a node, you can use conversion methods:

| Method | Result type |
| --- | --- |
| `textValue()` | String if node is textual; does not attempt to convert all types to string |
| `asText()` | String form of the node; for containers usually not full JSON |
| `intValue()` / `asInt()` | Integer |
| `longValue()` / `asLong()` | Long integer |
| `decimalValue()` | `BigDecimal` for an appropriate numeric node |
| `booleanValue()` / `asBoolean()` | Boolean |
| `numberValue()` | Value belonging to the `Number` family |

The `asXxx()` methods may return default values when a node is incompatible or unconvertible, depending on the overload. If you need to detect wrong-type data, check `isTextual()`, `isNumber()`, or `isBoolean()` before calling the value-extraction method.

Example checking a number:

```java
JsonNode quantityNode = item.get("quantity");

if (quantityNode != null && quantityNode.isIntegralNumber()) {
    int quantity = quantityNode.intValue();
} else {
    throw new IllegalArgumentException("quantity must be an integer");
}
```

If the number can exceed the `int` range, check the appropriate type and bounds, then use `longValue()`, `bigIntegerValue()`, or `decimalValue()` depending on the contract.

## 12. Quick access with JsonPointer

When you already know the path to a node, `JsonPointer` allows access using a JSON Pointer expression:

```java
JsonNode city = root.at("/customer/address/city");
JsonNode firstSku = root.at("/items/0/sku");
```

`at()` returns `MissingNode` if the path does not exist. JSON Pointer is convenient when extracting a value at a known path; it does not replace iterating with `fields()` or `elements()` when processing an entire object or array.

Field names containing `/` or `~` must be escaped according to JSON Pointer rules (`~1` for `/`, `~0` for `~`). Therefore, if you build pointers from dynamic field names, escape them properly.

## 13. Practice: aggregating quantities from an array of objects

Suppose JSON:

```json
{
  "orderId": "ORD-1001",
  "items": [
    { "sku": "BK-01", "quantity": 2 },
    { "sku": "PN-02", "quantity": 5 },
    { "sku": "ER-03", "quantity": 1 }
  ]
}
```

We want to iterate through each item and calculate the total quantity:

```java
JsonNode items = root.path("items");

if (!items.isArray()) {
    throw new IllegalArgumentException("items must be a JSON array");
}

int totalQuantity = 0;

for (JsonNode item : items) {
    if (!item.isObject()) {
        throw new IllegalArgumentException("Each item must be a JSON object");
    }

    JsonNode quantityNode = item.get("quantity");
    if (quantityNode == null || !quantityNode.isIntegralNumber()) {
        throw new IllegalArgumentException("quantity must be an integer");
    }

    totalQuantity = Math.addExact(totalQuantity, quantityNode.intValue());
}

System.out.println(totalQuantity); // 8
```

This example demonstrates combining container checks, array iteration, field access, and data type verification. `Math.addExact()` helps detect `int` overflow rather than silently overflowing.

## 14. Common pitfalls when traversing a JSON tree

### 14.1. Calling fields() on an array

`fields()` is for objects. If the current node is an array, use `elements()` or an enhanced for loop.

### 14.2. Calling elements() without checking the node

A field retrieved from JSON might not exist, might be null, or might have a different type than expected. Check the node before iterating.

### 14.3. Confusing MissingNode with NullNode

A missing field and a field with a JSON null value are two different states. `path()` avoids null references but returns `MissingNode` when not found; `isNull()` and `isMissingNode()` answer two separate questions.

### 14.4. Using asText() on an object or array

`asText()` is not a way to serialize a container node to JSON. If you need the JSON text of a node, use `ObjectMapper.writeValueAsString(node)` or `node.toString()` depending on your purpose.

### 14.5. Assuming object field order has business meaning

Arrays have element order. A JSON object as data is a collection of name/value pairs; you should not rely on field order to drive business logic. Access by field name.

### 14.6. Holding the entire tree for overly large payloads

The Tree Model holds the node structure in memory. If a payload is very large and only needs sequential processing, consider Jackson's Streaming API (`JsonParser`) to read tokens without creating the whole tree.

## 15. Choosing Tree Model or Streaming API?

| Need | Suitable approach |
| --- | --- |
| Small or medium JSON requiring multiple accesses to nodes | Tree Model with `JsonNode` |
| Unfixed structure requiring flexible field and array traversal | Tree Model |
| Extracting only a few known fields from a large payload | Streaming parser can save memory |
| Processing millions of elements sequentially | Streaming API is usually more appropriate |
| Mapping a stable payload into a DTO | Object binding with `ObjectMapper` |

The Tree Model provides an experience close to the JSON structure: objects are nodes with named fields, arrays are ordered sequences of nodes. The Streaming API processes token by token and suits large streams. Choose based on data size, access pattern, and available memory.

## 16. Summary

- Use `readTree()` to read JSON into a `JsonNode`.
- Use `isObject()` and `isArray()` to determine the container type before iterating.
- Use `fields()` to iterate over field name and value node pairs of an object.
- Use `fieldNames()` if only field names are needed.
- Use `elements()` or an enhanced for loop to iterate over array elements in order.
- Use `get()` when checking Java null is acceptable; use `path()` when you want `MissingNode` instead of Java null.
- Distinguish `MissingNode` from `NullNode`; a missing field differs from a field with JSON null.
- For nested structures, check node types at each level or write a recursive function.
- If a payload is large and needs sequential processing, consider the Streaming API instead of holding the full Tree Model.

When working with dynamic JSON, treat every node as a typed value and check it before iterating. Objects should be traversed by field name using `fields()`, and arrays should be traversed in order using `elements()`. Combining these two operations with `path()`, `isObject()`, and `isArray()` lets you safely handle nested JSON structures.
