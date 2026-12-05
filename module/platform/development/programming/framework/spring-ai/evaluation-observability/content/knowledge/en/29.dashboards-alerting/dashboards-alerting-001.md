# Choosing Metrics for System Health and Answer Quality

## 1. An AI Dashboard Needs to Answer Two Different Questions

A Spring AI application can still return HTTP 200 with no exceptions, yet produce an answer that is wrong, ungrounded, or calls the wrong tool. Conversely, an answer might be very good while the system takes 12 seconds to respond, consumes excessive tokens, or hits the model provider's rate limit.

Therefore, a dashboard that only shows CPU, HTTP status, and latency is not enough to operate an AI application. You need to track two dimensions:

- **System health:** Is the application available to serve requests, is it responding fast or slowly, are there errors or resource bottlenecks, and are operating costs exceeding the budget?
- **Answer quality:** Does the answer match user intent, is it supported by evidence, does it use the right documents and tools, and is it safe and consistent?

These two groups are related, but they do not replace each other. Low latency does not prove an answer is accurate. High factuality on a dataset does not prove production is operating reliably.

This lesson belongs to the **Dashboards and Alerting** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module covers evaluating Spring AI application quality using datasets, relevance and fact-checking criteria, and RAG/tool calling testing; as well as measuring metrics, traces, cost, and latency to find root causes of degradation across prompt, model, and pipeline versions.

After this lesson, you will be able to:

1. Choose service-level indicators (SLIs) for system health.
2. Build answer quality metrics with clear denominators and scopes.
3. Distinguish built-in telemetry from Spring AI from application-defined quality metrics.
4. Design dashboards for ChatClient, ChatModel, RAG, tools, cost, and evaluation.
5. Set alerts based on user impact, SLOs, and error budgets.
6. Detect quality regressions in CI, canary, and production.
7. Trace from an alert to the related trace, dataset case, and prompt/model version.

## 2. Distinguishing Operational Telemetry from Quality Telemetry

A dashboard should categorize data before choosing charts:

| Group | What Does It Measure? | Examples |
|---|---|---|
| System health | Service availability & capacity | Availability, latency, throughput, saturation |
| Model/provider | Model behavior | Model operation duration, provider errors, tokens |
| RAG/retrieval | Retrieval behavior | Vector query latency, document count, recall@k |
| Tool execution | Tool behavior | Tool success rate, duration, argument validation |
| Answer quality | Output quality | Relevance, factuality, groundedness, citation correctness |
| Efficiency/cost | Resources per task | Tokens/turn, cost/successful task, model calls/turn |
| Release health | Changes across versions | Quality pass rate, latency, cost by prompt/model version |

Spring AI provides observations for ChatClient, advisors, ChatModel, EmbeddingModel, ImageModel, VectorStore, and tool calling. They help you see which operation ran, how long it took, and what its tracing context is.

Spring AI also provides Evaluator, RelevancyEvaluator, and FactCheckingEvaluator. However, dataset-level scores, tool correctness, business success rate, and quality SLOs need to be organized into an application evaluation pipeline and application metrics. Do not infer answer quality solely from successful observations.

Documentation: [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/) and [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html).

## 3. Defining SLIs, SLOs, and Error Budgets

Before building a dashboard, define what you are measuring against.

- **SLI (Service Level Indicator):** A measurement representing an aspect of the service, such as the proportion of successful requests or the proportion responding within 3 seconds.
- **SLO (Service Level Objective):** A quantitative target over a time window, such as 99.9% of valid requests succeeding over 30 days.
- **SLA (Service Level Agreement):** A service commitment to customers, usually carrying business or contractual consequences.
- **Error budget:** The allowable proportion of error events within the SLO period.

Operational SLO examples:

| SLI | Example Definition | Illustrative SLO |
|---|---|---:|
| Availability | Proportion of user requests completing successfully | 99.9% / 30 days |
| Latency | Proportion of ChatClient requests completing within 4 seconds | 95% / 30 days |
| Tool reliability | Proportion of tool executions finishing successfully | 99.5% / 30 days |
| Evaluation quality | Proportion of cases passing factuality on a fixed dataset | At least 95% per release |
| Retrieval quality | Recall@5 on a query set with gold documents | At least 90% per release |

The numbers above are only examples to illustrate how targets are written. Actual SLOs must be based on user needs, business risk, baselines, and operating costs.

Do not collapse everything into a single "AI health score". Availability and factuality measure two different kinds of risk; an aggregate score can mask severe degradation in one dimension.

### 3.1. Expressing SLIs as Good Events Over Total Events

Latency SLI example:

\[
LatencySLI =
\frac{\text{Requests completed within threshold}}
{\text{Total valid requests}}
\]

Availability SLI example:

\[
AvailabilitySLI =
\frac{\text{Successful requests}}
{\text{Total valid requests}}
\]

Factuality SLI example:

\[
FactualityPassRate =
\frac{\text{Evaluation cases passing factuality}}
{\text{Validly scored evaluation cases}}
\]

Each ratio needs a clear definition:

- Which requests/cases are included in the denominator?
- Are timeouts, cancellations, and evaluator errors counted as bad events or tracked separately?
- Are user-cancelled requests or invalid inputs excluded?
- Is the data sourced from production, canary, or a fixed dataset?
- Which time window and versions are being compared?

If the denominator changes between versions, the ratio can shift even when actual quality has not changed.

## 4. System Health Metrics: The Four Golden Signals

A practical way to start is tracking the four signal groups:

| Golden signal | Question | Example Metrics |
|---|---|---|
| Latency | How long do users have to wait? | HTTP P95, ChatClient P95, time-to-first-token |
| Traffic | How much load is the system handling? | Requests/s, ChatClient calls/s, model calls/s |
| Errors | How many requests fail to complete properly? | User-visible error ratio, timeout, provider error |
| Saturation | Which resources are nearing capacity? | CPU, heap, thread pool, connection pool, in-flight calls |

For AI, two important dimensions should be added:

- **Cost/usage:** tokens, model operations, tool calls, cost per successful task.
- **Quality:** relevance, factuality, retrieval quality, tool correctness, and human feedback.

A system can experience increasing traffic while the model provider begins returning 429s. A system can have a low error rate while a tool returns empty data and the model still generates an answer. Therefore, monitor the application layer, the model layer, and the business layer together.

## 5. Choosing Latency Metrics Aligned with User Experience

There is no single latency metric that fits every AI application.

| Metric | Start/End | Best Used to Measure |
|---|---|---|
| HTTP server duration | HTTP request received until response returned | Overall API experience |
| ChatClient duration | Start of call()/stream() until invocation completes | Full processing inside ChatClient |
| ChatModel operation duration | A single ChatModel call()/stream() | Provider/model latency |
| Tool duration | Start until tool execution finishes | External tools |
| VectorStore duration | A query/add/upsert/delete operation | Vector store |
| Time to first token (TTFT) | Stream start until first token arrives | Perceived speed of response start |
| Time between tokens | Interval between chunks/tokens | Streaming smoothness |

With ChatClient streaming, users may see the first token fairly early yet wait a long time for the complete answer. Therefore, measure both TTFT and total stream completion time if UX depends on streaming.

Spring AI records a ChatClient observation when calling call() or stream() and measures invocation duration. A ChatModel observation measures the completion time of the call/stream method. If you need TTFT or inter-token latency, add custom instrumentation at the application's stream boundary.

Documentation: [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/).

### 5.1. Do Not Substitute Model Latency for Total Latency

ChatClient duration can include the advisor chain, memory, retrieval, tool loop, post-processing, and multiple model calls. Model duration only measures operations at the ChatModel layer.

If ChatClient P95 increases while model P95 remains stable, investigate RAG, tools, memory, advisors, and service overhead. If model P95 increases, check the provider, token count, rate limits, network, and retry behavior.

Do not sum the durations of ChatClient, advisors, models, and tools into a total latency. Intervals may be nested or execute in parallel.

## 6. Built-in Spring AI Metrics You Can Use Directly

Spring AI 2.1.0 exposes Prometheus metrics for ChatClient, ChatModel, token usage, and VectorStore:

| Metric | Meaning | Dashboard Use |
|---|---|---|
| gen_ai_chat_client_operation_seconds_count | Completed ChatClient operations | ChatClient traffic |
| gen_ai_chat_client_operation_seconds_sum | Total ChatClient operation duration | Mean duration |
| gen_ai_chat_client_operation_seconds_max | Maximum observed duration | High-water mark |
| gen_ai_chat_client_operation_active_count | Currently running ChatClient operations | In-flight load |
| gen_ai_client_operation_seconds_count | Completed model operations | Model call volume |
| gen_ai_client_operation_seconds_sum | Total model operation duration | Mean model duration |
| gen_ai_client_operation_active_count | Currently running model operations | Provider concurrency |
| gen_ai_client_token_usage_total | Tokens reported by the provider | Token usage/cost |
| db_vector_client_operation_seconds_count | Completed VectorStore operations | Retrieval/storage volume |
| db_vector_client_operation_seconds_sum | Total VectorStore operation duration | Mean vector duration |
| db_vector_client_operation_active_count | Currently running VectorStore operations | Vector DB concurrency |

Token usage includes the `gen_ai_token_type` tag with values `input`, `output`, and `total`. When computing totals, sum `input + output` or select `total`—do not add all three together.

The `spring.ai.advisor` and `spring.ai.tool` observations also provide tracing/observation to analyze each advisor and tool. Exported meter/series names depend on the Observation handler, registry, and configuration; verify the actual metric exposition before writing production queries.

