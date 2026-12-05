# Log event lifecycle

Application events often pass through multiple steps and can be handled by multiple modules. When an order is created, the source module publishes `OrderPlaced`; listeners may reserve inventory, create a payment request, or send a notification. If a listener runs slowly, fails, or is retried after an application restart, the development team needs to trace the same event across those steps.

Logging the event lifecycle records key milestones from the moment an event is published, a publication is registered, a listener starts processing, the listener succeeds or fails, through to when the work is recovered. Logs need enough context to correlate steps and diagnose incidents, while avoiding turning business payloads into sprawling log data.

## 1. Why log the entire event lifecycle?

A log line like `OrderPlaced processed` does not answer many operational questions:

- In which transaction was the event published, and did that transaction commit?
- Which listeners received the event, and which ones have not started?
- How long did the listener run, and did it call any dependency service that failed?
- Was the event redelivered, or is this the first processing attempt?
- Has one listener completed while another listener is still pending?
- Which events and actions did a user request lead to?

If each module logs in a different format, finding an event across multiple modules often has to rely on free-form message strings. Structured logging solves this by recording fields with stable names and types, such as `eventId`, `eventType`, `listenerId`, `correlationId`, `outcome`, and `durationMs`.

Lifecycle logging has three main goals:

1. **Tracing:** correlate an event with the request, aggregate, publication, and listener.
2. **Diagnostics:** identify which step failed, when it occurred, and the technical cause.
3. **Operations:** support detecting backlogs, retries, recovery, and reconciling state with the Event Publication Registry.

Logs are observational records serving humans and analytics systems. They do not replace the Event Publication Registry, transactional database, metrics, or distributed tracing.

## 2. Modeling milestones in the event lifecycle

For events published inside a transaction and handled by transactional listeners, the milestones that usually need observation include:

| Milestone | Meaning | Information to log |
| --- | --- | --- |
| `event.published` | Source module publishes an event in the business flow. | Event ID, event type, aggregate ID, correlation ID. |
| `publication.registered` | Publication to a listener is registered in the tracking mechanism. | Listener ID or listener identifier, timestamp, event ID if available. |
| `event.committed` | Source transaction commits successfully. | Transaction outcome or commit milestone observed from the appropriate layer. |
| `listener.started` | Listener begins execution. | Listener ID, event ID, attempt if available, start time. |
| `listener.succeeded` | Listener finishes its work. | Listener ID, duration, outcome, and business reference. |
| `listener.failed` | Listener ends with an error. | Listener ID, exception type, error category, duration. |
| `publication.resubmitted` | Incomplete publication is requested for redelivery. | Publication reference, listener, reason, and operator/job if available. |
| `listener.recovered` | A retry attempt completes successfully. | Event ID, listener, attempt/recovery context, and outcome. |

Not every application has built-in public callbacks for all of the milestones above. Spring Modulith provides `@ApplicationModuleListener` and the Event Publication Registry to execute and track publications to transactional listeners. Listener start/finish milestones or required correlation details can be logged in application code, decorators/interceptors, or instrumentation suitable for the version in use.

In particular, do not log `publication.registered` or `event.committed` just because the code called `publishEvent`. Calling event publication inside a transaction does not prove that the transaction committed. Place logs in the layer that can accurately confirm that milestone; if appropriate instrumentation is unavailable, log a less assertive milestone such as `event.publish_requested`.

## 3. Using stable identifiers to correlate logs

An event should carry identifiers and metadata that can travel across modules:

| Field | Role |
| --- | --- |
| `eventId` | Identifies the logical publication; stays stable when the same event is retried. |
| `eventType` | Event contract name, for example `orders.order-placed`. |
| `aggregateId` | Identifier of the related aggregate or business entity. |
| `aggregateVersion` | Business version/sequence to detect stale or missing events. |
| `correlationId` | Links operations belonging to the same request or business flow. |
| `causationId` | Indicates the event/command that directly caused the current event. |
| `traceId` | Links the distributed trace if the system uses tracing. |
| `listenerId` | Identifier of the listener handling the publication. |
| `publicationId` | Identifier of a specific publication if provided by the framework/instrumentation. |
| `schemaVersion` | Payload structure version if the event contract is versioned. |

Do not conflate these identifiers. `eventId` identifies the event; `publicationId` identifies the delivery to one listener; `correlationId` groups multiple operations; `traceId` connects spans within a trace. One event can have multiple publication IDs, with each listener having its own state.

