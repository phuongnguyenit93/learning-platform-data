# Timestamps and Timezones in Spring Modulith Application Events Design

## 1. Why is time part of an event contract?

An **application event** expresses a business fact, such as `OrderPlaced`, `PaymentCaptured`, or `ShipmentDispatched`. Alongside identifiers and business data, many events need to record **when that fact occurred**. A timestamp field helps listeners act within deadlines, calculate SLAs, correlate logs, reprocess data, and explain business ordering.

In **SPRING_MODULITH_APPLICATION_EVENTS**, Spring Modulith modules communicate via application events to reduce coupling and protect business boundaries. One module may publish an event inside its transaction; another module handles it via `@ApplicationModuleListener` **after commit**, and processing may be delayed or retried. Therefore, an event's timestamp must carry stable meaning, independent of the host server's timezone or the moment a listener happens to execute.

In the **Event Design** chapter, the *Timestamps and Timezones* lesson focuses on five questions:

1. Which **business moment** does an event's timestamp represent?
2. Should you use `Instant`, `OffsetDateTime`, `ZonedDateTime`, or `LocalDateTime`?
3. Where is the user's or business rule's timezone stored?
4. When an event passes through publisher, transaction, listener, registry, and retries, does the timestamp change?
5. How can you test time accurately without depending on the environment's clock or timezone?

## 2. Distinguishing three time concepts

Before picking a Java type, distinguish **absolute instant**, **local date/time**, and **timezone rules**.

| Concept | Example | Meaning |
| --- | --- | --- |
| **Instant** | `2026-11-25T08:00:00Z` | A specific point on the global timeline; carries no display timezone |
| **UTC offset** | `+07:00`, `-05:00` | Offset at a single moment; contains no daylight saving rules |
| **Zone ID** | `Asia/Ho_Chi_Minh`, `America/New_York` | IANA timezone region with historical/future rules whose offset may vary by date |
| **Local date/time** | `2026-11-25 15:00` | Wall-clock time at a place; does not by itself identify an instant |
| **Processing timestamp** | `2026-11-25T08:00:03Z` | When a listener/consumer starts or finishes processing, distinct from when the business fact occurred |

Example of **the exact same absolute instant**:

```text
Instant (UTC)         2026-11-25T08:00:00Z
Asia/Ho_Chi_Minh      2026-11-25 15:00:00 +07:00
America/New_York      2026-11-25 03:00:00 -05:00
```

These three lines are three representations of **one instant**, not three different events. Therefore, do not store `2026-11-25 15:00:00` and hope every listener automatically assumes Vietnam time. A server in another timezone may interpret it as the wrong moment.

### Default rules

- **Milestone of an event that has occurred:** use `java.time.Instant` (or an explicit UTC ISO 8601 string when exchanging data).
- **Scheduled time under local rules:** also keep `ZoneId` and local date/time when business logic must explain schedules, opening hours, or user selections.
- **Display:** convert from `Instant` to `ZonedDateTime` at the UI boundary or when generating reports.
- **Times without a timezone:** use `LocalDate`/`LocalTime`/`LocalDateTime` only when the **local date/time itself** is the business datum; never treat them as absolute timestamps.

## 3. `java.time` types and when to use each

| Java type | Uniquely identifies an instant? | Carries a Zone ID? | Use in an event when |
| --- | --- | --- | --- |
| `Instant` | Yes | No | Recording when a business fact occurred or an absolute deadline |
| `OffsetDateTime` | Yes | No, offset only | Contract must preserve the offset sent alongside the timestamp |
| `ZonedDateTime` | Yes | Yes | Business rules need the original timezone region, not just the instant |
| `LocalDateTime` | No | No | Storing explicit wall-clock time chosen by a user; must pair with zone info to convert to an instant |
| `LocalDate` | No | No | Business dates like return date, accounting date, or delivery date |
| `Duration` | No | No | Elapsed time span such as a 15-minute timeout |
| `Period` | No | No | Calendar span such as adding 1 month to a local date |

For an event describing an action **that has occurred**, prefer `Instant occurredAt` for clear, stable semantics across systems.

