# Number of Attributes, Value Lengths, Events, and Links

An OpenTelemetry span contains more than just a name and start/end times. It also includes a Resource, instrumentation scope, attributes, events, links, status, and relationships to other spans. Every attribute, long string, event, or link adds work to record, retain in memory, serialize, transmit over OTLP, process in the Collector, and store/index in the backend. At high request rates, a few redundant fields per span can turn into a very large volume of data every second.

Optimizing telemetry does not mean deleting all metadata. Attributes enable analysis by route, status, and dependency; events record key milestones inside an operation; links express causal relationships across traces or batches. The goal is to select the right information, set reasonable limits on counts and lengths, and measure the impact on a real application.

This lesson belongs to module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, Performance and Costs chapter. It focuses on the cost of attribute counts, value lengths, span events, and links; how to choose data to retain; configuring limits in the OpenTelemetry Java SDK/agent; and measuring impacts on CPU, heap, network, Collector, and backend.

## 1. Components That Increase Span Size

A span typically contains:
- Trace ID, Span ID, Parent Span ID, and trace flags.
- Span name, span kind, start/end timestamps, and status.
- Resource attributes identifying the service/process/deployment.
- Instrumentation scope name/version.
- Span attributes describing the operation.
- Events, each with a timestamp, name, and attributes.
- Links, each referencing a `SpanContext` and optionally carrying attributes.

~~~mermaid
flowchart TD
    A["Span"] --> B["Identity / timing / status"]
    A --> C["Attributes"]
    A --> D["Events"]
    A --> E["Links"]
    C --> F["Serialization / payload"]
    D --> F
    E --> F
    B --> F
    F --> G["OTLP / Collector / Backend"]
~~~

Not every field has the same cost. A short string attribute costs less than a long JSON string; an event can contain multiple attributes; a link contains trace/span identity and metadata. Record counts and individual value lengths jointly determine payload size.

### 1.1 Attributes

An attribute is a typed key/value pair attached to a span, event, link, Resource, or metric data point. For example:

~~~java
span.setAttribute("http.request.method", "POST");
span.setAttribute("http.route", "/orders/{orderId}");
span.setAttribute("http.response.status_code", 201);
span.setAttribute("order.result", "accepted");
~~~

Attributes are useful when values can be filtered, grouped, or compared in queries. However, adding many keys can:
- Increase memory needed to store active or ended spans.
- Increase time to create and serialize spans.
- Increase OTLP payload size.
- Increase the number of fields the backend must index.
- Increase cardinality if values change continuously.

Do not add an attribute just because the application already has that variable in scope. Identify the specific investigation question that field helps answer.

### 1.2 Value Length

A key with a short value like `http.route=/orders/{id}` is usually cheaper than a value containing a request body, SQL statement, or long stack trace. Large values increase:
- Allocation and copying in the application.
- Retained heap in queues/batches.
- CPU for serialization and compression.
- Network bytes and transmission time.
- Memory/CPU when the Collector decodes and transforms data.
- Storage, indexing, and query costs at the backend.

Key length also has a cost. Do not create dynamic keys like `customer_12345_field`; use stable keys and appropriate values.

### 1.3 Events

An event is a milestone occurring during a span's lifecycle, such as a retry, cache miss, or exception. An event has a timestamp, name, and attributes.

~~~java
span.addEvent(
    "payment.retry",
    Attributes.of(
        AttributeKey.longKey("retry.count"), 2L,
        AttributeKey.stringKey("retry.reason"), "temporary_unavailable"
    )
);
~~~

Events are suitable for a few discrete milestones needed to understand an operation. Recording an event for every loop iteration, every record, or every high-frequency poll can make the event count on a span grow very quickly.

### 1.4 Links

A link connects the current span to another `SpanContext`. It is useful when the relationship does not fit normal parent-child nesting, such as batch processing that consumes multiple messages or an operation triggered by multiple source traces.

~~~java
Span span = tracer.spanBuilder("batch.process")
    .addLink(
        messageSpanContext,
        Attributes.of(
            AttributeKey.stringKey("messaging.operation.type"), "process"
        )
    )
    .startSpan();
~~~

