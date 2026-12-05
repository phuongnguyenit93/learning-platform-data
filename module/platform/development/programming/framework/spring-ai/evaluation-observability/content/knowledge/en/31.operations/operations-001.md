# Managing Exporter, Judge, and Sampling Configurations by Environment

## 1. Why Configure Observability by Environment?

A Spring AI application can run on a developer's machine, in CI, in staging, and in production. The same RAG flow serves a different purpose in each environment:

- **Local/dev:** needs to see nearly all traces to find bugs quickly; can run evaluators on mock data.
- **CI/test:** needs reproducible results on a standard dataset, independent of random sampling.
- **Staging:** needs to verify exporters, the judge model, access permissions, load, and cost before release.
- **Production:** needs sufficient telemetry for operations, while controlling cost, exporter load, cardinality, and sensitive data.

If a single configuration is used everywhere, dev might capture only 10% of traces and make bugs hard to reproduce; production might send 100% of traces and overload the backend; the judge model might be called on every request and drive up cost; or the evaluator might share the same model that generates answers, making it hard to separate costs and introducing biased evaluation.

The lesson **“Managing Exporter, Judge, and Sampling Configurations by Environment”** belongs to the **Operations** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. This module focuses on evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and testing RAG/tool calling flows; while also measuring metrics, traces, cost, and latency to identify root causes of regressions across prompt, model, and pipeline versions.

**Objectives:** configure metrics/traces exporters separately, choose a judge model for evaluators, distinguish between sampling types, use environment profiles safely, and verify that telemetry actually reaches the backend.

## 2. Three Commonly Confused Types of Sampling

The term “sampling” appears at multiple layers, but the three concepts below have different goals:

| Sampling Type | What Is Sampled? | Configuration / Location | Primary Impact |
| --- | --- | --- | --- |
| **Trace sampling** | Which requests/traces are retained and exported to the tracing backend | Spring Boot tracing sampler or collector | Cost and volume of stored traces |
| **Evaluation sampling** | Which outputs are sent to the judge model for evaluation | Application logic, dataset runner, or policy | Evaluation cost and quality coverage |
| **Model generation sampling** | How the next token is selected when the model generates content | temperature, top_p, top_k depending on the model | Diversity and randomness of the answer |

For example, production keeps 5% of traces, yet the evaluator can still evaluate 10% of outputs. Model generation having a temperature of 0.2 is a separate setting and does not mean the application only processes 20% of requests.

**Do not use a single rate for all three layers.** Trace sampling is not evaluation sampling; changing temperature does not reduce the number of requests sent to the judge; reducing the evaluator sample rate does not automatically reduce the number of traces.

### Metrics Are Not Reduced by Trace Sampling

Spring Boot uses Micrometer Observation to produce metrics and traces. When a trace is not sampled, the metric handler can still record the observation according to the registry configuration; the trace sampler decides whether to export spans, not a global filter to drop all metrics.

Therefore, you can have a `gen_ai.client.operation` metric recording the total number of completed operations, while only a fraction of traces are stored, a fraction of outputs are sent to the evaluator, and each time the evaluator calls the judge model it creates a separate model operation.

When reading a dashboard, examine each pipeline and its denominator.

## 3. The Big Picture: Model, Evaluator, and Exporter

A RAG request may pass through a ChatModel to generate an answer, and then a RelevancyEvaluator or FactCheckingEvaluator uses another ChatModel to evaluate it. Both models incur cost and latency.

```mermaid
flowchart TD
    U["Request"] --> G["Generation ChatModel"]
    G --> A["Answer + retrieved context"]
    A --> P{"Evaluation policy"}
    P -->|"Sampled / critical case"| E["Evaluator"]
    P -->|"Skipped"| R["Return answer"]
    E --> J["Judge ChatModel"]
    J --> V["EvaluationResponse"]
    V --> R
    G --> O["Micrometer ObservationRegistry"]
    J --> O
    E --> O
    O --> M["MeterRegistry"]
    O --> T["Tracing bridge"]
    M --> ME["Metrics exporter"]
    T --> TE["Trace exporter"]
    ME --> MB["Prometheus / OTLP / SaaS"]
    TE --> TB["OTLP Collector / Zipkin"]
```

