# Reading Text, Metadata, and Content of AssistantMessage

After calling a model with Spring AI, the assistant-generated text usually resides in the `AssistantMessage` of a `Generation` inside `ChatResponse`. The application can read the content with `getText()`, inspect metadata attached to the message, and check tool calls if the model requests tool execution. Reading each layer properly prevents the application from confusing the reply text with generation metadata or overall call metadata.

In `SPRING_AI_CORE`, `ChatModel` and `ChatClient` provide ways to invoke models at different abstraction levels. This lesson focuses on the low-level response structure, where `AssistantMessage` represents the assistant's output. The examples use common Spring AI 1.x APIs; some metadata types and provider details may vary across versions.

## 1. Where Does AssistantMessage Live in the Response?

A `ChatModel` call typically returns a `ChatResponse`. Inside the response are one or more `Generation` objects; each generation contains the assistant's output message and metadata specific to that generation candidate.

```mermaid
flowchart TD
    P[Prompt] --> M[ChatModel.call]
    M --> R[ChatResponse]
    R --> G[Generation]
    G --> A[AssistantMessage]
    A --> T[Text: getText]
    A --> MM[Message metadata]
    A --> TC[Tool calls if present]
    G --> GM[Generation metadata]
    R --> RM[ChatResponse metadata]
```

The classes have distinct responsibilities:

| Component | Main Content | Example Information |
|---|---|---|
| `ChatResponse` | Overall response of the model call | Generation list, shared metadata |
| `Generation` | A specific generation candidate | Output message and finish reason if returned by the provider |
| `AssistantMessage` | Message created by the assistant | Text, message metadata, tool calls |
| `ToolCall` | A tool invocation request inside an assistant message | ID, tool name, and arguments |

In the typical case, the application gets the first generation via `response.getResult()` and reads `generation.getOutput()` to obtain the `AssistantMessage`. If multiple candidates are needed, iterate over `response.getResults()` instead of assuming there is always only one generation.

## 2. Reading Text with getText()

`AssistantMessage` implements `Message` and provides text content via `getText()`. Example:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class AssistantTextService {

    private final ChatModel chatModel;

    public AssistantTextService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String ask(String question) {
        ChatResponse response = chatModel.call(new Prompt(question));

        if (response == null || response.getResults().isEmpty()) {
            throw new IllegalStateException("Model returned no generation");
        }

        Generation generation = response.getResult();
        AssistantMessage assistantMessage = generation.getOutput();

        if (assistantMessage == null) {
            throw new IllegalStateException("Generation has no assistant message");
        }

        String text = assistantMessage.getText();
        if (text == null || text.isBlank()) {
            throw new IllegalStateException("Assistant message has no text content");
        }

        return text;
    }
}
```

The data-reading flow is `ChatResponse` → `Generation` → `AssistantMessage` → `getText()`. Validating the response and generation before accessing them helps avoid null errors or empty-list errors. In a real application, convert missing-content cases into business errors or results with clear statuses.

Do not assume every assistant message contains user-facing text. When the model requests a tool call, the text content may be empty or contain only secondary explanation; the important information at that point is in the tool call list. For multimodal tasks or specialized formats, inspect the representation and metadata returned by the provider.

## 3. Distinguishing Message Metadata, Generation Metadata, and Response Metadata

Spring AI can attach metadata at multiple levels. Read the exact level you need to observe:

| Level | Where to Access | Purpose |
|---|---|---|
| Message | `assistantMessage.getMetadata()` | Properties attached to the assistant message; may contain provider-specific info |
| Generation | `generation.getMetadata()` | Metadata of a generation candidate, such as finish reason or related info |
| Response | `response.getMetadata()` | Overall metadata of the call, such as model, token usage, or rate limit info if supplied by the provider |

Do not treat these three metadata groups as a single map. A field that exists only at the response level does not necessarily appear in `AssistantMessage`; similarly, a generation's finish reason is not necessarily a message property.

Example of retrieving message metadata:

```java
import java.util.Map;

AssistantMessage assistantMessage = response.getResult().getOutput();
Map<String, Object> messageMetadata = assistantMessage.getMetadata();

