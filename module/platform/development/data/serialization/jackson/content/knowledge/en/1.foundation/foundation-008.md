# Essential Java, JSON, and I/O Prerequisites

Jackson helps Java programs convert data between in-memory objects and the JSON format. To use Jackson properly, you first need to understand three foundations: how Java represents data with types and objects, how JSON represents data as text, and how Java reads or writes data via files, streams, or memory. Once you grasp these three parts, it becomes clear why a property is written as a given JSON key, why a value fails to read into a Java field, or why the same JSON content can be read from strings, files, and networks.

## 1. Where Does Jackson Fit in Data Processing?

An application typically works with Java objects. When it needs to store or exchange data, the application converts that object into JSON. In the reverse direction, the application receives JSON and converts it into objects for business processing.

```mermaid
flowchart LR
    A[Java Object] -->|Serialization| B[JSON text]
    B -->|UTF-8 Encoding| C[Bytes]
    C --> D[File, HTTP, or message]
    D --> E[Bytes or InputStream]
    E -->|Read JSON| B2[JSON text / tokens]
    B2 -->|Deserialization| F[Java Object]
```

The two conversion directions have distinct names:

- **Serialization**: converting Java data into JSON. For example, a `Customer` object is written as `{"name":"An","age":25}`.
- **Deserialization**: reading JSON and reconstructing Java data. For example, the JSON above is mapped into a `Customer` object.

Jackson handles JSON parsing and data mapping. Java I/O handles moving data to or from storage or transport sources. These two responsibilities are related but not identical: Jackson can read JSON from an `InputStream`, while `InputStream` has no understanding of JSON object structure.

Basic API example:

```java
ObjectMapper mapper = new ObjectMapper();

// Java object -> JSON string
String json = mapper.writeValueAsString(customer);

// JSON string -> Java object
Customer restored = mapper.readValue(json, Customer.class);
```

`ObjectMapper` belongs to Jackson Databind. It coordinates Jackson Core's JSON parser with Java data-type mapping.

## 2. Java Foundations to Know

### 2.1. Data types and null values

Java has two fundamental categories of types:

- **Primitive types**: `int`, `long`, `double`, `boolean`, `char`, and the remaining integer and floating-point types. A primitive variable always holds a value of that type; unassigned instance fields receive default values such as `0`, `false`, or `\u0000`.
- **Reference types**: classes, interfaces, arrays, enums, records, and other object types. A reference variable can point to an object or hold `null`.

Wrapper classes such as `Integer`, `Long`, `Double`, and `Boolean` are reference types. Therefore, `int` and `Integer` behave differently when data is absent or `null`.

```java
public class Account {
    private int retryCount;
    private Integer limit;
    private String displayName;
}
```

If JSON does not supply `retryCount`, the primitive field typically retains its default value `0`. If JSON does not supply `limit`, the reference field typically remains `null`. When JSON explicitly specifies `"limit": null`, Jackson also maps `null` into that field. Null-handling settings for primitives and coercion rules can alter the outcome, so do not treat `0`, `null`, and an omitted property as the exact same state.

When a property can genuinely be unknown or have no value, wrapper types like `Integer` usually express that intent more clearly than `int`. When a property is required, the application should validate data after mapping rather than relying on defaults.

### 2.2. Classes, fields, and JavaBean properties

A Java class describes object structure. Fields store state; constructors instantiate objects; getters and setters provide ways to read and update properties.

```java
public class Customer {
    private String name;
    private int age;

    public Customer() {
    }

    public Customer(String name, int age) {
        this.name = name;
        this.age = age;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getAge() {
        return age;
    }

    public void setAge(int age) {
        this.age = age;
    }
}
```

By JavaBean convention, `getName()` and `setName(...)` describe the `name` property; `getAge()` and `setAge(...)` describe the `age` property. Jackson typically relies on getters, setters, constructors, and fields according to introspection rules and visibility configuration to discover properties to read or write. Consequently:

- A `private` field does not automatically mean Jackson can always read or write that field under every configuration.
- A getter can cause a property to appear in JSON even if the underlying field name differs.
- Suitable setters or constructors let Jackson populate JSON values into the object.
- The JSON property name can differ from the Java field name when using annotations or a naming strategy.

When a property does not appear as expected, check which getters, setters, fields, or constructor parameters Jackson actually sees before changing visibility settings.

