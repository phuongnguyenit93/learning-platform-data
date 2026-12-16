# Tracking Records with Identifiers and Provenance

## 1. Why Track Individual Records?

In **Dataflow Programming**, a record may pass through multiple sources, operators, queues, partitions, and sinks. Data may be transformed, branched, joined with other data, processed asynchronously, or replayed after errors. When a result is wrong, inspecting the logs of a single operator is rarely enough to answer:

- Which system, topic, file, or request did this record originate from?
- Which operators did it pass through?
- Which operator produced the wrong value or dropped the record?
- Was the record duplicated, late, or out of order?
- Which input records produced the result at the sink?
- Is the current execution the initial attempt, a retry, or a replay after a checkpoint?

To answer these, each record needs a **stable identifier** and **provenance information**. This metadata must be propagated through the pipeline under a consistent convention.

```mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> T["Transform"]
    T --> A["Aggregate"]
    A --> K["Sink"]
    S -. "event ID + source position" .-> V
    V -. "lineage" .-> T
    T -. "parent IDs" .-> A
    A -. "aggregate provenance" .-> K
```

The goal is not to write massive amounts of logs. The goal is to retain enough evidence to trace an output back to its inputs, understand its path, and pinpoint the operator or boundary causing the issue.

## 2. Distinguishing Types of Identifiers

Do not use a single ID for every purpose. Different ID types have different lifecycles and scopes.

| ID Type | Represents | Typical Lifecycle |
| --- | --- | --- |
| Event ID / Record ID | One logical event or record. | Stable across retries/replays of the same event. |
| Correlation ID | A broader business flow or request. | May span multiple events and services. |
| Causation ID | The event that directly caused the current event. | Points to the parent event. |
| Trace ID | An observed distributed trace or execution flow. | Shared across spans belonging to the same trace. |
| Span ID | A specific operation within a trace. | Unique per span. |
| Business key | The business entity a record belongs to. | May be long-lived, e.g., `accountId`. |
| Source position | The record's position in the source. | E.g., topic/partition/offset or file/row. |
| Attempt ID | A processing attempt. | Changes across retry attempts. |

### 2.1. Event ID

An Event ID identifies a logical event. If the same event is replayed after a checkpoint or redelivered on retry, the event ID should stay the same. This supports deduplication, idempotency, and duplicate investigation.

Do not generate a new event ID each time a consumer receives the same message again. Otherwise, the system will fail to recognize it as the same replayed event.

### 2.2. Correlation ID

A Correlation ID links records or operations belonging to the same business process. For example, an order request may emit `OrderCreated`, `PaymentRequested`, `PaymentAuthorized`, and `ShipmentCreated` events. They have separate event IDs but can share the order's correlation ID.

A correlation ID does not have to be the first event ID. It is a key for finding related activities across a business flow.

### 2.3. Causation ID

A Causation ID identifies which event directly produced the current event. If an event is created from multiple parents, a single causation field is insufficient; store a list of parent event IDs or a lineage relation.

### 2.4. Trace ID and Span ID

Trace ID belongs to distributed tracing. Span ID identifies an operation/span within a trace. A trace may contain many spans across multiple services, threads, or processes.

A Trace ID does not replace an Event ID. One trace may process many events; one event may be reprocessed in another attempt or linked to a new trace depending on the observability policy.

### 2.5. A Business Key Is Not a Unique Event ID

Many events may share the same `customerId` or `accountId`. Business keys are useful for partitioning, keyed state, and log filtering, but cannot replace event IDs when individual events must be distinguished.

## 3. Choosing Stable, Properly Scoped Identifiers

A good identifier clearly states what it identifies and how long it lives.

| Source | Commonly Used Identifier |
| --- | --- |
| Kafka | Topic + partition + offset, combined with business event ID if present. |
| File | URI/object key + version/etag + row number or record offset. |
| Database CDC | Database/table + primary key + log sequence/transaction position. |
| HTTP/API | Request ID or idempotency key generated at the boundary. |
| Message queue | Broker message ID and event ID in the payload. |
| Internal operator | Parent event ID + operator identity + child index or output key. |

### 3.1. Source-Provided IDs

Prefer an ID supplied by the producer or source if it remains stable across redelivery. If the source lacks an event ID, the adapter can derive one from a stable source position.

