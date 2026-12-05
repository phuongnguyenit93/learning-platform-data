# Configuring Environment-Appropriate Metric Export Registries

## 1. The Problem: Not Every Environment Exports Metrics the Same Way for the Same AI Application

In the `SPRING_AI_EVALUATION_OBSERVABILITY` project, an application uses Spring AI to call a chat model, run RAG retrieval, and execute tools. The development team wants to detect when relevance/factual correctness drops after a prompt change, while also knowing whether latency, token count, and cost have increased.

On a developer machine, the need might simply be to inspect timers and counters after a few simulated requests. In staging, QA needs Prometheus to scrape metrics to verify dashboards before deployment. In production, the organization may operate Prometheus or a shared OpenTelemetry Collector, requiring metrics to be routed to a centralized system with clear security and retention policies.

If you merely add a Micrometer dependency and consider telemetry finished, you can run into:

- Meters are created, yet **no registry exports them to a monitoring destination**.
- Prometheus fails to scrape due to the wrong port/path, missing permissions, or an unexposed endpoint.
- The application appears to send OTLP metrics, yet the collector receives no data.
- A single metric explodes into millions of time series because `userId`, `requestId`, or prompt contents were attached as tags.
- Dashboards lack token usage because the model/provider does not return it or instrumentation does not emit the meter.
- Upgrading Spring Boot/Spring AI changes meter names or export behavior without verification.

Therefore, **"Configuring Environment-Appropriate Metric Export Registries"** in the **Telemetry Configuration** chapter is not just about choosing a library. You must understand the export model, destination, meter lifecycle, label safety, and end-to-end verification.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish `MeterRegistry`, meters, Actuator endpoints, exporters, and monitoring backends.
2. Choose between a simple registry for local/test, pull-based Prometheus, and push-based OTLP.
3. Configure dependencies and Spring Boot properties per environment without accidentally exposing management endpoints.
4. Design appropriate metrics for models, RAG, tool calling, tokens, and latency.
5. Control tag cardinality, secrets, personal data, and storage costs.
6. Verify that real data reaches the intended registry/backend and correlate it with traces and quality evaluation results.

## 2. The Right Mental Model for Metrics, Meters, and Registries

Micrometer is the metrics measurement facade commonly used in Spring Boot. The application instruments a **meter** through a `MeterRegistry`; the registry manages how measurements are aggregated and exported to an observability system.

| Concept | Meaning | Example |
|---|---|---|
| **Meter** | Object representing a measurement and its set of tags | Counter for tool call counts, Timer for model latency |
| **MeterRegistry** | Centralizes meter registration and connects to the export backend | `SimpleMeterRegistry`, `PrometheusMeterRegistry`, `OtlpMeterRegistry` |
| **Counter** | Monotonically increasing event count | Successful/failed tool API calls |
| **Timer** | Measures execution count and duration; can provide distributions | Latency of a RAG pipeline |
| **DistributionSummary** | Statistical distribution of non-time quantities | Context size or chunk count |
| **Gauge** | Point-in-time observed value | Number of in-flight requests |
| **Tag / label** | Grouping dimension with a controlled value set | `operation=rag`, `outcome=error` |
| **Exporter / registry implementation** | Converts data into the backend's format and protocol | Prometheus scrape, OTLP HTTP export |
| **Backend** | System that ingests, stores, queries, visualizes, and alerts | Prometheus, OTLP-capable backend via collector |

Common data flow diagram:

```mermaid
flowchart LR
    A["Spring AI: model / RAG / tools"] --> B["Micrometer Observation / MeterRegistry"]
    B --> C["Meter: counter / timer / gauge"]
    C --> D{"Configured registry"}
    D --> P["Prometheus registry"]
    D --> O["OTLP registry"]
    D --> S["Simple registry"]
    P --> E["/actuator/prometheus"]
    E --> PR["Prometheus scrape"]
    O --> OC["OTLP HTTP to Collector"]
    S --> L["Read in local/test"]
    PR --> DB["Dashboard / alert"]
    OC --> DB
```

**Core point:** Actuator `/actuator/metrics` is for **inspecting meters** when the endpoint is open; it does not replace a long-term storage backend. `/actuator/prometheus` serves **Prometheus-formatted scraping**. With OTLP, the registry typically **pushes metrics to a receiver** via dedicated configuration, without needing to expose `/actuator/prometheus`.

### Distinguishing Metrics from AI Evaluation Results

