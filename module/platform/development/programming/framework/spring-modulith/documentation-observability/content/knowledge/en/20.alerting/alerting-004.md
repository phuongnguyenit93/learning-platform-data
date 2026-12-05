# Alerting When an Event Type Stops Being Processed

In a Spring Boot application divided into application modules with Spring Modulith, one module can publish domain events for other modules to process. For example, the `order` module publishes `OrderCompleted`; the `inventory` module updates stock and the `notification` module sends notifications. When an event type suddenly stops being processed, order states and downstream business steps can fall out of sync even though the initial HTTP request returned successfully.

A useful alert must distinguish three situations:

1. **No events are being published:** the source module is not emitting events as expected.
2. **Events are published, but listeners do not complete:** the executor is congested, the listener throws errors, or publications are stuck.
3. **Listeners complete, but metrics/traces do not reflect it accurately:** missing instrumentation, wrong labels, sampling, or registry misconfiguration.

Looking only at an aggregate counter of published events cannot tell you whether listeners succeeded. This lesson combines the **Spring Modulith Event Publication Registry**, Micrometer metrics, Prometheus alert rules, and a runbook to alert when an event type stops being processed.

This lesson belongs to the **Alerting** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The goal is to verify interactions across application modules at runtime while keeping alerts meaningful and actionable.

