# Choosing a Processing Approach by Data Size and Control Requirements

In Jackson, the same JSON document can be processed using Data Binding, the Tree Model, or the Streaming API. No single approach is always best for every situation. The right choice depends on data volume, whether the structure is stable, which parts of the data need to be accessed, and the level of control the application needs over memory, read/write flow, and errors.

An API request containing only a few properties can usually be mapped straight into a DTO. A JSON file containing millions of records requires a different approach: if read entirely into a `List` or a `JsonNode` tree, the application may have to keep all the data in the heap at the same time. In that case, the Streaming API or a hybrid of streaming with per-record mapping is more suitable.

This topic focuses on choosing a processing approach in Jackson's architecture along two main axes: **data size and shape**, along with **required level of control**.

## 1. Three Primary Processing Approaches in Jackson

Jackson provides three common levels of working with JSON:

| Processing Approach | Representative APIs | How the Program Sees Data | Key Characteristics |
|---|---|---|---|
| Data Binding | `ObjectMapper`, `ObjectReader`, `ObjectWriter` | Strongly typed Java objects | Convenient when structure is known; typically creates the entire object graph of the read value |
| Tree Model | `JsonNode`, `ObjectNode`, `ArrayNode` | Tree of JSON nodes | Flexible when structure varies or multiple locations need inspection and editing |
| Streaming API | `JsonParser`, `JsonGenerator` | Sequence of tokens read or written sequentially | Fine-grained control; can process incrementally without holding the entire document in memory |

These approaches are not mutually exclusive. Jackson Databind's Data Binding and Tree Model are themselves built on top of Jackson Core's parsers/generators. An application can use the Streaming API to iterate over a very large array, then use Data Binding to convert each object in the array into a DTO. This is often a balanced choice between control and code readability.

## 2. Data Size Is More Than Just File Byte Count

Before choosing an API, you need to understand where data actually consumes resources. The size of a JSON file on disk or an HTTP body does not equal the amount of heap the application needs.

When reading JSON, data can exist in several forms:

```text
HTTP Body / JSON file
        |
        v
Input bytes and read buffers
        |
        v
JSON tokens or JsonNode tree
        |
        v
Java objects, Strings, Lists, Maps, and nested objects
        |
        v
Business processing / persistence / response
```

A short JSON string can create many Java objects, character strings, and collection elements. The object graph in the heap is often larger than the input text size due to object header overhead, references, collection structures, and string storage. If data is compressed during transit, the decompressed size can also be substantially larger than the size over the network.

Therefore, when evaluating data scale, consider:

- Decompressed byte count and number of characters to process.
- Number of elements in arrays or number of objects to instantiate.
- Nesting depth and number of properties per object.
- Maximum length of strings, numbers, and field names.
- Number of Java objects held simultaneously in the heap.
- Whether the data needs random access, sorting, or global aggregation, or only a single pass.
- Arrival rate of data and processing capacity of downstream layers.

Do not set a fixed byte threshold to decide when to use the Streaming API. For the same JSON size, a list of many small objects can have a different cost profile than a single object containing very long strings or a deeply nested tree. Measure on representative data within the application's actual memory limits.

## 3. Data Binding: Choose When Structure Is Clear and the Object Graph Fits in Memory

Data Binding is suitable when the application knows the data structure in advance and wants to work with concretely typed Java classes. This is a common choice for API requests/responses, DTOs, small configurations, and moderately sized messages.

For example, JSON describing a student:

```json
{
  "id": 23,
  "name": "Lan",
  "active": true
}
```

Java model:

```java
public class Student {
    private long id;
    private String name;
    private boolean active;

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
}
```

Reading a single object:

```java
ObjectMapper mapper = new ObjectMapper();

try (InputStream input = Files.newInputStream(path)) {
    Student student = mapper.readValue(input, Student.class);
    process(student);
}
```

Passing an `InputStream` avoids manually reading the entire file into a `String` before parsing. However, Jackson still constructs the object graph corresponding to the mapped value. If the root value is a large array mapped to `List<Student>`, the entire list typically remains held in memory after reading completes.

Example reading the entire list:

```java
List<Student> students;

try (InputStream input = Files.newInputStream(path)) {
    students = mapper.readValue(
        input,
        new TypeReference<List<Student>>() {}
    );
}

for (Student student : students) {
    process(student);
}
```

