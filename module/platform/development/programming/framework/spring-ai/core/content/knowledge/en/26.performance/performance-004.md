# Selecting Models Based on Quality and Response Time Requirements

A Spring AI application can connect to multiple chat models with varying levels of quality, latency, cost, and capabilities. A stronger model can handle complex requests well but usually consumes more resources; a smaller model can respond faster and more economically but may not achieve the quality needed for every task. Therefore, model selection is a per-use-case trade-off rather than picking a single model for every request.

The application should define minimum acceptable quality, target response times, budgets, and data requirements upfront. Then measure models on the same representative task suite, route requests using a verified policy, and monitor quality after deployment.

## 1. Choose Models by Task, Not by Name

Different tasks require different capabilities:

| Task | Primary Quality Requirement | Commonly Important Performance Trait |
| --- | --- | --- |
| Intent classification | Accurate labels, low miss rate | Low latency, high throughput |
| Field extraction | Valid schema, no fabricated values | Consistent speed, low formatting error rate |
| Document FAQ | Grounded in sources, accurate citations | Retrieval and answer-generation latency |
| Summarization | Preserves key points, keeps critical conditions | Completion time and output length |
| Multi-step analysis | Reasoning, handling exceptions and conflicting facts | High quality; longer duration may be acceptable |
| Image analysis | Understands modality and required details | Media processing time, payload limits, and cost |
| Content generation | Matches tone, structure, and policy | Time to first chunk and total generation time |

A model well suited for short classification is not necessarily suitable for contract analysis. Conversely, using an expensive, slow model for a simple classification wastes budget without meaningfully improving results.

## 2. Define Constraints Before Benchmarking

Before comparing models, write down the constraints of the use case:

1. **Minimum quality:** accuracy, completeness, faithfulness to sources, schema error rate, or business criteria.
2. **Response time SLA:** time to first response (if streaming), completion time, and target percentiles.
3. **Expected load:** requests per second, concurrent requests, prompt size, and output size.
4. **Budget:** cost per request, per user, or per month.
5. **Capabilities:** tool calling, structured output, vision/audio, context window, and required languages.
6. **Data governance:** allowed providers/regions, retention policies, and sensitive data classes.
7. **Reliability:** quotas, rate limits, timeouts, fallback capability, and provider availability.

Without defining minimum quality, teams may mistakenly pick a fast model that fails business requirements. Without defining an SLA, a high-quality model with an excessive p95 can degrade user experience.

## 3. Measure Quality Against a Task Rubric

Do not evaluate quality simply by feeling that an answer "sounds good". Each task needs a rubric with verifiable criteria.

| Criterion | Evaluation Question | Suggested Check |
| --- | --- | --- |
| Correctness | Does the result match ground-truth facts and reference answers? | Compare against expert labels or authoritative sources |
| Faithfulness | Does the answer stay grounded in the provided documents? | Verify each claim and citation |
| Completeness | Are any required fields or critical conditions missing? | Use-case requirement checklist |
| Structured output | Does the JSON/DTO match the schema and valid value domains? | Parse, Bean Validation, and domain validation |
| Consistency | Are results stable across repeated runs? | Repeat runs with the same prompt and data |
| Safety | Does it comply with content policies and access permissions? | Policy test suite and red-team testing |
| Language/style | Are the language and phrasing appropriate? | Product and reviewer rubric |

For tasks with deterministic answers, prioritize automated metrics such as accuracy, precision, recall, F1, or parse success rate. For open-ended answers, use expert-defined rubrics and sampled human review. LLM-as-a-judge can assist with screening but should not be the sole evaluation source; judges can also exhibit bias toward length, style, or specific models.

## 4. Measure Response Time with Percentiles

A single average latency number does not fully describe user experience. Track the timing distribution, especially p50, p95, and p99:

| Metric | Meaning | Usage |
| --- | --- | --- |
| p50 latency | Half of requests complete faster than this value | Reflects typical experience |
| p95 latency | 95% of requests complete within this duration | Detects slow tail affecting many users |
| p99 latency | 99% of requests complete within this duration | Tracks rare but severe slow cases |
| Time to first token/chunk | Time from sending the request to first content | Critical for streaming interfaces |
| Generation duration | Time from the first chunk to completion | Measures generation speed of the remaining output |
| End-to-end latency | Total time from request to usable result | Measures total experience, including retrieval and backend processing |

