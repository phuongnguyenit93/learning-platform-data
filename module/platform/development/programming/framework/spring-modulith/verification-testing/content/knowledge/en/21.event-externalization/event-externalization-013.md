# Monitoring incomplete publications

In a Spring Modulith application, the `orders` module confirms an order, publishes `OrderAcceptedV1`, and externalizes the event to Kafka. The database committed, yet Kafka loses connectivity for several minutes. If the system has an **Event Publication Registry** with a properly configured persistence adapter, the publication intent toward the target can remain recorded even though sending has not completed. The operational question is no longer "was `publishEvent(...)` called?" but rather: **how many incomplete publications exist right now, how long have they been stuck, which targets do they belong to, and when must we intervene?**

This is the **"Monitoring incomplete publications"** topic in the *Externalization* chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module trains verifying application boundaries with `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates. This lesson dives straight into **observing incomplete publications**: defining evidence, designing metrics/alerts, Java and JUnit code, broker outage/recovery testing, investigation runbooks, and verification checklists—without substituting those steps with a trivial happy-path producer example.

## 1. Track the right entity: publications per target, not event counts

Suppose `OrderAcceptedV1(eventId=E1)` is sent to Kafka for fulfillment and another adapter for reporting. This is **one business event**, yet it may be **multiple publications to distinct targets**:

```mermaid
flowchart TD
    E["OrderAcceptedV1<br/>eventId E1"] --> K["Publication P1<br/>Kafka: orders.accepted.v1"]
    E --> R["Publication P2<br/>Reporting target"]
    K --> KC["Completed per Kafka adapter"]
    R --> RI["Incomplete<br/>not yet finished"]
```

Counting only unique event IDs can miss P2. Systems with multiple receivers must measure **publications per target** instead of collapsing them into "event sent" or "event unsent."

### Four distinct states to express accurately

| What is observed | What can be concluded | What CANNOT be concluded |
| --- | --- | --- |
| Producer called `ApplicationEventPublisher.publishEvent(...)` | Event was published in Spring context under current semantics | Publication was durably persisted |
| Publication appears in the registry's **incomplete** set | Completion has not been recorded for that target yet | Broker definitely did not receive the message |
| Adapter marked publication **completed** | Target publication finished per adapter conditions | Out-of-JVM consumer committed business effects |
| Consumer finished business processing | Consumer has applied business effects per its contract | Producer will never resend the message |

**Incomplete does not mean failed.** A newly created publication may simply be awaiting normal dispatch or acknowledgement. The alertable condition is **backlog age exceeding acceptable thresholds**, continuously growing backlogs, or abnormal incomplete counts per target.

**Incomplete also does not prove the broker never received the message.** For instance, the broker may have acked while the process crashed before the registry recorded completion; resubmission can resend the same event. Do not treat the incomplete list as a list of "definitely lost messages."

### Do not count "how many times listeners ran" instead of publication backlogs

One event can have multiple listeners, retries, and resubmissions. Counting invocations from logs does not tell you **how many unfinished sending jobs remain durably stored**. The source of truth for backlogs is **publication persistence/registry**, provided the project actually configured it.

## 2. Minimal metric set and operationally meaningful thresholds

Design dashboards around **five signal groups**:

| Proposed metric | Unit | Practical meaning |
| --- | --- | --- |
| `app.publications.incomplete` | Publications | Total publications not yet completed |
| `app.publications.oldest.age.seconds` | Seconds | Age of the oldest incomplete publication |
| `app.publications.incomplete.by_target` | Publications | Backlog distribution by stable target |
| `app.publications.dispatch.failures` | Count / interval | Observed adapter/broker failures |
| `app.publications.monitor.sample.success` | 0/1 | Whether the latest sample successfully read the registry |

**These are metric names proposed by this lesson**, not default Micrometer metrics emitted by every Spring Modulith release. When implementing, separate metrics already exposed by the framework/adapter from application-added metrics.

### Incomplete count

Example:

```text
Total incomplete: 83
  Kafka orders.accepted.v1: 80
  AMQP customer-updates:   3
