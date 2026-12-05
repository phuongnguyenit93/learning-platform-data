# Visualizing Cost by Feature or Model

## 1. Why You Need to View Cost by Both Feature and Model

An AI application may use the same model for many purposes: chat responses, RAG, document summarization, request classification, and running agents. If a dashboard only displays total spend by provider, the product team does not know which feature is consuming the budget. If it only groups by feature, the engineering team struggles to see which model caused costs to rise after a routing change.

Imagine a single day:

| Feature | Primary Model | Tasks | Illustrative Cost |
|---|---|---:|---:|
| Support chat | Model A | 20,000 | $18.00 |
| RAG Q&A | Model A | 8,000 | $22.00 |
| Document summary | Model B | 3,000 | $9.00 |
| Request-handling agent | Model A + Model B | 1,000 | $16.00 |

The total cost is $65.00. Yet the total alone does not reveal that RAG costs more than chat despite having fewer tasks, or that the agent uses two models in a single workflow.

A cost dashboard needs to support at least two perspectives:

- **By feature:** cost of chat, RAG, summarization, agent, classification, or other business functions.
- **By model:** cost by provider, actual model, token type, and modality.

Combining both dimensions lets you answer: "How much did RAG cost this week?", "Which features use Model B?", "Did agent cost rise because of the model or because of extra call rounds?", "Which feature has the highest cost per successful task?".

This lesson belongs to the **Dashboards and Alerting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module covers evaluating Spring AI applications with datasets, relevance and fact-checking criteria, and RAG/tool calling testing; as well as monitoring metrics, traces, cost, and latency to diagnose regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Normalize token usage and pricing catalogs per provider/model.
- Calculate cost for each model operation and aggregate by feature.
- Propagate feature context into model calls, including across tool loops and async execution.
- Separate model cost from tool, vector database, and infrastructure cost.
- Design a cost ledger with versioned pricing tables and deduplication.
- Export bounded-cardinality metrics and build a two-dimensional feature/model dashboard.
- Track budgets, cost per task, and cost per successful task.

## 2. Distinguishing Usage, Rate, and Cost

These three concepts must be stored separately:

| Concept | Meaning | Example |
|---|---|---|
| Usage | Actual resources consumed | 2,000 input tokens, 300 output tokens |
| Rate/price | Unit price applied per usage unit | USD per one million tokens |
| Cost | Usage multiplied by rate, plus per-request or per-modality fees | 0.0042 USD |

Having usage for a model call does not guarantee accurate cost unless you also know:

- The actual billable model.
- The provider and region.
- The pricing table in effect at the time of the request.
- How input/output/cached tokens are priced.
- Service tier, batch mode, or discounts.
- Additional charges per request, image, audio unit, or other modality.

Do not hardcode price numbers into prompts or dashboards. Maintain a rate card with versions, effective dates, and verified references.

## 3. Data Sources for Cost Calculation

A cost pipeline typically pulls data from four places:

| Source | Data | Role |
|---|---|---|
| Spring AI / provider usage | Provider, model, input/output tokens, operation | Actual model usage |
| Pricing catalog | Unit price, currency, effective date, billing unit | Applicable rate |
| Application context | Feature, task type, workflow, release | Cost attribution |
| Cost ledger / billing export | Operation ID, usage, price version, calculated amount | Reconciliation and audit |

Spring AI exposes token usage metrics based on provider-reported information. In Prometheus, the stable metric is `gen_ai_client_token_usage_total`, and the `gen_ai_token_type` tag carries `input`, `output`, and `total`. This metric is useful for usage aggregation; to calculate exact per-operation cost, the application should capture usage metadata tied to each operation and store a traceable cost event.

Documentation: [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/).

## 4. Normalizing Token Usage Before Calculating Cost

Providers may return usage metadata with different field names and semantics. Normalize them into non-overlapping billable categories.

Example normalized usage:

| Category | Meaning |
|---|---|
| uncached input tokens | Input tokens billed at the standard input rate |
| cached input tokens | Input tokens reported separately by the provider that may have a different rate |
| output tokens | Output tokens billed under provider/model rules |
| reasoning tokens | May be included in output tokens or reported separately depending on provider |
| image/audio/video units | Modality billing units, e.g., images, audio seconds, or frames |

Key rule: do not blindly add provider-reported fields if one is a subset of a total field.

For example, if a provider reports input tokens that already include cached input tokens, split them:

\[
UncachedInput = TotalInput - CachedInput
\]

Then price uncached input and cached input separately. If the provider already reports uncached input independently, do not subtract cached tokens again.

Reasoning tokens must also follow the pricing contract. Some providers count reasoning tokens inside output tokens; others report them separately. Each provider adapter must map data into disjoint billable categories before passing it to the calculator.

Do not use a local tokenizer estimate instead of provider usage when the provider reports billed tokens. Tokenizers can be helpful for pre-request estimates, but must be marked as estimated.

## 5. Token Cost Formula

For a pricing table per million tokens:

\[
Cost_{tokens} =
\frac{InputTokens \times InputRate}{1,000,000}
+
\frac{OutputTokens \times OutputRate}{1,000,000}
\]

With cached input:

\[
Cost_{tokens} =
\frac{UncachedInput \times InputRate}{1,000,000}
+
\frac{CachedInput \times CachedInputRate}{1,000,000}
+
\frac{Output \times OutputRate}{1,000,000}
\]

Illustrative example, not current pricing from any provider:

| Usage Type | Token Count | Price / 1M Tokens | Amount |
|---|---:|---:|---:|
| Uncached input | 12,000 | $2.00 | $0.024 |
| Cached input | 8,000 | $0.20 | $0.0016 |
| Output | 2,000 | $8.00 | $0.016 |
| **Total** | **22,000** | | **$0.0416** |

The total token cost of the operation is $0.0416.

If the provider charges additional fees per request, image, audio duration, batch processing, or service tier, add those as separate line items. Do not force every modality into tokens when the pricing contract is not token-based.

## 6. Fields Required in a Pricing Catalog

A practical pricing catalog should contain these fields:

| Field | Purpose |
|---|---|
| provider | Provider name |
| model_id | Exact billable model ID |
| region | Applicable region if pricing varies |
| service_tier | Standard, batch, or corresponding tier |
| input_rate | Uncached input price per unit |
| cached_input_rate | Cached input price if applicable |
| output_rate | Output price |
| image_rate | Price per image or image unit if applicable |
| audio_rate | Price per audio token/second/minute if applicable |
| embedding_rate | Embedding price per token or request |
| currency | USD, EUR, or contract currency |
| unit | Per 1M tokens, per image, per second, per request |
| effective_from | Start timestamp of validity |
| effective_until | End timestamp of validity |
| pricing_version | Pricing table version |
| source | Verified URL, contract, or pricing source |

Prices change over time. When recalculating a historical operation, you must use the pricing table effective at the time the operation occurred, unless your goal is to simulate new pricing.

Do not rely on a model alias as a stable pricing identifier if the alias can switch targets. Store both the requested model and the actual response model if the provider reports it.

## 7. Example Versioned Pricing Catalog Structure

A catalog can be stored in YAML format:

~~~yaml
pricing:
  - provider: provider-a
    modelId: model-a-2026-01
    region: global
    currency: USD
    unit: per_1m_tokens
    inputRate: 2.00
    cachedInputRate: 0.20
    outputRate: 8.00
    effectiveFrom: "2026-01-01T00:00:00Z"
    effectiveUntil: null
    version: price-2026-01
    source: "https://provider.example/pricing"
~~~

The values in this example are fictional to illustrate the structure. The example URL is not an actual pricing source. In production, store the official URL or contract approved by the responsible team.

If there are multiple regions, service tiers, or request types, create distinct rate cards per provider/model/region/tier/unit combination. Avoid a single price row applied across all scenarios.

## 8. Calculating Cost with BigDecimal in Java

Monetary amounts should be calculated using `BigDecimal` instead of `double` to avoid binary floating-point rounding drift when summing many small operations.

Minimal domain model example:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public record NormalizedTokenUsage(
    long uncachedInputTokens,
    long cachedInputTokens,
    long outputTokens
) {
    public NormalizedTokenUsage {
        if (uncachedInputTokens < 0
                || cachedInputTokens < 0
                || outputTokens < 0) {
            throw new IllegalArgumentException("Token usage must be non-negative");
        }
    }
}

public record TokenRate(
    BigDecimal inputUsdPerMillion,
    BigDecimal cachedInputUsdPerMillion,
    BigDecimal outputUsdPerMillion,
    String pricingVersion
) {}

public final class TokenCostCalculator {

    private static final BigDecimal ONE_MILLION =
        new BigDecimal("1000000");

    private static final int INTERNAL_SCALE = 12;

