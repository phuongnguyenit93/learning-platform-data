# Passing Custom Options for a Single Call

A Spring AI application often uses the same `ChatModel` for multiple tasks: classification, summarization, Q&A, or content generation. These tasks may require different models and generation parameters. Instead of changing the bean's shared configuration for every request, the application can attach `ChatOptions` to that call's `Prompt`.

`ChatModel` receives the `Prompt` and executes the call. When `Prompt` carries `ChatOptions`, the provider integration can use those values to configure the corresponding request. This allows a single `ChatModel` bean to serve multiple use cases with per-call settings, within the scope of options supported by the provider and model.

## 1. Where Does ChatOptions Sit in a ChatModel Call?

`Prompt` holds two main groups of information:

- A list of messages, such as `SystemMessage` and `UserMessage`, describing the conversation content.
- `ChatOptions`, describing how the model is instructed to process the prompt.

The processing flow can be visualized as follows:

```mermaid
flowchart TD
    A[Use case determines the task] --> B[Create messages]
    A --> C[Create custom ChatOptions]
    B --> D[Prompt: messages + options]
    C --> D
    D --> E[ChatModel.call]
    E --> F[Provider integration]
    F --> G[Request to model]
    G --> H[ChatResponse]
    H --> I[Validate and process result]
```

`ChatOptions` is not a standalone call and does not replace `Prompt`. It is attached to the prompt so the provider knows which parameters to apply to the current request.

## 2. Creating Custom ChatOptions for a Single Call

Portable options are defined in the `ChatOptions` abstraction. When you need provider-specific configuration, you can use that provider's options implementation. For example, with OpenAI, `OpenAiChatOptions` provides a builder:

```java
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.openai.OpenAiChatOptions;

ChatOptions options = OpenAiChatOptions.builder()
        .model("gpt-4o-mini")
        .temperature(0.2)
        .topP(0.9)
        .build();
```

This example selects a model and sets generation parameters for one request. `gpt-4o-mini` is just an illustrative model ID; replace it with a model supported by your account, endpoint, and current API version. `temperature` and `topP` must also fall within the value range accepted by the model.

Typing the variable as `ChatOptions` lets code consuming the prompt work against the portable abstraction. However, the `OpenAiChatOptions` builder remains tied to OpenAI. When switching to another provider, use the corresponding options class and verify field mapping support.

## 3. Attaching Options to Prompt and Calling ChatModel

The `Prompt` constructor can take a list of messages and options. When passing the prompt to `ChatModel.call(...)`, the custom settings travel with the request:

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
class ClassificationService {

    private final ChatModel chatModel;

    ClassificationService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    String classify(String description) {
        ChatOptions options = OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.1)
                .build();

        Prompt prompt = new Prompt(
                List.of(
                        new SystemMessage("Select exactly one label: BOOK, DEVICE, or OTHER. Return only the label."),
                        new UserMessage(description)
                ),
                options
        );

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

In this example, options are created inside the `classify` method, so they are scoped to the request being processed. `ChatModel` is still injected as a shared bean. The service does not need to alter the model's global configuration to set a specific temperature for the classification task.

The result must still be validated. For a classification task, the application should verify that the returned content belongs to the set `BOOK`, `DEVICE`, `OTHER`; a low temperature does not guarantee the model will always choose a valid label.

## 4. Choosing Options by Task Type

An application can define distinct settings per use case. For example:

```java
enum AiTask {
    CLASSIFICATION,
    SUMMARY,
    CREATIVE_WRITING
}

ChatOptions optionsFor(AiTask task) {
    return switch (task) {
        case CLASSIFICATION -> OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.1)
                .build();
        case SUMMARY -> OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.3)
                .build();
        case CREATIVE_WRITING -> OpenAiChatOptions.builder()
                .model("gpt-4o")
                .temperature(0.8)
                .build();
    };
}
```

This example illustrates organizing policies by task. Model IDs and temperatures are only starting values; evaluate them using representative data, cost targets, and actual capabilities. In complete code, place this method inside a service or factory and import `OpenAiChatOptions`.

Never take an arbitrary model name from a user request and pass it directly into options. Map tasks to an allowed set of models controlled by the application or operational configuration. This prevents users from selecting more expensive models, unapproved models, or models incompatible with data policies.

## 5. Distinguishing Default Configuration from Request-Level Options

Providers can typically be configured with defaults via `application.yml`, for example:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.5
```

This is the shared configuration used by auto-configuration to build the OpenAI `ChatModel`. A specific `Prompt` can carry custom options to tailor the request for a single task.

| Scope | Purpose | Examples |
| --- | --- | --- |
| Provider/model configuration | Set defaults for the bean and application | Default model, endpoint, API key, default temperature |
| `ChatOptions` in `Prompt` | Tune a single call | Selecting an allowlisted model or custom temperature for classification |
| Business rules | Decide which configuration a task is allowed to use | Financial tasks may only use approved models |

Typically, request-level options override the corresponding default values. However, how populated fields and omitted fields are merged depends on the implementation and provider version. Some integrations merge non-null fields with defaults; some APIs handle them differently. Check the documentation for your version and verify requests in a test environment. Do not rely on implicit defaults if they affect cost, model selection, or data policy.

## 6. Do Not Mutate Shared Configuration Across Requests

A single `ChatModel` is typically used concurrently by many requests. If the application mutates the bean's default options before each call, two requests can interfere with each other: a classification request could change the temperature while a summarization request is running.

Create options per prompt and pass them with the corresponding call. Avoid storing a mutable options object in a shared variable and updating it per request. This keeps each task's settings isolated and reduces race-condition bugs in multithreaded environments.

## 7. Passing Options to Streaming Calls

When streaming is needed, the same principle applies: construct a `Prompt` containing messages and options before sending it to the streaming API supported by your Spring AI/provider version:

```java
import reactor.core.publisher.Flux;

Prompt prompt = new Prompt(
        List.of(new UserMessage("Summarize the following document: " + documentText)),
        OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.3)
                .build()
);

