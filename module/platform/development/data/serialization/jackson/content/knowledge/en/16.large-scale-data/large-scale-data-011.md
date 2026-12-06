# Distinguishing Insufficient Input Data from Real Syntax Errors

When reading JSON from a network, a large file, or a stream split into multiple data packets, the parser may receive part of a document before the rest arrives. At that moment, the data on hand is not yet enough to conclude the document has invalid syntax.

Three states must be distinguished:

- **Insufficient data:** the source can still send more bytes or characters. An incomplete JSON string can become valid when the next part arrives.
- **Source ended while JSON is incomplete:** the source signals a true EOF while an object, array, string, or value has not finished. This is usually a truncated JSON error.
- **Real syntax error:** the parser has encountered a construct that cannot become valid JSON under current syntax and configuration, such as a missing value after a colon or a misplaced comma.

With Jackson, this distinction is especially important when using the Streaming API and the non-blocking parser. In non-blocking mode, `JsonToken.NOT_AVAILABLE` means the parser needs more input to continue; it is neither a syntax error nor a JSON value.

## 1. Partial Data Is Not Necessarily an Invalid JSON Document

Suppose the application receives JSON over a network chunk by chunk. The first chunk might contain:

~~~json
{"customer":{"name":"An"
~~~

The next chunk contains:

~~~json
,"age":25}}
~~~

Combining both parts produces a complete document:

~~~json
{
  "customer": {
    "name": "An",
    "age": 25
  }
}
~~~

If the parser is told that the first chunk is the entire document, it will report an error because the object is not closed. However, if the source is still open and the next chunk is coming, this is merely an insufficient-data state.

Chunk boundaries are produced by the network, file buffers, or transport mechanism. They do not necessarily align with JSON token boundaries. A chunk can end:
- In the middle of a property name.
- In the middle of a string.
- In the middle of an escape sequence.
- Between digits of a number.
- After a colon but before a value.
- Inside a nested object or array.

~~~mermaid
flowchart TD
    A[Receive a chunk] --> B[Parser reads currently available data]
    B --> C{Enough for next token?}
    C -->|No, source still open| D[Wait for more input]
    D --> A
    C -->|Valid token found| E[Continue parsing]
    E --> B
    C -->|Unrecoverable invalid structure| F[Syntax error]
    C -->|Source truly ended| G{Is document complete?}
    G -->|Yes| H[Normal completion]
    G -->|No| I[EOF / truncated JSON error]
~~~

The deciding factor is not how many chunks the parser has received. The deciding factor is whether the source is still capable of supplying data or has confirmed completion.

## 2. Three States to Distinguish

| State | Example of data received so far | What to do |
|---|---|---|
| Insufficient data, source still open | `{"name":"An"` | Wait for more input |
| Real EOF when structure is unclosed | `{"name":"An"` then source ends | Report truncated JSON or missing trailing data |
| Invalid syntax already in received part | `{"name": }` | Report parse error |

The first two rows have the exact same byte sequence at one point in time. They differ in source state:

- If the connection is still open, the parser must wait.
- If the transport confirms EOF, the parser must conclude the document has ended.
- If syntax is already invalid regardless of what follows, the parser can report an error even while the source remains open.

For example, `{"name": }` cannot be fixed by appending characters to the end of the document: after a colon, JSON requires a value, yet the parser encountered the closing brace of the object. Conversely, `{"name":"An"` can be valid if continued with `}`.

## 3. True EOF Differs from Chunk Boundaries

### 3.1. How Does InputStream Signal EOF?

With Java `InputStream`, a `read(byte[])` call can return fewer bytes than requested. That is normal and does not mean the document has ended.

EOF is represented by `-1` when no more bytes remain to read:

~~~java
int count;

while ((count = input.read(buffer)) != -1) {
    // Process the count bytes just received.
}
~~~

Never treat a read returning fewer bytes than the buffer size as EOF. For example, a buffer has 8192 bytes but `read()` only returns 300 bytes; the source may still have more data.

With Jackson's blocking parser, the parser itself requests more data from the `InputStream` when needed. The application usually only needs to pass a continuous stream:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Order order = mapper.readValue(input, Order.class);
}
~~~

Jackson does not treat each `InputStream.read()` returning a slice of data as a separate JSON document. It continues reading until the target value is mapped or an error/EOF occurs.

### 3.2. Do Not Parse Each Chunk as an Independent Document

