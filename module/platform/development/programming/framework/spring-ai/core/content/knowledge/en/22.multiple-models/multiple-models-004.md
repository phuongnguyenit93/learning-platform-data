# Selecting Models by Task, Capability, and Budget

A Spring AI application can use multiple models simultaneously. Short classification tasks often need fast responses and low cost; long document analysis requires a larger context window; image-based Q&A needs a vision-capable model; generating embeddings and generating images require dedicated abstractions. Using one model for every task can increase cost and latency or leave certain features unsupported.

A multi-model strategy starts by describing each task's requirements, then selecting models that meet capability, quality, context limit, latency, budget, and data policy requirements. Spring AI provides abstractions such as `ChatModel`, `EmbeddingModel`, `ImageModel`, and `ModerationModel`; the application can configure multiple beans/providers and route to the appropriate model via a dedicated service or policy.

This lesson explains how to build a capability matrix, design a routing policy, configure multiple models in Spring Boot, handle fallback and cost limits, and evaluate model choices using real data.

## Learning Objectives

After this lesson, you will be able to:

- Explain why an application may need multiple models or multiple providers.
- Distinguish model types and individual model capabilities.
- Build a per-task capability matrix.
- Balance quality, latency, context window, reliability, and cost.
- Configure multiple models/`ChatClient` beans using Spring Boot and `@Qualifier`.
- Route requests by task and backend-validated constraints.
- Design bounded fallback, retries, circuit breakers, and quotas.
- Track usage and evaluate quality per model route.

## 1. Why Multiple Models Are Needed

Tasks within the same application have different requirements. For example, in a customer support system:

- Ticket classification only needs a single label and can use a fast, inexpensive model.
- Conversation history summarization needs a sufficiently large context and concise output.
- Answering questions with attached images requires a model supporting vision input.
- Producing structured responses requires a model/provider supporting the appropriate output format.
- Semantic search requires an `EmbeddingModel`, not a chat model.
- Generating illustrations requires an `ImageModel`.
- Content screening requires a `ModerationModel` when an appropriate provider integration exists.

If every request goes through the strongest model, simple tasks incur unnecessary cost and latency. If every request goes through the smallest model, complex tasks may suffer in quality or lack required capabilities.

### Common Reasons to Configure Multiple Models

1. **Task specialization**: pick a small model for classification and a strong model for complex reasoning.
2. **Capability differences**: one model supports vision or tool calling while another supports text only.
3. **Budget**: match each feature to a model within its allowed cost envelope.
4. **Latency**: choose a fast model for real-time interactions.
5. **Availability**: maintain a backup provider when the primary route fails.
6. **Data policy**: route data only to approved providers/regions.
7. **Quality control**: compare multiple models against the same evaluation dataset.

Do not add models merely to increase provider count. Each additional route increases configuration, credentials, testing, monitoring, and operational overhead.

## 2. Distinguishing Model Types and Capabilities

In Spring AI, the core abstractions represent the main task categories:

| Abstraction | Task | Application Examples |
|---|---|---|
| `ChatModel` | Generate conversational/text content | Q&A, classification, summarization, extraction |
| `EmbeddingModel` | Convert text into vectors | Semantic search, RAG |
| `ImageModel` | Generate images | Product visuals or illustrations |
| `ModerationModel` | Evaluate content against moderation policies | Input/output screening |

A chat model may support several capabilities, but capabilities should not be inferred from the model name. For example, not every `ChatModel` supports images, tool calling, JSON/structured output, or streaming. Verify the capabilities of the specific model, endpoint, and adapter in use.

### Capability Matrix

Before routing, build a capability table for each candidate. Illustrative example:

| Capability | Fast Model | Reasoning Model | Multimodal Model |
|---|---:|---:|---:|
| Text chat | Yes | Yes | Yes |
| Long context | Limited | Strong | Moderate |
| Vision input | No | No | Yes |
| Tool calling | By configuration | Yes | By configuration |
| Structured output | Needs verification | Yes | Needs verification |
| Streaming | Yes | Yes | Depends on adapter |
| Target latency | Low | Higher | Moderate |
| Relative cost | Low | High | Depends on media and model |

Table cells illustrate how to document capabilities, not specifications for any particular model. Capabilities can change by model version, API endpoint, region, adapter, and options.

### Representing Capabilities as Checkable Data

You can model capabilities as an enum in your application:

```java
public enum ModelCapability {
    TEXT_CHAT,
    VISION_INPUT,
    TOOL_CALLING,
    STRUCTURED_OUTPUT,
    STREAMING,
    LONG_CONTEXT
}
```

For different model families, use dedicated capability sets or profiles rather than trying to force every model into the `ChatModel` type. For example, `ImageModel` and `EmbeddingModel` are not interchangeable candidates for a chat task.

## 3. Defining Requirements Before Choosing a Model

Each task should have a requirement specification independent of provider names. You can start with these fields:

| Requirement | Questions to Answer |
|---|---|
| Task type | Is this classification, summarization, Q&A, reasoning, or a media task? |
| Input modality | Text, images, audio, or a combination? |
| Output contract | Plain text, JSON/record, list, or stream? |
| Context | How many total input tokens are expected? |
| Quality | Which errors are acceptable? Is an evaluator or human review needed? |
| Latency | What is the target response time? |
| Budget | What is the maximum cost per request or tenant? |
| Data policy | Which providers, regions, and retention policies are permitted? |
| Availability | Is fallback or a degraded mode required? |

Example:

| Task | Required Capabilities | Priorities |
|---|---|---|
| Ticket classification | Text chat, structured output | Low latency, low cost, threshold accuracy |
| Long document summarization | Text chat, long context | Summary quality, context capacity, cost |
| Product image Q&A | Vision input | Visual inspection accuracy, latency |
| Tool-calling assistant | Tool calling | Tool control, reliability, latency |
| RAG answering | Text chat, adequate context | Groundedness, context, citations |
| Embedding generation | Embedding | Retrieval quality, throughput, embedding price |

Do not pick a model by a single criterion. The cheapest model can increase total cost if it requires frequent retries, produces wrong answers, or needs manual correction by staff.

## 4. Trade-offs Between Quality, Latency, and Cost

### Quality

Quality must be measured per task. A model that excels at creative writing may perform poorly on numeric extraction or internal label classification. Build a representative evaluation set with clear criteria such as accuracy, recall, groundedness, citation correctness, or human edit rate.

### Latency

Latency is more than model token generation time. It can include:

- Provider connection and authentication time.
- Input processing/prefill time.
- Time to first token.
- Output generation speed.
- Pre/post-generation tool calling, retrieval, or moderation time.
- Retry or fallback switching time.

For interactive UIs, time-to-first-token and streaming may matter most. For batch summarization, throughput and cost per document may matter more than single-request latency.

### Cost

For token-billed chat models, a basic estimate is:

\[
Cost = \frac{T_{in}}{1{,}000{,}000}P_{in} +
       \frac{T_{out}}{1{,}000{,}000}P_{out}
\]

Where `T_in` and `T_out` are billable token counts and `P_in` and `P_out` are the respective prices per million tokens under current pricing. Providers may additionally charge for cached input, reasoning, media, tools, or per-request fees; follow the provider's exact billing definitions.

For embeddings, image generation, and moderation, pricing models can differ from chat tokens. Do not apply the chat formula to estimate costs across all abstractions.

### Total Cost of Ownership

When comparing two models, account for indirect costs as well:

- Retry and fallback volume.
- Associated embedding, retrieval, moderation, or tool call costs.
- Media storage and transfer costs.
- Manual review cost when quality is low.
- Engineering effort to integrate, maintain, and test multiple providers.

## 5. Configuring Multiple `ChatModel` Beans in Spring Boot

