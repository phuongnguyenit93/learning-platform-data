# Stop Sequences and Answer Termination Conditions

A generation call may end because the model finished answering, encountered an application-configured stop sequence, hit a token limit, requested a tool call, or triggered a provider-enforced stop condition. Each of these cases means something different to the application. If a service only reads the returned text without inspecting the termination reason, it can mistake a truncated answer for a complete result.

Spring AI allows passing call options via `ChatOptions` in `Prompt`. With supporting providers, an application can configure stop sequences and output limits for a task. After receiving a `ChatResponse`, the application should inspect the content along with termination metadata when provided by the provider.

## 1. Ways a Generation Can End

A chat request can terminate in several ways:

| Condition | Meaning | Impact on Application |
|---|---|---|
| Model finishes generation turn | Model decided it completed the content given the context | Result can be processed, though content and business rules still need validation |
| Stop sequence matched | Model emitted a string in the stop list | Generation stops at that position; content after the stop sequence is not generated in this turn |
| Output token limit reached | Provider stopped because the token budget for the response was exhausted | Result may be incomplete, such as a mid-sentence cutoff or unfinished JSON |
| Model requests a tool call | Model ended the message to propose executing a tool | Application must handle the tool call and may send tool results in the next turn |
| Provider refusal or filter applied | Provider/model halted or restricted content per policy | Handle refusal or content-filter state per specific API |
| Application cancellation or timeout | Request was interrupted at application, network, or client layer | Received partial content must not be treated as a complete response |

Finish reason names and metadata detail vary across providers. For example, an API may return values such as `stop`, `length`, `tool_calls`, or a filter-related reason; these do not form a universal standard enum across every integration.

## 2. What Is a Stop Sequence?

A stop sequence is one or more text strings that the provider is instructed to use as a stop condition when the model generates them. When a string in the list is matched, generation can stop at that position. Depending on the API, the stop sequence itself may be omitted from the returned content.

For example, an application asks a model to write an explanation and stop before the heading `### NEXT`:

```text
Briefly explain the concept of dependency injection.
After the explanation, if you need to write a follow-up section, start with the marker ### NEXT.
```

If the application configures `### NEXT` as a stop sequence and the model emits that marker, the provider can terminate generation at the marker. The application receives the portion before the marker for processing.

Stop sequences are useful when you need to:

- End generation at an agreed marker between the prompt and the application.
- Constrain content within a section or a simple format.
- Stop generation before the model transitions to another section in an output template.
- Create an ending boundary for a text format with an explicit convention.

Stop sequences are not a parser, do not validate structure, and do not guarantee that the content before the marker is complete.

## 3. Configuring Stop Sequences for a Call

With providers that support them, you can set a list of stop strings in the request's options. Example using Spring AI's OpenAI integration:

```java
import java.util.List;

import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.openai.OpenAiChatOptions;

ChatOptions options = OpenAiChatOptions.builder()
        .model("gpt-4o-mini")
        .maxTokens(300)
        .stop(List.of("### NEXT", "<END_ANSWER>"))
        .build();
```

Exact builder method names and data types must be verified against the starter version in use. Some providers or versions may use a different property name, not support stop sequences, or cap the count/length of stop strings. The model ID in the example is illustrative only.

Attach the options to `Prompt` and call `ChatModel`:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

