# Using TypeReference to Preserve Generic Type Information

Java uses **type erasure** to implement generics. At runtime, type parameter information such as `User` in `List<User>` is usually no longer retained in the `List` object in a way that an overload accepting `Class` can read directly. Therefore, if you ask Jackson to read JSON into `List<User>` by passing only `List.class`, the mapper only knows the container type is `List`; the element type may be treated as `Object`.

Jackson provides `TypeReference<T>` to retain generic type information at declaration time. By creating an anonymous subclass with a concrete type, an application can pass an entire generic structure such as `List<User>`, `Map<String, List<Order>>`, or `ApiResponse<List<User>>` to the data-binding API.

This lesson focuses on how to declare, use, and pass `TypeReference`, while also pointing out its limitations inside generic methods and when types are only known at runtime.

## 1. Why Is Class<T> Not Enough for Generic Types?

For types without generic parameters, `Class<T>` is sufficient:

```java
User user = mapper.readValue(json, User.class);
```

But for a collection:

```java
List<User> users = mapper.readValue(json, List.class);
```

The compiler allows assigning the result because the overload accepting `Class<T>` cannot know the element type of `List`. Jackson sees the raw type `List` and typically creates elements as `LinkedHashMap` when JSON objects are read as `Object`.

JSON example:

```json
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
```

If read with `List.class`, the result may be a `List` containing maps:

```java
List<?> values = mapper.readValue(json, List.class);

Object first = values.get(0);
System.out.println(first.getClass()); // class java.util.LinkedHashMap
```

When casting an element to `User`, the application may encounter a `ClassCastException`:

```java
User user = (User) values.get(0); // Not a User
```

The cause is not missing data in the JSON. The target type was provided incompletely: `List.class` does not carry the `User` information.

### 1.1. Type Erasure in Java

Consider the declarations:

```java
List<User> users = new ArrayList<>();
List<Order> orders = new ArrayList<>();
```

At the bytecode and runtime levels, both variables have the raw class `java.util.List`. Generic parameters help the compiler perform type checking at compile time, but they do not produce two separate runtime classes `List<User>` and `List<Order>`.

Therefore:

```java
users.getClass() == orders.getClass(); // true
```

From an arbitrary list object, Jackson cannot always infer whether its elements should be `User` or `Order`. If an API only receives `List.class`, this information has not been passed to the mapper.

### 1.2. When Do You Need TypeReference?

`TypeReference` is most useful in APIs that require passing the target type via a type argument:

- Reading root collections such as `List<User>` or `Set<Order>`.
- Reading maps with key/value types such as `Map<String, User>`.
- Reading nested generics such as `Map<String, List<Order>>`.
- Reading generic wrappers such as `ApiResponse<User>` or `Page<List<Product>>`.
- Writing helper methods that accept a generic target type without losing metadata.

If Jackson is reading a field already declared as `List<User>` inside a DTO, databind can usually obtain the generic signature of the field/property via reflection. That case does not necessarily require `TypeReference`. The primary need for `TypeReference` arises when the application calls an API at the root and needs to provide the full target type.

## 2. How Does TypeReference Preserve Generic Information?

In Jackson 2.x, the `TypeReference<T>` class resides in the package:

```java
com.fasterxml.jackson.core.type.TypeReference
```

It is an abstract class. The common usage is creating an anonymous subclass:

```java
TypeReference<List<User>> userListType =
        new TypeReference<List<User>>() {};
```

The trailing curly braces are critical. They create an anonymous subclass whose generic superclass is declared as `TypeReference<List<User>>`. The type parameter information is recorded in the subclass's generic signature and can be read by Jackson via reflection.

You can visualize this as:

```text
TypeReference<List<User>>
          |
          | anonymous subclass
          v
anonymous class extends TypeReference<List<User>>
          |
          | generic superclass signature
          v
Jackson extracts List<User>
          |
          v
TypeFactory builds the corresponding JavaType
          |
          v
Deserializer reads List and creates each User element
```

Therefore, the correct syntax is:

```java
new TypeReference<List<User>>() {}
```

Not:

```java
new TypeReference<List<User>>(); // TypeReference is abstract
```

### 2.1. Reading List<User>

Full example:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

