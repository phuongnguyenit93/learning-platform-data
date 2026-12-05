# Attaching ChatOptions to a Prompt

`Prompt` describes the input the application sends to the model, whereas `ChatOptions` describes how the model should process that input. In Spring AI, you can attach `ChatOptions` directly to a `Prompt` so each call carries the model selection and generation parameters appropriate for the task.

Separating messages from options helps the application clearly manage two parts: conversational content and inference configuration. The same question can be sent with different configurations for classification, summarization, or creative generation tasks. Specific supported options depend on the provider, model, and API version.

## 1. What Role Does ChatOptions Play?

`ChatOptions` is Spring AI's abstraction for parameters controlling a single chat call. Depending on the provider, options may include:

| Option | Meaning | Typical Effect |
| --- | --- | --- |
| `model` | Selected model or target deployment | Determines which model receives the request |
| `temperature` | Adjusts distribution concentration during sampling | Lower usually gives less variety; higher usually produces more variation |
| `topP` | Restricts token set by cumulative probability | Adjusts the scope of tokens considered during sampling |
| `topK` | Limits the number of highest-scoring candidate tokens | Available only on certain models/providers |
| `maxTokens` or corresponding output token limit | Limits generation length | Controls output length and cost |
| `stopSequences` | Sequences that can halt the generation process | Useful when limiting format or output sections |
| Penalty | Adjusts repetition or token usage tendencies | Can affect repetitiveness and phrasing |

Property names and support levels are not uniform across providers. Some parameters may be ignored, clamped, or rejected if unsupported by the model. Therefore, `ChatOptions` provides a common contract, while each provider implementation decides how to map values to its actual API.

`ChatOptions` is not a message and does not replace `SystemMessage` or `UserMessage`. Messages specify the content to process; options control how the model performs generation.

## 2. Creating Options for a Provider

You can use specialized options types provided by a provider. For example, with OpenAI, `OpenAiChatOptions` implements the `ChatOptions` contract and provides a builder to configure parameters supported by the OpenAI integration:

```java
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.openai.OpenAiChatOptions;

ChatOptions options = OpenAiChatOptions.builder()
        .model("gpt-4o-mini")
        .temperature(0.2)
        .topP(0.9)
        .maxTokens(400)
        .build();
```

This example selects a model, sets a low temperature, and caps the output. Model IDs and parameters must be checked against your starter version, API, and active model. If the API/provider version uses a different token limit property name, use the corresponding property supported by that version's documentation.

Declaring the variable with type `ChatOptions` keeps model-calling code dependent on the common abstraction. The builder remains OpenAI-specific, so options creation is still tied to the provider. For other providers, use the corresponding options type from that integration.

## 3. Attaching ChatOptions Directly to a Prompt

`Prompt` can accept a message list together with a `ChatOptions` object. When calling `ChatModel`, the options travel with the prompt to the provider implementation:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.stereotype.Service;

@Service
class ProductClassificationService {

    private final ChatModel chatModel;

    ProductClassificationService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    String classify(String productDescription) {
        ChatOptions options = OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.1)
                .maxTokens(80)
                .build();

