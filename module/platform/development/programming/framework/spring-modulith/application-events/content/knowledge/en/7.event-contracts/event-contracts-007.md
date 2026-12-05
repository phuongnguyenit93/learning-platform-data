# Optional State

## 1. What Is Optional State in an Event Contract?

In a **Spring Modulith** application, modules communicate via application events to reduce direct coupling and protect business boundaries. An event describes a fact that has occurred, such as `OrderStatusChanged` (order status changed), `PaymentCaptured` (payment captured), or `ShipmentDispatched` (shipment handed over to the carrier). Receiving modules may process it after the source module's transaction commits, or even reprocess it if a prior attempt failed.

**Optional state** in an event contract is state information that **may not yet exist, does not apply, or is unknown when the event is published**, while the event still contains enough required data to preserve its business meaning. For example, with `OrderStatusChanged`:

- `currentStatus` indicates the state **reached** after the change. This is core data and cannot be omitted.
- `previousStatus` may be unknown when importing legacy history. This field can be defined as **optional**.
- `reasonCode` may appear only for certain status transitions, such as `CANCELLED_BY_CUSTOMER`.

A clear contract must answer: **what does omitting the field mean, what may receivers do when it is missing, and do old and new event versions behave identically?**

Two illustrative events:

~~~json
{
  "eventId": "0f37ce10-0c31-4dce-8dcc-313fbde09911",
  "orderId": "dca52a1a-990a-4987-aed9-8243d6e99402",
  "currentStatus": "CONFIRMED",
  "previousStatus": "CREATED",
  "occurredAt": "2026-01-10T08:30:00Z"
}
~~~

~~~json
{
  "eventId": "d2466c59-cef2-486e-bf63-1ef15e369aa0",
  "orderId": "dca52a1a-990a-4987-aed9-8243d6e99402",
  "currentStatus": "CONFIRMED",
  "occurredAt": "2026-01-10T08:30:00Z"
}
~~~

In the second event, `previousStatus` does not appear. If the contract states **"missing `previousStatus` = prior status unknown"**, receivers still know the order transitioned to `CONFIRMED`, yet must not infer that it definitely came from `CREATED`.

**Core point:** an `OrderStatusChanged` event must carry a valid `currentStatus`. If the new status is not yet known, do not publish a "status changed" event with `currentStatus = null`; choose another event type expressing the true fact, such as `OrderSubmitted` or `StatusDeterminationPending` if a pending-determination state truly exists.

After this lesson, you will know how to model optional state fields, distinguish missing data from an actual state value, handle version compatibility, design safe listeners, and test persisted or replayed events in Spring Modulith.

## 2. Distinguishing Four Easily Confused Cases

A field "without a value" can carry several distinct meanings. Align on semantics **before picking Java types or JSON representations**.

| Case | Business Meaning | Commonly Appropriate Modeling |
| --- | --- | --- |
| Present value | State value is known, e.g., `CREATED` | Validated enum or value object |
| Unknown (*unknown*) | The event is real, but prior state info is unavailable | Optional field with convention "absent = unknown" |
| Not applicable (*not applicable*) | This attribute makes no sense in the current case | Well-documented optional field, or event variant |
| Pending (*pending*) | The domain has an explicit waiting state | A true `PENDING` enum/value object |

**`null` does not automatically mean `PENDING`.** "Previous state unknown" differs completely from "order pending confirmation." Nor should `UNKNOWN`, `NONE`, `N_A`, and `null` be used interchangeably if they represent distinct concepts.

For example, a newly created order does not yet have an estimated delivery date. If the estimated delivery date has not been decided, `estimatedDeliveryAt` can be omitted per the contract. Yet when transitioning to `SHIPPED`, the system must know that state actually occurred; `currentStatus` cannot be made optional to mask missing mandatory business data.

For a field with **genuinely three states** such as "not yet reviewed", "approved", "rejected", represent it explicitly with an enum `NOT_REVIEWED` / `APPROVED` / `REJECTED` rather than relying on a nullable boolean. When there are four or more domain possibilities or differing metadata, dedicated event variants are usually clearer.

## 3. Absence, `null`, and Empty Strings in JSON

Consider three payloads:

~~~json
{"currentStatus":"CONFIRMED"}
~~~

