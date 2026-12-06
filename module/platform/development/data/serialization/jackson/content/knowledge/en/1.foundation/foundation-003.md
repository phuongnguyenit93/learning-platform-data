# Distinguishing JSON, Java Models, and Data-Processing Libraries

When a Java application sends data over HTTP, reads configuration, or saves information into another system, the data often passes through multiple forms of representation. A Java object may be converted into a JSON string for transmission; on the receiving side, the JSON string is read and converted into the corresponding Java object.

In that workflow, three concepts are easily confused:

- **JSON** is a text format used to represent and exchange data.
- **A Java model** is the set of data types, classes, and objects the program uses to work with data in memory.
- **A data-processing library**, such as Jackson, is a tool that converts between JSON and Java data structures, as well as reading, writing, or manipulating data.

These three concepts are related but not interchangeable. JSON describes how data will be represented; the Java model describes how the program organizes and uses data; the library handles converting between those forms.

## 1. JSON Is a Data Representation Format

JSON (JavaScript Object Notation) is a text-based data format independent of any programming language. Although its name includes JavaScript, JSON is widely used in Java, JavaScript, Python, Go, C#, PHP, and many other platforms.

A JSON document is built from basic value types:

| JSON Type | Example | Meaning |
|---|---|---|
| Object | `{"id": 23, "name": "Lan"}` | Collection of key-value pairs; keys are strings |
| Array | `["JAVA", "SQL"]` | Ordered list of values |
| String | `"Hello"` | Character string, enclosed in double quotes |
| Number | `23`, `19.5` | Integer or decimal number |
| Boolean | `true`, `false` | True or false value |
| Null | `null` | Explicitly represented empty value |

Example of a student record:

```json
{
  "id": 23,
  "name": "Lan",
  "active": true,
  "courses": ["Java", "SQL"],
  "address": {
    "city": "Ho Chi Minh City",
    "district": "District 3"
  },
  "note": null
}
```

In the example above, curly braces form an object; each property consists of a key name and a value. `courses` is an array containing strings. `address` is an object nested inside the outer object. `note` has the value `null`.

JSON has several syntax rules to remember:

- Key names and string values must use double quotes (`"`).
- Key-value pairs in an object, as well as elements in an array, are separated by commas.
- Do not place a trailing comma after the last element.
- Standard JSON does not support comments, `undefined`, functions, or language-specific objects.
- JSON has no dedicated date/time, currency, or binary types. Applications typically agree on representation conventions, such as ISO 8601 strings for dates/times or Base64 for binary data.

JSON only describes structure and values. It does not dictate whether a property is valid in business terms. For example, JSON can syntactically contain `"age": -5`, yet the application may still reject negative ages.

## 2. The Java Model Is the Program's Data Structure

In Java, a program typically represents data using primitives, classes, records, enums, and collection structures such as `List`, `Set`, or `Map`. A Java object exists in memory and can contain both state and behavior.

For example, an application can define a `Student` class to describe a student:

```java
import java.util.List;

public class Student {
    private long id;
    private String name;
    private boolean active;
    private List<String> courses;
    private Address address;
    private String note;

    public Student() {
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

    public List<String> getCourses() {
        return courses;
    }

    public void setCourses(List<String> courses) {
        this.courses = courses;
    }

    public Address getAddress() {
        return address;
    }

    public void setAddress(Address address) {
        this.address = address;
    }

    public String getNote() {
        return note;
    }

    public void setNote(String note) {
        this.note = note;
    }
}
```

The `Address` class can be defined separately:

```java
public class Address {
    private String city;
    private String district;

    public Address() {
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public String getDistrict() {
        return district;
    }

    public void setDistrict(String district) {
        this.district = district;
    }
}
```

Java models have characteristics that JSON does not provide:

- **Static typing:** the compiler knows `id` is `long`, `active` is `boolean`, and `courses` is `List<String>`. As a result, many type-misuse errors can be caught at compile time.
- **Encapsulation:** fields can be `private` and accessed only through methods or APIs exposed by the class.
- **Behavior:** classes can contain methods for calculations, condition checks, and enforcing business rules.
- **Type relationships:** a class can extend another class, implement interfaces, or reference other objects.
- **Rich structures:** Java has types like `LocalDate`, `BigDecimal`, `UUID`, enums, and many others that have no direct built-in JSON counterpart.

A Java model is not required to match the JSON structure identically. For example, an application can use the field `fullName` in Java while exchanging data with an external system using the key `name`. A class can also contain internal fields that do not need to be sent externally, or combine several JSON properties into a structure more convenient for business logic.

Besides regular classes, Java also has `record`, suitable for data objects primarily used to carry values:

```java
public record StudentSummary(long id, String name, boolean active) {
}
```

