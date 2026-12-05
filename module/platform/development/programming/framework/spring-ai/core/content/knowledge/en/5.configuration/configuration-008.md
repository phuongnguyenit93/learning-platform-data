# Default Values and Per-Request Configuration

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish between provider/model default configuration, `ChatClient` default configuration, and per-request options.
- Configure shared system instructions and content generation parameters for a client.
- Override options at the request level using Spring AI APIs.
- Choose parameters suited to each task while maintaining control over models, costs, and usage permissions.
- Organize configuration by environment and test behavior when multiple configuration layers interact.

## Why Are Multiple Configuration Levels Needed?

A Spring Boot application may serve multiple AI tasks. For instance, a support ticket classification feature needs short, consistent answers; a content suggestion feature needs richer output; a document summarization feature may need length limits; and certain internal requests may need a different model than standard requests.

If every request uses identical parameters, the application cannot easily tune behavior for each task's goal. Conversely, if clients supply every value themselves, the application loses control over costs, allowed models, and system behavior.

Spring AI lets you set defaults when configuring a provider or building a `ChatClient`, and then pass specific options when constructing each call. This structure preserves a shared application policy while changing only the parameters needed for the current request.

## Three Common Configuration Levels

| Level | Where It Is Declared | Scope of Impact | Examples |
|---|---|---|---|
| Provider/model configuration | `application.yml`, environment variables, or Spring Boot configuration | The model bean and calls using that bean | API key, endpoint, default model, timeout, or provider-supported parameters. |
| `ChatClient` default configuration | `ChatClient.Builder` when creating the bean | Calls made through that client | Default system message, default temperature, default advisors. |
| Per-request configuration | `ChatClient.prompt()` before calling `call()` or `stream()` | One specific call | Different temperature, a model from an allowlist, or a different output limit. |

These three levels can work together. However, the details of option merging and precedence when the same property is set in multiple places can depend on the Spring AI version and adapter. Avoid duplicating the same property across layers unintentionally; when overriding is needed, test actual requests on the exact version in use.

## Provider Configuration as the Baseline

For the OpenAI provider, an application can declare the API key and default model in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Property names depend on the starter and Spring AI version. Check the documentation for your release when configuring custom endpoints, timeouts, or other parameters. Never store real API keys in the repository; supply values via environment variables or a secret manager.

In this configuration, `OPENAI_CHAT_MODEL` determines the default model for the provider's chat model bean. The application can still pass different options per request if the adapter and model support them.

Configuration can be separated by environment using profiles. For example, `application-dev.yml` and `application-prod.yml` can reference different environment variables or secrets. Avoid putting real keys in either file; commit only variable names or secret-free configuration structures to the repository.

## Setting Defaults When Building `ChatClient`

`ChatClient.Builder` lets you configure shared defaults for requests sent through that client. You can set a default system message and provider options.

The example below uses `OpenAiChatOptions` to illustrate options specific to the OpenAI provider:

```java
package com.example.springai.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("""
                You are a Java technical assistant.
                Answer clearly in English and do not fabricate facts when evidence is missing.
                """)
            .defaultOptions(OpenAiChatOptions.builder()
                .temperature(0.2)
                .build())
            .build();
    }
}
```

`defaultSystem` sets default instructions for prompts sent through the client. This is content sent to the model, not a security or authorization mechanism. `defaultOptions` sets default parameters supported by the provider, such as temperature. `ChatClient` does not change the underlying capabilities of the model itself; these values only affect how requests are sent and how the model generates outputs.

`OpenAiChatOptions` is the options type for the OpenAI adapter. When using another provider, use its corresponding options type or a common abstraction supported by that version. Do not pass options from one provider to another adapter assuming they carry identical meaning.

If you only want to configure the model and temperature via Spring Boot properties, place them in `application.yml` instead of repeating the same values in `defaultOptions`. Pick one primary default source per property to keep configuration readable and maintainable.

## Overriding Options for a Single Request

When constructing a prompt, you can call `.options(...)` to pass options specific to the current request. For example, a creative task needing a higher temperature than the default:

```java
String suggestion = chatClient.prompt()
    .options(OpenAiChatOptions.builder()
        .temperature(0.8)
        .build())
    .user("Suggest five creative names for a Java learning app.")
    .call()
    .content();
```

This request uses the options provided for the current call. Other requests continue using the client's defaults. How `.options(...)` behaves and merges with defaults must be verified against your deployed Spring AI/provider version; if you want to retain certain default properties, verify the merge behavior or explicitly specify the required properties.

