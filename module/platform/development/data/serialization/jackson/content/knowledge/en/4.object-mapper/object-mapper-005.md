# Creating ObjectReader by Target Data Type

When reading JSON, Jackson needs to know which Java type the input data should be mapped to. The target type determines how Jackson instantiates the object, converts each property, handles collections, and selects deserializers. For read operations that require dedicated configuration or are executed repeatedly, `ObjectMapper` provides `readerFor(...)` to create an `ObjectReader` bound to a target data type.

`ObjectReader` is a pre-configured reader object. It holds the target Java type and corresponding deserialization configuration, and can then be reused across different JSON sources. This is particularly useful when the same kind of data is read repeatedly or when a data stream requires its own read policy.

## 1. Why Does ObjectReader Need a Target Data Type?

JSON only has a handful of basic structural types: object, array, string, number, boolean, and null. A JSON object does not inherently carry enough information for Jackson to know which Java class it must become.

Example JSON:

```json
{
  "id": 101,
  "name": "An",
  "active": true
}
```

To convert this content into a Java object, Jackson needs a target type, such as `User.class`:

```java
User user = mapper.readValue(json, User.class);
```

In the call above, `ObjectMapper` both accepts the target type and executes the read operation. If you want to retain that read configuration for reuse, you can split it into two steps:

```java
ObjectReader userReader = mapper.readerFor(User.class);

User user = userReader.readValue(json);
```

`readerFor(User.class)` creates a reader aware that the target type is `User`. When `readValue(...)` is called, the reader uses the selected type to ask Jackson to locate the matching deserializer and map the JSON into a `User` object.

The target type affects more than just the type of the receiving variable. It also affects how Jackson handles nested structures, element types inside collections, constructors or factory methods, annotations, custom deserializers, and polymorphic metadata declared on the Java type.

## 2. Creating ObjectReader with Class<T>

For a concrete Java type, the most direct approach is passing `Class` to `readerFor(...)`.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;

ObjectMapper mapper = new ObjectMapper();

ObjectReader userReader = mapper.readerFor(User.class);
```

Example of a simple model:

```java
public record User(Long id, String name, boolean active) {
}
```

Reading multiple JSON inputs with the same reader:

```java
String firstJson = """
        {"id": 101, "name": "An", "active": true}
        """;

String secondJson = """
        {"id": 102, "name": "Binh", "active": false}
        """;

User first = userReader.readValue(firstJson);
User second = userReader.readValue(secondJson);
```

The reader retains the same `User` target type for both reads. Each `readValue` call takes its own JSON source and produces an independent result.

`readerFor(Class<T>)` is appropriate for types that do not require generic type parameters at runtime, for example:

```java
ObjectReader orderReader = mapper.readerFor(Order.class);
ObjectReader eventReader = mapper.readerFor(Event.class);
ObjectReader settingsReader = mapper.readerFor(ApplicationSettings.class);
```

There is no need to create an `ObjectReader` for every single read if the operation appears only once and has no special configuration. `mapper.readValue(json, User.class)` remains the concise API for that case. A reader shines when the target type or read policy is reused repeatedly.

## 3. Creating ObjectReader for Generic Types with TypeReference

Java uses type erasure: at runtime, generic type argument information of an expression like `List<User>` is not preserved in a `Class` object. Thus, you cannot write `List<User>.class`.

If you pass only `List.class`, Jackson knows the result is a list, but does not know the concrete type of each element. By default, JSON objects inside the list may be mapped to `Map` instead of `User`.

### 3.1. Reading List<User>

Jackson provides `TypeReference` to preserve generic type information via an anonymous subclass:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectReader;

ObjectReader<List<User>> usersReader = mapper.readerFor(
        new TypeReference<List<User>>() { }
);

String json = """
        [
          {"id": 101, "name": "An", "active": true},
          {"id": 102, "name": "Binh", "active": false}
        ]
        """;

List<User> users = usersReader.readValue(json);
```

Here, `TypeReference<List<User>>` retains both the `List` collection type and the `User` element type. Jackson has enough information to create a list of `User` objects.

You can write this more briefly by passing `TypeReference` directly to the mapper:

```java
List<User> users = mapper.readValue(
        json,
        new TypeReference<List<User>>() { }
);
```

Both ways supply generic type information to Jackson. Using `ObjectReader` is convenient when you want to keep the target type and read configuration for reuse.

### 3.2. Reading Map<String, User>

`TypeReference` also handles parameterized map types:

```java
ObjectReader userMapReader = mapper.readerFor(
        new TypeReference<Map<String, User>>() { }
);

String json = """
        {
          "primary": {"id": 101, "name": "An", "active": true},
          "backup": {"id": 102, "name": "Binh", "active": false}
        }
        """;

Map<String, User> usersByRole = userMapReader.readValue(json);
```

The target type clearly specifies `String` keys and `User` values. If only `Map.class` were used, Jackson would lack concrete value type info and typically produce nested maps for the JSON objects.

### 3.3. Reading Application-Defined Generic Types

Suppose an API returns a parameterized wrapper:

```java
public record ApiResponse<T>(T data, String requestId) {
}
```

You can create a reader for `ApiResponse<User>`:

```java
ObjectReader responseReader = mapper.readerFor(
        new TypeReference<ApiResponse<User>>() { }
);

ApiResponse<User> response = responseReader.readValue(responseJson);
```

For more deeply nested generics, `TypeReference` still preserves the complete generic structure that Java cannot represent with a regular `Class` object.

## 4. Creating ObjectReader with JavaType

`JavaType` is Jackson's type model. It can represent ordinary Java types, generic types, collections, maps, and nested parameterized types. You can construct a `JavaType` via `TypeFactory` and pass it to `readerFor(JavaType)`.

### 4.1. Constructing JavaType for a Collection

```java
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.ObjectReader;

JavaType usersType = mapper.getTypeFactory()
        .constructCollectionType(List.class, User.class);

ObjectReader<List<User>> usersReader = mapper.readerFor(usersType);
```

`constructCollectionType(...)` accepts the collection class and the element type. This is useful when the element type is determined at runtime or assembled from configuration metadata.

### 4.2. Constructing JavaType for a Map

```java
JavaType userMapType = mapper.getTypeFactory()
        .constructMapType(Map.class, String.class, User.class);

ObjectReader<Map<String, User>> userMapReader = mapper.readerFor(userMapType);
```

Here, Jackson knows the target structure is `Map<String, User>`. For more complex maps, `TypeFactory` can also accept `JavaType` for key and value to compose previously constructed types.

### 4.3. Constructing Nested Types

For example, reading `Map<String, List<User>>`:

```java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType userListType = typeFactory.constructCollectionType(
        List.class,
        User.class
);

JavaType groupedUsersType = typeFactory.constructMapType(
        Map.class,
        typeFactory.constructType(String.class),
        userListType
);

ObjectReader groupedUsersReader = mapper.readerFor(groupedUsersType);

Map<String, List<User>> groupedUsers = groupedUsersReader.readValue(json);
```

Building from the inside out expresses the structure accurately: first construct the `List<User>` type, then use it as the value type of `Map<String, ...>`. `JavaType` is particularly helpful when the generic structure is only known at runtime.

### 4.4. Choosing Between Class, TypeReference, and JavaType

| Target Type | Suitable Reader Creation |
|---|---|
| `User` | `mapper.readerFor(User.class)` |
| `List<User>` known at compile time | `mapper.readerFor(new TypeReference<List<User>>() {})` |
| `Map<String, User>` known at compile time | `mapper.readerFor(new TypeReference<Map<String, User>>() {})` |
| `List<User>` dynamically composed at runtime | Build `JavaType` with `TypeFactory`, then call `readerFor(javaType)` |
| Nested generic type configured from metadata | Build component `JavaType` instances and combine into the outer type |

Choose the API that expresses the target type most clearly. There is no need to convert every simple type to `JavaType`; `Class<T>` is more readable when no generics are involved.

## 5. How Does the Target Type Affect Deserialization?

When `ObjectReader` receives a target type, Jackson uses that information to select deserializers and process the JSON structure.

### 5.1. Property Mapping

For a `User` type, Jackson looks up deserializable properties based on constructors, record components, setters, accessible fields, matching getters, and annotations according to configuration. For example:

```java
public class Customer {
    private Long customerId;
    private String fullName;

    @JsonCreator
    public Customer(
            @JsonProperty("id") Long customerId,
            @JsonProperty("name") String fullName
    ) {
        this.customerId = customerId;
        this.fullName = fullName;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public String getFullName() {
        return fullName;
    }
}
```

A reader created for `Customer.class` uses the type's metadata and annotations to map the JSON:

```java
ObjectReader customerReader = mapper.readerFor(Customer.class);

Customer customer = customerReader.readValue(
        "{\"id\": 10, \"name\": \"Lan\"}"
);
```

JSON property names do not have to match Java field names if the model defines mapping rules such as `@JsonProperty`.

### 5.2. Element Types in Collections

For a JSON array, the target type determines the type of each element:

```json
[
  {"id": 101, "name": "An", "active": true},
  {"id": 102, "name": "Binh", "active": false}
]
```

- A reader typed as `List<User>` creates `User` elements.
- A reader that only knows `List.class` typically creates generic object elements like `LinkedHashMap`.

This difference might not show immediately when printing data, but will surface when code invokes `User`-specific methods or casts elements.

### 5.3. Target Type and Polymorphism

If the target type is a parent type or interface, Jackson needs rules to determine the actual subtype. Applications can declare subtypes and polymorphic metadata using `@JsonTypeInfo`, `@JsonSubTypes`, or corresponding subtype configuration.

For example:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
})
public interface Payment {
}

public record CardPayment(String cardNumber) implements Payment {
}

public record CashPayment(String receiptCode) implements Payment {
}
```

Creating a reader by the contract type `Payment`:

```java
ObjectReader paymentReader = mapper.readerFor(Payment.class);

