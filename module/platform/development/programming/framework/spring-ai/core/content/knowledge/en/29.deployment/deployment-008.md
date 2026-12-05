# Monitoring Quality, Cost, and Errors After Deployment

## Learning Objectives

After this lesson, you will be able to:

- Identify the metrics to track after deploying a Spring AI feature to staging or production.
- Evaluate output quality using benchmark datasets, business checks, and user signals.
- Track token usage, model cost, retry cost, and cost per tenant or task.
- Measure latency, throughput, availability, timeouts, rate limits, and provider errors.
- Collect observability data using Spring Boot Actuator, Micrometer, and `ChatResponse` metadata.
- Compare a new release against a baseline using canary rollouts and promote/rollback criteria.
- Configure thresholded alerts, avoid alert noise, and protect sensitive data in telemetry.
- Build runbooks to investigate quality, cost, or reliability incidents after deployment.

## Why Monitor After Deployment?

An application can build cleanly, start up, and pass integration tests yet still perform poorly under real traffic. The model may answer incorrectly for real user phrasing, the provider may experience higher latency during peak hours, token usage may exceed projections, or retries may rapidly inflate costs.

With Spring AI, outputs depend on multiple components: provider/model, prompt, model options, tool definitions, RAG data, output schema, and post-processing logic. A small change in any component can impact quality or cost.

Post-deployment checks must answer three groups of questions:

- **Quality:** does the feature solve the task accurately, comply with policy, and produce usable output?
- **Cost:** how much does each task cost, what drives the cost, and is usage within budget?
- **Reliability:** do requests complete on time, do errors come from the application or the provider, and how does the system recover?

Do not monitor application uptime alone. An endpoint can return HTTP 200 while the model repeatedly generates incorrect, ungrounded, or schema-invalid content. Conversely, some requests may fail due to invalid input without indicating a provider outage. Both technical signals and business outcomes must be measured.

## Building an Operational Metric Suite

An initial metric suite can be organized into four categories:

| Category | Representative metrics | Question to answer |
|---|---|---|
| Quality | Task success, groundedness, schema validity, refusal correctness, user feedback. | Does the model produce useful and safe outputs? |
| Cost | Input/output tokens, cost per request, cost per successful task, retry cost. | Which tasks are expensive and is cost spiking abnormally? |
| Performance | p50/p95/p99 latency, time to first token, throughput, queue time. | How long do users wait and what load can the system sustain? |
| Reliability | Error rate, timeouts, rate limits, retries, fallbacks, cancellations. | Where do requests fail and how does the system recover? |

Metrics should carry appropriate breakdown dimensions such as task, provider, model, release, and environment. Avoid putting prompts, raw user IDs, conversation IDs, or document contents into metric labels because that leaks data and creates very high cardinality.

## Defining SLIs and SLOs for AI Features

An SLI (Service Level Indicator) measures user experience or reliability. An SLO (Service Level Objective) is the target set for that indicator over a time window.

For example, a customer support feature might define:

- Percentage of valid requests receiving a complete response within 10 seconds.
- System/provider error rate below a threshold over 7 days.
- Percentage of structured outputs passing validation.
- Percentage of answers supported by sources in evaluation suites or review workflows.
- Median and p95 cost per successful task.

Targets must be grounded in product needs and measured data. Do not pick a single latency SLO across every task: short chat, long-document processing, and speech generation have different characteristics.

Separate user errors from service errors. For instance, a request rejected for missing a required field can count toward an input validation metric, but should not automatically count as a provider availability failure.

## Evaluating Output Quality

### Using Versioned Evaluation Datasets

Before releasing, prepare an evaluation dataset representative of the task. Each sample should include:

- Input authorized for evaluation use.
- Context or reference documents if using RAG.
- Expected output, acceptance criteria, or grading rubric.
- Edge-case labels: missing data, ambiguity, prompt injection, other languages, or malformed inputs.
- Versions of the dataset, prompt, model profile, and output schema.

