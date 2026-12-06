# Role of JavaType and TypeFactory

When Jackson deserializes JSON into a simple Java type such as `User.class`, you can pass the `Class` object directly. However, for nested generic types like `Map<String, List<User>>`, `List<User>`, or `ApiResponse<Page<User>>`, `Class` is not enough to describe the entire data type. Java erases most generic information at runtime, so `List.class` only indicates that it is a list, not that its elements must be `User`.

Jackson solves this problem with two components: **`JavaType`** and **`TypeFactory`**.

- `JavaType` is the data type description that Jackson uses during serialization and deserialization. It can hold the raw class, generic bindings, element type, key/value types, and inheritance relationships.
- `TypeFactory` creates `JavaType` descriptions from `Class`, `Type`, `TypeReference`, or other previously constructed component types.

`ObjectMapper` uses `JavaType` to know which Java type to convert JSON into. In other words, `TypeFactory` builds the type information, `JavaType` holds that information, and `ObjectMapper` uses it to perform data binding.

## 1. Why Is Class Not Enough for Generics?

For a non-generic type, you can pass the class directly:

```java
User user = mapper.readValue(json, User.class);
```

But Java does not allow writing `List<User>.class`:

```java
// Invalid in Java:
List<User>.class
```

If `List.class` is passed, Jackson only knows the target is a `List` without knowing the elements are `User`:

```java
List users = mapper.readValue(json, List.class);
```

When JSON contains objects, the elements may be read into generic Map/List structures (usually `LinkedHashMap` and `ArrayList` under default configuration). They do not automatically become `User` simply because the data has fields matching that class.

JSON example:

```json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Binh"}
]
```

If you want the result to be `List<User>`, Jackson must receive both the raw type `List` and the element type `User`. `JavaType` provides a way to describe this completely at runtime.

## 2. What Is JavaType?

`JavaType` belongs to Jackson Databind and represents a resolved data type. It is neither an object holding JSON data nor an actual collection. It is metadata describing the type that Jackson needs in order to choose deserializers, serializers, and how to handle child components.

For example, a `JavaType` can describe:

- `User` — a regular Java class.
- `List<User>` — a collection whose elements are `User`.
- `Map<String, User>` — a map with `String` keys and `User` values.
- `Map<String, List<User>>` — a map whose values are lists of `User`.
- `ApiResponse<Page<User>>` — a multi-level nested generic type.

For collection types, Jackson needs to know the content type. For maps, Jackson needs both the key type and the value/content type. For generic wrappers, Jackson needs to know the type passed to each generic parameter.

### 2.1. Information Commonly Read from JavaType

Some useful methods:

| Method | Information |
|---|---|
| `getRawClass()` | The underlying Java class, such as `List.class` or `Map.class`. |
| `getRawClass().getName()` | The fully qualified name of the raw class. |
| `hasGenericTypes()` | Whether the type has generic information. |
| `containedTypeCount()` | Number of type parameters contained in the current type. |
| `containedType(index)` | The generic type parameter at the specified index. |
| `getContentType()` | The element type of a collection/array or the value type of certain container types. |
| `getKeyType()` | The key type of a map-like type. |
| `isCollectionLikeType()` | Checks whether Jackson treats the type as collection-like. |
| `isMapLikeType()` | Checks whether Jackson treats the type as map-like. |
| `isArrayType()` | Checks whether the type is an array. |
| `isReferenceType()` | Checks whether the type belongs to reference types recognized by Jackson. |

Example checking a collection type:

```java
JavaType userListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

System.out.println(userListType.getRawClass());
System.out.println(userListType.getContentType().getRawClass());
System.out.println(userListType.isCollectionLikeType());
```

For a map:

```java
JavaType userMapType = mapper.getTypeFactory()
    .constructMapType(Map.class, String.class, User.class);

System.out.println(userMapType.getKeyType().getRawClass());
System.out.println(userMapType.getContentType().getRawClass());
```

Do not use `getRawClass()` alone to infer a full generic type. For both `List<User>` and `List<Order>`, the raw class is `List.class`; the difference lies in the generic/content type.

## 3. What Does TypeFactory Do?

`TypeFactory` is the component that creates `JavaType` instances. In an application using Jackson, the standard way is to obtain the factory from the mapper in use:

```java
ObjectMapper mapper = new ObjectMapper();
TypeFactory typeFactory = mapper.getTypeFactory();
```

Using the mapper's factory keeps type construction consistent with the type resolution configuration the mapper is using. When an application uses a framework-configured mapper, obtain `TypeFactory` from that mapper rather than creating a separate default mapper.

### 3.1. Creating a JavaType from a Class