### 2.3. Constructors, immutable objects, and records

For a standard JavaBean, the most straightforward pattern is a no-argument constructor with setters for mutable properties. Jackson creates the object and assigns each property.

Immutable objects typically do not provide setters. Data is passed to a constructor and fields are read-only after creation. Jackson can use a recognized constructor or factory method to create the object; annotations such as `@JsonCreator` and `@JsonProperty` help specify mapping when needed.

```java
public class Money {
    private final String currency;
    private final long amount;

    @JsonCreator
    public Money(
            @JsonProperty("currency") String currency,
            @JsonProperty("amount") long amount) {
        this.currency = currency;
        this.amount = amount;
    }

    public String getCurrency() {
        return currency;
    }

    public long getAmount() {
        return amount;
    }
}
```

Records represent data concisely and immutably:

```java
public record CustomerView(String name, int age) {
}
```

Modern Jackson versions support Java records. However, support for constructors, modules, and newer Java types still depends on the Jackson version in use. In real projects, check against the actual library version rather than assuming every version shares the same capabilities.

### 2.4. Collections, Maps, arrays, and nested types

Real-world data often consists of multiple objects or nested structures. Java provides these common types:

| Java Type | Meaning | Typical JSON Form |
|---|---|---|
| `List<T>` | Ordered list | Array `[...]` |
| `Set<T>` | Set of unique elements | Array `[...]` |
| `T[]` | Array | Array `[...]` |
| `Map<String, T>` | Key-value pairs | Object `{...}` |
| A class or record | A data structure | Object `{...}` |

Example:

```java
public class Order {
    private String orderId;
    private CustomerView customer;
    private List<String> tags;
    private Map<String, Integer> itemQuantities;

    // Constructor, getters, and setters omitted.
}
```

An `Order` object can be represented with nested JSON:

```json
{
  "orderId": "ORD-1001",
  "customer": {
    "name": "An",
    "age": 25
  },
  "tags": ["new", "priority"],
  "itemQuantities": {
    "BOOK": 2,
    "PEN": 5
  }
}
```

In JSON, object key names are always strings. Therefore, `Map<String, Integer>` is a natural fit for a JSON object with textual keys. Maps with other key types may require custom key converters, and not every structure can be represented directly in JSON.

### 2.5. Generics and type erasure

Generics allow Java to retain type information at compile time. For example, `List<CustomerView>` indicates the list holds `CustomerView`. However, Java uses type erasure, so some generic information is no longer fully present at runtime. When calling:

```java
List<CustomerView> customers = mapper.readValue(json, List.class);
```

Jackson is only given `List.class` and does not know elements should be `CustomerView`. The result may be a list of maps instead of a list of `CustomerView`.

To preserve generic information, use `TypeReference`:

```java
List<CustomerView> customers = mapper.readValue(
        json,
        new TypeReference<List<CustomerView>>() {}
);
```

For complex generic structures or dynamically built types, Jackson also provides `JavaType` via `TypeFactory`. The core point is to supply the full target type to Jackson; `List.class` alone does not describe the element type.

### 2.6. Enums, dates/times, and numeric types

Enums typically represent a finite set of values:

```java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

JSON can represent enums as strings such as `"PAID"`. Java enum names and external exchange values should remain stable; if an API uses codes different from Java constant names, mapping rules can be declared with annotations.

Date and time types such as `LocalDate`, `LocalDateTime`, and `Instant` belong to the Java Time API. They are typically represented as strings in an agreed format, such as ISO-8601. To map these types, projects generally need the `jackson-datatype-jsr310` module and must register `JavaTimeModule` or an appropriate module discovery mechanism. Date/time formats, time zones, and timestamp semantics must be agreed upon between sender and receiver.

For monetary data or decimal numbers requiring precision, consider `BigDecimal`. `float` and `double` use binary floating-point representation and may not represent every decimal fraction exactly. For example, arithmetic with `0.1` and `0.2` using `double` can produce displayed results that differ from ordinary decimal arithmetic.

### 2.7. Annotations and reflection conceptually

Annotations attach metadata to classes, fields, methods, or parameters. Jackson uses annotations to control mapping behavior, for example:

- `@JsonProperty`: specifies the property name in JSON.
- `@JsonIgnore`: ignores a property during mapping within its scope.
- `@JsonCreator`: specifies the constructor or factory method used to instantiate the object.
- `@JsonFormat`: specifies formatting for certain data types.
- `@JsonInclude`: controls conditions for including a property in JSON when writing.

Reflection is the ability to inspect class metadata and structure at runtime. Jackson uses introspection/reflection to discover properties and ways to instantiate objects. Jackson users do not need to write reflection code for typical operations, but understanding the concept explains why visibility, constructors, getters, setters, and annotations affect results.

## 3. JSON Foundations to Know

### 3.1. JSON is a structured text format

JSON (JavaScript Object Notation) is a text-based data exchange format. JSON is neither a Java object nor a byte stream. A JSON document has well-defined syntax and value types.

JSON has six value categories:

| JSON Type | Example | Meaning |
|---|---|---|
| Object | `{"name":"An"}` | Collection of key-value pairs |
| Array | `[1, 2, 3]` | Ordered list of values |
| String | `"hello"` | Text enclosed in double quotes |
| Number | `25`, `-3.5` | Integer or decimal number |
| Boolean | `true`, `false` | Logical value |
| Null | `null` | Absence of a value |

Objects and arrays can be arbitrarily nested:

```json
{
  "id": 10,
  "active": true,
  "profile": {
    "name": "An",
    "skills": ["Java", "SQL"]
  },
  "note": null
}
```

In an object, each key must be a string enclosed in double quotes. Keys and values are separated by colons; pairs are separated by commas. Arrays use square brackets and commas to separate elements. Standard JSON does not allow trailing commas, comments, or unquoted keys.

### 3.2. String rules and escaping

JSON strings always use double quotes. Control characters or special characters must be escaped. Common forms include:

| Escape Sequence | Meaning |
|---|---|
| `\"` | Double quote inside a string |
| `\\` | Backslash |
| `\n` | Newline |
| `\r` | Carriage return |
| `\t` | Tab |
| `\uXXXX` | Unicode character by hex code |

Example:

```json
{
  "message": "First line\nSecond line",
  "quote": "She said: \"Hello\""
}
```

Do not build JSON by concatenating strings manually. If a value contains double quotes, backslashes, or control characters, manual concatenation easily produces malformed JSON or corrupts data. Let Jackson generate JSON and apply proper escaping rules.

### 3.3. Numbers in JSON do not carry Java types

JSON has a single syntactic number type. JSON does not indicate whether a value is an `int`, `long`, `double`, or `BigDecimal`. The resulting Java type depends on the target type requested by the application and Jackson's conversion rules.

For example, `123` can be mapped into `int`, `long`, or `BigInteger`; `12.50` can be mapped into `double` or `BigDecimal`. If decimal precision is required, pick the appropriate Java type and control conversion. Standard JSON also does not define `NaN`, `Infinity`, or `-Infinity` as valid numbers.

### 3.4. Distinguishing absent properties, null, and empty values

The following three states differ:

```json
{}
```

```json
{"nickname": null}
```

```json
{"nickname": ""}
```

- **Absent**: the document has no `nickname` key.
- **Null**: the key is present and its value is `null`.
- **Empty string**: the key is present and its value is a string of length 0.

Similarly, an empty array `[]` differs from `null`, and an empty object `{}` differs from an omitted property. This distinction matters in data-update APIs: an absent field may mean keeping the existing value, while `null` may mean clearing the value. Exact semantics are defined by the API contract.

When reading JSON with the tree model, you can use `JsonNode` to inspect structure and distinguish missing nodes from null nodes. When mapping directly to a POJO, design types and update rules so business-critical distinctions are not lost.

### 3.5. JSON does not define Java classes, methods, or object references

JSON describes data only. It carries no Java constructors, methods, access modifiers, generic declarations, or business logic. For example, the JSON:

```json
{"name":"An","age":25}
```

does not itself state that this data must become `Customer`, `CustomerView`, or `Map<String, Object>`. The application supplies the target type during deserialization. The same JSON can be read into multiple different Java types if their structures are compatible.

JSON also does not natively represent every aspect of an object graph. For instance, two Java fields referencing the same object may be written as two independent JSON objects; shared reference identity is not automatically preserved. Circular references (object A references B, and B references A) require explicit handling design, or writing may fail or recurse indefinitely. Jackson's identity/reference annotations can address certain models, but must be chosen according to the data contract.

## 4. Java I/O Foundations to Know

