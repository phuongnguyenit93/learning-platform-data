# Creating ObjectWriter by Data Type and Formatting

`ObjectMapper` is the central component for configuring and executing conversions between Java objects and JSON. In an application, the mapper is usually configured once and then reused. However, each place that writes JSON may require a different root data type, format, or serialization option.

`ObjectWriter` addresses this need. It is a JSON writer created from `ObjectMapper`, carrying serialization configuration for a single use or a group of uses. You can create a writer for a concrete Java type, a generic type, compact JSON, human-readable JSON, or a custom set of options.

Crucially, `ObjectWriter` is immutable and safe to reuse across multiple threads. When modifying a writer's configuration, Jackson returns a new writer; the configuration of the mapper and the previous writer remains unchanged.

## 1. Distinguishing ObjectMapper and ObjectWriter

These types have related but distinct responsibilities:

| Component | Responsibility |
|---|---|
| `ObjectMapper` | Global configuration, module registration, mapping rules, serializers/deserializers, and executing both serialization and deserialization. |
| `ObjectWriter` | Writing objects into JSON with a selected root type and serialization configuration. |
| `ObjectReader` | Reading JSON according to a selected target type and deserialization configuration. |

One mapper can produce multiple writers for different purposes:

~~~text
                         ObjectMapper
                              |
             +----------------+----------------+
             |                |                |
             v                v                v
       ObjectWriter      ObjectWriter      ObjectWriter
       OrderResponse     List<Order>       OrderResponse
       JSON compact      JSON pretty       JSON compact
~~~

For example, an API can return compact JSON to reduce payload size, while an export feature generates indented JSON for human readability. Both share one mapper with registered modules and global mapping rules, while using two separate writers.

There is no need to create a new `ObjectMapper` per request merely to change formatting. Doing so scatters configuration, increases initialization overhead, and easily leads to inconsistent serialization behavior across the application.

## 2. Creating ObjectWriter for a Concrete Java Type

The most basic approach is calling `writerFor(Class)`:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectWriter;
import com.fasterxml.jackson.databind.json.JsonMapper;

public record OrderResponse(
    String orderId,
    String customerName,
    int itemCount
) {}

ObjectMapper mapper = JsonMapper.builder().build();

ObjectWriter orderWriter =
    mapper.writerFor(OrderResponse.class);

OrderResponse order =
    new OrderResponse("ORD-100", "Linh", 3);

String json = orderWriter.writeValueAsString(order);
~~~

`writerFor(OrderResponse.class)` supplies the root type that the writer uses when resolving a serializer. This makes the writer's intent clear and lets Jackson prepare the serializer for that type when possible.

You can name writers by their role so code expresses intent clearly:

~~~java
ObjectWriter orderResponseWriter =
    mapper.writerFor(OrderResponse.class);

ObjectWriter customerResponseWriter =
    mapper.writerFor(CustomerResponse.class);
~~~

When a service writes multiple response types, writers with dedicated root types prevent calling `mapper.writeValueAsString(Object)` everywhere without stating the expected data type.

The writer's root type informs serialization. It does not replace business validation and does not automatically guarantee that the object holds valid data under the API contract.

## 3. Creating a Writer for Generic Types

Java has type erasure: generic type parameter information is typically not preserved at runtime if only `List.class` is passed. Therefore, when writing a collection where the element type matters, supply the complete generic type.

Using `TypeReference`:

~~~java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectWriter;
import java.util.List;

ObjectWriter ordersWriter = mapper.writerFor(
    new TypeReference<List<OrderResponse>>() {}
);

List<OrderResponse> orders = List.of(
    new OrderResponse("ORD-100", "Linh", 3),
    new OrderResponse("ORD-101", "Minh", 1)
);

String json = ordersWriter.writeValueAsString(orders);
~~~

If you only use:

~~~java
ObjectWriter writer = mapper.writerFor(List.class);
~~~

Jackson only receives `List` as the root type, with no declared information that the elements are `OrderResponse`. When element-type serializers, generic types, or polymorphic types are involved, complete type information can affect the serialized output.

Another approach is building a `JavaType` via `TypeFactory`:

~~~java
import com.fasterxml.jackson.databind.JavaType;

