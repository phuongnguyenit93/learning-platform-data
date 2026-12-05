# Monitoring Traffic, Latency, Errors, and Token Usage

## 1. Why AI Applications Need a Dedicated Operational Metrics Set

A chatbot might receive 500 requests per minute yet produce only 300 successful answers. Another request might call the model three times due to a tool loop, consume 8,000 tokens, and take 7 seconds. If a dashboard only counts HTTP requests, you will miss rising model call volume, increasing token usage, or provider timeouts.

When operating Spring AI, you need to answer four questions:

1. **Traffic:** How many requests enter the application, how many ChatClient invocations occur, and how many model operations run?
2. **Latency:** How long do users wait, how long does ChatClient take, and how long does the model provider take?
3. **Errors:** Which requests fail, and do errors happen in the application, model, tool, or retrieval layer?
4. **Token usage:** How many input/output tokens does each model use, at what rate are they consumed, and what is the estimated cost?

These four metric groups are related, but they use different units of measurement. One HTTP request can trigger multiple ChatClient invocations; one ChatClient invocation can call a model multiple times; each model operation can spawn multiple tool calls. Do not sum these counts into a single generic "AI requests" number.

This lesson belongs to the **Dashboards and Alerting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module covers evaluating Spring AI applications with datasets, relevance, fact checking, and RAG/tool calling testing; as well as monitoring metrics, traces, cost, and latency to diagnose regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Distinguish HTTP requests, ChatClient invocations, model operations, and tool executions.
- Use counters, gauges, timers, and histograms for their intended purposes.
- Measure throughput, mean latency, P95/P99, in-flight operations, and error ratios.
- Track input/output/total tokens by model and provider.
- Compute token rates, tokens per ChatClient invocation, and estimated cost.
- Write PromQL queries for dashboards and alerts.
- Investigate provider throttling, timeouts, retries, model loops, and token spikes.

## 2. Distinguishing Counting Boundaries

Before building a dashboard, identify which event each metric counts.

| Boundary | When Is One Unit Recorded? | Example Question |
|---|---|---|
| HTTP request | One request arriving at an endpoint | How many requests/sec does the API receive? |
| User turn | One logical conversational turn | How many new requests come from users? |
| ChatClient invocation | One `call()` or `stream()` invocation | How many times is ChatClient called? |
| Model operation | One `ChatModel.call()` or `stream()` call | How many model calls does the provider receive? |
| Tool execution | One actual tool run | Which tool ran and how many times? |
| VectorStore operation | One query/add/upsert/delete call | Is retrieval adding extra load? |

Example:

~~~text
1 HTTP request
  1 user turn
    1 ChatClient invocation
      3 ChatModel operations
      2 tool executions
      1 VectorStore query
~~~

In this example, the API receives one request, yet the model is called three times. Model operations are not user requests. If the application orchestrates loops with multiple ChatClient calls, a single user turn can also generate multiple ChatClient invocations.

Keep each metric at its proper boundary. When calculating average model operations per ChatClient invocation, take the ratio of two counters with the same traffic scope; do not add the two counts together.

## 3. Four Metric Types to Understand Before Writing PromQL

Prometheus and Micrometer commonly use four basic metric types:

| Type | Behavior | Used For |
|---|---|---|
| Counter | Monotonically increasing; may reset on process restart | Total requests, errors, tokens |
| Gauge | Can go up or down | In-flight requests, queue depth, memory |
| Timer | Measures duration and event count | ChatClient/model/tool latency |
| Histogram | Distribution of values across buckets | P50/P95/P99, ratio within threshold |

Key rules:

- Use `rate()` or `increase()` on counters/timer counts to compute rates or event counts over a window.
- Do not apply `rate()` to a gauge such as active in-flight operations.
- A timer provides `seconds_sum` and `seconds_count`; divide the rate of sum by the rate of count to get mean duration.
- A histogram adds `_bucket` series; use `histogram_quantile()` to compute percentiles that can be aggregated across instances.

