# Avoiding Reusing a Parser After an Error When Boundaries Are Undefined

Jackson's streaming parser reads JSON sequentially and maintains state about tokens, objects, arrays, and the current position. When a syntax or I/O error occurs, the parser state may no longer sit at a boundary the application can reason about reliably. Continuing to call `nextToken()` or trying to skip the remainder can cause the application to misread data, miss errors, or process part of a payload as if it were a valid record.

The safe rule is: **continue after an error only when the source format has independent record boundaries and code has recovered cleanly to that exact boundary**. For a continuous JSON document with invalid syntax, Jackson provides no general mechanism to locate the start of the next valid JSON value. Stop that parse run, close the parser, and handle the failure at the document level. If you need to keep processing records after a faulty record, design framing outside JSON, such as NDJSON or JSON Text Sequences.

## 1. A parser is a state machine

A `JsonParser` is not an independent JSON-string scanner on each call. It maintains reading state:

- Current token such as `START_OBJECT`, `FIELD_NAME`, `VALUE_STRING`, or `END_ARRAY`.
- Current parsing context and parent contexts.
- Position in the data source.
- Buffer state and underlying `InputStream`/`Reader`.

With valid JSON:

~~~json
{
  "users": [
    {"id": 1},
    {"id": 2}
  ]
}
~~~

The parser walks through a structured sequence of tokens. Each token has meaning only in relation to preceding tokens and the current context.

If the source breaks mid-way:

~~~json
{
  "users": [
    {"id": 1},
    {"id": }
  ]
}
~~~

the parser may throw `JsonParseException` while reading the value of `id`. At that moment, the document no longer obeys JSON grammar. The parser cannot tell whether the next bytes are the rest of the current record, a missing brace, or data from a newly concatenated record.

## 2. Distinguishing syntax errors, mapping errors, and business errors

Not all pipeline errors share the same ability to continue.

| Error type | Example | Can continue? |
|---|---|---|
| JSON syntax error | Missing brace, wrong comma, unclosed string | Usually must stop the document if no independent framing exists |
| I/O error | Dropped stream, socket timeout, unreadable file | Usually must stop current source; unknown whether subsequent bytes are complete |
| Mapping error | String sent to enum, number outside target range | Continue only if the value/record boundary was completely consumed and verified |
| Business validation error | Invalid email format, disallowed status | Can skip record and continue if the JSON record was fully parsed |
| Downstream processing error | Database or service rejects one record | Can continue per batch policy if record boundaries remain clear |

Examples:

- `{"id": }` is a syntax error. The parser cannot complete the object structure.
- `{"id": "abc"}` parses as valid JSON, yet may cause a mapping error if the DTO expects an integer.
- `{"id": 10, "email": "not-an-email"}` can map to a DTO successfully while failing business validation.

How to handle depends on whether the parser has finished reading one record. Validation errors after a complete object is constructed can usually be isolated per record. Syntax errors midway through a continuous JSON document cannot.

## 3. Do not keep calling nextToken() after JsonParseException

A dangerous pattern is catching errors and continuing the loop:

~~~java
try (JsonParser parser = factory.createParser(input)) {
    while (parser.nextToken() != null) {
        try {
            processCurrentToken(parser);
        } catch (JsonProcessingException ex) {
            log.warn("Bad token", ex);
            // Continue reading the next token
        }
    }
}
~~~

This pattern is unsafe if the error originated from the parser or structure reading. The parser may have stopped mid-token or inside an unclosed structure. Calling `nextToken()` again does not mean the parser has resynchronized.

Even if the next call returns a token, that does not prove the preceding portion of the document was valid or that the new token belongs to an independent record.

For syntax or I/O errors, let the exception exit the loop, close the parser, and mark the document/batch according to your failure policy.

## 4. Do not use skipChildren() as a syntax recovery mechanism

`skipChildren()` is useful when the parser is positioned on a valid container-opening token:

~~~java
if (parser.currentToken() == JsonToken.START_OBJECT
        || parser.currentToken() == JsonToken.START_ARRAY) {
    parser.skipChildren();
}
~~~

It skips child tokens until the matching closing token. This method assumes the parser is inside a readable, traversable JSON structure.

If the parser just threw a syntax error due to a container missing a closing delimiter or malformed values, `skipChildren()` cannot infer the right closing delimiter. Nor is it a "skip to the next object" operation.

Call `skipChildren()` only when:

- The parser is not in an error state.
- The current token is `START_OBJECT` or `START_ARRAY`.
- The application intentionally skips a valid branch, not when trying to rescue a syntactically broken document.

## 5. JSON document boundaries cannot be inferred by scanning for braces

Some homegrown recovery approaches scan for the next `{` or `[` character in the input and create a new parser from there. This approach is unreliable.

Example:

~~~json
{
  "message": "text containing } and { inside a string",
  "payload": {"id": 1}
}
~~~

Braces inside strings are not structural delimiters. Moreover:

- Objects can be nested many levels deep.
- Strings can contain escapes for double quotes or backslashes themselves.
- JSON can have whitespace and line breaks in many places.
- An opening brace after an error may belong to the current corrupted payload, not a new record.
- If the error came from encoding or a truncated stream, subsequent bytes may also be incomplete.

Therefore, general JSON boundaries cannot be recovered merely by looking for the next brace. To recover, the transport format must provide independent framing.

## 6. Handling a single JSON document: fail, stop, and close the parser

For a standard JSON document, let parse errors end the read operation. Use try-with-resources so the parser and resources owned by the method are closed.

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.JsonProcessingException;

import java.io.IOException;
import java.io.InputStream;

public Document readDocument(
        JsonFactory factory,
        InputStream input) throws IOException {

    try (JsonParser parser = factory.createParser(input)) {
        if (parser.nextToken() != JsonToken.START_OBJECT) {
            throw new IOException("Expected a JSON object");
        }

        return readDocumentBody(parser);
    } catch (JsonProcessingException ex) {
        // Record the failed document and propagate the error to the caller.
        throw ex;
    }
}
~~~

In this example, `JsonProcessingException` is rethrown so the caller decides whether to return HTTP 400, move the file to quarantine, or mark the message failed. Because this exception belongs to Jackson's I/O exception hierarchy, the method can declare `throws IOException`.

Never keep using the parser after an exception has escaped the read operation. Try-with-resources closes the parser whether the method returns normally or throws.

## 7. Recording location and context before the parser closes

Error locations help diagnose payloads. With `JsonProcessingException`, the location can be read directly from the exception. When detecting business errors while the parser is still valid, you can also capture the current context and path.

~~~java
import com.fasterxml.jackson.core.JsonLocation;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonProcessingException;

import java.io.IOException;
import java.io.InputStream;

try (JsonParser parser = factory.createParser(input)) {
    while (parser.nextToken() != null) {
        // Process token
    }
} catch (JsonProcessingException ex) {
    JsonLocation location = ex.getLocation();

    if (location != null) {
        log.error(
            "Invalid JSON at line {}, column {}: {}",
            location.getLineNr(),
            location.getColumnNr(),
            ex.getOriginalMessage()
        );
    } else {
        log.error("Invalid JSON: {}", ex.getOriginalMessage());
    }

    throw ex;
}
~~~

For mapping errors, `JsonMappingException` may also contain a path reference pointing to the failing property or index. Use `getPathReference()` when logging.

Never log full sensitive payloads just for diagnostics. Log correlation ID, file/message name, offset if available, line/column, and path; if failed payloads must be retained, use storage with controlled access and retention limits.

## 8. If you need to continue after a failed record, create independent framing

A large JSON array is still a single JSON document:

~~~json
[
  {"id": 1},
  {"id": 2},
  {"id": 3}
]
~~~

If the second object has invalid syntax, the parser may not know where the second object ends to find the third object. Commas and braces have meaning only while the current structure remains valid.

If business requirements call for processing records independently and continuing when one fails, use a format with explicit record boundaries, such as:

- NDJSON: each line contains one JSON document.
- JSON Text Sequences (RFC 7464): each JSON text is separated by a Record Separator (RS).
- A message protocol with explicit length prefixes or per-message frames.

This boundary must belong to the producer/consumer contract. You cannot arbitrarily treat an existing JSON array file as NDJSON.

## 9. NDJSON: isolating errors line by line

NDJSON (Newline Delimited JSON) stores each JSON record on its own line:

~~~text
{"id":1,"name":"An"}
{"id":2,"name":"Bình"}
{"id":3,"name":"Chi"}
~~~

The application reads line by line and runs an independent deserialization for each line. If the second line has invalid syntax, that line can be rejected and processing can proceed to the third line because newlines define record boundaries.

Example:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectReader;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public void processNdjson(
        InputStream input,
        ObjectReader eventReader) throws IOException {

    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, StandardCharsets.UTF_8))) {

        String line;
        long lineNumber = 0;

        while ((line = reader.readLine()) != null) {
            lineNumber++;

            if (line.isBlank()) {
                // Skip blank lines only if the application's NDJSON contract permits it.
                continue;
            }

            try {
                Event event = eventReader.readValue(line);
                process(event);
            } catch (JsonProcessingException ex) {
                reportRejectedRecord(lineNumber, ex);
                // This record is isolated by newline; read the next line.
            }
        }
    }
}
~~~

Create the reader with trailing token checking:

~~~java
ObjectReader eventReader = mapper
    .readerFor(Event.class)
    .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
~~~

This configuration ensures each line contains exactly one complete JSON value. If a line contains valid JSON followed by extra tokens, the record is rejected instead of silently dropping the tail.

