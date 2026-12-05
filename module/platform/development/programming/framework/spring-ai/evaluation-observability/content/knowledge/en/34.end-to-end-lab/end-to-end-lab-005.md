# Enabling Metrics and Traces for a RAG or Tool-Calling Flow

> **Chapter:** End-to-End Lab  
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows; while measuring metrics, traces, cost, and latency to detect causes of degradation across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how Spring AI creates Micrometer observations for `ChatClient`, `ChatModel`, `Advisor`, `EmbeddingModel`, `VectorStore`, and tool calls.
2. Enable metrics with Spring Boot Actuator and export them via Prometheus.
3. Enable distributed tracing with Micrometer Tracing/OpenTelemetry and send spans over OTLP.
4. Read the span tree of a RAG or tool-calling request and pinpoint which component causes latency.
5. Distinguish metric timers, active operations, token usage, and trace spans.
6. Create a custom observation for the full RAG pipeline and metrics for business outcomes to monitor.
7. Design appropriate low-cardinality tags, sampling, and context propagation.
8. Verify telemetry is working, build a starter dashboard, and troubleshoot common issues.

## 1. Metrics, Traces, and Logs Answer Different Questions

A Spring AI application can respond slowly because vector search takes a long time, the model provider responds slowly, a tool service times out, or the prompt/context is too large. Three telemetry pillars help investigate at three levels:

| Telemetry Type | Primary Question | Example |
| --- | --- | --- |
| Metrics | How often does an event occur, how fast/slow is it, and what is the trend? | P95 model latency, tokens/minute, tool error rate |
| Traces | Which steps did a specific request pass through and where was time spent? | HTTP request → RAG advisor → vector query → chat model |
| Logs | Which specific event happened and what details need reading? | Timeouts, provider errors, retries, validation failures |

Spring AI uses Micrometer Observation to emit observability signals for AI components. Spring Boot wires observations to metrics and tracing handlers. A single observation can produce timers/counters and spans, so the same operation can appear in both metrics dashboards and the trace backend.

Metrics are typically aggregated across tags with bounded values. Traces retain per-request details, including parent/child relationships between spans. Logs record event details and can carry `traceId`/`spanId` to jump to the matching trace.

### Built-In Instrumentation Coverage

Spring AI 2.1.0 includes observations for:

| Component | Observation | What to Observe |
| --- | --- | --- |
| `ChatClient` | `spring.ai.chat.client` | Duration of the full `call()` or `stream()` invocation |
| `Advisor` | `spring.ai.advisor` | Duration of each advisor, including inner advisors |
| `ChatModel` | `gen_ai.client.operation` | Model call duration, provider, model name, and token usage |
| `EmbeddingModel` | `gen_ai.client.operation` | Embedding generation duration and token usage if supported by provider |
| `VectorStore` | `db.vector.client.operation` | Duration of query/add/upsert/delete and vector database type |
| Tool calling | `spring.ai.tool` | Tool execution duration, tool name, and tracing context |

`EmbeddingModel` instrumentation currently depends on the provider. Spring AI 2.1.0 documentation lists supported implementations including Mistral AI, Ollama, and OpenAI. If another provider lacks built-in observation, add custom instrumentation at the embedding service boundary.

## 2. Understanding the Trace Tree of a RAG Flow

A RAG request usually spans multiple steps. The diagram below shows the logical structure; exact spans depend on the advisor, retriever, vector store, model provider, and application configuration.

```mermaid
flowchart TD
    A["HTTP server request"] --> B["app.rag.pipeline"]
    B --> C["spring.ai.chat.client"]
    C --> D["spring.ai.advisor"]
    D --> E["EmbeddingModel query"]
    E --> F["db.vector.client.operation: query"]
    D --> G["gen_ai.client.operation: chat"]
    G --> H["Final response"]
```

For example, a trace might show:

- HTTP server span: 1.8 seconds.
- Custom `app.rag.pipeline`: 1.7 seconds.
- Vector store query: 90 ms.
- Chat model call: 1.35 seconds.
- Remaining time: prompt assembly, document mapping, and serialization.

These are illustrative figures. When reading real traces, interpret durations by parent/child hierarchy and span duration. Never add a parent span's duration to its child spans to compute total request time: the parent normally already includes the child's execution time.

### Distinguishing ChatClient and ChatModel Duration

