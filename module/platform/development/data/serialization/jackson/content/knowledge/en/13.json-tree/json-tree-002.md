# Reading Documents into a Tree with readTree

Jackson provides the Tree Model to represent a JSON document as an in-memory tree of nodes. Instead of mapping the entire JSON into a predefined Java class, an application can use ObjectMapper's **readTree()** method to read a document into a JsonNode, and then traverse, inspect, or modify parts of the structure.

This approach is useful when the JSON structure is not fixed, when only a few fields are needed, when nested data must be processed conditionally, or when you want to transform JSON before converting it into a DTO. The Tree Model sits between Data Binding and the Streaming API: it is more flexible than POJOs while still keeping the entire document structure in memory.

## 1. What is the Tree Model?

JSON has structural forms such as object, array, string, number, boolean, and null. The Tree Model represents each of those values as a node. Nodes link together to form a tree:

~~~json
{
  "id": 101,
  "customer": {
    "name": "An",
    "active": true
  },
  "tags": ["java", "jackson"],
  "note": null
}
~~~

You can visualize the corresponding tree:

~~~text
ObjectNode
├── id: IntNode(101)
├── customer: ObjectNode
│   ├── name: TextNode("An")
│   └── active: BooleanNode(true)
├── tags: ArrayNode
│   ├── TextNode("java")
│   └── TextNode("jackson")
└── note: NullNode
~~~

Each node has a specific type. An object node contains pairs of names and child nodes; an array node contains a sequence of nodes; a value node holds a scalar value such as string, number, or boolean.

Jackson uses the abstract class **JsonNode** as the root type for nodes in the tree. Common node types:

| Node type | Represents |
|---|---|
| ObjectNode | JSON object |
| ArrayNode | JSON array |
| TextNode | JSON string |
| IntNode, LongNode, DecimalNode, and other numeric nodes | JSON number |
| BooleanNode | JSON true or false |
| NullNode | JSON null |
| MissingNode | Result representing a non-existent path in certain access operations |

ObjectNode and ArrayNode are structurally mutable nodes. Value nodes such as TextNode, BooleanNode, and NullNode are generally considered immutable values.

## 2. Reading JSON into a tree with readTree()

### 2.1. Reading from a String

The simplest way is to pass a JSON string to ObjectMapper:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public class ReadTreeExample {
    public static void main(String[] args) throws Exception {
        String json = """
                {
                  "id": 101,
                  "name": "An",
                  "active": true
                }
                """;

        ObjectMapper mapper = new ObjectMapper();

        JsonNode root = mapper.readTree(json);

        System.out.println(root);
        System.out.println(root.get("name").asText());
    }
}
~~~

readTree() parses the JSON and returns the root node. In the example, root is an ObjectNode because the outermost document is a JSON object.

There is no need to create a Customer class before reading. The application can inspect the document structure first and then decide whether to extract data or convert it to a specific Java type.

### 2.2. Reading a JSON array at the root node

A JSON document does not have to start with an object. If the root content is an array:

~~~json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Binh"}
]
~~~

the root node will be an ArrayNode:

~~~java
JsonNode root = mapper.readTree(json);

if (root.isArray()) {
    for (JsonNode item : root) {
        System.out.println(item.path("name").asText());
    }
}
~~~

You should not assume root is always an ObjectNode. Check isObject(), isArray(), or the node type before accessing it according to the expected structure.

### 2.3. Reading from a file

You can pass a File to readTree():

~~~java
Path path = Path.of("data", "customer.json");

JsonNode root = mapper.readTree(path.toFile());
~~~

Or open a Reader yourself to specify the charset:

~~~java
try (Reader reader = Files.newBufferedReader(
        path,
        StandardCharsets.UTF_8
)) {
    JsonNode root = mapper.readTree(reader);
}
~~~

Reader works with characters, so the charset is specified when creating the Reader. When reading from a byte stream, Jackson can detect the encoding according to the input format; for data exchange systems, UTF-8 is the common choice and should be standardized.

### 2.4. Reading from an InputStream

If JSON comes from HTTP, a file, or another byte source, you can pass an InputStream:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    JsonNode root = mapper.readTree(input);
}
~~~

Reading from a stream avoids having to create a String containing the entire content before parsing. However, the Tree Model still builds the entire node tree in memory. If the document is very large, consider the Streaming API to process one token at a time.

