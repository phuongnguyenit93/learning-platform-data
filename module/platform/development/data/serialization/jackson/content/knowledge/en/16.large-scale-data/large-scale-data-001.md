# Choosing Partial Reading Instead of Building the Full Object Graph

When JSON contains hundreds of thousands of records or very large nested objects, reading the entire document into a Java list or a `JsonNode` tree can consume a lot of memory. The application must hold many objects, collections, strings, and nodes in the heap simultaneously, even parts of the data that do not need to be processed right away.

Jackson provides the Streaming API to read JSON sequentially token by token. By combining the Streaming API with element-by-element data binding, the application can process one record, finish the work for that record, and then move on to the next one. This approach reduces the amount of data that must be kept in memory at the same time.

The choice between reading the full object graph and reading partially depends on data size, JSON structure, access requirements, and how the application processes the results. Streaming is not always necessary; it is appropriate when memory cost or the latency of waiting for the entire document becomes a practical problem.

## 1. The Object Graph Created from JSON

Suppose a file contains a list of orders:

~~~json
{
  "orders": [
    {
      "id": "ORD-001",
      "customer": {
        "name": "An",
        "email": "an@example.com"
      },
      "items": [
        {"sku": "KB-01", "quantity": 2},
        {"sku": "MS-02", "quantity": 1}
      ]
    },
    {
      "id": "ORD-002",
      "customer": {
        "name": "Binh",
        "email": "binh@example.com"
      },
      "items": [
        {"sku": "BK-10", "quantity": 3}
      ]
    }
  ]
}
~~~

It can be mapped to Java classes:

~~~java
public class Order {
    private String id;
    private Customer customer;
    private List<OrderItem> items;

    public Order() {
    }

    // Getters and setters.
}

public class Customer {
    private String name;
    private String email;

    public Customer() {
    }

    // Getters and setters.
}

public class OrderItem {
    private String sku;
    private int quantity;

    public OrderItem() {
    }

    // Getters and setters.
}
~~~

When reading the entire JSON into a root object with an `orders` property of type `List<Order>`, Jackson must create the list and the corresponding child objects. After reading finishes, the application can access any order in the list, but the entire list and all objects remain in the heap until there are no longer any references to them.

An object graph can include:
- The root object.
- Collections holding child objects.
- Nested objects.
- Strings, numbers, enums, and other values.
- Collections or maps located deeper inside each object.

Heap size is not merely equal to the byte size of the JSON file. Every Java object has overhead, collections need storage for references, strings have internal structures, and nested objects require their own memory. Therefore, a JSON file of a few hundred MB can produce a significantly larger object graph when materialized into Java objects.

## 2. Reading the Full Document with Data Binding

A simple approach is reading JSON into a Java type that holds all the data.

~~~java
ObjectMapper mapper = new ObjectMapper();

List<Order> orders = mapper.readValue(
        input,
        new TypeReference<List<Order>>() {}
);
~~~

If the JSON has a root object containing an `orders` property, a wrapper class can be used:

~~~java
public class OrderDocument {
    private List<Order> orders;

    public OrderDocument() {
    }

    public List<Order> getOrders() {
        return orders;
    }

    public void setOrders(List<Order> orders) {
        this.orders = orders;
    }
}
~~~

~~~java
OrderDocument document = mapper.readValue(
        input,
        OrderDocument.class
);

for (Order order : document.getOrders()) {
    process(order);
}
~~~

This way of reading is easy to write and understand. It is appropriate when:
- The document is moderate in size.
- The application needs repeated access to many parts of the data.
- Sorting, filtering, or computing over the entire dataset in memory is needed.
- The business model truly requires the entire object graph to coexist.
- Memory limits have been measured and meet requirements.

The problem appears when the list is too large. Even though the loop processes one order at a time, the entire `List<Order>` has already been created before the loop starts. Sequential processing in the loop does not make the initial reading process streaming.

## 3. Reading the Full JSON into a JsonNode Tree