A common design mistake is taking each packet/chunk and calling `readValue()` separately:

~~~java
// Wrong approach if chunk is only part of the same JSON document.
Order order = mapper.readValue(chunk, Order.class);
~~~

If the chunk ends mid-document, the parser receives a complete-looking yet truncated input and throws an error. The next chunk is not an independent document either, so it cannot be mapped separately.

For a JSON document transmitted in multiple parts:
- Maintain a single parser over a continuous source; or
- Use a non-blocking parser and feeder to feed each chunk to the same parser; or
- Accumulate data until a clear framing/document boundary is reached before parsing, if size permits.

Never concatenate different messages on your own unless the protocol specifies that they belong to the same document.

## 4. How Do Blocking and Non-Blocking Parsers Differ?

### 4.1. Blocking Parser

A blocking parser reads from an `InputStream` or `Reader`. When more data is needed, it asks the source to read further. If a read only gets part of a document, the parser keeps fetching data.

~~~java
JsonFactory factory = new JsonFactory();

try (InputStream input = socketInputStream;
     JsonParser parser = factory.createParser(input)) {

    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        handleToken(parser, token);
    }
}
~~~

In this example:
- The parser reads tokens from the same source.
- When more data is needed, the parser reads further.
- When the source returns EOF, the parser knows no more input remains.
- If the JSON is still incomplete, the parser may throw an unexpected end-of-input error.

The application does not need to distinguish individual stream byte reads. The blocking parser manages buffering and subsequent reads.

### 4.2. Non-Blocking Parser

A non-blocking parser is designed for cases where the application receives data chunk by chunk and does not want synchronous waiting inside the parser. The application feeds data through a feeder, then asks the parser to read available tokens.

In Jackson Core, a non-blocking parser can return `JsonToken.NOT_AVAILABLE`. This special token means the parser cannot produce the next token yet because more input is needed. It is not a token inside the JSON document.

| Result | Meaning |
|---|---|
| A normal `JsonToken` | Parser just read a token |
| `JsonToken.NOT_AVAILABLE` | More input needed to continue |
| `null` | Parser finished the document/source in its current state |
| Parse exception | Invalid data structure or EOF occurred while the document was incomplete |

Never pass `NOT_AVAILABLE` to business logic as though it were a JSON token. Stop the token-reading loop, wait for more input to be fed, and resume with the same parser.

## 5. Non-Blocking Parser Example with ByteArrayFeeder

Jackson Core provides `ByteArrayFeeder` to supply byte slices to the non-blocking byte-array parser.

The example below illustrates the parser lifecycle when the application receives chunks from an external source:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.async.ByteArrayFeeder;

import java.io.IOException;

public class IncrementalJsonReader {

    private final JsonParser parser;
    private final ByteArrayFeeder feeder;

    public IncrementalJsonReader() throws IOException {
        JsonFactory factory = new JsonFactory();
        this.parser = factory.createNonBlockingByteArrayParser();
        this.feeder = (ByteArrayFeeder) parser.getNonBlockingInputFeeder();
    }

    public void acceptChunk(byte[] bytes) throws IOException {
        if (!feeder.needMoreInput()) {
            throw new IllegalStateException(
                    "Parser still has unconsumed input"
            );
        }

        feeder.feedInput(bytes, 0, bytes.length);
        drainAvailableTokens();
    }

    public void endInput() throws IOException {
        if (!feeder.needMoreInput()) {
            throw new IllegalStateException(
                    "Parser still has unconsumed input"
            );
        }

        feeder.endOfInput();
        drainAvailableTokens();
    }

    private void drainAvailableTokens() throws IOException {
        JsonToken token;

        while ((token = parser.nextToken()) != null) {
            if (token == JsonToken.NOT_AVAILABLE) {
                // Parser needs the next chunk; this is not an error yet.
                return;
            }

            handleToken(parser, token);
        }
    }

    private void handleToken(JsonParser parser, JsonToken token)
            throws IOException {
        // Handle token according to the application's schema.
        System.out.println(token);
    }

    public void close() throws IOException {
        parser.close();
    }
}
~~~

Sequential usage:

~~~java
IncrementalJsonReader reader = new IncrementalJsonReader();

reader.acceptChunk("{\"name\":\"An\"".getBytes(StandardCharsets.UTF_8));

// Parser may emit some tokens then return NOT_AVAILABLE.

reader.acceptChunk(",\"age\":25}".getBytes(StandardCharsets.UTF_8));

