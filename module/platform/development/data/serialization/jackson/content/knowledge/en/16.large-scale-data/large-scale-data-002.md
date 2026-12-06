# Reading Multiple Values with ObjectReader and MappingIterator

When a JSON source contains a large number of records, reading the entire dataset into a `List<T>` can cause memory usage to grow with the number of elements. Jackson provides `ObjectReader` and `MappingIterator<T>` to read one value at a time. This approach is especially useful when a file has a large JSON array or contains multiple consecutive JSON values.

`ObjectReader` holds the target type and chosen deserialization configuration. `MappingIterator` controls sequential reading: each time the next element is retrieved, Jackson deserializes one value into a Java object. The application can finish processing the current element and then move on to the next one, avoiding the need to hold the entire collection in memory.

An important point is that `MappingIterator` only provides incremental reading; it does not by itself guarantee low memory usage if the application still collects all objects into a list or caches every element. The benefit appears when each value is processed and its references are released before reading further.

## 1. Why Are ObjectReader and MappingIterator Needed?

Suppose a `users.json` file contains an array with millions of users:

```json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Binh"},
  {"id": 3, "name": "Chi"}
]
```

If reading the entire array into a list:

```java
List<User> users = mapper.readValue(
    input,
    new TypeReference<List<User>>() {}
);

for (User user : users) {
    process(user);
}
```

Jackson must build the entire `List<User>` and all `User` objects before the loop code runs. Required memory increases with the total number of records and object sizes.

With `MappingIterator`, each user can be read individually:

```java
ObjectReader reader = mapper.readerFor(User.class);

try (MappingIterator<User> users = reader.readValues(input)) {
    while (users.hasNextValue()) {
        User user = users.nextValue();
        process(user);
    }
}
```

The iterator retrieves each object from the source. If `process(user)` finishes and the application does not retain a reference to the user, that object becomes eligible for garbage collection once no longer used.

## 2. Role of ObjectReader

`ObjectReader` is an immutable reader configuration object created from `ObjectMapper`. It can hold:

- The target Java type, such as `User.class` or a generic `JavaType`.
- Specific `DeserializationFeature` settings for the read stream.
- Injectable values, views, or schemas when the application requires them.
- Other read options inherited from the mapper.

Example creating a reader for `User`:

```java
ObjectReader userReader = mapper.readerFor(User.class);
```

The reader can then be reused across multiple data sources of the same type:

```java
try (MappingIterator<User> first = userReader.readValues(firstInput)) {
    while (first.hasNextValue()) {
        process(first.nextValue());
    }
}

try (MappingIterator<User> second = userReader.readValues(secondInput)) {
    while (second.hasNextValue()) {
        process(second.nextValue());
    }
}
```

The reader is immutable, so configuration methods like `with()` or `without()` return a new reader rather than modifying the existing one. You can create a reader once during service initialization and reuse it:

```java
public class UserImportService {
    private final ObjectReader userReader;

    public UserImportService(ObjectMapper mapper) {
        this.userReader = mapper.readerFor(User.class);
    }

    public void importFrom(InputStream input) throws IOException {
        try (MappingIterator<User> users = userReader.readValues(input)) {
            while (users.hasNextValue()) {
                process(users.nextValue());
            }
        }
    }

    private void process(User user) {
        // Save or process a single user
    }
}
```

There is no need to create a new `ObjectMapper` for each file. Use the mapper configured in the application to preserve shared modules, naming strategies, and serializers/deserializers.

## 3. Reading a Large JSON Array with MappingIterator

The most common case is an array at the root, where each element is an object of the same type.

### 3.1. Reading from InputStream

```java
ObjectReader userReader = mapper.readerFor(User.class);

try (InputStream input = Files.newInputStream(Path.of("users.json"));
     MappingIterator<User> users = userReader.readValues(input)) {

    while (users.hasNextValue()) {
        User user = users.nextValue();
        process(user);
    }
}
```

`readValues(input)` creates a parser from the byte source and returns an iterator. With overloads accepting a stream where the reader creates the parser, the iterator manages the parser it created; closing the iterator is essential to release the parser and associated resources. The example also places the stream in `try-with-resources` so the resource lifecycle is explicit.

Jackson reads each object in the array. Each call to `nextValue()` converts the current element into a `User`.

### 3.2. Reading from Reader

