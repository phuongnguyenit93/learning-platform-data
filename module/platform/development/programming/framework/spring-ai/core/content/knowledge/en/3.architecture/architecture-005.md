# Starters, Auto-Configuration, and Bean Management

## Learning Objectives

After this lesson, you will be able to:

- Explain what components a Spring AI starter provides to a Spring Boot application.
- Describe how Spring Boot auto-configures provider beans based on the classpath, properties, and existing beans.
- Configure a provider using dependencies and externalized configuration.
- Inject, customize, and replace `ChatModel`, `ChatClient.Builder`, or `ChatClient` through Spring IoC.
- Identify common issues when using multiple providers, multiple beans of the same type, or missing configuration.

## 1. Integration Architecture Overview

Spring AI Core provides shared APIs for applications to work with AI models. To connect these APIs to a specific provider, the application needs integration libraries, connection configuration, and properly initialized Java objects. Spring Boot and Spring IoC handle most of that wiring work.

You can view the architecture in layers:

| Layer | Responsibility |
| --- | --- |
| Spring Boot application | Contains business logic, controllers, services, and application-specific configuration. |
| Spring AI Core | Provides abstractions such as `ChatModel`, `Prompt`, `ChatResponse`, and the `ChatClient` API. |
| Provider integration | Converts Spring AI requests into the provider's request format, calls the endpoint, and maps responses back to shared abstractions. |
| Spring Boot starter and auto-configuration | Brings required dependencies into the application and automatically registers beans when conditions match. |
| AI provider / model | Performs inference and returns generated content along with available metadata. |

Starters make declaring integrations convenient; auto-configuration creates default setups; Spring IoC manages lifecycles and delivers beans where they are used. These three mechanisms work together while each retains a distinct role.

## 2. What Is a Spring AI Starter?

In the Spring Boot ecosystem, a **starter** is a dependency packaging a set of commonly used libraries for a specific capability. Instead of manually picking every foundational library, adapter, and HTTP library, the application declares the starter corresponding to the provider it needs.

For example, if an application wants to call models via OpenAI, it can add the OpenAI model starter. A provider starter typically brings in:

- Classes integrating the provider with Spring AI abstractions.
- Dependencies required to build requests, call the service, and parse responses.
- Auto-configuration classes along with metadata so Spring Boot can discover them.
- Provider-specific configuration and property classes.

A starter is not the AI model itself, nor does it contain the application's API key. It provides the integration code so the application can connect to the service once configured.

### Declaring Dependencies with Maven

The example below uses Spring AI dependency management so Spring AI artifacts align on compatible versions. Replace `${spring-ai.version}` with the Spring AI version compatible with the Spring Boot version in your project.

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

Starter names may differ across Spring AI release lines. Check artifact names and compatibility matrices in the documentation matching your project's version, and avoid mixing Spring AI artifacts from different versions.

If you want to use another provider, the application selects the corresponding integration starter, such as Anthropic or Ollama. Each starter has its own set of properties and connection requirements. Only include the providers genuinely needed so the classpath stays clean and avoids redundant configuration.

## 3. Configuring a Provider via application.yml

After adding a starter, the application needs to supply connection details and model selection. Spring Boot supports externalized configuration, meaning configuration values can be loaded from configuration files, environment variables, or the deployment environment's configuration management system.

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

`OPENAI_API_KEY` and `OPENAI_CHAT_MODEL` are environment variables supplied by the runtime environment. The model name must be a model that the configured account and endpoint are authorized to use. You can provide a default value for the model name if deployment policy permits, but never place real API keys in source code or commit them to a repository.

Specific properties depend on the provider and starter version. The example above illustrates the configuration structure for OpenAI; do not copy property names verbatim to another provider. Check the reference documentation for the provider in use when configuring endpoints, timeouts, model options, or additional authentication details.

Spring Boot binds properties into auto-configuration classes. When a required value is missing or malformed, the application may fail to start or fail on the first call, depending on when the component validates that value.

## 4. How Does Spring Boot Auto-Configuration Work?

**Auto-configuration** is the mechanism by which Spring Boot automatically registers configurations and beans based on known conditions. Applications typically enable this mechanism via `@SpringBootApplication`, an annotation that includes `@EnableAutoConfiguration`.

Spring AI auto-configuration generally evaluates the following condition groups:

1. **Classpath:** whether the provider's dependencies are present. If the required integration classes are missing, that provider's configuration is typically not applied.
2. **Configuration properties:** whether values such as API key, endpoint, or model options are declared and satisfy the configuration's conditions.
3. **Existing beans:** whether the application has already declared the corresponding bean itself. Many default configurations use conditions like `@ConditionalOnMissingBean` to yield to application-supplied beans.
4. **Other environment conditions:** configuration may depend on application type, available classes, or other conditions declared in auto-configuration.

