# Accessing Locations with JSON Pointer

When working with JSON as a tree in Jackson, we often need to extract a value nested deeply inside an object or array. You can call get() or path() multiple times, but with deeply nested structures, long call chains become hard to read and difficult to reuse.

**JSON Pointer** is a standard syntax for describing the path to a value within a JSON document. For example, the pointer /customer/address/city points to the city property inside customer's address; the pointer /orders/0/id points to the id of the first element in the orders array.

Jackson supports JSON Pointer through the JsonPointer class and the JsonNode.at() method. Understanding pointer syntax, how to escape property names, and how to distinguish missing nodes from JSON null helps you access JSON trees more accurately.

## 1. What is JSON Pointer?

JSON Pointer is defined in RFC 6901. It represents the location of a value in a JSON document using a string of tokens separated by forward slashes (/).

Example document:

~~~json
{
  "customer": {
    "id": "CUS-001",
    "name": "An",
    "address": {
      "city": "Ho Chi Minh City",
      "country": "Vietnam"
    }
  },
  "orders": [
    {
      "id": "ORD-100",
      "total": 250000
    },
    {
      "id": "ORD-101",
      "total": 180000
    }
  ]
}
~~~

Some corresponding pointers:

| JSON Pointer | Accessed value |
|---|---|
| empty string | Entire JSON document at the root |
| /customer | customer object |
| /customer/id | "CUS-001" |
| /customer/address/city | "Ho Chi Minh City" |
| /orders | orders array |
| /orders/0 | First order object |
| /orders/0/id | "ORD-100" |
| /orders/1/total | 180000 |

Each part between two `/` characters is a token. Jackson uses the token to move from the current node to an object property or an array element.

JSON Pointer only identifies a location. It does not modify the document itself, nor does it perform advanced queries such as filtering elements by condition.

## 2. JSON Pointer syntax

### 2.1. Pointer to the root

An empty pointer (empty string) represents the entire JSON document:

~~~text
""
~~~

For example:

~~~java
JsonNode root = mapper.readTree(json);

JsonNode sameRoot = root.at("");
~~~

sameRoot is the root node itself. Do not confuse the empty pointer with the string `"/"`: `"/"` means accessing a property with an empty name on the root object.

### 2.2. Tokens separated by forward slashes

A pointer to a nested property:

~~~text
/customer/address/city
~~~

There are three tokens:

1. customer
2. address
3. city

Jackson starts at root, looks up property customer, enters that object, looks up address, and then looks up city.

A pointer must start with `/` if it is not the empty pointer. For example, `/customer/id` is valid; `customer/id` is not a standard JSON Pointer representation.

### 2.3. Accessing array elements

When the current node is an array, the next token is interpreted as an element index:

~~~json
{
  "languages": [
    "Java",
    "Kotlin",
    "Go"
  ]
}
~~~

Pointers:

| Pointer | Result |
|---|---|
| /languages/0 | "Java" |
| /languages/1 | "Kotlin" |
| /languages/2 | "Go" |

Indices start at 0, like array indices in Java.

According to RFC 6901, an array index token has the form of a non-negative integer in canonical decimal form:
- 0 is a valid index.
- 1, 2, 10 are valid indices.
- 01 is not a canonical index form because it has a leading 0.
- -1 is not a valid array index.
- An index past the last element does not point to an existing value.

A numeric-looking token is not always an index. If the current node is a JSON object and the object has a key `"0"`, token `0` is interpreted as a property name. Interpretation depends on the type of node being traversed.

### 2.4. Property with an empty name

An empty property name is valid in JSON:

~~~json
{
  "": "empty-name",
  "name": "An"
}
~~~

Pointer `"/"` points to the property with an empty name:

~~~java
JsonNode value = root.at("/");
~~~

Whereas the empty pointer `""` points to the entire root. These are two different paths.

## 3. Escaping special characters in property names

