# Separating Shared Topology from Service-Owned Topology

## Learning Objectives

In an asynchronous messaging system with RabbitMQ, multiple services communicate through **exchanges, queues, bindings, and routing keys**. If every service has permission to create, modify, or delete every resource, a single bad deployment can disrupt unrelated services. Conversely, if a single application manages the entire topology, a minor change in one consumer can force multiple teams to coordinate releases.

This lesson belongs to the **Spring Boot and topology** chapter, focusing on partitioning RabbitMQ management boundaries when deploying with **Spring AMQP**. By the end, you will be able to:

1. Distinguish **shared topology** from **service-owned topology**, and assign clear owners for exchanges, queues, bindings, and DLQs.
2. Design publishers that depend only on the exchange/routing contract, while consumers own their own event-receiving queues.
3. Configure Spring Boot so a consumer auto-declares its queue and binding **without redeclaring the shared exchange**.
4. Determine deployment ordering, RabbitMQ permissions, integration tests, topology change procedures, and safe resource retirement.
5. Recognize designs that increase coupling, lose messages, or cause unintended load splitting.

> Example scope: **RabbitMQ AMQP 0-9-1** with `RabbitTemplate`, `Queue`, `Binding`, and `RabbitAdmin`. On Spring Boot 3.x and 4.0–4.1, use `spring-boot-starter-amqp`; from Spring Boot 4.2 onward, use `spring-boot-starter-rabbitmq` for AMQP 0-9-1. These examples do not describe native RabbitMQ Stream producers/consumers.

## 1. A Realistic Problem: Order, Billing, and Notification

Suppose an e-commerce system has three services:

- **Order Service** emits `OrderCreated` and `OrderCancelled` when order state changes.
- **Billing Service** needs `OrderCreated` to generate an invoice.
- **Notification Service** needs both `OrderCreated` and `OrderCancelled` to send notifications.

We choose a shared **topic exchange** `commerce.order.events.v1`. Order Service sends events with routing keys `order.created.v1` or `order.cancelled.v1`. Billing and Notification each create their own queue and binding:

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"order.created.v1<br/>order.cancelled.v1"| X{{"Shared topic exchange<br/>commerce.order.events.v1"}}
    X -->|"binding: order.created.v1"| BQ[("billing.order-created.v1.q<br/>Owned by Billing")]
    X -->|"binding: order.*.v1"| NQ[("notification.order-events.v1.q<br/>Owned by Notification")]
    BQ --> B["Billing consumers"]
    NQ --> N["Notification consumers"]
```

For `order.created.v1`, **each queue** receives a copy routed to it. For `order.cancelled.v1`, only the Notification queue matches its declared pattern. In `order.*.v1`, `*` matches **exactly one segment** of the topic routing key; it differs from `order.#` (which matches zero or more segments).

There are two consumer patterns that must stay separate:

**Different services needing to process the same event** → each service has its **own queue**. RabbitMQ routes messages to each matching queue.

**Multiple replicas of the same service needing to share work** → replicas normally share **that service's queue** as competing consumers. Each delivery is normally given to one consumer; on failure and redelivery, a message may be processed again, so business logic still requires idempotency.

This principle shapes ownership: **the event-emitting service does not need to know the count, names, or queue configurations of subscribing services**.

## 2. What Is Shared Topology?

**Shared topology** consists of the resources and contracts that multiple services rely on together. In the example:

- **Domain exchange** `commerce.order.events.v1` and its properties (`topic`, `durable=true`, vhost scope).
- **Event contract**: routing keys `order.created.v1`, `order.cancelled.v1`; business semantics, schema version, identifier fields, payload format.
- **Naming and permission rules**: unique exchange names per vhost, publish permissions, queue creation and bind permissions.
- **System-wide operational policies**: resource limits, TLS, permissions, monitoring, operator policies, schema change and incident procedures.

The owner can be either **the Order domain team** or **the platform team operating the message broker**. What matters is **designating one clear party responsible for changes** and agreeing on the contract with consuming teams. There is no RabbitMQ rule forcing every exchange to be platform-owned; that is an architectural decision.

**Service-owned topology** is the part that can evolve with one service's internal processing needs:

- Billing's queue `billing.order-created.v1.q`, along with queue settings (type, durability, load limits, TTL if applicable).
- Billing's binding from the shared exchange to Billing's queue using key `order.created.v1`.
- Billing's DLQ / retry queue / retry bindings, if required by its design.
- Billing's consumer count, prefetch, acks, retries, and idempotency.

Notification owns an analogous set of resources under its own naming. Teams do not delete or modify each other's queues.

### Sample Responsibility Matrix

| Resource or decision | Suggested owner | Who may modify? | Impact when changed |
| --- | --- | --- | --- |
| Vhosts, accounts, TLS, quotas, operator policies | Platform / Broker Operations | Authorized operations team | May affect many services |
| `commerce.order.events.v1` (exchange type, durable, alternate exchange) | Order Domain or Platform per contract | Exchange owner team | May affect every subscriber |
| Event schema, routing keys, versions, event ID | Agreed by Order Domain and event consumers | Contract owner, via change process | May break consumer payload parsing or routing matches |
| `billing.order-created.v1.q` and queue arguments | Billing Service | Billing, within shared policy bounds | Primarily affects Billing |
| Binding `order.created.v1` to Billing's queue | Billing Service | Billing | Controls which events Billing receives |
| Notification's queue and binding | Notification Service | Notification | Primarily affects Notification |
| Billing's DLQ and reprocessing workflow | Billing Service | Billing coordinated with ops | Affects Billing error handling |
| Publisher confirms / mandatory / outbox | Order Service | Order Service | Affects source event reliability |
| Consumer ack, prefetch, concurrency, idempotency | Each consumer service | Each consumer service | Affects processing progress and safety |

Permissions can be enforced with RabbitMQ ACLs, IaC, and review processes. Platform-set **operator policies** can enforce resource caps even when services create their own queues.

## 3. Why Not Share One Queue Across All Services?

Suppose Billing and Notification both use `@RabbitListener(queues = "orders.q")`:

```text
             +--> Billing instance 1
orders.q ----|
             +--> Notification instance 1
```

This creates **competing consumers**: deliveries are divided among consumers reading from **the same queue**. An `OrderCreated` message might reach Billing without reaching Notification, or vice versa. That violates the requirement that both business capabilities react to the same event.

| Organization style | Behavior | When suitable |
| --- | --- | --- |
| Two different services sharing **one queue** | Splits deliveries across consumers; each service misses events | Rarely appropriate; only when both worker pools are genuinely interchangeable |
| Each service has its **own queue**, bound to the same exchange | One publish can be routed into both queues | Integrating independent capabilities needing the same event |
| Multiple replicas of **one** service sharing one queue | Load-balances work for the same job type | Horizontally scaling a single logical consumer group |
| Each replica creates a temp queue and binds separately | Each replica receives its own copy per binding | Fits certain transient broadcasts; usually **wrong** for durable work queues |

Do not mark durable business queues `exclusive=true` or `autoDelete=true` for "convenience" when deploying replicas. Those flags fit certain temporary queues, yet can wipe out backlogs when connections close. Long-lived business queues usually require stable names and explicit durability settings.

## 4. Contract Boundary Between Producer and Consumer

Order Service only needs to know:

```text
exchange     = commerce.order.events.v1
exchangeType = topic
routingKey   = order.created.v1
payload      = OrderCreatedV1
eventId      = unique ID, preserved when retrying the same event
```

It does not need to know:

```text
billing.order-created.v1.q
notification.order-events.v1.q
Each subscriber's DLQ or retry queue
Replica count of each subscriber
```

Consumers must know the shared contract to bind correctly and decode payloads properly. Publish contract documentation (e.g., AsyncAPI / schema registry / internal API docs), including:

1. **Exchange name, type, vhost**, and owner.
2. **Routing keys and semantics**, plus permitted wildcards.
3. **Event schema** and compatibility policy (adding fields, changing types, removing fields, versioning).
4. **Event ID, event timestamp, correlation/causation IDs** for tracing and deduplication.
5. **Data classification**: sensitive fields, security, retention, and deployment regions.
6. **Operational commitments**: durability level, target latency, behavior when no subscribers exist yet, replay/backfill approach, and deprecation process.

