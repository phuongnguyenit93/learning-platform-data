# Provider Integration Layer and Compatibility Boundaries

Spring AI provides shared abstractions so Spring Boot applications can work with AI models through types like `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`. Behind those abstractions sits each provider's integration layer (provider integration): this layer translates the application's request into a request conforming to the provider's protocol, calls the external service, and maps the response back to Spring AI data types.

The integration layer helps applications reduce direct dependence on a specific vendor's proprietary SDK. However, a shared abstraction does not make all models share the same features, limits, parameter interpretations, or output quality. When designing an architecture, you need to clearly identify which parts belong to Spring AI's shared contract, which parts depend on the provider/model, and how the application handles those differences.

## 1. Position of the Provider Integration Layer in the Architecture

A chat call typically flows through multiple layers. A controller or background job receives the request; the business service determines data and policies; Spring AI builds the prompt; the provider adapter converts the prompt into an AI service request; finally, the response is mapped back into a structure the application understands.

```mermaid
flowchart TB
    A[Controller or background job] --> B[Business service]
    B --> C[ChatClient]
    C --> D[Prompt / Message / ChatOptions]
    D --> E[Spring AI ChatModel]
    E --> F[Provider integration / adapter]
    F --> G[SDK or HTTP client]
    G --> H[Provider API]
    H --> G
    G --> F
    F --> I[ChatResponse / metadata]
    I --> B
```

Each layer has a distinct responsibility:

| Layer | Responsibility | Example |
|---|---|---|
| Application business logic | Determines goals, access permissions, permitted data to send, and how results are used | Summarizing tickets, classifying support requests |
| Spring AI application API | Represents requests and results with common types | `ChatClient`, `ChatModel`, `Prompt`, `ChatResponse` |
| Provider integration | Maps messages, options, media, and metadata to provider formats | Converting system/user messages into a specific API payload |
| Transport | Manages HTTP, authentication, timeouts, and retries at the client and connection level | Provider SDK or HTTP client |
| Model service | Generates content and enforces model limits and policies | Chat model selected in the provider account |

Applications should place business rules and permission checks in the service layer. The provider adapter is responsible for protocol integration; it does not replace application authorization, validation, or data policies.

## 2. Spring AI's Shared Contract

Core abstractions create a stable seam between application code and provider implementations.

| Abstraction | Role in Architecture | Things to Note |
|---|---|---|
| `ChatModel` | Model-level interface for sending prompts and receiving chat responses | This is the critical boundary between the application and the provider implementation |
| `ChatClient` | Application-level fluent API for building prompts and reading content or mapping results | Often suited for business services; can be configured around a specific `ChatModel` |
| `Prompt` | Encapsulates the message list and options for a single invocation | Message roles, order, and options can affect how the adapter constructs requests |
| `ChatResponse` | Carries generated results along with metadata supplied by the implementation | Not all providers return the exact same kinds of metadata |
| `ChatOptions` | Represents model control parameters at a general level | General options may not cover all provider-specific parameters |

`ChatClient` is a convenient API for application code, while `ChatModel` is the abstraction at the model boundary. When switching providers, the application can keep most common invocation code unchanged if it only relies on compatible capabilities. If the application depends on proprietary features, isolate that part and test when switching.

Spring AI also provides abstractions for other AI tasks, depending on project scope and version, such as embeddings or image generation. Each abstraction has its own contract; do not assume that a provider supporting chat also fully supports every other task.

## 3. Provider Starters, Auto-Configuration, and Bean Lifecycle

Provider integrations are typically brought into a project via their corresponding starter. The starter declares the required dependencies and activates auto-configuration when configuration conditions are met. Spring Boot can create `ChatModel` and related beans based on properties, credentials, and present dependencies.

General initialization flow:

1. The build tool resolves the Spring AI BOM or compatible version set and the provider starter.
2. The application loads provider configuration from configuration files, environment variables, or a secret manager.
3. Auto-configuration evaluates conditions and creates the integration beans.
4. The application injects `ChatModel` or `ChatClient` into services.
5. On a request, the provider integration uses the configuration and credentials to call the model service.

Example creating a `ChatClient` based on the Spring-provided builder:

```java
@Configuration
class AiClientConfiguration {
    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

This is a minimal configuration for cases where the application has a single default model. When multiple `ChatModel` beans exist, explicitly specify which model the client uses according to the installed Spring AI version's API, such as creating the client from an injected qualified model. Do not rely on bean order or assume Spring automatically picks the intended provider.

The following example illustrates separating configuration by environment; property names are illustrative only and must be verified against the documentation of the exact starter and version:

```yaml
spring:
  ai:
    # Declare provider configuration using properties matching the starter in use.
    # Do not store API keys directly in committed files.
    provider:
      model: ${AI_MODEL_ID}
