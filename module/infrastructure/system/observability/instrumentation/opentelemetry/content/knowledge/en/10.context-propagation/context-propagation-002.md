# Context Carriers, TextMapGetter, and TextMapSetter

When an application propagates trace context over HTTP or a message broker, the contextual data must be placed into a structure that both communicating parties can read and write. That structure is called a **carrier**. In OpenTelemetry Java, `TextMapGetter` and `TextMapSetter` are two adapters that describe how to read and write string fields on a carrier; `TextMapPropagator` uses them to inject context into an outbound carrier and extract context from an inbound carrier.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, a carrier serves as the bridge between a Java/Spring Boot application's internal `Context` and protocols such as HTTP, Kafka, or messaging. This lesson covers the role of carriers, the getter/setter contract, propagator configuration, inject/extract examples, and requirements around header names, values, security, and testing propagation.

## 1. A carrier carries data across communication boundaries

OpenTelemetry `Context` is an in-process object. When a request leaves the process over HTTP or a message broker, the Java `Context` object cannot be sent directly to another service. Instead, the propagator converts the necessary data into string key-value pairs and places them into the protocol's carrier.

Common carriers:

| Protocol or environment | Carrier | Example fields |
|---|---|---|
| HTTP client | Request headers | `traceparent`, `tracestate`, `baggage` |
| HTTP server | Incoming request headers | Trace headers received from the caller |
| Kafka | Message headers | Headers attached to the published record |
| JMS or other brokers | Message properties/headers | Metadata traveling with the message |
| RPC | Request metadata | Propagation fields supported by the protocol |
| Testing or internal integration | `Map<String, String>` | Simulated header map to test inject/extract |

A carrier is merely a container for storing and transporting fields. It does not understand trace IDs, span IDs, or Baggage on its own. Interpreting those fields belongs to the propagator. For example, HTTP headers may contain `traceparent`, while `W3CTraceContextPropagator` knows how to parse its value according to W3C Trace Context.

```mermaid
flowchart LR
    A[OpenTelemetry Context] --> B[TextMapPropagator]
    B -->|inject| C[TextMapSetter]
    C --> D[Outbound carrier]
    D --> E[HTTP or message transport]
    E --> F[Inbound carrier]
    F --> G[TextMapGetter]
    G -->|extract| H[TextMapPropagator]
    H --> I[New Context]
```

## 2. What do TextMapGetter and TextMapSetter do?

OpenTelemetry Java separates understanding the propagation format from interacting with the carrier. `TextMapGetter` reads data from the carrier; `TextMapSetter` writes data into the carrier. As a result, the same propagator can work with many carrier types without needing to know whether the underlying type is `HttpHeaders`, Kafka `Headers`, or `Map`.

### 2.1. TextMapGetter

`TextMapGetter<C>` is a read-only adapter where `C` is the carrier type. Two key operations:

- `keys(C carrier)`: returns a list or iterable of field names currently present in the carrier.
- `get(C carrier, String key)`: retrieves the value of the field matching `key`; returns `null` if the field does not exist or has no suitable value.

A getter should not mutate the carrier. It must handle missing keys, empty values, or case differences according to protocol rules. For HTTP, header names are case-insensitive; the adapter must honor this behavior.

### 2.2. TextMapSetter

`TextMapSetter<C>` is a write adapter providing the operation:

- `set(C carrier, String key, String value)`: writes a value into the field named `key` on the carrier.

The setter is called during injection. For HTTP headers, writing should normally replace any previous value for the same header to avoid duplicate propagation headers. For message headers that allow multiple values, define a policy to replace or remove older headers before adding a new value.

Getters and setters only translate between the carrier and strings. They should not generate trace IDs, parse `traceparent`, or encode Baggage themselves; those responsibilities belong to the propagator.

## 3. TextMapPropagator connects Context and carrier

`TextMapPropagator` defines how to propagate context across a text-map carrier. Two primary operations:

- `inject(Context, carrier, setter)`: reads the context, converts supported values into fields, and writes them via the setter.
- `extract(Context, carrier, getter)`: reads fields via the getter, decodes them, and returns a new Context containing the extracted information.

The propagator also exposes a `fields()` list describing the field names it uses. Applications rarely need to handle this list during normal inject/extract operations; the list is useful for carrier integration, testing, or managing headers owned by the propagator.

OpenTelemetry Java typically uses W3C Trace Context and W3C Baggage. Trace Context propagates the trace identifier, parent span, and trace state via fields such as `traceparent` and `tracestate`. Baggage propagates permitted key-value pairs via the `baggage` field.

Do not manually concatenate `traceparent` strings or parse trace IDs when a standard propagator is available. Using the propagator ensures format compliance, input validation, and consistent handling across services.

## 4. Configuring propagators in OpenTelemetry

Applications retrieve the configured propagator from the shared `OpenTelemetry` instance:

```java
TextMapPropagator propagator = openTelemetry
    .getPropagators()
    .getTextMapPropagator();
```

When initializing the SDK manually, W3C Trace Context and Baggage can be configured together:

```java
ContextPropagators propagators = ContextPropagators.create(
    TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        W3CBaggagePropagator.getInstance()
    )
);

OpenTelemetrySdk openTelemetrySdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .setPropagators(propagators)
    .build();
```

If using the Java agent or Spring Boot starter, propagators can be configured using standard properties such as `OTEL_PROPAGATORS=tracecontext,baggage`, depending on the version and distribution. Application code should retrieve the propagator from the managed SDK instance rather than creating a separate propagator that does not match the global configuration.

## 5. Simple example with a Map carrier

`Map<String, String>` is an easy carrier to use for demonstration and testing. The example below defines a setter and getter for a Map:

```java
private static final TextMapSetter<Map<String, String>> MAP_SETTER =
    (carrier, key, value) -> carrier.put(key, value);

private static final TextMapGetter<Map<String, String>> MAP_GETTER =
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
```

Inject the current context into a Map:

```java
Map<String, String> headers = new HashMap<>();
TextMapPropagator propagator = openTelemetry.getPropagators()
    .getTextMapPropagator();

propagator.inject(Context.current(), headers, MAP_SETTER);
```

Extract context from the Map on the receiving side:

```java
Context extracted = propagator.extract(
    Context.current(),
    headers,
    MAP_GETTER
);
```

The example Map uses case-sensitive keys. That is fine for illustrating the API, but it does not fully model HTTP header semantics. If using a Map as a real HTTP carrier, the getter should perform case-insensitive key lookup and the setter should avoid creating two keys that differ only in casing.

## 6. Integrating HTTP headers in Java/Spring Boot

HTTP requests and responses use headers as carriers. In Spring, you can write adapters for `HttpHeaders`:

```java
private static final TextMapSetter<HttpHeaders> HTTP_SETTER =
    (headers, key, value) -> headers.set(key, value);

private static final TextMapGetter<HttpHeaders> HTTP_GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(HttpHeaders headers) {
            return headers.keySet();
        }

        @Override
        public String get(HttpHeaders headers, String key) {
            return headers.getFirst(key);
        }
    };
```

Spring's `HttpHeaders` handles header names case-insensitively. The getter retrieves one value for a field; W3C headers are processed by standard propagators according to their format. The setter uses `set` to replace any value with the same name rather than appending a duplicate.

### 6.1. Injecting before sending a request

The client side injects context into request headers before the request is sent:

```java
HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);

TextMapPropagator propagator = openTelemetry.getPropagators()
    .getTextMapPropagator();
propagator.inject(Context.current(), headers, HTTP_SETTER);

HttpEntity<OrderRequest> entity = new HttpEntity<>(request, headers);
restTemplate.exchange(
    inventoryUrl,
    HttpMethod.POST,
    entity,
    InventoryResponse.class
);
```

