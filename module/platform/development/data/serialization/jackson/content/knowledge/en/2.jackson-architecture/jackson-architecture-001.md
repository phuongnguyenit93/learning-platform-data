# Roles of the Streaming Layer, Annotation Layer, and Mapping Layer

Jackson is organized into multiple cooperating components. When working with JSON, you typically encounter three main layers: the **streaming layer** in `jackson-core`, the **annotation layer** in `jackson-annotations`, and the **data-binding (mapping) layer** in `jackson-databind`.

These three layers address three different questions:

- How is JSON data read and written at the structural and token level?
- Where can mapping rules between JSON and Java be declared?
- How are JSON tokens converted into Java objects and vice versa?

Understanding the responsibility boundaries of each layer helps you choose the right API, know where to configure settings when JSON output is not as expected, and avoid confusing syntax parsing with object mapping.

## 1. Overall Architectural Picture

In Jackson, the three common components have a complementary relationship:

```text
                  Java Application
                         │
                         ▼
                jackson-databind
             ObjectMapper / ObjectReader
             ObjectWriter / JsonNode
                         │
            uses parser and generator
                         ▼
                  jackson-core
            JsonFactory / JsonParser
                  JsonGenerator
                         │
              reads or writes JSON
                         ▼
                   JSON input/output

  jackson-annotations provides metadata
  for databind to understand mapping rules
```

You can think of `jackson-core` as the foundation for stream-level JSON processing, `jackson-annotations` as the place to declare metadata for Java models, and `jackson-databind` as the layer connecting JSON data to Java types. In typical usage, the application calls databind APIs; databind relies on core to read or write JSON and uses annotations when determining how to map data.

This is a separation of responsibilities, not three mandatory steps that a developer must manually invoke sequentially in every program. When using `ObjectMapper`, most of the coordination between components is already handled by the library.

## 2. The Streaming Layer: jackson-core

`jackson-core` provides the foundation for reading and writing JSON. It focuses on JSON syntax and structure without needing to know whether that data represents an `Order`, a `Customer`, or any specific business type.

### 2.1. Reading JSON into Tokens

When reading JSON, a parser analyzes the input content and provides a sequence of tokens. For example, given the JSON:

```json
{
  "id": "DH-1001",
  "paid": true,
  "items": ["book", "pen"]
}
```

The parser can sequentially emit corresponding tokens such as:

```text
START_OBJECT
FIELD_NAME       "id"
VALUE_STRING     "DH-1001"
FIELD_NAME       "paid"
VALUE_TRUE
FIELD_NAME       "items"
START_ARRAY
VALUE_STRING     "book"
VALUE_STRING     "pen"
END_ARRAY
END_OBJECT
```

Tokens describe JSON structure: the start/end of an object or array, field names, and string, number, boolean, or null values. `JsonParser` is a streaming read API: the program can process each token as it is read.

### 2.2. Writing JSON with a Generator

On the write side, `JsonGenerator` provides operations to emit JSON structure. The program explicitly writes the object start, field names, values, and object end. The generator is responsible for producing valid JSON syntax according to the sequence of operations invoked.

An example illustrating how to write a JSON object:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;

import java.io.StringWriter;

public class CoreWriteExample {
    public static void main(String[] args) throws Exception {
        StringWriter output = new StringWriter();
        JsonFactory factory = new JsonFactory();

        try (JsonGenerator generator = factory.createGenerator(output)) {
            generator.writeStartObject();
            generator.writeStringField("id", "DH-1001");
            generator.writeBooleanField("paid", true);
            generator.writeEndObject();
        }

        System.out.println(output);
    }
}
```

The result is a JSON object with two fields, `id` and `paid`. This example works directly with JSON syntax; no `Order` class is automatically created or read by Jackson.

### 2.3. When to Use the Streaming API?

The Streaming API is suitable when:

- The JSON file or payload is very large and you do not want to hold the entire structure in memory.
- You only need to read a few fields from a data stream.
- You need control over the read/write order and how each element is processed.
- You are building a low-level data processing component or a custom format.

Because the program controls token traversal itself, streaming can save memory and allow early processing of partial data. In return, the code must manually manage parser/generator state and nested structures. For typical business payloads, this approach can be more verbose than necessary.

## 3. The Annotation Layer: jackson-annotations

`jackson-annotations` provides annotations to describe how a Java property or type relates to JSON. Annotations are metadata attached to a class, constructor, method, or field. Annotations themselves do not read JSON, create objects, or write JSON on their own.

The component that interprets metadata in the standard mapping flow is databind. In other words, annotations declare the rules; `ObjectMapper` and Jackson's introspection mechanisms use those rules when serializing or deserializing.

### 3.1. Controlling Property Names with JsonProperty

Java property names and field names in a JSON contract do not necessarily have to match. `@JsonProperty` lets you specify the JSON name to use.

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record Customer(
        @JsonProperty("customer_id") String id,
        String name
) {}
```

