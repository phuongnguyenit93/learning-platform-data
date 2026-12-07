# Baggage: Propagated Metadata and Intended Use

When a request traverses multiple Java/Spring Boot services, trace context ensures spans in different processes belong to the same trace. Occasionally, however, downstream services also need a small piece of request-wide context to supplement processing—such as the business workflow type or contract version the request is using. OpenTelemetry provides **Baggage** to propagate such key-value pairs alongside context.

Baggage is contextual data propagated from one service to another via protocol headers or metadata. It lets downstream components read the same piece of information without adding extra parameters to every function call. Because Baggage can cross multiple service boundaries, any data placed into it must be small, well-defined in purpose, and tightly controlled.

## What is Baggage?

Baggage is a collection of key-value entries attached to an OpenTelemetry Context. Each entry has a string key and value, optionally accompanied by metadata formatted per W3C Baggage. When an appropriate propagator is enabled, Baggage is injected into outgoing requests and extracted from incoming requests, allowing downstream services to read the propagated entries.

For example, a request passing through three services:

```text
API Gateway
  | Baggage: request.class=priority
  v
Order Service
  | Baggage: request.class=priority
  v
Inventory Service
```

If the gateway sets `request.class=priority` in Baggage and the services support W3C Baggage propagation, both the order service and inventory service can read that value from the current context. This information can assist with log categorization or adding diagnostic attributes when needed.

Baggage is not a type of span, metric, or log. It is context data carried across communication boundaries. Whether Baggage gets recorded into span attributes or logs depends on application code or specific instrumentation; do not assume every Baggage entry automatically appears in telemetry.

## Distinguishing Baggage from Trace Context

Trace Context and Baggage are often propagated together, yet serve different roles:

| Component | Purpose | Typical data |
| --- | --- | --- |
| W3C Trace Context (`traceparent`, `tracestate`) | Maintains trace identity and relationships between spans across services. | Trace ID, parent span ID, trace flags, and vendor state. |
| W3C Baggage (`baggage`) | Propagates additional key-value pairs along with the request. | `request.class=priority`, `workflow.name=checkout`. |

Trace Context is required to stitch spans into a distributed trace. Baggage is optional and should carry only supplementary data genuinely needed downstream. A request can carry trace context without carrying Baggage.

Example of HTTP headers that may appear together:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
baggage: request.class=priority,workflow.name=checkout
```

`traceparent` identifies the trace and parent span. The `baggage` header carries key-value data. Do not use Baggage to synthesize trace IDs or replace the span parent-child mechanism.

## How does Baggage differ from Span Attributes and Resource?

All three concepts can hold key-value pairs, yet their scope and purpose differ:

| Concept | Scope | Question answered |
| --- | --- | --- |
| Resource attributes | Entity producing telemetry | Which service or process emitted the data? |
| Span attributes | A specific operation | What operation is this span performing and with what details? |
| Baggage | Context propagated across components | What extra information about the request does a downstream service need to know? |

For instance, `service.name=order-service` is a Resource attribute; `http.request.method=POST` can be a span attribute; `request.class=priority` can be Baggage if downstream services need to read it. Baggage does not automatically become a Resource attribute or span attribute. If you need to search by Baggage in traces, application code can explicitly read the value and write it onto an appropriate span attribute after checking data policy.

## W3C Baggage propagation over HTTP

W3C Baggage defines an HTTP header named `baggage`. Entries are represented as a comma-separated list of key-value pairs. Values must follow the specification's encoding rules; special characters may be percent-encoded. A simple example:

```http
baggage: request.class=priority,workflow.name=checkout
```

When a request passes through a service, instrumentation or propagators perform two operations:

1. **Extract:** reads the header from the incoming request and places valid Baggage entries into the current Context.
2. **Inject:** reads Baggage from the Context and writes it into the outgoing request header.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant I as Inventory Service
    C->>O: HTTP request + traceparent + baggage
    Note over O: Extract Baggage into Context
    O->>I: HTTP request + traceparent + baggage
    Note over I: Extract Baggage for processing
    I-->>O: HTTP response
    O-->>C: HTTP response
```

In Java, OpenTelemetry provides a W3C Baggage propagator. With the Java agent and supported HTTP clients/servers, inject/extract can happen automatically if the propagator is enabled. When using a custom communication library, the development team must configure the propagator and integrate inject/extract into that protocol's carrier.

