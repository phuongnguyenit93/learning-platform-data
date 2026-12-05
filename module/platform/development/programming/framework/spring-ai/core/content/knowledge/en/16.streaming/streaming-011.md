# Limitations of Object Conversion When JSON Is Incomplete

## Lesson Objectives

After this lesson, you will be able to:

- Explain why a streaming chunk is usually not yet complete JSON.
- Distinguish chunk boundaries, token boundaries, and JSON document boundaries.
- Convert streaming content into a Java object after the stream completes.
- Limit accumulated data size and handle failed or cancelled streams.
- Recognize when an incremental parser or framed record format is needed.
- Validate objects after parsing and avoid using incomplete data in business logic.

## The Problem: JSON Is Generated Incrementally, but Objects Require Completeness

Structured output is commonly used when an application needs an object with well-defined fields, such as invoice details, ticket classification, or document extraction results. With a synchronous call, the application receives the response after the model finishes and can then convert the content into a Java type.

Streaming works differently. The model emits content in multiple parts over time. A JSON object can be split across multiple chunks: the first chunk contains only the opening brace and one field, the next contains part of a string, and a later chunk finally closes the object. When the first chunk arrives, there is not yet enough data to deserialize a complete object.

For example, suppose the model intends to produce:

```json
{
  "invoiceNumber": "INV-2026-015",
  "currency": "VND",
  "totalAmount": 1250000,
  "needsReview": false
}
```

However, the stream may emit parts like this:

```text
Chunk 1: { "invoiceNumber": "INV-
Chunk 2: 2026-015", "currency": "V
Chunk 3: ND", "totalAmount": 1250
Chunk 4: 000, "needsReview": false
Chunk 5: }
```

This is purely an illustrative example. Actual chunk boundaries are determined by the provider, transport protocol, and adapter. A chunk does not necessarily align with one token, one JSON field, one line, or even a complete character.

If you invoke a JSON parser on each individual chunk, most calls will fail because the data does not yet form a valid JSON document. If you try to convert as soon as a few fields appear, the application can end up with an incomplete object and mistakenly treat it as a complete result.

## Why Can't Each Chunk Be Parsed as Standalone JSON?

JSON is a document format with nested structure. An object is only complete once all required braces, strings, values, and delimiters have been received.

Cases where a chunk can split at any position:

- Mid-field name, such as `"invoiceN` and `umber"`.
- Between two characters of a string, including escape sequences like `\\u` and the following hex digits.
- Between the integer and fractional parts of a number.
- Mid-boolean value, such as `tru` and `e`.
- Between the opening and closing delimiters of nested objects or arrays.
- Right before a comma or the final closing brace.

Consequently, these approaches are unsafe:

- Calling `ObjectMapper.readValue(chunk, Dto.class)` on every chunk.
- Constructing an object by splicing fields based on string positions.
- Using regex to extract field names and values from incomplete text.
- Treating the first `}` as the end of the entire JSON; it might close a nested object or appear inside a string.
- Assuming one chunk corresponds to one token or one line.

Waiting until the stream completes normally before parsing the full JSON is simpler and safer for a single JSON document.

## Distinguishing Completion Milestones

Several distinct milestones must be separated:

| Milestone | Meaning | Can the Object Be Deserialized Yet? |
|---|---|---|
| First chunk received | Model has begun emitting content. | Not yet, unless the protocol uses self-contained complete records. |
| A JSON field received | Partial data may be readable. | Should not yet create a complete business object. |
| Object closing brace received | Closing brace was seen, yet the whole stream may not have ended cleanly or may have trailing text. | Wait and verify the full document against the contract. |
| Stream completes normally | Publisher emits `onComplete` after all data. | Can parse the entire document and then validate. |
| Stream errors or is cancelled | A complete result was not received cleanly. | Must not treat already-received parts as a complete object. |

Seeing a `}` brace is insufficient proof that the request finished. Trailing text, unexpected multiple objects, or an immediate subsequent error may still occur. For a single JSON object, wait for stream completion, then parse and verify the content conforms strictly to the contract.

## Distinguishing `call().entity(...)` from Streaming

With a full call, Spring AI can convert the response to a Java type after the model returns the result:

```java
InvoiceExtraction invoice = chatClient.prompt()
    .system("Extract invoice information according to the InvoiceExtraction structure.")
    .user(invoiceText)
    .call()
    .entity(InvoiceExtraction.class);
```

`call()` waits for the complete result; `entity(...)` converts the output into a Java type via Spring AI's converter. The application still needs to validate the object after conversion.

With streaming, the API is typically used to receive text or response events incrementally:

```java
Flux<String> chunks = chatClient.prompt()
    .system("Return only a valid JSON object matching the described schema.")
    .user(invoiceText)
    .stream()
    .content();
```