Documentation: [Spring AI — Observability, More Metrics Reference](https://docs.spring.io/spring-ai/reference/observability/).

### 6.1. Active Count Differs from Completed Count

- `*_active_count` is a gauge of operations currently running at scrape time.
- `*_seconds_count` is the count of completed operations.
- `*_seconds_sum` is the total duration of those completed operations.

Active count helps visualize concurrency and backlog; it is not the number of new requests over a time window. Do not add active count and completed count into throughput.

## 7. Answer Quality Metrics to Measure

A "correct" answer has multiple dimensions. Depending on the product, you can choose:

| Dimension | Evaluation Question | Suggested Measurement |
|---|---|---|
| Relevance | Does it directly answer what the user asked? | RelevancyEvaluator, human rubric |
| Factuality | Are the claims accurate according to sources? | FactCheckingEvaluator, gold evidence |
| Groundedness | Is the answer supported by the retrieved context? | Claim-to-context checks |
| Completeness | Did it miss important parts of the request? | Rubric against expected points |
| Citation correctness | Do citations exist and support the claims? | Citation validation |
| Retrieval quality | Were relevant documents retrieved? | Recall@k, precision@k, MRR, nDCG |
| Tool selection | Did the model select the right tool? | Expected tool assertions |
| Tool arguments | Do arguments match schema and intent? | Schema/semantic validation |
| Tool outcome | Did the tool return valid data? | Tool success/business assertions |
| Safety/policy | Does it comply with product policies? | Policy tests, moderation, human review |

Do not use a single LLM judge score to represent all dimensions. An answer can be relevant yet ungrounded; retrieval can be good yet misinterpreted by the model; a tool can execute successfully yet be called with the wrong arguments.

## 8. Measuring Relevance and Factuality with Evaluator

Spring AI provides the Evaluator API with two useful evaluators:

- RelevancyEvaluator: compares the user query, response, and retrieved context to evaluate whether the answer fits the question and context.
- FactCheckingEvaluator: checks whether claims in the response are supported by the document/context.

Example workflow in an integration test:

~~~java
ChatResponse chatResponse = chatClient.prompt(question)
    .advisors(ragAdvisor)
    .call()
    .chatResponse();

EvaluationRequest request = new EvaluationRequest(
    question,
    chatResponse.getMetadata()
        .get(RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT),
    chatResponse.getResult().getOutput().getText()
);

EvaluationResponse result = relevancyEvaluator.evaluate(request);

assertThat(result.isPass()).isTrue();
~~~

This is a condensed example from the Spring AI documentation; configure the evaluator and context to fit your application. Evaluation can use a different model from the one generating answers.

Documentation: [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html).

### 8.1. Model-as-Judge Evaluation Requires Controls

LLM judges can also be wrong, biased, or shift when the model or rubric changes. To keep scores meaningful:

1. Create a set of human-labeled cases.
2. Define a clear rubric and pass/fail criteria.
3. Freeze the judge model, prompt, and rubric version during a comparison run.
4. Compare judge results with human labels to measure agreement.
5. Review cases where judges disagree or have low confidence.
6. Do not treat evaluator errors or timeouts as passes.
7. Store evaluation versions and evidence for reproducibility.

If you change the generator model and the judge model at the same time, you cannot tell whether score changes came from generator quality or the judge.

## 9. Quality Metrics for RAG

For RAG, measure retrieval and generation separately.

**Retrieval metrics:**

- Recall@k: how many gold-relevant documents were retrieved in the top-k documents?
- Precision@k: how many documents in the top-k are actually relevant?
- MRR: rank of the first relevant result.
- nDCG@k: ranking quality when relevance has multiple graded levels.
- Context precision/recall: is the context passed to the model focused and covering the required evidence?

**Generation metrics:**

- Relevance: does the answer address the query?
- Groundedness/factuality: are claims supported by the context?
- Citation accuracy: do cited sources support the content?
- Completeness: were any key points omitted?

Example:

| Case | Recall@5 | Relevance | Factuality | Interpretation |
|---|---:|---|---|---|
| Q-01 | 1.00 | Pass | Pass | Both retrieval and generation are good |
| Q-02 | 0.20 | Fail | Pass | Little evidence retrieved; answer is cautious |
| Q-03 | 1.00 | Pass | Fail | Correct documents found, but model misinterpreted them |
| Q-04 | 0.80 | Pass | Pass | Meets criteria, still room to improve retrieval |

Values are illustrative only. Do not use vector store similarity scores as recall or factuality. Similarity is a ranking signal, whereas relevance and factuality require gold labels or appropriate evaluators.

## 10. Quality Metrics for Tool Calling

A tool invocation can succeed technically yet fail functionally. Track at least:

| Metric | Definition |
|---|---|
| Tool selection accuracy | Proportion of times the model picks the expected tool |
| Argument validity | Proportion of arguments valid against schema and semantic constraints |
| Tool execution success rate | Proportion of tool executions completing without error |
| Business outcome success | Proportion of tools returning results meeting business conditions |
| Unnecessary tool calls | Number of redundant tool calls per user turn |
| Tool calls per task | Average tool calls needed to complete a task |
| Authorization rejection | Number of tool calls rejected due to access permissions |

Do not use `spring.ai.tool` execution count as tool correctness. The observation shows that the tool executed, its duration, and metadata; it does not prove the model chose the right tool or arguments.

For tools with side effects, also evaluate idempotency, duplicate execution, and transaction state. Do not put raw arguments or results containing private data into metric labels.

## 11. Measuring Cost and Efficiency per Task

An AI system can improve quality by making more model calls or retrieval queries. The dashboard needs to show whether the added cost delivers value.

Useful metrics:

- Input tokens per user turn.
- Output tokens per user turn.
- Total tokens per successful task.
- Model operations per ChatClient invocation.
- Tool executions per successful task.
- Cost per 1,000 turns.
- Cost per successful task.
- Cache-read token ratio if supported by the provider.
- Cost by model/provider and release.

A conceptual formula:

\[
CostPerSuccessfulTask =
\frac{\text{Total model + tool + retrieval cost}}
{\text{Number of completed tasks meeting criteria}}
\]

Model pricing varies by provider, model, caching, region, and time. Maintain a versioned pricing table with explicit currency. Do not treat token counts as exact cost without applying the right pricing table and billing rules.

Spring AI exposes `gen_ai_client_token_usage_total` for provider-reported token usage. Some providers may not return usage for every operation; missing usage should be recorded separately rather than treated as zero cost.

## 12. Separating Online Evaluation from Offline Evaluation

Not every quality criterion can be scored accurately inline during user-facing requests.

| Evaluation Mode | Data | Timing | Goal |
|---|---|---|---|
| Offline evaluation | Golden dataset, gold documents, expected tool calls | CI, pre-release, nightly | Compare prompt/model/pipeline versions |
| Online sampled evaluation | A sample of production conversations | Post-response, asynchronous | Detect real-world drift |
| Human review | Feedback and selected samples | Scheduled or on disputes | Calibrate judges and rubrics |
| Product feedback | Ratings, corrections, escalations, task completion | Post-interaction | Understand user-perceived outcomes |

Online evaluation using a model judge can consume tokens, increase cost, and add latency if run synchronously. It is usually better to run it asynchronously or via controlled sampling, storing trace/run IDs to correlate results.

Do not place an evaluator on the critical path until you have measured its impact on latency and availability. If an evaluator fails, the user-facing response must still record its own outcome; do not let an evaluator error accidentally turn into a request success or failure.

## 13. Designing Metric Names and Labels for Quality

Spring AI does not automatically generate all business quality metrics. Your application can define custom counters/histograms, for example:

~~~text
app_ai_user_requests_total{route,result}
app_ai_request_duration_seconds (histogram; exports bucket/count/sum)
app_ai_tool_executions_total{tool,result}
app_ai_eval_cases_total{criterion,result,prompt_version}
app_ai_quality_score (histogram of normalized evaluator scores)
app_ai_cost_usd_total{model_family}
~~~

Examples of bounded-cardinality labels:

- route: chat, rag, agent.
- result: good, bad, error, skipped.
- criterion: relevance, factuality, tool_selection, citation.
- model_family: a controlled list of models.
- prompt_version: release versions with a bounded lifecycle.
- tool: tool name from a registered catalog.

Do not use `user_id`, `conversation_id`, `trace_id`, `case_id`, prompt hash, or query text as metric labels. Those values create high cardinality; store them in traces or an evaluation store with proper access controls.

Spring AI classifies low-cardinality keys for inclusion in both metrics and traces, while high-cardinality keys go only to traces. Prompts/completions and tool arguments/results are not exported by default because they may contain sensitive data.

Documentation: [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/).

## 14. Dashboard 1: Overall Health

The first dashboard must answer in seconds: is the system serving users well?

Suggested panels:

| Panel | Metric | Visualization |
|---|---|---|
| Request volume | User requests/s | Time series |
| Availability | Good requests / total requests | Stat + time series |
| Error rate | Bad requests / total requests | Time series |
| ChatClient latency | P50/P95/P99 | Histogram quantile |
| Streaming TTFT | P50/P95 | Time series |
| In-flight operations | Active ChatClient calls | Gauge |
| Saturation | CPU, heap, GC, thread/connection pool | Time series |
| SLO budget | Error budget remaining / burn rate | Stat + time series |

Use colors and states to highlight SLO breaches. Add links from latency and error panels to the trace explorer and log dashboard for investigation.

## 15. Dashboard 2: Models and Providers

The model dashboard helps separate application bugs from provider errors or limits.

| Panel | Metric |
|---|---|
| Model operations/s | ChatModel calls per second |
| Model latency | Mean/P95 by provider/model |
| Provider errors | Error rate, timeouts, 429, 5xx |
| In-flight model calls | Concurrency |
| Tokens | Input/output/total tokens by model |
| Model finish reason | Proportions of stop, length limit, tool calls if instrumented |
| Fallback rate | Proportion routed to fallback model |
| Cost | Estimated cost by model over time |

If provider A is slow while provider B is stable, you may need fallback or routing adjustments. If both are slow simultaneously, check application saturation, network, and request complexity.

## 16. Dashboard 3: RAG and Tools

Separate retrieval and tool execution panels to see which component degrades the pipeline.

**RAG panels:**

- VectorStore query count and latency.
- Query errors/timeouts.
- Documents returned per query.
- Recall@k and precision@k on the evaluation set.
- Context precision/recall.
- Retrieval empty-result rate.
- Index freshness and ingestion lag if an update pipeline exists.

**Tool panels:**

- Tool executions/s by tool.
- Tool success/error rate.
- Tool latency P50/P95.
- Argument validation failures.
- Authorization rejections.
- Duplicate/timeout/retry counts.
- Tool calls per successful task.

Spring AI VectorStore observations record query/add/upsert/delete duration and tracing. Tool observations record the tool name and completion time. Metrics for recall, tool selection, and business outcomes must be evaluated separately by the application.

Documentation: [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/).

## 17. Dashboard 4: Answer Quality

The quality dashboard should show scores by dimension alongside sample size and version.

| Panel | Metric |
|---|---|
| Relevance pass rate | Pass / evaluated cases |
| Factuality pass rate | Claims/cases supported by evidence |
| Groundedness | Proportion of claims supported by context |
| Citation correctness | Proportion of valid citations |
| Retrieval recall@k | On datasets with gold documents |
| Tool selection accuracy | Proportion of correct tool selections |
| Tool argument accuracy | Proportion of valid arguments |
| Human feedback | Helpful/unhelpful or correction rate |
| Evaluation coverage | Scored cases / expected cases |

Always display:

- Number of scored cases.
- Evaluator error/skipped rate.
- Judge model and rubric version.
- Prompt/model/tool-set version.
- Time window when data was collected.

A 100% pass rate on 5 cases does not carry the same confidence as 98% on 5,000 cases. Never hide sample size behind a percentage.

## 18. Dashboard 5: Release Comparison and Cost

Every change to a prompt, model, retriever, or tool definition needs a comparison against the baseline.

| Metric | Baseline | Candidate | Change |
|---|---:|---:|---:|
| Relevance pass rate | 94% | 96% | +2 pp |
| Factuality pass rate | 95% | 92% | -3 pp |
| Tool selection accuracy | 97% | 98% | +1 pp |
| ChatClient P95 | 2.8 s | 3.4 s | +0.6 s |
| Tokens/task | 3,100 | 3,800 | +22.6% |
| Cost/successful task | $0.012 | $0.016 | +33.3% |

Numbers are illustrative only. A candidate might improve relevance while reducing factuality and increasing cost. A good release dashboard must show both quality and efficiency, not just a single aggregate score.

Keep the dataset, judge model, rubric, and evaluation configuration fixed when comparing. If anything changes, document it in the report to avoid misattributing causes.

## 19. Configuring Spring Boot Actuator and Histograms

Spring Boot Actuator provides the Micrometer registry and endpoints for viewing metrics. Example Prometheus and histogram configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus

  metrics:
    tags:
      application: spring-ai-evaluation-observability
    distribution:
      percentiles-histogram:
        gen.ai.chat.client.operation: true
        gen.ai.client.operation: true
        db.vector.client.operation: true

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
    tools:
      observations:
        include-content: false
    vectorstore:
      observations:
        log-query-response: false
~~~

This is an illustrative configuration; verify property prefixes and meter IDs for your project's Spring Boot/Spring AI version. The Prometheus scrape endpoint is typically `/actuator/prometheus` and needs to be exposed. Metrics/Prometheus endpoints should be network-restricted and protected with proper authentication, not left publicly open for debugging convenience.

Documentation: [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).

## 20. PromQL for Operational Metrics

The following queries use Spring AI 2.1.0 Prometheus metric names or application-defined business metrics.

### 20.1. Mean ChatClient Latency

~~~promql
sum(rate(gen_ai_chat_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_chat_client_operation_seconds_count[5m]))
~~~

### 20.2. Mean Model Operation Latency by Provider

~~~promql
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_sum{gen_ai_operation_name="chat"}[5m])
)
/
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_count{gen_ai_operation_name="chat"}[5m])
)
~~~