When multiple chat models are needed, declare explicit beans and use `@Qualifier` to select the right bean. The example below assumes the application has already configured two separate providers/models:

```java
@Configuration
public class ChatModelConfiguration {

    @Bean("fastChatClient")
    ChatClient fastChatClient(
            @Qualifier("fastChatModel") ChatModel model) {
        return ChatClient.builder(model)
            .defaultSystem("Answer concisely and directly.")
            .build();
    }

    @Bean("reasoningChatClient")
    ChatClient reasoningChatClient(
            @Qualifier("reasoningChatModel") ChatModel model) {
        return ChatClient.builder(model)
            .defaultSystem("Analyze carefully, stating assumptions and limitations.")
            .build();
    }
}
```

The bean names `fastChatModel` and `reasoningChatModel` are illustrative. They must exist from auto-configuration or the application's own provider configuration. Do not add qualifiers when only a single matching bean exists.

Service injecting the client:

```java
@Service
public class TicketService {
    private final ChatClient fastChatClient;

    public TicketService(
            @Qualifier("fastChatClient") ChatClient fastChatClient) {
        this.fastChatClient = fastChatClient;
    }

    public String classify(String ticketText) {
        return fastChatClient.prompt()
            .user(ticketText)
            .call()
            .content();
    }
}
```

A `ChatClient` bean is built from a configured model and is reusable. Prompts, user data, and request specs must be created fresh per call; never store mutable request state in singleton fields.

### Provider and Secret Configuration

Each provider may have its own property namespace, endpoint, model ID, API key, and timeout. Use environment variables or a secret manager to supply credentials. Never put API keys in source code, logs, or client-controlled requests.

If the same provider has multiple deployments/models, configure separate beans with their corresponding model IDs and options. Name beans by their role in the application rather than opaque names like `model1` or `model2`.

## 6. Routing by Task

Avoid scattering `if` branches in controllers to pick providers. Create a router or policy service that maps a backend-determined task type to the appropriate client.

```java
public enum AiTask {
    TICKET_CLASSIFICATION,
    DOCUMENT_SUMMARY,
    COMPLEX_ANALYSIS
}
```

Static router example:

```java
@Service
public class ChatClientRouter {
    private final ChatClient fastClient;
    private final ChatClient reasoningClient;

    public ChatClientRouter(
            @Qualifier("fastChatClient") ChatClient fastClient,
            @Qualifier("reasoningChatClient") ChatClient reasoningClient) {
        this.fastClient = fastClient;
        this.reasoningClient = reasoningClient;
    }

    public ChatClient select(AiTask task) {
        return switch (task) {
            case TICKET_CLASSIFICATION -> fastClient;
            case DOCUMENT_SUMMARY, COMPLEX_ANALYSIS -> reasoningClient;
        };
    }
}
```

This is a static routing setup that is easy to test. As the number of models grows, you can move mappings into configuration properties or a startup-validated registry. Either way, the allowed model set must be defined on the backend.

### Routing by Capability and Constraints

For larger systems, you can model profiles:

```java
public record ModelProfile(
    String id,
    ChatClient client,
    Set<ModelCapability> capabilities,
    int contextLimit,
    int maxOutputTokens,
    boolean enabled
) {}
```

The router can filter candidates by checking:

1. The model is enabled and healthy.
2. It has all capabilities required by the task.
3. Its context limit covers expected input plus the output budget.
4. Data policies permit sending data to that provider/region.
5. Estimated cost fits within the request/tenant budget.
6. Target latency matches product requirements.

After filtering, the policy ranks candidates by quality, latency, or cost priority. Do not rely on a single weighted score if hard constraints are not satisfied first. For example, an inexpensive model cannot be chosen if it does not support image input.

## 7. Routing by Task Complexity

A common strategy is model tiering:

| Tier | Task Types | Selection Approach |
|---|---|---|
| Fast/low-cost | Classification, normalization, short questions | Fast model, moderate context, short output |
| General | Standard Q&A, routine summarization | Balanced quality, latency, and cost |
| Advanced | Multi-step reasoning, complex documents | Model with sufficient quality and context |
| Specialized | Vision, embeddings, image generation, moderation | Use dedicated abstractions and specialized capabilities |

You can start by routing on known task types. If you want to classify complexity using another model, include the latency and cost of that classification step. Do not call a large model just to decide whether a large model is needed if the decision step erases the savings.

### Controlled Escalation

A flow can try a fast model first and escalate to a stronger model when:

- The result fails schema or business validation.
- A calibrated confidence/evaluator signal is low.
- Retrieval fails to find enough supporting documents.
- Task complexity exceeds defined thresholds.

Do not rely solely on a model self-reporting "I'm not sure". Combine schema validation, rule-based checks, retrieval scores, and evaluators. Bound escalation counts to prevent expensive loops.

## 8. Budget-Based Routing

Budgets can be enforced at multiple levels:

- **Per request**: maximum cost for a single call or task.
- **Per user/tenant**: quota by subscription tier or customer.
- **Per feature**: caps for image generation, analysis, or Q&A features.
- **Global**: system-wide operational budget.

Before calling a model, the application can estimate input tokens, output budget, and expected cost. If a request exceeds budget, it can trim context, reduce the output limit, choose a cheaper eligible candidate, or reject with a clear explanation.

After receiving the response, record actual usage and update quotas. If the provider does not return usage, record an unavailable status explicitly and use a separate estimator labeled as an estimate; never record estimates as provider-reported usage.

### Do Not Downgrade Models Purely for Low Price

When budget is tight, the chosen model must still meet required capabilities and minimum quality thresholds. For sensitive or high-impact tasks, it may be necessary to stop and request confirmation/quota rather than silently falling back to a weaker model.

## 9. Fallback, Retries, and Circuit Breakers

Multiple models can improve availability, but fallback requires an explicit policy.

### Which Errors Are Eligible for Fallback?

| Error Type | Typical Appropriate Action |
|---|---|
| Transient network error or provider 5xx | Bounded retry or switch to backup candidate |
| Rate limit | Backoff; switch routes if quota and policy allow |
| Timeout | Cancel stale request; consider fallback if budget and deadline remain |
| Invalid API key / missing permissions | Report configuration error; do not retry repeatedly |
| Model does not exist | Fix configuration; do not silently fall back if capabilities differ |
| Invalid input | Fix or reject request; fallback will not resolve the root cause |
| Unsupported vision/tool/structured output | Choose a capable model; do not send to an incompatible route |

### Fallback Must Preserve the Contract

The backup model must offer equivalent capabilities and output contracts. If the primary route returns schema-constrained JSON while the backup only supports free-form text, the application must safely validate/convert outputs before use. Never treat all models as drop-in replacements.

Fallback must also comply with data residency, retention, privacy, moderation, and contractual terms. Never send sensitive data to an unapproved backup provider just because the primary provider is failing.

### Bounding Retries and Fallback

- Only retry transient errors.
- Use exponential backoff and jitter.
- Set an overall deadline covering the entire request, including retries.
- Cap the number of candidates tried.
- Avoid stacked retries across multiple layers simultaneously.
- Use circuit breakers to pause calls to consistently failing providers.
- Use bulkheads/concurrency limits so one slow provider cannot exhaust shared resources.

Every model call can incur cost, even if the application ultimately uses the result from a different model. Log attempts and usage per request ID for accurate accounting.

## 10. Example Model Selection Policy

A policy can take the task, required capabilities, token estimates, and budget:

```java
public record ModelRequestConstraints(
    Set<ModelCapability> requiredCapabilities,
    int estimatedInputTokens,
    int outputTokenBudget,
    BigDecimal maxEstimatedCost,
    boolean sensitiveData
) {}
```

