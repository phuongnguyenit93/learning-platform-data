# Enabling, Disabling, or Overriding Auto-Configuration When Needed

Spring Boot automatically creates many beans based on dependencies on the classpath, application configuration, and beans already declared. Spring AI leverages this mechanism to configure models, providers, and supporting components. Thanks to auto-configuration, an application can start calling models without manually instantiating every object from scratch.

When the application needs finer control, you can exclude an auto-configuration, enable features conditionally, or provide your own beans to override the default configuration. This lesson explains how those options work and how to inspect the actual beans in the Spring context.

After this lesson, you will be able to:

- Understand how auto-configuration is triggered in Spring Boot and Spring AI.
- Enable configuration via starters and required conditions.
- Exclude an auto-configuration via annotations or application properties.
- Replace `ChatModel` or `ChatClient` with application-managed beans.
- Enable or disable the application's AI integration based on properties or profiles.
- Diagnose why a configuration was applied or skipped.

## 1. How Does Auto-Configuration Work?

Spring Boot registers auto-configuration classes declared by libraries on the classpath. Each class can define beans based on conditions. Common conditions include:

| Condition | Meaning |
|---|---|
| `@ConditionalOnClass` | Applies only when required classes or libraries are on the classpath. |
| `@ConditionalOnMissingBean` | Creates the default bean only when no matching bean exists in the context yet. |
| `@ConditionalOnBean` | Applies only when a dependent bean already exists. |
| `@ConditionalOnProperty` | Applies only when a property has a value matching the condition. |
| `@ConditionalOnWebApplication` | Applies only for the matching web application type. |

Spring AI typically provides auto-configuration through provider starters. When a starter is in the dependency graph, its corresponding configuration classes are evaluated. Whether a bean is actually created depends on those conditions, properties, and beans declared by the application.

In a typical Spring Boot application, `@SpringBootApplication` already includes `@EnableAutoConfiguration`. You do not need to add this annotation again just to enable Spring AI.

Overview flow:

~~~mermaid
flowchart TD
    A["Application starts"] --> B["Read auto-configurations on classpath"]
    B --> C["Evaluate conditions"]
    C --> D{"Conditions met?"}
    D -->|No| E["Skip that configuration"]
    D -->|Yes| F{"User bean exists?"}
    F -->|Yes and config uses MissingBean| G["Keep user bean"]
    F -->|No| H["Register default bean"]
    G --> I["Spring ApplicationContext"]
    H --> I
    E --> I
~~~

Auto-configuration is conditional configuration, not a fixed set of beans created unconditionally. Understanding the conditions of the configuration you use is the first step before excluding or replacing it.

## 2. Enabling Spring AI Auto-Configuration

### 2.1. Adding the Right Starter

A starter brings the provider's required libraries onto the classpath and lets Spring Boot evaluate the corresponding auto-configuration. The example below illustrates a Maven application using the OpenAI model starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
~~~

The dependency version is managed by the Spring AI BOM configured in the project. Starter names can change across release lines; use the exact artifact for your chosen Spring AI version.

With Gradle, declare the corresponding dependency in your build configuration:

~~~kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

Add starters only for providers the application actually uses. A starter alone does not guarantee the model is ready to call; the application still needs credentials, model names, and required provider properties.

### 2.2. Configuring the Provider

Configuration is usually placed in `application.yml` or an environment-specific configuration source:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

This example illustrates the property structure for a provider; check the exact property names against the documentation for your chosen Spring AI and starter version. Place API keys in environment variables or a secret manager, never writing real keys into committed configuration files.

When the starter, classpath, and configuration are valid, auto-configuration can create `ChatModel` and supporting beans. After startup, you can inject the `ChatClient.Builder` provided by Spring AI:

~~~java
@Service
public class AssistantService {

    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
~~~

If the bean does not appear, inspect resolved dependencies, provider configuration, properties, and the condition evaluation report before adding beans manually.

## 3. Disabling an Auto-Configuration

There are several ways to exclude auto-configurations. Exclude only the specific class needed, because a configuration may supply multiple beans that other parts of the application depend on.

### 3.1. Using `exclude` in `@SpringBootApplication`

When the auto-configuration class is on the compile classpath, you can reference it directly:

~~~java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration;

@SpringBootApplication(
    exclude = DataSourceAutoConfiguration.class
)
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
~~~

The example above excludes `DataSourceAutoConfiguration` to illustrate the Spring Boot mechanism. For Spring AI, identify the exact auto-configuration class for the feature/provider you want to disable from the condition report or documentation for your version, then place it in the `exclude` list.

### 3.2. Using `excludeName`

If you do not want a direct class reference, exclude by fully qualified name:

~~~java
@SpringBootApplication(
    excludeName = "fully.qualified.AutoConfigurationClassName"
)
public class Application {
}
~~~

The string `fully.qualified.AutoConfigurationClassName` is an illustrative placeholder, not a class name you can use verbatim. Replace it with the exact fully qualified class name of the auto-configuration to exclude. Using `excludeName` is helpful when selection varies by environment or when avoiding a compile-time reference to that class.

### 3.3. Using an Application Property

You can configure the exclusion list in `application.yml`:

~~~yaml
spring:
  autoconfigure:
    exclude:
      - fully.qualified.AutoConfigurationClassName
~~~

Or pass the property at runtime:

~~~bash
java -jar app.jar --spring.autoconfigure.exclude=fully.qualified.AutoConfigurationClassName
~~~

The class name in the example is still a placeholder and must be replaced with the real auto-configuration class name. This property is useful when varying exclusions by profile or deployment environment without editing source code.

Profile-specific configuration example:

~~~yaml
# application-test.yml
spring:
  autoconfigure:
    exclude:
      - fully.qualified.AutoConfigurationClassName
~~~

Do not exclude a Spring AI class just because a default bean name seems confusing. First inspect which beans are created and whether that configuration supports `@ConditionalOnMissingBean` so the application can supply a replacement bean.

## 4. Replacing Default Beans with Application Configuration

A common way to customize auto-configuration is to declare your own bean. Many Spring Boot/Spring AI configurations use `@ConditionalOnMissingBean`; if the application already provides a matching bean, the default bean will not be created.

Example declaring an application-managed `ChatModel`:

~~~java
@Configuration
public class CustomAiConfiguration {

    @Bean
    ChatModel customChatModel(ProviderSdkClient providerClient) {
        return new CustomProviderChatModel(providerClient);
    }
}
~~~

`ProviderSdkClient` and `CustomProviderChatModel` in the example are illustrative types representing an application adapter. In a real project, the adapter must implement the `ChatModel` contract for the Spring AI version in use and translate requests/responses to and from the provider API.

When the provider's auto-configuration has `@ConditionalOnMissingBean(ChatModel.class)`, the application's `ChatModel` bean can cause the default configuration to back off. However, do not assume every auto-configuration uses identical conditions. Check the exact configuration's conditions before relying on back-off behavior.

Declare the `@Bean` method's return type as the abstraction the configuration checks for, such as `ChatModel`, rather than only a narrow concrete implementation type. This helps condition evaluation detect the bean properly during configuration registration.

### 4.1. Customizing ChatClient

If you want to use the configured model while applying a custom system prompt or default options, construct a `ChatClient` yourself:

~~~java
@Configuration
public class AssistantClientConfiguration {

    @Bean
    ChatClient assistantChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
            .defaultSystem("""
                You are a technical assistant.
                Answer clearly in English.
                If data is missing, state the limitation clearly.
                """)
            .build();
    }
}
~~~

The bean above creates a client with custom defaults based on the injected `ChatModel`. If the application still injects the auto-configured `ChatClient.Builder` elsewhere, defining a `ChatClient` bean does not necessarily replace that builder. Decide clearly which component serves as the shared entry point and inject the intended bean consistently.

### 4.2. Having Multiple ChatModels

If the application uses multiple providers, declare named beans and inject with `@Qualifier` to select the model explicitly:

~~~java
@Configuration
public class MultiModelConfiguration {

