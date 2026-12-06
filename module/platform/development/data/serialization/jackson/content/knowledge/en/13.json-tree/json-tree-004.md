# Distinguishing MissingNode and NullNode

When working with the Jackson Tree Model, two states that are easily confused are **MissingNode** and **NullNode**. Neither contains a normal business value, yet their meanings are completely different:

- **MissingNode** represents a location that does not exist in the JSON tree. It is typically returned when accessing a non-existent property or array index with path() or at().
- **NullNode** represents an actual JSON null value. It appears when the payload contains a field with value null or a null element in an array.

Distinguishing these two nodes is critical when handling PATCH requests, validating required fields, reading webhooks with varying schemas, or needing to preserve the difference between "property not sent" and "property sent with null".

Rule to remember: **MissingNode indicates a location was not found; NullNode is a value present in the JSON whose value is null.** Java null returned by get() is yet a third state, representing that the node was not found via that API.

## 1. Three states to distinguish

Suppose the payload is:

~~~json
{
  "name": "An",
  "nickname": null,
  "roles": []
}
~~~

There are three different situations when reading a field:

| Input | Access result | Meaning |
|---|---|---|
| Field name has a value | TextNode | Property is present and has a value |
| Field nickname is null | NullNode | Property is present, value is JSON null |
| Field email does not appear | MissingNode with path(), Java null with get() | Property does not exist |
| Field roles is [] | Empty ArrayNode | Property is present, empty collection |

You must distinguish both Java null and the two JsonNode kinds:

1. Java null: a Java reference not pointing to a node object.
2. MissingNode: a sentinel node returned by Jackson to represent a non-existent location.
3. NullNode: an actual node representing JSON null.

Java null is not a JsonNode type. MissingNode and NullNode are both objects within the JsonNode type hierarchy.

## 2. What is NullNode?

NullNode represents the JSON null token. When JSON contains:

~~~json
{
  "middleName": null
}
~~~

Jackson creates a null node for the middleName property.

You can check:

~~~java
JsonNode root = mapper.readTree("""
    {
      "middleName": null
    }
    """);

JsonNode node = root.get("middleName");

System.out.println(node == null); // false
System.out.println(node.isNull()); // true
System.out.println(node.isMissingNode()); // false
~~~

NullNode is present in the JSON tree. It can be found when iterating object fields, checking properties, and processing data.

### 2.1. NullNode is not Java null

The following two expressions are not equivalent:

~~~java
node == null
node.isNull()
~~~

- node == null checks whether the Java reference is null.
- node.isNull() checks whether the node represents JSON null.

If you use get() and the field exists with JSON null, node is not Java null, while isNull() returns true.

If you use path() and the field exists with JSON null, the result is also NullNode.

### 2.2. NullNode has its own node type

You can check using JsonNodeType:

~~~java
JsonNode node = root.path("middleName");

if (node.getNodeType() == JsonNodeType.NULL) {
    // JSON property is present with value null.
}
~~~

Usually isNull() is easier to read. JsonNodeType is useful when code needs to branch across multiple node types.

## 3. What is MissingNode?

MissingNode is a special node Jackson uses to represent a location not found in the tree. It is not a JSON token that can appear in a payload like null.

For example:

~~~java
JsonNode root = mapper.readTree("""
    {
      "name": "An"
    }
    """);

JsonNode email = root.path("email");

System.out.println(email.isMissingNode()); // true
System.out.println(email.isNull()); // false
~~~

The email property is not in the JSON. path() returns MissingNode instead of Java null.

### 3.1. MissingNode typically comes from path() and at()

Two safe access operations typically return MissingNode when not found:

~~~java
JsonNode missingByPath = root.path("email");
JsonNode missingByPointer = root.at("/profile/email");
~~~

Both can be checked with isMissingNode().

get() behaves differently: when a property does not exist, get() returns Java null.

### 3.2. MissingNode is a sentinel, not sender data

A JSON sender cannot send a token named MissingNode. It is Jackson's internal representation so tree-access APIs can return a JsonNode even when a location does not exist.

Therefore, do not interpret MissingNode as a JSON value that the client sent. It simply indicates that the path queried by the code did not find a node.

## 4. get() and path(): the source of the difference

The most noticeable difference between MissingNode and NullNode appears when using get() and path().

Suppose JSON:

~~~json
{
  "nickname": null
}
~~~

Access:

~~~java
JsonNode nicknameWithGet = root.get("nickname");
JsonNode emailWithGet = root.get("email");

JsonNode nicknameWithPath = root.path("nickname");
JsonNode emailWithPath = root.path("email");
~~~

Result:

| Expression | Result | Check |
|---|---|---|
| get("nickname") | NullNode | isNull() = true |
| get("email") | Java null | Reference == null |
| path("nickname") | NullNode | isNull() = true |
| path("email") | MissingNode | isMissingNode() = true |

Verification code:

~~~java
assertNotNull(root.get("nickname"));
assertTrue(root.get("nickname").isNull());

assertNull(root.get("email"));

assertTrue(root.path("nickname").isNull());
assertTrue(root.path("email").isMissingNode());
~~~

Both get() and path() preserve the distinction between explicit null and missing, but represent missing differently.

## 5. Do has() and hasNonNull() distinguish them?

ObjectNode/JsonNode provides has() and hasNonNull() to inspect properties.

With payload:

~~~json
{
  "name": "An",
  "nickname": null
}
~~~

Result:

~~~java
root.has("name");           // true
root.hasNonNull("name");    // true

root.has("nickname");       // true
root.hasNonNull("nickname");// false

root.has("email");          // false
root.hasNonNull("email");   // false
~~~

| State | has() | hasNonNull() |
|---|---:|---:|
| Has non-null value | true | true |
| Explicit JSON null | true | false |
| Missing | false | false |

has() distinguishes a present property from an absent property. hasNonNull() returns true only when the property is present and is not NullNode.

Note: hasNonNull() lumps explicit null and missing together into the same false result. If you need to know accurately whether the client sent null or omitted the field, use has() and then inspect the node.

## 6. How to fully check all three states

A simple helper can classify a field:

~~~java
public enum FieldPresence {
    MISSING,
    NULL,
    VALUE
}

public static FieldPresence presence(
    JsonNode object,
    String fieldName
) {
    JsonNode node = object.get(fieldName);

    if (node == null) {
        return FieldPresence.MISSING;
    }

    if (node.isNull()) {
        return FieldPresence.NULL;
    }

    return FieldPresence.VALUE;
}
~~~

Usage:

~~~java
switch (presence(root, "nickname")) {
    case MISSING -> System.out.println("Field was not sent");
    case NULL -> System.out.println("Field was sent as null");
    case VALUE -> System.out.println("Field has a value");
}
~~~

This helper assumes the root node is an object. If root may be an array, scalar, or null, check root.isObject() before calling property-handling logic.

Another way using path():

~~~java
JsonNode node = root.path("nickname");

if (node.isMissingNode()) {
    // Property does not exist.
} else if (node.isNull()) {
    // Property is present with null.
} else {
    // Property has a value.
}
~~~

Using path() is suitable when you want to avoid Java null. Using get() is suitable when you want to represent missing with a Java null reference and check it explicitly.

## 7. MissingNode and NullNode in nested access

Suppose JSON:

~~~json
{
  "customer": {
    "profile": {
      "nickname": null
    }
  }
}
~~~

Several scenarios can occur:

- customer is absent: the path customer/profile/nickname is missing.
- customer is present but null: cannot traverse further into customer object; the result of accessing deeper levels is missing.
- profile is absent: nickname is missing.
- nickname is present and null: the result is NullNode.

For example:

~~~java
JsonNode nickname = root
    .path("customer")
    .path("profile")
    .path("nickname");

if (nickname.isMissingNode()) {
    // A level in the path does not exist.
} else if (nickname.isNull()) {
    // nickname exists but has value null.
} else {
    String value = nickname.asText();
}
~~~

An important limitation: when chaining path(), if an intermediate level is missing, the final result only indicates that the path was not found. It does not tell you exactly which level was missing. If you need detailed error messages for each level, check each node separately.

For example:

~~~java
JsonNode customer = root.path("customer");

if (customer.isMissingNode()) {
    throw new IllegalArgumentException("customer is required");
}
if (customer.isNull()) {
    throw new IllegalArgumentException("customer cannot be null");
}
if (!customer.isObject()) {
    throw new IllegalArgumentException("customer must be an object");
}

JsonNode profile = customer.path("profile");

if (profile.isMissingNode()) {
    throw new IllegalArgumentException("profile is required");
}
if (profile.isNull()) {
    throw new IllegalArgumentException("profile cannot be null");
}
~~~

## 8. MissingNode and NullNode in arrays

