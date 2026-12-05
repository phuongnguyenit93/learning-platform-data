# Multiple Models

## Building Dedicated ChatClients per Model

A Spring AI application can use multiple chat models for different purposes: a fast model for simple questions, a high-reasoning model for complex analysis, a multimodal model for images, or a fallback provider when the primary service experiences an outage. Each model may require its own system instructions, options, advisors, limits, and data policies.

A `ChatClient` is bound to a single `ChatModel` upon creation. Therefore, a clean organization is to create one `ChatClient` bean per model or per model usage profile, assign stable bean names, and inject them with `@Qualifier`. The application layer selects a client according to a server-determined use case. Client selection should not rely on an arbitrary model ID string sent by the user.

```mermaid
flowchart TD
    A[Business Service] --> B[Model Routing Policy]
    B --> C{Task type}
    C -->|Quick question| D[fastChatClient]
    C -->|Deep analysis| E[reasoningChatClient]
    C -->|Images / media| F[visionChatClient]
    D --> G[ChatModel provider A]
    E --> H[ChatModel provider B]
    F --> I[ChatModel provider C]
    G --> J[Normalized response]
    H --> J
    I --> J
```

### 1. One ChatClient Bound to One ChatModel

`ChatClient` is the fluent API at the application layer; `ChatModel` is the abstraction that executes requests to the model. When calling `ChatClient.builder(chatModel)` or `ChatClient.create(chatModel)`, the created client uses the passed-in model.

This has an important consequence: `.options(...)` can override options or the model ID within the configured provider/model scope, but it cannot switch a `ChatClient` to a different provider on its own. To call Anthropic instead of OpenAI, the application must have an Anthropic `ChatModel` and a `ChatClient` built from that model.

Having a dedicated client per model makes it easy to:

- Configure different default system prompts.
- Apply advisors and tool sets suited to each task.
- Set separate model options, token limits, and timeouts.
- Track provider/model usage clearly in logs and metrics.
- Switch or fall back between models at the routing layer.
- Test each configuration independently.

### 2. Multiple ChatClients Sharing One ChatModel

Multiple providers are not always needed. You can create multiple clients from the same model with different defaults. Spring Boot auto-configuration provides a prototype-scoped `ChatClient.Builder`; each injection point receives a fresh builder to construct an independent client.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientProfiles {

    @Bean("supportChatClient")
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("You are a customer support assistant. Answer concisely and politely.")
            .build();
    }

    @Bean("analysisChatClient")
    ChatClient analysisChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("You are a technical analysis assistant. State assumptions and reasoning clearly.")
            .build();
    }
}
```

Both beans share the default model while having distinct roles and system instructions. Because the builder is prototype-scoped, calling `.build()` for the second client does not mutate the first client's configuration.

If each client needs separate options, set `.defaultOptions(...)` on the respective builder. Those options must be supported by the model attached to the builder. If the default model is OpenAI, do not pass `AnthropicChatOptions` into that client expecting the framework to switch providers automatically.

### 3. Creating Dedicated ChatClients for ChatModels from Different Providers

When an application uses multiple model types, inject each concrete model and build its corresponding client. The example below illustrates two providers: OpenAI and Anthropic.

In Spring AI 2.1.x, if you want to preserve `ChatClientBuilderCustomizer` beans and observability configurations registered by Spring Boot auto-configuration, use `ChatClientBuilderConfigurer` to configure builders created from individual models:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.anthropic.AnthropicChatModel;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.client.advisor.observation.AdvisorObservationConvention;
import org.springframework.ai.chat.client.observation.ChatClientObservationConvention;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.model.chat.client.autoconfigure.ChatClientBuilderConfigurer;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
public class MultiModelChatClientConfiguration {

    @Bean("openAiChatClient")
    @Primary
    ChatClient openAiChatClient(
            OpenAiChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> observationRegistry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolAdvisorBuilder) {
        return buildClient(model, configurer, observationRegistry,
            clientConvention, advisorConvention, toolAdvisorBuilder);
    }

    @Bean("anthropicChatClient")
    ChatClient anthropicChatClient(
            AnthropicChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> observationRegistry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolAdvisorBuilder) {
        return buildClient(model, configurer, observationRegistry,
            clientConvention, advisorConvention, toolAdvisorBuilder);
    }

    private ChatClient buildClient(
            ChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> observationRegistry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolAdvisorBuilder) {

        ChatClient.Builder builder = ChatClient.builder(
            model,
            observationRegistry.getIfUnique(() -> ObservationRegistry.NOOP),
            clientConvention.getIfUnique(),
            advisorConvention.getIfUnique(),
            toolAdvisorBuilder.getIfAvailable()
        );

        return configurer.configure(builder).build();
    }
}
```

