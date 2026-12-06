# Writing Multiple Values with ObjectWriter and SequenceWriter

When exporting large datasets, an application often needs to write many consecutive objects to a file, an HTTP response, or a data stream. Collecting all objects into a `List` and then serializing the entire list can increase memory usage. Jackson Databind provides `ObjectWriter` and `SequenceWriter` to configure how writing is performed and serialize multiple values call by call.

The two APIs play different roles:

- **`ObjectWriter`** is a writer object already configured for a single serialization or for a specific data type. It can be reused and holds no state for a particular write operation.
- **`SequenceWriter`** is a stateful writer, created from an `ObjectWriter`, used to write multiple values sequentially to the same output. It manages the boundaries between values and can write them as a JSON array.

This lesson explains how to choose an output format, configure writers, write individual elements or an entire iterator, handle JSON Lines, manage resources, and avoid producing an incomplete JSON file.

## 1. Why Stream Multiple Values When Writing?

Suppose the system needs to export hundreds of thousands of products. The simple approach is to fetch all data into a `List` and serialize it:

```java
List<ProductDto> products = repository.findAll();

String json = mapper.writeValueAsString(products);

Files.writeString(path, json, StandardCharsets.UTF_8);
```

This approach is easy to understand, but it typically holds in memory simultaneously:

1. The entire list of Java objects.
2. The complete JSON string in memory.
3. Potentially additional buffers or data copies when writing the file.

For large datasets, memory consumption can rise significantly. If the application already has a data source in the form of an `Iterator` or `Stream`, it can serialize each element as it is read.

`SequenceWriter` supports that approach:

```text
Data source
   │
   ▼
Iterator / Stream / cursor
   │
   ├── element 1 ──> serialize ──┐
   ├── element 2 ──> serialize ──┤
   ├── element 3 ──> serialize ──┼──> OutputStream / Writer
   └── ...                       │
                                ▼
                         File or response
```

The writer does not need to keep the entire sequence that has been written. However, to truly save memory, the data source must also be read sequentially. If the application still calls `findAll()` and holds a large `List`, `SequenceWriter` only reduces the memory used for the output JSON string, not the memory used by the input list.

## 2. What Is ObjectWriter?

`ObjectWriter` belongs to Jackson Databind. It represents a specific serialization configuration created from an `ObjectMapper`.

You can create a default writer:

```java
ObjectWriter writer = mapper.writer();
```

Or specify a data type:

```java
ObjectWriter productWriter = mapper.writerFor(ProductDto.class);
```

An `ObjectWriter` can store choices such as:

- Target Java type or expected root type.
- Pretty printing.
- Root name and root wrapping.
- Root value separator when writing multiple root values.
- Serialization features.
- Date format, locale, timezone, or attributes.
- Schema or serializer configuration suited to the write operation.

`ObjectWriter` is an immutable configuration object in normal usage. Methods like `with(...)`, `without(...)`, and `withRootName(...)` create a newly configured writer instead of mutating the original writer. Therefore, you can prepare multiple writers for different output formats without changing the global configuration of the mapper.

### 2.1. Writing a Single Value with ObjectWriter

`ObjectWriter` can write a single value to a `String`, `File`, `OutputStream`, or `Writer`:

```java
ObjectWriter writer = mapper.writerFor(ProductDto.class);

String json = writer.writeValueAsString(product);

writer.writeValue(outputStream, product);
```

Example:

```java
public record ProductDto(
    long id,
    String name,
    BigDecimal price
) {}

ObjectWriter productWriter = mapper.writerFor(ProductDto.class);

ProductDto product = new ProductDto(
    101L,
    "Keyboard",
    new BigDecimal("1250000.00")
);

String json = productWriter.writeValueAsString(product);
```

The result is a single JSON object:

```json
{
  "id": 101,
  "name": "Keyboard",
  "price": 1250000.00
}
```

