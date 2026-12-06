# Topology and Relationships Between Exchange, Queue, and Binding

When a Java or Spring Boot application sends a message to RabbitMQ, three questions must be answered: **where does the publisher send to**, **how does the broker decide which queue receives it**, and **where does the consumer actually read from**? The three core components that form the answer are the **exchange**, **queue**, and **binding**. The way those resources are declared and linked together is called the **messaging topology** (connection diagram or routing structure).

This lesson belongs to the **Topology and Routing** chapter in the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, aimed at asynchronous messaging systems built with RabbitMQ, Java, and Spring AMQP. Learners will design topologies from business requirements, describe message paths with diagrams, declare them in code, verify routing, and recognize the boundaries between **routing**, **durability**, **publisher confirms**, **consumer acknowledgements**, **retry/dead-letter**, and **cluster operations**.

## 1. What Is Topology in RabbitMQ?

In the context of **AMQP 0-9-1**, topology is the set of messaging resources declared within a **virtual host (vhost)**, along with their routing relationships. The main parts:

| Component | Function | Question it answers |
| --- | --- | --- |
| **Exchange** | Receives messages from publishers and executes the routing algorithm | Which destinations can this message be routed to? |
| **Queue** | Holds routed messages and distributes deliveries to consumers | Which messages are waiting to be processed? |
| **Binding** | Declares a link from an exchange to a queue, optionally with a binding key/arguments | Under what conditions does the exchange route a message to the queue? |
| **Routing key** | String sent by a publisher with a message for certain exchange types to match against | Which routing group does this message belong to? |
| **Virtual host** | Namespace and permission boundary for resources | Which application/environment scope does this topology belong to? |
| **Publisher/consumer** | Applications using the topology; not the queue/exchange resources themselves | Who sends and who processes messages? |

**Messaging topology is not the same as cluster infrastructure topology.** An application topology may consist of one exchange and three queues, while the broker runs on a single node or multiple nodes. Adding queues/bindings does not automatically create new replicas or physical nodes.

### Basic Diagram

~~~mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"publish(exchange, routingKey)"| E{"Exchange<br/>commerce.events"}
    E -->|"binding: order.created"| N[("notification.q")]
    E -->|"binding: order.*"| A[("analytics.q")]
    N --> C1["Notification consumer"]
    A --> C2["Analytics consumer"]
~~~

The **exchange → queue arrows** represent **bindings and routing results**. The **queue → consumer** arrows represent **delivery**, not a binding declared when the consumer connects.

## 2. The Path of a Message from Publisher to Consumer

Consider the `order.created` event emitted by `Order Service`:

1. The application opens an **AMQP connection** to the right vhost and uses a **channel** to publish.
2. The publisher calls `basic.publish` with the **exchange name**, **routing key**, properties, and body.
3. The broker looks up the exchange in that vhost and evaluates the message against existing bindings according to the exchange type.
4. The message is routed to **0, 1, or more queues**. If a queue has multiple matching bindings, it does not need to receive a separate copy for each binding.
5. Consumers registered on a queue receive messages delivered by the broker. The consumer processes the message and sends **ack/nack** depending on the acknowledgement mechanism.

~~~mermaid
sequenceDiagram
    participant P as Order Publisher
    participant E as commerce.events (topic)
    participant Q1 as notification.q
    participant Q2 as analytics.q
    participant C as Consumer
    P->>E: basic.publish(order.created)
    E->>Q1: Route via binding order.created
    E->>Q2: Route via binding order.*
    Q1->>C: basic.deliver
    C-->>Q1: basic.ack after processing
    Note over P,Q2: Broker may confirm separately to publisher when confirms are enabled
~~~

The diagram focuses on logical relationships. In practice, the publisher connects to the RabbitMQ broker and does not open a direct TCP connection to an exchange process; exchanges and queues are resources managed by the broker.

### Distinguishing Three Things Often Conflated

| Event | Meaning | Does not mean |
| --- | --- | --- |
| **Publish succeeded on the client** | The client executed the send command via the API | The broker has definitely persisted it or a consumer has processed it |
| **Exchange routed to queue** | A matching routing path was found | A consumer has read or acked it |
| **Consumer acked delivery** | The consumer notified the broker that processing finished per application policy | The publisher knows the business outcome |

**Publisher confirms** and **consumer acknowledgements** are two different mechanisms. Both are important, but neither changes the conditions that bindings use to route messages.

## 3. The Exchange–Queue–Binding Relationship Is a Graph

