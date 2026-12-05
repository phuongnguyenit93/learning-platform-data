# Common ChatOptions and Provider-Specific Options

## Lesson Objectives

After this lesson, you will be able to:

- Explain the role of `ChatOptions` in configuring a chat model call.
- Recognize commonly used parameters such as model, temperature, top-p, token limits, and stop sequences.
- Distinguish between portable properties and provider-specific extensions.
- Pass options to `ChatModel` or `ChatClient`, set defaults, and override per request.
- Choose parameters based on task requirements, model capabilities, cost, and latency.
- Verify configuration and avoid assuming that every provider interprets parameters identically.

## Why Configure ChatOptions?

A Spring AI application may use the same model for many types of work. A ticket classification task needs short, low-variance results with constrained output. An ideation task may need more diverse responses. A long-document summarization task needs an output token limit to control cost and response time.

If you only send a prompt without adjusting options, the application depends on the model's or provider's defaults. Those defaults may not fit every use case. `ChatOptions` provides a way to represent the parameters controlling a chat model call; the provider adapter translates supported values into the corresponding service request.

Options affect how a model is selected or how content is generated. They do not replace prompts, input data, validation, or business rules. Setting a low temperature does not guarantee a correct answer; setting a token limit does not guarantee the model has covered enough information.

## What Is `ChatOptions`?

`ChatOptions` is Spring AI's abstraction for options used when calling a chat model. It allows the common API to accept configuration in a uniform type, while each provider implementation can add its own properties.

For example, code can hold options in the abstraction type:

```java
ChatOptions options = OpenAiChatOptions.builder()
    .temperature(0.2)
    .maxTokens(400)
    .build();
```

In this example, the variable has type `ChatOptions`, while the actual object is `OpenAiChatOptions`. This is how the common abstraction is combined with a specific provider implementation. Package names and builder methods must match the Spring AI release in use.

The structure can be understood in three parts:

| Part | Role |
|---|---|
| `ChatOptions` | The options contract that Spring AI's chat model API can accept. |
| Provider-specific options | Extended types for provider-specific parameters and features. |
| Provider adapter | Converts options into request parameters according to the service API. |

Not every property is available on every provider. A parameter present in the common options class may still be ignored, unsupported, or have a different meaning depending on the model and adapter. You should check the documentation of the provider you are using.

## Commonly Used Parameters

### Model

`model` identifies the model or model alias that the provider will use. For example, a provider may offer a fast model for simple tasks and a larger model for analytical tasks.

The model name is usually an identifier defined by the provider. It is not a standard name shared across all vendors. A model ID can vary by account, region, version, or provider policy.

When choosing a model, consider:

- Language capability and quality on real data.
- Support for streaming, structured output, tool calling, and required modalities.
- Context window and output limits.
- Latency, quota, and cost.
- Data retention and processing terms.

Do not allow clients to pass arbitrary model IDs and forward them directly into requests. Map task types to an allowlist of permitted models on the server side.

### Temperature

`temperature` adjusts the randomness during sampling in models that support this parameter. Lower values generally produce less varied output; higher values generally produce more diverse content.

Illustrative example:

```java
OpenAiChatOptions preciseOptions = OpenAiChatOptions.builder()
    .temperature(0.1)
    .build();

OpenAiChatOptions creativeOptions = OpenAiChatOptions.builder()
    .temperature(0.8)
    .build();
```

The numbers above only illustrate two different configurations, not universal thresholds for all models. Valid ranges and practical meaning are defined by the provider/model. Some reasoning models or specialized models may not support temperature or may have specific rules.

Low temperature does not turn a model into a strictly deterministic system. Results can still vary by model version, backend, input data, timing, and other sampling factors.

### Top-p

`topP` (nucleus sampling) restricts the set of tokens considered based on cumulative probability. Changing top-p can affect output diversity.

```java
OpenAiChatOptions options = OpenAiChatOptions.builder()
    .temperature(0.3)
    .topP(0.9)
    .build();
```

Avoid arbitrarily adjusting both temperature and top-p simultaneously without evaluation. Many provider guides recommend adjusting only one of the two to make the effect easier to understand. Not every model supports top-p or shares the same valid range.

### Output Token Limits

Output token limits help control response length, cost, and processing time. Across different APIs or models, the parameter name may be `maxTokens`, `maxCompletionTokens`, or another variant.

```java
OpenAiChatOptions options = OpenAiChatOptions.builder()
    .maxTokens(500)
    .build();
```

This is a maximum cap per API capabilities, not a requirement that the model generate that many tokens. The model may stop early when it finishes answering, encounters a stop sequence, or hits another limit. Some models separate reasoning tokens from visible tokens or apply separate limit parameters.

### Stop Sequences

A stop sequence is one or more strings that the provider can use as a condition to stop generating content. This feature is useful in certain output formats or continuation protocols, though not all models/providers support it in the same way.

Use stop sequences carefully. If a stop sequence can appear naturally in the content that needs to be returned, the model may stop prematurely and produce truncated output.

