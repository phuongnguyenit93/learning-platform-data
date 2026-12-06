# Designing Queue Names and Ownership Across Services in RabbitMQ

## 1. Lesson Objectives

In the **Queues** chapter, a key architectural question arises whenever multiple services share RabbitMQ: **who has the right to name, create, configure, read, and delete a queue?** If both sending and receiving applications couple tightly to queue names, renaming a queue or adding a new consumer forces coordinated deployments. If every service declares the same queue with conflicting parameters, RabbitMQ can close channels with `PRECONDITION_FAILED`.

This lesson focuses on **queue naming conventions** and **design/operational ownership**. It belongs to module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` for building asynchronous messaging systems with exchanges, queues, bindings, routing, and Java/Spring AMQP; queue decisions also tie into publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

After this lesson, you will be able to:

1. Propose stable, searchable queue names aligned with RabbitMQ resource naming rules.
2. Distinguish the **queue-owning service**, the **event-publishing service**, and the **topology provisioner**.
3. Design each independent consumer group with its own queue, while instances in the same group share one queue for load distribution.
4. Decouple queue names from publishing contracts via meaningful exchanges and routing keys.
5. Configure `configure`, `write`, and `read` permissions scoped by vhost and responsibility.
6. Implement examples in RabbitMQ Java client and Spring AMQP while deciding topology ownership.
7. Plan queue renames, splits, or queue type migrations while managing backlogs and in-flight messages.

**Running scenario:** `Order Service` publishes `orders.created` events. `Billing Service` needs to generate invoices, `Shipping Service` needs to schedule deliveries, and `Audit Service` needs to record history. All three services evolve and deploy independently.

> **Scope:** Concepts are explained under AMQP 0-9-1 and RabbitMQ. Names such as `billing.order-created.q` are **recommended application conventions**, not syntax enforced by the broker.

## 2. "Queue Ownership" Has Three Distinct Meanings

The word **owner** is easily overloaded. Separate these three concepts:

| Concept | Meaning | In the Order → Billing Example |
|---|---|---|
| **Logical / business owner** | Service team responsible for the consumption contract, processing quality, backlog, retries, DLQ, and queue lifecycle | **Billing Service/team** |
| **Declarer / provisioner** | Component executing `queue.declare`, Spring `RabbitAdmin`, Terraform/IaC, HTTP API, or ops scripts | Either **Billing deployment** or **platform team** |
| **Connection owner of an exclusive queue** | Protocol rule: with `exclusive=true`, the queue belongs to the declaring connection and vanishes when that connection drops | **Never used** for long-lived Billing work queues |

**RabbitMQ has no built-in protocol field saying "business owner = Billing Team."** "Owner" in architecture docs is an organizational agreement defining who decides naming, queue attributes, permissions, and change plans.

A **non-exclusive** queue can be used by multiple connections if permissions allow; whoever declares it first **does not gain exclusive ownership**. Never conclude "Order Service is the owner because Order Service called `queueDeclare` first."

### Foundational Rule

**The service consuming a work stream normally owns its queue and bindings. The event-publishing service owns the event contract and published exchange/routing keys.** Physical resource creation can be centralized in an IaC pipeline, yet changes still require clear approval from the logical owner.

This reduces coupling: if Billing changes its replica count, retry policy, or internal queue name, Order Service needs zero code changes as long as the exchange/routing contract holds.

## 3. Designing Topology for Multiple Independent Services

### 3.1. Each Independent Subscriber Owns Its Own Queue

```mermaid
flowchart LR
    O["Order Service<br/>publisher"] -->|"orders.created"| E["orders.events<br/>topic exchange"]
    E -->|"orders.created"| B["billing.order-created.q"]
    E -->|"orders.created"| S["shipping.order-created.q"]
    E -->|"orders.created"| A["audit.order-created.q"]
    B --> B1["Billing replica 1"]
    B --> B2["Billing replica 2"]
    S --> S1["Shipping Service"]
    A --> A1["Audit Service"]