### 2.5. Reading from a byte array or JsonParser

ObjectMapper also has overloads accepting a byte array or a JsonParser:

~~~java
byte[] bytes = Files.readAllBytes(path);
JsonNode rootFromBytes = mapper.readTree(bytes);
~~~

~~~java
try (JsonParser parser = mapper.getFactory().createParser(json)) {
    JsonNode rootFromParser = mapper.readTree(parser);
}
~~~

Using JsonParser directly is useful when the application already has a parser or is combining the Tree Model with the Streaming API. When using a shared parser, pay attention to the current token position and lifecycle ownership of the parser.

## 3. Checking the root node before accessing

### 3.1. Distinguishing object, array, and scalar

After reading, check the node type before calling structure-dependent operations:

~~~java
JsonNode root = mapper.readTree(json);

if (root == null) {
    throw new IllegalArgumentException("JSON document is empty");
}

if (root.isObject()) {
    System.out.println("Root is an object");
} else if (root.isArray()) {
    System.out.println("Root is an array");
} else if (root.isTextual()) {
    System.out.println("Root is a string");
} else if (root.isNumber()) {
    System.out.println("Root is a number");
} else if (root.isBoolean()) {
    System.out.println("Root is a boolean");
} else if (root.isNull()) {
    System.out.println("Root is JSON null");
}
~~~

A valid JSON document can be a scalar at the root, for example:

~~~json
"hello"
~~~

~~~json
42
~~~

~~~json
true
~~~

~~~json
null
~~~

Therefore, if the contract requires the root to be an object, check isObject() and report an appropriate error instead of forcing every document to be an object.

### 3.2. Distinguishing empty input from JSON null

The following two cases are not the same:

- Input with no content.
- Input containing just the JSON null token.

With Jackson 2.x readTree APIs, empty input can cause the method to return Java null because there is no root token to create a node. Meanwhile, a document containing JSON null is represented by a NullNode.

~~~java
JsonNode emptyResult = mapper.readTree("");
JsonNode nullResult = mapper.readTree("null");

System.out.println(emptyResult == null); // true for empty input
System.out.println(nullResult.isNull()); // true for JSON null
~~~

This is why you should check whether root is Java null before calling isNull() or other methods.

## 4. Accessing properties with get() and path()

These are the two most common ways to access child nodes.

### 4.1. get(): returns null if the key is absent

~~~java
JsonNode root = mapper.readTree("""
        {
          "name": "An",
          "age": 25
        }
        """);

JsonNode nameNode = root.get("name");
JsonNode missingNode = root.get("nickname");
~~~

If the key does not exist, get() returns Java null. If the key is present and the JSON value is null, get() returns a NullNode.

Therefore, you need to distinguish:

~~~java
JsonNode node = root.get("nickname");

if (node == null) {
    System.out.println("Property is missing");
} else if (node.isNull()) {
    System.out.println("Property exists and is null");
} else {
    System.out.println("Property has a value");
}
~~~

If you call node.asText() immediately when node is Java null, the application will encounter a NullPointerException.

### 4.2. path(): returns MissingNode if the key is absent

path() is convenient when you want to access a chain of nested properties without checking for Java null at each step:

~~~java
String city = root.path("address")
        .path("city")
        .asText();
~~~

If address or city does not exist, path() returns MissingNode instead of Java null. You can check:

~~~java
JsonNode cityNode = root.path("address").path("city");

if (cityNode.isMissingNode()) {
    System.out.println("City is missing");
} else if (cityNode.isNull()) {
    System.out.println("City is explicitly null");
} else {
    System.out.println(cityNode.asText());
}
~~~

path() makes chained access safer, but it does not automatically validate that the structure conforms to the contract. If a field is required, the application must still check the node state.

### 4.3. has() and hasNonNull()

These two methods check presence:

~~~java
boolean exists = root.has("nickname");
boolean hasValue = root.hasNonNull("nickname");
~~~

| Property state | has(name) | hasNonNull(name) |
|---|---:|---:|
| Does not exist | false | false |
| Present, value is null | true | false |
| Present, value is non-null | true | true |

has() answers whether the key exists. hasNonNull() answers whether the key exists with a non-null value.

You should not use hasNonNull() if business logic needs to distinguish missing from null, because both return false.

## 5. Reading values by data type

