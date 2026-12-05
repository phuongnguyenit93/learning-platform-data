# Measuring Backlog or Processing Lag When Supported by Infrastructure

## 1. Objectives and Scope

In **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**, Spring Modulith helps describe application module boundaries and observe interactions among them via the module graph, Spring Boot Actuator, event metrics, and tracing. When modules communicate through **asynchronous events**, a business request may succeed in the publishing module while work in the receiving module is still waiting, running, or failing. Therefore, in the **Asynchronous Events** chapter, we need to measure **backlog** and **processing lag** to catch accumulating work before users are affected.

The critical qualifier in this lesson's title is **"when supported by infrastructure"**: not every Spring event dispatch mechanism provides a durable queue or built-in backlog metrics. You must determine whether events flow through an in-JVM executor, Spring Modulith's Event Publication Registry, or a message broker (Kafka, RabbitMQ, etc.) before picking metrics.

After this lesson, you will be able to:

- Distinguish published event counts, incomplete publication counts, tasks queued in an executor, and message broker consumer lag.
- Define wait time before a listener starts vs. listener execution duration.
- Leverage Spring Modulith's built-in metrics/tracing and add Micrometer instruments when backlog or latency metrics are not provided automatically.
- Build dashboards and alerts based on **count + oldest waiting work age + processing rate**, avoiding misinterpreting a single isolated number.

## 2. Event Path and Where Backlog Can Accumulate

Consider an ordering system where the `ordering` module publishes `OrderCompleted`, and the `billing` module listens to create an invoice after the order transaction commits.

```mermaid
flowchart LR
    A["ordering: commit order"] --> B["Publish OrderCompleted"]
    B --> C["Event Publication Registry<br/>(if configured)"]
    C --> D["Executor / listener"]
    D --> E["billing: create invoice"]
    D --> F["Mark publication completed"]
    B -. "Externalize (if used)" .-> G["Broker: Kafka / RabbitMQ"]
    G --> H["Other consumer"]
```

The diagram shows **configuration-dependent branches** and does not imply every event passes through a registry or broker. An application might use only `ApplicationEventPublisher`, enable the Event Publication Registry to track per-listener publications, or externalize events to a broker. Waiting points and measurement mechanisms differ across branches.

| Infrastructure | Measurable Quantities | Interpretation Limits |
|---|---|---|
| `ApplicationEventPublisher` with synchronous listener | Publication count, listener execution duration | No asynchronous queue backlog |
| `@Async` / `@ApplicationModuleListener` using thread pool | Queue depth, active threads, dispatch wait time (if executor/metrics support it) | In-memory queue is not durable; verify you measure the exact executor actually used |
| Spring Modulith Event Publication Registry | Incomplete publication count, oldest publication age, state/attempts if supported by version | **Incomplete ≠ queued**; can include in-flight and failed entries |
| Kafka | Consumer lag per partition/consumer group, processing time, message age when timestamps are present | Lag is usually offset-based, not directly seconds of delay |
| RabbitMQ | Ready messages, unacknowledged messages, consumer rate, message age if instrumented | Ready and unacked are distinct states |
| Dedicated task/job system | Queued, running, failed, oldest queued age | Depends on the task scheduler's API and semantics |

**Principle:** name metrics after what you actually observe. `incomplete_publications` should never be labeled `queue_depth` if it includes failures sitting around for days.

## 3. Distinguishing Backlog, Lag, and Processing Duration

Suppose an event has these timestamps:

- `t0`: business code creates/publishes the event.
- `t1`: publication is persisted in the registry or message is accepted by the broker.
- `t2`: listener/consumer begins processing.
- `t3`: business processing completes successfully and is recorded.

Measurements to keep distinct:

| Measurement | Approximate Formula | Question Answered |
|---|---|---|
| **Backlog count** | Unfinished work items at observation time | How much work is currently backed up? |
| **Oldest outstanding age** | `now - t1` of the oldest incomplete item | How long has the oldest pending work been waiting? |
| **Start lag / queue wait** | `t2 - t1` | How long did a task wait before starting? |
| **Processing duration** | `t3 - t2` | How long did the listener spend executing? |
| **End-to-end completion latency** | `t3 - t0` | How long from event creation to final completion? |
| **Failure/retry rate** | Failures or redeliveries over time | Is backlog driven by errors or high load? |

