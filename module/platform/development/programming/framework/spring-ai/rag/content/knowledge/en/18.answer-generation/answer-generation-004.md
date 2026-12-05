# Structured Answers and Result Schema Validation

A language model typically responds with free-form text. That works well when a user simply needs to read an answer, but creates difficulties when the application has to extract a specific field, display a source list, route a workflow, or persist results into a business system.

Structured output solves this by instructing the model to return data conforming to a predefined structure—usually JSON—and then converting the result into a Java object. With Spring AI, `ChatClient` supports this directly via the `entity(...)` method. The application can describe the structure using a Java record or class, ask the model to produce matching output, and receive back a typed object.

However, successfully parsing JSON into an object does not mean the content is true. An answer can pass schema checks while still fabricating figures, citing nonexistent sources, or violating business rules. Therefore, `SPRING_AI_RAG` needs multi-layer validation: structure, data types, domain constraints, evidence sources, access permissions, and content policy.

This lesson presents how to design DTOs for RAG answers, use structured output in Spring AI, validate schemas, handle errors, and build a workflow that releases results only after verification.

## 1. Why Are Structured Answers Needed?

Suppose a RAG application answers a question about refund policy. If the model only returns plain text:

~~~text
Customers can submit a refund request within 7 days from
the delivery date. Refer to the refund policy, section 4.
~~~

The UI can display the text, but the application cannot reliably determine:

- Whether the answer has sufficient evidence.
- Which chunks the model is citing.
- Whether any part of the question lacked found information.
- Whether to display a warning or ask the user for additional input.
- Whether it is safe to automatically advance the result to the next business step.

If the model returns a structured object:

~~~json
{
  "answer": "Customers can submit a refund request within 7 days from the delivery date.",
  "evidenceStatus": "SUFFICIENT",
  "citations": [
    {
      "chunkId": "refund-policy-v4-section-4"
    }
  ],
  "unresolvedAspects": []
}
~~~

The application can process each field according to its defined data type. The server uses `chunkId` to look up actual source metadata and build citation links. Results can also be verified before display or storage.

Structured output is useful when:

- Results must be mapped into a DTO for further processing.
- The UI needs dedicated fields such as `answer`, `citations`, `status`, or `warnings`.
- The workflow branches based on an enum.
- The application must persist data with an explicit schema.
- Results must be automatically validated before use.
- Downstream components require a stable data contract.

You do not need to force every answer into JSON. If you are only displaying a free-form paragraph, `content()` is simpler and avoids unnecessary conversion overhead.

## 2. Distinguishing Format, Schema, and Correctness

Three concepts are frequently confused:

**Format** describes how data is represented, such as JSON, XML, YAML, or CSV.

**Schema** describes the permitted structure: field names, data types, required fields, enums, and nested structures.

**Correctness** determines whether the content is faithful to evidence and business rules.

For example, the following JSON may be syntactically valid:

~~~json
{
  "answer": "The refund deadline is 90 days.",
  "evidenceStatus": "SUFFICIENT",
  "citations": [],
  "unresolvedAspects": []
}
~~~

It can still be wrong if the policy only allows 7 days. A schema checks types and structure; it does not know what the actual deadline in the documents is.

Therefore, separate these validation layers:

| Validation Layer | Question |
|---|---|
| JSON parsing | Is the string valid JSON? |
| Schema validation | Do fields, types, and structure match the contract? |
| Domain validation | Do values satisfy business rules? |
| Evidence validation | Do citations exist and support the assertions? |
| Authorization | Does the user have permission to view this content and these sources? |
| Output policy | Is the result allowed to be displayed or trigger subsequent actions? |

A result should only be used once it passes every layer required for the use case.

## 3. Designing DTOs for RAG Answers

DTOs should reflect the application's actual needs and avoid asking the model to generate fields that the server can determine more accurately.

For example, an application can use the following records:

~~~java
public enum EvidenceStatus {
    SUFFICIENT,
    PARTIAL,
    INSUFFICIENT
}

public record CitationRef(
    @NotBlank String chunkId
) {}

public record StructuredAnswer(
    @NotBlank String answer,
    @NotNull EvidenceStatus evidenceStatus,
    @NotNull List<@Valid CitationRef> citations,
    @NotNull List<@NotBlank String> unresolvedAspects
) {}
~~~

Field meanings:

| Field | Type | Meaning |
|---|---|---|
| `answer` | `String` | Answer content for the user |
| `evidenceStatus` | `EvidenceStatus` | Level of available evidence |
| `citations` | `List<CitationRef>` | List of chunks used as sources |
| `unresolvedAspects` | `List<String>` | Parts of the question lacking sufficient evidence |
| `chunkId` | `String` | ID of the chunk in the provided context |

Annotations such as `NotBlank`, `NotNull`, and `Valid` are Bean Validation constraints. They validate the object at runtime when the application invokes `Validator`. Do not assume every Bean Validation annotation automatically becomes a constraint inside the JSON Schema generated by Spring AI.

### Ask the Model Only for What It Can Know

The model can select `chunkId` values from the context set and write the answer. The server should retrieve authoritative source details from stored metadata:

- Document title.
- URL or internal path.
- Page and section.
- Document version.
- Effective date.
- Access permissions.
- Owning tenant of the document.

Do not let the model generate URLs, `tenantId`, `accessGroup`, or source paths on its own. Those fields must be resolved from server-managed data.

### Keep DTOs Small and Clear

An overly large schema makes it harder for the model to comply, increases token usage, and introduces unnecessary fields. Start with the fields actually consumed downstream.

If answers span distinct content types, create separate per-use-case DTOs instead of one monolithic DTO packed with dozens of optional fields.

## 4. Structured Output with ChatClient.entity()

Spring AI supports converting chat responses into Java types via `entity(Class)`. When calling this method, Spring AI uses the target type to generate a JSON Schema, instructs the model to follow the schema, and converts the JSON output into an object.

Example:

~~~java
StructuredAnswer answer = chatClient.prompt()
    .system("""
        Answer solely based on evidence in the context.
        Choose evidenceStatus matching the level of evidence.
        Cite only chunkIds that appeared in the context.
        Do not invent citations or unsourced facts.
        """)
    .user(question)
    .call()
    .entity(StructuredAnswer.class);
~~~

Instead of receiving a `String` from `content()`, the application receives a parsed `StructuredAnswer`.

Key point: by default, `entity(...)` guides the model to follow the schema, but does not guarantee the model always returns valid structure. If the model adds prose, omits required fields, returns wrong types, or produces invalid JSON, conversion can fail.

This provides structured output at the `ChatClient` level. It relieves the application from writing manual JSON parsers for common cases.

### Using ParameterizedTypeReference for Generic Types

For collections or generic types, supply the full target type:

~~~java
List<StructuredAnswer> answers = chatClient.prompt()
    .user("Generate a structured answer for each question in the list.")
    .call()
    .entity(new ParameterizedTypeReference<List<StructuredAnswer>>() {});
~~~

Do not use `entity(List.class)` if downstream code needs the element type. Java type erasure prevents `List.class` from expressing that elements are `StructuredAnswer`.

## 5. Schemas Generated from Java Types

Spring AI can generate a JSON Schema from a Java class or record. The schema describes properties, data types, nested structures, and required fields.

Conceptual schema example for `StructuredAnswer`:

~~~json
{
  "type": "object",
  "properties": {
    "answer": {
      "type": "string"
    },
    "evidenceStatus": {
      "type": "string",
      "enum": ["SUFFICIENT", "PARTIAL", "INSUFFICIENT"]
    },
    "citations": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "chunkId": {
            "type": "string"
          }
        },
        "required": ["chunkId"]
      }
    },
    "unresolvedAspects": {
      "type": "array",
      "items": {
        "type": "string"
      }
    }
  },
  "required": [
    "answer",
    "evidenceStatus",
    "citations",
    "unresolvedAspects"
  ]
}
~~~

This schema illustrates structure and is not the exact JSON Schema generated across every version or mapper configuration.

### Schema Design Decisions

- Use enums for fields with a finite set of values.
- Use arrays instead of comma-separated strings for lists.
- Clearly distinguish required fields from nullable/optional fields.
- Specify date/time formats and timezones when needed.
- Keep nesting depth easy to validate.
- Avoid free-text fields when downstream logic expects controlled values.
- Separate model-generated content fields from server-enriched metadata.

If a field may have no value, explicitly decide between `null`, an empty list, or an optional field. Those three representations carry different meanings for parsers and downstream consumers.

## 6. Provider-Native Structured Output

There are two main ways to guide a model to produce structured output.

**Prompt-based structured output:** Spring AI appends formatting instructions and the schema to the prompt. The model is instructed to comply and the application parses the response.