    @Bean("supportChatClient")
    ChatClient supportChatClient(
            @Qualifier("supportChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }

    @Bean("internalChatClient")
    ChatClient internalChatClient(
            @Qualifier("internalChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }
}
~~~

This example assumes two beans, `supportChatModel` and `internalChatModel`, have been configured from two providers or two distinct model configurations. If multiple beans of the same type exist and injection does not specify which bean, Spring may fail with an ambiguous candidate error. You can use `@Qualifier` at injection sites or `@Primary` to designate a default, but use `@Primary` only when there is genuinely one clear default model.

## 5. Enabling or Disabling AI Integration by Property

Sometimes an application still needs provider dependencies in the build while only enabling AI features in certain environments. You can attach a condition to application-owned configuration:

~~~java
@Configuration
@ConditionalOnProperty(
    prefix = "app.ai",
    name = "enabled",
    havingValue = "true",
    matchIfMissing = false
)
public class ApplicationAiFeatureConfiguration {

    @Bean
    AssistantService assistantService(ChatClient.Builder builder) {
        return new AssistantService(builder.build());
    }
}
~~~

In `application.yml`:

~~~yaml
app:
  ai:
    enabled: false
~~~

When the property is `false` or omitted, the configuration above does not register `AssistantService`. When `app.ai.enabled=true` is set, the bean is created provided the required dependencies also exist.

This condition only toggles application-defined integration components. It does not automatically disable all Spring AI auto-configurations or stop starters from creating model beans. If your goal is not to initialize a provider in a given environment, consider omitting the starter from that environment's runtime or excluding the specific provider auto-configuration after verifying the impact.

This can be combined with profiles:

~~~yaml
# application-dev.yml
app:
  ai:
    enabled: true
~~~

~~~yaml
# application-test.yml
app:
  ai:
    enabled: false
~~~

For tests, another option is providing a fake/mock bean in place of a real model so tests never call external services. This lets you test business flows without API keys or provider costs.

## 6. Spring AI-Specific Properties and Version Differences

Spring AI provides properties to configure providers, models, options, and certain client features. Property names, defaults, and auto-configuration toggle support can vary by version.

Do not guess an enable/disable property merely from a bean name or from an example belonging to another release. Before adding a property as an auto-configuration switch:

1. Check the reference documentation for the exact Spring AI version in your project.
2. Confirm whether the property actually controls the auto-configuration you want to disable or only changes bean behavior.
3. Verify default values and how the property interacts with other starters.
4. Run the application with the setting enabled and disabled to observe beans in the context.

If no dedicated property is documented for that purpose, use Spring Boot mechanisms such as `spring.autoconfigure.exclude` or supply a custom bean with appropriate conditions.

## 7. Inspecting Which Auto-Configurations Were Applied

When a bean appears or is missing unexpectedly, inspect the condition evaluation report.

### 7.1. Enabling the Debug Report

Run the application with the `--debug` flag:

~~~bash
java -jar app.jar --debug
~~~

Spring Boot prints a report of matching and non-matching auto-configurations. Locate the relevant configuration class name, then read why its conditions passed or failed. This report helps determine:

- Whether required classes are on the classpath.
- Whether properties have the expected values.
- Whether dependent beans already exist.
- Whether an application-declared bean caused the default configuration to back off.
- Whether the configuration was explicitly excluded.

You can set the log level to DEBUG for the auto-configuration package while investigating, then disable or lower it afterward if logs become too noisy.

### 7.2. Actuator Conditions Endpoint

If the application uses Spring Boot Actuator, the `conditions` endpoint provides condition details at runtime. Example endpoint exposure configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,conditions
~~~

This endpoint can reveal class names, properties, and application structure. Expose it only in development environments or protect it with proper authentication and authorization; never expose diagnostic endpoints publicly on the Internet.

### 7.3. Inspecting Beans in the ApplicationContext

You can check the count and names of beans by type:

~~~java
Map<String, ChatModel> models =
    applicationContext.getBeansOfType(ChatModel.class);

models.forEach((name, model) ->
    log.info("ChatModel bean registered: {}", name)
);
~~~

In real environments, avoid logging prompt contents, API keys, or user data when inspecting configuration. Bean names and types are usually sufficient to confirm context structure.

## 8. Testing Toggled and Overridden Configurations

Configuration tests help catch dependency or property changes that unexpectedly remove beans. You can use `@SpringBootTest` with different properties or `ApplicationContextRunner` to test configuration in isolation.

Example testing an application-managed feature:

~~~java
@SpringBootTest(properties = "app.ai.enabled=false")
class AiFeatureDisabledTest {

    @Autowired
    ApplicationContext context;

    @Test
    void assistantServiceIsNotRegistered() {
        assertThat(context.getBeansOfType(AssistantService.class))
            .isEmpty();
    }
}
~~~

When overriding a model, assert that the custom bean is selected and no unexpected default model exists. If the application intentionally runs multiple models, verify all expected beans and confirm each `ChatClient` receives the right model via qualifiers.

Key scenarios to include in your test suite:

| Scenario | Expected Verification |
|---|---|
| Valid starter and properties | Required model/client beans are registered. |
| Application feature disabled | Application-level AI service is not registered. |
| Custom bean supplied | Conditional auto-configuration backs off as expected. |
| Provider auto-configuration excluded | Beans from that config are absent; unrelated beans still work. |
| Multiple ChatModels present | Qualifiers select the right model for each client. |
| Missing API key or required config | Application reports a clear config error or skips initializing the provider as designed. |

You do not need to call a real provider for every context test. Use mocks or fake beans for configuration tests; reserve separate integration tests for verifying provider connectivity and API behavior.

## 9. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Missing `ChatModel` bean | Missing starter, invalid properties, excluded auto-configuration, or missing classpath condition | Inspect dependency graph, provider config, and condition report |
| Multiple `ChatModel` beans and ambiguous injection | Multiple providers or multiple model configs register beans | Use `@Qualifier` or `@Primary` deliberately |
| Default bean still appears after adding custom bean | Auto-configuration does not use `@ConditionalOnMissingBean` for that type, or custom bean is not component-scanned | Read configuration conditions, check package scanning, and inspect condition report |
| Error when using `excludeName` | Wrong class name or not an excludable auto-configuration | Copy the exact fully qualified name from the report for your version |
| Service disabled but provider still initializes | Only app feature flag was disabled; starter still triggers model auto-configuration | Exclude the specific provider auto-configuration or adjust runtime dependencies per environment |
| Tests behave differently from production | Different profiles, environment variables, property sources, or runtime dependencies | Compare loaded configuration and dependency graphs across environments |

Avoid enabling global bean overriding just to hide duplicate bean errors. When two beans share a name or role, decide which bean should exist and adjust conditions, bean names, or qualifiers accordingly.

## 10. Hands-On Exercise

Create a Spring Boot application using a Spring AI provider and complete these steps:

1. Add the starter and configure the provider using environment variables.
2. Verify that `ChatModel` and `ChatClient.Builder` are auto-configured.
3. Create a custom `ChatClient` bean with a default system prompt for an assistant.
4. Add an `app.ai.enabled` property to toggle the application's AI service.
5. Write tests covering both property states.
6. Create an alternative or mock model configuration, then confirm the default bean backs off if the auto-configuration supports that condition.
7. Run the application with `--debug`, locate the relevant conditions, and document why the configuration was applied.
8. Try excluding an auto-configuration in the test profile and confirm the affected beans change as expected.

The outcome should be clear enable/disable configuration, inspectable bean selection, and tests verifying `ApplicationContext` behavior.

## 11. Key Takeaways

- Starters bring libraries onto the classpath; auto-configuration creates beans only when matching conditions are met.
- `@SpringBootApplication` already includes `@EnableAutoConfiguration`.
- Configurations can be excluded using `exclude`, `excludeName`, or `spring.autoconfigure.exclude`.
- Custom beans can make default configurations back off when auto-configuration uses conditions like `@ConditionalOnMissingBean`.
- Use `@Qualifier` when multiple `ChatModel` beans exist and each `ChatClient` needs a specific model.
- `@ConditionalOnProperty` is well-suited to toggling application-owned AI services; it does not automatically disable all provider auto-configurations.
- Use `--debug`, Actuator conditions, and `ApplicationContext` inspection to verify which configurations actually took effect.
- Spring AI-specific auto-configuration class names and properties depend on version; always verify against the release in use.