`t0` can be embedded in the domain event, `t1` is recorded by the registry/broker, and `t2`/`t3` must be instrumented in the listener or middleware. If you use an event creation timestamp taken before transaction commit to compute `t2 - t0`, the result **includes commit wait time**, not pure queue time. Across multiple hosts, clocks must be synchronized; durations derived from `Instant` across machines suffer from clock skew. Within a single process, prefer monotonic clocks (such as `Timer.Sample`) for duration measurement.

Rising backlog is not always caused by errors: whenever arrival rate `λ` exceeds processing rate `μ`, the queue tends to grow at roughly `λ - μ`. For example, if 120 tasks arrive per minute while only 90 are processed per minute, backlog grows by roughly 300 tasks in 10 minutes assuming constant load and capacity. Always evaluate throughput and failure rate alongside backlog.

## 4. What Does Spring Modulith Provide Out of the Box?

### 4.1. Event Metrics and Inter-Module Observability

With Spring Modulith observability enabled, typical counters include:

- `module.events.published`: total domain events published, with tags such as `module.event.type` and `module.identifier`.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: per-event-type/module counter (exact name depends on module identifier and event class).
- Spans when invoking application modules or listeners, carrying attributes such as `module.identifier`, `module.invocation-type`, and `module.method`.

These counters measure **publication**, not whether listeners completed. `/actuator/modulith` primarily describes module structure and dependency relationships, not a built-in backlog endpoint.