For non-generic types:

```java
JavaType userType = mapper.getTypeFactory().constructType(User.class);
```

Then use this type with `ObjectMapper`:

```java
User user = mapper.readValue(json, userType);
```

For simple types, passing `User.class` directly is usually more concise. `constructType()` is useful when the program works with general type descriptors or receives `java.lang.reflect.Type` from reflection.

### 3.2. Creating a Collection Type

`constructCollectionType()` creates a description for a collection with a specific element type:

```java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType userListType = typeFactory.constructCollectionType(
    List.class,
    User.class
);

List<User> users = mapper.readValue(json, userListType);
```

You can pass a `JavaType` as the element type when the element itself is a complex generic type:

```java
JavaType userType = typeFactory.constructType(User.class);
JavaType userListType = typeFactory.constructCollectionType(
    List.class,
    userType
);
```

For Java arrays, you can use `constructArrayType()`:

```java
JavaType userArrayType = typeFactory.constructArrayType(User.class);
User[] users = mapper.readValue(json, userArrayType);
```

### 3.3. Creating a Map Type

A map has two type parameters: key and value. Use `constructMapType()` to describe both:

```java
JavaType userMapType = typeFactory.constructMapType(
    Map.class,
    String.class,
    User.class
);

Map<String, User> usersById = mapper.readValue(json, userMapType);
```

If the value is another generic type, build the `JavaType` for the value first and pass it to the overload accepting `JavaType`:

```java
JavaType userType = typeFactory.constructType(User.class);
JavaType userListType = typeFactory.constructCollectionType(List.class, userType);

JavaType groupedUsersType = typeFactory.constructMapType(
    Map.class,
    typeFactory.constructType(String.class),
    userListType
);

Map<String, List<User>> groupedUsers = mapper.readValue(json, groupedUsersType);
```

This is a way to describe nested types without maintaining a long `TypeReference`. It is also useful when the element or key type is decided at runtime.

### 3.4. Creating Generic Types with constructParametricType()

`constructParametricType()` is used to create a general generic type when the raw class and type parameters are known:

```java
JavaType responseType = typeFactory.constructParametricType(
    ApiResponse.class,
    User.class
);
```

With a wrapper:

```java
public class ApiResponse<T> {
    private T data;
    private String status;

    public T getData() {
        return data;
    }

    public void setData(T data) {
        this.data = data;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

You can read JSON into `ApiResponse<User>`:

```java
JavaType apiResponseUserType = typeFactory.constructParametricType(
    ApiResponse.class,
    User.class
);

ApiResponse<User> response = mapper.readValue(json, apiResponseUserType);
User user = response.getData();
```

If the generic parameter is a previously constructed type, pass the `JavaType` instead of passing just a `Class`:

```java
JavaType userListType = typeFactory.constructCollectionType(List.class, User.class);

JavaType responseWithUsersType = typeFactory.constructParametricType(
    ApiResponse.class,
    userListType
);

ApiResponse<List<User>> response = mapper.readValue(json, responseWithUsersType);
```

`constructParametricType()` accepts generic arguments in the order declared by the class. The number and kind of arguments must match the raw class.

### 3.5. Creating Types from Reflection Type

Sometimes a generic type is declared on a field or method and can only be obtained via reflection. Use `getGenericType()` instead of `getType()` to retain generic information:

```java
public class Batch {
    private Map<String, List<User>> users;
}
```

```java
Field field = Batch.class.getDeclaredField("users");
Type genericType = field.getGenericType();

JavaType javaType = mapper.getTypeFactory().constructType(genericType);
```

`Field.getType()` only returns the raw class `Map.class`; `Field.getGenericType()` returns generic metadata such as `Map<String, List<User>>`. `TypeFactory.constructType()` converts that reflection metadata into a `JavaType` that Jackson can use.

## 4. How Do TypeReference and JavaType Differ?

`TypeReference<T>` is a convenient way to preserve a generic type in source code. It uses an anonymous subclass to retain type argument information in its generic superclass, allowing Jackson to read that type back at runtime.

For example:

```java
List<User> users = mapper.readValue(
    json,
    new TypeReference<List<User>>() {}
);
```

Underneath, Jackson can convert the description from `TypeReference` into a `JavaType` through `TypeFactory`.

Comparison:

| Criterion | TypeReference | JavaType |
|---|---|---|
| Creation | Typically uses an anonymous subclass with concrete generics | Created from `TypeFactory` or reflection `Type` |
| Convenience | Very concise for generic types known before writing code | Flexible when types are constructed at runtime |
| Nested types | Can be written directly as `new TypeReference<Map<String, List<User>>>() {}` | Built layer by layer and composed |
| Reusability | Can hold a `TypeReference` instance | Often convenient to hold a `JavaType` descriptor for use across many Jackson APIs |
| Use with ObjectMapper | Has overloads accepting `TypeReference` | Has overloads accepting `JavaType` |

`TypeReference` example for a nested map:

```java
Map<String, List<User>> groups = mapper.readValue(
    json,
    new TypeReference<Map<String, List<User>>>() {}
);
```

Same type example using `JavaType`:

```java
TypeFactory tf = mapper.getTypeFactory();
JavaType userList = tf.constructCollectionType(List.class, User.class);
JavaType groupsType = tf.constructMapType(
    Map.class,
    String.class,
    userList
);

