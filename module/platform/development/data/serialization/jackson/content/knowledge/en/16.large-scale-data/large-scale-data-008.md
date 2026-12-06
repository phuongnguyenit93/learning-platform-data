# Bounding Memory When Reading Large Arrays

When an API or JSON file contains hundreds of thousands or millions of elements in an array, how the data is read directly determines how much heap the application needs. If you use `ObjectMapper.readValue()` to map the entire array into a `List<T>`, Jackson must create objects for every element and the list holds all those objects in memory. With large payloads or many concurrent requests, this can trigger garbage collection pressure, increase latency, or lead to `OutOfMemoryError`.

Jackson's Streaming API allows reading an array sequentially with `JsonParser`. The application can map only the current object into a DTO using `ObjectReader` or `ObjectMapper`, finish processing it, and move on to the next element. Combined with bounded batches, bounded queues, and backpressure, this reading approach keeps the amount of live data in the heap under control.

The crucial point is that streaming must run end-to-end across the pipeline. Even if the parser reads sequentially, if code still adds every DTO to an `ArrayList`, pushes data into an unbounded queue, or keeps entities inside an ORM persistence context, memory still grows with the total number of elements.

## 1. Why Can Reading an Entire Array Consume So Much Memory?

Suppose an endpoint returns JSON:

```json
{
  "total": 4,
  "items": [
    {"id": 101, "name": "Lan", "active": true},
    {"id": 102, "name": "Minh", "active": false},
    {"id": 103, "name": "An", "active": true},
    {"id": 104, "name": "Hoa", "active": true}
  ]
}
```

For small data, mapping the entire response into a DTO is convenient:

```java
public class ImportResponse {
    private long total;
    private List<StudentDto> items;

    // Getters and setters.
}

ImportResponse response = mapper.readValue(
    input,
    ImportResponse.class
);

for (StudentDto item : response.getItems()) {
    process(item);
}
```

For a large array, `List<StudentDto>` retains references to every DTO. Each DTO may contain strings, collections, and nested objects. Beyond the raw JSON data, the JVM must allocate object headers, references, `ArrayList` backing arrays, string objects, and child objects.

Therefore, the JSON file size on disk is not the required heap size. For example, a 100 MB file does not mean the application only needs 100 MB of extra heap. The parsed object graph can be many times larger depending on structure and object count.

### 1.1. Sources of Memory Consumption

In a JSON reading pipeline, heap can be consumed by:

- A JSON string or byte array if the application reads the entire body into `String` or `byte[]` before parsing.
- Internal buffers of the stream, parser, and decoder.
- A `JsonNode` tree if the application calls `readTree()` on the whole document.
- DTOs and child objects created by Data Binding.
- Collections holding elements, such as `ArrayList`, `HashMap`, or `LinkedHashMap`.
- Batches waiting to be written to the database.
- Queues between producer and consumer.
- Entities and tracking state in an ORM persistence context.
- Buffers of the HTTP client, compression, logging, and other processing layers.

A good design accounts for all of these components, not just the parser.

## 2. Avoid Reading the Entire Content into a String or Byte Array

Even if you ultimately use Data Binding, prefer passing an `InputStream` directly to Jackson instead of reading the whole file into a string first.

Avoid doing this with large files:

```java
String json = Files.readString(path);
List<StudentDto> students = mapper.readValue(
    json,
    new TypeReference<List<StudentDto>>() {}
);
```

This snippet can hold in memory simultaneously:

1. The full JSON string.
2. The created list of DTOs.
3. Each DTO's child objects and Java strings.

Reading from a stream avoids holding a copy of the JSON string:

```java
try (InputStream input = Files.newInputStream(path)) {
    List<StudentDto> students = mapper.readValue(
        input,
        new TypeReference<List<StudentDto>>() {}
    );
}
```

However, the second example still constructs and retains the full `List<StudentDto>`. It eliminates part of the input memory overhead, but does not solve retaining the entire object graph.

To bound memory by the number of elements actively being processed, you need to read the array object by object.

## 3. Reading an Array Sequentially with JsonParser

Jackson Core's Streaming API reads JSON token by token. For a root-level array, the main tokens look like:

```text
START_ARRAY
  START_OBJECT
    FIELD_NAME
    VALUE_NUMBER_INT
    FIELD_NAME
    VALUE_STRING
  END_OBJECT
  START_OBJECT
    ...
  END_OBJECT
END_ARRAY
```

The parser does not need to construct the entire array as a Java structure. The application can pause at each `START_OBJECT`, have Databind map that object into a DTO, and process it immediately.

Example DTO:

```java
public class StudentDto {
    private long id;
    private String name;
    private boolean active;

    public StudentDto() {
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

Function to read element by element:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class StudentFileReader {
    private final ObjectReader studentReader;

    public StudentFileReader(ObjectMapper mapper) {
        this.studentReader = mapper.readerFor(StudentDto.class);
    }

    public void read(Path path) throws IOException {
        try (InputStream input = Files.newInputStream(path);
             JsonParser parser = studentReader.getFactory().createParser(input)) {

            if (parser.nextToken() != JsonToken.START_ARRAY) {
                throw new IOException("Expected a JSON array");
            }

            while (true) {
                JsonToken token = parser.nextToken();

                if (token == JsonToken.END_ARRAY) {
                    break;
                }
                if (token == null) {
                    throw new IOException("Unexpected end of JSON array");
                }
                if (token != JsonToken.START_OBJECT) {
                    throw new IOException("Each item must be an object");
                }

                StudentDto student = studentReader.readValue(parser);
                process(student);
            }

            if (parser.nextToken() != null) {
                throw new IOException("Unexpected content after the array");
            }
        }
    }

    private void process(StudentDto student) {
        // Validate and handle one student.
    }
}
```

`ObjectReader` is created once for `StudentDto` and reused. When the parser is positioned at `START_OBJECT`, `readValue(parser)` reads the current object. Once mapping completes, the parser has already consumed that object; the loop calls `nextToken()` to advance to the next element.

Do not call an extra `nextToken()` immediately after `readValue()` looking for `END_OBJECT`, because Databind has already consumed the full object. Doing so can skip the first token of the next element.

## 4. Reading an Array Nested Inside a Large Object

Many APIs do not return an array at the root, but wrap it inside an envelope:

```json
{
  "batchId": "B-2026-001",
  "source": "partner-a",
  "items": [
    {"id": 101, "name": "Lan", "active": true},
    {"id": 102, "name": "Minh", "active": false}
  ],
  "diagnostics": {
    "trace": "large optional metadata"
  }
}
```

You can use the parser to read outer fields, stream `items`, and skip `diagnostics`:

```java
public void readEnvelope(InputStream input, ObjectMapper mapper)
        throws IOException {

    ObjectReader itemReader = mapper.readerFor(StudentDto.class);
    String batchId = null;
    boolean itemsSeen = false;

    try (JsonParser parser = mapper.getFactory().createParser(input)) {
        if (parser.nextToken() != JsonToken.START_OBJECT) {
            throw new IOException("Expected an object envelope");
        }

        while (true) {
            JsonToken token = parser.nextToken();
            if (token == JsonToken.END_OBJECT) {
                break;
            }
            if (token == null) {
                throw new IOException("Unexpected end of envelope");
            }
            if (token != JsonToken.FIELD_NAME) {
                throw new IOException("Expected a field name");
            }

            String fieldName = parser.currentName();
            JsonToken valueToken = parser.nextToken();

            if ("batchId".equals(fieldName)) {
                if (valueToken != JsonToken.VALUE_STRING) {
                    throw new IOException("batchId must be a string");
                }
                batchId = parser.getText();
            } else if ("items".equals(fieldName)) {
                if (valueToken != JsonToken.START_ARRAY) {
                    throw new IOException("items must be an array");
                }
                itemsSeen = true;
                readItems(parser, itemReader, batchId);
            } else {
                parser.skipChildren();
            }
        }

        if (parser.nextToken() != null) {
            throw new IOException("Unexpected trailing content");
        }
    }

    if (!itemsSeen) {
        throw new IOException("Required items array is missing");
    }
}

private void readItems(
        JsonParser parser,
        ObjectReader itemReader,
        String batchId) throws IOException {

    while (true) {
        JsonToken token = parser.nextToken();
        if (token == JsonToken.END_ARRAY) {
            return;
        }
        if (token == null) {
            throw new IOException("Unexpected end of items array");
        }
        if (token != JsonToken.START_OBJECT) {
            throw new IOException("Each item must be an object");
        }

        StudentDto item = itemReader.readValue(parser);
        process(batchId, item);
    }
}
```

