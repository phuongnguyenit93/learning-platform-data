# Combining Token Reading and Partial Object Mapping

Jackson can process JSON at multiple levels: reading tokens sequentially with the Streaming API, creating a data tree with the Tree Model, or mapping directly to Java classes with Data Binding. In real applications, you do not have to choose a single approach for the entire document. A very useful design is **using `JsonParser` to control document-level flow and then using `ObjectMapper` to map only the needed parts into DTOs**.

This hybrid approach is especially effective for large JSON files or messages containing an array with huge numbers of records. The parser walks the document sequentially and skips unneeded branches. When it encounters an object that needs processing, the application hands that current object to Jackson Databind to construct a strongly typed DTO. After processing that record, the parser moves on to the next part.

As a result, the code still benefits from familiar Java classes, annotations, and custom deserializers, while avoiding building a `List` or `JsonNode` holding the entire document in memory.

## 1. Why Combine Streaming and Data Binding?

Suppose a system receives an import file with the structure:

```json
{
  "batchId": "BATCH-2026-001",
  "source": "partner-a",
  "createdAt": "2026-11-12T09:00:00Z",
  "records": [
    {
      "id": 101,
      "name": "Lan",
      "active": true
    },
    {
      "id": 102,
      "name": "Minh",
      "active": false
    }
  ]
}
```

Actual files may contain hundreds of thousands or millions of elements in `records`. The application only needs to read metadata at the top of the file and then process each record.

If using Data Binding for the whole document:

```java
ImportFile file = mapper.readValue(input, ImportFile.class);

for (StudentRecord record : file.getRecords()) {
    process(record);
}
```

The code is short and readable, but the whole `ImportFile`, the list of records, and child objects are normally created and kept on the heap until processing finishes. For large files, the object graph can consume significant memory.

If using the Streaming API exclusively, the application must read every token and assign every field manually:

```java
while (parser.nextToken() != JsonToken.END_OBJECT) {
    // Identify fields manually, read values, and assign to object.
}
```

This offers fine control but can generate substantial state-handling boilerplate, especially when records have nested objects, collections, dates/times, and custom conversion rules.

Combining both lets you:

1. Have the parser read metadata and locate the `records` array.
2. Have the parser step through each object in the array.
3. Have `ObjectMapper.readValue(parser, StudentRecord.class)` map the current object to a DTO.
4. Have the application validate and process the DTO.
5. Have the parser continue reading the next part.

## 2. Roles of JsonParser and ObjectMapper

The two components have distinct responsibilities:

| Component | Responsibility in the Hybrid Model |
|---|---|
| `JsonFactory` | Creates parsers/generators and manages JSON Core read/write settings |
| `JsonParser` | Reads tokens sequentially, tracks position, navigates objects/arrays, and skips unneeded branches |
| `ObjectMapper` | Maps the current JSON section into a DTO or `JsonNode` tree |
| DTO / model | Represents the data selected for processing |
| Application/service layer | Performs business validation, persistence, or record forwarding |

`ObjectMapper` holds its own `JsonFactory`. When you need a parser sharing the mapper's factory configuration, create the parser via:

```java
JsonParser parser = mapper.getFactory().createParser(input);
```

Then pass that same parser into `mapper.readValue(...)`. Jackson Databind reads from the parser's current position and instantiates the target type.

## 3. Basic Example: Reading a Large Array and Mapping Each Object

Suppose a JSON file consists of an array of students:

```json
[
  {"id": 101, "name": "Lan", "active": true},
  {"id": 102, "name": "Minh", "active": false},
  {"id": 103, "name": "An", "active": true}
]
```

DTO:

```java
public class StudentRecord {
    private long id;
    private String name;
    private boolean active;

    public StudentRecord() {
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
}
```