A link contains the Trace ID/Span ID of the referenced context and may include attributes. Many links per span increase payload size and can make the trace graph more complex. Add links only when that causal relationship aids investigation.

## 2. Cumulative Cost Across Traffic Volume

A redundant field that looks small on one span becomes significant when multiplied by spans per second.

Illustrative example:
- 2,000 spans/second.
- Each span has 12 extra attributes.
- Each attribute takes 80 bytes on average after serialization (rough estimate).

The additional payload is approximately:

[
2{,}000 	imes 12 	imes 80 = 1{,}920{,}000 	ext{ bytes/second}
]

That is roughly 1.92 MB/s before accounting for compression and other overhead. Actual numbers depend on Protobuf encoding, key/value types, Resource grouping, batching, and compression; the calculation merely illustrates the multiplicative effect of throughput.

### 2.1 Estimation Model

A conceptual model can be used:

[
B_{span} approx B_{base}
+ A cdot B_{attr}
+ E cdot (B_{event} + A_e cdot B_{attr})
+ L cdot (B_{link} + A_l cdot B_{attr})
]

Where:
- (A): number of attributes on the span.
- (E): number of events on the span.
- (L): number of links on the span.
- (A_e): average attributes per event.
- (A_l): average attributes per link.
- Each (B): average serialized size of the respective component.

Total payload per second can be estimated as:

[
B_{rate} approx spans_per_second 	imes B_{span}
]

This is not an exact wire-size prediction formula. Use it to identify which factors need measuring: span rate, attribute count, string length, event count, or link count.

### 2.2 Costs Do Not Stop at the Network

A long string attribute does not just cost transmission bytes. It is also allocated, retained in the SDK queue, serialized, decompressed/parsed at the Collector, and potentially transformed and indexed at the backend. Therefore, reducing data at the application source is usually more beneficial than merely enabling gzip or dropping fields at the Collector.

## 3. Selecting Attributes with Diagnostic Value

Attributes should answer concrete questions about the operation. Commonly useful groups include:
- HTTP method, route template, and status code.
- RPC system/service/method per semantic conventions.
- Database system and operation name.
- Messaging system, destination, and operation type.
- Standardized error type or outcome.
- Stable dependency/peer service identifiers.
- A few feature flags or operation categories with bounded value sets.

### 3.1 Use Route Templates Instead of Concrete URLs/Paths

Do not record paths containing dynamic identifiers:

~~~text
/orders/ORD-000012345678
/users/person@example.invalid
~~~

Prefer route templates:

~~~text
/orders/{orderId}
/users/{userId}
~~~

Route templates preserve the ability to group latency by endpoint without creating a new value for every request. Avoid recording query strings if they might contain tokens, emails, search terms, or business data.

### 3.2 Use Enums/Categories Instead of Free-Form Strings

Instead of recording a full error message, record:
- `error.type=TimeoutException`
- `error.category=dependency_unavailable`
- `payment.result=declined`

Keep detailed messages in a log system governed by protection policies, if truly needed. Do not copy full exception messages onto every span.

### 3.3 Avoid Repeating Information Already on the Resource

If `service.name`, `service.version`, and environment are already attached to the Resource, there is no need to duplicate them as span attributes on every span. The Resource groups telemetry by entity; span attributes should describe the specific operation.

## 4. Controlling Attribute Counts

Every span should have an attribute budget. Setting limits helps prevent runaway instrumentation from creating oversized spans, though overly tight limits can drop essential fields.

The OpenTelemetry SDK provides span limits for:
- Maximum number of attributes per span.
- Maximum attribute value length.
- Maximum number of events per span.
- Maximum number of attributes per event.
- Maximum number of links per span.
- Maximum number of attributes per link.

These limits protect resources and telemetry size. When a limit is reached, excess data may not be stored or string values may be truncated according to SDK policy. Exact behavior should be verified against your specific SDK/version.

### 4.1 Configuring Limits in the Java SDK

Example configuring `SpanLimits`:

~~~java
import io.opentelemetry.sdk.trace.SpanLimits;
import io.opentelemetry.sdk.trace.SdkTracerProvider;