An `http.server.requests` metric or a model call timer can report errors and latency, but cannot tell whether an answer fabricated a policy. Relevance, fact checking, retrieval correctness, and tool correctness must be scored using **evaluation datasets, rubrics, references, and observed traces**.

If a project wants to report PASS/FAIL counts via Micrometer, design **aggregated, low-cardinality** custom metrics; do not attach full `caseId`, gold answers, or prompts as metric tags.

## 3. Choosing a Registry by Environment and Existing Infrastructure

| Option | Model | Best Fit | Pros | Risks / Limitations |
|---|---|---|---|---|
| **Simple registry** | In-memory | Local, unit/integration tests | No network backend needed, easy to inspect meters | Not a production metrics store |
| **Prometheus registry** | Pull/scrape | Environments with Prometheus; staging, production | Prometheus scrapes periodically and queries time series | Requires endpoint, network, auth, scrape interval/cardinality control |
| **OTLP registry** | HTTP Push | Collector or OTLP-capable observability platform | Centralizes/routes telemetry through a collector | Requires receiver, retry/buffering, auth/TLS, and export monitoring |
| **Other vendor registries** | Backend-specific, usually push/agent | Orgs already running Datadog, CloudWatch, StatsD... | Integrates with existing stack | Dependency names, config, and limits vary by registry |
| **Composite registry** | Writes same meters to multiple registries | System migrations, controlled dual-backend trials | Enables parallel delivery | Consumes more resources; can duplicate cost and data |

**There is no single best registry for every environment.** A sound decision must answer: who receives metrics, pull vs. push, retention capability, network topology, cost, access control, storage duration, and labeling rules.

### Short Decision Matrix

1. **Only need to test instrumentation logic?** Use an in-memory/simple or appropriate test `MeterRegistry`.
2. **Already have internal Prometheus scraping?** Use the Prometheus registry and secure the endpoint.
3. **Already have an OTLP-receiving collector?** Consider the OTLP registry with explicit URL, security, resource attribute rules, and pipeline.
4. **Monitoring platform only supports a proprietary protocol/agent?** Choose the registry supported by Spring Boot/Micrometer and that backend.
5. **Need to export to two destinations?** Have a clear justification and verify duplicate streams and resource overhead before parallel rollout.

Do not enable every registry "just to be safe": multiple exporters can duplicate measurements across backends, increase traffic, and make totals hard to interpret.

## 4. Simple Registry for Local Development and Testing

Locally, the usual need is to verify that the application creates meters without standing up Prometheus or a Collector.

Example Java/Gradle dependencies if you want to use the simple registry directly in tests:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    testImplementation 'io.micrometer:micrometer-core'
}
```

`SimpleMeterRegistry` belongs to Micrometer core; in a Spring Boot application with Actuator/Micrometer, an in-memory registry may be auto-created when no other exporter registry is present depending on configuration. However, **do not rely on auto-configuration assumptions** if you want a fully deterministic unit test: instantiate the registry directly in the test.

Backend-independent JUnit example:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MetricsInstrumentationTest {

    @Test
    void recordsToolSuccessWithoutNetworkBackend() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Counter counter = Counter.builder("app.ai.tool.calls")
                .tag("operation", "order_lookup")
                .tag("outcome", "success")
                .register(registry);

            counter.increment();
            counter.increment();

            assertEquals(2.0, counter.count());
        }
    }
}
```

This is **instrumentation testing**, not a test of whether a Prometheus server scrapes successfully. Never conclude production monitoring works based solely on a `SimpleMeterRegistry` unit test.

### When Not to Use Simple

The simple registry is not a default solution for storing history, comparing daily trends, or production alerting. To track p95 latency, error trends, and resources across deployments, you need a real metrics backend with a retention policy. Locally, losing metrics when the app stops is expected.

## 5. Prometheus Registry: App Publishes, Server Pulls

With Prometheus, the application **does not push directly** on every request to the Prometheus server. It exposes metrics on an HTTP endpoint for Prometheus to **scrape** periodically.

### 5.1. Dependencies

Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

### 5.2. Spring Boot Configuration Example

```yaml
spring:
  application:
    name: spring-ai-quality-service

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: spring-ai-quality-service
      environment: staging
```

This is an **example for a protected staging environment**, not a complete security configuration. `exposure.include` only controls whether the endpoint is exposed over HTTP; **it does not authenticate clients**. Production requires role and network restrictions on `metrics` and `prometheus`, not just YAML.

