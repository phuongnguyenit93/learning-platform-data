# Reading Data Types and Avoiding Unintended Default Conversions

The Jackson Tree Model represents JSON as a tree of nodes. Each node has a specific data type such as object, array, string, number, boolean, or null. When reading JSON into a `JsonNode`, an application can inspect the node type before extracting the value, rather than asking Jackson to automatically convert it to a Java type under an implicit rule.

An important point to note is that many convenience methods on `JsonNode`, such as `asInt()`, `asLong()`, `asBoolean()`, or `asText()`, are designed for convenience and may perform coercion (flexible conversion) or return a default value when the node is incompatible. If used without checking the data type, an invalid payload can turn into `0`, `false`, an empty string, or another seemingly valid value. Such errors become hard to detect and can propagate deep into business logic.

To read data safely, distinguish missing nodes, JSON null nodes, and nodes with values; check node types with `isTextual()`, `isIntegralNumber()`, `isBoolean()`, etc.; check numeric ranges with `canConvertToInt()` or `canConvertToLong()`; and only use default values when explicitly permitted by the contract.

## 1. Tree Model and JsonNode

Jackson Databind provides the Tree Model to represent a JSON document as a tree. The base class is `JsonNode`; concrete nodes represent objects, arrays, strings, numbers, booleans, and null.

Example JSON:

```json
{
  "id": 23,
  "name": "Lan",
  "active": true,
  "score": 8.75,
  "tags": ["java", "jackson"],
  "address": {
    "city": "Ho Chi Minh City"
  },
  "note": null
}
```

Reading JSON into a tree:

```java
ObjectMapper mapper = new ObjectMapper();
JsonNode root = mapper.readTree(json);
```

`root` represents the outermost object. Individual nodes can be retrieved:

```java
JsonNode idNode = root.get("id");
JsonNode nameNode = root.get("name");
JsonNode tagsNode = root.get("tags");
JsonNode addressNode = root.get("address");
JsonNode noteNode = root.get("note");
```

The Tree Model is useful when the JSON structure is dynamic, only some fields need to be read, or payloads must be validated before mapping to DTOs. However, the convenience of conversion methods does not mean every value should be coerced automatically.

## 2. Distinguishing missing, null, and concrete values

These three states are different:

```json
{}
```

```json
{"note": null}
```

```json
{"note": "Hello"}
```

With `get("note")`:

- If the key does not exist, `get()` returns Java `null`.
- If the key is present and the JSON value is `null`, `get()` returns a `NullNode`.
- If the key has a value, `get()` returns the corresponding node.

You can check:

```java
JsonNode note = root.get("note");

if (note == null) {
    // Property does not exist.
} else if (note.isNull()) {
    // Property is present with JSON null.
} else {
    // Property has a non-null value.
}
```

The `has()` and `hasNonNull()` methods also differ:

| Method | Key missing | Key has JSON null | Key has value |
|---|---:|---:|---:|
| `has("note")` | `false` | `true` | `true` |
| `hasNonNull("note")` | `false` | `false` | `true` |

If you need to distinguish "not sent" from "sent null", use `has()` and then check `isNull()`. If you only use `hasNonNull()`, the first two states are merged.

### 2.1. get() and path()

`get()` returns Java `null` if the property does not exist. `path()` returns `MissingNode` instead of Java null:

```java
JsonNode missing = root.path("notFound");

if (missing.isMissingNode()) {
    // Path does not exist.
}
```

`path()` is useful for nested access without checking for null at every step:

```java
String city = root.path("address").path("city").asText();
```

However, calling `asText()` immediately as above can mask a missing path or wrong type. If the field is required, keep the node and check it first:

```java
JsonNode cityNode = root.path("address").path("city");

if (!cityNode.isTextual()) {
    throw new IllegalArgumentException("address.city must be a string");
}

String city = cityNode.textValue();
```

## 3. Node types and how to identify them

Jackson provides node type-checking methods:

| JSON type | Check method | Example |
|---|---|---|
| Object | `isObject()` | `{"id": 23}` |
| Array | `isArray()` | `[1, 2, 3]` |
| String | `isTextual()` | `"Lan"` |
| Number | `isNumber()` | `23`, `8.75` |
| Integer | `isIntegralNumber()` | `23` |
| Floating-point number | `isFloatingPointNumber()` | `8.75`, `1e3` |
| Boolean | `isBoolean()` | `true`, `false` |
| Null | `isNull()` | `null` |
| Missing | `isMissingNode()` | Path does not exist in tree |

Example checking before reading:

```java
JsonNode activeNode = root.get("active");

if (activeNode == null || !activeNode.isBoolean()) {
    throw new IllegalArgumentException("active must be provided as a boolean");
}

boolean active = activeNode.booleanValue();
```

`isNumber()` only indicates that the node is a number. If an integer is required, use `isIntegralNumber()` instead of `isNumber()`, because `12.5` is also a number but not an integer.

## 4. Why can asXxx() methods be dangerous?

The `asXxx()` methods make retrieving values from a node convenient, but they can convert from other forms or return default values when conversion is not possible.

For example:

```java
int quantity = root.path("quantity").asInt();
boolean enabled = root.path("enabled").asBoolean();
String name = root.path("name").asText();
```

If `quantity` does not exist or the node cannot be converted to an integer, `asInt()` does not necessarily throw an error; it may return `0`. Similarly, `asBoolean()` can return `false`, and `asText()` can return an empty string for missing or incompatible nodes.

When `0`, `false`, or `""` are valid business values, using implicit fallbacks makes an erroneous payload look like a valid payload.

Example JSON:

```json
{
  "quantity": "unknown",
  "enabled": "perhaps",
  "name": null
}
```

If code reads directly using `asInt()`, `asBoolean()`, or `asText()`, it may fail to detect that the data does not match the type required by the contract.

Rule: **check the node first, then use the value-extraction method matching the node type.**

## 5. Reading Strings safely

If the contract requires a field to be a JSON string, confirm `isTextual()`:

```java
JsonNode nameNode = root.get("name");

if (nameNode == null || !nameNode.isTextual()) {
    throw new IllegalArgumentException("name must be a string");
}

String name = nameNode.textValue();
```

`textValue()` returns the string value of a `TextNode`; if the node is not textual, it does not perform coercion like `asText()`.

Distinguishing cases:

| JSON | `isTextual()` | Meaning |
|---|---:|---|
| `"Lan"` | `true` | Valid string |
| `123` | `false` | Number, not string |
| `true` | `false` | Boolean, not string |
| `null` | `false` | Null |
| Key missing | No node or `MissingNode` | Not provided |

If the API intentionally allows numbers to be sent as strings, specify coercion explicitly in the contract and convert in a controlled manner. Do not accept all node types automatically just because `asText()` can produce a string.

## 6. Reading integers and checking value ranges

If a field requires an `int`, check both numeric type and range:

```java
JsonNode quantityNode = root.get("quantity");

if (quantityNode == null || !quantityNode.isIntegralNumber()) {
    throw new IllegalArgumentException("quantity must be an integer");
}

if (!quantityNode.canConvertToInt()) {
    throw new IllegalArgumentException("quantity is outside int range");
}

int quantity = quantityNode.intValue();
```

`isIntegralNumber()` prevents JSON `3.5` from being read as an integer. `canConvertToInt()` checks whether the value can fit in the `int` range. Only then should `intValue()` be called.

For `long`:

```java
JsonNode idNode = root.get("id");

if (idNode == null || !idNode.isIntegralNumber()) {
    throw new IllegalArgumentException("id must be an integer");
}

if (!idNode.canConvertToLong()) {
    throw new IllegalArgumentException("id is outside long range");
}

long id = idNode.longValue();
```

If the number can exceed the `long` range, get `BigInteger`:

```java
if (idNode == null || !idNode.isIntegralNumber()) {
    throw new IllegalArgumentException("id must be an integer");
}

BigInteger id = idNode.bigIntegerValue();
```

`BigInteger` avoids primitive overflow, though applications should still impose length limits and business ranges to prevent overly large data from consuming resources.

## 7. Reading exact decimal numbers

If a field needs a decimal number, retrieve `BigDecimal`:

```java
JsonNode priceNode = root.get("price");

if (priceNode == null || !priceNode.isNumber()) {
    throw new IllegalArgumentException("price must be a number");
}

BigDecimal price = priceNode.decimalValue();
```

If the requirement only accepts tokens with a fractional part, you can check `isFloatingPointNumber()`. However, if the API allows both `10` and `10.0` for the same price field, `isNumber()` is more appropriate.

To preserve precision when parsing the Tree Model, you can configure the reader:

```java
ObjectReader exactReader = mapper.reader()
    .with(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);

JsonNode root = exactReader.readTree(json);
BigDecimal price = root.path("price").decimalValue();
```

If a node has already been created as a `DoubleNode`, calling `decimalValue()` afterward cannot accurately recover the original decimal token. To preserve exact decimals, configure it before parsing or map directly to a DTO with a `BigDecimal` field.

For currency, besides numeric type, you also need to validate scale, currency unit, and rounding rules. `BigDecimal` does not decide that business logic on its own.

