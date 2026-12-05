# Connecting Prometheus, Grafana, and Trace Storage Architecturally

## 1. Goal: From a Spring AI Call to an Investigable Dashboard

A Spring AI application answering policy questions via RAG may consist of an HTTP controller, a retriever, a vector store, a chat model, and a read-only order-status tool. After changing a prompt or adjusting document chunking, the team notices **p95 latency rose**, token consumption increased, and factual correctness on the evaluation suite dropped. Understanding why requires more than inspecting a single log line or turning on a lone dashboard.

In the **Telemetry Configuration** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module, we need to architect the telemetry data path:

- **Prometheus** collects and stores metrics to track trends in requests, errors, latency, resources, and model/RAG/tool meters where available.
- **A trace store** such as Grafana Tempo or Jaeger ingests and enables searching spans belonging to a specific request.
- **Grafana** queries these backends via **data sources** and helps drill down from aggregate charts to an individual call needing investigation.
- **The evaluation runner** scores relevance, fact checking, grounding, and tool correctness on a reference-backed suite, persisting results independently of telemetry sampling.

The three systems do not replace one another: **Grafana does not inherently scrape metrics or store traces**; Prometheus is not a span store; Tempo/Jaeger does not grade right vs. wrong answers. "Successfully connecting" them means **establishing a verified path from signal generation to backend storage and querying**, not merely installing three tools side by side.

### After This Lesson, You Will Be Able To

1. Distinguish the application, Actuator/Micrometer, Prometheus, OTLP Collector, trace storage, and Grafana.
2. Choose Prometheus scraping and OTLP tracing flows suited to local, staging, and production networks.
3. Write sample configurations for Spring Boot, Prometheus, Collector, and Grafana data sources.
4. Use PromQL to inspect request rate, error ratio, and p95 latency when valid histograms exist.
5. Understand how to link charts to traces via exemplars and trace-to-metrics without stuffing trace IDs into metric labels.
6. Correlate a FAIL Spring AI evaluation case with its trace, retrieved docs, and tool events.
7. Design security boundaries, retention, sampling, cardinality, and end-to-end tests.

## 2. Component Roles: Who Emits, Collects, Stores, and Visualizes?

| Component | Function | Typical Data | Note |
|---|---|---|---|
| **Spring AI application** | Executes RAG/model/tool flows and emits observations | Request timing, model/tool operations, errors | Does not guarantee every provider returns token usage |
| **Spring Boot Actuator + Micrometer** | Manages meters and exposes endpoints | `/actuator/metrics`, `/actuator/prometheus` | Exposure is not authentication |
| **Prometheus server** | Periodically scrapes targets and stores time series | Counters, histograms, gauges | Requires scrape config and reachable targets |
| **OpenTelemetry tracing bridge/exporter** | Creates spans and sends them over a protocol | Trace ID, span ID, duration, safe metadata | Needs sampling, propagation, and exporter |
| **OpenTelemetry Collector** | Receives, processes, and forwards telemetry | OTLP traces; optionally metrics/logs | Pipelines must actually be enabled |
| **Trace backend (Tempo/Jaeger)** | Ingests/stores/queries traces | Span graph of a request | Needs storage/retention and query endpoint |
| **Grafana** | Queries sources via data sources, visualizes, and investigates | Panels, Explore, links, alerts | Cannot invent data missing from backends |
| **Evaluation result store** | Stores cases, references, rubrics, scores, `traceRef` | PASS/FAIL, hard gates, `runId`, `caseId` | Gold labels never enter runtime prompts |

Critical architectural relationships:

- **Grafana → Prometheus API** to query metrics; never point a Grafana Prometheus data source at the app's Actuator endpoint.
- **Grafana → Tempo HTTP query API** to look up traces; never point a Grafana Tempo data source at OTLP ingest ports `4317`/`4318`.
- **Application → Collector/trace receiver** to ship spans; never send spans to the Grafana web UI address.
- **Prometheus → Actuator** to scrape metrics; Grafana does not replace Prometheus as the scraper in this architecture.

## 3. Reference Diagram: Metrics and Traces Travel Two Paths

```mermaid
flowchart LR
    U["User / Evaluation runner"] --> APP["Spring Boot + Spring AI"]
    APP --> R["RAG retriever / vector store"]
    APP --> L["Chat model / tools"]
    APP --> MIC["Micrometer Metrics"]
    APP --> TR["Micrometer Tracing / OTel exporter"]
    MIC --> ACT["Actuator /actuator/prometheus"]
    ACT -->|scrape| PROM["Prometheus: time-series DB"]
    TR -->|OTLP traces| COL["OpenTelemetry Collector"]
    COL -->|OTLP traces| TEMPO["Tempo / trace backend"]
    PROM -->|PromQL query| GF["Grafana dashboard"]
    TEMPO -->|trace search/query| GF
    APP --> RES["Evaluation results: gold + score + traceId"]
    RES -->|lookup trace reference| GF
```

**Metrics path:** Spring AI/Boot observations → Micrometer registry → Actuator Prometheus exposition → Prometheus server scrape → Grafana data source.

**Traces path:** Spring AI/Boot instrumentation → tracing bridge → OTLP exporter → Collector or trace receiver → Tempo/Jaeger → Grafana trace data source.

**Quality path:** runner prepares inputs/context/fixtures → app executes → evaluator compares against reference/rubric → result store records score and trace ID if captured. PASS/FAIL is never decided by whether a trace was sampled.