If data is already in character form or the application needs to specify a charset before parsing, `Reader` can be used:

```java
ObjectReader userReader = mapper.readerFor(User.class);

try (Reader source = Files.newBufferedReader(
        Path.of("users.json"), StandardCharsets.UTF_8);
     MappingIterator<User> users = userReader.readValues(source)) {

    while (users.hasNextValue()) {
        process(users.nextValue());
    }
}
```

Here `Files.newBufferedReader()` decodes bytes into characters using UTF-8. `ObjectReader` takes the `Reader` and reads JSON from those characters.

### 3.3. Reading from a File or String

`ObjectReader` also has overloads to read from other sources supported by Jackson, such as files or JSON strings. Example with a file:

```java
try (MappingIterator<User> users = userReader.readValues(
        Path.of("users.json").toFile())) {
    while (users.hasNextValue()) {
        process(users.nextValue());
    }
}
```

For data already in a `String`:

```java
String json = "[{\"id\":1,\"name\":\"An\"},{\"id\":2,\"name\":\"Binh\"}]";

try (MappingIterator<User> users = userReader.readValues(json)) {
    while (users.hasNextValue()) {
        process(users.nextValue());
    }
}
```

Note: using `String` is only convenient when data is already in memory. If the goal is processing large files, use `InputStream` or `Reader` instead of loading the entire content into a string first.

## 4. What JSON Forms Can MappingIterator Read?

`readValues()` is designed to read a sequence of values of the same type. The source can represent that sequence as a JSON array or as consecutive root-level JSON values.

### 4.1. An Array Containing Multiple Objects

```json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Binh"}
]
```

With `readerFor(User.class).readValues(...)`, each element of the array is mapped to a `User`.

### 4.2. Multiple Consecutive Root-Level Values

Jackson can also read multiple root-level JSON values from the same source:

```json
{"id": 1, "name": "An"}
{"id": 2, "name": "Binh"}
{"id": 3, "name": "Chi"}
```

This is a sequence of JSON documents, each being an object. With a reader for `User`, the iterator returns each user.

Standard JSON is usually exchanged as a single root value. Concatenating multiple root values in one source is Jackson's sequence-handling capability, though not every JSON system accepts that format. When using this format between systems, agree on framing and how record boundaries are detected.

### 4.3. JSON Lines (NDJSON)

A common format for logs or imports is JSON Lines: each line contains one complete JSON value:

```text
{"id":1,"name":"An"}
{"id":2,"name":"Binh"}
{"id":3,"name":"Chi"}
```

`MappingIterator` can read a sequence of root-level values like the above because newlines act as whitespace between JSON values. However, the iterator does not enforce line-based boundaries and does not provide line-level error isolation.

If the contract requires processing each line independently, such as recording an invalid line number and continuing with the next line, use `BufferedReader.readLine()` and deserialize each line:

```java
ObjectReader userReader = mapper.readerFor(User.class);

try (BufferedReader lines = Files.newBufferedReader(
        Path.of("users.ndjson"), StandardCharsets.UTF_8)) {

    String line;
    long lineNumber = 0;

    while ((line = lines.readLine()) != null) {
        lineNumber++;
        if (line.isBlank()) {
            continue;
        }

        try {
            User user = userReader.readValue(line);
            process(user);
        } catch (JsonProcessingException e) {
            recordInvalidLine(lineNumber, line, e);
        }
    }
}
```

Line-by-line reading creates a small string for each record, yet allows reporting errors and continuing at line boundaries. If you need to parse a continuous JSON sequence and stop on syntax errors, `MappingIterator` is more suitable.

## 5. Distinguishing Sequence Reading from Reading a Single Collection

This is an important distinction when choosing the target type.

If the JSON root is an array containing multiple `User` items, use a reader for `User` with `readValues()`:

```java
MappingIterator<User> users = mapper
    .readerFor(User.class)
    .readValues(input);
```

Each array element is an independent `User` value.

If you want to read the entire JSON array into a single `List<User>` object, use `readValue()` with the collection type:

```java
List<User> users = mapper.readValue(
    input,
    new TypeReference<List<User>>() {}
);
```

Do not use `readerFor(new TypeReference<List<User>>() {}).readValues(input)` as a replacement for the first example. When `readValues()` receives a root array, the iterator treats elements inside the array as sequence values. A target type of `List<User>` in that case means each element of the sequence must be a list, not that the entire root array is a single list.

