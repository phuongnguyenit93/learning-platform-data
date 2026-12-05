# Handling Requests Exceeding Context Window or Truncated Outputs

Every model has a limit on how much information it can process in a single call, typically expressed as a context window measured in tokens. When total input content is too large, the provider may reject the request. Conversely, if the token budget allocated for output generation is too low, the model may stop mid-sentence, mid-JSON, or before completing the task.

In Spring AI, `Prompt` carries messages and options to `ChatModel`; `ChatClient` provides a fluent API to build and execute requests. Applications must manage both input and output budgets, recognize limit-exceeded errors, and inspect completion status before using the response. Never treat a seemingly well-formed text string as proof that the model finished the task.

## 1. Context Window and Token Budgets

The context window is the maximum number of tokens a model can process in one request or interaction turn according to the provider's counting rules. It usually comprises multiple components, not just the current question:

- System messages and developer instructions.
- Current user message.
- Conversation history included in the request.
- Retrieval/RAG content, documents, citations, and metadata.
- Tool definitions, parameter schemas, and previous tool results.
- Multimodal content such as images, audio, or video as converted by the provider.
- Tokens reserved for the model to generate its reply.

A conceptual budgeting formula:

\[
T_{input} + T_{reserved\_output} + T_{overhead} \leq T_{context}
\]

Where:

- `T_input` is the token count across all messages, tool schemas, and input data.
- `T_reserved_output` is the maximum budget reserved for the model's generated output.
- `T_overhead` is the buffer for provider request framing, metadata, or elements difficult to estimate precisely.
- `T_context` is the limit of the model/deployment being called.

For example, if a model has a 32,000-token context window, you should not consume all 32,000 tokens for input and expect the model to still generate an answer. The application must reserve space for output and a safety margin.

## 2. Distinguishing Context Window from Output Limits

These two limits are related yet distinct:

| Limit | Applies To | Symptoms When Exceeded |
| --- | --- | --- |
| Context window | Total input plus allocated output per model/provider rules | Provider rejects the request because prompt/context is too long or model cannot continue within limits |
| Output token limit | Maximum tokens the model is allowed to generate in the response | Response ends early, possibly mid-sentence or mid-structure |
| Request/payload limit | Body size, file size, image count, or transport limit | HTTP/API rejects the request even if token count has not exceeded context window |

Raising the output limit does not fix a request that already exceeded the context window. Likewise, switching to a model with a larger context window does not automatically resolve payload size limits or provider-specific length limits.

## 3. Why Do Requests Exceed the Context Window?

Common causes:

1. **Growing conversation history:** every turn resends too many older messages.
2. **Retrieval returning too many chunks:** large top-k, long passages, duplicate or low-relevance content.
3. **Monolithic documents:** stuffing an entire PDF, log, codebase, or report into a single prompt.
4. **Bloated tool schemas:** registering unnecessary tools or overly verbose parameter descriptions.
5. **Multimodal content:** high-resolution images, many video frames, or long audio can consume huge budgets.
6. **Duplicated context:** the same data appears in the system prompt, memory, retrieval, and user message.
7. **Mismatched model/deployment:** budgets were calculated for a large-context model, but requests route to a smaller model.

You cannot accurately estimate tokens merely by counting characters or words. Tokenizers split source code, Vietnamese text, URLs, JSON, and multimodal inputs differently.

## 4. Recognizing Context Overflow Errors

When input exceeds the limit, the provider usually returns an error before generating any model output. Some APIs use HTTP 400 or a custom error code with messages like `context length exceeded`, `prompt too long`, or `maximum context length`. Exact exception names and error response structures depend on the provider integration and Spring AI version.

The application should classify errors based on provider-returned details:

| Signal | Possible Interpretation | Resolution |
| --- | --- | --- |
| Context length exceeded / prompt too long | Total input does not fit in the context window | Trim input, memory, or retrieval, then perform a bounded retry |
| Payload too large | Request body/media exceeds transport limits | Reduce file sizes, media count, or split the task |
| Invalid max tokens | Output limit value is invalid or exceeds permitted cap | Check options for the model/provider |
| Rate limit / quota | Rate or quota exceeded | Backoff, queue, or return a retryable status |
| Timeout | Provider took too long or network is slow | Adjust timeouts and task size; retry only when appropriate |