Reading each object:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class StudentImporter {
    public static void importFile(Path path, ObjectMapper mapper)
            throws IOException {

        try (InputStream input = Files.newInputStream(path);
             JsonParser parser = mapper.getFactory().createParser(input)) {

            if (parser.nextToken() != JsonToken.START_ARRAY) {
                throw new IOException("Expected a JSON array");
            }

            while (parser.nextToken() != JsonToken.END_ARRAY) {
                if (parser.currentToken() == null) {
                    throw new IOException("Unexpected end of JSON array");
                }

                if (parser.currentToken() != JsonToken.START_OBJECT) {
                    throw new IOException("Expected a student object");
                }

                StudentRecord student = mapper.readValue(
                    parser,
                    StudentRecord.class
                );

                process(student);
            }

            if (parser.nextToken() != null) {
                throw new IOException("Unexpected content after JSON array");
            }
        }
    }

    private static void process(StudentRecord student) {
        // Validate and persist one student.
    }
}
```

`ObjectMapper.readValue(parser, StudentRecord.class)` reads the current object and builds the DTO. Once mapping finishes, the parser has already consumed that object; the loop calls `nextToken()` to advance to the next token. Therefore, do not call an extra `nextToken()` right after `readValue()` to "close the object" again, or you may skip the next element.

The key point is that only one `StudentRecord` is mapped per loop iteration. If `process()` writes the record to the database without holding a long-lived reference, the memory needed for DTOs remains bounded close to the single record being processed plus parser buffers and temporary storage-layer data.

## 4. Combining Streaming and Binding in an Object Envelope

Real-world documents often contain metadata and multiple branches. Example:

```json
{
  "batchId": "B-2026-001",
  "createdBy": "import-service",
  "metadata": {
    "source": "partner-a",
    "schemaVersion": 2
  },
  "records": [
    {"id": 101, "name": "Lan", "active": true},
    {"id": 102, "name": "Minh", "active": false}
  ],
  "debug": {
    "trace": "large diagnostic payload"
  }
}
```

We can map the small metadata into a DTO, read each record into a DTO, and skip the `debug` branch if unneeded:

```java
public class ImportMetadata {
    private String source;
    private int schemaVersion;

    public String getSource() {
        return source;
    }

    public void setSource(String source) {
        this.source = source;
    }

    public int getSchemaVersion() {
        return schemaVersion;
    }

    public void setSchemaVersion(int schemaVersion) {
        this.schemaVersion = schemaVersion;
    }
}
```

Envelope-processing example:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;

public final class ImportEnvelopeReader {
    public static void read(InputStream input, ObjectMapper mapper)
            throws IOException {

        String batchId = null;
        ImportMetadata metadata = null;
        boolean recordsSeen = false;

        try (JsonParser parser = mapper.getFactory().createParser(input)) {
            if (parser.nextToken() != JsonToken.START_OBJECT) {
                throw new IOException("Expected an envelope object");
            }

            while (parser.nextToken() != JsonToken.END_OBJECT) {
                if (parser.currentToken() == null) {
                    throw new IOException("Unexpected end of envelope");
                }

                String fieldName = parser.currentName();
                JsonToken valueToken = parser.nextToken();

                if ("batchId".equals(fieldName)) {
                    if (valueToken != JsonToken.VALUE_STRING) {
                        throw new IOException("batchId must be a string");
                    }
                    batchId = parser.getText();
                } else if ("metadata".equals(fieldName)) {
                    if (valueToken != JsonToken.START_OBJECT) {
                        throw new IOException("metadata must be an object");
                    }
                    metadata = mapper.readValue(parser, ImportMetadata.class);
                } else if ("records".equals(fieldName)) {
                    if (valueToken != JsonToken.START_ARRAY) {
                        throw new IOException("records must be an array");
                    }
                    recordsSeen = true;

                    while (parser.nextToken() != JsonToken.END_ARRAY) {
                        if (parser.currentToken() == null) {
                            throw new IOException("Unexpected end of records");
                        }
                        if (parser.currentToken() != JsonToken.START_OBJECT) {
                            throw new IOException("Each record must be an object");
                        }

                        StudentRecord record = mapper.readValue(
                            parser,
                            StudentRecord.class
                        );
                        process(batchId, metadata, record);
                    }
                } else {
                    // Skip entire child object/array if the field does not need processing.
                    parser.skipChildren();
                }
            }

            if (parser.nextToken() != null) {
                throw new IOException("Unexpected trailing JSON content");
            }
        }

        if (!recordsSeen) {
            throw new IOException("Required records array is missing");
        }
    }

    private static void process(
            String batchId,
            ImportMetadata metadata,
            StudentRecord record) {
        // Validate and process the current record.
    }
}
```

