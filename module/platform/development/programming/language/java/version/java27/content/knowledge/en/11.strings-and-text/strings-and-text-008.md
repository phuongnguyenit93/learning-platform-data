# Reading and Writing JSON with External Libraries and Mapping to Records

In Java 27, **record** is a concise, expressive choice for representing structured data groups such as a customer, product, order, or HTTP request. When exchanging data with web services, configuration files, or other applications, data is commonly represented in **JSON** (*JavaScript Object Notation*). To convert between JSON and records, we typically use a JSON library outside the JDK.

This lesson demonstrates how to read, write, and validate JSON using **Jackson 3.3.0**, a current Jackson branch suitable for Java 27, while also introducing **Gson 2.15.0** as an alternative. These versions were released at the time of writing (27/11/2026). The primary examples use Jackson 3 APIs under the **tools.jackson.*** package prefix, without mixing in legacy Jackson 2 examples.

The goal of this lesson is to help you:

- Understand the relationship between JSON, records, and *serialization/deserialization*.
- Add a JSON library to your project using Gradle or Maven.
- Convert JSON into a record and convert a record back into JSON.
- Map nested records, lists, differing field names, and dates.
- Read and write UTF-8 JSON in files explicitly.
- Distinguish syntactically valid JSON from data valid under business rules.
- Handle missing fields, **null**, unexpected fields, mapping errors, and untrusted data.
- Choose the right tool when JSON structure varies or datasets are very large.

## 1. JSON and Records Solve Two Different Problems

**JSON** is a programming-language-independent text data format. JSON has six basic value types:

| JSON value | Example | Possible Java mappings |
|---|---|---|
| Object | **{"id":"P01","price":120000}** | **record**, class, **Map** |
| Array | **["A","B"]** | **List**, array |
| String | **"Java 27"** | **String** |
| Number | **125**, **19.95** | **int**, **long**, **BigDecimal**, **double** |
| Boolean | **true**, **false** | **boolean**, **Boolean** |
| Null | **null** | Typically a **null** reference, or handled per configuration |

JSON has no native Java types like **LocalDate**, **UUID**, **record**, **enum**, or **BigDecimal**. A JSON library must define rules to map JSON values to the appropriate types.

A **record** is a Java reference type that directly declares its data components (*record components*):

~~~java
public record Product(String sku, String name, int quantity) {}
~~~

The compiler generates the *canonical constructor*, accessors **sku()**, **name()**, **quantity()**, as well as **equals()**, **hashCode()**, and **toString()**. Component fields are **final**; once a record is created, there are no setters to mutate their values.

Corresponding JSON example:

~~~json
{
  "sku": "BK-01",
  "name": "Java Book",
  "quantity": 2
}
~~~

The JSON library reads this object and invokes the canonical constructor of **Product** with the mapped values. When writing JSON, the library reads the record components to produce name–value pairs inside a JSON object.

**Important distinction:** a record holds references to its internal objects; it does not automatically make nested objects immutable. If a component is a mutable **List** or mutable object, you must protect the data yourself when designing the record.

## 2. Choosing a Current JSON Library

The JDK provides string and file APIs, yet does not include a general-purpose JSON-to-record mapper comparable to **JsonMapper** or **Gson**. Therefore, an application needs an external dependency or a framework that bundles a JSON library.

Two common choices:

| Library | Coordinates and version used in lesson | Characteristics |
|---|---|---|
| **Jackson 3** | **tools.jackson.core:jackson-databind:3.3.0** | Rich data binding, records, generic collections, tree model, streaming API, extensive data-control options |
| **Gson** | **com.google.code.gson:gson:2.15.0** | Compact API for converting objects/JSON; supports records and generic types; offers strict JSON options |

This lesson uses **Jackson 3** as the primary library because it fits examples mapping complex record structures well. Gson can be used for simpler cases; a dedicated example is included near the end to avoid mixing APIs.

Jackson 3 requires at least JDK 17, thus meeting Java 27 requirements. The 3.x branch changes **groupId**, packages, and several configurations compared to Jackson 2.x. They are not drop-in replacements without updating code.

