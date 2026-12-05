# Error and retry metrics

Error and retry metrics let operations teams see how well application events are being processed, which listeners fail frequently, which publications are building up, and whether retry mechanisms are returning the system to normal. A dashboard that only counts exceptions is not enough: you need to measure processing counts, success rates, scheduled retries, exhausted retries, age of incomplete publications, and latency from event publication to listener completion.

In Spring Modulith, `@ApplicationModuleListener` supports asynchronous post-commit event delivery; the Event Publication Registry tracks publication status to transactional listeners and helps detect incomplete publications. The registry is an important source of truth for publication delivery status, while application metrics describe health, performance, and retry policy behavior. Distinguish these two aspects so an incomplete publication is not mistaken for a scheduled retry.

## 1. Which operational questions do metrics answer?

For each event flow, the operations team needs to answer:

- How many times was a listener invoked, and how many times did it succeed?
- Is the error rate rising, or are there only isolated errors?
- Are errors concentrated in a specific listener, event type, or root-cause category?
- How many retries are scheduled, waiting, running, or exhausted?
- How long has the oldest incomplete publication been sitting?
- Is the backlog growing faster than the processing rate?
- After an error spike, are events succeeding on retry?
- Does processing latency remain within the business SLO?

Metrics should measure aggregated state and trends. To investigate a specific event, use logs and traces with `event_id`, `publication_id`, or correlation ID. Do not put these unique identifiers into metric labels because they cause unbounded cardinality growth.

## 2. Distinguishing attempt, failure, retry, and incomplete publication

These concepts are related but not synonymous:

| Concept | Meaning | Common metrics |
| --- | --- | --- |
| Attempt | One actual start of listener processing for a publication. | Total attempts, processing duration. |
| Success | One attempt completing successfully under the chosen transaction boundary. | Total successes, success ratio. |
| Failure | One attempt ending with an error. | Total failures by error category. |
| Retry scheduled | Policy decides to try again at a later time. | Scheduled retries, retry delay. |
| Retry executed | A retry attempt actually starts. | Retry attempts, retry duration. |
| Retry exhausted | A publication or task has exhausted its retry budget. | Exhausted retry count, events needing intervention. |
| Incomplete publication | The registry has not yet recorded listener completion for the publication. | Incomplete publication count, oldest publication age. |

A failure does not necessarily lead to a retry. Data errors or contract errors may be classified as non-retryable. Conversely, an incomplete publication may result from a process stopping mid-flight, even when no exception was recorded. Nor is a scheduled retry the same as an executed retry: the task may still be waiting for its scheduled time.

Do not use a single generic counter named `event_errors` to represent all states. Separating metrics by meaning prevents dashboards and alerts from drawing false conclusions.

## 3. Core metric set

A minimal metric set should include the following groups:

| Group | Suggested metric | Measurement type | Purpose |
| --- | --- | --- | --- |
| Processing | `application.event.processing` | Timer | Duration of each attempt; provides count, mean, and percentiles. |
| Processing | `application.event.failures` | Counter | Failed attempts by listener and error category. |
| Processing | `application.event.successes` | Counter | Successful attempts. |
| Retry | `application.event.retry.scheduled` | Counter | Number of times policy schedules a retry. |
| Retry | `application.event.retry.executed` | Counter | Number of retries that actually start. |
| Retry | `application.event.retry.exhausted` | Counter | Number of tasks exhausting retry budget. |
| Retry | `application.event.retry.delay` | Timer/Distribution summary | Elapsed time from failure to the next attempt. |
| Registry | `application.event.publication.incomplete` | Gauge | Number of incomplete publications. |
| Registry | `application.event.publication.oldest.age` | Gauge | Age of the oldest incomplete publication. |
| Queue | `application.event.retry.backlog` | Gauge | Number of tasks waiting for retry. |
| Queue | `application.event.dead_letter` | Counter/Gauge | Number of events moved to dead-letter or currently stored there. |
| Capacity | `application.event.in_flight` | Gauge | Number of attempts currently executing. |

The metric names above are illustrative application conventions; align naming conventions with Micrometer, the metrics backend, and the dashboard system in use. Some values can be supplied by a broker or queue adapter, while others must be instrumented in the listener/retry service.

