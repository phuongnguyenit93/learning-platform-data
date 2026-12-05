# Preserving Essential Metadata for Diagnostics and Cost Calculation

In the **SPRING_AI_CORE** module, Spring Boot applications integrate AI models through APIs such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`. When a model call completes, the application usually focuses on the content needed to answer the user. However, `ChatResponse` also carries metadata such as response ID, model name, token usage, and generation termination details when supplied by the provider.

Metadata helps development teams answer critical operational questions: which request called the provider, which model handled it, how long it took, how many tokens were consumed, why the generation stopped, and what the estimated cost is. If `ChatResponse` is reduced to a string too early and its metadata is discarded, the application loses valuable data for diagnostics, budget optimization, and quality monitoring.

After this lesson, learners will be able to:

- Distinguish response content from response-level and generation-level metadata.
- Retain `ChatResponse` long enough to extract essential operational data.
- Record token usage, model, response ID, finish reason, and processing duration.
- Estimate cost according to provider pricing without confusing token counts with actual currency charges.
- Design logs, metrics, and traces with correlation IDs while protecting sensitive data.
- Handle missing metadata, streaming, retries, and multi-round tool calling.

## 1. Why Preserve Metadata?

An answer like `"The order is currently being shipped"` does not tell you which model handled the request, whether it hit a token limit, or how many resources it consumed. If only that string is saved, operations teams struggle to analyze questions such as:

- Did a new model increase output tokens or latency?
- How many input and output tokens is a feature consuming?
- Why were some responses cut off mid-sentence or producing incomplete JSON?
- Which requests failed, how many times were they retried, and which provider calls incurred cost?
- How are costs changing by user, feature, or environment?

Metadata alone does not prove AI content is correct. It provides visibility into the call execution and how the provider reported the result. To evaluate quality, the application still needs validators, authoritative data sources, and test/evaluation suites.

## 2. Distinguishing Response, Generation, and Assistant Content

Spring AI models chat responses across multiple layers:

| Component | What Information It Holds | Examples |
|---|---|---|
| `ChatResponse` | Overall response of one call, containing the generation list and response-level metadata. | Response ID, model, token usage if provided by the provider. |
| `Generation` | One generated result candidate. | Assistant content and metadata for that generation. |
| `AssistantMessage` | Message content created by the assistant. | Answer text or tool call info. |
| `ChatResponseMetadata` | Overall metadata attached to the response. | ID, model, usage, and provider-supported details. |
| `ChatGenerationMetadata` | Metadata attached to one generation. | Finish reason or generation-specific termination info. |

A `ChatResponse` can contain one or more `Generation` objects. Response-level metadata is typically suited for recording overall call usage; generation metadata helps understand how each candidate ended. Do not confuse generation metadata with assistant content, or assume every field is present across all providers.

```mermaid
flowchart TD
    A[ChatModel.call Prompt] --> B[ChatResponse]
    B --> C[ChatResponseMetadata]
    C --> D[Response ID / Model / Usage]
    B --> E[Generation list]
    E --> F[Generation 1..N]
    F --> G[AssistantMessage]
    F --> H[ChatGenerationMetadata]
    H --> I[Finish reason / provider details]
```

## 3. Do Not Lose Metadata When Reading Results

With `ChatClient`, `.content()` is convenient when the business layer only needs text:

```java
String answer = chatClient.prompt()
    .user(question)
    .call()
    .content();
```

However, if the application needs usage, response ID, model, or finish reason, retrieve `ChatResponse`:

```java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
    .user(question)
    .call()
    .chatResponse();
```

Or when calling `ChatModel` directly:

```java
ChatResponse response = chatModel.call(prompt);
```

Keep `ChatResponse` at the integration layer or the application layer responsible for observability. Once required metadata has been extracted, transfer the content and diagnostic data into a dedicated DTO so upper layers do not depend deeply on provider APIs. Avoid returning only a `String` from the model-calling layer if downstream operational layers need usage or status data.

## 4. Reading ChatResponse-Level Metadata

`ChatResponse.getMetadata()` returns overall response metadata. Common fields may include the response ID, model name, and usage. Example:

```java
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatModel.call(prompt);

ChatResponseMetadata metadata = response.getMetadata();
String responseId = metadata != null ? metadata.getId() : null;
String modelName = metadata != null ? metadata.getModel() : null;