For example, with a message broker, topic/partition/offset identifies a message position in the log. If a message is copied to another topic, the new source position differs; a business event ID inside the payload helps correlate the same event across transports.

### 3.2. Derived IDs

When an input produces new outputs, determine whether an output is the same logical event or a new event:

- Projections or representation changes may preserve the event ID if it remains the same logical record.
- An operator creating a new business event should assign a new ID and record the parent event ID.
- Splitting one event into multiple children requires distinct IDs for each child.
- Aggregating many inputs into one result should store lineage to all parents or an appropriate lineage summary.

Do not generate new random IDs on every retry if output deduplication is required. A deterministic derived ID can be constructed from parent ID, operator identity, and child identity when semantics permit.

### 3.3. Derived IDs Must Account for Operator Version

If operator logic changes, the same input may yield a different output. When output IDs are deterministically derived from input, consider including the operator/version or transformation version in the namespace so two different semantics do not share the same ID.

## 4. Record Envelope: Carrying Metadata Alongside Payload

A common pattern is wrapping the payload in an envelope. The envelope holds identifiers, timestamps, source position, and provenance.

```java
import java.time.Instant;
import java.util.List;

record SourcePosition(
        String system,
        String stream,
        Integer partition,
        String offset,
        Instant ingestedAt
) {}

record TransformationStep(
        String operatorId,
        String operatorVersion,
        Instant processedAt
) {}

record Provenance(
        List<SourcePosition> sources,
        List<String> parentEventIds,
        List<TransformationStep> transformations
) {}

record RecordEnvelope<T>(
        String eventId,
        String correlationId,
        String causationId,
        String traceId,
        String spanId,
        Instant eventTime,
        int schemaVersion,
        Provenance provenance,
        T payload
) {}
```

Envelopes ensure operators receive both data and the context needed for tracking. However, metadata must have an explicit schema and update rules; do not add arbitrary fields per operator.

### 4.1. Event Time and Ingestion Time

Event time is when the event occurred at the business source. Ingestion time is when the system ingested the record. These two timestamps can differ significantly under network delays, source retries, or data backfills.

Do not use ingestion time in place of event time if windowing logic or SLAs depend on business occurrence time.

### 4.2. Source Position

Source position helps locate the original record. Depending on the source, it may be:

- Topic, partition, offset.
- File path, object version, row number.
- Database log sequence, transaction ID, table, and primary key.
- API endpoint, request ID, and ingestion batch.

Store only fields meaningful for the source. Do not assume every source has a partition/offset.

### 4.3. Schema Version

Schema version specifies which structure interprets the payload. When debugging parse errors or migrations, schema version can be just as important as the event ID.

## 5. Propagating Metadata Across Operators

Each operator must define which metadata is preserved, updated, newly created, or aggregated.

| Operator | Recommended Metadata Rule |
| --- | --- |
| Map (same logical record) | Preserve event ID; append transformation step. |
| Filter | Record dropped-record metadata in audit/metrics if needed. |
| FlatMap/split | Generate distinct ID per child; record parent event ID. |
| Batch | Generate batch ID; retain list or summary of parents. |
| Join | Record parent IDs from all contributing inputs. |
| Aggregate | Store window/key and lineage summary or input range. |
| Sink | Write event ID, correlation ID, and lookup commit/source metadata. |

### 5.1. Map

If a map only changes the representation of the same event, preserve the event ID and correlation ID. Append operator ID/version to provenance to show which transformations the record passed through.

If a map produces a new business event, assign a new event ID and set causation ID to the parent.

### 5.2. Filter

Records dropped by a filter normally do not appear downstream. If you need to investigate why a record disappeared, the operator can emit an audit event, increment a counter by reason code, or route the record to a side output.

Do not log full dropped payloads if they contain sensitive data. Usually event ID, operator ID, reason code, and source position are sufficient.

### 5.3. FlatMap and Split

One input can generate multiple outputs. Each child needs distinct identification. Child IDs can be deterministically generated from parent event ID, operator ID/version, and child index or child business key.

If child order is unstable, do not use an index based on incidental iteration order. Use a stable key or canonicalization rule.

### 5.4. Join