If Spring Boot and the registry are compatible, the endpoint:

```bash
curl -i http://localhost:8080/actuator/prometheus
```

should return Prometheus exposition text. If you get HTTP 404, check the registry dependency, whether the endpoint is available and exposed, and whether base path/port are correct. If 401/403, inspect security — **do not disable protection just to get 200**.

### 5.3. Illustrative Scraper Configuration

```yaml
# Illustrative prometheus.yml; use only within an authorized network
scrape_configs:
  - job_name: spring-ai-quality-service
    scrape_interval: 15s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["spring-ai-quality-service.internal:8080"]
```

In real deployments, target/port, TLS/auth, and service discovery must match your infrastructure. `15s` is only an example interval. Prometheus scrape configuration does not itself stop external users from reaching Actuator; you still need ACLs/firewalls, ingress policies, and authentication.

### 5.4. When a Metric "Appears"

A meter such as a tool timer may only be registered after the tool is invoked. If no request has exercised that code path yet, not seeing AI meters in `/actuator/metrics` or `/actuator/prometheus` **does not necessarily mean the exporter is broken**. Send a valid test request, then check both the meter and the scrape target.

## 6. OTLP Registry: Pushing Metrics to a Collector

If the organization already operates an OpenTelemetry Collector or an OTLP-compatible backend, one option is the **Micrometer OTLP metrics registry**. This is the **metrics export** path, separate from configuring a **distributed tracing exporter**.

### 6.1. Dependencies

Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-otlp'
}
```

Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-otlp</artifactId>
</dependency>
```

### 6.2. Example Configuration for Spring Boot 3.x Supporting OTLP Registry Auto-Configuration

```yaml
spring:
  application:
    name: spring-ai-quality-service

management:
  endpoints:
    web:
      exposure:
        include: health
  otlp:
    metrics:
      export:
        url: http://otel-collector.internal:4318/v1/metrics
        step: 30s
  metrics:
    tags:
      application: spring-ai-quality-service
      environment: production
```

Look closely: `management.otlp.metrics.export.url` and `management.otlp.metrics.export.step` are common property shapes when Spring Boot supports the OTLP registry; **verify the configuration property metadata and auto-configuration for your running Boot version**. Library/backend versions may differ in endpoint paths, protocols, authentication, and header configuration. The `http://...` URL above illustrates transport **inside a trusted network**; real environments typically require TLS and proper authentication.

**Difference from Prometheus:** the application does not need to expose `/actuator/prometheus` for the OTLP registry to push metrics. The Collector must have a **metrics** receiver at the corresponding endpoint and an export pipeline to the backend. Having a collector running does not automatically mean its metrics receiver/exporter is configured.

### 6.3. Understanding Step / Export Interval

Some push registries batch measurements and emit periodically. `step: 30s` is an example parameter controlling export cadence in versions that support it. It does **not** mean every single request triggers an immediate HTTP export, nor does it guarantee delivery when the backend loses connectivity.

When choosing a step interval, consider:

- Data freshness required for alerts/dashboards.
- Request rate and CPU/network load caused by exports.
- Receiver capacity and rate-limit policies.
- Temporality/aggregation semantics handled by the Micrometer registry and collector.
- How application shutdown/restarts may affect buffered data not yet flushed.

**Do not pick an export interval purely on the intuition that "smaller is more accurate."** Overly frequent exports increase overhead, while the details needed for AI quality decisions reside in datasets and traces rather than individual metric flushes.

### 6.4. OTLP Metrics and OTLP Traces Are Two Separate Pipelines

| Component | Data | Prerequisites |
|---|---|---|
| **OTLP metrics registry** | Meter aggregates: counters, timers, gauges | Registry dependency + config + metrics receiver/exporter |
| **Tracing bridge/exporter** | Spans, trace IDs, parent-child relationships | Tracing dependencies + sampling + trace receiver/exporter |
| **Logs** | Events and redacted errors | Appropriate logger/appender/exporter |

Seeing metrics in the collector does not prove spans are arriving for RAG queries. Likewise, working traces do not guarantee `micrometer-registry-otlp` is shipping metrics.

## 7. Choosing Push vs. Pull: Key Operational Differences