## 3. Adding Jackson 3 to a Java 27 Project

### 3.1. Gradle Kotlin DSL

In a Java application's **build.gradle.kts**:

~~~kotlin
plugins {
    java
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

dependencies {
    implementation("tools.jackson.core:jackson-databind:3.3.0")
}

application {
    mainClass.set("demo.JsonRecordDemo")
}
~~~

Gradle automatically pulls **jackson-core**, **jackson-annotations**, and other required dependencies from the library metadata. The project must use a Gradle version supporting Java 27 with JDK 27 configured in the toolchain.

After creating the class with **main** in the next section, run:

~~~bash
./gradlew run
~~~

On Windows, use the wrapper:

~~~powershell
.\gradlew.bat run
~~~

### 3.2. Maven

In the **dependencies** section of **pom.xml**:

~~~xml
<dependencies>
    <dependency>
        <groupId>tools.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>3.3.0</version>
    </dependency>
</dependencies>
~~~

Configure compilation for Java 27, for instance under **properties**:

~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Use a Maven Compiler Plugin version supporting **release 27** and ensure Maven runs on an appropriate JDK. With multiple Jackson modules, you can use **tools.jackson:jackson-bom:3.3.0** in **dependencyManagement** to keep versions aligned.

### 3.3. Correct Imports for Jackson 3

APIs used in this lesson:

~~~java
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.SerializationFeature;
import tools.jackson.core.type.TypeReference;
import tools.jackson.core.JacksonException;
~~~

Common annotations such as **JsonProperty** still come from the **com.fasterxml.jackson.annotation** package in Jackson 3:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
~~~

This distinction is critical. Many guides written for Jackson 2 use **com.fasterxml.jackson.databind.ObjectMapper**; that is the 2.x branch package, not Jackson 3's package.

Jackson 3 also uses builder-based configuration when creating mappers. Create a fully configured mapper and reuse it rather than relying on mutable configuration methods on a Jackson 2 **ObjectMapper**.

## 4. Complete Example: Converting JSON to a Record and Back

Create **src/main/java/demo/JsonRecordDemo.java**:

~~~java
package demo;

import java.math.BigDecimal;
import java.util.Objects;

import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.json.JsonMapper;

public class JsonRecordDemo {

    public record Product(
            String sku,
            String name,
            BigDecimal price,
            int quantity
    ) {
        public Product {
            Objects.requireNonNull(sku, "sku must not be null");
            Objects.requireNonNull(name, "name must not be null");
            Objects.requireNonNull(price, "price must not be null");

            if (sku.isBlank() || name.isBlank()) {
                throw new IllegalArgumentException(
                    "sku and name must not be blank"
                );
            }

            if (price.signum() < 0 || quantity < 0) {
                throw new IllegalArgumentException(
                    "Price and quantity must be non-negative"
                );
            }
        }
    }

    public static void main(String[] args) {
        JsonMapper mapper = JsonMapper.builder()
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
            .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
            .build();

        String input = """
            {
              "sku": "BK-01",
              "name": "Java Book",
              "price": 149000.50,
              "quantity": 2
            }
            """;

        Product product = mapper.readValue(input, Product.class);

        System.out.println("SKU: " + product.sku());
        System.out.println("Price: " + product.price());
        System.out.println("Quantity: " + product.quantity());

        String output = mapper.writeValueAsString(product);
        System.out.println(output);
    }
}
~~~

When running the program, the first lines are:

~~~text
SKU: BK-01
Price: 149000.50
Quantity: 2
~~~

The last line is JSON generated from the record, equivalent in content to:

~~~json
{"sku":"BK-01","name":"Java Book","price":149000.50,"quantity":2}
~~~

JSON property ordering should never be relied upon as a business check: the semantics of a JSON object do not depend on the order of its name–value pairs.

### 4.1. Mapping Steps When Reading JSON

1. **readValue(input, Product.class)** parses the JSON string.
2. Jackson matches JSON field names against the record's components.
3. The library converts JSON values into the corresponding **String**, **BigDecimal**, and **int**.
4. Jackson invokes **Product**'s canonical constructor.
5. The constructor body validates values and returns a valid record upon successful initialization.

In a record with a **compact canonical constructor**, constructor parameters share the component names, so you can validate values directly inside **public Product { ... }**. If data is invalid, the constructor throws an exception and no invalid record is constructed.

### 4.2. Steps When Writing JSON

**writeValueAsString(product)** converts the record into a JSON string. Accessors such as **sku()** and **price()** supply the data. You do not need JavaBeans getters like **getSku()** or setters just for Jackson to work with a standard record.

Use **BigDecimal** for monetary amounts requiring decimal accuracy. Avoid constructing monetary amounts from **double** when business rules require decimal precision. In the record example, Jackson maps the JSON number directly to the **BigDecimal** component.

### 4.3. Why Strict Configuration?

In the example, the builder enables:

| Feature | Purpose |
|---|---|
| **FAIL_ON_UNKNOWN_PROPERTIES** | Reports an error if JSON contains a field absent from the record |
| **FAIL_ON_MISSING_CREATOR_PROPERTIES** | Reports an error when JSON omits a required canonical constructor parameter |
| **FAIL_ON_NULL_CREATOR_PROPERTIES** | Reports an error when a constructor parameter is assigned **null** |

In Jackson 3, **FAIL_ON_UNKNOWN_PROPERTIES** is disabled by default: extra fields are normally ignored. Meanwhile, **FAIL_ON_NULL_FOR_PRIMITIVES** is enabled by default; for example, passing JSON **null** into an **int** component triggers a mapping error.

Enabling missing and null checks in the example enforces stricter input validation. For systems that must accept new fields or optional fields, tune compatibility policies intentionally instead of turning on every restriction by default.

## 5. Mapping Nested Records

In practice, JSON frequently contains objects inside objects:

~~~json
{
  "orderId": "ORD-100",
  "customer": {
    "id": "C-01",
    "name": "Lan"
  },
  "shipping": {
    "street": "12 Road A",
    "city": "Hanoi"
  }
}
~~~

This can be modeled with records:

~~~java
record Customer(String id, String name) {}

record Address(String street, String city) {}

record Order(
    String orderId,
    Customer customer,
    Address shipping
) {}
~~~

Reading the JSON:

~~~java
JsonMapper mapper = JsonMapper.builder().build();

Order order = mapper.readValue(json, Order.class);

System.out.println(order.orderId());
System.out.println(order.customer().name());
System.out.println(order.shipping().city());
~~~

Jackson constructs **Customer**, **Address**, and then **Order** according to the nested structures. Records help model structured data clearly without classes containing mutable fields.

### 5.1. Protecting Nested Structures

When a nested component is required, validate it in the constructor:

~~~java
record Order(
    String orderId,
    Customer customer,
    Address shipping
) {
    public Order {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Invalid orderId");
        }

        Objects.requireNonNull(customer, "customer must not be null");
        Objects.requireNonNull(shipping, "shipping must not be null");
    }
}
~~~

