# Routing with Controllable Application Rules

## Learning Objectives

After this lesson, you will be able to:

- Explain why a Spring AI application needs to route requests across multiple models.
- Build model selection rules based on task type, data sensitivity, and capabilities.
- Register multiple `ChatModel` beans and select models via an application-managed policy.
- Distinguish request routing from load balancing and error fallback.
- Design fallback without violating data, cost, or feature constraints.
- Test, observe, and version routing decisions.

## 1. Why Multi-Model Routing Is Needed

A Spring AI application can use multiple models for different needs. Small models often fit classification or short, low-cost queries; stronger models fit multi-step analysis; privately hosted models may be required when data must not leave an internal environment.

If every request calls the same model, the application may overpay for simple tasks, miss latency targets, or send data to an unapproved environment. Routing allows the application to choose a model using explicit business rules.

Common routing signals include:

- **Task type:** short answer, summarization, classification, complex analysis, or data extraction.
- **Data sensitivity:** public, internal, or confidential according to the system's classification.
- **Capabilities:** streaming, structured output, tool calling, vision, or required language support.
- **Operational requirements:** maximum latency, budget, deployment region, and availability status.
- **User/tenant policy:** models permitted by contract and organization configuration.

Model selection decisions should happen at the application layer using trustworthy inputs. Never delegate model, endpoint, or provider selection to user-submitted prompt content.

## 2. Distinguishing Routing, Load Balancing, and Fallback

These three concepts are related but solve different problems:

| Mechanism | Question Answered | Example |
| --- | --- | --- |
| Routing | Which model should this request use? | Classification uses a fast model; confidential data uses an internal model. |
| Load balancing | Among equivalent instances, which instance receives the request? | Distributing requests across three replicas of the same model service. |
| Fallback | When the chosen model fails, which alternative is allowed? | Primary provider times out; the application tries a policy-approved backup model. |

Routing is driven by requirements and policy. Load balancing distributes load across equivalent targets. Fallback is an error-recovery strategy. An application can combine all three, while preserving data and capability constraints whenever switching targets.

Do not label every model switch as fallback. If the application picks a different model up front based on task type, that is routing. If it only switches models after a transient error, that is fallback.

## 3. Application-Layer Routing Architecture

A controllable architecture consists of:

1. **Request context:** server-determined task, tenant, data sensitivity, and capabilities.
2. **Model registry:** list of configured and approved models.
3. **Routing policy:** rules selecting a model matching the request context.
4. **Model adapter:** invokes the selected `ChatModel` or `ChatClient`.
5. **Observability:** records policy version, actual model used, timing, and outcome.

```mermaid
flowchart TD
    A[API Request] --> B[Authenticate and classify data]
    B --> C[Create trusted request context]
    C --> D[Routing policy]
    E[Model registry and capabilities] --> D
    D --> F{Eligible model exists?}
    F -- No --> G[Reject or route to manual handling]
    F -- Yes --> H[Select ChatModel]
    H --> I[Call model]
    I --> J{Transient error?}
    J -- Yes --> K[Evaluate fallback by policy]
    K --> I
    J -- No --> L[Normalize ChatResponse]
    L --> M[Record metrics and return result]
```

The registry describes which models the application may use. The policy decides which model fits. Separating the two lets you adjust priorities without editing business logic across every service.

## 4. Building Request Context from Trusted Sources

Request context must not consist solely of client-declared fields. Key fields must be derived or verified on the server:

- Authenticated user and current tenant.
- Data classification derived from schema, data source, or business policy.
- Task determined by the endpoint or workflow.
- Required capabilities derived from the task's output contract.
- Budget and quota assigned to the tenant.

Example internal types:

```java
public enum TaskKind {
    SHORT_ANSWER,
    SUMMARIZATION,
    CLASSIFICATION,
    COMPLEX_ANALYSIS
}

public enum DataSensitivity {
    PUBLIC,
    INTERNAL,
    CONFIDENTIAL
}

public record RoutingContext(
        TaskKind task,
        DataSensitivity dataSensitivity,
        boolean requiresStructuredOutput,
        boolean requiresStreaming,
        String tenantId) {
}
```

