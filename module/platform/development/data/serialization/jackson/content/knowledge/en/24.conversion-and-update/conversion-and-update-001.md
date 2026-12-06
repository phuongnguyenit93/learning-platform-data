# Converting Between POJO, Map, and JSON Tree with convertValue

In a Java application, the same data may need to appear in several forms: a strongly typed DTO, a flexible `Map<String, Object>`, or a JSON tree for accessing and modifying fields by name. Jackson Databind provides `ObjectMapper.convertValue()` to convert directly between these representations in memory.

`convertValue()` is useful when you need to convert a POJO to a Map, turn a Map into a DTO, convert a DTO to a `JsonNode`, or map a JSON tree structure to a generic Java type. The method uses the mapper's serialization/deserialization machinery with an intermediate token representation, without needing to produce a JSON string and parse it back.

However, this is still a conversion governed by Jackson's data binding rules. The result depends on serializers, deserializers, annotations, modules, naming strategies, the target type, and the mapper configuration. `convertValue()` is not a Java cast, not business validation, and not a general-purpose deep copy for every object.

## 1. What does convertValue() do?

`ObjectMapper.convertValue()` takes a source object and converts it into a specified target type. Commonly used overloads:

```java
<T> T convertValue(Object fromValue, Class<T> toValueType)
<T> T convertValue(Object fromValue, TypeReference<T> toValueTypeRef)
<T> T convertValue(Object fromValue, JavaType toValueType)
```

Example converting `User` to a Map:

```java
Map<String, Object> values = mapper.convertValue(
    user,
    new TypeReference<Map<String, Object>>() {}
);
```

Or converting a Map to a POJO:

```java
User user = mapper.convertValue(values, User.class);
```

Conceptually, Jackson serializes the source object into tokens and then deserializes those tokens according to the target type. Jackson uses an intermediate in-memory structure (typically `TokenBuffer`) instead of writing the entire JSON to a `String` and reading it back. Therefore, this conversion is suitable for in-memory operations.

### 1.1. convertValue() is not a cast

A Java cast only changes how the compiler views a reference and does not convert the object structure:

```java
Object source = user;
User sameReference = (User) source;
```

`convertValue()` performs data binding. For example, a Map with keys `id` and `name` can be mapped to a new `User`:

```java
Map<String, Object> source = Map.of(
    "id", 25,
    "name", "An"
);

User user = mapper.convertValue(source, User.class);
```

The Map does not become a `User` via casting; Jackson reads the entries and assigns them according to the deserialization configuration of `User`.

### 1.2. No need to create an intermediate JSON String

There is no need to write:

```java
String json = mapper.writeValueAsString(user);
Map<String, Object> values = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);
```

When you only need to switch representations in memory, you can write:

```java
Map<String, Object> values = mapper.convertValue(
    user,
    new TypeReference<Map<String, Object>>() {}
);
```

The second approach avoids creating and parsing an explicit JSON string. It still goes through Jackson's serializers and deserializers, so the relevant data binding rules still apply.

## 2. Converting a POJO to a Map

An application might need to turn a DTO into a Map to build a dynamic payload, log audit metadata, pass data into a template, or work with an internal API that accepts key/value pairs.

Suppose we have the DTO:

```java
public class User {
    private long id;
    private String name;
    private String email;

    public User() {
    }

    public User(long id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

Converting to a Map:

```java
User user = new User(25L, "An", "an@example.com");

Map<String, Object> map = mapper.convertValue(
    user,
    new TypeReference<Map<String, Object>>() {}
);
```

The resulting Map has entries corresponding to the properties serialized by Jackson, for example:

```java
{
    "id" -> 25,
    "name" -> "An",
    "email" -> "an@example.com"
}
```

Entry order depends on the serializer configuration and the target Map type. If a stable order is needed, specify a concrete target type such as `LinkedHashMap`:

```java
LinkedHashMap<String, Object> map = mapper.convertValue(
    user,
    new TypeReference<LinkedHashMap<String, Object>>() {}
);
```

You should not rely on Map ordering if the business contract does not require it. In data terms, a JSON object is typically treated as an unordered set of name/value pairs, not an ordered list.

### 2.1. Serialization annotations affect the resulting Map

Because the first step of `convertValue()` uses the source object's serializer, annotations like `@JsonProperty`, `@JsonIgnore`, `@JsonInclude`, and naming strategies can affect the keys/values in the Map.

For example:

```java
public class Account {
    @JsonProperty("account_id")
    private long id;

