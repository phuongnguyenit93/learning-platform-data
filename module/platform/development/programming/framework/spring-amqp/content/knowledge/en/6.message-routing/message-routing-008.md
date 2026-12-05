# Alternate Exchange for Messages Without Matching Queues

## 1. Lesson objectives

In RabbitMQ, a producer sends a message to an **exchange** with a **routing key**. The exchange uses bindings to locate target queues for the message. If no binding delivers the message to any queue, the message is considered **unroutable** at the routing step. Without a proper handling mechanism, the publisher can easily assume the send succeeded while no consumer can ever receive that message.

An **alternate exchange (AE)** is RabbitMQ's exchange-level fallback mechanism: when an exchange cannot route a message to any queue, the broker attempts to forward the message to the configured backup exchange. AEs are commonly used to collect unrouted messages for configuration audits, business exception handling, or monitoring missed events.

This lesson belongs to the **Message Routing** chapter of the **SPRING_AMQP** module. We use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings as the foundation, then connect them to publisher confirms/returns, retries, dead-lettering, transactions, and observability to build reliable asynchronous systems.

After this lesson, you will be able to:

- Describe accurately the **condition that triggers an alternate exchange**.
- Distinguish an **unroutable** message from messages with no online consumer, processing failures, reject/nack, or expired TTL.
- Declare a primary exchange, alternate exchange, queues, and bindings with Spring AMQP.
- Configure an alternate exchange via an **exchange argument** or a **RabbitMQ policy**, and know when to use each.
- Analyze the interaction between an alternate exchange, `mandatory`, publisher returns, and publisher confirms.
- Design fallback queues, listeners, and monitoring for unroutable messages.
- Test normal routing, fallback routing, and misconfiguration scenarios.

## 2. Core idea: an alternate exchange sits at the routing step

Suppose the Order service emits two types of events:

- `orders.created` already has a binding to the Billing service's queue.
- `orders.archived` has no binding yet.

With a **direct exchange** named `orders.events`, routing key `orders.created` matches the binding of `billing.orders`. However, `orders.archived` does not match; if the exchange has AE `orders.unrouted`, the broker attempts to route the message to this exchange.

```mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] -->|"basic.publish"| E{"Primary exchange<br/>orders.events"}
    E -->|"orders.created<br/>matches binding"| Q["billing.orders"]
    E -->|"orders.archived<br/>no matching binding"| AE["Alternate exchange<br/>orders.unrouted"]
    AE -->|"fanout binding"| FQ["orders.unrouted.q"]
    Q --> C["@RabbitListener<br/>Billing"]
    FQ --> FC["@RabbitListener<br/>Fallback observer"]
```

**Point to remember:** an AE is **a real exchange**. It has a type (direct/topic/fanout/headers), its own bindings, and follows that type's routing rules. It is not a special queue, nor does it create queues automatically.

Conceptual processing sequence:

1. The producer sends a message to the **primary exchange** with a routing key.
2. The broker searches for matching queues based on the primary exchange's bindings.
3. If routed to **at least one queue**, the broker proceeds along the normal path and does not invoke the AE just because other queues did not match.
4. If **no queue matches**, RabbitMQ attempts to route via the designated AE.
5. The AE applies its own bindings to find fallback queues. If there is no path to any final queue, the AE does not by itself guarantee the message is retained.

AEs are especially useful for topic exchanges with many dynamic routing keys, applications running multiple producer/consumer versions, or systems needing to detect unsupported events.

### 2.1. What does "no matching queue" mean?

| Publish scenario | Does primary route to a queue? | Is primary's AE used? |
| --- | --- | --- |
| Direct exchange has binding `orders.created`, publish `orders.created` | Yes | No |
| Same exchange, publish `orders.archived` with no binding | No | Yes, if AE is configured |
| Target queue exists, but **no consumer is online** | Yes | No |
| Queue has a consumer, but consumer is busy and prefetch is full | Yes | No |
| Message entered queue, then listener throws exception and rejects/nacks | Already in queue | Not AE's responsibility; check DLX/requeue |
| Message expires via TTL or is dropped by queue limits | Already in queue | Not an AE trigger condition; check dead-letter policy |
| Publish to a non-existent exchange name | Never reaches that exchange's routing step | No; broker may raise a channel error because the exchange does not exist |