A join output has multiple parents. Store all parent event IDs if count is bounded and manageable. For high-cardinality joins, store a lineage reference, key/window, and summary instead of embedding every ID in each output.

### 5.5. Aggregate

An aggregate can represent millions of inputs. Embedding every event ID in the output is usually impractical. Instead, retain key, window, source partition/offset ranges, count, a lineage handle, or a reference to a lineage store.

## 6. Data Provenance and Data Lineage

These two concepts are related but differ in scope:

- **Provenance:** evidence of the origin of a specific record or result.
- **Lineage:** dependency/transformation relationships across data, datasets, operators, and outputs in the graph.

Example:

```mermaid
flowchart LR
    A["Event A<br/>source offset 10"] --> M["Normalize"]
    B["Event B<br/>source offset 11"] --> M
    M --> J["Join by orderId"]
    C["Payment C<br/>source offset 55"] --> J
    J --> O["OrderPayment result"]
    O --> S["Sink row"]
```

When investigating a sink row, provenance answers which inputs created that row; lineage shows which operators and graph version those inputs traversed.

### 6.1. Record-Level Lineage

Record-level lineage links a specific output to specific parent records. It is valuable for pinpoint investigation, though it can generate heavy metadata in aggregates or many-to-many joins.

### 6.2. Dataset/Operator-Level Lineage

Dataset-level lineage describes relationships between sources, transformations, and sinks at the graph level. It answers which data depends on which table/topic, though it does not always point to an individual record.

### 6.3. Hybrid Lineage

A practical design stores full graph-level lineage and selective record-level lineage. For aggregate outputs, store key/window/offset ranges and a lineage reference for detailed retrieval when needed.

## 7. Correlation ID, Causation ID, and Distributed Trace

These IDs answer different questions:

```mermaid
flowchart TB
    C["Correlation ID: order-42"] --> A["Event A: OrderCreated"]
    A -->|"causes"| B["Event B: PaymentRequested"]
    A -->|"causes"| D["Event C: InventoryReserved"]
    B --> E["Event D: PaymentAuthorized"]
    T["Trace ID: request execution"] -. "observes spans" .-> A
    T -. "observes spans" .-> B
    T -. "observes spans" .-> D
    T -. "observes spans" .-> E
```

- Correlation ID links events within the same business flow.
- Causation ID indicates the direct parent-child relationship between events.
- Trace ID links spans of an execution trace.
- Event ID identifies each individual event.

Do not set trace ID as event ID or use correlation ID as a partition key if the two concepts have different semantics.

### 7.1. W3C Trace Context

W3C Trace Context defines how trace context is propagated across boundaries, most commonly via the `traceparent` header. The header carries version, trace ID, parent span ID, and trace flags. `tracestate` can carry vendor-specific information per the standard.

When a service receives a request, instrumentation can continue the current trace or start a new one if no valid context exists. When sending downstream requests, it injects the context into the corresponding carrier.

### 7.2. Traces Do Not Replace Lineage

Distributed traces focus on execution: which operation called which, how long latency was, and which span errored. Data lineage focuses on data: which records/datasets produced which outputs.

A trace may end when a request completes while an event is stored and processed hours later. Therefore, persisting event ID/correlation ID/provenance in data or durable metadata is necessary.

### 7.3. Fan-In and Span Links

When an operation receives multiple parents from different traces, do not arbitrarily pick one trace as the sole parent and drop the remaining relationships. OpenTelemetry supports span links to connect one span to multiple related span contexts, which fits certain batch/fan-in patterns.

## 8. Propagation Across Async Boundaries and Threads

In asynchronous pipelines, callbacks may run on different threads. `ThreadLocal` or logging MDC is not automatically propagated across every executor.

Options:

1. Put metadata inside `RecordEnvelope` or `ProcessingContext` and pass it explicitly.
2. Use an executor wrapper to capture/restore context.
3. Use instrumentation that supports context propagation.
4. Restore MDC before the callback and clear/restore it afterward.

### 8.1. Do Not Rely on ThreadLocal as the Source of Truth

`ThreadLocal` works for temporary context within an execution thread. It should not be the sole place storing an event ID or correlation ID for a record. When tasks switch threads, context can be lost or leak from a prior request.

### 8.2. Context in CompletableFuture

