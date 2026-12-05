# Selecting events to externalize outside a module

Not every event published inside a Spring Modulith application needs to be emitted to a message broker. For example, when an order is accepted, `orders` may publish `OrderAccepted` so an out-of-process service can receive it and update reports. Yet when a user edits a draft, `OrderDraftEdited` may only serve internal cache or UI updates. If both are externalized without criteria, external systems will couple to unstable implementation details, receive too many messages, and risk accessing unnecessary data.

**Selecting events to externalize outside a module** is a decision about **integration contracts and publication boundaries**, not merely adding an annotation. In the **Externalization** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module, we must distinguish internal events from events meant for external systems, establish verifiable selection rules, and then use `ApplicationModules.verify()`, `@ApplicationModuleTest`, transaction/database/broker tests, and CI quality gates to catch regressions.

## 1. "Outside the module" has two different levels

An application module in Spring Modulith is usually part of the **same Java application**. Therefore, clearly separate:

1. **Events going from module A to module B within the same JVM:** A publishes a Spring application event; B can listen using `@EventListener`, `@TransactionalEventListener`, or an appropriate listener mechanism. This is **internal inter-module communication**.
2. **Events externalized out of the application:** Spring Modulith selects certain events to forward to Kafka, AMQP/RabbitMQ, JMS, or an external transport via an adapter and suitable configuration. This is a **contract with external systems**.

```mermaid
flowchart LR
    O["orders<br/>publish OrderAccepted"] --> E["Spring application event"]
    E --> I["Other module's listener<br/>within JVM"]
    E --> X["Externalization selector<br/>selects eligible events only"]
    X --> B["Broker / transport"]
    B --> C["External consumer"]
```

An event can be consumed by an internal listener **without** being externalized. An externalized event can also have internal listeners at the same time. Those two decisions are not mutually exclusive.

**Key takeaway:** having `ApplicationEventPublisher.publishEvent(event)` only confirms the application event was published inside the application under Spring semantics; it **does not prove** the adapter selected the event, the broker received the message, or the consumer processed it successfully.

## 2. Goals when selecting events for externalization

A well-curated set of published events should satisfy three principles:

- **Meaningful to external consumers:** expresses a business fact or public state that another system needs.
- **Sufficiently stable contract:** payload, event name, version, identifiers, and semantics change under a controlled process.
- **Safely operable:** permissions, minimal data, serialization, routing, reliability, duplicate handling, and testing are defined.

Conversely, events describing cache invalidation, bean lifecycles, temporary operations, or uncommitted state changes should typically **not be published externally** simply because they exist in the JVM.

| Selection question | If the answer is unclear |
| --- | --- |
| Who needs the event outside the application? | Do not externalize yet; identify the consumer or integration requirement |
| Does the event describe what already happened or a request to do something? | Rename/redesign the contract to match the exact semantics |
| Can the payload be explained without knowing internal entities? | Separate the integration payload from the internal model |
| Is the consumer allowed to receive this data? | Review security, PII, permissions, and retention |
| What if the event arrives late, duplicated, or out of order? | Design idempotency, ordering, and failure policy |
| Are there broker/contract tests for this event? | Insufficient evidence to treat the publication flow as complete |

Do not use "just publish everything and let consumers filter" as a default policy. Once an event leaves the application, even a seemingly minor field or topic can become a long-lived dependency for another system.

## 3. Classifying events before marking them for externalization

In an ordering flow, there can be many event types:

| Event | Meaning | Intended consumer | Illustrative decision |
| --- | --- | --- | --- |
| `OrderDraftEdited` | Draft modified before acceptance | Internal cache/read model | **Do not externalize** |
| `OrderValidationFailed` | An input validation check failed | Internal UI/logs | **Do not externalize** |
| `OrderAccepted` | Order was accepted under business rules | External analytics, fulfillment | **Can externalize** |
| `OrderEmailTemplateRebuilt` | Template rebuilt inside the application | Internal notification module | **Do not externalize** |
| `OrderCancelled` | Order was cancelled and state recorded | External fulfillment, reporting | **Can externalize** |
| `PaymentCardTokenRefreshed` | Token/card info updated | Payment component with dedicated privileges | **Do not broadcast broadly**; requires special security review |

