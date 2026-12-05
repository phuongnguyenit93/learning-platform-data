# Creating ChatClient with create, builder, or a Configured Bean

## Lesson Objectives

After this lesson, you will be able to:

- Explain the role of `ChatClient` and its relationship with `ChatModel`.
- Quickly create a client using `ChatClient.create(chatModel)`.
- Customize a client using `ChatClient.builder(chatModel)`.
- Declare `ChatClient` as a Spring bean and inject it into services.
- Choose the appropriate initialization approach when an application has one or multiple models/providers.
- Test client configuration and organize client usage in a Spring Boot application.

## What Does `ChatClient` Do?

`ChatClient` is Spring AI's high-level fluent API for building and sending requests to chat models. It lets applications compose system messages, user messages, parameters, options, advisors, and response-handling modes in a readable call chain.

`ChatClient` operates on top of a `ChatModel`. `ChatModel` is the abstraction representing a chat model configured through a provider; `ChatClient` offers a more convenient API for business code. Creating a `ChatClient` does not create a new model, does not train a model, and does not change the provider's capabilities.

Basic flow:

```mermaid
flowchart LR
    A[Spring Service] --> B[ChatClient]
    B --> C[ChatModel]
    C --> D[Provider Adapter]
    D --> E[Chat Model]
    E --> D --> C --> B --> A
```

Spring AI provides three common ways to initialize a client:

1. `ChatClient.create(chatModel)` creates a client with default configuration.
2. `ChatClient.builder(chatModel)` creates a builder for customization before calling `build()`.
3. Spring Boot provides an auto-configured `ChatClient.Builder`; the application uses that builder to declare a `ChatClient` bean and inject it into services.

## Preparing `ChatModel`

All ways of creating a client require a `ChatModel`. In a Spring Boot application, the provider starter and corresponding configuration usually allow Spring AI to auto-configure the model bean.

Example provider configuration in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

The API key and model ID are supplied from the runtime environment. Do not write real API keys in source code or committed configuration files. Property names and starter coordinates must match the Spring AI version in use.

Once the starter is validly configured, the application can inject `ChatModel`:

```java
@Service
public class ExampleService {

    private final ChatModel chatModel;

    public ExampleService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
```

In the following examples, `chatModel` is a Spring-managed bean configured for the chosen provider.

## Approach 1: Quick Creation with `ChatClient.create(...)`

When you only need a client using the default configuration of `ChatModel`, you can use the static method `ChatClient.create(chatModel)`:

```java
ChatClient chatClient = ChatClient.create(chatModel);
```

Then invoke the model:

```java
String answer = chatClient.prompt()
    .user("What is Spring AI ChatClient used for?")
    .call()
    .content();
```

`create(...)` is a concise way to obtain a `ChatClient` without customizing a builder. This approach fits small examples, quick experiments, or components that only need default client behavior.

You can declare a bean directly from `ChatModel`:

```java
@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatModel chatModel) {
        return ChatClient.create(chatModel);
    }
}
```

The bean is created when Spring initializes the application context and can be injected into multiple services. There is no need to create a new client for every HTTP request. Each invocation still builds its own prompt/request via `chatClient.prompt()`.

## Approach 2: Customizing with `ChatClient.builder(...)`

When you want to set default instructions or customize how the client behaves, use the builder:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultSystem("""
        You are a Java technical assistant.
        Reply in English, clearly and with short examples.
        If facts are missing, clearly state the limitation.
        """)
    .build();
```

The builder lets you configure the client before constructing the final instance. Common configuration methods include:

- `defaultSystem(...)`: default system message for prompts sent through the client.
- `defaultUser(...)`: default user message if the use case needs shared base content.
- `defaultOptions(...)`: default model/provider options supported by the adapter.
- `defaultAdvisors(...)`: default advisors if the application uses the advisor mechanism.

Exact APIs may vary by Spring AI version. Check the Javadoc for the release you are using before applying builder methods beyond the basic examples.

Once configured, calls can focus on the parts that vary per request:

```java
String answer = chatClient.prompt()
    .user("Explain dependency injection in Spring.")
    .call()
    .content();
