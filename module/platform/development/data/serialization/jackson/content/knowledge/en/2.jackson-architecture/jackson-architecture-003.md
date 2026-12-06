# Relationship Between ObjectMapper, ObjectReader, and ObjectWriter

In Jackson Databind, `ObjectMapper`, `ObjectReader`, and `ObjectWriter` all participate in converting between Java objects and JSON, but each class takes on a different role:

- `ObjectMapper` is the configuration center and coordinator for data mapping.
- `ObjectReader` is a read configuration for converting JSON into a chosen Java data type.
- `ObjectWriter` is a write configuration for converting Java objects into JSON in a chosen way.

You can think of `ObjectMapper` as the application's shared foundation, while `ObjectReader` and `ObjectWriter` are specific ways of using that foundation with particular read or write policies. This organization helps reuse Jackson's configuration and caches, while avoiding the need to mutate global configuration whenever an operation has special requirements.

## 1. Position of the Three Classes in JSON Processing

Jackson is typically used through two main layers:

1. **Streaming** reads and writes streams of JSON tokens. `JsonFactory` creates `JsonParser` to read and `JsonGenerator` to write.
2. **Databind** maps JSON tokens to Java objects. `ObjectMapper`, `ObjectReader`, and `ObjectWriter` provide APIs at this layer.

Overview of the processing flow:

```text
Reading JSON
String / File / InputStream / JsonParser
                 |
                 v
           ObjectReader
                 |
                 v
       Jackson Databind
                 |
                 v
       Deserializer + JavaType
                 |
                 v
             Java object

Writing JSON
          Java object
                 |
                 v
           ObjectWriter
                 |
                 v
       Jackson Databind
                 |
                 v
        Serializer + JavaType
                 |
                 v
       JsonGenerator / output
                 |
                 v
             JSON

ObjectMapper provides shared configuration and infrastructure for Reader/Writer.
```

This diagram describes responsibilities at a conceptual level. In practice, `ObjectMapper` also provides direct read and write methods; those methods are a convenient shortcut when you do not need to create a dedicated, reusable read or write policy.

## 2. ObjectMapper: Configuration and Coordination Center

`ObjectMapper` belongs to the `com.fasterxml.jackson.databind` package. This is the API an application typically initializes once and shares across multiple places.

The mapper brings together the components Jackson needs for data mapping, such as:

- Read configuration (`DeserializationConfig`) and write configuration (`SerializationConfig`).
- `JsonFactory` used to create parsers and generators.
- Mechanisms for looking up serializers and deserializers for each data type.
- Type information (`JavaType`), registered modules, property discovery rules, and related caches.

Thanks to the mapper, the application does not have to manually create serializers or deserializers for every regular call. Jackson can locate and reuse them according to the data type and corresponding configuration.

### 2.1. Initialization and Configuration

Example configuring a shared mapper:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper();

// Register support for java.time date/time types.
mapper.registerModule(new JavaTimeModule());

// Example policy applied application-wide.
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
mapper.enable(SerializationFeature.INDENT_OUTPUT);
```

`JavaTimeModule` belongs to the `jackson-datatype-jsr310` dependency. Only register this module when the application includes the corresponding dependency. Other modules also need to be registered before the mapper begins processing data.

Applications can create a mapper using a builder, such as `JsonMapper.builder()` in Jackson versions that support this API. A builder is useful when you want to chain configuration calls and construct the mapper once all options are finalized.

### 2.2. Reading and Writing Directly with ObjectMapper

The mapper provides convenience methods such as `readValue`, `writeValue`, `writeValueAsString`, and `writeValueAsBytes`:

```java
ObjectMapper mapper = new ObjectMapper();

User user = mapper.readValue(json, User.class);

String result = mapper.writeValueAsString(user);
```

This is a readable choice for simple operations using the mapper's default configuration. When a data type needs its own policy, or a policy is reused across multiple places, you should create a corresponding `ObjectReader` or `ObjectWriter`.

### 2.3. Lifecycle and Thread Safety

`ObjectMapper` can be shared across multiple threads if all configuration is completed before the mapper is used for the first read or write. This is a common pattern in server applications: create the mapper during startup, register modules and set features, and then reuse it.

Do not mutate the shared mapper's configuration while other threads are processing data. For example, enabling a feature before request A and disabling it before request B can cause concurrent requests to observe unintended configuration. For requirements that apply only to a specific set of operations, create a separate reader or writer.

## 3. ObjectReader: JSON Reading Policy

`ObjectReader` represents a specific read configuration created from a mapper. A reader typically specifies a target type and can carry options such as read features, views, schemas, or attributes for deserialization.

### 3.1. Creating a Reader for a Data Type

```java
ObjectReader userReader = mapper.readerFor(User.class);

User user = userReader.readValue(json);
```

When the target type is generic, you can construct a `JavaType` using `TypeFactory`:

```java
JavaType usersType = mapper.getTypeFactory()
        .constructCollectionType(List.class, User.class);

