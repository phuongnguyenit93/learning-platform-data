# Impact of Type Erasure When Reading List and Map

When reading a single JSON object, we usually pass `Order.class` to Jackson to specify the Java type to create. However, when the data is `List<Order>` or `Map<String, Order>`, passing `List.class` or `Map.class` does not provide enough information about the element type or value type.

The reason lies in **type erasure** in Java Generics. Generic type arguments such as `Order` in `List<Order>` are mainly used for compile-time type checking; at runtime, a normal collection object does not carry full information about whether it is a `List<Order>` or a `List<Customer>`. Jackson needs to be given the target generic type in another way to map the data accurately.

This lesson explains why reading `List` and `Map` with raw classes can produce nested `Map`/`List` structures instead of DTOs, how to use `TypeReference` and `JavaType`, and when to choose each approach.

## 1. How Does Type Erasure Affect Java Generics?

In source code, we can declare:

```java
List<Order> orders;
Map<String, Order> ordersById;
```

The compiler knows `orders` is a list of `Order` and `ordersById` is a map with `String` keys and `Order` values. Because of this, code can call `orders.get(0).getAmount()` without manual casting.

However, Java uses type erasure. At runtime, generic type arguments are not preserved directly on the collection instance. An `ArrayList` object does not store information on its own to distinguish whether it was created from `List<Order>`, `List<Customer>`, or `List<String>`. Similarly, a `HashMap` does not indicate the key/value types used at declaration time.

Therefore, `List.class` only represents the raw type `List`; `Map.class` only represents the raw type `Map`. They cannot express:

```text
List.class  ≠  List<Order>
Map.class   ≠  Map<String, Order>
```

When calling an API that accepts `Class<T>`, you can only pass a `Class` token such as `Order.class`, `List.class`, or `Map.class`. Java does not allow writing `List<Order>.class` because a parameterized generic type is not a class token that can be obtained that way.

## 2. Reading a JSON Array with List.class

Suppose the input JSON contains a list of orders:

```json
[
  {
    "id": "DH-1001",
    "amount": 129.50
  },
  {
    "id": "DH-1002",
    "amount": 250.00
  }
]
```

Java model:

```java
import java.math.BigDecimal;

public record Order(String id, BigDecimal amount) {}
```

If read using a raw class:

```java
ObjectMapper mapper = new ObjectMapper();

List<?> values = mapper.readValue(json, List.class);

Object first = values.get(0);
System.out.println(first.getClass());
```

Jackson knows it needs to create a `List`, but it does not know the elements should be `Order`. For JSON objects without a specific target type, Databind typically creates natural Java structures, such as `LinkedHashMap` for objects, `ArrayList` for arrays, and `String`, `Boolean`, and `Number` types for primitive values.

As a result, the first element in this example is usually a `LinkedHashMap` with key/value pairs like `id` and `amount`, rather than an `Order`.

### 2.1. Why Can the Error Appear Late?

The following code may compile with an unchecked conversion/cast warning depending on how it is written:

```java
@SuppressWarnings("unchecked")
List<Order> orders = (List<Order>) mapper.readValue(json, List.class);

Order first = orders.get(0); // May throw ClassCastException
```

The cast here only casts the collection reference at runtime. It does not iterate through the elements to turn `LinkedHashMap` instances into `Order` instances. When retrieving an element and assigning it to an `Order` variable, the JVM performs a cast on the actual element; if the element is still a `LinkedHashMap`, the code can throw `ClassCastException`.

This is why you should not use an unchecked cast to work around a missing generic type during deserialization. You need to pass the full target type to Jackson from the start.

## 3. Reading a JSON Object with Map.class

The same issue occurs with `Map`.

JSON:

```json
{
  "DH-1001": {
    "id": "DH-1001",
    "amount": 129.50
  },
  "DH-1002": {
    "id": "DH-1002",
    "amount": 250.00
  }
}
```

The application's goal is:

```java
Map<String, Order> ordersById;
```

But if read like this:

```java
Map<?, ?> values = mapper.readValue(json, Map.class);
Object firstValue = values.values().iterator().next();

System.out.println(firstValue.getClass());
```

Jackson only knows the outermost result is a `Map`. Because it has no information that the values are `Order`, each nested JSON object is usually represented as a `LinkedHashMap`. The outer map is typically a `LinkedHashMap`, with JSON field names as keys and the corresponding natural Java types as values.

