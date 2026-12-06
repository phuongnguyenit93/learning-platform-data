# Checking Result Types Instead of Relying on Unsafe Casts

When reading JSON with Jackson, an application usually knows the desired data type in advance: a `User`, a `List<Order>`, or a `Map<String, List<Product>>`. If you simply ask Jackson to return `Object` and cast it, the code may compile while errors only surface at runtime, sometimes far from where the data was read.

Java also has type erasure: generic information like `List<User>` does not exist completely as a `Class` at runtime. Thus, passing `List.class` to Jackson only indicates the result is a List, not that each element must be `User`. To map generic types accurately and inspect results safely, provide full type information to Jackson and use appropriate type checks.

The examples in this article use Jackson 2.x with the `com.fasterxml.jackson` package. When using a different Jackson major version, refer to the corresponding APIs.

## 1. Why Is Direct Casting Unsafe?

Consider this code:

```java
Object result = mapper.readValue(json, Object.class);
User user = (User) result;
```

When the target is `Object.class`, Jackson typically picks natural Java types for JSON:

| JSON | Java Type Usually Received |
|---|---|
| Object `{...}` | `Map` (usually `LinkedHashMap`) |
| Array `[...]` | `List` (usually `ArrayList`) |
| String | `String` |
| Integer number | `Integer`, `Long`, or numeric type fitting value/configuration |
| Decimal number | `Double` or numeric type matching configuration |
| Boolean | `Boolean` |
| `null` | `null` |

If the JSON is an object, `result` may be a `LinkedHashMap`, so casting to `User` will throw `ClassCastException`.

Another variant that looks reasonable but remains unsafe:

```java
List<User> users = (List<User>) mapper.readValue(json, List.class);
```

Jackson is only asked to create a raw `List`. The elements inside are usually `LinkedHashMap`; the `List<User>` cast does not check each element because generic types are erased at runtime. The error may appear later when the application retrieves an element and treats it as `User`.

```java
User first = users.get(0); // ClassCastException may occur here
```

It is important to distinguish two questions:

1. Is the outer object a `List`?
2. Is every element inside truly a `User`?

`List.class` only answers the first question.

## 2. Passing `Class<T>` When the Target Type Is a Concrete Class

If the result type does not need generic parameters, pass `Class<T>` directly to `readValue()`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

User user = mapper.readValue(json, User.class);
```

Jackson knows the target is `User`, so it creates a `User` object and maps JSON properties to corresponding properties. The return type of this overload is also `T`, allowing the compiler to type-check at the call site.

You can write a reusable method for concrete classes:

```java
public <T> T read(String json, Class<T> targetType) throws IOException {
    return mapper.readValue(json, targetType);
}
```

Usage:

```java
User user = read(json, User.class);
Product product = read(productJson, Product.class);
```

`Class<T>` works for `User`, `Product`, `String`, `Order[]`, or types that do not need to retain generic arguments. It cannot fully represent `List<User>` or `ApiResponse<User>` because `List<User>.class` and `ApiResponse<User>.class` are not valid Java syntax.

## 3. Using `TypeReference<T>` to Preserve Generic Information

Jackson provides `TypeReference<T>` to record generic types through the generic superclass of an anonymous subclass. This is the common approach when the target is a collection or nested type.

### 3.1. Reading `List<User>`

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.List;

ObjectMapper mapper = new ObjectMapper();

List<User> users = mapper.readValue(
        json,
        new TypeReference<List<User>>() {}
);
```

The expression `new TypeReference<List<User>>() {}` creates an anonymous subclass with a concrete generic declaration. Jackson reads `List<User>` from the type information retained in the superclass, enabling it to deserialize each element as `User` instead of an arbitrary map.

### 3.2. Reading `Map<String, User>`

```java
Map<String, User> usersById = mapper.readValue(
        json,
        new TypeReference<Map<String, User>>() {}
);
```

Jackson knows keys are `String` and values are `User`. For a JSON object, each property value is mapped to a `User`.

### 3.3. Reading Nested Generic Types

`TypeReference` can describe multiple generic levels:

```java
Map<String, List<Order>> ordersByCustomer = mapper.readValue(
        json,
        new TypeReference<Map<String, List<Order>>>() {}
);
```

The result has static type `Map<String, List<Order>>`; elements of each list are instantiated as `Order`.

Another example is a response wrapper:

```java
ApiResponse<User> response = mapper.readValue(
        json,
        new TypeReference<ApiResponse<User>>() {}
);
```

For Jackson to map the wrapper, the `ApiResponse<T>` class must have properties and constructors/setters matching the JSON structure. `TypeReference` provides the `T = User` information for deserialization.

## 4. Do Not Blindly Create `TypeReference<T>` Inside a Generic Method

An easy mistake to make is writing a helper like this:

```java
public <T> List<T> readList(String json) throws IOException {
    return mapper.readValue(json, new TypeReference<List<T>>() {});
}
```

At a glance, the code looks like it keeps `T`, but where the anonymous subclass is created, `T` is still an erased type variable. Jackson cannot infer whether the caller actually wants `List<User>` or `List<Order>` from `T` alone.

The solution is to pass the type token from the caller into the helper:

```java
public <T> List<T> readList(
        String json,
        TypeReference<List<T>> targetType) throws IOException {
    return mapper.readValue(json, targetType);
}
```

The caller supplies the concrete type:

```java
List<User> users = readList(
        json,
        new TypeReference<List<User>>() {}
);

List<Order> orders = readList(
        orderJson,
        new TypeReference<List<Order>>() {}
);
```

Rule to remember: a generic helper does not automatically know the concrete runtime type of `T`. Callers must pass observable type information, typically via `Class<T>`, `TypeReference<T>`, or `JavaType`.

## 5. Using `JavaType` When Target Types Are Built Dynamically

`TypeReference` is convenient for types known when writing code. When the target type is decided at runtime, you can use `JavaType` and `TypeFactory`.

### 5.1. Creating a Collection Type

```java
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.type.TypeFactory;

TypeFactory typeFactory = mapper.getTypeFactory();
JavaType usersType = typeFactory.constructCollectionType(List.class, User.class);

List<User> users = mapper.readValue(json, usersType);
```

`constructCollectionType()` creates a collection type description with element type `User`. The `readValue()` overload accepts `JavaType`, so Jackson still knows the element type even though Java has no `List<User>.class`.

### 5.2. Creating a Map Type Whose Values Are Collections

```java
JavaType orderListType = typeFactory.constructCollectionType(List.class, Order.class);

JavaType ordersByCustomerType = typeFactory.constructMapType(
        Map.class,
        typeFactory.constructType(String.class),
        orderListType
);

Map<String, List<Order>> ordersByCustomer =
        mapper.readValue(json, ordersByCustomerType);
```

Each type layer is constructed separately: the list type for `Order`, then the map type with `String` keys and that list as values. This is useful when part of the type comes from configuration, a registry, or runtime metadata.

### 5.3. Creating a Generic Wrapper Type

Suppose an API returns:

```json
{
  "success": true,
  "data": {
    "id": 10,
    "name": "An"
  }
}
```

Java wrapper:

```java
public class ApiResponse<T> {
    private boolean success;
    private T data;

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
}
```

Creating `JavaType` for `ApiResponse<User>`:

```java
JavaType responseType = mapper.getTypeFactory()
        .constructParametricType(ApiResponse.class, User.class);

ApiResponse<User> response = mapper.readValue(json, responseType);
User user = response.getData();
```

For nested types, you can pass another `JavaType` as a generic parameter:

```java
JavaType userListType = mapper.getTypeFactory()
        .constructCollectionType(List.class, User.class);

JavaType responseOfUsersType = mapper.getTypeFactory()
        .constructParametricType(ApiResponse.class, userListType);

ApiResponse<List<User>> responseOfUsers =
        mapper.readValue(json, responseOfUsersType);
```

`JavaType` is a type descriptor managed by Jackson. It preserves collection element, map key/value, and generic parameter information that a single `Class<?>` cannot represent.

## 6. Choosing Between `Class<T>`, `TypeReference<T>`, and `JavaType`

| How Type Is Passed | Suitable When | Example |
|---|---|---|
| `Class<T>` | Concrete type needing no generic arguments | `User.class` |
| `TypeReference<T>` | Generic type known when writing code | `new TypeReference<List<User>>() {}` |
| `JavaType` | Need to build dynamic or multi-level types from runtime metadata | `constructCollectionType(...)` |

Do not pick `Object.class` simply because you do not know how to pass a generic type. If the response schema is known, describe it completely to Jackson. If the shape is genuinely unknown, read into `JsonNode` and inspect the structure before deciding how to map.

