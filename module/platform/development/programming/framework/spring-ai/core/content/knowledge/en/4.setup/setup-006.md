# Creating ChatClient from the Spring-Provided ChatClient.Builder

`ChatClient` is the fluent API that Spring Boot services commonly use to build prompts, send requests to a chat model, and retrieve results. In a Spring AI application with proper Spring Boot configuration, the provider integration creates the `ChatModel` bean, while Spring AI auto-configuration provides `ChatClient.Builder` so the application can construct a `ChatClient`.

The initialization workflow typically involves three steps: adding the provider starter, configuring connection details, and injecting `ChatClient.Builder` wherever the client needs to be built. After calling `build()`, the application can retain `ChatClient` in a service or register it as a shared bean. Understanding auto-configuration conditions, builder lifecycle, and model selection helps avoid missing-bean errors, wrong providers, or repeatedly recreating clients on every request.

## 1. Distinguish Between Builder and ChatClient

`ChatClient.Builder` is the configuration object used to construct a `ChatClient`. The builder lets you set defaults such as system instructions, advisors, or chat options before finalizing client creation.

`ChatClient` is the object the application uses when handling individual requests. From the client, a service starts a new prompt, adds messages, and chooses how to receive the output:

```java
ChatClient chatClient = builder
    .defaultSystem("You are a technical assistant, answer in English.")
    .build();

String answer = chatClient.prompt()
    .user("What is ChatClient in Spring AI used for?")
    .call()
    .content();
```

The builder belongs to the configuration and initialization phase. `ChatClient` belongs to the runtime usage phase. Typically, the application builds the client once when constructing the service or initializing the Spring context, then reuses that client across multiple requests. Each request starts an isolated prompt via `chatClient.prompt()`.

## 2. Conditions for Spring to Provide ChatClient.Builder

Auto-configuration only activates when the application has all required components:

1. The application runs on Spring Boot with compatible Spring AI dependencies.
2. The classpath contains a chat provider starter or integration.
3. The provider is configured so Spring can create a `ChatModel` bean.
4. Spring AI auto-configuration is not excluded and required beans do not conflict.

The provider starter typically registers connection configuration, the chat model, and supporting components. When the Spring context has a suitable `ChatModel`, Spring AI can auto-configure `ChatClient.Builder` backed by that model.

Adding `spring-ai-core` alone is usually not enough to connect to an external AI service. Core provides abstractions; the provider integration supplies the concrete implementation and connection configuration.

### 2.1. Add the Provider Dependency

Example using Maven and the OpenAI provider in a Spring AI line that uses model starters:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

`spring-ai.version` must point to the Spring AI version chosen by the project. The BOM ensures Spring AI artifacts share a compatible release version. Starter names and dependency layouts may differ in older Spring AI lines; follow the documentation for the exact version in use and do not mix old starters with new artifacts.

If using another provider, replace the OpenAI starter with the corresponding starter. Add only the providers genuinely needed so multiple model configurations do not compete in the Spring context.

### 2.2. Configure Connection Details

Example OpenAI configuration in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

The properties above are specific to the OpenAI provider. Other providers may use different property names, endpoints, authentication mechanisms, and model configurations. Put the API key in an environment variable or secret manager; never write secret values directly into committed config files.

When the application starts, Spring Boot reads the configuration, creates the required provider beans, and exposes `ChatModel`. From there, Spring AI auto-configuration can create `ChatClient.Builder` for injection.

## 3. Inject ChatClient.Builder and Build the Client in a Service

The simplest approach is injecting `ChatClient.Builder` via the constructor, setting defaults, and calling `build()`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class DocumentationAssistant {
    private final ChatClient chatClient;

    public DocumentationAssistant(ChatClient.Builder builder) {
        this.chatClient = builder
            .defaultSystem("You are a technical documentation assistant. "
                + "Answer in English, clearly and with examples when needed.")
            .build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Spring resolves the constructor parameter from the application context. The service does not need to instantiate a provider client or manage the API key directly. `ChatClient.Builder` is already pre-configured with the `ChatModel` selected by auto-configuration.

`defaultSystem(...)` sets the default system instruction for prompts created from this client. Because this instruction applies broadly, keep it at the level of general role and guidelines for the client. Data that varies per user or per request should be passed in the respective prompt.

In modern Spring AI releases, the `ChatClient.Builder` bean is provided with prototype scope so each injection point receives its own builder instance. This allows each service to customize its builder as needed before building the client. Check the documentation for your exact version if the project uses an older release.

## 4. Register ChatClient as a Shared Bean

When multiple services need the same client with unified default configuration, you can expose a `ChatClient` bean in a configuration class:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient documentationChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("You are an internal documentation assistant. "
                + "Answer only based on the provided context.")
            .build();
    }
}
```

Service using the created bean:

```java
@Service
public class DocumentationService {
    private final ChatClient chatClient;

