# Measuring HTTP, RPC, and Service Call Boundaries

A Spring Boot service may receive an HTTP request, invoke an internal client library, send a gRPC call to another service, and wait for the result. If only the controller is measured, traces show how long the request took but do not pinpoint which service call consumed the time. Conversely, if every wrapper layer creates its own span for the same network call, traces end up cluttered with duplicate spans.

Library-level instrumentation must place spans at meaningful boundaries: when a component receives an external request, when it sends a request to a dependency, or when it performs an RPC. HTTP and RPC use different protocols, yet both require identifying client/server boundaries, propagating context, recording status, and ending spans according to the operation lifecycle.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications rely on automatic instrumentation when a library is already supported and add instrumentation for custom wrappers or RPC clients when needed. The goal is to maintain continuous cross-service traces, measure call durations accurately, and avoid double-recording the same operation.

## 1. What Is a Service Call Boundary?

A service call boundary is the point where one component sends a request to another component over a protocol or API with an independent lifecycle. A boundary usually has two sides:

- **Client side:** creates the request, sends metadata, waits for the response, and handles transport/protocol errors.
- **Server side:** receives the request, extracts context, processes it, and returns the result.

For HTTP, the two sides are typically the HTTP client and HTTP server. For RPC, they can be a gRPC stub and a gRPC server implementation. For an internal library, the boundary may sit at a wrapper enclosing a remote call.

```mermaid
sequenceDiagram
    participant H as HTTP ingress
    participant A as orders-api
    participant C as gRPC client library
    participant B as inventory-api
    H->>A: HTTP request
    Note over A: SERVER span
    A->>C: reserveStock()
    Note over C: INTERNAL or CLIENT span by boundary
    C->>B: gRPC ReserveStock
    Note over B: SERVER span
    B-->>C: gRPC response
    C-->>A: Result
    A-->>H: HTTP response
```

In a trace, the client-side span is typically the parent of the server-side span on the receiving service. The trace ID flows end-to-end; each operation gets its own span ID. If a business span sits between HTTP ingress and the RPC client, the RPC client span becomes a child of that business span.

## 2. Choosing the Right Place to Create Spans

Place spans at boundaries that answer a specific operational question:

| Boundary | Typical Span Kind | Question Answered |
|---|---|---|
| HTTP server receiving a request | `SERVER` | How long did the incoming request take and how did it finish? |
| HTTP client sending a request | `CLIENT` | Which HTTP dependency is slow or failing? |
| RPC server receiving a method call | `SERVER` | How did the server-side RPC method execute? |
| RPC client calling a method | `CLIENT` | How long did the RPC call to a given service/method take? |
| Business work inside a service | `INTERNAL` | Which business step consumed the time? |
| Wrapper simply forwarding an instrumented call | Usually no new span needed | Avoids creating duplicate spans for the same network operation |

Do not create a new span for every Java method. A span should represent a unit of work with clear start/end timing and diagnostic value. Pure helpers, getters, mappers, or tiny internal functions generally do not need their own spans.

## 3. Prefer Automatic Instrumentation When Supported

The OpenTelemetry Java Agent can instrument common HTTP clients, server frameworks, gRPC, and several RPC libraries. The agent usually handles span creation, context inject/extract, and recording protocol attributes.

Before adding manual interceptors or wrappers:

1. Identify the actual library and version running.
2. Check whether the Java Agent release includes corresponding instrumentation.
3. Send a test request and verify if client/server spans already exist in traces.
4. Inspect span kind, parent, status, peer, and method.
5. Add only what is missing, such as business spans or custom attributes.

If the Agent already creates a gRPC client span, adding another `ClientInterceptor` that also creates a span for the same call can produce two client spans in the trace. If additional metadata is needed, consider an interceptor that only adds metadata or span attributes in a supported manner instead of creating a second network span.

## 4. HTTP Boundaries in Shared Libraries

For HTTP, server instrumentation typically captures method, route template, response status, and duration. Client instrumentation records method, peer, status, and wait time for the response. Semantic conventions allow different libraries to share consistent attribute names.