## 4. Choosing counter, timer, and gauge

**Counters** fit monotonically increasing events such as failures, successes, retries scheduled, and retries exhausted. When displaying rates, backends typically compute rates from counters over a time window; do not reset counters manually every minute.

**Timers** fit processing duration and retry delay. Timers typically provide count and total time, and can also configure histograms/percentiles per backend. Observe p50, p95, and p99 alongside sample counts to avoid drawing conclusions from percentiles when traffic is too low.

**Gauges** fit current state such as backlog, incomplete publications, active workers, or oldest publication age. A gauge must reflect the current value rather than growing forever over time.

Do not compute failure rate by averaging per-instance rates. Compute it from total failures and total attempts in the same window:

\[
\text{failure rate} = \frac{\text{failed attempts}}{\text{all attempts}} \times 100\%
\]

If you need the terminal event failure rate, measure separately the publications ending in exhausted or dead-letter states. Per-attempt failure rate may be high while most events still succeed on retry.

## 5. Designing low-cardinality metric labels

Labels help filter metrics by listener, event type, or error category. However, each label combination creates a distinct time series. Adding `event_id`, `order_id`, email, user ID, or exception message as a tag can grow time series with event volume and overload the metrics backend.

Usually appropriate labels:

- `listener`: fixed logical listener name, e.g., `inventory.order-confirmed`;
- `event_type`: one of a known, bounded set of event types;
- `outcome`: `success` or `failure`;
- `failure_kind`: finite error groups such as `transient`, `business`, `contract`, `unknown`;
- `retryable`: `true` or `false` if this label is genuinely useful.

Do not use the following values as tags:

- event ID, publication ID, aggregate ID;
- tenant ID, customer ID, email, or phone number;
- exception message, stack trace, or parameterized URLs;
- timestamps, retry timestamps, or free-form payload values.

Place specific identifiers in logs or traces instead of metrics. If an event type is derived dynamically from data, map it to a controlled set of names before recording the metric.

## 6. Instrumenting listeners with Micrometer

Micrometer can measure duration and execution counts at the listener boundary. The following example shows how to keep labels bounded and let exceptions continue propagating outward:

```java
@Component
public class InventoryEventListener {

    private static final String LISTENER = "inventory.order-confirmed";
    private static final String EVENT_TYPE = "OrderConfirmed";

    private final InventoryService inventory;
    private final MeterRegistry meters;

    public InventoryEventListener(
            InventoryService inventory,
            MeterRegistry meters) {
        this.inventory = inventory;
        this.meters = meters;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";

        try {
            inventory.reserveFor(event.orderId());
            Counter.builder("application.event.successes")
                    .tag("listener", LISTENER)
                    .tag("event_type", EVENT_TYPE)
                    .register(meters)
                    .increment();
        } catch (RuntimeException exception) {
            outcome = "failure";
            Counter.builder("application.event.failures")
                    .tag("listener", LISTENER)
                    .tag("event_type", EVENT_TYPE)
                    .tag("failure_kind", classify(exception))
                    .register(meters)
                    .increment();
            throw exception;
        } finally {
            sample.stop(Timer.builder("application.event.processing")
                    .tag("listener", LISTENER)
                    .tag("event_type", EVENT_TYPE)
                    .tag("outcome", outcome)
                    .register(meters));
        }
    }

    private String classify(RuntimeException exception) {
        if (exception instanceof DependencyUnavailableException) {
            return "transient";
        }
        if (exception instanceof InvalidEventException) {
            return "contract";
        }
        return "unknown";
    }
}
```

This is a manual instrumentation example; `classify` must map exceptions to a bounded label set. In real applications, extract the metric recorder out of listeners to avoid code duplication and standardize metric names. Only increment success after processing is considered complete under the chosen transaction boundary. If the database commit can fail after the method returns, place instrumentation at a boundary that can confirm commit or pair it with publication-status metrics.

Do not catch exceptions and return normally just to record metrics. With transactional listeners, swallowing exceptions can cause the framework to mark the publication complete even though the business work failed. Record the metric and rethrow the error so the publication management mechanism detects the failure.

## 7. Recording retries where retry decisions are made

