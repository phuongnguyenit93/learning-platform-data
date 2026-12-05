# Alerting on stuck application events

In an event-driven architecture, an event may have been published without yet being processed to completion by listeners. A publication can linger too long in the Event Publication Registry, a message can sit in a queue, a consumer can stall, or it can continuously retry a malformed payload. Relying only on application health status and exception counts can leave operations teams unaware that a business workflow has stalled.

**Stuck-event alerting** triggers when an event or publication stays incomplete longer than permitted, backlog makes no progress, or an error condition indicates the event delivery flow risks missing its SLO. In Spring Modulith, combine each listener's publication state with signals from brokers and consumers. Alerts must identify which flow is impacted, the degree of delay, and where to investigate so operators can resolve the true root cause.

## 1. What counts as a stuck event?

An event is stuck when it has not reached completion within the expected timeframe and is not making sufficient progress to meet business requirements. Not every incomplete publication is an incident: a listener may be doing normal work, a queue may swell briefly during peak hours, or a consumer may be running a planned replay.

Distinguish these situations:

| Situation | Signal | Operational meaning |
| --- | --- | --- |
| Publication waiting normally | Publication age is within processing budget, backlog is steady | No alert needed yet |
| Slow publication | Publication age exceeds target threshold while still making progress | Latency warning or early warning |
| Stuck publication | High age, zero progress, or listener failing continuously | Investigation and recovery needed |
| Growing backlog | New event rate exceeds processing rate over a window | Consumer capacity cannot keep up with producer |
| Poison event | One specific event fails repeatedly while other events continue | Needs isolation or controlled data remediation |
| Disconnected consumer | Queue depth/lag grows and consumer stops receiving messages | Check broker, subscriptions, and consumer |
| Growing dead-letter | Messages move to DLQ or quarantine | Main flow may continue while a subset of events goes unprocessed |

An event should only be considered "stuck" when evaluated against time, progress, and business requirements. Incomplete publication count alone is not enough to declare an incident.

## 2. Boundaries to observe

An event flow in Spring Modulith can pass through multiple components. Each component has a distinct kind of state:

1. **Publisher:** event is created and emitted inside a business transaction.
2. **Event Publication Registry:** tracks publications that must be delivered to each transactional listener.
3. **Listener:** performs internal processing and completes the publication upon success per configuration.
4. **Externalization adapter:** forwards selected events to a broker or external system.
5. **Broker:** receives, persists, and routes messages to queues/topics.
6. **Consumer:** receives messages, updates data, and acknowledges processing per broker semantics.

```mermaid
flowchart LR
    A[Publisher] --> B[Event Publication Registry]
    B --> C[Transactional listener]
    B --> D[Externalization adapter]
    D --> E[Broker / topic / queue]
    E --> F[Consumer]
    C --> G[Read model / business]
    F --> H[Read model / target system]
    B -. incomplete publication .-> I[Alert publication]
    E -. queue age / lag .-> J[Alert broker]
    F -. failure / no progress .-> K[Alert consumer]
```

The publication registry helps detect incomplete events at tracked listener boundaries. Broker metrics reveal waiting messages or consumer lag. Consumer metrics reveal processing rates, errors, and last progress timestamps. Do not collapse these signals into a single "event pending" metric because they describe different legs of the journey.

## 3. Using the Event Publication Registry as a signal source

The Spring Modulith Event Publication Registry tracks event publications to transactional listeners. With a durable repository, applications can query incomplete publications and build alerts based on that state.

`IncompleteEventPublications` is an abstraction that can be used to work with incomplete publications, such as building an operational view or resubmission workflow. Exact APIs must follow the Javadoc of the Spring Modulith version in use. Do not query internal table structures directly or update publication states via SQL just to make alerts disappear.

Information to collect from the registry or application adapter layer:

- Incomplete publications by listener and event type.
- Age of the oldest incomplete publication.
- Timestamps of the most recently created and completed publications.
- Number of listener failures or resubmissions if tracked by the application.
- Most recent exception category and affected listener.
- Incomplete publications exceeding business time thresholds.

The registry tracks publications per listener, so an event with multiple listeners can have multiple independent publications. Alerts should target a specific listener. If the inventory listener completes while the billing listener is stuck, the alert should point to the billing listener instead of reporting generically that `OrderCompleted` has an issue.

