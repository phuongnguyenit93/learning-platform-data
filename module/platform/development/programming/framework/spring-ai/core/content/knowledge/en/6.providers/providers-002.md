# Connecting to OpenAI via Spring AI Integration

Spring AI lets a Spring Boot application call OpenAI chat models through a dedicated integration. The OpenAI starter provides auto-configuration and a `ChatModel` implementation; the application can use `ChatClient` to build prompts and receive results through a Java API. This integration lets business code focus on the task at hand, while credentials, model selection, and connection settings are managed in deployment configuration.

This lesson focuses on the direct OpenAI API. Azure OpenAI is a separate service with its own configuration, typically using a resource endpoint and a deployment name; you should not use Azure configuration in place of standard OpenAI configuration.

## 1. Integration architecture

A request from the application flows through the following components:

```mermaid
flowchart LR
    A[Spring Boot service] --> B[ChatClient]
    B --> C[Spring AI ChatModel]
    C --> D[OpenAI integration]
    D --> E[OpenAI API]
    E --> F[Selected model]
    F --> E --> D --> C --> B --> A
```

- **Spring Boot application** checks permissions, prepares data, and decides how to use the result.
- **`ChatClient`** provides a fluent API to combine system messages, user messages, prompt templates, options, and result extraction.
- **`ChatModel`** is the chat model invocation abstraction in Spring AI.
- **OpenAI integration** converts Spring AI payloads into requests supported by the OpenAI API, sends requests with authentication credentials, and maps responses back to Java types.
- **OpenAI model** processes the prompt and generates output according to the capabilities, limits, and parameters of the selected model.

Spring AI does not bundle OpenAI models inside the application. The application needs network connectivity to the API, valid authentication credentials, and permission to use the corresponding model.

## 2. Adding dependencies

With Maven, manage the Spring AI version through a BOM compatible with your project's Spring Boot version, then add the OpenAI starter:

```xml
<properties>
    <spring-ai.version>YOUR_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
</properties>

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

`YOUR_COMPATIBLE_SPRING_AI_VERSION` is a placeholder you should replace with your chosen Spring AI version that is compatible with your project's Spring Boot version. Avoid mixing different starter versions or specifying an explicit starter version when already using the BOM. When upgrading, check the compatibility matrix and migration guide for the target version.

The starter brings in the required libraries and auto-configuration. When configured properly, Spring Boot can create the OpenAI `ChatModel` and `ChatClient.Builder` for bean injection.

## 3. Configuring the API key and model

An OpenAI API key is a secret used to authenticate requests. Store the key in an environment variable or your runtime environment's secret manager. Example `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.2
```

In this example:

- `spring.ai.openai.api-key` reads its value from the `OPENAI_API_KEY` environment variable.
- `spring.ai.openai.chat.options.model` selects the chat model. `gpt-4o-mini` is only an example value; replace it with a model ID available to your project and account.
- `temperature` is an option controlling content generation behavior. Supported values and ranges depend on the model/API.

If the environment variable is not set, the application may fail to start or fail to execute requests depending on the configuration and version. Validate required configuration at deployment time rather than waiting until a user triggers an AI feature.

You can set environment variables in your shell before running the application. PowerShell example:

```powershell
$env:OPENAI_API_KEY = "<your-api-key>"
$env:OPENAI_CHAT_MODEL = "gpt-4o-mini"
```

Bash example:

```bash
export OPENAI_API_KEY="<your-api-key>"
export OPENAI_CHAT_MODEL="gpt-4o-mini"
```

Replace placeholders with values provisioned through your secret management process. Never put real keys in Git, sample configuration files, logs, screenshots, or browser-side JavaScript code. If a key is exposed, revoke it and create a new one according to the provider's procedure.

### Customizing the endpoint

In some environments, the application may need an OpenAI-compatible endpoint provided by an internal proxy or gateway. Spring AI has a base URL configuration property for the OpenAI integration; only change the endpoint when that gateway supports the protocol and paths used by the starter. A custom endpoint does not remove requirements around authentication, access permissions, or data policies. Do not use OpenAI's endpoint property to configure Azure OpenAI; Azure has its own starter and configuration structure.

## 4. Creating ChatClient and calling the model

Once the starter is configured, you can create a `ChatClient` bean from the builder provided by Spring AI:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OpenAiConfiguration {

    @Bean
    ChatClient openAiChatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

The builder is auto-configured based on the `ChatModel` present in the application context. If the application has only one default chat configuration, that bean can be injected into a service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
class ProductDescriptionService {

    private final ChatClient chatClient;

    ProductDescriptionService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String describe(String productName, String productFacts) {
        return chatClient.prompt()
                .system("You write clear product descriptions, using only the facts provided.")
                .user(user -> user.text("Write a description for the product {name}. Facts: {facts}")
                        .param("name", productName)
                        .param("facts", productFacts))
                .call()
                .content();
    }
}
```