**Provider-native structured output:** Spring AI passes the schema at the provider API level so the provider enforces structural constraints during generation.

Spring AI provides the `useProviderStructuredOutput()` option in the entity specification:

~~~java
StructuredAnswer answer = chatClient.prompt()
    .system("Answer according to the evidence and defined structure.")
    .user(question)
    .call()
    .entity(
        StructuredAnswer.class,
        spec -> spec.useProviderStructuredOutput()
    );
~~~

This reduces formatting failures and trims schema instructions from the prompt. However, native structured output support depends on the provider, model, and supported JSON Schema subset.

Not every provider supports the same schema features. Before enabling in production, verify:

- Whether the specific model supports native structured output.
- Which JSON Schema keywords the provider supports.
- Whether there are limits on enums, nested objects, optional fields, or arrays.
- Whether schema size or nesting depth is capped.
- Behavior when the provider rejects or cannot satisfy a schema.
- How the Spring AI adapter maps native output options.

Provider-native output improves structural compliance; it does not verify factual truth in the content.

## 7. Schema Validation and Self-Correction with validateSchema()

To increase reliability, Spring AI supports `validateSchema()` on the entity specification.

~~~java
StructuredAnswer answer = chatClient.prompt()
    .system("Answer based on context and adhere to the schema.")
    .user(question)
    .call()
    .entity(
        StructuredAnswer.class,
        spec -> spec.validateSchema()
    );
~~~

When `validateSchema()` is enabled, Spring AI uses `StructuredOutputValidationAdvisor` to:

1. Receive the response from the model.
2. Validate the JSON against the target type's schema.
3. If the schema is invalid, append error details to the prompt.
4. Call the model again asking it to fix the structure.
5. Stop once valid or when the retry limit is reached.

By default, the advisor allows up to three repeat attempts; a different count can be configured on `StructuredOutputValidationAdvisor`. Keep in mind each retry is an additional model call, increasing latency and token usage.

You can combine provider-native output with schema validation:

~~~java
StructuredAnswer answer = chatClient.prompt()
    .user(question)
    .call()
    .entity(
        StructuredAnswer.class,
        spec -> spec
            .useProviderStructuredOutput()
            .validateSchema()
    );
~~~

The two mechanisms serve distinct purposes:

- `useProviderStructuredOutput()` asks the provider to constrain formatting directly at the API layer.
- `validateSchema()` checks the received response and asks the model to repair schema failures.

Do not enable unbounded retries. Cap the retry count and monitor cumulative token usage across the whole sequence.

### Customizing Repeat Attempts

If you need to adjust the retry count, configure `StructuredOutputValidationAdvisor` explicitly:

~~~java
StructuredOutputValidationAdvisor validationAdvisor =
    StructuredOutputValidationAdvisor.builder()
        .outputType(StructuredAnswer.class)
        .maxRepeatAttempts(2)
        .build();

ChatClient validatedChatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(validationAdvisor)
    .build();
~~~

When registering a custom advisor, check advisor ordering and default `ChatClient` advisors to avoid accidentally running multiple validation loops. An explicitly registered advisor replaces the corresponding automatic advisor enabled by `validateSchema()`.

## 8. Schema Validation Does Not Replace Bean Validation and Domain Validation

JSON Schema can validate structure, while many business rules must be checked in Java.

Examples:

- `answer` must not be blank.
- `citations` must not be null.
- `chunkId` must belong to the retrieved `Document` list.
- If `status` is `INSUFFICIENT`, the answer must clearly state evidence is insufficient.
- An answer requiring citations must have at least one source.
- The document's effective date must match the query timeframe.
- Content must not exceed UI character limits.

Jakarta Bean Validation can be used:

~~~java
Set<ConstraintViolation<StructuredAnswer>> violations =
    validator.validate(answer);

if (!violations.isEmpty()) {
    throw new InvalidAnswerException(
        "Structured answer failed bean validation"
    );
}
~~~

Annotations like `NotBlank`, `NotNull`, `Size`, `Pattern`, `Min`, and `Max` help validate values. For cross-field rules, write a dedicated domain validator rather than cramming every condition into the schema.

### Verifying Citations Against Server Data

Suppose the application retrieved permitted `Document`s and indexed them in a map by `chunkId`:

~~~java
Map<String, Document> retrievedById =
    retrievedDocuments.stream()
        .collect(Collectors.toMap(
            Document::getId,
            Function.identity()
        ));