### Note on metrics

Do not assume every Spring Modulith version exports all alerting metrics out of the box. You may need a scheduled sampler or application observability adapter to read counts from the registry API and expose gauges/counters via Micrometer. State polling must limit frequency and record volume to avoid overloading the database during large backlogs.

If the registry uses an in-memory repository, state does not survive restarts. For flows requiring reliable recovery and alerting, use a persistent Event Publication Registry and verify the corresponding datasource and transaction manager.

## 4. Measuring publication age and processing time

Publication age is one of the most direct signals for detecting stuck events. Measure it from when the publication was created or from a well-defined processing start milestone, rather than subtracting an unrelated timestamp from the current time.

Several useful intervals:

- **Publication age:** time from when the registry created the publication until now if still incomplete.
- **End-to-end event latency:** time from when the business published the event until the consumer finishes.
- **Processing duration:** time the listener/consumer actually spends running.
- **Queue waiting age:** time the oldest message has been waiting in a queue.
- **Consumer lag:** progress gap between producer and consumer, usually measured by broker offset or cursor.

Do not use `occurredAt` as the sole reference point if events can be emitted late or data can be replayed. For example, a historically replayed event carries an `occurredAt` from last week; an alert based on business event age would fire immediately even though the new publication was just created. Separate event time from publication/ingestion time.

For each event type, establish target processing times and alert thresholds based on SLOs. For instance, order status update events may need processing within a few minutes, while batch report aggregation tasks may tolerate longer delays. Do not apply a single threshold to all listeners.

## 5. Detecting stalled backlogs

A steadily growing backlog can indicate insufficient consumer capacity, whereas a large backlog during a replay can be normal operation. Monitor both backlog size and rate of change together.

Signals to combine:

- Current incomplete publication count.
- Newly created publications per time interval.
- Completed publications in the same time interval.
- Oldest publication age and age percentiles (p50/p95/p99) if stably computable.
- Most recent listener completion timestamp.
- Broker consumer lag or queue depth.
- Event processing rate per second/minute.

If pending publications are high while completions rise steadily and max age stays within SLO, a dashboard may be sufficient. If backlog keeps climbing, zero publications complete over a window, or oldest age breaches thresholds, an alert is warranted.

One simple indicator is the difference between newly created publications and completed publications over a time window. This is a trend indicator, not an absolute state; compute it for the same listener and event type, while accounting for extra executions caused by retries/resubmissions.

## 6. Designing SLO-based alert thresholds

Thresholds should reflect business impact and recoverability, rather than arbitrary memorable numbers. They can be organized into three levels:

| Level | Reference condition | Action |
| --- | --- | --- |
| Warning | Publication age exceeds warning target or backlog grows steadily without severe impact yet | Watch dashboard, inspect trends and dependencies |
| Critical | Age breaches SLO, zero progress over a defined window, or listener fails continuously | On-call investigation and recovery |
| Emergency | Critical business flow stalled, backlog spiking rapidly, data loss risk, or broad customer impact | Trigger incident process and coordinate across affected teams |

For example, for a listener required to process events within 5 minutes:

- Warning when oldest publication age exceeds 3 minutes continuously for 5 minutes.
- Critical when age exceeds 5 minutes and zero publications complete for 5 minutes.
- Emergency when backlog spikes rapidly alongside an inactive consumer or a prolonged primary dependency outage.

These are only examples. Real thresholds must reflect event SLOs, normal traffic, retry intervals, and dependency recovery times. If a listener runs on a batch schedule, account for batch windows to avoid false alerts.

### Using `for` to avoid flapping alerts

Alerts should typically require a condition to persist continuously for a duration before firing. This prevents paging on transient backlog bumps or a publication taking a few extra seconds.

Do not delay alerts too long for high-consequence events. For payments or inventory coordination, thresholds and `for` durations must reflect business tolerance windows.

## 7. Metrics needed for alerting

Applications can export custom metrics via Micrometer. The names below are illustrative application-defined conventions, not guaranteed default Spring Modulith metric names:

| Metric | Type | Meaning |
| --- | --- | --- |
| `app_event_publications_incomplete` | Gauge | Incomplete publications by listener |
| `app_event_publication_oldest_age_seconds` | Gauge | Age of the oldest incomplete publication |
| `app_event_publications_completed_total` | Counter | Total completed publications |
| `app_event_publications_failed_total` | Counter | Total failed publication executions |
| `app_event_listener_last_success_timestamp_seconds` | Gauge | Timestamp of most recent listener completion |
| `app_event_consumer_processing_duration_seconds` | Timer/Histogram | Event processing duration |
| `app_event_consumer_retries_total` | Counter | Retry count by error category |
| `app_event_dead_letter_messages` | Gauge | Messages in the dead-letter queue |

For brokers, add queue depth, oldest message age, consumer count, consumer lag, unacked messages, and publish/deliver/ack rates. Metric names depend on the exporter and broker; map accurately to the environment's actual metrics.

### Avoiding excessive cardinality

Do not put `eventId`, `publicationId`, `aggregateId`, email, or customer ID into Prometheus labels. Every new value can create a separate time series, increasing memory and query cost. Use bounded-value labels such as:

- `listener` or `consumer` from a controlled list.
- `event_type` matching registered event types.
- `destination` matching fixed exchange/topic/queue names.
- `result` such as `success`, `failure`, `retry`.
- `error_class` by exception category, not dynamic exception messages.

Specific event identifiers belong in access-controlled logs or traces, not in metric labels.

## 8. Example Prometheus alert rules

The following example illustrates alerting on publications lingering too long. The `app_event_publication_oldest_age_seconds` metric and `listener` label are custom metrics that the application must export:

```yaml
groups:
  - name: spring-modulith-events
    rules:
      - alert: EventPublicationStuck
        expr: app_event_publication_oldest_age_seconds > 300
        for: 5m
        labels:
          severity: critical
          team: platform
        annotations:
          summary: "Event publication stuck on listener {{ $labels.listener }}"
          description: >-
            Publication incomplete for more than 5 minutes. Inspect listener,
            dependencies, and Event Publication Registry before resubmitting.
```

This is an illustrative rule; adjust metric names, labels, and durations to fit your system. Define clearly how your exporter represents zero pending publications (e.g., omitting the series or emitting 0) so alerts are not misinterpreted.

You can add an alert for stalled backlogs:

```yaml
- alert: EventPublicationNoProgress
  expr: |
    app_event_publications_incomplete > 0
    and increase(app_event_publications_completed_total[10m]) == 0
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Listener completed zero publications in 10 minutes"
    description: "Check consumer health, listener errors, and related dependencies."
```

The second rule must also be adjusted if a listener has legitimate idle periods or runs only in batches. Combine it with publication age and listener operating schedules to avoid firing when no new events exist.

## 9. Dedicated alerts per bottleneck type

A single generic alert for the entire event flow is hard to act on. Categorize alerts by component:

| Alert | Condition | First place to investigate |
| --- | --- | --- |
| `EventPublicationTooOld` | Publication registry holds aged records | Listener, transaction, internal dependencies |
| `EventListenerFailureRateHigh` | Listener failure rate rises | Exceptions, input data, recently deployed code |
| `EventPublicationNoProgress` | Zero publications completed in window while backlog exists | Thread pool, hung listener, dependencies |
| `BrokerQueueAgeHigh` | Oldest message in queue exceeds threshold | Broker, consumer subscriptions, and processing speed |
| `ConsumerLagHigh` | Consumer offset/cursor falls far behind source | Consumer group, partitions, rebalances, throughput |
| `DeadLetterMessagesGrowing` | DLQ grows continuously | Poison events, schema mismatches, retry policy |
| `EventExternalizationFailure` | Adapter fails to send messages | Broker connectivity, ACLs, routing, serialization |

Not every alert requires immediate paging. For instance, one message added to a DLQ might warrant a warning and dashboard visibility; a fast-growing DLQ for critical payment events might warrant critical paging. Severity must align with impact and SLOs.

## 10. Designing actionable alert content

A good alert answers: which component is affected, which event or listener is involved, how long the condition has lasted, what volume is impacted, and where the on-call engineer should start.

Recommended contents:

- Listener/consumer name or destination.
- Affected event type or event group.
- Number of pending publications/messages.
- Maximum age and duration with zero progress.
- Recent failure or retry rate.
- Environment, service, and deployed version.
- Links to the relevant dashboard, logs/traces, and runbook.
- Business impact level and relevant SLO.