This snippet illustrates the manual injection boundary. In applications using Spring HTTP client instrumentation or the Java agent, the integration usually injects context automatically. Do not inject a second time if client instrumentation already does it; inspect actual headers and traces before adding a manual adapter.

### 6.2. Extracting when receiving a request

On the server side, extract context from incoming headers and use that context as the parent when creating the server span:

```java
Context extracted = propagator.extract(
    Context.current(),
    request.getHeaders(),
    HTTP_GETTER
);

Span serverSpan = tracer.spanBuilder("POST /inventory/reservations")
    .setSpanKind(SpanKind.SERVER)
    .setParent(extracted)
    .startSpan();

try (Scope scope = serverSpan.makeCurrent()) {
    handleReservation(request.getBody());
} finally {
    serverSpan.end();
}
```

In this example, `request` represents an object holding `HttpHeaders`; the exact API depends on the HTTP framework in use. If Spring Web instrumentation already extracts context and creates a server span, do not create a duplicate manual server span. The typical integration pattern is to let instrumentation manage the HTTP boundary while application code adds internal business spans.

## 7. Carriers for Kafka and message headers

For message brokers, the carrier is usually metadata accompanying the message rather than HTTP headers. Kafka provides `Headers` on a record. The setter can write string values as UTF-8 bytes; the getter reads the bytes back and converts them to a string:

```java
private static final TextMapSetter<Headers> KAFKA_SETTER =
    (headers, key, value) -> {
        headers.remove(key);
        headers.add(key, value.getBytes(StandardCharsets.UTF_8));
    };

private static final TextMapGetter<Headers> KAFKA_GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Headers headers) {
            List<String> keys = new ArrayList<>();
            for (Header header : headers) {
                keys.add(header.key());
            }
            return keys;
        }

        @Override
        public String get(Headers headers, String key) {
            Header header = headers.lastHeader(key);
            if (header == null || header.value() == null) {
                return null;
            }
            return new String(header.value(), StandardCharsets.UTF_8);
        }
    };
```

The example above selects the last header if the carrier contains multiple fields with the same name. In real applications, avoid duplicate propagation headers and define a clear policy for repeated headers. When Kafka instrumentation already supports propagation, prefer that integration to handle producer/consumer context and span links properly for your library version.

### 7.1. Injecting in the producer

The producer creates or has an active producer span. Inject context while the producer span is current so the message carries the context of the publish operation:

```java
Span producerSpan = tracer.spanBuilder("orders publish")
    .setSpanKind(SpanKind.PRODUCER)
    .startSpan();

try (Scope scope = producerSpan.makeCurrent()) {
    propagator.inject(Context.current(), record.headers(), KAFKA_SETTER);
    kafkaTemplate.send(record);
} finally {
    producerSpan.end();
}
```

### 7.2. Extracting in the consumer

The consumer extracts context from headers and creates a consumer span with the received context:

```java
Context extracted = propagator.extract(
    Context.current(),
    record.headers(),
    KAFKA_GETTER
);

Span consumerSpan = tracer.spanBuilder("orders process")
    .setSpanKind(SpanKind.CONSUMER)
    .setParent(extracted)
    .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    process(record.value());
} finally {
    consumerSpan.end();
}
```

The producer/consumer examples illustrate the propagation boundary. Kafka instrumentation may automatically create spans and inject/extract headers. If automatic instrumentation is used, avoid creating duplicate producer/consumer spans. For a consumer processing a batch of multiple messages from different traces, a links model may be more suitable than picking a single parent.

## 8. Rules for designing getters/setters for custom carriers

When integrating a carrier without an existing adapter, clearly define its contract:

1. **Enumerate keys:** the getter must return the field names present in the carrier so the propagator can read them.
2. **Read value:** the getter returns the corresponding string value or `null` when absent.
3. **Write value:** the setter writes the exact key/value provided by the propagator.
4. **Case sensitivity:** follow protocol rules; HTTP headers are case-insensitive.
5. **Multiple values:** define how to read and write when the carrier allows multiple values for the same key.
6. **Encoding:** convert bytes/strings according to the protocol encoding; the Kafka example uses UTF-8.
7. **No hidden parsing:** do not decode `traceparent`, `tracestate`, or `baggage` manually in the getter/setter.
8. **No accidental leakage:** allow only the required propagation fields through the carrier.

Getters should be pure read operations. Setters should only write the fields requested by the propagator, without copying the entire Context into headers. For size-constrained carriers, keep header/message limits in mind and avoid putting large Baggage into propagation.

## 9. Baggage and controlling propagated data

W3C Baggage allows propagating key-value pairs across multiple services. When the propagator includes Baggage, permitted values can be written into the `baggage` header and extracted on the receiving side.

Baggage is not a secret store. Values can traverse multiple services, proxies, gateways, and logging systems. Do not place access tokens, passwords, session secrets, emails, or sensitive personal data into Baggage. Only propagate keys with a clear purpose, small size, and an appropriate sharing policy.

Carriers may arrive from untrusted callers. Therefore, the receiving side must not treat extracted values as authenticated data. Do not use Baggage to decide access permissions, user identity, or tenant security boundaries. Security information must be verified by dedicated authentication and authorization mechanisms.

## 10. Common errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Trace splits at the receiving service | Missing inject, missing extract, or different propagators used | Check `traceparent`, propagator configuration, and carrier |
| Getter fails to find header | Case-sensitive header name comparison | Follow the protocol's case sensitivity rules |
| Duplicate headers | Setter appends instead of replacing, or request is already auto-instrumented | Check the setter and disable duplicate injection |
| Extract returns empty context | Carrier lacks fields, getter uses wrong encoding, or invalid values | Inspect keys/get and carrier data before extraction |
| Kafka consumer fails to link trace | Headers stripped, serialized incorrectly, or consumer uses wrong getter | Check record headers before and after the broker |
| Baggage missing or too large | Propagator not enabled, key disallowed, or carrier limit exceeded | Check `OTEL_PROPAGATORS` and header limits |
| Context improperly trusted | Baggage used as authentication data | Verify identity via dedicated authentication/authorization |

## 11. End-to-end propagation testing

A testing workflow for Java/Spring Boot applications:

1. Create a request with an active span in the sending service.
2. Inject context into HTTP headers or message headers using the configured propagator.
3. Inspect the carrier before sending to verify the required fields appear exactly once.
4. Receive the carrier at the target service and use the getter to extract context.
5. Create a server/consumer span with the extracted context as parent, or rely on automatic instrumentation that performs this step.
6. Verify the trace ID is preserved and the receiving span ID relates to the sending span.
7. Test missing headers, malformed headers, mixed casing, and invalid Baggage to verify safe handling.
8. Verify no secrets or sensitive data appear in the carrier.

When writing unit tests for adapters, a Map carrier can be used to verify the getter/setter. Then test further with real carriers such as `HttpHeaders` or Kafka `Headers`, because protocols have specific rules for casing, multiple values, encoding, and size.

## 12. Key takeaways

- A carrier is a structure that transports propagation fields over HTTP, a message broker, or RPC.
- `TextMapGetter` reads keys and values from a carrier; `TextMapSetter` writes key/value pairs into a carrier.
- `TextMapPropagator` injects Context into a carrier and extracts Context from a carrier.
- Getters/setters do not parse or generate trace IDs; formatting belongs to the propagator.
- HTTP headers are case-insensitive; setters should avoid creating duplicate propagation headers.
- Kafka message headers can hold multiple values; define clear read/write rules.
- Use consistent propagator configurations across services and inspect real carriers.
- Baggage can propagate widely; never store secrets in it or use it as authentication data.