### 4.1. Bytes and characters are two different concepts

Computers store and transmit data as bytes. When processing text, a program needs a character encoding to translate between bytes and characters. UTF-8 is the standard encoding for JSON.

Java separates two groups of I/O APIs:

| Group | Typical Types | Works With |
|---|---|---|
| Byte streams | `InputStream`, `OutputStream` | Raw bytes |
| Character streams | `Reader`, `Writer` | Text characters |

`FileInputStream` and `FileOutputStream` are examples of byte streams. `InputStreamReader` converts bytes into characters according to a charset; `OutputStreamWriter` converts characters into bytes according to a charset.

JSON is text, but when stored in files or transmitted over a network, JSON is typically encoded into bytes. Therefore, distinguish:

1. JSON content, e.g., `{"name":"An"}`.
2. Characters of the JSON content.
3. Bytes produced by encoding those characters in UTF-8.

A Java `String` holds text in Java's character model, not a UTF-8 byte array. When bytes are needed, encode; when bytes are received, decode using the matching charset.

### 4.2. InputStream and OutputStream

`InputStream` reads bytes from a source. The source may be a file, network connection, memory buffer, or another source. `OutputStream` writes bytes to a destination.

```java
Path inputPath = Path.of("data", "customer.json");

try (InputStream input = Files.newInputStream(inputPath)) {
    Customer customer = mapper.readValue(input, Customer.class);
}

Path outputPath = Path.of("data", "customer-copy.json");

try (OutputStream output = Files.newOutputStream(outputPath)) {
    mapper.writeValue(output, customer);
}
```

In this example, `Files.newInputStream(...)` opens a byte source, and `ObjectMapper.readValue(...)` parses JSON and creates `Customer`. In the write direction, `ObjectMapper.writeValue(...)` generates JSON and writes bytes to the output stream.

Reading from `InputStream` is useful when data arrives from an HTTP request, message broker, or file. Writing to `OutputStream` is useful when producing an HTTP response, writing a file, or sending data to another component. Streams are data sources/destinations; they have no awareness of Java schemas.

### 4.3. Reader and Writer

`Reader` reads characters, while `Writer` writes characters. When the source is already text, or the application wants direct control over decoding/encoding, you can use this API group.

```java
Path path = Path.of("data", "customer.json");

try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    Customer customer = mapper.readValue(reader, Customer.class);
}

try (Writer writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    mapper.writeValue(writer, customer);
}
```

Here, the UTF-8 charset is explicitly specified when opening the reader/writer. If bytes are read with a different charset than the one used to write them, accented or non-ASCII characters can become corrupted.

### 4.4. Path, Files, and file operations

In modern Java, `Path` describes a filesystem path and `Files` provides common operations on files, directories, and streams:

- `Path.of(...)`: creates a path.
- `Files.newInputStream(...)`: opens a byte input stream.
- `Files.newOutputStream(...)`: opens a byte output stream.
- `Files.newBufferedReader(...)`: opens a buffered reader.
- `Files.newBufferedWriter(...)`: opens a buffered writer.
- `Files.readString(...)`: reads file contents into a `String`.
- `Files.writeString(...)`: writes a `String` to a file.

Reading an entire file into a `String` is convenient for small JSON payloads. For large data, using streams avoids holding the entire JSON content in memory at once. Choose the API based on data size and processing requirements.

### 4.5. try-with-resources and resource ownership

Streams, readers, and writers typically hold system resources such as file descriptors or sockets. They must be closed after use. `try-with-resources` automatically invokes `close()` even when an exception occurs:

```java
try (InputStream input = Files.newInputStream(path)) {
    return mapper.readValue(input, Customer.class);
}
```

When using Jackson with streams, determine clearly which component owns opening and closing the stream. Some default configurations of Jackson generators/parsers can close the source or destination upon completion. If a stream is shared or must remain usable after mapping, verify the corresponding auto-close behavior and settings for your version.

Never neglect closing streams. Resource leaks can exhaust file descriptors, keep connections open longer than needed, or prevent replacing/deleting files on certain operating systems.

### 4.6. Exceptions in I/O

I/O operations can fail due to missing files, insufficient permissions, disk failures, dropped connections, or invalid data. Java represents many I/O errors with `IOException` and its subclasses.

Jackson can also throw exceptions when JSON has invalid syntax or cannot map to the target type. `JsonProcessingException` is a familiar exception hierarchy in the Jackson API; stream read/write failures can also involve `IOException`.