## Configuring propagators in Java/Spring Boot

With the Java agent, propagators can be selected via the `OTEL_PROPAGATORS` environment variable. For example:

```bash
export OTEL_PROPAGATORS=tracecontext,baggage
export OTEL_SERVICE_NAME=order-service
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc

java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -jar app.jar
```

`tracecontext` enables W3C Trace Context; `baggage` enables W3C Baggage. Verify that your agent and library instrumentation support the selected propagators. Enabling a propagator does not guarantee every internal protocol or library injects/extracts automatically; communication boundaries must have matching instrumentation or integration.

If the application configures the SDK manually, propagators can be set during initialization. For example:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
        .setPropagators(ContextPropagators.create(
                io.opentelemetry.context.propagation.TextMapPropagator.composite(
                        W3CTraceContextPropagator.getInstance(),
                        W3CBaggagePropagator.getInstance())))
        .build();
```

This snippet illustrates registering both W3C propagators. In real applications, combine this configuration with the SDK's tracer/meter/logger providers and exporters. If the Java agent already manages the SDK, let the agent manage propagators through configuration instead of instantiating an independent SDK.

## Creating and reading Baggage with the OpenTelemetry Java API

Applications can create Baggage entries from the current Context. The following example adds `request.class=priority` for the scope of an operation:

```java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void processOrder() {
    Baggage baggage = Baggage.current().toBuilder()
            .put("request.class", "priority")
            .build();

    Context context = baggage.storeInContext(Context.current());
    try (Scope scope = context.makeCurrent()) {
        reserveInventory();
        chargePayment();
    }
}
```

`Baggage.current()` reads the current Baggage; `toBuilder()` creates a builder initialized with existing entries; `put()` adds or updates an entry; `storeInContext()` places the Baggage into a new Context. `makeCurrent()` activates the context within a `Scope`, and `try-with-resources` restores the previous context on block exit.

To read the value downstream:

```java
String requestClass = Baggage.current()
        .getEntryValue("request.class");

if ("priority".equals(requestClass)) {
    // Apply handling appropriate to service policy.
}
```

The value may be `null` if the entry does not exist. Application code must handle missing or invalid cases. Never assume Baggage is always present, as external clients may omit it, propagators might not be enabled, or an intermediate service may strip the header.

## Baggage in asynchronous processing

In Java, Baggage is part of Context. When handing work off to an executor, callback, or `CompletableFuture`, ensure the Context containing Baggage is propagated and restored on the executing thread. If context is not propagated, downstream code may fail to read Baggage even though the original request contained the entry.

Example capturing the current context when creating a task:

```java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    String requestClass = Baggage.current()
            .getEntryValue("request.class");
    processWithClass(requestClass);
}));
```

`Context.wrap` creates a wrapper so the captured context becomes current while the task runs. When frameworks or libraries support built-in context propagation, prefer those integrations. Avoid holding a `Scope` open on the calling thread while waiting for a task on another thread; scopes should be short-lived on the exact thread executing the work.

## Baggage across messaging and background work

With message brokers, Baggage can be propagated in message headers or metadata alongside trace context. The producer injects context into the message; the consumer extracts context upon receiving it. That way, the consumer can read data propagated from the original request.

```text
HTTP request
  -> Order Service
       -> publish OrderCreated
            headers:
              traceparent: ...
              baggage: workflow.name=checkout
                 -> Order Consumer
                      reads workflow.name from Context