Think of exchanges and queues as **vertices**, and bindings as **directed edges**. An exchange can have many edges to many queues. A queue can also be bound from multiple different exchanges.

~~~mermaid
flowchart LR
    E1{"orders.events<br/>Topic"} -->|"order.created"| Q1[("notifications.q")]
    E1 -->|"order.#"| Q2[("audit.q")]
    E2{"billing.events<br/>Direct"} -->|"invoice.paid"| Q2
    E2 -->|"invoice.failed"| Q3[("payment-alerts.q")]
~~~

**`audit.q` has two incoming paths**: one from `orders.events`, one from `billing.events`. The audit consumer only needs to read from its own queue and does not need to know which exchange the message originally came through. If classification is needed in the consumer, delivery metadata indicates the source exchange delivered by the broker and the routing key; the body/properties typically need a consistent `eventType` to decode the right schema.

### Can One Queue Have Multiple Bindings?

Yes. For example, one queue needs to receive two types of commands:

~~~text
Exchange: tasks.direct (direct)
  ├── binding key = image.resize  ──> image.worker.q
  └── binding key = image.crop    ──> image.worker.q
~~~

Both `image.resize` and `image.crop` messages have paths into `image.worker.q`. A queue does not have to be tied to only a single job type, though the consumer must know how to distinguish payloads and handle them accordingly.

### Can an Exchange Bind to Another Exchange?

RabbitMQ supports **exchange-to-exchange binding** as an extension capability, used when a topology needs multi-step routing. However, **the fundamental path to master remains publisher → exchange → queue → consumer**. Do not add intermediate exchange layers if the problem only needs one exchange and a few queues; multi-layered topologies make debugging harder.

## 4. How Do Binding Key and Routing Key Interact?

A **binding** is typically formed by the operation:

~~~text
queue.bind(
    destinationQueue,
    sourceExchange,
    bindingKey,
    optionalArguments
)
~~~

The **routing key** is on the *published message*. The **binding key** is on the *pre-registered rule*. How they are matched depends on the **exchange type**.

| Exchange type | Routing key | Binding key / arguments | How routing is decided |
| --- | --- | --- | --- |
| **Direct** | Meaningful | Binding key | Exact match |
| **Topic** | Meaningful | Patterns such as `order.*`, `order.#` | Dot-delimited word matching |
| **Fanout** | Ignored during routing | Binding key does not decide the path | Sends to all bound queues |
| **Headers** | Ignored during routing | Header conditions and `x-match` | Matches message application headers |

### Direct Exchange: Exact Single-Value Match

~~~text
Binding: commerce.direct --[order.created]--> notification.q
Publisher: routingKey = "order.created"   => match
Publisher: routingKey = "order.cancelled" => no match
~~~

The name `notification.q` does not necessarily relate to `order.created`. The exchange uses the binding's key and **does not automatically compare against the queue name**.

### Topic Exchange: Pattern Matching

A topic exchange routing key is typically a dot-separated sequence of words.

- `*` in a **binding pattern** matches **exactly one word**.
- `#` matches **zero or more words**.

| Binding pattern | `order.created` | `order.cancelled` | `order.created.eu` | `payment.completed` |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | Yes | No | No | No |
| `order.*` | Yes | Yes | No | No |
| `order.#` | Yes | Yes | Yes | No |
| `*.created` | Yes | No | No | No |
| `#` | Yes | Yes | Yes | Yes |

Do not set `order.*` and expect it to receive `order.created.eu`; that string has **three words**, whereas the pattern only has two words.

### Fanout and Headers Exchanges

Fanout is ideal when multiple applications must receive the same event regardless of routing key. A headers exchange is useful when conditions such as `format=pdf` **and** `tier=vip` (`x-match=all`), or either one (`x-match=any`), are needed. With a headers exchange, conditions are placed in **binding arguments** and matched against **application headers**, not JSON fields in the body.

## 5. The Default Exchange Is Still Part of Topology

AMQP 0-9-1 includes the **default exchange**, which is a direct exchange with an **empty name** `""` in each vhost. When a queue is declared, RabbitMQ automatically creates an implicit link from the default exchange to the queue with a binding key equal to the **queue name**.

~~~mermaid
flowchart LR
    P["Publisher"] -->|"exchange='', routingKey='jobs.q'"| D{"Default exchange<br/>name = empty string"}
    D -->|"Implicit binding: jobs.q"| Q[("jobs.q")]
~~~

With Java Client:

~~~java
channel.basicPublish(
    "",
    "jobs.q",
    com.rabbitmq.client.MessageProperties.PERSISTENT_TEXT_PLAIN,
    bodyBytes
);
~~~

With Spring AMQP, a common call is:

~~~java
rabbitTemplate.convertAndSend("jobs.q", "JOB-1001");
~~~

Under the default template configuration, this shorthand publishes through the default exchange and uses the queue name as the routing key. **That is not proof that a producer can skip the exchange**: the publish command still has an exchange field, just with an empty value.

**Do not manually create bindings to the default exchange.** RabbitMQ manages implicit queue links according to the default exchange's own semantics. If you want flexible routing conditions, declare a **named exchange** and explicit bindings.

## 6. An Illustrative Topology for an Order System

Let us design three features:

- **Notification Service** receives only `order.created` to send notifications.
- **Analytics Service** receives all events in the `order` domain.
- **Billing Service** receives only `payment.completed` to record payments.

We propose a **topic exchange** `commerce.events` and three queues:

~~~mermaid
flowchart LR
    O["Order / Payment Services<br/>Publishers"] -->|"event routing key"| X{"commerce.events<br/>Topic"}
    subgraph V["Vhost: commerce-dev"]
        X -->|"order.created"| N[("commerce.notification.q")]
        X -->|"order.#"| A[("commerce.analytics.q")]
        X -->|"payment.completed"| B[("commerce.billing.q")]
    end
    N --> NC["Notification"]
    A --> AC["Analytics"]
    B --> BC["Billing"]
~~~

Result matrix:

| Routing key sent by publisher | Notification | Analytics | Billing |
| --- | :---: | :---: | :---: |
| `order.created` | Receives | Receives | — |
| `order.cancelled` | — | Receives | — |
| `order.created.eu` | — | Receives | — |
| `payment.completed` | — | — | Receives |
| `inventory.low` | — | — | — |

**Assumptions:** no other bindings exist, no alternate exchange is configured, and the exchange is of type topic. In practice, the outcome also depends on the topology existing at publish time and queue state.

### Why Does Each Feature Have Its Own Queue?

When `Notification Service` experiences an outage, messages can accumulate in `commerce.notification.q` without being "taken away" by `Analytics Service`. Analytics continues reading its own queue. Independent queues also allow:

- Configuring different consumer counts, prefetch values, TTLs, or error strategies.
- Monitoring backlog and processing time separately for each feature.
- Deploying a new feature by **adding a queue + binding**, without modifying the publisher emitting events.

However, if the analytics team adds a binding today, messages published **before the binding took effect** are not automatically replayed into the new queue. Standard exchanges **do not retain event history** for late-subscribing queues to read retroactively.

## 7. One Queue with Multiple Consumers vs. Multiple Independent Queues

This distinction is especially important when drawing a topology:

~~~mermaid
flowchart LR
    E{"orders.events"} --> Q1[("notification.q")]
    E --> Q2[("analytics.q")]
    Q1 --> N1["Notification instance A"]
    Q1 --> N2["Notification instance B"]
    Q2 --> A1["Analytics instance"]
~~~

- **Two queues** `notification.q` and `analytics.q` receive messages independently when their bindings match.
- **Two consumers** A/B reading from `notification.q` are typically **competing consumers**: deliveries in the queue are distributed to share work, rather than every instance receiving every message.
- When a consumer fails before ack, the message may be redelivered; the order and the consumer receiving it again are not necessarily the same as on the first attempt.

If the business requires **two systems to process the same event**, create **two separate queues**. If you need to **increase throughput for the same task**, you can add consumers on **one queue**, while considering ordering, prefetch, concurrency, and idempotency.

## 8. Vhosts, Access Permissions, and Topology Scope

Each exchange, queue, and binding belongs to **a specific vhost**. The `commerce.events` exchange in `commerce-dev` is not the same resource as an exchange with the same name in `commerce-prod`.

~~~text
RabbitMQ broker / cluster
├── Vhost commerce-dev
│   ├── Exchange commerce.events
│   └── Queues notification.q, analytics.q
└── Vhost commerce-prod
    ├── Exchange commerce.events
    └── Queues notification.q, analytics.q
~~~

**You cannot directly bind a queue in one vhost to an exchange in another vhost** using a standard AMQP binding. To move messages between vhosts, you need a bridge application, an appropriate Shovel/Federation setup, or another synchronization mechanism.

Declaring and using a topology depends on RabbitMQ permissions:

| Permission on vhost/resource | Example actions |
| --- | --- |
| **configure** | Declaring exchanges/queues or certain topology-changing operations |
| **write** | Publishing to an exchange; some binding operations require additional permissions |
| **read** | Consumers reading a queue; some binding operations require additional permissions |

Do not use an admin user as the runtime account simply because declare calls were rejected. Production systems can separate a **topology bootstrap** account from publishers and consumers that only have the permissions they need.

Vhosts isolate names and permissions, but multiple vhosts can still share nodes, RAM, disk, CPU, and failure domains. A vhost **does not create a separate cluster on its own**.

## 9. Topology Attributes Affect Lifecycle and Recovery

When designing an exchange or queue, do not choose only the name and binding key:

| Resource | Attribute | What to decide |
| --- | --- | --- |
| Exchange | `type` | direct, topic, fanout, or headers? |
| Exchange | `durable` | Does the exchange definition need to survive restarts? |
| Exchange | `autoDelete` | Is it appropriate for the broker to auto-delete it when lifecycle conditions are met? |
| Queue | `durable` | Does the queue definition need to recover across restarts? |
| Queue | `exclusive` | Is it tied to a single connection and deleted when the connection closes? |
| Queue | `autoDelete` | Should it be auto-deleted upon consumer-related lifecycle conditions? |
| Queue | `x-queue-type` / policy | Choose classic, quorum, or another type per version? |
| Binding | key/arguments | Do the routing conditions match the publisher contract? |
| Message | `deliveryMode`, `messageId`, headers | Are persistence, tracing, schema, and deduplication needed? |

**A durable exchange + durable queue does not automatically guarantee persistent messages.** It must be combined with message properties, publisher confirms, broker storage, queue type, and error-handling design. A **quorum queue** provides replication under quorum conditions, but does not change the principle of how exchanges/bindings determine routing paths.

### Re-declaring Resources Must Be Compatible

If `commerce.events` already exists as a `topic` exchange, a new application version attempting to declare it as `direct` will usually encounter `PRECONDITION_FAILED` and the channel will be closed. Similarly, if a queue with the same name already exists with non-equivalent attributes, a declare call can fail.

**Do not modify a production topology by deleting an exchange/queue that holds messages and restarting the application.** When you need to change an exchange type, queue type, routing key name, or binding structure, you must have a migration plan and backlog controls.

## 10. Declaring Topology with RabbitMQ Java Client

The following example uses the **`com.rabbitmq:amqp-client`** dependency, assuming a broker at `localhost:5672`, an existing vhost `commerce-dev`, and a user with permissions to declare topology. All names align with the diagram in section 6.

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

public final class CommerceTopologyDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("commerce-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            String exchange = "commerce.events";
            channel.exchangeDeclare(
                exchange, BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare(
                "commerce.notification.q", true, false, false, null);
            channel.queueDeclare(
                "commerce.analytics.q", true, false, false, null);
            channel.queueDeclare(
                "commerce.billing.q", true, false, false, null);

            channel.queueBind(
                "commerce.notification.q", exchange, "order.created");
            channel.queueBind(
                "commerce.analytics.q", exchange, "order.#");
            channel.queueBind(
                "commerce.billing.q", exchange, "payment.completed");

            // Confirm reflects publish status on the broker side;
            // it does not prove the consumer has finished.
            channel.confirmSelect();
            String json = "{\"orderId\":\"ORD-1001\","
                + "\"eventType\":\"order.created\"}";
            byte[] body = json.getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .deliveryMode(2)
                .build();

            channel.basicPublish(
                exchange,
                "order.created",
                props,
                body
            );
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Publish confirmed");
        }
    }
}
~~~

In the code:

1. `exchangeDeclare` declares a durable topic exchange.
2. `queueDeclare` creates **three separate queues**, all with `durable=true`, `exclusive=false`, `autoDelete=false`.
3. `queueBind` creates **three routing edges** from the exchange to the queues.
4. `basicPublish` specifies only the exchange name + routing key, **not the destination queue**.
5. `confirmSelect` and `waitForConfirmsOrDie` observe publisher confirms for the example. This is not yet a production-ready publisher: it needs timeout/nack handling, unroutable message handling, retry with backoff, and idempotency.

Because `order.created` matches both `order.created` and `order.#`, both notification and analytics queues can receive the message. The billing queue does not receive it. Do not re-run the program multiple times if you want to count exactly one initial message; each run publishes another copy.