JsonNode provides utility methods to get strings, numbers, and booleans. Check the node type if input data needs to adhere strictly to a type.

### 5.1. String

~~~java
JsonNode nameNode = root.path("name");

if (nameNode.isTextual()) {
    String name = nameNode.textValue();
}
~~~

asText() can also convert some scalar nodes into a string. textValue() clearly expresses the intent to read the content of a TextNode and can return Java null if the node is not textual.

### 5.2. Integer

~~~java
JsonNode ageNode = root.path("age");

if (ageNode.isIntegralNumber() && ageNode.canConvertToInt()) {
    int age = ageNode.intValue();
}
~~~

canConvertToInt() helps check whether the numeric value falls within the int range. Without checking, retrieving the value can cause data loss due to overflow or inappropriate conversion.

### 5.3. Decimal number

~~~java
JsonNode priceNode = root.path("price");

if (priceNode.isNumber()) {
    BigDecimal price = priceNode.decimalValue();
}
~~~

For data requiring decimal precision such as currency, decimalValue() retrieves a BigDecimal instead of converting through double.

### 5.4. Boolean

~~~java
JsonNode activeNode = root.path("active");

if (activeNode.isBoolean()) {
    boolean active = activeNode.booleanValue();
}
~~~

Do not call asBoolean() and assume every result is valid data. Convenience conversion methods can return default values when the node is incompatible. If the JSON contract requires a boolean, check isBoolean() first.

### 5.5. Null and MissingNode

Methods such as asText(), asInt(), and asBoolean() can return default values for null or missing nodes. That is convenient for optional data, but it can lose the distinction between missing data and actual values.

For example, asInt() can return 0 when a node cannot be converted. If 0 is a valid value, the application might confuse invalid data with actual data. Check the node before converting, or use an overload with an explicitly specified fallback value when business rules allow.

## 6. Traversing objects and arrays

### 6.1. Traversing fields of an ObjectNode

You can use fields() to iterate over pairs of name and child node:

~~~java
JsonNode root = mapper.readTree(json);

Iterator<Map.Entry<String, JsonNode>> fields = root.fields();

while (fields.hasNext()) {
    Map.Entry<String, JsonNode> field = fields.next();

    String fieldName = field.getKey();
    JsonNode value = field.getValue();

    System.out.println(fieldName + " = " + value);
}
~~~

fields() is suitable when property names are unknown in advance or when all fields need to be processed under a common rule.

fieldNames() only returns key names. If both names and values are needed, fields() is more convenient.

### 6.2. Traversing array elements

JsonNode can be iterated directly if the node is an array:

~~~java
JsonNode items = root.path("items");

if (items.isArray()) {
    for (JsonNode item : items) {
        System.out.println(item.path("name").asText());
    }
}
~~~

You can use elements() when you want an Iterator<JsonNode>:

~~~java
Iterator<JsonNode> elements = items.elements();

while (elements.hasNext()) {
    JsonNode item = elements.next();
}
~~~

You should not assume all elements in an array have the same structure if the data has not been checked. Determine whether item is an object and whether expected properties have the right types.

### 6.3. Accessing elements by index

For arrays:

~~~java
JsonNode firstItem = items.get(0);
JsonNode secondItem = items.path(1);
~~~

get(index) returns Java null if the index does not exist. path(index) returns MissingNode if the index does not exist.

You can check the size before accessing:

~~~java
if (items.isArray() && items.size() > 0) {
    JsonNode first = items.get(0);
}
~~~

size() returns the number of fields for an object or the number of elements for an array. For scalar nodes, the size is usually 0.

## 7. Accessing nested paths

### 7.1. Chaining path()

Given JSON:

~~~json
{
  "customer": {
    "profile": {
      "name": "An",
      "city": "Ho Chi Minh City"
    }
  }
}
~~~

You can read city:

~~~java
String city = root.path("customer")
        .path("profile")
        .path("city")
        .asText();
~~~

This approach is readable for short paths. If you need to check each level, keep the intermediate node and check isObject() or isMissingNode().

### 7.2. Using JSON Pointer with at()

Jackson supports JSON Pointer to access a node by path:

~~~java
JsonNode cityNode = root.at("/customer/profile/city");
~~~

Some examples:

| JSON Pointer | Meaning |
|---|---|
| /customer/name | Property name inside customer |
| /items/0 | First element of the items array |
| /items/1/price | price of the second element |
| /a~1b | Key with an escaped slash character |
| /a~0b | Key with an escaped tilde character |

In JSON Pointer, a slash character in a key name is written as ~1, and a ~ sign is written as ~0.

If the path does not exist, at() returns MissingNode. You can check:

~~~java
JsonNode node = root.at("/customer/profile/city");

if (node.isMissingNode()) {
    throw new IllegalArgumentException("Required path is missing");
}
~~~

JSON Pointer is useful when the path is passed as configuration or when deep access is needed without writing many path() calls.

Do not confuse JSON Pointer with JSONPath. JSON Pointer describes a specific path to a single node; it does not have query/filter/wildcard syntax like JSONPath expressions.

## 8. Modifying the JSON tree

The Tree Model is not only for reading. ObjectNode and ArrayNode also allow creating or modifying JSON structures.

### 8.1. Casting JsonNode to ObjectNode

~~~java
JsonNode root = mapper.readTree(json);

if (!(root instanceof ObjectNode objectNode)) {
    throw new IllegalArgumentException("Expected a JSON object");
}

objectNode.put("active", true);
objectNode.put("displayName", "An Nguyen");
objectNode.putNull("deletedAt");
~~~

put() creates or replaces a scalar property. putNull() sets a JSON null value.

If root is not an ObjectNode, you cannot use object modification operations this way. Check the node type first.

### 8.2. Adding child nodes with set()

~~~java
ObjectNode root = mapper.createObjectNode();

ObjectNode address = mapper.createObjectNode();
address.put("city", "Ho Chi Minh City");
address.put("country", "Vietnam");

root.set("address", address);
~~~

set() accepts a JsonNode, so it is suitable when the value is already an object, array, or scalar node.

You can build a tree from scratch using createObjectNode() and createArrayNode() without reading JSON first.

### 8.3. Removing properties

~~~java
ObjectNode objectNode = (ObjectNode) root;
objectNode.remove("internalNote");
~~~

remove() deletes a property from the object. The result differs from setting the property to null:

- remove("nickname"): the nickname key no longer exists.
- putNull("nickname"): the key still exists with JSON null.

This difference is important if the JSON is used as an update document.

### 8.4. Working with arrays

~~~java
ArrayNode tags = mapper.createArrayNode();

tags.add("java");
tags.add("jackson");
tags.add(2026);

ObjectNode root = mapper.createObjectNode();
root.set("tags", tags);
~~~

You can add nodes, insert by index, or remove elements:

~~~java
tags.insert(1, "json");
tags.remove(0);
~~~

ArrayNode preserves element order. Unlike object properties, array element position is usually meaningful.

### 8.5. Serializing the tree back to JSON

After editing, you can write the tree to JSON:

~~~java
String updatedJson = mapper
        .writerWithDefaultPrettyPrinter()
        .writeValueAsString(root);
~~~

Or write to a file:

~~~java
mapper.writeValue(Path.of("updated.json").toFile(), root);
~~~

Jackson uses the Tree Model's serializer to write nodes as JSON. There is no need to manually concatenate strings or escape values.

## 9. Converting between JsonNode and POJOs

The Tree Model can be combined with Data Binding. The application reads JSON into a tree, validates the structure, and then converts nodes into DTOs.

### 9.1. treeToValue()

~~~java
JsonNode root = mapper.readTree(json);

Customer customer = mapper.treeToValue(root, Customer.class);
~~~

treeToValue() maps a node to the target Java type. This approach is useful when you need to inspect or transform a few nodes before creating a DTO.

### 9.2. convertValue()

~~~java
Customer customer = mapper.convertValue(root, Customer.class);
~~~

convertValue() converts between types through the databinding mechanism. It is useful when the source is already a Java object or JsonNode and there is no need to parse a new JSON string.

### 9.3. valueToTree()

In the reverse direction, you can convert a POJO to a JsonNode:

~~~java
Customer customer = new Customer("CUS-001", "An", 25);

JsonNode node = mapper.valueToTree(customer);
~~~

Then you can read or modify the node before writing JSON.

### 9.4. When to use which?