```

In this diagram:

- **Order Service** publishes **once** to exchange `orders.events` with routing key `orders.created`.
- **Billing Service** owns `billing.order-created.q` and its binding to `orders.events`.
- **Shipping Service** owns `shipping.order-created.q`.
- **Audit Service** owns `audit.order-created.q`.
- Both Billing replicas **share the same queue**: each delivery goes to one competing consumer, and failed deliveries can be redelivered.

A single publish can route to **all three queues**, each holding its own copy to process at its own pace. If Billing and Audit both consumed **one queue**, they would **compete for load** rather than each receiving every event.

### 3.2. Exchanges and Routing Keys Are the Public Contract; Queues Are Subscriber Details

| Component | Example | Who Typically Decides? | Should the Publisher Know? |
|---|---|---|---|
| Event publishing exchange | `orders.events` | Event-publishing team and platform admins | **Yes** |
| Routing key | `orders.created` | Event-publishing team per public contract | **Yes** |
| Event schema/type | `order.created.v1` | Publishing team, coordinating breaking changes with consumers | **Yes** |
| Billing's receiving queue | `billing.order-created.q` | **Billing Service/team** | **No need** |
| Billing's binding | `orders.events` + `orders.created` → Billing queue | **Billing Service/team** or IaC per owner | **No need** |
| Billing's retry/DLQ | `billing.order-created.dlq` | **Billing Service/team** with platform | **No need** |

Well-integrated systems let publishers **remain unaware of current subscribers**. When Shipping later needs the event, Shipping simply adds its own queue and binding; Order Service keeps using the same exchange and routing key.

### 3.3. When Should You Send Directly by Queue Name?

The default exchange `""` automatically binds every queue by **its exact queue name**:

```java
channel.basicPublish("", "billing.order-created.q", properties, body);
```

This makes sense for demos, explicit point-to-point commands targeting a designated queue, or `replyTo` responses. However, for **public events shared across services**, having publishers hardcode queue names creates tight coupling: renaming a queue breaks publishers, and new subscribers cannot easily plug in.

For events like `orders.created`, prefer **named exchanges + business routing keys + consumer-owned bindings**.

## 4. Technical Rules for Queue Naming

Per RabbitMQ:

- Queue names are UTF-8 strings capped at **255 bytes** (not necessarily 255 characters for multi-byte text).
- Names beginning with **`amq.`** are reserved by RabbitMQ for internal resources. Applications declaring names in this prefix can receive `ACCESS_REFUSED (403)`.
- Queues can use client-chosen names or **broker-generated names** via `queueDeclare("", ...)`.
- Queues are scoped within a **vhost**; identical names in two vhosts refer to distinct queues.

### 4.1. Recommended Naming Convention for Long-Lived Queues

A manageable pattern:

```text
<consumer-domain>.<capability-or-event>.<purpose>[.vN].q
```

Meaningful segments:

| Segment | Purpose | Examples |
|---|---|---|
| `consumer-domain` | Identifies responsible consuming domain | `billing`, `shipping`, `audit` |
| `capability-or-event` | Event or work group handled | `order-created`, `payment-settled` |
| `purpose` | Distinguishes processing pipeline | `worker`, `notifications`, `reconciliation`; optional if name is already clear |
| `vN` | Separates topology only on incompatible migrations | `v2` |
| `.q` | Visual marker in observability tools | `.q`; per organizational standard |

Good examples:

```text
billing.order-created.q
shipping.order-created.q
audit.order-created.q
billing.order-created.dlq
billing.order-created.retry.q
billing.payment-settled.reconciliation.q
```

**Do not treat queue names as event schema versions.** Upgrading from `order.created.v1` to `order.created.v2` can be handled in the same queue if schemas remain contract-compatible. Add a `.v2` suffix only when requiring **separate lifecycle, config, throughput isolation, or migration**.

### 4.2. Criteria for Operationally Sound Names

1. **Identify the responsible consumer group** in the name or an explicit ownership registry.
2. **Reflect purpose**—avoid `queue1`, `messageQueue`, `rabbitmqQueue`, or `temp` for long-lived production queues.
3. **Stay consistent**: ASCII lowercase, dots for hierarchy, hyphens within phrases; avoid special characters, spaces, and mixed case.
4. **Stay stable across deployments**: never embed pod IDs, hostnames, or build numbers in shared work queues.
5. **Never embed secrets/PII**, personal emails, session tokens, or sensitive user IDs.
6. **Support observability and policies**: structured clearly enough to write regexes for TTL, DLX, queue limits, or permissions.
7. **Keep concise** and collision-free within the vhost namespace.
8. **Maintain ownership metadata outside the name**: names hint at ownership, while docs/IaC/repos and permissions enforce who is responsible.

Parseable names also cut mistakes across logs, alerts, dashboards, and RabbitMQ Management UI.

### 4.3. Misleading Names to Avoid

| Name | Problem | Replace With |
|---|---|---|
| `orders.created.q` | Does not say which service subscribes; tempts multiple teams to share | `billing.order-created.q`, `audit.order-created.q` |
| `order-service-to-billing` | Couples a specific publisher into the name, hindering producer changes | `billing.order-created.q` |
| `billing-queue-2026-11-28-01` | Spawns new queues per deploy, abandoning old backlogs | `billing.order-created.q` |
| `billing.order-created.pod-7c4` | Creates per-instance queues when competing consumers was intended | One shared `billing.order-created.q` |
| `amq.billing.queue` | `amq.` prefix is reserved | `billing.order-created.q` |
| `all-services.orders.q` | Multiple services on one queue steal messages from each other | Separate queue per logical subscriber |
| `prod.billing.order-created.q` in vhost `/prod` | Redundant environment prefix, inflates name length | `billing.order-created.q` inside environment vhost |

Putting `prod` in a name is not a protocol error, yet pick **one** clear isolation strategy. When dedicated vhosts already separate environments, repeating the environment prefix on every queue is usually unnecessary.

## 5. Isolate Environments via Vhosts, Not Name Prefixes

A RabbitMQ vhost is an **isolated logical namespace** for exchanges, queues, bindings, and permissions. For example:

```text
vhost: /shop-dev
  orders.events
  billing.order-created.q
  audit.order-created.q

