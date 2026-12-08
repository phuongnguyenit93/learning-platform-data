# Distributed Tracing and Instrumentation Points

## 1. Lesson objectives

When a Java web application running on Apache Tomcat slows down or returns errors, user wait time can be consumed across many places: the reverse proxy, HTTP Connector, Servlet Filter, controller, service, JDBC pool, SQL query, outbound HTTP client calling another service, message broker, or asynchronous processing. Measuring Tomcat request processing time alone or reading a single stack trace line is rarely enough to pinpoint which part slowed the entire transaction.

**Distributed tracing** provides a way to observe the path and causal relationships of an operation spanning multiple processes and services. **Instrumentation** is the act of adding telemetry collection to libraries, containers, frameworks, or business code—either automatically (agents/libraries) or manually (APIs). In Tomcat, instrumentation placement must align with the Servlet lifecycle, I/O Connector, thread context, async processing, and outbound calls, avoiding duplicate spans or altering execution flow.

After this lesson, readers will be able to:

- Distinguish trace, span, parent/child, span link, event, attribute, resource, and instrumentation scope.
- Understand how trace context flows from client/proxy through Tomcat to HTTP clients, JDBC, message brokers, or async tasks.
- Identify instrumentation points across Connector, Valve, Filter, Servlet, framework controller, service, repository, and client libraries.
- Choose among the OpenTelemetry Java agent, instrumentation libraries, or manual spans based on observability goals.
- Configure the Java agent and OTLP exporter on standalone Tomcat without modifying WARs.
- Apply W3C Trace Context (`traceparent`, `tracestate`) and understand security limits of baggage.
- Write manual spans for business logic and handle exception/context lifecycles cleanly.
- Recognize pitfalls with `Executor`, `CompletableFuture`, Servlet async, WebSockets, and queues.
- Separate span duration from queue wait, DB connection acquisition, DB server processing, and HTTP wire latency.
- Control sampling, high-cardinality attributes, data privacy, exporter failures, and overhead.
- Build dashboards/triage workflows combining traces, logs, metrics, JMX, and access logs.
- Design end-to-end trace verification tests and troubleshoot missing or fragmented spans.

Examples use **Apache Tomcat 10.1, Java 17/21, Jakarta Servlet 6.0**, and OpenTelemetry (OTel). Service names `orders-service`, `pricing-service`, databases, and collectors are hypothetical. Instrumentation code uses `io.opentelemetry.*` packages, which are not built into Servlet APIs; they require matching OTel API or Java agent dependencies and a properly configured runtime.

## 2. Why metrics or access logs alone are not enough

Suppose a request to `/orders/42` takes 1,850 ms:

~~~text
Tomcat access log:
  GET /orders/42 -> 200; duration=1850 ms

Metrics:
  http.server.request.duration: p95 rising
  Catalina currentThreadsBusy: rising
  JDBC pool active connections: rising
~~~

These signals show several symptoms coinciding, yet do not prove which step each request waited in. A distributed trace can show:

~~~text
orders-service  SERVER  GET /orders/{orderId}       1850 ms
  order-service INTERNAL loadOrder                  1750 ms
    jdbc         CLIENT   acquire connection        510 ms
    postgres     CLIENT   SELECT orders ...          75 ms
    pricing      CLIENT   GET /pricing/{sku}        1020 ms
      pricing    SERVER   GET /pricing/{sku}         990 ms
        cache    CLIENT   GET product:...            22 ms
~~~

In this example, most time sits in the `pricing` call and JDBC connection acquisition. This data is **simulated for illustration**, not measured from a live Tomcat. Child span durations can overlap, so **never mechanically sum every span duration** to get total elapsed time.

### 2.1. Three observability signals

| Signal | Best answers | Examples in Tomcat |
|---|---|---|
| Metrics | Volume, rates, distributions over time | Request rate, p95, error ratio, busy threads, heap |
| Logs | Specific events, concrete errors, and context | `SQLException`, deploy events, classloader errors |
| Traces | Operation chain and latency breakdown of a transaction | Servlet → service → JDBC → HTTP client |

Do not treat tracing as a replacement for all logs or Prometheus metrics. Tracing is typically sampled, whereas metrics aggregate all requests; logs capture event details that span attributes should never hold.

### 2.2. Tracing is not network packet tracing

Distributed tracing builds logical spans around meaningful operations. It does not automatically capture raw TCP frames, TLS handshake messages, SQL server query plans, or thread stacks at every instant. To investigate failures before HTTP Upgrade/Servlet execution—such as Connector TCP connect or TLS handshake failures—rely on access/error logs, controlled packet captures, or native JVM/Connector diagnostics.

## 3. Core components of a trace

A **trace** consists of spans linked by a trace ID and parent/child relationships or links. A **span** represents the execution interval of one operation, typically carrying a name, start/end timestamps, span kind, attributes, events, status, and `SpanContext`.

~~~mermaid
flowchart TB
    B["Browser / ingress"]
    S["orders-service: SERVER span"]
    O["OrderService.loadOrder: INTERNAL"]
    J["DB query: CLIENT"]
    H["HTTP GET pricing: CLIENT"]
    P["pricing-service: SERVER"]
    B --> S
    S --> O
    O --> J
    O --> H
    H -->|"propagate traceparent"| P
~~~

### 3.1. Terminology

| Term | Meaning |
|---|---|
| Trace ID | 128-bit identifier for a trace, typically formatted as 32 hex characters |
| Span ID | 64-bit identifier for a span, typically 16 hex characters |
| Parent span | Upstream span with direct causal relationship to the current span |
| Span link | Reference to another `SpanContext` that is not strictly a parent, suited for batch/fan-in/async |
| `SpanKind.SERVER` | Request entry point, e.g., HTTP server in Tomcat |
| `SpanKind.CLIENT` | Outbound call, e.g., HTTP client or database client |
| `SpanKind.INTERNAL` | Internal operation, e.g., business method |
| `SpanKind.PRODUCER`/`CONSUMER` | Publishing/consuming messages or queue processing |
| Resource | Metadata describing the telemetry producer: `service.name`, `deployment.environment.name`, etc. |
| Instrumentation scope | Name/version of the library or component producing spans |
| Attribute | Key/value metadata; should stay low-cardinality and free of secrets |
| Event | Timestamped point-in-time annotation inside a span, e.g., retry or exception |
| Status | Span outcome, distinguishing unset/OK/ERROR per API and conventions |

Never confuse span IDs with Tomcat session ID/`JSESSIONID` or request correlation IDs. They have distinct lifecycles and semantics.

### 3.2. Span duration does not capture everything

An HTTP `CLIENT` span may include DNS, connect, TLS, request write, server wait, and response read depending on the instrumentation library. A database `CLIENT` span may start only after the pool grants a `Connection`, in which case it **excludes** pool wait time. To investigate pool exhaustion, instrument `getConnection` waits separately or collect pool metrics.

Never label a span “DB processing time” if it measures an end-to-end JDBC call. A span only measures **elapsed time between start and end at its instrumentation points**, including any overhead and waiting inside that boundary.

### 3.3. Span events and exceptions

A span can carry events:

~~~text
Span: OrderService.confirm
Attributes:
  order.operation = confirm
  order.state = pending
Events:
  pricing.retry (attempt=1)
  exception (type=TimeoutException)
Status: ERROR
~~~

Record only vetted business attributes. Never stuff raw order IDs, emails, payment card payloads, or access tokens into span attributes for search convenience. Use low-cardinality categories such as processing state or channel.

## 4. W3C Trace Context: connecting traces across HTTP

An HTTP request can carry standard headers:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendorname=opaque-value
~~~

`traceparent` structure:

~~~text
version - trace-id (32 hex) - parent-id (16 hex) - trace-flags (2 hex)
   00  - 4bf92f3577b34da6a3ce929d0e0e4736 - 00f067aa0ba902b7 - 01
~~~

- `trace-id` stays constant as requests join the same trace.
- `parent-id` identifies the caller's operation; when instrumentation creates a new span, the outgoing header's `parent-id` typically becomes the span ID representing that call.
- `trace-flags` carries the sampled bit, yet **`01` does not guarantee every span is stored**. SDKs/collectors/backends may still sample or drop data downstream.
- `tracestate` carries vendor-specific metadata; it is not an authentication token.

When incoming `traceparent` is invalid, implementations may start a fresh trace per the W3C standard. When a client sends no header, Tomcat instrumentation creates a root/server trace per the configured sampling policy.

### 4.1. Propagating across services

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant T as Tomcat /orders
    participant P as Pricing service
    C->>T: GET /orders/42 + traceparent(trace=t1, parent=s1)
    Note over T: Extract context, create SERVER span s2
    T->>P: GET /pricing/sku-7 + traceparent(trace=t1, parent=s3)
    Note over P: Extract context, create SERVER span s4
    P-->>T: 200
    T-->>C: 200
~~~

When pricing-service extracts the context properly, the trace viewer links spans from both `orders-service` and `pricing-service` into one trace. If the outbound HTTP client fails to inject context, `pricing-service` starts an unrelated trace even though requests and responses succeed.

### 4.2. Baggage is not traceparent

