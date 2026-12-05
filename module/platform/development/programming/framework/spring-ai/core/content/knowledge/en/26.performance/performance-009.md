# Setting Budgets, Quotas, and Alert Thresholds for Applications

A Spring AI application can generate costs and system load across many types of operations: chat model calls, embedding generation, data retrieval, moderation, image generation, tool calling, and retries. If you only monitor the end-of-month invoice or set a single global request limit, operations teams struggle to tell which tenant is consuming excessive resources, which feature is over budget, or when to shed load before the provider returns errors.

Budgets and limits must be designed from the request level up to the tenant and system-wide levels. Before calling the model, the application must decide whether a request has sufficient quota, token budget, time, and concurrency; after the call completes, it must record actual usage or an estimated state. Metrics and alert thresholds help detect budget overrun trends, degrading latency, quota exhaustion, or overloaded providers.

This lesson covers setting latency/cost/token budgets, bounding request counts and resources, managing tenant/provider quotas, controlling concurrency and queues, applying admission control, recording usage with Micrometer, and building alerts based on SLOs, error budgets, and actual consumption.

## Learning Objectives

After this lesson, you can:

- Distinguish budgets, quotas, rate limits, concurrency limits, and timeouts.
- Define limits at the request, user/tenant, provider/model, and global system levels.
- Set token, cost, latency, context, media, and workflow budgets.
- Reserve quota before requests and reconcile usage after responses.
- Prevent concurrent requests from exceeding quotas or budgets.
- Design admission control, queue bounds, and degraded modes.
- Record usage, latency, error, and quota metrics with Micrometer.
- Configure alerts based on consumption thresholds, SLOs, and error-budget burn rates.
- Avoid high metric cardinality and noisy alerts.

## 1. Distinguishing Budgets and Limits

These concepts are often used together but serve different purposes:

| Concept | Meaning | Example |
|---|---|---|
| Budget | Resources/cost permitted within a scope | Max 5 USD per workflow or 500 USD per day |
| Quota | Usage allocation granted to an entity for a period | 1,000 requests/day per tenant |
| Rate limit | Request rate cap over a time window | 20 requests/second |
| Concurrency limit | Cap on simultaneously active tasks | Max 8 concurrent generations |
| Timeout/deadline | Wait time cap | Max 30 seconds per request |
| Resource limit | Cap on input/output size or volume | 20,000 input tokens, 2 images/request |
| Alert threshold | Threshold triggering a warning or action | Alert when daily quota reaches 85% |

A tenant may still have monthly quota remaining yet hit a per-minute rate limit. A request may fit within the token budget yet be rejected because concurrency is full. A task may finish within its timeout yet exceed its cost budget. Therefore, do not replace these distinct controls with a single number.

### Hard Limits and Soft Limits

- **Hard limit**: requests exceeding the limit are rejected or stopped per policy.
- **Soft limit**: requests are still processed while emitting an alert, requiring confirmation, or switching to a reduced-quality mode.

For example, 80% of the monthly budget can be a soft alert; 100% is a hard limit. For critical tasks, a slight overrun may be permitted via an approval mechanism or emergency budget, provided the approver/flow and validity window are logged.

## 2. Defining Budget Scopes

An AI application typically needs multiple levels of budgets coexisting:

| Scope | Purpose | Example Limits |
|---|---|---|
| Per request | Prevent one request from consuming too much | Max input/output tokens, cost cap, deadline |
| Per user | Prevent one user from monopolizing resources | Requests/day, concurrent generations |
| Per tenant | Allocate fairly by customer/plan | Cost/month, tokens/day, media storage |
| Per feature | Control features with distinct cost profiles | Image generation quota, RAG context budget |
| Per provider/model | Respect upstream quotas and capacity | Requests/minute, tokens/minute, concurrency |
| Global application | Protect overall budget and infrastructure | Total cost/day, queue size, active calls |

Tenant limits must be enforced on the backend based on authenticated identity. Never accept a tenant ID, service tier, or quota from the request body and trust it directly.

### Separating Business Budgets from Technical Budgets

Business budgets represent the spend or usage allocation granted to customers. Technical budgets represent application/provider capacity such as connections, concurrency, queues, and timeouts. The two are related but not identical.