The snippet above is concise and easy to read. It is suitable when the number of elements is bounded within what the application can safely hold. However, if the file has millions of elements, `List<Student>` and its child objects can consume large amounts of heap, increasing garbage collection time or leading to `OutOfMemoryError`.

**Choose direct Data Binding when:**

- The JSON structure is stable and has a corresponding DTO or Java model.
- Each request or message payload has a reasonable size bound.
- Business logic needs to use many fields and typed relationships on the objects.
- Keeping the object graph in memory fits within the heap budget.
- Code clarity and maintainability matter more than manual token-level control.

Data Binding does not mean loading the entire file into a string. Using `InputStream` or `Reader` still allows Jackson to read from a sequential source; the distinction to watch is **whether the resulting objects are held entirely in memory**.

## 4. Tree Model: Choose When Flexibility and Dynamic Structure Access Are Needed

The Tree Model represents JSON as a tree of nodes. `ObjectNode` represents objects, `ArrayNode` represents arrays, and `JsonNode` is the base type for working with different kinds of nodes.

Example reading a document:

```java
JsonNode root;

try (InputStream input = Files.newInputStream(path)) {
    root = mapper.readTree(input);
}

String eventType = root.path("eventType").asText();
JsonNode payload = root.path("payload");
```

The Tree Model is useful when:

- JSON structure varies across message types.
- Only part of the document has a stable schema.
- The program needs to traverse, search, or modify multiple places in JSON.
- Unknown data parts must be preserved intact while updating a few fields.
- Dynamic JSON must be built before writing it out.

Example modifying a property:

```java
ObjectNode root = (ObjectNode) mapper.readTree(json);
root.put("processed", true);
root.put("source", "import-job");

String updatedJson = mapper.writeValueAsString(root);
```

The Tree Model makes operations convenient because the program can access a node multiple times. In return, the whole tree usually has to reside in memory. For a huge JSON document, building a tree can take even more heap than mapping directly to a compact Java model, since the tree requires node objects and reference structures for every element.

Another note: `path("field")` returns `MissingNode` if the path is not found; `get("field")` can return `null` when the field does not exist. Whichever approach you use, distinguish missing fields, JSON fields with value `null`, and mistyped values when the data contract requires differentiating those states.

**Choose the Tree Model when** flexibility and structural JSON manipulation matter more than maximizing memory savings, and the document is small enough to fit in the heap.

## 5. Streaming API: Choose When Sequential Processing and Resource Control Are Needed

Jackson Core's Streaming API works with tokens such as `START_OBJECT`, `FIELD_NAME`, `VALUE_STRING`, `START_ARRAY`, and `END_ARRAY`. The parser reads sequentially from the data source; the generator writes JSON incrementally.

The main advantage is that the program can process a chunk and then release or forward it, rather than holding the entire document in memory. This is particularly useful for large files, continuous data streams, or pipelines that process records one by one.

### 5.1. Reading a Large Array Object by Object

Suppose a JSON file contains an array of many `Student` objects:

```json
[
  {"id": 23, "name": "Lan", "active": true},
  {"id": 24, "name": "Minh", "active": false},
  {"id": 25, "name": "An", "active": true}
]
```