List<User> users = mapper.readValue(
        json,
        new TypeReference<List<User>>() {}
);
```

Jackson receives the target type including both the container and the element. Each JSON object in the array is deserialized into a `User` instance, not a `LinkedHashMap`.

If `User` has a valid constructor/setter or creator, the mapper uses the corresponding mechanism to create each element.

### 2.2. Reading Map<String, User>

`TypeReference` is not only for collections. It retains both key and value types:

```java
Map<String, User> usersById = mapper.readValue(
        json,
        new TypeReference<Map<String, User>>() {}
);
```

JSON example:

```json
{
  "u-100": {
    "id": 100,
    "name": "An"
  },
  "u-200": {
    "id": 200,
    "name": "Binh"
  }
}
```

The result is a map with keys of type `String` and values of type `User`.

JSON objects specify field names as strings. If the Java key type is something else, such as `Long`, Jackson needs a corresponding key deserializer to convert the JSON field name into the Java key:

```java
Map<Long, User> usersById = mapper.readValue(
        json,
        new TypeReference<Map<Long, User>>() {}
);
```

Key values must be in a valid convertible format. `TypeReference` passes the desired key type, while the actual conversion capability depends on the key deserializer.

### 2.3. Nested Generic Types

You can nest multiple levels of generics within a single declaration:

```java
Map<String, List<Order>> ordersByCustomer = mapper.readValue(
        json,
        new TypeReference<Map<String, List<Order>>>() {}
);
```

Jackson has enough information to construct:

- An outer `Map`.
- Keys of type `String`.
- Values of type `List<Order>`.
- Each element inside the list deserialized as `Order`.

Another example:

```java
List<Map<String, User>> groupedUsers = mapper.readValue(
        json,
        new TypeReference<List<Map<String, User>>>() {}
);
```

The generic structure in `TypeReference` should match the JSON contract. If the JSON has an array containing objects, use `List<...>`; if the JSON has an object containing dynamic keys, use `Map<String, ...>`.

## 3. Using TypeReference with Generic DTOs

A common scenario is an API returning a parameterized wrapper:

```java
public class ApiResponse<T> {
    private boolean success;
    private T data;
    private String message;

    public ApiResponse() {
    }

    public boolean isSuccess() {
        return success;
    }

    public void setSuccess(boolean success) {
        this.success = success;
    }

    public T getData() {
        return data;
    }

    public void setData(T data) {
        this.data = data;
    }

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        this.message = message;
    }
}
```

If the JSON looks like:

```json
{
  "success": true,
  "message": "ok",
  "data": {
    "id": 10,
    "name": "An"
  }
}
```

You can read it into `ApiResponse<User>`:

```java
ApiResponse<User> response = mapper.readValue(
        json,
        new TypeReference<ApiResponse<User>>() {}
);

User user = response.getData();
```

If `data` is a list:

```java
ApiResponse<List<User>> response = mapper.readValue(
        json,
        new TypeReference<ApiResponse<List<User>>>() {}
);
```

The key point is to declare the entire generic structure completely. If only `ApiResponse.class` is used, the type of `data` is lost; Jackson usually deserializes the inner object into a map or collection without a concrete element type.

Generic wrappers can be nested across multiple levels:

```java
Page<ApiResponse<List<User>>> page = mapper.readValue(
        json,
        new TypeReference<Page<ApiResponse<List<User>>>>() {}
);
```

Every generic level is preserved in the type signature, as long as the concrete types are declared at the point where `TypeReference` is created.

## 4. Using TypeReference with ObjectReader

If the same target type is read repeatedly, you can create an `ObjectReader` once:

```java
ObjectReader userListReader = mapper.readerFor(
        new TypeReference<List<User>>() {}
);

List<User> firstBatch = userListReader.readValue(firstJson);
List<User> secondBatch = userListReader.readValue(secondJson);
```

`ObjectReader` holds the target type and corresponding reading configuration. It is immutable and reusable. This approach is useful when an application reads many payloads sharing the same schema, such as messages from a topic or responses from an API.

You can combine it with reader-specific features:

```java
ObjectReader tolerantReader = mapper.readerFor(
        new TypeReference<List<User>>() {}
).without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

This configuration applies only to the created reader; the original mapper remains unchanged.

## 5. TypeReference and JavaType

