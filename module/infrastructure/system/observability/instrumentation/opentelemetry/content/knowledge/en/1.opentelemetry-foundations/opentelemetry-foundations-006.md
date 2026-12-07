# Distinguishing Data Generation, Collection, Processing, Storage, and Visualization

When integrating OpenTelemetry into a Java/Spring Boot application, seeing a dashboard with charts or a trace in an observability UI is the result of multiple consecutive stages. The application must generate telemetry; the data must be transmitted to a collection point; components along the path may process the data; a storage system must ingest and retain the data; finally, the UI can query and present that data.

These five stages are related, not synonymous. An application can generate a span successfully yet fail to send it. The Collector can receive data yet drop it due to filters or memory limits. The backend can store data yet the dashboard may not query the right source or time range. Distinguishing each stage helps pinpoint faults accurately and design a telemetry pipeline that operates reliably.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, OpenTelemetry is used to integrate traces, metrics, and logs into Java/Spring Boot applications with unified context. This lesson focuses on the role of each stage, how they work together through the OpenTelemetry SDK and Collector, and how to verify data from creation until it appears in the UI.

## 1. The Big Picture of a Telemetry Pipeline

Telemetry is data describing the activity of an application and its infrastructure. Three common signals are:

- **Traces** describe the path of a request across components. A trace consists of multiple spans with parent-child relationships or links.
- **Metrics** are measurements aggregated over time, such as request count, error rate, processing duration, or memory usage.
- **Logs** record events and messages at a point in time. Logs can supplement details that traces or metrics do not capture.

A typical pipeline looks like this:

```mermaid
flowchart LR
    A["Java / Spring Boot Application"] --> B["Data Generation<br/>Instrumentation + API"]
    B --> C["SDK<br/>Sampler, Processor, Exporter"]
    C --> D["OpenTelemetry Collector<br/>Receiver"]
    D --> E["Processor<br/>Filter, Enrich, Batch"]
    E --> F["Exporter"]
    F --> G["Storage Backend"]
    G --> H["UI, Queries, Dashboards"]
```

This is a conceptual model. In real deployments, an application may send directly to a backend or through one or more Collectors. Some processing occurs inside the SDK, some occurs at the Collector, and the backend may further index or aggregate data. Not every system needs a separate component for every box in the diagram.

| Stage | Question to Answer | Typical Responsible Components | Output |
|---|---|---|---|
| Data Generation | Which application activity needs to be observed? | Instrumentation, OpenTelemetry API and SDK | Span, metric point, log record |
| Collection | Where is data sent and over which protocol? | SDK exporter, Collector receiver, agent, or gateway | Data received at an ingestion point |
| Processing | How does data need to be normalized, filtered, or throttled? | SDK processors and Collector processors | Data adjusted prior to export |
| Storage | Where is data retained, indexed, and queried? | Trace, metrics, and logs backends | Data queryable within the retention window |
| Visualization | How do operators view and correlate data? | UI, dashboards, queries, and alerts | Trace view, charts, log explorer |

You can picture the five stages with a dedicated check question for each stage: **was it generated, was it delivered to the receiver, did it pass processing, was it stored, and did the UI query it correctly?**

## 2. Data Generation: Turning Application Activity into Telemetry

Data generation is the stage where the application or runtime emits structured information about what is happening. This is the responsibility of instrumentation and the OpenTelemetry API/SDK. Merely installing the Collector or setting up a dashboard does not automatically give an application useful traces, metrics, or logs.

### 2.1 What Does Instrumentation Observe?

Instrumentation connects activity inside the program to OpenTelemetry signals. Three approaches are commonly combined:

1. **Automatic instrumentation** uses an agent or integrated library to observe popular frameworks and libraries. In Spring Boot, the Java agent can create spans for HTTP server/client, JDBC, and supported components without editing every call site in source code.
2. **Library instrumentation** is built directly into a framework or library. It produces telemetry when the application uses instrumented APIs.
3. **Manual instrumentation** uses the OpenTelemetry API to add business context that automatic instrumentation cannot know, such as fee calculation, credit limit checks, or payment confirmation steps.

Automatic instrumentation quickly builds the technical path. Manual instrumentation helps answer business questions. A span named `POST /orders` shows which endpoint was called; a span `checkout.authorize` shows which business stage is slow. Do not create spans for every line of code or every tiny method: spans should represent meaningful units of work that operators can understand.

