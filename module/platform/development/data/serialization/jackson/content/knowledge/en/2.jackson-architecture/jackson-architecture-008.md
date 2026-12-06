# Distinguishing Core Features from Format-Specific Extensions

Jackson is often introduced as a JSON processing library for Java. However, the Jackson ecosystem also includes modules for other data formats such as YAML, XML, CSV, or binary formats. To understand this extensibility, it is necessary to distinguish **core data-processing capabilities** from **modules supporting a specific format**.

The core provides mechanisms for reading, writing, and mapping data. Format-specific modules provide ways to read or write a particular representation, such as YAML or XML, so the mapping mechanism can work with that format. Thanks to this organization, applications can reuse Java models and many mapping rules without rewriting all logic from scratch for each format.

## 1. Why Does Jackson Have a Core and Extensions?

A Java application may need to exchange data in many situations:

- A REST API exchanging JSON with browsers or mobile apps.
- Operations tools reading YAML configuration.
- Legacy integrations exchanging XML.
- Tabular data import/export pipelines using CSV.
- Two services needing a more compact binary representation than text.

These formats have different syntax and representation rules. JSON organizes data with objects and arrays; XML has elements, attributes, and namespaces; CSV represents data as rows and columns; YAML has configuration-friendly structural syntax; Smile and CBOR are binary formats.

If every format forced applications to write their own object-conversion engine, code would duplicate many parts such as property discovery, data type conversion, object instantiation, and error handling. Jackson separates shared mapping logic from format-specific syntax handling to reduce that duplication.

## 2. What Does Jackson's Core Handle?

In the common Jackson 2.x organization, the three foundational artifacts have the following roles:

| Component | Responsibility |
| --- | --- |
| `jackson-core` | Provides the streaming foundation for reading and writing JSON via parsers, generators, and tokens. |
| `jackson-annotations` | Provides metadata such as `@JsonProperty`, `@JsonIgnore`, `@JsonCreator` to describe rules linking Java types and data. |
| `jackson-databind` | Maps data with Java types via `ObjectMapper`, the `JsonNode` tree model, serializers, and deserializers. |

JSON is the format directly supported by the default core. For typical applications, you can use `ObjectMapper` to convert Java objects to JSON and back without controlling tokens manually.

Example:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.math.BigDecimal;

record Product(String code, BigDecimal price) {}

public class JsonExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        Product product = new Product("P-100", new BigDecimal("49.90"));

        String json = mapper.writeValueAsString(product);
        Product restored = mapper.readValue(json, Product.class);

        System.out.println(json);
        System.out.println(restored.price());
    }
}
```

`ObjectMapper` is the high-level API. It uses core's JSON read/write mechanisms and databind's mapping mechanisms. If lower-level control is needed, the application can use `JsonParser` and `JsonGenerator` directly from `jackson-core`.

## 3. What Are Format-Specific Extensions?

Format-specific extensions are typically provided via modules named `jackson-dataformat-*`. These modules supply parsers/generators or factories matching the syntax of the corresponding format. Databind can use those components to map data with Java types.

Some common modules:

| Format | Artifact in Jackson 2.x | Common APIs | Data Characteristics |
| --- | --- | --- | --- |
| YAML | `jackson-dataformat-yaml` | `YAMLMapper`, `YAMLFactory` | Human-readable data structure, commonly used for configuration. |
| XML | `jackson-dataformat-xml` | `XmlMapper`, `XmlFactory` | Has elements, attributes, namespaces, and XML-specific rules. |
| CSV | `jackson-dataformat-csv` | `CsvMapper`, `CsvSchema` | Tabular data, usually requires a schema to describe columns and headers. |
| Smile | `jackson-dataformat-smile` | `SmileFactory` | Binary representation following a data model similar to JSON. |
| CBOR | `jackson-dataformat-cbor` | `CBORFactory` | Structured binary format suited for certain data-exchange systems. |

Exact class names and capabilities of each module depend on the version. Examples in this article use the common APIs of the Jackson 2.x line; when implementing, follow the version managed by your project's dependency management.

Extensions do not make every format behave identically to JSON. They provide a bridge for Jackson to handle that format's syntax. The distinct traits of XML, CSV, or binary formats still need to be understood and configured appropriately.

## 4. Example: Using the Same Java Model with YAML

Suppose an application has a record:

```java
import java.math.BigDecimal;

