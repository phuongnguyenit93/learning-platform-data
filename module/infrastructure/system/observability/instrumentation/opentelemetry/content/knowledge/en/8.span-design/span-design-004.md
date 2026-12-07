# INTERNAL, SERVER, CLIENT, PRODUCER, and CONSUMER

A span is the unit that records an activity in a trace. It has a start time and an end time, a name, an activity kind, context, attributes, events, links, and a status. In a Java/Spring Boot application, a request can pass through multiple internal layers, call another HTTP service, send a message to a broker, and then be processed asynchronously by a consumer. Choosing the right `SpanKind` helps trace readers understand which component is receiving a request, calling a service, performing internal work, or exchanging messages.

OpenTelemetry defines five `SpanKind` values: `INTERNAL`, `SERVER`, `CLIENT`, `PRODUCER`, and `CONSUMER`. Kind describes the span's role at the observed boundary. It is not a severity level, does not indicate whether a request succeeded or failed, and does not replace parent-child relationships between spans.

## 1. SpanKind Describes the Role of the Activity

The five span kinds are selected based on the activity the span represents:

| SpanKind | Role | Example in Java/Spring Boot |
|---|---|---|
| INTERNAL | Internal activity within a process, not representing a request sent/received across service boundaries | Validating an order, calculating price, applying business rules |
| SERVER | Receiving and handling an incoming request from a client or another system | Spring MVC controller receiving an HTTP request |
| CLIENT | Sending a request to a remote service or resource | Calling a REST API, querying a database via an instrumented client |
| PRODUCER | Creating or sending a message to a messaging system | Publishing an event to Kafka or RabbitMQ |
| CONSUMER | Receiving or processing a message from a messaging system | Listener processing a message in Kafka or RabbitMQ |

You can remember them by the direction of the activity:

- **SERVER:** request enters the observed component.
- **CLIENT:** request leaves the observed component.
- **PRODUCER:** message is emitted.
- **CONSUMER:** message is received or processed.
- **INTERNAL:** work takes place inside the process.

`SpanKind` is typically specified when creating a span via `SpanBuilder.setSpanKind(...)`. If unspecified, a span defaults to kind `INTERNAL`.

## 2. Relationships Between Spans in a Request

A trace usually consists of multiple spans linked by parent-child relationships. A server span can be the starting point of a request at a service; internal spans describe work inside; client spans represent calls to other services. When context is properly propagated, the server span at the target service can continue that trace.

~~~mermaid
flowchart TD
    A["API Gateway / Client"] --> B["SERVER: orders-service"]
    B --> C["INTERNAL: order.validate"]
    B --> D["CLIENT: inventory-service"]
    D --> E["SERVER: inventory-service"]
    E --> F["INTERNAL: stock.check"]
    B --> G["PRODUCER: orders topic"]
    G -. "trace context in message" .-> H["CONSUMER: fulfillment-service"]
    H --> I["INTERNAL: fulfillment.process"]
~~~

The diagram illustrates span roles in a processing flow. The dashed line represents context propagated through a message; the actual relationship is expressed via parent context or span links depending on whether the consumer processes a single message or a batch.

Not every Java method needs a span. Create spans at operationally meaningful boundaries: incoming requests, outgoing calls, observable business operations, or message processing. Creating spans for every getter, setter, or small helper makes traces overly detailed, hard to read, and resource-intensive.

## 3. INTERNAL: Activity Inside a Process

`INTERNAL` represents an internal operation that is neither a server/client request nor a producer/consumer messaging operation. This is OpenTelemetry's default kind.

In Spring Boot, `INTERNAL` fits business operations whose duration or risk is worth observing, such as:

- Checking order eligibility.
- Calculating total amount and applying discounts.
- Running a workflow step.
- Transforming data before calling another service.
- Running a background task that does not represent sending or receiving a message.

Example:

~~~java
Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateCustomer(order);
    validateItems(order);
    validatePaymentMethod(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

The `order.validate` span describes a business step. Child spans can be created by libraries or inner operations while the span's context is active.

If the operation is very small and does not require independent investigation, you can simply record attributes or events on the parent span instead of creating another span. For example, add `app.validation.result` or an event for a key milestone.

## 4. SERVER: Handling Incoming Requests

A `SERVER` span describes the request-receiving side. For Spring Boot applications, this is typically the span wrapping the HTTP request lifecycle on the server. Java Agent or Spring library instrumentation can create this span automatically.

A `SERVER` span typically contains information to identify:

- HTTP method and route template.
- Returned status code.
- Server address or protocol if supported.
- Service receiving the request and its corresponding Resource.
- Exceptions or errors occurring during processing.

Span names should be stable and low-cardinality. For HTTP, use the method and route template such as `POST /orders/{orderId}` rather than a full URL containing an order ID, query string, or user-supplied input.

Example of creating a server span manually when automatic instrumentation is absent:

~~~java
Span serverSpan = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER)
    .setParent(extractedContext)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    createOrder(request);
} catch (RuntimeException exception) {
    serverSpan.recordException(exception);
    serverSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    serverSpan.end();
}
~~~

`extractedContext` is the context extracted from request headers by a propagator. If the Java Agent or Spring instrumentation already creates a `SERVER` span, do not manually create an additional server span for the same request. Instead, add `INTERNAL` spans for business logic if needed.

A `SERVER` span represents request handling time on the receiving side. It does not necessarily include the time the client waited across all network hops, proxies, or gateways before the request reached the application.

## 5. CLIENT: Calling a Remote Service or Resource

A `CLIENT` span describes an outgoing request activity. In Java/Spring Boot applications, common examples include:

- Calling a REST API with `RestClient`, `WebClient`, or an HTTP client.
- Calling a gRPC service.
- Accessing a database through an instrumented driver/client.
- Sending a request to a remote instrumented service.

Example calling an inventory service:

~~~java
Span clientSpan = tracer.spanBuilder("GET inventory")
    .setSpanKind(SpanKind.CLIENT)
    .startSpan();

try (Scope scope = clientSpan.makeCurrent()) {
    inventoryClient.getAvailability(productId);
} catch (RuntimeException exception) {
    clientSpan.recordException(exception);
    clientSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    clientSpan.end();
}
~~~

When a client span is active, HTTP instrumentation can inject trace context into outbound request headers. The receiving service extracts that context and creates a `SERVER` span continuing the trace.

A `CLIENT` span should record details about the call from the caller's perspective. Specific attributes depend on the protocol and semantic conventions, such as method, server address, peer service, or database system. Avoid recording full URLs, queries, statements containing sensitive data, or request bodies.

Do not manually create a `CLIENT` span if the HTTP client or Java Agent already instruments that call. Creating a manual span duplicating an automatic span can produce two layers of client spans for the same request in the trace.

## 6. PRODUCER: Sending Messages

A `PRODUCER` span represents the activity of creating or sending a message into a messaging system. For example, an orders service publishes an `OrderCreated` event to a Kafka topic or sends a message to a RabbitMQ queue.

A producer span typically includes:

- Destination or topic/queue name following conventions.
- Operation related to sending the message.
- Messaging system such as Kafka or RabbitMQ.
- Attributes for destination, message ID, or batch if appropriate and supported.
- Context injected into message headers so consumers can continue the trace.

Illustrative example:

~~~java
Span producerSpan = tracer.spanBuilder("orders publish")
    .setSpanKind(SpanKind.PRODUCER)
    .startSpan();

try (Scope scope = producerSpan.makeCurrent()) {
    Map<String, String> headers = new HashMap<>();

    TextMapSetter<Map<String, String>> setter =
        (carrier, key, value) -> carrier.put(key, value);

    openTelemetry.getPropagators()
        .getTextMapPropagator()
        .inject(Context.current(), headers, setter);

    messageProducer.send("orders", payload, headers);
} catch (RuntimeException exception) {
    producerSpan.recordException(exception);
    producerSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    producerSpan.end();
}
~~~

This snippet illustrates creating a span and injecting context into a message carrier. In real applications, use the broker's header API and corresponding instrumentation; there is no need to create a producer span manually if Kafka/RabbitMQ instrumentation already handles it.

Context propagation is critical for messaging. If the producer does not inject context, the consumer may start a new trace and lose the link to the request that produced the message. For header-capable systems, W3C Trace Context typically carries `traceparent` and `tracestate`; the propagator is responsible for encoding and extracting those values.

A producer span describes the send operation on the producer side. It does not represent the time the message sits in the broker or the time the consumer spends processing the message.

## 7. CONSUMER: Receiving or Processing Messages

A `CONSUMER` span describes receiving or processing a message on the consumer side. In Spring Boot, a consumer can be a Kafka listener, Rabbit listener, or component receiving messages from another broker.

The consumer needs to extract context from message headers before creating the span. Example:

~~~java
TextMapGetter<Map<String, String>> getter =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier == null ? null : carrier.get(key);
        }
    };

Context messageContext = openTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.root(), headers, getter);

Span consumerSpan = tracer.spanBuilder("orders process")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(messageContext)
    .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    processOrder(payload);
} catch (RuntimeException exception) {
    consumerSpan.recordException(exception);
    consumerSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    consumerSpan.end();
}
~~~

In this example, `Context.root()` is used as the base context to avoid accidentally inheriting leftover context on the message-processing thread. If the framework or instrumentation already manages context properly, follow that mechanism. Never use the context of an unrelated request as the parent for a consumer span.

### 7.1. Single Message vs. Message Batch

When processing a single message, the consumer span can use the context extracted from the producer as its parent. The trace then shows both producer and consumer in the same trace, subject to propagation and sampling policies.

When a consumer processes a batch containing multiple messages from different traces, picking one producer as the parent can create misleading relationships. In this case, you can create a parentless consumer span and add links to the producer span contexts of each message:

~~~java
SpanBuilder builder = tracer.spanBuilder("orders process batch")
    .setSpanKind(SpanKind.CONSUMER)
    .setNoParent();

for (Context messageContext : messageContexts) {
    SpanContext producerContext =
        Span.fromContext(messageContext).getSpanContext();

    if (producerContext.isValid()) {
        builder.addLink(producerContext);
    }
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    processBatch(messages);
} finally {
    batchSpan.end();
}
~~~

Links express associations with multiple spans without forcing them into a single parent-child tree. This is useful when a batch aggregates independent messages. Check the semantic conventions and link rendering capabilities of the backend in use.

## 8. Choosing the Right Kind by Boundary

You can use the following questions to decide:

| Question | Appropriate kind |
|---|---|
| Is this activity handling an incoming request to the application? | SERVER |
| Is this activity sending a request to a remote system? | CLIENT |
| Is this activity sending a message to a broker? | PRODUCER |
| Is this activity receiving or processing a message? | CONSUMER |
| Is this internal work inside the process? | INTERNAL |

Some cases to distinguish:

- Calling a database via JDBC is a `CLIENT` span when the span describes the client operation sending a query to the database.
- Business processing after fetching data is an `INTERNAL` span.
- An HTTP controller receiving a request is a `SERVER` span.
- Sending an event to Kafka is a `PRODUCER` span.
- A listener processing an event is a `CONSUMER` span.
- A data validation function inside the listener can be an `INTERNAL` child span of the `CONSUMER` span.

Do not pick a kind solely from class or framework names. Examine the observed activity and the boundary it represents.

## 9. Span Name, Attributes, Events, and Status

`SpanKind` only expresses the role of a span. To make traces useful, you also need to design span names, attributes, events, and status.

### 9.1. Setting Stable Span Names

Span names should be short, describe the operation, and avoid values that change per request.

| Avoid | Use instead |
|---|---|
| `POST /orders/928381` | `POST /orders/{orderId}` |
| `GET https://inventory.internal/items/sku-123?user=...` | `GET inventory item` or the name from HTTP instrumentation conventions |
| `process-message-7d91...` | `orders process` |
| `validate-order-928381` | `order.validate` |

High-cardinality span names make grouping and comparing traces harder. Use route templates, operation names, and stable destinations according to semantic conventions.

### 9.2. Choosing Useful Attributes

Prefer semantic conventions defined for HTTP, RPC, databases, and messaging. Custom attributes should have clear namespaces and consistent semantics.

Examples:

~~~text
http.request.method = "POST"
http.route = "/orders/{orderId}"
http.response.status_code = 201
messaging.system = "kafka"
messaging.destination.name = "orders"
app.order.type = "express"
~~~

Do not put access tokens, cookies, passwords, full payloads, emails, or user IDs into attributes without a clear need and explicit protection policies. Avoid using unique IDs as metric dimensions; in traces, retain identifiers only when there is a diagnostic reason and privacy has been evaluated.

### 9.3. Events and Exceptions

Events are appropriate for recording notable milestones in a span's lifecycle, such as exceptions or significant processing steps. Do not create events for every tiny loop iteration if doing so bloats the trace.

When an exception occurs, record the exception on the span and set status to `ERROR`:

~~~java
try {
    performOperation();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
}
~~~

Do not include sensitive data in exception messages or status descriptions. For successful operations, the default status `UNSET` is usually sufficient; only set `OK` when there is a clear reason according to instrumentation policy.