### 2.2 Traces and Spans

A **trace** represents a related processing flow, usually starting from an external request. Each **span** represents a unit of work within the trace. A span can contain:

- Operation name and kind, such as server, client, producer, or consumer.
- Start and end timestamps, from which duration is determined.
- Trace ID and Span ID; child spans also have a relationship to a parent span.
- Attributes describing the target or outcome, such as `http.request.method`, `http.response.status_code`, `db.system.name`.
- Events recording an occurrence within the span's time window.
- Status indicating whether the operation had an error.
- Links to connect with spans belonging to another trace when the relationship does not fit a parent-child model.

For example, an order creation request can create a trace consisting of an HTTP receive span, a span calling the inventory service, a database query span, and a span calling the payment gateway. When context is propagated across services, spans can belong to the same trace even though they were created in multiple processes.

### 2.3 Metrics and Logs

Metrics answer quantitative questions: how many requests, what is the error rate, how are latency percentiles changing, how deep is the queue? Counters fit cumulative counts; histograms fit distributions of duration or size; gauges or observable gauges fit values that can go up and down such as open connection counts.

Logs record events with specific content, such as a payment rejection or a connection error. Logs can carry Trace ID and Span ID so operators can open the related trace. Simply logging with SLF4J or Logback does not guarantee logs have become OpenTelemetry log records or been sent to a backend. You need a bridge, appender, or integration configuration matching the logging framework and version in use.

The three signals complement one another:

| Signal | Observation Scope | Typical Questions |
|---|---|---|
| Trace | A single request or task flow | Where did the request go and which span was slow? |
| Metric | Aggregated behavior over time | How are traffic, latency, and error rate changing? |
| Log | Specific events and messages | What did the component record at that moment? |

### 2.4 Context, Resource, and Semantic Conventions

Useful signals require consistent context.

**Context propagation** passes trace identification across process boundaries. With W3C Trace Context, the `traceparent` header usually carries Trace ID, parent context Span ID, and trace flags. The receiving service extracts context to create a child span; when calling the next service, it injects the current context into the outgoing request. If one link fails to extract or inject context, the trace can split into disconnected fragments. Baggage can transmit small additional metadata across services, but should not contain passwords, tokens, personal data, or sensitive values.

**Resource** describes the entity emitting telemetry, such as the service, version, environment, and underlying infrastructure. Common attributes include `service.name`, `service.namespace`, `service.version`, and `deployment.environment.name`. `service.name` should be stable and reflect the actual application name, such as `orders-api`; do not use a learning module name or Collector name in place of the application name.

**Semantic conventions** standardize attribute names and meanings. When services share conventions for HTTP, database, messaging, and resources, backends can query data more consistently. Exact attribute names may change across semantic convention versions; use consistent library versions and conventions across the system.

### 2.5 Manual Instrumentation Example in Java

The following example creates a span for a payment confirmation step. Assume the OpenTelemetry SDK is configured or the Java agent has initialized global OpenTelemetry:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;

public void authorizePayment(String provider) {
    Span span = GlobalOpenTelemetry.getTracer("com.example.checkout")
        .spanBuilder("checkout.authorize")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("payment.provider", provider);
        paymentGateway.authorize();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "payment authorization failed");
        throw error;
    } finally {
        span.end();
    }
}
```

A span is only sent out if it is recorded and the SDK is configured to export data. Calling `startSpan()` does not mean the Collector has already received the span. When adding attributes, prefer information useful for diagnostics; avoid putting access tokens, sensitive request contents, or personally identifiable data into telemetry.

A metric can be recorded separately, for example counting completed checkouts:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

Meter meter = GlobalOpenTelemetry.getMeter("com.example.checkout");
LongCounter completed = meter.counterBuilder("checkout.completed")
    .setUnit("{checkout}")
    .build();

completed.add(1, Attributes.of(
    AttributeKey.stringKey("checkout.result"), "success"
));
```

This metric shows checkout counts by result attribute. If you add attributes with too many distinct values, such as user ID or order ID, the number of time series can grow sharply. This is the cardinality problem and can cost the backend significant memory, expense, and query time.

## 3. Data Collection: Moving Telemetry to an Ingestion Point

Once generated, telemetry must leave the application process or be pulled by another component. Collection describes receiving and transferring data to an ingestion point; it does not equate to long-term storage.

### 3.1 SDK Exporters and Collector Receivers