`OffsetDateTime` captures input offset information, such as `2026-11-25T15:00:00+07:00`; two values with different offsets can represent the same instant. `ZonedDateTime` also includes a Zone ID to apply calendar rules, such as `Asia/Ho_Chi_Minh`; the Zone ID is useful if local calendar math is needed later. `LocalDateTime` cannot identify an instant because it lacks both an offset and a timezone.

**Note on UTC:** `Instant` represents a point in time and carries no inherent timezone. The `Z` suffix is simply formatting with a UTC offset. Saying “store `Instant` in UTC” is a practical shorthand for standardizing representation, not a claim that instants are converted between timezones.

## 4. Which timestamps are `occurredAt`, `publishedAt`, `committedAt`, and `processedAt`?

Steps in an event's lifecycle can occur at different times:

```mermaid
sequenceDiagram
    participant API as Client
    participant Order as Order module
    participant Tx as Database transaction
    participant Listener as Inventory listener
    API->>Order: Place order
    Order->>Order: Business fact occurs, captured occurredAt
    Order->>Tx: Save order, publishEvent(...)
    Tx-->>Order: Commit succeeds
    Note over Order,Listener: Transactional listener runs after commit
    Order-->>Listener: OrderPlaced (keeps occurredAt intact)
    Listener->>Listener: Receive and process, record processedAt
```

| Field / concept name | When is it determined? | Accurate interpretation |
| --- | --- | --- |
| `occurredAt` | When the business action producing the fact is recorded | Belongs to the **event contract** and must stay unchanged across every replay |
| `publishedAt` | When the app calls `publishEvent` or when an infrastructure layer records publication, if any | Define explicitly; do not assume it equals `occurredAt` |
| `committedAt` | When the originating transaction commits | Spring does not automatically populate an exact commit timestamp into the event payload; never infer it from when the listener runs |
| `receivedAt` | When the listener receives the callback | Consumer observation time; may lag due to queues/threads/retries |
| `processedAt` | When a processing attempt completes | Usually operational metadata of the listener; must not replace `occurredAt` |

For example, an order occurs at `08:00:00Z`, commits at `08:00:00.150Z`, the listener starts at `08:00:03Z`, and finishes at `08:00:04Z`. If the listener fails and is reprocessed 10 minutes later, **the event still has the same `occurredAt = 08:00:00Z`**. Any new timestamp on retry belongs strictly to that execution attempt.

This is especially critical for rules like “payment deadline is 15 minutes after placing the order.” If computed from `clock.instant()` inside the listener, a slow listener unintentionally extends the deadline. Compute it from `event.occurredAt()` or from a milestone stably persisted by the business workflow.

> **Transactional semantics:** Calling `publishEvent(...)` inside a transaction does not prove the transaction committed. For post-commit listeners, a rolled-back transaction will not be treated as a completed business event. If an exact commit timestamp is required, design a dedicated mechanism; never label `occurredAt` as commit time.

## 5. Designing an event payload with clear timestamps

Example where the `order` module publishes a public event:

```java
// com/example/shop/order/OrderPlaced.java
package com.example.shop.order;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

Here:

- `eventId` identifies **a single event** for log correlation and deduplication.
- `orderId` identifies the related **business object**; one order can emit multiple events.
- `occurredAt` is an absolute timestamp representing when `OrderPlaced` was created by business logic.

An event replayed due to a retry should keep **the same `eventId`, `orderId`, and `occurredAt`**. Do not generate a new UUID or timestamp inside the listener, as that can turn a replay into a new business event.

### 5.1. Publisher gets time from `Clock`

Instead of calling `Instant.now()` directly everywhere, inject `Clock` so tests can fix time:

```java
// com/example/shop/config/TimeConfiguration.java
package com.example.shop.config;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TimeConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

```java
// Illustrative code in com.example.shop.order.internal
@Service
class PlaceOrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    PlaceOrderService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        Order order = Order.create(command);
        Instant occurredAt = clock.instant();

        orders.save(order);
        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                occurredAt
        ));

        return order.id();
    }
}
```