This is a single-value write. If you need to write multiple objects to the same output across multiple calls, create a `SequenceWriter` from that writer.

### 2.2. Configuring a Writer Without Modifying ObjectMapper

You can enable pretty printing for a single writer:

```java
ObjectWriter prettyWriter = mapper.writerFor(ProductDto.class)
    .withDefaultPrettyPrinter();
```

Or configure a feature:

```java
ObjectWriter writer = mapper.writerFor(ProductDto.class)
    .with(SerializationFeature.INDENT_OUTPUT);
```

You can create a separate writer for data that does not need pretty printing:

```java
ObjectWriter compactWriter = mapper.writerFor(ProductDto.class)
    .without(SerializationFeature.INDENT_OUTPUT);
```

This is useful when the same application needs human-readable responses for debugging and compact export files for machine processing. Writer configuration applies only to operations using that writer.

### 2.3. Explicitly Typed Writers

`writerFor(ProductDto.class)` tells Jackson the type the writer is designed to serialize. This is helpful when using generic wrappers, interfaces, abstract classes, or polymorphic types.

```java
ObjectWriter eventWriter = mapper.writerFor(EventDto.class);
```

When using a typed writer, pass values compatible with the declared type. If you need to write multiple different Java types in the same sequence, use a general writer or design an explicit envelope/discriminator type to define the data contract.

## 3. What Is SequenceWriter?

`SequenceWriter` is the API for writing a sequence of Java values to the same output. It is created from `ObjectWriter` via `writeValues(...)` or `writeValuesAsArray(...)`.

There are two important forms:

| Creation method | Output shape | Meaning |
| --- | --- | --- |
| `writeValues(output)` | Multiple consecutive JSON root values | Sequence without an enclosing array |
| `writeValuesAsArray(output)` | One JSON array containing elements | A single JSON document with an array root |

These two forms differ in data contract. Choose according to the format the consumer expects to read.

### 3.1. Writing Multiple Root Values Without Array Wrapping

Example:

```java
ObjectWriter writer = mapper.writerFor(ProductDto.class);

try (SequenceWriter sequence = writer.writeValues(outputStream)) {
    sequence.write(new ProductDto(
        101L, "Keyboard", new BigDecimal("1250000.00")
    ));

    sequence.write(new ProductDto(
        102L, "Mouse", new BigDecimal("350000.00")
    ));
}
```

The output consists of multiple root-level JSON values separated by the root value separator:

```text
{"id":101,"name":"Keyboard","price":1250000.00} {"id":102,"name":"Mouse","price":350000.00}
```

The default separator depends on generator/writer configuration. For data exchange between systems, configure the separator explicitly instead of relying on the default.

Note: consecutive root values do not form a single standard JSON document. A normal JSON document has a single root value. This sequence is only appropriate when the protocol or consumer knows how to read multiple consecutive values.

### 3.2. Writing Multiple Values as a Single JSON Array

If the consumer requires a valid JSON document with an array root, use `writeValuesAsArray(...)`:

```java
ObjectWriter writer = mapper.writerFor(ProductDto.class);

try (SequenceWriter sequence = writer.writeValuesAsArray(outputStream)) {
    sequence.write(new ProductDto(
        101L, "Keyboard", new BigDecimal("1250000.00")
    ));

    sequence.write(new ProductDto(
        102L, "Mouse", new BigDecimal("350000.00")
    ));
}
```

Result:

```json
[
  {
    "id": 101,
    "name": "Keyboard",
    "price": 1250000.00
  },
  {
    "id": 102,
    "name": "Mouse",
    "price": 350000.00
  }
]
```

`SequenceWriter` automatically writes the opening square bracket at the start and the closing square bracket when the sequence is closed. It also manages commas between elements.

If the sequence has no elements, array mode still produces an empty JSON array:

```json
[]
```

In array output mode, do not manually write extra commas or brackets. Let `SequenceWriter` manage the structure.