    public BigDecimal calculate(
            NormalizedTokenUsage usage,
            TokenRate rate) {

        BigDecimal inputCost = charge(
            usage.uncachedInputTokens(),
            rate.inputUsdPerMillion()
        );

        BigDecimal cachedCost = charge(
            usage.cachedInputTokens(),
            rate.cachedInputUsdPerMillion()
        );

        BigDecimal outputCost = charge(
            usage.outputTokens(),
            rate.outputUsdPerMillion()
        );

        return inputCost
            .add(cachedCost)
            .add(outputCost)
            .setScale(8, RoundingMode.HALF_UP);
    }

    private BigDecimal charge(long tokens, BigDecimal pricePerMillion) {
        return BigDecimal.valueOf(tokens)
            .multiply(pricePerMillion)
            .divide(ONE_MILLION, INTERNAL_SCALE, RoundingMode.HALF_UP);
    }
}
~~~

The calculator above only computes token charges in USD. A production implementation must check nulls, currency, rate effective dates, model/provider matching, and modality fees. Round only at the final step of each line item or invoice according to the chosen accounting rule; never round individual tokens.

## 9. Which Feature Should a Model Operation Be Attributed To?

Cost can only be attributed by feature if the application knows which purpose the model operation serves.

Example feature catalog:

| Feature Key | Meaning |
|---|---|
| chat_support | Support chat responses |
| rag_answer | Answers grounded in retrieved documents |
| document_summary | Document summarization |
| ticket_classification | Ticket classification |
| agent_workflow | Agent and tool orchestration |
| evaluation_judge | Running evaluators/judges |
| embedding_ingestion | Generating embeddings for data |

The feature key must be assigned at the application boundary where the use case is known. Do not guess the feature by inspecting prompt or completion text.

A service may invoke multiple model operations. Those operations should inherit the parent task's feature while optionally adding an operation role such as `planner`, `answer`, `reranker`, or `judge` for deeper breakdown.

## 10. Propagating Feature Context Across Advisors and Model Calls

Example where a service knows the request belongs to the RAG feature:

~~~java
public Answer answerQuestion(String question) {
    try (var scope = FeatureContext.open("rag_answer")) {
        return ragService.answer(question);
    }
}
~~~

`FeatureContext` is an application-defined abstraction. It must work reliably across thread pools, asynchronous callbacks, and Reactor context if the pipeline uses reactive execution.

When `ChatClient` calls `ChatModel`, cost instrumentation reads the feature context and attaches it to the cost event. If a model call occurs inside a tool loop or recursive advisor, the context must still propagate along the logical task.

Do not rely solely on `ThreadLocal` if execution can hop threads. Use context propagation suited to your application architecture and test async/streaming paths.

If a model operation lacks a feature context, record the feature as `unknown`/`unattributed` and emit a metric to detect it. Do not silently assign contextless operations to a default feature, as that hides instrumentation bugs.

## 11. Separating Feature, Operation Role, and Model

These three dimensions answer three distinct questions:

| Dimension | Question | Example |
|---|---|---|
| Feature | Which business feature consumed resources? | `rag_answer` |
| Operation role | Which step in the feature is the model performing? | `query_rewrite`, `answer`, `judge` |
| Model | Which model/provider was used? | `provider-a` / `model-a` |

Example of a single RAG request:

~~~text
feature = rag_answer
  operation role = query_rewrite
    model = model-small
  operation role = answer
    model = model-large
  operation role = rerank
    model = embedding-or-reranker-model
~~~

Dashboarding by feature shows total RAG cost. Dashboarding by operation role reveals which pipeline stage costs the most. Dashboarding by model shows which model consumes the budget.

Keep the three dimensions separate. Do not embed model names into feature keys or operation roles into provider labels.

## 12. Handling Tool Loops and Multiple Model Calls in One Task

An agent task may call the model multiple times:

~~~text
One feature: agent_workflow
  Model operation #1: planner
  Tool execution: search_customer
  Model operation #2: tool_result_interpretation
  Tool execution: lookup_policy
  Model operation #3: final_answer
~~~

Each model operation produces a cost line item. Total feature cost is the sum of the line items belonging to that task.

\[
FeatureCost(task) = \sum_{i=1}^{N} ModelOperationCost_i
\]

If a model falls back from A to B, record the actual model that processed the operation. If a task calls both a generator and a judge model, attribute judge cost either to the `evaluation` feature or to the `judge` operation role according to your product accounting policy.