## 8. Reading Booleans without turning invalid data into false

If the contract requires a boolean:

```java
JsonNode activeNode = root.get("active");

if (activeNode == null || !activeNode.isBoolean()) {
    throw new IllegalArgumentException("active must be a boolean");
}

boolean active = activeNode.booleanValue();
```

Avoid using:

```java
boolean active = root.path("active").asBoolean();
```

unless the contract specifies that missing or unconvertible values default to `false`. If the client sends `"yes"`, `0`, or omits the key entirely, `asBoolean()` may yield a fallback instead of throwing an error.

If the field is optional, handle the missing state separately:

```java
JsonNode activeNode = root.get("active");

if (activeNode == null) {
    // Not provided: use current value or contract default.
} else if (activeNode.isNull()) {
    // Null present: reject or handle null per contract.
} else if (activeNode.isBoolean()) {
    boolean active = activeNode.booleanValue();
} else {
    throw new IllegalArgumentException("active must be boolean or null");
}
```

## 9. Reading Arrays and Objects safely

Do not assume a node is always an array or an object:

```java
JsonNode tagsNode = root.get("tags");

if (tagsNode == null || !tagsNode.isArray()) {
    throw new IllegalArgumentException("tags must be an array");
}

for (JsonNode tagNode : tagsNode) {
    if (!tagNode.isTextual()) {
        throw new IllegalArgumentException("each tag must be a string");
    }
    String tag = tagNode.textValue();
    processTag(tag);
}
```

If the API allows an empty array, the loop executes zero times and the result is an empty list. An empty array is not a missing or null node.

For nested objects:

```java
JsonNode addressNode = root.get("address");

if (addressNode == null || !addressNode.isObject()) {
    throw new IllegalArgumentException("address must be an object");
}

JsonNode cityNode = addressNode.get("city");
if (cityNode == null || !cityNode.isTextual()) {
    throw new IllegalArgumentException("address.city must be a string");
}
```

Checking each level helps errors pinpoint the exact invalid path. If the structure is stable and has many fields, mapping the whole tree to a DTO via `treeToValue()` can be cleaner after confirming the root node is an object.

## 10. Do not use default values implicitly

Some overloads of `asXxx()` allow passing a default value:

```java
int pageSize = root.path("pageSize").asInt(20);
String locale = root.path("locale").asText("vi-VN");
```

This is not wrong if the contract clearly states:

- If `pageSize` is missing or unreadable, use 20.
- If `locale` is missing or unreadable, use `vi-VN`.

However, it can cause bugs if wrong-type data should be rejected. For example, `pageSize: "many"` gets replaced with 20, masking the client error.

You should distinguish two purposes:

- **Contract default:** missing field is allowed and has a defined default value. You may use `asInt(defaultValue)` while still checking invalid cases that must be rejected.
- **Validation:** field is required or must have the right type. Check presence, node type, and value range; if invalid, return an error.

Example handling optional page size:

```java
int pageSize = 20;
JsonNode pageSizeNode = root.get("pageSize");

if (pageSizeNode != null) {
    if (!pageSizeNode.isIntegralNumber()
            || !pageSizeNode.canConvertToInt()) {
        throw new IllegalArgumentException("pageSize must be an integer");
    }

    pageSize = pageSizeNode.intValue();
}

if (pageSize < 1 || pageSize > 100) {
    throw new IllegalArgumentException("pageSize must be between 1 and 100");
}
```

In the example, missing `pageSize` uses 20; if a value of the wrong type is present, an error is thrown. This avoids letting fallbacks hide invalid payloads.

## 11. Avoiding unintended numeric string conversion

JSON distinguishes number and string:

```json
{"quantity": 12}
```

differs from:

```json
{"quantity": "12"}
```

If the contract requires a number, check `isNumber()` or `isIntegralNumber()`. Do not accept a string simply because `asInt()` can convert some textual forms.

If a legacy system must accept numbers as strings, handle it explicitly:

```java
JsonNode quantityNode = root.get("quantity");

if (quantityNode == null) {
    throw new IllegalArgumentException("quantity is required");
}

int quantity;
if (quantityNode.isIntegralNumber() && quantityNode.canConvertToInt()) {
    quantity = quantityNode.intValue();
} else if (quantityNode.isTextual()) {
    try {
        quantity = Integer.parseInt(quantityNode.textValue());
    } catch (NumberFormatException exception) {
        throw new IllegalArgumentException("quantity must be an integer", exception);
    }
} else {
    throw new IllegalArgumentException("quantity must be an integer number or numeric string");
}
```

