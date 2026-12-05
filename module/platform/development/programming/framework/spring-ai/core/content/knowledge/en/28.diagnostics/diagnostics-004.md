# Diagnosing Empty Results, Truncated Outputs, and Conversion Failures

In the **SPRING_AI_CORE** module, Spring Boot applications typically receive model responses through `ChatModel`, `ChatClient`, `ChatResponse`, and output converters. A call that does not throw an exception does not guarantee a usable result: the content might be empty, the model might stop because it hit a token limit, the response might contain only a tool call, or the provider might return content that does not match the format the application expects.

Three incident categories need to be distinguished: **empty results**, **truncated outputs**, and **conversion failures**. Each category has different causes and fixes. Empty results require checking the response, finish reason, and application handling branches; truncated outputs require inspecting generation limits and stop status; conversion failures require checking raw content, schemas, and Java type-mapping rules.

After this lesson, learners will be able to:

- Read content, metadata, and finish reasons in `ChatResponse`.
- Distinguish empty content from refusals, tool calls, provider errors, and canceled streams.
- Identify output truncated by token limits or endpoint limits.
- Distinguish normal completion from termination due to `length` or content filters.
- Diagnose JSON errors, schema mismatches, and DTO conversion issues.
- Build safe validation and fallback handling when results are unusable.
- Record diagnostics without leaking prompts or sensitive data.
- Write tests for empty, truncated, malformed, and conversion failure cases.

## 1. Three Incident Categories and Approaches

| Category | Symptoms | First Question |
|---|---|---|
| Empty results | `content()` is `null`, an empty string, or whitespace-only; stream emits no content. | Does the response have a generation? What is the finish reason? Is there a refusal or tool call? |
| Truncated outputs | Answer stops mid-sentence, JSON lacks closing braces, or a list ends incomplete. | Did the model stop due to `length`, output token budget, or an endpoint limit? |
| Conversion failures | Content exists, yet `.entity(...)`, the output converter, or Jackson cannot build the DTO. | Does raw content match the expected format/schema and data types? |

Do not handle all three by blindly retrying the same request. Retrying can add cost and produce different outputs; if the root cause is an oversized prompt, too low a max output limit, or an incompatible schema, retrying with the same configuration usually repeats the failure.

## 2. Reading ChatResponse Instead of Only Calling content