### 9.1. Limits of line-based recovery

NDJSON allows continuing only while framing remains reliable:

- Each record must fit on one physical line.
- JSON strings must not contain raw newlines; newlines inside strings must be escaped.
- Encoding must be defined, typically UTF-8.
- If `InputStream` throws an I/O error, you cannot assume the next line will be complete.
- Overly long lines must be size-capped to prevent unbounded memory consumption.

In the example, JSON errors on a single line are isolated; `IOException` from `BufferedReader` exits the method and stops the batch. This distinction is vital: newlines isolate records, yet cannot repair a stream missing bytes or severed mid-read.

## 10. JSON Text Sequences: explicit RS delimiters

RFC 7464 defines JSON Text Sequences. Each JSON text starts with a Record Separator character (RS, byte `0x1E`), typically followed by JSON text and a line feed.

General shape:

~~~text
<RS>{"id":1,"name":"An"}<LF>
<RS>{"id":2,"name":"Bình"}<LF>
<RS>{"id":3,"name":"Chi"}<LF>
~~~

Because RS is a dedicated framing marker, consumers can locate the next record after ending or discarding the current record per RFC rules. Raw RS control characters cannot appear inside valid JSON strings; if a string needs to represent it, JSON uses escapes.

When using JSON Text Sequences:

- Use a parser/decoder that understands RFC 7464, or implement framing properly at the byte layer.
- Instantiate a JSON parser only for the text belonging to one sequence element.
- Enforce size limits per record.
- Define clearly how empty records, invalid JSON texts, and truncated final records are handled.
- Do not treat a regular JSON array as a JSON Text Sequence.

Jackson Core supplies the JSON parser, while splitting RS framing is the responsibility of the protocol/decoder layer or a specialized library. Feeding a stream of consecutive JSON texts directly to a parser does not automatically turn it into RFC 7464.

## 11. Inside a JSON array, distinguish parse errors from record validation errors

If the entire array is syntactically valid yet one record fails business rules, processing can continue after that record because the parser has finished reading it.

One approach is reading each element into a `JsonNode`, then binding and validating:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.io.InputStream;

public void processArray(
        ObjectMapper mapper,
        InputStream input) throws IOException {

    try (JsonParser parser = mapper.getFactory().createParser(input)) {
        if (parser.nextToken() != JsonToken.START_ARRAY) {
            throw new IOException("Expected a JSON array");
        }

        JsonToken token;
        while ((token = parser.nextToken()) != JsonToken.END_ARRAY) {
            if (token == null) {
                throw new IOException("Unexpected end of JSON array");
            }

            // readTree consumes one complete current JSON value.
            JsonNode recordTree = mapper.readTree(parser);

            try {
                Event event = mapper.treeToValue(recordTree, Event.class);
                validate(event);
                process(event);
            } catch (JsonProcessingException ex) {
                reportRejectedRecord(recordTree, ex);
                // Parser is already past a valid record tree; can read the next element.
            } catch (ValidationException ex) {
                reportRejectedRecord(recordTree, ex);
                // Parser is already past a valid record tree; can read the next element.
            }
        }
    }
}
~~~

Crucially, `readTree(parser)` must successfully read an entire JSON value before code catches mapping/validation errors. Afterward, `treeToValue(recordTree, Event.class)` and `validate(event)` operate on the in-memory tree without manipulating the array parser's position.

If `readTree(parser)` hits a syntax error mid-record, the exception exits the loop and halts the entire document. Never catch that error and continue calling `nextToken()`.

This approach bounds memory to the size of one record tree rather than the whole array. If a single record can be huge, cap size/depth or use a different processing model. If direct streaming mapping into a DTO without building a tree is required, continue after a mapping error only if you have proven the parser consumed the full record and its current position sits on a safe boundary; otherwise, halt the document.

## 12. Why avoid catching every exception inside a record loop?

Pattern to avoid:

~~~java
while (parser.nextToken() == JsonToken.START_OBJECT) {
    try {
        Event event = mapper.readValue(parser, Event.class);
        process(event);
    } catch (Exception ex) {
        log.warn("Skipping bad event", ex);
        parser.skipChildren();
    }
}
~~~

There are multiple problems:

- `readValue` can fail while reading a nested field, before the object ends.
- The parser may be positioned on a scalar token, a container-opening token, or an indeterminate position that generic logic cannot infer.
- `skipChildren()` makes sense only if the parser is positioned on a valid container-opening token.
- Catching `Exception` also masks programming bugs, I/O errors, and downstream errors.
- The loop may resume from a token deep inside the previous record and mistakenly process it as an outer record.

If mapping errors must be isolated per record inside a valid array, parse each record completely into a tree first, then bind and validate afterward. If a record cannot be parsed completely, there is no reliable boundary to continue from.

