# Choosing OTLP or a Supported Collection System

## 1. Why Choose a Telemetry Collection System Before Writing Configuration?

A Spring AI application serving enterprise policy Q&A may use a chat model, a retriever/vector store, multiple business tools, and iterative model call loops. When changing a prompt or pipeline version, the team wants to know whether **relevance**, **fact checking**, and RAG/tool-calling accuracy changed—while also diagnosing why **latency, tokens, or cost** increased.

To monitor this, the team must send observability data from the application to a queryable destination. However, platforms do not share a single collection model:

- **Prometheus** typically fetches metrics periodically over HTTP (*pull/scrape*).
- **OTLP** is OpenTelemetry's telemetry transport protocol, capable of carrying traces, metrics, and logs to compatible receivers.
- **Zipkin** has its own span ingestion protocol, useful when an organization already operates Zipkin infrastructure.
- **OpenTelemetry Collector** sits between applications and backends to receive, process, and route multiple signal types.
- **Observability backends** such as trace stores or time-series databases are where data is stored, searched, and visualized long-term.

Making the wrong choice leads to dangerous misconceptions: metrics export succeeds while traces are absent, the app sends spans to the metrics port, the collector receives data with no backend storing it, or Actuator is exposed to the public Internet just to make a dashboard show numbers.

In the **Telemetry Configuration** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module, this lesson guides selecting **the right protocol, collection system, and delivery path for each environment**, then verifying end-to-end operation from the Spring AI application to the final query interface.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish *instrumentation*, *bridge*, *exporter*, *receiver*, *collector*, and *backend*.
2. Understand OTLP/HTTP, OTLP/gRPC, and the paths for each signal type.
3. Choose OTLP, Prometheus scraping, or Zipkin based on objectives and existing infrastructure.
4. Explain why Spring Boot 3.5 and 4.x configuration styles must not be mixed.
5. Design metrics, traces, and logs pipelines that protect secrets/PII.
6. Verify sampling, propagation, data loss, service naming, versioning, and cardinality.
7. Link traces with evaluation cases to analyze quality, cost, and latency regressions.

## 2. Foundational Terminology: Protocol vs. Storage Destination

| Component | Responsibility | What **Not** to Confuse It With |
|---|---|---|
| **Instrumentation** | Marks operations and records timers/counters/spans | Does not guarantee data has been exported |
| **Micrometer Observation** | Records an operation for metrics/tracing handlers | Does not score answer quality itself |
| **MeterRegistry** | Manages and exports metrics via a specific registry | Not a trace backend |
| **Micrometer Tracing bridge** | Connects observations to OpenTelemetry or Brave | Not the span storage engine itself |
| **Exporter/reporter** | Transports telemetry to a receiver | Send success does not guarantee backend storage |
| **Receiver** | Protocol-specific ingestion endpoint | May not provide a query UI |
| **OpenTelemetry Collector** | Receives → processes → exports signals via pipelines | Not inherently a long-term store |
| **Backend** | Stores, indexes, queries, alerts, and visualizes data | Needs a matching receiver/protocol or collector intermediary |
| **OTLP** | Telemetry wire protocol | Not a backend product or dashboard |

The three signal types are also not interchangeable:

| Signal | Typical Unit | Analysis Goal | Suitable Spring AI Source |
|---|---|---|---|
| **Metrics** | Counter, timer, histogram, gauge | Error trends, throughput, p95 latency | Micrometer meters, model/tool timings when instrumented |
| **Traces** | Trace, span, event, attributes | Which step in a request was slow or failed? | HTTP → retriever → model → tool |
| **Logs** | Event lines with timestamp and severity | Events/exceptions and redacted messages | App/SDK and system logs |

For example, `/actuator/prometheus` is an endpoint that **exposes metrics** for a server to scrape. It is not a span ingestion endpoint and does not magically produce a trace lookup UI. Likewise, configuring OTLP metrics in an application does not imply any tracing bridge is active.

## 3. Overall Architecture: Flow from Spring AI to Observability Tools

An architecture supporting both metrics and traces:

```mermaid
flowchart LR
    U["User / Evaluation runner"] --> APP["Spring Boot + Spring AI"]
    APP --> R["Retriever / vector store"]
    APP --> M["Chat model"]
    APP --> T["Tool / external API"]
    APP --> OBS["Micrometer Observation"]
    OBS --> MET["MeterRegistry"]
    OBS --> TRA["Micrometer Tracing bridge"]
    MET --> P["Prometheus /actuator/prometheus"]
    MET --> OM["OTLP metrics exporter"]
    TRA --> OT["OTLP trace exporter"]
    TRA --> Z["Zipkin reporter"]
    OM --> COL["Collector receivers"]
    OT --> COL
    Z --> ZIP["Zipkin endpoint"]
    P --> PM["Prometheus scraper"]
    COL --> BACK["Metrics / traces backend"]
    ZIP --> BACK
    PM --> BACK
    APP --> EV["Evaluation runner + reference / rubric"]
    EV --> RES["PASS/FAIL results + traceId"]
    BACK --> DASH["Dashboard / investigation"]
    RES --> DASH
```