| Criterion | Prometheus Pull | OTLP Metrics Push |
|---|---|---|
| Who initiates transfer? | Prometheus accesses the app endpoint | App/registry pushes to the collector |
| Network connectivity | Scraper must reach app/management port | App must reach receiver URL |
| Security boundary | Protect the scrape endpoint | Protect egress, receiver, TLS/auth |
| Cadence | `scrape_interval` on Prometheus | `step/export interval` on registry |
| Failure visibility | Scrape target DOWN, scrape error | Export error, collector receiver/backend pipeline |
| Naming/format | Prometheus exposition/time series | OTLP data model and processors/exporters |
| Common environments | Prometheus or scrape-compatible systems | Centralized collector or OTLP backend |

A team using Prometheus may adopt OTLP via a collector in certain architectures, but should not assume the two pipelines behave identically regarding temporality, labels, histograms, and network failures. Verify data **after ingestion at the backend**, not merely by checking that export requests succeeded.

### Typical Incident

An OTLP-configured application logs "export succeeded," yet the dashboard shows no AI meters. Check:

1. Was the AI meter actually registered after an AI request?
2. Is the expected registry class instantiated by Spring Boot?
3. Does the collector receive metrics and export them to the right backend?
4. Do any filters or label mappings drop that meter?
5. Does the dashboard query the exact converted metric name and labels?

Do not try to fix this by expanding permissions or enabling raw prompt logging; a missing meter and missing secret data are two entirely separate issues.

## 8. Managing Registries by Profile: Local, Staging, and Production

Lock registry selection to the **actual deployment environment**, rather than whatever dependency a developer happens to have on the classpath.

| Environment | Practical Choice | Verification Goal |
|---|---|---|
| **Unit test** | Direct `SimpleMeterRegistry` | Counters/timers update accurately |
| **Local** | Simple or local Prometheus | Debug meters, observe values after test requests |
| **Staging** | Same registry type as production when possible | Verify scrape/export, tags, histograms, permissions |
| **Production Prometheus** | Prometheus registry | Collect metrics over management network, track error/latency |
| **Production Collector** | OTLP registry | Collector reliably and securely ingests/exports metrics |

Never let local config point to production URLs/credentials. Never commit monitoring backend secrets into YAML.

### Example Local Profile Using Prometheus for Exploration

```yaml
# Illustrative content of application-local.yml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      environment: local
```

### Example Production Profile with OTLP Metrics

```yaml
# Illustrative content of application-prod.yml
management:
  endpoints:
    web:
      exposure:
        include: health
  otlp:
    metrics:
      export:
        url: https://otel-collector.example.invalid/v1/metrics
        step: 30s
  metrics:
    tags:
      environment: production
```

The `example.invalid` domain is strictly a placeholder with no live endpoint. Production must configure secure access for the exporter via a secret manager, network controls, and proper TLS. **Do not instantiate both Prometheus and OTLP at once merely because both examples appear in this lesson**; select the matching dependency and profile, or disable unused registries in the manner supported by your Boot version.

### Checking Effective Configuration

Any value can be overridden by another profile, environment variable, Helm chart, or container setting. After deployment, verify:

- Which profile is actually active.
- That the instantiated registry is of the intended type.
- That the receiver URL or scrape target matches the environment.
- That management endpoints are exposed/authorized as intended.
- That no stray exporter is sending data outside the environment.

## 9. Multiple Registries in One Application: Opportunities and Pitfalls

Micrometer supports a composite registry for multiple backends. This is useful during observability migrations or time-boxed parallel trials.

However, multiple registries can create problems:

- The same event is exported to two backends with the same labels; unified dashboards may double-count if synced to one place.
- Prometheus scrapes rapidly while OTLP exports on a longer step, causing charts to diverge in cadence.
- Differing histogram and percentile settings produce incompatible metric series.
- Teams forget to turn off the old registry after migration, inflating network/storage costs.
- Inconsistent auto-configuration leaves a meter exported to only one backend.

When parallel export is unavoidable, document clearly:

1. Why two registries are needed, the migration deadline, and the primary source of truth.
2. Which metrics are permitted to be exported to each destination.
3. Naming, tagging, histogram, and aggregation rules.
4. How to verify records are not double-counted.
5. The plan to decommission the old exporter and verify post-cutover.

Do not assume dual-export behavior is identical across Spring Boot versions. Inspect the `MeterRegistry` beans and observe end-to-end in a production-like environment.

## 10. Designing Meaningful Metrics for Spring AI Pipelines