SpanLimits spanLimits = SpanLimits.builder()
    .setMaxNumberOfAttributes(64)
    .setMaxAttributeValueLength(256)
    .setMaxNumberOfEvents(16)
    .setMaxNumberOfAttributesPerEvent(8)
    .setMaxNumberOfLinks(16)
    .setMaxNumberOfAttributesPerLink(8)
    .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSpanLimits(spanLimits)
        .addSpanProcessor(spanProcessor)
        .build();
~~~

The values in the example are a starting point for experimentation, not defaults or general recommendations. Verify supported methods and limits against the OpenTelemetry Java SDK version in use.

### 4.2 Configuring via Environment Variables

When using the Java agent or SDK autoconfiguration, limits can be set through the corresponding configuration properties. Common variables include:

~~~bash
OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT=64
OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=256
OTEL_SPAN_EVENT_COUNT_LIMIT=16
OTEL_EVENT_ATTRIBUTE_COUNT_LIMIT=8
OTEL_SPAN_LINK_COUNT_LIMIT=16
OTEL_LINK_ATTRIBUTE_COUNT_LIMIT=8
~~~

Verify variable names, precedence, and support in the deployed agent/SDK version. Configuring limits does not replace picking the right attributes; it is only a final guardrail when instrumentation generates too much data.

### 4.3 Limits Are Safeguards, Not a Data Policy

If a span has 200 attributes and the limit is 64, the SDK may drop a subset of attributes according to its limit rules. Do not rely on insertion order to guarantee critical fields are kept. Instead:
1. Add only necessary attributes.
2. Add priority fields first if the SDK guarantees insertion-order retention.
3. Set appropriate limits.
4. Check dropped/truncated behavior.
5. Write tests ensuring critical fields remain in the output.

Do not use limits as a substitute for allowlists or redaction.

## 5. Attribute Value Length and Large Data

Attribute values should be enough to classify or investigate without carrying unbounded payloads. For example:

| Value | Assessment | Reason |
|---|---|---|
| `http.route=/orders/{id}` | Good | Short, stable, useful |
| `error.type=TimeoutException` | Good | Standardized value |
| `db.operation.name=SELECT` | Good | Bounded value set |
| Full SQL with literal values | Risky | Long and may contain sensitive data |
| Full request JSON | Avoid | Large size and contains business/PII data |
| Full stack trace on every span | Restrict | Large payload, repetitive |
| Raw URL query | Risky | May contain tokens or identifiers |

### 5.1 Truncating Strings Does Not Mean Sanitizing

Length limits can truncate a long string, but do not guarantee secrets are removed. For example, a token at the beginning of a string remains intact after truncation. Conversely, cutting midway through a token may not reduce risk if the remaining portion still identifies it.

Order of priority:
1. Do not emit sensitive values.
2. Normalize or strip unneeded fields.
3. Redact according to policy.
4. Limit length to control payload size.

### 5.2 Do Not Arbitrarily Serialize Objects to Strings

Avoid calling `toString()` on requests, entities, maps, or exceptions and putting the result into spans. `toString()` may include every field of an object, including credentials or personal data. Create explicit attributes with reviewed keys and values.

## 6. Events: Record Key Milestones, Not Every Operation

Events are useful when something happens inside a span and requires its own timestamp:
- Retry started.
- Circuit breaker state transition.
- Cache miss.
- Message received or processed.
- Exception recorded per policy.
- A meaningful business step.

For example:

~~~java
span.addEvent(
    "cache.miss",
    Attributes.of(
        AttributeKey.stringKey("cache.name"), "product-cache",
        AttributeKey.stringKey("cache.result"), "miss"
    )
);
~~~

Events should not be used as an unbounded log stream. Adding an event on every loop iteration can leave a long-running span with thousands of events.

### 6.1 When to Use Metrics or Logs Instead of Events

| Need | Appropriate mechanism |
|---|---|
| Count retries across the entire service | Counter metric |
| Record details of a specific error | Log record |
| Mark a significant retry within a request | Span event |
| Track latency by operation | Histogram metric |
| Describe a sub-operation with its own duration | Child span |
| Store a causal link to another trace | Span link |

Do not emit an event for every counter increment if a metric already answers the question. Do not create a child span for every tiny step if the cost outweighs its diagnostic value.

### 6.2 Limiting Events and Event Attributes

