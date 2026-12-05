# Designing Payloads for Application Events in Spring Modulith

## 1. The payload determines the quality of the inter-module contract

In a **Spring Modulith** architecture, the event-publishing module and event-receiving modules are decoupled from direct service calls. However, they still share a **data contract**: the event type and the fields inside that event. This data portion is called the **payload**.

Suppose the `orders` module publishes `OrderConfirmed` when an order is confirmed. The `notifications` module needs the order ID to send a notification; the `loyalty` module needs the total amount at confirmation time to calculate points; the `analytics` module needs the timestamp and amount for reporting. If the payload lacks data, consumers have to call back into `orders` too often. If the payload includes the entire internal entity, every consumer becomes coupled to `orders`' data model and storage structure.

Therefore, payload design must simultaneously satisfy:

1. **Semantic accuracy:** fields describe an event that has occurred, not a command asking another module to perform work.
2. **Sufficient data:** consumers can process it after commit, even after a delay or when the event is replayed.
3. **Preserved module boundaries:** do not expose JPA entities, repositories, services, or persistence details.
4. **Immutability and safety:** an already-published event is not mutated while listeners process it.
5. **Resilience to change:** easy to read, test, observe, and evolve when the contract changes.

This lesson focuses on **payload design**, from selecting fields and data types to implementing Java records, handling transactions, idempotency, versioning, and useful tests.

## 2. Distinguishing business events from state data

A good payload starts with the right event name. `OrderConfirmed` means **the order has been confirmed**; `ConfirmOrder` is only a confirmation request and may fail. This distinction determines which data is valuable:

| Message name/type | Meaning | Payload should focus on |
|---|---|---|
| `ConfirmOrder` (command) | Confirm the order, if valid | `orderId`, request details, and caller identity when needed |
| `OrderConfirmed` (event) | The order has transitioned to the confirmed state | `orderId`, timestamp, amount, or required snapshot |
| `Order` (entity/state) | The entire current state of the order | Data and behavior inside the aggregate; should not become a payload by default |
| `SendConfirmationEmail` (command) | Send the confirmation email | Execution details specific to the `notifications` module |

Avoid overly broad events like `OrderUpdated` that force consumers to inspect a complex `changedFields` field to guess the meaning. Milestones such as `OrderConfirmed`, `OrderCancelled`, and `OrderShipped` are generally much clearer when they carry distinct business behaviors.

At the same time, not every `save()` operation should produce an event. Publish only when a **real business milestone** occurs; an update reapplying the same state should not automatically generate another event with the exact same meaning.

## 3. Three data-selection strategies

There is no one-size-fits-all payload size for every consumer. There are three main strategies.

### 3.1. ID-only: minimal payload

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

Pros: compact contract, minimal data exposure, fewer fields to maintain. Cons: consumers must call `orders`' public API to learn additional details. When a listener processes late, **the current order state may have already changed** since confirmation.

Example: `loyalty` processes `OrderConfirmed` after the order has already been partially refunded. If it reads the current total instead of the total at confirmation time, reward points may violate the original rule.

Best suited when consumers only need the ID to correlate data, or need to query **the latest state** rather than a historical snapshot.