for (CitationRef citation : answer.citations()) {
    Document source = retrievedById.get(citation.chunkId());

    if (source == null) {
        throw new InvalidAnswerException(
            "Citation does not belong to retrieved context"
        );
    }
}
~~~

This snippet checks whether each citation points to a chunk in the supplied context. It does not prove the answer's claims are supported by that chunk. Higher-assurance use cases require claim–evidence verification via rules, a dedicated evaluator model, or human review.

After verifying `chunkId`, the server can pull `title`, `page`, `source URL`, and `version` from real metadata to render citations. Never take these fields from model-generated content.

## 9. Multi-Layer Validation Workflow Before Release

A safe pipeline can execute in this order:

~~~mermaid
flowchart TD
    A["Retrieval and Context"] --> B["ChatModel Structured Output"]
    B --> C["Parse into DTO"]
    C --> D{"JSON Schema Valid?"}
    D -->|No| E["Bounded Self-Correction"]
    E --> B
    D -->|Yes| F["Bean Validation"]
    F --> G{"Domain Rules Valid?"}
    G -->|No| H["Reject / Error Handling"]
    G -->|Yes| I["Check Citations and Permissions"]
    I --> J{"Evidence Valid?"}
    J -->|No| H
    J -->|Yes| K["Resolve Sources from Server"]
    K --> L["Return Verified Result"]
~~~

This sequence separates formatting errors from business-rule and evidence errors.

| Step | Example Error | Handling |
|---|---|---|
| Parse | Truncated JSON or prose outside JSON | Conversion fails; optionally request repair |
| Schema | Missing `answer` or invalid enum | `validateSchema` and bounded retry |
| Bean Validation | Blank `answer` or oversized list | Reject DTO |
| Domain | Status contradicts content | Evaluate business rules |
| Citation | `chunkId` absent from context | Drop result or reprocess |
| Authorization | User lacks permission for source | Withhold content and citation |
| Output policy | Content violates policy | Block release or route to review |

Never persist unverified results into business databases or trigger automated actions from them.

## 10. Handling Insufficient Evidence

A well-designed schema should represent situations where the system lacks sufficient evidence. Having only an `answer` field pressures the model into fabricating an answer even when context offers no support.

An enum can be used:

~~~java
public enum EvidenceStatus {
    SUFFICIENT,
    PARTIAL,
    INSUFFICIENT
}
~~~

Meanings:

- `SUFFICIENT`: context holds enough evidence for the question within the defined scope.
- `PARTIAL`: partial evidence exists, while some aspects remain unanswered.
- `INSUFFICIENT`: insufficient evidence to form a reliable conclusion.

The prompt should instruct the model to pick the appropriate status and list missing aspects. The server can enforce rules:

- `INSUFFICIENT`: do not present conclusions as verified facts.
- `PARTIAL`: clearly distinguish sourced parts from missing information.
- `SUFFICIENT`: still verify citations before displaying.

Do not use a model-reported `confidence` field as proof an answer is correct. If confidence scores are needed, define calibration and evaluate them on labeled datasets.

## 11. Retrieving Both the DTO and ChatResponse Metadata

In a production application, beyond the DTO, you may need token usage, model metadata, finish reason, or tracing details.

Spring AI supports `responseEntity()` to return both the `ChatResponse` and the structured entity:

~~~java
var response = chatClient.prompt()
    .user(question)
    .call()
    .responseEntity(
        StructuredAnswer.class,
        spec -> spec
            .useProviderStructuredOutput()
            .validateSchema()
    );

StructuredAnswer answer = response.entity();
ChatResponse rawResponse = response.response();

var usage = rawResponse.getMetadata().getUsage();
~~~

This is useful for:

- Recording token usage.
- Tracking model and generation metadata.
- Measuring the cost of validation retries.
- Linking the DTO to the request trace.
- Analyzing failed model responses.

When `validateSchema()` performs multiple calls, token usage accumulates across attempts. Use the returned metadata to track total cost rather than counting only the final attempt.

Do not log full prompts or contexts if they contain sensitive data. Store request ID, model ID, schema version, token counts, validation status, and context hashes instead.

## 12. Streaming and Structured Output

`entity(...)` requires a complete response from the model and belongs to the `call()` flow. It is not a typed-object streaming API. When using `stream()`, Spring AI emits content chunks over time before a complete object exists to validate against a schema.

If the UI needs to show progress, you can:

- Display a "processing" indicator during generation.
- Wait for the complete structured output before rendering fields.
- Stream plain-text explanations for non-transactional prose, then invoke a separate structured output step when schema-validated data is needed.
- Buffer the full output and parse/validate before passing downstream.

Never send partial, incomplete JSON fragments to services that execute actions. Whenever schema validation is required, release data only after receiving the full payload and passing validation.

## 13. Custom StructuredOutputConverter

In special cases, the application can pass a `StructuredOutputConverter<T>` directly to `entity(...)`. Spring AI provides several converters:

| Converter | Purpose |
|---|---|
| `BeanOutputConverter` | Converts JSON into a Java bean or record |
| `MapOutputConverter` | Converts JSON into a `Map` |
| `ListOutputConverter` | Converts lists in a format supported by the converter |
| Custom converter | Handles custom formatting or parsing rules |

`BeanOutputConverter` is usually sufficient for structured JSON. A custom converter fits cases where a model wraps JSON in Markdown fences or the application needs a different format.

Conceptual custom converter example:

~~~java
public final class AnswerOutputConverter
        implements StructuredOutputConverter<StructuredAnswer> {

    private final BeanOutputConverter<StructuredAnswer> delegate =
        new BeanOutputConverter<>(StructuredAnswer.class);

    @Override
    public String getFormat() {
        return delegate.getFormat();
    }

    @Override
    public String getJsonSchema() {
        return delegate.getJsonSchema();
    }

    @Override
    public StructuredAnswer convert(String source) {
        String json = extractJsonPayload(source);
        return delegate.convert(json);
    }

    private String extractJsonPayload(String source) {
        // Only strip well-defined formatting wrappers.
        // Do not search for and parse arbitrary JSON snippets inside prose.
        return source.trim();
    }
}
~~~

This snippet is a skeleton. `extractJsonPayload` must be implemented for the actual format and covered by tests. Do not write a parser so permissive that it accepts multiple JSON fragments or ignores unverified surrounding content.

With a custom converter, if `getJsonSchema()` returns a valid schema, schema validation and provider structured output mechanisms can use that schema as supported by your version. For non-JSON-Schema formats such as CSV or YAML, write dedicated validation; do not assume `validateSchema()` validates non-JSON structures.

## 14. Schema Versioning and Downstream Compatibility

Schemas evolve over time. For example, version one might only contain `answer` and `citations`, while a later version adds `evidenceStatus` or `unresolvedAspects`.

Track:

- DTO/schema version.
- Prompt version.
- Model/provider revision.
- Parser/converter version, if applicable.
- Domain validation rules.
- Migration strategy for persisted data.

When changing a schema:

1. Identify which fields are added, removed, or change type.
2. Verify whether the provider supports the updated schema.
3. Check whether downstream consumers depend on old fields.
4. Use explicit versions if records are stored long-term.
5. Run tests against both old and new response payloads.
6. Roll out in phases if multiple services read the DTO.

Additive changes can be easier to keep compatible, though you still must check whether new fields are required and how the provider handles `additionalProperties`.

Never let the model choose the schema version. The server must determine the target schema for the request and verify the version before consuming results.

## 15. Security When Receiving Structured Output

Structured output does not automatically make content safe. A schema-valid object can still contain dangerous instructions, sensitive data, or spoofed URLs.

Principles:

- Treat every model-generated field as untrusted data.
- Never pass the `answer` field directly into SQL, shell commands, or unescaped HTML.
- Never let the model decide tenant, role, or access permissions.
- Citation IDs must belong to the `Document` set supplied by the server.
- Resolve URLs, titles, and sources from server metadata.
- Bound string lengths, element counts, and nesting depth.
- Never write sensitive data to unprotected logs.
- Never trigger transactions solely because a DTO passed validation.
- Require a separate approval step for actions with external side effects.

Prompt injection inside RAG documents can still influence generated content. JSON Schema only constrains output shape; it does not prevent the model from obeying malicious instructions embedded in context. Keep system instructions separate from reference data and verify all actions on the server.