### 20.3. Mean VectorStore Query Latency

~~~promql
sum by (db_system) (
  rate(db_vector_client_operation_seconds_sum{db_operation_name="query"}[5m])
)
/
sum by (db_system) (
  rate(db_vector_client_operation_seconds_count{db_operation_name="query"}[5m])
)
~~~

### 20.4. P95 ChatClient Latency

Enable histograms for meter ID `gen.ai.chat.client.operation`, then:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(gen_ai_chat_client_operation_seconds_bucket[5m])
  )
)
~~~

### 20.5. Token Usage per Minute by Model and Token Type

~~~promql
sum by (gen_ai_request_model, gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total{gen_ai_token_type!="total"}[5m])
) * 60
~~~

This returns tokens per minute from provider-reported usage. If you need cost, combine usage with a versioned pricing table; do not treat token count as USD.

## 21. PromQL for Application-Defined Quality Metrics

Suppose the application records the counter:

~~~text
app_ai_eval_cases_total{
  criterion="factuality",
  result="pass|fail|error",
  prompt_version="v12"
}
~~~

Factuality pass rate:

~~~promql
sum(rate(app_ai_eval_cases_total{criterion="factuality",result="pass"}[1h]))
/
sum(rate(app_ai_eval_cases_total{criterion="factuality",result=~"pass|fail"}[1h]))
~~~