Another approach is using the tree model:

~~~java
JsonNode root = mapper.readTree(input);
JsonNode orders = root.path("orders");

for (JsonNode orderNode : orders) {
    String id = orderNode.path("id").asText();
    processOrderNode(orderNode);
}
~~~

The tree model is useful when the JSON structure is dynamic or the application only knows some properties in advance. However, `readTree()` still builds a node tree for the document being read. For a very large document, the entire tree can occupy a lot of memory.

Comparison:

| Reading approach | Structure kept in memory |
|---|---|
| `readValue` into POJO containing `List` | Entire Java-typed object graph |
| `readTree` into `JsonNode` | Entire JSON tree |
| Streaming parser | Current token and parser state; the application decides which parts to materialize |
| `MappingIterator` | One Java element at a time if the application processes and drops references |

The tree model is not the Streaming API. It can still be suitable for small JSON or when flexible reading/editing across multiple positions is needed, but it is not the optimal choice for iterating over an array of millions of elements if keeping the entire tree is unnecessary.

## 4. Jackson's Streaming API

Jackson Core provides the main components:

- `JsonFactory`: creates parsers and generators.
- `JsonParser`: reads JSON sequentially and provides each token.
- `JsonGenerator`: writes JSON sequentially.
- `JsonToken`: describes the current token type, such as `START_OBJECT`, `FIELD_NAME`, `VALUE_STRING`, or `END_ARRAY`.

Instead of building the entire tree, the parser reads data in the order it appears. The application can decide which tokens to process, which branches to skip, or map a child object into a POJO.

~~~mermaid
flowchart TD
    A[InputStream] --> B[JsonParser]
    B --> C[Read next token]
    C --> D{Current token}
    D -->|Record starts| E[Map one POJO]
    E --> F[Process record]
    F --> C
    D -->|Unneeded branch| G[skipChildren]
    G --> C
    D -->|End of document| H[Close parser and stream]
~~~

The key characteristic is that the application controls when objects are created and can keep only the necessary data. The parser still uses internal buffers, but it does not need to build the entire object graph of the document.

## 5. Reading Element by Element with MappingIterator

If the JSON root is an array of objects of the same type, `MappingIterator` is a convenient way to map each element into a POJO.

~~~json
[
  {"id": "ORD-001", "total": 250000},
  {"id": "ORD-002", "total": 180000},
  {"id": "ORD-003", "total": 320000}
]
~~~

Class:

~~~java
public class OrderSummary {
    private String id;
    private BigDecimal total;