The publisher snippet illustrates capturing the timestamp **at the business boundary**; `Order`, `OrderRepository`, and `PlaceOrderCommand` are illustrative domain types, and Spring annotations/imports are trimmed to focus on time. If the event is only created after a complex step succeeds, capture `occurredAt` when business logic confirms that fact rather than necessarily at method entry.

Calling `Clock.systemUTC()` is not a way to “force” `Instant` into UTC; it expresses that the production clock uses UTC as its standard reference and avoids depending on default host timezones elsewhere in code.

### 5.2. Listener preserves source timestamp and measures processing time separately

```java
// Illustrative code in com.example.shop.notification.internal
@Component
class OrderPlacedListener {
    private final Clock clock;
    private final NotificationService notifications;

    OrderPlacedListener(Clock clock, NotificationService notifications) {
        this.clock = clock;
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        Instant startedAt = clock.instant();
        notifications.sendOrderConfirmationOnce(
                event.eventId(),
                event.orderId(),
                event.occurredAt()
        );
        Instant completedAt = clock.instant();

        // Record logs/metrics with startedAt, completedAt, and event.occurredAt().
    }
}
```

`NotificationService.sendOrderConfirmationOnce` is an illustrative internal API; the implementation must ensure durable deduplication by `eventId` or an appropriate business key. Sending to an external email system must also account for failures at the send/record boundary, such as using an outbox and proper deduplication.

`startedAt` and `completedAt` describe **the listener execution**; they do not alter `event.occurredAt()`. When measuring processing lag by subtracting two timestamps, remember that clocks across different machines can drift, and measuring internal execution duration should use a monotonic clock when high precision is needed.

## 6. When must you store a business timezone?

An `Instant` pinpoints an absolute moment but **carries no local intent**. For business facts that only ask “when did it happen?” like `OrderPlaced`, that is usually desirable. However, some domains must know “where the user meant 9 AM,” such as:

- Stores open at **09:00 local time** for each branch.
- A customer schedules pickup for **08:30 on Dec 3 in Hanoi**.
- Reports grouped by **the branch's accounting day**, not UTC day.
- Payment reminders sent at **the start of the customer's local day**.

In these cases, **store schedule intent and timezone explicitly**:

```java
// Illustrative contract for a confirmed appointment
public record PickupScheduled(
        UUID pickupId,
        Instant scheduledFor,
        LocalDateTime requestedLocalTime,
        String zoneId
) {}
```

For example, `scheduledFor = 2026-12-03T01:30:00Z`, `requestedLocalTime = 2026-12-03T08:30`, `zoneId = "Asia/Ho_Chi_Minh"`. `scheduledFor` drives schedulers; `requestedLocalTime` and `zoneId` retain the customer's exact intent for interpretation or revalidation if zone rules change.

**Distinction:** `occurredAt` of a “pickup scheduled” event is when the schedule was created, whereas `scheduledFor` is the **intended future moment**. Never conflate both meanings into a single `timestamp` field.

### 6.1. Converting from `Instant` to local time

```java
Instant occurredAt = Instant.parse("2026-11-25T08:00:00Z");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime localDisplay = occurredAt.atZone(zone);
// 2026-11-25T15:00+07:00[Asia/Ho_Chi_Minh]
```

Converting an `Instant` to a timezone for display does not create a new event and does not alter the absolute moment. Avoid calling `LocalDateTime.now()` for display instead of `occurredAt`: that is the **current time on the processing host**, unrelated to the original event.

### 6.2. Converting a local schedule to `Instant`

For user-chosen schedules, you must know the timezone:

```java
LocalDateTime requested = LocalDateTime.of(2026, 12, 3, 8, 30);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant scheduledFor = requested.atZone(zone).toInstant();
// 2026-12-03T01:30:00Z
```

For regions with **daylight saving time (DST)**, this operation needs an explicit policy for nonexistent or repeated local times; the next section explains details. Never take the offset of **the current moment** and apply it to a schedule **in the future**.

## 7. DST: Two dangerous pitfalls when using `LocalDateTime`

