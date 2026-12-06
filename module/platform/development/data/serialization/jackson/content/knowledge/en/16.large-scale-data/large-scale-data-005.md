# Designing Record Boundaries When Exchanging JSON Lines

JSON is typically exchanged as a complete document: a root object or an array containing multiple objects. However, for logs, event streams, batch exports, and continuous messages, wrapping all records inside a single JSON array can be inconvenient. **JSON Lines** solves this problem by placing each JSON value on its own line. The newline character becomes the boundary between records.

In the Jackson ecosystem, serializing each object to compact JSON and appending a newline is straightforward. What requires careful design is framing: determining precisely where a record begins and ends, handling a final line without a newline, not confusing newlines inside string content with delimiters, detecting truncated records or lines with multiple JSON values, and recovering from errors without misaligning subsequent records.

This article focuses on record boundaries when exchanging JSON Lines (commonly called NDJSON), how to read/write with Jackson, how to handle large streams and files, and operational rules to prevent records from being merged erroneously or lost.

## 1. What Is JSON Lines?

JSON Lines is a text format in which each line contains an independent JSON value. Each record is separated by a newline.

Example `events.jsonl` file:

```jsonl
{"id":"evt-1","type":"user.created","userId":42}
{"id":"evt-2","type":"invoice.paid","invoiceId":"INV-900","amount":125000.50}
{"id":"evt-3","type":"user.disabled","userId":42}
```

Each line can be parsed independently using Jackson. There is no need for commas between records and no need for an array wrapping the entire content.

Common names:

- **JSON Lines**: format name, with the common file extension `.jsonl`.
- **NDJSON (Newline Delimited JSON)**: another name commonly used for the same framing style.
- **JSONL**: another common abbreviation.

In practice, systems may have their own conventions for schema, encoding, blank lines, and faulty records. Therefore, beyond saying "the file is JSON Lines," the exchange contract still needs to specify concrete rules.

## 2. Record Boundaries Are Defined by Newlines

The core rule of JSON Lines is that each record must fit on a single physical line. The LF character (line feed, byte `0x0A`) is the standard delimiter; CRLF (`0x0D 0x0A`) is also commonly accepted when files are created on Windows.

```text
{"id":1,"name":"An"}\n
{"id":2,"name":"Binh"}\n
{"id":3,"name":"Chi"}\n
```

When reading, the application splits the input on the delimiter and parses each segment as a separate JSON document.

This boundary differs from commas or brackets in a JSON array. In JSON Lines, the newline belongs to the stream's record framing, whereas brackets and commas inside each line belong to that record's JSON syntax.

### 2.1. Each Line Is a Complete JSON Value

A record can be an object:

```json
{"id":1,"status":"ok"}
```

Under JSON syntax, a JSON value can also be an array, string, number, boolean, or null. JSON Lines does not mandate that every line be an object. However, event/log applications usually specify that each record is an object so the field schema is clear.

For example, all of the lines below are valid JSON values:

```jsonl
{"id":1}
["a","b"]
42
"ready"
true
null
```

If the application only accepts objects, check the root shape or deserialize into a DTO; do not confuse the format's flexibility with the application's data contract.

### 2.2. No Commas Between Lines

This is valid JSON Lines:

```jsonl
{"id":1}
{"id":2}
```

This is not valid JSON Lines under one-record-per-line framing:

```text
{"id":1},
{"id":2}
```

The trailing comma on the first line is a stray token after the JSON value. A strict reader should reject this record.

### 2.3. Do Not Wrap the Entire File in an Array

A standard JSON array:

```json
[
  {"id":1},
  {"id":2}
]
```

is a single JSON document. JSON Lines:

```jsonl
{"id":1}
{"id":2}
```

is two JSON documents combined into one stream using a newline delimiter.

This difference affects how files are read, appended to, and recovered on error. With an array, the parser must process the shared array structure; with JSON Lines, lines can be read and processed independently.

## 3. Key Framing Rules

When designing producers and consumers, agree on the following points:

| Rule | Meaning |
|---|---|
| Encoding | Use UTF-8; avoid BOM at the start of the file |
| Record | Each non-empty line contains exactly one JSON value |
| Delimiter | Use LF; CRLF may be accepted per contract |
| Compact JSON | Do not pretty-print a single record across multiple lines |
| Last line | Should end with a newline; readers may still process the final record at EOF if a newline is absent |
| Blank lines | Not a JSON value; clearly specify whether to skip or reject |
| Faulty records | Specify whether to stop the whole stream, skip with logging, or move to quarantine |
| Size | Enforce line/record size limits and appropriate parser limits |

JSON Lines generally requires UTF-8 without a BOM. For interoperable systems, emit UTF-8 without BOM, one JSON value per line, and a newline after each record.

### 3.1. Why Is Newline Safe as a Delimiter?

Inside a JSON string, a raw control newline character is not allowed. It must be escaped as the two text characters `\n`:

```json
{"message":"Line one\nLine two"}
```

The bytes of the JSON string above contain a backslash and the letter `n`, not an LF byte acting as a delimiter between two records. Therefore, when a producer generates valid JSON following escaping rules, physical newlines can be used as record boundaries.

If a producer constructs JSON by manual string concatenation and inserts raw newlines inside strings, the record is no longer valid JSON. Do not try to handle this by guessing whether a newline belongs to content or is a delimiter; fix the producer so the serializer escapes properly.

### 3.2. Pretty Printing Breaks One-Record-Per-Line Framing

A pretty printer can emit an object across multiple lines:

```json
{
  "id": 1,
  "name": "An"
}
```

If this output is written verbatim to JSON Lines, the consumer will see four lines instead of one record. The first line `{` is not a complete JSON value, and subsequent lines cannot be parsed independently either.

Therefore, a JSON Lines writer must use compact output. Do not enable `SerializationFeature.INDENT_OUTPUT` on a mapper/writer generating JSONL records.

## 4. How Does JSON Lines Differ from a JSON Array and Consecutive JSON Values?

| Criterion | JSON array | JSON Lines | Consecutive JSON values |
|---|---|---|---|
| Structure | One JSON document with an array root | Each line is a JSON document | Multiple root values in one stream |
| Record boundary | Commas and array structure | Newline | Whitespace/token ending a value |
| Appending records | Requires modifying the array or a dedicated mechanism | Append a line at the end | Can append values per parser convention |
| Error recovery | A syntax error can affect the rest of the array | Can skip/quarantine the faulty line and continue | Hard to determine recovery boundaries after an error |
| Record-by-record processing | May require array parsing or element streaming | Read each line independently | Use sequence parser/iterator |
| Pretty print | Naturally supported | Unsuitable if a record spans multiple lines | Can cause ambiguity without explicit framing |

Jackson has an API for reading multiple root values via `ObjectReader.readValues(...)` and `MappingIterator`. This API is useful for streams of multiple JSON values separated by whitespace. However, it is not equivalent to strictly enforcing "one record per line": the parser can treat newlines merely as whitespace and not use them as boundaries to recover from errors or enforce line-based policies.

If the contract is JSON Lines, the reader should preserve line boundaries by reading line by line or using an equivalent framing layer.

## 5. Writing JSON Lines with Jackson

A simple and easy-to-control approach is:

1. Use Jackson to serialize an object into compact JSON.
2. Write that JSON string to a UTF-8 writer.
3. Write an LF character.
4. Repeat for the next record.

Example:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectWriter;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class JsonLinesWriter {
    public static <T> void write(
            Path path,
            Iterable<T> records,
            ObjectMapper mapper
    ) throws IOException {
        ObjectWriter writer = mapper.writer();

        try (BufferedWriter output = Files.newBufferedWriter(
                path,
                StandardCharsets.UTF_8
        )) {
            for (T record : records) {
                String json = writer.writeValueAsString(record);

                output.write(json);
                output.write('\n');
            }
        }
    }
}
```

Each call to `writeValueAsString()` creates an independent JSON document. Then the writer appends LF as the delimiter. Using `output.write('\n')` keeps the file format consistent; `BufferedWriter.newLine()` uses the platform's line separator, which can be CRLF on Windows.

### 5.1. Do Not Build JSON Manually with String Concatenation

Avoid writing:

```java
output.write("{\"id\":" + record.getId() + ",\"name\":\"" + record.getName() + "\"}");
```

Manual string concatenation easily breaks when data contains quotes, backslashes, control characters, Unicode, or null values. Jackson already handles escaping and type representation rules; the application only needs to add the delimiter between documents.

### 5.2. Ensure the Writer Does Not Pretty-Print

You can explicitly create a non-indented writer:

```java
ObjectWriter jsonLineWriter = mapper.writer()
        .without(SerializationFeature.INDENT_OUTPUT);