This example shows how the parser drives document-level flow. Scalar fields are read directly; `metadata` is mapped into a small DTO; `records` is traversed object by object; `debug` is skipped with `skipChildren()`.

If field order in JSON is not guaranteed, `records` could appear before `batchId` or `metadata`. When processing each record, the code above might not yet know the metadata if that field appears later. Several options exist:

- Specify that metadata must precede the records array in the data-generation contract, if the producer controls ordering and the consumer agrees to that convention.
- Read metadata first in a separate streaming pass if the source is re-readable or seekable.
- Stage records temporarily and process them after reading metadata.
- If metadata is small yet field order is unfixed, buffer parsed records in a bounded batch and process them once metadata is seen; this applies only when batch limits are clear.

Semantically, JSON objects should not rely on key order. If logic requires metadata before records, design processing to be order-independent or define an explicit protocol between producer and consumer.

## 5. Combining Streaming with the Tree Model for Partial Data

Not every record requires a DTO. You can read a specific object into a `JsonNode` for flexible handling while still streaming the outer document.

For example, a large array of events with different payload shapes:

```json
[
  {"type": "student.created", "payload": {"id": 101, "name": "Lan"}},
  {"type": "student.disabled", "payload": {"id": 102, "reason": "inactive"}}
]
```

We use the parser to iterate through each event and map each event into a small tree:

```java
while (parser.nextToken() != JsonToken.END_ARRAY) {
    if (parser.currentToken() != JsonToken.START_OBJECT) {
        throw new IOException("Expected an event object");
    }

    JsonNode event = mapper.readTree(parser);
    String type = event.path("type").asText();
    JsonNode payload = event.path("payload");

    switch (type) {
        case "student.created" -> {
            StudentCreated created = mapper.treeToValue(
                payload,
                StudentCreated.class
            );
            handle(created);
        }
        case "student.disabled" -> {
            StudentDisabled disabled = mapper.treeToValue(
                payload,
                StudentDisabled.class
            );
            handle(disabled);
        }
        default -> throw new IOException("Unsupported event type: " + type);
    }
}
```

Here, the entire document is never built into one giant tree. Only a single event node tree exists at a time. This works well when payloads are small but the schema depends on the event type.

If an event contains a very large payload field and only a few attributes are needed, you can use the parser directly to read the payload instead of creating an event tree. Choose the abstraction level according to the portion of data that needs to be retained.

## 6. Reading Only Selected Object Fields with the Streaming API

If a DTO is overly large or only a few fields are needed, you can read tokens manually. For example, a record has many properties, yet the pipeline only needs `id` and `status`:

```java
long id = -1;
String status = null;

if (parser.nextToken() != JsonToken.START_OBJECT) {
    throw new IOException("Expected record object");
}

while (parser.nextToken() != JsonToken.END_OBJECT) {
    if (parser.currentToken() == null) {
        throw new IOException("Unexpected end of record");
    }

    String field = parser.currentName();
    JsonToken valueToken = parser.nextToken();

    if ("id".equals(field)) {
        if (valueToken != JsonToken.VALUE_NUMBER_INT) {
            throw new IOException("id must be an integer");
        }
        id = parser.getLongValue();
    } else if ("status".equals(field)) {
        if (valueToken != JsonToken.VALUE_STRING) {
            throw new IOException("status must be a string");
        }
        status = parser.getText();
    } else {
        parser.skipChildren();
    }
}
```

The snippet illustrates checking the token before extracting the value. In production code, identify required fields, handle null, validate ranges, and handle duplicate keys according to your application's policy.

If only a few scalar fields are needed and the structure is very simple, manual token reading can be efficient. If records have many fields, nested objects, or complex mapping rules, Data Binding per record is usually easier to maintain.

## 7. Parser Position Rules When Switching Between Tokens and Databinding

This is the most critical part when combining the two APIs. `JsonParser` has a current token. `ObjectMapper.readValue(parser, Type.class)` begins reading from the current token and consumes the corresponding JSON value.

For example, the parser is at `START_OBJECT` of a record:

```text
START_ARRAY
    |
    +--> START_OBJECT  <-- current parser position
    |       |
    |       +-- FIELD_NAME / VALUE ...
    |       +-- FIELD_NAME / VALUE ...
    |       |
    |       +--> END_OBJECT
    |
    +--> START_OBJECT  <-- next record
```

