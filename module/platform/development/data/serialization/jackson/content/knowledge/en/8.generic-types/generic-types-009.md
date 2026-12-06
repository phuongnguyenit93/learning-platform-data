# Managing Generic Types in Custom Utility APIs

When writing a shared JSON utility, we often want a single method capable of reading many different data types: `User`, `List<User>`, `Map<String, User>`, or a wrapper like `ApiResponse<List<User>>`. For simple types, passing `User.class` to Jackson is enough. However, for generic types, Java erases most type argument information at runtime (type erasure), so passing only `List.class` does not tell Jackson that the elements inside should be `User`.

Jackson provides two primary tools to retain generic type information: **`TypeReference<T>`** and **`JavaType`**. When building a custom utility API, design methods to accept one of these type descriptors alongside a `Class<T>` overload for simple types. That way, the API can accurately read nested structures without manual casting or falling back to `LinkedHashMap`.

## 1. Why Is `Class<T>` Not Enough for Generic Types?

For a concrete type, Jackson can accept the target type directly:

```java
User user = mapper.readValue(json, User.class);
```

However, `List<User>` is a parameterized type. At runtime, `List.class` only represents the `List` class and does not carry the `User` argument:

```java
List<?> values = mapper.readValue(json, List.class);
```

When JSON contains objects, Jackson typically creates elements as `LinkedHashMap`, because it has no information indicating it should create `User`. Casting the list to `List<User>` does not turn those maps into `User` objects; errors may appear later when retrieving elements and casting.

The issue is even clearer with nested types:

```java
ApiResponse<List<User>> response;
Map<String, List<User>> usersByGroup;
```

These types contain multiple parameterized layers. `ApiResponse.class`, `Map.class`, or `List.class` individually cannot fully describe the target type.

| Type to Read | Type Information Needed |
|---|---|
| `User` | `User.class` |
| `List<User>` | Collection `List` with element `User` |
| `Map<String, User>` | Map with key `String`, value `User` |
| `ApiResponse<User>` | Wrapper `ApiResponse` parameterized with `User` |
| `ApiResponse<List<User>>` | Wrapper `ApiResponse` parameterized with collection `List<User>` |
| `Map<String, List<User>>` | Map with key `String`, value as collection `List<User>` |

## 2. Using `TypeReference<T>` at API Call Sites

Jackson's `TypeReference<T>` retains generic information through the type of an anonymous subclass. When creating an instance with concrete types, Java reflection can supply a `Type` containing all generic parameters.

```java
import com.fasterxml.jackson.core.type.TypeReference;
import java.util.List;

TypeReference<List<User>> userListType =
        new TypeReference<List<User>>() {};

List<User> users = mapper.readValue(json, userListType);
```

Jackson reads the `Type` stored in `TypeReference` and creates each element as a `User`. This approach is especially convenient when the target type is clearly known at the call site.

With a generic wrapper:

```java
TypeReference<ApiResponse<List<User>>> responseType =
        new TypeReference<ApiResponse<List<User>>>() {};

ApiResponse<List<User>> response = mapper.readValue(json, responseType);
```

`TypeReference` describes the entire `ApiResponse<List<User>>` structure, not just the outermost layer. Jackson can instantiate the wrapper, the list, and each `User` according to the declared types.

### 2.1. Why Must an Anonymous Subclass Be Created?

You cannot expect `List<User>.class`, because Java has no class literal syntax for a parameterized type. The expression:

```java
new TypeReference<List<User>>() {}
```

creates an anonymous subclass whose generic superclass preserves the `List<User>` type. `TypeReference` reads that metadata during initialization.

You can declare a constant if a type is used repeatedly:

```java
private static final TypeReference<List<User>> USER_LIST_TYPE =
        new TypeReference<List<User>>() {};
```

And reuse it:

```java
List<User> users = mapper.readValue(json, USER_LIST_TYPE);
```

## 3. Using `JavaType` to Construct Types Dynamically

`TypeReference` is convenient when the type is written explicitly in source code. Inside a utility API, sometimes the element type or wrapper type is only known at runtime. In that case, `JavaType` and `TypeFactory` allow constructing type descriptions from components.

Obtain `TypeFactory` from the mapper:

```java
TypeFactory typeFactory = mapper.getTypeFactory();
```