Do not count a single model operation multiple times just because multiple spans or advisors observed it. Cost events must attach to the `ChatModel` operation boundary with a unique operation ID.

## 13. Allocating Cost When One Operation Serves Multiple Features

The most common case is one operation serving one feature. If an operation is shared across features, define an explicit allocation rule.

There are three approaches:

1. **Single owner:** assign 100% of the cost to the feature that initiated the operation.
2. **Weighted allocation:** split according to weights derived from measurable workload or verifiable business rules.
3. **Shared platform bucket:** place the cost into a shared pool and allocate periodically afterward.

For example, a batch summarization job processes documents for three features. If the batch contains 60%, 30%, and 10% tokens belonging to each feature, you can allocate cost by those proportions provided per-item token usage is reliably measured.

Never record the full cost against all three features and sum them up. That multiplies total spend. Total allocated cost must equal the original cost, differing only by defined rounding rules.

## 14. Model Cost vs. Total Feature Cost

A feature can incur multiple cost categories:

| Cost Category | Examples |
|---|---|
| Model inference | Input/output tokens, image/audio usage |
| Embedding | Tokens or requests generating embeddings |
| Vector database | Queries, storage, indexing |
| Tool/service | External APIs, search, CRM, geocoding |
| Compute | CPU/GPU, memory, worker runtime |
| Storage/network | Object storage, data transfer |
| Human review | Reviewer labor or moderation workflows |

To keep dashboards clear, show model cost and total feature cost separately.

\[
FeatureTotalCost =
ModelCost + ToolCost + RetrievalCost + AllocatedInfrastructureCost
\]

Only sum components that have valid measurement and allocation rules. If compute/storage figures are unavailable, explicitly label the dashboard as showing model spend rather than total cost.

## 15. Writing a Cost Ledger for Every Model Operation

Aggregated metrics work well for dashboards, but are insufficient for auditing or recalculating under updated pricing. Maintain a cost ledger or event store that writes one record per completed model operation.

Example:

~~~json
{
  "operationId": "model-op-0192",
  "taskId": "task-771",
  "feature": "rag_answer",
  "operationRole": "answer",
  "provider": "provider-a",
  "requestedModel": "model-alias",
  "responseModel": "model-a-2026-01",
  "usage": {
    "uncachedInputTokens": 12000,
    "cachedInputTokens": 8000,
    "outputTokens": 2000
  },
  "pricingVersion": "price-2026-01",
  "currency": "USD",
  "modelCost": "0.04160000",
  "usageSource": "provider",
  "costStatus": "calculated"
}
~~~

This is a recommended application schema, not a default Spring AI payload.

A cost ledger enables you to:

- Trace any charge back to a specific model operation.
- Recalculate historical costs against a new rate card without mutating raw usage data.
- Analyze spend by feature, model, provider, release, and operation role.
- Reconcile against provider invoices.
- Detect duplicate operations or missing usage.

Do not store prompts, completions, or user data in the cost ledger unless there is a clear requirement. Identifier fields must follow system retention and access-control policies.

## 16. Idempotency and Preventing Duplicate Charges

A model operation can be retried at the transport layer, provider SDK, or application layer. Each genuinely billed attempt must be distinguished by its usage event and provider response.

Guidelines:

- Generate a stable operation ID for each model operation.
- If a provider retry creates a new billable request, record a separate attempt ID.
- Use a unique key to prevent consumers from processing the same cost event twice.
- Do not emit cost events for individual streaming chunks.
- If a stream only returns usage in the final chunk, emit one event upon receiving the final usage.
- If a stream is cancelled and the provider returns no usage, mark usage as `incomplete`/`estimated` instead of zero.
- Retain necessary raw usage metadata for auditing, stripped of sensitive content.

Do not collapse billable retries into one operation if the provider charges per attempt. Conversely, do not record the same usage report twice simply because a callback was replayed.

## 17. Reconciling Against Provider Invoices

Usage in application telemetry provides an estimate. The provider invoice is the authoritative source of amounts owed.

A reconciliation workflow:

1. Aggregate the cost ledger by provider, model, and billing date.
2. Pull the official provider usage/billing export.
3. Normalize timezones, currencies, model IDs, regions, and billing units.
4. Compare input/output/cached usage where provided.
5. Analyze discrepancies caused by pricing tiers, discounts, retries, rounding, taxes, or unrecorded usage.
6. Update rate card versions and record adjustments with an audit trail.
7. Never edit or delete original usage events; emit separate adjustment events.