Common HTTP attributes:

| Attribute | Meaning |
|---|---|
| `http.request.method` | Method such as `GET`, `POST` |
| `http.route` | Server-side route template, e.g., `/orders/{orderId}` |
| `http.response.status_code` | HTTP status code |
| `server.address` / `server.port` | Address and port of the server or peer by context |
| `url.scheme` | `http` or `https` |
| `error.type` | Error classification when the operation fails |

Do not put full URLs with sensitive query strings or paths containing dynamic IDs into span names or metric dimensions. Use route templates on the server side and stable peer/service names on the client side. Exact attribute names and requirement levels can vary across HTTP semantic convention versions; maintain one consistent convention version across the system.

## 5. RPC Boundaries and gRPC

RPC represents a remote method invocation like a function call, while adding network transport, serialization, deadlines, statuses, and metadata. With gRPC, the client calls a method on a stub; the server receives the method call and returns a response or status.

Proto example:

```protobuf
syntax = "proto3";

package inventory.v1;

service InventoryService {
  rpc ReserveStock(ReserveStockRequest)
      returns (ReserveStockResponse);
}

message ReserveStockRequest {
  string sku = 1;
  int32 quantity = 2;
}

message ReserveStockResponse {
  bool reserved = 1;
}
```

A client span can describe calling `inventory.v1.InventoryService/ReserveStock`; the corresponding server span describes the receiving method in `inventory-api`. Never use SKU, order ID, or payload as the span name. RPC methods form a bounded set well-suited to identifying operations.

Common RPC attributes cover the RPC system, service, method, status, and peer. Depending on the semantic conventions version, names may use earlier forms such as `rpc.system`, `rpc.service`, `rpc.method`, `rpc.grpc.status_code`, or newer forms such as `rpc.system.name` and `rpc.response.status_code`. Do not emit both naming sets simultaneously as two distinct measurements; pick your instrumentation's convention version and apply it consistently.

## 6. Attaching gRPC Instrumentation to Client and Server

If not using the Java Agent or when manual gRPC instrumentation is required, you can use the OpenTelemetry gRPC instrumentation library. Exact API packages and artifacts depend on the integration version; the example below shows creating client/server interceptors via `GrpcTelemetry`:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.instrumentation.grpc.v1_6.GrpcTelemetry;
import io.grpc.ManagedChannel;
import io.grpc.ManagedChannelBuilder;
import io.grpc.Server;
import io.grpc.ServerBuilder;

GrpcTelemetry grpcTelemetry = GrpcTelemetry.create(openTelemetry);

ManagedChannel channel = ManagedChannelBuilder
        .forAddress("inventory-api", 9090)
        .usePlaintext()
        .intercept(grpcTelemetry.newClientInterceptor())
        .build();

Server server = ServerBuilder.forPort(9090)
        .addService(inventoryService)
        .intercept(grpcTelemetry.newServerInterceptor())
        .build();