```

If the mapper has a pretty printer configured elsewhere, check the actual writer used to write JSON Lines. Every serialization must produce a single physical line.

### 5.3. Writing to a File in Append Mode

When appending records to an existing file:

```java
try (BufferedWriter output = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.APPEND
)) {
    String line = writer.writeValueAsString(record);
    output.write(line);
    output.write('\n');
}
```

If the existing file does not end with a newline, the new record can be concatenated onto the end of the previous record and break framing. Before appending to a file created by another system, ensure the file ends at a valid boundary. You can inspect the last byte of the file or design the writer to own the file from the beginning so it always writes a newline after every record.

### 5.4. Handling Flush and Durability

Flushing after every record is not always necessary. Constant flushing can significantly reduce throughput. For batch/file writers, it is usually better to buffer multiple records and flush per batch or per application policy.

If high durability is required, define clearly when data must be pushed to the operating system and storage device. `flush()` pushes data through writer/stream buffers, but does not mean data has been durably synced to disk. For critical files, consider `FileChannel.force(...)` or an appropriate transactional mechanism.

## 6. Reading JSON Lines Line by Line

For moderate files or streams, `BufferedReader.readLine()` is an intuitive way to preserve record boundaries:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class JsonLinesReader {
    public static <T> void read(
            Path path,
            Class<T> type,
            ObjectMapper mapper
    ) throws IOException {
        ObjectReader reader = mapper.readerFor(type)
                .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

        try (BufferedReader input = Files.newBufferedReader(
                path,
                StandardCharsets.UTF_8
        )) {
            String line;
            long lineNumber = 0;

            while ((line = input.readLine()) != null) {
                lineNumber++;

                if (line.isBlank()) {
                    continue; // Or reject, per contract
                }

                try {
                    T record = reader.readValue(line);
                    process(record);
                } catch (IOException ex) {
                    throw new IOException(
                            "Invalid JSON Lines record at line " + lineNumber,
                            ex
                    );
                }
            }
        }
    }

    private static <T> void process(T record) {
        // Process record
    }
}
```

In this example:

- `readLine()` splits records by line terminator and strips the delimiter.
- `ObjectReader` reuses configuration and target type.
- `FAIL_ON_TRAILING_TOKENS` requires only one JSON value on the line; trailing data after the value is rejected.
- `lineNumber` helps pinpoint a faulty record.
- `try-with-resources` closes the reader opened by the method.

If the contract requires each line to be an object, validate the root object or read into a DTO. If lines can be different kinds of JSON values, read into `JsonNode` and inspect the root shape.

### 6.1. Why Is FAIL_ON_TRAILING_TOKENS Needed?

Suppose a line contains:

```text
{"id":1} {"id":2}
```

This line contains two JSON values. If you only read one value without checking the remainder, the second record may be silently ignored. Enabling `DeserializationFeature.FAIL_ON_TRAILING_TOKENS` makes the reader reject extra data after the root value.

Similarly, a line with a trailing comma or garbage characters at the end must also be rejected instead of being treated as a valid record.

### 6.2. Blank Lines and Whitespace-Only Lines

Blank lines are not JSON values. Systems must agree on a policy:

- Skip blank lines to tolerate files with unintended blank lines.
- Reject blank lines to ensure the producer strictly adheres to the format.
- Count and record a metric for blank lines to monitor data quality.

If skipping, distinguish blank lines from the JSON literal `null`. A line containing `null` is a valid JSON value, even though a non-nullable DTO might not accept it.

### 6.3. Final Line Without a Newline

A file may end right after `}` without a trailing LF. `BufferedReader.readLine()` still returns the content of that final line before returning `null` on the next read. Readers should parse the final record at EOF instead of dropping it just because the final delimiter is absent.

Producers should write a newline after every record to make appending easy and reduce accidental concatenation, while consumers can accept a valid final line without a newline if the contract permits.

## 7. Reading Each Record as JsonNode

When the record schema is not fixed, use `JsonNode` as the target type:

```java
ObjectReader nodeReader = mapper.readerFor(JsonNode.class)
        .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

try (BufferedReader input = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = input.readLine()) != null) {
        if (line.isBlank()) {
            continue;
        }

        JsonNode record = nodeReader.readValue(line);

        if (!record.isObject()) {
            throw new IllegalArgumentException("Each record must be an object");
        }

        String type = record.path("type").asText(null);
        processByType(type, record);
    }
}
```

The tree model is useful when lines share an envelope while the payload may vary. Each record is parsed independently, so you can check the discriminator, convert a branch to a DTO, and keep extension fields as nodes.

Do not read the entire file into an `ArrayNode`; doing so negates the memory benefits of JSON Lines.

## 8. Handling Faulty Records and Boundary-Based Recovery

A major benefit of JSON Lines is that errors can be isolated line by line. If the 20th record has invalid syntax, the consumer can still continue from the 21st record because the delimiter has already defined the start position of the next record.

However, safe recovery is only possible while framing remains intact. If a record contains raw newlines inside a JSON string or the producer wrote a multi-line JSON object, the consumer cannot reliably tell whether subsequent lines belong to the broken record or a new record.

### 8.1. Three Common Error-Handling Policies

| Policy | Behavior | When suitable |
|---|---|---|
| Fail-fast | Stop the entire file/stream at the first invalid record | Transactionally integral imports where no records may be dropped |
| Skip and continue | Record the error, skip the faulty line, continue to the next line | Log/event analytics where records are independent |
| Quarantine/dead-letter | Route the faulty record and metadata to a separate location for investigation | Pipelines that must continue without losing faulty data |

Example of skip and continue:

```java
while ((line = input.readLine()) != null) {
    lineNumber++;

    if (line.isBlank()) {
        continue;
    }

    try {
        Event event = reader.readValue(line);
        process(event);
    } catch (JsonProcessingException ex) {
        logInvalidRecord(lineNumber, ex);
        writeToDeadLetter(lineNumber, line, ex);
    }
}
```

In production, distinguish I/O errors from JSON errors. If the stream breaks mid-way, continuing to read may no longer be safe. Typically you should only skip parse/mapping errors for a line when the reader can still determine the boundary of the next line.

### 8.2. Do Not Log Sensitive Payloads

Logging the line number, exception type, parser location, and correlation ID is usually sufficient for investigation. Avoid logging the entire JSON if records contain tokens, passwords, personal data, or payment information.

If storing raw records in dead-letter storage is necessary, apply appropriate access controls, retention limits, encryption, and masking. Application logs must not become a leak vector for sensitive payloads.

### 8.3. Do Not Concatenate Subsequent Lines to Fix Broken JSON

A dangerous workaround when parsing a line fails is appending the next line until brackets balance. This breaks the JSON Lines contract and can merge two independent records into a bogus document. If a producer needs to send multi-line pretty JSON, use a different framing format such as a JSON array or a length-prefixed protocol.

## 9. Distinguishing Record Errors from Transport Errors

JSON Lines often runs over files, streaming HTTP responses, pipes, or message transports. You must distinguish record delimiters from transport boundaries.

### 9.1. TCP Chunks Are Not Record Boundaries

TCP is a byte stream. A single `read()` call can return:

- Part of a record.
- Exactly one record.
- Multiple records at once.
- The end of one record and the start of the next record.

Never assume each packet or socket read corresponds to one JSON line. Buffer bytes until LF is encountered, then parse the record. Remaining bytes are kept for the next read.

### 9.2. HTTP Chunks Are Not JSONL Records Either

HTTP transfer chunking is merely a transport mechanism. One HTTP chunk may contain multiple lines or a partial line. The client must reassemble the byte stream and apply newline framing at the application layer.

### 9.3. Message Brokers May Already Provide Their Own Boundaries

If each broker message contains exactly one JSON object, the message boundary is already the framing. There is no need to add JSON Lines inside a message unless a message intentionally carries a multi-record batch.

If a broker message carries a JSON Lines batch, the consumer must still split each line after receiving the payload.

## 10. UTF-8, CRLF, and BOM

Encoding and line endings directly affect how records are split.

### 10.1. Use UTF-8

JSON Lines should use UTF-8. For files:

```java
BufferedReader input = Files.newBufferedReader(
        path,
        StandardCharsets.UTF_8
);
```

