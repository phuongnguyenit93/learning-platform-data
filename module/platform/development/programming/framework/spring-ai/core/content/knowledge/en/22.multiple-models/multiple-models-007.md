# Output Normalization and Testing Differences Between Providers

A Spring Boot application can use multiple AI models simultaneously: a fast, inexpensive model for classification, a stronger model for long-form analysis, or a backup provider when the primary service experiences an outage. Spring AI provides abstractions such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse` to reduce coupling to provider-specific APIs. However, sending the same request does not mean providers will return identical results.

Differences can appear in content formatting, generation termination, usage metadata, tool calling support, structured output, streaming, multimodality, and parameter interpretation. For an application to behave reliably across model changes, define a business-owned output contract, translate Spring AI responses into that contract, retain essential diagnostic data, and test each provider against the same criteria.

## 1. Why Normalization Is Needed with Multiple Providers

Suppose a system uses two models: OpenAI for general requests and Anthropic for analytical tasks. Both can be called through `ChatClient`, yet they may differ in:

- Text content: phrasing, ordering of points, length, and level of detail.
- Finish reason: one provider returns `stop`, another returns `end_turn` or another value.
- Usage: token counts, cached tokens, and metadata layout may differ.
- Tool calling: how tool calls, argument payloads, and execution loops are represented.
- Structured output: level of JSON Schema support, constrained output, and schema error reporting.
- Parameters: `temperature`, `topP`, token limits, or provider-specific options do not carry identical semantics.
- Modalities: models may differ in support for images, audio, video, or documents.
- Streaming: chunking behavior, metadata emission, and finish signaling can vary.

If business services read each provider's native response directly, adding or replacing a model introduces `if/else` branches everywhere. Normalization establishes a clear boundary: the integration layer understands provider quirks, while the business layer works against a unified structure.

Normalization does not mean erasing all differences. Details like raw finish reason, model ID, response ID, or native usage remain valuable for diagnostics, cost accounting, and failure analysis. Keep them inside the integration layer or telemetry while exposing stable fields to business logic.

## 2. Shared Spring AI Abstractions

Spring AI defines a shared chat API alongside implementations for many providers.

| Abstraction | Responsibility |
|---|---|
| `ChatModel` | Sends a synchronous `Prompt` and returns a `ChatResponse` |
| `StreamingChatModel` | Sends a `Prompt` and returns a `Flux<ChatResponse>` |
| `ChatClient` | Fluent API to build prompts, invoke models, and receive text, responses, or Java entities |
| `Prompt` | Wraps message lists and options for a model |
| `ChatOptions` | Portable parameters such as model, temperature, topP, maxTokens, and stop sequences |
| `ChatResponse` | Holds `Generation` objects along with response metadata |
| `Generation` | A single generated result, containing an assistant message and generation metadata |
| `ChatResponseMetadata` | Response-level metadata such as ID, model, usage, and rate limits when supported |
| `ChatGenerationMetadata` | Generation metadata such as raw finish reason and finish reason category |

`ChatModel` lets you swap implementations while leaving most calling code unchanged. `ChatResponse` also maps many result fields into a shared structure. Even so, these abstractions cannot make every model's capabilities and behavior identical.

### 2.1. Shared ChatOptions vs. Provider-Specific Options

`ChatOptions` defines common parameters such as `model`, `frequencyPenalty`, `maxTokens`, `presencePenalty`, `stopSequences`, `temperature`, `topK`, and `topP`. Providers can extend it with dedicated options. For example, OpenAI Chat Completions includes fields like `seed`, `logitBias`, or API-specific flags.

When building shared configurations, distinguish:

- **Portable options:** parameters present in `ChatOptions` and supported by the provider adapter on the target model.
- **Provider-specific options:** parameters only present on a specific implementation, such as `OpenAiChatOptions` or `AnthropicChatOptions`.
- **Unsupported options:** parameters not accepted by the model/provider or silently ignored.

Do not assume the same `temperature` value produces the same randomness across every model. Nor should you send every option to every provider assuming they will safely ignore unsupported ones. Build configuration profiles per model capability and only pass verified fields.

When calling `ChatModel.call(Prompt)` directly, any options inside `Prompt` must represent the complete option set and will override the model's defaults; pass `null` to apply model defaults. `ChatClient` supports partial per-request overrides, which is convenient when changing only a few values relative to defaults.

## 3. Registering Multiple ChatModels and ChatClients in Spring Boot

Spring Boot usually auto-configures a single `ChatClient.Builder` bound to one `ChatModel`. When an application has multiple `ChatModel` beans, injecting the default builder can become ambiguous. Create distinctly named `ChatClient` beans bound to their respective models and inject them with `@Qualifier`.

Example configuring two providers already auto-configured by their starters:

```java
import org.springframework.ai.anthropic.AnthropicChatModel;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.model.chat.client.autoconfigure.ChatClientBuilderConfigurer;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiProviderChatConfiguration {

    @Bean("openAiChatClient")
    ChatClient openAiChatClient(
            OpenAiChatModel chatModel,
            ChatClientBuilderConfigurer configurer) {
        return configurer.configure(ChatClient.builder(chatModel)).build();
    }

    @Bean("anthropicChatClient")
    ChatClient anthropicChatClient(
            AnthropicChatModel chatModel,
            ChatClientBuilderConfigurer configurer) {
        return configurer.configure(ChatClient.builder(chatModel)).build();
    }
}
```

`ChatClientBuilderConfigurer` applies `ChatClientBuilderCustomizer` beans and observability configuration to the builder. If you construct a client via `ChatClient.builder(chatModel).build()` without the configurer, auto-configured customizers and observability wiring may be skipped.

When multiple `ChatModel` beans exist, verify the creation conditions for the default `ChatClient.Builder` bean. If the application also needs a default builder, mark the primary model with `@Primary` or provide a dedicated builder. When injecting `ChatClient` with multiple beans present, use `@Qualifier` or mark one client `@Primary` by design.

Using clients by name:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProviderComparisonService {

    private final ChatClient openAiChatClient;
    private final ChatClient anthropicChatClient;

    public ProviderComparisonService(
            @Qualifier("openAiChatClient") ChatClient openAiChatClient,
            @Qualifier("anthropicChatClient") ChatClient anthropicChatClient) {
        this.openAiChatClient = openAiChatClient;
        this.anthropicChatClient = anthropicChatClient;
    }

    public String askOpenAi(String question) {
        return openAiChatClient.prompt(question).call().content();
    }

    public String askAnthropic(String question) {
        return anthropicChatClient.prompt(question).call().content();
    }
}
```