High-level candidate selection logic example:

```java
public ModelProfile selectCandidate(
        List<ModelProfile> candidates,
        ModelRequestConstraints constraints) {

    return candidates.stream()
        .filter(ModelProfile::enabled)
        .filter(profile -> profile.capabilities()
            .containsAll(constraints.requiredCapabilities()))
        .filter(profile -> profile.contextLimit()
            >= constraints.estimatedInputTokens()
                + constraints.outputTokenBudget())
        .filter(profile -> isAllowedByDataPolicy(profile, constraints))
        .filter(profile -> estimateCost(profile, constraints)
            .compareTo(constraints.maxEstimatedCost()) <= 0)
        .min(Comparator.comparing(profile ->
            estimateCost(profile, constraints)))
        .orElseThrow(() -> new NoEligibleModelException(
            "No model satisfies the task constraints"));
}
```

`isAllowedByDataPolicy(...)` and `estimateCost(...)` are application functions backed by provider profiles and up-to-date pricing tables. This example picks the cheapest eligible candidate; a product might rank latency or quality ahead of cost. Avoid hard-coding prices in business logic when they can be managed through versioned configuration.

`sensitiveData` should be evaluated via real policies such as provider allowlists, regions, retention, and data classification—not trusted solely from a client-supplied boolean.

## 11. Managing Multiple Model Abstractions

Multi-model routing is not just choosing among chat models. One AI workflow can combine several abstractions:

```mermaid
flowchart TD
    A[Use case] --> B{Task type}
    B -->|Text Q&A| C[ChatModel]
    B -->|RAG| D[EmbeddingModel]
    D --> E[VectorStore retrieval]
    E --> C
    B -->|Image Q&A| F[ChatModel with vision]
    B -->|Image generation| G[ImageModel]
    B -->|Moderation| H[ModerationModel]
    C --> I[Output/policy check]
    F --> I
    G --> I
    H --> I
```

For example, RAG needs an `EmbeddingModel` for indexing/querying and a `ChatModel` for generating answers. Picking a strong chat model cannot compensate for a weak embedding model or broken metadata filters. Likewise, image generation and moderation require separate APIs and capabilities.

### Separate Routers per Abstraction

Do not build a single `UniversalModelRouter` returning `Object` for every model type. Use strongly typed routers such as `ChatModelRouter`, `EmbeddingModelSelector`, or `ImageGenerationService`. This lets the compiler and dependency injection accurately represent each task type.

## 12. Security and Governance for Model Selection

The routing policy is both a security boundary and a cost boundary. Key principles:

- Only the backend selects models/providers from an allowlist.
- Never allow users to pass arbitrary model IDs, endpoints, or API keys.
- Verify data residency and retention before transmitting data.
- Enforce per-tenant/plan model entitlements when needed.
- Never route data to an unapproved fallback provider.
- Bound tokens, images, concurrency, and call counts.
- Record the model/profile version for each request.
- Do not log prompts or sensitive data by default.

If the chosen model supports tool calling, tool permissions must still be enforced on the backend. The `TOOL_CALLING` capability only indicates the model can propose tool calls; it does not grant permission to execute tools.

## 13. Observing Model Routing

To verify whether routing is effective, record per task and model:

- Selected model/provider/profile.
- Reason for selection or candidate exclusion.
- Input/output usage when returned by the provider.
- Estimated cost and actual cost where available.
- Latency, time-to-first-token, and throughput.
- Success, error, retry, fallback, and timeout rates.
- Quality according to evaluators or business outcomes.
- Output validation failure rates and human review rates.

Use request IDs/trace IDs to correlate attempts belonging to the same task. Avoid using user IDs, prompt text, or request IDs as high-cardinality metric labels; store identifiers in controlled logs/traces instead.

### Tracking Routing Decisions