JSON Pointer uses `/` to separate tokens and `~` to represent escapes. Therefore, when a property name contains either of these two characters, it cannot be inserted directly into the pointer.

RFC 6901 defines two escape sequences:

| Character in property name | Written in pointer as |
|---|---|
| ~ | ~0 |
| / | ~1 |

Example object with special keys:

~~~json
{
  "a/b": "slash-key",
  "a~b": "tilde-key",
  "path/name~type": "combined-key"
}
~~~

Corresponding pointers:

| Property name | Pointer |
|---|---|
| a/b | /a~1b |
| a~b | /a~0b |
| path/name~type | /path~1name~0type |

### 3.1. Why must escaping be done in the right order?

When building a token from a property name, replace `~` with `~0` first, and then replace `/` with `~1`:

~~~java
private static String escapePointerToken(String token) {
    return token
            .replace("~", "~0")
            .replace("/", "~1");
}
~~~

If you replace `/` first and then replace `~`, the `~` character just created in `~1` would also be escaped again and produce the wrong result.

When decoding, the order is reversed: replace `~1` with `/` first, then replace `~0` with `~`. That way, token `~01` decodes to the string `~1`, without being misinterpreted as `/`.

### 3.2. Building pointers from dynamic property names

Do not concatenate property names directly from input data if those names might contain `/` or `~`. Escape the token first:

~~~java
private static String pointerForProperty(String propertyName) {
    return "/" + escapePointerToken(propertyName);
}
~~~

Usage:

~~~java
String propertyName = "path/name~type";
String pointer = pointerForProperty(propertyName);

JsonNode value = root.at(pointer);
~~~

The generated pointer is `/path~1name~0type` and correctly points to the key `path/name~type`.

For multi-level paths, escape each token individually and then join with `/`:

~~~java
String pointer = "/users/0/" + escapePointerToken(propertyName);
~~~

Do not escape the entire pointer at once, because doing so would also transform the `/` characters separating the tokens.

## 4. URI fragment representation

A JSON Pointer can be represented as a URI fragment identifier by prepending `#` and percent-encoding characters according to URI rules.

For example, the pointer `/customer/name` has the fragment representation:

~~~text
#/customer/name
~~~

If a property name contains characters requiring percent-encoding, the fragment must encode them appropriately. This is a representation layer for URIs; it does not change JSON Pointer's `~0` and `~1` token escaping rules.

When using Jackson's `JsonNode.at()` or `JsonPointer.compile()`, pass the standard JSON Pointer representation, such as `/customer/name`. Do not pass the raw fragment string starting with `#` as if it were a pointer path.

If receiving a pointer from a URL fragment, the application must process the URI fragment layer properly before compiling the pointer: strip the `#` sign and percent-decode according to URI rules, then process the JSON Pointer. Do not use form URL decoding rules that turn `+` into a space for URI fragments.

## 5. Accessing JSON Pointer with Jackson

Jackson provides the `JsonPointer` class in package `com.fasterxml.jackson.core` and supports direct access from `JsonNode`.

### 5.1. Using JsonNode.at(String)

For example:

~~~java
ObjectMapper mapper = new ObjectMapper();

String json = """
        {
          "customer": {
            "id": "CUS-001",
            "address": {
              "city": "Ho Chi Minh City"
            }
          }
        }
        """;

JsonNode root = mapper.readTree(json);

JsonNode cityNode = root.at("/customer/address/city");

System.out.println(cityNode.asText());
~~~

Output:

~~~text
Ho Chi Minh City
~~~

`at(String)` takes a JSON Pointer string, traverses from the current node, and returns the node at the specified location. If the pointer points to an object or array, the result is also the corresponding node rather than necessarily a scalar.

### 5.2. Using JsonPointer.compile()

If the same pointer is used multiple times, you can pre-compile it into a `JsonPointer` object:

~~~java
JsonPointer cityPointer =
        JsonPointer.compile("/customer/address/city");

