# Event Publish vs. Event Handling Gap Panel

## 1. Goal: Seeing Where Events Are Going

In a Spring Boot application using **Spring Modulith**, the **order** module can publish an `OrderPlaced` event; the **inventory** module reserves stock, the **payment** module processes payment, and the **notification** module sends notifications. A successfully published event does not prove that listeners have finished handling it. When a listener is slow, failing, or interrupted, the number of published events and the number of completed executions diverge.

This lesson belongs to the **Dashboard** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This learning module uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of Spring Boot via the module graph, Actuator, event metrics, tracing, and context propagation. The direct focus here is designing a **gap panel between event publishing and event handling** so operations can detect backlogs, failing listeners, slow processing, and recovery trends.

After this lesson, you will be able to:

1. Distinguish event publication, listener delivery, listener execution, and completed handling.
2. Use the built-in publication counters provided by Spring Modulith.
3. Leverage the Event Publication Registry to track status per listener target.
4. Add a `handled` metric with clear semantics when a dashboard needs to compare publish rate and handling rate.
5. Build Prometheus/Grafana panels for publish rate, handling rate, pending, failed, oldest age, and delivery gap.
6. Avoid miscounting when an event is consumed by multiple modules, when retries occur, or when registry records are deleted after completion.

**Key point:** Spring Modulith provides built-in publication metrics; there is no built-in general counter named `module.events.handled`. Dashboards must obtain handling status from the Event Publication Registry or add an application-owned metric. Never subtract total completed from total published directly without normalizing per listener target.

## 2. Distinguishing Milestones in the Event Lifecycle

An event passes through several distinct milestones:

1. **Published:** the source module emits the event.
2. **Publication recorded:** the registry records a publication for each target transactional listener.
3. **Processing:** the listener claims the publication and starts executing.
4. **Completed:** the listener finishes successfully according to the configured completion semantics.
5. **Failed:** the listener throws an exception or a stale publication is marked failed.
6. **Resubmitted:** a failed publication is returned to the processing queue.
7. **Abandoned:** policy decides to stop retrying a failed publication.

~~~mermaid
stateDiagram-v2
    [*] --> PUBLISHED
    PUBLISHED --> PROCESSING
    PROCESSING --> COMPLETED
    PROCESSING --> FAILED
    FAILED --> RESUBMITTED
    RESUBMITTED --> PROCESSING
    FAILED --> ABANDONED
    COMPLETED --> [*]
    ABANDONED --> [*]
~~~