~~~json
{"currentStatus":"CONFIRMED","previousStatus":null}
~~~

~~~json
{"currentStatus":"CONFIRMED","previousStatus":""}
~~~

They do not necessarily carry identical semantics:

- **Absent:** key `previousStatus` does not exist. This can be the standard representation for "unknown" or for an older event version lacking that field.
- **Explicit `null`:** key exists with JSON `null`. Some systems treat it as equivalent to "absent," while others distinguish "explicitly cleared"; the contract must specify.
- **Empty string:** key is a string type with an empty value. For status enums, this is usually **contract-violating data**, and should not silently be coerced to `null`.

In a domain event announcing **a fact that happened**, distinguishing "field not sent" from "request to clear field" is rarely needed. Those semantics belong to *patch/update command* APIs. For `OrderStatusChanged`, the simple rule is defining **absent or `null` for `previousStatus` as "unknown"**, while rejecting empty strings and invalid enum values.

If the system **truly needs to distinguish** three states—"not supplied", "supplied to clear", and "supplied with a value"—a plain nullable Java field is insufficient. Use an explicit representation such as a discriminated variant with a `kind` and value, or a *presence marker* wrapper. Take special care because many default deserializers map both absent JSON keys and JSON `null` to Java `null`.

Do not apply seemingly "safe" defaults that introduce false semantics:

~~~java
// Wrong: inferring a previous status that the event never asserted.
OrderStatus before = event.previousStatus() == null
        ? OrderStatus.CREATED
        : event.previousStatus();
~~~

If a listener only needs to know the new status is `CONFIRMED`, it can act on `currentStatus`. If a listener **must know exactly where the transition came from**, missing `previousStatus` must route to an explicit business branch: skip with monitoring, call an appropriate state-query API if timing permits, or send the event to a reconciliation flow.

## 4. Designing Java Types for Events with Optional State Fields

In Java, `Optional<T>` is helpful for representing potentially absent return values in **internal APIs**. However, for event DTOs that may be serialized, stored in the Event Publication Registry, and deserialized after deploying a new version, **`Optional<OrderStatus>` record components are not the best default choice**: serialization/deserialization support varies by library and configuration, and external code can still pass a `null` `Optional`.

A pragmatic solution is a nullable Java field backed by contract documentation and constructor invariant checks. In this example, each `public` declaration sits in **its own Java file**:

~~~java
// com/example/shop/orders/OrderStatus.java
package com.example.shop.orders;

public enum OrderStatus {
    CREATED,
    CONFIRMED,
    CANCELLED
}
~~~

~~~java
// com/example/shop/orders/OrderStatusChanged.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/**
 * Order status changed event.
 * previousStatus == null: previous status is unknown.
 * reasonCode == null: no additional reason was provided for this change.
 */
public record OrderStatusChanged(
        UUID eventId,
        UUID correlationId,
        UUID orderId,
        OrderStatus currentStatus,
        OrderStatus previousStatus,
        String reasonCode,
        Instant occurredAt
) {
    public OrderStatusChanged {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(currentStatus, "currentStatus");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (previousStatus == currentStatus) {
            throw new IllegalArgumentException(
                    "Previous and current status must differ");
        }
        if (reasonCode != null && reasonCode.isBlank()) {
            throw new IllegalArgumentException("Blank reasonCode");
        }
    }

    public boolean hasKnownPreviousStatus() {
        return previousStatus != null;
    }
}
~~~

The record's contract enforces **mandatory invariants** on `eventId`, `correlationId`, `orderId`, `currentStatus`, and `occurredAt`. `previousStatus` may be `null` when history lacks information; `reasonCode` may be `null` when no extra reason applies.

Design choices to document:

1. **Do not force consumers to guess values.** `hasKnownPreviousStatus()` clarifies data presence; there is no `getPreviousStatusOrCreated()` because defaulting to `CREATED` could be wrong.
2. **Do not use defaults for required state.** `currentStatus = null` is rejected at construction time.
3. **Keep event types in the public API of `orders`.** Other modules import only the event, not internal JPA entities or repositories.
4. **Choose a consistent serializer policy.** If the JSON contract specifies omitting `null` properties, configure the serializer accordingly and test round trips.
5. **Do not treat the event as a partial update command.** The event asserts the new status; `previousStatus` is supplementary metadata, not an instruction saying "if empty, keep status unchanged."

