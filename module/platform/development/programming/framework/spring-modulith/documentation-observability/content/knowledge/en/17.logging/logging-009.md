# Synchronizing Timestamps and Timezones

## 1. Why Must Module Logs Agree on Time?

In a Spring Boot application using **Spring Modulith**, application modules collaborate via API calls or domain events. For example, the `ordering` module saves an order and emits `OrderPlaced`; the `notification` module receives the event asynchronously to send an email; the `payment` module calls a payment gateway. When an incident happens, operations teams need to combine logs from multiple modules to see which step ran first, where waiting occurred, and when the error started.

If each service, container, or log appender writes timestamps in its own timezone, the same event can appear under different clock times. One log showing `09:00` in UTC+7 and another showing `02:00Z` may actually be the exact same instant, yet readers struggle to recognize that if timestamps lack offsets. If host clocks drift apart, even UTC-normalized logs can sort in the wrong chronological order.

Time synchronization therefore consists of **two distinct tasks**:

1. **Standardizing representation:** unifying how timestamps are formatted, typically using UTC and ISO 8601/RFC 3339 with an explicit offset.
2. **Synchronizing real clocks:** ensuring nodes/containers obtain system time from a reliable time source with drift kept within acceptable bounds.

Switching the timezone to UTC alone does not fix clock drift. Conversely, good NTP synchronization without recording offsets in logs still makes cross-region correlation confusing.

This lesson belongs to the **Logging** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module teaches how to use Spring Modulith to document application module boundaries and observe interactions while a Spring Boot application runs, using the module graph, Actuator, event metrics, tracing, and context propagation.

### Learning Objectives

After this lesson, you will be able to:

- Choose `Instant`, `OffsetDateTime`, `ZonedDateTime`, and `LocalDateTime` with accurate semantics.
- Normalize log and telemetry timestamps to UTC while preserving the true instant.
- Configure Logback/Spring Boot to log timestamps with offsets while keeping trace IDs and span IDs.
- Distinguish when an event occurred, when it was published, when a listener processed it, and when logs were written.
- Synchronize host/container clocks with NTP/chrony and recognize clock skew.
- Configure databases/JDBC to use consistent timezones.
- Use a monotonic clock to measure durations instead of subtracting two wall-clock timestamps.
- Write deterministic time tests with `Clock.fixed` and handle timezones/DST properly.

## 2. Timestamp, Timezone, and Clock Are Three Different Concepts

### 2.1. Instant Represents an Absolute Point in Time

In Java, `Instant` represents a point on the UTC timeline, unattached to any local timezone. Example:

~~~java
Instant occurredAt = Instant.parse("2026-11-27T02:00:00Z");
~~~

This is a single point in time. When displayed in Vietnam, it can be converted to `2026-11-27T09:00:00+07:00`; both represent the same instant.

### 2.2. Offset and ZoneId Carry Different Information

| Java Type | Information Held | When to Use? |
| --- | --- | --- |
| `Instant` | Absolute point in time in UTC. | Log timestamps, event occurrence times, record creation/update timestamps. |
| `OffsetDateTime` | Date-time paired with a UTC offset such as `+07:00`. | APIs needing timestamps serialized with an explicit offset. |
| `ZonedDateTime` | Date-time, offset, and timezone region such as `Asia/Ho_Chi_Minh`. | Local calendar scheduling rules, DST, or regional rules. |
| `LocalDateTime` | Date-time on a local wall clock, without offset/zone. | Opening hours or local times when the zone is stored separately. Insufficient to represent a global instant. |
| `LocalDate` / `LocalTime` | Local date or time, without zone. | Birthdays, opening hours, or business hours in context. |

Do not use `LocalDateTime` alone as a cross-service timestamp. The string `2026-11-27T09:00:00` does not say whether it belongs to UTC, UTC+7, or a daylight saving time zone.

### 2.3. UTC Is Not the User's Timezone

UTC is a convenient standard for storing and transmitting points in time. When displaying to users, convert `Instant` to the appropriate timezone:

~~~java
Instant instant = Instant.parse("2026-11-27T02:00:00Z");

ZonedDateTime vietnamTime = instant.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
);