Quality evaluation across relevance, fact checking, and RAG/tool-calling cases requires **two types of information**:

- **Business/evaluation events:** case PASS/FAIL, hard gates, gold evidence, evaluator verdicts.
- **Operational metrics:** request count, error rate, duration, token usage, and resources.

Not every detail from an evaluator belongs in time series. Create meters only for **aggregatable, alertable summaries**:

| Purpose-Built Metric | Type | Suggested Tags (Bounded Values) |
|---|---|---|
| Pipeline executions | Counter | `pipeline=rag/tool`, `outcome=success/error` |
| Pipeline latency | Timer | `pipeline=rag/tool` |
| Tool failures | Counter | `tool_family=order_read/write`, `error_type=timeout/not_found/forbidden` |
| Returned chunk count | DistributionSummary | `retriever=policy_index` |
| Evaluation FAIL count | Counter | `task_type=rag/tool`, `severity=P0/P1/P2` |
| Token count | Counter or DistributionSummary, when real data exists | `direction=input/output`, `model_family` |

The metric names in this table are **design suggestions**, not default meter names emitted automatically by Spring AI. For Spring AI's built-in meters, inspect the instrumentation provided by your current version. Providers might not return token usage across every streaming mode, nor do they provide actual billing data.

### Never Store Prompts or User IDs in Metric Labels

A long RAG response can contain customer data. Attaching `userMessage`, `promptText`, `orderId`, `traceId`, or a unique `caseId` as a metric tag causes:

- **High cardinality:** the number of time-series combinations grows with every request.
- **Privacy risk:** labels are scraped, queried, and retained across monitoring backends.
- **Higher costs:** memory, CPU, network, indexing, and retention overhead.

Instead, use normalized tags like `operation=rag`, `environment=staging`, and `outcome=error`. To investigate a specific `caseId` or `traceId`, use access-controlled trace backends and evaluation stores.

## 11. Custom Metrics Example for an AI Processing Step

The following Java snippet uses standard Micrometer APIs to record call counts and execution duration for an application branch. This is a **manual instrumentation** example; it does not automatically replace observations already provided by Spring AI.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

@Component
public class AiPipelineMetrics {
    private final MeterRegistry registry;

    public AiPipelineMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(String pipeline, Supplier<T> action) {
        // Allowlist to bound cardinality; never use free-form IDs or prompts.
        String safePipeline = switch (pipeline) {
            case "rag" -> "rag";
            case "tool" -> "tool";
            default -> "other";
        };

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        } catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        } finally {
            Counter.builder("app.ai.pipeline.calls")
                .tag("pipeline", safePipeline)
                .tag("outcome", outcome)
                .register(registry)
                .increment();

            sample.stop(
                Timer.builder("app.ai.pipeline.duration")
                    .description("Wall-clock duration of an AI pipeline")
                    .tag("pipeline", safePipeline)
                    .register(registry)
            );
        }
    }
}
```

Usage example:

```java
// chatService.callRag(...) is an illustrative business method of the project.
String answer = aiPipelineMetrics.record(
    "rag",
    () -> chatService.callRag("What is the return policy?")
);
```

Key takeaways:

- `Timer` duration data suits latency measurements, not a `Gauge` holding only the last duration.
- The `outcome` counter uses only two illustrative values, avoiding arbitrary exception strings as tags.
- In this example, `RuntimeException` sets outcome to error and rethrows. If your code returns a fallback response instead of throwing, define `outcome` explicitly so errors are not masked.
- The timer is always stopped in `finally`; verify that the measured scope covers the steps you intend to compare.
- Never create per-input or per-user timer names/tags.
- Spring AI may already provide meters for part of an operation. **Avoid double-measuring the same scope and summing durations as if they were independent.**

### Verifying Custom Metrics

After at least one service call in an environment with Actuator and proper permissions:

```bash
curl -i http://localhost:8080/actuator/metrics/app.ai.pipeline.calls
curl -i http://localhost:8080/actuator/metrics/app.ai.pipeline.duration
```

If the endpoint does not return the expected meter names, verify that execution reached `record`, the registry was injected, exposure is configured, and check the runtime version. This code generates aggregate metrics; **it does not score whether the answer is right or wrong**.

## 12. Histograms, Percentiles, and SLOs: Choosing the Right Granularity

Average latency can hide very slow requests. For RAG or multi-tool agents, `p95` or `p99` is far more informative when evaluating tail-distribution experience.

### Distinguishing Measurement Methods

| Indicator | Reflects | Interpretation Risk |
|---|---|---|
| Mean latency | Total duration / request count | Masks very slow requests |
| p50 | Median percentile | Does not reflect tail latency |
| p95 | 95% of samples fall below this mark in the measured dataset | Depends on time window and sample size |
| p99 | Extreme tail | Swings sharply with small sample sizes |
| Histogram buckets | Sample counts across latency thresholds | Increases time series count; buckets must be chosen wisely |
| SLO threshold | Target service threshold to meet | Does not automatically act as an AI quality hard gate |

With Prometheus, **histograms** can be aggregated across multiple instances to compute percentiles from buckets. Client-side percentiles are not similarly aggregatable, so handle them cautiously on centralized dashboards.

Example configuration for HTTP timers on Spring Boot versions that support these properties:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 250ms,500ms,1s,2s
```

