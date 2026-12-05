# Finish Reasons and Detecting Truncated Output

A model call that completes technically does not guarantee a complete answer. The model might stop because it finished answering, hit the output token limit, encountered a stop sequence, switched to requesting a tool call, or was terminated by the provider due to another policy. If the application only extracts the text string and displays it, users may not realize the answer was cut off mid-way.

Spring AI provides metadata in the chat result so the application can inspect the finish reason. Combining this metadata with configured token limits, usage, and content structure checks allows the application to detect many incomplete-output cases and handle them appropriately.

This lesson explains how to read the finish reason from `Generation`, distinguish termination types, recognize truncation in both `call()` and streaming modes, recover from truncated output, and test that behavior in a Spring Boot application.

After this lesson, you will be able to:

- Explain what finish reason is and where its metadata resides in `ChatResponse`.
- Read the finish reason from `ChatGenerationMetadata`.
- Distinguish normal completion, hitting a token limit, tool calls, and policy-based termination.
- Detect potentially truncated output using metadata and content validation.
- Distinguish model truncation from network errors or stream cancellation.
- Adjust output limits, split tasks, and perform controlled continuation.
- Log and test incomplete-output scenarios.

## 1. What Is a Finish Reason?

A finish reason indicates why the model or provider stopped a generation. Spring AI can place this information in each `Generation`'s metadata, typically through `ChatGenerationMetadata`.

An overview of the response structure:

~~~text
ChatResponse
├── results: List<Generation>
│   └── Generation
│       ├── output: AssistantMessage
│       └── metadata: ChatGenerationMetadata
│           └── finishReason
└── metadata: ChatResponseMetadata
    └── usage, model, and response-level info
~~~

Finish reason is attached to a generation/candidate because each candidate may terminate in its own way. Usage usually belongs to response-level metadata. When multiple generations exist, do not take the first candidate's finish reason and apply it to all remaining candidates.

There is no single uniform list of finish reasons across all providers. Names and interpretations depend on the service API, model, and integration version. Spring AI provides a common access point, but the application still needs to know the values returned by the provider in use.

## 2. Common Finish Reasons

The names below are common values or representations in model APIs; they are illustrative examples, not a shared enum across all providers:

| Reason Group | Example Raw Provider Values | Possible Meaning |
|---|---|---|
| Normal completion | `stop`, `end_turn`, `completed` | The model completed its generation turn under normal conditions. |
| Output limit reached | `length`, `max_tokens`, `MAX_TOKENS` | The model stopped because it reached the output token limit or equivalent cap. |
| Tool call requested | `tool_calls`, `function_call` | The model ended the current generation to ask the application to execute tools. |
| Filter/policy | `content_filter`, `safety`, `refusal` | The provider stopped or restricted content due to safety policies. |
| Other/unknown | `other`, provider-specific value, or `null` | Not enough information to draw a conclusion from the finish reason. |

Some providers use different strings, change names across versions, or omit this field in certain cases. Record the raw value and cross-check the documentation for your configured provider.

**Normal completion does not mean a correct answer.** Similarly, a finish reason indicating a token limit is a strong signal of truncation, yet you still need to examine the output and task requirements to decide on recovery.

### 2.1. Normalized Categories in Supporting Spring AI Versions

In Spring AI versions that provide `FinishReasonCategory`, the application can read both the provider's raw finish reason and the normalized category:

| `FinishReasonCategory` | Meaning |
|---|---|
| `COMPLETED` | The model finished its answer turn normally. |
| `TRUNCATED` | Output was stopped due to a length or token limit. |
| `TOOL_CALL` | The model requested the application to invoke a tool. |
| `FILTERED` | A safety filter stopped the content or the model refused the request. |
| `OTHER` | A custom reason or one not mapped by Spring AI to common groups. |
| `UNSPECIFIED` | The provider did not supply a reason or it cannot be determined. |

Example:

~~~java
ChatResponse response = chatClient.prompt()
    .user("Summarize the document according to the required sections.")
    .call()
    .chatResponse();

Generation generation = response.getResult();
ChatGenerationMetadata metadata = generation.getMetadata();

String rawReason = metadata.getFinishReason();
FinishReasonCategory category = metadata.getFinishReasonCategory();

if (category == FinishReasonCategory.TRUNCATED) {
    // Inspect the content and choose a recovery strategy.
}
~~~

You can check the entire response with `response.hasFinishReasonCategory(...)` if your version provides this API. Normalized categories reduce per-application string mapping. Still, retain the raw reason for traceability and for cases where a provider introduces new values.

Do not infer the category solely from the raw string if Spring AI already supplies the category. Some providers include extra signals outside the finish reason: for instance, a refusal might be reported via separate metadata even when the raw reason looks like normal completion; some providers may also return a raw stop when actually requesting a tool. Spring AI adapters can use the entire response to classify more accurately.

If your project's Spring AI version does not yet include `FinishReasonCategory`, use the raw finish reason and a dedicated mapping layer as shown in Section 7. Always verify the API available in your actual dependencies before applying examples.

## 3. Reading Finish Reason from ChatResponse

When calling `ChatModel`, the application receives `ChatResponse`, retrieves a `Generation`, and reads its metadata:

~~~java
ChatResponse response = chatModel.call(prompt);

if (response == null || response.getResult() == null) {
    throw new IllegalStateException("Model returned no generation");
}

Generation generation = response.getResult();
ChatGenerationMetadata metadata = generation.getMetadata();

String finishReason = metadata == null
    ? null
    : metadata.getFinishReason();

AssistantMessage output = generation.getOutput();
String text = output == null ? null : output.getText();

log.info("Model finish reason: {}", finishReason);
~~~

`getResult()` is a convenient way to get the first generation. If the application needs to process all candidates, iterate over `response.getResults()` and read each generation's metadata individually.

With `ChatClient`, you can retrieve the full response instead of just text:

~~~java
ChatResponse response = chatClient.prompt()
    .user("Explain how to detect truncated output.")
    .call()
    .chatResponse();

Generation generation = response.getResult();
String finishReason = generation == null
    || generation.getMetadata() == null
        ? null
        : generation.getMetadata().getFinishReason();
~~~

Calling only `call().content()` gives you convenient text but discards the `ChatResponse` structure needed to inspect the finish reason. If business logic must determine whether the result is complete, use `chatResponse()` or the equivalent API for your Spring AI version.

## 4. Distinguishing Finish Reason from Usage and Output Limits

Finish reason states the termination cause reported by the provider. Usage states how many tokens were consumed. Output limits are configurations set by the application or provider for the request. These three pieces of information complement one another:

| Information | Source | How to Use |
|---|---|---|
| Finish reason | Generation metadata | Identify whether the model stopped due to limits, stop sequence, tool call, or policy. |
| Completion/output tokens | Response usage metadata | Compare actual consumption against the configured output limit. |
| Max output tokens | Request/model/provider configuration | Know the threshold the model can hit. |
| Context window | Model/provider specification | Determine the total budget for prompt and output combined. |

Example of reading usage when returned by the provider:

~~~java
ChatResponseMetadata responseMetadata = response.getMetadata();

if (responseMetadata != null && responseMetadata.getUsage() != null) {
    Usage usage = responseMetadata.getUsage();
    log.info(
        "Token usage: prompt={}, completion={}, total={}",
        usage.getPromptTokens(),
        usage.getCompletionTokens(),
        usage.getTotalTokens()
    );
}
~~~

Not every provider returns complete usage. Some fields may be `null`, populated only on the final streaming event, or calculated differently. The application must handle missing metadata without assuming the token count is zero.

When completion tokens equal the exact configured limit, it is a signal worth checking. However, hitting that exact token count does not always prove the content was truncated; combine it with the finish reason and content inspection.

## 5. What Is Truncated Output?