System.out.println(vietnamTime);
// 2026-11-27T09:00+07:00[Asia/Ho_Chi_Minh]
~~~

You do not alter the instant when changing timezones; only its representation changes. Use an IANA Zone ID such as `Asia/Ho_Chi_Minh`, `Europe/Paris`, or `America/New_York` when regional rules apply. A fixed offset like `+07:00` does not describe another region's DST rules.

## 3. Timestamp Standards for Logs and Events

### 3.1. Choose UTC and an Offset-Explicit Format

An easily interoperable format across log aggregators, tracing backends, and services is ISO 8601/RFC 3339 with UTC:

~~~text
2026-11-27T02:00:00.123Z
~~~

Or representing the same instant with an offset:

~~~text
2026-11-27T09:00:00.123+07:00
~~~

These two values denote the exact same point in time. The letter `Z` means UTC offset. Never write timestamps without an offset if they will be compared across multiple services.

Standardize on:

- Using UTC in logs, event contracts, and persisted data compared across systems.
- Using ISO 8601/RFC 3339 with `Z` or an explicit offset.
- Standardizing display precision, e.g., milliseconds; avoid truncating stored precision if business logic needs microseconds/nanoseconds.
- Storing the original timezone separately if business logic needs the user's calendar zone, such as appointments in `Asia/Ho_Chi_Minh`.
- Parsing timestamps per a published format; reject or explicitly handle strings missing an offset.

### 3.2. Distinguishing Timestamp Types in an Event Flow

A domain event can pass through multiple time milestones. Do not overload a single `timestamp` field for every meaning:

| Recommended Field | Meaning |
| --- | --- |
| `occurredAt` | Moment the business event actually occurred. |
| `publishedAt` | Moment the publisher emitted/sent the event, if tracked separately. |
| `processedAt` | Moment the listener started or finished processing; split `processingStartedAt` and `processedAt` if measuring duration. |
| Log `timestamp` | Moment the log record was created/recorded by the logging pipeline. |
| Collector observed time | Moment the collector observed/received the telemetry record. |

For instance, an order is created at 09:00 while a listener sends an email at 09:00:03. Seeing listener logs appear after publisher logs is normal. A three-second gap may reflect commit time, queueing, or scheduling, not necessarily clock skew.

### 3.3. Example Domain Event Using Instant

~~~java
package com.example.shop.ordering;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
    UUID orderId,
    Instant occurredAt
) {}
~~~

Services should receive `Clock` via dependency injection:

~~~java
package com.example.shop.ordering;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final Clock clock;
    private final ApplicationEventPublisher events;

    public OrderService(Clock clock, ApplicationEventPublisher events) {
        this.clock = clock;
        this.events = events;
    }

    public UUID placeOrder() {
        UUID orderId = UUID.randomUUID();
        events.publishEvent(new OrderPlaced(orderId, clock.instant()));
        return orderId;
    }
}
~~~

`occurredAt` here is the moment business code created the event. If the event is stored in an outbox or publication registry, the persist/publish time may differ and warrant a separate field or metadata if measurement is needed. Never replace `occurredAt` with the time the listener received the event.

### 3.4. Use Clock Instead of Scattered Time Calls

Declare a bean:

~~~java
package com.example.shop.config;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class TimeConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
~~~

Inject the same `Clock` into services, listeners, and components needing time. Benefits:

- Logic is easy to test with a fixed clock.
- No scattered `Instant.now()` calls across domain code.
- A single clear configuration point for the application's wall-clock source.
- You can swap the clock in tests without altering business logic.

`Clock.systemUTC()` still reads the host machine's system clock; it **does not synchronize NTP** and does not fix clock drift on the node.

## 4. Configuring Logback and Spring Boot to Log UTC

Spring Boot defaults to Logback unless the logging implementation is replaced. With Logback, the date converter pattern allows specifying a timezone after a comma.

### 4.1. Quick Configuration via application.yml

Example:

~~~yaml
logging:
  pattern:
    console: "%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX,UTC} %-5level [%thread] %logger{36} traceId=%X{traceId} spanId=%X{spanId} - %msg%n"
    file: "%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX,UTC} %-5level [%thread] %logger{36} traceId=%X{traceId} spanId=%X{spanId} - %msg%n"
