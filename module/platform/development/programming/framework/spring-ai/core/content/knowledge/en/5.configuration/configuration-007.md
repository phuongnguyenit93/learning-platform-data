# Manually Declaring ChatModel and ChatClient

In the **SPRING_AI_CORE** module, Spring AI provides abstractions for a Spring Boot application to send requests to AI models. `ChatModel` is the lower-level model-calling interface: it accepts a `Prompt` and returns a `ChatResponse`. `ChatClient` is a fluent API built on top of `ChatModel` that makes constructing requests, adding system/user messages, passing options, and reading results convenient.

Spring Boot can auto-configure these beans when the application adds a provider starter and declares the required properties. However, there are cases where you need to create objects explicitly: customizing how the provider is initialized, using multiple models in the same application, establishing distinct chat configurations per business capability, or controlling exactly which dependencies are injected into services. In those cases, you can declare `@Bean` methods in a `@Configuration` class.

After this lesson, learners will be able to:

- Explain when `ChatModel` and `ChatClient` need to be declared manually.
- Define the provider API, model, and client as Spring beans.
- Configure the model and default options without hardcoding credentials.
- Inject the right model/client when the application has multiple AI configurations.
- Distinguish manual configuration from Spring Boot's auto-configuration mechanism.

## 1. Relationship Between ChatModel and ChatClient

`ChatModel` is the abstraction representing the ability to call a chat model. Each provider has its own implementation—for example, OpenAI has `OpenAiChatModel`. Applications can call the model directly via `call(Prompt)` to explicitly control the input object and read `ChatResponse`.

`ChatClient` provides a more readable interface for typical conversational flows. It is created from a `ChatModel` and can configure defaults such as system messages or options. A `ChatClient` does not replace the provider or model itself; it uses the `ChatModel` passed at creation time.

```mermaid
flowchart TD
    A[Spring configuration] --> B[Provider API client]
    B --> C[ChatModel implementation]
    C --> D[ChatClient]
    C --> E[Service using ChatModel directly]
    D --> F[Service using ChatClient]
```

| Component | Responsibility | When to Use |
|---|---|---|
| Provider API client | Communicates with the specific provider API. | When manually creating a model implementation or customizing the provider client. |
| `ChatModel` | Standardizes model invocation, accepting `Prompt` and returning `ChatResponse`. | When you need fine-grained control over prompts, responses, metadata, or want to build your own abstraction. |
| `ChatClient` | Provides a fluent API for building chat requests. | When implementing conversational services, assistants, or content-generation features. |

In a typical application, business services can depend solely on `ChatClient`. Layers requiring deep response processing or specialized integration can use `ChatModel` directly.

## 2. When Should Beans Be Declared Manually?

Manual declaration is useful in the following scenarios:

- Needing to customize how the provider API client is created or set default model options.
- Using multiple models in the application, such as one model for customer support and another for content classification.
- Each feature needing its own system prompt or defaults, encapsulated in a dedicated `ChatClient`.
- Replacing a model with an application-managed implementation or configuration.
- Explicitly declaring dependencies and selecting models at injection sites.

If you only use one provider with standard settings, auto-configuration usually requires less code. When you have a reason to manage beans yourself, centralize the configuration in a Spring configuration class so lifecycles and dependencies remain easy to track.

## 3. Declaring ChatModel for a Provider

The example below uses OpenAI as an illustrative provider. You need a provider starter compatible with the Spring AI version in your project. The code uses the OpenAI integration's builder API; exact package names and initialization APIs must align with the dependency version managed by your project.

First, set the properties in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
```

The API key comes from an environment variable. The model name can have a default value because it is non-secret configuration; choose a model that the current credentials and provider account are permitted to use.

Create the configuration class:

```java
package com.example.ai.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.ai.openai.api.OpenAiApi;

@Configuration
public class AiModelConfiguration {

    @Bean
    OpenAiApi openAiApi(
            @Value("${spring.ai.openai.api-key}") String apiKey) {
        return OpenAiApi.builder()
                .apiKey(apiKey)
                .build();
    }