## 16. Common Pitfalls and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| `entity()` throws parse error | Model adds prose or Markdown fences | Tighten prompt, use native output, or use a controlled converter |
| Missing required field | Model ignores schema | Enable `validateSchema()` with bounded retries |
| Invalid enum | Model returns value outside allowed set | Use explicit enums and schema validation |
| Valid JSON but wrong content | Schema does not check truth | Domain and evidence validation |
| Nonexistent citation | Model fabricates chunk ID | Check IDs against retrieved context |
| Valid object but oversized list | Missing domain bounds | Bean Validation with `@Size` and downstream limits |
| Retries drive up cost | Repeated schema correction loops | Cap repeat attempts and monitor tokens |
| Provider rejects schema | Schema uses unsupported features | Simplify schema or use prompt-based mode |
| Streaming cannot parse DTO | `entity()` does not support `stream()` | Wait for complete response before parsing |
| Schema change breaks service | Incompatible downstream consumers | Version contracts and run contract tests |
| Fake citation URL | Trusting model-generated fields | Resolve sources from server metadata |
| Schema-valid output holds dangerous content | Confusing schema validation with safety | Apply output policy and authorization separately |

When investigating, log the status of each layer: parse, schema, Bean Validation, domain, evidence, and authorization. A generic "invalid output" error is not enough to tell whether to fix the prompt, schema, model, or retrieved data.

## 17. Lab Exercise: Building a Schema-Validated RAG Answer

Use a mock corpus covering refund, shipping, and warranty policies.

1. Create a `StructuredAnswer` record containing `answer`, `evidenceStatus`, `citations`, and `unresolvedAspects`.
2. Create an `EvidenceStatus` enum with three values: `SUFFICIENT`, `PARTIAL`, and `INSUFFICIENT`.
3. Retrieve several `Document`s while preserving `chunkId` and source metadata.
4. Configure `ChatClient` to ask the model to return `StructuredAnswer`.
5. Run `entity(StructuredAnswer.class)` and observe JSON parsing.
6. Enable `useProviderStructuredOutput()` if supported by your model/provider.
7. Enable `validateSchema()` for bounded structural validation and self-correction.
8. Use Jakarta Bean Validation to check blank fields, nulls, and list sizes.
9. Verify every citation `chunkId` belongs to the retrieved `Document` set.
10. Resolve `title`, `page`, and `URL` from server metadata instead of trusting model-reported data.
11. Test a question with no evidence and confirm status is appropriately `INSUFFICIENT` or `PARTIAL`.
12. Test JSON with missing fields, invalid enums, and fake citations to verify every validation layer.
13. Use `responseEntity()` to record token usage and validation retry counts.
14. Re-run the benchmark with labeled questions, measuring schema pass rate, citation accuracy, and answer correctness.

The exercise succeeds when the application releases only parsed objects that pass all required validations; citations must point to real sources in context; insufficient-evidence cases must be represented clearly; and schema errors must not trigger infinite retry loops.

## 18. Pre-Release Checklist for Structured Answers

- [ ] DTO matches the exact data contract required downstream.
- [ ] Required fields, optional fields, `null`, and empty lists are clearly defined.
- [ ] Enums and strict types are used for fields with finite value sets.
- [ ] `entity()` is used when a Java object is needed instead of free text.
- [ ] Generic types use `ParameterizedTypeReference` appropriately.
- [ ] Provider-native structured output capability is verified.
- [ ] `validateSchema()` is enabled when needed with bounded retry attempts.
- [ ] Bean Validation and domain invariants are checked independently.
- [ ] Citation IDs are verified against retrieved context.
- [ ] Source metadata is resolved from the server.
- [ ] Missing evidence and out-of-scope questions are handled properly.
- [ ] Token usage and retry costs are measured.
- [ ] `entity()` is not used as a streaming API.
- [ ] Schemas and DTOs are versioned when persisted long-term.
- [ ] Output passes authorization and policy checks before use.
- [ ] No business actions are triggered solely on a model-generated object.

Structured output helps `SPRING_AI_RAG` turn free-form answers into typed data for reliable processing. Spring AI provides `entity()`, JSON Schema generation, provider-native structured output, and `validateSchema()` to improve structural reliability. Yet a schema only checks shape; the application must still verify business rules, citations, access permissions, and evidence support before releasing results.

## 19. References

- Spring AI Reference — Structured Output: https://docs.spring.io/spring-ai/reference/api/structured-output.html
- Spring AI Reference — Schema Validation and Self-Correction: https://docs.spring.io/spring-ai/reference/api/structured-output/validation.html
- Spring AI Reference — Provider-Native Structured Output: https://docs.spring.io/spring-ai/reference/api/structured-output/native.html
- Spring AI Reference — Output Converters: https://docs.spring.io/spring-ai/reference/api/structured-output/converters.html
- Spring AI Reference — ChatClient API: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Jakarta Bean Validation: https://jakarta.ee/specifications/bean-validation/