    public OrderSummary() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
~~~

Reading and processing each element:

~~~java
ObjectMapper mapper = new ObjectMapper();
Path path = Path.of("orders.json");

try (InputStream input = Files.newInputStream(path);
     MappingIterator<OrderSummary> iterator =
             mapper.readerFor(OrderSummary.class).readValues(input)) {

    while (iterator.hasNextValue()) {
        OrderSummary order = iterator.nextValue();
        process(order);
    }
}
~~~

`MappingIterator` reads a sequence of JSON values and maps each value into an `OrderSummary`. The application only needs to hold the current object inside the loop if `process()` does not store a reference to it.

Benefits:
- No need to create a `List<OrderSummary>` holding the entire file.
- Records can be processed as soon as they are read.
- Results can be written or systems updated in batches.
- Memory mainly depends on parser buffers, the current object, and state that the application actively retains.

`MappingIterator` is also a closeable resource. Use try-with-resources to ensure the iterator/parser is closed upon completion or when an error occurs. If the application opens the `InputStream` itself, close the stream in the same scope as shown in the example for clear lifecycle management.

### 5.1. MappingIterator Does Not Automatically Make an Application Memory-Efficient

If the loop adds every object to a list:

~~~java
List<OrderSummary> allOrders = new ArrayList<>();

try (MappingIterator<OrderSummary> iterator =
             mapper.readerFor(OrderSummary.class).readValues(input)) {

    while (iterator.hasNextValue()) {
        allOrders.add(iterator.nextValue());
    }
}
~~~

then ultimately all objects are still kept in the heap. `MappingIterator` only reads one element at a time; how the application retains or discards results determines the memory benefit.

To save memory, process each element and keep only the required aggregated results, such as total revenue, record count, or a group of IDs.

### 5.2. Reading in Batches

If data needs to be sent to a database or another service in batches, you can collect a number of elements and process them as a batch:

~~~java
List<OrderSummary> batch = new ArrayList<>(500);

try (MappingIterator<OrderSummary> iterator =
             mapper.readerFor(OrderSummary.class).readValues(input)) {

    while (iterator.hasNextValue()) {
        batch.add(iterator.nextValue());

        if (batch.size() == 500) {
            processBatch(batch);
            batch.clear();
        }
    }

    if (!batch.isEmpty()) {
        processBatch(batch);
    }
}
~~~

This approach limits the number of objects held in the batch. The size `500` is just an example; it should be chosen based on individual record size, database limits, transaction duration, and system throughput.

If `processBatch()` retains a reference to the list or elements after returning, ensure that `clear()` does not mutate data still in use by the receiving component. You can pass an immutable copy or let `processBatch` process synchronously before clearing the batch.

## 6. Using JsonParser for Token-Level Control

`MappingIterator` is suitable when each element can be mapped into one POJO. If you need to selectively read fields, skip large branches, or handle multiple record types in the same document, you can use `JsonParser` directly.

Example of reading a root array and mapping each object:

~~~java
ObjectMapper mapper = new ObjectMapper();

try (InputStream input = Files.newInputStream(Path.of("orders.json"));
     JsonParser parser = mapper.getFactory().createParser(input)) {

    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IOException("Expected a JSON array");
    }

    while (parser.nextToken() == JsonToken.START_OBJECT) {
        OrderSummary order = mapper.readValue(parser, OrderSummary.class);
        process(order);
    }
}
~~~

Execution flow:
1. Create a parser from `InputStream`.
2. Read the first token and verify that the root is `START_ARRAY`.
3. Advance to each `START_OBJECT`.
4. Use `mapper.readValue(parser, OrderSummary.class)` to map the current object.
5. Process the object immediately after reading.
6. Advance the parser to the next element.
7. When `END_ARRAY` is encountered, the loop terminates.

This approach combines the Streaming API of Core with the data binding of Databind. The application does not have to manually read each field of `OrderSummary`, yet still controls reading each object one at a time.

If stricter structural validation is needed, after the loop you can verify that the current token is `END_ARRAY` and check that the document has no trailing tokens outside the expected structure.

## 7. Reading a Large Array Inside an Object

Real-world data often does not have an array as the root. For example:

~~~json
{
  "exportId": "EXP-2026-01",
  "createdAt": "2026-11-12T09:00:00Z",
  "metadata": {
    "source": "warehouse",
    "version": 3
  },
  "orders": [
    {"id": "ORD-001", "total": 250000},
    {"id": "ORD-002", "total": 180000}
  ]
}
~~~

If you only need to read each order, there is no need to create a full object holding the `orders` list. You can use a parser to traverse the root object, read the small metadata, and stream through the `orders` array:

~~~java
ObjectMapper mapper = new ObjectMapper();

try (InputStream input = Files.newInputStream(Path.of("export.json"));
     JsonParser parser = mapper.getFactory().createParser(input)) {

    if (parser.nextToken() != JsonToken.START_OBJECT) {
        throw new IOException("Expected a JSON object");
    }

    while (parser.nextToken() != JsonToken.END_OBJECT) {
        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if ("exportId".equals(fieldName)
                && valueToken == JsonToken.VALUE_STRING) {
            String exportId = parser.getText();
            System.out.println("Export: " + exportId);

        } else if ("orders".equals(fieldName)
                && valueToken == JsonToken.START_ARRAY) {

            while (parser.nextToken() == JsonToken.START_OBJECT) {
                OrderSummary order =
                        mapper.readValue(parser, OrderSummary.class);
                process(order);
            }

        } else {
            parser.skipChildren();
        }
    }
}
~~~