OpenTelemetry Baggage propagates key/value pairs across process boundaries for instrumentation or application context. Because it travels over the network, **never store passwords, tokens, emails, phone numbers, tenant secrets, or personal data** in baggage.

Baggage differs from span attributes: adding an attribute to a span does not transmit it to downstream services. Baggage becomes outgoing headers; enforce allowlists, size caps, destination checks, and trust boundaries.

### 4.3. Trace headers do not prove identity

External clients can forge `traceparent`/`tracestate`. Trace IDs, sampled flags, and baggage are not signatures, do not prove authorization, and can be crafted by attackers to pollute logs or inflate sampling overhead.

At ingress/edge, enforce a policy to accept, sanitize, or restart trace contexts from untrusted sources; never use `traceparent` values in authentication, role checks, or authorization decisions. Apply the same trust-boundary rules as forwarded proxy headers.

## 5. Map of instrumentation points inside Tomcat

An incoming request to Tomcat traverses multiple observable components:

~~~mermaid
flowchart TB
    U["Client / LB / ingress"]
    C["Tomcat Connector (NIO, HTTPS, HTTP/2)"]
    V["Catalina Pipeline / Valve"]
    F["Servlet Filter chain"]
    S["Servlet / framework controller"]
    B["Business service"]
    J["JDBC DataSource / pool"]
    D["Database"]
    O["Outbound HTTP client"]
    R["Remote service"]
    U --> C --> V --> F --> S --> B
    B --> J --> D
    B --> O --> R
~~~

| Point | What can be measured? | Where to place instrumentation? | Common pitfalls |
|---|---|---|---|
| Reverse proxy/ingress | Client-to-upstream time, upstream wait, retries | Proxy instrumentation/logs | Missing proxy spans if proxy tracing is off |
| Tomcat Connector | Sockets, HTTP parsing, TLS/HTTP upgrade | Container/JVM metrics, Connector logs; server spans usually sit in HTTP/Servlet instrumentation | Servlet Java agent may miss time **before** dispatch |
| Catalina Valve | Container request pipeline, routing/rewrites | Custom Valve only if container scope is truly required | Easy to emit duplicate SERVER spans; high blast radius |
| Servlet Filter | Request entry, auth, pre/post processing | OTel Servlet auto-instrumentation or custom Filter | Async dispatch, re-entry, double spans, Scope leaks |
| Servlet/framework controller | Route template, status, handler | Framework/Servlet instrumentation | Raw URIs causing high cardinality |
| Service method | Domain-specific business operation | Manual INTERNAL span | Overly granular spans, user/order IDs in names |
| `DataSource.getConnection` | Queue wait, connection acquisition | Pool metrics + dedicated instrumentation if agent lacks it | Confusing pool wait with SQL execution |
| JDBC statement | DB query operation | JDBC auto-instrumentation | SQL may contain literals/PII; never log bind parameters |
| Outbound HTTP client | DNS/connect/request/response/error | HTTP client instrumentation | Missing injection breaks trace in next service |
| Messaging producer/consumer | Publish, queue, processing | Library instrumentation + propagation | Async is not always a direct parent relationship |
| Executor/`CompletableFuture` | Task scheduling, execution | Context wrapping/manual scope | `ThreadLocal` does not cross threads automatically |
| WebSocket | Upgrade and subsequent messages | HTTP handshake + message-level spans | One span spanning socket lifetime causes overhead |

**Do not instrument every single layer just because it appears in the diagram.** Identify observability gaps, check what auto-instrumentation already emits, and add manual spans only at boundaries carrying missing business context.

### 5.1. Where the HTTP SERVER span is created

With a Java agent supporting Tomcat/Jakarta Servlet, inbound HTTP instrumentation creates or continues one `SERVER` span. In stacks with framework instrumentation, the agent may also emit `INTERNAL` spans for controllers/handlers.

You only need one `SERVER` span representing the inbound request to the service; a custom Filter should not spawn a competing `SERVER` span merely to measure timing. Check your trace viewer and agent documentation for the exact version rather than assuming every library auto-instruments every framework identically.

### 5.2. The Connector is more than just the Servlet

NIO acceptors/pollers, TLS handshakes, request parsing, connection backlogs, and HTTP/2 stream handling all add time before any Filter runs. These steps are not always captured inside a Servlet `SERVER` span.

To diagnose pre-Servlet time, combine access log durations, proxy upstream timings, thread pool/request processor JMX, Connector logs, JVM/JFR/CPU profiling, and traces. Never conclude “Tomcat Connector is fast” solely because a Controller span looks short.

## 6. Automatic vs. manual instrumentation

| Option | How it works | Best suited for |
|---|---|---|
| OpenTelemetry Java agent | Instrumentation agent loaded via `-javaagent`, hooking supported libraries/frameworks | Fast onboarding for Tomcat WARs with minimal code changes |
| Library/framework instrumentation | Adding specific OTel/Spring/framework modules into the app | Stacks with clear integration or where agents are disallowed |
| Manual OTel API | Developers explicitly create spans, attributes, events, and context | Business operations, custom async/queues/clients |
| Infrastructure Collector/agent | Receives OTLP, processes/routes telemetry | Cannot create in-app spans on behalf of missing instrumentation |

For legacy WARs or multiple apps sharing one Tomcat instance, the Java agent offers a quick start; however, it operates at **JVM scope**, affecting multiple Contexts in that process. When one WAR requires distinct sampling or privacy policies, evaluate process isolation or appropriate instrumentation configuration.

### 6.1. Never initialize duplicate SDKs

If the Java agent already provides the SDK and auto-instrumentation, application code should use only the OTel API for manual spans and let the agent configure the SDK/exporter, unless special requirements dictate otherwise. Never blindly instantiate an extra global `OpenTelemetrySdk` inside each WAR: it causes fragmented spans, duplicate exporters, or provider conflicts.

### 6.2. An operation should have a stable span name

Examples:

~~~text
Good:  GET /orders/{id}
Good:  OrderService.calculateTotal
Good:  inventory.reserve

Poor:  GET /orders/182736
Poor:  OrderService.calculateTotal:user-alice
Poor:  SELECT * FROM orders WHERE customer_email='...'
~~~

Span names containing concrete IDs or SQL literals cause high cardinality, inflate search and trace-derived metrics costs, and leak data. For HTTP, prefer route templates like `http.route` when the framework knows the route; **never substitute raw `url.path` and treat it as low-cardinality**.

## 7. Deploying the OpenTelemetry Java agent on standalone Tomcat

The OpenTelemetry Java agent loads at JVM startup. It auto-instruments supported Servlets, HTTP clients, JDBC drivers, and frameworks without modifying each WAR's source code. Exact coverage depends on the Java agent, Tomcat, Java runtime, and application libraries in use; do not assume identical support across every connector or framework.

### 7.1. Collection diagram

~~~mermaid
flowchart LR
    A["Client"]
    I["Ingress / reverse proxy"]
    T["Tomcat JVM + OpenTelemetry Java agent"]
    D["Downstream API / DB"]
    C["OpenTelemetry Collector"]
    B["Trace backend / UI"]
    A --> I --> T --> D
    T -->|"OTLP over HTTP or gRPC"| C
    C --> B
~~~

The agent runs inside Tomcat's process and exports telemetry to the Collector. **The Collector does not inspect full request payloads or act as an HTTP reverse proxy** to gather traces; it ingests telemetry emitted by instrumented processes. The trace backend (your organization's trace store/UI) receives data after Collector processing.

### 7.2. Prerequisites

1. Download the OpenTelemetry Java agent JAR from an official release and verify checksums/signatures per policy.
2. Place the agent JAR outside the WAR at a path readable by the Tomcat service account.
3. Verify JDK and Java agent compatibility with Tomcat 10.1/Jakarta Servlet 6.0 and your app libraries.
4. Set explicit `service.name` and environment attributes rather than leaving defaults like `unknown_service`.
5. Ensure an OTLP Collector or internal collector endpoint is running and routing to your trace backend.
6. Finalize data privacy and sampling policies before rolling out to production.

### 7.3. Example `setenv.sh` for script-launched Tomcat

~~~sh
#!/bin/sh
# Illustrative file: $CATALINA_BASE/bin/setenv.sh

CATALINA_OPTS="$CATALINA_OPTS -javaagent:/opt/otel/opentelemetry-javaagent.jar"

export OTEL_SERVICE_NAME="orders-service"
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,deployment.environment.name=staging"
export OTEL_TRACES_EXPORTER="otlp"
export OTEL_EXPORTER_OTLP_PROTOCOL="http/protobuf"
export OTEL_EXPORTER_OTLP_ENDPOINT="http://127.0.0.1:4318"

# This lesson isolates trace testing and disables metrics/logs exporters.
export OTEL_METRICS_EXPORTER="none"
export OTEL_LOGS_EXPORTER="none"

# 100% sampling in low-traffic staging to observe full call chains.
export OTEL_TRACES_SAMPLER="parentbased_traceidratio"
export OTEL_TRACES_SAMPLER_ARG="1.0"
~~~

Notes:

- This is a **staging configuration co-located with an OTLP receiver** at `127.0.0.1:4318`. When the Collector sits on another host/container, use an internal routable endpoint with appropriate auth/TLS.
- `http/protobuf` over OTLP uses port `4318` by convention; OTLP gRPC uses `4317`. **Never** configure gRPC protocol while targeting an HTTP receiver on `4318`.
- With `OTEL_EXPORTER_OTLP_ENDPOINT` set to the HTTP/protobuf base URL, the exporter appends `/v1/traces` for traces. If setting `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` explicitly, include `/v1/traces`.
- Setting `OTEL_METRICS_EXPORTER` and `OTEL_LOGS_EXPORTER` to `none` isolates trace experiments; it does not mean production skips metrics/logs.
- 100% sampling suits staging or brief budgeted windows. Production high-volume traffic requires lower sampling rates or conditional tail sampling.
- If Tomcat runs under systemd, Windows Service, Docker, or Kubernetes, `setenv.sh` may **not be sourced**. Place `-javaagent`/JVM flags and environment variables in the service manager launching the JVM.

Never put real OTLP API keys into examples, CLI commands, or public environment dumps. Across networks, protect Collector connections with TLS/mTLS, credentials, and ACLs.

### 7.4. Verifying the agent loaded

Do not assume it loaded just because the JAR sits on disk. Verify:

1. Startup JVM arguments of the **live Tomcat process** include `-javaagent` with the right path.
2. OTel agent startup logs confirm initialization with no instrumentation errors.
3. Requests to `/orders` produce spans with `service.name=orders-service`.
4. The Collector receives trace requests without pipeline/exporter errors.
5. The trace backend displays traces and spans under the right environment and node.

When one instance hosts multiple WARs, all share the JVM's `service.name`. To separate WARs, use suitable resource metadata or isolate JVMs/Collector routing by design; never mutate `service.name` dynamically per request in ways that create fake services or break telemetry correlation.

### 7.5. Avoid multiple agents instrumenting the same library

Running the OTel Java agent alongside a commercial APM agent or framework tracing module can create duplicate spans or instrumentation conflicts. Audit loaded agents, check compatibility, and disable overlapping instrumentation explicitly.

Never assume two `SERVER` spans mean double actual latency; they often represent nested/overlapping spans wrapping the same request. Fix instrumentation sources before building dashboards.

## 8. OTLP Collector and telemetry pipeline

The Collector ingests data via receivers, transforms via processors, and forwards via exporters. It handles batching, memory limiting, filtering, sampling, and routing—yet cannot replace placing spans accurately inside the application.

### 8.1. Minimal config for co-located staging tests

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
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

This illustrates common Collector structure: an OTLP HTTP receiver on localhost and a `debug` exporter printing to Collector logs. It is **not production configuration**: it lacks TLS/auth, durable backend storage, retention, memory limiters, secure transport, and data sanitization. The `debug` exporter can leak span details into logs, so use it only with synthetic non-sensitive traffic and disable it afterward.

Production typically sends OTLP gRPC/HTTP over TLS/mTLS from apps to Collectors, enforces memory/batch processors, and exports over secured channels to the trace backend. Multi-Collector setups must also plan trace-aware routing for tail sampling and storage budgets.

### 8.2. Tracing failure hops step by step

~~~text
Tomcat Java agent
  -> OTLP exporter config
  -> DNS / TCP / TLS
  -> Collector receiver 4318 or 4317
  -> Collector processors
  -> Collector exporter
  -> Trace backend ingestion
  -> Trace UI search
~~~

If traces do not show up in the UI, do not automatically assume the Tomcat agent broke. Data could be dropped by sampling, Collector, exporter, backend retention, or you may be searching the wrong `service.name`, environment, or time window.

### 8.3. Trace storage and clock skew

Spans record start/end timestamps from the host where they are instrumented. Significant clock drift between nodes makes trace viewers render confusing timelines or child spans appearing “outside” parents. Synchronize NTP/clocks across Tomcat, proxies, services, and backends; distinguish clock skew from async spans properly connected via links rather than parent relationships.

Never use trace IDs as a substitute for accurate timestamps or business sequencing.

## 9. Adding manual spans for business logic

Auto-instrumentation does not understand domain operation names like `reserveInventory`, `validatePaymentPolicy`, or `calculateDiscount`. These are ideal candidates for `SpanKind.INTERNAL`.

### 9.1. Java OTel API example

~~~java
package com.example.orders;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderCalculator {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("com.example.orders");

    public long subtotalInCents(long unitPrice, int quantity) {
        Span span = TRACER.spanBuilder("OrderCalculator.subtotal")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope ignored = span.makeCurrent()) {
            span.setAttribute("order.operation", "subtotal");
            span.setAttribute("order.quantity_band",
                    quantity <= 10 ? "small" : "large");

            return Math.multiplyExact(unitPrice, quantity);
        } catch (RuntimeException e) {
            span.recordException(e);
            span.setStatus(StatusCode.ERROR);
            throw e;
        } finally {
            span.end();
        }
    }
}
~~~

Notes:

- `getTracer` takes an instrumentation scope name, not `service.name`. `service.name` belongs in resource configuration.
- By default, a span uses `Context.current()` as its parent. Called inside an instrumented Servlet request, this `INTERNAL` span becomes a child of the active span if context propagation works.
- `makeCurrent()` binds the span to the thread's current context within the scope; `Scope.close()` restores the previous context. Always close `Scope` via `try-with-resources`.
- `span.end()` must run whether the method returns normally or throws. Never end early before the operation finishes.
- Illustrative attributes avoid putting raw quantities or order IDs into trace-derived labels/metrics. Weigh privacy, cardinality, and use cases before recording raw numbers.
- `Math.multiplyExact` can throw `ArithmeticException`; catching `RuntimeException` demonstrates `recordException` and rethrowing cleanly without swallowing errors.

This code requires an OpenTelemetry API dependency matching runtime, while the SDK and exporter are configured by the Java agent or chosen setup. Without an SDK/agent, the OTel API operates in no-op mode and emits no spans.

### 9.2. When to create a span vs. just adding an event

| Situation | Reasonable choice |
|---|---|
| Significant business method needing duration tracking | `INTERNAL` span |
| Small state transition inside an already-spanned operation | Span event |
| Categorical value explaining behavior | Low-cardinality span attribute |
| Exception/error inside an operation | `recordException` and status per semantics |
| Detailed technical logs | Structured logs correlated by trace/span IDs |
| Timers / request counts / pool occupancy | Metrics instead of a span per reading |

Never spawn 1,000 child spans inside a tiny tight loop over a 1,000-item batch; overhead and trace size outweigh diagnostic value.

### 9.3. Span status and HTTP status are not identical

OpenTelemetry HTTP semantic conventions distinguish `SERVER` and `CLIENT` spans: an HTTP 404 is normally not marked `ERROR` on a `SERVER` span, whereas on a `CLIENT` span it may be treated as an error depending on context. HTTP 5xx is usually an error, alongside connection failures or cancellations.

Do not force `ERROR` status on every span for all 4xx codes; e.g., a 404 from an existence check can be normal business behavior.

## 10. Servlet Filter instrumentation: useful yet error-prone

Servlet Filters sit on the request path before Servlets/controllers, making them convenient for auth, request validation, routing, or shared logic. However, Filters run across multiple dispatch types (`REQUEST`, `FORWARD`, `INCLUDE`, `ASYNC`, `ERROR`) and can execute more than once per request.

### 10.1. If a Java agent is active, prefer enriching the existing span

For requests already carrying a `SERVER` span, a Filter can attach events/attributes to the current span:

~~~java
import io.opentelemetry.api.trace.Span;

// Inside a Tomcat-executed Filter, after validation completes.
Span.current().addEvent("security.request.validation.completed");
Span.current().setAttribute("security.validation.result", "accepted");
~~~

This avoids creating an extra server span. However, if no recording span exists or the Filter runs before the agent establishes current context, calls become no-ops. Test relative ordering between Filters and auto-instrumentation on your target runtime.

### 10.2. Filter for synchronous requests only (learning example)

~~~java
package com.example.orders.web;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import java.io.IOException;

@WebFilter(urlPatterns = "/sync/*")
public final class SynchronousValidationFilter implements Filter {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("com.example.orders.web");

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        Span span = TRACER.spanBuilder("request.validation")
                .startSpan();
        try (Scope scope = span.makeCurrent()) {
            chain.doFilter(request, response);
        } catch (IOException | ServletException | RuntimeException e) {
            span.recordException(e);
            span.setStatus(StatusCode.ERROR);
            throw e;
        } finally {
            span.end();
        }
    }
}
~~~

This example is restricted to synchronous servlets under `/sync/*` to illustrate lifecycle. If downstream calls `AsyncContext.startAsync()` or triggers async dispatch, the Filter can return **before** the response actually completes. In that case, `span.end()` in `finally` measures only the synchronous dispatch, not the entire request.

Never copy that Filter into production to measure end-to-end HTTP `SERVER` latency where async requests exist. Async requires an `AsyncListener` guaranteeing the span ends exactly once across `onComplete`/`onTimeout`/`onError`, handling `onStartAsync` re-registration, or relying on instrumentation built for Servlet async. Prefer auto-instrumentation unless manual control is genuinely required to avoid lifecycle bugs.