### Top-k

`topK` limits the number of highest-probability tokens considered at each sampling step. This parameter is common in some models or runtimes, but it is not an option offered by every provider.

Do not assume `topK` is always forwarded just because an abstraction or an options class has a corresponding property. Check the specific adapter and model documentation.

### Frequency Penalty and Presence Penalty

Some providers, such as OpenAI-compatible APIs, provide penalty parameters to adjust the tendency to repeat tokens or topics:

- `frequencyPenalty` adjusts based on how frequently a token has already appeared.
- `presencePenalty` adjusts based on whether a token/topic has already appeared.

These are provider-dependent parameters. Do not use them as a substitute for clear prompts or duplicate-content checks in code. Valid values and effects must be verified against provider documentation.

## Common Options and Provider-Specific Extensions

Spring AI provides a common abstraction so APIs can accept a unified options type. Each provider can extend this type to represent specific features.

| Need | Example Properties | Scope |
|---|---|---|
| Model selection | `model` | Similar concept across many providers, but IDs are not shared. |
| Sampling control | `temperature`, `topP`, `topK` | Support may vary across models/providers. |
| Output limit | `maxTokens` or variants | Name and token accounting depend on API/model. |
| Stop conditions | `stopSequences` | Only usable when supported by endpoint/model. |
| Repetition control | `frequencyPenalty`, `presencePenalty` | Provider-dependent. |
| JSON/schema mode | response format or JSON schema | API and level of support vary. |
| Tool behavior | tool choice, parallel tool calls | Depends on the provider's tool protocol. |
| Metadata and log probabilities | logprobs, seed, metadata | API-specific extension features. |

Example of provider-specific options with OpenAI:

```java
OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("<allowed-model-id>")
    .temperature(0.2)
    .maxTokens(500)
    .build();
```

`OpenAiChatOptions` is the class for the OpenAI adapter. If you use Anthropic, Vertex AI, Azure OpenAI, Ollama, or another provider, use the corresponding options type. Do not pass an OpenAI-specific options object to another model and expect all fields to be interpreted equivalently.

## Passing Options When Calling `ChatModel`

You can create options from the provider class and assign them to a `ChatOptions` variable, then pass them into the model call through `Prompt` according to the API of the version in use. The example below illustrates combining a prompt and options:

```java
ChatOptions options = OpenAiChatOptions.builder()
    .temperature(0.2)
    .maxTokens(400)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage("Briefly explain what a Spring Bean is.")),
    options
);

ChatResponse response = chatModel.call(prompt);
```

`Prompt` provides constructors that accept messages and options in corresponding Spring AI versions. Check the constructor signature in your project's release; if it differs, use the approach published by that version's `ChatModel`/`Prompt` API.

## Setting Default Options for `ChatClient`

If multiple requests through the same client need to share parameters, you can set default options when creating the client:

```java
@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
            .defaultOptions(OpenAiChatOptions.builder()
                .temperature(0.2)
                .maxTokens(600)
                .build())
            .build();
    }
}
```

Requests sent through this client will use the default configuration according to Spring AI's and the adapter's mechanisms. This is an appropriate place to set common limits for a use case. If multiple use cases have different requirements, create separate clients or use request-level options.

## Overriding Options Per Request

When a request needs different parameters from the default, you can pass `.options(...)` in the fluent API:

```java
String summary = chatClient.prompt()
    .options(OpenAiChatOptions.builder()
        .temperature(0.1)
        .maxTokens(300)
        .build())
    .user("Summarize the following content into key points: " + documentText)
    .call()
    .content();
```

Another example for an ideation task:

```java
String ideas = chatClient.prompt()
    .options(OpenAiChatOptions.builder()
        .temperature(0.8)
        .maxTokens(700)
        .build())
    .user("Suggest five ideas for a Java learning application.")
    .call()
    .content();
```

Request-level options allow each task to tailor content generation. You must check the merging rules between `defaultOptions` and `.options(...)` in the Spring AI version you are using. Do not assume all adapters merge undeclared fields the same way; if a property is important, configure it explicitly and test actual requests.

## Mapping Business Choices to Options

Do not let clients send all technical parameters directly. Provide finite business choices and map them to options on the server.

```java
public enum ResponseMode {
    CONCISE,
    CREATIVE
}
```

```java
private OpenAiChatOptions optionsFor(ResponseMode mode) {
    ResponseMode selected = mode == null ? ResponseMode.CONCISE : mode;

    return switch (selected) {
        case CONCISE -> OpenAiChatOptions.builder()
            .temperature(0.1)
            .maxTokens(300)
            .build();
        case CREATIVE -> OpenAiChatOptions.builder()
            .temperature(0.8)
            .maxTokens(700)
            .build();
    };
}
```

The service can call:

```java
String answer = chatClient.prompt()
    .options(optionsFor(responseMode))
    .user(question)
    .call()
    .content();
```