vhost: /shop-prod
  orders.events
  billing.order-created.q
  audit.order-created.q
```

`billing.order-created.q` is valid in both vhosts and refers to two separate resources. A connection targets **one** vhost; messages cannot accidentally route from `/shop-dev` directly to a queue of the same name in `/shop-prod`.

**Vhost separation isolates names and permissions**, though it does not create hard physical isolation of CPU, RAM, or disk when two vhosts share one broker node/cluster. Workloads needing strict resource or security isolation require separate clusters, quotas, and operational controls.

Deployment contracts should always specify the pair **`(vhost, queueName)`**, along with exchange/routing key, queue type, and owner. When debugging "queue not found" or "missing messages," check the vhost first.

## 6. Responsibility Matrix: Who May Change What?

Below is a **recommended ownership model**, not a broker-enforced rule:

| Task | Order Service (Publisher) | Billing Service (Consumer) | Platform / IaC |
|---|---|---|---|
| Define schema `order.created.v1` | **Primary owner**, coordinates changes | Evaluates compatibility | Supports registry |
| Define exchange `orders.events` | Proposes/publishes contract | Consumes per contract | Declares and governs per agreement |
| Define `billing.order-created.q` | No say | **Primary owner** | May provision via IaC |
| Decide binding `orders.created` → Billing queue | Announces routing contract | **Primary owner** | May deploy |
| Tune Billing concurrency/prefetch | Never edits | **Primary owner** | Sets resource guardrails |
| Configure Billing retry/DLQ | Does not own by default | **Primary owner** | Applies policies, operates DLX |
| Monitor Billing Ready/Unacked | Checks end-to-end during incidents | **Directly responsible** | Alerting infrastructure |
| Rename/delete Billing queue | Consulted if SLA/contract impacted | **Proposes, ensures migration** | Controls change |
| Manage vhosts, credentials, TLS, policies | Uses issued credentials | Uses issued credentials | **Primary owner** |

### One Owner, Multiple Participants

If topology is declared via Terraform, Helm charts, deployment manifests, or a shared "messaging-infrastructure" repo, **living in a shared repo does not make the platform team responsible for Billing's backlog**. Business ownership stays with Billing; platform executes changes and guards infrastructure.

Conversely, if Billing declares queues in Spring Boot via `@Bean Queue`, Billing must still align with platform on quotas, policies, and zero-downtime changes.

**Document clearly in runbooks:** queue name, vhost, owner team, subscriber service, exchange/binding, queue type, durable/exclusive/auto-delete, DLX/retry, retention/TTL, consumer concurrency, alert routing, and deletion/migration procedures.

### Provisioning Order to Prevent Losing Early Events

On initial deployment, **provision vhost/permissions, exchanges, queues, and bindings before enabling critical publish traffic**. An exchange existing does not mean subscriber queues already receive messages. Publishers can get broker confirms even when messages route nowhere; use `mandatory`/returns, unroutable monitoring, and topology checks before opening traffic.

If a new subscriber joins **after** Order already emitted millions of events, the new queue only receives events routed to it **after its binding becomes active**. RabbitMQ does not replay history from exchanges; if backfilling is needed, use a historical data source or a pre-designed replay pipeline.

## 7. Security: Logical Ownership vs. Real AMQP Permissions

RabbitMQ enforces access control per **vhost** using three permission regexes: **`configure`**, **`write`**, **`read`**. Prefixing a queue with `billing.` **does not automatically grant Billing security ownership**; broker permissions assigned to user/service accounts determine allowed operations.

### 7.1. AMQP 0-9-1 Permission Checks

| Operation | Required RabbitMQ Permission |
|---|---|
| `exchange.declare` | `configure` on exchange |
| `queue.declare` | `configure` on queue |
| `basic.publish` | `write` on exchange |
| `basic.consume`, `basic.get` | `read` on queue |
| `queue.bind` | `write` on target queue **and** `read` on source exchange |
| `queue.unbind` | `write` on target queue **and** `read` on source exchange |
| `queue.purge` | `read` on queue |
| `queue.delete` | `configure` on queue |
| Declaring queue with DLX | Also requires `read` on queue and `write` on DLX at declaration time |

These checks can seem counterintuitive at first: **binding a queue requires `write` on the queue and `read` on the exchange**, not merely `configure` on the queue.

**Passive declaration** has its own permission check semantics depending on RabbitMQ version: in RabbitMQ 4.3.1+, passive declare requires **at least one** permission on the target resource. Never assume `queueDeclarePassive` bypasses access control.

### 7.2. Example of Scoped Permissions

Suppose vhost `/shop-prod` exists with two service accounts:

- `orders-publisher` may only publish to `orders.events`.
- `billing-consumer` may manage `billing.*` queues and bind to `orders.events`.

**Illustrative example** run by an admin on a host/container with RabbitMQ CLI:

```bash
# orders-publisher: only write to exchange orders.events
rabbitmqctl set_permissions -p /shop-prod orders-publisher \
  '^$' '^orders\.events$' '^$'