## 4. Writing Data Element by Element with write

The `write(value)` method serializes one value and writes it to the current sequence:

```java
try (SequenceWriter sequence =
         mapper.writerFor(ProductDto.class)
             .writeValuesAsArray(outputStream)) {

    for (ProductDto product : products) {
        sequence.write(product);
    }
}
```

Each call to `write` processes one element. The application can read from a database cursor, iterator, or other data source and write immediately without collecting all results into a `List`.

Example using an `Iterator`:

```java
Iterator<ProductDto> iterator = productIterator();

try (SequenceWriter sequence =
         mapper.writerFor(ProductDto.class)
             .writeValuesAsArray(outputStream)) {

    while (iterator.hasNext()) {
        ProductDto product = iterator.next();
        sequence.write(product);
    }
}
```

This is a suitable pattern for large data exports. The data source only needs to supply the next element when the writer is ready to write.

### 4.1. Processing and Transforming Each Element Before Writing

You can transform data before serialization:

```java
try (SequenceWriter sequence =
         mapper.writerFor(ProductExportDto.class)
             .writeValuesAsArray(outputStream)) {

    while (source.hasNext()) {
        ProductEntity entity = source.next();

        ProductExportDto dto = new ProductExportDto(
            entity.getId(),
            entity.getName(),
            entity.getPrice()
        );

        sequence.write(dto);
    }
}
```

This keeps a clear boundary between the persistence model and the export contract. Only one DTO per element needs to be created at write time, provided the source logic does not accumulate those DTOs in a collection.

## 5. Writing Multiple Elements with writeAll

`SequenceWriter` supports `writeAll(...)` to write all elements from an array, `Iterable`, or `Iterator`.

Example with `Iterable`:

```java
try (SequenceWriter sequence =
         mapper.writerFor(ProductDto.class)
             .writeValuesAsArray(outputStream)) {

    sequence.writeAll(products);
}
```

Example with `Iterator`:

```java
try (SequenceWriter sequence =
         mapper.writerFor(ProductDto.class)
             .writeValuesAsArray(outputStream)) {

    sequence.writeAll(productIterator);
}
```

Example with a Java array:

```java
ProductDto[] products = loadProducts();

try (SequenceWriter sequence =
         mapper.writerFor(ProductDto.class)
             .writeValuesAsArray(outputStream)) {

    sequence.writeAll(products);
}
```

`writeAll` is a concise syntax. Under the hood, the writer still processes each element of the source one by one. It does not automatically turn a pre-materialized data source into a lazy source.

If `products` is a large pre-built `List`, that `List` still occupies memory. To reduce memory footprint, pass an `Iterator` or `Iterable` that reads data page by page or via a cursor and avoids keeping every element in memory.

## 6. Creating JSON Lines with ObjectWriter and SequenceWriter

A common format for large data exports is **JSON Lines (NDJSON)**. Each line contains an independent JSON value, usually an object. Example:

```text
{"id":101,"name":"Keyboard"}
{"id":102,"name":"Mouse"}
{"id":103,"name":"Monitor"}
```

This is not a JSON array. Each line is a separate JSON document; the consumer reads line by line and parses each as an independent document.

### 6.1. Configuring Newline as the Root Value Separator

You can configure the separator to be a newline character:

```java
ObjectWriter lineWriter = mapper.writerFor(ProductDto.class)
    .withRootValueSeparator("\n");

try (OutputStream output = Files.newOutputStream(path);
     SequenceWriter sequence = lineWriter.writeValues(output)) {

    for (ProductDto product : productIterator) {
        sequence.write(product);
    }
}
```

Each root value is separated by a newline. When using JSON Lines, serialize each record in compact form—do not use a pretty printer that splits a single object across multiple lines. If one object spans multiple physical lines, a line-by-line consumer will no longer receive a complete JSON document per record.