These types are application-defined. `tenantId` must come from the security context or server-verified metadata; never trust an arbitrary value in the request body. Similarly, `dataSensitivity` should be determined from the data source or business rules, preventing users from downgrading sensitivity to reach a cheaper model.

## 5. Describing Capabilities per Model

Before selecting a model, the application needs to know which tasks and data classes it supports. You can model this with a profile:

```java
import java.util.Set;
import org.springframework.ai.chat.model.ChatModel;

public record ModelProfile(
        String id,
        ChatModel chatModel,
        Set<TaskKind> supportedTasks,
        Set<DataSensitivity> allowedData,
        boolean supportsStructuredOutput,
        boolean supportsStreaming,
        int priority) {

    public ModelProfile {
        supportedTasks = Set.copyOf(supportedTasks);
        allowedData = Set.copyOf(allowedData);
    }

    public boolean supports(RoutingContext context) {
        return supportedTasks.contains(context.task())
                && allowedData.contains(context.dataSensitivity())
                && (!context.requiresStructuredOutput() || supportsStructuredOutput)
                && (!context.requiresStreaming() || supportsStreaming);
    }
}
```

`priority` is an application-defined preference order among eligible models; smaller values have higher precedence in the example below. It is not a model-generated quality score. Profiles can be extended with data region, context limits, model ID, provider, budget, latency targets, or vision/audio support.

Do not declare capabilities based solely on a model's name. Verify them against the endpoint, API version, and Spring AI adapter in use. If a capability is unverified, treat it as unsupported for mandatory requirements.

## 6. Registering Multiple ChatModels

An application can register multiple `ChatModel` beans, each bound to its own provider/model configuration. Bean names in these examples are application-chosen names; they are not default Spring AI bean names.

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ModelRegistryConfiguration {

    @Bean
    ModelRegistry modelRegistry(
            @Qualifier("fastChatModel") ChatModel fast,
            @Qualifier("reasoningChatModel") ChatModel reasoning,
            @Qualifier("privateChatModel") ChatModel privateModel) {

        return new ModelRegistry(fast, reasoning, privateModel);
    }
}
```

In a real configuration, `fastChatModel`, `reasoningChatModel`, and `privateChatModel` must be produced by their respective provider starters or factories. Exact bean creation depends on the provider and Spring AI version. Some auto-configurations create only one default bean when conditions match; when using multiple providers, check auto-configuration conditions, give beans clear names, and avoid competing bean definitions with the same name.

Simple registry example:

```java
import java.util.Map;
import org.springframework.ai.chat.model.ChatModel;

public record ModelRegistry(Map<String, ChatModel> models) {

    public ModelRegistry(ChatModel fast, ChatModel reasoning, ChatModel privateModel) {
        this(Map.of(
                "fast", fast,
                "reasoning", reasoning,
                "private", privateModel));
    }

