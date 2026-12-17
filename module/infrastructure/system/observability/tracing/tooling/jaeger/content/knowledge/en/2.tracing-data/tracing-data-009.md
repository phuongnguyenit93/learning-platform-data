# Mapping OpenTelemetry Terms to Tags, Logs, and References in Legacy Jaeger Formats

OpenTelemetry (OTel) and Jaeger describe the same distributed tracing activity, yet their data models use different field names and structures. When reading traces exported from legacy Jaeger versions, integrating compatible systems, or translating data between formats, you need to understand which `tag`, `log`, `reference`, or `process` info in the Jaeger model corresponds to an OTel attribute or concept.

Jaeger v2 is built on the OpenTelemetry Collector. Jaeger v2's modern pipeline ingests traces via OTLP and processes data using OpenTelemetry concepts. The terms `Process`, `Tag`, `Log`, and `Reference` in this article describe the legacy Jaeger model, commonly seen in Jaeger Thrift and compatibility APIs. They are helpful when reading historical data or working with format translators; do not assume every trace passing through Jaeger v2 must be converted into the legacy model.

## 1. Two Data Models

In OpenTelemetry, a trace consists of multiple spans. Each span has identifiers, a name, start and end times, a parent relationship, a span kind, status, attributes, events, and links. Information about the service or process generating the span resides in `Resource`; information about the measurement library resides in `InstrumentationScope`.

In the legacy Jaeger model, a `Span` typically has the following primary fields:

| Jaeger Field | Meaning |
| --- | --- |
| `traceID`, `spanID` | Trace and span identifiers |
| `operationName` | Name of the operation the span represents |
| `startTime`, `duration` | Start time and duration; the Thrift model uses microseconds |
| `references` | Relationships to other spans, such as `CHILD_OF` or `FOLLOWS_FROM` |
| `tags` | Key–value pairs describing the span |
| `logs` | Event records attached to the span, each with a timestamp and a list of fields |
| `process` | Service/process generating the span, consisting of `serviceName` and process tags |

Three structures to distinguish:

- **Tag** is structured key–value data. A Jaeger tag has `key`, `type`, and `value`; common types include string, boolean, integer, float, and binary data.
- **Log** in the Jaeger model is an event attached to a span, not a standalone application log line. It has a `timestamp` and a list of key–value `fields`.
- **Reference** describes the relationship between the current span and a referenced span via a relationship type plus the target's `traceID` and `spanID`.

## 2. General Mapping Table

| OpenTelemetry Concept | Legacy Jaeger Representation | Notes |
| --- | --- | --- |
| `Resource` attribute `service.name` | `process.serviceName` | This is the service name used to group traces by service in Jaeger. |
| Other Resource attributes | `process.tags` | Examples: `service.version`, `deployment.environment.name`, `service.instance.id`. |
| `Span.name` | `operationName` | Span operation name. |
| `trace_id`, `span_id` | `traceID`, `spanID` | Preserves logical identifiers; wire encoding may differ. |
| `parent_span_id` | Reference of type `CHILD_OF` | Represents the direct parent span. |
| `SpanKind` | `span.kind` tag | Common values: `internal`, `server`, `client`, `producer`, `consumer`. |
| Span attributes | `span.tags` | Each attribute becomes a tag if its data type is supported by the converter. |
| Span events | `span.logs` | Event name is usually placed in field `event`; event attributes become additional fields. |
| Span links | Reference, usually `FOLLOWS_FROM` | Reference preserves the linked span's IDs; link attributes may not be fully preserved. |
| Span status | Tag representing status/error | Legacy model has no direct status field equivalent; tag conventions depend on the converter. |
| `InstrumentationScope` | No direct equivalent in legacy Jaeger model | Some converters preserve scope name/version via tags; some may omit them. |

The table above describes common mappings. Specific tag names, handling of complex values, and metadata retention also depend on exporter, translator, and target format versions. When exact compatibility is required, verify the running converter version and test with a sample trace.

