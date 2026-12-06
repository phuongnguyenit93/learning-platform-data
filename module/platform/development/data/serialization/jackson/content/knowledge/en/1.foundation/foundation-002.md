# Distinguishing Data Serialization and Deserialization

In a Java program, data typically exists as objects, lists, or structures stored in memory. When the program needs to send data over HTTP, write it to a file, store it in a cache, or exchange it with another system, it usually has to convert that data into a format that external systems can read or transmit. When receiving data, the program performs the reverse process to restore usable Java structures.

These two processes are called **serialization** and **deserialization**. With Jackson, the most common exchange format is JSON. Serialization converts Java data into JSON; deserialization reads JSON and creates the corresponding Java objects.

## 1. Data in Memory vs. Exchanged Data

A Java object is a structure that exists in a process's memory. It has a type, fields, methods, and can reference other objects. For example, a `User` object might contain a user ID, a name, and an active status.

```java
public class User {
    private long id;
    private String name;
    private boolean active;

    public User() {
    }

    public User(long id, String name, boolean active) {
        this.id = id;
        this.name = name;
        this.active = active;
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

    public boolean isActive() {
        return active;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
```

When the program needs to send this object to another service, it cannot directly send the in-memory Java reference. Two processes have separate memory spaces and do not share object addresses. The program needs a data representation with shared conventions, such as JSON:

```json
{
  "id": 42,
  "name": "An",
  "active": true
}
```

JSON is text describing values and data structures. The receiving system can parse this text without knowing memory addresses or how the JVM originally organized the object.

## 2. Serialization

**Serialization** is the process of converting in-program data state into a representation that can be stored or transmitted. With Jackson Databind, the input is typically a Java object and the output can be a JSON string, a byte array, or data written to a stream.

For example, creating an object and converting it into a JSON string:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public class SerializationExample {
    public static void main(String[] args) throws JsonProcessingException {
        ObjectMapper objectMapper = new ObjectMapper();

        User user = new User(42L, "An", true);

        String json = objectMapper.writeValueAsString(user);

        System.out.println(json);
    }
}
```

The corresponding JSON output looks like:

```json
{"id":42,"name":"An","active":true}
```

Jackson inspects the properties that its configuration and access rules allow to be serialized, then produces the JSON representation. In the JavaBean example above, getters such as `getId()`, `getName()`, and `isActive()` provide the properties for Jackson to write into JSON.

Some commonly used `ObjectMapper` methods:

| Method | Role |
|---|---|
| `writeValueAsString(value)` | Serializes into a JSON string. |
| `writeValueAsBytes(value)` | Serializes into a UTF-8 byte array. |
| `writeValue(file, value)` | Serializes and writes the result to a file. |
| `writeValue(outputStream, value)` | Serializes and writes to an `OutputStream`. |

Example writing directly to a file:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.File;
import java.io.IOException;

public class WriteJsonFileExample {
    public static void main(String[] args) throws IOException {
        ObjectMapper objectMapper = new ObjectMapper();
        User user = new User(42L, "An", true);

        objectMapper.writeValue(new File("user.json"), user);
    }
}
```

In this case, the program does not need to generate a JSON string first and then call a file-writing API. Jackson performs the conversion and writes the data to the provided destination.

## 3. Deserialization

**Deserialization** is the process of reading a serialized data representation and converting it into a structure the program can manipulate. With Jackson, the input can be a JSON string, a file, a byte array, or a stream; the output is typically a Java object of the requested type.

Example reading a JSON string into a `User` object:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public class DeserializationExample {
    public static void main(String[] args) throws JsonProcessingException {
        ObjectMapper objectMapper = new ObjectMapper();

        String json = """
                {
                  "id": 42,
                  "name": "An",
                  "active": true
                }
                """;

        User user = objectMapper.readValue(json, User.class);

        System.out.println(user.getId());
        System.out.println(user.getName());
        System.out.println(user.isActive());
    }
}
```

In the call `readValue(json, User.class)`, the `User.class` argument tells Jackson which object type to create. For the JavaBean in the example, Jackson can use the no-argument constructor and setters to assign values to properties. If the target type uses a parameterized constructor, a record, or an immutable model, Jackson needs a way to instantiate that type appropriately; support also depends on the version and configuration.

Some commonly used deserialization methods:

| Method | Role |
|---|---|
| `readValue(json, User.class)` | Reads a JSON string into an object of a specific type. |
| `readValue(file, User.class)` | Reads JSON from a file. |
| `readValue(inputStream, User.class)` | Reads JSON from an input stream. |
| `readValue(bytes, User.class)` | Reads JSON from a byte array. |

Example reading from a file:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.File;
import java.io.IOException;

public class ReadJsonFileExample {
    public static void main(String[] args) throws IOException {
        ObjectMapper objectMapper = new ObjectMapper();

        User user = objectMapper.readValue(
                new File("user.json"),
                User.class
        );

        System.out.println(user.getName());
    }
}
```

