# Accessing Properties with get and path

The Jackson Tree Model represents JSON as a tree of nodes. Once you have the root JsonNode, an application can access object properties, array elements, and nested nodes without creating DTOs for the entire payload.

The two most frequently used methods are **get()** and **path()**. Both allow accessing a property or element, but they differ in how they represent the non-existent case:

- get() returns Java null if the property or index does not exist.
- path() returns MissingNode if the property or index does not exist.
- If the JSON has a field with value null, both return a NullNode, not Java null.

This difference determines how to write safe code. get() is suitable when you want to check for null yourself or need to distinguish a missing node; path() is convenient for nested access because MissingNode allows continuing to call path() without causing a NullPointerException.

## 1. Tree Model and JsonNode

Jackson can read JSON into a node tree using ObjectMapper.readTree():

~~~java
ObjectMapper mapper = new ObjectMapper();

JsonNode root = mapper.readTree("""
    {
      "id": 1001,
      "name": "An",
      "active": true,
      "address": {
        "city": "Ho Chi Minh City",
        "district": "District 1"
      },
      "tags": ["java", "jackson"]
    }
    """);
~~~

The tree structure can be visualized as:

~~~text
root (ObjectNode)
├── id       -> IntNode(1001)
├── name     -> TextNode("An")
├── active   -> BooleanNode(true)
├── address  -> ObjectNode
│   ├── city     -> TextNode("Ho Chi Minh City")
│   └── district -> TextNode("District 1")
└── tags     -> ArrayNode
    ├── [0]  -> TextNode("java")
    └── [1]  -> TextNode("jackson")
~~~

JsonNode is the base type for working with many kinds of nodes. Common implementations:

| Node type | Meaning |
|---|---|
| ObjectNode | JSON object, containing properties |
| ArrayNode | JSON array, containing elements by index |
| TextNode | JSON string |
| IntNode, LongNode, BigIntegerNode | Integer number forms |
| DoubleNode, DecimalNode | Decimal number forms |
| BooleanNode | JSON true/false |
| NullNode | JSON null |
| MissingNode | Node representing a value not found in certain access operations |

The Tree Model is useful when the JSON structure varies, when only a few fields need to be read, or when deciding the DTO type after inspecting a property such as eventType.

## 2. Using get() to access properties

For a JSON object, call get() with the field name:

~~~java
JsonNode idNode = root.get("id");
JsonNode nameNode = root.get("name");
~~~

If the field exists, get() returns the corresponding node. If the field does not exist, the result is Java null.

For example:

~~~java
JsonNode cityNode = root.get("city");

if (cityNode == null) {
    System.out.println("Property city does not exist");
}
~~~

Key point to remember: Java null here means the property was not found. It differs from a property that is present in JSON with the value null.

### 2.1. get() with a field having JSON null value

JSON:

~~~json
{
  "nickname": null
}
~~~

Code:

~~~java
JsonNode nicknameNode = root.get("nickname");
JsonNode missingNode = root.get("email");

System.out.println(nicknameNode == null); // false
System.out.println(nicknameNode.isNull()); // true

System.out.println(missingNode == null);   // true
~~~

Result:

| Input | Result of get() | Check |
|---|---|---|
| Field has a value | Corresponding node | node != null |
| Field has explicit null | NullNode | node != null and node.isNull() |
| Field does not exist | Java null | node == null |

Therefore, if you need to distinguish missing from explicit null, get() provides two separate states: Java null and NullNode.

### 2.2. get() is not safe when chained directly

For example:

~~~java
String city = root.get("address").get("city").asText();
~~~

If address does not exist, root.get("address") returns Java null. Calling get("city") next will throw a NullPointerException.

If address exists but is JSON null, the result is NullNode. Calling get("city") on NullNode does not behave like a regular object; the not-found result will cause issues if the code continues assuming a text node.

You can write step-by-step checks:

~~~java
JsonNode addressNode = root.get("address");

if (addressNode != null && addressNode.isObject()) {
    JsonNode cityNode = addressNode.get("city");

    if (cityNode != null && cityNode.isTextual()) {
        String city = cityNode.textValue();
    }
}
~~~

This approach is explicit but verbose when accessing many levels. path() is usually more convenient for nested access.

## 3. Using path() for safe access

path() also takes a property name, but if the field does not exist, it returns MissingNode instead of Java null.

~~~java
JsonNode cityNode = root.path("address").path("city");
~~~

