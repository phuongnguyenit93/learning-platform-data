# Separating Technical Configuration from AI Business Logic

A Spring Boot application using Spring AI often has to make many technical decisions: which provider to connect to, which model to use, where to obtain credentials, how to set token limits, which HTTP client to send requests through, and how to handle timeouts. At the same time, the application also has business rules: which documents are permitted to be summarized, what language the summary needs, what content must be preserved, and what criteria the output must satisfy.

If these two groups of decisions are mixed into the same class, switching providers may force changes to business logic. Conversely, changing a business rule may inadvertently alter how models are connected or operational configuration. Spring AI provides abstractions such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse` to establish a clear boundary between the application and the model. This lesson explains how to place technical configuration at the appropriate layer, keep business rules in the application, and test the two parts independently.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish AI operational configuration from business rules for using AI.
- Organize Spring Boot configuration per environment without putting secrets into source code.
- Use `@ConfigurationProperties` to group and validate configuration.
- Place `ChatClient` and `ChatModel` in the integration layer while keeping the business layer dependent on application interfaces.
- Select providers/models via configuration or Spring wiring instead of hardcoding provider names in business logic.
- Test use cases with a fake port and test adapters with Spring AI/providers separately.

## 1. Two Different Groups of Decisions

### Technical Configuration

Technical configuration describes how the application connects to and operates the model. These values often vary by deployment environment, provider, model type, or operational requirements.

Examples:

- The provider and model currently in use.
- API key, endpoint, base URL, and authentication details.
- Connection timeout, read timeout, retries, concurrency limits, and rate limits.
- Output token limits, temperature, and content generation parameters.
- HTTP client configuration, proxy, TLS, connection pool, and telemetry.
- Feature flags enabling/disabling an adapter or integration feature per environment.

These values belong to application configuration or the infrastructure layer. They should not be scattered across controllers, business services, or entities.

### Business Logic Using AI

Business logic describes what problem the application wants to solve and what conditions the output must meet. These rules must remain consistent with the product, data, and organizational policies even if the provider or model changes.

Example for a document summarization feature:

- The user must have permission to view the document before requesting a summary.
- Only documents in a processable state may enter the use case.
- The summary must use the selected language and preserve key milestones.
- The output must have a length suited for the screen and document type.
- If the model omits a required field or returns invalid content, the application must reject or request reprocessing according to policy.

Rules such as access permissions, eligibility, pricing, order status, or approvals must be checked by application/domain logic. Do not delegate final decision-making authority to LLM-generated text.

### Classification Table

| Question | Appropriate Group | Example |
|---|---|---|
| Which provider to call? | Technical configuration | OpenAI, Ollama, or another provider |
| Which model to use? | Technical configuration | Model name deployed in the environment |
| Where does the API key come from? | Secret/infrastructure management | Environment variable or secret manager |
| How long may a request wait? | Technical configuration | HTTP client or provider adapter timeout |
| Which documents are allowed to be summarized? | Business logic | Checking document permissions and status |
| What information must the summary retain? | Business logic | Preserving conclusions, dates, and action items |
| Is the user allowed to view the result? | Business logic/application security | Backend authorization check |
| Is the model output valid? | Business logic and output control | Checking schema, length, and domain constraints |

A parameter can affect both sides. For instance, `maxOutputTokens` is a technical request limit; meanwhile, the requirement "summary must not exceed five points" is a business contract. Token limits can be used to control cost and length, but cannot be relied upon to guarantee the exact number of points required by the business.

## 2. Recommended Architectural Boundary

A sound structure is to have the business layer call a port defined by the application. An adapter in the infrastructure layer implements that port using Spring AI. Provider and model configurations are loaded by Spring Boot at startup and passed into the adapter via dependency injection.

```mermaid
flowchart TD
    C[REST Controller] --> U[Business Use Case]
    U --> P[DocumentSummaryPort]
    P -. implemented by .-> A[Spring AI Adapter]
    A --> CC[ChatClient]
    CC --> CM[ChatModel]
    CM --> API[Provider API]
    CFG[Spring Boot configuration] --> PROP[AiRuntimeProperties]
    PROP --> A
    PCFG[Provider-specific properties and secrets] --> CM
