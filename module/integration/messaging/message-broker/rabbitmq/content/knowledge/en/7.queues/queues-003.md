# Durable Queues and Lifecycle Across Broker Restarts

Suppose `Order Service` sends an `order.created` event to RabbitMQ at 10:00. At 10:01, the broker must restart for maintenance. When the system comes back online, does the queue holding the event still exist? Are waiting messages still there? If a consumer already received a message without acking it, what happens? The answer depends **not only on the queue's `durable` flag**, but also on how messages were published, the queue type, confirmation state, where data is stored, and why the broker stopped.

This lesson belongs to the **Queues** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. It focuses on **durable queues**, lifecycle across RabbitMQ restarts, and verification using RabbitMQ Java Client and Spring AMQP. This forms the foundation for designing asynchronous messaging flows with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Distinguish **durable queue definitions** from **message persistence**.
2. Predict the lifecycle of durable queues, transient queues, persistent messages, and transient messages across broker restarts.
3. Understand the effects of **ack**, `ready` messages, `unacknowledged` messages, and redelivery behavior.
4. Declare durable queues using **AMQP Java Client** or **Spring AMQP**.
5. Execute a broker restart lab and **verify actual results**.
6. Recognize why **durable queues do not equal high availability, exactly-once delivery, or data backups**.

## 2. Nature of a Durable Queue

RabbitMQ uses **queues** to receive messages routed by exchanges and hold them for delivery to consumers. When declaring a queue in AMQP 0-9-1, a publisher/consumer or topology provisioning process can specify the `durable` attribute.

- **`durable=true`**: the queue definition is managed by RabbitMQ in durable mode to survive **broker restarts** when the node's data remains intact and recovery conditions are met.
- **`durable=false`**: the queue is non-durable (*transient*); RabbitMQ does not promise to keep the queue definition across broker restarts. On a normal restart, this queue is lost and must be declared again.

~~~mermaid
flowchart LR
    P["Publisher"] -->|"persistent / transient message"| E{"Durable exchange<br/>orders.events"}
    E -->|"binding"| Q[("Durable queue<br/>orders.created.q")]
    Q -->|"delivery"| C["Consumer"]
    Q -.->|"metadata + qualifying data"| D[("Node storage")]
    R["RabbitMQ restart<br/>data preserved"] -.->|"restores queue definition"| Q
~~~

**`durable` describes the lifecycle of the queue itself**, not an option for the broker to "keep all messages forever." A durable queue can be completely empty, have messages acked and removed, have messages expire via TTL, hit length limits, or route messages to a dead-letter exchange.

### Quick Comparison

| Characteristic | Durable Queue | Transient Queue |
| --- | --- | --- |
| AMQP 0-9-1 declaration | `durable=true` | `durable=false` |
| Definition survives restart when node data is kept | **Designed to survive** | **Not guaranteed**, typically removed |
| Does the queue itself guarantee messages inside are never lost? | **No** | **No** |
| Suitable for background work that must continue after maintenance | Usually suitable | Usually not |
| Suitable for temporary queue scoped to one connection | Not necessarily | Usually suitable, combined with exclusive/auto-delete as needed |
| Automatically replicated across multiple nodes? | **No** | **No** |

**Note:** `durable`, `exclusive`, and `autoDelete` are distinct attributes; each controls a different aspect of the lifecycle.

## 3. How Does a Durable Queue Differ from a Persistent Message?

A **durable queue** makes the *queue definition* recoverable after a restart. A **persistent message** is a message marked by the publisher for durable storage via the AMQP 0-9-1 `delivery_mode=2` property. With a **classic queue**, to protect both queue and messages across a normal restart, combine a durable queue with persistent messages while tracking publisher confirms.

~~~mermaid
flowchart TB
    A{"Queue durable?"}
    A -->|"No"| B["Queue not guaranteed to exist after restart"]
    A -->|"Yes"| C{"Message persistent?"}
    C -->|"No"| D["Queue exists;<br/>message has no durability guarantee"]
    C -->|"Yes"| E["Message recoverable<br/>when write and storage conditions are met"]
    E --> F["Still need confirms, acks, storage, and failure plan"]