Truncation occurs when generated content stops before fulfilling the request. It can be divided into two categories:

- **Model-side truncation:** the model stops due to an output token limit, stop sequence, or provider rule.
- **Transport/application interruption:** the stream is lost due to timeout, network error, client disconnect, subscription cancellation by the application, or HTTP-layer limits.

These two cases require different fixes. If the provider reports `length`, review the token budget or task scope. If the stream throws a network error mid-way, investigate connectivity, timeouts, and cancellation. Do not lump every short response into "model truncated".

Example of potentially truncated output:

~~~text
Request: List and explain 10 deployment steps.

Output:
1. Analyze requirements...
2. Prepare environment...
3. Configure dependencies...
4. Build service...
5. Write tests...
~~~

If the model stops after step 5 even though 10 steps were requested, the application must check the finish reason, usage, and stream status before treating this as a complete answer.

## 6. Indicators That Output May Be Incomplete

Do not rely solely on whether the last sentence lacks a period. Combine multiple indicators:

| Indicator | Signal Strength | How to Verify |
|---|---|---|
| Finish reason indicates limit reached | Strong | Cross-check raw value with provider documentation. |
| Completion tokens hit configured max output | Strong but insufficient alone | Also inspect finish reason and content. |
| Unclosed JSON/XML/code block or parse failure | Strong for structured output | Parse, validate schema, or compile in a safe test environment. |
| List/table stops mid-way despite requested count | Helpful | Check item count against original request. |
| Last sentence ends mid-sentence or mid-code | Helpful but heuristic | Cross-check finish reason, usage, and structure. |
| Stream emits error/cancel instead of complete | Clear transport signal | Check Reactor errors, network, and client disconnect. |

An answer can end with a period and still omit crucial parts. Conversely, a paragraph ending without a period is not guaranteed to be truncated. A more reliable approach is verifying task-specific completion conditions.

Examples:

- Task requesting 5 JSON fields: verify all 5 fields are present, properly typed, and parseable.
- Task requesting 10 items: count items and confirm no closing section is missing.
- Task requesting an explanation with examples: check both the explanation and examples.
- Code generation task: verify syntax, compilation, and tests in an appropriate environment.
- Document Q&A task: verify conclusions and citations are grounded.

## 7. Mapping Raw Finish Reasons When No Normalized Category Exists

In versions without `FinishReasonCategory`, finish reason names depend on the provider, so interpretation should be centralized in a dedicated class rather than scattered string comparisons throughout the application. If your version already includes normalized categories, prefer the category provided by Spring AI/provider integration.

Illustrative example:

~~~java
public enum GenerationEndStatus {
    NORMAL,
    OUTPUT_LIMIT,
    TOOL_HANDOFF,
    POLICY_STOP,
    UNKNOWN
}

public class FinishReasonClassifier {

    public GenerationEndStatus classify(String rawReason) {
        if (rawReason == null || rawReason.isBlank()) {
            return GenerationEndStatus.UNKNOWN;
        }

        String reason = rawReason.trim().toLowerCase(Locale.ROOT);

        return switch (reason) {
            case "stop", "end_turn", "completed" ->
                GenerationEndStatus.NORMAL;
            case "length", "max_tokens", "max_output_tokens" ->
                GenerationEndStatus.OUTPUT_LIMIT;
            case "tool_calls", "function_call" ->
                GenerationEndStatus.TOOL_HANDOFF;
            case "content_filter", "safety", "refusal" ->
                GenerationEndStatus.POLICY_STOP;
            default -> GenerationEndStatus.UNKNOWN;
        };
    }
}
~~~

This is an illustrative compatibility mapping table, not an exhaustive list or universal standard. Add actual values from the provider you use and retain the raw finish reason to investigate when providers introduce new values. Do not turn `UNKNOWN` into `NORMAL`; missing metadata does not prove the answer is complete. Manual string mapping can also miss provider-specific signals such as refusal metadata or tool calls detected from response structure.