```

The total of 83 helps gauge overall debt, yet without grouping by target, operators cannot tell which target is failing. **Never attach `eventId` or `publicationId` as metric labels**; distinct IDs explode cardinality and bloat storage/query costs.

### Age of the oldest publication

Example:

```text
Now:                    2026-11-26T10:20:00Z
Oldest incomplete:      2026-11-26T09:58:00Z
Oldest incomplete age:  22 minutes
Policy threshold:       5 minutes (illustrative)
```

Backlog age catches **a single stuck event** even when the total count is 1. On critical operational events, this is often a far stronger signal than raw counts alone.

**The "5 minutes" threshold is solely an example policy**, not a Spring Modulith default. Derive thresholds from delivery latency requirements, SLOs, broker capacity, and event criticality.

### Do not confuse send rate with consumer lag

Publication completion per the producer adapter **does not equal** consumer completion. If publication dashboards look clean while fulfillment lags, inspect **consumer lag, deserialization errors, DLT, or consumer transactions**. Do not unconditionally ramp up producer resubmission to cure downstream issues.

## 3. Reading registry data without inventing APIs or schemas

The Event Publication Registry offers different persistence/integration mechanisms depending on **Spring Modulith version** and installed starters. Some use JDBC, others JPA or other adapters. Monitoring is meaningful only once you verify:

1. The registry actually **tracks publications for the externalization targets** in use.
2. A **persistent store** exists if backlogs must survive restarts.
3. Which official API or storage query defines **incomplete** and **completed** for that adapter/version.
4. Which column/timestamp reflects **when the publication was registered**.
5. Whether publication identities tie to **specific targets**.
6. Where resubmission triggers; **monitoring backlogs does not trigger retries by itself**.

**Never write SQL against guessed table or column names** such as `event_publication.status = 'INCOMPLETE'` and claim it is Spring Modulith's schema. Table names, fields, completion representation, and target filters are implementation details. When operational SQL is needed, cross-check migrations and official APIs for your **actual version**.

### Designing a read-only port dedicated to observability

To avoid locking metrics logic into one specific adapter, create a **read port** owned by infrastructure/operations:

```java
// com/example/shop/observability/PublicationBacklogSource.java
package com.example.shop.observability;

public interface PublicationBacklogSource {
    PublicationBacklog snapshot();
}
```

`PublicationBacklogSource` is an **interface defined by this lesson**, **not a built-in Spring Modulith API**. An adapter implements this port using official registry queries or a verified read-only query against the persistence implementation.

**A snapshot has three components:**

```java
// com/example/shop/observability/PublicationBacklog.java
package com.example.shop.observability;

import java.time.Instant;
import java.util.Map;
import java.util.Objects;

public record PublicationBacklog(
        long incompleteCount,
        Instant oldestRegisteredAt,
        Map<String, Long> countByTarget
) {
    public PublicationBacklog {
        if (incompleteCount < 0) {
            throw new IllegalArgumentException(
                    "incompleteCount cannot be negative");
        }
        if (incompleteCount == 0 && oldestRegisteredAt != null) {
            throw new IllegalArgumentException(
                    "empty backlog cannot have an oldest publication");
        }
        if (incompleteCount > 0 && oldestRegisteredAt == null) {
            throw new IllegalArgumentException(
                    "nonempty backlog requires oldest timestamp");
        }
        countByTarget = Map.copyOf(
                Objects.requireNonNull(countByTarget, "countByTarget"));
        if (countByTarget.values().stream()
                .anyMatch(value -> value == null || value < 0)) {
            throw new IllegalArgumentException(
                    "target counts cannot be negative");
        }
    }
}
```

**Meaning of fields:**

- `incompleteCount` is the total incomplete publications **across all relevant data**, not the size of one sampled page.
- `oldestRegisteredAt` is the registration timestamp of the oldest incomplete publication, or `null` when backlog is 0. Never use the latest retry timestamp instead of age since initial delivery debt began.
- `countByTarget` groups by **stable, cardinality-controlled target names**, never by `eventId`/`customerId`.

### Pagination and snapshot consistency

If an API returns only the first 100 records, **never use `list.size()` as the total gauge** and never assume the first record is the oldest. Query **full counts, minimum registered timestamp, and group-by-target**, or iterate a properly paginated, resource-bounded dataset.

If counts and oldest timestamps come from separate queries while publications transition state, the two numbers may drift slightly at the exact instant. Compute snapshots inside a read-only transaction with suitable isolation, or accept minor transient skew and trigger alerts over **multiple sampling windows** rather than starting recovery on one inconsistent sample.

### Limiting observation privileges

The read port should return only **counts, timestamps, target names, and IDs needed for authorized investigation**. Never dump full serialized event payloads onto dashboards; the registry may store sensitive data or proprietary business info.

## 4. Java: evaluating backlogs by age and count

Once `PublicationBacklogSource` exists, alerting logic can be **pure Java**, independent of Spring Modulith internal APIs.

```java
// com/example/shop/observability/PublicationAssessment.java
package com.example.shop.observability;

import java.time.Duration;

