# Monitoring Quotas, Rate Limits, and Cost Anomalies

A Spring AI application can run smoothly in testing yet hit failures as traffic grows: the provider returns `429`, request queues grow long, retries multiply model calls, and bills rise faster than user counts. Monitoring only CPU or total request count makes it hard for operations teams to tell whether the system is hitting RPM, TPM, concurrent request limits, or provider budgets.

Quota and cost monitoring must combine data from the application, provider, and billing system. The application knows which request called which model, which tenant triggered it, and actual token usage; the provider knows account limits and rate-limit state; billing knows recorded charges. No single source consistently captures all three views.

After this lesson, you will be able to:

- Distinguish quotas, rate limits, concurrency limits, and budgets.
- Measure requests, tokens, retries, `429` errors, and utilization by provider/model.
- Design backoff, jitter, queues, and concurrency controls to prevent retry storms.
- Estimate costs using usage and versioned price tables.
- Detect anomalies using burn rate, baselines, and traffic segmentation.
- Configure dashboards, alerts, and runbooks for approaching limits.

## 1. Understanding Limit Types

Model providers can enforce multiple limits simultaneously. Names and calculation rules vary across providers, models, regions, projects, and deployments. Always verify the actual quotas of the account and API you are using.

| Limit type | Common unit | Operational meaning |
|---|---|---|
| RPM (requests per minute) | Requests/minute | Caps calls within a time window |
| TPM (tokens per minute) | Tokens/minute | Caps combined input and/or output tokens per provider rules |
| RPD (requests per day) | Requests/day | Caps calls per day or billing cycle |
| TPD (tokens per day) | Tokens/day | Caps tokens per day or cycle |
| Concurrent requests | In-flight requests | Caps requests executing simultaneously |
| Context window | Tokens per request | Caps total tokens a single model call can accept or generate |
| Spend/budget limit | Dollars per period | Budget threshold or spend cap for a project/account |
| Application rate limit | Requests or tokens per tenant/user | Application-enforced cap for fair resource sharing |

Quotas and rate limits are related but not synonymous. A quota usually represents total resources allocated over a cycle or allowable consumption. A rate limit caps consumption speed within a short window. A system can have ample monthly quota left yet still be rejected for breaching TPM in the current minute. Likewise, budget alerts or spend limits do not necessarily synchronize instantaneously with API requests.

Also distinguish three limit categories:

- **Hard limit:** crossing the threshold results in rejection or inability to proceed until quota resets or increases.
- **Soft limit:** warning threshold prompting operators to throttle load, swap models, or request quota increases.
- **Application limit:** self-imposed system cap, such as max 20 requests/minute per tenant or a daily token budget.

Never infer quota status from a single error code. `429` typically signals a rate limit or quota issue, yet pinpointing the exact cause requires reading the error code, filtered response body, and limit headers supplied by the provider. A billing exhaustion or periodic quota depletion requires different handling than a brief TPM burst.

## 2. Building a Usage Model for a Spring AI Application

Every model call should emit a usage record linked to the request, model, and purpose. A minimal schema might contain:

| Field | Purpose |
|---|---|
| `request_id` | Look up requests in logs/traces; never use as a metric label |
| `provider`, `model`, `deployment` | Identify where quota was consumed |
| `operation` | Chat, embedding, rerank, or other AI operation |
| `tenant_tier` or `tenant_group` | Analyze resource distribution across bounded-cardinality groups |
| `prompt_tokens`, `completion_tokens`, `total_tokens` | Measure actual token consumption when provider supplies usage |
| `attempt`, `retry_count` | Distinguish initial calls from retries |
| `status`, `error_code`, `http_status` | Analyze outcomes and failure causes |
| `duration_ms`, `queue_wait_ms` | Measure processing time and wait time |
| `pricing_version`, `estimated_cost` | Compute costs under the applied price table |
| `timestamp`, `environment`, `release_id` | Analyze across time and deployment versions |

Record fine-grained identifiers such as `request_id`, `trace_id`, and `conversation_ref` in logs or traces. In metrics, use only bounded-value labels such as provider, model, operation, environment, status, or tenant tier. Creating labels per user or tenant ID scales time series with user count and can overload the metrics backend.

### 2.1. Measuring Requests, Tokens, and Retries

Essential metrics to maintain:

| Suggested metric | Type | Purpose |
|---|---|---|
| `spring.ai.provider.requests` | Counter | Total provider calls by status |
| `spring.ai.provider.tokens` | DistributionSummary or Counter | Token distribution or totals across input/output dimensions |
| `spring.ai.provider.retries` | Counter | Retry counts due to timeouts, rate limits, or transient errors |
| `spring.ai.provider.rate.limited` | Counter | Number of rate-limited responses |
| `spring.ai.provider.request.duration` | Timer | Provider call latency |
| `spring.ai.provider.queue.wait` | Timer | Time a request waits for a slot |
| `spring.ai.provider.inflight` | Gauge | Active in-flight requests |
| `spring.ai.cost.estimated` | Counter or DistributionSummary | Estimated cost by currency and model |

Metric names are illustrative internal conventions. When using Micrometer, names can be normalized according to your registry and backend. Standardize naming conventions and units before building dashboards.

### 2.2. Example Recording Usage with Micrometer

The example below illustrates recording tokens, requests, and rate limits using `MeterRegistry`. `promptTokens` and `completionTokens` must come from provider response usage metadata; never infer token counts from character length.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import org.springframework.stereotype.Component;

@Component
public class ProviderUsageMetrics {

    private final MeterRegistry registry;

    public ProviderUsageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCompleted(
            String provider,
            String model,
            String operation,
            long promptTokens,
            long completionTokens) {

        Tags commonTags = Tags.of(
                "provider", provider,
                "model", model,
                "operation", operation,
                "status", "success");

        registry.counter("spring.ai.provider.requests", commonTags)
                .increment();

        registry.summary("spring.ai.provider.tokens.input",
                "provider", provider, "model", model)
                .record(promptTokens);

        registry.summary("spring.ai.provider.tokens.output",
                "provider", provider, "model", model)
                .record(completionTokens);
    }