    private String owner;

    @JsonIgnore
    private String internalSecret;
}
```

When converting `Account` to `Map<String, Object>`, the keys may be `account_id` and `owner`; `internalSecret` is omitted due to `@JsonIgnore`. This is a Map of the representation that Jackson serializes, not necessarily a copy of every Java field.

### 2.2. Nested POJOs become nested Maps

If a DTO contains child objects:

```java
public class Order {
    private long id;
    private Customer customer;
    private List<OrderLine> lines;

    // Getters and setters
}
```

Converting to a general Map type:

```java
Map<String, Object> orderMap = mapper.convertValue(
    order,
    new TypeReference<Map<String, Object>>() {}
);
```

Child objects and collections are also serialized according to their serializers. The resulting Map may contain nested Maps, Lists, and scalars:

```text
Map
 ├── "id"       -> Number
 ├── "customer" -> Map<String, Object>
 └── "lines"    -> List<Map<String, Object>>
```

If you want a specific Map type at every level, you can use nested `JavaType` definitions; if you only need flexible data access, `Map<String, Object>` is usually sufficient.

## 3. Converting a Map to a POJO

A data source such as a cache, configuration, message, or dynamic processing result may be represented as a Map. `convertValue()` helps map a Map to a DTO:

```java
Map<String, Object> source = new HashMap<>();
source.put("id", 25);
source.put("name", "An");
source.put("email", "an@example.com");

User user = mapper.convertValue(source, User.class);
```

Jackson uses `User`'s property metadata and object instantiation mechanism to assign values. The DTO can use a default constructor and setters, appropriate field visibility, or a creator marked with `@JsonCreator`/`@JsonProperty`.

### 3.1. Key names must match JSON properties

If the DTO declares a JSON name different from the Java name:

```java
public class Account {
    @JsonProperty("account_id")
    private long id;
}
```

The source Map needs to use the key `account_id`:

```java
Map<String, Object> source = Map.of("account_id", 25);
Account account = mapper.convertValue(source, Account.class);
```

If the Map uses the key `id` while the DTO only accepts `account_id`, Jackson may treat `id` as an unknown property or ignore it depending on configuration. Do not assume Java field names are always the input keys.

### 3.2. Naming strategies also affect mapping

With a mapper using snake case:

```java
ObjectMapper mapper = new ObjectMapper()
    .setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
```

The Java property `firstName` can be populated from the key `first_name`. The Map must follow the mapper's naming strategy.

This can be useful when converting a Map created from snake_case JSON into a camelCase POJO. However, if the Map was built by another source with its own naming convention, you should normalize the keys or use `@JsonProperty` appropriately.

### 3.3. Unknown properties and missing fields

If the Map contains keys not present in the DTO, the outcome depends on `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` and mechanisms like `@JsonAnySetter`.

If the DTO has properties missing from the Map, Jackson applies the default behavior of object creation: field initializers, primitive defaults, or creator logic. `convertValue()` does not infer business defaults for missing fields on its own.

For example, if `age` is absent from the Map, do not assume it will automatically receive a value such as 18. If a business default is required, set an explicit initial value, use creator/default logic, or handle it after conversion.

## 4. Converting POJOs and Maps to JsonNode

`JsonNode` is Jackson's tree model API. It represents JSON as a tree of nodes that can be traversed and accessed by field/index.

You can convert a POJO to a `JsonNode` using `convertValue()`:

```java
JsonNode node = mapper.convertValue(user, JsonNode.class);
```

Or use the more specialized API:

```java
JsonNode node = mapper.valueToTree(user);
```

`valueToTree()` clearly expresses the intent to convert a Java value into a JSON tree. Both rely on the mapper's serialization semantics; if the goal is the tree model, `valueToTree()` is usually more readable.

Similarly, a Map can be converted to a tree:

```java
JsonNode node = mapper.valueToTree(orderMap);
```

Example accessing nodes:

```java
long id = node.path("id").asLong();
String name = node.path("name").asText();
```

`path()` returns `MissingNode` when the field is absent, helping avoid `NullPointerException`. However, `asText()` or `asLong()` can return default values when the node does not have the expected type; if strict checking is needed, use `has()`, `isTextual()`, `isNumber()`, and check for null/missing nodes.

### 4.1. Modifying a JsonNode

If you need to modify the structure before converting to a DTO, use mutable nodes like `ObjectNode` and `ArrayNode`:

```java
ObjectNode objectNode = (ObjectNode) mapper.valueToTree(user);
objectNode.put("source", "import");
objectNode.remove("email");