In an application with the OpenTelemetry SDK, an exporter sends signals out. With OTLP, exporters typically send traces, metrics, and logs to a Collector or OTLP-capable backend. The Collector receives data via a matching receiver, usually OTLP over gRPC or HTTP.

Two commonly used default OTLP ports are:

- `4317`: OTLP/gRPC.
- `4318`: OTLP/HTTP.

Client and receiver must agree on protocol, address, TLS, and authentication. For example, an exporter configured for HTTP/protobuf must point to the Collector's HTTP endpoint. Merely opening a network port without configuring the receiver or permitting connections via network policy still prevents data from reaching the receiver.

### 3.2 The Collector in Collection Architecture

The OpenTelemetry Collector is an application-independent intermediary component that can receive telemetry from multiple sources, process it, and export it to one or more destinations. A Collector is typically configured with three component types:

- **Receivers** ingest data over OTLP or other protocols/integrations.
- **Processors** process data before forwarding.
- **Exporters** send data to a backend or downstream system.

The Collector can run near applications as an agent, sidecar, or per-node daemon; it can also run centrally as a gateway. Agents receive data close to the source and reduce the need for applications to know backend addresses. Gateways are convenient for centralized policy management, routing, and exporting data to multiple destinations. Large systems can combine both models.

Not every application is required to go through a Collector. Applications can export directly to an OTLP-capable backend. The Collector is often helpful when centralizing configuration, enriching resources, filtering data, rate-limiting load, or changing export destinations without modifying individual applications.

### 3.3 Push and Scrape Collection Models

OTLP from the SDK is typically a push model: the application sends data to a receiver. Metrics can also be collected by scraping, where a system or receiver periodically reads the application's metrics endpoint. These two approaches have different operational models and network requirements. When designing, clearly establish who initiates connections, which endpoints are exposed, what the collection interval is, and how delayed data can be.

## 4. Data Processing: Normalizing, Filtering, and Controlling Load

Processing is the stage of modifying telemetry after generation or ingestion. Goals can include adding attributes, normalizing resource names, dropping unneeded data, reducing network load, or applying sampling policies. Processing can happen in the SDK and in the Collector.

### 4.1 Processing in the SDK

In tracing, samplers decide which spans are recorded and exported. Span processors receive spans when they start or end; the batch span processor groups spans into batches for more efficient export. For metrics, the SDK uses metric readers and aggregations to produce metric points periodically or according to the configured export mode. For logs, log record processors coordinate processing and exporting log records.

Processing in the SDK has the advantage of deciding early and reducing data leaving the process. On the flip side, the SDK only sees data within the application's scope, and head-sampling decisions at the start of a trace are made before knowing the final outcome of the request.

### 4.2 Processing in the Collector

Collector processors operate between receivers and exporters. A pipeline can use processors such as:

- **memory_limiter** controls how much data is held in memory and applies backpressure or drops data when limits are exceeded.
- **batch** groups multiple records before export to reduce send operations.
- **attributes** adds, updates, or deletes attributes.
- **resource** modifies attributes describing the resource.
- **filter** drops data based on conditions.
- **transform** alters structure or values according to rules.
- **tail_sampling** decides whether to keep or drop a trace based on information from the completed trace.

Processor names and configuration options depend on the Collector distribution and running version. Only enable a processor when that Collector build includes the component; core and contrib distributions do not necessarily bundle the same set of components.

Processor order matters. If filtering on an attribute, that attribute must exist before the filtering step. If adding a resource attribute to categorize data, ensure the enrichment step precedes routing or filtering steps that use that attribute.

### 4.3 Head Sampling and Tail Sampling

**Head sampling** makes decisions at the beginning of a trace, usually in the SDK when the root span starts. For instance, a system can keep a small percentage of normal traces to reduce cost. Early decisions limit data and resources right at the source, but do not know in advance whether the request will succeed or fail.

**Tail sampling** makes decisions after the Collector has received all spans of the trace or after a configured wait window. Policies can prioritize traces with errors, long durations, or important attributes. This keeps more diagnostically valuable traces, but requires memory, wait time, and consistent routing so spans of the same trace reach the right decision point.

When using tail sampling in distributed environments, design trace distribution so spans belonging to the same trace are processed by the same Collector group. If spans are split across multiple independent gateways, each gateway may only see part of a trace and make wrong sampling decisions. Head sampling and tail sampling can be combined, but if head sampling drops a trace at the source, the Collector cannot recover what was already dropped.

