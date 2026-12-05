# Event externalization in Spring Modulith

**Event externalization** is the act of sending an event published **inside an application** out to an **out-of-process** communication infrastructure, such as Kafka, RabbitMQ/AMQP, or another suitable messaging system. In Spring Modulith, the application can publish a Spring application event as part of its business logic, then let the externalization mechanism select which events need to be emitted externally. The event-publishing module does not necessarily have to call a Kafka producer directly or know about every system that will receive the message.

For example, after `orders` records an order, it publishes `OrderPlaced`. Inside the application, other modules can listen to this event; at the same time, an externalization adapter can forward it to the `orders.placed` topic so the analytics service receives it. The important thing is to **distinguish between the event having been published in the JVM, the message having been acknowledged by the broker, and the data having been successfully processed by the consumer** — these are three different milestones.

This lesson belongs to the **Externalization** chapter in the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module aims at verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, testing events, databases, and integrations, and then using CI quality gates to prevent invalid dependencies and regressions. In this lesson, we learn **design**, **configuration**, **testing**, and **operations** of event externalization, not just adding an annotation.

## 1. How do internal events and externalized events differ?

An **internal application event** is typically published using `ApplicationEventPublisher`:

```java
events.publishEvent(new OrderPlaced(...));
```

It can be handled by Spring listeners within the same application. Calling `publishEvent(...)` **does not automatically mean** sending a message to Kafka or RabbitMQ. To emit an event to a broker, there must be **an event selection mechanism, an externalization adapter, transport configuration, and corresponding receiving infrastructure**.

| Aspect | Internal application event | Externalized event |
| --- | --- | --- |
| Primary scope | Within the application/Spring context | Crossing process boundaries to a broker/external system |
| Does the publisher know specific consumers? | Not necessarily | Not necessarily |
| Data type | Java object/event class | Payload mapped/serialized for the transport |
| Communication constraints | Spring event listeners and application transactions | Also destination, serializer, schema, ack/retry, consumer contract |
| Success milestones to distinguish | Listener has handled/is handling in the JVM | Broker has received; consumer has processed is a different milestone |
| Appropriate testing | `PublishedEvents`, `@ApplicationModuleTest` | Integration tests with adapter, broker, payload, retry, and consumer |

Not every domain event needs to be externalized. An internal event used for caching, validation, or local state updates may have no meaning to external systems; emitting it to a broker accidentally turns an internal detail into a public contract that is hard to change.

## 2. Context: from the `orders` module to the analytics system

Suppose a modular monolith has:

- `orders` owns order placement and publishes `OrderPlaced`.
- `inventory` manages stock.
- `payments` handles payments.
- An **external analytics service** wants to record successful orders via a broker.

Conceptual model:

```mermaid
flowchart LR
    O["orders module<br/>ApplicationEventPublisher"] --> E["Spring application event<br/>OrderPlaced"]
    E --> L["Internal listener<br/>(if any)"]
    E --> X["Spring Modulith<br/>Event Externalization"]
    X --> B["Broker<br/>orders.placed"]
    B --> A["Analytics service<br/>external consumer"]
```

The path from `orders` to the broker does not need to place `KafkaTemplate` or `RabbitTemplate` directly inside `OrderPlacementService`. Instead, the event is selected for externalization at the integration boundary. Separating layers allows changing the transport or destination without turning a business service into a place that manages broker details.

**But note:** the adapter and serializer libraries are still technical components configured in the application. "Not calling Kafka directly" **does not mean the system no longer depends on Kafka at the deployment level**.

## 3. Designing events for integration

An event that can be externalized should represent **a business fact that has already occurred** and have sufficiently stable content for consumers. For example:

```java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.placed")
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String customerId,
        BigDecimal totalAmount,
        Instant occurredAt
) {}
```

The fields serve different roles:

| Field | Meaning |
| --- | --- |
| `eventId` | Unique identifier for a business event, helping consumers detect duplicate deliveries |
| `orderId` | Identifier of the aggregate that produced the event |
| `customerId` | Business reference; does not necessarily expose all customer data |
| `totalAmount` | Value needed per the integration contract; real business logic should clearly specify currency |
| `occurredAt` | Timestamp when the event occurred according to the publishing system |