### 3.2. Snapshot: data at the time the event occurred

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        BigDecimal confirmedTotal,
        String currencyCode
) {}
```

`confirmedTotal` and `currencyCode` describe **the values confirmed when the event occurred**. If the total changes later, the old event's payload retains its original meaning. Consumers can use the snapshot without re-querying current state.

In return, the payload is larger, and adding or changing fields affects consumers sharing the contract.

Best suited when consumers compute from historical data at event occurrence time, need exact replayability, or need to reduce cross-module queries.

### 3.3. Combining IDs with key snapshot fields

In real applications, a **hybrid** approach often strikes a good balance:

- `eventId` and `orderId` for identification.
- `occurredAt` to know when the event occurred.
- `confirmedTotal` and `currencyCode` for calculating points and statistics.
- Omit address, phone number, the entire `Order` entity, or internal table structures if consumers do not need them.

| Criterion | ID-only | Full snapshot | ID + selective snapshot |
|---|---|---|---|
| Event size | Small | Can be very large | Moderate |
| Back-query dependency | Tends to grow | Low | Depends on missing data |
| Point-in-time accuracy | Requires looking up the matching data version | Good if snapshot is accurate | Good for selected fields |
| Data exposure & schema churn | Lower | Higher | Controllable |
| Best fit | Only ID or latest state needed | Full historical record explicitly required | Most cross-module integration events |

**Practical rule:** ask whether each consumer needs *data at event time* or *current state*. For the former, consider a snapshot. For the latter, consider an ID and an appropriate public query API.

## 4. Categorizing fields in a payload

An event contract typically contains the following groups of fields:

| Group | Example fields | Purpose | Design note |
|---|---|---|---|
| Event identity | `eventId` | Correlate a single event occurrence | Keep stable on retry/republication of the same event |
| Business identity | `orderId` | Identify the related aggregate | Do not use as a complete replacement for `eventId` |
| Timestamp | `occurredAt` | Record when the event occurred | Distinguish from when a listener receives or finishes it |
| Business snapshot | `confirmedTotal`, `currencyCode` | Allow consumers to process point-in-time data | Avoid changing field semantics across versions |
| Tracing | `correlationId`, `causationId` | Link steps in a business flow | Do not use as a deduplication key by default |
| Versioning | `schemaVersion` or versioned event type | Support contract evolution | Add only when a clear versioning policy exists |

### How does `eventId` differ from `orderId`?

One order can produce multiple events: `OrderCreated`, `OrderConfirmed`, `OrderShipped`. Those events share the same `orderId` but have different `eventId` values.

If a listener already received `OrderConfirmed` and the registry later replays **that exact event**, it must receive **the same `eventId`**. Generating a new `eventId` on every retry prevents deduplication mechanisms from recognizing that it is the same piece of work.

### Business timestamp and delivery timestamp are not the same

In Spring, `publishEvent(...)` may be called **before the transaction commits**. `occurredAt` usually represents when the business event was confirmed within the transaction, not necessarily the transaction commit timestamp. Listeners running after commit or recovering from failures may receive the event much later. Therefore, use `Instant` or an explicit timezone-aware format, and avoid substituting event receipt time for business occurrence time.

### Tracing IDs are not business keys

`correlationId` links multiple operations belonging to the same request; `causationId` can point to the event/command that led to the current event. They aid observability, but **do not replace `eventId`** in idempotency logic and should not carry user-identifying information by default.

## 5. Designing an immutable Java record with validation

The example below is a **contract payload** of the `orders` module. It contains no JPA entities or services. The snapshot only retains the total amount and line items needed by reporting consumers; depending on the problem, the line list can be omitted to make it even leaner.

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        BigDecimal confirmedTotal,
        String currencyCode,
        List<LineSnapshot> lines
) {
    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(confirmedTotal, "confirmedTotal");
        Objects.requireNonNull(currencyCode, "currencyCode");
        Objects.requireNonNull(lines, "lines");

        if (confirmedTotal.signum() < 0) {
            throw new IllegalArgumentException(
                    "confirmedTotal must not be negative");
        }
        if (!currencyCode.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException(
                    "currencyCode must be a three-letter currency code");
        }

        lines = List.copyOf(lines);
    }

    public record LineSnapshot(
            String productCode,
            int quantity,
            BigDecimal unitPrice
    ) {
        public LineSnapshot {
            Objects.requireNonNull(productCode, "productCode");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (productCode.isBlank()) {
                throw new IllegalArgumentException("productCode is blank");
            }
            if (quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException(
                        "quantity/unitPrice is invalid");
            }
        }
    }
}
```

Notable design points:

- A `record` is immutable at the reference level; components such as `UUID`, `Instant`, `BigDecimal`, and `String` are also immutable types.
- `List.copyOf(lines)` creates an unmodifiable list and protects against external mutation of the original list after the event is constructed. This is a **shallow copy**; because each `LineSnapshot` is also immutable, this particular contract is safe. For mutable elements, deep copying is required.
- `currencyCode` is a currency code string (such as `VND`, `USD`); the regex check in the example only validates format, not whether the code belongs to ISO 4217.
- Monetary amounts use `BigDecimal` instead of `double` to avoid floating-point arithmetic inaccuracies in financial data.
- `confirmedTotal` is the **finalized amount under business rules**, not a sum arbitrarily recalculated by consumers from the line items. In a real application, taxes, discounts, shipping fees, and rounding rules must be clearly specified.

Instantiation example:

```java
OrderConfirmed event = new OrderConfirmed(
        UUID.randomUUID(),
        orderId,
        Instant.now(),
        new BigDecimal("249000.00"),
        "VND",
        List.of(
                new OrderConfirmed.LineSnapshot(
                        "BOOK-01", 2, new BigDecimal("124500.00"))
        )
);
```

This assumes `orderId` has been obtained from a valid order. In a real project, snapshot data must come from the confirmed business decision, not be generated arbitrarily by a consumer.

## 6. Publishing the payload at the right time from the right data source

The publisher should construct the payload from data owned by the `orders` module, and publish it only after validating business rules.

```java
package com.example.shop.orders;

import com.example.shop.orders.internal.Order;
import com.example.shop.orders.internal.OrderRepository;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderConfirmationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderConfirmationService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();

        if (order.isConfirmed()) {
            return;
        }

        order.confirm();  // Validate business rules.
        orders.save(order);

        OrderConfirmed event = new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                clock.instant(),
                order.getConfirmedTotal(),
                order.getCurrencyCode(),
                order.getLines().stream()
                        .map(line -> new OrderConfirmed.LineSnapshot(
                                line.getProductCode(),
                                line.getQuantity(),
                                line.getUnitPrice()))
                        .toList()
        );

        publisher.publishEvent(event);
    }
}
```

`Order` and `OrderRepository` are illustrative types belonging to the `orders` module; the example assumes the application already provides a `Clock` bean and a transaction manager. In practice, concurrency control (optimistic locking or an appropriate mechanism) is needed so two concurrent confirmation requests do not publish multiple events for the same state transition.

**Important point:** `publishEvent(event)` is invoked inside the transaction, but calling it **does not guarantee the transaction has committed**. Only listeners using post-commit mechanisms, such as `@ApplicationModuleListener` or `@TransactionalEventListener(phase = AFTER_COMMIT)`, wait for the publisher's transaction to commit successfully before processing.

When multiple consumers react, there is no need to create separate payload versions for each consumer. A single `OrderConfirmed` can suffice for `notifications`, `loyalty`, and `analytics` to interpret the fact according to their own domain logic.

## 7. How the payload directly shapes listener processing

Example listener in the `loyalty` module:

```java
package com.example.shop.loyalty;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyEventListener {

    private final LoyaltyService loyalty;

    LoyaltyEventListener(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        loyalty.creditOnce(
                event.eventId(),
                event.orderId(),
                event.confirmedTotal(),
                event.currencyCode()
        );
    }
}
```

`LoyaltyService` is a hypothetical service of the `loyalty` module. `creditOnce(...)` must implement **deduplication against double-crediting**: for example, storing a unique key on the `(consumerName, eventId)` pair within the same transaction that updates the points balance.

Spring Modulith's `@ApplicationModuleListener` annotation combines **post-commit** listening, **asynchronous** execution, and running the listener in a **new transaction**. Because a consumer may run with delay or be invoked again after an error, the payload must:

- Preserve its data intact throughout processing and replay.
- Not depend on an HTTP session, thread-local, unloaded entity, or the publisher's transaction.
- Carry identifiers sufficient to reconcile each processing attempt.
- Contain a snapshot when results depend on state at **event occurrence time**.

The payload allows `loyalty` to compute points from `confirmedTotal` even if the order is modified after the event is created. However, `OrderConfirmed` **does not mean** every consumer has finished; it only marks a business fact belonging to `orders`.

## 8. Public boundaries and data type dependencies

Place shared contracts in the publishing module's public API package, for example:

```text
com.example.shop
├── orders
│   ├── OrderConfirmed.java             # Public event contract
│   └── internal
│       ├── Order.java                  # Internal domain entity
│       └── OrderRepository.java        # Internal persistence
├── loyalty
│   └── LoyaltyEventListener.java
└── notifications
    └── NotificationEventListener.java
```

Under Spring Modulith's default layout, the module's root package is its public API surface. Other modules may import `orders.OrderConfirmed` but should not import `orders.internal.Order`. If you want to place events in a dedicated subpackage, declare an appropriate **named interface** in line with module verification rules.

Avoid payload fields like:

```java
// Example of an unsuitable design for cross-module events.
public record OrderConfirmed(
        OrderEntity entity,
        EntityManager entityManager,
        HttpServletRequest request
) {}
```

Types like `OrderEntity`, `EntityManager`, and `HttpServletRequest` represent internal or session details; sharing them breaks boundaries and causes failures when listeners run post-commit on another thread.

A payload composed exclusively of `UUID`, `String`, `BigDecimal`, `Instant`, immutable `record`s, and unmodifiable collections is generally easier to test and pass through a serialization layer. However, **actual serializability** still depends on the serializer, type configuration, library versions, and how the application's registry stores events.

## 9. Payloads, durability, and event replayability

With plain Spring application events, `ApplicationEventPublisher` passes the object within **the same application process**. There is no guarantee that the event is automatically persisted to a database or published to Kafka/RabbitMQ.

Spring Modulith provides the **Event Publication Registry** to track publications for transactional listeners. When an appropriate persistence integration is configured, the registry can store incomplete publication states and support delivery recovery according to application configuration.

This requires payloads to fit **persisting and re-reading workflows**:

| Payload decision | Impact when registry persists/replays |
|---|---|
| Carries JPA entities or lazy proxies | May encounter data-access or serialization errors |
| Carries simple, immutable value types | Easier to produce stably reconstructible records |
| Renames event type or fields while old publications remain | Stored payloads may fail to deserialize under the new schema |
| Generates a new `eventId` on each replay | Consumers struggle to recognize the same event being reprocessed |
| Carries unnecessary sensitive data | Expands retention scope and risk of leaking data in storage/logs |

**The registry does not automatically guarantee exactly-once side effects.** For example, a consumer sends an email successfully, but the application crashes before marking the publication complete; the next recovery run may resend the email. The contract should include an identifier to support idempotency, and consumers must implement the corresponding policy.

### One event, multiple listeners, multiple processing states

```mermaid
flowchart TD
    E["OrderConfirmed<br/>eventId = e-123"] --> N["Publication for notifications"]
    E --> L["Publication for loyalty"]
    E --> A["Publication for analytics"]
    N --> NS["Completed"]
    L --> LF["Incomplete / failed"]
    A --> AS["Completed"]
    LF --> RETRY["Reprocess with same eventId"]
```

The diagram uses the string `e-123` to illustrate an ID, not a valid Java UUID value. When the registry tracks publications per listener, the outcome of one listener does not imply the outcome of others. When a listener fails, reprocessing the **same old payload** is better than reconstructing a new payload from the entity's current state.

## 10. Schema evolution and contract semantics

In a modular Java monolith, all consumers can be compiled together. That helps catch certain type changes early, but it **does not solve the full compatibility problem** if events have already been persisted for later processing.