```

Inject/extract depends on the messaging client and broker instrumentation. If the library is not automatically supported, integrate the propagator into the message carrier per the library's API. Never assume Baggage automatically survives every queue, scheduler, or storage layer; some platforms strip or limit metadata.

When messages sit in a queue for a long time, evaluate whether the Baggage remains valid by the time the consumer processes it. Do not propagate ephemeral values or secrets merely because they existed on the original request. For batches containing multiple independent messages, never merge one message's Baggage as a shared context for all messages; each message must retain its own context and trace relationships.

## Appropriate use cases

Baggage fits small, non-sensitive supplementary data that must travel across multiple services. Examples to consider:

- Categorizing a business workflow, e.g., `workflow.name=checkout`.
- Identifying a non-sensitive contract or schema version, e.g., `contract.version=v2`.
- Recording a normalized processing tier, e.g., `request.class=priority`, if permitted by system policy.
- Passing a short diagnostic label so downstream services can attach it to logs or span attributes via an allowlist.

Baggage should not be used as a business data store, authentication mechanism, or payload transport channel. If downstream services need full business data, use request/message schemas or query an authoritative service. If you need to pass credentials, tokens, or authorization claims, use security mechanisms designed for that purpose, never Baggage.

## Security, size, and cardinality risks

Baggage typically crosses service boundaries and may reach third-party systems. Any service in the call chain can read those values. Therefore, never place into Baggage:

- Access tokens, session cookies, API keys, passwords, or credentials.
- Personal data, emails, phone numbers, or payment information.
- Request payloads, detailed business data, or confidential information.
- Arbitrary client-supplied values that have not been validated and normalized.

Beyond security, Baggage enlarges headers on every downstream call. Many entries or long values increase request size and can exceed proxy, gateway, or server limits. High-cardinality values can also drive up costs if copied into span attributes or logs.

Apply the following principles:

1. Use an allowlist for permitted keys.
2. Limit entry count and key/value lengths per system policy.
3. Validate and normalize values before placing them into Context.
4. Propagate only to services that need it; strip Baggage when crossing untrusted boundaries.
5. Do not automatically copy all Baggage into span attributes or logs.
6. Monitor header sizes and request failures caused by metadata exceeding limits.

Never use Baggage to make access-control decisions or bypass security checks downstream. A client can craft a `baggage` header with spoofed values. Receiving services must treat the data as untrusted input, using it only after policy checks.

## Verifying Baggage propagation

To test in a staging or test environment, create a non-sensitive entry in the first service, send a request to the next service, and read Baggage from Context downstream:

1. Enable the `tracecontext,baggage` propagators across the relevant processes.
2. Put `request.class=priority` into the test request's Context.
3. Call the downstream endpoint through an instrumented HTTP client.
4. Downstream, read `Baggage.current().getEntryValue("request.class")`.
5. Verify the retrieved value is `priority` and that trace context still links the spans.
6. Test a request without Baggage to confirm downstream handles missing values safely.

If inspection at the HTTP layer is needed, observe the `baggage` header at the client and server in a test environment. Do not enable full header logging in production because headers may contain unwanted data. If Baggage disappears between services, check propagators, client/server instrumentation, context scopes, and whether proxies/gateways strip headers.

## Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Downstream cannot read entry | Baggage propagator not enabled or context not injected/extracted. | Check `OTEL_PROPAGATORS`, instrumentation, and headers. |
| Baggage present on HTTP request but API returns `null` | Entry dropped, wrong key, or context is not current where read. | Check key spelling, extraction, and context scope. |
| Baggage lost after executor submission | Context not propagated to the new thread. | Capture context and use a wrapper or context-propagation integration. |
| Header too large | Too many entries or long values. | Cap keys/values, enforce allowlist, and remove unnecessary data. |
| Untrusted value downstream | Client can send arbitrary Baggage. | Validate and normalize; never use Baggage for authorization. |
| Trace links properly but Baggage is missing | Trace Context and Baggage are separate propagators. | Enable both `tracecontext` and `baggage` if both are needed. |

## Guidelines for Java/Spring Boot systems

- Use Baggage only when there is a genuine need to propagate small context across service boundaries.
- Use the W3C Baggage propagator alongside Trace Context when both kinds of data are needed.
- Set and read Baggage through the OpenTelemetry Context API; manage `Scope` with `try-with-resources`.
- Ensure context propagates across executors, callbacks, messaging, and asynchronous clients.
- Do not treat Baggage as span attributes, logs, or business data; copy selectively only with clear purpose.
- Never propagate secrets, personal data, credentials, or unvalidated values.
- Limit size, entry count, and the set of services receiving Baggage.
- Test missing values, malformed entries, proxy stripping, and client-supplied values.

Baggage enables Java/Spring Boot services to share a small amount of context across an entire request without adding parameters to every business API. Use it for normalized metadata genuinely required downstream, enable the right propagators, preserve context across synchronous and asynchronous boundaries, and tightly control propagated data. When used within its proper scope, Baggage complements Trace Context and lets traces, metrics, and logs be analyzed with consistent business context.
