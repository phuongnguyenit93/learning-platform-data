# The LogRecord Model: Timestamp, Severity, Body, and Attributes

OpenTelemetry represents a log entry using a **LogRecord** structure with dedicated fields for timestamp, severity, body, attributes, and trace context. A structured model enables systems to analyze logs by data fields instead of having to re-parse an inconsistent text string.

In a Java/Spring Boot application, a log record can be created directly via the OpenTelemetry Logs API or converted from SLF4J, Logback, Log4j, or JUL through an appropriate bridge/appender. Regardless of the emitting source, data entering the OpenTelemetry pipeline must preserve the clear semantics of each field.

## 1. What Components Make Up a LogRecord?

A LogRecord can carry the following main fields:

| Field | Meaning | Example |
| --- | --- | --- |
| Timestamp | Time when the event occurred according to the emitting source | Time when the order was confirmed |
| ObservedTimestamp | Time when the collection system observed the record | Time when the logging bridge received the log |
| SeverityText | Severity level in text form from the source | `WARN`, `INFO`, `ERROR` |
| SeverityNumber | Normalized severity level on the OpenTelemetry scale | `INFO` is typically 9 |
| Body | Main content of the log | `Order accepted` |
| EventName | Stable name of the event type, if present | `order.accepted` |
| Attributes | Key-value fields describing the event | `order.channel=mobile` |
| TraceId, SpanId, TraceFlags | Associated trace context | Current trace and span |
| Resource | Entity emitting the log | `service.name=order-service` |
| Instrumentation Scope | Library/component emitting telemetry | `com.example.orders` |

Not every field is required to have a value in every record. For example, a JVM startup log may not belong to any request and therefore has no TraceId or SpanId. A log from a legacy library may not provide a source Timestamp, in which case ObservedTimestamp helps preserve the time the system observed the record.

## 2. Timestamp and ObservedTimestamp

The two timestamp fields answer two different questions:

- **Timestamp:** when the event was recorded as having occurred according to the emitting source.
- **ObservedTimestamp:** when the OpenTelemetry system observed or ingested the record.

For example, a task emits a log at 10:00:00, but the logging bridge only passes the record into the pipeline at 10:00:02:

| Field | Illustrative value |
| --- | --- |
| Timestamp | 10:00:00 |
| ObservedTimestamp | 10:00:02 |

The difference can occur due to queues, batching, asynchronous processing, or latency in the logging pipeline. It is not necessarily a clock error.

Time in the OpenTelemetry data model is represented in Unix epoch nanoseconds. When reading OTLP JSON, 64-bit timestamp values are typically represented as integer strings.

### 2.1 When to use each timestamp?

If the application knows the time the event actually occurred, keep that time in Timestamp. ObservedTimestamp is useful for determining when the system received the log, especially when logs arrive late or are converted from another source.

If the source does not provide a Timestamp, the collection system can use ObservedTimestamp as a fallback timestamp when displaying or processing. Do not mechanically write the same value into both fields if event time and observation time can be kept separate.

### 2.2 Do not confuse log time with span time

A log record and a span have independent timestamps:

- A span has a start time and end time describing the duration of an operation.
- A log record has a timestamp describing a specific event inside or outside an operation.
- ObservedTimestamp describes when the collection system saw the log.

An error log can occur in the middle of a long span. The log's timestamp is neither the start time nor the end time of the span.

## 3. SeverityText and SeverityNumber

Severity expresses the severity or importance level of a log. OpenTelemetry has two fields:

- **SeverityText:** the original or textual severity label from the logging framework.
- **SeverityNumber:** a normalized numeric value so backends can compare and filter consistently.

SeverityNumber groups are divided into the following ranges:

| Group | SeverityNumber Range | Common Representative Value |
| --- | ---: | ---: |
| TRACE | 1–4 | 1 |
| DEBUG | 5–8 | 5 |
| INFO | 9–12 | 9 |
| WARN | 13–16 | 13 |
| ERROR | 17–20 | 17 |
| FATAL | 21–24 | 21 |
| Unspecified | 0 | 0 |

Values within the same group allow representing finer-grained levels if the emitting source supports them. For example, TRACE2 or DEBUG3 still belong to their respective groups but have higher numeric values within that range.

