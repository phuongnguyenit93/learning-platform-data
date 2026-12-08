# Designing Metrics, Logs, Traces, and Correlation IDs

> **Chapter:** System Observability  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Building, deploying, and operating applications on Alibaba Cloud using ECS, ACK, VPC, databases, OSS, and integrated services. This lesson uses Java/Spring Boot and ACK as the primary example, while clearly identifying principles that apply to distributed systems in general.

## 1. The System Observability Problem

An application can report a **Running** status and return HTTP 200 on health checks while users still encounter errors when placing orders. In a real transaction flow, a request may traverse Alibaba Cloud ALB, Ingress, a Java service running on Container Service for Kubernetes (ACK), another microservice, Redis/Tair, RDS, and OSS. When the error rate increases, checking the logs of a single Pod is usually insufficient to determine which layer originated the fault.

You need **observability**: inferring the internal state of a system from the signals it emits. The four components of this lesson play complementary roles:

- **Metrics:** show trends and magnitude, such as HTTP 5xx rate, P95 latency, CPU throttling, and queue depth.
- **Logs:** record events and context, such as which order was rejected due to a timeout and which error code occurred.
- **Traces (distributed traces):** represent the path and timing of a transaction across multiple services/spans.
- **Correlation ID:** an identifier attached to a request or business workflow to link related records and investigation results, even when a full trace is unavailable.

The practical rule is **metrics detect**, **traces locate**, **logs explain**, while **correlation ID** connects related data. Each signal has limitations; no single signal can replace all the others.

Learning objectives after this lesson:

1. Select signals and indicators based on operational objectives/SLOs.
2. Produce stable metrics, structured logs, useful spans, and propagate trace context over HTTP.
3. Distinguish between trace ID, span ID, correlation ID, request ID, and business ID.
4. Connect a Spring Boot application with Alibaba Cloud's observability ecosystem: Managed Service for Prometheus, Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS), and CloudMonitor.
5. Investigate an end-to-end error using observability data and design actionable alerts.
6. Control cardinality, cost, sensitive data, and telemetry volume.

## 2. Reference Architecture on Alibaba Cloud

Suppose an e-commerce system has a **checkout-api** application written in Java/Spring Boot, running on ACK, calling **inventory-api** and RDS. ALB receives requests from users. The observability components can be arranged as follows:

~~~mermaid
flowchart TB
    U["Client"] --> ALB["Alibaba Cloud ALB"]
    ALB --> C["ACK: checkout-api (Spring Boot)"]
    C --> I["ACK: inventory-api"]
    C --> DB[("RDS / Redis")]
    C --> P["/actuator/prometheus"]
    P --> PM["Managed Service for Prometheus"]
    C --> STDOUT["Structured logs → stdout"]
    STDOUT --> COL["Log collector on ACK"]
    COL --> SLS["Simple Log Service (SLS)"]
    C --> OTLP["OpenTelemetry Protocol (OTLP)"]
    I --> OTLP
    OTLP --> OCOL["OpenTelemetry Collector / agent"]
    OCOL --> ARMS["ARMS: Distributed Tracing"]
    PM --> DASH["Dashboards / Alerts"]
    SLS --> DASH
    ARMS --> DASH
~~~

**Design points:**

- **Application metrics** can be exposed via a Prometheus endpoint and collected by an agent/scraper supported by Managed Service for Prometheus. CloudMonitor can supplement observability for ECS resources, the OS, and cloud services.
- **Application logs** are typically written to stdout/stderr inside containers. A log collector such as **LoongCollector/Logtail** collects and forwards them to **SLS** according to cluster configuration.
- **Distributed traces** are generated using Micrometer Tracing/OpenTelemetry; the application exports OTLP to a collector or an endpoint supported by ARMS. The collector helps standardize protocols, batching, sampling, and credential management.
- **Correlation ID** should appear in the response header, logs, and—when helpful—in span attributes. It travels across downstream services via an agreed header.
- Components should be placed within allowed regions/data boundaries, combined with RAM permissions, network access policies, stored data controls, and retention management.

Product names, configuration interfaces, and exporter support conditions may vary by region or ACK/Spring Boot version; actual deployments must check the current documentation of each service. The architecture above illustrates functionality and does not imply a single configuration for all environments.

## 3. From Business Goals to SLIs, SLOs, and Signals

Before adding a metric, you must answer: **what do users expect, and when does the system fail to meet that expectation?**

For checkout-api, for example:

- **SLI availability:** the proportion of eligible checkout requests processed successfully over a given period.
- **SLI latency:** the proportion of checkout requests with response time below a chosen threshold or latency percentile.
- **SLO:** for example, 99.9% of eligible checkout requests succeed over 30 days and 95% of requests complete within 500 ms. These are illustrative targets only; real values must align with business needs and system capacity.
- **Error budget:** the acceptable amount of failure within the same measurement window; for example, a 99.9% success SLO allows at most 0.1% of eligible requests to fail during the window.

You must agree on the **denominator**. Do not lump all 4xx responses into system errors: HTTP 400 due to invalid input is expected behavior, whereas HTTP 429 from system rate limiting can affect user experience. For order placement, an HTTP 200 accompanied by a failed business outcome is not necessarily an SLI success. Define classification rules clearly.

Two practical methodologies:

| Methodology | Used for | Suggested signals |
|---|---|---|
| **RED**: Rate, Errors, Duration | HTTP/gRPC, APIs, worker services | Requests/s, error rate, P95/P99 latency |
| **USE**: Utilization, Saturation, Errors | CPU, memory, network, disk, connection pools | CPU usage/throttling, queue depth, saturation, resource errors |

Add **business metrics** when meaningful: completed orders, failed payments, order processing duration, and backlog count. Business metrics should be tied to actual business events rather than inferred solely from HTTP 200.

## 4. Designing Metrics with the Right Types and Labels

### 4.1. Counter, Gauge, Histogram, and Timer

| Type | Meaning | Checkout example |
|---|---|---|
| **Counter** | Cumulative value that does not decrease between process resets | Number of successful/failed checkout operations |
| **Gauge** | Value that can increase or decrease at a point in time | Number of pending jobs, number of active connections |
| **Histogram** | Distribution of observations into buckets | Response duration for PromQL `histogram_quantile` |
| **Timer** (Micrometer) | Measures duration, count, and total time; can export histograms | checkout duration |

A minimal metric set for checkout-api:

| Conceptual metric | Unit | Controlled labels | Question answered |
|---|---|---|---|
| HTTP request count | requests | service, route template, method, status | On which route are traffic and error rates rising? |
| HTTP request duration | seconds | service, route template, method | Where is P95/P99 latency increasing? |
| Checkout outcome count | operations | operation, outcome | How many business operations are failing? |
| DB connection pool usage | connections | pool name | Is the pool close to exhausting connections? |
| JVM heap / GC pauses | bytes / seconds | service, instance | Is there heap or GC pressure? |
| CPU throttling | seconds or ratio | namespace, pod, container | Are CPU limits impacting performance? |
| Queue depth | items | queue name | Are workers keeping up with load? |

**Unit consistency:** latency should use seconds in Prometheus to work smoothly with percentile functions; dashboards can display milliseconds. Use meaningful names and keep them stable across versions.

### 4.2. Cardinality and the Risk of Time-Series Explosion

**Cardinality** is the number of distinct label combinations of a metric. For example:

~~~text
service        = 4 values
route          = 12 values
method         = 4 values
status         = 10 values
environment    = 3 values
--------------------------------
Theoretical maximum = 4 × 12 × 4 × 10 × 3 = 5,760 series
~~~

Adding a **userId** label with 100,000 values can cause the series count to explode, creating memory pressure and storage costs. **Do not use** orderId, traceId, correlationId, sessionId, dynamic paths, or email as labels on regular metrics.

Instead of **/orders/ab123/detail**, HTTP metrics should attach the route template **/orders/{orderId}/detail**. For business outcomes, use a finite value set such as **success**, **validation_error**, **dependency_timeout** instead of free-form error messages.

**A high-cardinality Trace ID** is well suited for logs/spans; for that exact reason, it is almost never suitable as a metric label.

### 4.3. Metrics in Spring Boot with Micrometer

In Spring Boot 3.x, Actuator provides automatic metrics for the JVM, HTTP server, and various clients/integrations depending on dependencies and configuration. Add Maven dependencies (assuming the Spring Boot BOM manages versions):

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
</dependencies>
~~~

Configuration in `application.yml`:

~~~yaml
spring:
  application:
    name: checkout-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms,300ms,500ms,1s,3s
~~~

Once the Prometheus actuator is active, the default path is usually **/actuator/prometheus** on the corresponding management port/context path. Use:

~~~bash
curl -s http://localhost:8080/actuator/prometheus
~~~

Test only in authorized environments. Metrics endpoints can expose topology, routes, and internal details, so access must be restricted (internal Service, NetworkPolicy, authentication if used). If you configure a separate management port, remember to adjust the scrape configuration.

**Version note:** Spring Boot property names and registry versions may change; examples follow common Spring Boot 3.x configuration conventions. Always verify against the Spring Boot version actually running.

### 4.4. Recording Business Metrics in Java

Example of a wrapper that records checkout counts and execution duration. Use an **outcome** label with a fixed set of values; do not use exception messages as labels:

~~~java
package com.example.checkout;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutTelemetry {

    private final MeterRegistry registry;

    public CheckoutTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCheckout(Runnable operation) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            operation.run();
        } catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        } finally {
            sample.stop(Timer.builder("checkout.operation.duration")
                    .description("Checkout execution duration")
                    .tag("operation", "place_order")
                    .tag("outcome", outcome)
                    .register(registry));

            Counter.builder("checkout.operation.count")
                    .tag("operation", "place_order")
                    .tag("outcome", outcome)
                    .register(registry)
                    .increment();
        }
    }
}
~~~

The **recordCheckout** method takes a **Runnable** representing the real operation passed in by the application. In production, outcomes should be defined more precisely by business semantics: **success**, **business_rejection**, **dependency_error**, **internal_error**. Do not treat every exception as the same error type when they carry different meanings.

Micrometer's Timer generates measurement series appropriate for the registry. Metric names exposed in Prometheus may be normalized (dots to underscores, unit suffixes); inspect the actual output before writing queries.

### 4.5. Reference PromQL Queries

When exporting **http.server.requests** from Micrometer with histograms enabled, typical PromQL queries are:

~~~promql
# 5-minute average HTTP request rate
sum(rate(http_server_requests_seconds_count{application="checkout-api"}[5m]))
~~~