    public ChatModel getRequired(String modelId) {
        ChatModel model = models.get(modelId);
        if (model == null) {
            throw new IllegalArgumentException("Model route not registered: " + modelId);
        }
        return model;
    }
}
```

The registry holds configured models. Never accept a model ID directly from a user and pass it to `getRequired` without going through the routing policy and allowlist.

## 7. Building a Controllable Routing Policy

A policy can use task, sensitivity, and capabilities to filter eligible models, then pick the configured model with the lowest priority value (highest precedence):

```java
import java.util.Comparator;
import java.util.List;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public class ModelRouter {

    private final List<ModelProfile> profiles;

    public ModelRouter(List<ModelProfile> profiles) {
        this.profiles = List.copyOf(profiles);
    }

    public ModelProfile select(RoutingContext context) {
        return profiles.stream()
                .filter(profile -> profile.supports(context))
                .min(Comparator.comparingInt(ModelProfile::priority)
                        .thenComparing(ModelProfile::id))
                .orElseThrow(() -> new IllegalStateException(
                        "No model satisfies the routing policy for this request"));
    }

    public ChatResponse call(Prompt prompt, RoutingContext context) {
        ChatModel model = select(context).chatModel();
        return model.call(prompt);
    }
}
```

This is a deterministic policy: the same profile registry and request context always pick the same model. If no model fits, the router rejects explicitly instead of silently falling back to a model that violates constraints.

In production systems, validate the registry at startup: no duplicate IDs, non-null models, explicit priorities, and verified capability profiles. If two eligible profiles share the same priority, use a stable tie-breaker or fail configuration validation to avoid list-order dependence.

You can assemble the router from registered model beans in a dedicated configuration:

```java
import java.util.List;
import java.util.Set;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ModelRouterConfiguration {

    @Bean
    ModelRouter modelRouter(
            @Qualifier("fastChatModel") ChatModel fast,
            @Qualifier("reasoningChatModel") ChatModel reasoning,
            @Qualifier("privateChatModel") ChatModel privateModel) {

        return new ModelRouter(List.of(
                new ModelProfile("fast", fast,
                        Set.of(TaskKind.SHORT_ANSWER, TaskKind.SUMMARIZATION,
                                TaskKind.CLASSIFICATION),
                        Set.of(DataSensitivity.PUBLIC, DataSensitivity.INTERNAL),
                        false, true, 10),
                new ModelProfile("reasoning", reasoning,
                        Set.of(TaskKind.COMPLEX_ANALYSIS, TaskKind.SUMMARIZATION),
                        Set.of(DataSensitivity.PUBLIC, DataSensitivity.INTERNAL),
                        true, true, 20),
                new ModelProfile("private", privateModel,
                        Set.of(TaskKind.SHORT_ANSWER, TaskKind.SUMMARIZATION,
                                TaskKind.CLASSIFICATION, TaskKind.COMPLEX_ANALYSIS),
                        Set.of(DataSensitivity.PUBLIC, DataSensitivity.INTERNAL,
                                DataSensitivity.CONFIDENTIAL),
                        true, true, 30)));
    }
}
```

This configuration snippet illustrates attaching capabilities and data restrictions to each bean's profile. Capabilities in the example must be replaced with actual verified capabilities for your models. If `ModelRegistry` is already used, you can build `ModelProfile` instances from the registry instead of injecting the beans a second time.

## 8. Example Model Selection Rules

Suppose the application has three profiles:

| Model route | Tasks | Permitted Data | Capabilities | Priority |
| --- | --- | --- | --- | ---: |
| `fast` | Short answer, summarization, classification | Public, Internal | Text, streaming | 10 |
| `reasoning` | Complex analysis, summarization | Public, Internal | Structured output, streaming | 20 |
| `private` | Approved tasks with confidential data | Public, Internal, Confidential | Per internal deployment profile | 30 |

This table illustrates an example policy, not a capability evaluation of any specific model. For `CONFIDENTIAL` data, only the `private` profile is eligible. Even though `fast` has a lower priority number, it is excluded because it lacks authorization to process confidential data.

Rules can be expressed as follows:

- If data is `CONFIDENTIAL`, only select models in an environment approved for confidential data.
- If the task is `COMPLEX_ANALYSIS`, prefer profiles supporting analysis with an adequate context window.
- If structured output is required, exclude models that do not support the required schema or output mode.
- If streaming is required, only select models and endpoints verified for streaming.
- If a request exceeds budget or quota, reject or queue it according to policy instead of selecting a model outside the allowlist.

Data and capability constraints must be applied before considering price or priority. Low price never makes a model eligible if it is not allowed to receive the data or cannot uphold the output contract.

## 9. Configuring Policy in application.yml

You can store the route table in application configuration to tune priorities without changing service code. The example below is an application-defined schema:

```yaml
app:
  ai-routing:
    policy-version: "routing-v1"
    routes:
      short-answer:
        candidates: [fast, reasoning]
      summarization:
        candidates: [fast, reasoning]
      complex-analysis:
        candidates: [reasoning]
      confidential:
        candidates: [private]
    fallback:
      enabled: true
      retryable-statuses: [429, 502, 503, 504]
      max-attempts: 2