If you cast the entire result to `Map<String, Order>`, the values do not automatically convert into `Order`. A similar error will appear when the program retrieves a value and uses it as a DTO.

## 4. Using TypeReference to Preserve Generic Information

Jackson provides `TypeReference<T>` to pass a full generic type into data-reading APIs. The common usage is creating an anonymous subclass:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.List;

ObjectMapper mapper = new ObjectMapper();

List<Order> orders = mapper.readValue(
        json,
        new TypeReference<List<Order>>() {}
);
```

`TypeReference` relies on the generic type declared on the anonymous subclass to retain metadata about `List<Order>`. Jackson can read this metadata and build the corresponding internal type description. Therefore, when encountering each JSON object in the array, Databind knows it needs to create an `Order`.

For `Map<String, Order>`, the approach is similar:

```java
Map<String, Order> ordersById = mapper.readValue(
        json,
        new TypeReference<Map<String, Order>>() {}
);
```

Jackson knows the key type is `String` and the value type is `Order`. Each JSON object used as a value will be mapped to an `Order` instead of an untyped `LinkedHashMap`.

### 4.1. Nested Generics

`TypeReference` can also describe multi-level structures, for example:

```java
Map<String, List<Order>> ordersByCustomer = mapper.readValue(
        json,
        new TypeReference<Map<String, List<Order>>>() {}
);
```

In this case, Jackson needs to know all three parts:

- The map key type is `String`.
- The map value type is `List<Order>`.
- The element type inside the list is `Order`.

If only `Map.class` is passed, both the value type and the element type inside the list are missing. In that case, nested object/array levels usually become `Map`/`List` containing natural Java types.

## 5. Using JavaType When Types Are Constructed Dynamically

`TypeReference` is very convenient when the generic type is already known in source code. In some applications, the target type is decided at runtime—for example, a shared helper method receiving an element class as a parameter or a generic structure assembled from configuration. In those cases, Jackson provides `JavaType` and `TypeFactory`.

For example, constructing the type `List<Order>` from type components:

```java
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.List;

ObjectMapper mapper = new ObjectMapper();

JavaType orderType = mapper.getTypeFactory().constructType(Order.class);
JavaType orderListType = mapper.getTypeFactory()
        .constructCollectionType(List.class, orderType);

List<Order> orders = mapper.readValue(json, orderListType);
```

To build `Map<String, List<Order>>`, you can compose the component types:

```java
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.type.TypeFactory;

TypeFactory typeFactory = mapper.getTypeFactory();

JavaType stringType = typeFactory.constructType(String.class);
JavaType orderType = typeFactory.constructType(Order.class);
JavaType orderListType = typeFactory.constructCollectionType(List.class, orderType);
JavaType resultType = typeFactory.constructMapType(
        Map.class,
        stringType,
        orderListType
);

Map<String, List<Order>> result = mapper.readValue(json, resultType);
```

`JavaType` is a type description understood by Jackson, including generic information. It is useful when an application has to assemble the target type from multiple runtime parameters and cannot write a fixed `TypeReference`.

### 5.1. Writing a Reusable Generic Method

A method accepting `Class<T>` is only sufficient for types without generic parameters or when inner generic information is not needed:

```java
public <T> T read(String json, Class<T> targetType) throws IOException {
    return mapper.readValue(json, targetType);
}
```

If you want a shared method to also support `List<Order>` or `Map<String, Order>`, accept `TypeReference<T>` or `JavaType`:

```java
public <T> T read(String json, TypeReference<T> targetType) throws IOException {
    return mapper.readValue(json, targetType);
}
```

When calling it:

```java
List<Order> orders = read(json, new TypeReference<List<Order>>() {});
```

the generic type is preserved in `TypeReference` for Jackson to use. You should not try to create `List<T>.class`, because Java does not provide a class literal for parameterized generic types.

## 6. When Does Type Erasure Not Cause an Issue?

Type erasure does not mean Jackson always loses all generic information. When a generic type is declared in a member signature of a class, Java generally preserves generic metadata in reflection information.

For example:

```java
public class OrderBatch {
    private List<Order> orders;

    public List<Order> getOrders() {
        return orders;
    }