`Flux<String>` contains content segments, not a complete JSON string in every element. Do not assume you can call `entity(InvoiceExtraction.class)` on each chunk. Choose your goal explicitly: display text progressively, or accumulate and convert to an object upon completion.

## The Simple Approach: Accumulate Chunks, Then Deserialize

For a bounded-size JSON object, chunks can be accumulated into a buffer within a single subscription. When the publisher completes, convert the full string into a Java type.

Example DTO definition:

```java
public record InvoiceExtraction(
    @NotBlank String invoiceNumber,
    @NotNull LocalDate invoiceDate,
    @NotBlank String currency,
    @NotNull @DecimalMin("0.00") BigDecimal totalAmount,
    boolean needsReview
) {}
```

Service collecting the full text:

```java
@Service
public class InvoiceExtractionService {

    private static final int MAX_JSON_CHARS = 20_000;

    private final ChatClient chatClient;
    private final ObjectMapper objectMapper;
    private final Validator validator;

    public InvoiceExtractionService(
        ChatClient chatClient,
        ObjectMapper objectMapper,
        Validator validator
    ) {
        this.chatClient = chatClient;
        this.objectMapper = objectMapper;
        this.validator = validator;
    }

    public Mono<InvoiceExtraction> extract(String invoiceText) {
        return chatClient.prompt()
            .system("""
                Extract invoice information.
                Return only a valid JSON object without Markdown fences.
                Do not guess unreadable fields; set needsReview=true.
                """)
            .user(invoiceText)
            .stream()
            .content()
            .collect(
                StringBuilder::new,
                (buffer, chunk) -> {
                    if (buffer.length() + chunk.length() > MAX_JSON_CHARS) {
                        throw new IllegalStateException("JSON output exceeded limit");
                    }
                    buffer.append(chunk);
                }
            )
            .map(StringBuilder::toString)
            .map(this::parseAndValidate);
    }

    private InvoiceExtraction parseAndValidate(String json) {
        try {
            InvoiceExtraction value = objectMapper
                .readerFor(InvoiceExtraction.class)
                .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
                .readValue(json);

            Set<ConstraintViolation<InvoiceExtraction>> violations =
                validator.validate(value);

            if (!violations.isEmpty()) {
                throw new InvalidAiOutputException("Invalid invoice data");
            }
            return value;
        } catch (JsonProcessingException ex) {
            throw new InvalidAiOutputException("Model returned invalid JSON", ex);
        }
    }
}
```

This example assumes the application has configured Jackson `ObjectMapper`, Bean Validation `Validator`, and the `InvalidAiOutputException` exception. Import the corresponding Java, Reactor, Spring AI, Jackson, and Validation types.

Key points in the pipeline:

1. `.stream().content()` emits text segments.
2. `collect(...)` accumulates chunks in a per-subscription buffer.
3. The publisher emits the combined value only when the stream completes normally.
4. `.map(this::parseAndValidate)` parses the entire JSON and validates the object.
5. If upstream errors or is cancelled, the parse step does not run as a successful completion.

The `MAX_JSON_CHARS` limit protects the application from accumulating an oversized response. This is an application character cap, not a model token limit. Also configure output limits at the provider if supported.

## Why Wait for Normal Stream Completion?

Reactor's `collect(...)` emits its result when upstream completes. If upstream emits an error, the aggregated `Mono` also errors and does not emit the accumulated string as a successful result. If the subscription is cancelled, the pipeline stops and produces no complete object.

This distinguishes three states:

- **Completed:** enough content exists to attempt parsing.
- **Errored:** the request did not produce a complete document; transition to error handling.
- **Cancelled:** user or system stopped the stream; received data is merely unfinished content.

Do not catch errors and then parse whatever remains in the buffer as if it were a successful result. If business logic wants to keep partial data for debugging, store it with an `INCOMPLETE` status and apply appropriate security and retention policies.

## Checking Whether JSON Is Exactly One Document

Even when parsing succeeds, the application should verify the response conforms to the contract:

- No Markdown code fences around the JSON if the API expects raw JSON.
- No preamble or explanatory text before/after the object.
- No multiple concatenated objects when only one object is expected.
- No missing required fields or unexpected null values.
- No enum, numeric, date, or currency values outside allowed domains.

Jackson normally reports an error when content cannot be mapped to the target type. If your parser configuration ignores trailing tokens, consider enabling trailing-token rejection for single-object contracts. Do not slice strings from the first `{` to the last `}` to “fix” output; doing so can hide extra data or unsafe content.

## Parseable JSON Does Not Guarantee Valid Data

Converting to an object only confirms the content could be mapped into a Java type at the converter level. Additional checks are required:

| Validation Layer | Example |
|---|---|
| Syntax | JSON parses successfully. |
| Structure | `invoiceNumber`, `currency`, `totalAmount`, and required fields are present. |
| Data types | Dates parse as `LocalDate`, amounts as `BigDecimal`. |
| Value domain | Amounts are non-negative; currency is in the supported code list. |
| Consistency | Invoice date is valid; totals reconcile with source data where cross-checkable. |
| Grounding | Model did not fabricate unreadable invoice numbers or amounts. |
| Business authorization | Do not automatically trigger payments or ledger entries based solely on model output. |

You can use `@NotBlank`, `@NotNull`, `@PositiveOrZero`, `@Size`, and custom validators. Checks requiring authoritative data, such as verifying a transaction, must call the source system.

## Memory and Output Length Limits

Accumulating full JSON keeps parsing simple, yet requires size bounds. If a model generates a huge object or fails to stop, `StringBuilder` can keep growing.

Measures to apply:

- Set output token limits via provider options if supported by the model.
- Set character or byte caps in the application-layer buffer.
- Set timeouts for the entire request and handle cancellation.
- Cap concurrent streams system-wide or per tenant.
- Avoid `cache()`, `replay()`, or multiple subscriptions just to re-read the same content if that could call the model multiple times or retain data long.
- Persist full responses only after parsing and validation succeed; if storing partial content, attach a distinct status.

Java string length is measured in UTF-16 code units, not UTF-8 bytes or tokens. If limits are defined in bytes, measure size after UTF-8 encoding. If limits are defined in tokens, use a tokenizer or estimator appropriate for the model.

## When Is an Incremental Parser Needed?

For a single moderately sized JSON object, accumulating then parsing is usually easier to understand and test. An incremental parser is only necessary when:

- The JSON is huge and cannot be held entirely in memory.
- The application must process elements of a large array as soon as enough data arrives.
- The output protocol is designed to allow consuming each record independently.
- Latency requirements force the application to process data fields before the entire document ends.

An incremental parser must maintain syntactic state across chunks. It must understand strings, escapes, nested objects, arrays, numbers, and incomplete tokens. It cannot be replaced by parsing individual chunks independently.

With Jackson, streaming/token parser and non-blocking parser APIs exist for suitable cases. Using a non-blocking parser requires managing byte feeders, parser states, and insufficient-input tokens. Implement this only with a clear reason and test thoroughly with chunks split at every possible boundary.

Even when a parser detects a field early, the application still must determine whether that field is reliable enough to use. An object should only be committed to business workflows once the entire record is complete and passes validation.

## Another Option: NDJSON or Framed Records

If a use case genuinely needs multiple independent results over time, design the output protocol as separate JSON records—for example, JSON Lines (NDJSON): each line is one complete JSON object.

```text
{"type":"progress","step":"extracting"}
{"type":"field","name":"invoiceNumber","value":"INV-2026-015"}
{"type":"field","name":"totalAmount","value":1250000}
{"type":"complete","needsReview":false}
```

With line-based framing, the application accumulates chunks until a newline arrives, then parses each complete record. A single line can still be split across multiple chunks, so you must still buffer the current line. Never parse each raw chunk as an independent line.

Models do not automatically guarantee valid NDJSON merely because a prompt asks for it. Define a schema per event type, validate ordering, reject records with missing fields, and provide an explicit termination mechanism. If a provider supports constrained output per record, verify actual capabilities before relying on it.

For web applications, another option is having the server emit SSE events typed as `chunk`, `complete`, and `error`. Model content can be sent in `chunk` events while `complete` is emitted only after the server parses and validates the object. This is an application-designed protocol, not an automatic format built into the model.

## Do Not Subscribe Twice to Both Display and Parse

A `Flux` from a model call is typically a publisher that triggers a request upon subscription. Calling `subscribe()` to display chunks and then calling `collect(...)` on the same pipeline can create two subscriptions and execute two model calls.

Avoid writing code like this:

```java
Flux<String> chunks = chatClient.prompt()
    .user(promptText)
    .stream()
    .content();

chunks.subscribe(ui::sendChunk);
chunks.collectList().subscribe(this::parseAll);
```

This snippet can trigger two upstream executions. If you need both preview emission and accumulation for parsing, design a single pipeline with one subscription that distributes events from the same source, or have the client display text while the server accumulates in the same flow before emitting a completion event.

Do not blindly use `share()` or `cache()` to avoid re-calling the model. They change lifecycle and data-sharing behavior, potentially keeping streams in memory or failing to serve late subscribers as expected. Use them only when semantics, cancellation, and cache bounds are clearly defined.

## Error Handling, Retries, and Unfinished Results

Errors can happen before or after several chunks arrive:

- Provider timeout or disconnect.
- Rate limit or authentication error.
- Stream cancelled by client.
- Application buffer limit exceeded.
- Model stops at token limit and JSON is truncated.
- Stream completes, yet JSON has invalid syntax or schema.

Classify errors before handling:

| Case | Recommended Behavior |
|---|---|
| Transient network error before emitting content | Bounded retry with backoff may be used. |
| Error after emitting partial JSON | Mark incomplete; do not parse into a successful object. |
| Client cancel | Stop subscription; do not save partial data as final result. |
| Buffer limit exceeded | Stop stream and return limit-exceeded status. |
| Invalid JSON after stream completes | Record formatting error; may request rerun under retry-limit policy. |
| Valid JSON but invalid business rules | Reject or route to review; do not infinitely retry the exact same prompt. |

Do not retry silently after sending partial JSON to the client. If a retry produces a new object, the client might splice the start of the old run with the rest of the new run. When retrying is necessary, create a new generation/request ID and clearly signal that the previous stream failed.

## Testing JSON Conversion from Streaming

Unit tests should use fake chunks simulating various split patterns:

1. Complete JSON in a single chunk.
2. JSON split mid-field name.
3. JSON split between two characters of a string.
4. JSON split inside an escape sequence.
5. JSON with nested objects and arrays.
6. Final chunk missing closing braces.
7. Stream emitting an error after several chunks.
8. Stream cancelled before completion.
9. Size exceeding buffer limit.
10. Parseable JSON missing required fields or violating value domains.

Example testing a Reactor pipeline with `StepVerifier`:

```java
Flux<String> chunks = Flux.just(
    "{\"invoiceNumber\":\"INV-",
    "2026-015\",\"currency\":\"VND\",",
    "\"totalAmount\":1250000,\"needsReview\":false}"
);

StepVerifier.create(parseInvoice(chunks))
    .assertNext(invoice -> {
        assertThat(invoice.invoiceNumber()).isEqualTo("INV-2026-015");
        assertThat(invoice.totalAmount()).isEqualByComparingTo("1250000");
    })
    .verifyComplete();
```

This test checks assembling arbitrarily split chunks before parsing. Write separate tests verifying that errored or cancelled streams do not emit objects and that buffer overflows are handled properly.

Integration tests with a real provider should verify:

- Whether the stream completes normally and emits complete JSON.
- Whether the provider adds code fences or preambles despite the prompt requesting raw JSON.
- Whether the finish reason indicates truncated output.
- Whether final metadata is available.
- Whether actual response sizes remain within limits.

Do not assert model JSON verbatim as a constant across every run. Parse and validate fields, value domains, missing-data flags, and grounding across a representative suite of scenarios.

## Security When Processing JSON from Models

Structured JSON does not equate to trustworthy data. Before using an object in business workflows:

- Validate every field and enforce length limits.
- Use enums/allowlists for finite value sets.
- Never use model-generated strings as SQL, shell commands, or executable expressions.
- Verify sensitive facts against authoritative systems.
- Check user permissions before saving or performing actions.
- Do not log full JSON if it contains personal data or secrets.
- Bound buffers so large responses cannot cause excessive memory consumption.

Prompt injection can appear inside source text fed to the model. Instructing the model to output schema-compliant JSON does not prevent it from following malicious instructions inside source data. The backend must enforce controls on tools, retrieved data, and business actions.

## Implementation Checklist

- [ ] Decided whether output is a single JSON document or multiple independent records.
- [ ] Never parse individual chunks as complete JSON.
- [ ] Parse the JSON document only after the stream completes normally.
- [ ] Bounded characters/bytes/tokens and concurrent streams.
- [ ] Distinguished error, cancel, and normal completion.
- [ ] Never persist partial content as a completed object.
- [ ] Validate schema, value domains, and business rules after parsing.
- [ ] When incremental parsing is needed, use a stateful parser or explicit framing.
- [ ] Avoid unintended multiple subscriptions on the same model call.
- [ ] Tested chunk splits, malformed JSON, overflow, errors, and cancellation.

## Key Takeaways

- A streaming chunk is not a standalone JSON document; chunk boundaries can fall between any characters or tokens.
- For a single JSON object, the simple approach is bounded accumulation followed by parsing after normal stream completion.
- `ChatClient.call().entity(...)` converts full responses; `stream().content()` emits text segments and does not automatically build complete objects per chunk.
- Errored or cancelled streams must never treat received fragments as successful results.
- Parseable JSON still requires schema, value-domain, consistency, and grounding validation.
- Incremental parsers must maintain syntactic state; NDJSON requires record framing and still needs buffering for incomplete lines.
- Bound memory, avoid duplicate subscriptions, control retries, and test arbitrary chunk split positions.