When writing:

```java
BufferedWriter output = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8
);
```

Do not rely on the operating system's default charset, because the same file could be read differently across machines.

### 10.2. LF and CRLF

LF is byte `0x0A`; CRLF is the two bytes `0x0D 0x0A`. `BufferedReader.readLine()` handles common line endings and returns content without the delimiter.

If writing a custom byte framer, split on LF and strip a single CR byte immediately preceding LF if CRLF is accepted. Do not strip every CR character in the middle of a record; they may be invalid data or part of escaped content depending on representation.

### 10.3. BOM at the Beginning of a File

The UTF-8 BOM is the byte sequence `EF BB BF`. JSON Lines recommends no BOM. Some parsers may handle a BOM at the start of input, but you should not rely on this behavior.

If integrating with a producer that emits a BOM, handle it explicitly at the start-of-file boundary or reject it per the contract. Do not arbitrarily strip `\uFEFF` characters from every record, as that can alter actual data.

## 11. Processing Large Streams Without Reading the Entire File into Memory

JSON Lines is well-suited for large data because consumers can read and process line by line. Memory mainly depends on the largest record size and current processing state, rather than total file size.

```text
InputStream
    |
    v
UTF-8 decoder / line buffer
    |
    v
One complete JSON line
    |
    v
Jackson ObjectReader
    |
    v
One Java object
    |
    v
Process / write DB / publish
    |
    v
Drop record reference, read next line
```

Avoid doing this:

```java
String all = Files.readString(path);
List<Event> events = mapper.readValue(
        all,
        new TypeReference<List<Event>>() {}
);
```

The code above assumes the entire file is a JSON array and keeps both the entire content and the object list in memory. With JSON Lines, read record by record.

### 11.1. Line Size Limit

Even when reading line by line, a single line can still be hundreds of megabytes long. `BufferedReader.readLine()` can allocate a huge string before the application checks its length. For untrusted data, bound line length at the byte framing layer or use a bounded line reader.

In addition to line limits, configure Jackson `StreamReadConstraints` for nesting depth, token length, and related limits in the version you use. Two layers of limits solve two different problems:

- Line limits control the total size of a record.
- Parser constraints control structure and tokens inside a JSON record.

### 11.2. Backpressure

If file reading speed exceeds database or downstream service processing speed, the record queue can grow without bound. Use bounded queues, explicitly sized batches, or backpressure mechanisms to limit pending records.

Do not parse the entire file into a list just to submit it to an executor; that puts the entire payload back into memory.

### 11.3. Batch Processing and Checkpointing

For large files, you can process in batches and save checkpoints:

- File name or stream partition.
- Number of lines/records processed.
- Byte offset or safe position at a record boundary.
- Success/failure status.
- Record ID or sequence number if supplied by the producer.

Do not checkpoint in the middle of a line. When resuming, start from an identified record boundary. For files that might be modified during processing, use snapshots or a lock/rename mechanism to ensure offsets remain meaningful.

## 12. Writing JSON Lines with JsonGenerator or SequenceWriter

Serializing each object to a `String` and writing a newline is easy to understand and often good enough. If reducing intermediate `String` allocations is needed, you can work at the streaming layer. However, ensure the generator emits exactly one compact JSON document per record and the delimiter between root values is a newline.

An easy-to-control approach is serializing each record into a small buffer, then writing the JSON bytes and LF to the stream:

```java
ObjectWriter writer = mapper.writer();

try (OutputStream output = Files.newOutputStream(path)) {
    for (Event event : events) {
        byte[] json = writer.writeValueAsBytes(event);

        output.write(json);
        output.write('\n');
    }
}
```

This avoids converting through a `String` while still allocating a byte array per record. For moderately sized records, it is a clear trade-off.

Jackson has `SequenceWriter` to write multiple root values through one generator. When using this API for JSON Lines, configure the root value separator to LF and verify the writer does not wrap the sequence in an array:

```java
JsonFactory factory = JsonFactory.builder()
        .rootValueSeparator("\n")
        .build();

ObjectMapper mapper = JsonMapper.builder(factory).build();

try (SequenceWriter sequence = mapper.writer()
        .writeValues(outputStream)) {
    for (Event event : events) {
        sequence.write(event);
    }
}
```