If address or city does not exist, the final result is still MissingNode. There is no NullPointerException caused by a missing intermediate level.

For example:

~~~java
JsonNode missing = root.path("unknown");

System.out.println(missing.isMissingNode()); // true
System.out.println(missing.isNull());        // false
~~~

If the field is present and explicitly null:

~~~java
JsonNode nickname = root.path("nickname");

System.out.println(nickname.isMissingNode()); // false
System.out.println(nickname.isNull());        // true
~~~

### 3.1. Chaining multiple levels

Suppose JSON:

~~~json
{
  "customer": {
    "profile": {
      "displayName": "Minh"
    }
  }
}
~~~

You can access it:

~~~java
String displayName = root
    .path("customer")
    .path("profile")
    .path("displayName")
    .asText(null);
~~~

If customer, profile, or displayName is missing, path() returns MissingNode and asText(null) returns the null fallback.

This style is suitable when the field is optional. If the field is required, you must check the MissingNode/NullNode state and report a clear error rather than letting a fallback hide invalid data.

### 3.2. path() does not prove the node has the right type

path() only provides safe access when a property does not exist. It does not guarantee the node is an object, string, number, or array.

For example:

~~~json
{
  "address": "unknown"
}
~~~

The call:

~~~java
JsonNode city = root.path("address").path("city");
~~~

Does not cause an access error, but address is a TextNode rather than an ObjectNode. The result cannot be treated as a valid city.

Check the node type before using the data:

~~~java
JsonNode address = root.path("address");

if (!address.isObject()) {
    throw new IllegalArgumentException("address must be a JSON object");
}

JsonNode city = address.path("city");

if (!city.isTextual()) {
    throw new IllegalArgumentException("address.city must be a string");
}

String cityName = city.textValue();
~~~

Safety during access and validity according to schema are two separate concerns.

## 4. Comparing get() and path()

| Criterion | get(field/index) | path(field/index) |
|---|---|---|
| Field exists | Returns corresponding node | Returns corresponding node |
| Field is explicit null | Returns NullNode | Returns NullNode |
| Field is missing | Returns Java null | Returns MissingNode |
| Multi-level chaining | Can cause NullPointerException | Can be chained safely |
| Distinguishing missing and null | Yes, via Java null and NullNode | Yes, via MissingNode and NullNode |
| Checking required field | Must check null | Must check isMissingNode/isNull |
| Out-of-range index access | Returns Java null | Returns MissingNode |

Example on the same field:

~~~java
JsonNode usingGet = root.get("nickname");
JsonNode usingPath = root.path("nickname");

if (usingGet == null) {
    // Field does not exist.
} else if (usingGet.isNull()) {
    // Field is present but is JSON null.
}

if (usingPath.isMissingNode()) {
    // Field does not exist.
} else if (usingPath.isNull()) {
    // Field is present but is JSON null.
}
~~~

Choose according to your purpose:

- Use get() when you want Java null to represent missing and will check it explicitly.
- Use path() when you need to chain multiple levels or want to avoid null checks at every step.
- Use has()/hasNonNull() when the main question is whether a property is present or has a non-null value.
- Use isMissingNode()/isNull() to distinguish node states.

## 5. has() and hasNonNull()

JsonNode provides two methods often used alongside get() and path():

- has(fieldName): returns true if the property exists, even when its value is JSON null.
- hasNonNull(fieldName): returns true if the property exists and its value is not JSON null.

For example:

~~~json
{
  "name": "An",
  "nickname": null
}
~~~

~~~java
root.has("name");          // true
root.hasNonNull("name");   // true

root.has("nickname");      // true
root.hasNonNull("nickname"); // false

root.has("email");         // false
root.hasNonNull("email");  // false
~~~

Result table:

| State | has() | hasNonNull() |
|---|---:|---:|
| Field has a value | true | true |
| Field is explicit null | true | false |
| Field is missing | false | false |

This is a concise way to check presence when handling dynamic payloads.

However, hasNonNull() does not distinguish explicit null from missing. If you need to distinguish those two states, combine has() with get()/path().

## 6. Accessing array elements by index

For a JSON array, get(int) and path(int) use a 0-based index.

JSON:

~~~json
{
  "items": [
    {"code": "A01", "quantity": 2},
    {"code": "B02", "quantity": 5}
  ]
}
~~~

Accessing the first element:

~~~java
JsonNode firstItem = root.path("items").get(0);
String code = firstItem.path("code").asText();
~~~

You can use path(index) to avoid Java null when the index does not exist:

~~~java
JsonNode thirdItem = root.path("items").path(2);

if (thirdItem.isMissingNode()) {
    // No element at index 2.
}
~~~

### 6.1. Checking array before iterating

Do not assume a property is always an ArrayNode. Check:

~~~java
JsonNode items = root.path("items");

if (!items.isArray()) {
    throw new IllegalArgumentException("items must be an array");
}

for (JsonNode item : items) {
    String code = item.path("code").asText(null);
    int quantity = item.path("quantity").asInt(-1);

    if (code == null || quantity < 0) {
        throw new IllegalArgumentException("Invalid item");
    }
}
~~~

The loop above demonstrates how to iterate over nodes. For business data, you should check both node type and value range rather than relying solely on fallbacks from asText/asInt.

### 6.2. Negative and out-of-range indices

Valid array indices range from 0 to size() - 1.

- get(-1) or get(out-of-range index) returns Java null.
- path(out-of-range index) returns MissingNode.
- size() returns the number of array elements; for non-container nodes, the result is usually 0.

Do not use indices from client data without bounds checking. For large arrays, consider limiting element counts and payload size.

## 7. Checking node type before reading values

JsonNode provides type-checking methods:

| Method | Checks |
|---|---|
| isObject() | JSON object |
| isArray() | JSON array |
| isTextual() | JSON string |
| isNumber() | JSON number |
| isIntegralNumber() | Integer number |
| isFloatingPointNumber() | Floating-point number |
| isBoolean() | JSON boolean |
| isNull() | JSON null |
| isMissingNode() | Missing node |
| isBinary() | Node representing binary according to Jackson |
| isValueNode() | Scalar/value node |

For example:

~~~java
JsonNode quantity = root.path("quantity");

if (quantity.isIntegralNumber() && quantity.canConvertToInt()) {
    int value = quantity.intValue();
} else {
    throw new IllegalArgumentException(
        "quantity must be an integer in int range"
    );
}
~~~

isIntegralNumber() confirms the node is an integer. canConvertToInt() confirms the value fits within the int range. Calling intValue() without checking can lose information or produce an out-of-range value.

For decimal numbers:

~~~java
JsonNode price = root.path("price");

if (price.isNumber()) {
    BigDecimal amount = price.decimalValue();
}
~~~

If the contract requires an exact BigDecimal, read directly into a DTO with a BigDecimal field or configure the mapper appropriately. When reading via tree, note that how JsonNode represents numbers depends on JsonFactory and number reading configuration.

## 8. asText(), textValue(), and value conversion methods

After accessing a node, you can retrieve its value using methods such as asText(), textValue(), asInt(), intValue(), asBoolean(), and booleanValue().

These methods do not have identical semantics.

### 8.1. asText() and textValue()

~~~java
JsonNode name = root.path("name");

String text1 = name.asText();
String text2 = name.textValue();
~~~

- asText() returns a string representation of the node; some nodes may provide text from scalar values.
- textValue() only returns content if the node is a TextNode; for other nodes, the result may be null.

If a field is required to be a JSON string, check isTextual() first and then use textValue(). Do not use asText() to silently accept numbers or booleans when the contract requires a string.

For example:

~~~java
JsonNode nameNode = root.path("name");

if (!nameNode.isTextual()) {
    throw new IllegalArgumentException("name must be a string");
}

String name = nameNode.textValue();
~~~

### 8.2. asInt() and intValue()

asInt() can convert certain scalar forms to int; for incompatible nodes, it may return a default fallback or a caller-provided fallback.

~~~java
int quantity = root.path("quantity").asInt(-1);
~~~

If quantity is missing, null, or cannot be converted according to the node's rules, the fallback -1 may be returned.

intValue() is suitable when the node has already been confirmed to be numeric. It is not a validation method.

~~~java
JsonNode quantityNode = root.path("quantity");

if (!quantityNode.isIntegralNumber()
        || !quantityNode.canConvertToInt()) {
    throw new IllegalArgumentException("Invalid quantity");
}

int quantity = quantityNode.intValue();
~~~

### 8.3. asBoolean() and booleanValue()

~~~java
JsonNode activeNode = root.path("active");

if (!activeNode.isBoolean()) {
    throw new IllegalArgumentException("active must be boolean");
}

boolean active = activeNode.booleanValue();
~~~

If you use asBoolean() directly, strings or numbers may be interpreted according to the node's conversion rules. When the contract requires JSON true/false, check isBoolean() first.