```

`app.ai-routing` is not a standard Spring AI property namespace; it is custom application configuration. You can bind it with `@ConfigurationProperties`, validate it at startup, and preserve the policy version for traceability.

Never allow production routing configuration to be arbitrarily overridden by client requests. Route table updates should go through configuration review, testing, and release processes.

## 10. Fallback When a Model Fails

Fallback should only occur when the error is recoverable and the backup model still satisfies all original constraints.

Errors where retry or fallback may be considered:

- Certain rate-limit errors, when the provider permits retrying after a delay.
- Certain transient gateway or server errors.
- Recoverable timeouts or connection errors, within the overall time budget.

Errors that should not be retried blindly:

- Invalid requests or unsupported options.
- Invalid API keys, missing permissions, or non-existent models.
- Payloads exceeding fixed limits.
- Policies disallowing sending the data to the backup model.

Before switching to another model, preserve:

- Data classification and processing region restrictions.
- Access permissions, tenant boundaries, and retention policies.
- Required capabilities such as JSON schema, tool calling, or streaming.
- Output contracts and safety boundaries.
- Request budget, quota, and overall deadline.

If no backup model satisfies the constraints, return an error or route to manual handling. Never relax data protection just to keep a request succeeding.

## 11. Retries, Circuit Breakers, and Concurrency Limits

In a multi-model system, one provider's outage must not stall the entire application or trigger unbounded retries.

- **Retries:** apply only to transient errors, with a maximum attempt cap, exponential backoff, and jitter.
- **Circuit breaker:** temporarily stop sending requests to a consistently failing target to avoid amplifying load.
- **Bulkhead/concurrency limit:** cap concurrent requests per provider or model so one slow target does not exhaust shared resources.
- **Timeout:** configure connect, read, and overall business deadlines.
- **Rate limit:** respect quotas and `Retry-After` headers when returned by the provider.

Avoid stacking retries across multiple layers without calculating total attempts. For instance, two HTTP client retries, two service retries, and two gateway retries can generate far more requests than intended.

For requests with side effects via tools, design idempotency before enabling retries or fallback. A model may have already emitted a tool call before the connection dropped; the application must determine whether the tool already executed before re-sending.

## 12. Routing by ChatModel or ChatClient?

You can select models at the `ChatModel` level and call `call(Prompt)`, as in the router example above. This works well when you want a low-level routing layer sharing a `Prompt` and returning a `ChatResponse`.

If each route requires its own `ChatClient` configuration, create one client per `ChatModel` and store them in the registry. Each client can have its own system instructions, advisors, or default options. Ensure these differences do not unexpectedly alter the business contract.

Do not construct a new client per request if clients can be built once at startup. Use an immutable registry and reuse configured clients. Per-request data such as conversation ID or context must be passed at request time, never stored in shared fields.

## 13. Observability for Routing Decisions

When multiple models participate, recording only overall duration is insufficient. Track:

- Routing policy version and matched route rule.
- Selected model ID, provider, and endpoint.
- Safe reason codes explaining why ineligible candidates were excluded.
- Time to first chunk and total response duration when streaming.
- Token usage, estimated cost, and quota limits when provided by the provider.
- Error, retry, fallback rates, and circuit breaker state.
- Output quality per task and model via evaluation suites.

Do not log API keys, authorization headers, or sensitive prompt content. Use correlation IDs to link attempts belonging to the same request. When fallback occurs, record the initial model, the model that actually processed the request, and the reason for switching.

Keep metric cardinality bounded. Do not use user IDs or prompt text as metric labels; high-cardinality values can overload monitoring systems.

## 14. Testing Routing Policies

A routing policy is deterministic logic, so it can be unit tested without calling real models.

Key cases to test:

| Scenario | Expected Outcome |
| --- | --- |
| Simple task, public data | Selects fast route by priority. |
| Complex analysis task | Selects a model supporting that task. |
| Confidential data | Only selects models permitted for confidential data. |
| Structured output required | Excludes candidates lacking structured output support. |
| Streaming required | Excludes candidates without verified streaming support. |
| No eligible candidate | Rejects explicitly instead of picking an arbitrary model. |
| Two candidates with equal priority | Deterministic tie-break or configuration error. |
| Primary model transient error | Falls back only to candidates still satisfying the policy. |
| Model returns validation error | Does not retry endlessly or switch outside policy. |

Example unit test for model selection rules:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;

import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ChatModel;

class ModelRouterTest {

    @Test
    void choosesOnlyRouteAllowedForConfidentialData() {
        ChatModel fast = mock(ChatModel.class);
        ChatModel privateModel = mock(ChatModel.class);

        ModelProfile fastProfile = new ModelProfile(
                "fast", fast,
                Set.of(TaskKind.SHORT_ANSWER),
                Set.of(DataSensitivity.PUBLIC, DataSensitivity.INTERNAL),
                true, true, 1);

        ModelProfile privateProfile = new ModelProfile(
                "private", privateModel,
                Set.of(TaskKind.SHORT_ANSWER),
                Set.of(DataSensitivity.PUBLIC, DataSensitivity.INTERNAL,
                        DataSensitivity.CONFIDENTIAL),
                true, true, 10);

        ModelRouter router = new ModelRouter(List.of(fastProfile, privateProfile));
        RoutingContext context = new RoutingContext(
                TaskKind.SHORT_ANSWER, DataSensitivity.CONFIDENTIAL,
                false, false, "tenant-a");

        assertEquals("private", router.select(context).id());
    }

    @Test
    void rejectsWhenNoModelSupportsRequiredCapability() {
        ChatModel fast = mock(ChatModel.class);
        ModelProfile profile = new ModelProfile(
                "fast", fast,
                Set.of(TaskKind.SHORT_ANSWER),
                Set.of(DataSensitivity.PUBLIC),
                false, false, 1);

        ModelRouter router = new ModelRouter(List.of(profile));
        RoutingContext context = new RoutingContext(
                TaskKind.SHORT_ANSWER, DataSensitivity.PUBLIC,
                true, false, "tenant-a");

        assertThrows(IllegalStateException.class, () -> router.select(context));
    }
}
```

