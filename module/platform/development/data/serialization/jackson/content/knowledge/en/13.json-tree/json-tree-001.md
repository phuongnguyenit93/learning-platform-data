# Roles of JsonNode, ObjectNode, and ArrayNode

Jackson Databind does not only map JSON directly into Java classes. When the input structure is unknown in advance, contains many dynamic fields, or needs to be inspected and modified before creating a DTO, an application can use Jackson's **tree model**.

In the tree model, each JSON value is represented by a node. The base type is JsonNode; ObjectNode represents a JSON object, and ArrayNode represents a JSON array. Nodes can contain child nodes, forming a tree that reflects the nested structure of the JSON document.

The tree model is suitable when an application needs to traverse, search, add, modify, remove, or transform parts of JSON. It is also useful when an API receives payloads whose structure is not completely fixed. Understanding the roles of these three node types helps you choose the right tool for each operation.

## 1. What is the tree model in Jackson?

A JSON document can consist of an object, an array, or a single value at the root. For example:

~~~json
{
  "orderId": "ORD-100",
  "customer": {
    "id": "CUS-17",
    "displayName": "Linh"
  },
  "items": [
    {
      "sku": "BOOK-01",
      "quantity": 2
    },
    {
      "sku": "PEN-02",
      "quantity": 3
    }
  ],
  "paid": true
}
~~~

Jackson can represent this content as a tree:

~~~text
JsonNode (root)
  |
  +-- ObjectNode
       |
       +-- orderId: TextNode
       |
       +-- customer: ObjectNode
       |     |
       |     +-- id: TextNode
       |     +-- displayName: TextNode
       |
       +-- items: ArrayNode
       |     |
       |     +-- ObjectNode
       |     |     +-- sku: TextNode
       |     |     +-- quantity: IntNode
       |     |
       |     +-- ObjectNode
       |           +-- sku: TextNode
       |           +-- quantity: IntNode
       |
       +-- paid: BooleanNode
~~~

Each node represents a JSON value. Child nodes are attached to their parent node by property name or element index in an array.

The tree model has three common node groups:

- **JsonNode** is the base type for working with any JSON value. A JsonNode variable may reference an object, array, string, number, boolean, or null.
- **ObjectNode** is a container node representing a JSON object, containing pairs of property names and value nodes.
- **ArrayNode** is a container node representing a JSON array, containing nodes in order.

In addition, there are value nodes such as TextNode, NumericNode, BooleanNode, NullNode, and MissingNode. Typically, applications interact through the JsonNode API and only cast to ObjectNode or ArrayNode after confirming the exact type.

## 2. Reading JSON into JsonNode

The simplest way to create a tree is to use ObjectMapper.readTree:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

String json = """
    {
      "orderId": "ORD-100",
      "quantity": 2,
      "paid": true
    }
    """;

JsonNode root = mapper.readTree(json);
~~~

The root variable has type JsonNode. If the JSON root is an object, the actual node is usually an ObjectNode. If the root is an array, the actual node is an ArrayNode. The root can also be a string, number, boolean, or null according to JSON syntax.

It can be read from different sources:

~~~java
JsonNode fromString = mapper.readTree(json);
JsonNode fromBytes = mapper.readTree(jsonBytes);
JsonNode fromStream = mapper.readTree(inputStream);
~~~

The tree model does not require the root to be an object. Therefore, before accessing properties, you should check its shape:

~~~java
if (root == null || !root.isObject()) {
    throw new IllegalArgumentException("Expected a JSON object");
}

ObjectNode object = (ObjectNode) root;
~~~

For data from external systems, you should not cast directly without checking first. If root is actually an array or scalar, casting to ObjectNode will throw a ClassCastException.

Tree reading is especially useful when the input structure is only partially known. For example, an API has some fixed fields while the metadata section is custom-defined by each partner. The application can read the entire payload into a JsonNode, validate the important fields, and then convert only the known part into a DTO.