```

This example assumes a compatible gRPC instrumentation dependency is present and `openTelemetry` and `inventoryService` are supplied by application configuration. `usePlaintext()` is only suitable for protected test environments; production requires TLS. If the Java Agent already instruments gRPC, do not attach extra interceptors creating the same spans.

In Spring Boot, create `GrpcTelemetry` once from the `OpenTelemetry` instance provided by the Agent or SDK integration, then register interceptors on channel/server factories. Avoid instantiating separate SDKs or providers inside individual beans. With gRPC framework starters, check how the starter manages channels and servers so interceptors are registered exactly once.

## 7. Context Propagation Across HTTP and RPC

The client span needs to inject context into request metadata; the server span needs to extract metadata before creating the server span. For HTTP, the carrier is headers. For gRPC, the carrier is `Metadata`.

W3C Trace Context typically propagates via `traceparent` and `tracestate`; gRPC instrumentation can translate these values into metadata using the configured propagator. Example:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Propagation flow:

1. HTTP server instrumentation extracts context from request headers.
2. The application processes the request within the server span's context.
3. The gRPC client interceptor creates a client span and injects context into gRPC metadata.
4. The gRPC server interceptor extracts context and creates a server span as a child.
5. The server span continues propagating context when calling other services.

Do not just copy a trace ID via a custom metadata key. Use compatible propagators and instrumentation to pass trace ID, span ID, and trace flags properly. Never treat trace metadata as authentication credentials; metadata coming from external clients must be treated as untrusted input.

## 8. Measuring gRPC Status and Exceptions

gRPC defines its own status codes, such as `OK`, `INVALID_ARGUMENT`, `NOT_FOUND`, `DEADLINE_EXCEEDED`, `UNAVAILABLE`, or `INTERNAL`. These statuses do not map one-to-one onto HTTP status codes.

| gRPC status | Common Interpretation | How to Observe |
|---|---|---|
| `OK` | RPC completed successfully | Span ends normally |
| `INVALID_ARGUMENT` | Invalid request per contract | Usually a caller error; evaluate per API semantics |
| `NOT_FOUND` | Resource not found | Can be an expected business outcome |
| `DEADLINE_EXCEEDED` | RPC deadline expired | Record status/error type and investigate latency/dependency |
| `UNAVAILABLE` | Service or transport temporarily unavailable | May involve retries or network disruptions |
| `INTERNAL` | Server-side internal error | Investigate server implementation |

Instrumentation should record RPC status according to the semantic conventions version in use. Do not automatically mark every non-`OK` status as a system failure without considering the business contract. For example, `NOT_FOUND` can be a normal lookup result depending on the API.

When an exception escapes an RPC handler, record the exception event and set status `ERROR` per span responsibility. If an exception is intentionally translated into a gRPC status, avoid logging duplicate stack traces at every wrapper layer.

## 9. Deadlines, Timeouts, and Retries

Deadlines are a critical part of RPC. Clients need appropriate deadlines so calls do not wait indefinitely. When a deadline expires, the client may receive `DEADLINE_EXCEEDED`; the server may observe cancellation if the request is no longer needed.

During retries:

- Each RPC attempt is a separate network operation if instrumentation models individual attempts.
- The outer business span describes the end-to-end operation and final outcome.
- An `UNAVAILABLE` attempt followed by a successful retry does not mean the final business operation failed.
- Do not retry every status. `INVALID_ARGUMENT` is rarely resolved by retrying; `UNAVAILABLE` may be retried per policy and deadline.
- Retries must have limits, backoff, and an overall deadline.

Check whether the gRPC library or service mesh performs automatic retries. If retries happen in transport/proxy layers, client span counts and attempt attributes can differ from application-controlled retries. Avoid adding a second retry loop in a wrapper without understanding the underlying retry policy.

## 10. Streaming RPCs and Span Lifecycle

gRPC supports unary, server streaming, client streaming, and bidirectional streaming. For unary RPCs, a span typically wraps a single request/response. For streaming, the span can live across the entire stream lifecycle, not only until the stub method returns the stream object.

| RPC Type | Lifecycle to Measure | End Point |
|---|---|---|
| Unary | Single request and single response | When response or error completes |
| Server streaming | One request and multiple server messages | When stream completes, errors, or is cancelled |
| Client streaming | Multiple outbound messages and one response | When client closes stream and receives result or error |
| Bidirectional streaming | Independent two-way messages over time | When stream closes, errors, or is cancelled |

Do not end the span right after initiating a stub call if the stream remains active. Instrumentation interceptors usually manage callback lifecycles; if writing a custom interceptor, handle `onClose`, errors, cancellation, and cases where callbacks do not finish cleanly.

With long-lived streams, a span may stay open for a long time and accumulate many attributes/events. Do not add an event for every single message at high volume; consider message counter metrics and emit events only for significant state transitions.

## 11. Writing an Instrumented Client Wrapper

An internal library often exposes a business API like `InventoryGateway.reserve()` instead of letting services invoke gRPC stubs directly. A wrapper is an appropriate place to add a business span if it represents a distinct operation. However, if gRPC instrumentation already creates the client span, the wrapper should organize logic or enrich the proper span rather than creating a second client span for the same network call.

Example wrapper creating an `INTERNAL` span for the business operation while letting the interceptor manage the RPC span:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class InventoryGateway {
    private final Tracer tracer = GlobalOpenTelemetry.getTracer(
            "com.example.inventory.gateway", "1.0.0");
    private final InventoryServiceGrpc.InventoryServiceBlockingStub stub;

    public InventoryGateway(
            InventoryServiceGrpc.InventoryServiceBlockingStub stub) {
        this.stub = stub;
    }

    public ReserveStockResponse reserve(String sku, int quantity) {
        Span operation = tracer.spanBuilder("inventory.reserve")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = operation.makeCurrent()) {
            return stub.reserveStock(ReserveStockRequest.newBuilder()
                    .setSku(sku)
                    .setQuantity(quantity)
                    .build());
        } catch (RuntimeException exception) {
            operation.recordException(exception);
            operation.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            operation.end();
        }
    }
}
```