`parser.skipChildren()` skips the entire content of the current object or array without creating a `JsonNode` for that branch. This is useful when the document contains metadata or data branches the application does not need.

The example above assumes input fields have the expected types and there is only one `orders` property. If the contract requires full validation, duplicate fields, mismatched types, missing `orders`, and invalid trailing tokens must be handled according to the application's policy.

## 8. Reading Only Part of the Structure Instead of Building a Full POJO

There are cases where the application only needs a few fields from each record. If you build a full POJO with many properties, unneeded child objects still consume memory.

You can read tokens directly:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(input)) {
    while (parser.nextToken() != null) {
        if (parser.currentToken() == JsonToken.FIELD_NAME
                && "id".equals(parser.currentName())) {

            parser.nextToken();
            String id = parser.getValueAsString();
            processId(id);
        }
    }
}
~~~

This example illustrates finding the `id` field in a token stream. In a real application, you should track object and array structure to avoid mistaking an `id` field in another nested branch. If you need to read a specific element, maintain parser state or write a token-based object-handling function.

### 8.1. Skipping Unnecessary Objects/Arrays

~~~java
if (parser.currentToken() == JsonToken.FIELD_NAME
        && "debugPayload".equals(parser.currentName())) {

    parser.nextToken();
    parser.skipChildren();
}
~~~

`skipChildren()` is especially useful when a field contains a very large object or array whose inner data the application does not need. The parser still has to read through the bytes/characters of that branch to reach the next position, but it does not build the full object graph for the skipped branch.

If the data source supports seek or range reads, there may be ways to skip at the source layer, but a standard sequential JSON stream still must consume the data to advance to the next token.

## 9. Choosing Between POJO, Tree Model, and Streaming

The three reading approaches serve different purposes:

| Approach | Characteristics | Suitable when |
|---|---|---|
| Full Data Binding | Creates a Java-typed object graph | Data is moderate in size and the entire model must be manipulated |
| Tree Model | Creates a `JsonNode` tree | Structure is dynamic, requiring multi-position access or tree modification |
| Streaming API | Reads tokens sequentially | Data is large, only partial processing or record-by-record processing is needed |

The approaches can be combined:
- Use the streaming parser to navigate to a child object.
- Use `mapper.readValue(parser, Type.class)` to create a POJO for that object.
- Use the tree model for a small branch with a flexible structure.
- Use `JsonGenerator` to write results to an output stream without holding the entire output string.

You do not need to write a custom deserializer just to read a large file if `MappingIterator` or a streaming parser already meets the requirements. Start with the highest-level API that solves the problem; drop down to token-level only when fine-grained control is needed.

## 10. Streaming Output with JsonGenerator

If the application reads many records and produces new JSON, you should not collect all results into a `List` and serialize it back if the data is very large.

`JsonGenerator` allows writing element by element:

~~~java
ObjectMapper mapper = new ObjectMapper();

try (InputStream input = Files.newInputStream(Path.of("orders.json"));
     MappingIterator<OrderSummary> iterator =
             mapper.readerFor(OrderSummary.class).readValues(input);
     OutputStream output = Files.newOutputStream(Path.of("order-summary.json"));
     JsonGenerator generator = mapper.getFactory().createGenerator(output)) {

    generator.writeStartArray();

    while (iterator.hasNextValue()) {
        OrderSummary order = iterator.nextValue();

        if (order.getTotal().signum() > 0) {
            mapper.writeValue(generator, order);
        }
    }

    generator.writeEndArray();
}
~~~

The generator writes the array start marker, each qualifying object, and the array end marker. Output data is produced sequentially instead of creating a `String` or `List` containing all results.