A span can limit both total events and attributes per event. Consider:
- Short, stable event names.
- Keeping only timestamp, category, and necessary metadata.
- Not copying all span attributes onto each event.
- Not attaching request bodies or large exception payloads.
- Checking event counts on long operations or large batches.

If you need to retain many detailed events, structured logs may be better suited, with separate sampling/retention policies.

## 7. Links: Keep Causal Relationships Selectively

Span links are useful when a span relates to multiple other spans that cannot be represented by a single parent. Examples include:
- A batch consumer processing messages from multiple producer traces.
- A job aggregating results from multiple requests.
- Fan-in/fan-out in messaging systems.
- An operation triggered from another trace without belonging to the same parent-child tree.

### 7.1 How Parent-Child and Links Differ

- Parent-child represents nested execution within a single trace.
- Links represent relationships between span contexts without necessarily forming a parent-child relationship.

Do not add links just to copy Trace IDs into attributes. Links preserve standard context structure and can carry attributes describing the relationship.

### 7.2 Batch Processing Example

~~~java
SpanBuilder builder = tracer.spanBuilder("messages.batch.process");

for (SpanContext producerContext : producerContexts) {
    if (producerContext.isValid()) {
        builder.addLink(
            producerContext,
            Attributes.of(
                AttributeKey.stringKey("messaging.link.type"), "batch_input"
            )
        );
    }
}

Span batchSpan = builder.startSpan();
~~~

This example illustrates a batch span linking to producer contexts. For very large batches, avoid creating links to every message if the count could reach thousands. Select a representative subset of links or design a more suitable trace topology.

### 7.3 Limiting Links

Both link count and attributes per link can be limited. If a span has thousands of parent contexts, payload size grows with link count. You should:
- Evaluate actual context counts per batch.
- Set appropriate link limits.
- Avoid copying producer span attributes onto links.
- Use a message count or aggregate metric to describe batch size.
- Check dropped links when limits are exceeded and the impact on investigations.

Link limits should not drop all necessary relationships. Test with small, medium, and maximum-size batches.

## 8. How Attributes, Events, and Links Affect Sampling

Head samplers typically decide when a span starts. Therefore, not all attributes/events added afterward can participate in the sampling decision. Attributes needed by the sampler must be available at decision time and supported by the sampler implementation.

Tail sampling at the Collector can use attributes, status, or latency after receiving spans, but the data must already be recorded and sent to the Collector before the keep/drop decision. Hence, tail sampling does not save the full cost of creating, serializing, and transmitting spans that are later dropped.

Do not add large sets of attributes solely to support tail sampling if those values are not truly required by the policy. Choose a small, stable, non-sensitive set of conditions.

## 9. Impact on CPU, Heap, and Garbage Collection

Every attribute/event/link can allocate objects or data structures, hold references, and participate in serialization. As counts rise:
- Allocation rate increases.
- The span's object graph grows larger.
- Batch queues hold more bytes.
- GC may run more frequently.
- Serialization and compression consume more CPU.
- Export latency increases with larger payloads.

The impact depends on the SDK, JVM, span count, and payload. You cannot deduce exact CPU overhead from attribute counts alone; benchmark with traffic and data shapes similar to production.

### 9.1 Active Spans vs. Ended Spans

While a span is active, the application may keep adding attributes/events. Once the span ends, processors/exporters may retain a snapshot for export. Large spans can stay in memory longer if operations are long-running or queues back up.

Pay special attention to:
- Long-lived spans.
- Batch consumers creating many links.
- Exception events carrying large stack traces.
- Async spans holding Context for extended periods.
- Exporter queues growing while the Collector/backend is slow.

### 9.2 Reducing Allocations with Stable Data

- Use stable keys and avoid generating dynamic keys.
- Do not build large JSON/strings solely to attach to spans.
- Use enums/categories instead of free-form messages.
- Do not compute or copy the same metadata multiple times.
- Avoid creating events inside hot loops.
- Use metric aggregations for summary statistics.
- Limit string lengths and event/link counts.

Do not optimize by removing important semantic attributes without measuring the impact on diagnostic capability.

## 10. Impact on Network and Collector