**The exchange version** does not have to increment just because a new routing key is added. Conversely, for incompatible changes to exchange type, routing rules, or contracts, a new exchange such as `commerce.order.events.v2` enables safe parallel rollout. Version based on real breaking scope, not just code release numbers.

## 5. Separating Declarations in Spring Boot

### Selecting the Right Dependency

The snippets below use `org.springframework.amqp` and `RabbitTemplate` over RabbitMQ **AMQP 0-9-1**.

**Spring Boot 3.x and 4.0–4.1**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

**Spring Boot 4.2+**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

The Spring Boot parent/BOM manages the starter, Spring AMQP, and RabbitMQ Java Client versions. You do not need to manually specify versions for BOM-managed dependencies.

### 5.1. Exchange Owner: Declaring Once Under Control

In real environments, shared exchanges are often **provisioned via IaC/definitions** or an authorized bootstrap service. If the owning team chooses to declare it with Spring AMQP:

```java
package com.example.order.topology;

import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SharedOrderExchangeTopology {

    public static final String EXCHANGE = "commerce.order.events.v1";

    @Bean
    TopicExchange orderEventsExchange() {
        // name, durable, autoDelete
        return new TopicExchange(EXCHANGE, true, false);
    }
}
```

Spring AMQP's `RabbitAdmin` can detect the `TopicExchange` bean and declare the resource on the broker once connected. **Deploy this configuration only in the component that owns exchange declaration.** Packaging this `@Configuration` into a shared library imported by every microservice makes all services try to declare the exchange, requiring broad `configure` permissions and introducing unwanted coupling.

If the exchange is already declared via IaC, Order Service **does not need a `TopicExchange` bean**. It only needs the exchange name string to publish. Avoid having two independent topology configuration sources both mutating the same resource.

### 5.2. Order Service: Publish Without Declaring Consumer Queues

```java
package com.example.order.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private static final String EXCHANGE = "commerce.order.events.v1";
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String eventId, String orderId) {
        String payload = "{\"eventId\":\"" + eventId
                + "\",\"orderId\":\"" + orderId + "\"}";

        rabbitTemplate.convertAndSend(
                EXCHANGE,
                "order.created.v1",
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setContentType(
                            "application/json");
                    return message;
                });
    }
}
```

This snippet illustrates only the API and ownership boundary. In production, use a proper JSON serializer instead of string concatenation, persist a durable event ID in an outbox, enable publisher confirms/returns as required, and handle uncertain publish outcomes. Depending on the `MessageConverter`, `convertAndSend` with a `String` produces a text body; manually setting `contentType` does not validate JSON or switch serialization format.

Key takeaway: **Order Service does not declare `billing.order-created.v1.q` or `notification.order-events.v1.q`**. When a new consumer arrives, the producer needs zero code changes to add that service's queue or binding.

### 5.3. Billing Service: Declaring Only Billing's Queue and Binding

```java
package com.example.billing.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BillingTopology {
    private static final String SHARED_EXCHANGE =
            "commerce.order.events.v1";
    private static final String BILLING_QUEUE =
            "billing.order-created.v1.q";

    @Bean
    Queue billingOrderCreatedQueue() {
        return QueueBuilder.durable(BILLING_QUEUE).build();
    }

    @Bean
    Binding billingOrderCreatedBinding() {
        // Queue owned by Billing; exchange is a shared resource
        // already provisioned by Order Domain/Platform.
        return new Binding(
                BILLING_QUEUE,
                Binding.DestinationType.QUEUE,
                SHARED_EXCHANGE,
                "order.created.v1",
                null);
    }
}
```

Notice that the `Binding` bean references the **exchange name as a string**; Billing **does not declare a `TopicExchange` bean**. When properly configured, `RabbitAdmin` declares the application's `Queue` and `Binding` beans. The binding points to the already-existing shared exchange.

**If the exchange has not been created yet**, declaring the binding fails; that is a deployment ordering or operational dependency issue. Do not work around it by having every consumer redeclare the exchange when ownership has been cleanly separated.

Consumer reading its own queue:

```java
package com.example.billing.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {
    @RabbitListener(queues = "billing.order-created.v1.q")
    public void onOrderCreated(String payload) {
        // Parse JSON, verify eventId, and run idempotent business logic.
        System.out.println("Billing received: " + payload);
    }
}
```