`ChatClient.call().content()` is convenient when the application only needs the final string. When diagnostics are needed, inspect `ChatResponse` to view generations and metadata. With `ChatModel`, the response can be obtained directly from `call(Prompt)`:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public void inspectResponse(ChatModel chatModel, String question) {
    ChatResponse response = chatModel.call(new Prompt(question));

    if (response == null || response.getResult() == null) {
        throw new EmptyAiResponseException("Model returned no generation");
    }

    AssistantMessage output = response.getResult().getOutput();
    String text = output == null ? null : output.getText();
    String finishReason = response.getMetadata() == null
        ? null
        : response.getMetadata().getFinishReason();

    // Log normalized status; do not log the full prompt/response.
    inspectTextAndFinishReason(text, finishReason);
}
```

`EmptyAiResponseException` and `inspectTextAndFinishReason(...)` are application-defined components. Exact metadata APIs may add fields or vary across Spring AI versions and provider integrations; check the exact dependency version in use. In current Spring AI APIs, `ChatResponse` provides generations and metadata, while `AssistantMessage` holds the assistant text along with information such as tool calls when present.

Metadata may contain model, usage, finish reason, and response identifiers depending on the provider. Do not assume every provider returns all fields or uses identical finish reason strings. Adapters should normalize known values and keep an `UNKNOWN` state when a value is unrecognized.

## 3. Distinguishing Empty, Whitespace, and Missing Generations

A response can be empty in several ways:

- No `ChatResponse` or no generation exists.
- A generation exists, but the output/message is absent.
- Content is `null`.
- Content is the empty string `""`.
- Content contains only spaces or newlines.
- The assistant emitted no text because the response contains a tool call or another content type.

Do not collapse all these cases into a single `content == null` check. For ordinary text answers, you can check as follows:

```java
public boolean hasVisibleText(String content) {
    return content != null && !content.isBlank();
}
```

`String.isBlank()` treats empty strings and whitespace-only strings as having no visible content. If your application processes code, tables, or data where whitespace is meaningful, use an appropriate validation rule instead of stripping or rejecting whitespace blindly.

If text content is empty while a tool call is present, that may be a valid intermediate step in a tool-calling lifecycle. If the application expected a final text answer and instead received an unhandled tool call, inspect tool configuration and API invocation. Never return an empty string as though the task succeeded.

## 4. Checking the Finish Reason

The finish reason indicates why generation ended, if provided by the provider. Common values include:

| Common Finish Reason | General Meaning | Diagnostic Direction |
|---|---|---|
| `stop` | Model finished via a normal stop condition. | Check whether the content actually satisfies all requirements. |
| `length` | Generation stopped due to hitting the token/length limit. | Check output token budget and response length. |
| `content_filter` | Content was stopped or filtered by provider policy. | Check policy and safe handling; do not retry to bypass filters. |
| `tool_calls` / similar | Model ended the turn with a tool invocation request. | Verify the tool call is executed and followed up with another model turn if needed. |
| Missing / unrecognized | Provider did not return one or the adapter could not map it. | Record `UNKNOWN`; do not assume the result is complete. |

Finish reason names and meanings are provider- and model-specific. The examples above represent common concepts, not a universal enum guaranteed across every adapter. Normalize into an internal enum such as `STOP`, `LENGTH`, `CONTENT_FILTER`, `TOOL_CALLS`, and `UNKNOWN`, while storing a sanitized raw reason to aid investigation.

A response with finish reason `stop` can still fail business requirements—for example, the model returns a short sentence that omits required fields. Conversely, `tool_calls` does not mean the model failed; it may be an intermediate step. Always evaluate finish reason alongside output type and task goals.

## 5. Empty Results: Diagnostic Workflow

When the application receives an empty result, inspect in order:

1. **Was the request actually sent?** Verify the service called the model rather than returning early due to validation, cache, or policy.
2. **Are response and generation present?** Check `ChatResponse`, generation count, and output.
3. **Is text present?** Distinguish `null`, empty, and blank.
4. **Is there a tool call, refusal, or another output type?** Text might not be the only component of the response.
5. **What is the finish reason?** Check for `content_filter`, `tool_calls`, `length`, or unknown status.
6. **Was a stream canceled or errored before the first chunk?** Inspect reactive signals and client connection state.
7. **Did a mapping step drop the content?** Check converters, filters, trimming, or code reading the wrong generation.

Common root causes:

- Provider returned a valid response with no text for that task type.
- Model refused or filtered content under safety policy.
- Application reads only text while the model returned a tool call.
- Client disconnected, causing the subscriber to cancel the stream.
- Adapter/provider threw an error and the application swallowed the exception, returning an empty default string.
- Code accessed the wrong `result` or failed to handle multiple generations.

Do not use `orElse("")` or `content == null ? "" : content` to hide failures without recording status. An empty string can mislead downstream systems into thinking the AI answered successfully.

## 6. Truncated Outputs Caused by Token Limits

Models have both a context window limit and an output token limit. If generation hits `max output tokens`, the provider may terminate with a finish reason corresponding to `length`. Output may stop mid-sentence, mid-JSON object, or before finishing a list.

Common causes:

- Output token limit is configured too low for the task.
- Prompt asks for too much content, such as explaining many topics or generating a long list.
- Model must include many citations, tables, or structured fields.
- Large input context reduces the remaining budget inside the overall context window.
- Model/provider enforces its own output cap even if the application requests a higher value.

Not every short response is truncation. If the finish reason is `stop`, the model may have intentionally ended. If the response ends with `length`, that is a stronger signal that generation was capped, though the application still needs to inspect content and metadata.

## 7. Handling a `length` Finish Reason

When output is truncated, choose an action based on content type:

- Increase the output token budget if the model/provider permits it and the request stays within context and cost budgets.
- Instruct the model to answer more concisely or split the output into bounded parts.
- For long documents, process via chunking/map-reduce or RAG rather than demanding a massive single response.
- For JSON/DTOs, never parse or persist an incomplete response as a valid object.
- You may request continuation from the stopping point if the protocol and application manage already-received content; verify overlap and avoid duplicated text.
- Return an "incomplete output" status if safe recovery within the same request is impossible.

Do not raise `maxTokens` indefinitely. Account for context limits, tenant budgets, cost, deadlines, and provider caps. Specific option names such as `maxTokens`, `maxCompletionTokens`, or provider-specific properties depend on the model, provider, and version; use options supported by the active adapter.

## 8. Detecting Truncation in the Application

You can normalize finish reason and content into an internal result model:

```java
public enum GenerationEnd {
    STOP,
    LENGTH,
    CONTENT_FILTER,
    TOOL_CALLS,
    UNKNOWN
}