The decisions above are only examples; **the meaning of the event name and the project's real consumers** determine the final outcome. `OrderAccepted` does not mean `OrderPaid` or `OrderShipped`: if a consumer needs proof that payment completed, do not misuse `OrderAccepted`.

Design documentation should distinguish:

**Domain event:** expresses a business event within a bounded context, usable by internal modules.

**Integration event:** expresses information that external parties are permitted to know, with a published schema and semantics. Sometimes one record can serve both roles, but when stability or security requirements differ, a separate integration payload should be built.

## 4. Architectural example: select `OrderAccepted`, not `OrderDraftEdited`

Illustrative structure:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderAccepted.java
│   ├── OrderCancelled.java
│   ├── package-info.java
│   └── internal
│       ├── OrderDraftEdited.java
│       ├── OrderService.java
│       └── OrderRepository.java
└── reporting
    └── internal
        └── OrderAcceptedListener.java
```

`orders` and `reporting` are application modules in the standard Spring Modulith layout. `OrderAccepted` resides in the public package of `orders` because `reporting`'s listener can use this type; `OrderDraftEdited` resides in `orders.internal` because it is not meant for outside the module.

Diagram showing one shared event and one unshared event:

```mermaid
flowchart LR
    S["OrderService"] --> A["OrderAccepted<br/>public event"]
    S --> D["OrderDraftEdited<br/>internal event"]
    A --> R["reporting listener<br/>same application"]
    A --> X["Externalization adapter"]
    X --> B["orders.accepted.v1<br/>broker"]
    D --> L["cache listener<br/>inside orders"]
```

We do not need a `KafkaTemplate` in `OrderService` to express this difference. Instead, **selection rules** decide which events are exported.

## 5. Approach 1: marking event types with `@Externalized`

Spring Modulith supports the `org.springframework.modulith.events.Externalized` annotation to mark events selected for externalization when the corresponding mechanism is configured.

Example published record:

```java
// com/example/shop/orders/OrderAccepted.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.accepted.v1")
public record OrderAccepted(
        UUID eventId,
        UUID orderId,
        String customerReference,
        long amountMinorUnits,
        String currency,
        Instant occurredAt
) {}
```

**Explanation of choices:**

- `@Externalized` expresses that **this event type is nominated for externalization**.
- `"orders.accepted.v1"` expresses the target destination/route in the example; the specific adapter decides how to interpret it as a topic, exchange, or destination.
- `eventId` is a fixed identifier for a business event, useful when consumers must prevent duplicate processing.
- `orderId` links to the aggregate; `customerReference` must be data-classified—do not assume it is harmless because it may link to an individual.
- `amountMinorUnits` and `currency` clarify monetary units; consumers do not have to guess whether `BigDecimal` is VND, USD, or cents.
- `occurredAt` is the business event timestamp, not necessarily the time the broker received the message.

**There is no automatic guarantee from the annotation alone.** The application still needs an appropriate externalization adapter, actual Spring event publication, transport configuration, destination, and serializer. The overall selection rules can also be altered by programmatic externalization configuration.

### Do not mark internal-only events

```java
// com/example/shop/orders/internal/OrderDraftEdited.java
package com.example.shop.orders.internal;

import java.util.UUID;