        Prompt prompt = new Prompt(
                List.of(
                        new SystemMessage("Classify the product into one label from: BOOK, DEVICE, OTHER. Return only the label."),
                        new UserMessage(productDescription)
                ),
                options
        );

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Here, message content and generation configuration are created together. `ChatModel` receives a single `Prompt` containing both the message list and options. The service can create different options for different tasks without altering message content.

A low temperature fits the goal of reducing variance in classification, but it does not guarantee the label is always right. The application must still verify that the result belongs to the allowed label set and handle cases where the model returns unexpected content.

## 4. Attaching Options When Using ChatClient

If the application uses `ChatClient`, you can pass per-request options via `.options(...)`. This is convenient when you do not need to instantiate `Prompt` manually:

```java
String summary = chatClient.prompt()
        .options(OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.4)
                .maxTokens(300)
                .build())
        .system("Summarize concisely while preserving key facts.")
        .user(documentText)
        .call()
        .content();
```

The options are attached to this specific call. Other calls on the same `ChatClient` can use different options. This is useful when an application has multiple use cases that share the same connection/provider configuration.

Avoid creating a shared mutable options object and mutating its state per request. Create options for each configuration needed and keep configuration creation in a centralized, controllable place.

## 5. Combining Default Options and Per-Request Options

Applications typically have a default configuration at the provider level, for example in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.5
          max-tokens: 600
```

This is the default configuration supplied by auto-configuration to the OpenAI model. A specific request can attach its own options in `Prompt` or via `ChatClient` to adjust behavior for that task.

From a design standpoint, distinguish between:

- **Default configuration:** applies to requests that do not specify other values; suited for the application's default model, limits, and shared parameters.
- **Per-request options:** attached to a specific prompt or call; suited when a task requires a different model or parameters.

Typically, values specified on the request can override corresponding default values. Unspecified fields may continue using the default configuration or provider defaults. Exact merging rules depend on the implementation and version; verify with your active starter, especially when you need to know the exact model or effective output limit.

Do not assume every field merges identically. Some APIs treat passed options as a complete configuration; other providers merge non-null fields with defaults. Test actual requests in a staging environment and avoid relying on critical implicit values.

## 6. Choosing Options Based on Task Goals

A suitable configuration depends on the type of work. The table below is a starting point for experimentation, not optimal values for every model:

| Task | Configuration Direction | What to Evaluate |
| --- | --- | --- |
| Fixed-label classification | Low temperature, short output limit, explicit label instruction | Label accuracy, out-of-set labels, and uncertain cases |
| Data extraction | Low temperature, clear schema, sufficient token limit for structure | Parseability, missing fields, types, and value ranges |
| Summarization | Output limit matched to desired length; moderate temperature | Coverage, omitted facts, and hallucination rate |
| Creative writing | May increase temperature and allow longer output | Diversity, appropriateness, and cost |
| Document Q&A | Stable configuration, appropriate output and context limits | Groundedness to sources, citations, and answers when facts are missing |

Do not adjust multiple parameters simultaneously without an experimental design. Changing one factor at a time on a fixed dataset helps identify the impact of temperature, top-p, or token limits. If a provider recommends not setting temperature and top-p together, follow the provider's guidance.

## 7. Validating Limits and Options Validity

Before sending a request, the application should validate configuration values:

- Is the model ID valid and does the account have permission to use it?
- Are temperature, top-p, top-k, and penalties within ranges accepted by the API?
- Does the output token limit fit the model's limits and context window?
- Could stop sequences cut off results prematurely or break the desired format?
- Are the options compatible with model capabilities such as structured output, tool calling, or streaming?

The output token limit must be calculated alongside input tokens and the context window. If the prompt is too long, increasing the output limit will not fix a context overflow error. If the output limit is too low, JSON or answers may be cut off mid-way.

When options come from configuration or user API requests, do not pass arbitrary values straight down to the provider. Use a model allowlist, parameter range limits, and authorization rules to prevent users from switching models or driving up unexpected costs.

## 8. Observing Options Used in Each Request

When quality or cost shifts, you need to know which options were actually applied. You can record non-sensitive metadata such as:

- Selected provider and model ID or deployment.
- Parameters specified by the application at the request level.
- Default configuration version and prompt template version.
- Correlation ID, timestamp, status, token usage, and finish reason if provided by the provider.
- Schema or business criteria validation results.

Do not write API keys, auth tokens, or full prompts containing sensitive data into standard logs. If a provider does not echo back an applied parameter, persist the request configuration at the application layer for investigation. Distinguish values requested by the application from values actually confirmed by the provider.

## 9. Testing When Using ChatOptions

Unit tests can verify that the application constructs the right options for each use case by mocking `ChatModel` and inspecting the passed `Prompt`. This confirms the model, temperature, and token limits are set as intended without calling a real API.

For integration tests, verify that the provider accepts the configuration, the request succeeds, and the response can be processed. Do not rely on a single response to conclude that a temperature or top-p setting yields the desired quality. For non-deterministic tasks, run across a sample dataset multiple times and evaluate by schema, valid labels, factual groundedness, or a rubric.

Scenarios to test include:

1. Requests without specified options use the default configuration.
2. Requests with custom options select the configured model and parameters.
3. Invalid model IDs or out-of-range parameters are handled explicitly.
4. Truncated results caused by low output limits are detected.
5. Results are still validated even when low temperature or structured output is requested.

## 10. Self-Check

1. What does `ChatOptions` describe, and how does it differ from messages inside a `Prompt`?
2. Why can `OpenAiChatOptions` be assigned to a variable of type `ChatOptions`?
3. What effect does passing options to the `Prompt` constructor have when calling `ChatModel`?
4. When using `ChatClient`, how do you apply options to just a single request?
5. How do default configuration and per-request options work together? Why should you check the provider's merge rules?
6. Why do low temperature and token limits not guarantee correct or complete results?
7. What information should be recorded to investigate the model and options used for a request?

Attaching `ChatOptions` to a `Prompt` ensures each model call carries configuration tailored to the task. Choose options based on your goal, verify provider capabilities and limits, distinguish defaults from per-request configurations, and validate results after the model responds.