Keep the following pieces of information separate:

- generation model: the model that generates content;
- judge model: the model that scores/evaluates;
- evaluator: the check type such as relevance or fact checking;
- environment: local, test, staging, or production;
- trace ID: links spans within a request;
- evaluation status: passed, failed, skipped, or error.

Do not put prompts, transcripts, user IDs, or trace IDs into metric labels. Detailed identifiers belong in access-controlled logs or traces.

## 4. What Is an Exporter and What Export Paths Exist?

Micrometer is a facade for metrics. A MeterRegistry receives meters from the application; the specific exporter/registry determines how data is sent to the monitoring system.

| Data Type | Common Export Path | Delivery Model |
| --- | --- | --- |
| Metrics | Prometheus registry | Prometheus scrapes the application's endpoint |
| Metrics | OTLP registry/exporter | Application pushes periodically to a collector |
| Metrics | Datadog, New Relic, Dynatrace... | Corresponding registry pushes per configuration |
| Traces | OpenTelemetry + OTLP | Application exports spans to a collector |
| Traces | Brave + Zipkin | Application exports spans to Zipkin |
| Logs | Logging backend/OTLP logs if configured | Depends on the logging pipeline |

**The metrics exporter and trace exporter are two separate configurations.** Having Prometheus does not automatically give you distributed tracing. Having an OTLP trace exporter also does not guarantee metrics are sent to the same endpoint unless a metrics registry is configured.

Spring Boot auto-configures a composite MeterRegistry based on the registries on the classpath. If multiple registries are added, a single meter may be sent to multiple backends. Intentionally choose the desired architecture and avoid unintended duplicate exports.

## 5. Dependencies and Versions Must Match

Common components:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <!-- Needed only if using Prometheus scrape -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

For tracing, Spring Boot supports OpenTelemetry/OTLP or Brave/Zipkin via the appropriate starters and dependencies. Starter, bridge, and exporter names differ by Spring Boot major version; use dependency management/BOM matching your running version, and do not mix Boot 3 and Boot 4 examples.

Current Spring Boot 4.x documentation uses the OpenTelemetry starter and exporter properties under the `management.opentelemetry` namespace; older branches may use `micrometer-tracing-bridge-otel` together with an OTLP exporter. **Do not copy properties from another version's documentation without checking the application's configuration metadata.**

## 6. Configuring the Prometheus Exporter for Metrics

Prometheus uses a pull model: Prometheus periodically scrapes each instance's endpoint. Spring Boot exposes the `/actuator/prometheus` endpoint when a Prometheus registry is present.

Example `application.properties`:

```properties
management.endpoints.web.exposure.include=health,info,prometheus

management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
management.metrics.distribution.percentiles-histogram.db.vector.client.operation=true
```

Example scrape configuration in `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: spring-ai-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - app-host-1:8080
          - app-host-2:8080
```

Key points to remember:

- The Prometheus endpoint is not necessarily exposed by default; it must be enabled explicitly.
- Expose the endpoint only over a management network or behind appropriate authentication.
- Histograms allow the backend to compute aggregatable percentiles; not every timer has buckets unless configured.
- Micrometer metric names can be converted to Prometheus names with underscores and suffixes.
- Use the Spring-managed MeterRegistry to register meters and apply filters/customizers.

Prometheus is a good fit when you want the backend to pull scrapes and retain control over retention, recording rules, and alerting. For short-lived jobs or batches that finish before the next scrape, consider Pushgateway or another export mechanism.

## 7. Configuring the OTLP Exporter for Metrics and Traces

OTLP is the protocol for exchanging telemetry between applications and collectors/backends. A deployment can use the same collector, but the endpoint and properties for each signal must be clear.

Example following current Spring Boot 4.x configuration, OTLP metrics:

```properties
management.otlp.metrics.export.url=https://otel-collector.example:4318/v1/metrics
management.otlp.metrics.export.step=30s
```

OTLP tracing:

```properties
management.opentelemetry.tracing.export.otlp.endpoint=https://otel-collector.example:4318/v1/traces
management.opentelemetry.tracing.export.otlp.compression=gzip
management.opentelemetry.tracing.export.otlp.timeout=10s
```