~~~

### Matrix for Classic Queues

| Queue | Message | After Restart with Intact Broker Data | Assessment |
| --- | --- | --- | --- |
| **Non-durable** | Non-persistent | Queue is not preserved by guarantee | Suitable for recreatable data |
| **Non-durable** | Persistent | Queue is not preserved by guarantee | Persistent flag does not save a transient queue |
| **Durable** | Non-persistent | Queue can recover; message **not guaranteed to remain** | Do not use for work that must be retained |
| **Durable** | Persistent | Queue and message designed to recover, **if broker recorded and stored data under applicable guarantees** | Common pattern for durable work |

Do not interpret the last row as "impossible to lose data." For example, if the publisher has not yet received a confirm, you cannot be certain the broker completed responsibility for the message; if the disk is wiped, the volume is lost, or a majority of quorum queue replicas cannot recover, the durable flag alone is insufficient.

### Publishing Pattern with Persistent Messages

~~~java
// Queue declared as durable:
channel.queueDeclare("orders.created.q", true, false, false, null);

// Message marked as persistent:
channel.basicPublish(
    "orders.events",
    "order.created",
    com.rabbitmq.client.MessageProperties.PERSISTENT_TEXT_PLAIN,
    payload.getBytes(java.nio.charset.StandardCharsets.UTF_8)
);
~~~

`PERSISTENT_TEXT_PLAIN` sets `deliveryMode=2` along with several content properties. RabbitMQ **does not automatically turn a queue into durable** simply because a publisher sends a persistent message; they are independent configurations.

## 4. Full Lifecycle: From Declaration to Deletion

A queue can pass through these stages:

~~~mermaid
stateDiagram-v2
    [*] --> Declared: queue.declare
    Declared --> Empty: Queue created
    Empty --> Ready: Exchange routes message to queue
    Ready --> Unacked: Broker delivers message with manual ack
    Unacked --> Empty: Consumer ack
    Unacked --> Ready: Nack requeue / channel lost, depending on state
    Ready --> Empty: TTL / limits / message deletion
    Empty --> Deleted: queue.delete or lifecycle condition
    Ready --> Deleted: queue.delete / lifecycle condition
    Deleted --> [*]
~~~

The diagram illustrates message states in a simple queue, not RabbitMQ's official internal state machine. **Restart** is an operation on the broker/node, not an independent message state. When the broker comes back online, it attempts to recover **durable queue metadata** and **appropriately persisted messages** from intact storage.

### Attributes and Mechanisms That Alter Lifecycle

| Attribute / Mechanism | Effect | Relation to Restart |
| --- | --- | --- |
| `durable=true` | Keeps queue definition across restarts | Requires intact node data |
| `exclusive=true` | Queue is bound to the declaring connection; deleted when connection closes or drops | Unsuitable as a durable queue surviving connection drops |
| `autoDelete=true` | Queue can self-delete after having had a consumer and the last consumer leaves | Can be deleted before restart |
| `x-message-ttl` / message expiration | Expired messages are dropped or dead-lettered per configuration | Restart does not reset to keep messages indefinitely |
| `x-expires` | Queue unused for the configured duration can be deleted | Durable does not disable queue expiration |
| `x-max-length` / `x-max-length-bytes` | Limits message volume in the queue per policy | Messages may have been dropped before restart |
| Consumer `basicAck` | Tells broker it may remove the processed delivery | Acked messages are not restored just because the queue is durable |
| Consumer `basicNack`/`basicReject` | Requeue or reject/dead-letter | Depends on `requeue` and DLX |
| `queue.delete` | Intentional queue deletion | Durable does not prevent deletion |

An **exclusive durable queue** is a contradiction in design purpose: when connections drop due to a restart, an exclusive queue is deleted according to its lifecycle. A queue serving long-lived background processing typically uses `durable=true`, `exclusive=false`, `autoDelete=false`.