    public void recordRateLimited(
            String provider,
            String model,
            String operation) {

        registry.counter("spring.ai.provider.rate.limited",
                "provider", provider,
                "model", model,
                "operation", operation)
                .increment();
    }
}
```

In real applications, record successes, provider errors, timeouts, and retries alike. If one request retries three times, provider request metrics reflect three actual calls, whereas business request metrics reflect one user request. Separating these two concepts reveals how retries amplify load and cost.

With Spring AI, usage can be extracted from `ChatResponse` metadata when supported by your provider and Spring AI version. Exact type names, getters, and availability vary by release/provider; check your project's specific API. If a provider omits usage on an error response or incomplete stream, record a missing-data state rather than defaulting to 0.

## 3. Reading Rate-Limit and Quota Signals from Providers

When a request is rejected, persist enough metadata to classify the root cause. Possible provider headers include:

- Request or token limit for the current window.
- Remaining allowance in the window.
- Reset timestamp or duration.
- `Retry-After` indicating how long to wait before retrying.
- Provider-issued request ID to assist vendor support lookups.

Not every provider returns every header, and header names are not uniform. Build provider-specific adapters reading officially documented fields. Never log raw response bodies if they could contain request content or sensitive data; log only error codes, status, allowlisted quota headers, and provider request IDs.

### 3.1. Classifying Errors Before Retrying

| Scenario | Common indicators | Action |
|---|---|---|
| Short-term rate limit | `429`, rate-limit error code, possibly `Retry-After` | Wait as instructed, back off, and cap retries |
| Periodic quota exhausted | `429` or quota code, distant reset timestamp | Queue or shed load until reset; consider quota increase |
| Budget/billing exhausted | Billing or budget error code | Stop non-essential requests, check budget/account; retrying endlessly won't help |
| Context too long | Input/token limit or request validation error | Trim context, split input, or pick a larger-context model |
| Authentication/permission | `401` or `403` | Verify credentials and permissions; never auto-retry as transient |
| Provider unavailable | `5xx`, connection resets, or timeouts | Bounded retries, circuit breaker, and fallback if suitable |
| Invalid request | `400` or validation error | Fix request; never retry unchanged |

Status codes are only part of the evidence. Inspect the provider's structured error codes and classify per the API contract. Some services return `429` for several distinct quota types; never assume all of them reset after one second.

### 3.2. Tracking Quota Utilization

When a provider reports limit and remaining values, utilization can be computed as:

\[
\text{Utilization} = \frac{\text{Limit} - \text{Remaining}}{\text{Limit}} \times 100\%
\]

For example, with a limit of 100,000 tokens/minute and 15,000 tokens remaining, utilization in the current window is 85%. Compute this only when limit and remaining share the same unit, scope, and window. If the provider omits remaining values, estimate from application usage and explicitly label it as an estimate.

Never treat a utilization snapshot as a precise forecast. If traffic spikes suddenly, remaining capacity can drop immediately after reading. Dashboards should show the timestamp, quota window, and data source.

## 4. Load Shaping and Handling 429s Safely

When many requests call the same model concurrently, having each request retry independently can trigger a retry storm: the more throttled requests are, the more retries fire, worsening congestion. Combine rate limiters, queues, concurrency caps, and retry policies.

### 4.1. Token Buckets and Multi-Dimensional Limits

Token buckets are a common rate-shaping mechanism. A bucket has a maximum capacity and refills at a fixed rate. Each request acquires one or more tokens before running; if insufficient tokens exist, the request waits or is rejected per policy.

For model APIs, request cost depends on input length and expected output. You can estimate tokens to reserve before calling, then reconcile against actual usage once the response completes. This is strictly an internal shaping mechanism; provider quotas remain the ultimate authority.

Consider enforcing limits across these scopes:

- Across the provider/project to keep total load within shared quotas.
- Per model or deployment, since each model carries its own limits.
- Per operation such as chat, embedding, and rerank.
- Per tenant tier or business group to ensure fairness.
- By request concurrency to cap simultaneously running calls.

Across multiple application instances, an in-memory per-instance limiter cannot enforce cluster-wide load limits. Use a distributed limiter or shared gateway whenever quotas are shared across instances. Also account for limits on the limiter store itself so it does not become a bottleneck.

### 4.2. Backoff and Jitter

When errors are transient and retryable, apply exponential backoff with jitter so requests do not wake up in lockstep. A common full-jitter formula is:

\[
\text{delay}_n = U(0, \min(\text{cap}, \text{base} \times 2^n))
\]

Where `U(0, x)` is a uniform random draw between 0 and `x`, `base` is initial delay, and `cap` is maximum delay. When a response includes `Retry-After`, honor that value per provider docs; you can add slight jitter after the minimum wait to prevent synchronized retry waves.

A retry policy should specify:

- Maximum retry attempts.
- Overall request deadline and per-attempt timeout.
- Backoff cap and jitter.
- Allowlist of retryable errors; never retry unrecoverable validation, auth, or billing errors.
- Cap on concurrent retry requests.
- Recording of retry counts and reasons in metrics/logs.

For tools with side effects such as placing orders or issuing refunds, require idempotency keys or duplicate-execution guards before retrying. Text-generation model calls carry lower side-effect risk, yet still consume quota and money on every attempt.

### 4.3. Queues, Concurrency, and Circuit Breakers

If a rate limiter lets requests wait, bound queue length and maximum wait time. When the queue fills, return a controlled error or route to an approved fallback. Never hold requests indefinitely, as they can miss user deadlines before being served.

Semaphores or bulkheads limit simultaneous calls to a provider/model. Circuit breakers temporarily halt calls when a provider errors repeatedly, keeping the system from hammering a degraded dependency. In the half-open state, allow only a few probe requests to test recovery.

Fallback models can preserve availability, provided you verify quality, context window, pricing, and dedicated quotas of the backup model. Never shift all traffic onto a cheaper or fallback model without re-measuring quality and usage.

## 5. Calculating Cost from Usage and Versioned Price Tables

Costs must be estimated from actual usage and the price table active at the time. For token-billed models, a simple formula is:

\[
\text{Cost} = \frac{T_{in} \times P_{in}}{10^6} + \frac{T_{out} \times P_{out}}{10^6}
\]

Where:

- (T_{in}): input tokens.
- (T_{out}): output tokens.
- (P_{in}), (P_{out}): prices per million tokens in the corresponding currency and pricing version.

Some providers have separate rates for cached input, reasoning tokens, image/audio tokens, batch requests, tools, or model variants. The actual formula must follow the provider's price sheet and billable usage rules. Never assume all tokens share a single unit rate.

Illustrative example: a model has a hypothetical price of 2 USD/million input tokens and 8 USD/million output tokens. One request uses 800 input tokens and 200 output tokens:

\[
\text{Cost} = \frac{800 \times 2}{1,000,000} + \frac{200 \times 8}{1,000,000} = 0.0032\text{ USD}
\]

This figure is an estimate from hypothetical pricing, excluding taxes, surcharges, caching, or other billing items.

### 5.1. Storing Pricing Versions

Never hard-code permanent unit prices in source code. Store price tables with fields:

| Field | Meaning |
|---|---|
| `provider`, `model`, `deployment` | Applicable price scope |
| `input_price_per_million` | Input token price |
| `output_price_per_million` | Output token price |
| `cached_input_price` | Cached token price if applicable |
| `currency` | Currency unit |
| `effective_from`, `effective_to` | Validity window |
| `pricing_version`, `source_checked_at` | Version and verification timestamp |

Every usage record should tag `pricing_version`. When providers revise prices, historical costs can still be recomputed under the price table active at request time. When using internal FX conversions or contract discounts, store list prices separately from net paid prices to prevent confusion.

### 5.2. Distinguishing Estimated Cost from Actual Billing

Applications can usually compute near-real-time estimates from usage. Actual provider billing can lag and include adjustments, discounts, caching, batch rates, tool fees, or rounding rules. Display two separate metrics:

- `estimated_cost`: computed from application usage and `pricing_version`.
- `billed_cost`: sourced from official provider billing reports.

Reconcile periodically by day or billing cycle. Large gaps can stem from missing usage, billed error requests, retries, special token types, wrong model mappings, or outdated pricing versions.

## 6. Detecting Abnormal Cost Spikes

Higher total spend is not necessarily anomalous if requests or users grew proportionally. Track both absolute spend and cost per unit of work.

Metrics to watch:

- Hourly/daily/monthly total spend and budget burn rate.
- Cost/request, cost/successful task, and cost/tenant tier.
- Mean, p95, and distribution of input tokens and output tokens.
- Retry rate, fallback rate, and model calls per business request.
- Cache hit rate if the provider or application uses caching.
- Share of requests producing no useful output while still burning tokens.

### 6.1. Baselines and Anomaly Thresholds

A simple method compares current values against a baseline for the same hour of day or day of week. For example:

\[
\text{Relative change} = \frac{\text{Current} - \text{Baseline}}{\max(\text{Baseline}, \epsilon)} \times 100\%
\]

Where `ε` is a small floor preventing division by zero. Use relative change only when the baseline is large enough; at low baselines, pair with an absolute threshold.

You can start with rules like:

- Cost/hour exceeds 150% of the median for comparable hours over the past 7 days and exceeds a minimum dollar floor.
- Cost/request rises more than 30% above baseline after accounting for traffic and model mix.
- Output token p95 jumps sharply while request count remains nearly flat.
- Retry rate or model calls/business request climbs steadily.
- End-of-period spend forecast exceeds allocated budget.

These thresholds are illustrative. Calibrate using historical data, peak days, campaigns, and business cycles. Never trigger alerts on a percentage alone when sample size is tiny.

### 6.2. Common Root Causes

| Symptom | Possible cause | What to check |
|---|---|---|
| Input tokens/request increase | Long prompts, unbounded chat history, RAG returning too many chunks | Prompt version, message count, `top-k`, context size |
| Output tokens/request increase | Missing `max_output_tokens`, prompt asking for long explanations, changed model behavior | Generation config, finish reason, output length |
| Provider calls/request increase | Retry storms, tool loops, multi-round model calls | Trace spans, retry counts, tool call sequences |
| Cost rises while requests stay flat | More expensive model/deployment, price change, shifted token mix | Model mapping, pricing version, billing reports |
| One tenant consumes most quota | Traffic bursts, batch jobs, buggy automation, or abuse | Usage by tenant tier, route, and timestamp |
| Cost rises alongside error rate | Retrying provider errors, timeouts still billed by provider | Provider request IDs, retries, timeouts, and billing reconciliation |
| Embedding cost rises | Repeated re-indexing, duplicate ingestion, or unbounded batches | Job schedules, document counts, embedding request rates |

Do not conclude abuse from a single spike. Check legitimate traffic, batch schedules, recent releases, and pricing changes before throttling tenants or cutting quotas.

## 7. Quota and Cost Dashboards and Alerts

An effective dashboard should include these panels:

| Panel | Contents | Goal |
|---|---|---|
| Quota utilization | RPM/TPM used, remaining, reset time | See remaining headroom in current windows |
| Provider responses | 2xx, 429, 5xx, timeouts by provider/model | Spot rate limits and dependency failures |
| Token consumption | Input/output tokens per minute and per model | Forecast TPM and spend |
| Concurrency/queues | In-flight count, queue depth, wait duration | Detect congestion before rejections begin |
| Retries/fallbacks | Retry rate, attempts/request, fallback rate | Detect retry storms and model switching |
| Cost | Cost/hour, day-to-date, month-to-date, forecast | Track burn rate and budgets |
| Unit economics | Cost/request, cost/successful task | Measure spending efficiency |
| Tenant distribution | Usage by tier or tenant group | Spot resource imbalances |

Display the provider, model, deployment, environment, and time window under view. For quotas, show units, reset windows, and last-updated timestamps. When a provider lacks an API to read remaining quota, label it "estimated from usage" on the dashboard.

### 7.1. Example PromQL Queries

The queries below assume an exporter emits matching metrics. Actual metric names depend on the Micrometer registry and backend naming rules.

5-minute rate-limited response ratio:

```promql
sum(rate(spring_ai_provider_requests_total{status="rate_limited"}[5m]))
/
clamp_min(sum(rate(spring_ai_provider_requests_total[5m])), 1)
```

Input token rate by model:

```promql
sum by (model) (
  rate(spring_ai_provider_tokens_input_sum[5m])
)
```

Retry rate:

```promql
sum(rate(spring_ai_provider_retries_total[5m]))
/
clamp_min(sum(rate(spring_ai_provider_requests_total[5m])), 1)
```

Metrics from `DistributionSummary` may export as `_sum` and `_count`; confirm exact names via the metrics endpoint or backend before using queries. To display average tokens per request, divide total token rate by the matching request rate over the same window.

### 7.2. Reference Alert Thresholds

| Severity | Example condition | Action |
|---|---|---|
| Warning | Quota utilization above 70% over consecutive windows | Check traffic forecasts and batch jobs |
| High | Quota utilization above 85% or 429s beginning to rise | Throttle rate, cap concurrency, inspect retries |
| Critical | Quota above 95%, sustained 429s, or burn rate exceeding forecast | Prioritize critical traffic, pause non-essential tasks, trigger runbook |
| Cost anomaly | Cost/hour exceeds baseline and absolute floor | Inspect models, tenants, retries, tokens, and releases |
| Budget forecast | Projected spend exceeds budget before period end | Notify owner, shed load, or request budget adjustment |

Do not alert only after receiving 429s. Utilization and burn rate give early warning before outages. Thresholds of 70/85/95% are examples; quotas may reset on rolling windows or be adjusted by providers, so match your window carefully.

## 8. Application-Layer Budget Protection

Provider budgets generally cannot replace business-level cost controls. Applications often require dedicated budgets per tenant, feature, or task type.

A policy might include:

- Requests/minute and tokens/day limits per tenant tier.
- Monthly cost budgets per feature group.
- Cap on model calls within a single business request.
- Limits on conversation history length and RAG chunk counts.
- `max_output_tokens` caps per task type.
- Reserved capacity for high-priority tasks; deferring or rejecting batch tasks near quota limits.

### 8.1. Reserving and Reconciling Tokens

Before calling a model, the application can estimate input tokens and reserve budget for maximum output. After the response completes, reconcile the reservation against actual usage. If the request fails, handle the reservation per provider policy and billing data; never assume all failed requests are free.

Example flow:

```mermaid
sequenceDiagram
    participant API as Application API
    participant L as Budget/Rate Limiter
    participant M as Model Provider
    participant U as Usage Store
    API->>L: Reserve estimated tokens and cost
    alt Budget available
        L-->>API: Permit
        API->>M: Model request
        M-->>API: Response + usage
        API->>U: Record actual usage and pricing version
        API->>L: Reconcile reservation
    else Limit reached
        L-->>API: Reject or enqueue
    end