## 3. JsonNode provides a common API for inspection and access

JsonNode has methods to check the node type:

| Method | Meaning |
|---|---|
| isObject() | The node represents a JSON object. |
| isArray() | The node represents a JSON array. |
| isTextual() | The node is a JSON string. |
| isNumber() | The node is a JSON number. |
| isIntegralNumber() | The number node has an integral type. |
| isFloatingPointNumber() | The number node has a floating-point type. |
| isBoolean() | The node is a boolean. |
| isNull() | The node is JSON null. |
| isMissingNode() | The node represents a non-existent path or property. |

For example:

~~~java
JsonNode quantityNode = root.get("quantity");

if (quantityNode == null) {
    throw new IllegalArgumentException("Missing quantity");
}

if (!quantityNode.isIntegralNumber()) {
    throw new IllegalArgumentException("quantity must be an integer");
}

if (!quantityNode.canConvertToInt()) {
    throw new IllegalArgumentException("quantity is outside int range");
}

int quantity = quantityNode.intValue();
~~~

Checking the type and range before conversion helps avoid accepting invalid data by mistake. If you only call asInt(), Jackson may perform coercion or return a default value for an incompatible node. That is convenient for flexible data reading, but not suitable for strict contract validation.

Common conversion methods:

- textValue() retrieves the string content from a TextNode; you should check isTextual() first.
- intValue(), longValue(), bigIntegerValue(), and decimalValue() retrieve the value from an appropriate numeric node.
- asText(), asInt(), asLong(), and asBoolean() provide more convenient conversions, but may apply coercion or fallback values.
- asInt(defaultValue) allows specifying a fallback value if the node cannot be converted according to the API's rules.

Example of reading a decimal number:

~~~java
JsonNode priceNode = root.path("unitPrice");

if (!priceNode.isNumber()) {
    throw new IllegalArgumentException("unitPrice must be a number");
}

BigDecimal price = priceNode.decimalValue();
~~~

If the contract requires an integer type, use isIntegralNumber() and check the range instead of only checking isNumber(). A value like 2.0 is a number but not an integral token.

## 4. Distinguishing get(), path(), has(), and hasNonNull()

When accessing an object property, you need to distinguish a non-existent property from a property with a JSON null value.

Suppose root is:

~~~json
{
  "nickname": null,
  "age": 18
}
~~~

Jackson provides two common ways to access properties:

~~~java
JsonNode missing = root.get("unknown");
JsonNode explicitNull = root.get("nickname");

JsonNode missingByPath = root.path("unknown");
JsonNode nullByPath = root.path("nickname");
~~~

Result:

- get("unknown") returns Java null because the property does not exist.
- get("nickname") returns NullNode because the property is present and its JSON value is null.
- path("unknown") returns MissingNode instead of Java null.
- path("nickname") returns NullNode.

Inspection methods:

| Method | Property does not exist | Property has JSON null | Property has a value |
|---|---:|---:|---:|
| has(name) | false | true | true |
| hasNonNull(name) | false | false | true |
| get(name) == null | true | false | false |
| path(name).isMissingNode() | true | false | false |
| path(name).isNull() | false | true | false |

Example handling three states:

~~~java
JsonNode nickname = root.path("nickname");

if (nickname.isMissingNode()) {
    // Client did not send nickname.
} else if (nickname.isNull()) {
    // Client sent nickname with value null.
} else if (nickname.isTextual() && nickname.textValue().isEmpty()) {
    // Client sent an empty string.
} else {
    // Client sent another value.
}
~~~

This is important when handling PATCH or partial update requests. A typical nullable DTO can lose the distinction between a missing property and an explicit null, whereas the tree model preserves that information.

Note: path() returns a node to allow safe chained access across levels. If an intermediate node does not exist, the subsequent result remains MissingNode instead of throwing a NullPointerException.

## 5. ObjectNode represents a JSON object

ObjectNode is a container node that holds named properties. You can create an ObjectNode using the mapper:

~~~java
ObjectNode object = mapper.createObjectNode();
~~~

Or obtain a child object node from a parsed tree:

~~~java
JsonNode customerNode = root.path("customer");

if (!customerNode.isObject()) {
    throw new IllegalArgumentException("customer must be an object");
}

ObjectNode customer = (ObjectNode) customerNode;
~~~

Common methods:

| Method | Purpose |
|---|---|
| put(name, value) | Adds or replaces a primitive/String value. |
| putNull(name) | Sets the property to JSON null. |
| set(name, node) | Attaches a child node to the property. |
| replace(name, node) | Replaces the property's node and returns the old node. |
| putObject(name) | Creates a child object and attaches it to the property. |
| putArray(name) | Creates a child array and attaches it to the property. |
| get(name) | Gets the node by property name. |
| remove(name) | Removes a property. |
| removeAll() | Removes all properties. |
| fields() | Iterates over name and value node pairs. |
| fieldNames() | Iterates over property names. |

Example building an object:

~~~java
ObjectNode order = mapper.createObjectNode();

order.put("orderId", "ORD-100");
order.put("quantity", 2);
order.put("paid", true);
order.putNull("note");

ObjectNode customer = order.putObject("customer");
customer.put("id", "CUS-17");
customer.put("displayName", "Linh");

String json = mapper.writeValueAsString(order);
~~~

put() is suitable for simple Java values. set() is used when the value is already a JsonNode:

~~~java
ObjectNode metadata = mapper.createObjectNode();
metadata.put("source", "partner-api");
metadata.put("priority", 3);

order.set("metadata", metadata);
~~~

If you want to change a property, put() or set() replaces the existing value with the same name. If you want to remove it, use remove():

~~~java
order.remove("note");
~~~

You should not pass Java null to set() to represent JSON null. Use putNull() or NullNode.instance to make your intent explicit.

## 6. ArrayNode represents a JSON array

ArrayNode is a container node that holds an ordered list of nodes. Creating a new array:

~~~java
ArrayNode tags = mapper.createArrayNode();

tags.add("java");
tags.add("jackson");
tags.add("serialization");
tags.addNull();
~~~

You can attach the array to an ObjectNode:

~~~java
ObjectNode profile = mapper.createObjectNode();
profile.put("userId", "U-100");
profile.set("tags", tags);
~~~

Some common methods:

| Method | Purpose |
|---|---|
| add(value) | Appends a value to the end of the array. |
| add(node) | Appends a node to the end of the array. |
| addNull() | Appends a JSON null element. |
| addObject() | Creates and appends a child object. |
| addArray() | Creates and appends a child array. |
| insert(index, value) | Inserts an element at the specified position. |
| set(index, node) | Replaces the element at an existing position. |
| get(index) | Gets the element by index. |
| remove(index) | Removes the element at the position. |
| removeAll() | Removes all elements. |
| elements() | Iterates over the elements. |
| size() | Current number of elements. |

Example creating an array of objects:

~~~java
ArrayNode items = mapper.createArrayNode();

ObjectNode first = items.addObject();
first.put("sku", "BOOK-01");
first.put("quantity", 2);

ObjectNode second = items.addObject();
second.put("sku", "PEN-02");
second.put("quantity", 3);

ObjectNode order = mapper.createObjectNode();
order.put("orderId", "ORD-100");
order.set("items", items);
~~~

You can replace or remove elements:

~~~java
items.set(0, mapper.createObjectNode().put("sku", "BOOK-NEW"));
items.remove(1);
~~~

Array indices start at 0. Before accessing an index coming from external data, check that the node is an array and the index is within range.

Unlike ObjectNode, element order in ArrayNode is part of the data structure. Changing the order can change the JSON meaning if the contract specifies element positions.

## 7. Iterating over properties and elements in the tree

With ObjectNode, you can iterate over names and values:

~~~java
Iterator<Map.Entry<String, JsonNode>> fields = object.fields();