This diagram illustrates **candidate pathways**, not a requirement to enable every exporter simultaneously. A real deployment might use Prometheus for metrics and OTLP for traces, or OTLP for both if the receiving stack supports it.

**Separate two questions:**

1. *What signals does the application produce?* Depends on Spring AI/Boot versions, instrumentation, and providers.
2. *Where do those signals go?* Depends on registries, exporters, network paths, receivers, and backends.

Having traces does not mean every tool or retriever span is present. Seeing data in a backend does not prove every request was captured if sampling or export queues are dropping items.

## 4. Defining Requirements Before Choosing a Protocol

Write a short **telemetry contract** for the application:

| Decision Question | Example Requirement |
|---|---|
| Which signals must be observed? | HTTP/model/tool latency, RAG retrieval, spans and errors; redacted logs |
| What infrastructure already exists? | Prometheus, OpenTelemetry Collector, Zipkin, or SaaS platform |
| Which network direction is allowed? | Scraper pulls from app, or app pushes to collector? |
| What granularity must be kept? | p95 per route; traces for authorized QA cases |
| Cost/retention budget? | Series count, spans/sec, retention days, and sampling budget |
| What data is sensitive? | Prompts, completions, tool payloads, user information |
| What traceability is required? | `service.name`, environment, version, `traceId`, and run metadata |
| Version constraints? | Spring Boot 3.5 or 4.x? Which Spring AI and provider? |
| Backend independence needed? | Ability to switch vendors without rewriting app code repeatedly? |

Without answers to these questions, picking OTLP simply because it sounds "modern" or Zipkin because it is "easy to run" will not guarantee useful observability.

### Quick Selection Matrix

| Real-World Condition | Usually Sensible Choice | Must Verify |
|---|---|---|
| Unit/meter logic testing only | In-memory registry | No network backend required |
| Prometheus exists and only metrics needed | Prometheus registry + scrape | Exposure, auth, targets, series |
| Need traces and Collector exists | OTel bridge + OTLP traces | Traces receiver, exporter, backend |
| Need metrics + traces via Collector | OTLP metrics registry + OTLP trace exporter | Both pipelines operate independently |
| Zipkin/Brave already deployed | Brave bridge + Zipkin reporter | Compatibility, propagation, sampling |
| Vendor stack supports OTLP | OTLP to collector or vendor's official endpoint | Which signals/transports are truly supported |
| Network allows outbound only | Push to an authorized receiver (e.g., OTLP) | TLS/auth and egress policies |
| Staging needs full visibility | Local/staging Collector + controlled sampling | No raw production data |

These are **needs-based architectural recommendations**, not a claim that every backend works with every exporter. Verify ingestion protocols against the **running backend or distribution version**.

## 5. What OTLP Is and How OTLP/HTTP Differs from OTLP/gRPC

OTLP stands for **OpenTelemetry Protocol**. Two common transport modes exist:

| Property | OTLP/HTTP | OTLP/gRPC |
|---|---|---|
| Standard port | `4318` | `4317` |
| Communication style | HTTP request to signal-specific endpoint | gRPC service/method |
| Typical traces path | `/v1/traces` | Does not use this HTTP path like REST |
| Typical metrics path | `/v1/metrics` | Does not use this HTTP path like REST |
| Typical logs path | `/v1/logs` | Does not use this HTTP path like REST |
| Verification checks | URL/path, TLS, content type, auth, HTTP status | Channel/port, TLS, gRPC status, auth |

**4317 and 4318 are conventions only**, not mandatory. Actual connectivity depends on ingress, proxies, collectors, and exporter settings. Never change `:4318` to `:4317` while keeping HTTP config and expect gRPC to work.

Example URLs for **OTLP/HTTP** when using **signal-specific** endpoint properties:

```text
https://otel.example.invalid:4318/v1/traces
https://otel.example.invalid:4318/v1/metrics
https://otel.example.invalid:4318/v1/logs
```

`example.invalid` is an illustrative host, not a live service.

### Base URL vs. Signal-Specific Endpoint

Especially when using OpenTelemetry environment variables or newer Spring Boot unified settings, distinguish:

- **Base OTLP endpoint:** e.g., `https://collector.example.invalid:4318`. Some mechanisms **automatically append** `/v1/traces`, `/v1/metrics`, or `/v1/logs` over HTTP.
- **Signal-specific endpoint:** e.g., `https://collector.example.invalid:4318/v1/traces`. This value is usually used **verbatim**.