    public DocumentationService(ChatClient documentationChatClient) {
        this.chatClient = documentationChatClient;
    }

    public String summarize(String document) {
        return chatClient.prompt()
            .user("Summarize the following document:\n" + document)
            .call()
            .content();
    }
}
```

If the application has multiple `ChatClient` beans, use `@Qualifier` to specify which bean to inject:

```java
public DocumentationService(
        @Qualifier("documentationChatClient") ChatClient chatClient) {
    this.chatClient = chatClient;
}
```

The default bean name generated by a `@Bean` method is the method name—in this example, `documentationChatClient`. Using meaningful bean names aligned with business purpose makes configuration and testing easier.

Choosing between injecting the builder or injecting a client bean depends on usage scope. If the client serves only one service, building it directly in the constructor is sufficient. If multiple services share the same configuration, registering a bean in a `@Configuration` class centralizes management and avoids configuration duplication.

## 5. Default Configuration on the Builder

The builder supports setting defaults so prompts built from the client behave consistently. Common options include:

| Configuration group | Purpose |
| --- | --- |
| Default system message | Defines role, language, tone, and general constraints |
| Default user message | Supplies a default prompt template when appropriate for the task |
| Default advisors | Adds pre/post call processing, conversation management, or context retrieval |
| Default chat options | Selects model or generation parameters supported by the provider |
| Default tools | Declares tools the client is permitted to invoke, if supported by the version and provider |

Example setting a shared system message:

```java
ChatClient chatClient = builder
    .defaultSystem("You are a technical support assistant. "
        + "Do not fabricate information that is not in the context.")
    .build();
```

When per-request adjustments are needed, you can supply instructions and content inside the prompt:

```java
String answer = chatClient.prompt()
    .system("For this question, present the answer in three steps.")
    .user("Guide me through creating a REST controller in Spring Boot.")
    .call()
    .content();