```

In real projects, property prefixes and configuration structures are defined by each starter and may change across versions. Do not copy one provider's configuration verbatim to another. Verify dependencies, property names, auto-configuration conditions, and bean names in the documentation for your exact version.

If multiple starters create beans of the same type, the application may fail with an ambiguous bean error or accidentally use an unintended model. In such cases, explicitly design `@Qualifier`, `@Primary`, or explicit bean configurations; name clients according to business purpose so injection stays readable and verifiable.

## 4. Adapters Mapping Requests and Responses

Provider integrations perform many conversions that the application should not repeat across every service.

### 4.1. Message and Prompt Mapping

Spring AI represents conversations through messages with roles and content. Providers may use different field names, payload structures, or role rules. The adapter converts messages accordingly and may have to handle differences such as system instructions, message ordering, message count limits, or content formatting.

Not every provider/model supports all roles or handles system messages the same way. If a model does not support a role in the expected manner, the adapter or service may reject the request, ignore the content, or handle it according to proprietary rules. Applications must test against the target model rather than only checking that the code compiles.

### 4.2. Options Mapping

Common options may include temperature, output token limit, top-p, or model selection. The adapter translates shared options into parameters the provider understands. Providers may use different names, units, or value ranges, or omit support for an option.

An unsupported option may be rejected, ignored, or handled differently by the provider than expected. Therefore, verify behavior using documentation and integration tests. Do not assume that setting a value in `ChatOptions` means every model applies it identically.

### 4.3. Response and Metadata Mapping

The adapter converts generated content into the shared response, and may map finish reason, usage, model ID, request ID, or other metadata if the provider returns them. Some fields may be absent, named differently, or carry non-equivalent meanings across services.

Business code should rely only on the parts of the contract it genuinely needs and handle optional metadata safely. If cost calculation logic relies on usage metadata, handle cases where the provider does not return usage or returns a different structure. Do not use an unverified metadata field as the sole proof for a critical decision.

## 5. Compatibility Layers to Evaluate

Provider portability has multiple levels. A project may compile successfully yet fail at startup or produce different business outcomes.

| Level | Evaluation Question | Example Error or Difference |
|---|---|---|
| Build compatibility | Are JDK, Spring Boot, Spring AI, BOM, and starter versions compatible? | Dependency conflicts or missing classes at runtime |
| Initialization compatibility | Does auto-configuration create the expected beans with current properties? | Missing bean, duplicate beans, or unrecognized properties |
| Protocol compatibility | Are endpoints, credentials, payloads, and API versions correct? | 401/403, 404, 400, or deserialization errors |
| Feature compatibility | Does the model support required streaming, media, structured output, or tool calling? | Requests rejected or feature non-functional |
| Semantic compatibility | Do roles, options, finish reasons, and outputs behave as the application expects? | Similar prompts produce different behavior or options are ignored |
| Operational compatibility | Do quotas, rate limits, timeouts, latency, data regions, and policies fit? | Latency spikes, quota exhaustion, or data residency non-compliance |

Therefore, "switching providers without changing code" only holds within the scope of the contract and capabilities supported by both implementations. Define upfront the compatibility level required by the application.

## 6. Feature Differences Across Providers and Models

Provider name alone is not enough to determine capabilities. Two models from the same provider can differ; the same model can have different capabilities depending on endpoint, region, API version, or account configuration.

### 6.1. Streaming

The shared API may offer a streaming response mechanism, but the target model or endpoint must support streaming. Providers may emit chunks, events, end-of-stream usage metadata, or finish reasons in their own ways. The application must handle empty streams, mid-stream errors, subscription cancellation, and termination without complete metadata.

If streaming is a mandatory requirement, test the starter, endpoint, model ID, and deployment capabilities in the target environment. A successful synchronous call does not prove streaming also works.

### 6.2. Structured Output and JSON

Structured output can be achieved via prompt instructions, JSON mode, schemas, or provider-specific mechanisms. These approaches offer varying levels of guarantees. Some models only attempt to produce JSON; some endpoints support stricter formatting or schemas.

After mapping results into a DTO, the application still needs to parse, validate required fields, check value sets, and apply business rules. Do not equate syntactically valid JSON with valid data.

### 6.3. Tool Calling

Tool calling requires the model to return tool invocation instructions in a structure the adapter understands. This capability can depend on the model, API version, tool type, schema, and how the provider runs the tool loop. Tool invocation results must be checked by the application for permissions and arguments before execution; model-generated content does not grant permission to invoke tools.

### 6.4. Multimodal Inputs

A message can carry text and media, but not every model accepts the same types of images, audio, video, or files. Providers may restrict MIME types, file size, resolution, duration, media transmission method, or element count.

Applications must validate files before sending, enforce size limits, and verify actual content and access permissions. Client-declared filenames or MIME types are insufficient to prove a file is safe. Test the media path against the exact model and endpoint to be deployed.

### 6.5. Usage, Context Limits, and Termination

Context windows, tokenizers, input/output limits, token counting methods, and finish reasons can differ. The same prompt may exceed the limit on one model while running successfully on another. Do not apply a single fixed threshold across all models without evidence.

If the application needs length limits, set conservative budgets, trim history, and handle context-exceeded errors. Usage metadata should only be relied upon according to the contract and completeness offered by the provider.

## 7. Isolating Differences Through Configuration and Business Adapters

Do not scatter `if (provider == ...)` conditions across services. You can organize configuration by profiles, named beans, or a thin business interface to keep differences at the integration boundary.

Example of an application-level interface that keeps services decoupled from provider choices:

```java
public interface AnswerGenerator {
    String generate(String question);
}
```

An implementation can use `ChatClient`:

```java
@Service
class SpringAiAnswerGenerator implements AnswerGenerator {
    private final ChatClient chatClient;