| API | Source | Target | Purpose |
|---|---|---|---|
| readTree() | JSON string, file, stream, or parser | JsonNode | Parse document into a tree |
| treeToValue() | JsonNode | POJO/Java type | Convert tree to target type |
| convertValue() | Java value or node | Another Java type | Convert via databinding |
| valueToTree() | POJO or Java value | JsonNode | Create tree from object |

If the schema is known and you just need a DTO, you can call readValue() directly. If you need to inspect or transform the structure first, readTree() followed by treeToValue() is usually more appropriate.

## 10. Error handling when using readTree()

### 10.1. Malformed JSON

~~~java
try {
    JsonNode root = mapper.readTree("{\"name\": }");
} catch (JsonProcessingException e) {
    System.out.println("JSON syntax or parsing error");
}
~~~

JsonProcessingException is a common exception group when Jackson cannot process JSON content. Exception details usually include line/column position and path when the error occurs during mapping.

### 10.2. Empty input

Input with no JSON tokens can cause readTree() to return Java null. Therefore, check before accessing the node:

~~~java
JsonNode root = mapper.readTree(json);

if (root == null) {
    throw new IllegalArgumentException("JSON input is empty");
}
~~~

A document containing literal null returns NullNode. Do not use a single null check to represent both cases.

### 10.3. Wrong root type

If the contract requires an object but the client sends an array:

~~~java
JsonNode root = mapper.readTree(json);

if (root == null || !root.isObject()) {
    throw new IllegalArgumentException("Expected a JSON object");
}
~~~

This is a structural check that the application performs after parsing. readTree() can successfully parse an array; whether an array is valid for the API is the application's decision.

### 10.4. Checking required fields and data types

~~~java
JsonNode root = mapper.readTree(json);

JsonNode idNode = root.path("id");
JsonNode nameNode = root.path("name");

if (!idNode.isIntegralNumber() || !idNode.canConvertToLong()) {
    throw new IllegalArgumentException("id must be an integer");
}

if (!nameNode.isTextual() || nameNode.textValue().isBlank()) {
    throw new IllegalArgumentException("name must be a non-empty string");
}
~~~

The code checks structure and types before extracting data. In larger applications, you should centralize rules in a validation layer or convert to a DTO with constraints instead of scattering manual checks everywhere.

## 11. Tree Model, Data Binding, and Streaming API

Jackson provides three ways to work with JSON at different levels of abstraction:

| Approach | Typical APIs | Characteristics |
|---|---|---|
| Data Binding | ObjectMapper.readValue(), writeValue() | Direct conversion between JSON and known Java types |
| Tree Model | readTree(), JsonNode, ObjectNode, ArrayNode | Keeps JSON structure in a traversable/editable node tree |
| Streaming API | JsonParser, JsonGenerator | Processes sequentially token by token, better memory control for large data |

### 11.1. Choose Data Binding when the schema is known

If the document always has a stable Customer structure:

~~~java
Customer customer = mapper.readValue(json, Customer.class);
~~~

This approach yields strongly typed code, easy getter calls, and compiler checking.

### 11.2. Choose Tree Model when flexible structure is needed

If a field can vary across data types, or only a few properties need to be read:

~~~java
JsonNode root = mapper.readTree(json);

String type = root.path("type").asText();

if ("customer".equals(type)) {
    Customer customer = mapper.treeToValue(root, Customer.class);
} else if ("supplier".equals(type)) {
    Supplier supplier = mapper.treeToValue(root, Supplier.class);
}
~~~

The Tree Model lets you inspect a discriminator before choosing the target Java type.

### 11.3. Choose Streaming API for large data

The Tree Model keeps the entire tree in memory. If a file has millions of elements, creating a node for every value can consume a lot of RAM.

The Streaming API allows reading token by token, processing a record, and releasing references before continuing. For example, if you only need to read each object in a large array, a parser can iterate sequentially instead of building a full ArrayNode.

The Tree Model is suitable when random access, multiple passes, or structural transformation is needed. Streaming is suitable when sequential processing and memory optimization are needed.

## 12. A comprehensive example

Suppose the system receives JSON from another service. The schema may add new fields over time, but the application only needs customer id, name, and tags.

Input JSON:

~~~json
{
  "eventType": "customer.created",
  "data": {
    "id": 101,
    "name": "An",
    "tags": ["java", "backend"],
    "metadata": {
      "source": "partner",
      "version": 2
    }
  }
}
~~~