Prometheus defines counters as cumulative numbers, gauges as current-state values, and histograms as bucketed distributions of observations. [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/) · [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/).

## 4. Spring AI 2.1.0 Metrics to Monitor

Spring AI 2.1.0 provides Micrometer observations for ChatClient, ChatModel, tool calling, and VectorStore. For Prometheus, key timers include:

| Metric | Meaning |
|---|---|
| gen_ai_chat_client_operation_seconds_count | Completed ChatClient operations |
| gen_ai_chat_client_operation_seconds_sum | Total duration of ChatClient operations |
| gen_ai_chat_client_operation_seconds_max | Maximum duration observed in a recent window |
| gen_ai_chat_client_operation_active_count | Currently running ChatClient operations |
| gen_ai_client_operation_seconds_count | Completed model operations |
| gen_ai_client_operation_seconds_sum | Total duration of model operations |
| gen_ai_client_operation_seconds_max | Maximum duration of model operations |
| gen_ai_client_operation_active_count | Currently running model operations |
| gen_ai_client_token_usage_total | Provider-reported token usage counter |
| db_vector_client_operation_seconds_count | Completed VectorStore operations |
| db_vector_client_operation_seconds_sum | Total duration of VectorStore operations |
| db_vector_client_operation_active_count | Currently running VectorStore operations |

Important model operation tags:

- `gen_ai_operation_name`: operation type, e.g., `chat` or `embedding`.
- `gen_ai_system`: provider, e.g., `openai`, `anthropic`, or the corresponding provider.
- `gen_ai_request_model`: requested model.
- `gen_ai_response_model`: actual model that returned the result, if provided by the provider.

