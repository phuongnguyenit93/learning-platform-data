# Building Dynamic Types for List, Map, and Wrapper Types

In Java, a variable can carry a generic type such as List<User>, Map<String, User>, or ApiResponse<List<User>>. When Jackson reads JSON, it needs to know not only the outer class type, but also the element type, key/value types, and inner generic parameters.

The problem lies in Java's type erasure: at runtime, generic information is often no longer fully present if only a Class<?> is passed. Thus, if you call readValue with List.class, Jackson knows the result is a List, but it does not know whether each element should be User, Order, or another type.

Jackson provides two main ways to preserve and build generic type information:

- **TypeReference<T>:** directly declares a concrete generic type using an anonymous subclass.
- **JavaType and TypeFactory:** dynamically constructs types from existing Class or JavaType instances, suitable when the target type is only known at runtime.

Once you understand these two approaches, you can accurately handle List, Map, nested types, and generic wrappers without manually casting from Map or LinkedHashMap.

## 1. Why Is Class<?> Not Enough for Generic Types?

Java does not allow taking a class literal of a parameterized generic type:

~~~java
List<User>.class;                 // Invalid
Map<String, User>.class;          // Invalid
ApiResponse<User>.class;          // Invalid
~~~

You can only obtain the class of the raw type:

~~~java
List.class;
Map.class;
ApiResponse.class;
~~~

When passing List.class to Jackson:

~~~java
List<?> users = mapper.readValue(json, List.class);
~~~

Jackson creates a list, but does not know the elements should be User. For JSON objects, elements are usually mapped to a Map, typically LinkedHashMap; JSON arrays to List; scalar values to the corresponding numeric, string, or boolean types.

JSON example:

~~~json
[
  {
    "id": 1,
    "name": "An"
  },
  {
    "id": 2,
    "name": "Binh"
  }
]
~~~

If read with List.class, the result may have a structure like:

~~~text
ArrayList
  ├── LinkedHashMap
  │     ├── id   -> Integer
  │     └── name -> String
  └── LinkedHashMap
        ├── id   -> Integer
        └── name -> String
~~~

This is inconvenient when the code expects to receive List<User>:

- No compile-time type guarantee for the elements.
- Must manually cast or convert each Map.
- Type errors can appear late when accessing the data.
- Annotations, constructors, and custom deserializers of User are not applied the way they are when reading User directly.

The solution is to give Jackson the full generic structure of the target type.

## 2. TypeReference: Declaring Concrete Generic Types

TypeReference belongs to the package com.fasterxml.jackson.core.type. It preserves generic information via an anonymous subclass, allowing Jackson to retrieve the generic type from the subclass's metadata.

Example reading List<User>:

~~~java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.List;

ObjectMapper mapper = new ObjectMapper();

List<User> users = mapper.readValue(
    json,
    new TypeReference<List<User>>() {}
);
~~~

The curly braces create an anonymous subclass. The generic signature of the subclass retains List<User>, enabling Jackson to know the element type to instantiate.

This is a concise approach when the generic type is already known at coding time.

### 2.1. Reading List<T>

Example:

~~~java
public record User(Long id, String name) {}

List<User> users = mapper.readValue(
    json,
    new TypeReference<List<User>>() {}
);
~~~

Jackson creates each User according to the class's creator or appropriate binding mechanism. Annotations, constructors, and modules supporting User's data types can all be applied.

You can use the same approach for other collection types:

~~~java
Set<User> userSet = mapper.readValue(
    json,
    new TypeReference<Set<User>>() {}
);

LinkedList<User> userList = mapper.readValue(
    json,
    new TypeReference<LinkedList<User>>() {}
);
~~~

However, you should only choose a concrete collection type when the contract or code genuinely needs it. For most APIs, declaring List<User> or Set<User> is sufficient.

### 2.2. Reading Map<K, V>

A Map also needs to preserve both key and value types:

~~~java
Map<String, User> usersById = mapper.readValue(
    json,
    new TypeReference<Map<String, User>>() {}
);
~~~

JSON:

~~~json
{
  "u-01": {
    "id": 1,
    "name": "An"
  },
  "u-02": {
    "id": 2,
    "name": "Binh"
  }
}
~~~

Jackson knows each value must be created as a User. If Map.class is used, the value objects might just be LinkedHashMap instances.