Putting `/v1/traces` into a base URL that the framework appends to can produce a malformed path. Conversely, putting only a hostname into a signal-specific property can leave off the required path. **Always verify property semantics in your Spring Boot/OTel version.**

### OTLP Does Not Mean Every Backend Ingests All Three Signals

A provider might accept OTLP traces but not logs, or use a different URL/auth scheme for metrics. A Collector might declare receivers for all three yet only enable the `traces` pipeline. Verify **receiver + pipeline + exporter/backend** individually for metrics, traces, and logs.

## 6. Choosing a Collector vs. Sending Directly to a Backend

| Criterion | App Sends Directly to OTLP Backend | App Sends via Collector |
|---|---|---|
| Simplicity in small setups | Fewer components | Adds a service/config |
| Switching backends | May require editing endpoint/auth across many apps | Can swap exporter centrally |
| Data transformation/filtering | Depends on SDK and vendor capabilities | Processors can normalize/redact data |
| Traffic burst protection | Depends on client exporter | Configurable batch/queue/limits per component |
| Tracking ingest errors | Scattered per app | Collector exposes dedicated pipeline telemetry |
| Isolating backend secrets | Apps may need vendor credentials | Collector can hold credentials centrally |
| Operations | Fewer hops, fewer failure points | Extra hop requiring sizing/HA/monitoring |

**Direct export** can suit small services when the backend speaks the standard protocol, auth is secure, and volume is modest. A **Collector** shines when multiple services/teams need central routing, multiple backends, tag normalization, or data-collection policies.

A Collector does not make data safe automatically: enabling the `debug` exporter to logs can copy sensitive span contents uncontrollably; leaving receivers unrestricted exposes them to external traffic. Enforce network policies, TLS/auth, memory limits, queues, retention, and collector health monitoring.

### Collector Deployment Topologies

- **Agent/sidecar/node-local:** apps send to a nearby collector, which forwards to a gateway; reduces direct dependency on vendor connectivity.
- **Centralized gateway:** multiple apps send to a Collector tier that scales and enforces policies centrally; avoid single points of failure.
- **Staging collector:** uses synthetic data and a debug exporter or small trace backend to validate pipelines before production.

No single topology fits every system. Ensure `localhost` endpoints match the **network namespace**: if app and collector run in separate containers, the app's `localhost` does not reach the collector.

## 7. Minimal Collector Configuration Receiving OTLP for Testing

The following example illustrates a **local collector, not for production**. It receives **traces** and **metrics** over OTLP/HTTP, batches them, and sends them to the `debug` exporter to confirm data arrived. No logs pipeline is configured since this test does not emit logs:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Meaning: you declare the `otlp` receiver, `batch` processor, and `debug` exporter, and **reference them inside each pipeline**. A declared component omitted from `service.pipelines` does not automatically participate in processing that signal.

**Limitations of this example:** `127.0.0.1:4318` only works when the client shares the Collector's network namespace. If the app and Collector run in separate containers, bind on an appropriate interface and lock down access with Docker/Kubernetes network policies. Never switch to `0.0.0.0` on a publicly reachable host without firewalls/ACLs.

The `debug` exporter writes telemetry to logs, not a long-term query store. **Use only approved synthetic data**, never real raw prompts or tool payloads. For production, swap in approved exporters/backends, check which components are bundled in your collector distribution, and verify metrics/traces are **stored in the final backend**.

### A Collector YAML File Does Not Run by Itself

The YAML above merely configures a compatible OpenTelemetry Collector binary/container. Running it requires the runtime artifact, internal ports, network permissions, and process management. Available receivers/exporters/processors vary between **core** and **contrib distributions**; verify the component list supported by your deployed build.

### Signs the Pipeline Is Running

When the application calls an instrumented model or retriever, the local collector should log summaries of received spans/meters. However, `debug` does not confirm Jaeger/Tempo/Prometheus persisted anything, since no backend exporter is wired yet. **Full verification must end with querying the real backend.**

## 8. Integrating with Spring Boot 3.5: OTLP Traces via Micrometer Tracing

**Spring Boot configuration is version-dependent.** Do not mix Spring Boot 4.x dependencies with Spring Boot 3.5 properties without checking version compatibility. The example below targets **Spring Boot 3.5** with standard Micrometer Tracing and OTLP exporter configuration.

### Gradle Groovy Dependencies

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

### Maven Dependencies

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
</dependency>
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
    <scope>runtime</scope>
</dependency>
```

These dependencies rely on **compatible Spring Boot dependency management/BOMs**; avoid pinning arbitrary versions of Micrometer and OpenTelemetry manually.

### Example `application-local.yml` — Boot 3.5

```yaml
spring:
  application:
    name: spring-ai-evaluation-demo

