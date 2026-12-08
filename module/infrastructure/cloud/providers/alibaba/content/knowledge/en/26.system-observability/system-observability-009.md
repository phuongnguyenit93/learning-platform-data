# OpenTelemetry and Distributed Tracing Across Multiple Services

In a monolithic application, logs and stack traces from a single process are often enough to track down a slow request. When an application splits into multiple services on Alibaba Cloud, a single transaction can traverse API Gateway, Spring Boot services on ACK/ECS, ApsaraDB RDS, and a message queue like ApsaraMQ for RocketMQ. Each component sees only a slice of the work. **Distributed tracing** stitches those slices into an ordered journey, answering: where did the request go, which step took time, where did the error originate, and which services were impacted?

**OpenTelemetry (OTel)** provides open-standard APIs, SDKs, automatic instrumentation, and the OTLP protocol. On Alibaba Cloud, trace data can be sent to **Managed Service for OpenTelemetry under Application Real-Time Monitoring Service (ARMS)** to inspect waterfalls, search traces, and cross-reference logs. This lesson focuses on cross-service tracing, from lab experimentation to production operational decisions.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish trace, span, parent span, span kind, resource, attribute, and context propagation.
2. Explain how <code>traceparent</code> flows over HTTP and how message metadata carries context across queues.
3. Instrument two Java/Spring Boot services with the OpenTelemetry Java agent and add manual business spans.
4. Configure OpenTelemetry Collector, export OTLP to ARMS, and locate a trace in Trace Explorer.
5. Diagnose common issues: broken traces, missing spans, sampling gaps, sensitive data leaks, costs, and skewed interpretations.

## 1. The Problem: One Order, Multiple Services

Suppose an e-commerce system on Alibaba Cloud processes orders through this flow:

~~~mermaid
flowchart LR
    U[Customer] --> G[API Gateway]
    G --> O[order-service<br/>ACK / Spring Boot]
    O --> I[inventory-service<br/>ECS / Spring Boot]
    I --> D[(ApsaraDB RDS)]
    O --> M[[ApsaraMQ for RocketMQ]]
    M --> F[fulfillment-service<br/>SAE / Spring Boot]
    F --> S[(Object Storage Service)]
~~~

A user experiences 1.2 seconds on <code>POST /orders</code>. Looking solely at <code>order-service</code> logs does not reveal whether the delay came from inventory queries, network transit, database locks, or another synchronous step. If a downstream async message fails later, correlating across isolated log files is even harder.

When services emit spans sharing trace context, a tracing UI displays a hierarchical tree like:

~~~text
Trace: place order (trace_id = 4bf92f3577b34da6a3ce929d0e0e4736)
POST /orders                         SERVER      1,200 ms  order-service
├─ validate-order                    INTERNAL       20 ms  order-service
├─ GET /inventory/sku-42             CLIENT        870 ms  order-service
│  └─ GET /inventory/sku-42          SERVER        850 ms  inventory-service
│     └─ SELECT inventory            CLIENT        780 ms  inventory-service
└─ publish order-created             PRODUCER       18 ms  order-service
   └─ process order-created (*)      CONSUMER      120 ms  fulfillment-service
~~~

These numbers are **illustrative**. They point straight to inspecting the database query first, yet span durations do not necessarily sum to total request time because spans nest or execute concurrently. The async step marked (*) may finish after the HTTP response returns; depending on instrumentation and messaging conventions, it may appear as a child span in the same trace or start a new trace with a **span link** back to the originating event.

## 2. Tracing Data Model