A critical fact: **"having a queue" does not mean "having an active consumer"**. If a queue received the message while no consumer is running, the message stays in the queue (subject to policies and storage limits) and does not move to the AE.

### 2.2. AE differs from the default exchange and exchange-to-exchange bindings

RabbitMQ provides the **default exchange** (empty string name `""`) to send directly to queues by queue name. The default exchange has built-in semantics and is not an application-created exchange to attach arbitrary alternate exchanges to.

Exchange-to-exchange bindings also build multi-stage topologies, but they are used for **explicit binding-based routing**. An AE triggers because **the primary exchange failed to route the message**. Do not use these two mechanisms interchangeably.

## 3. Choosing the alternate exchange type

An AE can be any exchange type RabbitMQ supports. Its type directly governs how fallback messages reach queues.

| AE type | Typical behavior | Example |
| --- | --- | --- |
| **Fanout** | Ignores routing key; delivers to every queue bound to the AE | Collect all unroutable messages into one observation queue |
| **Direct** | Accepts only into queues whose binding key matches the forwarded routing key | Separate fallback groups by exact routing key |
| **Topic** | Applies `*` and `#` wildcards on dot-delimited routing keys | Route `orders.*` to one queue and other keys by pattern |
| **Headers** | Routes based on headers per binding arguments | Rules driven by metadata instead of routing keys |

When the goal is **never missing a message that needs inspection**, the simplest choice is usually a **fanout AE** pointing to a durable fallback queue. If you need separate buckets by event name, you can use a direct/topic AE with sufficiently broad bindings; be sure to test non-matching routing keys because an AE can also fail to route.

You can build multi-level fallbacks by configuring an AE on another backup exchange, though this increases diagnostic complexity. Avoid exchange loops or deep AE chains without an explicit requirement; verify broker routing behavior in integration tests.

## 4. Two ways to configure an alternate exchange in RabbitMQ

RabbitMQ supports attaching an AE to an exchange via an **exchange declaration argument** or a **policy**.

### 4.1. Configuring via an exchange argument

When declaring the primary exchange, pass an argument with key **`alternate-exchange`** and value equal to the backup exchange name. Example using the RabbitMQ Java client:

```java
Map<String, Object> arguments = Map.of(
        "alternate-exchange", "orders.unrouted"
);

channel.exchangeDeclare(
        "orders.events",
        "direct",
        true,   // durable
        false,  // autoDelete
        arguments
);
```

In Spring AMQP, you can use the `DirectExchange` constructor accepting `Map<String, Object>` to express the same thing. Note that the `alternate-exchange` argument is applied **to the primary exchange**; it does **not** declare the alternate exchange or fallback queue for you.

The argument becomes part of the declared exchange's definition. When an exchange with the same name already exists with incompatible settings, the broker can reject redeclaration (e.g., `PRECONDITION_FAILED`). Avoid changing arguments casually when multiple application instances share the topology.

### 4.2. Configuring via a RabbitMQ policy

A policy attaches an alternate exchange to exchanges matching a name pattern, which is often more convenient when you want to change fallback routing through operational configuration without redeploying applications.

Illustrative example with the RabbitMQ CLI in a Unix shell:

```bash
rabbitmqctl set_policy -p / --apply-to exchanges AE_ORDERS "^orders[.]events$" '{"alternate-exchange":"orders.unrouted"}'
```

Notes when applying:

- The policy must target the **right vhost** and apply to **exchanges**.
- The regex must match the **primary exchange** name. The pattern `^orders[.]events$` targets `orders.events` specifically.
- The alternate exchange `orders.unrouted` and its binding to a fallback queue must still exist.
- CLI syntax can be verified with `rabbitmqctl help set_policy` on your actual RabbitMQ version; other administrative setups can use the Management UI or HTTP API.
- If the primary exchange already has an `alternate-exchange` argument set by the client, **client-provided arguments typically take precedence over regular policies for the same key**. Therefore, do not use both mechanisms simultaneously with different AE names expecting the policy to override the argument.

**Operational choice:** prefer policies when an organization wants centralized fallback management that can change without editing exchange declaration code; use arguments when the topology is an explicit contract inside the application and its declaration lifecycle is tightly controlled. Standardize on one authoritative configuration source, especially when deploying multiple instances.

## 5. Spring Boot example: grouping topology with `Declarables`

We will build a complete example with primary direct exchange `orders.events`, fanout AE `orders.unrouted`, one normal queue, and one fallback queue.

### 5.1. Dependency

With Spring Boot, add the Spring AMQP starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

The Spring Boot BOM should manage the Spring AMQP and RabbitMQ Java client versions for your chosen stack. The snippets below describe Spring AMQP over AMQP 0-9-1; do not apply them mechanically to AMQP 1.0, MQTT, or the RabbitMQ Stream protocol.

### 5.2. Declaring primary, alternate, queues, and bindings

```java
package example.messaging;

import java.util.Map;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRoutingTopology {

    public static final String PRIMARY = "orders.events";
    public static final String ALTERNATE = "orders.unrouted";

    public static final String BILLING_QUEUE = "billing.orders";
    public static final String FALLBACK_QUEUE = "orders.unrouted.q";

    public static final String CREATED_KEY = "orders.created";

    @Bean
    public Declarables orderRoutingResources() {
        // "alternate-exchange" is an argument of PRIMARY.
        DirectExchange primaryExchange = new DirectExchange(
                PRIMARY,
                true,
                false,
                Map.of("alternate-exchange", ALTERNATE));

        // Fanout gives every key unroutable on PRIMARY
        // a chance to enter the fallback queue.
        FanoutExchange alternateExchange =
                new FanoutExchange(ALTERNATE, true, false);

        Queue billingQueue =
                QueueBuilder.durable(BILLING_QUEUE).build();

        Queue fallbackQueue =
                QueueBuilder.durable(FALLBACK_QUEUE).build();

        Binding normalBinding = BindingBuilder.bind(billingQueue)
                .to(primaryExchange)
                .with(CREATED_KEY);

        Binding fallbackBinding = BindingBuilder.bind(fallbackQueue)
                .to(alternateExchange);

        return new Declarables(
                primaryExchange,
                alternateExchange,
                billingQueue,
                fallbackQueue,
                normalBinding,
                fallbackBinding);
    }
}
```

Once `RabbitAdmin` declares these successfully, the broker has one normal route and one backup route:

```mermaid
flowchart TB
    P["orders.events<br/>direct, durable"] -->|"orders.created"| B["billing.orders<br/>durable"]
    P -.->|"alternate-exchange"| A["orders.unrouted<br/>fanout, durable"]
    A -->|"fanout binding"| F["orders.unrouted.q<br/>durable"]
```

**Do not misinterpret the role of `Declarables`:** it merely groups `Exchange`, `Queue`, and `Binding` objects for management. `RabbitAdmin` performs the actual declarations on RabbitMQ. If the application does not scan this configuration, auto-declaration is disabled, or the user lacks configure permissions on the vhost, having `@Bean Declarables` does not prove the topology exists on the broker.

### 5.3. Option using a policy instead of an exchange argument

If your organization uses the policy from Section 4.2 as the AE source, change just one line on the primary exchange:

```java
DirectExchange primaryExchange =
        new DirectExchange(PRIMARY, true, false);
// Do not provide Map.of("alternate-exchange", ALTERNATE)
// when AE is managed via policy.
```

