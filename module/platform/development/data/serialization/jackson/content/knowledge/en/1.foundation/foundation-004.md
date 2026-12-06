# Distinguishing Jackson and Java's Object Serialization Mechanism

In Java, the word *serialization* is commonly used for two related yet distinct things:

- **Jackson** is a library that helps convert data between Java objects and data formats such as JSON.
- **Java Object Serialization** is a mechanism built into the JDK to write and restore Java object graphs via a binary stream.

Both can turn an object's state into data for storage or transmission, but they produce different formats, serve different purposes, and follow different compatibility rules. Understanding this boundary helps you choose the right tool when building REST APIs, persisting data, exchanging information between services, or processing in-memory data.

## 1. What Are Serialization and Deserialization?

**Serialization** is the process of converting in-memory data into a representation that can be written to a file, sent over a network, or stored elsewhere.

**Deserialization** is the process of reading that representation and restoring the data into structures the program can use.

For example, an object with state:

```text
User
 ├── id   = 42
 └── name = "An"
```

Can be converted into JSON:

```json
{
  "id": 42,
  "name": "An"
}
```

Or written as a binary stream in the Java Object Serialization format. These two outputs are not directly interchangeable: JSON is structured data following JSON conventions, whereas a Java Serialization stream contains information intended to reconstruct a Java object graph.

Therefore, when you hear that a class is "serializable," you need to clarify which conversion mechanism the speaker means.

## 2. What Is Jackson?

Jackson is a suite of Java libraries for reading and writing data. The most common case is mapping between Java objects and JSON.

Common components include:

- **Jackson Core** provides streaming JSON read and write APIs, working token by token.
- **Jackson Databind** provides data binding between JSON and Java objects, as well as a tree data model such as `JsonNode`.
- **Jackson Annotations** provides annotations to control property names, ignored fields, formatting, and other mapping rules.

Applications typically use `ObjectMapper` from `jackson-databind` to perform high-level operations.

### 2.1. Converting a Java object to JSON

Consider the `User` class:

```java
public class User {
    private long id;
    private String name;

    public User() {
    }

    public User(long id, String name) {
        this.id = id;
        this.name = name;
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
```

An object can be converted into a JSON string as follows:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;

public class JacksonExample {
    public static void main(String[] args) throws IOException {
        User user = new User(42L, "An");

        ObjectMapper mapper = new ObjectMapper();
        String json = mapper.writeValueAsString(user);

        System.out.println(json);
    }
}
```

The JSON output looks like:

```json
{"id":42,"name":"An"}
```

Jackson reads the properties it recognizes according to access rules and current configuration. In this example, the getters allow Jackson to recognize `id` and `name`.

Key point to remember: the `User` class **does not need to implement `Serializable`** for Jackson to write it as JSON.

### 2.2. Converting JSON to a Java object

The reverse direction is called deserialization:

```java
String json = """
    {
      "id": 42,
      "name": "An"
    }
    """;

ObjectMapper mapper = new ObjectMapper();
User user = mapper.readValue(json, User.class);

System.out.println(user.getName());
```

Jackson parses the JSON, looks for ways to map the properties into the target class, and creates a `User` object. For a simple JavaBean like the example above, a no-argument constructor combined with setters is a common way to instantiate the object. Jackson also supports records, parameterized constructors, and many other instantiation styles when appropriately configured or annotated.

When the target type is generic, you must supply complete type information because `List.class` by itself does not indicate the element type:

```java
import com.fasterxml.jackson.core.type.TypeReference;

List<User> users = mapper.readValue(
    json,
    new TypeReference<List<User>>() {}
);
```

### 2.3. Controlling JSON with annotations

Jackson lets you define how a property appears in JSON without changing the Java property name.

```java
import com.fasterxml.jackson.annotation.JsonIgnore;
import com.fasterxml.jackson.annotation.JsonProperty;

public class Account {
    private long id;