This example uses the `ChatClient.builder(...)` overload that accepts an observation registry, conventions, and a tool advisor builder. `ChatClientBuilderConfigurer` applies customizers and configuration matching auto-configuration to that builder. This is the right approach when you need multiple models while retaining application-wide instrumentation and customizers.

The `OpenAiChatModel` and `AnthropicChatModel` beans must be created by their respective starters and provider configurations. If the application manually defines multiple beans of the same concrete type, use `@Qualifier` on parameters instead of injecting purely by type. Package names and overloads should match the Spring AI release in use.

#### Multiple OpenAI-Compatible Endpoints

Another common case is multiple services implementing the OpenAI-compatible protocol. You can use the same `OpenAiChatModel` implementation while configuring distinct `baseUrl`, API key, and model values for each endpoint. The example below illustrates a Groq endpoint and an OpenAI endpoint:

```java
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.ai.chat.client.ChatClient;

OpenAiChatModel groqModel = OpenAiChatModel.builder()
    .options(OpenAiChatOptions.builder()
        .baseUrl("https://api.groq.com/openai/v1")
        .apiKey(groqApiKey)
        .model("openai/gpt-oss-120b")
        .build())
    .build();

OpenAiChatModel openAiModel = OpenAiChatModel.builder()
    .options(OpenAiChatOptions.builder()
        .baseUrl("https://api.openai.com/v1")
        .apiKey(openAiApiKey)
        .model("gpt-5.4-mini")
        .build())
    .build();

ChatClient groqClient = ChatClient.builder(groqModel).build();
ChatClient openAiClient = ChatClient.builder(openAiModel).build();
```

`groqApiKey` and `openAiApiKey` must come from a secret store or environment variables. Model IDs are illustrative; replace them with models authorized on your endpoint. Sharing a protocol does not guarantee all models support the same options, tool calling, JSON Schema, or multimodality. If observability and `ChatClientBuilderCustomizer` are required, apply the configurer as shown in the previous example to manually created builders.

### 4. Why Is ChatClientBuilderConfigurer Needed?

A shorter way to write this is:

```java
ChatClient openAiClient = ChatClient.builder(openAiChatModel).build();
ChatClient anthropicClient = ChatClient.builder(anthropicChatModel).build();
```

This creates clients bound to the right models, but a builder created directly via `ChatClient.builder(model)` does not automatically pass through the Spring Boot auto-configured builder. As a result, `ChatClientBuilderCustomizer` beans and observability wiring may not be applied.

When the application does not need those customizers or instrumentation, the direct builder is simpler. For Spring Boot applications that require consistent metrics/tracing, use `ChatClientBuilderConfigurer` as shown earlier to apply registered customizations.

Do not duplicate customizer lists or Micrometer setup across every bean manually. Let a shared configurer apply those rules so new clients follow the same operational policies.

### 5. Handling Multiple ChatModel and ChatClient Beans

When multiple `ChatModel` beans exist in the ApplicationContext, injecting by type `ChatModel` can become ambiguous. Likewise, injecting by type `ChatClient` is ambiguous if multiple client beans exist.

Practical rules:

- Use `@Qualifier("openAiChatClient")` or `@Qualifier("anthropicChatClient")` when injecting a specific client.
- Use `@Primary` on the default client if the application has multiple `ChatClient` beans and some injection points omit qualifiers.
- If the auto-configured `ChatClient.Builder` needs a default `ChatModel` when multiple models exist, mark the default model `@Primary` or configure custom builders yourself.
- Do not rely on implicit bean names when the application uses multiple providers.

