# Handling Empty Content, Refusals, and Non-Text Results

When calling a model via Spring AI, an application often starts by extracting a string from `ChatResponse` or `ChatClient`. However, not every valid response contains text suitable for display to the user. The model may return empty content, refuse the request, request a tool call, return reasoning, return media, or emit a data block that Spring AI has not yet standardized.

With Spring AI 2.1, message content is represented as an ordered list of `MessagePart` objects. `AssistantMessage.getText()` is merely a view over the text parts in that list. Therefore, checking for an empty string is insufficient to conclude a call failed. The application must examine `Generation`, finish reason, message parts, and metadata before deciding whether to display content, execute tools, convert data, or report an error.

## 1. Why Might a Response Contain No Text?

A response without text can arise from several different situations:

| Situation | Possible Signals | Interpretation |
| --- | --- | --- |
| Model requests a tool call | No text, but `ToolCallPart` is present | This is an intermediate step in a tool-calling flow |
| Model returns media | `MediaPart` is present, no text | The result is an image, audio, video, or document |
| Model returns separate reasoning | `ReasoningPart` is present, text answer has not appeared yet | May be part of the generation process or a reasoning-mode response |
| Safety filter blocks output | Content is empty or cut off, finish category is `FILTERED` | Provider or model refused or blocked the content |
| Output hit a limit | Content may be truncated, category is `TRUNCATED` | Model reached token or length limits |
| Provider returned no content | No text or useful parts | Check metadata, response status, and configuration |
| Integration returned an unstandardized block | `UnknownPart` is present | Provider returned a proprietary block type |

These cases require different handling. If every empty response is treated as a generic failure, the application could miss valid tool calls, lose media files, or fail to distinguish a refusal from a failed provider call.

## 2. Understanding getText() Properly in Spring AI 2.1

Starting in Spring AI 2.1, `AssistantMessage`, `UserMessage`, and `ToolResponseMessage` store content as an ordered list of `MessagePart` objects. Common parts include:

| Part Type | Content |
| --- | --- |
| `TextPart` | A text segment |
| `ReasoningPart` | Reasoning or summary returned by the provider; may carry a redacted flag and proprietary payload |
| `ToolCallPart` | Assistant's request to invoke a tool |
| `ToolResultPart` | Tool result, which may contain multiple content part types |
| `MediaPart` | Media such as images, audio, video, or documents |
| `UnknownPart` | Provider-specific block preserved as raw data |

Familiar accessors are views over the corresponding parts:

- `getText()` joins `TextPart` instances in order.
- `getMedia()` retrieves `MediaPart` instances.
- `getToolCalls()` retrieves complete tool calls.
- `getReasoning()` retrieves `ReasoningPart` instances.
- `getParts()` returns the part list in its original order.

A message with parts but no `TextPart` returns an empty string from `getText()`. `getText()` is `null` only when the message has no parts at all. Consequently, the following cases can all produce empty text while carrying very different meanings:

1. An assistant message containing only tool calls.
2. An assistant message containing only media.
3. An assistant message containing only reasoning or unknown parts.
4. A message with no parts.

Do not rely solely on `text == null` or `text.isBlank()` to conclude the model returned no result.

## 3. Inspecting the Entire ChatResponse Before Using It

`ChatResponse` contains a list of `Generation` objects. Each generation represents an output candidate and carries its own metadata. The application should inspect the response, each generation, and the output message before extracting text.

Defensive response-reading example:

~~~java
ChatResponse response = chatClient.prompt()
    .user("Please check order ORD-2048.")
    .call()
    .chatResponse();

if (response == null || response.getResults().isEmpty()) {
    throw new IllegalStateException("Model returned no generations.");
}

for (Generation generation : response.getResults()) {
    ChatGenerationMetadata metadata = generation.getMetadata();
    AssistantMessage output = generation.getOutput();

    if (metadata != null) {
        FinishReasonCategory category = metadata.getFinishReasonCategory();
        String rawReason = metadata.getFinishReason();
        // Record category and rawReason in sanitized telemetry.
    }

    if (output == null) {
        // Record generation with no assistant output.
        continue;
    }

    String text = output.getText();
    List<AssistantMessage.ToolCall> toolCalls = output.getToolCalls();
    List<Media> media = output.getMedia();
    List<ReasoningPart> reasoning = output.getReasoning();

    // Classify the output before deciding how to handle it.
}
~~~

This is an illustrative skeleton; production logic should split into explicit branches for refusal, tool call, media, and text. If the application only needs one generation, you can call `getResult()` after verifying the result list is non-empty. If the provider returns multiple candidates, define a candidate-selection policy rather than silently ignoring remaining generations.