The code above makes the two allowed input forms explicit. If the string may contain whitespace, plus signs, or other formats, decide whether to trim or allow them per the contract; do not let implicit coercion decide on behalf of the application.

## 12. Converting JsonNode to a DTO after validation

The Tree Model does not force an application to read every field manually. Once the node structure is verified, you can use `treeToValue()`:

```java
if (!root.isObject()) {
    throw new IllegalArgumentException("request must be a JSON object");
}

JsonNode dataNode = root.get("data");
if (dataNode == null || !dataNode.isObject()) {
    throw new IllegalArgumentException("data must be an object");
}

StudentDto student = mapper.treeToValue(dataNode, StudentDto.class);
```

If a nested structure has generic types, you can use `readerFor(JavaType)` with `treeAsTokens()` or `convertValue()` with an appropriate target type. Avoid converting to `Object.class` and casting, as that loses type information and introduces `ClassCastException` risks later.

Example with collection types:

```java
JavaType studentListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, StudentDto.class);

List<StudentDto> students = mapper.readerFor(studentListType)
    .readValue(root.path("students").traverse(mapper));
```

Before mapping, you still need to confirm that `students` exists and is an array if the contract requires it. Exact reading approaches can vary by Jackson version; for simple code, `convertValue()` can also be used when the target type is provided:

```java
List<StudentDto> students = mapper.convertValue(
    root.path("students"),
    new TypeReference<List<StudentDto>>() {}
);
```

`convertValue()` performs an in-memory conversion; it does not replace structural validation. Check the input node before converting to avoid unintended coercion of an invalid value.

## 13. Practical example: reading a webhook with optional fields

Suppose a webhook has the form:

```json
{
  "eventType": "profile.updated",
  "userId": 23,
  "payload": {
    "displayName": "Lan",
    "bio": null,
    "active": true
  }
}
```

The application requires:

- `eventType` is a required string.
- `userId` is a positive integer within the `long` range.
- `payload` is an object.
- `displayName`, if present, must be a string.
- `bio` distinguishes missing, null, and string.
- `active`, if present, must be a boolean.

Example handling:

```java
JsonNode root = mapper.readTree(json);

if (!root.isObject()) {
    throw new IllegalArgumentException("Webhook must be an object");
}

JsonNode eventTypeNode = root.get("eventType");
if (eventTypeNode == null || !eventTypeNode.isTextual()) {
    throw new IllegalArgumentException("eventType must be a string");
}
String eventType = eventTypeNode.textValue();

JsonNode userIdNode = root.get("userId");
if (userIdNode == null || !userIdNode.isIntegralNumber()
        || !userIdNode.canConvertToLong()) {
    throw new IllegalArgumentException("userId must be a long integer");
}
long userId = userIdNode.longValue();
if (userId <= 0) {
    throw new IllegalArgumentException("userId must be positive");
}

JsonNode payload = root.get("payload");
if (payload == null || !payload.isObject()) {
    throw new IllegalArgumentException("payload must be an object");
}

JsonNode displayNameNode = payload.get("displayName");
if (displayNameNode != null && !displayNameNode.isTextual()) {
    throw new IllegalArgumentException("displayName must be a string");
}

JsonNode bioNode = payload.get("bio");
boolean bioProvided = bioNode != null;
String bio = null;
if (bioProvided && !bioNode.isNull()) {
    if (!bioNode.isTextual()) {
        throw new IllegalArgumentException("bio must be a string or null");
    }
    bio = bioNode.textValue();
}

JsonNode activeNode = payload.get("active");
Boolean active = null;
if (activeNode != null) {
    if (!activeNode.isBoolean()) {
        throw new IllegalArgumentException("active must be a boolean");
    }
    active = activeNode.booleanValue();
}
```

In the example, `bioProvided` distinguishes a missing key from an explicit null. `active` uses `Boolean` because the field may not be provided; do not use primitive `boolean` if you need to preserve that state.

The sample code focuses on demonstrating node type checking. In a real application, convert the result into a strongly typed DTO/command, centralize validation in an appropriate component, and avoid having one large controller contain all parsing logic.

## 14. Testing data type reading

You should test both valid payloads and wrong-type payloads. Example with JUnit 5:

```java
class JsonNodeTypeTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void distinguishesMissingFromExplicitNull() throws Exception {
        JsonNode missingRoot = mapper.readTree("{}");
        JsonNode nullRoot = mapper.readTree("{\"note\":null}");

        assertFalse(missingRoot.has("note"));
        assertTrue(nullRoot.has("note"));
        assertTrue(nullRoot.get("note").isNull());
    }

    @Test
    void rejectsDecimalWhenIntegerIsRequired() throws Exception {
        JsonNode root = mapper.readTree("{\"quantity\":3.5}");
        JsonNode quantity = root.get("quantity");

        assertFalse(quantity.isIntegralNumber());
    }

    @Test
    void checksIntegerRangeBeforeConversion() throws Exception {
        JsonNode root = mapper.readTree("{\"quantity\":2147483648}");
        JsonNode quantity = root.get("quantity");

        assertTrue(quantity.isIntegralNumber());
        assertFalse(quantity.canConvertToInt());
        assertTrue(quantity.canConvertToLong());
    }
}
```

In addition, test:

- Missing fields.
- Fields with JSON null.
- Fields with the right type.
- Fields with the wrong type that `asXxx()` might convert.
- Numbers exceeding the `int` or `long` range.
- Empty strings versus null.
- Empty arrays/objects versus wrong-type nodes.
- Boolean `false` versus missing fields.
- Non-existent nested paths.

Tests should run with the application's actual `ObjectMapper`, including configured modules and features. Coercion or null configuration can make behavior differ from the default mapper in examples.

## 15. Common pitfalls

### Calling asInt() for a required field without checking

Wrong-type or missing values can become `0`, masking invalid payloads. Check `isIntegralNumber()` and `canConvertToInt()` first.

### Using hasNonNull() when null needs to be distinguished

`hasNonNull()` returns false for both missing keys and null keys. Use `has()` then `isNull()` if the two states have different meanings.

### Using asText() for every node type

`asText()` can produce string representations from numbers or booleans. If the contract requires a JSON string, check `isTextual()` and use `textValue()`.

### Using asBoolean() and treating false as a safe default

Boolean `false` is a valid value. If a missing or wrong-type node also yields false, the application cannot tell whether the client sent false or an invalid payload. Check `isBoolean()` first.

### Converting decimal numbers into integers

Do not call `intValue()` on node `3.9` if the contract requires an integer. Check `isIntegralNumber()` before converting.

### Calling decimalValue() after already parsing as DoubleNode

Converting after precision has already been lost cannot recover the original token. Configure `USE_BIG_DECIMAL_FOR_FLOATS` before reading or map directly into `BigDecimal`.

### Using path() and immediately retrieving the value

`path()` avoids Java null but can return `MissingNode`. If the field is required, check the node before using it.

## 16. Safe data reading workflow with the Tree Model

When reading a payload that is not fully trusted or has a dynamic structure, you can apply this sequence:

1. Parse JSON into a `JsonNode` using the configured mapper.
2. Verify the root node is an object/array matching the contract.
3. For each field, check presence using `get()` or `has()`.
4. Distinguish missing, null, and concrete values.
5. Check the node type using `isTextual()`, `isIntegralNumber()`, `isBoolean()`, etc.
6. For numbers, check range before converting to primitive types.
7. Use `textValue()`, `intValue()`, `longValue()`, `decimalValue()`, or `booleanValue()` after confirming the type.
8. Only use fallbacks when defaults are specified in the contract; do not use fallbacks to hide invalid data.
9. Map to a strongly typed DTO/command and perform business validation.
10. Return a contextual error if the payload is invalid; avoid logging sensitive data intact.

## 17. Cheat sheet of JsonNode APIs

| Purpose | API to use | Notes |
|---|---|---|
| Check object | `isObject()` | Do not assume root is always an object |
| Check array | `isArray()` | Empty array is still a valid array |
| Check string | `isTextual()` + `textValue()` | Do not use `asText()` instead of type check |
| Check integer | `isIntegralNumber()` | `isNumber()` also includes decimals |
| Check any number | `isNumber()` | Still need to check range and precision |
| Check int/long range | `canConvertToInt()`, `canConvertToLong()` | Check before calling `intValue()`/`longValue()` |
| Read exact decimal | `decimalValue()` | Configure BigDecimal before parsing if precision must be kept |
| Check boolean | `isBoolean()` + `booleanValue()` | Do not let wrong-type nodes become false |
| Distinguish missing/null keys | `has()`, `get()`, `isNull()` | `hasNonNull()` merges missing and null |
| Safe path access | `path()` + `isMissingNode()` | Do not skip checking missing nodes |
| Get node type | `getNodeType()` or `isXxx()` methods | Use node type to choose appropriate conversion |

The Tree Model enables flexible JSON reading, but convenience conversion methods can mask wrong data types through coercion or default values. When a contract requires a specific type, validate the node first before retrieving its value. In particular, distinguish missing nodes from JSON null, check numeric ranges, and only use fallbacks when they are an intentional part of the contract. This approach ensures untyped data is handled safely before entering DTOs and business logic.