You can pass multiple parameters in a single options object if supported by the model/provider:

```java
OpenAiChatOptions options = OpenAiChatOptions.builder()
    .temperature(0.3)
    .maxTokens(500)
    .build();

String summary = chatClient.prompt()
    .options(options)
    .user("Summarize the following content into key points: " + documentText)
    .call()
    .content();
```

Property names like `maxTokens` and corresponding limits can vary by model or API version. Consult your adapter's documentation; some models use a different output-limit parameter or do not support a given option.

## Choosing Configuration by Task Type

Rather than accepting raw parameters from the client, let the API accept a bounded business choice and have the service map that choice to appropriate options.

Example defining answer styles:

```java
public enum AnswerStyle {
    PRECISE,
    CREATIVE
}
```

Request DTO:

```java
public record AskRequest(
    @NotBlank
    @Size(max = 4000)
    String question,
    AnswerStyle style
) {}
```

Service mapping the answer style to configuration:

```java
@Service
public class AiChatService {

    private final ChatClient chatClient;

    public AiChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String question, AnswerStyle style) {
        OpenAiChatOptions options = optionsFor(style);

        return chatClient.prompt()
            .options(options)
            .user(question)
            .call()
            .content();
    }

    private OpenAiChatOptions optionsFor(AnswerStyle style) {
        AnswerStyle selected = style == null ? AnswerStyle.PRECISE : style;

        return switch (selected) {
            case PRECISE -> OpenAiChatOptions.builder()
                .temperature(0.1)
                .build();
            case CREATIVE -> OpenAiChatOptions.builder()
                .temperature(0.8)
                .build();
        };
    }
}
```

These numbers are illustrative only. Lower temperature typically reduces sampling variance in many models; higher temperature can produce more varied output. Interpretation and valid ranges depend on the model. A low temperature does not guarantee identical results across repeated calls.

Controllers can accept `AskRequest` and forward `question` and `style` to the service. If `style` is invalid, validation or enum parsing rejects the request before calling the model. The application should define a business default when the client omits `style`.

## Configuring a Specific Model per Request

Some tasks may require different models—for example, a fast model for classification and a more capable model for long-form analysis. You can select the model via options if supported by the provider and adapter.

```java
private OpenAiChatOptions optionsFor(TaskType taskType) {
    return switch (taskType) {
        case CLASSIFY -> OpenAiChatOptions.builder()
            .model("<model-id-for-classification>")
            .temperature(0.0)
            .build();
        case ANALYZE -> OpenAiChatOptions.builder()
            .model("<model-id-for-analysis>")
            .temperature(0.2)
            .build();
    };
}
```

The model IDs in this example are placeholders. In a real application, store model IDs in environment configuration or `@ConfigurationProperties`, then map from the task type to a governed model list. Never let clients send arbitrary model IDs to be forwarded straight to the provider.

Per-request model selection requires considering:

- Does the model support the required task, language, and modalities?
- Does the provider permit the account to use that model?
- Are context window, output token limits, speed, and cost appropriate?
- Is request data permitted to be sent to that model's endpoint and processing region?
- Do required options carry the same semantics across the selected models?

Not every provider supports switching models via per-request options. If the adapter does not support it, create separate beans/clients for each model and select the bean in server-side logic.

## Distinguishing Default System Prompts from Model Options

These two concepts are often confused:

| Component | Effect | Examples |
|---|---|---|
| `defaultSystem(...)` | Adds instructions to the prompt content sent to the model. | "Answer in English and explain for beginners." |
| `defaultOptions(...)` | Sets generation parameters supported by the model/provider. | `temperature(0.2)`, model selection, or output limits. |
| `.system(...)` at request level | Adds instructions tailored to a specific task. | "Only classify the request into one of three categories." |
| `.options(...)` at request level | Passes parameters specific to the current call. | Different temperature or an allowlisted model. |

A system prompt consists of natural-language instructions. It cannot replace validation, authorization, quotas, or data access controls. Model options are technical parameters; they also cannot guarantee the model will always follow business requirements.

When combining a default system message with a request-specific system message, design their content so they do not contradict each other. Do not rely on message ordering to protect secrets or enforce permissions.

## Using Typed Configuration with `@ConfigurationProperties`

When you have many use cases, avoid scattering model IDs and parameters throughout services. Group application-managed values into a dedicated configuration class.

Example configuration:

```yaml
app:
  ai:
    models:
      classify: ${AI_CLASSIFY_MODEL}
      analyze: ${AI_ANALYZE_MODEL}
    defaults:
      precise-temperature: 0.1
      creative-temperature: 0.8
```