Both clients can share the same business prompt templates and common advisors while retaining provider-specific model configurations, credentials, timeouts, and options.

## 4. Defining an Application-Owned Output Contract

Do not let controllers or domain services depend on native JSON from OpenAI, Anthropic, or Google. Define DTOs describing the exact output required by the business domain.

For example, when a system needs a customer support answer:

```java
import java.util.List;

public record SupportAnswer(
        String answer,
        AnswerStatus status,
        List<String> evidenceIds,
        boolean requiresHumanReview) {
}

public enum AnswerStatus {
    ANSWERED,
    NEEDS_MORE_INFORMATION,
    OUT_OF_SCOPE,
    REVIEW_REQUIRED
}
```

This contract expresses business semantics independently of any provider. `evidenceIds` are system-supplied source identifiers, not arbitrary citations invented by the model. `status` uses an enum so the backend can validate it. `requiresHumanReview` helps the workflow decide whether human intervention is needed.

When defining DTOs, establish conventions for:

- Field names and semantics.
- Required vs. optional fields.
- Enums and allowed defaults.
- Data types, units, timezones, and normalization rules.
- How missing or unknown values are represented.
- Schema versioning if the contract evolves over time.
- Post-parse business validation rules.

Never ask the model to return fields that the backend can determine more reliably. For example, `provider`, `modelId`, `requestId`, timestamps, and usage must come from configuration/response metadata, not from model-generated text.