Some zones like `America/New_York` change offsets seasonally. This creates two edge cases:

1. **Gap:** A range of local clock times is skipped when clocks spring forward. For example, on the spring transition day `02:30` may not exist.
2. **Overlap:** A range of local clock times repeats when clocks fall back. For example, `01:30` can map to **two distinct instants**.

Consequently, `LocalDateTime` and `ZoneId` do not always identify a unique instant. Java applies default rules in `atZone()`, but scheduling systems should enforce an **explicit business policy**: reject, ask the user to choose the offset, or shift to the nearest valid time.

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.Instant;
import java.util.List;

ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime local = LocalDateTime.of(2026, 11, 1, 1, 30);

List<ZoneOffset> offsets = zone.getRules().getValidOffsets(local);
if (offsets.isEmpty()) {
    throw new IllegalArgumentException("Local time does not exist (DST gap)");
}
if (offsets.size() > 1) {
    throw new IllegalArgumentException("Local time is ambiguous (DST overlap)");
}

Instant scheduledFor = local.atOffset(offsets.get(0)).toInstant();
```

In this example, `2026-11-01 01:30` in New York falls in the overlap window when DST ends; each valid offset maps to a different instant. The code intentionally rejects the ambiguous time so the user or product rules decide. A transit app might pick the first/second occurrence; a booking app might request offset confirmation.

**Do not use a fixed offset like `-05:00` as a complete substitute for `America/New_York`** when calculating future dates/times in New York: the actual offset changes with the DST calendar. `ZoneId` captures regional rules, whereas `ZoneOffset` is only an offset at a single point.

## 8. JSON, databases, and compatibility

When events are serialized for the event publication registry, logs, or external integration channels, agree on a **representation format**. For absolute points in time, JSON contracts should use ISO 8601 / RFC 3339 strings with an explicit offset:

```json
{
  "eventId": "238e0185-541d-4d6e-b1e6-a7a2d1f50310",
  "orderId": "fa46b827-fd34-4550-9e08-f829ee37aa6c",
  "occurredAt": "2026-11-25T08:00:00Z"
}
```

`"2026-11-25T08:00:00Z"` expresses an unambiguous UTC instant. If a client sends `"2026-11-25T15:00:00+07:00"`, that is **the exact same instant**. Standardize output formatting and test round-trips; never mix timezone-aware strings with timezone-less strings in the same field.

Implementation checks to perform:

- **Jackson/Java time:** Configure `Instant` serialization to emit explicit ISO strings. If instantiating `ObjectMapper` manually, ensure `java.time` support (e.g., the Java Time module) and avoid accidentally writing numeric timestamps inconsistent with the contract.
- **Precision:** Java `Instant` supports nanosecond precision, whereas databases/drivers may only store microseconds or milliseconds. Choose precision per contract, test write-read round-trips, and avoid strict equality assertions if persistence rounds or truncates sub-millisecond fractions.
- **Numeric epochs:** If numeric epochs are required, explicitly name the unit (`epochMillis`, `epochSeconds`) and precision. `1764057600` and `1764057600000` cannot be mixed unless consumers know the unit.
- **Database timezones:** Column types and driver behavior vary by DBMS. For example, PostgreSQL `TIMESTAMP WITH TIME ZONE` stores normalized instants without storing the original Zone ID; `TIMESTAMP WITHOUT TIME ZONE` carries no offset information. To retain business zones, add a dedicated column.
- **Avoid host defaults:** Avoid relying on `ZoneId.systemDefault()` in business calculations, as the same event may be processed by a listener on a differently configured machine.
- **Schema evolution:** Changing the meaning of `occurredAt` from “when the business fact occurred” to “when it was processed” is a dangerous contract break even though the field name stays identical. If processing time is needed, add separate metadata.

```mermaid
flowchart LR
    A["Domain event: Instant"] --> B["Serialize: ISO 8601 + Z"]
    B --> C["Store/transport without zone ambiguity"]
    C --> D["Listener: parse Instant"]
    D --> E["Display: atZone(user ZoneId)"]