public record PublicationAssessment(
        long incompleteCount,
        Duration oldestAge,
        boolean countThresholdExceeded,
        boolean ageThresholdExceeded
) {
    public boolean shouldAlert() {
        return countThresholdExceeded || ageThresholdExceeded;
    }
}
```

```java
// com/example/shop/observability/PublicationMonitor.java
package com.example.shop.observability;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class PublicationMonitor {

    private final PublicationBacklogSource source;
    private final Clock clock;
    private final Duration maxOldestAge;
    private final long maxIncompleteCount;

    public PublicationMonitor(
            PublicationBacklogSource source,
            Clock clock,
            Duration maxOldestAge,
            long maxIncompleteCount) {
        this.source = Objects.requireNonNull(source);
        this.clock = Objects.requireNonNull(clock);
        this.maxOldestAge = Objects.requireNonNull(maxOldestAge);
        if (maxOldestAge.isNegative() || maxOldestAge.isZero()) {
            throw new IllegalArgumentException(
                    "maxOldestAge must be positive");
        }
        if (maxIncompleteCount < 0) {
            throw new IllegalArgumentException(
                    "maxIncompleteCount cannot be negative");
        }
        this.maxIncompleteCount = maxIncompleteCount;
    }

    public PublicationAssessment inspect() {
        PublicationBacklog backlog = source.snapshot();
        Instant now = clock.instant();

        Duration age = backlog.oldestRegisteredAt() == null
                ? Duration.ZERO
                : Duration.between(backlog.oldestRegisteredAt(), now);

        // A future timestamp caused by clock skew
        // must not be represented as a negative age.
        if (age.isNegative()) {
            age = Duration.ZERO;
        }

        return new PublicationAssessment(
                backlog.incompleteCount(),
                age,
                backlog.incompleteCount() > maxIncompleteCount,
                age.compareTo(maxOldestAge) > 0
        );
    }
}
```

This code uses **strictly greater than**: equaling the exact threshold does not alert yet; this is the example's policy decision. If SLOs require alerting as soon as the threshold is reached, switch to **greater than or equal** and update tests accordingly.

`PublicationMonitor` does not resubmit events, modify the registry, or open broker connections. **It solely turns a snapshot into an operational assessment**, keeping unit tests exact without pulling infrastructure into them.

### Why not log every event inside `inspect()`?

Metric sampling may run every 15–60 seconds. Logging every incomplete publication with payloads on every scan creates **log storms**, inflates costs, and risks exposing PII. Dashboards normally need aggregates only; per-ID details should be accessed through **authorized operational tooling**, row-limited and audited.

## 5. JUnit: proving alerting logic does not equate backlogs with failures

Use `Clock.fixed` so tests stay independent of wall-clock time, and stub the port with lambdas:

```java
// src/test/java/com/example/shop/observability/PublicationMonitorTest.java
package com.example.shop.observability;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

class PublicationMonitorTest {

    private static final Instant NOW =
            Instant.parse("2026-11-26T10:20:00Z");

    private static final Clock CLOCK =
            Clock.fixed(NOW, ZoneOffset.UTC);

    @Test
    void emptyBacklogHasNoAlert() {
        PublicationBacklogSource source = () ->
                new PublicationBacklog(0, null, Map.of());

        var monitor = new PublicationMonitor(
                source, CLOCK, Duration.ofMinutes(5), 100);

        PublicationAssessment result = monitor.inspect();

        assertEquals(0, result.incompleteCount());
        assertEquals(Duration.ZERO, result.oldestAge());
        assertFalse(result.shouldAlert());
    }

    @Test
    void oneOldPublicationTriggersAgeAlert() {
        PublicationBacklogSource source = () ->
                new PublicationBacklog(
                        1,
                        NOW.minus(Duration.ofMinutes(22)),
                        Map.of("kafka:orders.accepted.v1", 1L));

        var monitor = new PublicationMonitor(
                source, CLOCK, Duration.ofMinutes(5), 100);

        PublicationAssessment result = monitor.inspect();

        assertEquals(Duration.ofMinutes(22), result.oldestAge());
        assertTrue(result.ageThresholdExceeded());
        assertFalse(result.countThresholdExceeded());
        assertTrue(result.shouldAlert());
    }

    @Test
    void largeYoungBacklogTriggersCountAlert() {
        PublicationBacklogSource source = () ->
                new PublicationBacklog(
                        120,
                        NOW.minus(Duration.ofSeconds(30)),
                        Map.of("kafka:orders.accepted.v1", 120L));

        var monitor = new PublicationMonitor(
                source, CLOCK, Duration.ofMinutes(5), 100);

        PublicationAssessment result = monitor.inspect();

        assertEquals(120, result.incompleteCount());
        assertFalse(result.ageThresholdExceeded());
        assertTrue(result.countThresholdExceeded());
    }

    @Test
    void exactlyAtThresholdFollowsChosenPolicy() {
        PublicationBacklogSource source = () ->
                new PublicationBacklog(
                        100,
                        NOW.minus(Duration.ofMinutes(5)),
                        Map.of("kafka:orders.accepted.v1", 100L));

        var monitor = new PublicationMonitor(
                source, CLOCK, Duration.ofMinutes(5), 100);

        assertFalse(monitor.inspect().shouldAlert());
    }