# billing-consumer: configure billing.* queues, write to queue to bind,
# read queue to consume, and read exchange orders.events to bind.
rabbitmqctl set_permissions -p /shop-prod billing-consumer \
  '^billing\..*\.q$' '^billing\..*\.q$' \
  '^(billing\..*\.q|orders\.events)$'
```

These regexes are a **minimal sample**. In a real system:

- If using `billing.order-created.dlq` with DLX policies, grant suitable permissions for the DLX or let an admin pipeline configure queues/policies.
- If Billing declares its queue with `x-dead-letter-exchange`, the broker also checks `read` on the queue and `write` on the DLX at declare time.
- If the app's `RabbitAdmin` tries to declare `orders.events` too, a Billing account lacking `configure` on exchanges will be rejected; either **pre-provision the exchange** or grant explicit permissions instead of opening `.*` everywhere.
- Regexes match **resource names within each vhost**. Anchors `^` and `$` prevent accidentally granting access to similarly named resources.

**Never share one full-permission account across all microservices.** When every service has `configure=.*`, any service can delete or alter another service's resources, breaking operational isolation.

## 8. Choosing Queue Attributes by Data Responsibility

Good names help identification, yet owners must also pick the right technical properties:

| Need | Suggested Queue Type / Lifecycle | Owner Responsibilities |
|---|---|---|
| Billing work must survive instance restarts | `durable=true`, `exclusive=false`, `autoDelete=false`; classic or quorum as needed | Message persistence, confirms, consumer acks, monitoring |
| Work requiring replication and quorum node fault tolerance | **Quorum queue** (durable, non-exclusive) | Replica/quorum sizing, load limits, redelivery strategy |
| Temporary reply queue per requester | Server-named `queueDeclare("", false, true, true, null)` | RPC timeouts, late replies, loss on disconnect |
| Session-scoped queue for a single consumer instance | `exclusive` or `autoDelete` per contract | Must not store data required across disconnects |
| Retry or dead-letter | Dedicated clearly named queue with matching DLX/routing | Observability, retry caps, poison-message handling |

### 8.1. Queue Names Do Not Determine Queue Type

Two vhosts can both have an identically named `billing.order-created.q` where one is **classic** and the other is **quorum**. **Queue type is a declaration-time property**, controlled via `x-queue-type` or the vhost's default queue type—never inferred from a `.q` suffix.

Switching from classic to quorum **cannot be done by simply redeclaring the same queue with a new type**. You must design a new queue and a verified migration. If a producer or consumer accidentally redeclares an existing queue with incompatible settings, the broker typically returns `PRECONDITION_FAILED (406)` and closes the channel.

### 8.2. Use Policies for Changeable Operational Settings

Settings like dead-letter exchanges, message TTL, and max length should usually be managed via **policies**, avoiding hardcoding `x-arguments` in every app. This lets platform teams tune values without editing code and redeploying services, for parameters RabbitMQ supports updating dynamically.

Example:

```text
Queue:       billing.order-created.q
Retry queue: billing.order-created.retry.q
DLQ:         billing.order-created.dlq

Exchange:    orders.events
Routing key: orders.created

