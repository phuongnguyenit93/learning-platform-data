# Verifying Chat, Streaming, Multimodal, and Structured Output Capabilities

When integrating a provider into Spring AI, being able to create a `ChatModel` or start `ChatClient` only confirms part of the configuration. The application must also verify whether the actual model and endpoint support the capabilities the business logic requires: role-based chat, streaming, multimodal inputs, and structured output.

Capabilities can differ between two providers, across models from the same provider, or across endpoints and API versions. Therefore, test against the exact combination of provider, model ID, region/deployment, and starter you plan to deploy. This article explains how to build a capability matrix, write smoke and integration tests, evaluate non-deterministic outputs, and record limits so the application can choose appropriate behavior.

## 1. Capabilities as a contract to verify

In Spring AI, applications typically call models through shared abstractions such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`. A provider integration translates these types to the provider's native API. Abstractions reduce coupling to a specific SDK, but they do not invent features that the model or endpoint lacks.

For example, an application may compile cleanly when calling `ChatClient.stream()`, yet the target model or endpoint might not support streaming. Similarly, the API can map a response into a record, but that does not guarantee the model produces schema-compliant data or that the provider supports constrained JSON output.

Distinguish three layers:

1. **Available API:** the Spring AI version provides methods or types to represent the capability.
2. **Provider/model support:** the starter, endpoint, and model ID actually implement that capability.
3. **Safe application usage:** the service validates inputs, validates outputs, handles errors, and enforces appropriate permissions.

A capability should only be considered ready once all three layers have been verified to the required degree.

```mermaid
flowchart TD
    A[Choose provider, model, and endpoint] --> B[Verify API and starter]
    B --> C[Run smoke test on live service]
    C --> D[Verify specific capability]
    D --> E[Evaluate quality and limits]
    E --> F{Meets requirements?}
    F -->|Yes| G[Record Supported and enabled config]
    F -->|Unsupported| H[Record Unsupported]
    F -->|Test error| I[Investigate config or integration]
    F -->|Insufficient evidence| J[Record Not verified]
```

## 2. Build a capability matrix before integrating

Before writing tests, define the tasks and required evidence. The matrix below is a starting template; it is not an assertion that any specific provider supports all features.

| Capability | What to verify | Minimum evidence |
|---|---|---|
| Basic chat | Send a user message and receive assistant content | Request succeeds, content is non-empty, errors are mapped in a handleable way |
| Message roles | System/user messages are conveyed with proper semantics | Prompt test with system instructions and appropriate evaluation criteria |
| Chat response | Required content and metadata are present | Verify content, finish reason, or usage when returned by the provider |
| Streaming | Streaming API works on the target endpoint/model | Chunks arrive, stream completes or errors cleanly, cancellation is handled |
| Structured output | Response maps into a schema/DTO and passes validation | Parsing succeeds, required fields and business rules are valid |
| Multimodal input | Model accepts the right media type, MIME type, and size | Request with media succeeds, response reflects the test information |
| Limits and operations | Context, tokens, rate limits, timeouts, quotas, and latency | Measured results or reproducible errors under recorded conditions |

Each result should have an explicit status:

- **Supported:** tested on the exact model/endpoint and passed criteria.
- **Unsupported:** documentation or testing confirms the capability is not supported in this combination.
- **Failed:** the capability was expected to be supported but the test failed; investigate configuration, permissions, request payload, or adapter.
- **Not verified:** insufficient documentation or test evidence so far.
- **Conditional:** works only when specific conditions are met, such as a different model, API version, file limits, or a specific response format.

Do not conflate `Unsupported` with `Failed`. A 401 error may indicate bad credentials rather than proving the model does not support chat. A 400 error may stem from an invalid payload rather than proving the entire capability is unsupported.

## 3. Pin down the test environment

Capability results are meaningful only when you know the exact combination tested. Record at least:

- Provider name and endpoint type being called.
- Exact model ID, deployment, or region if applicable.
- API version and Spring AI / provider starter version.
- JDK and Spring Boot versions.
- Test timestamp, environment, and sample dataset.
- Capability tested, pass/fail criteria, and request ID or correlation ID if provided.

Never include API keys in reports. When saving requests/responses for investigation, strip credentials, personal information, and sensitive data. For services that swap models behind an alias, record the resolved model ID or fingerprint returned by the provider if available, since aliases can be updated over time.

Use a dedicated profile for integration tests and environment variables for credentials. Everyday unit tests should not require connecting to a provider. Integration tests calling live services should have clear quotas, run-count limits, and timeouts.

## 4. Testing basic chat and message roles

Basic chat is the first verification step. Send a short question, retrieve the content, and confirm the response is non-empty. Do not assert exact character-by-character matches because models are non-deterministic.

Example with `ChatClient`:

```java
String answer = chatClient.prompt()
        .user("State one benefit of constructor injection in Spring.")
        .call()
        .content();

