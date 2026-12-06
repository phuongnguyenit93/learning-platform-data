# Managing Parser and Data Source Lifecycles

The Jackson Streaming API reads JSON token by token via JsonParser. This fits large files, continuous data streams, or cases where the application only needs to process part of a payload without constructing an entire JsonNode tree or object graph in memory.

When streaming, two separate lifecycles must be managed:

- **Parser lifecycle:** the parser is created when reading begins, maintains token state during processing, and must be closed when finished or upon error.
- **Data source lifecycle:** InputStream, Reader, file, or HTTP body has its own owner. Closing the parser may simultaneously close the underlying source depending on configuration and how the parser was created.

Understanding this relationship helps avoid file/socket leaks, prematurely closing HTTP bodies, holding resources too long, or accidentally halting a pipeline that still needs the data source.

## 1. Where Does JsonParser Fit in the JSON Reading Flow?

JsonParser is Jackson Core's low-level API. It reads data and emits tokens in the order they appear in JSON. ObjectMapper/Databind can use a parser to map tokens into Java objects.

JSON example:

~~~json
{
  "id": 1001,
  "name": "An",
  "active": true,
  "tags": ["java", "jackson"]
}
~~~

The parser sequentially supplies the corresponding tokens:

~~~text
START_OBJECT
FIELD_NAME("id")
VALUE_NUMBER_INT(1001)
FIELD_NAME("name")
VALUE_STRING("An")
FIELD_NAME("active")
VALUE_TRUE
FIELD_NAME("tags")
START_ARRAY
VALUE_STRING("java")
VALUE_STRING("jackson")
END_ARRAY
END_OBJECT
~~~

General flow:

~~~text
File / InputStream / Reader
            |
            v
         JsonFactory
            |
            v
         JsonParser
            |
            +---- nextToken()
            |
            +---- read field/value
            |
            +---- skipChildren()
            |
            v
      process each record
            |
            v
        close parser
            |
            v
     release source per policy
~~~

JsonFactory creates parsers and can be reused. JsonParser is bound to a specific data source, holds reading state, and should not be used concurrently across multiple requests.

## 2. Creating Parsers from Different Source Types

Typically, retrieve JsonFactory from the ObjectMapper used by the application:

~~~java
JsonFactory factory = mapper.getFactory();
~~~

This lets parsers share the mapper's factory configuration, such as streaming-level features, symbol tables, and related settings.

### 2.1. Reading Directly from File

If Jackson can open and manage the file, create the parser from File:

~~~java
Path path = Path.of("data/orders.json");

try (JsonParser parser = mapper.getFactory()
        .createParser(path.toFile())) {
    // Read tokens and process data.
}
~~~

The parser is created for this file and closed when the try block ends. The file source opened by Jackson is managed alongside the parser's lifecycle.

This is a clean choice when the entire read operation belongs to the parser. There is no need to open a separate FileInputStream unless you specifically need stream-level control.

### 2.2. Reading from an Application-Opened InputStream

When the application opens a stream, the application is usually the source owner:

~~~java
try (InputStream input = Files.newInputStream(path);
     JsonParser parser = mapper.getFactory().createParser(input)) {

    parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);

    // Read and process data.
}
~~~

Try-with-resources closes resources in reverse declaration order:

1. Parser is closed first.
2. InputStream is closed second.

AUTO_CLOSE_SOURCE is disabled so the parser does not close the stream automatically. The application still closes the stream via the outer try-with-resources block.

This pattern is useful when the stream is also managed by another component or to ensure the exact layer that opened the stream is responsible for closing it.

### 2.3. Reading from Reader

If the source is already character-based, create a parser from Reader:

~~~java
try (Reader reader = Files.newBufferedReader(
         path, StandardCharsets.UTF_8);
     JsonParser parser = mapper.getFactory().createParser(reader)) {

    parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);

    // Read tokens.
}
~~~

The Reader must use the encoding matching the data. JSON is usually transferred as UTF-8; when creating a Reader manually, specify the charset explicitly instead of relying on the machine's default encoding.

### 2.4. Reading from String

For small JSON already in memory, create a parser from String:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(json)) {
    // Read tokens.
}
~~~