**Objects.requireNonNull** checks the reference, yet does not ensure a string is non-blank, an ID matches a format, or a list is non-empty. Validate those rules separately according to business requirements.

In real projects, if the model already uses a validation framework such as Jakarta Validation, you can integrate the validator at the data-ingestion layer. Validation annotations are not automatically executed simply because Jackson instantiates a record; the corresponding validation mechanism must be invoked.

## 6. Mapping JSON Arrays and Lists of Records

A JSON array is often a list of objects sharing the same structure:

~~~json
[
  {"sku":"BK-01","name":"Java","price":100000,"quantity":1},
  {"sku":"BK-02","name":"SQL","price":95000,"quantity":3}
]
~~~

There are two common ways to read it.

### 6.1. Reading into an Array of Records

~~~java
Product[] products = mapper.readValue(json, Product[].class);

for (Product product : products) {
    System.out.println(product.name());
}
~~~

With an array, **Product[].class** retains full element type information.

### 6.2. Reading into a List of Records

For generic **List<Product>**, due to *type erasure*, you cannot simply pass **List.class** to ask Jackson to create **Product** instances. Use **TypeReference**:

~~~java
import tools.jackson.core.type.TypeReference;

List<Product> products = mapper.readValue(
    json,
    new TypeReference<List<Product>>() {}
);