The ChatClient timer measures the entire `call()`/`stream()` invocation. The model timer measures each individual ChatModel operation. Hence, a single ChatClient invocation can produce multiple model operations. [Spring AI 2.1.0 — Observability, More Metrics Reference](https://docs.spring.io/spring-ai/reference/observability/).

### 4.1. Active Count Differs from Completed Count

- `*_active_count` is a gauge for operations currently running at scrape time.
- `*_seconds_count` is the count of completed operations.
- `*_seconds_sum` is the total duration of completed operations.

Active count shows concurrency and work currently inside the system. It is not throughput. To measure model calls per second, use `rate(gen_ai_client_operation_seconds_count[5m])`, not active count.

## 5. Measuring ChatClient Traffic

ChatClient throughput can be calculated from completed invocations per unit of time.

~~~promql
sum(rate(gen_ai_chat_client_operation_seconds_count[5m]))
~~~

The result is ChatClient invocations per second across all instances in the query.

If you need to separate `call` and `stream`, use the `spring_ai_chat_client_stream` tag if your registry exports it:

~~~promql
sum by (spring_ai_chat_client_stream) (
  rate(gen_ai_chat_client_operation_seconds_count[5m])
)
~~~

How to read it:

- `false`: non-streaming ChatClient calls.
- `true`: streaming ChatClient calls.
- The sum of the two groups equals ChatClient throughput if all operations carry this tag.

Do not equate ChatClient throughput with HTTP throughput. One endpoint may run authentication, validation, or invoke ChatClient multiple times per HTTP request.

## 6. Measuring Model Operations by Provider and Model

Model operation count reflects the actual load sent to the model layer:

~~~promql
sum by (gen_ai_system, gen_ai_request_model) (
  rate(
    gen_ai_client_operation_seconds_count{
      gen_ai_operation_name="chat"
    }[5m]
  )
)
~~~

The chart shows chat model operations per second, broken down by provider and requested model.

When counts spike unexpectedly, check:

- Is ToolCallingAdvisor creating more model rounds?
- Are retries or structured-output validation looping?
- Is the application calling ChatClient multiple times internally?
- Did real user traffic actually increase?
- Did fallback routing shift traffic to another model?

Model operation counts can rise even while user turns remain flat. This is a useful signal for detecting prompt or advisor changes that inflate model call rounds.

## 7. Calculating Model Operations per ChatClient Invocation

A simple efficiency ratio:

\[
ModelOperationsPerChatClient =
\frac{\text{Model operations}}
{\text{ChatClient invocations}}
\]

PromQL:

~~~promql
sum(rate(gen_ai_client_operation_seconds_count{gen_ai_operation_name="chat"}[5m]))
/
sum(rate(gen_ai_chat_client_operation_seconds_count[5m]))
~~~

Example:

| Metric | Version A | Version B |
|---|---:|---:|
| ChatClient invocations/s | 100 | 100 |
| Model operations/s | 150 | 240 |
| Model operations / ChatClient | 1.5 | 2.4 |

ChatClient traffic stayed flat, yet model operations increased by 60%. A tool loop, retry policy, or advisor chain may be doing extra work.

This ratio is only meaningful if the model operations in the numerator belong to the same traffic scope as the ChatClient invocations in the denominator. If the application calls ChatModel directly outside ChatClient, separate them or use custom application metrics.

## 8. Measuring In-Flight Operations and Concurrency

In-flight operation counts reveal whether work is piling up inside the system.

ChatClient:

~~~promql
sum(gen_ai_chat_client_operation_active_count)
~~~

Model calls:

~~~promql
sum by (gen_ai_system) (
  gen_ai_client_operation_active_count
)
~~~

VectorStore:

~~~promql
sum by (db_system) (
  db_vector_client_operation_active_count
)
~~~

If throughput is flat while in-flight model calls steadily climb, model latency may be rising or requests may be hanging. If both active ChatClient and active model calls climb together, inspect the provider, thread/connection pools, timeouts, and backpressure.

Do not draw conclusions from a single scrape point. Watch trends over time and correlate them with request rate, latency, and error rate.

## 9. Measuring ChatClient Mean Latency

A timer provides total duration and completed operation count. Mean latency over a 5-minute window:

~~~promql
sum(rate(gen_ai_chat_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_chat_client_operation_seconds_count[5m]))
~~~

This is the mean duration of ChatClient operations completed during the window, not the latency of any individual request.

To split by call/stream mode:

~~~promql
sum by (spring_ai_chat_client_stream) (
  rate(gen_ai_chat_client_operation_seconds_sum[5m])
)
/
sum by (spring_ai_chat_client_stream) (
  rate(gen_ai_chat_client_operation_seconds_count[5m])
)
~~~

Mean latency is useful for overall trend tracking, but it can mask a handful of very slow requests. Always pair it with percentiles or SLO ratios.

## 10. Measuring ChatModel Mean Latency by Provider

Model latency helps separate provider slowness from slowness in advisors, retrieval, or tool execution.

~~~promql
sum by (gen_ai_system, gen_ai_request_model) (
  rate(
    gen_ai_client_operation_seconds_sum{
      gen_ai_operation_name="chat"
    }[5m]
  )
)
/
sum by (gen_ai_system, gen_ai_request_model) (
  rate(
    gen_ai_client_operation_seconds_count{
      gen_ai_operation_name="chat"
    }[5m]
  )
)
~~~

If ChatClient latency rises while model latency holds steady, investigate advisors, tools, memory, VectorStore, and service overhead.

If model latency rises on a specific provider/model, check:

- Provider status, rate limits, and quotas.
- Input/output token counts.
- Model routing and fallbacks.
- Network/HTTP client latency.
- Retry behavior or provider-side queueing.

ChatClient duration spans multiple components and may contain several model calls; never substitute model latency for user-facing latency.

## 11. Measuring P95/P99 with Histograms

Spring Boot does not export histogram buckets for every timer by default. To compute percentiles in Prometheus, enable histograms for the corresponding meter IDs.

Example:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        gen.ai.chat.client.operation: true
        gen.ai.client.operation: true
~~~

P95 ChatClient:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(gen_ai_chat_client_operation_seconds_bucket[5m])
  )
)
~~~