Configuring the root separator is an important detail: the generator's default separator may be a space, not a newline. `SequenceWriter` produces a sequence of root values; JSON Lines specifically requires newlines as framing. Verify actual output and check your Jackson version, as builder APIs and resource management can differ across major versions.

If optimizing allocations is not necessary, `writeValueAsString() + '\n'` is usually easier to read and test.

## 13. JSON Lines over HTTP and Event Streams

An HTTP endpoint can return multiple continuous records as JSON Lines, typically using a content type such as `application/x-ndjson` or `application/jsonl` depending on system conventions. Agree on the MIME type with the consumer because not all client frameworks recognize them identically.

Example response body:

```jsonl
{"event":"connected","sequence":1}
{"event":"progress","sequence":2,"percent":25}
{"event":"progress","sequence":3,"percent":75}
{"event":"completed","sequence":4}
```

The client reads the response as a byte stream, buffers up to a newline, parses each record, and processes it. An HTTP response can be long-lived; there is no need to wait for the entire response to finish before processing the first record.

### 13.1. Policy-Based Flushing

If the endpoint needs to send events in near real time, the server can flush after every record or in small batches. Flushing every line reduces latency at the cost of more I/O operations; flushing in batches increases throughput but can increase latency.

This is an operational choice and does not alter framing: each record still ends with LF.

### 13.2. Client Disconnects and Incomplete Records

If the connection closes mid-record, the consumer may receive an incomplete final line. The JSON parser will report an error. Never treat an incomplete record as successful or concatenate it with data from another connection.

If the server supports resuming, an additional protocol such as sequence numbers, cursors, or event IDs is needed. JSON Lines itself only formats records; it does not provide acknowledgments, retries, or exactly-once delivery.

## 14. Atomicity and Multiple Concurrent Writers

If multiple threads or processes append to the same JSON Lines file concurrently, writes can interleave. A record serialized to a string and written via multiple I/O operations is not necessarily guaranteed by the OS to be atomic as a single unit.

Safer options:

- A single writer thread owns the file; producers submit objects through a bounded queue.
- Use a lock around the entire write operation for a record.
- Write separate files per partition/process and merge in a later step.
- Use a message broker or storage with suitable append/transaction mechanisms instead of multiple writers targeting one file.

Even when using `synchronized` in Java, it only synchronizes threads within the same JVM. It does not protect against other processes or other machines appending to the same file.

If the file serves as a durable log, add recovery rules for when a process crashes mid-write. The last line may be truncated; the consumer must detect parse failures and handle them according to a recovery policy instead of assuming every byte was completely written.

## 15. Truncated Records, Active Files, and tail -f

A consumer tailing a file actively being appended to by a producer can read when the final record is still incomplete. This situation differs from a closed file.

Example where a file temporarily ends as:

```text
{"id":1,"status":"done"}\n
{"id":2,"status":"pend
```

The second line is incomplete. A reader watching the file must keep the buffer and wait for more bytes, rather than immediately flagging a faulty record. Only when the producer closes the file or confirms the end of the stream can EOF be treated as the end of data.

For a completed file, a final line without a newline can still be a valid record if the JSON value is complete. For a growing file, the current EOF may only be temporary.

Strategies:

- The producer publishes/renames the file only after writing finishes; the consumer only reads completed files.
- Write to a temporary file, flush/close, then atomically rename to the official name if the filesystem supports it.
- With continuous tailing, retain partial lines in a buffer and wait for new data.
- Track inode/file identity and rotation so records are neither missed nor read twice.

## 16. Verifying Exactly One JSON Value per Record

To enforce record boundaries, check both sides:

1. The line contains a valid JSON value.
2. No other tokens remain after the JSON value besides valid whitespace on the same line.

Using `FAIL_ON_TRAILING_TOKENS` on `ObjectReader` is a simple approach:

```java
ObjectReader strictReader = mapper.readerFor(Event.class)
        .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

Event event = strictReader.readValue(line);
```

Examples:

| Line | Result |
|---|---|
| `{"id":1}` | Valid |
| `{"id":1}   ` | Valid; trailing whitespace is accepted |
| `{"id":1} {"id":2}` | Rejected due to a second root value |
| `{"id":1},` | Rejected due to trailing token |
| `{"id":` | Rejected due to incomplete JSON |
| ` ` | Blank line; handled per policy |
| `null` | Valid JSON value, though possibly invalid against Event schema |