```

The default system message is already configured on the client. A request can still add task-specific instructions when needed, though you should avoid contradictory instructions between defaults and the request.

## Approach 3: Using the Spring Boot Auto-Configured Builder

When using a Spring AI Spring Boot starter, auto-configuration typically provides a `ChatClient.Builder` backed by the configured `ChatModel`. The application can inject this builder into a `@Configuration` class and build a `ChatClient` bean.

```java
package com.example.springai.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("""
                You are a Java assistant.
                Reply in English and explain terminology before using it.
                """)
            .build();
    }
}
```

Here Spring creates and injects `ChatClient.Builder`; the application only configures its own defaults and calls `build()`. The `ChatClient` bean is then managed by Spring like any other bean.

Benefits of this approach:

- Leverages default configuration and integrations provided by Spring AI auto-configuration.
- Centralizes shared system messages, options, or advisors in one place.
- Injects the same client into multiple services without duplicating initialization code.
- Allows changing configuration per profile or application configuration.

`ChatClient.Builder` is auto-configured when starter conditions and related beans are satisfied. If the application has not added an appropriate starter, provider configuration is missing, or multiple `ChatModel` beans create ambiguity, the builder may not be created as expected. In that case, inspect the auto-configuration conditions and explicitly specify the model to use.

## Using `ChatClient` in a Service

Once the bean is declared, services simply inject `ChatClient`:

```java
package com.example.springai.service;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class JavaExplanationService {

    private final ChatClient chatClient;

    public JavaExplanationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String explain(String topic) {
        return chatClient.prompt()
            .user(user -> user
                .text("Explain {topic} for Java beginners.")
                .param("topic", topic))
            .call()
            .content();
    }
}
```

The service does not need to know the API key, endpoint, or how the provider dispatches requests. It only describes the content to send and how to retrieve the result. Model configuration is handled in the Spring configuration layer.

A controller can call the service and return the result via a REST API. Keep business logic in the service instead of creating `ChatClient` directly in the controller.

## Comparing the Three Initialization Approaches

| Approach | How It Is Written | Strengths | Best Used When |
|---|---|---|---|
| `ChatClient.create(chatModel)` | Creates the client directly with defaults. | Concise, readable, minimal setup. | Demos, experiments, or use cases not needing custom defaults. |
| `ChatClient.builder(chatModel)` | Creates a builder from the model and configures it. | Controls defaults before building. | Custom system messages, options, or advisors are needed. |
| Inject `ChatClient.Builder` and create a bean | Uses the builder auto-configured by Spring Boot. | DI integration, centralized configuration, and reuse. | Production Spring Boot apps where multiple services share a client. |

The three approaches are not mutually exclusive. For instance, you can use the static builder when you need a second client for another model while the default client remains declared as a bean. Choose the approach that matches the client's lifecycle and responsibility.

## When an Application Has Multiple Models or Providers

An application may use multiple models for different goals, such as a fast model for classification and another model for generating detailed explanations. When multiple `ChatModel` beans exist, injecting by type alone can fail because Spring does not know which bean to pick.

You can name beans and use `@Qualifier`:

```java
@Configuration
public class AiConfiguration {

    @Bean("classificationChatClient")
    ChatClient classificationChatClient(
        @Qualifier("classificationChatModel") ChatModel chatModel
    ) {
        return ChatClient.builder(chatModel)
            .defaultSystem("Classify the content according to the provided labels.")
            .build();
    }

    @Bean("explanationChatClient")
    ChatClient explanationChatClient(
        @Qualifier("explanationChatModel") ChatModel chatModel
    ) {
        return ChatClient.builder(chatModel)
            .defaultSystem("Provide technical explanations in English, with examples.")
            .build();
    }
}
```

The names `classificationChatModel` and `explanationChatModel` are examples of beans registered by the application. They must exist and be configured accordingly. `@Qualifier` explicitly identifies which bean to inject.

The service receives the right client:

```java
@Service
public class TicketService {

    private final ChatClient classificationClient;

    public TicketService(
        @Qualifier("classificationChatClient") ChatClient classificationClient
    ) {
        this.classificationClient = classificationClient;
    }
}
```

If there is a single primary `ChatModel`, `@Primary` can designate the default bean. However, for tasks requiring a specific model, `@Qualifier` states intent more clearly and avoids relying on implicit selection.

When using multiple models, verify each model's capabilities, cost, context window, modalities, structured output support, and data policies. Do not assume that two `ChatClient` instances sharing the same API imply identical model behavior or features.

## Lifecycle and Reuse Considerations

Typically, create `ChatClient` at application startup and reuse the bean across services. Creating a new client on every request usually brings no benefit when configuration does not change and scatters initialization logic.

The builder is meant for configuring the client before calling `build()`. Do not store per-user data on a shared builder or mutate global configuration while concurrent requests are running. Each request should create its own prompt, messages, and options using that request's validated data.

Default system messages are instructions sent to the model, not an authentication or authorization mechanism. API keys must be managed via a secret manager or environment variables; data access and tool execution permissions must be enforced on the backend.

## Testing `ChatClient` Configuration

Testing can be split into layers:

1. **Bean tests:** start an application context with test configuration and verify the `ChatClient` bean is created.
2. **Injection tests:** verify services receive the expected bean, especially when multiple clients exist and `@Qualifier` is used.
3. **Service unit tests:** replace the model-calling component with a mock/fake or mock `ChatClient` matching the version's API to test result and error handling.
4. **Provider integration tests:** call the real model under a dedicated profile using securely supplied secrets and bounded quotas.
5. **Default regression tests:** verify default system messages, models, and options remain accurate for each client after configuration changes.

There is no need to call the real provider in every unit test. Bean and dependency injection tests can run with appropriate test configurations. When evaluating generated content, do not compare response text verbatim as a constant because model output is non-deterministic; verify structure and business criteria instead.

## Common Errors

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `ChatClient.Builder` bean not found | Wrong starter, auto-configuration condition not met, or broken model configuration. | Check dependencies, properties, and startup logs. |
| Cannot inject `ChatModel` | Provider not configured or multiple beans exist without a primary candidate. | Check starter, API key, bean names, `@Primary`, and `@Qualifier`. |
| Multiple clients exist and service gets the wrong one | Injected by type without specifying the bean. | Use `@Qualifier` for role-specific clients. |
| Application starts but model calls fail | Invalid API key, model ID, quota, or endpoint. | Check configuration and provider error details; never log secrets. |
| A new client is created on every request | Initialization logic placed inside a controller or request method. | Move client configuration into `@Configuration` and reuse the bean. |

## Key Takeaways

- `ChatClient` is a high-level fluent API built on `ChatModel`.
- `ChatClient.create(chatModel)` quickly creates a client with default configuration.
- `ChatClient.builder(chatModel)` lets you configure defaults before calling `build()`.
- Spring Boot can provide an auto-configured `ChatClient.Builder`; the application uses it to build a `ChatClient` bean.
- Inject and reuse the bean in services; build a separate prompt for each request.
- When multiple models/clients exist, use bean names and `@Qualifier` to select the right component.
- Test bean creation, injection, and defaults separately; isolate provider integration tests from unit tests.