### 4.4 Protecting Data and Limiting Cardinality

Telemetry can contain sensitive information if instrumentation records raw URLs, queries, headers, statements, or business payloads. Define which fields are permitted for collection, and drop or mask sensitive data before exporting outside the trust boundary. Baggage must also be treated as data that can propagate across many services.

For metrics, do not use high-variability values as labels without a clear justification. User ID, session ID, request ID, and order ID generally fit controlled traces or logs better, not broad metric grouping dimensions. Limiting cardinality must be considered at instrumentation time and continuously controlled in the pipeline.

## 5. Data Storage: Retaining Telemetry for Querying

Storage is the responsibility of backends that ingest and retain data. The Collector can buffer temporarily during processing or retry on errors, but should not be treated as a long-term telemetry store. If the Collector process stops or data exceeds buffer capacity, data can be lost depending on configuration.

Storage systems are often specialized by signal:

- Trace backends store spans and span relationships, supporting trace lookup by time, service, duration, or indexed attributes.
- Metrics backends store time series and support querying, aggregation, rate calculation, or percentiles.
- Logs backends store log records, supporting search by time, content, and attributes.

An observability platform may provide all three storage types in one product; or you can compose multiple specialized backends. Common examples include Jaeger or Grafana Tempo for traces, Prometheus or Grafana Mimir for metrics, and Loki or Elasticsearch for logs. These are implementation choices, not mandatory OpenTelemetry components.

When designing storage, decide on:

- **Retention**: how long data is kept and whether there are deletion or archiving policies.
- **Indexing**: which attributes are indexed for fast querying.
- **Capacity and cost**: traffic volume, record size, sampling, and retention period directly affect cost.
- **Availability**: whether the backend needs replication, backups, and recovery capability.
- **Authorization**: who can view traces, metrics, and logs for which environments or services.

Sampling at the SDK or Collector alters which traces are stored. Retention at the backend determines how long stored data remains queryable. These two policies solve two different problems.

## 6. Visualization: Turning Stored Data into Actionable Information

Visualization is the stage where operators interact with data stored by the backend and exposed via queries. Dashboards, trace explorers, log explorers, and alerts belong to this layer. The UI does not generate telemetry itself; it can only present data returned by the query source.

Common correlation workflows:

- From an error rate or latency metric, open a representative trace to see which span had an issue.
- From a log with Trace ID and Span ID, open the related trace to understand the execution order.
- From a trace, jump to logs of the same trace or metrics in the same time window to compare against overall service health.
- Use exemplars or equivalent links, if supported by the metrics backend and UI, to connect a measurement point to a sample trace.

For effective correlation, signals must have consistent resources, sufficiently synchronized system clocks, and preserved context IDs across export. If logs do not carry trace context, the trace UI and log UI may still work separately, but navigating from one to the other becomes difficult.

Dashboards must clearly display units, time ranges, service filters, and environments. An empty chart may occur because the application did not create the metric, the exporter failed to send, the Collector did not receive, the backend did not store, the query selected the wrong metric name, or the dashboard is filtering the wrong service. Therefore, checking stage by stage is more effective than just editing the dashboard.

## 7. Example Telemetry Pipeline for a Spring Boot Application

Suppose you have an `orders-api` service running Spring Boot. The Java agent automatically instruments the HTTP server, HTTP client, and JDBC; the development team adds a span for the order confirmation step. The application exports OTLP to a Collector on the internal network.

### 7.1 Configuring the Application to Send OTLP

Example running the application with the OpenTelemetry Java agent:

```bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Illustrative environment variables:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging
```

The endpoint must point to an address the application can actually reach. The example above uses OTLP/HTTP and port 4318. If using OTLP/gRPC, configure the endpoint and protocol matching the gRPC receiver, typically on port 4317. In production environments, configure TLS, authentication, network policies, and proper access control; never expose an unauthenticated receiver to public networks.

The Java agent can automatically generate telemetry for supported libraries. To capture business data, the application still needs manual instrumentation at key points. Verify the agent version, which instrumentations are enabled, and which exporters are configured for each signal.

### 7.2 Minimal Collector Configuration to Verify the Pipeline

The following configuration receives OTLP for all three signals, limits memory, batches, and outputs to the debug exporter for inspection. The debug exporter is suitable for testing; in real deployments, replace it with the exporter for the target backend.

```yaml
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
    limit_mib: 400
    spike_limit_mib: 100
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
```