The server maintains control over the model, token limits, and permitted parameters. If model selection by task is needed, add a model ID mapping in internal configuration and verify authorization before use. Never accept arbitrary model IDs, endpoints, quotas, or token limits from public requests.

## Environment-Specific Configuration

Baseline values can be placed in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
          temperature: 0.2
```

Other provider-specific parameters can be configured via properties if supported by the starter and version. Consult the configuration documentation for the exact release rather than guessing property names.

For application-defined policies, you can use `@ConfigurationProperties` to manage models per task, token limits, or default modes. This separates internal configuration from the provider namespace and makes validation at startup easier.

API keys must be supplied via environment variables or a secret manager. Never put secrets in client-submitted options, prompts, logs, or repositories.

## Choosing Options by Task Goal

There is no single optimal parameter set for every use case. You can start with the following directions and evaluate on real data:

| Task | Experimental Configuration Direction | What to Evaluate |
|---|---|---|
| Classification | Low temperature, short output, clear schema/enum. | Label accuracy, review rate, and structural errors. |
| Data extraction | Output limit aligned with schema, use JSON mode if supported. | Missing fields, wrong types, and hallucinated values. |
| Summarization | Token limit matching desired length, moderate/low temperature. | Coverage of key points and omitted information. |
| Content creation | Can try higher temperature and explicit output limits. | Diversity, appropriateness, and unwanted content. |
| Support conversation | Stable configuration, sufficient context for history and token limits. | Latency, consistency, and cost per session. |

These are starting points, not fixed formulas. Different models can react very differently to the same value. Record the model ID, prompt version, options, and evaluation dataset so results can be compared.

## Distinguishing Model Options from Other Configurations

Not all AI-related configuration belongs in `ChatOptions`:

| Configuration | Examples | Usually Belongs to Layer |
|---|---|---|
| Sampling and generation | temperature, top-p, max tokens | Chat options/model request. |
| Content instructions | system message, prompt template | Prompt/message. |
| Authentication | API key, token | Provider client/configuration and secret management. |
| Connectivity | base URL, proxy, TLS | HTTP client/provider configuration. |
| Timeout and retry | connect/read timeout, retry policy | Transport or resilience layer. |
| Conversation history | message history, memory | Application, repository, or advisor. |
| Access control | user/tenant permission | Security and business layer. |

Distinguishing layers helps place configuration in the right spot. For instance, `maxTokens` limits the model's output length, whereas timeout limits how long the application waits for a response. Increasing timeout does not make the model generate more tokens; increasing token limits does not fix a slow network connection.

## Testing and Observing Options

Testing should verify both configuration mapping and output behavior:

1. **Unit test the options factory:** `CONCISE` and `CREATIVE` modes produce the expected configuration values.
2. **Test limits:** requests cannot select models outside the allowlist or exceed the token ceiling.
3. **Test defaults:** the default client uses the expected model/options for the environment.
4. **Test request override:** special requests change only permitted properties.
5. **Integration test:** verify that the adapter sends the appropriate parameters to a real provider or an appropriate mock transport.
6. **Evaluation:** compare quality, latency, and usage across multiple runs on a representative dataset.

With non-deterministic model outputs, do not use a single fixed answer to conclude that temperature or top-p is working correctly. Verify the request configuration, then evaluate the quality distribution across multiple samples. Record the provider, model, options, processing time, and token usage if available.

Avoid logging full prompts or sensitive data just to observe options. Information such as model ID, sampling parameters, request ID, latency, and usage is usually sufficient for operational analysis.

## Common Pitfalls

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| Provider reports invalid parameter | Value out of range or model does not support the option. | Check model/provider documentation and validate before sending. |
| Changing temperature makes no noticeable difference | Model is insensitive to the parameter, other sampling settings, or test set too small. | Evaluate multiple samples and verify the parameter is actually transmitted. |
| Output is truncated | Hit token limit, stop sequence, or provider limit. | Check finish reason/metadata, adjust budget and prompt. |
| Model ID is rejected | Wrong name, unauthorized, or model unavailable at endpoint. | Use a verified model ID in configuration. |
| Provider-specific option is ignored | Current adapter or version does not map that property. | Check adapter support and write integration tests. |
| Cost increases unexpectedly | High token limit, long prompt/context, or more expensive model. | Set server-side caps, monitor usage, and choose models per task. |

## Key Takeaways

- `ChatOptions` is the abstraction for parameters of a single chat call; providers can extend it with their own options.
- Temperature, top-p, top-k, token limits, and stop sequences affect content generation, though support varies across models/providers.
- `OpenAiChatOptions` is only for the OpenAI adapter; use the options type matching the provider you integrate with.
- You can set defaults in `ChatClient.Builder.defaultOptions(...)` and pass per-request options with `.options(...)`.
- Do not assume merging rules or parameter semantics are identical across adapters; check documentation and test on the actual model.
- Map business choices to permitted options on the server, enforce cost limits, and never accept secrets from clients.
- Timeout, retry, API key, prompt, and access control belong to other configuration layers—not everything is `ChatOptions`.