for (Product product : products) {
    System.out.println(product.sku());
}
~~~

TypeReference preserves the **List<Product>** type information so the mapper knows which record type to create for each element. If you use **List.class**, JSON object elements are typically represented as default **Map** structures rather than **Product** instances as expected.

### 6.3. A List Inside a Record

When **List** is a component of a record, Jackson reads the declared generic element type directly:

~~~java
record OrderLine(String sku, int quantity) {}

record PurchaseOrder(String orderId, List<OrderLine> lines) {
    public PurchaseOrder {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(lines, "lines");
        lines = List.copyOf(lines);
    }
}
~~~

Corresponding JSON:

~~~json
{
  "orderId": "ORD-200",
  "lines": [
    {"sku":"BK-01","quantity":2},
    {"sku":"BK-02","quantity":1}
  ]
}
~~~

Inside the compact constructor, **List.copyOf(lines)** creates an unmodifiable list that also rejects **null** elements. Reassigning the **lines** parameter in the compact constructor causes the component field to receive this copy once the record finishes initializing.

However, if list elements are mutable objects, **List.copyOf** does not deep-copy each element. Because **OrderLine** is a record whose components are simple immutable types, the example is safe.

## 7. When JSON Property Names Differ from Java Component Names

External field names often follow **snake_case**, whereas Java identifiers follow **camelCase**.

Example JSON:

~~~json
{"order_id":"ORD-01","customer_name":"Mai"}
~~~

Use the **@JsonProperty** annotation on components to specify JSON names:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

record OrderInfo(
    @JsonProperty("order_id") String orderId,
    @JsonProperty("customer_name") String customerName
) {}
~~~

Jackson reads:

~~~java
OrderInfo order = mapper.readValue(json, OrderInfo.class);

System.out.println(order.orderId());       // ORD-01
System.out.println(order.customerName());  // Mai
~~~

When serialized back with the same mapper, the JSON field names will be **order_id** and **customer_name**.

**Import note:** In Jackson 3.x, the **JsonProperty** annotation remains in **com.fasterxml.jackson.annotation**, while the data-binding library uses **tools.jackson.***. This is the current package convention, not an instruction to revert to Jackson 2.

If an entire API follows one consistent naming convention, you can configure a naming strategy on the mapper instead of annotating every component. When a record only has a few special names, **@JsonProperty** is usually easier to read.

## 8. Missing Data, Null, Wrong Types, and Value Validation

Parsing JSON into a record does not mean the input data is automatically valid. Distinguish four scenarios:

| Scenario | Example | Appropriate action |
|---|---|---|
| Missing field | **{"name":"Lan"}**, missing **id** | Decide if required; enable missing-creator check or validate in constructor |
| Null field value | **{"id":null}** | Reject if required, or explicitly model an optional value |
| Wrong type | **{"quantity":"abc"}** | Report a mapping error; do not coerce arbitrary strings |
| Right type, invalid business value | **{"quantity":-5}** | Validate in constructor or validation layer |

### 8.1. Validation in a Compact Constructor

~~~java
public record UserRegistration(
        String email,
        int age
) {
    public UserRegistration {
        if (email == null || email.isBlank() || !email.contains("@")) {
            throw new IllegalArgumentException("Invalid email");
        }

        if (age < 0 || age > 130) {
            throw new IllegalArgumentException("Invalid age");
        }
    }
}
~~~

This is just a simple validation example, not a full email validator. In real systems, validation rules must match business requirements and data sources.

### 8.2. When Optional Fields May Be Omitted

If an API intentionally allows **note** to be absent or **null**, do not enable global **FAIL_ON_MISSING_CREATOR_PROPERTIES** and **FAIL_ON_NULL_CREATOR_PROPERTIES** across all record types and expect an optional component to work automatically.

One option is separating the ingestion DTO from the domain model and configuring policies per DTO; or using a mapping configuration that permits optional fields and normalizing inside the constructor:

~~~java
record Message(String id, String note) {
    public Message {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing id");
        }