`TypeReference` is a convenient API for expressing generic types using Java syntax. Under the hood, Jackson uses `JavaType` to model target types.

For types known when writing code, `TypeReference` is usually the most readable:

```java
List<User> users = mapper.readValue(
        json,
        new TypeReference<List<User>>() {}
);
```

For types only known at runtime, you can use `TypeFactory` to create a `JavaType`:

```java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType userListType = typeFactory.constructCollectionType(
        List.class,
        User.class
);

List<User> users = mapper.readValue(json, userListType);
```

### 5.1. Creating a Nested Map Type with JavaType

```java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType userListType = typeFactory.constructCollectionType(
        List.class,
        User.class
);

JavaType mapType = typeFactory.constructMapType(
        Map.class,
        String.class,
        userListType
);

Map<String, List<User>> result = mapper.readValue(json, mapType);
```

### 5.2. Creating a Generic Wrapper with JavaType

For `ApiResponse<List<User>>`:

```java
TypeFactory typeFactory = mapper.getTypeFactory();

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

Use `JavaType` when the type is assembled from runtime parameters, such as a client receiving an element class from configuration or a generic framework. `TypeReference` cannot guess a class that the program only learns at runtime.

## 6. An Important Limitation in Generic Methods

A common mistake is creating `TypeReference<List<T>>` inside a generic method and expecting Jackson to automatically know the actual `T`:

```java
public static <T> List<T> readList(
        ObjectMapper mapper,
        String json
) throws JsonProcessingException {
    return mapper.readValue(
            json,
            new TypeReference<List<T>>() {}
    );
}
```

This approach **is not guaranteed to preserve the concrete runtime type of T**. The anonymous subclass only retains the generic type that the compiler records at the declaration site. Inside a generic method, `T` is still a type variable that has not been substituted with `User` or `Order` in the generic signature. Because of type erasure, Jackson cannot infer the concrete type from the result expected by the caller.

A common consequence is that elements are read as `Object`, such as JSON objects becoming `LinkedHashMap`.

### 6.1. Passing TypeReference from the Caller

A good approach is to have the caller provide a concrete type token:

```java
public static <T> T read(
        ObjectMapper mapper,
        String json,
        TypeReference<T> targetType
) throws JsonProcessingException {
    return mapper.readValue(json, targetType);
}
```

The caller creates the concrete type:

```java
List<User> users = read(
        mapper,
        json,
        new TypeReference<List<User>>() {}
);

ApiResponse<List<User>> response = read(
        mapper,
        json,
        new TypeReference<ApiResponse<List<User>>>() {}
);
```

The generic helper does not need to guess the type; it receives metadata created by the caller at a site where the concrete type is still known.

### 6.2. Passing Class When the Element Type Is Non-Generic

If the helper only needs to read a single object, it can accept `Class<T>`:

```java
public static <T> T read(
        ObjectMapper mapper,
        String json,
        Class<T> targetClass
) throws JsonProcessingException {
    return mapper.readValue(json, targetClass);
}
```

This suits `User.class`, `Order.class`, `Integer.class`, and classes that do not need generic parameters. It is not enough for `List<User>` or `ApiResponse<User>`.

### 6.3. Passing the Element Class and Building a JavaType

If the helper needs to read a collection and the caller has the element class:

```java
public static <T> List<T> readList(
        ObjectMapper mapper,
        String json,
        Class<T> elementClass
) throws JsonProcessingException {
    JavaType listType = mapper.getTypeFactory()
            .constructCollectionType(List.class, elementClass);

    return mapper.readValue(json, listType);
}
```

This works because the caller passes `User.class` or `Order.class` directly. For complex nested generics, pass a constructed `JavaType` or `TypeReference<T>` from the caller.

## 7. TypeReference Does Not Replace Type Metadata in JSON

`TypeReference` tells Jackson **the target type the application wants to create**. It does not automatically write class information into JSON, nor does it solve every polymorphism case.

For example:

```java
List<Animal> animals = mapper.readValue(
        json,
        new TypeReference<List<Animal>>() {}
);
```

Jackson knows the elements have the declared type `Animal`, but if `Animal` is an abstract class or interface, it still needs to know which implementation to instantiate. In that case, a polymorphic mechanism such as `@JsonTypeInfo` and subtype registration, or a custom deserializer, is required.

For example:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = Dog.class, name = "dog"),
        @JsonSubTypes.Type(value = Cat.class, name = "cat")
})
public abstract class Animal {
}
```

