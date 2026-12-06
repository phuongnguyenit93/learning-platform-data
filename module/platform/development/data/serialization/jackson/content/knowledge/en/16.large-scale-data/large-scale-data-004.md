# Distinguishing a JSON Array from a Sequence of Root Values

When processing large-scale data, a source can send multiple JSON records in the same stream. There are two organizational forms that are easily confused:

1. **A JSON document with an array root:** all records reside inside a single JSON array.
2. **A sequence of multiple root-level JSON values:** each record is a separate JSON text placed consecutively in the same stream and separated according to protocol conventions.

For example, here is a JSON document with a root array:

```json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Binh"}
]
```

And here are two root-level JSON objects separated by a newline:

```text
{"id": 1, "name": "An"}
{"id": 2, "name": "Binh"}
```

Both forms can contain the same records, yet differ in structure and framing. Standard JSON defines a JSON text as a single root value; a sequence of multiple root values requires its own framing convention. NDJSON/JSON Lines is a common convention: each line contains an independent JSON text. Jackson supports reading and writing both arrays and sequences of multiple root values using appropriate streaming APIs.

## 1. A JSON Document with an Array Root

In this organization, the file or message is a single JSON document. The document's root is an array, and each element represents one record.

```json
[
  {"id": 101, "event": "created"},
  {"id": 102, "event": "updated"},
  {"id": 103, "event": "deleted"}
]
```

Characteristics:

- Exactly one root value, which is an array.
- The array starts with `[` and ends with `]`.
- Elements are separated by commas.
- Records can be objects, scalars, arrays, or `null`, depending on the schema.
- The entire content is a single JSON document; if the closing `]` is missing because the file was truncated, the document is incomplete.

This format is suitable when systems want to exchange a list as a single unit of data. Clients can parse the whole thing into a `List<Event>` if the size is moderate, or process element by element using streaming if the data is large.

## 2. A Sequence of Multiple Root-Level JSON Values

A stream can contain multiple consecutive independent JSON texts, for example:

```text
{"id": 101, "event": "created"}
{"id": 102, "event": "updated"}
{"id": 103, "event": "deleted"}
```

Each line here is a complete object. The newline acts as a separator according to the data source convention; the parser also treats newlines as whitespace between JSON values.

Unlike an array:

- There is no opening `[` and closing `]` wrapping all records.
- Each JSON text has its own root.
- There are no commas separating root values.
- The stream needs a convention to identify record boundaries, such as whitespace or newline.
- This is not a single JSON document under standard JSON syntax.

Jackson Core can read multiple root values sequentially from the same parser. With Databind, `ObjectReader.readValues(...)` returns a `MappingIterator<T>` to process each value without creating a collection holding all results.

## 3. What Is NDJSON / JSON Lines?

NDJSON (Newline Delimited JSON) and JSON Lines are conventions for storing/transmitting multiple JSON texts with each record on one line. An NDJSON file might look like this:

```text
{"timestamp":"2026-11-12T09:00:00Z","level":"INFO","message":"Started"}
{"timestamp":"2026-11-12T09:00:01Z","level":"WARN","message":"Retrying"}
{"timestamp":"2026-11-12T09:00:02Z","level":"INFO","message":"Completed"}
```

Each line is an independent JSON value. Usually records are written in compact form without multi-line pretty printing. Actual newlines inside a string must be escaped as `\\n` and must not appear as raw line breaks inside a record's JSON text.

NDJSON is useful for:

- Application logs or audit events.
- Multi-record data exports.
- Sequential processing pipelines and log ingestion systems.
- Streaming data without knowing the total record count upfront.
- Record-level recovery when a line is invalid, if the application has an appropriate error-handling policy.

NDJSON is a framing convention, not a way of writing a JSON array. Many tools support NDJSON, but encoding, newlines, blank-line handling, and error reporting must be agreed upon between sender and receiver.

## 4. Comparing the Data Forms