## 4. Using FinishReasonCategory to Understand Why the Model Stopped

Spring AI 2.1 normalizes finish reasons into `FinishReasonCategory` while preserving the provider-specific raw finish reason:

| Category | Meaning | Handling Direction |
| --- | --- | --- |
| `COMPLETED` | Model finished its answer | Inspect parts and use the result |
| `TRUNCATED` | Output cut off by length or token limit | Consider raising the limit or requesting controlled continuation |
| `TOOL_CALL` | Model requests a tool call | Validate and process tool calls |
| `FILTERED` | Safety filter blocked or model refused | Handle as a refusal/filter event |
| `OTHER` | Provider-specific reason or unclassified by Spring AI | Check raw finish reason and metadata |
| `UNSPECIFIED` | Provider did not supply a reason | Rely further on parts and response state |

Read category and raw reason from generation metadata:

~~~java
ChatGenerationMetadata metadata = generation.getMetadata();

if (metadata != null) {
    FinishReasonCategory category = metadata.getFinishReasonCategory();
    String providerReason = metadata.getFinishReason();

    if (category == FinishReasonCategory.FILTERED) {
        // Handle refusal or safety filter.
    }
    else if (category == FinishReasonCategory.TRUNCATED) {
        // Mark result as incomplete.
    }
    else if (category == FinishReasonCategory.TOOL_CALL) {
        // Route to tool processing flow.
    }
}
~~~

Raw finish reason names may be `stop`, `end_turn`, `content_filter`, `refusal`, `SAFETY`, `length`, or a provider-specific value. Avoid writing logic tied to a single raw reason string if the application supports multiple integrations. Use the category for general classification, and retain the raw reason for diagnostics.

`ChatResponse.hasFinishReasonCategory(...)` lets you check whether any generation in the response ended in the specified category. When a response has multiple generations, inspect each generation's metadata when deciding which candidate to use.

## 5. Handling Model Refusals

A refusal can be represented in several ways:

- The model returns a refusal statement as text.
- The provider flags a refusal via separate metadata.
- A safety filter blocks the content and returns an empty or truncated response.
- An application guardrail advisor generates a refusal before or after the model call.

Do not merely search for phrases such as "I cannot assist" in text. A refusal may contain no text or carry a dedicated marker. Conversely, an answer containing the word "cannot" is not necessarily a refusal.

### 5.1. Detecting Refusals via Finish Category

For responses with `FinishReasonCategory.FILTERED`, the application should route to a refusal/filter branch. You can log the raw finish reason, provider/model, request ID, and correlation ID for observability.

~~~java
if (metadata != null
        && metadata.getFinishReasonCategory() == FinishReasonCategory.FILTERED) {
    String reason = metadata.getFinishReason();
    String refusalText = output.getText();

    // Return a message aligned with product policy.
    // Do not parse a refusal as requested business data.
}
~~~

OpenAI Chat Completions can indicate a refusal in a separate field even when the raw finish reason is `stop`; Spring AI classifies that generation as `FILTERED`. Metadata location depends on the integration: `OpenAiChatModel` and `OpenAiResponsesChatModel` do not necessarily store refusals in the exact same object. Use the accessors/categories and documentation for your exact model API, and do not assume all providers use the same metadata keys.

### 5.2. Refusals from Guardrail Advisors

A guardrail can reject a request before the result is used as the model's answer. In Spring AI 2.1, guardrail-triggered refusals can be marked with `GuardrailRefusal`; `GuardrailRefusal.isRefusal(chatResponse)` helps distinguish a refusal response from a normal answer.

When using `ChatClient.entity(...)`, a refusal or filtered response that cannot be converted into the DTO raises `ContentFilteredException`. A guardrail refusal may appear as `GuardrailRefusalException`, a subclass of `ContentFilteredException`.

~~~java
try {
    SupportDecision decision = chatClient.prompt()
        .user("Evaluate this support request.")
        .call()
        .entity(SupportDecision.class);
}
catch (ContentFilteredException ex) {
    String finishReason = ex.getFinishReason();
    String returnedText = ex.getText();

    // Transition to rejected or filtered state.
    // Do not treat this as a normal deserialization error.
}
~~~

`entity(...)` throws `ContentFilteredException` when the generation falls in category `FILTERED` and text is empty or unconvertible. If a filtered response still converts successfully, the entity may be returned normally.