while (fields.hasNext()) {
    Map.Entry<String, JsonNode> entry = fields.next();

    String name = entry.getKey();
    JsonNode value = entry.getValue();

    System.out.println(name + " = " + value);
}
~~~

If you only need names:

~~~java
Iterator<String> names = object.fieldNames();

while (names.hasNext()) {
    String name = names.next();
    System.out.println(name);
}
~~~

With ArrayNode:

~~~java
for (JsonNode item : items) {
    String sku = item.path("sku").asText();
    int quantity = item.path("quantity").asInt();

    System.out.println(sku + ": " + quantity);
}
~~~

If the data is untrusted, do not use asText() or asInt() without checking node types. For example:

~~~java
for (JsonNode item : items) {
    JsonNode skuNode = item.path("sku");
    JsonNode quantityNode = item.path("quantity");

    if (!item.isObject()
            || !skuNode.isTextual()
            || !quantityNode.isIntegralNumber()
            || !quantityNode.canConvertToInt()) {
        throw new IllegalArgumentException("Invalid order item");
    }

    String sku = skuNode.textValue();
    int quantity = quantityNode.intValue();
}
~~~

The code above illustrates structural validation before using values. In a real application, you should throw an exception or validation error with specific field details so the client can easily fix the request.

## 8. Deep access with JsonPointer

When a tree has many nested levels, chaining path() calls repeatedly can become verbose. Jackson supports JSON Pointer to access a node by path.

For example:

~~~json
{
  "customer": {
    "address": {
      "city": "Ho Chi Minh City"
    }
  },
  "items": [
    {
      "sku": "BOOK-01"
    }
  ]
}
~~~

Accessing city:

~~~java
JsonNode city = root.at("/customer/address/city");
~~~

Accessing the SKU of the first element:

~~~java
JsonNode sku = root.at("/items/0/sku");
~~~

JsonPointer starts with a slash. Each segment represents a property name or an array index.

Special characters in property names need escaping:

- ~ is written as ~0.
- / is written as ~1.

For example, a field named a/b is accessed with pointer /a~1b.

You can compile a pointer for reuse:

~~~java
JsonPointer cityPointer =
    JsonPointer.compile("/customer/address/city");

JsonNode city = root.at(cityPointer);
~~~

If the path does not exist, at() returns MissingNode. Check isMissingNode() before using the value:

~~~java
JsonNode city = root.at("/customer/address/city");

if (city.isMissingNode() || city.isNull()) {
    throw new IllegalArgumentException("Customer city is required");
}
~~~

JsonPointer only locates a node structurally. It does not validate the type or business meaning of that node.

## 9. Converting between JsonNode and Java objects

The tree model can be combined with databinding. An application does not need to pick a single approach for the entire payload.

### Converting a POJO to a tree with valueToTree

~~~java
public record Customer(String id, String displayName) {}

Customer customer = new Customer("CUS-17", "Linh");

JsonNode customerTree = mapper.valueToTree(customer);
~~~

valueToTree uses the mapper's serialization mechanism to build a tree representation corresponding to the Java object. Configured modules, annotations, and serializers can affect the result.

### Converting a tree to a POJO with treeToValue

~~~java
Customer restored =
    mapper.treeToValue(customerTree, Customer.class);
~~~

treeToValue is suitable when you already have a JsonNode and want to map it to a specific Java type.

### Using convertValue for general conversion

~~~java
Customer restored = mapper.convertValue(
    customerTree,
    Customer.class
);
~~~

convertValue supports converting between many forms of objects mappable by Jackson, such as POJOs, Maps, and tree nodes. When the specific goal is converting a tree into a DTO, treeToValue usually expresses intent more clearly.

For generic types, provide the full target type:

~~~java
List<Customer> customers = mapper.convertValue(
    root.path("customers"),
    new TypeReference<List<Customer>>() {}
);
~~~

If you only use List.class, the Customer element type information is not fully expressed.