JsonNode first = root.at(cityPointer);
JsonNode second = anotherRoot.at(cityPointer);
~~~

`JsonPointer` represents a parsed path. The same pointer can be reused across multiple JSON trees with matching structures.

This is useful when an application performs repeated reads along the same path, such as reading a customer code or status from many messages.

### 5.3. Using multiple pointers on the same root

~~~java
JsonNode customerId = root.at("/customer/id");
JsonNode city = root.at("/customer/address/city");
JsonNode orderId = root.at("/orders/0/id");
~~~

Each call returns the corresponding node. You can convert the node to a Java type after checking the node type:

~~~java
if (customerId.isTextual()) {
    String id = customerId.textValue();
}
~~~

For numbers:

~~~java
JsonNode totalNode = root.at("/orders/0/total");

if (totalNode.isNumber()) {
    BigDecimal total = totalNode.decimalValue();
}
~~~

Do not call `asText()` or `asInt()` and assume the data exists and has the right type. Check the node as required before converting.

## 6. MissingNode differs from NullNode

This is a key point when using `at()`.

If the pointer does not find the location, `JsonNode.at()` returns `MissingNode`, not Java null. If the location exists and JSON specifies null, the result is `NullNode`.

For example:

~~~json
{
  "nickname": null
}
~~~

Two lookups:

~~~java
JsonNode explicitNull = root.at("/nickname");
JsonNode missing = root.at("/email");

System.out.println(explicitNull.isNull());
System.out.println(missing.isMissingNode());
~~~

Output:

~~~text
true
true
~~~

You can distinguish:

| State | Node returned by at() | Check |
|---|---|---|
| Property does not exist | MissingNode | isMissingNode() |
| Property exists with null | NullNode | isNull() |
| Property has string | TextNode | isTextual() |
| Property has number | NumericNode | isNumber() |
| Property has object | ObjectNode | isObject() |
| Property has array | ArrayNode | isArray() |

### 6.1. Safe checking before retrieving values

~~~java
JsonNode nicknameNode = root.at("/nickname");

if (nicknameNode.isMissingNode()) {
    System.out.println("nickname was not provided");
} else if (nicknameNode.isNull()) {
    System.out.println("nickname was explicitly null");
} else if (nicknameNode.isTextual()) {
    System.out.println(nicknameNode.textValue());
} else {
    System.out.println("nickname has an unexpected JSON type");
}
~~~

This approach is particularly important when handling JSON from external APIs or partial update data. Merging `MissingNode` and `NullNode` into a single state could cause the application to unintentionally delete data or ignore an explicit deletion request.

### 6.2. Comparing at(), get(), and path()

These three access methods behave differently:

| API | How path is passed | When not found |
|---|---|---|
| get(name) | Direct property name or index | Returns Java null |
| path(name) | Direct property name or index | Returns MissingNode |
| at(pointer) | Multi-level JSON Pointer | Returns MissingNode |

For example:

~~~java
JsonNode customer = root.get("customer");
JsonNode cityByPath = root.path("customer").path("address").path("city");
JsonNode cityByPointer = root.at("/customer/address/city");
~~~

`get()` does not interpret the string `"/customer/address/city"` as a pointer. If you call `root.get("/customer/address/city")`, Jackson will look for a key with that exact name in the root object.

`path()` is convenient when stepping through one level at a time without wanting to handle Java null after each call. `at()` is convenient when you already have a complete JSON Pointer path.

## 7. Accessing arrays with pointers

Example JSON with a list of orders:

~~~json
{
  "orders": [
    {"id": "ORD-100", "total": 250000},
    {"id": "ORD-101", "total": 180000},
    {"id": "ORD-102", "total": 320000}
  ]
}
~~~

Getting the first element:

~~~java
JsonNode firstOrder = root.at("/orders/0");
~~~

Getting the id of the second element:

~~~java
JsonNode secondOrderId = root.at("/orders/1/id");
~~~

Getting the total of the third element:

~~~java
JsonNode thirdTotal = root.at("/orders/2/total");
~~~

If the index exceeds the array bounds, the result is `MissingNode`:

~~~java
JsonNode missingOrder = root.at("/orders/10");

if (missingOrder.isMissingNode()) {
    System.out.println("Order index does not exist");
}
~~~

Do not assume an index is valid just because the token is numeric. Array data can be shorter than expected, empty, or absent.

### 7.1. Token "-" is not the existing last element

In JSON Pointer, the token `"-"` represents the nonexistent element after the last array element. This rule is used in the context of the `add` operation in JSON Patch (RFC 6902).

Therefore, do not treat `/orders/-` as a pointer for reading the last element with `JsonNode.at()`. If you need the last element, verify the node is an array, get its size, and access index `size - 1` when size is greater than 0.

~~~java
JsonNode orders = root.path("orders");

if (orders.isArray() && !orders.isEmpty()) {
    JsonNode lastOrder = orders.get(orders.size() - 1);
}
~~~

## 8. Property names with /, ~, or Unicode characters

JSON key names can contain many characters, not just letters and digits. JSON Pointer can still access them if tokens are properly escaped.

For example:

~~~json
{
  "customer/info": {
    "display~name": "An"
  },
  "thành_phố": "Đà Nẵng"
}
~~~

Pointer to `display~name`:

~~~text
/customer~1info/display~0name
~~~

Pointer to the key with Unicode characters:

~~~text
/thành_phố
~~~

Jackson handles Unicode Java strings normally. For property names containing `/` and `~`, escape according to JSON Pointer rules; Unicode has no special token escaping rule beyond string representation and URI fragment encoding if used in fragment form.

### 8.1. Helper for creating safe pointer tokens

~~~java
public static String escapePointerToken(String token) {
    return token
            .replace("~", "~0")
            .replace("/", "~1");
}

public static String pointerOf(String... tokens) {
    StringBuilder pointer = new StringBuilder();

    for (String token : tokens) {
        pointer.append('/')
                .append(escapePointerToken(token));
    }

    return pointer.toString();
}
~~~

Usage:

~~~java
String pointer = pointerOf(
        "customer/info",
        "display~name"
);

JsonNode value = root.at(pointer);
~~~

The resulting pointer is `/customer~1info/display~0name`.

Taking each token separately prevents confusing a `/` in a property name with the `/` separating levels in the pointer.

## 9. JSON Pointer only accesses; it does not update the JSON tree

`JsonNode.at()` is a lookup operation. It does not mutate the pointed-to node.

For example:

~~~java
JsonNode city = root.at("/customer/address/city");
~~~

The statement above only retrieves the `city` node. To update data, you need to operate on `ObjectNode` or `ArrayNode` after identifying the right parent node.

### 9.1. Updating an object property

~~~java
JsonNode customerNode = root.path("customer");

if (!customerNode.isObject()) {
    throw new IllegalStateException("customer must be an object");
}

ObjectNode customerObject = (ObjectNode) customerNode;
JsonNode addressNode = customerObject.path("address");

if (!addressNode.isObject()) {
    throw new IllegalStateException("address must be an object");
}

ObjectNode addressObject = (ObjectNode) addressNode;
addressObject.put("city", "Da Nang");
~~~

After updating, you can write the JSON tree to a string:

~~~java
String updatedJson = mapper
        .writerWithDefaultPrettyPrinter()
        .writeValueAsString(root);
~~~

Here JSON Pointer helps locate the path to work with; `ObjectNode` is the API that performs the modification.

### 9.2. Updating an array element

~~~java
JsonNode ordersNode = root.path("orders");

if (!ordersNode.isArray()) {
    throw new IllegalStateException("orders must be an array");
}

ArrayNode orders = (ArrayNode) ordersNode;