Do not pick only easy examples. Evaluation sets should reflect how real users ask questions—how they make typos, use abbreviations, mix languages, or omit details.

### Choosing Metrics by Task Type

| Task | Appropriate evaluation approach |
|---|---|
| Classification | Accuracy, precision, recall, F1, and confusion matrix. |
| Data extraction | Valid parse rate, exact match, or field-level precision/recall. |
| Summarization | Key-point coverage, factual accuracy, no unsupported claims. |
| RAG question answering | Retrieval recall@k, groundedness, citation correctness, and answer relevance. |
| Structured output | Schema validity, business validation, and valid field rate. |
| Tool calling | Tool selection accuracy, argument validity, authorization outcomes, and side-effect correctness. |
| Speech/transcription | Word error rate or equivalent metric, plus checks on proper nouns and domain terms. |

A single metric is rarely enough. For example, parseable JSON does not guarantee the values inside are accurate; an answer with citations does not guarantee the citations actually support the conclusion.

### Manual Review and Model-Based Grading

Human review is essential for high-risk tasks or criteria hard to automate. Graders or LLM-as-a-judge can screen large volumes, provided you:

- Build a clear rubric kept constant across releases.
- Measure grader agreement against human reviewers.
- Check bias across languages, topics, and input cohorts.
- Never use the same model as the sole source of truth for itself.
- Retain samples for re-review whenever automated metrics shift unexpectedly.

Do not treat judge scores as absolute proof. Combine multiple signals and perform strategic human spot checks.

## Monitoring Quality Online

Offline evaluation cannot cover every production input. After deployment, combine online signals:

- Rate at which users accept answers without edits.
- Rate of regenerations, follow-up clarifications, or human-agent handoffs.
- Rate of structured outputs rejected by validation.
- Rate at which RAG fails to retrieve relevant sources.
- Rate of responses flagged as wrong, unhelpful, or policy-violating.
- Rate of tool calls rejected by the backend for permissions or invalid arguments.
- Results from periodic human sample audits.

User feedback can be biased: users often respond only when something goes wrong or when they are delighted. Treat feedback as a signal, not a perfectly representative sample.

Do not ask users to include sensitive data in feedback. When storing answers or prompts for review, enforce explicit purpose, access controls, and retention limits.

## Tracking Models, Prompts, and Releases

Every metric should link back to the release that served the request. Record metadata:

- `releaseId` of the AI release.
- Provider and model ID; model revision/deployment if supplied by the provider.
- Prompt version and digest.
- Options profile/version.
- Toolset and output schema versions.
- Retrieval/index version if using RAG.
- Environment and route (primary/fallback/canary).

Never put full prompts or user data into metric labels. Attach release IDs to traces/spans or access-controlled logs. A request should lock its release at the start so steps in the same workflow do not accidentally switch configurations mid-flight.

## Measuring Token Usage and Cost

### Reading Usage from ChatResponse

For adapters that supply usage metadata, Spring AI allows reading usage from `ChatResponse`:

```java
ChatResponse response = chatClient.prompt()
    .user(question)
    .call()
    .chatResponse();

String answer = response.getResult().getOutput().getText();
var metadata = response.getMetadata();
var usage = metadata.getUsage();

if (usage != null) {
    Integer inputTokens = usage.getPromptTokens();
    Integer outputTokens = usage.getCompletionTokens();
    Integer totalTokens = usage.getTotalTokens();
}
```

This is the common access pattern in Spring AI versions with `ChatResponseMetadata` and `Usage`; numeric types, nullability, and support depend on the version/adapter. Some providers omit full usage or calculate it differently. Never substitute `0` for missing values without recording that metadata was absent.

With streaming, usage may arrive only in the final chunk or may not be exposed by the adapter/provider identically to complete responses. Verify the provider contract and avoid double-counting usage if terminal metadata is re-emitted across multiple events.

### Estimating Cost

When pricing is specified per million tokens, you can estimate:

\[
Cost = \frac{InputTokens \times InputRate + OutputTokens \times OutputRate}{1{,}000{,}000}
\]