These thresholds are illustrative only. Before applying to production, verify:

1. The meter is actually named `http.server.requests` in your application version.
2. Spring Boot binds these properties as expected.
3. Buckets are exported properly by the active registry.
4. The resulting increase in time series and storage cost is acceptable.
5. SLO thresholds reflect real user requirements rather than arbitrary guesses.

Do not enable histograms across all timers without knowing the tag combination count. For AI pipelines, you may want an overall request-level timer plus separate timers for retrieval/model/tool to locate bottlenecks; define measurement scopes so nested durations are not summed twice.

## 13. Token Usage, Cost, and What the Registry Does Not Know Automatically

In a Spring AI application, token counts may be provided via usage metadata or observations depending on the model/provider and invocation mode. **Do not assume token counts are available on every request**, especially during streaming, retries, or when a provider returns incomplete metadata.

A cost report may require:

| Data | Required Source | Note |
|---|---|---|
| Input tokens | Actual usage from model or verified measurement | Do not guess from character counts |
| Output tokens | Actual usage from model | May be missing in some flows |
| Model/provider/version | Execution configuration and metadata | Pricing varies by model and time |
| Call/attempt count | Model trace and retry events | One user request can involve multiple model calls |
| Unit price | Effective rate card/contract | Currency conversion needs a reference date and rate |
| Total cost | Formula applied to real figures | Explicitly state missing parts and assumptions |

Example formula when actual usage and per-million-token unit prices are available:

```text
estimated_cost
  = input_tokens  * price_per_million_input  / 1_000_000
  + output_tokens * price_per_million_output / 1_000_000
```

Do not treat this simple formula as universal across all providers: caching, batching, reasoning tokens, or other billing rules can make the real invoice differ from estimates. If data is insufficient, report **"uncalculated"** rather than filling cost with fabricated numbers.

A registry **exports instrumented usage metrics**; it cannot conjure usage out of thin air. For per-run cost breakdowns, keep detailed numbers in an access-controlled evaluation/trace store and export safe aggregates to dashboards.

## 14. Diagnosing Export Failures: From Application to Dashboard

A syntactically valid YAML file can still leave the backend empty. Separate the layers:

| Layer | Diagnostic Question | Symptom When Broken |
|---|---|---|
| **Instrumentation** | Was the meter registered after an AI request? | Actuator metrics lacks the meter name |
| **Registry** | Is the right bean/implementation active? | In-memory only, nothing exported to backend |
| **Transport** | Did scrape/HTTP export succeed? | Scrape DOWN, connection refused, timeout |
| **Collector** | Are metrics receiver and pipeline exporter configured? | Data reaches collector but never leaves for backend |
| **Backend** | Are metrics stored with expected names and labels? | Ingest dropped/filtered, query targets wrong name |
| **Dashboard** | Are the time range and PromQL/query right? | Data exists but panel shows "No data" |
| **Data quality** | Are tags/cardinality/temporality/histograms valid? | Incorrect rates, totals, or percentiles |

### Prometheus Diagnostics

1. Send a sample AI request so the meter appears.
2. Read `/actuator/metrics` with an authorized identity.
3. Read `/actuator/prometheus` from a location reachable by the scraper.
4. Inspect scrape target status in Prometheus.
5. Query the metric in Prometheus using exact label names.
6. Check chart time range, scrape interval, series count, and cardinality alerts.

### OTLP Diagnostics