Do not include full payloads, emails, phone numbers, or customer data in alerts. If investigating a specific event is required, alerts can provide an `eventId` or `publicationId` inside an access-controlled observability system; do not use these identifiers as metric labels.

Example alert content:

```text
Alert: EventPublicationTooOld
Service: order-management
Listener: inventory-on-order-completed
Event type: OrderCompleted
Incomplete publications: 42
Oldest publication age: 12m 35s
No successful completion: 8m
Likely impact: inventory does not reflect completed orders yet
Next step: check listener dashboard and Event Publication Recovery runbook
```

This is an illustrative example. State business impact only when there is a confirmed link between the listener and the affected read model or workflow.

## 11. Correlating metrics, logs, and traces

When an alert fires, operators must pivot from aggregate numbers to a specific execution. Use these correlation fields:

- `eventId`: business event identifier.
- `publicationId`: publication identifier if provided by the registry or observation layer.
- `correlationId`/`traceId`: connects steps within the same workflow.
- `listener` or `consumer`: component performing processing.
- `destination`, topic, exchange, queue, and partition if applicable.
- `eventType` and `schemaVersion`.

Metrics reveal trends and severity. Logs reveal exceptions and execution context. Traces reveal per-step timing when tracing is properly instrumented. Standardize how correlation metadata travels across publishers, listeners, and externalization adapters.

Do not assume trace context automatically stays intact across every broker or adapter version. If trace context must pass through message headers, configure OpenTelemetry-compliant propagation and verify the consumer actually continues the trace. Do not place personal data in baggage or span attributes.

## 12. Runbook when a stuck-event alert fires

Upon receiving an alert, the on-call engineer should proceed in order to isolate the bottleneck before retrying:

1. **Determine scope:** service, listener/consumer, event type, destination, environment, and start time.
2. **Assess impact:** identify which business workflows or read models are delayed; check SLOs and affected event volume.
3. **Check trends:** review backlog, oldest publication age, completion rate, failure rate, and most recent success timestamp.
4. **Inspect the registry:** find incomplete publications by listener and most recent exceptions via supported APIs/observability views.
5. **Inspect the listener:** instance health, thread pools, transactions, lock contention, timeouts, and internal dependencies.
6. **Inspect the broker if applicable:** connections, queue depth, consumer count, unacked messages, consumer lag, DLQ, and routing.
7. **Classify the error:** transient outage, misconfiguration, schema/payload error, business logic bug, or uncertain side-effect state.
8. **Fix the root cause:** restore the dependency, fix configuration, or deploy a fix per incident procedure.
9. **Controlled resubmission:** redeliver publications only after understanding the error and evaluating listener/consumer idempotency.
10. **Confirm recovery:** completion rate climbs, backlog drops, oldest age returns within SLO, and the alert resolves automatically.
11. **Document the incident:** record root cause, impact window, delayed event count, and preventive actions.

Do not delete incomplete publications just to lower metrics. Do not mark publications complete via SQL if the listener has not genuinely succeeded. For publications failing due to invalid payloads, use quarantine or a manual handling process rather than infinite retries.

## 13. Resubmission and retries after an alert

An alert signals a problem; it does not automatically decide which events should be replayed. Before resubmitting, determine:

- What side effects did the listener already execute before failing?
- Is the error recoverable, or caused by an invalid payload/logic bug?
- Is the listener idempotent when receiving the same event again?
- Could the publication currently be executing on another instance?
- Will retrying add excessive load to a struggling broker or dependency?
- Does one event need to be isolated so the rest can proceed?

Spring Modulith provides the `IncompleteEventPublications` abstraction to inspect incomplete publications and resubmit them via the version's API. Verify retry, transaction, and concurrency behavior in your application environment. Avoid writing a custom job that fetches records directly and calls listeners manually, as it can bypass semantics managed by the registry.

With brokers, retries can be handled via consumer policies, retry queues, or dead-letter flows. Understand acknowledgement and requeue semantics thoroughly to prevent infinite message loops. Poison events should be isolated, documented with their root cause, and reprocessed only after fixing the data or consumer.

## 14. Reducing false positives and alert fatigue