When conditions match, auto-configuration registers provider integration beans. Depending on version and provider, those beans may include a `ChatModel` implementation, model options configuration, connection clients, and a `ChatClient.Builder` wired to the configured model.

The diagram below illustrates the high-level flow:

```mermaid
flowchart TD
    A[Spring Boot application starts] --> B[Read classpath and configuration]
    B --> C{Provider starter present?}
    C -- No --> D[Skip that provider's auto-config]
    C -- Yes --> E[Evaluate configuration conditions]
    E --> F{Matching custom bean exists?}
    F -- Yes --> G[Use application bean per matching condition]
    F -- No --> H[Register default provider bean]
    G --> I[Spring IoC completes ApplicationContext]
    H --> I
    I --> J[Inject beans into services]
    J --> K[Invoke model during business processing]
```

Auto-configuration reduces repetitive configuration boilerplate without taking away the application's control. When customization is needed, the application can declare its own beans or adjust supported properties.

## 5. How Do Beans and Spring IoC Manage Objects?

In Spring, a **bean** is an object created, configured, and lifecycle-managed by the Spring IoC container. Instead of a service manually instantiating every dependency with `new`, the service declares its dependencies via its constructor and the container supplies the matching objects.

For example, a service needing `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProductDescriptionService {

    private final ChatClient chatClient;

    public ProductDescriptionService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String describe(String productName) {
        return chatClient.prompt()
                .system("Write a concise product description based on the provided information.")
                .user("Product name: " + productName)
                .call()
                .content();
    }
}
```

In the example, `ProductDescriptionService` is registered via `@Service`. Spring locates a bean matching `ChatClient.Builder` in the ApplicationContext and passes it into the constructor when creating the service. The builder is typically provided by Spring AI auto-configuration when a corresponding chat model and matching configuration conditions exist.

Constructor injection offers several benefits:

- Dependencies are explicitly visible in the constructor signature.
- `final` fields prevent dependencies from being accidentally replaced after initialization.
- Services can be instantiated in unit tests by passing a fake or mock dependency.
- Applications catch missing dependencies or unresolvable multiple-bean ambiguities early.

### Lifecycle and Scope

By default, Spring beans have `singleton` scope: one instance managed per ApplicationContext. When multiple services inject the same singleton bean, the container typically supplies that same instance. Spring also has other scopes such as `prototype`, `request`, or `session` in applicable environments.

Client and service components that do not hold per-request state are generally well-suited for singleton registration. Data that varies per invocation should be passed via method parameters rather than stored in shared fields. Check each implementation's documentation before managing state yourself or sharing objects that may not be thread-safe under concurrent use.

## 6. Registering ChatClient as a Dedicated Bean

If multiple services need the same default setup, the application can create a `ChatClient` bean in a `@Configuration` class. Services then receive the pre-configured client directly instead of calling `builder.build()` themselves.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient productChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("You help the e-commerce team write product content.")
                .build();
    }
}
```

Services can inject this `ChatClient` bean via constructor. This approach centralizes default configuration, names clients by business purpose, and keeps services cleaner. Depending on the Spring AI version, builder methods may vary; use the API of the version declared in your project.

When the application has only one matching `ChatClient` bean, it can be injected by type. When multiple clients exist, explicitly indicate which bean to use with `@Qualifier`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class ProductCopyService {

    private final ChatClient chatClient;

    public ProductCopyService(
            @Qualifier("productChatClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }
}
```

The name in `@Qualifier` must match the registered bean name. You can use `@Primary` to designate a default bean when multiple candidates of the same type exist, though `@Qualifier` usually expresses intent more clearly at the injection point.

## 7. Customizing or Replacing Default Beans

Auto-configuration is designed to provide sensible defaults. When an application needs custom model or client construction, it can declare beans in `@Configuration`. Some Spring Boot configurations use `@ConditionalOnMissingBean` and therefore will not create a default bean of the same type when an application-provided bean already exists.