## 13. I/O errors are not the same as a single bad JSON record

Even when a format uses newlines or RS delimiters, I/O errors can happen mid-record between delimiters. For example, a socket closes when the consumer has read only half a line.

When `InputStream` throws `IOException`:

- You cannot assume the parser or reader received all bytes.
- You cannot continue simply by calling `nextToken()` again.
- If the source is an HTTP body or socket, close the request/connection per the owning API.
- If the source is a re-readable file, you can restart from a confirmed checkpoint, provided the checkpoint sits on a completed record boundary.

With network streams, timeouts, retries, and reconnects belong to the transport layer. Jackson's parser cannot restore dropped connections or determine which bytes a record is missing.

## 14. Output also needs cleanup when parsing fails

A pipeline may read JSON and write new JSON with `JsonGenerator`. If an error happens after writing partial output, the destination file may contain an incomplete document.

Do not let another consumer read a partial file as a finished document. For files, you can:

1. Write to a temporary file.
2. Close and commit the file only after parsing/transformation finishes cleanly.
3. On parse or I/O failure, delete the temporary file or move it to quarantine.
4. Use atomic move if supported by the filesystem.

With HTTP responses where body bytes have already started streaming, the server cannot recall already-sent bytes. Detect errors before starting the response whenever possible, or use a streaming protocol with record framing and explicit completion status.

## 15. Resource limits and protecting against overloading payloads

A parser may be able to read valid syntax while the payload still consumes excessive resources:

- Deeply nested objects/arrays.
- Very long string or number tokens.
- An abnormally large NDJSON record.
- Too many fields or records.
- A stream that never ends.

In Jackson 2.x, configure `StreamReadConstraints` on `JsonFactory` to cap nesting depth, string/number length, and other read limits depending on the version:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(
        StreamReadConstraints.builder()
            .maxNestingDepth(100)
            .maxStringLength(1_000_000)
            .maxNumberLength(1_000)
            .build()
    )
    .build();
~~~

The numbers in the example are illustrative; pick limits suited to your system's valid payload sizes. Parser limits do not replace overall request limits, timeouts, record counts, and HTTP/message broker limits.

## 16. Recovery strategies by source type

| Source | Reliable boundary | When one record has invalid syntax |
|---|---|---|
| Single JSON document | Only the root document | Halt document, close parser |
| Large JSON array | Elements are distinguishable only while grammar holds | If syntax fails mid-element, halt document |
| NDJSON | Newlines between JSON texts | Reject faulty line, read next line if I/O remains healthy |
| JSON Text Sequences | Record Separator (RS) | Recover at sequence marker per RFC/decoder |
| Message broker, one JSON document per message | Message boundary provided by broker | Reject/quarantine message, continue to next message |
| HTTP body containing one JSON document | Request/response body | Stop processing body; do not scan for next JSON |

Boundaries provided by message brokers or framing protocols are usually the cleanest way to isolate failures: each message is parsed with its own parser. One broken message never leaves the next message's parser in a broken state.

## 17. Checklist when a parser raises an error

When an exception occurs, determine in order:

1. Did the error come from parser syntax, databinding, validation, or I/O?
2. Did the parser finish reading the current JSON value/record?
3. Does the source format have independent delimiters or message boundaries?
4. Can the next boundary be located without guessing JSON structure?
5. If boundaries cannot be determined, did you stop parsing and close the parser?
6. If continuing is possible, is each subsequent record parsed with a fresh parser?
7. Are failed records logged/quarantined without exposing sensitive data?
8. Is incomplete output prevented from committing?
9. Are limits enforced on size, nesting depth, timeouts, and record counts?

If the answer to question 2 or 4 is no, stop the current parser. Do not attempt to resynchronize by hunting for arbitrary tokens.

## 18. Takeaways

- `JsonParser` is stateful; after a syntax or I/O error, never assume it remains on a valid JSON boundary.
- Do not continue calling `nextToken()` after `JsonParseException` without explicit framing and a defined recovery rule.
- `skipChildren()` skips a valid container; it does not repair syntactically invalid JSON.
- Do not search for the next `{` or `[` to recover, because braces can appear inside strings or nested structures.
- For a single JSON document or array failing syntax mid-way, stop the parse run and close the parser.
- Faulty records can be skipped in NDJSON or JSON Text Sequences because the protocol supplies independent boundaries.
- Inside a valid array, each record can be read completely into a `JsonNode` and then bound/validated separately; parse errors while reading the tree must still halt the document.
- Distinguish syntax, mapping, validation, and I/O errors so continuation happens only where boundaries remain certain.
- Log locations/paths for diagnostics, while avoiding unnecessary logging of sensitive payloads.
- Commit output only after the entire operation finishes; cap nesting depth, token sizes, records, and processing time.