`@Externalized` is the marker Spring Modulith uses to **select the event type to be emitted externally** when the corresponding externalization mechanism is configured. The value `"orders.placed"` here expresses the **routing target** for the example; the final mapping to a topic, exchange, queue, or route still depends on the adapter and configuration.

**The annotation does not automatically create a broker, topic, consumer, or delivery guarantee.** Nor does it publish the event by itself: business code must still call `ApplicationEventPublisher.publishEvent(...)` or an appropriate Spring event publishing mechanism.

### Why should JPA entities not be put into events?

You should not emit:

```java
// Example unsuitable as a public integration contract:
// public record OrderPlaced(OrderEntity order) {}
```

`OrderEntity` can contain JPA proxies, lazy relationships, sensitive fields, or schema details. Consumers outside the application should not be forced to understand the internal implementation of `orders`. A dedicated DTO/record with stable values is clearer and easier to version.

If the event name is shared with multiple consumers outside the JVM, treat its payload as a **public integration contract**: arbitrary changes can cause failures even when Java unit tests remain green.

## 4. Publishing the event at the right business point

The `OrderPlaced` event should only appear after the order reaches the state that the event name promises. Illustrative example:

```java
// com/example/shop/orders/internal/PlaceOrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    PlaceOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID place(String customerId, BigDecimal amount) {
        UUID orderId = UUID.randomUUID();

        // Internal repository/aggregate must save the order successfully,
        // enforcing proper validation and business rules.
        orders.save(new Order(orderId, customerId, amount));

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                customerId,
                amount,
                Instant.now()
        ));
        return orderId;
    }
}
```

The code snippet assumes an internal `OrderRepository` and `Order` owned by `orders`; this is an illustrative snippet to focus on **when the event is published**, not a complete project with runnable entities/repositories.

`@Transactional` creates a transaction boundary for the order-saving operation. However, **the order of the two statements in the method does not by itself prove that the broker only receives the event after the database commits successfully**. That depends on the externalization/transaction-bound publication mechanism and how transaction management is configured. If you publish directly to the broker inside the transaction without proper coordination, you can end up with "the broker has the event, but the database rolled back."

A design must state clearly: **does the event reflect committed state**, or does it indicate "requested" while work is still being processed? Name events like `OrderPlaced`, `OrderSubmitted`, `OrderPaymentAuthorized` consistently with the actual business fact.

## 5. Components required for externalization to work

An example using Kafka typically requires these groups of components:

1. **Spring Modulith core** to recognize modules, events, and provide architectural support.
2. **An externalization library matching the transport**, such as Spring Modulith's Kafka integration; other transports use corresponding adapters.
3. **A messaging system** provisioned and accessible.
4. **Configuration for connection, destination, serializer**, and operational options.
5. **An event publication state persistence mechanism** if the application requires recovery after failures.

Examples of common adapter artifact names:

| Transport | Spring Modulith integration module | What to check at deployment |
| --- | --- | --- |
| Apache Kafka | `spring-modulith-events-kafka` | Topic, key/partition, serializer, broker ack, security |
| RabbitMQ/AMQP | `spring-modulith-events-amqp` | Exchange, routing key, binding, publisher confirm, retry |
| JMS | `spring-modulith-events-jms` | Destination, JMS provider, message conversion, and transaction |
| Spring Messaging | `spring-modulith-events-messaging` | Configured channel/adapter and delivery semantics of the underlying transport |

Artifacts and adapter choices must be cross-checked against **the Spring Modulith version the project uses**. Do not copy a dependency from another release without aligning the compatible BOM/starter and Spring Boot versions.

In a Kafka example, the Spring Boot property might be:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
```

This is only an **illustrative connection configuration**, not enough to prove externalization works. The broker must exist, the `orders.placed` topic must exist per provisioning policy, and the adapter/serializer must be properly configured. In production environments, connection details, TLS, SASL/credentials, quotas, and topic creation mechanisms must be governed independently.

> **Do not confuse the two responsibilities:** `@Externalized` decides **which event types will be externalized**, while the adapter and transport configuration decide **where and how they are sent**.

## 6. Selecting events to externalize: intentional by default

Not every internal event should go external:

```java
// Event intended only for in-application handling:
public record InventoryCacheInvalidated(String sku) {}