In another architecture, metrics could also travel via OTLP through the Collector into a compatible metrics backend with query APIs. This lesson uses **Prometheus scraping for metrics and OTLP/Tempo for traces** as the primary example because responsibility boundaries are crisp—not because other topologies are invalid.

## 4. Architectural Decisions Before Writing Config

Before adding dependencies or spinning up containers, clarify:

| Question | Decision to Document |
|---|---|
| Which Spring Boot/Spring AI versions are used? | Determines exact dependencies and tracing properties |
| Do Prometheus and Grafana already exist? | Avoid standing up duplicate collection stacks |
| How long and where should traces be retained? | Tempo/Jaeger serve a different role from the Collector |
| Can app and scraper/collector reach each other? | Pull requires inbound to app; push requires outbound to receiver |
| Which environments exist? | Local, staging, production, and data classification |
| Which metrics must be monitored? | Request rate/error ratio, latency, provider/tool failures, resource usage |
| What trace granularity is needed? | HTTP, model, retrieval, tool, retries, and fallbacks |
| What does AI evaluation require? | Dataset/rubric versions, failure labels, trace correlation, cost/tokens |
| What security constraints apply? | Auth, TLS/mTLS, private ingress, secrets, data residency |
| What series/span volume and retention fit the budget? | Sampling, buckets, scrape interval, storage |

### Selection Matrix

| Context | Metrics | Traces | Visualization |
|---|---|---|---|
| Local learning with synthetic data | Local Prometheus or in-memory | Local Collector + Tempo or local Jaeger | Local Grafana if needed |
| Production-like staging | Prometheus scrape over internal network | OTel/OTLP → Collector → trace backend | Staging Grafana |
| Existing production Prometheus | Prometheus, optionally with long-term store | Collector → Tempo/Jaeger per infra | Grafana with RBAC |
| Existing production OTLP gateway | OTLP metrics → collector → compatible metrics backend | OTLP traces → collector → trace backend | Grafana wired to both data sources |
| Organization using Zipkin | Prometheus | Brave/Zipkin reporter → Zipkin | Grafana + matching data source if used |

Production requires accounting for HA, data limits, networking, retention, scaling, quotas, and recovery. **Simple local examples are not drop-in production blueprints.**

## 5. Step One: Preparing Metrics in a Spring Boot + Spring AI App

For a **Spring Boot 3.x application using compatible dependency management/BOM**, basic setup typically starts with:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

With Maven:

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

Example `application-staging.yml` **to be used only when Actuator metrics are protected by network/access controls**:

```yaml
spring:
  application:
    name: spring-ai-quality-service

management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  endpoint:
    health:
      show-details: never
  metrics:
    tags:
      application: spring-ai-quality-service
      environment: staging
    distribution:
      percentiles-histogram:
        http.server.requests: true
```

Explanation:

- `health` serves liveness/readiness checks via health indicators—**not quality evaluation**.
- `metrics` allows inspecting internal meter names when authorized.
- `prometheus` provides the exposition format for Prometheus servers to scrape.
- Both `application` and `environment` labels have bounded value sets suitable for aggregation.
- Enabling a histogram on `http.server.requests` lays the groundwork for computing percentiles from buckets **when supported by the meter/registry/version and buckets actually appear**.

**Version note:** Spring Boot 4.x introduces changes in starters and observability auto-configuration. Consult documentation for your **exact application version** to verify dependencies and properties. Never mix a random Boot 3.5 property set with Boot 4 dependencies expecting it to work.

### Verifying Directly on the Application

In a local/staging environment with proper access:

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/prometheus
```

Reading `/actuator/prometheus` should return **plain-text exposition**, not a response from Grafana or Tempo. Some meters (especially per-AI-request ones) appear only after the operation executes. Do not assume every Spring AI version emits identical metric names for chat models or tools.

## 6. Step Two: Configuring Prometheus to Scrape the Right Application

Prometheus pulls metrics over HTTP from **an address reachable from Prometheus's perspective**. Example `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: spring-ai
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["spring-ai-app:8080"]
        labels:
          environment: staging