## 8. Workflow for Detecting Truncated Results

An inspection workflow may include:

1. Confirm the response and generation exist.
2. Read the raw finish reason of each generation.
3. Read usage and compare it with the request's output limit if available.
4. Check content against the task requirements.
5. For JSON/DTO, parse and validate the schema.
6. For lists or counted structures, confirm all expected items are present.
7. For streaming, distinguish `onComplete`, `onError`, and `cancel`.
8. Assign a result status such as `COMPLETE`, `TRUNCATED`, `TOOL_PENDING`, `POLICY_STOP`, or `INTERRUPTED`.

Diagram:

~~~mermaid
flowchart TD
    A["Receive ChatResponse or stream"] --> B["Check Generation/output"]
    B --> C["Read finish reason and usage"]
    C --> D{"Signs of hitting a limit?"}
    D -->|Yes| E["Check content and requirements"]
    D -->|No / unclear| F["Check structure and completion criteria"]
    E --> G{"Missing content or structural errors?"}
    F --> G
    G -->|Yes| H["Mark as TRUNCATED or INCOMPLETE"]
    G -->|No| I["Evaluate other completion statuses"]
    I --> J["COMPLETE / TOOL_PENDING / POLICY_STOP / UNKNOWN"]
    H --> K["Choose appropriate recovery strategy"]
~~~

Classification must align with business logic. For example, `TOOL_HANDOFF` is not truncation: the model is asking the application to execute a tool. `POLICY_STOP` must also be handled according to policy, not by increasing token limits to bypass filters.

## 9. Recovering When the Model Hits Output Limits

When the finish reason indicates output hit a limit, several approaches are available:

### 9.1. Increase the Output Limit Appropriately

If the task genuinely requires a longer answer, increase the output limit in chat options or provider configuration. The parameter name and maximum value depend on the integration and model.

Do not increase indefinitely. Check:

- Does the model support the new output limit?
- Do total input tokens and output tokens fit within the context window?
- Are cost and response latency acceptable?
- Does the provider enforce account- or deployment-specific limits?

### 9.2. Reduce Unnecessary Context

If total context is near the limit, remove duplicate documents, low-relevance history, and unnecessary descriptions. Keep facts, conditions, and exceptions that affect the conclusion.

Reducing input can free up budget for output within the overall context limit. However, do not strip out essential evidence just to make the answer longer.

### 9.3. Split the Task into Smaller Parts

Instead of asking to "write the entire deployment document", split it into sections with clear completion criteria: architecture, configuration, services, testing, and operations. For long lists, use pagination or request a batch of items at a time.

Splitting bounds the length of each generation and makes verification easier. The application must track completed parts to avoid omissions or duplicated content.

### 9.4. Controlled Continuation

You can send the previous output along with instructions asking to continue from where it stopped. You must:

- Store the received content and the latest stopping point.
- Explicitly instruct not to repeat already completed parts.
- Re-supply required constraints and sources.
- Verify that the continuation aligns logically and does not contradict earlier parts.
- Validate the entire combined result after stitching.

Do not simply send "continue" without context. The model may repeat itself, change phrasing, or generate content inconsistent with the prior section. For structured data, prefer generating independent chunks with a schema and identifying keys.

## 10. Special Handling for JSON, DTOs, and Code

Structured output must be verified with a parser or validator, not just by finish reason.

JSON example:

~~~java
try {
    OrderSummary summary = objectMapper.readValue(
        generatedJson,
        OrderSummary.class
    );
    validateOrderSummary(summary);
} catch (JsonProcessingException ex) {
    // Mark output as invalid or incomplete.
    throw new IncompleteModelOutputException(
        "Unable to parse JSON generated by the model", ex
    );
}
~~~

If JSON parsing fails, it may be due to truncation, malformed syntax, or extra text outside the JSON. Do not blindly strip leading/trailing characters until it parses if doing so could hide errors or alter meaning.