The root value separator only separates consecutive root values. It does not turn the sequence into a JSON array, nor does it automatically append a trailing newline after the last element.

### 6.2. Differences Between JSON Lines and a JSON Array

| Criterion | JSON Lines | JSON array |
| --- | --- | --- |
| Root | Multiple consecutive JSON documents, one document per line | One document with an array root |
| Writer | `writeValues()` with newline separator | `writeValuesAsArray()` |
| Reading | Read line by line and parse each JSON value, or use an appropriate reader | Read a single JSON array |
| Incremental processing | Convenient for consumers reading record by record | Can stream elements inside the array using a parser |
| End of file | Usually has newlines between records; trailing newline at EOF is a convention to agree upon | Requires a closing `]` bracket for the array |
| Valid as a single standard JSON document | No | Yes |

If the API or target system requires a JSON array, do not send JSON Lines just because it is easy to stream. The root shape is part of the data contract.

### 6.3. JSON Lines Is Not the Same as JSON Text Sequences

Another format is JSON Text Sequences (RFC 7464), which uses the Record Separator character (RS, U+001E) to mark record boundaries and typically ends records with LF.

Configuring `withRootValueSeparator("\n")` creates a newline-separated sequence suitable for JSON Lines conventions when each record is compact. It does not automatically prepend the RS character, so it is not a full way to produce JSON Text Sequences.

Choose the format according to the consumer's protocol; do not treat the names JSON Lines, JSON sequence, and JSON array as interchangeable.

## 7. Configuring the Root Value Separator

`ObjectWriter.withRootValueSeparator(...)` lets you configure the separator string between root values when using `writeValues(...)`.

Example using newline:

```java
ObjectWriter ndjsonWriter = mapper.writerFor(EventDto.class)
    .withRootValueSeparator("\n");
```

Example using a single space:

```java
ObjectWriter spacedSequenceWriter = mapper.writerFor(EventDto.class)
    .withRootValueSeparator(" ");
```

The separator should match the format and consumer. For JSON Lines, newline keeps each object on its own line. For internal sequences, whitespace may suffice if the reading parser knows there are consecutive root values.

Do not set the separator to a comma and write root values without an enclosing array:

```text
{"id":1},{"id":2}
```

This string is not a valid standard JSON document because it lacks `[` and `]`. If commas are needed between elements, use `writeValuesAsArray(...)` so the generator manages the array.

### 7.1. Separator Is Not a Record Terminator

The root separator is placed between two root values. For a sequence with only one element, there will be no separator between elements. For a sequence with multiple elements, the separator appears at the boundaries between them.

If the receiving system requires a trailing newline at the end of the file, handle that convention at the output layer after the sequence completes, while ensuring the stream/generator is properly managed. Do not assume `SequenceWriter.close()` always adds a final newline.

## 8. Pretty Printing When Writing a Sequence

Pretty printing is useful for JSON arrays or JSON files intended for human reading. You can create a writer:

```java
ObjectWriter prettyWriter = mapper.writerFor(ProductDto.class)
    .withDefaultPrettyPrinter();

try (SequenceWriter sequence =
         prettyWriter.writeValuesAsArray(outputStream)) {
    sequence.writeAll(products);
}
```

In array mode, the pretty printer formats brackets and elements across multiple readable lines.

For JSON Lines, do not enable pretty printing because an object can be split across multiple lines. JSON Lines requires each JSON value to reside on a single physical line. Use a compact writer for this format.

Pretty printing increases output size and can increase bytes written. If the file is for machine consumption or network transfer, compact JSON is usually more appropriate.

## 9. Writing to File, OutputStream, and Writer

### 9.1. Writing a JSON Array to a File

```java
Path path = Path.of("exports", "products.json");

try (OutputStream output = Files.newOutputStream(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );
    SequenceWriter sequence = mapper.writerFor(ProductDto.class)
        .writeValuesAsArray(output)) {

    sequence.writeAll(productIterator);
}
```