public record TextGenerationResult(
    String text,
    GenerationEnd end,
    boolean complete
) {}
```

`GenerationEnd` and `TextGenerationResult` are application-defined types. An adapter maps the provider's raw finish reason into the enum. A simple policy for tasks requiring complete text:

```java
public TextGenerationResult validateTextResult(
        String text, GenerationEnd end) {

    if (end == GenerationEnd.LENGTH) {
        return new TextGenerationResult(text, end, false);
    }

    if (end == GenerationEnd.CONTENT_FILTER) {
        return new TextGenerationResult(null, end, false);
    }

    if (text == null || text.isBlank()) {
        return new TextGenerationResult(text, end, false);
    }

    return new TextGenerationResult(text, end, end == GenerationEnd.STOP);
}
```

This example treats `STOP` as the completion condition for a straightforward text task. In practice, a provider may omit the finish reason or return a different value; in that case, `UNKNOWN` should not automatically be treated as complete if the business contract requires confirmation. For tool calling, a separate policy is needed to handle `TOOL_CALLS` and subsequent conversation turns.

## 9. Empty or Interrupted Streaming Output

With `ChatClient.stream().content()`, the application receives a `Flux<String>` instead of a single complete string. Distinguish among:

- Publisher completes without emitting any chunk.
- Publisher emits only empty/whitespace chunks.
- Publisher emits partial content and then errors.
- Client cancels the subscription before the model finishes.
- Publisher completes normally after emitting full content.

Example tracking stream state:

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.ai.chat.client.ChatClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public Flux<String> streamAnswer(ChatClient chatClient, String question) {
    return Flux.defer(() -> {
        AtomicBoolean hasText = new AtomicBoolean();

        return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .doOnNext(chunk -> {
                if (chunk != null && !chunk.isEmpty()) {
                    hasText.set(true);
                }
            })
            .doFinally(signal -> {
                if (signal == SignalType.ON_COMPLETE && !hasText.get()) {
                    recordEmptyStream();
                }
                else if (signal == SignalType.ON_ERROR) {
                    recordStreamError();
                }
                else if (signal == SignalType.CANCEL) {
                    recordStreamCancellation();
                }
            });
    });
}
```

`recordEmptyStream`, `recordStreamError`, and `recordStreamCancellation` are application-defined recording methods. This snippet does not read the finish reason because `Flux<String>` only emits text content; if termination metadata is needed, use the streaming response/metadata API appropriate to your adapter version or record it at the provider layer. Never infer stream completion merely because the client received one chunk.

If a client disconnects, `CANCEL` may propagate upstream through the reactive pipeline depending on the server and adapter. Test propagation under your real configuration. Never log cancellation as a provider error or as successful completion.

## 10. Conversion Failures: Separating Parse Errors from Validation Errors

Structured output typically has two stages:

1. **Parse/conversion:** converting model-returned text into a Java object.
2. **Validation:** verifying that the resulting object satisfies data contracts and business rules.

For example, JSON may parse cleanly into `OrderSummary`, yet have a negative `total` or an invalid `status`. That is a validation/business error, not a JSON parse error.

| Error Type | Example | Where to Handle |
|---|---|---|
| Malformed JSON | Missing `}`, mismatched quotes. | JSON parser/converter. |
| Wrong root type | Model returns an array when the DTO expects an object. | Converter/schema. |
| Missing required field | Missing `orderId`. | Bean Validation or schema validation. |
| Wrong value type | `total` is a string instead of a number. | Deserializer/type mapping. |
| Unknown enum | `status` is not in the Java enum. | Deserializer or validation. |
| Domain violation | Negative `quantity` or end date before start date. | Domain/service validation. |
| Incomplete JSON | Response truncated mid-object. | Check finish reason before parsing; do not patch arbitrarily. |

Clear categorization helps the application decide whether to adjust prompts/schemas, increase token budgets, fix the parser, or reject the data.

## 11. Diagnosing JSON and DTO Conversion Errors