Example initial version:

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        BigDecimal confirmedTotal
) {}
```

Later, the system needs multi-currency support:

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        BigDecimal confirmedTotal,
        String currencyCode
) {}
```

Adding a field to a Java record can break call sites using the old constructor, and previously persisted payloads may lack `currencyCode`. A concrete compatibility policy must be defined for the serializer and any backlog data.

Common evolution approaches:

1. **Add fields with well-defined default values:** suitable when both old and new events can be read accurately; test actual deserialization.
2. **Keep compatible constructors or factories:** reduces compile errors for Java code invoking constructors, though it does not automatically solve all serialized legacy data cases.
3. **Create a new versioned event/type:** e.g. `OrderConfirmedV2` when semantics change significantly; requires a consumer migration and backlog handling plan.
4. **Avoid changing the meaning of existing fields:** do not turn `confirmedTotal` from *tax-inclusive total* into *pre-tax total* while keeping the same name and documentation.

If events only run in memory and are never persisted, compatibility requirements differ from cases where events may remain in the registry across deployments. When using persistence or a message broker, test **deserializing events produced by an older version** with the new application.

## 11. Payload security and privacy

An event may be distributed to many consumers, stored in the registry, printed in logs, or forwarded via future integration mechanisms. Therefore, payloads should follow the **data minimization** principle:

- Do not put passwords, access tokens, card numbers, credentials, sessions, or secrets into events.
- Avoid carrying emails, phone numbers, or addresses if consumers can operate using reference IDs and controlled APIs.
- If carrying personal data is unavoidable, clearly define its purpose, recipient scope, protection mechanisms, retention period, and deletion handling.
- Log keys like `eventId`, `orderId`, and event type for observability. Avoid logging entire payloads via `toString()` when they could contain sensitive data.
- Do not treat a field's presence in a record as proof that every module has permission to use it; apply the application's authorization rules.

For operational needs, you can record the latency from event publication to consumer completion, retry counts, and incomplete publication counts. Observability metadata can be tracked separately rather than stuffing everything into the business payload.

## 12. Testing the payload contract