## 3. Resource Becomes Process and Process Tags

`Resource` describes the entity producing telemetry. In legacy Jaeger, the corresponding part is grouped into the `Process` object attached to spans.

- `service.name` is used as `process.serviceName`.
- Other Resource attributes typically become `process.tags`.
- Values such as service version, deployment environment, region, and instance identifier typically reside in process tags.

Resource example:

```yaml
service.name: checkout-api
service.version: "2.4.1"
deployment.environment.name: production
service.instance.id: checkout-api-7c9d
```

In the legacy Jaeger model, the data can be conceptually represented as follows:

```json
{
  "process": {
    "serviceName": "checkout-api",
    "tags": [
      {"key": "service.version", "type": "string", "value": "2.4.1"},
      {"key": "deployment.environment.name", "type": "string", "value": "production"},
      {"key": "service.instance.id", "type": "string", "value": "checkout-api-7c9d"}
    ]
  }
}
```

This is the first place to check when Jaeger displays a service as `unknown_service` or traces are not grouped under the expected service name: confirm the SDK set `service.name` in Resource and receivers/processors did not drop or overwrite it. Do not place `service.name` as a span tag when your goal is to identify the process's service.

`InstrumentationScope` describes the library or instrumentation scope creating spans, such as package name and library version. The legacy Jaeger model has no standalone scope field equivalent to the modern OTel structure. If you need to retain this metadata when exporting to a legacy format, confirm whether your translator converts it into tags; do not assume every exporter preserves it.

## 4. Span Attributes Become Span Tags

`Span.attributes` describe details of an operation, such as HTTP method, response code, database query name, or order identifier. In the legacy Jaeger model, they are typically converted into `tags` on the span itself.

Example:

```yaml
name: GET /orders/{orderId}
kind: SERVER
attributes:
  http.request.method: GET
  http.route: /orders/{orderId}
  http.response.status_code: 200
  user.tier: premium
```

The corresponding tags can be represented as:

```json
[
  {"key": "span.kind", "type": "string", "value": "server"},
  {"key": "http.request.method", "type": "string", "value": "GET"},
  {"key": "http.route", "type": "string", "value": "/orders/{orderId}"},
  {"key": "http.response.status_code", "type": "int64", "value": 200},
  {"key": "user.tier", "type": "string", "value": "premium"}
]
```

Key points to remember:

1. `SpanKind` is a structural property of a span in OTel, yet is typically expressed via the `span.kind` tag in the legacy Jaeger model. Values `server` and `client` distinguish the perspectives of two spans in the same request.
2. Tag data types matter. For example, HTTP status codes are integers; do not convert them to strings if queries or filters expect numeric types.
3. Array attributes or complex structures may be serialized as strings, transformed by custom rules, or dropped. Do not assume every OTel type has an exact equivalent in legacy Jaeger tags.
4. Attribute names are usually preserved as-is. When switching semantic conventions, check actual key names in traces before updating Jaeger queries or dashboards.

Span status also warrants attention. OTel has `Unset`, `Ok`, and `Error`, along with a status description. The legacy Jaeger model lacks a dedicated status field in that span structure. A translator may represent status via tags such as `error=true`, `otel.status_code`, or `otel.status_description`; exact conventions depend on the exporter. Therefore, if UI views or alerts rely on an `error` tag, inspect actual output data rather than assuming every span with OTel status `Error` definitely carries that exact tag.

## 5. Span Events Become Jaeger Logs

An OTel event is a named, timestamped occurrence with an attribute set attached to a span's lifecycle. In the legacy Jaeger model, an event is typically converted into an element of the span's `logs`. The event time becomes `timestamp`; the event name and its attributes become `fields`.

OTel event example:

```yaml
name: exception
timestamp: 2026-12-08T10:15:30.125Z
attributes:
  exception.type: TimeoutError
  exception.message: payment provider timed out
  exception.stacktrace: "..."
```

Conceptual Jaeger representation:

```json
{
  "logs": [
    {
      "timestamp": 1796724930125000,
      "fields": [
        {"key": "event", "type": "string", "value": "exception"},
        {"key": "exception.type", "type": "string", "value": "TimeoutError"},
        {"key": "exception.message", "type": "string", "value": "payment provider timed out"},
        {"key": "exception.stacktrace", "type": "string", "value": "..."}
      ]
    }
  ]
}
```

The `timestamp` value in the example is Unix time in microseconds to illustrate the legacy Jaeger model; the translator handles converting from OTel's time unit to the target unit. Do not treat the illustrative number as a fixed timestamp.

Do not confuse these `logs` with application logs sent via a separate logging pipeline. They are events inside the span, so they appear with the trace only if recorded by the SDK and preserved by the converter. If the span is present but events are missing, check whether instrumentation created the event, whether processors filtered events, and whether the translator supports converting events to logs.

## 6. Parent Spans and Span Links Become References

`Reference` in legacy Jaeger describes the current span's relationship to another span. Two common types are:

- `CHILD_OF`: the current span is a child of the referenced span. This represents OTel's direct parent relationship via `parent_span_id`.
- `FOLLOWS_FROM`: the current span follows or causally depends on the referenced span. Span links are typically mapped to this type when converting to the legacy Jaeger model.

Example of a span with `parent_span_id`:

```json
{
  "references": [
    {
      "refType": "CHILD_OF",
      "traceID": "4bf92f3577b34da6a3ce929d0e0e4736",
      "spanID": "00f067aa0ba902b7"
    }
  ]
}
```

Span links differ from parents. A span can link to a span in another trace, or to multiple spans, without making those spans direct parents. When converting links to `FOLLOWS_FROM`, the reference keeps target trace/span IDs but may not preserve all attributes attached to the link. Therefore:

- Use `parent_span_id`/`CHILD_OF` to build the parent–child tree.
- Use links/`FOLLOWS_FROM` to understand supplementary links or dependencies.
- Do not blindly convert every link into a parent–child relationship; doing so creates an inaccurate trace structure.
- If business logic depends on link attributes, verify whether your translator retains them or if a supplementary representation is needed.

## 7. Putting the Components Together

Suppose OTel creates a `POST /payments` span from service `checkout-api`. The span has a Resource, a parent, several attributes, and an error event. When exported to the legacy Jaeger model, the data shape might resemble the following abbreviated example:

```json
{
  "traceID": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanID": "00f067aa0ba902b7",
  "operationName": "POST /payments",
  "startTime": 1796724930000000,
  "duration": 125000,
  "references": [
    {
      "refType": "CHILD_OF",
      "traceID": "4bf92f3577b34da6a3ce929d0e0e4736",
      "spanID": "b9c7c989f97918e1"
    }
  ],
  "tags": [
    {"key": "span.kind", "type": "string", "value": "server"},
    {"key": "http.request.method", "type": "string", "value": "POST"},
    {"key": "http.response.status_code", "type": "int64", "value": 503},
    {"key": "error", "type": "bool", "value": true}
  ],
  "logs": [
    {
      "timestamp": 1796724930125000,
      "fields": [
        {"key": "event", "type": "string", "value": "exception"},
        {"key": "exception.type", "type": "string", "value": "TimeoutError"},
        {"key": "exception.message", "type": "string", "value": "payment provider timed out"}
      ]
    }
  ],
  "process": {
    "serviceName": "checkout-api",
    "tags": [
      {"key": "service.version", "type": "string", "value": "2.4.1"},
      {"key": "deployment.environment.name", "type": "string", "value": "production"}
    ]
  }
}
```

This is an illustrative example of data structure and placement, not an OTLP payload or a Jaeger v2 configuration you can send directly. Timestamp and duration in the legacy Jaeger model are expressed in microseconds. The `error` tag is also an illustrative convention; verify the exact rules produced by your actual exporter.

## 8. Where Does This Mapping Appear in Jaeger v2?

