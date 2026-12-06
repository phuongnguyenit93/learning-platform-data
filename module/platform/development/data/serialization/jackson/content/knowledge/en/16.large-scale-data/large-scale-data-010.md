# Role of the Non-Blocking Parser and How to Feed More Input

When reading JSON from a small file or a regular `InputStream`, an application typically calls `ObjectMapper.readValue()` or uses `JsonParser.nextToken()` until the end of data. In these APIs, read operations may have to wait for the source to supply more bytes. That works well for many programs, but may be unsuitable for servers or network applications that must keep processing other work while input data has not fully arrived yet.

Jackson Core provides a **non-blocking parser** to parse JSON incrementally as chunks of data are fed into it. When the parser has consumed all currently available bytes but does not yet have enough data to produce the next token, it returns `JsonToken.NOT_AVAILABLE`. The application can pause parsing, return to the event loop or handle other tasks, and feed more bytes when they arrive.

A key point is that the non-blocking parser does not open network connections itself, does not spawn threads, and does not pull additional data on its own. The application is responsible for receiving bytes from the external source and feeding them to the parser through an **input feeder**.

## 1. Why Is a Non-Blocking Parser Needed?

In normal blocking reading, the parser pulls data from an `InputStream` or `Reader`. If the stream does not yet have the next byte, the read call may wait. In a simple sequential flow, this waiting is not an issue. However, in a server handling many concurrent connections, keeping a thread blocked just waiting for data can reduce the capacity to serve other connections.

Non-blocking parsing fits models where the data source already has a mechanism to notify when new bytes arrive, such as:

- A network server's event loop.
- Asynchronous socket connections.
- A streaming protocol delivering payloads in multiple chunks.
- Reactive pipelines or callbacks receiving data buffers.
- Applications handling many connections without wanting each connection to hold a thread just waiting for input.

The processing flow can be visualized as follows:

```text
Data source / socket / event loop
             │
             │ byte chunk received
             ▼
       ByteArrayFeeder
             │ feedInput(...)
             ▼
       JsonParser
             │ nextToken()
             ▼
   Complete JSON tokens
             │
             ├── Token available: handle token and continue parsing
             │
             └── NOT_AVAILABLE: more bytes needed
                         │
                         ▼
                 return to wait for source
```

The parser preserves parsing state between input feeds. For instance, a chunk may end in the middle of a field name, inside a string, or inside a number. The parser does not emit a complete token for insufficient data; when the next chunk is fed, it resumes parsing from its prior state.

## 2. How Do Blocking and Non-Blocking Parsers Differ?

| Characteristic | Blocking parser | Non-blocking parser |
| --- | --- | --- |
| Data source | Usually reads directly from `InputStream`/`Reader` | Application feeds chunks via a feeder |
| When bytes are insufficient | Read call may wait on the source | `nextToken()` returns `JsonToken.NOT_AVAILABLE` |
| Who fetches more data? | Parser reads from the stream | Application receives data and calls the feeder |
| State management | Parser maintains state while reading | Parser maintains state across multiple feeds |
| Event loop integration | Can block the thread if source is not ready | Better suited because parser yields control when more bytes are needed |
| Complexity | Simpler | Must manage chunks, feeder, and end-of-input state |

Streaming API and non-blocking API are not two names for the same thing either. A blocking `JsonParser` is still a streaming parser because it emits tokens sequentially rather than building the entire JSON tree. A non-blocking parser also emits tokens sequentially, but can pause when data is insufficient and ask the application to feed more input.

## 3. Core Jackson APIs

For byte input, the commonly used components are:

| API | Role |
| --- | --- |
| `JsonFactory.createNonBlockingByteArrayParser()` | Creates a non-blocking parser accepting data as byte arrays. |
| `JsonParser.getNonBlockingInputFeeder()` | Obtains the feeder to supply data to the parser. |
| `ByteArrayFeeder` | Feeder accepting `byte[]` along with start and end indices. |
| `ByteArrayFeeder.needMoreInput()` | Indicates whether the parser is ready to accept more input. |
| `ByteArrayFeeder.feedInput(byte[], start, end)` | Feeds a slice of bytes to the parser; `end` is the exclusive end index. |
| `ByteArrayFeeder.endOfInput()` | Signals that no more bytes will be fed. |
| `JsonToken.NOT_AVAILABLE` | Signals the parser cannot yet produce the next token because more input is needed. |