Where `InputRate` and `OutputRate` are the per-million-token prices for the model at the time of calculation. Actual formulas may need to account for cached input tokens, reasoning tokens, image/audio units, batch discounts, regions, or other provider charges.

Never hardcode pricing in business code. Version pricing tables with effective dates so historical costs can be reconciled. List prices can change; estimates derived from token usage do not replace provider invoices.

### Measuring Cost per Business Unit

Cost per request is insufficient for comparing different workflows. Track:

- Cost per request.
- Cost per successful task.
- Cost per processed document/page/audio minute.
- Cost by tenant or product feature.
- Cost incurred by retries/fallbacks.
- Percentage of requests exceeding budgets or token limits.

For example, model A may look cheaper per request yet require more calls or produce higher output-validation failures. Cost per completed task usually reflects efficiency better.

## Managing Budgets and Cost Limits

Set layered limits:

- Max input/output tokens per request.
- Cap on model calls within a single workflow.
- Cap on retries and provider fallbacks.
- Quotas by user/tenant and task.
- Daily/monthly budgets or per-release budgets.
- Concurrency limits to curb usage bursts.
- Alert thresholds when projected spend exceeds baseline.

When approaching a budget, the system can shorten context, select a cheaper model profile if policy permits, move long tasks to background jobs, or reject new requests with an appropriate message. Never automatically downgrade a model mid-workflow if doing so drops a required capability or violates data policies.

For multi-step workflows, record usage for every model call. A job's total usage is the sum of all attempts actually sent, including timed-out attempts the provider may have processed. Never count only tokens from the final response.

## Tracking Latency and Throughput

Measure latency by stage:

\[
T_{total}=T_{queue}+T_{preprocess}+T_{provider}+T_{postprocess}+T_{delivery}
\]

Recommended indicators:

- **Queue time:** wait time before a worker begins processing.
- **Time to first token (TTFT):** time to the first chunk when streaming.
- **Provider latency:** duration of the provider call.
- **End-to-end latency:** from receiving the request to delivering the complete result.
- **Throughput:** requests or tasks completed per unit of time.
- **Concurrency:** in-flight requests/jobs running simultaneously.
- **Cancellation rate:** percentage of requests canceled before completion.

Track p50, p95, and p99 instead of looking only at averages. A handful of very slow requests can hide inside an average. Break down metrics by task and model profile because summarizing a long document cannot be compared directly to short chat.

For streaming, TTFT matters for perceived initial responsiveness but does not replace total latency. A stream can start fast yet stall or take a long time to finish.

## Classifying Errors After Deployment

Do not lump every error into a single `ai_error_total`. Classify by source and recoverability:

| Group | Examples | Handling approach |
|---|---|---|
| Input validation | Empty payload, invalid file format, over limit. | Return an appropriate 4xx; do not retry the provider. |
| Authentication/authorization | Wrong API key, unauthorized user. | Fix credentials or permissions; do not retry blindly. |
| Rate limit/quota | Provider returns 429 or quota exceeded. | Track quota, apply backoff, and cap concurrency. |
| Provider/server | 5xx errors or service unavailable. | Bounded retry/failover per policy. |
| Network/timeout | DNS, TLS, connection reset, or request timeout. | Distinguish uncertain outcome from definite failure. |
| Capability mismatch | Model lacks tool, modality, or response format support. | Route appropriately or return a configuration error. |
| Output validation | Invalid JSON schema or invalid business fields. | Record quality failure; do not assume a provider outage. |
| Business failure | Insufficient data, operation denied. | Return a clear business status. |
| Cancellation | Client or user requested cancellation. | Record cancellation; do not count as a provider failure. |

Record normalized provider error codes and exception categories. Avoid classifying solely by message strings since wording can change.

## Retries, Fallbacks, and Post-Incident Cost

Retries and failover improve availability but raise cost and latency. Post-deployment, track:

- Attempts per request/job.
- Retry rate by error category.
- Fallback rate by provider/model.
- Estimated cost of timed-out or lost-response attempts.
- Success rate after retry.
- Requests halted due to deadline or budget exhaustion.