| Concept | Meaning | Example |
|---|---|---|
| **Trace** | Logical journey of an operation across processes. | Order creation from API through fulfillment services. |
| **Trace ID** | 128-bit identifier linking spans of the same trace. | 32-character hex string. |
| **Span** | A unit of work with name, start/end times, and context. | <code>GET /inventory/{sku}</code>, <code>reserve-stock</code>. |
| **Span ID** | 64-bit identifier of an individual span. | 16-character hex string. |
| **Parent span / span link** | Parent–child or causal relationship between spans/traces; links shine for batching and async flows. | HTTP client span is remote parent of HTTP server span; consumer links to producer. |
| **Span kind** | Interaction role: <code>SERVER</code>, <code>CLIENT</code>, <code>INTERNAL</code>, <code>PRODUCER</code>, <code>CONSUMER</code>. | Producer sends message; consumer processes message. |
| **Attribute / event / status** | Searchable key-values, point-in-time events, and outcome status. | <code>http.response.status_code</code>, exception event, <code>ERROR</code>. |
| **Resource** | Identifies the process/service emitting telemetry. | <code>service.name=order-service</code>, deployment environment. |

A **span** carries an operation name, duration, status, attributes, and events. A **trace** assembles spans using context propagated from process to process. Instrumentation (data emitter), Collector (receiver/forwarder), and backend (storage/query engine) are three distinct roles.

**W3C Trace Context example:**

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Here <code>00</code> is the format version, the next 32 chars are the trace ID, the next 16 chars are the parent span ID, and <code>01</code> holds trace flags (sampled). The flag value **does not guarantee** the trace was delivered and stored in the backend. The optional <code>tracestate</code> header carries vendor-specific state. The <code>baggage</code> header can carry key–value pairs across service boundaries, but must never hold passwords, tokens, emails, or personal data.

### How Does Context Propagation Work?

Over synchronous HTTP:

1. <code>order-service</code> starts a <code>CLIENT</code> span and injects <code>traceparent</code> into the request calling <code>inventory-service</code>.
2. <code>inventory-service</code> extracts the header and starts a <code>SERVER</code> span whose remote parent is that incoming <code>CLIENT</code> span.
3. SQL spans inside <code>inventory-service</code> inherit the active context and export under the same trace ID.

Over message queues, context must ride in **message metadata/properties**. When a producer sends a message, it injects context into headers/properties; the consumer extracts metadata before processing. Parent vs. span-link choices depend on your client library, batching behavior, and OpenTelemetry Messaging conventions; never assume every message has a single parent.

Verify automatic propagation at every hop. Proxies, gateways, custom HTTP clients, thread pools, and hand-rolled message consumers can all drop context. When traffic enters from the Internet or untrusted clients, treat incoming trace headers as external inputs that could be forged.

## 3. Collection and Export Architecture on Alibaba Cloud

~~~mermaid
flowchart LR
    subgraph Applications["Applications"]
        A[order-service<br/>OTel Java agent]
        B[inventory-service<br/>OTel Java agent]
        C[fulfillment-service<br/>OTel Java agent / SDK]
    end
    A -->|OTLP| K[OpenTelemetry Collector]
    B -->|OTLP| K
    C -->|OTLP| K
    K -->|OTLP + auth| R[ARMS / Managed Service<br/>for OpenTelemetry]
    R --> T[Trace Explorer / topology<br/>error & latency analysis]
    L[Application logs] --> S[(Simple Log Service)]
    T -. trace_id .-> S
~~~

**Applications** produce spans. The **Collector** receives OTLP, processes pipelines, and exports to target backends. **ARMS** lets you search traces, inspect waterfalls, analyze latency, and explore topology; logs can reside in SLS for cross-referencing via `trace_id`.

Both deployment models are valid:

- **App → ARMS directly:** fewer moving parts, handy for quick tests or simple deployments; every app must configure endpoints and credentials individually.
- **App → Collector → ARMS:** centralizes exporter settings, batching, memory limits, sensitive-data filtering, and backend switching; well suited for multi-service deployments on ECS, ACK, or SAE.