// Business event with an external contract:
@Externalized("orders.placed")
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String customerId,
        BigDecimal totalAmount,
        Instant occurredAt
) {}
```

In the example, `InventoryCacheInvalidated` is **not annotated with `@Externalized`**. That helps distinguish publishing scope via annotation usage. If the application also configures externalization selection **programmatically**, you must inspect the entire actual selection rules rather than only searching for annotations in source code.

Spring Modulith also supports configuring externalization programmatically to select event types and adjust routes/mappings depending on the version. When only a few integration events are needed, annotations on the events are usually easy to review. When you want to decouple externalization policy from domain types, centralized configuration may be more appropriate.

The principle to keep: **deciding which events are published is a contract change**, which must be reviewed and tested. Do not let a broad package scan or uncontrolled selection configuration expose all internal events.

## 7. Routing: which destination does an event go to?

`@Externalized("orders.placed")` indicates the intent to send `OrderPlaced` to an integration target named `orders.placed`. However, transports interpret *destination* differently:

| Transport | Commonly used concepts | Key points to understand |
| --- | --- | --- |
| Kafka | Topic and message key | Topic determines where the stream is stored; key can affect partition and per-key ordering |
| AMQP/RabbitMQ | Exchange and routing key | Exchange uses bindings/routing to forward to queues; do not equate an exchange with a queue |
| JMS | Queue or topic | Protocol/provider determines semantics, ack, and transaction |

With Kafka, if consumers need to preserve ordering of events for **the same order**, you can design the key based on `orderId`. That helps choose a consistent partition under suitable topology conditions, but **does not guarantee global ordering across all orders** or that the consumer processes exactly once.

Spring Modulith versions provide mechanisms to configure routes and routing keys, either via the annotation value or centralized externalization configuration. Exact syntax and how it maps to message headers/keys depend on the adapter, so you must check the documentation of the version in use and verify with integration tests. **Do not assume a route string automatically becomes a Kafka message key** just because it contains an ID.

If you later switch from Kafka to AMQP, keeping the name `orders.placed` in domain code is **not enough** to guarantee equivalent topology: you must design exchanges, routing, bindings, consumers, and delivery semantics for the new transport.

## 8. Serializing events and designing payload contracts

A Java record in the JVM needs to be converted into a representation understood by external consumers, usually JSON or a schema-based format (Avro/Protobuf...). Whether the serializer is provided by the adapter or configured separately, the designer must answer:

- **Which fields are required?** Can new fields be added?
- **Time format:** is `occurredAt` in UTC/ISO-8601 or epoch?
- **Currency unit:** does `totalAmount` come with `currency`? Should minor units be used?
- **ID:** how is `UUID` serialized as a string, and how does the consumer parse it?
- **Versioning:** how do event types and payloads evolve so older consumers do not break?
- **Security:** does the event contain PII, tokens, or data beyond what the consumer needs?

Illustrative JSON example of a serialized event:

```json
{
  "eventId": "84bf7b6d-301d-4a6a-a2ef-9d8f2040e223",
  "orderId": "332efb42-e356-4bb4-b5e0-d6a2e5fd0aa9",
  "customerId": "C-001",
  "totalAmount": 250.00,
  "occurredAt": "2026-11-26T02:00:00Z"
}
```

This is a **sample representation**, not a guarantee that every default adapter sends this exact JSON structure or automatically adds all headers/schemas/versions. Final serialization must be tested with the real adapter.

### Versioning

If you change `totalAmount` to `amountMinorUnits` or remove `customerId`, older consumers may fail to read it. Common ways to manage changes include **adding backward-compatible fields**, **defining versioned schemas**, or **publishing a new event type** for incompatible changes.

Once an event leaves the application, the Java class `OrderPlaced` becomes the source of an **inter-system contract**; renaming a field is no longer a purely internal refactoring. Maintain schema/contract tests and a deprecation policy with sufficient lead time for consumers.

## 9. Three delivery milestones that must be kept separate

Along an event externalization path, there are at least three distinct points in time:

```mermaid
flowchart TD
    D["1. Domain transaction<br/>order is committed"]
    P["2. Externalization<br/>broker accepts the message"]
    C["3. Consumer<br/>processes side effect successfully"]
    D --> P --> C