When calling:

```java
StudentRecord record = mapper.readValue(parser, StudentRecord.class);
```

Jackson consumes the current object. Upon return, the parser is normally at that value's closing token, e.g., `END_OBJECT`. The outer loop calls `parser.nextToken()` to advance to the next value.

Some common mistakes:

- Calling `nextToken()` before `readValue()` when the parser is already at the object's start, skipping the token to be mapped.
- Calling an extra `nextToken()` right after `readValue()` and skipping the next element.
- Passing the parser while it is positioned on `FIELD_NAME` instead of the value's start token.
- Calling `readValue()` on a token that does not start a value compatible with the target type.
- Failing to check for `null` when the stream ends unexpectedly before `END_ARRAY` or `END_OBJECT`.
- Using `skipChildren()` when the parser is at a scalar while assuming it will advance to the next token; this method only skips child items of the current structure and does not replace loop control logic.

When code gets complex, document the expected state before and after each parser or databind call. This prevents dropped tokens and misparsed records.

## 8. Skipping Unneeded Fields with skipChildren()

One advantage of streaming is skipping data branches the application does not need to keep:

```java
if ("records".equals(fieldName)) {
    // Read the records array.
} else {
    parser.skipChildren();
}
```

If an unneeded field is a nested object or array, `skipChildren()` moves the parser to the closing token of the current child structure. If the field is a scalar, there is no child structure to skip.

For instance, a file has a `diagnostics` field containing massive data that the import job does not use. Instead of creating a `JsonNode` or map for diagnostics, the parser can skip the entire branch. This avoids unnecessary object-graph allocations.

However, skipping a branch does not skip all input limits. The parser must still read through bytes/tokens to move onward, and the application still needs limits on file size, nesting depth, string/number length, and processing time.

## 9. Mapping Each Element with ObjectReader

If the same record type is read repeatedly, you can create an `ObjectReader` once and reuse it:

```java
ObjectReader studentReader = mapper.readerFor(StudentRecord.class);

while (parser.nextToken() != JsonToken.END_ARRAY) {
    if (parser.currentToken() != JsonToken.START_OBJECT) {
        throw new IOException("Expected student object");
    }

    StudentRecord student = studentReader.readValue(parser);
    process(student);
}
```

`ObjectReader` holds the target type and deserialization options. It fits when an adapter has its own reading policy, such as enabling/disabling unknown-field handling or using specific coercion settings. The reader can be created when the adapter initializes and reused for every record.

Do not mutate a shared `ObjectMapper`'s configuration inside a loop. If policies differ by record type, create the appropriate readers ahead of time or select a reader by a type identified from a small envelope.

## 10. Handling Records with Generic Types

If elements in the array have generic types, you can construct a `JavaType` or `TypeReference` for each element.

Example where JSON contains wrappers:

```java
JavaType itemType = mapper.getTypeFactory()
    .constructParametricType(ApiResult.class, StudentRecord.class);

ObjectReader itemReader = mapper.readerFor(itemType);

while (parser.nextToken() != JsonToken.END_ARRAY) {
    if (parser.currentToken() != JsonToken.START_OBJECT) {
        throw new IOException("Expected result object");
    }

    ApiResult<StudentRecord> result = itemReader.readValue(parser);
    process(result);
}
```

The parser still drives the outer array; Databind maps each element according to the full `JavaType`. This combines streaming with generic types without loading the whole list.

## 11. Streaming Output Combined with Serializing Individual Objects