P95 model operation by provider:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_system) (
    rate(
      gen_ai_client_operation_seconds_bucket{
        gen_ai_operation_name="chat"
      }[5m]
    )
  )
)
~~~

For P99, replace `0.95` with `0.99`.

Histograms are suitable when aggregating latency across multiple instances. Averaging percentiles computed separately on each instance does not yield the system-wide P95. Prometheus explains that histogram buckets can be aggregated before calculating quantiles, whereas summary quantiles cannot be meaningfully summed or averaged. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/).

## 12. Measuring the Proportion of Requests Within a Latency Threshold

If an SLO requires 95% of ChatClient operations to finish within 4 seconds, you can directly measure the ratio of good events using histogram bucket `le="4"`:

~~~promql
sum(rate(gen_ai_chat_client_operation_seconds_bucket{le="4"}[5m]))
/
sum(rate(gen_ai_chat_client_operation_seconds_count[5m]))
~~~

The `le="4"` bucket must exist in the metric exposition. If no bucket exists at the 4-second boundary, this query will not return the desired ratio. Configure appropriate SLO buckets or histogram boundaries.

This directly measures the fraction of requests within threshold. P95 remains useful for inspecting distribution, while good-event ratios often tie more cleanly to SLOs and error budgets.

## 13. Measuring Model Operation Errors

Spring Boot's `DefaultMeterObservationHandler` can add an `error` tag to timers of completed observations. When the registry exports this tag, you can compute the proportion of model operations ending in an exception:

~~~promql
sum(rate(
  gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat",
    error!="none"
  }[5m]
))
/
sum(rate(
  gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat"
  }[5m]
))
~~~

This query assumes the series includes an `error` tag whose success value is `none`. Inspect the actual meter at `/actuator/metrics/gen.ai.client.operation` or `/actuator/prometheus` before deploying.

If the metric lacks an `error` tag, create an application counter for model failures or use the corresponding HTTP/provider observations. Never filter or label by dynamic exception messages, as that creates high cardinality.

## 14. Separating Transport, Model, and Business Errors

A request can succeed technically yet fail to achieve the expected outcome.

| Error Type | Examples | Where to Measure |
|---|---|---|
| HTTP/application | 400, 401, 500 | HTTP server metrics |
| Provider/transport | Timeout, 429, 5xx | ChatModel or HTTP client observations |
| Model response | Truncated output, unexpected finish reason | Model metadata and app metrics |
| Tool execution | Tool callback throws exception | Tool observations |
| Retrieval | VectorStore timeout or no context found | VectorStore observations and retrieval metrics |
| Business outcome | Wrong order returned or missing details | Application outcome counters |
| Answer quality | Irrelevant, hallucination, missing citation | Evaluation pipeline |

Do not use HTTP 200 as proof of a good answer. A model can return a protocol-valid response that is factually wrong. You need dedicated business counters and evaluation scores.

### 14.1. User-Request Error Ratio

Suppose the application defines two counters:

~~~text
app_ai_requests_total
app_ai_request_failures_total
~~~

Error ratio:

~~~promql
sum(rate(app_ai_request_failures_total[5m]))
/
sum(rate(app_ai_requests_total[5m]))
~~~

Increment `app_ai_request_failures_total` when a request fails to fulfill the endpoint contract. Clearly specify whether timeouts, cancellations, validation failures, and business rejections count toward the SLI.

Prometheus recommends having separate total-attempts and failures counters to calculate failure ratios. [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/).

## 15. Tracking Provider HTTP Status Codes and Throttling

Model operation errors do not always reveal the exact HTTP status returned by the provider. If you need to distinguish 429, 5xx, timeouts, and network errors, instrument the HTTP client/provider boundary.

An application-defined metric might look like:

~~~text
app_ai_provider_http_requests_total{provider,status_code}
~~~

Example 429 rate query:

~~~promql
sum by (provider) (
  rate(app_ai_provider_http_requests_total{status_code="429"}[5m])
)
/
sum by (provider) (
  rate(app_ai_provider_http_requests_total[5m])
)
~~~

