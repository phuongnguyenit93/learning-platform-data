# Tracking Latency, Errors, Tokens, and Cost by Model

A multi-model AI application can look slower after a deploy even when each task category is handled faster. Costs can also rise due to request volume, longer context, cache shifts, or agent retries—not solely from one model's price. Accurate investigation requires picking the same scope and knowing exactly what each metric counts.

This lesson belongs to the **AI Application Observability** chapter and explains how to use Datadog Agent Observability to monitor latency, errors, tokens, and estimated cost by model/provider. It focuses on cohorts, metric types, units, aggregations, and pivoting from dashboards to traces, logs, and APM when explanations are needed. Models A/B, applications, thresholds, and figures in this lesson are self-constructed examples, not benchmarks or market pricing. No model calls, real account queries, or monitor edits are executed here.

## 1. One User Request Can Generate Multiple Model Calls

```mermaid
flowchart LR
    U[User request] --> W[Workflow or agent]
    W --> L1[LLM call: choose action]
    L1 --> R[Retrieval or tool]
    R --> L2[LLM call: generate answer]
    L2 -. retry or fallback .-> L3[Additional LLM call]
    L2 --> O[Application result]
    L3 --> O
```

Counting model calls answers questions about provider invocations. Counting application requests answers questions about user-submitted jobs. An error rate or cost "per request" lacks clear meaning until the denominator is chosen.

For example, a turn calls model A, fails, and falls back to model B successfully. You can record one error on A, one successful call on B, and one successful application request. Do not erase call A's cost or latency just because the final answer came from B.

In traces, keep individual calls and execution relationships separate. Do not collapse all workflow, tool, and model steps into one kind and call total span count the inference count.

## 2. Define the Cohort Before Grouping by Model

At minimum, a cohort specifies the application, environment, time window, and operation kind. For LLM latency/errors, select LLM spans; for user experience, include appropriate root request or workflow data.

A self-constructed specification:

```text
ml_app: lab-model-monitor
env: lab
service: docs-assistant-api
Scope: LLM invocations, retaining failed calls and retries when data exists
Primary grouping: model_provider + model_name
Additional comparisons: App version, task type, context, and streaming if available
Time window: Same window and defined traffic conditions
```

Keep provider paired with model name to avoid mixing identical names/aliases from different serving paths. If the app uses aliases or deployment names, document the mapping and known underlying version; do not infer exact identity from a marketing name alone.

Metrics have their own supported tag sets; not every tag on a raw span automatically appears on every metric. See [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/). Only group or filter by dimensions that actually carry data on the metric type in use.

Fields used for pricing matches may also differ from the model name reported by the app. When estimated cost differs from expectations, inspect both the original identifier and the matched model/provider provided by the product rather than renaming all spans to match.

## 3. Verify Data Before Explaining Charts

Before concluding which model is slow or expensive, inspect a few known lab traces:

- Each model call has exactly one appropriate span, with no duplication from auto/manual instrumentation.
- Provider/model names are recorded accurately, without mixing production and lab.
- Errors, durations, and usage belong to the right call, including retries.
- Streaming calls carry final usage/timing when supported by the integration and the call actually completes.
- Missing fields remain missing rather than being backfilled with 0.
- Input/output data is collected within permitted policy scope.