ARMS endpoints and tokens **depend on region, protocol, and network path**. In the Managed Service for OpenTelemetry console, copy the exact access point provided for OpenTelemetry. For workloads inside Alibaba Cloud, prefer internal/VPC endpoints where supported; outside Alibaba Cloud, use the provided public endpoint. Never guess endpoint URLs from region names. In particular, ARMS OTLP/HTTP endpoints may include a **custom path** instead of <code>/v1/traces</code>; keep the exact path shown in the console.

> **Scope:** OpenTelemetry is the telemetry collection and propagation technology; ARMS is a specific backend. Config names, endpoints, auto-instrumentation support, and console screens can differ by version. In labs, always verify the exact access point issued for your account and region.

## 4. Lab: Tracing Across Two Spring Boot Services

### 4.1. Preparation

You need Java 17+, two Spring Boot apps using <code>spring-boot-starter-web</code>, the OpenTelemetry Java agent JAR, and an OpenTelemetry Collector. Download a matching official Java agent release from [OpenTelemetry Java Instrumentation releases](https://github.com/open-telemetry/opentelemetry-java-instrumentation/releases) and save it at <code>/opt/otel/opentelemetry-javaagent.jar</code> on the lab machine. The two apps run on ports 8081 and 8082; the Collector runs locally on 4318.

Do not attach multiple Java agents/SDKs simultaneously exporting duplicate spans unless intentionally configured.

**Application 1 – <code>order-service</code>:**

~~~java
package com.example.order;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestTemplate;

@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}

@RestController
class OrderController {
    private final RestTemplate http = new RestTemplate();

    @GetMapping("/orders/{id}")
    public String getOrder(@PathVariable long id) {
        String stock = http.getForObject(
            "http://localhost:8082/inventory/{id}", String.class, id);
        return "order=" + id + ", " + stock;
    }
}
~~~

**Application 2 – <code>inventory-service</code>:**

~~~java
package com.example.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}

@RestController
class InventoryController {
    @GetMapping("/inventory/{id}")
    public String inventory(@PathVariable long id) throws InterruptedException {
        Thread.sleep(80); // Illustrates latency in lab environments only.
        return "sku=" + id + ", available=true";
    }
}
~~~

These are two separate Spring Boot projects packaged as JARs (<code>order-service.jar</code> and <code>inventory-service.jar</code>). `Thread.sleep` is strictly for this exercise and must not enter real business logic. The Java agent auto-instruments many common HTTP, Spring, and JDBC libraries; exact coverage depends on agent/library versions.

### 4.2. Running a Local Collector to Inspect Traces

Create <code>otel-collector.yaml</code> in the lab environment:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Run a Collector distribution that includes the <code>debug</code> exporter (such as <code>otelcol-contrib</code>):

~~~bash
otelcol-contrib --config=otel-collector.yaml
~~~

The Collector listens on loopback for the lab. If running the Collector in a separate container, update listener endpoints and target addresses for container bridge networking/port mappings; never use `localhost` inside one container to reach another container.

### 4.3. Starting the Applications with the Java Agent

In terminal 1 (Bash/Linux), start <code>inventory-service</code>:

~~~bash
export JAVA_TOOL_OPTIONS="-javaagent:/opt/otel/opentelemetry-javaagent.jar"
export OTEL_SERVICE_NAME="inventory-service"
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=shop,deployment.environment.name=lab"
export OTEL_TRACES_EXPORTER="otlp"
export OTEL_METRICS_EXPORTER="none"
export OTEL_LOGS_EXPORTER="none"
export OTEL_EXPORTER_OTLP_PROTOCOL="http/protobuf"
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT="http://127.0.0.1:4318/v1/traces"
export OTEL_PROPAGATORS="tracecontext,baggage"
export OTEL_TRACES_SAMPLER="parentbased_traceidratio"
export OTEL_TRACES_SAMPLER_ARG="1.0"
java -jar inventory-service.jar --server.port=8082
~~~