If instrumentation only provides `status_class`, you can count `4xx` instead of specific status codes. Do not assume an HTTP status tag exists on `gen_ai.client.operation`; verify your provider's observations and HTTP client metrics.

When 429s rise, inspect request rate, in-flight model calls, quotas, retry counts, and fallback rates. Excessive retries can amplify traffic and token usage, making throttling worse.

## 16. Understanding Token Usage: Input, Output, and Total

Spring AI records provider-reported token usage via the metric:

`gen_ai_client_token_usage_total`

The `gen_ai_token_type` tag has three values:

| Token Type | Meaning |
|---|---|
| input | Tokens sent to the model, including prompt/context as counted by the provider |
| output | Tokens generated by the model |
| total | Sum of input + output |

When aggregating, pick **input + output** or **total**. Never sum all three, because `total` already includes `input` and `output`.

If a provider does not report usage for a model call, the counter will not increment for that call. Missing usage does not mean the call consumed zero tokens. When comparing providers, track usage data coverage.

## 17. Measuring Token Rate by Model

Token usage per minute, split by model and token type:

~~~promql
sum by (gen_ai_request_model, gen_ai_token_type) (
  rate(
    gen_ai_client_token_usage_total{
      gen_ai_token_type!="total"
    }[5m]
  )
) * 60
~~~

This query excludes `total` to avoid double counting. The output shows input and output tokens per minute per model.

If you want total tokens per model, filter exclusively on `gen_ai_token_type="total"`:

~~~promql
sum by (gen_ai_request_model) (
  rate(
    gen_ai_client_token_usage_total{
      gen_ai_token_type="total"
    }[5m]
  )
) * 60
~~~

A rising token rate can stem from higher traffic, longer prompts/context, more model rounds, or longer outputs. Compare ChatClient throughput and model operations alongside token rate to isolate the cause.

## 18. Calculating Average Tokens per ChatClient Invocation

Token efficiency ratio:

\[
TokensPerChatClient =
\frac{\text{Total tokens}}
{\text{ChatClient invocations}}
\]

Illustrative PromQL:

~~~promql
sum(rate(
  gen_ai_client_token_usage_total{
    gen_ai_token_type="total"
  }[5m]
))
/
sum(rate(
  gen_ai_chat_client_operation_seconds_count[5m]
))
~~~

The result is the average tokens per ChatClient invocation over the window.

This metric can be skewed if:

- Some ChatModel calls run outside ChatClient.
- The provider omits token usage for certain calls.
- Batch/background model operations exist outside user ChatClient traffic.
- The token counter and ChatClient timer cover different request scopes.

If you need tokens per user turn rather than per ChatClient invocation, instrument a user-turn counter at the application layer and align the scopes.

## 19. From Token Usage to Estimated Cost

Token count is not cost. Each model can have different input/output prices; cached inputs, batch pricing, regions, and currencies can also differ.

Basic formula:

\[
EstimatedCost =
InputTokens \times InputPrice
+
OutputTokens \times OutputPrice
\]

Illustrative example:

| Model | Input Tokens | Output Tokens | Input Price / 1M | Output Price / 1M |
|---|---:|---:|---:|---:|
| Model A | 800,000 | 100,000 | $2.00 | $8.00 |
| Model B | 400,000 | 80,000 | $0.50 | $2.00 |

Model A cost:

\[
0.8 \times 2.00 + 0.1 \times 8.00 = \$2.40
\]

Model B cost:

\[
0.4 \times 0.50 + 0.08 \times 2.00 = \$0.36
\]

The estimated total is $2.76 under the assumed pricing table. In production, pull official pricing by provider/model and store the table version, effective date, currency, cache/batch discounts, and rounding rules.

Do not hardcode model prices inside dashboard queries if pricing can change. It is better for the application or a cost pipeline to calculate cost and emit a dedicated counter such as:

~~~text
app_ai_estimated_cost_usd_total{provider,model_family}
~~~