Object providerValue = messageMetadata.get("provider_specific_field");
```

`messageMetadata` is a data map whose keys and value types may depend on the provider. Do not cast arbitrarily without checking the actual runtime type; also do not assume a provider-specific key always exists when switching models or adapters.

For generation and response metadata, the specific API may provide typed accessors such as finish reason, usage, model, or rate limit. Read according to the metadata types of your Spring AI version and handle missing values. Do not rely on metadata for display unless you have verified it carries the same meaning across providers.

## 4. Reading Tool Calls from AssistantMessage

An `AssistantMessage` can carry tool calls when the model asks the application to execute a tool. A tool call is not the final result and is not necessarily text the user needs to see.

In Spring AI 1.x, `AssistantMessage` provides a list of `ToolCall` objects. Each element typically has the following fields:

- `id`: identifier of the tool call.
- `type`: tool request type according to the protocol/provider.
- `name`: name of the tool requested by the model.
- `arguments`: arguments generated by the model, usually as a JSON string.

Example of reading the tool call list:

```java
import org.springframework.ai.chat.messages.AssistantMessage;

AssistantMessage assistantMessage = response.getResult().getOutput();

for (AssistantMessage.ToolCall toolCall : assistantMessage.getToolCalls()) {
    String callId = toolCall.id();
    String toolName = toolCall.name();
    String argumentsJson = toolCall.arguments();

    // Record sanitized metadata or pass to the orchestrator.
}
```

Accessor names and `ToolCall` structure may differ across major versions. Use the exact API of the Spring AI version declared in your project.

Never execute model-generated tool names or arguments directly without validation. The backend must map the tool name against an allowlist of callbacks, parse and validate arguments, authenticate user identity, enforce resource permissions, and restrict returned data. Tool calling is orchestrated separately; `getText()` does not execute tools automatically.

## 5. Reading Multiple Generations

A response can contain multiple generations depending on configuration and provider. Each generation is a separate output candidate, not sequential parts of the same text.

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.Generation;

for (Generation generation : response.getResults()) {
    AssistantMessage message = generation.getOutput();
    if (message == null) {
        continue;
    }

    String candidate = message.getText();
    if (candidate != null && !candidate.isBlank()) {
        // Evaluate or store this candidate according to application policy.
    }
}
```

If the use case only needs one answer, specify clearly which generation is selected. In the common case, `getResult()` returns the first generation. If you want to select by a custom evaluation score, you need clear criteria and supporting data; do not pick a candidate just because it is longer or sounds more confident.

## 6. Checking Empty Content and Finish Reasons

Empty text does not necessarily mean the provider failed. Some situations include:

- The assistant message contains only a tool call and no text part.
- The provider returned content in another representation or a multimodal part.
- The model stopped early, hit a token limit, or returned an incomplete response.
- The adapter could not map the content the application expected.

To distinguish these cases, check tool calls, generation metadata, and response metadata instead of looking only at `getText()`. When provided by the provider, the finish reason can indicate whether the generation completed normally, hit a token limit, or stopped for another condition. Finish reason names and values are not guaranteed to be uniform across providers.

A simple handling strategy:

1. Check whether `ChatResponse` has any generations.
2. Check whether the output message exists.
3. If the text has content, process it according to the text contract.
4. If the text is empty but tool calls exist, route to the tool orchestration flow.
5. If there is neither text nor tool calls, inspect metadata and map to an appropriate error/empty-result state.

Do not fabricate a placeholder answer when the model returns no content. If the product requires a fallback, use a clear, application-controlled message.

## 7. Handling Non-Text Content

`getText()` is only for reading the text portion of a message. For models or providers supporting audio, images, or multimodal content, the output representation may contain separate data or metadata. Do not assume every output is a plain text string.

When integrating a multimodal capability:

- Check the Spring AI and provider APIs for that output content type.
- Determine whether content is returned as message text, media, payload, or separate metadata.
- Preserve MIME type and format information if data needs to be forwarded.
- Check size, access permissions, and storage handling before persisting media to the system.
- Do not write binary payloads, audio content, or sensitive data into standard logs.