Retry metrics should be recorded in the component that actually makes the retry decision or schedules the retry. Do not increment `retry.scheduled` in every catch block without knowing whether the error will actually be retried.

An illustrative retry flow:

```java
public void handleFailure(
        EventEnvelope event,
        Failure failure,
        int attemptNumber) {

    RetryDecision decision = retryPolicy.decide(
            failure,
            attemptNumber,
            clock.instant()
    );

    if (decision.retry()) {
        retryScheduler.schedule(event, decision.nextAttemptAt());
        metrics.retryScheduled(failure.kind());
        return;
    }

    metrics.retryExhausted(failure.kind());
    deadLetterStore.store(event, failure);
}
```

`RetryDecision`, `RetryScheduler`, `DeadLetterStore`, and `metrics` are application abstractions. If using the Event Publication Registry to recover incomplete publications, you do not necessarily have to build a separate scheduler for the same publications. Define one retry owner for each stage and instrument at that owner.

States that should be measured separately:

1. `failure`: current attempt failed.
2. `retry_scheduled`: decision to try again has been durably persisted.
3. `retry_executed`: next attempt actually started.
4. `retry_succeeded`: a retry attempt completed successfully.
5. `retry_exhausted`: no further automatic attempts allowed by policy.
6. `dead_lettered`: event moved to a separate holding area for handling.

If a listener durably saves a retry task and returns normally, the application has taken over delivery responsibility for the retry worker. Only do this when the task is persisted safely, idempotency is in place, and dedicated observability exists. Without an alternative mechanism guaranteeing recovery, let the exception propagate to the publication mechanism instead of marking the listener successful.

## 8. Retry policies and accompanying metrics

Retries fit errors likely to self-resolve such as timeouts, brief connection drops, or temporarily unavailable dependencies. Contract errors, invalid payloads, or business rule violations are rarely solved by retrying repeatedly.

A retry policy should define:

- retryable error groups and non-retryable error groups;
- maximum attempts or total deadline;
- base wait interval and maximum wait interval;
- exponential backoff and jitter;
- conditions for moving to dead-letter/quarantine;
- how to redrive after the root cause is resolved.

Example of capped exponential backoff:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Then add jitter within a configured range so many events do not retry at the exact same instant. This is a conceptual formula; implementations must prevent overflow, enforce bounds, and use a consistent clock.

Relevant metrics include retry counts by error group, retry delay, pending tasks, overdue tasks not yet started, exhausted retries, and post-retry recovery success rate. Do not use `attemptNumber` as a label unless attempts have a small cap; record it in logs or histograms if analysis is needed.

## 9. Classifying errors for accurate retries

Not every exception should be retried. Error classification must be consistent across listeners, retry policies, and dashboards.

| Error group | Examples | Retry | Suggested metric label |
| --- | --- | --- | --- |
| Transient | Timeouts, connection resets, temporary dependency outages | Bounded, with backoff | `transient` |
| Overload | Rate limits, full thread pools, broker throttling | May retry after waiting | `overload` |
| Contract | Schema mismatch payloads, missing required fields, unsupported event type | Usually do not auto-retry | `contract` |
| Business | Unmet preconditions, disallowed state | Per business rule; often requires intervention or a new event | `business` |
| Programming/config | Unexpected nulls, bad mapping, missing beans or configuration | Do not retry indefinitely; fix the bug | `programming` |
| Unknown | Root cause not yet classified | Conservative policy, alerting, and bounded retries | `unknown` |

Metrics by error category reveal trends. For example, rising `transient` alongside high dependency latency can indicate an external service outage; rising `contract` after a deployment can indicate producer/consumer incompatibility.

Do not use full exception class names or exception messages as labels if they can generate many distinct values. Detailed exceptions belong in controlled logs, while metrics keep only stable error categories.

## 10. Observing the Event Publication Registry

The Event Publication Registry tracks publications to transactional listeners. Incomplete publications can indicate that a listener failed, a process terminated mid-flight, or completion has not been recorded. This is a key indicator for internal event delivery in Spring Modulith.

You can use the public `EventPublicationRegistry` API to query incomplete publications per your Spring Modulith version. Example observation approach:

```java
@Component
public class PublicationHealthCollector {

    private final EventPublicationRegistry publications;
    private final MeterRegistry meters;

    public PublicationHealthCollector(
            EventPublicationRegistry publications,
            MeterRegistry meters) {
        this.publications = publications;
        this.meters = meters;
    }

    public void collect() {
        int incomplete = publications.findIncompletePublications().size();
        Gauge.builder(
                "application.event.publication.incomplete",
                () -> incomplete
        ).register(meters);
    }
}
```

This snippet merely illustrates fetching the count of incomplete publications; do not register a new Gauge on every `collect` call like this simplified example in production. Maintain a stable state object or use a properly lifecycle-managed binder/collector. Verify the API and return types against your application's Spring Modulith version.

The registry is not a retry counter. It tells you which publications remain incomplete, without automatically providing full attempt history, error causes, backoff delays, or business-policy retry counts. To obtain those figures, instrument listeners and your application's retry coordinator. Do not access internal tables directly or mutate registry state via SQL to power dashboards.

## 11. Measuring backlog and publication age

The count of incomplete publications is one signal, but it must be paired with the age of the oldest publication. A backlog of 500 newly emitted events clearing in a few seconds may be normal; a publication sitting for hours can indicate an incident even when the backlog is only one event.

Useful metrics:

- `publication.incomplete`: number of publications awaiting completion;
- `publication.oldest.age`: age of the oldest incomplete publication;
- `retry.backlog`: number of retry tasks waiting;
- `retry.overdue`: number of tasks past due that have not started;
- `listener.in_flight`: number of attempts currently processing;
- `listener.processing`: processing duration by listener and outcome.

If events are externalized through a broker, collect backlog, consumer lag, unacknowledged messages, and DLQ depth from broker/client metrics. Do not infer broker backlog solely from the internal Event Publication Registry: those are different stages.

When measuring age, use UTC timestamps and synchronized system clocks. If a metric collector fails to query the registry or broker, record a dedicated collector error; do not emit a fake zero, which misleads dashboards into thinking the system is healthy.

## 12. Alerting based on SLOs and trends

Good alerts focus on operational impact rather than firing on every exception. Consider building alerts such as:

| Alert | Reference condition | Meaning |
| --- | --- | --- |
| Rising failure rate | Failure ratio exceeds threshold across multiple consecutive windows with sufficient samples | Listener or dependency is experiencing systemic failures. |
| Aged publication | Oldest incomplete publication age exceeds allowed processing time | Some events may be stuck. |
| Retry exhausted | Exhausted counter increases or new events enter DLQ | Investigation or intervention needed. |
| Growing retry backlog | Backlog grows steadily, due tasks exceed processing capacity | Consumers cannot keep up with failure/creation rate. |
| High processing latency | p95/p99 breaches SLO over a sustained period | Slow listener, contention, or high dependency latency. |
| No successes | Traffic/attempts present but zero successes in observation window | Flow may have stalled. |
| Collector data loss | Metrics fail to scrape or registry/broker collector errors | Dashboards lack sufficient data to assess health. |

Specific thresholds should reflect SLOs, normal traffic, and event criticality. Use `for` durations or multiple consecutive windows to avoid paging on brief spikes. Critical events may warrant tighter publication age thresholds than reporting events.

Do not alert on ratios alone. At very low traffic, a single failure produces a 100% rate without necessarily indicating a systemic outage; combine ratios with absolute counts and event age.

## 13. Dashboards organized by event flow

An operations dashboard can be organized into four areas:

1. **Throughput:** attempts, successes, and failures over time and by listener.
2. **Latency:** p50/p95/p99 processing duration, time from event creation to completion.
3. **Recovery:** retries scheduled/executed, retry delay, retries exhausted, DLQ, and recovery successes.
4. **Backlog:** incomplete publications, oldest age, retry queue depth, overdue tasks, and broker lag.

Filters should use low-cardinality dimensions such as listener, event type, and failure kind. When an operator selects a failing listener, the dashboard should link to logs/traces to look up event IDs and correlation IDs. Do not attempt to display every event ID as a time series.