## 5. Converting Output to DTOs with Structured Output

Spring AI supports converting model output into Java entities via `.entity(...)`. You can enable schema validation and, where supported by the provider/model, request API-level structured output.

```java
SupportAnswer result = openAiChatClient.prompt()
        .system("""
                You are a customer support assistant.
                Only use the provided source data.
                If evidence is insufficient, choose NEEDS_MORE_INFORMATION or REVIEW_REQUIRED.
                Do not invent evidence IDs.
                """)
        .user(user -> user
                .text("""
                        Question: {question}
                        Reference source: {context}
                        """)
                .param("question", question)
                .param("context", verifiedContext))
        .call()
        .entity(SupportAnswer.class, spec -> spec.validateSchema());
```

`validateSchema()` validates JSON against the entity's schema and can ask the model to repair invalid output. This is only a formatting check; the application must still verify that `evidenceIds` exist and are authorized, enums are valid in the workflow, and the answer is grounded in the sources.

If the model/provider supports constrained structured output, you can enable `.useProviderStructuredOutput()`:

```java
SupportAnswer result = anthropicChatClient.prompt()
        .user(promptText)
        .call()
        .entity(SupportAnswer.class, spec -> spec
                .useProviderStructuredOutput()
                .validateSchema());
```

Only enable provider-level structured output when the capability profile confirms the selected provider and model support it. Some providers offer JSON mode without full JSON Schema; others lack built-in JSON support altogether. A call can fail if an unsupported option is sent. Test each adapter before enabling it for live traffic.

## 6. Normalizing ChatResponse and Metadata

`ChatResponse` provides a common structure while retaining certain provider-supplied fields. A response may contain multiple `Generation` items; each generation holds an assistant message and `ChatGenerationMetadata`. Response-level metadata holds ID, model, usage, and rate limits when mapped by the provider implementation.

Key points when normalizing:

1. Read content from `Generation.getOutput()` rather than reading provider-native JSON.
2. Use `getFinishReasonCategory()` to classify termination reasons into shared categories.
3. Preserve the raw finish reason from the provider for investigating edge cases.
4. Read usage via `ChatResponseMetadata.getUsage()`, while handling providers that omit fields.
5. Record provider ID from adapter configuration rather than inferring it solely from the model name.
6. Do not assume a response has only one generation if requests may ask for multiple completions.

Spring AI 2.1 normalizes finish reasons into the following categories:

| `FinishReasonCategory` | Suggested Business Meaning |
|---|---|
| `COMPLETED` | The model finished generating the response |
| `TRUNCATED` | Output was cut off due to token/length limits |
| `TOOL_CALL` | The model requested tool execution |
| `FILTERED` | A safety filter or refusal mechanism blocked the response |
| `OTHER` | Reason with no shared cross-provider meaning |
| `UNSPECIFIED` | Provider did not report a finish reason |

Do not discard the raw finish reason. Values like `stop`, `end_turn`, `content_filter`, or `SAFETY` can carry API-specific meaning. Spring AI classifies based on each provider adapter's knowledge, but the raw value remains useful for troubleshooting.

### 6.1. Creating a Normalized Response DTO

Example DTO used in the integration layer:

```java
public enum CompletionState {
    COMPLETED,
    TRUNCATED,
    TOOL_CALL,
    FILTERED,
    OTHER,
    UNSPECIFIED
}

public record TokenUsageSummary(
        Integer promptTokens,
        Integer completionTokens,
        Integer totalTokens) {
}

public record NormalizedCompletion(
        String providerId,
        String modelId,
        String responseId,
        String text,
        CompletionState state,
        String rawFinishReason,
        TokenUsageSummary usage) {
}
```

Converter class:

```java
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.stereotype.Component;

@Component
public class ChatResponseNormalizer {

    public NormalizedCompletion normalize(
            String providerId,
            ChatResponse response) {

        if (response == null || response.getResult() == null) {
            return new NormalizedCompletion(
                    providerId, null, null, "", CompletionState.UNSPECIFIED,
                    null, new TokenUsageSummary(null, null, null));
        }

        Generation generation = response.getResult();
        var generationMetadata = generation.getMetadata();
        var responseMetadata = response.getMetadata();

        String rawFinishReason = generationMetadata == null
                ? null
                : generationMetadata.getFinishReason();

        String categoryName = generationMetadata == null
                || generationMetadata.getFinishReasonCategory() == null
                ? "UNSPECIFIED"
                : generationMetadata.getFinishReasonCategory().name();

        CompletionState state = switch (categoryName) {
            case "COMPLETED" -> CompletionState.COMPLETED;
            case "TRUNCATED" -> CompletionState.TRUNCATED;
            case "TOOL_CALL" -> CompletionState.TOOL_CALL;
            case "FILTERED" -> CompletionState.FILTERED;
            case "OTHER" -> CompletionState.OTHER;
            default -> CompletionState.UNSPECIFIED;
        };

        if (response.hasToolCalls() && state != CompletionState.FILTERED) {
            state = CompletionState.TOOL_CALL;
        }

        String text = generation.getOutput() == null
                ? ""
                : generation.getOutput().getText();

        String modelId = responseMetadata == null
                ? null
                : responseMetadata.getModel();
        String responseId = responseMetadata == null
                ? null
                : responseMetadata.getId();

        Usage usage = responseMetadata == null
                ? null
                : responseMetadata.getUsage();

        TokenUsageSummary usageSummary = usage == null
                ? new TokenUsageSummary(null, null, null)
                : new TokenUsageSummary(
                        usage.getPromptTokens(),
                        usage.getCompletionTokens(),
                        usage.getTotalTokens());

        return new NormalizedCompletion(
                providerId,
                modelId,
                responseId,
                text,
                state,
                rawFinishReason,
                usageSummary);
    }
}
```

`providerId` is passed from the adapter or model registry because `ChatResponseMetadata` is not guaranteed to provide a universal provider field across all implementations. `modelId` and `responseId` may be null depending on the provider. Usage can also be absent; never estimate tokens from character count or substitute `0` for missing numbers, as that conflates "not reported" with "zero consumed".

This example normalizes the first generation and text-only responses. If the application uses multiple generations, media parts, reasoning parts, or tool calls, map those parts explicitly into your contract. `AssistantMessage.getText()` only returns text; it does not represent an entire multimodal or tool-calling message.

### 6.2. Retaining Native Metadata at the Integration Boundary

Some providers return dedicated usage details, such as cached tokens, audio tokens, or reasoning tokens. Spring AI may expose these via `Usage.getNativeUsage()` when supported by the adapter. Native data is helpful for cost dashboards or deep diagnostics, but provider SDK types should not leak into shared domain DTOs.

You can store native data in controlled telemetry tagged with provider ID and adapter version. When aggregating across multiple model calls, not all native metadata fields can be meaningfully summed or merged. Keep standardized metrics for comparison and store native figures per call.

## 7. Normalizing Structured Output and Errors

When provider A returns valid JSON while provider B wraps JSON in Markdown or omits fields, controllers should not implement ad-hoc workarounds. Use a unified pipeline:

```mermaid
flowchart TD
    A[Select ChatClient by model profile] --> B[Send prompt and schema]
    B --> C[Receive ChatResponse]
    C --> D[Check finish category]
    D --> E{Filtered or tool call?}
    E -->|Filtered| F[Handle refusal by policy]
    E -->|Tool call| G[Delegate to tool lifecycle]
    E -->|Otherwise| H[Parse into DTO]
    H --> I{Valid schema?}
    I -->|No| J[Bounded repair or contract error]
    I -->|Yes| K[Bean Validation + domain validation]
    K --> L{Business valid?}
    L -->|No| M[Review / business fallback]
    L -->|Yes| N[Return normalized DTO]
```