// Feed the rest of the document.

reader.endInput();

// Only call endInput when transport confirms no more data will arrive.
reader.close();
~~~

This example focuses on feeding data. In a real application, manage the parser lifecycle with try-with-resources or an equivalent mechanism; ensure chunks are fed in the exact order and do not overwrite input not yet consumed by the parser.

`feeder.needMoreInput()` indicates whether the parser has consumed all currently fed input and is ready for the next chunk. Do not call `feedInput()` before the feeder requests more data.

### 5.1. When to Call endOfInput()?

`endOfInput()` is a notification that the data source has truly ended. This is completely different from merely finishing a single chunk.

- After a mid-stream chunk: feed the next data when the feeder requests it.
- After the final chunk: feed the last chunk and let the parser consume it; when the feeder needs more data and transport confirms EOF, call `endOfInput()`.
- After `endOfInput()`: keep draining the parser so it finalizes the document or throws an error if structures remain unclosed.

Calling `endOfInput()` too early causes the parser to treat the fed input as the entire document. Valid JSON split across multiple chunks may fail with unexpected EOF.

### 5.2. Do Not Use NOT_AVAILABLE as Proof of Invalid Data

A parser can return `NOT_AVAILABLE` multiple times within the same document depending on chunk boundaries. This is a normal state in incremental parsing.

For example:
- Chunk 1: `{"customer":`
- Chunk 2: `{"name":"An",`
- Chunk 3: `"age":25}}`

After chunk 1, the parser cannot yet read the value of `customer`.
After chunk 2, the parser can read part of the object but needs the next chunk to finish.
After chunk 3, the parser can complete the document.

Only when the source ends and the parser cannot finish can you conclude the document is truncated.

## 6. Identifying Real Syntax Errors

Some invalid constructs can be detected immediately when the parser hits a conflicting token.

### 6.1. Missing Value After a Colon

~~~json
{
  "name": ,
  "age": 25
}
~~~

After a colon, the parser expects a JSON value. A comma cannot start a value, so this is a syntax error.

### 6.2. Trailing Comma

~~~json
{
  "name": "An",
}
~~~

Standard JSON does not allow a trailing comma at the end of an object. Under strict default parser configuration, this structure causes a parse error. Jackson has a feature allowing trailing commas in some versions; if that feature is enabled, behavior can differ. Therefore, factor in parser configuration when determining accepted syntax.

### 6.3. String with an Invalid Escape

~~~json
{
  "message": "Hello\q"
}
~~~

`\q` is not a valid escape sequence in JSON. The parser can report an error immediately upon reading the invalid escape sequence.

### 6.4. Missing Comma Between Properties

~~~json
{
  "name": "An"
  "age": 25
}
~~~

After the value of `name`, the parser expects a comma or a closing brace. Encountering the next property name without a separator is a syntax error.

### 6.5. Trailing Data After a Document

~~~json
{"id":1} {"id":2}
~~~

These are two root-level JSON values. If the protocol requires exactly one JSON document, the application must check for trailing tokens after the root and reject data outside the document. If the protocol is a sequence of JSON values or NDJSON, multiple root values may be intentional; rely on the protocol's framing.

## 7. EOF While JSON Is Incomplete: Truncation Errors

A JSON prefix can wait for more data while the source is open. However, if the source has truly ended, the missing part will never arrive.

Unclosed object:

~~~json
{
  "name": "An"
~~~

Unclosed array:

~~~json
{
  "items": [1, 2, 3
}
~~~

Unclosed string:

~~~json
{
  "message": "hello
}
~~~

When `InputStream` returns `-1` or the non-blocking feeder receives `endOfInput()`, the parser knows the source is exhausted. If a structure is in a state needing more tokens, Jackson may throw `JsonEOFException` or a form of `JsonParseException` reporting unexpected end-of-input, depending on position and version.

This is a truncated input error, which can be caused by:
- A file being written only partially.
- A connection closing mid-document.
- The producer stopping before writing closing object/array brackets.
- Size limits or timeouts causing the transport layer to cut off the payload.
- The application calling `endOfInput()` before feeding all chunks.

Both the transport source and the feeding logic must be investigated, not just the JSON itself.

## 8. Distinguishing Parse Errors from I/O Errors and Timeouts

Not every failure while reading data is a syntax error.

| Situation | Typical error type | Interpretation |
|---|---|---|
| Misplaced comma encountered | `JsonParseException` | Invalid syntax |
| Unclosed string/object at true EOF | `JsonEOFException` or `JsonParseException` | Truncated input or premature end |
| Socket reset mid-document | `IOException`/`SocketException` | Transport error; payload may be incomplete |
| Waiting too long for the next chunk | I/O or transport timeout | Data not received within allowed time |
| Non-blocking parser returns `NOT_AVAILABLE` | Not an exception | More input must be fed |
| Valid JSON but field does not map to Java type | `JsonMappingException` | Data binding error |

Exception handling example:

~~~java
try (InputStream input = socket.getInputStream()) {
    Order order = mapper.readValue(input, Order.class);
    process(order);

} catch (JsonParseException e) {
    // Malformed JSON or truncated when parser received EOF.
    logParseError(e);

} catch (JsonMappingException e) {
    // JSON could not be mapped to the target Java type.
    logMappingError(e);

} catch (IOException e) {
    // Error reading source, socket, or file.
    logTransportOrFileError(e);
}
~~~

In Jackson, `JsonMappingException` and `JsonParseException` both belong to the JSON processing exception hierarchy. Specific catch order must follow the inheritance hierarchy of the version in use; if catching all `JsonProcessingException` instances, place the parent class catch after subclasses. Some I/O errors may be wrapped in JSON processing exceptions, so preserve the cause for investigation.

Do not turn every socket error into "invalid JSON." If a connection drops mid-way, the server may never have received the full document to determine final syntax.

## 9. Checking Location for Diagnostics

`JsonProcessingException` provides `getLocation()` to obtain a `JsonLocation`:

~~~java
try {
    Order order = mapper.readValue(input, Order.class);
} catch (JsonProcessingException e) {
    JsonLocation location = e.getLocation();

    System.err.println(e.getOriginalMessage());

    if (location != null) {
        System.err.println("Line: " + location.getLineNr());
        System.err.println("Column: " + location.getColumnNr());
        System.err.println("Byte offset: " + location.getByteOffset());
        System.err.println("Character offset: " + location.getCharOffset());
    }

    throw e;
}
~~~

For EOF errors, `location` is typically near the end of the data the parser received. For specific syntax errors, `location` points to where the parser detected the issue. This position is helpful, though it is not always the very first byte of the root cause.

For mapping errors into nested objects, `JsonMappingException` also provides `getPathReference()` to show the related property/index. Location and mapping path answer two different questions:
- Location: where in the stream was the error detected?
- Path: which branch/property was being mapped when the error occurred?

## 10. Chunk Boundaries Can Split Inside UTF-8 Characters

JSON sent over byte streams usually uses UTF-8. A Unicode character can be encoded using multiple bytes. Hence, a chunk boundary can fall between bytes of the same character.

If each chunk is converted independently into a `String` by calling `new String(chunk, UTF_8)`, the first chunk can end mid-character and produce replacement characters or corrupted data.

With Jackson's non-blocking byte-array parser, feed raw bytes in order to the same parser. The parser maintains decoding state across input boundaries internally:

~~~java
feeder.feedInput(buffer, 0, count);
~~~

If the application needs to decode separately into a `Reader`/`String`, use a `CharsetDecoder` that maintains state across decode calls instead of creating independent `String` objects from each byte array.

Do not confuse character-layer decode/encoding errors with JSON syntax errors. Both can prevent the parser from reading the document, but their causes and fixes differ.

## 11. JSON Document, JSON Sequence, and NDJSON

To distinguish insufficient input from real errors, you must know how the protocol defines document boundaries.

### 11.1. A Single JSON Document

An HTTP request body usually carries one JSON value. When the body ends, the parser knows input is finished. If the body ends mid-object, that is truncated JSON.

~~~json
{
  "event": "created",
  "id": 101
}
~~~

### 11.2. JSON Lines / NDJSON

NDJSON typically uses one JSON value per line. Each complete line is a separate record:

~~~text
{"id":1,"event":"created"}
{"id":2,"event":"updated"}
{"id":3,"event":"deleted"}
~~~

Here, newline is record-level framing per NDJSON conventions. If the last line is being received over a socket and does not yet have a newline, the application must know whether the protocol allows the final record to omit a trailing newline.

Do not treat an incomplete JSON line as an error solely because the current buffer does not yet contain a newline.

### 11.3. Large JSON Array

A JSON array is a single document:

~~~json
[
  {"id":1},
  {"id":2},
  {"id":3}
]
~~~

You cannot assume each packet containing part of the array is an independent document. Use a continuous parser or non-blocking feeder to process elements in order.

### 11.4. JSON Text Sequences

Some protocols use JSON Text Sequences per RFC 7464, with a record separator delimiting JSON texts. Detecting record boundaries differs from a JSON array and differs from NDJSON. The parser must be integrated with the protocol's exact framing.

## 12. How to Design a Safe Data-Receiving Loop

A pipeline receiving chunked JSON should have explicit source states:

~~~mermaid
stateDiagram-v2
    [*] --> Receiving
    Receiving --> Receiving: New chunk arrives
    Receiving --> Waiting: Parser needs more input
    Waiting --> Receiving: Next chunk arrives
    Receiving --> ParsingError: Invalid syntax
    Waiting --> Ended: Transport confirms EOF
    Receiving --> Ended: Transport confirms EOF
    Ended --> Complete: Parser finishes document
    Ended --> Truncated: Parser reports unexpected EOF
    ParsingError --> [*]
    Complete --> [*]
    Truncated --> [*]
~~~

Several principles:
1. Keep one parser for the same document when using incremental parsing.
2. Feed chunks in the exact order.
3. Only feed a new chunk when the feeder reports it is ready for input.
4. Treat `NOT_AVAILABLE` as needing more data.
5. Call `endOfInput()` only when the transport layer confirms EOF.
6. After EOF, keep draining the parser to detect whether the document is complete or truncated.
7. Distinguish `JsonParseException` from `IOException`/timeouts.
8. Set timeouts, total size limits, and depth limits so sources cannot hold parsers open indefinitely.

If the application receives multiple documents over the same connection, use framing to know when one document ends and the next begins. You cannot infer boundaries simply from a `read()` call returning fewer bytes.

## 13. An Example Testing the Three Cases

Suppose the expected JSON is:

~~~json
{"name":"An","age":25}
~~~

You can simulate the three cases with a blocking parser over each complete input.

### 13.1. Valid Input

~~~java
String valid = "{\"name\":\"An\",\"age\":25}";

Customer customer = mapper.readValue(valid, Customer.class);
~~~

The parser reads the full document and returns the object.

### 13.2. Truncated Input at EOF

~~~java
String truncated = "{\"name\":\"An\",\"age\":25";

assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue(truncated, Customer.class)
);
~~~

The input is treated as complete because the `String` ends. The parser cannot wait for more chunks and throws an EOF/parse error.

### 13.3. Syntactically Invalid Input

~~~java
String malformed = "{\"name\":,\"age\":25}";

assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue(malformed, Customer.class)
);
~~~