A JSON array can contain explicit null:

~~~json
{
  "items": [
    "A",
    null,
    "C"
  ]
}
~~~

The element at index 1 is NullNode:

~~~java
JsonNode items = root.path("items");

JsonNode second = items.get(1);

assertNotNull(second);
assertTrue(second.isNull());
~~~

If accessing an out-of-range index:

~~~java
JsonNode outOfRangeByGet = items.get(3);
JsonNode outOfRangeByPath = items.path(3);
~~~

- get(3) returns Java null.
- path(3) returns MissingNode.

Comparison table:

| Array situation | get(index) | path(index) |
|---|---|---|
| Index has a value | Value node | Value node |
| Index has explicit null | NullNode | NullNode |
| Index out of range | Java null | MissingNode |

Do not confuse a null element with a non-existent element. An array containing null still has a size() that includes that position. An out-of-range index does not belong to the array.

## 9. at() and JsonPointer

at() takes a JSON Pointer and returns the node at the corresponding position. If the path does not exist, it returns MissingNode.

For example:

~~~java
JsonNode status = root.at("/order/status");
~~~

If JSON has:

~~~json
{
  "order": {
    "status": null
  }
}
~~~

status is NullNode.

If JSON lacks order or status, status is MissingNode.

Check:

~~~java
if (status.isMissingNode()) {
    // JSON Pointer did not find the position.
} else if (status.isNull()) {
    // Position exists and has JSON null.
}
~~~

at() helps avoid chaining path() multiple times. However, when you need to know which level in the path is missing, check each level or step through JsonPointer progressively.

## 10. Accessing values can lose the distinction

Value conversion methods such as asText(), asInt(), and asBoolean() can return fallbacks. Calling them directly without checking the node can lose the distinction between MissingNode, NullNode, and a node with a value.

For example:

~~~java
String name = root.path("name").asText("");
~~~

If name is missing, the empty fallback is returned. If name is explicit null, accessor behavior may also produce the fallback depending on the node API. After conversion, the code only has an empty string and no longer knows the original input state.

For numbers:

~~~java
int quantity = root.path("quantity").asInt(0);
~~~

Missing, null, or wrong-type quantity can be collapsed into the same fallback value depending on the conversion method. If 0 is a valid value, this can mask errors.

Safe approach:

~~~java
JsonNode quantityNode = root.path("quantity");

if (quantityNode.isMissingNode()) {
    throw new IllegalArgumentException("quantity is missing");
}
if (quantityNode.isNull()) {
    throw new IllegalArgumentException("quantity cannot be null");
}
if (!quantityNode.isIntegralNumber()
        || !quantityNode.canConvertToInt()) {
    throw new IllegalArgumentException("quantity must be an integer");
}

int quantity = quantityNode.intValue();
~~~

Principle: check presence and null first, check type next, and only then convert the value.

## 11. Impact when converting JsonNode to POJOs

When using the Tree Model, Jackson preserves MissingNode/NullNode at the tree access level. However, when converting to a POJO, the distinction can be lost depending on field types and instantiation mechanisms.

For example:

~~~java
public class UserPatch {
    private String nickname;

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
~~~

If deserializing JSON directly into UserPatch:

- JSON without nickname: the field may retain its initial value or null depending on how the object is created.
- JSON with nickname: null: the setter may receive null.
- If the field was initially null, both missing and explicit null can result in Java null.

Therefore, if the API needs to distinguish missing and null, a standard DTO with only String may not be enough. A presence wrapper type or handling via JsonNode before mapping is needed.

### 11.1. Reading JsonNode and converting the value part

You can check the state first:

~~~java
JsonNode root = mapper.readTree(json);
JsonNode nickname = root.get("nickname");

if (nickname == null) {
    // Do not update nickname.
} else if (nickname.isNull()) {
    // Clear nickname.
} else if (nickname.isTextual()) {
    String value = nickname.textValue();
    // Assign new nickname.
} else {
    throw new IllegalArgumentException("nickname must be a string or null");
}
~~~

This is a simple way to preserve presence semantics for a single field.

### 11.2. Using a presence wrapper

For applications with many PATCH DTOs, you can create a type representing the three states:

~~~java
public sealed interface FieldValue<T>
        permits FieldValue.Missing, FieldValue.NullValue, FieldValue.Present {

    record Missing<T>() implements FieldValue<T> {}
    record NullValue<T>() implements FieldValue<T> {}
    record Present<T>(T value) implements FieldValue<T> {}
}
~~~

An adapter reading JsonNode can return:

- Missing when get() returns Java null.
- NullValue when node.isNull().
- Present(value) when the node is valid and converted.

The wrapper keeps the service layer from having to deal with JsonNode directly. This is an application design, not a type provided out of the box by Jackson.

## 12. PATCH semantics: why the distinction matters

In PATCH APIs, the three states typically have different meanings:

| JSON input | Update meaning |
|---|---|
| Field does not appear | Keep current value unchanged |
| Field present with null | Clear current value or set to null |
| Field present with value | Replace with new value |

Example current data:

~~~json
{
  "displayName": "An",
  "phone": "0900000000"
}
~~~

PATCH request:

~~~json
{
  "displayName": null
}
~~~

According to the semantics above:

- displayName is cleared.
- phone is kept unchanged because the field does not appear.

If code deserializes directly into a DTO where both missing and null become Java null, the service cannot tell whether to keep or clear displayName/phone. This is a common bug when using regular update DTOs for PATCH.

Handling with JsonNode:

~~~java
JsonNode patch = mapper.readTree(json);

if (patch.has("displayName")) {
    JsonNode value = patch.get("displayName");

    if (value.isNull()) {
        user.clearDisplayName();
    } else if (value.isTextual()) {
        user.rename(value.textValue());
    } else {
        throw new IllegalArgumentException(
            "displayName must be a string or null"
        );
    }
}
~~~

The condition patch.has("displayName") is true only when the property is present, including explicit null. If the field is missing, the update block does not run.

If the API follows JSON Merge Patch (RFC 7396), null in the patch object has the semantics of deleting the target property. You must clearly define the media type and application rules, because a custom PATCH API may define it differently. Do not automatically assume every PATCH endpoint is JSON Merge Patch.

## 13. Validating required and optional fields

For required fields, you should distinguish:

- Missing: client did not provide the field.
- Null: client provided it without a value.
- Wrong type: client provided a value that does not match the schema.
- Empty: has a value of the right type but empty, e.g. string "" or array [].

Example validating email:

~~~java
JsonNode email = root.path("email");

if (email.isMissingNode()) {
    throw new IllegalArgumentException("email is required");
}
if (email.isNull()) {
    throw new IllegalArgumentException("email cannot be null");
}
if (!email.isTextual() || email.textValue().isBlank()) {
    throw new IllegalArgumentException("email must be a non-empty string");
}
~~~

For optional fields, the contract may allow missing and null, though you still need to decide whether both cases carry the same meaning.

Do not use hasNonNull() for required fields if you want to distinguish missing from explicit null errors; it simply returns false for both.

## 14. MissingNode is not the same as EmptyNode or empty values

Some other states are also easy to confuse:

| Node/value | Meaning |
|---|---|
| MissingNode | Location does not exist in the tree |
| NullNode | JSON null |
| TextNode("") | String is present but empty |
| Empty ArrayNode | Array is present but has no elements |
| Empty ObjectNode | Object is present but has no properties |
| BooleanNode(false) | Boolean value false |
| IntNode(0) | Numeric value 0 |

For example:

~~~json
{
  "missingExample": null,
  "emptyText": "",
  "emptyArray": [],
  "emptyObject": {},
  "enabled": false,
  "count": 0
}
~~~

In the JSON above, missingExample is not a MissingNode; it is a NullNode because the field is present with null. Only a field that is completely undeclared is missing.

Do not use isEmpty() to check for missing or null. isEmpty() primarily relates to containers with no elements/properties; use isMissingNode() and isNull() for the proper semantics.

## 15. Testing the distinction between MissingNode and NullNode

You should write tests directly for these states:

~~~java
@Test
void distinguishesMissingAndNullNodes() throws Exception {
    JsonNode root = mapper.readTree("""
        {
          "nickname": null,
          "name": "An",
          "roles": []
        }
        """);

    assertTrue(root.path("email").isMissingNode());
    assertFalse(root.path("email").isNull());

    assertTrue(root.path("nickname").isNull());
    assertFalse(root.path("nickname").isMissingNode());

    assertTrue(root.path("name").isTextual());
    assertTrue(root.path("roles").isArray());
    assertEquals(0, root.path("roles").size());
}
~~~

Testing get():

~~~java
@Test
void getUsesJavaNullForMissingProperty() throws Exception {
    JsonNode root = mapper.readTree("""
        {
          "nickname": null
        }
        """);

    assertNull(root.get("email"));
    assertNotNull(root.get("nickname"));
    assertTrue(root.get("nickname").isNull());
}
~~~

Testing has():

~~~java
@Test
void hasDistinguishesPresenceFromNonNull() throws Exception {
    JsonNode root = mapper.readTree("""
        {
          "nickname": null
        }
        """);

    assertTrue(root.has("nickname"));
    assertFalse(root.hasNonNull("nickname"));

    assertFalse(root.has("email"));
    assertFalse(root.hasNonNull("email"));
}
~~~

Testing nested path:

~~~java
@Test
void pathReturnsMissingNodeForMissingNestedPath() throws Exception {
    JsonNode root = mapper.readTree("""
        {
          "customer": {
            "profile": {
              "nickname": null
            }
          }
        }
        """);

    assertTrue(
        root.path("customer").path("profile")
            .path("email").isMissingNode()
    );

    assertTrue(
        root.path("customer").path("profile")
            .path("nickname").isNull()
    );
}
~~~

Testing array:

~~~java
@Test
void distinguishesNullArrayElementAndOutOfRangeIndex() throws Exception {
    JsonNode root = mapper.readTree("""
        {
          "items": ["A", null]
        }
        """);

    JsonNode items = root.path("items");

    assertTrue(items.path(1).isNull());
    assertTrue(items.path(2).isMissingNode());
}
~~~

These tests protect payload semantics. If code switches to using asText() or asInt() with fallbacks without checking the node, tests can catch missing and null being conflated.

## 16. Common pitfalls

| Pitfall | Cause | Resolution |
|---|---|---|
| Comparing node to null and treating it as JSON null | Confusing Java null with NullNode | Use isNull() for JSON null |
| Using isNull() to detect absent fields | MissingNode is not NullNode | Use isMissingNode() or get()==null |
| Using hasNonNull() to check if field was sent | hasNonNull() is false for both missing and null | Use has() |
| Chaining get() causes NullPointerException | get() returns Java null when an intermediate level is missing | Use path() or check each level |
| Chaining path() but skipping type checks | path() is only safe for missing, does not guarantee schema | Use isObject(), isTextual(), isArray() |
| Using asText/asInt fallbacks too early | Loses input distinction | Check missing/null/type before converting |
| Deserializing PATCH into a normal DTO | Missing and null may both become null | Use JsonNode or a presence wrapper |
| Treating [] or {} as missing | Confusing empty container with non-existent location | Check isArray/isObject and size() |
| Assuming MissingNode is a JSON token | Confusing access sentinel with source data | Treat MissingNode as a lookup result |

## 17. Workflow for handling a property in the Tree Model

~~~text
Access property with get() or path()
                  |
                  v
         Does the node exist?
             /       \
            No        Yes
            |         |
            v         v
         MISSING   Is node a NullNode?
                       /      \
                     Yes       No
                     |          |
                     v          v
                   NULL     Check type
                                |
                                v
                         Convert value and
                         validate business rules
~~~

If using get(), the "No" branch is Java null. If using path(), the "No" branch is MissingNode. When the property is present with JSON null, both give NullNode.

For nested fields, perform level-by-level checks if you need to report exactly which level is missing or null.

## 18. Design principles

1. **Distinguish three states:** Java null, MissingNode, and NullNode have different meanings.
2. **Use the right API:** get() returns Java null when missing; path()/at() return MissingNode.
3. **Check presence separately:** has() distinguishes a present property; hasNonNull() merges missing and null.
4. **Check types before reading:** MissingNode and NullNode are not valid objects, arrays, or scalars for every field.
5. **Do not use fallbacks too early:** asText/asInt can lose information about the input state.
6. **Preserve PATCH semantics:** missing usually means do not update; null can mean clear.
7. **Do not confuse empty with missing:** "", [], {}, 0, and false are all present values.
8. **Test the contract:** test missing, explicit null, value, empty, and wrong type separately.
9. **Convert to DTOs when the schema is stable:** Tree Model suits dynamic data, DTOs suit structured business logic.

MissingNode and NullNode are two tools that help Jackson's Tree Model accurately represent the difference between a non-existent location and a JSON null value. When handling dynamic data, preserve this distinction until the business layer decides how to interpret it. That way, an API can enforce proper semantics for required fields, optional fields, and PATCH without accidentally turning missing data into null or vice versa.