## 9. Using default values when calling path and asX

Some overloads allow providing a fallback:

~~~java
String name = root.path("name").asText("Anonymous");
int page = root.path("page").asInt(0);
boolean active = root.path("active").asBoolean(false);
~~~

This is convenient when the field is genuinely optional and the fallback is well-defined.

However, fallbacks can obscure information about the input state:

- Field missing.
- Field explicit null.
- Field wrong type.
- Field has a value that cannot be converted.

For example, asInt(0) can cause the code to treat a missing quantity as quantity 0. If 0 has business meaning, these two cases are conflated.

When distinct errors need to be reported, check the node first:

~~~java
JsonNode pageNode = root.path("page");

if (pageNode.isMissingNode()) {
    // Field was not sent.
} else if (pageNode.isNull()) {
    // Field was sent with null.
} else if (!pageNode.isIntegralNumber()) {
    // Field has wrong type.
} else {
    int page = pageNode.intValue();
}
~~~

## 10. Accessing with JsonPointer: at()

When you need to access a deep location in the JSON tree by path, JsonNode has the at() method taking a JSON Pointer.

For example:

~~~java
JsonNode city = root.at("/customer/address/city");
~~~

JSON Pointer per RFC 6901 uses `/` to separate segments. Array indices can also be represented in the path:

~~~java
JsonNode firstProductCode = root.at("/items/0/code");
~~~

If the path does not exist, at() returns MissingNode. You can check:

~~~java
JsonNode node = root.at("/customer/address/postalCode");

if (node.isMissingNode()) {
    // Path does not exist.
}
~~~

Certain characters in property names must be escaped according to JSON Pointer:

- A `~` character is written as `~0`.
- A `/` character is written as `~1`.

For example, a property named a/b is accessed with segment a~1b.

JsonPointer is suitable when paths are configured or passed from outside. If you only access a few fixed fields in code, path() is usually easier to read.

Do not confuse JSON Pointer with JSONPath. JSON Pointer describes a specific path to a node; it has no query/filter/wildcard syntax like JSONPath expressions.

## 11. Traversing objects and inspecting dynamic fields

When field names are unknown in advance, you can iterate over the fields of an ObjectNode:

~~~java
JsonNode metadata = root.path("metadata");

if (metadata.isObject()) {
    Iterator<Map.Entry<String, JsonNode>> fields =
        metadata.fields();

    while (fields.hasNext()) {
        Map.Entry<String, JsonNode> entry = fields.next();

        String fieldName = entry.getKey();
        JsonNode fieldValue = entry.getValue();

        System.out.println(fieldName + " = " + fieldValue);
    }
}
~~~

Some useful methods:

- fieldNames(): iterates over property names.
- fields(): iterates over pairs of name and JsonNode.
- elements(): iterates over child values of an object or array.
- size(): number of properties in an object or number of elements in an array.
- has()/hasNonNull(): checks existence and null.
- get()/path(): accesses a specific element.

If the object contains untrusted data, avoid logging all values indiscriminately. Select only necessary fields and strip sensitive information.

## 12. Modifying the JSON tree after access

ObjectNode and ArrayNode are mutable nodes. Once you obtain the appropriate node, you can update, add, or remove properties.

For example:

~~~java
ObjectNode root = (ObjectNode) mapper.readTree(json);

root.put("status", "PROCESSED");
root.putNull("processedAt");
root.remove("internalNote");

ArrayNode tags = (ArrayNode) root.path("tags");

if (tags != null) {
    tags.add("jackson");
}
~~~

You must verify that the node is actually an ObjectNode or ArrayNode before casting. path() can return MissingNode or NullNode; casting directly to ObjectNode can throw a ClassCastException.

A safer approach:

~~~java
JsonNode tagsNode = root.path("tags");

if (tagsNode.isArray()) {
    ((ArrayNode) tagsNode).add("jackson");
} else {
    root.putArray("tags").add("jackson");
}
~~~

If the JSON tree is shared across multiple threads, do not modify it concurrently without proper synchronization. Because the Tree Model is mutable, ownership must be clearly defined just like with any other Java object.

## 13. When should you convert JsonNode to a DTO?

JsonNode is suitable for dynamic access, but it should not replace DTOs everywhere.

Use JsonNode when:

- The payload has multiple variants and the type must be determined before binding.
- Only a few fields are needed.
- You need to distinguish missing, null, and value.
- You need to retain unknown JSON parts.
- You are writing an adapter for an external system.

