# Failover Between Models and Switchover Conditions

## Learning Objectives

After this lesson, you will be able to:

- Explain the purpose of failover when an application uses multiple chat models.
- Distinguish failover across models/providers from retries on the same provider.
- Register multiple `ChatModel` beans and create corresponding `ChatClient` instances in Spring Boot.
- Build a policy defining which errors permit switching to a fallback model.
- Combine timeouts, circuit breakers, bounded retries, and an overall request budget.
- Ensure the fallback model meets capability, data, format, and privacy requirements.
- Handle failover properly for structured output, tool calling, and streaming.
- Record the actual model used, switchover reason, cost, and quality for operations.

## Why Is Model Failover Needed?

A Spring AI application may rely on a primary model or provider to answer questions, classify requests, or extract data. That provider can become temporarily unavailable, overloaded, return rate-limit errors, or time out. If every request depends on a single endpoint, an outage at that endpoint can disrupt all AI features.

Failover allows the application to route a request to another model or provider when predefined conditions are met. The goal is to maintain service availability within product-acceptable bounds for quality, cost, security, and response time.

Failover does not mean forwarding a prompt to another model on every error. Errors can stem from invalid input data, missing permissions, misconfiguration, or policy violations. Those errors are rarely solved by switching models. Unconditional switching can also send data to an unapproved provider or produce unexpected business behavior.

## Distinguishing Retry, Failover, and Routing

These three mechanisms are often used together but serve different purposes:

| Mechanism | Action | When to Use |
|---|---|---|
| Retry | Re-send the request to the same model/provider. | Transient errors likely to self-resolve, such as brief network errors or rate limits after a wait. |
| Failover | Switch the request to a backup model/provider. | Primary model is unavailable or cannot respond within the time budget, and an approved alternative exists. |
| Routing | Select the right model up front based on task or requirements. | Different tasks require different capabilities, costs, latencies, or modalities. |

For example: a simple classification task can be routed to a small, fast model; long-form analysis is routed to a higher-capability model. If the small model becomes overloaded, the system may retry once and then fail over to an approved equivalent model.

Do not use failover to mask persistent configuration errors. If an API key is wrong, a model ID does not exist, or an endpoint is misconfigured, switching providers can hide the defect and create unexpected costs.

## Application-Level Failover Architecture

Spring AI provides the `ChatModel` and `ChatClient` abstractions for invoking models. Deciding when to switch providers typically belongs in an application orchestration layer or an integrated resilience library. Never assume any `ChatClient` automatically has a fallback provider just because multiple starters are on the classpath.

A common architecture:

```mermaid
flowchart TD
    A[Business request] --> B[Model routing / Failover policy]
    B --> C{Primary circuit open?}
    C -- No --> D[Primary ChatClient]
    C -- Yes --> H[Fallback eligibility]
    D --> E{Outcome?}
    E -- Success --> Z[Return result]
    E -- Transient error --> F{Retry allowed?}
    F -- Yes --> D
    F -- No --> H
    H --> I{Failover allowed?}
    I -- No --> X[Return normalized error]
    I -- Yes --> J[Fallback ChatClient]
    J --> K{Outcome?}
    K -- Success --> Z
    K -- Failure --> X
```

The orchestration layer is responsible for:

- Selecting the primary model based on the task.
- Normalizing provider exceptions into internal failure categories.
- Checking policy permission before sending data to a fallback model.
- Bounding retry counts, attempted providers, and total elapsed time.
- Recording the actual model/provider used and the reason for switching.
- Returning a clear error if no eligible model remains available.

## Registering Multiple ChatModels in Spring Boot

Each provider needs its own starter dependency and configuration matching your Spring AI version. When an application has multiple `ChatModel` beans, name them explicitly and use `@Qualifier` to select the right model.

Example configuring two clients from models auto-configured or registered by the application:

```java
@Configuration
public class AiClientConfiguration {

    @Bean("primaryChatClient")
    ChatClient primaryChatClient(
        @Qualifier("primaryChatModel") ChatModel primaryModel
    ) {
        return ChatClient.builder(primaryModel).build();
    }

    @Bean("fallbackChatClient")
    ChatClient fallbackChatClient(
        @Qualifier("fallbackChatModel") ChatModel fallbackModel
    ) {
        return ChatClient.builder(fallbackModel).build();
    }
}
```

`primaryChatModel` and `fallbackChatModel` are illustrative bean names. They must be created from real provider configurations or dedicated Java configuration. If a starter creates only a single default `ChatModel` bean, configure the second provider/model bean according to its adapter's documentation. Never declare two beans of the same type without `@Qualifier` or an explicit default selection rule.

Both clients can be injected into an orchestration service:

```java
@Service
public class ModelFailoverService {

    private final ChatClient primaryClient;
    private final ChatClient fallbackClient;

    public ModelFailoverService(
        @Qualifier("primaryChatClient") ChatClient primaryClient,
        @Qualifier("fallbackChatClient") ChatClient fallbackClient
    ) {
        this.primaryClient = primaryClient;
        this.fallbackClient = fallbackClient;
    }
}
```

The application can build separate clients with distinct system messages, options, and advisors. This ensures the fallback model is properly tuned for the task rather than merely swapping endpoints.

## Defining Failover Eligibility Conditions

Before switching models, classify the failure cause. Do not simply catch any `RuntimeException` and invoke fallback.

### Errors Typically Eligible for Failover

- Primary provider is unreachable or the connection drops.
- Request times out because the provider responds too slowly, while sufficient total budget remains.
- Provider returns a transient service error, such as certain 5xx responses.
- Provider returns a rate-limit error whose `Retry-After` exceeds the request budget, when the fallback model has quota and is approved.
- The primary provider's circuit breaker is open due to consecutive failures.

These situations still require checking policy, fallback provider capabilities, and the overall deadline. For example, if a request only has 100 ms left before its deadline and the fallback model takes several seconds, failover is pointless.

### Errors That Should Not Trigger Automatic Failover

- Malformed prompt or input data.
- Request exceeds limits because the application sent too many tokens or an invalid payload.
- User lacks authorization for the task.
- Content rejected by safety policies.
- Persistently misconfigured API key or authentication settings.
- Fallback model does not support required modalities, tools, or response formats.
- Invalid structured output caused by flawed prompt/schema or business logic.
- Model response fails quality criteria without a reliable automated evaluator to justify switching models.

Some 4xx errors reflect rate limits or quotas; some 5xx errors reflect transient outages. An HTTP status code alone is not always enough. Use error codes, headers, exception types, and request context to classify failures.

## Normalizing Provider Errors

Each adapter may wrap HTTP or network failures in different exception types. The orchestration layer should map them into an internal failure model, for example:

```java
public enum AiFailureKind {
    TRANSIENT_NETWORK,
    TIMEOUT,
    RATE_LIMITED,
    PROVIDER_UNAVAILABLE,
    AUTHENTICATION,
    INVALID_REQUEST,
    CAPABILITY_MISMATCH,
    CONTENT_POLICY,
    UNKNOWN
}
```

```java
public interface AiFailureClassifier {
    AiFailureKind classify(Throwable error);
}
```

`AiFailureClassifier` inspects root causes and error metadata exposed by the adapter. Exact mappings must be based on the exceptions thrown by the integrated providers. Avoid classifying by matching error message substrings, as messages can change across versions or locales.

A failover policy can start with an allowlist:

```java
public boolean mayFailover(Throwable error) {
    return switch (failureClassifier.classify(error)) {
        case TRANSIENT_NETWORK,
             TIMEOUT,
             RATE_LIMITED,
             PROVIDER_UNAVAILABLE -> true;
        case AUTHENTICATION,
             INVALID_REQUEST,
             CAPABILITY_MISMATCH,
             CONTENT_POLICY,
             UNKNOWN -> false;
    };
}
```