Large payloads increase:
- Bytes sent from the application to the Collector.
- Transmission time and timeout probability.
- OTLP batch size.
- Decoding CPU and memory at the Collector.
- Queue occupancy and disk usage if using persistent queues.
- Bytes forwarded to the backend.

Collector redaction after receiving data can shrink downstream payloads, but the data has already crossed the network from the application to the Collector and been decoded/buffered in memory before redaction. If the goal is reducing network traffic and protecting data, reduce it at the SDK/source first.

### 10.1 Batch Size and Message Limits

Batch size is usually configured by span or record count, whereas receiver message limits are measured in bytes. 200 spans with few attributes may be smaller than 50 spans packed with events and links. Measure actual payloads instead of inferring size from span counts alone.

If the receiver rejects messages for being too large:
- Reduce attributes/value lengths/events/links.
- Reduce export batch size.
- Check message limits on the Collector/proxy.
- Only raise receiver limits if memory headroom and a valid justification exist.

## 11. Impact on Storage, Indexing, and Queries

Backends may charge or scale by ingest bytes, span count, storage retention, indexing, and queries. High-cardinality attributes or long values can cause:
- Larger indexes.
- Slower queries.
- Poor filter selectivity.
- Increased storage usage.
- Hitting attribute count or field size limits.
- Higher ingest/retention costs.

A field may be very helpful in a specific trace without needing to be indexed at all times. Check whether your backend distinguishes searchable/indexed attributes from storage-only metadata.

### 11.1 Cardinality Differs from Attribute Count

- Attribute count is the number of key/value pairs on a record.
- Cardinality is the number of distinct values of a field/dimension across the dataset.

A span with 10 attributes can still contain a `user.id` field with millions of unique values. Conversely, `http.request.method` has low cardinality even when present on every span.

For metrics, cardinality is especially critical because each dimension combination can create a separate series. Never use Trace ID, Span ID, request ID, or user ID as metric labels.

## 12. Designing a Telemetry Budget

You can set an initial budget by operation type:

| Operation | Span attributes | Events | Links | Value rules |
|---|---:|---:|---:|---|
| HTTP server request | Moderate set | Errors/key milestones only | Usually not needed | Route template, status, method |
| HTTP client call | Moderate set | Retries if needed | Per async relationship | Peer/service, method, status |
| Database operation | Small set | Error events when needed | Rare | System, operation, query summary |
| Message consumer | Moderate set | Processing outcome | Link to producer context | Destination, operation, message type |
| Batch job | Small/moderate set | Major stages | Bounded | Batch size, result category |
| Long-running workflow | Selective | Meaningful milestones | Causal links only | State/category, no payload |

This is an initial design budget, not a mandatory cap. Use profiling and query patterns to tune it.

### 12.1 Example Concrete Policy

Example policy for an HTTP server span:
- Keep approved method, route template, status code, and server address.
- Do not record URL queries, request bodies, cookies, or authorization headers.
- Limit string values to levels suitable for the backend.
- Include only exception categories or significant retries in events.
- Links are typically 0.
- Keep Trace ID/Span ID in trace context; do not copy them into metric dimensions.

Policies should be reviewed alongside semantic conventions and data security guidelines.

## 13. Measuring Costs Before and After Changes

Design a benchmark with two configurations:
- Baseline: current instrumentation.
- Candidate: reduced attributes/value lengths/events/links per policy.

Keep constant:
- Traffic rate and request mix.
- Java version/JVM flags.
- SDK/agent version.
- Sampling rate.
- Export protocol, batching, and Collector config.
- Test backend and retention.

Measure:
- CPU usage and CPU time.
- Heap used, allocation rate, and GC pauses.
- Bytes allocated per operation if supported by the profiler.
- Span export duration/failures.
- Payload bytes per batch.
- Network throughput.
- Collector memory/CPU/queues.
- Backend ingest bytes, span counts, and indexing latency.
- Query usefulness and investigative capability.

### 13.1 Benchmark Matrix