This snippet is a **replacement** for the `primaryExchange` definition inside `orderRoutingResources()`, not an extra bean with the same name. When switching from a hardcoded argument to a policy on an **already existing exchange**, plan the migration to avoid declaration conflicts. On a live production broker, never delete an exchange or queue just to make redeclaration pass.

### 5.4. Connection, confirms, and returns configuration

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

- `publisher-confirm-type: correlated` enables correlated publisher confirms in Spring AMQP.
- `publisher-returns: true` and `template.mandatory: true` let the application observe cases where the broker could not route a message to any queue under AMQP/RabbitMQ semantics.
- **If the primary exchange does not route, yet the AE routes to the fallback queue, the message has a destination queue**; do not expect a publisher return simply because the primary exchange matched no binding.
- `acknowledge-mode: auto` is Spring container's mode that automatically ACKs after successful handling; it differs from RabbitMQ client-level `autoAck/noAck`.
- Default `guest` credentials usually work only from localhost under RabbitMQ's default configuration; deployed environments need dedicated accounts.

If your application has multiple publishers, configure confirm/return callbacks centrally so one component does not accidentally overwrite another component's callback. Verify exact property names and options against your project's Spring Boot release.

## 6. Publishing messages and observing fallback

### 6.1. Publisher using `RabbitTemplate`

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventsPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventsPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderRoutingTopology.PRIMARY,
                OrderRoutingTopology.CREATED_KEY,
                orderId);
    }

    public void publishUnsupportedEvent(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderRoutingTopology.PRIMARY,
                "orders.archived", // No binding on PRIMARY yet
                orderId);
    }
}
```

With the topology from Section 5:

- `publishCreated("ord-001")` goes into `billing.orders`.
- `publishUnsupportedEvent("ord-002")` matches no binding on `orders.events`, so RabbitMQ tries `orders.unrouted`; since the AE is a fanout with a fallback binding, the message goes into `orders.unrouted.q`.

Calling `convertAndSend` without throwing **does not by itself prove** that consumers on either the normal queue or fallback queue processed the message. When high reliability is required, track confirms/returns, attach message IDs, and implement deliberate retry logic.

### 6.2. Consumers for the normal queue and fallback queue

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListeners {

    @RabbitListener(queues = OrderRoutingTopology.BILLING_QUEUE)
    public void handleCreated(String orderId) {
        // Payment processing must guard against duplicate processing.
        System.out.println("Billing order: " + orderId);
    }

    @RabbitListener(queues = OrderRoutingTopology.FALLBACK_QUEUE)
    public void handleUnroutable(String orderId) {
        // Record to analyze unsupported keys.
        // Do not automatically handle as orders.created.
        System.out.println("Unroutable order event: " + orderId);
    }
}
```

This example uses `String` payloads for easy observation. In production systems, the fallback listener can accept `org.springframework.amqp.core.Message` to inspect raw body and metadata, or use a converter for an event envelope containing `eventId`, `eventType`, `occurredAt`, and `schemaVersion`.

An operational note: a fallback queue often holds **many unexpected message types**, so do not force every payload to deserialize into one event's strict DTO. If conversion fails before the listener is invoked, the message may be rejected or enter an error loop depending on configuration. Consider consuming raw `Message`, persisting essential details, and classifying offline.

### 6.3. Tracking publisher confirms and returns