if (orders.size() > 1) {
    ObjectNode secondOrder = (ObjectNode) orders.get(1);
    secondOrder.put("total", 200000);
}
~~~

`ArrayNode` supports operations like `add()`, `insert()`, `set()`, and `remove()`. Check the index and node type before casting or updating.

### 9.3. If standard patch operations are needed

JSON Pointer is commonly used as the `path` and `from` values in JSON Patch (RFC 6902). However, JSON Pointer and JSON Patch are two different concepts:

- JSON Pointer identifies a location.
- JSON Patch describes a list of operations such as add, remove, replace, move, copy, and test.

Example of a JSON Patch document:

~~~json
[
  {
    "op": "replace",
    "path": "/customer/address/city",
    "value": "Da Nang"
  },
  {
    "op": "remove",
    "path": "/orders/0"
  }
]
~~~

The paths in the operations are JSON Pointers. Jackson Databind itself provides `JsonNode.at()` for access, but a call to `at()` should not be confused with full JSON Patch execution. If an API advertises support for `application/json-patch+json`, use an RFC 6902-compatible implementation or implement the full semantics yourself.

## 10. Combining JSON Pointer with the tree model

JSON Pointer is especially useful when the JSON structure is dynamic or lacks corresponding POJOs.

~~~java
ObjectMapper mapper = new ObjectMapper();

JsonNode root = mapper.readTree(json);

String[] pointers = {
        "/customer/id",
        "/customer/address/city",
        "/orders/0/id",
        "/orders/1/total"
};

for (String pointer : pointers) {
    JsonNode node = root.at(pointer);

    if (node.isMissingNode()) {
        System.out.println(pointer + " -> missing");
    } else if (node.isNull()) {
        System.out.println(pointer + " -> null");
    } else {
        System.out.println(pointer + " -> " + node);
    }
}
~~~

This approach fits well for:
- Reading a few fields from nested JSON structures.
- Processing messages whose schema varies by event type.
- Extracting data for logging or mapping to another model.
- Checking property presence before updating.
- Writing debugging or payload inspection tools.

If the schema is known and stable, data binding into POJOs can be clearer and more type-safe. The tree model together with JSON Pointer is well suited when flexible path-based access is needed.

## 11. Handling invalid pointers and input data

### 11.1. Validating syntax before use

You can compile the pointer explicitly:

~~~java
JsonPointer pointer = JsonPointer.compile("/customer/address/city");
JsonNode city = root.at(pointer);
~~~

A syntactically invalid pointer, such as an escape token using `~` not followed by `0` or `1`, can be rejected at compile time. If the pointer is supplied by a user, handle `IllegalArgumentException` and return an appropriate input error.

For example:

~~~java
try {
    JsonPointer pointer = JsonPointer.compile(userSuppliedPointer);
    JsonNode value = root.at(pointer);
} catch (IllegalArgumentException e) {
    throw new IllegalArgumentException("Invalid JSON Pointer", e);
}
~~~

You need to distinguish:
- Syntactically invalid pointer: cannot be compiled.
- Valid pointer that does not match the document: `at()` returns `MissingNode`.
- Pointer pointing to JSON null: returns `NullNode`.

These three cases have different meanings and should be handled separately if the application needs accurate error reporting.

### 11.2. A pointer is not an authorization mechanism

If an API allows clients to send arbitrary pointers, a pointer can point to any property in the provided JSON tree. JSON Pointer is purely an access syntax; it does not enforce read or write permissions on data.

For sensitive data, restrict pointers using an allowlist or check permissions per field. Never allow clients to freely pick paths to internal fields and assume that is safe.

### 11.3. Do not confuse JSON Pointer with JSONPath

JSON Pointer specifies a concrete path using tokens. It does not support wildcards, filter conditions, recursion, or selecting multiple nodes.

