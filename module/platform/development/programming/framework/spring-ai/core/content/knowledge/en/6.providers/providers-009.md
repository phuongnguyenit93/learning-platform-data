# Switching Providers and Identifying Configuration That Must Be Retested

Spring AI lets a Spring Boot application invoke multiple models through abstractions such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`. This allows an application to swap providers without rewriting entire business flows. However, switching providers is not merely replacing an API key or model name. Providers can differ in endpoints, authentication, model naming, token limits, generation parameters, streaming, structured output, tool calling, multimodal support, and error reporting.

When migrating providers, identify which configuration is shared, which belongs strictly to an adapter, and which behaviors must be re-verified. This lesson explains how to plan a migration, structure Spring AI configuration, and build a test suite to catch differences before deployment.

## Learning objectives

After this lesson, you will be able to:

- Explain why switching providers can alter behavior even while still using `ChatClient`.
- Separate shared application configuration from provider-specific configuration.
- Evaluate the compatibility of a target model against an existing use case.
- Switch adapters/providers cleanly using configuration and dependency injection.
- Identify tests that must be re-run for prompts, tokens, streaming, structured output, tools, and media.
- Handle differences in errors, retries, security, usage, cost, and latency.
- Execute a phased rollout with a tested rollback plan.

## 1. Why is switching providers not just changing a URL?

A provider is the system offering the API or runtime to which an application sends prompts and from which it receives results. A provider may operate its own models, host third-party models, or expose a gateway routing across multiple models. While the model produces the output, the provider determines authentication, request routing, option representation, and metadata reporting.

Spring AI partially standardizes the interface through `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`. These abstractions reduce direct coupling to each vendor's HTTP API, yet they cannot give every provider identical features or semantics.

For example, two providers might both accept a text prompt yet differ in:

- How models are declared: model ID, deployment name, or alias.
- How base URLs, API keys, projects, regions, and headers are configured.
- Option names or value ranges for temperature, top-p, token limits, and stop sequences.
- How input tokens, output tokens, and context window limits are counted.
- Support for streaming, tool calling, structured output, and multimodal inputs.
- How finish reasons, usage metadata, request IDs, and errors are returned.
- Rate limits, quotas, timeouts, `Retry-After` behavior, pricing, and latency.

Therefore, a request that compiles and runs after swapping adapters does not prove that two providers behave equivalently.

## 2. Classify configuration before migrating

Before changing providers, inventory every configuration setting related to AI features and divide them into three groups.

| Group | Examples | How to manage |
|---|---|---|
| Shared application configuration | Output language, summary bullet count, business limits, overall retry policy | Application properties or policies, decoupled from provider names |
| Provider-specific configuration | API key, base URL, region, project ID, deployment name, headers, HTTP client | Configuration namespace of the provider starter or dedicated adapter |
| Model/use-case-specific configuration | Model ID, context budget, output limit, tool/media support, accepted temperature | Per-model and per-task configuration, validated for compatibility |

Avoid putting everything into a single `AiProperties` class when values have different lifecycles and rules. A shared configuration layer can hold the active provider key and application policies, while authentication and endpoints belong in the corresponding adapter configuration.

Example of provider-independent application configuration:

```yaml
app:
  ai:
    provider: ${AI_PROVIDER:openai}
    tasks:
      summary:
        max-output-tokens: 700
        max-input-characters: 30000
        temperature: 0.2
      classification:
        max-output-tokens: 120
        temperature: 0.0