Authentication headers can be configured via `headers.*` properties or corresponding secret/environment injection. **Do not commit bearer tokens, API keys, client keys, or passwords into the repository.**

Spring Boot 4.x also supports a shared OTLP endpoint for multiple signals via `management.opentelemetry.otlp.endpoint`; signal-specific endpoints take higher precedence. When using HTTP, the shared endpoint can have paths such as `v1/traces` or `v1/metrics` appended. Avoid configuring both shared and signal-specific endpoints simultaneously with conflicting values.

### What Does the OTLP Collector Do?

The collector can receive telemetry from multiple instances, batch it, filter it, enrich resource attributes, apply tail sampling to traces, and export to one or more backends. The collector does not fabricate missing metrics/observations from the application; it only processes the data it receives.

```mermaid
flowchart LR
    A["Spring Boot instance A"] --> C["OTel Collector"]
    B["Spring Boot instance B"] --> C
    C --> F["Batch / filter / tail sampling"]
    F --> T["Trace backend"]
    F --> M["Metrics backend"]
```

You should also monitor the exporter queue, export failures, timeouts, retries, and collector availability. If the endpoint is wrong or credentials expire, the application may continue serving requests while telemetry fails to reach the backend.

## 8. Configuring Zipkin for Simpler Tracing

With Brave/Zipkin, Spring Boot supports dedicated dependencies and properties. For example:

```properties
management.tracing.export.zipkin.endpoint=http://localhost:9411/api/v2/spans
management.tracing.sampling.probability=1.0
```

You need the Zipkin starter/dependency matching your Boot version. In production, the endpoint must point to a system with appropriate authentication and connectivity; do not use `localhost` if Zipkin runs on a different host/container.

Zipkin and OTLP are two different exporter/tracer options. Do not enable both just because both are on the classpath; if dual export is genuinely needed, clearly define which backend is primary and accept the cost of duplicate transmission.

## 9. Environment Profiles: Common Configuration and Overrides

Spring Boot supports `application.yml` alongside profile files such as `application-dev.yml`, `application-staging.yml`, and `application-prod.yml`. Profile files should only specify differing values; common configuration belongs in the main file.

Example common configuration:

```yaml
spring:
  application:
    name: spring-ai-evaluation-observability

management:
  observations:
    key-values:
      service: spring-ai-evaluation-observability
  endpoints:
    web:
      exposure:
        include: health,info
  metrics:
    tags:
      application: spring-ai-evaluation-observability
```

`management.observations.key-values` adds low-cardinality key-values to observations. Environment values such as `dev`, `staging`, `prod` can distinguish deployments; avoid using values that vary continuously such as request ID, user ID, or prompt.

### Local/dev

```properties
management.tracing.sampling.probability=1.0
management.endpoints.web.exposure.include=health,info,metrics
management.tracing.export.zipkin.endpoint=http://localhost:9411/api/v2/spans

app.evaluation.enabled=true
app.evaluation.sample-rate=1.0
app.evaluation.max-concurrency=2
```

Dev can sample 100% of traces and run evaluators on fixtures or test requests. If using real data, security policies still apply; 100% tracing is not a reason to export sensitive prompts and responses.

### Staging

```properties
management.tracing.sampling.probability=0.5
management.otlp.metrics.export.url=https://otel-staging.example:4318/v1/metrics
management.opentelemetry.tracing.export.otlp.endpoint=https://otel-staging.example:4318/v1/traces

app.evaluation.enabled=true
app.evaluation.sample-rate=0.25
app.evaluation.max-concurrency=4
```

Staging should verify exporters, credentials, latency, model profiles, evaluators, and cost. A higher evaluation rate than production can be used to assess a release, but you still need concurrency limits and a judge model quota.

### Production

```properties
management.tracing.sampling.probability=0.05
management.otlp.metrics.export.url=https://otel-prod.example:4318/v1/metrics
management.opentelemetry.tracing.export.otlp.endpoint=https://otel-prod.example:4318/v1/traces

app.evaluation.enabled=true
app.evaluation.sample-rate=0.02
app.evaluation.max-concurrency=8
```

The numbers 0.5, 0.25, 0.05, and 0.02 are **illustrative values**, not universal recommendations. Actual rates depend on traffic volume, criticality, trace backend pricing, judge model budget, SLOs, and troubleshooting needs.