General example of creating a client from an existing `ChatModel` in the context:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CustomChatClientConfiguration {

    @Bean
    ChatClient internalKnowledgeClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel).build();
    }
}
```

This snippet assumes the ApplicationContext has exactly one matching `ChatModel` bean to inject. If multiple models exist, specify the model with `@Qualifier` or a clearly named configuration. Additionally, declaring a custom bean may cause parts of corresponding auto-configuration to back off; check the exact conditions of the Spring AI version in use.

Do not declare replacement beans just to duplicate default configuration. Customize only when there is a specific requirement such as using a custom endpoint, applying custom retry or timeout policies, selecting models per business case, or integrating a custom `ChatModel` implementation.

## 8. When an Application Uses Multiple Providers or Multiple ChatModels

An application may need multiple models for different purposes, such as one model handling customer support conversations and another summarizing documents. In that case, each model must be managed with a clear identifier.

Principles to apply:

- Choose separate starters and configurations for each provider to be used.
- Give beans meaningful business names or names reflecting the provider/model.
- Use `@Qualifier` on constructors to select the exact bean to inject.
- If you want one candidate injected by default, consider `@Primary` and document the reason clearly.
- Create `ChatClient` instances bound to the desired `ChatModel` when clients serving different tasks are needed.
- Do not assume all providers support the same parameters, model options, or context window limits.

For example, two services can inject two different client beans:

```java
public SupportService(
        @Qualifier("supportChatClient") ChatClient supportChatClient) {
    this.chatClient = supportChatClient;
}

public SummarizationService(
        @Qualifier("summaryChatClient") ChatClient summaryChatClient) {
    this.chatClient = summaryChatClient;
}
```

These are constructor signature excerpts illustrating bean selection. The `supportChatClient` and `summaryChatClient` beans must be declared in application configuration and bound to their respective models. When setting up multiple providers, check auto-configuration conditions to avoid accidentally causing one provider to back off because a bean of the same type was already created.

## 9. Monitoring and Diagnosing Auto-Configuration

When the application fails to create the expected bean, inspect in order:

1. **Dependencies:** is the starter on the runtime classpath? Is the Spring AI version compatible with Spring Boot and other dependencies?
2. **Configuration:** are property names right for the provider? Are environment variables passed to the application process?
3. **Auto-configuration conditions:** is the provider configuration applied? Is any class or property condition unsatisfied?
4. **Beans in context:** has the application declared a bean of the same type causing auto-configuration to back off? Are there multiple beans making constructor injection ambiguous?
5. **Provider connectivity:** are the endpoint, credentials, model access permissions, and service limits valid?

Spring Boot can provide an auto-configuration conditions report when debug mode is enabled at startup. This report helps identify which configurations were applied or excluded and why. Application logs should also be checked to distinguish context startup errors from errors occurring when sending requests to the provider.

Some common scenarios:

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Unable to inject `ChatModel` | Missing starter, unsatisfied auto-configuration conditions, or incorrect provider config. | Check dependencies, properties, and the condition report. |
| Unable to inject `ChatClient.Builder` | No matching chat model available or builder auto-configuration not activated. | Check the `ChatModel` bean and Spring AI configuration. |
| `NoUniqueBeanDefinitionException` | Multiple beans of the same type exist without a clear selection. | Apply `@Qualifier` or `@Primary` appropriately. |
| Application fails to start due to missing API key | Required environment variable or property has not been provided. | Check environment configuration without printing secrets to logs. |
| Context starts but model call fails | Wrong endpoint, credentials, model, access permissions, or network/service error. | Check error response, connection settings, and provider status. |

Do not enable sensitive logging or log requests/responses containing private data solely for diagnosis. If configuration needs to be observed, log only the provider name, model name, and necessary status; mask API keys, authentication tokens, and user data.

## 10. Testing Configuration and Services

Services can be tested at two levels:

- **Unit tests:** construct the service with a fake or mock `ChatClient` to test application processing logic without calling a real provider.
- **Context tests:** start an ApplicationContext with matching configuration to verify beans are registered and injected properly. Test configurations or mock beans can be used for dependencies that do not need network access.

Testing real provider auto-configuration integration requires managing credentials and costs. In standard pipelines, prefer network-independent tests; tests calling real providers should run intentionally with securely managed credentials.

When testing multiple providers, verify services receive the right bean via qualifiers. A successfully started context does not prove the API key is valid, the model is authorized, or real requests will always succeed; those conditions must be verified at the appropriate integration layer.

## 11. Key Takeaways

Starters bring provider integration dependencies into the application. Spring Boot auto-configuration evaluates the classpath, properties, and existing beans to register default configurations. Spring IoC creates and manages beans, then injects them into services via constructors or other dependency injection mechanisms.

With Spring AI, provider starters supply the application with a `ChatModel` implementation and supporting components. `ChatClient.Builder` can be provided by auto-configuration to build clients. When customization is needed, the application declares its own beans, uses `@Qualifier` or `@Primary` to disambiguate multiple candidates, and checks auto-configuration conditions before replacing default setups.

## Self-Check Questions

1. Which part of provider integration does a Spring AI starter solve?
2. What main conditions does auto-configuration rely on to register beans?
3. Why can declaring a custom bean prevent the default auto-configuration bean from being created?
4. When two `ChatClient` beans exist, how does a service select the right bean?
5. Why is a successfully started ApplicationContext not enough to prove that provider calls will succeed?
