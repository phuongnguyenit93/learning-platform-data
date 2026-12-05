# Alerting on Abnormal Event Publication Increases

> **Chapter:** Alerting  
> **Learning Module:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`  
> **Focus:** Use Spring Modulith to document application module boundaries and observe interactions between parts of a Spring Boot application. Learn module graphs, Actuator, event metrics, tracing, and context propagation to verify modular architecture in production.

## 1. Why Alert on Event Publications?

In a Spring Modulith application, application modules can communicate via domain events. For example, the `order` module publishes `OrderCompleted` after an order finishes. Listeners in `inventory`, `payment`, or `notification` modules can then continue processing that event.

~~~mermaid
flowchart LR
    Order["order module"]
    Event["OrderCompleted"]
    Inventory["inventory listener"]
    Notification["notification listener"]
    Metrics["module.events.published"]
    Alert["Prometheus alert"]
    Order --> Event
    Event --> Inventory
    Event --> Notification
    Event --> Metrics --> Alert
~~~

When the number of event publications rises abnormally fast, the system may be experiencing one of these scenarios:

- Business traffic spikes during a campaign or peak hours.
- A single request or transaction accidentally publishes the same event multiple times.
- Two listeners or modules form an event loop.
- A listener emits follow-up events in a way that amplifies total event volume.
- Slow consumers cause publications to accumulate in the registry or broker.
- Retries/resubmissions generate additional processing attempts.
- A code change causes events to be published across more business branches than intended.

A good alert helps the operations team spot changes before backlog, processing latency, or business errors become severe. However, **an increase in published events does not by itself prove that listeners are failing or that publications are backlogged**. Combine event metrics with publication state, traces, logs, and business metrics.

### Learning Objectives

After this lesson, you will be able to:

1. Understand the event publication metrics provided by Spring Modulith.
2. Distinguish event publication rate from pending, processing, or failed publications.
3. Collect Micrometer metrics using Spring Boot Actuator and Prometheus.
4. Write PromQL to detect abnormal increases in event volume.
5. Design alerts per module and event type with both absolute and baseline thresholds.
6. Add custom metrics for backlog, publication age, and failure states.
7. Use Prometheus alert rules, Alertmanager, and runbooks to handle alerts.
8. Avoid alert noise, event loops, and excessive metric cardinality.

## 2. Which Event Metrics Does Spring Modulith Provide?

Spring Modulith observability registers metrics for domain events published in the application. Key aggregate metrics are:

- `module.events.published` — aggregate counter of event publications.
- `module.events.published.$moduleIdentifier.$simpleEventTypeName` — counter for each module's specific event type, which can receive custom tags.

The aggregate metric has low-cardinality keys:

| Tag | Meaning |
|---|---|
| `module.event.type` | Name of the published event type |
| `module.identifier` | Identifier of the publishing module |
| `module.name` | Display name of the module |

These tags let you filter and group event publications by module or event type. Per-event metrics can be customized with `ModulithEventMetricsCustomizer`.

### 2.1. Distinguishing the Counter from the Publication Registry

These two mechanisms answer different questions:

| Mechanism | Question Answered | Data |
|---|---|---|
| `module.events.published` | How many domain events were published? | Cumulative counter, used to compute rate or event count over a window |
| Event Publication Registry | Which transactional listeners received the event, and how far has processing progressed? | Publication records and processing statuses |
| Trace/span | Which steps did a request or listener execute, and how long did they take? | Timeline of instrumented operations |
| Business metrics | How many orders, payments, or transactions actually succeeded? | Business indicators |

A single published event can create multiple publication records if multiple transactional listeners need to receive it. Therefore, the number of events and the number of publication records are not necessarily equal.

The `module.events.published` counter is also not the count of events waiting to be processed. Do not use this counter to conclude that backlog is growing, listeners are failing, or events were processed successfully.

### 2.2. Publication Registry Tracks Each Listener

The Event Publication Registry records publications for transactional event listeners. By default, listeners annotated with `@TransactionalEventListener` or an appropriate meta-annotation are tracked. The registry stores publication records within the original business transaction; when a listener completes successfully, the record is marked completed. If a listener fails, the record remains so the system can recover.

Since Spring Modulith 2.0, the publication lifecycle distinguishes the following statuses:

| Status | Meaning |
|---|---|
| `PUBLISHED` | Publication recorded and awaiting listener processing |
| `PROCESSING` | Listener picked up the publication and is executing |
| `COMPLETED` | Listener finished successfully |
| `FAILED` | Listener threw an exception or publication was marked stale |
| `RESUBMITTED` | Failed publication was sent for reprocessing |
| `ABANDONED` | Publication stopped retrying per policy; available since Spring Modulith 2.2 |

These statuses help pinpoint backlog and failures accurately. Versions prior to 2.0 do not have this full status lifecycle; verify APIs and documentation for the exact version your project uses.

## 3. Correctly Interpreting Abnormal Event Publication Spikes

A counter only increases over time. Looking at cumulative values, it rises even during normal system operation. Alerts should rely on the rate of increase or the count of events generated over a time window.

| Time | Cumulative Counter | Events Added in 5 Min | Notes |
|---|---:|---:|---|
| 09:00 | 10,000 | — | Starting value |
| 09:05 | 10,250 | 250 | 50 events/min |
| 09:10 | 10,500 | 250 | Steady pace |
| 09:15 | 12,000 | 1,500 | Jumped to 300 events/min |
| 09:20 | 13,800 | 1,800 | Sustained elevation |

In this example, the counter is not abnormal simply because its cumulative value grows. The signal worth investigating is the publication rate jumping from 50 to 300 events/minute across consecutive windows.

### 3.1. Rate and Increase

In Prometheus:

- `rate(counter[5m])` computes the average per-second growth rate over a 5-minute window and handles counter resets.
- `increase(counter[5m])` estimates the total counter increase over a 5-minute window.
- `sum by (...)` aggregates series across the labels you want to keep.

Use `rate` when comparing events/second. Use `increase` when alerting on total events within a time window. Do not set spike thresholds directly on raw cumulative counter values.

### 3.2. A Spike Can Be Legitimate

For example, a flash-sale campaign causes orders to quadruple. If each order emits one `OrderCompleted` event, an event rate increase proportional to business traffic is normal.

Conversely, if the request rate is flat while `OrderCompleted` quadruples, check:

- Is a single use case emitting the event multiple times?
- Is any listener re-emitting the original event?
- Is there a loop between modules?
- Are unexpected retries or resubmissions happening?
- Is an event being emitted across multiple intermediate states?

To reduce false positives, compare the event rate against related business traffic, such as orders created or transactions completed. Events per transaction is often more meaningful than a system-wide event threshold.

## 4. Collecting Metrics via Spring Boot Actuator

The Spring Modulith Insight starter is a convenient way to enable actuator and observability support. To let Prometheus scrape Micrometer metrics, the application needs a Prometheus registry compatible with your Spring Boot/Micrometer version.

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Manage versions via compatible Spring Boot and Spring Modulith BOMs. If the project already includes the Insight starter or Prometheus registry through another dependency, do not declare duplicates.

Configure exposure for health and Prometheus endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

After the application starts, check:

- `GET /actuator/metrics/module.events.published` — inspect the Micrometer meter, measurements, and tags.
- `GET /actuator/prometheus` — inspect the Prometheus scrape format.

Do not expose unnecessary actuator endpoints to public networks. In production, restrict endpoint access using network policies, authentication, or a dedicated management interface.

### 4.1. Verifying the Actual Metric Name

With the Prometheus registry, Micrometer meter names are typically converted to Prometheus format, e.g.:

~~~text
module.events.published
    -> module_events_published_total
~~~

Exact names depend on the registry and naming convention. Inspect `/actuator/prometheus` before writing PromQL. The illustrative examples below assume the metric is exported as `module_events_published_total` and tags map to `module_identifier`, `module_event_type`, and `module_name`. If your actual endpoint uses different labels, substitute the real label names in your queries.

~~~text
module_events_published_total{
  module_identifier="order",
  module_event_type="OrderCompleted",
  module_name="Order"
} 18240
~~~

The value `18240` is a cumulative counter, not an event rate and not a count of incomplete publications.

### 4.2. Configuring Prometheus Scraping

~~~yaml
scrape_configs:
  - job_name: shop-service
    metrics_path: /actuator/prometheus
    scrape_interval: 30s
    static_configs:
      - targets:
          - shop-service:8080
~~~

In Kubernetes or service-discovery environments, replace static targets with your discovery mechanism. Ensure Prometheus can reach the endpoint over the internal network.

Before creating alerts, verify that the application target is UP, the metric appears, label values match expectations, and the counter increments when the application actually publishes events.

## 5. Writing PromQL to Detect Spikes

### 5.1. Viewing Event Rate by Module and Event Type

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
~~~

The result is events/second per module and event type. This is the baseline query for building dashboards or checking metrics before setting alerts.

To view total events in 5 minutes:

~~~promql
sum by (module_identifier, module_event_type) (
  increase(module_events_published_total[5m])
)
~~~

### 5.2. Alerting on Absolute Thresholds

For example, alert when a module publishes more than 10 events/second for at least 10 minutes:

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
) > 10
~~~

The threshold of 10 events/second is only an example. Measure actual traffic and set separate thresholds per event type. `OrderCompleted` may have a vastly different volume than `PaymentCaptured`.

### 5.3. Alerting on Increases Relative to Baseline

For example, comparing the current rate to the same time on the previous day:

~~~promql
(
  sum by (module_identifier, module_event_type) (
    rate(module_events_published_total[5m])
  ) > 5
)
and
(
  sum by (module_identifier, module_event_type) (
    rate(module_events_published_total[5m])
  )
  >
  3 *
  sum by (module_identifier, module_event_type) (
    rate(module_events_published_total[5m] offset 1d)
  )
)
~~~

This query requires the current rate to exceed 5 events/second and exceed three times the rate of the corresponding window one day earlier. Both thresholds are examples requiring calibration.

The baseline condition may return no results if the series did not yet exist at the offset time. For new applications or new event types, start with absolute thresholds; enable baseline comparisons only once sufficient history exists. Systems with weekly or seasonal cycles should consider baselines from the same day of the week or time slot rather than only a one-day offset.

### 5.4. Normalizing Against Business Traffic

An event spike may simply reflect higher order volume. If you have a business counter such as orders created, you can track the ratio:

~~~promql
sum(rate(module_events_published_total{module_event_type="OrderCompleted"}[5m]))
/
clamp_min(
  sum(rate(shop_orders_completed_total[5m])),
  1
)
~~~

The query above only illustrates the idea. `shop_orders_completed_total` is an application-defined business metric; it is not a built-in Spring Modulith metric.

An abnormally rising events-per-transaction ratio can indicate duplicate event publishing or a logic change. Pick a semantically matching denominator: order-completion events should be compared against completed orders, not unrelated total HTTP requests.

## 6. Creating Prometheus Alert Rules

Prometheus alert rules turn PromQL into alerting states. The `for` field requires the condition to remain true for a period before transitioning to firing; this reduces alerts caused by brief spikes. Alertmanager handles grouping, routing, silencing, and notification delivery.

Example `spring-modulith-alerts.yml` file:

~~~yaml
groups:
  - name: spring-modulith-event-publications
    interval: 30s
    rules:
      - alert: SpringModulithEventPublicationSpike
        expr: |
          (
            sum by (module_identifier, module_event_type) (
              rate(module_events_published_total[5m])
            ) > 10
          )
          and
          (
            sum by (module_identifier, module_event_type) (
              rate(module_events_published_total[5m])
            )
            >
            3 *
            sum by (module_identifier, module_event_type) (
              rate(module_events_published_total[5m] offset 1d)
            )
          )
        for: 10m
        labels:
          severity: warning
          team: application-platform
        annotations:
          summary: "Abnormal event publication increase in module {{ $labels.module_identifier }}"
          description: "Event {{ $labels.module_event_type }} is being published at a rate of {{ $value }} events/second."
          runbook_url: "https://runbooks.example.invalid/spring-modulith/event-publication-spike"
~~~

In this example, `expr` requires the event rate to exceed both an absolute threshold and three times the baseline. `for: 10m` only transitions the alert to firing if the condition holds continuously for 10 minutes. `severity` and `team` help Alertmanager route notifications. `summary`, `description`, and `runbook_url` provide context for responders.

Replace the placeholder runbook URL with your operations team's real internal address. Do not copy example thresholds verbatim into production without verifying traffic first.

### 6.1. Distinguishing Pending and Firing

Prometheus has two common active states:

- **Pending:** the alert condition is true, but has not yet met the `for` duration.
- **Firing:** the condition has held long enough and the alert should be dispatched.

If the condition clears before `for` elapses, the alert returns to inactive without sending a notification. The `keep_firing_for` field can keep an alert firing for an extra period after the condition clears, helping prevent flapping notifications in certain cases.

### 6.2. Using Alertmanager to Manage Notifications

Prometheus evaluates conditions. Alertmanager is responsible for sending notifications and managing grouping, routing, silencing, inhibition, and rate limiting to avoid spam.

Do not send a separate notification for every event or every order ID. Group alerts by service, module, and event type so responders can assess incident scope.

## 7. Alerting on Backlogs and Failed Publications

A high event rate only shows that many events are being emitted. To detect listeners falling behind, observe the Event Publication Registry or an equivalent state source.

### 7.1. Metrics to Track

| Indicator | Meaning | Alert When |
|---|---|---|
| Publication count by status | Count of PUBLISHED, PROCESSING, FAILED, RESUBMITTED records | FAILED grows or backlog steadily increases |
| Oldest publication age | Age of the oldest incomplete record | Exceeds event processing SLA |
| Completion latency | Time from publish to complete | p95/p99 spikes |
| Completion attempts | Number of listener execution attempts | Exceeds expected retry limits |
| Abandoned publications | Publications stopped retrying per policy | New records become abandoned |
| Event rate | Rate of published events | Spikes relative to baseline |

The status metrics in the table above are operational metrics you should add to your application or storage layer. They are **not default metric names provided by Spring Modulith**.

### 7.2. Designing Custom Metrics for the Publication Registry

You can define a custom metric set, for example:

~~~text
app_modulith_event_publications{
  module_identifier="order",
  event_type="OrderCompleted",
  status="FAILED"
} 4

app_modulith_event_publication_oldest_age_seconds{
  module_identifier="notification",
  event_type="OrderCompleted",
  status="PUBLISHED"
} 420
~~~

These two metrics are application-defined conventions:

- `app_modulith_event_publications` is a gauge of publication counts by status.
- `app_modulith_event_publication_oldest_age_seconds` is the age of the oldest publication per group.

The data source can be the Event Publication Registry/API or an efficient aggregate query against the publication store. With large backlogs, do not load full event payloads and materialize every record on every Prometheus scrape. Compute aggregates on a controlled schedule or use an appropriate read-only query.

In multi-replica deployments sharing one publication store, avoid summing the same global count across every Pod. Export the metric from a single collector/job or choose an aggregation method that does not multiply backlog counts by replica count.

### 7.3. Alerting on Failed Publications

~~~promql
sum by (module_identifier, event_type) (
  app_modulith_event_publications{status="FAILED"}
) > 0
~~~

A single failed publication may warrant immediate investigation, especially for payment or order-completion events. For events that auto-retry without violating SLAs, teams can use count or duration thresholds before paging.

### 7.4. Alerting When Publications Grow Too Old

~~~promql
max by (module_identifier, event_type) (
  app_modulith_event_publication_oldest_age_seconds{
    status=~"PUBLISHED|PROCESSING|RESUBMITTED"
  }
) > 300
~~~

This example alerts when an incomplete publication is older than 300 seconds. Thresholds must align with listener SLAs; a batch listener that legitimately runs for 8 minutes should not trigger an alert at 5 minutes.

### 7.5. Configuring the Staleness Monitor

Since Spring Modulith 2.0, the Staleness Monitor can mark publications in `PUBLISHED`, `PROCESSING`, or `RESUBMITTED` states as `FAILED` once they exceed configured durations.

~~~yaml
spring:
  modulith:
    events:
      staleness:
        check-interval: 1m
        published: 3m
        processing: 10m
        resubmitted: 5m
~~~

These values are examples. By default, all three durations (`published`, `processing`, and `resubmitted`) are zero; when all are zero, the Staleness Monitor registers no scheduled task. When at least one duration is non-zero, the monitor runs on `check-interval` and marks stale publications as FAILED.

The Staleness Monitor **marks records FAILED; it does not automatically resubmit every publication**. Recovery requires an appropriate resubmission mechanism and policy.

Do not set `processing` shorter than valid listener execution times. If a listener is still running while its publication is marked stale, a resubmission could execute side effects multiple times. Listeners need idempotency, and staleness thresholds must reflect real execution times.

## 8. Using `ModulithEventMetricsCustomizer` Properly

Spring Modulith lets you add tags to metrics for specific event types via `ModulithEventMetricsCustomizer`.

~~~java
@Configuration
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
                OrderCompleted.class,
                (event, meter) -> meter.tags(
                        "sales-channel", event.salesChannel()
                )
        );
    }
}
~~~

The `sales-channel` tag is appropriate if its value domain is small and controlled, such as `web`, `mobile`, or `partner`.

Do not add continuously varying values like order IDs, customer IDs, emails, transaction UUIDs, exact timestamps, raw exception messages, or event payloads. Those values create huge numbers of time series, increasing Prometheus memory and cost while making dashboards and alerts difficult to aggregate.

If you need to investigate a specific order, use trace IDs, logs with correlation IDs, or business lookup systems instead of metric labels.

## 9. Designing Thresholds and Alert Severities

Good thresholds depend on event characteristics, normal load, and business impact. Do not apply the same threshold to every module.

| Severity | Example Condition | Action |
|---|---|---|
| Info | Slight event rate increase during peak hours | Monitor dashboard |
| Warning | Event rate exceeds baseline for 10 minutes | Inspect traffic, event types, and traces |
| Critical | FAILED publications rise or oldest age seriously breaches SLA | On-call inspects listeners/store and decides recovery |
| Page | Critical event fails to complete, directly impacting transactions | Trigger incident process |

Not every spike requires paging. Alerts should only page when there is likely impact on users, data, or SLAs.

### 9.1. Choosing a Baseline

You can use fixed thresholds per module/event type, compare against the same time window the day before, the same day of the week, a 7- or 28-day rolling average/percentile, or the ratio of events per business transaction.

When systems have seasonality, baselines must reflect real cycles. A spike on a campaign day may be normal; a small but sustained spike in payment events may be far more concerning.

### 9.2. Combining Multiple Signals to Reduce False Positives

For instance, only alert on a spike if the event rate exceeds both an absolute threshold and the baseline, and either the event-to-transaction ratio rises or backlog/oldest age increases afterward.

If event rate rises proportionally with business transactions, listeners stay within SLA, and backlog does not grow, it is likely legitimate traffic.

### 9.3. Monitoring Missing Data

Missing metrics can happen because the application has not published any events yet, Prometheus cannot scrape the endpoint, the registry is misconfigured, the target lost connectivity, or new series have not been created.

Do not interpret missing event metrics as "no errors" or "no lost events." Monitor target availability separately with `up` and consider expected heartbeats/metrics if missing telemetry alerts are needed.

## 10. Event Publication Dashboard

An operational dashboard should include panels that quickly answer: which event is spiking, which module is emitting heavily, and are listeners keeping up?

| Panel | Query or Data |
|---|---|
| Event publication rate | `rate(module_events_published_total[5m])` |
| 5-minute event count | `increase(module_events_published_total[5m])` |
| Rate by module | `sum by (module_identifier)` |
| Rate by event type | `sum by (module_event_type)` |
| Failed publications | Custom gauge for status FAILED |
| Oldest incomplete publication | Custom oldest-age gauge |
| Completion latency | Custom histogram or timer |
| Business throughput | Order/payment completed metrics |
| Listener traces | Trace backend with module invocation spans |

A panel showing only event rates makes it hard to distinguish legitimate growth from anomalies. Place it alongside HTTP request rate, business throughput, backlog, failed publications, listener duration, dependency errors, and trace timelines of sample requests.

## 11. Runbook: Handling an Event Publication Spike Alert

When receiving `SpringModulithEventPublicationSpike`, follow this sequence.

### Step 1 — Determine Scope

From alert labels, note the publishing module, event type, current event rate, increase relative to baseline, service/environment, and start time.

Do not start by resubmitting events or restarting services before knowing the root cause.

### Step 2 — Compare Against Business Traffic

Check request rates, order/payment throughput, and business metrics. If event rate increases alongside business throughput, the spike may be legitimate.

If event rate increases while transaction counts remain unchanged, investigate duplicate publications or event loops.

### Step 3 — Inspect the Event Producer

Examine traces and logs for the publishing module:

- Is a use case emitting the event multiple times?
- Is a retry branch republishing the original event?
- Is a listener emitting a new event that triggers the original listener again?
- Did a recent change cause an event to be published across multiple states?
- Was a batch job or scheduler recently re-enabled?

### Step 4 — Inspect the Publication Registry

If the registry is configured, check statuses:

- PUBLISHED growing: listeners have not picked up or cannot keep up.
- PROCESSING growing long: listeners may be slow, hung, or running long tasks.
- FAILED growing: listeners are throwing exceptions or publications were marked stale.
- RESUBMITTED growing: recovery/retry activity is occurring.
- ABANDONED growing: policy stopped retries; verify business impact and cause.

Do not confuse a `PROCESSING` publication with a `FAILED` publication. Likewise, do not assume every non-`COMPLETED` publication means lost data; the listener may still be legitimately executing.

### Step 5 — Find Slow or Failing Listeners

Use the trace backend to inspect module-entry spans and listener spans. Check execution time, exceptions/status, external calls, lock contention, database latency, retry counts, and context propagation if listeners run asynchronously.

If traces are missing, check sampling/exporters and log correlation. Missing traces do not prove a listener did not run.

### Step 6 — Decide on Recovery

Only resubmit after verifying that transient errors are resolved or safely retryable, listeners are idempotent, batch size/concurrency are appropriate, no other instance is already processing the same publication, and resubmission will not overload the backend further.

Spring Modulith 2.0 provides `FailedEventPublications` and `ResubmissionOptions` APIs for selective resubmission of failed publications. Do not perform bulk resubmissions as a knee-jerk reaction before diagnosing the cause.

### Step 7 — Confirm Recovery

After remediation, confirm that event rate returns to a reasonable level, failed publications stop increasing, oldest incomplete age drops, listener completion normalizes, business transactions succeed, and the alert resolves.

Document the root cause, timestamps, module/event type, recovery actions, and follow-up changes needed to prevent recurrence.

## 12. Common Alerting Pitfalls

### 12.1. Alerting on Cumulative Counters

An expression like `module_events_published_total > 100000` stays true forever once the counter crosses 100,000. Use `rate` or `increase` to detect changes over time.

### 12.2. Treating Event Rate as Backlog

Event rate measures published events. Backlog is the count of incomplete publications or their wait age. You need custom metrics from the registry/store or corresponding queue source.

### 12.3. Using One Threshold for All Events

A rare event like `RefundRequested` and a frequent event like `OrderItemViewed` have very different distributions. Split alerts by module/event type or business criticality.

### 12.4. Omitting `for`

A 30-second spike rarely warrants waking on-call. Use `for` to require the condition to persist long enough, unless a critical event demands immediate response.

### 12.5. Putting IDs in Metric Labels

Order IDs or customer IDs create a separate series per value. Use traces/logs to locate specific entities; keep only low-cardinality dimensions in metrics.

### 12.6. Resubmitting Before Fixing the Root Cause

If listeners fail because a downstream service is still down, repeated resubmission only increases load and completion attempts. Fix the dependency, bound batch size/concurrency, and then resubmit in a controlled manner.

### 12.7. Not Monitoring Publication Age

A listener may hang or run too long without throwing an exception. Track the age of `PUBLISHED`/`PROCESSING`/`RESUBMITTED` records to catch these stalls.

### 12.8. Treating `ABANDONED` as `COMPLETED`

`ABANDONED` means policy decided to stop retrying. It is not success. For business-critical events, alert on it and maintain a manual remediation process.

## 13. Practice: Creating an Alert for `OrderCompleted`

Build a Spring Modulith application with `order`, `inventory`, and `notification` modules. The `order` module publishes the `OrderCompleted` event; the other two modules handle it via listeners.

### Part A — Observe Metrics

1. Add the Insight starter and a compatible Prometheus registry.
2. Expose `/actuator/prometheus`.
3. Send several order-completion requests.
4. Inspect the `module.events.published` counter.
5. Verify module and event type tags.
6. Use PromQL `rate` and `increase` to inspect volume over a 5-minute window.

### Part B — Create a Controlled Spike

1. Send requests at a steady rate to establish a baseline.
2. Increase order-creation rate in the test environment.
3. Observe event rates by module and event type.
4. Compare event rate against actual order counts.
5. Modify test code to emit the same event twice for a single use case.
6. Observe the events-per-business-transaction ratio and identify the duplicate signature.

### Part C — Simulate Slow or Failing Listeners

1. Add controlled latency in a test listener.
2. Observe `PUBLISHED`/`PROCESSING` and oldest age if custom registry metrics are present.
3. Make the listener throw an exception in testing.
4. Check `FAILED` publications if using a Spring Modulith version with lifecycle statuses.
5. Restore the listener and perform selective resubmission.
6. Verify completion and correct business state without duplicate side effects.

### Part D — Verify Alert Lifecycle

1. Load the alert rule into Prometheus.
2. Generate an event rate above threshold.
3. Confirm the alert stays pending during the `for` window.
4. Sustain the condition long enough to transition to firing.
5. Inspect labels, annotations, and Alertmanager routing.
6. Stop the spike and confirm the alert resolves.
7. Tune thresholds to avoid alerting during normal peak hours.

### Expected Outcomes Table

| Scenario | Event Rate | Registry/Backlog | Alert |
|---|---|---|---|
| Normal traffic | Steady | Low | Inactive |
| Legitimate business traffic growth | Increases proportionally | Listeners keep up | May stay inactive if baseline/ratio stays normal |
| Duplicate events | Grows faster than business throughput | May increase publication records | Warning if rule breached |
| Slow listener | May look normal | `PROCESSING`/`PUBLISHED` age increases | Backlog/age alert |
| Failing listener | May look normal | `FAILED` increases | Failed publication alert |
| Controlled resubmission | May cause brief burst | `RESUBMITTED` then `PROCESSING` | Monitor during recovery |
| Listener recovered | Returns to baseline | Oldest age drops, `FAILED` stabilizes | Resolved |

These are expected outcomes for the lab exercise, not a report of a Prometheus server or application already executed in this repository.

## 14. Production Deployment Checklist

- [ ] Spring Modulith observability is enabled and metrics appear in Actuator.
- [ ] Prometheus scrapes the correct `/actuator/prometheus` endpoint.
- [ ] Actual metric and label names verified before writing PromQL.
- [ ] Event rates computed with `rate` or `increase`, not thresholds on cumulative counters.
- [ ] Alerts grouped by module and event type.
- [ ] Absolute and baseline thresholds tailored to traffic.
- [ ] Event rate compared against business transaction rate.
- [ ] Separate metrics exist for failed publications and oldest incomplete age if needed.
- [ ] Status lifecycle and Staleness Monitor match the Spring Modulith version in use.
- [ ] Staleness durations exceed valid listener execution times per SLA.
- [ ] Listeners are idempotent before enabling automatic or manual resubmission.
- [ ] Alerts include `for`, severity, owner, and runbook.
- [ ] Alertmanager grouping, routing, silencing, and rate limiting configured.
- [ ] Metric labels contain no order IDs, customer IDs, or unbounded dynamic data.
- [ ] Dashboards combine event rate, business throughput, backlog, errors, and traces.
- [ ] Verification procedure exists after resubmission to monitor for duplicate side effects.

## 15. Key Takeaways

- `module.events.published` is a counter of published events, not backlog or failed listener counts.
- One event can generate multiple publication records because the registry tracks each transactional listener.
- Use `rate` or `increase` to detect spikes; compare against baselines and business throughput to reduce false positives.
- Since Spring Modulith 2.0, publication statuses distinguish `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `RESUBMITTED`; `ABANDONED` was added in 2.2.
- The Staleness Monitor does not run by default because default durations are zero. When enabled, it marks stale publications as `FAILED`; resubmission requires separate policies and recovery actions.
- Alerts should provide module, event type, rate, baseline, and runbook so responders can identify root causes.
- Do not store business IDs in metric labels; use traces and logs when investigating individual transactions.

## References

1. [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — Insight starter, module observability spans, and event metrics.
2. [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html) — Event Publication Registry, publication lifecycle, staleness monitor, and resubmission.
3. [Spring Modulith — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html) — Properties `spring.modulith.events.staleness.*`, completion mode, and registry triggers.
4. [Spring Modulith — EventPublication API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventPublication.html) — Publication status, publication date, and completion attempts.
5. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Micrometer metrics and Actuator endpoints.
6. [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — Time series, selectors, and PromQL.
7. [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, and time-series analysis functions.
8. [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `for`, `keep_firing_for`, labels, annotations, and alert states.
9. [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) — Grouping, routing, silencing, and notification handling.