SDK documentation details automatic/manual instrumentation and differences across languages/versions; see [Agent Observability SDK Reference](https://docs.datadoghq.com/llm_observability/instrument/sdk/).

If two instrumentation layers emit two LLM spans for one provider request, call counts and tokens can double on dashboards even though the app never called the model more. If usage is omitted after a cancelled stream, observed cost may be undercounted rather than cheaper.

This is a measurement verification step, not a reason to exclude failed calls from reports. Keep contract-relevant data and explicitly note unobserved gaps.

## 4. Choose Metrics by Statistical Question

Datadog offers operational, token, and cost metrics with distinct types and units. Key names to distinguish:

| Metric | Type | Primary use |
| --- | --- | --- |
| `ml_obs.span` | Count | Count spans within the chosen kind scope |
| `ml_obs.span.error` | Count | Count spans with errors |
| `ml_obs.span.duration` | Distribution | Operation latency, in seconds |
| `ml_obs.span.time_to_first_token` | Distribution | Streaming latency when matching data exists |
| `ml_obs.span.llm.total.tokens` | Distribution | Per-LLM-span total token statistics |
| `ml_obs.span.llm.total.cost` | Distribution | Per-applicable-span estimated total cost statistics |
| `ml_obs.span.llm.tokens` | Count | Sum token contributions by type |
| `ml_obs.span.llm.cost` | Count | Sum cost contributions by type |

Verify types, tags, and span scopes in [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/) and [Cost](https://docs.datadoghq.com/llm_observability/investigate/cost/). Cost may include applicable spans beyond LLM; do not assume every cost total covers inference only if scope has not been filtered.

Distributions fit questions like "what is the average or p95 cost/latency per call". Count breakdowns fit questions like "how many input/output/cache tokens or cost contributions did the entire cohort use".

Do not add totals together with components already included inside the total. Likewise, do not average Count breakdown series and call that average cost per provider call.

## 5. End-to-End Workflow Latency Differs From Model Latency

Define boundaries for each measurement:

```text
Request latency: From ingress boundary to completion per application
LLM span duration: Model call boundary measured by integration
TTFT: To first output of a streaming call when provided
Tool/retrieval latency: Supporting operations around the model call
```

If a user waits 5 seconds while the model span is 2 seconds, the remaining time may involve queueing, auth, retrieval, tools, retries, output processing, or delivery to the client. Do not assume all of it is network latency.

TTFT on a model span does not automatically equal when the user sees the first character. Work may wait before the model call, and the client may buffer afterward. Integrations also impose specific validity requirements for streaming metrics.

Comparing streaming and non-streaming requires matching measurement goals. A model emitting its first chunk early may not finish the full answer sooner; a call taking longer up front yet generating quickly afterward involves a different tradeoff.

In a waterfall, do not sum parent/child spans or parallel branches. Find the path governing completion time and identify which step grew relative to the cohort baseline.

## 6. Per-Model Percentiles Must Accompany Sample Counts

An illustrative query for LLM span p95 duration, used when the metric supports percentile aggregation:

```text
p95:ml_obs.span.duration{ml_app:lab-model-monitor,env:lab,span_kind:llm} by {model_provider,model_name}
```

This is a template for learners to test in the lab metric query editor, not a query run against an account. The metric's duration unit is seconds; display configuration can convert display to milliseconds. Monitor thresholds must use the same unit as the evaluated value.

Place call volume beside p50/p95. A model with a handful of calls cannot support tail distribution interpretation like a model serving thousands of calls. Looking only at averages can hide slow requests experienced by users.

Do not calculate application-wide p95 by averaging per-model, per-host, or sub-window p95s. Obtaining an overall percentile requires distribution data/aggregation over the combined group.

If you lower latency by setting a shorter timeout, slow calls can turn into errors or missing samples. Watch error rate and coverage simultaneously; do not report improved latency simply because the slowest calls stopped completing successfully.

## 7. Error Rates Require Same-Scope Numerator and Denominator

Let A be errored LLM spans and B be total LLM spans with identical app, env, time window, and group labels. Example two Count queries:

```text
A = sum:ml_obs.span.error{ml_app:lab-model-monitor,env:lab,span_kind:llm} by {model_provider,model_name}.as_count()
B = sum:ml_obs.span{ml_app:lab-model-monitor,env:lab,span_kind:llm} by {model_provider,model_name}.as_count()
```

The rate across the observation window is `100 × sum A / sum B` when B has sufficient data and is greater than 0. This is the call error rate, not the rate of users receiving failed outcomes.

`.as_count()` affects aggregation order in monitors; Datadog documents this in [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/). Inspect the actual monitor evaluation graph rather than relying only on how a timeseries query looks.

Lab example: model A has 3 errors out of 100 calls, a 3% rate. If those three calls fell back successfully, request success will differ. If one request retried A three times, those three failed calls do not represent three distinct users.

When there is no traffic or no telemetry, do not turn missing-data division into 0% errors. Define no-data handling and minimum sample thresholds suited to the journey.

## 8. Classify Errors to Determine Next Actions

Per-model error rates show which group shifted, not why. Use traces and actual error fields to distinguish:

| Symptom group | What to check |
| --- | --- |
| Auth/permissions | Credentials, scope, tenant, and serving endpoint |
| Rate limit/quota | Call counts, concurrency, retries, and applied limits |
| Timeout | Timeout boundary, wait time, and provider status if available |
| Interrupted connection or stream | Network path, buffering, cancellation, and worker/runtime |
| Invalid request | Schema, context, or parameters per model contract |
| Tool/retrieval error | Non-model components and how the agent handles results |
| Poor-quality output | Evaluation criteria, source data, and output semantics |

These error groups organize investigation; they do not assert every integration emits identical field names or error codes. Read actual data from your SDK and provider.

A policy-based refusal is not always a technical exception. Valid JSON matching a schema can still contain a wrong conclusion. Keep technical error rates separate from evaluation failure rates or application-contract refusal rates.

Do not address every error by extending timeouts, raising retries, or switching models. Identify where failure occurs and its user impact first, because retries can increase both latency and spend.

## 9. Token Totals and Breakdowns Are Not Independent Items to Sum Arbitrarily

When schemas supply corresponding components, relationships exist across input, output, cache, and reasoning. Datadog explains these in [Cost: Token Counts](https://docs.datadoghq.com/llm_observability/investigate/cost/).

A self-constructed example following an input/output schema:

```text
Input tokens:                   1,200
  Non-cached input:               700
  Cache-read input:               500
Output tokens:                    300
  Reasoning output if reported:   100
  Other output:                   200
Total tokens:                   1,500
```

In this example, the 100 reasoning tokens are part of the 300 output tokens, and the 500 cache-read tokens are part of the 1,200 input tokens. Do not add them a second time into the total to get 2,100.

Do not add legacy aliases like prompt/completion together with input/output if they represent the same usage portion. When an SDK/provider changes schemas, verify the actual mapping before splicing old and new chart series together.

Token breakdowns may be missing or only report totals. If you know 1,200 input tokens without cache categories, that is unclassified usage—not proof that cached tokens equal 0.

Embedding tokens have separate metrics/scopes. Do not lump all embedding tokens with generation and call the result average LLM call input without stating the scope.

## 10. Summing Token Usage by Model and Cache Category

Example Count breakdown query for input tokens:

```text
sum:ml_obs.span.llm.tokens{ml_app:lab-model-monitor,env:lab,io_type:input} by {model_provider,model_name,input_type}.as_count()
```

Categories and tags must exist in actual data. This is a lab sample query; it does not prove your app emits that metric.

With Count breakdowns, sum contributions to see usage by type. Using `.as_count()` summation for this metric group is documented by Datadog at [Cost and Token Breakdowns](https://docs.datadoghq.com/llm_observability/investigate/cost/).

If you want a 24-hour total, configure the matching time aggregation. A single point on a timeseries may just be one rollup bucket's count; do not read it as the total for the entire displayed window.

Place total tokens side by side with LLM call counts. Rising totals can stem from higher volume, higher tokens/call, or both. Reducing totals merely by serving fewer requests is not per-request optimization.

Lab example:

```text
Day A: 100 calls × 1,000 avg tokens/call = 100,000 tokens
Day B: 200 calls ×   800 avg tokens/call = 160,000 tokens
```

Total usage rose 60%, while tokens/call dropped 20%. Report both so owners understand traffic shifts versus per-call efficiency.

## 11. Cost Units: Nanodollars and USD

Agent Observability estimated cost metrics use **nanodollars**. For manual cost annotations via supported APIs/SDKs, documentation specifies entering values in dollar units, which are stored as nanodollars. See [Agent Observability Cost](https://docs.datadoghq.com/llm_observability/investigate/cost/).

```text
1 nanodollar = 10^-9 USD
1 USD = 1,000,000,000 nanodollars

Synthetic figure example:
250,000,000 nanodollars / 1,000,000,000 = 0.25 USD
```

Check both raw metrics and display units. If a widget already applies currency unit conversion, do not divide a second time. When setting monitor thresholds, use the unit of the actual evaluated expression, not just a symbol seen on another table.

Do not enter nanodollar values into a manual annotation field expecting dollars. A unit mix-up can inflate or shrink figures by a factor of one billion even though the model never changed.

This lesson does not provide current model pricing. Unit conversions only illustrate synthetic data and reading measurements, not price quotes or specific account bill estimates.

## 12. Total Spend Differs From Average Cost per Call

Example query summing LLM span cost contributions by model and input/output dimension:

```text
sum:ml_obs.span.llm.cost{ml_app:lab-model-monitor,env:lab,span_kind:llm} by {model_provider,model_name,io_type}.as_count()
```

This Count metric sums contributions; the total Distribution captures per-span total observations on applicable spans. The two series are not two bills to add together. See [Choose Between Total and Breakdown Metrics](https://docs.datadoghq.com/llm_observability/investigate/cost/).

Three distinct questions:

| Question | What to choose |
| --- | --- |
| How much estimated spend did each model generate in the window? | Total cost of calls belonging to that model |
| What is the average or p95 cost per call? | Per-span statistics for the right cohort |
| How much does one completed task cost? | Cost of the full execution path divided by completed tasks |

If cost is only available for a subset of calls, dividing known total cost by all calls creates an artificially low average. Track coverage and clearly define whether the average covers only fully estimated calls or another reporting rule.

When reading the total-cost Distribution, check which kinds the metric covers and which filters it actually supports. Do not use a tag absent from the Distribution hoping to exclude embeddings/tools and think you isolated the LLM cohort. The Count cost metric supports its own scope per the current tag table.

If model A traffic doubles while cost/call stays flat, total spend increases even without a prompt regression. Conversely, steady total spend can mask fewer calls that each cost more.

## 13. Cache, Reasoning, and Modalities Must Be Interpreted Properly

Caching can break simple linear relationships between tokens and money. Two models or two time windows with identical total input tokens yet different cache-read/cache-write ratios can show different estimated costs.

Use actual breakdowns when provided by the provider/integration. If only total input is known, do not plug in a desired cache-hit ratio. When data shows only `unknown` in a category, keep it in completeness reporting rather than dropping it from totals unexplained.

Reasoning/output, text/audio/image, or tool charges may also follow different schema categories and pricing. Do not apply a single output unit price across all components if the data's cost model does not define them that way.

When using negotiated contract pricing, self-hosted models, or providers not yet covered by automatic pricing tables, owners need to define how values are supplied or reconciled via supported methods. Estimates based on public pricing do not automatically equal billed charges after discounts.

If supplying manual costs partially, totals and system-estimated components may diverge. Inspect `auto`/`user` sources and configured calculation rules rather than altering token counts to force a desired total.

Also do not treat self-hosted model cost as total infrastructure cost: GPUs, storage, network, and capacity utilization have separate measurements. State clearly which cost portion is represented.

## 14. Zero Cost Differs From Unavailable Estimate

A call legitimately priced at 0 differs from a call missing usage or lacking a price match. Dropping points without estimates from a top-models table can make a data-sparse model look misleadingly cheap.

When using AI Gateway, Datadog provides the pricing coverage metric `ml_obs.span.llm.pricing.count` with statuses such as `complete`, `partial`, `inconsistent`, and `unavailable`. That capability is scoped to AI Gateway; do not assume every SDK path emits that metric. See [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

For other collection paths, build appropriate completeness checks from available data: are model/provider identified, is usage present, and do estimates have clear sources? Do not invent standard coverage metrics for signals the app does not emit.

For example, a new model has 1,000 calls, yet only 200 have cost estimates. A spend table built from 200 samples cannot prove it is more economical than another model with 100% coverage until the missing gap is analyzed.

Cancelled streams, errors before receiving trailing usage, or custom model aliases can create missing data. Isolate the cause via traces/instrumentation before swapping models just because one cost chart looks low.

## 15. Cost per Completed Task Must Include Retries and Fallbacks

Model call cost answers about individual invocations; products also need the cost of serving users. A self-constructed logical formula:

```text
Estimated cost per completed task
  = estimated cost of calls belonging to the selected task set,
    including failed attempts and related fallbacks
    / number of completed tasks in that exact set
```

Define tasks and success via appropriate application/evaluation data. Do not use total LLM spans as the denominator if tasks vary in call counts.

For instance, model A has cheaper individual calls yet frequently needs many rounds to read tool outputs. Model B has higher cost/call yet finishes in fewer calls. Looking only at an average cost/call table cannot identify the efficient configuration for the journey.

Keep costs from failed tasks in a separate report or inside a clearly defined denominator aligned with the goal. Do not discard all failures from the numerator and call the remainder the true operating cost of the product.

Completed task count also needs minimum quality. Arbitrary output should not be counted as success merely to make cost/success look better. Check rubrics and the number of actually evaluated interactions.

## 16. Comparing Models Fairly When Traffic Mix Changes

The table below uses synthetic figures for illustration and does not represent real models:

| Task group | Model A: calls | A: avg latency | Model B: calls | B: avg latency |
| --- | ---: | ---: | ---: | ---: |
| Short | 90 | 1.0 s | 20 | 0.8 s |
| Long | 10 | 4.0 s | 80 | 3.2 s |

Within each group, B is 20% faster. Yet the combined average across observed traffic is:

```text
A = (90 × 1.0 + 10 × 4.0) / 100 = 1.30 s
B = (20 × 0.8 + 80 × 3.2) / 100 = 2.72 s
```

Reading only the aggregate makes it easy to conclude B is slower, even though B served far more long tasks. Compare within equivalent cohorts or weight by evaluation targets.

The same applies to cost: context length, output length, cache ratio, task complexity, and required quality may differ. Do not pick models solely from an aggregate leaderboard across all workloads.

When comparing versions, record rollout windows, traffic split ratios, and routing criteria. If model A only receives easy questions while B receives hard fallbacks, that is not a head-to-head test on the same task.

The averages in this example do not let you infer p95. Comparing latency tails still requires distributions and sample counts for the exact cohort.

## 17. Scenario: Tokens and Cost Rise After a Prompt Change

Suppose a lab release keeps model/provider and calls/request roughly constant, yet input tokens/call rise noticeably. Sample traces show context sent to the model contains more document chunks and repeats history before each call.

Investigate step by step:

1. Confirm cohorts and model identities remain equivalent between both windows.
2. Compare volume, calls/request, input/output tokens/call, and cache categories.
3. Open representative traces to inspect permitted prompt/context metadata.
4. Cross-check prompt, retrieval, and application versions.
5. Check whether estimated cost coverage or pricing sources changed.

Do not blame model pricing for all spend growth before separating volume and context. Likewise, do not immediately cut retrieved document counts just because tokens grew: inspect which documents aid quality and which chunks are redundant.

An experiment can cap context or alter document selection in the lab while holding the question set and quality criteria fixed. Remeasure tokens, latency, cost, and sourced-answer pass rates.

If shorter outputs leave out required answers, cutting cost is not yet an improvement. If caching improves, total tokens may not drop proportionally with spend—a valid outcome that still needs explanation.

## 18. Sampling and Retention Do Not Replace Coverage Checks

The Agent Observability SDK supports trace sampling; current documentation notes that unselected traces are dropped after ingestion, so operational metrics remain based on instrumented traffic under that mechanism. This sampling differs from APM sampling. See [SDK Reference: Trace Sampling](https://docs.datadoghq.com/llm_observability/instrument/sdk/).

This does not prove every application request was instrumented or successfully delivered. Missing integrations, unreported usage, pipeline errors, or filtered data still leave gaps to identify.

Also do not infer that lowering trace retention/sample rates cuts model spend or ingestion billing by the same ratio. The model was already called by the application flow; telemetry retention policy is a separate layer.

Aggregate metrics and raw spans have different retention lifecycles. Long-term charts may retain data after raw traces needed for detailed reading have expired; see [Agent Observability Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/).

When dashboards shift after an SDK upgrade, check schema, tags, timing, and usage accounting before concluding the app regressed. Record instrumentation version as a measurement factor, not only prompt/model versions.

## 19. Designing Actionable Dashboards and Monitors

A per-model dashboard should place these groups side by side:

| Group | Contents to read together |
| --- | --- |
| Volume | LLM calls and requests/tasks per application definition |
| Latency | Appropriate p50/p95, TTFT when available, sample counts |
| Errors | Call error rate, symptom categories, and retries/fallbacks |
| Tokens | Totals, per-call distributions, input/output, and cache/unknown |
| Estimated cost | Totals by model, cost/call, sources, and coverage |
| Outcomes | Goal-completing tasks and evaluated slice |

Use consistent time windows, env, and ml_app across charts being compared. Show units on widgets and note sample/coverage details so on-call engineers do not have to guess.

Monitors can detect p95 exceeding budget, rising error rates, rising tokens/call, or spend in a window crossing an agreed level. Base thresholds on contracts and baselines, paired with appropriate volume/no-data conditions.

Datadog supports window-based monitors and corresponding aggregations; see [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/). Total cost in a window, cost rate, and forecasts are different questions; do not reuse one threshold number while ignoring time units.

Notifications should state model/provider, cohort, time range, failing condition, and owner. From an alert, open representative traces and cross-check APM/logs when available; do not swap models or expand tool permissions from an alert alone.

If minimum calls must accompany error rates to reduce noise, design the condition using available monitor/query capabilities and verify the evaluation. Do not set an attractive percentage threshold over a near-zero denominator and treat it as a reliable alert.

## 20. Application Cost and Observability Cost Are Two Separate Reports

Model spend can be estimated from provider usage/rates, while full operating cost may include tools, retrieval, infrastructure, and items outside the estimate table being viewed. Observability cost on Datadog follows its own data and product policies.

Current Agent Observability documentation states the product billing unit is LLM spans ingested; see [Agent Observability Overview](https://docs.datadoghq.com/llm_observability/). A multi-call workflow can produce multiple LLM spans; one user turn does not always equal one model call unit.

Maintain clear owners and goals for telemetry coverage. Store inputs/outputs only when necessary and permitted; govern permissions, redaction, and retention per data category. Do not put API keys, sensitive raw prompts, or unique user IDs into tags merely to simplify cost grouping.

Model names and cohort labels should stay stable. A tag containing an entire question or per-request resource ID makes reports hard to use and can expand data unnecessarily.

For self-hosted models or internal pricing, state clearly what estimated cost covers. Do not mix a model with full provider estimates and a model with partial GPU cost allocation and rank them as equivalent total costs.

## 21. Lab Practice With Mock Models or Small Traffic

The steps below are for learners to perform in an authorized lab, not already-executed results. If using simulated data, label it clearly and never call synthetic figures real model benchmarks.

1. **Define the cohort.** Choose ml_app/env, LLM spans, provider/model names, and one task type. Record latency/error/usage/cost targets alongside denominators.
2. **Inspect incoming traces.** Use a few known lab requests to confirm accurate call counts, durations, errors, model tags, and actual usage. If mocking, keep mocks separate from real data.
3. **Build operational queries.** Apply p95 and error/call count patterns within supported tag scopes. Verify units, sample counts, and how monitors aggregate windows.
4. **Build token/cost queries.** Distinguish Count breakdowns from total Distributions, group by model/provider, check unknown categories, and convert nanodollars exactly once.
5. **Cross-check a hand calculation.** Use a synthetic dataset with input/cache/output/reasoning as shown in this lesson to catch double-counting. Never alter real data to match a desired total.
6. **Introduce a controlled change.** For example, longer context or one simulated retry, then predict volume, latency, and cost before inspecting results. Use only prepared lab mechanisms; never induce real provider errors.
7. **Check traffic mix.** Calculate the model A/B short/long example; explain why aggregate figures can mislead. Preserve quality criteria when comparing app configurations.
8. **Hand off.** Record queries, units, coverage, sample traces, and verified parts. Revoke temporary configurations/schedules per agreement.

If pricing/usage is unavailable for a lab model, report cost as unverified rather than entering 0. If samples are insufficient for p95, note the limitation and use observations matched to available scale.

Success criteria require explaining why a model/cohort metric shifted, which aggregation produced the number, and what cannot yet be concluded. A standalone top-models table does not prove the optimal product choice.

## 22. Model-Level Monitoring Handoff Template

```text
Scope:
  ml_app, env, service, time window:
  Span kind and task/cohort:
  Model/provider, aliases, or known pricing matches:
  App/prompt/retrieval/instrumentation versions:

Measurements:
  Calls, requests, and success definitions:
  Latency distribution/TTFT, units, and sample counts:
  Error numerator/denominator with retries/fallbacks:
  Token totals/breakdowns and unknown portion:
  Cost totals/per-call, estimate source, and units:

Queries:
  Metric types, filters, group labels:
  Time aggregation/rollup and display conversion:
  No-data, coverage, and volume conditions:

Evidence:
  Representative traces/requests with APM/logs if present:
  Observed changes and hypotheses:
  Traffic mix or missing data to keep separate:
  Quality criteria and evaluated slice:

Operations:
  Owner, agreed budgets/thresholds:
  Sampling/retention and permitted collected data:
  Actually executed parts, mocked parts, and design-only parts:
  Next experiments and teardown plan:
```

Keep latency, errors, tokens, and cost within the same model/provider and task context. Choosing the right metric types, units, denominators, and coverage helps separate volume growth from efficiency drops, model errors from user outcomes, and estimated spend from full cost. From there, operations teams can investigate changes using traces and controlled experiments rather than picking models from a single aggregate number.