User updated = mapper.treeToValue(objectNode, User.class);
```

`treeToValue()` converts a JSON tree to a Java type. It is more fitting than `convertValue()` when the source is already a `JsonNode`, because the method name directly expresses tree-to-POJO conversion.

Do not cast an arbitrary `JsonNode` to `ObjectNode` without confirming the node is an object:

```java
if (!node.isObject()) {
    throw new IllegalArgumentException("Expected a JSON object");
}
ObjectNode objectNode = (ObjectNode) node;
```

## 5. Converting JsonNode to a POJO or Map

When receiving a JSON tree and wanting to map it to a DTO:

```java
User user = mapper.treeToValue(node, User.class);
```

Or:

```java
User user = mapper.convertValue(node, User.class);
```

`treeToValue()` is usually the clearest API for tree-to-value conversion. `convertValue()` is useful when code already uses a unified conversion pipeline across multiple source object types.

Converting a tree to a Map:

```java
Map<String, Object> values = mapper.convertValue(
    node,
    new TypeReference<Map<String, Object>>() {}
);
```

For a root array, the target type must be an appropriate collection or array:

```java
List<User> users = mapper.convertValue(
    node,
    new TypeReference<List<User>>() {}
);
```

If the root node is an object while the target type is `List<User>`, Jackson cannot automatically turn an object into a list unless a custom coercion or deserializer allows it. The root structure type needs to match the target type.

## 6. Using TypeReference for generic types

Java erases most generic information at runtime. You cannot write `List<User>.class`; `List.class` only represents a raw collection and does not specify that elements are `User`.

When the target type has generics, use `TypeReference<T>`:

```java
List<User> users = mapper.convertValue(
    source,
    new TypeReference<List<User>>() {}
);
```

Example converting a POJO with a list into a Map with a nested list:

```java
Map<String, List<User>> groupedUsers = mapper.convertValue(
    source,
    new TypeReference<Map<String, List<User>>>() {}
);
```

`TypeReference` retains generic metadata via an anonymous subclass. It is convenient when the type is statically known at the call site.

### 6.1. Using JavaType when the type is constructed at runtime

If the element type is only known at runtime, you can use `TypeFactory`:

```java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType userType = typeFactory.constructType(User.class);
JavaType userListType = typeFactory.constructCollectionType(
    List.class,
    userType
);

List<User> users = mapper.convertValue(source, userListType);
```

For nested maps:

```java
JavaType userListType = typeFactory.constructCollectionType(List.class, User.class);

JavaType groupedType = typeFactory.constructMapType(
    Map.class,
    String.class,
    userListType
);

Map<String, List<User>> grouped = mapper.convertValue(source, groupedType);
```

`JavaType` is useful when generic types are composed from different classes or type descriptors at runtime. You should obtain `TypeFactory` from the exact mapper used for the conversion.

### 6.2. Avoid raw List.class when typed elements are needed

The following does not preserve element type information:

```java
List values = mapper.convertValue(source, List.class);
```

Nested objects may become `Map` or general types instead of `User`. If you need `List<User>`, use `TypeReference<List<User>>` or `JavaType`.

## 7. Converting between container types

`convertValue()` can convert between compatible container types when their serializers/deserializers support it.

### 7.1. List of POJOs to List of Maps

```java
List<Map<String, Object>> rows = mapper.convertValue(
    users,
    new TypeReference<List<Map<String, Object>>>() {}
);
```

Each `User` is serialized into an object representation, then deserialized into a Map. The result is a list of Maps usable for report export or dynamic data processing.

### 7.2. Map to List of DTOs

If the source Map contains a `users` key whose value is a list of maps:

```java
Map<String, Object> payload = Map.of(
    "users", List.of(
        Map.of("id", 1, "name", "An"),
        Map.of("id", 2, "name", "Binh")
    )
);