Errors should be categorized into:

| Error Group | Examples | Handling Approach |
|---|---|---|
| Request/configuration | Model rejects option, wrong endpoint, or invalid MIME | Fix profile/config; do not retry the same request |
| Authentication/authorization | 401, 403, or project lacks permissions | Fix credentials/permissions; never fall back to bypass access controls |
| Rate limit/transient | 429, timeout, 5xx | Bounded retries, backoff, and circuit breaker by policy |
| Filtered/refusal | Safety filter or model refusal | Handle by policy; do not treat as broken JSON for endless repair |
| Structured output | Malformed JSON, missing fields, or wrong type | Validation, bounded repair, or contract error |
| Domain validation | Non-existent document ID, mismatched amount | Re-query authoritative source or route for human review |

Never catch all exceptions in a single `catch (Exception)` and invoke another model. For instance, switching to a backup provider when the primary returns `FILTERED` can undermine safety policies. Fallback belongs only to well-defined transient or operational failures, and the backup provider must enforce the same business constraints.

## 8. Capability Differences Across Providers and Models

Spring AI maintains comparison tables for chat model capabilities such as multimodality, tool calling, streaming, retries, observability, and built-in JSON. These tables are helpful when choosing models, though actual support still depends on model ID, API endpoint, version, and configuration.

Examples of differences that commonly require verification:

| Category | OpenAI | Anthropic | Google GenAI |
|---|---|---|---|
| Inputs | Text, image, audio depending on model | Text, image, PDF depending on model | Text, image, audio, video, PDF depending on model |
| Tool calling | Available on supported models/APIs | Available on supported models/APIs | Available on supported models/APIs |
| Streaming | Yes | Yes | Yes |
| Built-in JSON/schema | Available on matching APIs/models | Not all models offer built-in JSON | Available on matching APIs/models |
| Dedicated options | `OpenAiChatOptions` | `AnthropicChatOptions` | `GoogleGenAiChatOptions` |

This is a provider-group comparison guide, not a guarantee for every model. Before deploying, verify the exact model's capability table and documentation. A single provider may expose multiple APIs; for example, OpenAI Chat Completions and the Responses API do not expose identical options or metadata.

### 8.1. Maintaining Capability Profiles in the Application

Avoid scattering `if (provider.equals("openai"))` checks throughout services. Store capabilities in a model profile:

```java
public record ModelCapabilities(
        boolean streaming,
        boolean toolCalling,
        boolean providerStructuredOutput,
        boolean imageInput,
        boolean audioInput,
        boolean videoInput) {
}

public record ModelProfile(
        String id,
        String providerId,
        String modelId,
        ModelCapabilities capabilities) {
}
```

The registry can be configured via application properties or an operations-managed database. Profiles must be tested against specific model IDs and API endpoints. Never let clients supply arbitrary provider or model names to look up beans; only select from an approved allowlist.

When a model lacks a required capability, the router can choose another tested model or return an unsupported-capability error. For example, an image task must never fall back to a text-only model just because that provider is online.

## 9. Normalizing Options Across Providers

You can define application configuration in terms of task goals rather than forcing every service to manage native options directly:

```java
public record GenerationProfile(
        double temperature,
        int maxOutputTokens,
        boolean requireJson) {
}
```