~~~promql
# HTTP 5xx ratio over 5 minutes (0..1)
sum(rate(http_server_requests_seconds_count{
  application="checkout-api",status=~"5.."}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    application="checkout-api"}[5m])),
  0.000001
)
~~~

~~~promql
# 5-minute P95 latency in seconds
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      application="checkout-api"}[5m])
  )
)
~~~

The **application** and **status** labels and series names above are **examples**. The `application` label does not exist automatically in every configuration; it may be attached by the scraper/agent or configured via common tags. Inspect the exact output at `/actuator/prometheus` before applying. If only a summary is present without appropriate histogram buckets, `histogram_quantile` will not work as shown.

The error ratio query uses **clamp_min** to avoid division by zero when there is no traffic; dashboards should still clearly display a **no traffic/no data** state rather than treating 0 requests as 100% success.

## 5. Designing Structured, Investigable Logs

### 5.1. From Text Lines to Events

A weak log line:

~~~text
ERROR Failed to call inventory
~~~

A good log record provides timestamp, environment, service, meaningful error details, and tracing links:

~~~json
{
  "timestamp": "2026-11-29T06:10:43.219Z",
  "level": "ERROR",
  "service": "checkout-api",
  "environment": "production",
  "event": "inventory_reservation_failed",
  "message": "Inventory call timed out",
  "errorCode": "INVENTORY_TIMEOUT",
  "durationMs": 803,
  "route": "/api/orders/{orderId}/checkout",
  "traceId": "d3c8347b1c0842fe9ba6ff3eec7ce619",
  "spanId": "81f4d2b80c429dbc",
  "correlationId": "e2d809bf-4254-446b-9f83-b964c31cf1f8"
}
~~~

The data above is purely **illustrative**, not a real log. JSON formatting allows SLS to index/query by field and aggregate easily. Every event should standardize **event name**, **severity**, **UTC timestamp**, **service**, **environment**, **version**, **errorCode**, along with trace/correlation IDs when available.

Distinguish levels clearly:

- **DEBUG:** troubleshooting details, typically enabled temporarily.
- **INFO:** significant business/operational milestones; do not emit an INFO log for every loop iteration.
- **WARN:** abnormal but recoverable situations.
- **ERROR:** failed operations requiring investigation or handled via fallback.

Avoid logging the same exception repeatedly at every layer. For instance, logging ERROR in the repository layer and then logging the same stack trace again in the service and controller layers increases cost and alert noise; log at the appropriate error-handling boundary.

### 5.2. Log Fields to Include and Exclude

| Should include | Should not log directly |
|---|---|
| traceId, spanId, correlationId | API Keys, RAM AccessKey Secrets, JWT tokens, passwords |
| service, version, environment | Entire Authorization/Cookie headers |
| operation, errorCode, durationMs | Payment/card details, unnecessary PII content |
| HTTP route template, status | URLs containing query tokens, emails in raw paths |
| dependency name, timeout type | Full request/response bodies by default |
| deployment/pod metadata with proper access control | Customer data not authorized for storage |

Use masking, field allowlists, and data-type-specific retention. Logs must not become an unintended copy of RDS/OSS business data.

### 5.3. Spring Boot Logging and MDC

**MDC (Mapped Diagnostic Context)** lets you attach context to log lines on the thread currently handling execution. When an application integrates Micrometer Tracing, `traceId`/`spanId` can be populated into MDC via the bridge and log configuration.

Basic configuration with SLF4J/Logback (Spring Boot 3.x pattern):

~~~yaml
spring:
  application:
    name: checkout-api

logging:
  pattern:
    level: "%5p [traceId=%X{traceId:-},spanId=%X{spanId:-},correlationId=%X{correlationId:-}]"
~~~

**The format above adds a prefix to text logs**; it does not automatically convert all logs into JSON. If you choose structured JSON logging, use an encoder/formatter compatible with Spring Boot and the project's SLS pipeline, and include MDC fields in the JSON output. Do not rely on regex parsing of text logs long-term when structured fields can be emitted directly from the start.

### 5.4. Collecting Logs on ACK and ECS

On ACK, the common pattern is for applications to write to stdout/stderr while a collector running on the node/cluster reads container logs and forwards them to an **SLS Logstore**. Avoid writing directly to files inside containers without rotation/volume/collector mechanisms, because Pods can be deleted and files lost with them.

On ECS, you can use an agent to collect log files or journal entries depending on OS configuration. In both cases, verify:

1. Timestamp and timezone (prefer UTC in ISO-8601 format).
2. Accurate metadata: cluster, namespace, pod, node, service, environment, version.
3. Latency from when a log is emitted until it becomes searchable in SLS.
4. Logstore read permissions and query access across teams/tenants.
5. Rotation, retention, and index/query cost policies.

If logs are not collected while the collector is failing, understand buffering behavior, potential data loss, and alerts designed for the telemetry pipeline itself.

## 6. Distributed Tracing: Traces, Spans, and Propagation

### 6.1. Distinguishing Traces and Spans

A **trace** is a collection of spans belonging to the same distributed execution flow. Each **span** describes an operation with start/end timestamps, a name, attributes, status, and parent/child relationships. A trace ID is typically a 128-bit hex string; a span ID is typically a 64-bit hex string following the W3C/OpenTelemetry standard. Tracing does not guarantee every operation is recorded, because sampling or telemetry loss can occur.