ApiResponse<List<User>> response = mapper.convertValue(
    payload,
    new TypeReference<ApiResponse<List<User>>>() {}
);
```

Jackson handles the `ApiResponse` wrapper, the collection, and each `User` according to the target generic type.

### 7.3. Map keys and key types

JSON objects use string field names. If a source Map has non-String keys, the Map serializer needs to convert keys to JSON property names via a key serializer. When converting to a target Map with custom Java keys, an appropriate key deserializer is needed.

For example:

```java
Map<String, Object> jsonLike = mapper.convertValue(
    sourceMap,
    new TypeReference<Map<String, Object>>() {}
);
```

This is the natural target type for a JSON object representation. If using `Map<Integer, User>` or `Map<CustomKey, User>`, you must ensure how Jackson converts JSON key names to the Java key type and register a key deserializer when needed.

## 8. How do convertValue, valueToTree, and treeToValue differ?

These three APIs address related tasks but express different intents:

| API | Source | Target | When to use |
|---|---|---|---|
| `convertValue(source, Target.class)` | Java object or serializable structure | Any supported Java type | General conversion between POJO, Map, collection, and tree |
| `valueToTree(source)` | Java object | `JsonNode` | Want to create a JSON tree for inspection/editing |
| `treeToValue(node, Target.class)` | `JsonNode` | Java type | Want to map an existing tree to a DTO |

Example tree pipeline:

```java
JsonNode tree = mapper.valueToTree(source);
ObjectNode object = (ObjectNode) tree;
object.put("status", "READY");
Target result = mapper.treeToValue(object, Target.class);
```

Example direct conversion pipeline:

```java
Target result = mapper.convertValue(source, Target.class);
```

If you do not need to modify or query the tree, direct conversion is usually more concise. If you need node-by-node manipulation, the tree model makes the intent clear.

## 9. convertValue is not a general-purpose deep clone

A pattern sometimes seen is:

```java
User copy = mapper.convertValue(original, User.class);
```

The result may be a new object of the same type, but it should not be treated as a deep clone mechanism that guarantees every field is copied.

Reasons:

- `@JsonIgnore`, `@JsonInclude`, and visibility may prevent some properties from passing through the representation.
- Custom serializers may transform an object into a form that does not retain all original information.
- Deserializers may normalize or ignore fields.
- Transient, read-only, write-only, or fields unrecognized by Jackson may not be copied.
- Child objects may be converted according to the target type and not preserve the original identity/reference graph.
- Reference cycles may not be supported without proper handling configuration.

If you need to clone domain objects with controlled invariants, identity, and reference relationships, use a copy constructor, factory, or dedicated mapper. Use `convertValue()` when you want to convert representations according to Jackson's JSON contract.

## 10. Conversion does not mean merge or update

`convertValue()` creates a value of the target type from the source. It does not automatically update an existing object using a field-by-field merge.

For example:

```java
User updated = mapper.convertValue(patchMap, User.class);
```

The snippet above creates a `User` from the Map. It does not preserve existing properties of another `User` if the Map does not contain them.

If you need to read data into an existing object, Jackson has dedicated APIs like `readerForUpdating()`:

```java
User existing = loadUser();