| Goal | API and target type |
|---|---|
| Read each `User` element in a root array | `readerFor(User.class).readValues(input)` |
| Read a root array into `List<User>` | `readValue(input, new TypeReference<List<User>>() {})` |
| Read multiple consecutive root objects | `readerFor(User.class).readValues(input)` |
| Read NDJSON line by line with line-level error isolation | `readLine()` then `readerFor(User.class).readValue(line)` |

## 6. Reading Generic Types with ObjectReader

`ObjectReader` can be created from a `JavaType` or `TypeReference` when each value in the sequence has a generic type.

### 6.1. Reading Elements with a Generic Type

Suppose each root value is a response:

```json
{"status":"ok","data":{"id":1,"name":"An"}}
{"status":"ok","data":{"id":2,"name":"Binh"}}
```

You can create a reader for `ApiResponse<User>`:

```java
JavaType responseType = mapper.getTypeFactory()
    .constructParametricType(ApiResponse.class, User.class);

ObjectReader responseReader = mapper.readerFor(responseType);

try (MappingIterator<ApiResponse<User>> responses = responseReader.readValues(input)) {
    while (responses.hasNextValue()) {
        ApiResponse<User> response = responses.nextValue();
        process(response.getData());
    }
}
```

### 6.2. Using TypeReference

The generic type can be declared directly:

```java
ObjectReader groupReader = mapper.readerFor(
    new TypeReference<Map<String, List<User>>>() {}
);

try (MappingIterator<Map<String, List<User>>> groups = groupReader.readValues(input)) {
    while (groups.hasNextValue()) {
        Map<String, List<User>> group = groups.nextValue();
        processGroup(group);
    }
}
```

Here each value in the sequence is a map whose values are lists of users. If the JSON root is an array of such maps, the iterator returns each map one by one.

### 6.3. When Is JavaType Needed?

If the element type is determined at runtime, construct a `JavaType` using `TypeFactory`, then create the reader:

```java
JavaType itemType = mapper.getTypeFactory()
    .constructParametricType(ApiResponse.class, payloadClass);

ObjectReader reader = mapper.readerFor(itemType);
```

The reader retains the resolved type and can be reused for sources with the same structure. Use the `TypeFactory` from the mapper performing deserialization to keep the same configuration context.

## 7. Using MappingIterator

`MappingIterator<T>` implements `Iterator<T>` and `Closeable`. Commonly used methods:

| Method | Meaning |
|---|---|
| `hasNextValue()` | Checks whether another JSON value is available to read; can throw `IOException`. |
| `nextValue()` | Deserializes and returns the next value. |
| `hasNext()` | `Iterator` interface version; cannot declare additional checked exceptions. |
| `next()` | Retrieves the next element per the `Iterator` interface. |
| `readAll()` | Reads all remaining values and returns `List<T>`. |
| `readAll(Collection<T>)` | Reads all remaining values and appends them to the provided collection. |
| `close()` | Closes the iterator and the parser if the iterator owns the parser. |
| `getParser()` | Accesses the underlying parser when location or state information is needed. |

In I/O-handling code, `hasNextValue()` and `nextValue()` are usually clearer because they allow `IOException` to propagate:

```java
while (iterator.hasNextValue()) {
    User user = iterator.nextValue();
    process(user);
}
```

If using `hasNext()`/`next()`, I/O errors may be wrapped in a `RuntimeException` per the `Iterator` contract. For large imports, using the checked-exception API typically provides clearer error-handling boundaries.

## 8. Memory Management When Reading Large Data

`MappingIterator` does not pre-build a `List` containing every object. It reads one value, returns the object to the caller, and proceeds when the caller requests the next one. Memory usage typically depends on:

- The size of the single current object.
- Internal buffers of the parser and stream.
- Memory used by the processing logic for each record.
- Objects retained by the application after processing.

If each record is processed independently, memory can remain roughly stable around the largest record size and buffers, rather than growing linearly with the number of records.

### 8.1. Process and Drop References

```java
try (MappingIterator<User> users = userReader.readValues(input)) {
    while (users.hasNextValue()) {
        User current = users.nextValue();
        repository.save(toEntity(current));
        // Do not add current to a long-lived collection
    }
}
```