Jackson parses the JSON, identifies the corresponding fields or properties, and creates an object of the target type. If the JSON is syntactically invalid, the value type is incompatible, or Jackson cannot instantiate the target type, the operation may throw a JSON processing exception.

## 4. Comparing the Two Processes

The two processes have opposite conversion directions, and each addresses a distinct task.

| Criterion | Serialization | Deserialization |
|---|---|---|
| Conversion direction | Java object/structure → JSON or output data | JSON or input data → Java object/structure |
| Common input | Java object, collection, array, or value | JSON string, file, byte array, or input stream |
| Common output | JSON string, byte array, or data written to a destination | Java object, collection, array, or value |
| Purpose | Prepare data for transmission, storage, or exchange | Bring received data into a form the program can use |
| Typical Jackson API | `writeValueAsString`, `writeValue`, `writeValueAsBytes` | `readValue` |
| Common errors | Unable to convert a value or structure under the current configuration | Malformed JSON, type mismatch, or inability to create the target object |

You can visualize the data exchange flow as follows:

```mermaid
flowchart LR
    A[Java object in sending system] -->|Serialization| B[JSON or data bytes]
    B -->|Transmit over network or store| C[Received JSON or data bytes]
    C -->|Deserialization| D[Java object in receiving system]
```

Example in a REST API:

1. The sending application creates a `User` object containing the information to return.
2. Jackson serializes the object into JSON in the response body.
3. The JSON data is sent over HTTP.
4. The receiving application reads the JSON from the request body.
5. Jackson deserializes the JSON into a DTO that a controller or service can process.

In Spring Boot, HTTP message converters typically integrate Jackson to perform these conversion steps. Therefore, when a controller returns a DTO or receives a DTO from the request body, the application usually does not need to call `ObjectMapper` directly in every endpoint.

## 5. Round-Trip Conversion Example

A round-trip conversion usually consists of two steps: serializing an object into JSON, then deserializing the JSON into a new object.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public class RoundTripExample {
    public static void main(String[] args) throws JsonProcessingException {
        ObjectMapper objectMapper = new ObjectMapper();

        User original = new User(42L, "An", true);

        // Step 1: Java object -> JSON
        String json = objectMapper.writeValueAsString(original);

        // Step 2: JSON -> Java object
        User restored = objectMapper.readValue(json, User.class);

        System.out.println(json);
        System.out.println(restored.getName());
    }
}
```

`original` and `restored` are two separate objects in memory. They may hold equivalent property values, but they are not the same object and do not share the same reference address. You can verify this with `original == restored`, which evaluates to `false` in the example above.

A round-trip conversion also does not guarantee preserving every internal detail of an object. Jackson converts properties according to visibility rules, annotations, and current configuration. Information not included in JSON cannot automatically reappear upon deserialization.

## 6. How Does Jackson Decide Which Properties Are Converted?

Jackson does not copy an object's entire memory region. It maps Java properties to JSON values based on access rules, property names, annotations, and configuration.

### 6.1. Property names

By JavaBean convention, getters can be used to detect properties during serialization and setters can be used during deserialization. You can rename a JSON property using `@JsonProperty`:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public class Account {
    @JsonProperty("account_id")
    private long id;

    public Account() {
    }

    public Account(long id) {
        this.id = id;
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }
}
```

During serialization, the `id` property is represented under the name `account_id`. During deserialization, Jackson also uses the declared JSON name to map back to the corresponding property.

### 6.2. Ignoring properties

`@JsonIgnore` can mark a property to be skipped by Jackson during normal mapping:

```java
import com.fasterxml.jackson.annotation.JsonIgnore;

public class LoginResponse {
    private String username;

    @JsonIgnore
    private String internalToken;

    public LoginResponse() {
    }

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getInternalToken() {
        return internalToken;
    }

    public void setInternalToken(String internalToken) {
        this.internalToken = internalToken;
    }
}
```

With default configuration and typical usage, `internalToken` will not be written to JSON. When designing DTOs, proactively select only the data actually permitted for exchange; annotations are only one part of the mapping rules.

### 6.3. Missing properties in JSON and mismatched types

Suppose JSON only contains `id` and `name`, while the Java class also has `active`. The outcome for the missing property depends on the constructor, data type, default values, and Jackson configuration. For a standard JavaBean, an unassigned property usually retains its Java default value, such as `false` for `boolean` or `0` for `int`.

Conversely, if JSON supplies a string for a property expecting an integer, Jackson may convert it in certain cases according to coercion rules, or throw an error if mapping is not possible. You should not rely on implicit conversion to replace input validation.

JSON properties without a corresponding property in the target class are also governed by the unknown-property handling configuration. If the configuration requires rejecting unknown properties, deserialization may fail. If configured to ignore them, that data will not be stored in the target object.