Example configuring centralized callbacks on the Spring Boot-provided `RabbitTemplate`:

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PublishDiagnostics {

    public PublishDiagnostics(RabbitTemplate template) {
        template.setConfirmCallback((correlationData, ack, cause) -> {
            if (!ack) {
                System.err.println("Broker nacked publish: " + cause);
            }
        });

        template.setReturnsCallback(returned -> {
            System.err.println(
                    "Returned: exchange=" + returned.getExchange()
                    + ", routingKey=" + returned.getRoutingKey()
                    + ", replyText=" + returned.getReplyText());
        });
    }
}
```

This is a minimal callback example; in production, use structured logging, metrics, and `CorrelationData`/event IDs for tracing, while ensuring only one component registers callbacks on the shared template.

Interpreting the signals accurately:

- **Publisher confirm ACK:** the broker processed the publish under publisher-confirm guarantees; it does not confirm that a listener ran successfully, nor does it reveal whether the message landed in the normal queue or the fallback queue.
- **Publisher confirm NACK:** the broker could not confirm the publish within confirm scope; evaluate retry options.
- **Publisher return:** the message was reported unroutable to any queue under `mandatory` rules. When an AE successfully routes to a fallback queue, it **does not trigger a return just because the primary missed**.
- **Consumer ACK:** the listener completed processing per the configured ACK mode. It is independent of publisher confirms.

If the network drops while awaiting a confirm, the publisher may not know whether the broker received the message. Retrying can cause duplicates, so use event IDs, idempotency, and (where appropriate) the outbox pattern to minimize lost or duplicated events.

## 7. Scenario matrix: primary, alternate, and mandatory

Assume:

- Primary `orders.events` is a direct exchange with binding `orders.created` → `billing.orders`.
- Alternate `orders.unrouted` is a fanout exchange with binding → `orders.unrouted.q`.
- Publisher uses `mandatory=true` and correlated confirms.

| Publish | Primary route | AE route | What operators should observe |
| --- | --- | --- | --- |
| `orders.created` | `billing.orders` | Not needed | Message enters normal queue; confirm can ACK once broker accepts publish |
| `orders.archived` | No | `orders.unrouted.q` | Message enters fallback; do not expect a return just because primary binding missed |
| `orders.created` while Billing listener is offline | `billing.orders` | Not needed | Message waits in queue; AE does not address offline consumers |
| `orders.archived` with fallback queue unbound | No | No target queue in fallback | Message risks being unstored; inspect returns/final routing path and test `mandatory` |
| Publish to non-existent `orders.missing` | No valid exchange | Not applicable | Publish/protocol error; `orders.events` AE never intervenes |
| `orders.created` entered queue, then consumer rejects without requeue | Already routed | Not applicable | Check the **queue's** DLX, not the exchange's AE |

**Avoid false conclusions from confirms:** RabbitMQ can confirm a publish without proving the message entered the business-intended queue. In the fallback case, the message was "accepted and routed by the broker," yet it may still represent a **contract error** because the routing key is unsupported. Measure fallback queue ingress separately.

## 8. How do an alternate exchange and a dead-letter exchange differ?

These two mechanisms are often confused because both involve a secondary exchange acting as a "side path."

| Criterion | Alternate exchange (AE) | Dead-letter exchange (DLX) |
| --- | --- | --- |
| Attached to | **Primary exchange** via `alternate-exchange`/policy | **Source queue** via `x-dead-letter-exchange`/policy |
| Trigger point | **Exchange finds no destination queue when routing** | Message **already entered a queue**, then is dead-lettered by conditions like reject/nack without requeue, TTL expiration, queue length limit, or quorum queue delivery-limit |
| Typical goal | Capture messages unroutable due to routing key/binding mismatch | Capture failed, expired, or evicted messages per policy |
| Needs fallback exchange/queue? | Yes; AE must route to a receiving queue | Yes if you want to retain dead letters; DLX must route to a receiving queue |
| Relation to consumer ACK | Independent of listener ACK | Reject/nack without requeue is one of the triggers |
| Common metadata | Routing key, message ID, application headers | May include dead-letter headers such as `x-death` |
| Example | `orders.archived` matches no primary binding | `orders.created` entered Billing queue but was rejected without requeue |

```mermaid
flowchart LR
    P["Publisher"] --> E["orders.events"]
    E -->|"routable"| Q["billing.orders"]
    E -.->|"unroutable"| AE["Alternate exchange"]
    AE --> UQ["Unrouted queue"]
    Q -->|"consumer reject / TTL ..."| DLX["Dead-letter exchange"]
    DLX --> DLQ["Dead-letter queue"]