```

In this flow:

- The controller receives the request and translates it into a business command.
- The use case checks permissions, status, and business conditions before calling AI.
- `DocumentSummaryPort` is the interface the use case needs to request summary creation.
- The Spring AI adapter converts the application's request into a `Prompt`, calls `ChatClient` or `ChatModel`, and maps the result back to data types the application understands.
- Spring Boot configures the provider, model, and operational parameters for the adapter.

The business layer does not need to know which provider the HTTP request is sent to. Nor should the adapter decide document access permissions or business state on behalf of the use case.

## 3. Organizing Spring Boot Configuration

### Using `application.yml` for Default Values

Spring Boot can load configuration from `application.yml`, profile-specific files, environment variables, and external configuration sources. Group application-specific properties under a meaningful prefix such as `app.ai.runtime`, and keep provider properties under the namespace defined by the Spring AI starter.

General configuration example:

```yaml
app:
  ai:
    runtime:
      model: ${AI_MODEL:default-chat-model}
      temperature: ${AI_TEMPERATURE:0.2}
      max-output-tokens: ${AI_MAX_OUTPUT_TOKENS:700}
      max-input-characters: ${AI_MAX_INPUT_CHARACTERS:30000}
```

The default values above are only examples for an application. Models, token limits, and input limits must be chosen based on the actual model/provider, expected cost, and task at hand. Do not copy illustrative numbers into production without evaluation.

Provider properties are configured separately according to the starter in use. For example, an application using OpenAI can place the API key in the corresponding configuration:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Exact property names and structures depend on the Spring AI version and provider starter. Check the documentation for your project's version. There is no need to duplicate the same value in both `app.ai.runtime` and the provider namespace if they serve the same purpose; avoid creating two sources of truth for the same parameter.

### Separating Configuration by Environment

An application typically has different configurations for local, test, staging, and production. Spring Boot profiles can be used:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-test.yml
  application-staging.yml
  application-prod.yml
```

`application.yml` contains shared values and safe default configurations. Profile-specific files hold differences for the corresponding environment. For example, the local environment might use a model running on the developer's machine, while production uses a centrally managed endpoint.

Activate a profile via environment variable or deployment configuration:

```bash
SPRING_PROFILES_ACTIVE=local
```

Do not use profiles to change core business rules. If production has a different approval policy than local, that is a product decision that should be modeled and tested explicitly, not hidden inside a model configuration branch.

### Do Not Store Secrets in the Repository

API keys, passwords, access tokens, and private certificates must not be committed to `application.yml`, Docker images, or logs. Instead, obtain them from environment variables, the deployment platform's secret manager, or an equivalent secret management mechanism.

Environment variable reference example:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Locally, developers can supply environment variables via their IDE or a local secret management tool. In production, the deployment system injects secrets into the application process. Do not print secret values to logs when inspecting configuration, and do not expose them in health endpoints or diagnostic output.

If a required configuration is missing, the application should fail at startup or mark the adapter unavailable by design. Avoid falling back to a dummy API key or an unapproved default model, because failures may then surface only when users invoke the feature.

## 4. Grouping and Validating Properties with `@ConfigurationProperties`

Avoid scattering `@Value` annotations across business classes and adapters. `@ConfigurationProperties` groups related properties into a single type, enabling input validation and clear dependency injection.

Example with a Java record:

```java
@ConfigurationProperties(prefix = "app.ai.runtime")
@Validated
public record AiRuntimeProperties(
    @NotBlank String model,
    @DecimalMin("0.0") @DecimalMax("2.0") double temperature,
    @Positive int maxOutputTokens,
    @Positive int maxInputCharacters
) {}
```

Register configuration scanning on the application class:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class LearningApplication {
    public static void main(String[] args) {
        SpringApplication.run(LearningApplication.class, args);
    }
}
```

The validation annotations in the example require the appropriate Bean Validation dependency. The `temperature` bounds above are only illustrative for many providers; valid values and parameter semantics must follow the specific adapter/model. If providers have different value ranges, validate at the provider configuration layer instead of imposing an inaccurate global assumption.

Benefits of this organization:

- Provides a single centralized place to inspect the application's AI operational parameters.
- Validates configuration right at startup.
- Injects an immutable object into the adapter.
- Makes it easy to write tests for default values and invalid configuration cases.
- Prevents business classes from knowing environment variable names or property keys.

Do not put domain rules into `AiRuntimeProperties`. For example, the list of document types permitted for summarization or user eligibility criteria belongs to business policy. Dumping everything containing the word "AI" into one properties class blurs the boundary.

## 5. Placing `ChatClient` and `ChatModel` in the Adapter

Spring AI provides `ChatModel` for working with models and `ChatClient` for constructing fluent calls. These abstractions belong in the integration layer. If controllers or domain services depend directly on `ChatClient`, changing how models are invoked can ripple across many classes.

### Defining a Port at the Application Layer

Example of a small interface:

```java
public interface DocumentSummaryPort {
    String summarize(SummaryRequest request);
}
```

`SummaryRequest` can hold content already verified by the use case, target language, and point count limit per product requirements. It should not contain `Prompt`, `ChatOptions`, `ChatResponse`, or provider-specific data types.

Use case consuming the port:

```java
@Service
public class SummarizeDocumentUseCase {
    private final DocumentRepository documents;
    private final DocumentSummaryPort summaryPort;