Usage usage = metadata != null ? metadata.getUsage() : null;
Integer promptTokens = usage != null ? usage.getPromptTokens() : null;
Integer generationTokens = usage != null ? usage.getGenerationTokens() : null;
Integer totalTokens = usage != null ? usage.getTotalTokens() : null;
```

Token values may be absent if the provider does not return usage, the request did not complete, or the implementation does not support the corresponding field. Keep missing data as `null`/unknown; never convert it to `0`, because 0 means the provider explicitly reported zero tokens used, whereas `null` means the application does not know.

`modelName` is the model name reported back by metadata if available. The application should still record the provider from its own configuration, as `ChatResponseMetadata` does not necessarily include the provider name as a standardized field. When using multiple providers, store both the application-managed provider key and the model name reported by the response.

Getter names and metadata details may vary across Spring AI versions or provider starters. When upgrading dependencies, check the actual version's API and handle unsupported fields safely.

## 5. Reading Generation-Level Metadata

`Generation` holds the output message and metadata for the corresponding generation candidate. Finish reason indicates why the model ended the generation, if supplied by the provider. Common reasons include natural completion, hitting a token limit, requesting a tool call, or being blocked by a content filter. Exact names and value sets depend on the provider.

```java
import org.springframework.ai.chat.metadata.ChatGenerationMetadata;
import org.springframework.ai.chat.model.Generation;

Generation generation = response.getResult();

if (generation != null) {
    String answer = generation.getOutput().getText();
    ChatGenerationMetadata generationMetadata = generation.getMetadata();

    String finishReason = generationMetadata != null
        && generationMetadata.getFinishReason() != null
            ? generationMetadata.getFinishReason().toString()
            : null;
}
```

If multiple generations need handling, iterate over `response.getResults()` and record each candidate's status. Do not assume the list always has elements or every output is text. With tool calling, the assistant message may contain tool invocation details; the backend must validate parameters and permissions before execution.

Finish reason is a diagnostic signal, not a content validation check. For example, a generation that ends normally can still contain incorrect facts; conversely, ending due to a token limit can leave an answer incomplete even if the received text looks plausible.

## 6. Designing a Provider-Independent Diagnostics DTO

Avoid passing the entire response object through every application layer. Transfer the fields you want to track into a small, stable DTO aligned with product needs:

```java
public record AiCallDiagnostics(
    String traceId,
    String provider,
    String responseId,
    String model,
    Integer promptTokens,
    Integer generationTokens,
    Integer totalTokens,
    String finishReason,
    long durationMs,
    String outcome
) {}
```

The DTO may contain `null` for fields the provider did not supply. `traceId` is generated by the application to connect logs and traces of the same task; `responseId` is the ID returned by the provider if available. Both IDs serve different purposes: trace ID links internal steps, while response ID helps look up the call on the provider side when supported by the service.

Example mapping from `ChatResponse`:

```java
import org.springframework.ai.chat.metadata.ChatGenerationMetadata;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

AiCallDiagnostics toDiagnostics(
        String traceId,
        String provider,
        ChatResponse response,
        long durationMs) {

    ChatResponseMetadata responseMetadata = response.getMetadata();
    Usage usage = responseMetadata != null ? responseMetadata.getUsage() : null;
    Generation generation = response.getResult();
    ChatGenerationMetadata generationMetadata = generation != null
        ? generation.getMetadata()
        : null;

    String finishReason = generationMetadata != null
        && generationMetadata.getFinishReason() != null
            ? generationMetadata.getFinishReason().toString()
            : null;

    return new AiCallDiagnostics(
        traceId,
        provider,
        responseMetadata != null ? responseMetadata.getId() : null,
        responseMetadata != null ? responseMetadata.getModel() : null,
        usage != null ? usage.getPromptTokens() : null,
        usage != null ? usage.getGenerationTokens() : null,
        usage != null ? usage.getTotalTokens() : null,
        finishReason,
        durationMs,
        "SUCCESS"
    );
}
```

This example maps a single default generation. If a request has multiple generations, record the count and status of each generation or store required metadata per element. The DTO can also include prompt version, feature type, environment, and attempt count. Do not put prompt/response content inside the diagnostics DTO unless truly necessary.

## 7. Measuring Duration and Recording Failures Too

Duration should be measured at the application layer using a monotonic clock such as `System.nanoTime()`, rather than subtracting wall-clock timestamps. Record both successful and failed requests; if only successful responses are logged, dashboards will miss failing calls.

```java
long started = System.nanoTime();
try {
    ChatResponse response = chatClient.prompt()
        .user(question)
        .call()
        .chatResponse();

    long durationMs = (System.nanoTime() - started) / 1_000_000;
    AiCallDiagnostics diagnostics = toDiagnostics(
        traceId, "openai", response, durationMs
    );
    diagnosticsSink.record(diagnostics);

    return response.getResult().getOutput().getText();
}
catch (RuntimeException exception) {
    long durationMs = (System.nanoTime() - started) / 1_000_000;
    diagnosticsSink.recordFailure(
        traceId, "openai", durationMs, classify(exception)
    );
    throw exception;
}
```

`diagnosticsSink` and `classify(...)` represent application-defined recording components. Error classification should preserve useful error codes/categories such as timeout, rate limit, authentication, invalid request, or provider unavailable, while stripping headers, credentials, and sensitive payloads from logged details.

Record a logical request ID at the feature level and an attempt ID for each provider call. If the application retries, each attempt can consume tokens and incur its own cost. Recording attempt count and final status helps distinguish one business request from multiple API calls.

## 8. Using Usage to Estimate Cost

Token usage is an input for estimating cost, not the direct cost itself. Providers typically charge separate rates for input and output tokens; some models also charge separately for cached input, reasoning tokens, batches, media, or other usage units. Prices also vary by model, region, contract, and time.

A simple formula for a model priced solely by input and output tokens is:

\[
\text{EstimatedCost} =
\frac{\text{PromptTokens} \times \text{InputRatePerMillion}
+ \text{GenerationTokens} \times \text{OutputRatePerMillion}}{1,000,000}
\]

Java example using `BigDecimal` to avoid floating-point rounding errors:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal estimateCost(
        Integer promptTokens,
        Integer generationTokens,
        BigDecimal inputRatePerMillion,
        BigDecimal outputRatePerMillion) {

    if (promptTokens == null || generationTokens == null) {
        return null; // Usage is incomplete, so cost cannot be estimated yet.
    }

    BigDecimal inputCost = BigDecimal.valueOf(promptTokens)
        .multiply(inputRatePerMillion);
    BigDecimal outputCost = BigDecimal.valueOf(generationTokens)
        .multiply(outputRatePerMillion);

    return inputCost.add(outputCost)
        .divide(BigDecimal.valueOf(1_000_000), 8, RoundingMode.HALF_UP);
}
```