```java
try {
    Customer customer = mapper.readValue(json, Customer.class);
    // Continue processing customer after validating required data.
} catch (JsonProcessingException e) {
    // Malformed JSON or incompatible with the target type.
    throw new IllegalArgumentException("Invalid Customer JSON", e);
} catch (IOException e) {
    // Error reading from the I/O source.
    throw new UncheckedIOException("Unable to read data", e);
}
```

This example illustrates error categorization; specific exception types depend on the overload invoked. In real applications, preserve the original `cause`, add useful context, and clearly decide which errors are recoverable. Never catch an exception and ignore it, as the program may continue with missing data or corrupted state.

## 5. Combining Java, JSON, and I/O When Using Jackson

### 5.1. Using strings when data is already in memory

If JSON is already in a `String`, you can use it directly:

```java
String json = """
        {
          "name": "An",
          "age": 25
        }
        """;

Customer customer = mapper.readValue(json, Customer.class);
String output = mapper.writeValueAsString(customer);
```

This is convenient for small examples, unit tests, or when another component has already produced a JSON string. However, if data comes from a file or network, you do not need to read everything into a string first; you can pass the stream directly to Jackson.

### 5.2. Selecting the target type during deserialization

Jackson needs to know which Java type to instantiate. For a concrete class, pass `Customer.class`. For a generic collection, pass `TypeReference` or `JavaType`.

```java
Customer customer = mapper.readValue(json, Customer.class);

List<Customer> customers = mapper.readValue(
        customersJson,
        new TypeReference<List<Customer>>() {}
);
```

For JSON with varying structure or an unknown target type, you can use the tree model:

```java
JsonNode root = mapper.readTree(json);
String name = root.path("name").asText();
int age = root.path("age").asInt();
```

The tree model represents JSON as nodes such as object, array, text, number, boolean, and null. It is useful when inspecting a few fields, processing dynamic data, or performing conditional conversions without defining POJOs upfront. When the schema is clear and stable, mapping into classes/records usually produces more strongly typed code.

### 5.3. Three ways to work with JSON in Jackson

Jackson provides different levels of abstraction:

| Approach | Typical Components | When Appropriate |
|---|---|---|
| Data Binding | `ObjectMapper`, POJOs, records | Known schema; direct conversion between JSON and Java types |
| Tree Model | `JsonNode`, `ObjectNode`, `ArrayNode` | Need to traverse or modify JSON structures flexibly |
| Streaming API | `JsonParser`, `JsonGenerator` | Large data or token-level control to conserve memory |

Data Binding is the common starting point. Tree Model is useful when input structure is not fixed. Streaming API fits very large data or pipelines requiring sequential processing; it requires the developer to manage tokens and parser/generator state more explicitly.

### 5.4. Configuring ObjectMapper

`ObjectMapper` controls many mapping rules: property names, null handling, unknown properties, dates/times, enums, polymorphic types, and extension modules. Configuration should reflect the application's data contract.

For example, annotations can set a JSON name different from the Java name:

```java
public class Customer {
    @JsonProperty("full_name")
    private String name;

    // Constructor, getters, and setters.
}
```

Here, JSON uses the key `full_name`, while Java code keeps using `name`. Naming should be consistent so that one side does not write one name while the reading side expects another.

Typically, an application should create and configure `ObjectMapper` once and reuse it. Complete configuration before the mapper is used by multiple threads; avoid mutating settings while mapping operations are running. Required modules, such as the Java Time module, must be on the classpath and registered according to your project's conventions.

## 6. Situations That Easily Cause Confusion

### 6.1. Valid JSON that does not match Java types

A JSON document can be syntactically valid yet incompatible with the target class. For example, an `age` field might contain a string while the class declares `int`. This is a type-mapping error, distinct from a JSON syntax error. When handling errors, distinguish both causes to locate the right fix: input data vs. Java model/API contract.

### 6.2. Mismatched JSON names and Java property names

JSON has `full_name` while the class only has property `name`. Without an annotation or matching naming strategy, Jackson may not map as intended. Check which property names Jackson detects, the configured naming strategy, and annotations on the class.

### 6.3. Missing suitable constructor or creator