SeverityNumber is not an HTTP status code and is not the status of a span. A log with Severity ERROR does not automatically mean the current span has its status set to ERROR.

### 3.1 Mapping from logging frameworks

When a bridge converts logs from another framework, levels are typically mapped by semantics:

| Common Source Level | OpenTelemetry Group |
| --- | --- |
| SLF4J TRACE | TRACE |
| SLF4J DEBUG | DEBUG |
| SLF4J INFO | INFO |
| SLF4J WARN | WARN |
| SLF4J ERROR | ERROR |

Some frameworks have a separate FATAL level; when present, the bridge can map it to the FATAL group. Check the mapping of the bridge/appender you are using rather than assuming every integration maps identically.

Preserving SeverityText is useful when you need to know the exact source label. SeverityNumber helps backends normalize queries across multiple frameworks and services.

## 4. Body as the Main Content of the Record

Body holds the primary log content. In the OpenTelemetry Log Data Model, Body can be an AnyValue, not just a text string.

Possible Body types include:

- String: `Order accepted`.
- Number or boolean when the log source represents a single value.
- List or key-value structure when a structured payload needs to be preserved.

String example:

```text
Body = "Payment authorization completed"
```

Structured body example:

```json
{
  "action": "payment.authorized",
  "result": "success",
  "provider": "bank-a"
}
```

In practice, prefer a concise, readable body. Fields that need to be queried or filtered frequently should be placed in Attributes rather than embedding everything into a single sentence.

Body should not contain tokens, passwords, session cookies, or sensitive payloads. Logs are data copied and stored across multiple systems; unnecessary content increases risk and cost.

## 5. EventName and Stable Event Names

A LogRecord can have an EventName to identify the event type with a stable name, such as:

- `order.accepted`
- `payment.authorization.failed`
- `inventory.reservation.completed`

EventName helps group records of the same type even when Body contains information that varies per occurrence.

Example:

| EventName | Body |
| --- | --- |
| `order.accepted` | `Order 812 was accepted` |
| `order.accepted` | `Order 913 was accepted` |

A stable event name should be separated from dynamic data such as an order ID. If the framework or bridge does not yet support EventName, a clearly agreed-upon attribute can be used, but you should not create multiple ways of representing the same event within the same system.

EventName is a dedicated field of LogRecord in the current data model; it should not be confused with the logger name or instrumentation scope.

## 6. Attributes Describe Structured Context

Attributes are a set of key-value pairs that add information to a log record. They are suited for data that needs to be searched, filtered, grouped, or alerted on.

Example:

```text
event.name = payment.authorization.failed
payment.provider = bank-a
payment.method = card
error.type = PaymentTimeout
retry.attempt = 2
```

Attribute values are typed, not just strings. OpenTelemetry AnyValue supports values such as string, boolean, integer, double, byte array, array, and key-value list.

### 6.1 Choosing Body or Attribute?

| Information | Appropriate Location | Reason |
| --- | --- | --- |
| Human-readable descriptive sentence | Body | Primary content for readers |
| Stable event type | EventName | Groups records of the same kind |
| Business status code | Attribute | Easy to filter and aggregate |
| Payment provider | Attribute | Structured field for querying |
| Stack trace content | Attribute per semantic conventions | Can be parsed separately |
| Large payload data | Usually omitted from logs | Avoids increasing cost and data risk |

Do not put all data into Body just because the logging framework supports strings. A log sentence like `Payment failed for bank-a after 2 retries` is easy to read, but it is harder to query accurately than when `payment.provider` and `retry.attempt` are structured separately.

### 6.2 Attributes must have consistent types and names

If one service records `retry.attempt` as an integer while another service records the same key as a string, queries may have to handle multiple data types. Standardize keys, types, and meanings across components.

Prefer existing semantic conventions when appropriate. For custom business attributes, use a stable namespace such as `order.*`, `payment.*`, or `app.*`.

## 7. Resource and Instrumentation Scope Are Not Log Attributes

A LogRecord is associated with a Resource and an Instrumentation Scope, but these two components have a different scope from the record's Attributes.