    @Test
    void oneTargetFailureDoesNotDisappearInTotal() {
        PublicationBacklogSource source = () ->
                new PublicationBacklog(
                        3,
                        NOW.minus(Duration.ofMinutes(12)),
                        Map.of(
                                "kafka:orders.accepted.v1", 2L,
                                "amqp:customer-updates", 1L));

        var monitor = new PublicationMonitor(
                source, CLOCK, Duration.ofMinutes(5), 100);

        var result = monitor.inspect();
        assertEquals(3, result.incompleteCount());
        assertTrue(result.shouldAlert());
    }
}
```

These tests verify **math and alerting policies**. They **do not confirm the persistence adapter queried the database accurately** or that a real publication transitions from incomplete to completed after Kafka acknowledgement; that requires the integration tests in section 9.

**Timestamp note:** the example clamps negative ages to `Duration.ZERO` to avoid emitting negative metrics, yet in production add **clock skew** metrics/alerts because future timestamps can mask old publications when node clocks drift badly. Never use silent time adjustments as a way to patch registry data.

## 6. Exporting metrics with Micrometer: never query the DB on every scrape

If the application uses Micrometer, create a periodic sampler invoking `PublicationMonitor.inspect()` and updating gauges. **Never let every Prometheus scrape scan millions of publications**, since read pressure can spike right when the broker is failing.

Intentional example separating **reading snapshots** from **exposing metrics**:

```java
// com/example/shop/observability/PublicationMetricSampler.java
package com.example.shop.observability;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public final class PublicationMetricSampler {

    private final PublicationMonitor monitor;

    private final AtomicLong incomplete = new AtomicLong();
    private final AtomicLong oldestAgeSeconds = new AtomicLong();
    private final AtomicLong sampleOk = new AtomicLong();
    private final AtomicLong lastSampleEpochSeconds = new AtomicLong();

    public PublicationMetricSampler(
            PublicationMonitor monitor,
            MeterRegistry meters) {
        this.monitor = monitor;

        Gauge.builder(
                "app.publications.incomplete",
                incomplete, AtomicLong::doubleValue
        ).register(meters);

        Gauge.builder(
                "app.publications.oldest.age.seconds",
                oldestAgeSeconds, AtomicLong::doubleValue
        ).register(meters);

        Gauge.builder(
                "app.publications.monitor.sample.success",
                sampleOk, AtomicLong::doubleValue
        ).register(meters);

        Gauge.builder(
                "app.publications.monitor.last.success.epoch.seconds",
                lastSampleEpochSeconds, AtomicLong::doubleValue
        ).register(meters);
    }

    // 30 seconds is solely an illustrative sampling cadence.
    @Scheduled(fixedDelay = 30_000)
    public void refresh() {
        try {
            PublicationAssessment status = monitor.inspect();
            incomplete.set(status.incompleteCount());
            oldestAgeSeconds.set(status.oldestAge().toSeconds());
            lastSampleEpochSeconds.set(
                    java.time.Instant.now().getEpochSecond());
            sampleOk.set(1);
        } catch (RuntimeException ex) {
            // Never reset backlog to ZERO when DB/registry fails.
            // Metric sampleOk=0 clearly signals the snapshot is untrustworthy.
            sampleOk.set(0);
        }
    }
}
```

**Configuration to add in a real project:**

- A `PublicationMonitor` bean created with `PublicationBacklogSource`, `Clock`, and approved thresholds. The class in section 4 is not automatically a Spring bean.
- `@EnableScheduling` or an appropriate scheduler so `@Scheduled` actually runs.
- `MeterRegistry` and Micrometer/Actuator exporters matching your observability stack.
- Dedicated logging/counters for sampling errors, rate-limited to prevent log storms during DB outages.

If the scheduler stops or the data source becomes unreachable, backlog gauges may remain frozen at old values. **Therefore alert on both `sample.success==0` and staleness of `last.success.epoch.seconds`**, not only on incomplete counts reaching 0. Note that the age metric updates at sampling time; when the sampler stalls, age freezes too, so monitor freshness.

### Do not hide read failures under "backlog = 0"

This is an anti-pattern:

```java
try {
    return source.snapshot();
} catch (Exception ignored) {
    return new PublicationBacklog(0, null, Map.of());
}
```

It turns a **registry query failure** into a fake green dashboard. Instead, **retain the prior snapshot**, mark the data source unhealthy, and fire an instrumentation alert. When monitoring fails, you cannot assert "no incomplete publications exist."

### Cardinality and query cost

Metrics by `target` should use an **allowlisted set of stable targets**; never put `eventId`, `orderId`, `publicationId`, emails, or exception strings into labels. Never expose database hostnames or credentials on public metric endpoints. A bounded diagnostic list (e.g., 20 IDs) should serve operators **through separately authorized tooling**, not as time-series labels.

## 7. Alert policy: choosing signals, thresholds, and noise suppression

A useful alert is not simply "count > 0." Even a healthy system can have newly registered publications waiting for the adapter to dispatch, so **a brief non-zero count** is usually not alert-worthy.

Example alert-level design:

| Situation | Assessment | Illustrative response |
| --- | --- | --- |
| 1 incomplete publication, age 20 seconds | Likely normal | Monitor |
| 1 incomplete publication, age 18 minutes; 5-minute SLO | Signs of being **stuck** | Alert on-call operator |
| 1,500 incomplete publications, oldest 2 minutes; count threshold 500 | Abnormal backlog spike | Alert, inspect throughput |
| Count/age still 0 yet `sample.success=0` | **No valid measurement data** | Alert monitoring pipeline |
| Kafka target backlog rising, AMQP target flat | Localized error/capacity shortfall by target | Investigate Kafka adapter/broker |
| Backlog shrinking after broker recovers | Recovery progressing | Watch until debt clears |

These numbers are **example policies only**. A payment application may demand very low latency; batch analytics may tolerate hours. Classify targets/event types by criticality and approved SLOs.

### Do not alert on a single snapshot

Use conditions like:

```text
Alert candidate:
    oldestAge > 5 minutes
    OR incompleteCount > 500