Payment payment = paymentReader.readValue(
        "{\"kind\":\"card\",\"cardNumber\":\"****1234\"}"
);
```

The JSON carries the `kind` field so Jackson selects the registered subtype. The reader still declares `Payment` as the target type, while the actual object type is resolved from the polymorphic metadata. When reading untrusted data, only configure permitted subtypes; do not broadly enable default typing arbitrarily.

## 6. Configuring ObjectReader After Selecting the Target Type

After specifying the target type, you can configure additional deserialization policies directly on the reader. Configuration methods return a new reader, so multiple variants can be created for the same Java type.

For instance, a partner source may add properties that the current model does not yet use:

```java
ObjectReader partnerUserReader = mapper.readerFor(User.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

User user = partnerUserReader.readValue(partnerJson);
```

Another source might need single-value-as-array handling enabled:

```java
ObjectReader flexibleUsersReader = mapper.readerFor(
        new TypeReference<List<User>>() { }
).with(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY);
```

These features apply only to the created reader. Other readers can keep the default policy or use a different one.

You can attach attributes so custom deserializers or processing components can read contextual data:

```java
ObjectReader tenantReader = mapper.readerFor(User.class)
        .withAttribute("tenant", tenantId);
```

Attributes do not automatically alter the model or property mapping. They simply provide context to deserialization components designed to read that attribute.

Other common configurations include:

- `with(...)` and `without(...)` to enable or disable `DeserializationFeature`.
- `withView(...)` to select a JSON View during deserialization.
- `with(InjectableValues)` to supply injected values for configured properties or creators.
- `with(schema)` to attach a schema supported by the format/parser.
- `forType(...)` to create a new reader with a different target type.

Configure readers where the processing component is initialized, then reuse the finalized reader. Do not mutate the shared `ObjectMapper` per request just to accommodate a specific read case.

## 7. Using ObjectReader to Read from Multiple Data Sources

Once a reader is created with a target type, it can read from various input sources supported by Jackson, such as `String`, byte array, `File`, `InputStream`, `Reader`, or `JsonParser`.

```java
ObjectReader userReader = mapper.readerFor(User.class);

User fromString = userReader.readValue(jsonString);
User fromBytes = userReader.readValue(jsonBytes);
User fromFile = userReader.readValue(jsonFile);
User fromStream = userReader.readValue(inputStream);
```

The variables in the example represent their respective input sources. In real code, resource closing must be managed according to application ownership. If the application opens an `InputStream` or `Reader`, it should normally close them via try-with-resources. Do not arbitrarily close a resource managed by the caller or framework.

When you already have a `JsonParser`, the reader can read from that parser:

```java
try (JsonParser parser = mapper.getFactory().createParser(jsonString)) {
    User user = userReader.readValue(parser);
}
```

Reading from a parser is useful when the application needs streaming-level control, partial JSON stream processing, or integration with a token pipeline. The reader still dictates the target Java type.

### 7.1. Reading a Single Root Value vs. Multiple Sequential Values

`readValue(...)` is typically used to read one root JSON value into one object. If the input is a sequence of multiple consecutive JSON values, use `readValues(...)` to obtain a `MappingIterator<T>`:

```java
ObjectReader eventReader = mapper.readerFor(Event.class);

try (JsonParser parser = mapper.getFactory().createParser(eventStream)) {
    MappingIterator<Event> events = eventReader.readValues(parser);

    while (events.hasNextValue()) {
        Event event = events.nextValue();
        process(event);
    }
}
```

`readValues(...)` is suited for multiple consecutive root values. If the input JSON is a single array and the goal is to produce `List<Event>`, use a reader with target type `List<Event>` rather than confusing the two scenarios.

## 8. Changing the Target Type with forType

When you already have a reader and want to create another reader for a new target type, use `forType(...)`:

```java
ObjectReader baseReader = mapper.reader();

ObjectReader userReader = baseReader.forType(User.class);
ObjectReader orderReader = baseReader.forType(Order.class);
```

`forType(...)` returns a new reader. It is handy when a common read configuration is built upfront and then applied to multiple target types. In simple code, `mapper.readerFor(User.class)` is often clearer because it states both the mapper and the target type in a single expression.

Do not mistake `forType(...)` for mutating the current reader's type. The original reader retains its initial configuration and target type.

## 9. Distinguishing readerFor and readerForUpdating

`readerFor(User.class)` instructs Jackson to instantiate a new object from JSON. By contrast, `readerForUpdating(existingUser)` creates a reader intended to update an already existing object.

```java
User existingUser = new User(101L, "An", true);

ObjectReader updateReader = mapper.readerForUpdating(existingUser);

updateReader.readValue("{\"name\":\"An Nguyen\"}");
```

The two APIs have different purposes:

| API | Purpose |
|---|---|
| `readerFor(User.class)` | Deserialize into a new object of type `User` |
| `readerForUpdating(existingUser)` | Deserialize and update the provided object according to Jackson's update rules |

Do not use `readerForUpdating` simply out of a desire to reuse a reader. If the requirement is to create a new object from each JSON payload, use `readerFor(...)`. Object updating can have specific semantics for collections, null properties, and nested structures; understand that behavior thoroughly before applying it to business data.

## 10. Reusing ObjectReader and Thread Safety

`ObjectReader` is an immutable configuration object and is safe for concurrent use across multiple threads. Configuration calls like `with`, `without`, and `forType` return new instances without modifying the original reader.

Example holding a reader in a service:

```java
public class UserJsonService {
    private final ObjectReader userReader;

    public UserJsonService(ObjectMapper mapper) {
        this.userReader = mapper.readerFor(User.class)
                .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
    }

    public User parse(String json) throws JsonProcessingException {
        return userReader.readValue(json);
    }
}
```

Multiple requests can call `parse(...)` concurrently because the reader holds no result state from previous reads. Each read creates its own processing context.

The crucial condition is that the underlying mapper must be fully configured before use begins. `ObjectReader` immutability does not make subsequent mutations to a shared mapper safe. Register modules, configure serializers/deserializers, and set global features during application startup.

## 11. Common Mistakes When Choosing a Target Type

### 11.1. Using List.class for List<User>

```java
// Loses element type information.
ObjectReader reader = mapper.readerFor(List.class);
```

Jackson only knows the result is a list. For JSON objects inside, elements typically become `LinkedHashMap` instead of `User`. Use `TypeReference<List<User>>` or `JavaType`.

### 11.2. Choosing the Wrong Root Type for the JSON Structure

If the JSON root is an array while the reader is created for `User.class`, Jackson cannot treat the entire array as a single `User`. Likewise, a JSON object root cannot be read directly into `List<User>` without a matching structure.

Identify the JSON root shape before choosing the target type:

| JSON Root | Common Target Types |
|---|---|
| Object `{...}` | `User.class`, `Order.class`, `ApiResponse<User>` |
| Array `[...]` | `List<User>`, `User[]` |
| Object whose values are objects | `Map<String, User>` |
| Object whose values are arrays | `Map<String, List<User>>` |

### 11.3. Using Raw Types That Erase Generic Types

`List.class`, `Map.class`, or `ApiResponse.class` do not carry full generic parameters. If code relies on concrete element, value, or payload types, provide `TypeReference` or `JavaType`.

### 11.4. Assuming the Reader Enforces All Business Rules

A reader only performs deserialization according to Jackson configuration. Successfully converting JSON into `User` does not mean the data satisfies business rules such as valid email format, age within range, or proper access permissions. Those rules must be enforced at the appropriate validation/domain/service layer.

### 11.5. Confusing Target Type with Source Type

`readerFor(...)` takes the Java type the application wants to produce, not the type of the JSON source. The source may be `String`, `File`, or `InputStream`, while the target type may be `User`, `List<User>`, or `Map<String, User>`.

## 12. Comprehensive Example: JSON Readers for Multiple Data Types

An integration component may receive multiple payload types. Instead of repeating type construction and reader configuration in every method, create the readers once in the constructor:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;

import java.io.IOException;
import java.util.List;
import java.util.Map;

public class PartnerJsonReaders {
    private final ObjectReader userReader;
    private final ObjectReader usersReader;
    private final ObjectReader usersByCodeReader;

    public PartnerJsonReaders(ObjectMapper mapper) {
        this.userReader = mapper.readerFor(User.class);

        this.usersReader = mapper.readerFor(
                new TypeReference<List<User>>() { }
        );

        this.usersByCodeReader = mapper.readerFor(
                new TypeReference<Map<String, User>>() { }
        );
    }

    public User readUser(String json) throws IOException {
        return userReader.readValue(json);
    }

    public List<User> readUsers(String json) throws IOException {
        return usersReader.readValue(json);
    }

    public Map<String, User> readUsersByCode(String json) throws IOException {
        return usersByCodeReader.readValue(json);
    }
}
```

The example shows three readers sharing one `ObjectMapper` while having different target types. Each reader represents a specific input contract and can be reused across many calls. `ObjectMapper` is passed from outside so this component shares the application's module and serializer/deserializer configuration.

## 13. Process for Choosing and Creating ObjectReader

When building a JSON reading pipeline, follow this sequence:

1. Determine whether the JSON root is an object, an array, or a nested structure.
2. Choose the Java type to receive after deserialization.
3. If the type has no generics, use `readerFor(Class<T>)`.
4. If the generic type is known at compile time, use `readerFor(TypeReference<T>)`.
5. If the generic type is composed dynamically at runtime, build a `JavaType` via `TypeFactory` and pass it to `readerFor(JavaType)`.
6. Apply reader-specific features or attributes if needed.
7. Reuse the configured reader to read input sources sharing the same contract.
8. Handle parse/deserialization errors and validate business data at the appropriate layer.

Quick selection example:

```java
// Concrete type.
ObjectReader oneUser = mapper.readerFor(User.class);

// Collection with generic element type.
ObjectReader manyUsers = mapper.readerFor(
        new TypeReference<List<User>>() { }
);

// Type constructed from runtime metadata.
JavaType runtimeType = mapper.getTypeFactory()
        .constructCollectionType(List.class, User.class);
ObjectReader runtimeReader = mapper.readerFor(runtimeType);
```

## 14. Key Takeaways

`ObjectReader` describes how Jackson reads JSON into a target Java type. `readerFor(Class<T>)` is the direct choice for concrete types; `TypeReference<T>` preserves generic information at compile time; `JavaType` represents complex or dynamically constructed types at runtime.

The target type governs how Jackson maps objects, collections, maps, generic types, and polymorphic subtypes. Match the target type to the JSON root structure, avoid raw types when element types matter, and configure the reader once before reusing it. Once you have a reader, it can read from many sources—String, byte array, file, stream, or parser—while upholding the same type contract.
