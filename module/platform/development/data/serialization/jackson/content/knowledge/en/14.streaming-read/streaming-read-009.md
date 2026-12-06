# Detecting Truncated Documents and Invalid End of Source

When reading JSON from a file, HTTP request, message queue, or InputStream, Jackson must know whether data ended cleanly or stopped mid-way. A byte stream ending does not automatically mean the JSON document is valid. The outcome depends on where the parser is reading when it hits EOF (end of file / end of input).

There is an important distinction:

- EOF after a complete JSON root value with only trailing whitespace is a valid end of a JSON document.
- EOF while the parser is still expecting a closing brace, quotation mark, remaining digits, or the rest of a token indicates an incomplete document.
- EOF at the transport layer can be a transmission error, even if the bytes received happen to form a syntactically valid JSON document. Jackson parses only the bytes supplied; it cannot know on its own how many bytes the sender intended to transmit.

Jackson Core provides exceptions and error locations so applications can detect many invalid termination cases. When streaming, you must consume the parser properly, distinguish syntax errors from I/O errors, and define protocol-level record boundaries.

## 1. Valid EOF vs. Abnormal EOF

A JSON document must have enough tokens to complete its structure.

Example of a complete object:

~~~json
{
  "orderId": "ORD-100",
  "items": [1, 2, 3]
}
~~~

After the closing curly brace, the parser can read through to EOF. If only whitespace remains, the document is valid.

Conversely, the following object is incomplete:

~~~json
{
  "orderId": "ORD-100",
  "items": [1, 2, 3]
~~~

The parser has seen the object start, yet never saw the closing curly brace. EOF occurs while the structure is still open, so Jackson must report an error.

Other examples:

| Input | Status at EOF |
|---|---|
| {"id": 1} | Complete root object. |
| {"id": 1} followed by whitespace | Complete root; whitespace is allowed. |
| {"id": 1 | Missing object closing brace. |
| {"items": [1, 2 | Missing array and object closing delimiters. |
| {"name": "Linh | String missing closing quote. |
| {"active": tru | Incomplete boolean literal. |
| {"amount": 12. | Incomplete number. |
| {"amount": 1e | Incomplete exponent part. |

Do not merely check whether the stream returned -1 and conclude the data is valid. EOF signals the end of the source; the parser determines whether JSON syntax was complete at that point.

## 2. How Does the Parser Behave When Streaming?

Jackson Core provides JsonParser to read JSON token by token. The parser does not need to construct the entire JSON tree in memory.

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(inputStream)) {
    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        System.out.println(token);
    }
}
~~~

For a valid document, nextToken() returns each token, such as START_OBJECT, FIELD_NAME, VALUE_STRING, START_ARRAY, VALUE_NUMBER_INT, END_ARRAY, and END_OBJECT. When the parser has consumed the complete valid document and the source ends, nextToken() returns null.

If the source ends while the parser is still inside an object, array, string, or incomplete token, nextToken() can throw JsonEOFException or an appropriate JsonParseException with the error location.

Crucially, the loop must continue reading to the end of the document. If code stops immediately after extracting a needed field without checking the remainder, it can miss syntax errors near the end of input.

For example, code that reads only one field and stops:

~~~java
try (JsonParser parser = factory.createParser(inputStream)) {
    parser.nextToken(); // START_OBJECT
    parser.nextToken(); // FIELD_NAME
    parser.nextToken(); // VALUE_STRING

    String orderId = parser.getText();

    // Stops here: the remainder of the document has not been verified.
}
~~~

This snippet has not proven the entire JSON is valid. If the trailing part is truncated, the error only surfaces when the parser continues to be consumed.

## 3. Identifying JsonEOFException

Jackson Core includes JsonEOFException in package com.fasterxml.jackson.core.io. It is a subclass of JsonParseException used to describe cases where the parser encounters an unexpected end of source while still needing more content to finish syntax.

For example, input:

~~~json
{"orderId":"ORD-100","items":[1,2
~~~

can trigger JsonEOFException when the parser needs to read further to find the closing array or object delimiter.

You can catch the specific exception:

~~~java
import com.fasterxml.jackson.core.JsonParseException;
import com.fasterxml.jackson.core.io.JsonEOFException;

try {
    OrderRequest request = mapper.readValue(inputStream, OrderRequest.class);
} catch (JsonEOFException e) {
    // Source ended while JSON was still incomplete.
    log.warn("JSON input ended unexpectedly", e);
} catch (JsonParseException e) {
    // JSON is malformed in another way.
    log.warn("Malformed JSON", e);
}
~~~

JsonEOFException is a specific case of a parse error. Place the more specific catch before the more general one to handle each branch accurately.

In many applications, you do not need to catch JsonEOFException everywhere. You can let the error propagate to a central handling layer where the application classifies request or message errors. What matters is never swallowing the exception and treating a partially read object as complete data.

An abnormal EOF error does not mean the parser can always recover and continue reading afterward. For a single JSON document, once syntax is cut off mid-stream, the entire document usually must be treated as invalid and the producer asked to resend.

## 4. Distinguishing EOF from Malformed JSON Syntax

Abnormal EOF is one kind of parse error, but not all parse errors are caused by EOF.

Example of JSON with a missing comma:

~~~json
{
  "id": 1
  "name": "Linh"
}
~~~

The parser had enough bytes, yet the syntax is invalid due to a missing comma between properties.

Example of an invalid token:

~~~text
{"active": truX}
~~~

This is a token syntax error, not premature end of source.

You can classify errors at the exception level:

| Exception / Error Group | Common Meaning |
|---|---|
| JsonEOFException | Parser needed more data, but the source ended. |
| JsonParseException | Malformed JSON syntax, including many non-EOF errors. |
| JsonMappingException | JSON was parseable, yet cannot map to the target Java type or violates mapping rules. |
| IOException | Error reading source, file, socket, or stream; may not be a JSON syntax error. |

JsonProcessingException is the high-level exception group commonly used for JSON processing errors in Jackson Databind. JsonParseException and JsonMappingException are specific branches of this hierarchy. IOException also covers underlying data-source I/O failures.

Do not classify every IOException as truncated JSON. For example, a socket might throw SocketTimeoutException or another connection error before the parser reaches EOF. Inspect the root exception and nested causes.

## 5. Error Location Helps Find Where the Document Was Truncated

Jackson normally attaches a JsonLocation to parse errors. The location can include:

- Byte offset in the source.
- Character offset if the parser works on a character source.
- Line number.
- Column number.

Example logging location:

~~~java
catch (JsonParseException e) {
    JsonLocation location = e.getLocation();

    if (location != null) {
        log.warn(
            "JSON error at line {}, column {}, byte offset {}",
            location.getLineNr(),
            location.getColumnNr(),
            location.getByteOffset()
        );
    }

    throw e;
}
~~~

Availability and exact values of offsets depend on parser type and input source. When reading from a Reader, byte offset may not hold a useful value; line and column are usually more relevant. When reading from an InputStream, byte offset helps pinpoint the position in the payload.

Location information helps to:

- Identify where the parser stopped.
- Correlate with transport logs or source files.
- Locate a truncated record in a batch import.
- Return positional errors to internal tooling.

Avoid putting raw sensitive payloads into logs just to diagnose EOF. Log error type, location, correlation ID, and relevant source info; if payloads must be retained for investigation, apply your system's data-protection policies.

## 6. Reading One JSON Object and Confirming the Whole Source Was Consumed

At the Databind layer, readValue() may deserialize the first root value. If the contract requires exactly one JSON document, the application must confirm no other tokens follow the root.

You can enable FAIL_ON_TRAILING_TOKENS:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
    .build();

OrderRequest request =
    strictMapper.readValue(inputStream, OrderRequest.class);
~~~

This feature checks for remaining tokens after the root value has been deserialized. It catches a second JSON value placed after the first object.

Example:

~~~text
{"orderId":"ORD-100"} {"orderId":"ORD-101"}
~~~

If you only read the first root without checking trailing tokens, the application might silently ignore the second object. With the feature enabled, leftover data fails the read.

Distinguish two issues:

- JSON cut off mid-structure: parser hits abnormal EOF and throws a parse error.
- Complete root JSON followed by another root value: the first document is valid, yet input violates a single-root contract; FAIL_ON_TRAILING_TOKENS catches the trailing tokens.

Whitespace after the root is valid and is not considered a trailing token.

## 7. Reading Manually with JsonParser and Checking the Final Token

When using the Streaming API directly, the application can verify structure token by token. If exactly one root value is needed, after finishing the root, ask the parser to read onward and verify a valid EOF.

Illustrative example for an object:

~~~java
try (JsonParser parser = factory.createParser(inputStream)) {
    JsonToken first = parser.nextToken();

    if (first != JsonToken.START_OBJECT) {
        throw new IllegalArgumentException("Expected one JSON object");
    }

    // Read and process the entire object.
    while (parser.nextToken() != JsonToken.END_OBJECT) {
        // Handle fields/values according to schema.
    }

    // Read further to check for tokens outside the root.
    JsonToken trailing = parser.nextToken();

    if (trailing != null) {
        throw new IllegalArgumentException("Unexpected data after root object");
    }
}
~~~

The example above assumes the parser read a flat object and the loop properly handles all nested structures. In production code, do not use this simple loop to skip nested objects or arrays; track depth or use an appropriate subtree-reading API.

A less error-prone approach when mapping objects to DTOs is using ObjectReader with FAIL_ON_TRAILING_TOKENS. When manual streaming is needed, ensure the parser consumes the entire root structure before checking the next token.

If the parser throws JsonEOFException inside the loop, the document is incomplete. If the parser returns null after a complete root, the source ended syntactically cleanly. If it returns a non-null token, there is extra content after the root.

## 8. Distinguishing a Truncated Document from a Source Ending Right After a Valid Root

This is an important limitation of parsers: Jackson can only validate the syntax of the bytes it received. It cannot know whether the producer intended to send more data if the received document is already complete.

For example, the source ends after:

~~~json
{"orderId":"ORD-100"}
~~~

This is a valid JSON document. If the producer intended to send an additional field yet the connection closed after the closing brace, the parser cannot know that intent. As far as JSON is concerned, the object is complete.

If the protocol must guarantee the full payload was transmitted according to expected size or content, transport-level framing or metadata is required:

- Content-Length or protocol-defined frame length.
- Chunked transfer framing and valid message termination.
- Message envelope with a final field or completion status.
- Checksum or signature over the entire payload.
- Sequence numbers and message-queue acknowledgements.
- Record length in binary protocols or length-prefixed streams.

Do not treat "Jackson parsed successfully" as sole proof that transmission was not truncated. It only proves the received data forms a valid JSON document.

Conversely, if the parser throws an error due to a missing closing brace or incomplete token, that is direct evidence the received content does not form a complete JSON document.

## 9. Checking Content-Length and Source Reading Errors

In HTTP, the transport layer or framework usually manages reading the body and verifying framing. If a request declares a Content-Length larger than the bytes actually received, the HTTP layer may detect the error before or during Jackson parsing.

However, how the error surfaces depends on the server, HTTP client, proxy, and how the body is exposed to the application. You may see:

- IOException from the stream.
- Client disconnect or connection reset.
- HTTP server framing error.
- JsonEOFException if Jackson receives a stream ending while JSON is still unfinished.

When using an InputStream from a file, also check file size or metadata if the ingestion pipeline has an expected length. For streams without a declared length, rely on protocol framing or JSON structure to determine completion.

Example checking file size before parsing:

~~~java
long actualSize = Files.size(path);

if (expectedSize >= 0 && actualSize != expectedSize) {
    throw new IOException("Input file size does not match expected size");
}

try (InputStream input = Files.newInputStream(path)) {
    OrderRequest request = mapper.readValue(input, OrderRequest.class);
}
~~~

expectedSize must come from trustworthy metadata from the file-generation process. If metadata and file were written by a faulty process, add a checksum or commit protocol to verify integrity.

Do not manually count bytes from an InputStream and then re-read the same stream without buffering or rewind support. Any size measurement must happen on an independently inspectable source or inside a byte-counting wrapper from the start.

## 10. Reading Multiple Records in One Stream

Some systems intentionally transmit multiple JSON values back to back instead of a root array. In that case, valid EOF must be evaluated per record boundary.

Three common framing formats exist:

| Data Format | Structure |
|---|---|
| JSON array | One root array containing multiple elements. |
| NDJSON / JSON Lines | Each line is an independent JSON document. |
| Root-value sequence | Multiple JSON root values read sequentially per an agreed protocol. |

For a JSON array, the parser considers the document complete only when END_ARRAY is reached and all outer structures are closed.

For NDJSON, each line has its own boundary. A truncated final line must be treated as a faulty record; the file ending should never automatically excuse that line.

For a root-value sequence, Jackson can read each value using MappingIterator:

~~~java
ObjectReader reader = mapper.readerFor(Event.class);

try (MappingIterator<Event> events = reader.readValues(inputStream)) {
    while (events.hasNextValue()) {
        Event event = events.nextValue();
        process(event);
    }
}
~~~

If a record in the sequence is cut off mid-way, reading that record throws a parse/EOF error. The application must decide whether to abort the stream, quarantine the record, or ask the producer to resend. Do not continue parsing from an indeterminate position if the parser cannot recover a trustworthy boundary.

For systems requiring per-record recovery, NDJSON or length-prefixed framing usually isolates errors better than an unframed sequence of root values.

## 11. Reading NDJSON Line by Line and Handling the Final Line

A simple implementation reads line by line and parses each line as a separate JSON document:

~~~java
try (BufferedReader input = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    long lineNumber = 0;

    while ((line = input.readLine()) != null) {
        lineNumber++;

        if (line.isBlank()) {
            continue;
        }

        try {
            Event event = mapper.readValue(line, Event.class);
            process(event);
        } catch (JsonProcessingException e) {
            log.warn("Invalid JSON record at line {}", lineNumber, e);
            throw e;
        }
    }
}
~~~

If the last line contains an unclosed object, Jackson fails on that line. If the last line is a complete object, it is syntactically valid NDJSON even if the file ends right after it.

If the application must detect missing trailing lines caused by an incomplete file write, add a protocol outside JSON: temporary file with atomic rename, completion marker, expected record count, checksum, or manifest. Missing records cannot be inferred solely from a complete final JSON line.

NDJSON allows one JSON document per line; do not automatically permit a single line to hold multiple root values unless the contract specifies it. You can enable FAIL_ON_TRAILING_TOKENS on the mapper/reader parsing each line.

## 12. Handling Exceptions at the Right Boundary

Do not catch JsonEOFException at every layer and convert it to null or a default object. Doing so can let malformed payloads enter business logic as if they were valid.

One clean organization classifies errors at the adapter layer:

~~~java
public OrderRequest parseRequest(InputStream input) throws IOException {
    try {
        return strictReader.readValue(input);
    } catch (JsonEOFException e) {
        throw new InvalidPayloadException(
            "JSON document ended before its structure was complete",
            e
        );
    } catch (JsonParseException e) {
        throw new InvalidPayloadException(
            "JSON syntax is invalid",
            e
        );
    }
}
~~~

InvalidPayloadException is an application-specific exception that should be defined separately. In an HTTP application, the adapter can map it to a 400 Bad Request response. In a message queue consumer, the adapter can mark the message failed, route it to a dead-letter queue, or request a retry depending on error type and system policy.

Distinguish retryable errors from non-retryable errors:

- Malformed JSON sent by a producer normally will not fix itself on retrying the same payload.
- Connection reset or timeout may be transient; the producer might retransmit the full message.
- A file currently being written might become valid once the producer finishes; consumers should wait for a completion signal rather than parsing uncommitted files.
- Schema mismatch or mapping errors may require fixing the producer or consumer version.

Never retry a payload known to have invalid JSON syntax indefinitely. Record the error code, message source, and correlation ID to support investigation.

## 13. Do Not Treat Partially Parsed Data as a Valid Document

When the parser has read several fields before hitting EOF, those values do not mean the whole request is valid.

Example:

~~~json
{
  "orderId": "ORD-100",
  "customer": {
    "id": "CUS-17"
  },
  "items": [
    {"sku": "BOOK-01", "quantity": 2},
~~~

The application may have seen orderId and customer before the error occurred in the items array. Do not create or save an order from partial fields if the contract requires the complete document.

With databinding, readValue() normally does not return a completed DTO when the parser throws mid-bind. With manual streaming, code might already execute side effects on earlier tokens; therefore, design transactions or staging:

1. Parse and validate the entire document.
2. Hold data temporarily in memory or a staging area.
3. Commit side effects only after the root completes and all required validations succeed.

When processing independent records in a large stream, you can commit after each complete and valid record, provided record boundaries are explicit.

## 14. Testing EOF and Invalid Source Termination

Tests should cover at least these scenarios:

- Complete object.
- Complete array.
- Object missing closing brace.
- Array missing closing bracket.
- String missing closing quote.
- Number with incomplete fractional or exponent part.
- Complete root with a second token.
- Complete root followed by whitespace.
- I/O error from source.

JUnit example:

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.io.JsonEOFException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import org.junit.jupiter.api.Test;

class TruncatedJsonTest {

    record OrderRequest(String orderId) {}

    private final ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .build();

    @Test
    void acceptsCompleteDocument() {
        assertDoesNotThrow(() ->
            mapper.readValue("{\"orderId\":\"ORD-100\"}", OrderRequest.class)
        );
    }

    @Test
    void acceptsWhitespaceAfterCompleteDocument() {
        assertDoesNotThrow(() ->
            mapper.readValue("{\"orderId\":\"ORD-100\"} \n\t", OrderRequest.class)
        );
    }

    @Test
    void rejectsObjectMissingClosingBrace() {
        assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue("{\"orderId\":\"ORD-100\"", OrderRequest.class)
        );
    }

    @Test
    void rejectsUnterminatedString() {
        assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue("{\"orderId\":\"ORD-100}", OrderRequest.class)
        );
    }

    @Test
    void rejectsSecondRootValue() {
        assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(
                "{\"orderId\":\"ORD-100\"} true",
                OrderRequest.class
            )
        );
    }
}
~~~

You can use JsonEOFException.class in assertThrows if the test targets a specific Jackson version and input confirmed to produce that exception. Using JsonProcessingException.class is better when you only want to assert invalid input without coupling to a detailed subclass.

Tests should run against the project's actual Jackson version. Exact exceptions and error messages can vary by parser version, source type, and EOF position.

## 15. Notes When Reading from Asynchronous or Non-Blocking Sources

In applications with a non-blocking parser, not having more bytes at a given moment does not mean the source has ended. The parser may need to wait for subsequent data rather than reporting EOF.

With non-blocking parsing, distinguish these states:

- Parser needs more input (NOT_AVAILABLE in the corresponding API).
- Source has genuinely ended.
- JSON document is complete.
- JSON document was truncated when source end was signaled.

Do not call endOfInput() merely because the current buffer ran out of data. Only call it when the transport or producer confirms no more bytes will arrive. Signaling end-of-input prematurely causes the parser to interpret the missing JSON as a truncated document.

Conversely, failing to signal end-of-input when the source has ended leaves the parser waiting for more data and prevents the application from detecting an incomplete document.

For asynchronous/non-blocking parsers, follow the exact feeder and parser lifecycle of your Jackson version. Completion confirmation belongs at the transport management layer, which knows for sure whether the source still has data or has terminated.

## 16. A Reliable JSON Stream Processing Workflow

A data-reading pipeline can be structured as follows:

~~~text
Data source
  |
  v
Transport / framing
  |  - determine message start/end
  |  - check length or completion status if available
  v
Jackson JsonParser / ObjectReader
  |  - parse tokens
  |  - detect abnormal EOF
  |  - check trailing tokens if only one root is allowed
  v
Mapping / validation
  |  - verify types and value ranges
  |  - never use partially parsed objects
  v
Business commit
~~~

Key steps:

1. Identify whether the protocol is a single JSON document, an array, NDJSON, or a multi-root sequence.
2. Ensure transport has delivered the full message according to its framing.
3. Read the document completely with a parser or ObjectReader.
4. Handle JsonEOFException as an incomplete document.
5. Distinguish parse errors from source IOExceptions.
6. Check for trailing tokens if the contract permits only one root value.
7. Perform side effects only after the record/document is complete and valid.

## Conclusion

EOF is valid only when the parser has finished reading a JSON root value and any remainder is whitespace. If the source ends while an object, array, string, number, or literal is still unfinished, Jackson throws a parse error, often identifiable via JsonEOFException. JsonParseException also covers other syntax errors, whereas IOException may stem from transport or file issues.

Consume the parser through to the end of the document, check trailing tokens when the contract allows only one root, log JsonLocation for diagnostics, and distinguish syntax errors from I/O errors. For multi-record streams, define framing clearly; for asynchronous sources, signal end-of-input only when transport confirms data has genuinely ended. Never use objects or side effects produced from partially parsed data as a valid document.