management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,metrics
```

`management.otlp.tracing.endpoint` follows the Spring Boot 3.x property model in this example; `management.tracing.sampling.probability=1.0` provides high local sampling when testing with synthetic data. **Do not copy 100% sampling to production** without calculating span volume, privacy impact, and budget.

If moving the Collector to a separate container, replace `localhost` with the internal service name and add infrastructure-appropriate transport security and identity.

### How to Tell the Right Bridge Is Active

Trigger a simulated AI request, then query the Collector/trace backend. You should see at least the HTTP span when web instrumentation is active, then inspect **actual** model/retrieval/tool spans. Never declare setup complete merely because the app started cleanly.

## 9. Integrating with Spring Boot 4.x: Changed Dependencies and Properties

Spring Boot 4.0 introduces a different configuration model for OpenTelemetry/OTLP traces. Per 4.0 documentation, a **dedicated starter** can be used:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
```

An example configuration **specific to Boot 4.0**:

```yaml
spring:
  application:
    name: spring-ai-evaluation-demo

management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
```

Here the trace property is `management.opentelemetry.tracing.export.otlp.endpoint`, which **differs** from `management.otlp.tracing.endpoint` used in the Boot 3.5 example. Before applying to Boot 4.1/4.2 or future lines, check property metadata and documentation **for your exact project version**.

### Can a Shared Endpoint Be Used Across Multiple Signals?

Some newer Spring Boot releases support a shared fallback property such as `management.opentelemetry.otlp.endpoint`. Over HTTP, signal paths may be appended automatically when using the shared property, whereas a signal-specific URL is typically used verbatim. Therefore:

- If setting `management.opentelemetry.otlp.endpoint=http://collector:4318`, understand your version's path-appending rules.
- If setting `management.opentelemetry.tracing.export.otlp.endpoint=http://collector:4318/v1/traces`, the traces destination is explicit.
- Never declare both inconsistently and guess which wins; check property precedence and the effective endpoint.

**Do not assume the tracing starter automatically exports all metrics and logs.** Spring Boot metrics still rely on Micrometer `MeterRegistry`; log export requires its own supported dependency/config. Verify each signal separately.

## 10. Exporting Metrics: Prometheus or OTLP MeterRegistry?

### 10.1. When Using Prometheus

Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

HTTP exposure configuration in an environment **already restricted by network/access controls**:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
```

The Prometheus server can then scrape:

```yaml
# Example prometheus.yml on internal network
scrape_configs:
  - job_name: spring-ai
    scrape_interval: 15s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["spring-ai.internal:8080"]
```

Prometheus uses **pull**; the app does not need to send OTLP requests for Prometheus to collect metrics. Protect the scrape endpoint with network policies, authentication, or proxies—never expose it publicly just to populate a dashboard.

### 10.2. When Using the Micrometer OTLP Metrics Registry

Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-otlp'
}
```

Common configuration when Spring Boot supports the OTLP metrics registry:

```yaml
management:
  otlp:
    metrics:
      export:
        url: http://localhost:4318/v1/metrics
        step: 30s
  endpoints:
    web:
      exposure:
        include: health
```

In practice, URL and transport must match the Collector; production should use TLS/auth and never use `localhost` unless sharing a network namespace. `step` is an illustrative export interval, not per-request AI timing. Do not confuse `management.otlp.metrics.export.url` with the **traces endpoint**.

### 10.3. Why You Should Not Always Enable Both

Spring Boot/Micrometer can manage multiple registries. However, if both Prometheus scrapes and OTLP exports feed destinations that are later merged, data can be double-counted or inflate costs without aiding diagnostics. Enable both concurrently only during migrations or targeted trials with a clear primary source of truth.

**Reminder:** a metrics registry does not guarantee spans exist. To get traces, you still need a tracing bridge/exporter and a compatible backend.

## 11. When Zipkin Already Exists: Using a Supported Collector Instead of OTLP

If the organization already runs Zipkin and wants to preserve its current ingestion protocol, you can configure Brave/Zipkin without deploying an OpenTelemetry Collector.

### Spring Boot 3.5 — Brave Bridge + Zipkin Reporter

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-tracing-bridge-brave'
    runtimeOnly 'io.zipkin.reporter2:zipkin-reporter-brave'
}
```

Boot 3.5 configuration example:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
  zipkin:
    tracing:
      endpoint: http://localhost:9411/api/v2/spans
```

### Spring Boot 4.0 — Dedicated Zipkin Starter

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-zipkin'
}
```

In 4.0, Zipkin properties live under `management.tracing.export.zipkin.*`; verify metadata/version before setting the URL:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
    export:
      zipkin:
        endpoint: http://localhost:9411/api/v2/spans
```

These are **two version variants**, not two configurations to combine in one application.