    public void setOrders(List<Order> orders) {
        this.orders = orders;
    }
}
```

When deserializing into `OrderBatch.class`, Jackson introspection can read the `List<Order>` declaration of the `orders` property and map its elements to `Order`. You do not have to pass a separate `TypeReference<List<Order>>` for that property.

The difference lies in how the API is called:

- Reading into `OrderBatch.class`: Jackson can introspect the generic signature of the `orders` property.
- Reading directly into `List.class`: the class token does not contain the `Order` information.

Similarly, if a method takes a `List<Order>` parameter and a framework has access to the method parameter's generic metadata, the framework can pass that type to the converter. But when code directly calls `readValue(json, List.class)`, the generic information is no longer present in the type argument you passed.

## 7. Untyped Data Structures and When to Use Them

Receiving `List<Map<String, Object>>` is not always wrong. Sometimes an application genuinely needs to read flexible JSON whose structure is unknown in advance or wants to process data by field name.

For example:

```java
Map<String, Object> payload = mapper.readValue(
        json,
        new TypeReference<Map<String, Object>>() {}
);

Object eventType = payload.get("eventType");
Object data = payload.get("data");
```

In this case, `Object` is an intentional choice. Nested JSON objects can become `Map`, arrays become `List`, and simple values become their corresponding Java types. The application must check the actual type before casting or accessing deeper fields.

If you want to traverse the JSON tree with a clearer API, consider `JsonNode`:

```java
JsonNode root = mapper.readTree(json);
String eventType = root.path("eventType").asText();
JsonNode data = root.path("data");
```

The tree model preserves the JSON structure as nodes and lets you inspect objects, arrays, missing values, or nulls without defining a DTO beforehand. Once the contract is clear, mapping into a strongly typed DTO usually makes code easier to control.

## 8. Maps Have Both Key and Value Types

For `Map<K, V>`, you must provide both the key type and the value type if they are not natural types that Jackson can infer. JSON objects represent field names as strings, but Jackson can convert those strings into the target key type using an appropriate key deserializer.

Example of a map using an enum as the key:

```java
enum Region {
    NORTH,
    SOUTH
}

Map<Region, Order> ordersByRegion = mapper.readValue(
        json,
        new TypeReference<Map<Region, Order>>() {}
);
```

The JSON needs to have property names matching enum values that Jackson can convert, such as `NORTH` or `SOUTH`. If a key name is invalid, key conversion can fail. Therefore, the generic type of a map matters for keys as well, not just values.

## 9. Common Mistakes When Reading Collections and Maps

### 9.1. Using a Raw Class and Then Casting

```java
List<Order> orders = (List<Order>) mapper.readValue(json, List.class);
```

Casting does not turn `LinkedHashMap` instances into `Order` instances. Use `TypeReference<List<Order>>` or `JavaType`.

### 9.2. Specifying Only the Element Type While Ignoring Nested Generics

For `Map<String, List<Order>>`, providing `Map.class` still leaves out both the list type and the `Order` type. Describe the entire generic structure completely.

### 9.3. Using Object When You Actually Need a DTO

`Map<String, Object>` is convenient for dynamic payloads, but code has to perform runtime type checks manually. If the structure is stable, use a DTO or `TypeReference` so Jackson performs typed mapping.

### 9.4. Confusing Type Errors with Data Errors

Even if you pass the right generic type, if a field has an incompatible value, Jackson can still throw a conversion error. `TypeReference` solves the lack of target type information; it does not make invalid data valid. Business validation still needs to be performed after deserialization.

## 10. Selection Rules

| Scenario | Target Type to Use |
| --- | --- |
| A concrete object such as `Order` | `Order.class` |
| A Java array such as `Order[]` | `Order[].class` |
| `List<Order>` or `Set<Order>` | `TypeReference<List<Order>>` or `JavaType` |
| `Map<String, Order>` | `TypeReference<Map<String, Order>>` or `JavaType` |
| Nested generics such as `Map<String, List<Order>>` | Full `TypeReference` or composed `JavaType` |
| Generic type inside a declared DTO property | Read the DTO with its target class/record; Databind can introspect the property's generic signature |
| Truly dynamic payload without a known DTO | `Map<String, Object>` or `JsonNode` |
| Generic method needing a runtime type | `TypeReference<T>` or `JavaType` |

When reading `List` and `Map`, remember that runtime collections do not retain instance generic arguments. `List.class` only tells Jackson the container type; `Map.class` only tells it the outermost result is a map. To have elements or values become concrete DTOs, pass the full generic type using `TypeReference` or `JavaType`. This prevents data from being mapped into dynamic structures and avoids delayed cast errors when the program accesses the elements.