### 10.3. Pitfalls when Filters execute multiple times

- Forwarding to a JSP can invoke multiple Filter mappings.
- `ERROR` dispatches after exceptions create extra execution passes.
- Async dispatches re-enter the chain and duplicate spans if dispatch types are unchecked.
- Filter ordering determines whether a current span is already active.
- Handlers may write responses directly, so final status/headers may only settle after `chain.doFilter` returns.

Distinguish a Filter measuring one processing segment from the overall request server span. Test with forwards, async, `ERROR` dispatches, and your actual framework filter chain before trusting timings for latency SLOs.

## 11. Outbound HTTP clients: where trace context must propagate

Suppose `OrderService` calls `pricing-service` using Java `HttpClient`, OkHttp, Apache HttpClient, or an HTTP framework. If the agent/library instruments that client, it automatically creates a `CLIENT` span and injects `traceparent`/`tracestate`.

### 11.1. Standard span hierarchy

~~~text
orders-service: SERVER  GET /orders/{id}
  orders-service: INTERNAL OrderService.load
    orders-service: CLIENT GET /pricing/{sku}
      pricing-service: SERVER GET /pricing/{sku}
~~~

`orders`'s `CLIENT` span and `pricing`'s `SERVER` span are two distinct spans: one measures the outbound call from the caller, the other measures server-side handling on the receiver. Because of networking, serialization, and scheduling, their durations will not match exactly.

### 11.2. Never manually inject headers if the agent already handles it

If the HTTP client is already auto-instrumented, manually adding another `CLIENT` span and injecting `traceparent` creates duplicate spans or skewed parent chains. Send a test request first and confirm the trace viewer shows:

1. One inbound `SERVER` span in `orders-service`.
2. One outbound `CLIENT` span properly parented underneath.
3. One matching inbound `SERVER` span in `pricing-service` sharing the same trace ID.

Add manual propagation only for unsupported libraries or custom protocols. When calling systems outside your trust boundary, review whether trace headers should be sent or stripped/reset for security.

### 11.3. HTTP client times you cannot isolate from one span alone

A `CLIENT` span can be long because of:

- Waiting in the HTTP client's connection pool.
- DNS resolution or TCP connect.
- TLS handshake/hostname verification.
- Network latency.
- Proxy retransmissions/retries.
- Slow downstream server processing.
- Reading large response bodies or stream backpressure.

To assign root cause accurately, combine the `CLIENT` span, downstream `SERVER` span, HTTP client metrics, proxy timings, and logs. Never blame the entire `CLIENT–SERVER` gap on “network lag”.

## 12. JDBC, JNDI DataSource, and database boundaries

In Tomcat, a `DataSource` is commonly declared as a Context `Resource` and fetched via JNDI, such as `java:comp/env/jdbc/OrdersDB`. That is **naming/pooling infrastructure**; a successful lookup does not mean SQL ran.

~~~mermaid
flowchart TD
    A["Servlet / Service"]
    B["JNDI lookup DataSource"]
    C["DataSource.getConnection"]
    P["JDBC pool acquisition/wait"]
    Q["PreparedStatement.execute"]
    D["Database network/server"]
    A --> B --> C --> P --> Q --> D
~~~

### 12.1. Where to instrument

| Point | What to collect | Characteristics |
|---|---|---|
| JNDI lookup | Naming errors, factory/binding mismatches | Usually no per-request span needed if looked up once at init |
| `getConnection()` | Borrow wait duration, timeouts, active/idle/waiters | Crucial when connection pools saturate |
| SQL execution | DB operation, target, latency, exceptions | Often auto-instrumented by JDBC agent |
| Commit/rollback | Transaction duration and errors when needed | Avoid spamming excessive spans |
| DB server | Query execution, locks, CPU, slow queries | Collected via DB telemetry, not visible from JDBC spans alone |

Never conflate connection wait time with SQL processing. A 15 ms SQL `CLIENT` span can sit inside the same request as an 800 ms pool wait.

### 12.2. Using JMX/metrics to supplement traces

Tomcat DBCP 2, Tomcat JDBC Pool, and framework pools expose different ObjectNames and metrics. Identify the exact implementation before collecting active, idle, waiters, `maxTotal`, and wait times.

When traces show fast DB `CLIENT` spans yet slow end-to-end requests, inspect pool waits, Servlet busy threads, GC, and outbound HTTP calls.

### 12.3. Securing SQL statements

Never record SQL statements containing PII literals, prepared-statement bind parameters, connection strings with passwords, or raw DB errors as open span attributes. OTel database semantic conventions evolve across versions; choose stable, verified fields for your instrumentation version and enable SQL sanitization.

Most systems do not need a span for every `DataSource` lookup or every `ResultSet.next()`. Start at SQL execution and critical pool acquisition boundaries, adding detail only when evidence justifies it.

## 13. Executor, CompletableFuture, and thread context

OpenTelemetry `Context` tracks the active span using thread-bound context storage. When code hands work off to another thread, **context is not guaranteed to propagate automatically** unless the library/executor is instrumented or wrapped.

~~~mermaid
flowchart TB
    S["Tomcat request thread: SERVER span"]
    Q["Submit async task to Executor"]
    T["Worker thread executes task"]
    H["Outbound HTTP client"]
    S --> Q --> T --> H
    S -.->|"Must capture/restore context"| T
~~~

Without context propagation:

~~~text
Trace A: GET /orders/{id}         (Tomcat)
Trace B: HTTP GET pricing        (worker thread)
~~~

These split into two disconnected traces even though both belong to the same business request. Context was lost across the Executor submission queue.

### 13.1. Using `Context.taskWrapping`

The OpenTelemetry Java Context API provides a wrapper propagating current context captured at submission time:

~~~java
import io.opentelemetry.context.Context;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;

public final class AsyncPriceLookup {
    private final Executor wrappedExecutor;

    public AsyncPriceLookup(ExecutorService sharedExecutor) {
        this.wrappedExecutor = Context.taskWrapping(sharedExecutor);
    }

    public CompletableFuture<String> loadPriceAsync(String sku) {
        // Captures current context at task submission.
        return CompletableFuture.supplyAsync(() -> {
            // HTTP/JDBC child spans here inherit intended context
            // if supported instrumentation is present.
            return "price-for-" + sku; // Placeholder only.
        }, wrappedExecutor);
    }
}
~~~

`sharedExecutor` must have its lifecycle managed by the application or container. Never spawn unbounded `ExecutorService` instances per request; on WAR undeploy, shut down app-owned executors cleanly to avoid retaining old classloaders.

`taskWrapping` wraps submitted tasks; it does not fix libraries managing custom threads internally, does not guarantee every `CompletableFuture` continuation running on a different executor keeps context, and does not create business spans by itself. Verify actual async paths in traces.

### 13.2. Capturing context explicitly when needed

~~~java
import io.opentelemetry.context.Context;
import java.util.concurrent.Executor;

public final class ContextTask {
    public static void submit(Executor executor, Runnable work) {
        Context captured = Context.current();
        executor.execute(captured.wrap(work));
    }
}
~~~

`Context.current()` must be captured **before leaving the request thread**. `captured.wrap(work)` activates the context only while `Runnable` executes, then restores the prior context. Never leave a `Scope` open across threads or store `Scope` in static fields.

### 13.3. Task queue wait is its own duration

If a request submits a task that waits 2 seconds before an executor runs it:

~~~text
submit at 10:00:00.000
task starts at 10:00:02.000
task runs 100 ms
~~~

A span started only inside the task body measures 100 ms and **misses** the 2-second queue wait. To diagnose thread starvation, instrument queueing delay or collect Executor queue depth/saturation metrics.

Do not artificially keep the parent `SERVER` span open indefinitely if work runs after the HTTP response was already sent. For fire-and-forget work, consider a new span with a span link back to the initiating request context to model async causality accurately without fabricating synchronous duration.

## 14. Jakarta Servlet async: where does the span end?

Servlet 6 offers `AsyncContext` and `AsyncListener` for asynchronous request handling. Once a Servlet calls `startAsync`, the request thread can return to the Tomcat pool while async processing continues.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat thread
    participant W as Async worker
    C->>T: HTTP GET /reports
    T->>T: AsyncContext.startAsync()
    T-->>T: Request thread returns to pool
    T->>W: Start background processing
    W-->>T: Set response then complete()
    T-->>C: HTTP response
~~~

### 14.1. Never end the HTTP SERVER span when the Filter returns early

A Filter measuring:

~~~java
long start = System.nanoTime();
chain.doFilter(request, response);
long elapsed = System.nanoTime() - start;
~~~

on an async request measures only the synchronous dispatch, missing background async work and response completion.

To span the entire HTTP request, instrumentation must integrate with the `AsyncContext` lifecycle: completion, timeout, errors, and re-dispatch. The OpenTelemetry Java agent's Servlet instrumentation is usually safer than hand-rolling this state machine in every app.

### 14.2. `AsyncListener` requires careful management