```

This example expresses per-task policies. Provider names, model IDs, and concrete limits must be verified against the selected adapter and model. Never assume all models accept the same value ranges or option names.

Provider-specific configuration can live in profiles or a secret/config manager. Illustrative examples for two providers:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY:}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
```

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
```

These examples follow each starter's namespace; exact properties and defaults may vary by Spring AI version. Do not enable multiple provider configurations simultaneously unless the application intentionally uses multiple models. Real API keys must be supplied via a secret manager or environment variables; empty strings in examples serve only as placeholders, not valid credentials.

## 3. Define the contract required by the use case

Before selecting a target provider, describe what the application requires at the business level. For example, a ticket classification feature might require:

- Accepting Vietnamese and English text.
- Returning one of the permitted labels.
- Generating JSON conforming to a defined schema.
- Requiring no tool calling or image inputs.
- Responding within the maximum latency acceptable to the product.
- Never sending data containing personally identifiable information to endpoints outside the approved list.

This contract forms the basis for evaluating providers. It prevents selecting a model solely by name, generic benchmarks, or price per token.

Separate business interfaces from Spring AI types:

```java
public interface TicketClassifier {
    Classification classify(TicketContent content);
}
```

Use cases depend on `TicketClassifier`. An adapter implements this interface using `ChatClient` or `ChatModel`. When switching providers, you can replace the adapter or Spring wiring without forcing controllers and domain services to depend on a vendor-specific SDK.

Never leak `ChatResponse`, `Prompt`, `ChatOptions`, or provider-specific request types into domain models. The adapter is responsible for translating between the application contract and the Spring AI/provider API.

## 4. Build a compatibility matrix

Compare the current provider and target provider against each actual use case. A table like the following can guide migration reviews:

| Capability | Questions to verify | Required tests |
|---|---|---|
| Basic chat | Does the model accept system/user messages and return the expected style of output? | Sample prompts, language handling, empty content, and provider errors |
| Prompt templates | Are placeholders, roles, and message assembly preserved properly? | Inspect rendered prompts or outbound requests |
| Tokens/context | Are context windows and output limits sufficient for requests? | Near-limit requests, usage tracking, and overflow cases |
| Generation options | Are temperature, top-p, stop sequences, and token limits equivalent? | Verify options passed and resulting output behavior |
| Streaming | Is streaming supported, and how are completion/error events represented? | Normal stream, mid-stream interruption, and request cancellation |
| Structured output | Does it support JSON/schema mode or equivalent conversion? | Parsing, schema validation, and missing/wrong-type fields |
| Tool calling | Does the model choose tools and supply valid arguments? | Tool selection, argument schemas, and multi-step call loops |
| Multimodal | Which media types, formats, and limits are supported? | Images/audio/video matching the actual task |
| Metadata | Are usage, finish reason, and request ID returned? | Verify safe handling whether metadata is present or absent |
| Operations | How do timeouts, quotas, rate limits, and `Retry-After` behave? | 401/403/404/429/5xx errors, timeouts, and backoff |
| Security | Which endpoints receive data and under what policies? | Inspect endpoint configuration, secrets, and redacted logs |

Mark each capability as `required`, `optional`, or `unused` for the use case. If a required capability is unsupported by the target provider, revise the design or pick another provider before migrating. You do not need to test features the application does not use, though you should document why items are marked `unused`.

## 5. Switch providers via configuration and dependency injection

### One provider per deployment environment

If each deployment uses a single provider, choose the corresponding starter and configuration via profiles or environment variables. The application injects the auto-configured `ChatModel` and builds the `ChatClient` used inside the adapter.

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

When switching starters/profiles, Spring AI can instantiate a different `ChatModel` while use cases keep using the same application interface. Even so, verify bean wiring, property binding, and the new provider's behavior in a test environment.

### Multiple providers in the same process

If the application needs multiple providers simultaneously, declare beans and adapters explicitly. Use `@Qualifier`, `@Primary`, or conditional configuration to prevent Spring from injecting the wrong model. You can create dedicated adapters per task or a factory restricted to an approved provider list.

Never let a controller accept an arbitrary provider name and dynamically pick beans or initialize clients directly. Map task codes or backend-controlled policies to the appropriate adapter/model. This selection logic should log the actual model/provider used and have tests for each configuration branch.

### Example adapter with `ChatClient`

```java
@Component
public class SpringAiTicketClassifier implements TicketClassifier {
    private final ChatClient chatClient;