public record OrderDraftEdited(UUID orderId) {}
```

Do not put `@Externalized` on `OrderDraftEdited` under an **annotation opt-in** policy. However, if the project configures a programmatic selector that picks every event in package `orders`, inspect that selector; "missing the annotation" is **not always enough** to prove an event is not exported in all configurations.

### Why not use an entity as an event payload?

```java
// Anti-example: exposes implementation and unnecessary data
// @Externalized("orders.accepted.v1")
// public record OrderAccepted(OrderEntity entity) {}
```

A JPA entity may hold lazy proxies, relationships to other aggregates, and sensitive fields. Exporting an entity as an integration payload forces consumers to understand internal schemas. For a stable contract, publish only **the business values consumers actually need**.

## 6. Publishing events in business logic: selected and unselected

Selecting an event for externalization **does not replace publishing the event**. One service can publish multiple events:

```java
// com/example/shop/orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderAccepted;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {

    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    OrderService(
            OrderRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    UUID accept(String customerReference, long amountMinorUnits) {
        UUID orderId = UUID.randomUUID();
        repository.saveAccepted(orderId, customerReference, amountMinorUnits);

        // Intentional integration event:
        events.publishEvent(new OrderAccepted(
                UUID.randomUUID(),
                orderId,
                customerReference,
                amountMinorUnits,
                "USD",
                Instant.now()
        ));
        return orderId;
    }

    void editDraft(UUID orderId) {
        // This event is for internal handling only:
        events.publishEvent(new OrderDraftEdited(orderId));
    }
}
```

`OrderRepository` in the illustrative snippet is a hypothetical internal component with a `saveAccepted(...)` operation; a real implementation/repository is required to run a complete application. The `accept(...)` method must check all business preconditions before declaring the order accepted.

Calling `accept(...)` publishes an `OrderAccepted` in the JVM; calling `editDraft(...)` also publishes an `OrderDraftEdited` in the JVM. **Both are Spring events**, yet under the example's annotation opt-in rule, only `OrderAccepted` is marked for externalization.

For business logic inside a transaction, determine how the event/registry/adapter mechanism handles the commit phase. **Writing `repository.saveAccepted(...)` followed by `events.publishEvent(...)` does not by itself prove the broker only receives the event after the transaction commits successfully.**

## 7. Approach 2: centralized selection via programmatic configuration

Some projects prefer domain events not to know about the `@Externalized` marker, or want selection policy centralized in an integration infrastructure module. Spring Modulith provides programmatic externalization configuration (for example via `EventExternalizationConfiguration` in supported versions) to **select events, map payloads, and determine routing**.

The desired policy can be written as rules:

```text
SELECT:
  OrderAccepted          -> externalize
  OrderCancelled         -> externalize
  OrderDraftEdited       -> do not externalize
  OrderValidationFailed  -> do not externalize

MAP:
  selected event -> integration payload per published schema

ROUTE:
  OrderAccepted  -> orders.accepted.v1
  OrderCancelled -> orders.cancelled.v1
```

This is **policy-describing pseudocode**, not the API syntax of a specific version. In actual implementation, use the builder/selector/mapping/routing supported by the Spring Modulith version in use and verify how the adapter interprets destinations.

If using centralized selection configuration:

- Specify an explicit **allowlist**; avoid overly broad rules such as "every event in `orders`."
- Place the policy in one easily reviewable location rather than scattering it across arbitrary configuration classes.
- Check the impact when adding a new event type: by default it should **not be auto-exported** without a publication decision.
- Verify schema, routing, and corresponding authorization after every policy change.
- Write tests verifying both **selected events** and **excluded events**, not just the happy path.

**Choose one clear policy source.** If you both annotate with `@Externalized` and add programmatic selection configuration, understand the combination/override behavior for your version. Do not conclude from a single annotation that the final externalized set stays unchanged.

## 8. When to use annotations vs. centralized configuration?

| Criterion | `@Externalized` on the event type | Programmatic selector |
| --- | --- | --- |
| Where the decision is expressed | Directly on the event class/record | In integration configuration |
| Readability when inspecting an event | High: seeing the type shows publishing intent | Requires checking centralized policy |
| Decoupling domain from externalization tech | Marker lives on the event type | Can keep event types more neutral |
| Complex conditional selection policies | Usually less flexible | Can fit well when filtering/mapping/routing is needed |
| Risk | Developer adds annotation by mistake or skips review | Overly broad rule accidentally exports new events |
| Required testing | Marker + broker selection/contract tests | Policy tests + broker selection/contract tests |

There is no single optimal choice for every project. With few published events, annotations can be transparent; with many event types, multiple transports, and frequently changing policies, centralized configuration may be easier to govern.

**Do not design two competing policy sources** without a clear precedence rule and tests.

## 9. Should domain events and integration events be separated?

An internal domain event sometimes contains details that must not be emitted externally:

```java
// com/example/shop/orders/internal/OrderAcceptedInternally.java
package com.example.shop.orders.internal;

import java.util.UUID;