Overly sensitive alerts cause on-call engineers to ignore warnings. Ways to reduce noise:

- Use tailored thresholds per event type/listener and SLO.
- Require sustained conditions with an appropriate `for` duration.
- Combine backlog with age and progress rather than alerting on one large gauge alone.
- Exclude planned maintenance or replays using time-bounded silence/maintenance windows.
- Group alerts by service, listener, and destination so one incident does not spawn hundreds of notifications.
- Separate alerts for prolonged configuration errors versus transient outages.
- Auto-resolve alerts when backlogs return within thresholds and completion rates recover.
- Review alerts that lack clear actions or fire frequently without real impact.

Silences only mute notifications; they do not fix stuck events. Every maintenance window needs an owner, an end time, and active dashboard monitoring during the silence.

## 15. Testing alerts and stuck-event scenarios

Alert rules should be tested against sample metric data and realistic failure scenarios. Recommended test scenarios:

| Scenario | What to verify |
| --- | --- |
| Publication exceeds age threshold | Alert fires after the exact `for` duration |
| Publication completes before threshold | Alert does not fire or auto-resolves |
| High backlog with steady completions | Does not falsely fire critical if age stays within SLO |
| Growing backlog with zero progress | Alert identifies the right listener/destination |
| One listener fails, another stays healthy | Alert targets only the failing listener |
| Broker disconnects | Externalization/connection and backlog alerts appear appropriately |
| Consumer stops or lag grows | Consumer/queue alerts reflect the affected stage |
| Repeated poison event | Failure/DLQ alert detects it without triggering a retry storm |
| Planned replay | Maintenance/silence does not mask unrelated incidents outside scope |
| No new events | No-progress alert does not false-fire when listener has no work |
| Metrics fail to scrape | Dedicated alert exists for telemetry/monitoring gaps |

Use Prometheus rule tests or your alerting platform's equivalent tooling to validate expressions. With the Event Publication Registry, run integration tests by making a listener fail controllably and confirming incomplete/age metrics rise and then drop after recovery. This tests observability and does not replace testing listener business logic.

## 16. Common alert design mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Alerting solely on incomplete publication count | Normal backlogs cause false positives | Combine age, completion rate, and SLO |
| Using event timestamp to measure publication age | Historical replays look like newly stuck events | Separate event time from publication/ingestion time |
| Merging all listeners into one metric | Hard to tell which consumer is bottlenecked | Attach controlled-value listener/consumer labels |
| Using event ID as a metric label | Cardinality explodes and wastes resources | Place identifiers in logs/traces |
| Alerts lacking runbooks or impact | On-call does not know where to begin | Include listener, event type, age, backlog, and next step |
| Auto-resubmitting every publication on alert | Amplifies load or duplicates side effects | Classify errors and verify idempotency before retrying |
| Deleting publications to clean up dashboards | Loses track of unprocessed events | Fix root cause and resubmit/quarantine properly |
| Not monitoring the telemetry pipeline | Metrics disappear and system appears error-free | Monitor scrapes/collectors and alert on missing telemetry |
| Using one threshold for all events | Alerts mismatch varying business criticality | Define SLOs per business flow |

## 17. Alert implementation workflow in a module

When adding alerts to a Spring Modulith flow, implement in this order:

1. List the listeners, event types, and externalization flows to observe.
2. Define processing SLOs, acceptable delays, and business impact if delayed.
3. Use a persistent Event Publication Registry for publications needing survival across restarts.
4. Export incomplete count, oldest age, completion/failure rate, and last progress metrics by listener.
5. Add queue depth, oldest message age, consumer lag, and DLQ metrics for brokers.
6. Design warning/critical rules based on age, backlog, progress, and `for` durations.
7. Keep label cardinality low; link specific events via logs/traces.
8. Write alert messages including business impact, dashboards, and runbooks.
9. Test alerts with listener failures, broker outages, stopped consumers, poison events, and replays.
10. Rehearse runbooks, measure recovery time, and tune thresholds from real operational data.

Stuck-event alerting must rely on publication state, processing age, and progress signals for each listener and consumer. When alerts tie to SLOs, use appropriate metrics, carry clear actionable details, and link to safe recovery runbooks, operations teams can detect stalled events early and restore event delivery while preserving business data correctness.