        note = note == null ? "" : note;
    }
}
~~~

This example works with a mapper that does not enforce missing/null checks on every creator property. It represents an optional **note** as an empty string after normalization. If you genuinely need to distinguish "omitted," "sent as null," and "sent as empty string," choose a DTO model or mapping mechanism capable of preserving those three states.

**@JsonProperty(required = true)** and mapping options do not replace actual value validation. For instance, a string present in JSON containing only whitespace still needs validation if business rules forbid blank values.

### 8.3. Policy for Unknown JSON Fields

Jackson 3 ignores fields absent from the target type by default. For example, **User(String name)** can read an object containing an extra **role** field without using that role.

When input must conform to a strict contract, enable:

~~~java
JsonMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

When schema evolution compatibility is required, tolerating unknown fields can be an intentional design choice. Document the API contract clearly and validate required fields separately.

## 9. Reading and Writing UTF-8 JSON Files

For small or medium JSON files, you can combine Java NIO with Jackson. Use **Files.readString** and **Files.writeString** to explicitly control UTF-8 encoding.

Example reading a record from a file:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static Product loadProduct(Path path, JsonMapper mapper) throws java.io.IOException {
    String json = Files.readString(path, StandardCharsets.UTF_8);
    return mapper.readValue(json, Product.class);
}
~~~

Example writing a record to a file:

~~~java
static void saveProduct(
        Path path,
        Product product,
        JsonMapper mapper
) throws java.io.IOException {
    String json = mapper.writeValueAsString(product);
    Files.writeString(path, json, StandardCharsets.UTF_8);
}
~~~

Usage:

~~~java
Path inputPath = Path.of("data", "product.json");
Product product = loadProduct(inputPath, mapper);

Path outputPath = Path.of("data", "product-output.json");
saveProduct(outputPath, product, mapper);
~~~

**Files.readString** loads the entire file into memory. **Files.writeString** with default options creates the file if missing and overwrites existing content. The parent directory must exist; writes can fail due to permissions or disk errors.

If the program must prevent data loss when updating critical config files, consider writing to a temporary file and replacing the target file safely. When files are large, avoid reading everything into a single **String**; use Jackson's streaming API and bound resource usage.

Jackson also provides **readValue** and **writeValue** overloads for files, though the example above uses Java NIO to highlight the two distinct steps: reading/writing **UTF-8 text** and converting **JSON ↔ record**.

## 10. Pretty-Printing JSON and Handling Dates

### 10.1. Pretty-Printing JSON

To make JSON in files easier to read, build a mapper with indentation enabled:

~~~java
JsonMapper prettyMapper = JsonMapper.builder()
    .enable(SerializationFeature.INDENT_OUTPUT)
    .build();

String json = prettyMapper.writeValueAsString(product);
System.out.println(json);
~~~

Pretty printing changes only whitespace and line breaks; JSON semantics remain unchanged. Over the network, compact formatting reduces payload size; in human-readable files, pretty printing can be helpful.

### 10.2. java.time in Jackson 3

Jackson 3 builds support for **java.time** types such as **LocalDate** and **LocalDateTime** directly into databind. With Jackson 3, you do not need to add **jackson-datatype-jsr310** and register **JavaTimeModule** merely to use these types as in many older Jackson 2 guides.

Example:

~~~java
import java.time.LocalDate;
import com.fasterxml.jackson.annotation.JsonFormat;

record Meeting(
    String topic,
    @JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "yyyy-MM-dd")
    LocalDate date
) {}
~~~

Expected JSON:

~~~json
{"topic":"Learning Java","date":"2026-11-27"}
~~~

**@JsonFormat** specifies the date format per the JSON contract. For date-time values with time zones, choose **Instant**, **OffsetDateTime**, or **ZonedDateTime** appropriately and agree on time-zone representation; never treat a timezone-less date-time string as an absolute instant.

## 11. Handling JSON Errors and Mapping Errors

There are at least three categories of errors:

1. **JSON syntax errors**: missing quotes, braces, commas, or malformed numbers.
2. **Type-mapping errors**: a JSON value cannot convert to the target record component type, or a field is missing or invalid per configuration.
3. **Business errors**: data has valid types yet fails constraints in the constructor or validator.