## 7. Safe Runtime Type Checking with `Class.isInstance()` and `Class.cast()`

Sometimes an application receives an object from a generic API or a library returning `Object`. If you need to verify the runtime type, check it before using it:

```java
Object value = someApiCall();

if (!User.class.isInstance(value)) {
    throw new IllegalArgumentException("Expected User result");
}

User user = User.class.cast(value);
```

`Class.isInstance(value)` checks whether the object is an instance of the type represented by `Class`. `Class.cast(value)` performs a checked cast and throws `ClassCastException` right at the cast site if the type does not match.

In modern Java code, you can use pattern matching for `instanceof`:

```java
if (value instanceof User user) {
    System.out.println(user.getName());
} else {
    throw new IllegalArgumentException("Expected User result");
}
```

With Jackson, a better approach is usually to pass `User.class` directly to `readValue()` so Jackson creates the right type from the beginning. Runtime checks are useful when the type is only known after receiving a result from a generic API.

### 7.1. Checking a Collection Only Verifies the Outer Collection Type

Java does not allow:

```java
if (value instanceof List<User>) { // Invalid due to type erasure
    // ...
}
```

You can check the raw container:

```java
if (!(value instanceof List<?> list)) {
    throw new IllegalArgumentException("Expected a list");
}
```

However, `List<?>` only states that it is a list with elements of an unknown type. If you need to verify every element is a `User`, you must iterate:

```java
List<User> users = new ArrayList<>();

for (Object item : list) {
    if (item == null || !User.class.isInstance(item)) {
        throw new IllegalArgumentException("List contains a non-User value");
    }
    users.add(User.class.cast(item));
}
```

The example above actively rejects null elements. If the business rules allow nulls, specify that explicitly and handle them separately rather than accidentally skipping them.

Manual iteration and checking is a defensive measure when data has already been created from a source without type metadata. With JSON, use `TypeReference<List<User>>` or `JavaType` so Jackson deserializes the right element type from the start.

## 8. Using `ObjectReader` When Reusing Target Types

If reading the same type multiple times, you can create an `ObjectReader` from the mapper:

```java
import com.fasterxml.jackson.databind.ObjectReader;

ObjectReader userListReader = mapper.readerFor(
        new TypeReference<List<User>>() {}
);

List<User> users1 = userListReader.readValue(json1);
List<User> users2 = userListReader.readValue(json2);
```

Or using `JavaType`:

```java
ObjectReader responseReader = mapper.readerFor(responseType);
ApiResponse<User> response = responseReader.readValue(json);
```

`ObjectReader` is an immutable read-configuration object suited for reuse with a target type or a set of read settings. It avoids passing `TypeReference`/`JavaType` at every call site.

## 9. `convertValue()` Also Needs a Concrete Target Type

`convertValue()` converts an existing Java value to a target type through Jackson's databinding mechanism. It is useful when existing data is a `Map`, another POJO, or a data tree that needs to be converted into a DTO.

```java
Map<String, Object> raw = Map.of(
        "id", 10,
        "name", "An"
);

User user = mapper.convertValue(raw, User.class);
```

For generic collections:

```java
List<User> users = mapper.convertValue(
        rawList,
        new TypeReference<List<User>>() {}
);
```

Or:

```java
List<User> users = mapper.convertValue(rawList, usersType);
```

Do not cast the result of `convertValue()` to an undescribed generic type. Passing an explicit target type lets Jackson convert each element into the desired type.

Note that `convertValue()` is not a replacement for every serialize-then-deserialize case. It does not produce intermediate JSON text in the way its name might lead readers to assume; it uses Databind's internal conversion mechanism. Mapping errors are typically surfaced via `IllegalArgumentException` with a root cause related to mapping.

## 10. Data Without a Fixed Schema: Use `JsonNode` Before Choosing a Type

If JSON has multiple shapes and the result type depends on a discriminator, you can read it into a JSON tree and inspect it first:

```java
import com.fasterxml.jackson.databind.JsonNode;

JsonNode root = mapper.readTree(json);
JsonNode typeNode = root.path("type");

if (!typeNode.isTextual()) {
    throw new IllegalArgumentException("Missing textual type field");
}

switch (typeNode.asText()) {
    case "user" -> {
        User user = mapper.treeToValue(root, User.class);
        // Handle user
    }
    case "order" -> {
        Order order = mapper.treeToValue(root, Order.class);
        // Handle order
    }
    default -> throw new IllegalArgumentException("Unsupported payload type");
}
```