### 3.1. Collections and Arrays

Creating `List<User>`:

```java
JavaType userListType = typeFactory.constructCollectionType(
        List.class,
        User.class
);

List<User> users = mapper.readValue(json, userListType);
```

Creating other generic collection types also uses `constructCollectionType()` with the appropriate concrete collection class. For arrays, use `constructArrayType()`:

```java
JavaType userArrayType = typeFactory.constructArrayType(User.class);
User[] users = mapper.readValue(json, userArrayType);
```

### 3.2. Maps

To read `Map<String, User>`:

```java
JavaType userMapType = typeFactory.constructMapType(
        Map.class,
        String.class,
        User.class
);

Map<String, User> usersById = mapper.readValue(json, userMapType);
```

`constructMapType()` accepts the map class, key type, and value type. For maps containing nested collections, construct a `JavaType` for the value first and pass it into the map type.

### 3.3. Wrappers with Generic Parameters

Suppose the application has a wrapper class:

```java
public class ApiResponse<T> {
    private boolean success;
    private String message;
    private T data;

    public ApiResponse() {
    }

    public boolean isSuccess() {
        return success;
    }

    public void setSuccess(boolean success) {
        this.success = success;
    }

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        this.message = message;
    }

    public T getData() {
        return data;
    }

    public void setData(T data) {
        this.data = data;
    }
}
```

Creating `ApiResponse<User>`:

```java
JavaType userResponseType = typeFactory.constructParametricType(
        ApiResponse.class,
        User.class
);

ApiResponse<User> response = mapper.readValue(json, userResponseType);
```

Creating `ApiResponse<List<User>>` requires constructing the list type first:

```java
JavaType userListType = typeFactory.constructCollectionType(
        List.class,
        User.class
);

JavaType responseType = typeFactory.constructParametricType(
        ApiResponse.class,
        userListType
);

ApiResponse<List<User>> response = mapper.readValue(json, responseType);
```

The `constructParametricType(Class<?>, JavaType...)` overload lets you pass pre-built parameter types, allowing multiple generic layers to be composed into nested structures.

### 3.4. Combining Multiple Nested Types

Example constructing `Map<String, List<User>>`:

```java
JavaType userListType = typeFactory.constructCollectionType(
        List.class,
        User.class
);

JavaType groupedUsersType = typeFactory.constructMapType(
        Map.class,
        typeFactory.constructType(String.class),
        userListType
);

Map<String, List<User>> groupedUsers = mapper.readValue(
        json,
        groupedUsersType
);
```

When structures get deeper, build from the innermost type outward. Each `JavaType` can be reused as an argument for another collection, map, or wrapper type.

## 4. Designing a JSON Utility API with Generic Support

A custom utility API should provide overloads for three levels of type information:

- `Class<T>` for simple types like `User` or `String`.
- `TypeReference<T>` for generic types declared at the call site.
- `JavaType` for dynamically built or reusable types.

Example `JsonCodec` class:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectWriter;

import java.util.Objects;

public final class JsonCodec {
    private final ObjectMapper mapper;

    public JsonCodec(ObjectMapper mapper) {
        this.mapper = Objects.requireNonNull(mapper);
    }

    public <T> T read(String json, Class<T> targetType)
            throws JsonProcessingException {
        return mapper.readValue(json, targetType);
    }

    public <T> T read(String json, TypeReference<T> targetType)
            throws JsonProcessingException {
        return mapper.readValue(json, targetType);
    }

    public <T> T read(String json, JavaType targetType)
            throws JsonProcessingException {
        return mapper.readValue(json, targetType);
    }

    public String write(Object value) throws JsonProcessingException {
        return mapper.writeValueAsString(value);
    }

    public String write(Object value, JavaType declaredType)
            throws JsonProcessingException {
        ObjectWriter writer = mapper.writerFor(declaredType);
        return writer.writeValueAsString(value);
    }
}
```

The `read()` overloads share the same goal while accepting three different ways to describe types. Callers do not have to manually cast results or parse JSON into maps. The constructor accepts a configured mapper so the utility shares the application's Jackson policies.

### 4.1. Calling with Simple and Generic Types

```java
JsonCodec codec = new JsonCodec(mapper);

User user = codec.read(userJson, User.class);