    @JsonProperty("display_name")
    private String displayName;

    @JsonIgnore
    private String password;

    // Constructor, getters, and setters
}
```

In this example:

- `@JsonProperty("display_name")` maps the Java property `displayName` to the JSON key `display_name`.
- `@JsonIgnore` instructs Jackson to skip the `password` property during data binding according to this annotation.

Jackson also provides annotations and configuration for handling null values, date/time formats, property names, polymorphic types, and many other cases. Final behavior depends on annotations, modules, and `ObjectMapper` configuration.

By default, Jackson is most often used with JSON, though the Jackson ecosystem also includes modules for several other data formats. Thus, Jackson is a data-processing and object-mapping library; it is not synonymous with a single call that turns an object into a JSON string.

## 3. What Is Java Object Serialization?

Java Object Serialization is an object serialization mechanism built into the JDK, primarily residing in the `java.io` package.

Two commonly used classes are:

- `ObjectOutputStream`: writes objects to an `OutputStream`.
- `ObjectInputStream`: reads objects from an `InputStream`.

To participate in the default mechanism, a class implements the marker interface `java.io.Serializable`.

### 3.1. Writing an object to a binary stream

Example `User` class implementing `Serializable`:

```java
import java.io.Serializable;

public class User implements Serializable {
    private static final long serialVersionUID = 1L;

    private long id;
    private String name;