Example for a checkout transaction:

~~~mermaid
flowchart TD
    T["Trace: POST /checkout"] --> S1["Span A: ALB → checkout-api"]
    S1 --> S2["Span B: checkout.validate"]
    S1 --> S3["Span C: HTTP POST inventory-api/reserve"]
    S3 --> S4["Span D: inventory.reserve"]
    S4 --> S5["Span E: DB query"]
    S1 --> S6["Span F: save order to RDS"]
~~~

When the total request takes 1.2 seconds, the trace pinpoints exactly which branch was abnormally long; logs associated with that span explain failures such as **connection timeout** or **pool exhausted**.

A good span has:

- **Stable operation name:** e.g., **POST /api/orders/{id}/checkout**, **inventory.reserve**, **db.query**.
- **Duration:** measured automatically across the operation lifecycle.
- **Status:** normal or error; do not mark every business rejection as an exception if it is expected behavior.
- **Controlled attributes:** `http.request.method`, `http.response.status_code`, `server.address`, `db.system`, `dependency`.
- **Events when needed:** retries or cache misses. Avoid attaching raw payloads or customer IDs.

Do not turn every iteration of a small loop into a new span if it creates overhead. A span should provide information that helps explain performance or errors.

### 6.2. W3C Trace Context

The standard header for linking traces across HTTP is **traceparent**, structured as:

~~~text
traceparent: 00-d3c8347b1c0842fe9ba6ff3eec7ce619-81f4d2b80c429dbc-01
~~~

Its parts are **version – trace ID – parent span ID – trace flags**. The **tracestate** header can carry additional vendor/application-specific data per the standard. **Baggage** is a separate mechanism for propagating key/value context, but data and size must be restricted to avoid information leaks or excessive bandwidth usage.

Spring Boot using Micrometer Tracing/OpenTelemetry can create/accept trace context and propagate it through framework-instrumented HTTP clients. **Do not generate a random UUID trace ID yourself and put it into MDC to pretend you have distributed tracing**; you need genuine context propagation and an exporter.

**Checklist:** if service A and service B have different `traceId` values for the same request, A may have created an uninstrumented manual HTTP client, a worker queue may not be propagating metadata, or a reverse proxy may be stripping headers. Evaluate across HTTP/gRPC/messaging protocols.

### 6.3. Integrating Micrometer Tracing with OTLP

Sample dependencies for Spring Boot 3.x using the OpenTelemetry bridge:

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
  </dependency>
</dependencies>
~~~

Example application configuration exporting OTLP/HTTP traces to an internal ACK collector:

~~~yaml
spring:
  application:
    name: checkout-api

management:
  tracing:
    sampling:
      probability: 0.20
  otlp:
    tracing:
      endpoint: "http://otel-collector.monitoring.svc.cluster.local:4318/v1/traces"
~~~

**0.20** means sampling roughly 20% of requests according to the corresponding sampling policy; it does not guarantee receiving exactly 20% in every short interval. In a lab, you can temporarily set 1.0 to verify; in production, determine volume/cost and rare-error visibility.

This example only describes an **internal collector receiving OTLP/HTTP**. To export from the collector to Alibaba Cloud ARMS, configure the exporter with the exact ARMS endpoint, authentication, and region according to the integration documentation; do not guess endpoints or credentials. For TLS, production environments should use HTTPS or internal transport protection along with proper secret handling.

Using **RestClient.Builder**, **WebClient.Builder**, or Spring Boot-managed templates makes instrumentation and propagation smoother. If you construct new HTTP clients manually in business layers, verify that `traceparent` is actually included on outbound requests.

### 6.4. Creating Business Spans

Auto-instrumentation sees HTTP requests and some clients, but does not understand domain steps such as **reserving inventory**. You can use Micrometer Observation:

~~~java
package com.example.checkout;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class InventoryReservation {

    private final ObservationRegistry observations;
    private final InventoryGateway inventoryGateway;

    public InventoryReservation(
            ObservationRegistry observations,
            InventoryGateway inventoryGateway) {
        this.observations = observations;
        this.inventoryGateway = inventoryGateway;
    }

    public void reserve(String sku, int quantity) {
        Observation.createNotStarted("inventory.reserve", observations)
                .lowCardinalityKeyValue("operation", "reserve")
                .observe(() -> inventoryGateway.reserve(sku, quantity));
    }
}
~~~

**InventoryGateway** is a business interface defined by the project, not a built-in Spring Boot class. The code uses Observation to create an observation context; when the tracing bridge is active, the observation can produce a span. Do not attach **sku** as a low-cardinality key by default if SKUs are numerous; if you need to investigate a specific code, use safe business/log data or attributes with dedicated policies.

### 6.5. Thread Pools and Asynchronous Tasks

MDC and trace context are typically bound to the current execution thread. When invoking **@Async**, `CompletableFuture`, custom thread pools, or publishing messages to a queue, context can be lost without a propagation mechanism.

- For **HTTP**, use instrumented clients and verify the `traceparent` header.
- For **Executors**, use context propagation mechanisms supported by Micrometer/Spring (e.g., task decoration/context snapshots) matching your version.
- For **queues**, pass trace context via message metadata and extract it in the consumer.
- For **scheduled jobs** without an incoming request, start a new trace/root span and optionally use `jobRunId` to link the work chain.