```

**Do not assume messages in an AE carry the `x-death` header.** An AE is an exchange-level fallback routing step; dead-lettering is a broker action triggered from a queue. If you need to know why a message entered fallback, rely on **its arrival in the fallback queue**, the event envelope, and logged routing info rather than assuming DLX metadata exists.

A system can use both at the same time:

- **AE** handles event types or routing keys that currently have no subscribing queue.
- **DLX/DLQ** handles events that entered a business queue but could not finish processing.
- **Retries** handle transient errors via interceptors/backoff or retry topologies.
- **Publisher confirms/returns** observe the publishing side.
- **ACK and idempotency** keep the consuming side safe.

They address different failure points along the asynchronous pipeline.

## 9. Organizing fallback safely in real applications

### 9.1. Choose durability and retention deliberately

A durable fallback queue can hold unsupported messages, yet **a durable queue alone does not protect messages against every failure**. To raise reliability, examine message persistence, publisher confirms, queue type, retry strategy, and broker storage. If a fallback queue grows unchecked with nobody processing it, the system can face disk/memory pressure.

Define:

- **Owner**: who is responsible for inspecting and triaging unroutable messages?
- **SLO/alerts**: how many fallback messages are abnormal? Alert on ingress rate, queued count, or message age.
- **Retention**: how long to keep them, whether to purge or archive to audit storage?
- **Replay/redrive**: after fixing bindings, how will old messages be republished, and could that cause duplicates?
- **Security**: fallback queues may hold payloads from multiple domains; who is authorized to read payloads and metadata?

### 9.2. Do not replay blindly

A message can land in fallback because a producer sent the wrong routing key, a consumer service has not deployed its new topology yet, or a binding was misconfigured. If a worker blindly reads fallback and **immediately republishes the exact same message to primary**, it can create an infinite loop:

```mermaid
flowchart TD
    P["Primary exchange<br/>no matching binding"] --> A["Alternate exchange"]
    A --> F["Fallback queue"]
    F --> W["Fallback worker"]
    W -->|"republish with exact same key"| P