In Jackson 3, JSON processing errors derive from **tools.jackson.core.JacksonException**, an **unchecked** exception (extending **RuntimeException**). Unlike Jackson 2, you do not need to declare **throws IOException** simply because you called **readValue(String, ...)**.

Example handling at an ingestion boundary:

~~~java
import tools.jackson.core.JacksonException;

static Product parseProduct(String json, JsonMapper mapper) {
    try {
        return mapper.readValue(json, Product.class);
    } catch (JacksonException exception) {
        throw new IllegalArgumentException(
            "JSON does not conform to Product contract", exception
        );
    }
}
~~~

**Note:** When a record's compact constructor throws **IllegalArgumentException**, Jackson may wrap it into a mapping exception carrying field-path context. Depending on the exception type, the application should also handle validation failures from the domain layer. Do not catch every **RuntimeException** and treat all of them as "invalid JSON," as that can hide unrelated programming bugs.

At HTTP boundaries, systems typically translate invalid input into an informative 4xx response while logging detailed diagnostics server-side. Never expose raw stack traces or sensitive data to API callers.

### 11.1. Validate Once Before Using Data

A sound structure:

~~~text
JSON string from client
         |
         v
Check size limits and input source
         |
         v
Jackson parses and maps to DTO record
         |
         v
Validate structure and business values
         |
         v
Convert to domain model / invoke service
         |
         v
Return result or appropriate error response
~~~

Separating these stages prevents JSON parsing from mixing with database queries or complex business logic.

## 12. When JSON Structure Is Dynamic: JsonNode

If you do not know the exact JSON structure ahead of time, or only need to inspect a few fields, use the **tree model** with **JsonNode**:

~~~java
import tools.jackson.databind.JsonNode;

JsonNode root = mapper.readTree("""
    {"event":"created","payload":{"id":"A-01"}}
    """);

String event = root.path("event").asText();
String id = root.path("payload").path("id").asText();

System.out.println(event + ": " + id);
~~~

**JsonNode** lets you navigate JSON as a tree without declaring a record upfront. Still, when data follows a clear contract, records provide stronger compile-time type safety and better maintainability.

You can combine both models: read JSON into a **JsonNode**, inspect a **type** discriminator field, and then map a subtree into the corresponding record. Never allow untrusted JSON to choose arbitrary Java class names for polymorphic deserialization.

## 13. Alternative: Gson 2.15.0

Gson offers a direct API for converting Java objects to JSON and vice versa. Version **2.15.0** was released in 2026 and supports records; Gson has supported records since the 2.10 series.

Add to Gradle:

~~~kotlin
dependencies {
    implementation("com.google.code.gson:gson:2.15.0")
}
~~~

Or Maven:

~~~xml
<dependency>
    <groupId>com.google.code.gson</groupId>
    <artifactId>gson</artifactId>
    <version>2.15.0</version>
</dependency>
~~~

Example with a record:

~~~java
import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.Strictness;

public class GsonRecordDemo {

    record Book(String isbn, String title, int pages) {}

    public static void main(String[] args) {
        Gson gson = new GsonBuilder()
            .setStrictness(Strictness.STRICT)
            .create();

        String json = """
            {"isbn":"978-01","title":"Java","pages":320}
            """;

        Book book = gson.fromJson(json, Book.class);

        System.out.println(book.title());
        System.out.println(gson.toJson(book));
    }
}
~~~

**setStrictness(Strictness.STRICT)** enforces strict JSON syntax compliance. Gson's official documentation notes that default reading mode can accept certain non-standard syntax for backward compatibility, so choose strictness deliberately for external input.

For generic lists, Gson uses **TypeToken** rather than Jackson's **TypeReference**:

~~~java
import com.google.gson.reflect.TypeToken;
import java.lang.reflect.Type;

Type type = new TypeToken<List<GsonRecordDemo.Book>>() {}.getType();
List<GsonRecordDemo.Book> books = gson.fromJson(jsonArray, type);
~~~