The options above create the file if it does not exist and overwrite existing content. Choose options that match your application's export workflow.

Jackson writes JSON to `OutputStream` using UTF-8 under standard generator configuration. If using a `Writer`, specify the charset explicitly:

```java
try (BufferedWriter output = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING
    );
    SequenceWriter sequence = mapper.writerFor(ProductDto.class)
        .writeValuesAsArray(output)) {

    sequence.writeAll(productIterator);
}
```

### 9.2. Writing a Single Value to OutputStream

When writing only one object:

```java
ObjectWriter writer = mapper.writerFor(ProductDto.class);

try (OutputStream output = Files.newOutputStream(path)) {
    writer.writeValue(output, product);
}
```

`SequenceWriter` is unnecessary if there is only one value. Use the simplest API matching the output contract.

### 9.3. Using an Existing JsonGenerator

If the application needs control over the generator, you can create the generator first and pass it to `ObjectWriter`:

```java
JsonFactory factory = mapper.getFactory();

try (JsonGenerator generator = factory.createGenerator(outputStream)) {
    ObjectWriter writer = mapper.writerFor(ProductDto.class);

    try (SequenceWriter sequence = writer.writeValuesAsArray(generator)) {
        sequence.writeAll(productIterator);
    }
}
```

When passing an existing generator, the application is responsible for managing the generator's lifecycle. `SequenceWriter` manages the sequence and can be closed to complete the array; the outer generator is still closed in the application's scope.

This approach is useful when customizing encoding, generator features, or combining JSON writing with another streaming pipeline.

## 10. Resource Management and Closing SequenceWriter

`SequenceWriter` implements `Closeable`. Always close it after finishing writes.

Closing the writer is important because:

- Buffers may need to be flushed.
- The generator may need to write closing tokens.
- In array mode, the closing `]` bracket is written when the sequence completes.
- Resources attached to the generator/output target must be released according to ownership configuration.

Use try-with-resources:

```java
try (SequenceWriter sequence =
         mapper.writerFor(ProductDto.class)
             .writeValuesAsArray(outputStream)) {

    sequence.write(product1);
    sequence.write(product2);
}
```

Do not just call `flush()` and discard the writer. Flushing pushes buffered data to the output, but does not replace closing to finalize the array structure.

When creating a `SequenceWriter` from an `OutputStream`/`Writer`, the writer typically creates its own generator to manage the output. When passing an existing `JsonGenerator`, the application must manage the external generator. Clearly establish who owns the stream/generator and do not close the same resource in a way that breaks subsequent processing.

### 10.1. Periodic Flushing

You can call `sequence.flush()` when buffered data needs to be pushed to the output before the sequence ends:

```java
try (SequenceWriter sequence = writer.writeValues(outputStream)) {
    int count = 0;

    while (iterator.hasNext()) {
        sequence.write(iterator.next());
        count++;

        if (count % 1000 == 0) {
            sequence.flush();
        }
    }
}
```

Periodic flushing can be useful when the consumer needs to read data while the producer is still running or when output is sent over a long-lived connection. However, flushing too frequently can degrade performance due to increased I/O calls. Choose the interval according to latency and throughput requirements.

## 11. Writing a Sequence from a Large Data Source

To gain the benefits of sequence writing, the data source should supply elements incrementally.

### 11.1. Using a Stream

Example with a Java `Stream`:

```java
try (Stream<ProductDto> products = repository.streamAll()) {
    try (SequenceWriter sequence =
             mapper.writerFor(ProductDto.class)
                 .writeValuesAsArray(outputStream)) {

        sequence.writeAll(products.iterator());
    }
}
```

The `Stream` is closed after writing finishes, freeing underlying source resources such as cursors or connections managed by the repository. Resource closing order in try-with-resources is the reverse of declaration order; in the nested example, `sequence` closes first, then `products`.