~~~

Explanation:

- `%d{...,UTC}` formats timestamps in UTC.
- `XXX` prints the offset as `Z` or `+hh:mm`.
- `%thread` identifies which thread emitted the log, helpful when listeners run asynchronously.
- `%X{traceId}` and `%X{spanId}` read correlation fields from MDC when Micrometer Tracing's logging integration sets them.
- `%msg%n` writes the message and newline.

If using Log4j2 or another logging encoder, pattern syntax and timezone settings may differ. Check your actual logging implementation rather than copying Logback syntax verbatim.

### 4.2. Configuring via logback-spring.xml

When finer appender control is needed:

~~~xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX,UTC} %-5level [%thread] %logger{36} traceId=%X{traceId} spanId=%X{spanId} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

Place the file at `src/main/resources/logback-spring.xml` when using Spring Boot extensions. If overriding default logging config, preserve any appenders, rolling policies, file outputs, and log levels the application needs; the example above shows only a minimal console format.

### 4.3. Example Logs After Normalization

~~~text
2026-11-27T02:00:00.123Z INFO  [http-nio-8080-exec-1] c.e.shop.ordering.OrderService traceId=4bf92f... spanId=00f067... - event=OrderPlaced orderId=...
2026-11-27T02:00:00.145Z INFO  [module-event-1] c.e.shop.notification.OrderListener traceId=4bf92f... spanId=9c12ab... - event=OrderPlaced received
2026-11-27T02:00:00.188Z INFO  [module-event-1] c.e.shop.notification.OrderListener traceId=4bf92f... spanId=9c12ab... - notification sent
~~~

These lines are synthetic data. Matching trace IDs show the logs can be linked to one trace; different span IDs indicate different spans. If context is not propagated across the executor, listener logs may lack a trace ID or carry a different trace ID.

**Do not log full payloads, emails, tokens, or payment details to compensate for missing traces.** Use approved correlation IDs and minimal business fields.

## 5. Structured Logging and Pipeline Timestamps

Plain-text logs are convenient for quick reading, whereas centralized systems typically use JSON so parsers avoid free-text splitting. A structured record might look like:

~~~json
{
  "@timestamp": "2026-11-27T02:00:00.123Z",
  "level": "INFO",
  "service.name": "shop-service",
  "log.logger": "com.example.shop.ordering.OrderService",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "event.name": "OrderPlaced",
  "occurredAt": "2026-11-27T02:00:00.100Z"
}
~~~

In this example:

- `@timestamp` is when the log record was captured.
- `occurredAt` is the business occurrence time inside the event.
- `traceId`/`spanId` link the log to the trace.
- `service.name` identifies the service/application.

Never record `@timestamp` in local time without an offset. When using Spring Boot structured logging or JSON encoders, exact settings depend on Boot version and encoder; verify actual output produces the expected UTC/offset format.

### 5.1. Log Timestamp vs. Collector Observed Timestamp

In a centralized pipeline, two timestamps can exist:

1. **Source timestamp:** when the application created the log record.
2. **Observed timestamp:** when the collector received or observed the record.

Having both timestamps exposes delivery delays caused by buffering, networking, or queueing. If the collector overwrites the source timestamp with the ingestion time, operators lose visibility into transport latency and may misread event ordering.

In the OpenTelemetry Logs data model, `Timestamp` and `ObservedTimestamp` have distinct meanings. Preserve both when the pipeline supplies them; never replace the source timestamp with ingestion time when investigating event chronology.

## 6. Synchronizing Clocks on Hosts and Containers

### 6.1. UTC Formatting Does Not Fix Clock Skew

Suppose node A runs 800 ms fast and node B runs 500 ms slow. Both log in UTC:

~~~text
Node A: 2026-11-27T02:00:00.800Z
Node B: 2026-11-27T01:59:59.500Z
~~~

If a single operation traverses both nodes, timestamps can make it look like node B ran before node A even though it received the request later. Changing the timezone does not eliminate this skew.

**Clock skew** is the difference between a node's clock and a reference source, or between nodes. Small skew is tolerable in many applications; financial systems, auditing, distributed transactions, or SLA measurement may require tighter thresholds and dedicated monitoring.

