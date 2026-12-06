# Inspecting Multi-Line Data Without Splitting Records Incorrectly

When processing JSON at large scale, a data source may contain thousands or millions of records. Reading the entire file into a `String` and then parsing it into a `List` can cause memory usage to spike. Splitting the file line by line and parsing each line seems simple, but is only correct when the source format explicitly specifies that each line is an independent JSON document.

A JSON object can be formatted across multiple lines. A JSON array can contain multiple objects, each formatted across multiple lines. Using newline characters as record boundaries for all kinds of JSON will slice one record into fragments and cause parsing to fail or data to be processed incorrectly.

The key principle is: **determine the data framing before streaming; record boundaries must come from JSON structure or the transport protocol, never guessed from arbitrary newlines.**

## 1. Record and Physical Line Are Two Different Concepts

A physical line is a segment of text terminated by a newline character. A JSON record is a complete JSON value according to the data contract.

These two concepts coincide only when the format explicitly specifies so, such as JSON Lines.

Example of an object formatted across multiple lines:

~~~json
{
  "id": 101,
  "name": "An",
  "status": "ACTIVE"
}
~~~

This is a single JSON document, even though it occupies multiple physical lines.

Conversely, JSON Lines can contain three records on three lines:

~~~json
{"id":101,"name":"An","status":"ACTIVE"}
{"id":102,"name":"Binh","status":"ACTIVE"}
{"id":103,"name":"Chi","status":"PENDING"}
~~~

In this format, each non-empty line is a complete JSON value. Reading line by line and parsing separately is valid because the protocol defined the boundary that way.

| Format | Can one record span multiple lines? | Can `readLine()` be used as the boundary? |
|---|---:|---:|
| A pretty-printed JSON object | Yes | No |
| A JSON array containing multiple objects | Yes | No |
| JSON Lines / NDJSON | No, per one-JSON-text-per-line contract | Yes |
| Multiple consecutive root JSON values, whitespace-separated | Possibly | No |
| JSON Text Sequences with Record Separator | Yes | Do not use standalone newlines; use RS framing |
| Data split into network chunks | Unrelated to lines | No |

Before writing code, you need to know which type the producer sends. A `.json` or `.jsonl` filename extension is not enough to prove framing without a clear contract.

## 2. Why Must JSON Not Be Split Arbitrarily by Newlines?

JSON allows whitespace between tokens. Whitespace can be spaces, tabs, carriage returns, or line feeds. Thus, a valid object can have line breaks between fields:

~~~json
{
  "customer": {
    "id": 10,
    "name": "An"
  },
  "items": [
    {"code": "A01"},
    {"code": "B02"}
  ]
}
~~~

If you call `readLine()` and parse each line, the application receives fragments such as:

~~~text
{
  "customer": {
    "id": 10,
~~~

This is not a complete JSON document. The parser will throw an error because the object has not ended.

A newline between tokens is merely formatting whitespace. It does not mark the end of a JSON value.

### 2.1. Newlines Inside JSON Strings

JSON strings cannot contain raw newline control characters. When content needs to represent a newline, JSON uses an escape sequence such as the two characters backslash and `n`:

~~~json
{
  "message": "First line\nSecond line"
}
~~~

When parsed, the Java value may contain an actual newline character. However, in the JSON source, the escape sequence stays inside the same JSON string and does not create a record boundary.

A streaming parser understands string state, escaping, and nested structures. Searching for newlines via string operations lacks sufficient information to tell whether a JSON object has finished.

### 2.2. Byte Chunks Are Not Record Boundaries Either

When reading from a socket, HTTP body, or file, a single `InputStream.read()` call can return any partial chunk of data. A chunk can end:

- In the middle of a field name.
- In the middle of a string.
- In the middle of an escape sequence.
- Between digits of a number.
- Inside an object or array.
- Immediately before or after a comma.

Never assume a single `read()` corresponds to a line or a JSON record. `JsonParser` is designed to process byte/character streams and maintain state across reads.

## 3. Choose Framing Before Choosing the Jackson API

There are four common source types:

1. **A single JSON document:** one object or array at the root. Use `ObjectMapper` or `JsonParser` according to structure.
2. **Large JSON array:** one root array containing many records. Use `JsonParser` to read element by element.
3. **JSON Lines / NDJSON:** each line is a complete JSON value. Use `BufferedReader` or a line-bounded reader, parsing line by line.
4. **Multiple root JSON values or delimited sequence:** use `MappingIterator` or a parser matching the specified framing protocol.

Selection diagram:

~~~text
JSON data source
        |
        v
Contract specifies record boundary?
        |
        +-- One JSON array
        |       |
        |       v
        |   JsonParser reads element by element
        |
        +-- One JSON object/document
        |       |
        |       v
        |   readValue/readTree or parser
        |
        +-- One JSON value per line (JSONL)
        |       |
        |       v
        |   Read lines and parse line by line
        |
        +-- Multiple root values / sequence
                |
                v
            MappingIterator or
            delimiter-aware parser
~~~

Do not choose a reading method solely based on whether a file contains many newlines. You must know whether the producer guarantees one JSON value per line.

## 4. Reading a Large JSON Array with JsonParser

This is the appropriate choice when a file has a root array and each element is a record. Elements may be pretty-printed across multiple lines; the parser still identifies boundaries via `START_OBJECT` and `END_OBJECT` tokens.

Example file:

~~~json
[
  {
    "id": 101,
    "name": "An"
  },
  {
    "id": 102,
    "name": "Binh"
  },
  {
    "id": 103,
    "name": "Chi"
  }
]
~~~

Code to read element by element:

~~~java
public void importUsers(
    Path path,
    ObjectMapper mapper,
    Consumer<User> handler
) throws IOException {

    try (JsonParser parser = mapper.getFactory()
            .createParser(path.toFile())) {

        JsonToken first = parser.nextToken();

        if (first != JsonToken.START_ARRAY) {
            throw new IOException("Expected a root JSON array");
        }

        JsonToken token;
        while ((token = parser.nextToken()) != JsonToken.END_ARRAY) {
            if (token == null) {
                throw new IOException("Unexpected end of JSON array");
            }

            User user = mapper.readValue(parser, User.class);
            handler.accept(user);
        }

        if (parser.nextToken() != null) {
            throw new IOException("Unexpected content after root array");
        }
    }
}
~~~

The loop advances the parser to the start token of the next element. `ObjectMapper` reads the entire current element into a `User`. Elements can span multiple lines; the parser does not care which line ends a record.

### 4.1. Why Does This Save Memory?

If you read the whole file into `List<User>`, memory grows with the total number of records. With streaming, the application only needs to hold:

- The parser's internal buffers.
- The current `User` object.
- Data currently needed by the handler.
- Batches or queues intentionally retained by the application.

If the handler processes and drops references, the application does not have to retain the entire list.

Streaming does not automatically guarantee constant memory in all cases. If the handler adds every `User` to another `List`, or an unbounded queue, memory still grows with the number of records.

### 4.2. Checking the Root and Trailing Content

A valid file with a root array should end after `END_ARRAY` and whitespace. If another JSON object follows the array, that is content outside the contract of a single document.

Reading the next token after `END_ARRAY` detects extra data. Depending on version and configuration, you can use `DeserializationFeature.FAIL_ON_TRAILING_TOKENS` when reading through databind; with a manual parser, checking the remaining token explicitly makes intent clear.

### 4.3. Faulty Record in the Middle of an Array

If an element fails to deserialize, you can stop the import and report the error with the parser location. Do not arbitrarily skip a few bytes looking for the next object because the parser might be in the middle of a nested structure.

If business logic needs to continue after a record error, you need a framing mechanism or format that can safely identify record boundaries. A plain JSON array does not provide independent delimiters per object outside the JSON structure itself; recovery after malformed syntax may be unreliable.

## 5. JSON Lines / NDJSON: When Is Line-by-Line Reading Correct?

JSON Lines (often called JSONL or NDJSON) is a convention in which each line contains one complete JSON value. Many logging systems and data pipelines use this format because it is easy to append, stream, grep, and process record by record.

Example:

~~~json
{"eventId":"e-1","type":"CREATED","userId":10}
{"eventId":"e-2","type":"UPDATED","userId":10}
{"eventId":"e-3","type":"DELETED","userId":11}
~~~

In this format:

- Each line contains an independent JSON document.
- One line must not contain a JSON document broken across to the next line.
- Line endings are typically LF; CRLF must also be handled per contract.
- The final line may end at EOF without a trailing newline.
- Blank lines must be specified as either skipped or rejected.
- Each line must be parsed independently.

This is a valid case for using `BufferedReader.readLine()`.

### 5.1. Example of Reading JSON Lines

~~~java
public void importEvents(
    Path path,
    ObjectMapper mapper,
    Consumer<Event> handler
) throws IOException {

    ObjectReader reader = mapper.readerFor(Event.class)
        .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    try (BufferedReader input = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {

        String line;
        long lineNumber = 0;

        while ((line = input.readLine()) != null) {
            lineNumber++;

            if (line.isBlank()) {
                continue; // Only skip blank lines if allowed by contract.
            }

            try {
                Event event = reader.readValue(line);
                handler.accept(event);
            } catch (JsonProcessingException ex) {
                throw new InvalidRecordException(
                    "Invalid JSONL record at line " + lineNumber,
                    ex
                );
            }
        }
    }
}
~~~

Each line is passed to `ObjectReader` as an independent JSON document. `FAIL_ON_TRAILING_TOKENS` catches cases where a line contains extra tokens after the first value, instead of silently reading only the first part.

If blank lines are disallowed, replace `continue` with an error including the line number. Do not unilaterally choose to skip blank lines if the producer did not commit to that behavior.

### 5.2. Why Is FAIL_ON_TRAILING_TOKENS Needed?

Suppose a line contains:

~~~text
{"id":1} {"id":2}
~~~

This is not a single JSON Lines record under the one-JSON-value-per-line convention. If the reader only reads the first root value without checking for trailing tokens, the second record may be silently ignored.

Enabling `FAIL_ON_TRAILING_TOKENS` ensures a line contains only one complete JSON value plus permitted whitespace.

### 5.3. Does readLine() Have a Size Limit?

`BufferedReader.readLine()` creates a `String` for the entire line. If an untrusted file has an enormous line, this method can allocate a huge amount of memory before the parser is even invoked.

With externally controlled data, bound record size. You can:

- Limit total upload/request size at the HTTP or storage layer.
- Use a line reader with a character-count limit.
- Reject records exceeding the limit and record the position.
- Choose JSON array streaming if record framing fits better.

Do not just check `line.length()` after `readLine()` and assume memory is protected, because the large `String` has already been allocated before the check.

## 6. JSONL Is Not Pretty-Printed JSON

A multi-line object:

~~~json
{
  "eventId": "e-1",
  "type": "CREATED"
}
~~~

is not a valid JSONL record under the one-JSON-text-per-line convention. The first line only has the opening brace of the object, and the following lines are the rest of the same document.

If the producer wants to create JSONL, serialize each object onto one compact line:

~~~java
ObjectWriter compactWriter = mapper.writer();

try (BufferedWriter output = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {

    for (Event event : events) {
        output.write(compactWriter.writeValueAsString(event));
        output.newLine();
    }
}
~~~

Do not enable `INDENT_OUTPUT` for a JSONL writer. Pretty-printing introduces line breaks inside objects and breaks the one-record-per-line rule.

If each record needs multiple lines for readability, choose a different framing such as a JSON array or JSON Text Sequences instead of calling that data JSONL.

## 7. Multiple Consecutive Root JSON Values

Some sources contain multiple root-level JSON values, each separated by whitespace:

~~~text
{"id":1,"name":"An"}
{"id":2,"name":"Binh"}
{"id":3,"name":"Chi"}
~~~

In this example, each value happens to occupy one line. However, boundaries are defined by JSON syntax and whitespace between root values, not by physical lines. A root object could be pretty-printed across multiple lines.

Jackson can read a sequence of root values using `ObjectReader.readValues()` and `MappingIterator`.

~~~java
public void importRootValues(
    InputStream input,
    ObjectMapper mapper,
    Consumer<User> handler
) throws IOException {

    ObjectReader reader = mapper.readerFor(User.class);

    try (MappingIterator<User> values = reader.readValues(input)) {
        while (values.hasNextValue()) {
            handler.accept(values.nextValue());
        }
    }
}
~~~

This approach fits when the source is truly a sequence of root JSON values and Jackson can determine boundaries via the parser. `MappingIterator` manages reading each value without creating a `List<User>`.

Clearly define ownership of `InputStream` and `MappingIterator`. When the iterator creates a parser from `InputStream` and is closed, the parser/source may be closed according to `ObjectReader`'s contract. If the caller needs to keep the source open, use a caller-created parser, disable `AUTO_CLOSE_SOURCE` before creating the iterator, and close the parser under a single ownership.

Do not use consecutive root-value reading in place of a JSON array if the contract defines a root array. These two framings differ and must be agreed upon by producer and consumer.

## 8. JSON Text Sequences and Record Separator

Another format is JSON Text Sequences per RFC 7464. Each JSON text is preceded by the Record Separator character (RS, byte `0x1E`), and usually ends with a line feed.

Visualization:

~~~text
RS {"id":1,"name":"An"} LF
RS {
     "id":2,
     "name":"Binh"
   } LF
RS {"id":3,"name":"Chi"} LF
~~~

The key point is that RS is the record delimiter. JSON texts can contain newlines for pretty-printing; newlines are not the primary delimiter.

This framing is useful when streams may contain multi-line JSON texts and the consumer needs clear record start markers. RS is a control character not allowed unescaped inside a valid JSON string; if that character needs to be represented, JSON must escape it.

Jackson Core parsers do not automatically turn every sequence protocol into a JSONL-like record API. The application must handle RS framing according to the specification, then feed each complete JSON text into the parser. When implementing, test cases where RS is split across byte chunks, the last record is truncated, the trailing LF is missing, and garbage data appears between records.

Do not alter the producer's delimiter or split on newlines if the protocol selected RS.

## 9. Do Not Count Braces to Split Records

A common hand-rolled solution is counting `{` and `}` to detect when an object ends. This is very error-prone.

Example:

~~~json
{
  "message": "Text contains { and } characters",
  "nested": {
    "id": 10
  }
}
~~~

Curly braces inside a string do not open or close an object. A naive counter will misinterpret them if it does not track string and escape states.

You would also have to handle:

- Braces inside strings.
- Escape sequences before quote marks.
- Nested objects.
- Nested arrays.
- Scalar root values.
- Whitespace between tokens.
- Unicode and byte encodings.
- Malformed or truncated JSON.

`JsonParser` already handles token recognition and syntax state. Use the parser instead of writing a character-based JSON splitter.

## 10. Reading by Byte Chunks Does Not Lose JSON Boundaries

With network streams, a single read may return only part of the data. Never parse each chunk as an independent JSON document.

For instance, one JSON record can be split as follows:

~~~text
Chunk 1: {"eventId":"e-
Chunk 2: 100","status":"PRO
Chunk 3: CESSED"}
~~~

Three chunks are not three records. The parser needs to receive data continuously and maintain state across reads.

If building buffers yourself for sockets or asynchronous channels, assemble bytes according to the protocol framing before parsing. For JSON arrays or root-value sequences, using a parser directly over an `InputStream` is usually simpler. For JSONL, accumulate until the line terminator while still enforcing a line size limit.

## 11. Handling Record Errors Without Losing Synchronization

Error policy depends on framing:

| Framing | Can the next record be located after an error? | Common strategy |
|---|---|---|
| JSON array | Difficult if an element's syntax breaks structure | Stop the document or quarantine the entire file |
| JSON Lines | Can move to the next line after a parse error on one line | Record line number, quarantine the faulty line, and continue if contract allows |
| Consecutive root values | Not always safe after a syntax error | Stop sequence unless framing allows resynchronization |
| JSON Text Sequences | Next RS can provide a sync point | Discard faulty record up to next RS per spec |
| Unframed network chunks | No clear record boundary | Cannot safely self-recover |

JSONL has the advantage that each line is independent. If one line has invalid syntax, the consumer can record that line and try the next line because line endings are contract boundaries.

However, distinguish record errors from source errors: truncated files, broken encodings, or I/O exceptions can make the remainder untrustworthy. Do not continue unconditionally.

### 11.1. Quarantining Faulty Records

In an import pipeline, you can save faulty records to a quarantine area with metadata:

- Source file name or partition.
- Line number or record index.
- Reason parse/validation failed.
- Raw line if storing it is permitted.
- Ingestion timestamp.
- Schema or producer version if available.

Raw payloads can contain personal data or secrets. Restrict access permissions and retention duration; do not log entire sensitive payloads to application logs.

### 11.2. Distinguishing Parse Errors from Validation Errors

A JSON line may parse into an `Event` yet fail business validation, such as a negative quantity. With JSONL, you can record that record's validation error and continue to the next line if the import contract permits.

If the JSON has invalid syntax, Jackson cannot construct the DTO. The two error kinds should have distinct error codes and reports so the producer knows whether to fix syntax or data.

## 12. Controlling Line Length, Record Count, and Total Size

Streaming does not mean unbounded resources. A JSONL file can contain a line gigabytes long; a JSON array can have hundreds of millions of elements.

Set limits on:

- Total file or HTTP body size.
- Maximum size of a single record.
- Number of records in an import.
- Nesting depth and string/number lengths.
- Processing time per record and for the entire job.
- Database write batch size.
- Number of failed records allowed before stopping.

With Jackson 2 versions that support it, `StreamReadConstraints` can limit depth and sizes of certain tokens. However, token limits do not replace total request limits or protocol record limits.

Example of configuring parser limits:

~~~java
StreamReadConstraints constraints =
    StreamReadConstraints.builder()
        .maxNestingDepth(100)
        .maxStringLength(1_000_000)
        .maxNumberLength(1_000)
        .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

The numbers above are examples only. Choose limits based on real data and the Jackson version managed in your project.

## 13. Reading JSONL with a Line Size Limit

If the source is untrusted, `BufferedReader.readLine()` can allocate very large `String` objects. You can use a line-reading helper that bounds character count. The following example accepts a `BufferedReader` to use `mark`/`reset` when handling CRLF:

~~~java
static String readBoundedLine(
    BufferedReader reader,
    int maxChars
) throws IOException {

    StringBuilder line = new StringBuilder();
    boolean readAny = false;

    while (true) {
        int value = reader.read();

        if (value == -1) {
            return readAny ? line.toString() : null;
        }

        readAny = true;

        if (value == '\n') {
            return line.toString();
        }

        if (value == '\r') {
            reader.mark(1);
            int next = reader.read();

            if (next != '\n' && next != -1) {
                reader.reset();
            }

            return line.toString();
        }

        if (line.length() >= maxChars) {
            throw new IOException("JSONL record exceeds the size limit");
        }

        line.append((char) value);
    }
}
~~~

The function returns `null` when EOF is reached with no remaining characters. A final line without a newline is still returned normally. CRLF is treated as a single line terminator.

When using this function, check that `maxChars` is greater than 0 and choose a suitable limit. This limit is in Java `char` count, not UTF-8 byte count. If the contract limits by bytes, count bytes at the byte-reading layer or bound source size before decoding.

It can be used in an importer:

~~~java
try (BufferedReader input = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {

    String line;
    long lineNumber = 0;

    while ((line = readBoundedLine(input, 1_000_000)) != null) {
        lineNumber++;

        if (line.isBlank()) {
            continue;
        }

        Event event = reader.readValue(line);
        handler.accept(event);
    }
}
~~~

If a line exceeds the limit, the function throws `IOException`. For an import file, you should typically stop or transition the file to an error state rather than trying to read the remainder of the line as a new record.

## 14. Designing Writers to Match Framing

The producer must write the exact format the consumer expects.

### 14.1. Writing a JSON Array

~~~java
try (JsonGenerator generator = mapper.getFactory()
        .createGenerator(output)) {

    generator.writeStartArray();

    for (User user : users) {
        mapper.writeValue(generator, user);
    }

    generator.writeEndArray();
}
~~~

Each `User` is an element of the same root array. The consumer reads with `JsonParser` and does not need to rely on physical lines.

If the output stream is owned by the caller and must stay open, disable `AUTO_CLOSE_TARGET` on the generator before closing it; the caller will close the stream later.

### 14.2. Writing JSON Lines

~~~java
ObjectWriter writer = mapper.writer();

try (BufferedWriter output = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {

    for (Event event : events) {
        output.write(writer.writeValueAsString(event));
        output.newLine();
    }
}
~~~

Do not enable pretty printing for each event. Every JSON value must stay on a single line per the contract.

### 14.3. Do Not Mix Two Formats

Do not write part of a file as a JSON array and then append independent JSON objects at the end. Nor write JSONL while occasionally serializing a multi-line pretty-printed object.

Consumers can only split records properly if the producer adheres to a single declared framing.

## 15. Testing Record Boundaries

Tests should prove the parser handles each framing type correctly and does not split records improperly by line.

### 15.1. A Pretty-Printed JSON Array Is Still One Document

~~~java
@Test
void readsMultilineObjectsInsideJsonArray() throws Exception {
    String json = """
        [
          {
            "id": 1,
            "name": "An"
          },
          {
            "id": 2,
            "name": "Binh"
          }
        ]
        """;

    List<User> users = mapper.readValue(
        json,
        new TypeReference<List<User>>() {}
    );

    assertEquals(2, users.size());
    assertEquals("Binh", users.get(1).name());
}
~~~

This test guards against using newlines to split objects inside an array.

### 15.2. JSON Lines Parses Line by Line

~~~java
@Test
void readsOneJsonValuePerLine() throws Exception {
    String input = """
        {"id":1,"name":"An"}
        {"id":2,"name":"Binh"}
        """;

    List<User> users = new ArrayList<>();

    try (BufferedReader reader = new BufferedReader(
            new StringReader(input))) {

        String line;
        while ((line = reader.readLine()) != null) {
            if (!line.isBlank()) {
                users.add(mapper.readerFor(User.class)
                    .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
                    .readValue(line));
            }
        }
    }

    assertEquals(2, users.size());
}
~~~

### 15.3. A Line with Extra Root Values Must Be Rejected

~~~java
@Test
void rejectsTwoJsonValuesOnOneJsonlLine() {
    ObjectReader reader = mapper.readerFor(User.class)
        .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    assertThrows(JsonProcessingException.class, () ->
        reader.readValue("{\"id\":1} {\"id\":2}")
    );
}
~~~

### 15.4. A Final Line Without a Newline Is Still Read

Test with a `StringReader` or file fixture lacking a trailing newline to ensure the last record is not dropped.

### 15.5. Testing Errors and Limits

Additional cases to include:

- CRLF and LF.
- Blank lines per policy.
- JSON strings with escaped newline sequences.
- A pretty-printed multi-line record inside an array.
- JSONL with one syntactically invalid line.
- Line exceeding the size limit.
- File truncated mid-record.
- Array ending with a missing bracket.
- Extra content after the root document.
- Handler throwing an exception while parser/stream still closes properly.

## 16. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Parsing pretty-printed JSON line by line | Confusing newlines with record boundaries | Use `JsonParser` according to JSON structure |
| Splitting objects by braces via `String.split` | Failing to handle strings, escaping, and nesting | Use parser tokens |
| Treating one `InputStream.read()` as a record | Network chunks have no framing | Use a parser or delimiter protocol |
| JSONL containing multi-line objects | Producer violates one-value-per-line | Write compact JSONL or change framing |
| Missing the last record | Assuming files always end with a newline | Process the final line at EOF |
| Skipping a second JSON value on the same line | Not checking trailing tokens | Enable `FAIL_ON_TRAILING_TOKENS` |
| One huge line spikes RAM | `readLine()` has no size limit | Bounded line reader and upload limits |
| Continuing after a JSON array error by scanning for `}` | No safe synchronization point | Stop the document or use separate framing |
| Pretty-printing JSONL | Newlines inside records break framing | Disable `INDENT_OUTPUT` |
| Mixing multiple formats in one file | Consumer cannot determine framing | Choose and publish one format |

## 17. Workflow for Choosing and Processing Multi-Line Data

1. Determine whether the producer is sending a JSON document, JSON array, JSONL, or a delimited sequence.
2. Identify record boundaries by the contract, not by how the file looks in an editor.
3. If it is a JSON array, use `JsonParser` to read element by element.
4. If it is JSONL, read line by line with a size limit and parse each line.
5. If it is multiple root values, use `ObjectReader`/`MappingIterator` or a parser matching the published framing.
6. If using Record Separator, handle RS per the spec before parsing each JSON text.
7. Check trailing content, EOF, and truncated records.
8. Define handling for blank lines, malformed records, retries, and quarantine.
9. Set limits on file, record, token, count, and processing time.
10. Write tests proving multi-line records are not split erroneously and single-line records are not merged with the next record.

## 18. Principles to Keep

- Newlines are record boundaries only when the format guarantees it, such as JSON Lines.
- JSON objects and arrays can span multiple lines; use token structure to recognize endpoints.
- Network read chunks are not records.
- Do not split JSON manually by counting braces or calling `String.split()`.
- Use `JsonParser` for large JSON arrays and `MappingIterator` for appropriate root-value sequences.
- For JSONL, parse each complete line and check trailing tokens.
- Bound line size before allocating large `String` objects.
- Clearly specify blank lines, CRLF, final lines without newlines, and record errors.
- Producers and consumers must agree on the same framing.
- Test pretty-printed JSON, JSONL, faulty records, and truncated data.

To process multi-line data safely, you must first determine whether records are separated by JSON structure or by transport convention. `JsonParser` understands object/array structure and can read element by element even when each record spans multiple lines. `BufferedReader.readLine()` is only appropriate when the producer guarantees JSON Lines, with one complete JSON value per line. Keeping this boundary clear enables streaming pipelines to save memory without corrupting records or silently dropping data.