If the `Stream` comes from JPA or a database cursor, ensure the transaction/session remains open throughout iteration. Do not obtain a `Stream` from a transaction that has already ended and then serialize it.

### 11.2. Using Pagination

If the repository only supports paging, you can read page by page:

```java
try (SequenceWriter sequence =
         mapper.writerFor(ProductDto.class)
             .writeValuesAsArray(outputStream)) {

    int pageNumber = 0;
    Page<ProductDto> page;

    do {
        page = repository.findPage(
            PageRequest.of(pageNumber, 500)
        );

        sequence.writeAll(page.getContent());
        pageNumber++;
    } while (page.hasNext());
}
```

This limits the number of records held in memory simultaneously to the page size. Each page is still held in memory, but the application does not need to load all data before starting to write.

Page size should balance query count, memory footprint, and processing time. If the data source changes during pagination, consider snapshot consistency and stable sorting.

### 11.3. Handling Errors While Writing

If serializing the Nth element fails or the output stream encounters an I/O error, the file may already contain a partial sequence. In array mode, if the writer was not closed successfully, the file may lack the closing `]` and not be a complete JSON document.

For export files requiring integrity, write to a temporary file:

```java
Path temporary = Path.of("exports", "products.json.tmp");
Path destination = Path.of("exports", "products.json");

try (OutputStream output = Files.newOutputStream(
        temporary,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );
    SequenceWriter sequence = mapper.writerFor(ProductDto.class)
        .writeValuesAsArray(output)) {

    sequence.writeAll(productIterator);
}

Files.move(
    temporary,
    destination,
    StandardCopyOption.REPLACE_EXISTING,
    StandardCopyOption.ATOMIC_MOVE
);
```

Only replace the destination file after the sequence has been written and closed successfully. `ATOMIC_MOVE` depends on the filesystem; if unsupported, the application must handle an appropriate fallback. If the export fails, the temporary file can be kept for diagnostics or deleted according to operational policy.

## 12. Appending to an Existing File

Do not assume that opening an `OutputStream` in append mode and calling `writeValuesAsArray(...)` will produce a valid JSON array. An array requires one `[` at the beginning and one `]` at the end. Appending a new array at the end of the file creates multiple root documents, not a single array.

For JSON Lines, appending can be more appropriate, but the application must manage the delimiter at the boundary between the old batch and the new batch. `withRootValueSeparator("\n")` only inserts a separator between values written within the same sequence; it does not know what the last byte of the existing file is and does not automatically insert a separator before the first element of the new batch.

Before appending, determine:

- Does the existing file end with a newline?
- Is the last line a complete JSON value?
- Does the new batch start with the required delimiter?
- Could multiple concurrent writers write to the same file?
- Is file locking needed, or writing to separate files and merging later?

If there is no explicitly designed append requirement, create a new file or write a temporary file and replace the target after completion.

## 13. How Can ObjectWriter and SequenceWriter Be Reused?

`ObjectWriter` is an immutable serialization configuration, so it can be created upfront and reused for multiple writes of the same data type:

```java
private final ObjectWriter productWriter =
    mapper.writerFor(ProductDto.class);
```

For each export, create a new `SequenceWriter` for the corresponding output:

```java
try (SequenceWriter sequence =
         productWriter.writeValuesAsArray(outputStream)) {
    sequence.writeAll(productIterator);
}
```

Do not share an active `SequenceWriter` across multiple requests or multiple threads. It holds state for a specific sequence, including the generator, array state, and element boundaries.

A finished `ObjectWriter` can be shared across threads under normal usage. Just like `ObjectMapper`, complete configuration before putting the writer into concurrent use.

## 14. Root Wrapping and Polymorphic Types

`ObjectWriter` can be configured with root wrapping or serializers for polymorphic types. If `SerializationFeature.WRAP_ROOT_VALUE` is enabled, each written value can be wrapped in a root object using the configured type name.