In terminal 2, export the same <code>JAVA_TOOL_OPTIONS</code>, <code>OTEL_RESOURCE_ATTRIBUTES</code>, <code>OTEL_TRACES_EXPORTER</code>, <code>OTEL_METRICS_EXPORTER</code>, <code>OTEL_LOGS_EXPORTER</code>, <code>OTEL_EXPORTER_OTLP_PROTOCOL</code>, <code>OTEL_EXPORTER_OTLP_TRACES_ENDPOINT</code>, <code>OTEL_PROPAGATORS</code>, and <code>OTEL_TRACES_SAMPLER*</code> variables, setting <code>OTEL_SERVICE_NAME</code> to <code>order-service</code>:

~~~bash
export OTEL_SERVICE_NAME="order-service"
# Ensure all other OTel variables match terminal 1.
java -jar order-service.jar --server.port=8081
~~~

If terminal 2 is a fresh shell session, export all environment variables from terminal 1 again; the comment above is a reminder and does not load variables automatically. On PowerShell/Windows, set variables using <code>$env:VAR_NAME="value"</code> with the matching Windows agent path.

Send a test request:

~~~bash
curl -v http://localhost:8081/orders/42
~~~

Expect response <code>order=42, sku=42, available=true</code>. The Collector console must print spans from both <code>service.name</code> values sharing the **same trace ID**—typically an HTTP server span in each service plus an HTTP client span from <code>order-service</code>. If each service emits a different trace ID, review propagation diagnostics in Section 8.

**Why 100% sampling in the lab?** So every test request is observable. Production must balance sampling ratios and cost rather than blindly keeping 100% under heavy traffic.

## 5. Adding Manual Business Spans

Auto-instrumentation sees HTTP, JDBC, and supported libraries, yet does not know domain steps like <code>check customer credit</code> or <code>reserve stock</code>. You can add manual instrumentation via the OpenTelemetry API to emit business spans within the active trace.

Add <code>io.opentelemetry:opentelemetry-api</code> matching your OpenTelemetry BOM/dependency versions consistently. When running with the Java agent, use the existing API to create spans rather than initializing a second SDK/exporter unless specifically required.

~~~java
package com.example.order;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import java.util.function.Supplier;

public class InventoryReservation {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("shop.order-business");

    public String reserve(String sku, Supplier<String> reservationAction) {
        Span span = TRACER.spanBuilder("reserve-inventory").startSpan();
        try (Scope ignored = span.makeCurrent()) {
            // Only use SKU codes with bounded length/cardinality.
            span.setAttribute("product.sku", sku);
            return reservationAction.get();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Inventory reservation failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

Call <code>reserve(...)</code> from request-handling code. The <code>reserve-inventory</code> span automatically parents under the active context. If a library or <code>ExecutorService</code> hands work off to another thread, context may not propagate automatically; check executor instrumentation or explicitly propagate <code>Context</code>. Never call <code>span.end()</code> before an asynchronous task actually completes.

**Span design principles:** operation names should describe the action and remain low-cardinality; place variable values in attributes. Never embed customer IDs, URLs with sensitive parameters, or full SQL strings in span names, as that explodes cardinality and risks data leaks.

## 6. Tracing Across ApsaraMQ for RocketMQ and Async Tasks

HTTP usually receives automatic inject/extract support from the Java agent. For RocketMQ, verify whether your client version, agent, and instrumentation support automatic propagation. When using a custom client or unsupported wrapper, propagate context manually via message **user properties** (or equivalent metadata), preserving them across retries and forwarding.

Pure-Java example independent of a specific RocketMQ SDK:

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.Map;

class MessageTracing {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("shop.messaging");

    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier.get(key);
            }
        };

    // Call immediately before sending a message to the broker.
    static void publish(Map<String, String> userProperties, Runnable send) {
        Span span = TRACER.spanBuilder("publish order-created")
            .setSpanKind(SpanKind.PRODUCER)
            .startSpan();
        try (Scope ignored = span.makeCurrent()) {
            GlobalOpenTelemetry.getPropagators().getTextMapPropagator()
                .inject(Context.current(), userProperties, SETTER);
            send.run(); // RocketMQ SDK sends message carrying userProperties.
        } finally {
            span.end();
        }
    }

    // Call upon receiving a message; handler runs business logic.
    static void consume(Map<String, String> userProperties, Runnable handler) {
        Context extracted = GlobalOpenTelemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.root(), userProperties, GETTER);

        Span span = TRACER.spanBuilder("process order-created")
            .setSpanKind(SpanKind.CONSUMER)
            .setParent(extracted)
            .startSpan();
        try (Scope ignored = span.makeCurrent()) {
            handler.run();
        } finally {
            span.end();
        }
    }
}
~~~