A request can have low TTFT yet generate very slowly; another can start late yet finish quickly. For synchronous tasks, end-to-end latency is usually the primary metric. For streaming UIs, measure TTFT, inter-chunk intervals, and completion time.

## 5. Separate Model Latency from Application-Wide Latency

User wait time does not come solely from the model. It can be approximated as:

\[
T_{end-to-end} = T_{queue} + T_{preprocess} + T_{retrieval} + T_{model} + T_{postprocess} + T_{network}
\]

Where:

- `T_queue`: time waiting for a slot or queue.
- `T_preprocess`: authentication, normalization, moderation, and prompt construction.
- `T_retrieval`: embedding, vector search, reranking, or fetching business data.
- `T_model`: time the provider/model spends processing and generating results.
- `T_postprocess`: parsing, validation, moderation, and persisting results.
- `T_network`: transmission time between components.

If retrieval accounts for most of the time, switching to a faster model may not help much. If queueing grows due to too many concurrent requests, adjust concurrency or capacity before concluding the model is slow.

## 6. Benchmark Models Fairly

A meaningful benchmark controls confounding variables:

- Use the same prompt suite, input data, system instructions, and output criteria.
- Use the same retrieval policy, tool definitions, and output limits when models support them equivalently.
- Do not compare long outputs against short outputs while ignoring generated token counts.
- Run enough iterations and repeat across multiple time windows to reduce provider variance.
- Include warm-up if the system needs to initialize connections or caches.
- Measure under realistic concurrency and ramping load, not only single sequential requests.
- Record the exact model ID/version, deployment, region, options, and prompt version.
- Evaluate quality independently of latency; do not exclude failed responses from the dataset without recording them.

Maintain two evaluation sets: an offline benchmark on a labeled dataset and an operational benchmark close to production. Offline benchmarks provide controlled quality comparison; online evaluation reveals effects of networking, quotas, load, and real user data.

## 7. Configure Dedicated ChatClient Beans per Model

When using multiple models, build each `ChatClient` from the appropriate `ChatModel` bean to keep configurations isolated. This example assumes the application has registered two beans, `fastChatModel` and `qualityChatModel`, from the chosen providers/models:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ModelClientConfiguration {

    @Bean("fastChatClient")
    ChatClient fastChatClient(
            @Qualifier("fastChatModel") ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Answer concisely. If facts are missing, state so clearly.")
                .build();
    }

    @Bean("qualityChatClient")
    ChatClient qualityChatClient(
            @Qualifier("qualityChatModel") ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Analyze thoroughly, stating assumptions and evidence before concluding.")
                .build();
    }
}
```

The two `ChatModel` beans are assumed to be provided by the application's provider configuration. Registration details depend on the starter and Spring AI version. Use `@Qualifier` to inject the right model, avoiding bean ordering dependencies or accidentally calling the default model.

Dedicated clients keep system instructions and other defaults scoped to each task. If tool callbacks, memory, or advisors differ, configure them separately within their proper scope as well.

## 8. Route Models Using a Deterministic Policy

You do not necessarily need another model to decide which model to call. The application can route based on task type, risk level, modality, quality requirements, and budget:

```java
enum TaskType {
    CLASSIFICATION,
    SIMPLE_FAQ,
    COMPLEX_ANALYSIS
}

enum ModelTier {
    FAST,
    QUALITY
}

class ModelRoutingPolicy {

