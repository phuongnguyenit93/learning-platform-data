# Model Options

## Choosing a Model Per Request

A Spring AI application may need multiple models for different types of work. Short, frequent questions can use a fast, low-cost model; complex analytical tasks may need a model with stronger reasoning capabilities; requests processing images or audio require a model that supports the corresponding data modality. Choosing the right model for each request helps balance quality, latency, cost, and application capabilities.

Spring AI provides `ChatOptions` to pass options for a model call. Within a single provider, the application can override the model ID per request using the corresponding options. If switching between different providers or different `ChatModel` instances is needed, the application must select the appropriately configured client/model. The `model` field in options does not automatically route a request to a different vendor.

```mermaid
flowchart TD
    A[Receive request] --> B[Classify task and data]
    B --> C[Read server-side model selection policy]
    C --> D{Same provider?}
    D -->|Yes| E[Select model ID via ChatOptions]
    D -->|No| F[Select configured ChatClient/ChatModel]
    E --> G[Check capabilities, limits, and permissions]
    F --> G
    G --> H[Build request with options]
    H --> I[ChatModel / provider]
    I --> J[Evaluate response and metadata]
    J --> K[Return result]
```

### 1. Distinguishing Provider, Model, and Deployment

Before choosing a model, it is necessary to distinguish three concepts:

| Concept | Meaning | Examples |
| --- | --- | --- |
| Provider | Service or platform providing the model API | OpenAI, Anthropic, Google Vertex AI |
| Model | Specific model with its own capabilities, limits, and pricing | A fast chat model or a reasoning model |
| Deployment | Deployment name of a model in a deployment-managed platform | Deployment name in Azure OpenAI/Microsoft Foundry |

A `ChatModel` implementation is configured with a provider, endpoint, credentials, and defaults. The model ID in options typically selects a model belonging to that provider. For example, setting `model("model-a")` in `OpenAiChatOptions` does not cause Spring AI to route the request to Anthropic; it asks the OpenAI integration to call the model with that corresponding ID.

For platforms that use deployments, the field sent may be the deployment name instead of the base model name. Check the provider starter documentation and deployed resources so you do not confuse these two values.

### 2. Choosing a Model Based on Request Characteristics

Do not choose a model solely by name or price. Classify requests by their practical requirements:

| Task Type | Primary Need | Model Selection Criteria |
| --- | --- | --- |
| Short Q&A, classification, simple extraction | Low latency, low cost | Fast model with sufficient quality and support for required output |
| Long document summarization | Suitable context window, retaining key information | Context limit, summarization quality, token cost |
| Multi-step reasoning or analysis | Accuracy and reasoning capability | Model with adequate capability, time and budget limits |
| Structured output | Schema adherence | Support for JSON mode or structured output per provider/model |
| Tool calling | Generate schema-valid tool calls and choose right tools | Support for tool calling, parameter formatting, and orchestration loop |
| Images, audio, or video | Accept the right modality | Model and API supporting media types, size limits, and formats |
| Streaming | Incremental responses | Provider/model supporting streaming with expected behavior |

A model may support text chat without supporting images, audio, or tool calling. A model with a large context window is not necessarily the best choice for short requests either. Capabilities must be determined by the specific model ID, provider API, and Spring AI version in use.

### 3. Capturing the Model Selection Policy in the Application

Express model selection decisions through an explicit policy rather than having controllers assemble model names from user input. For example:

```java
public enum TaskKind {
    QUICK_ANSWER,
    DOCUMENT_SUMMARY,
    COMPLEX_ANALYSIS,
    IMAGE_QUESTION
}

public record ModelProfile(
    String modelId,
    int maxInputCharacters,
    boolean supportsImages,
    boolean supportsTools
) {}
```

`ModelProfile` is an application-level type used to store the characteristics that the routing policy needs to know. Limits in the profile must be verified against actual model documentation and configuration; do not infer capabilities from the model name alone.

Example policy table:

| TaskKind | Selected Profile | Reason |
| --- | --- | --- |
| `QUICK_ANSWER` | `fastProfile` | Optimize latency for simple questions |
| `DOCUMENT_SUMMARY` | `longContextProfile` | Has a context window suitable for documents |
| `COMPLEX_ANALYSIS` | `reasoningProfile` | Allocate budget for difficult analytical tasks |
| `IMAGE_QUESTION` | `visionProfile` | Only select a model verified to support images |

Routing should be based on verified task type, modality, length, and product requirements. Do not let clients send arbitrary model IDs and forward them directly into `ChatOptions`: doing so can allow calling models outside the allowlist, exceeding budgets, or using models unsuitable for the data.