| Characteristic | JSON array | Multiple root JSON values | NDJSON |
|---|---|---|---|
| Structure | One document with an array root | Multiple consecutive JSON texts | Multiple JSON texts, each on one line |
| Enclosing characters | `[` and `]` | No shared wrapper | No shared wrapper |
| Record delimiter | Commas inside the array | Delimiter convention, usually whitespace | Newline (`LF` or `CRLF`) |
| Standard validity | One valid JSON document | Sequence of multiple JSON texts, needs protocol definition | Line convention for multiple JSON texts |
| Multi-line pretty print | Possible | Possible if parser/protocol allows whitespace | Unsuitable because it breaks line-based record boundaries |
| Record-by-record processing | Yes, via array streaming | Yes, via sequence reader/parser | Yes, via line-by-line reading or sequence reader |
| Truncated data | Can corrupt the entire document | May only corrupt the last record or remainder | Usually possible to detect an incomplete final record |

Key distinction: NDJSON is also a form of consecutive root-level JSON values, but with a stricter line-boundary convention. Not every sequence of root values is NDJSON; for instance, multiple JSON texts separated by spaces or framed by another protocol.

## 5. Reading a JSON Array into a `List` When Data Is Moderate

If data is not too large and the application needs access to the entire list, you can read the array into a `List<T>` using `TypeReference`:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.List;

ObjectMapper mapper = new ObjectMapper();

List<Event> events = mapper.readValue(
        jsonArray,
        new TypeReference<List<Event>>() {}
);
```

Jackson creates a list and deserializes each element into an `Event`. This approach is simple, but the entire list and element objects are kept in memory. For very large files, this can consume considerable RAM.

Do not use `List.class` if you need to preserve the concrete element type. `List.class` loses generic type information; object elements may become `LinkedHashMap` instead of `Event`.

## 6. Streaming a JSON Array with `MappingIterator`

For large datasets, `ObjectReader.readValues(...)` lets you process each element of the array without building the entire `List<Event>`:

```java
import com.fasterxml.jackson.databind.MappingIterator;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;

import java.io.InputStream;

public void processArray(InputStream input) throws IOException {
    ObjectMapper mapper = new ObjectMapper();
    ObjectReader reader = mapper.readerFor(Event.class);

    try (MappingIterator<Event> events = reader.readValues(input)) {
        while (events.hasNextValue()) {
            Event event = events.nextValue();
            process(event);
        }
    }
}
```

When the input starts with a JSON array, `MappingIterator` reads elements inside the array in order and converts each element into an `Event`. The iterator does not need to hold the entire list that has been read. Memory is mainly used by the parser, buffers, the current record, and any data that `process()` actively retains.

`MappingIterator` is `Closeable`; closing the iterator ends reading and closes the parser/associated resources according to configuration. Use `try-with-resources` to ensure resources are released.

### 6.1. Processing Records Immediately Upon Reading

```java
try (MappingIterator<Event> events = mapper.readerFor(Event.class)
        .readValues(input)) {
    while (events.hasNextValue()) {
        Event event = events.nextValue();
        validate(event);
        repository.save(event);
    }
}
```

This snippet processes each record as soon as the parser provides it. In real systems, consider batch transactions, idempotency, and error handling. If a record fails in the middle of an array, parsing generally cannot safely continue if the error desynchronizes the structure; decide clearly whether to roll back the whole batch or stop at the faulty record.

## 7. Reading Multiple Root-Level JSON Values with `MappingIterator`

If the source sends multiple consecutive JSON objects without an array wrapper, you can still use `ObjectReader.readValues(...)`:

```text
{"id":1,"name":"An"}
{"id":2,"name":"Binh"}
{"id":3,"name":"Chi"}
```

Reading code:

```java
ObjectReader reader = mapper.readerFor(Event.class);