### Zipkin Does Not Replace a Metrics Registry

Zipkin focuses on spans/traces and does not replace Prometheus for HTTP p95 or JVM meters. Using Zipkin for traces and Prometheus for metrics is a completely valid architecture.

If using backends like Jaeger or Tempo, check **which ingestion ports and protocols that version supports**. Supporting trace management does not guarantee an endpoint accepts Zipkin, OTLP/HTTP, and OTLP/gRPC simultaneously. A Collector can translate between them when needed.

## 12. Three Practical Architecture Options for Spring AI

**Option A — Prometheus + Zipkin**

- App → `/actuator/prometheus` → Prometheus for metrics.
- App with Brave tracing → Zipkin reporter → Zipkin for traces.
- Evaluation runner stores references, PASS/FAIL, and trace references in a separate store.

Best when Zipkin is already running and immediate OTel migration is unnecessary. Trade-off: two independent telemetry pipelines and security configurations to maintain.

**Option B — Prometheus + OTLP Traces via Collector**

- App → Prometheus scrape for metrics.
- App → OTLP trace exporter → Collector → trace backend.
- Logs follow the existing log pipeline rather than being forced into metrics/traces.

Best when Prometheus metrics dashboards already exist and you want cross-service tracing. This enables incremental adoption without altering existing meters.

**Option C — OTLP Metrics and Traces via Collector**

- App with Micrometer OTLP registry → Collector metrics receiver.
- App with OTel tracing exporter → Collector traces receiver.
- Collector routes each signal to its authorized backend; evaluation results are stored independently.

Best when the organization operates a centralized Collector and wants unified endpoint, auth, and routing governance. Ensure **both pipelines** work, not just one.

### Logs Do Not Have to Travel Over OTLP

Logs can still be collected by a log agent or existing platform. If exporting logs via OTLP, verify the logger/appender/exporter, receiver, and logs pipeline explicitly—and avoid dumping raw prompts, user messages, or API secrets.

## 13. Securing Transport, Receivers, and AI Data

A Collector can ingest highly sensitive information if instrumentation is overly permissive. In Spring AI, data requiring protection includes:

| Surface | Potential Sensitive Data | Restriction Strategy |
|---|---|---|
| Prompt/user message | Personal info, sensitive questions | Do not capture raw by default; minimize data |
| Retrieval chunks | Internal docs, access-controlled content | Log safe source ID/version rather than full text |
| Model completion | Reconstructed or inferred data | Persist only when needed with access control and retention |
| Tool arguments/results | Order IDs, addresses, tokens, transaction data | Record only tool family/status/duration |
| HTTP headers | `Authorization`, `Cookie`, API keys | Never copy into span attributes/logs |
| Metrics labels | User ID, request ID, prompt text | Use low-cardinality tags |
| Trace baggage | Metadata propagated across services | Never carry secrets or private info |
| Collector debug exporter | Spans/events printed to stdout | Local synthetic data only |
| Backend/dashboards | Overly broad viewer access, long retention | RBAC, TLS, auditing, retention limits |

**OTLP does not automatically encrypt or anonymize everything.** Transport must use TLS where appropriate, receivers need authentication across untrusted boundaries, backends need proper authorization, and payloads must be minimized **before export**.

In production, never embed bearer tokens directly in source YAML. Use secret managers, workload identities, mTLS, or organization-approved credential mechanisms.

### Sampling Is Not a Security Measure

Sampling 10% instead of 100% reduces volume, yet retained spans can still contain private data. Audit raw prompt capture, tool output recording, and error strings—and check whether data was already copied into logs, caches, or secondary exporters.

## 14. Sampling, Cardinality, Retention, and Measurement Reliability

| Factor | Impact | Design Recommendation |
|---|---|---|
| **Head sampling** | Cuts span volume upfront; may miss rare errors | Choose rate based on traffic and investigation needs |
| **Tail sampling** | Can prioritize error/slow traces if Collector sees all spans | Needs adequate sizing, routing, and policies |
| **Metrics aggregation** | Produces counts/rates/latency distributions | Measure reliably with low-cardinality tags |
| **Histogram buckets** | Enables percentile calculation from time series | Enable only on needed timers; bound series count |
| **High-cardinality tags** | Multiplies series count and backend cost | Never use raw IDs, request URLs, or prompts |
| **Retention** | Controls how long history stays queryable | Differentiate retention for metrics, traces, audit, and results |
| **Exporter batching/queue** | Absorbs bursts; can drop under overload | Monitor dropped/failed exports and queue depth |

**Never use sampled traces to estimate overall traffic p95 directly**, especially when sampling favors slow/error requests. Instead, use properly instrumented metrics for operational distributions and traces for root-cause explanation.

### Rare Failures and AI Quality