```

These milestones are not automatically equivalent:

1. **Successful DB commit** does not prove Kafka received the message; the broker may have lost connectivity.
2. **Broker publish acknowledgment** does not prove analytics stored the data; the consumer may not be running or may fail during processing.
3. **Successful consumer processing** does not prove it will not receive the same event again; retries and redeliveries can still occur.

When defining SLOs and alerts, do not use the metric "event published in JVM" to conclude the entire system has finished processing. Distinguish **number of business events generated**, **number of pending/incomplete publications**, **number of messages received by the broker**, and **consumer lag/errors**.

## 10. Event Publication Registry and recovery capability

Spring Modulith provides an **Event Publication Registry** mechanism to track event publication to relevant listeners/publication targets. With an **appropriate state persistence adapter** (such as a properly integrated database-backed solution), the application can record incomplete publications and support reprocessing after failures.

A conceptual flow to understand:

```text
Inside the business transaction:
  save order
  record publication intent for relevant targets
  commit transaction

Afterwards, according to the configured publication mechanism:
  send event to broker
  receive send result
  mark publication complete if successful

If sending/marking complete fails:
  publication may remain in incomplete state
  operations can retry/resubmit according to enabled mechanism
```

**Important conditions and limitations:**

- Do not assume that merely adding `@Externalized` gives the system a **durable registry**. You must choose and configure publication persistence, transactions, and recovery according to the actual stack.
- When a publication is marked complete depends on the adapter's acknowledgment point; it **does not mean the consumer has finished business processing**.
- If the broker receives the message, but the application crashes **before marking complete**, upon recovery it may resend **the same event**.
- Without an appropriate resubmission/recovery strategy, failed publications can pile up for a long time. Monitoring and operations are required; do not rely on "it will automatically retry forever" if it has not been configured.

This is the practical reason to design **at-least-once-tolerant consumers**, even when the publisher has a registry. Never claim **end-to-end exactly-once** simply because you have a database, broker, or Spring Modulith.

### Registry and transactional outbox

The Event Publication Registry can address part of the problem of **recording event-sending intent tied to a transaction and reprocessing**. It is close to some goals of a transactional outbox, but **the two models should not be treated as identical in every detail**. If infrastructure requires a dedicated outbox table, CDC, per-aggregate ordering, retention, or specific audit rules, evaluate the concrete architecture.

What must be verified by tests is: **when the transaction rolls back, no false success event is published**, and **when the broker is temporarily unavailable, the data to be sent is preserved/recovered as designed**.

## 11. Consumer idempotency is mandatory when redelivery is possible

Suppose the analytics service receives the same `OrderPlaced` twice due to a retry:

```text
Message 1:
  eventId = 84bf...
  orderId = 332e...

Message 2:
  eventId = 84bf...
  orderId = 332e...
```

If the consumer simply runs `INSERT` on every receipt, analytics could double-count revenue. A common measure is using a **stable `eventId`** as a deduplication key.

Example consumer transaction pseudocode:

```text
BEGIN TRANSACTION
  IF processed_events EXISTS(eventId):
      COMMIT; ACK
  ELSE:
      INSERT analytics_order(...)
      INSERT processed_events(eventId)
      COMMIT; ACK