There is no external InputStream for the caller to close, yet the parser must still be closed to complete its lifecycle and free internal resources.

If the goal is simply mapping a small JSON document into a DTO, mapper.readValue(String, Type.class) or readTree(String) is usually simpler than managing a parser manually.

## 3. Parser Lifecycle: Create, Read, Finish, and Close

A parser typically goes through these steps:

1. Create the parser from JsonFactory and a data source.
2. Read the first token via nextToken().
3. Determine the JSON structure and process tokens.
4. Continue reading until the document or needed data is finished.
5. Close the parser on every execution path, including exceptions.

Example:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(file)) {
    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        // Process the current token.
    }
}
~~~

nextToken() returns the next token or null at the end of content. Never assume a file always starts with a JSON object; the first token can be START_ARRAY, START_OBJECT, or a scalar depending on the contract.

### 3.1. The Parser Is Stateful

JsonParser maintains the current position in the data source. Key methods:

| Method | Role |
|---|---|
| nextToken() | Advances to the next token |
| currentToken() | Gets the current token |
| currentName() | Gets the current field name when in field context |
| getText() | Gets the textual content of the current token |
| getIntValue()/getLongValue() | Reads integer values |
| getDecimalValue() | Reads numbers as BigDecimal |
| getBooleanValue() | Reads booleans |
| skipChildren() | Skips all content of a child object/array |
| getCurrentLocation() | Gets current position in the source |
| isClosed() | Checks whether the parser is already closed |
| close() | Closes the parser and applies the source-closing policy |

Value-retrieval methods must be called on appropriate tokens. For example, getIntValue() expects an integer token or a form the parser supports converting; calling it on FIELD_NAME or START_OBJECT raises an error.

### 3.2. Do Not Call nextToken() Arbitrarily

Every call to nextToken() advances the parser. If helper code calls it an extra time while the caller also advances, tokens or records can be skipped.

Array structure example:

~~~java
if (parser.nextToken() != JsonToken.START_ARRAY) {
    throw new IOException("Expected an array");
}

while (parser.nextToken() != JsonToken.END_ARRAY) {
    // Parser is at the start of an element.
    // Process the current element.
}
~~~

If the element is an object, the parser is at START_OBJECT. If the element is a scalar, the parser is at the corresponding scalar token.

Define explicitly which method is responsible for advancing the parser to the next token. This is particularly important when splitting reading code into multiple helpers.

## 4. Reading Individual Objects in a JSON Array

Applications often receive files containing a list of records:

~~~json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Binh"},
  {"id": 3, "name": "Chi"}
]
~~~

You can use JsonParser to read each object and have ObjectMapper map the current object to a DTO:

~~~java
public void processUsers(
    Path path,
    ObjectMapper mapper,
    Consumer<User> handler
) throws IOException {

    try (JsonParser parser = mapper.getFactory()
            .createParser(path.toFile())) {

        if (parser.nextToken() != JsonToken.START_ARRAY) {
            throw new IOException("Expected a JSON array");
        }

        while (parser.nextToken() != JsonToken.END_ARRAY) {
            User user = mapper.readValue(parser, User.class);
            handler.accept(user);
        }
    }
}
~~~

In the loop, nextToken() advances the parser to the start token of the next element. mapper.readValue(parser, User.class) reads the current element into a User. When the element is an object, databind consumes that object's structure; the loop then continues with the next token.

Benefits:

- No need to build a List<User> holding the entire file.
- Each record can be written to a database or processed immediately.
- Memory mainly depends on a single record and the parser buffers.
- Easy to stop early once needed data is found.

If the handler writes to a database, design appropriate batching/transactions. Streaming reduces memory, yet does not dictate commit, retry, or per-record error-handling strategies.

## 5. Using skipChildren() to Skip Unneeded Parts

When only some fields are needed, you do not need to map the entire object. The parser can skip a nested object or array via skipChildren().

Example:

~~~json
{
  "id": 1001,
  "debugPayload": {
    "large": ["many", "values"]
  },
  "status": "READY"
}
~~~

If debugPayload is not needed:

~~~java
while (parser.nextToken() != JsonToken.END_OBJECT) {
    if (parser.currentToken() != JsonToken.FIELD_NAME) {
        throw new IOException("Expected a field name");
    }

    String fieldName = parser.currentName();
    JsonToken valueToken = parser.nextToken();

    if ("id".equals(fieldName)) {
        long id = parser.getLongValue();
    } else if ("status".equals(fieldName)) {
        String status = parser.getValueAsString();
    } else {
        parser.skipChildren();
    }
}
~~~

skipChildren() is useful when the current value is START_OBJECT or START_ARRAY. For scalars, there is no subtree to skip.

When writing a manual parser, keep token state aligned. When skipping a field, skipChildren() moves the parser to the subtree's closing token; the outer loop calls nextToken() to continue.

## 6. Who Owns the Parser and Who Owns the Data Source?

There are two separate resources:

- Whichever code creates JsonParser is responsible for closing the parser.
- Whichever component opens InputStream/Reader or receives ownership by contract is responsible for closing the source.

You can choose one of two main models:

### 6.1. Parser Owns the Source

Used when the parser is created from a File or when the caller transfers stream-closing ownership to the parser.

~~~java
try (JsonParser parser = mapper.getFactory().createParser(file)) {
    // Parser reads the file.
}
~~~

When the parser closes, the source managed by Jackson closes along with the parser lifecycle.

For a caller-supplied InputStream, AUTO_CLOSE_SOURCE is enabled by default in Jackson 2.x. Consequently, closing the parser usually also closes the underlying stream. When adopting this ownership transfer model, the caller must not use the stream after the parser finishes.

### 6.2. Caller Owns the Source

Used when the application needs control over the stream:

~~~java
try (InputStream input = openInput();
     JsonParser parser = mapper.getFactory().createParser(input)) {

    parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);
    readDocument(parser);
}
~~~

The parser closes first without closing input. The caller closes input afterward.

This fits when the source belongs to a larger pipeline, a wrapper, or an external resource-management component.

### 6.3. Do Not Skip Closing the Parser When Keeping the Source Open

Disabling AUTO_CLOSE_SOURCE only changes whether the underlying source is closed. It does not remove the responsibility to close the parser.

The parser may hold buffers, reading state, and internal resources. Close the parser when finished even if the stream stays open for the caller.

Likewise, do not let the parser outlive its data source. If the caller closes the stream before the parser finishes, subsequent reads will fail.

## 7. AUTO_CLOSE_SOURCE and Source-Closing Configuration

Jackson 2.x provides JsonParser.Feature.AUTO_CLOSE_SOURCE. This feature enables closing the underlying InputStream or Reader when the parser closes.

~~~java
JsonParser parser = mapper.getFactory().createParser(input);

parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);
~~~

You can configure it at the JsonFactory level in versions supporting StreamReadFeature:

~~~java
JsonFactory factory = JsonFactory.builder()
    .disable(StreamReadFeature.AUTO_CLOSE_SOURCE)
    .build();
~~~

Then create the mapper or parser using that factory:

~~~java
ObjectMapper mapper = new ObjectMapper(factory);
~~~

Points to keep in mind:

- The feature on the parser/factory determines behavior when the parser closes.
- Creating a parser from File may mark the source as Jackson-managed; Jackson closes resources it opened itself.
- Externally supplied InputStream/Reader instances may be closed by default under AUTO_CLOSE_SOURCE.
- Disabling the feature does not make the parser close the source after reading; the caller must close the source.
- Do not mutate a shared factory's settings per request. If a different policy is needed, create a separately configured factory/mapper or configure the specific parser instance before use.

StreamReadFeature is a newer configuration API than JsonParser.Feature in certain Jackson 2 releases. Use the API matching your project's dependency version and avoid mixing examples across versions without checking compilation.

## 8. Reading Part of the Data and Stopping Early

You can stop the parser once the target record is found:

~~~java
public Optional<User> findUser(Path path, long targetId)
        throws IOException {

    try (JsonParser parser = mapper.getFactory()
            .createParser(path.toFile())) {

        if (parser.nextToken() != JsonToken.START_ARRAY) {
            throw new IOException("Expected array");
        }

        while (parser.nextToken() != JsonToken.END_ARRAY) {
            User user = mapper.readValue(parser, User.class);

            if (user.id() == targetId) {
                return Optional.of(user);
            }
        }

        return Optional.empty();
    }
}
~~~