Gson works well when an application needs straightforward conversions without Jackson's advanced features. Still, both libraries require enforcing business constraints explicitly. **Gson** is described by its maintainers as being in maintenance mode, fixing existing issues; if you need newer data-binding capabilities, evaluate specific requirements before choosing.

## 14. Key Differences Between Jackson 3 and Older Guides

Many online tutorials written for Jackson 2.x remain conceptually helpful, yet their imports and configuration code do not transfer directly to Jackson 3:

| Topic | Current Jackson 3.x | What to avoid when copying old guides |
|---|---|---|
| Maven artifact | **tools.jackson.core:jackson-databind** | Confusing with 2.x groupId **com.fasterxml.jackson.core** |
| Databind package | **tools.jackson.databind** | Importing **com.fasterxml.jackson.databind** by mistake |
| Core annotations | Still **com.fasterxml.jackson.annotation** | Changing all annotations to non-existent **tools.jackson.annotation** |
| Mapper configuration | **JsonMapper.builder()...build()** | Relying on mutable reconfiguration after mapper creation |
| Unknown properties | **Ignored** by default in Jackson 3 | Assuming unknown fields are rejected by default |
| Null for primitives | **FAIL_ON_NULL_FOR_PRIMITIVES** enabled by default | Assuming JSON null automatically becomes 0 |
| JSON exceptions | **JacksonException** is unchecked | Catching Jackson 2's checked IOException-style **JsonProcessingException** |
| Java time / Optional | Built into Jackson 3 databind | Adding external Java 8 modules per Jackson 2 guides for basic types |

If a project uses a framework pre-configured for Jackson 2.x, do not blindly add Jackson 3 expecting the framework to pick up the new mapper automatically. Check which version the framework supports and keep dependencies consistent. For fresh Java 27 projects, Jackson 3 is an up-to-date choice.

## 15. Common Errors and Fixes

| Error | Cause | Fix |
|---|---|---|
| **ClassNotFoundException** or databind import error | Missing dependency or wrong Jackson 3 package | Check **tools.jackson.core** and **tools.jackson.databind** |
| JSON reads **null** or missing attributes | JSON field name mismatches record component | Check field names and use **@JsonProperty** when needed |
| **int** field receives invalid value | JSON null or non-numeric value | Enable null/missing checks, pick suitable types, validate input |
| Record accepts blank strings despite business rules | Jackson maps types only, not domain content rules | Validate in constructor or validator |
| Reading **List.class** and casting elements to record | Java erases generic type info | Use **TypeReference<List<Product>>** |
| Extra JSON fields fail to raise an error | Jackson 3 ignores unknown properties by default | Enable **FAIL_ON_UNKNOWN_PROPERTIES** if required by contract |
| Monetary numbers lose expected precision | Using **double** for decimals needing exactness | Use **BigDecimal** and agree on monetary conventions |
| Vietnamese text in JSON files is garbled | Wrong charset when reading/writing | Use UTF-8 consistently |
| Mutating a **List** component alters record state | Records do not enforce deep immutability | Use **List.copyOf** and immutable element types |
| Dates/times shift across time zones | Inconsistent format and timezone handling | Use **java.time** types with an explicit contract |
| Large JSON exhausts memory | Loading whole file with **readString** or **readTree** | Enforce size limits and consider streaming |
| Wrong import for Jackson 3 **JsonProperty** | Assuming every annotation moved to the new package | Use **com.fasterxml.jackson.annotation** for core annotations |
| Accepting arbitrary class names from JSON in polymorphic mapping | Trusting external input to pick instantiated types | Allowlist permitted subtypes and constrain external input |

## 16. Safety and Performance with External JSON

JSON coming from the network or external files must be treated as untrusted data.

**Bound inputs.** Avoid loading unbounded files or excessively deeply nested JSON into memory. Jackson Core provides depth and data-length limits (*stream read constraints*); applications should configure limits matching real JSON sizes alongside HTTP request limits.

**Never let JSON pick arbitrary Java types.** When handling multiple message variants, model them with an explicit set of DTOs/records and permitted discriminator types. Avoid enabling broad polymorphic mapping on untrusted input just to save code.