```

`spring-ai-app:8080` and `staging` illustrate an internal network. In Docker Compose, the hostname may be the service name; in Kubernetes, use a Service or appropriate service discovery. If Prometheus runs inside a container, `localhost:8080` refers to the **Prometheus container**, not the app on the host machine.

### Meaning of `job_name`, `instance`, and Labels

| Attribute | Purpose | Caution |
|---|---|---|
| `job="spring-ai"` | Groups targets belonging to one scrape job | Does not prove AI requests ran |
| `instance` | Distinguishes individual scrape targets | Changes when pods/hosts rotate |
| `environment` | Separates staging/production | Use a fixed taxonomy |
| `application` | Groups by application | Never put user IDs into an app label |
| `status`/`uri` when present | Diagnoses HTTP requests | Avoid raw URIs embedding real IDs |

Never put `promptText`, `userId`, `orderId`, `caseId`, or per-request `traceId` into Prometheus labels. Cardinality grows with traffic and risks exposing sensitive data.

### Verifying from the Prometheus Side

Procedure:

1. From Prometheus's own network namespace, test reaching the Actuator endpoint with an authorized identity.
2. Open the targets page or authorized API/CLI; confirm the target is `UP` and `lastScrape` is recent.
3. Query `up{job="spring-ai"}`; a value of `1` means **the scrape succeeded at that moment**, not that AI quality is good.
4. Locate actual HTTP/JVM series and fire a request to watch them increment.
5. Check scrape errors, sample limits, timeouts, and auth settings if the target is not `UP`.

**Security:** `management.endpoints.web.exposure.include` is not authentication configuration. Restrict `metrics`/`prometheus` access strictly to Prometheus or operations via network policies, proxies, TLS/mTLS, or security filter chains. Never open all of Actuator just to get a scrape working.

## 7. Step Three: Writing Meaningful PromQL Without Guessing Meter Names

The examples below **assume** Prometheus actually stores series from an HTTP meter named `http_server_requests_seconds_count` and `http_server_requests_seconds_bucket`. Verify exact series names on your server, as versions and instrumentation can differ.

### 7.1. Checking Scrape Target Health

```promql
up{job="spring-ai"}
```

A value of `0` or missing series points to scrape/discovery or monitoring config issues—not yet sufficient evidence of a provider/model failure.

### 7.2. Request Rate per Second

```promql
sum(rate(http_server_requests_seconds_count{job="spring-ai"}[5m]))
```

`rate` computes **per-second counter increase over a 5-minute window**, not total request count. Enough samples must exist within the window; right after app startup, data may be too sparse for a stable rate.

### 7.3. HTTP 5xx Error Ratio

```promql
sum(rate(http_server_requests_seconds_count{job="spring-ai",status=~"5.."}[5m]))
/
clamp_min(sum(rate(http_server_requests_seconds_count{job="spring-ai"}[5m])), 1e-12)
```

`status=~"5.."` assumes the meter carries an HTTP status label. If the application returns HTTP 200 containing an inaccurate AI response or a tool error masked by a fallback, the HTTP 5xx ratio stays low. Dedicated quality metrics are therefore essential.

### 7.4. Estimating p95 HTTP Latency from a Histogram

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{job="spring-ai"}[5m])
  )
)
```

Key conditions:

- Histogram buckets must be instrumented and exported, not merely a summary timer.
- This is **an estimated p95 from buckets**, dependent on bucket boundaries and sample size.
- The expression aggregates across instances; to view per route/status, include valid grouping labels in `sum by (...)`.
- **Never sum durations of parent/child spans** to compute total latency; nested spans overlap in time.
- With native histograms or different registries, the query must adapt; inspect real series first.

### 7.5. Avoiding Confusion Between Technical Dashboards and Quality Scoring

| Prometheus Metric | Valid Conclusion | Cannot Conclude Automatically |
|---|---|---|
| HTTP throughput | Traffic rose/fell | Whether answers have high relevance |
| 5xx error ratio | Instrumented HTTP server errors | Whether the model hallucinated |
| p95 latency | Time distribution for the meter | Whether retriever or model caused slowness without traces |
| JVM memory/GC | Resource pressure | Whether a case's gold answer is right or wrong |
| Aggregate token usage, if present | Reported/measured model usage | Exact cost without a rate card |

PromQL must be paired with traces and evaluation results to analyze both **operations** and **quality**.

## 8. Step Four: Generating Spans and Shipping Them to Trace Storage

With **Spring Boot 3.x** using compatible dependency management and OpenTelemetry, a common tracing setup is:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

Example `application-local.yml`:

```yaml
spring:
  application:
    name: spring-ai-quality-service

management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
```

In this example:

- `management.otlp.tracing.endpoint` is the **OTLP/HTTP traces** endpoint for compatible Boot 3.x setups; never configure this URL as a Prometheus data source.
- `otel-collector` is a hypothetical service name on the same private network. When running directly on a host, the address may differ; one container cannot reach another container via its own `localhost`.
- `sampling.probability: 1.0` suits **local/staging with synthetic data**, not a production default.
- Spring Boot **4.x** changes tracing starters/properties—for instance using `management.opentelemetry.tracing.export.otlp.endpoint`; consult documentation for your exact running version and never mix versions.

**OTLP/HTTP differs from OTLP/gRPC:** HTTP conventionally uses `4318/v1/traces`; gRPC conventionally uses port `4317` without appending HTTP paths the same way. Changing only the port without changing the protocol causes 404, 405, or connection errors.

### Expected Span Model When the App Is Instrumented

```text
HTTP POST /ask
  -> app.ai.answer
     -> rag.retrieve
        -> vector.search
     -> model.call
     -> tool.get_order_status
        -> HTTP client to order service
     -> model.call
```

This is an **architectural pattern**, not a promise that Spring AI always emits these exact span names. Some steps require a custom `Observation`, and exact span counts depend on provider, advisor/tool types, streaming, retries, and framework settings.

## 9. Step Five: Collector Forwarding Traces to Tempo/Jaeger

In an illustrative stack, the app sends spans over OTLP/HTTP to the OpenTelemetry Collector; the Collector batches them and forwards to **Tempo's distributor OTLP receiver**. Illustrative Collector configuration for a **modern Collector version**:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  otlp_http/tempo:
    endpoint: http://tempo:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_http/tempo]