Example of explicit injection:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class TranslationService {

    private final ChatClient openAiChatClient;
    private final ChatClient anthropicChatClient;

    public TranslationService(
            @Qualifier("openAiChatClient") ChatClient openAiChatClient,
            @Qualifier("anthropicChatClient") ChatClient anthropicChatClient) {
        this.openAiChatClient = openAiChatClient;
        this.anthropicChatClient = anthropicChatClient;
    }
}
```

`@Primary` helps Spring pick a bean when injection is by type alone; `@Qualifier` expresses the exact bean required by the use case. For critical services, prefer qualifiers so the provider choice is immediately visible in the constructor.

### 6. Configuring Providers and Credentials

Each `ChatModel` needs its own configuration for provider, endpoint, credentials, and model/deployment. Example configuring OpenAI and Anthropic using environment variables:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: gpt-4.1-mini
          temperature: 0.2
    anthropic:
      api-key: ${ANTHROPIC_API_KEY}
      chat:
        options:
          model: claude-sonnet-4-6
          temperature: 0.2
```

This YAML snippet illustrates commonly used provider property names; verify exact keys against your starter and release. Whether multiple providers can be auto-configured simultaneously depends on the model selection mechanism and auto-configuration conditions of your Spring AI version. If only one provider is auto-configured into a `ChatModel`, define the other model via explicit bean configuration or adjust auto-configuration settings according to the official guide.

Never commit API keys into the repository. Use a secret manager or deployment environment variables. If two providers have different data retention policies or processing regions, routing must check data classification before selecting a client.

### 7. Setting Separate Defaults for Each ChatClient

Each client can have its own system instructions, options, and advisors. Example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenAiChatClientProfiles {

    @Bean("fastChatClient")
    ChatClient fastChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Answer concisely, prioritizing direct information.")
            .defaultOptions(OpenAiChatOptions.builder()
                .model("gpt-4.1-mini")
                .temperature(0.2)
                .build())
            .build();
    }

    @Bean("reasoningChatClient")
    ChatClient reasoningChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Analyze carefully, stating assumptions and limitations of conclusions.")
            .defaultOptions(OpenAiChatOptions.builder()
                .model("gpt-5.4")
                .build())
            .build();
    }
}
```

This example shows two profiles using the same OpenAI provider and the same options type. Model IDs are illustrative; replace them with models authorized and supported in your account. If two clients use two different providers, create each client from its corresponding `ChatModel` rather than sharing `OpenAiChatOptions`.

Options set on `ChatClient.Builder` establish defaults for the client. A request can override certain values via `.options(...)`; `ChatClient` merges request delta options with the model/client defaults. When calling `ChatModel.call(Prompt)` directly, option rules differ: options on `Prompt` may replace the model's defaults entirely. Because this guide focuses on `ChatClient`, use the request options builder matching the provider bound to that client.

### 8. Routing Requests to the Right Client

Do not let controllers pick beans by passing arbitrary bean names or model IDs. Create a routing policy at the application layer:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

public enum AiTask {
    QUICK_REPLY,
    COMPLEX_ANALYSIS,
    TRANSLATION
}

@Service
public class AiClientRouter {

    private final ChatClient fastChatClient;
    private final ChatClient reasoningChatClient;
    private final ChatClient translationChatClient;

    public AiClientRouter(
            @Qualifier("fastChatClient") ChatClient fastChatClient,
            @Qualifier("reasoningChatClient") ChatClient reasoningChatClient,
            @Qualifier("translationChatClient") ChatClient translationChatClient) {
        this.fastChatClient = fastChatClient;
        this.reasoningChatClient = reasoningChatClient;
        this.translationChatClient = translationChatClient;
    }

    public ChatClient forTask(AiTask task) {
        return switch (task) {
            case QUICK_REPLY -> fastChatClient;
            case COMPLEX_ANALYSIS -> reasoningChatClient;
            case TRANSLATION -> translationChatClient;
        };
    }
}
```

