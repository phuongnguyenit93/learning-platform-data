# Missing Traces Due to Sampling, Exporter, or Connection Errors

> **Chapter:** Troubleshooting  
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and RAG or tool-calling flow testing; while measuring metrics, traces, cost, and latency to detect regression causes across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between an Observation being created, a span being created, a span being kept by the sampler, a span being exported, and a trace being stored/indexed by the backend.
2. Diagnose missing traces caused by a missing tracing bridge/handler, sampling, context propagation, exporter, Collector, or backend.
3. Distinguish head sampling in the application from tail sampling in the Collector and understand the limitations of each approach.
4. Check Micrometer Tracing, OpenTelemetry/Zipkin configuration, OTLP endpoints, networking, TLS, authentication, and batching.
5. Follow traces across Spring AI `ChatClient`, `EmbeddingModel`, `VectorStore`, and RAG steps.
6. Write structured Observations, verify async context propagation, and build integration tests for trace export.
7. Use a runbook to pinpoint the exact first hop dropping traces without collecting unnecessary raw prompts or sensitive data.

## 1. Symptom: Requests Run, Yet No Traces Appear

A Spring AI application answers RAG requests normally. Metrics continue increasing and logs show requests, yet the tracing system displays no corresponding traces. This does not necessarily mean Spring AI is failing to create Observations.

A trace must pass through several steps:

- Code emits an Observation around an operation.
- `ObservationRegistry` receives the Observation.
- A tracing `ObservationHandler` converts the Observation into a span.
- The sampler decides whether the span/trace should be recorded.
- The span processor completes and forwards the span to the exporter.
- The exporter sends data over OTLP, Zipkin, or the configured protocol.
- The Collector/backend receives, processes, stores, and indexes the trace.
- The UI queries the right project, tenant, service, and time range.

If just one step stops working, traces can vanish from where operators are looking.

### 1.1. Trace Path

~~~mermaid
flowchart TD
  A["Spring AI / application operation"] --> B["Observation"]
  B --> C["ObservationRegistry"]
  C --> D["Tracing ObservationHandler"]
  D --> E["Span creation"]
  E --> F["Sampler"]
  F -->|Record| G["Span processor"]
  F -->|Drop| X["No exported span"]
  G --> H["Batch queue / flush"]
  H --> I["OTLP or Zipkin exporter"]
  I --> J["Collector / tracing backend"]
  J --> K["Ingest / storage / indexing"]
  K --> L["Trace search UI"]
  I -.-> R["Network / DNS / TLS / auth"]
  R -.-> J
~~~

An Observation can be used for metrics without creating a span if no tracing handler exists. Likewise, a span can be created yet dropped by the sampler before export. Even when the exporter succeeds, the backend may not have indexed it yet or the user may be searching the wrong project/time range.

### 1.2. Distinguishing States

| State | Evidence | What Is Not Yet Proven |
|---|---|---|
| Observation emitted | Observation test handler or instrumentation lifecycle sees the event | Not guaranteed to create a span |
| Span created | Tracing handler/SDK records a span | Not guaranteed to be kept by the sampler |
| Span sampled/recorded | Span has recording state or reaches exporter | Not guaranteed to export successfully |
| Exporter sends successfully | Export call/Collector receiver confirms data receipt | Not guaranteed the backend stored/indexed it |
| Backend stored/indexed | Query API finds the trace ID | Not guaranteed the dashboard is querying the right scope |
| Trace visible in UI | Search with right service/time range returns results | Does not prove all traces are kept due to sampling |

Do not treat a single "export succeeded" message as proof of the entire pipeline. Verify each boundary.

## 2. Distinguishing Observation, Span, and Trace

### 2.1. Observation

Micrometer's Observation describes an operation with start/end times, context, and key-values. Spring AI uses Observations to instrument components such as `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore` depending on configuration/version.

Observation is an application-layer abstraction. It can be processed by multiple different handlers:

- Meter handler produces metrics.
- Tracing handler produces spans.
- Custom handler logs audits or context according to policy.

Therefore, having metrics without traces is an expected outcome when a meter handler exists while a tracing handler/bridge is absent or unconfigured.

### 2.2. Span

A span represents a unit of work within a trace:

- Operation name.
- Trace ID and Span ID.
- Parent Span ID if it is a child span.
- Start/end timestamps.
- Status/error.
- Attributes and events.

Example of a RAG trace:

~~~text
app.rag.answer
  ├── app.rag.retrieve
  │     ├── spring.ai.embedding
  │     └── db.vector.client.operation
  ├── app.rag.prompt_assembly
  └── spring.ai.chat
~~~

Exact span names depend on instrumentation/version. The diagram only illustrates parent-child relationships; it is not a fixed list of Spring AI span names.

### 2.3. Trace

A trace is a collection of related spans connected by Trace ID and parent-child relationships or span links. If context is not propagated across threads, executors, message brokers, or HTTP boundaries, child operations may start independent traces or lack the intended parent.

A distributed trace may contain only a subset of spans if one service is uninstrumented, a segment of context is lost, or some spans are sampled/dropped. Do not conclude the entire trace was lost when you only see the root span and miss a child span.

## 3. Sampling: The Most Common Cause

Sampling decides which traces are kept for recording and export. Sampling controls volume and cost, yet also causes operators to miss some requests even though the application runs normally.

### 3.1. Head Sampling

A head sampler decides at the start of a trace or when a span is created, before knowing the final outcome. For example, a 10% probability keeps roughly 10% of traces under high traffic and uniform distribution.

Advantages:

- Reduces span recording/export volume right at the application.
- Reduces network, Collector load, and storage.
- Relatively simple configuration.

Limitations:

- Does not know at decision time whether the trace ends with an error or high latency.
- Important requests that are not selected may not appear.
- If the root trace is dropped, the Collector tail sampler cannot recover spans that were never sent.

### 3.2. Spring Boot Sampling Probability

With Spring Boot and Micrometer Tracing, sampling probability can be configured via property:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

A value of `1.0` is typically used locally/in tests to retain all instrumented traces within the sampler's configuration scope. A value of `0.1` corresponds to roughly 10% probability in standard ratio-based configurations. Check defaults and exact behavior for your Spring Boot version, bridge, and sampler.

Do not leave 100% sampling unconditionally enabled in high-traffic production. It can sharply increase cost, payload, network usage, Collector queues, and storage. Use 100% for a short test or bounded cohort, then restore the appropriate policy.

### 3.3. Parent-Based Sampling

In distributed tracing, child samplers commonly inherit the sampling decision from the parent under a parent-based policy. If an upstream service marked a trace as not sampled, downstream services may continue dropping according to that context.

This explains a common scenario:

- Service A sends a request with `traceparent` having the sampled flag off.
- Service B receives the context and creates a child span.
- Service B's sampler honors the parent decision, so the span is not exported.

If you change a local sampler while upstream continues propagating an unsampled decision, behavior may not change as expected. Check trace context headers and sampler policies across the entire service chain.

### 3.4. Tail Sampling

Tail sampling decides to keep a trace after the Collector has received enough spans or after a wait interval. It can select traces based on:

- Presence of an error span.
- Latency exceeding a threshold.
- Critical service/operation.
- Allowed attribute values.
- Probability or quota per tenant/service.

The advantage is retaining error/slow traces while dropping normal traces after observing outcomes.

Limitations:

- The Collector must receive spans before deciding.
- Spans belonging to the same trace must be held long enough to evaluate.
- Spans sharing a Trace ID must be partitioned/routed to the same tail-sampling processor instance.
- Decision wait, memory, and capacity must be sized appropriately.
- Cannot recover spans already dropped by a head sampler in the application.

### 3.5. Comparison Matrix

| Aspect | Head Sampling | Tail Sampling |
|---|---|---|
| Where is the decision made? | SDK/application when the span starts | Collector after receiving spans |
| Knows final error/latency outcome? | No | Potentially, if sufficient spans arrived |
| Reduces traffic before Collector? | Yes | No; spans still must be sent to Collector |
| Can recover traces dropped upstream? | No | No |
| Components to inspect | Sampling probability, parent sampled flag, SDK sampler | Collector `tail_sampling` policy, decision wait, routing, and memory |

Do not confuse sampling with exporter failure. If a trace is dropped by the sampler, the exporter has no spans to send; increasing exporter retries will not fix it.

## 4. Tracing Bridge and Dependencies

Spring AI Observation requires an integrated tracing implementation to create and export spans. In Spring Boot, Micrometer Tracing typically connects Observations to a bridge such as OpenTelemetry or Brave.

### 4.1. Common Dependency Groups