if (answer == null || answer.isBlank()) {
    throw new IllegalStateException("Provider returned empty chat content");
}
```

Next, test message roles. A test can provide a system message requesting an answer in a specific language or format, then evaluate the response with a rubric. The goal is to verify that the adapter passes roles properly, not to prove the model obeys every instruction unconditionally.

```java
String answer = chatClient.prompt()
        .system("Answer in English, maximum two sentences.")
        .user("What is dependency injection?")
        .call()
        .content();
```

If the application relies on metadata such as finish reason, usage, or model ID, verify those fields separately. Metadata may be absent or differ across providers; make them mandatory criteria only when business logic truly needs them and the provider guarantees them.

## 5. Testing streaming

Streaming lets the application consume responses chunk by chunk instead of waiting for the full text. With `ChatClient`, the standard API is `.stream().content()`, which returns a `Flux<String>`.

```java
Flux<String> chunks = chatClient.prompt()
        .user("Explain the Spring bean lifecycle step by step, one short paragraph per step.")
        .stream()
        .content();
```

An integration test can collect chunks to verify the stream emits data and completes:

```java
List<String> received = chatClient.prompt()
        .user("Write a short paragraph of a few sentences explaining dependency injection.")
        .stream()
        .content()
        .collectList()
        .block(Duration.ofSeconds(60));

assertNotNull(received);
assertFalse(received.isEmpty());
assertTrue(received.stream().anyMatch(chunk -> !chunk.isBlank()));
```

This example verifies that the streaming endpoint emits data and finishes within the timeout. It does not prove the UI receives content incrementally over time, because the adapter or network may coalesce multiple parts into a single chunk. If product requirements demand genuine real-time streaming, measure arrival times of the first chunk and subsequent chunks with a sufficiently long request; also test HTTP/SSE delivery through your actual gateway.

Specific items to verify:

- Does the stream emit its first chunk within an acceptable time?
- Can the chunk contents be concatenated in order to form the answer?
- Does the stream terminate normally, or can it terminate with an exception?
- When the client cancels the subscription or disconnects, is the provider-side request stopped or are resources released according to the adapter's capabilities?
- Are timeouts, backpressure, and concurrent connections bounded?
- Is end-of-stream usage metadata or finish reason available if the application needs it?

Do not assume a stream always contains multiple chunks. Providers may return a single chunk for short responses or coalesce chunks at the transport layer. Evaluate timing and streaming behavior with realistic criteria rather than relying solely on a fixed chunk count.

## 6. Testing structured output

Structured output turns an answer into an object the application can process. Spring AI provides a way to map `ChatClient` results into Java types, such as a record:

```java
record TicketClassification(
        String category,
        boolean urgent,
        String summary) {}

TicketClassification result = chatClient.prompt()
        .user("Classify the following ticket as billing, technical, or account; specify urgency and a summary: " + ticketText)
        .call()
        .entity(TicketClassification.class);
```

Successful API mapping does not mean the content is valid for the business domain. After receiving the object, verify:

- Is the result non-`null`?
- Do required fields have content?
- Does `category` belong to the allowed set of values?
- Is `summary` within length bounds and free of unintended content?
- Is `urgent` handled according to business rules, and does it require staff confirmation?

Example post-mapping validation:

```java
Set<String> allowedCategories = Set.of("billing", "technical", "account");

if (result == null
        || !allowedCategories.contains(result.category())
        || result.summary() == null
        || result.summary().isBlank()) {
    throw new IllegalArgumentException("Structured output failed validation");
}
```

Providers and models may support structured output in different ways: prompt instructions, JSON mode, or schema-constrained responses. Their levels of guarantee differ. When the application requires strict schemas, verify the exact mechanism supported by the provider and test malformed formatting, missing fields, out-of-range values, and responses truncated by token limits.

Do not compare JSON as raw verbatim strings if key ordering or whitespace is not a requirement. Parse into objects, check data types, fields, and business rules. Test both conversion errors and validation failures so the service does not silently consume invalid data.

## 7. Testing multimodal inputs

Some chat models accept messages containing text and media. This capability depends on the model, endpoint, media type, MIME type, size, and how the provider ingests data.

Illustrative example sending a PNG image from a test fixture resource:

```java
Resource imageResource = new ClassPathResource("fixtures/known-object.png");