When instrumenting the lifecycle manually:

- Register the `AsyncListener` properly right after `startAsync`.
- End the span **exactly once** when the request finishes, usually in `onComplete`; handle `onTimeout`/`onError` while guarding against double-ending if `onComplete` also fires.
- In `onStartAsync`, re-register the listener when starting a new async cycle.
- Propagate `Context` to worker threads; `AsyncListener` tracks lifecycle, not automatic thread context switching.
- Release request/response/`Scope` references promptly to prevent leaks.

Never ship an untested `AsyncListener` to production without testing timeouts, client disconnects, async dispatches, `ERROR` dispatches, and container shutdown. A span that “forgets to end” leaks memory or never exports.

### 14.3. HTTP timeout vs. still-running business task

When a client/proxy times out and the HTTP response ends, background work may continue. Traces should represent this honestly:

1. The `SERVER` span ends when the HTTP operation ends per instrumentation semantics.
2. Background processing uses its own span or span link if it outlives the request.

Do not stretch a synchronous child span over detached background work as if the client connection stayed open. Span links better represent detached async execution.

## 15. Messaging: producer, consumer, and context across queues

When `OrderService` publishes a message to Kafka/RabbitMQ or another queue, the consumer may run in a separate process seconds or minutes later. Without synchronous HTTP headers to carry `traceparent`, propagation metadata must be injected into **message headers** or an equivalent carrier.

~~~mermaid
flowchart LR
    H["HTTP request /orders"]
    P["Producer span"]
    Q["Broker / queue"]
    C["Consumer span"]
    D["Database"]
    H --> P --> Q --> C --> D
    P -.->|"Trace context in headers"| C
~~~

### 15.1. When to use parent vs. link

- When one message directly triggers one consumer operation, the producer/creation context can act as parent for the consumer span per applicable semantic conventions.
- For batches of many messages, multiple upstream causes, delayed jobs, or fan-in, **span links** let the consumer reference multiple contexts without pretending there was a single parent.
- For retries/replays, distinguish attempt and original message relationships explicitly rather than arbitrarily cloning trace IDs and distorting trace trees.

Never create one giant span covering the entire queue dwell time across hours from publish to consume. Use producer/consumer/processing spans paired with queue latency metrics.

### 15.2. Example inject/extract on message headers

Helper working with a `Map` header carrier, illustrating the OpenTelemetry `TextMapPropagator` API:

~~~java
package com.example.orders.trace;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.Map;

public final class TraceHeaders {
    private TraceHeaders() { }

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

    public static void inject(Map<String, String> headers) {
        GlobalOpenTelemetry.getPropagators()
                .getTextMapPropagator()
                .inject(Context.current(), headers, SETTER);
    }

    public static Context extract(Map<String, String> headers) {
        return GlobalOpenTelemetry.getPropagators()
                .getTextMapPropagator()
                .extract(Context.root(), headers, GETTER);
    }
}
~~~

Producer call-site snippet:

~~~java
Span producer = tracer.spanBuilder("order-event publish")
        .setSpanKind(SpanKind.PRODUCER)
        .startSpan();
try (Scope scope = producer.makeCurrent()) {
    Map<String, String> headers = new HashMap<>();
    TraceHeaders.inject(headers);
    // brokerClient.publish(payload, headers) using your real client API.
} finally {
    producer.end();
}
~~~

Consumer call-site snippet:

~~~java
Context incoming = TraceHeaders.extract(headers);
Span consumer = tracer.spanBuilder("order-event process")
        .setParent(incoming)
        .setSpanKind(SpanKind.CONSUMER)
        .startSpan();
try (Scope scope = consumer.makeCurrent()) {
    // Business processing, idempotency, and database work.
} catch (RuntimeException e) {
    consumer.recordException(e);
    consumer.setStatus(StatusCode.ERROR);
    throw e;
} finally {
    consumer.end();
}
~~~

These two snippets show call-site statements assuming OTel API imports, `Map`, `HashMap`, `Tracer`, `Span`, and `TraceHeaders` are present. They are not a complete broker client app. When a Kafka/RabbitMQ library already has auto-instrumentation, **never manually inject/extract redundantly** without verifying live behavior. Many brokers use binary headers or key types other than `Map<String,String>`, requiring a matching carrier adapter.

### 15.3. Never forward arbitrary baggage across queues

W3C `traceparent`/`tracestate` suffice for trace linking; use Baggage only with clear intent and key allowlists. Before publishing messages to partner-managed queues, decide whether internal correlation headers should be stripped at the trust boundary.

## 16. WebSocket: tracing handshake vs. message processing

Tomcat WebSockets begin with an HTTP Upgrade. One HTTP `SERVER` span for the handshake does not describe every message exchanged later over a connection lasting hours.

### 16.1. Never hold one span for the entire connection lifetime

Do not design a single span from `@OnOpen` to `@OnClose` across tens of thousands of WebSocket connections just to track a “session”. Multi-hour open spans accumulate state, burn memory, and break cleanly when nodes die without receiving `Close`.

Preferred design:

- Span the HTTP Upgrade handshake when needed.
- Use metrics for WebSocket active connections, heartbeats, send queues, and close codes.
- Create short spans for **critical message processing**, per operation or batch.
- Carry controlled correlation/trace context inside message envelopes if linking to upstream requests.
- Use span links when messages stem from multiple async triggers.

### 16.2. WebSocket messages do not carry HTTP headers automatically

After Upgrade, messages lack per-message HTTP headers. To trace from a client WebSocket message into backend services, your application protocol must carry sanitized correlation/trace context inside an agreed message envelope or metadata field.

Never mistake `JSESSIONID`, WebSocket session IDs, or close codes for `traceparent`. When untrusted clients supply trace context, apply the same trust-boundary sanitization as HTTP headers.

### 16.3. Measure message processing, not socket duration

~~~text
WebSocket message "confirm-order" processing: 80 ms
  OrderService.validate: 12 ms
  JDBC UPDATE: 36 ms
  Kafka PRODUCER publish: 14 ms
~~~

The connection lives 2 hours while each message processing span covers only its operation. Socket duration, heartbeat RTT, send queue depth, and reconnect counts belong in metrics rather than one gigantic trace.

## 17. Tomcat Valve, Listener, and JMX: when NOT to create spans

Tomcat exposes the Catalina Pipeline and Valves at container scope, unlike Servlet Filters scoped to a web application. A Valve sees requests outside/before parts of the Filter chain and can affect multiple Contexts.

### 17.1. Valves are powerful but carry a large blast radius

A custom tracing Valve can make sense when measuring container-specific operations missed by agents. However:

- You must understand Valve lifecycles and Engine/Host/Context placement.
- You risk emitting a duplicate `SERVER` span on the same HTTP request.
- You must handle async/`ERROR` dispatches, exceptions, and client disconnects.
- Valves at Host/Engine affect every deployed WAR.
- Internal Catalina APIs can change across Tomcat upgrades.

Before writing a custom Valve, evaluate existing Java agents, access logs, `RemoteIpValve`, and Servlet instrumentation.

### 17.2. `ServletContextListener` and container startup

Deployment, reload, shutdown, JNDI initialization, and classloader errors are primarily **lifecycle events**, not child operations of a user request.

Emit these as structured logs/events/metrics. If a distributed deployment pipeline spans services, trace the pipeline itself rather than attaching startup events to the nearest HTTP request.

### 17.3. JMX metrics supplement tracing

Common Tomcat MBeans:

~~~text
Catalina:type=ThreadPool,*
Catalina:type=GlobalRequestProcessor,*
Catalina:type=Manager,*
java.lang:type=Memory
java.lang:type=GarbageCollector,*
~~~

They track busy threads, request counters, session counts, heap, and GC; **MBeans do not model per-request parent/child chains**. When traces highlight a slow endpoint, use JMX to confirm thread/pool saturation and inspect access logs/proxies for unsampled requests.

### 17.4. `AccessLogValve` and trace/log correlation

Tomcat `AccessLogValve` can log HTTP headers or request attributes via patterns, yet should never log raw `tracestate`, baggage, or sensitive headers. To make access logs searchable by trace ID, extract the ID safely from verified tracing context with length/format validation.

Never trust raw `traceparent` headers sent by Internet clients directly into privileged logs; a trace ID is a correlation marker, not proof of origin.

## 18. Semantic conventions and unified data model

OpenTelemetry publishes semantic conventions for HTTP, RPC, databases, messaging, exceptions, and resources. Older and newer instrumentation versions may emit **different attribute names**; verify real output and version docs before building dashboards.

### 18.1. Common HTTP fields

| Modern attribute | Meaning | Notes |
|---|---|---|
| `http.request.method` | HTTP method | `GET`, `POST`, `PATCH`... |
| `http.response.status_code` | HTTP status code | Not every 4xx means `SERVER` error |
| `http.route` | Matched route template, e.g., `/orders/{id}` | Prefer low cardinality; set only when route is known |
| `url.path` | Raw request path | May contain sensitive IDs; sanitize |
| `url.scheme` | Effective scheme per trusted request/proxy | `http`/`https` |
| `server.address` / `server.port` | Server destination or host/port | Account for proxy topology |
| `network.protocol.version` | Network protocol version | `1.1`, `2` per representation |
| `error.type` | Low-cardinality error category | Never print full exception messages/secrets |