If using `JsonNode`, verify the root shape after parsing:

```java
JsonNode node = strictNodeReader.readValue(line);

if (!node.isObject()) {
    throw new IllegalArgumentException("Record must be an object");
}
```

## 17. Complete Example: Batch Importing JSON Lines

The following example reads an event file line by line, skips blank lines, parses strictly, collects small batches, and processes them. Record errors are logged separately; I/O errors stop the process.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public class EventJsonLinesImporter {
    private static final int BATCH_SIZE = 500;

    private final ObjectReader reader;

    public EventJsonLinesImporter(ObjectMapper mapper) {
        this.reader = mapper.readerFor(Event.class)
                .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    }

    public void importFile(Path path) throws IOException {
        List<Event> batch = new ArrayList<>(BATCH_SIZE);
        long lineNumber = 0;

        try (BufferedReader input = Files.newBufferedReader(
                path,
                StandardCharsets.UTF_8
        )) {
            String line;

            while ((line = input.readLine()) != null) {
                lineNumber++;

                if (line.isBlank()) {
                    continue;
                }

                try {
                    Event event = reader.readValue(line);
                    batch.add(event);
                } catch (JsonProcessingException ex) {
                    recordInvalidLine(lineNumber, ex);
                    continue;
                }

                if (batch.size() == BATCH_SIZE) {
                    persistBatch(batch);
                    batch.clear();
                }
            }
        }

        if (!batch.isEmpty()) {
            persistBatch(batch);
        }
    }

    private void recordInvalidLine(
            long lineNumber,
            JsonProcessingException error
    ) {
        // Record line number, error type, and parser location.
        // Avoid logging raw JSON if it contains sensitive data.
    }

    private void persistBatch(List<Event> batch) {
        // Persist within a transaction or batch API.
    }

    public static class Event {
        private String id;
        private String type;

        public Event() {
        }

        public String getId() {
            return id;
        }

        public void setId(String id) {
            this.id = id;
        }

        public String getType() {
            return type;
        }

        public void setType(String type) {
            this.type = type;
        }
    }
}
```

In this example, the batch holds at most 500 parsed events. If a line has invalid JSON, the importer records the error and continues from the next line because line framing still identifies the boundary.

In systems requiring high integrity, you can replace skipping with fail-fast or dead-lettering. If `persistBatch` fails, clearly define checkpointing and retries to prevent duplicate writes or lost records.

## 18. Testing Producers and Consumers

JSON Lines must be tested at the byte/file level, not only by testing individual object serializations. Important cases:

- Multiple records written consecutively, each strictly on one line.
- Strings with newlines escaped as `\n`, creating no extra physical line.
- Vietnamese Unicode and emojis written/read in UTF-8.
- CRLF read properly if supported by the consumer.
- Blank lines handled strictly per policy.
- Final line without a trailing newline.
- Lines containing two JSON values rejected.
- Broken JSON records do not misalign subsequent record boundaries.
- Overly long records bounded per contract.
- Pretty printer disabled in the JSONL writer.

JUnit example verifying three-line output and round-trip:

```java
@Test
void shouldWriteOneCompactJsonValuePerLine() throws Exception {
    Path file = tempDir.resolve("events.jsonl");

    List<Event> events = List.of(
            new Event("1", "created", "Line one\nLine two"),
            new Event("2", "updated", "Tiếng Việt"),
            new Event("3", "deleted", "done")
    );

    writeEvents(file, events, mapper);

    List<String> lines = Files.readAllLines(file, StandardCharsets.UTF_8);

    assertEquals(3, lines.size());

    ObjectReader reader = mapper.readerFor(Event.class)
            .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    List<Event> restored = new ArrayList<>();
    for (String line : lines) {
        restored.add(reader.readValue(line));
    }

    assertEquals(events, restored);
}
```

Real tests should use DTOs with proper `equals/hashCode` or compare important fields. In particular, inspect the file as text/bytes to ensure a single record was not pretty-printed across multiple lines.

## 19. Choosing JSON Lines or Another Format?

JSON Lines fits when records are independent and sequential reading/writing is needed. However, not every JSON batch should use JSONL.

| Need | Suggested choice |
|---|---|
| File with many independent records needing appending and line-by-line processing | JSON Lines |
| A document with clear structural relationships needing one root array | JSON array |
| Records that may contain multi-line formats or need binary framing | Length-prefixed protocol or container format |
| Large data needing columnar schema, compression, and analytical scans | Columnar format such as Parquet |
| Event streams with partitions, offsets, retries, and retention | Message broker; payload can be JSON or JSON Lines depending on envelope |
| Schema validation independent of Java | JSON Schema or an appropriate schema registry |

JSON Lines only solves how to separate records. It does not provide a schema registry, compression, checksums, transactions, global ordering, retries, or exactly-once semantics. Those requirements need mechanisms at the transport or storage layer.

## 20. Common Design Mistakes

**Writing multi-line pretty JSON to JSONL.** Consumers reading line by line will see fragments that are not valid JSON documents. Use compact output for each record.

**Concatenating JSON objects consecutively without a delimiter.** Two adjacent objects do not form a valid JSONL stream. Write LF after each record.

**Adding commas like an array.** JSON Lines does not use commas to separate records. Each line is an independent document.

**Assuming one socket read equals one record.** TCP and HTTP chunking do not preserve JSONL boundaries. Buffer until LF before parsing.

**Omitting trailing token checks.** A line can contain two root JSON values; enable `FAIL_ON_TRAILING_TOKENS` to reject them.

**Dropping the last record for lacking a newline.** A reader for completed files should parse the final line at EOF if the content is valid JSON.

**Treating a temporary EOF on an actively written file as a faulty record.** For tailing streams, hold the partial line and wait for subsequent bytes; only finalize the record on LF or producer completion confirmation.

**Allowing unbounded line size.** A single huge record can exhaust heap even when reading line by line. Set framing and parser limits.

**Multiple writers appending concurrently without synchronization.** JSON fragments and newlines can interleave. Use a single writer owner or locking/partitioning mechanisms.

**Treating JSONL as if it were a message broker.** JSONL does not provide acknowledgments, offsets, retries, or durability on its own. Design these properties at the transport/storage layer.

## 21. Record Boundary Design Workflow

When implementing JSON Lines producers/consumers, define in sequence:

1. **Finalize record schema:** is each line an object or any JSON value; what are required fields and versioning?
2. **Finalize encoding:** UTF-8 without BOM; LF line endings or accept CRLF?
3. **Finalize compact output:** serializer does not pretty-print; one root JSON value per line.
4. **Finalize trailing delimiter:** producer always writes LF after a record; how does consumer handle EOF at file end?
5. **Finalize reader strictness:** is `FAIL_ON_TRAILING_TOKENS` enabled; are blank lines skipped or rejected?
6. **Finalize error policy:** fail-fast, skip, or quarantine; how do parse errors differ from I/O errors?
7. **Finalize limits:** line size, token size, nesting depth, batch size, and queue capacity.
8. **Finalize concurrency:** single writer or multiple writers; who owns the file/stream?
9. **Finalize recovery:** how are file rotation, partial final records, checkpoints, and retries handled?
10. **Test at the file/byte level:** do not only test the mapper on a single JSON string; test consecutive records and mid-stream errors.

## 22. Conclusion

JSON Lines uses newlines as boundaries between independent JSON values. With Jackson, the producer serializes each object into compact JSON and writes LF; the consumer reads line by line, parses with `ObjectReader`, and checks trailing tokens to ensure each line contains only one record. Newlines inside JSON strings must be escaped, whereas multi-line pretty printing breaks framing.

Record boundaries must be preserved across files, HTTP, and TCP streams: transport chunks are not record boundaries, the final line at EOF must be handled according to stream state, and faulty records can only be safely skipped when delimiters remain intact. When combined with UTF-8, size limits, error policies, concurrent writer control, and file-level testing, JSON Lines becomes a simple way to exchange large data record by record.

## References

- [JSON Lines — format definition and conventions](https://jsonlines.org/)
- [NDJSON Specification](https://github.com/ndjson/ndjson-spec)
- [Jackson Databind — ObjectReader API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectReader.html)
- [Jackson Databind — SequenceWriter API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/SequenceWriter.html)
- [Jackson Core — JsonFactory API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/JsonFactory.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)