Records automatically provide accessor components and immutability at the component-reference level. Jackson supports records in compatible versions; when using records, ensure the library version is compatible with the project's Java version.

## 3. Jackson Is a Data Conversion and Processing Library

Jackson is a popular suite of Java libraries for reading and writing JSON. Jackson is neither JSON nor the application's data model. It is the tooling layer sitting between the two sides, helping the program convert data according to configured rules.

Common components in the Jackson ecosystem include:

| Component | Main Role |
|---|---|
| `jackson-core` | Provides APIs for processing JSON at the token-stream level, reading and writing sequentially |
| `jackson-databind` | Maps JSON data to Java objects and vice versa; provides the tree model |
| `jackson-annotations` | Provides annotations to customize property names, ignored fields, and data formatting |

In typical applications, `jackson-databind` is the dependency most often used directly; other necessary components are usually pulled in via transitive dependencies. Choose versions compatible with Java and the project's dependencies, and manage versions consistently using dependency management or a BOM if the project uses one.

### 3.1. Serialization and deserialization

The two fundamental operations when working with JSON are:

- **Serialization:** converting a Java object into a JSON string or stream.
- **Deserialization:** reading JSON and creating the corresponding Java object.

With Jackson Databind, the class commonly used to perform these two operations is `ObjectMapper`.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;

public class JacksonExample {
    public static void main(String[] args) throws JsonProcessingException {
        ObjectMapper mapper = new ObjectMapper();

        Student student = new Student();
        student.setId(23L);
        student.setName("Lan");
        student.setActive(true);
        student.setCourses(List.of("Java", "SQL"));

        String json = mapper.writeValueAsString(student);
        System.out.println(json);

        Student restored = mapper.readValue(json, Student.class);
        System.out.println(restored.getName());
    }
}
```

`writeValueAsString` takes a Java object and returns a JSON string. `readValue` takes a JSON string along with a target type, then creates a `Student` object. For a JavaBean class like the example, Jackson typically uses the no-argument constructor and properties accessible via getters/setters or appropriate visibility configuration.

The conversion flow can be visualized as follows:

```text
Java Object
      |
      | ObjectMapper.writeValueAsString(...)
      v
  JSON String
      |
      | ObjectMapper.readValue(...)
      v
Java Object
```

This is a conversion between two representations. The object after reading back contains the same data represented in JSON according to mapping rules, but it is not necessarily the same object in memory or guaranteed to preserve every internal state of the original object.

### 3.2. Reading and writing collections and generic types

When reading JSON into a concrete class, you can pass `Student.class`. With generic types such as `List<Student>`, element type information can be lost due to Java's type erasure mechanism. Jackson provides `TypeReference` to retain the necessary type information:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;

ObjectMapper mapper = new ObjectMapper();

String json = """
    [
      {"id": 23, "name": "Lan", "active": true},
      {"id": 24, "name": "Minh", "active": false}
    ]
    """;

List<Student> students = mapper.readValue(
    json,
    new TypeReference<List<Student>>() {}
);
```

Text blocks (`"""`) are available in Java versions that support this syntax. If the project uses an older Java version, you can replace them with regular strings. For nested generic types such as `Map<String, List<Student>>`, `TypeReference` also helps describe the full target type.

## 4. Three Ways Jackson Works with JSON Structures

Jackson provides multiple levels of abstraction. Choosing the right approach depends on data size and processing purpose.

### 4.1. Data Binding: mapping directly to Java models

Data Binding is the most commonly used approach in business applications. The program specifies a target class, and Jackson reads JSON and maps values into the corresponding properties.

```java
Student student = mapper.readValue(json, Student.class);
String output = mapper.writeValueAsString(student);
```

This approach fits when the data structure is known and the application has clear Java models. Business code can work directly with `Student` instead of manually looking up each key in JSON.

### 4.2. Tree Model: manipulating JSON as a tree of nodes

When the JSON structure is not completely known upfront or only a few fields need to be read, you can use `JsonNode`:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
JsonNode root = mapper.readTree(json);

long id = root.path("id").asLong();
String name = root.path("name").asText();
String city = root.path("address").path("city").asText();
```

`readTree` builds a tree representing the JSON. `path` returns a safer node when a path does not exist: it returns a missing node rather than immediately throwing an error as some direct access methods might. Nevertheless, the program still needs to check data presence and type when fields are required or carry business significance.

Tree Model is useful when handling JSON with varying structures, writing data transformation tools, or extracting only part of a document. In return, the code must check types and convert values explicitly in more places.

### 4.3. Streaming API: processing JSON as a token stream

Jackson Core's Streaming API allows reading or writing tokens sequentially. This approach is suitable for very large documents where you do not want to load the entire JSON or the entire object tree into memory.

Example illustrating the token-reading idea:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import java.io.StringReader;

JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(new StringReader(json))) {
    while (parser.nextToken() != null) {
        JsonToken token = parser.currentToken();
        System.out.println(token);

        if (token == JsonToken.FIELD_NAME) {
            System.out.println("Field name: " + parser.currentName());
        }
    }
}
```