For example:
- JSON Pointer `/orders/0/id` points to the id of the first order.
- A JSONPath expression might select the ids of all orders or filter orders by total.

If the requirement is querying multiple elements by condition, JSONPath is more suitable. Do not try to use JSON Pointer for queries it was not designed to solve.

## 12. Comprehensive example

The example below reads JSON, uses multiple pointers to access data, distinguishes missing from null, and updates a property using `ObjectNode`.

~~~java
import com.fasterxml.jackson.core.JsonPointer;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

public class JsonPointerDemo {

    public static void main(String[] args) throws Exception {
        String json = """
                {
                  "customer": {
                    "id": "CUS-001",
                    "nickname": null,
                    "address": {
                      "city": "Ho Chi Minh City"
                    }
                  },
                  "orders": [
                    {"id": "ORD-100", "total": 250000},
                    {"id": "ORD-101", "total": 180000}
                  ]
                }
                """;

        ObjectMapper mapper = new ObjectMapper();
        JsonNode root = mapper.readTree(json);

        // Compile pointer and access node.
        JsonPointer cityPointer =
                JsonPointer.compile("/customer/address/city");

        JsonNode cityNode = root.at(cityPointer);
        System.out.println(cityNode.asText());

        // Distinguish explicit null and missing.
        JsonNode nicknameNode = root.at("/customer/nickname");
        JsonNode emailNode = root.at("/customer/email");

        System.out.println(nicknameNode.isNull());
        System.out.println(emailNode.isMissingNode());

        // Access array element.
        JsonNode firstOrderId = root.at("/orders/0/id");
        System.out.println(firstOrderId.asText());

        // Update tree using ObjectNode.
        JsonNode customerNode = root.path("customer");
        if (!customerNode.isObject()) {
            throw new IllegalStateException("customer must be an object");
        }

        ObjectNode customer = (ObjectNode) customerNode;
        JsonNode addressNode = customer.path("address");

        if (!addressNode.isObject()) {
            throw new IllegalStateException("address must be an object");
        }

        ((ObjectNode) addressNode).put("city", "Da Nang");

        String updatedJson = mapper
                .writerWithDefaultPrettyPrinter()
                .writeValueAsString(root);

        System.out.println(updatedJson);
    }
}
~~~

In the example:
1. `JsonPointer.compile()` parses the path into a pointer object.
2. `root.at(pointer)` retrieves the node at the path.
3. `isNull()` identifies explicit JSON null.
4. `isMissingNode()` identifies a non-existent path.
5. Pointer `/orders/0/id` accesses an array element by index.
6. `ObjectNode.put()` performs the data update.
7. `ObjectMapper` writes the JSON tree after updating.

## 13. Key takeaways

- JSON Pointer is a standard syntax per RFC 6901 to identify a location in a JSON document.
- Empty pointer `""` points to the root; pointer `"/"` points to a property with an empty name.
- Each token is separated by `/`.
- In property names, `~` is escaped as `~0` and `/` as `~1`.
- A numeric token is only an array index when the current node is an array; in an object, it can be a key name.
- Array indices start at 0; index tokens with leading zeros such as `01` are not canonical.
- `JsonNode.at()` accepts a pointer and returns `MissingNode` when the path is not found.
- `NullNode` represents explicit JSON null; `MissingNode` represents a non-existent location.
- `get()` and `path()` do not accept multi-level JSON Pointer strings; `at()` is the API for pointers.
- `at()` only accesses; updating requires `ObjectNode`, `ArrayNode`, or a JSON Patch mechanism.
- JSON Pointer is neither JSONPath nor JSON Patch.
- User-supplied pointers must be syntax-validated and access-restricted according to application requirements.

When working with Jackson's tree model, JSON Pointer helps access nested nodes using a concise, reusable, standards-compliant path. Mastering token syntax, escaping, and the difference between `MissingNode` and `NullNode` enables more accurate handling of dynamic JSON and update operations.