Example HTTP server span names:

~~~text
GET /orders/{id}
POST /orders
GET /health
~~~

Never name spans `GET /orders/7f2a...` or `GET /orders?token=...`, which cause high cardinality and leak PII/secrets. When the framework lacks a route template, keep a generic name like `GET` instead of falling back to raw URI paths.

### 18.2. Planning semantic convention migrations

Older deployments may emit `http.method`, `http.status_code`, or `http.url`, while newer deployments emit `http.request.method`, `http.response.status_code`, `url.full`, or `url.path`. Never update dashboards blindly without inspecting live data across all nodes/agents.

When upgrading versions:

1. Inventory exporter/agent/instrumentation versions and actual emitted attributes.
2. Build backwards-compatible staging dashboards/queries for the transition window.
3. Roll changes out to one service or node group first.
4. Compare span cardinality, span counts, query hit rates, and latency.
5. Retire legacy fields on schedule instead of keeping duplicate attributes forever.

### 18.3. Service identity is a resource, not a span name

~~~text
service.name = orders-service
service.namespace = commerce
deployment.environment.name = staging
service.version = 2026.11.28
~~~

These are illustrative resource-level attributes. `service.instance.id` should identify instances consistently without exposing sensitive details. Multiple WARs in one JVM sharing one Java agent may share resource identity; if strict service separation is needed, isolate processes or use matching instrumentation architecture.

## 19. Sampling and observability costs

At 20,000 requests/second, exporting every span of every request generates massive network traffic, CPU, memory, and trace storage costs. Sampling decides which traces are kept/recorded/exported, and must align with debugging goals, privacy, and observability SLAs.

### 19.1. Head sampling

Head sampling decides at the start of a trace/span using available attributes and trace context, e.g.:

~~~sh
export OTEL_TRACES_SAMPLER="parentbased_traceidratio"
export OTEL_TRACES_SAMPLER_ARG="0.05"
~~~

These variables **illustrate** a policy sampling a small fraction at new roots while respecting parent decisions; they do not guarantee exact 5% retention across every request type. Incoming sampled flags, SDK/Collector policies, and distributed paths affect outcomes.

Pros: drops unneeded spans early, saving recording/export overhead. Con: cannot know upfront whether a request will fail or time out, so rare failing traces can be dropped before completion.

### 19.2. Tail sampling

Tail sampling selects traces after inspecting completed spans or outcome signals—for example, keeping error traces, high-duration traces, and a small fraction of healthy traces.

Pros: retains slow/failing traces valuable for investigation. Trade-offs:

- Collectors must buffer spans until the trace completes/decides.
- Memory consumption and buffering latency increase.
- Multi-Collector deployments require trace-aware routing so all spans of a trace hit the same sampler instance.
- Tail samplers cannot recover spans already dropped by upstream SDK head sampling.

Never set aggressive low head sampling assuming Collector tail sampling will still capture every error trace. Design sampling holistically from SDK to backend.

### 19.3. Sampling does not erase errors from metrics

Traces are commonly sampled to control volume, while request count, duration, and error-ratio metrics measure full populations via dedicated instrumentation. Never treat exported error trace counts as total HTTP 500s without proper statistical weighting and definitions.

### 19.4. Security at the sampling boundary

External clients can supply arbitrary `traceparent` sampled flags. Never let attackers force massive trace ingestion simply by flooding requests with `sampled=1`. Apply rate limits, trust boundaries, and dedicated sampling policies for unauthenticated Internet traffic.

Never let trace sampling decisions alter authentication, authorization, transaction semantics, or response behavior.

## 20. Security and privacy when instrumenting

Traces aggregate richer context than isolated logs because a single trace stitches services together and can reveal topology, database names, and user behavior. Treat the tracing pipeline as a sensitive data channel.

### 20.1. Data to avoid collecting by default

- `Authorization`, `Cookie`, `Set-Cookie`, API keys, OAuth access/refresh tokens, session IDs, passwords.
- Full request/response bodies containing PII, payment payloads, or confidential business data.
- URL query strings containing secrets or customer info.
- SQL statements with literal values or prepared-statement bind parameters containing personal data.
- Headers carrying unauthorized identifying metadata.
- Exception messages/causes exposing full JDBC URLs, credentials, or sensitive file paths.
- Baggage containing emails, phone numbers, personal IDs, or tenant secrets.

### 20.2. Sanitize close to the source

Do not wait until data reaches the trace backend to scrub sensitive fields after the agent already shipped them across the network. Enforce attribute/header allowlists, length caps, query-string scrubbing, SQL sanitization, and Collector filters as defense in depth.

Collectors can drop attributes/spans, yet sensitive data written to Java agent debug logs or sent over unencrypted channels leaks before Collector processing.

### 20.3. Preventing high cardinality

| Data | Avoid | Prefer |
|---|---|---|
| URL | `/orders/20261128-ALICE-458` | `/orders/{id}` |
| User | `user.email=user@example.com` | Auth tier or aggregated access outcome |
| SQL | Full statement with literals | DB operation/type, sanitized normalized statement |
| Queue | Message UUID as span name | `message.operation=process` |
| Exception | Exception message as metric label | `error.type=TimeoutException` |
| Environment | Ephemeral pod hostname as `service.name` | Stable `service.name`, separate instance metadata |

High cardinality breaks dashboard grouping and inflates storage costs; for PII, it also creates privacy violations, not merely performance overhead.

### 20.4. TLS/mTLS and securing endpoints

Across hosts/clusters, send OTLP over HTTPS or gRPC TLS and verify certificates/truststores. Enforce mTLS or token auth for service-to-collector ingestion per organizational policy. Never embed API keys in JVM command lines, debug logs, or public docs.

Restrict which sources can emit traces, who can query the backend, retention windows, and deletion policies. Never expose Collector/debug UIs publicly when they hold internal telemetry.

### 20.5. Trace IDs are correlation markers, not access tokens

Trace IDs appear in logs, links, and support tickets. Knowing a trace ID does not prove data ownership. The backend trace UI must still enforce RBAC, tenant isolation, and span permissions—never treat knowing a trace ID as authorization to read an entire trace.

## 21. Logs + traces + metrics: triaging together

The three signals should connect through controlled links:

~~~mermaid
flowchart LR
    M["Metric: p95 / error rate / busy threads"]
    T["Trace: trace_id / span_id / critical path"]
    L["Log: exception + correlation"]
    M -->|"Anomaly / exemplar"| T
    T -->|"trace_id / span_id"| L
    L -->|"service/time window"| M
~~~

### 21.1. Linking logs via trace ID

With a logging framework supporting OTel context injection, a log record during a request can include:

~~~text
2026-11-28T10:00:00Z
service=orders-service
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
level=ERROR
message="downstream request timed out"
~~~

Take trace and span IDs from the active `SpanContext` via supported integrations—**never generate random UUIDs and label them `trace_id`**. Whether the OTel agent populates MDC keys or `LogRecord` context automatically depends on the logging library and instrumentation version; configure log layouts explicitly and verify live output.

Never dump raw `traceparent`, Baggage, or HTTP headers into logs just for lookup. Trace/span IDs also must never carry credentials or tenant identities.

### 21.2. Metrics remain the quantitative source of truth

If HTTP tracing samples only 5%, counting exported spans dramatically undercounts total requests. Use HTTP metrics, Catalina `GlobalRequestProcessor` counters, proxy access logs, or dedicated metrics for totals, and traces to dissect critical paths.

### 21.3. Exemplars and jumping from p99 to traces

Some metrics pipelines support exemplars: attaching a representative trace/span context to a histogram sample so operators can jump straight from a p99 latency spike to an example trace. Support depends on SDK, backend, histogram/exemplar config, and sampling—do not assume every dashboard has exemplars out of the box.

### 21.4. Log timestamps vs. span timing

Log statements may fire after an exception unwinds; span start/end bound the operation; access logs often flush after response completion. Account for timezones, clock sync, and measurement points rather than assuming timestamps align identically.

## 22. Troubleshooting missing or broken traces