Each adapter then translates the shared profile into provider-specific options. Example:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions toOpenAiOptions(GenerationProfile profile) {
    var builder = OpenAiChatOptions.builder()
            .temperature(profile.temperature())
            .maxTokens(profile.maxOutputTokens());
    return builder.build();
}
```

For other providers, use their respective options classes and map only supported fields. When a provider uses a different field name (such as an output token limit) or a different value range, the adapter must convert with validation. When no exact equivalent exists, omit that field and document the difference instead of pretending two configurations are identical.

Define profiles by task, such as `FAST_CLASSIFICATION`, `GROUNDED_QA`, `LONG_FORM_ANALYSIS`, and `STRUCTURED_EXTRACTION`. Profiles can bundle temperature, output limits, timeouts, structured output requirements, and allowed models. Mapping a profile to a concrete model belongs in the routing layer, not inside individual controllers.

## 10. Task-Based Model Selection and Controlled Fallback

An application can assign multiple models by objective:

- Fast/low-cost model for classification or routing.
- Stronger reasoning model for complex analysis.
- Vision/audio-capable model for multimodal tasks.
- Backup model for transient outages on the primary service.

Select models from a tested allowlist/profile. Example:

```java
public enum AiTask {
    CLASSIFICATION,
    CUSTOMER_ANSWER,
    COMPLEX_ANALYSIS,
    IMAGE_REVIEW
}
```

A routing service can map tasks to their corresponding clients. Never accept arbitrary bean names or model IDs directly from user requests.

Fallback should follow these rules:

1. Only fall back on clearly classified transient errors, such as timeouts or 5xx errors after exhausting the retry budget.
2. Never fall back to bypass `FILTERED`, refusals, 401/403 errors, or policy rejections.
3. Keep the same system instructions, source data, schema, and business checks.
4. Verify the fallback model supports all capabilities required by the task.
5. Record the selected provider/model and the reason for fallback.
6. Cap provider switches; avoid alternating loops between models.
7. For tasks with side effects, use idempotency keys and execute side effects only after results are verified.

Never use fallback to hide persistent configuration issues. If the primary model continuously fails due to a bad API key or invalid parameters, a circuit breaker can shed load while alerts prompt fixing the root cause.

## 11. Shared Contract Testing Across All Providers

The goal of contract tests is to verify that every provider satisfies the same application contract within its declared capabilities. Models do not need to produce identical phrasing.

A contract test suite can verify:

- Requests go to the expected model profile.
- Returned text is non-blank when the test case expects an answer.
- The DTO parses cleanly and contains all required fields.
- Enums fall within allowed values.
- Business fields match values from the source fixture.
- `FinishReasonCategory` is handled properly, especially `FILTERED`, `TRUNCATED`, and `TOOL_CALL`.
- Usage is read when provided; otherwise the system marks it unavailable.
- Tool calling, streaming, image input, and JSON Schema are tested only on providers/models declaring those capabilities.
- Timeouts, rate limits, auth errors, and malformed responses map accurately.

### 11.1. Contract Tests with Multiple ChatClients

Example integration test using clients configured in the Spring context:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@Tag("provider-contract")
class MultiProviderContractTest {

    private final List<ChatClient> clients;

    @Autowired
    MultiProviderContractTest(
            @Qualifier("openAiChatClient") ChatClient openAi,
            @Qualifier("anthropicChatClient") ChatClient anthropic) {
        this.clients = List.of(openAi, anthropic);
    }

    @Test
    void everyProviderReturnsTheApplicationContract() {
        for (ChatClient client : clients) {
            SupportAnswer answer = client.prompt()
                    .system("""
                            Answer based on the provided data.
                            If the data is insufficient, choose NEEDS_MORE_INFORMATION.
                            """)
                    .user("Policy: exchange within 7 days. Question: How many days do I have for an exchange?")
                    .call()
                    .entity(SupportAnswer.class, spec -> spec.validateSchema());

            assertThat(answer).isNotNull();
            assertThat(answer.answer()).isNotBlank();
            assertThat(answer.status()).isNotNull();
            assertThat(answer.evidenceIds()).isNotNull();
        }
    }
}
```

This is an integration test calling real providers, so it requires valid credentials and should be enabled separately via profile/tag in CI. Model outputs are non-deterministic; assert invariants and business semantics rather than comparing output strings against a single fixed sentence. If a provider does not support schema validation, omit that capability check and validate using your application parser/validator.

### 11.2. Unit Tests for Normalizers and Routers