You can use a parser to iterate over each element, then have `ObjectMapper` map each individual object:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public class LargeStudentImport {
    public static void importStudents(Path path, ObjectMapper mapper)
            throws IOException {
        try (InputStream input = Files.newInputStream(path);
             JsonParser parser = mapper.getFactory().createParser(input)) {

            if (parser.nextToken() != JsonToken.START_ARRAY) {
                throw new IOException("Expected a JSON array");
            }

            JsonToken token;
            while ((token = parser.nextToken()) != JsonToken.END_ARRAY) {
                if (token == null) {
                    throw new IOException("Unexpected end of JSON array");
                }
                if (token != JsonToken.START_OBJECT) {
                    throw new IOException("Expected a student object");
                }

                Student student = mapper.readValue(parser, Student.class);
                process(student);
            }

            if (parser.nextToken() != null) {
                throw new IOException("Unexpected content after JSON array");
            }
        }
    }

    private static void process(Student student) {
        // Validate and persist one record, or pass it to the next stage.
    }
}
```

The parser stops at the start of the array, and then the loop advances to each `START_OBJECT`. `mapper.readValue(parser, Student.class)` consumes the current object and returns a `Student`. The loop continues with the next token. As a result, the application only needs to hold the record currently being processed and whatever data the business layer intentionally accumulates.

This is a hybrid pattern: the Streaming API controls traversal of the large document, while Data Binding handles the structure of each element. Code still works with strongly typed DTOs without creating a `List<Student>` for the entire file.

### 5.2. Manually Reading Only Needed Fields

If only a few fields are needed from each object, tokens can be read directly instead of creating full DTOs:

```java
try (JsonParser parser = mapper.getFactory().createParser(input)) {
    while (parser.nextToken() != null) {
        if (parser.currentToken() == JsonToken.FIELD_NAME
                && "eventType".equals(parser.currentName())) {
            parser.nextToken();
            String eventType = parser.getValueAsString();
            handleEventType(eventType);
        }
    }
}
```

This only illustrates finding a field in a token stream. With nested structures, real code must track object/array positions and handle each field's proper scope. If you need to skip an entire nested object or array without reading every token inside, `parser.skipChildren()` can advance to the end of that child structure.

Manual token reading provides high control, but easily leads to complex code when structures have many branches, optional fields, or nested types. When elements have a stable model, mapping individual objects is usually easier to maintain.

### 5.3. Writing JSON in a Stream

When generating a large output, avoid concatenating the entire JSON into one string unnecessarily. You can use `JsonGenerator` to write an array and each object sequentially:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public static void exportStudents(
        Path path,
        Iterable<Student> students,
        ObjectMapper mapper) throws IOException {

    try (OutputStream output = Files.newOutputStream(path);
         JsonGenerator generator = mapper.getFactory().createGenerator(output)) {

        generator.writeStartArray();
        for (Student student : students) {
            generator.writeObject(student);
        }
        generator.writeEndArray();
    }
}
```

The generator writes the array start marker, each object, and the array end marker to the output stream. `Iterable<Student>` here must supply data in a way aligned with memory-saving goals; if it is already a huge pre-loaded `List`, storing the list still consumes heap. Streaming at the JSON layer does not automatically make the entire pipeline streaming.

**Choose the Streaming API when:**

- The document is too large to keep, or should not keep, the entire object graph in the heap.
- Data can be processed sequentially, record by record or chunk by chunk.
- You need to stop early on a condition, skip unnecessary branches, or control read/write order.
- You need to bound the amount of data entering each step of a pipeline.
- You need continuous reading/writing from files, network streams, or other data sources.

## 6. Choosing a Hybrid Approach: Streaming Outside, Binding Inside

In many data import/export systems, the most practical option is not picking a single API for every structural level.

For example, a file containing millions of orders:

```text
InputStream
    |
    v
JsonParser reads array sequentially
    |
    +--> ObjectMapper maps one order into Order DTO
    |        |
    |        v
    |     Validate record
    |        |
    |        v
    |     Write in batches to database
    |
    +--> Read next object
    |
    v
End array and verify no trailing content remains
```

This hybrid approach offers several benefits:

- The parser controls the scope of the large document and the current position.
- Data Binding turns each element into a structured Java type.
- Validation and persistence can be done in batches to balance I/O overhead.
- Memory is bounded close to the size of one record plus the active batch, provided downstream layers also do not accumulate unboundedly.

If each batch has `B` records and each record has an average object graph taking `M` bytes, the record data held in memory can be proportional to `B × M`, plus parser buffers, batch metadata, and other structures. This is only an estimation model; measure actual heap usage because object size varies with content and the JVM.

Small batches reduce heap usage and data retention time, but may increase the number of database calls. Large batches reduce write calls, but increase memory usage and the cost of rollbacks or retries. Choose batch size based on throughput, memory limits, and transactional capabilities of the target system.

## 7. Choosing by Control Requirements

Data size is only part of the decision. The required level of control also affects which API to use.