In a real application, you must clearly define the ownership and lifecycle of the parser, iterator, generator, and streams. Avoid letting multiple components unexpectedly close the same resource; when using `mapper.writeValue(generator, value)`, check the generator's auto-close target configuration when the generator is still used to write subsequent elements. A safe approach is to configure the generator not to auto-close the target after each value write, or use a direct serializer suited to the pipeline.

A simpler option when only writing individual objects is to use an appropriate writer/serializer on the generator and explicitly manage the generator state. The key is calling `writeStartArray` once, writing elements in order, and then calling `writeEndArray`.

## 11. Memory and Processing Complexity

Suppose a file has N records and each record has an average size S.

When reading everything into a `List`:
- The application holds roughly N objects at the same time.
- Memory grows with the total object graph size of N records.
- Business processing typically starts only after most or all of the document has been mapped.

When reading sequentially:
- The application can hold only one record at a time.
- Memory mainly depends on parser buffers, the size of the record being processed, and data the application actively retains.
- Processing can begin before reading the entire file.

If processing in batches of size B, business data memory is generally proportional to B records rather than N records, plus parser buffers and other state.

~~~mermaid
flowchart LR
    A[Entire document] --> B[Materialize N objects]
    B --> C[Hold N records in heap]
    D[JSON stream] --> E[Read record 1]
    E --> F[Process and discard]
    F --> G[Read record 2]
    G --> H[Process and discard]
    H --> I[Continue until end]
~~~

This is a conceptual model, not a guarantee of a specific heap number. A single oversized record can still consume significant memory. If the application accumulates results, keeps a cache, or pushes objects into an unbounded queue, streaming benefits are also diminished.

## 12. Streaming Does Not Mean Zero Object Allocation

There are two levels of processing:

### 12.1. Streaming Combined with Record-by-Record Data Binding

~~~java
OrderSummary order = mapper.readValue(parser, OrderSummary.class);
process(order);
~~~

The parser reads the stream sequentially, while each record still becomes a full POJO. This is often the balanced choice between performance and maintainability.

### 12.2. Pure Token-Level Processing

~~~java
while (parser.nextToken() != null) {
    switch (parser.currentToken()) {
        case FIELD_NAME -> handleFieldName(parser.currentName());
        case VALUE_STRING -> handleText(parser.getText());
        case VALUE_NUMBER_INT -> handleNumber(parser.getLongValue());
        default -> {
            // Handle structural tokens according to the current state.
        }
    }
}
~~~

The application reads tokens itself and keeps only the needed values. This approach can reduce allocations when records are very large or only a few fields are needed, but the code is more complex: it must track object/array state, token types, nested fields, and data errors.

Choose token-level processing when there is a measurable benefit. If records have a stable, moderate schema, mapping to a POJO and processing it is usually easier to develop.

## 13. Limitations and Costs of Partial Reading

Streaming reduces memory usage, but comes with trade-offs.

### 13.1. Difficulty Seeking Backward

Once the parser moves past a token and the source does not support seeking, you cannot arbitrarily go back. If business logic requires comparing multiple records or re-querying old data, you must store the needed information elsewhere or re-read the source.

### 13.2. Difficulty Handling Logic Requiring the Entire Dataset

Some computations require all data, such as global sorting or exact percentile calculation. Streaming can still handle these via out-of-core algorithms, databases, external sort, or compact statistical structures, but it does not automatically solve every requirement.

### 13.3. A Large Single Record Still Requires Memory

If one record contains an array of millions of elements and the application maps the entire record into a POJO, that entire array is still created. When necessary, you must stream deeper inside the record rather than only streaming at the outer list level.

### 13.4. Mid-Stream Failures and Partial Results

If a file is corrupted at record 500,000, the previous 499,999 records may already have been processed. The application needs to decide:
- Are partial results acceptable?
- Is a transaction needed for the whole file or per batch?
- Is checkpointing needed to resume from a specific position?
- Can faulty records be skipped or must the entire import stop?

Streaming enables earlier processing, but it also requires designing the impact of mid-stream errors explicitly.