When three Billing replicas consume from the same named queue, the replicas load-balance Billing deliveries. Retries/redeliveries can still occur, so business-layer duplicate protection remains essential.

### 5.4. Notification Service: Same Exchange, Independent Queue and Binding

```java
package com.example.notification.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class NotificationTopology {
    private static final String SHARED_EXCHANGE =
            "commerce.order.events.v1";
    private static final String NOTIFICATION_QUEUE =
            "notification.order-events.v1.q";

    @Bean
    Queue notificationQueue() {
        return QueueBuilder.durable(NOTIFICATION_QUEUE).build();
    }

    @Bean
    Binding notificationBinding() {
        return new Binding(
                NOTIFICATION_QUEUE,
                Binding.DestinationType.QUEUE,
                SHARED_EXCHANGE,
                "order.*.v1",
                null);
    }
}
```

Notification chooses a broader binding pattern so it receives both `order.created.v1` and `order.cancelled.v1`. If it later wants only one event type, the Notification team updates the binding under **its own ownership**, without touching the shared exchange or Billing's queue. Audit wildcard patterns carefully to avoid accidentally subscribing to unwanted events.

**Note when changing bindings:** removing a `Binding` bean or changing its routing pattern in source **does not automatically unbind the old binding on the broker**. `RabbitAdmin` can declare the new binding while the old binding stays active and keeps receiving messages. Therefore, subscription changes must inspect the live bindings list and explicitly `unbind` the obsolete binding once no subscriber depends on it.

### What Will `RabbitAdmin` Do at Runtime?

`RabbitAdmin` is Spring AMQP's `AmqpAdmin` implementation. In a typical Spring Boot RabbitMQ setup with dynamic declaration enabled, it scans eligible `Queue`, `Exchange`, `Binding`, and `Declarables` beans and attempts to declare them on the broker once a connection opens.

Accordingly:

1. The `Queue` bean in Billing triggers declaring **Billing's queue**.
2. The `Binding` bean in Billing triggers declaring the **binding to the shared exchange**.
3. Because Billing has no `TopicExchange` bean for the shared exchange, Billing does not declare that exchange through a bean.
4. After a reconnect, `RabbitAdmin` can redeclare the topology beans it manages; ownership rules must still hold after recovery.

If one application has multiple `RabbitAdmin` instances or brokers, Spring AMQP supports scoped declaration via `Declarable.setAdminsThatShouldDeclare(...)`, `shouldDeclare`, and `explicitDeclarationsOnly` to restrict which admin declares which resource. Those tools partition declarations **inside a single application**, and do not replace RabbitMQ broker permissions.

Avoid setting "ignore all declaration exceptions" in production without alerts: startup may proceed while vital topology goes uncreated, leaving consumers starved of messages.

## 6. Permissions by Owner

In RabbitMQ AMQP 0-9-1, permissions are granted per **vhost** across `configure`, `write`, and `read`. RabbitMQ evaluates permissions per operation and per resource, not by Java class name.

| Operation | Required permission on resource |
| --- | --- |
| `exchange.declare` | `configure` on the **exchange** |
| `queue.declare` | `configure` on the **queue** |
| `queue.bind` | `write` on the **queue**, `read` on the source **exchange** |
| `basic.publish` | `write` on the **exchange** |
| `basic.consume` / `basic.get` | `read` on the **queue** |
| `queue.delete` | `configure` on the **queue** |

Example account separation:

- **Topology owner** holds `configure` on `commerce.order.events.v1` to create/update the exchange; do not grant this to every service.
- **Order publisher** holds `write` on the shared exchange to publish; normally needs no `configure` on Billing/Notification queues.
- **Billing runtime** holds `configure` on `billing.order-created.v1.q`, `write` on that queue, and `read` on the shared exchange to bind; holds `read` on its queue to consume.
- **Notification runtime** holds analogous permissions scoped strictly to `notification.*` resources owned by Notification.

If platform/IaC deploys the topology **completely** before apps run, runtime accounts can hold even narrower permissions (mostly publish/consume); in that case intentionally disable or scope application auto-declaration because `RabbitAdmin` may still attempt declare commands.