| Requirement | Data Binding | Tree Model | Streaming API |
|---|---|---|---|
| Stable schema, typed DTOs needed | Very suitable | Usable, but values must be extracted manually | Can be combined with per-object binding |
| Dynamic schema or many variants | Needs multiple types or custom deserializers | Suitable | Suitable if processed sequentially with manual structure handling |
| Accessing the same field multiple times, across multiple places | Via Java properties | Convenient via node paths | Harder because the stream primarily moves forward |
| Editing multiple places in a document | Usually edit objects then serialize | Very convenient | Requires building a new write stream or transformation logic |
| Single-pass processing, skipping unneeded parts | Can read whole objects | Usually builds the whole tree | Very suitable |
| Bounding heap on very large documents | Hard if mapping the whole document | Hard if holding the whole tree | Best fit if downstream also processes incrementally |
| Control over tokens, ordering, and syntax structure | Less granular | Exposed via parsed tree | Most direct control |
| Simplicity of business code | Usually highest | Moderate | Lower if state must be managed manually |

Ask concrete questions before choosing:

1. Does the application need all the data at the same time? If yes, Data Binding or Tree Model may work, provided memory is sufficient.
2. Can each object be processed independently? If yes, streaming element by element is usually a good option.
3. Is the structure stable and described by DTOs? If yes, Data Binding reduces manual conversion code.
4. Do unknown fields need to be preserved or edited? If yes, the Tree Model can be convenient when the document fits in memory.
5. Is backward access, sorting, or cross-referencing between elements needed? If yes, streaming may need additional indexes, temporary storage, or a separate processing pass.
6. Are there limits on depth, string length, element count, or processing time? If yes, design limits in both the parser and downstream layers.

## 8. Controlling Memory and Resources Across the Entire Pipeline

The Streaming API helps avoid holding the entire document, but is only effective when subsequent layers also process in a streaming fashion. Several design mistakes commonly negate this benefit:

- Reading the entire file with `Files.readString` or `readAllBytes` before creating a parser.
- Using a streaming parser but adding every DTO to an unbounded `ArrayList`.
- Reading record by record but keeping all results in a cache or log.
- Writing output by building one massive JSON string in memory.
- Pushing data into an unbounded queue faster than consumers can process it.
- Using an overly large batch or holding many batches concurrently while waiting on I/O.

A streaming pipeline needs flow-control mechanisms. If database writing is slower than JSON reading, the producer must wait or use a bounded queue. If a queue is unbounded, queued data can grow until heap runs out even though the parser reads token by token.

Beyond heap, account for:

- **I/O resources:** close streams, parsers, and generators promptly; handle timeouts and read/write errors.
- **Input limits:** limit decompressed body or file size, record counts, nesting depth, string length, and number length.
- **CPU pressure:** deeply nested JSON, large strings, conversion expressions, or expensive validation all affect throughput.
- **Backpressure:** throttle read rate or number of pending items when downstream cannot keep up.
- **Stopping and cancellation:** when a request is cancelled or a deadline expires, the pipeline must stop reading and release resources.
- **Consistency:** record-by-record processing may have already persisted partial data before hitting an error on a later record; define appropriate transactions, checkpoints, retries, and idempotency.

### 8.1. Structural Limits When Reading Untrusted Data

For data from clients or external sources, never assume documents have reasonable size and depth. Newer Jackson versions provide `StreamReadConstraints` to set limits on certain content characteristics, such as nesting depth, string length, and number length.

Example with a Jackson version supporting this API:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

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

The numbers above only illustrate how to configure, not limits suitable for every application. Choose values according to API contracts, valid data sizes, and the Jackson version in use. Parser limits also do not replace HTTP server request limits, total record limits, or business validation.

For untrusted JSON, avoid enabling polymorphic default typing indiscriminately. If polymorphic deserialization is needed, explicitly declare allowed types and design a controlled data contract.

### 8.2. Closing Resources Properly

Parsers and generators are typically managed with try-with-resources:

```java
try (InputStream input = Files.newInputStream(inputPath);
     JsonParser parser = mapper.getFactory().createParser(input)) {
    // Read tokens or map individual elements.
}
```

```java
try (OutputStream output = Files.newOutputStream(outputPath);
     JsonGenerator generator = mapper.getFactory().createGenerator(output)) {
    // Write JSON sequentially.
}
```

By default, parsers/generators may close the source or target according to Jackson configuration. When a source or target is shared and its lifecycle is managed by another component, check appropriate auto-close options to avoid closing resources unintentionally. Regardless of configuration, stream ownership and closing time must be clear.

## 9. Performance: Measure by Workload Instead of Guessing