1. Check the `micrometer-registry-otlp` dependency and active registry bean.
2. Check URL/port/protocol, TLS/auth, and network egress.
3. Check whether the collector receives metrics on its metrics receiver.
4. Check collector pipeline processors/exporters and retry/drop errors.
5. Check backend ingestion and name/label mapping.
6. Monitor exporter metrics/logs (with sensitive data redacted) to spot persistent failures.

**Never turn 404/401/403 into 200 by opening every endpoint or disabling security.** Diagnose at the actual failing layer.

## 15. Controlling Privacy, Cardinality, and Storage Budget

Even "aggregate" metrics can leak data if tags come from free-form inputs. Before adding a new meter, answer:

- What is the metric name? What does it measure, and in what unit?
- Do tags have bounded, managed value sets?
- Is there personal data, order IDs, account IDs, or prompt text anywhere in the metric?
- Can it be aggregated by low-risk groups without personal IDs?
- How many combinations of tags × histogram buckets × service instances will exist?
- What are the export/scrape frequency and retention period?
- Which roles are permitted to view dashboards vs. raw telemetry?

For example, if a timer has 5 `operation` values, 4 `outcome` values, and 3 `environment` values, that already produces **60 label combinations** before multiplying by instances and histogram buckets. Adding a `userId` with 100,000 values multiplies series count far beyond its intended purpose.

For error count metrics, a label like `error_type=timeout/not_found/forbidden/other` is far more useful than `exception_message` containing arbitrary strings. Specific failures like `orderId=...` should be inspected in ACL-protected traces/log stores, not Prometheus labels.

### Sensitive Data in Tracing Is a Separate Problem

Restricting metric tags does not automatically filter raw prompts/completions out of traces. You may need to configure Micrometer Tracing, OpenTelemetry exporters, SDK logging, and storage under a dedicated privacy policy. A metrics registry is not a substitute for trace payload controls.

## 16. Connecting the Registry to Spring AI Quality Evaluation

Suppose the team locks a 100-case dataset covering FAQ questions, RAG edge cases, and tool calling. Two candidates:

- **Candidate A:** short prompt, `topK=4`, single model.
- **Candidate B:** prompt with detailed grounding instructions, `topK=8`, same model.

After running on the **same dataset, documents, fixtures, and rubric version**, illustrative results:

| Metric | A | B | Source of Truth |
|---|---:|---:|---|
| Factual correctness | 90/100 | 94/100 | Evaluator against references |
| Retrieval success | 88/100 | 93/100 | Gold evidence + observed retrieved docs |
| P0 hard gate failures | 0 | 0 | Tool events, criteria |
| p95 end-to-end latency | 1.7 s | 2.6 s | Metrics/backend + span traces |
| Average tokens | 820 | 1,420 | Provider usage if available |
| Estimated cost | N/A | N/A | Insufficient pricing/usage data to compute |

All values are **illustrative only**, not measurements from a live system.

Sound analysis:

1. The evaluator confirms B improves accuracy/grounding on the fixed suite.
2. The registry exports latency, error rates, and aggregate tokens to reveal trends.
3. Traces show whether B is slower due to retrieving more chunks, processing a longer prompt, or tool retries.
4. Cross-check versions of prompts, models, indexes, tool fixtures, and rubrics so configuration changes are not mistaken for regressions.
5. Compare against pre-established SLOs and budgets to decide whether the trade-off is acceptable.

**A better metrics export registry does not make the model answer more accurately.** Choosing a registry addresses telemetry reliability; choosing prompts, models, and retrieval addresses application quality.

## 17. Registry Configuration Acceptance Criteria

| Criterion | Practical Check |
|---|---|
| **Environment-matched registry** | Local/test never sends to production backend; prod uses approved registry |
| **Data reaches backend** | Prometheus scrape UP or collector/backend confirms ingestion |
| **Required meters exist** | Real meters appear after RAG/tool requests |
| **Clear names and units** | Timers in time units, counters increment logically |
| **Controlled cardinality** | No request/user IDs or prompts in labels |
| **Transport security** | Scrape endpoint or OTLP receiver is protected |
| **Reasonable telemetry latency** | Sampling/scrape/export step meets monitoring goals |
| **Histograms/SLOs** | Buckets verified; no runaway series cost |
| **No double counting** | Same event from two registries is not summed as one |
| **No sensitive content leaks** | Metrics/traces/logs audited against data policy |
| **Traceability** | Dashboards link cleanly to permissioned traces and case/evaluation results |
| **Post-upgrade stability** | Meter names, bindings, registry, and exporter tested after upgrades |