Example:

| Provider | Ledger Estimate | Invoice | Difference |
|---|---:|---:|---:|
| Provider A | $420.00 | $428.50 | +$8.50 |
| Provider B | $180.00 | $176.00 | -$4.00 |

Numbers are illustrative. Discrepancies do not necessarily mean a calculator bug; they may stem from discounts, cached token billing, batch pricing, or unmodeled fees.

## 18. Designing Cost Metrics for Dashboards

Do not reuse a single generic metric across different units. A metric schema might include:

~~~text
app_ai_model_cost_usd_total{feature,provider,model_family,usage_type}
app_ai_model_tokens_total{feature,provider,model_family,token_type}
app_ai_feature_tasks_total{feature,outcome}
app_ai_unpriced_model_operations_total{provider,model_family}
app_ai_cost_adjustments_usd_total{provider,adjustment_type}
~~~

Meaning:

- `app_ai_model_cost_usd_total`: counter accumulating calculated USD cost for model operations.
- `app_ai_model_tokens_total`: usage counter broken down by token category.
- `app_ai_feature_tasks_total`: task counter broken down by outcome.
- `app_ai_unpriced_model_operations_total`: operations that failed to match a rate card.
- `app_ai_cost_adjustments_usd_total`: adjustments recorded during invoice reconciliation.

`feature`, `provider`, `model_family`, `usage_type`, and `outcome` must come from bounded catalogs. Never use task ID, operation ID, conversation ID, trace ID, or user ID as labels.

Pricing version can live in the ledger. Only expose it as a metric label if the version set is bounded and you need direct dashboard comparisons; otherwise use deployment annotations or the cost ledger.

For `app_ai_model_tokens_total`, use disjoint token categories such as `input_uncached`, `input_cached`, and `output`. If you also export `total`, dashboards must exclude `total` when summing to prevent double counting.

## 19. Exporting Cost Counters with Micrometer

Simple example once the cost calculator returns an amount in USD:

~~~java
import java.math.BigDecimal;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class ModelCostMetrics {

    private final MeterRegistry registry;

    public ModelCostMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            String feature,
            String provider,
            String modelFamily,
            String usageType,
            BigDecimal amountUsd) {

        if (amountUsd.signum() < 0) {
            throw new IllegalArgumentException("Cost must not be negative");
        }
        if (amountUsd.signum() == 0) {
            return;
        }

        Counter.builder("app.ai.model.cost.usd")
            .tag("feature", feature)
            .tag("provider", provider)
            .tag("model_family", modelFamily)
            .tag("usage_type", usageType)
            .register(registry)
            .increment(amountUsd.doubleValue());
    }
}
~~~

Micrometer `Counter` accepts a positive increment value. In Prometheus, the metric is typically exported with a `_total` suffix. Confirm the exact final name in `/actuator/prometheus`.

This is an instrumentation example for dashboards. The cost ledger should still remain the store for line items with operation IDs and pricing versions to handle idempotency, auditing, and reconciliation. Never use an in-memory `Counter` as the sole accounting ledger, because processes can restart and metrics can be lost between scrapes.

Micrometer counters use floating-point numbers for increments. Dashboard totals may exhibit slight representation drift, especially across many tiny amounts. Use `BigDecimal` and the cost ledger as the accounting source of truth; use metric counters for trend monitoring and alerting.

## 20. Cost Dashboard by Feature

A feature dashboard should show which features consume budget and whether spend produces results.

Recommended panels:

| Panel | Grouping | Question |
|---|---|---|
| Daily cost by feature | `feature` | Which feature costs the most today? |
| Cost share | `feature / total` | What is each feature's share of spend? |
| Cost per task | `feature` | How much does one average task cost? |
| Cost per successful task | `feature` | What does it cost to complete one task meeting criteria? |
| Token usage by feature | `feature`, `token_type` | Which feature uses heavy input/output tokens? |
| Model operations per task | `feature` | Are model rounds increasing? |
| Budget vs actual | `feature` | Which feature is close to exceeding budget? |
| Quality vs cost | `feature`, `criterion` | Is higher spend improving quality? |

Example cost per successful task:

\[
CostPerSuccessfulTask(feature) =
\frac{TotalModelCost(feature)}
{SuccessfulTasks(feature)}
\]