For tasks expecting JSON, you can retrieve the raw string first and parse explicitly to isolate failures cleanly:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public OrderSummary parseOrderSummary(
        String rawContent,
        ObjectMapper objectMapper) {

    if (rawContent == null || rawContent.isBlank()) {
        throw new EmptyAiResponseException("No JSON content");
    }

    try {
        OrderSummary result = objectMapper.readValue(
            rawContent, OrderSummary.class
        );
        validateOrderSummary(result);
        return result;
    }
    catch (JsonProcessingException exception) {
        throw new AiOutputConversionException(
            "Model content is not valid JSON", exception
        );
    }
}
```

`OrderSummary`, `validateOrderSummary`, `EmptyAiResponseException`, and `AiOutputConversionException` are application-defined types/methods. `JsonProcessingException` is Jackson's exception. In this example, domain validation runs after parsing; keep validation errors in a distinct exception type instead of wrapping them into `JsonProcessingException`.

When using `ChatClient.call().entity(OrderSummary.class)`, Spring AI handles conversion according to the response spec's converter configuration. This is concise, but when detailed diagnostics are needed, retrieve `.content()` or `ChatResponse` first, check the finish reason, and then parse and validate explicitly. Do not retain sensitive raw responses in logs solely for debugging.

## 12. JSON Code Fences and Out-of-Schema Text

Some models may wrap JSON inside a Markdown code fence:

```text
```json
{"orderId":"ORD-1001","status":"SHIPPED"}
```
```

If the parser expects pure JSON, code fences or preamble text such as "Here is the JSON:" will cause parsing to fail. The best fix is configuring the prompt/provider to enforce raw format and using native structured output when supported by the provider.

Do not strip arbitrary text with a broad regex and parse the remainder as trusted data. If the application permits unwrapping code fences, allow only an explicit wrapper format, inspect the inner text, and still run full schema/domain validation. For critical workflows, reject out-of-contract formatting and record a conversion failure so the prompt can be tightened.

## 13. Schema Mismatches and Data Types

The Java schema and model schema must agree on:

- Field names and naming conventions.
- Required/optional and nullable semantics.
- Integer, decimal, and unit types.
- Enum values and casing.
- Date/time formats and timezones.
- Lists, nested objects, and element count limits.
- Extra properties absent from the DTO.

For example, a model might return `"amount": "1.250,50"` while the DTO expects `BigDecimal`. Such strings depend on locale and separators; do not let the deserializer guess. Specify numeric/currency formats explicitly in the schema, use unambiguous types, and validate units.

For enums, list valid values in the prompt/schema whenever possible. However, never trust the model to always comply; parsers and validators must reject out-of-set values. Avoid mapping an unrecognized value to a default enum if doing so could corrupt business logic.

## 14. Using Structured Output Properly

Structured output can rely on converter instructions guiding the model or on a provider's native schema mode. Native constrained output reduces formatting errors, yet still does not guarantee factual or business-level correctness.

Recommended steps:

1. Define a minimal DTO/schema without extraneous fields.
2. Specify required fields, data types, enums, and bounds clearly.
3. Use `.entity(...)` or the output converter appropriate for your Spring AI version.
4. Check the finish reason and truncation indicators before treating output as complete.
5. Run Bean Validation and domain validation.
6. Only persist or trigger actions after validation passes.

If a model/provider does not support certain JSON Schema constraints, the adapter may reject the configuration or fall back to a different converter. Do not assume all schema keywords are supported identically across providers.

## 15. Fallbacks When Results Are Unusable

Fallbacks should match the root cause:

| Cause | Appropriate Fallback |
|---|---|
| Empty content for unclear reasons | Record error, perform bounded retry if request is safe and deadline permits; otherwise return a temporary error. |
| Finish reason `length` | Increase output budget within limits, tighten scope, or split the task. |
| Content filter / refusal | Return a safe message or valid guidance; do not retry to evade filters. |
| Unhandled tool call | Route into the tool execution flow or return a capability error; do not treat tool calls as final text. |
| Malformed JSON | Optionally issue a single format-repair request with explicit schema; cap retries and cost. |
| Domain validation failure | Reject result, request clarification, or route for review; do not auto-correct critical values. |
| Stream canceled | Mark request interrupted; do not persist partial output as complete. |

A "repair prompt" can ask the model to fix invalid JSON, yet it remains another model call with real cost and may alter data. Never use automated repair to legitimize critical information such as monetary amounts, access permissions, payment statuses, or legal records without verification from an authoritative source.

## 16. Logging and Observability for Diagnostics

Log structured metadata:

- Correlation ID and attempt ID.
- Provider, model, and integration version if known.
- Normalized finish reason and sanitized raw reason.
- Generation presence, text presence, and text length in characters or estimated tokens.
- Input/output token usage if provided by the provider.
- Conversion outcome: success, malformed, schema mismatch, or validation failure.
- Stream outcome: complete, empty, error, or cancel.
- Model call duration, TTFC (time to first chunk) for streaming, and total latency.

Do not write full prompts, responses, uploaded files, API keys, or raw provider bodies to general logs. If samples must be retained for investigation, mask sensitive fields, restrict access, and enforce retention limits. Avoid using request IDs or prompt text as metric labels due to high cardinality.

## 17. Testing Empty, Truncated, and Conversion Failure Cases

Key tests can be decoupled from live providers:

| Group | Case | What to Verify |
|---|---|---|
| Empty response | No response/generation/output. | Service does not return success with an empty string. |
| Empty text | `null`, `""`, whitespace. | Categorized per task rules. |
| Finish reason | `stop`, `length`, content filter, tool calls, unknown. | Accurate status mapping and fallback behavior. |
| Truncation | JSON cut mid-object or sentence cut off mid-thought. | Never parsed or stored as a complete result. |
| Malformed JSON | Invalid quotes or braces. | Categorized conversion failure reported. |
| Schema mismatch | Missing field, wrong type, unknown enum. | Parser/validator rejects per contract. |
| Domain validation | Negative numbers, non-existent IDs, invalid date ordering. | No side effects executed. |
| Streaming | Empty, error before/after chunks, cancel. | Outcomes distinguished and partial output never saved as complete. |
| Fallback | Retry/repair exhausted or deadline expired. | Stable error returned without infinite loops. |

Example parser test with Jackson:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class OrderSummaryParserTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void rejectsMalformedJson() {
        String malformed = "{\"orderId\":\"ORD-1\",\"status\":\"SHIPPED\"";

        assertThatThrownBy(() -> mapper.readValue(
            malformed, OrderSummary.class
        )).isInstanceOf(com.fasterxml.jackson.core.JsonProcessingException.class);
    }
}
```