### Notes on Channels and Permissions

An AMQP connection selects exactly **one vhost** when opened. Channels created on that connection use the topology of that same vhost. In multithreaded applications, do not share a single Java Client channel for concurrent uncontrolled publishing across threads. Reuse connections appropriately and manage channel lifecycles.

If the runtime publisher lacks `configure` permission, running the declare calls in the example can be rejected even when publish permission is valid. In production, topology provisioning can be separated into an appropriate process/account.

## 11. Declaring Topology with Spring AMQP

With **Spring Boot** and `spring-boot-starter-amqp`, an example `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: commerce-dev
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
~~~

Spring AMQP can declare Exchange, Queue, and Binding as beans:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CommerceTopologyConfig {
    public static final String EXCHANGE = "commerce.events";
    public static final String NOTIFY_QUEUE = "commerce.notification.q";
    public static final String ANALYTICS_QUEUE = "commerce.analytics.q";
    public static final String BILLING_QUEUE = "commerce.billing.q";

    @Bean
    TopicExchange commerceEvents() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue notificationQueue() {
        return QueueBuilder.durable(NOTIFY_QUEUE).build();
    }

    @Bean
    Queue analyticsQueue() {
        return QueueBuilder.durable(ANALYTICS_QUEUE).build();
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(BILLING_QUEUE).build();
    }

    @Bean
    Binding notificationBinding(
            @Qualifier("notificationQueue") Queue queue,
            TopicExchange commerceEvents) {
        return BindingBuilder.bind(queue)
            .to(commerceEvents).with("order.created");
    }

    @Bean
    Binding analyticsBinding(
            @Qualifier("analyticsQueue") Queue queue,
            TopicExchange commerceEvents) {
        return BindingBuilder.bind(queue)
            .to(commerceEvents).with("order.#");
    }

    @Bean
    Binding billingBinding(
            @Qualifier("billingQueue") Queue queue,
            TopicExchange commerceEvents) {
        return BindingBuilder.bind(queue)
            .to(commerceEvents).with("payment.completed");
    }
}
~~~

Here `@Qualifier` is used because there are **multiple beans of type `Queue`**. Selecting the right queue for a binding does not depend on whether parameter names are preserved at compile time.

With proper topology administration configuration, `RabbitAdmin` can declare the beans on the broker when the application connects. In real environments, operations-managed migration/bootstrapping can be used so publisher accounts are not granted permissions to modify topology.

### Publisher Sending to the Exchange

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class CommerceEventPublisher {
    private final RabbitTemplate template;

    public CommerceEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void orderCreated(String orderId) {
        template.convertAndSend(
            CommerceTopologyConfig.EXCHANGE,
            "order.created",
            orderId
        );
    }
}
~~~

### Consumer Reading from the Queue

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationConsumer {
    @RabbitListener(queues = CommerceTopologyConfig.NOTIFY_QUEUE)
    public void handle(String orderId) {
        System.out.println("Notify: " + orderId);
    }
}

@Component
public class AnalyticsConsumer {
    @RabbitListener(queues = CommerceTopologyConfig.ANALYTICS_QUEUE)
    public void handle(String orderId) {
        System.out.println("Analytics: " + orderId);
    }
}
~~~

Place **each `public` class in a separate Java file** when integrating this code into a project. Both publisher and consumer use the vhost configured in the connection factory, but **the publisher knows the exchange**, whereas the consumer **knows the queue**. In the common `AUTO` listener acknowledgement mode, Spring AMQP typically acks when the listener completes successfully; retry/requeue on exception depends on container configuration.

The example focuses on topology and therefore does not implement end-to-end guarantees. For critical events, add publisher confirms, unroutable handling, error handlers, DLQ, and idempotency.

## 12. Hands-On Lab: Draw the Topology, Then Verify on the Broker

**Goal:** do not just read diagrams, verify for yourself which queue each binding edge delivers messages to. Use a dedicated lab vhost `commerce-dev` (or an assigned test vhost) and avoid production data.

### 12.1. Preparation

You need RabbitMQ with the **Management UI** enabled or CLI access, plus an account with sufficient permissions to create exchanges/queues/bindings on the lab vhost.

| Resource | Attributes to create |
| --- | --- |
| Exchange `commerce.events` | Type = **topic**, durable = true |
| `commerce.notification.q` | Durable queue |
| `commerce.analytics.q` | Durable queue |
| `commerce.billing.q` | Durable queue |
| Notification binding | `commerce.events` → `commerce.notification.q`, key = `order.created` |
| Analytics binding | `commerce.events` → `commerce.analytics.q`, key = `order.#` |
| Billing binding | `commerce.events` → `commerce.billing.q`, key = `payment.completed` |

