# Connection, Model, Inference, and Enabled Capability Configuration Groups

A Spring AI application needs to configure several aspects before calling a model: connecting to the AI service, authentication, selecting the provider and model, content generation parameters, and the capabilities the application intends to use. Grouping these values into clear categories makes configuration easier to read, easier to adjust across environments, and easier to inspect when troubleshooting.

Spring AI provides properties and auto-configuration for each provider. Property names, structure, and supported features depend on the starter and version in use. Beyond provider configuration, an application typically needs a separate configuration layer for business policies such as input limits, retry counts, or whether streaming is allowed. These two configuration layers are related, but they do not replace each other.

## 1. The Four Main Configuration Groups

Configuration can be organized into the following four groups:

| Group | Content | Examples |
|---|---|---|
| Connection | Service address, authentication, timeouts, and transport options | Base URL, API key, connect timeout, read timeout |
| Model | Provider, model ID, and related endpoint/API version | Selected provider, chat model name, model used for classification tasks |
| Inference | Parameters affecting how the model generates responses | Temperature, top-p, output token limit, stop sequence |
| Capabilities | Features the application is allowed to use and their prerequisites | Streaming, structured output, multimodal input, tool calling |

Overall configuration flow:

```mermaid
flowchart TD
    A[application.yml / profiles / environment] --> B[Configuration binding and validation]
    B --> C[Connection]
    B --> D[Model]
    B --> E[Inference]
    B --> F[Capabilities]
    C --> G[Provider starter / auto-configuration]
    D --> G
    E --> G
    F --> H[Application-layer policies and checks]
    G --> I[ChatModel / ChatClient]
    H --> I
    I --> J[Request to model]
```

The connection and model groups are typically tied directly to the provider starter. The inference group may include Spring AI common options as well as provider-specific options. The capabilities group needs to be checked against the model's actual capabilities before deciding which features to enable in the application.

## 2. Distinguishing Provider Configuration from Application Configuration

A system typically has two configuration layers:

1. **Provider integration configuration:** uses properties recognized by the Spring AI starter to create clients, authenticate, and call models. For example, a provider starter may define its own properties for API keys, models, and chat options.
2. **Application policy configuration:** defined by the project itself to constrain how AI is used. For example, limiting prompt length, toggling streaming per environment, specifying allowed media types, or limiting retry counts.

Do not place custom properties under the Spring AI prefix and expect the starter to understand them automatically. If you use a custom prefix such as `app.ai`, the application must declare binding and pass the required values to the corresponding Spring AI builder or API.

The following example illustrates properties for a specific provider. This is an example for the OpenAI starter; verify the property names against your project's Spring AI version before applying:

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

The API key is read from an environment variable. The default model value is only an example; the model ID must be supported by the provider for your account and endpoint. Other providers have their own prefixes and property structures, so you cannot simply replace `openai` with another provider name while keeping the rest of the configuration unchanged.

Example of application-owned policy configuration:

```yaml
app:
  ai:
    provider: ${AI_PROVIDER:openai}
    model: ${AI_MODEL:}
    connection:
      connect-timeout: 3s
      response-timeout: 60s
    inference:
      temperature: 0.2
      max-output-tokens: 800
    capabilities:
      streaming: true
      structured-output: true
      multimodal-input: false
      tool-calling: false
    limits:
      max-input-characters: 12000
      max-retries: 2
```

Properties under `app.ai` are not automatically mapped by Spring AI. The project needs to bind them to its own configuration class, validate the values, and use them to build clients or enforce policies at the service layer. This example illustrates how to group properties, not a default Spring AI configuration schema.

## 3. Connection Group: Endpoints, Authentication, and Timeouts

The connection group specifies where the application connects and which credentials it uses.

### 3.1. Endpoints and Service Addresses

Common values include:

- Base URL or endpoint specified by the provider.
- API version or deployment/region if required by the service.
- Proxy or network settings in enterprise environments.
- TLS/certificate options if infrastructure has special requirements.