List<User> users = codec.read(
        usersJson,
        new TypeReference<List<User>>() {}
);

ApiResponse<List<User>> response = codec.read(
        responseJson,
        new TypeReference<ApiResponse<List<User>>>() {}
);
```

The return type `T` is inferred from the `Class<T>` or `TypeReference<T>` argument. Type structure is preserved across the call, so calling code can use the result with its concrete type.

### 4.2. Helper APIs for Lists and Maps

If the utility frequently reads collections, you can add convenience methods accepting the element class:

```java
public <T> List<T> readList(String json, Class<T> elementType)
        throws JsonProcessingException {
    JavaType listType = mapper.getTypeFactory()
            .constructCollectionType(List.class, elementType);
    return mapper.readValue(json, listType);
}

public <T> Map<String, T> readMap(String json, Class<T> valueType)
        throws JsonProcessingException {
    JavaType mapType = mapper.getTypeFactory()
            .constructMapType(Map.class, String.class, valueType);
    return mapper.readValue(json, mapType);
}
```

These helpers are easy to use when keys are always `String` and elements/values are concrete classes. If callers need `List<Map<String, User>>`, `Map<UUID, List<User>>`, or nested wrappers, use the more general overloads accepting `TypeReference<T>` or `JavaType`.

## 5. Do Not Blindly Create `TypeReference<List<T>>` Inside a Generic Method

A common mistake is writing a utility like this:

```java
public <T> List<T> readList(String json) throws JsonProcessingException {
    return mapper.readValue(
            json,
            new TypeReference<List<T>>() {}
    );
}
```

This code looks like it preserves `T`, but `T` here is a generic method type variable. Type erasure prevents the method from knowing at runtime whether the caller wants `User`, `Order`, or another type. `TypeReference` only retains the information it actually sees; it cannot infer the concrete type from the caller's receiving variable.

Replace it with one of the explicit APIs:

**Option 1: accept `Class<T>` when elements are concrete types.**

```java
public <T> List<T> readList(String json, Class<T> elementType)
        throws JsonProcessingException {
    JavaType listType = mapper.getTypeFactory()
            .constructCollectionType(List.class, elementType);
    return mapper.readValue(json, listType);
}
```

**Option 2: accept `TypeReference<T>` when the full type may be nested.**

```java
public <T> T read(String json, TypeReference<T> targetType)
        throws JsonProcessingException {
    return mapper.readValue(json, targetType);
}
```

**Option 3: accept `JavaType` when the caller has built the type dynamically.**

```java
public <T> T read(String json, JavaType targetType)
        throws JsonProcessingException {
    return mapper.readValue(json, targetType);
}
```

The core point is that type information must be passed into the API at runtime. Merely declaring `<T>` in the method signature is not enough to recover erased generic parameters.

## 6. Building `JavaType` from `Type` or `TypeReference`

Sometimes an internal API receives a `java.lang.reflect.Type` object, or wants to normalize input types into `JavaType`. `TypeFactory.constructType()` can convert `Type` into `JavaType`:

```java
TypeReference<Map<String, List<User>>> typeReference =
        new TypeReference<Map<String, List<User>>>() {};

JavaType javaType = mapper.getTypeFactory()
        .constructType(typeReference.getType());

Map<String, List<User>> result = mapper.readValue(json, javaType);
```

This is useful when utility classes need to store or pass around a normalized type descriptor. You can use `JavaType.toCanonical()` to inspect the canonical type name in debug logs, but do not use canonical strings as an arbitrary mechanism to load classes from untrusted JSON data.

## 7. Using `ObjectReader` and `ObjectWriter` with Generic Types

When a utility repeatedly reads the same generic type, you can create an `ObjectReader` once from a `JavaType`:

```java
JavaType userListType = mapper.getTypeFactory()
        .constructCollectionType(List.class, User.class);

ObjectReader userListReader = mapper.readerFor(userListType);