`spring.ai.chat.client` measures the entire `ChatClient` call. It can encompass advisors, retrieval, model calls, and inner tool calls. `gen_ai.client.operation` measures execution time at `ChatModel`. When `ChatClient` takes 2 seconds while the model only takes 1.2 seconds, open the trace to see whether the remaining 800 ms sits in advisors, retrieval, or application processing.

## 3. Preparing Dependencies

The examples below assume Spring Boot 4.2.x and Spring AI 2.1.0. Let Spring Boot dependency management and the Spring AI BOM align versions consistently.

For Maven, add Actuator, Prometheus registry, and the OpenTelemetry tracing starter:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-opentelemetry</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Your application still needs the starters for its chat model provider and vector store. A RAG example using `RetrievalAugmentationAdvisor` also needs the `spring-ai-rag` module:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
```

If using a different registry, swap `micrometer-registry-prometheus` for the corresponding Micrometer registry. Spring Boot auto-configures the registry when the matching dependency is on the classpath. For OpenTelemetry, Spring Boot 4.2 uses `spring-boot-starter-opentelemetry` to configure Micrometer Tracing and the OTLP trace exporter.

## 4. Configuring Metrics and Tracing

We choose two telemetry export paths:

- Metrics are scraped by Prometheus via `/actuator/prometheus`.
- Traces are exported to an OpenTelemetry Collector over OTLP HTTP.

Add the following configuration to `application.yml`:

```yaml
spring:
  application:
    name: spring-ai-rag-demo
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
    vectorstore:
      observations:
        log-query-response: false
    tools:
      observations:
        include-content: false

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    resource-attributes:
      service.name: spring-ai-rag-demo
      deployment.environment: local
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
```

Explanation of key settings:

- `spring.ai.chat.client.observations.*` controls prompt/completion logging at the `ChatClient` layer.
- `spring.ai.chat.observations.*` controls prompt/completion logging at the `ChatModel` layer.
- `spring.ai.vectorstore.observations.log-query-response` defaults to `false`; do not enable it without governing the data inside documents.
- `spring.ai.tools.observations.include-content` defaults to `false`; do not export tool arguments/results into spans without redaction and access controls.
- `management.tracing.sampling.probability: 1.0` samples 100% of traces locally for easy observation.
- `management.opentelemetry.resource-attributes` sets service name and environment to distinguish traces across applications.
- `management.endpoints.web.exposure.include` exposes the Prometheus and metrics endpoints. In real environments, restrict management endpoints to internal networks or protect them with authentication/authorization.

Never enable logging for prompts, completions, vector query responses, or tool contents just to put more data on a dashboard. These fields can contain PII, internal content, access tokens, or business data. When investigating a specific bug, use redacted data and enable logging within a tightly controlled scope and time window.

### Configuring Histograms for P95/P99

Default timers provide count, sum, and max. To compute aggregated percentiles in Prometheus, enable histogram buckets for the observations you want to measure:

```properties
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
management.metrics.distribution.percentiles-histogram.db.vector.client.operation=true
management.metrics.distribution.percentiles-histogram.gen_ai.chat.client=true
```

Enable histograms only for timers with clear operational value. Histograms increase time-series cardinality and storage cost, so avoid enabling them indiscriminately.

## 5. Running Prometheus and OpenTelemetry Collector

Prometheus scrapes metrics from the application at `/actuator/prometheus`. A minimal scrape config:

```yaml
scrape_configs:
  - job_name: spring-ai-rag-demo
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - localhost:8080
```

OpenTelemetry Collector receives OTLP traces on HTTP port 4318. A condensed config example for local verification:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [debug]
```

The `debug` exporter is suitable only for local verification. In production, replace it with the exporter for the trace backend operated by your organization. Collector and backend must use the same endpoint/protocol as the application configuration.

## 6. Enabling Tracing for a RAG Flow

Spring AI automatically instruments `VectorStore` and supported models. You simply configure the RAG advisor properly and call through `ChatClient`.

Example using `RetrievalAugmentationAdvisor` with `VectorStoreDocumentRetriever`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.stereotype.Service;

@Service
class KnowledgeAssistant {
    private final ChatClient chatClient;