Override the base URL only when there is a clear reason, such as using a compatible endpoint, an internal gateway, or a self-hosted service. An incorrect endpoint can cause DNS errors, 404s, or authentication failures that are hard to distinguish if logs lack sufficient detail.

### 3.2. Credentials and Secrets

API keys, access tokens, and authentication credentials must be managed as secrets:

- Use environment variables, a secret manager, or the deployment platform's secret provisioning mechanism.
- Never commit real values to Git, and never include keys in prompts, logs, or error messages.
- Separate credentials across local, test, staging, and production; grant only the minimum required permissions.
- Have a process for rotating and revoking keys when compromised or expired.
- Do not share production keys in unit tests or documentation examples.

The `${OPENAI_API_KEY}` placeholder lets Spring Boot read the value from the environment. If a required variable is not set, the application should fail at startup or when creating the client with a clear configuration message, rather than silently falling back to an insecure default credential.

### 3.3. Timeouts and Connection Limits

Distinguish between connection timeout and response timeout. A connection may succeed while the model takes a long time to generate output. With streaming, the time to first chunk and the time between chunks must also be considered separately.

Timeout values should be based on product requirements and real measurements. Too short a timeout causes false errors when the model responds slowly; too long a timeout lets requests tie up resources and leaves users waiting. If the provider starter allows configuring the HTTP client, set timeouts at the client layer and check how they interact with controller or gateway timeouts.

### 3.4. Transport-Layer Retries

Not every error should be retried. Authentication errors, invalid requests, or unsupported model features typically require fixing the configuration or request. Transient errors such as timeouts or 5xx responses can be retried with limits, backoff, and jitter. Rate limits must follow the provider's guidance and actual quota.

Avoid configuring retries at multiple layers simultaneously without accounting for the total number of attempts. If the HTTP client retries three times and the service also retries three times, a single operation can generate far more requests than expected and increase costs. For streaming or tools with side effects, assess whether the request may already have been processed before the connection dropped.

## 4. Model Group: Provider, Model ID, and Intended Use

The provider is the service offering the API; the model ID identifies the specific model being called. Two models from the same provider can have different context limits, quality, pricing, and capabilities.

When configuring a model, explicitly specify:

- The provider and model ID for chat tasks.
- The endpoint, deployment, or region if required by the provider.
- Separate models for other tasks if the application uses embeddings, reranking, or other AI capabilities.
- A pinned version or stable model name if the provider offers version pinning.
- The mandatory capabilities the model must satisfy.

Do not use friendly display names in place of the model ID when the API expects an exact ID. Do not assume a model ID is available across every region or account. When switching models, re-verify context limits, supported options, streaming, structured output, and media support.

### 4.1. Single Default Model

A simple application can configure a single default model and inject `ChatModel` or build a `ChatClient` from the auto-configured builder:

```java
@Configuration
class AiConfiguration {
    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

This code assumes Spring has created the builder based on the starter and provider configuration. If the bean is not created, check dependencies, properties, and auto-configuration conditions.

### 4.2. Multiple Models or Multiple Providers

When multiple models exist, select them explicitly using configuration and named/qualified beans. You can create purpose-specific clients such as `classificationChatClient` and `answerChatClient`. Each client must be bound to the right model and verified options.

Do not select a model by relying on bean ordering. Use `@Qualifier` or explicit configuration to avoid injecting the wrong bean when multiple implementations of the same type exist. Create multiple clients only when there is a specific business or operational purpose, because each client may carry separate credentials, quotas, and costs.

## 5. Inference Group: Output Control Parameters

Inference options affect how the model generates responses. Common parameters include:

| Parameter | General Meaning | Notes |
|---|---|---|
| `temperature` | Adjusts diversity in token selection | Not all models support the same range; a low value does not guarantee identical outputs |
| `topP` | Restricts token candidates by cumulative probability | Interaction with temperature can depend on the model |
| `maxTokens` or equivalent output limit | Caps the amount of content the model can generate | Property names and input/output token semantics vary by API/version |
| `stop` sequences | Strings that can terminate generation | Models may not support them or may handle them differently |
| `seed` | May assist approximate reproducibility in some systems | Does not guarantee fully deterministic results across models/versions/infrastructure |
| `responseFormat` or JSON mode | Guides the model to return a specific structure | Schema support and format guarantees vary |

Configure only options supported by the target model. Successful property binding does not prove the provider applied the option. Inspect requests/responses, documentation, and integration tests to confirm behavior.

### 5.1. Choosing Parameters by Goal

- Classification or extraction tasks generally favor short outputs, consistent formatting, and a reasonable token limit.
- Explanation or content-writing tasks may need higher diversity, while still meeting quality criteria.
- Tasks requiring JSON should configure an appropriate response format if supported by the model, and still parse and validate the output.
- Streaming tasks must account for output length and time to first response.

Do not tune parameters using a single prompt. Use a representative input set, run multiple trials, and evaluate correctness, consistency, length, latency, and cost. Record the model ID and configuration version so results remain comparable.

## 6. Capabilities Group: Permitted Features

Capability config expresses which features the application wants to enable. It does not automatically add capabilities to a model or provider. For example, setting `streaming: true` in `app.ai` only means the application permits calling the streaming path; the endpoint and model must still support streaming, the starter must provide the implementation, and the service must handle the stream properly.

### 6.1. Streaming

When streaming is enabled, the application can use the streaming API of `ChatClient` or `ChatModel` and process results as a `Flux`. Verify:

- Whether the model and endpoint support streaming.
- Whether the gateway/proxy permits streamed responses.
- How the application handles subscription cancellation, client disconnects, and mid-stream errors.
- Timeouts, concurrent connection limits, and output size limits.

If the capability is not supported, reject the request or use the synchronous path according to defined product policy. Do not silently switch modes without notifying or validating the user experience.

### 6.2. Structured Output

The application can allow mapping outputs into DTOs/records through Spring AI APIs. However, the level of guarantee depends on the model, provider, and structured output mechanism used. Always validate the result after mapping, checking required fields, length limits, and business rules.

This capability should be tied to the specific schema or DTO of each task. Enabling a global flag does not mean every prompt returns the same schema.

### 6.3. Multimodal Input

If the application accepts images, audio, or other media, explicitly declare allowed data types and verify model support. Configuration should define limits on size, MIME types, duration, or item count. The file ingestion layer must verify content and access permissions before sending it.

Do not enable multimodal just because the message API has a `Media` type. Actual support depends on the model, endpoint, provider integration, and media format. Test each media type in the target environment.

### 6.4. Tool Calling

Tool calling allows the model to propose tool calls according to a schema. Enabling this feature in configuration must be paired with an allowlist of permitted tools, loop limits, argument validation, and authorization checks before execution. A `tool-calling: true` flag does not grant the model permission to perform every action the application can execute.

Do not expose tools with side effects without user authentication and proper idempotency rules. Actions such as payments, data deletion, or permission changes require dedicated business-layer controls.

## 7. Example of Organizing Configuration by Environment

One approach is to keep secret-free defaults in `application.yml`, then override them via profiles or environment variables.

```yaml
# application.yml: shared values and default policies
app:
  ai:
    provider: ${AI_PROVIDER:openai}
    model: ${AI_MODEL:}
    connection:
      connect-timeout: 3s
      response-timeout: 60s
    inference:
      temperature: 0.2
      max-output-tokens: 800
    capabilities:
      streaming: false
      structured-output: true
      multimodal-input: false
      tool-calling: false
    limits:
      max-input-characters: 12000
      max-retries: 1
```

The local profile can enable streaming for UI development:

```yaml
# application-local.yml
app:
  ai:
    capabilities:
      streaming: true