Permission regexes must be tested on a real vhost to avoid overly broad prefixes that would let Billing delete Notification's queue. Remember `queue.bind` requires **two permission types on two different resources**; holding only `configure` or only `read` on the queue is insufficient to bind. See [RabbitMQ Access Control](https://www.rabbitmq.com/docs/access-control).

### Who Manages DLX, Retry Queues, and Quorum Queues?

A sensible split:

- **Shared domain or vhost DLX** if multiple applications are allowed to share it under a common policy; requires a clear owner.
- **Per-consumer DLQ / retry queues** owned by the consumer, because failure classification, retries, and replay depend on that service's domain logic.
- **Queue type** (classic/quorum), retention, TTL, and capacity caps belong in the operational contract between the queue owner and platform.
- For parameters changeable via **policies**, prefer policies when centralized updates without redeploys are desirable; do not treat policies as a way to force incompatible queue arguments.

**You cannot convert an existing classic queue into quorum simply by redeclaring the same name with a different `x-queue-type`.** Certain queue attributes are immutable, and conflicting declarations trigger `PRECONDITION_FAILED`. Create a new queue, migrate processing, and handle backlog cleanly.

## 7. Deployment Ordering and Conditions That Easily Lose Messages

### Minimal Deployment Workflow

```mermaid
flowchart TD
    A["1. Agree on exchange + contract + owner"] --> B["2. Platform/domain provisions shared exchange"]
    B --> C["3. Billing/Notification declare queues and bindings"]
    C --> D["4. Run smoke test: publish with valid routing key"]
    D --> E["5. Open production traffic"]
    E --> F["6. Monitor confirms/returns, queue depth, consumer lag"]
```

**The exchange must exist before consumers bind.** If a binding is declared before the exchange exists, the broker may close the channel with an AMQP error. If a publisher sends before the exchange exists, publishing can raise a channel error (exchange not found).

**Queues/bindings must exist before events must be retained.** A **durable exchange does not store backlog on behalf of consumers**: exchanges only route to bound queues. When no bound queue matches, messages can be dropped—even persistent ones; supported setups can detect this via `mandatory=true` + publisher returns or capture them with an alternate exchange if configured. **Publisher confirm ACK does not guarantee a consumer queue received the message**, especially for unroutable messages.

In production, pick a strategy fitting your business SLAs: provision queues/subscriptions before opening the publisher, use an outbox to replay events, configure an alternate exchange/unroutable sink, or provide business backfill. There is no "enable durable on the exchange" shortcut that replaces these measures.

### When Adding a New Consumer

1. Consumer registers contract, queue name, and routing pattern.
2. Owners verify permissions on the shared exchange and queue namespace.
3. Consumer deploys its queue + binding; producer is not edited to add the queue.
4. Verify a matching event reaches the new queue.
5. Explicitly specify **the starting point**: new subscribers normally only receive **publishes sent after the binding exists**; a new RabbitMQ queue does not replay exchange history.

If historical events are needed, provide an event history/backfill source or separate business store. RabbitMQ Streams have their own storage and replay model, outside the AMQP 0-9-1 queue topology shown here.

## 8. Changing and Retiring Topology Without Cascading Failures

### Incompatible Changes

Do not change an exchange from `topic` to `direct` simply by deploying a bean with the same name: the broker validates declaration arguments and can return `PRECONDITION_FAILED`. Changing routing key `order.created.v1` to `order.created.v2` without coordinating existing bindings will prevent consumers from receiving new events.

A safe plan for major contract changes:

1. Define `commerce.order.events.v2` or v2 routing keys/schemas as needed; publish a dual-support schedule.
2. Create new exchanges/bindings/queues per owner and policy without mutating immutable properties in place.
3. Deploy consumers capable of reading v2 before publishing v2; prepare backfill if needed.
4. During the transition, publish v1 and v2 in a controlled way or use tested routing/bridging while keeping **event ID** and idempotent side effects.
5. Monitor backlogs, returns, confirm failures, processed counts, and business integrity.
6. Decommission v1 only after all subscribers have migrated; then retire resources via owner-approved procedures.

### Queues Needing Type or Immutable Argument Changes