| Component | Description | Example |
| --- | --- | --- |
| Resource | Entity emitting telemetry | `service.name=order-service`, `service.version=1.4.0` |
| Instrumentation Scope | Library or component emitting logs | `com.example.orders`, version `1.0.0` |
| LogRecord Attributes | Specific details of the event | `order.channel=mobile` |

Resource is typically shared across many log records from the same process or emitting source. Instrumentation Scope helps identify the component generating the telemetry. Attributes describe the specific event.

Do not put `service.name` on every log record if the pipeline already attaches Resource properly. Duplicating it bloats data and can cause inconsistencies when a service changes version or instance.

## 8. TraceId, SpanId, and TraceFlags

A LogRecord can carry trace context to link logs with traces:

- **TraceId:** trace identifier.
- **SpanId:** identifier of the current span associated with the log.
- **TraceFlags:** flags of the trace context, including the sampled flag.

When a log is emitted while a valid span is current, the logging bridge or Logs API integration can attach the trace context so the backend can open the corresponding trace from the log.

An application startup log or standalone task may not have a TraceId/SpanId. This is normal; not every log is required to belong to a trace.

Trace context should not be manually embedded into Body as a string if the integration can attach the standard fields. Dedicated fields allow the backend to correlate data without re-parsing log content.

## 9. LogRecord Example Using the OpenTelemetry Logs API in Java

The following example creates a log record with severity, body, and attributes:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;

public final class OrderAuditLog {
    private final Logger logger;

    public OrderAuditLog(OpenTelemetry openTelemetry) {
        this.logger = openTelemetry.getLogsBridge()
            .get("com.example.orders", "1.0.0");
    }

    public void accepted(String orderId, String channel) {
        logger.logRecordBuilder()
            .setSeverity(Severity.INFO)
            .setSeverityText("INFO")
            .setEventName("order.accepted")
            .setBody("Order accepted")
            .setAttribute(
                AttributeKey.stringKey("order.id"),
                orderId
            )
            .setAttribute(
                AttributeKey.stringKey("order.channel"),
                channel
            )
            .emit();
    }
}
```

The code snippet illustrates using the OpenTelemetry Logs API. A compatible Logs SDK and pipeline exporter are required at runtime; having only the API without an active SDK/provider may result in logs not being processed or exported.

OpenTelemetry Java versions may differ in Logs API support status and available methods. Align versions using the BOM and check the API of the version in use before integrating into your application.

In the example, `order.id` is added only to illustrate a business field; before putting high-cardinality IDs into production, consider query needs, data policies, and storage costs. Do not use unique IDs as metric dimensions.

## 10. SLF4J/Logback Integration in Spring Boot

Most Spring Boot applications use SLF4J with Logback or an equivalent logging framework. To send logs into OpenTelemetry, you can use a bridge/appender or instrumentation compatible with your framework and deployed version.

Application code example:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private static final Logger log =
        LoggerFactory.getLogger(OrderService.class);

    public void accept(String orderId, String channel) {
        log.info(
            "Order accepted orderId={} channel={}",
            orderId,
            channel
        );
    }
}
```

The snippet above only emits logs through SLF4J. For logs to become LogRecords in the OpenTelemetry pipeline, a compatible appender/bridge and log export configuration are needed. Do not assume that adding the OpenTelemetry Java agent automatically sends every logging framework to OTLP in every configuration.

When integrating, verify:

- The logging framework in use and its version.
- The bridge/appender is configured properly.
- Severity and Body are mapped as expected.
- Attributes are preserved as structured fields.
- TraceId/SpanId are attached when logs are emitted inside a Context with a span.
- No two appenders send the same log to the same backend.

## 11. Exceptions and Semantic Conventions

When logging an exception, keep the error type and stack trace in structured fields according to the appropriate semantic conventions. Common attributes include:

- `exception.type`: exception type.
- `exception.message`: error message.
- `exception.stacktrace`: textual stack trace.

Example:

```text
SeverityText = ERROR
SeverityNumber = 17
Body = "Payment authorization failed"
Attributes:
  exception.type = "com.example.PaymentTimeoutException"
  exception.message = "Payment provider timed out"
  payment.provider = "bank-a"
```

