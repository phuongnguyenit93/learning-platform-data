# Designing Policies to Halt the Document or Quarantine Failed Records

## 1. Why does a JSON pipeline need an error policy?

A data ingestion program often processes many records within a single document or stream. With Jackson, data can be read using the Streaming API, converted into POJOs or `JsonNode`s, validated against business rules, and written to another file or service.

During this process, a record can fail for several reasons:

- Syntactically invalid or truncated JSON.
- Valid JSON structure that does not match the target Java type.
- Values that map cleanly but violate business rules.
- Records referencing non-existent data.
- Source or destination experiencing I/O failures.

The application must decide clearly what happens when an error occurs:

1. Halt the entire document and report failure.
2. Skip the failed record, store it for investigation, and continue to the next record.
3. Write valid partial results along with an error report, while marking the run as completed with errors.
4. Pause to retry if the failure is recoverable, such as a temporarily unavailable downstream service.

No single policy fits every system. Financial data, orders, or control commands typically require strict integrity and may need to fail the whole batch. Telemetry streams or catalog imports may tolerate individual bad records provided they are quarantined and fully reported.

The policy must be designed alongside record boundaries, parser recoverability, output writing mechanics, and integrity requirements. Simply catching an exception and continuing a loop is not enough to keep data valid.

## 2. Classifying errors before deciding to stop or continue

Different errors have different recoverability properties. Classify them before designing catch blocks:

| Error group | Example | Can continue? |
|---|---|---|
| JSON syntax error | Missing brace, wrong comma, unclosed string | Usually must stop a single JSON document because boundaries are no longer reliable |
| Mapping error | String sent to numeric field, invalid enum, missing required creator property | Record can be quarantined if the full record was parsed cleanly |
| Business validation error | Negative quantity, unknown customer code | Usually safe to isolate per individual record |
| Reference error | Unresolved object identity | Depends on graph scope; often affects the entire document or graph |
| Source I/O error | Unreadable file, dropped socket | Stop or retry depending on source capabilities |
| Destination I/O error | Full disk, closed output stream, target service rejecting writes | Stop writing; do not keep reading without safe backlog storage |
| Configuration/programming bug | Missing module, broken serializer, processing bug | Usually stop because retrying with the same config will not fix it |

Jackson can emit exception types such as:

- `JsonParseException` or `StreamReadException` for syntax and token reading errors.
- `JsonMappingException` and subclasses like `MismatchedInputException` or `InvalidFormatException` for mapping errors.
- `UnrecognizedPropertyException` for unrecognized properties when strict mode is enabled.
- `UnresolvedForwardReference` for unresolved object identity references.
- `IOException` for stream read or write errors.

Business validation typically uses application-specific exceptions such as `InvalidRecordException`. Preserve the error category and field location for meaningful reporting.

Never catch generic `Exception` and continue. An output write error or parser error can corrupt the rest of the document. Treating those as single-record errors can cause the application to emit incomplete JSON or silently lose data while reporting success.

## 3. Choosing failure scope: per-record or whole-document?

Before choosing a strategy, identify the input structure:

### A single JSON document containing an array

~~~json
[
  {"id": 1, "name": "Lan"},
  {"id": 2, "name": "Minh"},
  {"id": 3, "name": "An"}
]
~~~

The entire array is one JSON document. The parser tracks braces and delimiters to locate element boundaries. If an object has invalid JSON syntax, the parser may not know precisely where that element ends. Do not assume you can skip a few bytes and safely resume parsing the next element.

However, if an element's JSON structure parsed completely into a `JsonNode`, errors occurring during `JsonNode`-to-POJO conversion or business validation can be isolated per record. The parser already consumed the syntactically valid element cleanly and can proceed to the next element.

### NDJSON: one JSON document per line

~~~text
{"id":1,"name":"Lan"}
{"id":2,"name":"Minh"}
{"id":3,"name":"An"}
~~~

NDJSON (Newline Delimited JSON) places one JSON value per line. Line boundaries let the application create a separate parser per record. If one line has invalid syntax, it can be routed to quarantine and processing can advance to the next line without recovering a large document's parser.