    public SummarizeDocumentUseCase(
            DocumentRepository documents,
            DocumentSummaryPort summaryPort) {
        this.documents = documents;
        this.summaryPort = summaryPort;
    }

    public Summary execute(DocumentId id, UserId userId) {
        Document document = documents.getRequired(id);
        document.requireReadableBy(userId);
        document.requireSummarizable();

        String content = summaryPort.summarize(
            new SummaryRequest(document.text(), "vi", 5)
        );

        return Summary.fromGeneratedContent(document.id(), content);
    }
}
```

The domain methods in the example represent application rules. The key point is that the use case performs checks before calling AI and passes the output through a validated business object creation step. LLM-generated content remains external data and must be validated against the contract of `Summary`.

### Adapter Implemented with Spring AI

The adapter maps the port to `ChatClient`:

```java
@Component
public class SpringAiDocumentSummaryAdapter
        implements DocumentSummaryPort {

    private static final String SYSTEM_PROMPT = """
        You are a document summarization assistant.
        Only use facts in the provided content.
        If the document does not state a fact, do not speculate.
        """;

    private static final String USER_PROMPT = """
        Summarize the document in {language}.
        Present at most {maxBullets} points and keep important milestones.

        Document content:
        {source}
        """;

    private final ChatClient chatClient;
    private final AiRuntimeProperties runtime;

    public SpringAiDocumentSummaryAdapter(
            ChatClient chatClient,
            AiRuntimeProperties runtime) {
        this.chatClient = chatClient;
        this.runtime = runtime;
    }

    @Override
    public String summarize(SummaryRequest request) {
        ChatOptions options = ChatOptions.builder()
            .model(runtime.model())
            .temperature(runtime.temperature())
            .maxTokens(runtime.maxOutputTokens())
            .build();

        return chatClient.prompt()
            .system(SYSTEM_PROMPT)
            .user(user -> user.text(USER_PROMPT)
                .param("language", request.language())
                .param("maxBullets", request.maxBullets())
                .param("source", request.source()))
            .options(options)
            .call()
            .content();
    }
}
```

This example illustrates Spring AI where `ChatOptions` supports the corresponding options. Method names or how token limits are set may change depending on the Spring AI version and provider. If the adapter does not support an option, use provider-specific options or configure at the corresponding HTTP/provider layer.

In this design, the model, temperature, and output limit parameters come from runtime configuration. The prompt content describes how the application wants the summarization task executed and is managed alongside source code as part of product policy. Changing a prompt should be reviewed and tested like an application behavior change; do not allow an arbitrary environment value to silently override business instructions.

### Configuring the `ChatClient` Bean

If a Spring AI starter auto-configures `ChatModel`, you can inject the builder supplied by Spring Boot and build the `ChatClient` used in the adapter:

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

When the application has only one configured `ChatModel`, the builder can use that model. When multiple providers or multiple models exist, explicitly determine which bean is used via conditional configuration, `@Qualifier`, or an appropriate `@Primary` bean. Do not rely on bean initialization order to select a model.

## 6. Selecting a Provider Without Changing Business Logic

### One Provider per Deployment

For applications using only one provider per environment, the simplest approach is to use the corresponding starter and configure properties by profile or deployment environment. The use case still calls `DocumentSummaryPort`; Spring injects the adapter activated for that deployment.

For example, the `local` profile can configure a local model, while `prod` uses an organization-approved provider. Changes stay within configuration and wiring. Controllers, use cases, and domain models continue working through the same interface.

### Multiple Providers in the Same Application

If a single process needs multiple providers, clearly declare the purpose of each bean. Use `@Qualifier` to select the appropriate `ChatModel` or create separate adapters for each task. To select by property, use `@ConditionalOnProperty` or an equivalent conditional configuration mechanism so only the appropriate adapter is created.

Example structure:

```text
DocumentSummaryPort
  ├── OpenAiDocumentSummaryAdapter
  └── LocalDocumentSummaryAdapter

AiProviderConfiguration
  ├── openaiChatModel
  └── localChatModel