For example, one element may become:

```json
{
  "product": {
    "id": 101,
    "name": "Keyboard"
  }
}
```

If using `writeValuesAsArray`, the array will contain each root-wrapped value:

```json
[
  {
    "product": {
      "id": 101,
      "name": "Keyboard"
    }
  },
  {
    "product": {
      "id": 102,
      "name": "Mouse"
    }
  }
]
```

Enable root wrapping only when required by the contract. Do not confuse the wrapper around each element with the array enclosing the entire sequence.

With polymorphic types, each element can carry type metadata according to the type's annotations/configuration. The consumer needs matching configuration to deserialize. In particular, do not allow untrusted data to arbitrarily choose Java classes to instantiate via uncontrolled default typing.

## 15. Reading Back Written Formats

How data is read back depends on the output format.

### 15.1. Reading a JSON Array

If written with `writeValuesAsArray`, the entire array can be read back as a `List`:

```java
List<ProductDto> products = mapper.readValue(
    inputStream,
    new TypeReference<List<ProductDto>>() {}
);
```

If the file is very large and sequential reading is desired, use `JsonParser` or `MappingIterator` to process each element without materializing the entire `List`.

### 15.2. Reading JSON Lines

With JSON Lines, each line is a separate JSON document. You can read line by line and deserialize:

```java
try (BufferedReader reader = Files.newBufferedReader(
        path,
        StandardCharsets.UTF_8
    )) {

    String line;

    while ((line = reader.readLine()) != null) {
        if (line.isBlank()) {
            continue;
        }

        ProductDto product = mapper.readValue(line, ProductDto.class);
        process(product);
    }
}
```

This approach is simple and makes line-based framing explicit. For extremely large lines or special processing needs, use an appropriate parser/iterator. Do not read an entire JSON Lines file into one `String` and pass it to `readValue(..., List.class)`, because JSON Lines is not a JSON array.

### 15.3. Reading Multiple Root Values Without a Newline Separator

If the sequence was written with a different separator, the consumer must know that exact framing convention. A `JsonParser` can read consecutive root values by looping `nextToken()`/`readValue` for the known data type, but delimiters and end-of-input must be handled according to the protocol.

Do not send an unwrapped sequence to a consumer that only knows how to call `readValue` once for a single JSON document. If the consumer only supports a single document, use array mode or a transport format with well-defined framing.

## 16. Comparing ObjectWriter, SequenceWriter, and writeValue

| API | Purpose | Number of values |
| --- | --- | ---: |
| `ObjectMapper.writeValue(...)` | Write one value with mapper configuration | One |
| `ObjectWriter.writeValue(...)` | Write one value with specific writer configuration | One |
| `ObjectWriter.writeValues(...)` | Create a sequence writer without array wrapping | Multiple |
| `ObjectWriter.writeValuesAsArray(...)` | Create a sequence writer with an enclosing array | Multiple |
| `SequenceWriter.write(...)` | Write one element to the sequence | One per call |
| `SequenceWriter.writeAll(...)` | Write elements from an array/Iterable/Iterator | Multiple |

How to choose:

- Single object or scalar: use `ObjectWriter.writeValue`.
- Multiple objects as one JSON array: use `writeValuesAsArray`.
- Multiple independent JSON values under a sequence protocol: use `writeValues` and the specified separator.
- JSON Lines: use `writeValues` with a newline separator and compact records.
- Large files: combine `SequenceWriter` with an iterator/cursor/stream to avoid materializing all data.

## 17. Common Errors and How to Handle Them