```

In a real system, checking and writing `processed_events` must be **safe against concurrent processing**, typically relying on a unique constraint and an appropriate transaction. Doing `if (!exists)` and inserting separately without concurrency protection is not sufficient.

**The event ID should stay the same across retries of the same event.** If retries generate a new `eventId` each time, the consumer loses a simple way to recognize it as the same publication. `orderId` can sometimes serve as a business idempotency key, but one order can emit multiple valid events; the chosen key must reflect the exact *unit of processing* the consumer wants to deduplicate.

## 12. Transactions and event ordering

Event externalization can happen after the commit of the transaction that publishes the event. This is useful to prevent consumers from acting on uncommitted state, but in return **it is not a synchronous call guaranteed to complete together with the database transaction**.

Questions to answer:

| Question | Risk if ignored |
| --- | --- |
| Is the event published before or after commit? | Consumer receives an event for a rolled-back transaction |
| Who is responsible for retrying when the broker is temporarily down? | Lost publications or unhandled backlog |
| Can the same aggregate have multiple consecutive events? | Consumer receives out-of-order events if routing/partition/concurrency is unsuitable |
| What if an event is sent twice? | Duplicate writes/side effects |
| Producer succeeds but consumer dies? | Processing delay; lag metrics and consumer recovery are needed |

With Kafka, if you want to maintain ordering **within each `orderId`**, events for the same order typically need to be sent with a consistent key so they land in the same partition, while the consumer processes with matching semantics. That **does not guarantee ordering across multiple topics or multiple aggregates**.

With RabbitMQ/JMS, routing, queues, consumer count, prefetch, requeue, and transactions also affect ordering. Do not infer that a string `"orders.placed"` enforces the same processing order across all transports.

## 13. Spring Modulith boundaries: externalization does not replace module verification

When `orders` calls `ApplicationEventPublisher.publishEvent(new OrderPlaced(...))`, the Java code in `orders` references Spring Framework's `ApplicationEventPublisher` and `OrderPlaced` owned by `orders` itself. It **does not need to import** Kafka producer classes or the analytics consumer.

However, if `inventory` in the same application has:

```java
// com/example/shop/inventory/internal/OrderPlacedListener.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    @EventListener
    void on(OrderPlaced event) {
        // Handle an internal reaction to a new order.
    }
}
```

then the listener creates an **`inventory → orders`** edge because the parameter type `OrderPlaced` belongs to `orders`. Externalizing the event to a broker **does not make this edge disappear**.

Verification example:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks architectural rules between recognized application modules, including **dependency cycles, internal API access, and `allowedDependencies` if declared**. It is **not** a check for brokers, JSON schemas, routing keys, TLS, or retries.

If `orders` also imports `inventory.StockLookup` and `inventory` imports `orders.OrderPlaced`, an `orders → inventory → orders` cycle can arise. Merely changing the event to `@Externalized` does not resolve that cycle automatically; you must fix how internal modules reference one another.

## 14. Testing events inside a module

Before testing the broker adapter, verify that business logic actually publishes `OrderPlaced`. Spring Modulith Test supports `@ApplicationModuleTest` and captures events published during tests.

Directional example (place the test in the same package as the internal service):

```java
// src/test/java/com/example/shop/orders/internal/PlaceOrderTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPlaced;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class PlaceOrderTests {

    @Autowired
    PlaceOrderService service;

    @Test
    void emitsAnOrderPlacedEvent(PublishedEvents events) {
        service.place("C-001", new BigDecimal("250.00"));

        assertThat(events.ofType(OrderPlaced.class)).hasSize(1);
    }
}
```

This test requires a **repository/fixture capable of actually persisting the order** in the test context. The `OrderRepository`/`Order` snippet in the earlier example only illustrates dependencies that need to be implemented; a complete project must have valid beans and entities. If there are special triggers, test transaction rollbacks, or phase-based event publishing policies, the test must be designed for those exact conditions.

The result **"published `OrderPlaced` correctly in the Spring context"** is a necessary condition, yet **does not prove**:

- `@Externalized` was picked up by the actual configuration;
- the payload was serialized properly;
- the message reached the right topic/exchange;
- the broker acknowledged it;
- the external consumer processed it successfully.

Those stages require **integration tests** in the next section.

## 15. Integration testing with a real or test broker

A valuable externalization test must observe results **on the transport side**, not just count Spring events. With Kafka, you can use Testcontainers Kafka (or equivalent test infrastructure); with RabbitMQ, use an appropriate test broker. Workflow:

1. Start the test broker and configure the Spring Modulith adapter to point to it.
2. Provision the topic/exchange/queue/binding according to the contract.
3. Start the application or a test slice with the **externalization adapter active**.
4. Create an order successfully within the appropriate transaction.
5. Use a test consumer to read the message from destination `orders.placed` with a finite timeout.
6. Verify `eventId`, `orderId`, `totalAmount`, timestamp format, headers/key, and matching schema.
7. Verify that a **non-externalized** event does not appear on the destination per policy.
8. Test error/retry scenarios if the publication registry mechanism is configured.

A test logic outline:

```text
given:
  test broker is available
  externalization adapter is enabled
  topic "orders.placed" exists