    KnowledgeAssistant(ChatModel chatModel, VectorStore vectorStore) {
        var ragAdvisor = RetrievalAugmentationAdvisor.builder()
                .documentRetriever(
                        VectorStoreDocumentRetriever.builder()
                                .vectorStore(vectorStore)
                                .similarityThreshold(0.50)
                                .build())
                .build();

        this.chatClient = ChatClient.builder(chatModel)
                .defaultAdvisors(ragAdvisor)
                .build();
    }

    String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

When `answer()` is called inside an HTTP request with active tracing context, observations for `ChatClient`, advisors, embedding model (if supported by provider), vector store, and chat model are linked in the same trace.

### How to Read a RAG Trace

1. Find the trace by service name and request timestamp.
2. Open the root HTTP span to inspect total latency and request status.
3. Locate the `spring.ai.chat.client` span to check the duration of the overall `ChatClient` call.
4. Expand `spring.ai.advisor` spans to see which advisor consumes time.
5. Locate `db.vector.client.operation` with `db.operation.name=query` to inspect vector search.
6. Locate `gen_ai.client.operation` with `gen_ai.operation.name=chat` to inspect the model call.
7. Compare child spans to determine whether retrieval, embedding, model, or downstream services are the bottleneck.

A RAG advisor can invoke the model multiple times when query transformation, rewriting, or advanced processing steps are used. Never assume a RAG request has exactly one chat model span.

## 7. Enabling Tracing for a Tool-Calling Flow

With `ChatClient`, `ToolCallingAdvisor` is registered by default to drive the tool execution loop. When the model requests a tool, Spring AI records the `spring.ai.tool` observation, measures tool call duration, and propagates tracing context when a tracer is present.

Example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.stereotype.Service;

record OrderRequest(String orderId) {}

@Service
class OrderAssistant {
    private final ChatClient chatClient;
    private final ToolCallback orderStatusTool;

    OrderAssistant(ChatModel chatModel, OrderService orderService) {
        this.chatClient = ChatClient.builder(chatModel).build();
        this.orderStatusTool = FunctionToolCallback.builder(
                        "getOrderStatus",
                        (OrderRequest request) ->
                                orderService.getStatus(request.orderId()))
                .description("Get the current status of an order")
                .inputType(OrderRequest.class)
                .build();
    }

    String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .tools(orderStatusTool)
                .call()
                .content();
    }
}
```

In the trace, look for `spring.ai.tool` and low-cardinality attributes such as:

| Attribute | Meaning |
| --- | --- |
| `gen_ai.operation.name` | `execute_tool` |
| `gen_ai.system` | `spring_ai` |
| `spring.ai.kind` | `tool_call` |
| `spring.ai.tool.definition.name` | Tool name |
| `spring.ai.tool.type` | Tool type, default `function` |

Attributes such as tool-call ID, schema, arguments, and result are high-cardinality. Arguments/results are not exported by default. If the application invokes tools directly via `ChatModel` instead of `ChatClient`/`ToolCallingAdvisor`, the application manages the loop itself; do not expect advisor observations to appear automatically.

## 8. Creating a Custom Observation for the Entire Pipeline

Spring AI's built-in observations measure individual components. Sometimes dashboards also need end-to-end pipeline duration broken down by version or retrieval strategy. You can wrap the business flow with a custom observation.

```java
import java.util.function.Supplier;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
class RagPipelineObservation {
    private final ObservationRegistry observationRegistry;