Flux<ChatResponse> responses = chatModel.stream(prompt);
```

`stream(prompt)` emits response chunks over time instead of waiting for a complete response. Check the exact return type and consumption pattern against the API of the Spring AI version in use. The application layer must still handle mid-stream errors, subscription cancellation, and completion states. Never perform business actions based on incomplete partial content.

## 8. Selecting and Validating Options

Before sending a request, check:

- The chosen model is in the allowlist and the account has permission to use it.
- The provider/model supports each configured parameter.
- Temperature, top-p, top-k, and penalties fall within the API-accepted range.
- Output limits align with the context window and desired response length.
- The task is permitted to send that data to the chosen provider/model under application policy.
- The settings will not exceed the expected budget or rate limits.

Not all providers support the same set of `ChatOptions`. A field in the portable abstraction may not be mapped by a provider, or may be rejected by the API. If the application relies on a mandatory feature, verify the target model's capabilities rather than relying solely on the code compiling.

## 9. Observing Applied Options

When investigating quality or cost, you need to know what configuration the request asked for and what information the provider actually returned. Record:

- Selected provider and model ID.
- Task type and option-selection policy version.
- Parameters passed by the application in the prompt.
- Correlation ID, latency, status, retry count, and token usage if available.
- Model metadata or finish reason in `ChatResponse` when supplied by the provider.

Distinguish options requested by the application from metadata confirmed by the provider. Not every API echoes back the exact temperature or all parameters used. Never write API keys, access tokens, or prompts containing sensitive data to standard logs.

## 10. Testing Per-Call Options

Unit tests should verify that the service constructs the right options for each use case and attaches them to the `Prompt` passed to `ChatModel`. You can mock `ChatModel` to inspect the received prompt without calling a real API.

Scenarios to test:

1. Classification task produces the specified model and temperature.
2. Summarization task uses its own options without altering settings for other requests.
3. A model ID outside the allowlist is rejected before calling the provider.
4. Out-of-range or provider-unsupported parameters produce an explainable error.
5. Output is still validated even when a low temperature is used.
6. Streaming calls handle mid-stream errors and cancellation signals.

Integration tests against a real provider should run in an environment with controlled credentials, quotas, and budgets. Because model outputs are non-deterministic, evaluate against valid labels, schemas, constraints, or rubrics across multiple runs rather than verbatim matching against a single answer.

## 11. Self-Check

1. How does `Prompt` deliver `ChatOptions` to `ChatModel`?
2. Why should you create separate options for each call instead of mutating a shared bean's configuration?
3. How do default provider configuration and request-level options differ in scope?
4. Why do option-merging rules need to be verified per provider and version?
5. When routing tasks to multiple models, why is an allowlist needed instead of accepting a model ID directly from the client?
6. What information helps trace applied options without exposing sensitive data?

Passing `ChatOptions` through `Prompt` allows `ChatModel` to receive custom settings for each individual call. Create options based on the use case, constrain models and parameters via application policy, avoid mutating shared state across requests, and validate both the response and metadata after the model runs.