Alert firing:
    candidate occurs for 3 consecutive sampling cycles
    AND monitor.sample.success = 1

Monitor blind:
    no successful sample within 2 minutes
```

The rules above **are not Spring Modulith/Micrometer defaults**. They illustrate combining thresholds with a *persistence window* to cut noise during brief spikes, while monitor read failures get a separate alert.

**Age-based alerts deserve priority:** if one fulfillment publication is stuck for 2 hours while total backlog is 1, that can still be a severe business failure.

### Two helpful supplementary metrics

- **Backlog growth rate:** change in incomplete count across samples, showing whether debt is growing or the system is catching up.
- **Completion throughput:** publications completed within an interval, if the adapter/registry offers a reliable measurement source.

Never compute throughput by taking **decreases in incomplete count** and calling them completions: cleanup jobs, retention changes, or query bugs can also shrink counts. For critical events, completion throughput must derive from real completion events/metrics rather than simple gauge deltas.

## 8. Runbook: when are publications truly stuck?

When an alert fires, operators must determine **why completion wasn't recorded** before resubmitting.

```mermaid
flowchart TD
    A["Incomplete backlog / oldest age exceeds SLO"] --> B{"Monitor query succeeded?"}
    B -->|No| Q["Restore registry DB / sampler<br/>Do not assume count = 0"]
    B -->|Yes| T{"Which target backlog is growing?"}
    T --> K["Check adapter / broker / ACL / route"]
    K --> F{"Transient or deterministic error?"}
    F -->|Broker outage/quota| W["Stabilize transport and rate limits"]
    F -->|Schema/serialization| P["Quarantine / fix contract"]
    F -->|Uncertain outcome| U["Check broker ack and event ID<br/>Prepare idempotent retry"]
    W --> R["Controlled resubmission"]
    P --> R
    U --> R
    R --> V["Reconcile completion + broker + consumer"]
```

### Recommended investigation order

1. **Check observability health.** Can the sampler read the registry? Are sample timestamps fresh? Are query timeouts spiking?
2. **Isolate the target.** Kafka or AMQP? Which destination? Does the issue affect all event types?
3. **Read count and age.** Is backlog growing, flat, or shrinking? Did the oldest publication start before or after a release?
4. **Check adapter/transport.** Broker availability, DNS, credentials, ACLs, topic/exchange provisioning, quotas, latency, and publisher ack errors.
5. **Classify errors.** Timeouts may mean uncertain outcomes; schema/serializer errors are rarely fixed by tight retries.
6. **Verify the recovery path.** Is a persistent registry enabled? Are resubmission triggers/jobs running? Do they start after restarts?
7. **Inspect a few authorized diagnostic IDs.** Check event type, target, registration timestamp, and classified error; do not dump sensitive payloads casually.
8. **Execute bounded recovery.** Appropriate backoff, batching, quotas, and multi-instance coordination.
9. **Confirm incident closure evidence.** Counts/ages drop, publications complete per adapter, broker receives events; reconcile downstream separately if business requires.

### Symptom and investigation table

| Symptom | Likely cause | Evidence to gather |
| --- | --- | --- |
| All targets' backlogs rise together | Shared broker/network outage, broken registry/adapter or scheduler | Transport health, sampler health, exception classes |
| Only one target stuck | ACL, route, quota, or consumer/adapter for that target | Target mapping and broker errors |
| Only one event type stuck long | Incompatible mapper/schema, poison publication | Serialization errors by event type and ID |
| Broker has message yet registry stays incomplete | Ack/completion update failed or process crashed | Broker records, completion records, restart timeline |
| Backlog stays flat after broker recovers | Recovery disabled or resubmission not running | Job/trigger logs and registry readback |
| Dashboard count = 0 yet sampler errors | Monitoring blind | `sample.success` and age of last successful sample |
| Registry complete yet downstream hasn't updated | Consumer-side issue, not producer backlog | Consumer lag, DLT, processing transactions |

**Never edit completed status directly in the registry** to make dashboards green. Completion signifies externalization met the adapter's success condition; SQL overrides without proof can drop unsent publications.

## 9. Safe recovery: monitoring must pair with controlled action

Observing backlogs helps only if operations knows how to **recover without causing wrong side effects**.

### Procedure to recover a target

```text
1. Isolate incident scope and source of truth:
     registry publications per target