```

Do not put statements like `if (provider.equals("openai"))` in use cases or instantiate clients manually by provider name. Adapter selection belongs in the composition root / infrastructure configuration. If one task needs a different model from another task, define separate ports by business capability, such as `DocumentSummaryPort` and `EmbeddingIndexPort`, and wire each port to the appropriate adapter.

### Switching Providers Requires Behavioral Evaluation

Two providers can differ in context windows, token counting, output limits, tool support, structured output formatting, streaming, media, finish reasons, and usage metadata. Changing a model property does not guarantee all behavior remains intact.

Before switching providers, check:

- Whether the required APIs and features are supported.
- Whether prompts need adjustment due to tokenizer or interpretation differences.
- Whether token limits, timeouts, rate limits, and costs fit.
- Whether structured output and tool calling satisfy the application's contract.
- Whether logs, metrics, and returned errors contain enough information for operations.
- Whether the integration test suite confirms critical behavior.

Falling back to a second provider should follow an explicit policy: which error types permit fallback, which requests can be retried, whether there is a risk of sending sensitive data to another system, and whether the two providers' outputs are equivalent for that task. Do not automatically resend every failed request to another provider without evaluating privacy, cost, and consistency.

## 7. Distinguishing Prompts, Model Parameters, and Domain Rules

These three categories of decisions are often mixed together:

| Category | Example | Appropriate Management Location |
|---|---|---|
| Task prompt/policy | "Summarize in English, keep timelines" | Template or prompt resource versioned with the application |
| Content generation parameters | Temperature, model, output token limit | Runtime configuration or `ChatOptions` built by the adapter |
| Domain rules | Whether the user is authorized to read the document | Domain service/use case and access control |

A prompt can contain business requirements about how results are presented, but does not replace programmatically enforceable domain logic. For example, a prompt may ask the model to classify priority levels, yet the application must still check permissions, limits, and approval rules before performing actions based on that classification.

If prompts need to change across releases, manage them as versioned assets. They can be stored in resource files, tagged with a version ID in metadata, or managed via a controlled prompt registry. Record the prompt version alongside the model and provider in telemetry to analyze quality changes.

Avoid placing long prompts entirely in environment variables. Environment variables fit deployment settings and secrets; prompts represent product behavior that requires controlled review, diffing, testing, and rollback. Some organizations may choose an external prompt registry outside the repository, which still requires edit permissions, versioning, approval, and request reproducibility.

## 8. Timeouts, Retries, and Error Handling at the Right Layer

Connection timeouts, read timeouts, connection pools, and HTTP client retries are technical configurations. They should reside in the provider adapter or client transport. Business policies when AI is unavailable belong in the use case: whether the user can retry, whether cached data can be used, or whether the workflow must stop.

Not every error should be retried:

- Transient errors such as certain network failures or rate limits can be retried with backoff and a retry cap.
- Authentication or misconfiguration errors must be surfaced clearly and fixed in config; repeated retries do not help.
- Context-limit errors require shortening the prompt or splitting the task before trying again.
- Invalid content/output errors require validation and possibly bounded regeneration per policy.
- Business errors such as unauthorized users must stop immediately, never turning into model retries.

Place retries intentionally at a single layer to avoid multiplying call counts. If the HTTP client retries, the adapter retries, and the use case also retries, a single request can trigger an unexpected cascade of calls. Define an overall retry budget, total timeout, and correlation ID propagation across attempts.

## 9. Security and Privacy

Separating configuration from business logic also helps control outbound data. Providers, endpoints, and data transmission policies must be managed at the infrastructure layer; data processing permissions must be enforced inside the application.

Key principles:

- Send only the data fields necessary for the task; strip unnecessary sensitive fields before constructing prompts.
- Verify user permissions before retrieving documents and before returning results.
- Manage API keys via a secret manager or equivalent mechanism; rotate and revoke them when needed.
- Do not write full prompts, secret tokens, or personal data into default logs.
- Treat user input and retrieved documents as untrusted data; maintain a clear boundary from system prompts.
- Validate outputs and tool arguments server-side; never execute simply because the model suggested it.
- If provider fallback exists, evaluate where data will be sent and that provider's processing terms.

A `provider=trusted` configuration does not create a security guarantee on its own. The application must still enforce access controls, data filtering, and output validation using its own logic.

## 10. Testing Both Parts Independently

Separating interfaces enables testing business logic without calling a real model. This is especially useful because LLM outputs are non-deterministic: the same prompt can yield different phrasing or lengths.

### Unit Tests for Use Cases

In unit tests, replace `DocumentSummaryPort` with a fake or mock. Verify that the use case checks permissions, verifies state, and calls the port with properly prepared data. Fake outputs should be deterministic to test business rules without depending on a provider.

Conceptual example:

```java
class FakeDocumentSummaryPort implements DocumentSummaryPort {
    private SummaryRequest lastRequest;