JSON objects always have property names as strings. When mapping to a Map with non-String keys, Jackson needs to convert the property name to the target key type. For example, Map<Integer, User> can work if the key can be converted to Integer; if the key is a custom value object, a key deserializer may be needed.

### 2.3. Reading Nested Types

TypeReference can also express multi-level nested generics:

~~~java
Map<String, List<User>> groupedUsers = mapper.readValue(
    json,
    new TypeReference<Map<String, List<User>>>() {}
);
~~~

Corresponding JSON:

~~~json
{
  "engineering": [
    {
      "id": 1,
      "name": "An"
    }
  ],
  "design": [
    {
      "id": 2,
      "name": "Binh"
    }
  ]
}
~~~

Jackson creates Map<String, List<User>> with the full structure. There is no need to read it as Map<String, List<LinkedHashMap>> and convert each element.

Other types can also be nested:

~~~java
List<Map<String, User>> records = mapper.readValue(
    json,
    new TypeReference<List<Map<String, User>>>() {}
);
~~~

~~~java
Map<String, Map<String, List<User>>> nested = mapper.readValue(
    json,
    new TypeReference<Map<String, Map<String, List<User>>>>() {}
);
~~~

Even though TypeReference can represent complex structures, you should not overuse overly deep generic types in public APIs. If a nested type becomes hard to read, define a clearly named DTO or wrapper.

## 3. TypeReference Does Not Know Type T at Runtime on Its Own

An important point: TypeReference preserves the type concretely declared in the anonymous subclass, but it cannot recover a type parameter erased by Java type erasure.

Example generic method:

~~~java
public <T> List<T> readList(String json) throws IOException {
    return mapper.readValue(
        json,
        new TypeReference<List<T>>() {}
    );
}
~~~

This method looks generic, but T here is still a type variable. When the method runs, TypeReference does not automatically know whether the caller wants T to be User or Order.

The right approach is to pass the type information into the method:

~~~java
public <T> List<T> readList(
    String json,
    Class<T> elementType
) throws IOException {

    JavaType listType = mapper.getTypeFactory()
        .constructCollectionType(List.class, elementType);

    return mapper.readValue(json, listType);
}
~~~

Caller:

~~~java
List<User> users = readList(json, User.class);
List<Order> orders = readList(json, Order.class);
~~~

If T itself is a generic type, Class<T> is still not enough. In that case, pass a JavaType or TypeReference into the method.

## 4. JavaType: Building Types Dynamically with TypeFactory

JavaType belongs to the package com.fasterxml.jackson.databind. It is a type description that Jackson can use during serialization/deserialization, including generic parameters.

TypeFactory is the component that creates JavaType instances. Typically, obtain the factory from the mapper in use:

~~~java
TypeFactory typeFactory = mapper.getTypeFactory();
~~~

Some commonly used methods:

| Method | Purpose |
|---|---|
| constructType(Class<?>) | Creates a JavaType from a regular class |
| constructType(Type) | Creates a JavaType from java.lang.reflect.Type |
| constructCollectionType(...) | Creates a Collection type with an element type |
| constructMapType(...) | Creates a Map type with key and value types |
| constructParametricType(...) | Creates a generic type with type parameters |
| constructArrayType(...) | Creates an array type |
| constructCollectionLikeType(...) | Creates a collection-like type that does not necessarily implement Collection |
| constructMapLikeType(...) | Creates a map-like type that does not necessarily implement Map |

### 4.1. Building List<User>

~~~java
JavaType userListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

List<User> users = mapper.readValue(json, userListType);
~~~

JavaType holds the information that the collection is List and its elements are User.

### 4.2. Building Map<String, User>

~~~java
JavaType userMapType = mapper.getTypeFactory()
    .constructMapType(
        Map.class,
        String.class,
        User.class
    );

Map<String, User> usersById = mapper.readValue(
    json,
    userMapType
);
~~~

You can replace String.class with another key type if the JSON property name can be converted to that type or a suitable key deserializer is registered.

### 4.3. Building Nested Generic Types

Suppose the JSON has type:

~~~java
Map<String, List<User>>
~~~

You can build it from the inside out:

~~~java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType userListType = typeFactory.constructCollectionType(
    List.class,
    User.class
);