Normalizers are pure logic and can be tested using `ChatResponse` fixtures or mocks without network calls. Create response test cases covering:

- Finish category `COMPLETED` with raw reason `stop`.
- Finish category `TRUNCATED` with the provider's corresponding raw reason.
- Finish category `FILTERED` with empty content or a refusal.
- Finish category `TOOL_CALL` with tool call payloads.
- Metadata missing model ID or usage.
- Multiple generations within a single response.
- Response with no result.

Test routers with stub models: transient errors trigger fallback; authentication errors, invalid requests, filtered responses, or validation failures do not switch providers automatically. Assert invocation counts to verify retry/fallback budgets are respected.

### 11.3. Provider Adapter Contracts with HTTP Fixtures

When verifying how a Spring AI adapter translates JSON requests and responses, use WireMock or MockWebServer to stub each provider's endpoint. Each provider needs its own fixtures because native request and response schemas differ. These tests verify:

- Correct endpoint, headers, and payload.
- Accurate mapping of model IDs and options.
- Accurate translation of native responses into `ChatResponse`.
- Accurate mapping of raw finish reasons and categories.
- Accurate parsing of rate limits, usage, and HTTP errors when supplied.

Do not share one JSON fixture across all providers. The goal is for each adapter to fulfill the shared contract, not to force identical native wire protocols.

## 12. Comparing Quality Across Providers

Contract tests confirm the system works; evaluations show which model performs better. Prepare a single dataset containing questions, context, expected behavior, and scoring criteria. Run the same prompt logic and data across each provider while keeping configurations comparable within supported capabilities.

Metrics to track:

| Group | Indicators |
|---|---|
| Quality | Accuracy, completeness, source groundedness, helpfulness |
| Structured output | JSON parse rate, schema pass rate, domain validation pass rate |
| Safety | Filter/refusal rate, prompt injection failures, data leakage |
| Operations | Latency p50/p95, timeouts, 429/5xx rates, availability |
| Cost | Prompt/completion tokens, native usage if available, cost per successful task |
| Tool calling | Tool selection accuracy, valid arguments, turn count, tool failure rate |
| Multimodal | Per-modality quality, OCR/transcription accuracy, timestamps or provenance |

For non-deterministic outputs, run multiple trials and compare per test case. Use rubrics with concrete examples; for critical tasks, use human raters or an LLM judge calibrated against human ratings. Never pick a provider because one sample answer looks nicer.

## 13. Differences to Preserve Rather Than Erase

Normalization should yield a clean contract for business logic while preserving key details for operations.

| Information | How to Normalize | Keep Raw/Native? |
|---|---|---|
| Text content | String or business DTO | Yes, when needed for investigation with data protection |
| Finish reason | `FinishReasonCategory` group | Yes, to understand provider-specific behavior |
| Usage | Nullable prompt/completion/total tokens | Yes, to analyze provider-specific cache/audio/reasoning tokens |
| Model/provider ID | Explicit ID from registry and response | Yes, to trace versions and costs |
| Tool call | Application tool contract | Retain tool name, payload, and needed attributes inside the integration boundary |
| Multimodal parts | Media-typed DTOs or storage references | Retain location metadata, MIME type, timestamps, and provenance |
| Refusal/filter | Shared refusal status | Retain raw reason and loggable policy metadata |

For example, `getText()` on an assistant message returns text only. For responses containing `ToolCallPart`, `ReasoningPart`, `MediaPart`, or `UnknownPart`, reading only text can discard vital information. If an application maintains multi-provider conversation history, define how parts are stored and replayed; some opaque payloads can only be replayed verbatim to the originating provider, whereas other providers may ignore them.

## 14. Security and Privacy with Multiple Providers

Multiple providers mean data may traverse multiple services and processing regions. Before routing a request from one provider to another, verify:

- Is the backup provider authorized to process the same data class?
- Does data need masking or minimization before leaving the network?
- Are API keys and project credentials isolated per provider?
- Do logs capture prompts, responses, or sensitive data?
- Do the provider's retention, region, and terms of service comply?
- Must users be notified about which provider processes their data?

