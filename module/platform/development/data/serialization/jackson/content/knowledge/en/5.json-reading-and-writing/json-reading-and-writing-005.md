# Handling Root Objects, Root Arrays, and Scalar Values

When reading or writing JSON with Jackson, the first thing to identify is **the value type at the top level of the JSON document**. That root value can be an object, an array, or a scalar value such as a string, number, boolean, or null.

The target Java data type must match the shape of the JSON at the root level. A JSON object typically maps to a DTO or a `Map`; a JSON array typically maps to an array or a collection; a JSON scalar typically maps to a simple Java type. If the wrong target type is chosen, Jackson may report a mapping error even when the JSON is completely syntactically valid.

This lesson guides you through identifying, reading, writing, and validating these three root value forms using Jackson Databind, while also explaining when to use the tree model or streaming API.

## 1. Understanding the root value of a JSON document

A complete JSON document represents a single value. According to JSON syntax, the root-level value can belong to one of the following forms:

| Root value form | Example | Common Java types |
| --- | --- | --- |
| Object | `{"id": 10, "name": "An"}` | DTO, record, `Map`, `ObjectNode` |
| Array | `[{"id": 10}, {"id": 11}]` | `List<T>`, `T[]`, `ArrayNode` |
| String | `"Jackson"` | `String` |
| Number | `42` or `12.50` | `Integer`, `Long`, `BigInteger`, `BigDecimal` |
| Boolean | `true` or `false` | `Boolean`, `boolean` |
| Null | `null` | Java `null` or `NullNode` |

There is no requirement that every JSON document must begin with an object. A JSON array or a scalar is also a valid JSON document.

You must distinguish the **root value** from properties inside an object. For example:

```json
{
  "user": {
    "id": 10,
    "name": "An"
  },
  "roles": ["READER", "EDITOR"],
  "active": true
}
```

The root value here is an object. The `user` property contains a nested object, `roles` contains an array, and `active` contains a boolean. When reading the entire document into a DTO, the target type must describe the root object; you cannot use `UserDto` alone to read the entire JSON above.

Always ask yourself: **what is the first token of the document, and what structure is the target Java type expecting?** This question locates most mapping errors between objects, arrays, and scalars.

## 2. Handling root objects

A root object starts with a curly brace `{` and contains property name and value pairs. This is the most common shape in request/response APIs because each field has an explicit name.

Example:

```json
{
  "id": 101,
  "name": "Mechanical Keyboard",
  "price": 1250000.00,
  "available": true
}
```

### 2.1. Reading an object into a DTO or record

If the JSON structure is known, declare the corresponding Java type:

```java
public record ProductDto(
    long id,
    String name,
    BigDecimal price,
    boolean available
) {}
```

Use `ObjectMapper.readValue` to deserialize:

```java
ObjectMapper mapper = new ObjectMapper();

String json = """
    {
      "id": 101,
      "name": "Mechanical Keyboard",
      "price": 1250000.00,
      "available": true
    }
    """;

ProductDto product = mapper.readValue(json, ProductDto.class);
```

Jackson reads the root object, matches corresponding properties, and passes values into the record's canonical constructor. For mutable DTO classes, Jackson can use constructors, fields, or setters depending on how the class and mapper are configured.

If the JSON has nested properties, declare nested DTOs rather than forcing the entire structure into strings:

```java
public record AddressDto(String city, String country) {}

public record CustomerDto(
    long id,
    String name,
    AddressDto address
) {}
```

Corresponding JSON:

```json
{
  "id": 7,
  "name": "Minh",
  "address": {
    "city": "Ho Chi Minh City",
    "country": "Vietnam"
  }
}
```

The root object is still a `CustomerDto`. `AddressDto` only represents the object inside the `address` property.

### 2.2. Writing a DTO to a JSON object

The reverse direction uses `writeValueAsString`:

```java
ProductDto product = new ProductDto(
    101L,
    "Mechanical Keyboard",
    new BigDecimal("1250000.00"),
    true
);

String json = mapper.writeValueAsString(product);
```

The output has an object shape:

```json
{"id":101,"name":"Mechanical Keyboard","price":1250000.00,"available":true}
```

Jackson automatically chooses property names and serializers for each value based on Java types, annotations, and mapper configuration. If you need to rename fields, ignore fields, or control null fields, use the corresponding annotations/configurations; there is no need to manually concatenate JSON strings.

### 2.3. Reading an object into a Map

When a structure does not yet have a DTO or only needs key-value processing, you can read the object into a `Map`:

```java
Map<String, Object> values = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);
```

Nested objects can become nested `Map` instances, arrays become `List` instances, and scalars become simple Java types. This approach is flexible, yet reduces type safety: the program must check types and cast when retrieving each value.

Example:

```java
Object rawPrice = values.get("price");

if (rawPrice instanceof Number number) {
    BigDecimal price = new BigDecimal(number.toString());
}
```

For stable data contracts, DTOs or records are usually easier to read, easier to validate, and safer than `Map`. Do not use `Map` merely to avoid declaring data types.

## 3. Handling root arrays

A root array begins with a square bracket `[`. Each element in the array can be an object, a nested array, or a scalar. Elements preserve their order in the JSON.

Example:

```json
[
  {"id": 101, "name": "Keyboard"},
  {"id": 102, "name": "Mouse"},
  {"id": 103, "name": "Monitor"}
]
```

### 3.1. Reading an array into a Java array

If you want a fixed-size Java array after reading, pass the array type:

```java
ProductDto[] products = mapper.readValue(
    json,
    ProductDto[].class
);
```

Jackson creates a Java array with each element mapped to `ProductDto`. You can access elements by index:

```java
ProductDto first = products[0];
int count = products.length;
```

Array types are useful when an API or library requires a Java array. In business applications, collections like `List` are typically more convenient when adding, removing, or passing data between layers.

### 3.2. Reading an array into a List with generic type

The standard approach is `TypeReference`:

```java
List<ProductDto> products = mapper.readValue(
    json,
    new TypeReference<List<ProductDto>>() {}
);
```

You should not write:

```java
List<ProductDto> products = mapper.readValue(json, List.class);
```

`List.class` expresses only the raw `List` type, without preserving the generic `ProductDto` information. Jackson is not given the full element type and may create untyped Maps/values instead of the desired DTOs.

Another approach is constructing a `JavaType`:

```java
JavaType productListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, ProductDto.class);

List<ProductDto> products = mapper.readValue(json, productListType);
```

`TypeReference` is convenient for a generic type declared inline. `JavaType` is useful when constructing types dynamically from different classes or generic types.

### 3.3. Empty arrays and null elements

An empty array is a valid value:

```json
[]
```

Reading it as a `List` produces an empty collection; reading it as an array produces a zero-length array. It differs from a JSON root `null` and from empty input with no content.

An array can also contain null elements:

```json
[
  {"id": 101, "name": "Keyboard"},
  null,
  {"id": 103, "name": "Monitor"}
]
```

If the element type is a reference DTO, the corresponding element can be Java `null`. Therefore, when iterating over the collection, determine whether the contract permits null elements and check before accessing properties.

### 3.4. Writing an array or List to JSON

Jackson writes Java arrays and collections as JSON arrays:

```java
List<ProductDto> products = List.of(
    new ProductDto(101L, "Keyboard", new BigDecimal("1250000.00"), true),
    new ProductDto(102L, "Mouse", new BigDecimal("350000.00"), true)
);

String json = mapper.writeValueAsString(products);
```

The output looks like:

```json
[
  {
    "id": 101,
    "name": "Keyboard",
    "price": 1250000.00,
    "available": true
  },
  {
    "id": 102,
    "name": "Mouse",
    "price": 350000.00,
    "available": true
  }
]
```

If readable formatting is desired, create a writer with pretty printing enabled:

```java
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();
String formattedJson = prettyWriter.writeValueAsString(products);
```

Pretty printing only changes whitespace and line breaks. It does not alter the root type or data meaning.

## 4. Handling scalar values at the root level

A scalar is a single value, not an object or array. JSON has four main scalar groups: string, number, boolean, and null.

### 4.1. Root String

A JSON string must be enclosed in double quotes:

```json
"Jackson"
```

Reading with type `String`:

```java
String libraryName = mapper.readValue(
    "\"Jackson\"",
    String.class
);
```

Writing a Java `String` with Jackson:

```java
String json = mapper.writeValueAsString("Jackson");
```

The resulting JSON value is:

```json
"Jackson"
```

Key point to remember: `writeValueAsString("Jackson")` returns a Java string containing JSON text with double quotes. It does not return the raw content `Jackson`. Jackson is responsible for escaping special characters and producing a valid JSON string.

For instance, a Java `String` containing double quotes or newline characters will be escaped by Jackson according to JSON rules. Do not manually concatenate double quotes or replace characters to build JSON, as it easily creates malformed syntax.

### 4.2. Root Number