UserMessage message = UserMessage.builder()
        .text("Describe the main object in the image and state its recognizable colors.")
        .media(new Media(MimeTypeUtils.IMAGE_PNG, imageResource))
        .build();

ChatResponse response = chatModel.call(new Prompt(message));
String description = response.getResult().getOutput().getText();
assertNotNull(description);
assertFalse(description.isBlank());
```

Imports and `Resource` setup are omitted. The fixture file should be a test image with known contents, containing no personal information or sensitive data. Ensure the declared MIME type matches the actual content.

To verify multimodal capabilities, test:

- Does the model accept the specific media types, such as PNG or JPEG?
- What are the maximum file size and resolution limits?
- Is media passed inline, via URL, or through a separate upload mechanism?
- Is there a limit on the number of images, audio duration, or number of parts in one request?
- Are errors distinguishable when media has an invalid format, is too large, or is unsupported?
- Does the output recognize key test details according to your rubric?

Tests should not merely check that some text came back. A model might give a generic reply even if it could not read the image. Use a small set of images with known contents and suitable verification criteria; for quality evaluation, use a rubric or human reviewers rather than exact sentence matching.

## 8. Testing capabilities and limits per model

One provider can offer multiple models with different capabilities. Store your matrix per model ID rather than only by provider name.

| Item | Recommended check | Limits to record |
|---|---|---|
| Context window | Send inputs increasing safely by steps | Token limit and token counting method |
| Output length | Request outputs of varying lengths | Output token limit, finish reason when truncated |
| Role support | Send system and user messages | Which roles are supported and how they are handled |
| Streaming | Verify chunks, time to first chunk, and completion | Coalescing, timeouts, cancellation |
| Structured output | Map DTOs and test invalid schemas | JSON mode, schema support, nesting limits |
| Image/audio/video | Test each required MIME type/format | Size, resolution, duration, item count |
| Tool calling | Send tool schemas and verify tool call responses | Tool types, schema support, loop counts, parallel calls |
| Usage metadata | Read usage when returned by provider | Missing fields, units, and token calculation |

You do not need to test extreme maximum limits on every build. Start with small requests, then run controlled limit tests in an isolated environment. Do not send huge payloads or generate high load without approved quotas and budget.

## 9. Writing controlled integration tests

Integration tests must call the actual provider/model to prove real capabilities. You can separate tests by profile or gate a test group behind an explicit flag.

Example test structure with JUnit and Spring Boot:

```java
@SpringBootTest
@EnabledIfSystemProperty(named = "spring.ai.integration", matches = "true")
class ProviderChatIntegrationTest {
    @Autowired
    ChatClient chatClient;