The hybrid model also applies when writing JSON. `JsonGenerator` writes the outer array/envelope structure, while `ObjectWriter` or `ObjectMapper` writes each DTO:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectWriter;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public static void exportStudents(
        Path path,
        Iterable<StudentRecord> students,
        ObjectMapper mapper) throws IOException {

    ObjectWriter writer = mapper.writerFor(StudentRecord.class);

    try (OutputStream output = Files.newOutputStream(path);
         JsonGenerator generator = mapper.getFactory().createGenerator(output)) {

        generator.writeStartObject();
        generator.writeStringField("exportVersion", "1");
        generator.writeArrayFieldStart("records");

        for (StudentRecord student : students) {
            writer.writeValue(generator, student);
        }

        generator.writeEndArray();
        generator.writeEndObject();
    }
}
```

The generator manages braces and document-level fields; the writer writes each object's content to the current generator. The application does not need to build a huge JSON string and splice it into an envelope.

The `Iterable` in the example must supply data in a way aligned with streaming goals. If `students` is a `List` holding millions of preloaded objects, the data still occupies heap even though output is written sequentially. Use a sequential data source or bounded cursor/stream, and close source resources properly.

## 12. Resource Management and Stream Ownership

Parsers and generators are normally managed with try-with-resources:

```java
try (InputStream input = Files.newInputStream(path);
     JsonParser parser = mapper.getFactory().createParser(input)) {
    // Read and map parts sequentially.
}
```

When a method accepts a caller-provided `InputStream`, agree on who is responsible for closing the stream. The earlier example creates the stream inside the importer, so the importer can close it. If the caller passes an already-open stream and still needs it after the importer finishes, establish clear ownership/configuration so the parser does not close the source unexpectedly.

Jackson provides `JsonParser.Feature`/`StreamReadFeature` and `JsonGenerator.Feature`/`StreamWriteFeature` related to auto-closing sources/targets. Exact APIs vary by version series; check your project's Jackson version before configuring. Do not toggle these features arbitrarily per request.

## 13. Controlling Memory: Streaming Must Span the Entire Pipeline

A streaming parser reduces memory only if downstream stages do not accumulate data unboundedly.

Example that still consumes high memory:

```java
List<StudentRecord> all = new ArrayList<>();

while (parser.nextToken() != JsonToken.END_ARRAY) {
    StudentRecord record = mapper.readValue(parser, StudentRecord.class);
    all.add(record);
}
```

The parser reads sequentially, yet `all` retains every record on the heap. When processing very large files, handle/persist each record or group into bounded batches:

```java
List<StudentRecord> batch = new ArrayList<>(500);

while (parser.nextToken() != JsonToken.END_ARRAY) {
    StudentRecord record = mapper.readValue(parser, StudentRecord.class);
    batch.add(record);

    if (batch.size() == 500) {
        repository.saveBatch(batch);
        batch.clear();
    }
}