A class with only a parameterized constructor, no setters, and no creator recognized by Jackson may fail to instantiate as intended. For immutable classes, explicitly declare constructors/factory methods and parameter names using mechanisms supported by your Jackson version.

### 6.4. Losing generic type information

Reading `List.class` is not enough to indicate that elements must be `Customer`. Use `TypeReference<List<Customer>>` or `JavaType` to retain element types. This issue often arises when JSON data is a nested collection or map.

### 6.5. Confusing bytes with characters

JSON may look fine when containing only ASCII yet break on Vietnamese or Unicode characters if encoding and decoding use mismatched charsets. Use UTF-8 consistently and specify the charset explicitly when converting between bytes and text manually.

### 6.6. Using double for data requiring precision

`double` suits many scientific computations but is not a good default for currency. When decimal values must be preserved accurately, consider `BigDecimal`, specify scale/rounding rules, and verify how JSON values are mapped.

### 6.7. Circular references and overly deep nesting

Java object graphs can contain circular references or deep nesting. Because JSON is a tree structure, it cannot natively represent circular references like an object graph. Design appropriate DTOs, use identity/reference mechanisms only when truly needed, and bound input size and depth according to application requirements.

### 6.8. Deserializing untrusted data

When receiving JSON from external sources, specify target types explicitly, validate data, and enforce input size limits. Do not broadly enable polymorphic/default typing arbitrarily on untrusted data; overly permissive type configuration can introduce security risks. Only allow controlled subtypes when business logic genuinely requires polymorphism.

## 7. Comprehensive Example

The example below demonstrates a simple DTO written as JSON and read back from a file. Required Jackson imports include `ObjectMapper`, `JsonProperty` if annotated, along with `java.nio.file` and `java.io`.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public class CustomerFileExample {

    public record Customer(String name, int age) {
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        Customer customer = new Customer("An", 25);

        Path path = Path.of("customer.json");

        // Serialization: Java object -> JSON bytes in file.
        try (OutputStream output = Files.newOutputStream(path)) {
            mapper.writeValue(output, customer);
        }

        // Deserialization: JSON bytes from file -> Java object.
        try (InputStream input = Files.newInputStream(path)) {
            Customer restored = mapper.readValue(input, Customer.class);
            System.out.println(restored.name());
            System.out.println(restored.age());
        }
    }
}
```

The processing flow can be read step by step:

1. `Customer` is the Java type describing the data to exchange.
2. `ObjectMapper.writeValue(...)` reads the object's properties and generates JSON.
3. JSON is written to `OutputStream`; the file stores bytes rather than Java objects directly.
4. `Files.newInputStream(...)` reopens the file as a byte stream.
5. `ObjectMapper.readValue(..., Customer.class)` parses JSON, uses target type `Customer`, and creates a new object.
6. `try-with-resources` ensures streams are closed when exiting scope.

In real applications, handle I/O errors and mapping errors separately, validate data after reading, configure modules for specialized types, and set paths according to the deployment environment. The example above focuses on the relationship between Java types, JSON, and I/O.

## 8. Prerequisites to Master Before Diving Deep into Jackson

Before moving into annotations, custom serializers/deserializers, or advanced configuration, make sure you can explain and perform the following:

- Distinguish primitives from wrappers, especially `int` vs. `Integer` and `null` values.
- Read a Java class and identify fields, constructors, getters, setters, enums, records, and collections.
- Explain why `List<Customer>` needs generic type preservation during deserialization.
- Identify object, array, string, number, boolean, and null in JSON.
- Distinguish absent properties, null properties, and empty values.
- Explain why syntactically valid JSON can still fail to map into a Java class.
- Distinguish byte streams from character streams; know when to use `InputStream`/`OutputStream` vs. `Reader`/`Writer`.
- Specify UTF-8 when converting between bytes and text, especially with Vietnamese or Unicode text.
- Use `Path`, `Files`, and `try-with-resources` to read/write files safely.
- Distinguish JSON syntax/mapping errors from I/O errors and never ignore exceptions.
- Understand the differences among Data Binding, Tree Model, and Streaming API in intended use.

Once these foundations are clear, Jackson features such as `@JsonProperty`, `@JsonCreator`, `@JsonIgnore`, `@JsonFormat`, `JsonNode`, `TypeReference`, custom serializers, and custom deserializers become much easier to grasp: each feature solves a specific problem in converting between Java data models, JSON structures, and I/O sources/destinations.