Do not catch every HTTP 400 and treat it as context overflow. A request might have an invalid model ID, parameter, or schema. Rely on the integration's normalized error codes/responses, preserve the root cause in internal logs, and return a safe message to the client.

## 5. Estimating Tokens Before Calling the Model

Pre-estimation helps the application catch requests at risk of exceeding limits before sending them to the provider. Use a tokenizer matching the target model or an estimator supplied by the integration.

Spring AI includes the `TokenCountEstimator` abstraction in versions that provide tokenizers. You can wrap it behind a service to estimate prepared content:

```java
import org.springframework.ai.tokenizer.TokenCountEstimator;
import org.springframework.stereotype.Component;

@Component
class PromptBudgetService {

    private final TokenCountEstimator tokenCountEstimator;

    PromptBudgetService(TokenCountEstimator tokenCountEstimator) {
        this.tokenCountEstimator = tokenCountEstimator;
    }

    int estimateTextTokens(String text) {
        return tokenCountEstimator.estimate(text);
    }
}
```

This example illustrates using the abstraction; concrete implementations and tokenizer configuration depend on the Spring AI version. If the application uses multiple models/providers, do not use a single estimator for every model when tokenizers differ. Bind the estimator to the corresponding model or route.

For multi-message prompts, estimate the entire payload after assembling system instructions, history, retrieval, and tool definitions. Estimating only the user question undercounts the actual budget.

A token estimator is still only an estimate. Providers may add framing overhead, meter media using proprietary rules, or run a different tokenizer version. Therefore, keep a safety margin and monitor real errors.

## 6. Budgeting by Model and Task

Do not apply one global limit across all models. Maintain configurations per model/deployment and use case:

```java
record ModelBudget(
        int contextLimit,
        int reservedOutputTokens,
        int safetyMarginTokens) {

    int maxInputTokens() {
        return contextLimit - reservedOutputTokens - safetyMarginTokens;
    }
}
```

For example, a short classification task can reserve fewer output tokens; a report-synthesis task requires a larger output allocation. Budgets should be tuned to real model limits, desired answer length, and prompt variance.

When computing `maxInputTokens`, ensure the value is positive and reject invalid configurations. Never pull the context limit from a global constant if the system can route across multiple models.

## 7. Trimming Context Before Calling the Model

When a request approaches or exceeds the budget, trim data by relevance and necessity:

1. Remove duplicate messages, unnecessary metadata, and out-of-scope history.
2. Keep system instructions and mandatory safety rules; never arbitrarily truncate the start of the prompt.
3. Retain the current question plus the most recent turns needed for meaning.
4. Summarize older history into a bounded summary preserving key decisions and facts.
5. Reduce retrieval passages, filtering by permissions and relevance, and deduplicating chunks.
6. Include only required business fields; never serialize entire entities or database records.
7. Supply only the tools needed for the current task, with concise descriptions and schemas.
8. Downscale or transform media per model capabilities, such as selecting video frames or cropping relevant image regions.

Never blindly truncate a prompt string by character count. Doing so can strip delimiters, critical instructions, or the end of JSON structures, without guaranteeing proportional token savings.

## 8. Managing Conversation History and ChatMemory

If using `ChatMemory`, enforce limits by message count or token budget. A practical strategy keeps system instructions in client configuration, retains a window of recent messages, and stores summaries of older turns in separate memory.

Conceptual logic example:

```java
List<Message> selectConversationContext(
        List<Message> history,
        int maxHistoryTokens,
        TokenCountEstimator estimator) {

    List<Message> selected = new ArrayList<>();
    int usedTokens = 0;

    for (int i = history.size() - 1; i >= 0; i--) {
        Message message = history.get(i);
        int messageTokens = estimator.estimate(message.getText());

        if (usedTokens + messageTokens > maxHistoryTokens) {
            break;
        }

        selected.add(0, message);
        usedTokens += messageTokens;
    }

    return selected;
}
```

This snippet illustrates the algorithm; add imports, appropriate content extraction per `Message` subtype, and handling for assistant/tool message pairs. Never split mid-way through a tool call and tool result pair if the model/provider requires them together. Also preserve role boundaries and conversation/tenant isolation.