Map<String, List<User>> groups = mapper.readValue(json, groupsType);
```

If the type is statically known and you do not need to manipulate type descriptors, `TypeReference` is usually easier to read. If the type is assembled from runtime choices, obtained from reflection, or needs to be passed across multiple API layers, `JavaType` is more convenient.

## 5. Using JavaType with ObjectMapper and ObjectReader

After creating a `JavaType`, you can use it wherever a Jackson API requires target type information.

### 5.1. Reading JSON with readValue()

```java
JavaType type = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

List<User> users = mapper.readValue(json, type);
```

`ObjectMapper` uses the type descriptor to select the deserializer for the collection and each element. There is no need to cast individual elements from `Object` to `User`.

### 5.2. Creating a Reader with a Fixed Target Type

If the same type is used for multiple reads, create an `ObjectReader`:

```java
JavaType type = mapper.getTypeFactory()
    .constructMapType(Map.class, String.class, User.class);

ObjectReader reader = mapper.readerFor(type);

Map<String, User> first = reader.readValue(firstJson);
Map<String, User> second = reader.readValue(secondJson);
```

The reader retains the defined target type, making call sites concise and reusable. `ObjectReader` is an immutable configuration object; creating a new reader from a mapper does not modify the underlying mapper.

### 5.3. Using JavaType During Serialization

`ObjectWriter` can also accept `JavaType`:

```java
JavaType type = mapper.getTypeFactory()
    .constructCollectionType(List.class, User.class);

ObjectWriter writer = mapper.writerFor(type);
String json = writer.writeValueAsString(users);
```

When serializing a concrete object, Jackson can infer the type from the runtime object. However, when you need to constrain the declared type, handle generics, or work with polymorphism, `writerFor(JavaType)` describes the target type explicitly.

## 6. Inspecting Nested JavaType Structures

One advantage of `JavaType` is that you can inspect each level of the type. For example:

```java
TypeFactory tf = mapper.getTypeFactory();
JavaType userType = tf.constructType(User.class);
JavaType userListType = tf.constructCollectionType(List.class, userType);
JavaType resultType = tf.constructMapType(
    Map.class,
    tf.constructType(String.class),
    userListType
);
```

You can query the structure:

```java
System.out.println(resultType.getRawClass());
System.out.println(resultType.getKeyType().getRawClass());

JavaType valueType = resultType.getContentType();
System.out.println(valueType.getRawClass());
System.out.println(valueType.getContentType().getRawClass());
```

Corresponding type output:

```text
Map.class
String.class
List.class
User.class
```

`getContentType()` returns the content type of a collection or the value type of a map-like type. `getKeyType()` returns the key type of a map. For generic wrappers that are not collections or maps, you can use `containedType(index)` to query generic parameters by position.

For example:

```java
JavaType responseType = tf.constructParametricType(ApiResponse.class, User.class);

JavaType dataType = responseType.containedType(0);
System.out.println(dataType.getRawClass()); // User.class
```

Do not assume every type has a content type or key type. Check the kind of `JavaType` before querying specific components:

```java
if (type.isMapLikeType()) {
    JavaType keyType = type.getKeyType();
    JavaType valueType = type.getContentType();
}