The JSON can carry a type discriminator:

```json
[
  {
    "kind": "dog",
    "name": "Milo"
  },
  {
    "kind": "cat",
    "name": "Luna"
  }
]
```

`TypeReference<List<Animal>>` preserves the collection type and the declared element type; `@JsonTypeInfo` provides the information to choose the concrete subtype. The two mechanisms complement each other.

## 8. TypeReference in Serialization

The most common need for `TypeReference` is deserializing a generic root type. During serialization, Jackson can usually infer the type from the runtime object:

```java
String json = mapper.writeValueAsString(users);
```

However, if you want to explicitly specify a declared root type for the writer to use during serialization, you can create an `ObjectWriter` with `TypeReference`:

```java
ObjectWriter writer = mapper.writerFor(
        new TypeReference<List<User>>() {}
);

String json = writer.writeValueAsString(users);
```

This is meaningful in cases where the declared type affects the chosen serializer, generic content type, or polymorphic handling. You do not need to create a writer with `TypeReference` for every simple list if the runtime type is sufficient and there is no specific declared-type requirement.

## 9. Common Usage Mistakes

**Using a raw class for a collection.** `List.class` does not contain `User`; JSON object elements usually become maps. Use `new TypeReference<List<User>>() {}` or `JavaType`.

**Forgetting the curly braces to create an anonymous subclass.** `new TypeReference<List<User>>()` is invalid because `TypeReference` is abstract. The `{}` pair allows Jackson to read the generic superclass signature.

**Creating a TypeReference with an unresolved T.** `new TypeReference<List<T>>() {}` inside a generic method cannot know the actual type of T on its own. Pass the type token from the caller or build a `JavaType` with the runtime class.

**Assuming TypeReference determines subtypes.** `TypeReference<List<Animal>>` only specifies the declared type; abstract/interface elements still require polymorphic type information or a custom deserializer.

**Confusing generic types with property names.** `TypeReference` preserves Java type structure; it does not change JSON key names. Naming strategies and `@JsonProperty` control property names.

**Assuming TypeReference validates the payload.** It only provides the target type. Data can still have formatting errors, miss business-required fields, or violate validation rules. You need to handle mapping exceptions and validate objects after deserialization.

**Using a mutable or ambiguously shared TypeReference.** `TypeReference` is solely a type token; declare it as a concrete anonymous subclass and do not attempt to mutate or reuse it as a runtime state holder.

## 10. Choosing Between Class, TypeReference, and JavaType

| Scenario | Recommended Option |
|---|---|
| Reading a simple object like `User` | `User.class` |
| Reading `List<User>`, `Map<String, User>` known at compile time | `TypeReference<T>` |
| Reading nested generic wrappers known at compile time | `TypeReference<T>` |
| Building a collection/map from an element class known at runtime | `JavaType` via `TypeFactory` |
| Generic helper receiving a concrete type decided by the caller | Accept `TypeReference<T>` or `JavaType` as a parameter |
| Reading an interface/abstract class with multiple subtypes | Combine target type with polymorphic metadata or a custom deserializer |

Practical rule of thumb: use `Class` for concrete non-generic types; use `TypeReference` for generic types known at compile time; use `JavaType` when types must be assembled from runtime information.

## 11. Conclusion

`TypeReference` solves the limitation of overloads accepting `Class` when the target type has generic parameters. The anonymous subclass retains the generic signature such as `List<User>`, helping Jackson construct the right collection, map, or nested wrapper type and deserialize elements into the proper Java types.

It does not recover an erased type variable inside a generic method and does not determine subtypes for interfaces/abstract classes on its own. When types are only known at runtime, use `TypeFactory` to build a `JavaType`; when writing generic helpers, accept a type token from the caller. Choosing the right target type representation helps Jackson bind accurately and prevents delayed cast errors on the application side.

## References

- [Jackson Core — TypeReference API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/type/TypeReference.html)
- [Jackson Databind — ObjectMapper API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectMapper.html)
- [Jackson Databind — TypeFactory API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/type/TypeFactory.html)
- [Jackson Databind — JavaType API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/JavaType.html)