when:
  create a new order and commit the transaction

then:
  consumer reads a matching message within timeout
  payload.orderId == newly created orderId
  payload.eventId != null
  payload.totalAmount == order amount

and:
  internal unselected event is not emitted externally
```

Because infrastructure depends on Kafka/AMQP/JMS and framework versions, this lesson does not impose a hypothetical test class claimed to run on every adapter. **Actual test suites must use the project's real libraries, listeners, serializers, and APIs**; this is also what should be verified during content/code QA after implementation.

### Testing failure cases

| Test case | Expected outcome to evaluate |
| --- | --- |
| Broker unavailable right after commit | Publication is recorded/recovered properly per configured mechanism |
| Adapter sends successfully but app crashes before marking complete | Redelivery is possible; consumer must be idempotent |
| Payload fails to serialize | Clear error, not silently marked successful |
| Wrong destination/ACL | Producer error, alert, publication incomplete or handled per policy |
| Consumer processes and then receives the same `eventId` again | No duplicate business side effects |
| Event schema change | Contract test detects consumer incompatibility |
| Order creation rollback | No false "order placed successfully" event under the desired transaction semantics |

Broker failure and recovery tests should not simply wait a fixed duration and guess the result. Rely on timeouts, observing events/registry/consumer, and explicit completion conditions; if a test requires resubmission, trigger the exact mechanism provided by the configuration/version in use.

## 16. Observability and operations

Event externalization turns an internal action into a distributed integration path. Operational data must be sufficient to answer **"an order was placed, yet the external system hasn't received it — which step is it stuck at?"**

Signals to monitor:

- **Number of business events created** by event type.
- **Number of incomplete publications and age of the oldest publication** in the registry, if present.
- **Adapter send success/failure rate**, publish latency, retry count.
- **Broker health**, producer errors, missing topics/exchanges, or insufficient permissions.
- **Consumer lag**, number of messages in DLQ/retry queues, and deduplication counts.
- **Correlation ID/event ID/order ID** in structured logs to trace a transaction from the database through the broker.

These metrics should be split by **event type, destination, and deployment environment**. An event already delivered to the broker but sitting in the consumer backlog differs from an event that never left the application; both can delay analytics, yet require different remediation.

On security, apply publish permissions restricted to authorized destinations, TLS/auth, limit sensitive data in payloads, and set appropriate retention policies. Do not expose entire entities or internal secrets simply because a serializer can turn an object into JSON.

## 17. Event externalization and business consistency contracts

An ordering flow may need to notify analytics of `OrderPlaced` **after the order is actually created**. But if analytics fails, should the ordering system reject the order?

Two choices lead to different architectures:

| Requirement | How to approach |
| --- | --- |
| Order creation must receive a synchronous result from another system before succeeding | Synchronous facade/API or an explicit request–response protocol; with timeout/failure policy |
| Analytics can receive with delay but must not lose events within committed guarantees | Externalization with configured durable publication/recovery, idempotent consumer, and monitoring |
| Send notification email after order creation | Event externalization can be suitable; needs retry/idempotency and must not let email errors cause duplicate orders |
| Revenue reporting for accounting | Needs amount/currency contract, schema version, reconciliation, and audit requirements |

**Event externalization does not automatically create a distributed transaction between the orders database and the analytics consumer.** If end-to-end exactly-once business effects are needed, you must design end-to-end with idempotency, constraints, and data processing rules; an annotation alone cannot provide this guarantee.

When the consumer is external, Spring Modulith cannot use `ApplicationModules.verify()` to inspect that service's code. The boundary at that point is the **integration contract**, requiring schema tests, topic governance, operations, and versioning.

## 18. Common mistakes

### Mistake 1: only adding `@Externalized` and assuming Kafka delivery works

Without the right adapter, broker, serializer, topic, or credentials, having the annotation in code is not enough. You must verify **actual messages arriving at the destination**.

### Mistake 2: treating successful JVM publish as broker ack

`ApplicationEventPublisher.publishEvent(...)` only indicates the in-application publish call ran under Spring context semantics; it **does not prove** the broker or consumer finished.

### Mistake 3: sending internal entities directly outward

This creates coupling to JPA, schemas, and sensitive data, forcing consumers to depend on implementation details. Create small, stable event contracts.

### Mistake 4: generating a new `eventId` on every retry

Consumers cannot deduplicate the same publication if the identifier keeps changing. Retries must preserve the identifier of **the same business event**.

### Mistake 5: claiming exactly-once because of the publication registry

The registry helps track and recover publications when properly configured, but a crash between broker ack and status update can still cause redelivery. Design idempotent consumers.

### Mistake 6: equating events with asynchrony

Spring `@EventListener` can often execute synchronously; externalization depends on the configured mechanism/listeners. Do not infer latency, transaction, or thread behavior merely from the word "event."

### Mistake 7: ignoring Spring Modulith dependency rules

Internal event listeners still use an event type owned by another module. If there is also a reverse edge, `ApplicationModules.verify()` may report a cycle. Externalizing to a broker does not remove that Java edge.

### Mistake 8: leaving destinations and schemas untested

Changing a topic, routing key, or JSON field can stop an external system from receiving events, even when code compiles and `verify()` passes. Contract and integration tests are required.

## 19. Implementation checklist

Before marking an event externalization flow ready for production, confirm:

| Item | Verification question |
| --- | --- |
| **Event meaning** | Does the event describe a fact that happened or merely a request to be processed? |
| **Owner** | Which module defines the event and holds authority to change the contract? |
| **Externalization selection** | Is `@Externalized` or an appropriate centralized selection rule in place? |
| **Adapter** | Is the integration module of the right version and transport configured? |
| **Destination** | Are topic/exchange/queue, key/routing, security, and provisioning clear? |
| **Schema** | Is the payload minimal, with a versioning/compatibility policy? |
| **Transaction** | When the database rolls back, can the event still be erroneously externalized? |
| **Recovery** | Are persistence, incomplete publications, resubmission policy, and monitoring in place if needed? |
| **Duplicates** | Have `eventId` and consumer idempotency been tested? |
| **Ordering** | Are there ordering requirements per aggregate, partition key, or sequence? |
| **Architecture** | Does `ApplicationModules.verify()` pass for current modules and rules? |
| **Tests** | Are there producer event tests, broker integration tests, contract tests, and failure-path tests? |
| **CI** | Do required tests actually run and block merge on failure? |

This checklist does not replace risk-based assessment. An event updating a dashboard may tolerate higher latency than an event used for payments/reconciliation.

## 20. CI quality gate for event externalization

Combine static verification, module tests, and broker tests:

```text
Pull request
    |
    v