Streaming typically lowers peak memory when incremental processing is possible, but does not guarantee always being faster. Data Binding can be fast and concise for stable DTOs. Tree Model incurs node creation cost but is convenient when multiple accesses are needed. Manual streaming can reduce allocations but increases branching and operations in code.

When comparing, use the same data and the same business work. If one approach only parses while another parses, validates, and writes to a database, timing results cannot be compared directly.

A meaningful measurement should track:

| Metric | What It Indicates |
|---|---|
| Total processing time | Overall task latency |
| Throughput (records/sec or MB/sec) | Steady-state processing speed |
| Peak heap and allocation rate | Memory pressure and volume of allocated objects |
| GC pauses and GC frequency | Impact of allocation on latency |
| CPU time | Cost of parsing, conversion, and validation |
| Downstream call count and batch size | Data write cost and throttling capability |
| Behavior on malformed data | Ability to stop, recover, and limit blast radius |

Test across varied cases: small and large payloads, flat and deeply nested objects, short and long strings, valid and invalid data, as well as representative concurrency levels. Run long enough to observe GC and steady state; a short run may only reflect JIT or cache effects.

If microbenchmarking is needed, JMH can measure parsing or mapping cost in isolation. For real workloads, measure end-to-end on a pipeline close to the deployment environment, including I/O and downstream. Do not optimize the parser when actual time is mostly spent in the database or network.

## 10. Concrete Selection Scenarios

### Scenario A: REST Request Containing a Small Object

An endpoint receives account information with a few dozen fields and a bounded payload. Using Data Binding into a request DTO is the natural choice. The controller or service layer can validate and process using Java properties.

```java
AccountRequest request = mapper.readValue(body, AccountRequest.class);
validate(request);
accountService.update(request);
```

If a web framework already integrates Jackson automatically, you usually do not need to call `ObjectMapper` manually in the controller; declaring the DTO as a request parameter lets the framework perform mapping under shared configuration.

### Scenario B: Import File with Millions of Records

Do not read the entire file into `List<Record>`. Use `JsonParser` to iterate through the array, map each object to a DTO, validate, and write in batches. Bound record count, payload size, and pending batches. If retries are needed, design checkpoints or idempotency keys to avoid duplicate imports on reruns.

### Scenario C: Gateway Receiving Multiple Event Types

Events share common fields such as `type`, `timestamp`, but have different payloads. You can read the envelope using the Tree Model or use Data Binding for an envelope class with a `JsonNode payload` field. After determining `type`, convert the payload into the matching DTO. If each message is small, the Tree Model is convenient; if it is a massive stream of events in one file, use streaming to iterate message by message before processing the payload.

Example envelope model:

```java
public class EventEnvelope {
    private String type;
    private JsonNode payload;

    public String getType() {
        return type;
    }

    public void setType(String type) {
        this.type = type;
    }

    public JsonNode getPayload() {
        return payload;
    }

    public void setPayload(JsonNode payload) {
        this.payload = payload;
    }
}
```

After reading the envelope, the program can select the target type from an allowlist of event types:

```java
switch (envelope.getType()) {
    case "student.created" -> {
        StudentCreated event = mapper.treeToValue(
            envelope.getPayload(), StudentCreated.class);
        handle(event);
    }
    case "student.disabled" -> {
        StudentDisabled event = mapper.treeToValue(
            envelope.getPayload(), StudentDisabled.class);
        handle(event);
    }
    default -> throw new IllegalArgumentException("Unsupported event type");
}
```

Selecting types from an explicit allowlist keeps the event contract easier to control. Do not take arbitrary class names from input data to load or instantiate Java types.

### Scenario D: Editing a Few Fields in a Configuration File

A small JSON configuration file contains several property groups and needs a few nodes updated without creating dozens of DTOs. The Tree Model fits because you can read the tree, edit nodes, and write the document back out. If the file is very large, consider a streaming transformation step producing a new output document, since the Tree Model keeps the entire tree in memory.

### Scenario E: Exporting a Report with a Large Row Count

If the data source returns rows or pages incrementally, use `JsonGenerator` to write an array or JSON lines incrementally. Avoid collecting all rows into a `List` before serializing. Define how to handle mid-stream data source failures: the output file might not be complete JSON yet, so you can write to a temporary file and rename it to the target file only after successful completion.

## 11. Decision Process

You can apply the following process when designing a new JSON flow:

```text
Start: determine data size and structure
                    |
                    v
      Is the entire document needed at once?
             /               \
           Yes                No
           |                    |
           v                    v
   Does payload fit      Can it be processed
       in heap?             sequentially?
      /       \              /       \
    Yes        No          Yes        No
    |            |           |           |
    v            v           v           v
 Data Binding  Redesign     Streaming  Add temporary
 or Tree       around       or hybrid  storage, index, or
 Model         batches,     binding    intermediate step
               streaming
                    |
                    v
       Measure heap, latency, throughput,
       GC, and error behavior on real data
```

Explaining the process:

1. Identify the data source, decompressed size, element count, and nested structure.
2. Determine whether the application genuinely needs access to the entire document simultaneously.
3. If not, check whether individual elements can be processed independently or in batches.
4. If the schema is stable, prefer mapping individual elements to DTOs; if the structure is dynamic and requires editing, consider the Tree Model for data that fits in memory.
5. If backward access, global sorting, or cross-referencing is needed, identify supplementary storage instead of trying to hold everything in the heap.
6. Set resource limits, error handling, and retry policies before moving to production.
7. Measure with representative data and realistic concurrency, then adjust the approach or batch size based on results.

## 12. Reference Decision Table

| Problem Characteristics | Starting Choice | Reason |
|---|---|---|
| Small JSON, stable schema, working with DTOs needed | Data Binding | Concise code, clear data types |
| Small/medium JSON, dynamic schema, many nodes need editing | Tree Model | Easy to access and transform structure |
| Very large JSON, single-pass traversal only | Streaming API | Avoids keeping the entire document |
| Large array of records with stable schema | Streaming + per-record Data Binding | Combines memory efficiency with convenient DTOs |
| Input stream needs many irrelevant branches skipped | Streaming API | Can skip parts not needing processing |
| Dynamic JSON but each message is small | Tree Model or envelope + `JsonNode` | Flexible per payload type |
| Need to write large output from sequential source | `JsonGenerator` | Incremental writing, avoids giant output strings |
| Need sorting or cross-referencing across large dataset | Streaming combined with storage/index | Pure streaming does not provide random access |

Do not treat this table as a rigid rule. A payload considered “large” in a small-heap environment might still fit Data Binding elsewhere. Conversely, an API receiving moderate payloads under high concurrency may still need limits and streaming processing to keep total live objects within budget.

## 13. Common Misconceptions

### “Using InputStream means memory-efficient streaming”

Not necessarily. `ObjectMapper.readValue(input, new TypeReference<List<Item>>() {})` reads from a stream yet still constructs and returns the entire list. Distinguish a sequential read source from how the application retains results.

### “Streaming parser is always faster than Data Binding”

No. Streaming can reduce allocations and peak heap, but manual token logic can consume CPU and complicate code. Measure on the same workload.

### “JSON data small on the network is definitely small in the heap”

No. Decompression, strings, object headers, collections, and references make heap size differ from bytes transmitted.

### “Processing record by record means the pipeline cannot run out of memory”

No. Unbounded queues, caches, batches, logs, or result lists can still accumulate data. Throttle the pace from input to storage.

### “Tree Model uses less memory than DTOs”

There is no such guarantee. The Tree Model is convenient and flexible, but each node has its own object overhead. With a stable schema, mapping to compact DTOs may fit better; for large documents, both can use too much memory if held in full.

### “Streaming automatically solves random access and sorting”

Streaming primarily supports sequential processing. If business logic requires backward access, global sorting, or joining distant records, you must add storage, indexes, partitions, or a separate processing stage.

## 14. Architectural Conclusion

Start from the requirements of the data flow. When the schema is stable and payloads fit within memory bounds, Data Binding usually yields clear business code. When the structure is dynamic and many nodes must be accessed or transformed, the Tree Model is convenient if the document is small enough to stay in the heap. When data is large, must be processed sequentially, or requires granular resource control, the Streaming API is the right choice; combining a parser with per-record Data Binding often balances efficiency and maintainability.

The ultimate deciding factor is the entire pipeline. A parser may read token by token, but if the application accumulates every result, uses unbounded queues, or constructs a gigantic output string, memory pressure remains. Design input limits, batching, backpressure, error handling, and resource lifecycles alongside JSON parsing, and verify your choice with measurements on real data.