Create them via the **Management UI** or run one of the Java/Spring examples above. Do not declare duplicates with all three methods. If the topology already exists, inspect attributes before re-declaring.

### 12.2. Inspect Bindings

Open exchange `commerce.events` in the Management UI, review the binding list, and verify all three queues. From a RabbitMQ admin environment, you can run read-only commands:

~~~bash
rabbitmqctl list_exchanges -p commerce-dev name type durable
rabbitmqctl list_queues -p commerce-dev name durable messages_ready consumers
rabbitmqctl list_bindings -p commerce-dev
~~~

If the broker runs in Docker, run `rabbitmqctl` via an appropriate `docker exec <container>`; on Kubernetes, use the pod administration method permitted by your organization.

### 12.3. Send Four Messages

In the Management UI, select the **correct vhost `commerce-dev`**, open exchange `commerce.events`, and publish in sequence:

| Message | Routing key | Sample body | Expected queues |
| --- | --- | --- | --- |
| **A** | `order.created` | `{"eventId":"A","orderId":"O-1001"}` | Notification, Analytics |
| **B** | `order.cancelled` | `{"eventId":"B","orderId":"O-1001"}` | Analytics |
| **C** | `payment.completed` | `{"eventId":"C","orderId":"O-1001"}` | Billing |
| **D** | `inventory.low` | `{"eventId":"D","sku":"P-1"}` | No queue in this topology |

If the queues are initially empty, **no consumers are running**, no extra bindings exist, and no alternate exchange is configured:

| Queue | Expected ready message count after A–D |
| --- | ---: |
| `commerce.notification.q` | **1** |
| `commerce.analytics.q` | **2** |
| `commerce.billing.q` | **1** |

Then start the consumers to observe message processing. If consumers are already active, queues may show `messages_ready = 0` because messages are delivered and acked very quickly; check consumer logs or delivered/acked metrics before concluding that routing is wrong.

### 12.4. Test Changing the Topology

Add a binding:

~~~text
commerce.events --[inventory.#]--> commerce.analytics.q
~~~

Publish a **new** `inventory.low` message. This time the analytics queue receives it. **Message D sent before adding the binding does not reappear automatically** because a topic exchange does not store history for replay.

If the new binding is not needed after the lab, remove only the binding you just added; do not delete shared queues holding data just to clean up an experiment.

## 13. Unrouted Messages: A Topology Issue, Not Necessarily a Connection Issue

A message can be published to a valid exchange yet **match no bindings**. In that case:

~~~mermaid
flowchart LR
    P["Publisher<br/>routingKey=inventory.low"] --> X{"commerce.events"}
    X -->|"No binding inventory.*"| N["No matching queue"]
~~~

If `mandatory=false` and no appropriate alternate exchange is configured, unroutable messages can be dropped by the broker. **No consumer can read that message from the exchange later.**

Distinguish the following:

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| Publish to non-existent exchange | Wrong exchange name or vhost | Broker may close channel with `NOT_FOUND` |
| Exchange exists but no queue receives | Non-matching binding key, wrong exchange/type selected | Check routing key and all bindings |
| Queue receives but `ready=0` | Consumer already received/acked immediately | Check logs, delivered/acked, unacknowledged |
| Two queues receive the same message | Two independent bindings matched | Expected if business needs event fan-out |
| One queue holds duplicate business messages | Redelivery or application retry | Check messageId/eventId and idempotency |
| Declare returns `PRECONDITION_FAILED` | Resource with same name already exists with different attributes | Inspect current topology, plan migration |

### `mandatory`, Publisher Returns, and Alternate Exchange

A publisher can set **`mandatory=true`** and register a **basic.return** handler callback to detect messages published to an exchange that could not be routed to any queue. With Spring AMQP, you can configure `publisher-returns`, `RabbitTemplate.mandatory`, and the appropriate callback/CorrelationData. An **alternate exchange** is also an option to forward unrouted messages to another exchange as configured.

**Publisher confirms do not replace publisher returns.** A publish with no routing path can still be confirmed by the broker; confirm does not guarantee the message reached the **intended queue**. And even when a message enters a queue, confirm does not mean the consumer has processed it.

## 14. Stale Topology, Changing Deployments, and Compatibility Issues

A diagram that is accurate today can break after renaming a service, event, or queue. Several changes need to be categorized:

| Change | Risk | Approach |
| --- | --- | --- |
| Add new queue + binding | New consumer only receives events from the moment the binding is active | Create before enabling matching consumer/publisher, if needed |
| Remove old binding | New events no longer reach that queue | Verify contract with consuming team |
| Change routing key `order.created` → `orders.created` | Publisher/consumer mismatch | Transition through a compatibility period, update in sync |
| Change direct exchange to topic with same name | Declare can fail because types are non-equivalent | Create new exchange, migrate, and switch publishers |
| Change classic ↔ quorum queue with same name | Cannot simply re-declare to change type | Plan new queue and shift traffic |
| Change auto-delete/exclusive/durable | Can make queue disappear or cause declare failure | Test on staging; do not delete data without a plan |

### Who Should Own the Topology?

In a lab, each application can declare resources to save effort. In production, a **single source of truth** is needed for exchange/queue/binding names and event schemas:

- Use versioned code/config, peer review, and controlled rollout.
- Clarify who creates exchanges/queues/bindings and who only publishes/consumes.
- Name by business domain, not by container names or temporary hostnames.
- Test publisher/consumer compatibility when adding or removing bindings.
- Do not grant every application broad `configure` permissions unnecessarily.

Distinguish between **declared topology** and **live topology**. If a resource was deleted manually or declaration failed during a deploy, diagrams in the repository do not reflect actual broker state; verify against the live Management UI/CLI.

## 15. Topology for Retry, DLQ, and Reliability

**A DLQ is also a queue** and is usually connected through a **dead-letter exchange (DLX)**. When a message is rejected/nacked without requeue, expires via TTL, or meets another dead-letter condition, the broker can dead-letter publish the message to the configured DLX so it is routed to an error-handling queue.

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"commerce.events"}
    E -->|"order.created"| Q[("notification.q")]
    Q -->|"reject / expire per policy"| D{"notification.dlx"}
    D -->|"DLQ binding"| L[("notification.dlq")]
    Q --> C["Notification consumer"]