This requires the producer to follow NDJSON rules: each JSON value must fit on one physical line, newlines inside strings must be escaped, and multi-line pretty-printed objects are not valid NDJSON records.

### Consecutive JSON values

A stream may contain consecutive JSON values separated by whitespace:

~~~text
{"id":1} {"id":2} {"id":3}
~~~

Jackson can read consecutive root values with a parser, yet if one value has invalid syntax, finding the start of the next value is still not automatically safe. An explicit framing protocol is required to recover after syntax errors.

## 4. Fail-fast policy: halting the entire document

Fail-fast suits cases where all records in a document form an atomic business unit, or when boundaries cannot be trusted after an error.

Examples:

- A payment batch must be processed in full or rejected entirely.
- A configuration file must be completely valid before being applied.
- Records depend on one another and processing order matters.
- Invalid JSON syntax leaves the parser unable to locate where to continue.
- Output failures could leave results incomplete.

Processing flow:

~~~text
Start document
      |
      v
Read and process record
      |
      v
Error occurred?
  /       \
No        Yes
 |         |
 v         v
Continue  Stop pipeline
 |         |
 v         v
Complete  Mark failed
~~~

With fail-fast, you should:

1. Stop reading immediately upon encountering an unrecoverable error.
2. Close parsers, generators, and streams using try-with-resources.
3. Never publish incomplete output as a successful result.
4. Log error type, location, data source, and batch ID.
5. If retrying, re-acquire the source cleanly and ensure the operation is safe to repeat.

Fail-fast does not automatically undo already-emitted effects. If output is written to a temporary file, that temp file can be discarded on failure. If output was sent to an external service, transactions, idempotency, or compensation are needed because transmitted bytes or side effects cannot be recalled.

## 5. Record-level policy: quarantining failed records and continuing

Record-level isolation suits cases where records are independent and boundaries are clearly defined. Examples:

- Importing an independent customer list.
- Ingesting telemetry events.
- Transforming a product catalog.
- Syncing independent messages.

Processing flow:

~~~text
Read one record
      |
      v
Parse JSON structure
      |
      v
Map and validate
   /       \
Valid    Record error
  |          |
  v          v
Write out  Write quarantine/DLQ
  |          |
  +----+-----+
       |
       v
   Next record
~~~

Distinguish two stages:

1. Parse syntax and read one complete record.
2. Map, validate, and process the parsed record.

If the first stage fails inside a regular JSON array, the parser may lose structural state. If the second stage fails after obtaining a complete `JsonNode`, the application can send that node to quarantine and continue.

A quarantined record must hold enough information for investigation or replay. Logging only an error message while discarding the payload can make data recovery impossible.

## 6. Example: isolating mapping errors inside a JSON array