With the rule above, the `id` property is represented by the name `customer_id` in JSON. When reading JSON, Jackson databind also relies on this metadata to map the `customer_id` field back to the `id` component of the record.

### 3.2. Ignoring Properties with JsonIgnore

`@JsonIgnore` marks a property to be ignored according to Jackson's processing rules. For example:

```java
import com.fasterxml.jackson.annotation.JsonIgnore;

public class Account {
    private String username;

    @JsonIgnore
    private String internalNote;

    // Constructor, getters, and setters are omitted to focus on the annotation.
}
```

In a model consistent with the introspection rules in use, `internalNote` will not be included in the JSON representation and will not be bound as an ignored property. When applying this to a real class, you need to consider the annotation placement on the field, getter, setter, or constructor parameter, and how Jackson merges those properties.

### 3.3. Common Annotations

| Annotation | Common Purpose |
| --- | --- |
| `@JsonProperty` | Specifies the JSON property name or declares a property with a specific name. |
| `@JsonIgnore` | Ignores a property during JSON processing. |
| `@JsonAlias` | Declares additional accepted names during deserialization. |
| `@JsonCreator` | Specifies the constructor or factory method used to create an object during deserialization. |
| `@JsonFormat` | Customizes how certain data types are represented/parsed, such as date/time formats. |
| `@JsonInclude` | Specifies conditions for including a property in JSON during serialization. |
| `@JsonPropertyOrder` | Hints at property ordering when writing JSON. |
| `@JsonTypeInfo` | Describes how type information is included in JSON for certain polymorphic models. |

Not every annotation has the same effect in both directions. Some annotations primarily affect serialization, some primarily affect deserialization, and some apply to both. You need to understand the exact purpose of each annotation rather than assuming every annotation merely renames a field.

Annotations keep mapping rules close to the Java model, making them easy to read and convenient when the rules belong to that data type itself. If a type requires different JSON representations depending on the API or context, configuring via `ObjectMapper`, mix-ins, or custom serializers/deserializers may be more appropriate than hardcoding a single rule onto the class.

## 4. The Mapping Layer: jackson-databind

`jackson-databind` provides the mapping mechanism between JSON structures and Java types. This is the layer most applications use directly when they want to work with objects instead of manipulating tokens manually.

The most familiar API is `ObjectMapper`. It coordinates reading JSON, determining target types, instantiating objects, reading properties, and converting objects into JSON. During this process, databind uses the parser/generator from core and metadata from annotations when present.

### 4.1. ObjectMapper: Bidirectional Mapping

For example, an application has a DTO:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

import java.math.BigDecimal;

public record Order(
        @JsonProperty("order_id") String id,
        BigDecimal amount,
        boolean paid
) {}
```

The application can convert between objects and JSON as follows:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class DatabindExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        Order order = new Order("DH-1001", new BigDecimal("129.50"), true);

        // Java object -> JSON
        String json = mapper.writeValueAsString(order);

        // JSON -> Java object
        Order restored = mapper.readValue(json, Order.class);

        System.out.println(json);
        System.out.println(restored.id());
    }
}
```

When `writeValueAsString` is called, databind discovers the properties to write, applies relevant metadata, and instructs the JSON writing mechanism to produce the output. When `readValue` is called, databind reads the JSON structure, determines how to instantiate `Order`, maps `order_id` to `id`, and converts values to the corresponding Java types.

This is why you do not need to manually write JSON strings or iterate over tokens in normal scenarios. Databind provides an abstraction layer for working at the object level.

### 4.2. Object Tree with JsonNode