### 6.2. Using NTP or chrony at the Infrastructure Layer

Operating system time synchronization is normally managed by infrastructure:

- Linux hosts can run `chronyd`/`chronyc` or an equivalent NTP service.
- Virtual machines, Kubernetes nodes, and container hosts must sync against reliable time sources.
- High-precision environments may use PTP sources or dedicated time-service infrastructure.
- Monitor sync status, offset, jitter, and loss of connectivity to time sources.

Example diagnostic commands on Linux when chrony is available:

~~~bash
chronyc tracking
chronyc sources -v
timedatectl status
~~~

These commands are read-only status checks. How to install, enable services, and configure time sources depends on the Linux distribution, administrative permissions, and infrastructure. A Spring Boot application should not run NTP commands itself to adjust node clocks.

### 6.3. Containers Share the Host Clock

Standard containers share the host kernel's system clock. If multiple containers on the same node emit skewed timestamps, the cause is usually the host clock, timezone/formatter configuration, or log pipeline—not independent clocks per container.

In Kubernetes, monitor node time synchronization and remediate drifted nodes. Restarting a pod does not fix host clock skew. When a pod reschedules to another node, log timestamps may jump if the new node is out of sync.

### 6.4. Monitoring Clock Offset

Do not check timezone only once at deployment. Continuously track:

- Offset relative to the time source.
- NTP/chrony synchronization state.
- Jitter or sudden clock jumps.
- Count of unsynchronized nodes.
- Discrepancy between source timestamps and collector observed timestamps.

If your infrastructure exposes a clock offset metric, alert on an agreed operational threshold. Do not hardcode a single millisecond threshold for every system; requirements depend on business precision needs and time-source stability.

## 7. Databases and JDBC Also Need Consistent Timezones

Even when logs record UTC, database values can be misinterpreted if schemas or session timezones are ambiguous.

### 7.1. PostgreSQL: timestamp with time zone vs. without time zone

In PostgreSQL:

- `timestamp with time zone` (commonly written `timestamptz`) represents an instant. PostgreSQL normalizes the instant internally and formats it according to the session timezone.
- `timestamp without time zone` is merely a local date-time carrying no offset/zone.

Example schema for event occurrence time:

~~~sql
CREATE TABLE order_event (
    id UUID PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL
);
~~~

You can set the session timezone to UTC:

~~~sql
SET TIME ZONE 'UTC';
~~~

`timestamptz` does not store the original zone name such as `Asia/Ho_Chi_Minh`; it stores the instant. If business logic must remember the chosen calendar zone, store a separate `zone_id` column.

### 7.2. Configuring Hibernate/JDBC

With Hibernate, you can configure the JDBC timezone:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        jdbc:
          time_zone: UTC
~~~

This is a Hibernate setting; actual behavior also depends on Java type mappings, the JDBC driver, and database column types. Verify round-trip behavior using a known `Instant` value rather than relying solely on configuration.

### 7.3. Storing an Instant vs. Storing a Business Timezone

Example appointment at 09:00 in Vietnam:

- Absolute point in time: the corresponding `Instant`.
- Calendar zone: `Asia/Ho_Chi_Minh`.
- Original local wall time: 09:00.

If you store only the instant, the application can still display the equivalent time in other zones. If you must preserve the meaning "09:00 local time" for recurring schedules or audits, store both `ZoneId` and the business rule.

## 8. DST and Local Time

Some regions observe daylight saving time (DST), shifting local clocks forward or backward seasonally. Two tricky edge cases occur:

- **Gap:** certain local wall-clock times never exist when clocks spring forward.
- **Overlap:** certain local wall-clock times occur twice when clocks fall back.

For example, a recurring schedule "09:00 daily in Europe/Paris" must apply `ZoneId` per calendar date. Never add a fixed 24 hours to an instant and assume the local time remains 09:00.

~~~java
ZoneId zone = ZoneId.of("Europe/Paris");
LocalDate date = LocalDate.of(2026, 10, 25);
LocalTime localTime = LocalTime.of(9, 0);