| Dependency | Role |
|---|---|
| `spring-boot-starter-actuator` | Auto-configuration and management integration |
| `micrometer-tracing-bridge-otel` | Bridges Micrometer Tracing to OpenTelemetry |
| `opentelemetry-exporter-otlp` | Exports spans via OTLP |
| `micrometer-tracing-bridge-brave` | Bridges Micrometer Tracing to Brave |
| `zipkin-reporter-brave` | Exports spans using the Zipkin protocol |
| Spring AI starter/adapter | Instrumentation for Spring AI components by version |

These are bridge/exporter options; do not add multiple bridges at the same time just to experiment. Pick one tracing implementation suited to your stack and use Spring Boot dependency management to align versions.

### 4.2. Maven Example with OpenTelemetry/OTLP

~~~xml
<dependencies>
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
    <!-- Project's Spring AI starter/VectorStore adapter -->
</dependencies>
~~~

Artifact versions should be managed by the Spring Boot dependency management/BOM when the stack is compatible. Do not pin an OpenTelemetry SDK/Exporter version mismatched with the bridge without verifying compatibility.

### 4.3. Gradle Example

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    // Project's Spring AI starter/VectorStore adapter.
}
~~~

### 4.4. Inspecting the Runtime Dependency Tree

Maven:

~~~bash
mvn dependency:tree
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Check:

- Actuator/Micrometer Tracing is present at runtime.
- Exactly one intended bridge is selected by design.
- The matching exporter is present if spans must be sent out of process.
- Tracing dependencies are not restricted to `test` scope.
- No conflicting OpenTelemetry API/SDK/exporter versions exist.
- Tracing auto-configuration is not unintentionally excluded.

Working metrics do not prove a tracing bridge is installed. A `MeterRegistry` can exist independently of any tracing bridge.

## 5. Checking `ObservationRegistry` and Tracing Handlers

Spring Boot typically auto-configures `ObservationRegistry` and appropriate handlers when dependencies are present. However, a custom bean can cause auto-configuration to back off.

### 5.1. Custom `ObservationRegistry`

An error-prone example:

~~~java
@Bean
ObservationRegistry observationRegistry() {
    return ObservationRegistry.create();
}
~~~

A manually created registry does not automatically include the tracing handlers or meter handlers that Boot sets up in the context. If application code uses this registry while Spring AI uses another, Observations may also enter two separate pipelines.

In Spring Boot, prefer injecting the framework-managed registry. If you truly need a standalone registry, register the right handlers and verify all instrumentation uses the intended instance.

### 5.2. Inspecting Handlers and Registries

Check via bean diagnostics/condition report:

- Which `ObservationRegistry` is injected into services?
- Which registry does the Spring AI adapter receive?
- Are a tracing bridge and tracing handler present?
- Is a tracing SDK/provider created?
- Are an exporter and `SpanProcessor` configured?
- Is a custom `ObservationFilter`/`Convention` altering or dropping spans?

Do not merely check that a bean class exists. A handler can be instantiated without being registered on the actual registry receiving Observations.

### 5.3. Observation Probe

