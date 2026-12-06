# Headers in Kafka: correlation ID, tracing, and event versioning

A Kafka record consists of key, value, timestamp, and headers. Key and value carry the main event data; headers carry small metadata attached to the record so producers, consumers, and intermediary components can exchange context. In event streaming applications, headers are commonly used to pass correlation IDs, distributed tracing context, and event version or event type information.

Headers help services link a record back to the activity that produced it without embedding every operational detail inside the payload. However, headers are still part of the data contract: parties must agree on names, encoding, semantics, rules for missing data, and how to handle invalid values.

## 1. Structure and characteristics of Kafka record headers

In the Kafka Java client, each header has a string name and a byte array (`byte[]`) value. A record can contain multiple headers. The `Headers` API allows adding, looking up, and removing headers:

```java
import java.nio.charset.StandardCharsets;

import org.apache.kafka.clients.producer.ProducerRecord;

ProducerRecord<String, byte[]> record =
    new ProducerRecord<>("orders", "order-42", payload);

record.headers().add(
    "correlation-id",
    "req-8f31".getBytes(StandardCharsets.UTF_8)
);
```

Several characteristics to remember:

- Headers do not participate in default key-based partition selection. Partition is typically determined by an explicit partition or a partitioner using the key and topic metadata.
- Headers do not replace the key or value. The key typically serves routing, partitioning, and key-based semantics; the value carries the event content.
- Header values are byte arrays. When storing strings, applications must agree on encoding, typically UTF-8.
- Kafka allows multiple headers with the same name. `lastHeader(name)` returns the last header with that name; `headers(name)` returns all headers with that name.
- Headers can be missing, contain invalid values, or be modified by intermediary applications. Consumers must validate them before use.

Because header names can repeat, applications should clearly define whether a header is single-valued or multi-valued. For metadata like `correlation-id` and `event-version`, there should normally be only one value. When overwriting, remove the old value before adding the new one rather than inadvertently creating multiple conflicting values.

## 2. Using correlation IDs to link a business flow

A correlation ID is an identifier that links messages belonging to the same request or business flow. For example, a create-order request might trigger `OrderCreated`, `PaymentRequested`, and `InventoryReserved` across different services. If each record carries the same correlation ID, operations teams can locate related events in logs, traces, or analytics tools.

The correlation ID is usually generated at the request ingress boundary, such as an API gateway or the first service. Each downstream service propagates this ID when emitting subsequent events. If a message is processed independently or starts a new business flow, the application must define explicitly whether to retain the existing correlation ID or generate a new one.

### Java producer example

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.apache.kafka.clients.producer.ProducerRecord;

String correlationId = UUID.randomUUID().toString();
String eventVersion = "1";

ProducerRecord<String, OrderCreated> record =
    new ProducerRecord<>("orders", order.id(), event);

record.headers().add(
    "correlation-id",
    correlationId.getBytes(StandardCharsets.UTF_8)
);
record.headers().add(
    "event-version",
    eventVersion.getBytes(StandardCharsets.UTF_8)
);

kafkaTemplate.send(record);
```

This snippet demonstrates adding metadata before sending a `ProducerRecord` with `KafkaTemplate`. In real systems, the correlation ID is often already created at the HTTP layer or an upstream message consumer. Extract the ID from the current context to propagate it forward rather than generating a new UUID on every publish; generating a new ID at each hop breaks end-to-end flow correlation.

### Reading the correlation ID on the consumer

```java
import java.nio.charset.StandardCharsets;

import org.apache.kafka.common.header.Header;
import org.apache.kafka.clients.consumer.ConsumerRecord;