In this example, `inputRatePerMillion` and `outputRatePerMillion` are rates per one million tokens in the same currency. `generationTokens` is Spring AI's general usage term for generated tokens; when calculating cost, it corresponds to the output token group billed by the provider. Rates must come from a separately managed pricing table tied to the model and effective date. This function is only a simple estimate; if the provider bills cached tokens, reasoning tokens, images, audio, or tool fees separately, extend the pricing model accordingly.

Do not multiply `totalTokens` by a single rate if the provider has different input and output prices. Nor assume `totalTokens` always equals the sum of those two fields across every API, because providers may categorize tokens or usage in their own ways. When multiple usage categories exist, use the detailed breakdown provided by the provider and keep calculation sources explicit.

## 9. Tracking Multi-Round Calls, Retries, and Tool Calling

One business task can generate multiple model calls:

- The application calls the model initially to analyze the question.
- The model proposes a tool call; the backend validates and executes it.
- The application sends the tool result back to the model.
- The model generates the final answer.
- If transient errors occur, the application may retry one or more attempts.

Each provider call should have its own usage/diagnostics record. At the logical request level, you can aggregate tokens and cost across all attempts actually sent to the provider. Do not treat an internal tool execution as having zero model cost impact; conversely, do not count a tool response from your application as model tokens unless the provider accounts for it that way.

With multiple generations in the same `ChatResponse`, use response-level usage according to the provider's contract if it represents aggregated usage. Do not add response-level usage together with per-generation usage if they describe the same call, as that risks double-counting. When a provider does not clearly document usage scope, store raw values and mark the aggregation rule as unspecified.

## 10. Metadata in Streaming

With streaming, the application receives multiple chunks instead of a single complete `ChatResponse`. Early chunks may contain content without final usage; usage metadata may appear only on the final event or not be sent by the provider in streaming mode.

```java
Flux<ChatResponse> responseStream = chatClient.prompt()
    .user(question)
    .stream()
    .chatResponse();
```

When processing streams:

- Distinguish chunk metadata from aggregated usage for the whole request.
- Do not sum token usage from every chunk if the provider repeats cumulative values on each chunk.
- Finalize usage only when the stream completes normally and the provider has supplied the final metadata.
- If the stream is canceled or fails, record an incomplete status; actual usage may be missing or reported later by the provider.
- If streaming usage is unavailable, mark cost as unknown or use a separate estimate with its methodology clearly labeled.

Streaming can improve display responsiveness, but complicates measurement. Verify exact provider behavior, especially how to enable usage on the final event and how finish reasons are represented.

## 11. Logs, Metrics, and Traces

The three observability data types serve distinct purposes:

| Type | What Is It Used For? | Appropriate Fields |
|---|---|---|
| Event logs | Investigating a specific request or failure. | Trace ID, attempt ID, provider, model, response ID, finish reason, outcome. |
| Metrics | Tracking trends and alerting at system scale. | Request count, error rate, latency, prompt/completion tokens, estimated cost. |
| Traces | Viewing steps and timings of a flow spanning multiple services. | Model call span, data retrieval, tool calls, retries, and per-step duration. |

