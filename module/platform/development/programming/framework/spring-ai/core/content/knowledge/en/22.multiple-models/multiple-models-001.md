# When Multiple ChatModels Are Needed in the Same Application

A Spring Boot application may need multiple chat models because different tasks have different requirements for quality, speed, cost, multimodal capabilities, or data processing location. For example, a small and fast model may be suitable for classifying tickets; a stronger model may handle long-form analysis; an on-premises model may be used for data that is not permitted to leave the organization. Spring AI enables an application to work with multiple `ChatModel` implementations, then create separate `ChatClient` instances or route requests to the appropriate model.

Having multiple AI features does not automatically mean you need multiple models. A single `ChatModel` can serve multiple prompts and multiple `ChatClient` instances with different system instructions/options. Only add models when there is a clear requirement that a single model cannot adequately satisfy in terms of capability, quality, performance, cost, reliability, or data policy.

## 1. ChatModel and ChatClient in a Multi-Model Architecture

`ChatModel` is the abstraction that executes calls to a chat model/provider and returns a `ChatResponse`. `ChatClient` is the fluent API that helps build prompts, configure options/advisors, and call a specific `ChatModel`.

A `ChatClient` created from a `ChatModel` uses that model as its backend. Creating multiple `ChatClient` instances from the same `ChatModel` separates prompts, default system messages, or advisors by task; this does not create new models. To use two different models/providers, the application needs two separate `ChatModel` beans and must wire the right client to each bean.

```mermaid
flowchart TD
    A[Spring Boot application] --> B[Task router]
    B --> C[Fast ChatClient]
    B --> D[Reasoning ChatClient]
    B --> E[Vision ChatClient]
    C --> F[Fast ChatModel]
    D --> G[Reasoning ChatModel]
    E --> H[Vision ChatModel]
    F --> I[Provider A]
    G --> J[Provider B]
    H --> K[Provider C]
```

The diagram shows an illustrative architecture. Models can come from multiple providers, multiple deployments of the same provider, or multiple model IDs within the same system. Actual capabilities depend on the model, endpoint, region, and starter version, not just the provider name.

## 2. When Is One ChatModel Enough?

A single model is usually enough if tasks have similar requirements and that model meets:

- Output quality reaches the threshold for the primary tasks.
- Latency and throughput meet the expected load.
- Cost stays within budget.
- Context window and output limits are appropriate.
- The provider supports required capabilities such as streaming, structured output, tool calling, or image input.
- Data policies allow sending content to that endpoint.

If differences between tasks are only in the prompt or output format, you can create multiple `ChatClient` instances from the same `ChatModel`. For instance, a summarization client, a classification client, and an explanation client can share the same backend model while having their own system instructions, advisors, and output contracts.

## 3. Common Reasons to Use Multiple ChatModels

### 3.1. Splitting Tasks by Complexity

Simple tasks such as classification, field extraction, or sentence normalization can use a fast, cost-effective model. Tasks that require synthesizing multiple documents, handling long requests, or multi-step analysis may need a stronger model.

Do not send every request to the most expensive model if the incremental quality does not provide commensurate value. Define task groups and quality criteria before routing.

### 3.2. Different Capabilities

One model may support image input, tool calling, or schema-based structured output; another model may only support text chat. If an application has image analysis tasks, text chat tasks, and tasks requiring tool calls, you can select models based on actual capabilities.

Do not infer capabilities from the general provider. Check the model ID, endpoint, and API version. A single provider may have text-only models and multimodal models with different limits.

### 3.3. Balancing Cost and Latency

Small models can be cheaper and respond faster, while large models can produce better results for certain tasks. You can use a small model for a screening step and only escalate difficult cases to a stronger model.

Measure cost per request, token usage, time to first chunk, and total completion time. Do not compare list prices alone; long prompts, long outputs, retries, and tool calls also affect total cost.

### 3.4. Security and Data Processing Location Requirements

Some data can be sent to an approved cloud service; other data may need to be processed by an internal model or dedicated deployment. Using multiple models helps separate flows by data classification, but the backend must enforce the policy before choosing a model.

Do not let a model decide on its own whether data may leave the system. Check permissions, tenant, processing region, and provider configuration in the service/router.

### 3.5. Fallback When a Provider Fails

A fallback model/provider can help maintain service availability when the primary model fails or hits quota limits. Fallback must be explicitly designed: the fallback model must satisfy the minimum capabilities, data policies, and output contract of the task.