DLX:         billing.errors
DL routing:  order-created.failed
```

The name `billing.order-created.dlq` makes clear the DLQ serves **the Billing consumer**, not a generic "global order DLQ" mixing unrelated failures. Naming aids tracing, while actual policies/bindings govern where failed messages land.

### 8.3. Do Not Confuse Binding Rights with Event Ownership

Billing can bind to receive `orders.created`, yet **that does not authorize Billing to alter the event contract published by Order**. When Order evolves schemas or routing keys, both teams follow compatibility/migration rules. When Billing adjusts its queue or retry setup, Billing acts independently as long as the exchange/routing contract stays unchanged.

## 9. Java Example: Publisher Knows Only the Exchange; Consumer Owns the Queue

This example assumes RabbitMQ runs at `localhost:5672` and **exchange `orders.events` was pre-provisioned** by a topology pipeline or admin account. Publisher and consumer can use **separate credentials**, each properly scoped. Java code uses `com.rabbitmq:amqp-client`.

### 9.1. Consumer/Provisioner Declares Queue and Binding

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class BillingTopology {
    static final String EXCHANGE = "orders.events";
    static final String ROUTING_KEY = "orders.created";
    static final String QUEUE = "billing.order-created.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/shop-prod");
        factory.setUsername(System.getenv("BILLING_RMQ_USER"));
        factory.setPassword(System.getenv("BILLING_RMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("billing-topology");
             Channel channel = connection.createChannel()) {

            // Exchange was pre-declared by admin.
            // Billing creates its own queue without touching Order's exchange.
            channel.queueDeclare(
                    QUEUE,
                    true,   // durable
                    false,  // non-exclusive
                    false,  // non-auto-delete
                    null    // use vhost's default queue type
            );

            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            System.out.println("Billing queue and binding ready: " + QUEUE);
        }
    }
}
```

`channel.queueDeclare(...)` requires `configure` on the queue. `queueBind(...)` requires `write` on the queue and `read` on the exchange. This code is meant for one-time provisioning or consistent redeclarations; never let multiple services declare this queue with mismatched parameters.

If policy requires a **quorum queue**, design it from the beginning and align declarations (e.g., `x-queue-type=quorum` or vhost default queue type), rather than trying to swap it later on an existing queue.

### 9.2. Publisher Sends Only to the Public Contract

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class OrderPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/shop-prod");
        factory.setUsername(System.getenv("ORDER_RMQ_USER"));
        factory.setPassword(System.getenv("ORDER_RMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("orders-publisher");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();

            byte[] payload = """
                    {"eventId":"evt-1001","orderId":"ORD-1001",
                     "occurredAt":"2026-11-28T04:00:00Z"}
                    """.getBytes(StandardCharsets.UTF_8);

            // Knows only the business exchange and routing key.
            channel.basicPublish(
                    "orders.events",
                    "orders.created",
                    true, // mandatory: monitor return if unroutable
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    payload
            );

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed publish");
        }
    }
}
```

**Key point:** The publisher never mentions `billing.order-created.q`. When Audit or Shipping adds its own queue/binding, **`OrderPublisher` needs zero modifications**.

In production code using `mandatory=true`, register a **return listener** to detect publishes that routed to zero queues. **Publisher confirm ACK does not replace mandatory return** and does not prove a consumer completed business processing.

### 9.3. Consumer Receives and Acknowledges After Processing

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class BillingConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/shop-prod");
        factory.setUsername(System.getenv("BILLING_RMQ_USER"));
        factory.setPassword(System.getenv("BILLING_RMQ_PASSWORD"));

        Connection connection = factory.newConnection("billing-consumer");
        Channel channel = connection.createChannel();
        channel.basicQos(10);

        // Do not redeclare queue here if runtime account only has read.
        channel.basicConsume(
                "billing.order-created.q",
                false, // manual ack
                (tag, delivery) -> {
                    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String json = new String(
                                delivery.getBody(), StandardCharsets.UTF_8);

                        // Required: validate, idempotency, and real DB commit.
                        System.out.println("Billing received: " + json);
                        channel.basicAck(deliveryTag, false);
                    } catch (Exception failure) {
                        // Demo: avoid infinite requeue; configure DLX to dead-letter.
                        channel.basicNack(deliveryTag, false, false);
                    }
                },
                tag -> System.out.println("Consumer canceled: " + tag)
        );

        System.out.println("Billing consuming...");
        // Let the service host keep the process alive and close connection on shutdown.
    }
}
```

When two Billing instances run this listener over **two separate connections**, both can consume `billing.order-created.q` because the queue is non-exclusive. Each delivery goes to one instance at a time; consumers need **idempotency** because network errors can trigger redelivery.

> The publisher example uses `PERSISTENT_TEXT_PLAIN` to illustrate persistent delivery mode; for real JSON payloads, build `BasicProperties` with `contentType("application/json")` and appropriate schema metadata. Never treat `System.out.println` as a real business transaction.

## 10. Spring AMQP: Separating Queue Config from Event Publishing