In production, metrics are usually collected continuously to track trends. Trace sampling can be lower to control volume. Evaluator sampling can be lower still because each evaluation is a model call that adds latency and cost.

## 10. Trace Sampling: Choosing Which Requests Store Spans

Spring Boot defaults to sampling 10% of requests to limit load on the trace backend. Property:

```properties
management.tracing.sampling.probability=0.10
```

Valid values lie between 0.0 and 1.0:

| Value | Meaning |
| ---: | --- |
| 0.0 | Do not sample new traces under the ratio sampler |
| 0.01 | Approximately 1% of traces |
| 0.10 | Approximately 10% of traces |
| 0.50 | Approximately 50% of traces |
| 1.0 | Every trace is sampled |

With OpenTelemetry, Spring Boot also supports samplers such as `always-on`, `always-off`, `trace-id-ratio`, `parent-based-always-on`, `parent-based-always-off`, and `parent-based-trace-id-ratio`. Parent-based samplers let child spans follow the parent trace's decision, preventing a trace from being inconsistently fragmented.

**Head sampling** decides early at the start of a trace. If a trace is dropped at the start, the backend cannot reconstruct all spans of the request simply because the request fails later. If you require retaining all errors or slow traces, consider tail sampling in the collector; in that case, account for the cost of sending traces from the application to the collector and configure enough retention for the collector to decide.

Trace sampling is neither a metrics filter nor an evaluator rate.

## 11. Evaluation Sampling: Choosing Which Outputs the Judge Scores

Spring AI provides the `Evaluator` abstraction and implementations such as `RelevancyEvaluator` and `FactCheckingEvaluator`. These perform content evaluation logic, not automatic traffic sampling via a standard built-in property.

Therefore, `app.evaluation.sample-rate` in the example is an **application-defined property**. The application must implement a policy to decide when to invoke the evaluator.

A policy might include:

- **Golden dataset/CI:** evaluate 100% of test cases; no sampling because reproducible release comparisons are required.
- **Local/dev:** enable evaluators during feature development or fixture runs.
- **Staging:** evaluate most or a sufficiently broad sample of synthetic/test traffic.
- **Production:** stratified sampling; add mandatory evaluation for high-risk flows or events requiring investigation.

Avoid purely uniform random system-wide sampling if rare but critical cases never appear in the sample. You can stratify by operation, RAG type, model version, language, or risk group; tags used for metrics must still keep low cardinality.

### Deterministic Sampling So Retries Do Not Change the Decision

If you generate a new random number on every retry, the same request might be evaluated on one attempt and skipped on another. You can use a stable hash of the logical request ID:

```java
public final class EvaluationSampler {

    private static final int BUCKETS = 10_000;

    private EvaluationSampler() {
    }

    public static boolean include(
            String logicalRequestId, double sampleRate) {

        if (logicalRequestId == null || logicalRequestId.isBlank()) {
            throw new IllegalArgumentException(
                    "logicalRequestId must not be blank");
        }
        if (sampleRate < 0.0 || sampleRate > 1.0) {
            throw new IllegalArgumentException(
                    "sampleRate must be within [0, 1]");
        }
        if (sampleRate == 0.0) {
            return false;
        }
        if (sampleRate == 1.0) {
            return true;
        }

        int bucket = Math.floorMod(
                logicalRequestId.hashCode(), BUCKETS);

        return bucket < Math.floor(sampleRate * BUCKETS);
    }
}
```

The hash is only for making the sampling decision, not for a metric tag. If request IDs have skewed distribution or insufficient randomness, use a more suitable stable hash function and verify the distribution on real traffic.

**Critical cases:** the policy can return `true` for mandatory evaluation cases regardless of the global rate, such as a benchmark test suite or business flows classified as high-risk. Record the sampling reason explicitly to compute coverage.

## 12. Judge Model: Separating Generation and Evaluation Models

A Spring AI Evaluator receives an `EvaluationRequest` containing:

- `userText`: the user's request text;
- `dataList`: context, such as retrieved RAG documents;
- `responseContent`: the answer to be evaluated.