For example, a tenant may still have monetary budget left while the provider is rate-limiting the entire region. Conversely, the provider may have spare capacity while the tenant has exhausted its monthly quota. The application must check both before admitting a request.

## 3. Cataloging Resources to Control

Not every model bills or consumes resources the same way. Catalog resources by abstraction and provider:

| Task | Resources to Track |
|---|---|
| `ChatModel` | Input/output tokens, request count, latency, output length, retry attempts |
| `EmbeddingModel` | Input tokens or item count, batch size, vector count, latency |
| `ImageModel` | Image count, dimensions, quality/model tier, byte size, generation latency |
| `ModerationModel` | Items/characters/tokens or provider billing units, latency, outcome |
| RAG/`VectorStore` | Query count, `topK`, chunk count, embedding calls, storage, and retrieval latency |
| Tool calling | Tool call count, tool duration, side effects, external API quotas |
| Streaming | Active streams, duration, chunks/bytes, cancellations, and buffer size |
| Media storage | Stored bytes, GET/PUT requests, egress, retention, and object count |

Billing units must come from the current provider contract and usage metadata. Never infer price or usage from character count, chunk count, or call count if the provider bills by another unit.

### Setting Resource Caps Before Calling the Model

Commonly required caps:

- Input text length and number of messages in history.
- Input token estimate and maximum output tokens.
- Context/RAG token budget, `topK`, and query expansion count.
- Image count, image resolution, total media bytes, and allowed formats.
- Tool call count and model-tool iteration loops.
- Attempt/retry count and overall deadline.
- Concurrency, queue depth, and queue wait time.

Specific values must be chosen per model, provider, feature, and workload. A limit reasonable for ticket classification may be far too low for long-document summarization.

## 4. Setting Latency Budgets for Requests and Workflows

A latency budget splits total allowed time across pre-model, model, and post-model stages. Example of an endpoint targeting 5-second completion:

| Stage | Illustrative Budget |
|---|---:|
| Admission, authentication, and session read | 150 ms |
| RAG, moderation, and prompt preparation | 700 ms |
| Connection and request transmission | 250 ms |
| Provider/model response | 3,300 ms |
| Validation and response delivery | 300 ms |
| Buffer | 300 ms |
| **Total** | **5,000 ms** |

This is an allocation example, not a default Spring AI SLA. Measure p50/p95/p99 and build budgets from real data.

### Per-Stage Timeouts and Overall Deadlines

- Connection timeout bounds connection establishment.
- Per-attempt timeout bounds a single provider call.
- Stage timeout bounds retrieval, moderation, or a workflow step.
- Overall deadline bounds the entire request, including queueing, retries, and backoff.

Timeouts must align with remaining deadline time. Do not give every stage a full independent timeout if the total workflow must satisfy a shorter SLA.

### Budgets for Streaming

With streaming, a single completion time figure does not reflect the full experience. You can define:

- TTFT target: maximum time to the first chunk.
- Idle timeout: maximum gap between chunks.
- Maximum stream duration: maximum lifetime of a stream.
- Maximum output tokens/chunks/bytes: cap on emitted data volume.
- Maximum concurrent streams: cap on simultaneously active streams.

Client disconnect must cancel the subscription and release resources. Never keep a stream open indefinitely simply because no completion signal has arrived from the provider.

## 5. Setting Token Budgets and Context Budgets

### Input and Output Budgets

A chat request can define:

- Input token ceiling to bound prompts, history, and context.
- Output token ceiling to bound generation.
- Total token budget per user/tenant within a period.
- Per-step token budgets in multi-model workflows.

Input token estimates should use a model-compatible tokenizer when available. If estimating only from characters, mark it clearly as a rough estimate. After the response arrives, prefer provider-returned usage metadata for reconciliation.

### Allocating a Context Budget

With RAG, the context window must be partitioned among system instructions, conversation history, the question, retrieved documents, tool definitions, and output budget. You can define a budget table:

| Component | Example Token Budget |
|---|---:|
| System/developer instructions | 1,000 |
| History | 2,000 |
| User input | 1,000 |
| Retrieved context | 5,000 |
| Tool/schema overhead | 1,000 |
| Output reserve | 2,000 |
| **Total** | **12,000** |

The total budget must stay below the model's actual context limit, leaving room for formatting overhead and tokenizer variance. Do not fill the entire context window merely because the model permits it; excessively long context can raise latency and degrade retrieval quality.