JavaType orderListType = mapper.getTypeFactory()
    .constructCollectionType(List.class, OrderResponse.class);

ObjectWriter ordersWriter = mapper.writerFor(orderListType);
~~~

`JavaType` is useful when the target type is constructed dynamically—for instance, a collection or map whose type arguments are determined from runtime metadata. For generic types fixed in source code, `TypeReference` is usually easier to read.

## 4. Writing Compact JSON vs. Indented JSON

By default, Jackson typically writes JSON in compact form: omitting extra whitespace and newlines added purely for formatting.

Example:

~~~json
{"orderId":"ORD-100","customerName":"Linh","itemCount":3}
~~~

To produce human-readable JSON, enable `SerializationFeature.INDENT_OUTPUT` specifically on the writer:

~~~java
import com.fasterxml.jackson.databind.SerializationFeature;

ObjectWriter compactWriter =
    mapper.writerFor(OrderResponse.class);

ObjectWriter prettyWriter =
    compactWriter.with(SerializationFeature.INDENT_OUTPUT);

String compactJson = compactWriter.writeValueAsString(order);
String prettyJson = prettyWriter.writeValueAsString(order);
~~~

The pretty JSON output looks like:

~~~json
{
  "orderId" : "ORD-100",
  "customerName" : "Linh",
  "itemCount" : 3
}
~~~

Both JSON strings represent the same object. The difference lies in whitespace, newlines, and indentation. Pretty JSON is useful for exported files, human-readable logs, or sample data; compact JSON is typically better suited for high-volume API traffic.

You can create a pretty writer directly from the mapper:

~~~java
ObjectWriter prettyOrderWriter = mapper
    .writerFor(OrderResponse.class)
    .with(SerializationFeature.INDENT_OUTPUT);
~~~

This option applies only to the newly created writer. The mapper itself is not switched to pretty mode for other serializations.

Do not enable `INDENT_OUTPUT` globally just because one export feature needs readable JSON. If API endpoints and exports share the same mapper, enabling it globally alters the size and format of responses everywhere JSON is written.

## 5. Customizing Indentation with PrettyPrinter

If you need control over line breaks and indentation, you can supply a custom `PrettyPrinter`. Jackson provides `DefaultPrettyPrinter` and `DefaultIndenter` to construct common formats.

Example using two spaces for objects and arrays:

~~~java
import com.fasterxml.jackson.core.util.DefaultIndenter;
import com.fasterxml.jackson.core.util.DefaultPrettyPrinter;

DefaultIndenter indenter =
    new DefaultIndenter("  ", "\n");

DefaultPrettyPrinter prettyPrinter =
    new DefaultPrettyPrinter()
        .withObjectIndenter(indenter)
        .withArrayIndenter(indenter);

ObjectWriter customPrettyWriter = mapper
    .writerFor(OrderResponse.class)
    .with(prettyPrinter);

String json = customPrettyWriter.writeValueAsString(order);
~~~

Here:

- `DefaultIndenter("  ", "\n")` specifies the indentation string and newline sequence.
- `withObjectIndenter(...)` applies the indenter to object properties.
- `withArrayIndenter(...)` applies the indenter to array elements.
- `with(prettyPrinter)` attaches the printer to the writer.

You can choose a different indenter for arrays if you want short arrays on a single line or custom formatting. However, weigh readability and consistency before inventing overly unusual formats.

PrettyPrinter controls how delimiters and whitespace are emitted. It does not change data semantics, filter fields, or replace annotations controlling property names or ordering.

## 6. Setting Per-Writer Serialization Options

Beyond root type and pretty printing, `ObjectWriter` can accept other serialization options. This is useful when the same Java type is emitted for different purposes.

For instance, one writer emits timestamps as ISO-8601 strings while another uses numeric timestamps. Assuming the mapper has registered `JavaTimeModule`:

~~~java
ObjectWriter isoTimeWriter = mapper
    .writerFor(EventResponse.class)
    .without(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

ObjectWriter timestampWriter = mapper
    .writerFor(EventResponse.class)
    .with(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
~~~

Both writers share the same root type yet emit dates/times differently. Multiple representations like this should only be provided when the exchange contract explicitly specifies or permits them.

Another option is sorting Map keys:

~~~java
ObjectWriter orderedMapWriter = mapper
    .writerFor(Map.class)
    .with(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS);
~~~

This option applies to Map entries. It does not automatically dictate property order for every Java bean. If a DTO's field order must remain stable, declare `@JsonPropertyOrder` on that type or configure the mapper appropriately.

You can combine options on the same writer:

~~~java
ObjectWriter exportWriter = mapper
    .writerFor(OrderResponse.class)
    .with(SerializationFeature.INDENT_OUTPUT)
    .without(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
~~~

Each `with(...)` or `without(...)` call creates a new writer configuration. You can assign the result to a new variable or chain calls as shown. Read the configuration chain from left to right to see which options the final writer holds.

## 7. ObjectWriter Is Immutable and Reusable

`ObjectWriter` is designed to be reusable and safe across multiple threads. Configuration methods like `with`, `without`, or `forType` return a configured writer without mutating the original writer.

Example:

~~~java
ObjectWriter baseWriter =
    mapper.writerFor(OrderResponse.class);

ObjectWriter prettyWriter =
    baseWriter.with(SerializationFeature.INDENT_OUTPUT);

ObjectWriter compactWriter =
    baseWriter.without(SerializationFeature.INDENT_OUTPUT);
~~~

The three variables reference three writer configurations that can be used independently. Creating `prettyWriter` does not switch `baseWriter` to pretty output.

Immutability lets you keep writers inside a service or component for reuse:

~~~java
public final class OrderJsonExporter {
    private final ObjectWriter compactWriter;
    private final ObjectWriter prettyWriter;

    public OrderJsonExporter(ObjectMapper mapper) {
        this.compactWriter = mapper.writerFor(OrderResponse.class);
        this.prettyWriter = compactWriter.with(
            SerializationFeature.INDENT_OUTPUT
        );
    }

    public String exportCompact(OrderResponse order) throws JsonProcessingException {
        return compactWriter.writeValueAsString(order);
    }

    public String exportReadable(OrderResponse order) throws JsonProcessingException {
        return prettyWriter.writeValueAsString(order);
    }
}
~~~

The snippet requires importing `JsonProcessingException` and `SerializationFeature`. In a Spring application, the mapper can be injected from shared configuration; the exporter simply holds writers for the two export formats.

Finish configuring `ObjectMapper` before creating and sharing writers. The mapper is also designed to be shared once configuration is complete, but you should not continually alter modules, serializers, or features on a mapper used by multiple components.

## 8. Writing to String, OutputStream, or Writer

`ObjectWriter` offers multiple ways to write output depending on the destination.

Write to a String when returning a response, comparing JSON in tests, or passing data to a subsequent processing step:

~~~java
String json = orderWriter.writeValueAsString(order);
~~~

Write directly to an OutputStream when exporting files or sending data to a byte stream:

~~~java
try (OutputStream output = Files.newOutputStream(outputPath)) {
    prettyOrderWriter.writeValue(output, order);
}
~~~

Write to a `Writer` when the destination is a character stream:

~~~java
try (Writer output = Files.newBufferedWriter(outputPath, StandardCharsets.UTF_8)) {
    prettyOrderWriter.writeValue(output, order);
}
~~~

The file-writing examples require importing the corresponding types from `java.io` and `java.nio.file`. Closing the stream is the responsibility of the code that created it; try-with-resources ensures the resource is closed after writing.

Writing directly to a stream avoids allocating a large intermediate JSON string in memory. However, handle IOException and stream lifecycles properly. Never share the same OutputStream across concurrent requests without synchronization and clear ownership management.

## 9. Selecting Writers by Data Type and Output Purpose

A service can create writers tailored to each response type and format:

~~~java
public final class JsonWriters {
    private final ObjectWriter orderCompact;
    private final ObjectWriter orderPretty;
    private final ObjectWriter orderListCompact;

    public JsonWriters(ObjectMapper mapper) {
        this.orderCompact = mapper.writerFor(OrderResponse.class);

        this.orderPretty = orderCompact.with(
            SerializationFeature.INDENT_OUTPUT
        );

        this.orderListCompact = mapper.writerFor(
            new TypeReference<List<OrderResponse>>() {}
        );
    }

    public String writeOrder(OrderResponse order)
            throws JsonProcessingException {
        return orderCompact.writeValueAsString(order);
    }

    public String writeOrderForDownload(OrderResponse order)
            throws JsonProcessingException {
        return orderPretty.writeValueAsString(order);
    }

    public String writeOrders(List<OrderResponse> orders)
            throws JsonProcessingException {
        return orderListCompact.writeValueAsString(orders);
    }
}
~~~

Required imports:

~~~java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectWriter;
import com.fasterxml.jackson.databind.SerializationFeature;
import java.util.List;
~~~

This example defines three writers with clear purposes:

- `orderCompact` writes a single order with root type `OrderResponse`.
- `orderPretty` writes the same order type with indentation.
- `orderListCompact` writes a collection while preserving generic element type info.

In real code, it is not necessary to build a registry class for every writer. If you only have one or two simple cases, creating the writer inside the consuming component is enough. When many places share a type and format, centralizing writers reduces repetitive setup.

## 10. Common Pitfalls

### Mutating ObjectMapper for a Single Data Export

Enabling `INDENT_OUTPUT` on a shared mapper can cause every user of that mapper to receive indented JSON. Create a writer with dedicated options so the scope of change stays explicit.

### Using ObjectWriter Without Generic Type Information

`writerFor(List.class)` does not retain element types like `List<OrderResponse>`. When element types matter, use `TypeReference` or `JavaType`.

### Assuming Pretty Printing Alters JSON Structure

PrettyPrinter only modifies whitespace and newlines. It does not turn an array into an object, strip nulls, rename fields, or validate business data.

### Relying on Property Order as a Way to Sign JSON

JSON object field ordering is typically not semantically meaningful in exchange contracts. If a system requires canonical JSON for signing or hashing, use a well-defined canonicalization rule. Simply enabling pretty printing or sorting Maps is insufficient for a complete canonical format.

### Creating a New ObjectMapper for Every Write

This can lead to differing modules and settings across requests while repeating initialization costs. Configure the mapper once, then create immutable writers per type and formatting style.

### Confusing ObjectWriter with ObjectReader

`ObjectWriter` is strictly for serialization. When configuring JSON reads by target type, use an `ObjectReader` created from the mapper, such as `mapper.readerFor(OrderResponse.class)`.

## 11. Testing Writers in Unit Tests

A good test verifies both JSON content and writer independence.

Example using JUnit:

~~~java
@Test
void shouldCreateCompactAndPrettyWritersForOrder() throws Exception {
    ObjectMapper mapper = JsonMapper.builder().build();

    ObjectWriter compactWriter =
        mapper.writerFor(OrderResponse.class);

    ObjectWriter prettyWriter =
        compactWriter.with(SerializationFeature.INDENT_OUTPUT);

    OrderResponse order =
        new OrderResponse("ORD-100", "Linh", 3);

    String compact = compactWriter.writeValueAsString(order);
    String pretty = prettyWriter.writeValueAsString(order);

    assertFalse(compact.contains("\n"));
    assertTrue(pretty.contains("\n"));

    JsonNode compactTree = mapper.readTree(compact);
    JsonNode prettyTree = mapper.readTree(pretty);

    assertEquals(compactTree, prettyTree);
}
~~~

This test assumes imports for `org.junit.jupiter.api.Test`, JUnit assertions, `JsonMapper`, `ObjectMapper`, `ObjectWriter`, `SerializationFeature`, and `JsonNode`. `OrderResponse` is the record defined in the earlier example.

This test confirms:

- The compact writer adds no formatting newlines.
- The pretty writer includes newlines.
- Both outputs represent the exact same JSON tree.
- Creating the pretty writer did not alter the output of the compact writer.

For generic writers, add tests with multi-element collections to verify the array structure and element data types. For writers using date/time modules or custom serializers, include fixtures checking the exact wire format expected by consumers.

## Conclusion

`ObjectWriter` lets you create dedicated serialization configurations per Java type and presentation style without modifying a shared mapper. Use `writerFor` for concrete types, `TypeReference` or `JavaType` for generic types, and configure pretty printing or serialization features directly on the writer.

Because writers are immutable and reusable, applications can pre-build writers for responses, exports, or collections. Verifying output JSON by parsing it back and comparing trees confirms that formatting changes did not inadvertently alter contract data.
