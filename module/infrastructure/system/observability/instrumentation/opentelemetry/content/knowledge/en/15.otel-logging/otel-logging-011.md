# Preventing Duplicate Sending When Using Both an Appender and Collecting the Same File

A Java/Spring Boot application can send logs to OpenTelemetry through two independent paths: a logging appender sending log records over OTLP, and the OpenTelemetry Collector reading log files written by the application. If both paths pick up the same event and send it to the same backend, the backend will receive two records for a single log call. This is a common pipeline configuration mistake when migrating from file collection to OTLP or when enabling an appender without disabling the file receiver.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, it is necessary to clearly define which source owns each log stream. This lesson describes both pipelines, how to choose a single collection path, intentional stream splitting, illustrative Collector configurations, the effects of file rotation/checkpointing, and how to verify duplicate ingestion in a Spring Boot environment.

## 1. Two Pipelines Can Read the Same Event

A single `logger.info(...)` call in an application can be processed by multiple logging framework appenders. For example, Logback may both write the event to a rolling file and forward the event through an OpenTelemetry appender. Meanwhile, the Collector may tail that very rolling file using the `filelog` receiver.

Two distinct collection paths:

```mermaid
flowchart TD
    A[logger.info event] --> B[SLF4J / Logback]
    B --> C[File appender]
    B --> D[OpenTelemetry appender]
    C --> E[Application log file]
    E --> F[Collector filelog receiver]
    D --> G[OpenTelemetry Logs SDK]
    G --> H[OTLP exporter]
    F --> I[Collector logs pipeline]
    H --> I
    I --> J[Logs backend]
```

If both the appender and the file receiver feed that event into one logs pipeline or two pipelines exporting to the same backend, the record can appear twice. One copy may carry trace/span context directly from the logging integration; the other copy may carry file path, parser attributes, or other metadata. Differences in metadata do not mean they are two different business events.

The same situation occurs when an application both sends logs via an OTLP appender and writes to stdout while the Collector or an agent also collects container stdout. Check all inputs that may be collecting from the same source, not just file receivers.

## 2. Distinguishing the Two Collection Paths

| Collection Path | Input Source | Reading Component | Next Destination |
|---|---|---|---|
| Direct appender | Log events from SLF4J/Logback/Log4j2 | OpenTelemetry appender/bridge | Logs SDK, OTLP exporter, Collector |
| File collection | Text/JSON lines written to file | Collector `filelog` receiver | Collector processors and exporter |
| Stdout collection | Application log lines written to stdout/stderr | Agent or corresponding Collector receiver | Logs pipeline |

The appender operates at the moment the logging framework emits an event. It can preserve severity, body, attributes, and trace context supported by the integration. A file receiver reads data already serialized to text/JSON; the Collector needs parsers to recover timestamp, severity, and required fields.

The two paths can produce different metadata. For instance, an appender can put trace ID/span ID into LogRecord fields, whereas a file parser can only read fields written into the JSON. If both records appear in the backend, trace correlation may exist on one record while missing on the other.

## 3. Choosing One Owner for Each Log Stream

For the same logger category and the same event, pick one official path to deliver records to the backend.

### 3.1. Choosing an appender sending OTLP

This model fits when you want to send structured LogRecords from the logging framework via the OpenTelemetry Logs SDK. The application can continue writing local files for debugging or host retention, provided the Collector does not tail that file to re-send the same log stream to the backend receiving OTLP.

```mermaid
flowchart LR
    A[Spring Boot logger] --> B[File appender for local use]
    A --> C[OpenTelemetry appender]
    C --> D[Logs SDK]
    D --> E[OTLP]
    E --> F[Collector OTLP receiver]
    F --> G[Logs backend]
```

In this model:

- Configure an appender/bridge compatible with your OpenTelemetry Java and logging framework versions.
- Point to one OTLP endpoint and configure the Logs SDK processor/exporter.
- If a file is still written, exclude that file from any `filelog` receiver exporting to the same backend.
- If the Collector also collects stdout, check whether a console appender writes the same events and exclude the duplicated source.
- Verify trace context is attached to LogRecords when logs are emitted inside a current span.

### 3.2. Choosing Collector file reading

This model fits when the application already writes structured JSON logs to a file and the operations platform wants the Collector to manage tailing, parsing, checkpointing, and exporting. When choosing this path, do not also enable an OTLP appender to send the same logger category and events to that backend.

```mermaid
flowchart LR
    A[Spring Boot logger] --> B[File appender]
    B --> C[JSON log file]
    C --> D[Collector filelog receiver]
    D --> E[Parse and enrich]
    E --> F[OTLP exporter]
    F --> G[Logs backend]
```

In this model:

- Use a stable structured log format, ideally one JSON event per line.
- Configure the `filelog` receiver to read the exact target files.
- Parse timestamp, severity, and attributes from JSON per the application's schema.
- Use appropriate storage/checkpointing so the receiver tracks offsets across restarts.
- Do not send the same logger events via an OTLP appender to the same backend.

### 3.3. Both can be used if streams are cleanly separated

Both paths can coexist when they collect disjoint sets of events. For example, an appender sends selected audit events to an OTLP pipeline, while a file receiver collects only system logs from a separate file. The condition is that the boundary must be explicit and verifiable.

You can separate by:

- Distinct logger categories, such as `com.example.audit` and `com.example.application`.
- Separate file paths, with each file containing only one event group.
- Level or marker filters if supported by the logging framework and applied consistently.
- Separate pipelines/endpoints with different purposes and retention policies.

Do not rely merely on different filenames if both files are written by the same appender and contain all events. Nor rely on two pipelines exporting to two endpoints if both backends later merge data into the same store.

## 4. Collector Configuration When Choosing an OTLP Appender

When an appender sends log records via OTLP, the Collector needs an OTLP receiver in the logs pipeline. Minimal illustrative configuration:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:

exporters:
  otlphttp/logs-backend:
    endpoint: http://logs-backend:4318

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/logs-backend]
```

This is an illustrative configuration; configure TLS, authentication, retries, and endpoints per your actual backend. In this architecture, do not list the same application file in a `filelog` receiver of a pipeline sending to the same backend. If the Collector uses multiple logs pipelines, check whether shared receivers/exporters create unintended loops or duplicates.

## 5. Collector Configuration When Choosing the filelog Receiver

When files are the primary source, the Collector reads the file and exports log records after parsing. The example below illustrates a JSON file with one log event per line:

```yaml
receivers:
  filelog/checkout:
    include:
      - /var/log/checkout/checkout.json
    start_at: end
    include_file_path: true
    operators:
      - type: json_parser
        parse_from: body
        timestamp:
          parse_from: attributes.timestamp
          layout: '%Y-%m-%dT%H:%M:%S.%L%z'
        severity:
          parse_from: attributes.level

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:

exporters:
  otlphttp/logs-backend:
    endpoint: http://logs-backend:4318

service:
  pipelines:
    logs:
      receivers: [filelog/checkout]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/logs-backend]
```

The example assumes the file contains `timestamp` and `level` fields matching the parser. The timestamp format must match actual data. The `filelog` receiver belongs to Collector distributions that include this component, usually contrib or custom distributions; confirm the component is present in your deployed binary/container.

`start_at: end` makes the receiver start at the end of the file when no saved offset exists, so old lines are not re-read on initial startup. When historical ingestion is needed, `beginning` can be chosen, bearing in mind that starting without a checkpoint can re-read old data. In production, configure durable storage/checkpointing if offsets must persist across restarts.

If the application writes simultaneously to a JSON file and stdout, check whether the Collector has another receiver collecting stdout. A single file receiver does not guarantee no duplicates if the same events also go through a container log receiver.

## 6. Logging Framework Configuration in Spring Boot

Spring Boot typically uses the SLF4J facade with Logback by default, though applications can use Log4j2 or another backend. A logger can have multiple appenders attached; therefore inspect all appenders attached to specific loggers and the root logger.

Example of a structure that can cause duplicates:

```text
Root logger
  ├── ConsoleAppender  -> stdout -> Collector container log receiver
  ├── RollingFileAppender -> checkout.json -> Collector filelog receiver
  └── OpenTelemetry appender -> Logs SDK -> OTLP -> Collector