Specific capabilities and APIs depend on the model/provider. If the adapter only returns text in your current configuration, the application cannot infer that the model generated a media object from text content alone.

## 8. Building Business Result Objects from AssistantMessage

Controllers should not depend directly on Spring AI's entire internal structure. You can map the required fields into an application-specific DTO:

```java
public record AssistantReply(
    String text,
    boolean hasToolCalls,
    int toolCallCount
) {
}
```

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.stereotype.Component;

@Component
public class AssistantReplyMapper {

    public AssistantReply toReply(ChatResponse response) {
        if (response == null || response.getResults().isEmpty()) {
            throw new IllegalArgumentException("ChatResponse has no generation");
        }

        AssistantMessage message = response.getResult().getOutput();
        if (message == null) {
            throw new IllegalArgumentException("Generation has no output message");
        }

        String text = message.getText();
        int toolCallCount = message.getToolCalls().size();

        return new AssistantReply(
            text == null ? "" : text,
            toolCallCount > 0,
            toolCallCount
        );
    }
}
```

The DTO should only include fields the product API actually needs. Do not expose internal message metadata, raw tool arguments, or provider details to external clients without a business reason and security controls.

## 9. Observability and Safe Logging

Metadata helps track model behavior, but message content may contain user data. Separate technical telemetry from content logs:

| Appropriate to Log When Suitable | Must Restrict or Mask |
|---|---|
| Provider and model ID | Full prompts and answers |
| Call duration and status | Personal data, order details |
| Token usage if available | Raw tool arguments and tool results |
| Finish reason if available | API keys, tokens, and auth headers |
| Correlation ID and tool call count | Audio/image payloads or binary data |

If content must be stored for investigation, define the purpose, access permissions, retention period, and redaction mechanism. Do not dump uninspected message metadata into logs, as some providers attach custom data unsuitable for exposure.

## 10. Testing AssistantMessage Reading

Test the independent cases your application can handle deterministically:

1. Response with one generation and valid assistant text.
2. Response with no generations.
3. Generation with no output message.
4. Empty assistant text with a tool call present.
5. Assistant text and tool call coexisting if supported by the provider.
6. Multiple generations where the application selects the right candidate per policy.
7. Message metadata missing keys or containing unexpected value types.
8. Finish reason or usage not supplied by the provider.

In unit tests, you can construct mock `AssistantMessage` and response objects to test mappers/services without calling a real model. Integration tests with real providers should be kept separate because outputs may be non-deterministic and metadata can vary by model.

Do not write tests that assert free-form generated text matches an exact string. Instead, verify the contract: content is present, formatting is valid, tool calls follow the workflow, and optional metadata does not break the business flow.

## 11. Common Pitfalls

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| `getText()` returns empty | Message contains tool calls or provider returned non-text | Check tool calls and metadata before concluding an error |
| Usage not found in message metadata | Usage belongs to response-level metadata | Read metadata at the correct response level |
| Missing finish reason | Provider omitted it or adapter did not map the field | Treat metadata as optional and avoid hard dependencies on it |
| Multiple generations exist but only one is read | Code uses `getResult()` | Iterate over `getResults()` if the use case needs multiple candidates |
| Tool arguments fail to parse | Model produced malformed JSON or schema was unclear | Parse safely, validate, and return bounded error responses |
| Logs leak sensitive data | Logging full text, metadata, or tool results | Redact and log only essential telemetry |

## 12. Response-Reading Workflow

1. Call `ChatModel` and receive `ChatResponse`.
2. Check the generation list and select a candidate according to policy.
3. Extract `AssistantMessage` from `Generation.getOutput()`.
4. Read `getText()` if the use case requires text content.
5. Check `getToolCalls()` if the model requested a tool invocation.
6. Read message metadata, generation metadata, and response metadata at the appropriate levels.
7. Validate the content and map it into a business DTO.
8. Record telemetry safely without exposing sensitive data.

`AssistantMessage` is the assistant's output message, though it is not always just a piece of text. Reading `getText()`, metadata, and tool calls according to the proper structure helps applications handle both text responses and tool-driven workflows while maintaining observability and data control in Spring AI integrations.