Fallback is not always safe. If the primary model fails due to an invalid request, moderation block, or data exceeding limits, switching to another provider usually does not solve the root cause. Only fall back for appropriate transient errors such as timeouts or certain service errors.

## 4. Multiple ChatClients Do Not Mean Multiple ChatModels

Example of one model used for two tasks:

```java
@Configuration
class SingleModelClientsConfiguration {

    @Bean("summaryClient")
    ChatClient summaryClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
                .defaultSystem("Summarize concisely, preserving key facts.")
                .build();
    }

    @Bean("classificationClient")
    ChatClient classificationClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
                .defaultSystem("Classify the content according to the exact taxonomy provided.")
                .build();
    }
}
```

The two clients have different default prompts but receive the same `ChatModel` bean. This approach is useful when you need to separate configuration by task without adding another provider/model.

If you only change the model ID in request options, behavior depends on the provider and how the adapter supports model selection. That approach is not equivalent to configuring multiple independent `ChatModel` beans, especially when the models reside on different providers or have separate credentials, endpoints, and capabilities.

## 5. Registering Multiple ChatModel Beans

When multiple backend models are needed, create separate `ChatModel` beans and name them clearly. Each bean is configured with its corresponding provider/model/options. Then create each `ChatClient` from the appropriate model.

Illustrative example at the client layer:

```java
@Configuration
class MultiChatModelClientConfiguration {

    @Bean("fastChatClient")
    ChatClient fastChatClient(
            @Qualifier("fastChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }

    @Bean("reasoningChatClient")
    ChatClient reasoningChatClient(
            @Qualifier("reasoningChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }
}
```

`fastChatModel` and `reasoningChatModel` are two `ChatModel` beans that the application needs to configure from a provider starter or instantiate using a provider-specific API. The code snippet focuses on how models are wired to clients; it does not assume a single common constructor/provider-specific builder across all implementations.

In some Spring AI versions/configurations, auto-configuration may automatically create a default model when a corresponding starter is present. When adding multiple providers or declaring beans manually, check the auto-configuration conditions and avoid accidentally creating two beans without explicit qualifiers. The exact way to instantiate a `ChatModel` depends on the provider and dependency version.

### 5.1. Using Qualifier When Injecting

When the Spring context contains multiple beans of type `ChatModel`, injecting by type alone can cause an error because a unique bean cannot be resolved. Use `@Qualifier` to select the right bean:

```java
@Service
class AnalysisService {
    private final ChatModel reasoningModel;

    AnalysisService(@Qualifier("reasoningChatModel") ChatModel reasoningModel) {
        this.reasoningModel = reasoningModel;
    }
}
```

`@Primary` can mark a default bean for injection points that do not specify a qualifier. It is not a routing mechanism and does not replace explicit model selection for tasks that require a different model.

### 5.2. Separating Configuration by Model

Each model may require its own model ID, endpoint, credentials, timeout, and options. Use clearly namespaced configuration or separate property classes to avoid confusion. Secrets must come from environment variables/secret managers; never commit API keys into source code or configuration files.

Do not reuse a single `ChatOptions` object across models if provider-specific fields or semantics differ. Identify which options are generic and which depend on the implementation.

## 6. Routing Tasks to the Appropriate ChatModel

Controllers should not select beans using arbitrary strings. Create a central service/router that accepts a backend-determined task type and selects the corresponding client.

```java
public enum AiTask {
    CLASSIFICATION,
    LONG_FORM_ANALYSIS
}

@Service
class AiTaskRouter {
    private final ChatClient fastClient;
    private final ChatClient reasoningClient;

    AiTaskRouter(
            @Qualifier("fastChatClient") ChatClient fastClient,
            @Qualifier("reasoningChatClient") ChatClient reasoningClient) {
        this.fastClient = fastClient;
        this.reasoningClient = reasoningClient;
    }

    String execute(AiTask task, String input) {
        return switch (task) {
            case CLASSIFICATION -> fastClient.prompt()
                    .user(input)
                    .call()
                    .content();
            case LONG_FORM_ANALYSIS -> reasoningClient.prompt()
                    .user(input)
                    .call()
                    .content();
        };
    }
}
```

This is an example of routing by an application-defined task type. If users are allowed to choose a mode, map the choice to an enum/allowlist and verify permissions and quotas before calling the model. Never accept arbitrary bean names, endpoints, or model names directly from the request.

### 6.1. Routing by Capability