Spring AI can integrate with the Micrometer ecosystem's observation mechanism to observe client/model calls when configured. Captured metrics, tags, and metadata depth depend on the version, provider, and instrumentation setup. Do not assume every field appears automatically; verify actual observations in your runtime environment.

Use tags with bounded cardinality such as provider, model, environment, and feature name. Do not use user ID, email, prompt text, or response text as metric tags, as that creates high cardinality and risks data exposure. Detailed identifiers belong in access-controlled logs or traces.

## 12. Protecting Data When Recording Metadata

Metadata is generally less sensitive than prompt content, though not always harmless. Response ID, model, tenant, correlation ID, or tool name can reveal operational details. Prompts and responses frequently contain personal information, customer data, order IDs, or internal secrets.

Recommended practices:

- Prefer recording essential metadata instead of full requests/responses.
- Never log API keys, Authorization headers, cookies, session tokens, or credentials.
- Mask or strip PII and sensitive business data from logs.
- Restrict read permissions for logs, traces, and dashboards by role.
- Set retention limits and deletion policies according to operational needs.
- Do not use raw prompts or responses as metric labels.
- If sample content must be saved for quality evaluation, use anonymized data and an approved workflow.

You do not need to log the entire system prompt to prove which version was used. You can log a prompt key, prompt version, or template hash alongside the request ID. If a request must be reproduced for investigation, store data references and configuration versions in a controlled store rather than copying secrets into general logs.

## 13. Testing Metadata Preservation

Unit tests can use a fake or mock `ChatModel` to return a `ChatResponse` with predetermined metadata. Tests should verify that the application:

- Accurately extracts response ID, model, usage, and finish reason when present.
- Accepts absent metadata or usage without turning them into fake zeros.
- Records provider failures without exposing credentials.
- Calculates cost using the right pricing table, model, and token units.
- Does not double-count usage across multiple generations or streaming chunks.
- Attaches the same trace ID across steps in one logical request and distinct IDs per attempt.

Integration tests with real providers verify the metadata actually returned by the provider. These tests should use dedicated credentials, enforce spending caps, and not run by default on every build if they depend on external services. Because metadata can vary by model/provider, maintain representative test suites for each supported integration.

## 14. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Dashboard has no token usage | Service only retrieves `.content()` or provider omits usage. | Retain `ChatResponse`, inspect `getMetadata().getUsage()`, and record missing fields. |
| Token usage is 0 despite request running | Application converted null to 0 or provider has not reported usage yet. | Distinguish unknown from zero and inspect the final response. |
| Unknown which model handled the request | Recorded configured provider without recording response model. | Record both the application's provider key and the model name in response metadata if present. |
| Cannot determine why output was truncated | Generation metadata or finish reason was not saved. | Extract generation metadata and preserve the provider-returned value. |
| Cost estimate is wrong | Used one rate across all tokens, models, or providers. | Apply pricing tables by model, token type, and effective date. |
| Cost double-counted | Summed response-level usage with per-generation/chunk usage already included in totals. | Identify the scope of each usage field and aggregate only once. |
| Missing data when streaming | Usage only appears on the final event or was not enabled. | Handle end-of-stream metadata and mark cost unknown when missing. |
| Logs leak data | Full prompts, responses, or auth headers logged. | Log minimal metadata, mask data, and restrict access. |

## 15. Metadata Preservation Checklist

- [ ] Model-calling layer retains `ChatResponse` when diagnostics or cost calculation are required.
- [ ] Response-level metadata and generation-level metadata are kept distinct.
- [ ] Response ID, provider, model, and trace ID are recorded when available.
- [ ] Prompt, generation, and total tokens are stored separately; missing fields remain unknown.
- [ ] Finish reason is recorded if supported by the provider.
- [ ] Duration and status are measured for both successes and failures.
- [ ] Retries and tool rounds have separate attempt/call records for accurate aggregation.
- [ ] Streaming finalizes usage only when trailing metadata arrives and the stream completes.
- [ ] Cost estimation uses pricing tables by model, token type, currency, and effective date.
- [ ] No double-counting of usage across responses, generations, and chunks.
- [ ] Logs contain no secrets or unnecessary sensitive content.
- [ ] Metric tags have low cardinality; detailed identifiers live in protected logs/traces.
- [ ] Unit tests cover missing metadata, provider errors, and cost calculations.

Preserving metadata helps a Spring AI application understand how model calls behave instead of retaining only the answer text. By storing response ID, model, usage, finish reason, duration, and status under clear controls, development teams can diagnose failures, monitor quality, and estimate costs reliably while protecting user data.