JavaType groupedUserType = typeFactory.constructMapType(
    Map.class,
    String.class,
    userListType
);

Map<String, List<User>> result = mapper.readValue(
    json,
    groupedUserType
);
~~~

The key point is that the value parameter of the Map is passed as a JavaType, not just a Class. Therefore, the value can be another generic type such as List<User>.

### 4.4. Using constructParametricType for Wrappers

Suppose the application has a wrapper:

~~~java
public record ApiResponse<T>(
    boolean success,
    T data,
    String message
) {}
~~~

Reading ApiResponse<User>:

~~~java
JavaType responseType = mapper.getTypeFactory()
    .constructParametricType(ApiResponse.class, User.class);

ApiResponse<User> response = mapper.readValue(
    json,
    responseType
);
~~~

Reading ApiResponse<List<User>>:

~~~java
JavaType userListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

JavaType responseType = mapper.getTypeFactory()
    .constructParametricType(ApiResponse.class, userListType);

ApiResponse<List<User>> response = mapper.readValue(
    json,
    responseType
);
~~~

JSON:

~~~json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "name": "An"
    },
    {
      "id": 2,
      "name": "Binh"
    }
  ],
  "message": "OK"
}
~~~

Jackson knows data is List<User>, not List<LinkedHashMap>. Wrapper structures can be nested across multiple levels without needing to define a new class for every combination.

## 5. Building Reusable Helpers for List, Map, and Wrappers

When an application has many places that need to read generic types determined at runtime, centralize JavaType construction logic in a helper.

### 5.1. Collection Reading Helper

~~~java
public final class JsonTypeReader {

    private final ObjectMapper mapper;

    public JsonTypeReader(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public <T> List<T> readList(
        String json,
        Class<T> elementType
    ) throws JsonProcessingException {

        JavaType type = mapper.getTypeFactory()
            .constructCollectionType(List.class, elementType);

        return mapper.readValue(json, type);
    }
}
~~~

The caller does not need to know how Jackson builds the JavaType:

~~~java
List<User> users = reader.readList(json, User.class);
~~~

### 5.2. Map Reading Helper

~~~java
public <K, V> Map<K, V> readMap(
    String json,
    Class<K> keyType,
    Class<V> valueType
) throws JsonProcessingException {

    JavaType type = mapper.getTypeFactory()
        .constructMapType(Map.class, keyType, valueType);

    return mapper.readValue(json, type);
}
~~~

This works when both key and value are concrete classes.

If the value is List<User>, accept JavaType instead of Class<V>:

~~~java
public <V> Map<String, V> readStringMap(
    String json,
    JavaType valueType
) throws JsonProcessingException {

    JavaType mapType = mapper.getTypeFactory()
        .constructMapType(Map.class, String.class, valueType);

    return mapper.readValue(json, mapType);
}
~~~

Caller:

~~~java
JavaType userListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

Map<String, List<User>> grouped =
    readStringMap(json, userListType);
~~~

### 5.3. Generic Wrapper Reading Helper

~~~java
public <T> ApiResponse<T> readResponse(
    String json,
    JavaType dataType
) throws JsonProcessingException {

    JavaType responseType = mapper.getTypeFactory()
        .constructParametricType(ApiResponse.class, dataType);

    return mapper.readValue(json, responseType);
}
~~~

Callers can pass User.class converted to JavaType, List<User>, or Map<String, User>. The helper does not need to define a separate method for every data type.

If you want to support any generic wrapper, you can accept Class<?> wrapperType and JavaType... parameterTypes, then call constructParametricType. Make sure the number of type arguments matches the wrapper's generic declaration; if mismatched, errors may occur when Jackson constructs the type or deserializes.

## 6. Choosing TypeReference or JavaType?

Both approaches are valid, but suit different situations.

| Criterion | TypeReference | JavaType |
|---|---|---|
| Generic type known before writing code | Very convenient | Slightly more verbose |
| Element type passed at runtime | Cannot resolve type variables on its own | Suitable |
| Building multi-level nested types from configuration | Can be hard to express | Clear and flexible |
| Reusable generic helpers | Needs Type/JavaType passed if T is dynamic | Suitable |
| Code readability | Concise for fixed types | Easy to control each type layer |
| Reusing type descriptions | Can instantiate TypeReference inline | JavaType can be stored and reused |

Practical rule:

- Use TypeReference when the concrete target type is already known, such as List<User> or Map<String, Order>.
- Use JavaType when the target type is assembled from Class, JavaType, or metadata at runtime.
- Do not use raw List.class/Map.class if you need typed elements.
- If the JSON has an unknown structure and needs flexible traversal, consider JsonNode instead of forcing an overly broad generic type.

## 7. convertValue Also Needs Generic Type Information

ObjectMapper.convertValue() converts an existing in-memory object to a target type. It is useful when the source data is a Map, JsonNode, or another DTO and you want to map it to a Java type.

Example:

~~~java
Map<String, Object> raw = Map.of(
    "id", 10,
    "name", "An"
);

User user = mapper.convertValue(raw, User.class);
~~~

If the target type is List<User>, provide TypeReference or JavaType:

~~~java
List<User> users = mapper.convertValue(
    rawList,
    new TypeReference<List<User>>() {}
);
~~~

Or:

~~~java
JavaType listType = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

List<User> users = mapper.convertValue(rawList, listType);
~~~

convertValue is not always equivalent to serializing into a JSON string and parsing back. Jackson performs the conversion via internal token mechanisms and can raise mapping errors if the data does not fit the target type.

Do not use convertValue to mask an unclear data contract. If the source and target are two distinct domain models, consider MapStruct or manual mapping to make conversion rules explicit.

## 8. Dynamic Types When Serializing JSON

TypeReference and JavaType are most often mentioned during deserialization, but generic types can also matter during serialization.

Example writing a generic wrapper:

~~~java
ApiResponse<List<User>> response =
    new ApiResponse<>(true, users, "OK");

JavaType responseType = mapper.getTypeFactory()
    .constructParametricType(
        ApiResponse.class,
        mapper.getTypeFactory().constructCollectionType(
            List.class,
            User.class
        )
    );

String json = mapper.writerFor(responseType)
    .writeValueAsString(response);
~~~

For simple serialization cases, Jackson can usually infer types from runtime objects and serialize normally. However, writerFor(JavaType) is useful when you need to specify the root type explicitly, apply a root type serializer, use static typing, or preserve generic information for polymorphic configurations.

Do not enable static typing or default typing merely to solve a generic issue. Identify the exact reason a root type declaration is needed.

## 9. Handling Dynamic JSON with Map<String, Object> or JsonNode?

When JSON structure is not fixed, there are two common choices.

### 9.1. Map<String, Object>

~~~java
Map<String, Object> payload = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);
~~~