```

Production can override models, endpoints, and limits through environment variables or a secret manager. Never commit real API keys into profile files. Restrict capabilities in production according to application requirements and data policies.

### 7.1. Configuration Precedence Order

Spring Boot supports multiple property sources such as configuration files, profiles, environment variables, system properties, and command-line arguments. The exact precedence depends on how the application is launched; when values differ, the higher-priority source overrides the lower-priority one.

When investigating misconfiguration, check the active profiles, environment variable names, placeholders, external configuration sources, and the final bound values. Never log secrets when printing configuration for debugging. You may log sanitized provider/model IDs and capability flags, but credentials and sensitive data must be stripped.

## 8. Binding and Validating Configuration in Spring Boot

For application-owned configuration, group related properties into a `@ConfigurationProperties` class rather than reading environment variables scattered across services. Bean Validation can catch invalid values at startup.

Condensed example:

```java
@Validated
@ConfigurationProperties(prefix = "app.ai")
public record AiApplicationProperties(
        @NotBlank String provider,
        String model,
        @Valid Connection connection,
        @Valid Inference inference,
        @Valid Capabilities capabilities,
        @Valid Limits limits) {

    public record Connection(
            @NotNull Duration connectTimeout,
            @NotNull Duration responseTimeout) {}

    public record Inference(
            @DecimalMin("0.0") @DecimalMax("2.0") Double temperature,
            @Positive Integer maxOutputTokens) {}

    public record Capabilities(
            boolean streaming,
            boolean structuredOutput,
            boolean multimodalInput,
            boolean toolCalling) {}

    public record Limits(
            @Positive Integer maxInputCharacters,
            @Min(0) Integer maxRetries) {}
}
```

To use this example, the project must enable configuration properties scanning or register the class with `@EnableConfigurationProperties(AiApplicationProperties.class)`, along with having the appropriate validation dependency. Annotations and constraints should be adjusted to match the Spring Boot version and product rules. If `temperature` has different valid ranges across models, do not enforce a single hard limit for all providers; validate against the selected model.

Configuration checks should include:

- Required properties are present and not blank strings.
- Timeouts and token/input limits are reasonable positive numbers.
- Retry counts are within allowed limits.
- Enabled capabilities are supported by the selected model and endpoint.
- Model ID and provider match the configured starter and credentials.

If a required capability is not supported by the model, fail fast at startup or client construction with an actionable configuration error message. Avoid waiting until the first production request to discover mismatches.

## 9. Combining Configuration with `ChatClient` and `ChatModel`

Once properties are bound and validated, the provider starter configuration creates the `ChatModel`. `ChatClient` can be built from the auto-configured builder or from an explicitly selected model.

```java
@Configuration
class ChatClientConfiguration {
    @Bean
    ChatClient helpChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("You are a technical support assistant. Answer clearly and state clearly when facts are missing.")
                .build();
    }
}
```

This snippet illustrates default configuration at the client level. Never put secrets into system messages or prompts. Inference options can be configured at the provider starter level, on the builder, or per request depending on the API version. When changing options per task, define precedence rules and prevent request-level settings from inadvertently overriding global policies.

Example client call:

```java
String answer = helpChatClient.prompt()
        .user("Explain constructor injection in Spring.")
        .call()
        .content();