In real integration code, the producer must **write `userProperties` key–value pairs onto the RocketMQ message** before sending, and the consumer must read back those exact properties. These helpers demonstrate inject/extract hooks and do not replace RocketMQ SDK calls, ack/retry handling, or exception logic. When adding manual spans, disable or adjust overlapping auto-instrumentation if the agent already emits matching messaging spans.

For **batching, fan-in, fan-out**, or consumers processing multiple messages with different parents, attach **span links** to source contexts instead of picking an arbitrary single parent. You can also start a fresh trace for long-lived workflows and link back to the originating trace, preserving causality without stretching a parent–child tree across hours.

**Security boundary:** propagate only required trace fields; never store access tokens, order payloads, personal data, or internal keys inside <code>baggage</code>. Validate length and trustworthiness of inbound headers or message properties from external systems.

## 7. Forwarding Traces from the Collector to Alibaba Cloud ARMS

Once traces reach the local lab Collector, swap the <code>debug</code> exporter for an OTLP exporter targeting the ARMS access point. The example below illustrates a **gRPC endpoint** per ARMS documentation; populate environment variables from your active region's console:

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
    check_interval: 5s
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  otlp/arms:
    endpoint: ${env:ARMS_GRPC_ENDPOINT}
    headers:
      Authentication: ${env:ARMS_GRPC_AUTH_TOKEN}
    # Use only when the provider-supplied Alibaba Cloud gRPC endpoint runs
    # without TLS per official docs; restrict via VPC/firewall.
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/arms]
~~~

Component roles:

- <code>receivers.otlp</code> listens for apps sending OTLP/gRPC (4317) or OTLP/HTTP (4318).
- <code>memory_limiter</code> caps Collector memory usage; <code>batch</code> groups spans before export to cut request overhead.
- <code>otlp/arms</code> ships traces to the backend, attaching the ARMS-issued <code>Authentication</code> header.
- <code>service.pipelines.traces</code> **activates** receivers, processors, and exporters in order. Declaring components without wiring them into a pipeline leaves them inactive.

**TLS note:** official ARMS gRPC examples may show non-TLS endpoints using <code>tls.insecure: true</code>. Apply that only to provider-documented access points inside controlled private networks; if a TLS endpoint is available, prefer encryption and certificate validation with matching exporter settings. Never leave <code>insecure: true</code> against public endpoints without understanding transport security.

If exporting OTLP/HTTP directly to ARMS, copy the **full HTTP traces endpoint** from the console rather than reusing the gRPC endpoint above. When apps point at a Collector over OTLP/HTTP, <code>OTEL_EXPORTER_OTLP_TRACES_ENDPOINT</code> is typically <code>http://collector:4318/v1/traces</code>; when pointing directly at ARMS, use the exact ARMS-published path.

**Alibaba Cloud integration checklist:**