```

If all three branches send the same event to the backend, one log call can generate three records. Do not assume there is only one appender, as configurations can be inherited from the root logger or added by Spring profiles, libraries, and environment configs.

Before enabling an OTLP appender:

1. Inspect `logback-spring.xml`, `logback.xml`, or the application's actual logging framework configuration.
2. See which appenders are attached to the root logger and specific logger categories.
3. Check which files and stdout/stderr streams the Collector/agent collects.
4. Decide which source will be exported to the backend for each log group.
5. Remove duplicate collection paths or set filters so the two event sets are disjoint.

Class names and declaration syntax for the OpenTelemetry appender depend on the integration and version. Follow the guide for the exact installed artifact; avoid copying an appender class from a different version without verifying compatibility.

## 7. File Rotation, Checkpointing, and Re-reading Data

Even with a single `filelog` receiver, file rotation and checkpoint configuration can cause a log line to be re-read or missed. This differs from an appender and file receiver both sending an event, but the symptom in the backend can look like duplicate ingestion.

Factors to consider:

- **`start_at`:** determines where to start when the receiver has no saved offset. `beginning` can re-read the entire file; `end` starts from the end of the file.
- **Checkpoint/storage:** persisting offsets lets the receiver resume reading after a restart. If storage state is deleted or ephemeral, the receiver may re-read old data.
- **Rotation:** the application may rename the current file and create a new one; the receiver must track both old and new files properly.
- **Glob overlap:** two receivers or two include patterns may match the same file.
- **Multiple Collector agents:** two instances tailing a shared volume can send the same content.
- **Multiline:** multi-line stack traces must be combined into one event; a wrong parser can create multiple records or split one event into pieces.

If durable file reading across restarts is needed, configure the `file_storage` extension and reference it from the receiver per your Collector version's schema. Ensure the checkpoint directory resides on a durable volume with proper write permissions. Do not share the same checkpoint file across unrelated receivers unless the configuration supports sharing that state.

## 8. Identifying Duplicate Ingestion

To determine whether two records represent the same event, compare multiple properties rather than body alone. An event may be serialized differently by an appender than by a file parser yet originate from the same logging call.

Helpful indicators:

- Identical body or message.
- Nearly identical event timestamps.
- Same severity and logger category.
- One record has OTLP/appender metadata, while the other has `log.file.path` or file receiver attributes.
- Both records appear at nearly equal rates after enabling an additional pipeline.
- Same Trace ID/span ID if both paths preserve correlation.

You can emit a test log event with a unique marker in staging, then check how many copies the backend receives and inspect each copy's metadata. Do not use sensitive data or user IDs as markers.

### 8.1. Do not rely on body-based deduplication

Two legitimate log events can share the same body, e.g., many requests logging `Cache miss`. If the backend drops every record with a matching body and near-identical timestamp, it may accidentally delete valid events.

Deduplication is only more reliable when a stable event identifier is generated at the source and preserved across every collection path. Even with an identifier, the backend must support idempotent processing/deduplication by that identifier. This is a supplementary measure for special cases, not a substitute for designing non-overlapping pipelines.

## 9. Intentional Stream Splitting Without Duplication

If an appender and file receiver must be used simultaneously, split by explicit event sets. Example:

| Log Group | Primary Source | Collection Path |
|---|---|---|
| Audit events | Logger category `com.example.audit` | OpenTelemetry appender to OTLP |
| Application diagnostics | File `checkout-app.json` | Collector `filelog` receiver |
| Access logs from proxy | Separate ingress/proxy file | Separate Collector `filelog` receiver |

In the example, audit events are not written to the file read by the diagnostics receiver; if they were still written to that same file, filtering by logger name on the appender side alone would not stop the file receiver from collecting them again. Similarly, Collector filters must be applied before export and rely on metadata that can distinguish them reliably.

Do not use simple severity filtering if both paths still receive the same levels. For example, if the appender sends only `ERROR` while the file receiver collects all log levels, every `ERROR` will still be duplicated. Split events using logger categories, markers, separate files, or disjoint routing keys.

## 10. Configuration Verification Checklist

Before production deployment:

1. List every appender on the root logger and important logger categories.
2. List every Collector receiver/agent collecting stdout, stderr, and files.
3. Diagram the flow of one event from logging call to backend.
4. Pick one primary path per event group.
5. Verify include patterns do not overlap and multiple agents do not tail the same file.
6. Check `start_at`, checkpoint storage, and file rotation.
7. Emit a unique test marker in staging and count records in the backend.
8. Compare Resource, scope, logger name, file path, timestamp, and trace context of the records.
9. Disable one collection path at a time to identify the source producing duplicates.
10. After fixing, test normal logs, exception stack traces, and multiline logs.

## 11. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Every log appears twice after enabling appender | OTLP appender and Collector `filelog` collect the same file | Pick one path or split into disjoint event sets |
| Log appears more than twice | Simultaneously collecting file, stdout, and OTLP | Audit all appenders and Collector receivers |
| Duplicates appear only after Collector restart | `start_at: beginning` or ephemeral checkpoint | Use persistent storage/checkpoint and verify offset |
| Duplicates during rotation | Multiple globs/receivers tracking old and new files | Audit include patterns, rotation, and ownership |
| Appender copy has trace ID but file copy lacks it | File format omits trace context or parser does not map field | Pick one primary source or add controlled JSON fields |
| Filter fails to prevent duplicates | Filter based on level while both paths collect that level | Split by logger, marker, or separate files |
| One multiline log becomes many records | Parser does not merge stack traces | Configure multiline operator matching actual format |

## 12. Implementation Workflow in Java/Spring Boot

1. Identify the logging framework and all active appenders across each Spring profile.
2. Identify which files and stdout/stderr streams the Collector/agent collects.
3. Choose either OTLP appender or file collection as the primary path for each log group.
4. If choosing the appender, exclude the same file/stream from Collector receivers sending to that backend.
5. If choosing file collection, do not enable an OTLP appender for the same logger events and same backend.
6. If both are needed, separate by logger category, marker, or dedicated file with disjoint filters.
7. Configure file rotation, `start_at`, checkpointing, and multiline parsing.
8. Use a test marker in staging to verify each event is ingested only once.
9. Check trace correlation, Resource, scope, severity, and body after selecting the pipeline.
10. Document the pipeline owner for each log group to avoid duplicates during deployment changes.

## 13. Key Takeaways

- An OTLP appender and a Collector `filelog` receiver are two independent paths that can capture the same log event.
- Writing files for local retention can still be kept when using an appender, provided the Collector does not re-send that same file to the same backend.
- If choosing file collection, do not enable an OTLP appender for the same event set and same backend.
- Both can be used when separating event groups by logger, marker, or dedicated files and ensuring disjoint sets.
- Also inspect stdout/stderr because console appenders can be collected by the Collector as well.
- `start_at`, checkpoints, file rotation, glob overlap, and multiple agents can cause re-reads or duplicate collection.
- Do not deduplicate solely by body/timestamp, as valid events may be dropped by mistake.
- Verify with a test marker and inspect record metadata at the backend before broad rollout.