## 7. Serializing Collections and Generic Types

Jackson can also serialize lists, arrays, and nested structures. For example:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;

public class CollectionSerializationExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper objectMapper = new ObjectMapper();

        List<User> users = List.of(
                new User(1L, "An", true),
                new User(2L, "Bình", false)
        );

        String json = objectMapper.writeValueAsString(users);
        System.out.println(json);
    }
}
```

The result is a JSON array containing two JSON objects.

When deserializing a generic collection such as `List<User>`, passing only `List.class` loses element type information due to Java's type erasure. Jackson provides `TypeReference` to preserve generic type information at the call site:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;

public class CollectionDeserializationExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper objectMapper = new ObjectMapper();

        String json = """
                [
                  {"id": 1, "name": "An", "active": true},
                  {"id": 2, "name": "Bình", "active": false}
                ]
                """;

        List<User> users = objectMapper.readValue(
                json,
                new TypeReference<List<User>>() {}
        );

        users.forEach(user -> System.out.println(user.getName()));
    }
}
```

`TypeReference<List<User>>` supplies Jackson with information about the element type to instantiate. This approach also applies to nested types, such as `Map<String, List<User>>`.

## 8. Distinguishing Jackson JSON Serialization from Java Native Serialization

The term serialization is also used for Java's built-in binary serialization mechanism. Both mechanisms share the general goal of representing object state for storage or transmission, but their workings and formats differ.

| Criterion | Jackson with JSON | Java native serialization |
|---|---|---|
| Representation | Typically text JSON or JSON-encoded bytes | Binary stream in Java serialization format |
| Common usage | APIs, service integration, configuration files, or exchange data | Certain Java-to-Java scenarios requiring the native mechanism |
| Readability by other tools | JSON can be processed by many languages and tools | Tightly coupled to Java mechanisms and data types |
| Main mechanism | Maps Java properties to JSON structures | Classes participating in `Serializable` and object streams |
| Typical API | `ObjectMapper.writeValue...` / `readValue...` | `ObjectOutputStream` / `ObjectInputStream` |

Using Jackson to convert an object to JSON **does not require** the class to implement `Serializable`. Conversely, having a class implement `Serializable` does not automatically cause Jackson to choose a specific JSON representation. These are two separate mechanisms.

## 9. Common Mistakes and Misconceptions

### 9.1. Passing the wrong target type to `readValue`

If you pass `String.class` as the target type, Jackson will attempt to create a string value from the JSON according to string rules. To create a `User`, pass `User.class`; to create a generic collection, provide the corresponding `TypeReference`.

### 9.2. Java class cannot be instantiated under the current configuration

For a standard JavaBean, a no-argument constructor combined with setters is a straightforward approach. If a class only has a parameterized constructor or is designed to be immutable, you need to declare how Jackson should use the appropriate constructor/creator, for example with annotations like `@JsonCreator` and `@JsonProperty`, or use a data type directly supported by the Jackson version in use.

### 9.3. Confusing the object with the JSON string

`writeValueAsString(user)` returns a string containing JSON. The `json` variable itself is still a Java `String` object. Similarly, `readValue(json, User.class)` creates a `User` object; it does not simply cast the string reference to `User`.

### 9.4. Not handling conversion errors

Jackson methods may throw `JsonProcessingException` or `IOException`, depending on the overload called. In a real application, handle errors at the appropriate boundary: for example, returning a bad-request error from an API, logging a file-read error, or handling malformed messages.

### 9.5. Reconfiguring `ObjectMapper` repeatedly while in use

`ObjectMapper` is normally configured once and then reused. Finish registering modules and configuring settings before sharing the mapper across concurrent operations. If different places need distinct mapping rules, create separate configurations/mappers or use appropriate `ObjectReader` and `ObjectWriter` instances instead of mutating global configuration while the application is processing data.

## 10. Choosing and Using the Two Processes Correctly

Determine the data direction before choosing an API:

- When you have a Java object and need to produce content to send or store, use **serialization**, typically `writeValueAsString`, `writeValueAsBytes`, or `writeValue`.
- When you have JSON received from a request, file, or another service and need to work with Java types, use **deserialization** via `readValue`.
- When working with generic collections, provide full element types with `TypeReference`.
- When Java and JSON structures differ in names or shapes, use appropriate annotations, configuration, or DTOs to define the mapping.
- When data comes from external sources, validate correctness and business rules after parsing; Jackson successfully creating an object does not mean the data is valid from a business standpoint.

The two processes often appear back-to-back in inter-system communication. Serialization produces an exchangeable data representation; deserialization turns that representation back into a structure the receiving program can use. Understanding conversion directions, input/output types, and Jackson's mapping rules helps you pick the right API, handle errors properly, and avoid confusing JSON with in-memory Java objects.