```

Reservations need a TTL to release capacity if a worker dies or a request times out. Use transactions or idempotent logic so retrying a request does not deduct business-level budget twice. Each provider call attempt must still be recorded individually because it may incur charges.

### 8.2. Fairness Across Tenants

If all tenants share a single limiter, one high-traffic tenant can monopolize capacity. Combine a global limit with per-tier/per-tenant budgets. For high-priority tenants, dedicate minimum capacity or separate queues. When rejecting requests, return an actionable error such as `429` with appropriate application-level retry guidance; never expose another tenant's internal quota details.

## 9. Runbook for Quota or Cost Spike Incidents

When dashboards alert, respond in sequence to contain impact and preserve evidence:

1. **Confirm the signal:** verify timestamp, provider, model, deployment, quota window, and blast radius.
2. **Classify the error:** inspect status, provider error code, reset time, `Retry-After`, and provider request ID.
3. **Assess traffic:** inspect request rate, token rate, concurrency, queue depth, and tenant tier.
4. **Inspect retries:** check attempts per request, backoff, timeouts, and tool/model loops.
5. **Inspect cost drivers:** analyze input/output tokens, model mix, pricing version, batch/embedding jobs, and billing reports.
6. **Shed load selectively:** defer batches, throttle noisy tenants/routes, lower concurrency, or switch to an evaluated fallback model.
7. **Protect quality:** prioritize critical traffic and verify fallback quality; avoid switching models solely for lower price without evaluation.
8. **Monitor recovery:** watch 429s, queues, latency, usage, and cost after changes.
9. **Reconcile:** compare estimated cost against actual billing, documenting variances and causes.
10. **Prevent recurrence:** update quota plans, limiters, alert thresholds, budgets, or release gates if caused by an application change.

If a periodic quota or billing budget is exhausted, relentless retrying will not conjure new capacity. Halt retries, notify owners, and execute an approved mitigation. If the provider supplies a clear reset time, queues may delay requests until after reset, provided business deadlines allow.

## 10. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Counting only requests without tokens | Cannot forecast TPM or cost | Collect input/output usage from response metadata |
| Mixing business requests with provider attempts | Retries distort counts and unit costs | Separate business request and provider call metrics |
| Retrying every `429` immediately | Retry storms and continued rate-limit breaches | Classify errors, honor `Retry-After`, backoff, and caps |
| Running limiters only inside each instance | Combined replica load exceeds shared quotas | Use a shared gateway or distributed limiter |
| Hard-coding model prices | Historical estimates break when prices change | Manage pricing versions and effective dates |
| Treating estimated costs as invoices | Diverges from actual billing | Reconcile against billing exports and label sources |
| Alerting purely on percentages | Noisy on small baselines or small samples | Combine absolute floors, minimum samples, and forecasts |
| Using user/tenant IDs as metric labels | Cardinality explodes | Keep IDs in logs/traces; group metrics by tier |
| Failing over to a cheap model untested | Quality or safety degrades | Evaluate fallbacks upfront and monitor separately |

## 11. Practice Exercise

A customer support service runs two model deployments: a primary model for high-quality answers and a lower-cost fallback model. Traffic doubles within an hour; dashboards report 92% TPM utilization, 4% rate-limited responses, rising retry rates, and cost/hour at 1.8x baseline.

Complete these tasks:

1. Design metrics for business requests, provider attempts, input/output tokens, 429s, retries, concurrency, and queue wait.
2. Identify metadata fields needed to isolate quotas by provider/model/deployment.
3. Propose a retry policy with `Retry-After`, exponential backoff, jitter, deadlines, and max attempts.
4. Design a system-wide limiter paired with per-tenant tiers for fairness.
5. Calculate estimated cost/request using versioned price tables and describe billing reconciliation.
6. Propose a cost-anomaly detection rule with a baseline, absolute floor, and minimum sample size.
7. Write a runbook choosing among load shedding, queueing, fallback, and pausing batch jobs.
8. Define criteria to confirm recovery without degrading answer quality.

**Self-verification criteria:** operators can tell which quota is nearing exhaustion, which model/deployment drives load, whether retries amplify the issue, whether spend rose from traffic or unit cost, which tenant needs throttling, and when normal traffic can safely resume.

## 12. Production Checklist

- [ ] Quotas are categorized by RPM, TPM, concurrency, daily limits, and budgets.
- [ ] Metrics separate business requests from provider attempts.
- [ ] Input/output token usage is collected whenever provided by the vendor.
- [ ] Provider statuses, error codes, `Retry-After`, and reset metadata are selectively recorded.
- [ ] Metric labels stay low-cardinality; request/user IDs live in logs or traces.
- [ ] Retries enforce backoff, jitter, max attempts, and deadlines.
- [ ] Queues, concurrency limiters, and circuit breakers have explicit limits.
- [ ] Limiters match instance count and shared quota scopes.
- [ ] Cost estimation uses pricing versions, currencies, and effective dates.
- [ ] Estimated costs reconcile against actual billing.
- [ ] Dashboards show utilization, 429s, retries, tokens, queues, and cost forecasts.
- [ ] Alerts combine thresholds, baselines, minimum samples, and impact severity.
- [ ] Per-tenant/per-feature budgets and traffic priority policies exist.
- [ ] Fallback models are quality-evaluated and cost-bounded.
- [ ] Runbooks define owners, load-shedding steps, and recovery criteria.

Effective quota and cost monitoring requires watching request rates, token usage, retries, concurrency, model prices, and per-tenant behavior simultaneously. When signals are linked via version metadata and request traces, operations teams can spot limits early, isolate cost drivers, and throttle load while preserving Spring AI service quality.