A timeout after sending a request does not prove the provider never processed it. Unless the provider supports lookup or generation idempotency, the attempt may still be billed even if the application never received the response. Record an `UNKNOWN` outcome when necessary and never retry infinitely.

If fallback rates spike suddenly, investigate the primary provider, quotas, DNS, network, or timeout settings. Never simply bump retry counts, as that can trigger a retry storm.

## Integrating Observability with Spring Boot Actuator and Micrometer

Spring Boot Actuator provides operational endpoints; Micrometer provides metric abstractions for exporting data to monitoring systems.

Typical dependencies include Actuator and a registry matching your organization's observability stack. Example configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when_authorized
```

Endpoint names and exposure depend on the registry dependencies. Never expose metrics endpoints or detailed health info publicly without authentication/network controls. For Prometheus, include the corresponding registry and configure scraping in your monitoring system.

### Creating Application Metrics

Example using `MeterRegistry` to record request counts and duration:

```java
@Component
public class AiRequestMetrics {

    private final Counter completed;
    private final Counter failed;
    private final Timer latency;

    public AiRequestMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("app.ai.requests")
            .tag("outcome", "success")
            .register(registry);
        this.failed = Counter.builder("app.ai.requests")
            .tag("outcome", "failure")
            .register(registry);
        this.latency = Timer.builder("app.ai.request.duration")
            .publishPercentileHistogram()
            .register(registry);
    }

    public void recordSuccess() {
        completed.increment();
    }

    public void recordFailure() {
        failed.increment();
    }

    public Timer latency() {
        return latency;
    }
}
```

This is a minimal metric example. In production, use low-cardinality tags such as task, provider, model profile, release channel, and outcome. Never tag by prompt, request ID, conversation ID, or raw user ID. Use `Timer.Sample` or `Timer.record(...)` around the execution block to measure actual duration; ensure metrics record across success, error, and cancellation paths.

### Spring AI Observations

Spring AI integrates observations for abstractions such as `ChatClient` and models depending on version and adapter. When observations and tracing are configured properly, the application can capture operation, model, usage, and latency details.

Check the documentation for your Spring AI release to confirm observation conventions and supported properties. Never assume every provider returns full token usage or that all prompt contents are traced. Avoid enabling prompt/response inclusion options in production if data may contain PII, secrets, or internal content.

Use observations to link spans across the flow:

```text
HTTP request
  └─ AI application operation
       ├─ retrieval
       ├─ ChatClient / ChatModel call
       ├─ output validation
       └─ result persistence