With `spring-boot-starter-amqp`, a consumer service can declare its topology via beans. For example, if Billing is allowed to declare the exchange (in a lab), a complete configuration looks like:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingMessagingTopology {
    @Bean
    TopicExchange ordersEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingOrderCreatedQueue() {
        return new Queue("billing.order-created.q", true, false, false);
    }

    @Bean
    Binding billingBinding(Queue billingOrderCreatedQueue,
                           TopicExchange ordersEvents) {
        return BindingBuilder.bind(billingOrderCreatedQueue)
                .to(ordersEvents)
                .with("orders.created");
    }
}
```

`RabbitAdmin` can declare these beans upon connecting if enabled and permitted. **In strict least-privilege architectures**, if only platform creates `orders.events`, Billing **should not declare that exchange bean via `RabbitAdmin`**. Move exchange declaration to IaC and bind explicitly by exchange name, or let IaC manage queues/bindings too. Logical ownership remains clearly assigned to Billing.

The Spring publisher needs only:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void created(String jsonEvent) {
        rabbitTemplate.convertAndSend(
                "orders.events", "orders.created", jsonEvent);
    }
}
```

Billing listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BillingOrderListener {
    @RabbitListener(queues = "billing.order-created.q")
    void onOrderCreated(String jsonEvent) {
        // Validate, idempotency, commit DB.
        System.out.println("Handle: " + jsonEvent);
    }
}
```

When Spring listener containers use ack mode **`AUTO`**, the container normally acks after the listener succeeds per config; do not confuse this with **AMQP autoAck**, which skips waiting for consumer acks. To control ack/nack manually, configure `MANUAL` and handle on the delivery channel.

### A Note for Multi-Team Environments

If Order Service also declares `billing.order-created.q` as a bean "just to make sure the queue exists," Order and Billing can declare different `durable`, `x-queue-type`, DLX, or TTL values, causing `PRECONDITION_FAILED`. Publishers should depend only on the **exchange/routing key** contract, leaving queues/bindings to the consumer/platform per agreement.

## 11. Safely Renaming Queues, Transferring Ownership, or Changing Queue Type

AMQP has **no in-place queue rename operation**. Changing `billing.order-created.q` to `billing.orders.v2.q` means creating a **new queue** with its own state and backlog. Never simply edit the name in code and immediately delete the old queue.

### 11.1. Sample Migration Procedure

```mermaid
flowchart TD
    A["Old queue billing.order-created.q<br/>holding backlog"] --> B["Create new queue billing.orders.v2.q<br/>and tested binding"]
    B --> C["Choose cutover strategy<br/>preventing duplicates / loss"]
    C --> D["Monitor both queues<br/>Ready, Unacked, Ack, DLQ"]
    D --> E{"Old queue drained<br/>and no dependent publishers/consumers?"}
    E -->|"No"| D
    E -->|"Yes"| F["Remove binding and delete old queue<br/>per approved procedure"]