You can emit a test Observation in test/dev:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class TraceObservationProbe {
    private final ObservationRegistry registry;

    public TraceObservationProbe(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void run() {
        Observation.createNotStarted("app.telemetry.trace.probe", registry)
                .lowCardinalityKeyValue("probe", "trace-path")
                .observe(() -> {
                    // Work containing no sensitive data.
                });
    }
}
~~~

This probe only creates a span if the registry has a suitable tracing handler and the sampler keeps the trace. If the metrics probe succeeds yet the trace probe does not appear, focus on bridge, handler, and sampler. If the probe appears yet VectorStore spans are missing, check the adapter/version/code path.

## 6. Configuring the OTLP or Zipkin Exporter

An application may create spans yet fail to send them because the exporter is unconfigured, the endpoint is wrong, or the connection fails.

### 6.1. OTLP Transport

OTLP commonly has two transports:

| Transport | Typical Default Port | Sample Endpoint |
|---|---:|---|
| OTLP/gRPC | 4317 | `otel-collector:4317` |
| OTLP/HTTP | 4318 | `http://otel-collector:4318/v1/traces` |

Ports and paths may be changed by deployment. Do not assume HTTP and gRPC endpoints share the same URL/path. If using OTLP/HTTP, check whether the traces endpoint has the suffix expected by your exporter/SDK configuration; some configurations accept a base endpoint and append the path automatically, while others require the full URL.

### 6.2. Spring Boot OTLP Property

In Spring Boot versions supporting OTLP tracing auto-configuration, the endpoint can be configured via the corresponding property, for example:

~~~yaml
management:
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
~~~

Property names, defaults, transports, and interaction with exporter dependencies depend on the Spring Boot version. Verify against configuration metadata/reference for your exact version. If a property is not bound, the exporter may fall back to `localhost` or a default endpoint.

### 6.3. Zipkin Exporter

If the stack uses Brave/Zipkin, configure the corresponding Zipkin endpoint, typically Zipkin's ingest API:

~~~yaml
management:
  zipkin:
    tracing:
      endpoint: http://zipkin:9411/api/v2/spans
~~~

Do not configure a Zipkin endpoint when the application only has an OTLP exporter, or vice versa. Identify which exporter implementation is actually being created from runtime dependencies and the condition report.

### 6.4. Batching and Flushing

Tracing exporters usually use a processor/batch queue to accumulate spans before sending. Traces may not appear immediately if:

- The batch has not reached its export threshold.
- The scheduled delay has not elapsed.
- The queue is full or the exporter is retrying.
- The request finishes, then the process is killed before flushing.
- The shutdown hook does not run or its timeout is too short.
- The export timeout is shorter than what network/backend latency requires.

Locally/in tests, you can use a synchronous processor or explicit flush for diagnosis. In production, keep reasonable batching and ensure graceful shutdown has enough time to flush.

Do not force-flush on every request; that can increase latency and exporter load.

## 7. Checking Network, DNS, TLS, and Authentication

### 7.1. Verify the Endpoint from Where the Application Runs

If the application runs in containers/Kubernetes, test connectivity from the same network namespace or an approved debug pod. Being able to reach Collector from a laptop does not prove the application container has a route to it.

Check:

- DNS resolves the service name.
- Host/port match the listening receiver.
- Container/pod has an egress route.
- NetworkPolicy/firewall/security groups allow traffic.
- Service port and `targetPort` map properly.
- Collector receiver binds to a reachable interface.
- Proxy/service mesh does not block or alter the protocol.

### 7.2. OTLP/gRPC vs. OTLP/HTTP

Mismatched transports can cause errors even when the host/port are open:

- A gRPC client calling an HTTP endpoint.
- An HTTP client posting to a gRPC port.
- URL missing or mismatching `/v1/traces`.
- TLS enabled on one side while the other speaks plaintext.
- A proxy only supporting HTTP/1.1 while gRPC requires HTTP/2.

Verify protocol, receiver config, exporter config, and TLS handshake. Do not test an open port and conclude the protocol works.

### 7.3. TLS and Certificates

TLS failures typically come from:

- Untrusted CA.
- Expired certificate.
- SAN/hostname mismatch.
- Wrong SNI.
- Collector requires mTLS, yet the client sends no certificate.
- Reverse proxy terminates TLS at a different layer.

Do not disable certificate verification in production to "make traces work." Install the proper CA/client certificates and verify hostnames.

### 7.4. Authentication and Tenant Routing

Backends may require a bearer token, API key, or tenant header. If missing or invalid, the exporter may receive 401/403. Some backends return 200/202 for ingest while routing data to a different tenant/project.

Check:

- Are credentials still valid?
- Are headers supported and sent accurately by the exporter?
- Does the Collector forward auth headers/tenant resources?
- Is the backend project/tenant right?
- Are secrets mounted and readable by the right process user?

Do not print tokens in logs or share them in incident tickets. Use a secret manager/mounted secret files and log only error categories/status codes.

## 8. OpenTelemetry Collector: Receiver, Processor, and Exporter

If the application exports OTLP to a Collector, verify the Collector actually receives traces and the `traces` pipeline connects all components.

### 8.1. Example Collector OTLP Pipeline

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:

exporters:
  otlp:
    endpoint: tracing-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

This is an illustrative lab configuration; `insecure: true` is only suitable for isolated non-TLS environments, not production. Production requires TLS, CA, and authentication appropriate for the backend. Exporter names and schema may vary across Collector distributions/versions.

### 8.2. Checking Pipeline Wiring

Declaring a receiver is not enough; it must be referenced in `service.pipelines.traces`. Likewise:

- Pipeline type must be `traces`, not `metrics`.
- Processors must be wired into the right pipeline.
- Exporters must be listed in the pipeline and initialized.
- Exporter endpoint/TLS/auth must be valid.
- Collector config must be loaded and properly reloaded/restarted.

An exporter declared in config but unused in a pipeline will receive no spans.

### 8.3. Tail Sampling Processor

If using tail sampling, the pipeline might include:

~~~yaml
processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
~~~

This is an abbreviated example; tail sampling needs sizing for capacity, decision wait, expected trace volume, and routing so spans with the same Trace ID reach the same processor instance. If spans of a single trace are scattered across uncoordinated Collectors, tail-sampling decisions may lack data.

If normal traces are missing while error traces appear, a tail-sampling policy may intentionally be keeping error traces and dropping others. Check policies before concluding the exporter is broken.

### 8.4. Collector Self-Observability

Observe the Collector via:

- Receiver accepted/refused spans.
- Processor dropped spans.
- Exporter sent/failed spans.
- Exporter queue size/capacity.
- Retry counts and send failures.
- Memory limiter refused data.
- Collector logs and health status.

Internal metric names depend on the Collector version/distribution. Inspect your Collector's telemetry endpoint and logs; do not copy metric names from another version without verifying.

## 9. Context Propagation and Lost Child Spans

A root trace appearing without VectorStore/ChatModel child spans can be caused by context propagation.

### 9.1. Synchronous vs. Asynchronous

Within the same thread, Observation scope usually propagates via the current context. When crossing into:

- `Executor`/`ThreadPoolTaskExecutor`.
- `CompletableFuture`.
- Reactor scheduler.
- `@Async`.
- Message queues or event buses.
- HTTP/gRPC calls to another service.

context may not propagate automatically unless instrumentation/context-propagation is configured.

### 9.2. Symptoms

| Symptom | Causes to Check |
|---|---|
| Root span exists, child span missing | Child code path uninstrumented, sampled out, or filtered |
| Child span has a different Trace ID | Context propagation lost or a new root created |
| Spans missing only in async branch | Executor/reactive context not propagated |
| Downstream HTTP creates a new trace | Trace context headers not injected/extracted |
| Span starts, yet duration is abnormal | Scope closed too early or async task outlives scope |

### 9.3. Using Context Propagation Properly

With Spring Boot/Micrometer, check context propagation support and executor instrumentation for your version. If using `TaskExecutor`, configure the executor to propagate context using the mechanism provided by Spring Boot/Micrometer in your stack. Do not manually copy Trace ID into a tag and treat that as distributed tracing; standard trace context propagation is needed to form parent-child relationships.

For HTTP, verify W3C Trace Context `traceparent` and `tracestate`, or B3 if the system explicitly uses B3. Services must agree on propagators and header policies.

Do not attach raw baggage containing user/tenant data without an explicit policy. Baggage propagates across many services and can leak data in downstream logs/traces.

### 9.4. Nested Observation Example

~~~java
import java.util.List;
import java.util.Objects;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public final class ObservedRetrievalService {
    private final VectorStore vectorStore;
    private final ObservationRegistry observations;

    public ObservedRetrievalService(
            VectorStore vectorStore,
            ObservationRegistry observations) {
        this.vectorStore = Objects.requireNonNull(vectorStore);
        this.observations = Objects.requireNonNull(observations);
    }

    public List<Document> retrieve(String question) {
        return Observation.createNotStarted(
                        "app.rag.retrieve", observations)
                .lowCardinalityKeyValue("store.role", "policy-search")
                .observe(() -> {
                    SearchRequest request = SearchRequest.builder()
                            .query(question)
                            .topK(5)
                            .build();

                    return Observation.createNotStarted(
                                    "app.rag.vector_search", observations)
                            .lowCardinalityKeyValue(
                                    "store.role", "policy-search")
                            .observe(() ->
                                    vectorStore.similaritySearch(request));
                });
    }
}
~~~

This code illustrates two nested Observations; the child span appears when the tracing handler and active context work properly. The Spring AI adapter may already create its own observation, so there is no need to wrap every method just to produce duplicate spans. Before adding instrumentation, inspect existing spans and keep names/attributes aligned with a clear purpose.

Do not place questions or document contents into span attributes. Use only controlled role/config/outcome values.

## 10. Exporter Queue, Timeout, and Graceful Shutdown

### 10.1. Why Might Spans Not Be Sent Yet?

A batch exporter may hold spans in a queue waiting for:

- Reaching the batch size.
- Scheduled delay elapsing.
- Force flush or shutdown.

Traces not appearing immediately right after a request may simply be export batching, but if they still do not appear after waiting, inspect queue metrics and exporter errors.

### 10.2. Indicators to Observe

- Spans started/ended/recorded.
- Spans sampled/dropped.
- Export requests and export failures.
- Queue size/capacity.
- Export duration.
- Retry count/backoff.
- Collector accepted/refused/sent/failed spans.
- Shutdown flush duration/timeouts.

Metric names depend on the SDK/exporter. If metrics are unavailable, enable bounded diagnostic logs or use a test exporter in a test environment.

### 10.3. Abrupt Process Termination

When a container hits `kill -9`, OOM, or a shutdown timeout that is too short, the batch queue may remain unflushed. You should:

- Use graceful shutdown and allow the process enough time to finish.
- Set the termination grace period longer than expected flush duration.
- Monitor OOMs/restarts and exporter queues.
- Avoid calling force flush after every request.
- Avoid unbounded queues; oversized queues increase memory pressure.

### 10.4. Export Timeouts

If the exporter times out:

- Check backend/Collector response times.
- Check DNS/network/TLS/auth.
- Check batch size and payload size.
- Check exporter timeout/retry/backoff settings.
- Check backend rate limits and Collector queues.

Simply raising the timeout can cause threads/queues to hold resources longer. First determine whether the backend is slow, the network is failing, or the exporter is sending the wrong protocol.

## 11. Security When Troubleshooting Traces

Traces can contain prompts, queries, document contents, tool arguments, exceptions, and identifiers. During investigation:

- Do not enable raw prompt/query/document capture solely to locate a trace.
- Do not log authorization headers, API keys, or exporter tokens.
- Use random/opaque trace IDs for correlation; never use user IDs as metric labels.
- Keep low-cardinality attributes such as service, operation, store role, and environment.
- Restrict trace backend viewing permissions and retention.
- Redact before exporting outside trusted zones.
- Use synthetic canary fixtures when testing export.
- Do not paste trace payloads containing PII/secrets into tickets or chat.

Sampling is not a security control. Retained traces must still go through redaction, ACLs, encryption, and retention policies.

## 12. Quick Diagnosis Matrix

| Symptom | Likely Cause | Evidence to Check |
|---|---|---|
| Metrics exist, traces do not | Missing tracing bridge/handler or sampler dropped | Dependency tree, `ObservationRegistry` handlers, sampling |
| Observation probe runs, exporter receives nothing | No tracing handler/exporter or sampler dropped | SDK span processor, sampled state, exporter logs |
| Traces appear only ~10% of the time | Ratio/head sampling | Sampling probability and parent sampled flag |
| Only error traces appear | Tail-sampling policy keeps errors | Collector `tail_sampling` policies |
| Span exists in app, Collector does not receive | Exporter endpoint/network/TLS/auth | Export errors, Collector receiver counters/logs |
| Collector receives spans, backend does not | Processor drop or exporter failure | Pipeline wiring, processor/exporter metrics |
| Root span exists, child span missing | Missing instrumentation or broken context propagation | Trace ID/parent ID, executor/reactive context |
| Trace ID changes across async boundary | Context lost or new root created | Executor/context propagation instrumentation |
| Traces appear delayed | Batch queue/scheduled delay | Exporter queue, flush, and export duration |
| Traces lost on restart | Shutdown did not flush or process killed | Restart/OOM logs, shutdown timeout |
| Export returns 401/403 | Invalid credentials/tenant header | Auth config, secret mount, backend response |
| Export returns 404 | Wrong endpoint/path or protocol | OTLP path, gRPC/HTTP receiver |
| Export returns 200, UI shows nothing | Wrong tenant/project/time range or indexing delay | Backend ingest/query logs and datasource |
| Only certain services are missing | Inconsistent sampling/context propagation/dependencies | Versions, samplers, headers, service configs |

## 13. Ordered Investigation Runbook

1. **Create a fixture request:** run a RAG request identifiable by timestamp/opaque run reference without using real data.
2. **Verify Observation:** check whether instrumentation emits an Observation around the service/VectorStore/ChatModel.
3. **Verify tracing bridge:** check runtime dependencies and tracing handlers in `ObservationRegistry`.
4. **Check the sampler:** verify probability, parent-based decisions, and tail-sampling policies.
5. **Check span recording:** verify spans are created/recorded before the exporter.
6. **Check the exporter:** verify OTLP/Zipkin implementation, endpoint, protocol, and batch processor.
7. **Check the network:** from the actual container/pod, verify DNS, ports, TLS, auth, and route to Collector/backend.
8. **Check the Collector:** receiver accepted, processor dropped, exporter failed, queues, and pipeline wiring.
9. **Check context propagation:** compare Trace ID/parent ID across root, async child, and downstream services.
10. **Check the backend:** ingest status, tenant/project, indexing delay, and query API.
11. **Check the UI:** service name, time range, environment, trace ID, and datasource.
12. **Add regression tests:** keep an integration test proving spans flow from a fixture request to a test collector/backend.

### 13.1. Fast Isolation Steps

Locally/in tests, you can temporarily:

- Raise sampling probability to `1.0` for a single test run.
- Use a Collector debug exporter or test exporter.
- Disable tail-sampling policies in the test environment.
- Use a simple synchronous fixture request first before testing async.
- Export to a local endpoint known to work.

If traces appear when sampling is raised to `1.0`, investigate the sampling policy. If spans are created yet the test exporter receives nothing, investigate the tracing handler/processor. If the test exporter receives them yet the Collector does not, investigate exporter/network. Once identified, restore sampling and production policy settings.

Do not leave 100% sampling or verbose debug exporters enabled indefinitely in production.

## 14. Testing Tracing

### 14.1. Unit Testing the Observation Lifecycle

A custom test handler can verify Observations are started and stopped:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class ObservationLifecycleTest {
    @Test
    void observationIsStartedAndStopped() {
        var started = new AtomicInteger();
        var stopped = new AtomicInteger();
        var registry = ObservationRegistry.create();

        registry.observationConfig().observationHandler(
                new ObservationHandler<Observation.Context>() {
                    @Override
                    public boolean supportsContext(
                            Observation.Context context) {
                        return true;
                    }

                    @Override
                    public void onStart(Observation.Context context) {
                        started.incrementAndGet();
                    }

                    @Override
                    public void onStop(Observation.Context context) {
                        stopped.incrementAndGet();
                    }
                });

        Observation.createNotStarted("app.trace.test", registry)
                .observe(() -> {
                });

        assertThat(started.get()).isEqualTo(1);
        assertThat(stopped.get()).isEqualTo(1);
    }
}
~~~

This test only proves Observation lifecycle. It does not prove the tracing bridge creates spans, the sampler retains spans, or the exporter sends data.

### 14.2. Integration Testing with a Tracing Exporter

An integration test should:

1. Start a Spring Boot context with a tracing bridge and exporter matching target config.
2. Use a test exporter or Collector test endpoint to receive spans.
3. Call a fixture RAG endpoint that creates a root Observation and a VectorStore child operation.
4. Wait for batch export completion or flush using the API/test harness for your version.
5. Verify expected Trace ID, span names, and parent-child relationships.
6. Verify error/status when a fixture intentionally triggers an error.
7. Verify raw queries, prompts, and document contents are not exported outside policy.
8. Check that async branches preserve the right trace context.

Do not merely assert the HTTP request returned 200. An application can return successful responses while the tracing pipeline is completely broken.

### 14.3. Collector Smoke Test

In an integration environment, send a non-sensitive canary span to the Collector and verify:

- Receiver accepted the span.
- Processors did not drop it outside policy.
- Exporter sent successfully.
- Backend query finds the trace ID.

Canary traces should use bounded service/operation names and contain no user/tenant IDs, prompts, or document contents.

## 15. Common Mistakes

1. **Assuming an Observation guarantees a trace.** A tracing handler/bridge is required.
2. **Assuming having metrics means tracing already works.** Meter handlers and tracing handlers are separate paths.
3. **Forgetting sampling probability.** Traces can be intentionally dropped before the exporter.
4. **Leaving 100% sampling on long-term in production.** This can greatly increase load and cost.
5. **Expecting the tail sampler to recover traces already dropped by the SDK.** The Collector never received those spans.
6. **Checking only the exporter URL.** Wrong protocol, TLS, auth, path, or network still causes export failures.
7. **Declaring a Collector receiver and forgetting the `traces` pipeline.** Unwired receivers do not process traces.
8. **Configuring tail sampling across multiple Collectors without trace affinity.** Spans of the same trace can get split across instances.
9. **Ignoring batch queues and shutdown flushing.** The process may stop before sending spans.
10. **Creating a custom `ObservationRegistry` without a tracing handler.** Auto-configuration may have backed off.
11. **Losing context across executor/reactive boundaries.** Child spans can become standalone traces or vanish.
12. **Adding trace ID as a metric label.** This creates extreme cardinality.
13. **Treating HTTP 200 from Collector as proof the backend indexed it.** Ingest and search are distinct steps.
14. **Enabling raw prompt/document capture to debug.** This can expose sensitive data.
15. **Testing only Observation lifecycle.** You need integration tests for sampler, exporter, and Collector.

## 16. Self-Practice Exercise

**Scenario:** A Spring AI application uses Micrometer Observation and OTLP. VectorStore metrics are complete, yet traces appear inconsistently; some traces have a root span but are missing the VectorStore child span.

Tasks:

1. Inspect the dependency tree to confirm Actuator, Micrometer Tracing bridge, and OTLP exporter.
2. Confirm `ObservationRegistry` is managed by Spring Boot and has a tracing handler.
3. Create an Observation probe and a fixture RAG request.
4. Set sampling probability = `1.0` in a short test and compare results with the default config.
5. Check the parent sampled flag in the trace context received from upstream.
6. Verify OTLP protocol, port, endpoint path, and Collector receiver.
7. Use Collector debug/test exporter to see whether spans reach the Collector.
8. Inspect the `tail_sampling` processor and `traces` pipeline if present.
9. Inspect exporter queue, retries, TLS, auth, and graceful shutdown.
10. Run the same request through synchronous and async executors; compare Trace ID/parent ID.
11. Check backend ingest and query API before investigating the dashboard.
12. Write an integration test verifying root/child spans and privacy policy.

**Self-Check Questions:**

- How does an Observation differ from a span?
- Why can metrics exist while traces do not?
- When do head sampling and tail sampling make their decisions?
- Why can tail sampling not recover spans already dropped by the SDK?
- How does a parent-based sampler affect downstream services?
- How do OTLP/gRPC and OTLP/HTTP differ in ports and protocols?
- Why must a Collector receiver be wired into the `traces` pipeline?
- How can a batch processor cause traces to appear delayed or get lost on shutdown?
- What symptoms occur when context is lost across an executor?
- How do you distinguish successful exporter delivery from backend trace indexing?

## 17. Deployment Checklist

- [ ] Spring AI instrumentation/Observation exists for the code paths to observe.
- [ ] A compatible Micrometer Tracing bridge or tracing SDK is present at runtime.
- [ ] The active `ObservationRegistry` has a tracing handler.
- [ ] No custom registry removes handlers or creates separate isolated registries.
- [ ] Sampling probability/parent-based policy is verified.
- [ ] Head sampling and tail sampling are clearly distinguished; do not expect tail sampling to recover dropped spans.
- [ ] Exporter uses the right protocol, endpoint, port, and path.
- [ ] TLS, CA, hostname, authentication, and tenant routing work.
- [ ] Collector receiver, processors, and exporter are wired in the `traces` pipeline.
- [ ] Tail sampling has suitable capacity, decision wait, and trace affinity if enabled.
- [ ] Export queue, retries, failures, and shutdown flush are monitored.
- [ ] Async executor/reactive/HTTP boundaries have proper context propagation.
- [ ] Backend ingest and search APIs are checked before the dashboard.
- [ ] Trace attributes follow allowlist/redaction rules; no raw prompts/documents/secrets are emitted.
- [ ] Observation lifecycle tests and exporter/Collector integration tests exist.
- [ ] A canary trace smoke test runs after upgrading Spring Boot, Spring AI, Micrometer, or Collector.

## Summary

Missing traces can happen because an Observation was not emitted, a tracing bridge/handler is missing, the sampler intentionally dropped it, context was lost, the exporter failed to send, or the backend has not stored/indexed the data. Distinguish each state: Observation, span creation, sampling, export, Collector ingestion, and backend search. Metrics can still work when no tracing handler exists; traces can be created yet dropped by a head sampler before the exporter.

An effective investigation workflow starts with a fixture request and 100% sampling in a short test, then checks registry/handlers, dependencies, exporter protocol, endpoints, network/TLS/auth, Collector pipelines, and backend queries. If only child spans are missing, focus on instrumentation and context propagation across async/service boundaries. Once the root cause is identified, restore production sampling policy, keep privacy controls intact, and add integration tests to catch regressions.

## References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): Observations for `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, sampling, and exporter integration.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): `ObservationRegistry`, handlers, and context.
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/): tracing bridges, spans, sampling, and propagation.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head sampling, parent-based sampling, and sampling decisions.
- [OpenTelemetry — Collector](https://opentelemetry.io/docs/collector/): receivers, processors, exporters, and pipelines.
- [OpenTelemetry — OTLP](https://opentelemetry.io/docs/specs/otlp/): OTLP protocol, gRPC, and HTTP transport.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): trace context and propagation across services.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate`.
- [Zipkin](https://zipkin.io/): Zipkin tracing backend and ingest API.