Before converting a tree into a DTO, confirm that the node has the expected shape and required fields. A successful conversion does not replace business validation.

## 10. Combined example: validating dynamic JSON and creating a DTO

Suppose the system receives an order with fixed base fields, but possibly with partner-specific metadata:

~~~json
{
  "orderId": "ORD-100",
  "quantity": 2,
  "metadata": {
    "source": "partner-a",
    "campaign": "winter"
  }
}
~~~

You can read the tree first, validate the important fields, and then convert it into a DTO:

~~~java
public record OrderRequest(
    String orderId,
    int quantity
) {}

JsonNode root = mapper.readTree(json);

if (!root.isObject()) {
    throw new IllegalArgumentException("Request must be a JSON object");
}

JsonNode orderIdNode = root.path("orderId");
JsonNode quantityNode = root.path("quantity");

if (!orderIdNode.isTextual()) {
    throw new IllegalArgumentException("orderId must be a string");
}

if (!quantityNode.isIntegralNumber()
        || !quantityNode.canConvertToInt()) {
    throw new IllegalArgumentException("quantity must be an integer");
}

OrderRequest request =
    mapper.treeToValue(root, OrderRequest.class);

JsonNode metadata = root.path("metadata");

if (metadata.isObject()) {
    String source = metadata.path("source").asText(null);
    // Process metadata according to the partner's rules.
}
~~~

This example uses the tree model to validate dynamic fields and data types, while the DTO holds the stable business fields. If the application needs to reject unknown properties outside metadata, check the list of allowed fields or use appropriate databinding configuration once the contract is clearly defined.

Another approach is to extract the metadata subtree separately and store it as a JsonNode in the DTO:

~~~java
public record OrderEnvelope(
    String orderId,
    int quantity,
    JsonNode metadata
) {}
~~~

This approach keeps metadata in tree form, allowing flexible processing without creating a Java class for every partner structure.

## 11. Modifying the JSON tree

ObjectNode and ArrayNode are mutable containers. This makes the tree model suitable for transforming JSON before forwarding it or writing it to a file.

Example adding fields:

~~~java
ObjectNode root = (ObjectNode) mapper.readTree(json);

root.put("processed", true);
root.put("processedAt", Instant.now().toString());
~~~

Replacing a field:

~~~java
root.put("status", "confirmed");
~~~

Removing a field:

~~~java
root.remove("internalNote");
~~~

Adding an element to an array:

~~~java
JsonNode itemsNode = root.path("items");

if (itemsNode.isArray()) {
    ArrayNode items = (ArrayNode) itemsNode;
    items.addObject().put("sku", "EXTRA-01");
}
~~~

Creating a new tree from existing data:

~~~java
ObjectNode response = mapper.createObjectNode();
response.put("success", true);
response.set("data", root);
~~~

After making changes, serialize it again:

~~~java
String output = mapper.writerWithDefaultPrettyPrinter()
    .writeValueAsString(response);
~~~

Operations on the tree do not mutate the original JSON string that was read; they mutate the nodes in memory. Only when serializing the modified tree does the application produce new JSON output.

## 12. Copying trees and avoiding unintended sharing of mutable nodes

ObjectNode and ArrayNode are mutable containers. If two variables reference the same container node, changes through one variable are also visible through the other.

For example:

~~~java
ObjectNode original = mapper.createObjectNode();
original.put("status", "new");

ObjectNode alias = original;
alias.put("status", "changed");

// original also sees status = changed.
~~~

If you need an independent copy before editing, use deepCopy():

~~~java
ObjectNode copy = original.deepCopy();

copy.put("status", "changed");
~~~

deepCopy creates a recursive copy of child containers. Immutable value nodes can be safely reused.

When attaching a subtree to multiple structures, consider the fact that two places reference the same mutable node. If one place modifies the subtree, the other can observe the change. Use deepCopy when two independent data branches are needed.