You can model task requirements using capabilities such as text, vision, tool calling, structured output, or streaming. The router inspects each model's declared capabilities and selects an eligible model. The capability registry must be configured and verified; do not assume a model supports every feature just because the provider supports that feature on a different model.

### 6.2. Routing by Data Policy

Before selecting a model, classify data by policy: public, internal, confidential, or restricted according to the application's taxonomy. Each data class is only permitted to go to approved models/deployments. The router must receive trustworthy classification metadata from the backend, not ask the model itself to evaluate whether data can be sent.

## 7. Controlled Fallback and Redundancy

You can build a flow that calls the primary model, then falls back to a backup model on transient errors:

```java
String answerWithFallback(String input) {
    try {
        return primaryClient.prompt()
                .user(input)
                .call()
                .content();
    } catch (TransientAiException ex) {
        return fallbackClient.prompt()
                .user(input)
                .call()
                .content();
    }
}
```

`TransientAiException` is an illustrative application-defined exception representing errors eligible for retry/fallback; Spring AI/providers may throw different exception types. Classify actual exceptions before mapping them to this group.

Do not fall back on every exception. The following cases usually require stopping and handling separately:

- Invalid input or input exceeding limits.
- Authentication/authorization failure.
- Content rejected by moderation.
- Output failing business validation.
- Required capability missing on the fallback model.

Fallback can change quality, formatting, or how the prompt is interpreted. Test the fallback model against the same evaluation suite and verify that it can satisfy the output contract. For tool calling or side effects, enforce idempotency and do not execute an action twice merely because a model call timed out.

## 8. Circuit Breakers, Timeouts, and Load Limiting

When running multiple models, each provider may have different quota limits, latencies, and health states. You can apply timeouts, bounded retries, circuit breakers, and bulkheads per model/provider.

- **Timeout:** limits wait time for each task.
- **Retry:** only retries transient errors, using backoff and a maximum retry count.
- **Circuit breaker:** temporarily stops calling a consistently failing backend to avoid amplifying outages.
- **Bulkhead/concurrency limit:** caps concurrent requests per provider.
- **Fallback:** selects a backup backend when policy permits.

Do not configure the same timeout/retry for every model if their characteristics differ. Image generation models, long reasoning models, and short classification models have different latency profiles. Track errors and latencies per model to tune them.

## 9. Comparing Models Using Evaluation Data

Before adding a model, define the rationale and measure the benefit. An evaluation matrix can include:

| Criterion | How to Measure |
|---|---|
| Quality | Rubric or labeled dataset per task |
| Latency | Time to first response/chunk and total duration |
| Cost | Token usage, provider pricing, retries, and auxiliary costs |
| Reliability | Success rate, timeouts, rate limits, and parse errors |
| Capability | Structured output, vision, tools, streaming per specific model |
| Security/data | Region, retention, encryption, and approved policies |
| Operations | Quotas, concurrency limits, SLA, and fallback readiness |

Do not pick a model based on a single good example response. Use a representative input set, evaluate multiple runs when outputs are non-deterministic, and compare per task type. When changing model versions or providers, re-run regression evaluations.

## 10. Keeping Output Contracts Stable Across Models

Two models may phrase responses differently or support structured output differently. If multiple models serve the same business API, the service should normalize results into the application's DTO/schema.

For example, every ticket classification model must return a `TicketClassification` containing category, urgency, and summary. After receiving the result, the backend validates enums, required fields, lengths, and business rules. If a fallback model cannot produce the exact schema, it is not a valid fallback for that task.

Do not expose provider-specific metadata to controllers or clients unnecessarily. Separate observability metadata from the public business response.

## 11. Advisors, Memory, and Tool Calling in a Multi-Model Architecture

Each `ChatClient` can have different default advisors, system messages, and options. When multiple clients use different models, clarify:

- Which advisors apply to which tasks.
- Whether memory/conversation IDs are shared or must be isolated.
- Which tool callbacks are permitted for each model.
- Whether tools are compatible with that provider/model.
- Whether structured output converters behave consistently.
- How streaming and metadata are handled.

Do not share memory between two flows just because they belong to the same user. If two tasks need shared history, use the same conversation store with clear access controls and schema; if they serve different purposes, separate conversations or contexts to avoid mixing data.

With tool calling, the model only proposes tool calls; the backend still validates arguments, permissions, and side effects. Do not grant broader permissions to a model just because it is stronger or acting as a fallback.