If you need both the response and the entity without throwing an exception on filtered results, use `responseEntity(...)`; in that case the entity is `null` and the application inspects the finish reason from the response. `content()`, `chatResponse()`, and streaming return the response according to the data sent by the provider.

### 5.3. Do Not Retry Refusals Like Network Errors

Refusals are usually content or policy decisions, not transient failures. Retrying the exact same prompt repeatedly incurs extra cost without resolving the root cause. Retry only when the application has corrected valid inputs, selected an alternate flow, or policy allows it. Never automatically mutate prompts to evade safety filters.

## 6. Recognizing Tool Calls When Text Is Empty

A response containing only `ToolCallPart` is a valid step in a tool-calling workflow. The model is asking the application to perform an action, such as looking up an order or fetching inventory data.

Example of inspecting tool calls:

~~~java
AssistantMessage output = generation.getOutput();

if (!output.getToolCalls().isEmpty()) {
    for (AssistantMessage.ToolCall toolCall : output.getToolCalls()) {
        String toolName = toolCall.name();
        String arguments = toolCall.arguments();

        // Verify the tool is on the allowlist.
        // Parse and validate arguments.
        // Check user permissions before execution.
    }
}
~~~

A tool call is a request created by the assistant—not a tool result and not the final answer. After executing the tool, the application must send the result back with the proper tool-result role so the model can generate the next response.

In Spring AI 2.1, calling `ChatModel` directly does not automatically run the tool loop; the caller is responsible for handling tool calls and sending the next turn. `ChatClient` can use `ToolCallingAdvisor` to orchestrate the tool-calling loop. Either way, the server must validate identity, permissions, tool names, arguments, and side effects. Never execute a partial tool call while it is still streaming.

## 7. Handling Non-Text Results

### 7.1. MediaPart: Images, Audio, Video, and Documents

Some models can return media instead of text, or interleave media with text. Spring AI represents this content with `MediaPart`, wrapping a `Media` object. Applications can read media via `AssistantMessage.getMedia()` or iterate through `getParts()` to preserve the exact ordering between text and media.

Example of classifying parts:

~~~java
AssistantMessage output = generation.getOutput();

for (MessagePart part : output.getParts()) {
    if (part instanceof TextPart textPart) {
        String text = textPart.text();
        // Pass text to the text display pipeline.
    }
    else if (part instanceof MediaPart mediaPart) {
        Media media = mediaPart.media();
        // Handle according to MIME type and media kind.
    }
    else if (part instanceof ToolCallPart toolCallPart) {
        // Pass tool call to the validated orchestrator.
    }
    else if (part instanceof ReasoningPart reasoningPart) {
        // Only process permitted summary/metadata.
    }
    else if (part instanceof UnknownPart unknownPart) {
        // Retain data per provider policy; do not display directly.
    }
}
~~~

Media must be handled according to MIME type and product policy:

- Images can be saved or routed to an image rendering component.
- Audio may need to be played back or sent to an audio processing pipeline.
- Video or documents may need storage, extraction, or routing to an appropriate viewer.
- Large files require size limits, actual MIME verification, and retention controls.

Do not assume every provider returns the same media format or data-access pattern. Check whether the model supports that modality, payload limits, and how the integration represents content. When writing media to files or uploading to storage, generate filenames server-side and never trust filenames or URLs returned by the model.

### 7.2. ReasoningPart

Some models return reasoning or reasoning summaries separately from the answer. Spring AI 2.1 represents this with `ReasoningPart`, which may contain text, summary, a redacted flag, and provider-specific payload.

Reasoning is not by default a user-facing answer. Do not push internal reasoning content to the UI, logs, or analytics systems indiscriminately. If the provider supplies a permitted summary, apply dedicated display and retention policies. A redacted `ReasoningPart` may have no text yet still carry a payload required to replay conversation turns with that same provider.

### 7.3. UnknownPart

`UnknownPart` holds a data block for which Spring AI does not yet have a standard part type. For example, a provider might return server-side tool results, executable code, citation blocks, or a new content type.

Applications should:

1. Recognize that the response contains unstandardized data.
2. Not force the block into user-facing text.
3. Not execute raw JSON or code content.
4. Store or replay it only when required by the integration and business logic.
5. Keep provider-specific payloads within boundaries rather than forwarding them to another provider as if they were portable data.

`UnknownPart` prevents losing provider-returned data, but does not mean the application understands or can safely use that data.

## 8. Handling Streaming When Chunks Have No Text

During streaming, chunks can sequentially carry text, reasoning, media, or tool calls. A chunk without text is not necessarily an error. Specifically in Spring AI 2.1, chunks may contain partial `ReasoningPart` or `ToolCallPart` items; `getText()` on a chunk may be an empty string even while the stream is progressing normally.