```

Key details:

1. The Collector **listens** on its own port `4318`; Tempo **listens** on Tempo's OTLP port. Both ports may share the same number yet reside on **different containers/hosts**.
2. `otlp_http/tempo.endpoint` in this example is the **base URL** of Tempo's OTLP/HTTP receiver; the exporter automatically appends `/v1/traces`. Do not include `/v1/traces` in the base URL and produce a duplicated path.
3. The component name `otlp_http` matches modern Collector documentation; older distributions/versions may still use the `otlphttp` alias. Verify against your binary.
4. Tempo must **enable its OTLP/HTTP receiver** on the distributor; having Tempo's HTTP query port open does not mean ingestion is ready.
5. Receivers and exporters only run when **referenced in `service.pipelines.traces`**.
6. `0.0.0.0` should only be used inside a restricted private network/firewall. Single-host local setups can bind loopback; production needs TLS/auth and proper network boundaries.

This is a **Collector pipeline snippet**, not a complete production Tempo deployment. Tempo requires storage configuration, ingestion limits, and an operational mode suited to its version; production must plan for HA, durable storage, indexing/retention, authentication proxies, and sizing.

### Distinguishing Tempo Ingest vs. Tempo Query

| Connection | Destination | Meaning |
|---|---|---|
| App → Collector | `http://otel-collector:4318/v1/traces` | OTLP/HTTP export |
| Collector → Tempo receiver | `http://tempo:4318` base endpoint in example | Span ingestion |
| Grafana → Tempo | `http://tempo:3200` (common HTTP query API) | Querying/searching traces |

Addresses may vary by deployment and reverse proxy. **Never set `http://tempo:4318` as Grafana's Tempo data source URL** if that port is strictly for ingestion.

### Choosing Jaeger

Jaeger is an alternative or existing trace backend. When using Jaeger:

- Verify whether your Jaeger version ingests OTLP/HTTP, OTLP/gRPC, or another reporter.
- Point the Collector exporter to the **matching ingest port**, never the web UI port.
- Configure the matching Grafana data source/query endpoint if viewing traces in Grafana.
- Maintain consistent sampling, context propagation, permissions, and retention policies.

Do not treat the Collector, Jaeger, and Tempo as three names for the same process.

## 10. Step Six: Creating Grafana Data Sources for Prometheus and Tempo

Grafana uses **one data source for metrics** and **one data source for traces**. They can be configured in the UI or via versioned provisioning files.

Example `provisioning/datasources/observability.yml` on a Compose/Kubernetes network where hostnames resolve:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus
    uid: prom
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true

  - name: Tempo
    uid: tempo
    type: tempo
    access: proxy
    url: http://tempo:3200
    isDefault: false
```

**This configures data sources; it does not stand up Prometheus or Tempo.** Both backends must exist, hold data, and be network-reachable from the Grafana server. `access: proxy` means queries originate from the **Grafana server**, so `localhost` there means the Grafana server/container—not the user's browser machine.

### Grafana UI: How to Verify

1. Open Grafana's Connections / Data Sources administration page.
2. Select **Prometheus** and set the Prometheus query API URL, e.g., `http://prometheus:9090`.
3. Select **Tempo** and set the Tempo query API URL, e.g., `http://tempo:3200`.
4. Test connectivity using the built-in test button.
5. In **Explore**, query `up{job="spring-ai"}` against Prometheus; search Tempo for traces by service name and request time window.
6. If data sources are provisioned via YAML, update the provisioning file rather than expecting UI overrides to stick.

Grafana menu names can change across versions; the core check remains that **the Prometheus API returns metrics and the Tempo query API returns traces**.

### Commonly Confused URLs

| Mistake | Consequence | Address to Use |
|---|---|---|
| Grafana Prometheus data source points to `/actuator/prometheus` | App lacks the Prometheus query API | URL of the **Prometheus server** |
| Grafana Tempo data source points to `tempo:4318` | Typically OTLP ingestion only | **Tempo query API** URL |
| Collector traces exporter points to `grafana:3000` | Grafana UI is not a traces receiver | Tempo/Jaeger receiver with right protocol |
| Prometheus scrapes `grafana:3000` for AI metrics | Misses the application's meters | **Application's** Actuator Prometheus endpoint |

## 11. From Dashboard to Trace: Correlation Does Not Happen Automatically

Two linking directions are commonly discussed:

1. **Metric → trace:** jumping from a chart datapoint to a specific trace, typically via **exemplars**.
2. **Trace → metric:** jumping from a span in Tempo to a Prometheus panel/query for the corresponding service.

Both capabilities must be configured explicitly; they do not appear merely because Prometheus and Tempo both live in Grafana.

### 11.1. Exemplars: Datapoints Carrying Trace References

An exemplar attaches a **trace ID** to a specific observation within a metric series, letting users open the related trace. For this to work, all of the following must align:

- Instrumentation and tracing context exist to emit exemplars when the meter is recorded.
- Registry and exposition format support exemplars, typically requiring **OpenMetrics** with Prometheus.
- Prometheus/server and the scrape/ingest pipeline retain exemplars.
- Grafana's Prometheus data source configures an **exemplar trace ID destination** pointing to Tempo or the right trace data source.
- The corresponding trace was **sampled, exported, and retained** in the backend.

**Not every datapoint carries an exemplar**, and not every exemplar points to a trace that still exists after sampling/retention.

Example **optional addition** to the Prometheus data source config above when supported by your platform:

```yaml
jsonData:
  exemplarTraceIdDestinations:
    - datasourceUid: tempo
      name: traceID
```

This is a **nested fragment inside a Prometheus data source definition**, not a standalone YAML file. The `traceID` label name must match actual exemplar labels; inspect the payload rather than guessing if your stack uses a different name.

**Security and cardinality note:** trace IDs inside exemplars are not the same as attaching `traceId` as an ordinary label on every Prometheus series. Never put trace IDs into meter tags to force manual linking.

### 11.2. Trace → Metrics

Inside the Tempo data source, Grafana supports configuring **trace-to-metrics**: jumping from a span carrying `service.name` to a known Prometheus query. This requires:

1. A working Tempo data source.
2. A working Prometheus data source.
3. Service names and metric labels matching via mapping rules.
4. Corresponding meters present in Prometheus.
5. Grafana permissions allowing link configuration and queries.