try (MappingIterator<Event> events = reader.readValues(inputStream)) {
    while (events.hasNextValue()) {
        Event event = events.nextValue();
        process(event);
    }
}
```

`readValues()` reads the sequence of values sequentially from the parser. Each root object is mapped to an `Event`; when the stream ends, the iterator finishes.

This is the key difference between `readValue()` and `readValues()`:

- `readValue(input, Event.class)` reads a single JSON value as the result.
- `readValues(input)` provides an iterator over a sequence of multiple values.

If you call `readValue()` on a stream with multiple root objects, that call is meant to read only one value; the rest is not automatically handled as a collection. Use `MappingIterator` when the protocol truly is a sequence.

### 7.1. Multiple Root Values Are Not a Standard JSON Document

The following snippet:

```text
{"id":1} {"id":2}
```

consists of two root JSON objects placed in one stream. Each individual object is a valid JSON text, but the entire sequence is not a single JSON document under standard JSON syntax. Therefore, use this form only when both sides' protocol agrees that the parser will read a sequence.

Do not join multiple objects with commas without an array:

```text
{"id":1},{"id":2}
```

This is not a standard Jackson root-value separation approach. If you want a single document, use an array; if you want multiple root values, use a protocol separator such as whitespace/newline or a defined sequence format.

## 8. Reading NDJSON Line by Line

If the protocol requires each line to contain exactly one JSON text, the easiest way to control framing is reading line by line with `BufferedReader`, then deserializing each line individually:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public void processNdjson(InputStream input, ObjectMapper mapper)
        throws IOException {
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, StandardCharsets.UTF_8))) {
        String line;
        long lineNumber = 0;

        while ((line = reader.readLine()) != null) {
            lineNumber++;
            if (line.isBlank()) {
                continue; // Only skip blank lines if allowed by the contract.
            }

            try {
                Event event = mapper.readValue(line, Event.class);
                process(event);
            } catch (JsonProcessingException ex) {
                handleInvalidRecord(lineNumber, ex);
            }
        }
    }
}
```

Advantages of line-by-line reading:

- Clear record boundaries.
- Errors can be reported by line number.
- A faulty line can be isolated or recorded without necessarily discarding the entire file.
- No need to read the entire file into memory.

The code assumes each line is a complete JSON text and records are not pretty-printed across multiple lines. You also need a policy for blank lines; do not silently ignore them if blank lines constitute invalid data under the contract.

### 8.1. Why Should NDJSON Records Not Be Pretty-Printed?

NDJSON uses newlines to separate records. If an object is pretty-printed across multiple lines, for example:

```text
{
  "id": 1,
  "name": "An"
}
```

then a reader treating each line as one record will fail to parse it. Therefore, each JSON text in NDJSON should be written compactly on one line. Whitespace inside a JSON string is still escaped per JSON syntax; newlines between records serve as the framing delimiter.

## 9. Reading NDJSON with `MappingIterator`

Because a newline is whitespace in JSON, a Jackson parser can read root values sequentially from compact NDJSON:

```java
ObjectReader reader = mapper.readerFor(Event.class);

try (MappingIterator<Event> events = reader.readValues(inputStream)) {
    while (events.hasNextValue()) {
        process(events.nextValue());
    }
}
```

This approach is efficient and concise when the source guarantees a sequence of valid JSON texts separated by whitespace. However, the parser is reading a general JSON value sequence; it does not enforce the rule "exactly one record per line." If you need line-numbered error reporting, skipping blank lines, or isolating a faulty record to continue, reading line by line is more suitable.

If a JSON record can span multiple lines, that source no longer adheres to standard NDJSON framing. When multi-line formatted JSON texts are needed, choose a sequence protocol with an explicit record delimiter.

## 10. Reading with Jackson Core `JsonParser`

When direct token control is needed, you can use `JsonParser` instead of Databind:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

try (JsonParser parser = new JsonFactory().createParser(inputStream)) {
    JsonToken token;
    while ((token = parser.nextToken()) != null) {
        if (token == JsonToken.START_OBJECT) {
            // Start of a root object or nested object.
        } else if (token == JsonToken.FIELD_NAME) {
            String fieldName = parser.currentName();
        } else if (token == JsonToken.VALUE_STRING) {
            String value = parser.getText();
        }
    }
}
```

The snippet above only illustrates traversing tokens. When processing multiple root objects, you must track depth to distinguish a root object from a nested object. If you need to deserialize each root into a POJO, `MappingIterator` is usually more concise.

### 10.1. Tracking Root Boundaries

For a sequence of root objects, you can count depth:

```java
int depth = 0;
while (parser.nextToken() != null) {
    JsonToken token = parser.currentToken();

    if (token == JsonToken.START_OBJECT || token == JsonToken.START_ARRAY) {
        depth++;
    } else if (token == JsonToken.END_OBJECT || token == JsonToken.END_ARRAY) {
        depth--;
        if (depth == 0) {
            // A root container has just ended.
        }
    }
}
```

If root values can be scalars, scalar tokens at depth 0 must be handled as complete records. For heterogeneous data, the schema or discriminator must be identified before deciding how to process each root value.

## 11. Writing a JSON Array with `SequenceWriter`

When exporting a JSON document with a root array, `ObjectWriter.writeValuesAsArray(...)` provides a `SequenceWriter` to write each object into the same array:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SequenceWriter;
import com.fasterxml.jackson.databind.ObjectWriter;

ObjectMapper mapper = new ObjectMapper();
ObjectWriter writer = mapper.writerFor(Event.class);

try (SequenceWriter sequence = writer.writeValuesAsArray(outputStream)) {
    for (Event event : events) {
        sequence.write(event);
    }
}
```