| Symptom | Possible cause | Solution |
| --- | --- | --- |
| Array file missing closing `]` | `SequenceWriter` not closed or error occurred before completion | Use try-with-resources and publish file only after close succeeds |
| Output has consecutive objects and consumer fails to parse | Used `writeValues` while consumer expects a single JSON document | Use `writeValuesAsArray` or agree on sequence format |
| JSON Lines splits one object across multiple lines | Writer uses pretty printer | Use a compact writer for NDJSON |
| Two appended batches stick together | Missing delimiter between old file and new batch | Check final byte and manage batch boundaries |
| Memory still grows high during export | Source loaded full `List` or logic retains all elements | Use iterator/cursor/paging and release references |
| File has partial content after exception | Serialization or I/O error mid-sequence | Write to a temporary file, close successfully, then move to destination |
| Output closed prematurely | Unclear ownership of generator/output stream | Manage stream and generator within a single clear scope |
| Each element has an unwanted wrapper | Root wrapping or type metadata enabled | Check `ObjectWriter` and annotations/configuration |
| Elements have inconsistent shapes | Writing multiple types without a clear schema/discriminator | Use a typed writer or shared envelope |
| Consumer sees no data when reading concurrently | Buffer has not been flushed | Flush periodically when protocol requires early data visibility |

When troubleshooting, first verify whether the expected output is an array, JSON Lines, or a sequence of root values. Then check the writer mode, separator, pretty printer, and close timing.

## 18. Comprehensive Practice Exercise

Build a product export feature from a repository:

```java
public record ProductExportDto(
    long id,
    String name,
    BigDecimal price
) {}
```

Perform step by step:

1. Create an `ObjectWriter` via `mapper.writerFor(ProductExportDto.class)`.
2. Write one product using `writeValueAsString` and `writeValue`.
3. Create a `SequenceWriter` via `writeValuesAsArray` and write three products using `write` calls.
4. Create another array using `writeAll(Iterable)` and `writeAll(Iterator)`.
5. Read the array file back into `List<ProductExportDto>`.
6. Create JSON Lines using `withRootValueSeparator("\n")` and `writeValues`.
7. Read JSON Lines back line by line.
8. Enable pretty printer for array output and compare with compact JSON Lines.
9. Use a `Stream` or repository paging to write many products without calling `findAll()` to create a large `List`.
10. Intentionally trigger a serialization error on one element and observe the incomplete output file.
11. Switch to a temporary file and move the file only when the sequence closes successfully.
12. Try appending a second batch to JSON Lines; verify the delimiter between the two batches.
13. Try writing in array mode to a file that already has data to see why a new array cannot simply be appended to the end of an old document.
14. Write tests verifying element count, root shape, record order, and values after reading back.

The exercise is complete when you can select the right writer mode for the output contract, write data element by element, and handle the file lifecycle when export succeeds or fails.

## 19. Key Principles to Remember

- `ObjectWriter` is a reusable serialization configuration; `SequenceWriter` is a stateful writer for a specific sequence.
- Use `writeValue` for one value; use `writeValues` or `writeValuesAsArray` for multiple values.
- `writeValuesAsArray` creates a JSON document with an array root and automatically manages brackets/element delimiters.
- `writeValues` writes consecutive root values; the entire sequence is not a single standard JSON document.
- `withRootValueSeparator("\n")` is suitable for separating compact JSON Lines records; the separator is placed only between root values.
- JSON Lines, JSON arrays, and JSON Text Sequences are different formats.
- `writeAll(Iterator)` allows writing from a sequential source; avoid creating a large `List` if the goal is reducing memory.
- Close `SequenceWriter` to flush and finalize structure, especially when writing an array.
- Do not share an active `SequenceWriter` across multiple threads or multiple outputs.
- For important file exports, write to a temporary file and publish only after the sequence completes successfully.
- Clearly manage ownership of `SequenceWriter`, `JsonGenerator`, and `OutputStream`.
- Verify the actual format by reading it back with a consumer matching the chosen protocol.

When writing multiple values, first determine whether the consumer expects a JSON array or a sequence of JSON documents, configure `ObjectWriter` according to that contract, and then use `SequenceWriter` to write sequentially and close the output lifecycle properly.