The denominator must be tasks completed under the business contract, not model calls. For RAG, success might mean an answer passing the quality gate; for classification, success might be based on expected labels or human-reviewed outcomes.

## 21. Cost Dashboard by Model

A model dashboard helps engineering optimize routing and model selection.

| Panel | Grouping | Question |
|---|---|---|
| Daily cost by model | `provider`, `model_family` | Which model costs the most? |
| Input vs output cost | `model`, `usage_type` | Does cost come from prompts or generation? |
| Cached input savings | `model` | How much money did caching save? |
| Cost per model operation | `model` | What is the average cost per call? |
| Tokens per operation | `model`, `token_type` | Which model uses long contexts? |
| Model mix | `feature`, `model_family` | Which models is each feature using? |
| Fallback cost | `requested`/`actual` model | Are fallbacks driving costs up? |
| Quality by model | `model`, `criterion` | Which model achieves the best quality on the same dataset? |

If a model alias can change targets, retain the actual response model in the ledger. Aggregate dashboards can use `model_family` to keep cardinality stable, while audits require the exact model ID.

## 22. PromQL: Cost by Feature

Assume the counter metric is exported as:

~~~text
app_ai_model_cost_usd_total{feature,provider,model_family,usage_type}
~~~

Cost by feature over 24 hours:

~~~promql
sum by (feature) (
  increase(app_ai_model_cost_usd_total[24h])
)
~~~

Cost by feature and model:

~~~promql
sum by (feature, model_family) (
  increase(app_ai_model_cost_usd_total[24h])
)
~~~

Cost by model/provider:

~~~promql
sum by (provider, model_family) (
  increase(app_ai_model_cost_usd_total[24h])
)
~~~

These queries use `increase()` on counters to compute accumulation over the window. In multi-instance deployments, Prometheus handles counter resets per series before aggregating.

## 23. PromQL: Cost Rate and Cost Share

Cost rate by feature, converted to USD/hour:

~~~promql
sum by (feature) (
  rate(app_ai_model_cost_usd_total[5m])
) * 3600
~~~

Cost share by feature over 24 hours:

~~~promql
100 *
sum by (feature) (
  increase(app_ai_model_cost_usd_total[24h])
)
/
scalar(
  sum(increase(app_ai_model_cost_usd_total[24h]))
)
~~~

If total cost is zero or samples are missing, panels may show no data. Dashboards should handle that gracefully rather than displaying a bogus percentage.

Cost rate is helpful for short-term trend spotting. Cost share is helpful for understanding spend composition. Do not extrapolate a 5-minute cost rate into a full-month invoice forecast when traffic varies sharply.

## 24. PromQL: Cost per Successful Task

Task metric:

~~~text
app_ai_feature_tasks_total{feature,outcome}
~~~

Cost per successful task over 24 hours:

~~~promql
sum by (feature) (
  increase(app_ai_model_cost_usd_total[24h])
)
/
sum by (feature) (
  increase(app_ai_feature_tasks_total{outcome="success"}[24h])
)
~~~

This query assumes the cost counter and task counter use the same `feature` key, time window, and traffic scope.

If the denominator is zero, the result is undefined. Display "no data" or "N/A" rather than zero USD/task.

You can also compute cost per 1,000 tasks:

~~~promql
1000 *
sum by (feature) (
  increase(app_ai_model_cost_usd_total[24h])
)
/
sum by (feature) (
  increase(app_ai_feature_tasks_total[24h])
)
~~~

This includes both successful and unsuccessful tasks if the denominator does not filter on `outcome`. Name the panel accurately for the denominator used.

## 25. PromQL: Input and Output Cost

If the metric uses `usage_type` values `input_uncached`, `input_cached`, and `output`:

~~~promql
sum by (feature, usage_type) (
  increase(app_ai_model_cost_usd_total[24h])
)
~~~

This query reveals prompt/context spend versus generation spend. If input cost rises, inspect system prompts, conversation history, RAG context size, and tool definitions. If output cost rises, inspect response length, stop conditions, and model call counts.

Do not derive input cost by adding raw token counters if standard input and cached input have different rates. Calculate cost in the calculator and emit cost counters per usage type.

## 26. Setting Budgets and Budget-Overrun Alerts

Budgets can be managed per feature, per model, or system-wide.

Example budget gauges:

~~~text
app_ai_feature_daily_budget_usd{feature}
app_ai_global_daily_budget_usd
~~~

Alert query when a feature exceeds its daily budget:

~~~promql
sum by (feature) (
  increase(app_ai_model_cost_usd_total[24h])
)
>
on (feature)
app_ai_feature_daily_budget_usd
~~~

This example compares against a budget gauge exported by the application or configuration pipeline. Ensure the budget gauge has only one series per feature in the query scope.

An early warning can project end-of-day cost if the current burn rate continues:

~~~promql
sum by (feature) (
  rate(app_ai_model_cost_usd_total[1h])
) * 86400
>
on (feature)
app_ai_feature_daily_budget_usd
~~~

A linear forecast assumes the current cost rate remains constant all day. For cyclical hourly traffic, compare against same-hour historical baselines or use a better budget burn model.

Alerts should distinguish:

- Warning when projected spend risks exceeding budget.
- Page/incident when spend spikes abnormally due to operational bugs or threatens hard limits.
- Release gate when a candidate prompt/model pushes cost per successful task above threshold.

## 27. Tracking Pricing Coverage and Unknown Cost

Never treat operations missing a rate card as zero cost.

Suggested metrics:

~~~text
app_ai_unpriced_model_operations_total{provider,model_family}
app_ai_usage_missing_total{provider,model_family}
app_ai_cost_calculation_errors_total{reason}
~~~

Dashboards should display:

- Proportion of model operations with usage metadata.
- Proportion of operations matching a rate card.
- Count of unpriced operations.
- Count of operations using estimated usage rather than actual provider usage.
- Timestamp when the pricing catalog was last updated.

If unknown cost increases, check for new model IDs, changed aliases, new providers, uncovered regions/service tiers, or expired pricing catalogs.

Calculated total cost only covers operations with a rate card. If unpriced operations exist, display an `incomplete` status and the corresponding count; do not report that sum as total spend.

## 28. Testing the Cost Calculator and Attribution

A test suite should verify:

| Scenario | Expected Outcome |
|---|---|
| Simple input/output | Cost matches rate card |
| Cached input | Uses cached rate, not billed twice |
| Provider reports total input including cache | Adapter splits uncached/cached accurately |
| Model alias resolves to new response model | Selects rate for actual billable model |
| Rate card changes by date | Historical operation uses the right effective rate |
| Non-USD currency | Converts via versioned FX rate or keeps separate currency |
| Model lacks a rate | Marked unpriced, not treated as zero |
| Billable retry | Records each billed attempt under its own ID |
| Consumer receives duplicate event | Idempotency blocks duplicate cost event |
| Stream lacks final usage | Marked incomplete/estimated |
| One operation serves multiple features | Allocated by rule, total unchanged |
| Feature context lost on async path | Recorded as `unknown` and increments diagnostic counter |

Example calculator test:

~~~java
@Test
void calculatesCachedAndUncachedInputSeparately() {
    var usage = new NormalizedTokenUsage(
        12_000,
        8_000,
        2_000
    );

    var rate = new TokenRate(
        new BigDecimal("2.00"),
        new BigDecimal("0.20"),
        new BigDecimal("8.00"),
        "price-2026-01"
    );

    var actual = new TokenCostCalculator().calculate(usage, rate);

    assertThat(actual).isEqualByComparingTo("0.04160000");
}
~~~

A real test suite should add effective-date resolution, currency handling, rounding policies, and provider-specific usage normalization.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Viewing only total spend by provider | Cannot see which feature drives cost | Attach feature context |
| Grouping only by feature | Cannot tell which model caused spend to rise | Cross-tab feature/model dashboard |
| Using token counts as cost | Ignores rate differences across models | Apply pricing catalog |
| Applying current prices to historical usage | Inaccurate historical reporting | Use effective dates and pricing versions |
| Treating unknown model cost as zero | Under-reports spend | Track unpriced operations |
| Summing input, cached input, and total input | Double counting | Normalize into disjoint billable categories |
| Using `double` for money | Cumulative floating-point errors | Use `BigDecimal` and rounding policy |
| Recording cost per stream chunk | Multiplies cost | Emit one event from final usage |
| Missing operation IDs | Consumer retries duplicate cost | Idempotent ledger |
| Using user/task ID as a metric label | High cardinality | Store details in ledger/traces |
| Attributing one operation's full cost to multiple features | Inflates total cost | Single owner or weighted allocation |
| Measuring only model spend and calling it total cost | Ignores tools/infra/storage | Separate model cost from total feature cost |
| Skipping invoice reconciliation | Misses billing discrepancies | Periodic reconciliation |
| Ignoring quality alongside cost | Saves money while degrading quality | Track cost per successful task and evaluation |