## 10. Context Propagation and Thread Boundaries

`SpanKind` does not propagate trace context on its own. Context propagation ensures spans in downstream services or consumers continue the right trace.

For HTTP, client instrumentation injects context into request headers; server instrumentation extracts context from headers. For messaging, producers inject context into message headers and consumers extract it before processing.

In Java, context must also be preserved when work moves to an executor, scheduler, or reactive pipeline. If a callback runs on another thread without context propagation, child spans may become root spans or attach to the wrong parent.

The Java Agent and instrumentation libraries usually support propagation for common frameworks. For custom executors or libraries, verify context propagation or use an appropriate context-aware wrapper.

Do not manually propagate trace IDs with a global variable or a hand-rolled `ThreadLocal` when OpenTelemetry `Context` already provides the standard mechanism. Custom propagation easily causes context leaks across requests and bugs during thread reuse.

## 11. Avoiding Duplicate Spans and Overly Detailed Traces

A Spring Boot application may use the Java Agent to automatically instrument HTTP servers, HTTP clients, JDBC, and messaging. When adding manual instrumentation, determine which spans are already created automatically.

Practical rules:

1. Use auto-instrumentation for supported framework and library boundaries.
2. Create manual `INTERNAL` spans for important business steps not already instrumented.
3. Do not create manual `SERVER` or `CLIENT` spans duplicating automatic spans for the same request.
4. Use `PRODUCER`/`CONSUMER` for messaging operations if instrumentation does not cover them.
5. Keep span names stable and avoid spans for tiny functions.
6. Ensure every span ends exactly once, even when exceptions occur.

If a trace shows two identical `CLIENT` spans for one HTTP request, check whether the Java Agent, starter, and manual code are all instrumenting the same request. If a span lacks the expected parent, check context propagation and when `makeCurrent()` is called.

## 12. Cross-Service Trace Example

Suppose a customer sends a request to create an order:

1. `orders-service` receives the HTTP request and creates a `SERVER` span.
2. The service creates an `INTERNAL` span `order.validate` to check the data.
3. The service calls `inventory-service`; a `CLIENT` span is created on the orders side.
4. `inventory-service` receives the request and creates a `SERVER` span whose context links to the `CLIENT` span.
5. `orders-service` publishes `OrderCreated` to Kafka using a `PRODUCER` span.
6. `fulfillment-service` receives the message, extracts context, and creates a `CONSUMER` span.
7. The consumer creates an `INTERNAL` span `fulfillment.reserve` to execute business logic.

The trace reveals both the synchronous path over HTTP and the asynchronous path via messaging. The time a message spends in the broker can be observed using producer and consumer timestamps or dedicated broker telemetry; do not extend the producer span for the entire wait time until the message is processed.

## 13. SpanKind Design Checklist

- [ ] Each span's kind is chosen according to the actual role of the activity.
- [ ] Incoming application requests use `SERVER` spans.
- [ ] Outgoing requests to remote systems use `CLIENT` spans.
- [ ] Internal business activities use `INTERNAL` spans when independent observation is needed.
- [ ] Sending messages uses `PRODUCER` spans.
- [ ] Receiving or processing messages uses `CONSUMER` spans.
- [ ] A batch of multiple messages uses links when no single parent is appropriate.
- [ ] Span names are stable and contain no unnecessary dynamic IDs or URLs.
- [ ] Attributes prioritize semantic conventions and contain no secrets.
- [ ] Exceptions are recorded and error status is set appropriately.
- [ ] Context is injected/extracted across HTTP, messaging, and thread boundaries.
- [ ] No manual spans duplicate auto-instrumentation.
- [ ] Spans are ended exactly once across all execution branches.

## 14. Conclusion

The five `SpanKind` values describe five primary roles of activities in a trace: `INTERNAL` for internal work, `SERVER` for incoming requests, `CLIENT` for outgoing requests, `PRODUCER` for sending messages, and `CONSUMER` for receiving or processing messages. Choosing the right kind helps trace readers understand operational boundaries and interpret relationships between services.

In Java/Spring Boot applications, combine auto-instrumentation for HTTP, databases, and messaging with manual `INTERNAL` spans for critical business logic. Context propagation must be maintained across requests, messages, and thread boundaries; span names and attributes should be stable, meaningful, and controlled. When these principles are applied consistently, traces clearly reflect cross-service request flows and support effective diagnosis.