```

A practical plan:

1. **Record the current contract:** vhost, exchange, routing keys, queue type, durable, arguments/policies, bindings, Ready/Unacked counts, consumer count, and owner.
2. **Create the new queue** with a clear name, desired attributes, and matching DLQ/retry/monitoring. Test permissions and routing in a test environment.
3. **Choose an appropriate cutover.** If both queues are simultaneously bound to the event exchange, **every new publish reaches both queues**, causing duplicate business work if both consumer groups mutate the database. Design around this explicitly rather than assuming it is automatically safe.
4. **Protect business state**: use idempotent consumers, checkpoints/correlation IDs, scheduled producer pauses, or controlled binding switches. If migrating old backlog, use a confirmed forwarding worker (consume-then-republish) with duplicate protection.
5. **Monitor** Ready/Unacked counts, publisher returns/confirms, consumer errors, DLQs, and failure events during transition.
6. **Drain the old queue**, verifying no important backlog and no dependent consumers/producers remain on the old name.
7. **Only after verification**, remove bindings, revoke obsolete permissions/policies, and delete the old queue per change-management procedures.

**Ordering note:** moving messages via a worker consuming the old queue and publishing to the new one creates two separate operations. If the worker publishes successfully yet crashes before acking the old queue, duplicates occur. You need **publisher confirms + manual ack + idempotency**. You cannot promise "exactly once" during a rename.

### 11.2. When Do You Actually Need a New Queue?

| Change | Usually Need a New Queue? | Reason |
|---|---|---|
| Changing Billing consumer replica count | **No** | Replicas consume the existing shared queue |
| Increasing prefetch/concurrency | **No** | Consumer config, not queue identity |
| Backward-compatible event schema update | **Not necessarily** | Can handle via schema/version contract |
| Adding an independent Audit subscriber | **Yes, Audit's own queue** | Audit needs every event independently without competing against Billing |
| Switching classic queue to quorum queue | **Yes, plan a new queue** | Queue type cannot change in place |
| Incompatible `durable`/`exclusive`/`autoDelete` change | **Usually needs migration** | Redeclaring the same name can fail with `406` |
| Changing TTL/DLX via policy | **Usually no** | Policies allow dynamic updates for supported properties |
| Splitting one consumer into two pipelines with different SLAs | **Possibly** | Separate queues isolate backlogs, retries, and quotas |

## 12. Common Naming and Ownership Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Publisher sends cleanly yet Billing sees no messages | Wrong vhost, exchange/routing key, missing binding, or consumer already acked | Check `(vhost, exchange, routing key)`, returns, queue Ready/Unacked |
| Two services consume one queue and each sees only half the events | Accidentally shared one queue as competing consumers | Give each logical subscriber its own queue |
| `PRECONDITION_FAILED (406)` at app startup | Two apps redeclare the same queue with differing attributes | Assign single owner/declarer, standardize arguments, or migrate |
| New queue deployed yet old backlog never drains | Renamed in code while old queue still holds messages | Monitor, drain, and migrate backlog safely |
| `RESOURCE_LOCKED (405)` | Exclusive queue owned by another connection | Use owning connection or switch to non-exclusive shared queue |
| `ACCESS_REFUSED (403)` declaring `amq.*` | Reserved RabbitMQ prefix | Rename without `amq.` prefix |
| `ACCESS_REFUSED` on `queueBind` | Missing `write` on queue or `read` on exchange | Fix permissions in the exact vhost |
| Spring `RabbitAdmin` fails at startup | Runtime app declaring exchanges/queues outside its permissions | Move provisioning to IaC or grant proper permissions |
| Queue builds high Ready count with few consumers | Owner's consumer failing, under-scaled, or bad prefetch/backpressure | Owner checks logs/metrics, scaling, retries, and load limits |
| DLQ misses failed messages | Wrong DLX or binding, missing declare permissions, target missing | Check policies, DLX/routing, and dead-letter path |
| Same queue name behaves differently in dev vs. prod | Different queue types, policies, or bindings across vhosts | Compare actual topology and vhost default queue type |
| Auto-delete queue vanishes unexpectedly | Temporary queue tied to last consumer/connection | Use durable non-exclusive queues for long-lived workloads |

### Quick Diagnostic Checklist

When a service reports not receiving expected messages, inspect in order:

1. **Which vhost?** Are publisher and consumer in the expected topology namespace?
2. **Which exchange and routing key?** Which contract did the publisher use, and are mandatory returns enabled?
3. **Which queue?** Does the queue have the exact name, type, and attributes; who owns/declares it?
4. **Which binding?** Does the exchange actually route to that queue?
5. **Who is consuming?** Is another service competing on the same queue?
6. **What state is the message in?** Ready, Unacked, acked, redelivered, or moved to DLQ?
7. **Are there resource issues?** Backlog depth, disk/memory alarms, prefetch, channel count, access permissions.
8. **Is a migration underway?** Are both old/new bindings active, or was one queue left behind?

## 13. Observability and Ownership Documentation

On a node with RabbitMQ CLI tools and admin permissions, inspect:

```bash
# List queues and key properties in a vhost.
rabbitmqctl list_queues -p /shop-prod name type durable auto_delete \
  messages_ready messages_unacknowledged consumers

# List bindings between exchanges and queues.
rabbitmqctl list_bindings -p /shop-prod source_name \
  destination_name destination_kind routing_key

# Inspect current ACLs in the vhost.
rabbitmqctl list_permissions -p /shop-prod
```

CLI output columns vary across RabbitMQ releases. If a column is unsupported, run `rabbitmqctl help list_queues` or check Management UI; never conclude a queue is missing simply because the CLI rejected a column name.

**Sample ownership record** for docs/IaC:

```yaml
# Architectural documentation example, not a direct RabbitMQ config file.
vhost: /shop-prod
queue: billing.order-created.q
logicalOwner: billing-team
consumerService: billing-service
exchange: orders.events
bindingKeys:
  - orders.created