public record Product(String code, BigDecimal price) {}
```

With the YAML module, the application can use `YAMLMapper` to write and read data:

```java
import com.fasterxml.jackson.dataformat.yaml.YAMLMapper;

import java.math.BigDecimal;

public class YamlExample {
    public static void main(String[] args) throws Exception {
        YAMLMapper mapper = new YAMLMapper();

        Product product = new Product("P-100", new BigDecimal("49.90"));

        String yaml = mapper.writeValueAsString(product);
        Product restored = mapper.readValue(yaml, Product.class);

        System.out.println(yaml);
        System.out.println(restored.code());
    }
}
```

The mapping idea remains familiar: a Java object is converted into a data representation and can be read back as a `Product`. The difference lies in the mapper/factory handling the YAML format. The application needs to add the `jackson-dataformat-yaml` module to its dependencies to use `YAMLMapper`.

If using Gradle and the project already manages Jackson versions with a BOM or dependency management, the declaration can take the form:

```groovy
dependencies {
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-yaml")
}
```

If the project does not manage versions centrally, you must declare a version compatible with the remaining Jackson artifacts. Do not mix versions from different release lines arbitrarily, as this can cause compatibility errors at runtime or compile time.

## 5. Other Formats Have Their Own Characteristics

### 5.1. XML: Has Specific Structures Beyond Objects and Arrays

`jackson-dataformat-xml` provides `XmlMapper` to map XML with Java types. High-level invocation looks similar:

```java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper mapper = new XmlMapper();

String xml = mapper.writeValueAsString(product);
Product restored = mapper.readValue(xml, Product.class);
```

However, XML has many concepts that do not correspond directly to JSON, such as attributes, namespaces, repeated elements, and mixed content. Therefore, when working with XML, you may need specific annotations or configuration to decide whether a Java property is represented as an element or attribute, what the element name is, and how element lists are handled.

Do not assume that the same DTO will automatically produce an XML structure matching an external system's contract. Inspect the actual XML and verify it against the recipient's schema or integration specification.

### 5.2. CSV: Row-and-Column Data

CSV fits tabular data, such as a product list with `code` and `price` columns. `CsvMapper` works with `CsvSchema` to describe the table structure:

```java
import com.fasterxml.jackson.dataformat.csv.CsvMapper;
import com.fasterxml.jackson.dataformat.csv.CsvSchema;

CsvMapper mapper = new CsvMapper();
CsvSchema schema = mapper.schemaFor(Product.class).withHeader();

String csv = mapper.writer(schema).writeValueAsString(product);
Product restored = mapper.readerFor(Product.class)
        .with(schema)
        .readValue(csv);
```

The schema helps define columns and header handling. CSV does not have rich nested structures like JSON or XML. If the Java model contains nested objects, lists, or complex data, you must decide how to flatten them into columns or choose a more suitable format.

### 5.3. Smile and CBOR: Binary Data

Smile and CBOR represent data in binary form rather than human-readable JSON text. With a matching format factory, the application can use databind to map objects:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.dataformat.smile.SmileFactory;

ObjectMapper mapper = new ObjectMapper(new SmileFactory());

byte[] payload = mapper.writeValueAsBytes(product);
Product restored = mapper.readValue(payload, Product.class);
```

Binary formats can be useful when both communicating endpoints support the same format and require suitable size or processing efficiency characteristics. In return, payloads are not convenient to read directly by eye or edit with standard text editors.

Choosing Smile or CBOR should be based on the receiving system's compatibility, operational requirements, observability tooling, and actual benchmark measurements. Do not assume a binary format is always faster or smaller in every scenario.

## 6. Distinguishing Dataformat Modules from Datatype Modules