    public User(long id, String name) {
        this.id = id;
        this.name = name;
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Writing the object to a file:

```java
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.ObjectOutputStream;

public class WriteObjectExample {
    public static void main(String[] args) throws IOException {
        User user = new User(42L, "An");

        try (ObjectOutputStream output =
                 new ObjectOutputStream(new FileOutputStream("user.bin"))) {
            output.writeObject(user);
        }
    }
}
```

`ObjectOutputStream` writes a structured binary representation of the object and its related objects. The `user.bin` file is not a JSON file and is not designed to be human-readable directly.

### 3.2. Reading and restoring an object

Reading back the written file:

```java
import java.io.FileInputStream;
import java.io.IOException;
import java.io.ObjectInputStream;

public class ReadObjectExample {
    public static void main(String[] args)
            throws IOException, ClassNotFoundException {

        try (ObjectInputStream input =
                 new ObjectInputStream(new FileInputStream("user.bin"))) {
            User user = (User) input.readObject();

            System.out.println(user.getId());
            System.out.println(user.getName());
        }
    }
}
```

`readObject()` returns `Object`, so the program typically has to cast it to the desired class. The corresponding class must be on the classpath and must be compatible with the class metadata recorded in the stream.

### 3.3. Important Rules of Java Serialization

**`Serializable` is a marker interface.** It declares no methods for the class to implement. Implementing this interface indicates that instances are permitted to participate in the default serialization mechanism.

**The object graph must be serializable.** If an object holds a reference to another object, the referenced object must also be serializable, unless that field is excluded from the default process or handled via custom serialization. If an unserializable object is encountered, the operation may fail with `NotSerializableException`.

**`static` fields do not belong to individual instance state.** Instance fields not marked `transient` are the default data considered when writing an object. `transient` fields are skipped by default serialization:

```java
public class SessionData implements Serializable {
    private static final long serialVersionUID = 1L;

    private String username;
    private transient String temporaryToken;
}
```

After default restoration, `temporaryToken` is not restored from the stream; it receives the default value for its type if no additional handling is provided.

**`serialVersionUID` supports version compatibility checks.** It is the class version identifier in the serialization mechanism. If not explicitly declared, Java may compute a value based on class structure. When the structure changes, the computed value may change and reading older streams can fail with `InvalidClassException`. Declaring `serialVersionUID` explicitly helps control the version identifier, though it does not automatically guarantee that every structural change is compatible.

**Writing and reading can be customized.** A class can define special methods such as `writeObject` and `readObject` to control how state is written or restored. `Externalizable` is another mechanism in which the class takes responsibility for implementing `writeExternal` and `readExternal`.

An advanced point to know: when restoring a `Serializable` object, the constructors of the `Serializable` classes themselves are not invoked as in normal object creation; the no-argument constructor of the first non-Serializable superclass is called. Therefore, you should not rely on a `Serializable` class's constructor to establish critical invariants without understanding the restoration lifecycle.

## 4. Direct Comparison

| Criterion | Jackson (e.g., JSON data binding) | Java Object Serialization |
|---|---|---|
| Nature | External Java library outside the JDK | Built-in mechanism in the JDK |
| Common representation | Text JSON; extensible to other formats via modules | Binary stream in Java Serialization format |
| Commonly used APIs | `ObjectMapper`, `JsonNode`, `JsonParser`, `JsonGenerator` | `ObjectOutputStream`, `ObjectInputStream` |
| Class requirements | Does not require `Serializable`; needs configuration/properties Jackson can map | Class typically implements `Serializable`; objects in the graph must also comply |
| Readability by other tools | JSON can be read by many languages and systems | Tightly tied to the Java ecosystem and proprietary format |
| Data structure | Maps properties to object, array, string, number, boolean, or null | Records the object graph and class metadata needed to restore it |
| Shared references and cyclic references | Does not automatically preserve object-graph identity the way Java Serialization does; requires appropriate configuration or annotations for cycles | Has stream reference tracking to preserve shared relationships and cycles |
| Model evolution | Managed via JSON data contracts, annotations, and compatibility configuration | Depends on class compatibility rules and `serialVersionUID` |
| Ignored fields | Controlled via Jackson annotations or configuration | `transient` and custom hooks |
| Common purposes | REST APIs, data exchange, configuration, JSON files | Certain internal Java-to-Java flows or legacy compatibility scenarios |

The table above compares Jackson using JSON data binding, which is the most common scenario. Jackson also provides a streaming API and other format modules; not every use of Jackson constructs a complete JSON string in memory.

## 5. Differences in Structure and Compatibility

### 5.1. JSON describes data; Java Serialization describes an object graph

JSON represents data using basic types such as object, array, string, number, boolean, and null. A JSON object has keys and values. The receiving system can map it into a DTO different from the original Java class, provided both sides agree on the data contract.

For example, a Java service might return:

```json
{
  "customer_id": 42,
  "customer_name": "An"
}
```

An application written in JavaScript, Python, or another language can still read this data without knowing the original Java class.

Java Serialization records information so Java can restore instances and their reference relationships. It fits a specific Java object model rather than a language-independent data contract. Applications in other languages cannot natively read this stream like JSON.

### 5.2. Class changes affect each differently

Suppose the application adds an `email` property to `User`.

With Jackson, the new JSON can include an additional key:

```json
{
  "id": 42,
  "name": "An",
  "email": "an@example.com"
}
```

How the older application handles the new key depends on mapper configuration. It can be configured to ignore unknown properties, use `@JsonIgnoreProperties(ignoreUnknown = true)`, or actively fail to detect contract mismatches. When designing APIs, clearly specify how added fields, removed fields, and null values are handled.

With Java Serialization, reading an older stream depends on `Serializable` class compatibility rules and `serialVersionUID`. If the version identifier mismatches, Java can refuse restoration. Even if the version identifier is kept identical, not every change is automatically safe: the application still has to check the meaning of new fields, removed fields, and default states after restoration.

Consequently, JSON is usually more favorable when evolving data contracts between independent services. Java Serialization demands tight control over class versions on both sides.

### 5.3. Object graphs and circular references

Suppose two objects point to the same address object:

```text
userA ──┐
        ├──> address
userB ──┘
```

Java Serialization includes a stream reference mechanism to restore this shared relationship and can represent circular references within an object graph.

JSON fundamentally only describes a data tree. When Jackson traverses object properties, a circular relationship can cause writing to loop indefinitely or raise an error. If the model needs to represent referential relationships, you can design DTOs to avoid cycles, or use features such as `@JsonIdentityInfo`, `@JsonManagedReference`, and `@JsonBackReference` depending on the structure. Inspect the output JSON to ensure it matches the contract understood by the receiver.

## 6. Security During Deserialization

Deserialization is an important input boundary: read data can affect objects and program behavior.

### 6.1. Java Object Serialization

You should not use `ObjectInputStream` to read untrusted data. Restoring an object graph can trigger behavior in involved classes; under certain configurations and classpaths, crafted data can lead to severe vulnerabilities.

If a system must use Java Serialization, restrict data sources and configure class/graph filtering using `ObjectInputFilter` (the filtering mechanism introduced in Java 9). The filter should limit permitted classes, graph depth, reference counts, and data sizes according to actual needs.

### 6.2. Jackson

JSON is easier to inspect and generally better suited for inter-service communication, but that does not mean all JSON is safe. Applications still need to:

- Keep Jackson updated to versions with security patches.
- Validate and verify input data against business rules.
- Avoid broadly enabling polymorphic default typing for untrusted data.
- If polymorphic types are needed, restrict allowed subtypes with an appropriate allowlist configuration.
- Set reasonable limits on payload size, depth, and processing resources.

Annotations or using DTOs should not be viewed as a complete substitute for input validation and security controls.

## 7. When to Choose Which Tool?

**Choose Jackson in these common cases:**

- Building REST APIs that need to exchange requests/responses in JSON.
- Reading or writing configuration files, import/export data, or messages between services.
- Wanting a data contract consumable by multiple languages.
- Wanting control over field names, formatting, optional fields, and schema versioning tailored to application needs.

**Consider Java Object Serialization only when there is a specific reason:**

- An existing system already uses this format and compatibility must be maintained.
- Both sides are Java applications and you control class versions, the classpath, and the data source.
- There is a specific internal requirement to restore Java object graphs and operational and security risks have been evaluated.

For long-term storage or communication between independent systems, do not default to Java Object Serialization merely because it is built into the JDK. A data format with an explicit contract like JSON is usually easier to inspect, integrate, and evolve. If efficiency or compact size is needed, evaluate schema-based binary formats such as Protocol Buffers, Avro, or CBOR according to system requirements.

## 8. Common Misconceptions

**"Using Jackson requires classes to implement Serializable."** False. Jackson maps object properties according to its own rules; the `Serializable` interface is not a prerequisite for `ObjectMapper` to convert a POJO to JSON.

**"JSON is just human-readable Java Serialization."** False. JSON and Java Object Serialization are two formats with different structures and restoration rules. You cannot take a file written by `ObjectOutputStream` and pass it directly into `ObjectMapper.readValue()`.

**"Serializable means an object can be safely stored anywhere."** False. This interface merely opts into Java's serialization mechanism. It does not guarantee version compatibility, safety when reading untrusted data, or suitability for long-term persistence.

**"Jackson only works with JSON."** Incomplete. JSON is the common case, but Jackson has a streaming/data-binding architecture and modules for other formats.

**"Both mechanisms serialize objects, so performance and output are the same."** False. They produce different representations and have different processing overhead, data sizes, compressibility, compatibility, and use cases. To compare performance, benchmark on real data, configuration, and workload.

## 9. Key Takeaways

- **Jackson** is a data-mapping library; it commonly converts Java objects to JSON and vice versa.
- **Java Object Serialization** is a JDK mechanism for writing and restoring Java object graphs via binary streams.
- Jackson does not require `Serializable`; Java Object Serialization by default requires objects in the graph to satisfy Serializable rules.
- JSON is better suited for data contracts and multi-language integration; Java Serialization is tightly tied to Java classes and requires managing version compatibility.
- Both require controlling input data. In particular, never deserialize Java object streams from untrusted sources.