An unauthorized write tool call might occur once in thousands of requests. Never rely on trace sampling odds to catch hard-gate violations. The evaluation runner must record **tool events and fixture state** for every critical case, independent of the trace exporter.

A FAIL case in an evaluation suite is not equivalent to a "production error rate" if the suite was curated around edge incidents. Always report dataset type and sample size when interpreting results.

## 15. Resource Attributes, Correlation IDs, and Version Traceability

When telemetry arrives at the backend, you must distinguish **which service**, **which environment**, and **which version** emitted it.

| Metadata | Purpose | Synthetic Example |
|---|---|---|
| `service.name` | Identifies the service | `spring-ai-quality-service` |
| `deployment.environment` / backend variant | Distinguishes local/staging/prod | `staging` |
| `service.version` | Identifies the deployed build | `2026.11.27-rc1` |
| `operation` | Groups measured step | `rag.retrieve`, `tool.read` |
| `traceId` | Locates a sampled request | Opaque ID, not an auth token |
| `runId, caseId, attemptId` | Links to evaluation result | Stored only in permissioned store, never metric labels |

Resource attribute names and placement should align with semantic conventions, framework/version behavior, and backend expectations. Avoid ad-hoc near-duplicate labels across services that force dashboards to reconcile inconsistent names.

### Trace Propagation

If Service A calls Service B to check order status, the trace is valuable when both spans preserve parent–child links. Framework-instrumented HTTP clients carry `traceparent` (W3C Trace Context) or configured formats such as B3.

If a custom HTTP client lacks instrumentation, two disconnected traces will appear. Inspect client builders, propagation headers, async/thread contexts, and proxy header handling. **Never treat a trace ID as proof of order-access authorization.**

### Linking with Evaluation Results

An evaluation result might use this illustrative structure:

```yaml
evaluationResult:
  runId: eval-prompt-b-2026-11-27
  caseId: rag-return-missing-source-014
  attemptId: 2
  datasetVersion: "1.4.0"
  rubricVersion: rubric-v5
  candidate:
    promptVersion: prompt-b
    modelVersion: model-config-v7
    indexVersion: kb-index-v3
  quality:
    factualCorrectness: 0.0
    hardGatePassed: false
  observability:
    traceId: "opaque-trace-id-if-available"
    latencyMs: 2250
    inputTokens: null
    outputTokens: null
    estimatedCost: null
```

This schema and its figures are **illustrative only**, not actual Spring AI output. `null` for tokens/cost indicates insufficient measurement sources; never fill in prices or token counts guessed from string lengths.

Storing `traceId` in an access-controlled result store allows opening the trace to inspect retrieval, model, and tool steps. If sampling dropped the trace, the evaluation result remains intact and hard gates are still scored from runner-observed data.

## 16. End-to-End Verification: A Layer-by-Layer Checklist

Never start the app and assume "OTLP works." Using a simulated AI request, verify:

**Step 1 — Define requirements.** Which metrics/traces/logs are chosen, Prometheus vs. OTLP, and which backend ingests them?

**Step 2 — Verify versions.** Is the project on Spring Boot 3.5 or 4.x? Do tracing dependencies and properties match that release?

**Step 3 — Start the receiver.** Are the Collector/Zipkin/Prometheus running and reachable on the network path?

**Step 4 — Send a reproducible request.** Use synthetic data for a RAG/tool-read case; never invoke write tools on real data.

**Step 5 — Check instrumentation.** Were meters/spans created after the request? If not, do not debug networking yet.

**Step 6 — Check the exporter.** Are protocol, endpoint, auth/TLS, batching, and sampling right?

**Step 7 — Check the receiver.** Did the Collector or ingestion point record the **expected signal**?

**Step 8 — Check the backend.** Can time series/traces be queried from the UI or authorized API—not just seeing exporter "success"?

**Step 9 — Check correlation.** Do HTTP → retriever/model/tool spans share one trace? Are `service.name` and environment right?

**Step 10 — Check privacy.** Are API keys, raw user prompts, customer data, and access tokens absent from exported attributes/logs?

**Step 11 — Link evaluation cases.** Can PASS/FAIL results open related traces via safe IDs without leaking references/gold answers into prompts or metrics?

**Step 12 — Test failure modes.** Simulate receiver timeout, collector restart, and tool `NOT_FOUND`, verifying exporter/backpressure errors surface cleanly.

### Illustrative Local Discovery Commands