## 5. Exchanges and Bindings Must Also Recover

A durable queue is only useful if publishers can still route messages to it after the system restarts. Therefore, consider the full **topology**:

~~~mermaid
flowchart LR
    P["Publisher"] -->|"order.created"| E{"orders.events<br/>durable exchange"}
    E -->|"durable topology / binding"| Q[("orders.created.q<br/>durable queue")]
    Q --> C["Consumer"]
~~~

In AMQP 0-9-1, a binding connects an exchange to a queue (or another exchange). For long-lived topologies, declare **durable exchanges**, **durable queues**, and the bindings between them. Appropriate bindings are managed by RabbitMQ alongside topology definitions so they recover; do not expect bindings depending on transient resources to survive restarts.

Situations to check after a restart:

1. **Queue exists, but exchange is missing:** publishers cannot publish to the expected exchange name.
2. **Exchange and queue exist, but binding is missing or has the wrong routing key:** publishes may succeed yet the queue receives no messages.
3. **Application redeclares queue with different attributes:** broker can return `PRECONDITION_FAILED` and close the channel.
4. **Publisher/consumer uses the wrong vhost:** identical names belong to separate namespaces; topology in one vhost does not connect to another vhost.

To reduce deployment errors, manage topology through controlled configuration and inspect queue/exchange properties on the right vhost. Do not treat redeclaration as a way to "fix" an existing queue of a different type.

## 6. Clean Broker Stop vs. Crash

Both are called "restarts," yet the following scenarios carry different risks:

| Scenario | What Happens? | Expectation to Verify |
| --- | --- | --- |
| **Controlled restart**, node data unchanged | Broker stops and restarts, reading its durable storage | Durable queues and durably persisted messages can recover |
| **Crash or power loss** | Broker may not have completed some writes or confirmations | Publisher confirms and storage mechanics determine certainty; unconfirmed publishes must be treated as unknown |
| **Deleting data directory / Docker volume** | Node storage data is lost | Durable queues cannot self-recover from a lost disk |
| **Spinning up a different broker with empty data** | A new instance does not inherit the old node's data | Queues can be redeclared, but old backlog will not appear |
| **Node failure in a cluster** | Recovery depends on queue type and data/replica placement | Classic and quorum queues have different fault-tolerance behavior |
| **Consumer loses connection** while broker stays up | Unacked deliveries can be put back for redelivery | Do not assume business processing failed completely |

**Durable is not a backup.** Backing up topology definitions also **does not mean** backing up message payloads. When recovery from node/disk loss or disaster is required, you need cluster architecture, appropriate queue types, backup mechanisms, and tested restore procedures.

## 7. Messages in Ready, Unacked, and Acknowledged States

Suppose `orders.created.q` currently holds three messages:

- **M1 — ready:** not yet received by a consumer, still waiting in the queue.
- **M2 — unacknowledged:** delivered to a consumer, but the broker has not received `basicAck`.
- **M3 — acknowledged:** consumer acked; the broker may remove it from the queue.

When the consumer connection drops:

- M2 can be **requeued/redelivered** if the broker still holds the message data and the delivery was not acknowledged; a new consumer may receive it again.
- M1 remains a waiting message, **if stored durably under applicable guarantees** across broker restarts.
- M3 **does not return** just because the queue is durable.

### Why Does "At Least Once" Commonly Occur?

A consumer may finish updating the database and lose connection **before the ack reaches the broker**. Having no proof of successful processing, the broker can redeliver M2. Without consumer idempotency, an order could have inventory deducted or notifications sent twice.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer
    participant DB as Database
    B->>C: Deliver eventId=E-001
    C->>DB: Commit business change
    DB-->>C: Succeeded
    Note over C,B: Connection fails before basicAck
    B->>C: Redeliver E-001 after recovery
    C->>DB: Check eventId/idempotency
    DB-->>C: Already processed, skip duplicate apply
    C->>B: basicAck