void handle(ConsumerRecord<String, OrderCreated> record) {
    Header header = record.headers().lastHeader("correlation-id");

    String correlationId = header == null || header.value() == null
        ? null
        : new String(header.value(), StandardCharsets.UTF_8);

    if (correlationId == null || correlationId.isBlank()) {
        // Apply policy for records missing a correlation ID.
        // For example: log with record.topic(), partition(), and offset().
    }

    // Process the event and propagate correlationId into logs/business context.
}
```

Do not drop a record simply because `correlation-id` is missing if it is not a mandatory requirement of the event contract. You can log fallback metadata from `topic`, `partition`, and `offset` for investigation. If `correlation-id` is strictly required, validate it explicitly and route invalid records to an appropriate error-handling stream.

Correlation ID is not synonymous with Kafka key. A correlation ID normally serves search and linkage; a key normally affects partitioning. Only use correlation ID as the key when it also satisfies business partitioning and ordering requirements.

## 3. Distinguishing correlation ID from distributed trace context

Correlation ID answers the question: "Which request or business flow do these events belong to?" Distributed tracing answers the question: "Which services and operations did the request traverse, how long did each step take, and where did errors occur?" Both concepts can appear on the same record while serving different purposes.

With W3C Trace Context, tracing context is typically propagated via `traceparent` and `tracestate`. `baggage` belongs to the separate W3C Baggage standard, used to pass contextual attributes when policy permits:

- `traceparent`: contains trace ID, parent span ID, and trace flags in standard format.
- `tracestate`: carries additional vendor-specific tracing information.
- `baggage`: carries contextual attributes propagated across a trace per W3C Baggage rules.

Do not manually assemble `traceparent` strings from UUIDs or correlation IDs. Trace IDs and span IDs have specific lengths, formats, and semantics; each operation in a trace can create a new span. Use OpenTelemetry or a compatible tracing library to inject and extract context.

### Illustrating trace flow through Kafka

```mermaid
flowchart LR
    A[HTTP request] --> B[Service A]
    B -->|Producer: inject trace context| K[(Kafka topic)]
    K -->|Consumer: extract context| C[Service B]
    C --> D[Database / downstream service]
```

When Service A publishes a record, instrumentation can write trace context into Kafka headers. When Service B receives the record, instrumentation reads that context to create a consumer span linked to the prior trace. Depending on instrumentation mode, the consumer span may be a child span or linked to the producer span; exact representation depends on the library and configuration.

In Java applications, prefer automatic OpenTelemetry instrumentation for Kafka producers and consumers when properly configured. If manual propagation is needed, `TextMapPropagator` provides inject/extract mechanics over a carrier. Minimal setter example for Kafka `Headers`:

```java
import java.nio.charset.StandardCharsets;

import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;
import org.apache.kafka.common.header.Headers;

TextMapSetter<Headers> kafkaSetter = (headers, key, value) -> {
    headers.remove(key);
    headers.add(key, value.getBytes(StandardCharsets.UTF_8));
};

// Before sending the record:
propagator.inject(Context.current(), record.headers(), kafkaSetter);
```

On the consumer side, create a `TextMapGetter<Headers>` to read header names and values, then call `propagator.extract(Context.current(), record.headers(), getter)`. Example getter and activating context within the processing scope:

```java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import org.apache.kafka.common.header.Header;
import org.apache.kafka.common.header.Headers;

TextMapGetter<Headers> kafkaGetter = new TextMapGetter<>() {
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
        return header == null || header.value() == null
            ? null
            : new String(header.value(), StandardCharsets.UTF_8);
    }
};

Context extracted = propagator.extract(
    Context.current(), record.headers(), kafkaGetter
);
try (Scope scope = extracted.makeCurrent()) {
    handle(record.value());
}
```

`propagator` is a configured `TextMapPropagator`, typically obtained from the OpenTelemetry SDK. Making the extracted context current within the record-processing scope ensures subsequent spans connect properly to the trace. Do not read `traceparent` and construct spans manually if a tracing library already manages span lifecycles.

Do not place sensitive data, tokens, personally identifiable information, or large attributes into `baggage`. Baggage can be forwarded across many services and logged in multiple places. Only propagate essential attributes, cap their size, and apply system security policies.

## 4. Putting event versions in headers

As payload structure evolves over time, consumers need to know how to interpret events. An application-defined header, such as `event-version`, can carry the event contract version:

```text
event-type: OrderCreated
event-version: 2
content-type: application/json
```

The values above are examples of application conventions, not mandatory headers auto-generated by Kafka. You can use `event-type` to distinguish event types, `event-version` to denote contract version, and `content-type` to specify content format.

Consumers can inspect the version before selecting a decoder or handler:

```java
Header versionHeader = record.headers().lastHeader("event-version");