    ModelTier select(TaskType taskType) {
        return switch (taskType) {
            case CLASSIFICATION, SIMPLE_FAQ -> ModelTier.FAST;
            case COMPLEX_ANALYSIS -> ModelTier.QUALITY;
        };
    }
}
```

This is a simple policy example. In production, you can add capabilities, data sensitivity, tenant policy, deadlines, budget, and provider health. Routing decisions should come from controlled backend logic, never from arbitrary provider names supplied by users or model outputs.

Example service selecting the client:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class RoutedAnswerService {

    private final ChatClient fastClient;
    private final ChatClient qualityClient;
    private final ModelRoutingPolicy routingPolicy;

    RoutedAnswerService(
            @Qualifier("fastChatClient") ChatClient fastClient,
            @Qualifier("qualityChatClient") ChatClient qualityClient,
            ModelRoutingPolicy routingPolicy) {
        this.fastClient = fastClient;
        this.qualityClient = qualityClient;
        this.routingPolicy = routingPolicy;
    }

    String answer(TaskType taskType, String question) {
        ChatClient selected = switch (routingPolicy.select(taskType)) {
            case FAST -> fastClient;
            case QUALITY -> qualityClient;
        };

        return selected.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

Task-type routing is an easily testable starting point. Once production data is available, you can extend the policy with deadlines or complexity signals, while maintaining a model allowlist and enforcing data permissions.

## 9. Use a Fast Model First, Escalate When Needed

A common strategy is calling a fast model for routine tasks and escalating to a high-quality model only when a request shows signs of complexity. For example:

- FAQ questions with direct answers from documents: fast model.
- Requests with multiple conditions, conflicting facts, or multi-source synthesis: high-quality model.
- Output fails schema validation: bounded retry or route to another model if policy allows.
- The fast model fails the quality rubric on a specific task group: route that group to a stronger model.

Do not rely on model self-reported confidence as the sole signal. Combine deterministic signals such as number of retrieved sources, field completeness, validation status, question ambiguity, and calibrated quality evaluations.

If you call a fast model and then call a strong model to verify every response, cost and latency can nearly add up. Use cascading only when the quality gain is measured and fits within the SLA.

## 10. Fallback When the Primary Model Is Slow or Failing

Fallback preserves availability when the primary model times out, hits rate limits, or suffers a provider outage. However, fallback must obey the same data and capability policies:

1. Fall back only on appropriate transient errors; do not fall back endlessly on invalid schemas or prompts exceeding context limits.
2. Choose backup models already evaluated for the same task type.
3. Ensure the backup model is approved to process the request's data and required modality.
4. Enforce an overall deadline; do not let retries/fallbacks exceed the SLA.
5. Limit attempts, and use backoff and circuit breakers.
6. Record the actual model that served the request for quality and cost analysis.

A faster fallback model may have lower quality. For high-risk tasks, consider returning a temporarily unavailable status or routing to human review instead of silently degrading quality.

## 11. Throughput, Concurrency, and Queueing

A model with low single-request latency may not perform well under load. When many requests arrive simultaneously, the provider may limit concurrency, return rate-limit errors, or queue requests.

Monitor:

- Requests per second (RPS) and active in-flight requests.
- Queue depth and queue wait time.
- Provider rate limits, quotas, and HTTP 429 rate.
- Connection pool usage, timeouts, and network errors.
- Throughput per model, input/output tokens, and cost.
- p50/p95/p99 across concurrency levels.

Bound concurrency per model/provider and configure a maximum queue size. When overloaded, return a retryable status or shed load gracefully rather than letting queues grow without bound.

## 12. Streaming Improves Perceived Responsiveness but Does Not Replace Completion SLAs

Streaming can display initial content earlier, reducing how long users stare at a blank screen. However, it does not guarantee the model finishes faster. Distinguish:

- TTFT: time to first chunk.
- Inter-chunk latency: interval between chunks.
- Total generation time: time until generation completes.
- End-to-end time: time until the application validates and can use the result.

For use cases that require a final answer to pass moderation or structured validation, users may still have to wait until the stream finishes. If displaying incrementally, design the UI clearly to distinguish draft content from verified content.

## 13. Optimize Prompts and Context Before Switching Models

Switching to a faster model is not the only lever. You can reduce latency and cost by:

- Removing duplicate or irrelevant conversation history messages.
- Shortening system instructions while keeping essential rules.
- Reducing retrieval top-k, deduplicating chunks, and applying an appropriate reranker.
- Sending only required fields instead of serializing entire entities.
- Reducing tool definitions and supplying only tools needed for the task.
- Bounding output to match the output contract.
- Caching safe, reusable results with cache keys partitioned by tenant, model, and prompt version.
- Avoiding multiple model calls for work solvable via deterministic logic.

Do not truncate prompts arbitrarily by character count, as this can cut off boundaries or critical conditions. Trim context structurally and check against the target model's token budget.

## 14. Trade-Offs Among Quality, Latency, and Cost

A decision matrix clarifies priorities:

| Primary Priority | Strategy | Risks to Control |
| --- | --- | --- |
| Low latency | Smaller model, lean prompt, streaming, caching | Quality may fall below threshold |
| High quality | Stronger model, curated context, validation | Higher cost and latency |
| Low cost | Economical model, output limits, caching | May increase retries or business errors if model lacks capability |
| Predictable SLA | Routing, concurrency limits, fallback, circuit breaker | Fallback may alter quality |
| Sensitive data | Internal or approved model/provider | Fewer choices or dedicated infrastructure needed |

Do not optimize a single metric in isolation. A cheap model with a high error rate can raise support and manual review costs. A very fast model that frequently requires re-runs can end up slower and more expensive across the full pipeline.

## 15. Monitoring Production Models

Record metadata per request:

- Task type and routing policy version.
- Actual provider, model/deployment, and region if permitted to log.
- Prompt/template version and key options.
- Input/output token usage if provided by the provider.
- TTFT, generation duration, end-to-end latency, and queue wait.
- Validation, moderation, retry, and fallback statuses.
- Estimated cost or reconciled billing cost.

Do not log API keys, access tokens, or full sensitive prompts/responses by default. Use correlation IDs and traces to link steps; avoid combining model IDs with high-cardinality request IDs in metric labels unless necessary.

Monitor trends by model/version. When a provider updates a model alias or deployment, quality and latency can shift even without code changes. Including model version or deployment identity on dashboards helps catch regressions.

## 16. A/B Testing and Rolling Out New Models

Before changing the default model, run shadow evaluation or A/B tests:

1. Select a representative request set and define quality/SLA criteria.
2. Run the new model on an approved dataset copy or sanitized shadow traffic.
3. Compare rubric quality, p50/p95, error rates, usage, and cost.
4. Inspect segments by language, tenant, modality, and task.
5. Canary a small percentage of eligible requests.
6. Watch alerts and roll back if quality or latency crosses thresholds.

Do not send the same data to a new provider if that provider is not approved for that data class. Shadow mode is still data processing and can incur costs.

## 17. Testing Model Selection Policies

Unit tests for a routing policy should verify key conditions:

1. Classification tasks select the configured fast model.
2. Complex tasks select a model meeting quality requirements.
3. Vision/audio tasks route only to models with matching capabilities.
4. Requests containing sensitive data never route to providers outside the allowlist.
5. Slow or rate-limited providers trigger fallback the exact expected number of times.
6. Misconfigured requests are not retried or fallen back blindly.
7. Overall deadlines are respected across retries or fallbacks.
8. Actual model, route, and selection rationale are recorded.

Benchmark tests should run on a representative dataset with multiple repetitions and varying concurrency levels. For non-deterministic models, compare quality distributions and pass rates rather than requiring identical outputs every time.

## 18. Self-Check

1. Why might a model suitable for classification not be suitable for multi-step analysis?
2. What aspects of response time do p50, p95, and p99 reflect?
3. Why should TTFT be measured separately from completion time when streaming?
4. Which variables must be controlled for a fair model benchmark?
5. When should a request be routed from a fast model to a high-quality model?
6. Why must fallback obey the same capabilities and data policies as the primary route?
7. How do queue wait and concurrency affect throughput?
8. How can you A/B test a new model without sending data to an unapproved provider?

Selecting models based on quality and response time requirements starts with each task's requirements, measuring quality on representative data, and tracking latency via percentiles. Use dedicated `ChatClient` instances per model, route with backend policies, control fallback and concurrency, and re-evaluate regularly as models or providers evolve.