2. Fix root cause:
     broker, ACL, route, serializer, or recovery scheduler

3. Select publications to resubmit:
     right target, right time window, audited

4. Resubmit via your version's API/mechanism:
     batching + rate limit + backoff + concurrency control

5. Monitor:
     incomplete count / oldest age / completions / broker acks

6. Reconcile:
     stable eventId, no new business events minted;
     downstream handles duplicates safely per contract
```

**Never re-invoke the business method `acceptOrder()` to retry a publication.** That can mint a fresh `OrderAcceptedV1` with a new `eventId` or mutate business state; resubmission must reuse **the already-recorded publication/event**.

**Never assume every Spring Modulith version automatically resubmits incomplete publications** once the broker returns. Inspect docs and the mechanism actually enabled: startup recovery, scheduled jobs, or operator actions. APIs for listing incomplete publications and resubmitting vary across versions; this lesson avoids fake method names that could mislead readers.

### Why duplicates must be accepted

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant R as Publication registry
    P->>B: Send event E
    B-->>P: Ack succeeds
    Note over P: Process crashes before marking complete
    Note over R: Publication E stays incomplete
    P->>B: Recovery resubmits E
    Note over B: May receive E again
```

An incomplete registry record is **proof of missing completion**, not proof the broker never received it. Therefore recovery aiming for *at-least-once publication* carries duplicate risk. Keep `eventId`/payload stable and require **idempotent consumers** where contracts demand it. Monitoring must not equate "sent twice" with "published two business events."

### Multi-instance recovery

If the app runs three replicas, prevent all three from scanning and sending the same incomplete publication simultaneously without proper claiming/locking/leasing. Depending on persistence adapter/version, coordination may be built in; if writing custom workers, design coordination explicitly. **Even with locks, still prepare for duplicates** due to ack ambiguity.

### Auditing manual interventions

For critical publications, log who initiated resubmission, when, which target, which filter, and the outcome. Never use event payloads holding PII as default audit logs. A dashboard with a blanket "Retry All" button lacking target, rate, count, or permission limits is an operational hazard.

## 10. Testing backlog monitoring: from JUnit to a real broker

Metrics are trustworthy only when **the adapter reads the registry properly** and reflects state transitions as externalization fails and recovers. Split tests into three groups, each proving distinct evidence.

### 10.1. JUnit test: sampler preserves prior data when read source fails

Verify section 6's exact policy with `SimpleMeterRegistry` without needing a broker:

```java
// src/test/java/com/example/shop/observability/
// PublicationMetricSamplerTest.java
package com.example.shop.observability;

import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

class PublicationMetricSamplerTest {

    @Test
    void failureMarksSampleUnhealthyWithoutZeroingBacklog() {
        var now = Instant.parse("2026-11-26T10:20:00Z");
        var broken = new AtomicBoolean(false);

        PublicationBacklogSource source = () -> {
            if (broken.get()) {
                throw new IllegalStateException(
                        "registry temporarily unavailable");
            }
            return new PublicationBacklog(
                    2,
                    now.minus(Duration.ofMinutes(12)),
                    Map.of("kafka:orders.accepted.v1", 2L));
        };

        var monitor = new PublicationMonitor(
                source,
                Clock.fixed(now, ZoneOffset.UTC),
                Duration.ofMinutes(5),
                100);

        try (var meters = new SimpleMeterRegistry()) {
            var sampler = new PublicationMetricSampler(
                    monitor, meters);

            sampler.refresh();

            assertEquals(2.0, meters.get(
                    "app.publications.incomplete")
                    .gauge().value());
            assertEquals(720.0, meters.get(
                    "app.publications.oldest.age.seconds")
                    .gauge().value());
            assertEquals(1.0, meters.get(
                    "app.publications.monitor.sample.success")
                    .gauge().value());

            broken.set(true);
            sampler.refresh();

            // Backlog keeps the last valid snapshot, NOT reset to 0.
            assertEquals(2.0, meters.get(
                    "app.publications.incomplete")
                    .gauge().value());
            assertEquals(0.0, meters.get(
                    "app.publications.monitor.sample.success")
                    .gauge().value());
        }
    }
}
```

This test uses `Clock.fixed` for age math and an `AtomicBoolean` to simulate registry query failure. It proves **metric export logic works**; it does not prove Spring Modulith's registry persisted publication E. Storage query and broker tests belong in the next two steps.

### 10.2. Integration tests with the real persistence adapter

Boot the **exact database/persistence adapter** type used by the app with official publication schema migrations applied. Create test publications via framework-supported flows and assert:

| Scenario | What to assert |
| --- | --- |
| Empty store | `incompleteCount=0`, `oldestRegisteredAt=null` |
| One new publication to Kafka | Count increments per adapter semantics before completion |
| Completion recorded | Publication leaves the incomplete set |
| Two targets for same event | Counts per **target**, not counting one event ID as one item |
| One very old publication | `oldestRegisteredAt` remains original registration time, not retry time |
| Source query fails | Sampler marks unhealthy; never reports false 0 count |
| Paginated listing | Count covers entire set, oldest is never missed |
| Completed history retained for audit | Incomplete query **excludes completed** |

**Never INSERT manually into a guessed table name.** Create publications through real framework APIs/flows; inspect snapshots through the real read adapter. When needing an aged publication with a fixed timestamp, use a test fixture/migration or seam supported by the persistence adapter rather than hacking production schemas.

An H2 integration test does not always match PostgreSQL/MySQL on indexing, locking, or isolation; for critical backlog counts, include at least one test against the **same database family as production** or matching Testcontainers.

### 10.3. Broker outage → recovery: observing state transitions

A scenario using Kafka/RabbitMQ Testcontainers or an equivalent test broker:

```text
Given:
  - Spring Modulith producer app running with real externalization adapter
  - Persistent Event Publication Registry enabled with valid schema
  - Monitoring adapter reading that exact configured registry
  - Test broker and destination provisioned
  - Baseline count/oldest recorded prior to test

When:
  1. Make broker temporarily unavailable in a controlled way.
  2. Service creates business event E and COMMITs transaction.

Then:
  3. Business state is committed.
  4. Publication to matching target is observed as incomplete
     per the real adapter/persistence contract.
  5. Count/oldest age and by-target snapshot reflect unfinished work.
  6. Monitor sampling still succeeds despite transport failure.

When:
  7. Restore the broker.
  8. Trigger REAL CONFIGURED recovery/resubmission.

Then:
  9. Broker receives event E with exact identity.
 10. Publication target E is marked completed per adapter.
 11. Incomplete snapshot no longer counts publication E.
 12. Gauges after sampling cycle reflect the new snapshot.
```

**Conditions that easily create false positives:**

- If the event isn't tracked by the registry at all, counts stay 0 forever; include a **positive assertion** confirming the publication was registered.
- If tests inspect only **total counts** while other jobs run, other publications can mask E. Isolate tests and cross-check **publication/event/target identity** in diagnostic integration tests.
- If the broker hasn't finished starting or the topic isn't provisioned, tests may measure setup errors rather than the simulated outage.
- If tests annotate `@Transactional` with default rollback, after-commit listeners may never run. **Truly commit**; use `TestTransaction` when actively ending test-managed transactions.
- Using `Thread.sleep(100)` and asserting count 0 causes flakiness. Use **polling with bounded timeouts** over publication and broker state with clear stop conditions.
- To test restart survival, **actually restart the application** or at least reinitialize the context/adapter against the same persistent store—not merely restarting the broker.

### Getting timing right matters more than fixed instants

For asynchronous applications, assert:

```text
Eventually (within bounded deadline):
    publication E becomes completed
    AND broker has a record for E

Not:
    exactly 100 milliseconds after recovery, count is zero
```

When the broker already received E before the producer crashed and recovery resends it, two records sharing `eventId` can exist. **Do not assert "broker has exactly one message"** for an at-least-once registry. What this test checks is **completion recorded accurately and dashboard no longer owes publication E**.

### Where does `@ApplicationModuleTest` help?

A module test with `PublishedEvents` confirms `orders` emitted `OrderAcceptedV1` properly. Yet it **does not** prove the Event Publication Registry is persistent, broker outages build backlogs, or age metrics work. Never treat `PublishedEvents` counts as incomplete publication counts.

## 11. Quality gates, checklist, and self-check scenarios

### CI quality gate for publication monitoring

```text
Pull request
  |
  v
Unit tests
  |-- Clock.fixed: count/age policy
  '-- Sampler error: never turn DB failures into count=0
  |
  v
ApplicationModules.verify()
  '-- Observability imports no illegal internal APIs/cycles
  |
  v
Persistence integration tests
  |-- Incomplete query gets right total/oldest/per-target
  '-- Completion removes publication from backlog
  |
  v
Broker + registry integration tests
  |-- Post-commit outage: incomplete rises
  |-- Recovery: completion and dashboard drop
  '-- Restart: persistence and sampling stay reliable
  |
  v
Monitoring checks
  |-- Alert thresholds/freshness have unit tests
  '-- Metric labels contain no eventId/PII
  |
  v
Merge/release if required gates PASS
```

`ApplicationModules.verify()` checks only Java modularity/architecture, not Kafka or registry latency. Conversely, passing monitor JUnit tests do not prove dependency rules hold. That is why `SPRING_MODULITH_VERIFICATION_TESTING` keeps **architecture gates** and **reliability observability gates** independent.