~~~

**Not every `nack` goes to the DLQ**: if `requeue=true`, the message may be placed back into the source queue; if the DLX is missing or has no matching route/condition, a dead-lettered message may not reach the DLQ as expected. RabbitMQ recommends managing certain parameters such as DLX via **policies** where appropriate, rather than hardcoding every argument in application declarations.

A resilient topology typically also includes:

- **Publisher confirms** and handling uncertain outcomes on connection loss.
- **Consumer acknowledgements** after work has genuinely completed.
- **Idempotency** via `eventId` or a business key because retry/redelivery can cause duplicates.
- **Retry limits** and distinguishing transient errors from permanently invalid messages.
- **Durable queues / persistent messages**, choosing quorum queues and replicas matched to fault-tolerance needs.
- **Monitoring backlog, rates, returned messages, DLQ**, plus broker CPU/RAM/disk alerts.

These mechanisms **complement the topology** rather than replacing exchanges, queues, and bindings.

## 16. Performance, Security, and Topology Governance

Complex topologies affect observability and operations:

| Decision | Impact to consider |
| --- | --- |
| One event routed to many queues | Multiple copies for independent consumers to process, increasing traffic and storage |
| Overly broad topic binding like `#` | Queue can receive unnecessary events, leading to backlog |
| Too many small queues | Increases resource count and monitoring/management overhead |
| One queue with too many consumers | Can increase throughput, but processing order and concurrency become harder |
| Same vhost for multiple apps | Easier centralized operations, but requires tight ACLs, limits, and observability |
| Separate dev/prod vhosts on the same cluster | Isolates namespaces, **does not isolate physical resources** |
| Creating queues inside per-message handlers | Can cause unbounded topology growth or declare contention |

Key principles:

1. **Use meaningful, stable names**: `commerce.events`, `commerce.notification.q`, `commerce.notification.dlq`.
2. **Restrict permissions** by user, vhost, and resource name; enable TLS when connecting over environments requiring encryption.
3. **Monitor per queue**, not only cluster totals: messages ready, unacknowledged, consumer count, publish/deliver/ack rates.
4. **Use prefetch and concurrency** to balance consumer load; monitor memory/disk alarms and broker flow control.
5. **Verify topology after deploy** via Management UI/CLI or a smoke test publishing with traceable IDs.
6. **Never edit production directly** without understanding the impact of delete/bind/unbind on stored messages.