When using `thenApplyAsync`/`thenComposeAsync` with an executor, ensure context is captured where the callback is registered and restored when the callback runs. A simpler approach for business correctness is passing the envelope/context as a parameter.

### 8.3. Context in Reactive Streams

Do not assume `onNext` runs on the thread that called `subscribe` or `request`. Metadata should travel with the record or be passed using the library/runtime's context propagation mechanism. Do not keep context solely in a mutable field of a `Subscriber` if multiple subscriptions can share the instance.

## 9. Structured Logging to Find Records

Structured log fields make querying by ID and operator much easier than free-form text logs.

Example log event:

```json
{
  "timestamp": "2026-12-06T10:15:30Z",
  "level": "WARN",
  "service": "order-enricher",
  "operator_id": "enrich-customer",
  "operator_version": "3",
  "event_id": "evt-7f31",
  "correlation_id": "order-42",
  "causation_id": "evt-parent-12",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "source": "orders-topic",
  "partition": 4,
  "offset": "98125",
  "reason": "CUSTOMER_LOOKUP_TIMEOUT"
}
```

This structure is illustrative. Field names must stay consistent across services and pipelines.

### 9.1. Log at High-Value Boundaries

Prioritize logging:

- When a record enters a source or arrives from an external boundary.
- When validation rejects a record.
- When a record is retried or sent to a DLQ.
- When an operator changes cardinality or produces new outputs.
- When a sink commits or rejects output.
- When checkpoint/recovery affects record progress.

It is unnecessary to log every record at every operator. At high throughput, per-item logging creates I/O overhead and slows the system down.

### 9.2. Log Errors with IDs and Reason Codes

When handling errors, log event ID, source position, operator ID/version, attempt ID, error class, and reason code. If trace context exists, include trace ID/span ID to pivot from logs to traces.

### 9.3. Avoid Logging Sensitive Payloads

Do not log access tokens, passwords, payment data, personal data, or raw payloads without valid justification and proper controls. You can log protected hashes/keys, schema version, payload size, and reason codes.

## 10. Metrics and Cardinality

Unique IDs are useful in logs/traces but usually unsuitable as metric labels.

For example, do not create `event_id` or `user_id` metric labels with millions of values. This drives cardinality very high, consuming memory and increasing metrics backend costs.

| Where to Use | Appropriate Fields |
| --- | --- |
| Logs | `event_id`, `correlation_id`, source position, `operator_id`. |
| Traces | `trace_id`, `span_id`, service, operation, selected event attributes. |
| Metrics | operator, pipeline, status, reason class, bounded partition group. |
| Lineage store | parent event IDs, graph version, source references. |

Metrics should aggregate counts and latencies along bounded-cardinality dimensions: operator, pipeline, result status, error class, or connector.

## 11. Tracking Records Across Operator Types

A clear policy prevents broken lineage during debugging.

### 11.1. Map

If the output remains the same logical event:

- Preserve event ID.
- Preserve correlation ID.
- Preserve source position.
- Append transformation step.

If the output is a new business event:

- Generate a new event ID.
- Set causation ID to the parent event ID.
- Preserve correlation ID if still within the same business flow.
- Record operator ID/version.

### 11.2. Filter

When a filter drops a record, there is no downstream record to trace. Record a decision event or metric with a reason code if explaining dropped records is an operational requirement.

### 11.3. Split/flatMap

Each child needs its own event ID and parent reference. If a stable child key exists, use it to deterministically derive the ID.

### 11.4. Join

Outputs should retain parent references from all inputs. For many-to-many joins, lineage can grow large; use a lineage store or compact representation.

### 11.5. Aggregate/window

Aggregate outputs should carry group key, window start/end, count, operator version, and lineage reference. For offset-based sources, partition/offset ranges can be stored if semantics allow.

## 12. Retries, Replays, and Duplicates

Retries and replays are where IDs and provenance matter most.

An event may be processed multiple times because:

- A consumer crashed before committing its offset.
- A task was restored from a checkpoint.
- A network timeout left the producer unsure whether the request succeeded.
- A retry policy redelivered the same message.
- An operator produced a side effect and failed before recording completion.

### 12.1. Preserve Event ID Across Retries

The same logical event should keep a stable event ID across retries. Attempt ID changes to distinguish each attempt.