When processing streams:

- Classify parts instead of assuming every chunk is text.
- Do not display reasoning or raw provider payloads to users.
- Do not execute a tool call upon receiving only partial name or argument deltas.
- Monitor mid-stream errors, subscription cancellations, and completion signals.
- Aggregate necessary parts before persisting a complete message.

Spring AI provides `MessageAggregator` to assemble partial parts into a complete message. With `ChatClient`, `.stream().content()` emits only text fragments; chunks containing only reasoning or tool calls produce no text chunks. If the application needs to handle media, tool calls, or metadata, use the `ChatResponse` stream and inspect parts.

Do not use chunk count or text chunk length to conclude the model finished. Final status must rely on the stream's completion signal and corresponding metadata. A refusal may be spread across multiple chunks by a provider, so the category on a single chunk does not always represent the entire turn.

## 9. Building Application-Layer Result Statuses

An application typically needs statuses more stable than provider-specific finish reason strings. You can map responses to business statuses:

| Application Status | Suggested Condition | Action |
| --- | --- | --- |
| `ANSWERED` | Valid text present and generation completed | Validate and display/store |
| `TOOL_REQUESTED` | Complete tool call present or category `TOOL_CALL` | Forward to tool dispatcher |
| `MEDIA_RETURNED` | Supported media part present | Route to media handler |
| `REFUSED` | Category `FILTERED` or identified guardrail refusal | Return policy message |
| `TRUNCATED` | Category `TRUNCATED` | Mark incomplete or continue per policy |
| `NON_TEXT_RESULT` | Reasoning/unknown/other parts present without displayable text | Route to corresponding handler or store under controls |
| `EMPTY_UNCLASSIFIED` | No text, useful parts, or explanatory category | Log anomaly and inspect provider |
| `FAILED` | Call threw an exception due to network, timeout, config, or provider | Handle technical error |

You do not have to use these exact enum names; this illustrates decoupling business status from provider details. One response may contain multiple part types—such as text alongside tool calls, or text alongside media. In that case, status handling should support combinations rather than forcing every response into a single branch.

## 10. Example of a Simple Response Classifier

You can start with a classifier function to avoid scattering empty-text checks across multiple services. Because a message can contain text alongside media or tool calls, the example below returns multiple flags instead of forcing the response into a single category:

~~~java
enum ModelOutputKind {
    TEXT,
    TOOL_CALL,
    MEDIA,
    FILTERED,
    TRUNCATED,
    OTHER_NON_TEXT,
    EMPTY
}

EnumSet<ModelOutputKind> classify(Generation generation) {
    EnumSet<ModelOutputKind> kinds = EnumSet.noneOf(ModelOutputKind.class);
    ChatGenerationMetadata metadata = generation.getMetadata();
    AssistantMessage output = generation.getOutput();

    if (metadata != null) {
        FinishReasonCategory category = metadata.getFinishReasonCategory();
        if (category == FinishReasonCategory.FILTERED) {
            kinds.add(ModelOutputKind.FILTERED);
        }
        if (category == FinishReasonCategory.TRUNCATED) {
            kinds.add(ModelOutputKind.TRUNCATED);
        }
        if (category == FinishReasonCategory.TOOL_CALL) {
            kinds.add(ModelOutputKind.TOOL_CALL);
        }
    }

    if (output == null) {
        if (kinds.isEmpty()) {
            kinds.add(ModelOutputKind.EMPTY);
        }
        return kinds;
    }

    if (output.getText() != null && !output.getText().isBlank()) {
        kinds.add(ModelOutputKind.TEXT);
    }
    if (!output.getToolCalls().isEmpty()) {
        kinds.add(ModelOutputKind.TOOL_CALL);
    }
    if (!output.getMedia().isEmpty()) {
        kinds.add(ModelOutputKind.MEDIA);
    }
    if (!output.getReasoning().isEmpty()
            || output.getParts().stream().anyMatch(part ->
                part instanceof UnknownPart || part instanceof ToolResultPart)) {
        kinds.add(ModelOutputKind.OTHER_NON_TEXT);
    }
    if (kinds.isEmpty()) {
        kinds.add(ModelOutputKind.EMPTY);
    }
    return kinds;
}
~~~

This is only a starter classifier. The example requires importing `EnumSet`; production applications can extend it with domain-specific labels and precedence rules. Also distinguish a response with no generations from a generation with an empty output. Do not use this example enum as a replacement for the original finish reason and metadata.