Avoid copying the entire MDC from one request onto a reused thread without clearing it: doing so can leak user A's correlation ID into user B's logs.

## 7. Correlation ID: Linking Logs, Traces, and External Systems

### 7.1. Do Not Confuse ID Types

| ID | Typical generator | Scope / purpose |
|---|---|---|
| **traceId** | Tracing instrumentation | One distributed trace in the OpenTelemetry model |
| **spanId** | Tracing instrumentation | One specific span within a trace |
| **correlationId** | Edge gateway or application backend | Groups related logs/events according to system policy |
| **requestId** | ALB, gateway, framework, or service | One request at a specific boundary; may change downstream |
| **orderId / jobId** | Business system | Identifies a domain object/job, often outliving a request |

A correlation ID may equal the request ID in a simple system, but the two concepts are not identical by default. An asynchronous business workflow can span **multiple trace IDs**, where a business ID/job ID or correlation ID links the entire lifecycle. Conversely, in a simple synchronous request, the trace ID is often sufficient for most technical investigations.

**Recommended conventions for the lesson example:**

- Application header: **X-Correlation-ID**.
- Inter-service trace context: **traceparent** (W3C).
- When logging: **traceId**, **spanId**, and **correlationId** are separate fields.
- When returning an HTTP response: return **X-Correlation-ID** so support teams can ask users for the ID.
- When emitting asynchronous events: store `businessJobId` and filtered trace/correlation metadata as needed.

### 7.2. Correlation ID Lifecycle

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as ALB / Edge
    participant C as checkout-api
    participant I as inventory-api
    participant L as Logs / SLS
    U->>A: POST /checkout
    Note over A: Normalize / generate correlation ID
    A->>C: X-Correlation-ID + traceparent
    C->>I: X-Correlation-ID + traceparent
    I->>L: Log correlationId + traceId + spanId
    I-->>C: Result
    C->>L: Log error/success + correlationId
    C-->>U: HTTP status + X-Correlation-ID
~~~

**Trust boundary:** for public APIs, do not blindly trust an `X-Correlation-ID` sent by a client. The edge gateway can regenerate or validate it, enforce format/length limits, and strip invalid headers before forwarding. Only trust IDs from authenticated upstreams within a controlled network.

### 7.3. Java Filter to Set Correlation ID

Example using Spring Boot 3.x (Jakarta Servlet). The filter accepts a header passed through a trusted edge layer, or generates a new UUID if missing/invalid:

~~~java
package com.example.checkout;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class CorrelationIdFilter extends OncePerRequestFilter {

    private static final String HEADER = "X-Correlation-ID";
    private static final String MDC_KEY = "correlationId";
    private static final Pattern SAFE_ID =
            Pattern.compile("^[A-Za-z0-9._:-]{8,64}$");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String incoming = request.getHeader(HEADER);
        String correlationId =
                incoming != null && SAFE_ID.matcher(incoming).matches()
                        ? incoming
                        : UUID.randomUUID().toString();

        response.setHeader(HEADER, correlationId);

        try (MDC.MDCCloseable ignored =
                     MDC.putCloseable(MDC_KEY, correlationId)) {
            chain.doFilter(request, response);
        }
    }
}
~~~

Notes on this example:

1. A filter cannot tell whether a header came from a **public client** or a **trusted edge** using regex alone. At the ingress, configure header generation/overwriting explicitly; if the backend receives Internet traffic directly, **always generate a new ID** rather than trusting client-supplied headers.
2. **MDC.putCloseable** ensures the value set by the filter is removed from the thread when processing completes. For async dispatch and thread pools, separate propagation is still required.
3. The code only generates and returns a **correlation ID**, not a trace span. Trace IDs are managed by tracing instrumentation.
4. For requests going through messaging systems, propagate the ID via message headers/properties according to convention.
5. If the system supports multiple client types or proxies, protect against header injection by allowing only bounded characters and lengths.

A Java downstream service can forward `X-Correlation-ID` in outgoing HTTP headers. Avoid blind propagation by copying all inbound HTTP headers, as that can leak cookies, `Authorization`, or inappropriate data.

### 7.4. Searching Events in SLS

With an SLS Logstore indexing the `correlationId` field, the typical investigation workflow is:

1. The user provides the `X-Correlation-ID` from the error response.
2. Search for the exact `correlationId` in the appropriate time range, region, and Logstore.
3. Extract the associated `traceId`/`spanId` from the record, then open the corresponding trace in ARMS.
4. Inspect records for `inventory-api`, `checkout-api`, and database status at the same timestamp.
5. Cross-check metrics to assess whether this is an isolated error or a widespread incident.

Illustrative query example (exact filter/index syntax depends on SLS configuration):

~~~text
correlationId: "e2d809bf-4254-446b-9f83-b964c31cf1f8"
~~~

Appearance time in SLS may lag behind log emission time. Do not assume missing records mean the application is not running when the collector is delayed or logs have been filtered.

## 8. Tracing from Alert to Root Cause

Suppose an alert reports **checkout-api 5xx rate > 2% for 10 minutes**. This is an illustrative threshold, not a universal standard.

**Step 1 — Check metrics:** verify request rate, error ratio, P95/P99 latency, and ACK/RDS load. If 5xx rises alongside P99, suspect a dependency bottleneck rather than validation errors.