This is a sample policy. Production systems may handle `UNKNOWN` under separate rules, but unclassified errors should never switch providers by default.

## Synchronous Failover Orchestration Example

For tasks returning a complete response, failover can run in the service before returning the response to the user:

```java
public String complete(String question) {
    try {
        return primaryClient.prompt()
            .user(question)
            .call()
            .content();
    } catch (RuntimeException primaryError) {
        if (!failurePolicy.mayFailover(primaryError)) {
            throw primaryError;
        }

        return fallbackClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

This example highlights the decision point. In production, add timeouts, circuit breakers, bounded retries, logging/metrics, an overall deadline, and fallback failure handling. Do not let a fallback exception completely overwrite the original error cause; preserve both for diagnostics.

An internal response object can record the result's origin:

```java
public record AiCompletion(
    String content,
    String provider,
    String model,
    boolean fallbackUsed
) {}
```

When using `ChatResponse`, you can read model metadata if provided by the provider:

```java
ChatResponse response = selectedClient.prompt()
    .user(question)
    .call()
    .chatResponse();

String content = response.getResult().getOutput().getText();
String actualModel = response.getMetadata().getModel();
```

Model metadata may be absent or represented differently across adapters. Record the chosen provider and route from application configuration alongside actual metadata when available.

## Combining Retries and Circuit Breakers

Retries and circuit breakers address two different problems:

- Retries re-attempt a small number of transient failures.
- Circuit breakers stop the application from continuing to call a consistently failing provider.

A circuit breaker typically has three states:

| State | Behavior |
|---|---|
| Closed | Requests are sent to the provider; failures are recorded in a statistical window. |
| Open | New requests fail fast for a configured duration. |
| Half-open | A limited number of trial requests are allowed to determine whether the provider has recovered. |

You can use Resilience4j or an equivalent resilience mechanism to protect each provider. Configure a separate circuit breaker per model/provider; sharing one breaker across all models allows one provider's outage to block healthy providers.

The order of retries and failover must be designed deliberately. A common strategy is to perform very few retries for transient errors on the primary provider, then check failover conditions and switch to the backup provider. Never nest unbounded retry layers, as total requests can grow exponentially.

Example structure with a Resilience4j CircuitBreaker:

```java
Supplier<String> primaryCall = CircuitBreaker.decorateSupplier(
    primaryCircuitBreaker,
    () -> invoke(primaryClient, question)
);