Compile + JUnit unit tests
    |
    v
ApplicationModules.verify()
    |-- No dependency cycles?
    |-- No internal implementation access?
    '-- Complies with allowedDependencies?
    |
    v
@ApplicationModuleTest
    '-- Is OrderPlaced published with the right payload?
    |
    v
Serialization/schema contract test
    '-- Is the event compatible with the consumer contract?
    |
    v
Broker integration test
    |-- Does the externalization adapter work?
    |-- Correct topic/routing/key/payload?
    '-- Delivery/recovery in critical failure cases?
    |
    v
Merge when required quality gates PASS
```

Do not run only `@ApplicationModuleTest` and claim the transport is protected. Conversely, a passing broker integration test does not prove there are no dependency cycles among Java modules. Both test layers address **two different risks**.

CI must provide an isolated test broker environment, test credentials, suitable schemas, and finite timeouts. When test failures stem from unstable test infrastructure, distinguish them clearly from contract failures; never drop externalization tests without replacing them with an equivalent gate.

## 21. Exercises and answers

### Exercise 1 — Is the annotation enough?

`orders` defined `@Externalized("orders.placed") OrderPlaced` and called `events.publishEvent(...)`. No Kafka/AMQP/JMS adapter has been configured yet.

**Question:** Can we conclude the message was sent to the broker?

**Answer:** **No.** `@Externalized` only expresses externalization selection. An adapter, transport, destination, and valid configuration are required; broker-side integration tests prove actual sending behavior.

### Exercise 2 — Three success milestones

The database committed the order, and the broker received `OrderPlaced`, but analytics has no record yet.

**Question:** Is this necessarily a publisher bug?

**Answer:** **No.** The consumer might not be running, might have a backlog, might have a deserialization error, or might be failing during processing. Check consumer lag, retry/DLQ, and receiver processing status; broker ack does not prove consumer completion.

### Exercise 3 — Duplicate delivery after failure

The broker received the message, but the publishing application crashed before recording publication completion. After restart, the publication is resent.

**Question:** What design prevents revenue from being recorded twice?

**Answer:** Use a stable `eventId` across retries and an idempotent consumer with an appropriate unique constraint/transaction. You cannot rely on `@Externalized` or the publication registry to claim end-to-end exactly-once.

### Exercise 4 — Module verification

`inventory` listens to `orders.OrderPlaced` and `orders` injects `inventory.StockLookup`. Later, `OrderPlaced` is annotated with `@Externalized`.

**Question:** Does that annotation automatically break the `orders ↔ inventory` cycle?

**Answer:** **No.** The listener creates `inventory → orders`; the injection creates `orders → inventory`. Externalization to a broker does not change those two Java type references. You must fix the internal dependency direction/contract and run `ApplicationModules.verify()`.

### Exercise 5 — How far do tests go?

`@ApplicationModuleTest` confirms `PublishedEvents` contains one `OrderPlaced`. CI does not run broker integration tests.

**Question:** What parts remain unverified?

**Answer:** It has not proven that the adapter externalizes the event, serialization, destination, routing/key, broker ack, consumer contract, or failure recovery. Add integration/contract tests targeting the real transport.

### Exercise 6 — Changing the payload

An external consumer reads `totalAmount`. The producer team changes it to `amountInCents`, removes the old field, and does not update the schema version.

**Question:** Why can `verify()` pass while the external system fails?

**Answer:** `verify()` checks Java architecture between recognized application modules; **it does not check JSON schemas of independent consumers**. Versioning, contract tests, and a consumer migration plan are needed for incompatible payload changes.

### Exercise 7 — Rollback

`PlaceOrderService` saves an order and publishes an event inside a `@Transactional` method. The method then throws an exception and the transaction rolls back, yet an integration test shows the broker received the "order placed" notification.

**Question:** What should be investigated?

**Answer:** Check whether externalization is tied to transactions/after-commit and the proper registry, whether any code publishes directly to the broker before commit, as well as listener phases and transaction configuration. An "order placed successfully" event must not be published externally when the order has not committed per the contract.

## 22. Summary

**Event externalization** in Spring Modulith is a controlled way to publish internal events to external messaging systems without forcing business services to call a broker-specific producer directly. `@Externalized` expresses which event types are selected; the adapter, routing, serialization, broker configuration, and publication/recovery mechanism determine the actual delivery path.

The most important point is **getting boundaries and guarantees right**: business events must reflect committed state, payloads are versioned public contracts, publishers must not assume consumers have processed an event upon broker ack, and consumers must be safe against duplicate deliveries. When high reliability is required, configure and test an appropriate Event Publication Registry/recovery setup instead of assuming exactly-once.

In the `SPRING_MODULITH_VERIFICATION_TESTING` module, an externalization flow is tested at multiple layers: **`ApplicationModules.verify()`** for Java boundaries, **`@ApplicationModuleTest`** for event emission, **broker integration and contract tests** for message sending/receiving, **database/transaction tests** for consistency, and **CI quality gates** to prevent regressions.

## References

- [Spring Modulith — Event Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/)