Once the loop moves to the next record, the `current` variable can be reassigned and the old object becomes eligible for garbage collection if no other references remain.

### 8.2. Avoid readAll() for Large Files

The following reads the entire sequence into a list:

```java
List<User> allUsers = userReader.readValues(input).readAll();
```

`readAll()` is convenient when the record count is small and the application genuinely needs all results in memory. For large files, it negates most streaming benefits because every object is still held in the list.

If batch processing is needed, accumulate a bounded batch manually:

```java
List<User> batch = new ArrayList<>(500);

try (MappingIterator<User> users = userReader.readValues(input)) {
    while (users.hasNextValue()) {
        batch.add(users.nextValue());

        if (batch.size() == 500) {
            repository.saveBatch(batch);
            batch.clear();
        }
    }

    if (!batch.isEmpty()) {
        repository.saveBatch(batch);
    }
}
```

Batching caps the number of retained objects. Note that `saveBatch()` must not hold onto a reference to the list after returning if the code subsequently calls `clear()`.

### 8.3. Handling Backpressure

If each record is forwarded to a slow downstream system, you should not read and queue without limit. Processing sequentially or using a bounded queue keeps reading speed from outrunning consumption capacity too far.

`MappingIterator` is a synchronous API; the caller controls when `nextValue()` is called. This is a natural advantage for backpressure: only request the next record after processing the current record or after space becomes available in the batch/queue.

## 9. Parser and Resource Management

`MappingIterator` can manage a parser created by `ObjectReader` itself from an `InputStream`, `Reader`, `File`, or other source. Always close the iterator with `try-with-resources`:

```java
try (MappingIterator<User> users = userReader.readValues(input)) {
    while (users.hasNextValue()) {
        process(users.nextValue());
    }
}
```

When passing an externally created `JsonParser`:

```java
try (JsonParser parser = mapper.getFactory().createParser(input)) {
     MappingIterator<User> users = userReader.readValues(parser)) {
    while (users.hasNextValue()) {
        process(users.nextValue());
    }
}
```

A parser created by the caller remains the caller's management responsibility. Closing both the iterator and the parser in `try-with-resources` clarifies lifecycles and ensures the parser is closed even when errors occur. `MappingIterator` distinguishes internally managed parsers from caller-supplied parsers; you should not assume closing the iterator always closes every external parser.

If the stream source belongs to a framework or another component, understand the factory's `AUTO_CLOSE_SOURCE` setting and stream ownership. Do not close the source before the iterator finishes reading.

## 10. Error Handling When Reading a Sequence

Errors can happen at several stages:

- Malformed or truncated JSON.
- A field having a type incompatible with the DTO.
- A creator or custom deserializer throwing an exception.
- I/O errors from a file, network, or data source.
- Record processing logic throwing an exception after successful deserialization.

Example:

```java
try (MappingIterator<User> users = userReader.readValues(input)) {
    long index = 0;

    while (users.hasNextValue()) {
        index++;
        User user = users.nextValue();
        process(user);
    }
} catch (JsonProcessingException e) {
    throw new ImportException("Invalid JSON in user import", e);
} catch (IOException e) {
    throw new ImportException("Could not read user import source", e);
}
```

This snippet stops the import when an error is encountered. This is the right policy when the file must be treated as an all-or-nothing unit.

### 10.1. Which Record Failed?

You can use a record counter to add context:

```java
long index = 0;
try (MappingIterator<User> users = userReader.readValues(input)) {
    while (users.hasNextValue()) {
        index++;
        User user = users.nextValue();
        process(user);
    }
} catch (IOException e) {
    throw new ImportException("Failed near record " + (index + 1), e);
}
```

This index indicates the record being requested when the error occurred. For a large JSON array, the parser's byte/character location can assist deeper investigation; you can access the parser via `getParser()` and retrieve the relevant location when needed.

### 10.2. Should Faulty Records Be Skipped to Continue?

Not every deserialization error can be safely recovered from. If JSON is syntactically malformed in the middle of an array, the parser may not know the boundary of the next value. Attempting to skip arbitrarily can cause subsequent data to be misread.

If the business requirement is to process each record independently and continue when a record fails, choose a format with clear boundaries such as JSON Lines. Reading line by line allows catching an error on one line and moving to the next line without guessing parser position inside a large JSON document.