**Step 2 — Isolate the route:** compare **/api/orders/{orderId}/checkout** with other routes. Check which image/pod version appeared after the most recent deployment.

**Step 3 — Select slow/error traces:** in ARMS or your tracing system, find sampled traces for the checkout route. Compare the duration of the inventory HTTP span against DB spans and internal logic.

**Step 4 — Open logs with the same traceId/correlationId:** in SLS, find records with errorCode **INVENTORY_TIMEOUT**; check dependency name, retry count, and timeout configuration. There is no need to print the entire order payload.

**Step 5 — Check the backend:** on `inventory-api`, inspect thread pools, DB connection pools, CPU throttling, 429/5xx counts, RDS/Tair services, and topology changes.

**Step 6 — Evidence-backed conclusion:** for example, only conclude "RDS pool exhausted" when pool saturation metrics, timeout errors, and DB trace spans agree. If only a single trace is slow, do not generalize that the entire system is slow.

**Step 7 — Remediate and verify:** deploy the fix, re-measure error ratio and P95/P99, confirm the alert clears, and verify no regression over an agreed monitoring period.

Table linking signals in the same scenario:

| Question | Metrics | Traces | Logs / correlation |
|---|---|---|---|
| Is the error happening frequently? | Error rate, requests/s | A representative set of error traces | Count error events by `errorCode` |
| Where is it slow? | P95/P99 by route/service | Duration of each span | Logs at timeout timestamps |
| Which deployment is affected? | Series by deployment/version | Span `resource`/`service.version` | Pod/image version in logs |
| Who needs support? | Do not put `userId` in labels | Traces accessible per permissions | Correlation ID from user response |
| Is the error recurring? | Post-fix trends | Compare before/after traces | Search the same `errorCode` over time |

**Sampling caveat:** if only 10% of traces are sampled, a specific failing request might have no trace. You still need structured logs and correlation IDs sufficient for investigation. To improve retention of error traces, evaluate tail-based sampling at the collector, cost, and temporary buffering requirements; do not assume default sampling covers every incident.

## 9. Designing Actionable Dashboards and Alerts

### 9.1. Audience-Driven Dashboards

A good dashboard serves specific questions:

| Dashboard | Focus |
|---|---|
| **SLO / Product** | Availability SLI, latency SLI, error budget, user impact |
| **Service RED** | Requests/s, error rate, P50/P95/P99, top routes/errors |
| **Infrastructure USE** | CPU, memory, network, pod restarts, throttling, node pressure |
| **Dependencies** | RDS connection/pool saturation, Redis latency, OSS errors, downstream HTTP |
| **Telemetry health** | Scrape failures, collector queue, exporter errors, log ingestion delay |

Include filters for service, environment, region, cluster, and version; avoid dashboards tied to highly volatile pod names. Drill down by Pod or trace ID in logs/tracing only when needed.

### 9.2. Symptom- and Impact-Based Alerts

A CPU threshold above 80% may simply reflect normal resource utilization. Important alerts should tie to **user impact or risk of violating an SLO**.

Examples:

- **Page:** checkout failure rate over 5–10 minutes exceeds a meaningful threshold with sufficient request volume, or error-budget burn rate is too high.
- **Ticket:** P95 latency rises steadily while traffic is stable, without severe violation yet.
- **Infrastructure warning:** high CPU throttling combined with degrading P95, or sustained DB pool saturation trend.
- **Telemetry warning:** loss of scrape/collector for a sustained duration; avoid assuming "no errors" when the data source goes silent.

An alert must include at least: impact description, service/region, dashboard, log/trace links where available, runbook, owner, and resolution condition. Use **grouping**, **deduplication**, wait duration (**for**), and inhibition to prevent alert storms when a dependency outage triggers alerts across many services.

### 9.3. Example PrometheusRule Alert on ACK

This is illustrative YAML assuming the cluster has **Prometheus Operator/PrometheusRule CRD** installed and the Managed Service for Prometheus pipeline can read the corresponding rules. Not every ACK setup includes this CRD out of the box:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-api-slo
  namespace: monitoring
spec:
  groups:
    - name: checkout-api
      rules:
        - alert: CheckoutHighErrorRate
          expr: |
            (
              sum(rate(http_server_requests_seconds_count{
                application="checkout-api",status=~"5.."}[10m]))
              /
              clamp_min(
                sum(rate(http_server_requests_seconds_count{
                  application="checkout-api"}[10m])),
                0.000001
              )
            ) > 0.02
            and
            sum(rate(http_server_requests_seconds_count{
              application="checkout-api"}[10m])) > 1
          for: 5m
          labels:
            severity: warning
            service: checkout-api
          annotations:
            summary: "Checkout 5xx exceeds 2%"
            description: "Check error rate, P95, and traces for checkout-api."
~~~

**All thresholds, labels, and metric names are examples.** The expression assumes `application` and `status` labels exist on the same HTTP series; verify against real metrics. The `request rate > 1 requests/s` condition reduces false positives during very low traffic, though it can miss severe incidents on low-traffic services. Consider multi-window and error-budget burn-rate alerts instead of a single static threshold at scale.

## 10. Controlling Telemetry Cost and Reliability

Observability also consumes resources. On Alibaba Cloud, cost depends on ingested data volume, retention period, indexing level, queries, metric cardinality, span counts, and active service plans.