Separate dashboards should exist for flows with different SLOs. For example, payment status update events need faster alerting than daily report generation events. Avoid lumping all listeners into one average ratio that hides critical flows.

## 14. Logs and traces complementing metrics

Metrics show what is happening at scale; logs and traces pinpoint the root cause of a specific execution.

Structured logs should include:

- `event_id` and `publication_id` if available;
- event type and listener name;
- attempt number and retry policy version;
- standardized failure kind and exception type;
- correlation ID/trace ID;
- start time, end time, and retry scheduled time;
- outcome such as `SUCCESS`, `RETRY_SCHEDULED`, `EXHAUSTED`, or `DEAD_LETTERED`.

Do not turn event ID, aggregate ID, or exception message into metric tags. Do not log full payloads if they contain sensitive data. Traces can connect publishers to listeners and dependency calls; for retries occurring after a long wait, use trace links or correlation IDs to link executions rather than keeping a span open indefinitely.

## 15. Avoiding inaccurate metric counts

Several instrumentation mistakes commonly undermine dashboard reliability:

- Incrementing the failure counter in both the listener and the retry coordinator for the same failure, double-counting one error.
- Incrementing retry scheduled even when policy decides not to retry.
- Incrementing success as soon as the method returns, while the subsequent transaction commit may still roll back.
- Counting incomplete publications as retry attempts.
- Counting broker redeliveries as brand-new events.
- Emitting zero values from an inactive or broken metric collector.
- Creating dynamic tags from event IDs or exception messages, causing cardinality explosions.
- Failing to distinguish scheduled retries from retries that actually started.

Assign a single owner for each metric. For example, listeners own attempt duration and failure; the retry coordinator owns retry scheduled/exhausted; the registry collector owns incomplete publications; the broker exporter owns consumer lag and queue depth.

## 16. Testing metrics and retries

Tests should verify that metrics reflect the true state without changing listener semantics:

1. A successful listener increments success once and records duration.
2. A failing listener increments failure by error group and propagates the exception outward.
3. Non-retryable errors do not increment retry scheduled.
4. Retryable errors increment retry scheduled once when the task is persisted.
5. Only an actually started retry increments retry executed.
6. Exhausting the retry budget increments retry exhausted and creates an intervention-needed state.
7. Incomplete publications are measured separately from retry backlog.
8. Metric tags do not contain event ID, aggregate ID, or exception message.
9. Transaction commit/rollback is accurately reflected in success metrics.
10. Collector errors do not emit fake zeros and have dedicated health metrics.

With Micrometer, `SimpleMeterRegistry` can be used in unit tests to verify counters, timers, and tags. Integration tests must confirm metrics are exported via the active registry/backend and that dashboard queries use the exact names and labels. Dedicated QA execution is not needed during authoring of this guide; examples should be verified in a separate QA pass per project workflow.

## 17. Implementation checklist for error and retry metrics

- [ ] Distinguish attempt, success, failure, retry scheduled, retry executed, and retry exhausted.
- [ ] Include timers for processing duration and retry delay.
- [ ] Include gauges for incomplete publications, retry backlog, and oldest event age.
- [ ] Keep metric labels to finite, low-cardinality value sets.
- [ ] Keep event ID, aggregate ID, and exception messages strictly in controlled logs/traces.
- [ ] Classify failures consistently with the retry policy.
- [ ] Configure retries with backoff, jitter, attempt caps, or deadlines.
- [ ] Record retry metrics where retries are actually scheduled and executed.
- [ ] Use the Event Publication Registry to observe incomplete publications without confusing them with retry counters.
- [ ] Measure broker lag and DLQ separately if events are externalized.
- [ ] Base alerts on SLOs, ratios, absolute counts, and backlog age.
- [ ] Verify via tests that metrics do not swallow exceptions or alter transaction semantics.

Error and retry metrics turn event delivery into an observable and operable workflow. In Spring Modulith, the Event Publication Registry shows which publications remain incomplete; Micrometer and retry coordinator metrics show how listeners are failing, whether retries are scheduled, and whether backlogs are growing or shrinking. When each metric has clear ownership, low-cardinality labels, and SLO-based alerts, operations teams can spot issues early, separate transient errors from incidents needing intervention, and verify system recovery after retries.