```

Rules for merging or overriding defaults with per-request values depend on the specific API. Verify the override or append behavior of your version with tests. Never place user data, access tokens, or private information into the client's default configuration.

## 6. Create Multiple ChatClients for Different Purposes

An application may need assistants with distinct roles, such as a documentation assistant, a customer support assistant, or an analytics assistant. You can create multiple `ChatClient` instances from the same auto-configured builder while applying different system messages and advisors:

```java
@Configuration
public class AssistantClientsConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("You are a customer support assistant. "
                + "Answer politely and concisely.")
            .build();
    }

    @Bean
    ChatClient engineeringChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("You are a Spring technical assistant. "
                + "Explain accurately and include Java examples when appropriate.")
            .build();
    }
}
```

The clients above use the model that the builder receives from auto-configuration, each with its own default instruction. When injecting, use `@Qualifier("supportChatClient")` or `@Qualifier("engineeringChatClient")` to select the right client.

If you need to bind each client to different models or providers, inject the corresponding `ChatModel` explicitly and create the client from that model:

```java
@Bean
ChatClient internalChatClient(
        @Qualifier("internalChatModel") ChatModel chatModel) {
    return ChatClient.builder(chatModel)
        .defaultSystem("You are an internal document processing assistant.")
        .build();
}
```

For this to work, the application must define a `ChatModel` bean with the matching qualifier. Model beans can be created via separate provider configurations or suitable implementations. Do not assume that adding two provider starters automatically creates two uniquely named model beans as you intend.

If Spring cannot pick a single `ChatModel` for auto-configuration, resolve the ambiguity through explicit bean configuration, `@Primary`, `@Qualifier`, or creating clients directly from designated models. Avoid relying on bean initialization order.

## 7. Lifecycle and Reuse

An appropriate structure for a Spring Boot application is:

1. Spring Boot initializes the application context.
2. Provider auto-configuration creates `ChatModel` from the starter and configuration properties.
3. Spring AI provides `ChatClient.Builder` backed by that model.
4. The service or configuration class receives the builder and calls `build()`.
5. `ChatClient` is stored in an application bean and reused across requests.
6. Each request calls `prompt()` to create an isolated prompt configuration chain.

There is no need to call `builder.build()` on every request. Repeatedly constructing clients offers no lifecycle benefit and scatters configuration, making it harder to control. Build in the constructor or `@Bean` method, then store the client in a `final` field.

The builder is a mutable configuration object prior to building. Do not share a single builder being mutated concurrently across requests. Once built, `ChatClient` is used to start prompts; do not embed single-user state inside shared client defaults. Conversation history and per-session data must be passed through an appropriate conversation management mechanism.

## 8. Testing ChatClient Initialization

Initialization tests should verify that the Spring context provides the builder/client and that the service receives the expected bean. You do not need to send live model requests just to prove `build()` succeeds.

Cases worth including in the test suite:

- The application context starts with the provider starter and test configuration.
- The `ChatClient.Builder` bean exists when a matching `ChatModel` is present.
- The service constructs `ChatClient` and can invoke `prompt()`.
- The client applies the expected default system message and configuration.
- When multiple clients exist, qualifiers map to the right bean.
- When multiple `ChatModel` beans are used, the application binds the right model to each client.

In unit tests, mock `ChatModel` or a wrapping service interface to avoid network calls. In context tests, provide a mock/stub model in a test configuration to verify bean wiring without a real API key. Integration tests against live providers should be isolated, use test-environment credentials, and cap call counts to control costs.

For example, service unit tests can focus on the business contract: the prompt contains the user's question, the service extracts content from the response, and errors are handled as expected. Mock setup for `ChatModel` or `ChatClient` must match the API and Spring Boot/Spring AI version in use.

## 9. Common Errors When Injecting Builder

| Symptom | Common cause | How to resolve |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for `ChatClient.Builder` | Missing provider starter, no `ChatModel`, or auto-configuration excluded | Check dependencies, provider configuration, and auto-configuration conditions |
| Cannot create `ChatModel` | Missing API key, wrong endpoint/model, or invalid provider configuration | Check provider properties and environment variables |
| Multiple `ChatModel` beans cause ambiguous injection | Spring does not know which model to choose | Use `@Primary`, `@Qualifier`, or build the client from an explicit model |
| Services unexpectedly share or get wrong default instructions | Shared client configuration or improper builder reuse | Create dedicated client beans per role and inject with qualifiers |
| Application starts but model calls fail | Invalid credentials, network, quota, or model ID | Check sanitized logs, endpoint, permissions, and provider status |
| `NoSuchMethodError` or `ClassNotFoundException` | Mismatched Spring AI artifact versions or incompatible starter | Use a unified BOM and inspect the dependency tree |

Distinguish bean initialization errors from provider call errors. Initialization errors typically surface while creating the Spring context; model call errors may appear only when the first request is dispatched externally.

## 10. Security and Environment-Specific Configuration

API keys must be managed via environment variables, a secret manager, or the platform's secret store. Never commit keys into `application.yml`, write keys into logs, or place keys inside system messages or user prompts.

Separate environment configurations using profiles or external configuration sources. For example, development, staging, and production may use different endpoints, models, timeouts, and cost limits. When creating multiple clients, share only truly common defaults; data policies and access controls must remain bound to the appropriate business service or client.

Do not put sensitive data into `defaultSystem` because default instructions can apply to every request made by that client. User data must be scoped by session and authorization checks to prevent cross-conversation leaks. Logs should capture status, model, latency, and correlation IDs; prompt/response payloads should be masked or omitted if they contain private data.

## 11. Setup Workflow for a New Project

When adding Spring AI to a Spring Boot application, you can follow this sequence:

1. Choose a provider based on model capabilities, cost, latency, data policy, and required features.
2. Select a Spring AI version compatible with Spring Boot and import the BOM to manage artifact versions.
3. Add the appropriate provider starter and configure the API key via environment variables or a secret manager.
4. Start the context and confirm the provider creates a `ChatModel` bean.
5. Inject `ChatClient.Builder`, configure required defaults, and call `build()`.
6. Register the client as a bean if shared across services; use clear names and qualifiers when multiple clients exist.
7. Write unit/context tests to verify initialization and configuration; run controlled integration tests before deployment.

When errors happen, identify whether the failure occurs during context creation, client creation, or request execution. These three stages have different root causes and fixes. A clean structure makes it easy to swap providers, add new clients, and govern AI behavior without tangling business services.

## 12. References

- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): initializing `ChatClient`, using `ChatClient.Builder`, default configuration, and making calls.
- [Spring AI Reference — Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): role of `ChatModel` and chat model abstractions.
- [Spring AI Reference — Getting Started](https://docs.spring.io/spring-ai/reference/getting-started.html): dependencies, starters, and Spring AI application configuration.

APIs, starter names, and configuration properties depend on the Spring AI version. When applying them to a project, cross-check the documentation for the exact dependency and provider versions in use.