~~~

To handle safely, use a stable event key (`eventId` or `messageId` per contract), unique constraints, and business transactions where appropriate. **`deliveryTag` is only meaningful within the consumer's channel**, and should not be used as a system-wide deduplication key.

## 8. Publisher Confirms: Knowing When the Broker Has Accepted Responsibility

If a publisher calls `basicPublish` and receives no immediate error, that **does not prove** the message was durably saved. During certain network failures, the publisher does not even know whether the broker received the message.

With AMQP 0-9-1, enable **publisher confirms** to receive producer-side `ack`/`nack`:

~~~java
channel.confirmSelect();
channel.basicPublish(
    "orders.events", "order.created",
    com.rabbitmq.client.MessageProperties.PERSISTENT_TEXT_PLAIN,
    messageBody
);
channel.waitForConfirmsOrDie(5_000); // timeout in milliseconds
~~~

When the broker sends a confirm for a persistent message routed into a durable queue, the confirm ties to the completion guarantee defined by the queue/broker mechanics. However:

- **Confirm is not a consumer ack.** It does not prove a consumer processed the order.
- **Confirm does not automatically prove routing to the desired queue.** If the exchange exists but no matching binding exists, an unroutable publish can still be confirmed. Use the `mandatory` flag with publisher returns or an alternate exchange to check routing paths.
- **Confirm timeout does not prove the message was definitely lost.** If no confirm arrives in time, the publisher may need to retry the same event; consumers need idempotency.
- **Confirm does not replace disks/volumes, replicas, or off-broker data protection.**

Thus, "durable queue + persistent message + publisher confirm" is **an important part** of a reliable solution, not an end-to-end exactly-once promise.

## 9. Are Classic Queues and Quorum Queues the Same?

RabbitMQ offers multiple queue types with distinct storage and fault-tolerance mechanisms. Two key choices for work flows:

| Criterion | **Classic Queue** | **Quorum Queue** |
| --- | --- | --- |
| `x-queue-type` value | `classic` | `quorum` |
| Durable declaration | Can be `true` or `false` depending on use case | **Quorum queues must be durable** |
| Data mechanism | Stored on the node owning the queue | Replicated via quorum/Raft consensus across replicas |
| Node fault tolerance | Durable **does not create replicas** | Can continue while a **majority of replicas** remain active |
| Availability on node loss | Depends on data and hosting node | Depends on replica count and quorum |
| Suitability | Diverse workloads where classic queue fault tolerance is acceptable | Critical work requiring replication and appropriate semantics |

Quorum queues are designed as durable queues that replicate messages; they **do not turn the system into exactly-once**. Losing a majority of replicas or major infrastructure failures can still disrupt reads/writes. A single-replica quorum queue also does not protect against node loss like a multi-replica group.

You cannot convert an existing classic queue to quorum by **redeclaring the same name** with `x-queue-type=quorum`. Queue type must be chosen at creation time; converting requires planning to create a new queue, shift message/traffic flows, and manage backlog.

## 10. Java Client: Declaring a Durable Queue and Sending Messages