This example demonstrates traversing an envelope, while also highlighting a design issue: JSON objects should not be assumed to have a fixed field order. If `items` appears before `batchId`, the `batchId` variable will still be `null` at that point. For protocols where metadata is required before processing records, design without relying on key order—such as putting metadata in a separate header, using a staging step, or enforcing and verifying order on the producer if internal protocols permit.

If metadata only needs to be attached to each record and order is not guaranteed, you can buffer a small batch and process it once metadata is available. Never buffer every record without bound just waiting for a field at the end of the document.

## 5. Estimating Memory Usage

With full-array Data Binding, heap grows with total element count and object graph size:

```text
Heap for full list
  ~ ArrayList + all DTOs + all child fields/collections/strings
```

With streaming and record-by-record processing:

```text
Heap for sequential processing
  ~ parser buffers
  + current DTO
  + temporary data during DTO processing
  + bounded downstream buffer
```

With batch size `B` and average object graph size per record `M`, retained record data can be roughly estimated near `B × M`, plus buffers, metadata, and overhead from other layers. This is only a high-level model; actual size depends on the JVM, class layout, field count, string lengths, collections, and processing logic.

For example, if each mapped record occupies 4 KB on average and a batch holds 500 records, record data in the batch may be roughly 2 MB before accounting for other overhead. Retaining 500,000 records can push corresponding data into gigabytes. Never use the JSON size on disk to directly extrapolate exact heap usage.

Beyond batches, concurrency also multiplies memory requirements. If each request can hold 20 MB and the system processes 100 requests concurrently, that data alone can occupy roughly 2 GB. Therefore, concurrency limits, queues, and batch sizes must be designed together.

## 6. Processing Each Element Immediately After Reading

The simplest way to bound memory is processing a record immediately after mapping:

```java
StudentDto item = itemReader.readValue(parser);
validate(item);
repository.save(item);
```

Advantages:

- No need to retain the entire array.
- Easy to identify which record caused an error.
- Can stop early when encountering a specific condition or severe error.
- Application memory mainly depends on the current record and the storage layer.

The downside is that writing record by record can cause many round-trips to the database or external services. If each save operation has high fixed overhead, batching is usually more efficient.

## 7. Using Bounded Batches

Batching collects a number of records before writing. After the batch finishes processing, the list is released or reused.

```java
private static final int BATCH_SIZE = 500;

List<StudentDto> batch = new ArrayList<>(BATCH_SIZE);

while (true) {
    JsonToken token = parser.nextToken();

    if (token == JsonToken.END_ARRAY) {
        break;
    }
    if (token == null) {
        throw new IOException("Unexpected end of array");
    }
    if (token != JsonToken.START_OBJECT) {
        throw new IOException("Expected an object item");
    }

    StudentDto item = itemReader.readValue(parser);
    batch.add(item);

    if (batch.size() == BATCH_SIZE) {
        repository.saveBatch(batch);
        batch.clear();
    }
}

if (!batch.isEmpty()) {
    repository.saveBatch(batch);
    batch.clear();
}
```

Batch size caps the number of elements pending processing. Choose an appropriate value by measuring:

- Average and worst-case object graph size.
- Available heap and expected concurrency.
- Cost per database or service call.
- Transaction size and driver/database limits.
- Retry cost if a batch fails.

A batch that is too small increases database calls and lowers throughput. A batch that is too large increases heap usage, transaction hold time, and reprocessing cost on failure. No single fixed value fits every system.

Note that `batch.clear()` only removes references from the list. It does not force the JVM to run garbage collection immediately. Once no references to the DTOs remain, the garbage collector can reclaim them at an appropriate time.

## 8. Bounding the Persistence Context When Using JPA/Hibernate

A common mistake is streaming JSON record by record while still creating entities and keeping them in the ORM's persistence context. Hibernate typically tracks loaded or persisted entities inside a `Session`/`EntityManager`. Importing millions of entities in one transaction without flushing/clearing still allows memory to grow with the total number of entities.