### When Exceeding the Token Budget

The application can:

1. Reject oversized inputs with a clear error message.
2. Summarize older history according to policy.
3. Reduce RAG chunk counts or rerank to select more relevant passages.
4. Trim input data according to schema without dropping required fields.
5. Select a model with a larger context window if capabilities, privacy, and cost permit.
6. Offload long tasks to asynchronous jobs.

Never silently slice strings in the middle of structured data or critical evidence. If truncation is necessary, retain status and metadata indicating what was omitted.

## 6. Setting Cost Budgets and Estimating Cost

### Estimating Chat Cost

If the provider bills by input/output tokens, a simple estimate is:

\[
C_{chat} = \frac{T_{in}}{10^6}P_{in} +
           \frac{T_{out}}{10^6}P_{out}
\]

Where `T_in` and `T_out` are billable tokens and `P_in` and `P_out` are prices per million tokens from the provider's schedule at the time of use. Additional charges may apply for cached tokens, reasoning tokens, media, tools, or per-request fees.

Do not hard-code prices inside business logic when you can maintain versioned pricing tables with effective dates. Provider prices can vary by model, region, tier, and token type.

### Multi-Step Cost

For multi-call workflows:

\[
C_{workflow} = \sum_{i=1}^{n} C_{attempt_i} +
               C_{embedding} + C_{moderation} +
               C_{media} + C_{storage} + C_{tools}
\]

Include only components actually present in the workflow. Each retry/fallback can incur fresh charges; never count only the final successful attempt.

### Per-Request Cost Cap

Before calling the model, the backend can estimate cost from input size, output token limit, model profile, and expected steps. If the estimate exceeds the cap, it can:

- Lower output budget or context if requirements are still met.
- Select a cheaper model that meets capability and quality thresholds.
- Request user confirmation or plan upgrade.
- Reject the request due to quota/budget limits.

After the provider returns usage, compute actual cost using the active pricing schedule. If the provider omits sufficient usage, mark it as estimated and reconcile against billing data; never record an estimate as actual.

### Do Not Use One Cost Unit for All Models

Embeddings, image generation, moderation, vector storage, and egress may bill by tokens, images, requests, bytes, duration, or tiers. Create per-provider/service cost adapters to convert into an internal accounting unit while preserving raw usage and currency/source for auditing.

## 7. Quotas and Pre-Call Reservation

If you check quotas only after the response arrives, the request has already consumed resources before discovering the tenant exceeded its limit. For costly requests, reserve a portion of quota before calling the provider.

A general workflow:

1. Authenticate the tenant and determine plan/quota from the backend.
2. Estimate maximum potential usage.
3. Atomically reserve a request slot, token/cost allowance, or concurrency permit.
4. If reservation fails, reject or enqueue the request per policy.
5. Call the model/provider.
6. Record actual usage and compute the delta against the reservation.
7. Commit the consumed portion and release the remainder.
8. If the request fails before incurring usage, release the reservation; if usage is unknown due to timeout, keep a pending state for reconciliation.

### Why Must Reservations Be Atomic?

Suppose a tenant has 100 quota units remaining. Two concurrent requests both read a balance of 100 and each reserves 70. Without a transaction/atomic update, both could be admitted, resulting in 140 total reserved units.

Solutions include:

- Database transactions with conditional updates `used + reserved + requested <= limit`.
- Atomic counters or transaction scripts in the quota store.
- Reservation records with explicit states and expirations.
- Idempotency keys so the same request does not reserve multiple times.

With multiple application instances, in-memory counters within a single JVM cannot enforce tenant-wide quotas.

### Reservation States

These can be modeled as:

| State | Meaning |
|---|---|
| `RESERVED` | Quota held, final usage result not yet received |
| `COMMITTED` | Actual usage has been reconciled |
| `RELEASED` | Reservation has been released |
| `PENDING_RECONCILIATION` | Outcome unclear, needs provider reconciliation |
| `EXPIRED` | Reservation timed out and was handled per policy |

Reservations need a TTL and a reconciliation job so crashed requests do not hold quota forever.

## 8. Rate Limits, Concurrency, and Queue Bounds

These three mechanisms protect the system along different dimensions.

### Rate Limit