### 12.2. Idempotency Key

A sink or external service can use the event ID/idempotency key to detect repeated requests. This is useful for write APIs, payments, notifications, or commands with side effects.

### 12.3. Causation and Retries

Retrying the same event does not necessarily create new child events. If an attempt emits new business events, store causation and attempt metadata for investigation.

### 12.4. Replay After Code Changes

When replaying data with a new operator version, lineage must record graph version/operator version to distinguish outputs generated by old vs. new logic.

## 13. Batches, Joins, and Large Lineage

Embedding all parent IDs into outputs is not always feasible.

| Scenario | How to Store Lineage |
| --- | --- |
| One-to-one map | Direct parent ID or preserved event ID. |
| One-to-many split | Parent ID + child identity. |
| Two-to-many join | List of parent IDs or lineage reference. |
| Aggregate of millions of inputs | Key/window/count + offset ranges or lineage store. |
| Batch ingestion | Batch ID + record range/index. |

### 13.1. Lineage Reference

An output can carry a lineage reference pointing to a lineage record in a dedicated store. That store holds parent edges and graph version. This reduces payload size while adding a dependency that requires protection, backup, and retention.

### 13.2. Lineage Sampling

At high data volumes, sampling for detailed debugging may be chosen if business rules permit. However, auditing or compliance may require complete lineage. Sampling policies must follow domain requirements rather than arbitrarily dropping records.

## 14. Debugging Workflow: Tracing from Output Back to Source

When an incorrect output is discovered:

1. Obtain the event ID or sink row ID.
2. Locate the output's log/lineage entry.
3. Identify the operator ID/version and graph version.
4. Retrieve parent event IDs or lineage reference.
5. Trace back to source position and authorized payload view.
6. Inspect transformations, validation decisions, and retry history.
7. Compare event time, ingestion time, and processing time.
8. Check partition/key, offset, and event ordering.
9. Inspect traces to pinpoint latency/errors between services.
10. Isolate whether the bug lies in source, operator, transport, or sink.

```mermaid
flowchart TB
    O["Wrong output at sink"] --> I["Find output/event ID"]
    I --> L["Read lineage and operator version"]
    L --> P["Get parent event IDs"]
    P --> S["Trace source position"]
    S --> H["Inspect logs/traces/retries"]
    H --> R["Isolate operator or boundary"]
```

### 14.1. Distinguishing Latency from Data Errors

Traces show which operation was slow. Provenance/lineage shows which inputs produced an output. A slow trace does not automatically explain why a value is wrong; accurate lineage does not automatically explain why a request timed out.

### 14.2. Debugging Missing Records

If an event is missing at the sink:

- Verify whether the source read the record.
- Check filter/reject branches.
- Check operator errors/DLQ.
- Check demand/backpressure and buffers.
- Check cancellations/restarts.
- Check sink commits and transactions.

Event ID together with source position identifies the last boundary that saw the record.

## 15. Java 17 Example: Preserving Provenance Across Transformations

The example below illustrates an immutable envelope, source position, and transformation metadata. A map preserves event identity when only changing representation; a derive step creates a new event with a parent reference and deterministic ID.