When returning from inside try-with-resources, the parser is still closed. The file source managed by the parser is also terminated per the closing policy.

Stopping early saves time and I/O, though it does not validate the remainder of the JSON. If the application must ensure the whole document is valid, read to the end or perform a separate validation step.

If stopping in the middle of a record or subtree, do not reuse the parser as if it stood on a record boundary. To continue, you must know the exact current token state and remaining structure.

## 9. Handling Errors During Reading

Errors can occur when:

- The file does not exist or cannot be read.
- The stream is closed externally.
- JSON has syntax errors or is cut off mid-way.
- A token's type does not match what the reading code expects.
- A DTO deserializer throws an error.
- The record consumer/handler fails.
- The data source drops or hits a network timeout.

Try-with-resources ensures the parser is closed when exceptions occur:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(input)) {
    readRecords(parser);
} catch (JsonProcessingException ex) {
    throw new InvalidImportFileException(
        "The JSON document is invalid",
        ex
    );
} catch (IOException ex) {
    throw new ImportReadException(
        "Could not read the input source",
        ex
    );
}
~~~

JsonProcessingException represents JSON processing failures, while IOException can represent I/O errors. Depending on API and version, these exceptions have inheritance relationships; order catch blocks from specific to general when separate handling is needed.

Do not catch Exception and silently ignore it. If a record fails, decide explicitly:

- Abort the entire import.
- Log the record error and continue with subsequent records if the parser remains in a recoverable state.
- Route the faulty payload to quarantine for reprocessing.
- Roll back processed batches/transactions.

Not all parse errors are recoverable. Malformed JSON in the middle of an object can prevent the parser from safely finding the next record boundary. Do not try to hunt for the next string by discarding random bytes.

## 10. Framework-Managed Data Sources

Not every stream is opened by application code. In HTTP, frameworks commonly control the body's lifecycle.

### 10.1. Spring MVC and Servlet InputStream

In Spring MVC, HttpMessageConverter usually reads the request body and closes/completes the conversion lifecycle according to framework mechanics. Standard controllers should accept DTOs via @RequestBody.

If a filter or adapter needs to read the raw body, adhere to the Servlet API contract and any wrapper in use. When passing HttpServletRequest.getInputStream() into JsonParser, decide whether the parser is permitted to close the stream.

Example where the parser does not close a container-managed stream:

~~~java
JsonParser parser = mapper.getFactory()
    .createParser(request.getInputStream());

parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);

try (parser) {
    // Read data according to the filter/adapter contract.
}
~~~

Do not close the request stream inside a controller if the framework still needs to process the request. Once a request body has been consumed, you also cannot assume another controller or converter can re-read it from the start.

### 10.2. Spring WebFlux and DataBuffer

WebFlux uses DataBuffer and codecs inside a reactive pipeline. Buffers may be reference-counted and must be released at the right moment.

Do not convert a DataBuffer to an InputStream and close it arbitrarily if the pipeline still uses the buffer. When writing a custom decoder, adhere to DataBuffer allocation/release contracts and handle both errors and cancellation.

For normal flows, letting Spring-managed Jackson decoders handle it is the simplest option.

### 10.3. WebClient Response Body

When using WebClient, prefer letting codecs convert JSON to DTOs:

~~~java
Mono<OrderResponse> result = webClient.get()
    .uri("/orders/{id}", orderId)
    .retrieve()
    .bodyToMono(OrderResponse.class);
~~~

If accessing raw responses or body streams, consume or release the body per WebClient API rules. Ignoring the body can leak connections or buffers. Never close underlying resources while the reactive pipeline is still using them.

## 11. Multiple Documents or Records in the Same Source

A standard JSON document has one root value. Some streaming formats can contain consecutive root values, provided producer and consumer agree on that protocol.

Common framing formats:

- A single JSON array containing multiple records.
- JSON Lines: each line is a separate JSON document.
- Multiple consecutive JSON root values under a custom convention.
- An outer format with length prefixes or delimiters.