record OrderAcceptedInternally(
        UUID orderId,
        String internalRiskCategory,
        String customerEmail
) {}
```

The fields `internalRiskCategory` and `customerEmail` may serve only internal tasks and carry security constraints. You should not slap `@Externalized` onto this event just because analytics needs to know about new orders.

Instead, publish a separate integration event:

```java
// com/example/shop/orders/OrderAccepted.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.accepted.v1")
public record OrderAccepted(
        UUID eventId,
        UUID orderId,
        long amountMinorUnits,
        String currency,
        Instant occurredAt
) {}
```

This is a **contract variant** compared to `OrderAccepted` in section 5, illustrating data minimization; in real source code choose **one final definition**, do not create two records with the same name in the same package.

The module owning orders transforms the data **within its own boundaries** before externalization. Mapping can happen during business handling or via an adapter layer with well-defined transaction/phase behavior; do not assume post-commit mapping has the same atomicity guarantees as the order-saving transaction.

### Avoid emitting two events describing the same fact without distinction

If the application publishes `OrderAcceptedInternally` and `OrderAccepted`, document clearly:

- Which is the internal event and which is the integration event?
- How are `eventId`/correlation linked?
- On retry, is a new integration event generated or is the identifier preserved?
- Who owns the mapping rules and schema versions?
- When modifying the domain object, does it alter the integration contract?

Separating payloads is useful when requirements diverge, but also adds a mapping step that must be tested.

## 10. Naming events after facts that occurred

Consumers outside the application often see only the event name and payload. Therefore, the name must reflect the committed state accurately:

| Name | Common interpretation | Considerations |
| --- | --- | --- |
| `OrderSubmitted` | An order placement request was submitted | Does not mean accepted/paid yet |
| `OrderAccepted` | The order was accepted | Does not imply goods were shipped |
| `OrderPaymentAuthorized` | Payment authorization step succeeded | Does not imply captured or settled |
| `OrderCancelled` | Order was cancelled per rules | Effective timestamp must be defined |
| `ReserveStockRequested` | Request to reserve stock | A command/intention, not a successful reservation result |
| `StockReserved` | Stock reservation confirmed | Needs real transaction/reservation backing |

A "request event" can be used in message-driven systems, but should be named differently from a **result event**. If consumers make decisions based on a completed state, do not externalize an event published before the real outcome is confirmed.

Decisions **not to externalize** should also be documented: it is not simply that an event lacks an annotation because nobody needs it; it may intentionally belong to UI, security, or internal transaction lifecycles.

## 11. Privacy and data minimization are mandatory gates

An event emitted to a broker can be read by multiple consumers, retained longer, replicated across data regions, and written to logs. Therefore, security checks must happen **before** adding an event to the externalized list:

- **PII:** emails, names, addresses, phone numbers, customer IDs linkable to a real person.
- **Secrets:** access tokens, sensitive payment data, secrets, API keys must never enter broadly published events.
- **Authorization:** which topics can the producer publish to, which consumers can subscribe, and what data do they actually need?
- **Retention:** how long does the broker retain events, and are deletion or data residency rules required?
- **Schema and logs:** could serializers or logging frameworks accidentally log the full payload?

An `OrderAccepted` event for analytics may only need `orderId`, `amountMinorUnits`, `currency`, `occurredAt`. A fulfillment consumer may need the shipping address, yet should usually receive it through a **separate contract/permission** instead of adding the address to an event readable by every subscriber.

Therefore, **event selection decisions and payload field decisions must be reviewed together**.

## 12. Routing and adapters: selecting the event is not enough

Once an event type is selected, the adapter must route it to the right destination:

```text
OrderAccepted
  -> externalization selection: YES
  -> route: orders.accepted.v1
  -> serialize
  -> Kafka topic / AMQP route / JMS destination
  -> broker acknowledgement
  -> consumer handling (separate milestone)