Here, the application actively selects one of the allowed types. `treeToValue()` still accepts a concrete target class. This is useful when working with webhooks or messages that have a set of predefined variants.

Do not enable broad default typing or allow JSON to arbitrarily specify Java class names for Jackson to instantiate. External data must not be allowed to dictate any loadable class. If polymorphic deserialization is needed, restrict subtypes with an allowlist and configure an appropriate `PolymorphicTypeValidator` for your version.

## 11. Handling Mapping Errors and Result Type Errors

When the target type does not match the JSON structure, Jackson may throw exceptions such as `MismatchedInputException`, `InvalidDefinitionException`, or a specific `JsonMappingException`. These help pinpoint where in the data tree the error occurred.

Example:

```java
try {
    List<User> users = mapper.readValue(
            json,
            new TypeReference<List<User>>() {}
    );
} catch (JsonMappingException ex) {
    // Log the property/index path provided by Jackson.
    throw new IllegalArgumentException("Response does not match List<User>", ex);
}
```

Common scenarios:

| Symptom | Possible Cause |
|---|---|
| `ClassCastException` after deserialization | Read as `Object` or raw collection and cast at the usage site |
| List elements are `LinkedHashMap` | Used `List.class` instead of passing `TypeReference<List<User>>` or `JavaType` |
| Cannot create generic wrapper | Did not provide generic parameter for `ApiResponse<T>` |
| `MismatchedInputException` | JSON shape or value type does not fit the target type |
| `InvalidDefinitionException` | Jackson cannot find a way to construct/map the target type under current config |
| Generic helper returns unexpected type | Type variable erased; helper created `TypeReference<T>` without caller's concrete type |

Do not catch `Exception` and guess-cast again. Record the expected target type, JSON path, and root cause. For external data, turn mapping errors into controlled responses; do not expose internal stack traces to clients.

## 12. Comprehensive Example: Client Reading an API Response with a Generic Wrapper

Suppose an API returns a list of users inside a wrapper:

```json
{
  "success": true,
  "data": [
    {"id": 1, "name": "An"},
    {"id": 2, "name": "Binh"}
  ]
}
```

Models:

```java
public class User {
    private long id;
    private String name;

    public User() {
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
}

public class ApiResponse<T> {
    private boolean success;
    private T data;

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
}
```

Reading the response:

```java
ApiResponse<List<User>> response = mapper.readValue(
        json,
        new TypeReference<ApiResponse<List<User>>>() {}
);

if (!response.isSuccess()) {
    throw new IllegalStateException("Remote API reported failure");
}

List<User> users = response.getData();
```

Jackson receives the complete nested type, so `data` is created as `List<User>`. The application still needs to check the meaning of `success`, nullability of `data`, and business rules for each user. Type-safe deserialization ensures structural types are mapped; it does not prove every value is business-valid.

## 13. Practical Rules

- For a concrete class, pass `User.class` or the corresponding type to `readValue()`.
- For collections or generic wrappers, use `TypeReference<T>` with concrete generic arguments.
- When target types are built from runtime information, use `JavaType` and `TypeFactory`.
- When writing generic helpers, accept `Class<T>`, `TypeReference<T>`, or `JavaType` from the caller; do not create `TypeReference<T>` internally expecting Java to retain an erased type.
- Do not cast a raw `List` to `List<User>`; `instanceof List<?>` also does not verify element types.
- If you must accept a dynamic object, check with `Class.isInstance()`/`Class.cast()` or inspect every element before use.
- If JSON has multiple known shapes, read `JsonNode`, inspect the discriminator, and select the target type from an allowlist.
- Do not let external data arbitrarily choose Java classes to deserialize.

## 14. Conclusion

Unsafe casts merely delay errors until runtime and often mask the fact that Jackson instantiated the wrong data type from the start. Describe the full target type when deserializing: use `Class<T>` for concrete types, `TypeReference<T>` for known generics, and `JavaType` for dynamically built types. When genuinely receiving an object of unknown type, verify it with Java's type-checking APIs before using it. This approach lets the compiler, Jackson, and runtime checks work together to protect the application's data-type boundaries.