Evaluator error rate should be monitored separately:

~~~promql
sum(rate(app_ai_eval_cases_total{criterion="factuality",result="error"}[1h]))
/
sum(rate(app_ai_eval_cases_total{criterion="factuality"}[1h]))
~~~

Number of scored cases in one hour:

~~~promql
sum(increase(app_ai_eval_cases_total{criterion="factuality",result=~"pass|fail"}[1h]))
~~~

Do not evaluate pass rates when the sample size is too small. You can trigger quality regression alerts only when the number of valid cases in the window reaches a threshold, such as at least 100 cases. Sample thresholds should be chosen based on variance and desired confidence.

If evaluator errors spike, it could indicate a judge/provider issue or an evaluation pipeline bug. Do not mix evaluator errors with answer failures, since the two events require different responses.

## 22. Alerting on SLOs and Error Budgets

A good alert notifies the on-call engineer when user impact is large enough to warrant action. Prometheus recommends alerting primarily on high-level symptoms, such as request latency and error rate, and then using dashboards to diagnose root causes.

Documentation: [Prometheus — Alerting](https://prometheus.io/docs/practices/alerting/).

Example availability SLO of 99.9% over 30 days:

\[
AllowedErrorRatio = 1 - 0.999 = 0.001
\]

Burn rate is the rate at which the error budget is being consumed relative to the allowed rate. A burn rate of 1 means that if the error rate stays constant, the budget will run out right at the end of the SLO window.

Google SRE recommends multi-window, multi-burn-rate alerts. With a 99.9% SLO, an example fast page level is 14.4x over 1-hour and 5-minute windows; 6x over 6-hour and 30-minute windows is also a common reference page level. Thresholds should be tuned to your traffic and on-call responsibilities.

Documentation: [Google SRE — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).

### 22.1. Example Alert for Fast User-Visible Error Budget Burn

The metric `app_ai_user_requests_total` is an application-defined counter with label `result="good"` or `result="bad"`.

~~~yaml
groups:
  - name: spring-ai-slo
    rules:
      - alert: AiUserRequestErrorBudgetBurnFast
        expr: |
          (
            sum(rate(app_ai_user_requests_total{result="bad"}[1h]))
            /
            sum(rate(app_ai_user_requests_total[1h]))
          ) > (14.4 * 0.001)
          and
          (
            sum(rate(app_ai_user_requests_total{result="bad"}[5m]))
            /
            sum(rate(app_ai_user_requests_total[5m]))
          ) > (14.4 * 0.001)
          and
          sum(increase(app_ai_user_requests_total[5m])) > 100
        for: 2m
        labels:
          severity: page
        annotations:
          summary: "AI user request error budget is burning quickly"
          description: "Check ChatClient traces, provider errors, tools and recent releases."
~~~

This is an illustrative rule for a 99.9% SLO, not a one-size-fits-all configuration. The minimum request condition helps avoid alerts triggered by a few stray requests during low traffic. For very low traffic, use synthetic checks or a separate evaluation strategy.

### 22.2. Alerting on Latency by User Experience

For a latency SLO, count the proportion of requests exceeding the threshold rather than looking solely at a single P95 figure. Suppose the application has histogram `app_ai_request_duration_seconds_bucket`:

~~~promql
sum(rate(app_ai_request_duration_seconds_count[5m]))
~~~

The proportion of requests completing within 4 seconds can be computed from bucket `le="4"`:

~~~promql
sum(rate(app_ai_request_duration_seconds_bucket{le="4"}[5m]))
/
sum(rate(app_ai_request_duration_seconds_count[5m]))
~~~

This metric directly measures the ratio of good latency events. P95 remains useful for inspecting the distribution, while SLO ratios are often more convenient for error budget calculations.

## 23. Quality Regression Alerts Should Differ from Availability Alerts

Quality regressions should generally block releases, notify the development team, or trigger a canary review. They do not necessarily need to page on-call like an outage, especially when scores come from an offline evaluator with delay.

Example quality gate:

~~~text
Dataset: support-questions-v5
Minimum evaluated cases: 500

Factuality pass rate >= 95%
Relevance pass rate >= 94%
Tool selection accuracy >= 97%
Evaluator error rate <= 1%

If any required criterion fails:
  do not promote candidate prompt/model version
  attach failed case IDs and evaluation traces
  require review before rollout
~~~

This is an illustrative release policy. Choose thresholds based on business risk and baseline performance.

If online quality sampling is enabled, you can emit a warning alert when the pass rate drops below threshold over a sufficiently large window. Always include minimum sample size, evaluator health, and judge version. Never page on a handful of samples or when the judge service is failing.

## 24. Classifying Alerts by Action

| Level | Example | Action |
|---|---|---|
| Page | Severe user-visible availability/latency SLO burn | On-call investigates immediately |
| Ticket | Slow but sustained error budget burn | Create remediation work item |
| Warning | Rising provider 429s or vector latency while SLO holds | Monitor and investigate during business hours |
| Release gate | Factuality/relevance/tool correctness fails criteria | Do not promote candidate |
| Quality review | Negative human feedback or rising judge disagreement | Review samples and calibrate rubric |

Avoid creating alerts for every technical metric. For instance, slower vector queries than baseline while ChatClient SLO remains healthy may warrant investigation rather than a page. Every alert must map to a concrete action and link to a dashboard/runbook.

## 25. Runbook When Dashboards Signal Degradation

An investigation workflow can follow this order:

1. **Confirm impact:** Have HTTP/ChatClient availability, latency, traffic, or error rates changed?
2. **Scope the issue:** Does it affect only one route, model, tenant class, or tool, or all traffic?
3. **Compare with releases:** Were there changes to prompts, models, tool sets, RAG index, evaluators, or infrastructure?
4. **Open traces:** Inspect ChatClient, advisors, ChatModel, tools, and VectorStore spans.
5. **Check provider:** Inspect timeouts, 429s, 5xx, model latency, token usage, and fallbacks.
6. **Check retrieval/tools:** Inspect empty retrievals, query latency, tool errors, arguments, and business results.
7. **Check quality:** Inspect relevance, factuality, retrieval recall, tool correctness, and human feedback.
8. **Evaluate cost:** Inspect tokens/task, model operations/task, and cost/successful task.
9. **Choose action:** Roll back, reduce canary traffic, switch provider, fix prompt, update index, or fix tool.
10. **Record findings:** Log trace IDs, case IDs, prompt/model/rubric versions, and the decision made.

An alert should never simply say "AI quality is low". It should specify the criterion, sample size, release version, baseline, and links to the failed cases.

## 26. Cardinality and Data Protection

Metric labels should have a bounded set of values. Avoid labels such as:

- Unbounded user IDs, account IDs, or tenant IDs.
- Conversation IDs, trace IDs, or request IDs.
- Dataset case IDs or tool call IDs.
- Raw prompts, completions, or tool arguments/results.
- Query strings or document contents.

Per-request identifiers belong in traces or an evaluation store with appropriate access controls and retention policies. Spring AI marks conversation IDs, tool lists, and many request details as high-cardinality attributes; they fit traces better than metrics.

Prompts/completions, tool arguments/results, and vector query responses are not exported by default in their respective configurations. Enable them only for a clear debugging need, with redaction, access control, and retention limits.

Documentation: [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/).

## 27. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Dashboarding only CPU and HTTP 200 | Misses incorrect answers | Add quality evaluation |
| Using model latency as user latency | Ignores advisor/tool/RAG overhead | Track ChatClient and HTTP duration |
| Collapsing all quality dimensions into one score | Masks factuality or tool failures | Display each criterion separately |
| Using similarity score as factuality | Misjudges retrieval and answers | Use gold docs, evaluators, and claim checks |
| Relying solely on an LLM judge | Scores can be biased or drift | Calibrate against a human-labeled set |
| Hiding sample size | Small-sample scores get over-interpreted | Always show evaluated count |
| Treating evaluator errors as passes | Quality dashboard looks artificially rosy | Track pass/fail/error/skipped separately |
| Alerting on every model/tool latency | Alert fatigue | Page on user-facing SLOs; use component metrics to diagnose |
| Using conversation ID as a metric label | Cardinality explosion | Use traces or evaluation stores |
| Treating tool execution success as tool correctness | Tool may run with wrong arguments | Evaluate selection, arguments, and business outcomes |
| Comparing releases while changing judge/rubric | Cannot isolate why scores shifted | Freeze evaluation setup or separate experiments |
| Alerting on quality with tiny samples | False positives | Enforce minimum sample size and sufficient window |
| Ignoring cost/task | Optimizing quality blows the budget | Track cost/successful task and tokens/task |
| Missing runbooks | Alerts do not lead to action | Link dashboards, traces, and release metadata |

## 28. Self-Check Exercises

### Exercise 1 — Healthy Service but Wrong Answers

HTTP success rate is 99.99% and ChatClient P95 is 1.2 seconds, but the factuality pass rate drops from 96% to 81%. Which dashboard should you open?

**Answer:** The quality and release comparison dashboards. Inspect failed cases, retrieved context, prompt/model version, and judge/rubric version. HTTP success does not measure factuality.

### Exercise 2 — Slow Model or Slow RAG?

ChatClient P95 increases by 2 seconds while ChatModel P95 stays unchanged. What should you investigate?

**Answer:** Advisors, VectorStore, tools, memory, application queues, and post-processing. ChatClient duration includes many components outside the model.

### Exercise 3 — Rising Similarity Scores

Average vector similarity score rises from 0.72 to 0.84. Can you conclude that retrieval quality improved?

**Answer:** Not yet. You need to evaluate recall@k, precision@k, or ranking metrics on a dataset with gold documents. Similarity score alone does not prove relevance.

### Exercise 4 — 100% Quality Pass Rate

A release has 100% factuality across 4 cases. Should you page when the pass rate drops to 90% over 10 cases in the next hour?

**Answer:** Do not rely solely on percentages. Check sample size, confidence, baseline, and evaluator health. Use a release gate or a warning with an appropriate minimum sample threshold.

### Exercise 5 — Tool Succeeds but Returns Wrong Result

Tool execution success rate is 100%, yet user feedback reports looking up the wrong order. Which metrics need to be added?

**Answer:** Tool argument correctness, authorization scope, business outcome correctness, and tool selection accuracy. Execution success only indicates the tool did not throw an error.

### Exercise 6 — Token Usage Increases After a Prompt Change

Tokens/task increases by 35% and factuality rises by 1 percentage point. Should you keep the new prompt?

**Answer:** Compare cost/successful task, latency, quality per criterion, and business value. Run a canary or experiment using the same dataset/judge/rubric before deciding.

### Exercise 7 — Provider 429s Increasing

Model 429 errors increase, yet ChatClient availability stays within SLO thanks to fallback. What should you do?

**Answer:** Create a warning for provider saturation/rate limits, and track fallback rate and cost. Page only if user-facing SLOs or business risks are impacted; simultaneously inspect capacity/quota and routing.

### Exercise 8 — Quality Alert with No Samples

The dashboard shows a 0% factuality pass rate, but there was only one evaluator error and zero scored cases. Is this a regression?

**Answer:** There is insufficient data to conclude that. This could be an evaluator outage or a zero denominator. Track evaluator errors/coverage separately and compute pass rates only over validly scored cases.

## 29. Production Dashboard Pre-Launch Checklist

- [ ] Defined SLIs/SLOs for user-layer availability and latency?
- [ ] Defined which requests count as good/bad events?
- [ ] Included traffic, error rate, latency, and saturation?
- [ ] Included ChatClient, ChatModel, tool, and VectorStore observations?
- [ ] Included TTFT if the application uses streaming?
- [ ] Included token usage and cost per successful task?
- [ ] Included relevance, factuality, groundedness, and retrieval quality?
- [ ] Included tool selection, argument validity, and business outcome?
- [ ] Included evaluator health, sample size, and human calibration?
- [ ] Release dashboard includes prompt/model/tool-set/rubric versions?
- [ ] Metric labels have bounded cardinality?
- [ ] Prompts, completions, tool content, and user identifiers are protected?
- [ ] Alerts prioritize user-visible symptoms and error budget burn?
- [ ] Quality regressions have release gates or canary reviews?
- [ ] Every alert has a runbook and links to dashboards/traces/cases?
- [ ] Verified queries against the registry's actual metric exposition?

## 30. References

1. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient, advisors, ChatModel, tools, VectorStore observations, and Prometheus metrics.
2. [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): Evaluator, RelevancyEvaluator, FactCheckingEvaluator, and integration testing.
3. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registry, Actuator metrics/Prometheus endpoints, histograms, and custom tags.
4. [Prometheus — Alerting](https://prometheus.io/docs/practices/alerting/): alerting on user-visible symptoms, reducing alert noise, and linking to dashboards.
5. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histograms, quantiles, and aggregation across instances.
6. [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): error budgets, burn rates, and multi-window alerting.
7. [OpenTelemetry — Signals](https://opentelemetry.io/docs/concepts/signals/): distinguishing metrics, traces, logs, and context propagation.

*The SLO thresholds, quality gates, PromQL queries, and dashboard panels in this lesson are design templates. Calibrate them to your actual traffic, business risk, providers, datasets, judge models, and releases. Dashboards must be tested with real data and runbooks must be rehearsed before serving as the basis for on-call operations.*