```

`@Externalized("orders.accepted.v1")` expresses the example's target, yet **Kafka topic**, **AMQP exchange/routing key**, and **JMS destination** are not the same concept. Route names in annotations or configuration must be interpreted according to the adapter/version in use.

Example adapter dependencies might include `spring-modulith-events-kafka` or `spring-modulith-events-amqp`, but you must verify the actual version/starters and the project's broker/serializer configuration. Adding the annotation **does not** automatically install the transport, create topics, grant permissions, or set up consumers.

### Keys and ordering

If consumers need ordering preserved for events belonging to **the same order**, you can choose a routing/message key based on `orderId`. Yet a partition key only supports part of an ordering strategy; you must also consider partition count, producers, retry configuration, and how consumers process messages. Do not infer global ordering or exactly-once from a route name alone.

## 13. Selecting by **event type** or by **individual instance**?

Putting `@Externalized` on the `OrderAccepted` record declares that **this event type can be externalized**. Some programmatic policies can select events based on other conditions, depending on APIs and versions. However, putting per-instance data-value filtering inside the externalization path can introduce ambiguity:

```text
Example risky policy:
  OrderAccepted (regular order) -> send to analytics
  OrderAccepted (VIP order)     -> do not send to analytics
```

If receivers expect every `OrderAccepted`, a "send only some instances" policy will leave analytics missing data with no obvious signal. If two different contracts are needed, consider **distinct event types**, separate topic permissions, or predefined data contracts.

If business logic truly requires conditional filtering, you must:

1. Clearly document the **filter criteria** and policy owner.
2. Ensure criteria do not depend on an unstable field or sensitive data that should not be read at the integration layer.
3. Have tests for **both branches** and observability metrics explaining why an event was excluded.
4. Review consistency when rules change across versions and environments.

Do not use conditional filtering to silently drop adapter failures. **"Not selected"** and **"selected but failed to send"** must be two distinct operational states.

## 14. Transactions: selecting the right event but sending at the wrong time is still dangerous

Suppose `OrderAccepted` is marked for externalization, yet the service publishes it **before writing to the database succeeds**. The broker might receive an event about an order that does not exist if the transaction rolls back.

A flow with strong consistency requirements is often described as:

```mermaid
flowchart TD
    A["Begin order placement transaction"]
    B["Validation + save Order"]
    C["Publish OrderAccepted inside app"]
    D{"Transaction commit?"}
    E["Publication eligible<br/>per configured mechanism"]
    F["Do not externalize false success fact"]
    G["Adapter sends to broker"]
    A --> B --> C --> D
    D -->|Yes| E --> G
    D -->|Rollback| F
```

This diagram shows the **target behavior**, not a guarantee for every configuration. With Spring Modulith, the event publication/registry mechanism and a properly configured adapter can support tracking publications and transaction-related handling; however, you cannot assume every `@Externalized` automatically has durable storage or self-recovery.

In particular, distinguish:

1. **Domain transaction commit**.
2. **Broker publication acknowledgment**.
3. **Consumer processing completion**.

These three milestones do not automatically coincide. If the broker acknowledges, yet the application fails before marking the publication complete, a recovery pass can **resend** the event. That is why a stable `eventId` and an idempotent consumer are needed.

## 15. Defining allowed events as a versioned contract

Once `OrderAccepted` is externalized, it is no longer just an internal Java class. The following elements become the contract:

| Contract part | Example | What policy is needed? |
| --- | --- | --- |
| Event name | `OrderAccepted` | Unambiguous semantics |
| Destination | `orders.accepted.v1` | Route/version and access permissions |
| Event ID | UUID `eventId` | Stable across retries |
| Aggregate ID | UUID `orderId` | Type/format/semantics |
| Payload | `amountMinorUnits`, `currency` | Schema and data minimization |
| Time | `occurredAt` | Time zone, unit, and timestamp meaning |
| Compatibility | v1, v2 | Which changes are compatible |
| Ownership | `orders` | Who approves changes |

Illustrative JSON payload example only:

```json
{
  "eventId": "c61c8d20-a2a8-4f65-96f4-2e190b7e2cb7",
  "orderId": "cc3adb5f-e0eb-43a2-a6f4-a8e2a48d626d",
  "customerReference": "C-001",
  "amountMinorUnits": 2999,
  "currency": "USD",
  "occurredAt": "2026-11-26T02:00:00Z"
}
```

This is **not a guarantee that the real serializer emits this exact JSON**. Adapters/serializers may use headers, type metadata, or different schemas. Integration tests must match the actual representation against the consumer contract.

**Adding an optional field** is usually easier to keep compatible than **renaming/removing a required field**, though you must verify schema policies and real consumers. For incompatible changes, consider emitting `OrderAcceptedV2` or a new destination/schema version with a migration plan.

## 16. Two-layer testing: published events and selected events

### 16.1. Unit tests for annotation-based selection intent

For the opt-in policy example:

```java
// src/test/java/com/example/shop/orders/ExternalizationSelectionTests.java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.example.shop.orders.internal.OrderDraftEdited;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.events.Externalized;