`RelevancyEvaluator` checks whether the answer is relevant to the question and context. `FactCheckingEvaluator` checks whether claims are supported by the documents/context.

Spring AI documentation allows passing a `ChatClient.Builder` into an evaluator. You can choose a **separate judge ChatModel** from the answer-generation model:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.evaluation.Evaluator;
import org.springframework.ai.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.FactCheckingEvaluator;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EvaluationConfiguration {

    @Bean
    Evaluator relevancyEvaluator(
            @Qualifier("judgeChatModel") ChatModel judgeModel) {
        return new RelevancyEvaluator(ChatClient.builder(judgeModel));
    }

    @Bean
    Evaluator factCheckingEvaluator(
            @Qualifier("judgeChatModel") ChatModel judgeModel) {
        return new FactCheckingEvaluator(ChatClient.builder(judgeModel));
    }
}
```

The example assumes the application already has a separately configured `judgeChatModel` bean. How that bean is created depends on the project's provider starter and model choices.

Separating the judge model helps:

- track judge latency and token usage separately;
- apply separate budgets and quotas;
- swap the judge model without changing the generation model;
- partially reduce the risk of a model evaluating its own outputs favorably.

**Using a different model does not guarantee objective evaluation.** A judge model can still be biased, misinterpret context, or be inconsistent. Benchmark on a labeled dataset and perform human audits when needed.

## 13. Separate Judge Model Configuration and Budget

The judge does not necessarily have to be the largest model. A smaller model specialized for fact checking or classification can save cost if it meets quality requirements on the golden dataset.

Parameters to separate:

| Parameter | Generation model | Judge model |
| --- | --- | --- |
| Model ID/profile | Model generating answers | Model evaluating |
| Temperature | Per product goals | Usually set low to improve consistency |
| Max output tokens | Based on answer length | Enough for verdict and rationale |
| Timeout | Per user SLO | Per evaluator budget |
| Concurrency | Per main traffic | Separate limit to avoid exhausting quota |
| Retry | Per generation semantics | Limited, to avoid duplicate scoring and double billing |
| Cost budget | Generation budget | Evaluation budget |

Example application-defined properties:

```properties
app.evaluation.enabled=true
app.evaluation.sample-rate=0.10
app.evaluation.max-concurrency=4
app.evaluation.timeout=15s
app.evaluation.judge-profile=judge-small
```

The `app.evaluation.*` properties are not built-in Spring AI properties. They must be bound to `@ConfigurationProperties` or equivalent application configuration.

Do not rely solely on a concurrency limit inside the evaluator. Include timeouts, queue bounds, rate limits, and handling when the judge provider is unavailable. If the judge fails, record `EVALUATION_ERROR` or `SKIPPED_PROVIDER_UNAVAILABLE`; never mark the output as `PASS`.

## 14. Observing Evaluators and Judge Operations Separately

When an evaluator calls a ChatModel, built-in ChatModel observation can measure the judge operation if the provider adapter supports it. However, the application should still record an observation at the **business-level evaluation** to know when an evaluator starts/finishes and its pass/fail outcome.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;
import org.springframework.stereotype.Component;

@Component
public class ObservedEvaluator {

    private final ObservationRegistry observationRegistry;

    public ObservedEvaluator(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public EvaluationResponse evaluate(
            Evaluator evaluator,
            EvaluationRequest request,
            String evaluatorName) {

        return Observation.createNotStarted(
                    "app.ai.evaluation", observationRegistry)
                .lowCardinalityKeyValue(
                    "app.ai.evaluator", evaluatorName)
                .observe(() -> evaluator.evaluate(request));
    }
}
```

The name `app.ai.evaluation` and key `app.ai.evaluator` are application-defined conventions. Keep `evaluatorName` within a small value set such as `relevancy` or `fact_checking`; do not use prompt names, request IDs, or claim contents as low-cardinality tags.

If pass/fail outcomes are needed, you can record a separate counter after `EvaluationResponse` returns. Do not add an arbitrary result tag to an existing registered meter with high cardinality.

A production request may produce spans like:

```text
HTTP request
  ├── RAG generation ChatModel
  ├── app.ai.evaluation (relevancy)
  │     └── judge ChatModel
  └── app.ai.evaluation (fact_checking)
        └── judge ChatModel
```