### 10.1. Volume Estimation

**Illustrative** example, not a price quote:

~~~text
Application emits 400 logs/s, averaging 500 bytes/log:
400 × 500 = 200,000 bytes/s (approx. 0.2 MB/s)
One day ≈ 17.28 GB raw logs, before compression, indexing, and replication.

Metric: 1,000 new series × 2 bytes/sample is inaccurate for budgeting
because of overhead, metadata, indexes, and retention policies.
Use measured sizes and actual pricing of the storage system.
~~~

Adding 10,000 `userId` values to a metric label can multiply metric volume exponentially. Keeping 100% of traces for every request can cause span volume to surge during peak hours. Budget by **samples/s**, **series count**, **spans/s**, **logs GB/day**, and retention.

### 10.2. Trace Sampling and Log Noise Reduction

- **Head sampling:** decides whether to sample near the start of a trace; easy to implement with lower cost, but can miss rare failing requests.
- **Tail sampling:** decides after seeing most/all of a trace; can prioritize errors and slow requests, but requires collectors to buffer data temporarily with higher resource usage.
- **Log sampling:** consider sampling only high-frequency DEBUG/INFO logs; important ERRORs should have dedicated policies. Never drop events required for audit/security just to cut cost.
- **Metric aggregation:** use histograms and counters to capture distributions/trends instead of logging a line for every sample.

Sampling determines **data completeness**. During investigations, know which traces/logs might have been filtered; do not interpret sampled data as total request counts without probability adjustments.

### 10.3. Protecting the Observability Pipeline

Telemetry pipelines can experience congestion or disconnects. Applications must not stall business requests just because the observability backend is slow.

Good architectural practices:

- Emit metrics and spans via non-blocking paths whenever possible.
- Apply batching and bounded queues/memory at the collector; expose metrics for dropped spans/logs.
- When the collector is unavailable, use bounded retry/buffering strategies that never block indefinitely.
- Maintain dashboards for ingestion lag, exporter failures, scrape errors, and storage quotas.
- Configure separate retention and read/write permissions for logs, metrics, and traces; avoid a single overly permissive API Key.

When mandatory audit trails cannot be lost, design a **durable audit trail** separate from regular logs. Do not treat stdout/SLS logs without transactional guarantees as the sole source of legal business evidence.

## 11. Information Security and Data Governance

Telemetry can contain sensitive information. The more queryable the data, the more rigorously it must be protected:

1. **Secrets:** never log tokens, passwords, API Keys, full connection strings, or `Authorization` headers.
2. **PII:** mask/redact emails, phone numbers, addresses, and user identifiers; define purpose and retention limits.
3. **Business IDs:** use `orderId`/`jobId` in logs/traces only when necessary with proper access control; strictly avoid putting them into high-cardinality metric labels.
4. **Trace attributes:** do not store raw SQL with sensitive parameters, request bodies, or uncontrolled object serializations.
5. **Access:** enforce RAM, namespace/project/Logstore permissions, separate prod/dev, and audit observability data access.
6. **Storage location:** consider data residency requirements when selecting regions for ARMS, SLS, Prometheus, and corresponding backends.
7. **Retention:** define separate retention for logs, traces, and metrics according to investigation needs, cost, and compliance.
8. **Headers:** propagate correlation/trace context only after defining trust boundaries, character allowlists, and size limits.

For requests leaving to the Internet or partners, explicitly decide whether to propagate `traceparent`/`baggage`/correlation ID; do not leak baggage contents to external services by default.

## 12. Short Runbook for Common Scenarios

| Symptom | Priority checks | Evidence-based remediation |
|---|---|---|
| P95 rises while CPU is low | Trace spans, DB/queries, network, connection pool | Identify waiting dependency or queue; tune timeouts/pool/queries based on measurements |
| HTTP 5xx rises after deploy | Metrics by version, error traces, `errorCode` logs | Compare old/new revisions, consider rollback if impact is high |
| SLS missing logs from a Pod | stdout, collector status, permissions, pipeline lag | Restore collection, quantify missing data window |
| Trace breaks between two services | `traceparent`, HTTP client instrumentation, proxy config | Fix propagation and verify an end-to-end trace |
| Logs have `correlationId` but no trace exists | Sampling, exporter errors, retention, trace ID | Investigate using logs, review sampling policy |
| Metric series count spikes | New labels, pod churn, dynamic URIs, user/order IDs | Remove high-cardinality labels, bound dimensions |
| Constant CPU alerts with no errors | Expected traffic, auto-scaling, P95, saturation | Adjust alert priority/conditions |
| Logs contain sensitive data | MDC, access logs, request logging, serialization | Stop emission, restrict access, remediate stored data per procedure |
| Pod restarts without application ERROR | `OOMKilled`, node events, kubelet, memory limits | Inspect events and infrastructure metrics outside the app |
| Collector running but no spans in ARMS | Exporter endpoint/credential/region, sampler, queue | Check telemetry health and connection configuration |

**Principle:** never infer a root cause from a single signal. For example, Pod restarts and high CPU do not prove CPU caused the issue; Kubernetes events may reveal `OOMKilled` or liveness probe failures.

## 13. Hands-On Lab: Observing checkout-api on ACK