## 17. Common Misconceptions When Reading Diagrams

**"The publisher sends directly to a queue; the exchange is unnecessary."** In AMQP 0-9-1, publishing still sends to an exchange; when using an empty exchange name, that is the **default exchange**.

**"A binding connects a consumer to a queue."** Incorrect. A binding primarily links an **exchange to a queue** or another exchange. A consumer **subscribes** to a queue.

**"Each matching binding creates a copy in the same queue."** That is not how routing works: if multiple bindings on the same exchange lead to the same queue, the message does not need to be duplicated per binding.

**"Two consumers on one queue both receive the same message."** Incorrect under the standard competing consumers model. To have two features receive every event, use a separate queue for each feature.

**"The routing key must equal the queue name."** That usually matches only with the **default exchange**; direct/topic exchanges use binding keys/patterns chosen by design.

**"Choosing a durable exchange is enough to guarantee no message loss."** Incorrect. Message durability also depends on queue settings, persistence, confirms, storage, TTL, errors, and topology.

**"Adding a binding later will receive previously published messages."** Incorrect. Standard exchanges do not store history for replay.

**"Receiving a publisher confirm guarantees the consumer finished processing."** Incorrect. Confirm, routing, and consumer acknowledgement are different stages.

## 18. Topology Acceptance Checklist

- [ ] Clear understanding of the vhost and user permissions used for publisher/consumer.
- [ ] Diagram shows exchanges, queues, bindings, and correct routing direction.
- [ ] Exchange type and how routing keys or headers are matched are documented.
- [ ] Clear which queues get independent copies and which queues have multiple competing consumers.
- [ ] Exchange, queue, routing key, and binding key names are explicitly defined in code/config.
- [ ] Exchanges/queues have appropriate durable, auto-delete, exclusive, and queue type attributes.
- [ ] Tested at least one **matching** message and one **non-matching** message.
- [ ] Mechanism exists to detect **unroutable** messages when required by business logic.
- [ ] Plans exist for confirms, acknowledgements, retry/DLQ, idempotency, and monitoring.
- [ ] Migration procedure exists if exchange type, queue type, or routing keys need to change.

## 19. Self-Assessment Questions

1. Describe the **three resources—exchange, queue, and binding—**on a diagram. Which component decides the path, and which component stores messages waiting for consumers?
2. With a topic exchange, does `order.created` match bindings `order.*` and `order.#`? What about `order.created.eu`?
3. Is it valid for one queue to be bound from two different exchanges? How does the consumer know which resource it needs to subscribe to?
4. If two queues both bind `order.created`, can each queue receive the message? How does that differ from two consumers reading one queue?
5. Why does `basicPublish("", "jobs.q", ...)` still use an exchange?
6. A publisher receives a confirm, yet no queue receives the message. Can this happen, and which mechanism should be observed?
7. When adding an analytics queue and binding today, why do yesterday's events not automatically appear?
8. If a new version changes exchange `commerce.events` from topic to direct with the same name, what can happen during declare?
9. What do vhosts isolate? Do they protect against data loss if an entire node or disk fails?
10. Draw a DLX and DLQ for the notification queue, indicate when a message reaches the DLQ, and explain why `requeue=true` does not mean routing to the DLQ.

## 20. References

- [RabbitMQ — AMQP 0-9-1 Model](https://www.rabbitmq.com/tutorials/amqp-concepts): exchange, queue, routing key, and binding.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, default exchange, and routing.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue lifecycle and properties.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publishing and unrouted messages.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): boundaries of publisher and consumer responsibilities.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): routing messages to DLX/DLQ.
- [RabbitMQ — Java Tutorials](https://www.rabbitmq.com/tutorials): routing and publish/subscribe examples.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): declaring Exchange/Queue/Binding and `RabbitTemplate`.

### Key Takeaway

**A RabbitMQ messaging topology is a graph connecting exchanges, queues, and bindings within a vhost.** Publishers publish to an exchange with a routing key/properties; the exchange uses its routing type and bindings to deliver the message to **0, 1, or more queues**; consumers read from queues and then ack/nack. **Bindings do not connect consumers to queues**, and multiple consumers on the same queue do not mean everyone receives the same message. Understanding the diagram accurately helps you add services without modifying publishers, detect unroutable messages, and design separate retry/DLQ paths. To operate reliably, combine topology with publisher confirms/returns, durable and quorum queues as needed, consumer acknowledgements, idempotency, load control, security, and cluster monitoring.