ZonedDateTime appointment = ZonedDateTime.of(date, localTime, zone);
Instant scheduledAt = appointment.toInstant();
~~~

If a time falls into a gap or overlap, define an explicit business policy: shift forward to the next valid time, pick the earlier/later offset, or ask the user to choose again. Do not let library defaults silently decide critical business rules.

For operational logs, avoid logging local times without offsets. If on-call engineers in Vietnam prefer reading local time, display local time in the UI while keeping standard UTC/offset timestamps in raw logs.

## 9. Measure Durations with a Monotonic Clock, Not by Subtracting Wall-Clock Timestamps

`Instant.now()` and `Clock.systemUTC()` read the OS **wall clock**. That clock can be stepped by NTP, administrators, or virtualization. Subtracting two instants to measure duration can yield skewed results if the clock steps backward or forward:

~~~java
Instant start = Instant.now();
doWork();
Instant end = Instant.now();
Duration elapsed = Duration.between(start, end);
~~~

That pattern is useful when recording start/end instants for auditing, but it is not the best choice for accurate execution timing.

For durations, use a monotonic clock such as `System.nanoTime()`:

~~~java
long start = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - start;
Duration elapsed = Duration.ofNanos(elapsedNanos);
~~~

`nanoTime()` does not represent wall-clock date/time and must never be logged as a timestamp or compared across processes/machines. It is strictly for measuring elapsed intervals within the same process. In Spring Boot applications, Micrometer `Timer` is usually a better choice because it records counts, total time, and latency distributions:

~~~java
Timer timer = registry.timer("payment.authorization");
timer.record(() -> paymentGateway.authorize(orderId));
~~~

Timer uses an appropriate clock/registry to measure durations and export metrics; there is no need to subtract wall-clock timestamps manually.

## 10. Synchronizing Timestamps with Trace and Log Correlation

### 10.1. Timestamps Place Events on a Timeline; Trace IDs Link Causality

Timestamps answer "when was this log written?". Trace IDs answer "which processing flow does this log/span belong to?". Both pieces of information complement each other.

In Micrometer Tracing/Spring Boot, trace context is typically placed into MDC so logging patterns can print:

- `traceId`: trace identifier.
- `spanId`: current span identifier.

When the application runs async tasks, context propagation carries MDC/tracing context along with the task if the executor is properly configured. However, synchronized timestamps do not stitch traces together automatically, and matching trace IDs do not guarantee node clocks are accurate.

### 10.2. Example Event Logging in a Spring Modulith Listener

~~~java
package com.example.shop.notification;

import com.example.shop.ordering.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private static final Logger log =
        LoggerFactory.getLogger(OrderNotificationListener.class);

    private final Clock clock;

    OrderNotificationListener(Clock clock) {
        this.clock = clock;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        Instant processingStartedAt = clock.instant();
        log.info(
            "event=OrderPlaced orderId={} occurredAt={} processingStartedAt={}",
            event.orderId(),
            event.occurredAt(),
            processingStartedAt
        );

        // Perform notification delivery.
    }
}
~~~

In the log line, the leading timestamp is when the log was recorded; `occurredAt` is the business occurrence time; `processingStartedAt` is when the listener began running. From these three values, you can estimate event delivery lag to the listener if clocks are synchronized and semantics are clear.

`@ApplicationModuleListener` processes events under Spring Modulith's transactional/asynchronous semantics. If the listener runs on another thread, check context propagation so logs carry the right trace ID/span ID; do not assume MDC is copied automatically just because the event is in-process.

### 10.3. Never Use Timestamps as the Sole Ordering Key

Two logs may share the exact same millisecond; two nodes may have clock skew; events may be processed out of publish order. When determining ordering, combine:

- Trace parent/child links and span links to understand execution relationships.
- Message IDs, partitions/offsets, or sequence numbers to establish broker message order.
- Aggregate versions or event sequence numbers to establish business order.
- Correlation IDs to connect steps of the same transaction.
- Timestamps for approximate timing and latency measurement when clocks are accurate enough.

Never infer causality solely because one timestamp is smaller than another.

## 11. Testing Timestamps and Timezones

### 11.1. Use Clock.fixed for Deterministic Tests

Instead of waiting on real wall time:

~~~java
Instant fixedInstant = Instant.parse("2026-11-27T02:00:00Z");
Clock fixedClock = Clock.fixed(fixedInstant, ZoneOffset.UTC);

OrderService service = new OrderService(fixedClock, eventPublisher);
~~~

When `placeOrder()` runs, the event always gets `occurredAt` equal to the fixed instant. Tests do not depend on the developer's or CI runner's local timezone.

### 11.2. Testing Timezone Conversions

~~~java
Instant instant = Instant.parse("2026-11-27T02:00:00Z");

assertEquals(
    "2026-11-27T09:00+07:00",
    instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
        .toOffsetDateTime()
        .toString()
);
~~~

This test verifies the representation of the exact same instant in the specified timezone. Never shift the instant itself to "match machine time".

### 11.3. Testing Logging Patterns and MDC

A logging integration test can:

1. Set the JVM timezone to something other than UTC to prove the pattern still prints UTC.
2. Put synthetic trace ID/span ID values into MDC.
3. Write a log carrying an `occurredAt` different from the log timestamp.
4. Assert the output includes the `Z` offset and correlation fields.
5. Verify MDC is cleared after the scope if the test set it manually.

Do not inspect only YAML configuration; verify **actual log output** after the logging backend initializes.

## 12. Common Errors and How to Handle Them

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Two services show different clock times | Logging in different OS timezones or missing offsets. | Standardize on UTC output and print explicit `Z`/offsets. |
| UTC logs still sort out of order | Clock drift between nodes or collector overwriting source timestamp. | Check NTP/chrony offset and keep source timestamp separate. |
| Event time differs from log timestamp | Event processed asynchronously, commit/queue delay, or delayed log. | Log `occurredAt`, `processedAt`, and log timestamp explicitly; measure event age. |
| Listener logs lack trace ID | MDC/tracing context not propagated across executor. | Check task decorator and actual executor. |
| API returns time shifted by 7 hours | Inconsistent `LocalDateTime`/`Instant` mapping, JDBC session timezone, or serialization. | Verify Java type, database type, JDBC settings, and JSON offset. |
| Timestamp lacks `Z` or offset | Using `LocalDateTime` or formatter missing zone. | Use `Instant`/`OffsetDateTime` and offset-inclusive formats. |
| Recurring schedule misfires around DST switch | Adding fixed duration instead of applying ZoneId. | Use IANA ZoneId and define gap/overlap policy. |
| Negative or huge duration | Measured using an adjusted wall clock. | Use `System.nanoTime()` or Micrometer Timer. |
| Log aggregator displays ingestion time | Pipeline overwrites source timestamp. | Keep source timestamp and observed timestamp as separate fields. |
| Unstable event timestamps in tests | Code calls `Instant.now()` directly. | Inject `Clock` and use `Clock.fixed` in tests. |
| Database shows different times when queried | Different session timezones; `timestamptz` formats per session timezone. | Standardize session timezone and keep instants in the application. |
| Trace and log timelines do not align | Clock skew, sampling, or trace context lost at async boundary. | Check clocks, propagation, and timestamp semantics separately. |

## 13. Implementation Checklist for a Modular Monolith

1. **Domain model:** use `Instant` for absolute points in time; use local date/time types only when business rules genuinely mean local wall time.
2. **Event contract:** clearly name `occurredAt`, `publishedAt`, `processedAt`; avoid overloading one timestamp field.
3. **Application clock:** inject `Clock` instead of scattering wall-clock calls in domain services.
4. **Logging:** normalize to UTC, include explicit offsets, and preserve thread names and correlation fields.
5. **Structured logs:** separate source timestamp from observed timestamp; ensure parsers never overwrite the original timestamp.
6. **Tracing:** keep `traceId`/`spanId` in MDC; verify context propagation for async listeners.
7. **Infrastructure:** synchronize hosts/nodes via NTP/chrony or a managed time service.
8. **Database:** choose column types with clear instant semantics; configure JDBC/Hibernate timezone and verify round-trips.
9. **Durations:** use a monotonic timer rather than subtracting two wall-clock timestamps to measure latency.
10. **Business timezones:** store IANA ZoneId if schedules must follow regional/DST rules.
11. **Ordering:** do not rely on timestamps as the sole causal ordering key; use sequence numbers/offsets/trace relationships.
12. **Tests:** use `Clock.fixed` and verify formatters, timezones, and log output in CI.