Rate limits cap request velocity over a time window. Token buckets or leaky buckets allow controlled bursts while enforcing an average rate.

Apply limits by:

- Tenant/user: ensures fairness.
- Provider/model: respects upstream quotas.
- Feature: protects expensive operations.
- Global: keeps total load within capacity.

### Concurrency Limit

Concurrency limits cap simultaneously active tasks. Use semaphores/bulkheads or concurrency controls in reactive pipelines. For example, `flatMap(..., 4)` bounds four inner publishers within one pipeline; it does not automatically cap total requests across multiple HTTP requests or instances.

### Queue Bound

Queues absorb short bursts, but unbounded queues steadily raise latency and tie up requests/resources. Configure:

- Maximum queue capacity.
- Queue wait timeout.
- Overall deadline inclusive of wait time.
- Policy to reject or convert to an async job when the queue is full.
- Metrics for queue depth and oldest item age.

### Estimating Initial Concurrency

Little's Law for a steady-state system:

\[
L = \lambda W
\]

Where `L` is average active requests, `λ` is arrival rate (requests/second), and `W` is average processing time (seconds). For example, 5 requests/second with an average processing time of 2 seconds yields roughly 10 average active requests.

This is an average load estimate, not the optimal concurrency limit. Account for tail latency, bursts, provider quotas, memory, connection pools, and headroom before setting production limits.

## 9. Admission Control and Degraded Mode

Admission control decides which requests are accepted for processing when capacity or quota is constrained. Check sequentially:

1. Is the request valid and is the user authorized to use the feature?
2. Does the tenant have remaining quota and budget?
3. Does the provider/model have remaining rate/concurrency capacity?
4. Does the queue have space and is sufficient deadline remaining?
5. Does the request satisfy input/media/context limits?

If conditions fail, return HTTP 429/503 or an appropriate business error code, including retry guidance when a retry window is reliably known. Never hold requests in an unbounded queue.

### Degraded Mode

When approaching thresholds, activate pre-designed load-shedding modes:

- Switch to a faster/cheaper model if capabilities and quality thresholds are still met.
- Skip optional analysis steps.
- Lower `topK` or tighten RAG context after quality validation.
- Disable non-essential features such as generating multiple image variants.
- Move batch work to background queues.
- Return temporarily unavailable for features that cannot safely degrade quality.

Never automatically bypass mandatory moderation, permission checks, or validation solely to reduce latency/cost. A degraded mode needs a name, trigger condition, concrete behavior, and tracking metric.

## 10. Configuring Limits in Spring Boot

Group application limits into configuration properties instead of scattering hard-coded constants:

```java
@ConfigurationProperties(prefix = "app.ai.limits")
@Validated
public record AiLimitsProperties(
    @Min(1) int maxInputCharacters,
    @Min(1) int maxOutputTokens,
    @Min(1) int maxConcurrentRequests,
    @Min(1) int maxRequestsPerMinute,
    @NotNull Duration requestDeadline,
    @NotNull BigDecimal maxEstimatedCost
) {}
```

YAML example:

```yaml
app:
  ai:
    limits:
      max-input-characters: 20000
      max-output-tokens: 1500
      max-concurrent-requests: 12
      max-requests-per-minute: 60
      request-deadline: 30s
      max-estimated-cost: 0.25
```

These numbers illustrate a hypothetical application. Choose values based on provider quotas, model, task type, tenant plan, and load tests. Use validation to fail fast if settings are negative, zero, or invalid; for complex configurations, add cross-field checks such as requiring `requestDeadline` to exceed individual stage timeouts.

### Pre-Call Validation

```java
public void validateRequest(AiRequest request, TenantQuota quota) {
    if (request.text().length() > limits.maxInputCharacters()) {
        throw new AiRequestTooLargeException();
    }

    if (request.maxOutputTokens() > limits.maxOutputTokens()) {
        throw new AiBudgetExceededException("output-token-limit");
    }

    if (!quota.hasAvailableBudget()) {
        throw new AiQuotaExceededException();
    }
}
```

This is an example of application-level validation. `quota.hasAvailableBudget()` should rely on an atomic reservation in the quota store rather than reading a potentially stale cache value. Never accept `maxOutputTokens` or quota from the client as authority to bypass limits; the backend must clamp or reject per policy.