```

Trace IDs let you separate retrieval time, provider call time, and post-processing time without logging full user contents.

## Designing Dashboards

A useful operational dashboard should include these sections:

### Quality

- Task success and output validation rates.
- Negative feedback, regenerations, and human handoffs.
- Retrieval zero-result rate and groundedness samples.
- Evaluation scores by release.

### Cost

- Input/output tokens by provider/model.
- Estimated cost by task and pseudonymized tenant.
- Cost per successful task.
- Retry/fallback usage and budget consumption.

### Performance

- Request rate and active concurrency.
- p50/p95/p99 latency.
- TTFT and total duration for streaming.
- Queue depth and queue wait for background jobs.

### Reliability

- Error rates by category.
- Timeouts, 429s, 5xxs, and authentication failures.
- Retry/fallback rates.
- Circuit breaker state and cancellations.

Support filtering by environment, task, provider, model profile, and release. Do not build dashboards displaying prompt or response contents to every operator without proper authorization.

## Canary Rollouts and Baseline Comparisons

When deploying a new model or prompt, keep the baseline for comparison. Canaries should monitor at least these areas:

- Task quality and schema validity.
- p95/p99 latency.
- Cost per successful task.
- Error, timeout, and retry rates.
- User feedback and human escalation rates.

Never promote solely because latency improved if quality or groundedness dropped. Conversely, never roll back over a few random output differences; use an adequate sample size, defined criteria, and an appropriate observation window.

Define guardrails before rollout:

- No significant rise in output schema errors.
- No quality drop below the acceptance threshold.
- Cost stays within budget.
- p95 latency stays within product limits.
- Zero access-control errors or data leaks.

Thresholds must be tuned per use case. Any sign of cross-tenant leakage or secret exposure must be treated immediately as a security incident without waiting for statistical sample sizes.

## Actionable Alerting

Alerts should tie to impact and remediation steps rather than merely firing on slight metric fluctuations.

Example alerts:

| Condition | Meaning | First action |
|---|---|---|
| Provider 5xx spikes rapidly | Provider or network may be having an outage. | Check provider status, network, and fallback policy. |
| 429s rise continuously | Quota or concurrency limits exceeded. | Check quotas, request rate, and retry behavior. |
| Cost per task exceeds budget | Prompts/context grew, model profile or retries changed. | Analyze usage by task and release. |
| Output validation drops | Prompt/model/schema drifted out of alignment. | Pause rollout and inspect error samples. |
| p95 latency breaches SLO | Provider is slow, queues backed up, or preprocessing stalled. | Break down per-stage latency and check concurrency. |
| Fallback rate rises | Primary provider or route is unstable. | Check circuit breaker, primary errors, and fallback load. |
| Cross-tenant access detected | Risk of data leakage. | Block the affected access path and trigger incident response. |

Combine rate and duration. A single error rarely warrants paging; a sustained high error rate does. For security incidents or severe budget overruns, use immediate alerts per organizational policy.

## Post-Deployment Investigation Workflow

When a metric anomalies occurs, follow this sequence:

1. Identify when it started and which release/model/prompt changed recently.
2. Scope the impact: task, tenant, provider, region, or input type.
3. Inspect request rate, concurrency, queue depth, and per-stage latency.
4. Classify errors: validation, auth, rate limit, provider, network, output, or business.
5. Inspect token usage and retries/fallbacks to locate cost drivers.
6. Pull an authorized sample of requests using request ID/trace ID for tracing.
7. Compare outputs against the baseline and evaluation dataset.
8. Decide whether to throttle traffic, toggle a feature flag, reroute, or roll back the release.
9. Document impact, root cause, mitigation, and follow-up actions.

Never start by enabling full prompt/response logging in production. Inspect metadata and traces first; inspect raw content only with authorization, purpose, and proper data protection controls.

## Runbooks for Common Incidents

### Sudden Cost Spike

- Compare input/output tokens by task, model, and release.
- Check whether prompts/context grew or RAG returned too many chunks.
- Check retries, fallbacks, and duplicate jobs.
- Check whether the model profile or pricing table changed.
- Apply token limits, quotas, or lower concurrency if necessary.

### Drop in Answer Quality

- Compare prompt digest, model revision, and options against the baseline.
- Check retrieval top-k, index freshness, chunking, and ACL filters.
- Inspect authorized output samples and classify failure modes.
- Re-run the evaluation dataset on the current release and prior release.
- Roll back the canary or switch the active release if guardrails are breached.

### Rising Timeouts or Rate Limits

- Separate queue time from provider latency.
- Check concurrency, request rate, quotas, and `Retry-After`.
- Verify whether circuit breakers/fallbacks are behaving as designed.
- Check for retry storms and overall deadlines.
- Shed load or fail over to an approved provider per policy.

### Structured Output Failures

- Check schema version, prompt version, and response format.
- Check finish reasons and token limits; output may be truncated at the cap.
- Group parse errors and field validation failures by pattern.
- Never feed schema-invalid output into side effects.
- Roll back the prompt/schema/model if errors started after a new release.

## Protecting Data in Telemetry

Prompts, transcripts, RAG documents, outputs, and tool arguments may contain sensitive data. Observability must not become a new leak vector.

Principles:

- Never log API keys, authorization headers, tokens, or signed URLs.
- Never log full prompts/responses by default.
- Use pseudonymized tenant/user IDs when breakdown analysis is required.
- Never place user content into metric labels.
- Enforce access control on dashboards, trace viewers, and log search.
- Set retention periods by data type and operational purpose.
- Audit access to sensitive sample data.
- Mask or redact data before shipping telemetry to external systems.

If saving output samples for evaluation, use an authorized dataset, strip unnecessary fields, and enforce deletion timelines. Never use production logs as a training/evaluation dataset by default.

## Testing Observability

Before releasing, verify:

1. Both successes and failures emit the expected metrics.
2. Latency is recorded even on exceptions or cancellations.
3. Usage metadata is read when provided by the adapter and marked missing when absent.
4. Retries and fallbacks are recorded as distinct attempts.
5. Release ID, provider, and model profile are traceable across logs/traces.
6. Metric labels contain no raw user IDs or prompt content.
7. Actuator endpoints are secured and exposed only per environment.
8. Dashboards distinguish tasks and providers.
9. Alerts have linked runbooks and appropriate recipients.
10. Canaries have clear baselines and rollback criteria.

Use a mock provider to emit responses with usage, responses missing usage, timeouts, 429s, and 5xxs. Instrumentation tests do not need to call a real model on every build.

## Common Mistakes

| Symptom | Possible cause | Fix |
|---|---|---|
| Dashboard shows only HTTP status | AI-layer quality and usage are unmeasured. | Add task outcomes, schema validity, tokens, and provider metadata. |
| Actual bill exceeds dashboard estimates | Missed retries/timeouts or incomplete usage metadata. | Record every attempt and reconcile against provider billing. |
| Average latency looks good, yet users complain of slowness | High p95/p99 tail latency. | Track percentiles and split latency by stage. |
| New model returns valid responses with low quality | Measuring only schema parsing, not correctness/groundedness. | Add task evaluations and human sample reviews. |
| Too many alerts | Thresholds lack time windows or fail to separate input errors. | Use rate, duration, severity, and error classification. |
| Traces contain sensitive prompts | Enabled prompt/response inclusion or body logging. | Disable content capture, redact, and restrict access. |
| Cannot identify which release caused errors | Missing model/prompt/options version metadata. | Attach release ID and model profile to every request. |
| Canary misses regressions | Sample too small or lacks a representative baseline. | Use evaluation datasets and promote/rollback thresholds. |

## Post-Deployment Checklist

- [ ] Dedicated SLIs/SLOs defined per AI task type.
- [ ] Versioned evaluation datasets and baselines in place.
- [ ] Quality, groundedness, and schema validity tracked.
- [ ] Model/provider, prompt version, and release ID recorded.
- [ ] Usage metadata read when present and flagged when missing.
- [ ] Cost per request and cost per successful task calculated.
- [ ] Retries/fallbacks tracked as separate attempts.
- [ ] p50/p95/p99 latency, TTFT, and queue time measured where relevant.
- [ ] Errors classified across input, auth, quota, provider, network, and output.
- [ ] Dashboards, alerts, and runbooks configured.
- [ ] Canary guardrails and rollback plan ready.
- [ ] Actuator, metrics, and tracing secured.
- [ ] Prompts, responses, and secrets not logged by default.
- [ ] Tests exist for instrumentation and provider error scenarios.

## Key Takeaways

- Post-deployment monitoring must cover quality, cost, performance, and reliability; uptime alone is insufficient.
- Use versioned evaluation datasets and task-appropriate metrics; combine automation, human review, and user signals.
- Read token usage from `ChatResponse` when supplied by the adapter, without assuming every provider returns complete metadata.
- Calculate cost by model, token type, and versioned pricing tables; reconcile against actual billing.
- Measure latency by stage and percentiles, not averages alone.
- Classify errors so input or authentication failures are not retried as transient provider errors.
- Track retries/fallbacks separately since they affect latency and cost.
- Use Actuator, Micrometer, and Spring AI observations per version; secure endpoints and telemetry.
- Canaries require a baseline and guardrails across quality, cost, latency, reliability, and security.
- Never let prompts, responses, secrets, or personal data leak through logs, traces, metrics, or dashboards.