`SequenceWriter` manages commas between elements and `[`/`]` brackets surrounding the array. Each `write(event)` writes one element. Closing the sequence completes the array and closes the generator/resources according to writer configuration.

This is suitable when the source supplies records one by one, yet the output must still be a single JSON array. There is no need to write commas manually or convert the whole list into an intermediate object.

### 11.1. Writing an Array Directly with `JsonGenerator`

If token-level control is needed, you can open an array and write each object. When you want Databind to serialize POJOs, obtain the factory from the mapper and have the mapper act as codec:

```java
JsonFactory factory = mapper.getFactory();
try (JsonGenerator generator = factory.createGenerator(outputStream, JsonEncoding.UTF8)) {
    generator.writeStartArray();

    for (Event event : events) {
        mapper.writeValue(generator, event);
    }

    generator.writeEndArray();
}
```

When passing an application-created generator to `ObjectMapper.writeValue(JsonGenerator, ...)`, the mapper writes the value into the existing generator. The application remains responsible for closing the generator and finalizing the outer array.

If you only need to serialize individual POJOs, `SequenceWriter` is usually clearer. Use the generator directly when each record needs manual token combinations or has a complex structure.

## 12. Writing Multiple Root Values and NDJSON with `SequenceWriter`

When writing multiple independent JSON texts, `ObjectWriter.writeValues(...)` creates a sequence writer without an array wrapper:

```java
ObjectWriter writer = mapper.writerFor(Event.class)
        .withRootValueSeparator("\n");

try (SequenceWriter sequence = writer.writeValues(outputStream)) {
    for (Event event : events) {
        sequence.write(event);
    }
}
```

`withRootValueSeparator("\n")` specifies a newline between root values. The output is compact NDJSON if the writer does not have pretty printing enabled:

```text
{"id":1,"name":"An"}
{"id":2,"name":"Binh"}
{"id":3,"name":"Chi"}
```

Unlike `writeValuesAsArray()`, `writeValues()` does not write `[` or `]`. It writes each JSON root value and the configured separator between them.

`SequenceWriter` must be closed to finalize writing and release the generator. If the output stream belongs to a framework/caller and must remain usable, configure `AUTO_CLOSE_TARGET` appropriately on the factory/generator or use a non-closing stream wrapper; resource ownership must be clearly defined.

## 13. Writing Arrays and Sequences with `JsonGenerator`

You can visualize the two outputs as follows:

**A single JSON array:**

```java
generator.writeStartArray();
generator.writeObject(event1);
generator.writeObject(event2);
generator.writeEndArray();
```

Result:

```json
[{"id":1},{"id":2}]
```

**Multiple root values:**

```java
import com.fasterxml.jackson.core.io.SerializedString;

generator.setRootValueSeparator(new SerializedString("\n"));
generator.writeObject(event1);
generator.writeObject(event2);
```

Result:

```text
{"id":1}
{"id":2}
```

For `writeObject()` to serialize a POJO, the generator needs an appropriate `ObjectCodec`, usually obtained from `ObjectMapper.getFactory()` or attached via configuration. With a plain `JsonFactory` without a codec, write tokens manually or use a Databind writer.

Do not write a root value sequence when the receiver expects a JSON array. The two formats have different framing and cannot be substituted for each other merely by omitting brackets.

## 14. JSON Text Sequences Is Another Framing Format

Besides arrays and NDJSON, RFC 7464 defines JSON Text Sequences. Each JSON text begins with a Record Separator character (RS, byte `0x1E`), usually followed by the JSON text and a line feed:

```text
<RS>{"id":1,"event":"created"}\n
<RS>{"id":2,"event":"updated"}\n
```

RS helps identify record boundaries even when a JSON text spans multiple lines. This format differs from NDJSON:

- NDJSON uses newlines as record boundaries, and each JSON text must be on one line.
- JSON Text Sequences use RS as the record start marker; JSON texts can have multi-line formatting.
- A JSON array uses brackets and commas within a single document.