## 11. Recording Usage and Quota Metrics with Micrometer

Metrics help answer:

- How many requests are accepted, rejected, or queued?
- How fast are tokens and costs growing?
- Which tenant/provider is approaching quota?
- Are concurrency and queues hitting limits?
- Are p95/p99 latency and error rates breaching SLOs?

A starter metric set can include:

| Metric | Type | Purpose |
|---|---|---|
| `ai.requests` | Counter | Logical requests by outcome/task |
| `ai.provider.attempts` | Counter | Provider attempts, including retries |
| `ai.tokens.input` / `ai.tokens.output` | Counter | Cumulative token usage when available |
| `ai.cost.estimated` / `ai.cost.actual` | Counter | Estimated and actual costs |
| `ai.request.duration` | Timer | End-to-end latency |
| `ai.provider.duration` | Timer | Duration per provider attempt |
| `ai.request.active` | Gauge | Active in-flight requests |
| `ai.queue.depth` | Gauge | Queued tasks waiting |
| `ai.quota.remaining` | Gauge | Remaining quota for selected bucket |
| `ai.request.rejected` | Counter | Requests rejected due to limits |

Metric names should follow your existing observability conventions. For token/cost counters, specify units and currency clearly; never add differing units into a single metric without proper tags or normalization.

### Example Recording Counters and Timers

```java
public class AiUsageMetrics {
    private final MeterRegistry registry;

    public AiUsageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordRequest(String task, String outcome) {
        Counter.builder("ai.requests")
            .tag("task", task)
            .tag("outcome", outcome)
            .register(registry)
            .increment();
    }

    public void recordTokens(String modelProfile, long input, long output) {
        registry.counter("ai.tokens.input", "model", modelProfile)
            .increment(input);
        registry.counter("ai.tokens.output", "model", modelProfile)
            .increment(output);
    }
}
```

This snippet illustrates Micrometer `Counter`; in production, pre-register meters or use your application's helper/Observation conventions. `task`, `outcome`, and `modelProfile` must come from bounded value sets—never prompts, request IDs, or user IDs.

### Actual Usage vs. Estimates

Before calling, the application usually has only an estimate. After the response, the provider may return actual usage. Store them separately:

- `estimated`: used for admission/reservation and forecasting.
- `actual`: taken from provider usage metadata/invoices when available.

If actual usage is missing, keep `UNKNOWN` or `PENDING_RECONCILIATION`. Never substitute an estimate and label it as actual.

## 12. Cardinality and Sensitive Data in Metrics

Never use nearly unbounded values as metric tags:

- User ID, or tenant ID if there are very many tenants.
- Request ID, conversation ID, operation ID.
- Prompt text, file names, document IDs, URLs.
- Exception messages or tool arguments.

These values can appear in controlled logs/traces when needed for investigation. Metrics should use bounded labels such as `task`, `provider`, `model_profile`, `outcome`, `region`, or `limit_type`.

If you need per-tenant quota views, use paginated quota tables/dashboards or controlled log analytics rather than creating an unbounded metric time series per tenant.

## 13. Setting Alert Thresholds

Alerts should reflect user impact and resource exhaustion risk. Common alert groups:

### Usage and Cost Alerts

| Example Condition | Severity | Action |
|---|---|---|
| 70% of period budget consumed | Warning | Notify budget owner, inspect trend |
| 85% of period budget consumed | High | Check forecast, consider shedding optional load |
| 95% of period budget consumed | Critical | Prepare hard limit/approval per policy |
| Forecast exceeds 100% before period end | High | Adjust quotas, capacity, or plans |
| Abnormal spend spike vs. baseline | Warning/High | Check retry storms, prompt size, and traffic |

Percentages are illustrative examples. Choose thresholds based on billing cycle, response lead time, and product headroom.

### Latency and Reliability Alerts

- p95/p99 end-to-end latency consistently exceeds the SLO.
- TTFT rises above target for streaming endpoints.
- Timeout or provider error rate increases.
- Retry attempts/request climb abnormally.
- Connection pool pending count, queue depth, or oldest queue age crosses thresholds.
- Circuit breakers open or bulkhead rejections rise.

### Quota and Capacity Alerts