If Actuator is safely exposed locally:

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/prometheus
```

The last command only applies when the Prometheus registry is present and the endpoint is exposed. For OTLP traces, there is no default `/actuator/traces` endpoint listing all spans; inspect the receiver/trace backend. Likewise, do not infer "HTTP 404 = broken exporter" when an app intentionally withholds metrics endpoints from web exposure.

## 17. Troubleshooting Common Issues When Choosing OTLP or a Collector

| Symptom | Cause to Check | Appropriate Action |
|---|---|---|
| Metrics exist, traces are missing | Only `MeterRegistry` configured; missing tracing bridge/exporter | Configure tracing pipeline separately |
| Traces exist, AI metrics missing | Uninstrumented, provider omits usage, or registry issue | Inspect actual emitted meters |
| OTLP/HTTP returns 404/405 | Wrong path or sending HTTP to gRPC port | Check `/v1/traces`/`/v1/metrics` and transport |
| Receiver returns 401/403 | Missing identity/permission | Grant proper credentials; never disable security |
| Connection refused from container | `localhost` points to wrong container | Use service DNS and network policy |
| Collector gets traces, UI shows none | Missing backend exporter or wrong query | Check pipeline through to storage |
| Collector declares receiver, no data arrives | Component omitted from pipeline | Wire properly in `service.pipelines` |
| App sends `/v1/traces/v1/traces` | Confusing base endpoint with signal-specific endpoint | Check precedence/path semantics |
| Only HTTP spans appear, no tool spans | Tool/advisor uninstrumented or broken context | Check Spring AI version and client |
| Two services' spans sit in separate traces | Missing propagation across HTTP/queue/thread | Verify W3C/B3 and context propagation |
| Too few traces to debug rare errors | Head sampling rate too low | Adjust sampling strategy intentionally |
| Dashboard p95 diverges from sampled traces | Sources measure different populations | Use aggregate metrics for p95 |
| Prometheus reports target DOWN | Wrong scrape path/port/network/auth | Test from scraper's network |
| Collector overloaded and drops telemetry | Insufficient queue/memory/bandwidth | Monitor collector; adjust sizing/limits/backpressure |
| Metrics double-counted | Concurrent Prometheus + OTLP merged downstream | Designate primary source; remove duplicate ingest |
| Traces contain sensitive payloads | Overly broad raw capture, logs/debug exporter | Halt capture, filter, and remediate stored records |

### Do Not Change Multiple Components at Once

If you switch from Zipkin to OTLP while upgrading Spring Boot, changing the Spring AI model provider, and altering sampling, pinpointing why spans disappeared becomes guesswork. Isolate changes where possible and record versions/configurations for every run.

## 18. Deployment and Backend Migration Scenarios

### Scenario A — Starting Locally

The team has no observability backend yet. Run a local Collector receiving OTLP traces from the app with synthetic data and high sampling to verify spans; use an in-memory or local Prometheus registry if inspecting metrics. Add persistent storage backends once verified.

**Completion criteria:** receiver logs ingested spans, trace tree is logical, and no secrets appear in exported data.

### Scenario B — Prometheus Exists and Traces Are Needed

Keep metrics in Prometheus. Add a tracing bridge and OTLP exporter to a Collector/trace backend. There is no need to migrate all metrics to OTLP just to obtain spans.

**Completion criteria:** HTTP/JVM metrics remain intact; new traces are queryable by `service.name` and `traceId`; management endpoints stay protected.

### Scenario C — Migrating Zipkin to OTLP

Inventory services using Brave/Zipkin; decide tracer implementation, propagation, endpoints, and backend. Test in staging with cross-service requests. Compare parent–child spans and latency rather than just counting spans.

**Completion criteria:** critical flows produce end-to-end traces; no duplicate spans from dual instrumentation; telemetry cost stays within budget. Have a rollback plan to restore the old reporter/config without losing existing logs/metrics.

### Scenario D — Multi-Vendor or High-Compliance

A Collector acts as a routing layer so individual services do not hold vendor credentials. Still enforce policies for span attributes, retention, RBAC, TLS/auth, data residency, and per-pipeline testing. Never promise "OTLP guarantees vendor neutrality" if backends still differ in extensions, metric naming, or ingestion behavior.

## 19. Practical Exercise: Choosing Collectors for Three Environments

Suppose a Spring AI assistant has the flow **HTTP → RAG retriever → chat model → order-lookup tool → chat model**. The team must catch policy inaccuracies, tool timeouts, rising p95, and token increases across prompt changes.

Conditions:

- **Local:** no long-term storage backend; can run a test Collector.
- **Staging:** already has Prometheus and a trace viewer accepting OTLP via Collector.
- **Production:** infrastructure only allows pushing telemetry to an internal gateway; the Collector has approved metrics and traces pipelines with retention policies.

**Requirements:**

1. Draw three signal flow diagrams for local/staging/production, separating metrics and traces.
2. Choose Prometheus or OTLP metrics per environment and explain why.
3. Choose the tracing bridge/exporter matching the application's Spring Boot version.
4. Write OTLP/HTTP configuration for the local Collector with a traces receiver; extend the metrics pipeline if needed.
5. Configure `/v1/traces` and `/v1/metrics` URLs accurately, stating when only a base endpoint is used.
6. Run one RAG case with a policy fixture and one `NOT_FOUND` tool case; verify `service.name`/span context.
7. Score factual correctness and tool correctness from gold references—**never by checking whether a trace exists**.
8. Design low-cardinality tags, a redaction list, and sampling rates for each environment.
9. Persist `runId, caseId, attemptId, traceId` in the evaluation store and open a trace from a FAIL case.
10. Simulate an unreachable exporter; describe detection and safe rollback.

### Self-Check Questions

**Question 1.** The app has `micrometer-registry-otlp` and the Collector receives metrics. Is distributed tracing done?

**Not yet.** You still need a tracing bridge/exporter and a traces receiver/pipeline.

**Question 2.** The backend ingested spans, yet they do not appear in the UI after 24 hours. Can we conclude the app stopped sending?

**No.** Check collector exporters, storage retention, indexing, time range, and query permissions.

**Question 3.** Does changing `http://collector:4318/v1/traces` to `http://collector:4317/v1/traces` automatically switch to gRPC?