The following example uses **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`). It assumes vhost `orders-dev` already exists, the user has permissions to declare exchanges/queues/bindings, and the broker listens at `localhost:5672`.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class DurableQueuePublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Durable exchange so topology recovers after restart.
            channel.exchangeDeclare("orders.events", "direct", true);

            // durable=true, exclusive=false, autoDelete=false.
            channel.queueDeclare(
                "orders.created.q", true, false, false, null);
            channel.queueBind(
                "orders.created.q", "orders.events", "order.created");

            String eventId = UUID.randomUUID().toString();
            String json = "{\"eventId\":\"" + eventId + "\","
                    + "\"orderId\":\"ORD-1001\"}";
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            // Publish in persistent mode and explicitly wait for confirm.
            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .deliveryMode(2)
                .messageId(eventId)
                .build();
            channel.confirmSelect();
            channel.basicPublish(
                "orders.events", "order.created",
                props, body);
            channel.waitForConfirmsOrDie(5_000);

            System.out.println("Confirmed eventId=" + eventId);
        }
    }
}
~~~

**Analyzing `queueDeclare` arguments:**

~~~java
channel.queueDeclare(queueName, durable, exclusive, autoDelete, arguments);
~~~

| Parameter | Lab Value | Meaning |
| --- | --- | --- |
| `queueName` | `orders.created.q` | Queue name within the current vhost |
| `durable` | `true` | Keeps queue definition across broker restarts |
| `exclusive` | `false` | Does not tie the queue to the declaring connection's private lifecycle |
| `autoDelete` | `false` | Does not self-delete when the last consumer leaves |
| `arguments` | `null` | No extended properties set |

**This example creates topology and publishes one message**; it does not create a consumer. Re-running it generates **a new eventId**, so it works for testing extra messages but does not properly model retrying *the same event*. In outbox implementations, `eventId` is typically generated and saved **before the first publish**, then preserved across retries.

If the queue already exists with `durable=false` or a different queue type, declaring `durable=true` with the same name can trigger `PRECONDITION_FAILED`. Do not delete a queue holding data just to make example code run.

## 11. Java Client: Consume, Ack, and Verify After Restart

The example uses `basicGet` **once** to read one delivery in manual ack mode; suitable for a lab, though real systems should use asynchronous consumers rather than continuous polling:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public class DurableQueueReadOnce {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // autoAck=false: read without deleting the message yet.
            GetResponse response = channel.basicGet(
                "orders.created.q", false);
            if (response == null) {
                System.out.println("Queue currently has no ready messages");
                return;
            }

            String body = new String(
                response.getBody(), StandardCharsets.UTF_8);
            long tag = response.getEnvelope().getDeliveryTag();
            System.out.println("Received: " + body);

            // Only ack after business work has completed.
            channel.basicAck(tag, false);
            System.out.println("Acknowledged deliveryTag=" + tag);
        }
    }
}
~~~

`basicAck(tag, false)` confirms one delivery on the **current channel**. Once the ack is processed by the broker, the message does not remain pending just because the queue is durable. If the process crashes **before ack**, the message can be redelivered once the broker detects the channel/connection closed; the application must handle duplicates safely.

To test the unacked case, **omit `basicAck` in a separate test run**, observe `messages_unacknowledged` while the connection stays open, then close the connection to observe the message return to `messages_ready`. Do not run an infinite nack/requeue loop on production queues.

## 12. Spring Boot and Spring AMQP: Configuring a Durable Queue

In Spring Boot using the `spring-boot-starter-amqp` dependency, configure the broker per environment:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: orders-dev
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Never commit passwords; the two values above are **environment variable references** configured outside source code.

Declare topology:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersQueueConfig {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.q";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersCreatedBinding(
            Queue ordersCreatedQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersCreatedQueue)
            .to(ordersExchange).with("order.created");
    }
}
~~~

Spring AMQP can use `RabbitAdmin` to declare exchanges, queues, and bindings from beans. **`QueueBuilder.durable`** declares a durable queue; it does not automatically enable every publisher safety measure. If the application account lacks `configure` permissions or binding rights, auto-declaration can fail; in production, topology declaration can be separated from runtime business accounts.

Publisher:

~~~java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;
import java.util.UUID;

@Service
public class OrderCreatedPublisher {
    private final RabbitTemplate template;

    public OrderCreatedPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String orderId) {
        String eventId = UUID.randomUUID().toString();
        template.convertAndSend(
            OrdersQueueConfig.EXCHANGE,
            "order.created",
            orderId,
            message -> {
                message.getMessageProperties()
                    .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                message.getMessageProperties().setMessageId(eventId);
                return message;
            }
        );
    }
}
~~~

Consumer:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedConsumer {
    @RabbitListener(queues = OrdersQueueConfig.QUEUE)
    public void handle(String orderId) {
        // Idempotent business handling; example only logs for learning.
        System.out.println("Processed order: " + orderId);
    }
}
~~~

With the commonly used `AUTO` acknowledgement mode, the listener container acks after the handler method succeeds and handles exceptions per configuration. If you want manual ack, configure the appropriate acknowledge mode and use the channel/delivery tag correctly.

`publisher-confirm-type: correlated` enables correlated publisher confirms, but to know whether each message was confirmed, the application **must observe callbacks or `CorrelationData`/futures appropriate for the Spring AMQP version**. Setting this property alone does not make every `convertAndSend` call block until broker confirmation.

## 13. Lab: Comparing Durable vs. Transient Across Broker Restart

**Goal:** separately measure the survival of queue definitions and of messages. Run on a **lab** RabbitMQ, never on a production cluster.

### 13.1. Preparing the Broker with Docker Compose (Optional)

Create `compose.yaml` in your lab directory:

~~~yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    container_name: rabbitmq-durable-lab
    hostname: rabbitmq-durable-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: labadmin
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_ADMIN_PASSWORD}
    volumes:
      - rabbitmq_durable_data:/var/lib/rabbitmq

volumes:
  rabbitmq_durable_data:
~~~

Set `RABBITMQ_ADMIN_PASSWORD` to a strong password in your Compose environment or an **uncommitted** `.env` file, then start:

~~~bash
docker compose up -d
docker exec rabbitmq-durable-lab rabbitmq-diagnostics ping
~~~

Management UI at `http://localhost:15672`; AMQP listener at `localhost:5672`. Both ports bind to loopback for the lab, avoiding exposing the broker to external networks by default.