Business services invoke the router with an `AiTask` determined on the server after classifying the use case. If a client sends a preference such as "prefer a quick answer", the application may factor that preference into the policy, but it must check allowlists, permissions, and budgets before choosing.

### 9. Using the Router in a Business Service

Example service selecting a client by task type and returning the result:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ExplanationService {

    private final AiClientRouter router;

    public ExplanationService(AiClientRouter router) {
        this.router = router;
    }

    public String explain(String question, AiTask task) {
        ChatClient client = router.forTask(task);

        return client.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

In production use cases, the service must still validate the question, verify permissions, and include only necessary data in the prompt. The router only selects the appropriate client/model; it does not replace domain services or authorization.

### 10. Configuring Advisors and Tool Sets per Client

Each client can use a different advisor chain:

- A customer support client may use session context and retrieval from policy documents.
- An internal analysis client may use guardrails, structured output validation, and metrics.
- A coding assistant client may have a tool set restricted by user permissions.
- A sensitive-data client may be restricted to an approved provider or dedicated endpoint.

Example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.context.annotation.Bean;

@Bean("policyChatClient")
ChatClient policyChatClient(
        ChatClient.Builder builder,
        QuestionAnswerAdvisor policyAdvisor,
        TimingAdvisor timingAdvisor) {
    return builder
        .defaultAdvisors(policyAdvisor, timingAdvisor)
        .defaultSystem("Answer policy questions based on the retrieved sources.")
        .build();
}
```

Only register advisors that fit the client. If a client does not need retrieval, do not add vector search merely because the application already has a `VectorStore`. Tool sets must also be permission-checked on the server; giving a client a tool does not mean every user is authorized to execute it.

### 11. Fallback Between ChatClients

Having multiple clients lets the application switch to a backup model when the primary provider is unavailable. Fallback should be implemented at the routing or gateway/service layer, where full context about task type, data, and retry policy is available.

A fallback policy should define:

1. Which errors trigger a provider switch: for example, timeouts or transient rate limits.
2. Which errors must not trigger fallback: invalid inputs, invalid credentials, non-existent model IDs, or unauthorized users.
3. Whether the backup client supports the same modalities, tools, schemas, and context window.
4. Whether the backup provider is approved for the same data classification and storage region.
5. Maximum retry attempts, backoff, timeouts, and cost limits.
6. How to avoid duplicating business side effects when the first call timed out but the provider may have already processed the request.

Do not retry indefinitely inside an advisor or router. For tasks with side effects, the model call should only propose an action; the service/tool must check idempotency and current state before executing.

### 12. A/B Testing and Model Comparison

You can route a percentage of requests to different clients to evaluate quality, latency, and cost. Keep comparison conditions consistent:

- Use the same prompt set or versioned evaluation dataset.
- Hold system instructions and input structure constant when the goal is comparing models.
- Record model/provider, options, duration, usage, and prompt version.
- Do not send user data into experimental cohorts unless permitted by policy.
- Do not let experiment results automatically alter critical decisions without acceptance criteria.

LLM outputs are not completely deterministic. Evaluation should rely on multiple samples and measurable quality criteria rather than a single pair of answers. If two clients use different advisors or system prompts, record those differences to avoid falsely attributing every difference to the model.

### 13. Observability and Cost per Client

When running multiple clients, metrics must distinguish providers and models. You should record:

| Field | Purpose |
| --- | --- |
| Client bean or task name | Identifies which client the use case selected |
| Provider and model ID | Identifies the model that actually processed the request |
| Prompt version / advisor chain | Explains how configuration affected the result |
| Latency and errors | Compares latency, timeouts, rate limits, and availability |
| Token usage | Estimates cost when the provider returns usage metadata |
| Fallback count | Tracks how often client switching occurred |
| Output validation | Tracks outputs passing schema validation or needing review |

Do not log API keys, sensitive prompts, or full responses just to distinguish models. Use correlation IDs, model names, and sanitized metrics. If a provider does not return usage metadata, mark it as missing data rather than recording `0`.

### 14. Testing Multi-Model Configurations

Separate tests for routing, Spring wiring, and provider calls:

| Test Type | What to Verify |
| --- | --- |
| Router unit test | Each `AiTask` selects the expected client bean |
| Service unit test | The service validates input/permissions before calling the selected client |
| Spring context test | All beans have unique names; qualifiers and `@Primary` resolve injections accurately |
| Builder/configurer test | Clients created from specific models still receive configured customizers and observability |
| Provider integration test | Each client calls the intended provider/model and receives an appropriate response |
| Fallback test | Only permitted errors trigger the backup client; retry limits are respected |
| Security test | Sensitive data is never routed to unapproved providers |

Example router unit test mocking clients and verifying the returned instance:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import static org.junit.jupiter.api.Assertions.assertSame;

@ExtendWith(MockitoExtension.class)
class AiClientRouterTests {

    @Mock ChatClient fastChatClient;
    @Mock ChatClient reasoningChatClient;
    @Mock ChatClient translationChatClient;

    @Test
    void selectsReasoningClientForComplexAnalysis() {
        AiClientRouter router = new AiClientRouter(
            fastChatClient, reasoningChatClient, translationChatClient);

        assertSame(reasoningChatClient, router.forTask(AiTask.COMPLEX_ANALYSIS));
    }
}
```

Integration tests against real providers need caps on request count, timeouts, and budget. Do not assert exact full-text responses since models vary in wording; instead check the selected client/model, response structure, and business conditions.

### 15. Common Pitfalls

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| `NoUniqueBeanDefinitionException` for `ChatModel` | Multiple model beans exist without primary or qualifier | Specify `@Primary`, `@Qualifier`, or separate builders |
| `NoUniqueBeanDefinitionException` for `ChatClient` | Multiple clients exist and injection is by type only | Inject with qualifier names; mark primary if a sensible default exists |
| Client uses the wrong provider | Client created from default model instead of target model | Build the bean from the provider-specific `ChatModel` |
| Missing metrics/customizers | `ChatClient.builder(model)` used directly without configurer | Use `ChatClientBuilderConfigurer` when auto-config behavior is needed |
| Model ID rejected | Wrong ID, deployment name, or unauthorized model | Verify provider configuration and allowlist |
| Fallback to model lacking image/tool/schema support | Only checked whether provider is reachable | Verify backup model capabilities before retrying |
| Unexpected cost spike | Unbounded routing or retries | Enforce policies, timeouts, concurrency limits, and budgets |
| Data sent to wrong provider | Routing based solely on latency/price | Check data classification and processing region before selecting a client |

### 16. Checklist Before Creating Multiple ChatClients

- [ ] Each `ChatClient` is bound to the right `ChatModel`.
- [ ] Beans have clear names and are injected with `@Qualifier`.
- [ ] Injection ambiguity is resolved using qualifiers/primary.
- [ ] Where observability and customizers must be preserved, `ChatClientBuilderConfigurer` is used.
- [ ] System prompts, options, advisors, and tool sets fit each client.
- [ ] Provider credentials come from a secret store or environment variables.
- [ ] Routing is server-controlled by task/policy, not arbitrary model IDs.
- [ ] Fallback runs only for eligible errors and compatible backup models.
- [ ] Data policies permit the chosen provider to process the request.
- [ ] Metrics accurately record client, provider, model, and fallback.
- [ ] Routing unit tests and context/integration tests exist for each client.

### References

- [Spring AI 2.1.0 — Working with Multiple Chat Models](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/chatclient/multiple-models.html) (snapshot page documenting stable version 2.1.0)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

### Summary

Create a dedicated `ChatClient` per `ChatModel` to lock down the provider, model, and configuration for each use case. Multiple clients can share one model while having different system prompts/advisors; when using multiple providers, build each client from its corresponding model and inject via `@Qualifier`. In Spring Boot, use `ChatClientBuilderConfigurer` when manually created clients need to preserve customizers and observability. Routing, fallback, and A/B testing belong at the application layer, backed by allowlists, capability checks, data policies, cost limits, and dedicated tests.