if (type.isCollectionLikeType() || type.isArrayType()) {
    JavaType elementType = type.getContentType();
}
```

## 7. Other Useful TypeFactory APIs

Besides `constructType()`, `constructCollectionType()`, `constructMapType()`, and `constructParametricType()`, `TypeFactory` provides methods for specialized types.

| API | Purpose |
|---|---|
| `constructArrayType(elementType)` | Describes an array with a specific element type. |
| `constructCollectionLikeType(rawClass, elementType)` | Describes a custom collection-like type recognized by Jackson. |
| `constructMapLikeType(rawClass, keyType, valueType)` | Describes a custom map-like type. |
| `constructSpecializedType(baseType, subclass)` | Creates a subtype descriptor based on a base type. |
| `constructGeneralizedType(subType, superClass)` | Creates a more general type descriptor from a subtype. |
| `constructType(typeReference)` | Converts a `TypeReference` into a `JavaType`. |

### 7.1. Collection-Like and Map-Like Types

For standard types such as `List` and `Map`, prefer `constructCollectionType()` and `constructMapType()`. If an application has custom types that Jackson treats as collection-like or map-like, you can use the corresponding APIs:

```java
JavaType customCollectionType = tf.constructCollectionLikeType(
    CustomBag.class,
    User.class
);
```

Use this API only when Jackson can process that custom type via corresponding serializers/deserializers or introspection. Being able to construct a `JavaType` does not automatically make an arbitrary class a collection that Jackson can read/write.

### 7.2. Converting Between Supertype and Subtype

In some polymorphism scenarios, you need to describe a subtype of a base type:

```java
JavaType paymentType = tf.constructType(Payment.class);
JavaType cardPaymentType = tf.constructSpecializedType(
    paymentType,
    CardPayment.class
);
```

`constructSpecializedType()` helps build a more specific type descriptor based on a base type. This is a type metadata operation; which subtypes Jackson can deserialize still depends on polymorphic typing configuration, annotations such as `@JsonTypeInfo`, registered subtypes, and the application's security policy.

## 8. Choosing TypeFactory from the Right ObjectMapper

Jackson can create a default `TypeFactory`, but in real applications you should obtain it from the mapper performing the binding:

```java
TypeFactory typeFactory = applicationMapper.getTypeFactory();
```

This ensures the same type-resolution context that the mapper uses is applied. Especially in framework applications, an injected mapper may already be configured with modules, mix-ins, or other settings. Creating a `new ObjectMapper()` just to get `TypeFactory` can cause type descriptions and binding to stop sharing the same configuration.

`JavaType` is a type descriptor and does not hold JSON data. You can create a `JavaType` once and reuse it across multiple reads with the same structure. When you need a different type, create a different descriptor rather than trying to alter the meaning of an already used descriptor.

## 9. Choosing How to Describe a Generic Type

| Scenario | Recommended Approach |
|---|---|
| Non-generic type, e.g., `User` | Pass `User.class` directly or `constructType(User.class)` |
| `List<User>` known when writing code | `TypeReference<List<User>>` or `constructCollectionType()` |
| `Map<String, User>` | `constructMapType()` |
| `Map<String, List<User>>` | Build `JavaType` for `List<User>`, then use `constructMapType()` |
| `ApiResponse<User>` | `constructParametricType()` |
| `ApiResponse<List<User>>` | Build `JavaType` for the list, then pass it to `constructParametricType()` |
| Generic type obtained from field/method reflection | `getGenericType()` followed by `constructType()` |
| Type needing reuse across multiple reads | Create `JavaType`, then create an `ObjectReader` |

A practical guideline: if the generic type is fully known at compile time, `TypeReference` is usually easier to read; if the type is dynamically assembled from other classes or type descriptors, `JavaType` and `TypeFactory` are more flexible.

## 10. Common Mistakes

**Using raw `List.class` and then casting elements to a DTO.** Raw types do not retain element information. Provide `TypeReference<List<User>>` or a `JavaType` for `List<User>` so Jackson creates the proper element type.

**Using `Field.getType()` instead of `getGenericType()`.** `getType()` only returns the raw class for a generic field. Use `getGenericType()` to preserve information like `Map<String, List<User>>`.

**Forgetting the value or key type of a Map.** A map has two type parameters. Describe both key and value using `constructMapType()`.

**Constructing nested generics with raw classes at every level.** If you pass only `List.class` as the value type, Jackson does not know the inner elements should be `User`. Build `JavaType` from the inside out.

**Creating another mapper just to get TypeFactory.** This can decouple type resolution configuration from the mapper performing binding. Use `applicationMapper.getTypeFactory()`.

**Assuming JavaType automatically creates serializers/deserializers for custom types.** `JavaType` only describes types. Jackson still needs an appropriate serializer/deserializer or introspection support for that type.

## Conclusion

`JavaType` helps Jackson retain generic type information that `Class` cannot fully represent at runtime. `TypeFactory` builds these descriptors from classes, reflection types, `TypeReference`, or previously constructed component types. When reading or writing collections, maps, or nested generic wrappers, build a properly structured `JavaType` and pass it to `ObjectMapper`, `ObjectReader`, or `ObjectWriter`. This approach lets Jackson know the exact element types and generic parameters, avoiding deserialization into raw structures such as generic `Map` and `List` instances.