Jackson `JsonParser` can parse each JSON text once the application strips the RS framing. `JsonGenerator` does not automatically turn a normal sequence into RFC 7464 just by writing multiple root values; the application must write RS and line feeds according to the rules or use a library/protocol supporting that framing.

Choose JSON Text Sequences when the system needs explicit record framing and resynchronization capability after errors or truncated records. Only use it when both sides agree on this protocol.

## 15. Recoverability When One Record Is Faulty

One advantage of independent-record formats is error localization. However, the level of recoverability depends on framing:

| Format | When a record fails |
|---|---|
| JSON array | Syntax or structural errors can prevent the parser from continuing safely; usually requires stopping the document or applying a dedicated policy |
| Whitespace-separated root value sequence | May continue if the parser stays synchronized at root boundaries, though syntax errors can make the next position indeterminate |
| Line-by-line NDJSON | Can isolate the faulty line and continue with the next line because newlines define record boundaries |
| JSON Text Sequences | RS provides a record start marker to aid resynchronization per protocol rules |

Example of line-by-line NDJSON error handling:

```java
long lineNumber = 0;
try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        lineNumber++;
        if (line.isBlank()) {
            continue;
        }

        try {
            Event event = mapper.readValue(line, Event.class);
            process(event);
        } catch (JsonProcessingException ex) {
            quarantine(lineNumber, line, ex);
        }
    }
}
```

Only continue after a faulty record when the contract permits. If a faulty record breaks business consistency, the application may need to stop the entire import or roll back the batch rather than isolating just that line.

Do not log the entire faulty line if the payload may contain sensitive information. You can store the record in a controlled quarantine area with the line number, error code, and correlation ID.

## 16. Choosing a Format by Size and Consumption Pattern

### 16.1. Choose JSON Array When

- The consumer expects a single JSON document.
- The entire list is a single business unit or API response.
- Compatibility with a JSON schema having a root array is required.
- Data can be read as a whole or processed via array streaming.

### 16.2. Choose NDJSON When

- Many independent records are written continuously.
- You want to append new records without modifying a trailing `]` in the file.
- Line-by-line reading, processing, or isolation is needed.
- Ingestion pipelines and downstream tools support newline-delimited records.
- Each record can be serialized compactly on one line.

### 16.3. Choose a General Root Sequence When

- The protocol explicitly defines multiple root JSON texts and the separator between them.
- The consumer uses a sequence parser instead of a single-document parser.
- No array wrapper is needed and line framing is not strictly required.

### 16.4. Choose JSON Text Sequences When

- A dedicated framing marker per record is needed.
- Records can span multiple lines.
- The protocol requires resynchronization capability based on RS.
- Participating systems support RFC 7464.

Do not choose a format merely because it is easier to write. Consider the consumer, recoverability, API contract, processing tools, and how record boundaries are determined.

## 17. Memory and Performance When Processing Large Data

Reading a JSON array into `List<Event>` has memory cost proportional to record count and object sizes. Streaming with `MappingIterator` enables processing each record as the parser reads it, but does not by itself guarantee the whole pipeline uses low memory.

For instance, if `process(event)` adds every event to another list, the application still retains all data. If the repository accumulates all insert statements into an unbounded batch, memory can still grow even though the parser is streaming.

Practical principles:

- Process and release each record after completion.
- Use bounded batches when writing to a database.
- Avoid building a huge JSON string just to write to a file.
- Bound record size, nesting depth, and total record count per system requirements.
- Monitor backpressure when the source is faster than the consumer.
- Clearly define transaction/batch boundaries and how to resume on error.

Streaming reduces the need to hold the entire document in RAM; it does not eliminate the cost of parsing, buffers, the current object, or data the application intentionally accumulates.

## 18. Be Careful with Separators and Pretty Printing

A sequence requires a consistent separator. With NDJSON, newline is the record separator. With a general sequence, whitespace can be used per the protocol. With an array, commas are managed by the JSON generator inside the array.

Do not manually join multiple root values with commas:

```text
{"id":1},{"id":2}
```

If you want an array, use `writeStartArray()` and `writeEndArray()`, or `writeValuesAsArray()`. If you want NDJSON, use newline as the root separator or write compact lines one by one. Do not use a pretty printer for NDJSON records because internal line breaks break line-based framing.