try {
    return primaryCall.get();
} catch (RuntimeException error) {
    if (!failurePolicy.mayFailover(error)) {
        throw error;
    }

    return fallbackCircuitBreaker.executeSupplier(
        () -> invoke(fallbackClient, question)
    );
}
```

This example assumes two circuit breakers and an `invoke(...)` method are already configured. Set per-call timeouts, concurrency limits, and overall deadline checks. A circuit breaker does not replace a timeout; if requests hang indefinitely, failures may not be recorded in time.

## Capability Requirements for Fallback Models

The fallback model must fulfill the task's contract. Two models both being chat models does not mean they share the same capabilities.

Before allowing a switchover, verify:

- Required language support and output quality.
- Context window large enough for the prompt and conversation history.
- Image/audio input support if the request contains multimodal data.
- Required structured output or JSON schema support.
- Tool calling and required tool-choice mode support.
- Streaming support if the endpoint streams responses.
- Compatibility with the configured request options.
- Compliance with safety, latency, cost, and quota limits.

Never fail over to a text-only model when a request contains images or audio. Never silently drop tool calling or schema constraints just to make fallback succeed. If the fallback model cannot satisfy a mandatory requirement, return a meaningful error or route to another capable model.

## Data Policy and Privacy

Failover can send data to a different organization or processing region. Therefore, fallback providers must be approved under the same data requirements as the primary provider.

Before redirecting a request, verify:

- Whether the provider is authorized to process this data class.
- Whether processing and storage regions meet organizational policy.
- Under what terms data is retained, used for model improvement, or shared.
- Whether personal information must be masked or stripped before sending.
- Whether API keys, tenants, and access permissions are isolated per provider.
- Whether RAG-retrieved content and conversation history may be sent to the fallback provider.

Never automatically fail over from an approved internal endpoint to an unapproved public service. If data policy forbids it, failover must be blocked even when the fallback provider is healthy.

## Structured Output Across Model Switches

Two models can format outputs differently even given the same prompt. With structured output, preserve the schema contract and validate outputs from both primary and fallback models.

Safe workflow:

1. Send the request to the selected model.
2. Receive the complete content.
3. Parse into the Java type or JSON matching the schema.
4. Validate required fields, enums, value ranges, and business rules.
5. Accept the result only when validation passes.

If output parsing fails, it is not necessarily a provider availability issue. It may be a formatting compliance or prompt issue. Only fail over if your evaluation policy permits it and the fallback model has matching capabilities. Never pass a schema-invalid output further into the workflow.

If the primary model's output has already triggered side effects, do not re-run the entire task on the fallback model without idempotency and state checks. Switching models does not undo prior actions.

## Tool Calling and Side Effects

Models can propose tool calls, while the application executes the tools. If a model call returns a tool call, the application must verify the tool name, arguments, user permissions, and business state before executing.

Do not automatically replay the entire conversation to a fallback model after a tool has already executed successfully. If fallback resumes from the same state, preserve tool results and ensure tools are not executed a second time unintentionally.

For tools with side effects such as placing orders, sending emails, processing payments, or mutating data, enforce:

- An idempotency key or unique task identifier.
- Recording execution state before and after tool calls.
- Backend permission checks rather than relying on the model's claims.
- Retrying actions only when certain the prior attempt did not execute or the operation is idempotent.
- Separating model decisions from action confirmation and execution.

Failover should focus on generation steps before side effects occur, or resume from a persisted, verified workflow state.

## Failover for Streaming

Streaming is more complex than full responses because the client may have already received partial content before the primary provider failed.

For example, the primary model already streamed:

```text
"Spring AI lets applications..."
```

Then the connection drops. If the application immediately appends chunks from the fallback model onto the same stream, the answer may become:

```text
"Spring AI lets applications...Spring AI is a framework..."
```

This concatenates two separate generations into an incoherent response. For JSON streaming, concatenating two fragments also produces invalid syntax.

Safe options:

- Only allow failover before emitting the first chunk to the client.
- If an error occurs after data has been emitted, terminate the stream with an error event and instruct the client to start a new request.
- Use an event protocol with `generationId` and a `restart` event so the client discards stale content before receiving the new answer.
- For tasks requiring a complete object, buffer content server-side and emit only after completion, if latency permits.

Never use `onErrorResume` to splice another model's stream into an already-emitting stream without an explicit restart protocol. Client cancellations should also propagate to model requests to avoid wasting resources when the adapter supports cancellation.

## Time and Cost Budgets

Failover can increase total latency and cost because a single request may invoke multiple models. Define the total budget before sending the request:

\[
T_{total} \leq T_{primary} + T_{retry} + T_{fallback} + T_{overhead}
\]

For example, if a business API has an 8-second deadline, you cannot allocate 8 seconds to the primary model and only then start fallback. Partition budgets across steps and stop once insufficient useful time remains.

Recommended limits:

- Separate timeout per provider.
- Overall deadline for the business request.
- Maximum retries per provider.
- Maximum providers attempted in a failover chain.
- Token limits and model allowlists per task.
- Cost caps or quotas per user/tenant.
- Concurrency limits to prevent primary provider outages from overloading the fallback provider.

If many applications simultaneously fail over to a secondary provider during a primary outage, the secondary provider can suffer cascading overload. Circuit breakers, bulkheads, rate limits, and concurrency caps help mitigate this risk.

## Observing and Recording Failover

Every switchover should be observed as an operational event. Useful details include:

- Request ID and pseudonymized tenant/user identifier.
- Selected task or route.
- Primary and fallback providers/models.
- Normalized failover reason.
- Retry count and attempted providers.
- Per-attempt duration and total duration.
- Token usage, estimated cost, and finish reason when available.
- Validation outcome and completion status.
- Circuit breaker state and rate-limit responses.

Do not log API keys, authorization headers, sensitive prompts, or full conversation histories by default. Metrics can track:

- Percentage of requests using fallback.
- Success rates of primary and fallback models.
- Circuit breaker open counts.
- Latency p50/p95/p99 per provider.
- Average cost when failover occurs.
- Valid structured output rate per model.
- Stream failure rates before and after the first chunk.

If the failover rate climbs steadily, investigate the primary provider, timeout settings, quotas, or network health instead of blindly increasing fallback attempts.

## Testing Failover Policies

Do not test only the happy path where primary fails and fallback succeeds. Cover these scenarios:

1. Primary succeeds: fallback is never called.
2. Primary transient network error: retries up to the configured limit.
3. Primary timeout: fails over if deadline remains and policy permits.
4. Primary rate limit: honors `Retry-After` or switches models when appropriate.
5. Primary authentication error: does not silently switch to mask misconfiguration.
6. Invalid input: does not call fallback.
7. Fallback lacks required modality or tools: failover is blocked.
8. Fallback also fails: returns normalized error while preserving causes from both attempts.
9. Circuit breaker open: skips primary and checks fallback eligibility.
10. Schema-invalid structured output: does not pass invalid output into the workflow.
11. Tool already executed: does not execute side effect a second time.
12. Streaming error after first chunk: does not silently concatenate two generations.
13. Deadline or budget exceeded: stops the model call chain.
14. Data policy disallows secondary provider: never sends request to that provider.

Unit tests should mock clients and failure classifiers to verify decisions. Integration tests against real providers should run under a separate profile with bounded quotas and non-sensitive data. Never rely solely on randomly generated text to verify failover.

## Common Pitfalls

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Every error triggers fallback | Catching all exceptions without classification. | Use a transient-error allowlist and explicit policy. |
| Fallback also fails or times out | Missing per-provider timeouts/deadlines and circuit breakers. | Allocate per-provider budgets and limit attempt chains. |
| Sudden cost spike | Stacked retries across layers or simultaneous multi-provider failover. | Bound retries, provider count, tokens, and concurrency. |
| Output behaves differently on fallback | Models differ in capabilities, prompt semantics, or options. | Define contracts, capability matrices, and evaluations per model. |
| Data sent to an unapproved provider | Data residency/retention not checked before failover. | Enforce provider allowlists by data class and tenant. |
| Stream contains duplicated or spliced text | Failover after chunks emitted without a restart protocol. | Only fail over before the first chunk or emit an explicit restart event. |
| Tool executes twice | Retrying/failing over the whole workflow after side effects. | Enforce idempotency and persist tool execution state. |
| Unknown which model served the request | Route and actual metadata not recorded. | Log provider/model, fallback flag, and switchover reason. |

## Key Takeaways

- Retry re-calls the same provider; failover switches to another provider/model; routing chooses the right model up front.
- Fail over only for classified error categories when sufficient deadline, budget, data permissions, and model capabilities remain.
- Use multiple `ChatModel`/`ChatClient` beans with clear bean names and `@Qualifier`.
- Never automatically switch providers for invalid input, authorization failures, policy refusals, or permanent misconfiguration.
- Combine bounded retries, timeouts, circuit breakers, bulkheads, and an overall deadline.
- Fallback models must support all modalities, context sizes, structured outputs, tools, and streaming required by the task.
- Validate fallback outputs just like primary outputs; protect side effects with idempotency.
- Never splice chunks from two generations into one continuous stream without an explicit restart protocol.
- Record the actual provider/model, failover reason, latency, usage, cost, and validation outcome.