if (!batch.isEmpty()) {
    repository.saveBatch(batch);
}
```

500 is only an illustrative size. Choose a batch size based on record footprint, heap, database speed, and transaction limits. Batches that are too small increase downstream call overhead; batches that are too large increase retained objects and retry costs.

If the producer reads faster than the consumer, an unbounded queue can also grow heap continuously. Use bounded queues, backpressure, or pull-based reading. Streaming at the parser does not automatically introduce backpressure across the entire application.

## 14. Handling Errors Mid-Document

In a large file, an error can occur after many records have already been processed. Define a policy:

- Abort the entire import when a record fails.
- Skip the faulty record and log per-record errors.
- Write valid records to a staging area and confirm the batch upon completion.
- Allow resuming from a checkpoint if the data source and format support repositioning.

The parser can throw `JsonParseException` on invalid JSON syntax. Databind can throw `JsonMappingException` when a record does not match the DTO type. I/O errors can happen if a file or network stream is interrupted. Distinguish these errors at the import adapter layer to capture source, position, and record details.

Example wrapping record mapping errors:

```java
try {
    StudentRecord record = reader.readValue(parser);
    process(record);
} catch (JsonMappingException exception) {
    throw new InvalidImportRecordException(
        "Record does not match StudentRecord schema",
        exception
    );
}
```

`InvalidImportRecordException` is an illustrative application exception. In practice, you can capture `parser.currentLocation()` or error locations from `JsonMappingException` to aid diagnosis. Do not log entire payloads if they contain sensitive information.

If some records have already been written to the database before an error occurs, do not assume the entire import rolls back automatically. Design per-batch transactions, staging tables, idempotency keys, or compensating mechanisms suited to the domain.

## 15. Limiting Input Data

Streaming avoids building large trees, yet the parser must still read and process every requested token. For untrusted data, restrict:

- Post-decompression file/body size.
- Nesting depth.
- String and number lengths.
- Maximum record count in a batch or import run.
- Processing time and read rate.
- Memory of batches, queues, and downstream layers.

Modern Jackson versions support `StreamReadConstraints` to cap nesting depth, string length, and number length. Example:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(100)
    .maxStringLength(1_000_000)
    .maxNumberLength(1_000)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

The limits above are purely illustrative. Choose limits according to your contract and actual Jackson version. Parser limits do not replace total request size, record count, or processing-time limits at the application tier.

## 16. When Should You Use the Hybrid Approach?

| Scenario | Appropriate Approach |
|---|---|
| Small JSON, stable structure | Full-DTO Data Binding |
| Large JSON that is an array of schema-stable objects | Streaming parser + per-object Data Binding |
| Envelope with small metadata and a large record array | Streaming at envelope, binding metadata and each record |
| Events with payloads varying by type | Streaming per event + Tree Model for small events or binding by type |
| Only a few fields needed from a very large object | Manual token streaming |
| Need to process a complex nested object inside a large outer document | Outer streaming + binding current subtree |
| Exporting a large array from a sequential data source | JsonGenerator + ObjectWriter per object |
| Need repeated random access across the whole document | Tree Model or intermediate storage/indexing, if memory permits |

Combining Streaming and Databind often strikes the right balance when the document is huge yet individual records have clear schemas. If the whole payload is small, direct Data Binding is usually simpler. If only a few fields are needed, manual token reading can save allocations. Choose based on real data and operations.

## 17. Common Mistakes

### Reading the Entire List Before Processing

Mapping `List<Record>` keeps code short but retains all elements on the heap. For large data, stream each object or process in bounded batches.

### Calling readValue on the Wrong Token

Before calling `mapper.readValue(parser, Record.class)`, the parser must be on the start token of an appropriate object value, typically `START_OBJECT`. If it is on `FIELD_NAME` or a scalar token, the result will not match expectations.

### Calling nextToken Too Many Times

Databind already consumes the current object. The loop only needs to call `nextToken()` to move to the next element. An extra call right after `readValue` can skip a record.

### Skipping Branches Without Validating Structure

If the `records` field must be an array, confirm the token is `START_ARRAY`. Do not treat an object or scalar as a valid list.

### Metadata Appearing After the Records Array

Do not depend on JSON key order if the contract does not mandate it. If record processing needs metadata, design order-independent handling or use an intermediate step.

### Streaming Parser While Downstream Accumulates Unboundedly

Result lists, unbounded queues, caches, or oversized batches can still exhaust the heap. Streaming must be preserved all the way to the persistence/consumer tier.

### Ambiguity Over Who Closes the Stream

Closing the parser may close the source depending on configuration. Define stream ownership explicitly and place try-with-resources at the proper layer.

## 18. Implementation Steps for the Hybrid Model

1. Identify the outermost JSON structure and which parts can grow unboundedly.
2. Decide which fields to read directly, which fields to skip, and which subtrees to map.
3. Create `JsonParser` from the `JsonFactory` of the configured mapper.
4. Validate starting tokens of the document and key objects/arrays.
5. Use the parser to read scalar metadata or skip unneeded branches with `skipChildren()`.
6. When reaching an object to process, call `ObjectReader.readValue(parser)` or `ObjectMapper.readValue(parser, Type.class)` right at the object's start token.
7. Validate DTOs, process, or save in bounded batches.
8. Advance the parser to the next token exactly once after each consumed value.
9. Verify structural completion and no trailing content if the contract requires a single JSON document.
10. Close resources according to ownership, handle errors, and log error locations as needed.
11. Measure heap, throughput, and processing time on representative data; verify downstream speed and backpressure as well.

## 19. Summary

Combining token reading and partial object mapping lets you process large JSON while retaining the benefits of strongly typed DTOs. `JsonParser` drives document flow, locates sections to process, and skips unneeded branches; `ObjectMapper` or `ObjectReader` maps the current object into a DTO; the application processes the record and continues reading.

The most important rule is keeping the parser positioned accurately when switching between the Streaming API and Databind. The parser must sit on the start token of the value to be mapped, and after `readValue()` consumes that value, the loop advances only once. Meanwhile, maintain memory bounds across the entire pipeline using batches and backpressure, manage stream lifecycles clearly, handle errors per import policy, and enforce input data limits. When individual records have clear schemas inside a very large document, this hybrid model usually provides a solid balance between efficiency and maintainability.