A configuration record:

```java
@ConfigurationProperties(prefix = "app.ai")
public record AiProperties(
    Models models,
    Defaults defaults
) {
    public record Models(String classify, String analyze) {}
    public record Defaults(Double preciseTemperature, Double creativeTemperature) {}
}
```

Register the configuration with `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(AiProperties.class)` on a configuration class.

Services can then use `AiProperties` to map task types to model IDs and temperatures. Validate configuration values at startup—for instance, rejecting temperatures outside the model's supported range or blank model IDs. For critical configuration data, failing fast at startup catches errors early.

Values under `app.ai.*` are application-defined configuration, not standard Spring AI properties. This cleanly separates internal policy from the provider's configuration namespace.

## Environment-Specific Configuration

You can use profiles to vary baseline values for development, testing, and production:

```yaml
# application.yml
spring:
  application:
    name: spring-ai-core

app:
  ai:
    defaults:
      precise-temperature: 0.1
      creative-temperature: 0.7
```

```yaml
# application-dev.yml
app:
  ai:
    models:
      classify: ${DEV_CLASSIFY_MODEL}
      analyze: ${DEV_ANALYZE_MODEL}
```

```yaml
# application-prod.yml
app:
  ai:
    models:
      classify: ${PROD_CLASSIFY_MODEL}
      analyze: ${PROD_ANALYZE_MODEL}
```

Activate profiles via `SPRING_PROFILES_ACTIVE` or deployment configuration. Each environment can use different models, but you must re-run quality evaluations and permission checks before switching. Profiles are not secret storage; API keys still belong in a secret manager or secure environment variables.

## Controls Needed for Per-Request Configuration

Allowing per-request parameter adjustments brings flexibility, but also introduces cost and behavioral risks.

**Never accept raw technical parameters directly from clients.** A client could send an excessively high temperature, request huge token limits, or pick an expensive model. Expose finite business choices such as `PRECISE` and `CREATIVE`, and map them on the server.

**Prevent privilege escalation through model IDs.** Basic-tier users might only be allowed a fast model, while internal users or admin tasks have a different model list. Enforce authorization on the server before selecting a model.

**Limit costs and resources.** Cap output tokens, limit prompt length, enforce timeouts, and apply per-user/tenant concurrency and quota limits. Monitor real usage to tune defaults.

**Keep secrets and data within scope.** Never include API keys in prompts or client-sent options. Send only necessary data to providers; do not share the same endpoint configuration if tenants have different data residency policies.

**Do not share per-request state.** You can reuse a configured `ChatClient` as a bean. Each request should build its own prompt/options. Never store user values on a shared builder or mutate global configuration variables during concurrent request handling.

**Do not treat temperature as an accuracy switch.** Temperature adjusts sampling behavior on models that support it; it is no substitute for good data, clear prompts, structured output, validation, or evaluation. Even a temperature of 0 does not guarantee absolute determinism across model versions or provider environments.

## Testing Defaults and Overrides

Tests should verify that the intended configuration is chosen for each task type while avoiding dependence on random generated content.

Key cases to test:

1. Requests that omit `style` use the defined business default.
2. `PRECISE` requests map to the expected temperature and model.
3. `CREATIVE` requests change only permitted parameters.
4. Requests with invalid styles or models are rejected before calling the provider.
5. Configuration missing a model ID or containing out-of-range values is caught at startup.
6. Development profile configuration is never accidentally active in production.
7. When a provider does not support an option, the application handles the error or strips the feature according to an explicit policy.

You can mock `ChatClient` or extract an options factory so unit tests can verify mappings. For integration tests, use the actual provider and model in a test environment to confirm options are truly transmitted by the adapter. You do not need exact string comparisons on responses to test temperature; verify request configuration and evaluate quality across a suite of repeated runs.

## Key Takeaways

- Provider/model configuration sets connection baselines; `ChatClient.Builder` sets client defaults; `.options(...)` passes per-request overrides.
- `defaultSystem` provides prompt instructions, whereas `defaultOptions` and `.options(...)` set model/provider parameters.
- Specific options and merge rules depend on the Spring AI version, adapter, and model; test whenever the same property is configured at multiple layers.
- Map business choices to options on the server; never let clients freely choose models or cost-driving parameters.
- Use profiles and `@ConfigurationProperties` to manage environment-specific configuration, while keeping API keys in a secret manager or environment variables.
- Temperature influences content generation but does not guarantee accuracy or identical outputs; test and evaluate on real tasks.