JSON structures are not always fixed or already backed by a corresponding Java class. Databind also provides a tree model, allowing JSON to be read into a tree of nodes:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public class TreeExample {
    public static void main(String[] args) throws Exception {
        String json = """
                {
                  "id": "DH-1001",
                  "amount": 129.50,
                  "paid": true
                }
                """;

        ObjectMapper mapper = new ObjectMapper();
        JsonNode root = mapper.readTree(json);

        String id = root.path("id").asText();
        boolean paid = root.path("paid").asBoolean();

        System.out.println(id + ": " + paid);
    }
}
```

`JsonNode` is useful when you need to check whether a field exists, traverse dynamic structures, or extract only a subset of data without defining a DTO yet. The tree model is more convenient than streaming when multiple accesses or navigation across the structure are needed, though it typically requires holding the data tree in memory.

### 4.3. Generic Types and JavaType

When reading a concrete type, `Order.class` is sufficient to specify the target type. For generic collections such as `List<Order>`, passing only `List.class` does not preserve element type information due to Java type erasure.

Databind provides `TypeReference` or `JavaType` to describe generic types:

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

With full type information, databind can map each element in the JSON array into an `Order` instead of creating maps or untyped objects.

## 5. How the Three Layers Cooperate During Deserialization

Suppose an application receives JSON and wants to create a `Customer` annotated with `@JsonProperty("customer_id")`.

```text
JSON input
   │
   ▼
jackson-core
JsonParser reads structure and emits tokens
   │
   ▼
jackson-databind
Determines Customer type and object creation rules
   │
   ├── reads metadata from jackson-annotations
   │      @JsonProperty("customer_id")
   │
   ├── maps tokens to corresponding properties
   │
   ▼
Customer object
```

In the serialization direction, the flow of responsibilities goes in reverse:

```text
Customer object
   │
   ▼
jackson-databind
Determines properties to write and applies annotations
   │
   ▼
jackson-core
JsonGenerator writes JSON structure
   │
   ▼
JSON output
```

The key point is that annotations do not replace the parser, generator, or databind. Annotations only describe metadata. Core handles JSON structure. Databind connects that structure to Java objects.

## 6. Which Layer to Choose for Each Need?

| Need | Suitable Component | Reason |
| --- | --- | --- |
| Reading large JSON element by element | `jackson-core` | Streaming parser enables sequential token processing. |
| Writing JSON manually field by field | `jackson-core` | Generator allows direct control over the structure being written. |
| Renaming a DTO's JSON field | `jackson-annotations` combined with databind | Annotations declare the name; databind interprets it during mapping. |
| Converting JSON to a DTO | `jackson-databind` | Databind performs object mapping. |
| Converting a DTO to JSON | `jackson-databind` | Databind selects properties and writes via core. |
| Reading JSON without a fixed model | Databind tree model or core streaming | Choose tree if structural access is needed; choose streaming for sequential, memory-efficient processing. |
| Creating multiple representations for the same type | Databind config, mix-ins, or serializers/deserializers | Rules can depend on context rather than being fixed in class annotations. |

In a typical Spring Boot Web application, you usually declare DTOs and let HTTP message converters use a configured `ObjectMapper`. You only need to work directly with core when token-level control or large-stream processing is required; only add annotations when you want to describe mapping rules that belong with the model.

## 7. Distinguishing Errors by the Responsible Layer

Understanding the architecture also helps isolate errors:

- **JSON syntax errors:** the input content is not valid JSON, such as a missing comma or mismatched brackets. This is an error during core's parsing phase.
- **Type mapping errors:** JSON is valid, but a value cannot be converted to the expected Java type, such as a string that cannot be parsed as a number. The error occurs while databind converts the value.
- **Wrong property name:** JSON uses a different name than the property databind recognizes. Check annotations, naming strategies, and property discovery configuration.
- **Cannot instantiate object:** the Java type lacks a suitable constructor/factory or object-creation metadata is incorrect. Check constructors, records, `@JsonCreator`, and related settings.
- **Missing or extra fields in output JSON:** check annotations such as `@JsonIgnore`, `@JsonInclude`, recognized getters/fields, and serialization configuration.

Do not assume every JSON-related error is an annotation or `ObjectMapper` bug. Determine whether the error occurred when the parser read syntax, when databind converted types, or when metadata caused properties to be interpreted differently than expected.

## 8. Key Takeaways When Using the Three Layers

1. `jackson-core` processes JSON at the stream level: the parser reads tokens, and the generator writes tokens.
2. `jackson-annotations` provides metadata to describe mapping rules on Java types.
3. `jackson-databind` maps between JSON and Java objects; `ObjectMapper` is the common high-level API.
4. Databind uses core to read/write JSON and can interpret annotations during the mapping process.
5. Streaming provides fine-grained control and sequential processing; the tree model enables flexible JSON structure access; object binding fits DTOs with well-defined types.
6. Choosing the right layer for the job makes code easier to understand and helps pinpoint where to investigate when errors occur.

When you see code using `ObjectMapper`, understand that the application is using the high-level mapping layer. When you see `JsonParser` or `JsonGenerator`, that is direct manipulation at the streaming layer. When you see `@JsonProperty` or `@JsonIgnore`, that is metadata declaring how databind should interpret the Java model during data exchange.