When using `ObjectWriter.withRootValueSeparator("\n")`, the separator is placed between root values. Check trailing-newline requirements: some consumers require every record to end with a newline, including the last record; if the writer only writes separators between records, the application may need to explicitly append a final line feed per the contract.

## 19. Combined Example: Reading a Sequence and Exporting as a JSON Array

Suppose a source sends compact NDJSON:

```text
{"id":1,"name":"An"}
{"id":2,"name":"Binh"}
{"id":3,"name":"Chi"}
```

The application wants to convert this into a single JSON array for file storage:

```java
import com.fasterxml.jackson.databind.MappingIterator;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;
import com.fasterxml.jackson.databind.SequenceWriter;

import java.io.InputStream;
import java.io.OutputStream;

public void convertSequenceToArray(InputStream input, OutputStream output)
        throws IOException {
    ObjectMapper mapper = new ObjectMapper();
    ObjectReader reader = mapper.readerFor(Event.class);
    ObjectWriter writer = mapper.writerFor(Event.class);

    try (MappingIterator<Event> events = reader.readValues(input);
         SequenceWriter array = writer.writeValuesAsArray(output)) {
        while (events.hasNextValue()) {
            Event event = events.nextValue();
            array.write(event);
        }
    }
}
```

This example uses a sequence parser to read each `Event` and `SequenceWriter` to write each event into an array. In production code, determine input/output stream ownership and configure auto-close accordingly; the example above assumes the reader/writer objects are permitted to close the passed-in resources. If a framework manages the streams, disable auto-close target/source or use appropriate wrappers.

If the source is NDJSON and continuing past an invalid line is required, read line by line, deserialize each record, and write only valid records according to business policy. `MappingIterator` is convenient for valid sequences, but does not provide line boundaries to isolate errors by line number.

## 20. Common Errors

| Symptom | Possible cause | Solution |
|---|---|---|
| `readValue()` only processes the first object | API called to read a single JSON value while input is a sequence | Use `readValues()` and `MappingIterator` |
| Parser reports error on comma between two root objects | Sending `object,object` without an array wrapper | Use a JSON array or a sequence with a valid separator |
| `List<Event>` contains `LinkedHashMap` | Used raw `List.class` | Use `TypeReference<List<Event>>` or `JavaType` |
| NDJSON fails when read line by line | Records were pretty-printed across multiple lines | Write each record compactly on one line |
| Cannot tell which record failed | Used sequence parser while line-level diagnostics are needed | Read NDJSON line by line and record line numbers |
| Array file fails at the end | Writing stopped before `]` or file was truncated | Write to a temporary file, complete it, then replace destination |
| Memory grows despite using `MappingIterator` | Downstream consumer or batch accumulates records | Bound batches and process records sequentially |
| Stream closed prematurely | `SequenceWriter`/generator closed target per configuration | Clarify ownership and configure `AUTO_CLOSE_TARGET` |
| Consumer misses the last record | Missing trailing newline or output not flushed/closed | Finalize the writer and follow protocol newline conventions |

## 21. Multi-Record Protocol Design Checklist

Before choosing an array or a sequence, answer:

1. Does the consumer expect a single JSON document or multiple independent JSON texts?
2. If multiple records, are boundaries defined by commas in an array, newlines, whitespace, or Record Separators?
3. Are records allowed to be pretty-printed across multiple lines?
4. Does the data need to be read sequentially and processed record by record to bound memory?
5. When one record fails, stop everything or isolate and continue?
6. Is there a need to detect a truncated last record or missing trailing newline?
7. Who owns and closes the streams on both ends?
8. Are there limits on record size, depth, and record count?
9. Do downstream systems support the chosen format?

## 22. Conclusion

A JSON array is a single document with an array root; a sequence of multiple root values consists of multiple independent JSON texts placed in the same stream under a separation convention. NDJSON is a common sequence form in which each JSON text sits on one line. With Jackson, use `readValue()` and `TypeReference<List<T>>` for moderate lists, `MappingIterator`/`ObjectReader.readValues()` for sequential reading, `SequenceWriter.writeValuesAsArray()` for writing an array, and `writeValues()` with a newline root separator for writing sequences/NDJSON. Choose framing according to the consumer's contract, control memory, and define record-level error policies.