### 13.5. Backpressure and Processing Speed

If the parser reads faster than the database or target service can process, queues can grow without bound. You must bound batches/queues and throttle reading speed to match processing speed. Streaming at the Jackson layer does not automatically provide backpressure for the entire business pipeline.

## 14. Error Handling and Stream Position

When reading partially, an exception can occur after many records have already been processed. Jackson provides `JsonLocation` and `JsonMappingException` paths to aid diagnostics.

~~~java
try (MappingIterator<OrderSummary> iterator =
             mapper.readerFor(OrderSummary.class).readValues(input)) {

    long recordNumber = 0;

    while (iterator.hasNextValue()) {
        recordNumber++;
        OrderSummary order = iterator.nextValue();

        try {
            process(order);
        } catch (RuntimeException e) {
            throw new IllegalStateException(
                    "Failed to process record " + recordNumber,
                    e
            );
        }
    }
} catch (JsonProcessingException e) {
    JsonLocation location = e.getLocation();

    if (location != null) {
        System.err.printf(
                "JSON error at line %d, column %d, byte offset %d%n",
                location.getLineNr(),
                location.getColumnNr(),
                location.getByteOffset()
        );
    }

    if (e instanceof JsonMappingException mappingException) {
        System.err.println(mappingException.getPathReference());
    }

    throw e;
}
~~~

The record number in the example is the number of elements the application has processed, not a byte offset. For mapping errors, the path identifies the property in the object; the location identifies the position in the JSON source.

If you need to continue after a faulty record, you cannot simply ignore every exception and call `nextValue()`. The parser may already be in an undefined state or the JSON structure may be corrupted. Recovery should only be attempted when there are clear record boundaries and an error-handling mechanism designed for the input format.

## 15. Operational Principles When Reading Large Data

- Measure file size, record size, and actual heap usage before choosing a strategy.
- Use full Data Binding when data is moderate and the application needs the whole model.
- Use `MappingIterator` when input is a sequence of values of the same type and element-by-element processing is needed.
- Use `JsonParser` directly when you need structural control, branch skipping, or reading only selected fields.
- Use `JsonGenerator` to stream large outputs.
- Process record by record or in bounded batches; avoid accumulating unbounded lists/queues.
- Manage parsers, iterators, generators, and streams with try-with-resources.
- Define transaction, checkpoint, and mid-stream error policies.
- Limit payload size, nesting depth, and record size according to system requirements.
- Do not log entire sensitive payloads just to debug stream errors.
- Check parser configuration and protective limits of the Jackson version in use when receiving untrusted data.

## 16. Choosing a Strategy by Scenario

| Scenario | Suitable choice |
|---|---|
| Small JSON file, need to operate on all orders | `readValue` into `List` or wrapper POJO |
| Large file, root is an array of same-type records | `MappingIterator` |
| Root is an object containing one very large array | `JsonParser` and element-by-element mapping |
| Only a few fields needed from each record | Token-processing `JsonParser` or slim DTO |
| Dynamic structure needing edits on a small tree | `JsonNode` |
| Reading and writing transformations record by record | Parser/`MappingIterator` combined with `JsonGenerator` |
| Global sorting or querying needed | Database, external processing, or controlled storage |

For example, an order import pipeline can:
1. Open an `InputStream` for the file.
2. Use `JsonParser` to locate the `orders` property.
3. Map each `order` object into an `OrderSummary`.
4. Validate and process the order.
5. Accumulate up to a bounded batch.
6. Write the batch to the database in a transaction.
7. Clear/release the batch and continue.
8. Record progress for investigation or resumption when needed.

Choosing partial reading instead of building the entire object graph helps control memory and start processing earlier for large JSON. Jackson provides multiple API levels: `MappingIterator` for individual values, `JsonParser` for individual tokens, and `JsonGenerator` for sequential output. Choose the abstraction level that matches the data structure and keep in the heap only the objects that the current processing step actually needs.