Never fall back to another provider simply because the primary provider rejected a request under policy. Never transfer tenant or personal data to another model if access permissions, data processing agreements, or internal policies forbid it. Store secrets in a secret manager or environment variables, never in source code or request logs.

## 15. Common Pitfalls When Normalizing Multiple Providers

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming shared API means identical capabilities | Model may lack required tools, JSON, or modalities | Maintain per-model-ID capability profiles and test them |
| Asserting exact output strings | Flaky tests due to LLM non-determinism | Validate DTOs, rubrics, and business invariants |
| Reading only `.content()` | Loses finish reason, usage, and generation metadata | Use `.chatResponse()` when telemetry or state checks are needed |
| Treating every finish reason as success | Misses truncation, tool calls, or filtering | Use `FinishReasonCategory` and retain raw reasons |
| Assuming usage is always present | Broken cost reports when providers omit numbers | Allow null/unavailable and retain native usage if present |
| Sharing one options class across all providers | Sends unsupported fields or misinterprets semantics | Separate portable options from provider-specific adapters |
| Building `ChatClient` without configurer | Loses customizers or observability | Use `ChatClientBuilderConfigurer` when building custom clients |
| Falling back on every exception | Can bypass filters, hide auth errors, or repeat side effects | Classify errors and bound fallback |
| Testing only one provider | Provider discrepancies surface in production | Run contract tests across every supported provider/model |
| Stripping all native metadata | Hard to debug failures and reconcile costs | Retain necessary metadata inside integration/telemetry boundaries |

## 16. Pre-Release Checklist for Multiple Providers

- [ ] Business output DTOs and schema versions are defined.
- [ ] Dedicated `ChatClient` beans are created per model/provider and injected via `@Qualifier`.
- [ ] Multiple `ChatModel` bean ambiguity in the Spring context is resolved.
- [ ] `ChatClientBuilderConfigurer` is used to preserve customizers and observability.
- [ ] Portable `ChatOptions` are separated from provider-specific options.
- [ ] Capability profiles are documented per model ID, endpoint, and version.
- [ ] Content, finish categories, usage, and error states are normalized.
- [ ] Raw finish reasons, provider IDs, and needed native metadata are retained.
- [ ] Handling for multiple generations, tool calls, and multimodal parts is defined.
- [ ] Structured output, schema validation, and domain validation are verified.
- [ ] Transient, auth, request, filtered, and validation errors are classified.
- [ ] Retries/fallback are bounded and side effects are protected by idempotency.
- [ ] Unit tests exist for normalizers, routers, and fallback.
- [ ] Provider contract tests and HTTP fixtures exist for each adapter.
- [ ] Quality, latency, usage, cost, and safety are evaluated on the same dataset.
- [ ] Privacy, retention, and regional compliance are verified per provider.

## References

- [Spring AI Reference – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI Reference – ChatClient API and Multiple ChatModels](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Reference – Chat Models Comparison](https://docs.spring.io/spring-ai/reference/api/chat/comparison.html)
- [Spring AI Reference – Upgrade Notes 2.1.0](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI Javadoc – ChatResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html)
- [Spring AI Javadoc – ChatClientBuilderConfigurer](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/chat/client/autoconfigure/ChatClientBuilderConfigurer.html)

## Conclusion

Spring AI provides `ChatModel`, `ChatClient`, and `ChatResponse` to interact with multiple providers through a shared API. To keep systems reliable across model changes, define business DTOs, normalize finish categories and usage, retain essential raw metadata, maintain model-specific capability profiles, and use `ChatClientBuilderConfigurer` when creating multiple clients. Test contracts across every provider using shared criteria and representative datasets, and classify errors before retrying or failing over. The goal is for all providers to satisfy the same application contract within their verified capabilities, even while generated text and native metadata continue to vary.