Save as `RecordProvenanceDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public final class RecordProvenanceDemo {
    record SourcePosition(
            String system,
            String stream,
            int partition,
            long offset,
            Instant ingestedAt) {}

    record TransformationStep(
            String operatorId,
            String operatorVersion,
            Instant processedAt) {}

    record Provenance(
            List<SourcePosition> sources,
            List<String> parentEventIds,
            List<TransformationStep> steps) {
        Provenance {
            sources = List.copyOf(sources);
            parentEventIds = List.copyOf(parentEventIds);
            steps = List.copyOf(steps);
        }

        Provenance append(String operatorId, String version) {
            var updated = new java.util.ArrayList<>(steps);
            updated.add(new TransformationStep(
                    operatorId, version, Instant.now()));
            return new Provenance(sources, parentEventIds, updated);
        }
    }

    record Envelope<T>(
            String eventId,
            String correlationId,
            String causationId,
            String traceId,
            Instant eventTime,
            int schemaVersion,
            Provenance provenance,
            T payload) {}

    record RawOrder(String orderId, long amountCents) {}
    record NormalizedOrder(String orderId, long amountCents) {}
    record AuditEvent(String orderId, long amountCents, String status) {}

    static Envelope<NormalizedOrder> normalize(
            Envelope<RawOrder> input) {
        var output = new NormalizedOrder(
                input.payload().orderId(),
                input.payload().amountCents());

        // Same logical event: preserve event and correlation identity.
        return new Envelope<>(
                input.eventId(),
                input.correlationId(),
                input.causationId(),
                input.traceId(),
                input.eventTime(),
                2,
                input.provenance().append("normalize-order", "2"),
                output);
    }

    static Envelope<AuditEvent> deriveAuditEvent(
            Envelope<NormalizedOrder> parent,
            String operatorId,
            int childIndex) {
        String material = parent.eventId()
                + ":" + operatorId
                + ":" + childIndex;
        String childId = UUID.nameUUIDFromBytes(
                material.getBytes(StandardCharsets.UTF_8)).toString();

        var provenance = new Provenance(
                parent.provenance().sources(),
                List.of(parent.eventId()),
                parent.provenance().steps())
                .append(operatorId, "1");

        return new Envelope<>(
                childId,
                parent.correlationId(),
                parent.eventId(),
                parent.traceId(),
                parent.eventTime(),
                1,
                provenance,
                new AuditEvent(
                        parent.payload().orderId(),
                        parent.payload().amountCents(),
                        "NORMALIZED"));
    }

    public static void main(String[] args) {
        var source = new SourcePosition(
                "kafka",
                "orders",
                2,
                98125L,
                Instant.now());
        var provenance = new Provenance(
                List.of(source),
                List.of(),
                List.of());
        var input = new Envelope<>(
                "evt-100",
                "order-42",
                null,
                "4bf92f3577b34da6a3ce929d0e0e4736",
                Instant.parse("2026-12-06T10:15:00Z"),
                1,
                provenance,
                new RawOrder("order-42", 12_500));

        var normalized = normalize(input);
        var audit = deriveAuditEvent(
                normalized, "audit-normalized-order", 0);

        System.out.println("source event = " + input.eventId());
        System.out.println("normalized event = " + normalized.eventId());
        System.out.println("audit event = " + audit.eventId());
        System.out.println("audit parent = "
                + audit.provenance().parentEventIds());
        System.out.println("source position = "
                + audit.provenance().sources());
    }
}
```

### 15.1. Meaning of the Example

- `normalize` only changes the representation of the same event, so it preserves the event ID.
- `deriveAuditEvent` produces a new event, so it assigns a distinct ID.
- Causation ID points to the direct parent event.
- Provenance retains source positions and transformation steps.
- Correlation ID continues linking the new event to the business flow.

`UUID.nameUUIDFromBytes` in the example creates a deterministic ID from the input string using a name-based UUID mechanism. This is illustrative; production needs appropriate namespaces, canonical encoding, operator versions, and a collision policy. Do not put sensitive data directly into ID-generation material.

### 15.2. Note on Trace Context

The example keeps `traceId` to illustrate linking execution context. Applications using OpenTelemetry should use the official API/context propagation to create spans and inject/extract W3C Trace Context; do not hand-craft span IDs or edit `traceparent` manually.

## 16. Structured Logging and Querying Example

A log event should use stably named fields:

```json
{
  "level": "INFO",
  "message": "record_processed",
  "event_id": "evt-100",
  "correlation_id": "order-42",
  "operator_id": "normalize-order",
  "operator_version": "2",
  "source_system": "kafka",
  "source_stream": "orders",
  "source_partition": 2,
  "source_offset": 98125,
  "attempt": 1,
  "result": "SUCCESS"
}
```

Investigative queries can filter by:

- `event_id` to find a single record.
- `correlation_id` to find a business flow.
- `source_stream` + `partition` + `offset` to find a source position.
- `operator_id` + `result` to inspect errors by operator.
- `trace_id` to open the distributed trace.

If the log backend supports structured queries, query by fields instead of parsing message strings.

## 17. Metadata Security and Privacy

Metadata can be sensitive even without carrying payloads:

- Correlation IDs may expose order IDs or customer relationships.
- Source URIs may expose internal bucket/path names.
- Partition/offset values may reveal system structure.
- Trace attributes may inadvertently contain emails, tokens, or query parameters.