```

If the application enables streaming, the service should use `.stream()` on the corresponding branch and verify the capability before calling. If using structured output, map to a DTO and validate the result. Do not let controllers decide the provider or model from an arbitrary string in a user request.

## 10. Managing Configuration Changes and Compatibility

Configuration changes can alter output quality, latency, cost, output format, or where data is processed. Before changing a model/provider or enabling a new capability:

1. Confirm that the JDK, Spring Boot, Spring AI, and provider starter versions are compatible.
2. Verify property names and value ranges in the documentation for the exact version.
3. Verify that beans are created properly and clients point to the intended model.
4. Run a connectivity check and a small test request in an appropriate environment.
5. Separately verify streaming, structured output, media, or tool calling if enabled.
6. Run an evaluation input suite and compare quality, latency, usage, and cost.
7. Review credentials, access permissions, data residency regions, and retention policies.
8. Record configuration changes and prepare a rollback path to previous values if results are unsatisfactory.

Do not change multiple groups at the same time when you need to isolate the cause of output changes. Record the model ID, prompt version, inference options, and capability flags at deployment time so changes can be investigated later.

## 11. Testing Configuration

Configuration testing helps catch errors before the application receives real requests:

- **Binding test:** verify YAML/environment variables bind properly to `@ConfigurationProperties`.
- **Validation test:** check that the application rejects negative timeouts, blank models, or invalid limits.
- **Context test:** boot the Spring context with the expected profiles and provider beans; catch missing or duplicate beans.
- **Capability test:** verify that the actual model supports the features enabled by the application.
- **Integration test:** make controlled calls to a real provider to verify credentials, endpoints, requests, and responses.

Unit tests should not require API keys or network access. Use a fake/mock `ChatModel` or a business interface to test service logic. Integration tests against a real provider should be separated from default test suites, using managed secrets and bounded quotas.

Model outputs are non-deterministic. For inference options, evaluate multiple runs over the same input set and criteria; never draw conclusions from a single response. For critical configurations, store evaluation results by model/version and prompt version to detect regressions after upgrades.

## 12. Observing Running Configuration

In runtime environments, you need visibility into which provider/model the application is using and which limits apply. You can observe:

- Provider, model ID, active profile, and configuration version.
- Connection state, timeouts, authentication errors, rate limits, and retry counts.
- Non-sensitive inference options that affect behavior.
- Enabled capability flags and support check results.
- Latency, time to first chunk, usage metadata, and cost if available.
- Parse/validation error rates and requests requiring fallback or human review.

Never log API keys, access tokens, prompts containing sensitive data, or private responses. When printing configuration for debugging, use a redacted version without secrets. Do not assume usage metadata is always present; if the provider omits a field, represent it as missing data rather than defaulting to zero.

## 13. Hands-On Exercise: Configuring Four Groups for a Support Service

Build a service that accepts technical questions and answers them using Spring AI. Organize configuration into the four groups:

1. **Connection:** endpoint from environment configuration, credentials from secrets, connect timeout, and response timeout.
2. **Model:** choose the provider/model ID via properties, verify the model exists and the matching starter is added.
3. **Inference:** set temperature and output limits suited for concise technical answers.
4. **Capabilities:** enable structured output if the service needs to classify questions; enable streaming only when the UI needs progressive rendering and the model supports it; disable tool calling if no tools are needed yet.

Then test these scenarios: missing API key, wrong model ID, timeout, rate limit, unsupported capability, invalid structured output, and client-cancelled streaming. For each case, document the expected error, required logs, and how the service responds.

The exercise is complete when the application validates configuration before handling requests, uses the right provider/model, enforces input and output limits, handles capabilities based on actual support, and keeps secrets out of logs and Git.

## 14. Self-Assessment Checklist

- [ ] I can distinguish between provider starter properties and application-defined properties.
- [ ] I know how to configure endpoints, credentials, and timeouts for the target environment.
- [ ] I can choose the right provider/model ID and handle multi-model setups explicitly.
- [ ] I understand temperature, top-p, output limits, and model-dependent options.
- [ ] I can distinguish application capability flags from actual features supported by the model.
- [ ] I know how to configure streaming, structured output, multimodal input, and tool calling as needed.
- [ ] I bind and validate configuration using appropriate Spring Boot mechanisms.
- [ ] I separate profiles and secrets per environment and never commit credentials.
- [ ] I have appropriate binding, validation, context, and integration tests.
- [ ] I can observe provider/model and capability status without exposing sensitive data.

After completing this checklist, learners can organize Spring AI configuration into groups with clear responsibilities, determine which values belong to the provider versus application policy, and verify actual capabilities before enabling features in deployment environments.