`ByteArrayFeeder` lives in the `com.fasterxml.jackson.core.async` package. `JsonToken` and `JsonParser` live in `com.fasterxml.jackson.core`.

Non-blocking parsing over byte arrays is supported in Jackson Core 2.x. Newer versions also provide APIs working with `ByteBuffer`; corresponding feeder names and buffer-feeding methods differ from `ByteArrayFeeder`. Check the API of your Jackson version before choosing a specific overload.

## 4. Creating a Non-Blocking Parser and Obtaining the Feeder

Initialization example:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.async.ByteArrayFeeder;

JsonFactory factory = new JsonFactory();
JsonParser parser = factory.createNonBlockingByteArrayParser();

ByteArrayFeeder feeder = (ByteArrayFeeder) parser.getNonBlockingInputFeeder();
```

The parser is created without needing the entire JSON upfront. The feeder is the entry point for the application to push bytes in later.

Do not create a new parser for each chunk. Keep the same parser and feeder throughout a single JSON document or input unit being processed. Creating a new parser per chunk loses state such as which object it is inside, which string is being read, and which tokens have already been seen.

## 5. Feeding Data with feedInput()

When the source provides a byte chunk, the application checks whether the feeder is ready to accept input:

```java
if (feeder.needMoreInput()) {
    feeder.feedInput(chunk, 0, chunk.length);
}
```

`feedInput(data, start, end)` takes a range within the byte array. `start` is the first index supplied; `end` is the index immediately after the last byte (exclusive).

For example, if a buffer has 1024 bytes but the current read only received 300 bytes:

```java
feeder.feedInput(buffer, 0, 300);
```

Do not feed another chunk before the feeder reports `needMoreInput()`. Before requesting more bytes, the parser must consume the current input. Furthermore, do not modify or reuse the fed byte array region until the parser indicates it needs more input; the parser may still be referencing that data slice.

If a chunk is empty, there is no need to call `feedInput()` with length 0. Wait for the next chunk or signal end of input when the source truly ends.

## 6. Understanding JsonToken.NOT_AVAILABLE

With a non-blocking parser, `nextToken()` can return three important results:

- A token such as `START_OBJECT`, `FIELD_NAME`, `VALUE_STRING`, or `END_ARRAY`: the parser had enough bytes to form that token.
- `JsonToken.NOT_AVAILABLE`: the parser needs more bytes to continue. This is not a JSON data token and must not be treated as a value.
- `null`: the parser has reached the end of input after the application signaled end of input and all valid content has been processed.

Basic handling pattern:

```java
JsonToken token = parser.nextToken();

if (token == JsonToken.NOT_AVAILABLE) {
    // Pause current parse loop; wait for the application to feed more bytes.
} else if (token == null) {
    // Document/input has ended.
} else {
    // Process JSON token.
}
```

Do not treat `NOT_AVAILABLE` as a syntax error. It merely indicates that the currently available bytes are not yet enough to form the next token. Conversely, if the application has already called `endOfInput()` and the parser still cannot complete the JSON structure, that may indicate truncated input, and the parser will report an error upon finishing reading.

## 7. Loop for Parsing Available Tokens

After feeding a chunk, the application calls `nextToken()` repeatedly to retrieve all tokens that can be produced from the received data. When the parser returns `NOT_AVAILABLE`, the loop stops and waits for the next chunk.

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;

static void drainAvailableTokens(JsonParser parser) throws IOException {
    while (true) {
        JsonToken token = parser.nextToken();

        if (token == JsonToken.NOT_AVAILABLE) {
            return; // More input needed.
        }

        if (token == null) {
            return; // Input has ended.
        }

        handleToken(parser, token);
    }
}
```

`handleToken()` is the application's function for handling the current token, such as storing a field name, reading a string/number value, or managing object/array state. When the token is `FIELD_NAME`, retrieve the name via `parser.currentName()`. When the token is a value, use the appropriate method such as `getText()`, `getIntValue()`, or `getBooleanValue()`.