This example uses a template in the user message to separate the phrasing from product data. Input data still needs to be validated, and only fields permitted to be shared with the provider should be included in the prompt. The returned content is model-generated text; the service must validate the result before storing or displaying it according to business rules.

### Calling ChatModel directly

When you need finer control over `Prompt`, `ChatOptions`, or detailed metadata, you can inject `ChatModel`:

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
class OpenAiDirectService {

    private final ChatModel chatModel;

    OpenAiDirectService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    ChatResponse ask(String question) {
        Prompt prompt = new Prompt(new UserMessage(question));
        return chatModel.call(prompt);
    }
}
```

`ChatClient` is generally more convenient for application flows. Calling `ChatModel` directly is suitable when you need to operate at a lower abstraction level. Both use the integration configured in the Spring context.

## 5. Choosing models and options by task

Do not choose a model solely by name or price. Before adopting one, verify:

- Whether the model ID is available in your project/account and on the API endpoint being called.
- Whether the model supports required capabilities such as chat, streaming, tool calling, structured output, or multimodal inputs.
- Whether the context window, output limit, and quota are sufficient for expected prompt sizes.
- Whether quality on your application's actual language and data meets requirements.
- Whether input/output token cost, latency, and rate limits fit your budget.
- Whether data retention, processing policies, and service regions meet your organization's requirements.

Chat options such as temperature and token limits can be configured as defaults in YAML or overridden per request if supported by the API and model. Start with a minimal configuration, measure quality on a representative dataset, and adjust one parameter at a time. Changing parameters can affect diversity, output length, cost, and format adherence.

## 6. Streaming and structured output

### Streaming

When the UI needs to display answers incrementally, `ChatClient` can use streaming:

```java
Flux<String> responseStream = chatClient.prompt()
        .user(question)
        .stream()
        .content();
```

`Flux` is a Project Reactor type. The web layer can convert content chunks into Server-Sent Events or an appropriate streaming mechanism. Handle mid-stream errors, cancel the subscription when the client disconnects, and enforce time/length limits. Do not treat an incomplete chunk as a validated result.

### Structured output

If the application needs structured data, it can request mapping the result into a DTO:

```java
record ProductSummary(String title, String shortDescription, String category) {}

ProductSummary summary = chatClient.prompt()
        .user("Summarize the following product: " + productFacts)
        .call()
        .entity(ProductSummary.class);