A common point of confusion is that not every Jackson extension module adds a new data format.

**Dataformat modules** add support for reading/writing an external format, such as YAML, XML, CSV, Smile, or CBOR. They change or add how data is represented on the wire or in files.

**Datatype modules** add support for handling specific Java types during mapping. For example:

| Module | Added Support | Does It Create a New Exchange Format? |
| --- | --- | --- |
| `jackson-datatype-jsr310` | Java Time date/time types such as `LocalDate`, `Instant`, `LocalDateTime`. | No. It adds Java type mapping rules. |
| `jackson-datatype-jdk8` | Certain Java 8 types such as `Optional`. | No. It adds Java type support. |
| `jackson-dataformat-yaml` | Reading and writing YAML. | Yes. It adds a data format. |
| `jackson-dataformat-xml` | Reading and writing XML. | Yes. It adds a data format. |

For example, `JavaTimeModule` helps databind handle `LocalDate` or `Instant`. After registering the appropriate module, that date/time type can still be represented in JSON; the application does not switch to a new format because of it.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
```

Depending on configuration and the framework environment, some modules may be auto-discovered or registered automatically. When deterministic results are needed, inspect the actual `ObjectMapper` configuration rather than assuming a module on the classpath has definitely been applied.

## 7. Choosing a Format Based on the Data Contract

Do not choose a format solely because Jackson has a module supporting it. The format must fit the receiving system, intended usage, and data contract.

| Criterion | JSON | YAML | XML | CSV | Smile / CBOR |
| --- | --- | --- | --- | --- | --- |
| Human readability | Good | Good | Can be verbose with many tags | Good for simple tables | Low because it is binary |
| Nested structures | Good | Good | Good, per XML model | Limited | Good |
| Fit for tabular data | Can use array/object | Can use list/map | Possible but often verbose | Very suitable | Possible |
| Wide support in web APIs | Very common | Less common | Depends on integrated systems | Often used for import/export | Requires support on both sides |
| Schema/custom rule needs | Per JSON contract | Per YAML rules | Often needs attention to namespaces/schemas | Needs column and type definitions | Per system contract |

JSON is usually a sensible default for new REST APIs due to broad support. YAML fits many configuration files. XML often appears in integrations with existing XML contracts or needing XML features. CSV fits spreadsheet import/export. Smile/CBOR should only be chosen when both sides support them and the benefits are verified.

## 8. Notes When Integrating with Spring Boot

In Spring Boot Web applications, `ObjectMapper` is typically configured by the framework and used via HTTP message converters to read requests or write JSON responses. If you want endpoints to support XML, YAML, or another media type, adding the dataformat dependency may be a necessary part, but is not necessarily sufficient.

You also need to consider:

- Whether the corresponding HTTP message converter is registered.
- Whether the request/response `Content-Type` and `Accept` headers match.
- Whether the actual structure matches the contract expected by clients.
- Whether `ObjectMapper` or the specialized mapper uses the right modules and configuration.
- Whether Java types, dates/times, enums, nulls, and collections are represented consistently.

An application using `ObjectMapper` for JSON does not automatically turn every endpoint into one supporting every format Jackson can read. Support at the HTTP layer also depends on the framework's converters and content negotiation.

## 9. How to Remember the Architecture

- **Core processing:** provides parsers/generators and Java-level data mapping mechanisms.
- **Format-specific extensions:** add reading/writing support for YAML, XML, CSV, or other formats.
- **Java-type extensions:** add support for types such as `LocalDate`, `Instant`, or `Optional` without creating a new exchange format.
- **Annotations:** declare metadata; the mapping mechanism reads that metadata and applies rules.
- **Mapper:** the high-level entry point allowing applications to work with Java objects rather than handling tokens manually.

When a new format is needed, look for the matching dataformat module and check the mapper/factory it provides. When the format is right but a Java type is not mapped as desired, check datatype modules or custom serializers/deserializers. When you only need to rename or control a property, annotations or databind configuration are usually the more suitable place.