## 12. Observability for Multiple ChatModels

Every request should be traceable to the actual model/provider used. Useful fields include:

- Task type and route/policy version.
- Bean/model/provider ID.
- Prompt version and option profile.
- Latency, time to first token, and total duration.
- Usage/tokens/cost when metadata is returned by the provider.
- Retries, fallback, circuit breaker state, and final error.
- Validation or structured output parsing outcome.

Do not log prompts/responses containing sensitive data unless necessary. Avoid using unique conversation IDs or user IDs as high-cardinality metric labels. When fallback occurs, record both the primary model that failed and the fallback model that produced the result, without leaking credentials or private endpoints.

## 13. Testing Configuration and Routing

Recommended test groups:

1. **Spring context test:** verify `ChatModel` and `ChatClient` beans are created and qualifiers point to the intended models.
2. **Router unit test:** each task selects the right client; invalid inputs are rejected before calling a model.
3. **Options/config test:** model IDs, provider options, and profiles bind correctly.
4. **Capability test:** the selected model supports the features required by the task.
5. **Fallback test:** only eligible transient errors trigger fallback; policy/validation errors do not switch models.
6. **Contract test:** models return results that map to and validate against the shared DTO.
7. **Integration test:** make controlled calls to real providers to verify endpoints, credentials, and metadata.
8. **Evaluation test:** compare quality, latency, and cost across a representative dataset.

Unit tests can mock `ChatModel`/`ChatClient` without API keys or network access. Integration tests should run under a separate profile with bounded quotas. Do not call all providers on every default build.

## 14. Security and Cost Control

Multiple models increase the number of credentials, endpoints, quotas, and data policies to manage. You should:

- Store credentials in a secret manager or environment variables.
- Isolate permissions per provider/deployment whenever possible.
- Use backend-managed model allowlists and routes.
- Check tenant, data class, and region before selecting a model.
- Bound tokens, duration, concurrency, and fallback count.
- Set budgets per user/tenant/task.
- Never allow clients to supply arbitrary provider URLs or options.
- Track which model receives which data and retain necessary audit metadata.

If the primary model and fallback model have different data retention policies, fallback could send data to an unapproved destination. The router must enforce policy before switching backends, even when fallback is only intended to improve availability.

## 15. Hands-On Exercise: Routing Two ChatModels by Task

Build a Spring Boot service with two models:

1. Configure `fastChatModel` for short classification tasks.
2. Configure `reasoningChatModel` for long-form analysis tasks.
3. Create `fastChatClient` and `reasoningChatClient` using the corresponding model bean via `@Qualifier`.
4. Create an `AiTask` enum and a router service mapping tasks to clients.
5. For `CLASSIFICATION`, require output matching a DTO with a category enum.
6. For `LONG_FORM_ANALYSIS`, use an appropriate prompt and output limit.
7. Add validation to prevent requests from specifying arbitrary model IDs or endpoints.
8. Simulate a primary model timeout and fall back only on permitted transient errors.
9. Record model/provider, latency, usage, and route in sanitized logs/metrics.
10. Run a shared evaluation suite to compare quality, cost, and latency between the two models.

The exercise is complete when each task routes to the right model, beans are never mixed up, outputs uphold the business contract, and fallback complies with both capabilities and data policies.

## 16. Self-Assessment Checklist

- [ ] I can explain when one `ChatModel` is enough and when multiple models are needed.
- [ ] I distinguish multiple `ChatClient` instances sharing one model from multiple independent `ChatModel` beans.
- [ ] I justify multiple models based on capability, quality, latency, cost, or data policy.
- [ ] I register and inject multiple beans using explicit names/`@Qualifier`.
- [ ] I understand that `@Primary` only selects a default bean and does not perform routing.
- [ ] I create each `ChatClient` bound to the right `ChatModel`.
- [ ] I route by task/capability/policy on the backend, not by arbitrary model names from the client.
- [ ] I design conditional fallback and do not retry policy or validation errors.
- [ ] I keep output contracts stable and validate outputs from every model.
- [ ] I verify advisors, memory, tool calling, and structured output per model.
- [ ] I observe the actual model/provider, cost, latency, retries, and fallback.
- [ ] I have tests for configuration, routing, fallback, contracts, and evaluation.

Upon completing the checklist, learners can decide whether multiple `ChatModel` beans are warranted, configure multiple backends in Spring Boot, route tasks in a controlled manner, and operate them according to quality, cost, reliability, and data policy criteria.