queueType: quorum
durable: true
exclusive: false
autoDelete: false
deadLetterQueue: billing.order-created.dlq
runbook: billing-messaging-operations
alertOwner: billing-oncall
```

In practice, metadata like this lives in a service catalog/IaC or shared architecture contract. **Do not drop this into RabbitMQ config files expecting the broker to parse custom YAML.** Its goal is making sure teams know who owns incidents and topology changes.

## 14. Scenario Exercises with Answers

**Q1 — Two services sharing one queue.** Billing and Audit both call `basicConsume("orders.created.q")`. When a new event arrives, do both receive a copy?

**Answer:** Not guaranteed; both consumers compete on **the same queue**. To let both services receive independently, create two separate owner-managed queues bound to the same exchange/routing key.

**Q2 — Avoiding publisher edits.** Billing wants to rename `billing.order-created.q` to `billing.orders.v2.q`. Order publishes to `orders.events` with routing key `orders.created`. Must Order be modified?

**Answer:** No, provided Order depends only on the exchange/routing key contract and Billing manages its own bindings. Billing must still plan backlog migration and prevent duplicate processing.

**Q3 — Two disagreeing declarers.** Billing creates a durable queue, yet an Order tool calls `queueDeclare` with the same name and `durable=false`. What happens?

**Answer:** The incompatible declaration can be rejected with `PRECONDITION_FAILED (406)`, closing the channel. Designate a single owner/declarer enforcing consistent properties.

**Q4 — Bind permissions.** The Billing user has `configure` and `read` on the queue, yet lacks `write` on the queue or `read` on the source exchange. Will `queueBind` succeed?

**Answer:** No. RabbitMQ requires `write` on the target queue **and** `read` on the source exchange to bind.

**Q5 — Per-replica queues.** Billing runs four pods, each creating its own queue named with its pod ID and binding `orders.created`. How does this differ from four pods reading one queue?

**Answer:** Each separate queue gets **a copy of every event per pod** (when bindings match), risking creating four invoices. Four pods consuming **one queue** share load; each delivery goes to one consumer at a time and can redeliver on error.

**Q6 — Naming with `amq.` prefix.** The Billing team wants to name a queue `amq.billing.requests` to show it is an AMQP queue. Is that valid?

**Answer:** Avoid it; the `amq.` prefix is reserved by the broker and declarations can be rejected. Use `billing.requests.q` or another unreserved convention.

**Q7 — Classic to quorum.** The owner wants to switch queue type while keeping the same name and messages by just changing `x-queue-type` in code. Will it work?

**Answer:** No. Queue type cannot be altered in place. Create a new queue with a cutover/backlog plan, publisher confirms, consumer acks, and idempotency.

**Q8 — Who handles the DLQ?** Order publishes events matching the contract; one Billing message keeps failing and lands in `billing.order-created.dlq`. Which team gets the primary alert?

**Answer:** **Billing** owns its business processing and DLQ. If failure stems from an incompatible schema or contract violation by the publisher, Billing coordinates with Order on the root cause.

**Q9 — Different vhosts.** `billing.order-created.q` exists in both `/shop-dev` and `/shop-prod`. Can a `/shop-dev` publisher reach the production queue just because the name matches?

**Answer:** No. Vhosts are isolated namespaces; connections operate strictly within their selected vhost. Explicit application/shovel bridging is required if cross-vhost forwarding is ever desired.

**Q10 — Changing ownership when splitting a microservice.** Billing splits into Billing-Invoice and Billing-Reconciliation. Both start consuming the old queue expecting to see every event. What must be redesigned?

**Answer:** Decide whether the two flows need **competing consumers** or **independent subscribers**. Since two distinct business workflows both need every event, each needs its own queue/binding and owner; migration must drain backlog and avoid concurrent runs causing duplicate side effects.

## 15. Production Readiness Checklist for Queues

- **Logical owner identified:** which team/service owns queued messages, failures, and deletion?
- **Publisher contract decoupled:** publisher knows exchange/routing key and schema; consumer owns queue/binding?
- **Consistent queue name:** consumer-namespaced, clear purpose, no `amq.*` prefix, no secrets?
- **Vhosts verified:** dev/staging/prod cleanly separated with per-vhost permissions?
- **Workload-matched properties:** durable/non-exclusive for work queues; classic/quorum as needed; no conflicting redeclarations?
- **Bindings verified:** one publish reaches every required independent subscriber; same-group replicas share one queue?
- **Confirmation strategy in place:** publisher confirms/returns, manual ack or appropriate Spring listener ack mode, idempotency on redelivery?
- **Error path in place:** bounded retries, owned DLQ, TTL/length policies, Ready/Unacked alerts?
- **Least-privilege permissions:** scoped `configure`/`write`/`read`; runtime accounts do not own the whole vhost?
- **Migration plan ready:** who approves renames/type changes, how backlog drains, never deleting queues with pending work?
- **Runbook and dashboard ready:** queue name, owner, vhost, exchange/binding, consumer count, backlog, quotas, and on-call?

## 16. Key Takeaway

**A queue serving a subscriber group should have a clear logical owner, while producers should depend only on the exchange and routing key contract.** Multiple replicas of one consumer group normally share **one queue** to distribute load; independent subscribers need **separate queues** when each must receive every event.

Queue names should be stable, traceable to the receiving service, and free of instance IDs, redundant environment labels, or sensitive data. Organizational ownership **differs** from AMQP's `exclusive` flag; RabbitMQ enforces real access control via `configure`, `write`, and `read` permissions within each vhost. When renaming or altering queue attributes, plan a migration covering backlog draining, publisher confirms, consumer acknowledgements, and idempotency.

### References

- [RabbitMQ — Queues: Names, Properties and Declaration](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Authentication, Authorisation and Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Consumer Acknowledgements](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html)