In Jaeger v2, the trace path can be pictured as follows:

```mermaid
flowchart LR
    A[Application using OTel SDK] -->|OTLP| B[Jaeger v2 receiver]
    B --> C[Collector processors]
    C --> D[Storage exporter]
    D --> E[Trace storage]
    E --> F[Jaeger Query and UI]
    C -.-> G[Legacy format compatibility converter]
    G -.-> H[Jaeger Span: Process, tags, logs, references]
```

In a modern pipeline, prefer keeping data in the OTel model throughout the receivers, processors, and storage exporters supported by Jaeger v2. Converting `Resource` into `Process`, events into `Log`, or links into `Reference` is relevant only when a compatibility boundary requires the legacy Jaeger model. This avoids confusion between native OTel concepts and how a particular translator serializes data.

When configuring an OTLP ingestion pipeline, ensure the receiver is wired into the traces pipeline, processors do not inadvertently strip Resource attributes or events, and the exporter writes data to the target storage. Setting `service.name` properly in Resource is especially critical because it serves as the foundation for service identification. If exporting to a legacy Jaeger system, verify span link conversion, event attributes, tag types, and status handling separately.

## 9. Diagnosing Missing or Unexpected Data

When a trace displays differently from the original OTel data, check where the data is expected to live:

| Symptom | Where to Check |
| --- | --- |
| Service named `unknown_service` or misgrouped | Does Resource have `service.name`; did a processor modify/delete Resource attributes |
| Service version or environment missing | Is the value in Resource or Span attributes; does the translator retain process tags |
| HTTP/database attributes missing | Did the SDK record span attributes; were tags filtered, retyped, or renamed |
| Exceptions/events missing | Did the SDK record events; do processors and translator retain events with timestamps/fields |
| Trace tree broken | Are `trace_id`, `span_id`, `parent_span_id` consistent; is the `CHILD_OF` reference preserved |
| Link relationships vanished | Does the translator support Span links; are `FOLLOWS_FROM` references and link attributes retained |
| Failing spans not recognized | Check OTel status and actual output tags; do not assume every exporter generates `error=true` |
| Whole spans or part of trace missing | Check SDK/Collector sampling, processor filters, exporter queues, send errors, and storage limits |

Sampling must be examined separately from format mapping. If a span was dropped before reaching Jaeger, no `tag`, `log`, or `reference` conversion can recover it. Similarly, batching or retries help handle load and transient failures but cannot restore data dropped by a processor.

A short verification workflow for integration:

1. Generate a test trace with `service.name`, one parent–child span pair, a few span attributes, one event, and one span link.
2. Send the trace through the exact OTLP endpoint and traces pipeline in use.
3. Inspect the trace in Jaeger Query/UI: confirm service, operation, tags, events, and span relationships appear correctly.
4. If exporting to a legacy Jaeger format, inspect the post-translator payload to confirm `process`, `tags`, `logs`, and `references`.
5. Repeat with error status, numeric attributes, array attributes, and cross-trace links to uncover conversion limits.

## 10. Key Takeaways When Reading Legacy Jaeger Data

- Resource describes the service/process; in the legacy model, look under `process.serviceName` and `process.tags`.
- Span attributes typically reside in `span.tags`; keep keys and data types intact when querying.
- Span events typically reside in `span.logs`; each log has a timestamp and fields.
- Parent spans are represented by `CHILD_OF` references; span links are usually represented by `FOLLOWS_FROM` and may lose link metadata.
- Status and InstrumentationScope have no one-to-one mapping in the legacy Jaeger model; check your exporter/translator rules.
- Jaeger v2 favors OpenTelemetry- and OTLP-based pipelines. Use the `Process`/`Tag`/`Log`/`Reference` mental model only when reading legacy data or handling compatibility boundaries.

Understanding these rules separates instrumentation errors, pipeline errors, and format conversion losses. When diagnosing, trace where data is created, processed, and serialized to pinpoint exactly which attribute or relationship changed.