```

Within a single Spring Boot process, events do not necessarily pass through JSON. However, if publication persistence is enabled or integration expands across services, a stable time format prevents migration headaches.

## 9. Timestamps, retries, and event ordering

A timestamp is **information about time**, not a guarantee of processing order. Two events can be created very close together; clocks across machines can drift; asynchronous listeners can run in an order different from publication order.

Example:

```text
08:00:00.100Z  OrderPlaced    (order-42, version 1)
08:00:00.200Z  OrderCancelled (order-42, version 2)

Listener receives:
08:00:01.000Z  OrderCancelled
08:00:02.000Z  OrderPlaced (retry)
```

If a listener uses `occurredAt` as its sole stale/fresh guard, it can still apply wrong updates due to late arrivals, duplicates, or clock skew. For an aggregate requiring ordered handling, consider a **state version** (`aggregateVersion`), a source-generated sequence, or a state machine validating transitions. `eventId` aids deduplication; `occurredAt` aids temporal analysis; neither replaces business ordering rules.

### `@ApplicationModuleListener` and the registry

Spring Modulith supports post-commit listeners and the **Event Publication Registry** to record publications to transactional listeners when an appropriate storage component is configured. The registry helps identify incomplete publications and supports reprocessing according to active capabilities and configuration. Even so:

1. Timestamps in the payload are **preserved** across redeliveries.
2. Each execution attempt can have its own `attemptStartedAt`/`attemptFinishedAt` in logs or telemetry.
3. Never infer “exactly-once” solely from having a registry; listeners must support idempotency.
4. Never infer delivery order from `occurredAt`, `eventId`, or registry timestamps unless the infrastructure provides explicit ordering guarantees.
5. Do not use “event older than N minutes” as an automatic skip rule unless the business domain itself defines expiration and compensation behavior.

Observed lag can be approximated via `receivedAt - occurredAt` when both timestamps come from reasonably synchronized clocks, though this is an **estimated end-to-end delay** encompassing transaction, dispatch, and queue times. Do not confuse it with listener execution duration; to time in-process work, a monotonic source like `System.nanoTime()` is better.

## 10. Testing time independently of the host machine

### 10.1. Fixing `Clock` to test source timestamps

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class OrderEventTimeTest {

    @Test
    void usesBusinessInstantRatherThanSystemTimezone() {
        Instant fixed = Instant.parse("2026-11-25T08:00:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);

        OrderPlaced event = new OrderPlaced(
                java.util.UUID.randomUUID(),
                java.util.UUID.randomUUID(),
                clock.instant()
        );

        assertThat(event.occurredAt()).isEqualTo(fixed);
    }
}
```

This is a unit test for how timestamps are obtained. For real publishers, inject `Clock.fixed(...)` into the service and inspect published events via test doubles or Spring Modulith's event testing utilities. The goal is to catch code accidentally calling `Instant.now()` or `LocalDateTime.now()` outside the injected `Clock`.

### 10.2. Testing timezone conversions

```java
Instant fixed = Instant.parse("2026-11-25T08:00:00Z");
ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime displayed = fixed.atZone(vietnam);
assertThat(displayed.getHour()).isEqualTo(15);
assertThat(displayed.toInstant()).isEqualTo(fixed);
```

### 10.3. Testing DST and serialization

For applications scheduling in DST regions, test **gaps**, **overlaps**, summer/winter transitions, and Zone ID preservation across serialization/deserialization. For JSON, test parsing `2026-11-25T08:00:00Z` into the exact `Instant`, round-tripping without altering the instant, and ensuring payloads are not emitted as numeric timestamps with mismatched units.

### 10.4. Testing post-commit event delivery

An integration test should prove:

- When the publishing transaction **commits**, transactional listeners receive the event.
- When the transaction **rolls back**, post-commit listeners do not execute completion actions.
- When a listener fails and runs again, the same `eventId` and `occurredAt` are preserved.
- Reprocessing the event does not duplicate side effects; processing timestamps may change, yet `occurredAt` stays intact.

Outcomes depend on how event publication and transactions are actually configured; never rely on fixed sleeps as reliable proof of asynchronous behavior.