- Provider RPM/TPM/concurrency approaches quota.
- Remaining tenant quota drops below warning level.
- Active requests remain close to the concurrency cap.
- Queue stays full or queue wait exceeds deadline budget.
- Storage/media bytes grow rapidly or object cleanup backlog builds up.

### Usage Alerts Must Incorporate Consumption Velocity

Alerting only on "80% of budget used" may be too late with 2 days left or too noisy at the start of the month. Combine:

- Percentage of budget consumed.
- Time remaining in the period.
- Recent consumption rate.
- End-of-period forecast.
- Variance against baseline.

For example, a tenant consuming 60% of its monthly budget in 20% of the elapsed period is at risk of overrun even before reaching 80%.

## 14. SLOs, Error Budgets, and Burn Rate

An SLO defines reliability/latency targets over a time window. An error budget is the allowable amount of failures before breaching the SLO.

For example, a 99.9% availability SLO over 30 days allows about 0.1% of requests to miss success criteria as defined by the SLI. If the current error rate burns through that error budget too fast, alert before the period ends.

### Burn Rate

Burn rate compares current error-budget consumption speed against the steady rate sustainable across the entire window. A burn rate of 1 means the system consumes error budget right at the sustainable rate; a burn rate of 5 means five times faster.

Multiple windows can be used:

- Short windows to detect severe ongoing incidents.
- Long windows to avoid paging on brief spikes.

Exact thresholds depend on the SLO, traffic volume, and team response capacity. Never copy thresholds verbatim from another service without evaluation.

### Defining Meaningful SLIs for AI

Do not measure only HTTP 200. A request can return HTTP 200 while producing unparseable content or violating the output contract. SLIs can include:

- Request completes within deadline.
- Output parsing/validation succeeds.
- Required moderation/policy checks complete.
- RAG returns relevant sources per rubric where measurable.
- Not rejected due to internal non-policy errors.

Semantic quality is difficult to reduce to a single online metric. Combine reliability SLIs with offline evaluation and human review.

## 15. Alert Fatigue and Automated Actions

Too many alerts or alerts lacking clear actions train operations teams to ignore them. Every alert should answer:

1. What is happening?
2. What is the impact on users or budget?
3. How long has the threshold been breached?
4. Who owns it?
5. Which dashboard/runbook should be opened?
6. What action is safe to take?

Never automatically switch models, degrade quality, or lock out tenants based on a single brief metric spike. Use confirmation windows, hysteresis, or multi-condition rules to avoid flapping.

Automated actions can include:

- Rejecting new requests when hard concurrency caps are full.
- Pausing batch jobs when provider quota is nearly exhausted.
- Switching to an approved degraded mode.
- Opening a circuit breaker during prolonged provider errors.
- Dispatching notifications when forecasts exceed budgets.

Actions altering quotas, billing, or tenant permissions should follow explicit policies and audit trails.

## 16. Handling Threshold Breaches Consistently

When requests approach or breach limits, respond consistently:

| Situation | Suggested Behavior |
|---|---|
| Exceeds input size | Return validation error stating allowed limit |
| Tenant quota exhausted | Reject with quota error code; provide reset time if known |
| Provider rate limit | Back off per `Retry-After`, queue, or return appropriate 429 |
| Concurrency slots full | Wait in bounded queue or fail fast |
| Exceeds cost estimate | Safely reduce options, require confirmation, or reject |
| Insufficient remaining deadline | Do not start another attempt; return timeout/deadline result |
| Global budget nearly exhausted | Shed optional tasks or defer batches to scheduled windows |

Do not retry a request rejected for hard quota exhaustion as if it were a network glitch. Return stable error codes so clients can display appropriate messages.

## 17. Quota Security and Fairness

Quotas are part of access control and cost protection:

- Extract tenant/user from the authenticated security context.
- Never allow clients to modify plans, limits, or usage.
- Separate quotas across features and models/providers.
- Prevent one tenant from monopolizing concurrency via per-tenant bulkheads.
- Protect quota stores with authorization and auditing.
- Never leak another tenant's quota or usage in error responses.
- Provide an emergency override mechanism with approver, reason, and expiration.

When sharing quotas across multiple instances, storage/counters must support atomic updates. Have a fallback strategy when the quota service is unavailable: fail closed for expensive operations, or use a small, bounded, pre-approved local emergency budget.

## 18. Testing Budgets, Limits, and Alerts

### Unit Testing Quotas and Reservations