Importantly, only call `handleToken()` for real data tokens. `NOT_AVAILABLE` does not represent a JSON element and should not mutate business state.

## 8. Example: Feeding Chunks and Reading a Complete JSON

The following example illustrates the cycle of feeding byte chunks, reading all available tokens, and then signaling end of input. In a real application, these chunks might arrive from a socket callback or event loop; here we split an existing byte array into small pieces for easy observation.

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.async.ByteArrayFeeder;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

public class NonBlockingJsonExample {
    public static void main(String[] args) throws IOException {
        String json = "{\"id\":\"ORD-1\",\"items\":[1,2,3]}";
        byte[] input = json.getBytes(StandardCharsets.UTF_8);

        JsonFactory factory = new JsonFactory();
        try (JsonParser parser = factory.createNonBlockingByteArrayParser()) {
            ByteArrayFeeder feeder = (ByteArrayFeeder) parser.getNonBlockingInputFeeder();

            int chunkSize = 5;
            for (int offset = 0; offset < input.length; ) {
                int end = Math.min(offset + chunkSize, input.length);

                if (!feeder.needMoreInput()) {
                    throw new IllegalStateException(
                            "Parser has not consumed the previous chunk yet"
                    );
                }

                feeder.feedInput(input, offset, end);
                offset = end;

                drainAvailableTokens(parser);
            }

            // Explicitly signal that no more chunks will arrive.
            feeder.endOfInput();

            // Drain any remaining tokens after input ends.
            while (true) {
                JsonToken token = parser.nextToken();

                if (token == null) {
                    break;
                }

                if (token == JsonToken.NOT_AVAILABLE) {
                    throw new IOException(
                            "Parser still needs input after endOfInput was called"
                    );
                }

                handleToken(parser, token);
            }
        }
    }

    private static void drainAvailableTokens(JsonParser parser) throws IOException {
        while (true) {
            JsonToken token = parser.nextToken();

            if (token == JsonToken.NOT_AVAILABLE || token == null) {
                return;
            }

            handleToken(parser, token);
        }
    }

    private static void handleToken(JsonParser parser, JsonToken token)
            throws IOException {
        switch (token) {
            case FIELD_NAME -> System.out.println("Field: " + parser.currentName());
            case VALUE_STRING -> System.out.println("String: " + parser.getText());
            case VALUE_NUMBER_INT, VALUE_NUMBER_FLOAT ->
                    System.out.println("Number: " + parser.getNumberValue());
            case VALUE_TRUE -> System.out.println("Boolean: true");
            case VALUE_FALSE -> System.out.println("Boolean: false");
            case VALUE_NULL -> System.out.println("Null");
            case START_OBJECT -> System.out.println("Start object");
            case END_OBJECT -> System.out.println("End object");
            case START_ARRAY -> System.out.println("Start array");
            case END_ARRAY -> System.out.println("End array");
            default -> System.out.println("Token: " + token);
        }
    }
}
```

This example uses modern Java switch expression syntax. If the project uses Java 8 or Java 11, replace the arrow switch with a traditional `switch` statement. The purpose of the example is to clarify control flow:

1. Split input into chunks.
2. Only feed a chunk when the feeder reports `needMoreInput()`.
3. After each feed, continuously read available tokens.
4. Stop when `NOT_AVAILABLE` is encountered.
5. When no more chunks remain, call `endOfInput()`.
6. Read until the parser returns `null`.

In an event-driven application, steps 1 and 2 happen inside the callback receiving data; the application does not need to wait synchronously for the next chunk.

## 9. Feeding More Input from a Callback or Event Loop

In a non-blocking network application, the parser and feeder are typically stored inside an object tied to the connection. When new bytes arrive, a callback feeds the bytes and invokes the parse method. When no bytes are available, the callback finishes and the event loop moves on to serve other connections.

Simple structural pattern:

```java
final class JsonConnectionState implements AutoCloseable {
    private final JsonParser parser;
    private final ByteArrayFeeder feeder;
    private boolean ended;