Suppose the input is an array of objects. The program parses each element into a `JsonNode` first, then binds to a POJO and validates. That way, mapping or business errors on a cleanly parsed node can be recorded individually.

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public class ArrayImport {
    public static void main(String[] args) throws IOException {
        ObjectMapper mapper = new ObjectMapper();
        Path inputPath = Path.of("records.json");
        Path outputPath = Path.of("accepted.json");

        try (InputStream input = Files.newInputStream(inputPath);
             OutputStream output = Files.newOutputStream(outputPath);
             JsonParser parser = mapper.getFactory().createParser(input);
             JsonGenerator generator = mapper.getFactory().createGenerator(output)) {

            if (parser.nextToken() != JsonToken.START_ARRAY) {
                throw new IOException("Expected a top-level JSON array");
            }

            generator.writeStartArray();
            int accepted = 0;
            int rejected = 0;

            JsonToken token;
            while ((token = parser.nextToken()) != JsonToken.END_ARRAY) {
                if (token == null) {
                    throw new IOException("Unexpected end of JSON array");
                }

                // Read the complete element. Syntax errors here halt the whole document.
                JsonNode rawRecord = mapper.readTree(parser);

                try {
                    if (rawRecord == null || !rawRecord.isObject()) {
                        throw new InvalidRecordException(
                                "Each array item must be a JSON object"
                        );
                    }

                    ImportRecord record =
                            mapper.treeToValue(rawRecord, ImportRecord.class);
                    validate(record);

                    ImportRecord transformed = transform(record);
                    mapper.writeValue(generator, transformed);
                    accepted++;
                } catch (JsonProcessingException | InvalidRecordException error) {
                    rejected++;
                    writeDeadLetter(rawRecord, error);
                }
            }

            // Reject trailing tokens outside the array if the contract expects one document.
            if (parser.nextToken() != null) {
                throw new IOException("Unexpected content after top-level array");
            }

            generator.writeEndArray();
            System.out.printf(
                    "Accepted=%d, rejected=%d%n",
                    accepted,
                    rejected
            );
        }
    }

    private static void validate(ImportRecord record) {
        if (record.getQuantity() == null || record.getQuantity() <= 0) {
            throw new InvalidRecordException("quantity must be positive");
        }
    }

    private static ImportRecord transform(ImportRecord record) {
        // Replace with business transformation.
        return record;
    }

    private static void writeDeadLetter(
            JsonNode rawRecord,
            Exception error
    ) throws IOException {
        // Illustrative example: store payload and error info in a separate file.
        // In production, use a bounded writer/queue with data protection.
        String payload = rawRecord.toString();
        String reason = error.getMessage();
        System.err.println("Rejected record: " + reason);
        System.err.println(payload);
    }
}
~~~

`ImportRecord` and `InvalidRecordException` are application types. This example highlights the processing boundary: `readTree(parser)` must finish cleanly before mapping/validation errors can be treated as record-level errors.

Syntax errors inside `mapper.readTree(parser)`, source read errors, or generator write errors must not be caught in the record-level `catch`. They must halt the entire pipeline. Do not catch broad `IOException` inside the record block because `IOException` can also indicate source/destination failures.

In production code, never dump sensitive payloads directly to `stderr`. Replace `writeDeadLetter` with a controlled quarantine store having size caps and retention policies.

## 7. Example: isolating NDJSON line by line

With NDJSON, each line is parsed with an independent parser via `readTree(String)`. A syntactically invalid line does not corrupt parser state for the next line:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class NdjsonImport {
    public static void main(String[] args) throws IOException {
        ObjectMapper mapper = new ObjectMapper();

        Path input = Path.of("events.ndjson");
        Path accepted = Path.of("accepted.ndjson");
        Path rejected = Path.of("rejected.ndjson");

        try (BufferedReader reader = Files.newBufferedReader(input);
             BufferedWriter acceptedWriter = Files.newBufferedWriter(accepted);
             BufferedWriter rejectedWriter = Files.newBufferedWriter(rejected)) {

            String line;
            long lineNumber = 0;

            while ((line = reader.readLine()) != null) {
                lineNumber++;
                if (line.isBlank()) {
                    continue; // Or quarantine blank lines per contract.
                }

                try {
                    JsonNode raw = mapper.readTree(line);
                    if (raw == null || !raw.isObject()) {
                        throw new InvalidRecordException(
                                "Each line must contain a JSON object"
                        );
                    }

                    Event event = mapper.treeToValue(raw, Event.class);
                    validate(event);
                    Event result = transform(event);

                    acceptedWriter.write(mapper.writeValueAsString(result));
                    acceptedWriter.newLine();
                } catch (JsonProcessingException | InvalidRecordException error) {
                    // Save both line number and raw input line for investigation.
                    rejectedWriter.write(lineNumber + "\t" + error.getMessage());
                    rejectedWriter.write("\t");
                    rejectedWriter.write(line);
                    rejectedWriter.newLine();
                }
            }
        }
    }

    private static void validate(Event event) {
        if (event.getEventId() == null || event.getEventId().isBlank()) {
            throw new InvalidRecordException("eventId is required");
        }
    }

    private static Event transform(Event event) {
        return event;
    }
}
~~~

Each line gets a fresh parser created by `ObjectMapper` inside `readTree(String)`. When one line fails, the next iteration begins from a new line string, so no recovery of the previous record's parser is needed.