## 11. Combining MappingIterator with Business Processing

An import service typically needs to validate, transform, and save each record. Separate JSON reading from processing logic:

```java
public void importUsers(InputStream input) throws IOException {
    try (MappingIterator<User> iterator = userReader.readValues(input)) {
        while (iterator.hasNextValue()) {
            User user = iterator.nextValue();
            validate(user);
            repository.save(toEntity(user));
        }
    }
}
```

If saving in batches, bound the batch size. If downstream can fail mid-way, clearly define transactional semantics:

- Entire file as one transaction: any record error rolls back everything if the database and scale allow.
- Each batch as one transaction: earlier batches may already be committed when a later batch fails.
- Each record as one transaction: easy to isolate errors, but can incur high overhead.

Jackson is only responsible for parsing and deserializing. Transactions, retries, idempotency, and reporting succeeded/failed record counts belong to application logic.

## 12. When to Use MappingIterator Instead of Other APIs?

| API | How it works | Suitable cases |
|---|---|---|
| `ObjectMapper.readValue(..., List<T>)` | Reads the whole collection into memory | Small data, full list needed |
| `ObjectReader.readValues(...)` | Sequentially reads multiple values into `T` | Large arrays or JSON value sequences |
| Manual `JsonParser` | Reads tokens and decides how to create objects | Very fine-grained structural control or skipping many branches needed |
| Line-by-line NDJSON reading | Each line deserialized independently | Record-level error isolation and continuation needed |

Choose the API at the appropriate level of abstraction:

- If only a small `List<T>` is needed, `readValue()` is easier to read.
- If processing many records of the same type is needed, `MappingIterator<T>` reduces the need to hold the full list.
- If reading very diverse structural parts or skipping most of the data is needed, direct `JsonParser` may be more suitable.
- If per-record error boundaries are needed, JSON Lines and line-by-line reading are usually easier to recover with.

## 13. Common Mistakes

**Using `readerFor(List<User>)` to read each user in a root array.** The target type must be the type of each sequence element, i.e., `User.class`. If you want a single `List<User>`, use `readValue()`.

**Calling `readAll()` on large files.** This method creates a list holding all results, causing memory to grow with record count. Process sequentially or in bounded batches instead.

**Forgetting to close `MappingIterator`.** The iterator manages the parser and may manage the source opened by the reader. Use `try-with-resources`.

**Holding all read objects in a cache or auxiliary list.** Even with an iterator, the application can still consume high memory if it retains every reference. Process and release each record.

**Assuming `MappingIterator` automatically recovers from any error.** Syntax errors can cause the parser to lose the ability to determine the next value's boundary. To isolate errors, use an independent-record format like NDJSON.

**Confusing a JSON array with multiple root-level documents.** Both can be read as a sequence, but framing and inter-system contracts differ. Agree on the input format.

**Creating a new `ObjectMapper` inside a loop.** This is wasteful and can lose configuration. Create an `ObjectReader` once and reuse it.

**Using an external parser without managing it.** When passing a `JsonParser` to `readValues(parser)`, the caller still needs to understand and manage the parser lifecycle.

## 14. Implementation Workflow for Reading Large Data

1. Determine whether the source contains a root array, multiple root values, or JSON Lines.
2. Choose the Java type for each record, such as `User.class` or a generic `JavaType`.
3. Create an `ObjectReader` from the configured mapper.
4. Open the source via `InputStream` or `Reader` so the entire file is not loaded into a string.
5. Call `readValues()` and use `MappingIterator` inside `try-with-resources`.
6. Iterate with `hasNextValue()` and `nextValue()`.
7. Process records immediately or collect bounded batches; avoid `readAll()` if data is large.
8. Define the error policy: fail the whole file or isolate errors per record using a clearly framed format.
9. Manage transactions, retries, and idempotency at the business layer.
10. Measure memory and throughput with data sizes close to production.

## Conclusion

`ObjectReader` holds the target type and deserialization configuration; `MappingIterator<T>` reads multiple JSON values sequentially and returns each object. For a large root array, use `readerFor(T.class).readValues(source)` to process each element without creating a list containing all data. Reuse readers, close iterators properly, process records immediately or in bounded batches, and avoid `readAll()` when the source is large. If per-record error isolation is required, the JSON Lines format with explicit line boundaries is usually easier to manage than a single large JSON document.