If an evaluator is sampled out, application metrics should still record how many evaluations were selected, completed, errored, or skipped according to policy.

## 15. Protecting Prompts, Responses, Context, and Secrets

Prompts, completions, RAG context, and evaluator data may contain personal information or business secrets. Spring AI does not export prompts/completions by default for the relevant observations; enabling content logging can expose sensitive data.

Example keeping defaults disabled:

```properties
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
```

These properties control prompt/completion logging in the corresponding observations; they do not disable metrics/tracing in general.

Operational rules:

- Do not store API keys, bearer tokens, or passwords in committed profile files.
- Use a secret manager or environment injection for exporter headers and provider credentials.
- Do not put prompts, responses, retrieved documents, claims, transcripts, or user IDs into metric labels.
- Store only trace attributes with appropriate cardinality and authorization.
- Apply separate retention and access controls for traces containing business data.
- When debugging content issues, use anonymized fixtures or an audited access workflow.
- Do not enable content logging in production just to increase observability.

## 16. Cardinality and Environment Tags

A metric with many combined tags creates many time series. For example, 10 models × 4 environments × 5 operations × 100,000 user IDs will cause cardinality to explode rapidly if user ID is used as a tag.

Typically suitable tags:

- `service`;
- `environment`;
- `provider` with a finite value set;
- `model_profile` with a controlled set of models;
- `operation`;
- `evaluator`;
- `outcome`.

Attributes that belong in access-controlled traces or logs:

- trace ID and request ID;
- user/tenant ID;
- prompt and completion;
- document ID, claim text;
- tool arguments;
- response ID or URLs containing tokens.

Spring Boot allows adding common observation key-values via `management.observations.key-values`. These keys become low-cardinality tags on observations; use only stable values.

Example:

```properties
management.observations.key-values.service=spring-ai-evaluation-observability
management.observations.key-values.environment=staging
```

Do not attach a dynamic per-request environment if an instance runs in a single fixed environment.

## 17. Context Propagation Across Async and Reactive Pipelines

Traces can break when a request switches to another thread, `@Async`, a scheduler, or a reactive pipeline. This commonly happens when:

- calling the judge model on a separate executor;
- running evaluation in a background job after returning the response;
- streaming the model response and processing chunks on another scheduler;
- sending evaluation events through a queue.

Spring Boot uses Context Propagation to carry observation context. For Reactor, you can enable:

```properties
spring.reactor.context-propagation=auto
```

For `@Async` and auto-configured executors, configure:

```properties
spring.task.execution.propagate-context=true
```

If you create a custom executor, you may need `ContextPropagatingTaskDecorator`. Verify trace IDs and parent spans in integration tests; merely seeing logs without a correlation ID is not enough to conclude the exporter is broken.

If evaluation runs asynchronously after the HTTP request has completed, you may need a new trace linked to the original trace via a span link or correlation ID per your business model; do not assume a child span can continue an already-ended trace across every queue boundary.

## 18. Verifying Configuration and Troubleshooting

After deployment, verify layer by layer:

| Layer | Question | Evidence |
| --- | --- | --- |
| Profile | Which profile is the instance running? | Startup log / safe config source |
| Registry | Is the right MeterRegistry present? | Actuator metrics or registry inspection |
| Observation | Do models/evaluators create observations? | Metric names and spans |
| Exporter | Are endpoint, auth, and protocol correct? | Export success, no timeouts/401s |
| Backend | Does data arrive in the right project/service? | Query by service/environment |
| Sampling | Is the actual trace rate reasonable? | Sampled traces / request count |
| Evaluator | How many outputs are selected/scored? | Selected, completed, skipped, failed |
| Judge | Which model is called, what is cost/latency? | Model operations and usage |
| Privacy | Are prompts/context exported unintentionally? | Inspect spans/logs on synthetic sensitive fixtures |

### Checking Prometheus

If using Prometheus, after sending real model requests:

```text
GET /actuator/metrics
GET /actuator/metrics/gen_ai.client.operation
GET /actuator/prometheus
```

The Actuator metrics endpoint uses Micrometer meter names; Prometheus may use normalized names. Endpoints must be exposed and secured appropriately for the environment.