Apply:

1. Collect only fields needed for operations.
2. Never log secrets/tokens or sensitive payloads.
3. Mask/hash business identifiers if needed.
4. Restrict access to logs, traces, and lineage stores.
5. Set retention matching domain requirements.
6. Control export and sharing of traces/logs.
7. Avoid predictable IDs if they become public references.

Do not use a plain hash to hide data from a small value domain without a proper secret/salt; attackers can reverse it via dictionary lookup.

## 18. Metadata Performance and Overhead

Every metadata field carries serialization, memory, network, and storage costs. A pipeline handling millions of records per second should not carry an unbounded lineage list inside every record.

Control mechanisms:

- Use compact IDs and efficient encodings.
- Avoid copying large metadata across every transformation.
- Use immutable envelopes or safe shared structures.
- Store detailed lineage in a separate store when needed.
- Use summaries for aggregates.
- Apply policy-based sampling for tracing.
- Keep metric labels bounded in cardinality.
- Measure logging and serialization overhead.

### 18.1. Tracing Does Not Need a Span per Record in Every Pipeline

At high throughput, creating a span per record can be very expensive. Use batch/operator spans, attach event IDs selectively to logs or span events, and apply sampling. If full auditing is required, persist provenance separately instead of relying solely on a sampled/short-retention trace backend.

### 18.2. Do Not Sacrifice Investigation Capability When Optimizing

If reducing metadata, determine which investigative questions must still be answerable. For example, an aggregate may omit the full parent list but must retain a lineage reference and key/window/source range.

## 19. Testing Propagation and Provenance

Test metadata as part of the data contract:

| Test | What to Verify |
| --- | --- |
| Source ingestion | Stable event ID and accurate source position. |
| Map representation | Event ID/correlation ID preserved properly. |
| Derived event | New ID assigned and correct parent/causation reference. |
| Split | Each child has a distinct ID, deterministic per policy. |
| Join | Output retains lineage of all required parents. |
| Aggregate | Contains key/window/count and lineage reference. |
| Async boundary | Context neither lost nor leaked between requests. |
| Retry/replay | Event ID preserved, attempt ID differentiated. |
| Sink | Output ID and commit metadata are queryable. |
| Privacy | No secrets or forbidden fields logged. |

### 19.1. Timing-Independent Tests

Do not use sleep hoping context has propagated. Use futures/latches or test executors to await callbacks and assert metadata after synchronization boundaries.

### 19.2. Deterministic ID Tests

For derived IDs, identical parent/operator/version/child key must yield the same ID given identical inputs. Different inputs must yield different IDs per the chosen collision policy.

### 19.3. Lineage Completeness Tests

For joins, verify all required parents appear. For aggregates, verify the lineage reference is retrievable and graph/operator version is not missing.

## 20. Debugging Workflows by Problem Type

### 20.1. Wrong Output Value

1. Find the output event ID.
2. Read the operator/graph version.
3. Trace parent IDs.
4. Check source position and schema version.
5. Re-run the transformation with saved input if permitted.
6. Compare outputs step by step.

### 20.2. Missing Record

1. Find the event ID at the source.
2. Verify whether the source offset/position was read.
3. Check filter/reject reasons.
4. Check error branches/DLQ.
5. Check cancellations, restarts, and checkpoints.
6. Verify sink commits.

### 20.3. Duplicate Output

1. Group outputs by event ID/idempotency key.
2. Compare source positions and attempt history.
3. Check retries/replays.
4. Check sink transactions/commits.
5. Verify deduplication scope and retention.

### 20.4. High Latency