### 4. Overriding the Model Per Request Within the Same Provider

When an application uses one provider but wants to select a different model per request, it can specify the model in the request options. Example with OpenAI integration:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

String answer = chatClient.prompt()
    .options(OpenAiChatOptions.builder()
        .model("gpt-4o-mini")
        .temperature(0.2)
        .build())
    .user(question)
    .call()
    .content();
```

In this example, `chatClient` is already configured with an OpenAI `ChatModel`; `model(...)` selects a provider-supported model ID for this call. Replace the model ID with one authorized in your account and confirm it supports the options being used. Specific builder methods and options may change across release trains; verify against the API of the Spring AI version in your project.

You can set defaults on the client builder and override specific values per request:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenAiClientDefaults {

    @Bean
    ChatClient defaultOpenAiClient(ChatClient.Builder builder) {
        return builder
            .defaultOptions(OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.2)
                .build())
            .build();
    }
}
```

Default options are useful when most requests use the same model. When a task needs a different model, pass separate options via `.options(...)`. Verify the merging rules between default options and request options in your current release; values set on the request should clearly express the intent of that call.

### 5. Selecting Among Multiple ChatModels or Providers

If the candidate models belong to different providers, configure separate `ChatModel`/`ChatClient` instances and route between them at the application layer. The following example assumes `fastModel` and `reasoningModel` are two `ChatModel` beans configured independently with provider starters and qualifiers:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ModelClientConfiguration {

    @Bean("fastClient")
    ChatClient fastClient(@Qualifier("fastModel") ChatModel model) {
        return ChatClient.create(model);
    }

    @Bean("reasoningClient")
    ChatClient reasoningClient(@Qualifier("reasoningModel") ChatModel model) {
        return ChatClient.create(model);
    }
}
```

A service can pick a client based on the task:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class ModelRoutingService {

    private final ChatClient fastClient;
    private final ChatClient reasoningClient;

    public ModelRoutingService(
            @Qualifier("fastClient") ChatClient fastClient,
            @Qualifier("reasoningClient") ChatClient reasoningClient) {
        this.fastClient = fastClient;
        this.reasoningClient = reasoningClient;
    }

    public String answer(TaskKind task, String question) {
        ChatClient selected = switch (task) {
            case QUICK_ANSWER -> fastClient;
            case COMPLEX_ANALYSIS -> reasoningClient;
            default -> throw new IllegalArgumentException(
                "No model selection policy for task: " + task);
        };

        return selected.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

The bean names in the example are application-defined names, not default bean names across all provider starters. In actual configuration, create the corresponding `ChatModel` beans and use `@Qualifier` to avoid injecting the wrong bean. If two clients use the same provider with different models, you can configure distinct default models per client or pass request-level options.

### 6. Defining Criteria and Limits for Each Profile

A profile should describe both capabilities and limits, not just a model name. Criteria may include:

- Allowlisted model ID or deployment name.
- Permitted provider and data processing region.
- Supported modalities: text, image, audio, or video.
- Support for tool calling, structured output, and streaming.
- Context window and input/output token limits.
- Cost budget per request or per user.
- Timeout, rate limits, and availability tier.
- Security requirements or restrictions on sending data outside a specific region.

For example, a profile for an image task must check `supportsImages` before making the call. If the model does not support images, the application must reject the request or route to a flow with a suitable model. Do not strip images from the request and proceed as if the model had processed them.

For sensitive data, the model selection policy must also consider processing location, storage terms, data usage rights, and provider retention settings. A model with higher benchmark scores is not automatically permitted to receive every user's data.

### 7. Combining Model Selection with ChatOptions

After selecting a profile, the application can set the appropriate model and options for the request. For example:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model(profile.modelId())
    .temperature(0.1)
    .build();

String answer = chatClient.prompt()
    .options(options)
    .system("Answer based on the provided data; clearly state if evidence is lacking.")
    .user(question)
    .call()
    .content();
```

This example applies when the profile belongs to the OpenAI provider. If the profile points to Anthropic, Gemini, or another provider, use the corresponding `ChatOptions`/options class and a client configured for that provider. Do not pass `OpenAiChatOptions` to another `ChatModel` expecting provider-specific fields to convert automatically.

Values such as `temperature`, token limits, top-p, and thinking do not have the same meaning across all models. The policy should only set options permitted by the profile; avoid copying a fixed set of options across all providers.

### 8. Fallback When a Model Is Unavailable

Fallback can improve availability, but you should only switch to a backup model when that model meets the same data and functional requirements. Before falling back, check:

1. Whether the error is recoverable, such as a transient timeout or rate limit.
2. Whether the backup model supports the required modalities, tools, schema, and context.
3. Whether the backup provider is permitted to process the same type of data.
4. Whether budgets and model call limits still allow it.
5. Whether there is a risk that the request was already processed by the first provider and the response was lost, leading to duplicate calls and extra cost.

Do not automatically fall back when credentials are invalid, the request is malformed, or the user lacks permission. For operations with external side effects, never blindly re-execute just because a previous model call timed out; check the state and idempotency of the operation.

Fallbacks should have bounded retries, timeouts, and clear logging of the chosen model and the reason for switching. If the backup model has lower quality or capability, the application must decide whether to return the result with stated limitations or report that the service is temporarily unavailable.

### 9. Monitoring Model Selection Decisions

To explain quality, latency, and cost, record routing decision metadata:

| Observation Field | Purpose |
| --- | --- |
| Task kind | Know which task type triggered which policy |
| Provider and model/deployment | Identify where the request was sent |
| Profile selection reason | Analyze why a fast, reasoning, or multimodal model was chosen |
| Time to first response and total time | Measure latency, especially with streaming |
| Token usage and estimated cost | Control budget when the provider returns appropriate metadata |
| Fallbacks and errors | Track availability and reasons for model switching |
| Capability check result | Know whether the request matched the selected model |

Do not log API keys, full prompt contents, or sensitive data just to monitor routing. Use correlation IDs and sanitized metadata. When a provider does not return usage, mark the data as missing rather than assuming token usage is 0.

### 10. Testing Model Selection Policies

Separate the routing policy from provider calls so it can be tested with fixed inputs. Cases to include:

| Scenario | Expected Verification |
| --- | --- |
| Short question, simple task | Selects fast profile according to policy |
| Complex analysis | Selects profile with appropriate capability |
| Request contains images | Only selects a profile supporting image input |
| Model ID not in allowlist | Rejects or uses an approved default selection |
| Provider unavailable | Falls back conditionally or returns a controlled error |
| Backup provider not permitted to receive data | Does not fall back to that provider |
| Request exceeds context limit | Rejects or truncates according to policy before calling |
| Model returns authentication error | Does not retry/fall back indefinitely to mask configuration errors |

Unit tests should verify the selected profile/client without making network calls. Integration tests can verify that each client actually connects to the intended provider and model in a test environment, with bounded cost and timeouts. Because LLM outputs are non-deterministic, routing tests should focus on model selection decisions and response contracts rather than verbatim answer comparisons.

### 11. Common Mistakes When Selecting Models

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Model does not exist | Wrong model ID or deployment name | Verify against the authorized model/deployment list |
| Request sent to wrong provider | Assuming `options.model` can switch providers | Select the corresponding `ChatClient`/`ChatModel` in the routing layer |
| Model does not support images or tools | Policy only checks model name, not capabilities | Use capability profiles and validate before sending |
| Some requests use wrong temperature or token limit | Default options and request options not clearly managed | Define defaults, override values, and provider support |
| Cost spikes unexpectedly | Allowing clients to pick models freely or repeated fallbacks | Allowlist models, enforce budgets, and limit retries |
| Fallback leaks data to another region | Not checking data policies across providers | Constrain providers by data classification and region |
| Cannot identify which model answered | Routing metadata not recorded | Log model/provider with correlation ID and selection reason |

### 12. Pre-Request Checklist

- [ ] Task type and request modality have been classified.
- [ ] Selected model is in the server-managed allowlist.
- [ ] Model ID is distinguished from provider and deployment name.
- [ ] If switching providers, the properly configured `ChatModel`/`ChatClient` is selected.
- [ ] Model supports required context, tools, structured output, and media.
- [ ] Options are chosen according to the capabilities of the specific model.
- [ ] Token limits, timeouts, rate limits, and budget have been checked.
- [ ] Data policy permits sending the request to the selected provider.
- [ ] Fallback is conditional, bounded, and checks equivalent permissions.
- [ ] Routing metadata is recorded without exposing sensitive data.

### Summary

Choose a model per request by classifying the task, checking capabilities, and applying a server-side routing policy. Within the same provider, you can override the model ID via request options; when switching between different providers or `ChatModel` instances, select the corresponding `ChatClient`/`ChatModel`. Model selection must consider quality, latency, cost, context, modality, and data processing permissions. Allowlists, controlled fallbacks, metadata observability, and policy testing make model routing safe, explainable, and operable.