ObjectMapper can be shared after configuration is complete, but you should not assume every JsonNode tree is immutable by default. If a tree is used by multiple threads, avoid concurrent modifications or create a separate copy for each thread.

## 13. Writing JSON from tree nodes

JsonNode can be written directly using ObjectMapper or ObjectWriter:

~~~java
String compactJson = mapper.writeValueAsString(root);

String prettyJson = mapper.writerWithDefaultPrettyPrinter()
    .writeValueAsString(root);
~~~

Jackson writes the node according to its actual type:

- ObjectNode is written as a JSON object.
- ArrayNode is written as a JSON array.
- TextNode is written as a JSON string.
- NumericNode is written as a JSON number.
- BooleanNode is written as true or false.
- NullNode is written as null.

The tree model makes it easy to edit content without manually concatenating JSON strings. You should not build JSON by manual string concatenation because it is easy to get brackets, commas, character escaping, and data types wrong.

Object field order may be preserved depending on internal structure and configuration, but JSON contracts should not depend on object property order. Arrays preserve element order and usually need to be checked in exact order if order is meaningful.

## 14. When to use JsonNode, ObjectNode, ArrayNode, and DTOs?

These types complement each other:

| Tool | When to use |
|---|---|
| JsonNode | When you need a generic reference or handling for any kind of JSON value. |
| ObjectNode | When you need to create or modify a JSON object by property name. |
| ArrayNode | When you need to create or modify a JSON array by element position. |
| DTO / record | When the data structure is known and you need explicit Java types, easy validation, and convenient business usage. |
| Streaming API | When documents are very large or need sequential processing without keeping the entire tree in memory. |

The tree model is especially useful in the following cases:

- An API receives JSON with dynamic fields or partner-specific metadata.
- You need to check field presence before mapping.
- You need to modify, add, or remove part of the JSON.
- You need to filter certain properties before forwarding.
- You need to read multiple different structures with the same processing pipeline.
- You need to preserve a subtree that does not yet have a corresponding DTO.

If the schema is stable, a DTO is usually easier to maintain because the compiler knows field types and validation can be attached directly. If a file has millions of elements, streaming is usually more memory-efficient because the tree model must keep the node structure in memory.

Approaches can be combined: streaming to read each large record, the tree model to process the flexible part of each record, and then converting the fixed parts into DTOs.

## 15. Common pitfalls when working with the tree model

### Casting a node without checking its type

Avoid:

~~~java
ObjectNode customer = (ObjectNode) root.get("customer");
~~~

If customer is missing, null, or not an object, the code can fail. Check isObject() before casting.

### Confusing MissingNode with NullNode

get() returns Java null when a property is missing, whereas JSON null is represented by NullNode. path() returns MissingNode when missing. Use the check appropriate to the chosen API.

### Using asInt() to validate integers

asInt() is a convenience conversion API, not a validator. If you need a properly formatted integer within range, check isIntegralNumber() and canConvertToInt() before calling intValue().

### Treating ObjectNode and ArrayNode as immutable

Container nodes can be modified. If independent data is needed, use deepCopy() and avoid sharing mutable subtrees across threads.

### Using the tree model for all large data

The tree model keeps the entire parsed structure in memory. For large data requiring sequential processing, the Streaming API is usually more appropriate.

### Manually concatenating strings to build JSON

Use ObjectNode and ArrayNode to build the structure. Jackson will handle escaping, data types, delimiters, and syntactically valid serialization.

## Conclusion

JsonNode is the foundational type for working with any value in a JSON tree. ObjectNode represents an object and allows operations by property name; ArrayNode represents an array and allows operations by element position. Both are container nodes that can be nested and created, read, modified, and serialized with ObjectMapper.

Use the tree model when the input structure is flexible or requires partial manipulation; use DTOs when the schema is stable and explicit Java types are needed; use streaming when large data needs sequential processing. Combine node type checks, distinguish MissingNode from NullNode, and use deepCopy when an independent copy is needed to handle JSON safely and predictably.