## 11. Testing Edge Cases

Unit tests do not need to call a real model to test classification logic. You can construct mock `Generation` and `ChatResponse` objects for representative scenarios:

- Generation with normal text and finish category `COMPLETED`.
- Generation with no text but containing tool calls.
- Generation with no text but containing media parts.
- Generation with reasoning or unknown parts and no text.
- Generation with empty text and category `FILTERED`.
- Generation with truncated text and category `TRUNCATED`.
- Response with no generations.
- Response with multiple generations having different categories.
- Streaming with chunks containing only reasoning, tool-call deltas, or media.

For `ChatClient.entity(...)`, also test when a response is filtered and the converter cannot map text to the DTO. Verify that the application catches `ContentFilteredException` rather than treating it as a normal JSON error. If using `responseEntity(...)`, verify the entity is null while response metadata remains readable.

Evaluation tests with real providers should use representative prompts to check refusals, empty outputs, and media according to model capabilities. Do not assert that a prompt always returns identical text; instead verify category, part types, schema, status, and application behavior.

## 12. Observability and Safe Logging

When investigating empty or non-text responses, record essential operational data:

- Provider, model ID, and configuration version.
- Request/correlation ID if provided by the provider.
- Raw finish reason and finish category.
- Generation count and message part types.
- Token usage, latency, and completion status.
- Exception category if the call failed.

Avoid writing full prompts, refusal responses, media payloads, reasoning, or `UnknownPart` blocks to default logs. Such content can include personal data, secrets, or payloads that must be replayed intact. If storage is required for investigation, restrict access, redact sensitive data, and enforce retention limits.

## 13. Common Pitfalls

| Incorrect Handling | Why It Is Wrong | Recommended Approach |
| --- | --- | --- |
| Empty text means the model failed | Could be a tool call, media, or reasoning | Inspect message parts and finish category |
| Every `stop` finish reason means complete | Some providers use `stop` for refusals or tool calls | Use the category classified by the integration |
| Parsing a refusal into a DTO | A refusal is not the requested entity | Check `FILTERED` before conversion |
| Retrying every empty response | Refusals and tool calls are not transient errors | Classify the response before retrying |
| Reading only `getText()` | Ignores media, tool calls, reasoning, and unknown blocks | Iterate over `getParts()` when full handling is needed |
| Displaying every part to users | Reasoning and raw provider blocks are not UI content | Select which part types are permitted for display |
| Executing a tool call as soon as a chunk arrives | Chunks may be incomplete deltas | Wait for a complete tool call, validate, and check permissions |
| Treating UnknownPart as business JSON | It is an unrecognized provider-specific payload | Preserve or ignore according to policy |

## 14. Recommended Response-Processing Workflow

When receiving a result from `ChatModel` or `ChatClient`, proceed in order:

1. Distinguish technical exceptions from responses returned by the provider.
2. Check whether `ChatResponse` contains any generations.
3. For each generation, read `FinishReasonCategory` and the raw finish reason.
4. Inspect `AssistantMessage` and iterate over its `MessagePart` elements.
5. Handle `FILTERED`, tool calls, media, and truncated outputs before treating text as a complete answer.
6. Validate text or DTOs against business rules.
7. Record required metadata and logs with sensitive data removed.
8. Return a clear status to the UI layer or workflow.

With this approach, empty content is no longer an ambiguous failure. The application can distinguish refusals, tool requests, media outputs, incomplete results, and abnormal responses, handling each case according to Spring AI and provider semantics.

## 15. References

- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `ChatResponse`, `Generation`, message parts, and `AssistantMessage` accessors.
- [Spring AI Reference — ChatClient Responses and Streaming](https://docs.spring.io/spring-ai/reference/api/chatclient.html): finish reason categories, handling filtered responses, `ContentFilteredException`, `entity()`, and `responseEntity()`.
- [Spring AI Reference — Guardrails](https://docs.spring.io/spring-ai/reference/resilience/guardrails.html): guardrail refusals, `GuardrailRefusal`, and `GuardrailRefusalException`.
- [Spring AI Reference — OpenAI Responses API](https://docs.spring.io/spring-ai/reference/api/chat/openai-responses-chat.html): refusals, reasoning, media, and unknown output items.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): message parts and streaming changes in Spring AI 2.1.

Details regarding `MessagePart`, finish categories, and `ContentFilteredException` handling in this lesson are based on Spring AI 2.1.0. For the 1.x line or other versions, check the Javadoc and upgrade notes because message structure, metadata, and response classification may differ.