Prompt prompt = new Prompt(
        List.of(
                new SystemMessage("Answer in one short paragraph. Do not write anything after the ending marker."),
                new UserMessage("Explain dependency injection in Spring.")
        ),
        options
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

These options travel with this prompt. Another call can use a different stop sequence list without changing the default configuration of a shared bean.

## 4. Distinguishing Stop Sequences from Token Limits

Both stop sequences and token limits can cause generation to stop early, but they operate on two different conditions:

| Attribute | Stop Sequence | Output Token Limit |
|---|---|---|
| Stop condition | Model generates a configured string | Token budget for the response is exhausted |
| Purpose | Stop at a content marker | Limit length, resources, and cost |
| Outcome | Usually stops near the marker boundary | May stop mid-sentence, mid-JSON, or mid-structure |
| Handling | Inspect the marker and the content before it | Inspect finish reason and detect potentially truncated output |

Do not use `maxTokens` as a substitute for a stop sequence. If the limit is too low, the model may not finish its answer. Conversely, a stop sequence does not enforce a maximum token budget if the marker never appears.

## 5. Checking Finish Reason in ChatResponse

When a provider supplies a finish reason, generation metadata in `ChatResponse` can help distinguish a normally completed response from one stopped due to a limit or tool call.

```java
ChatResponse response = chatModel.call(prompt);

String content = response.getResult().getOutput().getText();
String finishReason = response.getResult().getMetadata().getFinishReason();

// Map finishReason according to the values the provider actually returns.
// Only treat the response as complete after checking content and status.
```

Metadata APIs and finish reason values can differ by Spring AI/provider version. Some providers do not return a finish reason or do not clearly distinguish natural completion from a stop sequence. Therefore, treat metadata as a signal supporting the decision, not as sole proof of completeness.

A handling workflow might look like:

1. Check whether the response and generation exist.
2. Extract the content and termination metadata if available.
3. If it ended due to a token limit, flag the result as potentially truncated and decide whether to continue or request regeneration.
4. If the model requested a tool call, transition to the tool validation and execution flow; do not treat a tool call as the final answer for the user.
5. If it ended due to a stop sequence, verify that the content before the marker satisfies the output contract.
6. Pass the result to downstream business steps only after checking schema, facts, and permissions.

## 6. Stop Sequences Can Break Output Structure

Stop sequences match on generated text without understanding document semantics. If you pick a string that is too common, the model may legitimately use that string inside the answer and stop unexpectedly.

For instance, setting a period (`.`) as a stop sequence can stop the answer right after the first sentence. Setting `}` as a stop sequence can cut JSON off at the first closing brace even if the object still has remaining fields. Using a newline can also truncate lists or paragraphs prematurely.

When choosing a marker:

- Use a distinctive string unlikely to appear in normal content.
- Document the marker convention in the prompt so the model knows when to emit it.
- Verify the marker does not conflict with JSON, Markdown, source code, or user data.
- Validate the result after stopping; do not assume content before the marker is well-formed.
- Also test the case where the marker appears naturally in content.

If complete JSON is needed, use structured output or a structured formatting mode supported by the provider/model and validate the JSON/schema. Do not use an arbitrary stop sequence to replace structured output mechanisms.

## 7. Assistant Turn Completion and Tool Calling

In a tool calling flow, the model may end the current message with a tool execution request. This ends one generation turn, though it is not necessarily the final answer for the user.

```mermaid
sequenceDiagram
    participant App as Application
    participant Model as ChatModel/provider
    participant Tool as Tool callback
    App->>Model: Prompt + tool definitions
    Model-->>App: Tool call request
    App->>Tool: Check permissions and execute
    Tool-->>App: Tool result
    App->>Model: Send tool result in next prompt
    Model-->>App: Final answer
```

The application must distinguish between "model wants to call a tool" and "model has finished answering". Only execute registered tools after validating arguments and user permissions on the backend. For side-effecting tools, verify business rules and idempotency before running.

## 8. Behavior in Streaming

When using streaming, the application receives content in chunks. A stop sequence can cause the provider to stop emitting further chunks, yet the application still needs to wait for the stream's completion signal to know whether the request succeeded or errored.

Do not rely solely on "no more new chunks" to conclude that the model finished normally. Handle:

- The publisher/stream completion signal.
- Errors emitted mid-stream.
- Subscription cancellation caused by client disconnect.
- Final termination metadata if supplied by the integration.

If the output is JSON or content requiring whole-payload validation, accumulate the complete response, verify the termination status, and parse/validate before taking action. If the UI renders incrementally, distinguish in-progress content from finalized results.

## 9. Request Cancellation, Timeouts, and Non-Stop-Sequence Errors

Several conditions cause the application to stop receiving content even though the model did not stop at a stop sequence:

- Timeouts at the HTTP client or gateway.
- User closing the connection or application cancelling the subscription.
- Network interruption or provider returning an error.
- Application proactively cancelling due to exceeding a time or token budget.

In these cases, the response may be incomplete. Do not concatenate partial content and persist it as a complete answer without a valid completion signal and validation step. Log the error type, correlation ID, and cancellation state for investigation.

Retries also need careful thought. A retry may generate different content and incur additional cost. Only retry appropriate transient errors, cap retry counts, and never re-run side-effecting tools without ensuring idempotency.

## 10. Default Configuration and Per-Request Configuration

Some starters allow configuring default stop sequences at the provider level via application properties. Illustrative example with the OpenAI integration:

```yaml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          stop:
            - "<END_ANSWER>"
```

Property names and mapping behavior must be verified against the specific starter version. Default configuration is suitable when every request on the client shares the same stopping convention. If individual tasks have different contracts, set options at the `Prompt` level for each request.

Do not mutate a shared options object per request in a multithreaded application. Create separate options per prompt and enforce policy on which markers each task is permitted to use.

## 11. Testing Termination Conditions

Testing should verify both content and termination status. Key cases include:

1. Model finishes normally and content meets requirements.
2. Stop sequence is emitted and content before the marker is valid.
3. Marker appears naturally in the answer and causes early termination.
4. Token limit is hit while JSON or the answer is still incomplete.
5. Model returns a tool call and the application transitions to the proper tool-handling loop.
6. Provider refuses or applies content filtering.
7. Timeouts, network errors, and stream cancellations are not mistaken for normal completion.
8. Provider omits finish reason and the application still handles the response safely.

Unit tests can mock `ChatModel` to produce `ChatResponse` objects with various statuses. Integration tests against a real provider should use a supported model, cap cost, and confirm stop sequence behavior in a controlled environment. Because models are non-deterministic, assert invariants such as no content after the marker, valid JSON parsing, and skipping business actions on truncated responses; avoid comparing entire answers verbatim.

## 12. Self-Check

1. How does a stop sequence differ from an output token limit in its stopping condition?
2. Why can a stop sequence not replace structured output when valid JSON is required?
3. Does the `tool_calls` finish reason mean the model has finished answering the user?
4. Why should `finishReason` be interpreted per provider rather than treated as a universal enum?
5. What situations cause the application to stop receiving content even though the model did not encounter a stop sequence?
6. What should be tested to detect truncated answers?

Stop sequences are a tool for controlling where content ends, while finish reasons help the application understand why generation stopped. Configure markers suited to your format, inspect metadata when available, distinguish tool calls from final answers, and always validate outputs before using them in business logic.