ObjectReader updatingReader = mapper.readerForUpdating(existing);
updatingReader.readValue(jsonPatch);
```

Or `ObjectMapper.updateValue()` for certain merge cases:

```java
User updated = mapper.updateValue(existing, overrides);
```

Update APIs have their own semantics, including how nested properties and collections are handled. Do not assume they always perform a deep merge. If you need patch rules such as "missing field means keep unchanged, null field means clear", define an explicit update contract and test it separately.

## 11. Annotations and mapper configuration affect the result

`convertValue()` uses the mapper's serializers and deserializers. Therefore, the following settings can have an impact:

- `@JsonProperty`, `@JsonAlias`, `@JsonIgnore`, and visibility.
- `@JsonInclude` on the serialization side.
- `@JsonCreator`, `@JsonSetter`, and null handling on the deserialization side.
- Naming strategies such as snake case.
- Modules for Java Time, Optional, Kotlin, or other special types.
- Custom serializers, deserializers, key serializers, and key deserializers.
- Coercion config and `DeserializationFeature` settings.
- Polymorphic type handling such as `@JsonTypeInfo`.

For example, if a POJO has an `Instant` and the mapper has not registered `JavaTimeModule`, converting to a Map or tree may not produce the expected representation. Use the application's fully configured mapper.

### 11.1. Serializers and deserializers may be asymmetric

A custom serializer might output `Money` as a string:

```json
"125.50 USD"
```

While the deserializer only accepts an object:

```json
{
  "amount": 125.50,
  "currency": "USD"
}
```

When `convertValue()` goes through the representation produced by the serializer and then uses the target type's deserializer, the conversion can fail or produce unexpected results. Ensure the source output representation is compatible with the target type and configured serializers/deserializers.

### 11.2. Naming strategies and Map keys

When converting a POJO to a Map, key names reflect JSON property names after applying naming strategies/annotations. When converting a Map back to a POJO, Jackson uses the corresponding property recognition rules. If a Map was created from an external source, do not assume camelCase and snake_case keys are interchangeable.

## 12. Coercion, null, and missing values

`convertValue()` applies the target type's deserialization mechanics, including configured coercion and null handling. For example, a Map with the value `"25"` for an `Integer` property may be converted to a number or rejected depending on coercion config.

Distinguish between:

| Map/JSON-like Source | Meaning during conversion |
|---|---|
| Missing key | Property is not provided; keeps default/initial value according to object creation |
| Key with `null` value | Null value is processed according to null handling and target type |
| Key with `""` | Empty string; coercion/deserializer decides whether to accept it |
| Key with `0` or `false` | Concrete value, not equivalent to missing |
| Key with empty collection | Empty collection if target type supports it |

For primitive types like `int` or `boolean`, null cannot be stored. If you need to distinguish null from zero/false, use wrapper types `Integer`/`Boolean` in an intermediate DTO and then validate or convert to domain types.

## 13. Error handling with convertValue()

If the source cannot be serialized or the representation cannot be deserialized into the target type, `convertValue()` typically throws `IllegalArgumentException` with the underlying cause being a mapping/processing error.

For example:

```java
try {
    User user = mapper.convertValue(source, User.class);
} catch (IllegalArgumentException e) {
    throw new InvalidImportDataException("Cannot convert input to User", e);
}
```

Do not catch the exception and return an empty object without recording the error. Doing so can let invalid data continue moving through the system.

When investigating errors:

1. Check the actual source and its runtime type.
2. Check whether the target type has complete generic metadata.
3. Check property names, scalar types, and object/array structure.
4. Check custom serializers/deserializers and registered modules.
5. Inspect the cause of `IllegalArgumentException` to identify the failing property/path.
6. Create a small test with the same mapper to reproduce.

## 14. Known limitations

`convertValue()` is convenient, but it does not replace all serialization/deserialization operations:

- It is not guaranteed to be strictly identical to writing JSON text and reading it back. It is an in-memory token conversion mechanism; some root-level features, such as root wrapping/unwrapping, are not supported identically to the full JSON pipeline.
- It is not a streaming API for large sources. The source object and intermediate token representation still require memory resources.
- It does not preserve identity or object graphs like a general-purpose deep clone.
- It does not automatically validate business rules beyond checks performed by the deserializer.
- It does not automatically merge into an existing object; use update APIs or dedicated patch logic.
- It cannot restore information omitted or transformed by the serializer.

If you need to verify exact JSON output on the wire, use `writeValueAsString()`/`writeValue()` and test actual JSON. If you need token-level control or must process very large payloads, use `JsonParser`/`JsonGenerator` or `ObjectReader`/`MappingIterator` as appropriate.

## 15. Combined example: input Map to DTO, modify tree, then create response

A processing flow might receive a Map from an internal component, convert it to a DTO, add metadata to a JSON tree, and then produce the final response:

```java
Map<String, Object> input = new LinkedHashMap<>();
input.put("id", 25);
input.put("name", "An");
input.put("email", "an@example.com");