    RagPipelineObservation(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    <T> T observe(
            String pipelineVersion,
            String retrievalMode,
            String requestId,
            Supplier<T> work) {

        return Observation.createNotStarted(
                        "app.rag.pipeline", observationRegistry)
                .lowCardinalityKeyValue(
                        "rag.pipeline.version", pipelineVersion)
                .lowCardinalityKeyValue(
                        "rag.retrieval.mode", retrievalMode)
                .highCardinalityKeyValue(
                        "app.request.id", requestId)
                .observe(work::get);
    }
}
```

Usage:

```java
String answer = ragPipelineObservation.observe(
        "rag-v3",
        "vector-store",
        requestId,
        () -> knowledgeAssistant.answer(question));
```

`rag.pipeline.version` and `rag.retrieval.mode` have bounded value sets so they work well as low-cardinality tags. `requestId` is nearly unique per request, so mark it high-cardinality so it appears only in traces. Never put raw question text into tags or default span attributes.

Do not double-wrap an already-instrumented operation solely to generate a duplicate timer. The custom observation here measures the overall business pipeline, whereas Spring AI observations measure internal components.

## 9. Creating Custom Metrics for Retrieval Quality

Spring AI provides latency and token usage for instrumented components. Application-specific quality indicators such as empty retrievals, returned document counts, or fallback frequency need to be recorded at the business layer.

Example using `MeterRegistry`:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
class RagQualityMetrics {
    private final MeterRegistry registry;

    RagQualityMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void recordRetrieval(String strategy, int documentCount) {
        DistributionSummary.builder("app.rag.retrieval.documents")
                .description("Number of documents returned by retrieval")
                .baseUnit("documents")
                .tag("strategy", strategy)
                .register(registry)
                .record(documentCount);

        if (documentCount == 0) {
            Counter.builder("app.rag.retrieval.empty")
                    .description("Retrieval operations returning no documents")
                    .tag("strategy", strategy)
                    .register(registry)
                    .increment();
        }
    }
}
```

Call `recordRetrieval()` immediately after the retriever returns results. The `strategy` value must come from an application-defined enum/allowlist, such as `vector`, `hybrid`, or `keyword`; never use the query, user ID, or document ID as a tag.

You can expand with additional business metrics:

| Suggested Metric | Type | Meaning |
| --- | --- | --- |
| `app.rag.retrieval.documents` | Distribution summary | Number of documents per retrieval |
| `app.rag.retrieval.empty` | Counter | Retrievals returning zero documents |
| `app.rag.answer.abstention` | Counter | Answers abstained due to insufficient evidence |
| `app.rag.evaluation.relevance` | Counter/Timer by outcome | Relevance pass/fail counts |
| `app.rag.evaluation.unsupported_claims` | Counter | Claims unsupported by evidence |
| `app.tool.execution.outcome` | Counter | Tool executions by tool/outcome |

Quality metrics do not replace evaluation datasets. Metrics reveal rates and trends; datasets and traces reveal which cases degraded and why.

### Estimating Cost from Token Usage

Spring AI records token usage when the provider returns token counts. This serves as input for cost estimation; actual billing still depends on model, caching, batching, region, and the pricing table effective at call time.

With pricing defined per million tokens:

\[
\text{estimatedCost} =
\frac{\text{inputTokens}\times\text{inputPricePerMillion}
+ \text{outputTokens}\times\text{outputPricePerMillion}}{1\,000\,000}
\]

Compute and record cost at the application layer with low-cardinality tags such as model, provider, currency, and pricing tier. Also store `pricingVersion` in logs/evaluation records so costs can be recalculated if pricing changes. Never use user ID, request ID, or raw prompts as metric labels. Token usage may be absent if a provider does not report usage; never treat missing values as zero-cost.

### Streaming and Time-to-First-Token

The `ChatClient.stream()` observation measures the duration of the streaming operation. If user experience requires separating time to first token from total stream duration, record additional custom timers/observations in the subscriber:

- `time_to_first_token`: from sending the request until receiving the first chunk.
- `stream_duration`: from subscription until stream completion/cancellation.
- `stream_interrupted`: count of streams cancelled or errored mid-stream.

Do not infer time-to-first-token from total stream duration.

## 10. Reading Spring AI Metrics

With the Prometheus registry, base metric names are converted to snake_case and suffixed by meter type. Key series include:

| Prometheus Series | Meaning |
| --- | --- |
| `gen_ai_chat_client_operation_seconds_count` | Completed `ChatClient` calls/streams |
| `gen_ai_chat_client_operation_seconds_sum` | Total time spent in `ChatClient` operations |
| `gen_ai_chat_client_operation_active_count` | Currently in-flight `ChatClient` operations |
| `gen_ai_client_operation_seconds_count` | Completed model operations |
| `gen_ai_client_operation_seconds_sum` | Total time spent in model operations |
| `gen_ai_client_token_usage_total` | Token usage reported by provider |
| `db_vector_client_operation_seconds_count` | Completed vector store operations |
| `db_vector_client_operation_seconds_sum` | Total time spent in vector store operations |

Common labels on model metrics include:

- `gen_ai_operation_name`: `chat`, `embedding`, `image`, or corresponding operation.
- `gen_ai_system`: provider, e.g. `openai`.
- `gen_ai_request_model`: requested model.
- `gen_ai_response_model`: actual model that served the response, if reported by provider.
- `gen_ai_token_type`: `input`, `output`, or `total`.

For vector store metrics, labels include `db_operation_name` (`query`, `add`, `upsert`, `delete`), `db_system`, and `spring_ai_kind=vector_store`.

Tool calling emits an observation named `spring.ai.tool` with low-cardinality attributes including tool name and tool type. This observation measures execution duration and propagates tracing context. Prometheus series names follow the registry's naming convention; check `/actuator/metrics` or `/actuator/prometheus` to confirm exact series names and labels in your running version.

`*_seconds_sum` and `*_seconds_count` only count completed operations. Active counts reflect operations currently in flight at scrape time. To compute average latency, divide the rate of sum by the rate of count.

## 11. Writing PromQL for Dashboards

### Average ChatModel Latency by Provider/Model

```promql
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_sum{
    gen_ai_operation_name="chat"
  }[5m])
)
/
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="chat"
  }[5m])
)
```

### Token Usage per Minute

Do not sum `input`, `output`, and `total` together, because `total` already equals input plus output:

```promql
sum by (gen_ai_request_model, gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_token_type!="total"
  }[5m])
) * 60
```

### Average Vector Store Query Latency

```promql
sum by (db_system) (
  rate(db_vector_client_operation_seconds_sum{
    db_operation_name="query"
  }[5m])
)
/
sum by (db_system) (
  rate(db_vector_client_operation_seconds_count{
    db_operation_name="query"
  }[5m])
)
```

### P95 Model Latency

First enable histograms for `gen_ai.client.operation` as shown in section 4:

```promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_system) (
    rate(gen_ai_client_operation_seconds_bucket{
      gen_ai_operation_name="chat"
    }[5m])
  )
)
```

Percentiles are only valid when the registry exports histogram buckets. If disabled, do not estimate P95 from `_max` or average.

### P95 Overall ChatClient Operation Latency

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(gen_ai_chat_client_operation_seconds_bucket[5m])
  )
)
```

`ChatClient` P95 includes advisors and internal work during the call. Read it alongside model/vector query P95 to tell whether latency increases across the whole pipeline or in one specific component.

### Empty Retrieval Rate

If the application records counter `app.rag.retrieval.empty` and a `DistributionSummary` with base name `app.rag.retrieval.documents` on every retrieval:

```promql
sum(rate(app_rag_retrieval_empty_total[5m]))
/
sum(rate(app_rag_retrieval_documents_count[5m]))
```

Actual `DistributionSummary` series names may vary by naming convention/registry. Check `/actuator/prometheus` output before copying queries into a dashboard.

## 12. Designing a Dashboard for RAG and Tool Calling

An initial dashboard should include these panel groups:

| Group | Panels | Purpose |
| --- | --- | --- |
| Request | Request rate, error rate, P95/P99 | Understand end-to-end request experience |
| ChatClient | Count, average/P95 latency, active calls | Monitor full AI invocations |
| Model | Latency by provider/model, input/output tokens | Spot slow models or bloated prompts |
| Retrieval | Vector query latency, documents/query, empty retrieval rate | Spot retrieval or index issues |
| Tool calling | Tool latency, errors by tool, calls/request | Spot slow downstream services |
| Quality | Relevance pass rate, unsupported claims, abstention rate | Monitor answer quality |
| Runtime | JVM memory, GC, thread/connection pools | Separate app issues from AI provider issues |

When a dashboard shows rising P95, pick a time window and inspect matching sample traces. Dashboards answer "what is changing"; traces answer "which request and which step caused the change".

## 13. Sampling and Tracing Cost

Spring Boot samples 10% of requests by default. In local/dev, you can set `management.tracing.sampling.probability=1.0` to capture every trace. In production, choose a rate based on traffic volume, backend cost, and investigation needs.

With OpenTelemetry, the default sampler is `parent-based-trace-id-ratio`: child spans follow the parent's sampling decision; root requests without a parent are sampled at `management.tracing.sampling.probability`.

A few guidelines:

- Keep sampling consistent across a trace; avoid creating orphan child spans disconnected from their parent.
- Use higher sampling in staging or during time-bounded investigation windows.
- Monitor trace export failures and collector queue/backpressure.
- Use metrics to count total traffic; never rely on sampled traces to count total requests.
- Sample traces from high-latency or error cohorts when the backend supports tail/targeted sampling strategies.

Do not leave 100% sampling enabled long-term on high-traffic systems without measuring ingest and storage costs. AI traces contain far more spans than ordinary CRUD requests, especially with tool loops or multi-step RAG.

## 14. Cardinality and Sensitive Data

Micrometer distinguishes low-cardinality and high-cardinality key values:

| Type | Where It Goes | Example |
| --- | --- | --- |
| Low cardinality | Metrics and traces | `rag.strategy=vector`, `tool.name=getOrderStatus`, `outcome=success` |
| High cardinality | Traces | Request ID, tool-call ID, conversation ID |

Avoid creating metric tags from:

- User ID, email, order ID, or session ID.
- Raw prompt, completion, tool arguments, or tool results.
- URLs with paths/queries containing private data.
- Document IDs or retrieved text.

Unbounded values explode the number of time series, driving up memory and metrics backend costs. Sensitive data can also leak into span attributes, logs, and trace exports. High cardinality does not mean it is safe to put everything into traces.

Spring AI disables exporting prompts/completions, tool arguments/results, and vector search response content by default. Keep those settings `false` in production. When debugging is required, use synthetic or redacted data, restricted access, and a strict expiration window.

## 15. Context Propagation Across HTTP, Async, and Reactive

Traces are only useful when context propagates across execution boundaries.

### HTTP Client

To let Spring Boot propagate trace context over HTTP automatically, build `RestClient` or `WebClient` from the auto-configured builder:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class HttpClientConfiguration {
    @Bean
    RestClient orderRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("http://order-service")
                .build();
    }
}
```