In production systems, estimate tokens across the entire prepared message—not just `message.getText()`—since messages may carry media or metadata. When using summaries, version them and preserve source references to verify critical facts.

## 9. Trimming RAG Data and Long Documents

RAG does not mean stuffing every retrieved passage into the prompt. A retrieval pipeline can:

- Filter documents by tenant, permissions, and status prior to ranking.
- Choose top-k dynamically based on budget rather than a large fixed constant.
- Use a reranker to prioritize higher-relevance chunks.
- Remove duplicate or heavily overlapping chunks.
- Split chunks along semantic boundaries and token limits, avoiding breaking mid-sentence or mid-table where possible.
- Preserve source metadata such as document ID, version, and location for citations.
- Summarize long documents section by section then synthesize, keeping provenance for each conclusion.

For large reports, contracts, or codebases, use a map-reduce workflow: process each chunk in its own request, produce structured summaries, and then synthesize the summaries. Verify the synthesis step does not drop edge-case conditions or critical details.

## 10. Allocating Budget for Output

Even when input fits inside the context window, the model can still be truncated if the output limit is too low. When configuring request options, set the output budget based on the task type:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

String answer = chatClient.prompt()
        .options(OpenAiChatOptions.builder()
                .maxTokens(1200)
                .build())
        .system("Summarize the document by main sections, clearly stating limitations and conclusions.")
        .user(documentContext)
        .call()
        .content();
```

`maxTokens` in this example is a provider-specific option whose exact name and meaning may vary across Spring AI versions and APIs. Some models/providers use fields such as `maxCompletionTokens` or other limits. Verify your target model and never assume options share identical names across all integrations.

Do not set output limits too low for tasks requiring long JSON, multi-part reports, or answers with many fields. Conversely, overly high limits can increase cost and latency. Pick a budget aligned with the output contract, then check the finish reason.

## 11. Detecting Truncated Output via Finish Reason

When you need to know why the model stopped, keep `ChatResponse` instead of extracting only the string via `.content()`:

```java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
        .user(question)
        .call()
        .chatResponse();

String content = response.getResult().getOutput().getText();
String finishReason = response.getResult()
        .getMetadata()
        .getFinishReason();
```

Some providers return a finish reason such as `length` when generation stops due to token limits; exact values vary across APIs. `stop` typically denotes normal completion or hitting a stop sequence, though it must be interpreted per provider. Some providers omit finish reasons or integrations may not map all metadata.

The application should:

1. Verify that response, result, and metadata exist.
2. Read the finish reason if supplied by the provider.
3. If the reason indicates hitting a limit, mark the response incomplete.
4. If finish reason is absent, add output-contract validation and transport completion checks.
5. Never treat text ending with a period or nearly complete JSON as proof of completeness.

## 12. Handling Truncated Structured Output

JSON or DTO outputs are especially fragile under truncation. If the model halts mid-JSON, parsers may report missing braces, unclosed strings, or incomplete fields.

Handling workflow:

- Check finish reason and provider errors before parsing.
- If the response is truncated, never persist a partial DTO as valid data.
- Identify the cause: low output budget, insufficient remaining context, inappropriate stop sequence, or transport failure.
- Increase the output budget if context headroom remains; otherwise shrink input or split the task.
- Ask the model to regenerate the full structure only under a clear contract and without causing side effects.
- Re-parse the entire output and run schema/domain validation.

Avoid blindly sending "continue" on partial JSON. The model may repeat fields, alter brackets, or emit inconsistent structures. For critical tasks, regenerating a complete response conforming to the schema is usually easier to verify. If continuation is necessary, anchor the exact continuation point, preserve prior output, and validate the complete final JSON.

## 13. Handling Interrupted or Incomplete Streaming

With `.stream()`, the application may receive many chunks before the provider errors or stops due to a token limit. Receiving some chunks does not mean the response is complete.

When accumulating content:

```java
Mono<String> completeAnswer = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .collect(StringBuilder::new, (builder, chunk) -> builder.append(chunk))
        .map(StringBuilder::toString);