### Checking Traces

Send a request with a correlation ID and verify:

- an incoming HTTP span exists in the application;
- a ChatModel span exists;
- a vector store/retrieval span exists if the component is instrumented;
- the application-created evaluator span exists;
- the judge ChatModel span exists;
- parent-child relationships and trace IDs are correct;
- spans have reached the collector/backend.

If metrics exist without spans, check the tracing exporter, sampling, and context propagation. If HTTP spans exist without GenAI spans, check the provider adapter and Spring AI version.

## 19. Testing Evaluators and the Judge Model

Spring AI provides `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, `RelevancyEvaluator`, and `FactCheckingEvaluator`. An integration test can run RAG, capture the actual retrieved context, and evaluate the answer.

Evaluator initialization pattern:

```java
RelevancyEvaluator relevancyEvaluator =
        new RelevancyEvaluator(ChatClient.builder(judgeChatModel));

FactCheckingEvaluator factCheckingEvaluator =
        new FactCheckingEvaluator(ChatClient.builder(judgeChatModel));

// retrievedContext is a list of Content obtained from the actual retrieval result.
EvaluationRequest request = new EvaluationRequest(
        question,
        retrievedContext,
        answer);

EvaluationResponse result = relevancyEvaluator.evaluate(request);
assertThat(result.isPass()).isTrue();
```

The example assumes `question`, `retrievedContext`, and `answer` have already been obtained from the RAG flow; `retrievedContext` has the `Content` collection type required by the constructor in your Spring AI version. Check the Javadoc before copying into real tests.

Things to verify:

- the judge model bean uses the right provider/profile;
- the prompt template has the right placeholders;
- actual context is passed into the evaluator;
- pass/fail outputs have assertions;
- judge timeouts/quotas are handled;
- evaluator calls have their own spans/metrics;
- tests use stable fixtures and do not send personal data.

Judge models can make mistakes. A golden dataset needs ground-truth labels or human review to measure the evaluator's precision/recall, not just check whether the evaluator returns `PASS`.

## 20. Cost of Exporters and the Judge

Every judge call is an additional model call. If a request runs both relevance and fact checking, it can trigger two judge calls on top of the generation call.

Estimate:

```text
Generation calls/day = 100,000
Evaluation sample rate = 2%
Evaluators per sampled request = 2

Judge calls/day = 100,000 × 0.02 × 2
                = 4,000 calls/day