With Spring/Jackson, an example configuration to omit `null` properties from JSON is `@JsonInclude(JsonInclude.Include.NON_NULL)` on the record or an equivalent setting on the active mapper. That annotation **only takes effect when the actual serialization path uses Jackson and honors that configuration**; do not assume every Spring Modulith event storage backend behaves identically.

## 5. When Should You Split Event Types Instead of Using Optional State?

An optional field makes sense when omitting it **does not alter the fundamental nature of the event**. If a field determines which business category the event belongs to, a dedicated event is usually clearer.

Example of an overly generic design:

~~~java
public record OrderEvent(
        UUID orderId,
        OrderStatus status,     // Nullable?
        String paymentResult,   // Nullable?
        String cancellationReason // Nullable?
) {}
~~~

Receivers must guess meaning across many `null` combinations. Contradictory states can emerge, such as "order cancelled" with `paymentResult = SUCCESS`, leaving unclear whether that preceded or followed a refund.

An intentional separation:

| Event | Mandatory Fact | Potentially Optional Attribute |
| --- | --- | --- |
| `OrderPlaced` | New order placed, has `orderId` | `promotionCode` if customer applied no promo code |
| `OrderConfirmed` | Order confirmed, has `orderId` and confirmation time | `confirmedByAgentId` if confirmed automatically |
| `OrderCancelled` | Order cancelled, has `orderId` | `reasonCode` if historical data is incomplete |
| `PaymentCaptured` | Payment recorded, has `paymentId` and amount | `externalReference` if no partner reference exists |
| `OrderStatusChanged` | Valid new status | `previousStatus` when historical data is unknown |

It is not mandatory to split every status into a separate event type. If the system genuinely needs to track all transitions through a single `OrderStatusChanged` contract, that remains valid. The key criterion is that **the name and required fields must assert one clear fact**.

## 6. Publishers Only Supply Information They Actually Know

The module owning orders is responsible for enforcing state transition rules. In normal transactions, it typically **knows** both prior and new states and should publish both. Optional fields primarily support legitimate event sources where historical data is incomplete or inapplicable.

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderStatus;
import com.example.shop.orders.OrderStatusChanged;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher events,
                        Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId, UUID correlationId) {
        OrderEntity order = orders.findById(orderId).orElseThrow();
        OrderStatus before = order.getStatus();
        if (before == OrderStatus.CONFIRMED) {
            return; // Do not publish a status-change event when unchanged.
        }

        order.confirm(); // Validate rules and transition state.
        events.publishEvent(new OrderStatusChanged(
                UUID.randomUUID(),
                correlationId,
                orderId,
                OrderStatus.CONFIRMED,
                before,
                null,                  // No extra reason.
                Instant.now(clock)));
    }
}
~~~

`OrderRepository`, `OrderEntity`, and `Clock` are illustrative components configured in the application. Under concurrent updates, the owner must enforce appropriate locking or optimistic versioning to prevent two transactions from publishing conflicting transitions.

When importing legacy records where only `currentStatus = CONFIRMED` is known, a historical import publisher **may** emit `OrderStatusChanged` with `previousStatus = null` per the agreed contract. This differs from reading the current database row and guessing the previous status of an event from months earlier.

**`ApplicationEventPublisher.publishEvent(...)` does not assert that the transaction committed.** Plain `@EventListener` methods usually run synchronously right away, whereas `@TransactionalEventListener` receives after a successful commit by default when the publisher runs inside a transaction. Optionality rules in the payload do not alter those transaction semantics.

## 7. Consumers Handle Optional State Without Guessing

The `notifications` module may only care when the **new** status is `CONFIRMED`. In that case, `previousStatus` serves diagnostics only and should not become an implicit condition for sending the notification:

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderStatus;
import com.example.shop.orders.OrderStatusChanged;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmationListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrderConfirmationListener.class);

    private final NotificationService notifications;

    OrderConfirmationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderStatusChanged event) {
        if (event.currentStatus() != OrderStatus.CONFIRMED) {
            return;
        }

        if (event.hasKnownPreviousStatus()) {
            log.debug("Order {} transitioned {} -> {}, eventId={}",
                    event.orderId(), event.previousStatus(),
                    event.currentStatus(), event.eventId());
        } else {
            log.info("Previous status unknown for order {}, eventId={}",
                    event.orderId(), event.eventId());
        }

        notifications.sendConfirmationOnce(event.orderId());
    }
}
~~~