For code, compiling/testing is a stronger check than counting braces. Running model-generated code requires sandboxing and appropriate permission restrictions; never execute it directly in a production process merely because the model reported completion.

With Spring AI structured output, mapping to a DTO checks data types but does not guarantee every field is semantically valid. Validate required fields, value ranges, cross-field relationships, and business rules after conversion.

## 11. Detecting Truncation in Streaming

When using `stream().content()` or `stream().chatResponse()`, the application receives multiple elements before the stream ends. Distinguish three signals:

- **Complete:** the reactive stream terminated normally.
- **Error:** the stream terminated due to an error.
- **Cancel:** the subscription was canceled, usually because the client disconnected or the application stopped processing.

`onComplete` only indicates the reactive stream finished; it does not prove the model delivered a semantically complete answer. Inspect finish reason and category if provided by the provider, alongside the accumulated content.

Example skeleton for handling events and state:

~~~java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .chatResponse()
        .handle((response, sink) -> {
            Generation generation = response.getResult();
            if (generation == null || generation.getOutput() == null) {
                return;
            }

            String text = generation.getOutput().getText();
            if (text != null && !text.isEmpty()) {
                sink.next(text);
            }

            // If finish reason is needed, collect metadata per event
            // and identify the final event according to the provider contract.
        });
}
~~~

The snippet illustrates reading text from events. Identifying the final event and reading the finish reason must follow the integration/provider contract; do not assume every event carries completion metadata. In versions with `FinishReasonCategory`, the category on an individual chunk reflects that chunk's content. Some providers spread refusals or tool calls across multiple chunks, so the last chunk's category does not necessarily represent the entire assembled response. If you need a decision over the whole generation, use the response aggregation mechanism supported by the integration or choose non-streaming mode when business logic must verify the complete result before displaying it.

If the client disconnects, do not mark the answer as complete just because the application received some chunks. Record `CANCELLED` or `INTERRUPTED` and retain the fact that the content is partial.

## 12. Do Not Confuse Truncation with Other Termination Types

| Phenomenon | Signals | How to Handle |
|---|---|---|
| Normal completion | Normal finish reason and content meets task criteria. | Accept after validation. |
| Output limit reached | Limit finish reason, usage near/at max output, content may be missing. | Adjust budget, split task, or perform controlled continuation. |
| Stop sequence | Model stopped at a configured stop sequence. | Check whether the stop sequence was used intentionally. |
| Tool handoff | Assistant message contains tool calls, finish reason indicates tool. | Validate and execute tools, then continue conversation if needed. |
| Policy/refusal | Provider reports content filter/safety/refusal. | Handle per policy; do not try to bypass filters by raising token limits. |
| Transport error | Flux errors, timeout, or connection loss. | Investigate network/provider; classify received output as partial. |
| Client cancellation | Subscription canceled. | Stop processing, release resources, and mark as cancelled. |

A stop sequence can terminate the model intentionally yet still leave content incomplete if the application misconfigured the stop string. Therefore, review both the prompt and chat options, not just the finish reason.

## 13. Observability and Logging

To investigate truncation cases, log enough metadata to reconstruct the request context:

- Protected request ID and conversation ID.
- Provider, model/deployment, and configuration version.
- Prompt/template version.
- Output token limit sent.
- Raw finish reason and internal classification status.
- Prompt/completion token usage if available.
- Result status: `COMPLETE`, `TRUNCATED`, `TOOL_PENDING`, `POLICY_STOP`, `ERROR`, or `CANCELLED`.
- Response latency and stream termination state.

Never log API keys, access tokens, or full sensitive data. If partial content must be kept for investigation, apply redaction, access control, and retention policies.

Useful metrics to track:

| Metric | Meaning |
|---|---|
| Output-limit rate | Share of generations ending due to hitting the limit. |
| Incomplete-output rate | Share of results failing completeness checks. |
| Finish-reason distribution | Distribution of termination reasons per model/provider. |
| Average completion tokens | Mean output token count. |
| Retry/continuation rate | Share of requests needing continuation or rerun. |
| Stream interruption rate | Share of streams failing or canceled before completion. |