If the source is a JSON array, read START_ARRAY, each element, and END_ARRAY as shown earlier.

If the source is JSON Lines, read line by line with a BufferedReader and create a parser/mapper per line, or use an appropriate streaming mechanism. When reading line by line, bound line lengths and handle blank lines per contract.

Do not assume multiple concatenated objects without delimiters form a single valid JSON document. Parsers can support reading multiple root values under certain configurations, yet the consumer still needs to know record boundaries and error-handling rules.

## 12. MappingIterator and Parser Lifecycle

ObjectMapper/ObjectReader can read multiple values from one JsonParser via MappingIterator. This is useful when a source contains multiple root values under a defined protocol.

Skeleton example:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(input);
     MappingIterator<User> users =
         mapper.readerFor(User.class).readValues(parser)) {

    while (users.hasNextValue()) {
        User user = users.nextValue();
        process(user);
    }
}
~~~

When using MappingIterator, understand who owns the parser. Some ways of creating an iterator can be configured to close the parser when the iterator closes; if the parser is also declared separately in try-with-resources, manage double-closing and ownership according to the exact API of your version.

The simplest approach is assigning a single clear owner for the parser and making the iterator follow that contract. If the caller must keep the source open, disable AUTO_CLOSE_SOURCE on the parser before creating the iterator, while still closing the parser/iterator per API rules.

For a normal JSON array, a manual token loop or reading a List<T> can be clearer than MappingIterator. Choose the API matching the data's framing.

## 13. Resource Limits When Reading Untrusted Sources

Streaming reduces the need to hold an entire document in RAM, yet does not automatically shield the application from oversized or malicious payloads.

Consider:

- Limiting total request/file size.
- Limiting record count and array element count.
- Limiting nesting depth.
- Limiting string or binary field sizes.
- Timeouts when reading over networks.
- Policy for handling unexpected tokens.
- Per-record processing time limits.
- Behavior when handlers are slower than source throughput.

Jackson offers stream read constraints in supported versions, configurable via StreamReadConstraints for limits such as nesting depth and string/number lengths. Alongside parser limits, applications still need request limits at the HTTP server, gateway, or upload layer.

Example configuring read limits in supported Jackson 2 versions:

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
~~~

The numbers above are purely illustrative. Choose limits according to actual payloads and Jackson version; do not copy them blindly into production.

## 14. Do Not Share a Parser Across Threads

ObjectMapper and JsonFactory are normally configured once and reused. JsonParser is different: it holds read position, current token, and state tied to a single specific source.

Do not do this:

~~~java
static JsonParser sharedParser;
~~~

Two requests sharing a parser can overwrite each other's read position, causing dropped tokens, mixed data, or hard-to-reproduce bugs.

Rules:

- Each read source gets its own parser.
- A parser is controlled by only one execution thread at a time.
- Never keep a parser in a singleton to serve multiple requests.
- Close the parser as soon as reading finishes.
- Configured mappers/factories may be reused; closed parsers may not.

## 15. Testing Parser and Source Lifecycles

Do not test only the returned data. Test whether sources are closed properly according to policy.

You can create an InputStream that records close status:

~~~java
class TrackingInputStream extends ByteArrayInputStream {

    private boolean closed;

    TrackingInputStream(byte[] data) {
        super(data);
    }

    @Override
    public void close() throws IOException {
        closed = true;
        super.close();
    }

    boolean isClosed() {
        return closed;
    }
}
~~~

Testing caller-owned source:

~~~java
@Test
void parserCanCloseWithoutClosingCallerOwnedSource() throws Exception {
    byte[] json = "{\"id\":1}".getBytes(StandardCharsets.UTF_8);
    TrackingInputStream input = new TrackingInputStream(json);

    try (JsonParser parser = mapper.getFactory().createParser(input)) {
        parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);
        while (parser.nextToken() != null) {
            // Read the entire document.
        }
    }

    assertFalse(input.isClosed());

    input.close();
    assertTrue(input.isClosed());
}
~~~

Testing parser closing the source under default policy:

~~~java
@Test
void parserClosesSourceWhenAutoCloseSourceIsEnabled() throws Exception {
    byte[] json = "{\"id\":1}".getBytes(StandardCharsets.UTF_8);
    TrackingInputStream input = new TrackingInputStream(json);

    try (JsonParser parser = mapper.getFactory().createParser(input)) {
        assertTrue(parser.isEnabled(JsonParser.Feature.AUTO_CLOSE_SOURCE));
        while (parser.nextToken() != null) {
            // Read the entire document.
        }
    }

    assertTrue(input.isClosed());
}
~~~

Beyond close checks, also test:

- Parser is closed when deserialization throws an exception.
- Parser is closed when the handler throws an exception.
- Both reading to completion and stopping early release resources.
- Externally closed streams produce handleable errors.
- Sources truncated mid-document are not treated as successful.
- Framework-managed streams are not closed prematurely.
- Reactive pipeline cancellation/timeout releases buffers per contract.

Lifecycle tests should verify proper ownership. Do not merely assert that close() was called once if wrappers permit idempotent closes; what matters is that resources neither leak nor close before the consumer finishes.

## 16. Common Parser Management Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Not closing the parser | Buffers/resources held too long, source not released | Use try-with-resources |
| Closing stream before parser | Subsequent reads fail | Close parser first, stream second |
| Parser auto-closing a framework-owned stream | Request/response pipeline terminates prematurely | Disable AUTO_CLOSE_SOURCE when caller/framework owns source |
| Disabling auto-close and forgetting to close stream | File/socket leaks | Explicitly document caller ownership and close at the opening layer |
| Sharing a parser across requests | Contended token state | Create a dedicated parser per source |
| Extra nextToken() calls | Skipped fields or records | Clearly specify which helper advances the parser |
| Stopping early then reusing parser in wrong state | Misreads remaining content | Continue only when token boundaries are known |
| Catching errors and continuing on a broken parser | Corrupted data or desynchronization | Abort or quarantine records according to framing |
| Creating a new mapper per record | High overhead and inconsistent config | Reuse mapper, create separate parsers |
| Reading a large file into a String before parsing | High memory usage and loses streaming benefits | Create parser directly from File/InputStream |

## 17. Workflow for Designing a Reading Stream

~~~text
Identify source and owner
             |
             v
Choose File / InputStream / Reader
             |
             v
Create JsonParser from JsonFactory
             |
             v
Choose appropriate AUTO_CLOSE_SOURCE setting
             |
             v
Read tokens according to JSON structure
             |
             v
Process each record or subtree
             |
             v
Read to end or stop intentionally
             |
             v
Close parser
             |
             v
Close source by proper owner
~~~

Before implementing, answer:

- Who opens the source: application, Jackson, or framework?
- Is the parser permitted to close the source?
- Where is the parser created and who closes it?
- Is the data a single document, array, JSON Lines, or multiple root values?
- Is early stopping allowed, and must the remainder still be validated?
- If an error occurs mid-stream, can processing continue or must the entire import abort?
- Are size, depth, record count, and timeout limits configured?

## 18. Principles to Maintain

1. Create a dedicated JsonParser for each read source.
2. Use try-with-resources so the parser is always closed.
3. Explicitly clarify who owns the InputStream/Reader.
4. Configure AUTO_CLOSE_SOURCE according to ownership; never let the parser close framework-managed sources.
5. When auto-close is disabled, the caller must close the source after the parser finishes.
6. Do not close ObjectMapper after every operation; mappers/factories are reusable.
7. Never share a parser across requests or threads.
8. Maintain clear conventions around current tokens and calling nextToken().
9. Use skipChildren() to skip large subtrees.
10. Verify framing and record boundaries before reading multiple documents.
11. Handle exceptions, timeouts, and cancellation so resources are always freed.
12. Enforce size, depth, and record-count limits for untrusted sources.
13. Write tests verifying that parsers and sources close at the right time.

Managing a parser means managing both reading state and data-source ownership. JsonParser must be closed upon completion, while InputStream/Reader is closed by whichever component holds responsibility under the contract. When using a File opened by Jackson, the parser can normally manage the full lifecycle; when using a stream owned by a caller or framework, configure AUTO_CLOSE_SOURCE accordingly and close the source at the proper layer. Clear ownership keeps streaming both memory-efficient and safe in long-running applications.