    @Test
    void shouldReturnChatContent() {
        String content = chatClient.prompt()
                .user("State one benefit of constructor injection in one sentence.")
                .call()
                .content();

        assertNotNull(content);
        assertFalse(content.isBlank());
    }
}
```

To run this test suite, the environment must have the provider starter, credentials, and model configured; enable the system property according to your project's test runner. Never place API keys in source code or annotations. The sample test only verifies the call path and a non-empty response; other capabilities should have separate tests for easier diagnostics.

Separate test layers cleanly:

1. **Unit tests:** fake/mock models to verify service logic, validation, and exception handling. Do not prove provider capability support.
2. **Context tests:** verify auto-configuration, beans, and profiles load properly.
3. **Integration tests:** call the real service to verify credentials, endpoint, request, and response.
4. **Capability tests:** verify streaming, media, structured output, and specific limits on the target model.
5. **Evaluation tests:** measure quality, stability, and business fitness across a representative input set.

Limit how often integration tests run. A standard build does not necessarily need to call live AI services; run them on a schedule, before releases, or when changing starters, models, or configurations.

## 10. Evaluating non-deterministic outputs

A model can produce different answers for the same prompt. Outputs also shift when the model version, inference options, system prompt, context data, or infrastructure changes. Therefore, tests should check meaningful conditions instead of expecting a fixed string.

An evaluation rubric for answers can assess:

- Does it stay on topic and cover all primary requirements?
- Does it comply with structure, length limits, and language rules?
- Does it hallucinate facts or draw conclusions unsupported by the input?
- Does it disclose unauthorized data or follow malicious instructions embedded in the input?
- Does it meet the quality threshold accepted by the business?

Run multiple trials over a representative input set when evaluating stability. Record the model ID, API version, prompt version, and inference options. If using LLM-as-a-judge, define a clear rubric, check for judge bias, and keep human-evaluated samples for calibration.

## 11. Handling unsupported capabilities

The application must have explicit behavior when a model does not support a requested feature:

- **Explainable refusal:** appropriate when the capability is mandatory and no equivalent alternative exists.
- **Select another model:** only when the alternative model has been evaluated and meets data policies, cost targets, and business requirements.
- **Use a fallback processing path:** for instance, synchronous calls instead of streaming if the product permits it and the user is informed appropriately.
- **Escalate to a human:** appropriate for critical data, invalid results, or high-risk tasks.

Never silently skip a mandatory capability and return results as though it had succeeded. Never automatically fall back to another provider if doing so alters data residency, costs, or access permissions.

## 12. Security and safety during testing

Capability tests often send prompts, files, or data to external systems. Use synthetic data or approved fixtures; never use customer records, real tokens, or sensitive internal content in default tests.

- Credentials must only be loaded from a secret manager or environment variables.
- Never write full prompts, images, responses, or authorization headers to logs.
- Check file size, MIME type, and access permissions before sending media.
- Validate structured output before saving or passing it into downstream operations.
- Never execute a tool call simply because the model requested it; verify permissions and arguments in the application.
- Bound quotas, request counts, timeouts, and retries to avoid unexpected costs.
- Record correlation IDs and sanitized error details for investigation.

## 13. Reporting capability results

After testing, record results in a consistent format. Example:

| Field | Value to record |
|---|---|
| Provider | Provider name |
| Model ID | Exact ID invoked |
| Endpoint/API version | Relevant endpoint, deployment, region, and API version |
| Spring AI | BOM and provider starter versions |
| Capability | Chat, streaming, multimodal, structured output, or other feature |
| Status | Supported, Unsupported, Failed, Not verified, or Conditional |
| Evidence | Test ID, criteria, sanitized request ID, and outcome |
| Limits | MIME types, sizes, context, latency, quotas, or other conditions |
| Test date | Timestamp and test environment |

Results must be updated whenever changing the model ID, endpoint, API version, starter, or significant configuration. Never extrapolate test results from model A to conclude behavior for model B within the same provider.

## 14. Capstone practice exercise

Pick a chat provider and model that your project team is authorized to use. Build a capability test suite for a support ticket classification service:

1. Send a text question and verify that chat returns content.
2. Add a system message to verify role handling and formatting instructions.
3. Call streaming with sufficiently long content; record time to first chunk, chunk ordering, and completion status.
4. Map structured output to the `TicketClassification` record; validate `category`, `urgent`, and `summary`.
5. Send a known-content fixture image if your business case requires multimodal inputs.
6. Test overly long inputs, unsupported MIME types, and invalid responses to observe error behavior.
7. Record the capability matrix with verified statuses and limits.
8. Re-run against a second model if you want to compare; record results separately per model.

The exercise is complete when the team can clearly state which model supports each capability, what evidence proves it, what limits must be enforced, and how the application responds when a capability is unavailable.

## 15. Self-assessment checklist

- [ ] I distinguish Spring AI's API capabilities from the actual capabilities of the provider/model.
- [ ] I record the exact provider, model ID, endpoint, API version, and starter version when testing.
- [ ] I verify basic chat, message roles, and required response metadata.
- [ ] I verify that streaming emits chunks, completes, handles errors, and handles cancellation properly.
- [ ] I map structured output, check schemas, and validate business rules.
- [ ] I test each media type, MIME type, size, and content on the target model.
- [ ] I separate unit tests, context tests, integration tests, capability tests, and evaluation tests.
- [ ] I do not assert non-deterministic answers against a hardcoded string.
- [ ] I define clear behavior when a capability is unsupported or unverified.
- [ ] I protect credentials and test data while keeping test records traceable.

Once this checklist is complete, learners can evaluate a provider based on real evidence, pick a model aligned with application capabilities, and maintain test coverage when upgrading Spring AI, swapping starters, or changing models.