Recording profile version and policy version explains why a request went to a specific model. When updating pricing, capabilities, or model versions, you can compare before/after outcomes and roll back the policy if quality or cost regresses.

## 14. Evaluating and Optimizing Model Selection

Do not select models based solely on public benchmarks or pricing sheets. Build a per-task evaluation suite for your product:

1. Gather representative inputs and approved evaluation data.
2. Define expected outputs, rubrics, and critical failure modes.
3. Run identical inputs across candidates with equivalent capabilities.
4. Measure quality, latency, token usage, cost, and error rates.
5. Measure variance across multiple runs when outputs are non-deterministic.
6. Set acceptance thresholds and fallback/escalation policies.
7. Roll out gradually or in shadow mode where appropriate.
8. Monitor production metrics and re-evaluate whenever models/providers change.

For structured output tasks, measure parse/validation success rates. For RAG, measure retrieval quality and groundedness. For vision, measure recognition accuracy on a representative image set. For tool calling, measure accuracy of tool selection and arguments while verifying backend authorization.

### Shadow Evaluation and Canary Rollouts

In shadow mode, an approved copy of a request is sent to another candidate for comparison without returning its result to the user. Account for the extra cost and never duplicate sensitive data to an unapproved provider.

Canary routing sends a small percentage of traffic to a new model, monitors quality/latency/cost, and ramps up if criteria are met. Always keep a fast path to revert to the previous profile.

## 15. Common Pitfalls

| Mistake | Consequence | Remedy |
|---|---|---|
| Using the strongest model for every task | High cost and latency | Classify tasks and select appropriate tiers |
| Choosing models solely by price | Inadequate quality or missing capabilities | Filter by capabilities and quality thresholds first |
| Assuming model names imply all capabilities | Requests may fail on vision/tools/JSON | Use a verified capability matrix |
| Allowing clients to pass arbitrary model IDs | Cost, data exposure, and access risks | Backend allowlist and routing policy |
| Falling back to a non-equivalent model | Schema mismatches or data policy violations | Check capabilities, contracts, and provider policies |
| Retrying all errors | Higher load, latency, and cost | Conditional retries with an overall deadline |
| Not tracking usage per attempt | Underreported fallback/retry costs | Correlate by request ID and log every attempt |
| Selecting models from general benchmarks | Does not reflect real workload | Evaluate with task-specific datasets |
| Combining Chat/Embedding/Image/Moderation in an untyped router | Hard to manage dependencies and capabilities | Separate typed routers per abstraction |

## 16. Multi-Model Implementation Workflow

When introducing a multi-model strategy into Spring AI, follow these steps in order:

1. List the task types and output contracts for each feature.
2. Identify required capabilities: text, vision, tool calling, structured output, streaming, or specialized model types.
3. Set limits for context, latency, quality, and budget.
4. Evaluate candidates against a representative dataset.
5. Configure each provider/model as a separate bean with clear naming.
6. Use `@Qualifier` to inject the right model/client.
7. Build a router/policy service that picks candidates from a backend allowlist.
8. Design retries/fallback with matching capabilities, privacy rules, and deadlines.
9. Enforce quotas, rate limits, circuit breakers, and concurrency controls.
10. Record usage, latency, outcomes, model/profile versions, and routing reasons.
11. Re-evaluate periodically and roll out new models via canary/shadow testing when appropriate.

## Conclusion

Selecting models by task, capability, and budget is a core architectural decision in a Spring AI application. Describe each task's requirements, verify model/provider capabilities, and filter candidates by context, quality, latency, cost, and data policies. Spring Boot can configure multiple `ChatModel`/`ChatClient` beans alongside specialized abstractions; `@Qualifier` and a router service select the right route.

Fallback is only beneficial when the backup model still satisfies the contract, capabilities, and data policy. Bound retries, quotas, and concurrency, track every attempt, and evaluate models on real workloads. A well-designed multi-model strategy matches the right capability to each task and controls cost while maintaining product-level output quality.