Reading the tree and extracting required fields:

~~~java
ObjectMapper mapper = new ObjectMapper();
JsonNode root = mapper.readTree(json);

if (root == null || !root.isObject()) {
    throw new IllegalArgumentException("Expected event object");
}

String eventType = root.path("eventType").asText();

JsonNode data = root.path("data");
if (!data.isObject()) {
    throw new IllegalArgumentException("Event data must be an object");
}

JsonNode idNode = data.path("id");
JsonNode nameNode = data.path("name");

if (!idNode.isIntegralNumber() || !idNode.canConvertToLong()) {
    throw new IllegalArgumentException("Invalid customer id");
}

if (!nameNode.isTextual()) {
    throw new IllegalArgumentException("Invalid customer name");
}

long id = idNode.longValue();
String name = nameNode.textValue();

List<String> tags = new ArrayList<>();
JsonNode tagsNode = data.path("tags");

if (tagsNode.isArray()) {
    for (JsonNode tagNode : tagsNode) {
        if (!tagNode.isTextual()) {
            throw new IllegalArgumentException("Each tag must be a string");
        }
        tags.add(tagNode.textValue());
    }
}
~~~

The application only depends on eventType, data.id, data.name, and data.tags. The metadata fields can be kept in the tree or ignored depending on requirements.

If you want to convert data alone into a DTO:

~~~java
Customer customer = mapper.treeToValue(data, Customer.class);
~~~

After validating or enriching information, you can modify the tree:

~~~java
ObjectNode dataObject = (ObjectNode) data;
dataObject.put("processed", true);
dataObject.remove("metadata");
~~~

And write it back:

~~~java
String output = mapper
        .writerWithDefaultPrettyPrinter()
        .writeValueAsString(root);
~~~

This example shows that the Tree Model is useful when a document has many fields but the application only needs to process part of it, or when the structure needs to be modified before forwarding.

## 13. Important notes

### 13.1. JsonNode is not a POJO

JsonNode represents JSON structure. It does not have business getters/setters like Customer. To access properties, use get(), path(), fields(), elements(), and node type-checking methods.

### 13.2. Check types before converting

Convenience methods such as asText() and asInt() can produce fallback values. If data must strictly conform to a schema, check isTextual(), isIntegralNumber(), isBoolean(), or isArray() first.

### 13.3. ObjectNode and ArrayNode are mutable

If you modify a node, other references to the same node can observe the change. If you need to make a copy before editing, you can use deepCopy() on structural nodes:

~~~java
ObjectNode copy = ((ObjectNode) root).deepCopy();
~~~

### 13.4. readTree does not automatically perform business validation

Reading a JsonNode only proves that the parser was able to build a tree from the JSON. The application must still validate required fields, data types, value ranges, and business rules.

### 13.5. Memory and input size considerations

The Tree Model stores the entire structure in memory, usually with larger overhead than the JSON content in bytes. For untrusted data, limit request size, nesting depth, and element counts appropriately. When data is very large, use the Streaming API or process in chunks.

### 13.6. Resource handling and encoding

When opening a File, InputStream, or Reader yourself, manage resources with try-with-resources. With Reader/Writer, specify the charset explicitly, usually UTF-8. When working with a pre-created parser, understand which component owns and closes the parser/source.

## 14. Practical workflow

When using readTree() in an application:

1. Choose an appropriate JSON source: String, File, Reader, InputStream, byte array, or JsonParser.
2. Call readTree() to obtain the root JsonNode.
3. Handle empty input and documents containing JSON null separately.
4. Check the root type: object, array, or scalar.
5. Use get() if you need to distinguish missing keys from keys with null; use path() for safe path traversal.
6. Check the node type before converting to String, number, or boolean.
7. Iterate over fields() or elements() when the structure is unknown in advance.
8. Use ObjectNode/ArrayNode to add, modify, or remove nodes when transforming JSON.
9. Use treeToValue() or convertValue() if you need to convert the tree to a DTO.
10. Switch to the Streaming API if the document is too large to hold the entire tree in memory.

readTree() is the main entry point for working with JSON in a tree model. JsonNode helps applications explore structure, distinguish property states, access nested data, and edit documents. When the schema is stable, Data Binding remains the simple way to map directly to POJOs; when the structure is flexible or partial manipulation is required, the Tree Model provides the right level of control.