Never use conversation ID or user ID as metric labels just to compute per-user cost; store detailed billing data in a controlled billing or evaluation store.

## 20. Distinguishing Token Spikes from Traffic Spikes

When token rate spikes, compare at least four charts:

1. HTTP requests/s or user turns/s.
2. ChatClient invocations/s.
3. Model operations/s.
4. Input/output tokens/minute.

Common patterns:

| Observation | Likely Cause to Investigate |
|---|---|
| HTTP traffic rises, token rate rises proportionally | More users |
| ChatClient traffic steady, model operations rise | Increased tool loops, retries, or advisor loops |
| Model operations steady, input tokens rise | Longer prompt/context, larger history, or more retrieved documents |
| Input tokens steady, output tokens rise | Longer completions or changed stop conditions |
| Tokens rise alongside 429s and retries | Throttling triggering extra attempts |
| Tokens/ChatClient rises after a release | Prompt/model/tool-set/pipeline regression |

These patterns are investigative hypotheses, not automatic conclusions. Open sample traces and compare prompt/model/tool-set versions to confirm the root cause.

## 21. Measuring Streaming Latency: Total Duration and TTFT

The ChatClient stream observation measures invocation duration until the stream finishes. It does not tell you how long it took for the first token to appear.

If UX depends on perceived streaming speed, instrument separately:

- **TTFT:** time from subscription until the first content chunk arrives.
- **Inter-token/chunk latency:** interval between chunks.
- **Stream completion time:** time until the terminal signal (`complete`/`error`/`cancel`).

You can start a Timer inside `Flux.defer()` and record a timestamp on the first `doOnNext`; when the stream terminates, record the completion timer. Separate `cancel` from `complete` because a client-cancelled stream does not mean the model finished generating.

Do not log full chunk text merely to measure timing. Record only timestamps, chunk indices, or sizes when needed and permitted.

## 22. Recommended Dashboard for Traffic, Latency, Errors, and Tokens

A foundational operational dashboard can be organized into rows:

| Row | Panels | Metrics |
|---|---|---|
| Traffic | HTTP requests/s, ChatClient/s, model operations/s | Rate of completed counts |
| Latency | ChatClient mean/P95, model mean/P95 | Timer sum/count, histograms |
| Concurrency | Active ChatClient, active model calls | Active gauges |
| Errors | HTTP failure ratio, model error ratio, provider 429/5xx, tool failures | Failure counters or error tag |
| Tokens | Input/output tokens/minute, tokens/ChatClient | Token counters and ratios |
| Cost | Estimated cost/hour, cost/task, cost/model | Cost pipeline |
| Release context | Prompt/model/tool-set versions, deployments | Version metadata and annotations |

Always display traffic alongside latency and errors. A rising P95 during low traffic may represent just a few requests; a flat P95 when traffic drops to zero does not mean the service is healthy. Use synthetic requests or availability checks if a service can go quiet during off-peak hours.

## 23. Prometheus Alerts for Model Errors and Token Usage

### 23.1. Model Operation Error Ratio

If the timer carries the `error` tag:

~~~yaml
groups:
  - name: spring-ai-model
    rules:
      - alert: SpringAiModelErrorRatioHigh
        expr: |
          (
            sum(rate(gen_ai_client_operation_seconds_count{
              gen_ai_operation_name="chat",
              error!="none"
            }[5m]))
            /
            sum(rate(gen_ai_client_operation_seconds_count{
              gen_ai_operation_name="chat"
            }[5m]))
          ) > 0.05
          and
          sum(rate(gen_ai_client_operation_seconds_count{
            gen_ai_operation_name="chat"
          }[5m])) > 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Spring AI model error ratio is above 5%"
          description: "Inspect provider, model, timeout, rate limit and recent releases."
~~~

The 5% threshold and minimum traffic condition are examples only. Tune them to your SLO, traffic, and provider. If the metric lacks an `error` tag, use application or provider failure counters instead.