| Scenario | Attributes | Value length | Events | Links | Goal |
|---|---:|---:|---:|---:|---|
| Baseline | Current | Current | Current | Current | Establish reference |
| Reduced attributes | Fewer | Unchanged | Unchanged | Unchanged | Isolate count impact |
| Shorter values | Unchanged | Shorter | Unchanged | Unchanged | Isolate length impact |
| Reduced events | Unchanged | Unchanged | Fewer | Unchanged | Isolate event cost |
| Reduced links | Unchanged | Unchanged | Unchanged | Fewer | Isolate link cost |
| Combined | Per policy | Per policy | Per policy | Per policy | Measure overall effect |

Changing one factor at a time reveals which part makes a difference. Only then run the combined case to evaluate the target production configuration.

### 13.2 Evaluating Diagnostic Quality

Do not measure only CPU and bytes. Test operational questions:
- Can you identify the failing service/route?
- Can you find the slow dependency?
- Do you know the exception category?
- Can you trace retries and cache misses?
- Can you link a batch to its source traces?
- Can you analyze latency by route/status?

If a benchmark cuts payload by 20% but loses a field required to investigate incidents, that is not an acceptable trade-off.

## 14. Testing SDK Limits

Write tests that create spans exceeding configured limits for attributes/events/links and inspect the exported output. Use an in-memory exporter to examine span data after the SDK ends the span.

Suggested assertions:
- Attribute count does not exceed the limit.
- String values are bounded per configuration.
- Event count does not exceed the limit.
- Attributes per event do not exceed the limit.
- Link count does not exceed the limit.
- Attributes per link do not exceed the limit.
- Priority fields are retained according to actual policy.
- No sensitive data appears in output.
- Exporters/processors report no unexpected errors.

Do not rely on map iteration order to assert which keys are kept when limits are exceeded if the SDK does not guarantee such semantics. Tests should run against the deployed SDK version.

## 15. Common Design Mistakes

| Practice | Impact | Alternative |
|---|---|---|
| Recording full request bodies in spans | Large payload, potential PII/secret exposure | Record content type, size, and outcome |
| Recording full URLs | Query/path contains IDs or tokens | Use route templates |
| Logging every loop iteration as an event | Event count and CPU spike | Use counters/histograms or summary events |
| Linking to every message in huge batches | Span contains excessive links | Cap representative links, record batch size metric |
| Copying Resource attributes onto every span | Repeated metadata | Put identity on the Resource |
| Putting Trace ID in metric labels | Cardinality scales with requests | Use exemplars |
| Using free-form exception messages | Long strings, hard to index, potentially sensitive | Standardized error type/category |
| Only raising SpanLimits | May push the problem onto network/backend | Drop unneeded data and re-measure |
| Redacting only at the Collector | SDK/network still pay for original data | Data minimization at source |

## 16. Review Checklist for Attributes, Events, and Links

### Attributes
- [ ] Each attribute answers a specific operational question.
- [ ] Keys are stable; no dynamic keys generated.
- [ ] Values are short and appropriately typed.
- [ ] Request/response bodies and secrets are not recorded.
- [ ] Unnecessary Resource metadata is not duplicated.
- [ ] High-cardinality identifiers are not used as metric dimensions.

### Events
- [ ] Events represent meaningful milestones.
- [ ] Events are not emitted in hot loops when metrics/logs fit better.
- [ ] Event attributes are bounded and do not duplicate all span metadata.
- [ ] Exception data is standardized and sanitized.

### Links
- [ ] Links represent necessary causal relationships.
- [ ] Parent-child is used where appropriate.
- [ ] Batch links have clear limits.
- [ ] Link attributes are small and stable.
- [ ] Link limits are covered by tests.

### Limits and Performance
- [ ] `SpanLimits` match the SDK version.
- [ ] Attribute value lengths are limited.
- [ ] Event/link counts and attributes per event/link are limited.
- [ ] Payload bytes and export duration are measured.
- [ ] Heap, allocation, GC, Collector queues, and backend ingest are monitored.
- [ ] Investigative quality is verified after data reduction.

Attribute counts, value lengths, events, and links determine a substantial share of span size and telemetry processing cost. Choose attributes with diagnostic value, use events for significant milestones, use links for truly necessary causal relationships, configure appropriate SDK limits, and measure CPU, heap, network, Collector, and backend together. Reducing data right in Java/Spring Boot saves costs along the entire export path; SDK limits are guardrails, not a substitute for intentional instrumentation design.