| Symptom | Primary suspects | How to verify |
|---|---|---|
| Zero spans in backend | Agent not loaded, bad exporter, Collector/backend error, or sampling drop | JVM args, agent startup logs, OTLP endpoint, pipeline |
| Agent loads yet only JVM metrics/logs appear | Traces exporter/sampler disabled or unsupported auto-instrumentation | Check `OTEL_TRACES_EXPORTER`, instrumentation version |
| Orders has traces yet pricing starts a new trace | HTTP client failed to inject or server failed to extract | Inspect outgoing/incoming `traceparent` in staging |
| Same trace ID yet wrong parent-child | Double instrumentation, context overwritten, or wrong manual parent | Inspect IDs and `Scope` ordering |
| Business methods missing | No manual instrumentation, API in no-op, or sampler drop | `TracerProvider`/agent, sampling, manual spans |
| Servlet async span ends too early | Ended in Filter `finally` before `AsyncContext.complete` | Test async lifecycle |
| Leaked or late-ending spans | Missing `span.end()`, `Scope` kept open across callbacks | Audit `try`/`finally` and edge cases |
| Executor child spans turn into roots | Lost `Context` across submission/callback | `taskWrapping`/`captured.wrap`, test continuations |
| Queue consumer starts a new trace | Producer failed to inject or carrier failed to read | Broker header adapter, propagator config |
| Excessive/duplicate `SERVER` spans | Agent + Filter/Valve/framework all creating `SERVER` spans | Audit instrumentation layers |
| Span names contain order IDs | Raw URL/ID used instead of route template | Sanitization and span naming |
| Collector receives OTLP yet UI stays empty | Pipeline/exporter/backend/retention issue | Collector metrics and backend ingest |
| OTLP HTTP returns 404 | Wrong path/protocol/port | `http/protobuf` 4318 `/v1/traces` vs. gRPC 4317 |
| OTLP TLS handshake error | CA, hostname, mTLS, or proxy mismatch | Trust material and collector certificate |
| Traces drop intermittently | Sampling, buffer drops, exporter timeouts, backend limits | SDK/Collector drop metrics |
| `SERVER` span shorter than client latency | Proxy queue, DNS/TCP/TLS before Servlet, streaming | Proxy timings, access logs, Connector |
| DB query span fast, HTTP slow | Pool wait or outbound calls | Pool metrics, pool-wait spans |
| Spans render backwards in time | Clock skew or async modeling | NTP, timestamps, task scheduling |
| Logs lack `trace_id` | Logging MDC disabled or logged outside scope | Log framework, current span, async propagation |
| Production logs into staging | Wrong resource metadata | Live JVM env/agent config |
| Multiple WARs show as one service in UI | JVM-wide `service.name` | Consider isolating JVMs or resource strategy |

### 22.1. Debugging in order

1. Confirm requests actually hit the target Tomcat instance/Context.
2. Confirm the agent JAR loaded into the JVM without errors.
3. Confirm a `SERVER` span emits for a simple test request.
4. Confirm the sampler records traces.
5. Check `service.name`, environment, time range, and backend filters.
6. Check OTLP protocol, endpoint, Collector receiver/exporter, TLS, and ACLs.
7. If traces exist yet break mid-flight, locate the first boundary dropping the trace ID.
8. Check library instrumentation support and propagation at that boundary.
9. If durations look wrong, inspect start/end points, async lifecycles, and retries.
10. Tune privacy, sampling, and overhead before broad rollout.

### 22.2. Never treat client trace IDs as ground truth

Internet clients can inject arbitrary `traceparent` headers. During triage, verify trusted instrumentation logs and span context alongside source, time, and network records. Matching a user-supplied trace ID does not prove a trace belongs to that user or a legitimate transaction.

## 23. Practical diagnostic case studies

### 23.1. Case A: HTTP 200 yet p99 increases 5x

**Context:** After deployment, `orders-service` returns HTTP 200 yet users wait far longer. p99 jumped from 300 ms to 1,500 ms; Tomcat `GlobalRequestProcessor` `requestCount` climbs normally.

Representative trace:

~~~text
orders-service SERVER GET /orders/{id}:      1500 ms
  OrderService.load:                         1420 ms
    acquire JDBC connection:                1100 ms
    jdbc SELECT:                              90 ms
    pricing-service CLIENT:                  150 ms
~~~

Analysis:

1. SQL execution is fast, whereas acquiring a JDBC connection took most of the time.
2. Inspect pool active/idle/waiters and `maxTotal` on the actual `DataSource` factory.
3. Check for connection leaks, long transactions holding connections, and DB connection limits.
4. Check whether newly deployed nodes/Contexts pushed total cluster pool size over DB limits.
5. Once pool wait disappears, re-measure p99 and error ratio.

Never increase Connector `maxThreads` before knowing the cause. Concurrent requests waiting for connections occupy threads, and raising `maxThreads` worsens pool contention.

### 23.2. Case B: requests succeed yet traces split at pricing-service

**Context:** `orders-service` emits `SERVER` and HTTP `CLIENT` spans, and `pricing-service` emits `SERVER` spans, yet their trace IDs do not match.

Investigation steps:

- Confirm the HTTP client library/version is instrumented by the agent.
- Confirm proxies are not stripping `traceparent`/`tracestate`.
- Check which thread invokes the HTTP client: request thread or worker thread?
- If using `CompletableFuture`, verify `Context` propagates into continuations.
- Verify `pricing-service` supports W3C Trace Context rather than only B3 or proprietary headers.
- Check whether a gateway security policy intentionally resets inbound context.

Never stitch two traces together artificially by copying trace IDs in logs. Fix the exact inject/extract boundary or document an intentional reset at security boundaries.

### 23.3. Case C: Servlet async times out, yet trace shows 10 ms

**Context:** `/reports` calls `AsyncContext.startAsync` and returns the Tomcat request thread. Clients time out after 30 seconds, yet a custom Filter ended the span at 10 ms.

**Cause:** The Filter measured only synchronous dispatch, not async completion.

Remediation:

1. Audit Filter dispatch types and `onStartAsync`/`onComplete`/`onTimeout`/`onError` handling.
2. Use tested Servlet async instrumentation (such as the agent's) or a verified lifecycle listener.
3. Propagate OTel `Context` to the async worker thread.
4. Check timeouts across `AsyncContext`, reverse proxy, HTTP client, and executor.
5. Separate the HTTP `SERVER` span from background tasks continuing after client timeouts.

Never cite 10 ms as proof Tomcat was fast; it was a misplaced instrumentation boundary.

### 23.4. Case D: high proxy latency, yet Tomcat has no matching span

**Context:** Ingress records 2,000 ms upstream time and returns 504, while Tomcat shows no Servlet `SERVER` span for that request.

Possibilities:

- Requests never reached Tomcat due to upstream DNS/TCP/TLS failure.
- Proxy retries or queues consumed time ahead of the Servlet.
- Tomcat Connector accept queue/backlog or worker pool saturation.
- Sampling dropped that `SERVER` span even though the request arrived.
- The agent was not loaded on the specific node the proxy hit.

Inspect access logs, Connector metrics, proxy upstream logs, and agent/exporter health; never fabricate a synthetic `SERVER` span to fill the gap.

### 23.5. Case E: agent upgrade causes span count explosion

**Context:** A new Java agent adds support for another framework or library. Post-rollout, traces show many redundant `INTERNAL` spans and ingestion costs jump while request durations stay unchanged.

Remediation:

1. Compare traces for the same endpoint before/after in staging.
2. Identify which instrumentation scopes/components produce the extra spans (agent, Filter, framework).
3. Check for duplicate `SERVER` spans on single requests or redundant wrapper spans.
4. Adjust instrumentation enable/disable flags per the exact agent version.
5. Evaluate cardinality and telemetry costs before wider rollout.

Do not blindly disable all spans; keep meaningful boundary spans and turn off redundant layers.

### 23.6. Case F: batch worker trace picks the wrong parent

**Context:** A consumer pulls a batch of 50 messages from multiple producers. Code uses the first message's trace context as the parent for the batch-processing span.

**Problem:** A single parent falsely implies all 50 messages shared one upstream cause. For multi-source batches, **span links** model multi-context causality faithfully.

Remediation: create a batch-processing span with span links to each message's context (or sensible grouping), cap link counts to bound overhead, and preserve per-message business idempotency/retry semantics.

### 23.7. Case G: enabling debug exporter leaks data

**Context:** Collector `debug` exporter and verbose agent logs were turned on in production to hunt a 404, writing raw URL query strings and exception messages into server logs.

**Risk:** Telemetry landed in log storage with different retention and broader access permissions than the trace backend.

Remediation:

1. Disable the debug exporter and verbose logging immediately.
2. Assess what data leaked and who accessed those logs.
3. Trigger incident/privacy response procedures if required.
4. Enforce scrubbing/allowlists at both instrumentation source and Collector.
5. Use staging with synthetic data for future debugging.

## 24. Runbook: diagnosing slow multi-service requests

Minimum triage sequence for 5xx or p99 latency incidents:

**Step 1: Define scope.** Confirm service, route template, deployment version, Tomcat instance, onset time, and request volume.

**Step 2: Check aggregate metrics.** HTTP request rates, status counts, p95/p99, Tomcat busy threads, JVM GC, JDBC pool, and proxy upstream timings.

**Step 3: Pick representative traces.** Select slow/error traces matching the time window, sampling policy, and `service.name`. Never conclude from a single trace.

**Step 4: Check trace completeness.** Are inbound `SERVER`, outbound `CLIENT`, and downstream spans linked under the right trace ID/parents?

**Step 5: Isolate the critical path.** Find sequential/overlapping spans driving observed latency; distinguish total elapsed duration from parallel operations.

**Step 6: Inspect timeline gaps.** White space without spans does not mean idle time—it may represent queue waits, connection acquisition, uninstrumented CPU work, or lost context.

**Step 7: Check logs with matching trace/span IDs.** Inspect exceptions, timeouts, retries, and deploy events while avoiding secrets in logs.

**Step 8: Verify untraced layers.** Check Connector backlogs, TLS handshakes, proxies, DNS, DB servers, OS schedulers, or GC using matching telemetry.

**Step 9: Form a measurable hypothesis.** E.g., “pool wait stayed high while `active=maxTotal` for 10 minutes”, instead of “JDBC seems slow”.

**Step 10: Test a small change.** Fix the real cause in staging/canary, keep a rollback plan, and compare metrics/traces before and after.

**Step 11: Verify end-to-end.** Test live ingress requests, trace continuity, status/p99, resource usage, and error rates post-deploy.

**Step 12: Close the incident.** Record root cause, missing instrumentation to add, dashboard/alert gaps, and regression prevention steps.

### 24.1. Low sampling limits trace completeness

If only 1% of traces are recorded, a failing or slow request may not appear in the trace viewer. Triage first with full-coverage metrics and logs, then raise sampling temporarily in a controlled manner in staging/canary or under approved policy.

### 24.2. Never change every limit at once

When latency climbs, never simultaneously bump Tomcat `maxThreads`, JDBC `maxTotal`, HTTP client timeouts, and sampling ratios and call it fixed. Test one hypothesis-driven change at a time; telemetry config itself should be version-controlled and reversible.

## 25. Staging tracing verification plan

### 25.1. Testing a synchronous request

1. Deploy test WAR and agent on staging Tomcat.
2. Call `GET /orders/42` via ingress or an approved endpoint.
3. Search the trace backend for the `SERVER` span under `service.name`.
4. Verify `http.request.method`, `http.route` (if present), `http.response.status_code`, and duration.
5. Verify business order spans nest cleanly inside the server span.
6. If JDBC/outbound HTTP runs, verify matching `CLIENT` spans without duplicates.

### 25.2. Testing W3C `traceparent` end-to-end

You can use a **valid, non-sensitive** `traceparent` header in an authorized test environment:

~~~sh
curl -i \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  https://staging.example.internal/orders/42
~~~

After the request:

- Verify Tomcat parses context and preserves the trace ID per policy.
- Verify downstream `CLIENT` spans preserve the trace ID and logical parent chain.
- Verify whether ingress intentionally restarts trace context by policy.
- Never treat this sample `traceparent` as an auth token or credential.

If no trace appears, check sampling/exporter/backend issues before assuming headers were stripped. Never send real customer requests or sensitive headers outside test environments.

### 25.3. Testing async and thread pools

- Hit endpoints using `CompletableFuture` or `AsyncContext`.
- Verify worker spans still link to parents or carry proper span links.
- Trigger a controlled worker error: verify exception events and error status record cleanly.
- Simulate timeouts and cancellations: verify zero span leaks and no lingering `Scope`s.
- Compare sync vs. async request traces to confirm lifecycle behavior.

### 25.4. Testing downstream failures

In staging, temporarily inject an HTTP client timeout or DB connection failure:

1. Verify HTTP `CLIENT`/DB `CLIENT` spans reflect the error properly.
2. Verify exception logs carry `trace_id`/`span_id` if supported.
3. Verify HTTP response status follows application rules without being altered by tracing interceptors.
4. Verify telemetry exporter outages do not fail HTTP requests by default; confirm best-effort behavior per policy.

### 25.5. Testing Collector unavailability

1. Stop the Collector in staging or block egress in a controlled way.
2. Confirm the application continues serving requests as designed.
3. Watch exporter queue/drop/error logs and CPU/memory.
4. Restore the Collector and verify the pipeline self-recovers.
5. Confirm spans dropped during the outage are never treated as proof transactions failed to run.

Never run prolonged exporter outages in production, which risks memory pressure, log spam, and masked alerts.

### 25.6. Testing multi-node and rolling deployments

Verify across every Tomcat node:

- All nodes run compatible agents with proper `-javaagent` startup flags.
- `service.name`/environment align consistently with policy.
- `service.instance.id` distinguishes instances when needed.
- OTLP endpoints and certificates/permissions work from every node.
- No single node emits traces with an incompatible schema/semantic convention after rollout.
- Trace continuity holds across load balancers and retries.

## 26. Production checklist

1. Defined tracing goals: latency root cause, error diagnosis, business flows, or dependency mapping.
2. Inventoried existing auto-instrumentation before adding manual spans.
3. Every inbound HTTP request creates a sensible `SERVER` span without multi-layer duplicates.
4. Span names are stable, using route templates where known and avoiding IDs/raw SQL.
5. Clear `service.name` and `deployment.environment.name` set at resource level.
6. Java agent verified loaded in the **actual Tomcat JVM**, not merely sitting on disk.
7. Pinned versions, checksums, and rollback plans exist for agents/SDKs/libraries.
8. Tested on live Java 17/21, Tomcat 10.1, and actual WAR dependencies.
9. OTLP protocol and endpoint/port/path match the Collector receiver.
10. Telemetry transport secured with TLS/auth and network ACLs.
11. Collector has capacity planning, batching/limits/exporter monitoring, and retention policies.
12. Head/tail sampling policy accounts for traffic and errors without treating sampled traces as total counts.
13. External inbound trace context is sanitized at trust boundaries.
14. Zero tokens/passwords/cookies/PII/SQL literals placed in span names, attributes, or baggage.
15. SQL sanitization and HTTP query/header capture policies verified.
16. Outbound HTTP client instrumentation injects `traceparent`; downstream extracts it cleanly.
17. Async `Executor`/`CompletableFuture` propagation tested with zero `Scope` leaks across threads.
18. Servlet async spans end at the true completion lifecycle, neither early nor leaked.
19. Queue producer/consumer propagation or span links have clean semantics.
20. WebSocket tracing instruments message operations rather than multi-hour connection spans.
21. JNDI/pool borrow waits and SQL execution durations are separated, backed by pool metrics.
22. Tomcat Connector/proxy/JMX telemetry covers stages outside Servlet trace boundaries.
23. Logs include trace/span correlation where needed without dumping unvetted `traceparent`/baggage.
24. Dashboards/alerts use accurate metrics for totals and traces for critical paths.
25. Tested errors, timeouts, restarts, exporter outages, redeploys, and multi-node routing in staging.
26. Tracing never alters authentication, authorization, or transaction semantics.
27. Zero high-cardinality labels inflating metric series or trace storage.
28. Safe kill-switch/config path exists to disable/tune instrumentation if overhead or privacy issues arise.
29. Telemetry retention, access permissions, deletion, and incident-response procedures documented.
30. Runbooks exist for missing spans, broken traces, and exporter failures.

## 27. Conclusion

Distributed tracing supplies the per-transaction visibility that access logs or standalone JMX metrics cannot show on their own. In Tomcat, the HTTP `SERVER` span typically comes from Servlet/HTTP framework instrumentation, yet a single request also passes through Connectors, Valves, Filters, controllers, business logic, JDBC pools, databases, HTTP clients, and async tasks. No single layer sees every millisecond.

Start with a compatible OpenTelemetry Java agent for inbound/outbound spans, adding manual spans only at genuinely informative business boundaries. Connect traces with W3C Trace Context, propagate `Context` across threads and queues, and manage Servlet async lifecycles carefully. Pair traces with metrics, logs, proxy timings, and JVM/Tomcat MBeans to avoid misreading the critical path.

Above all: **instrument at clean boundaries, propagate reliably, end/clean up spans, sample intentionally, and protect sensitive data**. A trace ID is a correlation tool, not a credential; tracing delivers real value only when collected accurately and guarded like any production system.

## 28. References

- OpenTelemetry - Java Agent: https://opentelemetry.io/docs/zero-code/java/agent/
- OpenTelemetry - Java Instrumentation: https://opentelemetry.io/docs/languages/java/instrumentation/
- OpenTelemetry - Configure the Java SDK: https://opentelemetry.io/docs/languages/java/configuration/
- OpenTelemetry - Context Propagation: https://opentelemetry.io/docs/concepts/context-propagation/
- OpenTelemetry - Collector: https://opentelemetry.io/docs/collector/
- OpenTelemetry - HTTP Semantic Conventions: https://opentelemetry.io/docs/specs/semconv/http/http-spans/
- OpenTelemetry - OTLP Exporter Protocol: https://opentelemetry.io/docs/specs/otel/protocol/exporter/
- OpenTelemetry - Traces Overview: https://opentelemetry.io/docs/concepts/signals/traces/
- OpenTelemetry Java Context API (`Context.taskWrapping`): https://github.com/open-telemetry/opentelemetry-java/blob/main/context/src/main/java/io/opentelemetry/context/Context.java
- OpenTelemetry Java Instrumentation project: https://github.com/open-telemetry/opentelemetry-java-instrumentation
- W3C - Trace Context Recommendation: https://www.w3.org/TR/trace-context/
- W3C - Baggage Specification: https://www.w3.org/TR/baggage/
- Apache Tomcat 10.1 - Monitoring and Managing Tomcat: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 - Valve Component and AccessLogValve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat 10.1 - The HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 - JNDI DataSource How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Jakarta WebSocket 2.1 Specification: https://jakarta.ee/specifications/websocket/2.1/