**Important:** the `rabbitmq_durable_data` volume holds the broker's data. Restarting the same container with the volume intact is completely different from deleting the volume or creating a new node from empty data. Do not run `docker compose down -v` while testing data retention.

### 13.2. Creating Two Queues with Different Lifecycles

Log in to the UI using the lab admin user and select vhost **/**. Under **Queues and Streams**, create:

| Property | `lab.durable.q` | `lab.transient.q` |
| --- | --- | --- |
| Queue name | `lab.durable.q` | `lab.transient.q` |
| Type | `classic` | `classic` |
| Durable | **true** | **false** |
| Exclusive | false | false |
| Auto-delete | false | false |

If your RabbitMQ version or UI has a default queue type option, ensure both queues use **classic** so you can compare the `durable` attribute. **Quorum queues cannot be declared transient**; they are unsuitable for testing the `durable=false` branch.

To simplify publishing via UI, use the **default exchange** (empty name) with the routing key equal to the queue name. RabbitMQ automatically provides the default route when queues are declared in the vhost. No custom exchange declaration is needed for this part of the lab.

### 13.3. Sending Test Messages

Use the Publish message section of the Management UI, making sure you are in **vhost /**:

| Attempt | Exchange | Routing Key | Body | Delivery Mode |
| --- | --- | --- | --- | --- |
| **A** | Default exchange (`""`) | `lab.durable.q` | `A: durable queue + persistent` | **2 (persistent)** |
| **B** | Default exchange (`""`) | `lab.durable.q` | `B: durable queue + transient` | **1 (transient)** |
| **C** | Default exchange (`""`) | `lab.transient.q` | `C: transient queue + persistent` | **2 (persistent)** |

The management UI may display delivery mode as "persistent/transient" or `delivery_mode` depending on version. If unavailable to adjust, use the Java Client and set `AMQP.BasicProperties.Builder().deliveryMode(1 or 2)` to create the exact three test cases.

Java helper example for the lab. Place this class in a project with RabbitMQ Java Client, then call `LabMessages.sendThree(channel)` from a program with an open channel on **vhost /**:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class LabMessages {
    private static void publishLab(
            Channel channel, String queue, String body, int mode)
            throws IOException {
        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .deliveryMode(mode)
            .contentType("text/plain")
            .build();
        channel.basicPublish(
            "", queue, props, body.getBytes(StandardCharsets.UTF_8));
    }

    public static void sendThree(Channel channel) throws IOException {
        publishLab(channel, "lab.durable.q",
            "A: durable queue + persistent", 2);
        publishLab(channel, "lab.durable.q",
            "B: durable queue + transient", 1);
        publishLab(channel, "lab.transient.q",
            "C: transient queue + persistent", 2);
    }
}
~~~

The class above is just a helper creating three messages; the caller must set up the connection/channel and create the two queues per step 13.2. For reliability scenarios, enable publisher confirms and verify messages are confirmed by the broker before initiating a restart.

Before restarting, ensure **there are no consumers** so messages are not acked and removed; expect `lab.durable.q` to have 2 ready messages and `lab.transient.q` to have 1.

### 13.4. Restarting RabbitMQ

~~~bash
docker compose restart rabbitmq
docker exec rabbitmq-durable-lab rabbitmq-diagnostics ping
~~~

Once the broker is ready, log in to the UI and check the queue list in vhost **/**. Via CLI:

~~~bash
docker exec rabbitmq-durable-lab rabbitmqctl list_queues -p / name durable type messages_ready messages_unacknowledged consumers
~~~

**Expected results** when volume data is preserved and no extra expiry/limit rules apply:

| Object | Expectation After Restart | Reason |
| --- | --- | --- |
| `lab.durable.q` | **Still exists** | Durable queue, node data intact |
| `lab.transient.q` | **Not preserved**, typically gone | Non-durable queue |
| Message **A** | **Designed to survive** if persisted/confirmed by broker under applicable guarantees | Durable queue + persistent message |
| Message **B** | **No guarantee of survival** | Even though queue is durable, message is transient |
| Message **C** | Cannot rely on it remaining | Its containing queue is not durable |

If results differ, check queue type, whether messages were consumed/acked, actual `delivery_mode`, timeouts/TTL, volume configuration, and broker logs. **Do not conclude RabbitMQ violated guarantees from a single test without publisher confirms.**

### 13.5. Additional Verification with Consumer Ack

1. Publish message **D** (persistent) to `lab.durable.q`.
2. Receive D with a consumer and **ack successfully**, or use UI **Get messages** with an appropriate option.
3. Restart the broker using the same volume.
4. Verify D **does not reappear**: a durable queue does not restore messages that the broker has already acked and removed.

An extra test is to receive a message with **manual ack without acking**, observe `messages_unacknowledged`, then drop the connection; the message can return to ready state for redelivery. To test this, do not use the UI's immediate auto-ack option.

## 14. Common Real-World Pitfalls

### 14.1. Queue Survives Restart, But Messages Are Missing

Causes may include the publisher using `deliveryMode=1`, messages unconfirmed before a broker crash, messages already acked, TTL expiration, queue length limits, or rejection/dead-lettering. Inspect each cause rather than checking only `durable=true`.

### 14.2. Declaring the Same Name with Different Durability

An older service created a queue with `durable=false`, while a new version declares `durable=true`. The broker can close the channel with `PRECONDITION_FAILED` due to inequivalent attributes. Plan a topology transition; do not delete a queue holding production data just to "clear the error."

### 14.3. Docker Compose Restarted, Yet Broker Appears Empty

Verify the container uses **the same volume**, data directory, matching hostname/node identity, and that you did not accidentally run `down -v` or change the volume/project name. Different image/node configs can prevent the broker from using previous data. Do not attempt recovery by deleting more data.

### 14.4. Durable Queue Remains Unprocessed Because Consumers Are Absent

After the broker recovers, the durable queue may exist with a backlog while **consumers have not reconnected**. Check connections/channels, auto-recovery, readiness, credentials, vhost, consumer count, and application status. Automatic reconnection does not turn an unconfirmed publish into exactly-once delivery.

### 14.5. Quorum Queue Unavailable Despite Being Durable