### 23.2. Token Rate Exceeding Threshold

Example alert for high total token rate:

~~~yaml
groups:
  - name: spring-ai-token-usage
    rules:
      - alert: SpringAiTokenRateHigh
        expr: |
          sum(rate(gen_ai_client_token_usage_total{
            gen_ai_token_type="total"
          }[5m])) > 50000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Spring AI token usage is unusually high"
          description: "Compare traffic, model operations, input/output tokens and recent prompt changes."
~~~

50,000 tokens/second is a hypothetical value. Alerting on an absolute token rate may not fit fluctuating traffic. In production, consider alerting on cost budgets, tokens per task, or time-of-day/day-of-week baselines.

## 24. Investigating a Latency or Token Usage Spike

When the dashboard signals an anomaly:

1. Check HTTP request rate and ChatClient throughput: did traffic increase?
2. Check model operations/ChatClient: did the number of model rounds increase?
3. Check model P95 by provider/model: which provider is slow?
4. Check active model calls: is concurrency climbing or is a backlog forming?
5. Check error ratios, timeouts, 429s, 5xx, and retries.
6. Compare input vs. output token rates: which side grew?
7. Open sample traces to inspect advisor, retrieval, tool, and model operations.
8. Compare prompt, model, tool-set, retriever, and deployment versions.
9. Estimate cost/task and check against budget.
10. Re-run the evaluation dataset to check for quality regressions.

Example: ChatClient throughput stays constant, model operations/ChatClient climbs from 1.4 to 2.7, and input tokens/turn rises 45%. Inspect tool loops, retry advisors, prompt history, and RAG context size before requesting higher provider quotas.

## 25. Cardinality and Sensitive Data

Metric labels must have a bounded set of values. You can use provider, model family, operation name, stream flag, or error class if the catalog is controlled.

Do not use the following values as metric labels:

- Unbounded user IDs, tenant IDs, or account IDs.
- Conversation IDs, trace IDs, or request IDs.
- Prompt text, completion text, or unique prompt hashes.
- Tool arguments/results and query text.
- Dataset case IDs if every case has a unique value.

Per-request unique values belong in traces or an evaluation store with proper access controls and retention policies.

Spring AI does not export prompts/completions or tool arguments/results by default because they can contain sensitive data. Do not enable global content logging merely to add labels or debug token spikes. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/).

## 26. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using HTTP request count as model call count | Misses tool loops and retries | Track ChatClient and ChatModel separately |
| Using active count as throughput | Confuses concurrency with processing rate | Use `rate()` on completed counts |
| Looking only at mean latency | Misses tail latency | Enable histograms and monitor P95/P99 |
| Summing input, output, and total tokens | Double-counts usage | Choose `input + output` or `total` |
| Treating missing provider usage as zero | Underestimates costs | Track usage reporting coverage |
| Treating HTTP 200 as answer success | Misses business errors and hallucinations | Track business outcome and evaluation metrics |
| Treating every model error as a provider outage | Misses validation or application bugs | Classify errors by boundary |
| Alerting on absolute token rate | Fires during normal traffic growth | Compare against baseline, cost/task, and budget |
| Using model latency as ChatClient latency | Ignores tools/RAG/advisors | Dashboard both layers |
| Not separating `call` and `stream` | Mixes latencies of two UX modes | Use the stream tag and dedicated TTFT |
| Using conversation ID as a metric label | Unbounded cardinality growth | Store in traces or evaluation stores |
| Not linking release versions | Hard to isolate causes of regressions | Annotate deployment/prompt/model versions |

## 27. Self-Check Exercises

### Exercise 1 — Constant Traffic but Rising Model Calls

ChatClient invocations/s stays at 50 while model operations/s rises from 75 to 150. How did the model operations/ChatClient ratio change?

**Answer:** It doubled from 1.5 to 3 model operations per ChatClient invocation. Investigate tool loops, retries, recursive advisors, or extra model calls.

### Exercise 2 — Active Calls Increasing