    @Bean
    ChatModel openAiChatModel(
            OpenAiApi openAiApi,
            @Value("${spring.ai.openai.chat.options.model}") String modelName) {
        OpenAiChatOptions options = OpenAiChatOptions.builder()
                .model(modelName)
                .temperature(0.2)
                .build();

        return OpenAiChatModel.builder()
                .openAiApi(openAiApi)
                .defaultOptions(options)
                .build();
    }
}
```

Beans are created in dependency order:

1. Spring creates `OpenAiApi` from the credentials loaded into configuration.
2. Spring injects `OpenAiApi` and the model name into the `ChatModel` factory method.
3. `OpenAiChatModel` holds the provider API client and default options, and is registered under the `ChatModel` abstraction type.

Declaring the return type as `ChatModel` lets services depend on the common abstraction. If you need implementation-specific APIs, you can declare the concrete type or inject with an appropriate qualifier. With the configuration above, there is no need to create a new model per request; Spring manages the bean and injects it into consuming components.

`temperature(0.2)` is only an illustrative value. Choose options based on the task and provider capabilities. Parameters may be ignored or clamped by the provider; a low temperature also does not guarantee always-correct or fully deterministic output.

## 4. Declaring ChatClient from ChatModel

Once you have a `ChatModel` bean, create a `ChatClient` using `ChatClient.builder(...)`. You can set a default system message and shared settings for the client:

```java
package com.example.ai.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient supportChatClient(
            @Qualifier("openAiChatModel") ChatModel chatModel) {
        return ChatClient.builder(chatModel)
                .defaultSystem("""
                    You are a customer support assistant.
                    Answer clearly and concisely in English.
                    If data is missing to reach a conclusion, ask for additional details.
                    """)
                .build();
    }
}
```

`@Qualifier("openAiChatModel")` explicitly identifies the `ChatModel` bean the client depends on. This does not depend on whether parameter names are preserved in bytecode during compilation, and it makes the relationship between the two beans obvious to readers.

After declaring the bean, services simply inject `ChatClient`:

```java
package com.example.ai.service;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class SupportAssistant {

    private final ChatClient chatClient;

    public SupportAssistant(
            @Qualifier("supportChatClient") ChatClient supportChatClient) {
        this.chatClient = supportChatClient;
    }

    public String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

`defaultSystem` is applied as the client's default. Requests can still supply user messages and context needed for each call. Never put per-user private data into `defaultSystem` because the bean is typically shared across many requests.

## 5. Using Multiple ChatModel and ChatClient Beans in the Same Application

An application may require different AI configurations. For example, a customer support model may need natural English responses, while a request classification model needs short label outputs. You can declare multiple `ChatModel` beans, then build dedicated clients for each purpose.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.ai.openai.api.OpenAiApi;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiModelConfiguration {

    @Bean("supportChatModel")
    ChatModel supportChatModel(OpenAiApi openAiApi) {
        return OpenAiChatModel.builder()
                .openAiApi(openAiApi)
                .defaultOptions(OpenAiChatOptions.builder()
                        .model("gpt-4o-mini")
                        .temperature(0.4)
                        .build())
                .build();
    }

    @Bean("classificationChatModel")
    ChatModel classificationChatModel(OpenAiApi openAiApi) {
        return OpenAiChatModel.builder()
                .openAiApi(openAiApi)
                .defaultOptions(OpenAiChatOptions.builder()
                        .model("gpt-4o-mini")
                        .temperature(0.0)
                        .build())
                .build();
    }

    @Bean("supportChatClient")
    ChatClient supportChatClient(
            @org.springframework.beans.factory.annotation.Qualifier("supportChatModel")
            ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("You are a customer support assistant responding in English.")
                .build();
    }

    @Bean("classificationChatClient")
    ChatClient classificationChatClient(
            @org.springframework.beans.factory.annotation.Qualifier("classificationChatModel")
            ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Classify the request according to the given labels.")
                .build();
    }
}
```

In real code, import `Qualifier` to avoid using the annotation's fully qualified name. Named beans help distinguish roles; when injecting into a service, specify the qualifier explicitly:

```java
@Service
public class TicketClassifier {

    private final ChatClient chatClient;

    public TicketClassifier(
            @Qualifier("classificationChatClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }
}
```

If multiple beans of the same type exist and injection lacks a qualifier or default bean, Spring may throw an ambiguous-candidate error. `@Primary` can mark one general preferred bean, though `@Qualifier` is usually clearer when each service has a distinct purpose. Do not rely on bean declaration order to select a model.

The example above shares `OpenAiApi` across both models to illustrate separating options and clients. If each model requires a different endpoint, credential, or provider, create separate provider API clients and inject the right client into each model. Do not share credentials if security policy requires isolation by task or environment.

## 6. Combining Default Configuration with Per-Request Options

Options set when creating `ChatModel` serve as the model's defaults. For tasks needing per-call adjustments, you can pass options in the request via the `ChatClient` API or construct a `Prompt` with the corresponding chat options. Example with `ChatClient`:

```java
String conciseAnswer = chatClient.prompt()
        .user("Summarize the benefits of dependency injection in three bullet points.")
        .options(OpenAiChatOptions.builder()
                .temperature(0.1)
                .build())
        .call()
        .content();
```

Per-request options can override or merge with defaults according to the abstraction's and provider's rules. Check the behavior of your Spring AI version, especially when options include the model, token limits, or provider-specific parameters. Do not allow end users to freely set arbitrary provider parameters if doing so could increase costs or violate operational policies.

Do not create a new `ChatClient` for each request merely to change a few parameters. Keep shared beans for stable configuration; pass dynamic data and permitted options on each call. If you need clients with different system prompts or policies, create separate beans so business boundaries remain explicit.

## 7. Distinguishing Manual Configuration from Auto-Configuration

When you add a Spring AI provider starter, Spring Boot can automatically create beans such as the provider API client, `ChatModel`, and `ChatClient.Builder` based on the classpath and configuration properties. Manual configuration adds beans controlled by the application.

The two approaches can interact:

| Configuration Approach | Characteristics | Notes |
|---|---|---|
| Auto-configuration | Creates beans from starter and properties. | Less code, convenient for standard setups. |
| Manual `@Bean` declarations | Application explicitly constructs provider client, model, and client. | Finer control, but requires managing dependencies and bean conflicts. |
| Deliberate combination | Some beans use defaults while others are created by the application. | Must understand auto-configuration conditions and bean names/types to avoid duplicates or wrong injection. |

Many auto-configurations use conditions such as `@ConditionalOnMissingBean` to skip creating default beans when the application already provides a matching bean. However, exact conditions depend on the starter and version. Check the auto-configuration condition report or startup logs when the application has beans of the same type.

Avoid accidentally declaring two `ChatModel` beans for the same purpose, or building a `ChatClient` from a different model than the service expects. If you want full manual control, identify clearly which auto-configurations remain active and which beans are the application's responsibility. Do not arbitrarily exclude all Spring AI auto-configurations, as that can drop other supporting components.

## 8. Configuration Management and Security

Manual declaration does not mean placing credentials directly inside `@Bean` methods. Read API keys from environment variables, a secret manager, or a secure configuration source. Never put secrets into constructor literals, committed test code, logs, or exceptions.

Values suited for external configuration include:

- Provider API keys and endpoints.
- Default model names.
- Temperature, token limits, and appropriate options.
- Client-layer timeouts, retries, or connection limits if supported by the provider/API.
- Feature-specific default system prompts, if policy allows managing them via configuration.

Externalize only values that genuinely need to vary by environment. Do not turn every parameter into a property if doing so makes the application hard to understand or lets operators make unintended changes. Credentials should carry least-privilege access and be separated across development, test, and production environments.

## 9. Testing Bean Configuration

Manual configuration can be tested at multiple levels:

1. **Context tests:** start the Spring context with test configuration and verify expected beans are created and injected with the right qualifiers.
2. **Service unit tests:** mock `ChatClient` or an appropriate abstraction to verify the service sends requests and handles responses properly.
3. **Model tests:** use a fake/mock `ChatModel` to test prompt construction and `ChatResponse` handling without calling a real provider.
4. **Integration tests:** call the provider in a controlled environment to verify credentials, model ID, and options are actually accepted.

Integration tests require dedicated credentials, cost limits, and should not run by default in every build cycle if they depend on external services. Never log configuration values to prove a bean was created; inspect only bean types, bean names, or configuration status without exposing secrets.

## 10. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Unable to create `OpenAiApi` | Missing API key or invalid provider configuration. | Check environment variables and placeholders; never print keys to logs. |
| Unable to create `ChatModel` | Wrong API for the version, missing provider dependency, or invalid options. | Verify starter/BOM and builder API for the exact version. |
| `NoUniqueBeanDefinitionException` | Multiple `ChatModel` or `ChatClient` beans exist and injection does not specify a candidate. | Use `@Qualifier` or mark an appropriate `@Primary`. |
| Service uses the wrong model | Client was built from a different bean than intended. | Name beans by function and inject qualifiers explicitly. |
| Duplicate beans from auto-configuration | Both manual configuration and starter create beans, or back-off condition did not trigger as expected. | Inspect the condition report and clarify whether the bean belongs to the application or starter. |
| Model rejects or errors on call | Credentials, model ID, permissions, or provider limits do not match. | Check provider configuration and handle exceptions at the model-calling layer. |

## 11. Checklist Before Using Manual ChatModel and ChatClient

- [ ] Provider starter and builder APIs match the project's Spring AI version.
- [ ] `ChatModel` is declared as a bean and receives configuration from external sources.
- [ ] `ChatClient` is built from the intended `ChatModel`.
- [ ] Default system prompts contain no per-request private data.
- [ ] Beans have clear names and qualifiers when the application uses multiple models/clients.
- [ ] Auto-configuration has been checked to prevent duplicate beans or wrong injection.
- [ ] API keys never appear in source code, committed config files, or logs.
- [ ] Default options and per-request options are appropriately constrained.
- [ ] Context, service, and integration tests are in place at the required levels.

Manually declaring `ChatModel` and `ChatClient` gives an application explicit control over model construction, default options, and per-feature dependencies. When combining bean configuration, qualifiers, and externalized configuration consistently, Spring Boot applications can structure multiple AI flows in a way that is easier to maintain, test, and operate.