The parser encounters a comma where a value is required. The error can be detected before the source ends.

These tests only demonstrate behavior on three complete inputs. To test incremental parsing, feed the same JSON in multiple chunks to a non-blocking parser, verifying that the parser can return `NOT_AVAILABLE` between chunks and then complete after receiving the final part.

## 14. Practical Principles When Processing Large or Chunked JSON

- Do not treat a `read()` returning fewer bytes than the buffer as EOF.
- With a blocking parser, pass a continuous `InputStream` and let Jackson read more when needed.
- With a non-blocking parser, maintain the same parser/feeder across chunks.
- `JsonToken.NOT_AVAILABLE` means more input is needed, not invalid JSON.
- Call `feeder.endOfInput()` only when transport confirms no more data remains.
- Real EOF when an object, array, or string is unfinished typically causes an unexpected end-of-input error.
- Errors like a missing value after a colon or an invalid escape are syntax errors that cannot be cured by waiting for another chunk.
- Keep UTF-8 bytes intact across chunk boundaries; avoid decoding each chunk independently.
- Distinguish parse errors, mapping errors, I/O errors, and timeouts.
- Rely on protocol framing to identify a single document, a record, or a sequence.
- Bound payload size, timeouts, and data depth to protect the application.
- Log location, request ID, and root cause; avoid logging entire sensitive payloads.

When reading JSON in a stream, an incomplete input prefix is merely a waiting state if the source is still open and can send more. Syntax errors are identified when the parser hits invalid structure; EOF errors occur when the source has ended while the document remains unfinished. With Jackson's non-blocking parser, `NOT_AVAILABLE` signals a request for more data, whereas `endOfInput()` confirms true termination. Distinguishing these two signals properly helps applications handle large JSON and chunked data reliably.