class ExternalizationSelectionTests {

    @Test
    void onlyApprovedEventTypeHasExternalizedMarker() {
        assertTrue(OrderAccepted.class.isAnnotationPresent(Externalized.class));
        assertFalse(OrderDraftEdited.class.isAnnotationPresent(Externalized.class));
    }
}
```

For this test example to compile across packages, `OrderDraftEdited` must have appropriate Java visibility or the test must reside in the same `orders.internal` package. **In the illustrative structure above, `OrderDraftEdited` was declared `public` so it can be imported by tests**; Java `public` visibility does not automatically expose it as a Spring Modulith API to other modules.

This test only verifies **the marker on the class**; it does not prove programmatic externalization configuration, serialization, or the broker works. For a centralized policy, replace it with tests for the **actual selector** and all branches of its rules.

### 16.2. `@ApplicationModuleTest` and `PublishedEvents`

Test that business logic actually publishes the required events:

```java
// src/test/java/com/example/shop/orders/internal/OrdersEventsTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderAccepted;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersEventsTests {

    @Autowired
    OrderService service;

    @Test
    void acceptingOrderPublishesIntegrationCandidate(PublishedEvents events) {
        service.accept("C-001", 2999L);
        assertThat(events.ofType(OrderAccepted.class)).hasSize(1);
    }
}
```

This test requires `OrderRepository`, entities/fixtures, and an appropriate Spring context. `PublishedEvents` lets you observe events published **inside the application**; it is **not a Kafka message counter** and is insufficient to conclude an event was successfully externalized.

## 17. Testing **unselected events** is just as important as testing selected ones

Testing only that `OrderAccepted` appears on `orders.accepted.v1` is not enough: an overly broad selector might simultaneously export `OrderDraftEdited` and other internal events.

Test cases should include:

| Case | Input | Expected outcome |
| --- | --- | --- |
| Allowed event | Publish `OrderAccepted` and commit per policy | Adapter sends payload to the specified destination |
| Disallowed event | Publish `OrderDraftEdited` | No external publication created from this event |
| Unapproved event from another module | Publish an internal event of `inventory` | Not exported due to an overly broad selector |
| Rollback | Publish `OrderAccepted` in a rolled-back transaction | No false success publication under the chosen contract |
| Serialization error | Selected event with invalid payload | Error observed, not silently marked complete |
| Retry | Broker receives, then publisher crashes before marking complete | Can resend, `eventId` preserved |
| New event version | `OrderAcceptedV2` | Only sent if v2 policy/schema/route is approved |

**Negative tests must be designed to avoid flakiness.** Polling a topic for a few milliseconds and concluding "no event" is not reliable enough, especially with asynchronous flows. Combine selector/registry tests confirming the excluded event is rejected at the source with integration tests observing the transport over a reasonable window on an isolated test broker.

If the framework/adapter provides an observation point for selection, prefer checking that **no corresponding publication record exists** for the excluded event rather than relying solely on a consumer not reading a message. Actual observation mechanisms depend on the transport and Spring Modulith version used.

## 18. Integration testing confirms events actually reach the broker

To prove a selected event can be sent externally, use a real or test broker such as Kafka/RabbitMQ Testcontainers along with the real adapter and serializer:

```text
given:
  Spring Modulith externalization adapter is enabled
  test broker and topic / destination are provisioned
  OrderAccepted is in the allowlist
  OrderDraftEdited is excluded from the allowlist

when:
  create a valid order, transaction commits

then:
  test consumer reads the message on orders.accepted.v1
  eventId, orderId, amountMinorUnits, currency are correct
  schema/headers/key match the contract

and:
  after editing a draft, no external publication occurs
  for OrderDraftEdited per selection policy