The `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `RESUBMITTED` states belong to the Event Publication lifecycle introduced in Spring Modulith 2.0; `ABANDONED` was added in 2.2. In older versions, the registry primarily represented completed vs. incomplete publications; adapt panels to your actual API/version.

### Four Numbers That Should Not Be Mixed

| Metric | Question Answered | Example |
| --- | --- | --- |
| **Events published** | How many events did the source module emit? | 100 `OrderPlaced`. |
| **Target publications** | How many deliveries to target listeners were created? | 100 events × 2 listeners = 200 publication-targets. |
| **Listener completed** | How many publication-targets have completed? | 190 listener executions completed. |
| **Pending/failed** | How many publication-targets are still waiting or failed? | 6 waiting, 2 running, 2 failed. |

If an event is handled by three listeners, a single publish can create three publication-targets. Therefore, **200 target deliveries vs. 100 events published is not a counting bug**. Dashboards must compare numbers at the same level: event to event, or publication-target to publication-target.

## 3. Built-In Publication Metrics from Spring Modulith

When Spring Modulith observability is enabled, the framework registers two forms of counters for domain events:

| Logical Metric | Meaning |
| --- | --- |
| `module.events.published` | Total domain events published in the application. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Individual counter for an event type, named by module identifier and simple event type name. |

The aggregated metric has these low-cardinality keys:

| Tag | Meaning |
| --- | --- |
| `module.event.type` | Type of event emitted. |
| `module.identifier` | Identifier of the source module. |
| `module.name` | Display name of the source module. |

Individual per-event-type metrics carry `module.identifier` and `module.name`; the event type is already in the meter name. Bounded business tags can be added to individual metrics via `ModulithEventMetricsCustomizer`.

Example enabling Actuator and observability features via the Insight starter:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

The application still needs an appropriate exporter/registry dependency to ship metrics to Prometheus or another monitoring system. If you need a durable Event Publication Registry, add the publication storage starter matching your persistence technology, such as JDBC or JPA; Insight does not replace persistence configuration for the event publication log.

You can add bounded-value tags to an event type's individual counter via `ModulithEventMetricsCustomizer`:

~~~java
import com.example.shop.order.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
                OrderPlaced.class,
                (event, builder) -> builder.tag("business.flow", "checkout"));
    }
}
~~~

The example uses a constant tag to illustrate the extension point. When deriving values from the event, choose only a finite value set such as a normalized channel or outcome; never attach order IDs, user IDs, or correlation IDs to metrics.

### 3.1. Prometheus Typically Normalizes Meter Names

With the Prometheus registry, dots in Micrometer names are usually converted to underscores and counters typically receive a `_total` suffix. The aggregated metric therefore commonly appears as:

~~~text
module_events_published_total
~~~

Tags may appear as:

~~~text
module_event_type
module_identifier
module_name
~~~

Final names depend on the registry, exporter, and version. Before writing queries, open `/actuator/prometheus` or Prometheus's scrape page to confirm **actual series and label names**. Do not guess names from Java class names.

### 3.2. Querying Publish Rate

PromQL example aggregating publish rate by source module and event type:

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
~~~

This is the average events published per second over a 5-minute window. Use `rate()` instead of taking raw counter differences between two scrapes; `rate()` handles counter resets caused by process restarts properly.

If the dashboard cares about a single event:

~~~promql
sum by (module_identifier) (
  rate(module_events_published_total{module_event_type="OrderPlaced"}[5m])
)
~~~

Label filtering works only if the actual series includes the `module_event_type` label and matching values. If you choose an individual per-event-type metric instead, the meter name already embeds module/type and the query will differ.

## 4. Event Publication Registry Shows How Far Listeners Got

Spring Modulith provides the **Event Publication Registry** to record publications for transactional event listeners. When an event is published, the registry identifies target listeners and writes one entry per listener as part of the initial business transaction. When a listener succeeds, the entry is marked completed; if the listener fails, the entry remains incomplete so it can be investigated or resubmitted.

By default, the registry tracks listeners annotated or meta-annotated with `@TransactionalEventListener`. `@ApplicationModuleListener` is Spring Modulith's listener declaration and belongs to this transactional listener group. You can change the trigger annotation via `spring.modulith.events.registry-trigger-annotation`.

### 4.1. Publication-Target Is the Right Unit for Measuring Delivery

Example:

~~~text
Order module publishes OrderPlaced #101
  -> inventory.onOrderPlaced
  -> notification.onOrderPlaced

Registry records:
  (OrderPlaced #101, inventory listener)
  (OrderPlaced #101, notification listener)
~~~

One event creates two entries. If `inventory` completes while `notification` fails, the dashboard should show:

| Listener Target | Publication Count | Completed | Failed/Incomplete |
| --- | ---: | ---: | ---: |
| `inventory` | 1 | 1 | 0 |
| `notification` | 1 | 0 | 1 |

Total events published is still 1. Total publication-targets is 2. That is why a delivery gap panel must group by **event type + listener target**.

### 4.2. States That Should Be Displayed Separately

| Status | Operational Interpretation | Suggested Panel |
| --- | --- | --- |
| `PUBLISHED` | Recorded, waiting or about to be processed. | Pending queue. |
| `PROCESSING` | Listener claimed the publication and is running. | In-flight. |
| `COMPLETED` | Listener finished successfully. | Successful handling. |
| `FAILED` | Listener threw an error or publication was marked stale. | Failure backlog. |
| `RESUBMITTED` | Failed publication placed back in the processing queue. | Retry backlog. |
| `ABANDONED` | Policy stopped retrying the failed publication. | Terminal failures / needs intervention. |

Do not add `FAILED` and `ABANDONED` into `COMPLETED`. `RESUBMITTED` is a state returning to processing, not a new business event.

### 4.3. The Registry Does Not Represent Every Type of Listener

The registry records publications for transactional listeners matching the configured trigger annotation. A plain `@EventListener`, an external Kafka consumer, or a task outside the registry may not create entries. If the dashboard needs to measure those flows, instrument the consumer/handler separately or pull metrics from the broker.

**Do not interpret "no registry entry" as "no listener".** First confirm whether the listener belongs to the set tracked by the registry.

## 5. Define Dashboard Semantics Before Writing Queries

Establish a metric convention up front so all panels share consistent semantics:

| Logical Metric | Type | Suggested Labels | Meaning |
| --- | --- | --- | --- |
| `module.events.published` | Built-in Counter | `module.identifier`, `module.event.type` | Event published by the source module. |
| `application.event.deliveries` | Custom Counter or registry data | `event.type`, `listener.module` | Publication-target created. |
| `application.events.handled` | Custom Counter | `event.type`, `listener.module` | Listener processed and committed successfully. |
| `application.event.publications` | Custom Gauge | `status`, `event.type`, `listener.module` | Current publications by status. |
| `application.event.oldest.pending.seconds` | Custom Gauge | `event.type`, `listener.module` | Age of the oldest pending publication. |
| `application.event.handling.duration` | Timer/Histogram | `event.type`, `listener.module` | Listener processing duration. |

The `application.*` names are **application-defined conventions**, not default Spring Modulith metrics. If reading directly from the Event Publication Registry, you need a read adapter or scheduled collector to turn states into gauges; there is no built-in general `module.events.handled` counter.

### 5.1. Defining What "Handled" Means

Before creating the metric, agree on one of these milestones:

- **Started:** the listener began executing.
- **Returned successfully:** the listener method returned without an exception.
- **Committed:** the listener's processing transaction committed.
- **Business effect completed:** the business side effect was confirmed, e.g., the notification was accepted by the provider.

These milestones are not equivalent. For example, a listener may commit a notification request to the database before the email has actually been sent. The `handled` metric should describe the exact milestone the operations team wants to monitor.

With `@ApplicationModuleListener`, a useful definition is **the listener transaction committed successfully**. If using a custom counter, increment it after commit to avoid counting a transaction that later rolls back.

## 6. Creating a Post-Commit Handling Counter

The example below creates a counter by event type and listener module. The counter increments in an `afterCommit` callback once the listener's transaction has committed:

~~~java
package com.example.shop.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Component
public class EventHandlingMetrics {

    private final MeterRegistry registry;

    public EventHandlingMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordAfterCommit(Class<?> eventType, String listenerModule) {
        if (!TransactionSynchronizationManager.isActualTransactionActive()
                || !TransactionSynchronizationManager.isSynchronizationActive()) {
            throw new IllegalStateException(
                    "Handling metric requires an active synchronized transaction");
        }

        TransactionSynchronizationManager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public void afterCommit() {
                        Counter.builder("application.events.handled")
                                .description("Listener transactions committed successfully")
                                .tag("event.type", eventType.getSimpleName())
                                .tag("listener.module", listenerModule)
                                .register(registry)
                                .increment();
                    }
                });
    }
}
~~~

Using the helper in a listener:

~~~java
package com.example.shop.notification;

import com.example.shop.observability.EventHandlingMetrics;
import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final EventHandlingMetrics metrics;

    OrderPlacedListener(EventHandlingMetrics metrics) {
        this.metrics = metrics;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        createNotificationRequest(event.orderId());
        metrics.recordAfterCommit(OrderPlaced.class, "notification");
    }

    private void createNotificationRequest(String orderId) {
        // Save notification request inside the listener's transaction.
    }
}
~~~

`@ApplicationModuleListener` provides Spring Modulith's asynchronous and transactional listener model. The callback increments the counter only when the transaction commits. If the handler throws an exception or the transaction rolls back, `afterCommit` does not run.

### Limitations of a Custom Counter

- An in-process Micrometer counter is telemetry, not a durable ledger. Restarts can reset numbers.
- If the process stops right after commit but before the callback updates the registry, the counter may miss one increment.
- If the listener performs side effects outside the transaction (sending email, HTTP calls), a database commit does not prove those side effects completed.
- This counter measures listener transaction commits; if retry policy or completion mode allows the same publication to execute again after a commit, it may count multiple times for one publication. Use registry state when you need the exact number of unique completed publication-targets.
- For non-transactional consumers, define `handled` as "method returned successfully" and state that explicitly in the name/description.

Therefore, **the Event Publication Registry remains the durable source of state for publication-targets** when persistence is configured. Custom counters are for plotting rates and trends; they do not replace the registry or business data.

## 7. Creating Backlog Gauges from the Event Publication Registry

A backlog panel needs to know how many publications are currently `PUBLISHED`, `PROCESSING`, `FAILED`, `RESUBMITTED`, or `ABANDONED`.

Spring Modulith provides `EventPublicationRegistry.findIncompletePublications()` to read incomplete publications. Publications carry status and target information. You can build an adapter that reads this data and updates gauges by group:

~~~text
application_event_publications{
  status="PUBLISHED",
  event_type="OrderPlaced",
  listener_module="notification"
} 12

application_event_publications{
  status="PROCESSING",
  event_type="OrderPlaced",
  listener_module="notification"
} 3

application_event_publications{
  status="FAILED",
  event_type="OrderPlaced",
  listener_module="notification"
} 2
~~~

These are **illustrative series** for an application-built adapter, not default metric names or endpoints of Spring Modulith.

For the `ABANDONED` status (Spring Modulith 2.2+), read via the `AbandonedEventPublications` API or corresponding persistence adapter; do not assume the incomplete API includes publications whose retries have been stopped. Keep abandoned in a separate panel so operators can decide whether manual intervention is needed.

### 7.1. How to Read the Registry

At low volume, you can use the registry API to fetch incomplete publications and group by status, event type, and target. In high-volume systems, avoid scanning the entire table/collection on every Prometheus scrape. Instead:

1. Use an aggregate query by status/target at the persistence layer, backed by appropriate indexes.
2. Or update a read model/summary table when a publication changes state.
3. Or run a scheduled collector on a bounded interval, cache the result, and measure query duration.

Persistence schemas differ across JDBC, JPA, MongoDB, and other stores. Do not assume a single SQL statement or table name applies to every implementation. Keep status-reading logic inside a dedicated adapter so persistence can change without breaking the dashboard.

### 7.2. How to Count States?

| Display Group | Formula |
| --- | --- |
| **Waiting** | Count of `PUBLISHED` + `RESUBMITTED`. |
| **In flight** | Count of `PROCESSING`. |
| **Failed** | Count of `FAILED`. |
| **Abandoned** | Count of `ABANDONED`. |
| **Outstanding** | Waiting + In flight + Failed, if operational policy still tracks failed entries for retry. |

`ABANDONED` is a policy-driven terminal state; display it separately so operators can decide on intervention. Do not merge it into retryable pending work.

## 8. PromQL Queries for Core Panels

The queries below assume series/label names have been verified at `/actuator/prometheus` and custom metrics have been implemented. Micrometer/Prometheus may normalize dots to underscores.

### Panel A — Publish Rate by Event Type

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
~~~

**Visualization:** Time series. Unit: events/second. Legend: `{{module_identifier}} / {{module_event_type}}`.

### Panel B — Handling Success Rate by Listener Target

~~~promql
sum by (listener_module, event_type) (
  rate(application_events_handled_total[5m])
)
~~~

**Visualization:** Time series. Unit: successful listener transactions/second. Legend: `{{listener_module}} / {{event_type}}`.

### Panel C — Pending by Status

~~~promql
sum by (listener_module, event_type, status) (
  application_event_publications{
    status=~"PUBLISHED|RESUBMITTED|PROCESSING"
  }
)
~~~

**Visualization:** Stacked time series or bar gauge. Separate `PROCESSING` from waiting so you can tell whether listeners are busy or the queue is piling up.

### Panel D — Failed and Abandoned

~~~promql
sum by (listener_module, event_type, status) (
  application_event_publications{
    status=~"FAILED|ABANDONED"
  }
)
~~~

**Visualization:** Bar gauge or table. Alert colors should distinguish retryable `FAILED` from `ABANDONED` requiring intervention.

### Panel E — Handling Duration

If the application records an `application.event.handling.duration` histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, listener_module, event_type) (
    rate(application_event_handling_duration_seconds_bucket[5m])
  )
)
~~~

**Visualization:** Time series. Unit: seconds. Rising p95 is often an early signal that backlog will grow if publish rates stay constant.

### Panel F — Listener Failure Ratio

If attempts and failure counters exist with matching semantics:

~~~promql
sum by (listener_module, event_type) (
  rate(application_events_failed_total[5m])
)
/
clamp_min(
  sum by (listener_module, event_type) (
    rate(application_events_attempted_total[5m])
  ),
  1e-9
)
~~~

The unit is a ratio from 0 to 1; multiply by 100 to display as a percentage. Do not divide the current `FAILED` gauge by the publish rate because one is an instantaneous count at scrape time while the other is a rate over time.

## 9. How Should the "Delivery Gap" Panel Be Computed?

There are two valid approaches, depending on data sources.

### Approach 1 — Use Current Backlog from the Registry

For each listener target, display:

~~~promql
sum by (listener_module, event_type) (
  application_event_publications{
    status=~"PUBLISHED|RESUBMITTED|PROCESSING|FAILED"
  }
)
~~~

This is the number of incomplete publication-targets at scrape time. You can build a total stat and a time series by listener module. If operators only want the waiting queue, exclude `FAILED` and show failed separately.

**Advantage:** reflects the current registry state without needing to infer from differences between two counters. `PUBLISHED`, `PROCESSING`, and `RESUBMITTED` show unfinished work; `FAILED` shows what needs retry or manual handling.

### Approach 2 — Subtract Two Same-Level Counters with Matching Semantics

If the application provides:

- `application_event_deliveries_total`: increments once when a publication-target is created.
- `application_events_handled_total`: increments once after the target completes successfully.

Then you can inspect the rate difference grouped by the same `listener_module` and `event_type`:

~~~promql
sum by (listener_module, event_type) (
  rate(application_event_deliveries_total[5m])
)
-
sum by (listener_module, event_type) (
  rate(application_events_handled_total[5m])
)
~~~

A sustained positive value means the delivery rate exceeds the completion rate in that window. A temporary negative value can occur while listeners drain an old backlog faster than new events are published.

**Do not apply this formula to `module.events.published_total - application.events.handled_total`** when an event has multiple listeners or the two metrics have different definitions. You need a per-target delivery counter, or a backlog gauge from the registry.

## 10. Grafana Dashboard Layout

~~~text
┌──────────────────────┬──────────────────────┬──────────────────────┐
│ Event publish rate   │ Handling success rate │ Outstanding delivery │
│ events/sec           │ listener tx/sec       │ count                 │
├──────────────────────┼──────────────────────┼──────────────────────┤
│ Pending by status    │ Failed / abandoned    │ Oldest pending age    │
│ target + event type  │ target + event type   │ seconds               │
├──────────────────────┼──────────────────────┼──────────────────────┤
│ Handling duration    │ Failure ratio         │ Delivery gap rate     │
│ p50 / p95 / p99      │ percent               │ per target            │
├──────────────────────┴──────────────────────┴──────────────────────┤
│ Table: source module → event type → listener target → status       │
└────────────────────────────────────────────────────────────────────┘
~~~

### Recommended Filter Variables

- `source_module`: module emitting the event.
- `event_type`: domain event type.
- `listener_module`: module receiving the event.
- `environment`: deployment environment.
- `application`: service or instance group.

Keep labels bounded. Do not create dashboard variables based on `eventId`, `orderId`, `customerId`, or trace ID because of high cardinality and potential sensitive data.

### Investigation Table

A drill-down table can include:

| Column | Meaning |
| --- | --- |
| Source module | Module emitting the event. |
| Event type | Event type. |
| Listener module | Module processing the publication-target. |
| `PUBLISHED` | Waiting count. |
| `PROCESSING` | Running count. |
| `COMPLETED` | Completed count in the selected range, if still retained by the store. |
| `FAILED` | Failed count. |
| `ABANDONED` | Count stopped from retrying. |
| Oldest age | Age of the oldest incomplete publication. |
| p95 handling | p95 handling duration. |

If completion mode is `DELETE`, completed entries are deleted from the registry, so completion history cannot be built by counting the current table. Use counters/time series or a separate archive if the dashboard needs history.

## 11. Alerting When Backlog Grows

Alerts should tie to operational targets, not just arbitrary fixed numbers. Illustrative rules:

### Pending Persisting Too Long

~~~promql
application_event_oldest_pending_seconds{
  status=~"PUBLISHED|RESUBMITTED"
} > 300
~~~

Example alert when a publication waits longer than 5 minutes. Pick thresholds according to the event's SLA: email notifications tolerate different delays than inventory reservations or payment workflows.

### Rising Failed Publications

~~~promql
sum by (listener_module, event_type) (
  application_event_publications{status="FAILED"}
) > 0
~~~

You can fire a warning when failures appear and critical when count/age exceeds a threshold. If the system has transient errors with automatic retries, add a `for:` duration to avoid paging on brief glitches.

### Publishing Faster Than Handling for a Sustained Period

~~~promql
(
  sum by (listener_module, event_type) (
    rate(application_event_deliveries_total[10m])
  )
-
  sum by (listener_module, event_type) (
    rate(application_events_handled_total[10m])
  )
) > 0
~~~

Combine this with a rising outstanding backlog condition so it does not alert while listeners are draining an existing backlog or during brief rate fluctuations.

### Alerts Should Pair with Actions

| Condition | Investigation Action |
| --- | --- |
| Pending rising, processing low | Check scheduler, executor, listener registration, and worker capacity. |
| Processing rising, p95 rising | Check downstream dependencies, locks, database, and thread pools. |
| Failed rising | Check exceptions, payloads, schema compatibility, and retry policy. |
| Abandoned rising | Inspect `AbandonPolicy`, completion attempts, and manual intervention runbook. |
| Publish drops suddenly | Check business traffic and publisher; do not conclude listeners failed. |
| Handling drops while publish stays steady | Check consumer/listener, database, and downstreams. |

## 12. Reading the Dashboard Through an Example

Suppose over 5 minutes we observe:

| Event Type | Published Events | Listener Targets/Event | Target Deliveries | Completed | Pending/Failed |
| --- | ---: | ---: | ---: | ---: | ---: |
| `OrderPlaced` | 100 | 2 | 200 | 190 | 10 |
| `PaymentAuthorized` | 80 | 1 | 80 | 80 | 0 |
| `ShipmentRequested` | 50 | 1 | 50 | 35 | 15 |

The dashboard shows:

- `OrderPlaced`: 10 target deliveries incomplete. Drill-down may reveal 7 pending and 3 failed in `notification`.
- `PaymentAuthorized`: publishing and handling are balanced.
- `ShipmentRequested`: 15 target deliveries incomplete; inspect the `logistics` listener and downstream carrier API.

If you subtracted 305 listener completions from 230 event publications, the result of -75 could be misread as having zero backlog or having processed 75 "extra" events. In reality, 25 target deliveries remain incomplete; the remaining difference comes from `OrderPlaced` fanning out to two listeners. **The unit of comparison determines the dashboard's conclusion.**

## 13. Factors That Distort the Gap

### 13.1. Fan-Out and Conditional Listeners

An event can have multiple listeners; the listener count can vary by profile, condition, or deployed version. Do not multiply total published events by a fixed fan-out factor if the listener set is not constant. The per-target registry is a better source for knowing which publications were actually created.

### 13.2. Retries and Resubmission

Resubmitting a publication does not create a new business event. If a custom `attempted` counter increments each time a listener runs, it counts attempts; `deliveries` should increment only when a publication-target is first created. Name metrics to match exact semantics so you never subtract attempt counts from publication counts by mistake.

### 13.3. Completion Modes

Spring Modulith supports completion modes:

- `UPDATE`: updates the entry to completed; this is the default.
- `DELETE`: deletes the entry upon completion; saves storage space but loses the ability to query completed publications from the registry.
- `ARCHIVE`: moves completed entries to an archive store.

If the dashboard needs completion history, use `UPDATE` or `ARCHIVE`, or maintain separate counters/warehouses. `DELETE` fits when you only need to track incomplete publications and do not need completed history in the registry.

### 13.4. Staleness and Stuck Publications

Publications can sit in `PUBLISHED`, `PROCESSING`, or `RESUBMITTED` if an application crashes or a listener hangs. Spring Modulith 2.0 provides a Staleness Monitor; the monitor only runs when one or more non-zero staleness durations are configured. When enabled, over-aged publications can be marked `FAILED`.

Dashboards should include **oldest pending age** to detect stuck work before operators even see failures. Do not assume every long-lived publication automatically transitions to `FAILED`; check `spring.modulith.events.staleness` settings.

### 13.5. Restarts and Counter Resets

Micrometer counters typically reset when the process restarts. Use `rate()`/`increase()` in Prometheus instead of comparing raw counter values. With multiple application instances, `sum` across instances and group by business labels; avoid summing backlog gauges of a single shared registry scraped multiple times if each instance reports copies of the same store.

## 14. Validating the Dashboard with Realistic Scenarios

Do not just check that panels show numbers. Create scenarios with known expected outcomes:

### Scenario A — Successful Publish and Handling

1. Publish one `OrderPlaced`.
2. Confirm `module.events.published` increments.
3. Confirm the registry creates publication-targets for listeners.
4. Let listeners finish.
5. Confirm status transitions to `COMPLETED` and the custom handled counter increments after commit.
6. Verify backlog drops back to 0.

### Scenario B — Listener Failure

1. Emit a test event where the listener intentionally throws an exception.
2. Confirm the publication-target enters `FAILED` status (on versions supporting lifecycle states).
3. Confirm the failed panel increases while completed does not.
4. Verify logs/traces contain event type, listener module, and error class.
5. Fix the cause and resubmit according to the defined procedure.

### Scenario C — Slow Listener

1. Add a controlled delay in a test listener.
2. Confirm `PROCESSING` or pending age increases.
3. Inspect p95 handling duration and outstanding count.
4. Let processing finish, confirming completed increases and backlog drops.

### Scenario D — One Event with Multiple Listeners

1. Register two transactional listeners for the same event.
2. Publish one event.
3. Confirm the event publication counter increments by one.
4. Confirm the registry creates two publication-targets.
5. Let one listener succeed and the other fail.
6. Confirm the dashboard displays one completed and one failed target.

### Scenario E — Retry/Resubmit

1. Resubmit a failed publication.
2. Confirm status transitions to `RESUBMITTED`, then `PROCESSING`.
3. Confirm retries do not increment the event publish counter as if a new event were emitted.
4. Once the listener succeeds, confirm completed targets increment exactly once under the chosen semantics.

## 15. Tracing Down from Panels to Traces and Logs

The dashboard shows **where** a gap exists; traces and logs reveal **why**.

When detecting rising p95 on the `notification` listener:

1. Select the event type and time range showing backlog.
2. Find the listener's module entry spans with `module.identifier`, `module.invocation-type`, and `module.method`.
3. Open the trace to inspect database spans, HTTP client spans, or downstream dependencies.
4. Correlate `traceId` in structured logs and `eventId` in publisher/consumer logs.
5. If a publication retried after a restart, the original trace may no longer link directly; use `eventId` and registry state to connect the investigation.

Do not put `eventId`, `orderId`, `traceId`, or customer ID into metric labels. Use them in logs/traces for drill-down; metric labels should hold only bounded values such as module, event type, listener target, outcome, and environment.

## 16. Pre-Production Dashboard Checklist

- [ ] Verified actual `module.events.published` metric and tags in Prometheus scrape.
- [ ] Enabled appropriate Spring Modulith observability.
- [ ] Configured Event Publication Registry and persistence if tracking transactional listeners.
- [ ] Identified the exact set of listeners tracked by the registry.
- [ ] Clearly defined `handled` as started, returned, committed, or business effect completed.
- [ ] If using a custom handled counter, aligned semantics with delivery targets and retries.
- [ ] Dashboard groups by source module, event type, and listener module.
- [ ] Does not compare raw event counts directly against target delivery counts when fan-out exists.
- [ ] Includes panels for pending, processing, failed, abandoned, and oldest age.
- [ ] Includes panels for handling rate, duration, and failure ratio.
- [ ] Decided between `UPDATE`, `DELETE`, or `ARCHIVE` completion mode based on history needs.
- [ ] Verified staleness monitor and retry/resubmission policy.
- [ ] Does not use `eventId`/`orderId`/`traceId` as metric labels.
- [ ] Tested successful publish, listener failure, slow listener, fan-out, and retry.
- [ ] Alerts have SLA-aligned thresholds and corresponding runbooks.

## 17. Official References

- **Spring Modulith — Production-ready Features:** https://docs.spring.io/spring-modulith/reference/production-ready.html — `module.events.published`, event-specific counters, module spans, and Insight starter.
- **Spring Modulith — Working with Application Events:** https://docs.spring.io/spring-modulith/reference/events.html — Event Publication Registry, target listeners, lifecycle states, resubmission, staleness, and completion modes.
- **Spring Modulith — EventPublication API:** https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventPublication.html — status, completion attempts, publication date, and resubmission date.
- **Spring Modulith — EventPublicationRegistry API:** https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/EventPublicationRegistry.html — looking up incomplete publications and publication handling API.
- **Micrometer — Counters:** https://docs.micrometer.io/micrometer/reference/concepts/counters.html — counter semantics and observing rates with `rate`.
- **Prometheus — Query Functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/ — `rate`, `increase`, `histogram_quantile`, and counter handling.
- **Grafana — Prometheus Query Editor:** https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/ — building queries and panels from Prometheus metrics.

## 18. Summary

A gap panel between event publishing and event handling must compare matching **units of work**. The `module.events.published` metric shows emitted events; the Event Publication Registry records publications per transactional listener target and tracks processing state. Because a single event can be received by multiple listeners, total published events and total completed targets cannot be subtracted directly to deduce backlog.

A solid dashboard should combine publish rate, handling success rate, pending/in-flight/failed/abandoned counts, oldest pending age, and handling duration. If you need a `handled` counter, instrument it yourself with clear semantics—ideally incrementing after commit when measuring completed listener transactions. Use the registry as the durable source of state, metrics for trends, traces/logs for root-cause investigation, and `eventId` to correlate across retries. That way, the dashboard pinpoints which module is receiving heavy event traffic, which listener is slowing down, and which publications need attention next.