```

To redrive safely:

1. Identify root cause (missing binding, contract version mismatch, wrong routing key, or unsupported event).
2. Fix the topology or repair data before replaying.
3. Track event IDs and redrive counts; prevent duplicate business side effects.
4. Rate-limit replay and cap attempts so you do not create secondary backlogs.
5. For events intentionally unsupported by design, archive or discard by policy rather than retrying forever.

### 9.3. Split fallback queues by domain when needed

A shared fanout AE is convenient for visibility, yet it mixes payloads from multiple domains. For larger systems, consider:

- Separate AEs and fallback queues per domain (orders, inventory, payments).
- A topic/direct AE with structured bindings if fallback messages need routing-key categorization.
- Separate queues per tenant or sensitivity tier if strict access control is required.
- Keeping DLQs separate from fallback queues so **unroutable messages** do not mix with **processing failures**.

Even a fallback queue with an attached consumer can accumulate messages if payloads are malformed or the consumer stops. Monitoring fallback queue health and processing errors is therefore mandatory.

## 10. Topology lifecycle and deployment considerations

### 10.1. `RabbitAdmin` and resource creation

With properly configured Spring Boot, `RabbitAdmin` can automatically declare exchanges, queues, and bindings from `Declarables` beans. For this to succeed:

- The `@Configuration` class is scanned/imported by Spring.
- The RabbitMQ connection targets the right host, vhost, and credentials.
- The user holds `configure`, `write`, and `read` permissions appropriate for the operations.
- `RabbitAdmin` exists, auto-declaration is enabled, and `Declarable` beans are permitted for that admin instance.
- Existing exchanges and queues do not conflict in properties or arguments.

When the broker restarts or the connection recovers, the admin can redeclare topology; this does **not** fix a misspelled `alternate-exchange` reference or conflicting binding configuration. Reconnect events also do not guarantee that messages sent during an outage were received.

### 10.2. Changing an AE in production

If you must migrate fallback from `orders.unrouted` to a new exchange:

1. Check whether the AE is managed by a **policy** or a **client x-argument**.
2. Create the new exchange, binding, and queue and verify routing first.
3. If using a policy, update the policy on the right vhost/pattern and verify precedence; if using arguments in code, plan a topology rollout/migration to avoid `PRECONDITION_FAILED`.
4. Monitor both old and new fallback queues during transition.
5. Drain any backlog and clean up permissions before retiring old resources.

Never delete a primary exchange or a queue holding messages just to make redeclaration "succeed."

### 10.3. The broker does not infer fallback from queue names

Names like `orders.dead`, `orders.unrouted`, and `orders.fallback` are purely conventions. RabbitMQ requires an actual argument/policy on the primary exchange and a **binding** on the AE. Naming something "alternate" has zero routing effect without proper configuration.

## 11. Observability and diagnostics

In the RabbitMQ Management UI (when enabled), inspect:

- **Exchanges:** primary `orders.events` with type direct, alternate `orders.unrouted` with type fanout; primary's alternate setting (active argument or effective policy).
- **Bindings:** key `orders.created` from primary to `billing.orders`; binding from alternate to `orders.unrouted.q`.
- **Queues:** ready/unacked counts, consumer count, and enqueue/dequeue rates of the fallback queue.
- **Connections/channels:** exchange/queue declaration errors and publisher/consumer states.
- **Logs/metrics:** `PRECONDITION_FAILED`, `NOT_FOUND`, publisher returns, publisher confirms, and reconnect events.

In a test environment with RabbitMQ CLI access:

```bash
rabbitmqctl -p / list_exchanges name type durable arguments
rabbitmqctl -p / list_bindings source_name destination_name routing_key
rabbitmqctl -p / list_queues name consumers messages_ready messages_unacknowledged
rabbitmqctl -p / list_policies
```

Depending on broker version, CLI columns may vary; check `rabbitmqctl help` or use your broker's Management UI/API. Replace `/` in the example with your environment's vhost if different.

### 11.1. Questions to ask when fallback volume spikes

- Did a new producer start emitting an unsupported event type or routing key?
- Did a recently deployed service alter binding keys, exchange types, or vhosts?
- Was a target queue deleted or a binding lost after a topology change?
- Does the primary exchange still have the right AE argument or policy?
- Does the fallback queue have active consumers, and are they succeeding?
- Is the fallback rate spiking from business errors or version mismatches across services?

Correlate spikes with deployment timestamps and event IDs. Do not just scale up fallback consumers if the root cause is an accidentally deleted primary binding.

## 12. Hands-on verification lab with local/test RabbitMQ

Use the code from Sections 5 and 6 against a test RabbitMQ broker. Never delete or mutate bindings on a production environment.

### Step 1 — Verify topology

Start the application; in the Management UI verify the exact two exchanges, two queues, and two bindings described above. Confirm `orders.events` has `alternate-exchange` set to `orders.unrouted` or that the matching policy is active.

### Step 2 — Send a supported event

Call:

```java
orderEventsPublisher.publishCreated("ord-001");
```

Observe `billing.orders` receiving the message and the Billing listener handling it. The fallback queue does not grow because the event routed normally.

### Step 3 — Send an unsupported event

Call:

```java
orderEventsPublisher.publishUnsupportedEvent("ord-002");
```

Expect the message to enter `orders.unrouted.q`. If the fallback listener is running, the message may be consumed immediately so queue depth will not visibly stay high; check listener logs, management publish/deliver rates, or pause the fallback listener in the lab to observe it.

### Step 4 — Compare with an offline consumer

Pause the Billing listener while keeping the queue and binding intact; publish `orders.created`. Expect the message to **wait inside `billing.orders`** and **not move to the AE**. This experiment proves AE depends on **routing**, not **consumer availability**.

### Step 5 — Test missing fallback binding

In the test broker, temporarily remove the binding from `orders.unrouted` to `orders.unrouted.q`, then publish `orders.archived`. Observe having no destination queue and the `mandatory`/returns signals in your stack. Restore the binding afterward.

Note: if `RabbitAdmin` redeclares upon reconnect or restart, a manually deleted binding might reappear; inspect broker state before interpreting results.

### Step 6 — Compare with DLX

Create a separate DLX path on a business queue and configure a test listener to reject without requeue. Send `orders.created`, which routes cleanly into the queue. Processing failures must go through the **queue's DLX**, not through the AE simply because the listener threw an exception.

### Step 7 — Summarize results

Fill in the table after testing:

| Case | Routing key | Binding on primary | Expected outcome | Observed outcome |
| --- | --- | --- | --- | --- |
| Normal | `orders.created` | Yes | Billing queue/consumer | ... |
| Unroutable | `orders.archived` | No | Fallback queue | ... |
| Consumer offline | `orders.created` | Yes | Waits in Billing queue | ... |
| Fallback unbound | `orders.archived` | No | No destination queue; inspect returns | ... |
| Consumer reject | `orders.created` | Yes | Follows queue requeue/DLX | ... |

Never rely on a single `send success` log. Combine broker queue counts, return/confirm callbacks, and consumer logs to verify the actual path.

## 13. Design checklist

| Question | Answer to verify |
| --- | --- |
| What type is the primary exchange? | Direct/topic/fanout/headers with appropriate bindings |
| Where is the AE configured? | Primary `alternate-exchange` argument or policy applied to primary |
| What is the AE exchange? | Name, type, durability, and bindings |
| Does fallback have a real queue? | Existing queue and binding from AE to that queue |
| Must all unroutable messages be retained? | Decide persistence, confirms, capacity, retention, and read access |
| What happens when producers emit a new key? | AE routes to fallback; alerts and owner exist |
| Does an offline consumer trigger the AE? | No, as long as primary still routes to the queue |
| Where do processing failures go? | Retry/requeue/DLX per queue and listener policy |
| Does the publisher use confirms/returns? | Clearly define what they do and do not confirm |
| Is there a redrive loop risk? | Bound replay attempts; fix root cause before replaying |
| Are there multiple brokers/vhosts/admins? | Scope each topology and policy accurately |
| How do you verify after deployment? | Integration tests for normal/unroutable paths and fallback queue alerts |

## 14. Self-assessment questions

1. Primary exchange `orders.events` binds `orders.created` → `billing.orders`. If no Billing consumer is online while the queue still exists, will `orders.created` move to the alternate exchange? Explain.
2. Why is merely declaring a queue named `orders.unrouted.q` insufficient to catch messages that have no matching binding?
3. A publisher enables `mandatory=true` and sends `orders.archived`, which misses the primary exchange yet is forwarded by the AE to the fallback queue. Why should you not expect a publisher return just because primary did not match?
4. If you declared `alternate-exchange` via an exchange argument while operations simultaneously applied a policy pointing to a different AE, which configuration source typically takes precedence?
5. Describe the difference between an **unroutable message** and a **message rejected by a listener without requeue**, and identify which exchange type handles each.
6. Why is a publisher confirm ACK not proof that a message entered `billing.orders` rather than `orders.unrouted.q`?
7. When fallback queue depth spikes unexpectedly, in what order should you check producer event types, bindings, policies, listeners, and processing speed?
8. What can happen if a fallback worker republishes messages with their original routing key back to the primary exchange without fixing bindings first? Name mitigations.

**Key takeaway:** **An alternate exchange handles routing failures at the exchange level**: when the primary exchange delivers a message to zero queues, RabbitMQ attempts forwarding to the AE. Properly declaring the AE and fallback queue/binding helps surface unsupported events, yet it does not replace publisher confirms, returns, retries, DLX, consumer ACKs, or idempotency. In Spring AMQP, declare the topology clearly, test both normal and fallback paths, and monitor the fallback queue as an important indicator of message-contract health.