A JSON number can be an integer or a decimal number:

```json
42
```

```json
12.50
```

Choose the Java type according to the value range:

| JSON number | Common Java types | Notes |
| --- | --- | --- |
| Small integer | `Integer` / `int` | Check 32-bit limits |
| Large integer | `Long` / `long` | Check 64-bit limits |
| Very large integer | `BigInteger` | Not bounded by 64-bit limits |
| Decimal needing precision | `BigDecimal` | Suitable for money and exact decimal data |
| Approximate number for scientific math | `Double` / `double` | Uses binary floating-point representation |

Example reading an integer:

```java
Integer quantity = mapper.readValue("42", Integer.class);
```

Example reading an exact decimal number:

```java
BigDecimal amount = mapper.readValue("12.50", BigDecimal.class);
```

When working with money or values requiring exact fractional precision, use `BigDecimal`. Avoid reading through `double` and then converting to `BigDecimal`, because binary rounding error may already have occurred before conversion.

Jackson can convert numbers between types in some cases, yet conversion can lose precision or overflow representation limits. Choose the target type explicitly and test boundary values, negative numbers, very large numbers, and numbers with many decimal digits.

### 4.3. Root Boolean

JSON booleans have only two values:

```json
true
```

```json
false
```

Reading:

```java
Boolean enabled = mapper.readValue("true", Boolean.class);
```

Writing:

```java
String json = mapper.writeValueAsString(Boolean.TRUE);
```

The result is the JSON literal `true`, without double quotes. If you write the Java string `"true"`, the result is the JSON string `"true"`; these two values have different types and should not be confused.

### 4.4. Null at the root level

The JSON literal `null` represents the absence of a value:

```json
null
```

When reading into reference types:

```java
ProductDto product = mapper.readValue("null", ProductDto.class);
Integer quantity = mapper.readValue("null", Integer.class);
```

The results for reference-typed variables are Java `null`. When writing Java null:

```java
String json = mapper.writeValueAsString(null);
```

Jackson writes the JSON literal `null`.

Distinguish three situations:

| Situation | Meaning |
| --- | --- |
| JSON root is `null` | The document has a valid JSON value, and that value is null |
| JSON object has property `"name": null` | An object exists and its `name` property has value null |
| Empty or whitespace-only input | There is no JSON value to read; this is not the literal null |

When reading into primitive types like `int` or `boolean`, Java has no representation for null. Jackson has features controlling null handling for primitives; depending on configuration, the value may be treated as a default value or rejected. For input data that must distinguish null explicitly, use wrappers like `Integer` or `Boolean` and specify the behavior in the contract.

## 5. Choosing the target type matching the JSON root

Jackson does not automatically turn every JSON shape into every Java type. The target type must reflect the root structure.

| JSON root | Suitable target type | API example |
| --- | --- | --- |
| Object | DTO/record | `readValue(json, ProductDto.class)` |
| Object | Map | `readValue(json, new TypeReference<Map<String, Object>>() {})` |
| Array | Java array | `readValue(json, ProductDto[].class)` |
| Array | Generic List | `readValue(json, new TypeReference<List<ProductDto>>() {})` |
| String | String | `readValue(json, String.class)` |
| Number | Integer, Long, BigDecimal... | `readValue(json, BigDecimal.class)` |
| Boolean | Boolean | `readValue(json, Boolean.class)` |
| Any JSON root | JsonNode | `readTree(json)` |

Example of a mismatch:

```java
// JSON starts with '[' yet the target type is an object.
ProductDto product = mapper.readValue(arrayJson, ProductDto.class);
```

Jackson typically reports an error such as `MismatchedInputException` because the root token is `START_ARRAY` whereas the deserializer for `ProductDto` expects an object.

Similarly, you cannot read the JSON string `"hello"` into a DTO simply because the DTO has a property named `value`. If the contract requires an object, the JSON must have the shape `{"value":"hello"}`, or the application must use an appropriate scalar type.

Do not resolve mismatches by disabling features wholesale or catching exceptions to return an empty object. Re-verify the actual JSON shape, the target type, and the API contract.

## 6. Using JsonNode when the root shape is unknown

When input may be an object, array, or scalar and the program needs to decide how to process it after reading, the tree model is a suitable choice.

```java
JsonNode root = mapper.readTree(json);

if (root == null) {
    throw new IllegalArgumentException("JSON input is empty");
}

if (root.isObject()) {
    // Handle root object.
} else if (root.isArray()) {
    // Handle root array.
} else if (root.isTextual()) {
    // Handle root string.
} else if (root.isNumber()) {
    // Handle root number.
} else if (root.isBoolean()) {
    // Handle root boolean.
} else if (root.isNull()) {
    // Handle JSON null.
}
```

