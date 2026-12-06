# Avoiding Publishing Incomplete JSON Documents

When producing JSON with Jackson, data can be written incrementally to files, HTTP responses, sockets, or message streams. If an application publishes output before completing the root value, consumers may receive a truncated document that cannot be parsed. More dangerously, certain generator configurations can automatically close open objects or arrays upon closing, turning written data into syntactically valid JSON that is nonetheless missing required business content.

Therefore, distinguish three states:

1. **In progress**: the generator is still writing tokens and the document is incomplete.
2. **Completed**: the root value has been explicitly terminated, and writing and closing resources succeeded.
3. **Published**: the finished data has been made available where consumers can read it.

Never treat flush or close as the sole proof that a document is complete. Applications must control the moment of publication, handle write errors, and choose an output pattern suited to the target type.

## 1. A JSON Document Is Complete Only When the Root Value Ends

Jackson Core uses JsonGenerator to write JSON token by token. For objects, the application starts with writeStartObject() and finishes with writeEndObject(). For arrays, the corresponding pair is writeStartArray() and writeEndArray().

Example:

~~~java
JsonGenerator generator = mapper.getFactory().createGenerator(outputStream);

generator.writeStartObject();
generator.writeStringField("orderId", "ORD-100");

generator.writeArrayFieldStart("items");
generator.writeString("BOOK-01");
generator.writeString("PEN-02");
generator.writeEndArray();

generator.writeEndObject();
generator.flush();
~~~

The data has a complete root object only after writeEndObject() succeeds. If the program stops after writeArrayFieldStart() or while writing elements, the JSON still has unclosed structures.

An incomplete piece of data might look like this:

~~~json
{
  "orderId": "ORD-100",
  "items": [
    "BOOK-01",
    "PEN-02"
~~~

The receiving parser will hit EOF while still expecting the array and object to close.

A root value can be an object, an array, or a scalar. The general rule remains the same: the entire root value must be written according to JSON structure before considering the document complete.

## 2. Distinguishing writeEnd, flush, and close

These three operations have different responsibilities:

| Operation | Responsibility | Does it prove the document is complete? |
|---|---|---|
| writeEndObject() / writeEndArray() | Writes the closing token for the current structure. | Only completes that structure; the entire root and remaining writes still must finish. |
| flush() | Pushes buffered data down to the underlying target. | No. An unfinished document can still be flushed. |
| close() | Terminates the generator and releases associated resources. | Does not by itself prove all business data was written. |

Example:

~~~java
generator.writeStartObject();
generator.writeStringField("status", "created");
generator.flush();
~~~

After flush(), the bytes written so far may have been pushed to the OutputStream, yet the object has no closing brace. If a consumer reads immediately, it may receive incomplete JSON.

A sensible sequence for a single document is:

1. Write all fields and child nodes.
2. Write array/object closing tokens at every level.
3. Confirm the root has ended.
4. Flush and close the generator successfully.
5. Only then publish the data to consumers.

Flush serves to move data through buffers. It is not a commit operation. Close releases the generator and stream per configuration, yet likewise does not substitute for verifying that the application wrote all required fields.

## 3. Beware of AUTO_CLOSE_JSON_CONTENT When Closing the Generator

Jackson JsonGenerator has an AUTO_CLOSE_JSON_CONTENT feature. When this feature is enabled, closing the generator can automatically write closing tokens for still-open objects or arrays.

For example, the program starts writing:

~~~java
generator.writeStartObject();
generator.writeStringField("orderId", "ORD-100");

// An error occurs before writing the remaining fields.
generator.close();
~~~

If AUTO_CLOSE_JSON_CONTENT is enabled, the generator may automatically close the open object. The resulting file could become:

~~~json
{
  "orderId": "ORD-100"
}
~~~

This JSON is syntactically valid, yet it may lack customer, items, total, or other business-required fields. This is why simply re-parsing the file without error cannot prove that a report was generated completely.

For staging write pipelines that must explicitly detect unfinished writes, disable the feature:

~~~java
generator.disable(JsonGenerator.Feature.AUTO_CLOSE_JSON_CONTENT);
~~~

Then close() will not auto-close open arrays/objects. Still, the application must handle errors and delete temporary files if generation fails. Disabling the feature does not automatically turn output into an atomic transaction.

If keeping the default feature enabled, ensure the output is not yet published and publish only when the document-generation flow finishes successfully. Never use close() auto-fixing structure as a success signal.

## 4. Do Not Write Directly to the Final File When Atomicity Is Needed

If an application writes directly to the destination file, another consumer may read the file while it is still being produced. In that case, it might see an empty file, a partially written file, or an old file half-overwritten.

A common approach is writing to a temporary file in the same directory, closing it cleanly, and only then renaming it to the final file:

~~~text
Create temporary file
    |
    v
Write JSON using JsonGenerator
    |
    v
Finish root + flush + close successfully
    |
    v
Atomically move/rename to target file
    |
    v
Consumer sees complete document
~~~

Example:

~~~java
import com.fasterxml.jackson.core.JsonEncoding;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public void writeOrderAtomically(
        ObjectMapper mapper,
        Order order,
        Path target) throws IOException {

    Path absoluteTarget = target.toAbsolutePath();
    Path directory = absoluteTarget.getParent();

    Path temporary = Files.createTempFile(
        directory,
        absoluteTarget.getFileName().toString(),
        ".tmp"
    );

    boolean published = false;

    try {
        try (OutputStream output = Files.newOutputStream(temporary);
             JsonGenerator generator = mapper.getFactory()
                 .createGenerator(output, JsonEncoding.UTF8)) {

            generator.disable(JsonGenerator.Feature.AUTO_CLOSE_JSON_CONTENT);

            generator.writeStartObject();
            generator.writeStringField("orderId", order.id());
            generator.writeNumberField("quantity", order.quantity());
            generator.writeEndObject();

            generator.flush();
        }

        Files.move(
            temporary,
            absoluteTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );

        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

The example assumes the target directory already exists and the Order class has id() and quantity() accessors. Import IOException and the corresponding Jackson types as needed.

Key points of the workflow:

- The temporary file resides in the same directory or on the same filesystem as the target file to maximize support for atomic moves.
- If writing tokens, flushing, or closing throws an exception, the program never reaches the move step.
- If the move fails, the previous target file remains intact per filesystem behavior, and the temporary file is cleaned up in finally.
- Only after the move succeeds does the final filename point to the finished content.

ATOMIC_MOVE requires the filesystem to support atomic operations. If the filesystem does not support it, Files.move may throw AtomicMoveNotSupportedException. When atomicity is strictly required, treat that as a publication error and preserve the existing target file; do not silently fall back to a copy/overwrite that could expose partial files. Replacement behavior for an existing target file with ATOMIC_MOVE can also depend on the filesystem, so test in the actual deployment environment.

Atomic renaming prevents consumers from seeing half-written state in the target file. It does not automatically guarantee data is persisted durably across power loss; if filesystem-level durability is required, add platform-appropriate data and metadata synchronization strategies.

## 5. Separating Creation State from Publication State

A file may already exist while not yet ready for consumers. Therefore, the system should have explicit states:

| State | Meaning |
|---|---|
| WRITING | Producer is generating content. |
| COMPLETE | Root JSON finished writing, generator/stream closed successfully. |
| PUBLISHED | Consumer can access it via the official name or address. |
| FAILED | Creation or publication failed. |

State can be represented with separate metadata or filename conventions:

~~~text
orders/ORD-100.json.tmp
orders/ORD-100.json
~~~

The producer writes to .tmp. Once finished, the producer renames it to .json. Consumers scan only files ending in .json.

Do not let consumers scan all files and guess which file is finished based on modification time or stabilized file size. A file can pause writing for a long period while still incomplete.

If using a manifest, update the manifest only after data files are complete and published. A manifest can include filename, size, checksum, record count, and creation timestamp so consumers can verify integrity.

## 6. Validating Content Before Publication

Ending the JSON root only guarantees syntactic structure. The application also needs to verify that business conditions have been satisfied.

For instance, an order report might require:

- Presence of orderId.
- Full list of processed items.
- Computed total amount.
- Report completion status.
- Record count matching expected count.
- Checksum or corresponding metadata if required by the workflow.

An object can be completely valid JSON while still missing part of the required data. Hence, before publishing, add an application-level completion check.

You can re-validate the temporary file using Jackson after the generator has closed:

~~~java
try (InputStream input = Files.newInputStream(temporary)) {
    ObjectReader strictReader = mapper.reader()
        .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    JsonNode document = strictReader.readTree(input);

    if (!document.isObject()
            || !document.hasNonNull("orderId")
            || !document.path("items").isArray()) {
        throw new IOException("Generated document is incomplete");
    }
}
~~~

This snippet illustrates basic structural verification. In a real project, check the exact fields and constraints of the actual document.

FAIL_ON_TRAILING_TOKENS rejects trailing tokens after the root. It does not confirm that every required business field is present. Combine parsing, validation, and completion metadata as needed.

## 7. Writing JSON to an HTTP Response

HTTP responses are trickier than temporary files. Once bytes have been sent to the client or the response has committed, the server cannot recall already-sent content.

If serializing directly to the response stream:

~~~java
mapper.writeValue(response.getOutputStream(), report);
~~~

Jackson may write data incrementally. If a serializer, getter, custom serializer, or I/O layer throws an error midway, the client can receive partial JSON. Once the response has committed, the server normally cannot change the status code or replace the body with another JSON error.

For moderately sized responses, you can serialize completely into a byte array first, and only then write the response:

~~~java
byte[] body = mapper.writeValueAsBytes(report);

response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("application/json");
response.setCharacterEncoding(StandardCharsets.UTF_8.name());
response.setContentLength(body.length);

response.getOutputStream().write(body);
~~~

If serialization fails, the application has not written a body to the response yet and still has a chance to handle the error at the HTTP layer. When serialization succeeds, the body is already complete in memory before sending begins.

This approach uses memory proportional to the output size. For large reports, you can write to a temporary file or spool storage, verify completion, and then stream that file to the response. Even so, a network error during transmission can still cause the client to receive fewer bytes; the client must check response completion and parse the full document.

Do not flush the response before body generation is complete if the endpoint promises a single JSON document. Flushing can commit the response prematurely and cost the application the ability to replace the body on error.

## 8. When Is Direct Streaming Appropriate?

Direct streaming is useful when output is very large and cannot fit entirely in memory. However, it changes the contract around recoverability.

If the server streams a huge JSON array in real time:

~~~json
[
  {"id": 1},
  {"id": 2},
  {"id": 3}
~~~

the client may already have received several elements before the server encounters an error. The array lacks END_ARRAY, so the whole document is incomplete.

There are two design directions:

**An atomic document.** Publish only after the entire content has been generated, typically via temporary file, spool storage, or buffer. Fits when the client accepts only the complete report.

**A stream of independent records.** The protocol lets the consumer process each completed record and detect whether the stream ended normally. Earlier records can then be retained even if a later record fails, provided the protocol specifies how to detect abnormal termination.

Do not use direct streaming and describe the result as a complete JSON file if the system lacks a mechanism to verify stream completion.

## 9. Publishing NDJSON Record by Complete Record

NDJSON (JSON Lines) treats each line as an independent JSON document. It fits large exports, logs, or message streams where consumers can process individual records.

Example:

~~~text
{"id":1,"event":"created"}
{"id":2,"event":"updated"}
{"id":3,"event":"deleted"}
~~~

Each record should be serialized completely before writing to the stream. You can use a byte array to buffer a single record:

~~~java
byte[] record = mapper.writeValueAsBytes(event);

output.write(record);
output.write('\n');
output.flush();
~~~

Serializing to a byte array beforehand catches mapping errors before writing that record to the stream. The newline written after the JSON acts as the record boundary per application convention.

However, writing a byte array and newline to a socket does not create an atomic network transaction. If the connection drops midway, the consumer can receive a record missing bytes or missing its delimiter. The consumer must accept a line only after receiving the full delimiter according to agreed framing and parsing it successfully.

For stronger integrity requirements, use frames with length and checksum:

~~~text
[length][JSON bytes][checksum]
[length][JSON bytes][checksum]
...
~~~

The consumer reads the exact byte count specified by length, verifies the checksum, and only then processes the record. This detects truncated or corrupted frames much more reliably than relying solely on newlines.

If the protocol allows streams to end abnormally, include an end marker, expected record count, or manifest to distinguish a completed stream from one stopped mid-way.

## 10. Handling Errors During Serialization

Errors can occur at many moments:

- Before starting to write the root.
- After writing some fields.
- Inside a custom serializer.
- While reading a getter on a source object.
- When writing to a file or socket.
- When flushing buffers.
- When closing the generator or stream.

Do not catch an exception and continue publishing partially produced output.

Safe workflow example:

~~~java
Path temporary = createTemporaryFile();
boolean complete = false;

try {
    writeWholeDocument(temporary);
    validateGeneratedDocument(temporary);
    complete = true;
} finally {
    if (!complete) {
        Files.deleteIfExists(temporary);
    }
}

if (complete) {
    publishTemporaryFile(temporary);
}
~~~

In production code, place publication and file cleanup in the same try/finally block to avoid leaking temporary files if moving fails. The `complete` flag should become true only after all generation and completion checks succeed.

If close() throws an exception, do not publish. Closing the stream is part of the writing process; errors on flush/close can indicate bytes did not reach the destination successfully.

For HTTP, an error after the response has committed cannot be fixed by appending a JSON error object to the end of the body. The client would see two root values or a syntactically invalid document. Let the connection terminate and let the client handle the incomplete response per protocol; log the error with a correlation id for investigation.

## 11. Do Not Use AUTO_CLOSE_JSON_CONTENT as a Business Completion Mechanism

AUTO_CLOSE_JSON_CONTENT helps the generator close still-open JSON structures upon close. It is useful when structural closing is desired, yet it has no idea whether the application wrote enough business data.

For example, a report needs 1000 records, and an error occurs after record 400. The generator may close the array and object to produce a parseable JSON document with 400 records. If the application publishes that file, the consumer has no idea 600 records are missing.

Therefore, record additional completion conditions at the application layer:

- Number of records written equals expected record count.
- Every query and transformation step succeeded.
- Aggregate fields have been computed.
- Root was explicitly closed.
- Generator and stream flushed and closed successfully.
- Publication step completed.

If the record count is not known in advance, use a completion status or a manifest written last. A syntactically valid JSON file does not replace workflow completion metadata.

## 12. Checking the Root Value and Trailing Data

When producing a single JSON document, the application should write exactly one root value. If using JsonGenerator manually, structure the code so there is only one branch creating the root and that branch closes clearly.

When reading back or deserializing on the consumer side, enable FAIL_ON_TRAILING_TOKENS:

~~~java
ObjectReader reader = mapper.readerFor(Report.class)
    .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

Report report = reader.readValue(inputStream);
~~~

This feature detects a second token after the root. It does not detect when a complete root object has fewer records than expected.

If the format is NDJSON or a root-value sequence, multiple root values are intentional. Do not enforce a single-root policy across the whole stream; read frame by frame or record by record.

## 13. Testing Complete Writes and Partial-Write Cases

Tests should verify:

- Complete output is parseable.
- Output has exactly one root value.
- Failures during generation do not replace the target file.
- Temporary files are cleaned up when publication fails.
- Record counts and completion metadata match source data.
- Consumers do not treat records missing delimiters or frames as complete.

Example testing that a generator produces a complete document:

~~~java
@Test
void writesACompleteJsonDocument() throws Exception {
    ByteArrayOutputStream output = new ByteArrayOutputStream();

    try (JsonGenerator generator = mapper.getFactory().createGenerator(output)) {
        generator.writeStartObject();
        generator.writeStringField("orderId", "ORD-100");
        generator.writeEndObject();
    }

    ObjectReader reader = mapper.reader()
        .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    JsonNode document = reader.readTree(output.toByteArray());

    assertTrue(document.isObject());
    assertEquals("ORD-100", document.path("orderId").asText());
}
~~~

You can test non-publication on serializer failure using a serializer that intentionally throws an exception after writing partial data. The test should verify that the old target file remains intact and no temporary file remains after the method exits.

For HTTP, integration tests can check status and body when serialization succeeds, as well as error responses when body generation fails before response commit. Never assume the server can change status after sending part of the body.

## 14. Choosing a Publication Strategy by Output Type

| Output | Appropriate strategy |
|---|---|
| Single JSON file | Write temp file, close cleanly, then atomically move to official name. |
| Small/medium HTTP response | Serialize to byte array first, then write response. |
| Very large HTTP response | Spool to file/object storage and stream after completion, or use a streaming protocol with explicit end states. |
| NDJSON | Serialize each record to a buffer, write record and delimiter, consumer validates complete frames. |
| Message queue | Send one complete message; rely on broker acknowledgement after successful publish. |
| Batch export | Write temporary data files, verify counts/checksums, then publish manifest or rename batch. |

No single strategy fits every destination. Files and object storage can support staging/renaming or multipart completion; HTTP responses can commit irreversibly; message queues have their own acknowledgement mechanisms. Design completion boundaries around the transport's real capabilities.

## 15. Practical Workflow to Avoid Publishing Incomplete JSON

When implementing an export or streaming feature, follow this sequence:

1. Determine whether the output is a single JSON document or a multi-record stream.
2. Identify who can observe the data while the producer is writing.
3. Choose a buffer, temporary file, or framing to isolate unfinished data.
4. Write all tokens and terminate the root value explicitly.
5. Flush and close; treat any error in these steps as a document creation failure.
6. Verify business conditions such as record count, required fields, and checksums.
7. Publish with an operation suited to the destination: atomic move, buffered response write, or message publish.
8. On error, clean up temporary data and keep the state unpublished.
9. On the consumer side, parse through the end of the document/frame and reject truncated data or missing completion markers.

## Conclusion

A JSON document must not be published until its root value has been explicitly terminated, data has flushed and closed successfully, and application-level completion conditions have been verified. writeEndObject() or writeEndArray() closes structures; flush() pushes buffers; close() releases resources and may auto-close structures if AUTO_CLOSE_JSON_CONTENT is enabled. None of those operations alone proves that business data is complete.

For files, write to staging and atomically move when supported. For HTTP, buffer or spool before committing the response if an atomic document is required. For NDJSON or message streams, define delimiters/frames and end signals so consumers recognize complete records. When errors occur, do not publish incomplete output and do not treat parseable JSON as the sole proof that all expected data was produced.