In this example, `inventory.reserve` describes the business operation; the gRPC client interceptor creates the `CLIENT` span for `ReserveStock`. The two spans have distinct scopes and coexist sensibly. If the wrapper merely invokes one RPC with no extra semantics, an `INTERNAL` span may be unnecessary.

The example uses a blocking stub. With async/future stubs or streaming stubs, do not hold `Scope` until callbacks run; use context propagation and manage lifecycle via callbacks/streams. `GlobalOpenTelemetry` is only appropriate when an Agent or SDK integration registers the global instance; in applications managing the SDK via Spring beans, inject `Tracer` from that bean.

## 12. Instrumenting Shared Libraries Without Application Coupling

When developing a Java library used by multiple applications, instrumentation should be designed so the library does not dictate each application's exporter or endpoint.

Principles:

- Use the OpenTelemetry API inside the library; let the host application configure SDK, Resource, sampler, and exporter.
- Set instrumentation scope name/version for the library, without embedding the application name in the scope.
- Create instruments once and reuse them.
- Create spans only for meaningful operations at public APIs or network boundaries.
- Use current semantic conventions for HTTP/RPC; custom attributes require their own namespace.
- Do not force library consumers to use a specific backend.
- Provide a way to disable instrumentation if the application already has an agent measuring the same boundary automatically.

A library should not create its own `SdkTracerProvider`, `SdkMeterProvider`, or OTLP exporter when the application already owns the SDK. A separate SDK can produce a different Resource, break parent linkage with the current trace, and cause duplicate exports.

## 13. Metrics for HTTP and RPC Boundaries

Spans give per-call detail; metrics show aggregate trends. Useful metrics typically include:

| Metric | Quantity | Used For |
|---|---|---|
| HTTP server request duration | Incoming request duration | SLOs, latency distribution |
| HTTP client request duration | Outbound request duration | Comparing dependency latency |
| RPC server call duration | Server-side RPC method duration | Detecting slow methods |
| RPC client call duration | Client-side call duration | Comparing dependencies and retries |
| Active requests/calls | Number of in-flight operations | Observing concurrency and saturation |
| Call count by status | Number of calls by outcome | Error rate and availability |

Exact metric names and instruments depend on the semantic conventions/instrumentation version. Use seconds as the unit for durations, bounded status sets, and stable service/method labels. Never put request ID, user ID, order ID, or raw payload into metric attributes.

Do not sum the durations of parallel RPC calls to infer end-to-end latency. One request can issue multiple concurrent calls; the sum of child span durations does not necessarily equal the parent span duration.

## 14. Avoiding Double-Counting Across Agent, Interceptors, and Wrappers

Multiple instrumentation sources can operate concurrently:

- Java Agent auto-instruments gRPC/HTTP clients.
- Manually registered gRPC `ClientInterceptor` or `ServerInterceptor`.
- Internal wrappers creating operation spans.
- Service code wrapping the same call in spans.

Distinguish two cases:

1. A wrapper creates an `INTERNAL` span for a business operation; an interceptor creates a `CLIENT` span for the RPC. The two spans represent different layers.
2. Both the Agent and an interceptor create `CLIENT` spans for the exact same RPC. This is duplicate instrumentation; keep only one mechanism.