Suppose Billing wants to switch from a classic queue to a quorum queue. Do not redeclare `billing.order-created.v1.q` with different settings expecting the broker to convert it. Create a new queue such as `billing.order-created.v2.q`, bind it appropriately, deploy updated consumers, decide how to drain the old queue, and guard against duplicates while both queues can receive equivalent events.

**Dual queues during cutover** can cause **the same event to be processed twice** if applications process both queues concurrently. That is an application-level concern not solved by publisher confirms alone.

### Deleting Resources When a Service Retires

When Billing stops subscribing to an event:

- Billing and operations verify queue depth, DLQ, pending processing state, and retention/audit obligations.
- Confirm no other consumer uses the queue or binding Billing plans to remove.
- Remove Billing's binding/queue on an agreed schedule and under authorized permissions; avoid deleting during a rollback window.
- Never delete the shared exchange just because Billing unsubscribed. The exchange owner must check all subscribers.

**Note:** RabbitMQ does not delete a durable queue simply because a Spring Boot process stopped or a `Queue` bean was removed from code. Dropping a bean declaration is not a `queue.delete` call. Deleting requires a controlled retirement workflow.

## 9. Structuring Source Code and Configuration to Reduce Coupling

One way to split repositories/modules:

```text
order-contracts/
  - Event schemas (OrderCreatedV1, OrderCancelledV1)
  - Exchange/routing key definitions; version policy
  - MUST NOT contain @Configuration auto-declaring all queues

order-service/
  - Publisher / outbox
  - References shared exchange and routing key contract

billing-service/
  - BillingTopology (own Queue + Binding)
  - BillingOrderListener / DLQ / retry policy

notification-service/
  - NotificationTopology (own Queue + Binding)
  - NotificationOrderListener / DLQ / retry policy

platform-infrastructure/
  - Vhosts, users, permissions, policies, resource limits
  - Shared exchange provisioning (if platform is owner)
```

A shared contract library should only distribute **constants and schemas needed to communicate**, never auto-importing all `TopicExchange`, `Queue`, and `Binding` beans of every service. If a shared JAR ships `@Configuration`, upgrading that JAR in one service can unexpectedly redeclare another service's topology.

At scale, exchanges and routing keys can be defined in versioned IaC metadata/schemas with generated constants and CI contract-compatibility checks. Regardless of tooling, keep **one clear source of truth** for shared exchange attributes; if multiple tools provision resources, agree on ordering, permissions, and drift detection.

### Choosing Platform-Managed vs. Application-Managed

| Model | Advantages | Trade-offs to manage |
| --- | --- | --- |
| **Platform/IaC manages all topology** | Narrow runtime permissions, centralized review and rollback | Every new queue/binding requires infra pipeline coordination, slowing consumer launches |
| **Platform manages shared exchanges; consumers manage own queues/bindings** | Keeps shared contract stable while services self-serve subscriptions | Two-way `queue.bind` permissions, deploy ordering, and policy enforcement |
| **Each service declares all exchanges, queues, bindings** | Simple setup for demos/small monoliths | Prone to attribute conflicts, requires broad permissions, unclear ownership and risky changes |

This lesson uses **the second model**. It is often well suited to event-driven microservices, though the best choice depends on organization structure, security policies, and existing automation.

## 10. Hands-On Verification

Use a **lab RabbitMQ broker** and three independent applications (or three modules with appropriate accounts/vhosts). Configure `commerce.order.events.v1` as a durable topic exchange and Billing/Notification queues as durable per the code above.

**Exercise 1 — Verify routing:** publish `order.created.v1` then `order.cancelled.v1`. Record message counts entering each queue. Starting with empty queues and no active consumers: Billing receives 1 `created` message; Notification receives both messages.

**Exercise 2 — Verify dedicated queues:** run two Billing replicas both listening on `billing.order-created.v1.q`. Send 10 `created` messages with distinct IDs. Observe the 10 deliveries distributed between the two replicas (strictly even distribution is not guaranteed); Notification still receives messages in its own queue.

**Exercise 3 — Verify independence:** stop Notification and continue publishing `created`. As long as Notification's queue is durable and its binding exists, messages accumulate in Notification's queue independently of Billing; account for publisher confirms, message persistence, and durability settings when testing restarts.