1. Enable ARMS/Managed Service for OpenTelemetry in your target region; retrieve the protocol-specific endpoint and authentication token.
2. From ACK/ECS/SAE, verify DNS, routes, and security groups toward the Collector and backend; never expose OTLP receiver ports to the Internet.
3. Store tokens in deployment secrets/environment variables with restricted read permissions; never commit tokens to Git, logs, or public examples.
4. Set a distinct <code>service.name</code> plus <code>service.namespace</code> and deployment environment to differentiate versions without making service names vary per request or pod.
5. Send test requests and inspect traces in the ARMS app/trace list or **Trace Explorer**; filter by service, time range, and trace ID, then open waterfalls to spot slow/error spans.
6. If shipping logs as well, configure log collection to **Simple Log Service (SLS)** and standardize <code>trace_id</code>/<code>span_id</code> fields in logs for cross-lookup.

Per Alibaba Cloud docs updated in October 2026, Managed Service for OpenTelemetry supports ingesting traces directly via OpenTelemetry or through the Collector, while logs can be exported via Collector Contrib to SLS per integration guides. Metric/log export capabilities and feature access depend on deployment choices; never assume a trace exporter automatically ships all three telemetry signals.

## 8. Verification and Troubleshooting

| Symptom | Causes to check | Verification / fix |
|---|---|---|
| No traces reach the Collector | Java agent not loaded, exporter disabled, wrong port/protocol. | Check agent startup logs, <code>OTEL_TRACES_EXPORTER</code>, endpoint, connectivity; test with <code>debug</code> exporter. |
| Spans reach Collector but missing in ARMS | Wrong region, URL, token, auth header, TLS, or network path. | Inspect Collector exporter/queue errors and re-check console access point. |
| Each service gets a different trace ID | Missing <code>traceparent</code>, proxy stripping headers, uninstrumented client/server, mismatched propagators. | Capture headers at trusted lab boundaries; enable <code>tracecontext</code> on both ends. |
| HTTP traces complete but RocketMQ breaks | Missing inject/extract on user properties; incompatible wrapper or SDK. | Inspect message properties on send/receive; verify parent vs. span-link handling. |
| Context lost across executors/async | New thread does not inherit context, or span ends prematurely. | Check executor instrumentation; pass <code>Context</code> explicitly. |
| Certain requests or rare errors missing | Head sampling, Collector/backend sampling policies, or drops from overload. | Check samplers across all services, dropped spans/queues/limits, and retention. |
| Many spans yet hard to diagnose root cause | Missing business attributes, unstable span names, overly granular loop spans. | Add selective manual spans for key steps; keep names/attributes meaningful. |
| Trace latency differs from user-perceived time | Clock skew, browser time, queueing, sampling, or nested/parallel spans. | Compare server/client timing, network, system clocks; inspect critical path. |

**Example investigation flow:** send <code>GET /orders/42</code> and note the trace ID; in ARMS pick the same time range and filter the trace; open the waterfall, inspect the longest span's attributes/exceptions; search SLS logs with the same <code>trace_id</code> if log correlation is enabled; and check service latency/error-rate metrics to confirm whether it is isolated or systemic. If a SQL span dominates, inspect DB indexes, connection pools, and database metrics; tracing locates the bottleneck without diagnosing DB internals on its own.

## 9. Sampling, Performance, and Data Governance

Not every system needs 100% trace retention. An application serving 2,000 requests/second with 20 spans per request generates 40,000 spans/second even before async steps. That is an **illustrative estimate**, excluding retries, payload sizes, and extra spans.

- **Head sampling:** decides early at the start of a trace. <code>parentbased_traceidratio</code> lets downstream services honor upstream sampling decisions in standard flows. Low ratios trim costs yet risk missing rare failing requests.
- **Tail sampling:** decides after observing a trace's spans, prioritizing errors or slow traces. Requires Collector Contrib processors, sufficient buffering, and trace-ID-aware routing so all spans of a trace land on the same Collector instance; if each replica sees only a fragment, decisions break.
- **Batching and resource limits:** enable <code>batch</code>, set memory limiters, monitor exporter queues/dropped spans, and bound export throughput. Telemetry spikes often hit right when the app suffers mass failures.
- **Sensitive data:** avoid exporting request/response bodies, credentials, session cookies, SQL literals, and personal info. Configure header allowlists and redaction at the app/Collector.
- **Cardinality and retention:** never embed user/order IDs in span names or <code>service.name</code>. When business ID lookup is required, place them in attributes governed by strict access controls, length limits, and retention rules.
- **Transport security:** protect tokens, separate read/write trace permissions, restrict OTLP network exposure, and enable TLS/mTLS where supported. Trace IDs and baggage are not authentication mechanisms.
- **Linking logs–metrics–traces:** align service names and IDs across all three views. Spans trace a request's path; metrics track trends; logs preserve detailed events and context.