if (versionHeader == null || versionHeader.value() == null) {
    throw new IllegalArgumentException("Missing event-version header");
}

String version = new String(
    versionHeader.value(),
    StandardCharsets.UTF_8
);

switch (version) {
    case "1" -> handleV1(record.value());
    case "2" -> handleV2(record.value());
    default -> throw new IllegalArgumentException(
        "Unsupported event version: " + version
    );
}
```

This example assumes the application can read the payload into a generic type before dispatching. If payload structures differ enough that deserialization cannot happen beforehand, use appropriate serializers/deserializers or read metadata before decoding the value. When encountering an unsupported version, policies can include bounded retries, routing to a dead-letter topic, or quarantining for later handling; do not silently interpret the payload using the closest version.

### Version headers do not replace Schema Registry

`event-version` is application-defined metadata. It does not automatically validate schemas, guarantee backward/forward compatibility, or transform payloads. If using Avro, Protobuf, or JSON Schema with Schema Registry, the serializer may already carry a schema ID in the wire format or separate metadata. Distinguish a schema ID from an event's business version.

Designate a single authoritative source for schema/version information. If payload, headers, and Schema Registry all represent versions yet drift out of sync, consumers may select the wrong decoder. You can retain `event-version` when it aids routing or observability, but clearly specify how it reconciles with schema IDs and compatibility rules.

When changing an event contract:

1. Determine whether the change is compatible with older consumers.
2. Check schema compatibility policies and currently deployed consumers.
3. Define the new version, how consumers handle older versions, and the parallel support window.
4. Test new producers against old consumers and old producers against new consumers per the supported compatibility matrix.
5. Retire older versions only after accounting for retained data in topics, lagging consumers, and replay flows.

## 5. Naming conventions and header contracts

A clear convention helps multiple services and development teams exchange metadata consistently. The table below is a suggestion; organizations can standardize their own prefixes or namespaces.

| Header | Purpose | Value convention |
|---|---|---|
| `correlation-id` | Link a request or business flow | Stable identifier string scoped to the flow |
| `traceparent` | Propagate W3C trace context | Generated by OpenTelemetry or compatible library |
| `tracestate` | Vendor-specific tracing metadata | Per W3C Trace Context |
| `baggage` | Contextual attributes propagated across services | Only permitted attributes, size-bounded |
| `event-type` | Identify event type | Stable type name, namespaced if needed |
| `event-version` | Event contract version | Version string per published convention |
| `content-type` | Payload format | MIME type or agreed convention |

For each header, the contract documentation should describe:

- Exact name and business/technical meaning.
- Encoding and value format, e.g., UTF-8, UUID, or W3C standard format.
- Whether the header is required or optional; what the consumer does when missing.
- Whether the header is single-valued or multi-valued; how to handle multiple values.
- Length limits, accepted value sets, and sensitive-data policy.
- Which component creates, preserves, replaces, or removes the header during forward/retry/replay.

Header names must be consistent between producer and consumer. Avoid creating multiple names for the same meaning such as `correlationId`, `correlation-id`, and `request-id` without conversion rules. If legacy compatibility is needed, plan aliases and deprecation timelines.

## 6. Preserving headers on forward, retry, and replay

A consumer may receive a record and emit a new record to another topic. Kafka does not automatically infer which business metadata should be copied to the new record. The application must decide which headers are preserved, which must be updated, and which must not be forwarded.

For example, when a service forwards an event:

- Keep the correlation ID if the new event still belongs to the same business flow.
- Create or inject trace context matching the current span; do not blindly copy the old trace context verbatim.
- Keep event type/version if the payload still adheres to that contract; update if transformed into a new contract.
- Optionally add metadata such as `original-topic` or `replay-source` per internal contract, while limiting and controlling write permissions.

On retry, distinguish retrying the same processing attempt from creating a new business event. Correlation ID is usually preserved for linkage; trace context may change per processing attempt or new span. For dead-letter topics, preserve essential original metadata and add error details such as a sanitized exception name, error timestamp, or source topic. Avoid putting full stack traces or sensitive data in headers.

On replay, the original correlation ID can help trace the event's origin, while the old trace context may no longer be operationally meaningful. Consider starting a new trace for the replay session and storing metadata referencing the replay run. Specific rules must be consistent so dashboards do not mix historical traces with replay execution traces.

## 7. Example with Spring Kafka

Spring Kafka allows sending `ProducerRecord` directly via `KafkaTemplate`, so you can manipulate Kafka headers using the Kafka Java API as shown in the producer example above. On listeners, a `ConsumerRecord` parameter gives access to original headers and metadata:

```java
import java.nio.charset.StandardCharsets;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderListener {

    @KafkaListener(topics = "orders", groupId = "order-service")
    void onMessage(ConsumerRecord<String, OrderCreated> record) {
        var header = record.headers().lastHeader("correlation-id");
        String correlationId = header == null || header.value() == null
            ? "missing"
            : new String(header.value(), StandardCharsets.UTF_8);

        // Put correlationId into MDC or log context within processing scope.
        // Invoke application service to process the record.
    }
}
```

When using Spring Messaging `Message<?>`, Spring Kafka also supports mapping Kafka headers to message headers through a header mapper. Check the mapper configuration, data types, and list of allowed mapped headers. Do not assume every custom header converts cleanly between `byte[]`, strings, and objects when passing through adapters.

With MDC (Mapped Diagnostic Context), always clear the value after processing because consumer threads can be reused for other records:

```java
try {
    MDC.put("correlationId", correlationId);
    process(record.value());
} finally {
    MDC.remove("correlationId");
}
```

If the application processes asynchronously, do not rely on thread-bound MDC to carry context to another thread. Pass context explicitly or use an appropriate context propagation mechanism.

## 8. Security, performance, and observability

Headers are stored with the record and can be read by consumers or components authorized to read the topic. Therefore:

- Do not put passwords, access tokens, session cookies, secret keys, or sensitive personal data into headers.
- Validate header length and format before use. Do not let an abnormal header increase processing overhead or generate uncontrolled logs.
- Limit the count and size of headers. Large metadata increases record size, network traffic, and storage footprint.
- Log only permitted values. Correlation IDs are helpful for searching, yet still assess whether they contain or reveal identifying information.
- Track rates of records missing correlation ID, unsupported event versions, invalid trace contexts, and header mapping errors.

Kafka has message/request size limits on clients and brokers. Headers also contribute to record size; unbounded metadata growth can push records over the limit and cause rejections. Do not use headers to transport large payloads or lists of data.

In dashboards, separate aggregated metrics from high-cardinality identifiers. Correlation IDs belong in log or trace lookups for a specific request; do not use high-cardinality IDs as metric labels as that causes cardinality explosion. For metrics, prefer bounded-value labels such as `event-type`, processing outcome, or version group.

## 9. Testing header contracts

Producers and consumers should have contract tests to ensure metadata is not lost or misinterpreted across application upgrades. A useful test suite covers:

1. Producer emits exact header names and encodes values in UTF-8 or the specified format.
2. Consumer reads values accurately when headers exist and handles missing headers intentionally.
3. Consumer safely handles empty headers, invalid bytes, oversized values, and unsupported versions.
4. When duplicate header names exist, the application follows the published policy rather than picking arbitrarily.
5. Forward, retry, dead-letter, and replay flows preserve or update required metadata accurately.
6. Tracing instrumentation creates continuous traces across producer and consumer; verify `traceparent` using tracing tooling rather than merely checking header presence.
7. Compatibility testing when either producer or consumer is deployed with a new version.

You can test headers in Kafka integration tests by sending a record with headers, reading the `ConsumerRecord`, and asserting `record.headers().lastHeader("correlation-id")` and related values. Include missing-header and repeated-header test cases to verify the application's policy accurately.

## 10. Application principles

Use correlation IDs to link events across a business flow, use W3C Trace Context/OpenTelemetry to track the path and timing of distributed operations, and use event versions to help consumers choose how to interpret event contracts when genuinely needed. Every header must have a clear name, encoding, meaning, limits, and lifecycle policy.

Headers are small metadata attached to a record, not a substitute for payload, key, schema registry, or a tracing system. When producers, consumers, and intermediaries adhere to the same contract, headers make investigation, observability, and event evolution in a Kafka system much easier to control.