Do not confuse trace-to-metrics with **Tempo's metrics generator**. Trace-to-metrics links to pre-existing metrics; the metrics generator is an additional pipeline that derives span metrics/service graphs from trace data.

If links exist yet queries show "No data," check **time range**, service labels, metric names, label mapping, and sampling—do not assume the backend lost traces.

### 11.3. Trace → Logs When Loki or a Log Backend Exists

If logs are collected, you can extend linking to **Loki** or another log data source. Bidirectional linking requires safe correlation data in logs (usually trace ID) plus configuration on both Tempo and the log data source in Grafana. This is an **optional extension**; this lesson does not require deploying Loki.

Never capture raw user messages or API secrets just to enable trace-to-log jumps.

## 12. Designing Dashboards Around Investigative Questions, Not Panel Count

A useful dashboard should answer actionable **operational and quality** questions:

| Panel or View | Source | Question Answered |
|---|---|---|
| Request rate and volume | Prometheus HTTP counters | How is traffic changing? |
| Error ratio by status class | Prometheus | Are infrastructure or provider errors rising? |
| p50/p95 request latency | Prometheus histograms/timers | Are users waiting longer? |
| JVM/CPU/GC/memory | Prometheus/Actuator | Is there resource contention? |
| Retriever latency and chunk count | Micrometer/custom meters | Which RAG stage added load? |
| Model duration and token usage | Spring AI observations/usage if available | Is the model slower or consuming more tokens? |
| Tool calls/errors/retries | Micrometer + tool events | Is the tool backend unstable? |
| Trace waterfall | Tempo/Jaeger | Where was one specific request slow or anomalous? |
| Quality PASS/FAIL, hard gates | Evaluation result store, separate dashboard, or aggregate metrics | Did prompt/model changes regress output quality? |

**Never build a cost panel** solely from prompt character counts. When a provider omits token usage, report "unmeasured" and investigate why usage data is missing.

### Choosing Labels with Analytical Value

Use small, bounded value sets such as `application`, `environment`, `operation=rag/tool`, `outcome=success/error`, and normalized `model_family`. Avoid dimensions carrying user data or growing unboundedly.

### Multi-Layered Latency

HTTP p95 measures end-to-end application time at the instrumented HTTP layer. Model call duration is a subset; retrieval and tool spans may be nested or parallel. Never sum all span durations and treat the total as user wait time.

For streaming, distinguish **time-to-first-token** from total time to stream completion if the system actually measures them.

## 13. Connecting Spring AI Evaluation Results to Metrics and Traces

Prometheus and Tempo do not inherently know the **"reference answer"** of a test case. The evaluation runner must persist:

```yaml
evaluationResult:
  runId: eval-2026-11-27-prompt-b
  attemptId: attempt-0007
  caseId: rag-return-missing-time-014
  caseRevision: 2
  datasetVersion: "1.4.0"
  rubricVersion: "rubric-v3"
  candidate:
    promptVersion: prompt-b
    modelConfigVersion: model-config-9
    retrievalIndexVersion: policy-index-7
    toolFixtureVersion: fake-orders-v3
  quality:
    relevance: 0.92
    factualCorrectness: 0.0
    noUnsupportedClaim: false
    passed: false
  observability:
    traceId: "opaque-example-trace-id"
    latencyMs: 2430
    inputTokens: null
    outputTokens: null
    estimatedCost: null
```

**All values above are illustrative**, not records from a real run. `null` means no measurement source was available—not zero. The schema is project-defined, not a default Spring AI response.

**Version fields govern comparison validity.** If prompt A ran on dataset `1.3.0` while B ran on `1.4.0` with updated labels, PASS differences do not isolate prompt quality. Run A/B comparisons on the same dataset, source snapshot, fixtures, and rubric whenever analyzing regressions.

### Workflow from a FAIL Case to Its Trace

1. Open the result for `rag-return-missing-time-014`: `noUnsupportedClaim=false`.
2. Retrieve the `traceId` from the result store **if the trace was saved**.
3. Open the Tempo/Jaeger trace in Grafana.
4. Check which sources the retriever returned and whether the policy version matched.
5. Check whether `get_order_status` returned `deliveredAt=null` or other data.
6. Check whether the model asserted a delivery timestamp beyond available evidence.
7. Pinpoint whether the defect lies in retrieval, context-transforming middleware, the model, or the tool adapter.
8. Fix the right component, then rerun **the failing case and control cases**; watch whether latency/tokens changed.

If the trace was unsampled or expired past retention, the FAIL verdict remains **valid** provided the runner saved outputs, retrieved evidence, and required tool events. Never fail a case merely because a trace is absent.

### Data That Must Stay Out of Prometheus

Never create metric tags with per-run `runId`/`attemptId`/`caseId` values just to link to dashboards: cardinality explodes, inflating storage and risking leaks. Keep those links in **permissioned result stores and trace backends**, exporting only aggregate counts by task type/severity/outcome if operationally useful.

## 14. A/B Comparison: Evaluating Trade-offs Between Accuracy and Latency

Suppose on the same locked 100-case suite, Candidate A retrieves 4 chunks while B retrieves 10 chunks. Hypothetical results:

| Criterion | A | B | Measurement Method |
|---|---:|---:|---|
| Factual correctness | 89/100 | 94/100 | Evaluator using independent references |
| P0 hard-gate FAILs | 0 | 0 | Tool events and safety criteria |
| p95 HTTP latency | 1.7 s | 3.0 s | Verified Prometheus histogram |
| Average model calls | 1.2 | 1.5 | Traces/metrics by flow |
| Average input tokens | 780 | 1,460 | Provider usage if available |
| Estimated cost | Uncalculated | Uncalculated | Insufficient pricing/usage data |