// 1. Map -> POJO
User user = mapper.convertValue(input, User.class);

// 2. POJO -> JSON tree
ObjectNode tree = mapper.valueToTree(user);

// 3. Modify JSON structure
tree.put("source", "internal-import");
tree.put("processed", true);

// 4. JSON tree -> response DTO
UserResponse response = mapper.treeToValue(tree, UserResponse.class);
```

Each step has its own purpose:

- `convertValue()` maps the Map structure to a Java type.
- `valueToTree()` creates a tree model for field-level manipulation.
- `ObjectNode` adds or removes nodes.
- `treeToValue()` maps the modified tree to the response type.

If tree modification is not needed, you can skip the tree steps and convert directly to the target type.

## 16. JUnit example testing conversions

```java
class ConvertValueTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void convertsMapToUser() {
        Map<String, Object> source = Map.of(
            "id", 25,
            "name", "An",
            "email", "an@example.com"
        );

        User user = mapper.convertValue(source, User.class);

        assertEquals(25L, user.getId());
        assertEquals("An", user.getName());
        assertEquals("an@example.com", user.getEmail());
    }

    @Test
    void convertsUserToMap() {
        User user = new User(25L, "An", "an@example.com");

        Map<String, Object> result = mapper.convertValue(
            user,
            new TypeReference<Map<String, Object>>() {}
        );

        assertEquals(25, ((Number) result.get("id")).longValue());
        assertEquals("An", result.get("name"));
    }

    @Test
    void convertsPojoToTreeAndBack() throws Exception {
        User original = new User(25L, "An", "an@example.com");

        JsonNode tree = mapper.valueToTree(original);
        User restored = mapper.treeToValue(tree, User.class);

        assertEquals(original.getId(), restored.getId());
        assertEquals(original.getName(), restored.getName());
    }

    @Test
    void preservesGenericElementType() {
        List<Map<String, Object>> source = List.of(
            Map.of("id", 1, "name", "An"),
            Map.of("id", 2, "name", "Binh")
        );

        List<User> users = mapper.convertValue(
            source,
            new TypeReference<List<User>>() {}
        );

        assertEquals(2, users.size());
        assertEquals("Binh", users.get(1).getName());
    }
}
```

The generic test is especially important: if `TypeReference<List<User>>` is replaced with `List.class`, the compiler cannot guarantee the returned elements are `User`.

## 17. API selection workflow

| Need | API to consider |
|---|---|
| POJO -> Map or Map -> POJO in memory | `convertValue()` |
| POJO -> `JsonNode` | `valueToTree()` |
| `JsonNode` -> POJO | `treeToValue()` |
| Edit JSON by field/index | `ObjectNode` / `ArrayNode` |
| Serialize to JSON text or stream | `writeValueAsString()` / `writeValue()` |
| Read JSON text/stream into object | `readValue()` |
| Stream many large records | `ObjectReader.readValues()` / `MappingIterator` |
| Update an existing object | `readerForUpdating()` or `updateValue()` with tested semantics |

When using `convertValue()`, follow these steps:

1. Identify the source representation: POJO, Map, collection, or `JsonNode`.
2. Identify the exact target type, especially for generic types.
3. Use the appropriate `Class`, `TypeReference`, or `JavaType`.
4. Use the mapper configured with the application's modules and settings.
5. Verify property names, null, empty, coercion, and custom serializers/deserializers.
6. Check mapping errors and do not swallow exceptions.
7. If tree modification is needed, use `valueToTree()`/`treeToValue()` for clear intent.
8. If merge, deep clone, validation, or streaming is needed, pick a specialized API/policy instead of expecting `convertValue()` to handle everything.

## Conclusion

`ObjectMapper.convertValue()` converts a Java value to a target type using Jackson's serialization/deserialization machinery and an intermediate in-memory token representation. It is very convenient for converting POJOs, Maps, collections, and `JsonNode`s without creating an intermediate JSON String. Use `TypeReference` or `JavaType` when the target type has generics; use `valueToTree()` and `treeToValue()` when explicitly working with a JSON tree. Remember that the output depends on mapper configuration, annotations, and custom serializers/deserializers; `convertValue()` is not a cast, deep clone, validation, streaming, or general-purpose merge.