`gen_ai_client_operation_active_count` rises from 10 to 80, but model calls/s does not increase. Can you conclude that throughput increased?

**Answer:** No. Active count is a concurrency snapshot. Operations may be taking longer or hanging; check latency, timeouts, and provider status.

### Exercise 3 — Sum and Count

Over 5 minutes, the rate of model operation `seconds_sum` is 24 seconds/second and the rate of `seconds_count` is 12 operations/second. What is the mean latency?

**Answer:** 24 / 12 = 2 seconds per model operation.

### Exercise 4 — Input Tokens Increasing

Model operations/ChatClient stays constant, but input tokens/ChatClient doubles. What should you inspect?

**Answer:** Prompt length, conversation history, retrieved context size, tool definitions, and caching/provider usage semantics.

### Exercise 5 — Token Types

The provider reports input 100,000, output 20,000, and total 120,000. What is the total usage?

**Answer:** 120,000 tokens. Do not add all three values together to get 240,000.

### Exercise 6 — Low Error Ratio but Wrong Answers

Model error ratio is 0.1% and HTTP success rate is 99.9%, yet user feedback reports many wrong answers. What is missing?

**Answer:** Relevance/factuality evaluation, retrieval quality, tool correctness, and business outcome metrics. Successful model execution does not guarantee accurate content.

### Exercise 7 — P95 Shows No Data

PromQL `histogram_quantile()` returns no data. What should you check?

**Answer:** Whether histograms are enabled for the exact meter ID, whether `_bucket` series are exported, whether the `le` label exists, and whether the query selector matches the series.

### Exercise 8 — Provider 429s and Retries Rising Together

Model 429s increase, retries also increase, and token rate climbs despite steady user traffic. What is a plausible explanation?

**Answer:** Retries multiply model attempts and token consumption. Check retry policies, quotas, backoff, concurrency, and fallback routing.

## 28. Implementation Checklist

- [ ] Defined HTTP request, user turn, ChatClient invocation, and model operation boundaries separately?
- [ ] Tracked ChatClient throughput and model operations/s?
- [ ] Computed the model operations per ChatClient invocation ratio?
- [ ] Tracked active ChatClient/model operations as gauges?
- [ ] Configured mean and P95/P99 latency?
- [ ] Enabled histograms for the appropriate meter IDs?
- [ ] Tracked both model/provider error ratios and user-visible error ratios?
- [ ] Categorized timeouts, 429s, 5xx, and business failures?
- [ ] Tracked input/output/total tokens without double counting?
- [ ] Measured token rate and tokens per task?
- [ ] Set up cost estimation by model using a versioned pricing table?
- [ ] Separated streaming TTFT from completion latency?
- [ ] Bounded metric label cardinality?
- [ ] Verified metric names/tags via Actuator and Prometheus exposition?
- [ ] Linked dashboards to traces and deployment/prompt/model versions?
- [ ] Prepared runbooks for token spikes, latency spikes, and provider throttling?

## 29. References

1. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations and Prometheus metrics for ChatClient, ChatModel, token usage, tools, and VectorStore.
2. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registry, Actuator metrics endpoint, Prometheus scrape endpoint, and histogram configuration.
3. [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/): counters, gauges, histograms, and metric types.
4. [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): request counts, in-progress work, failures, latency, and subsystem measurement.
5. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): `_sum`, `_count`, buckets, quantiles, and aggregation.
6. [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timer count, total time, max, percentiles, and histograms.
7. [OpenTelemetry — Semantic Conventions for Generative AI](https://opentelemetry.io/docs/specs/semconv/gen-ai/): attribute names and semantics for model operations, token usage, and providers.

*The PromQL queries, alert thresholds, and model prices in this lesson are illustrative examples. Actual metric and tag names depend on Spring AI, Spring Boot, the registry, and the provider. Before deploying to production, verify series at `/actuator/prometheus`, check token usage coverage, and calibrate thresholds against your system's traffic, SLOs, model pricing, and baseline.*