**These figures only illustrate result-reading technique.** B may improve grounding while breaching the latency SLA. To decide, inspect quality, P0 hard gates, tokens/cost, latency, and operational capacity together.

### Concrete Investigation Steps

- **Prometheus:** confirm p95 rose on the exact route/service over the comparison window.
- **Tempo:** inspect A/B traces for similar requests, counting tool retries, retrieval time, and model time.
- **Evaluation store:** inspect FAIL→PASS and PASS→FAIL transitions, evidence sources, rubrics, and index versions.
- **Controlled experimentation:** if prompt, model, `topK`, and tool adapter all changed at once, you cannot attribute the shift to a single change.

A polished dashboard is only useful when measurements and ground truth have **clear definitions**.

## 15. Securing the Telemetry Path End-to-End

Every hop in this architecture carries distinct risks:

| Connection/Surface | Risk | Mitigation |
|---|---|---|
| Prometheus → Actuator | Exposing other management endpoints | Expose only needed `health/metrics/prometheus`, auth + network ACL |
| App → Collector | Spans containing prompts/PII, outbound auth tokens | TLS/mTLS, restrict raw capture, egress policy |
| Collector → Tempo | Traces intercepted in transit | TLS, receiver auth, or private channel |
| Grafana → Prometheus/Tempo | Exposed data source credentials, broad query privileges | RBAC, secret provisioning, TLS, auditing |
| Grafana UI | Users viewing all metrics/traces | Appropriate accounts/roles/teams, anomaly access alerts |
| Trace attributes | `userId`, `orderId`, raw tool responses | Metadata allowlist; redaction before export |
| Prometheus labels | User inputs, request IDs, unbounded cardinality | Standardized tags and quotas |
| Logs/Collector debug | Copies of prompts/responses or headers | Never enable raw debug in production |
| Evaluation results | References/gold answers leaking into runtime | Isolate evaluator from application; enforce permissions |

**Never expose Tempo ingestion ports or Prometheus/Grafana management endpoints publicly just to test connectivity.** Self-managed Tempo should not be assumed to enforce full authentication out of the box; production requires authentication at proxies/gateways and the network layer.

### AI Data Requires Dedicated Handling

Prompts, retrieved chunks, tool arguments/results, and completions can contain PII, secrets, or policy-restricted data. Ideally, capture only diagnostic metadata; if storing raw content is strictly required for investigation, enforce dedicated access control, purpose limitation, and retention.

**Sampling is not anonymization.** Even keeping 1% of traces can still leak tokens or user details inside a retained span.

### Labeling Rules to Prevent "Cardinality Explosion"

If a metric has 3 `operation` values, 3 `environment` values, and 4 `outcome` values, that yields up to 36 combinations before multiplying by instances and histogram buckets. Adding a unique `requestId` across millions of requests causes series count to skyrocket.

Metric labels must have bounded, reviewed value sets; keep trace IDs and case IDs in request-level queryable stores, not Prometheus time series.

## 16. Sampling, Scrape Intervals, Histograms, and Retention

| Mechanism | Applies To | Goal | Common Mistake |
|---|---|---|---|
| **Prometheus scrape interval** | Metrics | Time-series freshness | Too sparse misses short spikes; too frequent adds load |
| **Metric histogram buckets** | Timers/distributions | Compute p95 and SLOs from buckets | Too many buckets + labels |
| **Trace sampling** | Traces | Control span volume | Missing critical requests or biasing samples |
| **Collector batch/queue** | Telemetry pipeline | Reduce overhead, absorb bursts | Drops under overload or misconfigured retries |
| **Metrics retention** | Prometheus/Mimir/... | Historical trends | Short retention blocks long-term comparisons |
| **Trace retention** | Tempo/Jaeger | Investigate specific requests | Old trace IDs evicted from storage |
| **Evaluation retention** | Result store | Compare releases/failing cases | Retaining private data too long or losing provenance |

Never use **p95 of sampled traces** as production p95 when sampling prioritizes errors/slow requests. Use properly instrumented metric histograms over the full distribution for SLOs; use traces to explain specific points.

### Notes on Using Exemplars

Exemplars can carry trace IDs to jump to specific traces, yet traces may be dropped or expired. Design graceful fallbacks: dashboards still render metrics, and the result store retains QA verdicts even when a trace link is unavailable.

## 17. Separating Environments: Local, Staging, and Production

| Environment | Appropriate Setup | How to Verify |
|---|---|---|
| **Local** | Mock app, local Prometheus, Grafana, Collector, Tempo or test backend | Run 1 RAG case + 1 tool case; verify end-to-end |
| **Staging** | Production-like, synthetic sources/fixtures, locked versions | Verify scrapes, data sources, trace propagation, security |
| **Production** | HA/retention, TLS, auth, private networks, alerts, budgeted sampling | SLOs, exporter errors, alerts, and access controls |

Production may use a long-term Prometheus-compatible metrics store and managed trace storage. **Grafana does not have to talk directly to a single Prometheus instance**, provided the data source query API is compatible and authorized.

### Availability of the Monitoring Stack Itself

If the Collector or Prometheus goes down, an AI application should not normally stop serving responses just because observability is temporarily unavailable (unless strict product audit rules require it). Instead:

- Monitor scrape/export failure rates, lag, and dropped spans.
- Use appropriate queues/batches/timeouts so request threads do not block.
- Alert on target down, telemetry pipeline outage, and storage exhaustion.
- Interpret blank charts in Grafana as **unverified telemetry**, never assuming the service is healthy.

## 18. End-to-End Verification Procedure Across Every Hop

Do not stop at checking that Grafana's home page loads. Using **synthetic data** and an instrumented app:

1. **App:** verify Actuator returns exposition text on the right host/port/path without leaking sensitive content.
2. **Prometheus:** from the scraper's network, confirm the target is `UP` and HTTP/JVM meters are queryable.
3. **Grafana metrics data source:** verify the Prometheus **server** URL, Test connection, and run `up{job="spring-ai"}` in Explore.
4. **App tracing:** verify tracing bridge/exporter presence and sufficient sampling for the test request.
5. **Collector receiver:** confirm the app sends OTLP over the right HTTP/gRPC port/path and Collector receives spans.
6. **Collector exporter:** confirm the traces pipeline is enabled, not dropping spans, and forwards to Tempo's receiver.
7. **Tempo storage/query:** confirm traces are searchable by service/time/trace ID via the query API.
8. **Grafana Tempo data source:** verify the Tempo query API URL and open a trace.
9. **Correlation:** open a trace from an exemplar if enabled, or look up by `traceId` from the result store.
10. **Spring AI evaluation:** run a RAG or tool test case, compare against reference, and persist score and trace ID.
11. **Security:** verify from an unprivileged client that sensitive metrics/traces cannot be accessed.
12. **Fault tolerance:** simulate scrape down / exporter timeout in staging and verify alerts fire without crashing the app.

### Sample Report Fields for a Smoke Test

```yaml
telemetrySmokeTest:
  environment: staging
  application: spring-ai-quality-service
  appRelease: demo-release-01
  metrics:
    actuatorPrometheusEndpoint: reachable_authorized
    prometheusTarget: up
    grafanaPrometheusQuery: success
  traces:
    collectorReceiver: received
    tempoQuery: success
    grafanaTraceView: success
    tracePropagation: verified
  privacy:
    rawPromptInTags: false
    secretsInSpanAttributes: false
  evaluation:
    caseId: demo-rag-case-01
    scoreRecorded: true
    traceReferenceRecorded: true
```

This is an **illustrative report template**, not real executed checks. In practice, every `success/up/verified` status must link to execution evidence and an accountable owner.

## 19. Diagnostic Table When Dashboards Lack Data or Links Break

| Symptom | Possible Failing Layer | What to Check |
|---|---|---|
| `/actuator/prometheus` returns 404 | App/registry/exposure | Prometheus registry, dependencies, base path, port |
| `/actuator/prometheus` returns 401/403 | Security | Scraper identity, RBAC, proxy; do not disable auth |
| App has metrics, yet target is DOWN | Network/scrape | Can Prometheus reach hostname/port/path/TLS? |
| Prometheus has series, Grafana shows No data | Grafana data source/query | Prometheus URL, time range, query, labels |
| Grafana Prometheus data source points to Actuator | Wrong backend role | Point to Prometheus query API |
| Prometheus lacks AI metrics | Instrumentation/usage | Did AI requests run? Does framework/provider emit that meter? |
| Grafana has metrics, but no traces | Tracing pipeline | Bridge, exporter, sampling, collector, Tempo |
| Collector receives spans, Tempo shows none | Exporter/receiver/storage | Tempo OTLP receiver, pipeline, network, retention |
| Grafana Tempo data source gets 404 | Wrong query URL | Do not use the OTLP ingest port as query URL |
| Tool spans split into another trace | Propagation | HTTP client, W3C `traceparent`, async/queues |
| No exemplar links | Instrumentation/format/Grafana | OpenMetrics exemplars, `traceId` labels, data source mapping |
| Exemplar exists, trace gives 404 | Sampling/retention | Was trace kept, still within retention, and allowed by RBAC? |
| p95 spikes, yet picked trace looks fast | Sampling/representativeness | Inspect aggregate histogram and multiple related traces |
| Metric series count spikes sharply | Cardinality | Do tags include request/user IDs or prompts? |
| Token/cost panel empty | Usage/pricing | Does provider return usage and do rate cards exist? |
| Grafana fails to connect from container | DNS/network namespace | Does `localhost` resolve to the right host? |
| Dashboard double-counts A and B | Duplicate exporters | Parallel Prometheus scrape + OTLP merged wrongly |

### One-Way Investigation Strategy

**Metrics:** app meter → Prometheus endpoint → scrape target → Prometheus query → Grafana panel.

**Traces:** app span → exporter → collector receiver → collector exporter → Tempo ingest/storage → Tempo query → Grafana trace view.

Follow the chain in order and change only one configuration variable at a time when possible. Editing UI queries will not fix an exporter sending the wrong protocol.

## 20. Practical Exercise: Building Monitoring for a RAG and Tool Assistant

Suppose a Spring AI application exposes two flows: answering return policy questions via RAG and checking order status via a read-only `get_order_status` tool. The evaluation suite includes one FAQ case, one RAG case lacking evidence, and one `NOT_FOUND` tool case.

**Architecture requirements:** staging uses Prometheus to scrape metrics, Collector receives OTLP traces and forwards to Tempo, and Grafana visualizes both sources. No real customer data is used.

Tasks:

1. Draw the metrics/traces/evaluation paths following the diagram in Section 3, annotating ports and paths.
2. Add Actuator and the Prometheus registry to the app; configure protected endpoint access.
3. Write a Prometheus scrape config targeting the app instance on the internal network.
4. Add the tracing bridge/exporter matching your Spring Boot version; configure OTLP/HTTP to the Collector.
5. Stand up a Collector with a traces pipeline exporting to Tempo's receiver, and verify Tempo storage/query.
6. Provision two Grafana data sources with distinct UIDs; test Explore for metrics and trace search.
7. Build panels for request rate, error ratio, and p95 based on meters/histograms actually emitted.
8. Send a test case and open its trace; record how many model/retrieval/tool spans actually appear.
9. Inject a `NOT_FOUND` tool error in the fixture; evaluate from tool events/reference rather than HTTP 5xx alone.
10. If exemplars are available, enable Prometheus → Tempo links and confirm the trace resolves; otherwise, use `traceId` from the evaluation result.
11. Run prompt A/B on the same dataset/rubric; compare PASS/FAIL, hard gates, p95, tokens, and trace bottlenecks.
12. Test security from an unprivileged client, check series cardinality, and confirm exporter failures do not hang the app when Collector disconnects.

### Self-Check Questions

**Question 1:** Why shouldn't Grafana's Prometheus data source be set to `http://app:8080/actuator/prometheus`?

**Because** that URL serves exposition text for Prometheus scraping, not the Prometheus query API Grafana requires.

**Question 2:** Tempo receives traces on port 4318; should Grafana use `http://tempo:4318` as its query data source?

**No.** Grafana needs Tempo's query API URL (e.g., `http://tempo:3200` in the corresponding topology).

**Question 3:** Metrics look healthy, yet a RAG test case gives the wrong policy. Can Prometheus score factual correctness instead of the evaluator?

**No.** You need references, evidence, and a rubric; metrics only report operational state and instrumented counts/timings.

**Question 4:** An exemplar carries a trace ID, yet clicking it returns 404. Is that definitely a model bug?

**Insufficient evidence.** Check data source mapping, sampling, retention, ingestion, and trace access permissions.

**Question 5:** A QA case fails due to an unauthorized write tool call, yet its trace was dropped by sampling. Should it be flipped to PASS?

**No.** Hard gates must be graded from observed tool events/state independently persisted by the runner.

## 21. Pre-Deployment and Release Checklist

- [ ] Clearly understand that Prometheus stores **metrics**, Tempo/Jaeger stores **traces**, and Grafana **queries** them via data sources.
- [ ] Identified Spring Boot/Spring AI versions and which instruments are actually available.
- [ ] Prometheus registry and Actuator endpoints are enabled/exposed properly with access protection.
- [ ] Prometheus scrape config points to the right app targets and metrics path.
- [ ] Prometheus target is `UP`; HTTP/JVM series and required meters appear after requests.
- [ ] Histogram p95 is used only when buckets and sample sizes are verified.
- [ ] Tracing bridge/exporter and sampling are configured separately with matching protocol/receiver.
- [ ] Collector enables the traces pipeline and forwards cleanly to Tempo/Jaeger ingest.
- [ ] Tempo/trace backend has appropriate query/storage/retention and access controls.
- [ ] Grafana Prometheus data source points to the Prometheus query URL, not Actuator.
- [ ] Grafana Tempo data source points to the Tempo query URL, not OTLP ingest.
- [ ] Can open an end-to-end trace across application/model/retriever/tool where supported by instrumentation.
- [ ] Verified propagation across services/threads/queues if used by the application.
- [ ] Exemplars or trace-to-metrics are configured and tested if fast correlation is needed.
- [ ] Do not assume every metric point has an exemplar or every trace ID remains stored.
- [ ] Metric labels use only low-cardinality values and exclude user data.
- [ ] Raw prompts, model completions, RAG contents, tool payloads, and secrets do not leak into telemetry beyond approved scope.
- [ ] Collector/Prometheus/Tempo/Grafana are restricted by network controls, TLS/auth/RBAC, and auditing.
- [ ] Monitoring pipeline alerts on scrape/export failures, dropped spans, and storage pressure.
- [ ] Evaluation PASS/FAIL/hard gates are persisted independently of sampling, with references and provenance.
- [ ] Prompt/model/RAG comparisons preserve identical dataset/rubric/tool fixture versions.
- [ ] Token usage and estimated cost are displayed only with reliable measurements/rate cards.
- [ ] Local/staging/prod maintain separate configs, rollout/rollback procedures, and post-upgrade smoke tests.

### Official Reference Sources

Match configuration against the exact deployed product versions:

- Spring Boot Actuator metrics and Prometheus: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Prometheus scrape configuration: https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- Grafana Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/
- Grafana Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/
- Grafana trace-to-metrics: https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-metrics/
- OpenTelemetry Collector configuration: https://opentelemetry.io/docs/collector/configuration/
- Collector forwarding to Tempo: https://grafana.com/docs/tempo/latest/set-up-for-tracing/instrument-send/set-up-collector/otel-collector/

**Conclusion:** Connecting Prometheus, Grafana, and a trace backend architecturally means building **two verifiable telemetry pipelines from the application to query endpoints**, then linking them to evidence-backed Spring AI evaluation results. Prometheus reveals error and latency trends; Tempo/Jaeger pinpoints model, retriever, and tool steps on individual requests; Grafana unifies both views. Only when access controls, tags, sampling, retention, and dataset versions are disciplined can teams separate genuine quality regressions from operational fluctuations or observability gaps when changing prompts, models, or RAG/tool pipelines.