Convert to a DTO when:

- The structure is stable.
- There are clear validation and type rules.
- Business logic needs to call many methods on the data.
- You want compiler type-checking support.
- You want safer contract testing and refactoring.

For example:

~~~java
JsonNode root = mapper.readTree(json);
String eventType = root.path("eventType").asText(null);

if ("ORDER_CREATED".equals(eventType)) {
    OrderCreatedEvent event =
        mapper.treeToValue(root.path("data"), OrderCreatedEvent.class);

    orderHandler.handle(event);
}
~~~

Here JsonNode is used to branch on eventType, and then the data section is converted into a specific DTO. This is a flexible and type-safe combination.

## 14. Testing get() and path() with different states

You should write tests explicitly covering missing, explicit null, and present values.

~~~java
@Test
void distinguishesMissingNullAndPresentValue() throws Exception {
    JsonNode root = mapper.readTree("""
        {
          "nickname": null,
          "name": "An"
        }
        """);

    assertNull(root.get("email"));
    assertTrue(root.path("email").isMissingNode());

    assertNotNull(root.get("nickname"));
    assertTrue(root.get("nickname").isNull());
    assertTrue(root.has("nickname"));
    assertFalse(root.hasNonNull("nickname"));

    assertEquals("An", root.path("name").textValue());
}
~~~

Testing nested access:

~~~java
@Test
void pathCanTraverseMissingIntermediateNodes() throws Exception {
    JsonNode root = mapper.readTree("""
        {
          "customer": {}
        }
        """);

    JsonNode city = root.path("customer")
        .path("address")
        .path("city");

    assertTrue(city.isMissingNode());
}
~~~

Testing array index:

~~~java
@Test
void distinguishesOutOfRangeArrayIndex() throws Exception {
    JsonNode root = mapper.readTree("""
        {
          "items": ["A", "B"]
        }
        """);

    JsonNode items = root.path("items");

    assertNull(items.get(2));
    assertTrue(items.path(2).isMissingNode());
    assertEquals("A", items.path(0).textValue());
}
~~~

In addition to the tests above, you should test wrong-type nodes, null fields at intermediate levels, empty objects, empty arrays, and scalar values that violate the contract.

## 15. Common pitfalls

| Pitfall | Cause | Resolution |
|---|---|---|
| NullPointerException when chaining get() | Intermediate field does not exist so get() returns Java null | Check each level or use path() |
| Unable to distinguish missing and null | Using asText/asInt fallbacks immediately | Check isMissingNode(), isNull() first |
| Wrong-type field still accepted | Using asX() without checking node type | Use isTextual/isIntegralNumber/isBoolean |
| ClassCastException on cast | Assuming node is ObjectNode/ArrayNode | Check isObject()/isArray() first |
| Non-existent array index | Using get(index) and chaining further | Check null or use path(index) |
| asInt() returning 0 hides errors | Default fallback overlaps with valid business value | Use a sentinel fallback or check node |
| Using at() like JSONPath | Confusing JSON Pointer with query language | Use JsonPointer for specific paths |
| Modifying shared node causes race | Mutable Tree Model is shared | Create separate trees or control synchronization |

## 16. Safe property access workflow

~~~text
Read JSON with readTree()
          |
          v
Verify root node has expected type?
          |
          v
Access with get() or path()
          |
          v
Distinguish MissingNode / NullNode / Value
          |
          v
Check node type
          |
          v
Convert value with textValue/intValue/...
          |
          v
Validate against contract and business rules
          |
          v
Convert to DTO or continue processing
~~~

For optional fields, you can use path() and fallbacks after deciding on the semantics. For required fields, report specific errors when missing, null, or wrong type. For deeply nested structures, path() or at() helps avoid null dereferencing, though schema validation is still required.

## 17. Conclusion

get() and path() are both tools for accessing a JSON tree, but they differ on non-existent properties. get() returns Java null; path() returns MissingNode. Explicit JSON null is NullNode in both approaches. This distinction is crucial when handling missing, null, and wrong-type data.

Use get() when you need direct control over Java null, path() for safe nested access, has()/hasNonNull() for presence checks, and at() when you have a JSON Pointer. Before extracting values, check node types to avoid implicit conversions or invalid casts. When the schema stabilizes, convert JsonNode to DTOs to leverage type safety and validation.

A clear access workflow helps process dynamic payloads more safely, avoids NullPointerException, and prevents accidentally turning missing or malformed data into seemingly valid default values.