Mockito mocks are used to avoid coupling to version-specific method details of the `ChatModel` interface. This test verifies routing only; it does not evaluate model output quality.

Integration tests should verify that provider beans are injected correctly, requests reach the selected route, and options match the model. Separate evaluation tests measure each model's output quality on the same representative dataset.

## 15. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Selecting models from client-sent strings | Clients may access unauthorized models or inflate cost. | Use server-determined task and context, then consult an allowlist. |
| Considering price alone | Cheap models may fail data, capability, or quality requirements. | Enforce constraints first, then optimize cost among valid candidates. |
| Falling back to any available provider | May leak confidential data or break structured output. | Apply the same policy filter to both primary and fallback routes. |
| Not recording the actual model used | Hard to investigate quality or cost after fallback. | Log route, model, provider, and policy version. |
| Mutating the registry per request | Concurrent requests can interfere with one another. | Use an immutable registry configured at startup or reloaded atomically. |
| Not verifying capabilities | Selected model may lack streaming/tools/schema support. | Maintain capability profiles and test per model/version. |
| Retrying every error | Increases load and cost without fixing validation or auth errors. | Classify errors and apply bounded retries. |

## 16. Key Takeaways

Multi-model routing is an application decision driven by task, data sensitivity, capabilities, and operational requirements. Construct request context from trusted server sources, register approved `ChatModel` beans, describe capabilities via profiles, and select models with a deterministic policy.

Fallback is only permitted when the backup model still satisfies all initial constraints. Combine bounded retries, circuit breakers, concurrency limits, and observability to control both cost and availability. When no eligible model exists, reject explicitly or route to manual handling rather than silently relaxing policy.

## Self-Check Questions

1. How do the goals of routing differ from load balancing and fallback?
2. Why must request context be constructed from trusted server information?
3. Which capabilities and constraints should a model profile describe?
4. Why must data sensitivity and capability filters run before priority or cost ranking?
5. Which invariants must be preserved when falling back to another model?
6. What information should be recorded to observe routing decisions without exposing sensitive data?