    SpringAiAnswerGenerator(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public String generate(String question) {
        return chatClient.prompt()
                .system("Answer clearly and explicitly state when facts are missing.")
                .user(question)
                .call()
                .content();
    }
}
```

If a provider needs proprietary options or features absent from the shared abstraction, place that translation inside configuration or a specialized implementation. Keep business interfaces appropriately scoped; do not build a massive abstraction trying to model every capability of every provider.

When two models are needed for two different purposes, name them clearly, such as a classification model and an answer-generation model. Choose models based on task, data requirements, and needed capabilities; do not assume the most powerful model is always the right choice for every request.

## 8. Selecting Providers and Models Methodically

Before choosing, write down mandatory requirements and evaluation criteria. A capability matrix may include:

| Criterion | How to Test |
|---|---|
| Task quality | Run a representative input suite, score against a business rubric, and perform human review when needed |
| Streaming | Call the real streaming endpoint, measure time to first chunk, and test disconnection handling |
| Structured output | Test real schemas/DTOs, measure parsing success rate and validation pass rate |
| Multimodal | Test the exact required MIME types, sizes, counts, and media formats |
| Context and output | Test prompts near expected limits, verify behavior when limits are exceeded |
| Latency and load | Measure response times under normal and high load, observe tail percentiles |
| Cost and quota | Measure usage on representative tasks, compare pricing, rate limits, and quotas |
| Security and data | Assess processing location, retention policies, terms, data regions, and usage rights |
| Operations | Verify logs, request IDs, metrics, error messages, and support procedures |

Do not compare providers using a single illustrative prompt. Use the same task set, the same criteria, and multiple runs when outputs are non-deterministic. Record model IDs, API versions, configurations, prompt versions, and evaluation timestamps so results remain reasonably reproducible.

## 9. Error Handling, Retries, and Cross-Provider Fallback

The integration layer usually converts transport or API errors into exceptions the application can handle. However, categorization and details may vary across implementations.

Distinguish at least the following error categories:

- **Configuration or authentication:** missing keys, expired keys, wrong permissions, or wrong endpoints. Fix configuration/permissions; continuous retries are usually futile.
- **Invalid request:** wrong parameters, unsupported media, oversized prompt, or model lacks the requested feature. Fix the request or pick a suitable model.
- **Rate limit or quota:** throttle speed, queue, or retry with backoff per provider guidance; distinguish temporary limits from exhausted quotas.
- **Transient errors:** timeouts, broken connections, or 5xx service errors. Limited retries with backoff and jitter may be appropriate if the operation permits.
- **Internal or mapping errors:** response does not match expected format, deserialization failures, or application bugs. Log and handle as technical defects requiring investigation.

Falling back to another provider can be useful, but should not be done blindly. The secondary provider may not support the same model capabilities, schemas, tools, media, or data policies. Fallback may also send data to a different processing region or change costs. Only reroute when data policies allow, the fallback provider has been evaluated, and the request can be interpreted equivalently.

For non-idempotent tasks or tasks with side effects via tools, retries/fallbacks can trigger duplicate actions. Set retry limits, enforce idempotency at the application layer, and require confirmation for high-impact actions.

## 10. Security and Trust Boundaries

Provider integration is where requests leave the application and travel to an external system. Therefore, apply data policies before invoking the model:

- Store credentials in environment variables or a secret manager; do not commit keys or log them.
- Only send fields needed for the task; mask or strip sensitive data whenever possible.
- Define permitted providers, data regions, and retention policies for each data category.
- Treat prompts, attached documents, and model outputs as untrusted data; validate output before displaying or storing.
- Do not let model output decide access permissions or trigger sensitive actions on its own.
- Limit request size, processing time, invocation count, and cost per user or task.
- Selectively log model, timestamp, status, request/correlation ID, and usage when appropriate; avoid logging full prompts/responses if private data is present.

Switching providers is a change in the data processing pipeline, not just an endpoint swap. Before switching, re-evaluate terms, processing location, retention, data usage rights, and system compliance requirements.

## 11. Contract Testing and Integration Testing

Compatibility cannot be proven solely by unit tests or application compilation. Split tests along boundaries:

1. **Service unit tests:** replace `ChatClient`, `ChatModel`, or business interfaces with fakes/mocks to verify the service builds correct requests and handles results/errors.
2. **Spring configuration tests:** initialize the application context with expected profiles and beans; detect missing beans, duplicate beans, or wrong qualifiers.
3. **Adapter contract tests:** verify prompts, options, and responses map according to the contract the application relies on. Sample responses or stub servers can be used for deterministic scenarios.
4. **Real provider integration tests:** run selectively under dedicated profiles using managed credentials, small requests, and capped quotas; do not force every build to call external services.
5. **Capability/evaluation tests:** run input suites to confirm the actual model supports required streaming, structured output, media, and quality.

Model outputs are non-deterministic, so avoid comparing entire answers against a fixed string. Check structure, required fields, business constraints, quality thresholds, or rubrics. Version models and prompts so you can compare before and after upgrades.

## 12. Observing Integration Layer Behavior

To diagnose incidents and manage costs, observe both results and request paths. Useful signals include:

- Provider, model ID, environment, and configuration version in use.
- Connection wait time, time to first response, total latency, and completion status.
- Request count, error rates by category, timeouts, rate limits, and retry counts.
- Usage/tokens and estimated cost if the provider supplies reliable metadata.
- Parse/validation success rate, fallback rate, and outcomes requiring human review.
- Correlation ID to trace requests from controllers through services to adapter logs.

Not every provider supplies the same telemetry. Represent missing fields as absent data rather than inferring zero. Avoid putting full prompts or responses in metric labels as that can leak data and create high cardinality.

## 13. Safe Provider Migration Procedure

When switching providers or models, follow a verifiable sequence:

1. Document the capabilities the application uses: roles, options, streaming, structured output, tools, media, context, and metadata.
2. Check compatibility of Spring AI, starter, JDK, and Spring Boot versions with the target implementation.
3. Configure credentials and endpoints in a test environment; verify beans are created properly.
4. Run contract tests to verify message, option, and response mapping.
5. Run capability tests against the actual model ID and API version.
6. Run evaluation suites with recorded inputs, rubrics, and configurations; compare quality, latency, and cost.
7. Review data policies, processing regions, quotas, and operational observability.
8. Roll out in a small, monitorable scope; retain the ability to roll back to the previous configuration if metrics cross defined thresholds.

## 14. Hands-on Exercise: Swapping the Model Behind the Same Service

Build an `AnswerGenerator` using `ChatClient` to answer technical questions. Initially configure one provider, write unit tests with fakes, and record an evaluation question set. Then configure a second model in a test environment.

Follow these steps:

1. Keep the business interface and input suite unchanged.
2. Explicitly select `ChatModel` for each configuration; verify `ChatClient` is built from the intended model.
3. Make synchronous calls and compare content, errors, latency, and usage metadata.
4. Test streaming separately; do not infer streaming behavior from synchronous results.
5. Test structured output using real DTOs and validation.
6. If the application processes images, test media on the second model with safe sample files.
7. Simulate rate limits, timeouts, and authentication errors to verify retries/fallbacks.
8. Document which capabilities are compatible, which require special handling, and what data is permitted to be sent.

The exercise is complete when you can accurately explain which business code stayed intact, which configuration/adapter parts changed, which capabilities were verified, and what limitations remain. A single successful call returning an answer is not enough to conclude two providers are equivalent.

## 15. Integration Layer Evaluation Checklist

- [ ] I can identify the boundary between business services, Spring AI abstractions, and provider adapters.
- [ ] I understand how starters and auto-configuration create provider beans.
- [ ] I know how to explicitly select a `ChatModel` when the application has multiple providers/models.
- [ ] I distinguish the shared contract from provider-specific options or metadata.
- [ ] I test streaming, structured output, tool calling, and media individually on the target model.
- [ ] I evaluate context limits, token limits, rate limits, quotas, latency, and costs.
- [ ] I classify errors and only retry/fallback when both the request and data policies allow.
- [ ] I have appropriate unit tests, context tests, contract tests, and integration/capability tests.
- [ ] I can observe model, latency, errors, usage, and correlation IDs without exposing sensitive data.
- [ ] I have an evaluation procedure before upgrading or switching providers.

Once these items are met, the application can use Spring AI abstractions in a controlled way while clearly understanding compatibility boundaries for each provider and model. This forms the foundation for extending into routing, policy-driven fallback, tool calling, retrieval-augmented generation, and more complex AI architectures.