```

This example illustrates using `entity()`; the converted result still needs validation. Check required fields, lengths, valid values, and factual accuracy. Structured output helps enforce formatting, not prove that the content is accurate or safe to act upon.

## 7. Error handling when calling the OpenAI API

Errors can arise from configuration, transport, usage limits, or content generation. Categorize them so you can respond appropriately:

| Error category | Possible causes | How to handle |
| --- | --- | --- |
| Authentication/authorization | Missing, invalid, revoked, or unauthorized API key | Check secrets and project permissions; do not repeatedly retry an invalid key |
| Invalid model | Model ID does not exist or is not authorized | Verify the model ID and account access permissions |
| Rate limit/quota | Sending too many requests or exceeding quota/budget | Throttle requests, queue, use backoff with jitter and bounded retries; check quota/billing |
| Timeout/network | Unstable connection or slow provider response | Set appropriate timeouts; use bounded retries if the request is safe to repeat |
| Provider 5xx | Temporary service outage | Use backoff, circuit breaker, or a tested fallback |
| Unsatisfactory output | Empty content, unparseable output, or rule violation | Inspect response, perform bounded retry, or request additional information |

Do not unconditionally retry every error. Retrying a content-generation request can produce a different result and incur extra costs. For tool callbacks with side effects such as creating an order or sending notifications, enforce idempotency and check execution state before retrying.

When returning errors from your application's API, send safe and user-friendly messages. Never expose stack traces, API keys, request headers, or sensitive provider details to end users. Internal logs should include a correlation ID and redacted error details.

## 8. Security and data management

When integrating OpenAI, control both credentials and outbound content:

1. Store API keys in a secret manager or protected environment variables; grant least-privilege permissions and rotate keys according to policy.
2. Call OpenAI only from a protected backend. Never embed API keys in web or mobile applications distributed to users.
3. Send only the data necessary for the task; strip credentials, personal data, or unnecessary internal information.
4. Set timeouts, prompt size limits, and rate limits at the application layer to control cost and abuse risk.
5. Treat responses as untrusted data; escape them when rendering, and validate them before writing to systems or executing tools.
6. Do not log raw prompts/responses unless there is an appropriate legal basis and retention policy.

Sending data to the provider must comply with your organization's data policies and applicable agreements. Do not assume all data sent to the API receives identical retention or processing treatment; check the terms and account configuration in use.

## 9. Testing and observability

### Testing

Unit tests for services should use a mock/fake `ChatModel` or appropriate dependency to verify how the application handles responses, empty content, and exceptions. You should not call the real API on every unit test run because that makes tests dependent on network access, credentials, quotas, and non-deterministic output.

Integration tests can call the real OpenAI API in a controlled pipeline or test environment. Use a dedicated test model/credential, cap request counts and cost, and assert on structure, constraints, or quality thresholds rather than exact string matches.

### Observability

Track provider, model, response time, status, retry count, and token usage when provided by the response. Attach the business request's correlation ID for tracing. Do not write API keys or full prompt payloads into standard logs.

## 10. Implementation checklist

- [ ] Spring AI version compatible with Spring Boot and the OpenAI starter are managed via the BOM.
- [ ] API key is provided through a secret manager or environment variable.
- [ ] Model ID has been verified against the actual account and endpoint.
- [ ] `ChatClient` or `ChatModel` is injected with the correct bean.
- [ ] Timeouts, rate limits, retries, and cost limits are defined.
- [ ] Outputs are validated before being used in business logic.
- [ ] Unit tests do not depend on the live API; integration tests are budget-capped.
- [ ] Logs and traces do not expose keys or sensitive data.

## 11. Self-check

1. Which starter provides the OpenAI integration for Spring AI, and what is the role of the BOM?
2. Why should the API key be supplied via environment variables or a secret manager?
3. How do `ChatClient` and `ChatModel` differ in their roles when calling OpenAI?
4. What is the `spring.ai.openai.chat.options.model` property used for?
5. Why can't direct OpenAI API configuration be used as-is for Azure OpenAI?
6. When receiving a rate limit or timeout error, what should the application consider before retrying?
7. Why does structured output still need validation in the business layer?

Once successfully integrated, a Spring Boot application can call OpenAI through Spring AI's abstractions, manage models and credentials via configuration, and control errors, data, costs, and output quality throughout the operational lifecycle.