## 11. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Event uses `LocalDateTime.now()` | Listeners in other timezones misinterpret the moment | Use `Instant` for absolute points in time |
| Storing `"2026-11-25 15:00:00"` without a zone | Unknown which region the local clock belongs to | Store ISO 8601 UTC or add a business Zone ID |
| Overwriting `occurredAt` on retry | Loses original truth, breaks deadlines/SLAs | Preserve source timestamp; store attempt times separately |
| Using `ZoneOffset.ofHours(7)` for every region | Fails in DST zones and lacks regional rules | Use IANA `ZoneId` when computing local schedules |
| Treating `receivedAt` as transaction commit time | Wrong commit reporting and skewed latency metrics | Define timestamps clearly; use a dedicated commit-time mechanism if needed |
| Sorting events solely by timestamp | Breaks on clock skew, duplicates, or out-of-order delivery | Use versions/sequences and state transition rules |
| Testing only in laptop's timezone | Bugs hard to reproduce in CI/production | Inject `Clock`, test UTC and other timezones |
| Encoding epochs without stating units | 1000x time discrepancies | Name fields explicitly like `epochMillis` or `epochSeconds` |

## 12. Practice exercise: orders and payment deadlines

**Context:** The `order` module accepts an order, publishes `OrderPlaced`, and allows the customer to pay within **15 minutes of when the order was recorded**. The `payment` module listens to the event to create payment instructions. A listener may receive the event late or be invoked again after a failure.

**Requirements:**

1. Create a public event `OrderPlaced(eventId, orderId, occurredAt)` using `Instant`.
2. Inject `Clock` into the publisher to record `occurredAt` right where the order is accepted.
3. Compute `paymentDeadline = occurredAt.plus(Duration.ofMinutes(15))` rather than adding 15 minutes to when the listener runs.
4. In `payment`, ensure receiving the same `eventId` again does not create a second payment instruction.
5. Let the customer choose `Asia/Ho_Chi_Minh` or `America/New_York` to **display** the deadline; both views must represent the exact same `Instant`.
6. Add `Clock.fixed(...)` tests, a late-arrival event test, and a test where the originating transaction rolls back.
7. Describe how to log `receivedAt`, `processedAt`, `eventId`, and `orderId` to observe lag without overwriting the source timestamp.

**Hint for deadline calculation code:**

```java
Instant deadline = event.occurredAt().plus(Duration.ofMinutes(15));
boolean expired = !clock.instant().isBefore(deadline);
ZonedDateTime customerView = deadline.atZone(customerZoneId);
```

`customerZoneId` is a `ZoneId` supplied by user preference or business configuration. `deadline` is an absolute instant, whereas `customerView` is purely a display representation. If the policy is “expires at 23:59 local day,” model local date/time and Zone ID with calendar rules rather than blindly adding a `Duration`.

**Self-assessment criteria:** Whether the listener runs after 2 seconds or 10 minutes, `occurredAt` and the deadline for the same event do not change. Changing timezone does not alter the instant. Processing the same event twice creates no duplicate side effects. Tests do not depend on the default timezone of a laptop or CI runner.

## 13. Key takeaways

- Timestamps describe **a semantic milestone**. For events that have occurred, usually prefer `Instant occurredAt`; for processing times, use separate metadata.
- `Instant` identifies an absolute point in time; `ZoneId` stores timezone region rules; `LocalDateTime` is only local wall-clock time and can be ambiguous during DST.
- When scheduling in the future, retain both **local time + Zone ID** if business logic needs original intent. For display, convert from `Instant` to the user's timezone.
- Publishers obtain time from `Clock` for testability; post-commit listeners must never reassign `occurredAt` during normal processing or retries.
- The Event Publication Registry and retries support reliable event delivery, yet do not replace idempotency, versions/sequences, and each module's state rules.
- JSON, databases, and telemetry must have explicit conventions for offsets, precision, and field names; avoid depending on the server's default timezone.

Designing timestamps and timezones properly ensures all modules interpret the same business fact at the exact same moment—even when they span timezones, run asynchronously, or reprocess after errors.