This suits cases where the JSON is an object and the application wants to manipulate data as a Java map. Nested objects typically become Map, and arrays become List.

The drawback is that value types are no longer explicit. A field could be Integer, Long, Double, Boolean, String, List, or Map depending on the data and mapper configuration. Code must check types before casting.

### 9.2. JsonNode

~~~java
JsonNode root = mapper.readTree(json);

String eventType = root.path("eventType").asText(null);
JsonNode dataNode = root.path("data");

if (eventType == null || dataNode.isMissingNode()) {
    throw new IllegalArgumentException("Invalid event payload");
}
~~~

JsonNode fits when you need to traverse the JSON tree, check field existence, branch on an event type, or extract just a few attributes.

If after identifying the event type you know the target type, you can convert the node to a DTO:

~~~java
WebhookEvent event = mapper.treeToValue(dataNode, WebhookEvent.class);
~~~

Do not use Map<String, Object> or JsonNode for every request solely because they are flexible. When a schema is stable, strongly typed generic DTOs are easier to maintain and safer.

## 10. Controlling Numeric Precision in Dynamic Data

When reading JSON into Object or Map<String, Object>, Jackson has to choose a Java type for numbers without a concrete target type. Depending on configuration and value, integers may become Integer or Long; floating-point numbers usually become Double.

If financial data or very large numbers require precision preservation, consider BigDecimal/BigInteger or the corresponding configuration:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
    .enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
    .build();
~~~

This configuration affects values without a concrete target type mapped into Object. If a DTO declares BigDecimal, use that type directly rather than relying on a dynamic Map.

Do not use double to store monetary amounts or values requiring exact decimal precision. Choosing numeric types is part of the data contract.