`readTree` returns a node tree. For a JSON object, root is typically an `ObjectNode`; for an array, `ArrayNode`; for string, number, boolean, and null, the corresponding value nodes.

You can check the exact node type with methods such as:

- `isObject()`
- `isArray()`
- `isTextual()`
- `isNumber()`
- `isBoolean()`
- `isNull()`
- `isMissingNode()`

`MissingNode` differs from `NullNode`. A missing node indicates a path that does not exist in the tree; `NullNode` represents a null value present in the JSON.

### 6.1. Reading properties when root is an object

After confirming root is an object, you can retrieve properties:

```java
JsonNode idNode = root.path("id");

if (idNode.isMissingNode()) {
    throw new IllegalArgumentException("Missing id");
}

if (idNode.isNull()) {
    throw new IllegalArgumentException("id must not be null");
}

long id = idNode.asLong();
```

`path` is safer than `get` when a property does not exist because it returns `MissingNode` instead of Java null. However, conversion methods like `asLong()` can use default values when the node is unsuitable. If strict control is needed, check `isIntegralNumber()` or the node type before converting.

### 6.2. Iterating over a root array

When root is an array:

```java
for (JsonNode item : root) {
    if (item == null || item.isNull()) {
        continue;
    }

    if (!item.isObject()) {
        throw new IllegalArgumentException(
            "Each array item must be an object"
        );
    }

    long id = item.path("id").asLong();
}
```

The tree model allows inspecting each element before converting to a DTO. If the structure is already known and stable, deserializing directly into `List<ProductDto>` is usually more concise.

### 6.3. Converting a node to a DTO

After confirming the node has the proper object shape:

```java
ProductDto product = mapper.treeToValue(root, ProductDto.class);
```

You can use `convertValue` when converting between Java values in memory:

```java
ProductDto product = mapper.convertValue(sourceMap, ProductDto.class);
```

`treeToValue` clearly expresses converting from a JSON tree to a Java type. `convertValue` uses the databind mechanism to convert between value representations without manually serializing to a JSON string and reading it back.

## 7. Working with Object type and untyped data

You can read JSON into `Object.class`:

```java
Object value = mapper.readValue(json, Object.class);
```

Jackson uses untyped mapping to construct generic Java values. Typically:

- JSON object becomes `Map`.
- JSON array becomes `List`.
- JSON string becomes `String`.
- JSON boolean becomes `Boolean`.
- JSON number becomes a numeric type matching configuration and value.
- JSON null becomes Java `null`.

This approach is convenient when data varies, yet the program no longer knows the exact type of each element. Use `instanceof` or type checks before casting.

If you need to traverse dynamic JSON data, `JsonNode` usually expresses intent more clearly than `Object` because nodes provide built-in methods to check object, array, number, string, boolean, and null.

If the structure is stable, DTOs/records and concrete generic types remain the preferred choice to leverage compiler and IDE type checking.

## 8. Root wrapping: an object with an outer wrapper name

Some JSON contracts require the root object to be wrapped inside a property with a fixed name. Example:

```json
{
  "product": {
    "id": 101,
    "name": "Keyboard"
  }
}
```

This is a root object having a `product` property containing the DTO object. It differs from an unwrapped JSON object:

```json
{
  "id": 101,
  "name": "Keyboard"
}
```

Jackson supports root wrapping via `@JsonRootName`, `SerializationFeature.WRAP_ROOT_VALUE`, and `DeserializationFeature.UNWRAP_ROOT_VALUE`.

Example:

```java
@JsonRootName("product")
public record ProductDto(long id, String name) {}

ObjectMapper mapper = new ObjectMapper()
    .enable(SerializationFeature.WRAP_ROOT_VALUE)
    .enable(DeserializationFeature.UNWRAP_ROOT_VALUE);
```

When serializing, Jackson wraps the object under the root name:

```json
{
  "product": {
    "id": 101,
    "name": "Keyboard"
  }
}
```

When deserializing with unwrap enabled, Jackson expects a wrapper matching the root name. If the wrapper is missing or has a different name, the operation may fail.

Do not enable root wrapping merely to make JSON look more structured. Use it when an external contract genuinely requires that wrapper. For new APIs, a request/response DTO with explicit properties is usually easier to evolve than enabling global root wrapping.