For batch inserts/updates, use a flush-and-clear cycle:

```java
int batchSize = 500;
int count = 0;

for (StudentDto dto : batch) {
    StudentEntity entity = mapper.toEntity(dto);
    entityManager.persist(entity);
    count++;

    if (count % batchSize == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}

entityManager.flush();
entityManager.clear();
```

`flush()` pushes pending changes down to the database. `clear()` detaches entities from the persistence context, reducing the number of objects the ORM continues tracking. Understand that `clear()` affects all managed entities in that persistence context; do not call it indiscriminately if the same transaction still needs to work with other entities.

Additionally, overly large transactions can hold locks, transaction logs, or database resources for a long time. Splitting transactions per batch reduces resource usage, but alters atomicity semantics: if the fifth batch fails, the first four batches may already be committed. Decide explicitly whether the import must be all-or-nothing atomic or whether per-batch commits with retry/idempotency mechanisms are acceptable.

## 9. Backpressure and Bounded Queues

In an asynchronous pipeline, the parser may read faster than the consumer writes to the database. If the producer pushes DTOs into an unbounded queue, the queue will hold more and more objects and drive heap up.

Unsafe example:

```java
BlockingQueue<StudentDto> queue = new LinkedBlockingQueue<>();
```

The constructor without capacity creates a queue practically unbounded up to available memory. When the consumer slows down, the producer keeps reading and adding elements.

Use a bounded queue:

```java
BlockingQueue<StudentDto> queue = new ArrayBlockingQueue<>(1_000);
```

A producer using `put()` will wait when the queue is full:

```java
StudentDto item = itemReader.readValue(parser);
queue.put(item);
```

The consumer retrieves items to process:

```java
while (running || !queue.isEmpty()) {
    StudentDto item = queue.poll(100, TimeUnit.MILLISECONDS);
    if (item != null) {
        process(item);
    }
}
```

A bounded queue creates natural backpressure: when downstream slows down, the producer blocks and the read rate drops accordingly. Add proper termination, error propagation, timeouts, and queue shutdown for real applications; the snippet above only illustrates the principle.

If processing sequentially in the same thread, calling `process(item)` already creates simple backpressure: the parser only reads the next record after the current one finishes processing. Only introduce concurrency when throughput truly demands it and pending item counts are controlled.

## 10. Bounding Input Size and JSON Structure

Streaming does not mean accepting infinitely large data. The parser still has to read tokens and can encounter huge strings, huge numbers, or deeply nested structures.

Limit:

- Body/file size after decompression.
- Maximum number of elements in a single import if business rules impose a limit.
- Nesting depth.
- String and number lengths.
- Processing time and ingestion rate.
- Batch and queue sizes.
- Number of concurrent import tasks.

Recent Jackson versions support `StreamReadConstraints`:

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

Values in the example are illustrative; choose limits according to the contract and actual Jackson version. Parser constraints do not replace HTTP server request limits, decompression limits, total record limits, or job timeouts.

If files are compressed, pay attention to decompressed size. A small compressed file can expand into massive data. Bound bytes both before and after decompression to prevent unexpected resource consumption.

## 11. Managing Streams and Resources

Read files with try-with-resources:

```java
try (InputStream input = Files.newInputStream(path);
     JsonParser parser = mapper.getFactory().createParser(input)) {
    // Read array and process each element.
}
```

If a method receives an `InputStream` from a caller, clarify who owns the stream and who closes it. When the parser closes the source under default configuration, the caller may be unable to use the stream afterward. If the caller manages the source lifecycle, configure auto-close according to your Jackson version or wrap the stream to control closing.

For HTTP response bodies, read and close the body properly to release the connection. Do not keep parsers or streams open longer than processing requires.

## 12. Handling Mid-Stream Failures and Reruns

When reading large arrays, errors can happen after many elements have already been saved. Choose a policy before implementation:

- **Fail fast:** stop the entire job on the first invalid record.
- **Skip faulty records:** log errors by index/ID and continue if business rules permit.
- **Staging:** write data to a temporary area, publishing only after the entire file is valid.
- **Commit per batch:** each batch is one transaction unit; later errors do not roll back already-committed batches.
- **Checkpointing:** store the last processed position or key so processing can resume, if the source and format permit.