ObjectReader usersReader = mapper.readerFor(usersType);

List<User> users = usersReader.readValue(json);
```

Declaring `JavaType` helps Jackson know the element type inside the collection as well. If you only pass `List.class`, the `User` type information may be lost and elements mapped into generic types such as `Map`.

### 3.2. Creating Custom Policies Without Modifying the Mapper

Suppose most of the application's data follows a global configuration, but an external data source may send extra properties the application does not know yet. You can create a dedicated reader:

```java
ObjectReader externalUserReader = mapper.readerFor(User.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

User user = externalUserReader.readValue(externalJson);
```

`without(...)` creates a new reader with that feature disabled for that read operation. Other readers and the mapper's base configuration keep their policies.

Similarly, you can enable a feature only for the reader that needs it:

```java
ObjectReader flexibleListReader = mapper.readerFor(usersType)
        .with(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY);
```

In this example, the reader accepts a single value as input where Jackson allows treating it as a single-element array. Do not enable this feature globally if only one data source uses such a format.

### 3.3. Readers Can Be Reused

`ObjectReader` is an immutable configuration object: methods like `with`, `without`, `forType`, or `withAttribute` return a new reader rather than mutating the current reader. Therefore, a configured reader can be stored and used for many reads, including in multithreaded environments.

```java
private final ObjectReader userReader = mapper.readerFor(User.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

public User parseUser(String json) throws IOException {
    return userReader.readValue(json);
}
```

There is no need to create a new reader for every JSON string if reads use the same target type and policy. If policies differ, create distinct readers from the same mapper to express configuration boundaries clearly.

## 4. ObjectWriter: JSON Writing Policy

`ObjectWriter` is a write configuration created from a mapper. A writer can specify a root type and serialization options such as features, views, pretty printers, root names, or schemas.

### 4.1. Creating a Writer for a Data Type

```java
ObjectWriter userWriter = mapper.writerFor(User.class);

String json = userWriter.writeValueAsString(user);
```

You can write to various targets using corresponding `writeValue` methods, such as `File`, `OutputStream`, or `JsonGenerator`.

### 4.2. Applying Custom Formatting or Policies

For example, a data export flow needs human-readable JSON for manual inspection:

```java
ObjectWriter prettyUserWriter = mapper.writerFor(User.class)
        .withDefaultPrettyPrinter();

String formattedJson = prettyUserWriter.writeValueAsString(user);
```

Another case is using a JSON View to restrict which properties are output:

```java
public class UserViews {
    public static class PublicView { }
}

ObjectWriter publicUserWriter = mapper.writerFor(User.class)
        .withView(UserViews.PublicView.class);

String publicJson = publicUserWriter.writeValueAsString(user);
```

Properties on `User` must be annotated with the appropriate view via `@JsonView` for the view to make a difference. For example:

```java
public class User {
    @JsonView(UserViews.PublicView.class)
    private String displayName;

    private String internalNote;

    // Constructor, getters, and setters.
}
```

When using `publicUserWriter`, Jackson only includes properties matching the view according to JSON View rules and related configuration. This is a data presentation policy; it does not replace access control at the business layer.

### 4.3. Root Type and JSON Contract

`writerFor(...)` lets you declare the root type that the writer uses during serialization. This is useful when the output contract requires Jackson to process according to a specific declared type, especially with supertypes, generic types, or type-dependent serializer configurations. If you do not need to control the root type, `mapper.writer()` or `mapper.writeValueAsString(...)` is usually sufficient.

`ObjectWriter` is also immutable. Calls like `with`, `without`, `withView`, `withRootName`, and `withDefaultPrettyPrinter` produce a new writer. Hence, multiple write policies can be built from a single mapper and reused independently.

## 5. Relationship Between ObjectMapper, ObjectReader, and ObjectWriter

| Component | Primary Responsibility | Conversion Direction | Typical Usage |
|---|---|---|---|
| `ObjectMapper` | Manages shared configuration and Databind infrastructure; provides general read/write APIs | Both directions | Initialize once, register modules and global configuration |
| `ObjectReader` | Holds deserialization policy for a type or group of operations | JSON → Java | Read a message kind with custom features or views |
| `ObjectWriter` | Holds serialization policy for a type or group of operations | Java → JSON | Output a DTO with a custom view, pretty printer, or root name |

The relationship can be represented as follows:

```text
                    ObjectMapper
                   /            \
        readerFor(...)          writerFor(...)
              |                       |
              v                       v
         ObjectReader             ObjectWriter
              |                       |
         Read policy             Write policy
              |                       |
       JSON -> Java              Java -> JSON
```

Readers and writers are created from a mapper, so they use the same configuration foundation and mapping mechanisms the mapper provides. They are not two independent mappers initialized from scratch. The difference lies in the configuration for a specific read or write operation.

An easy-to-remember division of responsibilities:

- The Mapper answers the question: **What general rules does the application use to understand JSON and Java objects?**
- The Reader answers the question: **What target type and deserialization policy does this read need?**
- The Writer answers the question: **What root type and serialization policy does this write need?**

## 6. Combined Example in an Application

Suppose an application has one policy for reading `User` from a partner system and two ways of writing `User`: full JSON for internal storage, and property-restricted JSON for a public API.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public class UserJsonCodec {
    private final ObjectMapper mapper;
    private final ObjectReader partnerUserReader;
    private final ObjectWriter internalUserWriter;
    private final ObjectWriter publicUserWriter;

    public UserJsonCodec() {
        // 1. Create and configure the shared foundation before use.
        this.mapper = new ObjectMapper();
        this.mapper.registerModule(new JavaTimeModule());

        // 2. Create read/write policies from the same mapper.
        this.partnerUserReader = mapper.readerFor(User.class)
                .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        this.internalUserWriter = mapper.writerFor(User.class);

        this.publicUserWriter = mapper.writerFor(User.class)
                .withView(UserViews.PublicView.class);
    }

    public User readPartnerUser(String json) throws IOException {
        return partnerUserReader.readValue(json);
    }

    public String writeInternalUser(User user) throws JsonProcessingException {
        return internalUserWriter.writeValueAsString(user);
    }

    public String writePublicUser(User user) throws JsonProcessingException {
        return publicUserWriter.writeValueAsString(user);
    }
}
```

In this example:

1. The mapper is configured once, including the required module.
2. A dedicated reader handles the partner's input rules.
3. Two writers express two different output contracts.
4. Business methods simply pick the right reader or writer; they do not have to toggle features on the shared mapper.

The `User`, `UserViews` classes and `IOException`, `JsonProcessingException` imports are omitted from unrelated declarations. In real code, add the corresponding imports and data models.

## 7. Misconceptions and Practices to Avoid

### 7.1. Thinking That ObjectReader and ObjectWriter Are New Mappers

Readers and writers are specialized configuration objects created from a mapper. They do not create an independent Databind infrastructure on every call. As a result, an application can create many read/write policies while still reusing the underlying mapper.

### 7.2. Mutating a Shared Mapper Per Request

Example to avoid:

```java
// Avoid mutating a shared mapper's configuration per request.
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
User user = mapper.readValue(json, User.class);
mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

If two requests run concurrently, one request may be affected by the configuration that the other just changed. The proper approach is to create a reader with its own policy:

```java
ObjectReader reader = mapper.readerFor(User.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

User user = reader.readValue(json);
```

### 7.3. Creating a New ObjectMapper for Every Read or Write

Repeatedly creating mappers increases initialization overhead and reduces reuse of serializer/deserializer caches. For typical applications, configure the mapper at startup and reuse it. Only create another mapper when you genuinely need an independent base configuration.

### 7.4. Assuming All Configuration Must Be Placed on ObjectMapper

Global rules such as modules, naming strategies, or application-wide serializers/deserializers belong in mapper configuration. Differences per data type or per processing flow are usually a better fit for readers/writers. Choosing the right configuration level keeps each operation's behavior clear and avoids unintended side effects.

## 8. Choosing the Right API in Each Situation

| Need | Suitable API |
|---|---|
| Setting up modules and global application rules | `ObjectMapper` |
| Quickly reading a JSON with shared configuration | `mapper.readValue(...)` |
| Repeatedly reading a type with a fixed policy | `mapper.readerFor(...)` then reuse `ObjectReader` |
| Reading collections or generic types | Construct a `JavaType`, then use `readerFor(JavaType)` |
| Quickly writing an object with shared configuration | `mapper.writeValueAsString(...)` or `mapper.writeValue(...)` |
| Repeatedly writing with a custom view, root name, or pretty printer | `mapper.writerFor(...)` then reuse `ObjectWriter` |
| Having multiple JSON contracts for the same Java type | Use multiple readers/writers configured from the same mapper |

When designing a JSON conversion component, start with a fully configured mapper. Then create readers for input forms needing custom policies and writers for output forms needing custom policies. If an operation only happens once and uses the shared configuration, direct methods on the mapper remain a simple, easy-to-understand choice.

## 9. Remembering Immutability and Lifecycle

Three points to keep consistent during usage:

1. **Configure the mapper before use.** Register modules and set global features during initialization. Once the mapper is put into use, avoid mutating shared configuration.
2. **Create readers/writers for the needed policies.** Use `readerFor` and `writerFor` to explicitly express target types, root types, and specific options per data flow.
3. **Reuse configuration objects.** `ObjectReader` and `ObjectWriter` are immutable, making them suitable to store and reuse. Configuration methods return a new object, leaving the original reader/writer unchanged.

When applied properly, `ObjectMapper` serves as the shared foundation, `ObjectReader` describes how the application ingests JSON, and `ObjectWriter` describes how the application emits JSON. The three classes complement each other to make Jackson configuration clearer, more reusable, and safer in multithreaded applications.