- Requests within quota reserve successfully.
- Requests exceeding quota are rejected.
- Two concurrent requests cannot both over-reserve the remaining balance.
- When actual usage is lower than the reservation, the excess is released.
- Timeouts with unknown usage transition to reconciliation.
- Retries with the same idempotency key do not double-reserve.

### Unit Testing Limits

- Input/output tokens exceeding thresholds.
- Context/RAG `topK` exceeding limits.
- Media count/byte size exceeding limits.
- Concurrency and rate limits.
- Full queue or queue wait timeout.
- Deadline expiring before the next attempt.

### Testing Metrics and Alerts

- Counters increment accurately per logical request and provider attempt.
- Estimated and actual costs are recorded separately.
- Tags contain no user IDs, request IDs, or prompts.
- Alerts fire accurately when thresholds are breached over the required window.
- Hysteresis prevents alert flapping.
- Burn-rate alerts reflect the SLO error budget.

### Load Testing

Generate ramping load and bursts to verify:

- Admission control keeps active concurrency within bounds.
- Queues remain bounded and reject properly when full.
- Provider RPM/TPM stay within configured quotas.
- How p95/p99 latency and error rates behave.
- One tenant cannot degrade other tenants beyond design limits.
- Reservation/usage accounting does not drift under concurrent load.

You do not need to call real models for every unit test. Use fake providers and controllable clocks to deterministically test quotas, backoff, reset windows, and alert logic; use cost-bounded integration/load tests against real providers.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting only request-count quotas | Long/expensive requests consume excessive tokens or money | Combine request, token, cost, and resource limits |
| Checking quota only after response | Resources already consumed before detecting overrun | Reserve beforehand and reconcile afterward |
| Using a single-JVM counter for cluster quotas | Multiple instances collectively exceed quota | Use an atomic/distributed quota store |
| Having only a concurrency limit | Can still exceed RPM/TPM | Combine with rate limits and token budgets |
| Unbounded queues | Latency climbs and ties up resources | Queue bounds, wait timeouts, and admission control |
| Treating estimates as actual billing | Inaccurate cost reporting | Store estimate/actual with separate sources and statuses |
| Same alert threshold for every tenant | Alerts do not fit plans or workloads | Tailor thresholds to policy and baseline |
| Putting tenant/request IDs in metric tags | Monitoring cardinality and costs explode | Use bounded tags; place IDs in controlled logs |
| Alerting only on % of budget | Ignores burn velocity and forecasts | Combine usage ratio, remaining time, and burn rate |
| Silently degrading quality under load | Outputs may fail business requirements | Use evaluated and approved degraded modes |

## 20. Workflow for Implementing Budgets and Alerts

When adding usage controls to a Spring AI application, proceed in order:

1. Inventory abstractions, providers, features, and generated resources.
2. Define hard/soft limits per request, user/tenant, provider, and globally.
3. Set latency, token, cost, context, media, retry, and concurrency budgets.
4. Centralize validated, versioned configuration; avoid scattered hard-coding.
5. Implement atomic quota reservations before provider calls.
6. Record actual usage after responses; handle unknown usage via reconciliation.
7. Apply rate limiters, bulkheads, bounded queues, and admission control.
8. Define degraded modes and exact behavior when each limit is hit.
9. Instrument request/attempt/usage/latency/quota metrics with low cardinality.
10. Configure alerts based on budget usage, forecasts, SLOs, and error-budget burn rates.
11. Test concurrency, reservations, reset windows, load, and alert behavior.
12. Periodically review thresholds against workloads, provider pricing, and operational data.

## Conclusion

Budgets and limits let a Spring AI application control both cost and capacity. Distinguish budgets, quotas, rate limits, concurrency, timeouts, and resource limits; enforce them at the request, tenant, provider, and global levels. For expensive operations, reserve quota before calling, record actual usage after responses, and reconcile ambiguous timeout outcomes.

Micrometer metrics and alert thresholds must reflect usage, latency, reliability, and budget burn velocity. Combine percentage thresholds with forecasts, SLOs, and error-budget burn rates; keep metric labels low-cardinality; and define safe actions when thresholds are hit. When limits, accounting, and alerts are designed together, the application protects provider capacity, allocates fairly across tenants, and prevents unexpected AI spend.