The test above verifies that the parser rejects truncated JSON; `OrderSummary` is an application-defined DTO. Add tests for syntactically valid JSON with missing fields or domain violations to verify the validation stage separately.

With `ChatResponse`, you can build fixtures/mocks for responses with empty generations, `length` finish reasons, or tool calls. You do not need to call a real model to test classification logic. Integration tests against real providers should only verify that the adapter maps metadata and finish reasons accurately for the deployed version.

## 18. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `.content()` returns null or empty | No text generation, different output type, or adapter failed to map content. | Inspect `ChatResponse`, generation, tool calls, and finish reason. |
| Model returns an incomplete answer | Output token limit or provider cut off the response. | Check `length`, token budget, and endpoint limits. |
| JSON parsing fails | Malformed JSON, code fences, or out-of-schema preamble text. | Inspect sanitized raw content, prompt/schema, and parser. |
| DTO created with nonsensical values | Parsing succeeded, but domain validation is missing. | Run Bean Validation and verify against authoritative data sources. |
| Stream closes with no content | Empty publisher, cancellation, or swallowed error. | Record complete/error/cancel separately and inspect signals. |
| Retries still return failures | Underlying config/prompt/schema cause unchanged. | Fix the root cause; do not retry indefinitely. |
| Tool call treated as final answer | Application reads only text. | Handle tool-calling lifecycle and model follow-up turns. |
| Missing finish reason | Provider omitted it or adapter did not map it. | Record `UNKNOWN`; use additional signals and avoid assuming completion. |

## 19. Diagnostic Checklist

- [ ] Empty responses are distinguished from missing generations and non-text outputs.
- [ ] `ChatResponse` metadata is inspected when diagnostics are needed.
- [ ] Finish reasons are normalized per provider with an unknown fallback state.
- [ ] `length` is handled as a signal that output may be truncated.
- [ ] Content filter/refusal is not treated as an error to retry around policy.
- [ ] Tool calls are distinguished from final text answers.
- [ ] Stream complete, empty, error, and cancel outcomes are tracked separately.
- [ ] Partial JSON is never parsed or saved as a complete DTO.
- [ ] Conversion failures are separated from schema/domain validation failures.
- [ ] Types, enums, required fields, units, and value ranges are validated.
- [ ] Retries/repairs have strict limits, deadlines, and cost controls.
- [ ] No side effects occur from unvalidated output.
- [ ] Logs capture diagnostic metadata without exposing sensitive prompts/responses.
- [ ] Unit tests cover empty, truncated, malformed, schema mismatch, and cancellation scenarios.
- [ ] Integration tests confirm real provider finish reason and metadata mapping.

Empty results, truncated outputs, and conversion failures are three distinct failure modes. By inspecting both content and metadata in `ChatResponse`, distinguishing finish reasons, checking structure before parsing, and validating DTOs before use, a Spring AI application can diagnose issues accurately, avoid storing incomplete data, and execute safer fallbacks.