```

This is a hypothetical arithmetic example. Actual cost depends on the judge model, input context length, output tokens, retries, and provider pricing.

Track separately:

- generation token usage/cost;
- judge token usage/cost;
- evaluator duration;
- evaluation queue backlog;
- exporter throughput and failed exports;
- trace volume and storage retention.

Do not merge judge tokens into generation tokens without keeping a breakdown; otherwise, quality assurance costs and user-serving costs cannot be analyzed independently.

The trace exporter also has network, collector CPU, backend ingestion, and storage costs. Increasing sampling from 5% to 100% can multiply span volume many times over, even though the number of model calls stays unchanged.

## 21. Common Errors and How to Investigate

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| No Prometheus metrics | Missing registry, unexposed endpoint, or wrong scrape config | Dependencies, `/actuator/prometheus`, scrape target |
| Metrics exist but no traces | Tracing exporter, sampler, or tracer dependency misconfigured | Sampling, OTLP/Zipkin endpoint |
| Fewer traces than requests | Low trace sampling or lost context | Sampling probability, parent propagation |
| Metrics drop after changing trace sampling | Registry/filter may have changed at the same time | Compare meter registry and trace sampler separately |
| Sudden spike in judge calls | Sample rate, evaluators per request, or retries changed | Evaluation policy and attempts |
| Judge uses generation model | Wrong qualifier or bean selection | Model identity in traces |
| Missing evaluator span | Evaluator not wrapped in Observation | `app.ai.evaluation` |
| Judge cost missing from dashboard | Query filters only generation model or different provider | Judge model classification |
| Staging has traces, production does not | Different secret, endpoint, network, or sampling | Effective config and exporter errors |
| Trace missing child spans after async | Context propagation disabled | Reactor/TaskExecutor propagation |
| Cardinality spike | Request/user/model ID used as tag | Meter tags and common key-values |
| Prompts appear in backend | Prompt/completion logging enabled somewhere | Properties, loggers, and exporter filters |
| Evaluator PASS rate too high | Weak judge prompt, biased model, or trivial dataset | Human audit and golden set |
| Exporter queue growing | Slow collector/backend or network failure | Export timeout, retry, collector health |

## 22. Playbook for Deploying Environment-Specific Configurations

1. **Lock versions:** identify Spring Boot, Spring AI BOM, Micrometer, tracing bridge, and provider starters.
2. **Choose backends:** decide whether metrics use Prometheus or OTLP; whether traces use OTLP or Zipkin.
3. **Configure dependencies:** add only the required registries/exporters.
4. **Create profiles:** put common config in `application.yml` and differences in the corresponding profile files.
5. **Separate secrets:** inject endpoint credentials/tokens from a secret manager.
6. **Configure trace sampling:** choose based on load and debugging needs; start higher in dev/staging.
7. **Configure evaluation policy:** choose judge model, sample rate, concurrency, timeout, and budget.
8. **Protect content:** keep prompt/completion logging disabled; verify exporters do not receive unintended data.
9. **Verify end-to-end:** invoke generation, retrieval, and evaluator; inspect metrics and traces in the backend.
10. **Measure cost:** separate generation, judge, exporter, and storage.
11. **Compare profiles:** inspect effective configuration for each environment.
12. **Record changes:** version config, sampling rates, judge model, and test results for regression traceability.

## 23. Hands-On Exercises

1. **Distinguish sampling:** trace sampling 5%, evaluation sampling 20%, temperature 0.2. Explain what each of these three numbers controls.
2. **Exporter:** configure Prometheus to scrape `/actuator/prometheus`; list the required dependencies and endpoint exposure.
3. **OTLP:** identify the separate properties for metrics and traces in Spring Boot 4.x; explain why the two endpoints should not be confused.
4. **Profiles:** design `application-dev`, `application-staging`, and `application-prod` with different trace sampling and evaluator sample rates.
5. **Judge model:** configure `RelevancyEvaluator` and `FactCheckingEvaluator` to use a separate `judgeChatModel`. Why should you verify the qualifier?
6. **Cost:** 80,000 requests/day, evaluation sampling 1.5%, two evaluators/request. Calculate judge calls/day.
7. **Trace volume:** a request creates an average of 8 spans; 10% of traces are retained out of 1 million requests. Estimate the number of retained spans.
8. **Metrics vs traces:** why should lowering trace sampling not reduce the model operations counter?
9. **Security:** list fields that should not be placed in metric tags or prompt logging.
10. **Async propagation:** traces break when the evaluator runs on a separate executor. Identify the properties or decorators to check.
11. **Quality:** the judge model differs from the generation model yet still scores inaccurately. Design a golden dataset/human audit to measure evaluator quality.
12. **Fallback:** the judge provider times out. What status should be recorded, how should retries behave, and should the output automatically be marked PASS?
13. **PromQL:** write a query counting model operations by provider/model and distinguishing generation from judge.
14. **Release gate:** propose minimum criteria before increasing sampling/evaluator rates in production.

## References

- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): model observations, metrics/traces, low/high-cardinality keys, and prompt/completion protection.
- [Spring AI 2.1.0 – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): Evaluator, EvaluationRequest, EvaluationResponse, RelevancyEvaluator, FactCheckingEvaluator, and LLM-as-a-judge examples.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registry, Prometheus scrape, OTLP metrics exporter, and histograms.
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): OTLP/Zipkin exporters, sampling probability, samplers, and custom spans.
- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): ObservationRegistry, custom observations, common key-values, ObservationPredicate, and context propagation.
- [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing and securing management endpoints.

> **Version Note:** Exporter properties and dependencies vary by Spring Boot major version. The OTLP trace examples in this lesson follow the current Spring Boot 4.x namespace; verify against the exact reference of the BOM you are using before deploying. The `app.evaluation.*` properties, evaluator sampling, `app.ai.evaluation` metric, and environment rates are illustrative application designs, not Spring AI defaults. This lesson is a configuration guide and does not represent actual exporter or judge model execution results on a live system.