List<User> firstBatch = userListReader.readValue(firstJson);
List<User> secondBatch = userListReader.readValue(secondJson);
```

`ObjectReader` is already bound to the target type, so callers do not have to pass it each time. For output, an `ObjectWriter` can be created using `writerFor(JavaType)`:

```java
ObjectWriter responseWriter = mapper.writerFor(responseType);
String output = responseWriter.writeValueAsString(response);
```

`writerFor()` supplies the declared root type for serialization. In many cases Jackson can still serialize based on the runtime type of the object; however, an explicit root type is useful when controlling the root type contract, especially with generic types, polymorphic typing, or static typing.

## 8. Generic Types in Custom Serializers and Deserializers

Jackson supports common generic collections and wrappers without requiring custom serializers/deserializers. Only write custom handlers when the JSON structure has special rules.

If you need a serializer/deserializer for a generic class like `Envelope<T>`, note that the handler is selected based on the full type Jackson resolves. When implementing a deserializer that depends on type parameter `T`, do not assume `Envelope.class` carries the element type on its own. Use the resolved type information in `JavaType` or `DeserializationContext` to find the deserializer for the content type.

Some APIs supporting this:

- `JavaType.containedType(0)` retrieves the first type argument of a resolved parameterized type.
- `JavaType.getContentType()` retrieves the element type of a collection/array or value type of certain containers.
- `DeserializationContext.findContextualValueDeserializer(JavaType, BeanProperty)` looks up a deserializer matching the type and property context.
- `SerializerProvider.findValueSerializer(JavaType, BeanProperty)` looks up a serializer matching the output type.

These contextual APIs allow Jackson to provide handlers suited to the property and known types. This approach is needed when a custom handler genuinely has to process generic arguments; for ordinary `List<T>` or `Map<K,V>`, Jackson's built-in serializers/deserializers already handle it.

## 9. Limitations and Common Mistakes

### 9.1. Casting a Raw List to a Generic List

Reading with `List.class` and casting to `List<User>` does not turn maps into `User` instances. Provide `TypeReference<List<User>>` or `JavaType` at read time.

### 9.2. Forgetting an Inner Generic Layer

If you supply `ApiResponse.class`, Jackson only knows the wrapper class. You must describe parameter `T` using `TypeReference<ApiResponse<User>>` or `constructParametricType()`.

### 9.3. Expecting Jackson to Infer Types from the Receiving Variable

Java does not pass the target generic type backward into a method at runtime. Even if code reads `List<User> users = readList(json)`, the method does not automatically receive `User.class`. The type must be passed via an argument.

### 9.4. Confusing Generic Types with Polymorphic Types

`TypeReference<List<Animal>>` tells Jackson that elements have the declared type `Animal`. It does not indicate on its own whether each element is a `Dog` or a `Cat`. If concrete subtypes need to be instantiated, define a controlled polymorphic typing mechanism, such as `@JsonTypeInfo` and `@JsonSubTypes` with an allowed list of subtypes.

Do not enable broad default typing for JSON from untrusted sources merely to solve a generic issue. Generic arguments and subtype metadata are two distinct pieces of information.

### 9.5. Failing to Validate Inputs of Utility APIs

Methods accepting `TypeReference`, `JavaType`, or JSON must handle null arguments and parse errors properly. If a utility is shared across multiple modules, standardize how `JsonProcessingException` is thrown or propagated; avoid swallowing errors and returning `null`, as that hides the root cause and easily triggers failures downstream.

## 10. Choosing Type Representations for Custom APIs

| Caller's Need | Parameter Type to Accept |
|---|---|
| Reading `User`, `Order`, `String` | `Class<T>` |
| Reading `List<User>` or `ApiResponse<Map<String, User>>` known at compile time | `TypeReference<T>` |
| Building `Map<K,V>`, collections, or wrappers from runtime classes/types | `JavaType` via `TypeFactory` |
| Reading the same type repeatedly | `ObjectReader` created from `JavaType` or `TypeReference` |
| Writing with an explicitly declared root type | `ObjectWriter` via `writerFor(JavaType)` |
| Writing custom handlers for generic wrappers | Use resolved `JavaType` and context/provider to look up child handlers |

A well-designed utility API does not try to guess generic parameters from a method's `<T>` signature. It asks the caller to provide full type information via `Class<T>`, `TypeReference<T>`, or `JavaType`, and delegates mapping to `ObjectMapper`. `TypeReference` is convenient for explicitly declared types; `JavaType` is flexible when building dynamic structures; and `Class<T>` remains simple and clear for non-parameterized types. When designed properly from the start, a JSON utility can support nested types while keeping return types safe and easy to use.