Telemetry release checks should be automated wherever possible: endpoint smoke tests, scrape/export tests in a staging environment, series count checks, network security checks, and tag verification.

## 18. Practical Exercise

You have a Spring Boot application using Spring AI to answer return policy questions with RAG and a read-only `get_order_status` tool. Requirements:

- Unit tests verify counter/timer recording without a network backend.
- Staging uses Prometheus.
- Production has an OpenTelemetry Collector receiving OTLP metrics; management endpoints must not be exposed to external users.
- QA wants to track p95 latency, total tool errors, token usage when provided by the provider, and FAIL regressions by severity.

Tasks:

1. Select registries for unit tests, staging, and production; state your rationale.
2. Add appropriate dependencies for each option. Avoid accidentally shipping staging exporters into production when unneeded.
3. Write staging configuration for `prometheus` and production configuration for OTLP, exposing only approved endpoints.
4. Run one simulated RAG request and one simulated tool request; verify meters appear in `/actuator/metrics` or the local registry.
5. In staging, test reading `/actuator/prometheus` and check scrape target health.
6. In a production-like test environment, verify the metrics receiver, exporter, and backend ingest OTLP data.
7. Record a custom `Timer` for `pipeline=rag/tool`, using only low-cardinality tags.
8. Configure or design histograms for latency and explain how p95 is computed at the backend.
9. List prohibited labels, including `promptText`, `userId`, `orderId`, `requestId`, and secret fields.
10. Run the same dataset with prompt A/B and compare relevance/factual correctness/hard gates alongside latency/tokens.

### Self-Check Questions

**Question 1:** `/actuator/prometheus` has no AI metrics yet still shows JVM metrics. Can we conclude the registry is broken?

**Not yet.** Check whether the AI path actually ran, Spring AI instrumentation/version, and provider usage support.

**Question 2:** OTLP metrics export succeeds, yet there are no distributed traces. Is that a contradiction?

**No.** The metrics registry and tracing bridge/exporter are two separate pipelines requiring separate configuration.

**Question 3:** Why does a `Timer` with a `caseId` tag across tens of thousands of IDs cause problems?

**Because** every label combination creates a new time series, increasing storage costs and risking detailed data exposure.

**Question 4:** B achieves 95% PASS, yet p95 latency exceeds the SLO. Should B be chosen automatically?

**No.** Quality, hard gates, latency, and cost must be balanced against criteria locked before the run.

## 19. Pre-Release Checklist

- [ ] Identified the backend/collector and protocol required per environment.
- [ ] Micrometer registry dependency matches Spring Boot with no extraneous exporters.
- [ ] Unit tests use local registries and never emit to real environments.
- [ ] Prometheus registry exposes a scrape endpoint when needed, and the endpoint is secured.
- [ ] OTLP registry has a valid receiver URL/protocol, TLS/auth, and backend pipeline.
- [ ] Verified the difference between pull/scrape interval and push/export step.
- [ ] Executed sample requests so AI meters appear rather than guessing meter names.
- [ ] Metric names/units/tags are clearly defined and documented.
- [ ] Individual IDs, prompts, responses, or personal data are never used as tags.
- [ ] Histograms and SLO thresholds fit sample size, latency, and series cost.
- [ ] Token usage comes from real sources; cost estimates use verified rate cards or remain blank.
- [ ] Metrics registry is not confused with a tracing backend or quality evaluation system.
- [ ] Smoke tests verify flow from app to Prometheus/Collector and confirm backend series storage.
- [ ] Dashboards cover errors/latency/tokens alongside relevance, factual correctness, and RAG/tool hard gates.
- [ ] Verified endpoint security, egress, management secrets, logs/traces, and retention.
- [ ] Recorded version metadata for the app, Spring Boot/Spring AI, registry, and evaluation run.
- [ ] Planned verification for registries, meter names, and histograms after every upgrade.

**Conclusion:** Registry configuration for Spring AI must be driven by each environment's needs and destination backend rather than merely adding a dependency. `SimpleMeterRegistry` suits local development and tests; Prometheus uses pull/scrape; OTLP fits push pipelines to a collector. Only by controlling cardinality, access permissions, export cadence, and provenance can metrics reliably track latency, tokens, and cost—combining with traces and evaluation datasets to diagnose quality regressions across prompt, model, and RAG/tool pipeline revisions.