    @Override
    public String summarize(SummaryRequest request) {
        this.lastRequest = request;
        return "Sample summary";
    }

    SummaryRequest lastRequest() {
        return lastRequest;
    }
}
```

Test cases can verify:

- Unauthorized users cannot invoke AI to process documents.
- Documents not in an eligible state are rejected before calling the port.
- The use case sends the expected content and requested language.
- Output is validated before being saved or returned to the user.
- Errors from the port are translated into handleable business states.

### Testing the Adapter

Adapter tests check how `SummaryRequest` is converted into a prompt, how options are attached, and how responses are mapped. You can mock `ChatModel` or the Spring AI component matching the adapter structure. Verify that technical parameters are applied and empty/error responses are handled properly.

### Integration Tests with Providers

Integration tests verify real configuration, models, authentication, streaming, or structured output when required. Run them in a controlled manner, cap costs, and avoid introducing sensitive production data into test environments. Do not compare the entire generated text against a fixed string; instead verify schemas, required conditions, length, completion status, and key output properties.

### Testing Configuration

Verify that the application starts with valid configuration, fails clearly when required properties are missing, and selects the right adapter when switching profiles or provider properties. If multiple `ChatModel` beans exist, explicitly test which bean is injected into which adapter.

## 11. Observability and Operations

To operate AI features, record the provider, model, prompt version, processing duration, token usage if provided, completion status, error category, and retry count. These metrics help distinguish configuration errors, network errors, model limit breaches, and business errors.

Do not put API keys, full prompts, or sensitive user data into logs merely for observability. You can log request IDs, prompt version IDs, input size, referenced document count, and sanitized usage metadata. Avoid using user IDs or high-cardinality values as metric labels.

When changing models or providers, compare output quality, latency, cost, and error rates against the same approved evaluation dataset. A faster model may be unsuitable if it degrades quality in a critical business workflow. Roll out configuration changes in stages, with rollback capability and clear stop criteria.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `ChatClient` directly from controllers | Controller becomes coupled to framework and provider | Move the call into an adapter behind an application port |
| Hardcoding models and API keys in Java | Hard to switch environments, risks leaking secrets | Use properties and secret injection |
| Putting authorization rules inside prompts | Model can misinterpret or bypass them | Enforce permissions in backend code before calling AI |
| Using environment variables for uncontrolled prompt overrides | Product behavior becomes hard to review and reproduce | Version prompts as application assets |
| Having multiple `ChatModel` beans without qualifiers | Injected bean becomes ambiguous | Use explicit conditions, qualifiers, or primary beans |
| Retrying across multiple layers | Calls the model repeatedly, increasing cost and latency | Define a single end-to-end retry policy |
| Testing business logic with a real model | Slow, costly, and flaky tests | Use a fake port for unit tests; reserve integration tests for adapters |
| Switching providers by changing only the model name | Limits, options, and behaviors may differ | Run compatibility tests and quality evaluations |

## 13. Process for Implementing an AI Feature with Clear Boundaries

When building a new Spring AI feature, you can follow this sequence:

1. Clearly specify the feature's goal and business contract: inputs, outputs, permissions, and rejection conditions.
2. Identify what must be handled by domain logic and what is appropriate for model assistance.
3. Define a port in the application layer using application data types, without Spring AI types.
4. Create an adapter implementing the port using `ChatClient` or `ChatModel`.
5. Place provider, model, endpoint, credentials, timeouts, and operational limits into appropriate configuration.
6. Manage prompts as application policies/assets, versioned and tested.
7. Validate configuration at startup and select beans explicitly.
8. Write unit tests for use cases using a fake port, adapter tests for request/response mapping, and integration tests for the provider.
9. Add telemetry with sensitive data filtered out, tracking usage, errors, and latency.
10. Evaluate model/provider changes using a test dataset before rollout.

## Conclusion

Separating technical configuration from business logic makes Spring Boot applications using Spring AI easier to evolve, test, and operate. Technical configuration determines how models are connected and constrained; business logic determines when AI is invoked, what data is permitted to be sent, and what outputs are accepted.

Keep use cases dependent on application ports, let adapters implement those ports with `ChatClient` or `ChatModel`, and let Spring Boot supply provider configuration through dependency injection. Manage prompts as versioned product policies; keep access permissions and domain rules validated inside the application. With these boundaries in place, providers or models can be swapped without leaking technical changes into business logic.