1. Find trace ID/correlation ID.
2. Inspect the slowest span.
3. Use event ID to link trace to record.
4. Check queue/partition lag and backpressure.
5. Compare event time, ingestion time, and processing time.

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using business key as event ID | Cannot distinguish multiple events for the same entity. | Use a dedicated event ID. |
| Generating a new event ID per retry | Deduplication fails to recognize replays. | Keep ID stable; use a separate attempt ID. |
| Using trace ID as event ID | A single trace may contain many records. | Separate execution identity from data identity. |
| Not preserving source position | Cannot trace back to the original record. | Store source-specific position. |
| Dropping metadata in Map | Breaks lineage between operators. | Standardize envelope/propagation contracts. |
| Using parent's ID for all Split children | Cannot distinguish child outputs. | Assign child IDs and parent references. |
| Storing only one parent in Join | Loses origin of other inputs. | Store multi-parent lineage. |
| Embedding all parent IDs in Aggregate payloads | Metadata bloat. | Use lineage store/reference or summary. |
| Using ThreadLocal as sole context source | Context lost or leaked across async boundaries. | Pass context explicitly/via instrumentation. |
| Logging full payloads | Data leakage and increased cost. | Log IDs, reason codes, and minimal metadata. |
| Using event ID as a metric label | Metrics cardinality spikes. | Keep IDs in logs/traces; bound metric dimensions. |
| Treating traces as lineage | Cannot trace data after trace retention expires. | Persist durable provenance separately. |

## 22. Record Observability Design Process

### Step 1 — Define Operational Questions

Clarify whether you need to locate a single event, a business flow, a slow operation, or the origin of an output.

### Step 2 — Choose IDs by Role

Define event ID, correlation ID, causation ID, trace ID, span ID, business key, and attempt ID.

### Step 3 — Define Source Position

Record system/stream/partition/offset or file/database/API references appropriate for the source.

### Step 4 — Standardize the Envelope

Select fields, data types, schema versions, and nullability rules. Keep metadata immutable or update it via explicit functions.

### Step 5 — Define Propagation per Operator

Document how map, filter, split, join, aggregate, and sink preserve/generate/summarize metadata.

### Step 6 — Integrate Tracing and Logging

Propagate W3C trace context across service boundaries; log structured fields containing event/correlation/source/operator IDs.

### Step 7 — Manage Privacy and Retention

Mask sensitive fields, restrict access, and configure retention for logs/traces/lineage.

### Step 8 — Control Cost

Measure metadata size, log volume, trace sampling, and metric cardinality.

### Step 9 — Test Propagation

Test retries, replays, splits, joins, aggregates, async context, and sink commits.

### Step 10 — Standardize Investigation Procedures

Document how to trace from sink output back to parents, source position, operator version, and traces.

## 23. Self-Assessment Exercises

**Exercise A — Event ID.** Why should the event ID stay the same when the same message is replayed after an error?

**Hint:** To recognize the same logical event, supporting deduplication and idempotency.

**Exercise B — Correlation ID.** One order has four distinct events. How should their event IDs and correlation IDs be set?

**Hint:** Each event gets its own event ID; events belonging to the same business flow can share a correlation ID.

**Exercise C — Trace ID.** Why should a trace ID not be used as an event ID?

**Hint:** One trace can span multiple events/operations; trace identity describes execution, not a logical record.

**Exercise D — Causation.** A join output is created from two events. Is one causation ID sufficient?

**Hint:** No. You need parent event IDs or a lineage relation containing both inputs.

**Exercise E — Split.** One event produces three children. Why not assign the same event ID to all three?

**Hint:** Because each child is a distinct output that must be distinguished; store the shared parent ID and distinct child IDs.

**Exercise F — Aggregate.** Why not embed millions of parent IDs inside an aggregate output?

**Hint:** Metadata becomes too large. Use a lineage reference, offset range, key/window/count, or summary.

**Exercise G — Async context.** Why can `ThreadLocal` lose the correlation ID when using an executor?

**Hint:** Callbacks can run on a different thread; `ThreadLocal` does not automatically propagate context across all async boundaries.

**Exercise H — Observability.** Why is an event ID suitable as a log field but usually unsuitable as a metric label?

**Hint:** Event IDs have very high cardinality, straining metrics storage and queries. Metrics should use bounded-domain dimensions.

## 24. Key Takeaways

**Effective record tracking requires separating event identity, business correlation, causation, distributed traces, and source position.** Event ID identifies a logical record; correlation ID links a business flow; causation ID captures parent-child relationships; trace/span IDs track execution; source position traces back to the origin.

Carry metadata through the pipeline via an envelope with explicit schema and propagation rules. Maps, splits, joins, and aggregates require different lineage handling. Structured logs and traces aid investigation, while durable provenance/lineage supports tracing data origins even after traces expire. Control privacy, cardinality, and metadata overhead so observability stays useful without overloading the pipeline.