    JsonConnectionState(JsonFactory factory) throws IOException {
        this.parser = factory.createNonBlockingByteArrayParser();
        this.feeder = (ByteArrayFeeder) parser.getNonBlockingInputFeeder();
    }

    void onBytes(byte[] data, int length) throws IOException {
        if (ended) {
            throw new IllegalStateException("Input has already ended");
        }
        if (length == 0) {
            return;
        }
        if (!feeder.needMoreInput()) {
            throw new IllegalStateException("Parser must be drained before feeding more");
        }

        feeder.feedInput(data, 0, length);
        drainAvailableTokens(parser);
    }

    void onEndOfInput() throws IOException {
        if (ended) {
            return;
        }
        ended = true;
        feeder.endOfInput();

        while (true) {
            JsonToken token = parser.nextToken();
            if (token == null) {
                break;
            }
            if (token == JsonToken.NOT_AVAILABLE) {
                throw new IOException("Incomplete JSON when source ended");
            }
            handleToken(parser, token);
        }
    }

    @Override
    public void close() throws IOException {
        parser.close();
    }
}
```

The `drainAvailableTokens()` and `handleToken()` methods work as in the previous example. This is a structural skeleton; real applications need error handling, payload limits, connection state, and a mechanism to forward results to the business layer.

Never call `onBytes()` concurrently across multiple threads for the same parser. A parser is a stateful object progressing token by token; feeding and parsing must be serialized in the exact arrival order of bytes. One parser should be dedicated to one JSON stream.

## 10. The Parser Can Receive a Token Split Across Two Chunks

Chunks do not need to end on JSON boundaries. For example, the JSON string:

```json
{"message":"hello"}
```

could be split into:

```text
Chunk 1: {"mess
Chunk 2: age":"he
Chunk 3: llo"}
```

After chunk 1, the parser may have emitted `START_OBJECT` yet lack enough bytes to emit a complete `FIELD_NAME`. `nextToken()` returns `NOT_AVAILABLE`. After chunk 2, the parser may still need more bytes to finish the string value. When chunk 3 arrives, the parser can finish the value and the object.

Applications must never concatenate individual chunks into strings and assume each chunk is standalone JSON. Chunks are merely data transfer units; token and document boundaries are determined by the parser.

This is especially important for UTF-8. A Unicode character can span multiple bytes and be split across two chunks. The parser keeps the incomplete bytes and resumes once the remainder arrives. Do not decode each chunk independently into a `String` before feeding a byte parser, as that can corrupt characters split across chunks.

## 11. Ending Input with endOfInput()

The parser cannot know on its own that the current chunk is the final chunk unless the application notifies it. When the source has ended, call:

```java
feeder.endOfInput();
```

Then keep calling `nextToken()` so the parser emits all remaining tokens and eventually returns `null`.

`endOfInput()` does not mean the parser closes immediately. It informs the parser that no further bytes will be fed. The parser still needs to finish processing the bytes already received.

If JSON is truncated mid-way, for example:

```text
{"id":"ORD-1"
```

and the application calls `endOfInput()`, the parser will detect the unclosed structure when trying to read to the end. This is a truncated-input error, distinct from `NOT_AVAILABLE` while new chunks can still arrive.

Do not call `endOfInput()` after every chunk. Call it only once when the source truly signals EOF or the connection has finished the JSON payload.

## 12. Handling Multiple Documents or Protocol Framing

A non-blocking parser processes one JSON stream according to parser configuration. If the protocol transmits multiple consecutive JSON documents, the application must define document boundaries and an appropriate parser policy.

For instance, NDJSON uses newlines to separate each JSON document. The application can create a dedicated parser for each record after separating framing at the protocol layer, or organize parsers to match the requirements of the Jackson version and format. Never treat an arbitrary newline inside a JSON string as a document boundary; framing must follow NDJSON rules accurately, not naive newline byte scanning across payloads that may contain escapes/strings.

If the protocol uses length-prefixing, read the exact byte count of one frame, feed it to the parser, and end input for that frame. Framing is the transport protocol's responsibility; the JSON parser handles syntax and tokens inside the frame.

## 13. Non-Blocking Parser Does Not Make Everything Asynchronous Automatically

Some common misconceptions:

- **"The non-blocking parser reads sockets on its own."** Incorrect. The parser only analyzes bytes fed into it; the application or networking library receives bytes and calls the feeder.
- **"Using a non-blocking parser gives you a separate thread."** Incorrect. The parser does not spawn threads. The application decides callbacks, event loops, or executors.
- **"NOT_AVAILABLE means invalid JSON."** Incorrect. It usually just means more input is needed.
- **"Each chunk is a JSON document."** Incorrect. A chunk can end at any byte position.
- **"New chunks can be fed at any time."** Incorrect. Only feed when the feeder reports `needMoreInput()`.
- **"Feeding all chunks means JSON is complete."** Incorrect. You must call `endOfInput()` when the source ends and continue parsing until `null`.

The non-blocking parser is a useful component in asynchronous pipelines, yet overall system effectiveness also depends on how data is received, backpressure management, memory limits, and how results are handled.

## 14. Backpressure and Memory Management

If the source sends data faster than the parser or business layer processes it, the application needs backpressure. Do not keep queuing unbounded chunks just because the parser accepts incremental input.

Some principles:

- Only accept/feed the next chunk when the feeder is ready and the application has capacity to process it.
- Bound total payload size and chunk size.
- Do not retain every token or every object if only record-by-record processing is needed.
- For extremely long strings or numbers, configure appropriate reading limits for the Jackson version in use.
- When the business layer slows down, pause reading from the socket or ask upstream to slow down if the protocol supports it.
- When a connection is cancelled, close the parser and release connection state.

A non-blocking parser avoids blocking threads while waiting for bytes, but does not make large payloads consume less memory automatically. If the application retains the entire object graph after parsing, memory usage can still be very high.

## 15. When Should a Non-Blocking Parser Be Used?

| Scenario | Suitable choice |
| --- | --- |
| Reading a regular local file | Blocking `JsonParser` or `ObjectMapper` is simpler |
| Reading an HTTP body already provided as a blocking `InputStream` | Blocking parser is usually suitable |
| Server using an event loop where bytes arrive via callbacks | Non-blocking parser may be suitable |
| Data arriving in chunks from a reactive/network pipeline | Non-blocking parser if feeder and backpressure are properly integrated |
| Mapping a small complete JSON into a DTO | `ObjectMapper.readValue()` is usually simpler |
| Sequential token processing needed for partially arrived data | Non-blocking `JsonParser` |
| Large payload with a blocking source and no event loop needed | Blocking streaming parser still saves memory |

Do not choose non-blocking solely because a payload is large. A blocking streaming parser can also process large data without building the full JSON tree. The main benefit of the non-blocking parser is its ability to yield control when insufficient input has arrived, fitting non-blocking I/O models.

## 16. Key Takeaways

- A non-blocking parser reads JSON incrementally from byte chunks fed by the application.
- `JsonFactory.createNonBlockingByteArrayParser()` creates a parser accepting data via `ByteArrayFeeder`.
- Only call `feedInput()` when `feeder.needMoreInput()` returns `true`.
- `JsonToken.NOT_AVAILABLE` means the parser needs more input; it is not a JSON token and not an error by default.
- After each chunk, call `nextToken()` to drain all available tokens until `NOT_AVAILABLE`.
- When the source truly ends, call `feeder.endOfInput()` once and read until the parser returns `null`.
- The parser preserves state across chunks; do not create a new parser per chunk and do not modify fed byte slices before the parser requests more input.
- The parser does not fetch data, spawn threads, or manage backpressure on its own; the application owns the byte source and scheduling.
- For regular files or blocking streams, a blocking streaming parser is usually simpler; non-blocking suits event loops and asynchronous data sources.

When integrating a non-blocking parser, clearly design the lifecycle of a JSON stream: create the parser once, feed chunks when the feeder is ready, process tokens until `NOT_AVAILABLE`, signal `endOfInput()` when the source finishes, and close the parser on completion or connection cancellation. That workflow parses JSON incrementally without holding a thread waiting for unarrived data.