## 30. Self-Check Exercises

### Exercise 1 — Calculating Token Cost

A model operation uses 10,000 uncached input tokens, 5,000 cached input tokens, and 1,000 output tokens. Rates are $1.00, $0.10, and $4.00 per million tokens, respectively. What is the cost?

**Answer:** Standard input is $0.01; cached input is $0.0005; output is $0.004. Total is $0.0145.

### Exercise 2 — Cost by Feature

RAG has 2,000 tasks costing $12; chat has 10,000 tasks costing $20. Which feature has the higher cost per task?

**Answer:** RAG is $0.006/task; chat is $0.002/task. RAG has three times the cost per task.

### Exercise 3 — Model Fallback

The agent feature uses Model A for the planner and Model B for the final answer. Which model should the model dashboard record?

**Answer:** Record each model operation under the actual model that executed it. Total feature cost is the sum of both operations' costs.

### Exercise 4 — Unknown Pricing

A new model runs 1,000 operations before a rate card is added. Should you record cost as zero?

**Answer:** No. Mark them unpriced, track the operation count, and add the rate card. Total cost is currently incomplete.

### Exercise 5 — Cached Tokens

The provider reports 20,000 total input tokens, of which 8,000 are cached tokens. How many uncached input tokens should the calculator price?

**Answer:** 12,000 tokens if the provider confirms cached tokens are a subset of total input. Do not subtract again if the adapter already receives uncached input separately.

### Exercise 6 — Reprocessed Event

A cost event is redelivered twice by a message broker. How do you prevent double counting cost?

**Answer:** Use a unique operation/event ID and an idempotent upsert or unique constraint in the ledger before emitting aggregate metrics.

### Exercise 7 — Cost Increases After a Release

Cost/feature rises 40%, while task volume also rises 40%. Can you conclude cost efficiency worsened?

**Answer:** Not yet. Compare cost per task or cost per successful task. If both ratios remain stable, total spend may have risen simply from higher workload.

### Exercise 8 — Cost Drops but Factuality Drops

A new prompt reduces cost/task by 20%, yet factuality pass rate falls from 96% to 88%. Should you promote it?

**Answer:** Do not decide on cost alone. Apply quality gates aligned with business risk, review failed cases, and compare the trade-off on the same dataset.

## 31. Pre-Launch Checklist for Cost Dashboards

- [ ] Every model operation captures actual provider and model?
- [ ] Usage is normalized into non-overlapping billable categories?
- [ ] Feature context is assigned at the application boundary?
- [ ] Feature context propagates across async, streaming, and tool loops?
- [ ] Operation roles exist to break down pipeline steps?
- [ ] Pricing catalog includes version, effective date, currency, and source?
- [ ] Rates exist for input, cached input, output, and relevant modalities?
- [ ] Unknown pricing is flagged separately?
- [ ] Cost calculator uses `BigDecimal` and an explicit rounding policy?
- [ ] Cost ledger enforces operation IDs and idempotency?
- [ ] Stream usage is recorded only once?
- [ ] Reconciliation against provider invoices is in place?
- [ ] Metric labels have bounded cardinality?
- [ ] Dashboards exist by both feature and model?
- [ ] Cost per task and cost per successful task are tracked?
- [ ] Budgets, forecasts, and pricing coverage alerts are configured?
- [ ] Model spend is separated from total feature cost?
- [ ] Cost is evaluated alongside relevance, factuality, and business success?

## 32. References

1. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient and ChatModel observations, token usage metrics, and tags.
2. [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): ChatResponse metadata and provider-specific usage information.
3. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer counters, gauges, timers, tags, and Actuator endpoints.
4. [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counting events and increment amounts.
5. [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric names, labels, counters, and cardinality.
6. [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, range vectors, `rate`, and `increase`.
7. [OpenTelemetry — Semantic Conventions for Generative AI](https://opentelemetry.io/docs/specs/semconv/gen-ai/): model identity, provider attributes, and token usage conventions.

*Prices and figures in this lesson are illustrative examples only. Production pricing catalogs must come from official provider sources or contracts, store effective timestamps, and be reconciled against invoices. Metric and tag names must be verified against the actual registry; the cost ledger is the audit source of truth, while Prometheus/Grafana serve aggregation and alerting.*