To diagnose, inspect span kind, operation name, parent-child tree, and instrumentation scope. If two nested client spans share the same method/peer/duration without distinct boundaries, inspect Agent and interceptor registration.

## 15. Protecting Data in HTTP/RPC Metadata

HTTP headers and gRPC metadata can contain authentication credentials or personal data. Do not capture all headers/metadata in spans or logs.

Do not record:

- `Authorization`, cookies, API keys, bearer tokens, or session secrets.
- Metadata containing user emails, phone numbers, or payment data.
- Full protobuf request/response contents without classification and redaction.
- Unique identifier values as metric dimensions.
- Untrusted client-supplied baggage without validation.

Allow only an explicit allowlist of required headers. For RPC, favor service/method/status and peer attributes; if business correlation is needed, use approved classification codes instead of payloads.

## 16. Testing Boundary Instrumentation

A useful test verifies both the trace tree and protocol behavior:

1. Call an HTTP endpoint that has a downstream HTTP or gRPC dependency.
2. Verify there is exactly one server span for the ingress request.
3. Verify there is exactly one client span per actual network call.
4. Verify the downstream server span shares the same trace ID and has the right parent span ID.
5. Check method/service/peer/status attributes.
6. Test success, invalid argument, not found, unavailable, and deadline exceeded.
7. Test retries and verify attempt counts reflect actual call attempts.
8. For streaming RPCs, test completion, error, and cancellation.
9. Verify no tokens or sensitive payloads appear in attributes/logs.
10. Verify metrics have proper units and bounded cardinality.

You can use an in-memory span exporter or test span processor in integration tests to verify span name, kind, parent, attributes, events, and status. For gRPC, use an in-process server/channel for fast tests; add tests through a Collector/backend when verifying end-to-end export.

## 17. Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| HTTP ingress has a span but RPC does not | gRPC instrumentation is disabled or client is unsupported | Check Agent compatibility or interceptor registration |
| Two client spans for one RPC | Agent and interceptor both instrument it | Compare span kind, scope, and duration; keep one mechanism |
| Trace splits at RPC server | Metadata propagation fails to inject/extract | Check propagator, interceptors, and metadata carrier |
| RPC status does not reflect errors | Incorrect gRPC status mapping or swallowed exceptions | Check `Status`/exceptions on both client and server |
| Span ends before stream finishes | Ends when stub returns stream object | End on terminal callback or use supporting integration |
| Client span is very long | Missing deadline, retries, or long-lived stream | Check deadline, attempts, and RPC type |
| Cardinality grows | Request payloads/IDs added to attributes | Normalize service/method and remove dynamic dimensions |
| Wrapper span duplicates client span | Wrapper creates span for already instrumented network call | Change wrapper to `INTERNAL` with distinct semantics or remove span |

## 18. HTTP/RPC Instrumentation Implementation Workflow

1. Inventory all HTTP and RPC boundaries in the service, including servers, clients, and shared wrappers.
2. Identify which libraries the Java Agent already instruments and which versions are supported.
3. Pick one owner for every server/client span: Agent or manual interceptor.
4. Create `INTERNAL` spans only for business operations with distinct meaning.
5. Ensure HTTP headers or gRPC metadata use standard propagators for context inject/extract.
6. Standardize method, route, service, peer, status, and error attributes.
7. Set explicit deadline, timeout, retry, and cancellation policies.
8. Handle streaming according to stream lifecycle, not when the method returns the stream object.
9. Add aggregate metrics with low-cardinality attributes.
10. Test success, failures, retries, timeouts, stream cancellation, and duplicate instrumentation.
11. Verify traces, metrics, and logs in the Collector/backend before release.

With `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, HTTP and RPC instrumentation must sit cleanly at call send/receive boundaries. Client spans reveal which dependency was called and how long it waited; server spans show how the receiving method executed; business spans explain the work in between. When propagation, statuses, timeouts, and streaming lifecycles are managed consistently, traces follow requests across libraries and services without duplicate spans or leaking sensitive metadata.