Example Gradle setup for Spring Modulith 2.x with a compatible BOM (select variants matching your project's Spring Boot stack):

```groovy
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    // Add only one registry starter matching your storage technology:
    implementation("org.springframework.modulith:spring-modulith-starter-jdbc")
}
```

`spring-modulith-starter-insight` bundles Modulith's Actuator/observability support; exporting metrics to Prometheus requires a matching registry. For a durable Event Publication Registry, select exactly one starter (`spring-modulith-starter-jdbc`, `-jpa`, `-mongodb`, or `-neo4j`) matching your persistence store and ensure schemas/transactions are configured. Dependencies and versions should be governed by compatible Spring Boot/Spring Modulith BOMs.

Example endpoint configuration in `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
```

Only expose observability endpoints appropriate for your internal network and security controls; enabling an exporter does not automatically provide **backlog** and **processing lag** metrics. Inspect actual metrics at `/actuator/metrics` or `/actuator/prometheus` after publishing events, and verify the exact names and tags emitted by your running version.

### 4.2. Event Publication Registry

When using the registry, Spring Modulith stores one publication **per registered transactional listener** within the event-publishing transaction. When a listener completes successfully, the publication is marked completed. If a listener fails or the process crashes, incomplete publications remain available for recovery.

Spring Modulith 2.0+ exposes a clearer lifecycle including `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, `RESUBMITTED`; 2.2 adds `ABANDONED`. Current APIs offer `EventPublicationRegistry.findIncompletePublications()` and `findIncompletePublicationsOlderThan(Duration)`. Because incomplete statuses have different meanings, consider tracking pending/processing/failed separately instead of lumping them all together as "queue."

The registry answers **"how many listener deliveries are not yet marked completed?"**, but it does not directly measure `@Async` queue depth or replace Kafka/RabbitMQ consumer lag. An event with three listeners produces **three publications**; three incomplete records therefore do not necessarily mean three distinct domain events.

## 5. Example: Measuring Incomplete Publication Count and Oldest Age

Below is a way to **add custom metrics** when you have configured the Event Publication Registry. Reading all incomplete publications fits learning environments or small backlogs. In production with large backlogs, build aggregate/indexed repository queries sampled on a schedule; avoid scanning or deserializing every event on every Prometheus scrape.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.modulith.events.core.EventPublicationRegistry;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class EventPublicationBacklogMetrics {

    private final EventPublicationRegistry publications;

    // Gauge reads the latest sampled value without querying the DB on every scrape.
    private final AtomicInteger incomplete = new AtomicInteger();
    private final AtomicLong oldestSeconds = new AtomicLong();
    private final AtomicLong lastSuccessfulSampleEpoch = new AtomicLong();

    public EventPublicationBacklogMetrics(
            EventPublicationRegistry publications,
            MeterRegistry meters) {

        this.publications = publications;

        Gauge.builder("app.modulith.publications.incomplete",
                        incomplete, AtomicInteger::get)
                .description("Event publications not marked completed")
                .register(meters);

        Gauge.builder("app.modulith.publications.oldest.age",
                        oldestSeconds, AtomicLong::get)
                .baseUnit("seconds")
                .description("Age of oldest incomplete event publication")
                .register(meters);

        Gauge.builder("app.modulith.publications.last.sample",
                        lastSuccessfulSampleEpoch, AtomicLong::get)
                .baseUnit("seconds")
                .description("Epoch second of last successful metric sampling")
                .register(meters);
    }

    // Requires @EnableScheduling enabled in the application configuration.
    @Scheduled(fixedDelay = 30_000)
    public void sample() {
        var items = publications.findIncompletePublications();
        Instant now = Instant.now();

        long maxAge = items.stream()
                .mapToLong(item -> Math.max(0L, Duration.between(
                        item.getPublicationDate(), now).getSeconds()))
                .max()
                .orElse(0L);

        incomplete.set(items.size());
        oldestSeconds.set(maxAge);
        lastSuccessfulSampleEpoch.set(now.getEpochSecond());
    }
}
```

For the schedule to run, enable scheduling in your application configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
class SchedulingConfiguration {}
```

**Meaning:** these three Gauges are **application-defined custom metrics**, not built-in Spring Modulith metric names. Label them on dashboards as "estimated from latest sample." If queries fail, stale values may persist; `last.sample` detects frozen sampling. Monitor sampling job errors, datastore permissions, and polling frequency relative to load.

To inspect aged publications, you can use `findIncompletePublicationsOlderThan(Duration.ofMinutes(5))`. This filters by **publication timestamp** and does not distinguish slow in-flight processing from failed publications. With Spring Modulith 2.0+, status and attempt APIs allow finer classification if needed.

### Notes on Metric Consistency

- Samples taken at two moments are not an atomic multi-instance snapshot; records can change state mid-query.
- If every instance registers the same Gauge reading a **shared registry**, never `sum` those Gauges across instances—that double-counts. Expose via a single dedicated exporter or compute per defined partition/ownership.
- Incomplete publication counts may include `PROCESSING`, `FAILED`, or `ABANDONED` depending on version and storage; document filter definitions on dashboards.
- Whether completed publication data stays or is removed depends on `spring.modulith.events.completion-mode` (`update`, `delete`, `archive`). To measure historical completion latency, ensure your data source retains records rather than assuming they always exist.

## 6. Measuring Pre-Listener Start Lag and Execution Duration

With `@ApplicationModuleListener`, the async listener runs after commit in its own transaction. You can embed a timestamp in the domain event and use Micrometer `Timer`s in the receiving module. The example below measures:

1. `start.lag`: from event creation (`occurredAt`) to listener start, **including** pre-commit time.
2. `handle.duration`: execution time inside the listener's body. It **does not necessarily include the commit step** or registry completion marking after the method returns.

Suppose the event is shared in the `ordering` module's public API:

```java
import java.time.Instant;
import java.util.UUID;

// Instantiate event with Instant.now() when emitted in business logic.
public record OrderCompleted(UUID orderId, Instant occurredAt) {}
```

Listener in module `billing`:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOnOrderCompleted {

    private final BillingService billingService;
    private final MeterRegistry meters;

    public BillingOnOrderCompleted(BillingService billingService,
                                   MeterRegistry meters) {
        this.billingService = billingService;
        this.meters = meters;
    }

    @ApplicationModuleListener
    public void on(OrderCompleted event) {
        long lagMillis = Math.max(0L,
                Duration.between(event.occurredAt(), Instant.now()).toMillis());

        Timer.builder("app.modulith.event.listener.start.lag")
                .description("Time from event creation to listener start")
                .tag("listener", "billing")
                .tag("event", "OrderCompleted")
                .publishPercentileHistogram()
                .register(meters)
                .record(lagMillis, TimeUnit.MILLISECONDS);

        Timer.Sample execution = Timer.start(meters);
        boolean success = false;
        try {
            billingService.createInvoice(event.orderId());
            success = true;
        } finally {
            execution.stop(Timer.builder("app.modulith.event.listener.handle")
                    .tag("listener", "billing")
                    .tag("event", "OrderCompleted")
                    .tag("outcome", success ? "success" : "failure")
                    .publishPercentileHistogram()
                    .register(meters));
        }
    }
}
```

To keep the example focused on observability, `BillingService` represents an existing business service. Exceptions must be allowed to propagate when processing fails; catching and swallowing errors can mislead the registry into marking the publication completed. The `finally` block still records failure duration, letting you compare success and failure latencies.

**Limitations:** `start.lag` relies on an embedded event timestamp, so it depends on clocks and `Instant` serialization through the registry. To analyze pure executor queue wait accurately, instrument enqueue/dequeue timestamps on the **executor itself**; do not infer queue wait solely from `occurredAt`. If you require latency through **listener transaction commit**, instrument the transaction completion boundary or read publication completion timestamps from durable storage.

Never attach `orderId`, customer ID, trace ID, or per-event UUIDs as `Timer`/`Gauge` tags; they create nearly unbounded cardinality. Put those in controlled logs/traces and limit metric tags to bounded dimensions like `module`, `event type`, `listener`, and `outcome`.

## 7. When the Application Has an Executor or Broker

### 7.1. In-JVM Executor

With a `ThreadPoolTaskExecutor` configured for listeners, properties such as active thread count, queue size, and pool size help locate bottlenecks. However:

- Verify `@ApplicationModuleListener` actually executes on that executor rather than another executor chosen by `@Async`.
- Queue size is **the count of tasks waiting in memory**, excluding actively running tasks; queue-less executors have no equivalent backlog metric.
- If the process shuts down, tasks sitting in an in-memory queue can be lost; the Event Publication Registry (if enabled) is the separate mechanism for tracking incomplete publications and supporting recovery.
- Tuning pool size/queue capacity must be paired with backpressure, concurrency limits, and overload testing; unbounded queues drive up latency and memory pressure.

### 7.2. Kafka, RabbitMQ, or Other Messaging Systems

With Kafka, compare `consumer lag` per consumer group/partition against throughput and processing time; a large offset lag alone does not reveal event age. With RabbitMQ, inspect `messages_ready` and `messages_unacknowledged` together: a queue with few ready messages yet many unacked messages may be stalled inside consumers.

For externalization with Spring Modulith, backlog can exist at **two stages**: publications not yet externalized in the registry, and messages sitting on the broker not yet processed by a downstream consumer service. Summing counts from both stages can double-count the same business work. Display each stage separately on dashboards with unambiguous names and clear module ownership.

```mermaid
flowchart LR
    A["Domain event"] --> B["Modulith publication registry"]
    B -->|"Externalize succeeded"| C["Message broker"]
    C --> D["Consumer"]
    B -.-> E["incomplete publications / oldest age"]
    C -.-> F["consumer lag / ready / unacked"]
    D -.-> G["handler duration / failure rate"]
```

## 8. Meaningful Dashboards and Alerts

A practical dashboard for `ordering → billing` should include these panels:

| Group | Metrics | Interpretation Guide |
|---|---|---|
| Throughput | `module.events.published` over time | Is inbound event volume spiking? |
| Backlog | Incomplete publication count and oldest age | Is unfinished work volume or age growing? |
| Latency | p50/p95/p99 start lag and handler duration | Is delay caused by waiting or slow processing? |
| Errors / recovery | Failed publications, retry attempts, resubmission rate if available | Is backlog caused by repeated failures? |
| Resources | Executor active threads, queue depth, broker consumer lag | Where is the actual bottleneck? |
| Tracing | Module invocation spans, event/listener correlation | Can an event be traced to its handling listener? |

Illustrative PromQL expressions (verify exported names in practice):

```promql
# Event publish rate over 5 minutes, built-in publication metric.
sum(rate(module_events_published_total[5m]))

# Incomplete publication count, custom metric defined in the example.
max(app_modulith_publications_incomplete)

# Age of the oldest incomplete publication.
max(app_modulith_publications_oldest_age_seconds)

# P95 from the example start-lag Timer histogram, per listener.
histogram_quantile(
  0.95,
  sum by (le, listener) (
    rate(app_modulith_event_listener_start_lag_seconds_bucket[5m])
  )
)
```

Here `max(...)` only makes sense when all instances read **the same shared registry** and export duplicate metric snapshots. If you shard or partition workloads, aggregate according to ownership. Micrometer `Timer` Prometheus names receive the `_seconds_bucket` suffix when histograms are enabled, while names and labels can vary by naming conventions or exporters; always validate against live data.

Illustrative alert thresholds to calibrate against SLAs:

- **Early warning:** oldest age exceeds 2 minutes continuously for 5 minutes **and** incomplete publication count trends upward.
- **Urgent alert:** oldest age exceeds the invoicing SLA (e.g., 10 minutes) or many publications sit in `failed`, even at low inbound traffic.
- **Stale-metric alert:** `last.sample` timestamp stops advancing across multiple intervals, preventing stale dashboard numbers from hiding a growing backlog.
- **Saturation alert:** executor queue grows and active threads hit max while p95 handler duration rises.

Never apply identical fixed thresholds across all workflows: marketing emails might allow minutes, while payment confirmation requires seconds. Account for peak hours, hourly batch jobs, deliberate retry/backoff intervals, and maintenance windows.

## 9. Tracing, Context Propagation, and Data Protection

Spring Modulith observability emits spans for interactions between application modules, including listener invocations. Spans help identify which module is slow, yet **do not guarantee** queue-delay visibility or cross-thread trace continuity unless context is propagated.

In Spring Boot, context propagation depends on executor configuration and framework version. For `@Async` using a custom executor, use `ContextPropagatingTaskDecorator`; for Spring Boot's auto-configured executor, check `spring.task.execution.propagate-context` in your version. Without propagating trace context across the async boundary, listener spans may appear in separate traces, obscuring the end-to-end journey from publisher to consumer.

Never attach sensitive event payloads, tokens, payment details, or PII to metric tags or tracing attributes. Log event IDs in protected logs for reconciliation while keeping metric metadata low-cardinality.

## 10. Diagnostic Scenarios

**Scenario A — Incomplete publication count rises while the executor is mostly idle.** Inspect failed or stuck publications, transactions, registry/DB health, and resubmission policies. Never jump to resizing thread pools before confirming items are actually sitting in the executor queue.

**Scenario B — Executor queue rises alongside incomplete publications.** Listeners may receive events faster than they can process them; check active threads, downstream DB/API latency, lock contention, p95 handler duration, and concurrency limits.

**Scenario C — Event counter climbs steadily with no backlog metric.** The counter only proves events were published. Enable a proper backlog source (registry, executor, or broker); never infer backlog from `module.events.published` alone.

**Scenario D — Consumer lag is 0, yet the user sees no invoice.** The message may have been consumed while work is still running, failed inside the listener, or stalled at another externalization leg. Cross-check handler success, business state, and correlated logs.

**Scenario E — Oldest age keeps growing due to a single old failure.** One long-lived failed publication keeps oldest age elevated even when new traffic flows smoothly. Separate states, measure pending/failed/abandoned independently, and fix the underlying error instead of merely resetting metrics.

## 11. Verification Exercise

1. Build two modules `ordering` and `billing`; publish `OrderCompleted` and handle it with `@ApplicationModuleListener` backed by a durable Event Publication Registry.
2. Add the example Micrometer metrics: incomplete count, oldest age, start lag, and handler duration.
3. Run 20 normal events and confirm counters and `Timer`s appear; once finished, verify incomplete count drops back toward 0 (when completion is marked and sampled properly).
4. Deliberately add latency to `BillingService`; observe handler duration increase and executor backlog form under sufficient concurrency.
5. Inject intentional failures on a few events, observe incomplete/failed publications rise; then restore the listener and test resubmission supported by your version.
6. Compare metric update timestamps before and after an application restart, verifying registry durability and the effect of `republish-outstanding-events-on-restart` (never enable auto-republish blindly in multi-instance setups).
7. If using Kafka/RabbitMQ, add consumer lag or ready/unacked metrics and explicitly document which stage each metric measures.

**Expected outcome:** you can explain why incomplete publication count differs from queue depth, pinpoint which stage introduces delay, distinguish failures from overload, and measure at least one real backlog/latency metric from running infrastructure.

## 12. Production Readiness Checklist

- [ ] Clearly identified whether events run synchronously, via `@Async`, registry, or broker, and which stage each metric covers.
- [ ] Separated incomplete publications, pending tasks, in-progress tasks, and failed publications.
- [ ] Documented exact start/end timestamps for start lag, processing duration, and end-to-end latency.
- [ ] Verified actual metric names and tags in Actuator/Prometheus with bounded cardinality.
- [ ] Confirmed metric collection avoids expensive full-table DB scans or double-counting across instances sharing a registry.
- [ ] Built dashboards covering counts, oldest age, throughput, p95/p99 latency, and failure rates.
- [ ] Configured alerts for stale metrics, aging backlogs, sustained failures, and saturation.
- [ ] Established safe failed-publication/retry procedures, especially idempotency for external side effects.
- [ ] Tested cross-thread context propagation/tracing and secured observability endpoints.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Production-ready Features, Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Modulith — `EventPublicationRegistry` JavaDoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/EventPublicationRegistry.html)
- [Spring Modulith — `ApplicationModuleListener` JavaDoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
- [Spring Boot — Observability and Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Modulith — Configuration Appendix](https://docs.spring.io/spring-modulith/reference/appendix.html)