## 14. Hands-On Exercises

### Exercise 1 — Normalize Logs to UTC

Update Spring Boot's logging pattern so timestamps use `yyyy-MM-dd'T'HH:mm:ss.SSSXXX` in UTC. Run the application on a machine whose OS timezone is not UTC and verify the output ends with `Z`.

### Exercise 2 — Compare Event Time vs. Processing Time

Create an `OrderPlaced` event containing `occurredAt: Instant`, process it with `@ApplicationModuleListener`, and log `processingStartedAt`. Measure the difference between the two timestamps. Explain why the gap includes commit/queue/scheduling delays rather than only listener execution time.

### Exercise 3 — Inspect Clock Skew

In a multi-node lab environment, check chrony/NTP status. Compare source timestamps with observed timestamps at the collector. Record the offset and identify what degree of skew would impact your exercise's SLOs.

### Exercise 4 — Database Round-Trip

Persist a fixed `Instant` into a `TIMESTAMPTZ` column, read it back via JDBC/JPA, and compare the instant. Change the session timezone to observe how display formatting changes while the underlying instant remains unchanged.

### Exercise 5 — DST and Local Schedules

Create a recurring 09:00 schedule in a DST-observing region. Test dates before and after the seasonal clock transition. Determine how the application handles gaps/overlaps and compare against adding 24 hours to an instant.

### Exercise 6 — Trace Correlation

Log inside both publisher and listener. Enable Micrometer Tracing and executor context propagation. Verify trace IDs are linked, span IDs can differ, and timestamps remain in UTC.

### Self-Check Questions

**Question 1.** Why should logs use UTC with an explicit offset?

**Answer:** So services running in different timezones represent the same point in time consistently and parsers can convert them accurately.

**Question 2.** How does `Instant` differ from `LocalDateTime`?

**Answer:** `Instant` is an absolute point on the timeline; `LocalDateTime` is just a local date and time without an offset or timezone to pinpoint a global instant.

**Question 3.** Does switching Logback to UTC fix clock skew?

**Answer:** No. The formatter only changes presentation; OS clocks must be synchronized via NTP/chrony or a time service.

**Question 4.** Why should you use `System.nanoTime()` or Micrometer Timer to measure durations?

**Answer:** They provide monotonic measurements suited for elapsed intervals; wall clocks can be adjusted and jump forward or backward.

**Question 5.** Is `occurredAt` the same as the listener log's timestamp?

**Answer:** No. `occurredAt` is when the business event happened; the listener log is written when the listener runs, which may be later due to commit, queueing, or scheduling.

**Question 6.** When must you store ZoneId alongside Instant?

**Answer:** When business rules require preserving local wall-clock behavior, such as recurring schedules in DST regions; Instant alone only stores an absolute point in time.

## 15. References

- [Java — Instant](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Instant.html): representing absolute points in time.
- [Java — Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html): replaceable time source and testing with a fixed clock.
- [Java — ZonedDateTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZonedDateTime.html): timezone conversions and regional rules.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): configuring logging patterns and the logging system.
- [Logback — Layouts](https://logback.qos.ch/manual/layouts.html): date conversion words, timezones, and patterns.
- [PostgreSQL — Date/Time Types](https://www.postgresql.org/docs/current/datatype-datetime.html): semantics of timestamp with time zone and timestamp without time zone.
- [Hibernate ORM — JDBC time zone](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html): timezone configuration when binding/extracting temporal values.
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): distinguishing Timestamp and ObservedTimestamp.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring durations and exporting timer metrics.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional event listeners and event handling across application modules.

**Key Takeaway:** store and transmit absolute points in time in UTC (`Instant`), write logs with explicit offsets, keep `occurredAt` separate from processing time, synchronize system clocks at the infrastructure layer, use ZoneId for local schedules, and use monotonic timers for durations. When correlating logs across modules, combine timestamps with trace IDs, message/sequence IDs, and event semantics; never infer causality solely from clock order.