**Exercise 4 — Verify permissions:** use a Billing account permitted only to create/bind/consume Billing's queue and bind the shared exchange. Try declaring a new shared exchange with that account. Expect rejection due to missing `configure` on the exchange; binding Billing's queue still succeeds with `write` on the queue and `read` on the exchange.

**Exercise 5 — Verify deploy ordering:** declare Billing's binding before the exchange exists on the lab broker; record the error. After creating the shared exchange, reconnect or re-trigger declarations and verify the queue/binding work.

**Exercise 6 — Queue migration:** create a new Billing queue `billing.order-created.v2.q` and bind it to the same routing key. Explain how to prevent issuing two invoices if both the old and new queues are processed during transition.

### Test Matrix to Record

| Event / scenario | Billing queue | Notification queue | What to verify |
| --- | --- | --- | --- |
| Publish `order.created.v1` | Yes | Yes | Both services receive independent copies |
| Publish `order.cancelled.v1` | No | Yes | Topic pattern applied correctly |
| Stop Notification consumer | Billing unaffected | Backlog can grow | Independent consumer lifecycles |
| Billing redeclares exchange with different settings (intentional lab test) | Channel may fail | Should not be auto-altered | Ownership violations are caught |
| Billing has bind permission without configure on shared exchange | Binds if `read` exchange + `write` queue exist | Unrelated | Permissions isolated per operation |
| Remove Billing's binding only | Stops receiving new publishes on that binding | Unchanged | Subscriber changes do not break the exchange |

Verify via RabbitMQ Management UI, `rabbitmqctl`/API, or consumer tests; record per-queue counts, binding keys, publisher returns/confirms, declaration logs, and permissions. Never rely solely on `RabbitTemplate.convertAndSend(...)` logs to claim a queue received a message.

## 11. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Two services take turns getting messages instead of both receiving them | Listening on the same queue | Give each service its own queue and binding; only replicas of one service share a queue |
| Consumer fails to start because binding fails | Shared exchange not provisioned yet or missing `read` exchange / `write` queue | Check deploy order, vhost, and permissions |
| Newly deployed consumer receives no historical events | Exchanges are not replayable event stores | Use outbox/event history/backfill or design a stream replay solution |
| A service redeclaring an exchange causes `PRECONDITION_FAILED` | Multiple owners declaring incompatible exchange types/arguments | Establish one source of truth for shared exchanges; only owner declares |
| Classic/quorum queue won't switch on app restart | Queue type cannot change in place | Create a new queue and perform controlled migration |
| One event creates two invoices during migration | Both queues receive and both consumers process | Use idempotency keys / unique constraints and coordinate cutover |
| Service removes `Queue` bean, yet queue remains | Stopping bean declaration does not send `queue.delete` | Retire queue through a controlled deletion workflow |
| Publisher gets confirm ACK, yet consumer has no messages | No matching binding, consumer queue missing, or separate handling error | Monitor publisher returns/mandatory, bindings, and consumer state |
| Consumer leaves queues around forever after service retirement | No clear owner or lifecycle policy | Track owners, backlog, retention, and decommissioning |
| Shared JAR deploy pulls in everyone's topology beans | Declaration configuration packaged inside contract library | Share only schemas/constants; keep declaration beans in the owning service |

## Self-Check Questions

1. In the Order/Billing/Notification model, why do Billing and Notification need two separate queues?
2. Who should own the shared exchange? Must it always be the platform team?
3. Should the binding owner be the publisher or the consumer in this model? Why?
4. If Billing has `read` on the exchange without `write` on the queue, can it create the binding?
5. Why does Billing's code create a `Binding` using the exchange name without creating a `TopicExchange` bean?
6. What happens to messages published before a new consumer's queue and binding exist?
7. Why is a durable exchange insufficient to prevent losing unrouted messages?
8. When migrating a queue from classic to quorum, why must you create a new queue and plan for duplicates?
9. Does removing a `Queue` bean from Spring Boot code cause the broker to delete the queue?
10. How would you design a deprecation workflow for exchange v1 without abruptly breaking subscribers?

## References

- [RabbitMQ — Exchanges, bindings, and topic routing](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Access Control: configure, write, read, and queue.bind permissions](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Queues: types, declarations, and lifecycle](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — Configuring the Broker and RabbitAdmin](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring Boot — AMQP 0-9-1 and protocol starters](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