If the output-limit rate spikes after changing a model or prompt, check limit configurations, context length, and changes in provider behavior.

## 14. Testing Truncated Output Detection

Unit tests should cover:

- Normal finish reason.
- Finish reason reporting token limit.
- Unknown finish reason or null metadata.
- Completion tokens equal to configured limit.
- Unparseable JSON or missing required fields.
- Tool call classified as handoff rather than truncation.
- Stream completion, mid-stream error, and cancellation.

Example classifier test:

~~~java
class FinishReasonClassifierTest {

    private final FinishReasonClassifier classifier =
        new FinishReasonClassifier();

    @Test
    void identifiesOutputLimit() {
        assertThat(classifier.classify("length"))
            .isEqualTo(GenerationEndStatus.OUTPUT_LIMIT);
    }

    @Test
    void keepsUnknownReasonUnknown() {
        assertThat(classifier.classify(null))
            .isEqualTo(GenerationEndStatus.UNKNOWN);
    }
}
~~~

The example tests application-defined mapping logic. Include real raw values from your provider in project fixtures or integration tests.

With real models, do not assert that an answer stops at a fixed text position. Check finish reason, structure, completion criteria, and stream status. Record test results along with model, prompt version, and token limits for comparison during upgrades.

## 15. Common Pitfalls and How to Handle Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Answer stops mid-way yet application reports success | Only checking HTTP/Flux complete, ignoring finish reason and validation. | Classify the result and verify completion criteria. |
| Cannot read finish reason | Only calling `content()` or provider omits metadata. | Use `chatResponse()` and check provider capabilities. |
| Null finish reason treated as normal | Code defaults missing value to success. | Use `UNKNOWN` status and perform additional content checks. |
| Still truncated after raising max output | Hit model/provider ceiling or total context window limit. | Check maximum allowed limits and reduce input context. |
| Retry causes duplicated content | Resending full request after partial emission. | Use continuation with clear join points or replace previous attempt. |
| JSON parse error yet data still persisted | Not validating before writing. | Parse, validate schema, and persist only when valid. |
| Stream completes yet answer is incomplete | Transport-level complete does not guarantee semantic completeness. | Check finish reason and business criteria. |

## 16. Hands-On Exercise

Build a document summarization service with a length limit:

1. Create a prompt asking the model to return a summary with required sections.
2. Configure an output token limit suited to the model/provider.
3. Call `ChatClient.call().chatResponse()` to retrieve the full response.
4. Read finish reason, usage, and generation content.
5. Determine status as `COMPLETE`, `TRUNCATED`, `POLICY_STOP`, or `UNKNOWN`.
6. Verify required sections in the summary.
7. When truncated, try trimming unrelated context or splitting the document into sections.
8. Try a continuation strategy and verify the stitched output contains no duplication.
9. Write tests for null finish reason, output limit, invalid JSON, and canceled stream.

Record raw finish reason, token usage, content length, and validation outcomes. Compare them when changing output limits and context size to understand each setting's impact.

## 17. Key Takeaways

- Finish reason explains why a generation ended based on provider-reported information.
- Read raw finish reason and category from `Generation` metadata when supported by your Spring AI version; usage usually resides in `ChatResponse`-level metadata.
- Finish reason values depend on the provider; there is no uniform list of strings across all models.
- Hitting a token limit is a strong signal of truncation; still inspect content and task requirements.
- Flux completion does not prove the answer is semantically complete.
- Distinguish output limit, stop sequence, tool handoff, policy stop, transport error, and cancellation.
- Recover by adjusting budgets, filtering context, splitting tasks, or applying controlled continuation.
- Validate JSON, DTOs, lists, and code before treating results as complete.
- Log raw finish reason, usage, model, prompt version, and result status to observe non-deterministic output.