The example assumes `NotificationService.sendConfirmationOnce(...)` implements idempotency matching the rule "send at most one confirmation per order." If the domain permits multiple valid confirmations, the idempotency key must reflect each confirmation or an event identifier per specification; `orderId` alone will not always suffice.

`@ApplicationModuleListener` is provided by Spring Modulith and combines an after-commit listener mechanism, asynchronous execution, and a new transaction (`REQUIRES_NEW`) for the listener. The application must configure async/executor support appropriately. A listener can receive an event once the source transaction commits; notification failures **cannot roll back the source transaction**.

For consumers that **strictly require the previous status**, such as measuring time spent in `CREATED`, choose a transparent policy:

- When `previousStatus` is present and valid, compute normally.
- When `previousStatus` is missing, record insufficient data and route to reconciliation, or skip the metric if it is purely supplementary.
- If business rules permit querying the source module, use a **public API** to fetch details; note that the order's **current** status may not equal its **previous** status at event time. Never treat a current-state query as automatic history recovery.
- If safe execution is impossible, fail explicitly according to handling policy so the publication can be observed/recovered. Never retry a permanent data defect infinitely.

Every consumer must define **which fields are mandatory for its own behavior**; "optional in the contract" does not mean "every consumer must succeed regardless of what is missing."

## 8. Compatibility When Adding Optional State Fields to an Event

A common scenario: the first version of `OrderStatusChanged` only had `eventId`, `orderId`, `currentStatus`, and `occurredAt`. Later the team wants to add `previousStatus` for observability, while older events still exist in the database/registry or in payloads from external systems.

~~~mermaid
flowchart LR
    V1["Event v1<br/>currentStatus"] --> D["Consumer reads event"]
    V2["Event v2<br/>currentStatus + previousStatus?"] --> D
    D --> C{"Has previousStatus?"}
    C -->|Yes| K["Use full state transition"]
    C -->|No| U["Mark unknown<br/>do not guess"]
~~~

A safe contract evolution workflow includes:

1. **Confirm the new field's semantics.** `previousStatus` means "status prior to the transition," not "latest status when the listener ran."
2. **Define the value when v1 data omits it.** A v2 consumer treats absence or `null` as **unknown**. Never fabricate historical data.
3. **Evaluate constructor/binary compatibility.** Adding a component to a Java `record` changes its canonical constructor, so producer/consumer code calling the old constructor may need updates or an overload/compatibility plan.
4. **Evaluate wire/storage compatibility.** If events are stored in the Event Publication Registry or externalized, test deserializing old records with the new version; adding a nullable field **does not guarantee** every backend serializer is automatically compatible.
5. **Deploy consumers that accept both old and new shapes before requiring producers to emit the new field** when multiple versions coexist or events are durably persisted.
6. **Test event round trips through your actual serializer**, using v1 payloads, v2 payloads, explicit nulls, invalid enum values, and missing required data.

| Contract Change | Risk | Commonly Appropriate Approach |
| --- | --- | --- |
| Adding a nullable supplementary field | Constructor changes; legacy events lack the field | Consumer has clear fallback; test serializer and callers |
| Changing an optional field to required | Legacy events may omit it | Version event, migrate/upcast, or retain v1 support |
| Changing the meaning of `null` | Consumers may misinterpret it | Avoid silent changes; publish a new version/event type |
| Renaming a field | Old records no longer match | Keep compatibility alias if library supports, or migrate |
| Renaming/removing an enum constant | Deserializing old events may fail | Versioning/mapping strategy; do not delete persisted values |
| Adding a new enum status | Old consumers do not recognize the status | Fallback policy, upgrade consumers, or version event |

For events in a module's **public API**, consider both the Java contract and durable data. Even though Spring Modulith runs inside a single JVM, unprocessed events can survive an application deployment and be recovered by new code.

## 9. Optional State Is Not Optional Event Delivery

These two concepts are independent:

- **Optional state field:** a valid event attribute that may be omitted by convention (e.g., `previousStatus`).
- **Reliable event delivery:** an emitted event must reach transactional listeners or leave a record for reprocessing on failure.

Spring Modulith's Event Publication Registry can record publication entries per transactional listener, track completion, and identify unprocessed publications. To achieve durability, configure an appropriate storage implementation (such as JDBC/JPA) along with the required transactions and database schema. Using `@ApplicationModuleListener` alone **does not automatically make every event durably persisted**.

Suppose `OrderStatusChanged` has `previousStatus = null`, and a listener sends an email but fails before the registry records completion. When the publication is replayed:

- The logical payload must still describe the same event: `eventId`, `orderId`, `currentStatus`, `previousStatus`, and `correlationId` must not be altered arbitrarily.
- `previousStatus` remains **unknown**; a retry does not mean the system suddenly knows missing historical data.
- The listener must be idempotent regarding its effects, e.g., a unique constraint when recording email-send status, or an idempotency key at the external service.
- Correlation ID helps tie initial delivery logs to retry logs; it is **not** a deduplication key for all events in the same workflow.
- Unrecoverable missing-data errors should not be retried indefinitely like transient network glitches. Classify, alert, and reconcile them.

The registry lowers the risk of losing publications, yet **does not guarantee exactly-once external side effects**. If an email succeeds but completion status fails to persist, the listener may be invoked again. Deduplication rules belong in the consuming module.

## 10. Testing Contracts and Optional Values

Testing only the "all fields populated" case is insufficient. When a field can be absent, verify **what is allowed**, **what is rejected**, and **what consumers may do when data is missing**.

| Scenario | Expected Outcome |
| --- | --- |
| Event with `currentStatus = CONFIRMED` and `previousStatus = CREATED` | Consumer understands the full state transition |
| Event with `currentStatus = CONFIRMED` and `previousStatus = null` | Valid event; consumer does not guess prior status |
| Event with `currentStatus = null` | Rejected by constructor/validation |
| Event with `previousStatus = currentStatus` | Reject "changed" event lacking an actual transition |
| `reasonCode` is an empty string | Rejected per contract |
| v1 JSON omits `previousStatus` | v2 consumer receives proper `unknown` semantics if serializer supports it |
| JSON has non-existent enum status | Compatibility error raised; never silently mapped to a valid status |
| Source transaction rolls back | After-commit listener must not execute as if committed |
| Retrying the same event after listener failure | Preserves `null` semantics and produces no duplicate effects |

### 10.1. Unit Testing Event Invariants

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.orders.OrderStatus;
import com.example.shop.orders.OrderStatusChanged;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderStatusChangedTest {

    @Test
    void allowsUnknownPreviousStatus() {
        OrderStatusChanged event = new OrderStatusChanged(
                UUID.randomUUID(),
                UUID.randomUUID(),
                UUID.randomUUID(),
                OrderStatus.CONFIRMED,
                null,
                null,
                Instant.parse("2026-01-10T08:30:00Z"));

        assertThat(event.currentStatus())
                .isEqualTo(OrderStatus.CONFIRMED);
        assertThat(event.hasKnownPreviousStatus()).isFalse();
    }

    @Test
    void rejectsMissingMandatoryCurrentStatus() {
        assertThatThrownBy(() -> new OrderStatusChanged(
                UUID.randomUUID(),
                UUID.randomUUID(),
                UUID.randomUUID(),
                null,
                null,
                null,
                Instant.now()))
                .isInstanceOf(NullPointerException.class)
                .hasMessageContaining("currentStatus");
    }
}
~~~

This is an in-memory contract unit test, not a serializer or transaction test. If using Jackson for JSON storage, write dedicated tests with your application's `ObjectMapper` and modules/configuration (especially for `Instant`, enums, Java records, and null/absent handling). If using another registry implementation, test with the exact persistence/recovery mechanism it uses.

### 10.2. Testing Spring Modulith and After-Commit Processing

Integration tests should cover:

1. Calling the publisher inside a transaction and committing; awaiting the async listener with a timeout and checking side effects.
2. Rolling back the publisher; verifying `AFTER_COMMIT` listeners do not run.
3. Publishing an event with `previousStatus = null` and valid `currentStatus`; verifying the consumer's fallback policy.
4. Failing a listener, verifying incomplete publication tracking and configured recovery; reprocessing the same event produces no duplicate notifications.
5. Using a persisted legacy-version payload, running the new version's deserialization and listener path.
6. Running `ApplicationModules.of(ShopApplication.class).verify()` to verify dependency boundaries; `notifications` imports only `orders`' public event API.

After-commit tests must **genuinely commit the source transaction**. A test wrapped in an auto-rolling-back transaction may not trigger default `@TransactionalEventListener` callbacks. With `@ApplicationModuleListener`, do not assert immediately after `publishEvent(...)` because the listener runs asynchronously.

## 11. Common Mistakes

**Making the new status optional in a "status changed" event.** If the new status is unknown, the event fails to assert what its name promises. Fix the event model or business workflow.

**Treating `null` as always representing a business status.** If `null` means "unknown" while `PENDING` is a real status, separate them explicitly.

**Using `Optional<T>` as a payload field without checking the serializer.** `Optional` fits internal query APIs, whereas persisting and deserializing records containing `Optional` depends on actual infrastructure and serializer modules.

**Applying arbitrary default values when legacy events omit a field.** `previousStatus = CREATED` can corrupt historical data. Use a fallback specified in the contract.

**Changing enums or field semantics without considering legacy publications.** Unprocessed events in the registry may fail deserialization after deploying a new version.

**Assuming events with `null` need retries.** An optional field permitted by the contract is **valid** data; missing required fields are typically permanent defects calling for alerts/reconciliation rather than endless retries.

**Using a single generic event with dozens of optional fields.** When combinations represent distinct business facts, splitting into dedicated events is clearer and safer.

**Using current data to infer past state.** When a listener runs late or retries, the order may have already moved to another status. Query current state only if business logic tolerates the time skew.

## 12. Hands-On Exercise: Order Status Contract with Optional Fields

Design module `orders` to emit `OrderStatusChanged`, module `notifications` to send confirmations when an order reaches `CONFIRMED`, and module `analytics` to use previous status for conversion-rate metrics.

Requirements:

1. Expose `OrderStatus` and `OrderStatusChanged` in `orders`' public API. Require `currentStatus`, `orderId`, `eventId`, `correlationId`, and `occurredAt`; allow `previousStatus` and `reasonCode` to be absent under clear conventions.
2. In the publisher, emit the event after applying a valid state transition inside a transaction; do not emit when the order is already in the target status.
3. Write a `notifications` listener using `@ApplicationModuleListener`. Send confirmation whenever `currentStatus = CONFIRMED`, regardless of whether `previousStatus` is known; implement idempotency.
4. Write an `analytics` consumer with an explicit "previous status unknown" branch: count events lacking sufficient data or route to reconciliation instead of defaulting to `CREATED`.
5. Create two JSON payloads representing v1 (new status only) and v2 (adding previous status); test deserializing into the v2 consumer using your configured serializer.
6. Test rollback, event replay, and simulated listener failure. Verify committed results, publications, logs, and final data.

**Self-Check Questions:**

- Why can `previousStatus` be optional in `OrderStatusChanged` while `currentStatus` cannot?
- Is a `null` field the same as a `PENDING` enum value? When should you introduce a new enum value?
- When a legacy event is retried after a version change, can you "fill in" its previous status from the current order record?
- Why are the Event Publication Registry and listener idempotency complementary mechanisms?

## 13. Conclusion

**Optional state is a contract-semantics decision**, not merely choosing `Optional` or allowing Java `null`. An event must still accurately describe a business fact when optional fields are absent. In `OrderStatusChanged`, the new status is mandatory; the prior status may be unknown, and consumers must handle it under agreed rules.

In Spring Modulith, this contract must also hold when listeners run after commit, when publications are durably persisted, during retries, and across application upgrades. Enforce strict checks on required fields, clearly document absent/null semantics, keep events immutable, handle delivery idempotently, and test against persisted payloads. These practices let modules evolve independently without corrupting data semantics as events cross business boundaries.

**Official Documentation for Further Reading:**

- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Jackson Annotations — JsonInclude](https://github.com/FasterXML/jackson-annotations/wiki/Jackson-Annotations)