```

Do not write a test assumed to be completely adapter-independent. Kafka requires specifying key/partition, test consumer group, and offset; RabbitMQ requires exchange/binding/queue; JMS requires destination and provider. **Merely adding `@Externalized` in source code does not automatically configure the entire transport.**

Integration tests should also cover temporary broker outages, insufficient destination permissions, and failures/retries with the Event Publication Registry **if the application configures durable publication persistence and recovery**.

## 19. Selecting the right events still requires preserving Java module boundaries

Externalizing `orders.OrderAccepted` to an out-of-JVM analytics service does not mean other modules inside the JVM may freely use `orders` internal classes.

Example listener in `reporting`:

```java
// com/example/shop/reporting/internal/OrderAcceptedListener.java
package com.example.shop.reporting.internal;

import com.example.shop.orders.OrderAccepted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderAcceptedListener {
    @EventListener
    void on(OrderAccepted event) {
        // Update internal reports per public event contract.
    }
}
```

The listener has a parameter of type `OrderAccepted` from `orders`, creating a type dependency edge **`reporting → orders`**. This is an internal relationship verifiable by Spring Modulith. It is not an edge from the out-of-JVM analytics service, since the external service is not inside the same application-module graph.

To verify structure:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {
    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks applicable structural rules, including dependency cycles, API/named interface access, and `allowedDependencies` if declared. It **does not automatically evaluate** whether an out-of-JVM consumer may read a destination, whether event schemas are compatible, or whether routing is accurate.

**Also do not confuse "event is externalized" with "the dependency cycle disappeared."** If `orders` uses a `reporting` type while `reporting` listens to `orders.OrderAccepted`, the two modules can still form a cycle even though the event is being sent to a broker.

## 20. CI quality gate for event selection policy

A meaningful pipeline must protect both **the list of allowed events** and **the actual path through the broker**:

```text
Pull request
  |
  v
Compile + unit tests
  |
  v
ModularityTests -> ApplicationModules.verify()
  |
  v
Selection policy tests
  |-- approved event types correct?
  |-- internal event types excluded?
  '-- no overly broad auto-select rules?
  |
  v
@ApplicationModuleTest + PublishedEvents
  '-- business logic publishes the right events?
  |
  v
Schema/serialization contract tests
  '-- payload/version compatible?
  |
  v
Broker integration tests
  |-- right destination/key/payload selected?
  |-- no events outside allowlist emitted?
  '-- failure/retry/duplicate handled per design?
  |
  v