```

`collect(...)` emits the string only after the publisher completes normally. If the stream emits an error, the `Mono` terminates with an error. However, normal publisher completion is not always enough to confirm the model did not hit a token limit; inspect final metadata if the integration supplies it.

If the UI already displayed partial content before detecting truncation, emit an incomplete status or a retry prompt. Never persist partial content as a final answer. When a client cancels the subscription, distinguish cancellation from normal completion.

## 14. Retries and Recovery Strategies

Not every error should be retried the same way:

| Scenario | Should Retry? | Action |
| --- | --- | --- |
| Context overflow | Do not retry request as-is | Trim context, select an appropriate model, or split the task before a bounded retry |
| Output truncated by token limit | Possibly, after adjusting | Increase output budget if context permits; otherwise trim input/split task |
| Media payload too large | Do not retry payload as-is | Resize, reduce media count, or process in parts |
| Rate limit | Possibly | Backoff, cap attempts, and respect `Retry-After` if returned |
| Transient network/5xx error | Possibly | Bounded retry, timeouts, and jitter |
| Wrong model/options/schema | Do not retry request as-is | Fix configuration or request before calling again |
| JSON parse error with normal finish reason | Do not retry by default | Inspect prompt, format, and converter; may request bounded regeneration |

Retries can yield different output and incur extra cost. For requests with tool calls or side effects, require idempotency and state checks before re-executing. Never automatically resend a tool call merely because the final response was truncated.

## 15. Choosing a Model with a Larger Context Window

If a task genuinely needs to process a lot of data in one pass, route to a model with a larger context window. However, evaluate:

- Whether the provider and deployment support that model.
- Input/output pricing, latency, and quota.
- Whether the model supports required modalities, tool calling, and structured output.
- Whether data is permitted to be sent to that provider/region.
- Whether quality on the actual task meets requirements.

A larger context model does not replace removing redundant data. Sending entire conversation histories or irrelevant documents still raises cost, latency, and data-exposure risks.

## 16. Observability and Alerting

To investigate context and truncation failures, record per-request metadata:

- Provider, model/deployment, and configuration version.
- Estimated input tokens, output budget, and safety margin.
- Message count, retrieval chunk count, tool definition count, and media count.
- Finish reason, actual usage if returned by provider, and parse/validation status.
- Provider error code, HTTP status, correlation ID, and processing duration.
- Context trimming attempts, retries, or model fallbacks.

Do not log full prompts, documents, or sensitive transcripts by default. Log lengths, source IDs, and counts instead of raw content. Track context overflow rate, token-limit termination rate, structured output parse failure rate, and p95 latency to spot trends.

## 17. Testing Context Budgets and Truncation

Unit tests should verify budget logic and response handling with mocked metadata:

1. Prompts within budget are sent to the model.
2. Prompts exceeding thresholds are trimmed or rejected before calling the provider.
3. History is bounded while keeping system instructions and tool call/result pairs intact.
4. Retrieval deduplicates passages and enforces permissions before counting tokens.
5. Output limits are chosen based on task type and remaining context.
6. A finish reason indicating token limit prevents marking the response complete.
7. Truncated structured outputs are never persisted.
8. Streaming errors or cancellations do not create completed records.
9. Context overflow never retries the exact same unmodified prompt.
10. Fallback models obey data policies and capability requirements.

Integration tests should send incrementally larger requests in a controlled environment to confirm actual model/deployment limits. Never hardcode one fixed context number across all models or provider versions.

## 18. Self-Check

1. What components make up the context window besides the current user question?
2. What is the difference between context overflow and an output token limit?
3. Why is character counting insufficient to predict token counts?
4. What techniques trim context while preserving system instructions and critical facts?
5. Why should you retain `ChatResponse` to inspect the finish reason?
6. How should truncated JSON be handled before persisting data?
7. Why is retrying an unmodified request usually unhelpful on context overflow?
8. When streaming breaks after several chunks, how should the application report and persist state?

Handling context overflow and truncation requires managing budgets before calling the model, trimming data by relevance, reserving enough tokens for output, and checking completion status. When a response is incomplete, keep it in an incomplete state, resolve the root cause, and only then retry or split the task; never feed partial data into business workflows.