Using `BufferedReader` keeps an entire line in memory. If records can be very large, cap line length or use a suitable framing/streaming strategy. Never use NDJSON with multi-line pretty-printed JSON because newlines serve as record boundaries.

For production, use a structured quarantine format instead of tab concatenation when payloads or error messages might contain tabs or newlines. Write JSON objects holding `lineNumber`, `rawPayload`, `errorCode`, and sanitized message.

## 8. When can the parser continue after an error?

Recoverability depends on how much data the parser consumed and whether record boundaries are unambiguous:

| Situation | Safe to continue? | Reason |
|---|---|---|
| One element's `JsonNode` parsed cleanly; `treeToValue` failed | Usually yes | Parser finished reading the element; next token belongs to the next element |
| Business validation failed after POJO was created | Yes | Does not affect parser syntax state |
| One NDJSON line has invalid syntax | Can continue to next line | Each line is parsed independently |
| JSON array has misplaced braces or commas | Do not assume so | Next element boundary may be indeterminate |
| Parser hits EOF mid-object/string | No | Document is incomplete |
| `OutputStream` write fails | Cannot continue writing to same output reliably | Output may already be partially written |
| Unresolved object identity across the graph | Usually cannot isolate one node independently | ID may be defined elsewhere in the document |

Jackson's Streaming API does not provide a general mechanism to resynchronize automatically after arbitrary JSON syntax errors. If you must skip faulty records regardless of syntax errors, choose a framing format that locates the next boundary independently, such as NDJSON or a message broker where each message is an independent payload.

Never search for closing braces by scanning raw strings after a parse error. Braces can appear inside escaped strings; a parser must track string state, escapes, and nesting to find real boundaries.

## 9. Separating errors into a dead-letter queue or quarantine

Failed records must be stored where they can be inspected and reprocessed. Two common concepts:

- **Quarantine:** isolated storage for invalid data, usually used for inspection and remediation.
- **Dead-letter queue (DLQ):** a destination for messages that cannot be processed after one or more attempts, typically carrying metadata for replay or analysis.

A dead-letter record should contain at minimum:

| Field | Purpose |
|---|---|
| batchId or messageId | Identify the original import run or message |
| source | File, topic, partition, or data source |
| offset/lineNumber/index | Position of the record in the source |
| rawPayload | Original data for fixing and replay |
| errorCategory | Syntax, mapping, validation, dependency, or I/O |
| errorCode | Stable error code for classification |
| errorPath | Property path if provided by Jackson |
| occurredAt | Timestamp of the failure |
| attemptCount | Number of attempts made |
| schemaVersion | Schema version if known |

Raw payloads should not always be stored unencrypted. Payloads can hold personal data, tokens, or secrets. Quarantine storage needs access controls, encryption, retention, and auditing. Application logs should normally record only the message ID, error code, path, and details enough to look up the record in the secure store.

DLQs must also have capacity limits and alerts on rapid growth. If a DLQ fills up or becomes unwritable, the record-level policy can no longer guarantee error capture; the pipeline should halt or apply explicit backpressure rather than silently dropping records.

## 10. Retrying transient errors and not retrying data errors

Not every error should be retried:

| Error type | Typically suitable policy |
|---|---|
| Invalid JSON syntax | Do not retry same payload; quarantine or reject |
| Field type mismatch | Do not retry if payload is unchanged; fix data or schema |
| Business validation failure | Do not auto-retry unless external conditions can change |
| HTTP 429 or temporary service overload | Retry per `Retry-After`/backoff if operation is safe |
| Network timeout | May retry if operation is idempotent or uses an idempotency key |
| Full disk or output permission error | Stop and fix infrastructure; do not keep buffering indefinitely |
| Serializer or configuration bug | Stop; retrying does not fix the root cause |

Retries should define:

- Maximum attempt count.
- Exponential backoff and jitter where appropriate.
- Total time budget.
- Classification of retryable vs. non-retryable errors.
- Idempotency keys or duplicate-prevention mechanisms.
- Storage for messages awaiting retry if the pipeline must keep ingesting.