The goal is to build a reproducible end-to-end flow traceable from alert to request. The lab requires Spring Boot 3.x/Java 17, a mock backend service, and an ACK environment with permissions for the corresponding observability services. You can complete the application steps locally first, then integrate SLS/ARMS/Managed Service for Prometheus according to environment permissions.

### Step 1 — Draft the Telemetry Design

List three critical APIs, recording SLIs and illustrative SLO thresholds. Standardize service names: **checkout-api**, **inventory-api**, environment, and region. Choose common log fields: **timestamp, level, event, service, traceId, spanId, correlationId, errorCode**.

### Step 2 — Enable Metrics

Add Actuator + Prometheus registry. Expose **/actuator/prometheus** to internal networks only. Call the API and verify request counts, latency series, and JVM metrics. Add `CheckoutTelemetry` to record business outcomes. Verify that neither `userId` nor `orderId` appears in metric labels.

### Step 3 — Enable Tracing

Add the Micrometer Tracing bridge, OTLP exporter, and environment-appropriate collector endpoint. Use an instrumented Spring HTTP client and create the **inventory.reserve** observation. Send a checkout request and verify spans between `checkout-api` and `inventory-api` share the same `traceId` when sampled.

### Step 4 — Attach Correlation ID

Add `CorrelationIdFilter` on both services. Normalize the **X-Correlation-ID** header at ingress or the public edge. Send a failing request, capture the ID from the HTTP response header, and locate the matching logs using that ID. Verify `traceId`/`spanId` appear in each service's logs when tracing is active.

### Step 5 — Connect Alibaba Cloud

- Configure the log collector on ACK to ship container logs to SLS; verify the Logstore indexes `correlationId`, `traceId`, `service`, and `errorCode`.
- Configure Managed Service for Prometheus or the corresponding scraper to collect application metrics; inspect the actual series/label names directly.
- Configure the OTLP collector/agent and an ARMS-supported exporter; verify the service map/traces appear.
- Configure RAM permissions, network egress, retention, region, and secret management for the observability pipeline.

### Step 6 — Simulate Failures

Have `inventory-api` return HTTP 503 or sleep past the timeout in an environment that does not affect real customers. Observe:

1. Error rate and P95 latency increase on the dashboard.
2. The span calling inventory consumes most of the duration or shows an error.
3. Logs in `checkout-api` and `inventory-api` share the same `correlationId`.
4. The trace ID is preserved downstream when tracing is not dropped by sampling.
5. `ErrorCode` and version narrow down the scope; no sensitive data appears in logs.

### Step 7 — Verify Alerts and Investigation Documentation

Create an alert rule in the lab environment and verify firing/resolved states under threshold conditions. Write a one-page runbook covering dashboards to check, SLS queries by `correlationId`, how to find ARMS traces, owner, mitigation steps, and post-fix verification.

### Step 8 — Acceptance Criteria

The lab passes when:

- At least one successful request and one failed request can be located from `correlationId` in logs.
- Traces connect at least two services using W3C trace context when both are sampled.
- Dashboards display traffic, error rate, latency, and distinguish no-data states.
- An incident can be investigated from metric → trace → log with an evidence-backed conclusion.
- No high-cardinality IDs appear in metric labels, and no API Keys/PII are logged.
- Sampling policies, retention, access permissions, and handling of lost telemetry are clearly documented.

## 14. Self-Check Questions

1. Why is attaching `traceId` as a Prometheus label a bad idea even though it makes looking up a single request convenient?
2. Are two requests with the same `correlationId` but different `traceId` values always a bug? Give an example of an asynchronous workflow.
3. Why can a service return HTTP 200 from its health check while still violating its checkout SLO?
4. When a trace breaks at `inventory-api`, which factor should you check first: sampling, `traceparent`, HTTP client, or exporter?
5. If a trace is dropped by sampling, which signals support the error investigation?
6. Why should a Pod's liveness probe not directly call upstream APIs?
7. If SLS loses logs for 15 minutes while the business dashboard looks normal, why should this be treated as a telemetry incident?
8. How can a `CPU > 80%` alert become noisy, and what conditions would you add?
9. Logs containing `orderId` and user email speed up investigation, so what governance controls are required before logging them?
10. When a worker processes messages from a queue, how should correlation ID and trace context be propagated so they do not leak into the wrong request?

## References

- [Alibaba Cloud Application Real-Time Monitoring Service (ARMS)](https://www.alibabacloud.com/help/en/arms/): application performance monitoring, distributed tracing, and observability integrations.
- [Alibaba Cloud Simple Log Service (SLS)](https://www.alibabacloud.com/help/en/sls/): log collection, indexing, querying, and management.
- [Alibaba Cloud Managed Service for Prometheus](https://www.alibabacloud.com/help/en/prometheus/): collecting and analyzing Prometheus metrics on Alibaba Cloud.
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cms/): infrastructure/platform resource and service monitoring.
- [Spring Boot Reference – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and Spring integration.
- [Spring Boot Reference – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): meters, registries, HTTP/JVM metrics.
- [Spring Boot Reference – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, context propagation, OTLP.
- [OpenTelemetry – Signals](https://opentelemetry.io/docs/concepts/signals/): logs, metrics, and traces.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): structure and propagation of `traceparent`/`tracestate`.
- [Prometheus – Metric and Label Naming](https://prometheus.io/docs/practices/naming/): naming and controlling labels/cardinality.
- [Kubernetes – Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): container and node logging.