Moving from lab to production, benchmark under representative load—checking CPU, memory, exporter throughput, ingested bytes, and storage pricing before finalizing sampling and retention. For cross-environment or cross-organization tracing, enforce header sanitization and data boundaries.

## 10. Self-Check Practical Lab

**Scenario:** two Spring Boot services on ACK/ECS communicate over HTTP, then a fulfillment worker consumes an <code>order-created</code> event via ApsaraMQ for RocketMQ. Use OpenTelemetry to prove cross-step linkage and diagnose a simulated error.

**Requirements:**

1. Run <code>order-service</code> and <code>inventory-service</code> from Section 4 and send 5 requests. Record one trace ID and identify the order <code>CLIENT</code> span pointing to the inventory <code>SERVER</code> span.
2. Add the manual <code>reserve-inventory</code> span with non-PII business attributes and verify it nests under the expected parent span.
3. Publish an <code>order-created</code> message carrying trace context in RocketMQ user properties. In the consumer, verify the matching trace ID or valid span link per your chosen design.
4. Swap the <code>debug</code> exporter for a real lab ARMS endpoint; confirm traces appear in Trace Explorer.
5. Simulate an HTTP 5xx error or throw an exception in business code. Identify the error span, the originating service, and a correlated log carrying the matching trace ID (if log correlation is active).
6. Lower the sampling ratio below 1, send multiple requests, and explain why sampled trace counts cannot serve as actual request counts without accounting for sampling method and ratio.

**Acceptance criteria:** explain context propagation at every boundary; produce an observable cross-service trace; identify root cause from spans/logs; distinguish broken propagation from sampled-out or dropped exports. Because cloud labs can incur charges, clean up lab resources afterward.

## 11. Core Summary

OpenTelemetry standardizes describing and propagating context across applications: Java agents/SDKs emit spans, Collectors ingest and process OTLP, and ARMS enables trace lookup and journey analysis. HTTP is often instrumented automatically, whereas unsupported hops, async threads, and message queues may require manual context propagation. Traces are useful only when service names, parent/link relations, attributes, and durations are captured consistently. In production, tracing effectiveness depends equally on sampling policies, data security, transport reliability, retention, and correlation with logs and metrics.

### Further Reading and References

- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace, span, relationship, and span kind concepts.
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagating context across process boundaries, W3C headers, and baggage caveats.
- [OpenTelemetry – Java agent](https://opentelemetry.io/docs/zero-code/java/agent/getting-started/): installing and configuring the JVM agent.
- [OpenTelemetry – Extending Java agent with API](https://opentelemetry.io/docs/zero-code/java/agent/api/): adding manual spans alongside the agent.
- [OpenTelemetry – Collector configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, exporters, pipelines, and TLS security.
- [OpenTelemetry – Messaging semantic conventions](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/): span relationships when producing/receiving and processing messages.
- [Alibaba Cloud ARMS – OpenTelemetry integration](https://www.alibabacloud.com/help/en/arms/tracing-analysis/use-opentelemetry-sdks): supported telemetry, access points, Collector, and auth configuration.
- [Alibaba Cloud ARMS – Integrate OpenTelemetry with ARMS](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/use-opentelemetry-to-import-trace-data-from-java-applications): Java trace ingestion, Collector, and Trace Explorer (updated 19/10/2026).