The Collector will only run this configuration if the distribution contains the declared components. When running in containers, map appropriate ports and place the application and Collector on a reachable network. In multi-replica environments, memory limits must be sized according to each Collector's actual resources.

When the application emits telemetry, you can trace the path:

1. The Java agent or manual instrumentation creates spans, metric points, and log records.
2. The SDK applies samplers and processors, then the exporter sends OTLP.
3. The Collector's OTLP receiver ingests the data.
4. Processors apply memory limiting and batching.
5. The debug exporter prints telemetry information to the Collector's logs.
6. Once data arrival at the Collector is confirmed, configure the backend exporter to send data to storage.
7. The UI queries the backend and displays traces, metrics, or logs.

The debug exporter only confirms that the Collector processed data up to the debug exporter step. It does not prove data was stored in a backend or appeared on a dashboard.

### 7.3 Following a Request Across Services

Suppose a client sends an order creation request to `orders-api`. HTTP server instrumentation creates a server span and extracts `traceparent` from the request. When `orders-api` calls `inventory-api`, HTTP client instrumentation creates a client span and injects the current context into the outgoing request. `inventory-api` extracts the context to create a server span in the same trace. When querying the database, JDBC instrumentation creates a corresponding span.

During this process, the application can increment the completed orders metric and write a log when order confirmation fails. If log records integrate trace context, the log carries the same Trace ID as the trace. The backend stores the signals, and the UI allows operators to open the trace to inspect the slow database span or service call, then cross-check with logs and metrics from the same timeframe.

If `inventory-api` does not receive the context, it may start a new trace. In that case, each service still has its own telemetry, but operators cannot see a single cross-service trace. This is a sign to check propagation, proxies/gateways, and instrumentation configuration at HTTP or messaging boundaries.

## 8. Diagnosing When Data Does Not Appear

Missing data on a dashboard is not enough to conclude instrumentation is broken. Check sequentially from the source to the UI:

| Symptom | Stage to Check | Questions and Verification Steps |
|---|---|---|
| No spans or metrics even inside the application | Data Generation | Is the agent loaded? Does instrumentation support the library in use? Are manual spans ended and metrics recorded? |
| Application reports export errors or timeouts | Collection | Are endpoint, port, protocol, DNS, TLS, authentication, and network policy correct? |
| Collector receives no data | Collection | Is the receiver enabled in the pipeline? Is the application sending the right signal to the right address? |
| Collector receives data but nothing moves forward | Processing | Is a filter or sampling processor dropping data? Are there exporter errors, memory limits, or full queues? |
| Collector exports successfully but backend finds no data | Storage | Is the exporter pointing to the right backend and tenant? Is the backend rejecting data or applying retention/indexing rules? |
| Backend has data but dashboard is blank | Visualization | Are datasource, time range, metric name, service filters, and query correct? |
| Trace splits between services | Data Generation and Collection | Is W3C Trace Context extracted and injected at every boundary? Is a proxy or messaging consumer dropping context? |
| Logs cannot open the related trace | Data Generation and Visualization | Do logs have Trace ID/Span ID? Are the backend and UI configured properly for linking? |

A practical workflow is to verify one simple signal at the source first, then check the Collector's receiver and exporter, and then query the backend directly before looking at the dashboard. This narrows down the fault scope and avoids mistaking a visualization issue for a collection issue.

## 9. Misconceptions to Avoid

- **Instrumentation is not the Collector.** Instrumentation generates telemetry inside the application; the Collector receives and forwards telemetry.
- **An exporter is not a backend.** An exporter is a component that sends data; a backend is where data is ingested, stored, and queried.
- **The Collector is not a storage repository by default.** The Collector can buffer temporarily, but a backend is needed to retain data long term.
- **Sampling is not retention.** Sampling decides which data is kept prior to or inside the pipeline; retention decides how long stored data persists.
- **Having logs does not mean having traces.** A logging framework can write messages without creating spans or carrying trace context.
- **Having telemetry does not mean having dashboards.** Backends, datasources, queries, and display filters must all be configured properly.
- **Having traces in one service does not guarantee cross-service traces.** Context propagation must work across every communication boundary.

When designing a system, clearly define where each signal is generated, the transport path to the Collector, processing steps, storage backends, and how operators query them. Separating responsibilities across the five stages helps control data quality, cost, and diagnostic capability of an OpenTelemetry setup.