**Never implicitly trust a freshly parsed record.** Records do not validate emails, prices, identifiers, or authorization automatically. Validation and authorization remain the responsibility of the business layer.

**Do not overuse the tree model.** **JsonNode** is flexible, yet lacks the strong static contract of a record. For stable APIs, DTO records reduce casting bugs and clearly document expected data.

**Use streaming for large volumes.** For payloads with millions of elements, you do not have to load everything into a **List<Product>**. Jackson supports streaming parsers/generators to process incrementally; this is more complex and should be used when memory, throughput, or payload size genuinely demands it.

## 17. Self-Check Questions

Answer the following questions to verify your understanding:

1. Why can a record with a single **String name** component still accept **{"name":null}** if null-rejection is not configured and the constructor does not validate it?
2. When JSON contains an array of objects, why is **new TypeReference<List<Product>>() {}** better than **List.class**?
3. How do you map **customer_id** in JSON to a **customerId** component?
4. When should **FAIL_ON_UNKNOWN_PROPERTIES** be enabled, and when should extra fields be tolerated?
5. Why is **BigDecimal** more suitable than **double** for monetary calculations requiring decimal precision?
6. When a JSON file is very large, why might **Files.readString** or **mapper.readTree** be inappropriate?
7. What is the difference between a JSON syntax error, a mapping error, and a business-rule error?
8. Why does **JsonProperty** still reside in **com.fasterxml.jackson.annotation** even though databind uses **tools.jackson.databind**?

## 18. Key Takeaways

- JSON is a text format, whereas a record is a Java data structure; external libraries handle converting between them.
- Jackson 3.3.0 is a current choice for Java 27 using **tools.jackson.databind.json.JsonMapper**.
- **readValue** converts JSON to a record; **writeValueAsString** converts a record to JSON.
- Records are instantiated through their canonical constructor; use compact constructors to validate required fields and business rules.
- Nested JSON objects map to nested records; JSON arrays map to arrays or **List<T>**.
- Use **TypeReference** when reading generic root collections to preserve element types.
- Use **@JsonProperty** when JSON names differ from Java component names.
- In Jackson 3, unknown properties are ignored by default; enable strict checks when needed.
- Use UTF-8 when reading/writing JSON with Java NIO, and **BigDecimal** when decimal precision is required.
- Jackson 3 includes built-in support for **java.time** types; do not apply legacy Java 8 module registration guides.
- With Gson 2.15.0, use **Gson**, **TypeToken**, and **Strictness.STRICT** when strict JSON parsing is needed.
- Always bound input sizes, validate business rules, and choose streaming when data scale requires it.

## References

- [Jackson 3.3 release notes — FasterXML](https://github.com/FasterXML/jackson/wiki/Jackson-Release-3.3)
- [Jackson Databind 3.x — README and API examples](https://github.com/FasterXML/jackson-databind/blob/3.x/README.md)
- [Jackson 3 migration guide — package, configuration, and exception changes](https://github.com/FasterXML/jackson/blob/main/jackson3/MIGRATING_TO_JACKSON_3.md)
- [Jackson Databind 3.3.0 on Maven Central](https://central.sonatype.com/artifact/tools.jackson.core/jackson-databind/3.3.0)
- [Jackson 3.3.0 API — JsonMapper](https://javadoc.io/doc/tools.jackson.core/jackson-databind/3.3.0/tools.jackson.databind/tools/jackson/databind/json/JsonMapper.html)
- [Jackson 3 API — DeserializationFeature](https://javadoc.io/static/tools.jackson.core/jackson-databind/3.2.2/tools.jackson.databind/tools/jackson/databind/DeserializationFeature.html)
- [Gson — project homepage and current dependency](https://google.github.io/gson/)
- [Gson — Troubleshooting and JSON Strictness](https://google.github.io/gson/Troubleshooting.html)
- [Gson — Change Log (record support since 2.10)](https://google.github.io/gson/CHANGELOG.html)
- [Gson 2.15.0 on Maven Central](https://central.sonatype.com/artifact/com.google.code.gson/gson/2.15.0)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)