## 9. A single JSON document vs. a sequence of multiple JSON values

A standard JSON document has exactly one root value. The following example is a valid JSON document:

```json
{"id": 1}
```

Whereas the following content is two consecutive JSON values, not a single object or array:

```text
{"id": 1}
{"id": 2}
```

If you want to represent two objects in a single JSON document, use an array:

```json
[
  {"id": 1},
  {"id": 2}
]
```

For a data stream with multiple consecutive JSON values, use an appropriate sequence/streaming reading API instead of assuming a single `readValue` call will read everything like an array.

Example using `MappingIterator`:

```java
ObjectReader reader = mapper.readerFor(ProductDto.class);

try (MappingIterator<ProductDto> products =
         reader.readValues(inputStream)) {

    while (products.hasNextValue()) {
        ProductDto product = products.nextValue();
        // Process each object.
    }
}
```

This approach suits streams of multiple independent JSON objects. With NDJSON/JSON Lines format, each line typically contains a separate JSON document. Check the source's framing convention, encoding, and malformed-line handling.

If the contract requires strictly one root value, you can enable:

```java
mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
```

This feature rejects content that still has tokens after the parsed root value, preventing accidental acceptance of a string with multiple root values in a context expecting only one document.

## 10. Choosing JSON shape for an API

Choosing an object, array, or scalar at the root level is a data contract decision, not merely a Jackson implementation detail.

| Shape | When suitable | Points to consider |
| --- | --- | --- |
| Object | Request/response with multiple fields or potential to evolve | Easy to add metadata, version, status, and optional fields |
| Array | Endpoint returning a pure list of elements | No direct place for pagination metadata without changing structure |
| Scalar | Endpoint returning just one simple value with a very stable contract | Hard to extend with metadata while keeping the same shape |
| Object containing array | Lists needing metadata such as total, page, next cursor | Adds one DTO class, yet contract is clear and extensible |

Example simple list response:

```json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Binh"}
]
```

If pagination info is needed, an outer wrapper object is usually more appropriate:

```json
{
  "items": [
    {"id": 1, "name": "An"},
    {"id": 2, "name": "Binh"}
  ],
  "page": 0,
  "size": 20,
  "totalElements": 135
}
```

Choosing the root shape directly affects clients. Changing from a root array to an object with an `items` property is a contract-breaking change, so versioning or a compatibility plan is needed if the API is already in use.

### 10.1. Notes when returning data via Spring MVC

When calling Jackson directly, `writeValueAsString("ok")` produces the JSON string `"ok"`. However, in Spring MVC, a controller method returning a Java `String` may be handled by `StringHttpMessageConverter` and sent as plain text, depending on converter configuration and content negotiation.

Therefore, do not assume every return value from `@RestController` necessarily passes through Jackson. If an API needs to return a JSON scalar, verify the chosen converter, `Content-Type`, and actual body via integration tests. You can return a JSON node type such as `TextNode` to explicitly represent a JSON string, or use a DTO/object if the contract may expand.

For DTOs and collections, Spring Boot typically uses the Jackson message converter when appropriately configured. Even so, HTTP testing remains the accurate way to confirm the response shape clients receive.

## 11. Common errors when reading objects, arrays, and scalars

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Expected DTO but received `START_ARRAY` | JSON root is an array | Change target type to array/List or verify the API sent the wrong shape |
| Expected List but received `START_OBJECT` | JSON root is an object | Use DTO/Map or inspect wrapper/contract |
| Expected String but JSON starts with `START_OBJECT` | Root is an object, not a JSON string | Use DTO/JsonNode or fix payload per contract |
| Cannot read List with DTO elements | Used raw `List.class` and lost generic type | Use `TypeReference<List<T>>` or `JavaType` |
| JSON null produces Java null | Normal mapping for reference types | Check for null before accessing properties |
| JSON array has null element | Payload permits null at individual elements | Decide whether null elements are accepted |
| Number overflow or precision loss | Unsuitable target Java type | Use `Long`, `BigInteger`, or `BigDecimal` per value range |
| String with double quotes breaks JSON | Manual JSON string concatenation or wrong escaping | Let Jackson serialize the `String` |
| Data after root is still accepted | Trailing tokens not checked | Consider `FAIL_ON_TRAILING_TOKENS` |
| Controller returns String but body lacks quotes | Spring selected plain text converter | Check converter and `Content-Type` via integration test |

### 11.1. Distinguishing syntax errors from shape errors

Two error types must be handled differently:

- **Syntax error**: JSON is missing a brace, comma, or has invalid escaping. The parser cannot produce valid tokens.
- **Shape/type error**: JSON is valid, yet the root or a property does not match the target Java type. For example, the JSON root is an array while code expects a DTO.

When encountering a mapping error, read the actual token and expected token details in the exception. That usually reveals immediately whether the program confused an object, array, or scalar.

### 11.2. Do not turn every root into String to bypass mapping

A common anti-pattern is reading every payload into a `String` and then manually slicing strings or parsing by hand. This loses Jackson's benefits and easily causes bugs with escaping, Unicode, decimal numbers, or nested data.

If the structure is known, bind to the corresponding DTO/array/List/scalar. If the structure is unknown, read into `JsonNode` and inspect the root shape. If large streams must be processed, use the streaming API.

## 12. Testing each root form

A test suite should verify both root shape and boundary values. For example, with a simple DTO:

```java
public record ProductDto(long id, String name) {}
```

### 12.1. Testing object root

```java
@Test
void readsObjectRoot() throws Exception {
    String json = """
        {"id": 1, "name": "Keyboard"}
        """;

    ProductDto product = mapper.readValue(json, ProductDto.class);

    assertEquals(1L, product.id());
    assertEquals("Keyboard", product.name());
}
```

### 12.2. Testing array root

```java
@Test
void readsArrayRoot() throws Exception {
    String json = """
        [
          {"id": 1, "name": "Keyboard"},
          {"id": 2, "name": "Mouse"}
        ]
        """;

    List<ProductDto> products = mapper.readValue(
        json,
        new TypeReference<List<ProductDto>>() {}
    );

    assertEquals(2, products.size());
    assertEquals("Mouse", products.get(1).name());
}
```

### 12.3. Testing scalar root

```java
@Test
void readsScalarRoots() throws Exception {
    String text = mapper.readValue("\"Jackson\"", String.class);
    Integer number = mapper.readValue("42", Integer.class);
    Boolean flag = mapper.readValue("true", Boolean.class);

    assertEquals("Jackson", text);
    assertEquals(42, number);
    assertTrue(flag);
}
```

### 12.4. Testing JSON null and empty input

```java
@Test
void readsJsonNullAsNullReference() throws Exception {
    ProductDto product = mapper.readValue("null", ProductDto.class);

    assertNull(product);
}
```

For empty input, determine the desired application behavior and test it separately. Do not conflate empty input with the JSON literal `null` because they carry different meanings in the protocol.

Beyond individual tests, include round-trip tests for each shape: Java object → JSON object → DTO, Java List → JSON array → List, Java scalar → JSON scalar → corresponding Java type.

## 13. Comprehensive practice exercise

Build a program that reads three types of JSON documents:

1. A root object describing a product.
2. A root array describing a list of products.
3. A root scalar containing a status code or a numeric value.

Perform step by step:

- Create a DTO/record for the product object.
- Read the root object with `readValue` and write it back with `writeValueAsString`.
- Read the root array into `ProductDto[]` and `List<ProductDto>`.
- Read root string, number, boolean, and null into corresponding Java types.
- Try reading a root array with a DTO type to observe the shape error.
- Use `readTree` to inspect the root shape before choosing how to handle it.
- Test an empty array and an array with a null element.
- Test decimal numbers with `BigDecimal`.
- Enable `FAIL_ON_TRAILING_TOKENS` and test input with two consecutive root values.
- If building a Spring Boot API, inspect body and `Content-Type` when a controller returns a DTO, `List`, and `String`.

The exercise is complete when you can look at JSON and select the right target Java type, explain why mapping succeeds or fails, and control the data contract at the root level.

## 14. Key principles to remember

- A JSON document has one root value; that value can be an object, array, string, number, boolean, or null.
- A root object typically maps to a DTO/record or `Map`.
- A root array typically maps to a Java array or a collection with explicit generic type.
- A root scalar maps to a simple Java type; a JSON string still requires double quotes in the payload.
- JSON `null` is a valid value and differs from empty input.
- Use `TypeReference` or `JavaType` to preserve generic types of collections.
- Use `JsonNode` when dynamic root shape inspection is needed; use streaming when processing sequences or large data.
- Root wrapping is contract-dependent, not the default structure for every object.
- Test proper root types, null, empty arrays, null elements, boundary numbers, and trailing tokens.
- With Spring MVC, verify the actual message converter when returning a scalar `String`.

When reading and writing JSON, identify the root shape first, select the matching target Java type, and test with payloads representative of the actual contract.