Example event DTO:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        UUID correlationId,
        Instant occurredAt) {
}
```

`eventId` should be generated once when the event is formed and kept unchanged across retries. Do not generate a new ID when merely resubmitting the same publication, because logs and idempotency mechanisms would treat the retry as a different event.

If correlation or trace context comes from an HTTP request, propagate the context through the appropriate tracing/MDC mechanism. Do not take an arbitrary value from a user payload and trust it as a reliable identifier; validate its format and enforce length limits.

## 4. Structured logging instead of free-form messages

Free-form string logs are hard to search and aggregate. For example:

```text
Order listener failed for 8b7... because payment service timed out
```

Structured logging represents the same information with stable fields:

```json
{
  "timestamp": "2026-11-25T14:20:31.482Z",
  "level": "WARN",
  "message": "Event listener failed",
  "eventId": "5c3e9b0d-6a74-4d3d-9a63-8f3c8a3e2f10",
  "eventType": "orders.order-placed",
  "aggregateId": "e2a1c5a4-3d62-4d0e-8e65-2a7a2c7a9c10",
  "listenerId": "billing-on-order-placed",
  "correlationId": "f1b7d5d0-6e4f-4f7a-a8b5-4f3e1d3a0b22",
  "outcome": "FAILED",
  "durationMs": 1204,
  "exceptionType": "PaymentServiceTimeoutException"
}
```

The JSON above is an example of an application-defined log contract, not Spring Modulith's default output. Field names should be consistent across modules so the logging system can filter by `eventId`, `listenerId`, or `correlationId`.

There should be a common set of fields:

- Timestamp, level, service/module, and environment.
- Event ID, event type, aggregate ID, and schema version.
- Correlation ID, causation ID, and trace ID if available.
- Listener ID, publication ID if available, and attempt/recovery context.
- Outcome, duration, exception type, and error category.

Domain-specific fields can be added, but avoid using different names for the same concept across modules. For example, standardize on `aggregateId` instead of one module logging `order`, another logging `entityKey`, and another logging `businessRef` for the same value.

## 5. Logging in the publishing module

The source module should record that the event was created and published inside the business transaction. This log helps link the command to the event, while distinguishing the publish request from a successful commit.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderApplicationService {

    private static final Logger log =
            LoggerFactory.getLogger(OrderApplicationService.class);

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    void placeOrder(OrderRequest request, String correlationId) {
        Order order = orders.save(Order.create(request));
        OrderPlaced event = OrderPlaced.create(order, correlationId);

        log.atInfo()
                .addKeyValue("eventId", event.eventId())
                .addKeyValue("eventType", "orders.order-placed")
                .addKeyValue("aggregateId", event.orderId())
                .addKeyValue("aggregateVersion", event.aggregateVersion())
                .addKeyValue("correlationId", event.correlationId())
                .log("Event publish requested");

        events.publishEvent(event);
    }
}
```

This is an example of the SLF4J fluent logging API; use an SLF4J version that supports the corresponding fluent methods. If the project uses another logger API, keep the same structured fields using the equivalent mechanism.

The `Event publish requested` log only states that the code invoked the publisher. If the transaction rolls back afterward, the event does not become a committed change. To log the commit milestone, use transaction synchronization or instrumentation at the right layer and avoid logging success before the commit actually happens.

## 6. Logging inside listeners