If you instantiate clients manually and bypass the auto-configured builder, trace propagation may fail. Downstream services will then appear as disconnected root traces instead of child spans of the original request.

### Reactive and Async

In reactive pipelines, `ThreadLocal` is not automatically restored across every operator. You can enable:

```yaml
spring:
  reactor:
    context-propagation: auto
  task:
    execution:
      propagate-context: true
```

For custom `AsyncTaskExecutor` beans, register `ContextPropagatingTaskDecorator`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration
class AsyncObservabilityConfiguration {
    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

Add this configuration only when the application actually uses reactive operators or custom async executors. After enabling it, inspect traces to confirm worker-thread spans remain nested under the parent trace.

## 16. Verifying Telemetry Works

After starting the application and sending at least one RAG/tool-calling request:

1. Open `http://localhost:8080/actuator/health` to check application health.
2. Open `http://localhost:8080/actuator/metrics` to inspect available meter names.
3. Check `http://localhost:8080/actuator/metrics/gen_ai.client.operation` and `http://localhost:8080/actuator/metrics/db.vector.client.operation`.
4. Open `http://localhost:8080/actuator/prometheus` and look for `gen_ai_client_operation` and `db_vector_client_operation`.
5. Open your trace backend/collector and search for service `spring-ai-rag-demo`.
6. Send a retrieval request and verify the trace includes matching `ChatClient`, `Advisor`, `VectorStore`, and `ChatModel` spans.
7. Send a tool request and verify a `spring.ai.tool` span appears.

Meter names in `/actuator/metrics` follow Micrometer dot notation. Prometheus converts dots to underscores and appends suffixes such as `_seconds_count`, `_seconds_sum`, or `_total`.

### Per-Flow Checklist

| Check | RAG | Tool Calling |
| --- | --- | --- |
| Root HTTP trace exists | Yes | Yes |
| `ChatClient` observation | Yes | Yes |
| `ChatModel` operation | Yes | Yes |
| Advisor span | Retrieval advisor | `ToolCallingAdvisor` |
| `VectorStore` query span | Yes if using `VectorStore` | Only if the tool actually calls `VectorStore` |
| Tool observation | Only if RAG flow invokes tools | Yes when callbacks execute via Spring AI tool loop |
| Token usage | When reported by provider | When reported by provider |

If metrics appear but traces do not, check tracer dependencies, sampling, and the exporter endpoint. If traces exist but lack vector/tool spans, verify the request actually traversed those components and that the provider/instrumentation supports them.

## 17. Testing Instrumentation in CI

Do not only assert that an endpoint returns HTTP 200. A telemetry test should verify at least:

- After one request, `ChatClient`/`ChatModel` meter counts increment.
- When RAG runs, the vector query meter count increments.
- When a tool runs, a tool observation is recorded.
- Provider or tool errors produce error observations.
- Trace context propagates through auto-configured HTTP clients.
- No raw prompts, completions, arguments, or results appear in telemetry when content logging is disabled.

You can use `SimpleMeterRegistry` or an appropriate test registry to assert custom metrics. For tracing, use a test exporter/collector or an integration test with a local backend. Avoid asserting exact span counts if library upgrades may introduce internal spans; instead assert span names/attributes that form the contract your application depends on.

Note: Spring Boot does not auto-configure reporting tracing components in every `@SpringBootTest` context. When a test needs a real exporter, configure the test context/dependencies explicitly rather than assuming the production exporter starts automatically.

## 18. Reading Traces to Troubleshoot Incidents

| Symptom | Signal in Metrics | Trace Investigation |
| --- | --- | --- |
| Sudden RAG slowdown | `ChatClient` P95 rises | Compare vector query and `ChatModel` spans |
| Slow model | `gen_ai.client.operation` rises | Check provider/model, HTTP status, and retries |
| Slow retrieval | `db.vector.client.operation` rises | Check vector DB, filters, top-k, and network |
| Token spike | Input tokens per model rise | Check document count, prompt template, and history |
| Slow tool | `spring.ai.tool` duration rises | Open tool span and downstream HTTP spans |
| Tool failures | Error observations rise | Check exceptions, timeouts, rate limits, and retries |
| Broken trace | Metrics exist yet child spans are missing | Check context propagation, custom executors, and HTTP client builders |
| Empty retrieval | Custom empty retrieval counter rises | Check filters, tenant scope, index freshness, and similarity threshold |

A trace missing a child span does not automatically mean the operation did not run. Context may have been dropped across a thread switch, or sampling/exporters may have dropped the span. Cross-check metrics and logs before concluding.

## 19. Comprehensive Practice Exercise

You have an `/ask` endpoint running RAG. After deploying version `rag-v4`, the dashboard shows:

- `ChatClient` P95 latency rose from 1.4 seconds to 2.8 seconds.
- `ChatModel` P95 latency remained nearly unchanged.
- Vector query P95 rose from 80 ms to 900 ms.
- Input tokens increased slightly.
- Empty retrieval rate stayed flat.

**Requirements:**

1. Which component most likely caused the latency increase?
2. Which span would you open first in a trace?
3. List three factors to inspect in vector retrieval.
4. Why should you avoid immediately raising production sampling to 100% just to debug?
5. If you want to compare `rag-v3` and `rag-v4`, which tag should you add?
6. Why should user ID not be used as a metric tag?

### Suggested Answers

1. Vector retrieval is likely the primary cause because `ChatModel` latency stayed nearly flat while vector query P95 jumped sharply.
2. Open `db.vector.client.operation` with `db.operation.name=query`, then check the parent advisor span to see which pipeline issued the retrieval.
3. Check vector database load/index health, metadata filters and tenant scope, top-k/similarity threshold, network, or query plan.
4. 100% sampling sharply increases exported spans and ingest/storage costs; use an appropriate rate, raise temporarily in staging, or use a controlled investigation window.
5. Add a low-cardinality tag `rag.pipeline.version` with bounded values such as `rag-v3` and `rag-v4`.
6. User ID has very high cardinality, causing time-series explosion; if correlation is needed, store controlled IDs in traces/logs rather than metric labels.

## Key Takeaways

- **Spring AI instruments multiple components out of the box:** `ChatClient`, `Advisor`, `ChatModel`, `EmbeddingModel`, `VectorStore`, and tool calls.
- **Actuator/Micrometer exports metrics:** Prometheus scrapes `/actuator/prometheus`; the registry can be swapped per platform.
- **Micrometer Tracing/OpenTelemetry exports spans:** use the trace tree to locate slow steps inside a request.
- **`ChatClient` latency includes internal components:** never sum parent and child span durations.
- **Low cardinality is for metrics:** only use tags with bounded value sets.
- **High cardinality still needs governance:** never export prompts, PII, tool arguments, or results by default.
- **Sampling and context propagation determine trace completeness:** check them whenever traces break.
- **Custom observations add business perspective:** measure full pipelines, empty retrieval rates, and evaluation quality by version.

## References

- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring Boot 4.2 — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot 4.2 — Actuator Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Boot 4.2 — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