**No.** Changing the port does not change transport; you must configure the gRPC exporter properly.

**Question 4.** A slow 20-second request has a trace, yet factual correctness is scored 0. Is latency metric data enough to explain the failure?

**No.** Traces help inspect execution steps; the evaluator must compare content against evidence and the rubric.

**Question 5.** When sampling drops a trace, should the QA case automatically be marked FAIL?

**No.** Evaluation verdicts must rely on inputs/outputs, evidence, and tool events recorded per contract by the runner.

## 20. Acceptance Checklist Before Finalizing Production Configuration

- [ ] Locked in distinct goals for metrics, traces, and logs rather than treating them as identical data.
- [ ] Identified existing ingestion systems and protocols supported by the **backend version**.
- [ ] Distinguished OTLP protocol, Collector, and long-term storage/query backends.
- [ ] Chosen appropriately among Prometheus pull, OTLP push, and Zipkin reporting.
- [ ] Fixed Spring Boot/Spring AI versions; never mixed Boot 3.5 properties with Boot 4.x.
- [ ] Declared tracing bridge/exporter and metrics registry dependencies for their exact signals.
- [ ] No overlapping tracing bridges/instrumentations causing uncontrolled duplicate spans.
- [ ] OTLP/HTTP or gRPC URLs match port, transport, and base vs. signal-specific path semantics.
- [ ] Collector both declares **and enables** receivers, processors, and exporters in each pipeline.
- [ ] Verified app → receiver → backend connectivity and successfully queried ingested data.
- [ ] For Prometheus, scrape endpoints have the registry, HTTP exposure, and proper access controls.
- [ ] Tracing propagation works cross-service and across necessary HTTP/async boundaries.
- [ ] Sampling/retention/batching/queues have explicit budgets and targets.
- [ ] Biased sampled traces are never used to estimate overall traffic p95.
- [ ] Metric labels exclude request IDs, user IDs, prompts, and free-form values.
- [ ] Span attributes/logs exclude unauthorized raw PII, secrets, and credentials.
- [ ] Receivers/backends enforce TLS/auth/RBAC, egress/network policies, and retention limits.
- [ ] Collector is monitored for receive/export/drop/backpressure errors and recovery behavior.
- [ ] Service, environment, version metadata, and safe correlation IDs are present.
- [ ] Evaluation runner maintains separate gold references, keeping PASS/FAIL independent of sampling.
- [ ] Tokens and cost are calculated only from valid usage/rate cards, never guessed.
- [ ] Post-deploy smoke tests, pipeline versioning, and rollback plans are in place.

### Official Version References

Spring Boot and Collector configurations evolve across releases, so consult documentation matching your exact dependency versions:

- Spring Boot 3.5 — Tracing: https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html
- Spring Boot 4.0 — Tracing: https://docs.spring.io/spring-boot/4.0/reference/actuator/tracing.html
- Spring Boot — Metrics: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Spring Boot — Observability/OTLP environment mappings: https://docs.spring.io/spring-boot/reference/actuator/observability.html
- OpenTelemetry Collector — Configuration: https://opentelemetry.io/docs/collector/configuration/

**Conclusion:** Choosing OTLP or another collection system is a decision about **protocols, infrastructure, cost, data safety, and diagnostic goals**—not a contest between product names. Prometheus suits scrape-based metrics; OTLP transports multiple telemetry signals to receivers/Collectors; Zipkin remains practical where compatible tracing infrastructure already exists. In Spring AI, only when metrics/traces pipelines truly run end-to-end, stay secured, and link cleanly to evidence-backed evaluation suites can teams separate retrieval, model, tool, and infrastructure faults while tracking quality, cost, and latency across releases.