The listener is where it is clearly known when processing starts, ends, and when an exception occurs. Logging both start and outcome milestones helps compute duration and pinpoint the failing listener.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderPlaced {

    private static final Logger log =
            LoggerFactory.getLogger(InventoryOnOrderPlaced.class);

    private final InventoryService inventory;

    InventoryOnOrderPlaced(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void reserve(OrderPlaced event) {
        long startedAt = System.nanoTime();

        log.atInfo()
                .addKeyValue("eventId", event.eventId())
                .addKeyValue("eventType", "orders.order-placed")
                .addKeyValue("aggregateId", event.orderId())
                .addKeyValue("listenerId", "inventory-on-order-placed")
                .addKeyValue("correlationId", event.correlationId())
                .log("Event listener started");

        try {
            inventory.reserveFor(event.orderId());

            log.atInfo()
                    .addKeyValue("eventId", event.eventId())
                    .addKeyValue("eventType", "orders.order-placed")
                    .addKeyValue("aggregateId", event.orderId())
                    .addKeyValue("listenerId", "inventory-on-order-placed")
                    .addKeyValue("outcome", "SUCCEEDED")
                    .addKeyValue("durationMs",
                            (System.nanoTime() - startedAt) / 1_000_000)
                    .log("Event listener completed");
        } catch (RuntimeException ex) {
            log.atError()
                    .addKeyValue("eventId", event.eventId())
                    .addKeyValue("eventType", "orders.order-placed")
                    .addKeyValue("aggregateId", event.orderId())
                    .addKeyValue("listenerId", "inventory-on-order-placed")
                    .addKeyValue("outcome", "FAILED")
                    .addKeyValue("durationMs",
                            (System.nanoTime() - startedAt) / 1_000_000)
                    .addKeyValue("exceptionType", ex.getClass().getName())
                    .setCause(ex)
                    .log("Event listener failed");
            throw ex;
        }
    }
}
```

The example logs the error and rethrows the exception so the framework recognizes that the listener failed. If an exception is caught and the method returns normally, the publication can be considered complete even though side effects did not happen. Only turn an error into a successful outcome when the application has handled the error according to an explicit business rule.

In production code, repetition can be reduced with a helper or interceptor to standardize fields. However, a helper must not swallow exceptions, alter transaction boundaries, or emit a `SUCCEEDED` log before the work is actually complete.

## 7. Using MDC to attach context to logs

SLF4J's Mapped Diagnostic Context (MDC) lets you attach values such as `eventId`, `correlationId`, and `listenerId` to every log emitted on the same execution thread. This is convenient when a listener calls multiple services and you do not want to pass log fields through every call.

```java
import org.slf4j.MDC;

@ApplicationModuleListener
void reserve(OrderPlaced event) {
    MDC.put("eventId", event.eventId().toString());
    MDC.put("correlationId", event.correlationId().toString());
    MDC.put("listenerId", "inventory-on-order-placed");

    try {
        inventory.reserveFor(event.orderId());
    } finally {
        MDC.remove("eventId");
        MDC.remove("correlationId");
        MDC.remove("listenerId");
    }
}
```

Always clean up MDC in `finally`. Thread pools reuse threads; if context is not removed, logs for the next event may carry the wrong ID from the previous event.

MDC is typically bound to the current thread. When switching to `CompletableFuture`, an executor, or a reactive pipeline, context may not propagate automatically to another thread. Use a context propagation mechanism suited to your application stack, such as a task decorator or Micrometer Context Propagation if configured. Do not assume MDC automatically crosses every asynchronous boundary.

If using tracing, prefer integrating standard trace context rather than building a parallel correlation system. `traceId` and `spanId` can be injected into logs via logging instrumentation; `correlationId` remains useful for business flows and can outlive a single trace.

## 8. Logging retries and recovery

A retry is part of the event lifecycle, not a new business event. When an incomplete publication is redelivered, keep the original event ID and explicitly record that this is a subsequent attempt.

Useful fields:

- `eventId` and `eventType` of the original event.
- `listenerId` being processed.
- `attempt` or `recoveryRunId` if the application can determine it accurately.
- `previousErrorCategory` and `retryReason`.
- `requestedBy` or scheduled job name for operational actions.
- `outcome` and `durationMs` of the new attempt.

Example retry log:

```json
{
  "level": "INFO",
  "message": "Event publication resubmitted",
  "eventId": "5c3e9b0d-6a74-4d3d-9a63-8f3c8a3e2f10",
  "eventType": "orders.order-placed",
  "listenerId": "notification-on-order-placed",
  "attempt": 2,
  "retryReason": "MAIL_PROVIDER_TIMEOUT",
  "outcome": "RESUBMITTED"
}
```

`attempt` should only be logged when the application or retry mechanism genuinely provides a reliable attempt count. Do not increment an in-memory counter if it will be lost after a restart or become out of sync across multiple instances. If the attempt count is unknown, log `recoveryRunId` or `retryRequestedAt` instead of fabricating a misleading number.

Spring Modulith provides `IncompleteEventPublications` in versions with the corresponding API to query and resubmit incomplete publications. When calling this API from an operational tool, emit a separate log for the resubmission request and let the listener log the outcome when it actually runs. Logging a resubmission request does not mean the listener succeeded.

## 9. Combining logs with the Event Publication Registry

The Event Publication Registry tracks the delivery status of events to transactional listeners. With a relational adapter, the registry stores publications in the database and can show which publications have not yet been marked complete. Logs add timing context, errors, and details of steps inside the listener.

These two information sources serve different roles:

| Source | Questions it answers well |
| --- | --- |
| Event Publication Registry | Which listeners still have incomplete publications? Which publications have been recorded as complete? |
| Application logs | What did the listener do, when did it start, and what specific error occurred? |
| Metrics | Are backlog, latency, and error rate increasing or decreasing? |
| Distributed traces | Which calls belong to the same request/processing flow, and which step takes the most time? |

Logs should not be used as the sole source of state. Logs can be sampled, rotated, or lost during logging system disruptions. Nor should you infer that a publication is complete just because a `listener.succeeded` line exists if that log was written before the listener transaction committed. Place the success milestone where it matches the work's semantics and cross-check the registry during investigations.

Do not update the publication table directly to make logs and the registry appear consistent. If state needs recovery, use the registry's public API according to the deployed version.

## 10. Choosing log levels by operational meaning

Too much logging at `INFO` causes normal activity to obscure errors. Too little logging leaves operators unable to tell which listener is slow or failing. Define a consistent convention:

| Level | Appropriate usage |
| --- | --- |
| `TRACE` | Very fine-grained details for deep investigations; usually disabled in production. |
| `DEBUG` | Payload metadata or minor internal steps, enabled in a controlled manner. |
| `INFO` | Event published, listener completed, recovery requested, or a normal state transition. |
| `WARN` | Transient errors, retries, backlog exceeding thresholds, or signs of dependency degradation. |
| `ERROR` | Unhandled listener failure, error that cannot recover automatically, or requires intervention. |

Do not log the same exception across multiple layers as if each layer were a new error. If a listener logs an error and rethrows the exception, the framework or a global handler might also log the stack trace. Pick one layer responsible for logging the full stack trace and have other layers log supplemental metadata at an appropriate level.

## 11. Safe logging: do not turn payloads into surveillance data

Events can contain names, emails, addresses, monetary amounts, payment details, or internal data. Logging entire payloads increases data exposure risk, raises storage costs, and makes retention control harder.

Prefer logging metadata needed for investigation:

- Event ID, event type, and schema version.
- Aggregate ID or permitted business reference.
- Listener ID, outcome, duration, and exception category.
- Correlation ID and trace ID.

Avoid logging:

- Entire payloads or uncontrolled object `toString()` output.
- Access tokens, passwords, API keys, cookies, or credentials.
- Card numbers, authentication data, or unnecessary personal information.
- External request/response bodies if they contain sensitive data.

If part of the data must be stored for investigation, use field allowlists, masking, or hashing in accordance with organizational data policy. Restrict log access permissions, retention periods, and download capabilities. Do not use email addresses or phone numbers as correlation IDs.

## 12. Preventing log storms and controlling costs

A continuously failing listener can log the same stack trace thousands of times. Log storms drive up storage costs, hurt performance, and obscure other errors.

Appropriate measures:

- Use retries with backoff and jitter instead of continuous tight-loop retries.
- Log full details on the first failure or when the error category changes; repeated occurrences can be aggregated in a controlled way.
- Rate-limit repeated stack traces while preserving exception type, event ID, listener ID, and occurrence count.
- Use metrics to count frequent errors rather than emitting a log line for every repetition under heavy load.
- Alert when error rate or publication age crosses a threshold, rather than relying only on individual log lines.
- Retain logs of recovery operations and final states for auditing.

Sampling can be useful for high-volume debug logs, but must not drop audit records or errors needed to investigate incomplete publications. Distinguish diagnostic logs that can be sampled from audit records that require reliability and dedicated retention policies.

## 13. Creating metrics from the lifecycle while avoiding high cardinality

Logs record individual executions; metrics aggregate trends. A baseline set of metrics may include:

| Metric | Suggested type | Appropriate labels |
| --- | --- | --- |
| `application_event_published_total` | Counter | `event_type`, `module` |
| `application_event_listener_success_total` | Counter | `event_type`, `listener_id` |
| `application_event_listener_failure_total` | Counter | `event_type`, `listener_id`, `error_category` |
| `application_event_listener_duration` | Timer/histogram | `event_type`, `listener_id` |
| `application_event_publication_pending` | Gauge | `listener_id` |
| `application_event_publication_oldest_age` | Gauge | `listener_id` |

Do not put `eventId`, `aggregateId`, `correlationId`, `traceId`, or exception messages into metric labels. These are very high-cardinality values that increase memory usage and cost in the metrics system. They belong in logs or traces, where you can query by specific values.

Metrics also do not replace the registry. Backlog gauges should be derived from a reliable state source or updated in a controlled manner; do not simply increment/decrement an in-memory variable in a single instance if the application runs multiple replicas.

## 14. Integrating logs with distributed traces

When a request publishes an event and a listener processes it asynchronously, the initial HTTP trace may finish before the listener runs. There are two distinct needs:

- Linking the event to the request that produced it.
- Tracking the listener's own execution time and dependency calls.

`correlationId` helps find logs belonging to the same business flow. `traceId` and spans represent observational relationships in distributed tracing. Depending on OpenTelemetry/Micrometer Tracing configuration, context can be propagated through messages or event metadata. If context propagation is not in place, keep the correlation ID in the event and start a new span for the listener, linking it to the originating context via an appropriate mechanism.

Do not keep a synchronous span open across a long period just to connect an event with a request. With asynchronous processing, a listener's span is usually a separate span with a link to the event-publishing context or carrying the same correlation metadata. The exact organization depends on the tracing backend and instrumentation used.

Traces help inspect step durations and service call relationships. Logs help inspect event contents and detailed errors. Combining both via trace ID and event ID lets you investigate from a dashboard down to a specific log line.

## 15. Example log queries during investigation

With JSON logs using stable fields, operators can filter by event ID to view the entire lifecycle:

```text
eventId = "5c3e9b0d-6a74-4d3d-9a63-8f3c8a3e2f10"
```

Find all errors for a listener:

```text
listenerId = "notification-on-order-placed"
AND outcome = "FAILED"
```

Find listeners running slower than a threshold:

```text
eventType = "orders.order-placed"
AND durationMs > 2000
```

These are illustrative search expressions, not the fixed syntax of a specific logging product. Map them to the query language of ELK/OpenSearch, Loki, Splunk, or whichever platform is in use.

When investigating an incomplete publication:

1. Find the event ID and correlation ID from the source module logs.
2. Identify which listeners started and the final outcome of each listener.
3. Cross-check the pending publication in the Event Publication Registry.
4. Inspect the exception, trace, and related dependencies on the failing listener.
5. After recovery, confirm there is a resubmission log, a successful listener outcome, and that the registry records completion.

## 16. Testing lifecycle logging

Logs are part of operability. Important fields can be verified without locking tests to full message sentences or internal logger formatting.

Scenarios to include:

- **Publish:** logs contain event ID, event type, aggregate ID, and correlation ID.
- **Listener success:** start/finish milestones, listener ID, outcome, and non-negative duration are present.
- **Listener failure:** logs contain exception type and event ID; the exception is still propagated according to the required semantics.
- **Retry:** logs keep the original event ID, identify the right listener, and distinguish a resubmission request from a processing outcome.
- **MDC cleanup:** after a listener finishes or errors, the thread does not retain stale context for subsequent work.
- **Context propagation:** correlation/trace context is properly propagated across configured executors or asynchronous boundaries.
- **Data safety:** logs do not contain tokens, credentials, or sensitive payloads outside the allowlist.
- **Metric cardinality:** metrics do not attach event IDs or aggregate IDs as labels.

Do not assert the exact full stack trace or strict ordering of asynchronous logs if the system does not guarantee it. Verify the presence of fields and the relationships between event, listener, and outcome.

## 17. Implementation checklist

- [ ] Events have a stable `eventId` and required correlation metadata.
- [ ] Logs distinguish publish requested from transaction commit.
- [ ] Listeners log start, success, or failure with listener ID.
- [ ] Unhandled exceptions are propagated so the registry recognizes failures.
- [ ] Retries/resubmissions are logged separately and preserve the original event ID.
- [ ] Logs use consistent structured fields across modules.
- [ ] MDC is cleared in `finally` and context is propagated properly across executors.
- [ ] Event Publication Registry is used to reconcile publication state.
- [ ] Log levels are appropriate and stack traces are not duplicated across multiple layers.
- [ ] Sensitive payloads, tokens, and credentials do not appear in logs.
- [ ] Log storms are controlled with retry/backoff, aggregation, and metrics.
- [ ] Metrics do not use high-cardinality IDs as labels.
- [ ] Logs, traces, and metrics can be correlated via event/correlation/trace IDs.
- [ ] Tests exist for success, failure, retry, context cleanup, and data safety.

Logging the event lifecycle lets the development team see which steps an event went through and which listeners need attention. When stable identifiers, structured logging, context propagation, and the Event Publication Registry are each used in their proper role, diagnosing errors and recovering event delivery in Spring Modulith become clearer, more consistent, and safer.