For payloads containing collections, a small test can prove **the input list cannot mutate the event's contents**:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderConfirmedTest {

    @Test
    void keepsLineSnapshotImmutable() {
        var original = new ArrayList<>(
                List.of(new OrderConfirmed.LineSnapshot(
                        "BOOK-01", 2, new BigDecimal("124500.00"))));

        var event = new OrderConfirmed(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.parse("2026-01-01T00:00:00Z"),
                new BigDecimal("249000.00"),
                "VND",
                original
        );

        original.clear();

        assertEquals(1, event.lines().size());
        assertThrows(UnsupportedOperationException.class,
                () -> event.lines().clear());
    }
}
```

The test above exercises only the `OrderConfirmed` class, assuming JUnit Jupiter and a Java version supporting records. It does not replace business and integration tests.

For payloads used in application events, you should also test:

| Scenario | What to verify |
|---|---|
| Order confirmed successfully | Publisher emits payload with correct `orderId`, amount, currency, and timestamp |
| Confirmation rejected or transaction rolled back | `AFTER_COMMIT` listener performs no side effects |
| Consumer runs after Order changes state | Result uses the event-time snapshot if required by business rules |
| Consumer receives the same `eventId` again | Does not double-credit points or repeat business side effects outside policy |
| Payload persisted prior to version upgrade | New application reads and handles it per published contract, or has a clear migration |
| Event payload is logged | Does not leak sensitive data |

Spring Modulith provides `@ApplicationModuleTest`, which helps verify module boundaries and observe published events in tests. With asynchronous listeners, tests must wait for results using an appropriate timing control mechanism; do not assume a listener has finished immediately when `publishEvent(...)` returns.

## 13. Common payload design mistakes

### Mistake 1: Including the entire aggregate in the payload

Putting the whole `Order` into an event looks convenient because consumers avoid extra queries, but it couples consumers to the entity, can trigger lazy-loading errors, and exposes unnecessary fields. Choose **an ID plus a minimal snapshot** with a clear business rationale.

### Mistake 2: ID-only when consumers need historical data

If a listener relies on the monetary amount at confirmation time, re-reading the current `Order` after edits or refunds can produce wrong results. Add an amount-and-currency snapshot captured at event time.

### Mistake 3: Using `double` for money or `LocalDateTime` without a timezone convention

`double` can introduce arithmetic inaccuracies; `LocalDateTime` conveys no timezone. Use `BigDecimal` for money and `Instant` for event timestamps where appropriate; explicitly specify rounding and ISO currency codes.

### Mistake 4: Treating a Java record as automatically deeply immutable

A record holding `List<MutableLine>` can still expose mutations inside its elements. You need an unmodifiable collection **and** immutable element types or defensive copies.

### Mistake 5: Using `orderId` as the sole deduplication key

An order can go through multiple valid events. Using `orderId` to skip all subsequent events causes consumers to miss work they should handle. Distinguish **object identity**, **event identity**, and **per-consumer idempotency rules**.

### Mistake 6: Changing the payload without checking the backlog

New code may compile while the registry still holds unprocessed old events. For persisted events, verify deserialization and how consumers interpret legacy data before deploying.

### Mistake 7: Stuffing one consumer's details into the event

Fields like `sendEmailImmediately` or `loyaltyMultiplierForCurrentCampaign` make the `orders` module's contract depend on receiving modules' internal rules. If a business fact needs to reflect a campaign or pricing tier, name the field using **publisher semantics**, while leaving reaction decisions to consumers.

## 14. Practice exercise: optimizing an overloaded payload

Suppose you encounter the following design:

```java
public record PaymentCompleted(
        PaymentJpaEntity payment,
        UserSession session,
        String emailTemplate,
        boolean sendEmailNow
) {}
```

Evaluate it yourself: what infrastructure does this event leak? Are any fields commanding other modules? Can this payload be persisted and replayed after the HTTP request has ended?

One illustrative direction for improvement:

```java
public record PaymentCompleted(
        UUID eventId,
        UUID paymentId,
        UUID orderId,
        BigDecimal capturedAmount,
        String currencyCode,
        Instant occurredAt
) {}
```

Here `PaymentCompleted` speaks solely about the captured amount, currency, and relevant business entities. The `notifications` module decides whether to send an email and which template to use. The `accounting` module can record the amount without knowing about JPA entities or HTTP sessions.

**Extension prompt:** if payment workflows include partial refunds, determine whether a `PaymentPartiallyRefunded` event with the refunded amount and separate refund transaction ID should be introduced. Explain why mutating the old `PaymentCompleted` payload cannot represent the history of business events.

## 15. Checklist before publishing an event contract

- The event name expresses a **business fact that has occurred**.
- Every field has a concrete consumer or business purpose; no superfluous data is carried.
- Includes a stable `eventId` for reprocessing and business IDs for entity correlation.
- Includes snapshots for fields consumers must read **as of event occurrence time**, rather than latest state.
- Data types are immutable, collections are protected, and monetary and time conventions are explicit.
- Contains no JPA entities, framework contexts, repositories, services, proxies, secrets, or unnecessary personal data.
- The event resides in the publishing module's permitted public API; consumers do not access internal details.
- Listener transaction phases and post-commit failure handling are defined.
- Strategies exist for idempotency, retry/recovery, and deserialization when using a persistent registry.
- When changing the schema, active consumers and remaining legacy publications have been checked.

**Summary:** Designing payloads in Spring Modulith means designing a **durable business contract** between modules. An optimal payload provides enough facts for consumers to process autonomously after commit while minimizing coupling to the publisher's internal state and structure. For critical flows, sensible field selection must go hand in hand with immutability, versioning, observability, the Event Publication Registry when configured, retries, and idempotency.