    public SpringAiTicketClassifier(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public Classification classify(TicketContent content) {
        String answer = chatClient.prompt()
            .system("Classify the ticket according to the provided label list.")
            .user(content.value())
            .call()
            .content();

        return Classification.parseAndValidate(answer);
    }
}
```

This is a condensed example. For structured output, the adapter can use Spring AI's structured-type conversion mechanism or parse and validate against a dedicated schema. Either way, the application must verify that the returned label belongs to the allowed business set. Never treat free-form model output as an already-validated decision.

## 6. Configuration items to retest after switching providers

### API keys, endpoints, and model IDs

Verify this group first:

- Does the new API key have permission to invoke the selected model and project/region?
- Does the endpoint match the base URL expected by the starter?
- Is a deployment name required instead of a model ID?
- Do proxies, gateways, TLS, or custom headers need configuration?
- Are secrets injected into the right environment without leaking into logs?

Do not reuse keys or endpoints from the old provider when the new provider expects different credentials. If an API-compatible gateway sits in front, verify that the gateway supports every path and feature sent by the adapter.

### Generation parameters

Recheck temperature, top-p, frequency/presence penalties, stop sequences, seed (if supported), output token limits, and provider-specific options. Some providers ignore unsupported options, some return errors, and others apply different defaults. Identical numeric values also do not guarantee identical randomness or style.

Do not copy all `ChatOptions` from the old provider to the new provider. Build a mapping table:

| Application intent | Old provider | New provider | Action |
|---|---|---|---|
| Limit output length | Option A | Option B or unsupported | Verify semantics and units |
| Tune randomness | Option C | Option D | Evaluate against sample prompts |
| Stop on sequence | Supported/not | Supported/not | Test output and stop behavior |
| Select model | Model ID | Deployment/alias | Verify permissions and actual model |

Names A/B/C/D are placeholders during migration, not actual Spring AI option names.

### Tokens and context windows

Tokenizers can differ between models. The same prompt may consume different numbers of tokens, especially with Vietnamese text, source code, JSON, proper nouns, and multimodal content. Context windows, input limits, and output limits can also differ.

Recheck:

- Budgets for the system prompt, user question, history, RAG context, and tool schemas.
- Actual token counts reported by the provider after requests, if available.
- Output limits and headroom reserved for responses.
- Behavior when a request exceeds limits or output is truncated.
- How the new provider counts tokens or media units.

Do not rely on character counts to guarantee a request fits within token limits. Without a matching tokenizer, apply conservative estimates with a safety margin, then calibrate from observed usage.

### Prompts and message roles

Providers may interpret system instructions, developer messages, or roles differently. Some providers support specific roles or message ordering rules. When changing adapters, inspect rendered prompts after templating, message ordering, placeholder escaping, and untrusted-input handling.

In particular, never place API keys or secrets into prompts. If prompts include retrieved data, preserve clear boundaries between system instructions and document content. Do not assume the new model obeys prompts identically to the old one; re-evaluate prompt injection and malformed-output cases.

## 7. Retesting streaming, structured output, tools, and media

### Streaming

Verify whether the new provider supports streaming through the active adapter, how chunks are emitted, and how errors are surfaced. Test at least:

- Normal stream completion and accurate content assembly by the application.
- Provider disconnecting or emitting an error mid-stream after several chunks.
- User canceling the request and the application releasing resources.
- Output token limits truncating content mid-response.
- Safe handling when completion metadata or finish reason is absent.

Streaming only changes how content is delivered; it does not eliminate token limits or output generation costs.

### Structured output

If the application requires JSON or mapping to Java records/POJOs, verify whether the new provider supports JSON mode, schema-constrained output, or an equivalent mechanism needed by the application. Providers can differ in how schemas are passed and how strictly they are enforced.

Test valid JSON, missing fields, wrong types, out-of-enum values, truncated strings, and explanatory prose outside JSON. Always validate outputs against schemas and business rules in the backend. Successful parsing alone does not prove the content is accurate.

### Tool calling

Verify whether the new provider supports tool calling, parameter schemas, multi-tool selection, and multi-step call loops. Some models emit arguments in different formats or fail to select a tool for the same prompt where the previous provider succeeded.

Test cases where the model picks the right tool, picks an inappropriate tool, passes invalid arguments, skips tools when none are needed, and where a tool returns an error. The backend must validate permissions and arguments before executing; the model must never grant itself privileges.

### Multimodal

If the use case sends images, audio, or video, confirm the new model/provider supports the exact media types, MIME types, file sizes, resolutions, durations, and payload formats. Never assume every chat model accepts media. Check media pricing and token accounting, as usage rules may differ from text requests.

If the application uses embeddings or vector stores, treat that as a separate pipeline to evaluate. Switching chat providers does not automatically require switching embedding models; however, if you change embedding models, check vector dimensions, similarity metrics, vector distributions, and compatibility with already-indexed data. Never mix vectors from incompatible embedding models in the same index without a re-indexing plan.

## 8. Error handling, retries, and metadata

Similar HTTP codes do not necessarily carry identical detailed meanings across providers. Normalize errors inside the adapter into application error types, such as `AuthenticationFailure`, `RateLimitExceeded`, `ProviderUnavailable`, `InvalidModelConfiguration`, `ContextLimitExceeded`, or `InvalidModelOutput`.

| Error category | What to verify after switching providers |
|---|---|
| Authentication/authorization | How credentials, project, scope, and region are passed |
| Model/endpoint | Model ID, deployment name, base URL, and API path |
| Rate limits/quotas | `Retry-After` headers, per-minute/per-day quotas, and billing |
| Transient errors | Distinguish 5xx, timeouts, connection resets, and non-retryable errors |
| Context/output limits | How the provider signals overflow and the finish reason on truncation |
| Invalid content | Parse/schema failures and how the adapter represents responses |

Only retry recoverable errors, with backoff and a bounded attempt count. Never retry authentication errors, nonexistent models, or context-window overflows indefinitely without modifying the request. Avoid stacking retries across the HTTP client, adapter, and use case simultaneously, which multiplies request attempts.

Inspect `ChatResponse` metadata, especially usage, finish reason, and request ID. Some providers populate all fields, while others omit certain fields or only include them in synchronous mode. Code must handle missing metadata gracefully without treating an otherwise successful request as failed.

## 9. Security and privacy when switching providers

Switching providers can alter where data is sent, processing regions, retention durations, terms of service, and access control mechanisms. Before routing production data, confirm the target provider is authorized to process that data classification under organizational policies and applicable regulations.

Items to review:

- New secrets are provisioned separately, least-privileged, and covered by rotation procedures.
- Target endpoints are on the allowlist and use valid TLS.
- Sensitive data is minimized or masked before sending.
- Logs, traces, and metrics never record API keys, Authorization headers, or prompts containing unnecessary personal data.
- Fallbacks do not accidentally route the same data to an unapproved provider.
- Tool arguments and outputs are validated on the backend before use.

Never treat a new provider as equivalent in privacy solely because it exposes a compatible API. Data handling policies must be evaluated independently of technical compatibility.

## 10. Comparing quality, cost, and latency

A new provider may generate different outputs for the exact same prompt. LLM output is non-deterministic; comparing a handful of isolated answers is not enough to conclude which provider is better.

Prepare an evaluation set representative of real workloads, including:

- Typical prompts and long prompts near limits.
- Vietnamese, English, source code, and special-character inputs if the application handles them.
- Missing-data cases, ambiguous inputs, and noisy content.
- Structured output, tool calls, or media if required by the feature.
- Error and recovery scenarios.

Measure the right metrics:

- Completion rate and valid-output rate.
- Quality according to business criteria or human review.
- Input/output tokens, estimated cost, and retry counts.
- Median response time and high percentiles.
- Error rate, rate-limit rate, and timeout rate.

Compare on the same dataset and under the same criteria. If the model uses random sampling, run multiple trials or configure parameters suited to the evaluation goal. Do not pick a provider based solely on per-token price; real cost also depends on prompt length, retries, media usage, latency, and output quality.

## 11. Phased rollout

A provider migration workflow can proceed as follows:

```mermaid
flowchart TD
    A[Define use case contract] --> B[Build compatibility matrix]
    B --> C[Prepare new config and secrets]
    C --> D[Test adapter and bean wiring]
    D --> E[Run functional and integration tests]
    E --> F[Evaluate quality, cost, and latency]
    F --> G{Meets criteria?}
    G -- No --> H[Adjust or keep current provider]
    G -- Yes --> I[Canary or phased rollout]
    I --> J[Monitor errors and usage]
    J --> K{Stable?}
    K -- No --> L[Roll back configuration]
    K -- Yes --> M[Complete migration]
```

Keep the previous provider ready during the canary phase if cost and architecture permit. Monitor error rates, latency, token usage, and output quality for the traffic slice shifted to the new provider. Define rollout halt thresholds and rollback decision owners in advance.

Rollback itself must be tested. Retain old secrets, endpoints, and model configurations per secret-management policies; do not expire old configurations until the new provider is proven stable. If you modified data or schemas coupled to the previous model, prepare a corresponding recovery plan.

## 12. Retesting and configuration checklist

Before completing the migration, walk through this checklist:

- [ ] Provider starter and Spring AI version match application dependencies.
- [ ] API key, project, region, and access permissions are verified.
- [ ] Base URL, path, proxy, TLS, and gateway work properly.
- [ ] Model ID or deployment name is accurate and authorized.
- [ ] Generation options are mapped; unsupported options are handled explicitly.
- [ ] Context window, input/output token limits, and safety margins are recalculated.
- [ ] Prompt templates, message roles, and data escaping are verified.
- [ ] Streaming completion, mid-stream errors, and cancellation are tested.
- [ ] Structured output is validated against schemas and business rules.
- [ ] Tool calling and tool execution permissions are tested if used by the use case.
- [ ] Images, audio, video, and embeddings are tested if used by the use case.
- [ ] Authentication, quota, rate limit, timeout, and context limit errors are normalized.
- [ ] Usage metadata, finish reason, and request ID are handled whether present or absent.
- [ ] Secrets, endpoints, outbound data, and logs meet security requirements.
- [ ] Quality, cost, and latency benchmarks meet acceptance criteria.
- [ ] Canary rollout, monitoring, and rollback are ready.

## Conclusion

Spring AI reduces coupling to individual vendor APIs, but it does not eliminate differences between providers and models. When migrating, start from the business contract, separate shared configuration from provider-specific settings, build a compatibility matrix, and retest the exact capabilities your application uses.

Items that commonly require re-verification include API keys, endpoints, model IDs, generation options, token budgets, prompt roles, streaming, structured output, tool calling, media, metadata, error handling, retries, security, cost, and latency. Phased rollout with clear acceptance criteria and a tested rollback plan helps surface differences early, protect data, and keep Spring AI features stable.