If a majority of replicas is missing or there is a cluster issue, a quorum queue can temporarily stop serving normal operations. Check replica/leader status, node resources, disk alarms, and cluster health rather than checking only the durable flag.

### 14.6. Confusing Durable with "Messages Never Expire"

Queue policies can apply TTL, max-length, DLX, or other limits. A persistent message in a durable queue can still expire or be dead-lettered per policy. Durability and message retention policies are **two orthogonal design axes**.

## 15. Production Design: A Practical Checklist

| Design Question | What to Specify |
| --- | --- |
| Does the queue survive restarts? | `durable`, `exclusive`, `autoDelete`, queue TTL |
| Do messages survive restarts? | Message persistence, queue type, publisher confirm, storage |
| Does the broker retain data when recreating containers? | Data directory, volume, hostname/node identity, deploy procedure |
| What if one node is lost? | Classic/quorum queue, replica placement, quorum, recovery |
| What if the publisher loses a confirm? | Bounded retry, stable `eventId`, idempotency |
| What if the routing key is wrong? | Bindings, `mandatory`/returns, alternate exchange |
| What if the consumer finishes work but loses ack? | Idempotency, redelivery, manual/auto ack |
| What if the consumer fails repeatedly? | Retry/backoff, DLX/DLQ, poison messages, observability |
| What if backlog grows too large? | Prefetch, concurrency, queue length limits, memory/disk alerts |
| Does it contain sensitive data? | TLS, vhost/user permissions, secret management, retention |

**Do not use "created a durable queue" as the sole acceptance criterion** for payments, orders, or critical notifications. Test at minimum controlled restarts, consumer crashes, publish timeouts, missing bindings, TTL expiration, backlogs, node loss appropriate to criticality, and data recovery procedures.

## 16. Self-Assessment Questions

1. Does `durable=true` on a queue protect **the queue definition** or automatically guarantee every message is preserved? Explain.
2. If a queue is durable but the publisher sends a message with `deliveryMode=1`, what is guaranteed after restart and what is not?
3. Why does publishing a persistent message to a non-durable queue not help that queue survive a restart?
4. A consumer received a message, updated the database successfully, but lost connection before acking. What can RabbitMQ do with the message and how must the consumer protect business state?
5. Why does publisher confirm not replace consumer acknowledgement or publisher returns?
6. In which cases do `exclusive=true` or `autoDelete=true` cause a queue to disappear despite choosing durable?
7. When restarting a Docker container, which condition regarding the volume/data directory matters more than merely keeping the container name?
8. Why does a durable classic queue not automatically stay available if its hosting node is completely lost? What aspect do quorum queues improve, and what limits do they have?
9. When a new service version declares the same queue name while switching `durable=false` to `true`, what error can occur?
10. Design a minimal test proving that `durable queue + persistent message` behaves differently from `transient queue + persistent message`.

## 17. References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable, exclusive, auto-delete, and queue lifecycle.
- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf): storing messages and data across broker restarts.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic queue characteristics and fault-tolerance limits.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, durability, and quorum.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): meaning of producer- and consumer-side confirmations.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): handling rejected, expired, or overflowed messages.
- [RabbitMQ Java Client Tutorials](https://www.rabbitmq.com/tutorials/tutorial-two-java): durable queues, persistent messages, acknowledgements, and worker queues.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): queue declarations, consumers, and publisher confirms.

### Key Takeaway

**Durable queues enable RabbitMQ to recover queue definitions across restarts when broker data remains intact, but do not automatically guarantee every message inside survives.** With classic queues, combine durable queues, persistent messages, and publisher confirms to increase certainty for published messages, while maintaining appropriate exchanges/bindings and durable storage. Consumer acknowledgement determines when a delivery is complete, so acked messages do not return after restart while unacked messages can be redelivered. Quorum queues provide replication yet still depend on a majority of replicas, infrastructure, and operational design. End-to-end reliability further requires proper routing, retry/DLQ, idempotency, load monitoring, TLS, authorization, and tested backup/recovery plans.