> **Version Scope:** The lifecycle status section uses Spring Modulith 2.2.0. The statuses `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `RESUBMITTED` were introduced in 2.0; `ABANDONED` arrived in 2.2. In older Spring Modulith versions, the Event Publication Registry still tracks completed/incomplete publications, but lacks the full new status lifecycle. Always verify APIs and properties against your project's BOM.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish event publication, listener invocation, and publication completion.
2. Explain why Spring Modulith's default metric measures published events rather than consumed events.
3. Use the Event Publication Registry to identify incomplete publications by event type and listener.
4. Design metrics for backlog, publication age, failed attempts, and listener completion.
5. Write alerts for events not being published, events published without listener completion, and stalled backlogs.
6. Configure the Staleness Monitor to detect publications lingering too long in pending or processing states.
7. Separate technical alerting from automatic event retries/resubmissions.
8. Handle false positives caused by low traffic, sampling, retention, or listeners not tracked by the registry.

## 2. What Does "An Event Type Stops Being Processed" Mean?

An event type can go silent at several points in the flow:

~~~mermaid
flowchart LR
    Source["Source module"] --> Publish["Publish OrderCompleted"]
    Publish --> Registry["Event Publication Registry"]
    Registry --> Listener["Target module listener"]
    Listener --> Complete["Processed successfully"]
    Listener --> Failed["Error / stalled"]
    Source -. "No events emitted" .-> NoPublish["No new publications"]
    Registry -. "Incomplete" .-> Backlog["PUBLISHED / PROCESSING / FAILED"]
~~~

| Scenario | Symptom | Meaning |
| --- | --- | --- |
| Producer stops emitting events | No new publications/counter increments in expected window | Producer may have stopped or business activity produced none |
| Events published, no completion | Publications remain incomplete or no completion counter increments | Consumer may not be running, is blocked, or is failing |
| Listener running too long | Publications stay in `PROCESSING` past threshold | Listener may be hung or slower than SLA |
| Listener failed | Publications in `FAILED` | Inspect exceptions and decide on retry |
| Listener abandoned | Publications in `ABANDONED` | No longer in the standard resubmission flow |
| No publications for expected listener | Event is published, but registry has no matching target listener | Listener may be unregistered or not tracked by the registry |

**No new events does not necessarily mean an error.** An event like `OrderCompleted` may only occur when orders complete. If no orders occur over a 15-minute period, having no new publications is normal behavior. A "no events" alert only makes sense when traffic, a schedule, or a synthetic canary is expected.

Conversely, if the publication counter rises while listeners fail to complete, that is a much stronger signal of a consumer problem. These two scenarios require separate alerts.

## 3. Distinguishing Publication Metrics from Processing Metrics

Spring Modulith Insight provides observability for module interactions and domain events. Default event publication metrics include:

| Logical Metric | Meaning |
| --- | --- |
| `module.events.published` | Aggregate counter of published domain events |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Counter for a specific event type, customizable with business tags |

The aggregate metric carries low-cardinality keys such as `module.event.type`, `module.identifier`, and `module.name`. Event-specific metrics can be customized via `ModulithEventMetricsCustomizer`.

**These metrics measure publication.** They do not indicate which listener started processing, which listener completed, or which publication is stuck. Do not name an alert "consumer healthy" based solely on a rising publication counter.

To observe processing results, combine:

- **Event Publication Registry:** persists publications per transactional listener and marks them completed when the listener succeeds.
- **Custom listener metrics:** count listener successes/failures by event type and listener.
- **Backlog/age gauges:** measure incomplete publication counts and the age of the oldest publication.
- **Logs/traces:** investigate a specific publication, exception, and module span.

### One Publication Is Recorded per Listener

The Event Publication Registry integrates with Spring's event mechanism. When an event is published, the registry identifies the transactional event listeners receiving the event and writes publication entries inside the original business transaction. When a listener completes successfully, its corresponding entry is marked completed. If a listener fails, the entry remains incomplete so recovery can occur.

Because the registry records by **event and listener target**, one event can produce multiple publication entries. For example, if `OrderCompleted` is handled by two listeners, it can have two separate entries. Thus, publication count does not necessarily equal unique event count.

## 4. Event Publication Registry and Lifecycle Statuses

Since Spring Modulith 2.0, each publication has a lifecycle status:

| Status | Meaning | How to Interpret in Alerts |
| --- | --- | --- |
| `PUBLISHED` | Publication recorded and waiting to be processed/picked up | May be normal backlog; alert if age exceeds SLA |
| `PROCESSING` | Listener picked up the publication and is executing | Monitor processing age to detect hung tasks |
| `COMPLETED` | Listener finished successfully | No longer backlog |
| `FAILED` | Listener threw an exception or an old publication was marked stale | Inspect errors and recovery plan |
| `RESUBMITTED` | Failed publication was resent for processing | Track next processing attempt |
| `ABANDONED` | Since Spring Modulith 2.2, policy decided to stop resubmission | Requires separate alert since publication was abandoned |

Typical flow:

~~~mermaid
stateDiagram-v2
    [*] --> PUBLISHED
    PUBLISHED --> PROCESSING
    PROCESSING --> COMPLETED
    PROCESSING --> FAILED
    FAILED --> RESUBMITTED
    RESUBMITTED --> PROCESSING
    FAILED --> ABANDONED
~~~

A publication staying in `PUBLISHED` too long can indicate the executor is not picking up tasks. Long `PROCESSING` can indicate a slow or hung listener. `FAILED` indicates a recorded failure. `RESUBMITTED` shows a retry attempt was triggered, but does not prove the listener finished.

### The Registry Does Not Track Every Listener by Default

By default, the Event Publication Registry tracks listeners annotated with `@TransactionalEventListener` or an equivalent meta-annotation. `@ApplicationModuleListener` qualifies because it is an asynchronous, transactional listener running after commit.

Listeners using plain `@EventListener` do not automatically share the same publication lifecycle. If your system has such consumers, instrument success/failure separately or migrate to an appropriate transactional listener mechanism if durable tracking is required.

`@ApplicationModuleListener` is a shortcut for an async transactional event listener: it runs after the source transaction commits and executes in its own transaction (default `REQUIRES_NEW`). Therefore, an HTTP request can return a response before the listener finishes. Alerts for event listeners must rely on consumer/publication state, not the producer's HTTP response.

You can customize the annotation that triggers the registry via `spring.modulith.events.registry-trigger-annotation`. Check this configuration before concluding that a listener without publications is broken.

## 5. Enabling Observability and the Event Publication Registry

With Spring Modulith 2.2, the Insight starter is a convenient way to enable actuator and observability for application modules:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <version>2.2.0</version>
    <scope>runtime</scope>
</dependency>
~~~

To persist the Event Publication Registry, add the appropriate persistence starter. For example, with JPA:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-jpa</artifactId>
</dependency>
~~~

Or using JDBC:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-jdbc</artifactId>
</dependency>
~~~

Choose the single persistence integration matching your application's storage backend and manage versions through the Spring Modulith BOM. The Insight starter provides actuator/observability; the JPA/JDBC/MongoDB starter provides persistence for the publication registry. These two purposes are related, not interchangeable.

To export Prometheus metrics, you need an appropriate Micrometer registry such as `micrometer-registry-prometheus` and exposed endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
~~~

Do not expose management endpoints publicly. Restrict access via security/network policies and expose only required endpoints.

### Checking the Endpoints

~~~bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/metrics/module.events.published
curl -i http://localhost:8080/actuator/prometheus
curl -i http://localhost:8080/actuator/modulith
~~~

The `/actuator/modulith` endpoint exposes application module structure and dependencies. It is useful for checking architectural boundaries, but **it is not a status endpoint for individual event publication processing**. Publication status must be read from the Event Publication Registry or custom registry-based metrics.

## 6. Configuring the Staleness Monitor

A listener can leave publications in `PUBLISHED`, `PROCESSING`, or `RESUBMITTED` if the application crashes or a listener hangs. Spring Modulith 2.0 provides the Staleness Monitor to mark overly old publications as `FAILED`.

Key point: all staleness thresholds default to `Duration.ZERO`. When all durations are zero, the monitor does not register a scheduled task and does not automatically mark publications stale.

Example configuration:

~~~yaml
spring:
  modulith:
    events:
      staleness:
        check-interval: 1m
        published: 2m
        processing: 10m
        resubmitted: 2m
~~~

These values are examples. Choose thresholds based on SLAs and actual processing times:

- `published`: how long a publication is allowed to wait before being considered stale.
- `processing`: maximum time a listener is allowed to stay in processing state.
- `resubmitted`: wait time after resubmission before being considered stale.
- `check-interval`: interval for checking old publications.

The Staleness Monitor **only marks records as FAILED**; it does not fix business root causes or guarantee automatic resubmission. Once status updates, alerts can detect the failure and the runbook guides recovery.

Do not set thresholds lower than normal processing times. A large event batch or slow downstream dependency could be marked stale even while the listener is still legitimately working.

## 7. Designing Metrics for Listeners

To alert when an event type stops being processed, maintain a set of metrics per **event type + listener** pair:

| Application Metric | Type | Purpose |
| --- | --- | --- |
| `shop.event.listener.completed` | Counter | Number of successful listener completions |
| `shop.event.listener.failed` | Counter | Number of exceptions thrown by the listener |
| `shop.event.listener.incomplete` | Gauge | Count of incomplete publications |
| `shop.event.listener.oldest.incomplete.age.seconds` | Gauge | Age of the oldest incomplete publication |
| `shop.event.listener.processing` | Gauge | Count of currently processing publications, if snapshot classifies status |

Use tags with finite value domains, such as:

- `event_type=OrderCompleted`
- `listener=inventory.order-completed`
- `module=inventory`

Do not put publication UUIDs, order IDs, tenant IDs, request IDs, or trace IDs into metric tags. Those values have high cardinality; keep them in logs/traces for investigating individual executions.

### Counting Invocation Outcomes Inside the Listener

You can count successes/failures directly inside the listener. Setting a stable listener ID helps correlate with the publication target:

~~~java
package com.example.shop.inventory;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryManagement {

    private final Counter completed;
    private final Counter failed;

    InventoryManagement(MeterRegistry registry) {
        this.completed = Counter.builder("shop.event.listener.completed")
                .tag("event_type", "OrderCompleted")
                .tag("listener", "inventory.order-completed")
                .register(registry);

        this.failed = Counter.builder("shop.event.listener.failed")
                .tag("event_type", "OrderCompleted")
                .tag("listener", "inventory.order-completed")
                .register(registry);
    }

    @ApplicationModuleListener(id = "inventory.order-completed")
    void on(OrderCompleted event) {
        try {
            updateInventory(event);
            completed.increment();
        } catch (RuntimeException exception) {
            failed.increment();
            throw exception;
        }
    }

    private void updateInventory(OrderCompleted event) {
        // Invoke inventory update business logic.
    }
}
~~~

This code counts **listener invocations**. When a publication is retried, each execution can increment the counter again. The completed counter does not represent unique completed publications. If you need unique publication counts, use registry statuses/IDs or a business deduplication mechanism.

Rethrowing the exception is essential so the framework and Event Publication Registry recognize that the listener failed. Do not swallow the exception after incrementing the failure counter, or the listener may be marked successful even though business work failed.

## 8. Measuring Backlog and Publication Age from the Registry

The Event Publication Registry provides APIs to query incomplete publications. In Spring Modulith 2.2, `EventPublicationRegistry.findIncompletePublications()` returns incomplete publications; each publication carries the event, target listener, publication date, completion attempts, and status.

For critical event types, you can periodically snapshot and update gauges. In Spring Modulith 2.2, `getLastPublicationDate()` reflects the most recent publish/resubmit timestamp; use this value to measure wait age after a resubmission rather than always measuring from the very first publication:

~~~java
package com.example.shop.observability;

import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicLong;

import com.example.shop.order.OrderCompleted;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.modulith.events.EventPublication;
import org.springframework.modulith.events.core.EventPublicationRegistry;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class OrderCompletedPublicationMetrics {

    private static final String LISTENER_ID = "inventory.order-completed";

    private final EventPublicationRegistry publications;
    private final AtomicLong incomplete = new AtomicLong();
    private final AtomicLong failed = new AtomicLong();
    private final AtomicLong oldestAgeSeconds = new AtomicLong();

    OrderCompletedPublicationMetrics(
            EventPublicationRegistry publications,
            MeterRegistry meters) {

        this.publications = publications;

        Gauge.builder("shop.event.listener.incomplete", incomplete, AtomicLong::get)
                .tag("event_type", "OrderCompleted")
                .tag("listener", LISTENER_ID)
                .register(meters);

        Gauge.builder("shop.event.listener.failed", failed, AtomicLong::get)
                .tag("event_type", "OrderCompleted")
                .tag("listener", LISTENER_ID)
                .register(meters);

        Gauge.builder("shop.event.listener.oldest.incomplete.age.seconds",
                        oldestAgeSeconds, AtomicLong::get)
                .tag("event_type", "OrderCompleted")
                .tag("listener", LISTENER_ID)
                .register(meters);
    }

    @Scheduled(fixedDelayString = "30000")
    void refresh() {

        var now = Instant.now();

        var pending = publications.findIncompletePublications().stream()
                .filter(publication -> publication.getEvent() instanceof OrderCompleted)
                .filter(publication -> LISTENER_ID.equals(
                        publication.getTargetIdentifier().getValue()))
                .toList();

        incomplete.set(pending.size());
        failed.set(pending.stream()
                .filter(publication ->
                        publication.getStatus() == EventPublication.Status.FAILED)
                .count());

        long oldest = pending.stream()
                .mapToLong(publication -> Math.max(0,
                        Duration.between(publication.getLastPublicationDate(), now).toSeconds()))
                .max()
                .orElse(0);

        oldestAgeSeconds.set(oldest);
    }
}
~~~

In the application, enable scheduling with `@EnableScheduling` if not already enabled. The listener ID in the snapshot must match the listener's `id`; if no ID is declared, the default target identifier is typically based on the listener method's full signature. For multiple event types/listeners, define an explicit allowlist configuration rather than accepting arbitrary dynamic event names.

This example is suitable for illustration and systems with moderate numbers of incomplete publications. `findIncompletePublications()` reads the set of incomplete publications; if the backlog is very large, do not scan the entire store every 30 seconds. In that case, consider aggregate/paged queries in the persistence repository or a dedicated snapshot table.

If completion mode is `DELETE`, completed publications are removed from the registry; therefore you cannot use the registry to query historical completions. Listener counters or a separate event analytics store remain necessary.

## 9. Types of Alerts Needed

Do not collapse everything into a single alert. A practical alert suite includes:

| Alert | Condition | Suggested Severity |
| --- | --- | --- |
| Event type no longer published | No publications in the time window despite expected business traffic | Warning |
| Event published but listener not completing | Publication counter increases, completion counter stays zero | Critical |
| Backlog too old | Age of incomplete publications exceeds SLA | Warning/Critical by threshold |
| Listener failures | Publications in `FAILED` or failure counter rises | Warning/Critical |
| Publications abandoned | `ABANDONED` records appear | Critical if event impacts business state |
| Consumer missing telemetry | Expected listener metric missing or scrape target down | Warning |

### Alert 1 — Event Type No Longer Published

Use when the producer should emit events on a schedule or predictable business volume. You can check publication counts in a window:

~~~promql
increase(module_events_published_total{
  module_event_type="OrderCompleted"
}[20m]) == 0
~~~

The Prometheus metric/label names in this example are normalized from Micrometer meters/tags; verify exact names at `/actuator/prometheus`. This alert only makes sense if completed orders are expected within every 20-minute window. If events are rare or traffic follows business hours, adjust the window or use a synthetic canary.

If the metric series has never been created yet, comparison expressions may return no series. You can use `absent_over_time(...)` for missing samples, combined with conditions confirming the service/producer is healthy and the business schedule actually expects events.

### Alert 2 — Event Published but Listener Not Completing

This is the most direct alert for this lesson's topic:

~~~promql
increase(module_events_published_total{
  module_event_type="OrderCompleted"
}[15m]) > 0
and
increase(shop_event_listener_completed_total{
  event_type="OrderCompleted",
  listener="inventory.order-completed"
}[15m]) == 0
~~~

The first condition confirms the producer emitted events; the second confirms the listener recorded zero successful invocations in the same window. You can add `for: 5m` in the Prometheus rule to avoid alerting when a batch of events was just published and the listener is still processing normally.

For this expression to evaluate reliably, register the listener counter upon bean creation (as in section 7), ensuring the series starts at 0 before the first event arrives.

### Alert 3 — Publication Backlog Too Old

~~~promql
shop_event_listener_oldest_incomplete_age_seconds{
  event_type="OrderCompleted",
  listener="inventory.order-completed"
} > 300
~~~

The 300-second threshold is an example. If the event processing SLA is 30 seconds, pick a threshold near the SLA plus a reasonable buffer. If a listener normally processes batches in 8 minutes, a 5-minute threshold will produce false positives.

### Alert 4 — Failed Publications

~~~promql
shop_event_listener_failed{
  event_type="OrderCompleted",
  listener="inventory.order-completed"
} > 0
~~~

The `failed` gauge in this example is the number of incomplete publications with status `FAILED`. Once publications are resubmitted and processed, the gauge drops. You can add an invocation failure counter to track failure rate over a window.

## 10. Example Prometheus Alert Rules

The following rules illustrate how to group alerts:

~~~yaml
groups:
  - name: spring-modulith-event-processing
    rules:
      - alert: OrderCompletedNotPublished
        expr: increase(module_events_published_total{module_event_type="OrderCompleted"}[20m]) == 0
        for: 5m
        labels:
          severity: warning
          module: order
        annotations:
          summary: "No new OrderCompleted events seen"
          description: "Check the producer and confirm whether business traffic was expected during this window."

      - alert: OrderCompletedNotProcessed
        expr: |
          increase(module_events_published_total{module_event_type="OrderCompleted"}[15m]) > 0
          and
          increase(shop_event_listener_completed_total{event_type="OrderCompleted",listener="inventory.order-completed"}[15m]) == 0
        for: 5m
        labels:
          severity: critical
          module: inventory
        annotations:
          summary: "OrderCompleted published but listener has not completed"
          description: "Inspect backlog, listener logs, executor, and Event Publication Registry."

      - alert: OrderCompletedPublicationTooOld
        expr: shop_event_listener_oldest_incomplete_age_seconds{event_type="OrderCompleted",listener="inventory.order-completed"} > 300
        for: 2m
        labels:
          severity: warning
          module: inventory
        annotations:
          summary: "OrderCompleted publication waiting too long"
          description: "The oldest publication has exceeded the configured age threshold."

      - alert: OrderCompletedPublicationFailed
        expr: shop_event_listener_failed{event_type="OrderCompleted",listener="inventory.order-completed"} > 0
        for: 1m
        labels:
          severity: critical
          module: inventory
        annotations:
          summary: "Failed OrderCompleted publications detected"
          description: "Inspect completion attempts, exceptions, and decide on resubmission."

      - alert: OrderCompletedPublicationAbandoned
        expr: shop_event_listener_abandoned{event_type="OrderCompleted"} > 0
        for: 1m
        labels:
          severity: critical
          module: inventory
        annotations:
          summary: "Abandoned OrderCompleted publications detected"
          description: "Inspect AbandonPolicy, event data, and decide on manual handling."
~~~

Metric/label names in these examples reflect Prometheus normalization and custom lesson metrics. Replace them with your application's actual exposition. Do not copy rules before verifying that metrics exist, labels match exact names, and counters are initialized upfront.

## 11. Monitoring Low/No-Traffic Cases with a Canary

For rare events, alerts based on "no events in 15 minutes" easily misfire. You can build a scheduled **synthetic event** in test environments or a dedicated canary flow:

1. A scheduler emits a canary event with a minimal payload.
2. The canary listener processes it and records a completion timestamp/metric.
3. Alert if the canary fails to complete within SLA.
4. The canary must never mutate real business data.

A canary verifies the producer, event publication, executor, listener, and completion-recording path end to end. However, it does not prove every business event is handled properly; you still need registry/backlog metrics for each critical event type.

Another option is relying on a business heartbeat: for example, an order completes every minute or an import batch runs every hour. Only use no-event alerts when that business schedule is confirmed.

## 12. Handling Retries and Resubmission

When an alert detects failed publications, do not immediately resubmit all events automatically. First determine:

- Is the listener hitting a transient error or unrecoverable bad data?
- Is the downstream service/database healthy again?
- Is the event idempotent?
- Is there a risk that an event already executed side effects while the completion-marking transaction failed?
- Has the publication already been resubmitted by another instance?

Spring Modulith provides APIs:

- `FailedEventPublications.resubmit(ResubmissionOptions)` since 2.0 to resubmit failed publications.
- `FailedEventPublications` is the abstraction for incomplete failed publications; `resubmit(ResubmissionOptions)` only resubmits publications currently in failed state.

Options can bound batch size, in-flight count, minimum age, and filters. For critical events, resubmit selectively by event type/target with batch limits and observe outcomes after each batch. In Spring Modulith 2.2, `IncompleteEventPublications` was deprecated in favor of the new lifecycle APIs.

**Resubmit does not mean exactly-once.** Listeners can be invoked multiple times; data mutations must be idempotent or use deduplication via event ID/business key.

Do not blindly enable `spring.modulith.events.republish-outstanding-events-on-restart=true` in multi-instance deployments. Spring Modulith documentation notes that republishing outstanding events on restart is generally discouraged in multi-instance deployments because another instance may still be processing them. Use proper resubmission mechanisms and understand registry claim/processing states.

## 13. `ABANDONED` and Stopping Retries by Policy

Since Spring Modulith 2.2, a publication can be marked `ABANDONED` if an `AbandonPolicy` decides retries should stop. For example:

- Payload cannot be deserialized due to schema incompatibility.
- Downstream returns a permanent error.
- Execution attempt count exceeded operational limits.

The property `spring.modulith.events.resubmission.abandon-after-attempts` defaults to `-1`, meaning framework default abandonment by attempt count is disabled. If you configure a policy/attempt limit, monitor abandoned publications separately because they are no longer included in normal resubmission flows.

An abandoned publication does not mean the listener succeeded. Never merge `ABANDONED` into `COMPLETED` in dashboards or alerts. It is a signal requiring operator review and manual handling/compensation.

Spring Modulith 2.2 provides the `AbandonedEventPublications` bean to read abandoned publications. You can use `findAll()` to populate a gauge by event type:

~~~java
long abandonedOrderCompleted = abandonedEventPublications.findAll().stream()
        .filter(publication -> publication.getEvent() instanceof OrderCompleted)
        .count();
~~~

Feed this value into the `shop.event.listener.abandoned` gauge with tag `event_type=OrderCompleted` so the `OrderCompletedPublicationAbandoned` rule has data. Use only a finite set of event types when creating metrics. This API also provides a purge operation; never call purge just to silence an alert because it deletes evidence of abandoned publications.

If `spring.modulith.events.completion-mode: DELETE` is configured, completed publications are deleted instead of retained. Completion mode also governs how `ABANDONED` publications are stored. When historical investigation is needed, consider `UPDATE` or `ARCHIVE` and define clear retention/purge policies.

## 14. False Positives and Limitations to Understand

| Cause | Why It Can False-Alarm | How to Reduce Noise |
| --- | --- | --- |
| No business traffic | Event type was not emitted during the window | Use business schedules, volume baselines, or canaries |
| Trace sampling | Some traces do not appear in backend even though listener ran | Rely on metrics/registry, not trace counts |
| Non-transactional listener | Registry does not record publications for plain listeners | Instrument custom success/failure or use transactional listeners |
| Unregistered listener | No target publication exists for an expected listener | Cross-check event types against expected consumers and integration tests |
| Completion mode DELETE | Registry deletes publications after completion | Use completion counters or archive mode if history is needed |
| Staleness monitor disabled | Hung publications stay in PROCESSING/PUBLISHED indefinitely without becoming FAILED | Configure non-zero staleness durations and alert on age |
| Threshold too low | Valid slow listeners get marked stale | Choose thresholds from actual latency distributions |
| Multiple instances | One instance may not see full state or local metrics only | Use aggregated backend, scrape all instances, preserve instance labels |
| Retries create multiple invocations | Completion counter increments multiple times for one publication | Distinguish invocation counters from unique publication states |
| Wrong metric labels | Alert query fails to match actual series | Inspect `/actuator/prometheus` and unit-test rules |

### Event Publication Registry Is Not an Event Broker Dashboard

The registry tracks publications to transactional listeners inside the application. If events are externalized to Kafka/RabbitMQ, also monitor broker-specific signals such as consumer lag, offset commits, dead-letter queues, and broker delivery failures. A publication marked completed may only mean the listener finished sending the message to the broker, not that external downstream consumers have processed it.

## 15. Runbook When an Alert Triggers

When receiving `OrderCompletedNotProcessed` or `OrderCompletedPublicationTooOld`:

1. **Verify the producer:** check `module.events.published` counter, source module, traffic, and event-publishing logs.
2. **Verify the target listener:** check listener ID, whether the bean is registered, and whether the registry created publications for that target.
3. **Check statuses:** distinguish `PUBLISHED`, `PROCESSING`, `FAILED`, `RESUBMITTED`, and `ABANDONED`.
4. **Inspect publication age and attempts:** determine whether backlog grew recently or a single old publication is stuck; check completion attempts and last resubmission date.
5. **Inspect the executor:** queue depth, thread pool saturation, rejected tasks, and listener execution duration.
6. **Inspect dependencies:** databases, APIs, or brokers called by the listener; look for exceptions and trace/log correlation.
7. **Fix the root cause:** resolve code/config bugs or restore downstream health before resubmitting.
8. **Controlled resubmission:** restrict by event type/target, batch size, and in-flight count; verify idempotency.
9. **Confirm recovery:** backlog shrinks, publications move to COMPLETED, completion metrics rise, and the alert auto-clears.
10. **Post-incident review:** add appropriate tests, dashboards, retry policies, or capacity adjustments.

Never delete failed publications just to turn a dashboard green. Purging or archiving must follow retention policies and have evidence that business state was handled or compensated.

## 16. Hands-On Lab: Creating Alerts for `OrderCompleted`

Set up an application with two modules `order` and `inventory`:

1. Add Spring Modulith Insight and an appropriate Event Publication Registry persistence integration.
2. Create `OrderCompleted` published within a transaction in the `order` module.
3. Create an `@ApplicationModuleListener(id = "inventory.order-completed")` listener in the `inventory` module.
4. Confirm the Event Publication Registry writes an entry for the listener and marks it completed upon success.
5. Enable Actuator metrics/Prometheus and verify `module.events.published` increments when publishing events.
6. Add custom listener completed/failed counters and backlog/oldest-age gauges.
7. Deliberately throw an exception in the test listener; confirm the publication is not marked completed and failure signals appear.
8. Deliberately slow down the listener past the threshold; verify the Staleness Monitor after configuration.
9. Write alerts for "published but no completion" and "oldest incomplete age exceeds SLA."
10. Pause publishing events to test the no-publish alert; verify the rule only triggers when traffic is expected.
11. Restore the listener and resubmit a bounded batch; verify backlog drops and the listener is idempotent.
12. Document real metric names/labels, alert thresholds, runbook owner, and recovery evidence.

Results recording template:

| Scenario | Publication Metric | Registry Status | Listener Completion | Expected Alert |
| --- | --- | --- | --- | --- |
| Listener succeeds | Increases | COMPLETED | Increases | None |
| Producer stops emitting | Flat | No new entry | Flat | No-publish if traffic expected |
| Listener throws exception | Increases | FAILED | Flat | Processing failure |
| Listener hangs | Increases | PROCESSING/PUBLISHED too long | Flat | Backlog/age |
| Publication resubmitted | Not necessarily new publication | RESUBMITTED → PROCESSING | Increases on completion | Alert clears after recovery |
| Listener abandoned | Increases | ABANDONED | Flat | Abandoned publication |

### Self-Check Questions

1. Why is `module.events.published` insufficient to prove a listener processed an event?
2. Does the Event Publication Registry create publication entries per event or per listener target?
3. How does `PUBLISHED` differ from `PROCESSING`?
4. Why do `FAILED` and `ABANDONED` need separate alerts?
5. Does the Staleness Monitor run when all durations are zero?
6. If a listener uses plain `@EventListener`, why might the registry not record publications?
7. Why can a "no events in 15 minutes" alert be wrong for rare events?
8. Why must you distinguish completion invocation counters from unique publication counts?
9. How does completion mode `DELETE` affect querying historical completed publications?
10. Why does event resubmission require idempotency?

## 17. Summary

Alerting when an event type stops being processed requires observing both **the publishing side** and **the consuming side**. Spring Modulith Insight provides `module.events.published` metrics to track publications; these metrics do not measure listener completion. The Event Publication Registry records publications per transactional listener and provides evidence of incomplete publications. Since Spring Modulith 2.0, lifecycle statuses distinguish pending, processing, completed, failed, and resubmitted; Spring Modulith 2.2 adds abandoned.

A reliable alerting setup combines publication counters, listener success/failure counters, backlog/age gauges, the Staleness Monitor, and canaries for scheduled events. Alerts must distinguish producers not emitting events from consumers not completing them, use SLA-based thresholds, and avoid high-cardinality labels. When an alert fires, inspect the registry, listener targets, executors, downstream dependencies, and idempotency before resubmitting. That way, dashboards reflect events genuinely crossing application module boundaries and completing processing.

## References

- [Spring Modulith 2.2 — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html).
- [Spring Modulith 2.2 — Production-ready Features and Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith — EventPublicationRegistry API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/EventPublicationRegistry.html).
- [Spring Modulith — EventPublication API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventPublication.html).
- [Spring Modulith — FailedEventPublications API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/FailedEventPublications.html).
- [Spring Modulith — AbandonedEventPublications API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/AbandonedEventPublications.html).
- [Spring Modulith — ApplicationModuleListener API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html).
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).