## 11. Common Mistakes When Building Dynamic Types

| Symptom | Cause | Resolution |
|---|---|---|
| List contains LinkedHashMap instead of DTO | Read with List.class | Use TypeReference<List<T>> or JavaType |
| Map value is LinkedHashMap | Passed only Map.class | Declare key/value types |
| Generic helper returns untyped objects | TypeReference<List<T>> does not know runtime T | Pass Class<T> or JavaType into the helper |
| Wrapper.data becomes untyped Map/List | Passed only Wrapper.class | Use constructParametricType |
| Casting causes ClassCastException | Type erasure hides element type | Deserialize with the full generic type |
| Nested collection has wrong type | Described only the outer layer | Build JavaType from the inside out |
| Map key fails to parse | JSON property name cannot convert to key type | Use an appropriate key type or custom key deserializer |
| convertValue produces wrong data | Target type lacks generic type or source data is incompatible | Pass JavaType/TypeReference and inspect mapping errors |
| Numbers in Map lose precision | Using an unsuitable floating-point type | Use BigDecimal/BigInteger and appropriate configuration |

When encountering errors, inspect the target type Jackson actually received. If logs or the debugger show only List.class or Map.class, generic information was likely lost before calling Jackson.

## 12. Testing Generic Types

You should have tests for every important generic structure.

Example testing List<User>:

~~~java
@Test
void shouldReadTypedUserList() throws Exception {
    String json = """
        [
          {"id": 1, "name": "An"},
          {"id": 2, "name": "Binh"}
        ]
        """;

    List<User> users = mapper.readValue(
        json,
        new TypeReference<List<User>>() {}
    );

    assertEquals(2, users.size());
    assertEquals("An", users.get(0).name());
}
~~~

Testing a wrapper:

~~~java
@Test
void shouldReadApiResponseWithTypedList() throws Exception {
    String json = """
        {
          "success": true,
          "data": [
            {"id": 1, "name": "An"}
          ],
          "message": "OK"
        }
        """;

    JavaType userListType = mapper.getTypeFactory()
        .constructCollectionType(List.class, User.class);

    JavaType responseType = mapper.getTypeFactory()
        .constructParametricType(ApiResponse.class, userListType);

    ApiResponse<List<User>> response =
        mapper.readValue(json, responseType);

    assertTrue(response.success());
    assertEquals("An", response.data().get(0).name());
}
~~~

In addition to success cases, test:

- Empty List and empty Map.
- Null values inside a collection or map.
- Missing generic field inside a wrapper.
- Wrong element type compared to JSON.
- Invalid map keys.
- Large numbers or decimals needing precision preservation.
- Structures nested deeper than one level.
- Malformed or truncated JSON.

Tests should verify the runtime type of elements, not just the element count. If a List contains two LinkedHashMap instances, a size check still passes while the type contract has failed.

## 13. Workflow for Choosing a Type Representation

~~~text
Identify the desired JSON type
           |
           v
Is the generic type fixed in code?
       /          \
     Yes           No
      |              |
      v              v
TypeReference    Is Class/JavaType
                  known at runtime?
                  /       \
                Yes        No
                 |           |
                 v           v
             JavaType    JsonNode or
             TypeFactory dynamic Map
                 |
                 v
          readValue / readerFor
                 |
                 v
          Test element types
~~~

If the type is already known, TypeReference is usually easier to read. If the type comes from method parameters or runtime configuration, JavaType is more suitable. If the schema is completely unknown beforehand, JsonNode allows inspecting the structure before converting to a DTO.

## 14. Conclusion

Jackson needs to know the full target type when handling List, Map, and generic wrappers. Raw classes like List.class only provide the container type and do not preserve element types. TypeReference fits concrete generic types known in code; JavaType and TypeFactory fit cases where types must be built from runtime parameters or nested across multiple levels.

Pass type information from callers into generic helpers, build JavaType from the inside out, and avoid casting from LinkedHashMap. For dynamic JSON, choose Map<String, Object> or JsonNode based on how the application needs to manipulate the data. When numeric precision matters, explicitly specify BigDecimal/BigInteger instead of letting Object decide unintentionally.

A fully described generic type enables Jackson to instantiate the right DTOs at every level, preserving the benefits of type safety and reducing errors that only surface when the application accesses elements at runtime.