Not every error needs a full stack trace logged at every layer. If the same exception is logged multiple times across layers, data can be duplicated and increase cost. Choose a single place responsible for logging the error with full context; other layers can add status or rethrow without re-emitting the entire stack trace.

Exception messages may contain input data or sensitive details. Filter before exporting and avoid logging credentials.

## 12. Cardinality and Sensitive Data in LogRecord

Log attributes are generally more flexible than metric attributes, but that does not mean they are unlimited. Each attribute increases record size and can affect indexing, query, and storage costs.

Some guidelines:

- Only add attributes with investigative value.
- Do not put tokens, passwords, cookies, or secrets into Body/Attributes.
- Consider removing or hashing personal identifying data according to policy.
- Do not log full request/response bodies by default.
- Limit stack trace and payload sizes.
- Use stable keys and consistent data types.
- Avoid turning logs into copies of database records.

Logs can contain many dynamic values because each record is a distinct event, but large data volumes still increase cost and risk. For high-volume aggregate queries, metrics are usually more suitable; for details of a single request, traces and logs are more appropriate.

## 13. How Does a LogRecord Travel Through the Pipeline?

General flow:

```mermaid
flowchart LR
    A[SLF4J / Logback / OTel Logs API] --> B[Bridge or Logs SDK]
    B --> C[LogRecord]
    C --> D[LogRecordProcessor]
    D --> E[OTLP Log Exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Log backend]
```

The SDK can attach Resource, Instrumentation Scope, and Context to the record. The processor processes records according to the configured pipeline; the exporter sends data over OTLP or another destination. The Collector can enrich, filter, transform, or route logs to the backend.

If logs do not appear in the backend, check each stage: whether the logging framework emits the record, whether the bridge receives it, whether the Logs SDK has a processor/exporter, whether the Collector receives OTLP logs, and whether the backend stores/displays them.

## 14. Common Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Log has a message but no fields to filter on | Data was all concatenated into Body | Extract queryable properties into Attributes |
| Incorrect severity on backend | Mismatch in mapping between framework and OTel | Check SeverityText/SeverityNumber mapping |
| Logs appear with skewed timestamps | Confusing Timestamp and ObservedTimestamp or clock skew | Check source time and observation time |
| Log is not linked to trace | Log emitted outside a span or bridge does not preserve Context | Check Context propagation and logging integration |
| Every log repeats service name/version | Resource is not attached properly or is copied into Attributes | Check Resource provider |
| No logs at Collector | Missing Logs SDK, processor, exporter, or receiver | Check each pipeline stage |
| Log sent twice | Multiple appenders/bridges exporting together | Choose one clear export path |
| Log record too large | Body contains unbounded payload or stack trace | Limit sizes and filter data |
| Events of the same type hard to group | Unstable EventName or event naming | Standardize EventName |

## 15. LogRecord Design Checklist

- [ ] Timestamp reflects event time; ObservedTimestamp reflects collection observation time.
- [ ] SeverityText preserves the appropriate source label.
- [ ] SeverityNumber is mapped to the right TRACE/DEBUG/INFO/WARN/ERROR/FATAL group.
- [ ] Body contains concise, readable primary content and has a size limit.
- [ ] EventName is stable if the record represents a defined event type.
- [ ] Attributes hold structured data needed for querying.
- [ ] Resource describes the service/instance emitting the log.
- [ ] Instrumentation Scope identifies the library or component emitting the log.
- [ ] TraceId/SpanId are attached when a valid Context is present.
- [ ] Exception attributes follow semantic conventions where appropriate.
- [ ] No credentials, secrets, or sensitive payloads are logged.
- [ ] Logging bridge does not create duplicate export paths.
- [ ] Logs SDK, processor, exporter, and Collector receiver are operational.
- [ ] Actual records are verified at Collector/backend after deployment.

LogRecord separates time, severity, content, and attributes into fields with clear semantics. Timestamp indicates when the event happened; ObservedTimestamp indicates when the system noticed it; SeverityText/SeverityNumber normalize severity; Body holds the primary content; Attributes support querying; Resource, Instrumentation Scope, and trace context add emitting source and request relationship. By preserving these boundaries, Java/Spring Boot application logs can be correlated with traces and analyzed consistently in the OpenTelemetry pipeline.