Do not treat a byte offset inside a file as a stable checkpoint if the parser reads streams with buffering, compression, or complex encoding. A checkpoint based on a business key or record index may be easier to manage, provided the source does not mutate between runs.

For safe retries, use an idempotency key or unique key per batch/record. If the job reruns from the beginning, previously processed records must be recognizable to avoid creating duplicates.

## 13. Complete Example: Reading a Large File and Writing in Batches

The following example combines a parser, `ObjectReader`, and bounded batches. The repository is an illustrative application interface; specific transaction handling depends on the storage system.

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public final class LargeArrayImporter {
    private static final int BATCH_SIZE = 500;

    private final ObjectReader itemReader;
    private final StudentRepository repository;

    public LargeArrayImporter(
            ObjectMapper mapper,
            StudentRepository repository) {
        this.itemReader = mapper.readerFor(StudentDto.class);
        this.repository = repository;
    }

    public long importFile(Path path) throws IOException {
        long processed = 0;
        List<StudentDto> batch = new ArrayList<>(BATCH_SIZE);

        try (InputStream input = Files.newInputStream(path);
             JsonParser parser = itemReader.getFactory().createParser(input)) {

            if (parser.nextToken() != JsonToken.START_ARRAY) {
                throw new IOException("Expected a JSON array at root");
            }

            while (true) {
                JsonToken token = parser.nextToken();

                if (token == JsonToken.END_ARRAY) {
                    break;
                }
                if (token == null) {
                    throw new IOException("Unexpected end of JSON array");
                }
                if (token != JsonToken.START_OBJECT) {
                    throw new IOException("Every array item must be an object");
                }

                StudentDto item = itemReader.readValue(parser);
                validate(item);
                batch.add(item);
                processed++;

                if (batch.size() == BATCH_SIZE) {
                    repository.saveBatch(batch);
                    batch.clear();
                }
            }

            if (parser.nextToken() != null) {
                throw new IOException("Unexpected trailing JSON content");
            }

            if (!batch.isEmpty()) {
                repository.saveBatch(batch);
                batch.clear();
            }
        }

        return processed;
    }

    private void validate(StudentDto item) {
        if (item.getId() <= 0) {
            throw new IllegalArgumentException("Student id must be positive");
        }
        if (item.getName() == null || item.getName().isBlank()) {
            throw new IllegalArgumentException("Student name is required");
        }
    }
}
```

In this design:

1. `ObjectReader` is created once and reused.
2. The parser reads from a file stream, avoiding creating a `String` containing the full JSON.
3. Each element is mapped into a `StudentDto`.
4. The DTO is validated before entering the batch.
5. Once 500 elements accumulate, the repository saves the batch and the list is cleared.
6. A final batch smaller than 500 is also saved after the parser finishes the array.
7. The parser verifies no trailing content remains after the array.

`saveBatch()` must process data synchronously or have clear ownership semantics. If the method merely hands a reference to the list to an asynchronous task and returns, `batch.clear()` could wipe data before the consumer uses it. In async cases, pass an immutable copy of the batch or transfer ownership of a new collection to the consumer while using a bounded queue.

## 14. Reading Arrays Page by Page from an API Instead of One Huge Response

If the source API supports pagination, it is usually better to fetch data page by page instead of downloading a massive array in one request. Example:

```text
GET /students?page=0&size=500
GET /students?page=1&size=500
GET /students?page=2&size=500
...
```

Benefits:

- Bounds the size of each response.
- Allows retrying a single page rather than re-downloading everything.
- Makes progress tracking and page/cursor checkpointing easier.
- Allows pacing API calls to match downstream processing capacity.

However, pagination requires a stable sort order. Offset pagination can skip or duplicate records when source data changes between calls. For highly volatile data, cursor/keyset pagination is worth considering. Even when each page is small, process pages in batches and do not accumulate all pages into a master list.

## 15. Measuring and Monitoring Memory

Do not pick batch sizes or concurrency by guesswork. Measure on representative payloads in an environment close to production.

Useful metrics:

| Metric | Meaning |
|---|---|
| Heap used / peak heap | Current heap in use and peak level |
| Allocation rate | Object allocation rate |
| GC frequency and pauses | Garbage collection pressure and latency impact |
| Records/second | Processing throughput |
| Time per batch | Write cost and downstream capacity |
| Queue depth | Number of items waiting for consumer |
| Concurrent imports | Memory load multiplier |
| Decompressed payload size | Actual data volume the parser must read |

Test multiple scenarios: small and large records, flat and deeply nested objects, long strings, varying batch sizes, varying concurrency, and fast/slow downstream. A parse-only benchmark does not reflect real imports if actual work also includes validation, entity mapping, and database writes.

## 16. Common Mistakes

### Using InputStream While Still Reading the Full List

`mapper.readValue(input, new TypeReference<List<T>>() {})` reads from a stream yet still constructs the entire list. `InputStream` avoids a copy of the JSON string, without automatically turning Data Binding into element-by-element processing.

### Using a Parser While Still Retaining Every DTO

Adding every record to `allRecords` still grows heap with total record count. Process immediately or use bounded batches.

### Creating an Unbounded Queue

The producer can outpace the consumer and accumulate objects in the queue. Use a queue with finite capacity and backpressure.

### Failing to Clear the Persistence Context

Hibernate can keep entities in the session even after the DTO list is cleared. For ORM batching, consider periodic `flush()` and `clear()`.

### Using Oversized Batches

Large batches inflate heap and retry costs. Choose batch size based on measurement and transaction limits.

### Calling nextToken in the Wrong Place

After `readValue(parser, Type.class)` reads the current object, do not call `nextToken()` an extra time looking for the closing token. The outer loop advances with a single `nextToken()`.

### Forgetting to Flush the Final Batch

After the array ends, a remaining batch smaller than the configured size must still be saved.

### Closing Streams at the Wrong Layer

The parser can close the source depending on configuration. Clarify whether the caller or the importer owns the stream.

### Failing to Bound Decompressed Data

A small compressed file can expand into a massive payload. Set limits at both the transport layer and the post-decompression layer.

## 17. Workflow for Designing Large Array Reading Pipelines

1. Identify maximum data size, element count, and typical/worst-case record size.
2. Check whether the source supports pagination or cursors; prefer splitting the source if the contract allows.
3. Avoid `readString`, `readAllBytes`, and mapping the entire array into `List<T>` when data is large.
4. Use `JsonParser` to traverse the array and `ObjectReader` to map each object.
5. Validate and process each element immediately whenever possible.
6. If batching is needed, bound element count and account for actual byte sizes.
7. If using an ORM, manage the persistence context with appropriate flush/clear.
8. If processing asynchronously, use bounded queues and backpressure.
9. Bound post-decompression file/body size, nesting depth, string/number lengths, processing time, and concurrency.
10. Define transactions, checkpoints, idempotency, and mid-stream error handling.
11. Measure heap, allocations, GC, queue depth, and throughput on representative data.

## 18. Reading Strategy Selection Table

| Scenario | Approach |
|---|---|
| Small array with clear bounds | Data Binding into `List<T>` |
| Large array, elements have a stable schema | `JsonParser` + `ObjectReader` per element |
| Large array needing grouped database writes | Streaming + bounded batches |
| Large dataset where source API supports cursor/page | Read page/cursor by page and process independently |
| Events with varying payloads by type | Stream each event, type-based binding or Tree Model for small events |
| Downstream slower than parser | Bounded queue and backpressure |
| Using Hibernate/JPA for bulk entities | Batching + `flush()`/`clear()` and deliberate transaction sizing |
| Need all data to sort/aggregate | Intermediate storage/index or partitioning instead of holding all objects in heap |

## 19. Conclusion

Reading a large JSON array into `List<T>` is convenient, yet keeps the entire object graph in the heap. When data can grow large, use `JsonParser` to traverse the array sequentially and `ObjectReader` to map each object. Process immediately or group into bounded batches and release references after successful writes.

Also control the layers downstream of the parser: persistence contexts, queues, batches, concurrency, and temporary data. Enforce limits on decompressed payload size, nesting structure, and processing time. Finally, clearly define error handling and transactions so jobs can stop or rerun safely. Streaming truly bounds memory only when the entire pipeline avoids accumulating data without limit.