If a record already produced a side effect yet the response was lost, retrying can trigger the side effect a second time. For instance, submitting payments or creating orders requires an idempotency key so the same message does not create duplicate transactions.

## 11. Protecting output integrity

When writing a JSON array, a generator writes sequentially from start to end. If the pipeline stops midway, the file might contain only:

~~~json
[
  {"id": 1},
  {"id": 2}
~~~

This is not a complete JSON document because the array is unclosed. If the application publishes this file as a successful result, downstream consumers will fail to read it cleanly.

A common strategy is writing to a temporary file:

1. Create a temporary file on the same filesystem as the target file.
2. Write the entire array and close `JsonGenerator` cleanly.
3. Flush/close the stream and perform durability steps required by the system.
4. Only after completion, rename the temporary file to the target file.
5. On failure, retain the temporary file for investigation or delete it per policy; never overwrite a valid target file.

Skeleton example:

~~~java
Path target = Path.of("accepted.json");
Path temporary = Files.createTempFile(
        target.getParent(),
        "accepted-",
        ".tmp"
);

boolean completed = false;
try {
    writeCompleteJsonDocument(temporary);

    Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
    );
    completed = true;
} finally {
    if (!completed) {
        // Retain or delete temporary file per operational policy.
    }
}
~~~

`ATOMIC_MOVE` depends on the filesystem and may not be supported in every environment. If the system requires atomic publication, verify the target filesystem supports it; do not silently assume an ordinary move is atomic.

With NDJSON, each line is an independent record, so a file may contain some complete lines before the pipeline stops. Even then, use a manifest or batch status so downstream consumers know whether the file is complete or only a partial result.

## 12. Choosing all-or-nothing vs. partial success

Two common policies:

### All-or-nothing

Publish output only if every record succeeds. If an unskippable record fails, the batch fails and output is not committed.

Suitable when:

- Records form a single business transaction.
- The batch must be applied atomically.
- Partial results are unacceptable.
- Downstream requires a consistent snapshot.

### Partial success

Write valid records, quarantine failed records, and return a summary report of counts. The batch can finish with status `PARTIAL_SUCCESS` or `COMPLETED_WITH_ERRORS`.

Suitable when:

- Records are independent.
- The contract permits skipping invalid records.
- A workflow exists to fix and replay quarantined records.
- Operators can monitor error rates.

Do not simply return HTTP 200 or exit code 0 when part of the data was dropped without providing a report. Status and counts must make the outcome explicit.

Batch report example:

~~~json
{
  "batchId": "B-2026-001",
  "status": "COMPLETED_WITH_ERRORS",
  "total": 1000,
  "accepted": 992,
  "rejected": 8,
  "quarantined": 8
}
~~~

## 13. Checkpoints and replay for large sources

For very large or continuous sources, checkpoints prevent restarting from scratch after a crash. A checkpoint can store:

- File offset or processed line count.
- Message broker partition and offset.
- Batch ID and record sequence.
- Accepted/rejected counts.
- Committed output position.

Checkpoints should be updated only after the corresponding output is durably persisted or committed. Marking source data as processed before writing output can lose records on crash. Writing output first and crashing before updating the checkpoint can produce duplicate records on replay.

To close that failure window, use:

- Transactions spanning both output and checkpoint if supported by the same system.
- Idempotent sinks keyed by record ID.
- Outbox/inbox patterns for service integrations.
- Batch commits with markers and deduplication of already-applied batches.

Never store only the current offset and assume the pipeline achieves exactly-once semantics. Exactly-once is a property of the entire side-effect and commit flow, not just the parser.

## 14. Preserving error location and diagnostic details

Jackson usually attaches paths to `JsonMappingException` showing which property failed. Retrieve this information:

~~~java
catch (JsonMappingException error) {
    String path = error.getPathReference();
    String message = error.getOriginalMessage();
    // Store path and message in quarantine metadata.
}
~~~

With the Streaming API, record parser location:

~~~java
long byteOffset = parser.currentLocation().getByteOffset();
long line = parser.currentLocation().getLineNr();
long column = parser.currentLocation().getColumnNr();
~~~

Byte offsets may be unavailable or meaningless for some parser sources; line/column are typically helpful for text JSON. With NDJSON, the outer line number is a clearer record identifier.

When logging:

- Use stable error codes instead of relying solely on message text.
- Record batch ID, source ID, and record index.
- Preserve exception causes for investigation.
- Do not write sensitive raw payloads to public logs.
- Distinguish record errors from infrastructure failures.

## 15. Setting limits so errors do not exhaust resources

Quarantines and retries can also consume resources:

- A huge failed record can occupy significant heap when saving raw payloads.
- An unbounded DLQ can fill up disks.
- Unlimited retries can cause endless loops.
- A batch with too many errors can generate massive log volume.
- A record with excessive nesting or huge strings can exhaust parser resources.

Jackson Core provides `StreamReadConstraints` in supported versions to cap nesting depth and string/number lengths. Additionally, cap:

- Total file or request body size.
- Maximum size per record.
- Retry count and total retry duration.
- Quarantine/DLQ capacity and retention.
- Maximum error rate before halting the batch.

Some systems enforce error thresholds—for example, halting a batch if the rejected record ratio exceeds 5%. Thresholds must be defined from business requirements, not chosen arbitrarily. For financial data, even one error may warrant stopping; for telemetry, the allowed ratio may be higher.

## 16. Designing policies with explicit configuration

Instead of scattering catch blocks and conditionals across code, model the policy explicitly:

~~~java
public enum FailureMode {
    FAIL_FAST,
    QUARANTINE_AND_CONTINUE
}

public record ImportPolicy(
        FailureMode failureMode,
        int maxRejectedRecords,
        double maxRejectedRatio,
        boolean publishPartialOutput
) {
    public void checkThreshold(long total, long rejected) {
        if (rejected > maxRejectedRecords) {
            throw new IllegalStateException(
                    "Rejected record count exceeded the configured limit"
            );
        }

        if (total > 0
                && ((double) rejected / total) > maxRejectedRatio) {
            throw new IllegalStateException(
                    "Rejected record ratio exceeded the configured limit"
            );
        }
    }
}
~~~

The pipeline can use the policy to decide:

- Syntax errors always halt the document.
- Mapping/validation errors are quarantined if the mode allows.
- Exceeding the rejected threshold halts the batch.
- Partial output is published only if `publishPartialOutput` is enabled.

Never allow configuration to turn an I/O error into a skippable record error. Policies must preserve error classification and safe recovery boundaries.

## 17. Pre-implementation design checklist

Before choosing continue-on-error, answer these questions:

1. Is a record delimited by an array element, NDJSON line, broker message, or other framing?
2. Did the parser finish parsing the record before mapping/validation can fail?
3. If JSON syntax is invalid, can the next record boundary be located reliably?
4. Which errors are record-level and which must halt the entire pipeline?
5. Where are failed raw payloads stored, for how long, and who has access?
6. Is partial output published? How does batch status reflect that?
7. If retrying, how are duplicate side effects prevented?
8. Is the checkpoint committed alongside output, or in what order?
9. What will the pipeline do if the DLQ is full or unwritable?
10. Are limits enforced on record size, retry count, error rate, and quarantine capacity?

If questions about record boundaries or output integrity remain unanswered, start with fail-fast. Enable record-level continuation only when you can prove the parser and output stay in a valid state.

## 18. Conclusion

The policy to halt a document or quarantine failed records must depend on error type, record boundaries, and integrity requirements. Syntax errors in a single JSON document usually destroy the ability to locate where to continue; never skip ahead arbitrarily. When an element has parsed completely into a `JsonNode` before failing mapping or validation, that individual element can be isolated. NDJSON isolates syntax per line because each record gets its own parser. Whether choosing fail-fast or partial success, retain error metadata, protect raw payloads, bound DLQs/retries, write outputs safely, and report batch status explicitly. A pipeline should continue only when data boundaries and output writeability remain trustworthy.