For CI to carry real value, confirm integration test suites are invoked by the matching Maven/Gradle jobs rather than skipped by `skipTests`, adapter-lacking profiles, `@Disabled`, or test filters. Authoring this lesson **does not execute builds/Gradle**, since domain QA and real test runs belong to project pipelines and subsequent verification steps.

### Checklist before taking publication dashboards to production

| Verification question | Expected evidence |
| --- | --- |
| Are the right externalization targets tracked? | Adapter/registry wiring and positive tests |
| Is persistent storage enabled? | Publications survive app restarts if SLA requires |
| Do counts measure **publications/targets**? | Multi-target single-event test |
| Do incomplete queries exclude completed? | DB integration tests |
| Is oldest age measured from original registration? | Fixed-clock and storage tests |
| Could pagination drop records? | Full-set count/min-timestamp queries |
| Do metrics distinguish zero from monitor failure? | `sample.success` and freshness alerts |
| Are target labels stable with low cardinality? | Metric label review |
| Are alerts based on both age and count? | Fixed-clock threshold tests |
| Is there a false-alarm suppression policy? | Alert persistence windows, valid SLOs |
| Is recovery configured **for real**? | Broker outage/recovery tests |
| Are duplicate deliveries prepared for? | Stable event IDs, clear consumer contracts |
| Is multi-instance resubmission safe? | Claim/concurrency validation |
| Is access to publication details restricted? | ACLs/audits/retention |
| Does CI actually run registry/broker tests? | Build reports and release gates |

### Exercise 1 — Count equals 0 while datasource fails

Dashboard displays `incomplete=0`, yet the sampler could not reach the registry database for 15 minutes. Can we conclude no backlog remains?

**Answer:** **No.** Zero may be a stale value or a bad fallback. Expose `sample.success=0`/sample freshness, restore read access, and conclude only after a successful query.

### Exercise 2 — One event, two targets

Event `E1` goes to Kafka and AMQP. Kafka completes; AMQP has not completed yet. How many incomplete publications must metrics count?

**Answer:** **One incomplete publication for the AMQP target**, not "event finished" just because Kafka succeeded, and not two if Kafka was already marked complete.

### Exercise 3 — Oldest publication and pagination

A diagnostic API returns at most the 100 newest publications; a developer takes `min(registeredAt)` across those 100 records to display "oldest age." Is that reliable?

**Answer:** **No**, unless the query guarantees it covers the full set or sorts/filters properly. Aggregate `min` across **all incomplete publications** or use a query/iterator guaranteed not to omit older publications.

### Exercise 4 — Broker has message yet registry incomplete

An operator sees Kafka received E while the registry remains incomplete. Should they delete record E as a quick fix?

**Answer:** **No.** The process may have crashed before recording completion or hit a store update failure. Investigate ack/completion, use supported audited recovery mechanisms. Resubmission may create duplicates; consumers need idempotency.

### Exercise 5 — `@ApplicationModuleTest` passes

`PublishedEvents` records one `OrderAcceptedV1` and `ApplicationModules.verify()` passes. Has the system proven it monitors incomplete publications?

**Answer:** **Not yet.** Those two tests verify the event source and module boundaries. A persistent registry adapter and outage/completion/metrics tests are needed to prove the monitor sees real publications.

### Exercise 6 — Backlog of just one publication yet overdue

One publication has been stuck for 45 minutes, while the count threshold is 500 and total incomplete is 1. Should the dashboard stay silent?

**Answer:** **No** if the delivery latency SLO is shorter than 45 minutes. Alerting must evaluate **oldest age** independently of count. A single stuck critical event can cause major impact despite a tiny backlog.

### Exercise 7 — Broker recovers yet backlog stays flat

Kafka is healthy again, yet incomplete publications stay unchanged after an hour. Priority check?

**Answer:** Verify **resubmission/recovery triggers are actually running**, then check adapter/topic/ACLs, serialization errors, and completion persistence. A healthy broker does not guarantee recovery jobs are enabled or publications get marked completed.

### Practical conclusion

To **monitor incomplete publications**, treat a publication as a **send task to a target whose lifecycle is tracked by the registry**, measure **count + oldest age + per-target backlogs**, and always monitor **the health of the measuring tool itself**. Snapshots, JUnit fixed-clock tests, and Micrometer solve only the observability layer; **persistent registry and broker integration tests** are required to prove metrics reflect real externalization status.

Most importantly, **incomplete does not mean the broker never received it**, and **completed does not mean the consumer processed it**. When backlogs breach SLOs, investigate root causes, use version/adapter-appropriate recovery, preserve event identities, expect duplicates, and verify completion after intervention. Put these invariants into **CI quality gates** so monitoring never becomes a false green dashboard.

## References

- [Spring Modulith — Working with Application Events, Publication Registry, and Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Micrometer — Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html)
- [Spring Boot — Observability and Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [Testcontainers — Kafka Module](https://java.testcontainers.org/modules/kafka/)