Merge when required gates PASS
```

**Include selection policy in code reviews:** every newly externalized event needs an owner, rationale, consumers, destination, payload, data classification, version, and tests. Adding an annotation to a record can alter what external systems can access, so it should not be treated as a trivial change needing no review.

CI must **actually run** these tests; an `ApplicationModules.verify()` test that is written but skipped by `skipTests` or filtered out of the job provides no quality gate.

## 21. Decision workflow before letting an event leave the module

Suppose a team receives the requirement: "Analytics needs to know when an order is accepted."

1. **Identify receiver and purpose:** analytics needs accepted status, not draft-edit events.
2. **Lock down the business fact:** `OrderAccepted` is only published after proper validation and persistence; do not confuse with `OrderSubmitted`.
3. **Choose the owner:** the `orders` module publishes the integration event; external adapters must not infer business state from the database.
4. **Design minimal payload:** `eventId`, `orderId`, amount/currency, timestamp; review `customerReference`/PII.
5. **Choose policy mechanism:** mark with `@Externalized` or a centralized selector with a strict allowlist.
6. **Design routing/versioning:** `orders.accepted.v1`, clear schema and subscribe permissions.
7. **Ensure transaction/delivery per risk level:** publication registry/recovery if needed, idempotent consumer.
8. **Write positive and negative tests:** selected events send properly; internal events do not reach the broker.
9. **Run module verification, integration/contract tests, and CI quality gates** before deployment.
10. **Monitor production:** incomplete publications, broker errors, consumer lag, schema mismatches, and duplicate counts.

When stopping externalization of a previously published event, a **deprecation process** is also needed. Removing `@Externalized` or changing a selector can cut off data to consumers without causing any compiler error on the producer. Notify consumers, check active subscribers, and roll out replacements/new versions according to plan.

## 22. Self-check exercises

### Exercise 1 — Is an internal module event an externalized event?

`orders` publishes `OrderDraftEdited`. `reporting` in the same JVM has an `@EventListener` for this type; there is no `@Externalized` and the selector only selects `OrderAccepted`.

**Question:** Must `OrderDraftEdited` go to Kafka?

**Answer:** **No.** An event can be received by another module in the same application without being selected to go to a broker. Distinguish intra-JVM communication from externalization.

### Exercise 2 — Is a marker on the event enough to confirm delivery?

`OrderAccepted` carries `@Externalized("orders.accepted.v1")`; the application lacks a transport adapter and the topic has not been provisioned.

**Question:** Can we assert the broker received the event?

**Answer:** **No.** The marker expresses selection intent; an adapter, configuration, broker, and real transport tests are still required.

### Exercise 3 — An overly broad selector

A team uses a policy "externalize every event in package `orders`" and later adds `OrderValidationFailed` containing customer email.

**Question:** What is the risk and how to fix it?

**Answer:** The new event may automatically be exported externally, leaking data and expanding unapproved contracts. Use an explicit event-type allowlist, add negative tests, and review privacy/payloads.

### Exercise 4 — Domain event and integration event

`OrderAcceptedInternally` contains `internalRiskCategory` and `customerEmail`. Analytics only needs the total amount of accepted orders.

**Question:** Should the internal event be externalized directly?

**Answer:** Usually **no**. Publish a minimal integration payload such as `orderId`, amount/currency, and `occurredAt`, drop fields unnecessary for consumers, version the schema, and test the mapping.

### Exercise 5 — Selected but failed to send

`OrderAccepted` is selected for externalization, but the broker is temporarily down. `OrderDraftEdited` is not selected.

**Question:** Do the two situations have the same status?

**Answer:** **No.** `OrderAccepted` has a publication that must be handled per failure/recovery policy; `OrderDraftEdited` is rejected immediately by the selection policy and must not create an external publication. Monitoring and tests must distinguish both states.

### Exercise 6 — Resending the same event

An `OrderAccepted` is received by the broker, but the application crashes before updating publication status. Recovery resends the same event.

**Question:** What should the consumer rely on to avoid recording revenue twice?

**Answer:** Rely on the stable `eventId` of the same event, combined with a unique constraint/transaction or an appropriate idempotency mechanism. Do not assume Event Publication Registry creates end-to-end exactly-once.

### Exercise 7 — Testing `PublishedEvents`

`@ApplicationModuleTest` confirms there is one `OrderAccepted` in `PublishedEvents`.

**Question:** Does that prove the message is on `orders.accepted.v1`?

**Answer:** **Not yet.** It confirms the Spring event was published within test scope. Selection policy tests and broker integration tests are needed to prove externalization, routing, schema, and actual sending/receiving.

### Exercise 8 — Removing an annotation while consumers still rely on it

A developer removes `@Externalized` from `OrderAccepted` because an internal screen no longer needs it, while an out-of-application reconciliation service still subscribes to `orders.accepted.v1`.

**Question:** Is this a safe internal refactoring?

**Answer:** **No.** Changing selection can break an out-of-JVM contract. Consult the event catalog, verify consumers, follow a deprecation/replacement process, and run contract tests.

## 23. Summary

**Selecting events to externalize outside a module** means building an **integration contract allowlist**: events must be meaningful to consumers, published by the owning module, have minimal and stable payloads, clear schemas/versions, plus matching security, transaction, and operational requirements. `@Externalized` expresses selection right on the event type; programmatic externalization configuration is an alternative for managing policies centrally.

A Spring event being published or received by another module's listener **does not mean** it is externalized to a broker. Conversely, being selected for externalization does not guarantee serialization, routing, broker ack, or consumer processing. Therefore, test **both selected events and excluded events**, combining transaction, broker, and consumer contract tests.

In `SPRING_MODULITH_VERIFICATION_TESTING`, use **`ApplicationModules.verify()`** to preserve Java boundaries, **`@ApplicationModuleTest`/`PublishedEvents`** to confirm business events, **selection/contract/broker integration tests** to govern external publication, and **CI quality gates** to prevent internal events from leaking or integration events from breaking unnoticed.

## References

- [Spring Modulith — Application Events & Event Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/)