The Streaming API provides fine-grained control over reading and generally uses less memory when processing large datasets. However, developers must manually manage parser state and result-building logic, so the code can be longer and more complex than Data Binding.

## 5. Mapping Between JSON Field Names and Java Properties

In simple cases, Jackson can rely on property names to map automatically. However, JSON names and Java names do not always match.

Suppose an external system sends:

```json
{
  "student_id": 23,
  "full_name": "Lan"
}
```

In Java, the application wants to use the names `id` and `name`. You can use `@JsonProperty`:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public class StudentIdentity {
    @JsonProperty("student_id")
    private long id;

    @JsonProperty("full_name")
    private String name;

    public StudentIdentity() {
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

Some common annotations:

| Annotation | Purpose |
|---|---|
| `@JsonProperty("...")` | Specifies the property name in JSON |
| `@JsonAlias({"..."})` | Accepts additional alternative names when reading JSON, useful for legacy data compatibility |
| `@JsonIgnore` | Ignores the property during mapping under default configuration |
| `@JsonInclude(...)` | Specifies when the property is included in JSON when writing |
| `@JsonFormat(...)` | Customizes how certain data types are represented or read, commonly used for dates/times |

For example, if you do not want to include an internal `passwordHash` field in the returned JSON:

```java
import com.fasterxml.jackson.annotation.JsonIgnore;

public class Account {
    private String username;

    @JsonIgnore
    private String passwordHash;

    // Constructor, getters, and setters omitted.
}
```

Annotations should not be treated as the sole authorization or data-protection mechanism. For public APIs, design DTOs that contain only fields permitted to be received or returned, and enforce access control in the business layer.

## 6. Points to Watch When Converting JSON to Java

### 6.1. Missing fields, null fields, and default values

The following three cases are not completely identical:

```json
{}
```

```json
{"name": null}
```

```json
{"name": "Lan"}
```

The first case has no `name` key; the second has the key with a `null` value; the third has a concrete string. When mapped into an ordinary Java class, a missing field or a field assigned `null` may result in the same field value after object creation, depending on constructors, setters, and configuration. If the application needs to distinguish these three states clearly, design appropriate input-receiving types and checking logic rather than assuming a single Java field always preserves that distinction.

For primitive types such as `int` or `boolean`, Java cannot assign `null`; the default value of an unassigned field is `0` and `false`, respectively. If you need to represent an unprovided state, consider wrapper types `Integer`, `Boolean`, or a data type that explicitly represents state.

### 6.2. JSON fields absent from the Java class

A JSON payload may contain a field that the current version of the Java class has not declared. How Jackson handles this depends on configuration. Under common default settings of `ObjectMapper`, an unrecognized field can cause reading to fail with an `UnrecognizedPropertyException`.

In some APIs requiring forward compatibility, the application can choose to ignore unknown fields:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

This is a data-contract decision. Ignoring unknown fields allows older clients to read responses containing newly added fields, but it can also mask typos or unexpected structural changes. Choose the policy based on the system's compatibility requirements.

### 6.3. Data type mismatches

Suppose the Java class declares `id` as `long`, but the JSON contains:

```json
{"id": "hai-muoi-ba"}
```

Jackson cannot normally convert this string into a number and will report a mapping error. Similarly, data may have the wrong element type in an array, wrong nested object structure, or exceed the range of the target numeric type.

Do not assume that successfully parsing JSON means the data is valid. After mapping, the application still needs to validate constraints such as required fields, string lengths, value ranges, and cross-field relationships.

### 6.4. Dates, times, and specialized types

JSON has no dedicated standard date/time type. An application typically sends dates/times as strings, for example:

```json
{
  "createdAt": "2026-11-12T08:30:00Z"
}
```

If the Java model uses `Instant`, `LocalDate`, or `LocalDateTime`, the project typically needs Jackson's Java Time support module (`jackson-datatype-jsr310`) and must register that module with `ObjectMapper`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
```

Specific formats need to be agreed upon between systems. For example, `Instant` represents a point on the timeline, whereas `LocalDateTime` contains no time zone or UTC offset. Choosing the wrong type can cause timestamps to be interpreted differently across environments.

### 6.5. Decimal numbers and precision

JSON has a number type but does not distinguish Java's `float`, `double`, or `BigDecimal`. If data requires decimal precision, such as monetary amounts, consider `BigDecimal` instead of `double`, and agree on rounding and formatting rules with the exchanging system.

## 7. Proper Configuration and Usage of ObjectMapper

`ObjectMapper` is the object that configures and performs mapping. In an application, you should typically create and configure the mapper during startup and then reuse it. `ObjectMapper` is thread-safe for concurrent use if all configuration is completed before starting read/write operations; avoid modifying the mapper's configuration after it has been put into use.

Example configuring the date/time module and unknown-property policy:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

For individual operations needing specialized policies, you can use an `ObjectReader` or `ObjectWriter` created from the mapper instead of repeatedly mutating shared configuration. This keeps configuration per processing flow clearer.

When integrating Jackson into a project, pay attention to:

1. **Dependency management:** use versions compatible with your Java and framework versions; avoid version mismatches among Jackson modules.
2. **Exception handling:** read/write operations can throw `JsonProcessingException` or I/O exceptions. Handle them at the right layer, add necessary context, and avoid exposing sensitive data in logs.
3. **Data validation:** validate input after mapping. Jackson verifies syntax and performs type conversions, but it does not automatically understand all business rules of the application.
4. **Resource limits:** for untrusted input or large documents, consider size limits, nesting depth limits, and processing time limits; use the Streaming API when appropriate.
5. **Polymorphic type safety:** do not arbitrarily enable polymorphic default typing for untrusted JSON. If polymorphic types are needed, use controlled configuration and an allowlist of permitted types.
6. **DTO design:** use data-transfer classes tailored to the API to control exactly which fields are accepted and returned; do not automatically serialize entire entities or internal objects directly.

## 8. Quick Comparison of the Three Concepts

| Criterion | JSON | Java Model | Data-Processing Library (Jackson) |
|---|---|---|---|
| Nature | Text format | Types, classes, and objects in the program | Toolkit and APIs |
| Purpose | Exchange or store data in an agreed structure | Organize data and support application logic | Read, write, parse, and convert data |
| Language dependency | No | Yes, tied to the Java ecosystem | Yes, built for Java/JVM |
| Data types | Object, array, string, number, boolean, null | Primitives, classes, records, enums, collections, and library types | Maps between representations; extensible via modules and configuration |
| Where it typically appears | HTTP APIs, config files, messages, integration data | Application memory, business layer, DTOs | In Java code performing conversion or processing |
| Example | `{"id": 23, "name": "Lan"}` | `Student student` | `mapper.readValue(json, Student.class)` |

You can remember the distinction with three questions:

- **JSON:** In what form is the data represented and exchanged?
- **Java model:** Which types does the Java program use to organize and work with that data?
- **Jackson:** How do we convert or manipulate data between JSON and Java?

## 9. End-to-End Example: Receiving JSON from an API

Suppose an API returns the following content:

```json
{
  "student_id": 23,
  "full_name": "Lan",
  "active": true
}
```

The application can define a corresponding DTO:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public class StudentResponse {
    @JsonProperty("student_id")
    private long id;

    @JsonProperty("full_name")
    private String name;

    private boolean active;

    public StudentResponse() {
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public boolean isActive() {
        return active;
    }

    public void setId(long id) {
        this.id = id;
    }

    public void setName(String name) {
        this.name = name;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
```

Then use Jackson to convert the JSON into the DTO:

```java
ObjectMapper mapper = new ObjectMapper();
StudentResponse response = mapper.readValue(json, StudentResponse.class);

System.out.println(response.getId());
System.out.println(response.getName());
System.out.println(response.isActive());
```

In this example:

1. JSON defines the data structure sent over the network by the API.
2. `StudentResponse` is the Java model the application chooses to receive that data.
3. `@JsonProperty` describes the relationship between JSON keys and Java properties.
4. `ObjectMapper` performs the JSON reading and creates the `StudentResponse` object.
5. Business code uses the object's getters after conversion; if needed, the application further validates the data before processing.

When sending data out, the process runs in reverse: the application prepares a Java object, Jackson serializes it into JSON, and the HTTP layer or message broker sends that content to another system.

## 10. Choosing the Appropriate Processing Approach

In practice, you can choose based on the characteristics of the data:

| Situation | Appropriate Approach |
|---|---|
| Stable JSON structure with existing Java DTOs | Data Binding with `ObjectMapper` |
| Only a few fields needed or structure varies | Tree Model with `JsonNode` |
| Very large JSON file or sequential processing needed | Jackson Core's Streaming API |
| JSON key names differ from Java property names | Annotations like `@JsonProperty` or naming strategy configuration |
| Reading collections with specific element types | `TypeReference` or `JavaType` |
| Handling Java dates and times | Java Time module and consistent formatting conventions |

When designing a system, treat JSON as the data exchange contract, the Java model as how the application represents data to work with, and Jackson as a tooling choice to perform the conversion. Keeping these boundaries clear makes API changes, Java class changes, or replacing data-processing libraries easier to control.
